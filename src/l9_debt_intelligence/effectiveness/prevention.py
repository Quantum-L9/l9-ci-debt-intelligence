"""How often a rule's defect arrives in merged changes, before and after it shipped.

A change observation records one merged change. A measurement splits a set of
them at the moment one rule shipped and counts, per window, what the evaluated
changes added. The producer's own baseline classification decides what is new;
nothing here reads a repository or a scanner report.

A change whose evaluation is missing, incomplete, unresolved or silent about
the rule is unknown. It is never counted as a change without occurrences.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from l9_debt_intelligence.contracts.canonical import canonical_json
from l9_debt_intelligence.ingestion.identity import repository_pseudonym
from l9_debt_intelligence.snapshots.hashing import (
    namespaced_document_hash,
    sha256_bytes,
)

from .errors import EffectivenessError
from .recommendations import MINIMUM_RULE_SAMPLE

OBSERVATION_SCHEMA_VERSION = "l9.change-observation/v1"
MEASUREMENT_SCHEMA_VERSION = "l9.prevention-measurement/v1"

COMPLETE = "complete"
INCOMPLETE = "incomplete"
NOT_SCANNED = "not_scanned"

#: Why a change is unknown for a rule. When several deliveries of one change
#: are all unknown, the first reason in this order is the one reported.
UNKNOWN_REASONS = (
    "conflicting_deliveries",
    "baseline_status_unknown",
    "rule_not_evaluated",
    "evaluation_incomplete",
    "not_scanned",
)

LIMITATIONS = (
    "association only: the measurement does not establish that the rule caused "
    "any difference",
    "exposure is not recorded: which surfaces received the pack, and whether a "
    "change was written on one of them, is unknown",
    "other changes in the period (people, tools, repositories, kinds of work) "
    "are not controlled for",
    "the before-window and the after-window can have unequal lengths; compare "
    "rates per evaluated change, not counts",
    "reaching the minimum sample is not evidence that the rule works: when new "
    "occurrences were rare before the ship time, a window of that size is likely "
    "to hold none either way",
    "an occurrence is new when the producer's baseline does not hold the same "
    "matched code, so editing the code inside an existing occurrence counts as "
    "a new occurrence",
)


class PreventionMeasurementError(EffectivenessError):
    """The change observations cannot be measured together."""


def parse_utc(value: str) -> datetime:
    """An offset-aware timestamp as UTC; a naive one has no defined instant."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise PreventionMeasurementError("a timestamp must carry a UTC offset")
    return parsed.astimezone(UTC)


def _render_utc(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def change_identity(*, repository_identity: str, pull_request: int) -> str:
    """One identity per pull request, whatever commit form it was merged in.

    `repository_identity` is the keyed pseudonym, so the identity cannot be
    reversed by enumerating repository names and numbers.
    """
    return namespaced_document_hash(
        "change_",
        {"pull_request": pull_request, "repository_identity": repository_identity},
    )


def _bundle_is_complete(bundle: Mapping[str, Any]) -> bool:
    """Whether the bundle itself proves the run complete.

    A record the bundle does not hold proves nothing: absent failures are not
    "no failures", and a provider without a coverage entry is not covered.
    """
    coverage = bundle.get("coverage") or []
    return (
        bool(coverage)
        and len(coverage) >= len(bundle["providers"])
        and bundle.get("provider_failures") == []
        and all(
            item["status"] == "complete" and item["files_analyzed"] > 0
            for item in coverage
        )
    )


def _evaluator(bundle: Mapping[str, Any]) -> str | None:
    """The SDK and provider versions, or None when one of them is not recorded."""
    versions = [("l9-ci-sdk", bundle.get("SDK_version"))] + sorted(
        (str(item["provider_id"]), item.get("provider_version"))
        for item in bundle["providers"]
    )
    if len(versions) == 1 or any(v in (None, "", "unknown") for _, v in versions):
        return None
    return "+".join(f"{name}@{version}" for name, version in versions)


def _count_findings(bundle: Mapping[str, Any]) -> tuple[dict[str, Counter[str]], int]:
    """New and unknown findings per rule, and those no rule can be named for.

    A finding is new or pre-existing only when it is reported once and every
    classification of it says the same. Anything else is unknown.
    """
    statuses: dict[str, set[str | None]] = defaultdict(set)
    for item in bundle["classifications"]:
        statuses[item["finding_id"]].add(item.get("baseline_status"))
    reported = Counter(finding["finding_id"] for finding in bundle["findings"])
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    unattributed = sum(
        value != {"pre_existing"}
        for finding_id, value in statuses.items()
        if finding_id not in reported
    )
    for finding in bundle["findings"]:
        finding_id = finding["finding_id"]
        known = statuses.get(finding_id) if reported[finding_id] == 1 else None
        if known == {"pre_existing"}:
            continue
        rule_id = finding.get("canonical_rule_id")
        if rule_id is None:
            unattributed += 1
        else:
            counts[rule_id]["new" if known == {"new"} else "unknown"] += 1
    return counts, unattributed


def observe_change(
    bundle: Mapping[str, Any] | None,
    *,
    repository: str,
    pseudonym_key: bytes,
    pull_request: int,
    merged_at: str,
    evaluated_rules: Iterable[str],
) -> dict[str, Any]:
    """Reduce one baseline-classified SDK finding bundle to a change observation.

    `evaluated_rules` are the canonical rule ids the run's rulepack composition
    declares; the finding bundle does not list them itself. A complete run
    records all of them. An incomplete run records only the rules it reported a
    new finding for, which is a floor and not an evaluation. A new or unresolved
    finding without a canonical rule could belong to any rule, so it is unknown
    for each of them. `bundle` is None when the change was not scanned or its
    scan did not finish.
    """
    repository_identity = repository_pseudonym(
        repository=repository, pseudonym_key=pseudonym_key
    )
    evaluation = NOT_SCANNED
    evaluator: str | None = None
    rules: list[dict[str, Any]] = []
    if bundle is not None:
        evaluation = COMPLETE if _bundle_is_complete(bundle) else INCOMPLETE
        evaluator = _evaluator(bundle)
        counts, unattributed = _count_findings(bundle)
        rules = [
            {
                "canonical_rule_id": rule_id,
                "new_finding_count": counts[rule_id]["new"],
                "unknown_baseline_count": counts[rule_id]["unknown"] + unattributed,
            }
            for rule_id in sorted(set(evaluated_rules))
            if evaluation == COMPLETE or counts[rule_id]["new"]
        ]
    return {
        "schema_version": OBSERVATION_SCHEMA_VERSION,
        "repository_identity": repository_identity,
        "change_id": change_identity(
            repository_identity=repository_identity, pull_request=pull_request
        ),
        "merged_at": _render_utc(parse_utc(merged_at)),
        "evaluation": evaluation,
        "evaluator": evaluator,
        "evaluated_rules": rules,
    }


@dataclass(frozen=True)
class _Verdict:
    """The new-occurrence counts one delivery allows for a rule.

    `reason` is None when the delivery establishes one exact count. A floor
    above the ceiling allows none: the delivery contradicts itself.
    """

    floor: int
    ceiling: float
    reason: str | None


_CONTRADICTION = _Verdict(1, 0, "conflicting_deliveries")


def _judge(observation: Mapping[str, Any], rule_id: str) -> _Verdict:
    rows = [
        row
        for row in observation["evaluated_rules"]
        if row["canonical_rule_id"] == rule_id
    ]
    if len(rows) > 1:
        return _CONTRADICTION
    new = int(rows[0]["new_finding_count"]) if rows else 0
    if observation["evaluation"] == NOT_SCANNED:
        return _CONTRADICTION if rows else _Verdict(0, math.inf, "not_scanned")
    if observation["evaluation"] != COMPLETE:
        return _Verdict(new, math.inf, "evaluation_incomplete")
    if not rows:
        return _Verdict(0, math.inf, "rule_not_evaluated")
    unresolved = int(rows[0]["unknown_baseline_count"])
    if unresolved:
        return _Verdict(new, new + unresolved, "baseline_status_unknown")
    return _Verdict(new, new, None)


def _reduce(deliveries: list[Mapping[str, Any]], rule_id: str) -> dict[str, Any]:
    """One change from all its deliveries, whatever their order.

    The change is evaluated only when a delivery establishes an exact count and
    every other delivery allows that count. So a repeated scan can supply what
    an earlier one missed, but it cannot overrule an occurrence that another
    delivery reported. The merge time is the earliest reported one.
    """
    verdicts = [_judge(item, rule_id) for item in deliveries]
    exact = {verdict.floor for verdict in verdicts if verdict.reason is None}
    count: int | None = None
    reason: str | None = None
    if not exact:
        reasons = {verdict.reason for verdict in verdicts}
        reason = next(value for value in UNKNOWN_REASONS if value in reasons)
    elif all(v.floor <= value <= v.ceiling for v in verdicts for value in exact):
        count = exact.pop()
    else:
        reason = "conflicting_deliveries"
    return {
        "repository_identity": deliveries[0]["repository_identity"],
        "change_id": deliveries[0]["change_id"],
        "merged_at": _render_utc(min(parse_utc(i["merged_at"]) for i in deliveries)),
        "new_occurrences": count,
        "unknown_reason": reason,
    }


def _window(rows: list[dict[str, Any]]) -> dict[str, Any]:
    evaluated = [r["new_occurrences"] for r in rows if r["unknown_reason"] is None]
    reasons = Counter(r["unknown_reason"] for r in rows)
    occurrences = sum(evaluated)
    return {
        "changes_observed": len(rows),
        "changes_evaluated": len(evaluated),
        "changes_unknown": len(rows) - len(evaluated),
        "unknown_reasons": {reason: reasons[reason] for reason in UNKNOWN_REASONS},
        "changes_with_new_occurrence": (
            sum(value > 0 for value in evaluated) if evaluated else None
        ),
        "new_occurrences": occurrences if evaluated else None,
        "new_occurrences_per_100_evaluated_changes": (
            round(100 * occurrences / len(evaluated), 12) if evaluated else None
        ),
    }


def measure_prevention(
    observations: Iterable[Mapping[str, Any]],
    *,
    canonical_rule_id: str,
    shipped_at: str,
) -> dict[str, Any]:
    """Measure one rule before and after `shipped_at`.

    The windows are half-open: a change merged exactly at the ship time belongs
    to the after-window. Counts made under different rule definitions are not
    comparable: observations from different evaluators are refused, and an
    evaluator that was not recorded rules out a comparison.
    """
    shipped = parse_utc(shipped_at)
    grouped: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    evaluators: set[str] = set()
    evaluator_recorded = True
    for item in observations:
        if item["schema_version"] != OBSERVATION_SCHEMA_VERSION:
            raise PreventionMeasurementError("unsupported change-observation schema")
        if item["evaluation"] == COMPLETE:
            if item["evaluator"] is None:
                evaluator_recorded = False
            else:
                evaluators.add(item["evaluator"])
        grouped[(item["repository_identity"], item["change_id"])].append(item)
    if len(evaluators) > 1:
        raise PreventionMeasurementError(
            "change observations from different evaluators cannot be compared: "
            + ", ".join(sorted(evaluators))
        )
    rows = [_reduce(grouped[key], canonical_rule_id) for key in sorted(grouped)]
    before = _window([r for r in rows if parse_utc(r["merged_at"]) < shipped])
    after = _window([r for r in rows if parse_utc(r["merged_at"]) >= shipped])
    reasons = []
    if (
        min(before["changes_evaluated"], after["changes_evaluated"])
        < MINIMUM_RULE_SAMPLE
    ):
        reasons.append("minimum_sample_not_reached")
    if not evaluator_recorded:
        reasons.append("evaluator_not_recorded")
    rate = "new_occurrences_per_100_evaluated_changes"
    document = {
        "schema_version": MEASUREMENT_SCHEMA_VERSION,
        "canonical_rule_id": canonical_rule_id,
        "shipped_at": _render_utc(shipped),
        "evaluator": next(iter(evaluators), None) if evaluator_recorded else None,
        "observation_set_hash": sha256_bytes(canonical_json(rows)),
        "before": before,
        "after": after,
        "comparison": {
            "state": "insufficient_evidence" if reasons else "compared",
            "reasons": reasons,
            "minimum_evaluated_changes": MINIMUM_RULE_SAMPLE,
            "rate_difference": (
                None if reasons else round(after[rate] - before[rate], 12)
            ),
        },
        "limitations": list(LIMITATIONS),
    }
    return {
        **document,
        "measurement_id": namespaced_document_hash("prevention_", document),
    }
