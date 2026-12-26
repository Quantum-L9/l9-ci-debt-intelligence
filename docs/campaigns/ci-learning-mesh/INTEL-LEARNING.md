# INTEL-LEARNING — CI learning mesh, Intelligence lane (U1, U4, U5)

Authority: the founder's mandate "Quantum-L9 | CI Learning and Prevention
Leverage Mesh, CTO execution mandate 2026-12-21", committed verbatim in
`Quantum-L9/Cursor-Governance`
`docs/campaigns/ci-learning-mesh/CI-LEARNING-PREVENTION-MESH-MANDATE.md`,
sha256 `d3e0b7b5b28a24053f6ca70b607c1a878acd5a22e545463837038f73988b006f`
(verified on that repository's `main`, 2026-12-21). The mandate wins over this
file. Lane map: the `README.md` beside it.

This lane adopts the existing CI-FR01 lanes in this repository
([CORPUS-ENRICHMENT](../ci-fr01/lanes/CORPUS-ENRICHMENT.md),
[INT-INTEL-RESOLVER](../ci-fr01/lanes/INT-INTEL-RESOLVER.md),
[LEARNED-RULE-E2E](../ci-fr01/lanes/LEARNED-RULE-E2E.md)). It is not a second
campaign.

Coding-agent projection: `l9.projection/coding-agent-execution@1`,
ADMITTED_AND_CURRENT, bundle `@acbd296b0714`, authority `.github@8f25fd24`.
Binding here: L9-UNKNOWN-001, L9-PROMOTION-001, L9-EVIDENCE-001,
L9-ASSURANCE-001, L9-VALIDATION-001.

Neighbouring owners:
- REPAIR-LOOP owns U2/U3 and, in this repository, only the ADR-INTEL-034
  incident-candidate and review modules (including draft #181).
- LSP-PREVENTION-ACTIVATION owns `l9-ci-debt-lsp` and consumes the pack.
- CI-RECEIPT-INTEGRITY owns `l9-ci-core`.

## U0 census (2026-12-21)

Levels are reported separately: implemented (code on `main`), integrated
(wired to a real producer or consumer), released, deployed, operational
(witnessed on real evidence).

### Revisions

| Subject | Identity | Source |
|---|---|---|
| Intelligence `main` | `928c13f9075b9f604c28c056f3abcda86e39a406` | REST |
| Intelligence release | `v0.2.0` (2026-12-11): wheel `56c38c6d…`, sdist `32703571…` | REST releases |
| Intelligence deployed on C1 | UNKNOWN. Last recorded: `0a0a740f` (CORPUS-ENRICHMENT §3, 2026-12-09). No agent C1 access (INTEL-FW-D12). | — |
| l9-ci SDK | `v2.4.0` tag; `main` `85b47988`; this repository's lock pins 2.4.0 | git |
| Resolver `main` | `f31a90ee` | git |
| Core `main` | `ffbe8de4` | git |

### Producers and the corpus (U1)

| Producer | Implemented | Integrated | Operational |
|---|---|---|---|
| Resolver feedback → hosted ingress | yes | yes: Core `core-nightly-feedback.yml` (`workflow_run` of the two nightlies) | Ingress accepted 7 events (mandate §2, HTTP 201). Durable C1 readback: UNKNOWN (operator only). |
| SDK finding bundle → `ingest-sdk-finding-bundle` | yes | **no automated path.** No workflow or code downloads Core `l9-semgrep-*` artifacts; the phase-2 cron ingests a fixture only. CORPUS-ENRICHMENT ingestion is an operator runbook, not yet run (B1 there). | no |
| Historical miner | yes (D1, D2 fixed) | operator runbook only | no |
| LSP telemetry → ingress | yes | LSP lane | UNKNOWN |
| Core gate, PR Repair learning packet | registry: planned, non-emitting | — | — |

Core Actions data (nightly cohort, artifacts, feedback job logs) is UNKNOWN to
this lane: REST on `l9-ci-core/actions/*` returns HTTP 403 for this session.

Defect found: a nightly rescan of an unchanged revision was a new corpus
record, because the stored payload carried the SDK's `generated_at`. Decision
S1 kept it out only by an operator choosing one bundle per revision. Fixed on
branch `agent/claude-intel/intel-learning-u0` (separate PR; see U1 below).

Defect found (X02 negative witness): a bundle with a provider failure was
quarantined whole. The failure's `message`, `diagnostics` and `report_path`
carry runner paths, so `assess_redaction` refused the envelope as
`sensitive_content` and every finding the scan did report was lost. Separately,
a scan with `partial`, `skipped`, `unsupported` or `failed` coverage was stored
exactly like a complete one, so an absent finding read as an absent defect.
Fixed in work package 7.

### Learning and scoring (U4)

| Seam | State |
|---|---|
| Scorer weights 30/20/15/15/20, thresholds 3.0/4.0 | `compilation/scoring.py:14-23, :66-71`; contract `.l9/compiler-contract.yaml`. Unchanged. |
| Repair success input | `validation_outcome` per `canonical_rule_id` (`analytics/metrics.py:133-183`) |
| Resolver outcomes into the scorer | Reach it only in the `None` rule bucket: the feedback event has no `canonical_rule_id` (Resolver schema `intelligence-feedback-event.schema.json` at `f31a90ee`; `ingestion/learning.py:241-311`). EF-2c. |
| OutcomeStore into the scorer | Not connected. OutcomeStore feeds only `build_effectiveness_report` (`effectiveness/builder.py`). EF-2a. |
| Corpus into the OutcomeStore in production (2026-12-24) | Not run. `materialize-outcomes` works on a batch exactly as the LSP delivers it to the ingress (`tests/effectiveness/test_outcomes_from_ingress_batch.py`), but the nightly ingest has neither of its two inputs. **Retention of delivered LSP events is still missing:** the corpus keeps a content hash of each LSP event and nothing retains the delivered documents the command must be given again. **Nothing on the ingest host supplies an assembled pack:** no `defense-pack.json` is there (packs are assembled in the publish workflow). Founder decision of 2026-12-24: "Report event retention as still missing; don't build a store." No store was built. **2026-12-25, still no event retention:** ADR-INTEL-036 stores the outcome while the ingress still holds the delivered event, so nothing has to be kept or given again, and `l9-deploy` ADR 0031 puts the verified published packs on the host. Neither runs in production until both are merged and C1 is connected. |
| LSP `rule_outcome` / `finding_resolved` (2026-12-24) | Counted as its own class. Founder decision of 2026-12-24: "Counting corrections: yes. Add one separate outcome class for a resolved finding. Never count it as prevented or accepted." `materialize-outcomes` maps the event to the outcome class `finding_resolved` (ADR-INTEL-035; `effectiveness/models.py` `RESOLVED_FINDING_OUTCOME`). It is reported as `resolved_finding_count` per rule and per pack and is in no other count, ratio, sample size, recommendation or drift state (`effectiveness/metrics.py`; `tests/effectiveness/test_resolved_finding_class.py`). Every other rule outcome is refused as `rule_outcome_without_an_outcome_class`. Until the row above is closed, it is counted only when the command is run by hand on a retained batch. |
| Effort | No producer supplies minutes; the 0.15 dimension is always 0 (EF-2b). |
| Canonical repair attribution | Historical bundle-pair attribution (`historical/bundle_attribution.py`) sets `identity_authority: canonical`; local pilot only (CORPUS-ENRICHMENT §5). |
| Regression mapping | One class before this PR (`L9-PYTHON-BROAD-EXCEPT`). |

### Publication (U5)

| Item | State |
|---|---|
| Workflow | `publish-defense-pack.yml`, `workflow_dispatch` only, environment `defense-<channel>` |
| Runs | One: 48408146939 (2026-12-09), failed at "Compile and verify candidates": the production corpus had no evidence for a packable rule (LEARNED-RULE-E2E D6). The guard worked. |
| Releases | No `defense-v*`. One draft `snapshot-293b0783f1f1`. |
| Channel index, retirement | `update-defense-channel` and `retire-defense-pack` exist; no workflow calls them. |
| Production pack | none published |

## Plan, in order

| # | Work package | PR | State |
|---|---|---|---|
| 1 | U4: add `L9-PYTHON-WRITABLE-FILE-MODE` to the regression mapping with positive, symbolic positive, fixed negative and decoy witnesses, executed on the real SDK; prove thin evidence cannot admit it | #185 | merged |
| 2 | U1/X02: a rescan of an unchanged revision is a duplicate delivery | branch `intel-learning-u0` | waiting on a CTO-QUESTION: it moves the LSP test-only frozen pack lineage |
| 3 | U4/X07: EF-2c consumer side, so a Resolver outcome carrying a canonical rule joins that rule's bucket | — | waiting on REPAIR-LOOP (Resolver schema owner) |
| 4 | U4/X07: EF-2a, so attributable verified outcomes reach the scorer through the existing `rule-effectiveness` input | — | after 3, so the inputs it adds are canonical |
| 5 | U1: the scheduled intake of Core `l9-semgrep-*` bundles through the existing single-writer CLI | — | needs a C1 deploy: founder approval |
| 6 | U5: snapshot → publish on the experimental channel, channel readback, retirement and rollback witnesses | — | needs C1 evidence (5), then the protected environment: founder approval |
| 7 | U1/X02: an incomplete SDK scan is a record limitation, built from enumerated fields only; a provider failure's free text is redacted instead of quarantining the bundle; complete scans keep their exact payload and identity | this PR | done |

Further mappings wait on evidence, not on code. Beyond the rows in the mapping
table below, per-rule recurrence in the real Core cohort is UNKNOWN to this
lane. The Core analyze receipts this session can read carry no findings, and
REST on Core's Actions returns 403. Mapping a class with no observed
recurrence would be the rule quota the mandate forbids.

## Mapping decision (work package 1)

The brief directs growing the regression mapping from existing SDK rules,
ranked by real recurrence and rework, with no rule quota. Ranking by the real
Core nightly cohort (CORPUS-ENRICHMENT §1, 85 bundles):

| Canonical class | Findings | Executable via the packaged L9 ruleset | Disposition |
|---|---|---|---|
| L9-PYTHON-BROAD-EXCEPT | 1,421 | yes | already mapped |
| `l9:semgrep:python.lang.security.*` (3 registry rules) | 80 | only where the identity map names an L9-authored rule; the one identified, `dangerous-subprocess-use-tainted-env-args` → L9-PYTHON-SUBPROCESS-TAINTED-ARGS, has none | not mapped; coverage limit disclosed |
| L9-PYTHON-WRITABLE-FILE-MODE | 4 | yes | **mapped here** |
| AST-ROUTING-003 | 1 | yes | not mapped: one finding is not recurrence |

Rework evidence (verified repairs) exists only for broad-except (one, PR #1240
in CORPUS-ENRICHMENT §5). The new mapping therefore makes the class
executable; it does not make it eligible. Scoring, thresholds and the
`promotion_eligible` gate are unchanged.

Witness (this PR, l9-ci 2.4.0, Semgrep on PATH):
- `tests/compilation/test_regression.py`
  `test_every_reference_passes_its_held_out_set_on_the_real_sdk`: every held-out
  source of every mapping passes on the real evaluator.
- `tests/compilation/test_writable_file_mode_reference.py`: a test-only corpus
  of the class compiles to one executed `semgrep_reference`. That candidate
  stays below `promotion_eligible`, and `assemble_pack` refuses it.

## Not done here

Nothing is ingested into C1, snapshotted, signed, dispatched or published from
this lane without the founder's approval. No threshold, weight or taxonomy
changes.
