"""Offline incident grouping: authenticated observations only, never a diagnosis.

Contracts and ownership: ADR-INTEL-034 (candidate and review, owned here) and
ADR-RESOLVER-031 (observation, owned by l9-ci-debt-resolver).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import unittest

from l9_debt_intelligence.contracts.errors import ContractError
from l9_debt_intelligence.incident import (
    CANDIDATE_SCHEMA,
    OBSERVATION_CONSUMER_SCHEMA,
    REVIEW_CONTRACT,
    REVIEW_SCHEMA,
    IncidentContractError,
    candidates,
    validate,
)

KEY = bytes(range(32))


def observation(
    repo: str, symptom: str = "a", request: str = "", **changes: str
) -> dict[str, str]:
    expires = (dt.datetime.now(dt.UTC) + dt.timedelta(hours=1)).isoformat()
    row = {
        "schema_version": "l9.incident-observation/v1",
        "repo": "repository_" + hashlib.sha256(repo.encode()).hexdigest(),
        "expires": expires,
        "snapshot": hashlib.sha256(b"snapshot" + repo.encode()).hexdigest(),
        "request": request or hashlib.sha256(b"request" + repo.encode()).hexdigest(),
        "evidence": hashlib.sha256(b"evidence" + repo.encode()).hexdigest(),
        "symptom": hashlib.sha256(symptom.encode()).hexdigest(),
    }
    row.update(changes)
    data = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
    mac = hmac.new(KEY, b"observation-v1\0" + data, hashlib.sha256).hexdigest()
    return {**row, "mac": mac}


def _load(path: object) -> dict[str, object]:
    with open(str(path), encoding="utf-8") as stream:
        value: dict[str, object] = json.load(stream)
    return value


class CandidateTests(unittest.TestCase):
    def test_two_repositories_with_one_symptom_form_one_candidate(self) -> None:
        rows = [
            observation("one"),
            observation("two"),
            observation("three", symptom="b"),
        ]
        (group,) = candidates(rows, observation_key=KEY)
        self.assertEqual("l9.incident-candidate/v1", group["schema_version"])
        self.assertEqual(2, len(group["members"]))  # type: ignore[arg-type]
        validate(group, CANDIDATE_SCHEMA)

    def test_a_single_repository_is_never_a_candidate(self) -> None:
        self.assertEqual([], candidates([observation("one")], observation_key=KEY))

    def test_a_duplicate_delivery_counts_once(self) -> None:
        row = observation("one")
        self.assertEqual([], candidates([row, dict(row)], observation_key=KEY))

    def test_tampering_is_refused(self) -> None:
        row = observation("one")
        row["symptom"] = hashlib.sha256(b"other").hexdigest()
        with self.assertRaisesRegex(ValueError, "integrity"):
            candidates([row], observation_key=KEY)

    def test_a_wrong_key_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "integrity"):
            candidates([observation("one")], observation_key=bytes(32))

    def test_a_short_key_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "key"):
            candidates([], observation_key=b"short")

    def test_an_expired_observation_is_refused(self) -> None:
        past = (dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1)).isoformat()
        with self.assertRaisesRegex(ValueError, "stale"):
            candidates([observation("one", expires=past)], observation_key=KEY)

    def test_two_attempts_from_one_repository_are_refused(self) -> None:
        rows = [observation("one"), observation("one", request="f" * 64)]
        with self.assertRaisesRegex(ValueError, "multiple attempts"):
            candidates(rows, observation_key=KEY)

    def test_an_unknown_field_is_refused(self) -> None:
        row = observation("one")
        row["extra"] = "x"
        with self.assertRaisesRegex(ValueError, "invalid"):
            candidates([row], observation_key=KEY)

    def test_the_pre_contract_observation_format_is_refused(self) -> None:
        row = observation("one")
        del row["schema_version"]
        row["version"] = "observation-v1"
        with self.assertRaisesRegex(IncidentContractError, "schema_version"):
            candidates([row], observation_key=KEY)

    def test_a_malformed_digest_is_refused_by_the_consumer_view(self) -> None:
        with self.assertRaises(IncidentContractError):
            candidates(
                [observation("one", snapshot="not-a-digest")], observation_key=KEY
            )

    def test_contract_errors_stay_value_errors(self) -> None:
        self.assertTrue(issubclass(IncidentContractError, ContractError))
        self.assertTrue(issubclass(IncidentContractError, ValueError))


class ContractTests(unittest.TestCase):
    def test_a_review_of_a_candidate_satisfies_the_review_schema(self) -> None:
        (group,) = candidates(
            [observation("one"), observation("two")], observation_key=KEY
        )
        now = dt.datetime.now(dt.UTC)
        review = {
            "schema_version": REVIEW_CONTRACT,
            "decision": "confirmed",
            "candidate": group,
            "issued_at": now.isoformat(),
            "expires_at": (now + dt.timedelta(minutes=30)).isoformat(),
            "diagnosis_sha256": hashlib.sha256(b"diagnosis").hexdigest(),
        }
        validate(review, REVIEW_SCHEMA)
        for change in (
            {"decision": "rejected"},
            {"schema_version": "review-v1"},
            {"operations": []},
            {"candidate": {**group, "members": group["members"][:1]}},  # type: ignore[index]
        ):
            with self.subTest(change=change), self.assertRaises(IncidentContractError):
                validate({**review, **change}, REVIEW_SCHEMA)

    def test_the_review_embeds_the_candidate_contract_exactly(self) -> None:
        """The review is self-contained for byte-identical consumer copies; no drift."""
        candidate = _load(CANDIDATE_SCHEMA)
        review_defs = _load(REVIEW_SCHEMA)["$defs"]
        assert isinstance(review_defs, dict)
        expected = {
            key: candidate[key]
            for key in ("type", "additionalProperties", "required", "properties")
        }
        self.assertEqual(expected, review_defs["candidate"])
        candidate_defs = candidate["$defs"]
        assert isinstance(candidate_defs, dict)
        self.assertEqual(candidate_defs["member"], review_defs["member"])
        self.assertEqual(candidate_defs["digest"], review_defs["digest"])

    def test_the_observation_schema_is_a_consumer_subset_not_a_copy(self) -> None:
        view = _load(OBSERVATION_CONSUMER_SCHEMA)
        self.assertIs(True, view["additionalProperties"])
        self.assertNotIn("l9://resolver/", str(view["$id"]))
        self.assertIn("Quantum-L9/l9-ci-debt-resolver", str(view["description"]))


if __name__ == "__main__":
    unittest.main()
