# CI-INTELLIGENCE-LOOP-CONVERGENCE-01

Campaign record. One cross-repository coding agent, no CTO. Scope: the eight
loop repositories (`l9-ci-sdk`, `l9-observability-core`,
`l9-ci-debt-intelligence`, `l9-ci-debt-resolver`, `l9-pr-repair`,
`l9-harness`, `l9-assurance`, `l9-ci-debt-lsp`). Audit and execution date:
2026-12-22. No new features, frameworks, stores or repositories were added.

This file states what was found, what was changed, and what is still open.
Tags: **V** verified in code, API or logs; **U** unknown.

## Result

**The loop closed in production on 2026-12-23.** CI failures from 23
repositories were learned from, turned into a signed defense pack, published,
installed on a hosted agent machine, shown to a separate agent on the line it
had just written, corrected before anything was committed, and reported back
into the production corpus ([production cycle](#production-cycle-2026-12-23)).

The first unattended night, 2026-12-23, worked from end to end: the scan at
08:49Z, the ingest at 11:19Z, the publication check at 12:44Z.

What it does not show yet: a defect prevented in ordinary work, or fewer of the
mistakes the pack warns about. Both need time and are measured from the corpus and
the nightlies. Seven more warnings reached the corpus within ten hours, from
hosted sessions this campaign did not set up. The event says a warning was shown,
not that anyone acted on it.

**Correction, 2026-12-22.** The first version of this record said two corpus
keys and the telemetry bearer were missing from the vault. All three existed in
the Infisical project `cursor-governance`. The keys were copied, unchanged, to
the project `l9-deploy`; new values would have given every repository a second
identity in an append-only corpus.

## Founder decisions for this campaign (2026-12-22)

| ID | Decision |
|---|---|
| D1 | Inside the two working lanes (INTEL-LEARNING, LSP-PREVENTION-ACTIVATION) this campaign fixes defects itself under file-level claims, never touches files in a lane's open PR, and sends the lane a notice |
| D2 | FO-23 (hold mesh merges) is lifted for this campaign's own PRs: merge own green PRs with the sanctioned merge tool and dispatch Core's release engine. No force-push, no admin merge |
| D3 | Natural-fix path for the witness, and also pursue delegation: amend ADR-RESOLVER-030 so delegation can be enabled without retiring PR Repair's legacy loop |
| D4 | Language-server telemetry consent is authorised on all supported surfaces, organization-controlled, with no source or paths in events |

Decisions of 2026-12-23: copy the two keys and run the first real ingest after a
clean dry run; publish the first pack ("i want the defense packs flowing asap");
hosted Claude Code only follows the experimental channel; close the five
superseded pull requests and merge Cursor-Governance #2318 and Observability
#37. Later that day: "i want the ingest to run by itself every night on C1,
starting with the 22 December results", and, about publishing, "would still be
started by hand??" (ADR-INTEL-019, Amendment 1).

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
| l9-ci-debt-intelligence | #202 | `62e665f` | The signature check reports a defect as a defect, not as a bad signature. This repository's one `L9-PYTHON-BROAD-EXCEPT` finding | Natural fix |
| l9-deploy | #187 | `e5d6973` | The ingest proves the key and the earlier records before and after writing (INTEL-LEARNING's work, merged by the Founder's decision) | O1 |
| l9-deploy | #191 | `0c1bb56` | The ingest takes back files another user left in the install before updating it. The first real run had stopped on them | O1 |
| Cursor-Governance | #2320 | `e86b96e` | Hosted Claude Code follows every pack channel | O7 |
| l9-ci-debt-resolver | #126 | `6d6b706` | Repair request v2 states the evidence a proposal must cite | F-1 |
| l9-pr-repair | #133 | `6563cb8` | `propose` answers v2 and refuses an edit that cites anything else. ADR-002 stage 3 withdrawn | F-1, D3 |
| l9-deploy | #192 | `a576390` | The first production snapshot is kept beside the ingest's inputs | O2 |
| l9-ci-debt-intelligence | #203 | `3c6dff9` | The publish workflow reads the snapshot from `l9-deploy` by commit, path and digest. No draft release, no manual hand-off | O2 |
| l9-deploy | #193 | `c3f946f` | The ingest takes one night of Core's findings, collected and digest-checked by `scripts/collect-nightly-bundles.py`, and names every eligible rule | U1 |
| l9-ci-debt-intelligence | #206 | `fdb8098` | The experimental channel publishes by itself when a rule is added. An open finding is counted once, not at every scan | F13 |
| l9-ci-debt-resolver | #130 | `bacc0dc` | An event can name the repository a central run evaluated, apart from the one that ran it. Off until the version on C1 reads it | F02 |
| l9-deploy | #196 | `0b0728e` | The ingest runs by itself every night at 11:17Z, on last night's findings, and leaves the installed version alone | U1 |
| l9-pr-repair | #134 | `9c2531b` | Release 0.5.0, the first tag with the bounded proposer | G03 |
| l9-ci-debt-resolver | #127 | `3c80143` | Release 0.9.0, repair request v2 | G03 |
| l9-observability-core | #37 | `c1dfaa5` | The shared failure vocabulary has one owner (merged by the Founder's decision) | F12, D03 |

Releases cut through Core's release engine: `l9-ci-sdk` v2.5.0 (16:55Z),
`l9-ci-debt-resolver` v0.8.0 (17:13Z), `l9-ci-debt-lsp` v1.3.0 (17:37Z) and
v1.3.1 (23:00Z), then on 2026-12-23 `l9-pr-repair` v0.5.0 and
`l9-ci-debt-resolver` v0.9.0 together, for request contract v2. Not cut, on
purpose: Harness (nothing it runs changed since v2.0.4, the version Core runs),
Assurance (Core asked for none, see F09), Intelligence (the server and the
publish workflow both run a commit).

Adoption through Core's binding engine, not by hand:

| Consumer | Binding | Pull request | State |
|---|---|---|---|
| l9-ci-debt-lsp | `ci-sdk` 2.5.0 | #139 | merged by the engine 17:04Z |
| l9-deploy | `ci-sdk` 2.5.0 | #189 | merged by the engine 17:24Z |
| l9-ci-debt-intelligence | `resolver-feedback` `d82f2f6` | #200 | merged by the engine 22:41Z, no proof dispatched by hand |
| l9-ci-debt-intelligence | `ci-sdk` 2.5.0 | #196 | merged by the engine 22:44Z, likewise |
| l9-ci-core | `ci-sdk` 2.5.0 | Core #745 | merged by the Core lane 22:39Z |
| l9-ci-core | `resolver-feedback` | — | still `7bb83f4` when this was written; the 06:41Z daily run moves it |
| Cursor-Governance | `ci-debt-lsp` 1.3.1 | #2318 | merged by the Founder's decision, 2026-12-23. Installed on a hosted machine the same night |

The two Intelligence rows are the witness for #199. Before it, engine run
51121688587 waited 1500 s for each proof and left both pull requests open.
After it, run 51188429155 merged both.

Repair witness: the Resolver's hosted round trip with `l9-pr-repair`
(`phase-6-pr-repair-delegation.yml`, job `round-trip-witness`) passed on both
current mains, run 51210065132 (resolver `6d6b706`, pr-repair `6563cb8`), with
request v2. It refuses eight kinds of bad proposal, including an edit that cites
evidence the request does not state.

## Production cycle, 2026-12-23

One rule, `L9-PYTHON-BROAD-EXCEPT`, through every step, with existing machinery.

| # | Step | Evidence |
|---|---|---|
| 1 | Failure captured | Core nightly sinks, 2026-12-08 to 12-21. The rule fires in 23 repositories |
| 2 | Normalised and published | 172 SDK finding bundles, digest-checked and preserved in `l9-deploy`. All 172 accepted by corpus-ingest run 51209998111 |
| 3 | Correlated | 2,668 observations of 578 distinct findings, under one fingerprint (F13). Corpus 141 to 348 records, every earlier file unchanged |
| 4, 5 | Remedy and bounded repair | Cursor-Governance #1240, an ordinary authorised pull request that removed the finding, mined from history. The Resolver selects no remedy, by decision (FO-21) |
| 6 | Outcome verified | The miner's validation of #1240: `success`. Harness and Assurance judge in shadow only and gate nothing |
| 7 | Learned | Score 4.25, `promotion_eligible`, 8 of 8 held-out checks |
| 8 | Published | `defense-v0.1.0-exp.1`, run 51213335868, 00:57:25Z. Pack `pack_79bd41aba5ad…`, archive sha256 `39d21132…`, signed by the key agents already trusted |
| 9 | Received and activated | Installed on a hosted machine by the governed installer, language server 1.3.1. A machine on `stable` does not take it |
| 10 | Detected before publication | A separate agent, told nothing about the pack, wrote `except Exception`. The edit-time check named the rule on that line. The agent judged it right and narrowed the handler, and the next check was silent. Nothing was committed |
| 11 | Fed back | The event reached the production ingress at 00:59:59Z (HTTP 201). The corpus went from 348 to 349 records (read-only run 51213988451) |

What this does not prove:

- Step 10 was one prompted edit on a scratch file. It proves delivery and
  feedback, not that ordinary work is being protected.
- The event records that a warning was published, not that the agent acted on it
  (F05).
- Step 9 ran on this campaign's own hosted machine, with the commands a session
  start runs. Other hosted sessions get the pack the same way when they start.

## What limits the next pack

Evidence, not the pipe. Both ends run by themselves since 2026-12-23: the ingest
every night (`l9-deploy` #196), and publication on the experimental channel every
day a rule qualifies that the newest pack does not carry (ADR-INTEL-019,
Amendment 1).

- **Few rules may be packed.** Two are on the reviewed list.
  `L9-PYTHON-BROAD-EXCEPT` is published. `L9-PYTHON-WRITABLE-FILE-MODE` has no
  finding in any nightly so far.
- **No other class is close.** A rule needs about nine occurrences in five
  repositories, and a verified fix with no failed one. The next widest class,
  `dangerous-subprocess-use-tainted-env-args`, has 7 in 5 repositories and no
  verified fix. With one it would score 3.80, still under 4.0. It also has no
  L9-authored SDK rule a pack could run.
- **A verified fix enters the corpus only when someone selects the pull request.**

**Correction, 2026-12-23.** This section first gave that class 60 occurrences.
That was one open finding counted again at every nightly scan of a new commit
(F13). The published rule is not affected: on the production snapshot of 22
December it goes from 3,414 to 792 occurrences, in 25 repositories, and still
scores 4.25.

## The loop, stage by stage

| # | Stage | Highest level proven | What stops the next level |
|---|---|---|---|
| 1 | Failure captured | Operational, nightly only | Pull-request failures produce no event in seven of eight repositories (G08) |
| 2 | Evidence normalised and published | Operational. Resolver events and, since 2026-12-23, the nightly finding bundles flow by themselves | — |
| 3 | Correlation and recurrence | Operational for findings. For job failures: seen on one night, 2026-12-23 | The night of 2026-12-24, and O9 |
| 4 | Remedy selection | Absent by decision: fixes are mined from history (FO-21) | — |
| 5 | Bounded repair | Hosted round trip on both current mains, request v2 (run 51210065132) | A live signed round trip needs O6. A validated delegated repair needs an SDK analyzer that does not exist (F-2) |
| 6 | Independent verification | Operational in shadow. One decision per revision since Core #746 | No machine consumer: promotion out of shadow is Core's call |
| 7 | Learning from a verified outcome | Operational, once | More verified fixes |
| 8 | Defense pack qualified and published | Operational, experimental channel. Publishes by itself when a rule is added | A second rule with evidence |
| 9 | Another agent receives and activates | Operational on hosted Claude Code | `stable` for every other machine |
| 10 | Prevented before publication | Demonstrated once, on a prompted edit. Two warnings since, in other hosted sessions | Proof that an ordinary edit was corrected (F05) |
| 11 | Prevention outcome fed back | Operational | An event for a corrected finding (F05) |

## Rehearsal on real evidence, 2026-12-22

Purpose: find what would break before the first real ingest, which writes to an
append-only corpus. It predicted production exactly: the same nine receipts, the
same score, the same rule. Real nightly bundles and real pull requests; a scratch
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
| F02 | Nightly failures attributed to the calling repository; event identity had no occurrence | **Half fixed; this row said "fixed" until 2026-12-23.** The identity is fixed and released. The attribution is not: all 13 events of 2026-12-23 name Core, and nine of them are about nine different repositories. FW-D7 keeps the run's repository as it is, so the evaluated one is a second field. Both sides are built. It needs the install on C1 moved first (O9) |
| F03 | A rebuilt Resolver event became a second corpus record | Fixed on main |
| F04 | Analytics counted superseded records | Fixed on main |
| F05 | No editor event could reach a prevention outcome class | Fixed for explicit verdicts. Coverage limit: the language server has no event for a finding an agent corrected without a verdict (`rule_outcome` is declared in its contract and never emitted), so that case records exposure only. Owner: `l9-ci-debt-lsp` |
| F05b | Editor events use the generic learning projection | Not a defect. That projection is record-local by design; editor exposure is not a CI failure occurrence. The effectiveness path keeps rule id and disposition |
| F06 | Clean code under an active pack was reported `l9.analysis.incomplete` | Fixed, released (SDK 2.5.0, LSP 1.3.0) |
| F07 | A pack's SDK range was never checked | Fixed, released |
| F08 | The installer ignored the pack's channel; retirements never propagate | Channel fixed. Retirement open, and not a wiring gap: `retire-defense-pack` appends to a local file, unsigned, and `.l9/publication-contract.yaml` names no place to publish it. Until one is decided, publishing a newer pack is the only way to withdraw a rule from agents. Owner: `l9-ci-debt-intelligence` |
| F09 | Assurance reported unevaluated lineage as `pass`; an empty mandatory set reduced to `pass` | Fixed on main. Core compared main `8367cba` with v2.2.0 over 28 repositories: same state and reason everywhere, so no release is needed for it |
| F10 | Resolver delegation contract defects | `maximum_changed_lines`, capability schema and listener template fixed. F-1 (the request carried no evidence identity) is closed: `l9.pr-repair-request/v2` is on both mains and the hosted round trip passes (run 51210065132). Fallback evidence lookup for Core's full-suite jobs: C6 |
| F11 | SDK declared bundle schema 1.1.0 while emitting 1.2.0 | Fixed, released |
| F12 | Resolver pinned a fixture to the head of unmerged Observability #37 | Closed: #37 is on main |
| F13 | Analytics counted observations, so a finding that stayed open was a new occurrence at every nightly scan of a new commit (3,414 for 792) | Fixed: a finding bundle is a census, and a repository counts with its largest one. Observations carry no finding identity, so this can count too few, never too many. Weights and threshold unchanged |
| G01 | SDK bundles never reach the corpus | Closed. First batch 172 of 172; the night of 22 December 24 new and 5 already stored (run 51245669890); every night by itself since `l9-deploy` #196 |
| G02 | Resolver events carry no canonical rule id | Producer side done and gated off. Consumer attribution is the scoring owner's call |
| G03 | Releases lagged production | Closed. PR Repair 0.5.0 is the first tag that contains `propose` |
| G04 | No repair-outcome event can be emitted | Left inactive. Wire only after a validated round trip |
| G05 | Cursor has no language-server delivery | Open. LSP lane; needs a desktop host |
| G06 | Telemetry consent and delivery have no caller | Fixed (Cursor-Governance #2315) and operational: the first event was accepted on 2026-12-23 |
| G07 | Assurance verdicts and Harness `plan`/`run` have no hosted consumer | Core lane's call |
| G08 | Pull-request failures produce no feedback in seven repositories | Needs a Core binding entry and two secrets per repository. Routed, not built |
| G09 | Both of this repository's binding proofs had become unreachable when tests moved to the nightly (#183): the engine waits for a proof and never starts one, so no producer change could land by itself | Fixed (#199). No other binding in the 20 attached repositories has the same fault |
| W4b | `L9.CI.REPOSITORY_METADATA` failed every night in three repositories | Fixed at each owner: PR Repair was stale and nothing said so before the nightly; Harness's generator was not reproducible; Assurance had the file name without the contract |
| D01 | PR Repair's own classify/plan/repair/verify/push loop mirrors the Resolver | Retained by FO-22 |
| D02 | Seven canonical-JSON implementations that are not interchangeable | Not converged: swapping any one changes stored identities for no operational gain |
| D03 | Six failure vocabularies | Observability owns the shared one since #37. Wider adoption is Observability's to schedule |
| D04 | `server/corpus_refresh.py`: unsigned rule path with no caller | Removed |
| D05 | Five superseded pull requests | Closed 2026-12-23 by the Founder's decision |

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
| Distinct fingerprints per repeated nightly failure | 56 of 56 unique | First night with fingerprint v2 (Core pin `3c80143`, 06:59Z): 13 events, 5 fingerprints. The nine scan failures share one, rightly: all nine tripped the same gate, "apply the ratchet". Whether a failure keeps its fingerprint to the next night shows on 2026-12-24 |
| Nightly `REPOSITORY_METADATA` failures in the loop repositories | Three repositories, every night | One (joint decision of run 51307438139). `l9-pr-repair` passes. `l9-assurance` is `indeterminate`, a declared absence. `l9-harness` still fails and waits on C5 |
| Binding proposals the engine could land in this repository without a person | 0 of 2 | 2 of 2 (run 51188429155) |
| `L9-PYTHON-BROAD-EXCEPT` findings in this repository | 1 (sink run 51014977326) | 0 (sink run 51290723821), after #202 |
| `L9-PYTHON-BROAD-EXCEPT` open in all 29 scanned repositories | 792 (2026-12-22) | 791 (2026-12-23). Flat: 12 fewer in two repositories, 11 more in three. The pack had been out for eight hours. This is the baseline to judge it by |
| SDK finding bundles in the production corpus | 0 | 222, the last 26 with nobody starting the run (51319268662: 26 new, 3 already stored) |
| Published defense packs | 0 | 1 |
| Prevention events in the production corpus | 0 | 8, seven of them from sessions this campaign did not set up |
| Full-suite feedback events with `no_analysis_run` | 7 of 7 | Unchanged. C6 |
| Clean code flagged `l9.analysis.incomplete` under an active pack | Observed | None in the rehearsal, under a pack built from real evidence. On agent machines since Cursor-Governance #2318 |

The metadata control is the first measured drop in a repeated failure: two of three
repositories stopped failing it. No drop in the mistakes the pack warns about has
been measured yet.

## Open obligations and owners

| ID | Action | Owner | Blocks |
|---|---|---|---|
| O6 | Provision the callback key for a live signed round trip | Founder | Stage 5, delegation |
| O9 | Approve moving the Intelligence install on C1 from `62e665f` to a version that reads `subject_pseudonym` | Founder | F02: failures filed under the repository they are about |
| — | More rules a pack may carry: an L9-authored SDK rule, its entry on the reviewed list, and one verified fix each | `l9-ci-sdk`; `l9-ci-debt-intelligence` for the list | The second pack |
| — | Decide where retirement records are published, and how they are signed | `l9-ci-debt-intelligence` | F08 retirement |
| — | Contract-id delta analyzer | `l9-ci-sdk` (new work, not built here) | F-2 |
| — | An event for a finding corrected without a verdict | `l9-ci-debt-lsp` | F05 coverage |
| — | Reader for `l9-core-analysis-run.json` | `l9-ci-debt-resolver`, after Core ships it | C6 |

Closed: U1 (nightly intake, `l9-deploy` #196), O1 (keys copied, ingest run), O2 (published; the signing environment asks
for no reviewer), O3 (Observability #37), O4 (five pull requests closed), O5
(telemetry bearer), O7 (hosted Claude Code), O8 (Cursor-Governance #2318).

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
`REPAIR-MANIFEST`, `ASSURANCE-MAP`, `HARNESS-BUILD-RECORD`, `WITNESS-REPAIR`,
`CORPUS-INGEST-FIX`. They expire on their own.

Three claims from 2026-12-04 (`RES-VALIDATE`, `PR-ACTIVATE`, `INT-OUTCOME`)
are still in the registry. Their session has been idle since 2026-12-05 and
its work merged (Intelligence #122). They are stale and should be released.

## 2026-12-24: a resolved finding is counted as its own outcome class

Founder decision, typed 2026-12-24: "Counting corrections: yes. Add one
separate outcome class for a resolved finding. Never count it as prevented or
accepted. Report event retention as still missing; don't build a store."

This supersedes the F05 row above where it says `rule_outcome` is never
emitted. `l9-ci-debt-lsp` #143 emits `rule_outcome` / `finding_resolved`, and
Intelligence now maps it to the outcome class `finding_resolved`
(ADR-INTEL-035). It is reported as `resolved_finding_count` and is in no
prevention, acceptance or other metric, sample size, recommendation or drift
state. The scorer and the publication gates do not read outcomes, so neither
changes.

Still missing, and not built:

- Retention of delivered LSP events for materialization. The corpus keeps a
  content hash of each event, and `materialize-outcomes` must be given the
  delivered documents again. Nothing keeps them.
- An assembled pack on the ingest host. Nothing there supplies a
  `defense-pack.json`; packs are assembled in the publish workflow.

Until both exist, the nightly ingest materializes no outcome of any class,
this one included.

2026-12-25: neither is needed once C1 is connected. ADR-INTEL-036 stores the outcome while
the ingress still holds the delivered event, and `l9-deploy` ADR 0031 fetches
and verifies the published packs on the host. Event retention is still missing
and was not built. See `../ci-learning-consumption-closure-01/README.md`.

## 2026-12-24: last-mile activation

Follow-up run, one coding agent, no CTO. It found the loop broken again, because
C1 had been rebuilt from scratch and the Intelligence install, its ingress and
the corpus had been made by hand and existed nowhere else. This section replaces
the obligations table above where the two differ.

### Lifecycle closure matrix

| # | Connection | State | Evidence |
|---|---|---|---|
| 1 | CI failure detection | Works | `l9-ci-core` nightly scan and nightly full suite, 28 repositories each |
| 2 | Revision-bound finding receipt | Works | Bundles of nightly run 51549241322. `l9-core-analysis-run.json` (C6) still has no reader |
| 3 | Nightly corpus ingestion | Works, unattended on the rebuilt host since 2026-12-25 | Install and restore are now in `l9-deploy` (#206, ADR 0025). Run 51618458317 restored 842 files, 420 records, `verify-store` valid |
| 4 | Normalization and deduplication | Works | Same run: 15 bundles accepted, 14 duplicates, 420 to 435 records, 840 earlier files unchanged |
| 5 | Repair and outcome attribution | Failures: yes. Repairs: no | No live repair loop. See Limitations |
| 6 | Learning and candidates | Works for one rule | `L9-PYTHON-BROAD-EXCEPT` 4.25, eligible. No producer supplies effort |
| 7 | Independent qualification | Fails closed | #208: every publication gate is decided from evidence. A missing or failing one refuses to sign |
| 8 | Signed pack publication | Works, and says what it did | #214: a run reports whether it published, whose night the snapshot is, and how that night's ingest ended. A stale snapshot ends red |
| 9 | Consumer binding | Works through Core's engine | Resolver 0.10.0, SDK 2.6.0 and LSP 1.4.0 were released on 2026-12-24 and pinned in every declared consumer by 03:31 EST the next day. No pin was edited by hand. Core had to admit SDK 2.6.0 first (`l9-ci-core` #788) |
| 10 | Prevention in Claude Code | Works, as a warning | Cursor-Governance #2340: a failed pack install is retried instead of being cached for six hours. Witness below |
| 11 | Resolver and PR Repair | Resolver sends and re-sends feedback. PR Repair is not connected | Resolver #131, #132. Neither consumes a defense pack, and no governing document says it should |
| 12 | Effectiveness feedback | Not computed from production | See Limitations |

### Witness: a known defect in an agent session

On 2026-12-24, in a hosted Claude Code session with `defense-v0.1.0-exp.1`
active, writing a function with `except Exception:` returned
`L9-PYTHON-BROAD-EXCEPT` on its `try` statement right after the write. Narrowing
it to `except OSError:` returned nothing. The file was a scratch file and was
deleted. This is one deliberate edit, not ordinary work.

### Feedback delivery on the rebuilt host

- `l9-deploy` run 51668645123 published the ingress behind the Caddy that the
  Memory 3.4.12 deploy brought to C1. A request without a token gets 401. The
  repeated ingest of the same night added nothing: 29 duplicates, 435 records.
- The 8 events that nightly feedback had failed to deliver on 2026-12-24 were
  delivered by re-running the two Core runs: 51551710520 (6 of 6) and
  51572373850 (2 of 2). That also shows the senders hold the ingress token.
- One LSP event from a hosted Claude Code session was accepted (HTTP 201).

### Unattended night, 2026-12-25

Every run below was started by its schedule or by the run before it.

| Step | Run | Result |
|---|---|---|
| Nightly scan | `l9-ci-core` 51758113762 | Bundles from 28 repositories. Ends red because three have findings over their ratchet |
| Nightly full suite | `l9-ci-core` 51768979678 | Ends red: 6 repositories failed |
| Feedback | `l9-ci-core` 51759930850 and 51776712727 | 3 of 3 and 6 of 6 events delivered |
| Corpus ingest | `l9-deploy` 51776758086 | 21 bundles accepted, 7 duplicates; 456 to 477 records; 912 earlier files unchanged; 1 minute |
| Publication | 51787034176 | `nothing_new_qualified`, `snapshot_night: tonight`, `ingest_tonight: kept_snapshot`; under a minute |

A manual rehearsal of the publication before that night's ingest (51728705324)
ended red, as it should: it had only the earlier snapshot. Signing under the
evidence-based gates has not run live, because no new rule has qualified.

### Obligations closed or replaced

- O9 is overtaken: C1 runs `1059326`.
- O6 is not the only thing missing for a live round trip. There is also no
  deployed Resolver caller, no PR Repair receiver, no step that applies a
  proposal and reports its outcome, and nothing that generates a repair.
- Feedback that could not be delivered used to be lost: the outbox was a hidden
  folder, which the artifact upload leaves out, and the drain skipped exhausted
  records. Both are fixed from Resolver 0.10.0 on.

### Limitations

Decided by the founder on 2026-12-24:

- **No live Resolver to PR Repair loop.** "don't build it. Report it as an open
  limitation."
- **No defense-pack step in `make pr`.** "no, not now. Keep the edit-time
  warning. Ask again when a stable pack has several rules and a measured
  false-positive rate." Nothing blocks a known defect before publication.
- **Semgrep stays at 1.186.0 here**, against 1.188.0 in Core and in publication.
  Moving it changes the frozen pack identity (ADR-INTEL-033).
- **Claude Code only.** Cursor and a local Claude Code terminal were NOT RUN.

Open:

- Delivered LSP events are not retained, and the ingest host has no assembled
  pack. So the nightly materializes no outcomes, and effectiveness is not
  computed from production.
- One rule, on the `experimental` channel. `stable` is empty.
- The pack changes attribution, not detection: the SDK baseline already has the
  rule.
