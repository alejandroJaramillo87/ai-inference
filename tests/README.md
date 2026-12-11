# tests

The whole-repository pytest suite: unit tests for the `common/` package, the shell scripts
under `scripts/` driven as subprocesses, the agent tooling and Make targets, the
documentation gates, static checks of the inference compose file and `vllm-gpu` image, and
a hardware tier that runs only on the workstation. `make test` runs everything but the
hardware tier, in an agent session and on the workstation alike.

## Layout

One directory per subject. The table is generated from each directory's README, and
`make quality` holds it to the tree, so a test directory without a README fails the gate.

<!-- inventory:dirs:start -->

| Directory | Holds |
|-----------|-------|
| [agents/](agents/README.md) | Tests for the agent tooling that remains: the tool-call guard in `scripts/agents/`, the permission policy and hooks in `.claude/settings.json`, and the Makefile worktree targets. |
| [common/](common/README.md) | Unit tests for the `common/` package: the `Printer` status contract in `common/output.py`. |
| [docs/](docs/README.md) | Unit tests for the documentation gates in `scripts/docs/`, all of which run in `make quality` as standalone scripts as well as under pytest here. |
| [hardware/](hardware/README.md) | The workstation tier: tests that need the RTX 5090, the Ryzen 9950X, host RAM or `/mnt/ai-data`, and are therefore deselected by default and run only where those exist. |
| [inference/](inference/README.md) | Tests for the inference services' build, compose and make definitions: the `vllm-gpu` service's tmpfs mounts in `docker-compose.inference.yaml`, the package pins in `docker/vllm-gpu/Dockerfile.vllm-gpu`, and the `make up <service>` and `make status` targets. |
| [setup/](setup/README.md) | Tests for the one-time provisioning scripts in `scripts/setup/`. |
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
tier. Both probe for torch first and refuse a torch-free environment, where the hardware
tier could not reach the GPU. `make test` runs the same way in every environment: pytest
comes from the project's `.venv` through `uv run --no-sync`, as the header of
`make/quality.mk` describes.

## Where the real docs live

- [../docs/testing/README.md](../docs/testing/README.md) — the testing strategy: the three
  commands, the layers, and what each proves
- [../docs/testing/test-suite.md](../docs/testing/test-suite.md) — pytest as configured:
  markers, the `[TIER]` line, the coverage ratchet, and how these READMEs are generated
- [../docs/testing/hardware-tiers.md](../docs/testing/hardware-tiers.md) — the workstation
  tiers and the `make quality-full` gate that runs them
- [../pyproject.toml](../pyproject.toml) — `[tool.pytest.ini_options]`, the marker
  definitions, and the coverage floor
