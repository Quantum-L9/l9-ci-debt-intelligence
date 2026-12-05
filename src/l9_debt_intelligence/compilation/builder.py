from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

import yaml

from l9_debt_intelligence import __version__
from l9_debt_intelligence.analytics.verify import verify_analytics
from l9_debt_intelligence.contracts.canonical import canonical_json
from l9_debt_intelligence.snapshots.hashing import (
    namespaced_document_hash,
    sha256_bytes,
)

from .candidates import extract_candidates
from .emitters import (
    NOT_EXECUTABLE_FINGERPRINT,
    executability,
    generated_invariant,
    semgrep_reference,
)
from .regression import (
    SDK_RULE_REFERENCES,
    SEMGREP_REFERENCE_KIND,
    UNKNOWN_PROVENANCE,
    Evaluator,
    default_evaluator,
    evaluate_reference,
    held_out_fixtures,
    installed_sdk_provenance,
)

COMPILER_VERSION = f"l9-intelligence/{__version__}"


def write_json(path: Path, value: Any) -> str:
    encoded = canonical_json(value) + b"\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encoded)
    return sha256_bytes(canonical_json(value))


def write_yaml(path: Path, value: Any) -> str:
    text = yaml.safe_dump(
        value,
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=True,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return sha256_bytes(text.encode("utf-8"))


def build_compilation(
    *,
    analysis_path: Path,
    compilation_root: Path,
    evaluator: Evaluator | None = None,
    evaluator_provenance: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    verification = verify_analytics(analysis_path)
    candidates = extract_candidates(analysis_path)
    if evaluator is None:
        evaluator = default_evaluator()
        provenance = installed_sdk_provenance()
    else:
        provenance = dict(evaluator_provenance or UNKNOWN_PROVENANCE)
    # Regression runs before anything is written: its outcome is part of the
    # compilation's identity, so a compile whose evaluator was unavailable and
    # a retry after it recovers are different compilations, not a collision.
    fixtures: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    executability_rows: list[dict[str, Any]] = []
    references: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    for candidate in candidates:
        if candidate["candidate_kind"] != SEMGREP_REFERENCE_KIND:
            # D22 / K08: a fingerprint is not a rule. No rule artifact and no
            # fixture is written, so nothing can confirm it or pack it.
            executability_rows.append(
                executability(
                    candidate,
                    status="not_executable",
                    reason=NOT_EXECUTABLE_FINGERPRINT,
                )
            )
            continue
        # A reference is executable only by being executed: its rule runs on
        # reviewed held-out sources through the public SDK evaluator, whatever
        # the candidate's score.
        canonical = candidate["match_contract"]["canonical_rule_id"]
        candidate_fixtures = held_out_fixtures(candidate)
        candidate_results = evaluate_reference(
            {
                "candidate_id": candidate["candidate_id"],
                "canonical_rule_id": canonical,
                "ruleset": SDK_RULE_REFERENCES[canonical]["ruleset"],
            },
            candidate_fixtures,
            evaluator=evaluator,
        )
        fixtures.extend(
            {key: value for key, value in fixture.items() if key != "content"}
            for fixture in candidate_fixtures
        )
        results.extend(candidate_results)
        not_run = [item for item in candidate_results if item["reason"]]
        if not_run:
            executability_rows.append(
                executability(
                    candidate,
                    status="not_executable",
                    reason=(
                        "regression_not_run: "
                        + "; ".join(sorted({str(item["reason"]) for item in not_run}))
                    ),
                )
            )
            continue
        executability_rows.append(
            executability(candidate, status="executable", reason=None)
        )
        references.append((candidate, candidate_results))
    identity = {
        "compiler_version": COMPILER_VERSION,
        "source_snapshot_id": verification["source_snapshot_id"],
        "analysis_run_id": verification["analysis_run_id"],
        "candidate_ids": [candidate["candidate_id"] for candidate in candidates],
        "executability": sorted(
            (row["candidate_id"], row["status"], row["reason"] or "")
            for row in executability_rows
        ),
        "evaluator_provenance": provenance,
    }
    compilation_id = namespaced_document_hash(
        "compile_",
        identity,
    )
    destination = compilation_root.resolve() / compilation_id
    compilation_root.resolve().mkdir(
        parents=True,
        exist_ok=True,
    )
    temporary = Path(
        tempfile.mkdtemp(
            prefix=f".{compilation_id}.",
            dir=compilation_root.resolve(),
        )
    )
    try:
        artifact_hashes: dict[str, str] = {}
        artifact_hashes["candidates"] = write_json(
            temporary / "candidates.json",
            {
                "schema": "l9.candidate-rule-catalog/v1",
                "candidates": candidates,
            },
        )
        invariants = [
            generated_invariant(candidate)
            for candidate in candidates
            if candidate["state"] != "deferred"
        ]
        artifact_hashes["invariants"] = write_json(
            temporary / "generated-invariants.json",
            {
                "schema": "l9.generated-invariant-catalog/v1",
                "invariants": invariants,
            },
        )
        for candidate, candidate_results in references:
            artifact_hashes[f"semgrep-references/{candidate['candidate_id']}"] = (
                write_json(
                    temporary
                    / "semgrep-references"
                    / f"{candidate['candidate_id']}.json",
                    semgrep_reference(candidate, candidate_results, provenance),
                )
            )
        artifact_hashes["executability"] = write_json(
            temporary / "executability.json",
            {
                "schema": "l9.candidate-executability/v1",
                "candidates": sorted(
                    executability_rows, key=lambda item: item["candidate_id"]
                ),
            },
        )
        artifact_hashes["regression-fixtures"] = write_json(
            temporary / "regression-fixtures.json",
            {
                "schema": "l9.regression-fixture-catalog/v1",
                "fixtures": sorted(
                    fixtures,
                    key=lambda item: item["fixture_id"],
                ),
            },
        )
        artifact_hashes["regression-results"] = write_json(
            temporary / "regression-results.json",
            {
                "schema": "l9.regression-result-catalog/v1",
                "results": sorted(
                    results,
                    key=lambda item: item["fixture_id"],
                ),
            },
        )
        passed = sum(result["status"] == "passed" for result in results)
        failed = sum(result["status"] == "failed" for result in results)
        deterministic_document = {
            "compilation_id": compilation_id,
            "compiler_version": COMPILER_VERSION,
            "source_snapshot_id": verification["source_snapshot_id"],
            "analysis_run_id": verification["analysis_run_id"],
            "candidate_count": len(candidates),
            "compiled_candidate_count": sum(
                candidate["state"] != "deferred" for candidate in candidates
            ),
            "promotion_eligible_count": sum(
                candidate["state"] == "promotion_eligible" for candidate in candidates
            ),
            "artifact_hashes": dict(sorted(artifact_hashes.items())),
            "regression_summary": {
                "fixture_count": len(results),
                "passed": passed,
                "failed": failed,
            },
            "limitations": sorted(
                {
                    limitation
                    for candidate in candidates
                    for limitation in candidate["limitations"]
                }
            ),
        }
        manifest = {
            "schema_version": "l9.compiler-manifest/v1",
            **deterministic_document,
            "deterministic_output_hash": sha256_bytes(
                canonical_json(deterministic_document)
            ),
        }
        write_json(temporary / "manifest.json", manifest)
        if failed:
            raise RuntimeError(f"{failed} compiler regression fixtures failed")
        if destination.exists():
            existing = json.loads(
                (destination / "manifest.json").read_text(encoding="utf-8")
            )
            if (
                existing["deterministic_output_hash"]
                != manifest["deterministic_output_hash"]
            ):
                raise RuntimeError("compilation identity collision")
            shutil.rmtree(temporary)
        else:
            os.replace(temporary, destination)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return {
        "schema_version": "l9.compilation-build-result/v1",
        "compilation_id": compilation_id,
        "compilation_path": destination.as_posix(),
        "manifest_path": (destination / "manifest.json").as_posix(),
        "candidate_count": len(candidates),
        "compiled_candidate_count": sum(
            candidate["state"] != "deferred" for candidate in candidates
        ),
        "promotion_eligible_count": sum(
            candidate["state"] == "promotion_eligible" for candidate in candidates
        ),
        "deterministic_output_hash": manifest["deterministic_output_hash"],
    }
