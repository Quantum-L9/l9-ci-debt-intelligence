from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/l9_debt_intelligence/publication"
PRIVATE_KEY_SUFFIXES = frozenset({".pem", ".key", ".p12", ".pfx"})
# Directories that are never repository content when git cannot say what is.
UNTRACKED_FALLBACK_EXCLUDES = frozenset({".git", ".venv"})


def _rglob_fallback(root: Path, reason: str) -> tuple[list[Path], str]:
    files = [
        path
        for path in root.rglob("*")
        if path.is_file()
        and not UNTRACKED_FALLBACK_EXCLUDES.intersection(path.relative_to(root).parts)
    ]
    return files, f"rglob fallback excluding .git and .venv ({reason})"


def repository_files(root: Path, git: str = "git") -> tuple[list[Path], str]:
    """Return the repository's files and how they were enumerated.

    The repository is what git tracks (``git ls-files -z``), not whatever the
    working directory holds: ``Repo.mk`` builds ``.venv`` inside the checkout,
    and its vendored ``cacert.pem`` is not a repository file. Git is trusted
    only when ``root`` is itself the top of a git work tree; a tree git does
    not enumerate (no git, not a repository, or a directory untracked inside
    another repository, where ``ls-files`` succeeds and lists nothing) falls
    back to walking it, excluding ``.git`` and ``.venv``, and the returned
    source says so.
    """
    try:
        toplevel = subprocess.run(
            [git, "-C", str(root), "rev-parse", "--show-toplevel"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        listed = subprocess.run(
            [git, "-C", str(root), "ls-files", "-z"],
            check=True,
            capture_output=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        return _rglob_fallback(root, f"git ls-files unavailable: {exc}")
    if Path(toplevel).resolve() != root.resolve():
        return _rglob_fallback(
            root, f"root is not a git work tree top-level; git top-level is {toplevel}"
        )
    files = [
        root / name.decode("utf-8", "surrogateescape")
        for name in listed.split(b"\0")
        if name
    ]
    return [path for path in files if path.is_file()], "git ls-files (tracked)"


def private_key_files(root: Path, git: str = "git") -> tuple[list[str], str]:
    files, source = repository_files(root, git)
    violations = sorted(
        path.relative_to(root).as_posix()
        for path in files
        if path.suffix.lower() in PRIVATE_KEY_SUFFIXES
    )
    return violations, source


class PublicationBoundaryTests(unittest.TestCase):
    def test_publication_cannot_mutate_core_governance(self) -> None:
        prohibited = (
            "rule-modes.yaml",
            "quality-thresholds.yaml",
            "waivers.yaml",
            "git push",
            "merge_pull_request",
            "create_pull_request",
            "blocking = true",
            '"blocking": true',
        )
        violations: list[str] = []
        for path in SOURCE.rglob("*.py"):
            text = path.read_text(encoding="utf-8").lower()
            for value in prohibited:
                if value.lower() in text:
                    violations.append(f"{path.relative_to(ROOT)}:{value}")
        self.assertEqual([], violations)

    def test_private_keys_are_not_repository_files(self) -> None:
        violations, source = private_key_files(ROOT)
        self.assertEqual([], violations, f"enumerated via {source}")

    def test_private_key_scan_judges_tracked_files_not_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / ".gitignore").write_text("fixtures/\n.venv/\n", encoding="utf-8")
            tracked = root / "fixtures/x.pem"
            tracked.parent.mkdir()
            tracked.write_text("not a key\n", encoding="utf-8")
            untracked = root / ".venv/lib/x/cacert.pem"
            untracked.parent.mkdir(parents=True)
            untracked.write_text("vendored bundle\n", encoding="utf-8")
            subprocess.run(
                ["git", "-C", str(root), "add", "-f", "fixtures/x.pem"],
                check=True,
            )

            violations, source = private_key_files(root)

        self.assertEqual("git ls-files (tracked)", source)
        self.assertEqual(["fixtures/x.pem"], violations)

    def test_private_key_scan_fallback_without_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in (
                "fixtures/x.pem",
                "certs/y.KEY",
                ".venv/lib/x/cacert.pem",
                ".git/objects/z.pem",
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("x\n", encoding="utf-8")

            violations, source = private_key_files(root, git=str(root / "no-git"))

        self.assertIn("rglob fallback excluding .git and .venv", source)
        self.assertEqual(["certs/y.KEY", "fixtures/x.pem"], violations)

    def test_publication_contract_has_rollback(self) -> None:
        contract = (ROOT / ".l9/publication-contract.yaml").read_text(encoding="utf-8")
        self.assertIn(
            "previous known-good version is retained",
            contract,
        )
        self.assertIn(
            "Core governance mutation",
            contract,
        )


class PublicationBoundaryAuditTests(unittest.TestCase):
    """Auditor findings for lane INT-DEEP (CI-CONSTELLATION v4), added by the auditor.

    The builder must not edit, move or delete this class; fix the scan above.
    """

    def test_root_inside_a_foreign_repository_is_not_vacuously_clean(self) -> None:
        # A tree that sits untracked inside another repository (a source
        # archive extracted into a workspace checkout): git ls-files succeeds
        # and lists nothing, so a private key on disk would read as clean. The
        # base rglob scan caught it; git did not enumerate this tree, so the
        # scan must fall back, or otherwise still report the key.
        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp)
            subprocess.run(["git", "init", "-q", str(outer)], check=True)
            root = outer / "pkg"
            key = root / "certs/server.key"
            key.parent.mkdir(parents=True)
            key.write_text("not a real key\n", encoding="utf-8")

            violations, source = private_key_files(root)

        self.assertEqual(["certs/server.key"], violations, f"enumerated via {source}")


if __name__ == "__main__":
    unittest.main()
