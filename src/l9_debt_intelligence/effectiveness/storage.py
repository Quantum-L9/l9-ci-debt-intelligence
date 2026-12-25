from __future__ import annotations

import fcntl
import json
import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from l9_debt_intelligence.contracts.canonical import canonical_json
from l9_debt_intelligence.snapshots.hashing import (
    namespaced_document_hash,
    sha256_bytes,
)

from .errors import EffectivenessVerificationError, OutcomeIdentityCollision
from .models import Outcome


def _fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


RECOVERY_LOCK = ".recovery.lock"


@contextmanager
def _recovery_lock(directory: Path) -> Iterator[None]:
    """Serialize every read-compare-replace on existing records (interprocess)."""
    descriptor = os.open(directory / RECOVERY_LOCK, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        os.close(descriptor)


def _read_existing(path: Path) -> bytes:
    return path.read_bytes()


def _publish_once(destination: Path, encoded: bytes) -> bool:
    """Publish ``encoded`` at ``destination`` atomically, never in place.

    The bytes are written and fsynced in a temporary file in the same
    directory and then hard-linked to the destination. A link is atomic and
    refuses an existing name, so a reader or a re-drive sees either no record
    or the complete one, never a torn prefix. Returns False when the
    destination already existed.
    """
    descriptor, temporary = tempfile.mkstemp(
        prefix=".tmp-", suffix=".json", dir=destination.parent
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, destination)
        except FileExistsError:
            # Read, compare and complete under one lock: two re-drives of a
            # torn record must not both see the prefix and both replace it,
            # or the second would overwrite a record the first just accepted.
            with _recovery_lock(destination.parent):
                existing = _read_existing(destination)
                if existing == encoded:
                    return False
                if len(existing) < len(encoded) and encoded.startswith(existing):
                    # A record torn by a crash in the pre-atomic writer: empty
                    # or a strict prefix of these exact canonical bytes under
                    # the same content identity. Completing it is not a
                    # rewrite: no other content was ever published here.
                    os.replace(temporary, destination)
                    _fsync_directory(destination.parent)
                    return True
            raise OutcomeIdentityCollision(
                f"outcome identity collision: {destination.stem}"
            ) from None
        _fsync_directory(destination.parent)
        return True
    finally:
        if os.path.lexists(temporary):
            os.unlink(temporary)


def outcome_identity(outcome: Outcome) -> str:
    return namespaced_document_hash(
        "outcome_",
        {
            "producer_id": outcome.producer_id,
            "producer_contract": outcome.producer_contract,
            "event_id": outcome.event_id,
            "pack_id": outcome.pack_id,
            "canonical_rule_id": outcome.canonical_rule_id,
            "observation_scope": outcome.observation_scope,
        },
    )


class OutcomeStore:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.records = self.root / "records"
        self.ledger = self.root / "ledger/outcomes.jsonl"

    def initialize(self) -> None:
        self.records.mkdir(parents=True, exist_ok=True)
        self.ledger.parent.mkdir(parents=True, exist_ok=True)
        self.ledger.touch(exist_ok=True)

    def ingest(self, outcome: Outcome) -> dict[str, Any]:
        self.initialize()
        identity = outcome_identity(outcome)
        destination = self.records / f"{identity}.json"
        document = {
            "outcome_id": identity,
            **outcome.as_dict(),
        }
        encoded = canonical_json(document) + b"\n"
        status = "accepted" if _publish_once(destination, encoded) else "duplicate"
        observation = {
            "schema_version": "l9.effectiveness-ledger-entry/v1",
            "outcome_id": identity,
            "status": status,
            "event_id": outcome.event_id,
            "pack_id": outcome.pack_id,
            "canonical_rule_id": outcome.canonical_rule_id,
            "observed_at": outcome.observed_at,
            "document_sha256": sha256_bytes(canonical_json(document)),
        }
        with self.ledger.open("ab+") as stream:
            # A crash mid-append can leave a final line with no newline; end it
            # so this entry is never glued onto the torn fragment.
            stream.seek(0, os.SEEK_END)
            if stream.tell() > 0:
                stream.seek(-1, os.SEEK_END)
                if stream.read(1) != b"\n":
                    stream.write(b"\n")
            stream.write(canonical_json(observation) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        return {
            "schema_version": "l9.effectiveness-ingestion-result/v1",
            "status": status,
            "outcome_id": identity,
            "pack_id": outcome.pack_id,
            "canonical_rule_id": outcome.canonical_rule_id,
        }

    def load(
        self,
        *,
        pack_id: str | None = None,
    ) -> tuple[dict[str, Any], ...]:
        self.initialize()
        records: list[dict[str, Any]] = []
        for path in sorted(self.records.glob("outcome_*.json")):
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as error:
                raise EffectivenessVerificationError(
                    f"outcome record is unreadable (torn by an interrupted "
                    f"write; re-drive the event to complete it): {path.name}"
                ) from error
            if pack_id and value.get("pack_id") != pack_id:
                continue
            records.append(value)
        return tuple(
            sorted(
                records,
                key=lambda item: item["outcome_id"],
            )
        )
