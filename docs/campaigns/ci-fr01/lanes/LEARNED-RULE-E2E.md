# LEARNED-RULE-E2E — one learned defensive rule, end to end

Campaign `ci-fr01`. Lane repository `Quantum-L9/l9-ci-debt-intelligence`
(base `0a0a740`). Read-only: `l9-ci-debt-lsp` `9987d41`, `l9-ci` SDK 2.1.0
(`e6db9e72` here, `3595cfa7` in the LSP pin), Semgrep 1.186.0.

Operator directive: no new features, no architectural expansion, no
Foundation change. Fix only existing defects that block this lifecycle.
CTO DIRECTIVE (2026-12-09) for this lane:
- the compilation is produced on C1;
- the publish workflow takes it from a draft release asset that replaces the
  artifact input;
- `verify-compilation` stays the integrity gate;
- the draft is deleted only if the contract permits it.

## Acceptance

- The per-hop lifecycle map records commands, inputs, credentials, owners and
  present/configured status, citing file:line.
- Every hop runnable without C1 data or operator keys is executed with recorded
  evidence (command, revision, output digest).
- Each blocking defect found is fixed at its root cause with a test that fails
  without the fix, or is named as a CTO-BLOCKER with owner and smallest
  unblocker.
- Required checks are green before merge.

## The rule

`L9-PYTHON-BROAD-EXCEPT` (`semgrep_reference` →
`l9.baseline.python.broad-except`, ruleset `l9-baseline`). This is the only
class in `SDK_RULE_REFERENCES`
(`src/l9_debt_intelligence/compilation/regression.py:81`). It is therefore the
only candidate the compiler can make executable and the assembler can pack.
Fingerprint-only candidates are `not_executable` and never packed (D22,
`compilation/emitters.py:46`).

## Lifecycle map

| # | Hop | Command / workflow | Inputs | Credential / environment | Present & configured | Owner |
|---|---|---|---|---|---|---|
| 1 | Resolver feedback ingest | `l9-intelligence ingest-resolver-feedback` (`cli.py:160`); live path `serve-feedback-ingress` (`cli.py:192`) | `l9.intelligence-feedback-event/v1` | ingress bearer `L9_INTELLIGENCE_INGRESS_TOKEN` | present; production corpus on C1 `/srv/l9-intelligence/corpus` | C1 service `l9-intelligence-ingress` |
| 2 | Snapshot (the only hop on C1) | `build-snapshot`, `verify-snapshot` (`cli.py:240`, `:255`), run by the deployed install: `uv run --frozen --no-sync --directory /opt/l9-ci-debt-intelligence` | append-only store `/srv/l9-intelligence/corpus` | none | present; needs only the core dependencies (duckdb and pyarrow are core in `pyproject.toml`) | operator on C1 |
| 3 | Stage snapshot | `gh release create snapshot-<snapshot_id12> snapshot.tar.gz --draft` | snapshot directory as a tarball | operator GitHub auth | operator step (a draft release creates no tag until published) | operator workstation |
| 4 | Analytics | `build-analytics`, `verify-analytics` (`cli.py:278`, `:292`) in `publish-defense-pack.yml` | verified snapshot | none | in the workflow | Actions |
| 5 | Compile (candidate state) | `compile-candidates`, `verify-compilation` (`cli.py:301`, `:312`) in the workflow; stops if `promotion_eligible_count` is 0 | verified analysis; `l9_ci` SDK (`.[dev]`, Python 3.12) and Semgrep 1.188.0 isolated with pipx | none | in the workflow | Actions |
| 6 | Assemble, sign, verify, release (channel `experimental`) | `.github/workflows/publish-defense-pack.yml` (`workflow_dispatch`) → `gh release create defense-v<version> --target $GITHUB_SHA`; evidence uploaded as artifact `defense-pack-evidence-<run_id>` | `snapshot_release_tag`, `pack_version`, `taxonomy_version`, `channel` | environment `defense-experimental` holding `L9_DEFENSE_PACK_PRIVATE_KEY_B64` (CTO ANSWER 2026-12-09: present; not at repo or org level; no shadow or stable environment); `contents: write` | never run, 0 releases | operator dispatch, after a CTO ANSWER |
| 7 | SDK consumption | `l9_ci.evaluation.evaluate_source`, invoked by the LSP for each `semgrep_reference` row (`l9-ci-debt-lsp` `src/l9_debt_lsp/analysis/pack_references.py`) | packaged SDK ruleset | none | present. The SDK has no pack loader of its own; the LSP resolves the reference and the SDK executes it | developer host |
| 8 | LSP diagnostic | installed wheel: `python -m l9_debt_lsp.cli install-pack / activate-pack / verify-installed-pack`, then stdio `initialize` / `initialized` / `textDocument/didOpen` | released manifest and archive; a trusted-key registry entry (see "LSP trust registry") | trust registry | present | developer / editor |

## Evidence (local; ephemeral key; nothing published)

Revision `0a0a740` plus this branch. The drivers reuse the repository's own
test helpers: `tests/compilation/test_reference_pipeline.py` for the real SDK
finding and ten historical repair events, and in the LSP,
`tests/analysis/test_semgrep_reference.py`, `tests/runtime/test_publish_over_jsonrpc.py`
and `tests/witness/test_editor_prevention_witness.py`. Each hop calls the
`l9-intelligence` console script.

| Hop | Result | Output digest |
|---|---|---|
| 1 | 3 resolver feedback fixtures (`tests/fixtures/producers/resolver-feedback-fw-d8/*.valid.json`) `accepted`; SDK bundle and 10 repairs accepted | — |
| 2 | snapshot `cs_29ffde75…`, 14 records, verify rc=0 | `deterministic_output_hash b2448bf7…` |
| 3 | analysis `ar_b1b5cbaf…`, verify rc=0 | `6f8eaea4…` |
| 4 | compilation `compile_d879b7a9…` `valid`. Six candidates; `semgrep_reference L9-PYTHON-BROAD-EXCEPT` scored 4.25 with compiler state `promotion_eligible` and three held-out fixtures passed | `5a3f7385…` |
| 5 | compilation tarred as the operator would stage it; the workflow's unsafe-path check passed, and its extract plus `verify-compilation` returned the same `deterministic_output_hash` | tarball `9b9f0da6…` |
| 6 (local, no release) | pack `pack_6b484ee3…` v`0.1.0-exp.1`, `rule_count 1`, signed Ed25519 channel `experimental`, `verify-defense-pack` `valid` | archive `eeec3820…` |
| 2 (core-only install) | a venv with only the core dependencies (no `dev` extra; `import l9_ci` fails) built and verified the same snapshot `cs_29ffde75…` | — |
| 4–6 (workflow rehearsal) | the workflow's own step scripts, from "Validate signing secret" to "Verify signed pack", ran against a staged `snapshot.tar.gz` (stubbed `gh`, ephemeral key, local Semgrep 1.186.0, release step not run). Every step rc=0: `promotion_eligible_count 1`, pack `pack_04343aaf…` v`0.1.0-exp.2`, `rule_count 1`, `verify-defense-pack` `valid` | archive `ca7e8152…` |
| 8 | wheel installed outside the checkout. The CLI installed, activated and verified the pack. `didOpen` of a bare `except:` published `L9-PYTHON-BROAD-EXCEPT` (`provider_rule_id l9.baseline.python.broad-except`), with `rule_pack_id pack_6b484ee3…`, `rule_pack_version 0.1.0-exp.1`, `corpus_snapshot cs_29ffde75…` and `limitations []` | — |

A compiler state of `promotion_eligible` is not a promotion
(L9-PROMOTION-001). A locally signed pack is not a publication. Nothing was
promoted, activated as blocking, published, or dispatched.

## What a staged snapshot can contain

Checked before moving C1 to snapshot-only (AGENTS.md INTEL-P5).
- A snapshot row (`snapshots/parquet.py:19-60`) carries:
  - record provenance: ids, hashes, `producer_id`, `event_class`, the
    `redaction_status` and `limitations_json`;
  - the learning columns (`contracts/learning_columns.py:30-41`).
- It has no payload body (`payload_content_hash` only), no source content and
  no absolute paths. The snapshot identity excludes paths and machine
  identity (`.l9/snapshot-contract.yaml`).
- `component` is a keyed `path_` token (`ingestion/learning.py`).
- `limitations_json` is producer text that passed ingestion redaction:
  secrets, absolute paths and 40-hex git ids are refused
  (`ingestion/redaction.py`). That is a floor, not a proof.
- One defect was found: a raw repository identity could reach
  `occurrence_scope` (D3). D3 is fixed in PR #146, and `build-snapshot` now
  fails closed on any stored row that is not pseudonymous.

## What a staged compilation can contain

Checked before relying on the release-asset transport (AGENTS.md INTEL-P5:
"Never distribute corpus records, raw logs, source content, or repository
identities").

- Candidate rows (`compilation/candidates.py:105-146`) contain only:
  - hashes: snapshot, analysis run, fingerprint, candidate id;
  - the `event_class` enum and a `canonical_rule_id`;
  - counts and scores;
  - a compiler-authored title and rationale;
  - limitations, which are fixed strings from analytics
    (`analytics/builder.py:54-63`).
- Recurrence `first_scope` / `last_scope` pseudonyms stay in the analysis and
  are not copied into candidates.
- Regression fixtures and semgrep references carry the reviewed held-out
  sources from `regression.py` and SDK provenance, never corpus content.
- A scan of the evidence compilation found no absolute paths, no
  `repository_<hash>` pseudonyms and no record ids.

## Defects

### D1 — fixed: the publish workflow could not reach any compilation

`publish-defense-pack.yml` downloaded the compilation with
`actions/download-artifact@v4` keyed by `name` only. In v4 the action reads
only the current run's artifacts unless both `run-id` and `github-token` are
supplied ("By default, the permissions are scoped so they can only download
Artifacts within the current workflow run", actions/download-artifact v4
README). The compilation is built on C1, which no Actions run can reach, so
no run ever uploads it either.

Fix (CTO DIRECTIVE): the artifact input is replaced by
`compilation_release_tag`. The workflow runs `gh release download` with
`github.token` for that draft's `compilation.tar.gz`, checks that the asset
exists, refuses absolute or `..` member paths, extracts it, and keeps
`verify-compilation` before assembly. `gh release download <tag>` resolves a
draft by its pending tag (`cli/cli` `pkg/cmd/release/shared/fetch.go`
`FetchRelease` → `fetchDraftRelease`). The staging draft is left in place:
`.l9/publication-contract.yaml` permits no deletion and prohibits "deleting
publication history".

### D2 — fixed: unpinned actions failed `sha-pins`

`actions/checkout@v4` and `actions/download-artifact@v4` were tag-pinned,
which is red on the repository's `sha-pins` check. Checkout is now pinned to
`11d5960a…`, the SHA already used in this repository. An explicit
`actions/setup-python@ece7cb06…` with 3.12 is added; the runner's default
interpreter varies, and the `dev` extra's `l9-ci` pin needs ≥ 3.12.

Test: `tests/publication/test_publish_workflow_inputs.py`. All five cases fail
against the `0a0a740` workflow and pass against this one.

### Q2 — decided: resolver feedback does not attach to a rule (out of scope)

`_resolver_feedback_observations` keys recurrence on `failure.fingerprint`
in the failure namespace (`ingestion/learning.py`). The resolver event carries
no `canonical_rule_id`. Its evidence forms a fingerprint-only `ast_grep`
candidate that is never packed (D22), and never joins the
`L9-PYTHON-BROAD-EXCEPT` group.

CTO ANSWER (2026-12-09): a resolver→rule identity is a producer
schema/contract change, which is a new feature and out of scope today. The
learned rule's evidence is the ingested SDK findings plus the historical
repair events in the corpus, and that satisfies "one real learned rule".
N1 below also stays as is, by the same answer.

### D3 — fixed: a raw repository identity could reach a snapshot

LSP telemetry has no projector, so it falls to `_generic_observations`. Its
consumer schema admits additional properties
(`schemas/intelligence/consumers/lsp-telemetry.schema.json:113`). `_scope`
copied any `payload.repository_pseudonym` string into `occurrence_scope`, and
redaction does not recognise an `owner/name`. A telemetry event carrying
`repository_pseudonym: "Acme-Corp/private-repo"` was accepted, and that value
became a snapshot `occurrence_scope`.

Learning observations are projected and persisted at ingest time
(`ingestion/service.py` `_project_learning` → `store.write_observations`), not
at `build-snapshot`. The snapshot re-reads them through
`contracts/learning_columns.py` `coerce_row` (`snapshots/source.py`
`_load_rows`).

Fix, in three places:
- the projectors (`_scope`, the SDK, resolver and historical
  `repository_identity` assignments) accept only `^repository_[0-9a-f]{64}$`,
  and otherwise fall back to the record-local scope with a limitation that
  does not repeat the value;
- `coerce_row` refuses any `occurrence_scope` or `repository_identity` that
  is neither a pseudonym nor `record:cr_<64 hex>`, so `build-snapshot` over a
  store holding an older raw row fails closed;
- `learning-observation.schema.json` pins both columns to those two forms.

Test: `tests/ingestion/test_scope_identity.py` (7 of 11 fail on `5243362`).
Follow-up, not changed here: the LSP telemetry consumer schema's
`additionalProperties: true` is owned by the LSP contract.

Read-only check of the C1 corpus for rows written before this fix. It prints
counts only, never values:

```bash
sudo -u l9intel uv run --frozen --no-sync --directory /opt/l9-ci-debt-intelligence \
  python -c 'import json,pathlib,re
ok=re.compile(r"(repository_[0-9a-f]{64}|record:cr_[0-9a-f]{64})")
bad=total=0
for p in pathlib.Path("/srv/l9-intelligence/corpus/observations").glob("cr_*.json"):
    for r in json.loads(p.read_text()):
        total+=1
        s=r.get("occurrence_scope"); i=r.get("repository_identity")
        bad+=not (isinstance(s,str) and ok.fullmatch(s)) or (i is not None and not (isinstance(i,str) and ok.fullmatch(i)))
print({"observations":total,"non_pseudonymous":bad})'
```

A non-zero `non_pseudonymous` count means `build-snapshot` on that store now
fails closed. Those rows then need a correction decision (append-only), not an
edit.

### D4 — fixed: the release step could never create a release

`gh release create … --verify-tag` aborts when the tag does not already
exist in the remote (gh manual), and nothing creates `defense-v<version>`
first. The step now passes `--target "${GITHUB_SHA}"`, which creates the tag
at the revision that built the pack.

### D5 — changed: C1 computes only the snapshot (CTO DIRECTIVE)

`compilation_release_tag` is replaced by `snapshot_release_tag`. The job
verifies the snapshot, then builds and verifies analytics, compiles and
verifies, and stops when `promotion_eligible_count` is 0. Assembly, signing,
verification and release are unchanged. The compile and verify reports are
uploaded as run evidence even on failure. Semgrep 1.188.0 (l9-ci-core's lock)
is installed with pipx. It is required because `compile-candidates` executes
each reference through `l9_ci.evaluation.evaluate_source`
(`compilation/regression.py` `default_evaluator`), and that runs `semgrep`
from PATH. 1.188.0 lies inside the SDK's supported range, `>=1.100.0,<2.0.0`
(`l9_ci/providers/semgrep/versioning.py:30-31`).

Test: `tests/publication/test_publish_workflow_inputs.py` fails 7 of 9 on
`5243362`. The rework's precondition, #146's fail-closed scope check, merged
as `2435d92`. This change first went up as #147, stacked on #146. It was
republished as one commit from `main`, because an earlier #147 commit printed
the public trust `key_id` literally and secret scanners report that pattern
(see runbook step 5).

### N1 — note: experimental rollback

`.l9/publication-contract.yaml` `channels.rules.experimental.rollback_required:
true`. The workflow enforces a previous manifest only when the channel is not
`experimental`, and `sign-defense-pack` signs without one. A first
publication has no predecessor. Not changed here (contract owner decision).

### D6 — diagnosed (campaign CI-CONVERGENCE-2026-12-13, WP3): run 48408146939 stopped on an evidence-free corpus, not on a workflow defect

Run `48408146939` (`workflow_dispatch` on `main` @ `7e409f4`,
`snapshot_release_tag=snapshot-293b0783f1f1`) failed in "Compile and verify
candidates". `compile-candidates` and `verify-compilation` both returned 0.
The step then printed `no promotion-eligible candidate: the pack would be
empty` and exited 1. That is the D5 guard working as designed.

Evidence. Run artifact `defense-pack-evidence-48408146939`, re-derived
locally at `5ccefb5`:

| Item | Value |
|---|---|
| staged asset | draft `snapshot-293b0783f1f1` `snapshot.tar.gz` `sha256:4f75b55db82e3cd6e425651672f7ce0d5f65012c88cfad37ed7db064fbb0d49c` (release digest matches the download) |
| snapshot | `cs_293b0783f1f1…`; `verify-snapshot` `valid`; `deterministic_output_hash da404e16…` (CI and local agree) |
| partitions | 1: `event_class=verification_outcome`, `producer_id=Quantum-L9/l9-ci-debt-resolver`, 56 records |
| learning columns, all 56 rows | `canonical_rule_id` null; `validation_outcome` `unknown`; `remediation_class` and `false_positive_disposition` null; 56 distinct `recurrence_fingerprint`; 2 pseudonymous scopes; producer limitation "no resolution was attempted" |
| analysis | `ar_2232d581…`, `valid`, `21a30126…` (CI and local agree) |
| compilation | 56 candidates, every one `ast_grep`, `score 0.35`, `state deferred`; `compiled_candidate_count 0`, `promotion_eligible_count 0` |

Why 0.35 is the ceiling (`compilation/scoring.py:17-21`, `:50-51`, `:66`):
- With one occurrence and one scope per fingerprint, recurrence is `0.5 ×
  0.30` and scope breadth is `1.0 × 0.20`.
- Effort, repair success and false-positive safety are 0, because their
  inputs are null.
- `candidate_state` requires `>= 4.0` for `promotion_eligible`.
- These are the 0.35 ceiling and 4.0 threshold that `ingestion/learning.py:19`
  already names.

Resolver evidence is fingerprint-only, so it is never executable or packed
(D22, Q2), however much of it is ingested.

Root cause: the production corpus contains no evidence for the one packable
rule. There are no ingested SDK finding bundles carrying
`L9-PYTHON-BROAD-EXCEPT` and no historical repair episodes. The local witness
reached 4.25 only with both (Evidence, hop 4).

No code in this repository or in `l9-ci-debt-lsp` is at fault. The threshold
is unchanged. The guard is kept: it is what refused to sign an empty pack.

At `5ccefb5` (intelligence) and `c6e1060` (LSP), the existing witnesses pass
for hops 4–8 against the fixture corpus:
- intelligence `tests/compilation/test_reference_pipeline.py` and
  `tests/publication`: 53 passed;
- LSP `tests/witness`, `tests/analysis/test_semgrep_reference.py` and
  `tests/runtime/test_publish_over_jsonrpc.py`: 28 passed.

The LSP witness builds its wheel with `python -m pip wheel`, so the
interpreter needs `pip`, as `editor-witness.yml` installs it. A uv-created
venv has none.

Unblocker: the operator ingests SDK finding bundles and historical repair
episodes into the C1 corpus, then repeats runbook steps 1–2 for a new
snapshot. A re-dispatch (step 4) is a publication and waits for the CTO.

### B1 — CTO-BLOCKER: production hops need C1 and the operator key

Owner: operator.

## Operator runbook

**Superseded, 2026-12-23.** Steps 1, 2 and 4 no longer need a person on C1 or a
draft release. `l9-deploy` `corpus-ingest.yml` builds and verifies the snapshot
and reports its sha256, that private repository keeps the archive, and
`publish-defense-pack.yml` takes `snapshot_commit`, `snapshot_path` and
`snapshot_sha256`. The steps below are the record of the earlier route.

### 0. Preconditions on C1

- The deployed checkout `/opt/l9-ci-debt-intelligence` contains #146 (the
  fail-closed scope check):
  `git -C /opt/l9-ci-debt-intelligence merge-base --is-ancestor 2435d92 HEAD`.
  Until it does, run D3's read-only count first and continue only on
  `non_pseudonymous: 0`.
- `--no-sync` runs the checkout's existing `.venv` exactly as installed and
  never resolves or installs. The deploy mechanism (`uv sync --frozen`, no
  extras, per the CTO DIRECTIVE) installs the core dependencies, and those are
  all `build-snapshot` and `verify-snapshot` need. Verified locally with a
  core-only venv; the C1 deploy runbook itself is not in a repository this
  lane can read (UNKNOWN). Nothing new is installed on the box.

### 1. On C1, as `l9intel`: snapshot and verify, then tar

```bash
OUT=/srv/l9-intelligence/work/learned-rule-e2e-$(date -u +%Y%m%dT%H%M%SZ)
sudo -u l9intel mkdir -p "$OUT"
sudo -u l9intel uv run --frozen --no-sync --directory /opt/l9-ci-debt-intelligence \
  l9-intelligence build-snapshot --storage-root /srv/l9-intelligence/corpus \
  --snapshots-root "$OUT/snapshots" --output "$OUT/snapshot.json"
SNAP=$(jq -r .snapshot_path "$OUT/snapshot.json")
sudo -u l9intel uv run --frozen --no-sync --directory /opt/l9-ci-debt-intelligence \
  l9-intelligence verify-snapshot "$SNAP" --output "$OUT/snapshot-verify.json"
sudo -u l9intel tar -czf "$OUT/snapshot.tar.gz" -C "$(dirname "$SNAP")" "$(basename "$SNAP")"
sha256sum "$OUT/snapshot.tar.gz"; basename "$SNAP"
```

### 2. From the operator workstation: stage a draft release

```bash
scp c1:"$OUT/snapshot.tar.gz" ./snapshot.tar.gz
sha256sum snapshot.tar.gz   # must equal the C1 digest
gh release create snapshot-<snapshot_id12> snapshot.tar.gz \
  --repo Quantum-L9/l9-ci-debt-intelligence --draft \
  --title "Staged snapshot <snapshot_id>" \
  --notes "Verified on C1; staging input for publish-defense-pack (not a pack)."
```

`<snapshot_id12>` is the first 12 hex characters after `cs_`.

### 3. Signing key (operator only; never in chat or the repository)

Done (CTO ANSWER 2026-12-09). The private key is in Infisical and in the
`L9_DEFENSE_PACK_PRIVATE_KEY_B64` secret of environment
`defense-experimental`, generated with `l9-intelligence
generate-publication-key`. Only the public key below leaves the operator.

### 4. Dispatch (after a CTO ANSWER)

```bash
gh workflow run publish-defense-pack.yml -R Quantum-L9/l9-ci-debt-intelligence \
  -f snapshot_release_tag=snapshot-<snapshot_id12> \
  -f pack_version=0.1.0-exp.1 -f taxonomy_version=1.0.0 -f channel=experimental
```

### 5. LSP trust registry (editor witness on a developer host)

The LSP verifies a pack only against
`<state-root>/trust/trusted-keys.json` (`l9-ci-debt-lsp`
`src/l9_debt_lsp/packs/paths.py:48`). `<state-root>` is resolved in this
order:
1. `--state-root` on the CLI;
2. `L9_DEBT_LSP_STATE_ROOT`;
3. `$XDG_STATE_HOME/l9/debt-lsp`;
4. `~/.local/state/l9/debt-lsp` on Linux, `~/Library/Application
   Support/L9/debt-lsp` on macOS, `%LOCALAPPDATA%/L9/debt-lsp` on Windows
   (`paths.py:9-24`).

The LSP CLI has no command that adds a key, so the operator writes this
document. Its shape is the one the LSP's own witness uses
(`tests/analysis/test_semgrep_reference.py:227`), filled in with the
experimental-channel public key from the CTO ANSWER of 2026-12-09:

```json
{"schema_version": "l9.trusted-key-registry/v1",
 "keys": [{"key_id": "<KEY_ID>",
           "algorithm": "Ed25519",
           "public_key": "I3YE/BbffjpPg7escIgcue4CeRseMFmLjtl9J5wCxGI=",
           "enabled": true, "usages": ["defense-pack-verification"],
           "issuer": "Quantum-L9/l9-ci-debt-intelligence", "limitations": []}]}
```

- `<KEY_ID>` is `l9_debt_lsp.packs.trust.public_key_id(public_key)`
  (`trust.py:22`), which Intelligence mirrors in `publication/crypto.py:34`.
  Compute it rather than copy it: a literal `key_` followed by 64 hex
  characters is reported by secret scanners as an API key, although this one
  is public. For this key it begins `key_63078041`, matching the CTO's
  independent derivation.

  ```bash
  python -c "from l9_debt_intelligence.publication.crypto import public_key_id; \
  print(public_key_id('I3YE/BbffjpPg7escIgcue4CeRseMFmLjtl9J5wCxGI='))"
  ```
- The released `publication-manifest.json` carries the same `public_key`.
  The LSP refuses an embedded key that differs from the trusted one.
- This key is scoped to the experimental channel. No private key appears
  here or anywhere in the repository.

Then run `install-pack --manifest publication-manifest.json --archive
<archive>`, `activate-pack`, and `verify-installed-pack`, and open a document
with a bare `except:`. No LSP change is required.
