# Triage-agent memory index

- [Triage output discipline](feedback_triage_output_discipline.md) — return only decision fields; echoing the evidence payload blew the 32k output limit once

Memory format: each file carries `verified:` (when its claims were last checked against the
tree) and `stale_when:` (the observable event that invalidates it). Grade a memory against
those before acting on it. This matters most for root-cause memories, which tell you to fold
a new finding into a known root: once that root is remediated, the same instruction starts
suppressing real findings instead of deduplicating noise.

Removed 2026-12-10: the four Gemma 4 conformance root-cause memories (the audit, the "2304"
propagation root, the calculator scalar-spec root, and the synth fixture root). Their
subjects, the Gemma 4 model facts and the training and Rust tiers, left the repository in the
inference-only trim; the pre-trim tree is commit `b6402ab`.
