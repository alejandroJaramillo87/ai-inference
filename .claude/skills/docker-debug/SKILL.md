---
name: docker-debug
description: Container debugging runbook for this inference stack — per-service healthcheck endpoints, common CUDA/driver failure signatures, log locations, and the safe restart procedure. Use when a service is unhealthy or failing to start.
---
# Docker debugging runbook

For the llama.cpp / vLLM stack defined in `docker-compose.inference.yaml`.

> Execution environment: an agent session runs off the workstation, under the "Execution
> environment (agents)" section of `/AGENTS.md`, so it cannot reach the host Docker daemon,
> the services, or the GPU. Every diagnostic and restart command in this runbook is executed
> by the human on the workstation. The agent supplies the exact command, waits for the pasted output or
> logs, and matches the failure signatures below against what the human reports.

## Services and healthchecks

Ports are published on the loopback interface only. Each service publishes the port it
listens on (`127.0.0.1:<port>:<port>`).

| Service | Port | Healthcheck |
|---------|------|-------------|
| llama-cpu | 8001 | `curl -f http://localhost:8001/v1/health` |
| llama-gpu | 8002 | `curl -f http://localhost:8002/v1/health` |
| vllm-gpu | 8003 | `curl -f http://localhost:8003/health` |

Each service starts by name: `make up llama-cpu`, `make up llama-gpu` or `make up vllm-gpu`.
The two GPU services never run together: `make up` refuses to start one while the other is
running, and `make down <service>` stops and removes one. `make restart` restarts only the
running services, so it cannot bring a stopped GPU service back beside the other.

Start with `make status` for the compose-level health summary, which reports a service with
no container as `[SKIP]`, and `make health` for each service's reply and HTTP status.

## Common CUDA / driver failure signatures

- `CUDA error: no kernel image is available for execution` — image built for the wrong
  compute capability; the RTX 5090 is Blackwell (sm_120). Rebuild the GPU image.
- `CUDA driver version is insufficient for CUDA runtime version` — host NVIDIA driver older
  than the container's CUDA toolkit; update the host driver.
- `could not select device driver "nvidia"` — NVIDIA Container Toolkit not wired into
  Docker; check `nvidia-smi` on the host and the runtime config.
- vLLM OOM at load — model + KV cache exceeds 32GB VRAM; reduce context length,
  `--gpu-memory-utilization`, or quantization.
- vLLM exits at startup, before loading, because free VRAM is below its
  `--gpu-memory-utilization` share (0.85 of the card by default) — another process holds the
  GPU. Usually a loaded llama-gpu, which `make up` refuses to start beside it; `nvidia-smi`
  on the host names anything else.

## Log locations

- Follow logs: `make logs`, or per-service `make logs-gpu` / `make logs-cpu` /
  `make logs-vllm`.
- Raw: `docker logs <container>` (`llama-cpu`, `llama-gpu`, `vllm-gpu`).
- Compose `*.log` files are git-ignored.

## Safe restart procedure

1. Confirm which service is unhealthy (`make status`); do not restart the whole stack for a
   single failure.
2. Restart just that service: `docker compose -f docker-compose.inference.yaml restart <service>`.
3. If a config or image changed, `make down` then `make up <service>` (or `make rebuild` for a
   from-scratch image build). `make reset` is the full stop-clean-rebuild cycle.
4. Never `docker system prune` / `docker volume rm` to "fix" a hang — those are guarded
   `ask` actions and destroy state; diagnose from logs first.
