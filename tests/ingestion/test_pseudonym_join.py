"""The repository-pseudonym join between feedback events and SDK/historical records.

Feedback events arrive already pseudonymised under the feedback producer's key
(`L9_FEEDBACK_PSEUDONYM_KEY`). SDK finding bundles and historical events are
pseudonymised here under `L9_INTELLIGENCE_PSEUDONYM_KEY`. Both land in the same
corpus field, so the two keys must give one repository one pseudonym, and
nothing else checked that. `check-pseudonym-join` derives a fixed probe's
pseudonym under each key and compares the derived values. These tests use test
keys only, and assert that no key byte reaches any output.
"""

from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from l9_debt_intelligence.cli import main
from l9_debt_intelligence.ingestion.identity import (
    PSEUDONYM_JOIN_PROBE,
    pseudonym_keys_align,
    repository_pseudonym,
)

KEY_A = "test-intelligence-key-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
KEY_B = "test-feedback-key-BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB"
INTEL = "L9_INTELLIGENCE_PSEUDONYM_KEY"
FEEDBACK = "L9_FEEDBACK_PSEUDONYM_KEY"


def _run(env: dict[str, str], *extra: str) -> tuple[int, str, str]:
    """Run the subcommand under exactly `env` for the two key variables."""
    stdout, stderr = io.StringIO(), io.StringIO()
    cleared = {
        name: value
        for name, value in os.environ.items()
        if name not in (INTEL, FEEDBACK)
    }
    with (
        mock.patch.dict(os.environ, {**cleared, **env}, clear=True),
        contextlib.redirect_stdout(stdout),
        contextlib.redirect_stderr(stderr),
    ):
        code = main(["check-pseudonym-join", *extra])
    return code, stdout.getvalue(), stderr.getvalue()


class ProbeHelperTests(unittest.TestCase):
    def test_equal_keys_align(self) -> None:
        self.assertTrue(
            pseudonym_keys_align(
                intelligence_key=KEY_A.encode(), feedback_key=KEY_A.encode()
            )
        )

    def test_different_keys_do_not_align(self) -> None:
        self.assertFalse(
            pseudonym_keys_align(
                intelligence_key=KEY_A.encode(), feedback_key=KEY_B.encode()
            )
        )

    def test_probe_is_the_resolver_construction(self) -> None:
        # The same HMAC-SHA256 over the bare value with the `repository_`
        # prefix the feedback producer uses, so alignment here means alignment
        # of the values the corpus actually joins on.
        import hashlib
        import hmac

        expected = (
            "repository_"
            + hmac.new(
                KEY_A.encode(), PSEUDONYM_JOIN_PROBE.encode(), hashlib.sha256
            ).hexdigest()
        )
        self.assertEqual(
            repository_pseudonym(
                repository=PSEUDONYM_JOIN_PROBE, pseudonym_key=KEY_A.encode()
            ),
            expected,
        )


class CheckPseudonymJoinCliTests(unittest.TestCase):
    def assert_no_key_bytes(self, *texts: str) -> None:
        for text in texts:
            for key in (KEY_A, KEY_B):
                self.assertNotIn(key, text)
                # No 16-byte window of a key either, so a truncated or
                # partially formatted key is caught too.
                for start in range(0, len(key) - 16):
                    self.assertNotIn(key[start : start + 16], text)

    def test_equal_keys_exit_zero_aligned(self) -> None:
        code, out, err = _run({INTEL: KEY_A, FEEDBACK: KEY_A})
        self.assertEqual(code, 0)
        self.assertIn('"status":"aligned"', out)
        self.assert_no_key_bytes(out, err)

    def test_different_keys_fail_closed(self) -> None:
        code, out, err = _run({INTEL: KEY_A, FEEDBACK: KEY_B})
        self.assertEqual(code, 3)
        self.assertIn('"status":"misaligned"', out)
        self.assert_no_key_bytes(out, err)

    def test_output_reports_names_not_values_or_digests(self) -> None:
        code, out, _ = _run({INTEL: KEY_A, FEEDBACK: KEY_B})
        self.assertEqual(code, 3)
        self.assertIn(INTEL, out)
        self.assertIn(FEEDBACK, out)
        # Not even the derived probe pseudonyms are rendered.
        self.assertNotIn("repository_", out)

    def test_written_output_file_holds_no_key_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "join.json"
            code, out, err = _run(
                {INTEL: KEY_A, FEEDBACK: KEY_B}, "--output", str(target)
            )
            self.assertEqual(code, 3)
            self.assert_no_key_bytes(target.read_text(encoding="utf-8"), out, err)

    def test_missing_key_fails_closed_naming_only_the_variable(self) -> None:
        for present, missing in ((INTEL, FEEDBACK), (FEEDBACK, INTEL)):
            with self.subTest(missing=missing):
                code, out, err = _run({present: KEY_A})
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn(missing, err)
                self.assert_no_key_bytes(out, err)

    def test_short_key_fails_closed_naming_only_the_variable(self) -> None:
        code, out, err = _run({INTEL: KEY_A, FEEDBACK: "short-test-key"})
        self.assertEqual(code, 2)
        self.assertIn(FEEDBACK, err)
        self.assertNotIn("short-test-key", err)
        self.assert_no_key_bytes(out, err)


if __name__ == "__main__":
    unittest.main()
