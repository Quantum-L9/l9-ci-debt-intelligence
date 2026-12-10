"""Canonical rule attribution from an SDK finding-bundle pair.

The CI-job miner can only ever name a failure by its job and failed steps
(`normalization.py`, `historical_noncanonical`), so no historical repair could
attach to a canonical rule. This module is the one place a historical event
may carry `identity_authority: canonical`, and only on producer evidence:

* two `l9.finding-bundle/v1` documents from the SDK, one scanning the merge
  commit of a pull request and one scanning that commit's first parent;
* the canonical rule id named by the SDK itself in the parent's findings;
* the pull request's own head CI as the equivalent validation.

A green CI run without the bundle pair attributes nothing. The SDK fingerprint
includes the finding's line and column, so an edit above a finding retires its
fingerprint and mints a new one. Attribution is therefore decided per path, by
the change in the rule's finding count, never by a vanished fingerprint alone:

* count falls (``k = before - after > 0``): ``k`` repairs, whose outcome is the
  head CI's -- ``clean_verified``, ``new_failure`` (a failed repair, kept), or
  ``outcome_unknown``;
* count does not fall although fingerprints changed: churn, not a repair;
* the path was deleted by the change: removal is not a verified repair, so the
  event is kept with ``outcome_unknown``.

Nothing here reads the network or the corpus; the caller supplies the PR facts
it already harvested.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from l9_debt_intelligence.contracts.canonical import sha256_document

from .admission import HISTORICAL_EVENT_SCHEMA, _digest_revision

FINDING_BUNDLE_SCHEMA = "l9.finding-bundle/v1"
Validation = Literal["success", "failure", "unknown"]

_SUCCESS_CONCLUSIONS = frozenset({"success", "neutral", "skipped"})
_FAILURE_CONCLUSIONS = frozenset({"failure", "timed_out", "action_required"})


class BundleAttributionError(ValueError):
    """The bundle pair is not evidence for this pull request; attribute nothing."""


@dataclass(frozen=True)
class PathOutcome:
    """Local report row. The path never enters an event."""

    path: str
    before: int
    after: int
    classification: Literal["repaired", "churn", "unchanged", "path_removed"]
    repairs: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "before": self.before,
            "after": self.after,
            "classification": self.classification,
            "repairs": self.repairs,
        }


@dataclass(frozen=True)
class BundleAttribution:
    events: tuple[dict[str, Any], ...]
    paths: tuple[PathOutcome, ...]
    validation: Validation


def head_validation(
    check_runs: Iterable[Mapping[str, Any]], *, head_sha: str
) -> Validation:
    """The pull request head's CI verdict from its own check runs.

    ``success`` only when at least one completed run exists at the head and
    every completed run passed; ``failure`` when any concluded in failure;
    anything else -- no runs, runs still pending, cancelled or stale -- is
    ``unknown`` rather than a guess.
    """
    conclusions = [
        str(run.get("conclusion"))
        for run in check_runs
        if run.get("head_sha") == head_sha
    ]
    if any(item in _FAILURE_CONCLUSIONS for item in conclusions):
        return "failure"
    if conclusions and all(item in _SUCCESS_CONCLUSIONS for item in conclusions):
        return "success"
    return "unknown"


def attribute_bundle_pair(
    *,
    base_bundle: Mapping[str, Any],
    head_bundle: Mapping[str, Any],
    canonical_rule_id: str,
    merge_revision: str,
    merge_parents: Sequence[str],
    validation: Validation,
    removed_paths: Iterable[str],
    repository_identity: str,
    occurred_at: str,
    pull_request: int,
) -> BundleAttribution:
    _require_bundle(base_bundle, "base")
    _require_bundle(head_bundle, "head")
    head_revision = _revision(head_bundle)
    base_revision = _revision(base_bundle)
    if head_revision != merge_revision:
        raise BundleAttributionError(
            "head bundle did not scan the pull request's merge commit"
        )
    if not merge_parents or base_revision != merge_parents[0]:
        raise BundleAttributionError(
            "base bundle did not scan the merge commit's first parent"
        )
    before = _rule_paths(base_bundle, canonical_rule_id)
    if not before:
        raise BundleAttributionError(
            "the SDK did not name the canonical rule in the base bundle"
        )
    after = _rule_paths(head_bundle, canonical_rule_id)
    before_prints = _rule_fingerprints(base_bundle, canonical_rule_id)
    after_prints = _rule_fingerprints(head_bundle, canonical_rule_id)
    removed = set(removed_paths)

    outcome = {
        "success": "clean_verified",
        "failure": "new_failure",
        "unknown": "outcome_unknown",
    }[validation]
    provenance = {
        "attribution": "sdk_finding_bundle_pair",
        "base_bundle_sha256": sha256_document(dict(base_bundle)),
        "head_bundle_sha256": sha256_document(dict(head_bundle)),
        "base_revision": _digest_revision(base_revision),
        "head_revision": _digest_revision(head_revision),
        "sdk_version": head_bundle.get("SDK_version"),
        "providers": _providers(head_bundle),
    }

    paths: list[PathOutcome] = []
    events: list[dict[str, Any]] = []
    for path in sorted(before):
        count_before = before[path]
        count_after = after.get(path, 0)
        if path in removed:
            paths.append(PathOutcome(path, count_before, 0, "path_removed", 0))
            for _ in range(count_before):
                events.append(
                    _event(
                        merge_revision=merge_revision,
                        ordinal=len(events),
                        rule=canonical_rule_id,
                        outcome="outcome_unknown",
                        equivalent=False,
                        repository_identity=repository_identity,
                        occurred_at=occurred_at,
                        pull_request=pull_request,
                        provenance=provenance,
                        limitations=(
                            "finding path was deleted by the change; removal is "
                            "not a verified repair",
                        ),
                    )
                )
            continue
        repairs = count_before - count_after
        if repairs > 0:
            paths.append(
                PathOutcome(path, count_before, count_after, "repaired", repairs)
            )
            for _ in range(repairs):
                events.append(
                    _event(
                        merge_revision=merge_revision,
                        ordinal=len(events),
                        rule=canonical_rule_id,
                        outcome=outcome,
                        equivalent=validation != "unknown",
                        repository_identity=repository_identity,
                        occurred_at=occurred_at,
                        pull_request=pull_request,
                        provenance=provenance,
                        limitations=(),
                    )
                )
            continue
        changed = bool(before_prints.get(path, set()) - after_prints.get(path, set()))
        paths.append(
            PathOutcome(
                path,
                count_before,
                count_after,
                "churn" if changed else "unchanged",
                0,
            )
        )
    return BundleAttribution(tuple(events), tuple(paths), validation)


def _event(
    *,
    merge_revision: str,
    ordinal: int,
    rule: str,
    outcome: str,
    equivalent: bool,
    repository_identity: str,
    occurred_at: str,
    pull_request: int,
    provenance: Mapping[str, Any],
    limitations: tuple[str, ...],
) -> dict[str, Any]:
    episode = sha256_document(
        {"merge_revision": merge_revision, "rule": rule, "n": ordinal}
    )
    unknowns: list[dict[str, str]] = []
    if outcome == "outcome_unknown":
        unknowns.append({"field": "historical_outcome", "reason": "unavailable"})
    if not equivalent:
        unknowns.append({"field": "validation_equivalence", "reason": "unavailable"})
    return {
        "schema_version": HISTORICAL_EVENT_SCHEMA,
        "event_id": f"historical.bundle.{episode}.verification",
        "episode_id": f"bundle-{episode}",
        "observation_kind": "verification_outcome",
        "occurred_at": occurred_at,
        "repository_identity": repository_identity,
        "snapshot_or_run_id": f"revision:{_digest_revision(merge_revision)}",
        "parent_event_ids": [],
        "failure": {
            "semantic_failure_identity": rule,
            "identity_authority": "canonical",
        },
        "intervention": None,
        "validation": {"outcome": outcome, "equivalent_validation": equivalent},
        "historical_evidence": {
            "grade": "B" if equivalent else "U",
            "attribution_strength": "producer_bundle_pair",
            "suspected_flake": False,
        },
        "source": {"provider": "github", "pull_request": pull_request},
        "limitations": list(limitations),
        "unknowns": unknowns,
        "provenance": dict(provenance),
    }


def _require_bundle(bundle: Mapping[str, Any], label: str) -> None:
    if bundle.get("schema") != FINDING_BUNDLE_SCHEMA:
        raise BundleAttributionError(f"{label} bundle is not {FINDING_BUNDLE_SCHEMA}")
    failures = bundle.get("provider_failures")
    if failures:
        raise BundleAttributionError(f"{label} bundle reports provider failures")
    # Only a complete scan can show a finding is gone. A partial one (a rule
    # timed out, a file was skipped) may simply not have looked: that is an
    # unknown, never a repair or a churn.
    coverage = [
        item for item in bundle.get("coverage") or [] if isinstance(item, Mapping)
    ]
    if not coverage or any(item.get("status") != "complete" for item in coverage):
        raise BundleAttributionError(f"{label} bundle coverage is not complete")


def _revision(bundle: Mapping[str, Any]) -> str:
    snapshot = bundle.get("snapshot")
    revision = snapshot.get("revision") if isinstance(snapshot, Mapping) else None
    if not isinstance(revision, str) or not revision:
        raise BundleAttributionError("bundle names no scanned revision")
    return revision


def _rule_findings(bundle: Mapping[str, Any], rule: str) -> Iterable[tuple[str, str]]:
    for finding in bundle.get("findings") or []:
        if not isinstance(finding, Mapping):
            continue
        if finding.get("canonical_rule_id") != rule:
            continue
        locations = finding.get("locations") or []
        path = None
        for location in locations:
            if isinstance(location, Mapping) and location.get("normalized_path"):
                path = str(location["normalized_path"])
                break
        if path is None:
            continue
        yield path, str(finding.get("fingerprint", ""))


def _rule_paths(bundle: Mapping[str, Any], rule: str) -> dict[str, int]:
    return dict(Counter(path for path, _ in _rule_findings(bundle, rule)))


def _rule_fingerprints(bundle: Mapping[str, Any], rule: str) -> dict[str, set[str]]:
    prints: dict[str, set[str]] = {}
    for path, fingerprint in _rule_findings(bundle, rule):
        prints.setdefault(path, set()).add(fingerprint)
    return prints


def _providers(bundle: Mapping[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "provider_id": item.get("provider_id"),
            "provider_version": item.get("provider_version"),
        }
        for item in bundle.get("providers") or []
        if isinstance(item, Mapping)
    ]
