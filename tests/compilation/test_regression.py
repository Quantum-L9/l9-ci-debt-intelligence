"""Regression executes rules; it never compares a fingerprint with itself.

This file used to assert that a candidate's positive and negative fixtures
"pass" when the fixture input was the candidate's own fingerprint -- a
self-confirming check that let every fingerprint-only candidate certify
itself (D22). It now pins what regression is allowed to run: a reviewed
held-out set for an accepted SDK rule, and nothing derived from the corpus.
"""

from __future__ import annotations

import unittest

from l9_debt_intelligence.compilation import regression
from l9_debt_intelligence.compilation.regression import (
    SDK_RULE_REFERENCES,
    held_out_fixtures,
)

CANDIDATE = {
    "candidate_id": "candidate_" + "a" * 64,
    "match_contract": {
        "event_class": "static_finding",
        "recurrence_fingerprint": "b" * 64,
        "canonical_rule_id": "L9-PYTHON-BROAD-EXCEPT",
    },
}


class RegressionTests(unittest.TestCase):
    def test_no_fingerprint_self_comparison_remains(self) -> None:
        self.assertFalse(hasattr(regression, "evaluate_fixture"))

    def test_only_the_accepted_class_can_be_referenced(self) -> None:
        # D11 accepted exactly one class; widening this needs a new decision.
        self.assertEqual(["L9-PYTHON-BROAD-EXCEPT"], sorted(SDK_RULE_REFERENCES))

    def test_held_out_set_has_both_positives_a_negative_and_the_decoy(self) -> None:
        fixtures = held_out_fixtures(CANDIDATE)
        self.assertEqual(
            [True, True, False, False], [item["expected_match"] for item in fixtures]
        )
        self.assertIn("except Exception:", fixtures[0]["content"])
        # NF24's bound form, reported by the pinned SDK (l9-ci-sdk#178).
        self.assertIn("except Exception as error:", fixtures[1]["content"])
        self.assertIn("L9_CANDIDATE_", fixtures[3]["content"])
        self.assertEqual(
            {CANDIDATE["candidate_id"]}, {item["candidate_id"] for item in fixtures}
        )
        for fixture in fixtures:
            self.assertNotIn(
                CANDIDATE["match_contract"]["recurrence_fingerprint"],
                fixture["content"],
            )


if __name__ == "__main__":
    unittest.main()
