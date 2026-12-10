"""Tests for scripts/docs/gen_inventory.py and its gate.

The generator renders one table per marker pair in a README, from the tree the
README describes: test modules by docstring and test count, package modules by
docstring, child directories by their README's first sentence, sibling pages by
theirs. The parts worth pinning are the ones a source can defeat -- a sentence
ending inside `module.py:` rather than at its period, a test declared inside a
class, a bold class line standing where the description paragraph goes, a child
directory with no README -- and the --check mode the quality gate runs, which
must pass on a freshly written table and fail once the README is edited by hand.
The gate adds a structural rule, that every directory under a hub is documented
by a table, and that is pinned on a scratch hub too, along with the directory
a deleted package leaves behind holding nothing but caches, which is not one to
document. The scripts kind reads a header comment rather than a docstring, so
the shapes those headers take in the tree are pinned one each; the roster kinds
read frontmatter from a fixed place under the root; the build kind reads a
Dockerfile's leading `#` block the way the scripts kind reads a shell header.

Fixtures are scratch trees rather than the repository, so the tests do not turn
red the next time a module is added.

The module is loaded by path; scripts/ is not an importable package.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "docs" / "gen_inventory.py"
GATE = REPO_ROOT / "scripts" / "docs" / "check_inventory.py"

TESTS_README = """\
# tests/inference

Hand-written prose above the markers.

<!-- inventory:tests:start -->
<!-- inventory:tests:end -->
"""

ONE = '''\
"""scripts/utils/check_py_deps_install.py: the PyTorch GPU check. Second sentence."""


def test_alpha():
    pass


def test_beta():
    pass


def helper():
    pass
'''

TWO = '''\
"""D9 run lock: acquire, release, and staleness.

A second paragraph the table does not carry.
"""


class TestLock:
    def test_acquire(self):
        pass

    def test_release(self):
        pass

    def helper(self):
        pass


def test_module_level():
    def test_nested():
        pass

    test_nested()
'''

PKG_README = """\
# pkg

The package under test: two modules and a subpackage.

<!-- inventory:dirs:start -->
<!-- inventory:dirs:end -->

<!-- inventory:modules:start -->
<!-- inventory:modules:end -->
"""

SUB_README = """\
# sub

**Frozen record -- 2026-01-01. Never updated.**

The subpackage's own description. A second sentence.
"""

DOCS_README = """\
# docs

The pages here.

<!-- inventory:pages:start -->
<!-- inventory:pages:end -->
"""


SHELL_HEADERS = {
    "own_name_dash.sh": "#!/bin/bash\n# own_name_dash.sh - Guard the call. Then more.\n",
    "own_name_double.sh": "#!/bin/bash\n#\n# own_name_double.sh -- purge the driver\n# and reinstall.\n",
    "bare.sh": "#!/bin/bash\n# Compare the pins. Second.\n",
    "stale_name.sh": "#!/bin/bash\n\n# old_updater.sh\n# This script updates cuDNN.\n",
    "set_first.sh": "#!/bin/bash\nset -euo pipefail\n\n# Preflight (I1)\n#\n# Detail.\n",
    "none.sh": "#!/bin/bash\necho hi\n",
}


@pytest.fixture(scope="module")
def mod():
    spec = importlib.util.spec_from_file_location("gen_inventory", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def tree(tmp_path):
    """A scratch root: a test directory, a package with a subpackage, and pages."""
    tests = tmp_path / "tests" / "inference"
    tests.mkdir(parents=True)
    (tests / "test_deps.py").write_text(ONE, encoding="utf-8")
    (tests / "test_lock.py").write_text(TWO, encoding="utf-8")
    (tests / "README.md").write_text(TESTS_README, encoding="utf-8")

    pkg = tmp_path / "pkg"
    (pkg / "sub").mkdir(parents=True)
    (pkg / "__init__.py").write_text('"""The package."""\n', encoding="utf-8")
    (pkg / "__main__.py").write_text('"""Entry point."""\n', encoding="utf-8")
    (pkg / "alpha.py").write_text(
        '"""Alpha does one thing. More."""\n', encoding="utf-8"
    )
    (pkg / "beta.py").write_text('"""Beta reads a | pipe."""\n', encoding="utf-8")
    (pkg / "README.md").write_text(PKG_README, encoding="utf-8")
    (pkg / "sub" / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "sub" / "README.md").write_text(SUB_README, encoding="utf-8")
    (pkg / "__pycache__").mkdir()
    (pkg / "__pycache__" / "alpha.pyc").write_bytes(b"")

    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "README.md").write_text(DOCS_README, encoding="utf-8")
    (docs / "one.md").write_text("# One\n\nThe first page. Tail.\n", encoding="utf-8")
    (docs / "two.md").write_text(
        "# Two\n\n**Operational runbook. Executed.**\n\nThe second\npage.\n",
        encoding="utf-8",
    )
    return tmp_path


def run(script: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """One of the two scripts as the quality target runs it, on a scratch tree."""
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        env={"NO_COLOR": "1", "PATH": "/usr/bin:/bin"},
    )


class TestFirstSentence:
    def test_a_sentence_ends_at_a_period_followed_by_space(self, mod):
        assert mod.first_sentence("One thing. Another thing.") == "One thing."

    def test_a_period_inside_a_path_does_not_end_it(self, mod):
        text = "scripts/utils/check_py_deps_install.py: the PyTorch GPU check. More."
        assert mod.first_sentence(text) == (
            "scripts/utils/check_py_deps_install.py: the PyTorch GPU check."
        )

    def test_a_wrapped_sentence_collapses_to_one_line(self, mod):
        assert mod.first_sentence("D9 run lock:\n  acquire\n  and release") == (
            "D9 run lock: acquire and release."
        )


class TestDescription:
    def test_the_paragraph_under_the_title_is_the_source(self, mod, tree):
        assert mod.description(tree / "docs" / "one.md", tree) == "The first page."

    def test_a_bold_class_line_is_skipped(self, mod, tree):
        assert mod.description(tree / "docs" / "two.md", tree) == "The second page."

    def test_a_line_opening_with_a_code_span_continues_the_paragraph(self, mod, tree):
        page = tree / "docs" / "span.md"
        page.write_text(
            "# Span\n\nThe directory holds\n`config.json` and more. Tail.\n",
            encoding="utf-8",
        )
        assert mod.description(page, tree) == (
            "The directory holds `config.json` and more."
        )

    def test_a_page_with_no_paragraph_is_named(self, mod, tree):
        page = tree / "docs" / "bare.md"
        page.write_text("# Bare\n\n## Section\n", encoding="utf-8")
        with pytest.raises(ValueError, match="docs/bare.md has no description"):
            mod.description(page, tree)

    def test_a_page_with_no_title_is_named(self, mod, tree):
        page = tree / "docs" / "notitle.md"
        page.write_text("Just prose.\n", encoding="utf-8")
        with pytest.raises(ValueError, match="docs/notitle.md has no H1"):
            mod.description(page, tree)


class TestRows:
    def test_module_level_and_class_nested_tests_are_counted(self, mod, tree):
        rows = mod.rows_tests(tree / "tests" / "inference", tree)
        # test_lock.py declares two methods in TestLock, one module-level
        # function, and one function nested inside it that pytest never
        # collects.
        assert [(n, c) for n, c, _ in rows] == [
            ("test_deps.py", "2"),
            ("test_lock.py", "3"),
        ]

    def test_modules_skip_init_and_main(self, mod, tree):
        rows = mod.rows_modules(tree / "pkg", tree)
        assert rows == [
            ("alpha.py", "Alpha does one thing."),
            ("beta.py", "Beta reads a | pipe."),
        ]

    def test_dirs_read_each_child_readme_and_prune_caches(self, mod, tree):
        assert mod.rows_dirs(tree / "pkg", tree) == [
            ("sub", "The subpackage's own description.")
        ]

    def test_a_directory_holding_only_caches_is_not_listed(self, mod, tree):
        """What a deleted package leaves in a checkout: caches git never tracked.

        The directory has a child that is not itself a cache, so only a walk
        of the whole subtree finds that nothing in it is a file to document.
        """
        gone = tree / "pkg" / "gone"
        (gone / "__pycache__").mkdir(parents=True)
        (gone / "__pycache__" / "a.pyc").write_bytes(b"")
        (gone / "inner" / "__pycache__").mkdir(parents=True)
        (gone / "inner" / "__pycache__" / "b.pyc").write_bytes(b"")
        assert [row[0] for row in mod.rows_dirs(tree / "pkg", tree)] == ["sub"]
        (gone / "inner" / "kept.py").write_text("", encoding="utf-8")
        with pytest.raises(ValueError, match="pkg/gone/ has no README.md"):
            mod.rows_dirs(tree / "pkg", tree)

    def test_hidden_directories_are_not_listed(self, mod, tree):
        (tree / "pkg" / ".cache").mkdir()
        (tree / "pkg" / ".cache" / "state").write_text("", encoding="utf-8")
        assert [row[0] for row in mod.rows_dirs(tree / "pkg", tree)] == ["sub"]

    def test_a_directory_the_root_gitignore_anchors_is_not_listed(self, mod, tree):
        (tree / ".gitignore").write_text(
            "/pkg/out/\n*.log\n/pkg/sub*/\nscratch/\n", encoding="utf-8"
        )
        for name in ("out", "scratch"):
            (tree / "pkg" / name).mkdir()
            (tree / "pkg" / name / "run.log").write_text("", encoding="utf-8")
        # The anchored, glob-free line prunes; the unanchored one and the glob
        # would need git to evaluate, so scratch/ is still a child to document.
        with pytest.raises(ValueError, match="pkg/scratch/ has no README.md"):
            mod.rows_dirs(tree / "pkg", tree)
        (tree / "pkg" / "scratch").rename(tree / "pkg" / "out2")
        (tree / "pkg" / "out2" / "README.md").write_text(
            "# out2\n\nKept.\n", encoding="utf-8"
        )
        assert [row[0] for row in mod.rows_dirs(tree / "pkg", tree)] == ["out2", "sub"]

    def test_a_child_without_a_readme_is_named(self, mod, tree):
        (tree / "pkg" / "orphan").mkdir()
        (tree / "pkg" / "orphan" / "x.py").write_text("", encoding="utf-8")
        with pytest.raises(ValueError, match="pkg/orphan/ has no README.md"):
            mod.rows_dirs(tree / "pkg", tree)

    def test_pages_exclude_the_readme_itself(self, mod, tree):
        assert [n for n, _ in mod.rows_pages(tree / "docs", tree)] == [
            "one.md",
            "two.md",
        ]


class TestScripts:
    @pytest.fixture()
    def scripts(self, tmp_path):
        for name, text in SHELL_HEADERS.items():
            (tmp_path / name).write_text(text, encoding="utf-8")
        (tmp_path / "tool.py").write_text('"""Tool. More."""\n', encoding="utf-8")
        return tmp_path

    @pytest.mark.parametrize(
        ("name", "sentence"),
        [
            ("own_name_dash.sh", "Guard the call."),
            ("own_name_double.sh", "Purge the driver and reinstall."),
            ("bare.sh", "Compare the pins."),
            ("stale_name.sh", "This script updates cuDNN."),
            ("set_first.sh", "Preflight (I1)."),
            ("tool.py", "Tool."),
        ],
    )
    def test_each_header_shape_yields_its_description(
        self, mod, scripts, name, sentence
    ):
        assert mod.script_sentence(scripts / name, scripts) == sentence

    def test_a_script_without_a_header_is_named(self, mod, scripts):
        with pytest.raises(ValueError, match="none.sh has no header comment"):
            mod.rows_scripts(scripts, scripts)

    def test_rows_list_shell_and_python_only(self, mod, scripts):
        (scripts / "none.sh").unlink()
        (scripts / "README.md").write_text("# x\n", encoding="utf-8")
        (scripts / "package.json").write_text("{}", encoding="utf-8")
        names = {row[0] for row in mod.rows_scripts(scripts, scripts)}
        assert names == ({*SHELL_HEADERS} - {"none.sh"}) | {"tool.py"}


MK_TARGETS = """\
##@ Service (separate compose file)

.PHONY: svc-build svc-run

svc-build: ## Build the image
\tdocker compose build

svc-run: ## Run a one-shot task
\tdocker compose run --rm svc $(ARGS)

_internal:
\t@true

svc-serve: ## Serve the model
\tdocker compose up -d
"""

MK_NO_SECTION = """\
.PHONY: demo

demo: ## Run the demo
\t@true
"""


class TestFragments:
    @pytest.fixture()
    def fragments(self, tmp_path):
        (tmp_path / "svc.mk").write_text(MK_TARGETS, encoding="utf-8")
        (tmp_path / "README.md").write_text("# x\n", encoding="utf-8")
        return tmp_path

    def test_the_section_and_help_targets_make_the_row(self, mod, fragments):
        rows = mod.rows_fragments(fragments, fragments)
        assert rows == [
            (
                "svc.mk",
                "Service (separate compose file)",
                "`svc-build`, `svc-run`, `svc-serve`",
            )
        ]

    def test_a_fragment_without_a_section_line_is_named(self, mod, fragments):
        (fragments / "quickstart.mk").write_text(MK_NO_SECTION, encoding="utf-8")
        with pytest.raises(ValueError, match="quickstart.mk: no ##@ section line"):
            mod.rows_fragments(fragments, fragments)


class TestRoster:
    @pytest.fixture()
    def dot_claude(self, tmp_path):
        agents = tmp_path / ".claude" / "agents"
        agents.mkdir(parents=True)
        agents.joinpath("skeptic.md").write_text(
            "---\nname: skeptic\ndescription: Adversarial verifier. Invoke to check.\n"
            "tools: Read, Grep\n---\nBody.\n",
            encoding="utf-8",
        )
        commands = tmp_path / ".claude" / "commands"
        commands.mkdir()
        commands.joinpath("task.md").write_text(
            "---\ndescription: Drive one task\n---\nBody.\n", encoding="utf-8"
        )
        skill = tmp_path / ".claude" / "skills" / "bug-bash"
        skill.mkdir(parents=True)
        skill.joinpath("SKILL.md").write_text(
            "---\nname: bug-bash\ndescription: The method contract. Read it.\n---\n",
            encoding="utf-8",
        )
        return tmp_path

    def test_each_roster_reads_its_fixed_source(self, mod, dot_claude):
        assert mod.rows_roster("roles", dot_claude) == [
            ("skeptic", "Read, Grep", "Adversarial verifier.")
        ]
        assert mod.rows_roster("commands", dot_claude) == [("task", "Drive one task.")]
        assert mod.rows_roster("skills", dot_claude) == [
            ("bug-bash", "The method contract.")
        ]

    def test_a_definition_without_a_description_is_named(self, mod, dot_claude):
        (dot_claude / ".claude" / "agents" / "mute.md").write_text(
            "---\nname: mute\n---\n", encoding="utf-8"
        )
        with pytest.raises(ValueError, match="agents/mute.md has no description"):
            mod.rows_roster("roles", dot_claude)

    def test_the_kind_ignores_the_readme_directory(self, mod, dot_claude):
        readme = dot_claude / "docs" / "agents" / "README.md"
        readme.parent.mkdir(parents=True)
        readme.write_text(
            "# Agents\n\nThe roster.\n\n<!-- inventory:roles:start -->\n"
            "<!-- inventory:roles:end -->\n<!-- inventory:skills:start -->\n"
            "<!-- inventory:skills:end -->\n",
            encoding="utf-8",
        )
        assert (
            run(SCRIPT, "--root", str(dot_claude), "docs/agents/README.md").returncode
            == 0
        )
        text = readme.read_text(encoding="utf-8")
        assert "| `skeptic` | Read, Grep | Adversarial verifier. |" in text
        assert "| `bug-bash` | The method contract. |" in text


class TestRenderTable:
    def test_tests_rows_under_the_three_columns(self, mod, tree):
        table = mod.render_table(
            "tests", mod.rows_tests(tree / "tests" / "inference", tree)
        )
        assert table.splitlines() == [
            "| File | Tests | Covers |",
            "|------|-------|--------|",
            "| `test_deps.py` | 2 | scripts/utils/check_py_deps_install.py: "
            "the PyTorch GPU check. |",
            "| `test_lock.py` | 3 | D9 run lock: acquire, release, and staleness. |",
        ]

    def test_dirs_and_pages_rows_link_their_source(self, mod):
        assert mod.render_table("dirs", [("sub", "S.")]).splitlines()[2] == (
            "| [sub/](sub/README.md) | S. |"
        )
        assert mod.render_table("pages", [("one.md", "O.")]).splitlines()[2] == (
            "| [one.md](one.md) | O. |"
        )

    def test_a_pipe_in_a_docstring_is_escaped(self, mod):
        assert mod.cell("a | b") == "a \\| b"
        assert "Beta reads a \\| pipe." in mod.render_table(
            "modules", [("beta.py", "Beta reads a | pipe.")]
        )


class TestFindBlocks:
    def test_kinds_come_back_in_document_order(self, mod):
        assert mod.find_blocks(PKG_README, Path("pkg/README.md")) == ["dirs", "modules"]

    @pytest.mark.parametrize(
        "text, message",
        [
            ("<!-- inventory:tests:start -->\n", "never closes"),
            ("<!-- inventory:tests:end -->\n", "without its start"),
            ("<!-- inventory:nope:start -->\n<!-- inventory:nope:end -->\n", "unknown"),
            (
                "<!-- inventory:tests:start -->\n<!-- inventory:tests:end -->\n"
                "<!-- inventory:tests:start -->\n<!-- inventory:tests:end -->\n",
                "appears twice",
            ),
        ],
    )
    def test_a_malformed_pair_is_named(self, mod, text, message):
        with pytest.raises(ValueError, match=message):
            mod.find_blocks(text, Path("x/README.md"))


class TestGenerate:
    def test_every_table_is_spliced_between_its_markers(self, tree):
        result = run(SCRIPT, "--root", str(tree))
        assert result.returncode == 0, result.stderr
        text = (tree / "tests" / "inference" / "README.md").read_text()
        assert "Hand-written prose above the markers." in text
        assert "| `test_lock.py` | 3 |" in text
        assert text.index("<!-- inventory:tests:start -->") < text.index("| File |")
        assert text.index("| File |") < text.index("<!-- inventory:tests:end -->")
        pkg = (tree / "pkg" / "README.md").read_text()
        assert "| [sub/](sub/README.md) | The subpackage's own description. |" in pkg
        assert "| `alpha.py` | Alpha does one thing. |" in pkg
        assert pkg.index("| Directory |") < pkg.index("| Module |")
        docs = (tree / "docs" / "README.md").read_text()
        assert "| [two.md](two.md) | The second page. |" in docs

    def test_named_readmes_are_the_only_ones_touched(self, tree):
        result = run(SCRIPT, "--root", str(tree), "docs/README.md")
        assert result.returncode == 0, result.stderr
        assert "| `alpha.py` |" not in (tree / "pkg" / "README.md").read_text()
        assert "| [one.md](one.md) |" in (tree / "docs" / "README.md").read_text()

    def test_regenerating_replaces_the_previous_table(self, tree):
        assert run(SCRIPT, "--root", str(tree)).returncode == 0
        (tree / "tests" / "inference" / "test_deps.py").unlink()
        assert run(SCRIPT, "--root", str(tree)).returncode == 0
        text = (tree / "tests" / "inference" / "README.md").read_text()
        assert "test_deps.py" not in text
        assert text.count("| File | Tests | Covers |") == 1

    def test_a_module_without_a_docstring_is_named_and_fails(self, tree):
        (tree / "tests" / "inference" / "test_bare.py").write_text(
            "def test_x():\n    pass\n", encoding="utf-8"
        )
        result = run(SCRIPT, "--root", str(tree))
        assert result.returncode == 1
        assert "tests/inference/test_bare.py has no module docstring" in result.stderr

    def test_a_readme_named_without_markers_fails(self, tree):
        readme = tree / "tests" / "inference" / "README.md"
        readme.write_text("# tests/inference\n\nNo markers here.\n", encoding="utf-8")
        result = run(SCRIPT, "--root", str(tree), "tests/inference/README.md")
        assert result.returncode == 1
        assert "carries no inventory markers" in result.stderr

    def test_a_directory_with_nothing_to_list_fails(self, tree):
        for path in (tree / "tests" / "inference").glob("test_*.py"):
            path.unlink()
        result = run(SCRIPT, "--root", str(tree))
        assert result.returncode == 1
        assert "nothing to list" in result.stderr


class TestCheck:
    def test_check_passes_on_freshly_generated_tables(self, tree):
        assert run(SCRIPT, "--root", str(tree)).returncode == 0
        result = run(SCRIPT, "--root", str(tree), "--check")
        assert result.returncode == 0, result.stderr
        assert "tests/inference/README.md tests: 2 rows" in result.stderr

    def test_check_fails_and_prints_the_difference_after_a_hand_edit(self, tree):
        assert run(SCRIPT, "--root", str(tree)).returncode == 0
        readme = tree / "tests" / "inference" / "README.md"
        readme.write_text(
            readme.read_text().replace(
                "| `test_lock.py` | 3 |", "| `test_lock.py` | 9 |"
            ),
            encoding="utf-8",
        )
        result = run(SCRIPT, "--root", str(tree), "--check")
        assert result.returncode == 1
        assert "is stale" in result.stderr
        assert "-| `test_lock.py` | 9 |" in result.stderr
        assert "+| `test_lock.py` | 3 |" in result.stderr
        assert "gen_inventory.py tests/inference/README.md" in result.stderr

    def test_check_fails_when_a_module_is_added_without_regenerating(self, tree):
        assert run(SCRIPT, "--root", str(tree)).returncode == 0
        (tree / "pkg" / "gamma.py").write_text('"""Gamma."""\n', encoding="utf-8")
        assert run(SCRIPT, "--root", str(tree), "--check").returncode == 1

    def test_check_does_not_write_the_readme(self, tree):
        assert run(SCRIPT, "--root", str(tree)).returncode == 0
        readme = tree / "tests" / "inference" / "README.md"
        before = readme.read_text()
        (tree / "tests" / "inference" / "test_deps.py").unlink()
        assert run(SCRIPT, "--root", str(tree), "--check").returncode == 1
        assert readme.read_text() == before


class TestBuild:
    @pytest.fixture()
    def context(self, tmp_path):
        (tmp_path / "Dockerfile.svc").write_text(
            "# Dockerfile.svc\n#\n# The service image. Pinned.\nFROM x\n",
            encoding="utf-8",
        )
        (tmp_path / "entrypoint.sh").write_text(
            "#!/bin/bash\nset -e\n\n# Start the service.\nexec svc\n", encoding="utf-8"
        )
        (tmp_path / "README.md").write_text("# svc\n", encoding="utf-8")
        (tmp_path / "config.json").write_text("{}", encoding="utf-8")
        return tmp_path

    def test_rows_list_dockerfiles_and_scripts_with_their_sentences(self, mod, context):
        assert mod.rows_build(context, context) == [
            ("Dockerfile.svc", "The service image."),
            ("entrypoint.sh", "Start the service."),
        ]

    def test_a_dockerfile_without_a_header_is_named(self, mod, context):
        (context / "Dockerfile.bare").write_text("FROM x\n", encoding="utf-8")
        with pytest.raises(ValueError, match="Dockerfile.bare has no header comment"):
            mod.rows_build(context, context)

    def test_the_table_renders_file_and_purpose(self, mod, context):
        table = mod.render_table("build", mod.rows_build(context, context))
        assert table.splitlines()[0] == "| File | Purpose |"
        assert "| `Dockerfile.svc` | The service image. |" in table


class TestGate:
    @pytest.fixture()
    def hubs(self, tree):
        """The scratch tree with every hub root the gate requires."""
        tests = tree / "tests" / "README.md"
        tests.write_text(
            "# tests\n\nThe suite.\n\n<!-- inventory:dirs:start -->\n"
            "<!-- inventory:dirs:end -->\n",
            encoding="utf-8",
        )
        # The other hub roots, each with one documented child.
        for hub, kind, leaf, text in (
            ("scripts", "scripts", "leaf.sh", "#!/bin/bash\n# Leaf.\n"),
            ("docker", "build", "Dockerfile.leaf", "# Leaf.\nFROM x\n"),
        ):
            child = tree / hub / "child"
            child.mkdir(parents=True)
            (child / leaf).write_text(text, encoding="utf-8")
            (child / "README.md").write_text(
                f"# child\n\nThe child.\n\n<!-- inventory:{kind}:start -->\n"
                f"<!-- inventory:{kind}:end -->\n",
                encoding="utf-8",
            )
            (tree / hub / "README.md").write_text(
                f"# {hub}\n\nThe hub.\n\n<!-- inventory:dirs:start -->\n"
                "<!-- inventory:dirs:end -->\n",
                encoding="utf-8",
            )
        # The documentation tree: a hub with a page and a subdirectory of pages.
        topic = tree / "docs" / "topic"
        (topic / "sub").mkdir(parents=True)
        # The docs root already lists its two pages; it now has a subdirectory too.
        (tree / "docs" / "README.md").write_text(
            "# docs\n\nThe docs.\n\n<!-- inventory:dirs:start -->\n"
            "<!-- inventory:dirs:end -->\n\n<!-- inventory:pages:start -->\n"
            "<!-- inventory:pages:end -->\n",
            encoding="utf-8",
        )
        (topic / "README.md").write_text(
            "# topic\n\nThe topic.\n\n<!-- inventory:dirs:start -->\n"
            "<!-- inventory:dirs:end -->\n\n<!-- inventory:pages:start -->\n"
            "<!-- inventory:pages:end -->\n",
            encoding="utf-8",
        )
        (topic / "page.md").write_text("# Page\n\nA page.\n", encoding="utf-8")
        (topic / "sub" / "README.md").write_text(
            "# sub\n\nThe records.\n\n<!-- inventory:pages:start -->\n"
            "<!-- inventory:pages:end -->\n",
            encoding="utf-8",
        )
        (topic / "sub" / "record.md").write_text(
            "# Record\n\nA record.\n", encoding="utf-8"
        )
        assert run(SCRIPT, "--root", str(tree)).returncode == 0
        return tree

    def test_the_gate_passes_on_a_documented_scratch_tree(self, hubs):
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 0, result.stderr

    def test_the_gate_fails_on_a_stale_table(self, hubs):
        (hubs / "tests" / "inference" / "test_deps.py").unlink()
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 1
        assert "is stale" in result.stderr

    def test_a_new_test_directory_without_a_readme_fails_the_hub_table(self, hubs):
        (hubs / "tests" / "fresh").mkdir()
        (hubs / "tests" / "fresh" / "__init__.py").write_text("", encoding="utf-8")
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 1
        assert "tests/fresh/ has no README.md" in result.stderr

    def test_a_test_directory_readme_without_a_table_fails_the_rule(self, hubs):
        (hubs / "tests" / "inference" / "README.md").write_text(
            "# inference\n\nProse only.\n", encoding="utf-8"
        )
        assert run(SCRIPT, "--root", str(hubs)).returncode == 0
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 1
        assert "tests/inference/README.md has no inventory table" in result.stderr

    def test_a_directory_with_only_a_readme_needs_no_table(self, hubs):
        (hubs / "scripts" / "notebooks").mkdir()
        (hubs / "scripts" / "notebooks" / ".gitkeep").write_text("", encoding="utf-8")
        (hubs / "scripts" / "notebooks" / "README.md").write_text(
            "# notebooks\n\nNothing yet.\n", encoding="utf-8"
        )
        assert run(SCRIPT, "--root", str(hubs)).returncode == 0
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 0, result.stderr

    def test_a_deleted_directory_left_holding_caches_needs_no_readme(self, hubs):
        """A checkout keeps a deleted test directory's `__pycache__`, untracked."""
        gone = hubs / "tests" / "gone" / "sub" / "__pycache__"
        gone.mkdir(parents=True)
        (gone / "test_x.cpython-312.pyc").write_bytes(b"")
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 0, result.stderr

    def test_a_scripts_directory_without_a_table_fails_the_rule(self, hubs):
        (hubs / "scripts" / "child" / "README.md").write_text(
            "# child\n\nProse only.\n", encoding="utf-8"
        )
        assert run(SCRIPT, "--root", str(hubs)).returncode == 0
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 1
        assert "scripts/child/README.md has no inventory table" in result.stderr

    def test_a_docker_directory_without_a_readme_is_named(self, hubs):
        fresh = hubs / "docker" / "fresh"
        fresh.mkdir()
        (fresh / "Dockerfile.fresh").write_text("# Fresh.\nFROM x\n", encoding="utf-8")
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 1
        assert "docker/fresh/ has no README.md" in result.stderr

    def test_a_docs_directory_without_a_readme_is_named(self, hubs):
        fresh = hubs / "docs" / "topic" / "fresh"
        fresh.mkdir()
        (fresh / "note.md").write_text("# Note\n\nA note.\n", encoding="utf-8")
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 1
        assert "docs/topic/fresh/ has no README.md" in result.stderr

    def test_a_docs_readme_missing_the_table_its_shape_needs_is_named(self, hubs):
        # The topic has a subdirectory, so a README listing only its pages routes
        # nobody to it.
        (hubs / "docs" / "topic" / "README.md").write_text(
            "# topic\n\nThe topic.\n\n<!-- inventory:pages:start -->\n"
            "<!-- inventory:pages:end -->\n",
            encoding="utf-8",
        )
        assert run(SCRIPT, "--root", str(hubs)).returncode == 0
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 1
        assert "docs/topic/README.md carries no inventory:dirs table" in result.stderr
        assert "inventory:pages" not in result.stderr

    def test_a_docs_directory_with_only_a_readme_needs_no_table(self, hubs):
        empty = hubs / "docs" / "topic" / "empty"
        empty.mkdir()
        (empty / ".gitkeep").write_text("", encoding="utf-8")
        (empty / "README.md").write_text("# empty\n\nNothing yet.\n", encoding="utf-8")
        assert run(SCRIPT, "--root", str(hubs)).returncode == 0
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 0, result.stderr

    def test_a_hub_without_a_dirs_table_fails(self, hubs):
        (hubs / "tests" / "README.md").write_text(
            "# tests\n\nProse.\n", encoding="utf-8"
        )
        result = run(GATE, "--root", str(hubs))
        assert result.returncode == 1
        assert "tests/README.md carries no inventory:dirs table" in result.stderr

    def test_the_gate_passes_on_the_repository(self):
        result = run(GATE)
        assert result.returncode == 0, result.stderr
