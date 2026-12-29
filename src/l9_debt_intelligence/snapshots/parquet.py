from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from l9_debt_intelligence.contracts.canonical import canonical_json
from l9_debt_intelligence.contracts.learning_columns import (
    INTEGER_COLUMNS,
    LEARNING_COLUMNS,
    SPARSE_COLUMNS,
)

from .hashing import sha256_bytes
from .models import PartitionPlan, SnapshotRecord

_RECORD_COLUMNS: tuple[tuple[str, pa.DataType, bool], ...] = (
    ("record_id", pa.string(), False),
    ("source_event_id", pa.string(), False),
    ("producer_id", pa.string(), False),
    ("event_class", pa.string(), False),
    ("lifecycle_state", pa.string(), False),
    ("redaction_status", pa.string(), False),
    ("producer_contract", pa.string(), False),
    ("payload_content_hash", pa.string(), False),
    ("limitations_json", pa.string(), False),
    ("superseded_by", pa.string(), True),
    ("source_record_hash", pa.string(), False),
)

# A partition holds one row per stored row a record contributes, not one row per
# record. The record's own provenance columns come first and repeat across them;
# the rest are the column contract in `contracts.learning_columns`, appended in
# its declared order and written here without being interpreted -- this phase
# excludes the metrics derived from them.
#
# Analytics has always read those columns off these rows. This schema never
# carried them, so every fallback in that reader fired for every record from
# every producer and a record describing many findings collapsed to one opaque
# row.
#
# All of them are nullable by design. A static finding knows its rule and its
# file and nothing about repair effort or false-positive disposition; those
# arrive from other producers. An explicit null is the honest representation and
# the analytical rules forbid converting a missing value to zero.
SCHEMA = pa.schema(
    [
        pa.field(name, kind, nullable=nullable)
        for name, kind, nullable in _RECORD_COLUMNS
    ]
    + [
        pa.field(
            name,
            pa.int64() if name in INTEGER_COLUMNS else pa.string(),
            nullable=True,
        )
        for name in LEARNING_COLUMNS
    ]
)


def partition_row_count(plan: PartitionPlan) -> int:
    """Parquet rows this plan will write.

    One per stored row, and one for a record that has none, so a record never
    disappears from a snapshot because its derived rows are missing.
    """
    return sum(max(1, len(record.observations)) for record in plan.records)


def _rows(record: SnapshotRecord) -> list[Mapping[str, Any] | None]:
    return list(record.observations) if record.observations else [None]


def _stated_sparse_columns(plan: PartitionPlan) -> tuple[str, ...]:
    """The sparse columns at least one row of this plan states, in contract order.

    A column no row states is not written at all, so a partition over records
    that state none has the schema, the rows and the content hash it had before
    the column contract gained sparse columns.
    """
    return tuple(
        name
        for name in SPARSE_COLUMNS
        if any(
            row is not None and row.get(name) is not None
            for record in plan.records
            for row in _rows(record)
        )
    )


def write_partition(
    destination: Path,
    plan: PartitionPlan,
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    sparse = _stated_sparse_columns(plan)
    schema = SCHEMA
    for name in sparse:
        schema = schema.append(pa.field(name, pa.string(), nullable=True))
    columns: dict[str, list[object]] = {name: [] for name in schema.names}
    for record in plan.records:
        for row in _rows(record):
            for name, _kind, _nullable in _RECORD_COLUMNS:
                columns[name].append(getattr(record, name))
            for name in LEARNING_COLUMNS + sparse:
                columns[name].append(row.get(name) if row is not None else None)
    table = pa.Table.from_pydict(columns, schema=schema)
    pq.write_table(
        table,
        destination,
        compression="zstd",
        use_dictionary=False,
        write_statistics=True,
        data_page_version="1.0",
        version="2.6",
        row_group_size=max(1, table.num_rows),
        store_schema=True,
    )


def partition_content_hash(path: Path) -> str:
    """SHA-256 of a partition's logical content, independent of its writer.

    A Parquet file's bytes carry the writing library in the footer's
    `created_by` string, and its encoder may lay out pages differently from one
    release to the next. Neither is snapshot content: the snapshot contract
    lists the pyarrow version as informational build metadata only. Hashing the
    file bytes into the deterministic output hash therefore let two identical
    corpora collide under different pyarrow releases. This hashes what the file
    says -- its schema and its rows, in row order -- and nothing about how it
    was encoded.
    """
    table = pq.read_table(path)
    document = {
        "schema": [
            {
                "name": field.name,
                "type": str(field.type),
                "nullable": field.nullable,
            }
            for field in table.schema
        ],
        "rows": table.to_pylist(),
    }
    return sha256_bytes(canonical_json(document))
