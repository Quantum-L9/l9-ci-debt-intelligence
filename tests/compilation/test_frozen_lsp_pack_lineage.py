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
from l9_debt_intelligence.publication.assembler import assemble_pack
from tests.compilation import test_reference_pipeline as pipeline

ROOT = repository_root()

#: Recorded in l9-ci-debt-lsp tests/fixtures/packs/test-only-frozen/PROVENANCE.json.
FROZEN = {
    "pack_id": "pack_969fc9d1609275eb4962f4d5cc0a766642d97d9b87fef256aeaaf6c3c3ca4cdb",
    "pack_version": "0.1.0-testonly.1",
    "archive_sha256": (
        "43a2c5b83cf607f005d9e77d8ffcf47932428c64fa5ad765b8814d84608d8943"
    ),
    "corpus_snapshot": (
        "cs_9c1b3f374e43da59def585c7ed44fac47edda10fc55a1187028dbe6425ec0ad3"
    ),
    "analysis_run": (
        "ar_b5b24c39bc1098fb6f6f3cb81f5055aa83abce37606e0fa5e32353e6202e07d2"
    ),
    "compilation_id": (
        "compile_57d78ad3d7629bb933eebf14a8c549905453d7c0b431fa2972c488d658907887"
    ),
    "candidate_id": (
        "candidate_f6c73a6625bda678dd3ac8580aaaeb0678a457efd2ccd6b1b018c111e485f2c1"
    ),
    "recurrence_fingerprint": (
        "8da555ff79785fa0e61e733819afd16c7110f0308a3b159ea0a7d52e73965cd6"
    ),
    "corpus_record": (
        "cr_1e75b9bffdb735d1983f5032f7a44738ab7bc98de4b729608508ef5a5bd3b4c4"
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
        cls.workspace = Path(cls._directory.name)
        compilation = pipeline._compile(cls.workspace, repairs=True)
        cls.build = assemble_pack(
            compilation_path=compilation,
            output_root=cls.workspace / "packs",
            version=FROZEN["pack_version"],
            taxonomy_version="1.0.0",
            sdk_contract_version="l9.integration-contract/v1",
            compatibility_path=ROOT / ".l9/default-compatibility.json",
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
