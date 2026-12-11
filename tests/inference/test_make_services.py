"""`make up <service>`, `make down` and `make status`, held to one GPU service at a time.

`make up` once started every service, and vllm-gpu then failed to start: it reserves
85% of the card by default, and llama-gpu had already loaded its model onto it. The
target now takes the services to start by name. These tests hold make/services.mk to
that contract: a bare `make up` and an unknown name are refused, the two GPU services
are never started together or beside each other, `make down <service>` removes just
that service, `make restart` cannot revive a stopped one, and `make status` reports a
service with no container as skipped and a failed one as down.

No container starts. Each test runs `make -f <repo>/Makefile` from tmp_path with a
fake `docker` first on PATH, which records its arguments and answers `ps` and `exec`
from the environment.
"""

import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MAKEFILE = REPO_ROOT / "Makefile"
COMPOSE = "docker-compose.inference.yaml"

# Records every call. `ps --services` prints the running and restarting services,
# `--status running` only the running ones, and `--all` adds the exited ones, as
# Compose does. `exec -T <svc> ...` succeeds for the services in FAKE_HEALTHY.
FAKE_DOCKER = """\
#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_DOCKER_LOG"
[ "$1" = compose ] || exit 1
shift 3
case "$1" in
  ps)
    all=no; running_only=no; services=no
    for a in "$@"; do
      case "$a" in --all) all=yes ;; --services) services=yes ;; running) running_only=yes ;; esac
    done
    [ "$services" = yes ] || exit 0
    printf '%s' "$FAKE_RUNNING"
    [ "$running_only" = yes ] && exit 0
    printf '%s' "$FAKE_RESTARTING"
    [ "$all" = yes ] && printf '%s' "$FAKE_EXITED"
    exit 0 ;;
  exec) case " $FAKE_HEALTHY " in *" $3 "*) exit 0 ;; *) exit 1 ;; esac ;;
  up|down|restart|rm) exit 0 ;;
esac
exit 1
"""

ANSI = re.compile(r"\x1b\[[0-9;]*m")


def lines(services: tuple[str, ...]) -> str:
    return "".join(f"{s}\n" for s in services)


@pytest.fixture
def run_make(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    docker = bin_dir / "docker"
    docker.write_text(FAKE_DOCKER)
    docker.chmod(0o755)
    log = tmp_path / "docker.log"
    log.touch()

    def _run(
        *goals: str,
        running: tuple[str, ...] = (),
        restarting: tuple[str, ...] = (),
        exited: tuple[str, ...] = (),
        healthy: tuple[str, ...] = (),
    ):
        result = subprocess.run(
            [
                "make",
                "--no-print-directory",
                "-C",
                str(tmp_path),
                "-f",
                str(MAKEFILE),
                *goals,
            ],
            capture_output=True,
            text=True,
            env={
                "PATH": f"{bin_dir}:/usr/bin:/bin",
                "HOME": str(tmp_path),
                "FAKE_DOCKER_LOG": str(log),
                "FAKE_RUNNING": lines(running),
                "FAKE_RESTARTING": lines(restarting),
                "FAKE_EXITED": lines(exited),
                "FAKE_HEALTHY": " ".join(healthy),
            },
            timeout=60,
        )
        output = ANSI.sub("", result.stdout + result.stderr)
        return result.returncode, output, log.read_text().splitlines()

    return _run


def calls_to(calls: list[str], verb: str) -> list[str]:
    """The `docker compose -f <file> <verb> ...` calls."""
    return [c for c in calls if c.startswith(f"compose -f {COMPOSE} {verb}")]


class TestUp:
    def test_bare_up_is_refused(self, run_make):
        rc, out, calls = run_make("up")
        assert rc != 0
        assert "make up needs a service" in out
        assert "llama-cpu llama-gpu vllm-gpu" in out
        assert calls_to(calls, "up") == []

    def test_unknown_service_is_refused(self, run_make):
        rc, out, calls = run_make("up", "nginx")
        assert rc != 0
        assert "unknown service: nginx" in out
        assert calls == []

    @pytest.mark.parametrize("service", ["llama-cpu", "llama-gpu", "vllm-gpu"])
    def test_one_service_starts_alone(self, run_make, service):
        rc, out, calls = run_make("up", service)
        assert rc == 0, out
        assert calls_to(calls, "up") == [f"compose -f {COMPOSE} up -d {service}"]

    def test_cpu_beside_a_gpu_service(self, run_make):
        rc, out, calls = run_make("up", "llama-cpu", "llama-gpu")
        assert rc == 0, out
        assert calls_to(calls, "up") == [
            f"compose -f {COMPOSE} up -d llama-cpu llama-gpu"
        ]

    def test_both_gpu_services_are_refused(self, run_make):
        rc, out, calls = run_make("up", "llama-gpu", "vllm-gpu")
        assert rc != 0
        assert "llama-gpu and vllm-gpu cannot share the GPU" in out
        assert calls == []

    @pytest.mark.parametrize(
        ("wanted", "other"), [("vllm-gpu", "llama-gpu"), ("llama-gpu", "vllm-gpu")]
    )
    def test_gpu_service_refused_while_the_other_runs(self, run_make, wanted, other):
        rc, out, calls = run_make("up", wanted, running=(other,))
        assert rc != 0
        assert f"{other} is running and holds the GPU" in out
        assert f"make down {other}" in out
        assert calls_to(calls, "up") == []

    def test_gpu_service_refused_while_the_other_crash_loops(self, run_make):
        rc, out, calls = run_make("up", "vllm-gpu", restarting=("llama-gpu",))
        assert rc != 0
        assert "llama-gpu is running and holds the GPU" in out
        assert calls_to(calls, "up") == []

    def test_gpu_service_starts_beside_an_exited_other(self, run_make):
        rc, out, calls = run_make("up", "vllm-gpu", exited=("llama-gpu",))
        assert rc == 0, out
        assert calls_to(calls, "up") == [f"compose -f {COMPOSE} up -d vllm-gpu"]

    def test_cpu_starts_while_a_gpu_service_runs(self, run_make):
        rc, out, calls = run_make("up", "llama-cpu", running=("vllm-gpu",))
        assert rc == 0, out
        assert calls_to(calls, "up") == [f"compose -f {COMPOSE} up -d llama-cpu"]

    def test_service_name_is_not_a_target_on_its_own(self, run_make):
        rc, out, calls = run_make("llama-cpu")
        assert rc != 0
        assert "No rule to make target" in out
        assert calls == []


class TestDown:
    def test_bare_down_removes_the_stack_and_its_orphans(self, run_make):
        rc, out, calls = run_make("down")
        assert rc == 0, out
        assert calls == [f"compose -f {COMPOSE} down --remove-orphans"]

    def test_named_service_is_stopped_and_removed(self, run_make):
        rc, out, calls = run_make("down", "llama-gpu")
        assert rc == 0, out
        assert calls == [f"compose -f {COMPOSE} rm --stop --force llama-gpu"]

    def test_unknown_service_is_refused(self, run_make):
        rc, out, calls = run_make("down", "nginx")
        assert rc != 0
        assert "unknown service: nginx" in out
        assert calls == []

    def test_clean_removes_orphans_too(self, run_make):
        rc, out, calls = run_make("clean")
        assert rc == 0, out
        assert calls == [f"compose -f {COMPOSE} down -v --remove-orphans"]


class TestRestart:
    def test_restarts_only_the_running_services(self, run_make):
        rc, out, calls = run_make(
            "restart", running=("llama-cpu", "vllm-gpu"), exited=("llama-gpu",)
        )
        assert rc == 0, out
        assert calls_to(calls, "restart") == [
            f"compose -f {COMPOSE} restart llama-cpu vllm-gpu"
        ]

    def test_nothing_running_restarts_nothing(self, run_make):
        rc, out, calls = run_make("restart", exited=("llama-gpu",))
        assert rc == 0, out
        assert "No service is running" in out
        assert calls_to(calls, "restart") == []


class TestStatus:
    def test_reports_ok_down_and_skip(self, run_make):
        rc, out, _ = run_make(
            "status", running=("llama-cpu", "vllm-gpu"), healthy=("llama-cpu",)
        )
        assert rc == 0, out
        assert "[OK] llama-cpu (8001)" in out
        assert "[SKIP] llama-gpu (8002): not running" in out
        assert "[DOWN] vllm-gpu (8003)" in out

    def test_a_failed_start_reads_down_not_skip(self, run_make):
        _, out, _ = run_make("status", exited=("llama-gpu",))
        assert "[DOWN] llama-gpu (8002)" in out
        assert "[SKIP] llama-gpu" not in out

    def test_probes_only_the_services_with_a_container(self, run_make):
        _, _, calls = run_make("status", running=("llama-gpu",), healthy=("llama-gpu",))
        assert calls_to(calls, "exec") == [
            f"compose -f {COMPOSE} exec -T llama-gpu curl -sf -o /dev/null "
            "http://localhost:8002/v1/health"
        ]

    def test_nothing_running_skips_every_service(self, run_make):
        _, out, _ = run_make("status")
        assert out.count("[SKIP]") == 3
        assert "[DOWN]" not in out and "[OK]" not in out
