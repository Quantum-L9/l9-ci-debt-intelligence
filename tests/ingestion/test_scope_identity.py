"""A raw repository identity must never reach a snapshot.

`_scope` copied `payload.repository_pseudonym` into `occurrence_scope` whatever
it held. The LSP telemetry consumer schema admits additional properties, and
LSP telemetry has no projector of its own, so a telemetry event carrying
`repository_pseudonym: "Acme-Corp/private-repo"` was accepted and its raw
`owner/name` became a snapshot `occurrence_scope` (AGENTS.md INTEL-P5: never
distribute repository identities).

Observations are persisted at ingestion (`IngestionService._project_learning`),
so the guard is applied twice: the projector refuses to emit a raw identity,
and the column contract refuses one already on disk when a snapshot is built.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
from jsonschema import Draft202012Validator

from l9_debt_intelligence.contracts.learning_columns import (
    LearningColumnError,
    coerce_row,
)
from l9_debt_intelligence.ingestion.learning import LearningProjector
from l9_debt_intelligence.ingestion.lsp_telemetry import LspTelemetryAdapter
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.snapshots.builder import build_snapshot
from l9_debt_intelligence.snapshots.errors import SnapshotError
from tests.ingestion.test_http_ingress_telemetry import telemetry_event

ROOT = Path(__file__).resolve().parents[2]
RAW = "Acme-Corp/private-repo"
RECORD_ID = "cr_" + "a" * 64
PSEUDONYM = "repository_" + "c" * 64
SCHEMA = ROOT / "schemas/intelligence/learning-observation.schema.json"


def _service(root: Path) -> IngestionService:
    return IngestionService(
        event_schema=ROOT / "schemas/intelligence/corpus-event.schema.json",
        compatibility_registry=ROOT / ".l9/producer-compatibility.json",
        storage_root=root / "store",
    )


def _telemetry(repository: str | None) -> dict[str, Any]:
    document = telemetry_event()
    if repository is not None:
        document["repository_pseudonym"] = repository
    return LspTelemetryAdapter().project(document)


def _snapshot_rows(root: Path) -> list[dict[str, Any]]:
    snapshot = build_snapshot(
        storage_root=root / "store", snapshots_root=root / "snapshots"
    )
    rows: list[dict[str, Any]] = []
    for partition in sorted(Path(snapshot.snapshot_path).rglob("*.parquet")):
        rows.extend(pq.read_table(partition).to_pylist())
    return rows


class RawIdentityNeverReachesTheSnapshot(unittest.TestCase):
    def test_an_additive_raw_repository_name_is_not_carried(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual("accepted", _service(root).ingest(_telemetry(RAW)).status)
            rows = _snapshot_rows(root)
            self.assertTrue(rows)
            for row in rows:
                self.assertNotIn(RAW, json.dumps(row))
                self.assertTrue(row["occurrence_scope"].startswith("record:cr_"))

    def test_the_limitation_names_the_refusal_not_the_value(self) -> None:
        observations, limitations = LearningProjector().project(
            _telemetry(RAW), record_id=RECORD_ID
        )
        self.assertEqual(f"record:{RECORD_ID}", observations[0]["occurrence_scope"])
        self.assertTrue(any("not a keyed pseudonym" in item for item in limitations))
        self.assertNotIn(RAW, json.dumps([observations, limitations]))

    def test_a_keyed_pseudonym_is_still_the_scope(self) -> None:
        observations, _ = LearningProjector().project(
            _telemetry(PSEUDONYM), record_id=RECORD_ID
        )
        self.assertEqual(PSEUDONYM, observations[0]["occurrence_scope"])


class StoredRowsAreCheckedAtSnapshotTime(unittest.TestCase):
    """A row persisted before the projector refused raw identities."""

    def _row(self, **overrides: Any) -> dict[str, Any]:
        row: dict[str, Any] = {
            "occurrence_scope": PSEUDONYM,
            "recurrence_fingerprint": "f" * 64,
        }
        row.update(overrides)
        return row

    def test_coerce_row_refuses_a_raw_scope_without_echoing_it(self) -> None:
        with self.assertRaises(LearningColumnError) as caught:
            coerce_row(self._row(occurrence_scope=RAW))
        self.assertNotIn(RAW, str(caught.exception))

    def test_coerce_row_refuses_a_raw_repository_identity(self) -> None:
        with self.assertRaises(LearningColumnError):
            coerce_row(self._row(repository_identity=RAW))

    def test_coerce_row_admits_both_legitimate_forms(self) -> None:
        coerce_row(self._row())
        coerce_row(self._row(occurrence_scope=f"record:{RECORD_ID}"))
        coerce_row(self._row(repository_identity=None))

    def test_a_snapshot_over_a_poisoned_store_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            service = _service(root)
            result = service.ingest(_telemetry(None))
            self.assertEqual("accepted", result.status)
            # Rewrite the stored row as an older ingestion would have left it.
            [stored] = sorted((root / "store/observations").glob("cr_*.json"))
            rows = json.loads(stored.read_text(encoding="utf-8"))
            rows[0]["occurrence_scope"] = RAW
            stored.write_text(json.dumps(rows), encoding="utf-8")
            with self.assertRaises(SnapshotError) as caught:
                build_snapshot(
                    storage_root=root / "store",
                    snapshots_root=root / "snapshots",
                )
            self.assertNotIn(RAW, str(caught.exception))


class ObservationSchemaPinsTheScopeForms(unittest.TestCase):
    def setUp(self) -> None:
        self.validator = Draft202012Validator(
            json.loads(SCHEMA.read_text(encoding="utf-8"))
        )

    def _observation(self, **overrides: Any) -> dict[str, Any]:
        observation: dict[str, Any] = {
            "schema_version": "l9.learning-observation/v1",
            "record_id": RECORD_ID,
            "producer_id": "Quantum-L9/l9-ci-debt-lsp",
            "event_class": "editor_diagnostic_outcome",
            "producer_contract": "l9.telemetry-event/v1",
            "occurrence_scope": PSEUDONYM,
            "recurrence_fingerprint": "f" * 64,
        }
        observation.update(overrides)
        return observation

    def test_raw_identities_are_invalid(self) -> None:
        for column in ("occurrence_scope", "repository_identity"):
            with self.subTest(column=column):
                self.assertFalse(
                    self.validator.is_valid(self._observation(**{column: RAW}))
                )

    def test_pseudonym_record_scope_and_null_identity_are_valid(self) -> None:
        for overrides in (
            {},
            {"occurrence_scope": f"record:{RECORD_ID}"},
            {"repository_identity": PSEUDONYM},
            {"repository_identity": None},
        ):
            with self.subTest(overrides=overrides):
                self.assertTrue(self.validator.is_valid(self._observation(**overrides)))


if __name__ == "__main__":
    unittest.main()
