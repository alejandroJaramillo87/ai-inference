# Inference stack tests

Tests for the inference services' build, compose and make definitions: the `vllm-gpu`
service's tmpfs mounts in `docker-compose.inference.yaml`, the package pins in
`docker/vllm-gpu/Dockerfile.vllm-gpu`, and the `make up <service>` and `make status`
targets.

Two modules read the files as text or YAML and assert on what they declare. The make
module runs the targets against a fake `docker` on PATH that records its arguments.
Nothing here builds an image, starts a container, or touches the GPU, so the directory
runs in an agent session off the workstation. Whether the running service behaves as declared is a
host-side question: the healthcheck and benchmark evidence the human reports back, not
this suite.

## Test index

Generated from each module's docstring; see [../README.md](../README.md).

<!-- inventory:tests:start -->

| File | Tests | Covers |
|------|-------|--------|
| `test_inference_compose.py` | 1 | The vllm-gpu service's tmpfs mounts, held to what its JIT compilers need. |
| `test_make_services.py` | 20 | `make up <service>`, `make down` and `make status`, held to one GPU service at a time. |
| `test_vllm_image_pins.py` | 3 | The vllm-gpu image pins every package its serving contract depends on. |

<!-- inventory:tests:end -->

## Notes

- Each module states the incident behind it, by known-bug id: KB-100 for the vLLM and
  transformers pin pair, KB-101 for the noexec JIT cache. The entries are in
  [../../docs/verification/bugs/known-bugs.md](../../docs/verification/bugs/known-bugs.md).
- `test_vllm_image_pins.py` also holds the Dockerfile's header comment to its `ARG`
  values, so a version bump that edits one and not the other fails here.
- `pyyaml` is the only third-party import, and it is in the `sandbox` dependency group so
  a torch-free environment collects the directory.
