"""Build the LSP's frozen pack in the SDK environment it was recorded under.

The frozen pack's identity binds the evaluator that produced it: the
compilation identity hashes the installed SDK's provenance
(``compilation/builder.py`` ``evaluator_provenance``) and the pack records the
SDK pin ``uv.lock`` names (``compilation/regression.py`` ``locked_sdk_pin``).
The pack in l9-ci-debt-lsp was recorded under l9-ci v2.3.0, so any later SDK
pin, with no semantic change, moves every frozen identity.

This harness therefore rebuilds the pack, and only the pack, under the
recorded pin, while the rest of the suite runs on the locked SDK:

- ``tests/fixtures/frozen-sdk-pin/recorded-uv.lock`` is the lock as it stood
  when the pack was recorded (``uv.lock`` at 9affa8d, before #175), byte for
  byte. Its ``l9-ci`` entry is the one source of the recorded SDK commit.
- The tracked tree is staged into a scratch directory with that lock as its
  ``uv.lock``, so ``locked_sdk_pin`` reads the recorded pin.
- The recorded SDK commit is installed, without dependencies, into a private
  directory that only the build subprocess puts first on ``sys.path``; every
  other dependency is the running environment's.
- The build runs in a subprocess importing the staged tree, and returns the
  same ``assemble_pack`` result the test asserts on.

Nothing is skipped: if the recorded environment cannot be built (no ``git``,
no installer, the SDK commit unreachable, a failed build), this raises and
every frozen-lineage test errors.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "frozen-sdk-pin"
RECORDED_LOCK = FIXTURE / "recorded-uv.lock"
SDK_PACKAGE = "l9-ci"
_COMMIT = re.compile(r"[0-9a-f]{40}")
_TIMEOUT_SECONDS = 600


class RecordedEnvironmentError(RuntimeError):
    """The recorded-pin environment could not be built or did not build the pack."""


def recorded_sdk_source(lock: Path = RECORDED_LOCK) -> tuple[str, str, str]:
    """Version, git repository URL and commit the recorded lock pins ``l9-ci`` to."""
    document = tomllib.loads(lock.read_text(encoding="utf-8"))
    for entry in document.get("package", []):
        if entry.get("name") != SDK_PACKAGE:
            continue
        url = entry.get("source", {}).get("git")
        if not isinstance(url, str):
            break
        repository, _, commit = url.partition("#")
        if not _COMMIT.fullmatch(commit):
            break
        return str(entry.get("version")), repository.split("?", 1)[0], commit
    raise RecordedEnvironmentError(f"{lock}: no git-pinned {SDK_PACKAGE} entry")


def _run(command: list[str], *, cwd: Path | None = None) -> str:
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            check=False,
            capture_output=True,
            text=True,
            timeout=_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RecordedEnvironmentError(f"{command[0]}: {exc}") from exc
    if completed.returncode != 0:
        raise RecordedEnvironmentError(
            f"{' '.join(command)} exited {completed.returncode}\n"
            f"{completed.stdout}\n{completed.stderr}"
        )
    return completed.stdout


def _stage_tree(repository: Path, stage: Path) -> None:
    """Copy the working tree git sees, then give it the recorded lock as ``uv.lock``.

    Tracked files plus untracked, non-ignored ones, so a working tree under
    edit is what is rebuilt; ignored output (``.venv``, caches) never is.
    """
    listing = _run(
        [
            "git",
            "-C",
            str(repository),
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
        ]
    )
    for name in filter(None, listing.split("\0")):
        source = repository / name
        if not source.is_file():
            continue
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    shutil.copyfile(RECORDED_LOCK, stage / "uv.lock")


def _install_sdk(target: Path) -> None:
    """Install the recorded SDK commit, alone, into ``target``."""
    _, repository, commit = recorded_sdk_source()
    requirement = f"{SDK_PACKAGE} @ git+{repository}@{commit}"
    uv = shutil.which("uv")
    if uv is not None:
        command = [uv, "pip", "install", "--python", sys.executable]
    else:
        command = [sys.executable, "-m", "pip", "install"]
        command.append("--disable-pip-version-check")
    _run([*command, "--no-deps", "--target", str(target), requirement])


def build_frozen_pack(
    repository: Path, scratch: Path, workspace: Path, version: str
) -> dict[str, Any]:
    """Rebuild the frozen pack into ``workspace`` under the recorded SDK pin."""
    stage = scratch / "tree"
    sdk = scratch / "sdk"
    stage.mkdir(parents=True)
    _stage_tree(repository, stage)
    _install_sdk(sdk)
    result = scratch / "build.json"
    _run(
        [
            sys.executable,
            "-m",
            "tests.compilation.frozen_sdk_pin",
            "--sdk",
            str(sdk),
            "--workspace",
            str(workspace),
            "--output",
            str(result),
            "--version",
            version,
        ],
        cwd=stage,
    )
    build: dict[str, Any] = json.loads(result.read_text(encoding="utf-8"))
    return build


def _build_here(sdk: Path, workspace: Path, version: str) -> dict[str, Any]:
    """Subprocess side: the staged tree and the recorded SDK come first."""
    stage = Path.cwd()
    sys.path[:0] = [str(sdk), str(stage / "src"), str(stage)]
    from l9_debt_intelligence.compilation.regression import (
        SDK_REVISION,
        installed_sdk_provenance,
    )
    from l9_debt_intelligence.historical.bootstrap import repository_root
    from l9_debt_intelligence.publication.assembler import assemble_pack
    from tests.compilation import test_reference_pipeline as pipeline

    root = repository_root()
    if root != stage:
        raise RecordedEnvironmentError(f"imported {root}, not the staged tree {stage}")
    _, _, commit = recorded_sdk_source(stage / "uv.lock")
    executed = installed_sdk_provenance()["revision"]
    if SDK_REVISION != commit or executed != commit:
        raise RecordedEnvironmentError(
            f"recorded pin {commit}: lock reads {SDK_REVISION}, SDK executed {executed}"
        )
    compilation = pipeline._compile(workspace, repairs=True)
    build: dict[str, Any] = assemble_pack(
        compilation_path=compilation,
        output_root=workspace / "packs",
        version=version,
        taxonomy_version="1.0.0",
        sdk_contract_version="l9.integration-contract/v1",
        compatibility_path=root / ".l9/default-compatibility.json",
    )
    return build


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--version", required=True)
    arguments = parser.parse_args()
    build = _build_here(arguments.sdk, arguments.workspace, arguments.version)
    arguments.output.write_text(json.dumps(build, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
