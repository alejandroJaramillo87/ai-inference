# Local LLM inference

Containerized LLM inference on one workstation, an RTX 5090 and an AMD Ryzen 9950X:
llama.cpp on the CPU for latency, and llama.cpp or vLLM on the GPU, each serving an
OpenAI-compatible API. Around the services sit the Claude Code tooling that agent sessions use against this
repository, the scripts that provision and update the host, and the BIOS, OS and hardware
tuning the services were measured under. Every service is containerized and pinned, and
the Python environment is managed with uv.

## What is here

| Part | What it does | Start at |
|------|--------------|----------|
| Inference services | `llama-cpu`, `llama-gpu` and `vllm-gpu` serve published models, all defined in `docker-compose.inference.yaml` and started by name with `make up <service>`; the two GPU services do not run together | [docker/README.md](docker/README.md), [docs/inference/README.md](docs/inference/README.md) |
| Huge-page test bed | The `LD_PRELOAD` library the `llama-cpu` image compiles in, which backs large model mappings with 2MB huge pages, with its own tests | [docker/llama-cpu/hugepages/README.md](docker/llama-cpu/hugepages/README.md) |
| Agent tooling | The Claude Code roles, commands, skills and permission policy under `.claude/`, and the tool-call guard its hook runs; sessions run off the workstation | [docs/agents/README.md](docs/agents/README.md), [AGENTS.md](AGENTS.md) |
| Host provisioning and updates | The NVIDIA driver, CUDA, cuDNN, Docker, the data SSD, security hardening and the uv-managed Python environment | [scripts/README.md](scripts/README.md), [docs/os/README.md](docs/os/README.md) |
| Tuning | BIOS, OS and hardware configuration, and the measured effect of each optimization | [docs/optimizations/README.md](docs/optimizations/README.md) |

`make help` lists every target, generated from `make/*.mk`.

## Where to read

- **To change the repository**, read [docs/README.md](docs/README.md), the knowledge base.
  It is organized with agents as its first readers: one directory per topic, each with a
  README that indexes its pages, and every table of directories or pages rendered from the
  tree.
- **To work here as an agent, or with one**, read [AGENTS.md](AGENTS.md) first. It carries
  the operating rules and routes every question to the document that owns it.
- **To find code**, use the layout table below; every directory it names has a README.

## Layout

Every top-level directory carries a README that says what it holds, what consumes it, its
entry points and its traps.

<!-- inventory:dirs:start -->

| Directory | Holds |
|-----------|-------|
| [common/](common/README.md) | The shared Python substrate under the repository's scripts: one module, `output.py`, whose `Printer` renders the status vocabulary of `.styles/PYTHON_OUTPUT_STYLE.md`. |
| [docker/](docker/README.md) | Build contexts and entrypoints, one directory per service. |
| [docs/](docs/README.md) | The knowledge base for changing this repository, organized with agents as its first readers: every topic has one directory that owns it, that directory's README indexes its pages, and the tables that list directories or pages are rendered from the tree so they cannot drift. |
| [make/](make/README.md) | The Makefile fragments, one per subject, that the root `Makefile` includes. |
| [scripts/](scripts/README.md) | Operational tooling: workstation provisioning and updates (host-side), the agent tool-call guard (run in agent sessions) and the documentation gates. |
| [tests/](tests/README.md) | The whole-repository pytest suite: unit tests for the `common/` package, the shell scripts under `scripts/` driven as subprocesses, the agent tooling and Make targets, the documentation gates, static checks of the inference compose file and `vllm-gpu` image, and a hardware tier that runs only on the workstation. |

<!-- inventory:dirs:end -->

## History

Until 2026-12-10 this repository also held a training tier, an interpretability tier, a
Rust inference harness, a Docusaurus documentation site, and the Gemma 4 model references
they shared. They were removed to leave an inference repository, and nothing replaced
them. Every removed file is still readable at commit `b6402ab`, the last commit before the
removal:

```bash
git show b6402ab:<path>
git checkout b6402ab -- <dir>
```

The first prints one file. The second restores one directory into the working tree and
stages it, without committing anything.

On 2026-12-11 the agent tooling was cut down to `.claude/` and the guard its hook runs,
because agent sessions run off the workstation: the containerized agent sandbox and its
egress proxy, the OpenCode configuration, the RunPod spend tooling, and the make targets
that drove them were removed. They are readable the same way at commit `8c228cb`, the last
commit that holds them.

## License

MIT
