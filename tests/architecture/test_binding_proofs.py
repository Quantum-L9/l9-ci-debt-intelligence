"""A binding's proof runs by itself on the pull request it has to prove.

Core's binding engine merges a proposal only once the workflow named by the
binding's ``proof`` is green on the proposal's head. It never dispatches that
workflow, so the workflow must start on the engine's own pull request into
``main``. When the test suites moved to the nightly run (#183), every job of
both proof workflows became conditional on a dispatch or another base branch.
Both proposals then waited 1500 s for a proof that could not start and were
left open (#196, #197).
"""

from __future__ import annotations

import fnmatch
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
BINDINGS = yaml.safe_load((ROOT / ".l9/bindings.yaml").read_text(encoding="utf-8"))[
    "bindings"
]
PROVEN = [b for b in BINDINGS if (b.get("policy") or {}).get("requires_proof")]

# The test each binding relies on, by the directory the proof must run.
PROVEN_BY = {
    "ci-sdk": "tests/compilation",
    "resolver-feedback": "tests/architecture",
}
# A binding whose proof is the workflow it moves: the proof is the call itself,
# run at the new ref on the engine's pull request. It runs no test directory.
PROVEN_BY_THE_CALL = {"governance-pr"}
RUNS_TESTS = [b for b in PROVEN if b["id"] not in PROVEN_BY_THE_CALL]
CALLS = [b for b in PROVEN if b["id"] in PROVEN_BY_THE_CALL]


def _workflow(binding: dict[str, Any]) -> dict[Any, Any]:
    document: dict[Any, Any] = yaml.safe_load(
        (ROOT / binding["proof"]).read_text(encoding="utf-8")
    )
    return document


def _moved(binding: dict[str, Any]) -> list[str]:
    """The files a proposal for this binding changes."""
    if binding["class"] == "library":
        return ["pyproject.toml", binding["lock"]]
    return [binding["file"]]


def _jobs_on_the_proposal(binding: dict[str, Any]) -> list[dict[str, Any]]:
    """Jobs whose condition admits the engine's pull request into ``main``."""
    admits = f"startsWith(github.head_ref, 'l9/binding/{binding['id']}/')"
    return [
        job
        for job in _workflow(binding)["jobs"].values()
        if "if" not in job or admits in str(job["if"])
    ]


def _id(binding: dict[str, Any]) -> str:
    return str(binding["id"])


def test_every_proven_binding_is_covered_here() -> None:
    assert {b["id"] for b in PROVEN} == set(PROVEN_BY) | PROVEN_BY_THE_CALL


@pytest.mark.parametrize("binding", PROVEN, ids=_id)
def test_the_proof_starts_on_the_files_the_binding_moves(
    binding: dict[str, Any],
) -> None:
    # PyYAML reads the bare key `on` as the boolean True.
    trigger = _workflow(binding)[True]["pull_request"] or {}
    paths = trigger.get("paths")
    assert paths is None or any(
        fnmatch.fnmatchcase(moved, pattern)
        for moved in _moved(binding)
        for pattern in paths
    )


@pytest.mark.parametrize("binding", RUNS_TESTS, ids=_id)
def test_a_proof_job_runs_on_the_engine_s_pull_request(
    binding: dict[str, Any],
) -> None:
    assert _jobs_on_the_proposal(binding)


@pytest.mark.parametrize("binding", RUNS_TESTS, ids=_id)
def test_the_proof_runs_the_tests_the_binding_relies_on(
    binding: dict[str, Any],
) -> None:
    commands = [
        str(step.get("run", ""))
        for job in _workflow(binding)["jobs"].values()
        for step in job["steps"]
    ]
    assert any(PROVEN_BY[binding["id"]] in command for command in commands)


@pytest.mark.parametrize("binding", CALLS, ids=_id)
def test_a_call_that_is_its_own_proof_runs_on_every_pull_request(
    binding: dict[str, Any],
) -> None:
    assert binding["proof"] == binding["file"]
    job = _workflow(binding)["jobs"][binding["call"]["job"]]
    called = f"{binding['producer']}/{binding['call']['workflow']}@"
    assert str(job["uses"]).startswith(called)
    # The job starts on a pull request whoever opened it, the engine included.
    assert job["if"] == "github.event_name == 'pull_request'"
    assert "pull_request" in _workflow(binding)[True]
