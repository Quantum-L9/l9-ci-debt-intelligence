Brief-SHA256: 30d906569fc9654ba445b0e062fc452697481a90499157ca6c3e22b1e6e911f7

# INT-PREVENTION-MEASURE — new occurrences in merged changes, before and after a rule shipped

- **Authority:** lane L2-PREVENTION-MEASURE of campaign OVERNIGHT-2026-12-23-LEARNING, CTO decisions
  LRN-3 and LRN-4, master rulings M-ANS-ON-1 and M-ANS-ON-2.
- **Base:** `main` at `8731d83a38d3aac7565c81195174b0700ea50239`.
- **Projection:** `l9.projection/coding-agent-execution@1`, ADMITTED_AND_CURRENT, bundle `@acbd296b0714`.

## The number

New occurrences of one rule's defect per 100 evaluated merged changes, in the window before the rule
shipped and in the window after it. The nightly corpus cannot give this: it is a census of whole trees,
so an old finding looks like activity. `prevention_ratio` cannot either: it counts editor events.

"New" is the SDK's word. `l9-ci semgrep run --baseline-commit` classifies each finding as `new`,
`pre_existing` or `unknown` (l9-ci-sdk ADR 0023). Nothing here scans, or reads a Semgrep report.

## Contract

| # | Criterion | Where |
|---|---|---|
| 1 | One document per merged change | `schemas/intelligence/change-observation.schema.json`, `observe_change` |
| 2 | Counts and rate per window | `prevention-measurement.schema.json`, `measure_prevention` |
| 3 | Missing data is unknown; no evaluated change gives a null rate | `_count_findings`, `_judge`, `_window` |
| 4 | Comparison only with 20 evaluated changes in each window | `comparison`, `MINIMUM_RULE_SAMPLE`, tested equal to the contract |
| 5 | No cause; exposure, other changes and window length named | `LIMITATIONS`, in every result |
| 6 | One change once, any order, content-addressed | `change_identity`, `_reduce`, `measurement_id` |
| 7 | No repository name, path, author or source text | closed schemas and `PrivacyTests` |
| 8, 9 | First measurement and two hand-checked changes | `docs/evidence/INT-PREVENTION-MEASURE-2026-12-23.md` |
| 10 | Every unknown case, both sides of the minimum, ship time, duplicates, order | `tests/effectiveness/test_prevention.py` |

## Decisions

- **Ship time belongs to the after-window.** The windows are half-open.
- **A change is a pull request.** Its identity is the repository pseudonym and the pull request number,
  so a merge commit and a squashed commit of it are the same change.
- **Several deliveries of one change.** Each delivery allows a range of counts: an exact one, a floor from an
  incomplete scan that saw a new finding, a range when a status is unresolved, or anything when it says
  nothing about the rule. The change is evaluated only when a delivery gives an exact count and every other
  delivery allows it. So a rescan can supply what a failed scan missed, but a zero never overrules a reported
  occurrence (CTO REMEDIATE LRN-D10). A delivery that contradicts itself allows nothing. The merge time is
  the earliest one reported.
- **A finding is new or pre-existing only when nothing contradicts it.** Two different classifications, a
  missing one, a finding reported twice, a classification without its finding, and a new finding without a
  canonical rule are all unknown. The last two could belong to any rule, so they are unknown for each
  declared rule. A run that includes the community registry rules, which have no canonical rule, will
  therefore have more unknown changes; use the `l9-baseline` profile.
- **What a bundle does not record is not assumed.** Without a list of provider failures, or with fewer
  coverage entries than providers, the evaluation is incomplete.
- **One evaluator per measurement.** The observation records the SDK and Semgrep versions, and
  observations from different versions are refused. The contract prohibits comparing different outcome
  definitions (`drift.prohibition`), and a rule can change between SDK releases. A version that was not
  recorded is null, and rules out a comparison: `comparison.reasons` then names `evaluator_not_recorded`.
- **Counts cover evaluated changes only.** With no evaluated change, the two occurrence counts and the rate
  are null.

## Two places where the brief and the SDK differ

1. **The finding bundle does not list the rules that ran.** SDK 2.5.0 reports `evaluated_rules` only
   from `evaluate_source` (one document in memory, no baseline), not from `semgrep run`. So a rule counts
   as evaluated when `l9-ci semgrep compose` lists it in the packaged rulepack that the run used and the
   bundle reports complete coverage with no provider failure.
2. **An edited occurrence is classified as `new`.** The finding of `L9-PYTHON-BROAD-EXCEPT` covers the
   whole `try` statement, and Semgrep's baseline compares the matched code. Changing one line inside an
   old `try` block therefore reports a new finding. Moving or renaming it does not. The count is
   an upper bound: "new or edited occurrences". Every result says so in its limitations, and the
   evidence document adds a lower bound per window, the net increase of the rule's findings (CTO ANSWER
   LRN-A3). The lower bound is not a schema field: it needs the total at the parent, which an observation of
   one change does not hold.

## Follow-up decision for the contract's owner

The minimum of 20 evaluated changes is the contract's, unchanged (LRN-4). It cannot show prevention when new
occurrences are rare. The first measurement found 0.4 to 3.6 per 100 changes before the ship time, so zero in
20 is a likely result either way (CTO DIRECTIVE LRN-D5). Every result carries this as a limitation. Whether
the minimum should depend on the before-rate is the contract owner's decision.

## Not in this lane

No command-line entry (`cli.py` is held by #186), no workflow or schedule, no storage of observations, no
write to the corpus. Nothing here promotes a rule or recommends anything.
