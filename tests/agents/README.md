# Agent tooling tests

Tests for the agent tooling that remains: the tool-call guard in `scripts/agents/`, the
permission policy and hooks in `.claude/settings.json`, and the Makefile worktree targets.
Every module is a deterministic pytest suite run by `make test`, with no credentials, no
network, and no LLM calls. `test_guard.py` and `test_worktree_make.py` drive the real
script and Makefile with canned inputs and assert on exit code and output;
`test_settings.py` reads the settings file and asserts on its rules and hook.

## Test index

Generated from each module's docstring; see [../README.md](../README.md).

<!-- inventory:tests:start -->

| File | Tests | Covers |
|------|-------|--------|
| `test_guard.py` | 14 | Tests for scripts/agents/guard.sh — the tool-call guardrail. |
| `test_settings.py` | 6 | Tests for the permission policy and hooks in .claude/settings.json. |
| `test_worktree_make.py` | 12 | Tests for the Makefile worktree targets (create and clean). |

<!-- inventory:tests:end -->

## Fixture index

| Fixture | Consumer | Proves |
|---------|----------|--------|
| `guard_indirection_input.json` | `test_guard.py` → `scripts/agents/guard.sh` | `.env` access through bash indirection (`cat $(echo .env)`) is blocked |
| `throwaway_repo` (in `conftest.py`) | `test_worktree_make.py` → `make/worktree.mk` | worktrees are created and removed beside a temporary repository, never beside this one |

## How the suites run

`test_guard.py` pipes hook payloads into `guard.sh` on stdin, the way the `PreToolUse`
hook does, and asserts the exit code and the `[BLOCKED]` reason. It covers both
directions: what must be blocked, and the near misses that must stay allowed, because a
guard that blocks everything passes every blocking test.

`test_settings.py` reads `.claude/settings.json` directly. `test_guard.py` proves the
script blocks what it should, which is worth nothing once the hook that runs it is
unregistered, so the two suites are read together.

`test_worktree_make.py` drives the worktree targets (`worktree-%`, `worktree-clean`,
`worktree-clean-%`) directly. Each test runs `make -f <repo>/Makefile` inside a throwaway
git repository under `tmp_path`, so worktrees are created and removed in temporary
siblings and the real repository is never touched. It covers argument forms (name,
`NAME=`, `task/<name>` branch, worktree path, suffix target), exit codes on failure, and
creation idempotence.

The sibling `tests/utils/` suite covers the host-environment reporters in
`scripts/utils/` with output-contract tests.

## Running

```bash
make test
python -m pytest tests/agents -v
```

## Related documentation

- [../../scripts/agents/README.md](../../scripts/agents/README.md) — the guard these tests
  hold to its contract
- [../../docs/agents/README.md](../../docs/agents/README.md) — the agent tooling under
  `.claude/`
