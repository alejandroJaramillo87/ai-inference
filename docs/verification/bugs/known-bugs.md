# Known bugs by runbook step

**Operational. A live ledger read alongside the runbook steps and updated as defects are fixed: move a row between sections rather than deleting it, so the KB ids stay stable. Keep the locations current — both documentation gates check this directory, so a path that no longer exists fails the gate. Line numbers are not checked and rot silently; treat them as a hint, and the surrounding prose as the identification.**

Defects the hardware verification campaign expects to hit, indexed so the operator running the [hardware verification runbook](../hardware/hardware-stress.md) knows what to expect at each step. Treat a listed bug as the predicted failure: if a step fails in the way its row describes, record it and fix against the real traceback rather than re-diagnosing from scratch.

## Table of Contents

<!-- toc:start -->

1. [Reset on 2026-08-08](#reset-on-2026-08-08)
2. [Trim on 2026-12-10](#trim-on-2026-12-10)
3. [How to read this](#how-to-read-this)
4. [Open (0)](#open-0)
5. [Fixed in the tree, pending hardware confirmation (0)](#fixed-in-the-tree-pending-hardware-confirmation-0)
6. [Resolved during the hardware campaign (2)](#resolved-during-the-hardware-campaign-2)
7. [Deleted (69)](#deleted-69)
8. [Related](#related)

<!-- toc:end -->

## Reset on 2026-08-08

This ledger was rebuilt. It previously carried 66 rows, 18 of them open. Most of those open rows were claims from the WI-14 capstone review that had never been checked against the tree, and several described fixes that had already landed — so the table read as a list of live defects while being nothing of the kind. An unverified claim presented as a known bug is worse than no entry, because it is acted on.

What changed:

- **Twelve unverified WI-14 rows were deleted**, listed below so the ids are never reused. The test applied was evidence, not age: a row was deleted only if nothing in the repository recorded it being observed. KB-52 was a candidate until the reference check found the P0.1 Observed block that closes "Verified with the KB-52 caveat", and it stayed.
- **Three rows moved to a new pending-confirmation section.** Their fixes are committed; only a hardware run can close them. A fourth candidate, KB-32, was checked and stayed open: the refactor its row depends on has not landed.
- **The closed history moved to [archive/ledger-archive.md](../archive/ledger-archive.md)** — 36 sandbox pre-fix rows, five PR #54 rows, and seven refused candidates.

**Identifiers did not change, and will not.** KB ids are cited in source-code comments and asserted by tests, so renumbering would be a code change wearing a documentation change's clothes. The next bug filed is KB-108.

## Trim on 2026-12-10

The repository was cut down to inference on 2026-12-10: the training tier, the interpretability tier, the Rust harness, the observability package, the shared serving client and the Gemma 4 model references were deleted. Every row whose defect lived in that code moved to the Deleted table, 57 rows from every section, including the three closed as moot on 2026-09-18 when the Neuronpedia harness left the tree. Each keeps its id and its step, which names an entry of a runbook deleted with its tier, and states which deletion took it; the full row is readable at commit `b6402ab` (`git show b6402ab:docs/verification/bugs/known-bugs.md`).

Two rows stay live, because surviving code cites them: KB-100 (the `vllm-gpu` image pins) and KB-101 (the `vllm-gpu` JIT cache mount). Both were found while a deleted runbook drove `vllm-gpu`, and both describe the inference service as it is now.

## How to read this

- **KB-nn** is a stable identifier; runbook steps reference these ids. A number is never reused, including for a deleted row.
- **Step(s)** are the runbook entries where the bug manifests; a bug listed at more than one step recurs at each.
- **Confidence** is the WI-14 panel's upheld count out of three reviewers, who were instructed to refute by default. Rows found by the hardware campaign itself carry `n/a`: they were confirmed against a real traceback or the pinned library source, which is a stronger warrant than a panel vote.

## Open (0)

No defect is open.

## Fixed in the tree, pending hardware confirmation (0)

The fix is committed and the row text says what it was. Each needs one workstation run to close; until that run happens the defect is unconfirmed in either direction, which is why these are not filed as resolved. No row is waiting on that run.

## Resolved during the hardware campaign (2)

Found by the campaign itself rather than by the WI-14 panel, and fixed against the real workstation traceback per the runbook protocol. These rows are the reason this ledger exists: each records the diagnosis, the evidence, and the reason the defect was invisible beforehand.

| ID | Step(s) | Location | Category | Confidence | Defect |
|----|---------|----------|----------|------------|--------|
| KB-101 | FT.organisms | `docker-compose.inference.yaml:138` | cross-module-contract | n/a | The `vllm-gpu` service mounted `/app/.cache` as a tmpfs without `exec`, and that directory is where FlashInfer writes and loads the kernels it compiles at run time. Observed on the workstation 2026-09-26, the rebuilt image's (KB-100) first acceptance check on `/app/models/hf/gemma-4-E4B-it`: the engine passed model config and died in kernel load with `RuntimeError: Check failed: (lib_handle_ != nullptr) is false: Failed to load dynamic shared library /app/.cache/flashinfer/0.6.18.post1/120f/cached_ops/batch_prefill_..._head_dim_qk_512_head_dim_vo_512_....so: failed to map segment from shared object`, restart-looping until the 600 s health budget expired. The teacher's head size (512) is one the shipped `flashinfer-jit-cache` wheel does not cover, so FlashInfer compiled the prefill kernel (the image keeps `nvcc` for this) under `$HOME/.cache`, and the loader refused to map a shared object from a mount that forbids execution. The line below it in the same block mounts `/app/.triton` with `exec` for the same reason, so the contract was known and applied to one JIT and not the other. Nothing caught it because every model the service had served before used a head size the jit-cache ships, so the JIT path was never taken, and no test reads the inference compose file's tmpfs lines. Fixed the same day: the mount is `size=2G,mode=1777,exec` (the compiled kernels are hundreds of megabytes each), and `tests/inference/test_inference_compose.py` holds that every tmpfs a JIT writes to on `vllm-gpu` carries `exec`. The acceptance check's second run (2026-09-26) was healthy in 120 s with the compiled kernel loaded from the `exec` mount and answered one completion. Closes when FT.organisms's log prints `[OK] vllm-gpu healthy after` for the E4B-it teacher. Confirmed 2026-09-26 by FT.organisms's fifth attempt: the same healthy line, the compiled prefill kernel loaded from the `exec` mount |
| KB-100 | FT.organisms | `docker/vllm-gpu/Dockerfile.vllm-gpu:91` | pinned-api-contract | n/a | The `vllm-gpu` image pinned vLLM (0.25.0) and nothing that install resolves, so transformers was whatever release satisfied vLLM's floor on build day, while the Dockerfile's header described the stack as pinned. Observed on the workstation 2026-09-26, FT.organisms's fourth attempt, the first Gemma 4 HF directory the service was asked to serve: the driver's swap to `/app/models/hf/gemma-4-E4B-it` recreated the container, which restart-looped at engine config with `AmbiguousGlobalPerLayerAttributeError: 'head_dim' is a per-layer attribute and may vary across layers` raised by transformers' heterogeneity config layer (`integrations.heterogeneity.configuration_utils`, line 298) inside vLLM's `model_arch_config_convertor.get_head_size`, until the 600 s health budget expired and the driver restored the default model. The image carried transformers 5.17.0 (torch 2.11.0+cu130, FlashInfer 0.6.13), read afterwards with `importlib.metadata`; transformers 5.15 made `head_dim` per-layer on Gemma 4 and raises on a global read, vLLM 0.25.0's convertor reads it globally, and the error is not an `AttributeError`, so `getattr`'s default never applies. Upstream tracks the same pair as vllm-project/vllm#51744, fixed in the convertor from 0.28.0. Nothing caught it because no test reads this Dockerfile, no runbook had served a Gemma 4 checkpoint on the service, and every model it had served before has one attention geometry for all layers. Fixed the same day in AGENTS.md's order: transformers pinned at 5.17.0 beside vLLM so the broken state is reproducible, then vLLM bumped to 0.30.0 with transformers 5.16.1 and FlashInfer 0.6.18.post1, the versions its release pins (torch follows the wheel to 2.13.0 cu130; the first build of that image failed because `flashinfer-cubin` is not published at that version, so the image now installs the jit-cache wheel alone from FlashInfer's index, as vLLM's own Dockerfile does); `tests/inference/test_vllm_image_pins.py` holds the three pins exact, every `${ARG}` declared, and the header's versions equal to the ARGs. The rebuilt image's first acceptance check (2026-09-26) printed `version 0.30.0` and got through model config, then died in kernel load on the cache mount (KB-101); its second run the same day, on the `exec` mount, was healthy in 120 s and answered one completion. Closes when FT.organisms's log prints `[OK] vllm-gpu healthy after` for the E4B-it teacher. Confirmed 2026-09-26 by FT.organisms's fifth attempt: `[OK] vllm-gpu healthy after 111.0s` on the E4B-it teacher |

## Deleted (69)

Rows removed from the live ledger, listed so their ids are never reused. The ids are retired, not recycled.

The first twelve are the WI-14 panel claims deleted on 2026-08-08: never verified against the tree, plausible when filed and possibly still real, but none confirmed, and several predating refactors of the file they cite. They were removed rather than carried, because a claim the ledger cannot stand behind costs more as a false prediction than it saves as a true one. Recovering one means re-deriving it from the code, not restoring this row. Full text is in the git history of this file.

The rest are the rows deleted with their code on 2026-12-10, in id order, each reduced to one line naming the defect; the trim section above says which code went.

| ID | Step(s) | Claim as filed |
|----|---------|----------------|
| KB-17 | P1.6 | Cached-mode distillation never checks logit-softcap parity, despite the documented refuse-at-startup contract |
| KB-18 | P1.9 | lm-eval 0.4.12 is pinned without the dependencies its own task set requires (langdetect, immutabledict, tinyBenchmarks) |
| KB-19 | P1.9, P1.10 | tasks.yaml pins bare metric keys, but lm-eval keys aggregate results as `<metric>,<filter>` |
| KB-22 | P1.10 | Response-record resume matches on prompt id alone, so a changed prompt reuses its stale response |
| KB-26 | P2.2 | Stale datatrove completion markers make prepare_corpus reruns reuse old stage output silently |
| KB-28 | P2.6 | zero_offload with a non-cpu_adam optimizer silently disables offload while validation treats the state as offloaded |
| KB-29 | P2.6 | The plain loop ignores model.trainable_filter unless offload is zero_offload, training frozen-by-policy parameters |
| KB-31 | I.control-vector | extract_repeng never passes its computed layer list to ControlVector.train, so layer_range is ignored |
| KB-37 | I.probe-loop | capture_activations indexes the batch dimension, so every real multi-sequence capture crashes or corrupts |
| KB-40 | I.probe-monitor | Monitor replay always loads the hub `main` revision; the probe manifest drops model_revision |
| KB-45 | I.organisms | locality_check's passed verdict ignores unmatched metrics, contrary to its documented contract |
| KB-50 | I.sae-train-eval | capture_manifest_xxhash is invalidated by mark_validated within the same run |
| KB-03 | FT.calibrate-qlora | Calibration always built a scratch Llama model, so it measured a different model than the estimate priced; deleted with the former training tier, full row at b6402ab |
| KB-30 | P2.6 | The ZeRO-Offload config's zero steps_per_print raised ZeroDivisionError on the first optimizer step; deleted with the former training tier, full row at b6402ab |
| KB-32 | I.control-vector, RH.9d | Pinned repeng could not be imported under pinned numpy, killing every control-vector extraction; deleted with the former interpretability tier, full row at b6402ab |
| KB-52 | P0.1 | Streaming data preparation crashed at interpreter finalization after a successful run, so the run exited nonzero; deleted with the former training tier, full row at b6402ab |
| KB-53 | P0.3 | Calibration reset CUDA peak-memory statistics before any CUDA context existed; deleted with the former training tier, full row at b6402ab |
| KB-54 | P0.3 | The calibration error check was purely relative and could never pass on the smallest recipe; deleted with the former training tier, full row at b6402ab |
| KB-55 | P0.3 | The memory-fit calculator priced gradients in fp32 where every trainer keeps them in the parameter dtype; deleted with the former training tier, full row at b6402ab |
| KB-56 | P0.3 | The memory-fit calculator summed every activation as simultaneously live, overestimating the allocator peak; deleted with the former training tier, full row at b6402ab |
| KB-57 | I.harvest | A bfloat16 harvest dtype reached Arrow storage, which has no bfloat16; deleted with the former interpretability tier, full row at b6402ab |
| KB-58 | I.harvest | Harvest resume was documented but impossible: SAELens refuses a non-empty activations directory; deleted with the former interpretability tier, full row at b6402ab |
| KB-59 | I.harvest | The interpretability image lacked packages the tier imports at run time; deleted with the former interpretability tier, full row at b6402ab |
| KB-60 | I.harvest | SAELens started a new epoch when a harvest corpus ran dry, duplicating activations into the capture; deleted with the former interpretability tier, full row at b6402ab |
| KB-61 | I.sae-train-eval | SAE training built a SAELens config without a dataset path, which SAELens refuses; deleted with the former interpretability tier, full row at b6402ab |
| KB-62 | I.sae-train-eval | Every SAE manifest recorded quality metrics it never measured; deleted with the former interpretability tier, full row at b6402ab |
| KB-63 | I.sae-train-eval | W&B could not write its staging directory on the read-only interpretability image, killing SAE runs at teardown; deleted with the former interpretability tier, full row at b6402ab |
| KB-64 | I.sae-train-eval | SAE training wrote its weights into the git worktree on every run; deleted with the former interpretability tier, full row at b6402ab |
| KB-65 | I.sae-train-eval | SAE training left a W&B run directory in the repository root on every run; deleted with the former interpretability tier, full row at b6402ab |
| KB-66 | I.sae-train-eval | A second save after SAELens's own rewrote the SAE config with a training-only architecture, so no trained SAE could be loaded back; deleted with the former interpretability tier, full row at b6402ab |
| KB-67 | P0.5 | The hw_full checkpoint round-trip test handed a bare torch module to an API that needs a pretrained model; deleted with the former training tier, full row at b6402ab |
| KB-68 | I.2 (retired) | Upstream Neuronpedia's graph Dockerfile installed a Python package Ubuntu 22.04 does not carry (closed as moot on 2026-09-18); deleted with the former interpretability tier, full row at b6402ab |
| KB-69 | OBS-V6 | The run dashboard drew one checkpoint marker per record with no thinning, hiding the loss series; deleted with the observability package and its run dashboard, full row at b6402ab |
| KB-70 | RHX.4 | The run dashboard header read only the training envelope's keys, so harness runs showed dashes; deleted with the observability package and its run dashboard, full row at b6402ab |
| KB-71 | RHX.4 | The run dashboard's process-memory legend did not update as the cursor moved; deleted with the observability package and its run dashboard, full row at b6402ab |
| KB-72 | RHX.6 | Every harness remedy began with a bare harness command that nothing installs on PATH; deleted with the Rust harness, full row at b6402ab |
| KB-73 | RHX.6 | The harness's deep-status remedy omitted the text-only flag the failing run was given; deleted with the Rust harness, full row at b6402ab |
| KB-74 | RHX.10 | The harness printed its permission prompt when stdin was not a terminal; deleted with the Rust harness, full row at b6402ab |
| KB-75 | RHX.12 | A harness chat at a terminal printed no separator between a reply and the next read; deleted with the Rust harness, full row at b6402ab |
| KB-76 | I.2 (retired) | Upstream Neuronpedia's inference Dockerfile installed Python 3.10 for a project requiring 3.11 (closed as moot on 2026-09-18); deleted with the former interpretability tier, full row at b6402ab |
| KB-77 | I.2 (retired) | Upstream Neuronpedia's inference Dockerfile still ran poetry after the project moved to uv (closed as moot on 2026-09-18); deleted with the former interpretability tier, full row at b6402ab |
| KB-78 | FT.eval-ft | The fine-tune evaluator passed host paths into the training container verbatim; deleted with the former training tier, full row at b6402ab |
| KB-79 | FT.calibrate-qlora, FT.train-resume, FT.organisms, FT.recipe-gates | The SFT and organism recipes named their base as a hub id the offline training container cannot resolve; deleted with the former training tier, full row at b6402ab |
| KB-80 | FT.train-resume, FT.organisms, FT.hardware-test, FT.recipe-gates | The SFT and organism recipes named a tokenizer directory nothing staged; deleted with the former training tier, full row at b6402ab |
| KB-81 | FT.recipe-gates | Preflight checked an SFT dataset as a pretraining shard directory and died in a traceback; deleted with the former training tier, full row at b6402ab |
| KB-82 | FT.calibrate-qlora | The memory calculator undercounted Gemma 4 parameters; deleted with the former training tier, full row at b6402ab |
| KB-83 | FT.calibrate-qlora, FT.train-resume | Every PEFT wrap of a Gemma 4 base died on the vision and audio towers' clippable linear wrappers; deleted with the former training tier, full row at b6402ab |
| KB-84 | FT.calibrate-qlora, FT.train-resume, FT.organisms, FT.heldout-eval, FT.hardware-test | Gemma 4 loads requested FlashAttention 2, which refuses the 512-wide full-attention heads; deleted with the former training tier, full row at b6402ab |
| KB-85 | FT.calibrate-qlora, FT.train-resume, FT.organisms | Every QLoRA wrap cast the frozen Gemma 4 embedding tables to fp32 and forced gradient checkpointing; deleted with the former training tier, full row at b6402ab |
| KB-86 | FT.calibrate-qlora | A CUDA out-of-memory during calibration took the no-GPU error path and printed nothing of what it had measured; deleted with the former training tier, full row at b6402ab |
| KB-87 | FT.calibrate-qlora, FT.train-resume, FT.organisms | The training loss path materialized the full Gemma 4 logits and held about six copies of them; deleted with the former training tier, full row at b6402ab |
| KB-88 | FT.train-resume, FT.heldout-eval | SFT holdout evaluation gathered full logits that nothing read; deleted with the former training tier, full row at b6402ab |
| KB-89 | FT.calibrate-qlora | The training step loop never put the model in training mode, so gradient checkpointing never engaged; deleted with the former training tier, full row at b6402ab |
| KB-90 | FT.calibrate-qlora | The analytic adapter parameter count priced every Gemma 4 layer at the sliding attention width; deleted with the former training tier, full row at b6402ab |
| KB-91 | FT.export-merged | The export image lacked packages the training CLI imports at module scope; deleted with the former training tier, full row at b6402ab |
| KB-92 | FT.heldout-eval, FT.eval-ft | lm-eval could not run in the offline training container: no dataset was staged where it could read one; deleted with the former training tier, full row at b6402ab |
| KB-93 | FT.heldout-eval, FT.eval-ft | The offline training container lacked the nltk data and the tinyBenchmarks package lm-eval tasks reach at run time; deleted with the former training tier, full row at b6402ab |
| KB-94 | FT.heldout-eval, FT.eval-ft | The pinned lm-eval task set named result keys in a shape the harness never produces; deleted with the former training tier, full row at b6402ab |
| KB-95 | FT.eval-ft, FT.organisms | The host-run training and interpretability make targets invoked the system interpreter instead of the project environment; deleted with the former training and interpretability tiers, full row at b6402ab |
| KB-96 | FT.eval-ft | The export manifest loader refused every real export read from the host, comparing the container spelling of its directory with the host spelling; deleted with the former training tier, full row at b6402ab |
| KB-97 | FT.organisms | The verification target's recipe ran set -o pipefail under dash; deleted with the verification runner of the former training tier, full row at b6402ab |
| KB-98 | FT.organisms | The verification target's ARGS reached every sub-make the verification script ran; deleted with the verification runner of the former training tier, full row at b6402ab |
| KB-99 | FT.organisms | The organism driver drew fact ground truth from the serving service before the teacher was loaded on it; deleted with the former interpretability tier, full row at b6402ab |
| KB-102 | FT.organisms | The chat client posted the model name default, which vLLM answers with 404; deleted with the shared serving client, full row at b6402ab |
| KB-103 | FT.organisms | The training stack's prepare service did not mount the data tree the organism corpora were written to; deleted with the former training tier, full row at b6402ab |
| KB-104 | FT.organisms | The organism verification stage judged with whatever model the environment file named; deleted with the former training and interpretability tiers, full row at b6402ab |
| KB-105 | FT.organisms | The organism recipes trained hundreds of epochs over their own corpus with nothing of the base distribution in the batch; deleted with the former training tier, full row at b6402ab |
| KB-106 | FT.organisms | The organism verifier's judge request lacked the response format and thinking budget the steering judge sent; deleted with the former interpretability tier, full row at b6402ab |
| KB-107 | FT.organisms | The organism locality check failed a task on one changed lm-eval answer at a 20-item limit; deleted with the former training and interpretability tiers, full row at b6402ab |

## Related

- [archive/ledger-archive.md](../archive/ledger-archive.md) — the closed history: 36 sandbox pre-fix rows, five PR #54 rows, seven refused candidates
- [README.md](../README.md) — the hardware verification campaign these rows are indexed against
