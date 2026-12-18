"""Offline candidate grouping. No diagnosis is inferred or admitted to the corpus."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from collections.abc import Iterable
from datetime import UTC, datetime


def candidates(
    rows: Iterable[dict[str, str]], *, observation_key: bytes
) -> list[dict[str, object]]:
    if len(observation_key) < 32:
        raise ValueError("missing observation key")
    groups: dict[str, dict[str, dict[str, str]]] = {}
    seen: dict[str, dict[str, str]] = {}
    for item in rows:
        row = dict(item)
        mac = row.pop("mac")
        if (
            set(row)
            != {
                "version",
                "expires",
                "repo",
                "snapshot",
                "request",
                "evidence",
                "symptom",
            }
            or row["version"] != "observation-v1"
            or not re.fullmatch("repository_[a-f0-9]{64}", row["repo"])
            or not all(
                re.fullmatch("[a-f0-9]{64}", row[k])
                for k in ("snapshot", "request", "evidence", "symptom")
            )
        ):
            raise ValueError("invalid observation")
        data = json.dumps(row, sort_keys=True, separators=(",", ":")).encode()
        expected = hmac.new(
            observation_key, b"observation-v1\0" + data, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, mac):
            raise ValueError("observation integrity failure")
        if datetime.fromisoformat(row["expires"]) <= datetime.now(UTC):
            raise ValueError("stale observation")
        if seen.setdefault(row["request"], row) != row:
            raise ValueError("conflicting observation")
        group = groups.setdefault(row["symptom"], {})
        if group.setdefault(row["repo"], row) != row:
            raise ValueError(
                "multiple attempts for a repository; select current attempt"
            )
    return [
        {
            "version": "candidate-v1",
            "symptom": key,
            "members": [group[repo] for repo in sorted(group)],
        }
        for key, group in sorted(groups.items())
        if len(group) > 1
    ]
