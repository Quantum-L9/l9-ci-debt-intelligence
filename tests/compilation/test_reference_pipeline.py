"""Known-good: an evidence-selected reference candidate, end to end (Path A).

The candidate class is ``L9-PYTHON-BROAD-EXCEPT`` (operator decision D11). Its
evidence is real: the SDK finding bundle in
``tests/fixtures/producers/native-sdk-finding-bundle.json`` carries a real
``l9.baseline.python.broad-except`` finding, and the repair history below
names the same canonical rule. The compiler references the packaged SDK rule
and executes it through the public ``l9_ci.evaluation.evaluate_source`` on
reviewed held-out sources; only an executed reference is ever packed.

``RealEvaluatorTests`` run the real SDK (the ``uv.lock`` pin) and Semgrep
1.186.0 with no mock of the result. ``FailClosedTests`` drive the same
compiler with a stub evaluator to reach the paths a real Semgrep cannot be
made to take on demand.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from l9_debt_intelligence.analytics.builder import build_analytics
from l9_debt_intelligence.compilation.builder import build_compilation
from l9_debt_intelligence.compilation.regression import Evaluator, locked_sdk_pin
from l9_debt_intelligence.compilation.verify import verify_compilation
from l9_debt_intelligence.historical.bootstrap import repository_root
from l9_debt_intelligence.ingestion.historical_resolution import (
    HistoricalResolutionAdapter,
)
from l9_debt_intelligence.ingestion.learning import HISTORICAL_CONTRACT
from l9_debt_intelligence.ingestion.sdk_finding_bundle import SdkFindingBundleAdapter
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.publication.assembler import assemble_pack
from l9_debt_intelligence.publication.errors import PublicationGateError
from l9_debt_intelligence.snapshots.builder import build_snapshot

ROOT = repository_root()
CLASS = "L9-PYTHON-BROAD-EXCEPT"


def _service(workspace: Path) -> IngestionService:
    return IngestionService(
        event_schema=ROOT / "schemas/intelligence/corpus-event.schema.json",
        compatibility_registry=ROOT / ".l9/producer-compatibility.json",
        storage_root=workspace / "store",
    )


def _ingest_real_sdk_finding(service: IngestionService) -> None:
    bundle = json.loads(
        (ROOT / "tests/fixtures/producers/native-sdk-finding-bundle.json").read_text(
            encoding="utf-8"
        )
    )
    envelope = SdkFindingBundleAdapter().project(
        bundle,
        repository="Quantum-L9/l9-ci-sdk",
        pseudonym_key=b"k" * 32,
        path_key=b"p" * 32,
    )
    assert service.ingest(envelope).status == "accepted"


def _repair(index: int) -> dict[str, Any]:
    """A verified repair of the class, as the historical miner records it."""
    return {
        "schema_version": HISTORICAL_CONTRACT,
        "event_id": f"historical.broad-except.ep{index}.verification",
        "episode_id": f"broad-except-ep{index}",
        "observation_kind": "verification_outcome",
        "occurred_at": "2026-11-24T00:00:00Z",
        "repository_identity": "repository_" + f"{index % 5:064x}",
        "snapshot_or_run_id": f"github-run:{2000 + index}",
        "parent_event_ids": [],
        "failure": {
            "semantic_failure_identity": CLASS,
            "identity_authority": "canonical",
        },
        "intervention": None,
        "validation": {"outcome": "clean_verified", "equivalent_validation": True},
        "historical_evidence": {"grade": "B", "suspected_flake": False},
        "source": {"provider": "github", "workflow_run_ref": str(2000 + index)},
        "limitations": [],
        "unknowns": [],
        "provenance": {"reconstruction_algorithm": "v1"},
    }


def _ingest_repairs(service: IngestionService) -> None:
    adapter = HistoricalResolutionAdapter(
        consumer_schema=ROOT
        / "schemas/intelligence/consumers/historical-resolution-event.schema.json"
    )
    for index in range(10):
        service.ingest(adapter.project(_repair(index)))


def _analysis(workspace: Path, *, repairs: bool) -> Path:
    service = _service(workspace)
    _ingest_real_sdk_finding(service)
    if repairs:
        _ingest_repairs(service)
    snapshot = build_snapshot(
        storage_root=workspace / "store", snapshots_root=workspace / "snapshots"
    )
    analysis = build_analytics(
        snapshot_path=Path(snapshot.snapshot_path),
        analytics_root=workspace / "analysis",
    )
    return Path(analysis["analysis_path"])


def _compile(
    workspace: Path,
    *,
    repairs: bool,
    evaluator: Evaluator | None = None,
    analysis: Path | None = None,
) -> Path:
    compilation = build_compilation(
        analysis_path=analysis or _analysis(workspace, repairs=repairs),
        compilation_root=workspace / "compilation",
        evaluator=evaluator,
    )
    return Path(compilation["compilation_path"])


def _json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


def _references(compilation: Path) -> list[dict[str, Any]]:
    return [
        candidate
        for candidate in _json(compilation / "candidates.json")["candidates"]
        if candidate["candidate_kind"] == "semgrep_reference"
    ]


def _executability(compilation: Path) -> dict[str, dict[str, Any]]:
    rows = _json(compilation / "executability.json")["candidates"]
    return {row["candidate_id"]: row for row in rows}


def _assemble(compilation: Path, output: Path) -> dict[str, Any]:
    return assemble_pack(
        compilation_path=compilation,
        output_root=output,
        version="0.1.0",
        taxonomy_version="1.0.0",
        sdk_contract_version="l9.integration-contract/v1",
        compatibility_path=ROOT / ".l9/default-compatibility.json",
    )


class RealEvaluatorTests(unittest.TestCase):
    def test_a_real_sdk_finding_yields_an_executed_reference_candidate(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            compilation = _compile(Path(directory), repairs=False)
            [candidate] = _references(compilation)
            self.assertEqual(CLASS, candidate["match_contract"]["canonical_rule_id"])
            row = _executability(compilation)[candidate["candidate_id"]]
            self.assertEqual("executable", row["status"], row)
            reference = _json(
                compilation / "semgrep-references" / f"{candidate['candidate_id']}.json"
            )
            self.assertEqual(
                "l9.baseline.python.broad-except", reference["provider_rule_id"]
            )
            self.assertEqual("l9-baseline", reference["ruleset"])
            self.assertIsNone(reference["pack"])
            # Review finding: the reference names the SDK that actually ran,
            # read from its install record, not the pin it was built against.
            # The pin it records is the commit uv.lock locks l9-ci to
            # (tests/compilation/test_sdk_pin.py binds that to pyproject).
            self.assertEqual(
                locked_sdk_pin(repository_root())["revision"],
                reference["sdk"]["pinned"]["revision"],
            )
            self.assertIsNotNone(reference["sdk"]["executed"]["revision"])
            self.assertEqual(
                reference["sdk"]["pinned"]["revision"],
                reference["sdk"]["executed"]["revision"],
            )
            self.assertFalse(
                any("sdk provenance" in item for item in reference["limitations"])
            )
            # NF24's bound form is a held-out positive, detected by the pinned
            # SDK (l9-ci-sdk#178), so it is no longer a recorded limitation.
            self.assertEqual(
                ["passed", "passed", "passed", "passed"],
                [item["status"] for item in reference["held_out_results"]],
            )
            self.assertTrue(
                any(
                    item["fixture_id"].startswith("held_out_bound_positive_")
                    for item in reference["held_out_results"]
                )
            )
            self.assertFalse(any("NF24" in item for item in reference["limitations"]))
            self.assertEqual("valid", verify_compilation(compilation)["status"])
            # One static finding is evidence of a class, not of prevention
            # value: with no repair or effectiveness evidence its score stays
            # below the compile threshold, so it is never packed.
            self.assertEqual("deferred", candidate["state"])
            with self.assertRaises(PublicationGateError):
                _assemble(compilation, Path(directory) / "packs")

    def test_with_repair_evidence_the_reference_is_the_only_packed_rule(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            compilation = _compile(Path(directory), repairs=True)
            eligible = [
                candidate
                for candidate in _references(compilation)
                if candidate["state"] == "promotion_eligible"
            ]
            self.assertEqual(1, len(eligible))
            build = _assemble(compilation, Path(directory) / "packs")
            pack = _json(Path(build["pack_path"]) / "defense-pack.json")
            self.assertEqual(
                [("semgrep_reference", CLASS)],
                [(rule["kind"], rule["canonical_rule_id"]) for rule in pack["rules"]],
            )
            self.assertTrue(
                pack["rules"][0]["source_path"].startswith("rules/candidate_")
            )


@dataclass
class _Finding:
    canonical_rule_id: str


@dataclass
class _Evaluation:
    complete: bool
    findings: tuple[_Finding, ...] = ()
    limitations: tuple[str, ...] = ()
    provider_version: str | None = None


class FailClosedTests(unittest.TestCase):
    def test_unavailable_evaluator_leaves_the_reference_not_executable(
        self,
    ) -> None:
        def unavailable(path: str, content: str, ruleset: str) -> _Evaluation:
            return _Evaluation(
                complete=False, limitations=("Semgrep is not installed",)
            )

        with tempfile.TemporaryDirectory() as directory:
            compilation = _compile(Path(directory), repairs=True, evaluator=unavailable)
            [candidate] = [
                item
                for item in _references(compilation)
                if item["state"] == "promotion_eligible"
            ]
            row = _executability(compilation)[candidate["candidate_id"]]
            self.assertEqual("not_executable", row["status"])
            self.assertIn("regression_not_run", str(row["reason"]))
            self.assertFalse((compilation / "semgrep-references").exists())
            self.assertEqual("valid", verify_compilation(compilation)["status"])
            with self.assertRaises(PublicationGateError):
                _assemble(compilation, Path(directory) / "packs")

    def test_an_injected_evaluator_never_inherits_the_pinned_provenance(
        self,
    ) -> None:
        def detects(path: str, content: str, ruleset: str) -> _Evaluation:
            hit = "except Exception" in content
            return _Evaluation(
                complete=True,
                findings=(_Finding(CLASS),) if hit else (),
                provider_version="stub",
            )

        with tempfile.TemporaryDirectory() as directory:
            compilation = _compile(Path(directory), repairs=True, evaluator=detects)
            [candidate] = [
                item
                for item in _references(compilation)
                if item["state"] == "promotion_eligible"
            ]
            reference = _json(
                compilation / "semgrep-references" / f"{candidate['candidate_id']}.json"
            )
            self.assertIsNone(reference["sdk"]["executed"]["revision"])
            self.assertIn(
                "sdk provenance unknown",
                " ".join(reference["limitations"]),
            )

    def test_recompiling_after_the_evaluator_recovers_is_not_a_collision(
        self,
    ) -> None:
        # Review finding: the evaluation outcome is part of the compilation
        # identity, so a retry after recovery is a new compilation.
        def unavailable(path: str, content: str, ruleset: str) -> _Evaluation:
            return _Evaluation(
                complete=False, limitations=("Semgrep is not installed",)
            )

        def detects(path: str, content: str, ruleset: str) -> _Evaluation:
            hit = "except Exception" in content
            return _Evaluation(
                complete=True,
                findings=(_Finding(CLASS),) if hit else (),
                provider_version="stub",
            )

        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory)
            analysis = _analysis(workspace, repairs=True)
            first = _compile(
                workspace, repairs=True, evaluator=unavailable, analysis=analysis
            )
            second = _compile(
                workspace, repairs=True, evaluator=detects, analysis=analysis
            )
            self.assertNotEqual(first.name, second.name)
            statuses = {row["status"] for row in _executability(second).values()}
            self.assertIn("executable", statuses)
            self.assertEqual("valid", verify_compilation(first)["status"])
            self.assertEqual("valid", verify_compilation(second)["status"])
            again = _compile(
                workspace, repairs=True, evaluator=detects, analysis=analysis
            )
            self.assertEqual(second, again)

    def test_a_rule_that_misses_its_positive_fails_the_compilation(self) -> None:
        def silent(path: str, content: str, ruleset: str) -> _Evaluation:
            return _Evaluation(complete=True, provider_version="stub")

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(RuntimeError) as raised:
                _compile(Path(directory), repairs=True, evaluator=silent)
            self.assertIn("regression", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
