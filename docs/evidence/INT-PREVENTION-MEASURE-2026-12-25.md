# INT-PREVENTION-MEASURE: second measurement for `L9-PYTHON-BROAD-EXCEPT` (2026-12-25)

Follows the [first measurement](INT-PREVENTION-MEASURE-2026-12-23.md) and spec
[`INT-PREVENTION-MEASURE`](../specs/INT-PREVENTION-MEASURE.md). Campaign:
[L9-CI-LEARNING-CONSUMPTION-CLOSURE-01](../campaigns/ci-learning-consumption-closure-01/README.md).

## Result

**No difference can be shown.** Across 21 repositories, merged changes add new broad handlers as often after
the pack was published as before it.

| 21 repositories, syntax-tree count | Before | After |
|---|---|---|
| Window (UTC) | 2026-12-09 00:57:25 to 2026-12-23 00:57:25 | 2026-12-23 00:57:25 to 2026-12-25 22:19:24 |
| Merged changes | 1583 | 269 |
| Changes that touch Python | 969 | 188 |
| Changes that add broad handlers on balance | 79 (8.2%) | 14 (7.4%) |
| Broad handlers those changes add | 154 | 36 |
| Per 100 changes that touch Python | 15.9 | 19.1 |

Fisher's exact test on the share of changes: p = 0.88, two-sided. One change after the publication adds 13 of the
36, so the handler count says less than the share of changes does.

| Six loop repositories, the first measurement's scan | After |
|---|---|
| Merged changes, all evaluated | 36 |
| New occurrences, upper bound (the SDK's `new` count) | 0 |
| New occurrences, lower bound (net increase) | 0 |

This zero is not evidence of prevention. In the same six repositories the syntax-tree count finds one such change
in the 108 Python changes before publication, so zero in the 22 after it is what one would expect without any
pack.

## Why no effect should be expected yet

- **Exposure is unknown and probably low.** No merged change records whether its session had the pack. This
  campaign found an ordinary hosted session without it, because a vault login was refused.
- **Files written through the shell were never checked.** The edit-time check ran only after the Edit and Write
  tools. How many of the 188 changes were written that way is not recorded.
- **The rule was already in the SDK's baseline.** The pack changes where the warning is attributed, not whether an
  agent gets one. A before-and-after comparison around its publication would show little even with full exposure.
- **The rule is advisory.** Nothing stops a broad handler, and some are deliberate boundaries.

## What would show an effect

Outcomes counted at the ingress (ADR-INTEL-036): of the findings shown by the pack, how many were resolved in the
session. That needs no before-window, and it names the release. It starts when C1 is connected.

## Method

- **Changes:** every first-parent commit of the default branch, by committer time, against its first parent.
- **Syntax-tree count:** for each changed `.py` file, `except:`, `except Exception` and `except BaseException`
  handlers after the change minus before it, renames counted as remove and add, summed per change. All files
  parsed. It counts more than the rule does: a re-raise counts, and so does a suppressed line.
- **Scan:** `l9-ci-sdk@2.5.0`, `semgrep@1.188.0` and the finding policy of the first measurement
  (`sha256:be401bbc…`), one scan per change with its first parent as the baseline. No scan failed. The six
  repositories: `l9-ci-sdk`, `l9-ci-debt-intelligence`, `l9-ci-debt-lsp`, `l9-ci-debt-resolver`, `l9-harness` (no
  change after publication) and `l9-assurance`. The before-window was not scanned again.
- **Not covered:** `l9-observability-core` and `l9-pr-repair`, which the first measurement had, were not attached to
  this session.
- **Not kept:** no pseudonym key, bundle or observation was stored. The production corpus was not used.

## Limits

- Association only, and the windows differ: 14 days against under 3.
- Work, people and tools changed in the period and are not controlled for.
