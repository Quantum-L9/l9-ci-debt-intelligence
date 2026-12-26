"""The ingress materializes Outcomes while it holds the delivered document.

The corpus keeps a content hash of an LSP event and the LSP deletes its copy
once a batch is acknowledged, so no later job can be given the document again
(ADR-INTEL-036). These tests drive the ingress as `serve-feedback-ingress`
builds it: a real corpus, a real OutcomeStore, and a pack catalog holding a
pack assembled by the real pipeline.
"""

from __future__ import annotations

import io
import json
import shutil
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stderr
from pathlib import Path
from typing import Any

from l9_debt_intelligence.cli import _outcome_sink, build_parser, main
from l9_debt_intelligence.effectiveness.builder import build_effectiveness_report
from l9_debt_intelligence.effectiveness.storage import OutcomeStore
from l9_debt_intelligence.ingestion.http_ingress import (
    DEFAULT_PATH,
    FeedbackIngress,
    IngressResponse,
)
from l9_debt_intelligence.ingestion.resolver_feedback import ResolverFeedbackAdapter
from l9_debt_intelligence.ingestion.verify import verify_store
from tests.effectiveness.test_outcomes import _build_pack, _service

TOKEN = "t" * 40


class OutcomesAtIngressTests(unittest.TestCase):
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
        root = Path(self._tmp.name)
        self.corpus_root = root / "corpus"
        self.outcomes_root = root / "outcomes"
        self.catalog_root = root / "packs"
        self.reports_root = root / "reports"
        self.publish(self.catalog_root / "defense-v0.1.0")
        self.stderr = io.StringIO()
        arguments = build_parser().parse_args(
            [
                "serve-feedback-ingress",
                "--storage-root",
                str(self.corpus_root),
                "--outcomes-root",
                str(self.outcomes_root),
                "--pack-catalog",
                str(self.catalog_root),
            ]
        )
        self.ingress = self.build(_outcome_sink(arguments))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def publish(self, destination: Path) -> None:
        destination.mkdir(parents=True)
        shutil.copy(self.pack_path / "defense-pack.json", destination)

    def build(self, sink: Any) -> FeedbackIngress:
        return FeedbackIngress(
            service=_service(self.corpus_root),
            adapter=ResolverFeedbackAdapter(),
            bearer_token=TOKEN,
            outcome_sink=sink,
        )

    def event(self, number: int, **fields: Any) -> dict[str, Any]:
        document: dict[str, Any] = {
            "schema_version": "l9.telemetry-event/v1",
            "event_id": "event_" + f"{number:064x}",
            "event_type": "diagnostic_shown",
            "occurred_at": "2026-12-25T12:00:00Z",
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

    def post(
        self,
        events: list[dict[str, Any]],
        *,
        ingress: FeedbackIngress | None = None,
        batch: bool = True,
    ) -> IngressResponse:
        body = "\n".join(json.dumps(event, sort_keys=True) for event in events)
        content_type = "application/x-ndjson" if batch else "application/json"
        with redirect_stderr(self.stderr):
            return (ingress or self.ingress).handle(
                method="POST",
                path=DEFAULT_PATH,
                headers={
                    "Authorization": f"Bearer {TOKEN}",
                    "Content-Type": content_type,
                },
                body=body.encode("utf-8"),
            )

    def stored_classes(self) -> list[str]:
        return sorted(
            str(record["outcome_class"])
            for record in OutcomeStore(self.outcomes_root).load()
        )

    def test_a_batch_becomes_outcomes_in_the_same_request(self) -> None:
        response = self.post(
            [
                self.event(1),
                self.event(2, event_type="rule_outcome", outcome="finding_resolved"),
                self.event(3, event_type="diagnostic_dismissed"),
            ]
        )
        self.assertEqual(201, response.status, response.document)
        self.assertEqual(3, response.document["accepted"])
        outcomes = response.document["outcomes"]
        self.assertEqual(
            {"accepted": 2, "duplicate": 0, "not_eligible": 1}, outcomes["counts"]
        )
        self.assertEqual(
            {"dismissal_not_attributable": 1}, outcomes["not_eligible_reasons"]
        )
        self.assertEqual(
            ["diagnostic_shown", "finding_resolved"], self.stored_classes()
        )

        built = build_effectiveness_report(
            store_root=self.outcomes_root,
            defense_pack_path=self.catalog_root
            / "defense-v0.1.0"
            / "defense-pack.json",
            reports_root=self.reports_root,
        )
        report = json.loads(Path(built["report_path"]).read_text(encoding="utf-8"))
        self.assertEqual(1, report["observation_count"])
        self.assertEqual(1, report["pack_metrics"]["resolved_finding_count"])
        # A warning that was shown and corrected is no verdict on the finding.
        self.assertIsNone(report["pack_metrics"]["false_positive_ratio"])
        [row] = report["rule_metrics"]
        for field in ("prevention_count", "accepted_diagnostic_count"):
            self.assertEqual(0, row[field])

    def test_the_journal_line_and_the_response_carry_no_event(self) -> None:
        response = self.post([self.event(1)])
        line = self.stderr.getvalue()
        self.assertEqual(1, line.count("\n"))
        self.assertEqual(response.document["outcomes"], json.loads(line))
        for private in ("event_0", "installation_", "session_", "fn_semgrep_"):
            self.assertNotIn(private, line)

    def test_a_replayed_batch_doubles_nothing(self) -> None:
        self.post([self.event(1)])
        again = self.post([self.event(1)])
        self.assertEqual(200, again.status)
        self.assertEqual(
            {"accepted": 0, "duplicate": 1, "not_eligible": 0},
            again.document["outcomes"]["counts"],
        )
        self.assertEqual(["diagnostic_shown"], self.stored_classes())

    def test_a_single_document_is_materialized_too(self) -> None:
        response = self.post([self.event(1)], batch=False)
        self.assertEqual(201, response.status)
        # `l9.ingestion-result/v1` admits no extra key, so counts go to stderr.
        self.assertNotIn("outcomes", response.document)
        self.assertEqual(["diagnostic_shown"], self.stored_classes())

    def test_events_the_corpus_refused_are_never_materialized(self) -> None:
        response = self.post([self.event(1), self.event(2, schema_version="other/v1")])
        self.assertEqual(422, response.status)
        self.assertEqual("partial", response.document["status"])
        self.assertEqual(
            {"accepted": 1, "duplicate": 0, "not_eligible": 0},
            response.document["outcomes"]["counts"],
        )
        self.assertEqual(["diagnostic_shown"], self.stored_classes())

    def test_an_unknown_pack_is_refused_with_its_reason(self) -> None:
        response = self.post([self.event(1, rule_pack_id="pack_" + "0" * 64)])
        self.assertEqual(201, response.status)
        self.assertEqual(
            {"unknown_pack": 1}, response.document["outcomes"]["not_eligible_reasons"]
        )
        self.assertEqual([], self.stored_classes())

    def test_an_unusable_catalog_keeps_the_batch_with_the_producer(self) -> None:
        broken = self.catalog_root / "defense-v9.9.9"
        for name, prepare in (
            ("no document", lambda: broken.mkdir()),
            (
                "not a pack",
                lambda: (broken / "defense-pack.json").write_text("{}", "utf-8"),
            ),
            (
                "not UTF-8",
                lambda: (broken / "defense-pack.json").write_bytes(b"\xff\xfe"),
            ),
        ):
            with self.subTest(name=name):
                prepare()
                response = self.post([self.event(1)])
                self.assertEqual(503, response.status)
                self.assertEqual([], self.stored_classes())

        # The producer retries the same batch once the catalog is repaired: the
        # corpus already holds the event, and its outcome is written now.
        shutil.rmtree(broken)
        response = self.post([self.event(1)])
        self.assertEqual(200, response.status)
        self.assertEqual("duplicate", response.document["status"])
        self.assertEqual(1, response.document["outcomes"]["counts"]["accepted"])
        self.assertEqual(["diagnostic_shown"], self.stored_classes())

    def test_a_store_that_cannot_be_written_answers_503(self) -> None:
        with unittest.mock.patch.object(
            OutcomeStore, "ingest", side_effect=OSError("full")
        ):
            for batch in (True, False):
                with self.subTest(batch=batch):
                    response = self.post([self.event(1)], batch=batch)
                    self.assertEqual(503, response.status)
        self.assertEqual(200, self.post([self.event(1)]).status)
        self.assertEqual(["diagnostic_shown"], self.stored_classes())

    def test_the_outcome_failure_outranks_a_rejected_line(self) -> None:
        # A 422 dead-letters the whole batch, so its good events would be lost.
        shutil.rmtree(self.catalog_root)
        response = self.post([self.event(1), self.event(2, schema_version="other/v1")])
        self.assertEqual(503, response.status)

    def test_a_pack_added_to_the_catalog_counts_from_the_next_batch(self) -> None:
        shutil.rmtree(self.catalog_root / "defense-v0.1.0")
        first = self.post([self.event(1)])
        self.assertEqual(0, first.document["outcomes"]["catalog_pack_count"])
        self.publish(self.catalog_root / "defense-v0.1.0")
        second = self.post([self.event(2)])
        self.assertEqual(1, second.document["outcomes"]["counts"]["accepted"])

    def test_an_identity_collision_refuses_one_event_not_the_batch(self) -> None:
        self.post([self.event(1)])
        [record] = (self.outcomes_root / "records").glob("outcome_*.json")
        record.write_text('{"other": "content"}\n', encoding="utf-8")
        response = self.post([self.event(1), self.event(2)])
        self.assertEqual(201, response.status)
        self.assertEqual(
            {"outcome_identity_collision": 1},
            response.document["outcomes"]["not_eligible_reasons"],
        )
        self.assertEqual(1, response.document["outcomes"]["counts"]["accepted"])

    def test_without_the_roots_the_ingress_answers_as_before(self) -> None:
        arguments = build_parser().parse_args(
            ["serve-feedback-ingress", "--storage-root", str(self.corpus_root)]
        )
        self.assertIsNone(_outcome_sink(arguments))
        response = self.post([self.event(1)], ingress=self.build(None))
        self.assertEqual(201, response.status)
        self.assertNotIn("outcomes", response.document)
        self.assertFalse(self.outcomes_root.exists())

    def test_one_root_without_the_other_is_refused(self) -> None:
        for flag, value in (
            ("--outcomes-root", self.outcomes_root),
            ("--pack-catalog", self.catalog_root),
        ):
            with (
                self.subTest(flag=flag),
                unittest.mock.patch.dict(
                    "os.environ", {"L9_INTELLIGENCE_INGRESS_TOKEN": TOKEN}
                ),
                redirect_stderr(io.StringIO()) as stderr,
            ):
                code = main(
                    [
                        "serve-feedback-ingress",
                        "--storage-root",
                        str(self.corpus_root),
                        flag,
                        str(value),
                    ]
                )
                self.assertNotEqual(0, code)
                self.assertIn("given together", stderr.getvalue())

    def test_the_corpus_is_the_same_with_and_without_outcomes(self) -> None:
        events = [self.event(1), self.event(2)]
        self.post(events)
        with_outcomes = verify_store(self.corpus_root)
        names = sorted(p.name for p in self.corpus_root.rglob("*") if p.is_file())
        shutil.rmtree(self.corpus_root)
        self.post(events, ingress=self.build(None))
        self.assertEqual(with_outcomes, verify_store(self.corpus_root))
        self.assertEqual(
            names,
            sorted(p.name for p in self.corpus_root.rglob("*") if p.is_file()),
        )


if __name__ == "__main__":
    unittest.main()
