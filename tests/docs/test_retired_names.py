"""Tests for scripts/docs/check_retired_names.py.

The guard's whole value is that it has no false positives: it fails only on names
someone deliberately retired. So the tests that matter are the matching-precision
ones -- that a retired name is not found inside a longer name, and above all that
the *replacement* never matches the pattern that retired it. Get that wrong and
the gate can never go green again.

The module is loaded by path, matching tests/docs/test_doc_refs.py --
scripts/ is not an importable package.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[2] / "scripts" / "docs" / "check_retired_names.py"
)


@pytest.fixture(scope="module")
def mod():
    spec = importlib.util.spec_from_file_location("check_retired_names", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestPatternFor:
    """Whole-name matching. Each case is a way the substring test would misfire."""

    @pytest.mark.parametrize(
        ("text", "why"),
        [
            ("see `docker-compose.yaml` for ports", "backticked in prose"),
            ("-f docker-compose.yaml up", "a command argument"),
            ("defined in docker-compose.yaml.", "sentence-ending period"),
        ],
    )
    def test_matches_a_real_use(self, mod, text, why):
        assert mod.pattern_for("docker-compose.yaml").search(text), why

    @pytest.mark.parametrize(
        ("text", "why"),
        [
            ("docker-compose.inference.yaml", "the replacement must never match"),
            ("docker-compose.override.yaml", "a sibling compose file"),
            ("docker-compose*.yml", "a glob naming the whole family"),
            ("my-docker-compose.yaml", "a longer name ending in the retired one"),
            ("docker-compose.yaml-old", "a longer name starting with it"),
            ("docker-compose.yml", "a different extension"),
            (
                "docker/llama-cpu/docker-compose.yaml",
                "the same name moved under a directory",
            ),
            ("./docker-compose.yaml", "a leading ./ reads as a directory prefix"),
        ],
    )
    def test_does_not_match_a_lookalike(self, mod, text, why):
        assert not mod.pattern_for("docker-compose.yaml").search(text), why


class TestRetiredTable:
    def test_every_replacement_is_clean_under_its_own_pattern(self, mod):
        """A replacement that matches its own retirement pattern is unfixable."""
        for old, (replacement, _reason) in mod.RETIRED.items():
            assert not mod.pattern_for(old).search(replacement), (
                f"{old} -> {replacement} would re-trigger the guard"
            )

    def test_every_entry_states_a_reason(self, mod):
        for old, (replacement, reason) in mod.RETIRED.items():
            assert replacement and reason.strip(), f"{old} has no stated reason"

    def test_no_retired_name_is_also_a_replacement(self, mod):
        """Retiring A to B and B to C would make the gate unsatisfiable."""
        replacements = {r for r, _ in mod.RETIRED.values()}
        assert not (replacements & set(mod.RETIRED))

    @pytest.mark.parametrize(
        ("text", "replacement"),
        [
            ("cd rust-harness/ && cargo test", "TRIM_REPLACEMENT"),
            ("docker compose -f docker-compose.training.yaml up", "TRIM_REPLACEMENT"),
            ("run `python -m training step` on the host", "TRIM_REPLACEMENT"),
            ("include make/interp.mk", "TRIM_REPLACEMENT"),
            ("python -m training_tools", None),
            ("docs/inference/engines/llama-cpp.md", None),
            # The benchmark tooling: each script bare and as the ./ command the
            # documents ran, the corpus as mounted, the directory itself, the
            # agent files that drove it, and the CLI the compose comments cited.
            ("./scripts/benchmark/benchmark_gpu.sh --help", "BENCH_REPLACEMENT"),
            ("see scripts/benchmark/benchmark_cpu.sh.", "BENCH_REPLACEMENT"),
            ("`scripts/benchmark/server-bench.py` drives it", "BENCH_REPLACEMENT"),
            ("./scripts/benchmark/test_perplexity.sh model.gguf", "BENCH_REPLACEMENT"),
            ("- ./scripts/benchmark/datasets:/app/datasets:ro", "BENCH_REPLACEMENT"),
            ("scripts/benchmark/datasets/wikitext-2-raw", "BENCH_REPLACEMENT"),
            ("the scripts in scripts/benchmark/ measure", "BENCH_REPLACEMENT"),
            ("[README](scripts/benchmark/README.md)", "BENCH_REPLACEMENT"),
            ("follow `.claude/skills/benchmarking/SKILL.md`", "BENCH_REPLACEMENT"),
            ("delegate to .claude/agents/bench-runner.md", "BENCH_REPLACEMENT"),
            ("the control arm `python -m bench` compares", "BENCH_REPLACEMENT"),
            # Lookalikes the benchmark rows must leave alone: the bare words, the
            # Python package, the Nsight directory that stays, and longer names.
            ("explorer, skeptic, bench-runner, and doc-writer", None),
            ("Run `make benchmark` for the latency table.", None),
            ('"datasets==5.0.0" in pyproject.toml', None),
            ("- /mnt/ai-data/benchmarks/nsys:/app/nsys_output", None),
            ("python -m benchmark", None),
            ("scripts/benchmarking/", None),
            ("docs/scripts/benchmark/README.md", None),
        ],
    )
    def test_the_trim_rows_fire_on_a_deleted_tier(self, mod, text, replacement):
        """The trim's rows, and the benchmark tooling's after it, fire on a deletion.

        A deleted tier's path or CLI is a hit, as is a removed benchmark script,
        its corpus, or an agent file that drove it. Each family shares one
        replacement naming the pre-trim commit, so the failure tells the reader
        where the deleted file can still be read.
        """
        found = mod.find_retired(
            text, {old: mod.pattern_for(old) for old in mod.RETIRED}
        )
        assert bool(found) is (replacement is not None), (text, found)
        for _lineno, old in found:
            assert mod.RETIRED[old][0] == getattr(mod, replacement)

    @pytest.mark.parametrize(
        ("text", "replacement"),
        [
            # The compose file, the image directory at any depth and in the
            # repo-root spelling, its files by bare name, and the OpenCode tree.
            ("docker compose -f docker-compose.agents.yaml up", "AGENT_TOOLING"),
            ("see docker/agents/Dockerfile.agents", "AGENT_TOOLING"),
            ("`/docker/agents/README.md` explains the image", "AGENT_TOOLING"),
            ("COPY docker/agents/proxy/squid.conf /etc/", "AGENT_TOOLING"),
            ("`Dockerfile.agents` pins the CLI versions", "AGENT_TOOLING"),
            ("the allowlist lives in `squid.conf`", "AGENT_TOOLING"),
            # The OpenCode tree names both commits: its bench files left earlier.
            ("the `.opencode/` mirror", "OPENCODE"),
            (".opencode/plugin/guard.ts pipes its args here", "OPENCODE"),
            (".opencode/commands/bench.md", "OPENCODE"),
            # The OpenCode CLI the runners invoked.
            ('opencode run --auto "verify the task"', "AGENT_TOOLING"),
            ("make x AGENT=opencode", "AGENT_TOOLING"),
            ("`opencode.json` at the root", "AGENT_TOOLING"),
            # Each deleted script, bare, prefixed and as the ./ command.
            ("./scripts/agents/preflight-scan.sh .", "AGENT_TOOLING"),
            ("scripts/agents/runpod-idle-check.sh warns", "AGENT_TOOLING"),
            ("| `gen_opencode_agents.py` | generator |", "AGENT_TOOLING"),
            ("see scripts/agents/role-acceptance.sh.", "AGENT_TOOLING"),
            ("./scripts/agents/check-agent-versions.sh", "AGENT_TOOLING"),
            # A hook command and a test path: the file name fires after any `/`.
            (
                "$CLAUDE_PROJECT_DIR/scripts/agents/runpod-idle-check.sh",
                "AGENT_TOOLING",
            ),
            ("tests/agents/planted_defect/window.py", "AGENT_TOOLING"),
            ("| `drifted_doc.md` | doc-auditor fixture |", "AGENT_TOOLING"),
            # The deleted pages, prefixed and as a relative link.
            ("docs/sandbox/agent-sandbox.md", "AGENT_TOOLING"),
            ("[overview](docker_agents_overview.md)", "AGENT_TOOLING"),
            ("see docs/agents/tooling-parity.md", "AGENT_TOOLING"),
            ("[guide](../docs/sandbox/agent-sandbox.md)", "AGENT_TOOLING"),
            # The make targets, one key each, and the sandbox variable.
            ("make agent-sandbox AGENT=claude NAME=x", "AGENT_TOOLING"),
            ("`make agent-sandbox-build`", "AGENT_TOOLING"),
            ("then make agent-sandbox-clean.", "AGENT_TOOLING"),
            ("`make agent-run PROMPT=x`", "AGENT_TOOLING"),
            ("make command-sync", "AGENT_TOOLING"),
            ("make agent-usage", "AGENT_TOOLING"),
            ("`make`, `prune`, `agent-sandbox-clean`", "AGENT_TOOLING"),
            ("AGENTS_COMPOSE ?= docker-compose.agents.yaml", "AGENT_TOOLING"),
            ("AGENT_USAGE_STATE ?= .agent-state/usage.jsonl", "AGENT_TOOLING"),
            ("ifdef AI_SANDBOX", "AGENT_TOOLING"),
            ("AI_SANDBOX=1 make quality", "AGENT_TOOLING"),
            # The fragment rename.
            ("include $(MK_DIR)make/agents.mk", "make/worktree.mk"),
            ("| `agents.mk` | Agent Tooling |", "worktree.mk"),
            # What survives the removal and must stay legal.
            ("make worktree-foo TIER=sandbox", None),
            ("uv sync --only-group dev --only-group sandbox", None),
            ("[TIER] sandbox: torch absent", None),
            ("docs/sandbox/README.md", None),
            ("docs/sandbox/security-architecture.md", None),
            ("scripts/agents/guard.sh", None),
            ("./scripts/agents/guard.sh", None),
            ("scripts/agents/README.md", None),
            ("tests/agents/test_guard.py", None),
            (".claude/agents/skeptic.md", None),
            ("make/worktree.mk", None),
            ("make worktree-clean foo", None),
            ("make worktree-clean-foo", None),
            ("docs/agents/README.md", None),
            (".claude/agent-memory/doc-auditor/MEMORY.md", None),
            ("docker-compose.inference.yaml", None),
            ("the agent sandbox was removed", None),
        ],
    )
    def test_the_agent_tooling_rows_fire_on_a_removed_name(
        self, mod, text, replacement
    ):
        """Each family the agent tooling removal retired is a hit; survivors are not.

        A removed path, page, script, make target or the sandbox variable names
        the commit that still holds it; the fragment rename names the new file.
        The lookalikes are the things that kept the word: the sandbox dependency
        group and tier, docs/sandbox/, guard.sh, and the worktree targets.
        """
        found = mod.find_retired(
            text, {old: mod.pattern_for(old) for old in mod.RETIRED}
        )
        assert bool(found) is (replacement is not None), (text, found)
        expected = {
            "AGENT_TOOLING": mod.AGENT_TOOLING_REPLACEMENT,
            "OPENCODE": mod.OPENCODE_REPLACEMENT,
        }.get(replacement, replacement)
        for _lineno, old in found:
            assert mod.RETIRED[old][0] == expected, (text, old)

    @pytest.mark.parametrize(
        ("text", "replacement"),
        [
            # open-webui: the service, its image, its volume, its prose name and
            # the targets that addressed it.
            ("  open-webui:", "OPEN_WEBUI"),
            ("image: ghcr.io/open-webui/open-webui:latest@sha256:a26e", "OPEN_WEBUI"),
            ("- open-webui-data:/app/backend/data", "OPEN_WEBUI"),
            ("and Open WebUI in front of them", "OPEN_WEBUI"),
            ("make ui-up", "OPEN_WEBUI"),
            ("`make logs-ui`", "OPEN_WEBUI"),
            ("make demo", "OPEN_WEBUI"),
            # The per-service start targets, now `make up <service>`.
            ("make cpu-up", "make up llama-cpu"),
            ("`make vllm-up` starts vLLM alone", "make up vllm-gpu"),
            ("make gpu-up", "make up llama-gpu, or make up vllm-gpu"),
            ("make dev", "make up llama-cpu"),
            ("include $(MK_DIR)make/quickstart.mk", "make/services.mk"),
            # What remains, and lookalikes that must stay legal.
            ("make up llama-cpu", None),
            ("make up llama-gpu vllm-gpu", None),
            ("make logs-gpu", None),
            ("make logs-vllm", None),
            ("uv sync --group dev", None),
            ("to make development easier", None),
            ('(fragments / "quickstart.mk").write_text(MK)', None),
        ],
    )
    def test_the_service_rows_fire_on_a_removed_name(self, mod, text, replacement):
        """open-webui and the per-service start targets are hits; `make up <service>` is not."""
        found = mod.find_retired(
            text, {old: mod.pattern_for(old) for old in mod.RETIRED}
        )
        assert bool(found) is (replacement is not None), (text, found)
        expected = {"OPEN_WEBUI": mod.OPEN_WEBUI_REPLACEMENT}.get(
            replacement, replacement
        )
        for _lineno, old in found:
            assert mod.RETIRED[old][0] == expected, (text, old)

    @pytest.mark.parametrize(
        ("text", "replacement"),
        [
            ("- MODEL_PATH=${LLAMA_ZEN5_MODEL}", "LLAMA_CPU_MODEL"),
            # Every spelling the old tree used, most of them after a `/`: the
            # identifier keys refuse only a preceding word character.
            ("# computed from LLAMA_CPU_MODEL/LLAMA_ZEN5_MODEL", "LLAMA_CPU_MODEL"),
            ('export LD_PRELOAD="/app/libzen5_optimizer.so"', "libcpu_optimizer"),
            (
                "cp build/libzen5_optimizer.so /tmp/libzen5_optimizer.so",
                "libcpu_optimizer",
            ),
            ('echo "${PROJECT_ROOT}/build/libzen5_optimizer.so"', "libcpu_optimizer"),
            ("`libzen5_optimizer.so` intercepts mmap()", "libcpu_optimizer"),
            ('grep -c "libzen5_optimizer" /proc/1/maps', "libcpu_optimizer"),
            ('message(STATUS "zen5_optimizer Configuration")', "cpu_optimizer"),
            ("add_library(zen5_optimizer SHARED ...)", "cpu_optimizer"),
            ("SOURCES = $(SRC_DIR)/zen5_optimizer.cpp", "cpu_optimizer"),
            ("COPY src/ /tmp/zen5_optimizer/src/", "cpu_optimizer"),
            ("see docker/llama-cpu/hugepages/src/zen5_optimizer.cpp", "cpu_optimizer"),
            ('fprintf(stderr, "[%s]", ZEN5_OPTIMIZER_NAME);', "CPU_OPTIMIZER_NAME"),
            ('#define LOG_PREFIX "[zen5-optimizer]"', "cpu-optimizer"),
            ("grep -q zen5-optimizer container.log", "cpu-optimizer"),
            ("using namespace zen5_turbo;", "cpu_optimizer"),
            ("#ifndef ZEN5_TURBO_MODULE_NAME_H", "CPU_OPTIMIZER_MODULE_NAME_H"),
            ("add_compile_options(${ZEN5_FLAGS})", "CPU_FLAGS"),
            ("function(add_zen5_test test_name test_source)", "add_cpu_test"),
            ('if [ "$ZEN5_LOADED" -gt 0 ]; then', "OPTIMIZER_LOADED"),
            # The hardware keeps its name: the compiler target, the
            # microarchitecture in prose, and a test that detects it.
            ("-march=znver5 -mtune=znver5", None),
            ("tuned for AMD Zen 5 (Ryzen 9000)", None),
            ("def test_zen5_avx512_flags_visible(self):", None),
            ("bool detect_amd_zen5() {", None),
        ],
    )
    def test_the_cpu_rename_rows_fire_on_an_old_name(self, mod, text, replacement):
        """Each identifier the ZEN5-to-CPU rename retired is a hit; hardware names are not."""
        found = mod.find_retired(
            text, {old: mod.pattern_for(old) for old in mod.RETIRED}
        )
        assert bool(found) is (replacement is not None), (text, found)
        for _lineno, old in found:
            assert mod.RETIRED[old][0] == replacement


class TestIdentifierKeys:
    def test_every_identifier_key_is_a_retired_name(self, mod):
        """An identifier key without a row would loosen nothing and hide a typo."""
        assert not (mod.IDENTIFIER_KEYS - set(mod.RETIRED))

    def test_an_identifier_fires_after_a_slash(self, mod):
        assert mod.pattern_for("libzen5_optimizer").search("/app/libzen5_optimizer.so")

    def test_an_identifier_still_refuses_a_word_character(self, mod):
        assert not mod.pattern_for("zen5_optimizer").search("libzen5_optimizer.so")

    def test_a_path_key_keeps_the_strict_guard(self, mod):
        """A moved file must stop matching at its new path."""
        moved = "docker/llama-cpu/hugepages/README.md"
        assert not mod.pattern_for("hugepages/README.md").search(moved)


class TestIterFiles:
    def test_an_anchored_ignored_root_directory_is_not_scanned(self, mod, tmp_path):
        """A transcript the removed tooling wrote quotes its names; nobody can commit it."""
        (tmp_path / ".gitignore").write_text("/logs/\n/models/\n", encoding="utf-8")
        for rel in ("logs/sessions/a.json", "models/notes.txt", "docs/kept.md"):
            path = tmp_path / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("make agent-sandbox\n", encoding="utf-8")
        found = [p.relative_to(tmp_path).as_posix() for p in mod.iter_files(tmp_path)]
        assert found == ["docs/kept.md"]

    @pytest.mark.parametrize(
        "rule",
        ["logs/", "/logs", "/log*/", "!/logs/", "/docs/logs/"],
    )
    def test_only_the_anchored_glob_free_directory_form_is_honoured(
        self, mod, tmp_path, rule
    ):
        """A rule git would need its own matcher for is not guessed at."""
        (tmp_path / ".gitignore").write_text(f"{rule}\n", encoding="utf-8")
        path = tmp_path / "logs" / "a.md"
        path.parent.mkdir()
        path.write_text("text\n", encoding="utf-8")
        assert mod.iter_files(tmp_path) == [path]


class TestFindRetired:
    def test_reports_the_line_the_use_sits_on(self, mod):
        patterns = {"old.yaml": mod.pattern_for("old.yaml")}
        text = "intro\n\nsee old.yaml here\n"
        assert mod.find_retired(text, patterns) == [(3, "old.yaml")]

    def test_reports_nothing_for_clean_text(self, mod):
        patterns = {"old.yaml": mod.pattern_for("old.yaml")}
        assert mod.find_retired("nothing to see\n", patterns) == []


class TestWantsScan:
    @pytest.mark.parametrize(
        "name",
        ["README.md", "serving.py", "preflight.sh", "quality.mk", "Makefile"],
    )
    def test_text_files_are_scanned(self, mod, name):
        assert mod.wants_scan(name)

    @pytest.mark.parametrize("name", ["model.gguf", "logo.png", "archive.tar.gz"])
    def test_binaries_are_not(self, mod, name):
        assert not mod.wants_scan(name)

    def test_dockerfiles_are_scanned_despite_the_suffix_convention(self, mod):
        # Dockerfile.llama-gpu names the compose file in a comment; its suffix
        # is the image name, not a file type, so the extension test misses it.
        assert mod.wants_scan("Dockerfile.llama-gpu")


class TestIsExempt:
    @pytest.mark.parametrize(
        "rel",
        [
            "docs/inference/investigations/kv_cache_investigation.md",
            "docs/os/cuda_upgrade_investigation.md",
            "docs/verification/archive/ledger-archive.md",
            "scripts/docs/check_retired_names.py",
        ],
    )
    def test_frozen_records_and_the_table_itself_are_exempt(self, mod, rel):
        assert mod.is_exempt(rel)

    @pytest.mark.parametrize(
        "rel",
        [
            "README.md",
            "make/ops.mk",
            "common/output.py",
            # Exempt until 2026-08-08. The runbooks are executed, so a retired
            # name in one is a command that fails in the operator's hands.
            "docs/verification/hardware/hardware-stress.md",
            "docs/verification/bugs/known-bugs.md",
        ],
    )
    def test_living_files_are_in_scope(self, mod, rel):
        assert not mod.is_exempt(rel)


def test_the_repository_uses_no_retired_name(mod, repo_root):
    """The gate's own assertion, so a failure names the file and line."""
    patterns = {old: mod.pattern_for(old) for old in mod.RETIRED}
    hits = []
    for path in mod.iter_files(repo_root):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for lineno, old in mod.find_retired(text, patterns):
            replacement, _ = mod.RETIRED[old]
            rel = path.relative_to(repo_root)
            hits.append(f"{rel}:{lineno}: {old} -> {replacement}")
    assert not hits, "retired names are still in use:\n" + "\n".join(hits)
