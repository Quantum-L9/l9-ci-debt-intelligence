Brief-SHA256: 3220be17d36924bb5c400ffce84baffbfab391157c2c6cd8b8aa49890e894d83

# INT-LIVE-REPEAT — independent repeat of M01–M06, L11, E02 (2026-12-09)

Campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE v4, amendment A3. Lane
INT-LIVE-REPEAT, builder-2. Evidence only: no code, workflow or pin was changed.
I authored none of the merged work under test (Intelligence #121–#124, LSP
#92/#93/#95).

## Summary

| Case | Verdict | Residual blocker (owner) |
|---|---|---|
| E02 | BLOCKED | No live run carries a finding-bearing or multi-bundle SDK bundle (Resolver / nightly producer); durable readback is I-READBACK (Ingress host owner) |
| M01 | PASS_INDEPENDENT (local) | Hosted corpus→Outcome readback is I-READBACK (Ingress host owner) |
| M02 | PASS_INDEPENDENT | — |
| M03 | PASS_INDEPENDENT (local) | Hosted re-drive is I-READBACK (Ingress host owner) |
| M04 | FAIL | NF-A: ingestion keeps a raw secret at rest (Intelligence ingestion; CTO assigns) |
| M05 | PASS_INDEPENDENT (local, installed wheel) | NF-B observation only (LSP owner) |
| M06 | PASS_INDEPENDENT | — |
| L11 | PASS_INDEPENDENT | — |

No PASS here rests on a 201 or on an author's receipt. "Local" means I
reproduced it myself from main in this session. It does not mean the hosted
ingress: C1 and the hosted ingress were not touched (FW-D12).

## Revisions

| Repository | Revision |
|---|---|
| Quantum-L9/l9-ci-debt-intelligence | main `31a8da77e98926837f8e96258891038b92110779` (#126) |
| Quantum-L9/l9-ci-debt-resolver | main `989def385b1a49e450163bec87627a2c962ea705` (#97) |
| Quantum-L9/l9-ci-debt-lsp | main `a8cd17b` (#99) |

The brief names `l9-ci-lsp`. The LSP repository is `Quantum-L9/l9-ci-debt-lsp`.

Local runs used Python 3.13 (Intelligence) and 3.12/3.13 (LSP) in fresh
virtual environments. Scratch state was kept outside every checkout.

## E02 — listener pin and one event per evidence bundle

**Pin ancestry.** Method: `git merge-base --is-ancestor` in a resolver clone at
depth 300.

- The live pin is `.github/workflows/resolver-feedback-listener.yml` at main
  `31a8da77`: `resolver-feedback.yml@a0c000ca9ca0fdccc8f61e47c4f731915679c8a2`
  (Resolver #88).
- `fbad19417f635fedef7d9901b1d95de06501d2e4` (#85, RES-FEEDBACK) is an ancestor
  of `a0c000ca`, and `a0c000ca` is an ancestor of `989def3` (#97). Both checks
  passed.
- The reusable workflow at `a0c000ca` installs resolver `RESOLVER_REF`
  `0e392ae` (#86). Each run log shows `HEAD is now at 0e392ae`, and #86
  descends from #85.

**Live runs after the pin.** Method: REST
`GET actions/workflows/resolver-feedback-listener.yml/runs` (379 runs in
total). I read the non-skipped runs after #123 (`b2ab3c66`), then
`GET actions/runs/{id}` (`referenced_workflows`) and `GET actions/runs/{id}/logs`.

| Listener run | Listener head | Failed run | Bundles | SDK lookup | Published | Provider |
|---|---|---|---|---|---|---|
| 47450112896 | b2ab3c66 | 47288645832 | 1 | absent `no_analysis_run` | `published=1 failed=0` | 201 |
| 47451744017 | 76cdc5ea | 47421005206 | 1 | present, `finding_count` 0, `merge_commit` | `published=1 failed=0` | 201 |
| 47480227736 | 657f921e | 47480196590 | 1 | absent `analysis_run_incomplete` | `published=1 failed=0` | 201 |
| 47480236450 | 657f921e | 47480196543 | 1 | absent `analysis_run_incomplete` | `published=1 failed=0` | 201 |
| 47480860595 | 657f921e | 47480832151 | 1 | absent `analysis_run_incomplete` | `published=1 failed=0` | 201 |
| 47480868533 | 657f921e | 47480832197 | 1 | absent `analysis_run_incomplete` | `published=1 failed=0` | 201 |

- Every run's `referenced_workflows` is `resolver-feedback.yml@a0c000ca…`.
- Every run counts one event per bundle (`bundles=1`, `published=1`).
- Every listener run since 2026-12-05 05:15Z, through 2026-12-09 00:41Z, is
  `skipped`: there was no failed watched workflow on main.

**Verdict: BLOCKED.** These things hold:

- the pin is correct and a descendant of #85;
- events and bundles match 1:1 on every live run.

These things remain unproven:

- *Exact native finding IDs and locations.* No live bundle has carried one or
  more findings. The only present bundle had 0 findings.
- *One event per bundle when there are two or more bundles.* No live run has
  had more than one bundle.
- *Durable readback of the published events.* This is I-READBACK.

Prerequisites and owners:

- a live failed watched run whose SDK bundle has one or more findings (and
  ideally more than one evidence bundle) — Resolver / nightly producer;
- I-READBACK — Ingress host owner (operator, FW-D12).

A 201 is admission, not readback.

**Repin to Resolver main `989def3` (#97): warranted. Not done in this lane.**

- The reusable-workflow interface is the same at both revisions:
  - `run-id`: required;
  - `repository` and `attempt-number`: optional;
  - two required secrets.
- `989def3` installs `RESOLVER_REF` `858d42f` (#96). That revision includes:
  - #92 subject and run-attempt binding;
  - #94 the failed run's own nightly bundle first;
  - #96 absence-vs-subject correlation fix.
  The `no_analysis_run` and `analysis_run_incomplete` absences in the table are
  what #94 and #97 target.
- FW-D8 exposure:
  - `858d42f` contains #93, whose `FeedbackEmissionPolicy` defaults
    `failure.mechanism` and `code_scanning_ratchet` to off and refuses to emit
    them;
  - `858d42f` predates #95 (`subject_unbound`);
  - the `989def3` workflow sets no emission flag.
  A repin therefore emits no new field before the Intelligence consumer lands.
  Note: an FW-D8 consumer branch, `claude/int-fw-d8-consumer`, had CI running
  at 2026-12-09 00:41Z.

## M01 — corpus→Outcome with OutcomeStore readback

Method: the CLI from main `31a8da77`.

1. LSP telemetry events (`l9.telemetry-event/v1`) are projected with
   `LspTelemetryAdapter`.
2. Each is committed with `l9-intelligence ingest-event --storage-root <corpus>`.
3. Outcomes are materialized with `l9-intelligence materialize-outcomes
   --corpus-root --store-root --pack <assembled pack> <ndjson>`.
4. The store is read back with `l9-intelligence build-effectiveness-report
   --store-root --defense-pack --reports-root`.

The pack is a real `assemble_pack` output:
`pack_c70d3a27…`, version `0.1.0`, rule `L9-PYTHON-BROAD-EXCEPT`. Only pack
construction reuses the suite's `_build_pack` helper. Every event, ingest,
materialization and readback was driven by me through the CLI.

Result:

- Three eligible events were accepted:
  - `diagnostic_shown`;
  - `confirmed_false_positive` (from an explicit `false_positive` disposition);
  - `quick_fix_applied`.
- They gave three `records/outcome_*.json`.
- The report built from them: rc 0, `observation_count` 3, pack id and version
  matching.
- CI on main: Intelligence Phase 7 effectiveness run 47482885772 at `31a8da77`
  succeeded, with `tests/effectiveness/test_outcomes.py` 26 tests and the job
  at 320 passed. Run 47450241526 at `76cdc5ea` also succeeded.
- Local: `pytest tests/effectiveness -q` gave 45 passed (exit 0).

**Verdict: PASS_INDEPENDENT (local).** Live attribution from the hosted corpus
is BLOCKED on I-READBACK (Ingress host owner).

## M02 — dispositions for unattributable events

Method: the same CLI batch as M01, 13 events. Each event was committed to the
corpus first, except where the row says it was not.

| Input | Disposition |
|---|---|
| unknown pack id | `not_eligible` `unknown_pack` |
| pack version 0.2.0 (rollover) | `not_eligible` `pack_version_mismatch` |
| rule not in pack | `not_eligible` `rule_not_in_pack` |
| pack id null | `not_eligible` `missing_pack_id` |
| pack version null | `not_eligible` `missing_pack_version` |
| `latency_bucket` only | `not_eligible` `latency_only` |
| `diagnostic_dismissed` | `not_eligible` `dismissal_not_attributable` |
| disposition `dismissed` | `not_eligible` `disposition_not_false_positive` |
| disposition `false_positive` | accepted, `confirmed_false_positive` |
| event never committed | `not_eligible` `not_in_corpus` |

No `not_eligible` row produced an Outcome. The store held exactly 3 records.

**Verdict: PASS_INDEPENDENT.**

## M03 — crash and re-drive

**Torn record.** Method:

1. Copy the M01 store.
2. Truncate one record to its first 37 bytes.
3. Run `build-effectiveness-report`.
4. Re-drive the same batch with `materialize-outcomes`, twice.

Result:

- The report refused with `EffectivenessVerificationError: outcome record is
  unreadable (torn by an interrupted write; re-drive the event to complete it)`,
  rc 1.
- The first re-drive gave `accepted 1, duplicate 2`. The record was restored
  byte-identical, and the store held 3 records.
- The second re-drive gave `duplicate 3`.

**Crash after the corpus commit and before admission, with concurrent
re-drive.** Method: an empty store, then four concurrent `materialize-outcomes`
processes on the same batch.

Result:

- One process reported `accepted 3`; the other three reported `duplicate 3`.
- The store held 3 records, with the same outcome ids as the serial store.
- The ledger has exactly one `accepted` entry per outcome.
- No `.tmp-*` file was left behind.
- No queue is involved.

**Verdict: PASS_INDEPENDENT (local).** Hosted re-drive is I-READBACK.

## M04 — privacy boundary

**Materializer side (pass).** No Outcome or OutcomeStore file contains:

- the installation id;
- the session id;
- the absolute path;
- the payload.

An Outcome carries scalar fields only.

**Ingestion side (fail).** Method: `ingest-event` with four variants:

- a nested `extra` object holding a fake `ghp_…` token and an email address;
- the fake token inside `limitations`;
- an absolute path as `finding_id`;
- an email address as `installation_id`.

| Variant | Ingest result |
|---|---|
| nested `extra` | rc 3, `quarantined` (`sensitive-key`/`sensitive-value:payload.extra.token`) |
| token in `limitations` | rc 3, `quarantined` |
| absolute path as `finding_id` | rc 3, `quarantined` (`absolute-path:payload.finding_id`) |
| email as `installation_id` | rc 0, `accepted`. The email was not found in any corpus file afterwards (the corpus keeps a content hash) |

None of the quarantined events became an Outcome (`not_in_corpus`).

**NF-A, a defect.** A quarantined event's raw secret is kept at rest:

- `corpus/quarantine/qr_*.json` stores the whole event (`.event`). One record
  holds `.event.payload.extra.token` and `.event.payload.extra.user_email` in
  clear.
- The append-only ledger `corpus/ledger/events.jsonl` copies the event's own
  `limitations` verbatim. A `token=ghp_…` string from the event therefore sits
  in the ledger line of a quarantined event.

Source: `src/l9_debt_intelligence/ingestion/service.py` `_quarantine` writes
both `"event": event` and `"limitations": list(limitations)`.
ADR-INTEL-008 says quarantine "preserves the event hash and limitations". It
does not say quarantine keeps the raw payload. Rewriting the ledger is not
possible.

This is outside INT-OUTCOME's paths and outside this lane's write scope.

**Verdict: FAIL** — the ingestion boundary. Owner: Intelligence ingestion
(CTO assigns the lane).

## M05 — consent gates attributed emission, capabilities match emission

Method:

- Wheel built from LSP main `a8cd17b` with `uv build --wheel`.
- Installed into a fresh venv and run with `python -I` from an empty directory
  outside the checkout.
- Driven through `EffectivenessTelemetry` and `l9-debt-lsp-contracts
  --state-root`.

Steps and results:

1. **Default (no policy).** `telemetry_consent_granted` returned False, and
   there was no state file. `diagnostic_shown` and `diagnostic_dismissed` gave
   0 spooled events.
2. **`telemetry-policy-apply --source policy/org-default.telemetry-policy.json`**
   (`consent: granted`). Consent then read True. `diagnostic_shown` spooled one
   event carrying `rule_pack_id`, `rule_pack_version` and `canonical_rule_id`.
3. **Apply a `not_granted` / `disabled` policy.** Two more emits added 0
   events. `telemetry-deliver` gave `last_delivery_status: delivery_disabled`.
4. **`capabilities`.**
   - `rule_outcomes: false`, and there is no `rule_outcome` emitter in `src/`.
   - These three are true, and each has an emitter in
     `src/l9_debt_lsp/runtime/telemetry_service.py`:
     - `quick_fix_outcomes`;
     - `latency_bucket_events`;
     - `diagnostic_dispositions`.
   - These three are false:
     - `developer_identity_telemetry`;
     - `absolute_path_telemetry`;
     - `source_content_telemetry`.
5. **LSP server under the default**, with an initialize/shutdown/exit handshake
   and an isolated HOME: no state file was written.

LSP local tests:

- Command: `pytest -q tests -k "consent or telemetry or packag or capabilit or
  wheel or schema_root"`. Result: 68 passed, exit 0.
- The first run failed in `test_installed_wheel.py` with `No module named pip`.
  That is an environment defect: my uv venv had no pip, while Repo.mk's
  `python -m venv` setup does. After seeding pip the test passed. The test was
  not changed.

**Verdict: PASS_INDEPENDENT (local, installed wheel).**

LSP CI run ids: NOT_RUN. This session has no REST access to
`l9-ci-debt-lsp`. Attaching it with push credentials would widen the lane.

**NF-B, an observation.** Under default `not_granted`, the read-only CLI
command `l9-debt-lsp-contracts telemetry-health` builds a `TelemetryService`.
That service writes:

- `telemetry/installation-id.json`, a persistent pseudonym;
- `telemetry-policy.json`;
- `delivery-state.json`.

Nothing is spooled or sent. However, `telemetry_consent_granted`'s docstring
says a CLI run under the default "leaves no telemetry footprint on disk".
Owner: LSP.

## M06 — idempotent, refuses unattributable

Method: replay the full M01/M02 batch through the CLI. Then commit a historical
resolution envelope (another producer) and materialize it, together with a
document of unknown schema.

Result:

- The replay gave `accepted 0, duplicate 3, not_eligible 10`. The same 3 record
  files remained, and every `not_eligible` reason was identical to the first
  pass.
- The historical envelope gave `producer_not_attributable`. The
  unknown-schema document gave `unsupported_document`. Neither produced an
  Outcome.

**Verdict: PASS_INDEPENDENT.**

## L11 — installed LSP wheel runs outside the checkout

Method: the same installed wheel, with cwd an empty directory and `python -I`.

Result:

- `schema_root()` resolves to
  `<venv>/lib/python3.13/site-packages/l9_debt_lsp/schemas/lsp`, which holds
  28 schemas.
- `l9-debt-lsp-contracts` subcommands `capabilities`, `telemetry-policy-show`,
  `telemetry-health` and `active-pack` each returned rc 0 with schema-valid
  JSON.
- `l9-debt-lsp` over stdio:
  - `initialize` returned `serverInfo {"name": "l9-ci-debt-lsp", "version":
    "1.0.0"}`;
  - `shutdown` returned `result: null`;
  - `exit` ended the process with rc 0;
  - stderr was empty.

**Verdict: PASS_INDEPENDENT.**

## Not done (prohibited or out of lane)

No C1, no hosted ingress, no workflow dispatch or re-run, no repin, and no
write to any PR this swarm did not open.
