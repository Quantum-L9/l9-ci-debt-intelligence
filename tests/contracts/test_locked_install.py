"""CI installs dependencies from ``uv.lock``, never from a fresh resolution.

``make setup`` runs ``uv sync --locked``. Before, it ran ``pip install -e .[dev]``:
two runs of one commit could test different versions, and an rpds-py release
turned the type gate red on unrelated changes while ``uv.lock`` still held the
version that passed.

These tests fail when ``uv.lock`` is stale against ``pyproject.toml``, and when
``Repo.mk`` or a workflow step installs without the lock. The second check reads
command text: a script a step calls is left to review.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"

INSTALLS = re.compile(
    r"\bpip3?[\"']?\s+install\b|\bpipx\s+(install|run)\b"
    r"|\buv[\"']?\s+(sync|run|add|tool|pip)\b|\buvx\b"
)
# What an install command must carry to take its versions from uv.lock.
# `uv run --no-sync` installs nothing.
LOCKED = re.compile(
    r"\buv[\"']?\s+sync\b.*\s--(locked|frozen)\b"
    r"|\buv[\"']?\s+run\b.*\s--(locked|frozen|no-sync)\b"
)
# The only installs that may bypass uv.lock, each with its reason. A command
# must match in full, so nothing can ride along with an allowed one.
EXCEPTIONS = {
    # uv itself, by hash, before anything can read uv.lock.
    r'"\$\(BIN\)/python" -m pip install [^"\']*--require-hashes [^"\']*'
    r"-r requirements/uv-bootstrap\.txt",
    # Core's mypy pin and its stubs, which uv.lock deliberately does not hold
    # (docs/specs/INT-MYPY-BLOCK.md). It cannot move a package the lock installed
    # unless the pin requires it: pip leaves a satisfied requirement alone.
    r"(\.venv/bin/)?python -m pip install [a-z -]*-r requirements-ci\.txt",
    # Semgrep, one exact version in its own environment: it cannot share the
    # project's (pyproject.toml, dev extra).
    r'"\$\(SEMGREP_VENV\)/bin/pip" install --quiet "semgrep==\$\(SEMGREP_VERSION\)"',
    r"pipx install semgrep==[0-9.]+",
}


def _commands(script: str) -> list[str]:
    """The script's commands: continuations joined, comments dropped, split."""
    joined = re.sub(r"\\\n\s*", " ", script)
    return [
        part.strip().lstrip("@")
        for line in joined.splitlines()
        if not line.strip().startswith("#")
        for part in re.split(r"&&|\|\||;", line)
    ]


def _unlocked(script: str) -> list[str]:
    return [
        command
        for command in _commands(script)
        if INSTALLS.search(command)
        and not LOCKED.search(command)
        and not any(re.fullmatch(allowed, command) for allowed in EXCEPTIONS)
    ]


def _scripts() -> dict[str, str]:
    scripts = {"Repo.mk": (ROOT / "Repo.mk").read_text(encoding="utf-8")}
    for path in sorted([*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")]):
        workflow: dict[Any, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
        for name, job in workflow["jobs"].items():
            for index, step in enumerate(job.get("steps", [])):
                if "run" in step:
                    scripts[f"{path.name}:{name}[{index}]"] = str(step["run"])
    return scripts


def _uv() -> str:
    path = os.pathsep.join(
        [str(Path(sys.executable).parent), os.environ.get("PATH", "")]
    )
    found = shutil.which("uv", path=path)
    assert found, "uv is not installed: run `make setup`"
    return found


def _lock_check(project: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [_uv(), "lock", "--check", "--project", str(project)],
        cwd=project,
        env={**os.environ, "UV_PYTHON": sys.executable},
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


def test_uv_lock_matches_pyproject() -> None:
    result = _lock_check(ROOT)
    assert result.returncode == 0, f"run `uv lock`: {result.stderr}"


def test_a_stale_lock_is_refused(tmp_path: Path) -> None:
    """Known-bad: a requirement the lock was not resolved from."""
    for name in ("pyproject.toml", "uv.lock", "README.md"):
        shutil.copy(ROOT / name, tmp_path / name)
    manifest = tmp_path / "pyproject.toml"
    text = manifest.read_text(encoding="utf-8")
    assert text.count("jsonschema>=4.23,<5") >= 1
    manifest.write_text(
        text.replace("jsonschema>=4.23,<5", "jsonschema>=4.24,<5", 1),
        encoding="utf-8",
    )
    assert _lock_check(tmp_path).returncode != 0


def test_every_install_takes_its_versions_from_the_lock() -> None:
    found = {name: _unlocked(script) for name, script in _scripts().items()}
    assert {name: bad for name, bad in found.items() if bad} == {}


def test_setup_installs_the_lock() -> None:
    commands = _commands((ROOT / "Repo.mk").read_text(encoding="utf-8"))
    syncs = [command for command in commands if LOCKED.search(command)]
    assert len(syncs) == 1, syncs
    assert "--extra dev" in syncs[0]


@pytest.mark.parametrize("allowed", EXCEPTIONS)
def test_every_exception_is_still_used(allowed: str) -> None:
    commands = [c for script in _scripts().values() for c in _commands(script)]
    assert any(re.fullmatch(allowed, command) for command in commands)


@pytest.mark.parametrize(
    "script",
    [
        'pip install -e ".[dev]"',
        '@"$(BIN)/pip" install --quiet -e ".[dev]"',
        "python -m pip install \\\n  --no-input \\\n  -e .",
        "python -m pip install .",
        "python -m pip install -r requirements.txt",
        "command -v pytest >/dev/null 2>&1 || pip install pytest",
        "pipx install ruff",
        "uv sync --extra dev",
        "uv sync && uv run --locked pytest",
        "uv pip install -e .",
        "uv run pytest",
        "uvx ruff check .",
        'python -m pip install --only-binary :all: "uv==0.13.8" ruff',
    ],
)
def test_the_rule_refuses_an_unlocked_install(script: str) -> None:
    assert _unlocked(script)


@pytest.mark.parametrize(
    "script",
    [
        "uv sync --locked --extra dev",
        "(cd other && uv sync --locked --no-build)",
        "uv run --no-sync --project . tool",
        "# pip install -e .",
        "make setup",
    ],
)
def test_the_rule_accepts_a_locked_install(script: str) -> None:
    assert _unlocked(script) == []


@pytest.mark.parametrize("name", ["snapshot.txt", "publication.txt"])
def test_the_lock_meets_each_phase_floor(name: str) -> None:
    """No workflow installs these files any more; the lock has to satisfy them."""
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    locked = {package["name"]: package["version"] for package in lock["package"]}
    lines = (ROOT / "requirements" / name).read_text(encoding="utf-8").splitlines()
    floors = [Requirement(line) for line in lines if line.strip()]
    assert floors
    for floor in floors:
        assert floor.specifier.contains(locked[floor.name]), str(floor)
