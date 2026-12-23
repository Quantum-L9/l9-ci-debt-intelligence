Brief-SHA256: 4a120086093883c74f5126b4492775ce6d3b1c4013893b12d158ece702b3b643

# INT-PUBLICATION-GATES: a defense pack is published only on gates that were checked

- **Lane:** L1-PUBLICATION-GATES, campaign OVERNIGHT-2026-12-23-LEARNING.
- **Base:** `main` at `8731d83a38d3aac7565c81195174b0700ea50239`.
- **Projection:** `l9.projection/coding-agent-execution@1`, ADMITTED_AND_CURRENT, bundle `@acbd296b0714`.
  Source classes applied: invariants `L9-UNKNOWN-001`, `L9-ASSURANCE-001`, `L9-CORRECTNESS-001`,
  `L9-VALIDATION-001`; contract `l9.contract/validation-and-correctness@1`.

## Problem

`publisher.py` wrote nine of the ten release gates as the literal `True`. The tenth,
`rollback_available`, was true on the experimental channel with no previous pack. `verify_publication`
and the language server (`l9-ci-debt-lsp@f8677438` `src/l9_debt_lsp/packs/manifest.py:27`) trust those
values, so a manifest claimed evidence nobody had gathered.

## Design

`publication/gates.py` holds one evaluator per gate. Each returns a `GateEvaluation`: `met`, `not_met`
or `unknown`, the reasons, the values it read, and what it does not prove. A contradiction outweighs a
gap: a gate with both is `not_met`.

`assemble_pack` adds `compilation_path` to its build result. That is how the publisher finds its
evidence, so `cli.py` and the workflow are unchanged. A build result without it leaves the gates that
need the compilation `unknown`.

`sign_publication` decides eight gates and validates the pack's documents, and only then reads the
private key. It verifies the signature, builds the manifest and validates that too. It writes the gate
report in every case, and the manifest only when all ten gates are `met`.

## Acceptance criteria

| # | Criterion | Where |
|---|---|---|
| 1 | Every gate is the result of an evaluation, never a literal | `gates.py` `evaluate_*`; `publisher.py` `_recorded` |
| 2 | Refuse and name every unmet gate, write no manifest, use the key last | `publisher.py` `sign_publication` |
| 3 | Missing, unreadable or malformed evidence is `unknown` | `gates.py` `_evaluate`, `_read` |
| 4 | `schema_valid`: three pack documents and the final manifest | `evaluate_schema_valid` |
| 5 | `deterministic_build`: a second build gives the same digest | `evaluate_deterministic_build` |
| 6 | Snapshot and compiler version equal the re-verified compilation's, never empty | `evaluate_corpus_snapshot_pinned`, `evaluate_compiler_version_pinned` |
| 7 | Packed score equals the compiled one and reaches the contract threshold | `evaluate_leverage_threshold_met` |
| 8 | False-positive ratio known and below the contract's rollback threshold | `evaluate_false_positive_budget_met` |
| 9 | A positive fixture that expects a match and a negative one that expects none per rule, each result naming that rule, all `passed` | `evaluate_regression_tests_passed` |
| 10 | Held-out fixtures executed, and none failed, by an SDK inside the declared range, in a record that names the rule; untested parts listed | `evaluate_compatibility_tested` |
| 11 | Signature verified against the archive read back from disk | `evaluate_signature_verified` |
| 12 | A previous manifest with version, digest and signature, on every channel | `evaluate_rollback_available` |
| 13 | Gate report on refusal and on success, with its own schema | `gate_report`; `publication-gate-report.schema.json` |
| 14 | `l9.defense-publication/v1` keeps its shape | `publisher.py` `_manifest` |
| 15 | Each gate tested in both directions through `sign_publication` | `tests/publication/test_publication_gates.py` |

## Decisions made in this lane

- **The second build is a second assembly.** It starts from the verified compilation, not from the
  files in the pack directory. Archiving the same directory twice would only prove that `tar` is
  repeatable. It would accept a pack that was edited and archived again. The pack directory's documents
  must also equal the second assembly's, because the other gates read them.
- **A false-positive component of 0.0 is `unknown`.** The compiler writes 0.0 both for an unknown ratio
  and for 100 percent. The reason in the report says so. The ratio is rounded to the compiler's six
  places, because `1 - 4.5 / 5` is a little under `0.10` and would pass a ratio exactly at the budget.
- **Only covered evidence counts.** `verify_compilation` checks the files its manifest lists. A file the
  manifest leaves out is present but unverified, so it is refused.
- **No previous manifest is `not_met`; an unusable one is `unknown`.** A previous manifest that names
  this same archive is `not_met`.
- **`previous_pack_signature`.** The contract's `rollback.required` names it beside the version and the
  digest, so the gate checks all three (CTO ruling LRN-D7a, after the audit of `3b9cb954`). It checks that
  the previous manifest carries a signature. It does not verify it, and the report says so.
- **Evidence must name its subject.** An execution record or a regression result that names another
  candidate or rule is not evidence about the packed rule, so the gate is `unknown`.
- **A failed held-out result refuses the pack.** The execution record and `regression-results.json` are
  separate documents, so `compatibility_tested` is `not_met` on a failure recorded only in the first.
- **`verify_publication` refuses a manifest that omits a gate.** Before, it checked only the gates that
  were present, so an empty set passed.
- **The report never quotes an error or an unrecognised value.** Error texts carry paths. A value that
  is not a plain identifier, version or digest is written as `<withheld>`.
- **`referencing` is imported directly.** It is what `jsonschema` uses to resolve `$ref`, and is a
  required dependency of it, so no dependency is added.

## Present but unusable evidence, gate by gate

After the audit of `3b9cb954`, every gate was checked for evidence that is there but names another
subject, is empty, or shows something else (LRN-D8). Each case below refuses publication.

| Gate | Result |
|---|---|
| `schema_valid` | No gap found. An empty or malformed document or schema was already refused. JSON nested too deeply to parse now gives a report instead of a traceback. |
| `deterministic_build` | Changed. A digest, id, version or archive name missing from the build result was `not_met`; it is `unknown`. Both refuse. |
| `corpus_snapshot_pinned` | No gap found. An empty value on either side is `unknown`, a different one is `not_met`. |
| `compiler_version_pinned` | No gap found. Same as above. |
| `leverage_threshold_met` | Fixed. A catalog row of another snapshot, analysis run or rule counted, and so did a score its own components do not give. Both are `unknown`. |
| `false_positive_budget_met` | Fixed. A catalog row of another snapshot, analysis run or rule counted. It is `unknown`. |
| `compatibility_tested` | Fixed. A record of another candidate, rule, snapshot or run counted, and so did a dropped held-out result, or a pass its observation does not show. All are `unknown`. A failed one is `not_met`. |
| `regression_tests_passed` | Fixed. A result of another rule, a fixture that expects the opposite of its class, and a dropped or repeated result counted. All are `unknown`. |
| `signature_verified` | No gap found. It reads nothing recorded: it verifies the archive's bytes. |
| `rollback_available` | Fixed. A previous manifest without a signature counted, and so did a document that is not a publication manifest. Both are `unknown`. |

## Behaviour that changes

An experimental publication started by hand without `previous_release_tag` is now refused. The scheduled
run supplies the previous manifest and is not affected.

## Not covered

- The report is written as `dist/publication-manifest.gate-report.json`. The workflow's evidence upload
  lists files by name and does not include it. The workflow is outside this lane.
- `schemas/intelligence/regression-result.schema.json` does not describe the rows the compiler writes:
  it has no `not_run` status and no `reason`, `canonical_rule_id`, `ruleset` or `provider_version`. The
  gate therefore checks those rows itself.
- `MANIFEST.sha256` is not updated. No generator for it exists in this repository, and its entries for
  the changed files were already stale at the base.
