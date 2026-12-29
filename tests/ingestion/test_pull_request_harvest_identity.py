"""What one failure seen by two runs becomes in the corpus.

Core's nightly is planned to harvest failed pull-request runs and hand each to
the Resolver's existing chain, so they arrive here as the already-admitted
`l9.intelligence-feedback-event/v1`
(`docs/campaigns/ci-learning-consumption-closure-01/PR-FAILURE-HARVEST-2026-12-29.md`).
The same failure can then be reported twice for one repository and revision:
once from the pull-request run and once from the nightly run.

These tests state what Intelligence does with that pair. The identity findings
are unchanged since they were written. What is new since 2026-12-29
(ADR-INTEL-037) is the last test: when the two events state the stage they were
observed in, the pair is still two records, but the recurrence report counts
only the default-branch one, and the pull-request one is counted beside it.
Without a stated stage the pair counts as two occurrences, as before. The rule
is in `ingestion/identity.py` `record_id` and
`ingestion/service.py` `IngestionService.ingest`: a corpus record is identified
by the producer, its contract, the event class, the producer's event id and the
hash of the whole stored payload. The failure fingerprint is one field inside
that payload. It is not the identity.

So the pair collapses to one record only when the producer builds the same
document for both runs. Whether the Resolver does is the Resolver's to say, and
is not known from this repository. Its published fixture carries hashes of the
run's own identifiers (`provenance`), and a document that differs in any of
them is a second record.

The two documents below are built from this repository's own fixture, the
Resolver's file-transport artifact. No producer code is imported.
"""

from __future__ import annotations

import copy
import hashlib
import json
import tempfile
import unittest
from dataclasses import fields
from pathlib import Path
from typing import Any

from l9_debt_intelligence.analytics.metrics import (
    occurrence_count,
    recurrence_rows,
    stage_recurrence_rows,
)
from l9_debt_intelligence.analytics.models import LearningObservation
from l9_debt_intelligence.ingestion.models import IngestionResult
from l9_debt_intelligence.ingestion.resolver_feedback import ResolverFeedbackAdapter
from l9_debt_intelligence.ingestion.service import IngestionService

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / ".l9/producer-compatibility.json"
EVENT_SCHEMA = ROOT / "schemas/intelligence/corpus-event.schema.json"
FIXTURE = ROOT / "tests/fixtures/producers/valid-resolver-feedback.json"


def _hex(label: str) -> str:
    return hashlib.sha256(label.encode()).hexdigest()


def pull_request_run_event() -> dict[str, Any]:
    """The fixture, standing for the event built from the pull-request run."""
    document: dict[str, Any] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return document


def with_other_run_provenance(document: dict[str, Any]) -> dict[str, Any]:
    """The same event with the hashes of a different run's identifiers.

    Repository, failure fingerprint, category, resolution and validation are
    untouched. Only what a second run would change is changed: the hashed run,
    attempt, snapshot and evidence identifiers.
    """
    other = copy.deepcopy(document)
    provenance = other["provenance"]
    for field in ("attempt_id_hash", "rerun_id_hash", "snapshot_id_hash"):
        provenance[field] = _hex(f"nightly-run:{field}")
    provenance["evidence_id_hashes"] = [_hex("nightly-run:evidence")]
    return other


def nightly_run_event() -> dict[str, Any]:
    """The same failure, built from a nightly run of the same revision.

    A different run also gets its own event id here. Whether the Resolver
    derives its event id from the run is not known from this repository;
    `test_one_event_id_does_not_collapse_two_runs_either` covers the other
    answer.
    """
    other = with_other_run_provenance(pull_request_run_event())
    digest = _hex("nightly-run:event")
    other["event_id"] = f"feedback_event_{digest}"
    other["idempotency_key"] = f"feedback_idempotency_{digest}"
    other["occurred_at"] = "2026-12-29T03:14:15Z"
    return other


class PullRequestHarvestIdentityTests(unittest.TestCase):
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

    def ingest(self, document: dict[str, Any]) -> IngestionResult:
        return self.service.ingest(self.adapter.project(document))

    def records(self) -> list[Path]:
        return sorted((self.storage / "records").glob("cr_*.json"))

    def observations(self, *results: IngestionResult) -> list[LearningObservation]:
        names = {field.name for field in fields(LearningObservation)}
        found: list[LearningObservation] = []
        for result in results:
            assert result.record_id is not None
            stored = self.service.store.read_observations(result.record_id)
            assert stored is not None
            found.extend(
                LearningObservation(
                    **{key: value for key, value in item.items() if key in names}
                )
                for item in stored
            )
        return found

    def test_the_two_runs_report_one_failure_of_one_repository(self) -> None:
        """The premise: same fingerprint, same repository, different run."""
        first = pull_request_run_event()
        second = nightly_run_event()
        self.assertEqual(
            first["failure"]["fingerprint"],
            second["failure"]["fingerprint"],
        )
        self.assertEqual(first["repository_pseudonym"], second["repository_pseudonym"])
        self.assertNotEqual(first["provenance"], second["provenance"])
        self.assertNotEqual(first["event_id"], second["event_id"])

    def test_one_document_delivered_by_both_routes_is_one_record(self) -> None:
        """The only case that collapses: the producer built the same document.

        A later build time does not split it; `occurred_at` is kept out of the
        stored payload.
        """
        first = pull_request_run_event()
        second = pull_request_run_event()
        second["occurred_at"] = "2026-12-29T03:14:15Z"

        accepted = self.ingest(first)
        repeated = self.ingest(second)

        self.assertEqual("accepted", accepted.status)
        self.assertEqual("duplicate", repeated.status)
        self.assertEqual(accepted.record_id, repeated.record_id)
        self.assertEqual(1, len(self.records()))

    def test_one_fingerprint_from_two_runs_is_two_records_not_one(self) -> None:
        """The actual behaviour: a shared failure fingerprint does not collapse.

        The fingerprint is inside the payload whose hash is part of the record
        identity, beside everything else the two runs do not share.
        """
        from_pull_request = self.ingest(pull_request_run_event())
        from_nightly = self.ingest(nightly_run_event())

        self.assertEqual("accepted", from_pull_request.status)
        self.assertEqual("accepted", from_nightly.status)
        self.assertNotEqual(from_pull_request.record_id, from_nightly.record_id)
        self.assertEqual(2, len(self.records()))

    def test_one_event_id_does_not_collapse_two_runs_either(self) -> None:
        """Even under one producer event id, run-derived hashes split the pair."""
        first = pull_request_run_event()
        second = with_other_run_provenance(first)
        self.assertEqual(first["event_id"], second["event_id"])

        from_pull_request = self.ingest(first)
        from_nightly = self.ingest(second)

        self.assertEqual("accepted", from_pull_request.status)
        self.assertEqual("accepted", from_nightly.status)
        self.assertNotEqual(from_pull_request.record_id, from_nightly.record_id)
        self.assertEqual(2, len(self.records()))

    def test_the_two_records_count_as_two_occurrences_of_one_failure(self) -> None:
        """What forwarding both does when neither event states its stage.

        The learning projection does recognise the pair as one kind of failure
        in one repository: one recurrence fingerprint, one scope. It still
        counts two occurrences, because a feedback event is counted once per
        record (`analytics/metrics.py` `occurrence_count`) and an event that
        states no stage is counted as default-branch.
        """
        observations = self.observations(
            self.ingest(pull_request_run_event()),
            self.ingest(nightly_run_event()),
        )

        self.assertEqual(2, len(observations))
        self.assertEqual(1, len({item.recurrence_fingerprint for item in observations}))
        self.assertEqual(1, len({item.occurrence_scope for item in observations}))
        self.assertEqual(2, len({item.record_id for item in observations}))
        self.assertEqual(2, occurrence_count(observations))

        rows = recurrence_rows(observations)
        self.assertEqual(1, len(rows))
        self.assertEqual(2, rows[0]["occurrence_count"])

    def test_with_stated_stages_the_pair_is_one_occurrence_and_one_beside_it(
        self,
    ) -> None:
        """ADR-INTEL-037: still two records, no longer two occurrences.

        Identity is untouched: the stage is one more field in the stored
        payload, so the two events stay two records. The recurrence report now
        counts the nightly one only. The pull-request one is in the stage
        report, beside it.
        """
        from_pull_request = pull_request_run_event()
        from_pull_request["observed_stage"] = "pull_request"
        from_nightly = nightly_run_event()
        from_nightly["observed_stage"] = "schedule"

        first = self.ingest(from_pull_request)
        second = self.ingest(from_nightly)
        self.assertNotEqual(first.record_id, second.record_id)
        self.assertEqual(2, len(self.records()))
        observations = self.observations(first, second)

        self.assertEqual(
            ["pull_request", "schedule"],
            [item.observed_stage for item in observations],
        )
        self.assertEqual(1, len({item.recurrence_fingerprint for item in observations}))

        (row,) = recurrence_rows(observations)
        self.assertEqual(1, row["occurrence_count"])
        (staged,) = stage_recurrence_rows(observations)
        self.assertEqual(1, staged["default_branch_occurrence_count"])
        self.assertEqual(1, staged["pre_merge_occurrence_count"])
        self.assertEqual("both", staged["stage_presence"])


if __name__ == "__main__":
    unittest.main()
