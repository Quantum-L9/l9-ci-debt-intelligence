Brief-SHA256: 682db253262334854dadae45ecad899144e8b49e30a429174b07f3d1684d1e01

# INT-EMIT first pass on real L9-PYTHON-BROAD-EXCEPT evidence (2026-12-09)

Campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE v4, amendment A3. Lane
INT-EMIT-FIRST-PASS (CTO ASSIGN S-EMIT-ASSIGN), builder-2. This is an evidence
lane: no code was changed in any repository.

Authority: operator decision FW-D19. T01 is accepted, and L9-PYTHON-BROAD-EXCEPT
is the first failure class and the INT-EMIT input.

## Outcome

INT-EMIT at Intelligence main `31a8da77` emits **one executable candidate**
for the real evidence:

- Kind `semgrep_reference`, canonical rule `L9-PYTHON-BROAD-EXCEPT`, provider
  rule `l9.baseline.python.broad-except`, profile `l9-baseline`.
- Regression on held-out source passed 3/3.
- It is **not packable**: score 1.7, state `deferred`.
- It carries **no ruleset digest** (`ruleset_digest: null`).

Two findings follow from this, EF-1 and EF-2 below.

| Case | Verdict | Residual (owner) |
|---|---|---|
| K01 | PASS_INDEPENDENT (local corpus) | Hosted corpus readback is BLOCKED on I-READBACK (Ingress host owner) |
| K02 | PASS_INDEPENDENT (local corpus, one bundle) | Multi-scope and effort denominators are not exercised by a single bundle; hosted is BLOCKED on I-READBACK |
| K08 | PASS_INDEPENDENT | — |

## Revisions and environment

| Item | Value |
|---|---|
| Intelligence | `Quantum-L9/l9-ci-debt-intelligence` main `31a8da77e98926837f8e96258891038b92110779` (#126, INT-EMIT) |
| SDK pin (dev extra) and SDK executed | `l9-ci` 2.1.0 at `e6db9e7281e370b50ad0b26fb329b2b4a1b18031` (read from `direct_url.json`; the reference records `executed == pinned`) |
| Semgrep | 1.186.0, in a separate venv on `PATH`. In one environment it is unsatisfiable against the SDK's `jsonschema` pin (T-PROBE row 2) |
| Evidence source | `Quantum-L9/Cognitive.Engine.Graphs` at `7e7911e76e139d6c35d4d5e15c6190502327a753`, via `git archive` |
| Keys | `L9_INTELLIGENCE_PSEUDONYM_KEY` and `L9_INTELLIGENCE_PATH_KEY`: throwaway values generated in-process per run (`secrets.token_hex(32)`), never printed or stored |

## Input finding bundle

| Source | Artifact id | sha256 | L9-PYTHON-BROAD-EXCEPT findings |
|---|---|---|---|
| Core nightly-sink run `47301120016`, CEG job `144932703045` | `15824114727` (from the T-PROBE receipt) | **BLOCKED**, see below | 38 according to T-PROBE; not re-read here |
| Local regeneration at CEG `7e7911e7` (used for this pass) | none: local file | `947d06f7dd059b44795214c7409bbfed7908203ca349d6d7e6b1ed88f8cf0144` | **38** (38 findings in total; coverage `complete`, 199 of 199 files) |

**BLOCKED: hosted artifact identity.**

- This session reads `Quantum-L9/l9-ci-core` over git only. `GET
  actions/runs/47301120016/artifacts` returned HTTP 403 ("not enabled for this
  session").
- Getting artifact bytes needs the repository attached with credentials. That
  is outside the pre-authorized read-only set, so it was raised as a
  CTO-QUESTION.
- The same applies to run `48023458856` at `a4f5df5e`.
- Prerequisite: Core REST read access for this session. Owner: the CTO.

The local bundle stands in for the hosted artifact because T-PROBE showed the
two match. A `l9_ci semgrep run --no-registry-config` at CEG `7e7911e7` gave
38 path:line pairs identical to artifact `15824114727`. I did not re-check
that equality here (no artifact access), so it is cited, not repeated.

Command (exit 0):

```
PATH=<semgrep 1.186.0 venv>/bin:$PATH \
python -m l9_ci semgrep run --language python --no-registry-config \
  --root <scratch>/ceg-7e7911e7 --derive-snapshot \
  --revision 7e7911e76e139d6c35d4d5e15c6190502327a753 --no-dirty \
  --output <scratch>/ceg-bundle.json --format json
```

The bundle is `l9.finding-bundle/v1`. Its snapshot is `revision 7e7911e7…`,
`dirty false`. The first attempt, without `--derive-snapshot`, exited 3:
"snapshot_id is required unless derive_snapshot is enabled". That was a usage
error, not a product defect.

## Commands at Intelligence main `31a8da77`, ingestion → emission → regression

All runs used `.venv/bin/l9-intelligence` with fresh storage roots.

| # | Command | Exit | Result |
|---|---|---|---|
| 1 | `ingest-sdk-finding-bundle --repository Quantum-L9/Cognitive.Engine.Graphs --storage-root work2/store ceg-bundle.json` | 0 | `accepted`, record `cr_aca5bafe…` |
| 2 | `build-snapshot --storage-root work2/store --snapshots-root work2/snapshots` | 0 | 1 record, 1 partition |
| 3 | `build-analytics --analytics-root work2/analysis <snapshot>` | 0 | `observation_count` 38 |
| 4 | `compile-candidates --compilation-root work2/compilation <analysis>` | 0 | `candidate_count` 1, `promotion_eligible_count` 0, `compiled_candidate_count` 0 |
| 5 | `verify-compilation <compilation>` | 0 | `status valid`, `executable_candidate_count` 1, 6 artifacts verified |
| 6 | `assemble-defense-pack --output-root work2/packs --version 0.1.0 --taxonomy-version 1.0.0 --compatibility .l9/default-compatibility.json <compilation>` | 1 | `PublicationGateError: no promotion-eligible executable candidates are available` |

Nothing was signed or published. Step 6 is the packability probe, and its
refusal is the evidence.

An earlier attempt ran with only `L9_INTELLIGENCE_PSEUDONYM_KEY` set. Step 1
exited 2 ("L9_INTELLIGENCE_PATH_KEY must be set"), so steps 2–5 ran on an
empty store and still exited 0: 0 records, 0 candidates. A key that is missing
fails closed at ingestion, as designed. After that, an empty corpus compiles
to an empty, valid compilation. That attempt is discarded; the table above is
the clean re-run.

## What was emitted

`candidates.json` (one candidate):

- `candidate_kind`: `semgrep_reference`;
- `match_contract`:
  - `canonical_rule_id`: `L9-PYTHON-BROAD-EXCEPT`;
  - `event_class`: `static_finding`;
  - `recurrence_fingerprint`: `8da555ff…5cd6`;
- `score` 1.7, with components:
  - recurrence 5.0 (38 occurrences);
  - scope_breadth 1.0 (one distinct scope);
  - effort 0.0;
  - repair_success 0.0;
  - false_positive_safety 0.0;
- `state` `deferred`;
- `action_contract`: diagnose, non-blocking, no automatic fix.

`executability.json`: `status executable`, `reason null`.

`semgrep-references/<candidate>.json` (`l9.semgrep-rule-reference/v1`):

| Field | Value |
|---|---|
| `canonical_rule_id` | `L9-PYTHON-BROAD-EXCEPT` |
| `provider_rule_id` | `l9.baseline.python.broad-except` |
| `ruleset` | `l9-baseline` |
| `ruleset_digest` | `null` |
| `evaluator` | `l9_ci.evaluation.evaluate_source` |
| `sdk.pinned` / `sdk.executed` | 2.1.0 @ `e6db9e72` / 2.1.0 @ `e6db9e72` |
| `provider_versions` | `["1.186.0"]` |
| `pack` | `null` |
| `limitations` | NF24 partial recall (`except Exception as <name>:` not reported); "ruleset digest unavailable: l9_ci exposes no public digest of a packaged ruleset" |

### Verified against l9-ci-sdk at `e6db9e7281e370b50ad0b26fb329b2b4a1b18031`

Method: `git show <sha>:<path>` from a blob-filtered clone.

- `l9_ci/rulesets/semgrep/python/l9-baseline-security.yml:163-183`: rule
  `id: l9.baseline.python.broad-except`, with `metadata.l9.canonical_rule_id:
  L9-PYTHON-BROAD-EXCEPT` and `mode: shadow`. Its patterns are a bare
  `except:` and `except Exception:`. **Canonical id verified.**
- That ruleset file has sha256
  `1d0502d09b0c74c44565effdbcaf41c99b2b64ea975dabc676bca5f20f751867`.
  The installed copy under the lane venv's `site-packages/l9_ci/...` has the
  same sha256.
- `l9_ci/rulesets/semgrep/profiles.yaml:32-38`: `l9-baseline` is a
  **profile**, with `include_registry_ruleset: false` and
  `include_l9_ruleset: true`. It is not a single ruleset file.
- **The ruleset digest is not emitted** (EF-1).

### Regression on held-out source

`regression-results.json`, via `l9_ci.evaluation.evaluate_source` with
semgrep 1.186.0. The manifest's `regression_summary` is 3 passed, 0 failed.

| Fixture | Expected | Observed | Status |
|---|---|---|---|
| `src/held_out/broad_except_positive.py` (`except Exception:`) | match | match | passed |
| `src/held_out/broad_except_negative.py` (`except FileNotFoundError:`) | none | none | passed |
| `src/held_out/decoy.py` (`L9_CANDIDATE_…` marker) | none | none | passed |

Detected on known-bad and silent on known-good: **yes**. The held-out sources
are the reviewed snippets in `compilation/regression.py`, not corpus source.

### Packable?

**No.** Here is the gate chain:

1. `candidate_state` needs a score ≥ 4.0 for `promotion_eligible`
   (`compilation/scoring.py`).
2. The assembler packs only `promotion_eligible` candidates that are
   `executable` (`publication/assembler.py:79-98`).
3. This candidate scores 1.7 and is `deferred`, so step 6 refused.

## Findings

**EF-1 — no ruleset digest on the reference.**

- The lane's required behaviour says a candidate references "an existing
  executable SDK rule (canonical id + ruleset digest)".
- The emitter writes `ruleset_digest: null` with a limitation
  (`compilation/regression.py`, `RULESET_DIGEST_UNAVAILABLE`), because the
  public `l9_ci` API exposes no digest.
- A digest of the packaged rule file is computable. It is the sha256 above,
  and it is identical between the installed package and SDK `e6db9e72`.
- However, `l9-baseline` names a profile, which composes every L9 Python
  ruleset file. So "the ruleset digest" needs a definition: the rule's file,
  or the profile's composed set.

Disposition: CTO-QUESTION (INT-EMIT / SDK-EVAL-API). No fix was made in this
lane.

**EF-2 — packing is unreachable without effectiveness evidence.**

- The score weights are recurrence 0.30, scope breadth 0.20, effort 0.15,
  repair success 0.15 and false-positive safety 0.20.
- When effort, repair success and false-positive ratio are unknown, each
  scores 0.0. No efficacy is fabricated.
- So with full recurrence and scope breadth, the ceiling is
  0.30·5 + 0.20·5 = **2.5**. The promotion threshold is 4.0.
- Therefore, until Outcomes or effectiveness rows exist for the rule, no
  candidate of any kind can be packed. That evidence is the M-phase outcome
  materializer fed by live LSP telemetry, and hosted readback is I-READBACK.
- This is consistent with "never infer efficacy", but it means the loop
  cannot reach a signed pack from CI evidence alone.

Disposition: CTO-QUESTION. Is this the intended ordering, with a pack only
after outcome evidence, or should a reference candidate have a promotion path
that does not need efficacy?

**Observation (producer side, not stored).**

- The locally regenerated bundle's `attributes.semgrep_check_id` embeds the
  scanning host's ruleset path in dotted form
  (`home.user.….venv.lib.python3.12.site-packages.l9_ci.rulesets…`).
  `ABSOLUTE_PATH` does not match the dotted form.
- No file under the store, snapshots, analysis or compilation roots contains
  it: `grep -rl` gave 0 files. So it is not a corpus leak.
- Noted for the SDK owner, because a CI bundle would carry
  `home.runner.work…` the same way.

## Acceptance cases

### K01 — immutable snapshot and derived projection, deterministic

Method: the same bundle and the same throwaway keys, two fresh roots (A and
B), the full pipeline in each, plus two DuckDB projections of A's snapshot.

| Output | Run A | Run B |
|---|---|---|
| snapshot `deterministic_output_hash` | `ebedfdf2…69fc` | `ebedfdf2…69fc` |
| snapshot id | `cs_3007010c…ed32` | equal |
| analytics `deterministic_output_hash` | `04d4d3d2…7206` | `04d4d3d2…7206` |
| compilation `deterministic_output_hash` (and verify) | `25e0f788…2822` | `25e0f788…2822` |

`create-duckdb-projection` was run twice into two databases (exit 0, 0). The
table contents are equal: `corpus_records` 38 rows, `snapshot_metadata` 1 row.
No history was rewritten: re-ingest is `duplicate`, and the record count stays 1.

**Verdict: PASS_INDEPENDENT (local corpus).** "Verified real corpus" on the
hosted ingress is BLOCKED on I-READBACK (Ingress host owner, FW-D12).

### K02 — duplicates, recurrence, effort denominator, unknowns

- **Duplicate.** In run A the same bundle was ingested twice: `accepted`, then
  `duplicate`. The snapshot holds 1 record and analytics 38 observations. Run
  B, ingested once, also has 38. There is no duplicate inflation.
- **Independent counts.** The bundle has 38 L9-PYTHON-BROAD-EXCEPT findings.
  Analytics shows 38 observations. The candidate says "Observed 38 times
  across 1 distinct scopes", and recurrence = min(5, 38/10·5) = 5.0.
- **Unknowns.** There is no effort data, so `effort_minutes unavailable for
  some records` appears as a limitation, and effort, repair success and
  false-positive safety are each 0.0. There is no fabricated efficacy.

**Verdict: PASS_INDEPENDENT (local corpus, one bundle).** Not exercised:

- several scopes (CEG plus EIE's 3 occurrences, artifact `15823528462`, needs
  Core artifact access);
- a non-null effort denominator;
- the hosted corpus (I-READBACK).

### K08 — fingerprint-only is `not_executable` and never packed

Method: run C with the CEG bundle plus
`tests/fixtures/producers/valid-resolver-feedback.json`, ingested with
`ingest-resolver-feedback` (accepted).

The core-gate fixture, `ingest-event … valid-core-gate.json`, was quarantined
by ingestion. That is expected for the fixture and not part of K08.

| Candidate | Kind | Score / state | Executability |
|---|---|---|---|
| broad-except | `semgrep_reference` | 1.7 / deferred | `executable` |
| resolver verification_outcome | `ast_grep` (fingerprint-only) | 1.1 / deferred | `not_executable`: "fingerprint_only: no executable SDK rule backs this candidate (D22); emitted not_executable and never packed" |

`verify-compilation` returned `valid`. No pack was produced.

Known-bad: I copied the compilation under its own directory name and forced
the `not_executable` candidate to `promotion_eligible` with score 5.0. Results:

- `verify-compilation` exited 1: `compiler artifact hash mismatch: candidates`.
- `assemble-defense-pack` exited 1 with the same error.
- No pack directory was created.

A tampered copy under a different directory name is refused earlier:
`compilation directory identity mismatch`.

The packing filter itself is at `publication/assembler.py:79-91`: only rows
whose `status` is `executable` can be packed.

**Verdict: PASS_INDEPENDENT.** A positive control of the filter alone, where a
promotion-eligible `not_executable` candidate sits in a hash-consistent
compilation, cannot be built without forging the manifest. The gate chain
above is the evidence.

## Not done (prohibited or blocked)

- No code change in any repository.
- No signing or publishing of a pack.
- No secrets: only throwaway keys, never printed.
- No C1, no deploy, no workflow dispatch, no write to a PR this swarm did not
  open.
- Core artifact bytes for runs `47301120016` and `48023458856`: BLOCKED
  (access, CTO-QUESTION).
- SDK R2 recall work stays held per FW-D19.
