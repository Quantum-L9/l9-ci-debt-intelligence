"""The publish workflow must be able to reach the compilation it publishes.

``publish-defense-pack.yml`` is ``workflow_dispatch``-only and downloads the
verified compilation with ``actions/download-artifact@v4``. In v4 that action
reads only the *current* run's artifacts unless it is given ``run-id`` and
``github-token`` ("By default, the permissions are scoped so they can only
download Artifacts within the current workflow run" -- actions/download-artifact
v4 README). A dispatched publish run uploads nothing itself, so a download
keyed by ``name`` alone can never find the compilation: the first hop of the
first publication fails before anything is signed. These tests pin the inputs
that make the cross-run download addressable.
"""

from __future__ import annotations

import unittest
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github/workflows/publish-defense-pack.yml"


def _workflow() -> dict[Any, Any]:
    value = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


def _download_step() -> dict[str, Any]:
    steps = _workflow()["jobs"]["publish"]["steps"]
    [step] = [
        item
        for item in steps
        if str(item.get("uses", "")).startswith("actions/download-artifact@")
    ]
    assert isinstance(step, dict)
    return step


class PublishWorkflowCompilationDownloadTests(unittest.TestCase):
    def test_dispatch_names_the_run_that_produced_the_compilation(self) -> None:
        # PyYAML reads the bare `on:` key as boolean True.
        inputs = _workflow()[True]["workflow_dispatch"]["inputs"]
        self.assertIn("compilation_run_id", inputs)
        self.assertTrue(inputs["compilation_run_id"]["required"])

    def test_download_reads_that_run_not_the_publish_run(self) -> None:
        options = _download_step()["with"]
        self.assertEqual(options["name"], "${{ inputs.compilation_artifact }}")
        self.assertEqual(options["run-id"], "${{ inputs.compilation_run_id }}")
        # Without a token v4 ignores run-id and reads the current run.
        self.assertEqual(options["github-token"], "${{ github.token }}")

    def test_the_token_may_read_actions_artifacts(self) -> None:
        self.assertEqual(_workflow()["permissions"]["actions"], "read")


if __name__ == "__main__":
    unittest.main()
