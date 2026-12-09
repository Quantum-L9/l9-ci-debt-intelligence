from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from l9_debt_intelligence.contracts.canonical import canonical_json
from l9_debt_intelligence.snapshots.hashing import (
    sha256_bytes,
    sha256_file,
)

from .errors import CompilationVerificationError

#: Marks of a fingerprint placeholder presented as a rule (D22). Any verified
#: artifact carrying one is refused, whatever its manifest says.
PLACEHOLDER_MARKERS = (b"L9_CANDIDATE_", b"candidate_placeholder")


def verify_compilation(path: Path) -> dict[str, Any]:
    path = path.resolve()
    manifest_path = path / "manifest.json"
    if not manifest_path.is_file():
        raise CompilationVerificationError("compiler manifest does not exist")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != "l9.compiler-manifest/v1":
        raise CompilationVerificationError("unsupported compiler manifest")
    if manifest.get("compilation_id") != path.name:
        raise CompilationVerificationError("compilation directory identity mismatch")
    file_map = {
        "candidates": path / "candidates.json",
        "invariants": path / "generated-invariants.json",
        "regression-fixtures": (path / "regression-fixtures.json"),
        "regression-results": (path / "regression-results.json"),
        "executability": path / "executability.json",
    }
    for key, expected_hash in manifest["artifact_hashes"].items():
        artifact = file_map.get(key)
        if artifact is None:
            prefix, candidate_id = key.split("/", 1)
            extension = "yaml" if prefix == "ast-grep" else "json"
            artifact = path / prefix / f"{candidate_id}.{extension}"
        if not artifact.is_file():
            raise CompilationVerificationError(f"missing compiler artifact: {key}")
        if key.startswith(("ast-grep/", "sdk-contracts/", "semgrep-references/")):
            content = artifact.read_bytes()
            if any(marker in content for marker in PLACEHOLDER_MARKERS):
                raise CompilationVerificationError(
                    f"placeholder rule is not a rule (D22): {key}"
                )
        if artifact.suffix == ".json":
            document = json.loads(artifact.read_text(encoding="utf-8"))
            actual = sha256_bytes(canonical_json(document))
        else:
            actual = sha256_file(artifact)
        if actual != expected_hash:
            raise CompilationVerificationError(
                f"compiler artifact hash mismatch: {key}"
            )
    deterministic_document = {
        key: manifest[key]
        for key in (
            "compilation_id",
            "compiler_version",
            "source_snapshot_id",
            "analysis_run_id",
            "candidate_count",
            "compiled_candidate_count",
            "promotion_eligible_count",
            "artifact_hashes",
            "regression_summary",
            "limitations",
        )
    }
    output_hash = sha256_bytes(canonical_json(deterministic_document))
    if output_hash != manifest["deterministic_output_hash"]:
        raise CompilationVerificationError("compiler deterministic hash mismatch")
    executable = _executable_candidates(path, manifest)
    if manifest["regression_summary"]["failed"] != 0:
        raise CompilationVerificationError("compiler regressions contain failures")
    return {
        "schema_version": "l9.compilation-verification/v1",
        "status": "valid",
        "compilation_id": manifest["compilation_id"],
        "source_snapshot_id": manifest["source_snapshot_id"],
        "analysis_run_id": manifest["analysis_run_id"],
        "candidate_count": manifest["candidate_count"],
        "verified_artifact_count": len(manifest["artifact_hashes"]),
        "executable_candidate_count": len(executable),
        "deterministic_output_hash": output_hash,
    }


def _executable_candidates(path: Path, manifest: dict[str, Any]) -> list[str]:
    """Candidates marked executable, each backed by its verified reference."""
    if "executability" not in manifest["artifact_hashes"]:
        raise CompilationVerificationError(
            "compiler manifest has no executability catalog"
        )
    catalog = json.loads((path / "executability.json").read_text(encoding="utf-8"))
    executable = [
        str(row["candidate_id"])
        for row in catalog.get("candidates", [])
        if row.get("status") == "executable"
    ]
    for candidate_id in executable:
        if f"semgrep-references/{candidate_id}" not in manifest["artifact_hashes"]:
            raise CompilationVerificationError(
                f"executable candidate has no verified reference: {candidate_id}"
            )
    return executable
