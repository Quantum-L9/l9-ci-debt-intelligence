"""A nightly rescan of an unchanged revision is a duplicate delivery, not evidence.

Core's nightly findings sink rescans every enrolled head each night, changed or
not. The SDK stamps each bundle with `generated_at`, its emit time. Before this
test the adapter carried `generated_at` inside the stored payload, so the
payload hash, and with it the corpus record id, changed every night. Each
rescan of the same tree became a new record and `recurrence_rows` counted the
nightly cadence as recurrence (CORPUS-ENRICHMENT decision S1, which until now
was enforced only by an operator selecting one bundle per revision by hand).

ADR-INTEL-006: "Repeated observations of the same logical record append ledger
entries but do not create additional corpus records." AGENTS.md INTEL-P1:
"Never include arrival time in corpus record identity" and "Treat duplicate
delivery as an observation, not a new record". The emit time is kept on the
envelope (`event_time`) and the ledger keeps every observation.

A bundle that differs in what it found, or in the revision it scanned, is a
different record and must stay one.
"""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from l9_debt_intelligence.ingestion.sdk_finding_bundle import SdkFindingBundleAdapter
from l9_debt_intelligence.ingestion.service import IngestionService

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / "tests/fixtures/producers/native-sdk-finding-bundle.json"
EVENT_SCHEMA = ROOT / "schemas/intelligence/corpus-event.schema.json"
REGISTRY = ROOT / ".l9/producer-compatibility.json"
PSEUDONYM_KEY = b"p" * 48
PATH_KEY = b"t" * 48
REPOSITORY = "Acme-Corp/private-service"


def _native(**changes: Any) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(NATIVE.read_text(encoding="utf-8"))
    document.update(changes)
    return document


def _project(document: dict[str, Any]) -> dict[str, Any]:
    return SdkFindingBundleAdapter().project(
        document,
        repository=REPOSITORY,
        pseudonym_key=PSEUDONYM_KEY,
        path_key=PATH_KEY,
    )


class NightlyRescanIdentity(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.service = IngestionService(
            event_schema=EVENT_SCHEMA,
            compatibility_registry=REGISTRY,
            storage_root=self.root / "store",
        )

    def _records(self) -> list[Path]:
        return sorted((self.root / "store/records").glob("cr_*.json"))

    def _ledger(self) -> list[dict[str, Any]]:
        path = next((self.root / "store").rglob("*.jsonl"))
        return [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def test_a_rescan_of_the_same_revision_is_a_duplicate_not_a_record(self) -> None:
        first = self.service.ingest(
            _project(_native(generated_at="2026-12-20T08:51:51Z"))
        )
        second = self.service.ingest(
            _project(_native(generated_at="2026-12-21T08:52:07Z"))
        )
        self.assertEqual(first.status, "accepted")
        self.assertEqual(second.status, "duplicate")
        self.assertEqual(first.record_id, second.record_id)
        self.assertEqual(len(self._records()), 1)

    def test_every_rescan_is_still_an_observation_in_the_ledger(self) -> None:
        for night in ("2026-12-19T08:47:00Z", "2026-12-20T08:47:00Z"):
            self.service.ingest(_project(_native(generated_at=night)))
        dispositions = [
            entry["disposition"]
            for entry in self._ledger()
            if entry.get("schema_version") == "l9.ingestion-ledger-entry/v1"
        ]
        self.assertEqual(dispositions, ["accepted", "duplicate"])

    def test_the_emit_time_stays_on_the_envelope(self) -> None:
        envelope = _project(_native(generated_at="2026-12-21T08:52:07Z"))
        self.assertEqual(envelope["event_time"], "2026-12-21T08:52:07Z")
        self.assertNotIn("generated_at", envelope["payload"]["bundle"])

    def test_lineage_still_binds_the_exact_producer_document(self) -> None:
        one = _project(_native(generated_at="2026-12-20T08:51:51Z"))
        two = _project(_native(generated_at="2026-12-21T08:52:07Z"))
        self.assertNotEqual(
            one["lineage"]["producer_event_hash"],
            two["lineage"]["producer_event_hash"],
        )

    def test_a_different_finding_set_at_the_same_revision_is_a_new_record(self) -> None:
        native = _native()
        changed = copy.deepcopy(native)
        changed["findings"] = changed["findings"][1:]
        first = self.service.ingest(_project(native))
        second = self.service.ingest(_project(changed))
        self.assertEqual(second.status, "accepted")
        self.assertNotEqual(first.record_id, second.record_id)

    def test_a_different_revision_is_a_new_record(self) -> None:
        native = _native()
        moved = copy.deepcopy(native)
        moved["snapshot"]["revision"] = "f" * 40
        moved["snapshot"]["snapshot_id"] = "f" * 40
        first = self.service.ingest(_project(native))
        second = self.service.ingest(_project(moved))
        self.assertEqual(second.status, "accepted")
        self.assertNotEqual(first.record_id, second.record_id)


if __name__ == "__main__":
    unittest.main()
