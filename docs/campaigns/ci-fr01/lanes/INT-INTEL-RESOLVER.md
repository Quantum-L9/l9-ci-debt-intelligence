# INT-INTEL-RESOLVER — Intelligence/Resolver integration (FACTORY-RELIABILITY-01)

Lane spec as dispatched by the CTO, carried beside the code.

## Objectives, in evidence order

1. Hosted ingestion and readback.
2. Canonical rule attribution.
3. OutcomeStore records feeding effectiveness.
4. The effort-evidence decision.
5. Identity consolidation: EF-2a, EF-2b, EF-2c and EF-3.
6. The broad-except witness.

Known main defect: the snapshot `deterministic_output_hash` includes the
Parquet `created_by` writer string (`src/l9_debt_intelligence/snapshots/builder.py:130-160`).
A different pyarrow therefore raises `SnapshotCollisionError`, contrary to
`.l9/snapshot-contract.yaml:73-92`.

## Acceptance

- `deterministic_output_hash` is independent of the Parquet `created_by`
  writer string. A test rebuilds under a different `created_by` and gets the
  same hash.
- Hosted ingestion writes and reads back a canonical event, with a test
  proving the round trip.
- Rule attribution uses canonical rule ids end to end, with a test.
- OutcomeStore records feed effectiveness metrics, with a test.
- EF-2a, EF-2b, EF-2c and EF-3 each land as merged PRs, or each carries a
  named owner and the smallest unblocker.
- `ruff check`, `ruff format --check`, `mypy` and `pytest -q` pass.

## Rules

- GitHub through `gh api` REST only.
- Work in a dedicated branch cut from fetched `origin/main`.
- Publish only with `PR_REMEDIATE=0 make pr`, after `l4_local begin` and
  `authorize-release` run as separate calls.
- Never write to `Quantum-L9/.github`, never weaken a test, and never commit
  secrets.
- A genuine blocker names its owner and the smallest unblocker.
