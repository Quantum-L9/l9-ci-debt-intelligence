"""INT-NFA-QUARANTINE-REDACT: a refused event leaves no copy of itself at rest.

NF-A (INT-LIVE-REPEAT, Intelligence #131): `_quarantine` stored the whole
refused event in `quarantine/qr_*.json` and copied its limitations verbatim
into the append-only ledger, so a secret that caused or rode along with the
refusal was retained. A quarantine now persists a redacted envelope only:

* the event id, kept only when it is well-formed and inspection-clean;
* the refusal reason and reason codes (finding kinds, never field paths or
  event-supplied text);
* a keyed digest of the refused body (HMAC-SHA256 under the existing
  `L9_INTELLIGENCE_PATH_KEY`, domain-separated).

Spec: docs/specs/INT-NFA-QUARANTINE-REDACT.md. Fixtures carry a placeholder; the
test substitutes a token-shaped value generated at runtime, never a literal.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import tempfile
import unittest
import unittest.mock
from pathlib import Path
from typing import Any

from l9_debt_intelligence.contracts.canonical import canonical_json
from l9_debt_intelligence.ingestion.normalization import normalize_event
from l9_debt_intelligence.ingestion.resolver_feedback import ResolverFeedbackAdapter
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.ingestion.verify import verify_store

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/producers/nfa-quarantine"
EVENT_SCHEMA = ROOT / "schemas/intelligence/corpus-event.schema.json"
REGISTRY = ROOT / ".l9/producer-compatibility.json"
VALID_FEEDBACK = ROOT / "tests/fixtures/producers/valid-resolver-feedback.json"

# Built at runtime, never a literal: no committed byte may match a secret
# scanner rule (S-NFA-ANS-1). The shape is what Intelligence's own redaction
# check recognises as a GitHub token; the value is random per run and is not a
# credential. Fixtures carry PLACEHOLDER and `_load` substitutes it.
TOKEN = "".join(("gh", "p_", secrets.token_hex(20)))
PLACEHOLDER = "__NFA_SYNTHETIC_TOKEN__"
EMAIL = "synthetic.person@example.invalid"
KEY = "k" * 48
KEY_VARIABLE = "L9_INTELLIGENCE_PATH_KEY"
DIGEST_DOMAIN = b"l9.quarantine-body/v1\0"

ENVELOPE_FIELDS = {
    "schema_version",
    "quarantine_id",
    "event_id",
    "event_hash",
    "producer_id",
    "event_class",
    "reason",
    "observed_at",
    "limitations",
}
REASON_CODES = {
    "sensitive-key",
    "sensitive-value",
    "absolute-path",
    "git-object-id",
    "cleartext-mechanism-owner",
    "cleartext-mechanism-evidence-ref",
    "limitations-withheld",
    "body-digest-ephemeral-key",
}

# What the store writes for VALID_FEEDBACK (an accepted event): record
# (length, sha256), and the ledger entry without its clock-derived fields.
#
# First captured at base 6120404. Re-recorded 2026-12-22 when the Resolver's
# build time (`occurred_at`) left the stored payload (ADR-INTEL-006, INTEL-P1):
# the record id, the payload content hash and the ledger's event hash moved
# and nothing else did. The 6120404 values were record id cr_2429d0ca...,
# record sha256 b42f5d3c... and ledger sha256 6b0041b8....
BASE_RECORD_ID = "cr_6c6a83c63d033eb5af3cf5f90c3b67800fe25cff6ff869ff25b8bf3b2ed9f706"
BASE_RECORD_BYTES = (
    602,
    "79f13a7d779be25327d4a5c83e67e79e0dcff870d828b275f3e80e83979629e6",
)
BASE_LEDGER_SHA256 = "8a7020f4404116c4271b941ddc789678a7d4252e67c16ee748787bf7f88e50ab"


def _load(name: str) -> dict[str, Any]:
    """A known-bad fixture as the envelope ingestion receives.

    `secret-payload` is a native Resolver feedback event (an active producer),
    so it reaches the redaction check; it is projected the way the CLI and the
    HTTP ingress project it. The other two are envelopes refused earlier.
    """
    text = (FIXTURES / name).read_text().replace(PLACEHOLDER, TOKEN)
    document: dict[str, Any] = json.loads(text)
    if document.get("schema_version") == "l9.intelligence-feedback-event/v1":
        return ResolverFeedbackAdapter().project(document)
    return document


def _keyed(body: dict[str, Any], key: str = KEY) -> str:
    return hmac.new(
        key.encode(), DIGEST_DOMAIN + canonical_json(body), hashlib.sha256
    ).hexdigest()


class QuarantineRedactionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._env = unittest.mock.patch.dict(os.environ, {KEY_VARIABLE: KEY})
        self._env.start()

    def tearDown(self) -> None:
        self._env.stop()
        self._tmp.cleanup()

    def service(self) -> IngestionService:
        return IngestionService(
            event_schema=EVENT_SCHEMA,
            compatibility_registry=REGISTRY,
            storage_root=self.root,
        )

    def stored_bytes(self) -> bytes:
        return b"\n".join(
            path.read_bytes() for path in sorted(self.root.rglob("*")) if path.is_file()
        )

    def ledger(self) -> list[dict[str, Any]]:
        return [
            json.loads(line)
            for line in (self.root / "ledger/events.jsonl").read_text().splitlines()
            if line.strip()
        ]

    def quarantine_records(self) -> list[dict[str, Any]]:
        return [
            json.loads(path.read_text())
            for path in sorted((self.root / "quarantine").glob("qr_*.json"))
        ]

    # -- no copy of the secret anywhere under the storage root ----------------

    def test_no_refused_value_reaches_any_stored_byte(self) -> None:
        for name in (
            "secret-payload.known-bad.json",
            "secret-producer-id.known-bad.json",
            "malformed-secret.known-bad.json",
        ):
            with self.subTest(fixture=name):
                result = self.service().ingest(_load(name))
                self.assertEqual("quarantined", result.status)
                stored = self.stored_bytes()
                self.assertNotIn(TOKEN.encode(), stored)
                self.assertNotIn(EMAIL.encode(), stored)
                self.assertNotIn(b"token=", stored)
                self.assertNotIn(b"Bearer", stored)

    # -- the envelope ----------------------------------------------------------

    def test_envelope_is_id_reason_codes_and_keyed_digest_only(self) -> None:
        event = _load("secret-payload.known-bad.json")
        result = self.service().ingest(event)
        (record,) = self.quarantine_records()
        self.assertEqual(ENVELOPE_FIELDS, set(record))
        self.assertNotIn("event", record)
        self.assertEqual("feedback_event_" + "9" * 64, record["event_id"])
        self.assertEqual("sensitive_content", record["reason"])
        self.assertEqual("redacted", record["producer_id"])
        self.assertEqual("redacted", record["event_class"])
        self.assertEqual(_keyed(normalize_event(event)), record["event_hash"])
        self.assertEqual(result.event_hash, record["event_hash"])
        self.assertEqual(result.quarantine_id, record["quarantine_id"])
        self.assertLessEqual(set(record["limitations"]), REASON_CODES)
        self.assertIn("sensitive-value", record["limitations"])
        self.assertIn("limitations-withheld", record["limitations"])

    def test_a_malformed_or_secret_event_id_is_not_kept(self) -> None:
        result = self.service().ingest(_load("malformed-secret.known-bad.json"))
        (record,) = self.quarantine_records()
        self.assertEqual("invalid_schema", record["reason"])
        self.assertEqual("redacted", record["event_id"])
        self.assertEqual("redacted", result.event_id)

    def test_the_digest_is_keyed_not_a_plain_hash(self) -> None:
        event = _load("secret-payload.known-bad.json")
        result = self.service().ingest(event)
        plain = hashlib.sha256(canonical_json(normalize_event(event))).hexdigest()
        self.assertNotEqual(plain, result.event_hash)
        self.assertNotEqual(_keyed(normalize_event(event), "x" * 48), result.event_hash)

    def test_the_digest_is_deterministic_under_one_key(self) -> None:
        """Two fresh stores, one key: the same refusal gets the same identity."""
        event = _load("secret-payload.known-bad.json")
        first = self.service().ingest(event)
        with tempfile.TemporaryDirectory() as other:
            second = IngestionService(
                event_schema=EVENT_SCHEMA,
                compatibility_registry=REGISTRY,
                storage_root=Path(other),
            ).ingest(event)
        self.assertEqual(first.event_hash, second.event_hash)
        self.assertEqual(first.quarantine_id, second.quarantine_id)

    def test_without_a_key_the_digest_is_still_keyed_and_says_so(self) -> None:
        with unittest.mock.patch.dict(os.environ, {KEY_VARIABLE: ""}):
            event = _load("secret-payload.known-bad.json")
            result = self.service().ingest(event)
        (record,) = self.quarantine_records()
        plain = hashlib.sha256(canonical_json(normalize_event(event))).hexdigest()
        self.assertNotEqual(plain, record["event_hash"])
        self.assertIn("body-digest-ephemeral-key", record["limitations"])
        self.assertNotIn(TOKEN.encode(), self.stored_bytes())
        self.assertEqual("quarantined", result.status)

    # -- the ledger ------------------------------------------------------------

    def test_ledger_never_carries_refused_limitations_text(self) -> None:
        result = self.service().ingest(_load("secret-payload.known-bad.json"))
        (entry,) = [e for e in self.ledger() if e["event_hash"] == result.event_hash]
        self.assertEqual("quarantined", entry["disposition"])
        self.assertEqual("sensitive_content", entry["quarantine_reason"])
        self.assertLessEqual(set(entry["limitations"]), REASON_CODES)
        self.assertEqual("redacted", entry["producer_id"])
        self.assertEqual("redacted", entry["event_class"])

    def test_ledger_stays_append_only(self) -> None:
        adapter = ResolverFeedbackAdapter()
        service = self.service()
        service.ingest(adapter.project(json.loads(VALID_FEEDBACK.read_text())))
        before = (self.root / "ledger/events.jsonl").read_bytes()
        service.ingest(_load("secret-payload.known-bad.json"))
        after = (self.root / "ledger/events.jsonl").read_bytes()
        self.assertTrue(after.startswith(before))
        self.assertEqual(2, len(self.ledger()))
        self.assertEqual("valid", verify_store(self.root)["status"])

    # -- accepted events are untouched ----------------------------------------

    def test_accepted_event_stores_base_bytes(self) -> None:
        result = self.service().ingest(
            ResolverFeedbackAdapter().project(json.loads(VALID_FEEDBACK.read_text()))
        )
        self.assertEqual("accepted", result.status)
        self.assertEqual(BASE_RECORD_ID, result.record_id)
        record = (self.root / "records" / f"{result.record_id}.json").read_bytes()
        self.assertEqual(
            BASE_RECORD_BYTES, (len(record), hashlib.sha256(record).hexdigest())
        )
        (entry,) = self.ledger()
        entry.pop("observed_at")
        entry.pop("observation_id")
        self.assertEqual(
            BASE_LEDGER_SHA256,
            hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest(),
        )


if __name__ == "__main__":
    unittest.main()
