---
name: doc-audit-storage-tree-sources
description: The /mnt/ai-data directory tree has two enumerators and several run-time creators, not one source — check all of them before reporting a missing directory as drift
metadata:
  type: reference
verified: 2026-12-10
stale_when: setup_data_ssd.sh's DIRS array becomes the sole creator (the benchmark scripts stop creating their results directories and no compose file bind-mounts a /mnt/ai-data path rw), or storage_check.sh stops keeping its own per-tier lists
---

Claims about the `/mnt/ai-data` tree must be cross-checked against **two** enumerations,
which are maintained separately and can disagree:

1. `scripts/setup/setup_data_ssd.sh` — the `DIRS` array (provisioning).
2. `scripts/utils/storage_check.sh` — the per-tier `for ... in` loops over `models/`,
   `benchmarks/` and `cache/` (reporting).

These are paths on the data drive, not in the repository.

Directories can also appear at run time. `scripts/benchmark/benchmark_gpu.sh` and
`scripts/benchmark/test_perplexity.sh` `mkdir -p` their results directory under
`benchmarks/` (overridable with `BENCH_RESULTS_DIR`), and `docker-compose.inference.yaml`
bind-mounts `benchmarks/nsys` read-write into `llama-gpu` and `vllm-gpu`, which Docker
creates on the host if it is absent. A directory missing from `DIRS` is therefore not
automatically a doc error — check for a run-time creator before reporting.
