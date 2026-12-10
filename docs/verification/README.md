# Hardware verification runbook

**Operational runbook. Every document beside this one is executed, not read for
understanding: the audience is whoever is sitting at the workstation, and their pasted output
is the evidence. Keep the commands runnable, and the paths accurate; both documentation gates
check this directory, so a stale reference here fails the gate. The exception is
[archive/](archive/), which holds the frozen records — read, never executed, and never
updated, and exempt from both gates for that reason.**

The manual verification campaign: the state of every runbook, the defect ledger the
entries cross-reference, and the protocol they are executed and recorded under.

## Pages

<!-- inventory:pages:start -->

| Document | Covers |
|----------|--------|
| [protocol.md](protocol.md) | The rules every runbook in this directory is executed and recorded under, stated once. |

<!-- inventory:pages:end -->

## How this directory is laid out

One folder per subject under verification, and the folder name is the subject; the ledger
and the frozen records each have a folder of their own. A subject gets a folder even while
it holds a single runbook: a root mixing folders with loose files is the thing that is hard
to scan, and a subject with one runbook is the one most likely to gain a second.

<!-- inventory:dirs:start -->

| Directory | Holds |
|-----------|-------|
| [archive/](archive/README.md) | The runbooks, campaign logs and ledger history the verification campaign has closed: read for what was observed on a date, never executed again and never updated. |
| [bugs/](bugs/README.md) | The live ledger of defects the hardware verification campaign has hit, indexed by the runbook step that surfaces each one, with its fix state. |
| [hardware/](hardware/README.md) | The runbook for the workstation's firmware stability gate: the BIOS undervolt and overclock stack under sustained load, executed once and re-executed when the settings change. |

<!-- inventory:dirs:end -->

Two files stay at the root: **[README.md](README.md)**, this index, and
[protocol.md](protocol.md), the rules every runbook is executed under. A frozen record
belongs with the other frozen records rather than with the subject it came from, which is
why [archive/](archive/README.md) sits here.

## What is live and what is frozen

Two different questions, and only one of them a directory can answer.

**`archive/` means never executed again.** A campaign's findings go there when the campaign
is closed and its record is history rather than instruction. Nothing in `archive/` is
maintained; its paths and line numbers are accurate to the day they were written, which is
why both gates skip it.

**A runbook's own progress line says how far along it is.** Every live runbook states
`Entries: N verified, M blocked, K pending, of T` in bold under its front matter.

## Known bugs

[bugs/known-bugs.md](bugs/known-bugs.md) is the ledger. It carries what this campaign
still expects to hit, sorted by how well the expectation is warranted: bugs
confirmed and unfixed, fixes committed but awaiting the one hardware run that
can close them, and the defects the campaign itself found and repaired. The
closed history lives in [archive/ledger-archive.md](archive/ledger-archive.md).

The ledger is smaller than the campaign's own history implies, for two reasons
its front matter records. On 2026-08-08 twelve rows carried from the WI-14 capstone
review were deleted, because they had never been checked against the tree and a table of
unverified claims is acted on as though it were a list of live defects. On 2026-12-10
every row about the tiers removed from the repository went the same way. Both sets are
listed in the ledger's Deleted table, so their identifiers stay retired; KB identifiers
did not change.

Runbook steps carry one of two blocks. **Known bugs likely to surface here**
names a defect to expect: if the step fails in the way the row describes,
record it and fix against the real traceback rather than re-diagnosing from
scratch. **Fix to confirm here** is the opposite prediction — the repair is
already committed, and this run is the evidence that closes it. A step
carrying neither block has no standing prediction, which is not the same as
a guarantee that it works.

## State of the campaign

Each runbook's own progress line is authoritative; this table is the index.

| Runbook | Verified | Blocked | Pending | Of |
|---------|---------:|--------:|--------:|---:|
| [hardware/hardware-stress.md](hardware/hardware-stress.md) | 0 | 0 | 6 | 6 |

A pending entry is not the same as a blocked one, and the difference is whether
a command exists that changes the situation. An entry waiting on a GPU slot, on
free disk, or on an artifact a command regenerates is `PENDING`: someone can run
it. `BLOCKED` is for what no command here can fix, such as absent hardware
support or a checkpoint nobody has.

The verification runbooks of the training tier, the interpretability tier, the
Rust harness and the observability stack, and the records the campaign closed for
them, were removed with those tiers on 2026-12-10. They remain readable at commit
`b6402ab` (`git show b6402ab:<path>`).
