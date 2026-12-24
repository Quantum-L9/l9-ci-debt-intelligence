from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from l9_debt_intelligence.effectiveness.prevention import (
    LIMITATIONS,
    PreventionMeasurementError,
    measure_prevention,
    observe_change,
)

ROOT = Path(__file__).resolve().parents[2]
RULE = "L9-PYTHON-BROAD-EXCEPT"
KEY = b"k" * 32
SHIPPED = "2026-12-23T00:57:25Z"
BEFORE = "2026-12-20T00:00:00Z"
AFTER = "2026-12-24T00:00:00Z"
REPOSITORY = "acme/secret-widgets"
MINIMUM = 20


def validator(name: str) -> Draft202012Validator:
    path = ROOT / f"schemas/intelligence/{name}.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def bundle(*statuses: str | None, coverage: str = "complete") -> dict[str, Any]:
    """An SDK finding bundle with one RULE finding per baseline status."""
    return {
        "SDK_version": "2.5.0",
        "providers": [{"provider_id": "semgrep", "provider_version": "1.188.0"}],
        "coverage": [{"status": coverage, "files_analyzed": 3}],
        "provider_failures": [],
        "findings": [
            {
                "finding_id": f"f{index}",
                "canonical_rule_id": RULE,
                "message": "/home/dev/src/private.py by Jane Doe: except Exception",
            }
            for index, _ in enumerate(statuses)
        ],
        "classifications": [
            {"finding_id": f"f{index}"}
            | ({} if status is None else {"baseline_status": status})
            for index, status in enumerate(statuses)
        ],
    }


def observe(
    number: int,
    source: dict[str, Any] | None,
    *,
    merged_at: str = BEFORE,
    rules: tuple[str, ...] = (RULE,),
) -> dict[str, Any]:
    return observe_change(
        source,
        repository=REPOSITORY,
        pseudonym_key=KEY,
        pull_request=number,
        merged_at=merged_at,
        evaluated_rules=rules,
    )


def measure(observations: list[dict[str, Any]]) -> dict[str, Any]:
    result = measure_prevention(
        observations, canonical_rule_id=RULE, shipped_at=SHIPPED
    )
    validator("prevention-measurement").validate(result)
    return result


def sample(before: int, after: int) -> list[dict[str, Any]]:
    return [observe(n, bundle("new")) for n in range(before)] + [
        observe(1000 + n, bundle(), merged_at=AFTER) for n in range(after)
    ]


class ObservationTests(unittest.TestCase):
    def test_only_new_findings_are_counted(self) -> None:
        observation = observe(1, bundle("new", "pre_existing", "new"))
        validator("change-observation").validate(observation)
        self.assertEqual(
            [
                {
                    "canonical_rule_id": RULE,
                    "new_finding_count": 2,
                    "unknown_baseline_count": 0,
                }
            ],
            observation["evaluated_rules"],
        )

    def test_a_merge_commit_and_its_squashed_form_are_one_change(self) -> None:
        squashed = observe(7, bundle("new"), merged_at="2026-12-20T00:00:00Z")
        merge = observe(7, bundle("new"), merged_at="2026-12-20T02:00:05+02:00")
        self.assertEqual(squashed["change_id"], merge["change_id"])
        window = measure([squashed, merge])["before"]
        self.assertEqual(1, window["changes_observed"])
        self.assertEqual(1, window["new_occurrences"])

    def test_the_same_number_in_another_repository_is_another_change(self) -> None:
        other = observe_change(
            bundle(),
            repository="acme/other",
            pseudonym_key=KEY,
            pull_request=7,
            merged_at=BEFORE,
            evaluated_rules=(RULE,),
        )
        self.assertEqual(
            2, measure([observe(7, bundle()), other])["before"]["changes_observed"]
        )

    def test_a_provider_failure_or_nothing_analyzed_is_incomplete(self) -> None:
        failed = bundle()
        failed["provider_failures"] = [{"message": "baseline unresolved"}]
        empty = bundle()
        empty["coverage"] = [{"status": "complete", "files_analyzed": 0}]
        uncovered = bundle()
        uncovered["coverage"] = []
        for source in (failed, empty, uncovered):
            with self.subTest(source=source):
                observation = observe(1, source)
                validator("change-observation").validate(observation)
                self.assertEqual("incomplete", observation["evaluation"])
                self.assertEqual([], observation["evaluated_rules"])

    def test_a_timestamp_without_an_offset_is_refused(self) -> None:
        with self.assertRaises(PreventionMeasurementError):
            observe(1, bundle(), merged_at="2026-12-20T00:00:00")


class UnknownTests(unittest.TestCase):
    def test_every_unknown_case_is_unknown_and_never_zero(self) -> None:
        cases = {
            "not_scanned": observe(1, None),
            "evaluation_incomplete": observe(1, bundle("new", coverage="partial")),
            "baseline_status_unknown": observe(1, bundle("new", "unknown")),
            "rule_not_evaluated": observe(1, bundle(), rules=("L9-OTHER",)),
        }
        for reason, observation in cases.items():
            with self.subTest(reason=reason):
                validator("change-observation").validate(observation)
                window = measure([observation])["before"]
                self.assertEqual(1, window["changes_observed"])
                self.assertEqual(0, window["changes_evaluated"])
                self.assertEqual(1, window["changes_unknown"])
                self.assertEqual(1, window["unknown_reasons"][reason])
                self.assertEqual(1, sum(window["unknown_reasons"].values()))
                self.assertIsNone(window["new_occurrences_per_100_evaluated_changes"])

    def test_a_finding_without_a_baseline_status_is_unknown(self) -> None:
        window = measure([observe(1, bundle(None))])["before"]
        self.assertEqual(1, window["unknown_reasons"]["baseline_status_unknown"])

    def test_unknown_changes_do_not_dilute_the_rate(self) -> None:
        window = measure(
            [observe(1, bundle("new")), observe(2, bundle()), observe(3, None)]
        )["before"]
        self.assertEqual(50.0, window["new_occurrences_per_100_evaluated_changes"])

    def test_an_empty_window_has_a_null_rate(self) -> None:
        result = measure([])
        for name in ("before", "after"):
            self.assertIsNone(result[name]["new_occurrences_per_100_evaluated_changes"])


class DeliveryTests(unittest.TestCase):
    def test_repeated_delivery_changes_nothing(self) -> None:
        observations = [observe(1, bundle("new")), observe(2, bundle())]
        self.assertEqual(measure(observations), measure(observations * 3))

    def test_a_completed_rescan_outranks_a_failed_one(self) -> None:
        window = measure([observe(1, None), observe(1, bundle("new"))])["before"]
        self.assertEqual((1, 0), (window["new_occurrences"], window["changes_unknown"]))

    def test_deliveries_that_disagree_are_unknown(self) -> None:
        window = measure([observe(1, bundle("new")), observe(1, bundle())])["before"]
        self.assertEqual(1, window["unknown_reasons"]["conflicting_deliveries"])
        self.assertEqual(0, window["changes_evaluated"])

    def test_input_order_does_not_change_the_output(self) -> None:
        observations = [
            observe(1, bundle("new")),
            observe(1, None, merged_at=AFTER),
            observe(2, bundle(), merged_at=AFTER),
            observe(3, bundle("unknown")),
            observe(4, None),
        ]
        expected = measure(observations)
        self.assertEqual(expected, measure(observations[::-1]))
        self.assertEqual(expected, measure(observations[2:] + observations[:2]))

    def test_the_identity_follows_the_content(self) -> None:
        one = measure([observe(1, bundle("new"))])
        two = measure([observe(1, bundle("new", "new"))])
        self.assertNotEqual(one["measurement_id"], two["measurement_id"])


class ConflictTests(unittest.TestCase):
    """A conflict or an unrecorded value never becomes a zero."""

    def assert_unknown(self, reason: str, *observations: dict[str, Any]) -> None:
        for deliveries in (list(observations), list(observations)[::-1]):
            for item in deliveries:
                validator("change-observation").validate(item)
            window = measure(deliveries)["before"]
            self.assertEqual(0, window["changes_evaluated"])
            self.assertEqual(1, window["unknown_reasons"][reason])

    def test_a_partly_unknown_delivery_is_not_overruled_below_its_floor(self) -> None:
        partly = observe(1, bundle("new", "unknown"))
        self.assert_unknown("conflicting_deliveries", partly, observe(1, bundle()))
        three = observe(1, bundle("new", "new", "new"))
        self.assert_unknown("conflicting_deliveries", partly, three)

    def test_a_rescan_can_settle_an_unknown_status_within_its_range(self) -> None:
        partly = observe(1, bundle("new", "unknown"))
        for statuses in (("new",), ("new", "new")):
            window = measure([partly, observe(1, bundle(*statuses))])["before"]
            self.assertEqual(len(statuses), window["new_occurrences"])

    def test_an_incomplete_scan_that_saw_one_is_not_overruled_by_a_zero(self) -> None:
        partial = observe(1, bundle("new", coverage="partial"))
        self.assertEqual(1, partial["evaluated_rules"][0]["new_finding_count"])
        self.assert_unknown("evaluation_incomplete", partial)
        self.assert_unknown("conflicting_deliveries", partial, observe(1, bundle()))
        settled = measure([partial, observe(1, bundle("new"))])["before"]
        self.assertEqual(1, settled["new_occurrences"])

    def test_duplicate_rule_rows_are_never_evaluated(self) -> None:
        for count in (0, 1):
            twice = observe(1, bundle("new"))
            twice["evaluated_rules"].append(
                {**twice["evaluated_rules"][0], "new_finding_count": count}
            )
            with self.subTest(count=count):
                self.assert_unknown("conflicting_deliveries", twice)
                self.assert_unknown(
                    "conflicting_deliveries", twice, observe(1, bundle("new"))
                )

    def test_a_finding_classified_both_ways_is_unknown_in_any_order(self) -> None:
        for statuses in (("new", "pre_existing"), ("pre_existing", "new")):
            source = bundle("new")
            source["classifications"] = [
                {"finding_id": "f0", "baseline_status": status} for status in statuses
            ]
            with self.subTest(statuses=statuses):
                self.assert_unknown("baseline_status_unknown", observe(1, source))

    def test_findings_that_cannot_be_attributed_are_unknown(self) -> None:
        unclassified = bundle("new")
        unclassified["classifications"] = []
        unmapped = bundle("new")
        unmapped["findings"][0]["canonical_rule_id"] = None
        orphan = bundle("new")
        orphan["findings"] = []
        repeated = bundle("pre_existing")
        repeated["findings"] *= 2
        for name, source in {
            "no classification": unclassified,
            "no canonical rule": unmapped,
            "classification without its finding": orphan,
            "one finding reported twice": repeated,
        }.items():
            with self.subTest(name):
                self.assert_unknown("baseline_status_unknown", observe(1, source))

    def test_an_old_finding_without_a_canonical_rule_changes_nothing(self) -> None:
        source = bundle("pre_existing")
        source["findings"][0]["canonical_rule_id"] = None
        self.assertEqual(
            1, measure([observe(1, source)])["before"]["changes_evaluated"]
        )

    def test_completeness_that_is_not_recorded_is_not_complete(self) -> None:
        unrecorded = bundle()
        del unrecorded["provider_failures"]
        uncovered = bundle()
        uncovered["providers"].append(
            {"provider_id": "other", "provider_version": "1.0.0"}
        )
        for source in (unrecorded, uncovered):
            with self.subTest(source=source):
                self.assert_unknown("evaluation_incomplete", observe(1, source))

    def test_counts_without_an_evaluated_change_are_null(self) -> None:
        window = measure([observe(1, None)])["before"]
        self.assertIsNone(window["new_occurrences"])
        self.assertIsNone(window["changes_with_new_occurrence"])

    def test_another_observation_schema_version_is_refused(self) -> None:
        observation = observe(1, bundle())
        observation["schema_version"] = "l9.change-observation/v2"
        self.assertFalse(validator("change-observation").is_valid(observation))
        with self.assertRaises(PreventionMeasurementError):
            measure([observation])


class EvaluatorTests(unittest.TestCase):
    def test_an_unrecorded_version_is_null_and_rules_out_a_comparison(self) -> None:
        missing = bundle()
        del missing["providers"][0]["provider_version"]
        placeholder = bundle()
        placeholder["providers"][0]["provider_version"] = "unknown"
        no_provider = bundle()
        no_provider["providers"] = []
        no_sdk = bundle()
        no_sdk["SDK_version"] = ""
        for source in (missing, placeholder, no_provider, no_sdk):
            with self.subTest(source=source):
                observation = observe(5000, source, merged_at=AFTER)
                validator("change-observation").validate(observation)
                self.assertIsNone(observation["evaluator"])
                result = measure([*sample(MINIMUM, MINIMUM), observation])
                self.assertEqual(
                    {
                        "state": "insufficient_evidence",
                        "reasons": ["evaluator_not_recorded"],
                        "minimum_evaluated_changes": MINIMUM,
                        "rate_difference": None,
                    },
                    result["comparison"],
                )
                self.assertIsNone(result["evaluator"])

    def test_every_reason_is_named(self) -> None:
        source = bundle()
        del source["providers"][0]["provider_version"]
        self.assertEqual(
            ["minimum_sample_not_reached", "evaluator_not_recorded"],
            measure([observe(1, source)])["comparison"]["reasons"],
        )
        self.assertEqual([], measure(sample(MINIMUM, MINIMUM))["comparison"]["reasons"])


class ComparisonTests(unittest.TestCase):
    def test_the_minimum_is_the_contract_value(self) -> None:
        contract = yaml.safe_load(
            (ROOT / ".l9/effectiveness-contract.yaml").read_text(encoding="utf-8")
        )
        minimum = contract["measurement"]["minimum_sample_sizes"]["rule_recommendation"]
        self.assertEqual(MINIMUM, minimum)
        self.assertEqual(
            minimum, measure([])["comparison"]["minimum_evaluated_changes"]
        )

    def test_one_change_short_on_either_side_is_insufficient(self) -> None:
        for before, after in ((MINIMUM - 1, MINIMUM), (MINIMUM, MINIMUM - 1)):
            with self.subTest(before=before, after=after):
                comparison = measure(sample(before, after))["comparison"]
                self.assertEqual("insufficient_evidence", comparison["state"])
                self.assertIsNone(comparison["rate_difference"])

    def test_the_minimum_on_both_sides_is_compared(self) -> None:
        comparison = measure(sample(MINIMUM, MINIMUM))["comparison"]
        self.assertEqual("compared", comparison["state"])
        self.assertEqual(-100.0, comparison["rate_difference"])

    def test_unknown_changes_do_not_fill_the_sample(self) -> None:
        observations = [
            *sample(MINIMUM, MINIMUM - 1),
            observe(5000, None, merged_at=AFTER),
        ]
        result = measure(observations)
        self.assertEqual(MINIMUM, result["after"]["changes_observed"])
        self.assertEqual("insufficient_evidence", result["comparison"]["state"])

    def test_a_change_exactly_at_the_ship_time_is_after(self) -> None:
        result = measure(
            [
                observe(1, bundle(), merged_at="2026-12-23T00:57:24Z"),
                observe(2, bundle(), merged_at=SHIPPED),
            ]
        )
        self.assertEqual(1, result["before"]["changes_observed"])
        self.assertEqual(1, result["after"]["changes_observed"])

    def test_different_evaluators_are_not_compared(self) -> None:
        other = bundle()
        other["SDK_version"] = "2.6.0"
        with self.assertRaises(PreventionMeasurementError):
            measure([observe(1, bundle()), observe(2, other)])

    def test_the_limitations_name_cause_exposure_and_window_length(self) -> None:
        result = measure(sample(MINIMUM, MINIMUM))
        self.assertEqual(list(LIMITATIONS), result["limitations"])
        text = " ".join(result["limitations"])
        for phrase in (
            "does not establish that the rule caused",
            "which surfaces received the pack",
            "other changes in the period",
            "unequal lengths",
            "reaching the minimum sample is not evidence",
            "editing the code inside an existing occurrence",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


class PrivacyTests(unittest.TestCase):
    def test_no_output_carries_private_text(self) -> None:
        observation = observe(41, bundle("new"))
        for document in (observation, measure([observation])):
            text = json.dumps(document)
            for private in (REPOSITORY, "secret-widgets", "/home", "Jane", "except "):
                with self.subTest(private=private):
                    self.assertNotIn(private, text)

    def test_the_schemas_refuse_private_fields_and_raw_names(self) -> None:
        observation = observe(1, bundle("new"))
        measurement = measure([observation])
        refused = [
            ("change-observation", observation | {"path": "src/a.py"}),
            ("change-observation", observation | {"repository_identity": REPOSITORY}),
            ("change-observation", observation | {"change_id": f"{REPOSITORY}#1"}),
            ("change-observation", observation | {"evaluator": "/opt/l9-ci"}),
            ("prevention-measurement", measurement | {"author": "Jane Doe"}),
            ("prevention-measurement", measurement | {"canonical_rule_id": "/a/b"}),
        ]
        for name, document in refused:
            with self.subTest(name=name, document=document):
                self.assertFalse(validator(name).is_valid(document))


if __name__ == "__main__":
    unittest.main()
