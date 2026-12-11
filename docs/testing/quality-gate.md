# Quality gate

`make quality` is the pre-push gate, mandatory for humans and agents alike. It is the same
command on the workstation and in an agent session off it; this document covers what it
runs, and what a run off the workstation does not cover. It never runs pytest: `make test`
is the suite ([test-suite.md](test-suite.md)) and `make quality-full` is the workstation
superset that adds the suite and the hardware tiers ([hardware-tiers.md](hardware-tiers.md)).

The recipe in `make/quality.mk` is the source of truth for the step list. When this document
disagrees with it, the recipe is right.

## Table of Contents

<!-- toc:start -->

1. [What it runs](#what-it-runs)
2. [One gate, two environments](#one-gate-two-environments)
3. [Provisioning](#provisioning)
4. [Related](#related)

<!-- toc:end -->

## What it runs

Sixteen steps, cheapest first, failing on the first error:

1. `ruff format --check .` — formatting.
2. `ruff check .` — lint.
3. `mypy` — types, over the first-party directories `pyproject.toml` names.
4. `uv lock --check` — the lockfile matches `pyproject.toml`.
5. `scripts/docs/check_doc_refs.py` — fails when a document names a repository path that
   does not exist.
6. `scripts/docs/check_retired_names.py` — fails when anything still uses a name that was
   deliberately retired, and names the replacement.
7. `scripts/docs/check_make_targets.py` — fails when a documented `make <target>` does not
   resolve, reading invocations from fenced blocks and code spans only.
8. `scripts/docs/check_doc_counts.py` — compares a document against itself, so a heading
   reading `## Open (3)` must have three rows beneath it, and a runbook's tally line must
   match its `Status:` lines.
9. `scripts/docs/check_kb_refs.py` — fails when a known-bug id cited anywhere in the tree
   has no ledger row.
10. `scripts/docs/check_runbook_entries.py` — fails when a verification entry names a test
    function that does not exist, or is marked `VERIFIED` with neither pasted evidence nor a
    named check.
11. `scripts/docs/check_runbook_ids.py` — fails when a runbook's entry ids and its Table of
    Contents disagree: an id heading two entries or reappearing after retirement, a slug
    runbook mixing in numeric ids, a ToC listing the entries in another order than the
    headings, or an entry depending on one that comes later.
12. `scripts/docs/check_group_pin_parity.py` — fails when one package carries two different
    exact pins across `pyproject.toml`'s sections. A dependency group synced on its own may
    re-pin what core pins, and step 4 cannot see a disagreement between two literal `==`
    strings.
13. `scripts/docs/check_command_prompts.py` — fails when a `bash` (or `sh`, `shell`, `zsh`)
    block carries a `$ ` prompt marker, because a pasted `$ make quality` fails as a command
    named `$`. Reads neither `console` transcripts nor a runbook's Observed blocks, and skips
    frozen records.
14. `scripts/docs/check_inventory.py` — fails when a generated README table disagrees
    with the tree it was rendered from: a test directory's table with its modules'
    docstrings and test counts, a package's with its modules, a scripts directory's with
    its header comments, a hub's with its children's READMEs, a documentation directory's
    with its pages, `docs/agents/` with the definitions under `.claude/`. It regenerates
    each table in memory with `scripts/docs/gen_inventory.py` and prints the diff, and fails
    when a directory under `tests/`, `scripts/` or `docker/` has no README with a table, or
    a directory under `docs/` lacks the table its shape needs.
15. `scripts/docs/check_toc.py` — fails when a document's generated table of contents
    disagrees with its H2 and H3 headings, or when a living document over 500 words with
    four or more sections carries none. It regenerates the list in memory with
    `scripts/docs/gen_toc.py` and prints the diff; frozen records, READMEs and the
    definitions under `.claude/` are never asked for one.
16. `shellcheck --severity=warning` — shell scripts, enumerated with `find`.

Steps 5 and 6 are complementary rather than redundant. The reference check asks whether a
cited path exists, which requires classifying a token as a path claim — and that classifier
requires a slash, so a bare renamed filename slips past it. The retired-names check inverts
the question: an explicit table of retired names, failing on any use. Loosening the first to
cover the second was measured at a 67% false-positive rate, because prose legitimately says
`config.json` and `main.rs`. The documentation gates as a family, and the strategy they
enforce, are in [doc-gates.md](doc-gates.md).

Every gate carries an empty-set guard, as the shellcheck step does: enumerating zero files
fails loudly, because a gate that silently checked nothing is indistinguishable from one that
passed.

## One gate, two environments

Run `make quality` the same way in both, and nothing in the recipe asks which one it is in.
Each environment reaches its tools through the repository's `.venv` with `uv run --no-sync`,
which runs what is already provisioned rather than re-resolving; the two differ only in what
was synced into it:

- **Workstation** — `make install` syncs core and every dependency group, torch included.
- **Torch-free** — the `dev` and `sandbox` groups only: an agent session off the workstation,
  or a worktree at the default `TIER=sandbox`. The versions are the workstation's by
  construction, because both sync from `uv.lock` ([Provisioning](#provisioning)).

In both, a preflight refuses the run when `.venv` is missing or points at an interpreter that
no longer exists, because `uv run --no-sync` would otherwise recreate it empty. The preflight
proves the interpreter exists, not that the installed set is the locked set: `--no-sync`
never reconciles the two, and the hardware smoke tier's `test_venv_lock.py` is what names a
package the lock has dropped.

Every step runs in both environments, `uv lock --check` included, and so does `make test`.
The only `[SKIP]` lines are the two halves of `check_runbook_entries.py`, printed on any
machine until a runbook entry names a check and is marked `VERIFIED`:

```
[SKIP] runbook-entries: no runbook names a check yet; nothing to resolve
[SKIP] runbook-entries: no entry is VERIFIED yet; no evidence to check
```

Any other `[SKIP]` is a degraded run.

Prefer `mypy --no-incremental` when the result matters: a warm `.mypy_cache` makes the
incremental run non-deterministic, and the same command can pass incrementally while failing
under `--no-incremental`.

What stays workstation-only is GPU work, the hardware tier, the service healthchecks, and
anything under `/mnt/ai-data`. **A green run off the workstation proves the code, not the
hardware.**

## Provisioning

`make install` is the full provision (`uv sync --all-groups`), and the repair whenever
the smoke tier reports drift: sync removes what the lock no longer lists. A bare `uv sync` is
a safe repair: `pyproject.toml` names every dependency group in `[tool.uv] default-groups`
precisely so the reflexive command cannot strip an environment down.

Provision a worktree with `make worktree-<name> TIER=full` when it will run the hardware tier
or GPU work. The default `TIER=sandbox` is torch-free, so it runs the whole default selection
but cannot reach the GPU: the hardware tier is the part it cannot run. The suite states which
tier it was beside the summary, and `make quality-full` refuses the torch-free tier outright
([test-suite.md](test-suite.md)). An agent session off the workstation syncs the same two
groups into its own `.venv`; the command is in
[../os/python/uv-dependencies.md](../os/python/uv-dependencies.md#the-sandbox-dependency-group).

## Related

- [README.md](README.md) — the testing strategy this gate is one layer of
- [../../AGENTS.md](../../AGENTS.md#execution-environment-agents) — what an agent session off
  the workstation can and cannot run
