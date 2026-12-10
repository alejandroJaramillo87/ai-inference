# Python dependency reference

Reference for the Python dependency set of the AI workstation. uv manages the environment
from a single `pyproject.toml` with standard `[project]` metadata, exact version pins, a
CUDA-specific PyTorch index, and two dependency groups: `dev` and `sandbox`. The lock file
is `uv.lock`; it replaces the deleted `poetry.lock`.

That one file serves two interpreters. The host environment installs everything; the agent
image installs the two groups alone. [Which environment installs
what](#which-environment-installs-what) maps the groups onto their consumers.

## Table of Contents

<!-- toc:start -->

1. [Layout of pyproject.toml](#layout-of-pyprojecttoml)
2. [Exact-pin policy](#exact-pin-policy)
3. [Core runtime dependencies](#core-runtime-dependencies)
4. [PyTorch and the CUDA index](#pytorch-and-the-cuda-index)
5. [The dev dependency group](#the-dev-dependency-group)
6. [The sandbox dependency group](#the-sandbox-dependency-group)
7. [Default groups](#default-groups)
8. [Which environment installs what](#which-environment-installs-what)
9. [Common tasks](#common-tasks)
10. [Version history](#version-history)
11. [Next steps](#next-steps)

<!-- toc:end -->

## Layout of pyproject.toml

The file uses standard PEP 621 `[project]` metadata and uv-specific tables:

| Table | Purpose |
|-------|---------|
| `[project]` | Name, version, `requires-python`, and the runtime `dependencies` list |
| `[dependency-groups]` | The `dev` and `sandbox` groups |
| `[tool.uv]` | uv settings, including `package = false` and `default-groups` |
| `[[tool.uv.index]]` | The `pytorch-cu130` CUDA wheel index |
| `[tool.uv.sources]` | Binds `torch` and `torchvision` to that index |
| `[tool.pytest.ini_options]` | Test discovery, the hardware-tier deselection, and the registered markers |
| `[tool.mypy]` | The directories `mypy` checks |
| `[tool.coverage.run]`, `[tool.coverage.report]` | The measured source and the coverage floor |
| `[tool.ruff]` | Linter and formatter configuration |

`requires-python` is `>=3.12,<3.13`. The interpreter is pinned to 3.12 in
`/.python-version`.

`package = false` declares the repository a workspace of scripts rather than an installable
distribution: there is no project to install, only its dependencies. The agent image never
brings the `[project]` dependencies in, because `--only-group` installs the named groups
and nothing else.

## Exact-pin policy

Every direct dependency uses an exact `==` pin. Change a dependency by editing its pin in
`pyproject.toml`, refreshing the lock, and re-running the acceptance checks, one change at a
time, per the pin-then-fix-then-update rule in `AGENTS.md`. The repository keeps only the
packages its surviving code imports: a dependency with no importer is removed rather than
carried.

## Core runtime dependencies

Apart from the PyTorch pair, the runtime list serves one consumer:
`scripts/benchmark/server-bench.py`, the llama.cpp throughput benchmark that
`benchmark_cpu.sh` and `benchmark_gpu.sh` drive on the host.

| Package | Version | Role |
|---------|---------|------|
| `datasets` | 5.0.0 | Loads the benchmark's prompt set from the Hub |
| `matplotlib` | 3.11.0 | Plots prompt and generation timings |
| `numpy` | 2.4.6 | Array operations over the timings |
| `requests` | 2.34.2 | HTTP client against the server under test |
| `tqdm` | 4.68.4 | Concurrent request dispatch with progress (`thread_map`) |

## PyTorch and the CUDA index

The `torch` and `torchvision` pair is a first-class part of the runtime `dependencies` list,
pinned exactly and resolved from a CUDA-specific index rather than PyPI:

| Package | Version |
|---------|---------|
| `torch` | 2.13.0 |
| `torchvision` | 0.28.0 |

`torchaudio` was previously part of this set but is no longer a dependency: it is unused in
the codebase and has no release past 2.11.0, so it cannot pair with `torch` 2.13.0.

`[[tool.uv.index]]` declares the `pytorch-cu130` index at
`https://download.pytorch.org/whl/cu130` with `explicit = true`. `[tool.uv.sources]` binds
both packages to that index. Because the index is explicit, only these packages
resolve from it; all other dependencies resolve from PyPI. uv records the exact CUDA wheels
in `uv.lock` and installs them during `uv sync`.

torch is what the hardware tier's GPU tests take from a fixture
(`tests/hardware/conftest.py`), and what `make quality-full` probes for before it runs.
This governs the host environment. `/docker/vllm-gpu/Dockerfile.vllm-gpu` resolves torch
elsewhere on purpose, with `uv pip install` rather than `uv sync`: it installs from the
same cu130 index through `--torch-backend`, at the version its pinned vLLM wheel requires.
Since vLLM 0.30.0 that is the 2.13.0 pinned here; when the vLLM pin moves, its torch can
differ from the lock's again, which is the intended state rather than drift. See [Which
environment installs what](#which-environment-installs-what).

The system CUDA 13.0.88 toolkit runs the cu130 wheels by CUDA backward compatibility. See
[pytorch_cuda_update_guide.md](pytorch_cuda_update_guide.md) for the update procedure.

## The dev dependency group

The `dev` group holds development-only tools:

| Package | Version | Role |
|---------|---------|------|
| `pytest` | 9.1.1 | Test framework |
| `pytest-xdist` | 3.8.0 | Parallel test execution |
| `pytest-cov` | 7.1.0 | Coverage reporting |
| `ruff` | 0.15.21 | Linter and formatter |
| `mypy` | 2.3.0 | Static type checking |
| `types-pyyaml` | 6.0.12.20250915 | Type stubs for PyYAML |
| `shellcheck-py` | 0.11.0.1 | Shell linter, pinned as a Python wheel |

`shellcheck-py` supplies the shellcheck binary the quality gate runs.
`/docker/agents/Dockerfile.agents` deliberately omits the apt `shellcheck` package so this
pinned wheel is the only shellcheck on `PATH`, and the sandbox therefore runs the same
version as the workstation.

`black` is no longer a dependency. `ruff format` replaces it, and `ruff` targets Python
3.12 (`target-version = "py312"`). `make lint` runs `ruff check .` and `make format` runs
`ruff format .`.

## The sandbox dependency group

The `sandbox` group is what a torch-free environment needs beyond `dev` to collect and run
the suite. A contained agent session has no GPU, so installing torch there would cost a
multi-gigabyte download for nothing the default selection runs.
`/docker/agents/Dockerfile.agents` bakes the group into the agent image.

| Package | Version | Role |
|---------|---------|------|
| `pyyaml` | 6.0.3 | YAML parsing; `tests/inference/` reads the inference compose file with it |

The core list carries `pyyaml` only transitively, through `datasets`, so the group pins it
directly. A package pinned exactly in two sections must carry one version in both, and
`/scripts/docs/check_group_pin_parity.py` holds that: `uv.lock` guarantees one resolution
is internally consistent, but it cannot see two literal `==` strings in `pyproject.toml`
disagree.

Install the sandbox tier with:

```bash
uv sync --only-group dev --only-group sandbox
```

## Default groups

`[tool.uv]` names every group as a default:

```toml
default-groups = ["dev", "sandbox"]
```

This exists so that a bare `uv sync` cannot be destructive. uv installs the default groups
and **removes** everything else, so under the stock default of `dev` alone the command would
uninstall `pyyaml`, and the `tests/inference/` modules would fail collection on a missing
import. Naming both groups makes the reflexive repair command safe. The tier provisioners
narrow the set explicitly instead (`make/agents.mk`, and `--only-group` in the agent image).

`make install` runs `uv sync --all-groups`, which is the same set stated explicitly.

## Which environment installs what

One `pyproject.toml` and one `uv.lock` serve two interpreters.

Environments that sync from the lock file:

| Environment | Interpreter | Command |
|-------------|-------------|---------|
| Host workstation | `/.venv` | `uv sync --all-groups` (`make install`) |
| `/docker/agents/Dockerfile.agents` | `/opt/pyenv` | `uv sync --active --frozen --only-group dev --only-group sandbox` |

The agent image uses `--only-group` rather than `--group` because the latter adds the groups
*to* the `[project]` dependencies, which would pull torch and the whole CUDA stack into an
image that is deliberately torch-free. It is also the image whose interpreter uv downloads,
which is why it sets `UV_PYTHON_INSTALL_DIR`.

Environments that do not use the lock file:

| Environment | Interpreter | Why |
|-------------|-------------|-----|
| `/docker/vllm-gpu/Dockerfile.vllm-gpu` | `/opt/venv` | `uv pip install vllm --torch-backend=cu130`, whose wheel requires its own torch (2.13.0 at vLLM 0.30.0) and its own transformers |

The deviation is deliberate and recorded as a comment in the Dockerfile itself.

Environments with no Python at all: `/docker/llama-cpu/Dockerfile.cpu`, the runtime stage of
`/docker/llama-gpu/Dockerfile.llama-gpu`, and `/docker/agents/proxy/Dockerfile.proxy`. The
llama-gpu builder installs `python3` as a llama.cpp build dependency, and none of it survives
into the runtime stage. The inference engines are compiled binaries; Python drives them from
outside the container.

The host `.venv` is never copied into an image. `/.dockerignore` excludes it, because the
images build their own from `pyproject.toml` and `uv.lock`.

## Common tasks

```bash
# Sync the environment (all groups)
make install

# Update dependencies (lock upgrade, sync, verify)
make update

# Run tests, lint, and format
make test
make lint
make format

# Add or bump a dependency: edit the pin in pyproject.toml, then
uv lock
uv sync --all-groups

# Show the resolved dependency tree
uv tree
```

Commit `uv.lock` with every dependency change. Do not edit `uv.lock` by hand.

## Version history

The environment was modernized to current majors one group at a time, re-running the
acceptance checks after each bump; `torch` moved to 2.13.0 on the cu130 index
(`torchvision` 0.28.0, `torchaudio` dropped as unused with no release past 2.11).

On 2026-12-10 the repository was cut down to inference, and the environment with it: the
`interp` and `training` groups, the `quant` extra, the build-time torch entries, and every
core package only the removed tiers imported were deleted. The previous `pyproject.toml` is
readable at commit `b6402ab`.

## Next steps

- Review [setup_python.md](setup_python.md) for environment setup and host cleanup.
- See [pytorch_cuda_update_guide.md](pytorch_cuda_update_guide.md) for the CUDA build
  update procedure.
- See [gpu-stack/README.md](../gpu-stack/README.md) for the GPU software stack.

---

*Last updated: 2026-12-10*
