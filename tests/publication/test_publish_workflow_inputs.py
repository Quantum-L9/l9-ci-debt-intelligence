"""The publish workflow must be able to reach its input and finish a release.

``publish-defense-pack.yml`` runs on a schedule or by hand, so no pull request
ever runs it; these tests are the only check on it.

* Request. A request is complete, or empty. An empty one, which is what the
  schedule sends, follows the newest experimental pack and publishes only to add
  a rule. Shadow and stable need a complete one.

* Input. The corpus lives on the C1 ingress host, which no Actions run here
  can reach. l9-deploy's ``corpus-ingest.yml`` builds and verifies a snapshot
  there, and that private repository keeps the archive. This job reads it by
  commit, path and digest, so no person carries a file between the two.
  Everything after the snapshot -- analytics, compilation and publication --
  runs in the job. Three earlier inputs did not work: a draft release a person
  had to fill (``snapshot_release_tag``), a compilation the operator had to
  build on C1 (``compilation_release_tag``), and a current-run artifact that
  could never exist (``compilation_artifact``).
* Outcome. A run that published nothing ended green with one line in its
  summary, and a run took any snapshot of the last 36 hours without saying
  whose night it was, so a night whose ingest failed looked like a quiet one.
  The run now reports what it did, and a scheduled run whose snapshot is not
  from today's ingest ends red at a step named for that.
* Release. ``gh release create --verify-tag`` aborts when the tag does not
  already exist, and nothing creates ``defense-v<version>`` beforehand, so
  the last step could never succeed.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github/workflows/publish-defense-pack.yml"
FULL_SHA = re.compile(r"^[^@\s]+@[0-9a-f]{40}$")

#: The order the job must run the lifecycle in, by step name.
LIFECYCLE = (
    "Install Semgrep (isolated)",
    "Settle the request",
    "Fetch last night's snapshot",
    "Check the snapshot inputs",
    "Fetch the verified snapshot",
    "Check and unpack the snapshot",
    "Locate and verify snapshot",
    "Build and verify analytics",
    "Compile and verify candidates",
    "Assemble defense pack",
    "Decide whether to publish",
    "Restore signing key",
    "Sign defense pack",
    "Verify signed pack",
    "Create immutable GitHub Release",
    "Report the outcome",
    "Tonight's ingest kept a snapshot",
    "Upload pipeline evidence",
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
    def test_it_runs_after_the_nightly_ingest_or_by_hand(self) -> None:
        # PyYAML reads the bare `on:` key as boolean True.
        triggers = _workflow()[True]
        self.assertEqual({"schedule", "workflow_dispatch"}, set(triggers))
        self.assertEqual([{"cron": "43 12 * * *"}], triggers["schedule"])

    def test_dispatch_names_one_exact_snapshot_or_nothing(self) -> None:
        inputs = _workflow()[True]["workflow_dispatch"]["inputs"]
        for name in ("snapshot_commit", "snapshot_path", "snapshot_sha256"):
            self.assertEqual("", inputs[name]["default"], name)
        self.assertEqual("experimental", inputs["channel"]["default"])
        for retired in (
            "snapshot_release_tag",
            "compilation_release_tag",
            "compilation_artifact",
        ):
            self.assertNotIn(retired, inputs)

    def test_the_read_token_reaches_the_two_snapshot_reads_only(self) -> None:
        token = "${{ secrets.L9_GITHUB_READ_TOKEN }}"
        holders = [step["name"] for step in _steps() if token in str(step)]
        self.assertEqual(
            ["Fetch last night's snapshot", "Fetch the verified snapshot"], holders
        )
        settings = _step("Fetch the verified snapshot")["with"]
        self.assertEqual("Quantum-L9/l9-deploy", settings["repository"])
        self.assertEqual("${{ inputs.snapshot_commit }}", settings["ref"])
        self.assertEqual("${{ inputs.snapshot_path }}", settings["sparse-checkout"])
        self.assertIs(settings["persist-credentials"], False)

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


def _pack(path: Path, *rules: str) -> Path:
    document = {
        "taxonomy_version": "1.0.0",
        "rules": [{"canonical_rule_id": rule} for rule in rules],
    }
    content = json.dumps(document).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(path, "w:gz") as stream:
        member = tarfile.TarInfo("defense-pack.json")
        member.size = len(content)
        stream.addfile(member, io.BytesIO(content))
    return path


class ScheduledPublicationTests(unittest.TestCase):
    """Each new step's own script, run against stand-ins for ``gh`` and the CLI."""

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()

    def _fake(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text(f"#!/bin/bash\n{body}\n", encoding="utf-8")
        path.chmod(0o755)

    def _step_outputs(self, name: str, **env: str) -> tuple[int, dict[str, str], str]:
        written = self.root / "outputs"
        written.write_text("", encoding="utf-8")
        result = subprocess.run(
            ["bash", "-c", _step(name)["run"]],
            cwd=self.root,
            env={
                "PATH": f"{self.bin}:{os.environ['PATH']}",
                "GITHUB_OUTPUT": str(written),
                "GITHUB_STEP_SUMMARY": str(self.root / "summary"),
                "GITHUB_REPOSITORY": "Quantum-L9/l9-ci-debt-intelligence",
                **env,
            },
            capture_output=True,
            text=True,
            check=False,
        )
        lines = written.read_text(encoding="utf-8").splitlines()
        outputs = dict(line.split("=", 1) for line in lines)
        return result.returncode, outputs, result.stdout + result.stderr

    def _settle(self, **named: str) -> tuple[int, dict[str, str], str]:
        names = ("COMMIT", "ARCHIVE", "SHA256", "VERSION", "TAXONOMY", "PREVIOUS")
        request = dict.fromkeys(names, "") | {"CHANNEL": "experimental"} | named
        return self._step_outputs("Settle the request", **request)

    def test_an_empty_request_follows_the_newest_experimental_pack(self) -> None:
        released = _pack(self.root / "released.tar.gz", "L9-ONE")
        tags = "defense-v0.1.0-exp.9 defense-v0.1.0-exp.10 defense-v0.1.0 v9.9.9"
        self._fake("l9-intelligence", 'echo "$@" >> asked')
        self._fake(
            "gh",
            f"if [ \"$1\" = api ]; then printf '%s\\n' {tags}; else\n"
            f'echo "$@" >> asked; cp {released} dist/previous/l9-pack.tar.gz; fi',
        )
        code, outputs, said = self._settle()
        self.assertEqual(0, code, said)
        self.assertEqual(
            {"automatic": "true", "version": "0.1.0-exp.11", "taxonomy": "1.0.0"},
            outputs,
        )
        asked = (self.root / "asked").read_text(encoding="utf-8")
        self.assertIn("release download defense-v0.1.0-exp.10", asked)
        self.assertIn("verify-defense-pack", asked)

    def test_only_the_experimental_channel_publishes_by_itself(self) -> None:
        for channel in ("shadow", "stable"):
            with self.subTest(channel=channel):
                self.assertNotEqual(0, self._settle(CHANNEL=channel)[0])

    def test_a_named_request_is_taken_as_it_is_and_must_be_complete(self) -> None:
        named = {"COMMIT": "a" * 40, "VERSION": "1.0.0", "TAXONOMY": "1.0.0"}
        code, outputs, said = self._settle(CHANNEL="stable", **named)
        self.assertEqual(0, code, said)
        self.assertEqual("false", outputs["automatic"])
        self.assertEqual("1.0.0", outputs["version"])
        self.assertNotEqual(0, self._settle(COMMIT="a" * 40)[0])

    def _fetch(
        self, runs: str, kept: str, listed: str
    ) -> tuple[int, dict[str, str], str]:
        """Run the fetch step against ingest runs given as ``id day conclusion``.

        ``day`` is ``today`` or ``yesterday``, resolved when ``gh`` is called.
        """
        lines = " ".join(
            f'"{run} $(date -u -d {day} +%Y-%m-%d)T11:17:00Z {conclusion}"'
            for run, day, conclusion in (line.split() for line in runs.split(","))
        )
        self._fake(
            "gh",
            'case "$2" in\n'
            f"*corpus-ingest.yml/runs*) printf '%s\\n' {lines};;\n"
            f'*/runs/{kept}/artifacts*) echo "5 sha256:{listed}";;\n'
            f"*/artifacts/5/zip) cat {self.root}/a.zip;;\nesac",
        )
        # Each case is its own run, and a run starts without a snapshot.
        shutil.rmtree(self.root / "snapshot-source", ignore_errors=True)
        return self._step_outputs("Fetch last night's snapshot")

    def test_last_nights_snapshot_comes_from_the_newest_ingest_that_kept_one(
        self,
    ) -> None:
        with zipfile.ZipFile(self.root / "a.zip", "w") as archive:
            archive.writestr("snapshot.tar.gz", b"snapshot")
        digest = hashlib.sha256((self.root / "a.zip").read_bytes()).hexdigest()
        runs = "42 today success,41 today success"
        for case, kept, listed, expected in (
            ("a dry run came later", "41", digest, 0),
            ("altered", "41", "0" * 64, 1),
            ("none kept", "7", digest, 1),
        ):
            with self.subTest(case=case):
                code, outputs, said = self._fetch(runs, kept, listed)
                self.assertEqual(expected, code, said)
                if expected == 0:
                    snapshot = hashlib.sha256(b"snapshot").hexdigest()
                    self.assertEqual(snapshot, outputs["sha256"])
                    self.assertEqual("41", outputs["snapshot_run"])

    def test_the_fetch_says_whether_the_snapshot_is_tonights(self) -> None:
        with zipfile.ZipFile(self.root / "a.zip", "w") as archive:
            archive.writestr("snapshot.tar.gz", b"snapshot")
        digest = hashlib.sha256((self.root / "a.zip").read_bytes()).hexdigest()
        for case, runs, kept, code, night, ingest in (
            ("tonight's", "42 today success", "42", 0, "tonight", "kept_snapshot"),
            (
                "tonight's ingest failed",
                "42 today failure,41 yesterday success",
                "41",
                0,
                "earlier",
                "failed",
            ),
            (
                "tonight's ingest is still running",
                "42 today null,41 yesterday success",
                "41",
                0,
                "earlier",
                "running",
            ),
            (
                "no ingest ran tonight",
                "41 yesterday success",
                "41",
                0,
                "earlier",
                "missing",
            ),
            (
                "tonight's ingest kept nothing",
                "42 today success,41 yesterday success",
                "41",
                0,
                "earlier",
                "no_snapshot",
            ),
            (
                "a failed ingest keeps no snapshot",
                "42 today failure",
                "42",
                1,
                "none",
                "failed",
            ),
            ("no ingest at all", "", "7", 1, "none", "missing"),
        ):
            with self.subTest(case=case):
                if runs:
                    found, outputs, said = self._fetch(runs, kept, digest)
                else:
                    self._fake("gh", "true")
                    found, outputs, said = self._step_outputs(
                        "Fetch last night's snapshot"
                    )
                self.assertEqual(code, found, said)
                self.assertEqual(night, outputs["snapshot_night"], said)
                self.assertEqual(ingest, outputs["ingest_tonight"], said)

    def _reported(self, **env: str) -> tuple[dict[str, str], dict[str, Any], str]:
        given = {
            "AUTOMATIC": "true",
            "VERSION": "0.1.0-exp.2",
            "PUBLISH": "",
            "ADDED": "",
            "RELEASED": "",
            "JOB_STATUS": "success",
            "SNAPSHOT_NIGHT": "tonight",
            "INGEST_TONIGHT": "kept_snapshot",
            "SNAPSHOT_RUN": "42",
            "SNAPSHOT_CREATED": "2026-12-24T11:17:00Z",
        } | env
        (self.root / "summary").unlink(missing_ok=True)
        code, outputs, said = self._step_outputs("Report the outcome", **given)
        self.assertEqual(0, code, said)
        document = json.loads(
            (self.root / "evidence/publication-outcome.json").read_text("utf-8")
        )
        for key in ("publication", "snapshot_night", "ingest_tonight"):
            self.assertEqual(outputs[key], document[key])
        summary = (self.root / "summary").read_text(encoding="utf-8")
        return outputs, document, summary + said

    def test_the_outcome_tells_no_new_pack_from_a_stopped_run(self) -> None:
        outputs, document, said = self._reported(
            PUBLISH="true", ADDED="L9-TWO", RELEASED="success"
        )
        self.assertEqual("published", outputs["publication"])
        self.assertEqual("0.1.0-exp.2", document["pack_version"])
        self.assertEqual(["L9-TWO"], document["rules_added"])
        self.assertIn("## Published defense pack 0.1.0-exp.2", said)

        outputs, document, said = self._reported(PUBLISH="false")
        self.assertEqual("nothing_new_qualified", outputs["publication"])
        self.assertIsNone(document["pack_version"])
        self.assertEqual([], document["rules_added"])
        self.assertIn("## No new pack: nothing new qualified", said)
        self.assertIn("::notice title=No new pack::", said)

        for case, env in (
            ("stopped before the decision", {"JOB_STATUS": "failure"}),
            ("refused at signing", {"PUBLISH": "true", "JOB_STATUS": "failure"}),
            ("a rule lost", {"PUBLISH": "false", "JOB_STATUS": "failure"}),
            ("nothing recorded", {}),
        ):
            with self.subTest(case=case):
                outputs, document, said = self._reported(**env)
                self.assertEqual("stopped", outputs["publication"])
                self.assertIsNone(document["pack_version"])
                self.assertIn("::error title=No new pack::", said)

    def test_the_outcome_names_the_gates_a_refusal_reported(self) -> None:
        report = self.root / "dist/publication-manifest.gate-report.json"
        report.parent.mkdir(parents=True)
        report.write_text(
            json.dumps(
                {
                    "gates": {
                        "schema_valid": {"status": "met"},
                        "leverage_threshold_met": {"status": "not_met"},
                        "compatibility_tested": {"status": "unknown"},
                    }
                }
            ),
            encoding="utf-8",
        )
        _, document, said = self._reported(PUBLISH="true", JOB_STATUS="failure")
        self.assertEqual(
            ["leverage_threshold_met (not_met)", "compatibility_tested (unknown)"],
            document["gates_not_met"],
        )
        self.assertIn("Gates not met: leverage_threshold_met (not_met)", said)

    def test_the_outcome_says_where_the_snapshot_came_from(self) -> None:
        for case, env, night, ingest, text in (
            ("tonight's", {}, "tonight", "kept_snapshot", "tonight's ingest, run 42"),
            (
                "reused",
                {"SNAPSHOT_NIGHT": "earlier", "INGEST_TONIGHT": "failed"},
                "earlier",
                "failed",
                "**Snapshot reused from an earlier night**",
            ),
            (
                "none",
                {"SNAPSHOT_NIGHT": "none", "INGEST_TONIGHT": "missing"},
                "none",
                "missing",
                "**No snapshot.** Tonight's ingest: missing.",
            ),
            (
                "the fetch never settled it",
                {"SNAPSHOT_NIGHT": "", "INGEST_TONIGHT": "", "JOB_STATUS": "failure"},
                "unknown",
                "unknown",
                "**Snapshot origin unknown**",
            ),
            (
                "named by hand",
                {"AUTOMATIC": "false", "SNAPSHOT_NIGHT": "", "INGEST_TONIGHT": ""},
                "named",
                "not_checked",
                "the one this request named",
            ),
        ):
            with self.subTest(case=case):
                outputs, _, said = self._reported(PUBLISH="false", **env)
                self.assertEqual(night, outputs["snapshot_night"])
                self.assertEqual(ingest, outputs["ingest_tonight"])
                self.assertIn(text, said)

    def test_a_scheduled_run_without_tonights_snapshot_does_not_end_green(
        self,
    ) -> None:
        name = "Tonight's ingest kept a snapshot"
        for night, code in (("tonight", 0), ("earlier", 1), ("none", 1), ("", 1)):
            with self.subTest(night=night):
                found, _, said = self._step_outputs(
                    name, SNAPSHOT_NIGHT=night, INGEST_TONIGHT="failed"
                )
                self.assertEqual(code, found, said)
                if code:
                    self.assertIn("::error title=Ingest missing::", said)
        # It runs whatever came before, and only for the schedule's request: a
        # named snapshot is not a night's.
        self.assertEqual(
            "${{ always() && steps.request.outputs.automatic == 'true' }}",
            _step(name)["if"],
        )
        self.assertEqual("always()", _step("Report the outcome")["if"])
        self.assertEqual(
            "${{ steps.outcome.outputs.snapshot_night }}",
            _step(name)["env"]["SNAPSHOT_NIGHT"],
        )

    def test_the_outcome_is_readable_outside_the_run(self) -> None:
        outputs = _workflow()["jobs"]["publish"]["outputs"]
        for key in ("publication", "snapshot_night", "ingest_tonight"):
            self.assertEqual(f"${{{{ steps.outcome.outputs.{key} }}}}", outputs[key])
        uploaded = _step("Upload pipeline evidence")
        self.assertEqual("always()", uploaded["if"])
        paths = uploaded["with"]["path"].split()
        self.assertIn("evidence/", paths)
        self.assertIn("dist/publication-manifest.gate-report.json", paths)

    def test_by_itself_it_publishes_only_to_add_a_rule(self) -> None:
        for case, automatic, built, code, publish in (
            ("nothing new", "true", ("L9-ONE",), 0, "false"),
            ("a new rule", "true", ("L9-ONE", "L9-TWO"), 0, "true"),
            ("a rule lost", "true", ("L9-TWO",), 1, None),
            ("asked for by hand", "false", ("L9-TWO",), 0, "true"),
        ):
            with self.subTest(case=case):
                _pack(self.root / "dist/previous/pack.tar.gz", "L9-ONE")
                path = _pack(self.root / "dist/built.tar.gz", *built)
                (self.root / "dist/build-result.json").write_text(
                    json.dumps({"archive_path": str(path)}), encoding="utf-8"
                )
                found, outputs, said = self._step_outputs(
                    "Decide whether to publish", AUTOMATIC=automatic, VERSION="x"
                )
                self.assertEqual(code, found, said)
                self.assertEqual(publish, outputs.get("publish"))

    def test_nothing_is_signed_or_released_without_that_decision(self) -> None:
        for name in (
            "Restore signing key",
            "Sign defense pack",
            "Verify signed pack",
            "Create immutable GitHub Release",
        ):
            with self.subTest(step=name):
                self.assertEqual(
                    "${{ steps.decide.outputs.publish == 'true' }}", _step(name)["if"]
                )


if __name__ == "__main__":
    unittest.main()
