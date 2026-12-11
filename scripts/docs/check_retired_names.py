#!/usr/bin/env python3
"""Fail the quality gate when a retired name is still in use anywhere in the tree.

check_doc_refs.py catches a document naming a path that does not exist. It cannot
catch a *renamed* file, because the classifier requires a slash: a bare
`docker-compose.yaml` in prose is not a path claim and is never checked.
Loosening that rule was measured and rejected -- accepting extension-bearing
tokens with no slash produced 361 new failures, because prose legitimately says
`config.json`, `main.rs`, and `manifest.json`.

So this takes the opposite approach. Rather than infer which tokens are claims,
it holds an explicit table of names that have been retired, and fails on any
occurrence of one. That has no false positives by construction, and it names the
replacement in the error, so the fix is mechanical rather than archaeological.

The table is the point. Adding an entry when you rename something is what makes
the next rename self-policing; a rename that skips this file is a rename whose
stragglers will be found by a human months later, which is the failure mode the
whole documentation campaign exists to end.

Unlike check_doc_refs.py this scans code as well as documentation, because a
retired filename hides in shell recipes, Python, Dockerfiles, and templates just
as readily as in prose -- and there it is a broken command, not a stale sentence.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from common.output import Printer  # noqa: E402

# The one replacement every name the inference-only trim deleted shares: nothing
# took their place, and the pre-trim commit is where each can be read again.
TRIM_REPLACEMENT = (
    "nothing; deleted in the inference-only trim, recover with git show b6402ab:<path>"
)

# The same for the benchmark tooling, removed whole rather than trimmed because it
# is to be rewritten: nothing replaces it yet, and the old version is at the same
# commit.
BENCH_REPLACEMENT = (
    "nothing; the benchmark tooling was removed to be rewritten, recover the old "
    "version with git show b6402ab:<path>"
)

# The same for the agent tooling removed on 2026-12-11: nothing replaces the
# contained sandbox, the host runners or the OpenCode side, and the last commit
# that holds them is where each can be read again.
AGENT_TOOLING_REPLACEMENT = (
    "nothing; the agent sandbox, host runners and OpenCode tooling were removed, "
    "recover with git show 8c228cb:<path>"
)

# The OpenCode tree left in two steps: its bench agent and command went with the
# benchmark tooling, so they are not at 8c228cb, and the rest went with the agent
# tooling. One key covers the whole tree, so its replacement names both commits.
OPENCODE_REPLACEMENT = (
    "nothing; the OpenCode tooling was removed, recover with git show "
    "8c228cb:<path>, or b6402ab:<path> for the bench agent and command"
)

# open-webui, removed on 2026-12-11: unused, and crash-looping on the workstation.
# Nothing replaces it; the services' OpenAI-compatible APIs are what a client uses.
OPEN_WEBUI_REPLACEMENT = (
    "nothing; the chat front end was removed as unused, recover its service block "
    "with git show ee6384b:docker-compose.inference.yaml"
)

# The deleted tests and fixtures of the agent tooling, by file name. They are
# identifier keys, so a path under tests/agents/ fires as well as the bare name a
# README table uses.
DELETED_AGENT_TESTS = (
    "test_check_agent_versions.py",
    "test_preflight.py",
    "preflight_fixture",
    "test_runpod_idle.py",
    "runpod_fractional_fixture.json",
    "runpod_idle_fixture.json",
    "runpod_warm_fixture.json",
    "test_sandbox_seed.py",
    "broken_completed_task.md",
    "drifted_doc.md",
    "noisy_speedup_claim.md",
    "planted_defect",
    "unverified_ledger.md",
)

# Keys that are identifiers rather than file paths: a renamed variable, symbol,
# library or log prefix, the file name of a deleted script, test, fixture or
# page, and the deleted image directory. Their leading guard refuses only a word character, so they fire
# after the `/`, `$`, `{` or `.` that a path, a make variable or a shell
# expansion puts in front of them. A path key keeps the stricter guard, which is
# what lets a file moved under a directory stop matching at its new path.
IDENTIFIER_KEYS = frozenset(
    {
        "LLAMA_ZEN5_MODEL",
        "libzen5_optimizer",
        "zen5_optimizer",
        "ZEN5_OPTIMIZER_NAME",
        "ZEN5_OPTIMIZER_VERSION",
        "zen5-optimizer",
        "zen5_turbo",
        "ZEN5_TURBO_MODULE_NAME_H",
        "ZEN5_FLAGS",
        "add_zen5_test",
        "ZEN5_LOADED",
        "docker/agents",
        "check-agent-versions.sh",
        "gen_opencode_agents.py",
        "preflight-scan.sh",
        "role-acceptance.sh",
        "runpod-idle-check.sh",
        "agent-sandbox.md",
        "docker_agents_overview.md",
        "tooling-parity.md",
        *DELETED_AGENT_TESTS,
        # The service name, which the image reference spells after a `/`.
        "open-webui",
    }
)

# Retired name -> (replacement, why it was retired). Both halves are shown in the
# failure, so the reason should read as an explanation to whoever hits it.
RETIRED: dict[str, tuple[str, str]] = {
    "hugepages/README.md": (
        "docker/llama-cpu/hugepages/README.md",
        "the huge-page interceptor is built by, and used only by, the llama-cpu image, so its sources moved under that image's build context on 2026-09-19; a root-level directory implied a component of its own",
    ),
    "hugepages/Makefile": (
        "docker/llama-cpu/hugepages/Makefile",
        "the same move; see hugepages/README.md above",
    ),
    "hugepages/CMakeLists.txt": (
        "docker/llama-cpu/hugepages/CMakeLists.txt",
        "the same move; see hugepages/README.md above",
    ),
    "hugepages/build.sh": (
        "docker/llama-cpu/hugepages/build.sh",
        "the same move; see hugepages/README.md above",
    ),
    "hugepages/docs/hugepages-explicit.md": (
        "docker/llama-cpu/hugepages/docs/hugepages-explicit.md",
        "the same move; see hugepages/README.md above",
    ),
    "hugepages/src/zen5_optimizer.cpp": (
        "docker/llama-cpu/hugepages/src/cpu_optimizer.cpp",
        "the same move, and since renamed with the library; the zen5_optimizer row below fires on the file at any path",
    ),
    "hugepages/src/cpu_validator.cpp": (
        "docker/llama-cpu/hugepages/src/cpu_validator.cpp",
        "the same move; see hugepages/README.md above",
    ),
    "hugepages/src/cpu_validator.h": (
        "docker/llama-cpu/hugepages/src/cpu_validator.h",
        "the same move; see hugepages/README.md above",
    ),
    "hugepages/src/config.h": (
        "docker/llama-cpu/hugepages/src/config.h",
        "the same move; see hugepages/README.md above",
    ),
    "hugepages/src/memory/hugepage_wrapper.cpp": (
        "docker/llama-cpu/hugepages/src/memory/hugepage_wrapper.cpp",
        "the same move; see hugepages/README.md above",
    ),
    "hugepages/tests/README.md": (
        "docker/llama-cpu/hugepages/tests/README.md",
        "the same move; see hugepages/README.md above",
    ),
    "hugepages/tests/run_tests.sh": (
        "docker/llama-cpu/hugepages/tests/run_tests.sh",
        "the same move; see hugepages/README.md above",
    ),
    # The llama-cpu model variable and the hugepages library were named for the
    # CPU generation and renamed for the service on 2026-12-11. The library's own
    # check accepts any AVX-512 CPU, so "zen5" overstated what it requires.
    # Compose no longer falls back to the old variable: a local env file that
    # sets only LLAMA_ZEN5_MODEL leaves llama-cpu without a model. Names that
    # describe the hardware stay -- -march=znver5, "Zen 5" in prose, and the
    # tests that detect the microarchitecture -- so every key here is one of the
    # library's own identifiers, never the bare word. Every key is in
    # IDENTIFIER_KEYS: the old names were spelled after a `/` as often as not
    # (/app/libzen5_optimizer.so, ${PROJECT_ROOT}/build/..., $(SRC_DIR)/...,
    # /tmp/zen5_optimizer/, LLAMA_CPU_MODEL/LLAMA_ZEN5_MODEL), and a path-style
    # key would miss every one of those.
    "LLAMA_ZEN5_MODEL": (
        "LLAMA_CPU_MODEL",
        "the llama-cpu model variable, renamed for the service; compose has no fallback to the old name, so rename it in the local env file as well",
    ),
    # Unsuffixed, so the `grep -c libzen5_optimizer` of a /proc/<pid>/maps check
    # fires as well as every path to the .so.
    "libzen5_optimizer": (
        "libcpu_optimizer",
        "the hugepages LD_PRELOAD library, renamed for the service; rebuild the llama-cpu image so /app holds libcpu_optimizer.so",
    ),
    # The project, CMake target, entry-point source file and Dockerfile build
    # directory. `libzen5_optimizer` is left to the key above: the word
    # character before this one refuses it.
    "zen5_optimizer": (
        "cpu_optimizer",
        "the hugepages library's name, CMake target, entry-point source (src/cpu_optimizer.cpp) and Dockerfile build directory, renamed with the shared object",
    ),
    "ZEN5_FLAGS": (
        "CPU_FLAGS",
        "the library's CMake compiler-flag list, renamed with the library",
    ),
    "ZEN5_TURBO_MODULE_NAME_H": (
        "CPU_OPTIMIZER_MODULE_NAME_H",
        "the header-guard example in .styles/CPP_STYLE.md, renamed with the namespace",
    ),
    "add_zen5_test": (
        "add_cpu_test",
        "the test-registration function in the library's tests/CMakeLists.txt, renamed with the library",
    ),
    "ZEN5_LOADED": (
        "OPTIMIZER_LOADED",
        "the variable scripts/utils/dependency_check.sh counts the mapped library into, renamed with the library",
    ),
    "ZEN5_OPTIMIZER_NAME": (
        "CPU_OPTIMIZER_NAME",
        "the library's name macro in src/config.h, renamed with the library",
    ),
    "ZEN5_OPTIMIZER_VERSION": (
        "CPU_OPTIMIZER_VERSION",
        "the library's version macro in src/config.h, renamed with the library",
    ),
    "zen5-optimizer": (
        "cpu-optimizer",
        "the library's log prefix; a grep of the container log for the old prefix now finds nothing",
    ),
    "zen5_turbo": (
        "cpu_optimizer",
        "the library's C++ namespace, renamed with the library",
    ),
    # docs/verification/ grew a folder per tier on 2026-09-18, so that a human
    # scanning it saw categories rather than a dozen loose files. The tier
    # folders went with their tiers in the inference-only trim; bugs/ and
    # hardware/ remain.
    "docs/verification/hardware-stress.md": (
        "docs/verification/hardware/hardware-stress.md",
        "the verification directory grew a folder per tier on 2026-09-18; the hardware stress runbook moved under hardware/",
    ),
    "docs/verification/known-bugs.md": (
        "docs/verification/bugs/known-bugs.md",
        "the verification directory grew a folder per tier on 2026-09-18; the live ledger moved under bugs/",
    ),
    "docs/verification/ledger-archive.md": (
        "docs/verification/archive/ledger-archive.md",
        "the verification directory grew a folder per tier on 2026-09-18; the frozen ledger history sits with the other frozen records in archive/",
    ),
    "docs/verification/bugs/ledger-archive.md": (
        "docs/verification/archive/ledger-archive.md",
        "frozen history moved beside the other frozen records on 2026-09-18; known-bugs.md stays live in bugs/",
    ),
    "docker-compose.yaml": (
        "docker-compose.inference.yaml",
        "the inference compose file gained a domain suffix, matching the "
        "agents compose file then beside it; a bare `docker compose` with no "
        "-f no longer finds it",
    ),
    "gpu_benchmark_results": (
        "/mnt/ai-data/benchmarks/nsys",
        "Nsight reports are run data, and run data lives on the data SSD beside "
        "the models rather than in a worktree that a branch switch can carry "
        "away. The directory had two creators -- the nsys bind mounts and a "
        "CWD-relative mkdir in the GPU benchmark script, since removed with the "
        "rest of the benchmark tooling -- so removing either alone would not "
        "have stopped it reappearing",
    ),
    # ComfyUI and the diffusion stack left this repository entirely. Nothing
    # replaced them here: image and video generation is a different problem
    # with a different dependency graph -- its own torch pin, its own pip
    # environment, its own custom-node checkouts -- and carrying it beside the
    # LLM stack meant one repository answering to two sets of version
    # constraints. Each key below names something deleted, so the replacement
    # half says so rather than pointing at a path that is not there.
    "./outputs/comfyui": (
        "nothing; removed with the ComfyUI service",
        "generated images and video were multi-GB data with no reason to sit "
        "next to source; the mount put them one `git add -A` away from a "
        "commit, and .gitignore had no entry for the directory. The output "
        "tree moved to /mnt/ai-data before the service itself was retired",
    ),
    "/mnt/ai-data/comfyui": (
        "nothing; removed with the ComfyUI service",
        "the output tree on the data SSD, created by setup_data_ssd.sh and "
        "bound into the container; both ends went with the service",
    ),
    "docker/comfyui/": (
        "nothing; removed with the ComfyUI service",
        "the only image in the tree built on stdlib venv and pip rather than "
        "uv against uv.lock, and the only one setting PYTHONPATH -- it had to "
        "be, because its torch pin and its custom-node requirements could not "
        "resolve against the core environment",
    ),
    "make/comfy.mk": (
        "nothing; removed with the ComfyUI service",
        "held comfy-up/down/logs/shell/build/status and the art-mode and "
        "llm-mode swap targets; every one of them addressed the retired "
        "service",
    ),
    "make art-mode": (
        "nothing; removed with the ComfyUI service",
        "stopped the GPU LLM services and started ComfyUI in their place. "
        "With one fewer GPU consumer there is nothing to swap between",
    ),
    "make llm-mode": (
        "make up llama-gpu",
        "the counterpart to art-mode, meaningful only as `switch back`; "
        "starting a GPU LLM service is `make up llama-gpu` or `make up vllm-gpu`",
    ),
    "scripts/models/download_art_models.sh": (
        "nothing; removed with the ComfyUI service",
        "fetched diffusion checkpoints, text encoders, VAEs and LoRAs into "
        "models/diffusion_models, models/clip and models/vae -- the three "
        "model directories retired alongside it",
    ),
    "docs/inference/art-generation.md": (
        "nothing; removed with the ComfyUI service",
        "the service overview; the inference docs now cover llama.cpp and vLLM only",
    ),
    "./workflows": (
        "nothing; removed with the ComfyUI service",
        "held the ComfyUI workflow JSON templates and was bind-mounted to "
        "/app/user/default/workflows. Keyed with the ./ prefix so the bare "
        "word, which names unrelated things in agent tooling, stays legal",
    ),
    # The tests/utils/ split. Keyed per file rather than on the directory:
    # tests/utils/ still exists and still holds the scripts/utils/ reporters, so
    # a bare `tests/utils` key would fire on the files that correctly stayed.
    **{
        f"tests/utils/{name}": (
            f"tests/{dest}/{name}",
            "tests/utils/ covers the scripts/utils/ host reporters, as its "
            "README has always said; the common/ and scripts/docs/ suites had "
            "accumulated there against that scope and moved to directories "
            "that mirror what they test",
        )
        for name, dest in (
            ("test_common_output.py", "common"),
            ("test_doc_refs.py", "docs"),
            ("test_retired_names.py", "docs"),
        )
    },
    # The inventory generator grew from one kind (test directories) to four on
    # 2026-09-20 and dropped "test" from its name; the marker pair moved from
    # `test-inventory` to `inventory:<kind>` in the same change.
    "scripts/docs/gen_test_inventory.py": (
        "scripts/docs/gen_inventory.py",
        "the generator renders modules, directories and pages as well as tests since 2026-09-20",
    ),
    "scripts/docs/check_test_inventory.py": (
        "scripts/docs/check_inventory.py",
        "the gate covers every README carrying an inventory marker since 2026-09-20",
    ),
    "tests/docs/test_gen_test_inventory.py": (
        "tests/docs/test_gen_inventory.py",
        "renamed with the generator on 2026-09-20",
    ),
    # The inference-only trim (2026-12-10) deleted the training tier, the interp
    # tier, the Rust harness, the documentation site and the Gemma 4 model
    # facts. Nothing replaced them, so every key below shares one replacement:
    # the last commit that holds them. Each key is a path or command a living
    # document could still copy from memory. Keys are the bare spellings; the
    # pattern refuses a following word character, so a longer path beginning
    # with one (a file under a deleted directory) is left to check_doc_refs.py.
    #
    # Tier code: the Rust harness's workspace, and the JSON contracts its
    # records shared with the Python tiers.
    **dict.fromkeys(
        ("rust-harness/", "schemas/"),
        (
            TRIM_REPLACEMENT,
            "tier code deleted in the inference-only trim; the repository serves models through llama.cpp and vLLM only",
        ),
    ),
    # Compose files and env templates of the deleted tiers.
    **dict.fromkeys(
        (
            "docker-compose.training.yaml",
            "docker-compose.interp.yaml",
            "docker-compose.rust-harness.yaml",
            "env.training.example",
            "env.interp.example",
        ),
        (
            TRIM_REPLACEMENT,
            "a deleted tier's compose file or env template; docker-compose.inference.yaml is the compose file that remains",
        ),
    ),
    # Make fragments of the deleted tiers, the site and the verification runner.
    **dict.fromkeys(
        (
            "make/training.mk",
            "make/interp.mk",
            "make/harness.mk",
            "make/site.mk",
            "make/verify.mk",
        ),
        (
            TRIM_REPLACEMENT,
            "a make fragment deleted in the inference-only trim; `make help` lists the targets that remain",
        ),
    ),
    # The deleted tiers' command-line entry points.
    **dict.fromkeys(
        ("python -m training", "python -m interp"),
        (
            TRIM_REPLACEMENT,
            "a deleted tier's CLI; no Python package left in the tree has a command line of its own",
        ),
    ),
    # Shared modules whose every consumer was a deleted tier.
    **dict.fromkeys(
        ("common/serving.py", "common/obs/"),
        (
            TRIM_REPLACEMENT,
            "a common module whose consumers were all deleted tiers; common/ keeps output.py",
        ),
    ),
    # The Gemma 4 model facts, transcripts and contracts.
    "docs/models/": (
        TRIM_REPLACEMENT,
        "the Gemma 4 model facts described the checkpoints the deleted tiers trained and served; the inference services document their own models",
    ),
    # The benchmark tooling, removed after the trim because it is to be rewritten
    # rather than repaired. The measured results under docs/optimizations/ stay;
    # the scripts that produced them, their corpus, and the agent files that
    # drove them do not. The scripts are keyed both bare and with a leading ./,
    # because the documents ran them as ./scripts/benchmark/<script> and the
    # leading guard refuses a preceding `.` or `/`. Every key carries a path
    # prefix, so the bare words `benchmark` and `bench-runner` and the
    # `datasets` package stay legal.
    **dict.fromkeys(
        (
            spelling
            for path in (
                "scripts/benchmark/",
                "scripts/benchmark/README.md",
                "scripts/benchmark/benchmark_cpu.sh",
                "scripts/benchmark/benchmark_gpu.sh",
                "scripts/benchmark/server-bench.py",
                "scripts/benchmark/test_perplexity.sh",
                "scripts/benchmark/datasets",
            )
            for spelling in (path, f"./{path}")
        ),
        (
            BENCH_REPLACEMENT,
            "the latency, throughput and perplexity scripts and their Wikitext-2 corpus; measurement tooling is to be rewritten, and the results they produced stay under docs/optimizations/",
        ),
    ),
    **dict.fromkeys(
        (
            ".claude/skills/benchmarking/",
            ".claude/skills/benchmarking/SKILL.md",
            ".claude/agents/bench-runner.md",
            ".claude/commands/bench.md",
        ),
        (
            BENCH_REPLACEMENT,
            "the agent skill, subagent and command that drove the removed benchmark scripts; the one-GPU-job-at-a-time rule in AGENTS.md still governs any measurement",
        ),
    ),
    "python -m bench": (
        BENCH_REPLACEMENT,
        "the benchmark command line the compose A/B comments cited; no bench package is in the tree, and an A/B arm is now a value set in the compose environment",
    ),
    # The agent sandbox, the host runners and the OpenCode tooling, removed on
    # 2026-12-11. Agent sessions run off the workstation, so a contained Docker
    # sandbox, its egress proxy and the make targets that drove them describe
    # nothing; .claude/ is the only agent tooling left, and the "Execution
    # environment (agents)" section of AGENTS.md states what a session can do.
    #
    # The two directory keys are bare: the trailing guard permits a following
    # `/`, so `docker/agents` and `.opencode` fire on every path beneath them.
    # `docker/agents` and each deleted script, test and fixture are in
    # IDENTIFIER_KEYS, as is each deleted page, so they fire after a `/` too:
    # /docker/agents/README.md, ../docs/sandbox/agent-sandbox.md,
    # $CLAUDE_PROJECT_DIR/scripts/agents/runpod-idle-check.sh,
    # tests/agents/planted_defect/. The bare `opencode` is the CLI the runners
    # invoked; the `.` before `.opencode` refuses it there, so the tree keeps its
    # own replacement. The make targets are keyed bare, one key per
    # target, because the trailing guard refuses a following `-`: agent-sandbox
    # does not fire on agent-sandbox-build, and a bare key still fires on
    # `make agent-sandbox`. What stays legal by construction: the scripts/agents/
    # and tests/agents/ directories and guard.sh, the `sandbox` dependency group,
    # TIER=sandbox, docs/sandbox/, .claude/agents/, and the worktree targets.
    **dict.fromkeys(
        (
            "docker-compose.agents.yaml",
            "docker/agents",
            "Dockerfile.agents",
            "Dockerfile.proxy",
            "squid.conf",
            "opencode.sandbox.json",
            "opencode.json",
            "opencode",
        ),
        (
            AGENT_TOOLING_REPLACEMENT,
            "the agent sandbox image, its egress proxy and the OpenCode configuration; agent sessions run off the workstation and .claude/ is the only agent tooling",
        ),
    ),
    ".opencode": (
        OPENCODE_REPLACEMENT,
        "the OpenCode agents, commands and plugins generated from .claude/; .claude/ is the only agent tooling",
    ),
    **dict.fromkeys(
        (
            "check-agent-versions.sh",
            "gen_opencode_agents.py",
            "preflight-scan.sh",
            "role-acceptance.sh",
            "runpod-idle-check.sh",
        ),
        (
            AGENT_TOOLING_REPLACEMENT,
            "a script of the removed agent tooling: the CLI pin check, the OpenCode agent generator, the supply-chain preflight, the LLM role acceptance runner and the RunPod spend check; scripts/agents/ keeps guard.sh",
        ),
    ),
    **dict.fromkeys(
        DELETED_AGENT_TESTS,
        (
            AGENT_TOOLING_REPLACEMENT,
            "a test or fixture of the removed agent tooling; tests/agents/ keeps the guard, settings and worktree tests",
        ),
    ),
    **dict.fromkeys(
        (
            "agent-sandbox.md",
            "docker_agents_overview.md",
            "tooling-parity.md",
        ),
        (
            AGENT_TOOLING_REPLACEMENT,
            'a page that documented the removed agent sandbox or the OpenCode parity; the execution model is the "Execution environment (agents)" section of AGENTS.md',
        ),
    ),
    **dict.fromkeys(
        (
            "agent-sandbox",
            "agent-sandbox-build",
            "agent-sandbox-clean",
            "agent-run",
            "agent-export",
            "agent-role-tests",
            "agent-skeptic-test",
            "agent-versions",
            "agent-sync",
            "command-sync",
            "agent-parity",
            "agent-preflight",
            "agent-usage",
        ),
        (
            AGENT_TOOLING_REPLACEMENT,
            "a make target of the removed agent tooling; `make help` lists what remains, and the worktree targets are the only agent-adjacent ones",
        ),
    ),
    **dict.fromkeys(
        ("AGENTS_COMPOSE", "AGENT_USAGE_STATE", ".agent-state"),
        (
            AGENT_TOOLING_REPLACEMENT,
            "a Makefile variable or state directory of the removed host runners: the agent compose file and the token-usage ledger",
        ),
    ),
    "AI_SANDBOX": (
        AGENT_TOOLING_REPLACEMENT,
        "the variable the sandbox image set so make/quality.mk could skip what a contained session could not run; `make quality` is now one command everywhere, and quality-full and hardware-tests refuse a torch-free environment by probing for torch",
    ),
    # The fragment kept only the worktree targets when the rest of the agent
    # tooling went, so it is named for what it holds. Keyed bare as well, the
    # way make/README.md's table spells a fragment.
    "make/agents.mk": (
        "make/worktree.mk",
        "the fragment holds only the worktree targets since the agent tooling was removed on 2026-12-11",
    ),
    "agents.mk": (
        "worktree.mk",
        "the same rename; see make/agents.mk above",
    ),
    # open-webui and the targets that addressed it.
    **dict.fromkeys(
        (
            "open-webui",
            "Open WebUI",
            "open-webui-data",
            "ui-up",
            "logs-ui",
            "make demo",
        ),
        (
            OPEN_WEBUI_REPLACEMENT,
            "the chat front end, its volume, and the targets that started it, followed its logs or opened it for a demo; clients talk to the OpenAI-compatible APIs on ports 8001-8003",
        ),
    ),
    # Since 2026-12-11 `make up` takes the services to start by name, so one start
    # target per service duplicated it.
    "cpu-up": (
        "make up llama-cpu",
        "make up takes the services to start by name; a target per service duplicated it",
    ),
    "vllm-up": (
        "make up vllm-gpu",
        "the same; see cpu-up above",
    ),
    "gpu-up": (
        "make up llama-gpu, or make up vllm-gpu",
        "started both GPU services, which cannot share the card: vllm-gpu reserves 85% of it and would not start beside a loaded llama-gpu, so make up starts one of them",
    ),
    "make dev": (
        "make up llama-cpu",
        "an alias for cpu-up; see cpu-up above",
    ),
    "make/quickstart.mk": (
        "make/services.mk",
        "held only demo and dev, which went with open-webui and the per-service start targets",
    ),
}

# Directories holding no text of ours.
PRUNE_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "target",
    "__pycache__",
    ".ruff_cache",
    # pytest's tmp_path base when the default temp dir is noexec (see
    # tests/conftest.py). Generated fixtures, not our text.
    ".pytest-tmp",
}

# Extensions worth reading. Anything textual that can name a file.
SCAN_SUFFIXES = {
    # C and C++ carry the hugepages library's identifiers. A stale macro or
    # namespace fails to compile, but a stale log prefix in a string literal
    # does not, so the sources are read like any other text.
    ".c",
    ".cpp",
    ".h",
    ".md",
    ".py",
    ".sh",
    ".yaml",
    ".yml",
    ".toml",
    ".mk",
    ".json",
    ".cfg",
    ".ini",
    ".example",
    ".txt",
}

# Extensionless or oddly-named files that still carry commands.
SCAN_NAMES = {"Makefile", "Dockerfile"}
SCAN_NAME_PREFIXES = ("Dockerfile.",)

# Frozen by policy: investigation write-ups record the tree as it was on the day
# they were written, so naming the old file is accurate history.
# Same exemption set as check_doc_refs.py, for the same reason -- including the
# empty EXEMPT_PREFIXES, where that script records why docs/verification/ stopped
# being exempt on 2026-08-08. This gate has no false positives by construction,
# so narrowing it was the lower-risk half of that change.
EXEMPT_PARTS = ("investigations", "vendor", "archive")
# Agent memory records carry a `verified:` date and a `stale_when:` condition:
# they state what was true when written, and a record whose condition has fired
# is closed rather than rewritten. Renaming the symbols inside one would make it
# claim to have observed something it did not.
EXEMPT_PREFIXES: tuple[str, ...] = (".claude/agent-memory/",)
EXEMPT_SUFFIXES = ("_investigation.md",)

# Exempt by name, each for a stated reason.
EXEMPT_FILES = {
    # This file: it defines the table, so it necessarily spells every retired name.
    "scripts/docs/check_retired_names.py",
    # The unit tests, which assert on the table and so quote its keys.
    "tests/docs/test_retired_names.py",
}


def is_exempt(rel_path: str) -> bool:
    """Whether a file is outside this gate's scope."""
    parts = Path(rel_path).parts
    return (
        any(p in EXEMPT_PARTS for p in parts)
        or rel_path.startswith(EXEMPT_PREFIXES)
        or rel_path.endswith(EXEMPT_SUFFIXES)
        or rel_path in EXEMPT_FILES
    )


def wants_scan(name: str) -> bool:
    """Whether a filename looks like text that could name a file."""
    return (
        Path(name).suffix in SCAN_SUFFIXES
        or name in SCAN_NAMES
        or name.startswith(SCAN_NAME_PREFIXES)
    )


def ignored_root_dirs(root: Path) -> set[str]:
    """Root directories the .gitignore anchors and ignores whole, as `/logs/` does.

    They hold what a command wrote into the checkout -- transcripts, staged
    weights -- not text of ours, and one written by removed tooling quotes its
    retired names by nature: scanning it would fail the gate on a file nobody can
    commit. Only the anchored, glob-free, trailing-slash form is read, the same
    rule as gen_inventory.ignored_dirs, because this walk runs without git.
    """
    gitignore = root / ".gitignore"
    if not gitignore.is_file():
        return set()
    ignored = set()
    for line in gitignore.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not (line.startswith("/") and line.endswith("/")):
            continue
        if any(char in line for char in "*?[!"):
            continue
        name = line.strip("/")
        if "/" not in name:
            ignored.add(name)
    return ignored


def iter_files(root: Path) -> list[Path]:
    """Every in-scope text file under root, outside pruned and ignored directories."""
    found = []
    ignored = ignored_root_dirs(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in PRUNE_DIRS]
        if Path(dirpath) == root:
            dirnames[:] = [d for d in dirnames if d not in ignored]
        for name in filenames:
            if not wants_scan(name):
                continue
            path = Path(dirpath) / name
            if not is_exempt(str(path.relative_to(root))):
                found.append(path)
    return sorted(found)


def pattern_for(old: str) -> re.Pattern[str]:
    """Match `old` as a whole name rather than as a fragment of a longer one.

    The trailing guard deliberately permits a following `.` so a sentence ending
    in the name still matches; the cost is that a hypothetical `<old>.bak` would
    also match, which is the rarer and more tolerable error. The leading guard
    refuses a preceding `/`, so a file moved under a directory
    (hugepages/README.md to docker/llama-cpu/hugepages/README.md) is not
    flagged at its new path; the cost is that a `./<old>` spelling is missed.
    A key in IDENTIFIER_KEYS names no moved file, so its leading guard refuses
    only a word character and the name fires after a `/`, `.` or `$` as well.
    """
    lead = r"(?<!\w)" if old in IDENTIFIER_KEYS else r"(?<![\w./-])"
    return re.compile(rf"{lead}{re.escape(old)}(?![\w-])")


def find_retired(
    text: str, patterns: dict[str, re.Pattern[str]]
) -> list[tuple[int, str]]:
    """Every (line number, retired name) occurrence in text."""
    hits = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        for old, pattern in patterns.items():
            if pattern.search(line):
                hits.append((lineno, old))
    return hits


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=REPO_ROOT, help="repository root to scan"
    )
    args = parser.parse_args()
    root = args.root.resolve()
    out = Printer()

    if not RETIRED:
        out.ok("retired-names: no names are currently retired")
        return 0

    files = iter_files(root)
    # The shellcheck step's empty-set guard, for the same reason: a gate that
    # silently checked nothing is indistinguishable from one that passed.
    if not files:
        out.error(f"retired-names: enumerated zero files under {root}")
        out.line("  The gate would pass without checking anything.")
        return 1

    patterns = {old: pattern_for(old) for old in RETIRED}
    hits: list[tuple[Path, int, str]] = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            # Not text after all; nothing to check.
            continue
        for lineno, old in find_retired(text, patterns):
            hits.append((path, lineno, old))

    out.info(f"retired-names: {len(files)} files, {len(RETIRED)} retired names")
    if not hits:
        out.ok("retired-names: no retired name is still in use")
        return 0

    out.error(f"retired-names: {len(hits)} references use a retired name")
    for path, lineno, old in hits:
        replacement, _ = RETIRED[old]
        out.line(f"  {path.relative_to(root)}:{lineno}: {old} -> {replacement}")
    for old, (replacement, reason) in RETIRED.items():
        out.line(f"  {old} was replaced by {replacement}: {reason}")
    out.line("  Solution: use the replacement name.")
    out.line("  A frozen dated record may instead belong under an exemption.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
