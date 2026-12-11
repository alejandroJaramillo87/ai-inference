"""`make up <service>` and `make status`, held to one GPU service at a time.

`make up` once started every service, and vllm-gpu then failed to start: it reserves
85% of the card by default, and llama-gpu had already loaded its model onto it. The
target now takes the services to start by name. These tests hold make/services.mk to
that contract: a bare `make up` and an unknown name are refused, the two GPU services
are never started together or beside each other, and `make status` reports a service
with no container as skipped rather than down.

No container starts. Each test runs `make -f <repo>/Makefile` from tmp_path with a
fake `docker` first on PATH, which records its arguments and answers `ps --services`
and `exec` from the environment.
"""

import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MAKEFILE = REPO_ROOT / "Makefile"
COMPOSE = "docker-compose.inference.yaml"

# Records every call; `ps --services` prints FAKE_UP, `exec -T <svc> ...` succeeds
# for the services named in FAKE_HEALTHY, and up/down/restart succeed.
FAKE_DOCKER = """\
#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_DOCKER_LOG"
[ "$1" = compose ] || exit 1
shift 3
case "$1" in
  ps) [ "$2" = --services ] && printf '%s' "$FAKE_UP"; exit 0 ;;
  exec) case " $FAKE_HEALTHY " in *" $3 "*) exit 0 ;; *) exit 1 ;; esac ;;
  up|down|restart) exit 0 ;;
esac
exit 1
"""

ANSI = re.compile(r"\x1b\[[0-9;]*m")


@pytest.fixture
def run_make(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    docker = bin_dir / "docker"
    docker.write_text(FAKE_DOCKER)
    docker.chmod(0o755)
    log = tmp_path / "docker.log"
    log.touch()

    def _run(*goals: str, up: tuple[str, ...] = (), healthy: tuple[str, ...] = ()):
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
                "FAKE_UP": "".join(f"{s}\n" for s in up),
                "FAKE_HEALTHY": " ".join(healthy),
            },
            timeout=60,
        )
        output = ANSI.sub("", result.stdout + result.stderr)
        return result.returncode, output, log.read_text().splitlines()

    return _run


def started(calls: list[str]) -> list[str]:
    """The `docker compose ... up -d` calls, one per make up that reached docker."""
    return [c for c in calls if f"compose -f {COMPOSE} up -d" in c]


class TestUp:
    def test_bare_up_is_refused(self, run_make):
        rc, out, calls = run_make("up")
        assert rc != 0
        assert "make up needs a service" in out
        assert "llama-cpu llama-gpu vllm-gpu" in out
        assert started(calls) == []

    def test_unknown_service_is_refused(self, run_make):
        rc, out, calls = run_make("up", "nginx")
        assert rc != 0
        assert "unknown service: nginx" in out
        assert calls == []

    @pytest.mark.parametrize("service", ["llama-cpu", "llama-gpu", "vllm-gpu"])
    def test_one_service_starts_alone(self, run_make, service):
        rc, out, calls = run_make("up", service)
        assert rc == 0, out
        assert started(calls) == [f"compose -f {COMPOSE} up -d {service}"]

    def test_cpu_beside_a_gpu_service(self, run_make):
        rc, out, calls = run_make("up", "llama-cpu", "llama-gpu")
        assert rc == 0, out
        assert started(calls) == [f"compose -f {COMPOSE} up -d llama-cpu llama-gpu"]

    def test_both_gpu_services_are_refused(self, run_make):
        rc, out, calls = run_make("up", "llama-gpu", "vllm-gpu")
        assert rc != 0
        assert "llama-gpu and vllm-gpu cannot share the GPU" in out
        assert calls == []

    @pytest.mark.parametrize(
        ("wanted", "running"), [("vllm-gpu", "llama-gpu"), ("llama-gpu", "vllm-gpu")]
    )
    def test_gpu_service_refused_while_the_other_runs(self, run_make, wanted, running):
        rc, out, calls = run_make("up", wanted, up=(running,))
        assert rc != 0
        assert f"{running} is running and holds the GPU" in out
        assert f"stop {running}" in out
        assert started(calls) == []

    def test_cpu_starts_while_a_gpu_service_runs(self, run_make):
        rc, out, calls = run_make("up", "llama-cpu", up=("vllm-gpu",))
        assert rc == 0, out
        assert started(calls) == [f"compose -f {COMPOSE} up -d llama-cpu"]

    def test_service_name_is_not_a_target_on_its_own(self, run_make):
        rc, out, calls = run_make("llama-cpu")
        assert rc != 0
        assert "No rule to make target" in out
        assert calls == []


class TestStatus:
    def test_reports_ok_down_and_skip(self, run_make):
        rc, out, _ = run_make(
            "status", up=("llama-cpu", "vllm-gpu"), healthy=("llama-cpu",)
        )
        assert rc == 0, out
        assert "[OK] llama-cpu (8001)" in out
        assert "[SKIP] llama-gpu (8002): not running" in out
        assert "[DOWN] vllm-gpu (8003)" in out

    def test_probes_only_the_services_that_are_up(self, run_make):
        _, _, calls = run_make("status", up=("llama-gpu",), healthy=("llama-gpu",))
        probes = [c for c in calls if " exec -T " in c]
        assert probes == [
            f"compose -f {COMPOSE} exec -T llama-gpu curl -sf -o /dev/null "
            "http://localhost:8002/v1/health"
        ]

    def test_nothing_running_skips_every_service(self, run_make):
        _, out, _ = run_make("status")
        assert out.count("[SKIP]") == 3
        assert "[DOWN]" not in out and "[OK]" not in out
