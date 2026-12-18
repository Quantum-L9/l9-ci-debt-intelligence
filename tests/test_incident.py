"""Offline incident grouping: authenticated observations only, never a diagnosis."""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import unittest

from l9_debt_intelligence.incident import candidates

KEY = bytes(range(32))


def observation(
    repo: str, symptom: str = "a", request: str = "", **changes: str
) -> dict[str, str]:
    expires = (dt.datetime.now(dt.UTC) + dt.timedelta(hours=1)).isoformat()
    row = {
        "version": "observation-v1",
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


class CandidateTests(unittest.TestCase):
    def test_two_repositories_with_one_symptom_form_one_candidate(self) -> None:
        rows = [
            observation("one"),
            observation("two"),
            observation("three", symptom="b"),
        ]
        (group,) = candidates(rows, observation_key=KEY)
        self.assertEqual("candidate-v1", group["version"])
        self.assertEqual(2, len(group["members"]))  # type: ignore[arg-type]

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


if __name__ == "__main__":
    unittest.main()
