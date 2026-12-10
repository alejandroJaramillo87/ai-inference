# Hardware tiers

The workstation's share of the gate. It covers `make quality-full`, the two hardware tiers
it selects between, the subsystem marker that narrows a run, and the rule that a hardware
test fails rather than skips. Everything here is a GPU consumer, so the one-job-at-a-time
rule in `AGENTS.md` applies across every worktree.

## Table of Contents

<!-- toc:start -->

1. [`make quality-full`](#make-quality-full)
2. [The two tiers](#the-two-tiers)
3. [The subsystem](#the-subsystem)
4. [Related](#related)

<!-- toc:end -->

## `make quality-full`

`make quality` is the push gate and never runs pytest; `make test` runs the suite with the
hardware tiers deselected. `make quality-full` is the one command that runs all of it, on
the workstation:

```bash
make quality-full            # quality, then the suite, then the hw_smoke tier
make quality-full HW=full    # ... and the hw_full tier as well
```

`HW` selects the tier and is deliberately not named `TIER`, which `make worktree-<name>`
uses to mean how a venv is provisioned. Three refusals, all before any work is done. In a
contained agent sandbox the target does not run at all:

```
[ERROR] quality-full: this target requires the workstation
  Found: AI_SANDBOX is set, so there is no GPU, no /mnt/ai-data, and no running services.
  Solution: run the sandbox-executable half here, then run this on the workstation
  Command: make quality
```

On a workstation whose environment is the torch-free tier, where the hardware tier could
not reach the GPU:

```
[ERROR] quality-full: torch is not importable, so the hardware tier cannot reach the GPU
  Found: the environment is the torch-free sandbox tier; the run would report [TIER] sandbox
  Solution: provision the full environment
  Command: make install
```

And an `HW` value other than `smoke` or `full`. The target prints the serialization
reminder rather than enforcing it.

## The two tiers

| Tier | Selected by | Contents | When |
|------|-------------|----------|------|
| `hw_smoke` | `make quality-full`, or `pytest -m hw_smoke` | under five minutes total, no model downloads, temporary-directory writes only: the CPU's AVX-512 flags, the GPU's presence, sm_120 and a bf16 matmul, a pinned host buffer, the `/mnt/ai-data` layout, and the venv against `uv.lock` | before every verification session |
| `hw_full` | `HW=full`, or `pytest -m hw_full` | may allocate near-capacity VRAM, RAM and disk: today one test, a near-capacity VRAM allocation that must fail gracefully | per verification phase, and after any environment change (driver, image, lockfile) |

`tests/hardware/README.md` lists the tests themselves, generated from their modules.

## The subsystem

The tiers say how deep a run goes; the subsystem marker says which part of the tree it is
proving. Every hardware test carries exactly one, and there is one today: `platform`, the
workstation itself, which holds the WI-3 resource suites and the venv lock check.
`make hardware-tests` runs one tier, of one subsystem or of all of them:

```bash
make hardware-tests                          # the smoke tier, every subsystem
make hardware-tests HW=full SUITE=platform   # pytest -m "hw_full and platform"
```

`SUITE=all` is the default and drops the subsystem clause. The target carries
`quality-full`'s refusals. Selecting by hand is `-m "hw_full and platform"`, never a bare
`-m platform`: a command-line `-m` replaces `addopts`, so the bare form re-enables every
tier. `test_markers.py` holds every test to exactly one subsystem, because pytest unions
the marks of a function, its class and its module, and a test in two subsystems would run
twice across a per-suite session.

**A hardware test fails rather than skips when the hardware it exists to prove is absent.**
The `cuda` fixture asserts CUDA is available. The one opt-in is the huge-page pool check in
`test_ram.py`, which runs only with `HW_HUGEPAGES=1`, because the `llama-cpu` service also
runs without the pool. Modules import without torch so a sandbox collects them cleanly and
deselects them. `tests/hardware/test_markers.py` holds every test to exactly one tier
marker, at least one resource marker and exactly one subsystem marker, and every `hw_*`
marker to `addopts`. The directory's README is
[../../tests/hardware/README.md](../../tests/hardware/README.md).

## Related

- [README.md](README.md) — the strategy these tiers are one layer of
- [test-suite.md](test-suite.md) — the suite the tiers are deselected from
- [../verification/README.md](../verification/README.md) — the runbooks, and the
  session-start gate
