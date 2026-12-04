"""A crash mid-write must not leave an Outcome that can never be admitted.

`OutcomeStore.ingest` used to create the record file with O_EXCL and only then
write its bytes. A crash in between left a torn record: empty or a prefix of
the canonical document. Every re-drive then read different bytes under the
same content identity and raised "outcome identity collision", so that outcome
could never be admitted, and `load()` (read by the effectiveness report
builder) failed on the undecodable file. The ledger had the same class of
defect: a torn final line was glued to the next appended entry.

These tests reproduce the torn states directly on disk (acceptance M03(c)).
"""

from __future__ import annotations

import dataclasses
import json
import tempfile
import threading
import time
import unittest
import unittest.mock
from pathlib import Path

from l9_debt_intelligence.contracts.canonical import canonical_json
from l9_debt_intelligence.effectiveness import storage
from l9_debt_intelligence.effectiveness.errors import (
    EffectivenessVerificationError,
)
from l9_debt_intelligence.effectiveness.models import Outcome
from l9_debt_intelligence.effectiveness.storage import (
    OutcomeStore,
    outcome_identity,
)

ROOT = Path(__file__).resolve().parents[2]


def _outcome(event_id: str = "lsp_evt_torn_0001") -> Outcome:
    return Outcome(
        event_id=event_id,
        producer_id="Quantum-L9/l9-ci-debt-lsp",
        producer_contract="l9.telemetry-event/v1",
        pack_id="pack_" + "a" * 64,
        pack_version="0.1.0",
        canonical_rule_id="l9.debt." + "b" * 32,
        surface="LSP",
        outcome_class="diagnostic_shown",
        observation_scope="lsp_event",
        observed_at="2026-11-24T12:00:00Z",
        finding_id=None,
        repository_pseudonym=None,
        snapshot_identity=None,
        document_identity=None,
        policy_mode=None,
        latency_ms=None,
        effort_minutes=None,
        limitations=(),
    )


def _encoded(outcome: Outcome) -> bytes:
    identity = outcome_identity(outcome)
    return canonical_json({"outcome_id": identity, **outcome.as_dict()}) + b"\n"


class TornRecordTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.store = OutcomeStore(Path(self._tmp.name))
        self.store.initialize()
        self.outcome = _outcome()
        self.path = self.store.records / f"{outcome_identity(self.outcome)}.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _assert_complete(self) -> None:
        self.assertEqual(_encoded(self.outcome), self.path.read_bytes())
        loaded = self.store.load()
        self.assertEqual(1, len(loaded))
        self.assertEqual(self.outcome.event_id, loaded[0]["event_id"])

    def test_redrive_completes_a_torn_prefix_record(self) -> None:
        self.path.write_bytes(_encoded(self.outcome)[:37])
        result = self.store.ingest(self.outcome)
        self.assertEqual("accepted", result["status"])
        self._assert_complete()
        self.assertEqual("duplicate", self.store.ingest(self.outcome)["status"])

    def test_redrive_completes_an_empty_record(self) -> None:
        # The crash point right after the O_EXCL create, before any byte.
        self.path.write_bytes(b"")
        self.assertEqual("accepted", self.store.ingest(self.outcome)["status"])
        self._assert_complete()

    def test_crash_before_publish_leaves_no_record_and_redrive_succeeds(
        self,
    ) -> None:
        with (
            unittest.mock.patch(
                "l9_debt_intelligence.effectiveness.storage.os.link",
                side_effect=OSError("simulated crash before the record is published"),
            ),
            self.assertRaises(OSError),
        ):
            self.store.ingest(self.outcome)
        self.assertFalse(self.path.exists())
        self.assertEqual((), self.store.load())
        self.assertEqual("accepted", self.store.ingest(self.outcome)["status"])
        self._assert_complete()

    def test_a_different_complete_record_is_still_a_collision(self) -> None:
        other = json.loads(_encoded(self.outcome))
        other["outcome_class"] = "diagnostic_accepted"
        self.path.write_bytes(canonical_json(other) + b"\n")
        with self.assertRaises(RuntimeError):
            self.store.ingest(self.outcome)
        self.assertNotEqual(_encoded(self.outcome), self.path.read_bytes())

    def test_a_non_prefix_partial_record_is_still_a_collision(self) -> None:
        self.path.write_bytes(b'{"outcome_id":"tampered')
        with self.assertRaises(RuntimeError):
            self.store.ingest(self.outcome)

    def test_load_names_an_unreadable_record_instead_of_crashing(self) -> None:
        self.path.write_bytes(_encoded(self.outcome)[:37])
        with self.assertRaises(EffectivenessVerificationError) as raised:
            self.store.load()
        self.assertIn(self.path.name, str(raised.exception))

    def test_no_temporary_file_is_left_or_loaded(self) -> None:
        self.store.ingest(self.outcome)
        self.assertEqual([self.path], sorted(self.store.records.iterdir()))

    def test_concurrent_recovery_of_one_torn_record_admits_one_payload(
        self,
    ) -> None:
        # Review finding (P2): two re-drives of the same torn record, whose
        # payloads differ outside the outcome identity, must not both see the
        # prefix and both replace it. One completes it; the other collides.
        first = self.outcome
        second = dataclasses.replace(first, outcome_class="diagnostic_accepted")
        self.assertEqual(outcome_identity(first), outcome_identity(second))
        self.path.write_bytes(_encoded(first)[:37])
        self.assertTrue(_encoded(second).startswith(self.path.read_bytes()))

        first_has_read = threading.Event()
        real_read = storage._read_existing
        calls: list[str] = []

        def paused_read(path: Path) -> bytes:
            data = real_read(path)
            if threading.current_thread().name == "first" and not calls:
                calls.append("first")
                first_has_read.set()
                time.sleep(0.3)  # the second re-drive starts in this window
            return data

        outcomes: dict[str, str] = {}

        def run(name: str, outcome: Outcome) -> None:
            try:
                outcomes[name] = str(self.store.ingest(outcome)["status"])
            except RuntimeError as error:
                outcomes[name] = f"collision: {error}"

        with unittest.mock.patch.object(storage, "_read_existing", paused_read):
            one = threading.Thread(target=run, args=("first", first), name="first")
            two = threading.Thread(target=run, args=("second", second), name="second")
            one.start()
            self.assertTrue(first_has_read.wait(5))
            two.start()
            one.join(10)
            two.join(10)

        self.assertEqual("accepted", outcomes["first"])
        self.assertTrue(outcomes["second"].startswith("collision"), outcomes)
        self.assertEqual(_encoded(first), self.path.read_bytes())


class TornLedgerTests(unittest.TestCase):
    def test_torn_ledger_line_is_not_glued_to_the_next_entry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = OutcomeStore(Path(directory))
            store.initialize()
            store.ledger.write_bytes(b'{"schema_version":"l9.effectiveness-led')
            store.ingest(_outcome())
            lines = store.ledger.read_bytes().split(b"\n")
            self.assertEqual(b'{"schema_version":"l9.effectiveness-led', lines[0])
            entry = json.loads(lines[1])
            self.assertEqual("accepted", entry["status"])
            self.assertEqual(b"", lines[-1])


if __name__ == "__main__":
    unittest.main()
