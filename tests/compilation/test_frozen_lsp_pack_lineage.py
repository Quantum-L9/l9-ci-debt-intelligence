"""The LSP's TEST-ONLY frozen pack: its lineage resolves to a corpus record here.

l9-ci-debt-lsp carries one recorded, test-only defense pack
(``tests/fixtures/packs/test-only-frozen``, CI-CONVERGENCE lane 2) and proves
the editor consumes it: install, trust, activation, and a diagnostic that names
the pack, its rule and the corpus lineage the pack publishes. The LSP must not
read Intelligence corpus internals, so the last hop -- that lineage resolves to
a real corpus record -- is proven here, where the corpus lives.

This rebuilds the pack through the same Path A reference pipeline that built it
(``test_reference_pipeline``: the genuine SDK finding bundle plus the test's
repair records, real SDK and Semgrep) and asserts:

- the pipeline reproduces the frozen identity exactly: pack id, archive bytes,
  snapshot, analysis run and compilation;
- the pack rule's recurrence fingerprint is the canonical rule's recurrence
  key;
- that lineage resolves to the genuine SDK finding record: it is in the
  snapshot's record index, produced by l9-ci-sdk, and its learning observation
  of the rule carries the same fingerprint.

Nothing is signed or published here. The signature on the frozen pack was made
once, with a key generated for that fixture alone and destroyed; it proves
consumption mechanics, not a real signed release (CICV-Q4).
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from l9_debt_intelligence.historical.bootstrap import repository_root
from tests.compilation.frozen_sdk_pin import build_frozen_pack

ROOT = repository_root()

#: The identities l9-ci-debt-lsp records in
#: tests/fixtures/packs/test-only-frozen/PROVENANCE.json once re-recorded for the
#: rescan-identity change (CTO answer Q1, 2026-12-21). Until that lane lands, the
#: LSP fixture still carries the previous pack, pack_969fc9d1.
FROZEN = {
    "pack_id": "pack_a19715149c8d56fec930e3ec099b3b100b47c3cad74181aa5cb82ed518b90d66",
    "pack_version": "0.1.0-testonly.1",
    "archive_sha256": (
        "21aac572ba07d267be53ef7abd625a353131130cc56f5899e905258b35fbf82e"
    ),
    "corpus_snapshot": (
        "cs_f040bca54c1e2b81dc7863de369a0bc1e6fd9f061879db0f6e75becbb1082cad"
    ),
    "analysis_run": (
        "ar_85aa297a646d4b2d638fca6c0794059f27629f9ee6f043dbd0812cdf48ee1e03"
    ),
    "compilation_id": (
        "compile_c31198a4b39b64e99ae47207ab835c63a29011c5a5d44337a533084679aaec1f"
    ),
    "candidate_id": (
        "candidate_743f81044d1c5cf9f27a8ea435d448fb75b64c9c64daa52d2f386aaaef7ba6c6"
    ),
    "recurrence_fingerprint": (
        "8da555ff79785fa0e61e733819afd16c7110f0308a3b159ea0a7d52e73965cd6"
    ),
    "corpus_record": (
        "cr_acf3819c7870593a8ede657013e2bc1a14cc7d9c51dd4c37049a3b2d9c6ed5fd"
    ),
}
RULE = "L9-PYTHON-BROAD-EXCEPT"
#: ``l9_debt_intelligence.ingestion.learning`` keys recurrence by canonical rule.
RULE_NAMESPACE = "l9.recurrence/v1:canonical-rule"


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class FrozenLspPackLineageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._directory = tempfile.TemporaryDirectory()
        cls.workspace = Path(cls._directory.name) / "workspace"
        cls.workspace.mkdir()
        # The frozen identities bind the SDK the pack was recorded under, so the
        # pack is rebuilt under that recorded pin (frozen_sdk_pin), never under
        # whatever SDK this suite locks. A build failure raises: never a skip.
        cls.build = build_frozen_pack(
            ROOT,
            Path(cls._directory.name) / "recorded-environment",
            cls.workspace,
            FROZEN["pack_version"],
        )
        cls.pack = _json(Path(cls.build["pack_path"]) / "defense-pack.json")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._directory.cleanup()

    def test_the_pipeline_reproduces_the_frozen_identity(self) -> None:
        self.assertEqual(FROZEN["pack_id"], self.build["pack_id"])
        self.assertEqual(FROZEN["pack_version"], self.build["pack_version"])
        self.assertEqual(FROZEN["archive_sha256"], self.build["archive_sha256"])
        archive = Path(self.build["archive_path"]).read_bytes()
        self.assertEqual(FROZEN["archive_sha256"], hashlib.sha256(archive).hexdigest())
        for key in ("corpus_snapshot", "analysis_run", "compilation_id"):
            self.assertEqual(FROZEN[key], self.build[key], key)

    def test_the_rule_lineage_is_the_frozen_lineage(self) -> None:
        (rule,) = self.pack["rules"]
        self.assertEqual(RULE, rule["canonical_rule_id"])
        self.assertEqual(FROZEN["candidate_id"], rule["candidate_id"])
        self.assertEqual(
            {
                "corpus_snapshot": FROZEN["corpus_snapshot"],
                "analysis_run": FROZEN["analysis_run"],
                "compilation_id": FROZEN["compilation_id"],
                "recurrence_fingerprint": FROZEN["recurrence_fingerprint"],
            },
            rule["lineage"],
        )
        key = hashlib.sha256(f"{RULE_NAMESPACE}\0{RULE}".encode()).hexdigest()
        self.assertEqual(key, rule["lineage"]["recurrence_fingerprint"])

    def test_the_lineage_resolves_to_the_genuine_sdk_finding_record(self) -> None:
        record_id = FROZEN["corpus_record"]
        snapshot = _json(
            self.workspace / "snapshots" / FROZEN["corpus_snapshot"] / "manifest.json"
        )
        self.assertEqual(FROZEN["corpus_snapshot"], snapshot["snapshot_id"])
        store = self.workspace / "store"
        index = (store / "indexes" / "record-ids.txt").read_text(encoding="utf-8")
        self.assertIn(record_id, index.split())
        self.assertEqual(snapshot["record_count"], len(index.split()))

        record = _json(store / "records" / f"{record_id}.json")
        self.assertEqual(record_id, record["record_id"])
        self.assertEqual(
            ("Quantum-L9/l9-ci-sdk", "static_finding"),
            (record["producer_id"], record["event_class"]),
        )
        observations = _json(store / "observations" / f"{record_id}.json")
        matching = [
            item
            for item in observations
            if item["canonical_rule_id"] == RULE
            and item["recurrence_fingerprint"] == FROZEN["recurrence_fingerprint"]
        ]
        self.assertTrue(matching)
        self.assertTrue(all(item["record_id"] == record_id for item in matching))


if __name__ == "__main__":
    unittest.main()
