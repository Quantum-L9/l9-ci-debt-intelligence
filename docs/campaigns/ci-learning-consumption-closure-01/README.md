# L9-CI-LEARNING-CONSUMPTION-CLOSURE-01

Campaign record, 2026-12-25, updated 2026-12-28. Parent: L9-OPERATIONAL-VALUE-REALIZATION-01. One cross-repository coding
agent. It continues
[CI-INTELLIGENCE-LOOP-CONVERGENCE-01](../ci-intelligence-loop-convergence-01/README.md) and does not
replace it. No service, store, schedule, registry or repository was added.

## Result

**The producer half runs unattended. The consumer half was cut in four places; all four fixes are merged, and C1
counts outcomes since 2026-12-26.** The first counted night showed that the count itself was wrong at its source:
see [First counted night](#first-counted-night). Nothing in this record is a claim that defects were prevented.

| What was cut | Why | Fix |
|---|---|---|
| No outcome was ever counted in production | The corpus keeps hashes of editor events and the editor deletes its copy, so the counting command had nothing to read | The ingress counts the outcome while it holds the event (#221, ADR-INTEL-036), and the C1 ingest supplies the published packs (`l9-deploy` #233, its ADR 0031) |
| An ordinary hosted session had no pack | The publisher's *public* key was read from the vault, whose login is locked on and off | The key is committed (`Cursor-Governance` #2372) |
| An agent that writes files through the shell saw no finding | The edit-time check ran only after the Edit and Write tools | The same check runs on the files a shell command wrote (`Cursor-Governance` #2372) |
| The operator's page always said "not measured" | It read a folder nothing writes to | It reads the real releases, nightly runs and effectiveness reports (`l9-command-center` #15) |

Extended 2026-12-29: [pull-request failure harvest, record-only week](PR-FAILURE-HARVEST-2026-12-29.md).

## Standing decisions kept

- "Report event retention as still missing; don't build a store." **Event retention is still missing.** What
  is stored is the existing scalar outcome record, not the event.
- No blocking pack step in `make pr`. No live Resolver-to-PR-Repair loop. Claude Code only.
- No threshold, weight, evaluator or promotion rule changed.

## Execution register

| Item | Disposition | Evidence | Owner |
|---|---|---|---|
| Nightly scan, feedback, corpus ingest, publication check | OPERATIONAL | Scheduled ingest 51319268662 (12-23) and 51776758086 (12-25); scheduled publication checks 51335348223, 51587597404, 51787034176 | `l9-ci-core`, `l9-deploy`, this repository |
| C1 rebuild recovery | OPERATIONAL | The scheduled run of 12-24, 51573997865, failed because C1 had been rebuilt; install and restore the same day, 51618166925 and 51618458317; the next scheduled run passed | `l9-deploy` ADR 0025 |
| Reuse and deduplication | OPERATIONAL | 51776758086: 21 bundles accepted, 7 duplicates, 456 to 477 records, store valid | this repository |
| Signed pack publication | OPERATIONAL | `defense-v0.1.0-exp.1`, one rule, experimental channel. It is the only pack published | this repository |
| Outcome counting in production | OPERATIONAL | Connected by runs 51871682680 and 51871898514; first scheduled night 51940179328 | this repository, `l9-deploy` |
| What the language server reports as shown and resolved | OPERATIONAL since 2026-12-26 | `l9-ci-debt-lsp` 1.5.0 (#152), `Cursor-Governance` #2382; pinned by #2393 at 23:15Z. See Nights since | `l9-ci-debt-lsp` |
| Retention of delivered events | OPERATOR-DEFERRED | Decision of 2026-12-24 | Founder |
| Pack provisioning in hosted sessions | CONNECTED BUT UNQUALIFIED | Works when the vault login works. See Consumption | `Cursor-Governance` |
| Check on shell-written files | OPERATIONAL since 2026-12-26 | `Cursor-Governance` #2372 | `Cursor-Governance` |
| Vault login of the hosted environment | OPERATIONAL since 2026-12-26 | The operator replaced the secret; the ingress token binds. See Consumption | Founder |
| Verified repair learning | OPERATIONAL, thin | One passed and one unknown repair that name a rule | this repository |
| Live Resolver-to-PR-Repair loop | OPERATOR-DEFERRED | Decision of 2026-12-24 | Founder |
| Second learned rule | COMPLETE, correct no-publication | See Rule growth | `l9-ci-sdk` for new rules |
| Command Center tile | OPERATIONAL | `l9-command-center` #15, live since release 0.3.4 (deploy 51895241114). Its daily view reads the pack, the nightly run and the report | `l9-command-center` |
| Host and service telemetry | IN FLIGHT, EXISTING OWNER | L9-TELEMETRY-CONSUMPTION-01. Not touched here | that campaign |
| Cursor and local terminal consumption | OPERATOR-DEFERRED | Decision of 2026-12-24 | Founder |

## Consumption

One signed release, followed from CI failure to agent:

| Step | Evidence |
|---|---|
| CI failures recorded | 477 corpus records on 2026-12-25 |
| Rule qualified | `L9-PYTHON-BROAD-EXCEPT` scores 4.25; the minimum is 4.0 |
| Release signed and published | `defense-v0.1.0-exp.1`, 2026-12-23T00:57:25Z, archive sha256 `39d21132…` |
| Installed by an ordinary session start | This campaign's own hosted session, by the unchanged governance clone, at 2026-12-25T23:20:05Z: `pack_79bd41ab…` active |
| Shown to agents | 11 editor events in the corpus by 2026-12-25: 3, 8, 9 and 11 in successive snapshots |
| Acted on | **Unknown.** The event says a warning was shown. No outcome is counted yet |

**The vault login.** The same session had no pack for its first half hour. The login answered "temporarily
locked", once "Invalid credentials", then worked at 23:20:05Z, and was locked again by 23:21Z. So the stored
credential is valid at least some of the time, and something keeps failing against the same identity. Which
client does that is not known from here. The operator then replaced the secret, and at 2026-12-26T00:22Z the
ingress token bound in this session. Delivery from it answered 201 at 13:06Z. With the key committed, a locked login no longer costs a session its
pack. It still stops event delivery, because the ingress token is a real secret; undelivered events stay in
the session's spool and are lost when the machine is reclaimed.

**What the pack adds over the baseline.** Nothing in detection. The SDK's baseline already contains this rule,
so an agent without the pack gets the same warning. The pack adds attribution: which signed release the warning
came from, and that its outcome can be counted.

**Overhead.** About 5 s for an edited Python file and 0.1 s for a command that writes nothing. The first
includes the other edit-time checks. Three files at once take about 10 s.

## Outcome classes

Kept apart (ADR-INTEL-035):

| Class | Production count | Note |
|---|---|---|
| shown | 332 | The first 327 are overstated: see First counted night. The 11 events before counting existed cannot be recovered |
| resolved | 1 | Since 1.5.0. Its own class. Never prevented, never accepted |
| accepted, false positive, quick fix applied, reverted | 0 | Each needs an explicit act. The false-positive ratio stays null until somebody gives a verdict |
| not evaluated, unknown | Reported as such | Never as zero |

**Rehearsal, not production.** The real script and command line, the real published release, and stand-ins only
for `sudo`, `systemctl` and Ansible: one batch gave 2 outcomes (1 shown, 1 resolved) and 1 refusal
(`not_eligible`). After a restart the same batch gave only duplicates, and the report was byte-identical.

## First counted night

Scheduled run 51940179328, 2026-12-26T11:19Z: 653 to 668 records, store valid, and for `defense-v0.1.0-exp.1`
**163 shown, 0 resolved**. The report's recommendation is `retain`. **Do not read that as 163 warnings an agent
saw, or as evidence that the pack works.** The server that sends the events was wrong in two ways:

- It counted every finding in a file again at every check. It also counted old findings that a hosted agent is
  never shown, because the agent sees only findings on the lines it changed.
- It could not report a correction from a hosted session. Each check starts a new server, which remembers no
  earlier one.

Reproduced on the released 1.4.0 with the published pack, one warning added and then fixed over five checks:
12 shown, 0 resolved. With `l9-ci-debt-lsp` #152 and `Cursor-Governance` #2382: 1 shown, 1 resolved. The 163 stay
as stored; each event names its `lsp_version`, and the corpus keeps only its hash, so they cannot be corrected.

One test event reached the corpus by mistake while this was diagnosed (2026-12-26T13:06Z, a `diagnostic_dismissed`
that names no pack). It cannot become an outcome.

## Nights since

| Scheduled run | Shown, total | Resolved, total | What the night added |
|---|---|---|---|
| 51940179328, 12-26 | 163 | 0 | 1.4.0 only |
| 52100723392, 12-27 | 327 | 0 | +164. 1.5.0 was pinned halfway through |
| 52284004945, 12-28 | 332 | 1 | +5 shown, **+1 resolved**, the first one |

Read the drop with care. Far fewer events of any kind arrived that day (13 new records before the nightly
bundles, against 186 the day before), so less work explains part of it, and the report cannot say which version sent
an event. The one resolved finding says that a warning was shown and then gone. It does not say why, or in which
session: the event carries neither.

## Rule growth

Ranked from the snapshot of 2026-12-25 (findings / source events / repositories):

| Class | Evidence | Why it is not published |
|---|---|---|
| `L9-PYTHON-BROAD-EXCEPT` | 5679 / 217 / 25 | Published |
| tainted environment arguments to a subprocess | 89 / 57 / 5 | A community rule. No L9 rule, no verified fix. Would score about 3.80 |
| TypeScript prototype pollution | 28 / 9 / 1 | One repository, no verified fix |
| credential disclosure in a logger call | 28 / 14 / 1 | One repository, no verified fix |
| the other seven classes | 16 findings or fewer | One repository each |

No second pack is the correct result. The nearest candidate needs an L9-authored rule in `l9-ci-sdk` and one
verified fix. Effort is 0 for every class because no producer supplies it.

## Verified repair learning

From evidence that already exists: 11 historical repairs with an outcome (3 passed, 3 failed, 5 unknown) that name
no rule, and two that name the published rule (1 passed, 1 unknown). The Resolver's 173 verification outcomes are
all `unknown` and name no rule, so they teach the scorer nothing. None was inferred.

## Value

[Measured on 2026-12-25](../../evidence/INT-PREVENTION-MEASURE-2026-12-25.md): **no difference can be shown.** New
broad handlers arrive as often after the pack as before it. What was delivered is a working supply line, not a
measured reduction.

## Gates

| Gate | State | Basis |
|---|---|---|
| G1 Producer continuity | PASS | Scheduled runs above, and the recovery of 12-24 |
| G2 Reuse and deduplication | PASS | 7 duplicates refused on 12-25. No second store |
| G3 Event retention | DEFERRED | Founder decision. No store was built |
| G4 Effectiveness counting, replay, readback | PASS | Production counts shown and resolved apart, stores them and reads them back every night. The total keeps the 327 overstated ones |
| G5 Natural consumption | BLOCKED | Installation, exposure and one correction are witnessed. One event of unknown session is not a pattern |
| G6 Decision influence | BLOCKED | A correction does not say what caused it. No agent decision can be attributed to the pack today |
| G7 Verified repair learning | PASS, thin | One verified repair names the rule, and it is in the score |
| G8 Evidence-driven rule growth | PASS | Ranked. Correct no-publication |
| G9 Operator visibility | PASS | Live in Command Center 0.3.4, read back on 2026-12-26 |
| G10 Sustained operation | BLOCKED | Producer: two of three scheduled ingests passed and the failure was recovered. Since then every scheduled ingest passed. Consumer: three nights, one of them on corrected events |
| G11 Value | BLOCKED | Measured. No effect can be shown |

## What only the operator can do

Nothing is open. The rest needs time: G5 and G6 need more ordinary corrections, G10 more nights on corrected events,
G11 a measurable effect.
