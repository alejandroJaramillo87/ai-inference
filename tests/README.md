# tests

The whole-repository pytest suite: unit tests for the `common/` package, the shell scripts
under `scripts/` driven as subprocesses, the agent tooling and Make targets, the
documentation gates, static checks of the inference compose file and `vllm-gpu` image, and
a hardware tier that runs only on the workstation. `make test` runs everything but the
hardware tier, in the sandbox and on the workstation alike.

## Layout

One directory per subject. The table is generated from each directory's README, and
`make quality` holds it to the tree, so a test directory without a README fails the gate.

<!-- inventory:dirs:start -->

| Directory | Holds |
|-----------|-------|
| [agents/](agents/README.md) | Fixtures and tests for the agent guardrail and workflow scripts in `scripts/agents/`. |
| [common/](common/README.md) | Unit tests for the `common/` package: the `Printer` status contract in `common/output.py` and the observability subpackage `common/obs/`. |
| [docs/](docs/README.md) | Unit tests for the documentation gates in `scripts/docs/`, all of which run in `make quality` as standalone scripts as well as under pytest here. |
| [hardware/](hardware/README.md) | The workstation tier: tests that need the RTX 5090, the Ryzen 9950X, host RAM, `/mnt/ai-data`, a real checkpoint or the built rust-harness binary, and are therefore deselected by default and run only where those exist. |
| [interp/](interp/README.md) | The unit and branch tests for the interpretability tier in `interp/`: the probe toolkit and its capture contract, activation harvesting and SAE training, steering, organisms with their seal and locality checks, the report envelope, and every CLI handler driven in process through the real parser. |
| [models/](models/README.md) | Tests for the Gemma 4 header transcribers in `scripts/models/`. |
| [setup/](setup/README.md) | Tests for the one-time provisioning scripts in `scripts/setup/`. |
| [training/](training/README.md) | The unit and branch tests for the training tier in `training/`: recipes and their validation, the data pipeline, the training loop and its resume guarantees, the SFT and export paths, the CLI handlers, and the D9/D10 operational pieces. |
| [utils/](utils/README.md) | Tests for the host-environment reporters in `scripts/utils/`. |

<!-- inventory:dirs:end -->

`conftest.py` at this level puts the repository root on `sys.path`, moves `tmp_path` onto
an executable filesystem when the default is `noexec`, prints the `[TIER]` line, and
provides `repo_root`, `fixtures_dir`, `fake_bin` and `run_script`.

## Tiers and markers

The suite has two environment tiers and two hardware tiers.

**Environment tiers** are decided by whether torch imports. No test in the default
selection needs torch, so both tiers run the same tests; torch decides only whether the
hardware tier can reach the GPU. `tests/conftest.py` prints the determining fact beside
the summary:

```
[TIER] sandbox: torch absent, so the hardware tier cannot reach the GPU from this environment.
        Hardware tier: make quality-full, on the workstation
[TIER] full: torch present, so the hardware tier can run where the hardware exists.
```

**Hardware tiers** are the two `hw_*` markers in `pyproject.toml`, carried only by
`hardware/`: `hw_smoke` (under five minutes, no model downloads, the session-start gate)
and `hw_full` (near-capacity VRAM, per verification phase). Each hardware test also
carries at least one resource marker (`gpu`, `cpu`, `ram` or `ssd`) and the `platform`
subsystem marker. `addopts` deselects both tiers by default.

## Traps

**A green `make test` proves nothing about the hardware.** Both hardware tiers are
deselected by default, in either environment tier; only `make quality-full` or
`make hardware-tests`, on the workstation, runs them.

**A command-line `-m` replaces `addopts` rather than adding to it.** So `-m gpu` silently
re-enables both hardware tiers. Opt in deliberately with `-m hw_smoke` or `-m hw_full`.

## Entry points

```bash
make quality-full           # the gate, the suite, and hw_smoke (workstation only)
make quality-full HW=full   # ... and hw_full
make test                   # the whole suite, in either environment
pytest tests/common -v      # one directory
pytest -m hw_smoke          # workstation only
```

`make quality-full` and `make hardware-tests` are the only commands that cover a hardware
tier. Both refuse to run in a sandbox, and refuse on a torch-free environment where the
hardware tier could not reach the GPU. `make test` runs the same way in a contained agent sandbox as on the
workstation: `make/quality.mk` branches on the `AI_SANDBOX` variable set by the sandbox
image, dropping the `uv run --no-sync` prefix so pytest comes from `/opt/pyenv`, built
from `uv.lock`.

## Where the real docs live

- [../docs/testing/README.md](../docs/testing/README.md) — the testing strategy: the three
  commands, the layers, and what each proves
- [../docs/testing/test-suite.md](../docs/testing/test-suite.md) — pytest as configured:
  markers, the `[TIER]` line, the coverage ratchet, and how these READMEs are generated
- [../docs/testing/hardware-tiers.md](../docs/testing/hardware-tiers.md) — the workstation
  tiers and the `make quality-full` gate that runs them
- [../pyproject.toml](../pyproject.toml) — `[tool.pytest.ini_options]`, the marker
  definitions, and the coverage floor
