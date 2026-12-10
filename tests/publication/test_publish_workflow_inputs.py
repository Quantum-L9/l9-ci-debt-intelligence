"""The publish workflow must be able to reach its input and finish a release.

``publish-defense-pack.yml`` is ``workflow_dispatch``-only, so no pull request
ever runs it; these tests are the only check on its structure.

* Input. The corpus lives on the C1 ingress host, which no Actions run can
  reach. The operator builds and verifies a snapshot there with the deployed
  install and stages it as the ``snapshot.tar.gz`` asset of a draft release.
  Everything after the snapshot -- analytics, compilation and publication --
  runs in the job, so the corpus host computes nothing beyond its own
  snapshot. The earlier ``compilation_release_tag`` asked the operator to run
  the compiler on C1, and the ``compilation_artifact`` before it read a
  current-run artifact that could never exist.
* Release. ``gh release create --verify-tag`` aborts when the tag does not
  already exist, and nothing creates ``defense-v<version>`` beforehand, so
  the last step could never succeed.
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

#: The order the job must run the lifecycle in, by step name.
LIFECYCLE = (
    "Install Semgrep (isolated)",
    "Download staged snapshot",
    "Locate and verify snapshot",
    "Build and verify analytics",
    "Compile and verify candidates",
    "Assemble defense pack",
    "Sign defense pack",
    "Verify signed pack",
    "Create immutable GitHub Release",
)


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


class PublishWorkflowSnapshotTransportTests(unittest.TestCase):
    def test_dispatch_names_the_staged_snapshot_only(self) -> None:
        # PyYAML reads the bare `on:` key as boolean True.
        inputs = _workflow()[True]["workflow_dispatch"]["inputs"]
        self.assertTrue(inputs["snapshot_release_tag"]["required"])
        for retired in ("compilation_release_tag", "compilation_artifact"):
            self.assertNotIn(retired, inputs)

    def test_no_step_reads_a_current_run_artifact(self) -> None:
        for step in _steps():
            self.assertFalse(
                str(step.get("uses", "")).startswith("actions/download-artifact"),
                step,
            )

    def test_the_staged_asset_is_downloaded_and_extracted_safely(self) -> None:
        step = _step("Download staged snapshot")
        script = step["run"]
        self.assertIn('gh release download "${STAGING_TAG}"', script)
        self.assertIn('--repo "${GITHUB_REPOSITORY}"', script)
        self.assertIn("--pattern snapshot.tar.gz", script)
        self.assertIn("unsafe member path", script)
        self.assertIn("--no-same-owner", script)
        # The input reaches the shell through env, never inline interpolation.
        self.assertEqual(
            step["env"]["STAGING_TAG"], "${{ inputs.snapshot_release_tag }}"
        )

    def test_the_job_runs_every_phase_after_the_snapshot_in_order(self) -> None:
        names = [step.get("name") for step in _steps()]
        positions = [names.index(name) for name in LIFECYCLE]
        self.assertEqual(positions, sorted(positions))
        commands = {
            "Locate and verify snapshot": ("l9-intelligence verify-snapshot",),
            "Build and verify analytics": (
                "l9-intelligence build-analytics",
                "l9-intelligence verify-analytics",
            ),
            "Compile and verify candidates": (
                "l9-intelligence compile-candidates",
                "l9-intelligence verify-compilation",
            ),
        }
        for name, expected in commands.items():
            script = _step(name)["run"]
            for command in expected:
                with self.subTest(step=name, command=command):
                    self.assertIn(command, script)

    def test_an_empty_compilation_stops_before_signing(self) -> None:
        script = _step("Compile and verify candidates")["run"]
        self.assertIn("promotion_eligible_count", script)
        self.assertIn('if [[ "${eligible}" -eq 0 ]]', script)

    def test_semgrep_is_pinned_and_isolated(self) -> None:
        self.assertEqual(
            "pipx install semgrep==1.188.0",
            _step("Install Semgrep (isolated)")["run"].strip(),
        )

    def test_the_release_creates_its_tag_at_the_built_revision(self) -> None:
        script = _step("Create immutable GitHub Release")["run"]
        self.assertNotIn("--verify-tag", script)
        self.assertIn('--target "${GITHUB_SHA}"', script)

    def test_pipeline_evidence_is_uploaded_even_on_failure(self) -> None:
        step = _step("Upload pipeline evidence")
        self.assertEqual("always()", step["if"])
        self.assertIn("evidence/", step["with"]["path"])

    def test_every_action_is_pinned_to_a_full_commit_sha(self) -> None:
        for step in _steps():
            uses = step.get("uses")
            if uses is not None:
                self.assertRegex(uses, FULL_SHA)


if __name__ == "__main__":
    unittest.main()
