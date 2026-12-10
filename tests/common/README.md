# common package tests

Unit tests for the `common/` package: the `Printer` status contract in `common/output.py`.
The directory mirrors the package it tests, one module per source module.

Nothing here touches the GPU, Docker, or a running service, so the whole directory runs in
a contained agent sandbox.

The sibling `tests/docs/` suite covers the documentation gates in `scripts/docs/`, and
`tests/utils/` covers the host-environment reporters in `scripts/utils/`. Both drive
scripts that print through `Printer`, so they exercise the same contract from its callers.

## Test index

Generated from each module's docstring; see [../README.md](../README.md).

<!-- inventory:tests:start -->

| File | Tests | Covers |
|------|-------|--------|
| `test_common_output.py` | 10 | Tests for common/output.py Printer — the shared style contract. |
| `test_obs_audit.py` | 7 | Unit tests for the layer 2 resource audit hook (roadmap OBS-6). |
| `test_obs_catalog.py` | 16 | Unit tests for the run catalog and runs subcommand (roadmap OBS-9). |
| `test_obs_catalog_corpus.py` | 5 | Catalog tests against observability output the rust harness really wrote. |
| `test_obs_context.py` | 6 | Unit tests for run-context capture (roadmap OBS-7). |
| `test_obs_core.py` | 19 | Unit tests for the observability logging core (roadmap OBS-1). |
| `test_obs_dispatch.py` | 9 | Unit tests for the traced CLI dispatch (roadmap OBS-4). |
| `test_obs_failure.py` | 9 | Unit tests for structured failure records (roadmap OBS-5). |
| `test_obs_record_contract.py` | 9 | The Python obs writers against the cross-language record contract. |
| `test_obs_retention.py` | 14 | Unit tests for event-file retention (roadmap OBS-8). |
| `test_obs_runs.py` | 10 | The shared runs command surface (roadmap U5). |
| `test_obs_serve.py` | 17 | Unit tests for the live dashboard server (roadmap OBS-12). |
| `test_run_metrics_contract.py` | 13 | The harness metrics file against the Python readers that consume it. |

<!-- inventory:tests:end -->

## Notes

- `test_common_output.py` loads `common/output.py` by absolute path rather than importing
  `common`, so it does not depend on the repository root that `tests/conftest.py` puts on
  `sys.path`. This directory carries no `conftest.py` of its own.
- Python human status writes to standard error and standard output is reserved for
  `--json` payloads, so assertions on status lines read standard error.
