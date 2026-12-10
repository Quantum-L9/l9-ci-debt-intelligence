# CORPUS-ENRICHMENT — real corpus enrichment (CI Activation Sprint II, lane B)

Campaign `ci-fr01`. Lane repository `Quantum-L9/l9-ci-debt-intelligence`
(base `7e409f4`; replaces #149, closed for a gitleaks false positive in its history). Read-only: `l9-ci-core` `4f31153b`, `l9-ci-sdk` `9a178c53`,
`l9-ci-debt-resolver` `af24165e`.

Operator directive: zero new features, no architectural expansion, no
Foundation or Semantic Compiler change. Reuse existing commands. Fix only
defects that block this lane. C1 production data is read only through the
deployed install and written only through the hosted ingress or the deployed
install's ingest commands run by the operator (HANGAR RULE). Existing keys
only. Unknowns stay Unknown.

## Spec (CTO)

- Inventory of genuine bundles (run URLs, artifact ids, digests) and the
  bounded period.
- Historical mining executed over real inputs with recorded outputs; ingestion
  path and single-writer evidence stated; operator steps recorded where C1 or
  keys are needed.
- Real recurrence, candidate, effectiveness and advisory reports produced
  (digests, counts, Unknowns preserved) or the blocking hop named with owner.
- Required checks green before merge of any PR.

Coding-agent projection: `l9.projection/coding-agent-execution@1`,
ADMITTED_AND_CURRENT, bundle `@acbd296b0714`, authority `.github@fd9b3b90`.
Binding here: L9-UNKNOWN-001, L9-PROMOTION-001, L9-EVIDENCE-001,
L9-VALIDATION-001.

## 1. Genuine bundles

Source: Core workflow "Nightly findings sink (Core)",
`l9-ci-core/.github/workflows/nightly-sink.yml` (workflow id `425853100`,
cron `47 8 * * *`). Each matrix leg uploads
`l9-semgrep-<matrix-id>-<run>-<attempt>` holding
`l9/<matrix-id>/finding-bundle.json` (`nightly-sink.yml:205-215`, `:574-590`).

Bounded period: **2026-11-26 .. 2026-12-09**, 17 runs (14 `schedule`
45786596221 … 48264852834, 3 `workflow_dispatch` 48374043151, 48383638354,
48387941738), all at run conclusion `failure` (matrix `fail-fast: false`; each
leg still uploaded). Run 45579907098 (2026-11-25) holds only bandit artifacts
and is outside the period. Run URL form:
`https://github.com/Quantum-L9/l9-ci-core/actions/runs/<run_id>`.

| Measure | Value |
|---|---|
| Analysis artifacts | 85 (5 repositories × 17 runs) |
| Artifact zip sha256 = GitHub `digest` | 85 / 85 |
| `finding-bundle.json` schema_version / SDK_version | 1.2.0 / 2.0.0 (all) |
| Existing consumer schema (`SdkFindingBundleAdapter.validate`) | 85 valid, 0 invalid |
| Findings | 1,506: `L9-PYTHON-BROAD-EXCEPT` 1,421; three `l9:semgrep:python.lang.security.*` 80; `L9-PYTHON-WRITABLE-FILE-MODE` 4; `AST-ROUTING-003` 1 |
| Distinct (repository, scanned revision) | 52 |
| Selected for ingestion (first night per revision) | 52 bundles, 1,114 findings |

Repositories: `cognitive-engine-graphs`, `cursor-governance`,
`enrichment-inference-engine`, `l9-ci-core`, `l9-ci-sdk`.

Per-bundle rows (run id, artifact id and digest, bundle sha256, scanned
revision, finding count, selection): [`CORPUS-ENRICHMENT.bundles.tsv`](CORPUS-ENRICHMENT.bundles.tsv).

### Decision S1 — one bundle per scanned revision

The nightly sink rescans unchanged heads. A bundle's `event_id` hashes the
whole native document, including `generated_at`
(`ingestion/sdk_finding_bundle.py:197-209`). A rescan of the same revision is
therefore a new corpus event, not a duplicate. `recurrence_rows` counts every
member (`analytics/metrics.py:53`). Ingesting all 85 would count the nightly
cadence as recurrence. Only the first night's bundle per
`(repository, scanned_revision)` is selected; the others are marked
`same_revision_as_earlier_night`. Nothing in `learning.py` is changed: `_scope`
belongs to a sibling lane.

## 2. Ingestion path and the single writer

| Fact | Citation |
|---|---|
| `FilesystemCorpusStore` is single-writer; no cross-thread lock; the ingress serves one request at a time | `ingestion/http_ingress.py:36-42`, `:424-426`; `ingestion/storage.py:17` |
| The hosted ingress admits only resolver feedback and LSP telemetry | `ingestion/http_ingress.py:1-24` |
| SDK bundles enter only through `ingest-sdk-finding-bundle`, which requires `L9_INTELLIGENCE_PSEUDONYM_KEY` and `L9_INTELLIGENCE_PATH_KEY` | `cli.py:596-620` |
| Historical events enter only through `python -m l9_debt_intelligence.historical`, which writes the corpus through `IngestionService` and requires `L9_INTELLIGENCE_PSEUDONYM_KEY` | `historical/bootstrap.py:126-169` |

Consequence: both record classes reach the C1 corpus only through the
deployed CLI, run by the operator **while `l9-intelligence-ingress` is
stopped**, so there is one writer at a time. The Resolver's durable outbox
retries the `503`/connection refusal that producers see meanwhile
(`http_ingress.py:1-10`). This session holds neither C1 access nor the keys,
and no key was generated (B1).

## 3. Historical mining over real inputs

### D1 — fixed: job logs were requested in a media type GitHub refuses

`historical/provider.py:205` asked for `GET /repos/{o}/{r}/actions/jobs/{id}/logs`
with `Accept: text/plain`. GitHub (`Server: github.com`, 2026-12-09) answers
HTTP 415, `"Unsupported 'Accept' header: 'text/plain'. Must accept
'application/json'."`. The same request with `application/vnd.github+json`
returns 200 `text/plain`. `_raise_status` turned the 415 into `ProviderError`.
The default `include_logs=True` bootstrap therefore failed on every pull
request with a CI job. Reproduced live on this repository's PR #145 (job
148587570076).

Fix: the log request uses the default JSON media type. Test:
`tests/historical/test_provider_job_logs.py`. Its transport reproduces
GitHub's 415. It fails against `7e409f4` (`HTTP 415`) and passes with the fix.

The deployed C1 install (`0a0a740f`) predates the fix. Until it is
redeployed, the operator runs the bootstrap with `--without-logs`. That
mode loses log evidence. The loss is recorded as a limitation and is not
coerced.

### Live run (this session, fixed provider, no admission)

Inputs: every pull request merged 2026-11-26 .. 2026-12-09 in
`Quantum-L9/l9-ci-debt-intelligence` (22, [`list`](CORPUS-ENRICHMENT.prs-l9-ci-debt-intelligence.txt))
and `Quantum-L9/l9-ci-core` (82, [`list`](CORPUS-ENRICHMENT.prs-l9-ci-core.txt)).

The driver calls the existing stages in bootstrap order (`bootstrap.py:66-86`):
`HistoricalHarvester` (with `CheckpointStore`) → `screen_observations` →
`normalize_observations` → `reconstruct_episodes` → `HistoricalDerivedStore`.
It stops before `HistoricalEventProjector` (needs the operator's pseudonym
key) and `IngestionService` (the corpus writer). State root was a scratch
directory outside the repository and outside any corpus.

| Repository | PRs mined | Source observations | Quarantined (`sensitive_content`) | Normalized | Episodes |
|---|---|---|---|---|---|
| l9-ci-debt-intelligence | 22 / 22 | 5,248 | 1,090 | 4,276 | 50 |
| l9-ci-core | 9 / 82 (73 NOT MINED, see below) | 3,274 | 623 | 2,686 | 14 |

Source observations by kind (l9-ci-debt-intelligence): check_run 1,871,
ci_job 1,540, job_log 1,200, workflow_attempt 541, commit 74, pull_request 22.
Before D1 the 1,200 job logs aborted the harvest.

Episodes (l9-ci-debt-intelligence, 50):

| Measure | Value |
|---|---|
| Outcome | `clean_verified` 25, `repeated_failure` 12, `outcome_unknown` 12, `new_failure` 1 |
| Attribution class | `transition_inferred` 37, `unresolved` 12, `direct_transition_verified` 1 |
| Evidence grade | C 37, U 12, B 1 |

Episodes (l9-ci-core, 14): outcome `outcome_unknown` 10, `clean_verified` 2,
`repeated_failure` 2; attribution `unresolved` 10, `transition_inferred` 2,
`direct_transition_verified` 2; grade U 10, C 2, B 2.

l9-ci-core mined: #395, 396, 397, 400, 401, 402, 404, 405, 407. NOT MINED: the
other 73.
- 71 stopped at HTTP 403 with `rate_limit_remaining=0`: the run exhausted the
  session's 15,000/h REST budget. A Core PR costs hundreds of calls, mostly job
  logs.
- #398 and #403 stopped on `http.client.RemoteDisconnected`.

They were not retried, so the run would not hold the shared budget at zero.
Runbook step 2 mines all 82 with the operator token. Note N1: `UrlLibTransport`
maps only `URLError` to `ProviderError` (`historical/provider.py:51-54`), so a
dropped connection escapes as a raw `RemoteDisconnected`. It aborts one PR and
nothing is coerced. It is not changed here, because the bootstrap is per PR and
the operator reruns that PR.

The 22 `outcome_unknown` / `unresolved` episodes (12 + 10) stay Unknown. None of these
episodes is admitted to any corpus by this session.

Run record digest: `mine-l9-ci-debt-intelligence.json` sha256
`19fa67bcaa232803ce3d2fc836e9b983d765ab7a40a0ebb7766818f22662fdc4`;
`mine-l9-ci-core.json` sha256
`3ad4ff24f3bb03f5df06cc8f3d67c454374495c4c17a82dd70d794cd5f5bf65c`.

## 4. Reports

| Report | Command | Status |
|---|---|---|
| Recurrence (`recurrence-report.json`, `l9.recurrence-report/v1`) | `build-analytics`, `verify-analytics` | **Blocked: B1.** Needs the C1 corpus after operator ingestion. |
| Candidates | `compile-candidates`, `verify-compilation` | **Blocked: B1.** |
| Effectiveness | `build-effectiveness-report --defense-pack` (required, `cli.py:463-481`) | **Blocked: B2.** |
| Advisory (rule/pack `recommendations` inside the effectiveness report, `effectiveness/recommendations.py`) | same | **Blocked: B2.** Recommendations stay advisory; nothing is promoted. |

No report is produced over substitute data. A report over fixtures or a
locally generated key would not describe the corpus (L9-UNKNOWN-001,
L9-DEGRADE-001).

### B1 — CTO-BLOCKER: ingestion and recurrence/candidate reports need C1 and the keys

Owner: operator. Smallest unblocker: run the runbook below, steps 0–3, and
return the receipts listed in step 3.

### B2 — CTO-BLOCKER: effectiveness and advisory need an assembled defense pack

`build-effectiveness-report` requires `--defense-pack`. This repository has 0
releases (`GET /repos/Quantum-L9/l9-ci-debt-intelligence/releases`, 2026-12-09).
`materialize-outcomes` also resolves outcomes only against assembled packs
(`cli.py:516-550`). Owner: the LEARNED-RULE-E2E lane (publish workflow, #148)
and the operator (signing key, dispatch). Smallest unblocker: one published
`experimental` pack. Then run `materialize-outcomes` and
`build-effectiveness-report` against it.

## Operator runbook

Owner: operator, on C1 as `l9intel`, using the deployed install only. Run from a checkout of
`docs/campaigns/ci-fr01/lanes/`.

Single writer: the ingress `l9-intelligence-ingress` is the only process that may
write `/srv/l9-intelligence/corpus` while it runs (`http_ingress.py:36-42`,
`:424-426`). SDK finding bundles and historical events have no ingress route
(`http_ingress.py:1-24`), so they enter through the deployed CLI **with the
ingress stopped**. Producers absorb the gap: the resolver's durable outbox
retries `503`/connection errors, and the LSP keeps its spool.

The keys are the existing ones (`L9_INTELLIGENCE_PSEUDONYM_KEY`,
`L9_INTELLIGENCE_PATH_KEY`; Secrets Manager ref recorded in
`docs/specs/INT-PSEUDO-JOIN.md`). Export them into the operator shell from the
existing store. Never generate new ones, never pass them as flags.

### 0. Workstation: fetch and verify the bundles

```bash
mkdir -p corpus-enrichment && cd corpus-enrichment
# rows with selection=ingest only (decision S1)
tail -n +2 CORPUS-ENRICHMENT.bundles.tsv | awk -F'\t' '$13=="ingest"' |
while IFS=$'\t' read -r _d run _e _h aid name repo adig bdig _r _v _n _s; do
  gh api "repos/Quantum-L9/l9-ci-core/actions/artifacts/$aid/zip" > "$aid.zip"
  echo "${adig#sha256:}  $aid.zip" | sha256sum -c - || exit 1
  mkdir -p "$aid" && unzip -q -o "$aid.zip" -d "$aid"
  f=$(find "$aid" -name finding-bundle.json)
  echo "${bdig#sha256:}  $f" | sha256sum -c - || exit 1
  printf '%s\t%s\n' "$repo" "$f" >> ingest-list.tsv
done
tar -czf bundles.tar.gz ingest-list.tsv $(cut -f2 ingest-list.tsv); sha256sum bundles.tar.gz
scp bundles.tar.gz c1:/srv/l9-intelligence/work/
```

### 1. C1: stop the writer, ingest, verify, restart

```bash
W=/srv/l9-intelligence/work/corpus-enrichment-$(date -u +%Y%m%dT%H%M%SZ)
sudo -u l9intel mkdir -p "$W" && sudo -u l9intel tar -xzf /srv/l9-intelligence/work/bundles.tar.gz -C "$W"
L="sudo -u l9intel --preserve-env=L9_INTELLIGENCE_PSEUDONYM_KEY --preserve-env=L9_INTELLIGENCE_PATH_KEY uv run --directory /opt/l9-ci-debt-intelligence l9-intelligence"
$L verify-store --storage-root /srv/l9-intelligence/corpus --output "$W/store-before.json"
sudo systemctl stop l9-intelligence-ingress
systemctl is-active l9-intelligence-ingress && exit 1     # must print inactive
cd "$W"; i=0
while IFS=$'\t' read -r repo f; do i=$((i+1))
  $L ingest-sdk-finding-bundle "$f" --repository "$repo" \
     --storage-root /srv/l9-intelligence/corpus --output "$W/ingest-$i.json" || echo "REJECT $i $repo $f"
done < ingest-list.tsv
$L verify-store --storage-root /srv/l9-intelligence/corpus --output "$W/store-after.json"
sudo systemctl start l9-intelligence-ingress && systemctl is-active l9-intelligence-ingress
jq -s 'group_by(.status)|map({status:.[0].status,n:length})' "$W"/ingest-*.json
```

### 2. C1: historical mining (bounded period, writer still stopped)

Run on a revision that contains the job-log fix (D1). On `0a0a740f` add
`--without-logs` (CI-failure classification then loses log evidence; that is
recorded as a limitation, not coerced).

```bash
sudo systemctl stop l9-intelligence-ingress
H="sudo -u l9intel --preserve-env=L9_INTELLIGENCE_PSEUDONYM_KEY --preserve-env=GITHUB_TOKEN uv run --directory /opt/l9-ci-debt-intelligence python -m l9_debt_intelligence.historical"
for pr in $(cat CORPUS-ENRICHMENT.prs-l9-ci-debt-intelligence.txt); do
  $H Quantum-L9/l9-ci-debt-intelligence "$pr" --storage-root /srv/l9-intelligence/corpus \
     --state-root /srv/l9-intelligence/historical-state > "$W/hist-intel-$pr.json"; echo "$pr rc=$?"
done   # repeat for Quantum-L9/l9-ci-core with CORPUS-ENRICHMENT.prs-l9-ci-core.txt
$L verify-store --storage-root /srv/l9-intelligence/corpus --output "$W/store-after-hist.json"
sudo systemctl start l9-intelligence-ingress
```

`rc=3` with `native_events: 0` means the PR produced no episode; it is not an
error. Any `rejected`/`quarantined` admission is kept as reported.

### 3. C1: reports (read-only over the corpus; ingress may run)

```bash
$L build-snapshot --storage-root /srv/l9-intelligence/corpus --snapshots-root "$W/snapshots" --output "$W/snapshot.json"
SNAP=$(jq -r .snapshot_path "$W/snapshot.json"); $L verify-snapshot "$SNAP" --output "$W/snapshot-verify.json"
$L build-analytics "$SNAP" --analytics-root "$W/analysis" --output "$W/analysis.json"
AN=$(jq -r .analysis_path "$W/analysis.json"); $L verify-analytics "$AN" --output "$W/analysis-verify.json"
$L compile-candidates "$AN" --compilation-root "$W/compilation" --output "$W/compile.json"
COMP=$(jq -r .compilation_path "$W/compile.json"); $L verify-compilation "$COMP" --output "$W/compile-verify.json"
sha256sum "$AN"/recurrence-report.json "$AN"/rule-effectiveness.json "$COMP"/*.json
jq '{candidate_count, compiled_candidate_count, promotion_eligible_count}' "$W/compile.json"
```

Return to the CTO: the `*-verify.json` documents, the sha256 lines, the
`compile.json` counts, and `jq '.rows|length'` of the recurrence report. Do not
paste corpus rows.

## 5. Canonical repair attribution from SDK bundle pairs (isolated pilot)

CTO ANSWERs (2026-12-09), with the operator's approval: run the admitted SDK
locally at R^1 and R of up to 10 historical PRs, add the narrowly scoped miner
correction, and run the isolated pipeline. Isolated means no dispatch, no
hosted call and no C1 operation. It uses a scratch key that was never printed
or committed.

### STEP 1: no producer path set `identity_authority: canonical`

The contract permits the value (`historical-resolution-event.schema.json:42`)
and learning honours it (`ingestion/learning.py:372-375`). But the only failure
identity producer hard-codes `historical_noncanonical`
(`historical/normalization.py:242`).

### STEP 2: correction (`historical/bundle_attribution.py`, `bootstrap.py`)

`python -m l9_debt_intelligence.historical <repo> <pr> --base-bundle B
--head-bundle H --canonical-rule-id R`. Attribution is made only when all of
these hold:
- both documents are `l9.finding-bundle/v1` with no provider failure;
- the head bundle scanned the PR's `merge_commit_sha`;
- the base bundle scanned that commit's first parent (`commit_parents`, one
  REST read);
- the SDK named the rule in the base bundle.

SDK fingerprints include line and column
(`l9-ci-sdk/l9_ci/providers/semgrep/identities.py:46-63`), so a repair is a
per-path fall in the rule's finding count. Its outcome is the PR head's own
check runs:
- `clean_verified` if all passed;
- `new_failure` if any failed (kept);
- `outcome_unknown` otherwise.

None of these is a repair:
- churn (the count does not fall);
- a deleted path (kept as `outcome_unknown`);
- green CI without the pair.

Paths and raw revisions never enter an event. Tests:
`tests/historical/test_bundle_attribution.py` (20 cases).

### STEP 3: evidence

Producer: `l9-ci` at `7de738e9` (SDK_version 2.0.0), Semgrep 1.188.0, packaged
L9 ruleset only (`--no-registry-config`). Run as Core runs it
(`l9-ci-core/.github/actions/invoke-sdk/invoke.py:235-275`), from inside a
`git archive` of each revision. Candidates are the Cursor-Governance first-parent
merges since 2026-10-15 whose diff removes a bare or broad `except` line.
cognitive-engine-graphs and enrichment-inference-engine are not reachable from
this session.

| PR | R^1 → R | Bundle sha256 (R^1 / R) | Rule findings R^1 → R | Head CI | Canonical events |
|---|---|---|---|---|---|
| #1654 | `73203dbc` → `36924914` | `539ff087…` / `ba75afcb…` | 63 → 63 | success | 0 (diff removed 10 lines; the SDK count did not fall) |
| #825 | `ebfa7b31` → `6203613d` | `9dd3938a…` / `f68e4cf2…` | 17 → 16 | unknown (23 success, 3 skipped, 1 cancelled) | 1 `outcome_unknown` |
| #1108 | `756ba14a` → `089214e4` | `2c26b43b…` / `4564ae60…` | 34 → 34 | unknown | 0 |
| #1240 | `240d733b` → `8e3edb42` | `e22e2b1a…` / `735f9f06…` | 37 → 36 | success | **1 `clean_verified`** |
| #784 | `e31ea231` → `1b66ea14` | `a9f441c8…` / `341deece…` | 17 → 17 | unknown | 0 |
| #1059 | `f270a5e2` → `b746903b` | `ed53ded6…` / `e6e4c52e…` | 33 → 33 | failure | 0 |
| #742 | `fa5488dd` → `8e38ce5d` | `6751c9ec…` / `b1d4ee39…` | 16 → 16 | unknown | 0 |
| #1643 | `36e6d296` → `3012218c` | `4449fb94…` / `f6db99c0…` | 56 → 58 (one path 7 → 8: churn) | unknown | 0 |

Isolated corpus: the 52 selected nightly bundles (section 1), plus every
bootstrap event of the 8 PRs: 27 noncanonical CI-episode events and 2
canonical events. Steps:

| Step | Identifier | `deterministic_output_hash` | Status |
|---|---|---|---|
| store | 81 records | — | `valid` |
| snapshot | `cs_cd35ed17…` | `55eee52a…` | `valid` |
| analysis | `ar_708efb3d…` | `77160e0b…` | `valid` |
| compilation | `compile_e47fa5c1…` | `af12ddd9…` | `valid` |

`L9-PYTHON-BROAD-EXCEPT` (`semgrep_reference`), score **4.25**, state
`promotion_eligible`:

| Component | Value | Weighted | Evidence |
|---|---|---|---|
| recurrence | 5.0 | 1.50 | 1,061 static findings |
| scope breadth | 5.0 | 1.00 | 5 repositories |
| repair effort | 0.0 | 0.00 | no effort minutes exist in any producer |
| verified repair success | 5.0 | 0.75 | 1 passed, 0 failed, 1 unknown (`success_ratio` 1.0) |
| false-positive safety | 5.0 | 1.00 | 1 confirmed true positive, 0 false positives (`false_positive_ratio` 0.0) |

Held-out evaluation (`regression-results.json`): 6/6 passed; for each of the
rule's two candidates, 1 positive, 1 negative and 1 decoy.

**Read this score with its sample size.** Repair success and false-positive
safety each rest on one verified repair (PR #1240). The compiler's criteria
(`compilation/scoring.py:66-68`) do not weigh sample size. The state is
computed, not admitted (L9-PROMOTION-001).

### Batch completion (9 genuine candidates, not 10)

The same qualifying query over l9-ci-core and l9-ci-sdk (first-parent merges
since 2026-10-15 whose Python diff removes a bare or broad `except`) returns
one PR: l9-ci-core #203 (`d3fc1b30` → `f1a69c90`). The batch is therefore 9
candidates. It was not padded.

#203 scans: same SDK, Semgrep 1.188.0 and ruleset digest `347b3146a3f47f0f`;
coverage `complete` on both sides; 0 errors; 36 and 33 files analyzed.
- The three-file difference is files the PR moved or removed.
- Bundle sha256: `ff6f1ca4…` / `e2262a16…`.
- Zero `L9-PYTHON-BROAD-EXCEPT` findings on either side: the removed `except`
  lines were in test files, which the SDK scan does not cover.
- Attribution refused it ("the SDK did not name the canonical rule in the base
  bundle"). It contributes no canonical event.

#203 also exposed defect D2: a refused pair raised after the PR's own events
were admitted, so the bootstrap wrote no receipt. Fixed here: the refusal is
recorded as `bundle_attribution.refused` and the exit code is 3. Test:
`test_a_refused_pair_is_reported_in_the_receipt_not_raised`, which fails on
`eba74ea`.

Rerun on all 9:
- 87 records;
- snapshot `cs_20217615…`, hash `0bbaf3f2…`, `valid`;
- analysis `ar_ed8317ee…`, hash `ad2ceab7…`, `valid`;
- compilation hash `03009067…`, `valid`;
- held-out evaluation 6/6 passed.

`L9-PYTHON-BROAD-EXCEPT` is unchanged: **4.25, `promotion_eligible`**.

| Component | Value | Evidence |
|---|---|---|
| recurrence | 5 | |
| scope breadth | 5 | |
| effort | 0 | |
| repair success | 5 | rests on **1** verified repair (#1240): 1 passed, 0 failed |
| false-positive safety | 5 | rests on **1** confirmed true positive (#1240): 0 false positives |

The other canonical event (#825) is `outcome_unknown` and counts toward
neither.

## 6. C1 runbook for the 9-PR batch (operator, through a Cursor agent)

The operator's agent runs
[`CORPUS-ENRICHMENT.c1-agent-prompt.md`](CORPUS-ENRICHMENT.c1-agent-prompt.md)
on their workstation and reaches C1 only through `ssh c1`. Helpers, each
pinned by sha256 in the prompt:

| File | Purpose |
|---|---|
| `CORPUS-ENRICHMENT.c1-prepare.sh` | workstation: fetch the 52 nightly bundles; regenerate the 18 PR-pair bundles |
| `CORPUS-ENRICHMENT.c1-write.sh` | C1 write session, run once per approved `[write]` step |
| `CORPUS-ENRICHMENT.c1-score.jq` | read-only score preview |
| `CORPUS-ENRICHMENT.c1-content.jq` | install-independent bundle content digest |
| `CORPUS-ENRICHMENT.pr-bundles.tsv` | the 18 pair bundles: revision, `generated_at`, content digest |

**Evidence route: regenerate, never transfer.**
- No artifact of this session's isolated corpus goes to C1, and the scratch key
  stays here.
- The workstation regenerates the PR-pair bundles with the admitted SDK
  `7de738e9` at their recorded `generated_at`, then checks them against the
  manifest.
- C1 pseudonymises with the production keys, by reference: Infisical
  `cursor-governance` `/` `L9_INTELLIGENCE_PSEUDONYM_KEY` and
  `L9_INTELLIGENCE_PATH_KEY`. `L9_FEEDBACK_PSEUDONYM_KEY` is the Actions name
  for the same value (`ops/secrets/infisical-cursor-governance.yaml:277-290`),
  so the new records share repository identities with the 56 already there.

**D3 (fixed here).** Two evidence base scans were `partial`: a Semgrep rule
timed out on one file. Bundle attribution refused only `failed`. It now
refuses anything but `complete` on either side. Tests:
`test_incomplete_coverage_on_either_side_is_refused` and
`test_a_bundle_without_coverage_is_refused`; both fail on `9574bb6`.
- Both partial bases were rescanned `complete`, with the same rule counts
  (63, 56). Neither PR's outcome changed: #1654 had no change and #1643 is
  churn.
- Raw bundle bytes embed the scanner's ruleset path, so the manifest pins
  content, not bytes.

**Dry runs** (core-only install of this branch with `uv sync --frozen`, as on
C1; scratch key; no ingress):

| Run | Result |
|---|---|
| `prepare.sh` | rc 0; 52 artifacts verified; 18 bundles regenerated under another install path, all content digests matching; inputs sha256 `740c7a14…` |
| W2 | 52 `accepted`; store `valid`, 52 records |
| W3 | rc `3 0 0 0 0 0 3 0 3`; per-PR receipts exactly as the prompt's table |
| R1 | 87 records, `valid`; ledger prefix hash equals the before-hash |
| R2 | snapshot `cs_a56c758f…` and analysis `ar_a93f5cc1…`, both `valid` |
| W2 re-run (earlier run) | 52 `duplicate`, `record_count` unchanged |

Score preview: `{"recurrence":5,"scope_breadth":5,"effort":0,"repair_success":5,"false_positive_safety":5,"total":4.25,"state":"promotion_eligible"}`.

Workflow rehearsal on that staged snapshot (dev install, Semgrep 1.188.0):
- `verify-snapshot` `valid`;
- `compile-candidates`: `promotion_eligible_count` 1,
  `L9-PYTHON-BROAD-EXCEPT` 4.25;
- held-out evaluation 6/6 passed;
- `verify-compilation` `valid`.

On C1 the record count becomes 56 + the accepted count. The snapshot id
differs from the dry run, because it covers the 56 production records.

Nothing was run on C1. The publish workflow was not dispatched.
