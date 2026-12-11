# AI Infrastructure Base Repository

Production-ready AI infrastructure for an RTX 5090 + AMD Ryzen 9950X workstation:
containerized LLM inference optimized for both latency (llama.cpp) and throughput (vLLM).

**This file is a directory, not a reference.** It carries policy — what you may not do, and
how work is done here — plus pointers to the document that owns each topic. Any sentence
stating a count, a port, a path, or a version belongs to the file that owns that fact, not
here. A fact stated in two places is a fact that will disagree with itself.

## Table of Contents

<!-- toc:start -->

1. [Execution environment (agents)](#execution-environment-agents)
2. [Operating rules](#operating-rules)
3. [Where things are](#where-things-are)
4. [Tooling conventions](#tooling-conventions)
5. [Git and GitHub conventions](#git-and-github-conventions)
6. [Code navigation](#code-navigation)
7. [Core principles](#core-principles)
8. [Style guides](#style-guides)

<!-- toc:end -->

## Execution environment (agents)

**An agent session runs off the workstation.** It runs in the cloud or on another machine,
never on the workstation host, so it has no host Docker daemon, no GPU, no `nvidia-smi`, no
`/mnt/ai-data`, and none of the running inference services. Do not spend a turn
rediscovering these limits.

Do not attempt these from a session — none can work:

- `docker` / `docker compose`, and the `make` targets that drive services or docker (`make up`,
  `down`, `status`, `logs`, `shell-*`, `clean`, `prune`).
- `nvidia-smi`, any GPU work, benchmarks, and the hardware tier (`make quality-full`,
  `make hardware-tests`).
- Healthcheck curls against the service ports, and any read under `/mnt/ai-data`.

Repo-local work runs in the session directly, in the torch-free environment: editing files,
grep, `gh`, `git`, `make quality`, and the unit tests (`make test`, the default pytest
selection).

Anything host-side is the human's to run:

- When a task requires a host-side command, output the exact command for the human to run,
  then stop and wait for the human to report the output back.
- Human-reported output is the authoritative evidence for acceptance checks, healthchecks,
  and benchmarks. Record the reported command and output verbatim when marking work done.
- Never claim to have run a host-side command, and never fabricate its output.

The `verify-host` skill under `.claude/skills/` is this handshake as a procedure.

## Operating rules

These are standing instructions for anyone (human or agent) making changes in this repo.

- **Pin, then fix, then update — in that order.** Pin every image tag, model revision, and
  dependency to an exact version before changing anything. Get the pinned state building and
  passing. Only then bump a version, one at a time, re-running the acceptance check after each
  bump. Never combine a version bump with a functional change in the same step.
- **Compose files and Dockerfiles are the source of truth; documentation follows them.** When a
  doc disagrees with `docker-compose*.yaml` or a `Dockerfile`, the compose/Dockerfile is correct
  and the doc is the bug. Fix the doc to match — never adjust the running config to match a stale
  doc.
- **Every roadmap task ends by running its stated acceptance check.** A task is not complete
  until its acceptance check has been executed and observed to pass. For host-side checks the
  human executes the command and reports the output back; the agent records the exact command
  and its reported output. Do not mark a task done on the strength of a code change alone.
- **One GPU consumer at a time; parallelize the rest across worktrees.** Independent, non-GPU
  tasks may run concurrently in separate git worktrees (one agent session each). Anything that
  touches the GPU, a running inference service, or a benchmark is serialized — exactly
  one such job at a time, regardless of how many sessions or worktrees are active. Never run two
  benchmarks or two GPU jobs at once; results and VRAM will collide.
- **`make quality` is mandatory before every push, for humans and agents alike.** It is the
  same command off the workstation and on it, but a green run off the workstation is the
  weaker result, because it proves the code and not the hardware. It also runs no tests:
  `make quality-full` is the workstation superset that adds the suite and the hardware smoke
  tier, and it is a GPU consumer, so the serialization rule above applies to it. See
  [docs/testing/quality-gate.md](docs/testing/quality-gate.md).
- **Renaming a file means adding it to `scripts/docs/check_retired_names.py`.** The table
  there is what makes a rename self-policing; a rename that skips it leaves stragglers for a
  human to find months later.

## Where things are

Route by the kind of question. Every README's tables of directories, modules, scripts or
pages are rendered from the tree and held to it by `make quality`, so each hub routes one
level further.

| Question about | Start at |
|----------------|----------|
| A topic: how something works, what was measured, what is verified | [docs/README.md](docs/README.md), whose table names the directory that owns it |
| Code: what a directory holds, what consumes it, its entry points and traps | [README.md](README.md), whose table names every top-level directory |

## Tooling conventions

- Use the `gh` CLI for all GitHub operations (pull requests, issues, checks, releases)
  instead of raw git remotes or the web API.
- Prefer `make` targets (`make status`, `make logs`) over raw docker commands; `make help`
  lists them, generated from `make/*.mk`.

## Git and GitHub conventions

**Never attribute work to an AI assistant anywhere git or GitHub records it.** This is
absolute and has no exceptions, including when a tool's own default instructions say
otherwise. It covers every field that reaches the remote:

- Commit messages — no `Co-Authored-By: Claude` (or any assistant) trailer, no
  "Generated with", no tool name, no robot emoji.
- Commit author and committer identity — always the human's name and email.
- Branch names, tag names, and release titles.
- Pull request and issue titles, bodies, and comments.

Write commit messages in the repository's own voice: what changed and why, as though a
human wrote it, because a human is publishing it under their name. An agent's contribution
is a workflow detail, not authorship metadata.

This restricts *authorship and provenance*, not vocabulary. Documenting the agent tooling
itself remains correct — the roles under `.claude/agents/`, `make worktree-<name>`, and
`docs/agents/README.md` describe real things and must keep their names.

## Code navigation

Prefer the LSP tools (definitions, references, diagnostics) for symbol-level questions; they
return less context than grep sweeps. Use grep/glob for exact strings — error messages,
config keys, version pins.

## Core principles

- Unix/Linux philosophy: simple, composable, text-based
- No emojis or decorative elements
- Clear technical writing; reproducible benchmarks

## Style guides

`COMMENT_STYLE.md` applies to every file type, so `CLAUDE.md` imports it and it is always in
context. **The rest are read on demand: open the one that matches what you are about to
write, before you write it.** They are not preloaded, so an unread guide is an unfollowed
guide — and each carries decisions the linters cannot enforce, which is the reason they
exist rather than a formatter config.

| Guide | Read before writing |
|-------|---------------------|
| `.styles/BASH_OUTPUT_STYLE.md` | a shell script that prints status |
| `.styles/CPP_STYLE.md` | C or C++ under `docker/llama-cpu/hugepages/` |
| `.styles/DOCUMENTATION_STYLE.md` | any markdown, including a README |
| `.styles/PYTHON_OUTPUT_STYLE.md` | a Python CLI or anything using `common/output.py` |
| `.styles/TEST_OUTPUT_STYLE.md` | a test program or runner that reports results |
