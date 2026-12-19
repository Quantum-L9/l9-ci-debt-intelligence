"""Offline candidate grouping. No diagnosis is inferred or admitted to the corpus.

Contracts (ADR-INTEL-034):

* input: ``l9.incident-observation/v1``, owned by Quantum-L9/l9-ci-debt-resolver
  (ADR-RESOLVER-031), read through the consumer view
  ``schemas/intelligence/consumers/incident-observation.schema.json``;
* output: ``l9.incident-candidate/v1``, owned here
  (``schemas/intelligence/incident-candidate.schema.json``).

Observations are never corpus records. A candidate is a proposal for human
review, which is recorded as ``l9.incident-review/v1`` (also owned here).
"""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from l9_debt_intelligence.contracts.errors import ContractError

OBSERVATION_CONTRACT = "l9.incident-observation/v1"
CANDIDATE_CONTRACT = "l9.incident-candidate/v1"
REVIEW_CONTRACT = "l9.incident-review/v1"

#: HMAC domain tag of the observation identity scheme (ADR-RESOLVER-031).
OBSERVATION_MAC_DOMAIN = b"observation-v1\0"

_SCHEMAS = Path(__file__).resolve().parents[2] / "schemas/intelligence"
OBSERVATION_CONSUMER_SCHEMA = _SCHEMAS / "consumers/incident-observation.schema.json"
CANDIDATE_SCHEMA = _SCHEMAS / "incident-candidate.schema.json"
REVIEW_SCHEMA = _SCHEMAS / "incident-review.schema.json"


class IncidentContractError(ContractError):
    """An observation, candidate or review violates its contract."""


@cache
def _validator(path: Path) -> Draft202012Validator:
    schema = json.loads(path.read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=FormatChecker())


def validate(document: Mapping[str, Any], schema: Path) -> None:
    """Raise IncidentContractError when ``document`` does not satisfy ``schema``."""
    errors = sorted(
        _validator(schema).iter_errors(document), key=lambda error: list(error.path)
    )
    if errors:
        location = "/".join(str(part) for part in errors[0].path) or "<root>"
        raise IncidentContractError(f"{schema.name}: {location}: {errors[0].message}")


def candidates(
    rows: Iterable[dict[str, str]], *, observation_key: bytes
) -> list[dict[str, object]]:
    if len(observation_key) < 32:
        raise IncidentContractError("missing observation key")
    groups: dict[str, dict[str, dict[str, str]]] = {}
    seen: dict[str, dict[str, str]] = {}
    for item in rows:
        validate(item, OBSERVATION_CONSUMER_SCHEMA)
        row = dict(item)
        mac = row.pop("mac")
        if set(row) != {
            "schema_version",
            "expires",
            "repo",
            "snapshot",
            "request",
            "evidence",
            "symptom",
        }:
            raise IncidentContractError("invalid observation")
        data = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
        expected = hmac.new(
            observation_key, OBSERVATION_MAC_DOMAIN + data, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, mac):
            raise IncidentContractError("observation integrity failure")
        if datetime.fromisoformat(row["expires"]) <= datetime.now(UTC):
            raise IncidentContractError("stale observation")
        if seen.setdefault(row["request"], row) != row:
            raise IncidentContractError("conflicting observation")
        group = groups.setdefault(row["symptom"], {})
        if group.setdefault(row["repo"], row) != row:
            raise IncidentContractError(
                "multiple attempts for a repository; select current attempt"
            )
    result: list[dict[str, object]] = []
    for key, group in sorted(groups.items()):
        if len(group) > 1:
            candidate: dict[str, object] = {
                "schema_version": CANDIDATE_CONTRACT,
                "symptom": key,
                "members": [group[repo] for repo in sorted(group)],
            }
            validate(candidate, CANDIDATE_SCHEMA)
            result.append(candidate)
    return result
