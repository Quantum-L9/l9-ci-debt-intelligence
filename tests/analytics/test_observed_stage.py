"""Pre-merge failures are counted beside the default-branch figures, never in them.

ADR-INTEL-037. Until 2026-12-29 every feedback event came from a nightly run,
and the corpus counts one event as one occurrence. Once failed pull-request runs
are forwarded, one pull request pushed five times with the same failing test is
five events. Added into `occurrence_count` they would rank prevention by how
often somebody pushed, against a baseline that has only ever held nightly
failures.

So every figure that existed before the stage was carried is computed from
default-branch observations only: stated `push`, `schedule` or `manual`, or not
stated at all. For a corpus in which nothing states a stage that is every
observation, and each figure, each report hash and the analysis run identity
are what they were. The pre-merge figures are reported beside them, in
`stage-recurrence-report.json`.

The first class proves the rule on observations. The second proves it through
the store, the snapshot and the reports, and pins the identities base main
b134067 produced for a corpus that states no stage.
"""

from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
from jsonschema import Draft202012Validator

from l9_debt_intelligence.analytics.builder import build_analytics
from l9_debt_intelligence.analytics.metrics import (
    cooccurrence_rows,
    default_branch_observations,
    effectiveness_rows,
    effort_rows,
    occurrence_count,
    recurrence_rows,
    stage_recurrence_rows,
)
from l9_debt_intelligence.analytics.models import LearningObservation
from l9_debt_intelligence.analytics.projection import load_observations
from l9_debt_intelligence.analytics.verify import verify_analytics
from l9_debt_intelligence.ingestion.resolver_feedback import ResolverFeedbackAdapter
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.snapshots.builder import build_snapshot
from l9_debt_intelligence.snapshots.duckdb_projection import create_projection
from l9_debt_intelligence.snapshots.verify import verify_snapshot

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "schemas/intelligence"
FEEDBACK = ROOT / "tests/fixtures/producers/valid-resolver-feedback.json"
BUNDLE = ROOT / "tests/fixtures/producers/valid-sdk-finding-bundle.json"
FOUR_REPORTS = {
    "recurrence": "recurrence-report.json",
    "cooccurrence": "cooccurrence-matrix.json",
    "effort": "effort-atlas.json",
    "effectiveness": "rule-effectiveness.json",
}
STAGE_REPORT = "stage-recurrence-report.json"

# What base main b134067 built, before this change, for the legacy corpus below
# (two feedback events of one failure from two runs, and one finding bundle;
# none states a stage).
BASE_SNAPSHOT_ID = "cs_2ee61cb32c1a8b8035f52e7e3321a4a9476865797707e909d7eea6283fa21335"
BASE_SNAPSHOT_OUTPUT_HASH = (
    "caf5c570ebb031eb4d0453931102a451264d5e597a8c2ab0ab7fe8a736c799ce"
)
BASE_ANALYSIS_RUN_ID = (
    "ar_a145015800d4bf6aec99f5e9e050e70e8015904a3300a332bdcd4b4ed11e3656"
)
BASE_ANALYSIS_OUTPUT_HASH = (
    "3da4332f32765531b83ecbb831fce0ac63607dda64e891eeaa2b5eaab7c83e0f"
)
BASE_REPORT_HASHES = {
    "cooccurrence": "31ac1ff443a78047f67a698f19e15f954290dc7f0639b5d764ca8be55a5749da",
    "effectiveness": "718ad5a1fcdc84c900b401dae797d58aa80d5ea3efd21a11989e8ccf9236d90a",
    "effort": "bfba5d708ba5b352a99760eca166a3db8922fa7aec373fb60d97638ae42003f7",
    "recurrence": "8585ba22b74d6f4e118007844e382c2e37dc171854782816e29ad1a7388a0f8f",
}


def observation(
    record: str,
    *,
    stage: str | None = None,
    fingerprint: str = "1",
    scope: str = "repository_" + "a" * 64,
    validation: str | None = "failed",
    contract: str = "l9.intelligence-feedback-event/v1",
) -> LearningObservation:
    return LearningObservation(
        record_id="cr_" + hashlib.sha256(record.encode()).hexdigest(),
        producer_id="Quantum-L9/l9-ci-debt-resolver",
        event_class="verification_outcome",
        producer_contract=contract,
        occurrence_scope=scope,
        recurrence_fingerprint=fingerprint * 64,
        remediation_class="bounded_source",
        validation_outcome=validation,
        observed_stage=stage,
    )


def existing_figures(
    observations: list[LearningObservation],
) -> dict[str, list[dict[str, object]]]:
    """Every row of every report that existed before the stage was carried."""
    return {
        "recurrence": recurrence_rows(observations),
        "cooccurrence": cooccurrence_rows(observations),
        "effort": effort_rows(observations),
        "effectiveness": effectiveness_rows(observations),
    }


class StageCountingTests(unittest.TestCase):
    def legacy_and_nightly(self) -> list[LearningObservation]:
        other = "repository_" + "b" * 64
        return [
            observation("legacy-1"),
            observation("legacy-2", validation="passed"),
            observation("nightly-1", stage="schedule"),
            observation("nightly-2", stage="schedule", scope=other),
            observation("second-kind", stage="schedule", fingerprint="2"),
        ]

    def test_a_corpus_with_no_pre_merge_stage_counts_as_it_did(self) -> None:
        """Not stated and `schedule` are both default-branch: today's numbers."""
        observations = self.legacy_and_nightly()
        unstaged = [replace(item, observed_stage=None) for item in observations]
        self.assertEqual(existing_figures(unstaged), existing_figures(observations))
        rows = recurrence_rows(observations)
        self.assertEqual([4, 1], [row["occurrence_count"] for row in rows])
        self.assertEqual(2, rows[0]["distinct_scope_count"])

    def test_pull_request_events_change_only_the_pre_merge_figures(self) -> None:
        """One pull request pushed five times is five pre-merge occurrences."""
        before = self.legacy_and_nightly()
        pushes = [
            observation(f"push-{number}", stage="pull_request") for number in range(5)
        ]
        after = before + pushes

        self.assertEqual(existing_figures(before), existing_figures(after))

        (first, second) = stage_recurrence_rows(after)
        (was_first, was_second) = stage_recurrence_rows(before)
        self.assertEqual(4, first["default_branch_occurrence_count"])
        self.assertEqual(
            was_first["default_branch_occurrence_count"],
            first["default_branch_occurrence_count"],
        )
        self.assertEqual(0, was_first["pre_merge_occurrence_count"])
        self.assertEqual(5, first["pre_merge_occurrence_count"])
        self.assertEqual("default_branch_only", was_first["stage_presence"])
        self.assertEqual("both", first["stage_presence"])
        self.assertEqual(was_second, second)

    def test_the_default_branch_count_is_the_recurrence_reports_count(self) -> None:
        observations = self.legacy_and_nightly() + [
            observation("pr", stage="pull_request"),
            observation("queue", stage="merge_group", fingerprint="2"),
        ]
        recurrence = {
            (row["recurrence_fingerprint"], row["event_class"]): row["occurrence_count"]
            for row in recurrence_rows(observations)
        }
        staged = {
            (row["recurrence_fingerprint"], row["event_class"]): row[
                "default_branch_occurrence_count"
            ]
            for row in stage_recurrence_rows(observations)
        }
        self.assertEqual(recurrence, staged)

    def test_the_breakdown_names_every_stage_and_adds_up(self) -> None:
        observations = [
            observation("a", stage="pull_request"),
            observation("b", stage="pull_request"),
            observation("c", stage="merge_group"),
            observation("d", stage="push"),
            observation("e", stage="schedule"),
            observation("f", stage="schedule"),
            observation("g", stage="schedule"),
            observation("h", stage="manual"),
            observation("i"),
            observation("j"),
        ]
        (row,) = stage_recurrence_rows(observations)
        self.assertEqual(
            {
                "pull_request": 2,
                "merge_group": 1,
                "push": 1,
                "schedule": 3,
                "manual": 1,
                "not_stated": 2,
            },
            row["stage_occurrence_counts"],
        )
        self.assertEqual(3, row["pre_merge_occurrence_count"])
        self.assertEqual(7, row["default_branch_occurrence_count"])
        self.assertEqual("both", row["stage_presence"])
        (recurrence,) = recurrence_rows(observations)
        self.assertEqual(7, recurrence["occurrence_count"])

    def test_a_failure_seen_only_before_merge_has_no_recurrence_row(self) -> None:
        """Caught on the pull request and never seen on the default branch."""
        observations = [
            observation("nightly", stage="schedule"),
            observation("caught-1", stage="pull_request", fingerprint="3"),
            observation("caught-2", stage="merge_group", fingerprint="3"),
        ]
        self.assertEqual(
            ["1" * 64],
            [row["recurrence_fingerprint"] for row in recurrence_rows(observations)],
        )
        by_fingerprint = {
            row["recurrence_fingerprint"]: row
            for row in stage_recurrence_rows(observations)
        }
        caught = by_fingerprint["3" * 64]
        self.assertEqual("pre_merge_only", caught["stage_presence"])
        self.assertEqual(0, caught["default_branch_occurrence_count"])
        self.assertEqual(2, caught["pre_merge_occurrence_count"])
        self.assertEqual(
            "default_branch_only", by_fingerprint["1" * 64]["stage_presence"]
        )

    def test_a_failed_pull_request_run_does_not_lower_the_success_ratio(self) -> None:
        """The unattributed bucket is what candidate scoring falls back to."""
        nightly = [
            observation("fixed", stage="schedule", validation="passed"),
            observation("open", stage="schedule", validation="failed"),
        ]
        pushes = [
            observation(f"red-{number}", stage="pull_request", validation="failed")
            for number in range(8)
        ]
        (before,) = effectiveness_rows(nightly)
        (after,) = effectiveness_rows(nightly + pushes)
        self.assertEqual(0.5, before["success_ratio"])
        self.assertEqual(before, after)

    def test_a_census_has_no_stage_and_stays_a_census(self) -> None:
        """A finding bundle states no stage; its count is its largest census."""
        census = [
            observation(record, contract="l9.finding-bundle/v1")
            for record in ("scan-1", "scan-1", "scan-2", "scan-2", "scan-2")
        ]
        observations = [*census, observation("pr", stage="pull_request")]
        (row,) = stage_recurrence_rows(observations)
        self.assertEqual(3, occurrence_count(census))
        self.assertEqual(3, row["default_branch_occurrence_count"])
        self.assertEqual(3, row["stage_occurrence_counts"]["not_stated"])
        self.assertEqual(1, row["pre_merge_occurrence_count"])

    def test_default_branch_is_everything_not_stated_to_be_pre_merge(self) -> None:
        stages = ("pull_request", "merge_group", "push", "schedule", "manual", None)
        kept = default_branch_observations(
            [observation(str(stage), stage=stage) for stage in stages]
        )
        self.assertEqual(
            ["push", "schedule", "manual", None],
            [item.observed_stage for item in kept],
        )


def _hex(label: str) -> str:
    return hashlib.sha256(label.encode()).hexdigest()


def feedback_event(label: str | None, stage: str | None = None) -> dict[str, Any]:
    """The Resolver fixture, optionally as another run of the same failure."""
    document: dict[str, Any] = json.loads(FEEDBACK.read_text("utf-8"))
    if label is not None:
        document = copy.deepcopy(document)
        provenance = document["provenance"]
        for field in ("attempt_id_hash", "rerun_id_hash", "snapshot_id_hash"):
            provenance[field] = _hex(f"{label}:{field}")
        provenance["evidence_id_hashes"] = [_hex(f"{label}:evidence")]
        digest = _hex(f"{label}:event")
        document["event_id"] = f"feedback_event_{digest}"
        document["idempotency_key"] = f"feedback_idempotency_{digest}"
    if stage is not None:
        document["observed_stage"] = stage
    return document


def fixed_clock() -> dt.datetime:
    return dt.datetime(2026, 12, 29, 12, 0, tzinfo=dt.UTC)


class StagePipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def build(self, name: str, events: list[dict[str, Any]]) -> dict[str, Any]:
        """Ingest the legacy corpus plus ``events``; snapshot and analyse it."""
        root = self.root / name
        service = IngestionService(
            event_schema=SCHEMAS / "corpus-event.schema.json",
            compatibility_registry=ROOT / ".l9/producer-compatibility.json",
            storage_root=root / "store",
            clock=fixed_clock,
        )
        adapter = ResolverFeedbackAdapter()
        legacy = [feedback_event(None), feedback_event("nightly-run")]
        for document in legacy + events:
            result = service.ingest(adapter.project(document))
            self.assertEqual("accepted", result.status)
        bundle = json.loads(BUNDLE.read_text("utf-8"))
        self.assertEqual("accepted", service.ingest(bundle).status)
        snapshot = build_snapshot(
            storage_root=root / "store",
            snapshots_root=root / "snapshots",
            clock=fixed_clock,
        )
        analysis = build_analytics(
            snapshot_path=snapshot.snapshot_path,
            analytics_root=root / "analytics",
        )
        path = Path(analysis["analysis_path"])
        return {
            "snapshot": snapshot,
            "analysis": analysis,
            "path": path,
            "manifest": json.loads((path / "manifest.json").read_text("utf-8")),
        }

    def report(self, built: dict[str, Any], filename: str) -> dict[str, Any]:
        document: dict[str, Any] = json.loads(
            (built["path"] / filename).read_text("utf-8")
        )
        return document

    def pull_request_pushes(self, count: int) -> list[dict[str, Any]]:
        return [
            feedback_event(f"pull-request-push-{number}", "pull_request")
            for number in range(count)
        ]

    def test_a_corpus_that_states_no_stage_is_identified_as_it_was(self) -> None:
        """Snapshot, reports and analysis run: the identities of b134067."""
        built = self.build("legacy", [])
        manifest = built["manifest"]

        self.assertEqual(BASE_SNAPSHOT_ID, built["snapshot"].snapshot_id)
        self.assertEqual(
            BASE_SNAPSHOT_OUTPUT_HASH, built["snapshot"].deterministic_output_hash
        )
        self.assertEqual(BASE_ANALYSIS_RUN_ID, manifest["analysis_run_id"])
        self.assertEqual(
            BASE_ANALYSIS_OUTPUT_HASH, manifest["deterministic_output_hash"]
        )
        self.assertEqual(BASE_REPORT_HASHES, manifest["report_hashes"])
        self.assertEqual(3, manifest["observation_count"])
        self.assertNotIn("pre_merge_observation_count", manifest)
        self.assertFalse((built["path"] / STAGE_REPORT).exists())
        verification = verify_analytics(built["path"])
        self.assertEqual(4, verification["verified_report_count"])
        for partition in built["snapshot"].snapshot_path.rglob("*.parquet"):
            self.assertNotIn("observed_stage", pq.read_schema(partition).names)

    def test_pull_request_events_leave_every_existing_figure_as_it_was(self) -> None:
        """The invariant, through the store, the snapshot and the reports."""
        before = self.build("legacy", [])
        after = self.build("harvested", self.pull_request_pushes(5))

        self.assertNotEqual(
            before["snapshot"].snapshot_id, after["snapshot"].snapshot_id
        )
        for name, filename in FOUR_REPORTS.items():
            with self.subTest(report=name):
                was = self.report(before, filename)
                now = self.report(after, filename)
                self.assertEqual(was["rows"], now["rows"])
                self.assertEqual(was["limitations"], now["limitations"])
        self.assertEqual(
            before["manifest"]["observation_count"],
            after["manifest"]["observation_count"],
        )
        self.assertEqual(
            before["manifest"]["limitations"], after["manifest"]["limitations"]
        )
        self.assertEqual(5, after["manifest"]["pre_merge_observation_count"])

        feedback = [
            row
            for row in self.report(after, STAGE_REPORT)["rows"]
            if row["event_class"] == "verification_outcome"
        ]
        (row,) = feedback
        self.assertEqual(2, row["default_branch_occurrence_count"])
        self.assertEqual(5, row["pre_merge_occurrence_count"])
        self.assertEqual(5, row["stage_occurrence_counts"]["pull_request"])
        self.assertEqual(2, row["stage_occurrence_counts"]["not_stated"])
        self.assertEqual("both", row["stage_presence"])

    def test_the_stage_report_and_manifest_satisfy_their_schemas(self) -> None:
        built = self.build(
            "mixed",
            [
                *self.pull_request_pushes(2),
                feedback_event("queue", "merge_group"),
                feedback_event("merge", "push"),
                feedback_event("night", "schedule"),
                feedback_event("dispatch", "manual"),
            ],
        )
        for filename, schema in (
            (STAGE_REPORT, "stage-recurrence-report.schema.json"),
            ("manifest.json", "analysis-manifest.schema.json"),
        ):
            with self.subTest(document=filename):
                validator = Draft202012Validator(
                    json.loads((SCHEMAS / schema).read_text("utf-8"))
                )
                self.assertEqual(
                    [], list(validator.iter_errors(self.report(built, filename)))
                )
        report = self.report(built, STAGE_REPORT)
        self.assertEqual("l9.stage-recurrence-report/v1", report["schema_version"])
        self.assertEqual(built["snapshot"].snapshot_id, report["source_snapshot_id"])
        self.assertEqual(
            [
                "observed_stage not stated for some observations; they are "
                "counted as default-branch"
            ],
            report["limitations"],
        )
        (row,) = [
            row
            for row in report["rows"]
            if row["event_class"] == "verification_outcome"
        ]
        self.assertEqual(
            {
                "pull_request": 2,
                "merge_group": 1,
                "push": 1,
                "schedule": 1,
                "manual": 1,
                "not_stated": 2,
            },
            row["stage_occurrence_counts"],
        )
        self.assertEqual(3, row["pre_merge_occurrence_count"])
        self.assertEqual(5, row["default_branch_occurrence_count"])
        self.assertEqual(3, built["manifest"]["pre_merge_observation_count"])
        # Three more default-branch feedback events than the legacy corpus.
        self.assertEqual(6, built["manifest"]["observation_count"])
        (recurrence,) = [
            row
            for row in self.report(built, "recurrence-report.json")["rows"]
            if row["event_class"] == "verification_outcome"
        ]
        self.assertEqual(5, recurrence["occurrence_count"])

    def test_a_staged_analysis_is_reproducible_and_verifiable(self) -> None:
        built = self.build("harvested", self.pull_request_pushes(2))
        again = build_analytics(
            snapshot_path=built["snapshot"].snapshot_path,
            analytics_root=self.root / "harvested" / "analytics",
        )
        self.assertEqual(built["analysis"], again)
        self.assertIn("stage_recurrence", built["manifest"]["report_hashes"])
        verification = verify_analytics(built["path"])
        self.assertEqual("valid", verification["status"])
        self.assertEqual(5, verification["verified_report_count"])

    def test_a_stage_report_the_manifest_does_not_hash_is_refused(self) -> None:
        legacy = self.build("legacy", [])
        staged = self.build("harvested", self.pull_request_pushes(1))
        (legacy["path"] / STAGE_REPORT).write_bytes(
            (staged["path"] / STAGE_REPORT).read_bytes()
        )
        with self.assertRaises(RuntimeError):
            verify_analytics(legacy["path"])

    def test_a_hashed_stage_report_that_is_missing_or_changed_is_refused(self) -> None:
        staged = self.build("harvested", self.pull_request_pushes(1))
        path = staged["path"] / STAGE_REPORT
        original = path.read_bytes()
        document = json.loads(original)
        document["rows"][0]["pre_merge_occurrence_count"] += 1
        path.write_text(json.dumps(document), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            verify_analytics(staged["path"])
        path.unlink()
        with self.assertRaises(RuntimeError):
            verify_analytics(staged["path"])

    def test_the_snapshot_carries_the_stage_only_where_it_is_stated(self) -> None:
        """A partition where no row states a stage is written as it always was."""
        legacy = self.build("legacy", [])
        staged = self.build("harvested", self.pull_request_pushes(2))
        self.assertEqual(
            "valid", verify_snapshot(staged["snapshot"].snapshot_path)["status"]
        )

        def partitions(built: dict[str, Any]) -> dict[str, dict[str, Any]]:
            manifest = json.loads(built["snapshot"].manifest_path.read_text("utf-8"))
            return {item["relative_path"]: item for item in manifest["partitions"]}

        was, now = partitions(legacy), partitions(staged)
        self.assertEqual(set(was), set(now))
        for relative_path, entry in now.items():
            names = pq.read_schema(
                staged["snapshot"].snapshot_path / relative_path
            ).names
            with self.subTest(partition=relative_path):
                if "static_finding" in relative_path:
                    self.assertNotIn("observed_stage", names)
                    self.assertEqual(
                        was[relative_path]["content_sha256"],
                        entry["content_sha256"],
                    )
                else:
                    self.assertEqual("observed_stage", names[-1])

        observations = load_observations(staged["snapshot"].snapshot_path)
        self.assertEqual(
            {"pull_request": 2, None: 3},
            {
                stage: sum(1 for item in observations if item.observed_stage == stage)
                for stage in {item.observed_stage for item in observations}
            },
        )

    def test_the_local_projection_reads_partitions_with_and_without_a_stage(
        self,
    ) -> None:
        import duckdb

        staged = self.build("harvested", self.pull_request_pushes(2))
        database = create_projection(
            snapshot_path=staged["snapshot"].snapshot_path,
            database_path=self.root / "projection.duckdb",
        )
        connection = duckdb.connect(str(database), read_only=True)
        try:
            rows = connection.execute(
                "SELECT observed_stage, count(*) FROM corpus_records "
                "GROUP BY observed_stage"
            ).fetchall()
        finally:
            connection.close()
        self.assertEqual({("pull_request", 2), (None, 3)}, set(rows))


if __name__ == "__main__":
    unittest.main()
