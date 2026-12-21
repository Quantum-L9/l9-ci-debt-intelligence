"""A partial SDK scan says so in the corpus.

The SDK reports how much of the tree each provider analysed (`coverage`, status
`complete | partial | skipped | unsupported | failed`) and every provider that
failed (`provider_failures`). The adapter carried neither into the record. A
bundle whose Semgrep run timed out half way was stored exactly like a complete
scan, and its snapshot rows said nothing about the missing half, so an absent
finding there read as an absent defect (L9-UNKNOWN-001; mandate U1: "Treat
no-analysis-run, unknown/partial or stale evidence explicitly").

Now each incomplete coverage entry and each provider failure becomes a record
limitation, which `snapshots/source.py` carries into every snapshot row of the
record. The text is built from the SDK's enumerated fields only; producer free
text such as `message` or `report_path` can hold paths and never enters it.
The findings a partial scan did report are still ingested: they are real.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any

from l9_debt_intelligence.ingestion.redaction import assess_redaction
from l9_debt_intelligence.ingestion.sdk_finding_bundle import SdkFindingBundleAdapter

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / "tests/fixtures/producers/native-sdk-finding-bundle.json"


def _native(**changes: Any) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(NATIVE.read_text(encoding="utf-8"))
    document.update(changes)
    return document


def _project(document: dict[str, Any]) -> dict[str, Any]:
    return SdkFindingBundleAdapter().project(
        document,
        repository="Acme-Corp/private-service",
        pseudonym_key=b"p" * 48,
        path_key=b"t" * 48,
    )


def _coverage(status: str) -> list[dict[str, Any]]:
    return [
        {
            "provider_id": "semgrep",
            "status": status,
            "files_considered": 166,
            "files_analyzed": 80,
            "limitations": ["src/secret_module.py could not be parsed"],
        }
    ]


_FAILURE = {
    "provider_id": "semgrep",
    "failure_type": "timeout",
    "message": "semgrep timed out on /home/runner/work/repo/src/big.py",
    "required": False,
    "fatal": False,
    "diagnostics": ["/home/runner/work/repo/src/big.py"],
    "report_path": "/tmp/semgrep.json",
}


class ScanCompleteness(unittest.TestCase):
    def test_a_complete_scan_adds_no_limitation(self) -> None:
        native = _native()
        self.assertEqual(
            [str(item) for item in native.get("limitations", [])],
            _project(native)["limitations"],
        )

    def test_partial_coverage_is_a_record_limitation(self) -> None:
        limitations = _project(_native(coverage=_coverage("partial")))["limitations"]
        self.assertTrue(
            any(
                "partial" in item and "semgrep" in item and "80 of 166" in item
                for item in limitations
            ),
            limitations,
        )

    def test_every_incomplete_status_is_reported(self) -> None:
        for status in ("partial", "skipped", "unsupported", "failed"):
            with self.subTest(status=status):
                limitations = _project(_native(coverage=_coverage(status)))[
                    "limitations"
                ]
                self.assertTrue(any(status in item for item in limitations))

    def test_missing_coverage_is_reported_not_assumed_complete(self) -> None:
        limitations = _project(_native(coverage=[]))["limitations"]
        self.assertTrue(any("coverage not reported" in item for item in limitations))

    def test_a_provider_failure_is_a_record_limitation(self) -> None:
        limitations = _project(_native(provider_failures=[_FAILURE]))["limitations"]
        self.assertTrue(
            any("semgrep" in item and "timeout" in item for item in limitations),
            limitations,
        )

    def test_producer_free_text_never_enters_a_limitation(self) -> None:
        envelope = _project(
            _native(coverage=_coverage("partial"), provider_failures=[_FAILURE])
        )
        joined = "\n".join(envelope["limitations"])
        for leaked in ("secret_module", "/home/runner", "/tmp/semgrep", "big.py"):
            self.assertNotIn(leaked, joined)
        self.assertTrue(assess_redaction(envelope).safe)

    def test_a_provider_failure_no_longer_quarantines_the_bundle(self) -> None:
        """Before: its absolute-path message made the whole bundle unsafe."""
        envelope = _project(_native(provider_failures=[_FAILURE]))
        self.assertTrue(assess_redaction(envelope).safe)
        (failure,) = envelope["payload"]["bundle"]["provider_failures"]
        self.assertEqual(
            {"provider_id", "failure_type", "required", "fatal"}, set(failure)
        )

    def test_a_complete_scan_keeps_its_exact_payload(self) -> None:
        """Identity of every complete scan is unchanged by this redaction."""
        native = _native()
        bundle = _project(native)["payload"]["bundle"]
        self.assertEqual(native["coverage"], bundle["coverage"])
        self.assertEqual(native["provider_failures"], bundle["provider_failures"])

    def test_the_findings_of_a_partial_scan_are_still_carried(self) -> None:
        native = _native(coverage=_coverage("partial"))
        envelope = _project(native)
        self.assertEqual(
            len(native["findings"]), len(envelope["payload"]["bundle"]["findings"])
        )


if __name__ == "__main__":
    unittest.main()
