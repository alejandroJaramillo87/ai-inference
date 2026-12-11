# scripts/agents

The tool-call guard for Claude Code sessions: `guard.sh`, which `.claude/settings.json`
registers as the `PreToolUse` hook.

The permission patterns in `.claude/settings.json` are the first layer, and the hook is
the backstop for what a pattern cannot see, such as a secrets-file read through shell
indirection or a write under the protected models directory reached through a redirect.
It reads the hook payload on stdin and exits 2 to block the call, so it fails closed on a
payload it cannot parse and when `jq` is missing. It is tested under `tests/agents/`.

## Scripts

<!-- inventory:scripts:start -->

| Script | Purpose |
|--------|---------|
| `guard.sh` | Tool-call guardrail, run as the Claude Code PreToolUse hook. |

<!-- inventory:scripts:end -->

## Where the real docs live

- [../../AGENTS.md](../../AGENTS.md#execution-environment-agents) — what an agent
  session can and cannot run
- [../../docs/agents/README.md](../../docs/agents/README.md) — the agent tooling under
  `.claude/`
- [../../tests/agents/README.md](../../tests/agents/README.md) — the tests the guard is
  held to
