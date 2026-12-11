# CIA-INTEL-BIND: spec

Campaign `ci-autonomy-12-11`, lane `CIA-INTEL-BIND` (answer M-ANS-CI-06: in scope, P0 autonomous pinning).

## SPEC

- No literal SDK commit remains in src/ or tests/ (grep for 65bb58a4 finds only pyproject.toml and uv.lock).
- SDK_REVISION at runtime equals the uv.lock l9-ci revision; a test asserts SDK_REVISION == uv.lock rev == pyproject pin commit.
- .l9/bindings.yaml loads with Core's tools/l9_bindings model and validates against .l9/bindings.schema.json.
- Running Core's apply.refresh for this binding at version 2.1.0 on a scratch copy changes only pyproject.toml and uv.lock, and the test above still passes afterwards (show the output).
- ruff check, ruff format --check, mypy (strict) and pytest -q all pass; tests/architecture stays green.

## Evidence: acceptance criterion 4

Campaign `ci-autonomy-12-11`, lane `CIA-INTEL-BIND`. Criterion 4 of
the SPEC above: running Core's `apply.refresh` for the
`ci-sdk` binding at version 2.1.0 on a scratch copy changes only
`pyproject.toml` and `uv.lock`, and the pin test still passes afterwards.

How it was run: a fresh `git clone` of this branch at `5cd1cb0` into a scratch
directory, then a driver that imports Core's own engine from an l9-ci-core
checkout at `2fe0b23` and calls, in order, `model.load(scratch)`,
`bindings.by_id("ci-sdk")`, `locks.pinned(...)` (before),
`apply.refresh(scratch, binding, "2.1.0")` and `locks.pinned(...)` (after). It
prints the pin before, the command `apply.refresh` returned, and the pin after.
Nothing below was edited; it is the captured terminal output.

### Refresh output

```text
$ git -C <scratch> rev-parse HEAD
5cd1cb0eaf7816c94642f4f3cfc9667140d301b2

$ python run_refresh.py <l9-ci-core @ 2fe0b23> <scratch> ci-sdk 2.1.0
before pin: 65bb58a4314fcf21314c5965bb13744c6ea740e0
ran: uv add --optional dev --raw --no-sync "l9-ci @ git+https://github.com/Quantum-L9/l9-ci-sdk@v2.1.0 ; python_version >= '3.12'"
after pin: 2b5e8bd81ca849080450f207ce465b5f2cfb3e7b

$ git status --short
 M pyproject.toml
 M uv.lock

$ git diff --stat
 pyproject.toml | 2 +-
 uv.lock        | 4 ++--
 2 files changed, 3 insertions(+), 3 deletions(-)
```

```diff
diff --git a/pyproject.toml b/pyproject.toml
index b84a798..15ec935 100644
--- a/pyproject.toml
+++ b/pyproject.toml
@@ -25,7 +25,7 @@ dev = [
   # binding engine (.l9/bindings.yaml ci-sdk); uv.lock's commit is the pin the
   # code reads (compilation/regression.py locked_sdk_pin). Semgrep 1.186.0 cannot share this environment (it needs
   # jsonschema 4.25.x, the SDK pins 4.26.0); it is installed in isolation.
-  "l9-ci @ git+https://github.com/Quantum-L9/l9-ci-sdk@65bb58a4314fcf21314c5965bb13744c6ea740e0 ; python_version >= '3.12'",
+  "l9-ci @ git+https://github.com/Quantum-L9/l9-ci-sdk@v2.1.0 ; python_full_version >= '3.12'",
 ]

 [tool.pytest.ini_options]
diff --git a/uv.lock b/uv.lock
index 8356610..6ee12c4 100644
--- a/uv.lock
+++ b/uv.lock
@@ -266,7 +266,7 @@ wheels = [
 [[package]]
 name = "l9-ci"
 version = "2.1.0"
-source = { git = "https://github.com/Quantum-L9/l9-ci-sdk?rev=65bb58a4314fcf21314c5965bb13744c6ea740e0#65bb58a4314fcf21314c5965bb13744c6ea740e0" }
+source = { git = "https://github.com/Quantum-L9/l9-ci-sdk?rev=v2.1.0#2b5e8bd81ca849080450f207ce465b5f2cfb3e7b" }
 dependencies = [
     { name = "jsonschema" },
     { name = "pyyaml" },
@@ -297,7 +297,7 @@ requires-dist = [
     { name = "cryptography", specifier = ">=43,<51" },
     { name = "duckdb", specifier = ">=1.1,<2" },
     { name = "jsonschema", specifier = ">=4.23,<5" },
-    { name = "l9-ci", marker = "python_full_version >= '3.12' and extra == 'dev'", git = "https://github.com/Quantum-L9/l9-ci-sdk?rev=65bb58a4314fcf21314c5965bb13744c6ea740e0" },
+    { name = "l9-ci", marker = "python_full_version >= '3.12' and extra == 'dev'", git = "https://github.com/Quantum-L9/l9-ci-sdk?rev=v2.1.0" },
     { name = "pyarrow", specifier = ">=25.0.1,<26" },
     { name = "pytest", marker = "extra == 'dev'", specifier = ">=9.0.3,<10" },
     { name = "pyyaml", specifier = ">=6.0,<7" },
```

The pin moves from the commit `65bb58a4` to the release tag `v2.1.0`, which
`uv.lock` resolves to `2b5e8bd8` (`git ls-remote` of l9-ci-sdk:
`refs/tags/v2.1.0^{}` = `2b5e8bd81ca849080450f207ce465b5f2cfb3e7b`). uv
normalises the marker to `python_full_version`, the same condition.

### Tests on the refreshed copy

```text
$ uv sync --extra dev

$ cat .venv/lib/python3.*/site-packages/l9_ci-2.1.0.dist-info/direct_url.json
{"url":"https://github.com/Quantum-L9/l9-ci-sdk","vcs_info":{"vcs":"git","commit_id":"2b5e8bd81ca849080450f207ce465b5f2cfb3e7b","requested_revision":"v2.1.0"}}

$ pytest -q -p no:cacheprovider tests/compilation/test_sdk_pin.py -v
tests/compilation/test_sdk_pin.py::CheckoutBindingTests::test_checkout_has_no_binding_errors PASSED [  6%]
tests/compilation/test_sdk_pin.py::CheckoutBindingTests::test_code_revision_is_the_commit_the_installed_sdk_resolved PASSED [ 12%]
tests/compilation/test_sdk_pin.py::CheckoutBindingTests::test_no_literal_sdk_commit_in_source PASSED [ 18%]
tests/compilation/test_sdk_pin.py::CheckoutBindingTests::test_project_metadata_in_the_lock_names_the_same_ref PASSED [ 25%]
tests/compilation/test_sdk_pin.py::BindingCheckTests::test_commit_pin_that_agrees_reads_the_locked_commit PASSED [ 31%]
tests/compilation/test_sdk_pin.py::BindingCheckTests::test_lock_commit_that_differs_from_the_pyproject_commit_fails PASSED [ 37%]
tests/compilation/test_sdk_pin.py::BindingCheckTests::test_malformed_lock_source_has_no_pin_and_fails PASSED [ 43%]
tests/compilation/test_sdk_pin.py::BindingCheckTests::test_stale_lock_for_another_ref_fails PASSED [ 50%]
tests/compilation/test_sdk_pin.py::BindingCheckTests::test_tag_pin_resolved_to_the_locked_commit_agrees PASSED [ 56%]
tests/compilation/test_sdk_pin.py::BindingCheckTests::test_tag_pin_whose_commit_differs_from_the_lock_fails PASSED [ 62%]
tests/compilation/test_sdk_pin.py::BindingCheckTests::test_tag_pin_without_an_independent_resolution_fails PASSED [ 68%]
tests/compilation/test_sdk_pin.py::UnknownPinTests::test_a_lock_beside_another_project_is_not_taken PASSED [ 75%]
tests/compilation/test_sdk_pin.py::UnknownPinTests::test_no_lock_is_unknown PASSED [ 81%]
tests/compilation/test_sdk_pin.py::UnknownPinTests::test_reference_with_unknown_pin_records_none_and_the_limitation PASSED [ 87%]
tests/compilation/test_sdk_pin.py::UnknownPinTests::test_unknown_pin_limitation_names_the_executed_revision PASSED [ 93%]
tests/compilation/test_sdk_pin.py::UnknownPinTests::test_unknown_pin_with_no_executed_revision_is_still_unknown PASSED [100%]
==================== 16 passed, 4 subtests passed in 0.41s =====================

$ pytest -q -p no:cacheprovider tests/compilation tests/architecture
1 failed, 74 passed, 31 subtests passed in 56.53s

$ git status --short
 M pyproject.toml
 M uv.lock
```

After the refresh the pin test passes on the tag pin: `CheckoutBindingTests`
compares the `uv.lock` commit (`2b5e8bd8`) with the installed SDK's own record
of what `v2.1.0` resolved to (`commit_id` `2b5e8bd8`, `requested_revision`
`v2.1.0`), and the code's `SDK_REVISION` equals both.

### The one failure in the wider run, stated rather than hidden

The first run of `tests/compilation tests/architecture` on that copy reported
`1 failed, 74 passed`. Its output was piped through `tail -1`, so the failing
test's name was not captured. It did not recur:

| Run | Tree | Result |
|---|---|---|
| same copy, 4 more runs | `5cd1cb0` + refresh | 75 passed (each) |
| fresh clone, refresh, `uv sync`, suite | `5cd1cb0` + refresh | 75 passed |
| fresh clone, refresh, `uv sync`, `test_sdk_pin.py -v`, then suite (the failing run's exact order) | `5cd1cb0` + refresh | 16 passed; 75 passed |

Cause: UNKNOWN. A candidate, not a finding: the real-evaluator tests run
Semgrep through `l9_ci.evaluation.evaluate_source`, which runs the provider
with a 30 s timeout and a 10 s version probe (`l9_ci/evaluation/source.py`), and
reports an incomplete evaluation when one is exceeded. A slow first Semgrep
start could fail one test once. The pin tests (criterion 4) passed in every
run, including the failing one. The pre-refresh suite (`pytest -q`) on this
branch passes, and PR CI is the record for the whole suite.
