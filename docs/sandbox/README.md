# Sandbox

How the inference containers on this workstation are contained: what each is allowed to
touch, and why. One page states the architecture and the threat model; the rest walk one
Dockerfile or the compose file each, line by line.

## Pages

<!-- inventory:pages:start -->

| Document | Covers |
|----------|--------|
| [docker_compose_overview.md](docker_compose_overview.md) | Explanation of the multi-service AI inference orchestration implemented in docker-compose.inference.yaml, detailing security sandboxing, resource isolation, and defense-in-depth strategies for the AMD Ryzen 9950X + RTX 5090 AI experiments. |
| [docker_llama_cpu_overview.md](docker_llama_cpu_overview.md) | Explanation of the AMD Zen 5 optimized Dockerfile for CPU-based AI model inference on the AMD Ryzen 9950X workstation, detailing the multi-stage build process, cpu_optimizer integration, and AVX-512 performance optimizations. |
| [docker_llama_gpu_overview.md](docker_llama_gpu_overview.md) | Explanation of the RTX 5090 Blackwell optimized Dockerfile for GPU-accelerated AI model inference on the AI workstation, detailing the multi-stage build process, CUDA 13.0.2 integration, and Blackwell architecture compilation. |
| [docker_vllm_gpu_overview.md](docker_vllm_gpu_overview.md) | Explanation of the RTX 5090 Blackwell optimized vLLM Dockerfile for GPU-accelerated model inference on the AI workstation, detailing the single-stage image build, the vLLM 0.30.0 official cu130 wheel install, and Blackwell architecture settings. |
| [security-architecture.md](security-architecture.md) | How the inference services are contained on this workstation: what each container is allowed to touch, and why. |

<!-- inventory:pages:end -->

Where a page disagrees with the Dockerfile or compose file it describes, the file is
correct and the page is the bug. Every `Dockerfile*` under `docker/` and every
`docker-compose.*.yaml` at the root is walked by exactly one page here. Agent sessions are
not among these containers: they run off the workstation, as the
[Execution environment (agents)](../../AGENTS.md#execution-environment-agents) section of
`AGENTS.md` states.

## Related documentation

- [../../docker/README.md](../../docker/README.md) — the images themselves
- [../os/README.md](../os/README.md) — the Docker installation the containers run on
