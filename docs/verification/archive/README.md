# Closed verification records

The records the verification campaign has closed: read for what was observed on a date,
never executed again and never updated.

Every page here is a frozen record. The gates that check the live runbooks skip these
pages by path (`archive` in `EXEMPT_PARTS` of `scripts/docs/check_doc_refs.py`), which is
why a closed runbook moves here rather than staying beside the live ones: its paths and
line numbers are accurate to the day it closed.

## Records

<!-- inventory:pages:start -->

| Document | Covers |
|----------|--------|
| [ledger-archive.md](ledger-archive.md) | Defect rows moved out of [bugs/known-bugs.md](../bugs/known-bugs.md) when the ledger was reset on 2026-08-08. |

<!-- inventory:pages:end -->

The closed runbooks and campaign records of the tiers removed on 2026-12-10 were deleted
with them; they remain readable at commit `b6402ab` (`git show b6402ab:<path>`).

## Related documentation

- [../README.md](../README.md) — the live campaign, its runbook state and its protocol
- [../bugs/known-bugs.md](../bugs/known-bugs.md) — the live ledger these records' KB
  ids came from; the closed rows are in `ledger-archive.md` here
