# ADR-INTEL-037: The feedback event carries its stage, and every existing figure counts the default branch only

- Status: Proposed (merging this record accepts it)
- Date: 2026-12-29
- Phase: INTEL-P1 (consumer view, learning observation), INTEL-P2 (carried), INTEL-P3 (counted)
- Decider: operator, 2026-12-29: "Build The fix is to carry the stage (pull request, merge queue, nightly) in the event and have the analytics count per stage. That is an addition to the event contract in the resolver and a matching change in the intelligence analytics. It is small, but it is a contract change, so I would not call it a quick fix or slip it in."
- Counterpart: `Quantum-L9/l9-ci-debt-resolver`, sole authority for `l9.intelligence-feedback-event/v1`, which adds the same optional property and emits it only on explicit opt-in
- Extends: [the pull-request failure harvest record](../../campaigns/ci-learning-consumption-closure-01/PR-FAILURE-HARVEST-2026-12-29.md)

## Context

Until now only failures in Core's two nightly workflows reach the corpus, as the Resolver's `l9.intelligence-feedback-event/v1`. A harvest of failed pull-request runs is starting, record-only for a week.

The corpus counts one event as one occurrence (`analytics/metrics.py` `occurrence_count`). Once pull-request failures are forwarded:

- **Push frequency becomes recurrence.** A pull request pushed five times with one failing test is five events and five occurrences. The baseline holds nightly failures only, so recurrence would rise and prevention would be ranked by how often somebody pushed.
- **Caught and escaped look the same.** A failure caught on the pull request and fixed, and one that reached the default branch and failed at night, are both "one occurrence". That is the most useful distinction the loop could learn, and nothing in the event states it.

[`test_pull_request_harvest_identity.py`](../../../tests/ingestion/test_pull_request_harvest_identity.py) already showed the count: one failure reported by a pull-request run and a nightly run is two records and two occurrences.

Three recorded identities constrain how the count may change:

- Stored learning observations are write-once per record (`ingestion/storage.py` `_write_once`). A redelivered event must derive the same bytes or the store raises.
- A snapshot binds the content hash of every partition, schema included (`snapshots/parquet.py` `partition_content_hash`).
- An analysis run is identified by its report hashes, and a candidate and a pack by their analysis run. [`test_frozen_lsp_pack_lineage.py`](../../../tests/compilation/test_frozen_lsp_pack_lineage.py) pins a snapshot, an analysis run, a compilation and a pack that `l9-ci-debt-lsp` records too.

## Decision

1. **One optional property.** The consumer view [`resolver-feedback.schema.json`](../../../schemas/intelligence/consumers/resolver-feedback.schema.json) admits a top-level `observed_stage`: `pull_request`, `merge_group`, `push`, `schedule` or `manual`. Absent means the producer did not state it. Any other value, a null or another type is refused, as a malformed `failure.mechanism` is. The contract version stays `l9.intelligence-feedback-event/v1`: the property is additive and optional, as FW-D8's and `subject_pseudonym` were. Nothing else in the view changes.
2. **Carried beside the recurrence key.** `ingestion/learning.py` copies the stage onto the learning observation. It is no part of `recurrence_fingerprint` or `occurrence_scope`: the same failure before merge and after is one kind of failure. An undeclared value that reaches the projector without the adapter gets no learning view; read as "not stated" it would count as a default-branch occurrence.
3. **Stated or absent, never null.** The observation carries `observed_stage` only when the event states it. In `analytics/models.py` the explicit unknown is `None`. An event that states no stage therefore derives the observation bytes it always derived.
4. **A sparse snapshot column.** `contracts/learning_columns.py` names `observed_stage` in `SPARSE_COLUMNS`, apart from the fixed `LEARNING_COLUMNS`. `snapshots/parquet.py` appends a sparse column to a partition only when one of its rows states it. A partition where none does keeps its schema, rows and content hash.
5. **Two groups.** `analytics/metrics.py`: pre-merge is `pull_request` and `merge_group`. Default-branch is `push`, `schedule`, `manual` and not stated. Not stated is default-branch because every observation before the property existed came from a nightly run or a scan of the default branch.
6. **Every existing figure counts the default branch only.** `recurrence_rows`, `cooccurrence_rows`, `effort_rows` and `effectiveness_rows` each drop pre-merge observations before counting anything. So do the limitations of those four reports and the manifest's `observation_count`. A kind of failure seen only before merge has no row in the recurrence report, and so no candidate.
7. **Pre-merge is counted beside them.** A fifth report, `stage-recurrence-report.json` ([`l9.stage-recurrence-report/v1`](../../../schemas/intelligence/stage-recurrence-report.schema.json)), has one row per recurrence fingerprint and event class over every observation:
   - `default_branch_occurrence_count`, which is the recurrence report's `occurrence_count` for that key;
   - `pre_merge_occurrence_count`, which is never part of it;
   - `stage_occurrence_counts` for the five stages and `not_stated`;
   - `stage_presence`: `pre_merge_only`, `default_branch_only` or `both`.

   The manifest gains `pre_merge_observation_count`.
8. **Written only when a stage is stated.** The fifth report, its entry in `report_hashes` and `pre_merge_observation_count` exist only for a snapshot in which at least one observation states a stage. `analytics/verify.py` requires the report exactly when the manifest hashes it.
9. **No version bump.** `l9.learning-observation/v1`, `l9.corpus-snapshot/v1`, `l9.analysis-manifest/v1` and the four report contracts keep their versions. Each gains only something optional, and every document valid before is valid after.

## The invariant

**No number that existed before this record changes when a pre-merge event arrives.** For a corpus in which no observation states a stage, which is every corpus so far, the stored observations, the snapshot identity, the four reports, their hashes and the analysis run identity are byte for byte what they were.

Where it is proven:

| Claim | Test |
|---|---|
| An event without a stage is the same record id, record bytes and observation bytes as on base `b134067` | [`test_resolver_feedback_observed_stage.py`](../../../tests/ingestion/test_resolver_feedback_observed_stage.py) `StorageTests` |
| A legacy corpus has the snapshot id, report hashes and analysis run id of base `b134067` | [`test_observed_stage.py`](../../../tests/analytics/test_observed_stage.py) `test_a_corpus_that_states_no_stage_is_identified_as_it_was` |
| Adding pull-request events leaves the rows and limitations of all four reports equal | same file, `test_pull_request_events_leave_every_existing_figure_as_it_was` |
| Compiled candidates are equal with and without pre-merge events | [`test_pre_merge_does_not_score.py`](../../../tests/compilation/test_pre_merge_does_not_score.py) |

## Consequences

- Recurrence, scope breadth, repair success and every candidate score keep meaning what they meant. Thresholds and weights are untouched. Candidates stay candidates; nothing is promoted or made blocking.
- The harvest's duplicate problem changes shape. A pull-request event and a nightly event for one failure are still two records, because identity includes the payload hash. With stages stated they are one default-branch occurrence and one pre-merge occurrence, not two occurrences.
- `stage_presence: both` is the escaped-failure signal. It says where a failure was observed, not in which order.
- An analysis of a snapshot that states a stage has five reports and a new identity. No such snapshot exists yet, so no recorded identity moves.
- Partitions of one snapshot can differ by one trailing column. The local DuckDB view already reads partitions by column name.

## Limits

- **Deployment.** Merging this changes nothing at `feedback.quantumaipartners.com`. An ingress older than this change does not refuse the property: the consumer view tolerates unknown top-level properties, so it admits the event, ignores the stage and counts a pull-request event as an ordinary occurrence (checked against the consumer view of base `b134067`, which admits a staged event and an undeclared value alike). So the Resolver emits `observed_stage` only on explicit opt-in, nothing publishes it yet, and no producer may emit it until a release containing this record is deployed there. That deployment and the switch are the operator's.
- **Not stated cannot be told apart.** A pre-merge failure delivered without a stage counts as default-branch. Forwarding a harvested pull-request event without its stage would bring back the inflation this record removes.
- **Pre-merge counts are raw.** `pre_merge_occurrence_count` is one per event, so it does rise with every push. It is reported, and nothing ranks or scores on it.
- **A census has no stage.** A finding bundle states none and counts as before.
- **Labelling is separate.** Whether a failure is a defect, a policy gate or infrastructure is not decided here. The harvest record's switch-on evidence still requires it.
- **The Resolver's side is not verified from here.** Whether it emits exactly these five values, and when, is the Resolver's to state. Every fixture under `tests/fixtures/producers/resolver-feedback-observed-stage/` is Intelligence-authored.

## Alternatives rejected

- **Add the counts to every recurrence row, or the column to every partition.** Every snapshot, analysis run, candidate and pack identity already recorded would change, the frozen pack's included.
- **Bump the snapshot and analytics contract versions.** Same re-identification, for a field no existing record has.
- **Collapse the pair at ingestion by failure fingerprint.** It changes record identity, and it discards where the failure was seen.
- **Count one occurrence per pull request.** The event carries no pull-request identity, and none is to be added: it would resolve to a repository.
- **Infer the stage from other fields.** The corpus forbids fabricated fields; a missing stage stays not stated.
