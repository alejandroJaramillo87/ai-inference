# tests/hardware

The workstation tier: tests that need the RTX 5090, the Ryzen 9950X, host RAM or
`/mnt/ai-data`, and are therefore deselected by default and run only where those exist.
The suites prove the platform the inference services run on: the GPU, the CPU's AVX-512
flags, host RAM, the data volume, and the Python environment's agreement with `uv.lock`.

## Tiers, markers and the rule

Every test carries exactly one tier marker, at least one resource marker and exactly one
subsystem marker, and `test_markers.py` enforces all three, plus that every `hw_*` marker
appears in `addopts` so an environment without the hardware deselects rather than fails on
collection.

| Marker | Means |
|--------|-------|
| `hw_smoke` | under five minutes total, no model downloads, temporary-directory writes only; the before-every-session gate |
| `hw_full` | may allocate near-capacity VRAM, RAM and disk; per verification phase and after an environment change |
| `gpu`, `cpu`, `ram`, `ssd` | the resource exercised |
| `platform` | the subsystem proved; `make hardware-tests SUITE=platform` selects on it, combined with a tier |

**A test fails rather than skips when the hardware it exists to prove is absent.** The
`cuda` fixture asserts `torch.cuda.is_available()`. The one opt-in is the huge-page pool
check in `test_ram.py`, which runs only with `HW_HUGEPAGES=1` because the `llama-cpu`
service also runs without the pool. Modules import without torch so torch-free collection
stays clean; the heavy imports live inside the tests.

`conftest.py` provides the `torch` and `cuda` fixtures and `AI_DATA_ROOT`. Before handing
over the device, `cuda` collects garbage, empties the cache, and warns with any bytes still
allocated. pytest lists that warning under the test that inherited the bytes, which points
at the test before it as the one holding a reference.

## Running

```bash
uv run --no-sync pytest -m hw_smoke tests/hardware/ -v     # session-start gate
uv run --no-sync pytest -m hw_full tests/hardware/ -v      # per verification phase
make hardware-tests HW=full SUITE=platform                 # one tier of one subsystem
```

Everything here is a GPU consumer, so the one-job-at-a-time rule in `AGENTS.md` applies
across every worktree. `--no-sync` is deliberate: it runs what `.venv` already holds
instead of re-resolving, with no network and no writes. Its cost is that nothing
reconciles `.venv` with `uv.lock` either, so a pin that leaves the lock stays installed;
`test_venv_lock.py` is the smoke-tier check that names such a stray, and `make install` is
the repair.

<!-- inventory:tests:start -->

| File | Tests | Covers |
|------|-------|--------|
| `test_cpu.py` | 1 | CPU hardware suite (WI-3): Zen 5 feature flags at the smoke tier. |
| `test_gpu.py` | 4 | GPU/VRAM hardware suite (WI-3): sm_120 presence and bf16 compute at the smoke tier; near-capacity allocation at the full tier. |
| `test_markers.py` | 3 | Marker invariants for the hardware suites (WI-3): every test in tests/hardware/ carries exactly one tier marker (hw_smoke or hw_full), at least one resource marker (gpu, cpu, ram, ssd) and exactly one subsystem marker (platform), and every hardware-gated marker declared in pyproject.toml is deselected by addopts. |
| `test_ram.py` | 2 | Host-RAM hardware suite (WI-3): huge pages and pinned buffers at the smoke tier. |
| `test_ssd.py` | 1 | SSD/storage hardware suite (WI-3): the /mnt/ai-data mount layout at the smoke tier. |
| `test_venv_lock.py` | 1 | Environment drift suite (WI-3): every distribution installed in the interpreter's site-packages is one uv.lock names at a locked version, at the smoke tier. |

<!-- inventory:tests:end -->

The tiers and the `make quality-full` gate that runs them are described in
[../../docs/testing/hardware-tiers.md](../../docs/testing/hardware-tiers.md).
