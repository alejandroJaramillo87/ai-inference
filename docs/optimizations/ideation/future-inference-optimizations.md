# Future inference optimizations

**Parked proposals — recorded 2026-07-27, rescoped to inference on 2026-12-10. Nothing here
is scheduled; this document is edited only as an item graduates out.**

The starting point for CUDA inference experiments on the RTX 5090: what a survey of custom
CUDA and C++ work found about the inference stack, and the build details any compiled
target for this GPU needs. Nothing here is scheduled.

The purpose of this document is to record what the survey found so it is not derived a second
time, and to state plainly what an experiment needs before it starts. The survey was written
on 2026-07-27 for tiers since removed from the repository; this version keeps the findings
about the inference engines and the GPU, and the original remains readable at commit
`b6402ab`.

## Table of Contents

<!-- toc:start -->

1. [Summary](#summary)
2. [Before an experiment starts](#before-an-experiment-starts)
3. [The activation read path](#the-activation-read-path)
4. [Control-vector expressiveness](#control-vector-expressiveness)
5. [The escalation ladder](#the-escalation-ladder)
6. [Build details for any compiled target](#build-details-for-any-compiled-target)
7. [What the survey ruled out](#what-the-survey-ruled-out)

<!-- toc:end -->

## Summary

The serving paths already run on maintained, hand-tuned kernels: llama.cpp's CUDA backend
on `llama-gpu` and vLLM with FlashInfer on `vllm-gpu`, both pinned and building. Owning more
of the stack buys capabilities rather than speed. The two capabilities the survey found
missing are an activation read path inside a llama.cpp process and interventions richer than
a static additive control vector.

Any compiled experiment on this GPU needs the explicit `sm_120a` gencode described below;
the default CMake path silently drops the architecture-specific suffix.

## Before an experiment starts

No work described here begins before both hold:

1. A measured baseline exists for the path in question. The repository holds no
   measurement tooling: the latency, throughput and perplexity scripts were removed to be
   rewritten, and the old versions are readable at commit `b6402ab`. A benchmark is a GPU
   consumer, so the one-job-at-a-time rule in `AGENTS.md` applies.
2. A named capability or shortfall the stock stack cannot deliver has been identified, with
   the measurement that demonstrates it.

Optimizing before measuring is what the pin-then-fix-then-update discipline in `AGENTS.md`
exists to prevent.

## The activation read path

llama-server has no activation read path. That is true of the server, but the underlying
capability exists and the blocker is narrower than the sentence implies.

- `ggml_backend_sched_set_eval_callback` invokes a callback per graph node during compute.
- It is reachable from the library API: `llama_context_params` carries `cb_eval` and
  `cb_eval_user_data`.
- Upstream ships `examples/eval-callback` demonstrating the mechanism.

What is actually missing:

- llama-server never sets `cb_eval`.
- `llama.h` exposes no per-layer hidden state. The only reads are `llama_get_embeddings`,
  `llama_get_embeddings_ith`, and `llama_get_embeddings_seq`, all of which return output
  embeddings.

So reading activations from a llama.cpp process needs server-side plumbing, not a new ggml
operation. Three constraints apply to any such work:

- The callback fires on every node and tensor data lives on the GPU, so a copy per node would
  destroy throughput. Filter by tensor name before copying.
- Graph node names are not a stable interface. Matching on them is the real re-verification
  burden across a pin bump, larger than whether a patch still applies.
- Fused kernels mean some intermediates do not exist as separate nodes.

## Control-vector expressiveness

llama.cpp applies a control vector through one upstream interface:

```c
int32_t llama_set_adapter_cvec(struct llama_context * ctx, const float * data, size_t len,
                               int32_t n_embd, int32_t il_start, int32_t il_end);
```

One buffer of `n_embd` by `n_layers`, added over one inclusive layer range. That is the entire
expressive surface. Not expressible through it:

- Conditional or per-token gated interventions, which require a per-token decision. ggml has
  no branch, so this becomes compute-always plus a mask multiply.
- Projection or ablation, subtracting a component rather than adding a direction.
- Clamping a learned feature, which needs encoder and decoder matrices resident and a matrix
  multiply inserted mid-graph.

The last two require editing per-architecture graph construction, which is among the most
frequently changed code upstream. A carried patch there becomes a merge on every pin bump.

## The escalation ladder

In cost order. Each rung is justified only by a measurement the previous rung could not
provide.

1. **Stock tooling.** Upstream binaries and the existing images, unmodified.
2. **An environment-gated activation tap**, built into a separate server image so the
   serving path the inference services use is untouched. Gated so that an unset variable
   preserves upstream behavior, which makes it plausibly upstreamable.
3. **A custom runtime.** Months of work. Justified only by a capability the first two rungs
   demonstrably cannot reach.

The expected outcome is stopping at rung one or two. Rung three exists to be skipped unless
evidence forces it.

## Build details for any compiled target

`docker/llama-gpu/Dockerfile.llama-gpu` forces the architecture explicitly:

```
-DCMAKE_CUDA_ARCHITECTURES=OFF
-DCMAKE_CUDA_FLAGS="-gencode arch=compute_120a,code=sm_120a"
```

Setting `CMAKE_CUDA_ARCHITECTURES` to `120a` does not work: CMake normalizes it and emits
`compute_120`, silently dropping the architecture-specific suffix. Any future compiled target
for this GPU needs the same explicit gencode, and its first acceptance check should be
`cuobjdump --dump-sass` reporting `sm_120a`.

## What the survey ruled out

- **A hand-written runtime for throughput.** Generation-bound work belongs to vLLM and
  llama.cpp, and a hand-written runtime would lose to both. The escalation ladder's third
  rung is for a capability, never for speed.
