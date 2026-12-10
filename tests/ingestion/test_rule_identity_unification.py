"""EF-3: one canonical rule is one recurrence identity across producers.

The SDK keyed a finding by its canonical rule id (`_RULE_NAMESPACE`), and mined
history keyed a canonical-attributed repair of that same rule by failure
identity (`_FAILURE_NAMESPACE`). One rule therefore compiled into two reference
candidates, each with part of the recurrence and scope
(docs/evidence/INT-OUTCOME-BE-2026-12-09.md, EF-3). A non-canonical identity
is not a rule id and must stay apart.
"""

from __future__ import annotations

import unittest
from typing import Any

from l9_debt_intelligence.ingestion.learning import (
    HISTORICAL_CONTRACT,
    SDK_CONTRACT,
    LearningProjector,
)

RULE = "L9-PYTHON-BROAD-EXCEPT"
SCOPE = "repository_" + "a" * 64


def _sdk_event(rule: str) -> dict[str, Any]:
    return {
        "producer_id": "Quantum-L9/l9-ci-sdk",
        "producer_contract": SDK_CONTRACT,
        "event_class": "finding_bundle",
        "payload": {
            "repository_pseudonym": SCOPE,
            "bundle": {
                "findings": [
                    {
                        "canonical_rule_id": rule,
                        "locations": [{"normalized_path": "path_" + "c" * 16}],
                    }
                ]
            },
        },
    }


def _historical_event(identity: str, authority: str) -> dict[str, Any]:
    return {
        "producer_id": "Quantum-L9/l9-ci-debt-intelligence",
        "producer_contract": HISTORICAL_CONTRACT,
        "event_class": "verification_outcome",
        "payload": {
            "repository_identity": SCOPE,
            "failure": {
                "semantic_failure_identity": identity,
                "identity_authority": authority,
            },
            "intervention": None,
            "validation": {"outcome": "clean_verified"},
            "historical_evidence": {"grade": "B", "suspected_flake": False},
        },
    }


def _fingerprint(event: dict[str, Any], record: str) -> str:
    observations, _ = LearningProjector().project(event, record_id=record)
    self_check = {row["recurrence_fingerprint"] for row in observations}
    assert len(self_check) == 1
    return str(self_check.pop())


class RuleIdentityUnificationTests(unittest.TestCase):
    def test_sdk_and_canonical_history_share_one_fingerprint(self) -> None:
        sdk = _fingerprint(_sdk_event(RULE), "cr_" + "1" * 64)
        history = _fingerprint(_historical_event(RULE, "canonical"), "cr_" + "2" * 64)
        self.assertEqual(sdk, history)

    def test_non_canonical_history_stays_apart(self) -> None:
        sdk = _fingerprint(_sdk_event(RULE), "cr_" + "1" * 64)
        history = _fingerprint(
            _historical_event(RULE, "historical_noncanonical"), "cr_" + "3" * 64
        )
        self.assertNotEqual(sdk, history)

    def test_different_rules_do_not_merge(self) -> None:
        sdk = _fingerprint(_sdk_event(RULE), "cr_" + "1" * 64)
        history = _fingerprint(
            _historical_event("ruff::E501", "canonical"), "cr_" + "4" * 64
        )
        self.assertNotEqual(sdk, history)


if __name__ == "__main__":
    unittest.main()
