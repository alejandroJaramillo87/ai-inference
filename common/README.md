# common

The shared Python substrate under the repository's scripts: one module, `output.py`, whose
`Printer` renders the status vocabulary of `.styles/PYTHON_OUTPUT_STYLE.md`. It imports
nothing first-party and sits at the bottom of the import graph.

## Layout

<!-- inventory:modules:start -->

| Module | Purpose |
|--------|---------|
| `output.py` | Styled CLI output per .styles/PYTHON_OUTPUT_STYLE.md, shared by the repository's Python scripts. |

<!-- inventory:modules:end -->

## Relationship to the rest of the tree

Consumed by the Python scripts under `scripts/`: every gate and generator under
`scripts/docs/`, `scripts/agents/gen_opencode_agents.py` and
`scripts/utils/check_py_deps_install.py` import `Printer` after putting the repository root
on `sys.path`. `tests/common/` holds its unit tests.

`common.output.Printer` is the canonical implementation of the status vocabulary in
`.styles/PYTHON_OUTPUT_STYLE.md`. Import it; do not copy it. Human lines go to standard
error, standard output is reserved for `--json` payloads, and quiet mode suppresses the
human lines.

Until the inference-only trim the package also held file hashing, git provenance, the
report envelope, the serving-stack client and the observability package, all consumed by
the former training and interp tiers and the Rust harness. Commit `b6402ab` holds them.

## Entry points

No CLI of its own. It is exercised by every script that imports it, and directly by:

```bash
pytest tests/common
```

## Related documentation

- [../.styles/PYTHON_OUTPUT_STYLE.md](../.styles/PYTHON_OUTPUT_STYLE.md) — the output contract `Printer` implements
