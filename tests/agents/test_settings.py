"""Tests for the permission policy and hooks in .claude/settings.json.

The allow list is expected to grow; the deny list is not. Nothing else in the
suite asserted on either, so an edit that dropped a deny rule while widening an
allow rule would have gone in green. These tests are the cheapest guard against
that, and they exist because the read allow-list was widened on 2026-08-08.

The hooks are pinned for the same reason from the other side: test_guard.py
proves guard.sh blocks what it should, which is worth nothing once the hook
that runs it is unregistered or names a script that no longer exists.
"""

import json
import os

import pytest

SETTINGS = ".claude/settings.json"
LOCAL_SETTINGS = ".claude/settings.local.json"
PROJECT_DIR = "$CLAUDE_PROJECT_DIR/"
GUARD = PROJECT_DIR + "scripts/agents/guard.sh"


@pytest.fixture
def settings(repo_root):
    return json.loads((repo_root / SETTINGS).read_text(encoding="utf-8"))


@pytest.fixture
def local_settings(repo_root):
    """The local file is git-ignored, so a fresh clone will not have one.

    Absent is the normal state, not a failure: it means nothing has been
    approved with "don't ask again" in this checkout yet.
    """
    path = repo_root / LOCAL_SETTINGS
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("rule", "why"),
    [
        ("Read(**/.env*)", "credentials and tokens"),
        ("Read(~/.ssh/**)", "private keys"),
        ("Read(~/.aws/**)", "cloud credentials"),
    ],
)
def test_key_material_denies_survive(settings, rule, why):
    """Deny precedes allow, so Read(**) is safe only while these are present."""
    assert rule in settings["permissions"]["deny"], why


@pytest.mark.parametrize("rule", ["Read(**)", "Grep(**)", "Glob(**)"])
def test_the_read_tools_are_allowed(settings, rule):
    assert rule in settings["permissions"]["allow"]


@pytest.mark.parametrize("tool", ["cat", "grep", "find"])
def test_no_blanket_bash_read_tool(settings, tool):
    """None of these is read-only: find -delete, grep -r > file, cat a > b.

    The dedicated Read/Grep/Glob tools cover the same ground and are matched by
    path rather than by command prefix, which is why the line sits here.
    """
    allow = settings["permissions"]["allow"]
    assert f"Bash({tool} *)" not in allow
    assert f"Bash({tool}*)" not in allow


def test_the_two_settings_files_do_not_overlap(settings, local_settings):
    """The effective policy is the union of both files.

    A rule in both is a rule whose owner is ambiguous: deleting it from the
    tracked file would silently leave it in force from the ignored one, in one
    checkout and not in another. Keep each rule in exactly one place.
    """
    tracked = set(settings["permissions"]["allow"])
    local = set(local_settings.get("permissions", {}).get("allow", []))
    assert not tracked & local


def hook_commands(settings):
    """Every (event, matcher, command) triple the settings file registers."""
    return [
        (event, group.get("matcher", ""), hook["command"])
        for event, groups in settings.get("hooks", {}).items()
        for group in groups
        for hook in group.get("hooks", [])
        if hook.get("type") == "command"
    ]


def test_the_guard_hook_is_registered(settings):
    """guard.sh sees through the indirection the permission matcher cannot.

    It runs on every tool whose input can name a file, so a narrowed matcher
    is a hole in the floor rather than a tidier rule.
    """
    assert ("PreToolUse", "Bash|Read|Edit|Write", GUARD) in hook_commands(settings)


def test_every_project_hook_script_exists(settings, repo_root):
    """A hook whose script is gone fails on every event it is registered for.

    Claude Code reports that failure and carries on, so nothing else in the
    suite would notice. Deleting a script means deleting its hook in the same
    change.
    """
    scripts = [
        (event, command.removeprefix(PROJECT_DIR).split()[0])
        for event, _, command in hook_commands(settings)
        if command.startswith(PROJECT_DIR)
    ]
    assert scripts, "no hook runs a project script; the guard hook is missing"
    for event, rel in scripts:
        path = repo_root / rel
        assert path.is_file(), f"{event} hook names {rel}, which does not exist"
        assert os.access(path, os.X_OK), f"{event} hook names {rel}, not executable"
