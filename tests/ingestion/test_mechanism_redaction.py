"""INT-MECH-REDACT: cleartext in `failure.mechanism` never reaches the corpus.

The Resolver's optional `failure.mechanism` object (Resolver #93) carries
`owner` and `evidence_ref` beside `repository_pseudonym`. A cleartext
repository name in `owner`, or a run/job id in `evidence_ref`, undoes the
pseudonym, so ingestion refuses either: the event is quarantined on the
existing redaction-finding path and no corpus record is written for it.

Admitted forms (anything else is a finding):

* `owner`: null, or `repository_<64 hex>` (the Resolver's own HMAC pseudonym);
* `evidence_ref`: null, or a sha256 digest optionally prefixed `<word>_`.

Spec: docs/specs/INT-MECH-REDACT.md.
"""

from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from l9_debt_intelligence.ingestion.redaction import assess_redaction
from l9_debt_intelligence.ingestion.resolver_feedback import ResolverFeedbackAdapter
from l9_debt_intelligence.ingestion.service import IngestionService

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/producers/mech-redact"
VALID = ROOT / "tests/fixtures/producers/valid-resolver-feedback.json"
EVENT_SCHEMA = ROOT / "schemas/intelligence/corpus-event.schema.json"
REGISTRY = ROOT / ".l9/producer-compatibility.json"

OWNER_FINDING = "cleartext-mechanism-owner:payload.failure.mechanism.owner"
REF_FINDING = "cleartext-mechanism-evidence-ref:payload.failure.mechanism.evidence_ref"
PSEUDONYM = "repository_" + "a" * 64
DIGEST_REF = "evidence_" + "b" * 64

# What the store writes for VALID (no `failure.mechanism`): (byte length,
# sha256) of records/<id>.json and observations/<id>.json. Kept as digests so
# the exact bytes are pinned without a fixture a formatter could rewrite.
#
# First captured at base 31a8da7. Re-recorded 2026-12-22 when the Resolver's
# build time (`occurred_at`) left the stored payload (ADR-INTEL-006, INTEL-P1):
# the record id and the payload content hash moved and nothing else did. The
# 31a8da7 values were record id cr_2429d0ca..., record sha256 b42f5d3c... and
# observations sha256 b1d08ab3...; tests/ingestion/test_resolver_feedback_fw_d8
# still holds that capture and proves the two fields are the whole difference.
BASE_RECORD_ID = "cr_6c6a83c63d033eb5af3cf5f90c3b67800fe25cff6ff869ff25b8bf3b2ed9f706"
BASE_RECORD_BYTES = (
    602,
    "79f13a7d779be25327d4a5c83e67e79e0dcff870d828b275f3e80e83979629e6",
)
BASE_OBSERVATIONS_BYTES = (
    746,
    "7d877097062a28dffe4bdc875fbce5d46751ad5effe873bf2a728cd088780084",
)


def _load(path: Path) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return document


def _envelope(document: dict[str, Any]) -> dict[str, Any]:
    return ResolverFeedbackAdapter().project(document)


def _with_mechanism(owner: Any, evidence_ref: Any) -> dict[str, Any]:
    document = copy.deepcopy(_load(VALID))
    document["failure"]["mechanism"] = {
        "class": "code_scanning_ratchet",
        "owner": owner,
        "evidence_ref": evidence_ref,
    }
    return document


class MechanismAssessmentTests(unittest.TestCase):
    """`assess_redaction` on the projected envelope."""

    def test_cleartext_owner_is_flagged(self) -> None:
        result = assess_redaction(
            _envelope(_load(FIXTURES / "owner-cleartext.known-bad.json"))
        )
        self.assertFalse(result.safe)
        self.assertEqual("sensitive_content", result.reason)
        self.assertIn(OWNER_FINDING, result.limitations)
        self.assertNotIn(REF_FINDING, result.limitations)

    def test_run_and_job_id_evidence_ref_is_flagged(self) -> None:
        result = assess_redaction(
            _envelope(_load(FIXTURES / "evidence-ref-run-id.known-bad.json"))
        )
        self.assertFalse(result.safe)
        self.assertEqual("sensitive_content", result.reason)
        self.assertIn(REF_FINDING, result.limitations)
        self.assertNotIn(OWNER_FINDING, result.limitations)

    def test_findings_never_echo_the_cleartext(self) -> None:
        """A limitation names the field, never its value (it reaches the ledger)."""
        for name in (
            "owner-cleartext.known-bad.json",
            "evidence-ref-run-id.known-bad.json",
        ):
            result = assess_redaction(_envelope(_load(FIXTURES / name)))
            joined = "\n".join(result.limitations)
            self.assertNotIn("l9-ci-core", joined)
            self.assertNotIn("47301120016", joined)

    def test_pseudonymised_mechanism_is_admitted(self) -> None:
        result = assess_redaction(
            _envelope(_load(FIXTURES / "pseudonymised.known-good.json"))
        )
        self.assertTrue(result.safe, result.limitations)

    def test_null_owner_and_evidence_ref_are_admitted(self) -> None:
        result = assess_redaction(_envelope(_with_mechanism(None, None)))
        self.assertTrue(result.safe, result.limitations)

    def test_unprefixed_digest_evidence_ref_is_admitted(self) -> None:
        result = assess_redaction(_envelope(_with_mechanism(PSEUDONYM, "c" * 64)))
        self.assertTrue(result.safe, result.limitations)

    def test_non_pseudonym_owner_forms_are_flagged(self) -> None:
        for owner in (
            "l9-ci-core",
            "Quantum-L9",
            "platform-team",
            "https://github.com/Quantum-L9/l9-ci-core",
            "repository_" + "a" * 63,
            "repository_" + "A" * 64,
            " repository_" + "a" * 64,
            "repository_" + "a" * 64 + "\n",
        ):
            with self.subTest(owner=owner):
                result = assess_redaction(_envelope(_with_mechanism(owner, DIGEST_REF)))
                self.assertFalse(result.safe)
                self.assertIn(OWNER_FINDING, result.limitations)

    def test_non_digest_evidence_ref_forms_are_flagged(self) -> None:
        for evidence_ref in (
            "run:47301120016",
            "job:144932703045",
            "47301120016",
            "https://github.com/Quantum-L9/l9-ci-core/actions/runs/47301120016",
            "evidence_" + "b" * 64 + "#L3433",
            "Evidence_" + "b" * 64,
            "b" * 40,
        ):
            with self.subTest(evidence_ref=evidence_ref):
                result = assess_redaction(
                    _envelope(_with_mechanism(PSEUDONYM, evidence_ref))
                )
                self.assertFalse(result.safe)
                self.assertIn(REF_FINDING, result.limitations)

    def test_a_non_string_value_is_flagged(self) -> None:
        """A bare integer run id is still a run id."""
        result = assess_redaction(
            {
                "redaction_status": "producer_redacted",
                "payload": {
                    "failure": {"mechanism": {"owner": 7, "evidence_ref": 47301120016}}
                },
            }
        )
        self.assertFalse(result.safe)
        self.assertIn(OWNER_FINDING, result.limitations)
        self.assertIn(REF_FINDING, result.limitations)

    def test_owner_and_evidence_ref_elsewhere_are_not_inspected(self) -> None:
        """Only `payload.failure.mechanism` is in scope; other fields are as at base."""
        result = assess_redaction(
            {
                "redaction_status": "producer_redacted",
                "payload": {
                    "owner": "Quantum-L9/l9-ci-core",
                    "evidence_ref": "run:47301120016",
                    "failure": {"owner": "Quantum-L9/l9-ci-core"},
                },
            }
        )
        self.assertTrue(result.safe, result.limitations)

    def test_an_event_without_a_mechanism_is_unchanged(self) -> None:
        result = assess_redaction(_envelope(_load(VALID)))
        self.assertTrue(result.safe, result.limitations)


class MechanismIngestionTests(unittest.TestCase):
    """End to end through `IngestionService`: what lands in the corpus."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.service = IngestionService(
            event_schema=EVENT_SCHEMA,
            compatibility_registry=REGISTRY,
            storage_root=self.root,
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _corpus_text(self) -> str:
        """Records, observations, indexes and the ledger: the admitted corpus.

        `quarantine/` is excluded on purpose: a quarantine record keeps the
        refused event whole, a pre-existing behaviour recorded as NF-A
        (INT-LIVE-REPEAT, Intelligence #131) and outside this lane.
        """
        parts = []
        for path in sorted(self.root.rglob("*")):
            if path.is_file() and "quarantine" not in path.relative_to(self.root).parts:
                parts.append(path.read_text(encoding="utf-8"))
        return "\n".join(parts)

    def _records(self) -> list[Path]:
        directory = self.root / "records"
        return sorted(directory.glob("*.json")) if directory.exists() else []

    def test_cleartext_owner_is_quarantined_and_absent_from_the_corpus(self) -> None:
        result = self.service.ingest(
            _envelope(_load(FIXTURES / "owner-cleartext.known-bad.json"))
        )
        self.assertEqual("quarantined", result.status)
        self.assertIsNone(result.record_id)
        self.assertEqual([], self._records())
        self.assertNotIn("Quantum-L9/l9-ci-core", self._corpus_text())

    def test_run_id_evidence_ref_is_quarantined_and_absent_from_the_corpus(
        self,
    ) -> None:
        result = self.service.ingest(
            _envelope(_load(FIXTURES / "evidence-ref-run-id.known-bad.json"))
        )
        self.assertEqual("quarantined", result.status)
        self.assertIsNone(result.record_id)
        self.assertEqual([], self._records())
        text = self._corpus_text()
        self.assertNotIn("47301120016", text)
        self.assertNotIn("144932703045", text)

    def test_pseudonymised_mechanism_is_admitted(self) -> None:
        result = self.service.ingest(
            _envelope(_load(FIXTURES / "pseudonymised.known-good.json"))
        )
        self.assertEqual("accepted", result.status)
        self.assertEqual(1, len(self._records()))

    def test_event_without_mechanism_stores_base_bytes(self) -> None:
        """An event without a mechanism is stored exactly as the pins record."""
        result = self.service.ingest(_envelope(_load(VALID)))
        self.assertEqual("accepted", result.status)
        record = (self.root / "records" / f"{result.record_id}.json").read_bytes()
        observations = (
            self.root / "observations" / f"{result.record_id}.json"
        ).read_bytes()
        self.assertEqual(BASE_RECORD_ID, result.record_id)
        self.assertEqual(
            BASE_RECORD_BYTES, (len(record), hashlib.sha256(record).hexdigest())
        )
        self.assertEqual(
            BASE_OBSERVATIONS_BYTES,
            (len(observations), hashlib.sha256(observations).hexdigest()),
        )


if __name__ == "__main__":
    unittest.main()
