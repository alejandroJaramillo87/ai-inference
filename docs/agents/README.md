# Agents

How agents work in this repository: the tooling under `.claude/`, the roles, commands and
skills it defines, the escalation ladder that says which to reach for, and the workflows
for running a session. Claude Code is the only agent tool the repository configures, and
its sessions run off the workstation: what a session can reach, and the handshake for
anything host-side, is the
[Execution environment (agents)](../../AGENTS.md#execution-environment-agents) section of
`AGENTS.md`, which these pages apply rather than restate.

## Roles

Rendered from `.claude/agents/`. A role's tools say what it can touch; the QA roles that
cannot write are kept that way on purpose ([roles.md](roles.md)).

<!-- inventory:roles:start -->

| Role | Tools | Does |
|------|-------|------|
| `bug-hunter` | Read, Grep, Glob, Bash | Defect finder. |
| `doc-auditor` | Read, Grep, Glob, Bash | Documentation drift detector. |
| `doc-writer` | Read, Grep, Glob, Edit, Write, Bash | Writes and updates documentation following the .styles guides. |
| `feature-implementer` | Read, Grep, Glob, Edit, Write, Bash | Implements a new feature or capability from a stated requirement, style-guide first, with a test that expresses the requirement. |
| `integrator` | Read, Grep, Glob, Bash | Batch gatekeeper. |
| `perf-auditor` | Read, Grep, Glob, Bash | Runtime and memory auditor for repo-local code. |
| `remediator` | Read, Grep, Glob, Edit, Write, Bash | Defect remediation. |
| `skeptic` | Read, Grep, Glob, Bash | Adversarial verifier. |
| `triage-agent` | Read, Grep, Glob | Findings triage. |

<!-- inventory:roles:end -->

## Commands

Rendered from `.claude/commands/`; each file is the slash command of the same name.

<!-- inventory:commands:start -->

| Command | Does |
|---------|------|
| `/audit-docs` | Sweep a docs subtree against the Dockerfile/compose truth and return a drift list. |
| `/bugbash` | Run a bounded quality campaign over a scope — discover, verify, triage, remediate in batches, and push each batch. |
| `/pins` | Audit docker/ and every compose file for unpinned image tags and clones (:latest, :main, floating refs). |
| `/postmortem` | Record a research-sprint postmortem (tried / learned / continue-or-pivot) and append it to the research log. |
| `/task` | Drive one roadmap task through implement -> acceptance-check -> skeptic, then stop for review. |
| `/verify-host` | Verify a claim that needs the workstation — state acceptance criteria, hand over an exact command block, stop, then judge the reported output. |

<!-- inventory:commands:end -->

## Skills

Rendered from `.claude/skills/`, one directory per skill.

<!-- inventory:skills:start -->

| Skill | Does |
|-------|------|
| `agent-swarm` | Mechanics contract for running a multi-agent workflow that survives to completion - the durable-ledger rule, the fan-in partition rule, the output-budget rule, and the recovery procedure for a run that dies mid-flight. |
| `bug-bash` | The method contract for a quality campaign — the phase ladder, the standing dimension list, the severity rubric, what counts as a confirmed finding, and the batch-and-push cadence. |
| `docker-debug` | Container debugging runbook for this inference stack — per-service healthcheck endpoints, common CUDA/driver failure signatures, log locations, and the safe restart procedure. |
| `verify-host` | The handshake for verifying anything that needs the workstation — how to state acceptance criteria before running, hand the human an exact command block, and record the reported output as evidence. |

<!-- inventory:skills:end -->

## Pages

<!-- inventory:pages:start -->

| Document | Covers |
|----------|--------|
| [roles.md](roles.md) | What each role in `.claude/agents/` is for, why the QA roles are shaped as they are, the two settings files that decide what any of them may touch, and why host verification is a skill rather than a role. |
| [workflows.md](workflows.md) | The recipes for running agent sessions side by side: the worktree lifecycle, the environment each worktree is provisioned with, and what to do when a target refuses. |

<!-- inventory:pages:end -->

## The ladder

**Start every piece of work at the lowest rung that could plausibly succeed.** Escalate
only when a rung fails. Rungs are reasoning-effort levels on one model; there is no second,
cheaper model to route work to. Every rung runs in the same kind of session: Claude Code off
the workstation, interactive or in the cloud.

| Rung | Use when | How | Effort |
|------|----------|-----|--------|
| 1. Mechanical | Fully specified, no judgment: pin audits, doc-drift sweeps, formatting | `/pins`, `/audit-docs <path>`, or a plain prompt | low |
| 2. Roadmap task | A defined roadmap item with files, steps and an acceptance check | `/task <roadmap> <id>`; the built-in `Explore` and the `skeptic` role | medium |
| 3. Design or debugging | Open-ended work that resists rungs 1 and 2 | An interactive session, human in the loop | high |
| 4. Quality campaign | A subsystem needs auditing, not a task doing | `/bugbash <scope>`; the QA roles, in batches | high or max |

Independent, non-GPU work at any rung parallelizes as one session per git worktree, created
with `make worktree-<name>` ([workflows.md](workflows.md)).

The deny rules in `.claude/settings.json` and the `guard.sh` hook it registers are the
safety floor, and they fire regardless of permission mode. Review both before the first
session that runs with approvals turned off.

## Keeping the definitions honest

All four tables above are generated, and `make quality` regenerates them and fails on any
difference, so a role, command or skill cannot exist without appearing here and cannot be
deleted without the gate noticing. The same gate reads `.claude/` as documentation: a
definition naming a path or a `make` target that no longer exists fails it.
`tests/agents/test_settings.py` pins the settings file's key-material denies and its hooks,
including that every hook names a script that exists.

A name whose only other hit in the repository is its own definition file is a candidate for
removal: a definition nothing invokes is not free, it still has to be kept true. Check
Claude Code's changelog for skill, hook and subagent changes, and delete any custom piece
here that the tool now ships; do not maintain a private copy of a built-in feature. The
built-in `/usage` and `Explore` retired a usage plugin and an `explorer` role that way.

## Related documentation

- [../../AGENTS.md](../../AGENTS.md) — the operating rules an agent works under, and the router to the rest
- [../testing/quality-gate.md](../testing/quality-gate.md) — the gate that regenerates the tables above
- [../../scripts/agents/README.md](../../scripts/agents/README.md) — the guard hook as a script
- [../../tests/agents/README.md](../../tests/agents/README.md) — the tests for the guard, the settings file and the worktree targets
