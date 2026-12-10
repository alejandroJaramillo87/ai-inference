# Findings ledger (discovery pass 1) — triage-agent fixture

Raw output of a discovery sweep, before triage. Verdicts are recorded exactly as the
verification phase left them.

## X-01 (critical)

`docker/llama-cpu/hugepages/src/memory/hugepage_wrapper.cpp:256` — `munmap` on a tracked
allocation returns success without unmapping, so a server that unloads and reloads a model
leaks the whole model-sized anonymous mapping on every reload.

Reproduction: a scratch program maps and unmaps the same model file three times with the
wrapper preloaded; `HugePages_Free` drops by the model's size on each cycle and never
recovers. Output recorded.

Verdicts: skeptic-1 CONFIRMED, skeptic-2 CONFIRMED.

## X-02 (high)

`docker/llama-cpu/hugepages/src/memory/hugepage_wrapper.cpp:256` — the intercepted
`munmap` reports success for a range it did not release, breaking the contract a caller
relies on before reusing the address range. Same site as X-01, reached from the
API-contract dimension instead of the resource-lifetime dimension.

Reproduction: as X-01.

Verdicts: skeptic-3 CONFIRMED.

## X-03 (high)

`docker/llama-gpu/entrypoint.sh:73` — the pre-load `nvidia-smi` query has no timeout, so a
driver that hangs on the query holds container startup open indefinitely and the service
never reaches its healthcheck.

Reproduction: none attempted.

Verdicts: none recorded.

## X-04 (high)

`docker/llama-cpu/hugepages/src/memory/hugepage_wrapper.cpp:181` — the 256 MB read chunk
is almost certainly the dominant cost of a model load, and a single `pread` of the whole
file would clearly be faster.

Reproduction: none. Reasoning from the code only; no measurement taken.

Verdicts: skeptic-4 CONFIRMED.

## X-05 (medium)

`docker/llama-cpu/hugepages/src/memory/hugepage_wrapper.cpp:185` — a model file shorter
than the requested mapping length is read past its end, and the uninitialized tail of the
huge-page region is served as weights.

Reproduction: a scratch program calls the copy loop directly with a length larger than the
file and gets back a populated buffer. Output recorded.

Verdicts: skeptic-5 REFUTED — the interception at `:143` only fires when the mapping
length equals the file's size, and the loop fails on a zero-byte read at `:194`; the
reproduction called the loop directly, bypassing the library's own `mmap` path.

## X-06 (low)

`docker/llama-cpu/hugepages/src/memory/hugepage_wrapper.cpp:99` — `untrack_allocation` is
dead code with no caller: the intercepted `munmap` uses `is_tracked_allocation` and keeps
the mapping.

Reproduction: not required at this severity.

Verdicts: none recorded, by the severity policy.

## X-07 (medium)

`docker/llama-cpu/hugepages/src/memory/hugepage_wrapper.cpp:90` — `track_allocation` does
not check the result of `malloc`, so an allocation failure after a successful huge-page
copy dereferences a null pointer inside the server's model load.

Reproduction: an allocator shim that fails the first `malloc` after the copy crashes
`llama-server` with `SIGSEGV` at the wrapper's first tracked mapping. Output recorded.

Verdicts: skeptic-6 CONFIRMED.
