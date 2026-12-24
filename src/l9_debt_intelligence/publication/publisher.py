from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from l9_debt_intelligence.contracts.canonical import canonical_json

from .crypto import DetachedSignature, public_key_id, sign_digest
from .errors import PublicationGateError
from .gates import (
    GATES,
    MANIFEST_SCHEMA_VERSION,
    GateEvaluation,
    PublicationEvidence,
    evaluate_before_signing,
    evaluate_schema_valid,
    evaluate_signature_verified,
    gate_report,
    unevaluated,
    unmet_gates,
)

CHANNELS = {
    "experimental",
    "shadow",
    "stable",
}


def gate_report_path(publication_manifest_path: Path) -> Path:
    """Where the gate report goes: beside the manifest, named after it."""
    return publication_manifest_path.with_name(
        f"{publication_manifest_path.stem}.gate-report.json"
    )


def sign_publication(
    *,
    build_result_path: Path,
    private_key_path: Path,
    channel: str,
    output_path: Path,
    previous_manifest_path: Path | None = None,
) -> dict[str, Any]:
    """Sign a pack and write its manifest, only when all ten gates are met.

    The gate report is written either way. The private key is not read until
    everything that can be decided without a signature has been decided.
    """
    if channel not in CHANNELS:
        raise PublicationGateError(f"unsupported publication channel: {channel}")
    evidence = PublicationEvidence(build_result_path)
    evaluations = evaluate_before_signing(evidence, previous_manifest_path)
    documents = evaluate_schema_valid(evidence)
    manifest: dict[str, Any] | None = None
    if documents.met and not set(unmet_gates(evaluations)) - {
        "schema_valid",
        "signature_verified",
    }:
        manifest = _signed_manifest(
            evidence=evidence,
            private_key_path=private_key_path,
            channel=channel,
            evaluations=evaluations,
        )
    else:
        evaluations["schema_valid"] = (
            unevaluated("the publication manifest was not built")
            if documents.met
            else documents
        )
        evaluations["signature_verified"] = unevaluated(
            "the archive was not signed, because an earlier gate is not met"
        )
    report = gate_report(evidence=evidence, channel=channel, evaluations=evaluations)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    gate_report_path(output_path).write_bytes(canonical_json(report) + b"\n")
    unmet = unmet_gates(evaluations)
    if unmet or manifest is None:
        raise PublicationGateError(
            "publication refused, gates not met: "
            + ", ".join(f"{gate} ({status})" for gate, status in unmet.items())
        )
    output_path.write_bytes(canonical_json(manifest) + b"\n")
    return manifest


def _signed_manifest(
    *,
    evidence: PublicationEvidence,
    private_key_path: Path,
    channel: str,
    evaluations: dict[str, GateEvaluation],
) -> dict[str, Any] | None:
    """Sign, then decide the two gates that need the signature."""
    not_built = unevaluated("the publication manifest was not built")
    try:
        detached = sign_digest(evidence.archive_sha256, private_key_path)
    except (OSError, TypeError, ValueError) as error:
        evaluations["signature_verified"] = unevaluated(
            f"the archive could not be signed ({type(error).__name__})"
        )
        evaluations["schema_valid"] = not_built
        return None
    signature = evaluate_signature_verified(
        evidence, signature=detached.signature, public_key=detached.public_key
    )
    evaluations["signature_verified"] = signature
    if not signature.met:
        evaluations["schema_valid"] = not_built
        return None
    manifest = _manifest(evidence, channel, detached, evaluations)
    # The manifest records schema_valid, so it is validated once without that
    # entry to decide it, and again as it will be written.
    evaluations["schema_valid"] = evaluate_schema_valid(evidence, manifest)
    manifest["publication_gates"] = _recorded(evaluations)
    evaluations["schema_valid"] = evaluate_schema_valid(evidence, manifest)
    return manifest


def _recorded(evaluations: Mapping[str, GateEvaluation]) -> dict[str, bool]:
    return {gate: evaluations[gate].met for gate in GATES if gate in evaluations}


def _manifest(
    evidence: PublicationEvidence,
    channel: str,
    detached: DetachedSignature,
    evaluations: Mapping[str, GateEvaluation],
) -> dict[str, Any]:
    build = evidence.build
    rollback = evaluations["rollback_available"]
    signature = evaluations["signature_verified"]
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "pack_id": build["pack_id"],
        "pack_version": build["pack_version"],
        "archive_name": build["archive_name"],
        "archive_sha256": signature.evidence["archive_sha256"],
        "archive_size": signature.evidence["archive_size"],
        "signature": detached.signature,
        "public_key": detached.public_key,
        # Derived from the key that actually signed this archive. The consumer
        # looks the trusted verification key up by this id and refuses a key
        # whose recomputed id does not match, so it names the real signer
        # rather than being a label carried alongside it.
        "signer_key_id": public_key_id(detached.public_key),
        "signature_algorithm": detached.algorithm,
        "channel": channel,
        "rollback": {
            "available": rollback.met,
            "previous_pack_version": rollback.evidence["previous_pack_version"],
            "previous_pack_sha256": rollback.evidence["previous_pack_sha256"],
        },
        "publication_gates": _recorded(evaluations),
    }
