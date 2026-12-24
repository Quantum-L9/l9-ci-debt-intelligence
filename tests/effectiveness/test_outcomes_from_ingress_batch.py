"""`materialize-outcomes` against events as production delivers them.

The LSP flushes its spool to the feedback ingress as one NDJSON batch of
`l9.telemetry-event/v1` documents, with the identifier shapes its own schema
requires (`event_<64 hex>`, `installation_<64 hex>`, `fn_semgrep_<64 hex>`).
The corpus keeps a content hash only, so the command is given that same batch
again. This drives that exact path through the ingress handler and the CLI.

It also pins what the command does with the LSP's `rule_outcome` /
`finding_resolved` event: it becomes the one `finding_resolved` outcome class
(ADR-INTEL-035, founder decision of 2026-12-24), and the report built from the
store counts it as a resolved finding and as nothing else.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

from l9_debt_intelligence.cli import main
from l9_debt_intelligence.effectiveness.builder import build_effectiveness_report
from l9_debt_intelligence.effectiveness.storage import OutcomeStore
from l9_debt_intelligence.ingestion.http_ingress import (
    DEFAULT_PATH,
    FeedbackIngress,
)
from l9_debt_intelligence.ingestion.resolver_feedback import ResolverFeedbackAdapter
from tests.effectiveness.test_outcomes import _build_pack, _service

TOKEN = "t" * 40


class MaterializeFromIngressBatchTests(unittest.TestCase):
    workspace: tempfile.TemporaryDirectory[str]
    pack_path: Path
    pack: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.workspace = tempfile.TemporaryDirectory()
        cls.pack_path, _ = _build_pack(Path(cls.workspace.name))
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
        self.store_root = self.root / "outcomes"
        self.events_path = self.root / "lsp-events.ndjson"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def event(self, number: int, **fields: Any) -> dict[str, Any]:
        document: dict[str, Any] = {
            "schema_version": "l9.telemetry-event/v1",
            "event_id": "event_" + f"{number:064x}",
            "event_type": "diagnostic_shown",
            "occurred_at": "2026-12-24T12:00:00Z",
            "installation_id": "installation_" + "a" * 64,
            "session_id": "session_" + "b" * 64,
            "sequence": number,
            "client_name": "l9-ci-debt-lsp",
            "client_version": "1.3.1",
            "lsp_version": "1.3.1",
            "rule_pack_id": self.pack["pack_id"],
            "rule_pack_version": self.pack["version"],
            "corpus_snapshot": self.pack["corpus_snapshot"],
            "canonical_rule_id": self.pack["rules"][0]["canonical_rule_id"],
            "provider_rule_id": "l9.python.broad-except",
            "finding_id": "fn_semgrep_" + "c" * 64,
            "analysis_request_id": "request_" + "d" * 64,
            "action_id": None,
            "template_id": None,
            "outcome": None,
            "disposition": None,
            "latency_bucket": None,
            "limitations": [],
        }
        document.update(fields)
        return document

    def deliver(self, events: list[dict[str, Any]]) -> None:
        """Post one NDJSON batch to the ingress and keep the delivered bytes."""
        body = "\n".join(json.dumps(event, sort_keys=True) for event in events)
        ingress = FeedbackIngress(
            service=_service(self.corpus_root),
            adapter=ResolverFeedbackAdapter(),
            bearer_token=TOKEN,
        )
        response = ingress.handle(
            method="POST",
            path=DEFAULT_PATH,
            headers={
                "Authorization": f"Bearer {TOKEN}",
                "Content-Type": "application/x-ndjson",
            },
            body=body.encode("utf-8"),
        )
        self.assertEqual(201, response.status, response.document)
        self.assertEqual(len(events), response.document["accepted"])
        self.events_path.write_text(body + "\n", encoding="utf-8")

    def materialize(self) -> dict[str, Any]:
        output = self.root / "materialization.json"
        with redirect_stdout(io.StringIO()):
            code = main(
                [
                    "materialize-outcomes",
                    str(self.events_path),
                    "--corpus-root",
                    str(self.corpus_root),
                    "--store-root",
                    str(self.store_root),
                    "--pack",
                    str(self.pack_path),
                    "--output",
                    str(output),
                ]
            )
        self.assertEqual(0, code)
        document: dict[str, Any] = json.loads(output.read_text(encoding="utf-8"))
        return document

    def test_a_delivered_batch_materializes_and_replays_as_duplicates(self) -> None:
        self.deliver(
            [
                self.event(1),
                self.event(
                    2,
                    event_type="false_positive_disposition",
                    disposition="valid_finding",
                    outcome="finding_dispositioned",
                ),
                self.event(
                    3,
                    event_type="latency_bucket",
                    canonical_rule_id=None,
                    provider_rule_id=None,
                    finding_id=None,
                    latency_bucket="lt_25ms",
                ),
            ]
        )

        first = self.materialize()
        self.assertEqual(
            {"accepted": 2, "duplicate": 0, "not_eligible": 1}, first["counts"]
        )
        self.assertEqual({"latency_only": 1}, first["not_eligible_reasons"])
        self.assertEqual(
            ["diagnostic_shown", "diagnostic_accepted", None],
            [item["outcome_class"] for item in first["dispositions"]],
        )
        stored = OutcomeStore(self.store_root).load()
        self.assertEqual(2, len(stored))
        self.assertEqual(
            {"fn_semgrep_" + "c" * 64}, {record["finding_id"] for record in stored}
        )

        # The nightly job re-presents every delivered event; nothing doubles.
        second = self.materialize()
        self.assertEqual(
            {"accepted": 0, "duplicate": 2, "not_eligible": 1}, second["counts"]
        )
        self.assertEqual(2, len(OutcomeStore(self.store_root).load()))

    def test_a_resolved_finding_is_counted_as_resolved_and_nothing_else(self) -> None:
        self.deliver(
            [
                self.event(1, event_type="rule_outcome", outcome="finding_resolved"),
                # The server knows a finding of the rule was resolved, not which.
                self.event(
                    2,
                    event_type="rule_outcome",
                    outcome="finding_resolved",
                    finding_id=None,
                    analysis_request_id=None,
                ),
                self.event(3, event_type="rule_outcome", outcome="finding_persisted"),
            ]
        )
        result = self.materialize()
        self.assertEqual(
            {"accepted": 2, "duplicate": 0, "not_eligible": 1}, result["counts"]
        )
        self.assertEqual(
            {"rule_outcome_without_an_outcome_class": 1},
            result["not_eligible_reasons"],
        )
        self.assertEqual(
            ["finding_resolved", "finding_resolved", None],
            [item["outcome_class"] for item in result["dispositions"]],
        )
        stored = OutcomeStore(self.store_root).load()
        self.assertEqual(
            ["finding_resolved", "finding_resolved"],
            [record["outcome_class"] for record in stored],
        )

        built = build_effectiveness_report(
            store_root=self.store_root,
            defense_pack_path=self.pack_path / "defense-pack.json",
            reports_root=self.root / "reports",
        )
        report = json.loads(Path(built["report_path"]).read_text(encoding="utf-8"))
        [row] = report["rule_metrics"]
        self.assertEqual(2, row["resolved_finding_count"])
        self.assertEqual(2, report["pack_metrics"]["resolved_finding_count"])
        for field, value in row.items():
            if field in ("canonical_rule_id", "resolved_finding_count"):
                continue
            with self.subTest(field=field):
                self.assertIn(value, (0, None))
        self.assertEqual(0, report["observation_count"])
        self.assertEqual(0, report["pack_metrics"]["evaluation_count"])
        self.assertEqual(0, report["pack_metrics"]["observed_rule_count"])
        self.assertIsNone(report["pack_metrics"]["prevention_ratio"])
        self.assertEqual(
            ["pack"], [item["scope"] for item in report["recommendations"]]
        )
        self.assertEqual("insufficient_evidence", report["recommendations"][0]["state"])

        # The nightly job re-presents every delivered event; nothing doubles.
        again = self.materialize()
        self.assertEqual(
            {"accepted": 0, "duplicate": 2, "not_eligible": 1}, again["counts"]
        )

    def test_a_night_with_no_delivered_events_writes_nothing(self) -> None:
        _service(self.corpus_root).store.initialize()
        self.events_path.write_text("", encoding="utf-8")
        result = self.materialize()
        self.assertEqual(
            {"accepted": 0, "duplicate": 0, "not_eligible": 0}, result["counts"]
        )
        self.assertEqual([], result["dispositions"])


if __name__ == "__main__":
    unittest.main()
