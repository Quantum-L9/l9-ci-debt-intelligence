"""Every publication gate, in both directions, through `sign_publication`.

The pack is assembled by the real pipeline from repair history of one accepted
SDK rule. Only the SDK evaluator is a double, so the suite needs no Semgrep;
it reports a plausible executed SDK version because a real run records one.

Compiled evidence is hash-protected, so a test that changes it reseals the
compiler manifest: otherwise every gate would fail on verification and the test
would not show that its own gate reads that evidence.
"""

from __future__ import annotations

import ast
import json
import shutil
import tempfile
import unittest
import unittest.mock
from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema
import yaml

from l9_debt_intelligence.analytics.builder import build_analytics
from l9_debt_intelligence.compilation.builder import build_compilation
from l9_debt_intelligence.compilation.scoring import Score
from l9_debt_intelligence.contracts.canonical import canonical_json
from l9_debt_intelligence.historical.bootstrap import repository_root
from l9_debt_intelligence.ingestion.historical_resolution import (
    HistoricalResolutionAdapter,
)
from l9_debt_intelligence.ingestion.learning import HISTORICAL_CONTRACT
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.publication import gates, publisher
from l9_debt_intelligence.publication.assembler import assemble_pack
from l9_debt_intelligence.publication.crypto import generate_keypair, sign_digest
from l9_debt_intelligence.publication.errors import (
    PublicationGateError,
    PublicationVerificationError,
)
from l9_debt_intelligence.publication.publisher import (
    gate_report_path,
    sign_publication,
)
from l9_debt_intelligence.publication.verify import verify_publication
from l9_debt_intelligence.snapshots.builder import build_snapshot
from l9_debt_intelligence.snapshots.hashing import sha256_bytes, sha256_file

ROOT = repository_root()
SCHEMAS = ROOT / "schemas/intelligence"
RULE = "L9-PYTHON-BROAD-EXCEPT"
POSITIVE = "positive_fixture"
Document = dict[str, Any]


class _Finding:
    canonical_rule_id = RULE


class _Evaluation:
    complete = True
    limitations: tuple[str, ...] = ()
    provider_version = "test-double"

    def __init__(self, content: str) -> None:
        self.findings = (_Finding(),) if "except Exception" in content else ()


def _repair(index: int) -> Document:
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
            "semantic_failure_identity": RULE,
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
    service = IngestionService(
        event_schema=SCHEMAS / "corpus-event.schema.json",
        compatibility_registry=ROOT / ".l9/producer-compatibility.json",
        storage_root=workspace / "store",
    )
    adapter = HistoricalResolutionAdapter(
        consumer_schema=SCHEMAS / "consumers/historical-resolution-event.schema.json"
    )
    for index in range(10):
        service.ingest(adapter.project(_repair(index)))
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
        evaluator=lambda path, content, ruleset: _Evaluation(content),
        evaluator_provenance={
            "package": "l9-ci",
            "version": "2.1.0",
            "revision": "a" * 40,
        },
    )
    return Path(compilation["compilation_path"])


def _read(path: Path) -> Document:
    value = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


def _write(path: Path, value: Any) -> None:
    path.write_bytes(canonical_json(value) + b"\n")


class GateCase(unittest.TestCase):
    _template: tempfile.TemporaryDirectory[str]
    _compiled: Path

    @classmethod
    def setUpClass(cls) -> None:
        cls._template = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._template.cleanup)
        cls._compiled = _compile(Path(cls._template.name))

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.compilation = self.work / "compilation" / self._compiled.name
        shutil.copytree(self._compiled, self.compilation)
        self.private_key = self.work / "private.pem"
        generate_keypair(
            private_key_path=self.private_key,
            public_key_path=self.work / "public.pem",
        )
        self.previous = self.work / "previous.json"
        _write(
            self.previous,
            {
                "schema_version": "l9.defense-publication/v1",
                "pack_version": "0.0.9",
                "archive_sha256": "b" * 64,
                "signature": "c2lnbmF0dXJl",
            },
        )
        self.build_result = self.work / "build-result.json"
        self.output = self.work / "dist" / "publication-manifest.json"
        self.assemble()

    def assemble(self, compatibility: Document | None = None) -> None:
        source = ROOT / ".l9/default-compatibility.json"
        if compatibility is not None:
            source = self.work / "compatibility-input.json"
            _write(source, compatibility)
        build = assemble_pack(
            compilation_path=self.compilation,
            output_root=self.work / "packs",
            version="0.1.0",
            taxonomy_version="1.0.0",
            sdk_contract_version="l9.integration-contract/v1",
            compatibility_path=source,
        )
        _write(self.build_result, build)
        self.pack = Path(build["pack_path"])
        self.archive = Path(build["archive_path"])

    @property
    def report(self) -> Document:
        return _read(gate_report_path(self.output))

    def candidate_id(self) -> str:
        [rule] = _read(self.pack / "defense-pack.json")["rules"]
        return str(rule["candidate_id"])

    def edit(self, path: Path, change: Callable[[Document], object]) -> None:
        document = _read(path)
        change(document)
        _write(path, document)

    def recompile(
        self, key: str, relative: str, change: Callable[[Document], object]
    ) -> None:
        """Change compiled evidence and reseal the manifest over it."""
        self.edit(self.compilation / relative, change)
        digest = sha256_bytes(canonical_json(_read(self.compilation / relative)))
        self.reseal(lambda manifest: manifest["artifact_hashes"].update({key: digest}))

    def reseal(self, change: Callable[[Document], object]) -> None:
        path = self.compilation / "manifest.json"
        manifest = _read(path)
        change(manifest)
        sealed = {
            name: value
            for name, value in manifest.items()
            if name not in {"schema_version", "deterministic_output_hash"}
        }
        manifest["deterministic_output_hash"] = sha256_bytes(canonical_json(sealed))
        _write(path, manifest)

    def candidate(self, change: Callable[[Document], object]) -> None:
        wanted = self.candidate_id()

        def apply(catalog: Document) -> None:
            for row in catalog["candidates"]:
                if row["candidate_id"] == wanted:
                    change(row)

        self.recompile("candidates", "candidates.json", apply)

    def components(self, **values: Any) -> None:
        """Change score components, rescore as the compiler does, and repack."""

        def rescore(row: Document) -> None:
            row["score_components"].update(values)
            row["score"] = Score(**row["score_components"]).total

        self.candidate(rescore)
        self.assemble()

    def compiled_score(self) -> Any:
        [rule] = _read(self.pack / "defense-pack.json")["rules"]
        return rule["score"]

    def reference(self, change: Callable[[Document], object]) -> None:
        key = f"semgrep-references/{self.candidate_id()}"
        self.recompile(key, f"{key}.json", change)

    def regressions(self, change: Callable[[list[Document]], object]) -> None:
        self.recompile(
            "regression-results",
            "regression-results.json",
            lambda catalog: change(catalog["results"]),
        )

    def publish(self, **overrides: Any) -> Document:
        arguments: Document = {
            "build_result_path": self.build_result,
            "private_key_path": self.private_key,
            "channel": "experimental",
            "output_path": self.output,
            "previous_manifest_path": self.previous,
            **overrides,
        }
        return sign_publication(**arguments)

    def assert_refused(self, gate: str, status: str, **overrides: Any) -> Document:
        """The publication refuses, names the gate, and leaves only a report."""
        with self.assertRaises(PublicationGateError) as raised:
            self.publish(**overrides)
        self.assertIn(f"{gate} ({status})", str(raised.exception))
        self.assertFalse(self.output.exists())
        report = self.report
        self.assert_report_is_sound(report)
        self.assertEqual("refused", report["decision"])
        unmet = {
            name for name, item in report["gates"].items() if item["status"] != "met"
        }
        for name in unmet:
            self.assertIn(name, str(raised.exception))
        evaluation = report["gates"][gate]
        self.assertEqual(status, evaluation["status"], evaluation)
        assert isinstance(evaluation, dict)
        return evaluation

    def assert_only(self, *expected: str) -> None:
        """No other gate that can be decided before signing was affected."""
        unmet = {
            name
            for name, item in self.report["gates"].items()
            if item["status"] != "met"
        }
        self.assertEqual({*expected, "schema_valid", "signature_verified"}, unmet)

    def assert_report_is_sound(self, report: Document) -> None:
        schema = _read(SCHEMAS / "publication-gate-report.schema.json")
        jsonschema.Draft202012Validator(schema).validate(report)
        text = json.dumps(report)
        for leaked in (
            str(self.work),
            tempfile.gettempdir(),
            str(ROOT),
            "repository_",
            "PRIVATE KEY",
        ):
            self.assertNotIn(leaked, text)


class CompletePublicationTests(GateCase):
    def test_a_complete_publication_meets_all_ten_gates(self) -> None:
        manifest = self.publish()
        self.assertEqual(manifest, _read(self.output))
        self.assertEqual(
            dict.fromkeys(gates.GATES, True), manifest["publication_gates"]
        )
        jsonschema.Draft202012Validator(
            _read(SCHEMAS / "publication-manifest.schema.json")
        ).validate(manifest)
        self.assertEqual(sha256_file(self.archive), manifest["archive_sha256"])
        self.assertEqual(self.archive.stat().st_size, manifest["archive_size"])
        self.assertEqual(
            {
                "available": True,
                "previous_pack_version": "0.0.9",
                "previous_pack_sha256": "b" * 64,
            },
            manifest["rollback"],
        )
        verified = verify_publication(
            publication_manifest_path=self.output, archive_path=self.archive
        )
        self.assertEqual("valid", verified["status"])

    def test_the_report_of_a_publication_says_what_it_does_not_prove(self) -> None:
        self.publish()
        report = self.report
        self.assert_report_is_sound(report)
        self.assertEqual("permitted", report["decision"])
        compatibility = report["gates"]["compatibility_tested"]
        self.assertEqual("2.1.0", compatibility["evidence"]["rules"][0]["executed_sdk"])
        declared = _read(ROOT / ".l9/default-compatibility.json")
        self.assertEqual(
            {
                "core_contract": declared["core"]["minimum_contract"],
                "lsp_contract": declared["lsp"]["minimum_contract"],
                "platforms": declared["platforms"],
            },
            compatibility["evidence"]["not_tested"],
        )
        self.assertTrue(compatibility["not_claimed"])
        self.assertTrue(report["gates"]["false_positive_budget_met"]["not_claimed"])

    def test_every_channel_can_publish_with_a_previous_pack(self) -> None:
        for channel in ("experimental", "shadow", "stable"):
            with self.subTest(channel=channel):
                self.assertEqual(channel, self.publish(channel=channel)["channel"])


class SchemaValidTests(GateCase):
    def test_an_invalid_document_is_not_met(self) -> None:
        for name in gates.PACK_DOCUMENTS:
            with self.subTest(document=name):
                self.setUp()
                self.edit(self.pack / name, lambda value: value.update(extra=1))
                self.assert_refused("schema_valid", "not_met")

    def test_a_missing_or_malformed_document_is_unknown(self) -> None:
        for name in gates.PACK_DOCUMENTS:
            for content in (None, b"{", b"[]", b"\xff", b"[" * 200_000):
                with self.subTest(document=name, content=content and content[:4]):
                    self.setUp()
                    (self.pack / name).unlink()
                    if content is not None:
                        (self.pack / name).write_bytes(content)
                    evaluation = self.assert_refused("schema_valid", "unknown")
                    self.assertIn(name, " ".join(evaluation["reasons"]))

    def test_an_invalid_pack_is_refused_before_the_key_is_used(self) -> None:
        # Assembled this way, so every other gate that needs no signature is met.
        declared = _read(ROOT / ".l9/default-compatibility.json")
        self.assemble({**declared, "undeclared": 1})
        with unittest.mock.patch.object(publisher, "sign_digest") as sign:
            self.assert_refused("schema_valid", "not_met")
        sign.assert_not_called()
        self.assert_only()

    def test_a_missing_schema_is_unknown(self) -> None:
        with unittest.mock.patch.object(gates, "REPOSITORY_ROOT", self.work):
            self.assert_refused("schema_valid", "unknown")

    def test_a_final_manifest_that_violates_its_schema_is_not_met(self) -> None:
        build = publisher._manifest

        def broken(*arguments: Any) -> Document:
            return {**build(*arguments), "signature": ""}

        with unittest.mock.patch.object(publisher, "_manifest", broken):
            self.assert_refused("schema_valid", "not_met")


class DeterministicBuildTests(GateCase):
    def test_a_changed_archive_is_not_met(self) -> None:
        self.archive.write_bytes(self.archive.read_bytes() + b"\0")
        self.assert_refused("deterministic_build", "not_met")
        self.assert_only("deterministic_build")

    def test_a_consistently_replaced_archive_is_not_met(self) -> None:
        self.archive.write_bytes(self.archive.read_bytes() + b"\0")
        digest = sha256_file(self.archive)
        self.edit(self.build_result, lambda b: b.update(archive_sha256=digest))
        self.assert_refused("deterministic_build", "not_met")

    def test_a_digest_the_build_did_not_record_is_not_met(self) -> None:
        self.edit(self.build_result, lambda b: b.update(archive_sha256="0" * 64))
        self.assert_refused("deterministic_build", "not_met")
        self.assert_only("deterministic_build")

    def test_a_build_result_that_misnames_the_pack_is_not_met(self) -> None:
        for key, value in {
            "pack_version": "9.9.9",
            "pack_id": "pack_" + "0" * 64,
            "archive_name": "other.tar.gz",
        }.items():
            with self.subTest(key=key):
                self.setUp()
                self.edit(self.build_result, lambda b, k=key, v=value: b.update({k: v}))
                self.assert_refused("deterministic_build", "not_met")

    def test_a_build_result_that_leaves_an_item_out_is_unknown(self) -> None:
        for key in ("archive_sha256", "pack_version", "pack_id", "archive_name"):
            for value in (None, ""):
                with self.subTest(key=key, value=value):
                    self.setUp()
                    self.edit(
                        self.build_result, lambda b, k=key, v=value: b.update({k: v})
                    )
                    self.assert_refused("deterministic_build", "unknown")
                    self.assert_only("deterministic_build")

    def test_a_document_that_differs_from_the_archived_one_is_not_met(self) -> None:
        self.edit(
            self.pack / "defense-pack.json",
            lambda pack: pack.update(limitations=["not in the archive"]),
        )
        self.assert_refused("deterministic_build", "not_met")
        self.assert_only("deterministic_build")

    def test_a_missing_archive_or_compilation_is_unknown(self) -> None:
        for key in ("archive_path", "compilation_path", "pack_path"):
            for value in (None, "", 7, str(self.work / "absent"), "a\0b"):
                with self.subTest(key=key, value=value):
                    self.setUp()
                    self.edit(
                        self.build_result, lambda b, k=key, v=value: b.update({k: v})
                    )
                    self.assert_refused("deterministic_build", "unknown")

    def test_an_unreadable_build_result_leaves_every_evidence_gate_unknown(
        self,
    ) -> None:
        for content in (b"", b"[]", b"{}"):
            with self.subTest(content=content):
                self.build_result.write_bytes(content)
                self.assert_refused("deterministic_build", "unknown")
                for gate, evaluation in self.report["gates"].items():
                    self.assertNotEqual("met", evaluation["status"], gate)


class PinnedTests(GateCase):
    def test_another_snapshot_in_the_pack_is_not_met(self) -> None:
        self.edit(
            self.pack / "defense-pack.json",
            lambda pack: pack.update(corpus_snapshot="cs_" + "0" * 64),
        )
        self.assert_refused("corpus_snapshot_pinned", "not_met")

    def test_another_snapshot_in_a_rule_is_not_met(self) -> None:
        self.edit(
            self.pack / "defense-pack.json",
            lambda pack: pack["rules"][0]["lineage"].update(
                corpus_snapshot="cs_" + "0" * 64
            ),
        )
        self.assert_refused("corpus_snapshot_pinned", "not_met")

    def test_an_empty_snapshot_anywhere_is_unknown(self) -> None:
        def pack_side(pack: Document) -> None:
            pack["corpus_snapshot"] = ""

        def rule_side(pack: Document) -> None:
            pack["rules"][0]["lineage"]["corpus_snapshot"] = ""

        name = "defense-pack.json"
        for change in (pack_side, rule_side):
            with self.subTest(change=change.__name__):
                self.setUp()
                self.edit(self.pack / name, change)
                self.assert_refused("corpus_snapshot_pinned", "unknown")
        self.setUp()
        self.reseal(lambda manifest: manifest.update(source_snapshot_id=""))
        self.assert_refused("corpus_snapshot_pinned", "unknown")
        self.edit(self.pack / name, pack_side)
        self.edit(self.pack / name, rule_side)
        self.assert_refused("corpus_snapshot_pinned", "unknown")

    def test_another_compiler_version_is_not_met(self) -> None:
        self.reseal(lambda m: m.update(compiler_version="l9-intelligence/9.9.9"))
        self.assert_refused("compiler_version_pinned", "not_met")

    def test_an_empty_compiler_version_anywhere_is_unknown(self) -> None:
        def unpin_pack() -> None:
            self.edit(
                self.pack / "defense-pack.json",
                lambda pack: pack.update(compiler_version=""),
            )

        def unpin_compilation() -> None:
            self.reseal(lambda manifest: manifest.update(compiler_version=""))

        for changes in (
            (unpin_pack,),
            (unpin_compilation,),
            (unpin_pack, unpin_compilation),
        ):
            with self.subTest(changes=[change.__name__ for change in changes]):
                self.setUp()
                for change in changes:
                    change()
                self.assert_refused("compiler_version_pinned", "unknown")

    def test_a_compilation_that_does_not_verify_pins_nothing(self) -> None:
        self.edit(
            self.compilation / "candidates.json", lambda c: c.update(schema="other")
        )
        self.assert_refused("corpus_snapshot_pinned", "unknown")
        self.assertEqual(
            "unknown", self.report["gates"]["compiler_version_pinned"]["status"]
        )

    def test_a_compilation_the_pack_was_not_built_from_pins_nothing(self) -> None:
        other = self.compilation.with_name("compile_" + "0" * 64)
        self.compilation.rename(other)
        self.compilation = other
        self.reseal(lambda manifest: manifest.update(compilation_id=other.name))
        self.edit(
            self.build_result, lambda b: b.update(compilation_path=other.as_posix())
        )
        self.assert_refused("corpus_snapshot_pinned", "unknown")

    def test_a_pack_with_no_rules_proves_nothing(self) -> None:
        self.edit(self.pack / "defense-pack.json", lambda pack: pack.update(rules=[]))
        for gate in (
            "corpus_snapshot_pinned",
            "leverage_threshold_met",
            "false_positive_budget_met",
            "compatibility_tested",
            "regression_tests_passed",
        ):
            with self.subTest(gate=gate):
                self.assert_refused(gate, "unknown")


class LeverageTests(GateCase):
    def test_a_score_below_the_threshold_is_not_met(self) -> None:
        self.candidate(lambda row: row.update(score=3.999999))
        self.edit(
            self.pack / "defense-pack.json",
            lambda pack: pack["rules"][0].update(score=3.999999),
        )
        self.assert_refused("leverage_threshold_met", "not_met")

    def test_a_score_at_the_threshold_is_met(self) -> None:
        self.components(recurrence=5.0, repair_success=10 / 3)
        self.assertEqual(4.0, self.compiled_score())
        self.publish()

    def test_a_score_its_components_do_not_give_is_unknown(self) -> None:
        self.candidate(lambda row: row.update(score=4.9))
        self.assemble()
        self.assert_refused("leverage_threshold_met", "unknown")
        self.assert_only("leverage_threshold_met")

    def test_components_the_formula_does_not_take_support_no_score(self) -> None:
        for change in (
            lambda row: row["score_components"].pop("effort"),
            lambda row: row["score_components"].update(another=1.0),
        ):
            with self.subTest():
                self.setUp()
                self.candidate(change)
                self.assert_refused("leverage_threshold_met", "unknown")
                self.assert_only("leverage_threshold_met")

    def test_a_row_of_another_snapshot_run_or_rule_is_unknown(self) -> None:
        for values in (
            {"source_snapshot_id": "cs_" + "0" * 64},
            {"analysis_run_id": "ar_" + "0" * 64},
            {"match_contract": {"canonical_rule_id": "L9-ANOTHER-RULE"}},
            {"match_contract": None},
        ):
            with self.subTest(values=values):
                self.setUp()
                self.candidate(lambda row, v=values: row.update(v))
                self.assert_refused("leverage_threshold_met", "unknown")
                self.assert_refused("false_positive_budget_met", "unknown")

    def test_a_score_the_catalog_does_not_hold_is_not_met(self) -> None:
        self.candidate(lambda row: row.update(score=4.9))
        self.assert_refused("leverage_threshold_met", "not_met")

    def test_a_missing_or_malformed_score_is_unknown(self) -> None:
        for score in (None, "4.25", True, float("1e999")):
            with self.subTest(score=score):
                self.setUp()
                # JSON has no infinity; Python writes and reads one regardless.
                if score == float("inf"):
                    self.edit(
                        self.pack / "defense-pack.json",
                        lambda pack: pack["rules"][0].update(score="SCORE"),
                    )
                    path = self.pack / "defense-pack.json"
                    path.write_text(
                        path.read_text().replace('"SCORE"', "Infinity"),
                        encoding="utf-8",
                    )
                else:
                    self.candidate(lambda row, s=score: row.update(score=s))
                self.assert_refused("leverage_threshold_met", "unknown")

    def test_a_repeated_candidate_in_the_catalog_is_unknown(self) -> None:
        # Two rows for one id: the catalog does not say which score is meant.
        wanted = self.candidate_id()

        def repeat(catalog: Document) -> None:
            [row] = [r for r in catalog["candidates"] if r["candidate_id"] == wanted]
            catalog["candidates"].append({**row})

        self.recompile("candidates", "candidates.json", repeat)
        for gate in ("leverage_threshold_met", "false_positive_budget_met"):
            evaluation = self.assert_refused(gate, "unknown")
            self.assertEqual(
                ["candidates.json repeats a candidate id"], evaluation["reasons"]
            )

    def test_an_unreadable_threshold_is_unknown(self) -> None:
        with unittest.mock.patch.object(gates, "REPOSITORY_ROOT", self.work):
            self.assert_refused("leverage_threshold_met", "unknown")


class FalsePositiveBudgetTests(GateCase):
    def _safety(self, value: float) -> None:
        # Full effort evidence keeps the score at the threshold or above, so
        # only this gate is affected.
        self.components(false_positive_safety=value, effort=5.0)

    def test_a_ratio_at_or_over_the_budget_is_not_met(self) -> None:
        # 4.5 is a ratio of exactly 0.10, which 1 - 4.5 / 5 puts just below it.
        for safety in (4.5, 4.0, 0.5):
            with self.subTest(safety=safety):
                self.setUp()
                self._safety(safety)
                self.assert_refused("false_positive_budget_met", "not_met")
                self.assert_only("false_positive_budget_met")

    def test_a_ratio_below_the_budget_is_met(self) -> None:
        self._safety(4.55)
        self.publish()
        [rule] = self.report["gates"]["false_positive_budget_met"]["evidence"]["rules"]
        self.assertEqual(0.09, rule["false_positive_ratio"])

    def test_a_zero_component_is_unknown_and_says_why(self) -> None:
        self._safety(0.0)
        evaluation = self.assert_refused("false_positive_budget_met", "unknown")
        self.assertIn("unknown ratio", evaluation["reasons"][0])
        self.assertIn("100 percent", evaluation["reasons"][0])
        self.assertIsNone(evaluation["evidence"]["rules"][0]["false_positive_ratio"])
        self.assert_only("false_positive_budget_met")

    def test_a_missing_or_malformed_component_is_unknown(self) -> None:
        for value in (None, "5", 5.1, -1, True):
            with self.subTest(value=value):
                self.setUp()
                self.candidate(
                    lambda row, v=value: row["score_components"].update(
                        false_positive_safety=v
                    )
                )
                self.assert_refused("false_positive_budget_met", "unknown")

    def test_the_budget_is_the_contract_rollback_threshold(self) -> None:
        self.publish()
        contract = yaml.safe_load(
            (ROOT / ".l9/effectiveness-contract.yaml").read_text(encoding="utf-8")
        )
        self.assertEqual(
            contract["recommendations"]["default_thresholds"]["false_positive_ratio"][
                "rollback"
            ],
            self.report["gates"]["false_positive_budget_met"]["evidence"]["budget"],
        )


class CompatibilityTests(GateCase):
    def _executed(self, **values: Any) -> None:
        self.reference(lambda document: document["sdk"]["executed"].update(values))
        self.assemble()

    def test_an_sdk_outside_the_range_is_not_met(self) -> None:
        for version in ("3.0.0", "3.1.4", "0.0.9", "0.1.0-rc.1"):
            with self.subTest(version=version):
                self.setUp()
                self._executed(version=version)
                self.assert_refused("compatibility_tested", "not_met")
                self.assert_only("compatibility_tested")

    def test_the_range_bounds_are_inclusive_then_exclusive(self) -> None:
        for version in ("0.1.0", "2.999.0"):
            with self.subTest(version=version):
                self.setUp()
                self._executed(version=version)
                self.publish()

    def test_a_narrower_declared_range_is_the_one_that_counts(self) -> None:
        declared = _read(ROOT / ".l9/default-compatibility.json")
        declared["sdk"]["maximum_version_exclusive"] = "2.1.0"
        self.assemble(declared)
        self.assert_refused("compatibility_tested", "not_met")

    def test_an_unknown_executed_sdk_is_unknown(self) -> None:
        for values in (
            {"version": None},
            {"version": "two"},
            {"version": 2},
            {"package": None},
            {"package": "another-sdk"},
        ):
            with self.subTest(values=values):
                self.setUp()
                self._executed(**values)
                self.assert_refused("compatibility_tested", "unknown")
                self.assert_only("compatibility_tested")

    def test_held_out_fixtures_nothing_executed_are_unknown(self) -> None:
        def not_run(document: Document) -> None:
            document["held_out_results"][0].update(status="not_run", observed=None)

        for change in (
            not_run,
            lambda document: document.update(held_out_results=[]),
            lambda document: document.pop("held_out_results"),
            lambda document: document.pop("sdk"),
        ):
            with self.subTest():
                self.setUp()
                self.reference(change)
                self.assemble()
                self.assert_refused("compatibility_tested", "unknown")

    def test_the_record_of_another_candidate_or_rule_is_unknown(self) -> None:
        for values in (
            {"candidate_id": "candidate_" + "0" * 64},
            {"candidate_id": None},
            {"canonical_rule_id": "L9-ANOTHER-RULE"},
            {"lineage": None},
            {"lineage": {"source_snapshot_id": "cs_" + "0" * 64}},
        ):
            with self.subTest(values=values):
                self.setUp()
                self.reference(lambda document, v=values: document.update(v))
                self.assemble()
                self.assert_refused("compatibility_tested", "unknown")
                self.assert_only("compatibility_tested")

    def test_a_record_of_another_snapshot_or_run_is_unknown(self) -> None:
        for key in ("source_snapshot_id", "analysis_run_id"):
            with self.subTest(key=key):
                self.setUp()
                self.reference(lambda d, k=key: d["lineage"].update({k: "other"}))
                self.assemble()
                self.assert_refused("compatibility_tested", "unknown")
                self.assert_only("compatibility_tested")

    def test_a_dropped_held_out_result_is_unknown(self) -> None:
        self.reference(lambda document: document["held_out_results"].pop())
        self.assemble()
        self.assert_refused("compatibility_tested", "unknown")
        self.assert_only("compatibility_tested")

    def test_a_failed_held_out_result_is_not_met_by_this_gate_alone(self) -> None:
        def fail(document: Document) -> None:
            first = document["held_out_results"][0]
            first.update(status="failed", observed=not first["expected"])

        self.reference(fail)
        self.assemble()
        self.assert_refused("compatibility_tested", "not_met")
        self.assert_only("compatibility_tested")

    def test_a_passed_held_out_result_that_does_not_show_it_is_unknown(self) -> None:
        def contradict(document: Document) -> None:
            first = document["held_out_results"][0]
            first.update(observed=not first["expected"])

        self.reference(contradict)
        self.assemble()
        self.assert_refused("compatibility_tested", "unknown")
        self.assert_only("compatibility_tested")


class RegressionTests(GateCase):
    def test_a_failed_fixture_is_not_met(self) -> None:
        self.regressions(lambda rows: rows[0].update(status="failed"))
        self.assert_refused("regression_tests_passed", "not_met")
        self.assert_only("regression_tests_passed")

    def test_a_fixture_that_was_not_run_is_unknown(self) -> None:
        self.regressions(lambda rows: rows[0].update(status="not_run", observed=None))
        self.assert_refused("regression_tests_passed", "unknown")
        self.assert_only("regression_tests_passed")

    def test_a_passed_fixture_that_shows_no_observation_is_unknown(self) -> None:
        self.regressions(lambda rows: rows[0].update(observed=None))
        self.assert_refused("regression_tests_passed", "unknown")

    def test_an_extra_result_of_another_rule_is_unknown(self) -> None:
        self.regressions(
            lambda rows: rows.append(
                {**rows[0], "fixture_id": "extra", "canonical_rule_id": "L9-ANOTHER"}
            )
        )
        self.assert_refused("regression_tests_passed", "unknown")
        self.assert_only("regression_tests_passed")

    def test_complete_results_that_lack_a_class_are_unknown(self) -> None:
        for fixture_class in ("positive_fixture", "negative_fixture"):
            with self.subTest(fixture_class=fixture_class):
                self.setUp()

                def relabel(rows: list[Document], old: str = fixture_class) -> None:
                    for row in rows:
                        if row["fixture_class"] == old:
                            row["fixture_class"] = "schema_validation"

                self.regressions(relabel)
                self.assert_refused("regression_tests_passed", "unknown")
                self.assert_only("regression_tests_passed")

    def test_a_dropped_or_repeated_result_is_unknown(self) -> None:
        def drop(rows: list[Document]) -> None:
            rows.remove(next(r for r in rows if r["fixture_class"] == POSITIVE))

        def repeat(rows: list[Document]) -> None:
            rows.append({**rows[0]})

        for change in (drop, repeat):
            with self.subTest(change=change.__name__):
                self.setUp()
                self.regressions(change)
                self.assert_refused("regression_tests_passed", "unknown")
                self.assert_only("regression_tests_passed")

    def test_a_missing_fixture_class_is_unknown(self) -> None:
        for fixture_class in ("positive_fixture", "negative_fixture"):
            with self.subTest(fixture_class=fixture_class):
                self.setUp()

                def drop(rows: list[Document], dropped: str = fixture_class) -> None:
                    rows[:] = [r for r in rows if r["fixture_class"] != dropped]

                self.regressions(drop)
                self.assert_refused("regression_tests_passed", "unknown")

    def test_results_of_another_candidate_do_not_count(self) -> None:
        def reassign(rows: list[Document]) -> None:
            for row in rows:
                row["candidate_id"] = "candidate_" + "0" * 64

        self.regressions(reassign)
        self.assert_refused("regression_tests_passed", "unknown")

    def test_a_result_of_another_rule_is_unknown(self) -> None:
        for value in ("L9-ANOTHER-RULE", None):
            for count in (1, None):
                with self.subTest(value=value, count=count):
                    self.setUp()

                    def rename(
                        rows: list[Document],
                        rule: str | None = value,
                        stop: int | None = count,
                    ) -> None:
                        for row in rows[:stop]:
                            row["canonical_rule_id"] = rule

                    self.regressions(rename)
                    self.assert_refused("regression_tests_passed", "unknown")
                    self.assert_only("regression_tests_passed")

    def test_a_fixture_that_expects_the_opposite_of_its_class_is_unknown(
        self,
    ) -> None:
        for fixture_class, expected in (
            ("positive_fixture", False),
            ("negative_fixture", True),
        ):
            with self.subTest(fixture_class=fixture_class):
                self.setUp()

                def invert(
                    rows: list[Document],
                    inverted: str = fixture_class,
                    value: bool = expected,
                ) -> None:
                    for row in rows:
                        if row["fixture_class"] == inverted:
                            row.update(expected=value, observed=value)

                self.regressions(invert)
                self.assert_refused("regression_tests_passed", "unknown")
                self.assert_only("regression_tests_passed")

    def test_an_observation_that_contradicts_its_pass_is_unknown(self) -> None:
        self.regressions(lambda rows: rows[0].update(observed=not rows[0]["expected"]))
        self.assert_refused("regression_tests_passed", "unknown")
        self.assert_only("regression_tests_passed")

    def test_results_the_compiler_manifest_does_not_cover_are_unknown(self) -> None:
        self.reseal(lambda m: m["artifact_hashes"].pop("regression-results"))
        self.assert_refused("regression_tests_passed", "unknown")


class SignatureTests(GateCase):
    def _unsigned_until(self, change: Callable[[], object]) -> Any:
        """Run `change` between signing and the read-back from disk."""

        def sign(digest: str, key: Path) -> Any:
            detached = sign_digest(digest, key)
            change()
            return detached

        return unittest.mock.patch.object(publisher, "sign_digest", sign)

    def test_an_archive_that_changes_after_signing_is_not_met(self) -> None:
        with self._unsigned_until(lambda: self.archive.write_bytes(b"other")):
            self.assert_refused("signature_verified", "not_met")

    def test_an_archive_that_vanishes_after_signing_is_unknown(self) -> None:
        with self._unsigned_until(self.archive.unlink):
            self.assert_refused("signature_verified", "unknown")

    def test_a_signature_by_a_key_the_manifest_does_not_name_is_not_met(self) -> None:
        other = self.work / "other.pem"
        generate_keypair(private_key_path=other, public_key_path=self.work / "o.pub")

        def sign(digest: str, key: Path) -> Any:
            named = sign_digest(digest, key)
            return type(named)(
                algorithm=named.algorithm,
                signature=sign_digest(digest, other).signature,
                public_key=named.public_key,
            )

        with unittest.mock.patch.object(publisher, "sign_digest", sign):
            self.assert_refused("signature_verified", "not_met")

    def test_an_unusable_private_key_is_unknown(self) -> None:
        self.private_key.write_bytes(b"not a key")
        self.assert_refused("signature_verified", "unknown")
        self.private_key.unlink()
        self.assert_refused("signature_verified", "unknown")

    def test_the_private_key_is_not_used_while_another_gate_is_unmet(self) -> None:
        with unittest.mock.patch.object(publisher, "sign_digest") as sign:
            self.assert_refused(
                "rollback_available", "not_met", previous_manifest_path=None
            )
            (self.pack / "checksums.json").unlink()
            self.assert_refused("schema_valid", "unknown")
        sign.assert_not_called()


class RollbackTests(GateCase):
    def test_no_previous_manifest_is_not_met_on_every_channel(self) -> None:
        for channel in ("experimental", "shadow", "stable"):
            with self.subTest(channel=channel):
                self.assert_refused(
                    "rollback_available",
                    "not_met",
                    channel=channel,
                    previous_manifest_path=None,
                )
                self.assert_only("rollback_available")

    def test_a_previous_manifest_without_a_required_item_is_unknown(self) -> None:
        for key, value in (
            ("pack_version", None),
            ("pack_version", ""),
            ("pack_version", "latest"),
            ("archive_sha256", None),
            ("archive_sha256", "b" * 63),
            ("signature", None),
            ("signature", ""),
            ("signature", 7),
            ("schema_version", None),
            ("schema_version", "l9.defense-pack-build-result/v1"),
        ):
            with self.subTest(key=key, value=value):
                self.setUp()
                self.edit(self.previous, lambda p, k=key, v=value: p.update({k: v}))
                self.assert_refused("rollback_available", "unknown")

    def test_a_previous_manifest_with_no_signature_field_is_unknown(self) -> None:
        self.edit(self.previous, lambda p: p.pop("signature"))
        evaluation = self.assert_refused("rollback_available", "unknown")
        self.assertFalse(evaluation["evidence"]["previous_signature_present"])
        self.assertIn("was not verified", evaluation["not_claimed"][0])
        self.assert_only("rollback_available")

    def test_an_unreadable_previous_manifest_is_unknown(self) -> None:
        self.previous.write_bytes(b"{")
        self.assert_refused("rollback_available", "unknown")
        self.previous.unlink()
        self.assert_refused("rollback_available", "unknown")

    def test_rolling_back_to_the_same_pack_is_not_met(self) -> None:
        digest = sha256_file(self.archive)
        self.edit(self.previous, lambda p: p.update(archive_sha256=digest))
        self.assert_refused("rollback_available", "not_met")


class NoGateWithoutEvaluationTests(GateCase):
    def test_the_gates_are_the_ones_the_contract_and_schema_name(self) -> None:
        contract = yaml.safe_load(
            (ROOT / ".l9/publication-contract.yaml").read_text(encoding="utf-8")
        )
        schema = _read(SCHEMAS / "publication-gate-report.schema.json")
        self.assertEqual(list(gates.GATES), contract["publication_gates"])
        self.assertEqual(list(gates.GATES), list(contract["gate_evidence"]["gates"]))
        self.assertEqual(list(gates.GATES), schema["properties"]["gates"]["required"])
        self.assertEqual(
            set(gates.GATES), set(schema["properties"]["gates"]["properties"])
        )

    def test_a_gate_with_no_evaluation_is_refused(self) -> None:
        evaluate = publisher.evaluate_before_signing
        for gate in set(gates.GATES) - {"schema_valid", "signature_verified"}:
            with self.subTest(gate=gate):

                def dropped(*arguments: Any, name: str = gate) -> Any:
                    evaluations = evaluate(*arguments)
                    del evaluations[name]
                    return evaluations

                with unittest.mock.patch.object(
                    publisher, "evaluate_before_signing", dropped
                ):
                    self.assert_refused(gate, "unknown")

    def test_each_recorded_value_comes_from_its_own_evaluation(self) -> None:
        evaluate = publisher.evaluate_before_signing
        for gate in set(gates.GATES) - {"schema_valid", "signature_verified"}:
            for status in ("not_met", "unknown"):
                with self.subTest(gate=gate, status=status):

                    def altered(
                        *arguments: Any, name: str = gate, value: str = status
                    ) -> Any:
                        forced = gates.GateEvaluation(value, ("forced",))
                        return {**evaluate(*arguments), name: forced}

                    with unittest.mock.patch.object(
                        publisher, "evaluate_before_signing", altered
                    ):
                        self.assert_refused(gate, status)
                    self.assert_only(gate)

    def test_no_gate_is_a_literal_in_the_source(self) -> None:
        literals: list[str] = []
        for module in (gates, publisher):
            tree = ast.parse(Path(str(module.__file__)).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                pairs: list[tuple[ast.expr | None, ast.expr]] = []
                if isinstance(node, ast.Dict):
                    pairs = list(zip(node.keys, node.values, strict=True))
                elif isinstance(node, ast.Assign):
                    pairs = [
                        (target.slice, node.value)
                        for target in node.targets
                        if isinstance(target, ast.Subscript)
                    ]
                literals.extend(
                    str(key.value)
                    for key, value in pairs
                    if isinstance(key, ast.Constant)
                    and key.value in gates.GATES
                    and isinstance(value, ast.Constant)
                )
        self.assertEqual([], literals)

    def test_verification_refuses_a_manifest_that_omits_a_gate(self) -> None:
        self.publish()
        for gate in gates.GATES:
            with self.subTest(gate=gate):
                changed = self.work / "changed.json"
                manifest = _read(self.output)
                del manifest["publication_gates"][gate]
                _write(changed, manifest)
                with self.assertRaisesRegex(PublicationVerificationError, gate):
                    verify_publication(
                        publication_manifest_path=changed, archive_path=self.archive
                    )


class ReportPrivacyTests(GateCase):
    def test_values_that_are_not_identifiers_are_withheld(self) -> None:
        private = "/home/someone/Quantum-L9/private-repo"

        def leak(pack: Document) -> None:
            pack["corpus_snapshot"] = private
            pack["compiler_version"] = "Quantum-L9/private-repo"
            pack["rules"][0]["candidate_id"] = private
            pack["compatibility"]["platforms"] = [private]
            pack[private] = private

        self.edit(self.pack / "defense-pack.json", leak)
        self.edit(self.build_result, lambda b: b.update(pack_id=private))
        self.edit(self.previous, lambda p: p.update(pack_version=private))
        self.assert_refused("corpus_snapshot_pinned", "not_met")
        self.assertNotIn("private-repo", json.dumps(self.report))


if __name__ == "__main__":
    unittest.main()
