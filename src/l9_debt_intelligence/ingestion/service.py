from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import os
import re
import secrets
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from l9_debt_intelligence.contracts.canonical import canonical_json, sha256_document
from l9_debt_intelligence.contracts.errors import ContractError
from l9_debt_intelligence.contracts.validator import EventValidator

from .corrections import (
    ALGORITHM_REPLACE_REASON,
    HISTORICAL_PRODUCER_CONTRACT,
    historical_predecessors,
)
from .identity import (
    correction_id,
    observation_id,
    quarantine_id,
    record_id,
)
from .learning import LearningProjector
from .models import IngestionResult
from .normalization import (
    NormalizationError,
    normalize_event,
    normalized_payload_hash,
)
from .redaction import assess_redaction, inspect_value
from .storage import FilesystemCorpusStore

Clock = Callable[[], dt.datetime]

# Quarantine persists a redacted envelope only (INT-NFA-QUARANTINE-REDACT, NF-A).
# A refused event is refused because it may carry what must not be kept, so
# nothing the event supplied is stored: not its body, not its limitations text,
# not its producer id or event class. What remains is the event id when it is
# well-formed and inspection-clean, the reason and finding codes Intelligence
# itself produced, and a keyed digest of the refused body.
#
# The digest key is the existing `L9_INTELLIGENCE_PATH_KEY`: Intelligence alone
# holds it (FW-D20 binds only the pseudonym key to Core's feedback key), so no
# producer can confirm a guessed body against a stored digest. The domain prefix
# keeps these digests from ever equalling a path token made with the same key.
# Without a configured key a per-process random key is used and the envelope
# says so: the digest then joins nothing across restarts, but it never
# degrades to a plain, confirmable hash.
QUARANTINE_KEY_VARIABLE = "L9_INTELLIGENCE_PATH_KEY"
_QUARANTINE_DIGEST_DOMAIN = b"l9.quarantine-body/v1\0"
_EPHEMERAL_QUARANTINE_KEY = secrets.token_bytes(32)
_REDACTED = "redacted"
_WELL_FORMED_EVENT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,255}")
# Finding kinds `redaction.py` emits as `<kind>:<field path>`. Only the kind is
# kept: a field path is built from the event's own keys.
_REASON_CODE = re.compile(
    r"(sensitive-key|sensitive-value|absolute-path|git-object-id"
    r"|cleartext-mechanism-owner|cleartext-mechanism-evidence-ref):"
)
LIMITATIONS_WITHHELD = "limitations-withheld"
EPHEMERAL_DIGEST_KEY = "body-digest-ephemeral-key"


def _quarantine_key() -> tuple[bytes, bool]:
    """The digest key and whether it is the per-process fallback."""
    raw = os.environ.get(QUARANTINE_KEY_VARIABLE, "").encode("utf-8")
    if len(raw) >= 32:
        return raw, False
    return _EPHEMERAL_QUARANTINE_KEY, True


def _quarantine_digest(event: Any, key: bytes) -> str:
    return hmac.new(
        key,
        _QUARANTINE_DIGEST_DOMAIN + canonical_json(event),
        hashlib.sha256,
    ).hexdigest()


def _quarantine_event_id(event: Any) -> str:
    value = event.get("event_id") if isinstance(event, dict) else None
    if (
        isinstance(value, str)
        and _WELL_FORMED_EVENT_ID.fullmatch(value)
        and not inspect_value(value)
    ):
        return value
    return _REDACTED


def _quarantine_codes(limitations: Iterable[str], *, ephemeral_key: bool) -> list[str]:
    """Finding kinds only; every other limitation is withheld, never copied."""
    codes: set[str] = set()
    withheld = False
    for item in limitations:
        match = _REASON_CODE.match(str(item))
        if match is None:
            withheld = True
        else:
            codes.add(match.group(1))
    if withheld:
        codes.add(LIMITATIONS_WITHHELD)
    if ephemeral_key:
        codes.add(EPHEMERAL_DIGEST_KEY)
    return sorted(codes)


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def format_time(value: dt.datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("ingestion clock must return timezone-aware values")
    return (
        value.astimezone(dt.UTC)
        .isoformat()
        .replace(
            "+00:00",
            "Z",
        )
    )


class IngestionService:
    def __init__(
        self,
        *,
        event_schema: Path,
        compatibility_registry: Path,
        storage_root: Path,
        clock: Clock = utc_now,
    ) -> None:
        self.validator = EventValidator(
            event_schema=event_schema,
            compatibility_registry=compatibility_registry,
        )
        self.store = FilesystemCorpusStore(storage_root)
        self.learning = LearningProjector()
        self.clock = clock

    def ingest(self, event: dict[str, Any]) -> IngestionResult:
        observed_at = format_time(self.clock())
        sequence = self.store.next_sequence()
        try:
            normalized = normalize_event(event)
            event_hash = sha256_document(normalized)
        except (NormalizationError, ValueError) as error:
            return self._quarantine(
                event=event,
                event_hash=sha256_document(event),
                reason="malformed_event",
                limitations=(str(error),),
                observed_at=observed_at,
                sequence=sequence,
            )
        try:
            validation = self.validator.validate(normalized)
        except ContractError as error:
            return self._quarantine(
                event=normalized,
                event_hash=event_hash,
                reason="invalid_schema",
                limitations=(str(error),),
                observed_at=observed_at,
                sequence=sequence,
            )
        if validation.status != "accepted":
            reason = self._map_validation_reason(validation.quarantine_reason)
            return self._quarantine(
                event=normalized,
                event_hash=event_hash,
                reason=reason,
                limitations=validation.limitations,
                observed_at=observed_at,
                sequence=sequence,
            )
        assessment = assess_redaction(normalized)
        if not assessment.safe:
            return self._quarantine(
                event=normalized,
                event_hash=event_hash,
                reason=assessment.reason or "sensitive_content",
                limitations=(tuple(validation.limitations) + assessment.limitations),
                observed_at=observed_at,
                sequence=sequence,
            )
        payload_hash = normalized_payload_hash(normalized)
        corpus_record_id = record_id(
            producer_id=normalized["producer_id"],
            producer_contract=normalized["producer_contract"],
            event_class=normalized["event_class"],
            snapshot_or_run_id=normalized["snapshot_or_run_id"],
            payload_hash=payload_hash,
        )
        existing = self.store.read_record(corpus_record_id)
        if existing is not None:
            stored_hash = existing.get("payload_reference", {}).get("content_hash")
            if stored_hash != payload_hash:
                return self._quarantine(
                    event=normalized,
                    event_hash=event_hash,
                    reason="fingerprint_collision",
                    limitations=("record identity matched but payload hash differed",),
                    observed_at=observed_at,
                    sequence=sequence,
                )
            status = "duplicate"
        else:
            record = {
                "schema_version": "l9.corpus-record/v1",
                "record_id": corpus_record_id,
                "source_event_id": normalized["event_id"],
                "producer_id": normalized["producer_id"],
                "event_class": normalized["event_class"],
                "lifecycle_state": "NORMALIZED",
                "redaction_status": normalized["redaction_status"],
                "payload_reference": {
                    "producer_contract": normalized["producer_contract"],
                    "sdk_schema_references": [],
                    "content_hash": payload_hash,
                },
                "limitations": normalized.get("limitations", []),
                "superseded_by": None,
            }
            self.store.write_record(record)
            status = "accepted"
        # Derived here rather than later because the store keeps only a content
        # hash: once ingestion returns, the payload these observations describe
        # is gone. Derived for a duplicate too, so a store written before this
        # projection existed gains its learning view on redelivery instead of
        # staying permanently invisible to Phase 3.
        learning_limitations = self._project_learning(
            normalized,
            record_id=corpus_record_id,
        )
        observation = observation_id(
            event_hash=event_hash,
            observed_at=observed_at,
            sequence=sequence,
        )
        self.store.append_ledger(
            {
                "schema_version": "l9.ingestion-ledger-entry/v1",
                "sequence": sequence,
                "observation_id": observation,
                "event_id": normalized["event_id"],
                "event_hash": event_hash,
                "producer_id": normalized["producer_id"],
                "event_class": normalized["event_class"],
                "record_id": corpus_record_id,
                "disposition": status,
                "quarantine_reason": None,
                "observed_at": observed_at,
                "limitations": normalized.get("limitations", []),
            }
        )
        return IngestionResult(
            schema_version="l9.ingestion-result/v1",
            status=status,
            event_id=normalized["event_id"],
            event_hash=event_hash,
            record_id=corpus_record_id,
            quarantine_id=None,
            observation_id=observation,
            ledger_sequence=sequence,
            limitations=tuple(normalized.get("limitations", [])) + learning_limitations,
        )

    def ingest_or_correct(self, event: dict[str, Any]) -> IngestionResult:
        """Admit a corpus event, correcting a replaced historical claim first.

        P1 identity includes the payload hash, so an algorithm-only
        reconstruction change would otherwise mint a second active record.
        Historical replacements keep ``event_id`` / run identity and must
        emit an append-only correction instead of a silent rewrite.
        """
        result = self.ingest(event)
        if result.status != "accepted" or result.record_id is None:
            return result
        try:
            normalized = normalize_event(event)
        except (NormalizationError, ValueError):
            return result
        if normalized.get("producer_contract") != HISTORICAL_PRODUCER_CONTRACT:
            return result
        payload_hash = normalized_payload_hash(normalized)
        predecessors = historical_predecessors(
            list(self.store.iter_records()),
            list(self.store.iter_corrections()),
            event_id=str(normalized["event_id"]),
            producer_id=str(normalized["producer_id"]),
            producer_contract=str(normalized["producer_contract"]),
            event_class=str(normalized["event_class"]),
            replacement_record_id=result.record_id,
            payload_hash=payload_hash,
        )
        issued_at = format_time(self.clock())
        for predecessor in predecessors:
            self.record_correction(
                target_record_id=str(predecessor["record_id"]),
                replacement_event_id=str(normalized["event_id"]),
                reason=ALGORITHM_REPLACE_REASON,
                issued_at=issued_at,
                issuer=str(normalized["producer_id"]),
            )
        return result

    def record_correction(
        self,
        *,
        target_record_id: str,
        replacement_event_id: str,
        reason: str,
        issued_at: str,
        issuer: str,
    ) -> dict[str, Any]:
        if self.store.read_record(target_record_id) is None:
            raise ValueError(f"correction target is missing: {target_record_id}")
        document = {
            "schema_version": "l9.corpus-correction/v1",
            "correction_id": correction_id(
                target_record_id=target_record_id,
                replacement_event_id=replacement_event_id,
                reason=reason,
            ),
            "target_record_id": target_record_id,
            "replacement_event_id": replacement_event_id,
            "reason": reason,
            "issued_at": issued_at,
            "issuer": issuer,
        }
        self.store.write_correction(document)
        return document

    def _project_learning(
        self,
        event: dict[str, Any],
        *,
        record_id: str,
    ) -> tuple[str, ...]:
        """Derive and store this record's learning observations.

        A projection failure does not reject an already-admitted record: the
        delivery was valid under its producer contract, and the corpus is the
        append-only fact. It surfaces as a limitation, so the record is visibly
        present with no learning view rather than silently contributing nothing
        -- which is what the whole of Phase 3 looked like before this existed.
        """
        try:
            observations, limitations = self.learning.project(
                event,
                record_id=record_id,
            )
        except (ContractError, ValueError) as error:
            return (f"learning projection unavailable: {error}",)
        stored = self.store.read_observations(record_id)
        if stored is None:
            self.store.write_observations(record_id, list(observations))
        return limitations

    def _quarantine(
        self,
        *,
        event: dict[str, Any],
        event_hash: str,
        reason: str,
        limitations: tuple[str, ...],
        observed_at: str,
        sequence: int,
    ) -> IngestionResult:
        """Persist a redacted envelope for a refused event (NF-A).

        ``event_hash`` is the caller's plain content hash. It is never persisted
        for a refused event: a plain hash of the body lets anyone who can guess
        the body confirm it. The stored and returned ``event_hash`` is the keyed
        digest instead, so the ledger entry and the result still agree.
        ``limitations`` is returned to the caller unchanged, but only finding
        codes reach the store or the ledger.
        """
        del event_hash  # the plain hash is deliberately not stored
        key, ephemeral_key = _quarantine_key()
        digest = _quarantine_digest(event, key)
        event_id = _quarantine_event_id(event)
        codes = _quarantine_codes(limitations, ephemeral_key=ephemeral_key)
        quarantine_record_id = quarantine_id(
            digest,
            reason,
        )
        observation = observation_id(
            event_hash=digest,
            observed_at=observed_at,
            sequence=sequence,
        )
        self.store.write_quarantine(
            {
                "schema_version": "l9.quarantine-record/v1",
                "quarantine_id": quarantine_record_id,
                "event_id": event_id,
                "event_hash": digest,
                "producer_id": _REDACTED,
                "event_class": _REDACTED,
                "reason": reason,
                "observed_at": observed_at,
                "limitations": codes,
            }
        )
        self.store.append_ledger(
            {
                "schema_version": "l9.ingestion-ledger-entry/v1",
                "sequence": sequence,
                "observation_id": observation,
                "event_id": event_id,
                "event_hash": digest,
                "producer_id": _REDACTED,
                "event_class": _REDACTED,
                "record_id": None,
                "disposition": "quarantined",
                "quarantine_reason": reason,
                "observed_at": observed_at,
                "limitations": codes,
            }
        )
        return IngestionResult(
            schema_version="l9.ingestion-result/v1",
            status="quarantined",
            event_id=event_id,
            event_hash=digest,
            record_id=None,
            quarantine_id=quarantine_record_id,
            observation_id=observation,
            ledger_sequence=sequence,
            limitations=limitations,
        )

    @staticmethod
    def _map_validation_reason(reason: str | None) -> str:
        if reason is None:
            return "incompatible_producer_contract"
        mapping = {
            "ProducerCompatibilityError": "unknown_producer",
            "SDKCompatibilityError": "incompatible_sdk_contract",
            "redaction_required": "redaction_required",
        }
        return mapping.get(reason, "incompatible_producer_contract")
