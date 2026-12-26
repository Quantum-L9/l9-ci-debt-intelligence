# L9-CI-LEARNING-CONSUMPTION-CLOSURE-01

Campaign record, 2026-12-25. Parent: L9-OPERATIONAL-VALUE-REALIZATION-01. One cross-repository coding
agent. It continues
[CI-INTELLIGENCE-LOOP-CONVERGENCE-01](../ci-intelligence-loop-convergence-01/README.md) and does not
replace it. No service, store, schedule, registry or repository was added.

## Result

**The producer half runs unattended. The consumer half was cut in four places, and each now has a fix in an
open pull request.** Nothing in this record is a claim that defects were prevented.

| What was cut | Why | Fix |
|---|---|---|
| No outcome was ever counted in production | The corpus keeps hashes of editor events and the editor deletes its copy, so the counting command had nothing to read | The ingress counts the outcome while it holds the event (#221, ADR-INTEL-036), and the C1 ingest supplies the published packs (`l9-deploy` #233, its ADR 0031) |
| An ordinary hosted session had no pack | The publisher's *public* key was read from the vault, whose login is locked on and off | The key is committed (`Cursor-Governance` #2372) |
| An agent that writes files through the shell saw no finding | The edit-time check ran only after the Edit and Write tools | The same check runs on the files a shell command wrote (`Cursor-Governance` #2372) |
| The operator's page always said "not measured" | It read a folder nothing writes to | It reads the real releases, nightly runs and effectiveness reports (`l9-command-center` #15) |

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
| Outcome counting in production | IMPLEMENTED BUT DISCONNECTED | Rehearsal below. Needs two merges and two dispatches | this repository, `l9-deploy` |
| Retention of delivered events | OPERATOR-DEFERRED | Decision of 2026-12-24 | Founder |
| Pack provisioning in hosted sessions | CONNECTED BUT UNQUALIFIED | Works when the vault login works. See Consumption | `Cursor-Governance` |
| Check on shell-written files | IMPLEMENTED BUT DISCONNECTED | `Cursor-Governance` #2372 | `Cursor-Governance` |
| Vault login of the hosted environment | OPERATIONAL since 2026-12-26 | The operator replaced the secret; the ingress token binds. See Consumption | Founder |
| Verified repair learning | OPERATIONAL, thin | One passed and one unknown repair that name a rule | this repository |
| Live Resolver-to-PR-Repair loop | OPERATOR-DEFERRED | Decision of 2026-12-24 | Founder |
| Second learned rule | COMPLETE, correct no-publication | See Rule growth | `l9-ci-sdk` for new rules |
| Command Center tile | IMPLEMENTED BUT DISCONNECTED | `l9-command-center` #15. It ships with that repository's next release, held as #14 | `l9-command-center` |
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
ingress token bound in this session. No event has been sent from it since: nothing has been shown to send. With
the key committed, a locked login no longer costs a session its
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
| shown | Not counted yet | 11 events were delivered before counting existed. They cannot be recovered |
| resolved | Not counted yet | Its own class. Never prevented, never accepted |
| accepted, false positive, quick fix applied, reverted | Not counted yet | Each needs an explicit act. The false-positive ratio stays null until somebody gives a verdict |
| not evaluated, unknown | Reported as such | Never as zero |

**Rehearsal, not production.** The real script and command line, the real published release, and stand-ins only
for `sudo`, `systemctl` and Ansible: one batch gave 2 outcomes (1 shown, 1 resolved) and 1 refusal
(`not_eligible`). After a restart the same batch gave only duplicates, and the report was byte-identical.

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
| G4 Effectiveness counting, replay, readback | BLOCKED | Proven in rehearsal. Production needs the merges and two dispatches |
| G5 Natural consumption | BLOCKED | Ordinary installation is witnessed. An ordinary finding acted on is not |
| G6 Decision influence | BLOCKED | Needs G4. No agent decision can be attributed to the pack today |
| G7 Verified repair learning | PASS, thin | One verified repair names the rule, and it is in the score |
| G8 Evidence-driven rule growth | PASS | Ranked. Correct no-publication |
| G9 Operator visibility | BLOCKED | Built and checked against live data. Needs the merge and a release |
| G10 Sustained operation | BLOCKED | Producer: two of three scheduled ingests passed and the failure was recovered. Consumer: no cycle yet |
| G11 Value | BLOCKED | Measured. No effect can be shown |

## What only the operator can do

1. **Merge**, in this order: #221 here, `l9-deploy` #233, `Cursor-Governance` #2372,
   `l9-command-center` #15.
2. **Connect C1**: two runs of `corpus-ingest.yml` in `l9-deploy`, each with `dry_run=false`, the new `main`
   commit of this repository as `revision`, and a completed `nightly-run`. The second also sets
   `install=true`. After that every night reports by itself.

After the two runs, G4 is decided by the first nightly `corpus-effectiveness` artifact with an outcome in it, and
G5 and G6 by whether ordinary sessions produce `resolved` outcomes.
