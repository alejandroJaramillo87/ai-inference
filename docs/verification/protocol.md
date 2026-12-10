# Verification protocol

**Operational. The rules every runbook in this directory is executed and recorded under:
who runs what, what counts as evidence, the status vocabulary, how entries are named and
ordered, and the gate a session starts with.**

The rules every runbook in this directory is executed and recorded under, stated once.
A runbook's own text says what it verifies;
this page says how an entry is run, recorded and closed, and in what order the runbooks
are executed.

## Table of Contents

<!-- toc:start -->

1. [Recording protocol](#recording-protocol)
2. [Entry identifiers](#entry-identifiers)
3. [Phase order](#phase-order)
4. [Session-start gate](#session-start-gate)

<!-- toc:end -->

## Recording protocol

- The human runs each host command on the workstation and pastes the command
  plus its output verbatim into the entry's Observed block.
- A feature is verified only when its stated expected signal is observed.
  Close the entry by changing `Status: PENDING` to `Status: VERIFIED` (or
  `Status: FAILED` with the failure output kept in place).
- Four status values, and no others: `PENDING`, `VERIFIED`, `FAILED`,
  `BLOCKED`. **`BLOCKED` means the entry cannot run on this hardware or with
  the artifacts that exist** — a missing checkpoint, a tool that does not
  support this CPU — and it is not a failure of the thing under test. A
  blocked entry states what would unblock it. Do not invent a fifth value:
  the vocabulary is what makes the progress line at the top of each runbook
  countable.
- Each runbook states its own tally in bold under the front matter, in the
  form `Entries: N verified, M blocked, K pending, of T`. Update it in the
  same edit that closes an entry.
- Do not edit expected signals to match observations. A mismatch is a
  finding: either the code has a bug or the runbook entry was wrong, and
  either way the discrepancy is recorded before it is resolved.
- One GPU consumer at a time: no entry runs while another GPU job,
  benchmark, or inference service the entry does not name is active.

## Entry identifiers

An entry id names an entry; it does not place it. The two are held apart
because a number that reads as an order stops being one the first time a
section moves, and sections move whenever a dependency is found out of order.

- The id is `PREFIX.slug`: the runbook's prefix (`HS` for the hardware
  stress runbook), a dot, and a lowercase slug of at most four hyphenated
  words naming what the entry proves, never its position or date
  (`HS.combined-soak` is the slug form `HS.3` would take).
- An id is assigned once, kept when the title changes, and never reused. An
  entry that leaves is listed on the runbook's `Retired:` line under the
  tally, with the date and reason, and stays citable in the ledger as
  `<id> (retired)`.
- The Table of Contents is the execution order and is a numbered list with
  `1.` on every row, so the rendered position is derived and an insertion
  renumbers nothing. The section order matches it exactly; a child entry is
  a nested numbered row. A cross-reference cites the id, never the position.
- A dependency sentence in an entry's opening paragraph (`depends on
  HS.0`) names entries that appear earlier in the file.
- Numeric ids (`HS.3`) are the legacy shape: accepted by the gate, not used
  for a new entry or a new runbook. Converting a runbook adds its old ids to
  `scripts/docs/check_retired_names.py`, so a citation of an old id fails the
  gate instead of pointing at nothing.

`scripts/docs/check_runbook_ids.py` enforces all of this in `make quality`.

## Phase order

Later phases assume the phases before them passed. One runbook is live:
[hardware/hardware-stress.md](hardware/hardware-stress.md), the one-time
firmware stability soak for the BIOS undervolt profile. It may run any time
its own preconditions are met (no other GPU consumer active), and it must be
VERIFIED before any multi-hour workload holding the CPU and GPU at sustained
load relies on that profile. A new runbook is placed here in the order its
preconditions demand.

## Session-start gate

Before every verification session, run the hardware smoke tier (under five
minutes, no model downloads, temporary-directory writes only):

```bash
uv run --no-sync pytest -m hw_smoke tests/hardware/
```

Per phase, and after any environment change (driver, image, or lockfile),
run the full tier. Both lines carry `--no-sync`, so the tests run in the
environment `make install` provisioned rather than in one `uv run` resyncs
first (the `default-groups` comment in `pyproject.toml` says what a resync
installs and removes):

```bash
uv run --no-sync pytest -m hw_full tests/hardware/
```
