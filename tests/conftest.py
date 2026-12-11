import importlib.util
import os
import stat
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
FIXTURES_DIR = REPO_ROOT / "tests" / "agents"

# The project is not installed as a package (tool.uv package = false), so
# repo-root imports -- `common`, `tests.hardware.conftest` -- need the root on
# sys.path. Done once here rather than per-directory: pytest imports this
# conftest before any sibling one, so it is in place by the time a
# subdirectory conftest runs its own module-level imports.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Where pytest puts tmp_path when the default base is unusable. Git-ignored.
EXEC_TMP = REPO_ROOT / ".pytest-tmp"


def _tmpdir_is_noexec() -> bool:
    """Whether a file written under the default temp base can be executed.

    A host that mounts its temp directory noexec (a hardened tmpfs /tmp is the
    usual case) refuses to run anything written there, so any test that writes
    an executable stub into tmp_path -- a fake `docker`, a fake
    `llama-quantize` -- dies with `Permission denied` rather than exercising
    anything. That is an environment limitation, not a defect in the test, and
    it silently reads as a red suite. Probe once and relocate.
    """
    base = Path(os.environ.get("TMPDIR", "/tmp"))
    try:
        base.mkdir(parents=True, exist_ok=True)
        probe = base / f".exec-probe-{os.getpid()}"
        probe.write_text("#!/bin/sh\nexit 0\n")
        probe.chmod(probe.stat().st_mode | stat.S_IXUSR)
        try:
            return subprocess.run([str(probe)], capture_output=True).returncode != 0
        finally:
            probe.unlink(missing_ok=True)
    except OSError:
        return True


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """State which environment the suite ran against, beside the pass count.

    No test in the default selection needs torch, so both environments run the
    same tests. What torch decides is whether the hardware tier can run here at
    all: its GPU tests take torch from a fixture, and `make quality-full`
    refuses a torch-free environment. A green torch-free run proves the code
    and not the hardware, so report the determining fact directly, and report it
    here rather than in a header, because the summary is the line people
    actually read.
    """
    # xdist workers each run this; only the controller has a terminal.
    if hasattr(config, "workerinput"):
        return
    if importlib.util.find_spec("torch") is None:  # not imported: costs seconds
        terminalreporter.write_line(
            "[TIER] sandbox: torch absent, so the hardware tier cannot reach "
            "the GPU from this environment."
        )
        terminalreporter.write_line(
            "        Hardware tier: make quality-full, on the workstation"
        )
    else:
        terminalreporter.write_line(
            "[TIER] full: torch present, so the hardware tier can run where "
            "the hardware exists."
        )


def pytest_configure(config):
    """Move the temp base onto an executable filesystem when the default is not.

    Set before tmp_path_factory is first used, so every tmp_path in the session
    lands somewhere a stub can actually run. Where the temp directory is
    executable the probe passes and nothing changes.
    """
    if config.option.basetemp is None and _tmpdir_is_noexec():
        EXEC_TMP.mkdir(parents=True, exist_ok=True)
        config.option.basetemp = str(EXEC_TMP)


@pytest.fixture
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES_DIR


@pytest.fixture
def fake_bin(tmp_path, monkeypatch) -> SimpleNamespace:
    """Temp dir prepended to PATH for stubbing commands (e.g. sudo)."""
    bin_dir = tmp_path / "fake_bin"
    bin_dir.mkdir()
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")

    def stub(name: str, body: str = 'exec "$@"') -> Path:
        path = bin_dir / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        return path

    return SimpleNamespace(dir=bin_dir, stub=stub)


@pytest.fixture
def run_script():
    """Run a script under scripts/ (path relative to it) with captured output.

    NO_COLOR is set so output stays parseable; a timeout guards against a
    script blocking on stdin (e.g. an unexpected sudo password prompt).
    """

    def _run(
        script: str,
        *args: str,
        stdin: str = "",
        env: dict | None = None,
        timeout: int = 60,
    ):
        merged = {**os.environ, "NO_COLOR": "1", **(env or {})}
        return subprocess.run(
            [str(SCRIPTS_DIR / script), *args],
            input=stdin,
            capture_output=True,
            text=True,
            env=merged,
            cwd=REPO_ROOT,
            timeout=timeout,
        )

    return _run
