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

## Status in this PR (builder record)

| Item | State | Evidence or routing |
|---|---|---|
| Snapshot hash vs `created_by` | Fixed | `tests/snapshots/test_snapshot_writer_independence.py` rebuilds under a foreign `created_by` and gets the same hash with no collision. On unmodified `main` it fails with `SnapshotCollisionError`. Each partition now records `content_sha256` (schema plus rows), and the deterministic hash binds that. The file `sha256` stays an integrity check. Legacy manifests verify unchanged. `.l9/snapshot-contract.yaml` `manifest.partition_hashes` documents this. |
| EF-3 split candidates | Fixed | Canonical-attributed history now fingerprints in the rule namespace, so one rule makes one candidate. Non-canonical identities stay in the failure namespace. Tested by `tests/ingestion/test_rule_identity_unification.py`, which fails on `main`. |
| OutcomeStore → effectiveness metrics | Tested | `tests/effectiveness/test_outcome_store_feeds_report.py` pins store records → `build_effectiveness_report` rule and pack metrics. There was no test before. |
| EF-2a (OutcomeStore into candidate score) | Routed | Changes the candidate scorer's inputs (`compilation/candidates.py`, `.l9/compiler-contract.yaml`). That is a contract change, so it goes to the CTO as a question. Smallest unblocker: a CTO ruling on whether, and how, OutcomeStore rows enter `rule-effectiveness`. |
| EF-2b (effort evidence) | Routed | Owner: CTO. Smallest unblocker: a decision to either name a producer that measures repair effort in minutes, or change the scorer weight. |
| EF-2c / canonical rule attribution from Resolver | Routed | Owners: Quantum-L9/l9-ci-debt-resolver and Intelligence. Smallest unblocker: Resolver feedback (`l9.intelligence-feedback-event/v1`) carries `canonical_rule_id`. The SDK path is already canonical end to end. |
| Hosted ingestion readback (I-READBACK) | Blocked | Owner: operator / C1 host owner (INTEL-FW-D12: no agent SSH, docker or git on C1). Smallest unblocker: redeploy hosted ingress from `main`, then read back one old and one new event. The local round trip is tested in `tests/ingestion/test_resolver_feedback_fw_d8.py`. |
| Broad-except witness | Unchanged | Held-out regression evidence is in `docs/evidence/INT-EMIT-FIRST-PASS-2026-12-09.md`. No defined deliverable was found, so it is routed as a question. |

Lane-local decisions:

- The deterministic hash binds logical content rather than stripping
  `created_by` from the file bytes. Encoder layout can also change between
  pyarrow releases, and the contract already declares `pyarrow_version`
  informational.
- EF-3 is fixed at ingestion, where the fingerprint is derived, not at
  compilation. The snapshot identity binds `observation_set_hash`, so a
  re-derived corpus gets a new snapshot id rather than a collision.
