# R-INT-SDK-65BB58A4: advance l9-ci to SDK main 65bb58a4; NF24 is detected, not a limitation

Brief-SHA256: c4ce833b0623617d794697332a3059b1828a27ea9cb3806043df054cc30385e1

Campaign `rem-ci-meta-topo`. Ordered by CTO REMEDIATE [R-29]: advance the
`l9-ci` git revision to l9-ci-sdk main `65bb58a4` or later, using the
mechanism this repository already uses, and fix any new finding first.

## Mechanism

No automation owns this pin:

- `.github/dependabot.yml` is rendered by Quantum-L9/.github and ignores
  `Quantum-L9/l9-ci-sdk*`.
- No tool advances the pin.

Earlier repins were reviewed PRs that edited the `pyproject.toml` dev-extra
pin and ran `uv lock`; this repository's INT-EMIT #126 and l9-ci-debt-lsp #99
are examples. This change follows the same path:

- The dev-extra pin moves `e6db9e72` → `65bb58a4314fcf21314c5965bb13744c6ea740e0`,
  which is SDK `main` at the time of the change and still `l9-ci` 2.1.0.
- `uv lock` updated the two `l9-ci` lines of `uv.lock` (lockfile revision 5
  kept).
- `SDK_REVISION` in `compilation/regression.py` is the pin a reference records
  beside the SDK that actually ran. It is updated to match, so the
  `sdk provenance` limitation stays absent when the pinned SDK runs.

SDK changes picked up (e6db9e72..65bb58a4):

- #162 Semgrep version reuse;
- #163 manifest exclusions;
- #165 provider-rule-id path;
- #169 AST-ROUTING-003;
- #170 coverage PARTIAL;
- #173 gitleaks fixtures;
- #177 normalized dependency names;
- #178 broad-except bound, tuple, BaseException and else/finally forms;
- #180 runtime dependencies as patch-compatible ranges.

#180 also removes the exact `pyyaml==6.0.3` pin. That pin made this
repository's Dependabot uv group unresolvable (the R-INT seed 2 finding).

## Finding (FIX-FIRST): a false NF24 limitation in every broad-except reference

**Evidence.** After the bump, the real-evaluator test
`test_nf24_form_is_a_recorded_gap_not_a_pass` failed (`AssertionError: True is
not false`). SDK #178 makes `l9.baseline.python.broad-except` report the bound
form `except Exception as error:` (NF24, the obligation deferred under D12).
Under the new pin, `SDK_RULE_REFERENCES["L9-PYTHON-BROAD-EXCEPT"]` would have
kept writing this claim into the `limitations` of every compiled broad-except
reference: "NF24 deferred obligation (D12): the packaged rule does not report
'except Exception as <name>:' … recall is partial". That claim is false
evidence.

**Root cause.** The coverage limitation was a static claim about the SDK. No
held-out fixture backed it, so nothing kept it current when the SDK changed.

**Fix.**

- The NF24 bound form becomes a held-out **positive** of the reference
  (`bound_positive`), and the static limitation is removed.
- The claim is now enforced: an SDK that stops reporting the bound form fails
  the reference's regression, which blocks compilation, instead of silently
  under-reporting.
- Nothing is suppressed, and no coverage is dropped. The held-out set grows
  from 3 to 4.

Test changes are all to assertions that encoded the old SDK gap. Each now
asserts the stronger behaviour:

| Test | Change |
|---|---|
| `tests/compilation/test_semgrep_reference.py` | `test_nf24_form_is_a_recorded_gap_not_a_pass` becomes `test_nf24_bound_form_is_detected`. Real SDK and Semgrep; asserts `observed` and `passed`. |
| `tests/compilation/test_reference_pipeline.py` | Four held-out results all passed, including `bound_positive`; asserts there is no NF24 limitation. Its two stub evaluators match `except Exception` (bare and bound), modelling the #178 rule. |
| `tests/compilation/test_regression.py` | Asserts the held-out set: two positives, a negative and the decoy. |
| `tests/effectiveness/test_outcomes.py`, `tests/publication/test_checksums_document.py` | Their stub evaluator models the #178 rule in the same way. |

The real-evaluator tests still run the real SDK and Semgrep, unmocked.

## Acceptance criteria

- **Reproduced at base.** At base `5f8b6e18` with the base pin, the
  `test_nf24_bound_form_is_detected` assertion fails: the e6db9e72 SDK does not
  report the bound form. The pre-existing test asserted exactly that, and it
  passed at base.
- **Passes at head.** The full suite passes at head with the 65bb58a4 SDK and
  Semgrep 1.186.0: 451 passed, 158 subtests. No test is skipped, and no
  assertion is weakened. Every changed assertion is stricter, or tracks the
  governing SDK rule.
- **Checks.** `ruff check`, `ruff format --check` and `mypy` are clean.
- **Paths.** The pin (`pyproject.toml`, `uv.lock`), `SDK_REVISION` and the
  reference's held-out set and limitations in
  `src/l9_debt_intelligence/compilation/regression.py`, the tests above, and
  this spec.
- **CI.** Every check on the PR head is green; the evidence is on the PR.
- **Downstream consumers.** A compiled `semgrep_reference` (candidate-rule
  catalog and reference JSON) now carries four held-out results instead of
  three, and no NF24 limitation.
  - Both are list-valued fields of existing schemas. No schema changes, and
    the published-schema validation tests pass.
  - No defense pack has been published from this reference: the candidate's
    score keeps it `deferred`.
  - Published artifacts are unaffected.
