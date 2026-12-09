from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from l9_debt_intelligence.contracts.canonical import canonical_json


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            block = stream.read(1024 * 1024)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def namespaced_document_hash(prefix: str, value: Any) -> str:
    return prefix + sha256_bytes(canonical_json(value))


def deterministic_view(document: dict[str, Any]) -> dict[str, Any]:
    """The part of a snapshot manifest the deterministic output hash binds.

    A partition entry that records `content_sha256` is bound by that logical
    hash, and its writer-dependent file `sha256` is left out. An entry written
    before `content_sha256` existed is kept whole, so a legacy manifest's hash
    is reproduced exactly as it was written.
    """
    partitions = document.get("partitions")
    if not isinstance(partitions, list):
        return document
    view = dict(document)
    view["partitions"] = [
        (
            {key: value for key, value in entry.items() if key != "sha256"}
            if isinstance(entry, dict) and "content_sha256" in entry
            else entry
        )
        for entry in partitions
    ]
    return view
