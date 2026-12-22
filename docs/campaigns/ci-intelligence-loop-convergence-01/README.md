# CI-INTELLIGENCE-LOOP-CONVERGENCE-01

Campaign record. One cross-repository coding agent, no CTO. Scope: the eight
loop repositories (`l9-ci-sdk`, `l9-observability-core`,
`l9-ci-debt-intelligence`, `l9-ci-debt-resolver`, `l9-pr-repair`,
`l9-harness`, `l9-assurance`, `l9-ci-debt-lsp`). Audit and execution date:
2026-12-22. No new features, frameworks, stores or repositories were added.

This file states what was found, what was changed, and what is still open.
Tags: **V** verified in code, API or logs; **U** unknown.

## Result

The loop has still never completed once on real evidence. No defense pack has
been published. What changed today is that the contract defects that would
have made the first cycle wrong are fixed and released, and the remaining
blockers are named owner actions, not code.

The critical path is one owner action: two keys missing from the secret store
(O1 below). Until they exist, SDK finding bundles do not reach the corpus, so
nothing can be correlated, learned or published.

## Founder decisions for this campaign (2026-12-22)

| ID | Decision |
|---|---|
| D1 | Inside the two working lanes (INTEL-LEARNING, LSP-PREVENTION-ACTIVATION) this campaign fixes defects itself under file-level claims, never touches files in a lane's open PR, and sends the lane a notice |
| D2 | FO-23 (hold mesh merges) is lifted for this campaign's own PRs: merge own green PRs with the sanctioned merge tool and dispatch Core's release engine. No force-push, no admin merge |
| D3 | Natural-fix path for the witness, and also pursue delegation: amend ADR-RESOLVER-030 so delegation can be enabled without retiring PR Repair's legacy loop |
| D4 | Language-server telemetry consent is authorised on all supported surfaces, organization-controlled, with no source or paths in events |

FO-21 (learn from CI failures and their fixes, not review comments), FO-22
(retire nothing in `l9-pr-repair`) and the 2026-12-15 directive (witnesses
from natural runs only; never lower a threshold) stand.

## What changed

| Repository | PR | Merge commit | Change | Finding |
|---|---|---|---|---|
| l9-ci-debt-resolver | #123 | `8afaa29` | Failure fingerprint v2: no raw-log hash, no snapshot-bound finding ids. One feedback event per observed job, stable across reruns. `correlation.canonical_rule_ids` accepted by the schema, emission gated off | F01, F02, G02 |
| l9-ci-debt-resolver | #125 | `f930ab9` | A delegated proposal is held to the request's `maximum_changed_lines`. Listener template passes the required `resolver_revision`. Capability document conforms to its schema (carried from #121). ADR-RESOLVER-030 Amendment 1. Release 0.8.0 | F10, G03 |
| l9-ci-debt-intelligence | #194 | `1186fd1` | A rebuilt Resolver event is a duplicate delivery, not a second record. Analytics skips superseded records | F03, F04 |
| l9-ci-debt-intelligence | #195 | `c029000` | Explicit `valid_finding` verdict maps to `diagnostic_accepted`; reverted quick fix maps to `quick_fix_reverted` | F05 |
| l9-ci-sdk | #214 | `471942e` | `SourceEvaluation.evaluated_rules` reports which rules ran. Declared bundle schema corrected to 1.2.0. Release 2.5.0 | F06, F11 |
| l9-ci-debt-lsp | #138 | `29bf464` | A pack's SDK range is enforced. A clean file under an active pack is published clean. `server/corpus_refresh.py` removed | F06, F07, D04 |
| l9-ci-debt-lsp | #140 | `0a15516` | Release 1.3.0 readiness | G03 |
| l9-assurance | #82 | `093d3cc` | Lineage is no longer reported `pass` when it was not evaluated. An empty mandatory control set is `indeterminate`. The decision states the evidence mode | F09 |
| l9-assurance | #84 | `8367cba` | Unknowns register corrected (hosted interpreter matrix passes) | W4c |
| l9-harness | #52 | `214015a` | Unknowns register and readiness file corrected (hosted Ruff and mypy pass; release commit known) | W4c |
| l9-pr-repair | #131 | `50fe6d6` | `MANIFEST.md` regenerated with the SDK generator (246 to 256 files) | W4b |
| Cursor-Governance | #2307 | `24e7fcd` | The pack installer takes the newest release on a channel the machine follows (default `stable`) | F08 |

Releases cut through Core's release engine: `l9-ci-sdk` v2.5.0 (16:55Z),
`l9-ci-debt-resolver` v0.8.0 (17:13Z), `l9-ci-debt-lsp` v1.3.0 (17:37Z).

Adoption through Core's binding engine, not by hand: `l9-ci-debt-lsp` #139
(`ci-sdk` to 2.5.0, merged 17:04Z), `l9-deploy` #189 (`ci-sdk` to 2.5.0,
merged 17:24Z), `l9-ci-debt-intelligence` #196 (`ci-sdk` to 2.5.0) and #197
(`resolver-feedback` to `f930ab9`), both opened by the engine and green, not
yet merged when this was written. Agent hosts install the language server at
the version Cursor-Governance pins (binding `ci-debt-lsp`); the engine was
dispatched for that consumer after v1.3.0 was published.

Witness re-run: the Resolver's isolated, offline round trip with
`l9-pr-repair` (`phase-6-pr-repair-delegation.yml`, job `round-trip-witness`)
passed on both current mains, run 51118515532 (resolver `f930ab94`,
pr-repair `f5e2549`). The only earlier run predated three contract changes.

## The loop, stage by stage

| # | Stage | Highest level proven | What stops the next level |
|---|---|---|---|
| 1 | Failure captured | Operational, nightly only (Core feedback runs deliver events, HTTP 201) | Pull-request failures produce no event in seven of eight repositories (G08) |
| 2 | Evidence normalised and published | Operational for Resolver events. SDK finding bundles: zero corpus records | O1 |
| 3 | Correlation and recurrence | Fixed and released; not yet observed on two consecutive nights | Core's `resolver-feedback` pin moving to v0.8.0, then two nightly runs |
| 4 | Remedy selection | Absent by decision: fixes are mined from history (FO-21) | — |
| 5 | Bounded repair | Isolated round trip witnessed on current mains | Live signed round trip needs O6. Request contract lacks evidence identity (F-1). Observation-backed validation needs an SDK analyzer that does not exist (F-2) |
| 6 | Independent verification | Operational in shadow only | No machine consumer. Core items C1 to C6 |
| 7 | Learning from a verified outcome | Never happened | O1 |
| 8 | Defense pack qualified and published | Never happened | O1, then O2 |
| 9 | Another agent receives and activates | Activated on hosted Claude Code with SDK baseline rules only | No pack. The first pack is experimental, and a machine now follows `stable` unless it opts in |
| 10 | Prevented before publication | Baseline rules only | Stage 8 |
| 11 | Prevention outcome fed back | Off | O5. Coverage limit below |

## Findings and dispositions

| ID | Finding | Disposition |
|---|---|---|
| F01 | Failure fingerprint hashed the raw job log, so every run of one failure was a new failure (56 distinct fingerprints in 56 records) | Fixed, released (Resolver 0.8.0) |
| F02 | Nightly failures attributed to the calling repository; event identity had no occurrence | Fixed, released |
| F03 | A rebuilt Resolver event became a second corpus record | Fixed on main |
| F04 | Analytics counted superseded records | Fixed on main |
| F05 | No editor event could reach a prevention outcome class | Fixed for explicit verdicts. Coverage limit: the language server has no event for a finding an agent corrected without a verdict (`rule_outcome` is declared in its contract and never emitted), so that case records exposure only. Owner: `l9-ci-debt-lsp` |
| F05b | Editor events use the generic learning projection | Not a defect. That projection is record-local by design; editor exposure is not a CI failure occurrence. The effectiveness path keeps rule id and disposition |
| F06 | Clean code under an active pack was reported `l9.analysis.incomplete` | Fixed, released (SDK 2.5.0, LSP 1.3.0) |
| F07 | A pack's SDK range was never checked | Fixed, released |
| F08 | The installer ignored the pack's channel; retirements never propagate | Channel fixed. Retirement open: the retirement ledger has no published location. Owner: `l9-ci-debt-intelligence` with the LSP lane |
| F09 | Assurance reported unevaluated lineage as `pass`; an empty mandatory set reduced to `pass` | Fixed on main. Not released: Core pins Assurance v2.2.0 by commit, so nothing changes in Core until that pin moves |
| F10 | Resolver delegation contract defects | `maximum_changed_lines`, capability schema and listener template fixed. Open: request contract carries no evidence identity (F-1, needs a versioned contract in both repositories); fallback evidence lookup for Core's full-suite jobs (handed to Core as C6) |
| F11 | SDK declared bundle schema 1.1.0 while emitting 1.2.0 | Fixed, released |
| F12 | Resolver pins a fixture to the head of unmerged Observability #37 | Open. O3 |
| G01 | SDK bundles never reach the corpus | Blocked on O1 |
| G02 | Resolver events carry no canonical rule id | Producer side done and gated off. Consumer attribution is the scoring owner's call |
| G03 | Releases lagged production | Resolver, SDK and LSP released. PR Repair's tag still predates `propose`: no repository binds to that tag, and the witness uses an exact commit, so no release was cut |
| G04 | No repair-outcome event can be emitted | Left inactive. Wire only after a validated round trip |
| G05 | Cursor has no language-server delivery | Open. LSP lane; needs a desktop host |
| G06 | Telemetry consent and delivery have no caller | D4 authorises it. Not wired: the delivery bearer is not in the vault registry, and a consent policy with no delivery path only spools data locally. O5 |
| G07 | Assurance verdicts and Harness `plan`/`run` have no hosted consumer | Core lane's call |
| G08 | Pull-request failures produce no feedback in seven repositories | Needs a Core binding entry and two secrets per repository. Routed, not built |
| D01 | PR Repair's own classify/plan/repair/verify/push loop mirrors the Resolver | Retained by FO-22 |
| D02 | Seven canonical-JSON implementations that are not interchangeable | Not converged: swapping any one changes stored identities for no operational gain |
| D03 | Six failure vocabularies | Observability #37 (O3) |
| D04 | `server/corpus_refresh.py`: unsigned rule path with no caller | Removed |
| D05 | Stale witness PRs: pr-repair #115, resolver #118, resolver #121 (superseded by #125) | O4 |

Checked and withdrawn: the suspected duplicate `diagnostic_shown` per document
version does not occur. The server handles open and change only, and each
publishes once per document version. Exposure is therefore counted once per
version in which a finding is present, so a finding that persists while a file
is edited raises the detection count with every edit. Whether exposure should
count once per finding is the language-server owner's decision.

## Handed to the Core lane

Delivered to the Core optimisation session by message; nothing in
`l9-ci-core` was patched.

- **C1** `tools/nightly_shadow.py` reads `controlResults[].unknownCategory`,
  which Assurance never emits there (the category is in
  `unknowns[].category`). Undecided controls classify as
  `inconclusive-evidence`, never `missing-evidence`.
- **C2** Shadow jobs pin SDK 2.2.0 outside `.l9/bindings.yaml`.
- **C3** Findings and tests for one revision are judged separately, so
  neither can pass all controls.
- **C4** `pr-receipt-shadow.yml` has no runs.
- **C5** `L9.CI.REPOSITORY_METADATA` fails nightly for `l9-harness` and
  `l9-assurance` because the sink calls the projector with `--tracked-only`
  and without `--declared-generator`. Requirement: pass the flag when a
  subject tracks `.l9/repository-manifest.json`. `l9-harness` then declares
  its generator.
- **C6** Full-suite feedback events ship `no_analysis_run` (7 of 7 on feedback
  run 51038246324): the Resolver's lookup cannot locate or bind the sink's
  bundle for a full-suite job. Requirement: the suite receipt, or the caller,
  carries the subject repository and revision and the sink run that analysed
  it.

## Measurements

| Measure | Before | After |
|---|---|---|
| Distinct fingerprints per repeated nightly failure | 56 of 56 unique | Not yet measurable. Needs Core's `resolver-feedback` pin at v0.8.0 and two consecutive nights. The unit test proves two runs of one failure share a fingerprint |
| Nightly `REPOSITORY_METADATA` failures in the loop repositories | Three repositories | `l9-pr-repair` fixed at source; confirm on the next nightly. `l9-harness` and `l9-assurance` wait on C5 |
| Full-suite feedback events with `no_analysis_run` | 7 of 7 | Unchanged. C6 |
| Clean code flagged `l9.analysis.incomplete` under an active pack | Observed | Fixed in LSP 1.3.0 with SDK 2.5.0. Reaches agent hosts when the binding engine moves the Cursor-Governance pin |

No reduction in repeated failures has been measured yet. The first one that
can be is the `l9-pr-repair` metadata failure on the next nightly run.

## Open obligations and owners

| ID | Action | Owner | Blocks |
|---|---|---|---|
| O1 | Provision `L9_INTELLIGENCE_PSEUDONYM_KEY` and `L9_INTELLIGENCE_PATH_KEY` in the secret store (`prod`) | Founder | Stages 2, 3, 7, 8 and everything after. Critical path |
| O2 | Approve the protected signing environment when `publish-defense-pack.yml` is dispatched | Founder | Stage 8 |
| O3 | Merge decision on `l9-observability-core` #37 | Founder | F12, D03 |
| O4 | Close pr-repair #115, resolver #118 and resolver #121 (superseded by #125) | Founder | Tidy claims; #118 holds `cli.py` |
| O5 | Put the language-server telemetry delivery bearer in the vault and its name in the vault registry | Founder, then LSP lane wires consent and delivery | Stage 11 |
| O6 | Provision the callback key for a live signed round trip | Founder | Stage 5, delegation |
| — | Choose which machines follow the `experimental` channel (`L9_DEFENSE_PACK_CHANNELS`) | Founder or LSP lane | Stage 9 for the first pack |
| — | Publish location for the retirement ledger | `l9-ci-debt-intelligence` with the LSP lane | F08 retirement |
| — | Request contract v2 with evidence identity, in both vendored copies | Resolver and PR Repair | F-1 |
| — | Contract-id delta analyzer | `l9-ci-sdk` (new work, not built here) | F-2 |
| — | Assurance release, coordinated with Core's pin | Assurance with the Core lane | F09 reaching Core's nightly |
| — | An event for a finding corrected without a verdict | `l9-ci-debt-lsp` | F05 coverage |
| — | Stale Ruff/mypy wording in `l9-harness` `VALIDATION.md`, `CHANGE_SUMMARY.md`, `PROVENANCE_MAP.yaml`, `scripts/finalize_distribution.py` | `l9-harness` | Truthful registers |

Smaller items found and not fixed: `l9-ci-debt-lsp` `MANIFEST.sha256` is stale
and has no reader; `l9-assurance` `make setup` does not install the build
backend `scripts/ci.py` needs; Assurance never enforces `duration` freshness
and reports `evidenceFreshness` as a constant; `l9-node-template` also fails
`REPOSITORY_METADATA`.

## Claims

Advisory claims registered under this campaign, by lane: `RES-IDENTITY`,
`RES-CONTRACTS`, `INT-IDENTITY`, `INT-OUTCOME-MAP`, `SDK-EVALUATED-RULES`,
`LSP-PACK-CONTRACT`, `ASSURANCE-HONEST-VERDICTS`, `PACK-CHANNEL`. They expire
on their own.

Three claims from 2026-12-04 (`RES-VALIDATE`, `PR-ACTIVATE`, `INT-OUTCOME`)
are still in the registry. Their session has been idle since 2026-12-05 and
its work merged (Intelligence #122). They are stale and should be released.
