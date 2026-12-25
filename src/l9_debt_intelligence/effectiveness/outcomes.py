"""Materialize effectiveness Outcomes from committed corpus events.

The corpus is the append-only record of what producers reported; the
OutcomeStore is what effectiveness metrics read. Nothing connected the two, so
every outcome had to be hand-built and handed to `ingest-effectiveness-outcome`
-- with nothing checking that the pack or rule it named had ever been
published. This module is that connection, and it is deliberately narrow.

An event becomes an Outcome only when all of the following hold:

* it is an LSP telemetry event (the only producer whose events name a pack and
  a rule today); every other producer is refused as unattributable;
* it is committed in the corpus: its `cr_` record exists with the same payload
  hash and has not been superseded, either on the record or through the
  append-only correction history. The corpus keeps only a content hash, so the
  delivered document is re-presented and checked against it, and an envelope
  must be exactly the projection of its own payload, never trusted on its own;
* it passes the corpus redaction inspection again;
* its pack id, pack version and canonical rule id resolve in a catalog built
  from `defense-pack.json` documents the pack assembler produced, with each
  pack id recomputed from the pack's own identity fields. A pack version other
  than the one that pack id was assembled at is refused: outcomes are never
  pooled across pack versions;
* its event type maps onto an outcome class without inference. Exposure maps
  only to `diagnostic_shown`; a dismissal is not evidence of a false positive
  or of efficacy and is refused; a latency bucket carries no outcome at all;
  only an explicit false-positive disposition becomes
  `confirmed_false_positive`, and only an explicit valid-finding disposition
  becomes `diagnostic_accepted`. Every other disposition (not actionable,
  accepted risk, duplicate, obsolete, unknown) is neither verdict and is
  refused. A quick-fix outcome the producer reports as a reverted edit becomes
  `quick_fix_reverted`; no other quick-fix outcome names an outcome class, so
  a resolved finding is not counted as an acceptance. A `rule_outcome` the
  producer reports as `finding_resolved` becomes `finding_resolved`, the one
  class for a corrected warning: it is stored and counted on its own, never as
  a prevention or an acceptance (ADR-INTEL-035). No other rule outcome names
  an outcome class.

Everything else is `not_eligible` with a reason and no identity is invented
for it. The Outcome carries scalar fields only, never the payload, and no
field is filled from a value the event did not carry (no latency from a
bucket, no repository pseudonym from an installation id). Replays are
idempotent: Outcome identity is content-derived and the store writes each
record once, so re-driving the same events after a crash yields one durable
record per outcome. There is no queue and no outbound telemetry; the only
effect is the local OutcomeStore write.

The same materializer runs from two places. `materialize-outcomes` is given
documents someone kept. `CommittedEventSink` is given to the ingress, which
holds each delivered document for the length of one request (ADR-INTEL-036).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from l9_debt_intelligence.contracts.errors import ContractError
from l9_debt_intelligence.ingestion.corrections import derived_superseded_by
from l9_debt_intelligence.ingestion.http_ingress import OutcomeSinkUnavailable
from l9_debt_intelligence.ingestion.identity import record_id
from l9_debt_intelligence.ingestion.lsp_telemetry import (
    PRODUCER_CONTRACT as LSP_PRODUCER_CONTRACT,
)
from l9_debt_intelligence.ingestion.lsp_telemetry import (
    PRODUCER_ID as LSP_PRODUCER_ID,
)
from l9_debt_intelligence.ingestion.lsp_telemetry import (
    LspTelemetryAdapter,
)
from l9_debt_intelligence.ingestion.normalization import (
    NormalizationError,
    normalize_event,
    normalized_payload_hash,
)
from l9_debt_intelligence.ingestion.redaction import assess_redaction
from l9_debt_intelligence.ingestion.storage import FilesystemCorpusStore
from l9_debt_intelligence.snapshots.hashing import namespaced_document_hash

from .errors import (
    EffectivenessError,
    OutcomeIdentityCollision,
    OutcomeValidationError,
)
from .models import RESOLVED_FINDING_OUTCOME
from .storage import OutcomeStore
from .validation import OutcomeValidator

CORPUS_EVENT_CONTRACT = "l9.corpus-event/v1"
DEFENSE_PACK_CONTRACT = "l9.debt-defense/v1"
RESULT_SCHEMA = "l9.outcome-materialization-result/v1"

#: Outcome scope for an editor event: the event itself. Session and installation
#: identifiers stay out of the Outcome; the event id already makes it unique.
LSP_OBSERVATION_SCOPE = "lsp_event"

#: LSP event types that map onto an outcome class with no inference.
_DIRECT_OUTCOMES = {
    "diagnostic_shown": "diagnostic_shown",
    "quick_fix_applied": "quick_fix_applied",
}

#: Dispositions that are an explicit false-positive verdict. "false_positive"
#: is the value the LSP producer sends (see the telemetry ingress fixture).
_FALSE_POSITIVE_DISPOSITIONS = frozenset({"false_positive", "confirmed_false_positive"})

#: The disposition that is an explicit verdict that the finding is real.
#: "valid_finding" is the value in the LSP producer's disposition vocabulary
#: (l9-ci-debt-lsp `schemas/lsp/telemetry-event.schema.json`). It is the only
#: producer event that states acceptance; nothing is inferred from an applied
#: fix or from a finding that is no longer reported.
_ACCEPTED_DISPOSITIONS = frozenset({"valid_finding"})

#: Quick-fix outcomes that name an outcome class. The producer's other values
#: (resolved, persisted, new findings introduced, unknown) have no class in
#: `l9.effectiveness-outcome/v1`.
_QUICK_FIX_OUTCOMES = {"edit_reverted": "quick_fix_reverted"}

#: Rule outcomes that name an outcome class. "finding_resolved" is the value
#: the LSP producer sends when a finding it published is gone from the next
#: complete analysis. It becomes the one resolved-finding class, which no
#: prevention, acceptance or other metric reads (ADR-INTEL-035). The producer's
#: other declared values (present, persisted, dismissed, dispositioned) have no
#: class.
_RULE_OUTCOMES = {"finding_resolved": RESOLVED_FINDING_OUTCOME}

#: An identifier that is safe to carry as-is: opaque, no path or whitespace.
_OPAQUE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,255}$")


class PackCatalogError(EffectivenessError, ValueError):
    """A defense pack document cannot serve as catalog identity."""


@dataclass(frozen=True)
class CatalogPack:
    pack_id: str
    version: str
    rule_ids: frozenset[str]


def pack_identity_id(pack: Mapping[str, Any]) -> str:
    """Recompute a pack id exactly as `publication/assembler.py` derives it."""
    identity = {
        "protocol": DEFENSE_PACK_CONTRACT,
        "version": pack["version"],
        "corpus_snapshot": pack["corpus_snapshot"],
        "analysis_run": pack["analysis_run"],
        "compilation_id": pack["compilation_id"],
        "compiler_version": pack["compiler_version"],
        "taxonomy_version": pack["taxonomy_version"],
        "SDK_contract_version": pack["SDK_contract_version"],
        "compatibility": pack["compatibility"],
        "rules": pack["rules"],
        "checksums": pack["checksums"],
    }
    return namespaced_document_hash("pack_", identity)


class PackCatalog:
    """Pack identity as the assembler built it, keyed by pack id."""

    def __init__(self, packs: Iterable[CatalogPack]) -> None:
        self._packs: dict[str, CatalogPack] = {}
        for pack in packs:
            existing = self._packs.get(pack.pack_id)
            if existing is not None and existing != pack:
                raise PackCatalogError(f"conflicting catalog entry: {pack.pack_id}")
            self._packs[pack.pack_id] = pack

    @classmethod
    def from_paths(cls, paths: Iterable[Path]) -> PackCatalog:
        """Load `defense-pack.json` files, or pack directories holding one."""
        packs: list[CatalogPack] = []
        for path in paths:
            document_path = path / "defense-pack.json" if path.is_dir() else path
            packs.append(load_catalog_pack(document_path))
        return cls(packs)

    def get(self, pack_id: str) -> CatalogPack | None:
        return self._packs.get(pack_id)

    def __len__(self) -> int:
        return len(self._packs)


def load_catalog_pack(path: Path) -> CatalogPack:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise PackCatalogError(f"defense pack is not JSON: {path}") from error
    if not isinstance(document, dict):
        raise PackCatalogError(f"defense pack is not an object: {path}")
    if document.get("schema_version") != DEFENSE_PACK_CONTRACT:
        raise PackCatalogError(f"not an {DEFENSE_PACK_CONTRACT} document: {path}")
    try:
        recomputed = pack_identity_id(document)
        rules = document["rules"]
        rule_ids = frozenset(str(rule["canonical_rule_id"]) for rule in rules)
    except (KeyError, TypeError) as error:
        raise PackCatalogError(
            f"defense pack identity is incomplete: {path}"
        ) from error
    if document.get("pack_id") != recomputed:
        raise PackCatalogError(
            f"defense pack id does not match its identity fields: {path}"
        )
    return CatalogPack(
        pack_id=recomputed,
        version=str(document["version"]),
        rule_ids=rule_ids,
    )


@dataclass(frozen=True)
class Disposition:
    event_id: str | None
    status: str
    reason: str | None = None
    outcome_id: str | None = None
    outcome_class: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "status": self.status,
            "reason": self.reason,
            "outcome_id": self.outcome_id,
            "outcome_class": self.outcome_class,
        }


class _NotEligible(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _text(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value
    return None


def _outcome_class(payload: Mapping[str, Any]) -> str:
    event_type = payload.get("event_type")
    if event_type in _DIRECT_OUTCOMES:
        return _DIRECT_OUTCOMES[str(event_type)]
    if event_type == "false_positive_disposition":
        disposition = payload.get("disposition")
        if disposition in _FALSE_POSITIVE_DISPOSITIONS:
            return "confirmed_false_positive"
        if disposition in _ACCEPTED_DISPOSITIONS:
            return "diagnostic_accepted"
        raise _NotEligible("disposition_not_false_positive")
    if event_type == "quick_fix_outcome":
        outcome = payload.get("outcome")
        if outcome in _QUICK_FIX_OUTCOMES:
            return _QUICK_FIX_OUTCOMES[str(outcome)]
        raise _NotEligible("quick_fix_outcome_without_an_outcome_class")
    if event_type == "rule_outcome":
        outcome = payload.get("outcome")
        if outcome in _RULE_OUTCOMES:
            return _RULE_OUTCOMES[str(outcome)]
        raise _NotEligible("rule_outcome_without_an_outcome_class")
    if event_type == "diagnostic_dismissed":
        raise _NotEligible("dismissal_not_attributable")
    if event_type == "latency_bucket":
        raise _NotEligible("latency_only")
    raise _NotEligible("event_type_not_an_outcome")


class OutcomeMaterializer:
    """Turn committed corpus events into Outcomes, or say why not."""

    def __init__(
        self,
        *,
        corpus: FilesystemCorpusStore,
        catalog: PackCatalog,
        store: OutcomeStore,
        validator: OutcomeValidator,
        telemetry_adapter: LspTelemetryAdapter | None = None,
    ) -> None:
        self._corpus = corpus
        self._catalog = catalog
        self._store = store
        self._validator = validator
        self._telemetry = telemetry_adapter or LspTelemetryAdapter()

    def _envelope(self, document: Mapping[str, Any]) -> dict[str, Any]:
        schema = document.get("schema_version")
        if schema == LSP_PRODUCER_CONTRACT:
            try:
                return self._telemetry.project(document)
            except ContractError as error:
                raise _NotEligible("invalid_producer_event") from error
        if schema == CORPUS_EVENT_CONTRACT:
            return self._canonical_envelope(document)
        raise _NotEligible("unsupported_document")

    def _canonical_envelope(self, envelope: Mapping[str, Any]) -> dict[str, Any]:
        """Bind an LSP corpus envelope to the producer document it carries.

        The corpus record id covers the payload hash but not envelope metadata
        such as `event_id` or `event_time`, so an envelope is accepted only if
        it is exactly the projection of its own payload. A re-keyed or re-timed
        envelope would otherwise mint a second Outcome for one committed event.
        Other producers' envelopes pass through to be refused as unattributable.
        """
        if (
            envelope.get("producer_id") != LSP_PRODUCER_ID
            or envelope.get("producer_contract") != LSP_PRODUCER_CONTRACT
        ):
            return dict(envelope)
        payload = envelope.get("payload")
        if not isinstance(payload, Mapping):
            raise _NotEligible("malformed_corpus_event")
        try:
            canonical = self._telemetry.project(payload)
            matches = normalize_event(dict(envelope)) == normalize_event(canonical)
        except (ContractError, NormalizationError) as error:
            raise _NotEligible("invalid_producer_event") from error
        if not matches:
            raise _NotEligible("envelope_not_canonical")
        return canonical

    def _committed(
        self,
        envelope: dict[str, Any],
        superseded: Mapping[str, str],
    ) -> dict[str, Any]:
        try:
            normalized = normalize_event(envelope)
            payload_hash = normalized_payload_hash(normalized)
            corpus_record_id = record_id(
                producer_id=normalized["producer_id"],
                producer_contract=normalized["producer_contract"],
                event_class=normalized["event_class"],
                snapshot_or_run_id=normalized["snapshot_or_run_id"],
                payload_hash=payload_hash,
            )
        except (NormalizationError, KeyError, TypeError, ValueError) as error:
            raise _NotEligible("malformed_corpus_event") from error
        record = self._corpus.read_record(corpus_record_id)
        if record is None:
            raise _NotEligible("not_in_corpus")
        if record.get("payload_reference", {}).get("content_hash") != payload_hash:
            raise _NotEligible("corpus_payload_mismatch")
        # Records are write-once; supersession lives in append-only correction
        # events, reconstructed the same way snapshots reconstruct it.
        if record.get("superseded_by") is not None or corpus_record_id in superseded:
            raise _NotEligible("corpus_record_superseded")
        if not assess_redaction(normalized).safe:
            raise _NotEligible("redaction_required")
        return normalized

    def _outcome_event(self, normalized: Mapping[str, Any]) -> dict[str, Any]:
        if (
            normalized.get("producer_id") != LSP_PRODUCER_ID
            or normalized.get("producer_contract") != LSP_PRODUCER_CONTRACT
        ):
            raise _NotEligible("producer_not_attributable")
        payload = normalized["payload"]
        outcome_class = _outcome_class(payload)
        pack_id = _text(payload.get("rule_pack_id"))
        pack_version = _text(payload.get("rule_pack_version"))
        rule_id = _text(payload.get("canonical_rule_id"))
        if pack_id is None:
            raise _NotEligible("missing_pack_id")
        if pack_version is None:
            raise _NotEligible("missing_pack_version")
        if rule_id is None:
            raise _NotEligible("missing_canonical_rule_id")
        pack = self._catalog.get(pack_id)
        if pack is None:
            raise _NotEligible("unknown_pack")
        if pack.version != pack_version:
            raise _NotEligible("pack_version_mismatch")
        if rule_id not in pack.rule_ids:
            raise _NotEligible("rule_not_in_pack")
        limitations = set(str(item) for item in normalized.get("limitations", []))
        finding_id = _text(payload.get("finding_id"))
        if finding_id is not None and _OPAQUE_ID.fullmatch(finding_id) is None:
            finding_id = None
            limitations.add("finding_id withheld: not an opaque identifier")
        return {
            "schema_version": "l9.effectiveness-outcome/v1",
            "event_id": str(normalized["event_id"]),
            "producer_id": LSP_PRODUCER_ID,
            "producer_contract": LSP_PRODUCER_CONTRACT,
            "pack_id": pack.pack_id,
            "pack_version": pack.version,
            "canonical_rule_id": rule_id,
            "surface": "LSP",
            "outcome_class": outcome_class,
            "observation_scope": LSP_OBSERVATION_SCOPE,
            "observed_at": str(normalized["event_time"]),
            "finding_id": finding_id,
            "repository_pseudonym": None,
            "snapshot_identity": None,
            "document_identity": None,
            "policy_mode": None,
            "latency_ms": None,
            "effort_minutes": None,
            "limitations": sorted(limitations),
        }

    def _superseded(self) -> dict[str, str]:
        return derived_superseded_by(self._corpus.root)

    def materialize_one(
        self,
        document: Mapping[str, Any],
        *,
        superseded: Mapping[str, str] | None = None,
    ) -> Disposition:
        event_id = _text(document.get("event_id"))
        if superseded is None:
            superseded = self._superseded()
        try:
            envelope = self._envelope(document)
            normalized = self._committed(envelope, superseded)
            event = self._outcome_event(normalized)
            try:
                outcome = self._validator.validate(event)
            except OutcomeValidationError as error:
                raise _NotEligible("outcome_contract_violation") from error
        except _NotEligible as refusal:
            return Disposition(
                event_id=event_id, status="not_eligible", reason=refusal.reason
            )
        try:
            result = self._store.ingest(outcome)
        except OutcomeIdentityCollision:
            return Disposition(
                event_id=event_id,
                status="not_eligible",
                reason="outcome_identity_collision",
            )
        return Disposition(
            event_id=outcome.event_id,
            status=str(result["status"]),
            outcome_id=str(result["outcome_id"]),
            outcome_class=outcome.outcome_class,
        )

    def materialize(self, documents: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
        superseded = self._superseded()
        dispositions = [
            self.materialize_one(document, superseded=superseded)
            for document in documents
        ]
        counts = {"accepted": 0, "duplicate": 0, "not_eligible": 0}
        reasons: dict[str, int] = {}
        for item in dispositions:
            counts[item.status] = counts.get(item.status, 0) + 1
            if item.reason is not None:
                reasons[item.reason] = reasons.get(item.reason, 0) + 1
        return {
            "schema_version": RESULT_SCHEMA,
            "catalog_pack_count": len(self._catalog),
            "counts": counts,
            "not_eligible_reasons": dict(sorted(reasons.items())),
            "dispositions": [item.as_dict() for item in dispositions],
        }


class CommittedEventSink:
    """Materialize events the ingress just committed, against published packs.

    `catalog_root` holds one directory per published pack, each with the
    `defense-pack.json` from its signed release. The catalog is read again for
    every batch, so a pack added to the host counts from the next batch on. An
    unreadable or invalid catalog, or a store that cannot be written, raises
    `OutcomeSinkUnavailable`: refusing the events instead would lose them.

    The result carries counts and reasons only, never an event or its id.
    """

    def __init__(
        self,
        *,
        corpus_root: Path,
        store_root: Path,
        catalog_root: Path,
        validator: OutcomeValidator,
    ) -> None:
        self._corpus = FilesystemCorpusStore(corpus_root)
        self._store = OutcomeStore(store_root)
        self._catalog_root = catalog_root
        self._validator = validator

    def catalog(self) -> PackCatalog:
        return PackCatalog.from_paths(
            sorted(item for item in self._catalog_root.iterdir() if item.is_dir())
        )

    def __call__(self, documents: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        try:
            catalog = self.catalog()
        except (OSError, ValueError) as error:
            raise OutcomeSinkUnavailable("pack catalog") from error
        try:
            result = OutcomeMaterializer(
                corpus=self._corpus,
                catalog=catalog,
                store=self._store,
                validator=self._validator,
            ).materialize(documents)
        except OSError as error:
            raise OutcomeSinkUnavailable("outcome store") from error
        del result["dispositions"]
        return result


def read_documents(path: Path) -> list[dict[str, Any]]:
    """Read one JSON object, a JSON array of objects, or NDJSON."""
    text = path.read_text(encoding="utf-8")
    try:
        value: Any = json.loads(text)
    except json.JSONDecodeError:
        value = [json.loads(line) for line in text.splitlines() if line.strip()]
    items = value if isinstance(value, list) else [value]
    documents: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("every corpus event must be a JSON object")
        documents.append(item)
    return documents
