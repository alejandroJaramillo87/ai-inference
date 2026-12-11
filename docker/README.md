# docker

Build contexts and entrypoints, one directory per service. The orchestration lives one level
up, in `docker-compose.inference.yaml` at the repository root — it is the source of truth for
ports, volumes, and resource limits, and a document that disagrees with it is the document
that is wrong.

## Layout

<!-- inventory:dirs:start -->

| Directory | Holds |
|-----------|-------|
| [llama-cpu/](llama-cpu/README.md) | The build context for `llama-cpu`, the low-latency CPU inference service: the Dockerfile, the entrypoint it runs, and the huge-page interceptor library it compiles in. |
| [llama-gpu/](llama-gpu/README.md) | The build context for `llama-gpu`, the GPU llama.cpp inference service: the multi-stage Dockerfile that compiles llama.cpp with CUDA for the RTX 5090, and the entrypoint that starts `llama-server` from the environment. |
| [vllm-gpu/](vllm-gpu/README.md) | The build context for `vllm-gpu`, the high-throughput batch serving service: the Dockerfile that installs the official vLLM cu130 wheel into a hardened CUDA runtime image, and the entrypoint that starts the server from the environment. |

<!-- inventory:dirs:end -->

Each directory's README lists its Dockerfiles and entrypoints and names the compose file
that builds from it.

## Traps

**`make clean` and `make prune` differ in scope.** `make clean` is scoped to the inference
stack; `make prune` is host-wide and destructive.

**Only one GPU consumer runs at a time.** `llama-gpu` and `vllm-gpu` contend for the same
card. `make up` refuses to start one while the other is running; `make down <service>`
stops one.

## Entry points

```bash
make up llama-cpu    # start a service by name; make help lists the targets
```

## Where the real docs live

[../docs/sandbox/](../docs/sandbox/) documents the compose topology and one overview per
service.
