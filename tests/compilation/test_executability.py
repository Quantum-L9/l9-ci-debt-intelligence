"""K08 / D22: fingerprint-only candidates are not rules.

Until now every compiled candidate was a fingerprint: `ast_grep_rule` emitted
a `candidate_placeholder` whose regex was `L9_CANDIDATE_<fingerprint>`, and
`evaluate_fixture` compared a candidate's fingerprint with itself, so every
candidate "passed" its own regression and could be packed as prevention.

A candidate is executable only when it names a Semgrep rule that runs through
the SDK's public `evaluate_source` (ADR 0026 decision 2a). Everything else is
emitted `not_executable`, never self-confirmed, refused by verification if a
placeholder appears, and never packed.

The corpus is built through the real pipeline, so the candidate under test is
one the extractor actually produces from evidence.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

from l9_debt_intelligence.analytics.builder import build_analytics
from l9_debt_intelligence.compilation.builder import build_compilation
from l9_debt_intelligence.compilation.errors import CompilationVerificationError
from l9_debt_intelligence.compilation.verify import verify_compilation
from l9_debt_intelligence.contracts.canonical import canonical_json
from l9_debt_intelligence.historical.bootstrap import repository_root
from l9_debt_intelligence.ingestion.historical_resolution import (
    HistoricalResolutionAdapter,
)
from l9_debt_intelligence.ingestion.learning import HISTORICAL_CONTRACT
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.publication.assembler import assemble_pack
from l9_debt_intelligence.publication.errors import PublicationGateError
from l9_debt_intelligence.snapshots.builder import build_snapshot
from l9_debt_intelligence.snapshots.hashing import sha256_bytes, sha256_file

ROOT = repository_root()
PLACEHOLDER = "L9_CANDIDATE_"


def _historical_event(index: int) -> dict[str, Any]:
    return {
        "schema_version": HISTORICAL_CONTRACT,
        "event_id": f"historical.ep{index}.verification",
        "episode_id": f"ep{index}",
        "observation_kind": "verification_outcome",
        "occurred_at": "2026-09-05T00:00:00Z",
        "repository_identity": "repository_" + f"{index % 5:064x}",
        "snapshot_or_run_id": f"github-run:{1000 + index}",
        "parent_event_ids": [],
        "failure": {
            "semantic_failure_identity": "ruff::E501",
            "identity_authority": "canonical",
        },
        "intervention": None,
        "validation": {"outcome": "clean_verified", "equivalent_validation": True},
        "historical_evidence": {"grade": "B", "suspected_flake": False},
        "source": {"provider": "github", "workflow_run_ref": str(1000 + index)},
        "limitations": [],
        "unknowns": [],
        "provenance": {"reconstruction_algorithm": "v1"},
    }


def _compile(workspace: Path) -> Path:
    """Compile a corpus whose only recurring pattern is a fingerprint."""
    service = IngestionService(
        event_schema=ROOT / "schemas/intelligence/corpus-event.schema.json",
        compatibility_registry=ROOT / ".l9/producer-compatibility.json",
        storage_root=workspace / "store",
    )
    adapter = HistoricalResolutionAdapter(
        consumer_schema=ROOT
        / "schemas/intelligence/consumers/historical-resolution-event.schema.json"
    )
    # Ten repairs across five scopes carry the pattern past the promotion
    # threshold, so the candidate is one the old path would have packed.
    for index in range(10):
        service.ingest(adapter.project(_historical_event(index)))
    snapshot = build_snapshot(
        storage_root=workspace / "store", snapshots_root=workspace / "snapshots"
    )
    analysis = build_analytics(
        snapshot_path=Path(snapshot.snapshot_path),
        analytics_root=workspace / "analysis",
    )
    compilation = build_compilation(
        analysis_path=Path(analysis["analysis_path"]),
        compilation_root=workspace / "compilation",
    )
    return Path(compilation["compilation_path"])


def _json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


class FingerprintOnlyCandidateTests(unittest.TestCase):
    workspace: tempfile.TemporaryDirectory[str]
    compilation: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls.workspace = tempfile.TemporaryDirectory()
        cls.compilation = _compile(Path(cls.workspace.name))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.workspace.cleanup()

    def candidates(self) -> list[dict[str, Any]]:
        catalog = _json(self.compilation / "candidates.json")
        candidates = catalog["candidates"]
        self.assertTrue(candidates, "the corpus must yield at least one candidate")
        return list(candidates)

    def executability(self) -> dict[str, dict[str, Any]]:
        catalog = _json(self.compilation / "executability.json")
        return {row["candidate_id"]: row for row in catalog["candidates"]}

    def test_fingerprint_only_candidate_is_emitted_not_executable(self) -> None:
        executability = self.executability()
        for candidate in self.candidates():
            with self.subTest(candidate=candidate["candidate_id"]):
                row = executability.get(candidate["candidate_id"])
                self.assertIsInstance(row, dict)
                assert isinstance(row, dict)
                self.assertEqual("not_executable", row.get("status"))
                self.assertIn("fingerprint", str(row.get("reason")))

    def test_no_placeholder_rule_is_emitted(self) -> None:
        for path in sorted(self.compilation.rglob("*")):
            if path.is_file():
                with self.subTest(path=path.name):
                    self.assertNotIn(PLACEHOLDER, path.read_text(encoding="utf-8"))
                    self.assertNotIn("candidate_placeholder", path.read_text("utf-8"))

    def test_regression_does_not_self_confirm_a_fingerprint(self) -> None:
        results = _json(self.compilation / "regression-results.json")["results"]
        fingerprint_only = {
            candidate_id
            for candidate_id, row in self.executability().items()
            if row.get("status") != "executable"
        }
        self_confirmed = [
            result["fixture_id"]
            for result in results
            if result["candidate_id"] in fingerprint_only
            and result["status"] == "passed"
        ]
        self.assertEqual([], self_confirmed)

    def test_not_executable_candidate_is_never_packed(self) -> None:
        with self.assertRaises(PublicationGateError):
            assemble_pack(
                compilation_path=self.compilation,
                output_root=Path(self.workspace.name) / "packs",
                version="0.1.0",
                taxonomy_version="1.0.0",
                sdk_contract_version="l9.integration-contract/v1",
                compatibility_path=ROOT / ".l9/default-compatibility.json",
            )
        self.assertFalse(any((Path(self.workspace.name) / "packs").glob("pack_*")))


class PlaceholderRefusalTests(unittest.TestCase):
    """Known-bad: a placeholder/decoy rule is refused by verify-compilation."""

    def test_verify_compilation_refuses_a_planted_placeholder(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            compilation = _compile(Path(directory))
            manifest = _json(compilation / "manifest.json")
            candidate_id = _json(compilation / "candidates.json")["candidates"][0][
                "candidate_id"
            ]
            # A forged but internally consistent compilation: the placeholder
            # artifact is hashed into the manifest exactly as the builder would
            # hash it, so only a placeholder check can refuse it.
            relative = Path("ast-grep") / f"{candidate_id}.yaml"
            artifact = compilation / relative
            artifact.parent.mkdir(exist_ok=True)
            artifact.write_text(
                yaml.safe_dump(
                    {
                        "id": candidate_id,
                        "language": "generic",
                        "rule": {
                            "kind": "candidate_placeholder",
                            "regex": PLACEHOLDER + "0123456789abcdef",
                        },
                    },
                    sort_keys=True,
                ),
                encoding="utf-8",
            )
            hashes = dict(manifest["artifact_hashes"])
            hashes[f"ast-grep/{candidate_id}"] = sha256_file(artifact)
            manifest["artifact_hashes"] = dict(sorted(hashes.items()))
            deterministic = {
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
            manifest["deterministic_output_hash"] = sha256_bytes(
                canonical_json(deterministic)
            )
            (compilation / "manifest.json").write_bytes(
                canonical_json(manifest) + b"\n"
            )
            with self.assertRaises(CompilationVerificationError) as raised:
                verify_compilation(compilation)
            self.assertIn("placeholder", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
