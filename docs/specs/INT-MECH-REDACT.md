Brief-SHA256: 8eda5716dfabdbc44cdc722f97c63bdac14963a1c6b9ba639f0d48825250ab8c

# INT-MECH-REDACT — redact `failure.mechanism` identifiers at ingestion

Campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE v4, amendment A3. CTO ledger
CI-CONSTELLATION-V4-A3-INTELLIGENCE.

Authority: master ruling FW-M4 (2026-12-09 00:59Z), option A. Intelligence adds
defence-in-depth redaction of `failure.mechanism.owner` and
`failure.mechanism.evidence_ref`. The producer side is CTO-RESOLVER's
RES-MECH-PSEUDONYM. Both gate FW-D8 emission enablement.

## Problem

Resolver #93 added an optional `failure.mechanism` object with three fields:
`class`, `owner` and `evidence_ref`. It is defined in
`schemas/resolver/intelligence-feedback-event.schema.json` at Resolver
`989def3`. The Resolver's fixture
`tests/fixtures/contracts/feedback-event-mechanism.valid.json` puts two
cleartext values beside `repository_pseudonym`:

- `owner: "Quantum-L9/l9-ci-core"`;
- `evidence_ref: "run:47301120016/job:144932703045#L3433"`.

A repository name, or a run id that resolves to a repository, undoes the
pseudonym.

At base `31a8da7`:

- `ResolverFeedbackAdapter.project` carries the producer document whole into
  `payload`;
- `assess_redaction` raises no finding on either value;
- the event is **accepted** and a corpus record is written.

## Decision: flag, not pseudonymise

The check refuses these values on the existing redaction-finding path:
`assess_redaction` returns `sensitive_content` and the service quarantines the
event. It does not rewrite them. Reasons:

1. **ADR-INTEL-008.** "The ingestion service does not fabricate redacted
   replacements." Pseudonymising at ingestion would be exactly such a
   replacement.
2. **Lineage.** The envelope binds `lineage.producer_event_hash` to the
   producer document, and the corpus record id covers the payload hash. A
   rewritten payload would no longer be the document the producer sent, and
   the binding would have to be relaxed.
3. **Key ownership.** The repository pseudonym is the Resolver's HMAC under
   the Resolver's key (`feedback/identity.py`). Intelligence holds no such key.
   Pseudonymising consistently with `repository_pseudonym` is therefore
   possible only on the producer side, which is RES-MECH-PSEUDONYM.
4. **Scope.** `redaction.py` only assesses. A transform would need
   `service.py`, which is outside this lane.

This makes ingestion the backstop. The producer pseudonymises; Intelligence
refuses anything that arrives in the clear.

## Admitted forms (allowlist)

| Field | Admitted when the value is | Finding otherwise |
|---|---|---|
| `owner` | `null`, or exactly `repository_<64 lowercase hex>` (the Resolver's HMAC pseudonym form) | `cleartext-mechanism-owner:payload.failure.mechanism.owner` |
| `evidence_ref` | `null`, or exactly a 64-lowercase-hex digest, optionally prefixed `<lowercase word>_` (the Resolver's `stable_hash` and `*_id_hash` form) | `cleartext-mechanism-evidence-ref:payload.failure.mechanism.evidence_ref` |

Why an allowlist and not a denylist:

- `owner` may be "the repository or team". Any free-text owner can name a
  repository, and a team name is also an identifier.
- A run id can be spelled many ways: `run:N`, a bare N, an actions URL, or an
  integer.

A denylist would miss spellings; an allowlist cannot. Under the allowlist:

- a team name is flagged;
- a `#L3433` line anchor is flagged;
- a non-string value (an integer run id) is flagged.

A finding names the field and never echoes its value. Limitations are copied
into the ingestion ledger (`ledger/events.jsonl`), so echoing the value would
store the very cleartext the check refuses.

Interface note: the admitted forms are the interface RES-MECH-PSEUDONYM must
emit. They were chosen to match forms the Resolver already produces. They are
raised to the CTO as a cross-lane question; if the ruling changes them, only
`MECHANISM_OWNER` and `MECHANISM_EVIDENCE_REF` move.

## Scope of the change

- `src/l9_debt_intelligence/ingestion/redaction.py`:
  - new `inspect_mechanism(event)`, which reads only
    `payload.failure.mechanism`;
  - `assess_redaction` adds its findings to the existing set.
- Nothing else changes:
  - events without `failure.mechanism`;
  - a mechanism that is not an object;
  - `owner` / `evidence_ref` keys anywhere else;
  - every other field;
  - the generic patterns.

## Acceptance

| # | Case | Base `31a8da7` | After |
|---|---|---|---|
| A1 | `owner-cleartext.known-bad.json` (`owner` = `Quantum-L9/l9-ci-core`) | accepted, record written (red) | quarantined; no record; cleartext in no admitted corpus file |
| A2 | `evidence-ref-run-id.known-bad.json` (`evidence_ref` = `run:47301120016/job:…`) | accepted, record written (red) | quarantined; no record; run and job ids in no admitted corpus file |
| A3 | Event without `failure.mechanism` (`tests/fixtures/producers/valid-resolver-feedback.json`) | record and observations bytes captured | byte-identical: record `cr_2429d0ca…3f009` is 602 bytes with sha256 `b42f5d3c…8d0db`; its observations file is 746 bytes with sha256 `b1d08ab3…ed794` |
| A4 | `pseudonymised.known-good.json`, and null `owner` / `evidence_ref` | accepted | accepted |
| A5 | Existing redaction tests | pass | pass, unchanged |

"Admitted corpus file" means anything in the store other than `quarantine/`:
records, observations, indexes and the ledger.

The tests are in `tests/ingestion/test_mechanism_redaction.py`. The fixtures
are in `tests/fixtures/producers/mech-redact/`.

The base bytes for A3 are pinned in the test as a byte length plus sha256 for
each file. They were captured by ingesting the fixture through
`IngestionService` at `31a8da7`. They are not kept as fixture files because
Organization CI's Biome check would reformat a changed `.json` file and so
destroy the very bytes it pins.

## Residual

- **Quarantine retains the refused event whole** (NF-A, reported in
  INT-LIVE-REPEAT, Intelligence #131). A refused event's cleartext `owner` or
  `evidence_ref` therefore sits in `quarantine/qr_*.json`. That is the
  quarantine store's pre-existing behaviour, outside this lane, and the tests
  exclude it explicitly. Fixing it is a separate assignment.
- **Producer side:** RES-MECH-PSEUDONYM (CTO-RESOLVER). Until it lands, every
  mechanism-bearing event with a cleartext owner or reference is quarantined
  rather than admitted. That is consistent with FW-D8: emission stays off.
- This check is a floor, like the git-object-id rule: it guards these two
  fields. It does not prove that the rest of the payload is pseudonymous.
