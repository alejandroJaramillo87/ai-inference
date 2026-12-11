# Agent workflows

The recipes for running agent sessions side by side: the worktree lifecycle, the
environment each worktree is provisioned with, and what to do when a target refuses. Where
a session runs and what it can reach is the
[Execution environment (agents)](../../AGENTS.md#execution-environment-agents) section of
`AGENTS.md`, not this page. The refusals the targets make themselves (an unknown `TIER`, a
stray directory, the worktree you stand in, uncommitted changes) print an `[ERROR]` line;
a failure inside `git worktree add` surfaces as git's own message.

## Table of Contents

<!-- toc:start -->

1. [Worktree lifecycle](#worktree-lifecycle)
   1. [Provisioning tiers](#provisioning-tiers)
   2. [Removal](#removal)
2. [Troubleshooting](#troubleshooting)
3. [Related](#related)

<!-- toc:end -->

## Worktree lifecycle

```bash
make worktree-mytask           # create ../ai-experiments-mytask on branch task/mytask
make worktree-mytask TIER=full # ... with the full environment (torch, GPU)
make worktree-ls               # list worktrees
make worktree-clean mytask     # remove when merged
```

A new worktree starts from the current `HEAD` commit. Uncommitted changes in the current
worktree do not reach it, so commit or stash before creating one. Skipping that step presents
as a test suite failing against code that appears fixed.

Creation is idempotent: a worktree that is already registered reports `[SKIP]` and exits 0,
and an existing `task/<name>` branch is reused rather than recreated.

Independent, non-GPU tasks parallelize cleanly as one session per worktree. What
serializes is governed by the operating rule in `AGENTS.md`: one GPU consumer at a time,
however many worktrees are open.

### Provisioning tiers

Creating a worktree provisions its `.venv` automatically. `TIER` selects how much:

| `TIER` | Sync command | Use for |
|--------|--------------|---------|
| `sandbox` (default) | `uv sync --frozen --only-group dev --only-group sandbox` | Agent sessions and non-GPU work. Torch-free, provisions in seconds. |
| `full` | `uv sync --frozen --all-groups` | The hardware tier and GPU work. Matches `make install`. |

The `sandbox` tier runs `make quality` and the non-GPU `make test` suite without a manual
sync. It does not install torch, so the hardware tier cannot run there; `tests/conftest.py`
prints `[TIER] sandbox:` or `[TIER] full:` beside the pytest summary, and
[../testing/test-suite.md](../testing/test-suite.md) says how to read it. The same `sandbox`
command provisions any checkout that has no `.venv`, an agent session's included.

An unrecognised `TIER` fails with a styled `[ERROR]` before the worktree is created.
Provisioning itself is best-effort: if it cannot resolve (a stale `uv.lock`, no network, or
`uv` absent), the target prints a `[WARN]` with the manual `make install` command and
worktree creation still succeeds. A bare `uv sync` repairs a worktree environment safely:
`[tool.uv] default-groups` in `pyproject.toml` names both groups, `dev` and `sandbox`, so
the reflexive command provisions what `make install` does instead of removing a group it
was not told about. It installs torch into a `sandbox` tier worktree, which is the one
cost.

### Removal

Removal accepts the bare name, the `task/<name>` branch, a worktree path, `NAME=<name>`, or
the suffix form `make worktree-clean-<name>`; all resolve to the same worktree. A bare
`make worktree-clean` errors with usage instead of matching the creation pattern. Removal
reports each outcome separately: a worktree that is already gone prunes the stale
registration, reports `[SKIP]` and exits 0, so repeating the command is harmless; removal
from inside the target worktree is refused; a worktree holding uncommitted changes is
refused with those changes listed, and `FORCE=1` removes it anyway and discards them.

`make worktree-clean` removes only the git worktree, never its branch. Delete the task
branch after removal with `git branch -D task/mytask`; if it is kept, recreating the
worktree reuses it.

## Troubleshooting

- `[ERROR] ../ai-experiments-<name> exists but is not a registered worktree`: a directory
  with that name is in the way. Inspect it, remove it (`rmdir` if empty), and retry.
- `[ERROR] refusing to remove the worktree you are standing in`: change to another
  directory first; the message prints the command to run from there.
- Tests in a new worktree fail against code that appears fixed: the fix is uncommitted in
  the worktree it was made in, and a new worktree starts from `HEAD`. Commit, then recreate.
- `make test` exit code 5: pytest collected zero tests, a pytest convention rather than a
  Makefile failure. [../../tests/README.md](../../tests/README.md) describes what the suite
  collects.

## Related

- [README.md](README.md) — the ladder, and the generated roster of roles, commands and skills
- [roles.md](roles.md) — what each role is for and why some cannot write
- [../testing/test-suite.md](../testing/test-suite.md) — the default selection and the `[TIER]` line
- [../../AGENTS.md](../../AGENTS.md) — the execution environment and the one-GPU-consumer rule
