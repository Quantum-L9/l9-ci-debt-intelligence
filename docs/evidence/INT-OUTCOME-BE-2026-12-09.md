Brief-SHA256: 84988cdb26461c78fbffc4d31dcd0a996eb7a1f7a0505f52ce05762c48c5b853

# INT-OUTCOME-BE: effectiveness evidence for `l9.baseline.python.broad-except` (2026-12-09)

Campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE v4, amendment A3. Lane
INT-OUTCOME-BE (CTO ASSIGN S-OBE-ASSIGN), builder-2. This is an evidence lane:
no code was changed in any repository.

Authority: master CTO ANSWER 2026-12-09 01:41Z on INT-EMIT first pass EF-2
(Intelligence #134). EF-1 follows ruling FW-M5: `ruleset_digest` stays null.

## Outcome

On **real** evidence at Intelligence main
`d298b6f4cc488f1b9ff2b5a899b35482b18385d9`, the broad-except candidate scores
**1.7 → 1.9**. Adding EIE's three occurrences raises scope breadth from 1 to 2.
The score **does not reach 4.0**. State stays `deferred`, and
`assemble-defense-pack` refuses.

No real source produces effort, repair-success or false-positive rows for this
rule today. Each of the four candidate sources is blocked by a structural
prerequisite, not only by missing input.

A fixture-labelled code-path run shows the scorer does read
repair-success and false-positive rows. Even with perfect fixture efficacy the
candidate reaches only **3.65**, because no producer reports effort in minutes.
That fixture score is **not** a result and is not counted.

## How the score is formed (main `d298b6f`)

`compilation/candidates.py:56-82` reads three analysis reports:

- `recurrence-report.json`, for recurrence and scope;
- `effort-atlas.json`, for mean effort minutes **per event class**;
- `rule-effectiveness.json`, for `success_ratio` and `false_positive_ratio`
  **per `canonical_rule_id`**.

`analytics/metrics.py:96-182` builds both effort and effectiveness from corpus
**learning observations**. `ingestion/learning.py:500-513` projects those per
producer contract.

It reads nothing from the OutcomeStore (`effectiveness/storage.py`) that
INT-OUTCOME's `materialize-outcomes` writes.

Weights (`compilation/scoring.py`):

| Component | Weight | Formula |
|---|---|---|
| recurrence | 0.30 | min(5, occurrences/10·5) |
| scope breadth | 0.20 | min(5, distinct scopes/5·5) |
| effort | 0.15 | min(5, mean minutes/120·5), or 0 if unknown |
| repair success | 0.15 | success_ratio·5, or 0 if unknown |
| false-positive safety | 0.20 | (1 − fp_ratio)·5, or 0 if unknown |

State thresholds: `promotion_eligible` at 4.0 or more, `compiled_candidate`
at 3.0 or more, otherwise `deferred`.

## Sources

| Source | Real input now? | Can it reach the `L9-PYTHON-BROAD-EXCEPT` row? | Ran locally? | Prerequisite (owner) |
|---|---|---|---|---|
| **SDK finding bundles** (`l9.finding-bundle/v1`) | **Yes.** CEG `7e7911e76e139d6c35d4d5e15c6190502327a753`: 38 findings (nightly-sink run `47301120016`, artifact `15824114727` per T-PROBE). EIE `856901f889ea3e006e34aaee8539e0cf7445976d`: 3 findings (artifact `15823528462` per T-PROBE) | Recurrence and scope only. `_finding_bundle_observations` sets no validation outcome, disposition or effort | **Yes**: both regenerated locally with the SDK, see below | Supplies no effectiveness by design |
| **Resolver feedback** (`l9.intelligence-feedback-event/v1`) | Partly. Real events were delivered (201) by listener runs `47450112896`, `47451744017`, `47480227736`, `47480236450`, `47480860595`, `47480868533` (INT-LIVE-REPEAT, #131). Bodies are not retrievable here: hosted store, outbox not preserved. None was a broad-except repair | **No.** `_resolver_feedback_observations` (`learning.py:220-291`) never sets `canonical_rule_id`, so its `validation_outcome` lands in the `None` bucket. Effort is a bucket, deliberately not minutes | No: no real body is available locally; hosted readback is I-READBACK | (a) feedback must name the canonical rule it repaired, and the Intelligence projection must carry it (Resolver + Intelligence); (b) a real repair of a broad-except finding must exist (Resolver loop, primary loop items 3–4 NOT_RUN); (c) I-READBACK (Ingress host owner) |
| **LSP / editor telemetry → Outcomes** (`l9.telemetry-event/v1`, INT-OUTCOME) | UNKNOWN. LSP-EMIT is merged (LSP #93, #95), and consent defaults to `not_granted`. No real client event is visible: the hosted store is I-READBACK | **No, twice over.** (1) `l9.telemetry-event/v1` has no learning projection (falls to `_generic_observations`, `learning.py:513`). (2) The OutcomeStore that `materialize-outcomes` fills is not read by `compile-candidates` or by analytics | No | (a) a real consented LSP client emitting attributed events (LSP-EMIT owner); (b) I-READBACK (Ingress host owner); (c) an Intelligence wire from Outcomes, or a telemetry learning projection, into `rule-effectiveness.json` (Intelligence; CTO to scope) |
| **Historical mining** (`l9.historical-resolution-event/v1`) | Not established. In T-PROBE's window, CEG broad-except counts only rose (34→36→37→38 over `8d9a6b56`, `576b2df6`, `7e7911e7`). No merged removal was found; outside that window was NOT RUN | **No** as built. The miner labels every CI failure `identity_authority: historical_noncanonical` (`historical/normalization.py:241-242`). The projection then sets `canonical_rule_id` to unknown (`learning.py:357-366`). Effort is always unknown | No. `python -m l9_debt_intelligence.historical` needs `GITHUB_TOKEN` and repository REST; CEG and EIE REST return 403 in this session | (a) attribute a mined failure to a canonical rule, for example from the failed run's own SDK bundle (Intelligence); (b) real merged repairs that remove broad excepts (CEG/EIE owners); (c) REST access for the miner |
| **Effort in minutes** (any source) | **None anywhere.** The Resolver reports a duration bucket; history declares effort unknown; SDK, LSP and Core carry none | — | — | A decision on which producer, if any, measures repair effort in minutes, or a scorer change (CTO) |

## Real runs at Intelligence main `d298b6f`

Environment:

- SDK `l9-ci` 2.1.0 at `e6db9e7281e370b50ad0b26fb329b2b4a1b18031` (the dev
  extra pin; executed equals pinned).
- semgrep 1.186.0 in a separate venv.
- Throwaway `L9_INTELLIGENCE_PSEUDONYM_KEY` and `L9_INTELLIGENCE_PATH_KEY`
  from `secrets.token_hex(32)`, generated in-process, never printed or stored.

Bundles. Each is regenerated with `python -m l9_ci semgrep run --language
python --no-registry-config --root <git archive of the revision>
--derive-snapshot --revision <sha> --no-dirty --output <file> --format json`,
which exited 0 both times.

| Bundle | Revision | sha256 | L9-PYTHON-BROAD-EXCEPT | Coverage |
|---|---|---|---|---|
| CEG | `7e7911e7` | `947d06f7dd059b44795214c7409bbfed7908203ca349d6d7e6b1ed88f8cf0144` | 38 | complete, 199/199 |
| EIE | `856901f8` | `5987866f36ad68af95f0391765f11d08758d5d443806fe2ad8efb66ac96b9306` | 3 | complete, 193/193 |

Both counts equal the T-PROBE receipt's nightly-artifact counts. I did not
re-read the artifacts here: Core REST is not attached to this session.

Commands: `.venv/bin/l9-intelligence`, with fresh roots per run.

| Run | Commands (exit) |
|---|---|
| R0, real, CEG | `ingest-sdk-finding-bundle --repository Quantum-L9/Cognitive.Engine.Graphs …` (0) · `build-snapshot` (0) · `build-analytics` (0) · `compile-candidates` (0) · `verify-compilation` (0, `valid`) · `assemble-defense-pack --version 0.1.0 --taxonomy-version 1.0.0 --compatibility .l9/default-compatibility.json` (1) |
| R1, real, CEG + EIE | as R0, plus `ingest-sdk-finding-bundle --repository Quantum-L9/Enrichment.Inference.Engine …` (0); assemble (1) |

Assembly refused in both runs with `PublicationGateError: no
promotion-eligible executable candidates are available`.

### Score before and after real evidence

Candidate: `semgrep_reference` → `L9-PYTHON-BROAD-EXCEPT`, recurrence
fingerprint `8da555ff…`, executable.

| Component | R0 (CEG) | R1 (CEG + EIE) |
|---|---|---|
| recurrence | 5.0 (38) | 5.0 (41) |
| scope breadth | 1.0 (1 scope) | 2.0 (2 scopes) |
| effort | 0.0 (`static_finding`: 0 known minutes) | 0.0 |
| repair success | 0.0 (`success_ratio` null; 38 of 38 validation unknown) | 0.0 (41 of 41 unknown) |
| false-positive safety | 0.0 (`false_positive_ratio` null; 0 classified) | 0.0 (0 classified) |
| **score / state** | **1.7 / deferred** | **1.9 / deferred** |
| reaches 4.0? | no | **no** |

## Fixture code-path proof (not counted)

This run is labelled **F-FIXTURE-codepath**. It is **not evidence of
efficacy**, and its numbers are excluded from every reported score.

It proves only that the scorer reads repair-success and false-positive rows
when a canonical-attributed source supplies them.

Inputs: the two real bundles from R1, plus six synthetic history events
(`FIXTURE-historical-0..5.json`, event ids `historical.FIXTURE<i>.verification`).
They are built from the suite helper `_historical_event` in
`tests/effectiveness/test_outcomes.py`, with:

- `failure = {semantic_failure_identity: L9-PYTHON-BROAD-EXCEPT,
  identity_authority: canonical}`;
- validation `clean_verified`.

Each was projected with `HistoricalResolutionAdapter` and committed with
`ingest-event` (exit 0, six times). The rest of the pipeline is as in R1: all
exits 0, assembly 1.

| Fixture result | Value |
|---|---|
| `rule-effectiveness[L9-PYTHON-BROAD-EXCEPT]` | 47 attempts, 6 successful, 41 validation unknown, 6 confirmed true positive, 0 false positive, `success_ratio` 1.0, `false_positive_ratio` 0.0 |
| broad-except candidate `8da555ff…` | recurrence 5.0, scope 2.0, effort 0.0, repair 5.0, fp-safety 5.0. **3.65, `compiled_candidate`** |
| second candidate `b474ee70…` (same rule) | recurrence 3.0, scope 5.0, effort 0.0, repair 5.0, fp-safety 5.0. 3.65, `compiled_candidate` |

What the fixture run shows:

1. **The code path works.** Canonical-attributed history fills
   `success_ratio` and `false_positive_ratio`, and the reference candidate's
   score reads them.
2. **4.0 is unreachable without effort**, even with perfect efficacy:
   1.5 + 0.2·s + 0.75 + 1.0 ≥ 4.0 needs scope breadth s ≥ 3.75, which means
   at least 4 distinct scopes. Alternatively, an effort source must contribute
   at least 0.35, which means a mean of about 56 minutes or more.
3. **EF-3, split candidates.**
   - SDK observations fingerprint by rule (`_RULE_NAMESPACE`). History
     fingerprints by failure identity (`_FAILURE_NAMESPACE`).
   - So one canonical rule yields two `semgrep_reference` candidates.
     Recurrence and scope are divided between them, and effectiveness is
     shared.
   - Two references to one SDK rule could then both reach a pack.

## Findings for routing

| Id | Finding | Owner |
|---|---|---|
| EF-2a | `compile-candidates` scores only from corpus learning observations. INT-OUTCOME's OutcomeStore (M01–M06) never reaches the candidate score, and `l9.telemetry-event/v1` has no learning projection | Intelligence (CTO to scope) |
| EF-2b | No producer supplies effort in minutes, so 0.75 of the score is structurally unreachable. Even perfect efficacy needs 4 or more scopes | CTO (scorer or producer decision) |
| EF-2c | Resolver feedback carries no canonical rule id; the real historical miner marks identity non-canonical. Neither can attribute a repair to this rule | Resolver + Intelligence |
| EF-3 | Rule-namespace and failure-namespace fingerprints split one rule into two reference candidates | Intelligence |

## Not done

- No code change.
- No fabricated efficacy in any reported score.
- No secrets: only throwaway keys, never printed.
- No C1, no deploy, no pack signing or publishing, no workflow dispatch, no
  write to a PR this swarm did not open.
- Hosted corpus (I-READBACK): BLOCKED, Ingress host owner.
- Historical miner against CEG/EIE: NOT RUN (REST 403, `GITHUB_TOKEN`).
