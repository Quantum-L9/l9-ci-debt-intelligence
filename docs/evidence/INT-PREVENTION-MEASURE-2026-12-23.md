# INT-PREVENTION-MEASURE: first measurement for `L9-PYTHON-BROAD-EXCEPT` (2026-12-23)

Lane L2-PREVENTION-MEASURE, spec [`INT-PREVENTION-MEASURE`](../specs/INT-PREVENTION-MEASURE.md).
CTO answer LRN-A3 sets the two bounds below.

## Result

**Not enough evidence yet.** The after-window holds 6 evaluated changes; the contract asks for 20. No
difference is stated, and nothing here says that the rule works or does not work.

| | Before the ship time | After the ship time |
|---|---|---|
| Window (UTC) | 2026-12-09 00:57:25 to 2026-12-23 00:57:25 (14 days) | 2026-12-23 00:57:25 to 07:45:00 (6 h 48 min) |
| Merged changes observed | 249 | 6 |
| Evaluated for the rule | 249 | 6 |
| Unknown | 0 | 0 |
| **Upper bound:** the SDK's `new` count, edited old handlers included | 9 in 7 changes | 0 in 0 changes |
| Upper bound per 100 evaluated changes | 3.61 | 0 |
| **Lower bound:** net increase of the rule's findings | 1 in 1 change | 0 in 0 changes |
| Lower bound per 100 evaluated changes | 0.40 | 0 |
| Changes with a known lower bound | 249 | 6 |
| Changes where the two bounds differ | 6 | 0 |

Compare upper with upper and lower with lower only. The upper bound is the recorded count of the
measurement; it is not the number of new defects. The lower bound is `max(0, findings at the change minus
findings at its first parent)`. It misses a change that removes one occurrence and adds another.

`state`: `insufficient_evidence`; `rate_difference`: null; `evaluator`:
`l9-ci-sdk@2.5.0+semgrep@1.188.0`.

## What the numbers support

- **New occurrences were already rare before the rule shipped.** All seven changes with a `new` finding were
  read by hand. Eight of the nine findings are edits inside `try` blocks that already had a broad handler.
  One is a new handler.
- **A second method gives the same answer.** The Python diff of each of the 255 changes was searched for
  added lines with a bare `except`, `Exception` or `BaseException`. Exactly one change adds such a line: the
  one with a lower bound of 1.
- **Half of the changes touch no Python.** 126 of the 249 before-changes and 3 of the 6 after-changes modify a
  Python file. The others are evaluated and count in the denominator, but could not have added an occurrence.
- **Twenty after-changes will satisfy the contract but will say little.** At the before-rates, 20 changes
  are expected to bring 0.7 occurrences (upper) or 0.08 (lower). Zero occurrences in 20 changes would be the
  likely outcome with or without the rule.

## What is missing

1. At least 14 more evaluated changes after the ship time, and far more than that for a rate this low.
2. Exposure. The release is on the experimental channel only, which only hosted Claude Code follows.
   Whether any of the 6 after-changes was written on a surface with the pack installed is not recorded.
3. Repositories outside the eight loop repositories. They were not measured.

## Hand-checked changes

- **A counted new occurrence (`new` 1, net 1).** A pull request adds a test-support file that its parent does
  not have. In it, a call that checks a public key is wrapped in `try`, and `except Exception as error`
  re-raises a configuration error with the original as its cause. The handler did not exist before.
- **An edited old occurrence (`new` 1, net 0).** A pull request improves a rollback loop. The handler
  `except Exception as error` is unchanged and present in the parent. The change adds two lines to the
  handler's body, one that notes the path that failed and one that keeps the original for a retry. The
  matched code differs, so the SDK reports `new`. No handler was added. This is why `new` is an upper bound.

## Method

- **Repositories:** the eight loop repositories named in the
  [campaign record](../campaigns/ci-intelligence-loop-convergence-01/README.md).
- **Changes:** every first-parent commit of the default branch in the window, by committer time. Each of the
  255 commits names its pull request, 11 as merge commits and 244 as squashed commits. Bot merges are included.
- **Baseline:** the change's first parent.
- **Ship time:** the publication time of `defense-v0.1.0-exp.1`, 2026-12-23T00:57:25Z.
- **Lower bound:** a parent's total is the total of the previous merged change. For each repository's first
  change, the parent commit was scanned as well (8 more scans, not counted as changes).
- **Privacy:** observations were built with a random pseudonym key that was not kept, and were not stored.
  A second run therefore gives the same counts under a different `measurement_id`. The production key and
  the production corpus were not used.

| Tool | Version |
|---|---|
| `l9-ci-sdk` | 2.5.0, tag `v2.5.0`, `471942ee0d8bb9b6119efda833d0e52c12e5a186` |
| Packaged rulepack | `sha256:34629ee4044e4db0e15706d26b27ee5ec637e59682199bf522432f63860974fa` (`l9-ci semgrep compose --language python`) |
| Semgrep | 1.188.0, from `l9-ci-core`'s hash lock |
| Finding policy | version 4, `l9-ci-core@56b0bc6b029341332fdd99c8d09f5e1b1a47f405`, `sha256:be401bbc9610bec07773527feb17e60ab92768631b054ea4aacd222e600f4b12` |

```bash
git log --first-parent --since-as-filter=2026-12-09T00:57:25Z --until=2026-12-23T07:45:00Z \
  --format='%H%x09%P%x09%cI%x09%s' refs/remotes/origin/HEAD

# in a separate checkout of each change
l9-ci semgrep run --language python --profile l9-baseline --required \
  --root <checkout> --derive-snapshot --policy <policy> \
  --baseline-commit <full sha of the first parent> \
  --timeout-seconds 180 --output <bundle> --format json
```

The `l9-baseline` profile runs the packaged L9 rules without the community registry rules, which this rule
does not need. `--required` scans every tracked file in the SDK's declared scope, tests included, and ignores
inline suppressions. Each scan had a limit of 180 s inside a limit of 420 s for the command, with four at a
time. None timed out or failed.

The rule is taken as evaluated because `semgrep compose` lists it in the rulepack and each bundle reports
complete coverage with no provider failure. The bundle does not name the rules that ran.

## Limitations

- Association only. The measurement does not establish that the rule caused any difference.
- Exposure is unknown, as above.
- Other changes in the period, such as people, tools and kinds of work, are not controlled for.
- The windows have very unequal lengths: 14 days against less than 7 hours.
- The upper bound counts edits of old occurrences; the lower bound hides an addition offset by a removal.
