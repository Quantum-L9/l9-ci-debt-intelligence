# ADR-INTEL-036: Outcomes are materialized while the ingress holds the event

- Status: Proposed (merging this record accepts it)
- Date: 2026-12-25
- Phase: INTEL-P6
- Authority: founder mission L9-CI-LEARNING-CONSUMPTION-CLOSURE-01, section 7: "If existing mechanisms can satisfy the requirement within current authority, connect them to the existing materialization command."
- Standing constraint: founder, 2026-12-24: "Report event retention as still missing; don't build a store."
- Counterpart: l9-deploy, which supplies the two roots on the ingest host

## Context

`materialize-outcomes` needs the delivered LSP documents and the assembled pack. ADR-INTEL-035 left both missing in production:

- **The document.** The corpus keeps a content hash of each event. The LSP deletes its copy when a batch is acknowledged (`TelemetrySpool.acknowledge`). No later job can be given the document again. The learning view of an LSP event is record-local and names no rule or pack.
- **The pack.** `defense-pack.json` is inside every signed release archive (`defense-v*`). Nothing put it on the ingest host.

So eleven real editor events reached the corpus by 2026-12-25 and none became an outcome.

The ingress itself holds the full document for the length of one request, after the corpus has committed it. Learning observations are derived at that same moment, for the same reason.

## Decision

1. **Same materializer, second caller.** `serve-feedback-ingress` takes `--outcomes-root` and `--pack-catalog`, both or neither. With both, each LSP event the corpus accepted, or already held, goes through the existing `OutcomeMaterializer` before the request is answered. Eligibility, refusals, outcome classes, identity and storage are unchanged.
2. **No event is kept.** The document leaves with the request. The only thing written is the scalar `l9.effectiveness-outcome/v1` record in the existing `OutcomeStore`. This is not event retention, and event retention is still missing.
3. **An outage keeps the batch with its producer.** When the catalog cannot be read or the store cannot be written, the ingress answers 503. The LSP keeps the batch in its spool and retries. The corpus then answers `duplicate`, and the outcome is written once. The 503 outranks a rejected line, because a 422 makes the LSP dead-letter the whole batch, good events included.
4. **Refusals are visible.** The batch response and one stderr line per batch carry counts and refusal reasons. Neither carries an event or an identifier.
5. **The catalog is read per batch.** It is one directory per published pack. A pack added to the host counts from the next batch, with no restart. Pack ids are recomputed as before. Checking the release signature belongs to whoever fills the directory.
6. **Dependency direction.** The sink is injected by the CLI. `ingestion` imports nothing from `effectiveness`.

## Limits

- Events delivered before this ran are not recoverable. Nothing reconstructs them.
- An event that names a pack the host does not have yet is refused as `unknown_pack`, and is not retried. A pack published after the night's ingest is on the host from the next one, so its first hours of events can be refused. The count is reported.
- A later correction or retraction of a corpus record does not remove an outcome already written.
- No rebuild from the corpus is possible. `materialize-outcomes` stays the way to replay documents someone still has.
- `prevention_ratio` in an effectiveness report is prevented over evaluated, so findings that were only shown make it 0.0. That is not a measured failure to prevent. `false_positive_ratio` stays null until somebody gives a verdict.

## Alternatives rejected

- **Keep the delivered batches and run the command nightly.** That is an event store, which the founder refused.
- **Add rule and pack to the learning observation.** It changes the snapshot that scoring reads.
- **Answer 2xx and count the failure.** The producer would delete the only copy.
