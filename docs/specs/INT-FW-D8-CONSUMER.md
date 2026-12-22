# INT-FW-D8-CONSUMER — Intelligence consumer for the Resolver's FW-D8 additions

Brief-SHA256: af9b5e072ceb1017cf24c17018f30ed2270929be73c249f30f4579ed5c42f718

Campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE v4, amendment A3. Operator
decision INTEL-FW-D8 (consumer first): Intelligence qualifies both
representations and lands a compatible consumer before the Resolver enables
emission. Base: Intelligence `main` `31a8da7`. Producer reference:
`Quantum-L9/l9-ci-debt-resolver` `main` `989def385b1a49e450163bec87627a2c962ea705`
(PRs #93, #95, #97), read-only.

## The three additions and what Intelligence does with each

| Addition (Resolver) | Consumer view | Corpus event (`l9.corpus-event/v1`) | Learning projection |
|---|---|---|---|
| `failure.mechanism` {class, owner, evidence_ref} | Declared when present: object, `class` a lowercase token, `owner` and `evidence_ref` string-or-null, all three required. Absent stays valid. Extra properties tolerated. | Carried verbatim in `payload`. Reaches `lineage` only through `producer_event_hash`; no new lineage field. | Not read. Recurrence stays keyed on `failure.fingerprint`. |
| category `code_scanning_ratchet` | Free string, unchanged (`failure.category` was never an enum here). | Carried verbatim in `payload.failure.category`; never coerced. | Not read (base never read category). |
| limitation `no SDK evidence: subject_unbound` | Free string, unchanged. | Carried in envelope `limitations` and `payload.limitations`; stored in the corpus record's `limitations` and the ledger entry's `limitations`. | Not read. |

## Decisions (lane-local, recorded here)

1. **Declare `failure.mechanism`, do not leave it to `additionalProperties`.**
   The consumer view asserts constraints "only where a value is read or
   carried into lineage". `mechanism` is carried: the whole producer document
   is the corpus payload and is hashed into `lineage.producer_event_hash`. At
   base, a malformed mechanism (a string, a null, an array, a missing or
   non-token class) was admitted and stored silently. The view now refuses it
   with `ResolverFeedbackError` (HTTP 422 at the ingress), and an event
   without `mechanism` is unaffected.
2. **Tolerate additive properties inside `mechanism`.** The Resolver closes the
   object and refuses `feedback-event-mechanism-unknown-property.invalid.json`
   before emission. Intelligence is a consumer subset, not a second authority
   (L9-OWNER-001): its view permits additive properties at every level so a
   producer extension never breaks ingestion. That fixture is therefore
   admitted here, by design, and the extra property is carried, never read.
   Enforcing the producer's closure stays the producer's job.
3. **No mechanism field in lineage, and no mechanism in learning.** `lineage`
   is Intelligence's `l9.corpus-event/v1` contract (`producer_event_hash`,
   `parent_event_ids`); adding a field would change that contract for one
   producer. `producer_event_hash` already binds the mechanism exactly: the
   hash changes when the mechanism changes (tested). FW-D8 separates the gate
   mechanism from root cause, findings and remediation owner, so using it as a
   recurrence key would conflate exactly what FW-D8 keeps apart; the learning
   recurrence fingerprint is identical with and without it (tested). Whether
   any learning metric should read it is a later, separate decision.
4. **Category and limitations need no code change.** Both were free strings in
   the view and carried whole; the qualification tests pin that they stay
   carried, not coerced.
5. **No change to `resolver_feedback.py`, `learning.py` or
   `.l9/producer-compatibility.json`.** The adapter already carries the
   document whole; the producer contract identifier is unchanged
   (`l9.intelligence-feedback-event/v1`), so no registry note is needed.

## Fixtures

- `tests/fixtures/producers/resolver-feedback-fw-d8/resolver-989def3/` — the
  Resolver's six `tests/fixtures/contracts/feedback-event-mechanism*.json`.
  `PROVENANCE.json` records source repository, path, revision and the sha256
  of the Resolver's exact bytes. On disk they are those bytes, unformatted
  (auditor criterion at `f032f3e`, commit `52b90c0`). Keeping Biome green on
  them needs an appended `files.includes` exclude in `biome.json`, the route
  `CONTRIBUTING.md` sanctions; that file is outside this lane's write scope
  and is a pending CTO-QUESTION. The tests check each file's on-disk sha256
  and also re-derive the bytes with the Resolver's encoding
  (`json.dumps(document, indent=2, sort_keys=True) + "\n"`). The test
  module's docstring still says the files are Biome-formatted; it is
  auditor-co-owned and not edited here.
- Intelligence-authored positives (derived from the Resolver's
  `feedback-event-mechanism.valid.json` with a distinct deterministic event id;
  the Resolver ships no event fixture for these two additions):
  `code-scanning-ratchet.valid.json`, `subject-unbound.valid.json`,
  `all-additions.valid.json`.
- Intelligence-authored negative controls: `mechanism-array`,
  `mechanism-null`, `mechanism-class-not-token`, `mechanism-missing-owner`
  (`.invalid.json`), all expected `reject`.
- `valid-resolver-feedback.base-31a8da7.corpus-record.json` — the corpus
  record base `main` `31a8da7` wrote for the existing
  `valid-resolver-feedback.json`, captured before this change. Biome-formatted
  on disk; the store writes `canonical_json(record) + "\n"`, so the test
  re-derives those bytes and pins them to the captured sha256
  `b42f5d3c4d62959c8c4f3f5df54efea2d3ca38880851e712e48702578ed8d0db`.
  Amended 2026-12-22: the Resolver's build time (`occurred_at`) left the stored
  payload, so the record id and the payload content hash moved. The capture is
  kept as it was; the test now expects it with exactly those two fields set to
  `CURRENT_RECORD_ID` and `CURRENT_CONTENT_HASH`.

Expected consumer verdicts are the `CONSUMER_VERDICTS` table in
`tests/ingestion/test_resolver_feedback_fw_d8.py`; every fixture has one.

## Acceptance

- An event without the three additions is admitted, projected and stored
  exactly as at base: the stored record is byte-identical to the captured base
  record (since 2026-12-22, but for the record id and the payload content
  hash; see Fixtures).
- The Resolver's `feedback-event-mechanism.valid.json` (bytes from `989def3`)
  is admitted by the consumer view and the projection, and the mechanism is
  bound into lineage only via `producer_event_hash`. **Superseded at ingestion
  by FW-M4 (see below):** because its `owner` and `evidence_ref` are
  cleartext, the event is quarantined, not stored.
- An event classified `code_scanning_ratchet` is admitted and its category is
  carried, not coerced.
- An event whose limitations contain `no SDK evidence: subject_unbound` is
  admitted and the reason is preserved in envelope, record and ledger.
- `l9-intelligence serve-feedback-ingress` on 127.0.0.1 with a throwaway token
  admits the old event and every non-identifying new representation (201), each is read back
  from the storage root (ledger and record) and `verify-store` reports
  `valid`; a malformed mechanism is refused (422) and nothing is stored.
- A local instance proves the consumer only. It never closes hosted
  persistence (FW-D1).

## FW-M4 re-qualification (INTEL-129-FWM4)

Master ruling FW-M4 supersedes the criterion "an event carrying
failure.mechanism ... is admitted" (coordinator rulings S-129-ANS-3 and
S-129-REM-3). #132 (INT-MECH-REDACT, merged as `d298b6f`) makes ingestion
refuse a cleartext `failure.mechanism.owner` or `evidence_ref`: only `null`,
`repository_<64 hex>` (owner) or an optional `<word>_` + 64-hex digest
(evidence_ref) are admitted. #129 merges `main` (`8e9d309`) and is
re-qualified against it:

| Fixture | Consumer view | Ingestion |
|---|---|---|
| Resolver `feedback-event-mechanism.valid.json` (owner `Quantum-L9/l9-ci-core`, run id) | admitted | **quarantined**, `sensitive_content`, findings `cleartext-mechanism-owner:…` and `cleartext-mechanism-evidence-ref:…`; no record; the ledger carries neither value |
| Resolver `feedback-event-mechanism-unknown-owner.valid.json` (`owner`, `evidence_ref` null) | admitted | accepted, mechanism carried |
| `all-additions.valid.json` (now pseudonymised: `repository_<hex>`, `evidence_<hex>`) | admitted | accepted, mechanism carried |
| Old event, `code-scanning-ratchet`, `subject-unbound` (no mechanism) | admitted | accepted, unchanged |

`all-additions.valid.json` is Intelligence-authored; its mechanism was
switched from the Resolver's cleartext values to pseudonym/digest forms so it
qualifies the "all additions together" case under FW-M4. The verbatim-bytes
auditor criterion is untouched. Tests pinning the table above (ingestion and
the local ingress: cleartext 422 quarantined, non-identifying 201 and read
back, `verify-store` valid) are written and pass locally, but a new test module
is outside this PR's publication footprint (ADR-0052), so where they land is
routed to the coordinator.

Open: `test_resolver_feedback_fw_d8.py` still lists the Resolver's cleartext
fixture among the events expected to be accepted (`NEW_REPRESENTATIONS`,
used by `StorageTests` and `LocalIngressTests`). That module is
auditor-co-owned and the builder may not edit it; aligning those two
expectations with FW-M4 is routed to the coordinator.

## Witnesses

- Known-bad (before the schema change, at `31a8da7`): 8 failed, 13 passed —
  all seven `reject` verdicts were admitted, and the local ingress answered
  201 and stored the `mechanism: "code_scanning_ratchet"` string event. Every
  positive representation was already admitted and carried.
- Known-good (after): 14 passed, 30 subtests passed.

## Residual (BLOCKED)

- **Hosted ingress deploy** (`feedback.quantumaipartners.com`, C1) of this
  consumer: BLOCKED. Prerequisite: this PR merged to `main` and the hosted
  ingress redeployed from that revision on C1, then an I-READBACK of an old
  and a new event from the hosted store. Owner: operator / C1 host owner
  (INTEL-FW-D12: no agent SSH, docker or git on C1). Nothing here claims
  hosted persistence.
- **Resolver emission enablement**: out of scope (Resolver-owned, after this
  consumer lands and the hosted deploy above is done).
