"""A corrected record is not an analytics observation.

Corpus records are write-once. A correction leaves the corrected record on disk
and names the event that replaces it; the snapshot carries that as
`superseded_by`. Both records are therefore in every snapshot, and analytics
read both: one event was counted twice, once as it was first recorded and once
as corrected. `effectiveness.outcomes` already drops a superseded record; the
analytics projection did not.
"""

from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from l9_debt_intelligence.analytics.projection import load_observations
from l9_debt_intelligence.ingestion.resolver_feedback import (
    PRODUCER_ID,
    ResolverFeedbackAdapter,
)
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.snapshots.builder import build_snapshot

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / "tests/fixtures/producers/valid-resolver-feedback.json"


def fixed_clock() -> dt.datetime:
    return dt.datetime(2026, 12, 22, 12, 0, tzinfo=dt.UTC)


def native_event() -> dict[str, Any]:
    document: dict[str, Any] = json.loads(NATIVE.read_text(encoding="utf-8"))
    return document


class SupersededRecordTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.adapter = ResolverFeedbackAdapter()
        self.service = IngestionService(
            event_schema=ROOT / "schemas/intelligence/corpus-event.schema.json",
            compatibility_registry=ROOT / ".l9/producer-compatibility.json",
            storage_root=self.root / "ingestion",
            clock=fixed_clock,
        )

    def _observed_record_ids(self) -> set[str]:
        snapshot = build_snapshot(
            storage_root=self.root / "ingestion",
            snapshots_root=self.root / "snapshots",
            clock=fixed_clock,
        )
        return {item.record_id for item in load_observations(snapshot.snapshot_path)}

    def _two_records_of_one_event(self) -> tuple[str, str, str]:
        first_claim = native_event()
        corrected = native_event()
        corrected["resolution"]["terminal_state"] = "repeated_failure"
        first = self.service.ingest(self.adapter.project(first_claim))
        second = self.service.ingest(self.adapter.project(corrected))
        assert first.record_id is not None and second.record_id is not None
        self.assertNotEqual(first.record_id, second.record_id)
        return first.record_id, second.record_id, str(first_claim["event_id"])

    def test_a_corrected_record_is_not_counted_beside_its_replacement(self) -> None:
        superseded, replacement, event_id = self._two_records_of_one_event()
        self.service.record_correction(
            target_record_id=superseded,
            replacement_event_id=event_id,
            reason="the first claim was wrong",
            issued_at="2026-12-22T12:00:00Z",
            issuer=PRODUCER_ID,
        )

        self.assertEqual({replacement}, self._observed_record_ids())

    def test_without_a_correction_both_records_are_observations(self) -> None:
        """Only a recorded correction removes a record; nothing is inferred."""
        first, second, _ = self._two_records_of_one_event()

        self.assertEqual({first, second}, self._observed_record_ids())


if __name__ == "__main__":
    unittest.main()
