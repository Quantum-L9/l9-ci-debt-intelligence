"""The publish workflow must be able to reach the compilation it publishes.

``publish-defense-pack.yml`` is ``workflow_dispatch``-only. It downloaded the
verified compilation with ``actions/download-artifact@v4`` keyed by ``name``
alone, and v4 then reads only the *current* run's artifacts ("By default, the
permissions are scoped so they can only download Artifacts within the current
workflow run" -- actions/download-artifact v4 README). A dispatched publish
run uploads nothing, and the compilation is built on the corpus host, which no
Actions run can reach, so no run uploads it either: the first hop of the first
publication failed before anything was signed.

The compilation is staged instead as the ``compilation.tar.gz`` asset of a
draft release on this repository, named by a dispatch input. These tests pin
that transport, the integrity gate after it, and the repository's SHA-pinning
rule for every action the workflow uses.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github/workflows/publish-defense-pack.yml"
FULL_SHA = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")


def _workflow() -> dict[Any, Any]:
    value = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


def _steps() -> list[dict[str, Any]]:
    steps = _workflow()["jobs"]["publish"]["steps"]
    assert isinstance(steps, list)
    return steps


def _step(name: str) -> dict[str, Any]:
    [step] = [item for item in _steps() if item.get("name") == name]
    return step


class PublishWorkflowCompilationTransportTests(unittest.TestCase):
    def test_dispatch_names_the_staging_release(self) -> None:
        # PyYAML reads the bare `on:` key as boolean True.
        inputs = _workflow()[True]["workflow_dispatch"]["inputs"]
        self.assertTrue(inputs["compilation_release_tag"]["required"])
        # The artifact input could never be satisfied; it is replaced, not kept
        # beside the new transport.
        self.assertNotIn("compilation_artifact", inputs)

    def test_no_step_reads_a_current_run_artifact(self) -> None:
        for step in _steps():
            self.assertFalse(
                str(step.get("uses", "")).startswith("actions/download-artifact"),
                step,
            )

    def test_the_staged_asset_is_downloaded_from_this_repository(self) -> None:
        step = _step("Download staged compilation")
        script = step["run"]
        self.assertIn('gh release download "${STAGING_TAG}"', script)
        self.assertIn('--repo "${GITHUB_REPOSITORY}"', script)
        self.assertIn("--pattern compilation.tar.gz", script)
        # The input reaches the shell through env, never inline interpolation.
        self.assertEqual(
            step["env"]["STAGING_TAG"], "${{ inputs.compilation_release_tag }}"
        )
        self.assertEqual(step["env"]["GH_TOKEN"], "${{ github.token }}")

    def test_verify_compilation_gates_the_download_before_assembly(self) -> None:
        names = [step.get("name") for step in _steps()]
        download = names.index("Download staged compilation")
        verify = names.index("Locate and verify compilation")
        assemble = names.index("Assemble defense pack")
        self.assertLess(download, verify)
        self.assertLess(verify, assemble)
        self.assertIn(
            "l9-intelligence verify-compilation",
            _step("Locate and verify compilation")["run"],
        )

    def test_every_action_is_pinned_to_a_full_commit_sha(self) -> None:
        for step in _steps():
            uses = step.get("uses")
            if uses is not None:
                self.assertRegex(uses, FULL_SHA)


if __name__ == "__main__":
    unittest.main()
