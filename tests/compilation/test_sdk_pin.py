"""The SDK pin has one source of truth: ``uv.lock`` (CIA-INTEL-BIND).

Core's binding engine moves the ``l9-ci`` pin by rewriting ``pyproject.toml``
and relocking, and nothing else. So the revision a reference records as its
pin is read from ``uv.lock`` rather than written in source.

``binding_errors`` checks one tree: the lock was resolved from the pyproject
ref, ``locked_sdk_pin`` reads the lock's commit, and that commit is the one the
ref names. A commit ref is compared directly. A release-tag ref (what Core's
refresh writes) is compared through an independent resolution of the tag: the
installed ``l9-ci``'s PEP 610 record (``requested_revision`` -> ``commit_id``),
which pip or uv wrote when it fetched that tag. The real checkout must have no
errors; constructed trees prove each mismatch is reported.
"""

from __future__ import annotations

import importlib.metadata
import json
import re
import tempfile
import tomllib
import unittest
import unittest.mock
from pathlib import Path
from typing import Any

from l9_debt_intelligence.compilation import emitters
from l9_debt_intelligence.compilation.regression import (
    SDK_REVISION,
    locked_sdk_pin,
)
from l9_debt_intelligence.historical.bootstrap import repository_root

ROOT = repository_root()
SDK_REPO = "https://github.com/Quantum-L9/l9-ci-sdk"
SDK_URL = f"git+{SDK_REPO}@"
COMMIT = re.compile(r"[0-9a-f]{40}")
SOURCE = re.compile(
    r"https://github\.com/Quantum-L9/l9-ci-sdk\?rev=(?P<rev>[^#]+)#(?P<commit>.+)"
)

#: Installed-SDK resolution of a ref: the PEP 610 ``vcs_info`` of ``l9-ci``.
Resolution = dict[str, Any] | None


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def pyproject_ref(root: Path) -> str:
    """The ref the ``dev`` extra pins ``l9-ci`` to: a commit or a release tag."""
    dev = _toml(root / "pyproject.toml")["project"]["optional-dependencies"]["dev"]
    [spec] = [item for item in dev if item.startswith("l9-ci @ ")]
    url, _, marker = spec.partition(";")
    # uv add normalises python_version to python_full_version; same condition.
    assert marker.strip() in {
        "python_version >= '3.12'",
        "python_full_version >= '3.12'",
    }, spec
    assert url.strip().startswith(f"l9-ci @ {SDK_URL}"), spec
    return url.strip().removeprefix(f"l9-ci @ {SDK_URL}")


def lock_source(root: Path) -> tuple[str | None, str | None]:
    """(requested rev, resolved commit) of l9-ci as ``uv.lock`` spells them."""
    [entry] = [
        item for item in _toml(root / "uv.lock")["package"] if item["name"] == "l9-ci"
    ]
    match = SOURCE.fullmatch(str(entry.get("source", {}).get("git", "")))
    if match is None:
        return None, None
    return match["rev"], match["commit"]


def installed_resolution() -> Resolution:
    """How the installed ``l9-ci`` resolved its ref, from its own install record."""
    try:
        record = importlib.metadata.distribution("l9-ci").read_text("direct_url.json")
    except importlib.metadata.PackageNotFoundError:
        return None
    vcs_info = json.loads(record).get("vcs_info") if record else None
    return vcs_info if isinstance(vcs_info, dict) else None


def binding_errors(root: Path, resolution: Resolution) -> list[str]:
    """Every way the pyproject pin, ``uv.lock`` and the code's pin disagree."""
    errors: list[str] = []
    ref = pyproject_ref(root)
    rev, commit = lock_source(root)
    if rev != ref:
        errors.append(f"uv.lock rev {rev} is not the pyproject ref {ref}")
    if commit is None or not COMMIT.fullmatch(commit):
        errors.append(f"uv.lock records no resolved commit for {ref}")
    pin = locked_sdk_pin(root)["revision"]
    if pin != commit or pin is None:
        errors.append(f"locked_sdk_pin reads {pin}, uv.lock commit is {commit}")
    if COMMIT.fullmatch(ref):
        if ref != commit:
            errors.append(f"pyproject commit {ref} is not the locked {commit}")
    elif resolution is None or resolution.get("requested_revision") != ref:
        errors.append(f"tag {ref} has no independent resolution to compare")
    elif resolution.get("commit_id") != commit:
        errors.append(
            f"tag {ref} resolves to {resolution.get('commit_id')}, "
            f"uv.lock locks {commit}"
        )
    return errors


A = "a" * 40
B = "b" * 40


def _tree(
    root: Path, ref: str, source: str, *, version: str = "2.1.0", name: str = ""
) -> Path:
    (root / "pyproject.toml").write_text(
        "[project]\n"
        f'name = "{name or "l9-ci-debt-intelligence"}"\n'
        "[project.optional-dependencies]\n"
        f"dev = [\"l9-ci @ {SDK_URL}{ref} ; python_full_version >= '3.12'\"]\n",
        encoding="utf-8",
    )
    (root / "uv.lock").write_text(
        f'[[package]]\nname = "l9-ci"\nversion = "{version}"\n'
        f'source = {{ git = "{source}" }}\n',
        encoding="utf-8",
    )
    return root


def _source(rev: str, commit: str) -> str:
    return f"{SDK_REPO}?rev={rev}#{commit}"


class CheckoutBindingTests(unittest.TestCase):
    """This checkout: pyproject, uv.lock, the code and the installed SDK agree."""

    def test_checkout_has_no_binding_errors(self) -> None:
        self.assertEqual([], binding_errors(ROOT, installed_resolution()))

    def test_code_revision_is_the_commit_the_installed_sdk_resolved(self) -> None:
        # Independent of uv.lock: the installer recorded what it fetched.
        resolution = installed_resolution()
        self.assertIsNotNone(resolution, "l9-ci (dev extra) is not installed")
        assert resolution is not None
        self.assertRegex(str(SDK_REVISION), COMMIT)
        self.assertEqual(resolution["commit_id"], SDK_REVISION)

    def test_project_metadata_in_the_lock_names_the_same_ref(self) -> None:
        ref = pyproject_ref(ROOT)
        [project] = [
            item
            for item in _toml(ROOT / "uv.lock")["package"]
            if item["name"] == "l9-ci-debt-intelligence"
        ]
        [requirement] = [
            item
            for item in project["metadata"]["requires-dist"]
            if item["name"] == "l9-ci"
        ]
        self.assertTrue(requirement["git"].endswith(f"?rev={ref}"), requirement)

    def test_no_literal_sdk_commit_in_source(self) -> None:
        _, commit = lock_source(ROOT)
        assert commit is not None
        offenders = [
            str(path.relative_to(ROOT))
            for top in ("src", "tests")
            for path in (ROOT / top).rglob("*.py")
            if commit[:8] in path.read_text(encoding="utf-8")
        ]
        self.assertEqual([], offenders)


class BindingCheckTests(unittest.TestCase):
    """Constructed trees: each disagreement is reported, agreement is not."""

    def _errors(
        self, ref: str, source: str, resolution: Resolution = None
    ) -> list[str]:
        with tempfile.TemporaryDirectory() as directory:
            return binding_errors(_tree(Path(directory), ref, source), resolution)

    def test_commit_pin_that_agrees_reads_the_locked_commit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _tree(Path(directory), A, _source(A, A))
            self.assertEqual([], binding_errors(root, None))
            self.assertEqual({"version": "2.1.0", "revision": A}, locked_sdk_pin(root))

    def test_lock_commit_that_differs_from_the_pyproject_commit_fails(self) -> None:
        errors = self._errors(A, _source(A, B))
        self.assertIn(f"pyproject commit {A} is not the locked {B}", errors)

    def test_stale_lock_for_another_ref_fails(self) -> None:
        errors = self._errors(A, _source(B, B))
        self.assertIn(f"uv.lock rev {B} is not the pyproject ref {A}", errors)

    def test_malformed_lock_source_has_no_pin_and_fails(self) -> None:
        for source in (f"{SDK_REPO}?rev={A}", _source(A, "not-a-commit")):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as path:
                root = _tree(Path(path), A, source)
                self.assertIsNone(locked_sdk_pin(root)["revision"])
                self.assertIn(
                    f"locked_sdk_pin reads None, uv.lock commit is "
                    f"{lock_source(root)[1]}",
                    binding_errors(root, None),
                )

    def test_tag_pin_resolved_to_the_locked_commit_agrees(self) -> None:
        resolution = {"requested_revision": "v2.1.0", "commit_id": A}
        with tempfile.TemporaryDirectory() as directory:
            root = _tree(Path(directory), "v2.1.0", _source("v2.1.0", A))
            self.assertEqual([], binding_errors(root, resolution))
            self.assertEqual({"version": "2.1.0", "revision": A}, locked_sdk_pin(root))

    def test_tag_pin_whose_commit_differs_from_the_lock_fails(self) -> None:
        resolution = {"requested_revision": "v2.1.0", "commit_id": B}
        errors = self._errors("v2.1.0", _source("v2.1.0", A), resolution)
        self.assertIn(f"tag v2.1.0 resolves to {B}, uv.lock locks {A}", errors)

    def test_tag_pin_without_an_independent_resolution_fails(self) -> None:
        for resolution in (None, {"requested_revision": A, "commit_id": A}):
            with self.subTest(resolution=resolution):
                errors = self._errors("v2.1.0", _source("v2.1.0", A), resolution)
                self.assertIn(
                    "tag v2.1.0 has no independent resolution to compare", errors
                )


class UnknownPinTests(unittest.TestCase):
    """Without a resolvable lock the pin is unknown, never a remembered value."""

    def test_no_lock_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(
                {"version": None, "revision": None}, locked_sdk_pin(Path(directory))
            )

    def test_a_lock_beside_another_project_is_not_taken(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = _tree(Path(directory), A, _source(A, A), name="someone-else")
            self.assertEqual({"version": None, "revision": None}, locked_sdk_pin(root))

    def test_unknown_pin_limitation_names_the_executed_revision(self) -> None:
        with unittest.mock.patch.object(emitters, "SDK_REVISION", None):
            limitations = emitters._provenance_limitations(
                {"package": "l9-ci", "version": "2.1.0", "revision": A}
            )
        self.assertEqual(
            [
                "sdk pin unknown: uv.lock records no l9-ci commit for this "
                f"checkout; executed {A}"
            ],
            limitations,
        )

    def test_unknown_pin_with_no_executed_revision_is_still_unknown(self) -> None:
        with unittest.mock.patch.object(emitters, "SDK_REVISION", None):
            limitations = emitters._provenance_limitations(
                {"package": None, "version": None, "revision": None}
            )
        self.assertEqual(
            [
                "sdk pin unknown: uv.lock records no l9-ci commit for this "
                "checkout; executed None"
            ],
            limitations,
        )

    def test_reference_with_unknown_pin_records_none_and_the_limitation(
        self,
    ) -> None:
        candidate = {
            "candidate_id": "candidate_0123456789abcdef",
            "match_contract": {"canonical_rule_id": "L9-PYTHON-BROAD-EXCEPT"},
            "source_snapshot_id": "snapshot_x",
            "analysis_run_id": "analysis_x",
            "recurrence_fingerprint": "fingerprint_x",
        }
        with (
            unittest.mock.patch.object(emitters, "SDK_REVISION", None),
            unittest.mock.patch.object(emitters, "SDK_VERSION", None),
        ):
            reference = emitters.semgrep_reference(
                candidate, [], {"package": "l9-ci", "version": "2.1.0", "revision": A}
            )
        self.assertEqual(
            {"version": None, "revision": None}, reference["sdk"]["pinned"]
        )
        self.assertEqual(A, reference["sdk"]["executed"]["revision"])
        self.assertIn(
            "sdk pin unknown: uv.lock records no l9-ci commit for this "
            f"checkout; executed {A}",
            reference["limitations"],
        )
        self.assertFalse(
            any(item.startswith("sdk provenance") for item in reference["limitations"])
        )


if __name__ == "__main__":
    unittest.main()
