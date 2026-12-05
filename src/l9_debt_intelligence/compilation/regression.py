from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any


def evaluate_fixture(
    candidate: dict[str, Any],
    fixture: dict[str, Any],
) -> dict[str, Any]:
    value = fixture["input"]
    observed = (
        value.get("event_class") == candidate["match_contract"].get("event_class")
        and value.get("recurrence_fingerprint") == candidate["recurrence_fingerprint"]
    )
    expected = bool(fixture["expected_match"])
    return {
        "schema_version": "l9.regression-result/v1",
        "candidate_id": candidate["candidate_id"],
        "fixture_id": fixture["fixture_id"],
        "fixture_class": fixture["fixture_class"],
        "status": "passed" if observed == expected else "failed",
        "expected": expected,
        "observed": observed,
    }


#: The one executable candidate kind (ADR 0026 decision 2a, Path A): a
#: reference to a Semgrep rule the SDK already packages, run through its
#: public ``evaluate_source`` with a packaged profile and no pack.
SEMGREP_REFERENCE_KIND = "semgrep_reference"

Evaluator = Callable[[str, str, str], Any]


def _default_evaluator() -> Evaluator | None:
    # Imported by name: the SDK ships no type information, and its public
    # evaluator is an optional dependency of compilation.
    try:
        module = importlib.import_module("l9_ci.evaluation")
    except ImportError:
        return None
    evaluate_source = module.evaluate_source

    def run(path: str, content: str, ruleset: str) -> Any:
        return evaluate_source(path, content, ruleset)

    return run


def evaluate_reference(
    reference: dict[str, Any],
    held_out: list[dict[str, Any]],
    *,
    evaluator: Evaluator | None = None,
) -> list[dict[str, Any]]:
    """Run a referenced SDK rule on held-out sources; fail closed.

    Each held-out source declares whether the referenced canonical rule must
    report on it. A source passes only when the evaluation is complete and the
    rule's presence equals that expectation. An unavailable evaluator or an
    incomplete evaluation is a failure, never a pass: a candidate is
    executable only by being executed.
    """
    run = evaluator if evaluator is not None else _default_evaluator()
    canonical_rule_id = str(reference["canonical_rule_id"])
    ruleset = str(reference["ruleset"])
    results: list[dict[str, Any]] = []
    for source in held_out:
        expected = bool(source["expected_match"])
        observed: bool | None = None
        reason: str | None = None
        provider_version: str | None = None
        if run is None:
            reason = "evaluator_unavailable: l9_ci.evaluation is not installed"
        else:
            evaluation = run(str(source["path"]), str(source["content"]), ruleset)
            provider_version = getattr(evaluation, "provider_version", None)
            if not evaluation.complete:
                limitations = "; ".join(evaluation.limitations) or "no limitation given"
                reason = f"evaluation_incomplete: {limitations}"
            else:
                observed = any(
                    finding.canonical_rule_id == canonical_rule_id
                    for finding in evaluation.findings
                )
        results.append(
            {
                "schema_version": "l9.regression-result/v1",
                "candidate_id": reference["candidate_id"],
                "fixture_id": source["fixture_id"],
                "fixture_class": source["fixture_class"],
                "status": "passed" if observed is expected else "failed",
                "expected": expected,
                "observed": observed,
                "reason": reason,
                "canonical_rule_id": canonical_rule_id,
                "ruleset": ruleset,
                "provider_version": provider_version,
            }
        )
    return results
