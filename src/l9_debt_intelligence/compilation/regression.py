from __future__ import annotations

import importlib
import importlib.metadata
import json
import re
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

#: The one executable candidate kind (ADR 0026 decision 2a, Path A): a
#: reference to a Semgrep rule the SDK already packages, run through its
#: public ``evaluate_source`` with a packaged profile and no pack.
SEMGREP_REFERENCE_KIND = "semgrep_reference"

Evaluator = Callable[[str, str, str], Any]

#: The distribution whose lock entry is the SDK pin.
SDK_PACKAGE = "l9-ci"

#: This project's distribution name; ``uv.lock`` is read only beside a
#: ``pyproject.toml`` that declares it, so no unrelated lock is ever taken.
_PROJECT = "l9-ci-debt-intelligence"

_COMMIT = re.compile(r"[0-9a-f]{40}")


def _declares_project(pyproject: Path) -> bool:
    try:
        document = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return False
    project = document.get("project")
    name = project.get("name") if isinstance(project, dict) else None
    return name == _PROJECT


def locked_sdk_pin(root: Path | None = None) -> dict[str, str | None]:
    """Version and commit that ``uv.lock`` locks ``l9-ci`` to.

    ``uv.lock`` is the one source of truth for the pin: Core's binding engine
    moves it (with ``pyproject.toml``) and reads the same field back as the
    pin, the commit after ``#`` in the git source, because the pyproject
    specifier may name a release tag rather than a commit. ``root`` defaults to
    the checkout this module is imported from. A field that cannot be read from
    a lock beside this project's ``pyproject.toml`` is ``None``, never a
    remembered value.
    """
    unknown: dict[str, str | None] = {"version": None, "revision": None}
    base = Path(__file__).resolve().parents[3] if root is None else root
    lock = base / "uv.lock"
    if not lock.is_file() or not _declares_project(base / "pyproject.toml"):
        return unknown
    try:
        document = tomllib.loads(lock.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return unknown
    entries = document.get("package")
    if not isinstance(entries, list):
        return unknown
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("name") != SDK_PACKAGE:
            continue
        version = entry.get("version")
        source = entry.get("source")
        url = source.get("git") if isinstance(source, dict) else None
        commit = url.rpartition("#")[2] if isinstance(url, str) else ""
        return {
            "version": version if isinstance(version, str) else None,
            "revision": commit if _COMMIT.fullmatch(commit) else None,
        }
    return unknown


#: The SDK pin a reference records beside the provenance of the SDK that
#: actually ran. Read from ``uv.lock``, so a binding refresh moves it with no
#: source edit; ``None`` when this module does not run from a checkout whose
#: lock resolves it, which a reference then reports as an unknown pin.
_PIN = locked_sdk_pin()
SDK_VERSION: str | None = _PIN["version"]
SDK_REVISION: str | None = _PIN["revision"]

#: Provenance when the executing SDK cannot be identified: unknown, never the pin.
UNKNOWN_PROVENANCE: dict[str, str | None] = {
    "package": None,
    "version": None,
    "revision": None,
}


def installed_sdk_provenance() -> dict[str, str | None]:
    """Version and commit of the installed ``l9-ci`` that evaluation will run.

    The commit comes from the distribution's own install record (PEP 610
    ``direct_url.json``) and is ``None`` when the install does not record one;
    nothing is assumed from the pin.
    """
    try:
        distribution = importlib.metadata.distribution("l9-ci")
    except importlib.metadata.PackageNotFoundError:
        return dict(UNKNOWN_PROVENANCE)
    revision: str | None = None
    record = distribution.read_text("direct_url.json")
    if record:
        try:
            vcs_info = json.loads(record).get("vcs_info", {})
        except json.JSONDecodeError:
            vcs_info = {}
        commit = vcs_info.get("commit_id") if isinstance(vcs_info, dict) else None
        revision = commit if isinstance(commit, str) else None
    return {"package": "l9-ci", "version": distribution.version, "revision": revision}


#: The public SDK API exposes no digest of a packaged ruleset, so a reference
#: records the SDK version, profile and observed provider version instead and
#: says the digest is unknown rather than inventing one.
RULESET_DIGEST_UNAVAILABLE = (
    "ruleset digest unavailable: l9_ci exposes no public digest of a packaged "
    "ruleset; the reference binds the SDK version, profile and provider version"
)

_BROAD_EXCEPT_POSITIVE = (
    "def load(path):\n"
    "    try:\n"
    "        return open(path).read()\n"
    "    except Exception:\n"
    "        return None\n"
)
#: NF24: the bound form. The packaged rule reports it from SDK 2.1.0
#: (l9-ci-sdk#178, closing D12's deferred obligation), so it is a held-out
#: positive: an SDK that stops reporting it fails the regression.
_BROAD_EXCEPT_BOUND_POSITIVE = (
    "def load(path):\n"
    "    try:\n"
    "        return open(path).read()\n"
    "    except Exception as error:\n"
    "        log(error)\n"
    "        return None\n"
)
_BROAD_EXCEPT_NEGATIVE = (
    "def load(path):\n"
    "    try:\n"
    "        return open(path).read()\n"
    "    except FileNotFoundError:\n"
    "        return None\n"
)
_DECOY = "MARKER = 'L9_CANDIDATE_0123456789abcdef'\n"

_WRITABLE_MODE_POSITIVE = "import os\n\ndef publish(path):\n    os.chmod(path, 0o666)\n"
#: The symbolic grant: a mode that ORs in a group-write stat symbol.
_WRITABLE_MODE_STAT_POSITIVE = (
    "import os\n"
    "import stat\n\n"
    "def share(path):\n"
    "    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR | stat.S_IWGRP)\n"
)
#: The fixed form of the positive: the same call, owner-only.
_WRITABLE_MODE_NEGATIVE = "import os\n\ndef publish(path):\n    os.chmod(path, 0o600)\n"
#: Looks like a write grant and is the opposite: it clears other-write.
_WRITABLE_MODE_DECOY = (
    "import os\n"
    "import stat\n\n"
    "def harden(path):\n"
    "    mode = os.stat(path).st_mode\n"
    "    os.chmod(path, mode & ~stat.S_IWOTH)\n"
)

#: Packaged SDK rules a candidate may reference, keyed by canonical rule id.
#: An entry exists only for a class the operator accepted from evidence
#: (D11: ``L9-PYTHON-BROAD-EXCEPT``, T-PROBE receipt 2026-12-04;
#: ``L9-PYTHON-WRITABLE-FILE-MODE``, mesh mandate U4, 2026-12-21). Its held-out
#: sources are reviewed snippets, never corpus source, which the corpus does
#: not keep.
SDK_RULE_REFERENCES: dict[str, dict[str, Any]] = {
    "L9-PYTHON-BROAD-EXCEPT": {
        "provider_rule_id": "l9.baseline.python.broad-except",
        "ruleset": "l9-baseline",
        # NF24 (D12) is no longer a coverage limitation: the pinned SDK
        # reports the bound form, and the held-out positive below proves it.
        "coverage_limitations": [],
        "held_out": [
            {
                "name": "positive",
                "path": "src/held_out/broad_except_positive.py",
                "content": _BROAD_EXCEPT_POSITIVE,
                "expected_match": True,
            },
            {
                "name": "bound_positive",
                "path": "src/held_out/broad_except_bound_positive.py",
                "content": _BROAD_EXCEPT_BOUND_POSITIVE,
                "expected_match": True,
            },
            {
                "name": "negative",
                "path": "src/held_out/broad_except_negative.py",
                "content": _BROAD_EXCEPT_NEGATIVE,
                "expected_match": False,
            },
            {
                "name": "decoy",
                "path": "src/held_out/decoy.py",
                "content": _DECOY,
                "expected_match": False,
            },
        ],
    },
    # INTEL-LEARNING U4 (CI learning mesh mandate, 2026-12-21). Next executable
    # L9-authored rule by observed recurrence in real Core nightly bundles
    # (CORPUS-ENRICHMENT section 1: 4 findings in the 2026-11-26..12-09
    # cohort); it replaces the registry rule insecure-file-permissions. The
    # mapping only makes the class executable: a candidate still needs corpus
    # evidence to score, and nothing is promoted here (L9-PROMOTION-001).
    "L9-PYTHON-WRITABLE-FILE-MODE": {
        "provider_rule_id": "l9.baseline.python.group-or-other-writable-file-mode",
        "ruleset": "l9-baseline",
        # The rule sees permission-setting calls only (chmod/lchmod/fchmod and
        # pathlib's), and a mode it cannot evaluate, such as a parameter, is
        # not reported (l9-ci-sdk l9_ci/rulesets/semgrep/python/
        # l9-file-permissions.yml).
        "coverage_limitations": [
            (
                "creation modes (os.open, os.mkdir, os.makedirs) are umask-masked"
                + " and out of the rule's scope"
            ),
            "a mode that is not constant-evaluable (a parameter) is not reported",
        ],
        "held_out": [
            {
                "name": "positive",
                "path": "src/held_out/writable_mode_positive.py",
                "content": _WRITABLE_MODE_POSITIVE,
                "expected_match": True,
            },
            {
                "name": "stat_positive",
                "path": "src/held_out/writable_mode_stat_positive.py",
                "content": _WRITABLE_MODE_STAT_POSITIVE,
                "expected_match": True,
            },
            {
                "name": "negative",
                "path": "src/held_out/writable_mode_negative.py",
                "content": _WRITABLE_MODE_NEGATIVE,
                "expected_match": False,
            },
            {
                "name": "decoy",
                "path": "src/held_out/writable_mode_decoy.py",
                "content": _WRITABLE_MODE_DECOY,
                "expected_match": False,
            },
        ],
    },
}


def held_out_fixtures(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    """The reviewed held-out sources for a reference candidate's rule."""
    reference = SDK_RULE_REFERENCES[candidate["match_contract"]["canonical_rule_id"]]
    prefix = candidate["candidate_id"][-12:]
    return [
        {
            "fixture_id": f"held_out_{source['name']}_{prefix}",
            "candidate_id": candidate["candidate_id"],
            "fixture_class": (
                "positive_fixture" if source["expected_match"] else "negative_fixture"
            ),
            "path": source["path"],
            "content": source["content"],
            "expected_match": source["expected_match"],
        }
        for source in reference["held_out"]
    ]


def default_evaluator() -> Evaluator | None:
    # Imported by name: the SDK ships no type information, and its public
    # evaluator is an optional dependency of compilation.
    try:
        module = importlib.import_module("l9_ci.evaluation")
    except ImportError:
        return None
    evaluate_source = module.evaluate_source

    def run(path: str, content: str, ruleset: str) -> Any:
        return evaluate_source(path, content, ruleset)

    return run


def evaluate_reference(
    reference: dict[str, Any],
    held_out: list[dict[str, Any]],
    *,
    evaluator: Evaluator | None = None,
) -> list[dict[str, Any]]:
    """Run a referenced SDK rule on held-out sources; fail closed.

    Each held-out source declares whether the referenced canonical rule must
    report on it. A source passes only when the evaluation is complete and the
    rule's presence equals that expectation. An unavailable evaluator or an
    incomplete evaluation is ``not_run`` with its reason, never a pass: a
    candidate is executable only by being executed.
    """
    run = evaluator if evaluator is not None else default_evaluator()
    canonical_rule_id = str(reference["canonical_rule_id"])
    ruleset = str(reference["ruleset"])
    results: list[dict[str, Any]] = []
    for source in held_out:
        expected = bool(source["expected_match"])
        observed: bool | None = None
        reason: str | None = None
        provider_version: str | None = None
        if run is None:
            reason = "evaluator_unavailable: l9_ci.evaluation is not installed"
        else:
            evaluation = run(str(source["path"]), str(source["content"]), ruleset)
            provider_version = getattr(evaluation, "provider_version", None)
            if not evaluation.complete:
                limitations = "; ".join(evaluation.limitations) or "no limitation given"
                reason = f"evaluation_incomplete: {limitations}"
            else:
                observed = any(
                    finding.canonical_rule_id == canonical_rule_id
                    for finding in evaluation.findings
                )
        results.append(
            {
                "schema_version": "l9.regression-result/v1",
                "candidate_id": reference["candidate_id"],
                "fixture_id": source["fixture_id"],
                "fixture_class": source["fixture_class"],
                "status": (
                    "not_run"
                    if reason is not None
                    else ("passed" if observed is expected else "failed")
                ),
                "expected": expected,
                "observed": observed,
                "reason": reason,
                "canonical_rule_id": canonical_rule_id,
                "ruleset": ruleset,
                "provider_version": provider_version,
            }
        )
    return results
