Brief-SHA256: 79a870ae8fb658ec57c65e3de6310c26f84379cfa84dd1e4051b11de7f1c7bfe

# INT-NFA-QUARANTINE-REDACT — a refused event leaves no copy of itself at rest

Campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE v4, amendment A3. CTO ledger
CI-CONSTELLATION-V4-A3-INTELLIGENCE. Authority: master ruling FW-M8
(2026-12-09 03:18Z). This fixes defect NF-A, found in INT-LIVE-REPEAT
(Intelligence #131).

## Defect

At base `6120404d`, `IngestionService._quarantine` in
`src/l9_debt_intelligence/ingestion/service.py` wrote the following.

**`quarantine/qr_*.json`:**

- the **whole refused event** (`"event": event`);
- its `producer_id`, `event_class` and `event_id` as the event supplied them;
- every limitation verbatim.

**Append-only `ledger/events.jsonl`:** the same `producer_id`, `event_class`,
`event_id` and verbatim limitations.

A secret that caused the refusal, or rode along with it, was therefore kept at
rest in two places. The red-before run shows each case at base:

| Case | Where the synthetic token was stored at base |
|---|---|
| a token in `extra.token` and in the event's own `limitations` (Resolver feedback, refused `sensitive_content`) | the quarantine record's `event` body, and the ledger line, as `limitations: ["token=<the token>", …]` |
| a token as `producer_id` (refused `unknown_producer`) | the ledger's `producer_id` and `limitations: ["unknown producer: <the token>"]`, and the quarantine record |
| a token inside a non-well-formed `event_id` (refused `invalid_schema`) | the ledger's `event_id`, and the validator message copied into `limitations` |

## Required behaviour

A quarantine persists a **redacted envelope** only. The quarantine record and
the ledger entry share these fields:

| Field | Value |
|---|---|
| `event_id` | the event's id only when it fully matches the corpus id pattern `[A-Za-z0-9][A-Za-z0-9._:-]{0,255}` **and** redaction inspection (`inspect_value`) finds nothing in it; otherwise `"redacted"` |
| `event_hash` | a **keyed digest** of the refused body: HMAC-SHA256 over `b"l9.quarantine-body/v1\0" + canonical_json(body)` |
| `quarantine_id`, `observation_id` | derived from that keyed digest |
| `producer_id`, `event_class` | the literal `"redacted"`. They are event-supplied text, and the envelope carries nothing else from the event |
| `reason` / `quarantine_reason` | the refusal reason, as before |
| `limitations` | **codes only**, listed below |

The codes in `limitations` are:

- the finding kinds `redaction.py` produces: `sensitive-key`, `sensitive-value`,
  `absolute-path`, `git-object-id`, `cleartext-mechanism-owner` and
  `cleartext-mechanism-evidence-ref`, **without** their field paths;
- `limitations-withheld`, when any other limitation was dropped;
- `body-digest-ephemeral-key`, when no key was configured.

Field paths are dropped because a path is built from the event's own keys.

The quarantine record no longer has an `event` field. Both schemas
(`quarantine-record.schema.json`, `ingestion-ledger-entry.schema.json`) are
unchanged: `event` was already optional, and every value above satisfies them.

The `IngestionResult` returned to the caller carries the same `event_id`,
`event_hash` and `quarantine_id` as the stored envelope, so a ledger entry is
still found by `event_hash == result.event_hash`. The FW-D8 tests in #129
depend on this. The result's `limitations` stay as before: they go back to the
producer that sent them and are not stored.

## Key choice

The digest key is the existing **`L9_INTELLIGENCE_PATH_KEY`**. No new secret
name is introduced.

- **Why a key at all:** a plain SHA-256 of the body lets anyone who can guess
  the body, or a low-entropy part of it, confirm the guess against the stored
  digest. A keyed digest can only be checked by a key holder.
- **Why this key:** Intelligence alone holds it. The only other existing
  Intelligence key is the repository-pseudonym one. FW-D20 requires that one
  to equal Core's feedback pseudonym key, so producers hold it too, and a
  producer could then confirm a body against a stored digest.
- **Domain separation:** the `l9.quarantine-body/v1\0` prefix keeps a
  quarantine digest from ever equalling a path token made with the same key.
- **No key configured:** some callers construct `IngestionService` without
  this key, for example `ingest-event` and `serve-feedback-ingress`.
  `_quarantine` then uses a per-process random key and adds
  `body-digest-ephemeral-key`. The digest stays non-confirmable, but it joins
  nothing across process restarts. It never falls back to a plain hash.
- **Where the key is read:** inside `_quarantine`'s helper, at each refusal.
  `cli.py` and the service constructor are outside this lane's write paths.

## Unchanged

- **Accepted and duplicate events:** same code path, same record bytes and
  same ledger entries. The resolver-feedback fixture's record
  `cr_2429d0ca…3f009` is 602 bytes with sha256 `b42f5d3c…8d0db`. Its ledger
  entry, excluding `observed_at` and `observation_id`, has sha256
  `6b0041b8…cf32`. Both are pinned in the test.
- **The ledger stays append-only:** an entry is appended per refusal, and none
  is rewritten or removed. The test checks that earlier bytes are a prefix of
  later ones, and that `verify_store` stays valid.
- **The ingestion paths into `_quarantine`:** malformed, invalid schema,
  validation, redaction and fingerprint collision. Its call sites are
  untouched.

## Acceptance

Tests: `tests/ingestion/test_quarantine_redaction.py`. Fixtures:
`tests/fixtures/producers/nfa-quarantine/`.

The fixtures carry the placeholder `__NFA_SYNTHETIC_TOKEN__`. At runtime the
test substitutes a GitHub-token-shaped value built from parts plus
`secrets.token_hex(20)`. Intelligence's redaction check recognises that shape;
it is random per run and is not a credential. No committed byte holds a
token-shaped literal, so no secret-scanner rule can match the change
(S-NFA-ANS-1).

| # | Criterion | Base `6120404` | After |
|---|---|---|---|
| A1 | No refused value (token, email, `token=`, `Bearer`) in any byte under the storage root, for three fixtures covering the redaction, validation and schema paths | FAIL | PASS |
| A2 | The envelope is exactly the nine fields above, with no `event`, `producer_id`/`event_class` = `redacted`, the keyed digest and codes only | FAIL | PASS |
| A3 | A malformed or secret-bearing event id is `redacted` | FAIL | PASS |
| A4 | The digest is keyed: not the plain hash, and not the digest under another key | FAIL | PASS |
| A5 | Without a key, the digest is still keyed and says so | FAIL | PASS |
| A6 | The ledger never carries refused limitations text | FAIL | PASS |
| A7 | The ledger is append-only, and `verify_store` is valid | PASS | PASS |
| A8 | Accepted event record and ledger bytes equal base | PASS | PASS |
| A9 | Same key gives the same envelope identity across fresh stores | PASS | PASS |

All existing ingestion, historical, contract, architecture and effectiveness
tests pass unchanged, including #129's FW-D8 tests.

## Residual

- **Hosted content already quarantined** before this change still holds raw
  events and limitations on the ingress host. Reading or rewriting it is the
  operator's C1 item (FW-D12, FW-M8). This lane did not touch it.
- **Finding NF-A2: re-quarantine is not idempotent.** This is pre-existing,
  unchanged here, and outside this lane's spec (S-NFA-ANS-1). A second delivery
  of the same refused event raises `StorageError: immutable object collision`,
  because the quarantine record embeds `observed_at` and is write-once. The
  HTTP ingress then answers 503, which producers treat as retryable, so they
  retry indefinitely. No test in this lane depends on it. A fix needs its own
  lane: the CTO assigns it.
- **The returned result still echoes the caller's own limitations.** The CLI
  `--output` file is the caller's choice, not the corpus store.
