"""OutcomeStore records are what the effectiveness report measures.

`build_effectiveness_report` is the only consumer of the OutcomeStore, and no
test exercised it end to end: from validated outcome events, through the
store, to the rule and pack metrics in the written report. This pins that seam,
including that outcomes for another pack never leak into a pack's report.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from l9_debt_intelligence.effectiveness.builder import build_effectiveness_report
from l9_debt_intelligence.effectiveness.storage import OutcomeStore
from l9_debt_intelligence.effectiveness.validation import OutcomeValidator

ROOT = Path(__file__).resolve().parents[2]
PACK = "pack_" + "a" * 64
OTHER_PACK = "pack_" + "b" * 64
RULE = "l9.debt.example-rule"


def _event(index: int, outcome_class: str, *, pack: str = PACK) -> dict[str, Any]:
    event = json.loads(
        (ROOT / "tests/fixtures/effectiveness/lsp-outcome.json").read_text(
            encoding="utf-8"
        )
    )
    event["event_id"] = f"lsp-observation-{index}"
    event["observation_scope"] = f"document-session-{index}"
    event["outcome_class"] = outcome_class
    event["pack_id"] = pack
    event["latency_ms"] = 10 * index
    return event


class OutcomeStoreFeedsReportTests(unittest.TestCase):
    def test_store_records_drive_rule_and_pack_metrics(self) -> None:
        validator = OutcomeValidator(
            ROOT / "schemas/intelligence/effectiveness-outcome.schema.json"
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = OutcomeStore(root / "outcomes")
            events = [
                _event(1, "diagnostic_accepted"),
                _event(2, "diagnostic_dismissed"),
                _event(3, "confirmed_false_positive"),
                _event(4, "rule_not_evaluated"),
                _event(5, "diagnostic_accepted", pack=OTHER_PACK),
            ]
            for event in events:
                self.assertEqual(
                    "accepted", store.ingest(validator.validate(event))["status"]
                )
            pack_path = root / "pack.json"
            pack_path.write_text(
                json.dumps(
                    {
                        "schema_version": "l9.debt-defense/v1",
                        "pack_id": PACK,
                        "version": "1.0.0",
                        "rules": [{"canonical_rule_id": RULE}],
                    }
                ),
                encoding="utf-8",
            )

            result = build_effectiveness_report(
                store_root=root / "outcomes",
                defense_pack_path=pack_path,
                reports_root=root / "reports",
            )

            self.assertEqual(4, result["observation_count"])
            report = json.loads(Path(result["report_path"]).read_text("utf-8"))
            self.assertEqual(PACK, report["pack_id"])
            [row] = report["rule_metrics"]
            self.assertEqual(RULE, row["canonical_rule_id"])
            self.assertEqual(4, row["evaluation_count"])
            self.assertEqual(1, row["unknown_outcome_count"])
            self.assertEqual(1, row["accepted_diagnostic_count"])
            self.assertEqual(1, row["dismissed_diagnostic_count"])
            self.assertEqual(1, row["false_positive_count"])
            self.assertAlmostEqual(1 / 3, row["false_positive_ratio"])
            self.assertEqual(40, row["p95_latency_ms"])
            self.assertEqual([], report["limitations"])

    def test_empty_store_is_reported_not_invented(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pack_path = root / "pack.json"
            pack_path.write_text(
                json.dumps(
                    {
                        "schema_version": "l9.debt-defense/v1",
                        "pack_id": PACK,
                        "version": "1.0.0",
                        "rules": [{"canonical_rule_id": RULE}],
                    }
                ),
                encoding="utf-8",
            )
            result = build_effectiveness_report(
                store_root=root / "outcomes",
                defense_pack_path=pack_path,
                reports_root=root / "reports",
            )
            report = json.loads(Path(result["report_path"]).read_text("utf-8"))
            self.assertEqual([], report["rule_metrics"])
            self.assertIn(
                "no effectiveness outcomes were available", report["limitations"]
            )


if __name__ == "__main__":
    unittest.main()
