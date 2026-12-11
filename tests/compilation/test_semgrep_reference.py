"""Path A known-good: a referenced SDK rule detects held-out source.

The executable candidate kind is a reference to a Semgrep rule the SDK already
packages, run through its public ``l9_ci.evaluation.evaluate_source`` with a
packaged profile and no pack (ADR 0026 decision 2a; CTO ruling, Path A). The
evidence-selected class is ``L9-PYTHON-BROAD-EXCEPT`` (T-PROBE receipt
2026-12-04), provider rule ``l9.baseline.python.broad-except`` in the
``l9-baseline`` profile.

The SDK is pinned to main ``65bb58a4`` (2.1.0) and Semgrep to 1.186.0, the
T-PROBE pin. The real-evaluator tests run the real Semgrep with no mock of the
result; the fail-closed tests drive the same function with a stub evaluator.
"""

from __future__ import annotations

import unittest
from dataclasses import dataclass, field
from typing import Any

from l9_debt_intelligence.compilation.regression import evaluate_reference

REFERENCE = {
    "candidate_id": "candidate_" + "e" * 64,
    "canonical_rule_id": "L9-PYTHON-BROAD-EXCEPT",
    "ruleset": "l9-baseline",
}

POSITIVE = "def f():\n    try:\n        g()\n    except Exception:\n        pass\n"
NEGATIVE = "def f():\n    try:\n        g()\n    except ValueError:\n        pass\n"
DECOY = "MARKER = 'L9_CANDIDATE_0123456789abcdef'\n"
NF24 = (
    "def f():\n    try:\n        g()\n"
    "    except Exception as error:\n        log(error)\n"
)


def held_out(*sources: tuple[str, str, bool]) -> list[dict[str, Any]]:
    return [
        {
            "fixture_id": f"held_out_{name}",
            "fixture_class": "positive" if expected else "negative",
            "path": f"src/held_out/{name}.py",
            "content": content,
            "expected_match": expected,
        }
        for name, content, expected in sources
    ]


class RealEvaluatorTests(unittest.TestCase):
    """Runs the real SDK evaluator and Semgrep (dev dependency)."""

    def test_referenced_rule_detects_held_out_positive_and_spares_negatives(
        self,
    ) -> None:
        results = evaluate_reference(
            REFERENCE,
            held_out(
                ("positive", POSITIVE, True),
                ("negative", NEGATIVE, False),
                ("decoy", DECOY, False),
            ),
        )
        by_fixture = {result["fixture_id"]: result for result in results}
        for fixture_id, result in by_fixture.items():
            with self.subTest(fixture=fixture_id):
                self.assertIsNone(result["reason"], result)
                self.assertEqual("passed", result["status"], result)
        self.assertTrue(by_fixture["held_out_positive"]["observed"])
        self.assertFalse(by_fixture["held_out_decoy"]["observed"])
        self.assertEqual("1.186.0", by_fixture["held_out_positive"]["provider_version"])

    def test_nf24_bound_form_is_detected(self) -> None:
        # NF24 (D12): from SDK main ``65bb58a4`` (l9-ci-sdk#178) the packaged
        # rule reports ``except Exception as error:``. A held-out positive of
        # that form is observed and passes; were the SDK to stop reporting it,
        # this would be a failed regression, never a silent pass.
        [result] = evaluate_reference(REFERENCE, held_out(("nf24", NF24, True)))
        self.assertIsNone(result["reason"])
        self.assertTrue(result["observed"])
        self.assertEqual("passed", result["status"])


@dataclass
class _Finding:
    canonical_rule_id: str


@dataclass
class _Evaluation:
    complete: bool
    findings: tuple[_Finding, ...] = ()
    limitations: tuple[str, ...] = ()
    provider_version: str | None = "stub"
    calls: list[tuple[str, str, str]] = field(default_factory=list)


class FailClosedTests(unittest.TestCase):
    def test_incomplete_evaluation_is_not_run_even_when_nothing_was_expected(
        self,
    ) -> None:
        def evaluator(path: str, content: str, ruleset: str) -> _Evaluation:
            return _Evaluation(complete=False, limitations=("not_installed",))

        [result] = evaluate_reference(
            REFERENCE, held_out(("negative", NEGATIVE, False)), evaluator=evaluator
        )
        self.assertEqual("not_run", result["status"])
        self.assertIsNone(result["observed"])
        self.assertIn("evaluation_incomplete", str(result["reason"]))

    def test_a_different_rule_does_not_satisfy_the_reference(self) -> None:
        def evaluator(path: str, content: str, ruleset: str) -> _Evaluation:
            return _Evaluation(complete=True, findings=(_Finding("AST-ROUTING-001"),))

        [result] = evaluate_reference(
            REFERENCE, held_out(("positive", POSITIVE, True)), evaluator=evaluator
        )
        self.assertEqual("failed", result["status"])
        self.assertFalse(result["observed"])

    def test_the_referenced_profile_is_what_runs(self) -> None:
        seen: list[tuple[str, str, str]] = []

        def evaluator(path: str, content: str, ruleset: str) -> _Evaluation:
            seen.append((path, content, ruleset))
            return _Evaluation(
                complete=True, findings=(_Finding("L9-PYTHON-BROAD-EXCEPT"),)
            )

        [result] = evaluate_reference(
            REFERENCE, held_out(("positive", POSITIVE, True)), evaluator=evaluator
        )
        self.assertEqual("passed", result["status"])
        self.assertEqual([("src/held_out/positive.py", POSITIVE, "l9-baseline")], seen)


if __name__ == "__main__":
    unittest.main()
