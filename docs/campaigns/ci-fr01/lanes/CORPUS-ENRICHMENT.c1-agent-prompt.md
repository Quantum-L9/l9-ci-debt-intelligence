# Cursor agent prompt: bring the verified 9-PR historical batch into the C1 corpus

You are an agent on the operator's workstation. You reach the production host
only through `ssh c1`. You have no earlier context, so everything you need is
in this prompt.

## Goal

Append genuine evidence to the production corpus `/srv/l9-intelligence/corpus`
on C1. Use only the deployed Intelligence install and its existing
subcommands. The evidence is:

- 52 Core nightly SDK finding bundles;
- 9 historical pull requests, each with an SDK finding-bundle pair.

Then build and verify a snapshot from the corpus, and stage it as the draft
release that `publish-defense-pack.yml` consumes.

Expected outcome: the `L9-PYTHON-BROAD-EXCEPT` preview scores **4.25**
(`promotion_eligible`). The 56 existing records stay byte-identical.

Source of truth for every file and line cited below: `Quantum-L9/l9-ci-debt-intelligence`
at `main` including the PR that adds this prompt (it requires complete scan
coverage for attribution), path `docs/campaigns/ci-fr01/lanes/`.
Call that directory `$LANE`.

## Hard rules (never relax them)

1. **C1 is protected.**
   - Never touch Docker or compose files, `.env*`, `deploy/`, any git
     checkout on C1, or `scripts/deployment/10X_Deploy_Script.sh`.
   - Install nothing on C1. Do not edit or create files under
     `/opt/l9-ci-debt-intelligence`.
   - Write only under `/srv/l9-intelligence/work/` and, through the
     deployed CLI, `/srv/l9-intelligence/corpus`.
2. **Ask before every `[write]` step.**
   - Stop and ask the operator first.
   - Quote the exact command and wait for an explicit "yes".
   - `[read]` steps run without asking.
3. **Any abort condition (A1–A10) ends the run.**
   - Stop and report the condition, the command, and its output.
   - Do not retry, work around it, or "fix" anything.
4. **Secrets by reference only.**
   - Infisical project `cursor-governance`, environment `prod`, path `/`:
     `L9_INTELLIGENCE_PSEUDONYM_KEY`, `L9_INTELLIGENCE_PATH_KEY`, `GITHUB_TOKEN`.
   - Never print, echo, log, paste, or write a value to a file.
   - Values travel only as stdin to `write.sh` over ssh.
5. **One corpus writer at a time.**
   - The ingress `l9-intelligence-ingress` is the corpus writer while it runs.
   - `write.sh` stops it for the write and restarts it on exit, including on
     abort.
6. **Never dispatch `publish-defense-pack.yml`.** Never publish a release
   (drafts only). The CTO decides the dispatch.

## Inputs

| Input | Where it comes from | Integrity |
|---|---|---|
| `CORPUS-ENRICHMENT.bundles.tsv` | `$LANE` | 52 rows with `selection=ingest`; each row carries the artifact digest and the bundle sha256 |
| `CORPUS-ENRICHMENT.pr-bundles.tsv` | `$LANE` | 18 rows (9 PRs × base/head): revision, `generated_at`, install-independent `content_sha256` |
| `CORPUS-ENRICHMENT.c1-content.jq` | `$LANE` | sha256 `8ff23947dcac4c586b25331befdfa48d2faec75f1fbdf4495292d89aff0b5b96`; the content projection the manifest digests |
| `CORPUS-ENRICHMENT.c1-prepare.sh` | `$LANE` | sha256 `6685794c3022971de4929bfa0cb1940531d875b2029469dda40b80755d7fae07` |
| `CORPUS-ENRICHMENT.c1-write.sh` | `$LANE` | sha256 `0f66a15f9d81f90e556d1689edb4160af062915de0db02376bf373f91a3b0441` |
| `CORPUS-ENRICHMENT.c1-score.jq` | `$LANE` | sha256 `125c28fcce4e39148e56ffb6a35f35779053b6680ca03ac212d7ea13da015df7` |

Workstation tools: `gh` (authenticated), `git`, `uv`, `jq`, `tar`, `ssh`,
`scp`, and the Infisical CLI logged in for project `cursor-governance`.

Subcommands used, all existing in the deployed install (`src/l9_debt_intelligence/cli.py`):

| Subcommand | Parser | Handler |
|---|---|---|
| `ingest-sdk-finding-bundle` | `:119-159` | `:596-621` |
| `verify-store` | `:230-239` | `:672` |
| `build-snapshot` | `:240-254` | `:675` |
| `verify-snapshot` | `:255-263` | `:682` |
| `build-analytics` | `:278-291` | `:696` |
| `verify-analytics` | `:292-300` | `:702` |

The historical bootstrap is `python -m l9_debt_intelligence.historical`. Its
flags are at `historical/bootstrap.py:240-262`; `--base-bundle`,
`--head-bundle` and `--canonical-rule-id` come from #151.

## Steps

Set once on the workstation, after checking out Intelligence main to `$INTEL`:

```bash
LANE="$INTEL/docs/campaigns/ci-fr01/lanes"
PREP=$(mktemp -d)/corpus-enrichment          # workstation scratch
TS=$(date -u +%Y%m%dT%H%M%SZ)
WORK=/srv/l9-intelligence/work/corpus-enrichment-$TS   # on C1
RUN='sudo -u l9intel --preserve-env=L9_INTELLIGENCE_PSEUDONYM_KEY,L9_INTELLIGENCE_PATH_KEY,GITHUB_TOKEN uv run --frozen --no-sync --directory /opt/l9-ci-debt-intelligence'
L='sudo -u l9intel uv run --frozen --no-sync --directory /opt/l9-ci-debt-intelligence l9-intelligence'
```

### P1 [read] Script integrity

```bash
shasum -a 256 "$LANE"/CORPUS-ENRICHMENT.c1-{prepare.sh,write.sh,score.jq,content.jq}
```

- **Expected:** `6685794c3022971de4929bfa0cb1940531d875b2029469dda40b80755d7fae07`, `0f66a15f9d81f90e556d1689edb4160af062915de0db02376bf373f91a3b0441`, `125c28fcce4e39148e56ffb6a35f35779053b6680ca03ac212d7ea13da015df7` and `8ff23947dcac4c586b25331befdfa48d2faec75f1fbdf4495292d89aff0b5b96`, in that order.
- **A1:** any digest differs.

### P2 [read] C1 reachable

```bash
ssh -o BatchMode=yes c1 true
```

- **Expected:** exit 0 with no prompt.
- **A2:** non-zero exit, or a password or passphrase prompt. If a passphrase
  is requested, the operator adds the key themselves; you do not.

### P3 [read] Deployed revision on C1

```bash
ssh c1 'cd /opt/l9-ci-debt-intelligence/src/l9_debt_intelligence/historical && sha256sum bundle_attribution.py bootstrap.py provider.py'
```

Expected digests (Intelligence main with the complete-coverage predicate):

- `49bcd569d11388538f423e25172a21799d055e40c0bcd1eb943d226482c5d2b0  bundle_attribution.py`
- `4867613a2a56f0658e0e73bf0e384e9123e04fe08d25d6c89daa5b2c63d83363  bootstrap.py`
- `faf9aae32e345b4bfb9e57de76e7d943836eb4cce1652519dcb21f4e73f29e1e  provider.py`

**A3:** a file is missing or its digest differs. That means C1 still runs an
older Intelligence (for example `0a0a740f`), which lacks the bundle-pair
attribution, its complete-coverage check, and the job-log fix. The operator redeploys through the normal
redeploy; you never deploy.

### P4 [read] C1 tooling and the writer

```bash
ssh c1 'command -v jq && sudo -u l9intel uv --version && systemctl is-active l9-intelligence-ingress'
```

- **Expected:** a jq path, a uv version, and `active`.
- **A3:** any line missing, or the ingress is not `active`.

### P5 [read] Secrets bind on the workstation (names only)

```bash
infisical run --env=prod --path=/ -- sh -c 'for n in L9_INTELLIGENCE_PSEUDONYM_KEY L9_INTELLIGENCE_PATH_KEY GITHUB_TOKEN; do eval "v=\${$n:-}"; [ ${#v} -ge 32 ] && echo "$n bound" || echo "$n MISSING"; done'
```

- **Expected:** three `bound` lines. Only lengths are tested; nothing is
  printed.
- **A4:** any `MISSING`.

### P6 [read] Corpus before the write

```bash
ssh c1 "$L verify-store --storage-root /srv/l9-intelligence/corpus"
ssh c1 'stat -c %s /srv/l9-intelligence/corpus/ledger/events.jsonl; sha256sum /srv/l9-intelligence/corpus/ledger/events.jsonl'
```

- **Expected:** `"status":"valid"` and `"record_count":56`.
- Record `BEFORE_BYTES` and `BEFORE_LEDGER_SHA` as the store hash.
- **A5:** status is not `valid`, or `record_count` is not 56.

### W0 [write, workstation only] Prepare inputs

This writes only under `$PREP`, but still ask first.

```bash
bash "$LANE/CORPUS-ENRICHMENT.c1-prepare.sh" "$LANE" "$PREP"
```

It does four things:

- downloads the 52 nightly bundles from `l9-ci-core` Actions;
- installs the admitted SDK `7de738e9` and Semgrep 1.188.0 into venvs under
  `$PREP`;
- regenerates the 18 PR-pair bundles at their recorded `generated_at`;
- checks the 52 nightly bundles' sha256 and the 18 regenerated bundles'
  install-independent content digest against the two TSVs.

Raw PR-bundle bytes embed the local ruleset path, so they differ across
machines; the content digest does not. It covers revision, producer, coverage,
and every rule finding with its location.

**Expected:** last line `inputs sha256=<INPUTS_SHA>`. Record it.

**A1:** any `ABORT A1` line, or a non-zero exit.

One exception: an `ABORT A1: PR bundle <rev> content differs` caused by a
`partial` coverage status in that bundle is a Semgrep rule timeout. Report
it. With the operator's yes, re-run W0. Bundles that already match are kept
and only mismatching ones are rescanned. Everything stays local; nothing is
on C1.

### W1 [write] Stage inputs on C1

This writes only under `$WORK`, never under `/opt`.

```bash
ssh c1 "sudo -u l9intel mkdir -p $WORK/out $WORK/historical-state"
scp "$PREP/corpus-enrichment-inputs.tar.gz" "$LANE/CORPUS-ENRICHMENT.c1-write.sh" c1:/tmp/
ssh c1 "sha256sum /tmp/corpus-enrichment-inputs.tar.gz /tmp/CORPUS-ENRICHMENT.c1-write.sh"
ssh c1 "sudo -u l9intel tar -xzf /tmp/corpus-enrichment-inputs.tar.gz -C $WORK && install -m 0755 /tmp/CORPUS-ENRICHMENT.c1-write.sh $WORK/write.sh && rm /tmp/corpus-enrichment-inputs.tar.gz /tmp/CORPUS-ENRICHMENT.c1-write.sh && wc -l $WORK/in/sdk-list.tsv $WORK/in/historical-list.tsv"
```

- **Expected:**
  - the two C1 digests equal `INPUTS_SHA` and `0f66a15f9d81f90e556d1689edb4160af062915de0db02376bf373f91a3b0441`;
  - the line counts are 52 and 9.
- **A1:** a digest or a count differs.

### W2 [write] Ingest the 52 nightly SDK bundles

This is a corpus write. The ingress is stopped for its duration.

```bash
infisical run --env=prod --path=/ -- sh -c 'printf "%s\n%s\n%s\n" "$L9_INTELLIGENCE_PSEUDONYM_KEY" "$L9_INTELLIGENCE_PATH_KEY" "$GITHUB_TOKEN"' \
  | ssh c1 "CORPUS=/srv/l9-intelligence/corpus WORK=$WORK INGRESS_UNIT=l9-intelligence-ingress RUN='$RUN' bash $WORK/write.sh sdk"
```

- **Expected:**
  - `ingress stopped`, then `sdk bundles ingested: 52`;
  - `verify-store after sdk: {..."status":"valid"...}` with
    `record_count = 56 + accepted`;
  - then `active`, which shows the ingress restarted.
- Tally the receipts:
  `ssh c1 "jq -s 'map(.status)|group_by(.)|map({(.[0]):length})|add' $WORK/out/sdk-*.json"`.
  Every receipt must be `accepted` or `duplicate`; expect 52 `accepted`.
- **A6:**
  - an `ABORT` line, a non-zero exit, a receipt that is neither accepted nor
    duplicate, or a store status other than `valid`;
  - or the ingress is not `active` at the end. In that case report at once
    and do not restart it yourself.

### W3 [write] Historical bootstrap of the 9 PRs with their bundle pairs

This is a corpus write. The ingress is stopped for its duration, and the
step reads GitHub with `GITHUB_TOKEN`.

```bash
infisical run --env=prod --path=/ -- sh -c 'printf "%s\n%s\n%s\n" "$L9_INTELLIGENCE_PSEUDONYM_KEY" "$L9_INTELLIGENCE_PATH_KEY" "$GITHUB_TOKEN"' \
  | ssh c1 "CORPUS=/srv/l9-intelligence/corpus WORK=$WORK INGRESS_UNIT=l9-intelligence-ingress RUN='$RUN' bash $WORK/write.sh historical"
```

**Expected:** these exact lines, then a valid `verify-store`, then `active`:

```
PR 1654 rc=3
PR 825 rc=0
PR 1108 rc=0
PR 1240 rc=0
PR 784 rc=0
PR 1059 rc=0
PR 742 rc=3
PR 1643 rc=0
PR 203 rc=3
```

`rc=3` is the documented "nothing admitted or attribution refused" exit
(`src/l9_debt_intelligence/historical/bootstrap.py:309-312`). Then check the receipts:

```bash
ssh c1 "for n in 1654 825 1108 1240 784 1059 742 1643 203; do jq -c --arg n \$n '{pr:\$n,native:.native_events,ba:(.bundle_attribution|{validation,canonical_events,refused})}' $WORK/out/hist-\$n.json; done"
```

Expected receipts (from the dry run):

| PR | native | validation | canonical_events | refused |
|---|---|---|---|---|
| 1654 | 0 | success | 0 | — |
| 825 | 6 | unknown | 1 | — |
| 1108 | 9 | unknown | 0 | — |
| **1240** | 0 | **success** | **1** | — |
| 784 | 3 | unknown | 0 | — |
| 1059 | 3 | failure | 0 | — |
| 742 | 0 | unknown | 0 | — |
| 1643 | 6 | unknown | 0 | — (churn: 7 → 8) |
| 203 | 6 | — | 0 | `the SDK did not name the canonical rule in the base bundle` |

**A7:** any `ABORT` line, an rc other than 0 or 3, or a receipt that differs
from this table. GitHub may have changed a check run since 2026-12-09. Report
the difference as a deviation; do not continue to W4.

### R1 [read] Append-only proof and the store after the write

```bash
ssh c1 "$L verify-store --storage-root /srv/l9-intelligence/corpus"
ssh c1 "head -c $BEFORE_BYTES /srv/l9-intelligence/corpus/ledger/events.jsonl | sha256sum; sha256sum /srv/l9-intelligence/corpus/ledger/events.jsonl"
```

- **Expected:**
  - `"status":"valid"`;
  - `record_count = 56 + accepted(W2) + accepted(W3)`, which is 143 if none
    of the 87 new records was already present;
  - the prefix hash equals `BEFORE_LEDGER_SHA`, which proves the 56 records
    are untouched.
- Record `AFTER_LEDGER_SHA`.
- **A8:** status not `valid`, the prefix hash differs, or the count does not
  add up.

### R2 [read over the corpus] Snapshot, analytics, score preview

This writes only under `$WORK`.

```bash
ssh c1 "$L build-snapshot --storage-root /srv/l9-intelligence/corpus --snapshots-root $WORK/snapshots --output $WORK/out/snapshot.json >/dev/null && SNAP=\$(jq -r .snapshot_path $WORK/out/snapshot.json) && $L verify-snapshot \$SNAP --output $WORK/out/snapshot-verify.json >/dev/null && $L build-analytics \$SNAP --analytics-root $WORK/analysis --output $WORK/out/analysis.json >/dev/null && AN=\$(jq -r .analysis_path $WORK/out/analysis.json) && $L verify-analytics \$AN --output $WORK/out/analysis-verify.json >/dev/null && jq -c '{snapshot_id,record_count,deterministic_output_hash,status}' $WORK/out/snapshot-verify.json && jq -c '{analysis_run_id,deterministic_output_hash,status}' $WORK/out/analysis-verify.json"
scp "$LANE/CORPUS-ENRICHMENT.c1-score.jq" c1:$WORK/score.jq
ssh c1 "AN=\$(jq -r .analysis_path $WORK/out/analysis.json) && jq -c -n --slurpfile rec \$AN/recurrence-report.json --slurpfile eff \$AN/rule-effectiveness.json --slurpfile eat \$AN/effort-atlas.json -f $WORK/score.jq"
```

**Expected:**

- both verify documents `"status":"valid"`;
- the snapshot `record_count` equals R1's count;
- the score preview:

```
{"recurrence":5,"scope_breadth":5,"effort":0,"repair_success":5,"false_positive_safety":5,"repairs_passed":1,"repairs_failed":0,"true_positives":1,"false_positives":0,"total":4.25,"state":"promotion_eligible"}
```

The snapshot id and hashes will differ from the dry run, because the 56
production records are included.

**A9:**

- a verify status that is not `valid`;
- a preview `total` below 4.0;
- any component that differs from the expected values. For example, if any
  of the 56 existing records carries a confirmed false positive or a failed
  repair for this rule, report it; never drop it.

C1's install is core-only, so it cannot run `compile-candidates` with
held-out evaluation (`compilation/regression.py:136`, `:171`). The
authoritative compile and `promotion_eligible_count` come from the publish
workflow. This preview is a read-only restatement of
`compilation/scoring.py:16-71`.

### R3 [read] Package the snapshot on C1, fetch it

```bash
ssh c1 "SNAP=\$(jq -r .snapshot_path $WORK/out/snapshot.json) && sudo -u l9intel tar -czf $WORK/out/snapshot.tar.gz -C \$(dirname \$SNAP) \$(basename \$SNAP) && sha256sum $WORK/out/snapshot.tar.gz && basename \$SNAP"
scp c1:$WORK/out/snapshot.tar.gz "$PREP/snapshot.tar.gz" && shasum -a 256 "$PREP/snapshot.tar.gz"
```

- **Expected:** both digests are equal (`SNAPSHOT_TAR_SHA`).
- The tag is `snapshot-` followed by the first 12 hex characters after `cs_`
  in the snapshot directory name.
- **A10:** the digests differ.

### W4 [write, GitHub] Stage the draft release

This creates a draft and publishes nothing.

```bash
gh release create snapshot-<id12> "$PREP/snapshot.tar.gz" \
  --repo Quantum-L9/l9-ci-debt-intelligence --draft \
  --title "Staged snapshot <snapshot_id>" \
  --notes "Verified on C1 (record_count <n>); staging input for publish-defense-pack (not a pack)."
```

- The workflow input `snapshot_release_tag` (`.github/workflows/publish-defense-pack.yml:5-8`)
  takes `snapshot-<id12>`.
- The workflow downloads the asset `snapshot.tar.gz`, refuses unsafe member
  paths, and runs `verify-snapshot` (`publish-defense-pack.yml:89-133`).
- **Do not dispatch.**

## Report to the operator (send back exactly this)

```
P3 deployed digests: match | mismatch (details)
INPUTS_SHA=<...>  write.sh sha256 on C1=<...> (expected 0f66a15f9d81f90e556d1689edb4160af062915de0db02376bf373f91a3b0441)
record_count before=56  BEFORE_LEDGER_SHA=<...>  BEFORE_BYTES=<...>
W2 receipts: {"accepted":<n>,"duplicate":<n>}
W3 per-PR receipts: <the nine jq lines>
record_count after=<n>  AFTER_LEDGER_SHA=<...>  prefix==BEFORE_LEDGER_SHA: yes|no
snapshot_id=<cs_...>  snapshot hash=<deterministic_output_hash>  status=valid
analysis_run_id=<ar_...>  analysis hash=<...>  status=valid
score preview=<the jq line>  (authoritative compile and promotion_eligible_count: publish workflow, not run)
SNAPSHOT_TAR_SHA=<...>  draft release tag=snapshot-<id12>
deviations: none | <each, with the step and the raw output>
ingress state at end: active
```

Abort report: the condition (A1–A10), the step, the exact command, and its
full output. State whether a write began. Each record is admitted atomically,
the store stays valid, and re-running a write step is idempotent: replays
come back as `duplicate` and `record_count` is unchanged. Do not re-run
without the operator.
