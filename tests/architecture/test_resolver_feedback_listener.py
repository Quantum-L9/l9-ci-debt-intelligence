"""CI-MESH: the resolver feedback call is one engine-moved pair.

``.github/workflows/resolver-feedback-listener.yml`` calls the resolver's
reusable ``resolver-feedback.yml`` at a full commit SHA and passes the same SHA
as ``resolver_revision``, the revision the called workflow runs (resolver #115).
Core's binding engine moves the two together (``.l9/bindings.yaml``
``resolver-feedback``, class ``workflow-ref``), so no literal SHA is held here:
these tests hold the shape the engine needs and the binding that names it.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[2]
LISTENER = ".github/workflows/resolver-feedback-listener.yml"
RESOLVER = "Quantum-L9/l9-ci-debt-resolver"
FEEDBACK = ".github/workflows/resolver-feedback.yml"
INPUT = "resolver_revision"
SECRETS = ("L9_FEEDBACK_TOKEN", "L9_FEEDBACK_PSEUDONYM_KEY")


def _load(path: str) -> Any:
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


def _job() -> dict[str, Any]:
    job: dict[str, Any] = _load(LISTENER)["jobs"]["feedback"]
    return job


def _pinned() -> str:
    workflow, _, sha = _job()["uses"].rpartition("@")
    assert workflow == f"{RESOLVER}/{FEEDBACK}"
    return sha


def test_the_call_is_pinned_to_a_full_sha() -> None:
    assert re.fullmatch(r"[0-9a-f]{40}", _pinned())


def test_the_resolver_runs_the_revision_the_call_pins() -> None:
    assert _job()["with"][INPUT] == _pinned()


def test_only_one_job_calls_the_resolver_workflow() -> None:
    jobs = _load(LISTENER)["jobs"]
    callers = [
        name
        for name, job in jobs.items()
        if str(job.get("uses", "")).startswith(f"{RESOLVER}/{FEEDBACK}@")
    ]
    assert callers == ["feedback"]


def test_only_the_required_secrets_are_passed_by_name() -> None:
    assert _job()["secrets"] == {name: f"${{{{ secrets.{name} }}}}" for name in SECRETS}


def test_the_binding_names_this_call() -> None:
    bindings = _load(".l9/bindings.yaml")["bindings"]
    found = [
        b
        for b in bindings
        if b.get("class") == "workflow-ref" and b.get("producer") == RESOLVER
    ]
    assert len(found) == 1
    binding = found[0]
    assert binding["producer"] == RESOLVER
    assert binding["file"] == LISTENER
    assert binding["call"] == {"job": "feedback", "workflow": FEEDBACK, "input": INPUT}
    assert binding["version_source"] == {"kind": "producer-head", "branch": "main"}
    assert binding["policy"] == {"auto_merge": True, "requires_proof": True}
    assert (ROOT / binding["proof"]).is_file()
