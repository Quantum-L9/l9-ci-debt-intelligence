"""The historical provider must fetch job logs in a media type GitHub serves.

`GET /repos/{owner}/{repo}/actions/jobs/{job_id}/logs` refuses
`Accept: text/plain` with HTTP 415 ("Unsupported 'Accept' header: 'text/plain'.
Must accept 'application/json'.") -- observed live from `Server: github.com`
on 2026-12-09 -- and returns the plain-text log when the client accepts
`application/vnd.github+json`. With `include_logs=True` (the default) a 415
raised `ProviderError` and aborted every pull request that had a CI job.

The fake transport below reproduces that server contract, so the test fails
on any client that asks for `text/plain` again.
"""

from __future__ import annotations

import json

import pytest

from l9_debt_intelligence.historical.provider import (
    GitHubHistoricalProvider,
    HttpResponse,
    ProviderError,
)

REPO = "/repos/acme/widget"
LOG_TEXT = "2026-12-09T19:14:29Z ##[error]Process completed with exit code 1.\n"


def _json(body: object) -> HttpResponse:
    return HttpResponse(
        200,
        {"content-type": "application/json"},
        json.dumps(body).encode("utf-8"),
    )


class GitHubLikeTransport:
    """Answers the provider's GET requests the way api.github.com does."""

    def __init__(self) -> None:
        self.log_accepts: list[str] = []

    def request(
        self, *, method: str, url: str, headers: dict[str, str]
    ) -> HttpResponse:
        assert method == "GET"
        path = url.removeprefix("https://api.github.com").split("?")[0]
        if path == f"{REPO}/pulls/7":
            return _json(
                {
                    "id": 7007,
                    "number": 7,
                    "head": {"sha": "a" * 40},
                    "base": {"sha": "b" * 40},
                }
            )
        if path == f"{REPO}/issues/7/timeline":
            return _json([])
        if path == f"{REPO}/pulls/7/commits":
            return _json([{"sha": "a" * 40}])
        if path == f"{REPO}/commits/{'a' * 40}":
            return _json({"sha": "a" * 40, "files": []})
        if path == f"{REPO}/actions/runs":
            return _json(
                {"workflow_runs": [{"id": 11, "head_sha": "a" * 40, "run_attempt": 1}]}
            )
        if path.startswith(f"{REPO}/actions/runs/11/attempts/"):
            return _json({"id": 11, "head_sha": "a" * 40, "run_attempt": 1})
        if path == f"{REPO}/actions/runs/11/jobs":
            return _json({"jobs": [{"id": 21, "run_attempt": 1}]})
        if path == f"{REPO}/actions/jobs/21/logs":
            accept = headers.get("accept", "")
            self.log_accepts.append(accept)
            if "application/json" not in accept and "+json" not in accept:
                return HttpResponse(
                    415,
                    {"content-type": "application/json; charset=utf-8"},
                    b"{\"message\":\"Unsupported 'Accept' header: 'text/plain'. "
                    b"Must accept 'application/json'.\"}",
                )
            return HttpResponse(
                200, {"content-type": "text/plain"}, LOG_TEXT.encode("utf-8")
            )
        if path == f"{REPO}/commits/{'a' * 40}/check-runs":
            return _json({"check_runs": []})
        return HttpResponse(404, {}, b'{"message":"Not Found"}')


def test_job_log_is_acquired_with_a_media_type_github_accepts() -> None:
    transport = GitHubLikeTransport()
    provider = GitHubHistoricalProvider(token="t", transport=transport)

    try:
        observations = provider.harvest_pull_request(
            repository="acme/widget", pr_number=7, include_logs=True
        )
    except ProviderError as exc:  # pragma: no cover - the defect's symptom
        pytest.fail(f"job log acquisition was refused: {exc}")

    assert transport.log_accepts, "the provider never requested the job log"
    logs = [item for item in observations if item.object_kind == "job_log"]
    assert len(logs) == 1
    jobs = [item for item in observations if item.object_kind == "ci_job"]
    assert len(jobs) == 1
    assert "job_log_unavailable" not in jobs[0].limitations
