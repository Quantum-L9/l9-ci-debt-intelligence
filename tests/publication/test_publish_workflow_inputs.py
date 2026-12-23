"""The publish workflow must be able to reach its input and finish a release.

``publish-defense-pack.yml`` is ``workflow_dispatch``-only, so no pull request
ever runs it; these tests are the only check on its structure.

* Input. The corpus lives on the C1 ingress host, which no Actions run here
  can reach. l9-deploy's ``corpus-ingest.yml`` builds and verifies a snapshot
  there, and that private repository keeps the archive. This job reads it by
  commit, path and digest, so no person carries a file between the two.
  Everything after the snapshot -- analytics, compilation and publication --
  runs in the job. Three earlier inputs did not work: a draft release a person
  had to fill (``snapshot_release_tag``), a compilation the operator had to
  build on C1 (``compilation_release_tag``), and a current-run artifact that
  could never exist (``compilation_artifact``).
* Release. ``gh release create --verify-tag`` aborts when the tag does not
  already exist, and nothing creates ``defense-v<version>`` beforehand, so
  the last step could never succeed.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import subprocess
import tarfile
import tempfile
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
    "Check the snapshot inputs",
    "Fetch the verified snapshot",
    "Check and unpack the snapshot",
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
    def test_dispatch_names_one_exact_snapshot(self) -> None:
        # PyYAML reads the bare `on:` key as boolean True.
        inputs = _workflow()[True]["workflow_dispatch"]["inputs"]
        for name in ("snapshot_commit", "snapshot_path", "snapshot_sha256"):
            self.assertTrue(inputs[name]["required"], name)
        for retired in (
            "snapshot_release_tag",
            "compilation_release_tag",
            "compilation_artifact",
        ):
            self.assertNotIn(retired, inputs)

    def test_the_read_token_reaches_the_snapshot_checkout_only(self) -> None:
        token = "${{ secrets.L9_GITHUB_READ_TOKEN }}"
        holders = [step["name"] for step in _steps() if token in str(step)]
        self.assertEqual(["Fetch the verified snapshot"], holders)
        settings = _step("Fetch the verified snapshot")["with"]
        self.assertEqual("Quantum-L9/l9-deploy", settings["repository"])
        self.assertEqual("${{ inputs.snapshot_commit }}", settings["ref"])
        self.assertEqual("${{ inputs.snapshot_path }}", settings["sparse-checkout"])
        self.assertIs(settings["persist-credentials"], False)
        self.assertEqual(["workflow_dispatch"], list(_workflow()[True]))

    def test_no_step_reads_a_current_run_artifact(self) -> None:
        for step in _steps():
            self.assertFalse(
                str(step.get("uses", "")).startswith("actions/download-artifact"),
                step,
            )

    def _run(self, name: str, root: Path, **env: str) -> int:
        """The step's own script, run in ``root`` with these inputs."""
        return subprocess.run(
            ["bash", "-c", _step(name)["run"]],
            cwd=root,
            env={"PATH": os.environ["PATH"], **env},
            capture_output=True,
            check=False,
        ).returncode

    def test_only_an_exact_campaign_archive_is_accepted(self) -> None:
        good = {
            "COMMIT": "a" * 40,
            "ARCHIVE": "docs/campaigns/ci-learning-mesh/snapshot.tar.gz",
            "SHA256": "b" * 64,
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(0, self._run("Check the snapshot inputs", root, **good))
            for name, value in (
                ("COMMIT", "main"),
                ("ARCHIVE", "docs/campaigns/../../etc/x.tar.gz"),
                ("ARCHIVE", "environments/prod.tar.gz"),
                ("SHA256", ""),
            ):
                with self.subTest(input=name, value=value):
                    inputs = {**good, name: value}
                    self.assertNotEqual(
                        0, self._run("Check the snapshot inputs", root, **inputs)
                    )

    def test_the_archive_must_match_its_digest_and_unpack_inside(self) -> None:
        name = "Check and unpack the snapshot"
        archive = "docs/campaigns/ci-learning-mesh/snapshot.tar.gz"
        for case, member, expected in (
            ("verified", "cs_1/manifest.json", 0),
            ("altered", "cs_1/manifest.json", 1),
            ("escaping", "../outside", 1),
        ):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                path = root / "snapshot-source" / archive
                path.parent.mkdir(parents=True)
                with tarfile.open(path, "w:gz") as stream:
                    stream.addfile(tarfile.TarInfo(member), io.BytesIO())
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if case == "altered":
                    digest = "0" * 64
                code = self._run(name, root, ARCHIVE=archive, SHA256=digest)
                self.assertEqual(expected, min(code, 1))
                unpacked = (root / "incoming-snapshot/cs_1/manifest.json").is_file()
                self.assertEqual(case == "verified", unpacked)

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
