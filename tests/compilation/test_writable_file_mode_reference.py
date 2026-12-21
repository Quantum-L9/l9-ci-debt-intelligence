"""U4: L9-PYTHON-WRITABLE-FILE-MODE is an executable reference, not an admitted rule.

The mapping added for the CI learning mesh (INTEL-LEARNING, U4) lets the
compiler reference the packaged SDK rule
``l9.baseline.python.group-or-other-writable-file-mode`` and execute it on its
reviewed held-out sources. Two things must both hold:

- with static evidence of the class in the corpus, the compiler makes a
  ``semgrep_reference`` candidate and executes it on the real SDK and Semgrep
  (positive, symbolic positive, fixed negative and decoy all pass);
- recurrence alone does not admit it. With no verified repair and no
  false-positive disposition the candidate stays below ``promotion_eligible``
  and the assembler refuses to pack it (ADR-INTEL-016, L9-PROMOTION-001).

TEST-ONLY corpus: the bundle is the real native SDK fixture with its findings
narrowed to one, re-labelled with this class. It proves compiler behaviour; it
is not evidence that the class recurs, and it is never ingested anywhere else.
"""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from l9_debt_intelligence.analytics.builder import build_analytics
from l9_debt_intelligence.compilation.builder import build_compilation
from l9_debt_intelligence.historical.bootstrap import repository_root
from l9_debt_intelligence.ingestion.sdk_finding_bundle import SdkFindingBundleAdapter
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.publication.assembler import assemble_pack
from l9_debt_intelligence.publication.errors import PublicationGateError
from l9_debt_intelligence.snapshots.builder import build_snapshot

ROOT = repository_root()
CLASS = "L9-PYTHON-WRITABLE-FILE-MODE"
PROVIDER_RULE = "l9.baseline.python.group-or-other-writable-file-mode"


def _test_only_bundle() -> dict[str, Any]:
    native: dict[str, Any] = json.loads(
        (ROOT / "tests/fixtures/producers/native-sdk-finding-bundle.json").read_text(
            encoding="utf-8"
        )
    )
    bundle = copy.deepcopy(native)
    finding = copy.deepcopy(bundle["findings"][0])
    finding["canonical_rule_id"] = CLASS
    finding["provider_rule_id"] = PROVIDER_RULE
    bundle["findings"] = [finding]
    bundle["summary"]["finding_count"] = 1
    return bundle


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class WritableFileModeReference(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._directory = tempfile.TemporaryDirectory()
        workspace = Path(cls._directory.name)
        service = IngestionService(
            event_schema=ROOT / "schemas/intelligence/corpus-event.schema.json",
            compatibility_registry=ROOT / ".l9/producer-compatibility.json",
            storage_root=workspace / "store",
        )
        for repository in ("Acme-Corp/one", "Acme-Corp/two", "Acme-Corp/three"):
            envelope = SdkFindingBundleAdapter().project(
                _test_only_bundle(),
                repository=repository,
                pseudonym_key=b"k" * 32,
                path_key=b"p" * 32,
            )
            assert service.ingest(envelope).status == "accepted"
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
        cls.workspace = workspace
        cls.compilation = Path(compilation["compilation_path"])
        cls.candidates = [
            row
            for row in _json(cls.compilation / "candidates.json")["candidates"]
            if row["match_contract"].get("canonical_rule_id") == CLASS
        ]

    @classmethod
    def tearDownClass(cls) -> None:
        cls._directory.cleanup()

    def test_the_class_compiles_to_one_semgrep_reference(self) -> None:
        self.assertEqual(
            ["semgrep_reference"], [row["candidate_kind"] for row in self.candidates]
        )

    def test_the_reference_is_executed_and_every_held_out_source_passes(self) -> None:
        (candidate,) = self.candidates
        rows = _json(self.compilation / "executability.json")["candidates"]
        status = {row["candidate_id"]: row["status"] for row in rows}
        self.assertEqual("executable", status[candidate["candidate_id"]])
        results = [
            row
            for row in _json(self.compilation / "regression-results.json")["results"]
            if row["candidate_id"] == candidate["candidate_id"]
        ]
        # Results are written in canonical order, so compare them as a sorted set.
        self.assertEqual(
            [("passed", False), ("passed", False), ("passed", True), ("passed", True)],
            sorted((row["status"], row["expected"]) for row in results),
        )

    def test_recurrence_alone_does_not_make_it_promotion_eligible(self) -> None:
        (candidate,) = self.candidates
        self.assertNotEqual("promotion_eligible", candidate["state"])
        self.assertLess(candidate["score"], 4.0)

    def test_the_assembler_refuses_a_pack_without_admissible_evidence(self) -> None:
        with self.assertRaises(PublicationGateError):
            assemble_pack(
                compilation_path=self.compilation,
                output_root=self.workspace / "pack",
                version="0.1.0",
                taxonomy_version="1.0.0",
                sdk_contract_version="l9.integration-contract/v1",
                compatibility_path=ROOT / ".l9/default-compatibility.json",
            )


if __name__ == "__main__":
    unittest.main()
