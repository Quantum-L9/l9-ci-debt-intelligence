# LEARNED-RULE-E2E — one learned defensive rule, end to end

Campaign `ci-fr01`. Lane repository `Quantum-L9/l9-ci-debt-intelligence`
(base `0a0a740`). Read-only: `l9-ci-debt-lsp` `9987d41`, `l9-ci` SDK 2.1.0
(`e6db9e72` here, `3595cfa7` in the LSP pin), Semgrep 1.186.0.

Operator directive: no new features, no architectural expansion, no
Foundation change. Fix only existing defects that block this lifecycle.

## Acceptance

- The per-hop lifecycle map records commands, inputs, credentials, owners and
  present/configured status, citing file:line.
- Every hop runnable without C1 data or operator keys is executed with recorded
  evidence (command, revision, output digest).
- Each blocking defect found is fixed at its root cause with a test that fails
  without the fix, or is named as a CTO-BLOCKER with owner and smallest
  unblocker.
- Required checks are green before merge.

## The rule

`L9-PYTHON-BROAD-EXCEPT` (`semgrep_reference` →
`l9.baseline.python.broad-except`, ruleset `l9-baseline`). This is the only
class in `SDK_RULE_REFERENCES`
(`src/l9_debt_intelligence/compilation/regression.py:81`). It is therefore the
only candidate the compiler can make executable and the assembler can pack.
Fingerprint-only candidates are `not_executable` and never packed (D22,
`compilation/emitters.py:46`).

## Lifecycle map

| # | Hop | Command / workflow | Inputs | Credential / environment | Present & configured | Owner |
|---|---|---|---|---|---|---|
| 1 | Resolver feedback ingest | `l9-intelligence ingest-resolver-feedback` (`cli.py:160`); live path `serve-feedback-ingress` (`cli.py:192`) | `l9.intelligence-feedback-event/v1` | ingress bearer `L9_INTELLIGENCE_INGRESS_TOKEN` | present; production corpus on C1 `/srv/l9-intelligence/corpus` | C1 service `l9-intelligence-ingress` |
| 2 | Snapshot | `build-snapshot`, `verify-snapshot` (`cli.py:240`, `:255`) | append-only store | none | present | operator on C1 |
| 3 | Analytics | `build-analytics`, `verify-analytics` (`cli.py:278`, `:292`) | verified snapshot | none | present | operator on C1 |
| 4 | Compile (candidate state) | `compile-candidates`, `verify-compilation` (`cli.py:301`, `:312`) | verified analysis; `l9_ci` SDK (Python ≥ 3.12) and `semgrep` on PATH | none | present | operator on C1 |
| 5 | Assemble, sign, verify | `assemble-defense-pack`, `sign-defense-pack`, `verify-defense-pack` (`cli.py:341`, `:369`, `:397`) | compilation, `.l9/default-compatibility.json`, Ed25519 key | `L9_DEFENSE_PACK_PRIVATE_KEY_B64` | present | operator, via hop 6 |
| 6 | Publish (channel `experimental`) | `.github/workflows/publish-defense-pack.yml` (`workflow_dispatch`) | `compilation_artifact`, `compilation_run_id`, `pack_version`, `taxonomy_version`, `channel` | environment `defense-experimental` holding `L9_DEFENSE_PACK_PRIVATE_KEY_B64`; `contents: write`, `actions: read` | never run, 0 releases. Environment and secret names are UNKNOWN: this session's proxy refuses `GET /environments` and `.../secrets` (HTTP 403) | operator dispatch, after a CTO ANSWER |
| 7 | SDK consumption | `l9_ci.evaluation.evaluate_source`, invoked by the LSP for each `semgrep_reference` row (`l9-ci-debt-lsp` `src/l9_debt_lsp/analysis/pack_references.py`) | packaged SDK ruleset | none | present. The SDK has no pack loader of its own; the LSP resolves the reference and the SDK executes it | developer host |
| 8 | LSP diagnostic | installed wheel: `python -m l9_debt_lsp.cli install-pack / activate-pack / verify-installed-pack`, then stdio `initialize` / `initialized` / `textDocument/didOpen` | signed manifest, archive, trusted-key registry entry | trust registry (`state/trust/trusted-keys.json`) | present | developer / editor |

## Evidence (local; ephemeral key; nothing published)

Revision `0a0a740` plus this branch. The drivers reuse the repository's own
test helpers: `tests/compilation/test_reference_pipeline.py` for the real SDK
finding and ten historical repair events, and in the LSP,
`tests/analysis/test_semgrep_reference.py`, `tests/runtime/test_publish_over_jsonrpc.py`
and `tests/witness/test_editor_prevention_witness.py`. Each hop calls the
`l9-intelligence` console script.

| Hop | Result | Output digest |
|---|---|---|
| 1 | 3 resolver feedback fixtures (`tests/fixtures/producers/resolver-feedback-fw-d8/*.valid.json`) `accepted`; SDK bundle and 10 repairs accepted | — |
| 2 | snapshot `cs_29ffde75…`, 14 records, verify rc=0 | `deterministic_output_hash b2448bf7…` |
| 3 | analysis `ar_b1b5cbaf…`, verify rc=0 | `6f8eaea4…` |
| 4 | compilation `compile_d879b7a9…` `valid`. Six candidates; `semgrep_reference L9-PYTHON-BROAD-EXCEPT` scored 4.25 with compiler state `promotion_eligible` and three held-out fixtures passed | `5a3f7385…` |
| 5 | pack `pack_6b484ee3…` v`0.1.0-exp.1`, `rule_count 1`, signed Ed25519 channel `experimental`, `verify-defense-pack` `valid` | archive `eeec3820…` |
| 8 | wheel installed outside the checkout. The CLI installed, activated and verified the pack. `didOpen` of a bare `except:` published `L9-PYTHON-BROAD-EXCEPT` (`provider_rule_id l9.baseline.python.broad-except`), with `rule_pack_id pack_6b484ee3…`, `rule_pack_version 0.1.0-exp.1`, `corpus_snapshot cs_29ffde75…` and `limitations []` | — |

A compiler state of `promotion_eligible` is not a promotion
(L9-PROMOTION-001). A locally signed pack is not a publication. Nothing was
promoted, activated as blocking, published, or dispatched.

## Defects

### D1 — fixed: the publish workflow could not reach any compilation

`publish-defense-pack.yml` downloaded the compilation with
`actions/download-artifact@v4` keyed by `name` only. In v4 the action reads
only the current run's artifacts unless both `run-id` and `github-token` are
supplied ("By default, the permissions are scoped so they can only download
Artifacts within the current workflow run", actions/download-artifact v4
README). A dispatched publish run uploads nothing, so hop 6 could never find
its input. That is why the workflow cannot have succeeded once.

Fix: a required `compilation_run_id` dispatch input, passed as `run-id` with
`github-token: ${{ github.token }}` (the job already holds `actions: read`).
Test: `tests/publication/test_publish_workflow_inputs.py`; two of its three
cases fail on `0a0a740`.

### Q1 — CTO-QUESTION: nothing uploads a compilation artifact

No workflow in this repository uploads a verified compilation, and none
exists in the artifact listing. The compilation is built from the C1 corpus,
and an operator cannot upload a GitHub Actions artifact from outside a run.
Hop 6 therefore has no input even after D1 is fixed. Every fix (a sanctioned
upload run, or publish reading a release asset) adds a path. That widens the
lane, so it is routed to the CTO.

### Q2 — CTO-QUESTION: resolver feedback cannot attach to a rule

`_resolver_feedback_observations` keys recurrence on `failure.fingerprint`
in the failure namespace (`ingestion/learning.py:236-246`). The resolver
event carries no `canonical_rule_id`. Its evidence forms a fingerprint-only
`ast_grep` candidate that is never packed (D22), and never joins the
`L9-PYTHON-BROAD-EXCEPT` group. The packed rule's evidence is the SDK finding
and the historical repair events. Making resolver evidence count toward a rule
needs a resolver→rule identity, which is a producer schema/contract change.

### B1 — CTO-BLOCKER: production hops need C1 and the operator key

Hops 1–4 on production data run only on C1, and hop 6 needs the
operator-held signing key in environment `defense-experimental`. Owner:
operator.

Smallest unblocker, after Q1 is answered and the compilation is uploaded by a
run `<RUN_ID>` as artifact `<NAME>`:

```bash
gh workflow run publish-defense-pack.yml -R Quantum-L9/l9-ci-debt-intelligence \
  -f compilation_artifact=<NAME> -f compilation_run_id=<RUN_ID> \
  -f pack_version=0.1.0-exp.1 -f taxonomy_version=1.0.0 -f channel=experimental
```

Precondition: environment `defense-experimental` exists and holds
`L9_DEFENSE_PACK_PRIVATE_KEY_B64`. Its public key must be admitted to the LSP
trust registry before hop 8 runs against the released pack.
