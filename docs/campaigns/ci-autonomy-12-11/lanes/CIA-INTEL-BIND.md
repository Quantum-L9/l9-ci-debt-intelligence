# CIA-INTEL-BIND: spec

Campaign `ci-autonomy-12-11`, lane `CIA-INTEL-BIND` (answer M-ANS-CI-06: in scope, P0 autonomous pinning).

## SPEC

- No literal SDK commit remains in src/ or tests/ (grep for 65bb58a4 finds only pyproject.toml and uv.lock).
- SDK_REVISION at runtime equals the uv.lock l9-ci revision; a test asserts SDK_REVISION == uv.lock rev == pyproject pin commit.
- .l9/bindings.yaml loads with Core's tools/l9_bindings model and validates against .l9/bindings.schema.json.
- Running Core's apply.refresh for this binding at version 2.1.0 on a scratch copy changes only pyproject.toml and uv.lock, and the test above still passes afterwards (show the output).
- ruff check, ruff format --check, mypy (strict) and pytest -q all pass; tests/architecture stays green.
