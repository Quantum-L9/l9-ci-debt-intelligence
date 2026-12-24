"""Corpus events become Outcomes only when their pack and rule were published.

The pack here is built through the real pipeline (ingest -> snapshot ->
analytics -> compilation -> assemble), so the catalog identity under test is
the one `publication/assembler.py` actually produces, and the LSP events are
committed through the real ingestion service before they are materialized.

Acceptance mapping (lane INT-OUTCOME): M01 store readback, M02 refusal
dispositions, M03 crash and re-drive, M04 privacy boundary, M06 idempotence
and refusal of unattributable events.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from l9_debt_intelligence.analytics.builder import build_analytics
from l9_debt_intelligence.cli import main
from l9_debt_intelligence.compilation.builder import build_compilation
from l9_debt_intelligence.effectiveness.metrics import rule_metrics
from l9_debt_intelligence.effectiveness.outcomes import (
    OutcomeMaterializer,
    PackCatalog,
    PackCatalogError,
    pack_identity_id,
)
from l9_debt_intelligence.effectiveness.storage import OutcomeStore
from l9_debt_intelligence.effectiveness.validation import OutcomeValidator
from l9_debt_intelligence.historical.bootstrap import repository_root
from l9_debt_intelligence.ingestion.historical_resolution import (
    HistoricalResolutionAdapter,
)
from l9_debt_intelligence.ingestion.identity import record_id
from l9_debt_intelligence.ingestion.learning import HISTORICAL_CONTRACT
from l9_debt_intelligence.ingestion.lsp_telemetry import LspTelemetryAdapter
from l9_debt_intelligence.ingestion.normalization import (
    normalize_event,
    normalized_payload_hash,
)
from l9_debt_intelligence.ingestion.service import IngestionService
from l9_debt_intelligence.ingestion.storage import FilesystemCorpusStore
from l9_debt_intelligence.publication.assembler import assemble_pack
from l9_debt_intelligence.snapshots.builder import build_snapshot

ROOT = repository_root()
OUTCOME_SCHEMA = ROOT / "schemas/intelligence/effectiveness-outcome.schema.json"
EVENT_SCHEMA = ROOT / "schemas/intelligence/corpus-event.schema.json"
REGISTRY = ROOT / ".l9/producer-compatibility.json"
CONSUMERS = ROOT / "schemas/intelligence/consumers"
OUTCOME_FIELDS = set(
    json.loads(OUTCOME_SCHEMA.read_text(encoding="utf-8"))["properties"]
) | {"outcome_id"}


@dataclass(frozen=True)
class _DoubleFinding:
    canonical_rule_id: str


@dataclass(frozen=True)
class _DoubleEvaluation:
    complete: bool
    findings: tuple[_DoubleFinding, ...]
    limitations: tuple[str, ...] = ()
    provider_version: str | None = "test-double"


def _executability_double(path: str, content: str, ruleset: str) -> _DoubleEvaluation:
    """Test double for the executability boundary only.

    It stands in for the SDK evaluator that decides whether the referenced
    L9-PYTHON-BROAD-EXCEPT rule is executable, so this suite does not need
    Semgrep. It answers deterministically for the reviewed held-out sources
    and nothing else in this test depends on it; the INT-EMIT suite in
    tests/compilation runs the real evaluator.
    """
    findings = (
        (_DoubleFinding("L9-PYTHON-BROAD-EXCEPT"),)
        if "except Exception" in content
        else ()
    )
    return _DoubleEvaluation(complete=True, findings=findings)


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
            "semantic_failure_identity": "L9-PYTHON-BROAD-EXCEPT",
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


def _service(storage_root: Path) -> IngestionService:
    return IngestionService(
        event_schema=EVENT_SCHEMA,
        compatibility_registry=REGISTRY,
        storage_root=storage_root,
    )


def _build_pack(workspace: Path) -> tuple[Path, list[dict[str, Any]]]:
    """Assemble a real pack; return its directory and the historical envelopes."""
    service = _service(workspace / "store")
    adapter = HistoricalResolutionAdapter(
        consumer_schema=CONSUMERS / "historical-resolution-event.schema.json"
    )
    envelopes = [adapter.project(_historical_event(index)) for index in range(10)]
    for envelope in envelopes:
        service.ingest(envelope)
    snapshot = build_snapshot(
        storage_root=workspace / "store",
        snapshots_root=workspace / "snapshots",
    )
    analysis = build_analytics(
        snapshot_path=Path(snapshot.snapshot_path),
        analytics_root=workspace / "analysis",
    )
    compilation = build_compilation(
        analysis_path=Path(analysis["analysis_path"]),
        compilation_root=workspace / "compilation",
        evaluator=_executability_double,
    )
    build = assemble_pack(
        compilation_path=Path(compilation["compilation_path"]),
        output_root=workspace / "packs",
        version="0.1.0",
        taxonomy_version="1.0.0",
        sdk_contract_version="l9.integration-contract/v1",
        compatibility_path=ROOT / ".l9/default-compatibility.json",
    )
    return Path(build["pack_path"]), envelopes


class OutcomeMaterializationTests(unittest.TestCase):
    workspace: tempfile.TemporaryDirectory[str]
    pack_path: Path
    pack: dict[str, Any]
    historical: list[dict[str, Any]]

    @classmethod
    def setUpClass(cls) -> None:
        cls.workspace = tempfile.TemporaryDirectory()
        cls.pack_path, cls.historical = _build_pack(Path(cls.workspace.name))
        cls.pack = json.loads(
            (cls.pack_path / "defense-pack.json").read_text(encoding="utf-8")
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.workspace.cleanup()

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.corpus_root = self.root / "corpus"
        self.service = _service(self.corpus_root)
        self.store = OutcomeStore(self.root / "outcomes")
        self.materializer = OutcomeMaterializer(
            corpus=FilesystemCorpusStore(self.corpus_root),
            catalog=PackCatalog.from_paths([self.pack_path]),
            store=self.store,
            validator=OutcomeValidator(OUTCOME_SCHEMA),
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    @property
    def rule_id(self) -> str:
        return str(self.pack["rules"][0]["canonical_rule_id"])

    def event(self, event_id: str = "lsp_evt_0001", **fields: Any) -> dict[str, Any]:
        """An LSP telemetry event naming the assembled pack and its rule."""
        document: dict[str, Any] = {
            "schema_version": "l9.telemetry-event/v1",
            "event_id": event_id,
            "event_type": "diagnostic_shown",
            "occurred_at": "2026-11-24T12:00:00Z",
            "installation_id": "lsp_inst_0123456789abcdef",
            "session_id": "lsp_sess_0123456789abcdef",
            "sequence": 0,
            "client_name": "vscode",
            "client_version": "1.0.0",
            "lsp_version": "1.0.0",
            "rule_pack_id": self.pack["pack_id"],
            "rule_pack_version": self.pack["version"],
            "corpus_snapshot": None,
            "canonical_rule_id": self.rule_id,
            "provider_rule_id": None,
            "finding_id": "finding_0001",
            "analysis_request_id": None,
            "action_id": None,
            "template_id": None,
            "outcome": None,
            "disposition": None,
            "latency_bucket": None,
            "limitations": [],
        }
        document.update(fields)
        return document

    def commit(self, document: dict[str, Any]) -> dict[str, Any]:
        """Commit a telemetry event to the corpus exactly as the ingress does."""
        result = self.service.ingest(LspTelemetryAdapter().project(document))
        self.assertEqual("accepted", result.status, result.limitations)
        return document

    def only(self, document: dict[str, Any]) -> dict[str, Any]:
        result = self.materializer.materialize([document])
        self.assertEqual(1, len(result["dispositions"]))
        disposition: dict[str, Any] = result["dispositions"][0]
        return disposition

    def assert_not_eligible(self, document: dict[str, Any], reason: str) -> None:
        disposition = self.only(document)
        self.assertEqual("not_eligible", disposition["status"])
        self.assertEqual(reason, disposition["reason"])
        self.assertIsNone(disposition["outcome_id"])
        self.assertEqual((), self.store.load())

    # -- known-good, M01 ------------------------------------------------------

    def test_matching_event_materializes_one_outcome_read_back_from_store(
        self,
    ) -> None:
        document = self.commit(self.event())
        disposition = self.only(document)
        self.assertEqual("accepted", disposition["status"])
        self.assertEqual("diagnostic_shown", disposition["outcome_class"])

        stored = self.store.load()
        self.assertEqual(1, len(stored))
        record = stored[0]
        self.assertEqual(disposition["outcome_id"], record["outcome_id"])
        self.assertEqual(self.pack["pack_id"], record["pack_id"])
        self.assertEqual(self.pack["version"], record["pack_version"])
        self.assertEqual(self.rule_id, record["canonical_rule_id"])
        self.assertEqual("LSP", record["surface"])
        self.assertEqual("2026-11-24T12:00:00Z", record["observed_at"])
        on_disk = self.store.records / f"{record['outcome_id']}.json"
        self.assertEqual(record, json.loads(on_disk.read_text(encoding="utf-8")))

    def test_explicit_false_positive_disposition_is_a_confirmed_false_positive(
        self,
    ) -> None:
        document = self.commit(
            self.event(
                event_type="false_positive_disposition",
                disposition="false_positive",
            )
        )
        disposition = self.only(document)
        self.assertEqual("accepted", disposition["status"])
        self.assertEqual("confirmed_false_positive", disposition["outcome_class"])

    def test_explicit_valid_finding_disposition_is_an_accepted_diagnostic(
        self,
    ) -> None:
        document = self.commit(
            self.event(
                event_type="false_positive_disposition",
                disposition="valid_finding",
            )
        )
        disposition = self.only(document)
        self.assertEqual("accepted", disposition["status"])
        self.assertEqual("diagnostic_accepted", disposition["outcome_class"])

    def test_a_disposition_that_is_neither_verdict_is_not_eligible(self) -> None:
        for value in ("not_actionable", "accepted_risk", "duplicate", "obsolete"):
            with self.subTest(disposition=value):
                document = self.commit(
                    self.event(
                        f"lsp_evt_{value}",
                        event_type="false_positive_disposition",
                        disposition=value,
                    )
                )
                self.assert_not_eligible(document, "disposition_not_false_positive")

    def test_a_reverted_quick_fix_is_a_quick_fix_reverted_outcome(self) -> None:
        document = self.commit(
            self.event(event_type="quick_fix_outcome", outcome="edit_reverted")
        )
        disposition = self.only(document)
        self.assertEqual("accepted", disposition["status"])
        self.assertEqual("quick_fix_reverted", disposition["outcome_class"])

    def test_a_quick_fix_outcome_with_no_outcome_class_is_not_eligible(self) -> None:
        # A resolved finding is not an acceptance, and an unknown outcome is
        # not a revert: neither is turned into a class the producer did not
        # state.
        for value in ("finding_resolved", "resolved", "finding_persisted", None):
            with self.subTest(outcome=value):
                document = self.commit(
                    self.event(
                        f"lsp_evt_qfo_{value}",
                        event_type="quick_fix_outcome",
                        outcome=value,
                    )
                )
                self.assert_not_eligible(
                    document, "quick_fix_outcome_without_an_outcome_class"
                )

    def test_an_accepted_diagnostic_reaches_the_prevention_count(self) -> None:
        shown = self.commit(self.event("lsp_evt_shown"))
        accepted = self.commit(
            self.event(
                "lsp_evt_accepted",
                event_type="false_positive_disposition",
                disposition="valid_finding",
            )
        )
        self.materializer.materialize([shown, accepted])

        rows = rule_metrics(self.store.load())

        self.assertEqual(1, len(rows))
        self.assertEqual(1, rows[0]["prevention_count"])
        self.assertEqual(1, rows[0]["detection_count"])
        self.assertEqual(1, rows[0]["accepted_diagnostic_count"])
        self.assertEqual(0.5, rows[0]["prevention_ratio"])

    def test_corpus_envelope_is_accepted_as_input(self) -> None:
        document = self.commit(self.event())
        envelope = LspTelemetryAdapter().project(document)
        self.assertEqual("accepted", self.only(envelope)["status"])

    # -- M06: idempotent replay -----------------------------------------------

    def test_replay_is_idempotent(self) -> None:
        document = self.commit(self.event())
        first = self.materializer.materialize([document])
        second = self.materializer.materialize([document, document])
        self.assertEqual(1, first["counts"]["accepted"])
        self.assertEqual(0, second["counts"]["accepted"])
        self.assertEqual(2, second["counts"]["duplicate"])
        self.assertEqual(1, len(self.store.load()))
        self.assertEqual(
            first["dispositions"][0]["outcome_id"],
            second["dispositions"][1]["outcome_id"],
        )

    def test_materialization_is_deterministic_across_stores(self) -> None:
        document = self.commit(self.event())
        self.materializer.materialize([document])
        other = OutcomeStore(self.root / "other")
        OutcomeMaterializer(
            corpus=FilesystemCorpusStore(self.corpus_root),
            catalog=PackCatalog.from_paths([self.pack_path / "defense-pack.json"]),
            store=other,
            validator=OutcomeValidator(OUTCOME_SCHEMA),
        ).materialize([document])
        self.assertEqual(self.store.load(), other.load())

    # -- M02 / known-bad: exact refusals --------------------------------------

    def test_unknown_pack_is_not_eligible(self) -> None:
        # The identity the LSP fixture sends today is not an assembled pack id.
        document = self.commit(self.event(rule_pack_id="defense-pack-2026-11-20"))
        self.assert_not_eligible(document, "unknown_pack")

    def test_pack_version_rollover_is_not_eligible(self) -> None:
        document = self.commit(self.event(rule_pack_version="0.2.0"))
        self.assert_not_eligible(document, "pack_version_mismatch")

    def test_rule_outside_the_pack_is_not_eligible(self) -> None:
        document = self.commit(self.event(canonical_rule_id="L9-CI-0001"))
        self.assert_not_eligible(document, "rule_not_in_pack")

    def test_missing_identity_is_not_eligible_and_not_invented(self) -> None:
        for field, reason in (
            ("rule_pack_id", "missing_pack_id"),
            ("rule_pack_version", "missing_pack_version"),
            ("canonical_rule_id", "missing_canonical_rule_id"),
        ):
            with self.subTest(field=field):
                document = self.commit(self.event(f"lsp_evt_{field}", **{field: None}))
                self.assert_not_eligible(document, reason)

    def test_latency_only_event_is_not_eligible(self) -> None:
        document = self.commit(
            self.event(event_type="latency_bucket", latency_bucket="lt_50ms")
        )
        self.assert_not_eligible(document, "latency_only")

    def test_dismissal_is_not_eligible(self) -> None:
        document = self.commit(self.event(event_type="diagnostic_dismissed"))
        self.assert_not_eligible(document, "dismissal_not_attributable")

    def test_dismissal_disposition_is_not_a_confirmed_false_positive(self) -> None:
        document = self.commit(
            self.event(
                event_type="false_positive_disposition",
                disposition="dismissed",
            )
        )
        self.assert_not_eligible(document, "disposition_not_false_positive")

    def test_a_resolved_finding_is_its_own_outcome_class(self) -> None:
        # The founder's decision of 2026-12-24 (ADR-INTEL-035): one separate
        # class, never a prevention or an acceptance.
        document = self.commit(
            self.event(event_type="rule_outcome", outcome="finding_resolved")
        )
        disposition = self.only(document)
        self.assertEqual("accepted", disposition["status"])
        self.assertEqual("finding_resolved", disposition["outcome_class"])
        [stored] = self.store.load()
        self.assertEqual("finding_resolved", stored["outcome_class"])
        self.assertEqual("LSP", stored["surface"])

    def test_a_rule_outcome_with_no_outcome_class_is_not_eligible(self) -> None:
        # The producer's other declared rule outcomes, and an absent one, are
        # not a resolved finding and are not turned into one.
        for value in (
            "finding_present",
            "finding_persisted",
            "finding_dismissed",
            "finding_dispositioned",
            "resolved",
            None,
        ):
            with self.subTest(outcome=value):
                document = self.commit(
                    self.event(
                        f"lsp_evt_ro_{value}",
                        event_type="rule_outcome",
                        outcome=value,
                    )
                )
                self.assert_not_eligible(
                    document, "rule_outcome_without_an_outcome_class"
                )

    def test_event_type_without_an_outcome_is_not_eligible(self) -> None:
        for event_type in ("quick_fix_offered", "quick_fix_rejected", "pack_activated"):
            with self.subTest(event_type=event_type):
                document = self.commit(
                    self.event(f"lsp_evt_{event_type}", event_type=event_type)
                )
                self.assert_not_eligible(document, "event_type_not_an_outcome")

    # -- M03: corpus commit before admission, crash, re-drive -----------------

    def test_event_not_committed_to_the_corpus_is_not_eligible(self) -> None:
        self.assert_not_eligible(self.event(), "not_in_corpus")

    def test_tampered_event_does_not_match_its_corpus_record(self) -> None:
        document = self.commit(self.event())
        tampered = dict(document, event_type="quick_fix_applied")
        self.assert_not_eligible(tampered, "not_in_corpus")

    def test_crash_before_admission_and_duplicate_redrive_leave_one_outcome(
        self,
    ) -> None:
        document = self.commit(self.event())
        # Crash inside admission: the record is written and fsynced, then the
        # ledger append dies before it is durable.
        real_fsync = os.fsync
        calls: list[int] = []

        def crash_on_ledger(descriptor: int) -> None:
            calls.append(descriptor)
            if len(calls) == 2:
                raise OSError("simulated crash before ledger append is durable")
            real_fsync(descriptor)

        with (
            unittest.mock.patch(
                "l9_debt_intelligence.effectiveness.storage.os.fsync",
                side_effect=crash_on_ledger,
            ),
            self.assertRaises(OSError),
        ):
            self.materializer.materialize([document])

        redrive = self.materializer.materialize([document, document])
        again = self.materializer.materialize([document])
        self.assertEqual(
            {"accepted": 0, "duplicate": 2, "not_eligible": 0}, redrive["counts"]
        )
        self.assertEqual(1, again["counts"]["duplicate"])
        self.assertEqual(1, len(self.store.load()))
        self.assertEqual(1, len(list(self.store.records.glob("outcome_*.json"))))

    def test_reissued_envelope_cannot_mint_a_second_outcome(self) -> None:
        # Review finding (P1): the corpus record id covers the payload hash but
        # not envelope metadata, so a re-keyed or re-timed envelope must not be
        # admitted as a distinct outcome of the same committed event.
        document = self.commit(self.event())
        envelope = LspTelemetryAdapter().project(document)
        self.assertEqual("accepted", self.only(envelope)["status"])
        for field, value in (
            ("event_id", "lsp_evt_reissued"),
            ("event_time", "2026-12-01T00:00:00Z"),
        ):
            with self.subTest(field=field):
                result = self.materializer.materialize(
                    [dict(envelope, **{field: value})]
                )
                self.assertEqual(
                    "envelope_not_canonical", result["dispositions"][0]["reason"]
                )
        self.assertEqual(1, len(self.store.load()))
        self.assertEqual(document["event_id"], self.store.load()[0]["event_id"])

    def test_corrected_record_is_not_eligible_and_replacement_is(self) -> None:
        # Review finding (P2): supersession lives in append-only correction
        # events, not on the write-once record.
        original = self.commit(self.event("lsp_evt_original"))
        replacement = self.commit(self.event("lsp_evt_replacement"))
        envelope = LspTelemetryAdapter().project(original)
        normalized = normalize_event(envelope)
        target = record_id(
            producer_id=normalized["producer_id"],
            producer_contract=normalized["producer_contract"],
            event_class=normalized["event_class"],
            snapshot_or_run_id=normalized["snapshot_or_run_id"],
            payload_hash=normalized_payload_hash(normalized),
        )
        self.service.record_correction(
            target_record_id=target,
            replacement_event_id="lsp_evt_replacement",
            reason="producer reissued the event",
            issued_at="2026-11-25T00:00:00Z",
            issuer="test",
        )
        result = self.materializer.materialize([original, replacement])
        self.assertEqual(
            ["not_eligible", "accepted"],
            [item["status"] for item in result["dispositions"]],
        )
        self.assertEqual(
            "corpus_record_superseded", result["dispositions"][0]["reason"]
        )
        self.assertEqual(1, len(self.store.load()))

    # -- M04: privacy boundary -------------------------------------------------

    def test_outcome_carries_no_payload_or_raw_identity(self) -> None:
        document = self.commit(self.event())
        self.only(document)
        record = self.store.load()[0]
        self.assertLessEqual(set(record), OUTCOME_FIELDS)
        serialized = json.dumps(record)
        for raw in (
            document["installation_id"],
            document["session_id"],
            "vscode",
        ):
            self.assertNotIn(raw, serialized)
        self.assertIsNone(record["repository_pseudonym"])
        self.assertIsNone(record["latency_ms"])

    def test_non_opaque_finding_id_is_withheld(self) -> None:
        document = self.commit(self.event(finding_id="finding for app.py line 3"))
        self.assertEqual("accepted", self.only(document)["status"])
        record = self.store.load()[0]
        self.assertIsNone(record["finding_id"])
        self.assertIn(
            "finding_id withheld: not an opaque identifier", record["limitations"]
        )

    def test_nested_secret_is_never_admitted(self) -> None:
        # Assembled at runtime so no credential-shaped literal is committed;
        # the value still matches the corpus redaction bearer pattern.
        credential = " ".join(("Bearer", "z" * 26))
        document = self.event(context={"authorization": credential})
        result = self.service.ingest(LspTelemetryAdapter().project(document))
        self.assertEqual("quarantined", result.status)
        self.assert_not_eligible(document, "not_in_corpus")

    # -- M06: unattributable producers -----------------------------------------

    def test_other_producer_is_refused_as_unattributable(self) -> None:
        envelope = self.historical[0]
        self.service.ingest(envelope)
        self.assert_not_eligible(envelope, "producer_not_attributable")

    def test_unsupported_document_is_not_eligible(self) -> None:
        self.assert_not_eligible(
            {"schema_version": "l9.editor-outcome-event/v1", "event_id": "x1"},
            "unsupported_document",
        )

    # -- catalog identity -------------------------------------------------------

    def test_catalog_pack_id_recomputes_from_assembled_identity(self) -> None:
        self.assertEqual(self.pack["pack_id"], pack_identity_id(self.pack))

    def test_catalog_refuses_a_pack_whose_identity_was_altered(self) -> None:
        tampered = dict(self.pack, version="9.9.9")
        path = self.root / "defense-pack.json"
        path.write_text(json.dumps(tampered), encoding="utf-8")
        with self.assertRaises(PackCatalogError):
            PackCatalog.from_paths([path])

    # -- CLI ----------------------------------------------------------------------

    def test_cli_materializes_ndjson_and_reports_dispositions(self) -> None:
        good = self.commit(self.event())
        bad = self.commit(self.event("lsp_evt_0002", event_type="latency_bucket"))
        events = self.root / "events.ndjson"
        events.write_text(
            "\n".join(json.dumps(item) for item in (good, bad)) + "\n",
            encoding="utf-8",
        )
        arguments = [
            "materialize-outcomes",
            str(events),
            "--corpus-root",
            str(self.corpus_root),
            "--store-root",
            str(self.root / "outcomes"),
            "--pack",
            str(self.pack_path),
        ]
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(0, main(arguments))
        document = json.loads(stdout.getvalue())
        self.assertEqual(
            {"accepted": 1, "duplicate": 0, "not_eligible": 1}, document["counts"]
        )
        self.assertEqual({"latency_only": 1}, document["not_eligible_reasons"])
        self.assertEqual(1, len(self.store.load()))


if __name__ == "__main__":
    unittest.main()
