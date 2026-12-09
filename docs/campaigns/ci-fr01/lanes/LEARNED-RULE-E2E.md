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
| 2 | Snapshot | `build-snapshot`, `verify-snapshot` (`cli.py:240`, `:255`) | append-only store | none | present | operator on C1 |
| 3 | Analytics | `build-analytics`, `verify-analytics` (`cli.py:278`, `:292`) | verified snapshot | none | present | operator on C1 |
| 4 | Compile (candidate state) | `compile-candidates`, `verify-compilation` (`cli.py:301`, `:312`) | verified analysis; `l9_ci` SDK (Python ≥ 3.12) and `semgrep` on PATH | none | present. Whether C1 has Semgrep on PATH is UNKNOWN | operator on C1 |
| 5 | Stage compilation | `gh release create <tag> compilation.tar.gz --draft` | compilation directory as a tarball | operator GitHub auth | new operator step (draft release, no tag created until published) | operator workstation |
| 6 | Assemble, sign, verify, publish (channel `experimental`) | `.github/workflows/publish-defense-pack.yml` (`workflow_dispatch`): download staged asset → `verify-compilation` → `assemble-defense-pack` → `sign-defense-pack` → `verify-defense-pack` → `gh release create defense-v<version>` | `compilation_release_tag`, `pack_version`, `taxonomy_version`, `channel` | environment `defense-experimental` holding `L9_DEFENSE_PACK_PRIVATE_KEY_B64`; `contents: write` | never run, 0 releases. Environment and secret names are UNKNOWN: this session's proxy refuses `GET /environments` and `.../secrets` (HTTP 403) | operator dispatch, after a CTO ANSWER |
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
| 8 | wheel installed outside the checkout. The CLI installed, activated and verified the pack. `didOpen` of a bare `except:` published `L9-PYTHON-BROAD-EXCEPT` (`provider_rule_id l9.baseline.python.broad-except`), with `rule_pack_id pack_6b484ee3…`, `rule_pack_version 0.1.0-exp.1`, `corpus_snapshot cs_29ffde75…` and `limitations []` | — |

A compiler state of `promotion_eligible` is not a promotion
(L9-PROMOTION-001). A locally signed pack is not a publication. Nothing was
promoted, activated as blocking, published, or dispatched.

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

### N1 — note: experimental rollback

`.l9/publication-contract.yaml` `channels.rules.experimental.rollback_required:
true`. The workflow enforces a previous manifest only when the channel is not
`experimental`, and `sign-defense-pack` signs without one. A first
publication has no predecessor. Not changed here (contract owner decision).

### B1 — CTO-BLOCKER: production hops need C1 and the operator key

Owner: operator.

## Operator runbook

### 1. On C1, as `l9intel`: snapshot → analytics → compile → verify

```bash
OUT=/srv/l9-intelligence/work/learned-rule-e2e-$(date -u +%Y%m%dT%H%M%SZ)
sudo -u l9intel mkdir -p "$OUT"
L="sudo -u l9intel uv run --directory /opt/l9-ci-debt-intelligence l9-intelligence"
$L verify-store --storage-root /srv/l9-intelligence/corpus --output "$OUT/store.json"
$L build-snapshot --storage-root /srv/l9-intelligence/corpus \
  --snapshots-root "$OUT/snapshots" --output "$OUT/snapshot.json"
SNAP=$(jq -r .snapshot_path "$OUT/snapshot.json")
$L verify-snapshot "$SNAP" --output "$OUT/snapshot-verify.json"
$L build-analytics "$SNAP" --analytics-root "$OUT/analysis" --output "$OUT/analysis.json"
AN=$(jq -r .analysis_path "$OUT/analysis.json")
$L verify-analytics "$AN" --output "$OUT/analysis-verify.json"
$L compile-candidates "$AN" --compilation-root "$OUT/compilation" --output "$OUT/compile.json"
COMP=$(jq -r .compilation_path "$OUT/compile.json")
$L verify-compilation "$COMP" --output "$OUT/compile-verify.json"
jq '{candidate_count, compiled_candidate_count, promotion_eligible_count}' "$OUT/compile.json"
sudo -u l9intel tar -czf "$OUT/compilation.tar.gz" -C "$(dirname "$COMP")" "$(basename "$COMP")"
sha256sum "$OUT/compilation.tar.gz"
```

Preconditions:
- `compile-candidates` needs the `l9-ci` SDK (the `dev` extra, Python ≥ 3.12)
  and `semgrep` on PATH for `semgrep_reference` candidates.
- Stop if `promotion_eligible_count` is 0. Assembly packs only
  promotion-eligible candidates, so the pack would be empty.

### 2. From the operator workstation: stage a draft release

```bash
scp c1:"$OUT/compilation.tar.gz" ./compilation.tar.gz
sha256sum compilation.tar.gz   # must equal the C1 digest
gh release create compilation-<compile_id_prefix12> compilation.tar.gz \
  --repo Quantum-L9/l9-ci-debt-intelligence --draft \
  --title "Staged compilation <compile_id>" \
  --notes "Verified on C1; staging input for publish-defense-pack (not a pack)."
```

### 3. Signing key (operator only; never in chat or the repository)

1. Run `l9-intelligence generate-publication-key --private-key private.pem
   --public-key public.pem`.
2. Store `base64 -w0 private.pem` in Infisical, and as secret
   `L9_DEFENSE_PACK_PRIVATE_KEY_B64` in GitHub environment
   `defense-experimental`.
3. Hand over the public key only.

### 4. Dispatch (after a CTO ANSWER)

```bash
gh workflow run publish-defense-pack.yml -R Quantum-L9/l9-ci-debt-intelligence \
  -f compilation_release_tag=compilation-<compile_id_prefix12> \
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

The LSP CLI has no command that adds a key, so the operator writes the
document. Its shape is the one the LSP's own witness uses
(`tests/analysis/test_semgrep_reference.py:227`):

```json
{"schema_version": "l9.trusted-key-registry/v1",
 "keys": [{"key_id": "<public_key_id(public_key)>", "algorithm": "Ed25519",
           "public_key": "<base64 of the raw 32-byte Ed25519 key>",
           "enabled": true, "usages": ["defense-pack-verification"],
           "issuer": "<operator>", "limitations": []}]}
```

- `public_key` equals the `public_key` field of the released
  `publication-manifest.json`.
- `key_id` is `l9_debt_lsp.packs.trust.public_key_id(public_key)`
  (`trust.py:22`), which Intelligence mirrors in
  `publication/crypto.py:34`.

Then run `install-pack --manifest publication-manifest.json --archive
<archive>`, `activate-pack`, and `verify-installed-pack`, and open a document
with a bare `except:`. No LSP change is required.
