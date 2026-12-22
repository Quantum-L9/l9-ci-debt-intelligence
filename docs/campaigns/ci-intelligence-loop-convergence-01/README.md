# CI-INTELLIGENCE-LOOP-CONVERGENCE-01

Campaign record. One cross-repository coding agent, no CTO. Scope: the eight
loop repositories (`l9-ci-sdk`, `l9-observability-core`,
`l9-ci-debt-intelligence`, `l9-ci-debt-resolver`, `l9-pr-repair`,
`l9-harness`, `l9-assurance`, `l9-ci-debt-lsp`). Audit and execution date:
2026-12-22. No new features, frameworks, stores or repositories were added.

This file states what was found, what was changed, and what is still open.
Tags: **V** verified in code, API or logs; **U** unknown.

## Result

The loop has never completed in production: no SDK bundle is in the production
corpus and no defense pack has been published. It has now been rehearsed from
end to end on real CI evidence, off the server, with the current version of
every part, and it closed ([rehearsal](#rehearsal-on-real-evidence-2026-12-22)).
What separates the two is owner action, not code.

The critical path is O1: two key values that already exist in one vault project
have to be copied, unchanged, into the project the ingest job reads.

**Correction, 2026-12-22.** The first version of this record said those two keys
were missing from the vault and had to be provisioned, and that the telemetry
bearer was not in the vault either. Both were wrong. All three exist in the
Infisical project `cursor-governance`; `corpus-ingest.yml` reads the project
`l9-deploy`. Provisioning new values would have done permanent damage: the
corpus is append-only, and a second key gives every repository a second
identity in it.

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
| Cursor-Governance | #2315 | `3ed0bfd` | The language server's telemetry consent and delivery are wired (D4). Consent applies only while the active pack came from a `defense-v*` release | G06 |
| l9-ci-debt-lsp | #141 | `f867743` | The note that an analysis was incomplete is no longer reported as a flagged defect. Release 1.3.1 | F05 |
| l9-ci-debt-intelligence | #199 | `62fc6ee` | Both binding proofs run on the binding engine's own pull requests | G09 |
| l9-harness | #53 | `7f34e48` | The manifest generator reproduces its output from a clean export, and is declared | C5 |
| l9-harness | #54 | `5570e22` | The build record names the commit it was built from. Stale "tool unavailable" statements removed | W4c |
| l9-assurance | #86 | `e3f9620` | A hand-written page named `MANIFEST.md` is now `RESPONSIBILITY_MAP.md`; the old name claimed a contract the repository never adopted | W4b |
| l9-pr-repair | #132 | `9e10b49` | `make validate` names the paths when `MANIFEST.md` is stale | W4b |

Releases cut through Core's release engine: `l9-ci-sdk` v2.5.0 (16:55Z),
`l9-ci-debt-resolver` v0.8.0 (17:13Z), `l9-ci-debt-lsp` v1.3.0 (17:37Z) and
v1.3.1 (23:00Z). Not cut, on purpose: Harness (nothing it runs changed since
v2.0.4, the version Core runs), Assurance (Core asked for none, see F09), PR
Repair (its one consumer, the Resolver's witness, takes a commit; a release
follows request contract v2), Intelligence (the server and the publish workflow
both run a commit).

Adoption through Core's binding engine, not by hand:

| Consumer | Binding | Pull request | State |
|---|---|---|---|
| l9-ci-debt-lsp | `ci-sdk` 2.5.0 | #139 | merged by the engine 17:04Z |
| l9-deploy | `ci-sdk` 2.5.0 | #189 | merged by the engine 17:24Z |
| l9-ci-debt-intelligence | `resolver-feedback` `d82f2f6` | #200 | merged by the engine 22:41Z, no proof dispatched by hand |
| l9-ci-debt-intelligence | `ci-sdk` 2.5.0 | #196 | merged by the engine 22:44Z, likewise |
| l9-ci-core | `ci-sdk` 2.5.0 | Core #745 | merged by the Core lane 22:39Z |
| l9-ci-core | `resolver-feedback` | — | still `7bb83f4`; the 06:41Z daily run moves it |
| Cursor-Governance | `ci-debt-lsp` 1.3.1 | #2318 | open. The engine never merges there: those merges are the Founder's |

The two Intelligence rows are the witness for #199. Before it, engine run
51121688587 waited 1500 s for each proof and left both pull requests open.
After it, run 51188429155 merged both.

Witness re-run: the Resolver's isolated, offline round trip with
`l9-pr-repair` (`phase-6-pr-repair-delegation.yml`, job `round-trip-witness`)
passed on both current mains, run 51118515532 (resolver `f930ab94`,
pr-repair `f5e2549`). The only earlier run predated three contract changes.

## The loop, stage by stage

| # | Stage | Highest level proven | What stops the next level |
|---|---|---|---|
| 1 | Failure captured | Operational, nightly only (Core feedback runs deliver events, HTTP 201) | Pull-request failures produce no event in seven of eight repositories (G08) |
| 2 | Evidence normalised and published | Operational for Resolver events. SDK finding bundles: zero production records; rehearsed | O1 |
| 3 | Correlation and recurrence | Fixed and released; not yet observed on two consecutive nights | Core's `resolver-feedback` pin moving past `8afaa29`, then the nights of 2026-12-23 and 12-24 |
| 4 | Remedy selection | Absent by decision: fixes are mined from history (FO-21) | — |
| 5 | Bounded repair | Isolated round trip witnessed on current mains | Request contract v2 (F-1) is built and waits on O4. A live signed round trip needs O6. Observation-backed validation needs an SDK analyzer that does not exist (F-2) |
| 6 | Independent verification | Operational in shadow only. One decision per revision since Core #746 | No machine consumer: promotion out of shadow is Core's call |
| 7 | Learning from a verified outcome | Rehearsed. Never in production | O1 |
| 8 | Defense pack qualified and published | Rehearsed with a throwaway key. Never published | O1, then O2 |
| 9 | Another agent receives and activates | Rehearsed. In production, hosted Claude Code runs SDK baseline rules only | No pack. The first pack is experimental, and a machine follows `stable` unless it opts in (O7) |
| 10 | Prevented before publication | Rehearsed. In production, baseline rules only | Stage 8 |
| 11 | Prevention outcome fed back | Wired and rehearsed. Dormant until a published pack is active | Stage 8. Coverage limit below |

## Rehearsal on real evidence, 2026-12-22

Purpose: find what would break before the one real ingest, which writes to an
append-only corpus. Real nightly bundles and real pull requests; a scratch
corpus, throwaway keys, nothing published and nothing sent to production. It is
not an operational witness and does not count as one.

Versions: Intelligence `b088529`, SDK 2.5.0, language server 1.3.1,
Cursor-Governance `3ed0bfd`, inputs archive `bb105cfc…`. Commands: the ones in
`l9-deploy` `scripts/corpus-ingest.sh` and this repository's
`publish-defense-pack.yml`.

| Step | Result |
|---|---|
| Ingest 172 nightly bundles from 27 repositories and 9 pull-request histories | 207 records, none quarantined, no duplicate. All nine receipts equal the kit's expected table |
| Correlate | 2,847 observations fall into 51 failure classes. `L9-PYTHON-BROAD-EXCEPT`: 2,668 occurrences in 23 repositories under one fingerprint |
| Learn from a verified repair | One repair verified (Cursor-Governance #1240, validation `success`). Score 4.25, `promotion_eligible` |
| Compile | 8 of 8 held-out checks passed under Semgrep 1.186.0. One eligible rule |
| Pack, sign, verify | `pack_2870fde3ee8f…`, one rule, channel `experimental`, verification `valid` |
| Deliver with the governed installer | A machine on the default channel does not take it. One that opted in installs and activates it, and the telemetry policy is applied |
| Prevent | `except Exception as error:` is flagged as `L9-PYTHON-BROAD-EXCEPT`, attributed to the pack and its corpus snapshot. The corrected file is clean |
| Feed back | The event carries no source, path or name. The ingress stores it once (201), recognises a repeat (200, duplicate) and refuses a wrong bearer (401). It becomes one `diagnostic_shown` outcome. The effectiveness report says `insufficient_evidence` (1 of 20) |
| Side effects | The prevention event does not change the failure's recurrence count |

Two facts for O1, both measured:

- **The existing key is the right one.** Recomputing the seven events of
  production feedback run 51038246324 with the vault's
  `L9_INTELLIGENCE_PSEUDONYM_KEY` reproduces all seven event ids. A random key
  reproduces none.
- **A new key would be permanent damage.** The same bundle delivered twice under
  one key is a duplicate. Delivered under a second key it is a second record,
  and one repository counts as two.

The key check in `l9-deploy` #187 passes on records written by the version the
server runs (`2435d92`), so it will not refuse a correct key.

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
| F08 | The installer ignored the pack's channel; retirements never propagate | Channel fixed. Retirement open, and not a wiring gap: `retire-defense-pack` appends to a local file, unsigned, and `.l9/publication-contract.yaml` names no place to publish it. Until one is decided, publishing a newer pack is the only way to withdraw a rule from agents. Owner: `l9-ci-debt-intelligence` |
| F09 | Assurance reported unevaluated lineage as `pass`; an empty mandatory set reduced to `pass` | Fixed on main. Core compared main `8367cba` with v2.2.0 over 28 repositories: same state and reason everywhere, so no release is needed for it |
| F10 | Resolver delegation contract defects | `maximum_changed_lines`, capability schema and listener template fixed. F-1 (the request carried no evidence identity) is built as `l9.pr-repair-request/v2` in both repositories and passes the round-trip witness; it is not published, because it needs files open in Resolver #118 (O4). Fallback evidence lookup for Core's full-suite jobs: C6 |
| F11 | SDK declared bundle schema 1.1.0 while emitting 1.2.0 | Fixed, released |
| F12 | Resolver pins a fixture to the head of unmerged Observability #37 | Open. O3 |
| G01 | SDK bundles never reach the corpus | Blocked on O1 |
| G02 | Resolver events carry no canonical rule id | Producer side done and gated off. Consumer attribution is the scoring owner's call |
| G03 | Releases lagged production | Resolver, SDK and LSP released. PR Repair's tag still predates `propose`: no repository binds to that tag, and the witness uses an exact commit, so no release was cut |
| G04 | No repair-outcome event can be emitted | Left inactive. Wire only after a validated round trip |
| G05 | Cursor has no language-server delivery | Open. LSP lane; needs a desktop host |
| G06 | Telemetry consent and delivery have no caller | Fixed (Cursor-Governance #2315). The bearer was in the vault all along. Dormant until a published pack is active |
| G07 | Assurance verdicts and Harness `plan`/`run` have no hosted consumer | Core lane's call |
| G08 | Pull-request failures produce no feedback in seven repositories | Needs a Core binding entry and two secrets per repository. Routed, not built |
| G09 | Both of this repository's binding proofs had become unreachable when tests moved to the nightly (#183): the engine waits for a proof and never starts one, so no producer change could land by itself | Fixed (#199). No other binding in the 20 attached repositories has the same fault |
| W4b | `L9.CI.REPOSITORY_METADATA` failed every night in three repositories | Fixed at each owner: PR Repair was stale and nothing said so before the nightly; Harness's generator was not reproducible; Assurance had the file name without the contract |
| D01 | PR Repair's own classify/plan/repair/verify/push loop mirrors the Resolver | Retained by FO-22 |
| D02 | Seven canonical-JSON implementations that are not interchangeable | Not converged: swapping any one changes stored identities for no operational gain |
| D03 | Six failure vocabularies | Observability #37 (O3) |
| D04 | `server/corpus_refresh.py`: unsigned rule path with no caller | Removed |
| D05 | Stale pull requests: pr-repair #115, resolver #118, resolver #121 (superseded by #125), Intelligence #197 (by #200), Cursor-Governance #2308 (by #2318) | O4 |

Checked and withdrawn: the suspected duplicate `diagnostic_shown` per document
version does not occur. The server handles open and change only, and each
publishes once per document version. Exposure is therefore counted once per
version in which a finding is present, so a finding that persists while a file
is edited raises the detection count with every edit. Whether exposure should
count once per finding is the language-server owner's decision.

## Handed to the Core lane

Delivered to the Core lane by message; nothing in `l9-ci-core` was patched.

| ID | Finding | Core's answer |
|---|---|---|
| C1 | `tools/nightly_shadow.py` read the unknown category from a field Assurance never sets, so "no evidence" was filed as "inconclusive" | Fixed, Core #745 |
| C2 | Shadow jobs pinned SDK 2.2.0 outside `.l9/bindings.yaml` | Fixed, Core #745: the engine moves it, SDK 2.5.0 admitted |
| C3 | Findings and tests for one revision were judged separately, so neither could pass | Founder decision: one decision per revision over both, all seven controls mandatory, different revisions are not proven. Core #746 |
| C4 | `pr-receipt-shadow.yml` has no runs | No answer recorded |
| C5 | The sink never honours a declared manifest generator | Core will honour a tracked declaration of kind `l9-ci-sdk` only, and say so for any other. Not built yet. All three repositories are ready for it |
| C6 | Full-suite feedback events ship `no_analysis_run` | Agreed: the suite receipt will carry `l9-core-analysis-run.json`. Held until two nights of fingerprint evidence. The Resolver's reader follows the first real receipt |
| C7 | Moving tests to the nightly made binding proofs unreachable (G09) | Reported 2026-12-22 |
| C8 | The engine closes a superseded proposal only for `core-self`; others stay open | Reported 2026-12-22 |

## Measurements

| Measure | Before | After |
|---|---|---|
| Distinct fingerprints per repeated nightly failure | 56 of 56 unique | Not yet measurable in production: needs Core's pin and two consecutive nights (2026-12-23, 12-24) |
| Nightly `REPOSITORY_METADATA` failures in the loop repositories | Three repositories | Fixed at source in all three. `l9-pr-repair` and `l9-assurance` can confirm on the 2026-12-23 nightly; `l9-harness` waits on C5 |
| Binding proposals the engine could land in this repository without a person | 0 of 2 | 2 of 2 (run 51188429155) |
| Full-suite feedback events with `no_analysis_run` | 7 of 7 | Unchanged. C6 |
| Clean code flagged `l9.analysis.incomplete` under an active pack | Observed | None in the rehearsal, under a pack built from real evidence. Reaches agent hosts with Cursor-Governance #2318 |

No reduction in repeated failures has been measured in production yet. The
first that can be is the metadata control on the 2026-12-23 nightly.

## Open obligations and owners

| ID | Action | Owner | Blocks |
|---|---|---|---|
| O1 | Copy `L9_INTELLIGENCE_PSEUDONYM_KEY` and `L9_INTELLIGENCE_PATH_KEY`, unchanged, from Infisical project `cursor-governance` to project `l9-deploy` (`prod`, `/`). Never generate new values. Then merge `l9-deploy` #187, run `corpus-ingest.yml` as a dry run, then for real | Founder; INTEL-LEARNING lane for #187 | Stages 2, 3, 7, 8 and everything after. Critical path |
| O2 | Stage the snapshot and dispatch `publish-defense-pack.yml` on `experimental`. Whether the environment `defense-experimental` still asks for a reviewer is **U**: not readable from an agent session | Founder | Stage 8 |
| O3 | Merge decision on `l9-observability-core` #37 | Founder | F12, D03 |
| O4 | Close resolver #118 and #121, pr-repair #115, Intelligence #197, Cursor-Governance #2308 | Founder | #118 blocks request contract v2 (F-1). The rest is tidying |
| O6 | Provision the callback key for a live signed round trip | Founder | Stage 5, delegation |
| O7 | Choose which machines follow the `experimental` channel (`L9_DEFENSE_PACK_CHANNELS`). Until one does, the first pack reaches no agent | Founder | Stage 9 for the first pack |
| O8 | Merge Cursor-Governance #2318 | Founder | Language server 1.3.1 on agent hosts |
| — | Decide where retirement records are published, and how they are signed | `l9-ci-debt-intelligence` | F08 retirement |
| — | Contract-id delta analyzer | `l9-ci-sdk` (new work, not built here) | F-2 |
| — | An event for a finding corrected without a verdict | `l9-ci-debt-lsp` | F05 coverage |
| — | Reader for `l9-core-analysis-run.json` | `l9-ci-debt-resolver`, after Core ships it | C6 |

O5 (telemetry bearer) is closed: the bearer exists and is wired.

Smaller items found and not fixed: `l9-ci-debt-lsp` `MANIFEST.sha256` is stale
and has no reader; `l9-assurance` `make setup` does not install the build
backend `scripts/ci.py` needs; Assurance never enforces `duration` freshness
and reports `evidenceFreshness` as a constant; `l9-node-template` also fails
`REPOSITORY_METADATA` (its `MANIFEST.md` uses another format; owner
`l9-node-template`).

## Claims

Advisory claims registered under this campaign, by lane: `RES-IDENTITY`,
`RES-CONTRACTS`, `INT-IDENTITY`, `INT-OUTCOME-MAP`, `SDK-EVALUATED-RULES`,
`LSP-PACK-CONTRACT`, `ASSURANCE-HONEST-VERDICTS`, `PACK-CHANNEL`,
`REPAIR-MANIFEST`, `ASSURANCE-MAP`, `HARNESS-BUILD-RECORD`. They expire on their
own.

Three claims from 2026-12-04 (`RES-VALIDATE`, `PR-ACTIVATE`, `INT-OUTCOME`)
are still in the registry. Their session has been idle since 2026-12-05 and
its work merged (Intelligence #122). They are stale and should be released.
