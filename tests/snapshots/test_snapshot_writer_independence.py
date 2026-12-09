"""The deterministic output hash does not depend on the Parquet writer.

`.l9/snapshot-contract.yaml` lists `pyarrow_version` under
`build_metadata.informational_only` and requires that identical inputs resolve
to the same snapshot identity and logical manifest. A Parquet footer names its
writer in `created_by`, so hashing file bytes into the deterministic output
hash made a rebuild under another pyarrow release raise SnapshotCollisionError
for the same corpus. These tests rebuild with a different `created_by` and
require the same hash, no collision, and a verifiable snapshot.
"""

from __future__ import annotations

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pyarrow.parquet as pq

from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.snapshots import builder as builder_module
from l9_debt_intelligence.snapshots.builder import build_snapshot
from l9_debt_intelligence.snapshots.errors import SnapshotVerificationError
from l9_debt_intelligence.snapshots.hashing import sha256_file
from l9_debt_intelligence.snapshots.models import PartitionPlan
from l9_debt_intelligence.snapshots.parquet import write_partition
from l9_debt_intelligence.snapshots.verify import verify_snapshot

ROOT = Path(__file__).resolve().parents[2]


def fixed_clock() -> dt.datetime:
    return dt.datetime(2026, 7, 17, 12, 0, tzinfo=dt.UTC)


def _foreign_writer(destination: Path, plan: PartitionPlan) -> None:
    """Write the partition, then stamp it as written by another library.

    The replacement has the same length as the original, so the Thrift footer
    stays well-formed and the file stays readable; only the writer string and
    therefore the file bytes differ.
    """
    write_partition(destination, plan)
    original = pq.ParquetFile(destination).metadata.created_by.encode("utf-8")
    foreign = b"x" * len(original)
    data = destination.read_bytes()
    assert data.count(original) == 1, "created_by must appear exactly once"
    destination.write_bytes(data.replace(original, foreign))
    assert pq.ParquetFile(destination).metadata.created_by == foreign.decode()


class SnapshotWriterIndependenceTests(unittest.TestCase):
    def ingest(self, storage: Path) -> None:
        service = IngestionService(
            event_schema=ROOT / "schemas/intelligence/corpus-event.schema.json",
            compatibility_registry=ROOT / ".l9/producer-compatibility.json",
            storage_root=storage,
            clock=fixed_clock,
        )
        event = json.loads(
            (ROOT / "tests/fixtures/producers/valid-sdk-finding-bundle.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual("accepted", service.ingest(event).status)

    def test_hash_is_independent_of_created_by(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            storage = root / "ingestion"
            self.ingest(storage)
            native = build_snapshot(
                storage_root=storage,
                snapshots_root=root / "native",
                clock=fixed_clock,
            )
            with mock.patch.object(builder_module, "write_partition", _foreign_writer):
                foreign = build_snapshot(
                    storage_root=storage,
                    snapshots_root=root / "foreign",
                    clock=fixed_clock,
                )
            native_files = sorted(native.snapshot_path.rglob("*.parquet"))
            foreign_files = sorted(foreign.snapshot_path.rglob("*.parquet"))
            self.assertTrue(native_files)
            # The precondition the test depends on: the bytes really differ.
            self.assertNotEqual(
                [sha256_file(path) for path in native_files],
                [sha256_file(path) for path in foreign_files],
            )
            self.assertEqual(native.snapshot_id, foreign.snapshot_id)
            self.assertEqual(
                native.deterministic_output_hash,
                foreign.deterministic_output_hash,
            )
            self.assertEqual("valid", verify_snapshot(native.snapshot_path)["status"])
            self.assertEqual("valid", verify_snapshot(foreign.snapshot_path)["status"])

    def test_rebuild_under_another_writer_does_not_collide(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            storage = root / "ingestion"
            snapshots = root / "snapshots"
            self.ingest(storage)
            first = build_snapshot(
                storage_root=storage, snapshots_root=snapshots, clock=fixed_clock
            )
            with mock.patch.object(builder_module, "write_partition", _foreign_writer):
                again = build_snapshot(
                    storage_root=storage, snapshots_root=snapshots, clock=fixed_clock
                )
            self.assertEqual(
                first.deterministic_output_hash, again.deterministic_output_hash
            )
            self.assertEqual("valid", verify_snapshot(first.snapshot_path)["status"])

    def test_changed_content_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            storage = root / "ingestion"
            self.ingest(storage)
            result = build_snapshot(
                storage_root=storage,
                snapshots_root=root / "snapshots",
                clock=fixed_clock,
            )
            manifest_path = result.manifest_path
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["partitions"][0]["content_sha256"] = "0" * 64
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(
                SnapshotVerificationError, "partition content hash mismatch"
            ):
                verify_snapshot(result.snapshot_path)

    def test_legacy_manifest_without_content_hash_still_verifies(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            storage = root / "ingestion"
            self.ingest(storage)
            result = build_snapshot(
                storage_root=storage,
                snapshots_root=root / "snapshots",
                clock=fixed_clock,
            )
            manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
            for entry in manifest["partitions"]:
                del entry["content_sha256"]
            from l9_debt_intelligence.contracts.canonical import canonical_json
            from l9_debt_intelligence.snapshots.hashing import sha256_bytes

            legacy = {
                key: manifest[key]
                for key in (
                    "snapshot_id",
                    "format_version",
                    "sdk_contract_version",
                    "record_count",
                    "observation_count",
                    "partition_count",
                    "source_record_set_hash",
                    "partitions",
                    "limitations",
                )
            }
            manifest["deterministic_output_hash"] = sha256_bytes(canonical_json(legacy))
            result.manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            self.assertEqual("valid", verify_snapshot(result.snapshot_path)["status"])


if __name__ == "__main__":
    unittest.main()
