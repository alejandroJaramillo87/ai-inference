# docker

Build contexts and entrypoints, one directory per service. The orchestration lives one level
up, in the compose files at the repository root — those are the source of truth for ports,
volumes, and resource limits, and a document that disagrees with them is the document that is
wrong.

## Layout

<!-- inventory:dirs:start -->

| Directory | Holds |
|-----------|-------|
| [agents/](agents/README.md) | The build context for the contained agent session: the agent image, its egress proxy, and the OpenCode configuration the image copies in. |
| [llama-cpu/](llama-cpu/README.md) | The build context for `llama-cpu`, the low-latency CPU inference service: the Dockerfile, the entrypoint it runs, and the huge-page interceptor library it compiles in. |
| [llama-gpu/](llama-gpu/README.md) | The build context for `llama-gpu`, the GPU llama.cpp inference service: the multi-stage Dockerfile that compiles llama.cpp with CUDA for the RTX 5090, and the entrypoint that starts `llama-server` from the environment. |
| [vllm-gpu/](vllm-gpu/README.md) | The build context for `vllm-gpu`, the high-throughput batch serving service: the Dockerfile that installs the official vLLM cu130 wheel into a hardened CUDA runtime image, and the entrypoint that starts the server from the environment. |

<!-- inventory:dirs:end -->

Each directory's README lists its Dockerfiles and entrypoints and names the compose file
that builds from it.

## Traps

**Not every stack starts with `make up`.** The agent sandbox uses a separate compose file and
is deliberately excluded — it is an interactive tool, not a service. `make clean` is scoped
and leaves the agent sandbox alone; `make prune` is host-wide and destructive.

**Only one GPU consumer runs at a time.** `llama-gpu` and `vllm-gpu` contend for the same
card.

**The agent sandbox image is built from `uv.lock`.** See [agents/](agents/README.md) for what
forces a rebuild and why its egress is an allowlist.

## Entry points

```bash
make up                  # the inference services
make agent-sandbox-build # rebuild the agent sandbox
```

## Where the real docs live

[../docs/sandbox/](../docs/sandbox/) documents the compose topology and one overview per
service, including [../docs/sandbox/agent-sandbox.md](../docs/sandbox/agent-sandbox.md) for
the contained agent environment.
