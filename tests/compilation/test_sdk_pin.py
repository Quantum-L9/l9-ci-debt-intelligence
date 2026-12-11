"""The SDK pin has one source of truth: ``uv.lock`` (CIA-INTEL-BIND).

Core's binding engine moves the ``l9-ci`` pin by rewriting ``pyproject.toml``
and relocking, and nothing else. So the revision a reference records as its
pin is read from ``uv.lock`` rather than written in source, and these tests
bind the three places together: the code's ``SDK_REVISION`` is the commit
``uv.lock`` locks, and that lock was resolved from the ``pyproject.toml`` pin.
"""

from __future__ import annotations

import re
import tempfile
import tomllib
import unittest
from pathlib import Path
from typing import Any

from l9_debt_intelligence.compilation import emitters, regression
from l9_debt_intelligence.compilation.regression import (
    SDK_REVISION,
    SDK_VERSION,
    locked_sdk_pin,
)
from l9_debt_intelligence.historical.bootstrap import repository_root

ROOT = repository_root()
SDK_URL = "git+https://github.com/Quantum-L9/l9-ci-sdk@"
COMMIT = re.compile(r"[0-9a-f]{40}")


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _pyproject_ref() -> str:
    """The ref the ``dev`` extra pins ``l9-ci`` to: a commit or a release tag."""
    dev = _toml(ROOT / "pyproject.toml")["project"]["optional-dependencies"]["dev"]
    [spec] = [item for item in dev if item.startswith("l9-ci @ ")]
    url, _, marker = spec.partition(";")
    # uv add normalises python_version to python_full_version; same condition.
    assert marker.strip() in {
        "python_version >= '3.12'",
        "python_full_version >= '3.12'",
    }, spec
    assert url.strip().startswith(f"l9-ci @ {SDK_URL}"), spec
    return url.strip().removeprefix(f"l9-ci @ {SDK_URL}")


def _lock_source() -> tuple[str, str, str]:
    """(version, requested rev, resolved commit) of l9-ci in ``uv.lock``."""
    [entry] = [
        item for item in _toml(ROOT / "uv.lock")["package"] if item["name"] == "l9-ci"
    ]
    match = re.fullmatch(
        r"https://github\.com/Quantum-L9/l9-ci-sdk\?rev=(?P<rev>[^#]+)#(?P<commit>.+)",
        entry["source"]["git"],
    )
    assert match is not None, entry["source"]
    return entry["version"], match["rev"], match["commit"]


class SdkPinBindingTests(unittest.TestCase):
    def test_code_revision_is_the_uv_lock_commit(self) -> None:
        version, _, commit = _lock_source()
        self.assertRegex(commit, COMMIT)
        self.assertEqual(commit, SDK_REVISION)
        self.assertEqual(version, SDK_VERSION)

    def test_uv_lock_was_resolved_from_the_pyproject_pin(self) -> None:
        ref = _pyproject_ref()
        _, rev, commit = _lock_source()
        # The lock records the ref the pyproject names; a stale lock (pyproject
        # moved, no relock) names a different one.
        self.assertEqual(ref, rev)
        if COMMIT.fullmatch(ref):
            # Pinned by commit: that commit is the lock's and the code's.
            self.assertEqual(ref, commit)
            self.assertEqual(ref, SDK_REVISION)
        else:
            # Pinned by release tag (Core's refresh): the lock resolves it.
            self.assertRegex(ref, r"^v\d+\.\d+\.\d+$")
            self.assertEqual(ref.removeprefix("v"), SDK_VERSION)

    def test_project_metadata_in_the_lock_names_the_same_ref(self) -> None:
        ref = _pyproject_ref()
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
        _, _, commit = _lock_source()
        offenders = [
            str(path.relative_to(ROOT))
            for top in ("src", "tests")
            for path in (ROOT / top).rglob("*.py")
            if commit in path.read_text(encoding="utf-8")
            or commit[:8] in path.read_text(encoding="utf-8")
        ]
        self.assertEqual([], offenders)


class UnknownPinTests(unittest.TestCase):
    """Without a resolvable lock the pin is unknown, never a remembered value."""

    def test_no_lock_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(
                {"version": None, "revision": None}, locked_sdk_pin(Path(directory))
            )

    def test_a_lock_beside_another_project_is_not_taken(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pyproject.toml").write_text(
                '[project]\nname = "someone-else"\n', encoding="utf-8"
            )
            (root / "uv.lock").write_text(
                (ROOT / "uv.lock").read_text(encoding="utf-8"), encoding="utf-8"
            )
            self.assertEqual({"version": None, "revision": None}, locked_sdk_pin(root))

    def test_a_lock_without_a_resolved_commit_has_no_revision(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pyproject.toml").write_text(
                '[project]\nname = "l9-ci-debt-intelligence"\n', encoding="utf-8"
            )
            (root / "uv.lock").write_text(
                '[[package]]\nname = "l9-ci"\nversion = "2.1.0"\nsource = '
                '{ git = "https://github.com/Quantum-L9/l9-ci-sdk?rev=v2.1.0" }\n',
                encoding="utf-8",
            )
            self.assertEqual(
                {"version": "2.1.0", "revision": None}, locked_sdk_pin(root)
            )

    def test_an_unknown_pin_is_a_stated_limitation(self) -> None:
        original = emitters.SDK_REVISION
        emitters.SDK_REVISION = None
        try:
            limitations = emitters._provenance_limitations(
                {"package": "l9-ci", "version": "2.1.0", "revision": "a" * 40}
            )
        finally:
            emitters.SDK_REVISION = original
        self.assertEqual(1, len(limitations))
        self.assertTrue(limitations[0].startswith("sdk pin unknown"), limitations)
        self.assertIs(regression.SDK_REVISION, original)


if __name__ == "__main__":
    unittest.main()
