from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from itertools import combinations
from statistics import mean, median

from .models import LearningObservation


def percentile_95(values: list[int]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return float(ordered[rank])


# A finding bundle is a census: everything one scan found open at one revision.
CENSUS_CONTRACT = "l9.finding-bundle/v1"

# Where a failure was observed (ADR-INTEL-037). A pre-merge observation is a
# failure caught before the change reached the default branch: one pull request
# pushed five times with the same failing test is five of them. A default-branch
# observation is a failure that was on the default branch when it was seen.
PRE_MERGE_STAGES: frozenset[str] = frozenset({"pull_request", "merge_group"})
DEFAULT_BRANCH_STAGES: frozenset[str] = frozenset({"push", "schedule", "manual"})
#: The breakdown key for an observation whose producer stated no stage.
NOT_STATED = "not_stated"
#: Breakdown order. Fixed, because report bytes are hashed.
STAGE_KEYS: tuple[str, ...] = (
    "pull_request",
    "merge_group",
    "push",
    "schedule",
    "manual",
    NOT_STATED,
)


def is_pre_merge(item: LearningObservation) -> bool:
    return item.observed_stage in PRE_MERGE_STAGES


def default_branch_observations(
    observations: Iterable[LearningObservation],
) -> tuple[LearningObservation, ...]:
    """The observations every pre-existing figure is computed from.

    Everything that is not stated to be pre-merge: `push`, `schedule`, `manual`
    and not stated. Not stated belongs here because every observation made
    before producers could state a stage came from a nightly run or a census of
    the default branch, so for a corpus in which nothing states a stage this is
    every observation and each figure is the one it was.

    `recurrence_rows`, `cooccurrence_rows`, `effort_rows` and
    `effectiveness_rows` apply it themselves, so no caller can hand them
    pre-merge observations and move a figure that candidate scoring reads.
    """
    return tuple(item for item in observations if not is_pre_merge(item))


def occurrence_count(members: Iterable[LearningObservation]) -> int:
    """How often one kind of debt occurred, however often it was scanned.

    An event is one occurrence. A census is not: the next night's scan of the
    same repository, at a new commit, finds most of the same findings still
    open, so adding censuses up counts the scan schedule. Observations carry no
    finding identity, so each repository counts with its largest single census.
    That can miss a finding fixed before another appeared; it never counts one
    twice.
    """
    events = 0
    censuses: dict[str, Counter[str]] = defaultdict(Counter)
    for item in members:
        if item.producer_contract == CENSUS_CONTRACT:
            censuses[item.occurrence_scope][item.record_id] += 1
        else:
            events += 1
    return events + sum(max(found.values()) for found in censuses.values())


def recurrence_rows(
    observations: Iterable[LearningObservation],
) -> list[dict[str, object]]:
    """Recurrence on the default branch.

    Every figure in a row -- `occurrence_count`, the scope and producer counts,
    the first and last scope -- is computed from default-branch observations
    only (`default_branch_observations`). A kind of failure seen only before
    merge has no row here. Pre-merge counts are reported beside these, in
    `stage_recurrence_rows`, and are never added into them.
    """
    groups: dict[
        tuple[str, str],
        list[LearningObservation],
    ] = defaultdict(list)
    for item in default_branch_observations(observations):
        groups[(item.recurrence_fingerprint, item.event_class)].append(item)
    rows: list[dict[str, object]] = []
    for fingerprint, event_class in sorted(groups):
        members = groups[(fingerprint, event_class)]
        scopes = sorted({item.occurrence_scope for item in members})
        producers = {item.producer_id for item in members}
        # Carried so candidate compilation can join this row against
        # `effectiveness_rows`, which groups by `canonical_rule_id`. Without it
        # the only key a candidate could look up was None -- the unattributed
        # bucket -- so a rule's own repair-success and false-positive evidence
        # was unreachable and two of the five score components stayed zero for
        # every rule-attributed candidate, whatever feedback arrived.
        #
        # Only emitted when the group agrees. A fingerprint group is normally
        # one rule (the SDK construction derives the fingerprint from the rule
        # id), but that is a property of one producer's fingerprinting, not a
        # guarantee across producers, and joining a disagreeing group to one
        # rule's effectiveness would attribute another rule's repair history.
        rule_ids = {item.canonical_rule_id for item in members}
        canonical_rule_id = rule_ids.pop() if len(rule_ids) == 1 else None
        rows.append(
            {
                "recurrence_fingerprint": fingerprint,
                "event_class": event_class,
                "canonical_rule_id": canonical_rule_id,
                "occurrence_count": occurrence_count(members),
                "distinct_scope_count": len(scopes),
                "distinct_producer_count": len(producers),
                "first_scope": scopes[0],
                "last_scope": scopes[-1],
            }
        )
    return rows


def stage_recurrence_rows(
    observations: Iterable[LearningObservation],
) -> list[dict[str, object]]:
    """Where each kind of failure was observed, beside the recurrence report.

    One row per recurrence fingerprint and event class over every observation,
    pre-merge included. `default_branch_occurrence_count` is the recurrence
    report's `occurrence_count` for the same key, or 0 where that report has no
    row. `pre_merge_occurrence_count` is never part of it.

    `stage_presence` says only where the failure was observed. `both` is a
    failure seen before merge and on the default branch; it does not say which
    came first, and an observation with no stated stage counts as default-branch,
    so a pre-merge failure reported without a stage reads as `default_branch_only`.
    """
    groups: dict[
        tuple[str, str],
        list[LearningObservation],
    ] = defaultdict(list)
    for item in observations:
        groups[(item.recurrence_fingerprint, item.event_class)].append(item)
    rows: list[dict[str, object]] = []
    for fingerprint, event_class in sorted(groups):
        members = groups[(fingerprint, event_class)]
        by_stage: dict[str, list[LearningObservation]] = defaultdict(list)
        for item in members:
            by_stage[item.observed_stage or NOT_STATED].append(item)
        pre_merge = [item for item in members if is_pre_merge(item)]
        default_branch = default_branch_observations(members)
        if pre_merge and default_branch:
            presence = "both"
        elif pre_merge:
            presence = "pre_merge_only"
        else:
            presence = "default_branch_only"
        rows.append(
            {
                "recurrence_fingerprint": fingerprint,
                "event_class": event_class,
                "default_branch_occurrence_count": occurrence_count(default_branch),
                "pre_merge_occurrence_count": occurrence_count(pre_merge),
                "stage_occurrence_counts": {
                    stage: occurrence_count(by_stage.get(stage, ()))
                    for stage in STAGE_KEYS
                },
                "stage_presence": presence,
            }
        )
    return rows


def cooccurrence_rows(
    observations: Iterable[LearningObservation],
) -> list[dict[str, object]]:
    """Co-occurrence on the default branch (`default_branch_observations`)."""
    scope_fingerprints: dict[str, set[str]] = defaultdict(set)
    for item in default_branch_observations(observations):
        scope_fingerprints[item.occurrence_scope].add(item.recurrence_fingerprint)
    fingerprint_scopes: dict[str, set[str]] = defaultdict(set)
    pair_scopes: dict[tuple[str, str], set[str]] = defaultdict(set)
    for scope, fingerprints in scope_fingerprints.items():
        ordered = sorted(fingerprints)
        for fingerprint in ordered:
            fingerprint_scopes[fingerprint].add(scope)
        for left, right in combinations(ordered, 2):
            pair_scopes[(left, right)].add(scope)
    rows: list[dict[str, object]] = []
    for left, right in sorted(pair_scopes):
        shared = len(pair_scopes[(left, right)])
        left_count = len(fingerprint_scopes[left])
        right_count = len(fingerprint_scopes[right])
        union = left_count + right_count - shared
        rows.append(
            {
                "left_fingerprint": left,
                "right_fingerprint": right,
                "shared_scope_count": shared,
                "left_scope_count": left_count,
                "right_scope_count": right_count,
                "jaccard_ratio": (round(shared / union, 12) if union else 0.0),
            }
        )
    return rows


def effort_rows(
    observations: Iterable[LearningObservation],
) -> list[dict[str, object]]:
    """Effort on the default branch (`default_branch_observations`)."""
    groups: dict[
        tuple[str, str | None],
        list[LearningObservation],
    ] = defaultdict(list)
    for item in default_branch_observations(observations):
        groups[(item.event_class, item.remediation_class)].append(item)
    rows: list[dict[str, object]] = []
    for event_class, remediation_class in sorted(
        groups,
        key=lambda value: (
            value[0],
            value[1] or "",
        ),
    ):
        members = groups[(event_class, remediation_class)]
        known = [
            item.effort_minutes for item in members if item.effort_minutes is not None
        ]
        unknown_count = len(members) - len(known)
        rows.append(
            {
                "event_class": event_class,
                "remediation_class": remediation_class,
                "known_observation_count": len(known),
                "unknown_observation_count": unknown_count,
                "total_minutes": sum(known) if known else None,
                "mean_minutes": (round(mean(known), 12) if known else None),
                "median_minutes": (float(median(known)) if known else None),
                "p95_minutes": percentile_95(known),
            }
        )
    return rows


def effectiveness_rows(
    observations: Iterable[LearningObservation],
) -> list[dict[str, object]]:
    """Rule effectiveness on the default branch (`default_branch_observations`).

    A pre-merge failure is an attempt that failed before merge. Counted here it
    would lower `success_ratio` in the unattributed bucket that candidate
    scoring falls back to, by how often a pull request was pushed.
    """
    groups: dict[
        str | None,
        list[LearningObservation],
    ] = defaultdict(list)
    for item in default_branch_observations(observations):
        groups[item.canonical_rule_id].append(item)
    rows: list[dict[str, object]] = []
    for rule_id in sorted(
        groups,
        key=lambda value: value or "",
    ):
        members = groups[rule_id]
        dispositions = [item.false_positive_disposition for item in members]
        false_positive = dispositions.count("confirmed_false_positive")
        true_positive = dispositions.count("confirmed_true_positive")
        inconclusive = dispositions.count("inconclusive")
        unknown = len(dispositions) - (false_positive + true_positive + inconclusive)
        classified = false_positive + true_positive
        outcomes = [item.validation_outcome for item in members]
        successful = outcomes.count("passed")
        failed = outcomes.count("failed")
        partial = outcomes.count("partial")
        validation_unknown = len(outcomes) - (successful + failed + partial)
        known_attempts = successful + failed + partial
        rows.append(
            {
                "canonical_rule_id": rule_id,
                "confirmed_false_positive_count": false_positive,
                "confirmed_true_positive_count": true_positive,
                "inconclusive_count": inconclusive,
                "unknown_count": unknown,
                "false_positive_ratio": (
                    round(false_positive / classified, 12) if classified else None
                ),
                "attempt_count": len(members),
                "successful_count": successful,
                "failed_count": failed,
                "partial_count": partial,
                "validation_unknown_count": validation_unknown,
                "success_ratio": (
                    round(successful / known_attempts, 12) if known_attempts else None
                ),
            }
        )
    return rows
