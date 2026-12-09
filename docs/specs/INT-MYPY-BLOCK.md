Brief-SHA256: cfba4c063c7e3d6ff20583433ccfbf8ceb753ae647067c4e1fe94f4ce73d71cb

# INT-MYPY-BLOCK — blocking mypy in `make check` at Core's locked version

The authority is the master's CTO ASSIGN of 2026-12-09 01:06Z, issued from the S-MYPY receipt v2
(Cursor-Governance pack `lanes/S-MYPY.md`, `briefs/S-MYPY.md`). The base is `main` at
`31a8da77e98926837f8e96258891038b92110779`. The coding-agent projection is
`l9.projection/coding-agent-execution@1`, ADMITTED_AND_CURRENT, bundle `@acbd296b0714`, source `.github@ec3f5c67`.

## Spec

1. `repo-check` in `Repo.mk` gains a blocking mypy step over the configured files: `python -m mypy`,
   which honours `[tool.mypy]` in `pyproject.toml` (`files = ["src"]`, `strict = true`). A mypy error
   makes `make check` exit non-zero.
2. The `requirements-ci.txt` requirement is pinned to Core's locked version. `uv.lock` and every other
   mypy pin in the repository must match.
3. The generated `Makefile` (make-v2 facade, "DO NOT EDIT") stays byte-identical to the base.

## Core lock (read-only)

Quantum-L9/l9-ci-core `main` @ `39b03bac9ef68d618989fc142424f0d860e30d38`:

- `requirements-repo-runtime.txt:3` `mypy==2.3.0`
- `.github/actions/install-consumer-ci/requirements-consumer-ci.txt:8` `mypy==2.3.0`

The reported value, 2.3.0, is verified.

## Implementation decisions

- **The check installs what it runs.** Core's repository verification runs `setup`, `validate` and
  `check` as separate make processes (`run-repository-verification/run.py` `v2_run_phases`). `repo-setup`
  installs only `-e ".[dev]"`, which carries no mypy. After `make setup` at base,
  `.venv/bin/python -c "import mypy"` raises `ModuleNotFoundError`. A bare `python -m mypy` would therefore
  fail org-ci's `check` phase for want of the tool, not for a type error. `repo-check` now runs
  `python -m pip install --quiet -r requirements-ci.txt` before `python -m mypy`. That follows `Repo.mk`'s
  own header rule: "every recipe resolves the environment it needs rather than relying on state a previous
  phase exported." `repo-setup` is untouched, because it is outside this lane's write paths.
- **`uv.lock` and `pyproject.toml` are unchanged.** Neither declares mypy: `grep -ci mypy uv.lock` gives 0,
  and the `[project.optional-dependencies].dev` extra has no mypy. `requirements-ci.txt` is the only mypy pin.
- **One comment line outside the recipe.** The `Repo.mk` header's CI-parity line for `check` now reads
  "ruff check, ruff format --check, then mypy (blocking)". It describes this recipe, and leaving it stale
  would misstate the phase.
- **No new test.** The repository does not test its Make leaves (no test reads `Repo.mk`'s recipes), so the
  brief's condition for a `tests/**` witness is not met. The witnesses below are command receipts.
- **No configuration relaxed and no `# type: ignore` added.** `[tool.mypy]` is unchanged.

## Witnesses (Python 3.13.18, local)

| Case | Command | Exit | Evidence |
|---|---|---|---|
| Base count | `.venv/bin/python -m mypy` at `31a8da77` (mypy 2.3.0 compiled) | 0 | `Success: no issues found in 84 source files` |
| Setup alone lacks mypy | `make setup`, then `.venv/bin/python -c "import mypy"` | 1 | `ModuleNotFoundError: No module named 'mypy'` |
| Known-good | `make check` on the lane tree, starting from a venv without mypy | 0 | ruff `All checks passed!`, `190 files already formatted`, mypy 2.3.0 `Success: no issues found in 84 source files` |
| Known-bad | `make check` on a scratch copy outside the repository, with `def _int_mypy_block_known_bad() -> int: return "not an int"` appended to `src/l9_debt_intelligence/cli.py` (never committed) | 2 | `src/l9_debt_intelligence/cli.py:829: error: Incompatible return value type (got "str", expected "int")  [return-value]`, `Found 1 error in 1 file (checked 84 source files)` |
| Makefile identity | `git hash-object Makefile` vs `git rev-parse origin/main:Makefile` | — | both `a34f34ff37c272b065987d8701b9a84fd3d07e0c` |
| `make validate` | | 0 | |
| `make test-fast` | | 0 | `173 passed, 41 subtests passed` |

Full suite NOT RUN (gate). CI is the authority for it.
