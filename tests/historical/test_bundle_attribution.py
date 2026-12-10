"""Canonical attribution only from an SDK finding-bundle pair.

Every predicate in `historical/bundle_attribution.py` has a case here, and so
does every way it must refuse: a green CI run with no bundle evidence,
fingerprint churn, a deleted path, the wrong revisions, and a failed producer.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from l9_debt_intelligence.historical.bundle_attribution import (
    BundleAttributionError,
    attribute_bundle_pair,
    head_validation,
)
from l9_debt_intelligence.ingestion.historical_resolution import (
    HistoricalResolutionAdapter,
)
from l9_debt_intelligence.ingestion.learning import (
    _historical_resolution_observations,
)

ROOT = Path(__file__).resolve().parents[2]
RULE = "L9-PYTHON-BROAD-EXCEPT"
PARENT = "a" * 40
MERGE = "b" * 40
PSEUDONYM = "repository_" + "c" * 64


def _finding(path: str, line: int, rule: str = RULE) -> dict[str, Any]:
    return {
        "canonical_rule_id": rule,
        "fingerprint": f"{path}:{line}:{rule}",
        "locations": [{"normalized_path": path, "start_line": line}],
    }


def _bundle(revision: str, findings: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "schema": "l9.finding-bundle/v1",
        "schema_version": "1.2.0",
        "SDK_version": "2.0.0",
        "snapshot": {"revision": revision, "snapshot_id": revision},
        "providers": [{"provider_id": "semgrep", "provider_version": "1.188.0"}],
        "provider_failures": [],
        "coverage": [{"provider_id": "semgrep", "status": "complete"}],
        "findings": findings,
    }


def _attribute(
    base: list[dict[str, Any]],
    head: list[dict[str, Any]],
    *,
    validation: Any = "success",
    removed: tuple[str, ...] = (),
    base_revision: str = PARENT,
    head_revision: str = MERGE,
) -> Any:
    return attribute_bundle_pair(
        base_bundle=_bundle(base_revision, base),
        head_bundle=_bundle(head_revision, head),
        canonical_rule_id=RULE,
        merge_revision=MERGE,
        merge_parents=(PARENT, "d" * 40),
        validation=validation,
        removed_paths=removed,
        repository_identity=PSEUDONYM,
        occurred_at="2026-12-08T21:41:38Z",
        pull_request=1654,
    )


def _learning(event: dict[str, Any]) -> dict[str, Any]:
    adapter = HistoricalResolutionAdapter(
        consumer_schema=ROOT
        / "schemas/intelligence/consumers/historical-resolution-event.schema.json"
    )
    observations, _ = _historical_resolution_observations(
        adapter.project(event), record_id="r1"
    )
    assert len(observations) == 1
    return observations[0]


def test_net_removal_with_green_head_ci_is_a_verified_canonical_repair() -> None:
    result = _attribute(
        [_finding("a.py", 10), _finding("a.py", 20)], [_finding("a.py", 10)]
    )
    assert [path.classification for path in result.paths] == ["repaired"]
    assert len(result.events) == 1
    event = result.events[0]
    assert event["failure"] == {
        "semantic_failure_identity": RULE,
        "identity_authority": "canonical",
    }
    assert event["validation"] == {
        "outcome": "clean_verified",
        "equivalent_validation": True,
    }
    observation = _learning(event)
    assert observation["canonical_rule_id"] == RULE
    assert observation["validation_outcome"] == "passed"
    assert observation["false_positive_disposition"] == "confirmed_true_positive"


def test_net_removal_with_red_head_ci_is_kept_as_a_failed_repair() -> None:
    result = _attribute([_finding("a.py", 10)], [], validation="failure")
    assert [event["validation"]["outcome"] for event in result.events] == [
        "new_failure"
    ]
    observation = _learning(result.events[0])
    assert observation["canonical_rule_id"] == RULE
    assert observation["validation_outcome"] == "failed"
    assert observation["false_positive_disposition"] is None


def test_unknown_head_ci_leaves_the_outcome_unknown() -> None:
    result = _attribute([_finding("a.py", 10)], [], validation="unknown")
    event = result.events[0]
    assert event["validation"] == {
        "outcome": "outcome_unknown",
        "equivalent_validation": False,
    }
    assert {"field": "historical_outcome", "reason": "unavailable"} in event["unknowns"]
    assert _learning(event)["validation_outcome"] == "unknown"


def test_green_ci_without_a_reduction_attributes_nothing() -> None:
    result = _attribute([_finding("a.py", 10)], [_finding("a.py", 10)])
    assert result.events == ()
    assert [path.classification for path in result.paths] == ["unchanged"]


def test_fingerprint_churn_is_not_a_repair() -> None:
    # The finding moved (an edit above it) and an equivalent one appeared.
    result = _attribute(
        [_finding("a.py", 10), _finding("a.py", 20)],
        [_finding("a.py", 12), _finding("a.py", 22), _finding("a.py", 40)],
    )
    assert result.events == ()
    assert [path.classification for path in result.paths] == ["churn"]


def test_a_deleted_path_is_kept_but_not_counted_as_a_repair() -> None:
    result = _attribute([_finding("old.py", 3)], [], removed=("old.py",))
    assert [path.classification for path in result.paths] == ["path_removed"]
    event = result.events[0]
    assert event["validation"]["outcome"] == "outcome_unknown"
    assert event["limitations"]
    assert _learning(event)["validation_outcome"] == "unknown"


def test_other_rules_never_count_toward_the_attributed_rule() -> None:
    result = _attribute(
        [_finding("a.py", 10), _finding("a.py", 11, rule="OTHER")],
        [_finding("a.py", 10)],
    )
    assert result.events == ()


def test_a_rule_the_sdk_did_not_name_is_refused() -> None:
    with pytest.raises(BundleAttributionError, match="did not name"):
        _attribute([_finding("a.py", 10, rule="OTHER")], [])


def test_head_bundle_must_scan_the_merge_commit() -> None:
    with pytest.raises(BundleAttributionError, match="merge commit"):
        _attribute([_finding("a.py", 10)], [], head_revision="e" * 40)


def test_base_bundle_must_scan_the_first_parent() -> None:
    with pytest.raises(BundleAttributionError, match="first parent"):
        _attribute([_finding("a.py", 10)], [], base_revision="d" * 40)


def test_a_failed_producer_run_is_refused() -> None:
    base = _bundle(PARENT, [_finding("a.py", 10)])
    base["provider_failures"] = [{"failure_type": "report_missing"}]
    with pytest.raises(BundleAttributionError, match="provider failures"):
        attribute_bundle_pair(
            base_bundle=base,
            head_bundle=_bundle(MERGE, []),
            canonical_rule_id=RULE,
            merge_revision=MERGE,
            merge_parents=(PARENT,),
            validation="success",
            removed_paths=(),
            repository_identity=PSEUDONYM,
            occurred_at="2026-12-08T21:41:38Z",
            pull_request=1,
        )


def test_events_carry_no_path_and_no_raw_revision() -> None:
    result = _attribute([_finding("secret/dir/a.py", 10)], [])
    text = repr(result.events)
    assert "secret/dir" not in text
    assert MERGE not in text and PARENT not in text


@pytest.mark.parametrize(
    ("conclusions", "expected"),
    [
        (["success", "skipped", "neutral"], "success"),
        (["success", "failure"], "failure"),
        (["success", "timed_out"], "failure"),
        (["success", None], "unknown"),
        (["cancelled"], "unknown"),
        ([], "unknown"),
    ],
)
def test_head_validation_reads_only_the_head_check_runs(
    conclusions: list[Any], expected: str
) -> None:
    runs = [{"head_sha": MERGE, "conclusion": value} for value in conclusions]
    runs.append({"head_sha": PARENT, "conclusion": "failure"})
    assert head_validation(runs, head_sha=MERGE) == expected


def _obs(kind: str, object_id: str, payload: dict[str, Any]) -> Any:
    from l9_debt_intelligence.historical.contracts import AcquisitionObservation

    return AcquisitionObservation.build(
        provider="github",
        repository_ref="acme/widget",
        object_kind=kind,
        provider_object_id=object_id,
        payload=payload,
        provenance={},
    )


def test_bootstrap_takes_every_pr_fact_from_its_own_harvest() -> None:
    from l9_debt_intelligence.historical.bootstrap import BundlePair, _attribute

    head_sha = "f" * 40
    observations = (
        _obs(
            "pull_request",
            "1",
            {
                "merge_commit_sha": MERGE,
                "merged_at": "2026-12-08T21:41:38Z",
                "head": {"sha": head_sha},
            },
        ),
        _obs("check_run", "2", {"head_sha": head_sha, "conclusion": "failure"}),
        _obs(
            "commit",
            head_sha,
            {"files": [{"filename": "gone.py", "status": "removed"}]},
        ),
    )
    pair = BundlePair(
        base=_bundle(PARENT, [_finding("a.py", 1), _finding("gone.py", 2)]),
        head=_bundle(MERGE, []),
        canonical_rule_id=RULE,
        merge_parents=(PARENT,),
    )
    result = _attribute(
        pair,
        observations,
        repository="acme/widget",
        pr_number=7,
        pseudonym_key=b"x" * 32,
    )
    assert result.validation == "failure"
    assert {path.path: path.classification for path in result.paths} == {
        "a.py": "repaired",
        "gone.py": "path_removed",
    }
    assert sorted(event["validation"]["outcome"] for event in result.events) == [
        "new_failure",
        "outcome_unknown",
    ]


def test_an_unmerged_pull_request_attributes_nothing() -> None:
    from l9_debt_intelligence.historical.bootstrap import BundlePair, _attribute

    observations = (_obs("pull_request", "1", {"merge_commit_sha": None}),)
    pair = BundlePair(
        base=_bundle(PARENT, [_finding("a.py", 1)]),
        head=_bundle(MERGE, []),
        canonical_rule_id=RULE,
        merge_parents=(PARENT,),
    )
    with pytest.raises(ValueError, match="not merged"):
        _attribute(
            pair,
            observations,
            repository="acme/widget",
            pr_number=7,
            pseudonym_key=b"x" * 32,
        )


def test_a_refused_pair_is_reported_in_the_receipt_not_raised(
    tmp_path: Path,
) -> None:
    """A refused pair must not abort after the PR's own events were admitted."""
    from l9_debt_intelligence.historical.bootstrap import BundlePair, run_bootstrap
    from l9_debt_intelligence.ingestion.service import IngestionService

    class OnePullProvider:
        def harvest_pull_request(self, **_: Any) -> tuple[Any, ...]:
            return (
                _obs(
                    "pull_request",
                    "1",
                    {
                        "number": 7,
                        "merge_commit_sha": MERGE,
                        "merged_at": "2026-12-08T21:41:38Z",
                        "head": {"sha": "f" * 40},
                    },
                ),
            )

    ingress = IngestionService(
        event_schema=ROOT / "schemas/intelligence/corpus-event.schema.json",
        compatibility_registry=ROOT / ".l9/producer-compatibility.json",
        storage_root=tmp_path / "corpus",
    )
    pair = BundlePair(
        base=_bundle(PARENT, [_finding("a.py", 1, rule="OTHER")]),
        head=_bundle(MERGE, []),
        canonical_rule_id=RULE,
        merge_parents=(PARENT,),
    )
    result = run_bootstrap(
        repository="acme/widget",
        pr_number=7,
        provider=OnePullProvider(),
        ingress=ingress,
        pseudonym_key=b"x" * 32,
        state_root=tmp_path / "state",
        bundle_pair=pair,
    )
    document = result.as_dict()
    assert document["bundle_attribution"] == {
        "refused": "the SDK did not name the canonical rule in the base bundle",
        "canonical_events": 0,
    }


@pytest.mark.parametrize("status", ["partial", "failed", None])
def test_incomplete_coverage_on_either_side_is_refused(status: Any) -> None:
    """A scan that did not finish cannot show that a finding is gone."""
    for side in ("base", "head"):
        base = _bundle(PARENT, [_finding("a.py", 10), _finding("a.py", 20)])
        head = _bundle(MERGE, [_finding("a.py", 10)])
        target = base if side == "base" else head
        target["coverage"] = [
            {"provider_id": "semgrep", "status": status, "files_analyzed": 954}
        ]
        with pytest.raises(BundleAttributionError, match="not complete"):
            attribute_bundle_pair(
                base_bundle=base,
                head_bundle=head,
                canonical_rule_id=RULE,
                merge_revision=MERGE,
                merge_parents=(PARENT,),
                validation="success",
                removed_paths=(),
                repository_identity=PSEUDONYM,
                occurred_at="2026-12-08T21:41:38Z",
                pull_request=1654,
            )


def test_a_bundle_without_coverage_is_refused() -> None:
    base = _bundle(PARENT, [_finding("a.py", 10)])
    base["coverage"] = []
    with pytest.raises(BundleAttributionError, match="not complete"):
        attribute_bundle_pair(
            base_bundle=base,
            head_bundle=_bundle(MERGE, []),
            canonical_rule_id=RULE,
            merge_revision=MERGE,
            merge_parents=(PARENT,),
            validation="success",
            removed_paths=(),
            repository_identity=PSEUDONYM,
            occurred_at="2026-12-08T21:41:38Z",
            pull_request=1,
        )
