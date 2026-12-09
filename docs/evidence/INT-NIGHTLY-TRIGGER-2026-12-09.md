Brief-SHA256: 8f3c1f5e6a2420cceaf4590dfb70d6bb09bf855f7fe5453311a5814e1c79c00e

# INT-NIGHTLY-TRIGGER — who turns a failed Core nightly-sink run into Resolver feedback

Lane INT-NIGHTLY-TRIGGER (builder-3, read-only discovery), campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE
v4 amendment A3, ledger CI-CONSTELLATION-V4-A3-INTELLIGENCE. Evidence only. Nothing was dispatched,
no workflow was changed and no secret value was read.

## Answer

**No trigger path exists today.** No workflow in Core, Resolver, Intelligence, SDK or the `.github` org
repository observes a failed `Nightly findings sink (Core)` run and calls
`Quantum-L9/l9-ci-debt-resolver/.github/workflows/resolver-feedback.yml`. The reusable workflow already
expects such a caller (see F2), but none exists.

**Recommendation:** option (a), a dedicated `workflow_run` listener in `l9-ci-core` owned by CTO-CORE.

- **D19.** It is a new file that no consumer reads, so it satisfies D19 *provided* it is outside the org
  ruleset's required-workflow set. The 2026-12-09 relay below discharges that condition: ruleset 21895545
  requires only `org-ci.yml`.
- **Token.** It is the only option that works with the Resolver workflow as merged and needs no new token.
  That holds *provided* (b)(i) stays UNVERIFIED, meaning no one has shown that a Resolver token can read a
  public Core run's logs and artifacts. It also holds only *if* Core can see `L9_FEEDBACK_*`, which is still
  UNKNOWN.

The counterexample against (b) and (c) is under "Recommendation".

## Revisions read

| Repository | Revision | How |
|---|---|---|
| Quantum-L9/l9-ci-core | `39b03bac9ef68d618989fc142424f0d860e30d38` (main) | anonymous shallow clone |
| Quantum-L9/l9-ci-debt-resolver | `989def385b1a49e450163bec87627a2c962ea705` (main, #97) | anonymous shallow clone |
| Quantum-L9/l9-ci-debt-intelligence | `31a8da77e98926837f8e96258891038b92110779` (main) | attached clone + REST |
| Quantum-L9/l9-ci-sdk | `342f80b547eb228b394cb70464d34ac0897ec2bc` (main) | anonymous shallow clone |
| Quantum-L9/.github | `4054cd829a6cb138561c35ae3002eb6422623573` (main) | anonymous shallow clone |
| Quantum-L9/Cursor-Governance pack | `d999f5b5` | campaign `docs/campaigns/12-03-26/ci-constellation-operational-convergence-v4/` |

Coding-agent projection: `l9.projection/coding-agent-execution@1`, ADMITTED_AND_CURRENT, bundle `@acbd296b0714`,
source `.github@ec3f5c67`. L9-OWNER-001 (one authoritative owner per concept) decides option (c) in the option table.

## Findings

### F1 — No caller of `resolver-feedback.yml` for a Core run (question 1)

| Repository | What exists | Sees Core nightly failures? |
|---|---|---|
| l9-ci-core | No `workflow_run` trigger in any `.github/workflows/*.yml`, and no reference to `resolver-feedback`, `L9_FEEDBACK_TOKEN` or `l9-ci-debt-resolver` workflows. (`release-runner.yml:15` holds no `workflow_run`. It only matched an earlier search for the word `workflows`.) | No |
| l9-ci-debt-resolver | `resolver-feedback.yml` is `on: workflow_call` only (line 19). `phase-5-intelligence-feedback.yml` runs on `pull_request`/`push` and validates schemas. It does not publish. `docs/templates/resolver-feedback-listener.yml` is a copy-me template that lists `"L9 Nightly"` but is not installed anywhere. | No |
| l9-ci-debt-intelligence | `.github/workflows/resolver-feedback-listener.yml@31a8da77` listens to `workflow_run` on 12 workflow names. The nightly name is `"Deep nightly"`, which is Intelligence's own `deep-plan.yml:18`. It pins `resolver-feedback.yml@a0c000ca`, behind main `989def38`. | No. `workflow_run` fires only for workflows in its own repository. |
| l9-ci-sdk | No `workflow_run`, no `resolver-feedback` reference in `.github/`. | No |
| .github (org) | No `resolver-feedback` reference. `registration-e2e.yml` mentions "nightly" only in a comment (line 9). | No |

Intelligence listener runs (REST, `actions/workflows/resolver-feedback-listener.yml/runs`): `total_count` 379.
The 100 most recent include only 6 non-skipped runs, all `success`: 47480868533, 47480860595, 47480236450,
47480227736, 47451744017 and 47450112896 (2026-12-04T23:52Z to 2026-12-05T04:51Z). The newest runs
48165024588, 48164849513, 48164825336, 48164784876 and 48164732851 (2026-12-08T21:23–21:25Z) are `skipped`.
Every one is an Intelligence `workflow_run` event, so none is a Core nightly.

Core nightly-sink runs: run 47301120016 is recorded in the pack
(`evidence/RES-ACQ-WITNESS-BRIEFS-2026-12-08.md:152`): `path .github/workflows/nightly-sink.yml`,
`event schedule`, `run_attempt 1`, `conclusion failure`, `head_sha e59d14cb`. I did not re-read it. The **latest
Core run ids are UNKNOWN from this session**. REST on `l9-ci-core` returned HTTP 403 ("not enabled for this
session"), because Core is not attached. Attaching it needs `access: push`, which is outside this lane's
repository set (see the CTO-QUESTION in the receipt).

### F2 — The Resolver workflow was built for a caller in the failed run's repository

- `resolver-feedback.yml:1-4`: "Called by a `workflow_run` listener in the repository whose CI failed, so the
  ambient token can read that repository's job logs (`actions: read`)."
- Acquisition uses `GITHUB_TOKEN: ${{ github.token }}` (line 81). The SDK lookup uses
  `GH_TOKEN: ${{ github.token }}` (line 127). There is no token input. Only `repository` (line 25) can point it
  at another repository.
- The step-1 lookup matches jobs named `Nightly <owner/name>` (lines 208, 217). That is Core's matrix job
  `name: Nightly ${{ matrix.repository }}` (`nightly-sink.yml:68`). So a Core nightly-sink run is the case this
  code is meant for. Since #97 (`989def38`) each located bundle is bound to its own subject repository.
- Required secrets: `L9_FEEDBACK_TOKEN` and `L9_FEEDBACK_PSEUDONYM_KEY` (lines 35-38, 530, 591). The
  pseudonym key must be the same in every caller ("stable across all events", line 16).

### F3 — Core nightly-sink facts that bound any listener

`nightly-sink.yml` is generated from `central-semgrep.yml` by `tools/nightly_sink.py render` (lines 1-4).
It runs on `schedule: "47 8 * * *"` and `workflow_dispatch` (lines 28-36), and it is limited to
`github.repository == 'Quantum-L9/l9-ci-core'`. It fails by design when an open Semgrep or dependency count
rises, or when an audit is incomplete (header lines 21-23). So a failure is usually a finding signal, not an
infrastructure fault. Core already holds `L9_GITHUB_READ_TOKEN` and `L9_NIGHTLY_APP_PRIVATE_KEY` (names only,
lines 62, 2459). Whether Core can see `L9_FEEDBACK_*` is UNKNOWN: org secrets cannot be listed from here.
Intelligence's listener reached the ingress with them (run 47451744017 at `76cdc5ea`, HTTP 201 per
`evidence/RECONCILE-2026-12-05.md:119` and `campaign.json:199`), so they exist in at least one repository.

### F4 — Core guards that a new Core workflow would meet

`tests/workflows/test_signal_law_conformance.py` / `tools/signal_law.py` scan every `.github/workflows/*.yml`.
`tests/workflows/test_caller_profile_event_compatibility.py:113` globs `.github/workflows/*.yml`.
`tools/pr_class.py:93-94` classifies workflow paths. These are Core-internal checks, not consumer facades.

## Options (question 2)

| | (a) Listener in l9-ci-core | (b) Scheduled poller in l9-ci-debt-resolver | (c) Poller/listener in l9-ci-debt-intelligence |
|---|---|---|---|
| Owner | CTO-CORE | CTO-RESOLVER | CTO-INTELLIGENCE |
| Trigger | `workflow_run: workflows: ["Nightly findings sink (Core)"], types: [completed]`, `if: conclusion == 'failure'` | `schedule` (after 08:47 UTC plus sink duration) + `workflow_dispatch`; lists Core runs `?status=failure` and calls the local reusable workflow with `repository: Quantum-L9/l9-ci-core` | Same as (b) in another repository. A `workflow_run` listener cannot see Core. |
| Token scope | Ambient `github.token` with `actions: read` on Core itself, exactly as F2 assumes. No new token. | Cross-repository `actions: read` on Core runs, job logs and artifact zips. `resolver-feedback.yml` uses only `github.token` (F2), so this needs either (i) a Resolver installation token reading a public repository's logs and artifacts, **UNVERIFIED** and needing a witness run, or (ii) a new token input to `resolver-feedback.yml`, which is a contract change to a reusable workflow. | Same as (b), plus the same pin drift the existing listener has (`a0c000ca` vs `989def38`). |
| Secrets (names) | `L9_FEEDBACK_TOKEN`, `L9_FEEDBACK_PSEUDONYM_KEY` reachable by Core via `secrets: inherit` (availability UNKNOWN) | Same two in Resolver, plus a read token if (ii) is chosen (e.g. `L9_GITHUB_READ_TOKEN`, availability in Resolver UNKNOWN) | Same two (present: listener run 47451744017), plus a cross-repo read token |
| D18 (one writer) | New path `.github/workflows/<name>.yml` in Core, which no open order claims. Does not touch D21's reserved files or the generated `nightly-sink.yml`. | Writes a new Resolver workflow. Variant (ii) also writes `resolver-feedback.yml`, which RES-SINK-LOOKUP may write (FW-D9 note). That is a shared write surface and needs sequencing. | New Intelligence workflow; no overlap. |
| D19 (Core no-ripple) | A new standalone workflow is not called, required or pinned by any consumer. No consumer check, input, facade or pin changes. **Compatible**, provided it stays outside `central-semgrep.yml` / `nightly-sink.yml` and the org ruleset's required-workflow set. Core's own tests (F4) must stay green. | No Core change. | No Core change. |
| Blast radius | One Core workflow that runs only after a failed nightly. Worst case is a failed listener run in Core's Actions tab, with no consumer effect. A Core merge is fleet production (D19 text), so the PR rides Core's normal gate. | Resolver-only, but it polls: latency up to one schedule period, a cursor or lookback window, and re-runs (`run_attempt` > 1) can be missed. Same-fingerprint duplicates collapse at the ingress (`event_id` from fingerprint). | Intelligence becomes the producer of the feedback it consumes. That puts two owners on feedback production, against L9-OWNER-001 (Resolver owns it). |
| Acceptance cases it can close | E01, E02 (RES-FEEDBACK) and E09, E10 (RES-KNOWLEDGE) on a real Core nightly failure with at least one finding. That is the "no bundle with >=1 finding has reached feedback" blocker in `FRONTIER.md:10`. T04 (ADV-DIGEST) is not closed: it reads successful runs. | Same set once the token question is resolved. Until then, none. | Same set once the token question is resolved, with the ownership defect. |

Rejected fourth shape: a final `if: failure()` job inside `nightly-sink.yml`. That file is generated from
`central-semgrep.yml`, which consumers run. Changing the generator touches a consumer facade, so it breaks D19.

## Recommendation (question 3)

Use **(a)**. It meets D19 only while it stays outside the ruleset's required-workflow set (discharged
below). It is the no-new-token option only while (b)(i) stays UNVERIFIED and if Core can see
`L9_FEEDBACK_*` (UNKNOWN). CTO-CORE adds one new Core workflow, a `workflow_run` listener on
`"Nightly findings sink (Core)"` with `conclusion == 'failure'`. It calls
`resolver-feedback.yml@<Resolver main merge SHA, currently 989def38>` with `run-id` and
`attempt-number: ${{ github.event.workflow_run.run_attempt }}`, `permissions: contents: read, actions: read`,
and the two `L9_FEEDBACK_*` secrets. Before merge, verify that Core can see those secrets. The pseudonym
key must be the same value Intelligence uses.

### Counterexample (why not b or c)

Take run 47301120016, a Core `schedule` run with `conclusion failure`, attempt 1. Under (b), the Resolver
poller calls `resolver-feedback.yml` with `repository: Quantum-L9/l9-ci-core`. Acquisition then downloads
Core's job logs with `${{ github.token }}` (line 81), which is Resolver's installation token. That token is
scoped to Resolver. If GitHub refuses it for another repository's log or artifact download, acquisition ends
`usable=false` and no event is published. The run looks green and says nothing. That is the failure F1
describes, moved one level down. *If* GitHub refuses the token, and that refusal is UNVERIFIED, the fix
requires a token input on the reusable workflow. That is a contract change to every caller's interface. The Core listener (a) never meets this case, because its
token belongs to the repository whose run failed. (c) meets the same case, and also gives feedback
production a second owner.

Counter-counterexample (the risk in a): if org ruleset 21895545 or a Core test treats any new
`.github/workflows/*.yml` as a required or consumer-facing workflow, (a) changes what consumers run and
D19 stops it. I found no such rule in the files read (F4). I could not read the ruleset from this session.
The 2026-12-09 relay below reports that it requires only `org-ci.yml`, which rules this case out at the
ruleset level. Core's own workflow tests (F4) remain CTO-CORE's to keep green.

## 2026-12-09 — CTO-CORE relay via master, read-only

This evidence was attributed "CTO-CORE relay via master, 2026-12-09, read-only". This session did not read
it itself.

- **Core nightly-sink runs.** Each is a `schedule` run, attempt 1, `conclusion failure`:
  - 48023458856 @`a4f5df5e` (2026-12-08)
  - 47784106605 (2026-12-07)
  - 47629907112 (2026-12-06)
  - 47501114299 (2026-12-05)
  - 47301120016 @`e59d14cb` (2026-12-04)

  None of them reached resolver feedback (F1).
- **Ruleset 21895545** requires only `org-ci.yml`. A new standalone Core workflow is therefore outside its
  required set, which discharges the ruleset half of (a)'s D19 condition.
- **`L9_FEEDBACK_TOKEN` / `L9_FEEDBACK_PSEUDONYM_KEY` visibility in Core:** still UNKNOWN. The proxy
  returned 403 on the secrets endpoints.
- **Decision:** the master adopted option (a), with CTO-CORE as single writer (2026-12-09 00:54Z).

## Not run

- Live REST read of the latest Core nightly-sink runs: UNKNOWN (HTTP 403, Core not attached).
- Org and repository secret visibility for `L9_FEEDBACK_*` in Core and Resolver: UNKNOWN.
- Whether a Resolver `GITHUB_TOKEN` can download a public Core run's job logs and artifacts: UNVERIFIED.
  It needs a witness run, which this lane is prohibited from dispatching.
