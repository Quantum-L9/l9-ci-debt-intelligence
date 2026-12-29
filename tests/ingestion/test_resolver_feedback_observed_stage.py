"""The feedback event may say what kind of run observed the failure.

ADR-INTEL-037. `l9.intelligence-feedback-event/v1` gains one optional top-level
property, `observed_stage`: `pull_request`, `merge_group`, `push`, `schedule`
or `manual`. Absent means the producer did not state it, which is every event
delivered before 2026-12-29.

These tests pin the consumer side of that addition:

- the consumer view admits each declared value and the event without the
  field, and refuses anything else;
- the stage reaches the learning observation, beside the recurrence key and no
  part of it;
- an event that states no stage is the record and the observation it was
  before the field existed, byte for byte.

Every fixture under `resolver-feedback-observed-stage/` is Intelligence-authored:
this repository's Resolver file-transport fixture with one property added and
its own event id. None was produced by the Resolver, whose side of the contract
is built separately and emits the field only on explicit opt-in.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from l9_debt_intelligence.contracts.learning_columns import (
    OBSERVED_STAGES,
    LearningColumnError,
    coerce_row,
)
from l9_debt_intelligence.ingestion.learning import LearningProjector
from l9_debt_intelligence.ingestion.redaction import assess_redaction
from l9_debt_intelligence.ingestion.resolver_feedback import (
    ResolverFeedbackAdapter,
    ResolverFeedbackError,
)
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.ingestion.verify import verify_store

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / ".l9/producer-compatibility.json"
EVENT_SCHEMA = ROOT / "schemas/intelligence/corpus-event.schema.json"
CONSUMER_SCHEMA = ROOT / "schemas/intelligence/consumers/resolver-feedback.schema.json"
OLD_FIXTURE = ROOT / "tests/fixtures/producers/valid-resolver-feedback.json"
FIXTURES = ROOT / "tests/fixtures/producers/resolver-feedback-observed-stage"

VALID = {
    "pull_request": "stage-pull-request.valid.json",
    "merge_group": "stage-merge-group.valid.json",
    "push": "stage-push.valid.json",
    "schedule": "stage-schedule.valid.json",
    "manual": "stage-manual.valid.json",
}
INVALID = (
    "stage-unknown-value.invalid.json",
    "stage-uppercase.invalid.json",
    "stage-number.invalid.json",
    "stage-null.invalid.json",
    "stage-array.invalid.json",
)

# What base main b134067 stored for the old fixture, captured before this
# change: the record id, and the sha256 of the record file and of the
# observations file as the store wrote them.
BASE_RECORD_ID = "cr_6c6a83c63d033eb5af3cf5f90c3b67800fe25cff6ff869ff25b8bf3b2ed9f706"
BASE_RECORD_SHA256 = "79f13a7d779be25327d4a5c83e67e79e0dcff870d828b275f3e80e83979629e6"
BASE_OBSERVATIONS_SHA256 = (
    "7d877097062a28dffe4bdc875fbce5d46751ad5effe873bf2a728cd088780084"
)


def old_event() -> dict[str, Any]:
    document: dict[str, Any] = json.loads(OLD_FIXTURE.read_text("utf-8"))
    return document


def load(name: str) -> dict[str, Any]:
    document: dict[str, Any] = json.loads((FIXTURES / name).read_text("utf-8"))
    return document


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ConsumerViewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.adapter = ResolverFeedbackAdapter()

    def test_the_declared_stages_are_the_shared_contract(self) -> None:
        schema = json.loads(CONSUMER_SCHEMA.read_text("utf-8"))
        declared = schema["properties"]["observed_stage"]
        self.assertEqual(
            ["pull_request", "merge_group", "push", "schedule", "manual"],
            declared["enum"],
        )
        self.assertEqual("string", declared["type"])
        self.assertEqual(tuple(declared["enum"]), OBSERVED_STAGES)
        self.assertEqual(set(VALID), set(OBSERVED_STAGES))

    def test_the_field_is_optional_and_the_contract_version_is_unchanged(self) -> None:
        schema = json.loads(CONSUMER_SCHEMA.read_text("utf-8"))
        self.assertNotIn("observed_stage", schema["required"])
        self.assertEqual(
            "l9.intelligence-feedback-event/v1",
            schema["properties"]["schema_version"]["const"],
        )

    def test_every_declared_stage_is_admitted_and_carried_whole(self) -> None:
        for stage, name in VALID.items():
            with self.subTest(stage=stage):
                document = load(name)
                self.assertEqual(stage, document["observed_stage"])
                envelope = self.adapter.project(document)
                self.assertEqual(stage, envelope["payload"]["observed_stage"])

    def test_an_event_without_the_field_stays_admitted(self) -> None:
        document = old_event()
        self.assertNotIn("observed_stage", document)
        envelope = self.adapter.project(document)
        self.assertNotIn("observed_stage", envelope["payload"])

    def test_anything_but_a_declared_stage_is_refused(self) -> None:
        for name in INVALID:
            with self.subTest(fixture=name):
                with self.assertRaises(ResolverFeedbackError) as raised:
                    self.adapter.project(load(name))
                self.assertIn("observed_stage", str(raised.exception))

    def test_an_invalid_fixture_differs_from_a_valid_one_only_in_the_stage(
        self,
    ) -> None:
        """The refusal is about the stage and nothing else in the document."""
        for name in INVALID:
            with self.subTest(fixture=name):
                document = load(name)
                document["observed_stage"] = "pull_request"
                self.adapter.validate(document)


class LearningProjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.adapter = ResolverFeedbackAdapter()
        self.projector = LearningProjector()

    def observation(self, document: dict[str, Any]) -> dict[str, Any]:
        (observation,), _ = self.projector.project(
            self.adapter.project(document), record_id=BASE_RECORD_ID
        )
        return observation

    def test_a_stated_stage_reaches_the_observation(self) -> None:
        for stage, name in VALID.items():
            with self.subTest(stage=stage):
                self.assertEqual(stage, self.observation(load(name))["observed_stage"])

    def test_an_unstated_stage_is_absent_not_null(self) -> None:
        """Absent, so the stored observation is the one it always was."""
        self.assertNotIn("observed_stage", self.observation(old_event()))

    def test_the_stage_is_no_part_of_the_recurrence_key(self) -> None:
        """One kind of failure, wherever it was observed."""
        without = self.observation(old_event())
        for name in VALID.values():
            with self.subTest(fixture=name):
                stated = self.observation(load(name))
                self.assertEqual(
                    without["recurrence_fingerprint"],
                    stated["recurrence_fingerprint"],
                )
                self.assertEqual(
                    without["occurrence_scope"], stated["occurrence_scope"]
                )
                stated.pop("observed_stage")
                self.assertEqual(without, stated)

    def test_an_undeclared_stage_past_the_adapter_gets_no_learning_view(self) -> None:
        """Read as not stated it would count as a default-branch occurrence."""
        envelope = self.adapter.project(old_event())
        envelope["payload"]["observed_stage"] = "pull_request_target"
        with self.assertRaises(ValueError):
            self.projector.project(envelope, record_id=BASE_RECORD_ID)

    def test_the_column_contract_carries_a_stage_only_when_stated(self) -> None:
        row = {"occurrence_scope": "repository_" + "c" * 64}
        row["recurrence_fingerprint"] = "a" * 64
        self.assertNotIn("observed_stage", coerce_row(row))
        self.assertEqual(
            "merge_group",
            coerce_row({**row, "observed_stage": "merge_group"})["observed_stage"],
        )
        with self.assertRaises(LearningColumnError):
            coerce_row({**row, "observed_stage": "nightly"})


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.storage = Path(self.directory.name)
        self.adapter = ResolverFeedbackAdapter()
        self.service = IngestionService(
            event_schema=EVENT_SCHEMA,
            compatibility_registry=REGISTRY,
            storage_root=self.storage,
        )

    def test_an_event_without_a_stage_is_the_record_it_was_before(self) -> None:
        """Identity stability: same record id, same record and observation bytes."""
        result = self.service.ingest(self.adapter.project(old_event()))

        self.assertEqual("accepted", result.status)
        self.assertEqual(BASE_RECORD_ID, result.record_id)
        self.assertEqual(
            BASE_RECORD_SHA256,
            sha256_file(self.storage / "records" / f"{BASE_RECORD_ID}.json"),
        )
        self.assertEqual(
            BASE_OBSERVATIONS_SHA256,
            sha256_file(self.storage / "observations" / f"{BASE_RECORD_ID}.json"),
        )

    def test_a_redelivered_old_event_is_a_duplicate_not_a_collision(self) -> None:
        """Observations are write-once; a new key on every one would collide."""
        first = self.service.ingest(self.adapter.project(old_event()))
        again = self.service.ingest(self.adapter.project(old_event()))

        self.assertEqual("duplicate", again.status)
        self.assertEqual(first.record_id, again.record_id)
        self.assertEqual("valid", verify_store(self.storage)["status"])

    def test_staged_events_are_accepted_stored_and_verifiable(self) -> None:
        record_ids = set()
        for stage, name in VALID.items():
            with self.subTest(stage=stage):
                envelope = self.adapter.project(load(name))
                self.assertTrue(assess_redaction(envelope).safe)
                result = self.service.ingest(envelope)
                self.assertEqual("accepted", result.status)
                assert result.record_id is not None
                record_ids.add(result.record_id)
                stored = self.service.store.read_observations(result.record_id)
                assert stored is not None
                self.assertEqual([stage], [item["observed_stage"] for item in stored])
        self.assertEqual(len(VALID), len(record_ids))
        self.assertNotIn(BASE_RECORD_ID, record_ids)
        self.assertEqual("valid", verify_store(self.storage)["status"])

    def test_a_stage_makes_a_new_record_and_leaves_the_old_one_alone(self) -> None:
        """The stage is in the stored payload, so only a new event gets a new id."""
        old = self.service.ingest(self.adapter.project(old_event()))
        staged = old_event()
        staged["observed_stage"] = "pull_request"
        new = self.service.ingest(self.adapter.project(staged))

        self.assertEqual("accepted", new.status)
        self.assertNotEqual(old.record_id, new.record_id)
        self.assertEqual(
            BASE_RECORD_SHA256,
            sha256_file(self.storage / "records" / f"{BASE_RECORD_ID}.json"),
        )
        self.assertEqual(
            BASE_OBSERVATIONS_SHA256,
            sha256_file(self.storage / "observations" / f"{BASE_RECORD_ID}.json"),
        )


if __name__ == "__main__":
    unittest.main()
