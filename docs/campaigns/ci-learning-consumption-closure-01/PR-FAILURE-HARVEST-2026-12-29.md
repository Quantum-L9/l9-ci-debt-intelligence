# Pull-request failure harvest: record-only week

Campaign record, 2026-12-29. Part of [L9-CI-LEARNING-CONSUMPTION-CLOSURE-01](README.md). It records a plan the
operator approved and what must be shown before it forwards anything. **Nothing here is built in this repository,
and nothing is forwarded yet.** No producer, contract, schema, ingestion rule or policy changed.

## The gap

Only failures in Core's two nightly workflows reach this corpus. A pull request that fails teaches nothing.

| Fact | Basis |
|---|---|
| The nightly route is Core's `core-nightly-feedback.yml`, then the Resolver's `resolver-feedback.yml`, then this repository's ingress | The approved plan. Not re-read from those repositories for this record |
| `Quantum-L9/l9-ci-core` is a `planned` producer of `l9.core-gate-event/v1` and has never emitted it | [`.l9/producer-compatibility.json`](../../../.l9/producer-compatibility.json) |
| Pull-request failures are numerous | The baseline below |

## Design

Core adds a nightly harvester. It finds the failed pull-request runs in the repositories its nightly already plans,
and hands each to the Resolver's existing chain. The failure then arrives here as the Resolver's
`l9.intelligence-feedback-event/v1`, which this repository already admits and projects
([`resolver_feedback.py`](../../../src/l9_debt_intelligence/ingestion/resolver_feedback.py)).

- No new producer, contract, ingress or store. The Resolver stays the producer of record.
- `l9.core-gate-event/v1` stays planned. The harvest covers its gate-outcome purpose through the Resolver's
  contract until that contract is built. The registry says so in the Core entry's `planned_reason` and in a `note`
  on the Resolver entry. Neither field is read by the loader: status, contracts and event classes are unchanged.
- The harvester is Core's and the event is the Resolver's. This repository's part is this record and the proof
  below.

## Record-only for the first week

The operator's decision, verbatim:

> one week of harvested events compared against the failures I classified by hand here, before anything is
> forwarded. go-ahead -> touch the intelligence repository's own campaign enabling and improving the intelligence
> loop

For that week the harvester builds events and records them. It sends none to the ingress, so the corpus and every
report built from it are unaffected.

What is compared each night:

| Compared | Against |
|---|---|
| Failed pull-request runs found | Events built, plus a stated reason for each run with no event |
| The class each built event names | The hand classification of the same failures |
| Events built for the same failure by a pull-request run and by a nightly run | Whether they are one document (see Duplicates) |
| Infrastructure and policy failures | Whether the event labels them as such |

## Baseline

Aggregates only, from `Quantum-L9/Cursor-Governance`, 2026-12-15 to 2026-12-29. **One analyst read one log line
per failed job. This is a classification, not a root-cause analysis.** Counts marked "about" are that reading's
own estimate.

98 failed runs on the pull-request event:

| Workflow | Failed runs | Reading |
|---|---|---|
| Organization CI (Core) | 33 | About 15 real defects (4 import errors, 3 registry determinism, 8 assorted assertion failures); 4 a policy meta-test; 6 a CI-configuration policy refusal, all on one day; 3 test timeouts; 2 dependency pin drift; 1 budget ceiling; 2 secret scan; 1 CodeQL on changed lines |
| L9 Lint and Test | 26 | 13 policy meta-tests; about 12 real defects; 1 probable timeout flake |
| governance-self-check | 13 | Policy gates: 12 documentation obligations, 1 allowlist |
| L9 Release | 7 | Policy gate |
| Memory Cross-Repo Proof | 7 | 5 infrastructure (a bot run without a token or clone credential); 2 version drift |
| State Client Install Proof | 6 | Infrastructure |
| L9 Projection Bundle Verify | 3 | Policy or drift |
| Three other workflows | 1 each | Not classified here |

The Organization CI parts add up to 34 against 33 runs; the "about 15" carries the difference.

On the merge-group event, apart from the 98: 32 failed runs. Most were checkout network failures on one day; 3
were real test failures.

On this reading, about 27 of the 98 are defects in the change. The rest are policy gates, infrastructure, drift
and timeouts. That proportion is why labelling comes before forwarding.

## Duplicates

A harvested pull-request failure and the nightly's report of the same failure, for the same repository and
revision, must not count twice. **Today they would, unless the Resolver builds the same document for both.**

| What Intelligence does | Where |
|---|---|
| A corpus record is identified by producer, contract, event class, the producer's event id and the hash of the whole stored payload | [`identity.py`](../../../src/l9_debt_intelligence/ingestion/identity.py) lines 15-32; [`service.py`](../../../src/l9_debt_intelligence/ingestion/service.py) lines 193-200 |
| The failure fingerprint is one field in that payload. It is not the identity | Same |
| Only the build time, `occurred_at`, is kept out of the payload | [`resolver_feedback.py`](../../../src/l9_debt_intelligence/ingestion/resolver_feedback.py) line 99 |
| Two feedback records with one failure fingerprint in one repository are one recurrence row with two occurrences | [`learning.py`](../../../src/l9_debt_intelligence/ingestion/learning.py) lines 266-271; [`metrics.py`](../../../src/l9_debt_intelligence/analytics/metrics.py) lines 24-41 |

The Resolver's fixture carries hashes of the run's own identifiers. Two runs give different hashes, so two records.
[`test_pull_request_harvest_identity.py`](../../../tests/ingestion/test_pull_request_harvest_identity.py) asserts
exactly this, on this repository's fixture: one document delivered twice is one record; one fingerprint from two
runs is two records and two occurrences, with or without a shared event id.

Unknown from here: whether the Resolver derives its event id, or anything else in the document, from the run. The
record-only week answers it by comparing the two built documents.

## Switch-on evidence

Forwarding stays off until all of these are recorded:

1. Seven nightly records of the harvest.
2. Every failed pull-request run has a built event or a stated reason.
3. The classes agree with a hand classification of the same runs.
4. Duplicates collapse: the pull-request and nightly events for one failure are one corpus record. On the finding
   above this needs a change in what the producer builds, or a separately decided change to identity here. This
   record makes neither.
5. Infrastructure and policy failures are labelled, so the loop does not learn from them as defects.
6. The operator decides.

## Not changed

No ingestion behaviour, contract, schema, threshold or policy. No producer added or activated. The campaign's
standing decisions in the [README](README.md) hold.
