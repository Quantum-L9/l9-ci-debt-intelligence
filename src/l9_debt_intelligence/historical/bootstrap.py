from __future__ import annotations

import argparse
import json
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from l9_debt_intelligence.ingestion.historical_resolution import (
    HistoricalResolutionAdapter,
)
from l9_debt_intelligence.ingestion.identity import repository_pseudonym
from l9_debt_intelligence.ingestion.models import IngestionResult
from l9_debt_intelligence.ingestion.service import IngestionService

from .acquisition import CheckpointStore, HistoricalHarvester, HistoricalProvider
from .admission import HistoricalEventProjector
from .bundle_attribution import (
    BundleAttribution,
    BundleAttributionError,
    attribute_bundle_pair,
    head_validation,
)
from .contracts import AcquisitionObservation
from .normalization import normalize_observations
from .projection_context import hydrate_projection_context
from .provider import GitHubHistoricalProvider
from .reconstruction import reconstruct_episodes
from .safety import screen_observations
from .storage import HistoricalDerivedStore


@dataclass(frozen=True)
class BundlePair:
    """SDK finding bundles of a merge commit's first parent and of the merge."""

    base: dict[str, Any]
    head: dict[str, Any]
    canonical_rule_id: str
    merge_parents: tuple[str, ...]


@dataclass(frozen=True)
class BootstrapResult:
    repository: str
    pull_request: int
    source_observations: int
    quarantined_observations: int
    normalized_observations: int
    episodes: int
    native_events: int
    admission_results: tuple[IngestionResult, ...]
    source_set_digest: str
    bundle_attribution: BundleAttribution | None = None
    bundle_attribution_refusal: str | None = None

    def as_dict(self) -> dict[str, Any]:
        document: dict[str, Any] = {
            "schema_version": "l9.historical-bootstrap-result/v1",
            "repository": self.repository,
            "pull_request": self.pull_request,
            "source_observations": self.source_observations,
            "quarantined_observations": self.quarantined_observations,
            "normalized_observations": self.normalized_observations,
            "episodes": self.episodes,
            "native_events": self.native_events,
            "admission_results": [item.as_dict() for item in self.admission_results],
            "source_set_digest": self.source_set_digest,
        }
        if self.bundle_attribution is not None:
            document["bundle_attribution"] = {
                "validation": self.bundle_attribution.validation,
                "canonical_events": len(self.bundle_attribution.events),
                "paths": [item.as_dict() for item in self.bundle_attribution.paths],
            }
        if self.bundle_attribution_refusal is not None:
            # The pull request's own events above were admitted; only the
            # canonical attribution was refused, and the receipt says why.
            document["bundle_attribution"] = {
                "refused": self.bundle_attribution_refusal,
                "canonical_events": 0,
            }
        return document


def run_bootstrap(
    *,
    repository: str,
    pr_number: int,
    provider: HistoricalProvider,
    ingress: IngestionService,
    pseudonym_key: bytes,
    state_root: Path,
    include_logs: bool = True,
    closed_loop_lineage: dict[str, Any] | None = None,
    bundle_pair: BundlePair | None = None,
) -> BootstrapResult:
    _assert_state_root(state_root)
    harvest = HistoricalHarvester(
        provider=provider,
        checkpoint_store=CheckpointStore(state_root / "checkpoints"),
    ).harvest(
        repository=repository,
        pr_number=pr_number,
        include_logs=include_logs,
    )
    safety = screen_observations(harvest.observations)
    store = HistoricalDerivedStore(state_root / "derived")
    for quarantined_item in safety.quarantined:
        store.write_quarantine(quarantined_item)
    normalized = normalize_observations(safety.safe)
    episodes = reconstruct_episodes(
        normalized,
        closed_loop_lineage=closed_loop_lineage,
    )
    for normalized_item in normalized:
        store.write_normalized(normalized_item)
    for episode_item in episodes:
        store.write_episode(episode_item)

    root = repository_root()
    native_projector = HistoricalEventProjector(pseudonym_key=pseudonym_key)
    ingress_adapter = HistoricalResolutionAdapter(
        consumer_schema=(
            root
            / "schemas/intelligence/consumers/historical-resolution-event.schema.json"
        )
    )
    hydrated_episodes = tuple(
        hydrate_projection_context(episode, normalized) for episode in episodes
    )
    native_events = tuple(
        event
        for episode in hydrated_episodes
        for event in native_projector.project(episode)
    )
    results = tuple(
        ingress.ingest_or_correct(ingress_adapter.project(event.as_dict()))
        for event in native_events
    )
    attribution = None
    refusal = None
    if bundle_pair is not None:
        try:
            attribution = _attribute(
                bundle_pair,
                harvest.observations,
                repository=repository,
                pr_number=pr_number,
                pseudonym_key=pseudonym_key,
            )
        except (BundleAttributionError, ValueError) as exc:
            refusal = str(exc)
    if attribution is not None:
        results += tuple(
            ingress.ingest_or_correct(ingress_adapter.project(event))
            for event in attribution.events
        )
    return BootstrapResult(
        repository=repository,
        pull_request=pr_number,
        source_observations=len(harvest.observations),
        quarantined_observations=len(safety.quarantined),
        normalized_observations=len(normalized),
        episodes=len(episodes),
        native_events=len(native_events),
        admission_results=results,
        source_set_digest=harvest.source_set_digest,
        bundle_attribution=attribution,
        bundle_attribution_refusal=refusal,
    )


def _attribute(
    pair: BundlePair,
    observations: tuple[AcquisitionObservation, ...],
    *,
    repository: str,
    pr_number: int,
    pseudonym_key: bytes,
) -> BundleAttribution:
    """Canonical events from the bundle pair, validated by the PR's own head CI.

    Every fact comes from this pull request's harvest: the merge commit and
    merge time from the pull request object, the head CI from its check runs,
    and deleted paths from its commits.
    """
    pulls = [
        item.payload for item in observations if item.object_kind == "pull_request"
    ]
    if len(pulls) != 1 or not isinstance(pulls[0], dict):
        raise ValueError("harvest holds no single pull request object")
    pull = pulls[0]
    merge_revision = pull.get("merge_commit_sha")
    merged_at = pull.get("merged_at")
    head = pull.get("head")
    head_sha = head.get("sha") if isinstance(head, dict) else None
    if not (
        isinstance(merge_revision, str)
        and isinstance(merged_at, str)
        and isinstance(head_sha, str)
    ):
        raise ValueError("pull request is not merged; there is no change to attribute")
    check_runs = [
        item.payload
        for item in observations
        if item.object_kind == "check_run" and isinstance(item.payload, dict)
    ]
    removed = {
        str(entry["filename"])
        for item in observations
        if item.object_kind == "commit" and isinstance(item.payload, dict)
        for entry in item.payload.get("files") or []
        if isinstance(entry, dict)
        and entry.get("status") == "removed"
        and isinstance(entry.get("filename"), str)
    }
    return attribute_bundle_pair(
        base_bundle=pair.base,
        head_bundle=pair.head,
        canonical_rule_id=pair.canonical_rule_id,
        merge_revision=merge_revision,
        merge_parents=pair.merge_parents,
        validation=head_validation(check_runs, head_sha=head_sha),
        removed_paths=removed,
        repository_identity=repository_pseudonym(
            repository=repository, pseudonym_key=pseudonym_key
        ),
        occurred_at=merged_at,
        pull_request=pr_number,
    )


def repository_root() -> Path:
    return Path(__file__).resolve().parents[3]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m l9_debt_intelligence.historical")
    parser.add_argument("repository")
    parser.add_argument("pr_number", type=int)
    parser.add_argument("--storage-root", type=Path, required=True)
    parser.add_argument("--state-root", type=Path, required=True)
    parser.add_argument("--max-pages", type=int, default=10)
    parser.add_argument("--without-logs", action="store_true")
    parser.add_argument(
        "--base-bundle",
        type=Path,
        help="SDK finding bundle of the merge commit's first parent",
    )
    parser.add_argument(
        "--head-bundle",
        type=Path,
        help="SDK finding bundle of the pull request's merge commit",
    )
    parser.add_argument(
        "--canonical-rule-id",
        help="Canonical rule the bundle pair is attributed to",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise ValueError("GITHUB_TOKEN or GH_TOKEN must be set")
    key = os.environ.get("L9_INTELLIGENCE_PSEUDONYM_KEY", "").encode()
    if len(key) < 32:
        raise ValueError("L9_INTELLIGENCE_PSEUDONYM_KEY must be at least 32 bytes")
    state = args.state_root.resolve()
    corpus = args.storage_root.resolve()
    if _is_relative_to(state, corpus) or _is_relative_to(corpus, state):
        raise ValueError(
            "historical state and canonical corpus storage must be separate"
        )
    _assert_state_root(corpus)
    root = repository_root()
    ingress = IngestionService(
        event_schema=root / "schemas/intelligence/corpus-event.schema.json",
        compatibility_registry=root / ".l9/producer-compatibility.json",
        storage_root=corpus,
    )
    lineage_raw = os.environ.get("L9_HISTORICAL_LINEAGE_JSON")
    lineage = json.loads(lineage_raw) if lineage_raw else None
    if lineage is not None and not isinstance(lineage, dict):
        raise ValueError("L9_HISTORICAL_LINEAGE_JSON must contain a JSON object")
    provider = GitHubHistoricalProvider(token=token, max_pages=args.max_pages)
    pair = _bundle_pair(args, provider)
    result = run_bootstrap(
        repository=args.repository,
        pr_number=args.pr_number,
        provider=provider,
        ingress=ingress,
        pseudonym_key=key,
        state_root=state,
        include_logs=not args.without_logs,
        closed_loop_lineage=lineage,
        bundle_pair=pair,
    )
    print(json.dumps(result.as_dict(), sort_keys=True, indent=2))
    statuses = {item.status for item in result.admission_results}
    allowed_statuses = {"accepted", "duplicate"}
    produced = result.native_events or (
        result.bundle_attribution is not None and result.bundle_attribution.events
    )
    refused = result.bundle_attribution_refusal is not None
    if refused or not produced or not statuses.issubset(allowed_statuses):
        return 3
    return 0


def _bundle_pair(
    args: argparse.Namespace, provider: GitHubHistoricalProvider
) -> BundlePair | None:
    given = (args.base_bundle, args.head_bundle, args.canonical_rule_id)
    if not any(given):
        return None
    if not all(given):
        raise ValueError(
            "--base-bundle, --head-bundle and --canonical-rule-id go together"
        )
    base = json.loads(args.base_bundle.read_text(encoding="utf-8"))
    head = json.loads(args.head_bundle.read_text(encoding="utf-8"))
    if not isinstance(base, dict) or not isinstance(head, dict):
        raise ValueError("finding bundles must be JSON objects")
    snapshot = head.get("snapshot")
    revision = snapshot.get("revision") if isinstance(snapshot, dict) else None
    if not isinstance(revision, str) or not revision:
        raise ValueError("head bundle names no scanned revision")
    return BundlePair(
        base=base,
        head=head,
        canonical_rule_id=str(args.canonical_rule_id),
        merge_parents=provider.commit_parents(
            repository=args.repository, revision=revision
        ),
    )


def _assert_state_root(path: Path) -> None:
    if _is_relative_to(path.resolve(), repository_root().resolve()):
        raise ValueError(
            "historical runtime state must be outside the source repository"
        )


def _is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


if __name__ == "__main__":
    raise SystemExit(main())
