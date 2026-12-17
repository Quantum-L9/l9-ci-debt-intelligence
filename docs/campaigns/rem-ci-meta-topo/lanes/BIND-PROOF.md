# BIND-PROOF: gate the ci-sdk binding's auto-merge on a run that executes the frozen-identity test

Campaign `rem-ci-meta-topo`, lane BIND-PROOF (fix-first gate gap). This file is
the lane's specification and its verification evidence.

## Problem

Core's binding engine opened and auto-merged #175 (ci-sdk → 2.4.0, merge
`20d38dd7`) on PR CI alone:

- The `ci-sdk` binding in `.l9/bindings.yaml` declared no `proof` and no
  `policy`, so the library-class default applied (MC-A545: auto-merge).
- A binding PR touches only `pyproject.toml` and `uv.lock`.
  `phase-5-compilation.yml` is path-filtered (lines 3-20), so it did not run on
  #175. #175's head `5a3ede7c` has runs only for phase-1, governance, lint,
  l9-lint-test, l9-lint-test-node, org-ci and codeql.
- `tests/compilation/test_frozen_lsp_pack_lineage.py` therefore never ran
  before the merge.
- The nightly deep suite ran it after the merge (deep-plan run `49999691895`,
  job "Deep suite", head `20d38dd7`) and failed two identity assertions:
  - `test_the_pipeline_reproduces_the_frozen_identity`: pack id
    `pack_969fc9d1…` != `pack_a30e4dcc…`;
  - `test_the_rule_lineage_is_the_frozen_lineage`.

  Result: `2 failed, 470 passed`.

The red-main diagnosis belongs to lane SDK-DIAG. This lane changes no test, no
FROZEN value, no SDK pin and no workflow.

## Change

The `ci-sdk` binding gains:

```yaml
proof: .github/workflows/phase-5-compilation.yml
policy:
  requires_proof: true
```

`auto_merge` stays at its library default (true). The merge is now gated by a
green Phase 5 run on the proposal's live head.

## Evidence: Core honours `requires_proof` for class library

Core `Quantum-L9/l9-ci-core@93a618659e688901505c59ed11cec7d8d97617cd`.

Parsing (`tools/l9_bindings/model.py`):

- `:76` and `:84`: `proof` is a binding key, and `requires_proof` is a policy key.
- `:441-447`: `auto_merge` defaults to true for library, and `requires_proof`
  defaults to false except for contract.
- `:449-459`: no rule forbids `requires_proof` on a library binding. Only
  contract (where it is forced) and workflow-env (where it is refused) are
  constrained.
- `:510`: `proof` is parsed for every class.
- `:758-774`: the library checks constrain only lock, package, refresh and
  file.

The shape is a single string: the path of the consumer workflow. It is not a
`{workflow, job, input}` mapping. Schema `.l9/bindings.schema.json:133-136`
has `"proof": {"type": "string"}`, and `:184-191` has
`policy.requires_proof: boolean`. The schema puts no class-specific
constraint on `proof` or `requires_proof` for library.

Merge gate (`tools/l9_bindings/converge.py`):

- `_merge_ready` (`:1124-1170`) is the only path to `_merge`. It returns
  not-ready when `_policy_refusal`, `_checks_refusal` or `_proof_refusal`
  refuses (`:1143-1167`).
- `_proof_refusal` (`:1217-1226`) checks no class. For every member with
  `policy.requires_proof` it refuses unless `_proof_green(repository, token,
  head, binding.proof)`.
- `_proof_green` (`:1107-1121`) lists `actions/runs?head_sha=<live head>`,
  keeps the runs whose `path` equals the declared proof, and passes only when
  the newest one is `completed` with a green conclusion. If no such run
  exists, the result is not green.

So a library binding with `requires_proof: true` is never auto-merged until the
proof workflow is green on the PR's live head.

Validation of this diff:

- `python -m tools.l9_bindings --workspace <this tree> --consumer
  Quantum-L9/l9-ci-debt-intelligence validate` → `bindings: 1 declared`,
  rc 0.
- JSON Schema (Draft 2020-12) validation against Core's
  `.l9/bindings.schema.json` → 0 errors.

## Evidence: the proof run executes the frozen-identity test on the PR head

`deep-plan.yml` cannot be the proof without changing its admission contract:

- It is `workflow_dispatch` only (`:21-22`), and its `admit` job refuses any
  dispatch whose ref is not the default branch (`:98-99`,
  `REFUSED_NOT_DEFAULT_BRANCH`). It also requires `expected_sha` to equal the
  observed sha (`:101-105`).
- `mode: plan` (`:91-95`) admits with `run=false`. The run then completes
  green while the "Deep suite" job is skipped. As the proof, a plan-mode
  dispatch would therefore pass without executing any test.

`phase-5-compilation.yml` serves unchanged:

- It has `workflow_dispatch:` (`:21`) and no admission step.
- Path filters apply to `push` and `pull_request` only. A `workflow_dispatch`
  run's `GITHUB_SHA` is the last commit on the dispatched branch (GitHub
  Actions docs, "Events that trigger workflows"). A dispatch on the binding
  branch is therefore recorded with `head_sha` = the PR head, which is exactly
  what `_proof_green` reads.
- Job `compile` checks out `github.sha` (`:32-44`). It installs `.[dev]`, which
  resolves the real `l9-ci` SDK from the pinned git tag (`:49-57`), installs
  Semgrep, and runs `pytest … tests/compilation` (`:62-70`). That includes
  `test_frozen_lsp_pack_lineage.py`, which has no skip marker.
- Main run `49657854161` (`f25ef996`, SDK v2.3.0) ran it:
  `tests/compilation/test_frozen_lsp_pack_lineage.py ...` and
  `322 passed`.
- Dispatched run `50003414319` on main `20d38dd7` (SDK v2.4.0) ended in
  `failure`, with `2 failed, 320 passed`. The failures are the same two
  frozen-identity assertions the deep suite reported. Had this binding
  declared Phase 5 as its proof, #175 would not have been auto-merged.

Operating note: the engine never dispatches a proof workflow (`converge.py` only
reads runs). A binding proposal therefore waits, unmerged, until someone
dispatches Phase 5 on its branch:

```
gh api -X POST repos/Quantum-L9/l9-ci-debt-intelligence/actions/workflows/phase-5-compilation.yml/dispatches -f ref=<binding branch>
```

If the branch is later brought current with main, its head moves and Phase 5
must run again on the new head. This fails closed. Whether the engine should
dispatch proofs itself is a separate question for the CI CTO.

## Acceptance

- Core main code is cited showing `requires_proof` is honoured for class library and blocks auto-merge until the proof is green on the live head. See the Core evidence section above.
- The declared proof executes `test_frozen_lsp_pack_lineage.py` on the binding PR head. See the proof-run evidence section above.
- The diff touches only `.l9/bindings.yaml` and this file, and validates against Core's schema.
- Every check on the PR head is green.
