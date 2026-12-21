"""Redact an SDK finding bundle and project it onto the corpus envelope.

`Quantum-L9/l9-ci-sdk` emits `l9.finding-bundle/v1` -- a canonical, validated,
revision-bound static-analysis artifact. Intelligence's producer registry has
listed the SDK as an `active` producer of that contract, while ingestion accepts
only `l9.corpus-event/v1` and the sole projector was the Resolver's. Nothing in
the constellation emits a corpus envelope, so the SDK path was `active` in the
registry and unreachable in code.

This adapter is that projection. It lives here for the reason
`resolver_feedback` gives: the corpus envelope is Intelligence's to own, and
asking the SDK to emit `l9.corpus-event/v1` would duplicate schema authority
rather than close a wire.

Redaction
---------
It differs from `resolver_feedback` in one way that matters. The Resolver
validates its own privacy boundary before delivery and emits only pseudonyms,
fingerprints and bucketed magnitudes, so that adapter carries the producer's
document into `payload` whole and records `redaction_status:
producer_redacted`.

A finding bundle is not privacy-safe. It carries repository-relative source
paths (`l9_ci/artifacts/serializer.py`) and the exact revision SHA, and
Intelligence's own ingestion redaction check does not catch either: its
`ABSOLUTE_PATH` pattern matches `/home`, `/Users`, `C:\\` and the like, so a
bundle passes `assess_redaction` unchanged while carrying every filename in the
repository it scanned. Carrying it whole would have quietly lowered the corpus
privacy bar with no check firing.

So this adapter redacts before projecting, and records `intelligence_redacted`
-- a first-class value of the envelope's `redaction_status` enum, distinct from
`producer_redacted`, which is exactly the distinction between "the producer
guaranteed this" and "we did". What survives is the learning signal: canonical
and provider rule identity, severity, category, confidence, fingerprints,
counts, coverage and provider versions. What does not survive is anything that
names the repository, its files, or its revision.

Tokens are keyed and stable, so "the same file keeps failing" is still
answerable across records while the filename is not recoverable from the
corpus.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from copy import deepcopy
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from l9_debt_intelligence.contracts.canonical import sha256_document
from l9_debt_intelligence.contracts.errors import ContractError

from .identity import path_token, repository_pseudonym, require_distinct_keys

PRODUCER_ID = "Quantum-L9/l9-ci-sdk"
PRODUCER_CONTRACT = "l9.finding-bundle/v1"
SDK_CONTRACT = "l9.integration-contract/v1"
EVENT_CLASS = "static_finding"
REDACTION_STATUS = "intelligence_redacted"

#: Coverage statuses the SDK enumerates (l9-ci-sdk
#: ``l9_ci/schemas/v1/coverage.schema.json``); every one but ``complete`` means
#: part of the tree was not analysed by that provider.
_INCOMPLETE_COVERAGE = frozenset({"partial", "skipped", "unsupported", "failed"})

#: Provider and failure identifiers are copied only when they are short opaque
#: tokens. Anything else is replaced, never quoted: producer text can hold paths.
_OPAQUE_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")

#: Free-text fields of an SDK provider failure (l9-ci-sdk
#: ``provider-failure.schema.json``); they can name files and never leave the
#: adapter.
_FAILURE_FREE_TEXT = ("message", "diagnostics", "report_path")


def _token(value: Any) -> str:
    return value if isinstance(value, str) and _OPAQUE_TOKEN.match(value) else "unnamed"


def _count(value: Any) -> str:
    is_count = isinstance(value, int) and not isinstance(value, bool) and value >= 0
    return str(value) if is_count else "unknown"


def scan_completeness_limitations(document: Mapping[str, Any]) -> list[str]:
    """Record limitations for an SDK scan that did not analyse the whole tree.

    Built from the SDK's enumerated fields only (provider id, coverage status,
    file counts, failure type and flags). The producer's free text --
    ``coverage[].limitations``, ``provider_failures[].message``,
    ``diagnostics`` and ``report_path`` -- is never copied: it can name paths.
    The findings a partial scan reported stay evidence; what it could not see
    is marked Unknown rather than read as clean (L9-UNKNOWN-001).
    """
    limitations: list[str] = []
    coverage = document.get("coverage")
    entries = coverage if isinstance(coverage, list) else []
    if not entries:
        limitations.append(
            "scan coverage not reported: an absent finding is not evidence of absence"
        )
    for entry in entries:
        if not isinstance(entry, Mapping):
            continue
        status = entry.get("status")
        if status in _INCOMPLETE_COVERAGE:
            limitations.append(
                f"scan coverage {status}: provider {_token(entry.get('provider_id'))} "
                f"analysed {_count(entry.get('files_analyzed'))} of "
                f"{_count(entry.get('files_considered'))} files; an absent "
                "finding is not evidence of absence"
            )
    failures = document.get("provider_failures")
    for failure in failures if isinstance(failures, list) else []:
        if not isinstance(failure, Mapping):
            continue
        limitations.append(
            f"provider failure: {_token(failure.get('provider_id'))} "
            f"{_token(failure.get('failure_type'))} "
            f"(fatal={failure.get('fatal') is True}, "
            f"required={failure.get('required') is True})"
        )
    return limitations


DEFAULT_CONSUMER_SCHEMA = (
    Path(__file__).resolve().parents[3]
    / "schemas/intelligence/consumers/sdk-finding-bundle.schema.json"
)


class SdkFindingBundleError(ContractError):
    """The document does not satisfy Intelligence's consumer view."""


def _hash_in_place(container: dict[str, Any], key: str) -> None:
    """Replace ``container[key]`` with its digest, if it is a string.

    Unkeyed, matching the construction this adapter has always used for
    ``snapshot.revision``: two records can still be known to describe the same
    tree, and the value cannot be used to fetch it. It is a one-way map, not a
    secret -- someone holding a candidate SHA can hash it and confirm a match
    -- so it removes the searchable identifier without pretending to defeat a
    targeted guess.
    """
    value = container.get(key)
    if isinstance(value, str):
        container[key] = sha256_document(value)


class SdkFindingBundleAdapter:
    """Validate an SDK finding bundle, redact it, and project the envelope.

    Validation is against Intelligence's own compatibility subset, not against a
    copy of the producer's authoritative schema. Intelligence requires only the
    fields it reads, redacts or carries; anything the SDK adds additively passes
    through untouched -- and is therefore also *not* redacted, which is why the
    consumer schema pins the shape of every location the adapter must rewrite.
    """

    def __init__(
        self,
        *,
        consumer_schema: Path = DEFAULT_CONSUMER_SCHEMA,
    ) -> None:
        schema = json.loads(consumer_schema.read_text(encoding="utf-8"))
        self._validator = Draft202012Validator(
            schema,
            format_checker=FormatChecker(),
        )

    def validate(self, document: Mapping[str, Any]) -> None:
        errors = sorted(
            self._validator.iter_errors(dict(document)),
            key=lambda error: tuple(str(part) for part in error.path),
        )
        if errors:
            message = "; ".join(
                f"{'/'.join(str(part) for part in error.path) or '<root>'}: "
                f"{error.message}"
                for error in errors
            )
            raise SdkFindingBundleError(message)

    def redact(
        self,
        document: Mapping[str, Any],
        *,
        path_key: bytes,
    ) -> dict[str, Any]:
        """Return a copy of the bundle with every identifying value replaced."""
        redacted = deepcopy(dict(document))

        for collection in ("findings", "evidence"):
            for item in redacted.get(collection, []):
                if not isinstance(item, dict):
                    continue
                for location in item.get("locations", []):
                    if not isinstance(location, dict):
                        continue
                    original = location.get("normalized_path")
                    if isinstance(original, str):
                        location["normalized_path"] = path_token(
                            repository_path=original,
                            path_key=path_key,
                        )
                # Every finding and every evidence record repeats the snapshot
                # id, so redacting only `snapshot.snapshot_id` would leave the
                # same value in clear once per record.
                _hash_in_place(item, "snapshot_id")

        # Provider failures and coverage entries carry producer free text: a
        # failure's message, diagnostics and report path, and a coverage
        # entry's limitations. In a real run these name files, often by
        # absolute runner path, and an absolute path made ingestion quarantine
        # the whole bundle as sensitive content, losing every finding it held.
        # Relative paths would pass redaction and leak instead
        # (`test_intelligence_redaction_still_misses_relative_source_paths`).
        # The free text is dropped, like `repository_root`; the enumerated
        # fields stay, and `scan_completeness_limitations` records the gap.
        for failure in redacted.get("provider_failures", []):
            if isinstance(failure, dict):
                for field in _FAILURE_FREE_TEXT:
                    failure.pop(field, None)
        for entry in redacted.get("coverage", []):
            # Only text is removed: an empty list holds nothing to redact, and
            # leaving it keeps the record identity of every complete scan.
            if isinstance(entry, dict) and entry.get("limitations"):
                entry.pop("limitations")

        snapshot = redacted.get("snapshot")
        if isinstance(snapshot, dict):
            # The revision is replaced rather than dropped: downstream needs to
            # know whether two records describe the same tree, and must not be
            # able to check out that tree.
            _hash_in_place(snapshot, "revision")
            # The snapshot id gets the same treatment, and for a sharper
            # reason. Hashing `revision` alone did not redact the revision:
            # l9-ci-core invokes the SDK with `--snapshot-id ${{ github.sha }}`,
            # so in the constellation's own production wiring the snapshot id
            # *is* the commit SHA. The revision was hashed under one field name
            # and carried in clear under another, and a commit SHA is globally
            # searchable -- which makes the repository pseudonym beside it
            # decorative.
            _hash_in_place(snapshot, "snapshot_id")
            # repository_root is a local filesystem path in the producer's
            # environment. It carries no cross-record meaning at all, so it is
            # dropped rather than tokenised.
            snapshot.pop("repository_root", None)

        return redacted

    def project(
        self,
        document: Mapping[str, Any],
        *,
        repository: str,
        pseudonym_key: bytes,
        path_key: bytes,
    ) -> dict[str, Any]:
        """Return the `l9.corpus-event/v1` envelope for one finding bundle.

        `repository` is supplied by the caller because a finding bundle does not
        name the repository it scanned -- `snapshot.repository_root` is a local
        path, not an identity. Requiring it explicitly is what lets the record
        join to Resolver records for the same repository under a shared key.
        """
        require_distinct_keys(pseudonym_key=pseudonym_key, path_key=path_key)
        self.validate(document)
        native = dict(document)
        redacted = self.redact(native, path_key=path_key)

        # Taken from the redacted copy, never from `native`: this value is the
        # envelope's own correlation key and leaves the adapter, so it must be
        # the hashed snapshot id rather than the producer's raw one.
        redacted_snapshot = redacted.get("snapshot", {})
        snapshot_id = str(redacted_snapshot.get("snapshot_id", ""))

        # Binds the projection to the canonical *producer* document, so a record
        # can be traced to the exact bundle it came from without the corpus
        # holding that bundle. Deliberately hashed over `native`, not over the
        # redacted copy: it is the producer's event hash, and hashing the
        # redaction would make it depend on this adapter's key material.
        producer_event_hash = sha256_document(native)

        # `generated_at` is the producer's emit time. It is carried once, on the
        # envelope as `event_time`, and kept out of the stored payload: the
        # payload hash is the corpus record identity, and Core's nightly sink
        # rescans unchanged heads every night. With the emit time inside it,
        # each rescan of the same tree became a new record and the nightly
        # cadence was counted as recurrence. Without it a rescan is a duplicate
        # delivery: one record, one more ledger observation (ADR-INTEL-006;
        # AGENTS.md INTEL-P1 "Never include arrival time in corpus record
        # identity"). A bundle that found something different, or scanned a
        # different revision, still hashes differently.
        redacted.pop("generated_at", None)

        return {
            "schema_version": "l9.corpus-event/v1",
            "producer_id": PRODUCER_ID,
            "producer_contract": PRODUCER_CONTRACT,
            "sdk_contract": SDK_CONTRACT,
            "event_id": f"finding-bundle_{producer_event_hash}",
            "event_class": EVENT_CLASS,
            "event_time": str(native["generated_at"]),
            "snapshot_or_run_id": snapshot_id,
            "redaction_status": REDACTION_STATUS,
            "limitations": [str(item) for item in native.get("limitations", [])]
            + scan_completeness_limitations(native),
            "unknowns": [],
            "lineage": {
                "producer_event_hash": producer_event_hash,
                "parent_event_ids": [],
            },
            "payload": {
                "repository_pseudonym": repository_pseudonym(
                    repository=repository,
                    pseudonym_key=pseudonym_key,
                ),
                "bundle": redacted,
            },
        }
