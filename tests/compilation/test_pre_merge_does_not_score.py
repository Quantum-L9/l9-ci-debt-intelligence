"""A failed pull-request run is not an input to candidate scoring.

ADR-INTEL-037. `extract_candidates` reads the recurrence report, the effort
atlas and the rule-effectiveness report. Each is computed from default-branch
observations only, so a pull request pushed many times with one failing test
adds no occurrence, no scope, no failed attempt and no candidate.

The reports below are written by the analytics functions themselves, for the
same default-branch observations with and without pre-merge ones, under one
analysis identity. The compiled candidates must be equal, identity included.
"""

from __future__ import annotations

import hashlib
import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from l9_debt_intelligence.analytics.metrics import (
    effectiveness_rows,
    effort_rows,
    recurrence_rows,
)
from l9_debt_intelligence.analytics.models import LearningObservation
from l9_debt_intelligence.compilation.candidates import extract_candidates


def observation(
    record: str,
    *,
    stage: str | None,
    fingerprint: str = "1",
    scope: str = "a",
    validation: str = "failed",
) -> LearningObservation:
    return LearningObservation(
        record_id="cr_" + hashlib.sha256(record.encode()).hexdigest(),
        producer_id="Quantum-L9/l9-ci-debt-resolver",
        event_class="verification_outcome",
        producer_contract="l9.intelligence-feedback-event/v1",
        occurrence_scope="repository_" + scope * 64,
        recurrence_fingerprint=fingerprint * 64,
        remediation_class="bounded_source",
        validation_outcome=validation,
        observed_stage=stage,
    )


DEFAULT_BRANCH = [
    observation("legacy", stage=None, validation="passed"),
    observation("night-1", stage="schedule", validation="passed"),
    observation("night-2", stage="schedule", scope="b"),
    observation("merge", stage="push", fingerprint="2"),
]
PRE_MERGE = [
    *(
        observation(f"push-{number}", stage="pull_request", scope="c")
        for number in range(9)
    ),
    observation("queue", stage="merge_group", scope="d"),
    # Seen only before merge: no default-branch occurrence, so no candidate.
    observation("caught", stage="pull_request", fingerprint="3"),
]


def candidates(
    directory: Path, observations: list[LearningObservation]
) -> list[dict[str, Any]]:
    directory.mkdir()
    documents = {
        "manifest.json": {
            "source_snapshot_id": "cs_" + "1" * 64,
            "analysis_run_id": "ar_" + "2" * 64,
        },
        "recurrence-report.json": {
            "rows": recurrence_rows(observations),
            "limitations": [],
        },
        "effort-atlas.json": {"rows": effort_rows(observations), "limitations": []},
        "rule-effectiveness.json": {
            "rows": effectiveness_rows(observations),
            "limitations": [],
        },
    }
    for name, document in documents.items():
        (directory / name).write_text(json.dumps(document), encoding="utf-8")
    return extract_candidates(directory)


class PreMergeDoesNotScoreTests(unittest.TestCase):
    def test_pre_merge_events_leave_every_candidate_as_it_was(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            before = candidates(root / "before", DEFAULT_BRANCH)
            after = candidates(root / "after", DEFAULT_BRANCH + PRE_MERGE)

        self.assertEqual(2, len(before))
        self.assertEqual(before, after)
        by_fingerprint = {item["recurrence_fingerprint"]: item for item in after}
        self.assertEqual({"1" * 64, "2" * 64}, set(by_fingerprint))
        self.assertIn(
            "Observed 3 times across 2 distinct scopes.",
            by_fingerprint["1" * 64]["rationale"],
        )

    def test_the_same_events_without_a_stage_would_have_moved_the_score(self) -> None:
        """The control: counted as default-branch, they do change scoring."""
        unstaged = [replace(item, observed_stage=None) for item in PRE_MERGE]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            before = candidates(root / "before", DEFAULT_BRANCH)
            after = candidates(root / "after", DEFAULT_BRANCH + unstaged)

        self.assertEqual(3, len(after))
        self.assertNotEqual(
            {item["recurrence_fingerprint"]: item["score"] for item in before},
            {
                item["recurrence_fingerprint"]: item["score"]
                for item in after
                if item["recurrence_fingerprint"] != "3" * 64
            },
        )


if __name__ == "__main__":
    unittest.main()
