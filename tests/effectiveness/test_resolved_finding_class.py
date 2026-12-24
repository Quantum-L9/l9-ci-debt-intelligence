"""A resolved finding is one outcome class of its own, and only that.

Founder decision of 2026-12-24 (ADR-INTEL-035): "Counting corrections: yes. Add
one separate outcome class for a resolved finding. Never count it as prevented
or accepted."

Every test here would fail if a `finding_resolved` outcome reached any count,
ratio, denominator, percentile, sample size, coverage figure, recommendation
or drift state other than `resolved_finding_count`.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

from l9_debt_intelligence.effectiveness import metrics as metrics_module
from l9_debt_intelligence.effectiveness.builder import build_effectiveness_report
from l9_debt_intelligence.effectiveness.drift import compare_reports
from l9_debt_intelligence.effectiveness.errors import OutcomeValidationError
from l9_debt_intelligence.effectiveness.metrics import pack_metrics, rule_metrics
from l9_debt_intelligence.effectiveness.models import RESOLVED_FINDING_OUTCOME
from l9_debt_intelligence.effectiveness.recommendations import (
    MINIMUM_PACK_SAMPLE,
    MINIMUM_RULE_SAMPLE,
)
from l9_debt_intelligence.effectiveness.storage import OutcomeStore
from l9_debt_intelligence.effectiveness.validation import (
    SURFACE_OUTCOMES,
    OutcomeValidator,
)

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "schemas/intelligence/effectiveness-outcome.schema.json"
CONTRACT = ROOT / ".l9/effectiveness-contract.yaml"
FIXTURE = ROOT / "tests/fixtures/effectiveness/lsp-outcome.json"
PACK = "pack_" + "a" * 64
RULE = "l9.debt.example-rule"
OTHER_RULE = "l9.debt.other-rule"
RESOLVED = "finding_resolved"
RESOLVED_COUNT = "resolved_finding_count"

#: `l9.effectiveness-outcome/v1` as it stood before the resolved-finding class.
CLASSES_BEFORE = (
    "prevented_before_merge",
    "detected_in_CI",
    "escaped_detection",
    "diagnostic_shown",
    "diagnostic_accepted",
    "diagnostic_dismissed",
    "confirmed_false_positive",
    "quick_fix_applied",
    "quick_fix_reverted",
    "repair_succeeded",
    "repair_failed",
    "repair_partial",
    "repair_rolled_back",
    "rule_not_evaluated",
    "evaluation_incomplete",
    "outcome_unknown",
)


def schema_classes() -> list[str]:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    classes: list[str] = schema["properties"]["outcome_class"]["enum"]
    return classes


def outcome(
    outcome_class: str,
    *,
    rule: str = RULE,
    latency: int | None = None,
) -> dict[str, Any]:
    return {
        "canonical_rule_id": rule,
        "outcome_class": outcome_class,
        "latency_ms": latency,
    }


def one_of_every_other_class() -> list[dict[str, Any]]:
    return [
        outcome(value, latency=10 * (index + 1))
        for index, value in enumerate(CLASSES_BEFORE)
    ]


def without_resolved_count(document: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in document.items() if key != RESOLVED_COUNT}


class ResolvedFindingContractTests(unittest.TestCase):
    def test_the_constant_is_the_class_the_producer_names(self) -> None:
        self.assertEqual(RESOLVED, RESOLVED_FINDING_OUTCOME)

    def test_exactly_one_class_was_added_to_the_schema(self) -> None:
        classes = schema_classes()
        self.assertEqual(len(classes), len(set(classes)))
        self.assertEqual(set(CLASSES_BEFORE) | {RESOLVED}, set(classes))
        self.assertEqual(len(CLASSES_BEFORE) + 1, len(classes))

    def test_the_class_is_an_LSP_class_only(self) -> None:
        self.assertIn(RESOLVED, SURFACE_OUTCOMES["LSP"])
        self.assertNotIn(RESOLVED, SURFACE_OUTCOMES["CI"])
        self.assertNotIn(RESOLVED, SURFACE_OUTCOMES["repair"])
        contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
        self.assertIn(RESOLVED, contract["outcome_classes"]["LSP"])
        self.assertNotIn(RESOLVED, contract["outcome_classes"]["CI"])
        self.assertNotIn(RESOLVED, contract["outcome_classes"]["repair"])

    def test_code_and_contract_name_the_same_classes_per_surface(self) -> None:
        contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
        for surface, classes in SURFACE_OUTCOMES.items():
            with self.subTest(surface=surface):
                self.assertEqual(classes, set(contract["outcome_classes"][surface]))

    def test_the_contract_names_the_count_and_what_it_is_not(self) -> None:
        contract = yaml.safe_load(CONTRACT.read_text(encoding="utf-8"))
        measurement = contract["measurement"]
        self.assertIn(RESOLVED_COUNT, measurement["rule_metrics"])
        self.assertIn(RESOLVED_COUNT, measurement["pack_metrics"])
        resolved = measurement["resolved_finding"]
        self.assertEqual(RESOLVED, resolved["outcome_class"])
        self.assertEqual([RESOLVED_COUNT], resolved["counted_in"])
        for name in ("prevention_count", "accepted_diagnostic_count"):
            with self.subTest(name=name):
                self.assertIn(name, resolved["never_counted_in"])

    def test_validator_accepts_it_on_LSP_and_refuses_it_elsewhere(self) -> None:
        validator = OutcomeValidator(SCHEMA)
        event = json.loads(FIXTURE.read_text(encoding="utf-8"))
        event["outcome_class"] = RESOLVED
        self.assertEqual(RESOLVED, validator.validate(event).outcome_class)
        for surface in ("CI", "repair"):
            with self.subTest(surface=surface):
                other = dict(event, surface=surface)
                with self.assertRaises(OutcomeValidationError):
                    validator.validate(other)


class ResolvedFindingMetricTests(unittest.TestCase):
    def test_no_other_class_set_contains_it(self) -> None:
        checked = 0
        for name, value in vars(metrics_module).items():
            if name == "RESOLVED_FINDING_OUTCOMES":
                continue
            if isinstance(value, (set, frozenset)):
                checked += 1
                with self.subTest(name=name):
                    self.assertNotIn(RESOLVED, value)
        # unknown, prevention, detection, escape, false positive, repair x2
        self.assertEqual(7, checked)
        self.assertEqual(
            frozenset({RESOLVED}), metrics_module.RESOLVED_FINDING_OUTCOMES
        )

    def test_resolved_only_is_zero_everywhere_else(self) -> None:
        [row] = rule_metrics([outcome(RESOLVED, latency=5000) for _ in range(50)])
        self.assertEqual(50, row[RESOLVED_COUNT])
        for field, value in without_resolved_count(row).items():
            if field == "canonical_rule_id":
                continue
            with self.subTest(field=field):
                if field.endswith("_count"):
                    self.assertEqual(0, value)
                else:
                    self.assertIsNone(value)
        pack = pack_metrics(rows=[row], active_rule_count=1)
        self.assertEqual(50, pack[RESOLVED_COUNT])
        self.assertEqual(0, pack["evaluation_count"])
        self.assertEqual(0, pack["observed_rule_count"])
        self.assertEqual(0.0, pack["coverage_ratio"])
        for field in (
            "prevention_ratio",
            "escape_ratio",
            "false_positive_ratio",
            "unknown_ratio",
            "p95_latency_ms",
        ):
            with self.subTest(field=field):
                self.assertIsNone(pack[field])

    def test_it_is_never_a_prevention_or_an_acceptance(self) -> None:
        [row] = rule_metrics(
            [
                outcome("diagnostic_shown"),
                outcome("diagnostic_shown"),
                outcome("diagnostic_shown"),
                outcome(RESOLVED),
                outcome(RESOLVED),
                outcome(RESOLVED),
            ]
        )
        self.assertEqual(3, row[RESOLVED_COUNT])
        self.assertEqual(0, row["prevention_count"])
        self.assertEqual(0, row["accepted_diagnostic_count"])
        self.assertEqual(0.0, row["prevention_ratio"])
        self.assertEqual(3, row["detection_count"])
        self.assertEqual(3, row["evaluation_count"])
        self.assertEqual(3, row["known_outcome_count"])
        self.assertEqual(0, row["unknown_outcome_count"])

    def test_adding_resolved_findings_changes_no_other_rule_metric(self) -> None:
        base = one_of_every_other_class()
        [before] = rule_metrics(base)
        self.assertEqual(0, before[RESOLVED_COUNT])
        for added in (1, 7, 500):
            with self.subTest(added=added):
                extra = [outcome(RESOLVED, latency=10**9) for _ in range(added)]
                [after] = rule_metrics([*extra, *base, *extra])
                self.assertEqual(2 * added, after[RESOLVED_COUNT])
                self.assertEqual(
                    without_resolved_count(before), without_resolved_count(after)
                )

    def test_adding_resolved_findings_changes_no_other_pack_metric(self) -> None:
        base = one_of_every_other_class()
        before = pack_metrics(rows=rule_metrics(base), active_rule_count=3)
        extra = [
            *(outcome(RESOLVED, latency=10**9) for _ in range(40)),
            # A rule seen only through resolved findings is not coverage.
            *(outcome(RESOLVED, rule=OTHER_RULE) for _ in range(40)),
        ]
        rows = rule_metrics([*base, *extra])
        self.assertEqual([RULE, OTHER_RULE], [row["canonical_rule_id"] for row in rows])
        after = pack_metrics(rows=rows, active_rule_count=3)
        self.assertEqual(0, before[RESOLVED_COUNT])
        self.assertEqual(80, after[RESOLVED_COUNT])
        self.assertEqual(without_resolved_count(before), without_resolved_count(after))

    def test_every_count_is_accounted_for_by_a_class_other_than_resolved(self) -> None:
        """Each count field moves for some other class and never for resolved."""
        empty = rule_metrics([outcome(RESOLVED)])[0]
        moved: set[str] = set()
        for value in CLASSES_BEFORE:
            row = rule_metrics([outcome(value), outcome(RESOLVED)])[0]
            self.assertEqual(1, row[RESOLVED_COUNT])
            self.assertEqual(1, row["evaluation_count"])
            moved |= {
                field
                for field in row
                if field.endswith("_count") and row[field] != empty[field]
            }
        counts = {field for field in empty if field.endswith("_count")}
        self.assertEqual(counts - {RESOLVED_COUNT}, moved)


class ResolvedFindingReportTests(unittest.TestCase):
    """Recommendations, sample gates and drift do not see the class."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.pack_path = self.root / "pack.json"
        self.pack_path.write_text(
            json.dumps(
                {
                    "schema_version": "l9.debt-defense/v1",
                    "pack_id": PACK,
                    "version": "1.0.0",
                    "rules": [
                        {"canonical_rule_id": RULE},
                        {"canonical_rule_id": OTHER_RULE},
                    ],
                }
            ),
            encoding="utf-8",
        )
        self._next = 0

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def event(self, outcome_class: str, *, rule: str = RULE) -> dict[str, Any]:
        self._next += 1
        event: dict[str, Any] = json.loads(FIXTURE.read_text(encoding="utf-8"))
        event["event_id"] = f"lsp-observation-{self._next}"
        event["observation_scope"] = f"document-session-{self._next}"
        event["outcome_class"] = outcome_class
        event["canonical_rule_id"] = rule
        event["latency_ms"] = 900 if outcome_class == RESOLVED else 20
        return event

    def report(self, name: str, events: list[dict[str, Any]]) -> dict[str, Any]:
        validator = OutcomeValidator(SCHEMA)
        store = OutcomeStore(self.root / name / "outcomes")
        for event in events:
            self.assertEqual(
                "accepted", store.ingest(validator.validate(event))["status"]
            )
        result = build_effectiveness_report(
            store_root=self.root / name / "outcomes",
            defense_pack_path=self.pack_path,
            reports_root=self.root / name / "reports",
        )
        report: dict[str, Any] = json.loads(
            Path(result["report_path"]).read_text(encoding="utf-8")
        )
        report["_path"] = result["report_path"]
        self.assertEqual(report["observation_count"], result["observation_count"])
        return report

    def measured(self) -> list[dict[str, Any]]:
        return [self.event("diagnostic_shown") for _ in range(4)] + [
            self.event("diagnostic_accepted"),
            self.event("confirmed_false_positive"),
        ]

    def resolved(self, count: int, *, rule: str = RULE) -> list[dict[str, Any]]:
        return [self.event(RESOLVED, rule=rule) for _ in range(count)]

    def assert_same_measurement(
        self, plain: dict[str, Any], mixed: dict[str, Any]
    ) -> None:
        self.assertEqual(plain["observation_count"], mixed["observation_count"])
        self.assertEqual(
            without_resolved_count(plain["pack_metrics"]),
            without_resolved_count(mixed["pack_metrics"]),
        )
        plain_rows = [without_resolved_count(row) for row in plain["rule_metrics"]]
        mixed_rows = [
            without_resolved_count(row)
            for row in mixed["rule_metrics"]
            if row["evaluation_count"] > 0
        ]
        self.assertEqual(plain_rows, mixed_rows)

        def strip(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return [
                dict(item, evidence=without_resolved_count(item["evidence"]))
                for item in items
            ]

        self.assertEqual(
            strip(plain["recommendations"]), strip(mixed["recommendations"])
        )

    def test_resolved_findings_do_not_move_a_report(self) -> None:
        plain = self.report("plain", self.measured())
        mixed = self.report(
            "mixed",
            self.measured() + self.resolved(300) + self.resolved(5, rule=OTHER_RULE),
        )
        self.assert_same_measurement(plain, mixed)
        self.assertEqual(6, mixed["observation_count"])
        self.assertEqual(305, mixed["pack_metrics"][RESOLVED_COUNT])
        self.assertEqual(0, plain["pack_metrics"][RESOLVED_COUNT])
        by_rule = {row["canonical_rule_id"]: row for row in mixed["rule_metrics"]}
        self.assertEqual(300, by_rule[RULE][RESOLVED_COUNT])
        self.assertEqual(5, by_rule[OTHER_RULE][RESOLVED_COUNT])
        self.assertEqual(0, by_rule[OTHER_RULE]["evaluation_count"])
        # Coverage: one of two rules was evaluated, with or without them.
        self.assertEqual(0.5, mixed["pack_metrics"]["coverage_ratio"])
        self.assertEqual(1, mixed["pack_metrics"]["observed_rule_count"])
        self.assertEqual(20, mixed["pack_metrics"]["p95_latency_ms"])
        self.assertEqual(0.5, by_rule[RULE]["false_positive_ratio"])
        self.assertNotEqual(plain["report_id"], mixed["report_id"])
        self.assertEqual(
            1,
            sum("305 resolved-finding" in item for item in mixed["limitations"]),
        )

    def test_resolved_findings_never_satisfy_a_sample_gate(self) -> None:
        # Six measured outcomes are below both minimum samples. Hundreds of
        # resolved findings must not lift the rule or the pack over them.
        self.assertLess(6, MINIMUM_RULE_SAMPLE)
        report = self.report(
            "gated", self.measured() + self.resolved(MINIMUM_PACK_SAMPLE * 3)
        )
        self.assertEqual(
            {"rule": "insufficient_evidence", "pack": "insufficient_evidence"},
            {item["scope"]: item["state"] for item in report["recommendations"]},
        )
        for item in report["recommendations"]:
            self.assertEqual(6, item["evidence"]["evaluation_count"])

    def test_resolved_findings_do_not_change_a_recommendation_state(self) -> None:
        # Enough false positives for a retirement recommendation; a flood of
        # resolved findings must neither dilute it nor reach the denominator.
        bad = [self.event("confirmed_false_positive") for _ in range(12)] + [
            self.event("diagnostic_accepted") for _ in range(12)
        ]
        plain = self.report("bad", list(bad))
        mixed = self.report("bad-mixed", list(bad) + self.resolved(1000))
        states = {item["scope"]: item["state"] for item in plain["recommendations"]}
        self.assertEqual("retirement_recommended", states["rule"])
        self.assert_same_measurement(plain, mixed)

    def test_drift_between_reports_ignores_resolved_findings(self) -> None:
        plain = self.report("plain", self.measured())
        mixed = self.report("mixed", self.measured() + self.resolved(400))
        drift = compare_reports(
            baseline_path=Path(plain["_path"]), current_path=Path(mixed["_path"])
        )
        self.assertEqual("stable", drift["regression_state"])
        for metric, delta in drift["metric_deltas"].items():
            with self.subTest(metric=metric):
                self.assertEqual(0.0, delta["absolute_delta"])

    def test_resolved_only_reads_as_no_evidence_not_as_stable(self) -> None:
        empty = self.report("empty", [])
        only = self.report("only", self.resolved(250))
        self.assertEqual(0, only["observation_count"])
        self.assertIn("no effectiveness outcomes were available", only["limitations"])
        self.assertEqual(250, only["pack_metrics"][RESOLVED_COUNT])
        self.assertEqual(["pack"], [item["scope"] for item in only["recommendations"]])
        self.assert_same_measurement(empty, dict(only, rule_metrics=[]))
        drift = compare_reports(
            baseline_path=Path(empty["_path"]), current_path=Path(only["_path"])
        )
        self.assertEqual("insufficient_evidence", drift["regression_state"])


if __name__ == "__main__":
    unittest.main()
