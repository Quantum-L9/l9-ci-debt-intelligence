# Lane D — widened historical harvest: ranked failure-family inventory

Campaign `ci-activation-12-12`, lane D (INTELLIGENCE). The run used existing tooling only. Nothing new was built, no hosted write was made, and no pack was published.

## Result

- 51 merged PRs from 2 repositories were harvested. They produced 102 admitted events and 0 quarantined.
- The events fall into **3 recurring failure families**.
- The existing compiler emitted **9 candidates**. Of those, **0 compiled** and **0 are promotion-eligible**. All 9 are `deferred` / `not_executable`, for the reason `fingerprint_only: no executable SDK rule backs this candidate (D22)`.
- No signed pack was published (step 5 = ADVISORY). The corpus is keyed with a scratch pseudonym key, and the publish workflow's own policy forbids packing fingerprint-only candidates.

## Ranked inventory

Rank follows the existing compiler score (`l9.candidate-rule/v1`). Each family has 3 candidates, one per event class: CI failure classification, repair attempt and verification outcome. They all share the family's score.

| # | Family (job › failed step) | Repo | Evidence (episodes) | PRs | Score | Reusable intervention | Eligibility |
|---|---|---|---|---|---|---|---|
| 1 | `Test Suite` › `pytest bounded selection (make test-fast)` | Cursor-Governance | 17 (19 failure observations) | 1 (#1941) | 2.783 | none recorded: no executable SDK rule; `action_contract.behavior=diagnose`, no automatic fix | deferred, not_executable (D22) |
| 2 | `Analyze (central Core)` › `Enforce repository verification` | Cursor-Governance | 10 (13 failure observations) | 4 (#1941, #2002, #2017, #2018) | 2.783 | none recorded: diagnose only | deferred, not_executable (D22) |
| 3 | `Analyze (central Core)` › `Judge pull-request test expense` + `Enforce repository verification` | l9-state | 7 (7 failure observations) | 3 (#20, #21, #23) | 2.333 | none recorded: diagnose only | deferred, not_executable (D22) |

Mapping from fingerprint to family:

| Fingerprint (recurrence) | Semantic failure identity | Family |
|---|---|---|
| `b892701b309f…` | `historical:414c74552ef9…` | 1 |
| `7ce73ea13d2b…` | `historical:1f23ea967b10…` | 2 |
| `b5379cd44532…` | `historical:4823fd2aa349…` | 3 |

Each fingerprint is matched to its identity by exact episode count and repository scope (17/10/7). Repository scopes are pseudonymised in the corpus. They were re-identified by the same counts: scope `repository_a2c34193…` carries 81 events, which equals the Cursor-Governance total, and scope `repository_2a49c47c…` carries 21, which equals the l9-state total.

### Score components (existing scoring, unmodified)

| Family | recurrence | scope_breadth | repair_success | false_positive_safety | effort |
|---|---|---|---|---|---|
| 1, 2 | 5.0 | 1.0 | 0.556 | 5.0 | 0.0 |
| 3 | 3.5 | 1.0 | 0.556 | 5.0 | 0.0 |

`effort` is 0.0 because all 34 classification observations carry `effort_minutes = unknown`. Historical evidence is reconstructed, so no effort number is asserted (effort-atlas: `known_observation_count = 0`).

## Co-occurrence

There is one pair, families 1 and 2, both in Cursor-Governance: Jaccard 1.0 with 1 shared scope. They co-occur in the same repository. Family 3 shares no scope with either.

## Rule effectiveness (all records)

| Metric | Count |
|---|---|
| Attempts | 102 |
| Successful | 2 |
| Failed | 16 |
| Unknown | 100 |
| Confirmed true positives | 2 |
| Confirmed false positives | 0 |

Success ratio: 0.111.

## Harvest coverage

| Repo | Merged PRs harvested | Source observations | Episodes | Admitted events | PRs with events |
|---|---|---|---|---|---|
| Quantum-L9/Cursor-Governance | 26 (25 in window 2026-12-04..11 plus #1941 cost probe) | 6,178 | 27 | 81 | 4 |
| Quantum-L9/l9-state | 25 | 1,184 | 7 | 21 | 3 |

Harvester: `python -m l9_debt_intelligence.historical <repo> <pr> --without-logs`, read-only, at f968c0a. Exit code 3 means no native events; that is a normal result, not an error. 44 of 51 PRs exited with 3.

**Not harvested:**
- l9-ci-core, Cognitive.Engine.Graphs, l9-graphiti-memory and Enrichment.Inference.Engine. This session gets REST 403 on them because a read-only attach yields git only, not the API. Widening to them needs an API-capable attach.
- Memory: the same constraint applies.

## Immutable snapshot and digests (scratch)

| Artifact | Id | deterministic_output_hash | manifest sha256 |
|---|---|---|---|
| Store | verify-store `valid`: 102 records, 0 duplicates, 0 quarantined | — | — |
| Snapshot | `cs_92b461c6bf0a4b8710b9302332f3c2631805746a90328e7d404c411e4aa65e9f` (3 partitions, verify `valid`) | `bce8876c8c024789599d577a92b4df33b488012afbb31c858cfe45787eee7360` | `f27589df357a97f5191f93566ebdfb721cbae9a1c0f525533f712dc9988c434e` |
| Analysis | `ar_ebe183e15e2c612f5cceeeba935414e4471926d7772983174395d806c463426e` (verify `valid`) | `de7fa1db9a780003d55e489ba753e00377737e52116a1383b9352aef5575152c` | `f2826c4a79258236b85315eb3508bebb06b03dd25fb6049ecb9a992633039db9` |
| Compilation | `compile_c34003622a74009d661561e71eb22fdcab53fad9e7d23968efdd71a7811a9cba` (verify `valid`) | `a214fb688edf5f8b4254f24e15e38b7ccaee2b867a4e81e3d74bb5b9cf1bcd06` | `b61550e1c3353c31f86d521508939b347fa7f15226cd898f28a97b6530182118` |

These artifacts live in session scratch. They were built with a scratch pseudonym key and are not reproducible against the production corpus. The digests prove this run's internal consistency; they are not a production snapshot.

## Why no pack was published (step 5)

1. The only publish path is `.github/workflows/publish-defense-pack.yml`. It requires a snapshot release staged by an operator, the protected environment, and the secret `L9_DEFENSE_PACK_PRIVATE_KEY_B64`. This lane has none of them, and a scratch-keyed corpus must not feed it.
2. Even with all three, every candidate is fingerprint-only. The compiler emits these as `not_executable`, never packed (D22), so a pack built from this snapshot would carry no rules.

## What would move a family to eligible

The blocker is the same for all three families: the evidence is fingerprint-only. A family becomes compilable once the failing CI produces **SDK finding bundles**, which carry a canonical rule id. With those, the compiler can bind an executable SDK rule. That is an activation of an existing path (the SDK finding emitter on these repos' CI), not new code.

The order of value follows the ranking above: family 1 (`make test-fast`) and family 2 (`Enforce repository verification`) in Cursor-Governance first.
