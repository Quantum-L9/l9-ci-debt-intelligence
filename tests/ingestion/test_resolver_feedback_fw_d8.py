"""FW-D8, consumer first: qualify the Resolver's three additive fields.

Resolver PRs #93, #95 and #97 (main ``989def3``) added, with emission disabled
by default:

1. an optional closed object ``failure.mechanism`` {class, owner, evidence_ref};
2. the classification category ``code_scanning_ratchet``;
3. the no-SDK-evidence limitation ``no SDK evidence: subject_unbound``.

Operator decision FW-D8 orders the rollout consumer first: Intelligence must
admit both representations -- events without the additions and events carrying
each and all of them -- before the Resolver turns emission on. These tests are
that qualification. The decisions they pin are recorded in
``docs/specs/INT-FW-D8-CONSUMER.md``.

The Resolver's own mechanism fixtures are copied under ``resolver-989def3/``.
``PROVENANCE.json`` binds each to its source path, revision and the sha256 of
the Resolver's exact bytes. The files on disk are formatted by this
repository's JSON formatter (Biome); the Resolver writes its fixtures as
``json.dumps(document, indent=2, sort_keys=True) + "\\n"``, so the test
re-derives the Resolver's bytes from the parsed content and checks the
recorded sha256. Content is therefore proven identical to the source, not
merely similar. Everything else in the fixture directory is
Intelligence-authored and is named as such.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from l9_debt_intelligence.contracts.canonical import canonical_json, sha256_document
from l9_debt_intelligence.ingestion.learning import LearningProjector
from l9_debt_intelligence.ingestion.resolver_feedback import (
    ResolverFeedbackAdapter,
    ResolverFeedbackError,
)
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.ingestion.verify import verify_store

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / ".l9/producer-compatibility.json"
EVENT_SCHEMA = ROOT / "schemas/intelligence/corpus-event.schema.json"
OLD_FIXTURE = ROOT / "tests/fixtures/producers/valid-resolver-feedback.json"
FIXTURES = ROOT / "tests/fixtures/producers/resolver-feedback-fw-d8"
RESOLVER_FIXTURES = FIXTURES / "resolver-989def3"
BASE_RECORD = FIXTURES / "valid-resolver-feedback.base-31a8da7.corpus-record.json"

# sha256 of the record bytes base main 31a8da7 wrote, as captured before this
# change. Pins the re-derived bytes to the captured ones.
BASE_RECORD_SHA256 = "b42f5d3c4d62959c8c4f3f5df54efea2d3ca38880851e712e48702578ed8d0db"
# The two record fields that moved on 2026-12-22, when the Resolver's build
# time (`occurred_at`) left the stored payload so a rebuilt event is a duplicate
# delivery (ADR-INTEL-006, INTEL-P1). Every other byte of the record is still
# the 31a8da7 capture.
CURRENT_RECORD_ID = (
    "cr_6c6a83c63d033eb5af3cf5f90c3b67800fe25cff6ff869ff25b8bf3b2ed9f706"
)
CURRENT_CONTENT_HASH = (
    "ceb6cc3da6601b2f4088cac49373870c925995d8cc7d0859cd956fc08b5a3132"
)
RESOLVER_REVISION = "989def385b1a49e450163bec87627a2c962ea705"
SUBJECT_UNBOUND = "no SDK evidence: subject_unbound"

# The consumer view's verdict for every fixture. ``admit`` means the adapter
# projects it; ``reject`` means ResolverFeedbackError (HTTP 422 at the ingress).
CONSUMER_VERDICTS: dict[str, str] = {
    # Resolver-authored, byte-identical copies.
    "resolver-989def3/feedback-event-mechanism.valid.json": "admit",
    "resolver-989def3/feedback-event-mechanism-unknown-owner.valid.json": "admit",
    "resolver-989def3/feedback-event-mechanism-not-object.invalid.json": "reject",
    "resolver-989def3/feedback-event-mechanism-missing-class.invalid.json": "reject",
    "resolver-989def3/feedback-event-mechanism-wrong-type.invalid.json": "reject",
    # Deliberate divergence: the Resolver's closed object refuses an extra
    # property before emission; Intelligence's consumer view tolerates additive
    # properties at every level, so the same document is admitted here and the
    # extra property is carried in the payload, never read.
    "resolver-989def3/feedback-event-mechanism-unknown-property.invalid.json": (
        "admit"
    ),
    # Intelligence-authored positives.
    "code-scanning-ratchet.valid.json": "admit",
    "subject-unbound.valid.json": "admit",
    "all-additions.valid.json": "admit",
    # Intelligence-authored negative controls.
    "mechanism-array.invalid.json": "reject",
    "mechanism-null.invalid.json": "reject",
    "mechanism-class-not-token.invalid.json": "reject",
    "mechanism-missing-owner.invalid.json": "reject",
}

NEW_REPRESENTATIONS = (
    "resolver-989def3/feedback-event-mechanism.valid.json",
    "resolver-989def3/feedback-event-mechanism-unknown-owner.valid.json",
    "code-scanning-ratchet.valid.json",
    "subject-unbound.valid.json",
    "all-additions.valid.json",
)


def load(name: str) -> dict[str, Any]:
    document: dict[str, Any] = json.loads((FIXTURES / name).read_text("utf-8"))
    return document


def old_event() -> dict[str, Any]:
    document: dict[str, Any] = json.loads(OLD_FIXTURE.read_text("utf-8"))
    return document


def base_record_bytes() -> bytes:
    """The exact bytes base main 31a8da7's store wrote for the old fixture.

    The store writes ``canonical_json(record) + b"\\n"``; the checked-in copy is
    formatter-owned, so its bytes are re-derived from its content.
    """
    encoded = canonical_json(json.loads(BASE_RECORD.read_text("utf-8"))) + b"\n"
    assert hashlib.sha256(encoded).hexdigest() == BASE_RECORD_SHA256
    return encoded


def expected_record_bytes() -> bytes:
    """The base capture with only its two identity fields moved.

    Built from the verified 31a8da7 bytes, so a stored record that differs from
    base in anything but the record id and the payload content hash fails.
    """
    record = json.loads(base_record_bytes())
    record["record_id"] = CURRENT_RECORD_ID
    record["payload_reference"]["content_hash"] = CURRENT_CONTENT_HASH
    encoded: bytes = canonical_json(record) + b"\n"
    return encoded


def new_service(root: Path) -> IngestionService:
    return IngestionService(
        event_schema=EVENT_SCHEMA,
        compatibility_registry=REGISTRY,
        storage_root=root,
    )


class FixtureProvenanceTests(unittest.TestCase):
    def test_resolver_fixtures_are_byte_identical_to_the_recorded_source(
        self,
    ) -> None:
        manifest = json.loads((RESOLVER_FIXTURES / "PROVENANCE.json").read_text())
        recorded = {entry["file"]: entry for entry in manifest["fixtures"]}
        on_disk = {p.name for p in RESOLVER_FIXTURES.glob("feedback-event-*.json")}
        self.assertEqual(set(recorded), on_disk)
        for name, entry in recorded.items():
            with self.subTest(fixture=name):
                self.assertEqual(RESOLVER_REVISION, entry["source_revision"])
                self.assertEqual(
                    "Quantum-L9/l9-ci-debt-resolver", entry["source_repository"]
                )
                self.assertEqual(
                    f"tests/fixtures/contracts/{name}", entry["source_path"]
                )
                parsed = json.loads((RESOLVER_FIXTURES / name).read_text("utf-8"))
                resolver_bytes = (
                    json.dumps(parsed, indent=2, sort_keys=True).encode("utf-8") + b"\n"
                )
                digest = hashlib.sha256(resolver_bytes)
                self.assertEqual(entry["sha256"], digest.hexdigest())

    def test_every_fixture_has_a_declared_verdict(self) -> None:
        declared = set(CONSUMER_VERDICTS)
        present = {
            path.relative_to(FIXTURES).as_posix()
            for path in FIXTURES.rglob("*.json")
            if path.name != "PROVENANCE.json" and path != BASE_RECORD
        }
        self.assertEqual(present, declared)


class ConsumerVerdictTests(unittest.TestCase):
    def setUp(self) -> None:
        self.adapter = ResolverFeedbackAdapter()

    def test_each_fixture_receives_its_declared_verdict(self) -> None:
        for name, verdict in CONSUMER_VERDICTS.items():
            with self.subTest(fixture=name, verdict=verdict):
                document = load(name)
                if verdict == "admit":
                    self.adapter.project(document)
                else:
                    with self.assertRaises(ResolverFeedbackError) as raised:
                        self.adapter.project(document)
                    self.assertIn("failure/mechanism", str(raised.exception))

    def test_the_old_representation_is_still_admitted(self) -> None:
        envelope = self.adapter.project(old_event())
        self.assertNotIn("mechanism", envelope["payload"]["failure"])


class CarriageTests(unittest.TestCase):
    """What each addition becomes in l9.corpus-event/v1."""

    def setUp(self) -> None:
        self.adapter = ResolverFeedbackAdapter()

    def test_mechanism_is_carried_verbatim_in_the_payload(self) -> None:
        native = load("resolver-989def3/feedback-event-mechanism.valid.json")
        envelope = self.adapter.project(native)
        self.assertEqual(
            {
                "class": "code_scanning_ratchet",
                "evidence_ref": "run:47301120016/job:144932703045#L3433",
                "owner": "Quantum-L9/l9-ci-core",
            },
            envelope["payload"]["failure"]["mechanism"],
        )

    def test_mechanism_reaches_lineage_only_through_the_producer_event_hash(
        self,
    ) -> None:
        native = load("resolver-989def3/feedback-event-mechanism.valid.json")
        envelope = self.adapter.project(native)
        self.assertEqual(
            {"producer_event_hash", "parent_event_ids"},
            set(envelope["lineage"]),
        )
        self.assertEqual(
            sha256_document(native), envelope["lineage"]["producer_event_hash"]
        )
        without = json.loads(json.dumps(native))
        del without["failure"]["mechanism"]
        self.assertNotEqual(
            envelope["lineage"]["producer_event_hash"],
            self.adapter.project(without)["lineage"]["producer_event_hash"],
        )

    def test_code_scanning_ratchet_category_is_carried_not_coerced(self) -> None:
        envelope = self.adapter.project(load("code-scanning-ratchet.valid.json"))
        self.assertEqual(
            "code_scanning_ratchet", envelope["payload"]["failure"]["category"]
        )

    def test_subject_unbound_limitation_is_preserved(self) -> None:
        native = load("subject-unbound.valid.json")
        envelope = self.adapter.project(native)
        self.assertIn(SUBJECT_UNBOUND, envelope["limitations"])
        self.assertEqual(native["limitations"], envelope["payload"]["limitations"])

    def test_mechanism_does_not_change_the_learning_recurrence_key(self) -> None:
        """Mechanism is not root cause (FW-D8): recurrence stays on the failure."""
        with_mechanism = load("resolver-989def3/feedback-event-mechanism.valid.json")
        without = json.loads(json.dumps(with_mechanism))
        del without["failure"]["mechanism"]
        projector = LearningProjector()
        record_id = "cr_" + "0" * 64
        first, _ = projector.project(
            self.adapter.project(with_mechanism), record_id=record_id
        )
        second, _ = projector.project(
            self.adapter.project(without), record_id=record_id
        )
        self.assertEqual(
            first[0]["recurrence_fingerprint"], second[0]["recurrence_fingerprint"]
        )


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.service = new_service(self.root)
        self.adapter = ResolverFeedbackAdapter()

    def test_old_event_stores_the_byte_identical_base_record(self) -> None:
        """The record base main 31a8da7 wrote, but for its two identity fields."""
        result = self.service.ingest(self.adapter.project(old_event()))
        self.assertEqual("accepted", result.status)
        self.assertEqual(CURRENT_RECORD_ID, result.record_id)
        stored = (self.root / "records" / f"{result.record_id}.json").read_bytes()
        self.assertEqual(expected_record_bytes(), stored)

    def test_new_representations_are_accepted_stored_and_verifiable(self) -> None:
        """FW-M4 (#132): a cleartext mechanism is refused; the rest are stored.

        The Resolver's ``feedback-event-mechanism.valid.json`` names its gate
        owner and run in cleartext, so ingestion quarantines it with #132's
        reason (``sensitive_content``, one finding per field, never the
        value) and writes no record. Every non-identifying representation is
        accepted, stored and verifiable.
        """
        cleartext = "resolver-989def3/feedback-event-mechanism.valid.json"
        admitted = [name for name in NEW_REPRESENTATIONS if name != cleartext]
        self.assertEqual(len(NEW_REPRESENTATIONS) - 1, len(admitted))
        for name in admitted:
            with self.subTest(fixture=name):
                native = load(name)
                result = self.service.ingest(self.adapter.project(native))
                self.assertEqual("accepted", result.status, result.limitations)
                record = json.loads(
                    (self.root / "records" / f"{result.record_id}.json").read_text()
                )
                self.assertEqual(native["event_id"], record["source_event_id"])
                self.assertEqual(native["limitations"], record["limitations"])

        refused = self.service.ingest(self.adapter.project(load(cleartext)))
        self.assertEqual("quarantined", refused.status)
        self.assertIsNone(refused.record_id)
        self.assertEqual(
            (
                "cleartext-mechanism-evidence-ref:payload.failure.mechanism.evidence_ref",
                "cleartext-mechanism-owner:payload.failure.mechanism.owner",
            ),
            tuple(sorted(refused.limitations)),
        )
        ledger = [
            json.loads(line)
            for line in (self.root / "ledger/events.jsonl").read_text().splitlines()
        ]
        refused_entries = [
            entry for entry in ledger if entry["event_hash"] == refused.event_hash
        ]
        self.assertEqual(1, len(refused_entries))
        self.assertEqual("quarantined", refused_entries[0]["disposition"])
        self.assertEqual("sensitive_content", refused_entries[0]["quarantine_reason"])
        self.assertIsNone(refused_entries[0].get("record_id"))
        admitted_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in sorted(self.root.rglob("*"))
            if path.is_file() and "quarantine" not in path.relative_to(self.root).parts
        )
        for cleartext_value in ("Quantum-L9/l9-ci-core", "47301120016", "144932703045"):
            self.assertNotIn(cleartext_value, admitted_text)

        report = verify_store(self.root)
        self.assertEqual("valid", report["status"])
        self.assertEqual(len(admitted), report["accepted"])

    def test_subject_unbound_survives_into_record_and_ledger(self) -> None:
        result = self.service.ingest(
            self.adapter.project(load("subject-unbound.valid.json"))
        )
        record = json.loads(
            (self.root / "records" / f"{result.record_id}.json").read_text()
        )
        self.assertIn(SUBJECT_UNBOUND, record["limitations"])
        ledger = [
            json.loads(line)
            for line in (self.root / "ledger/events.jsonl").read_text().splitlines()
        ]
        self.assertIn(SUBJECT_UNBOUND, ledger[-1]["limitations"])


class LocalIngressTests(unittest.TestCase):
    """``l9-intelligence serve-feedback-ingress`` on 127.0.0.1, a throwaway token.

    A local instance proves the consumer, never hosted persistence (FW-D1).
    """

    TOKEN = "fw-d8-local-throwaway-token"

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.storage = Path(self.directory.name)
        environment = dict(os.environ, L9_INTELLIGENCE_INGRESS_TOKEN=self.TOKEN)
        self.process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "l9_debt_intelligence.cli",
                "serve-feedback-ingress",
                "--host",
                "127.0.0.1",
                "--port",
                "0",
                "--storage-root",
                str(self.storage),
            ],
            stderr=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            env=environment,
            text=True,
        )
        self.addCleanup(self._stop)
        assert self.process.stderr is not None
        line = self.process.stderr.readline()
        start = json.loads(line)
        self.assertEqual("listening", start["status"])
        self.url = f"http://127.0.0.1:{start['port']}{start['path']}"

    def _stop(self) -> None:
        self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=10)
        if self.process.stderr is not None:
            self.process.stderr.close()

    def post(self, document: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        request = urllib.request.Request(
            self.url,
            data=json.dumps(document).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.TOKEN}",
                "Content-Type": "application/json",
                "Idempotency-Key": str(document["idempotency_key"]),
            },
        )
        deadline = time.monotonic() + 10
        while True:
            try:
                with urllib.request.urlopen(request, timeout=10) as response:
                    return response.status, json.loads(response.read())
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read())
            except urllib.error.URLError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.05)

    def verify_store_cli(self) -> dict[str, Any]:
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "l9_debt_intelligence.cli",
                "verify-store",
                "--storage-root",
                str(self.storage),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        document: dict[str, Any] = json.loads(completed.stdout)
        return document

    def test_old_and_new_events_are_admitted_stored_and_read_back(self) -> None:
        """FW-M4 (#132) over HTTP: cleartext refused (422), the rest read back.

        The old event and every non-identifying new representation answer 201
        and are read back from the ledger and the records. The Resolver's
        cleartext-mechanism fixture answers 422 ``quarantined`` with #132's
        findings, gets no record, and its cleartext reaches no admitted file.
        """
        cleartext = load("resolver-989def3/feedback-event-mechanism.valid.json")
        events = [old_event()] + [
            load(name)
            for name in NEW_REPRESENTATIONS
            if name != "resolver-989def3/feedback-event-mechanism.valid.json"
        ]
        self.assertEqual(len(NEW_REPRESENTATIONS), len(events))
        record_ids: dict[str, str] = {}
        for native in events:
            with self.subTest(event_id=native["event_id"]):
                status, body = self.post(native)
                self.assertEqual(201, status, body)
                self.assertEqual("accepted", body["status"])
                self.assertTrue(re.fullmatch(r"cr_[0-9a-f]{64}", body["record_id"]))
                record_ids[native["event_id"]] = body["record_id"]

        status, body = self.post(cleartext)
        self.assertEqual(422, status, body)
        self.assertEqual("quarantined", body["status"])
        self.assertIsNone(body["record_id"])
        self.assertEqual(
            [
                "cleartext-mechanism-evidence-ref:payload.failure.mechanism.evidence_ref",
                "cleartext-mechanism-owner:payload.failure.mechanism.owner",
            ],
            sorted(body["limitations"]),
        )

        report = self.verify_store_cli()
        self.assertEqual("valid", report["status"])
        self.assertEqual(len(events), report["accepted"])

        ledger = [
            json.loads(line)
            for line in (self.storage / "ledger/events.jsonl").read_text().splitlines()
        ]
        self.assertEqual(
            record_ids,
            {
                entry["event_id"]: entry["record_id"]
                for entry in ledger
                if entry["disposition"] == "accepted"
            },
        )
        refused = [
            entry for entry in ledger if entry["event_hash"] == body["event_hash"]
        ]
        self.assertEqual(1, len(refused))
        self.assertEqual("quarantined", refused[0]["disposition"])
        self.assertEqual("sensitive_content", refused[0]["quarantine_reason"])
        self.assertIsNone(refused[0].get("record_id"))
        for native in events:
            record_path = (
                self.storage / "records" / f"{record_ids[native['event_id']]}.json"
            )
            record = json.loads(record_path.read_text())
            self.assertEqual(native["event_id"], record["source_event_id"])
            self.assertEqual(native["limitations"], record["limitations"])
        admitted_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in sorted(self.storage.rglob("*"))
            if path.is_file()
            and "quarantine" not in path.relative_to(self.storage).parts
        )
        for cleartext_value in ("Quantum-L9/l9-ci-core", "47301120016", "144932703045"):
            self.assertNotIn(cleartext_value, admitted_text)
        old_record = (
            self.storage / "records" / f"{record_ids[old_event()['event_id']]}.json"
        )
        self.assertEqual(expected_record_bytes(), old_record.read_bytes())

    def test_a_malformed_mechanism_is_refused_and_nothing_is_stored(self) -> None:
        status, body = self.post(
            load("resolver-989def3/feedback-event-mechanism-not-object.invalid.json")
        )
        self.assertEqual(422, status, body)
        report = self.verify_store_cli()
        self.assertEqual(0, report["ledger_entries"])


class VendoredResolverFixtureBytesAuditTests(unittest.TestCase):
    """Auditor criterion (L9-AUDIT-001), contributed at head ``f032f3eb``.

    ``PROVENANCE.json`` states its fixtures are "Byte-for-byte copies" of the
    Resolver's, and the audit brief requires byte identity with the Resolver
    at ``989def3``. At ``f032f3eb`` the files on disk are Biome-reformatted, so
    their own sha256 differs from the recorded source sha256. This checks the
    claim as stated: the sha256 of each file's bytes on disk. CONTRIBUTING.md
    permits appending a Biome exclude to ``files.includes``. Resolve it by
    changing the candidate; never weaken, skip or delete this test.
    """

    def test_each_vendored_file_on_disk_has_the_recorded_source_sha256(
        self,
    ) -> None:
        manifest = json.loads((RESOLVER_FIXTURES / "PROVENANCE.json").read_text())
        self.assertTrue(manifest["fixtures"])
        for entry in manifest["fixtures"]:
            with self.subTest(fixture=entry["file"]):
                on_disk = (RESOLVER_FIXTURES / entry["file"]).read_bytes()
                self.assertEqual(
                    entry["sha256"],
                    hashlib.sha256(on_disk).hexdigest(),
                    "file bytes on disk are not the Resolver's source bytes",
                )


if __name__ == "__main__":
    unittest.main()
