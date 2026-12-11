# common package tests

Unit tests for the `common/` package: the `Printer` status contract in `common/output.py`.
The directory mirrors the package it tests, one module per source module.

Nothing here touches the GPU, Docker, or a running service, so the whole directory runs in
an agent session off the workstation.

The sibling `tests/docs/` suite covers the documentation gates in `scripts/docs/`, and
`tests/utils/` covers the host-environment reporters in `scripts/utils/`. Both drive
scripts that print through `Printer`, so they exercise the same contract from its callers.

## Test index

Generated from each module's docstring; see [../README.md](../README.md).

<!-- inventory:tests:start -->

| File | Tests | Covers |
|------|-------|--------|
| `test_common_output.py` | 7 | Tests for common/output.py Printer — the shared style contract. |

<!-- inventory:tests:end -->

## Notes

- `test_common_output.py` loads `common/output.py` by absolute path rather than importing
  `common`, so it does not depend on the repository root that `tests/conftest.py` puts on
  `sys.path`. This directory carries no `conftest.py` of its own.
- Python human status writes to standard error and standard output is reserved for
  `--json` payloads, so assertions on status lines read standard error.
