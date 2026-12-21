"""`group-incident-candidates`: the opt-in offline caller of incident grouping.

Reached through ``main`` with real argv, like ``tests/test_cli.py``. The command
only groups (ADR-INTEL-034, amendment of 2026-12-19): it writes no corpus
record, creates no review, and reads its key from the environment only.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import os
import tempfile
import unittest
import unittest.mock
from collections.abc import Iterator
from pathlib import Path

from l9_debt_intelligence.cli import INCIDENT_GROUPING_RESULT, build_parser, main
from l9_debt_intelligence.incident import (
    CANDIDATE_SCHEMA,
    REVIEW_CONTRACT,
    REVIEW_SCHEMA,
    validate,
)
from tests import test_incident

VARIABLE = "L9_INTELLIGENCE_INCIDENT_OBSERVATION_KEY"
# The CLI takes the key as the UTF-8 bytes of the variable's value. The key in
# tests/test_incident.py is bytes 0..31, and an environment variable cannot
# hold a NUL byte, so rows for the CLI are signed under a printable key.
KEY_TEXT = "incident-observation-key-for-cli-tests"


def observation(
    repo: str, symptom: str = "a", request: str = "", **changes: str
) -> dict[str, str]:
    """`tests.test_incident.observation`, signed under the CLI test key."""
    with unittest.mock.patch.object(test_incident, "KEY", KEY_TEXT.encode("utf-8")):
        return test_incident.observation(repo, symptom, request, **changes)


@contextlib.contextmanager
def key_environment(value: str | None) -> Iterator[None]:
    environment = {k: v for k, v in os.environ.items() if k != VARIABLE}
    if value is not None:
        environment[VARIABLE] = value
    with unittest.mock.patch.dict(os.environ, environment, clear=True):
        yield


class GroupIncidentCandidatesCli(unittest.TestCase):
    def run_cli(
        self, documents: list[object], *, key: str | None = KEY_TEXT
    ) -> tuple[int, dict[str, object] | None, str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths: list[str] = []
            for index, document in enumerate(documents):
                path = root / f"observations-{index}.json"
                path.write_text(json.dumps(document), encoding="utf-8")
                paths.append(str(path))
            output = root / "nested" / "candidates.json"
            stderr = io.StringIO()
            with key_environment(key), contextlib.redirect_stderr(stderr):
                exit_code = main(
                    ["group-incident-candidates", *paths, "--output", str(output)]
                )
            result: dict[str, object] | None = None
            if output.exists():
                result = json.loads(output.read_text(encoding="utf-8"))
            return exit_code, result, stderr.getvalue()

    def test_two_repositories_sharing_a_symptom_form_one_candidate(self) -> None:
        # One file holds an array, the other a single row: both shapes are read.
        exit_code, result, _ = self.run_cli(
            [
                [observation("one"), observation("three", symptom="b")],
                observation("two"),
            ]
        )
        self.assertEqual(exit_code, 0)
        assert result is not None
        self.assertEqual(result["schema_version"], INCIDENT_GROUPING_RESULT)
        self.assertEqual(result["observation_count"], 3)
        self.assertEqual(result["candidate_count"], 1)
        candidates = result["candidates"]
        assert isinstance(candidates, list)
        (candidate,) = candidates
        validate(candidate, CANDIDATE_SCHEMA)
        self.assertEqual(candidate["symptom"], observation("one")["symptom"])
        self.assertEqual(
            sorted(member["repo"] for member in candidate["members"]),
            sorted([observation("one")["repo"], observation("two")["repo"]]),
        )
        for member in candidate["members"]:
            self.assertNotIn("mac", member)

    def test_the_output_never_contains_the_key(self) -> None:
        exit_code, result, stderr = self.run_cli(
            [[observation("one"), observation("two")]]
        )
        self.assertEqual(exit_code, 0)
        self.assertNotIn(KEY_TEXT, json.dumps(result))
        self.assertNotIn(KEY_TEXT, stderr)

    def test_a_candidate_embeds_unchanged_in_an_operator_review(self) -> None:
        """The command stops at the candidate; a review is the operator's."""
        _, result, _ = self.run_cli([[observation("one"), observation("two")]])
        assert result is not None
        self.assertNotIn("review", result)
        self.assertNotIn("decision", result)
        candidates = result["candidates"]
        assert isinstance(candidates, list)
        now = dt.datetime.now(dt.UTC)
        validate(
            {
                "schema_version": REVIEW_CONTRACT,
                "decision": "confirmed",
                "candidate": candidates[0],
                "issued_at": now.isoformat(),
                "expires_at": (now + dt.timedelta(minutes=30)).isoformat(),
                "diagnosis_sha256": "0" * 64,
            },
            REVIEW_SCHEMA,
        )

    def test_a_single_repository_yields_no_candidate(self) -> None:
        exit_code, result, _ = self.run_cli([[observation("one")]])
        self.assertEqual(exit_code, 0)
        assert result is not None
        self.assertEqual(result["observation_count"], 1)
        self.assertEqual(result["candidate_count"], 0)
        self.assertEqual(result["candidates"], [])

    def test_a_bad_hmac_is_refused(self) -> None:
        tampered = observation("two")
        tampered["mac"] = "0" * 64
        exit_code, result, stderr = self.run_cli([[observation("one"), tampered]])
        self.assertEqual(exit_code, 2)
        self.assertIsNone(result)
        self.assertIn("integrity", stderr)

    def test_a_key_from_another_domain_is_refused(self) -> None:
        exit_code, result, stderr = self.run_cli(
            [[observation("one"), observation("two")]], key="k" * 32
        )
        self.assertEqual(exit_code, 2)
        self.assertIsNone(result)
        self.assertIn("integrity", stderr)

    def test_a_missing_key_fails_closed(self) -> None:
        exit_code, result, stderr = self.run_cli(
            [[observation("one"), observation("two")]], key=None
        )
        self.assertEqual(exit_code, 2)
        self.assertIsNone(result)
        self.assertIn(VARIABLE, stderr)

    def test_a_missing_key_stops_before_any_file_is_read(self) -> None:
        stderr = io.StringIO()
        with key_environment(None), contextlib.redirect_stderr(stderr):
            exit_code = main(["group-incident-candidates", "/nonexistent/rows.json"])
        self.assertEqual(exit_code, 2)
        self.assertIn(VARIABLE, stderr.getvalue())
        self.assertNotIn("nonexistent", stderr.getvalue())

    def test_a_short_key_fails_closed(self) -> None:
        exit_code, result, stderr = self.run_cli(
            [[observation("one"), observation("two")]], key="short"
        )
        self.assertEqual(exit_code, 2)
        self.assertIsNone(result)
        self.assertIn("at least 32 bytes", stderr)
        self.assertNotIn("short", stderr.replace(VARIABLE, ""))

    def test_an_expired_observation_is_refused(self) -> None:
        past = (dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1)).isoformat()
        exit_code, result, stderr = self.run_cli(
            [[observation("one"), observation("two", expires=past)]]
        )
        self.assertEqual(exit_code, 2)
        self.assertIsNone(result)
        self.assertIn("stale", stderr)

    def test_a_row_that_is_not_an_object_is_refused(self) -> None:
        exit_code, result, stderr = self.run_cli([["not-an-observation"]])
        self.assertEqual(exit_code, 2)
        self.assertIsNone(result)
        self.assertIn("JSON object", stderr)

    def test_the_key_is_never_a_command_line_option(self) -> None:
        parser = build_parser()
        for action in parser._actions:  # noqa: SLF001 - argparse has no public API
            if isinstance(getattr(action, "choices", None), dict):
                subparser = action.choices["group-incident-candidates"]
                options = {
                    option
                    for sub_action in subparser._actions  # noqa: SLF001
                    for option in sub_action.option_strings
                }
                self.assertEqual(options, {"-h", "--help", "--output"})
                return
        self.fail("no subcommand group found")


if __name__ == "__main__":
    unittest.main()
