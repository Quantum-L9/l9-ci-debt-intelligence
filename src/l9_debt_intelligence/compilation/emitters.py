from __future__ import annotations

from typing import Any

from l9_debt_intelligence.snapshots.hashing import (
    namespaced_document_hash,
)

from .regression import (
    RULESET_DIGEST_UNAVAILABLE,
    SDK_REVISION,
    SDK_RULE_REFERENCES,
    SDK_VERSION,
)


def generated_invariant(
    candidate: dict[str, Any],
) -> dict[str, Any]:
    identity = {
        "candidate_id": candidate["candidate_id"],
        "statement": candidate["title"],
    }
    return {
        "schema_version": "l9.generated-invariant/v1",
        "invariant_id": namespaced_document_hash(
            "invariant_",
            identity,
        ),
        "candidate_id": candidate["candidate_id"],
        "statement": candidate["title"],
        "scope": candidate["match_contract"]["event_class"],
        "severity": (
            "warning" if candidate["state"] == "promotion_eligible" else "info"
        ),
        "evidence": {
            "source_snapshot_id": candidate["source_snapshot_id"],
            "analysis_run_id": candidate["analysis_run_id"],
            "recurrence_fingerprint": candidate["recurrence_fingerprint"],
        },
        "state": "candidate",
    }


#: Why a fingerprint-only candidate is not a rule (D22, K08).
NOT_EXECUTABLE_FINGERPRINT = (
    "fingerprint_only: no executable SDK rule backs this candidate (D22); "
    "emitted not_executable and never packed"
)


def executability(
    candidate: dict[str, Any],
    *,
    status: str,
    reason: str | None,
) -> dict[str, Any]:
    """One row of ``executability.json`` for one candidate."""
    return {
        "candidate_id": candidate["candidate_id"],
        "candidate_kind": candidate["candidate_kind"],
        "status": status,
        "reason": reason,
    }


def semgrep_reference(
    candidate: dict[str, Any],
    results: list[dict[str, Any]],
    provenance: dict[str, str | None],
) -> dict[str, Any]:
    """The executable artifact of a reference candidate (Path A).

    It names a Semgrep rule the SDK already packages and the profile that runs
    it through ``l9_ci.evaluation.evaluate_source``; it carries no rule body,
    so nothing here can be mistaken for a new rule or a pack rule.
    """
    canonical_rule_id = candidate["match_contract"]["canonical_rule_id"]
    reference = SDK_RULE_REFERENCES[canonical_rule_id]
    provider_versions = sorted(
        {str(item["provider_version"]) for item in results if item["provider_version"]}
    )
    return {
        "schema": "l9.semgrep-rule-reference/v1",
        "candidate_id": candidate["candidate_id"],
        "canonical_rule_id": canonical_rule_id,
        "provider_rule_id": reference["provider_rule_id"],
        "evaluator": "l9_ci.evaluation.evaluate_source",
        "ruleset": reference["ruleset"],
        "pack": None,
        "sdk": {
            "pinned": {"version": SDK_VERSION, "revision": SDK_REVISION},
            "executed": dict(provenance),
        },
        "provider_versions": provider_versions,
        "ruleset_digest": None,
        "state": "candidate",
        "blocking": False,
        "automatic_fix": False,
        "held_out_results": [
            {
                "fixture_id": item["fixture_id"],
                "expected": item["expected"],
                "observed": item["observed"],
                "status": item["status"],
            }
            for item in results
        ],
        "lineage": {
            "source_snapshot_id": candidate["source_snapshot_id"],
            "analysis_run_id": candidate["analysis_run_id"],
            "recurrence_fingerprint": candidate["recurrence_fingerprint"],
        },
        "limitations": sorted(
            {
                *reference["coverage_limitations"],
                RULESET_DIGEST_UNAVAILABLE,
                *_provenance_limitations(provenance),
            }
        ),
    }


def _provenance_limitations(provenance: dict[str, str | None]) -> list[str]:
    """Say when the SDK that ran cannot be shown to be the pinned one."""
    executed = provenance.get("revision")
    if SDK_REVISION is None:
        return [
            "sdk pin unknown: uv.lock records no l9-ci commit for this checkout; "
            f"executed {executed}"
        ]
    if executed is None:
        return [
            "sdk provenance unknown: the executing SDK recorded no revision; "
            f"pinned {SDK_REVISION}"
        ]
    if executed != SDK_REVISION:
        return [f"sdk provenance: executed {executed}, pinned {SDK_REVISION}"]
    return []
