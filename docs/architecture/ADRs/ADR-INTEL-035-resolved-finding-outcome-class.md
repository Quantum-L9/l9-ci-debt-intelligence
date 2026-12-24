# ADR-INTEL-035: A resolved finding is one outcome class of its own

- Status: Accepted
- Date: 2026-12-24
- Phase: INTEL-P6
- Decider: founder, typed 2026-12-24: "Counting corrections: yes. Add one separate outcome class for a resolved finding. Never count it as prevented or accepted. Report event retention as still missing; don't build a store."
- Counterpart: l9-ci-debt-lsp #143 (the server emits `rule_outcome` with outcome `finding_resolved`)

## Context

The language server emits `rule_outcome` / `finding_resolved` when a finding it published is gone from the next complete analysis of the same document. The corpus stores the event. `materialize-outcomes` refused it as `event_type_not_an_outcome`, because `l9.effectiveness-outcome/v1` had no class for it, so a corrected warning was stored and never counted.

A resolved finding says a warning was corrected. It does not say that the rule prevented a defect or that anyone judged the finding valid. Mapping it onto `diagnostic_accepted` would have raised `prevention_ratio` from an event that is not a verdict.

## Decision

1. **One class.** `l9.effectiveness-outcome/v1` gains exactly one `outcome_class`, `finding_resolved`, valid on the `LSP` surface only. The name is the producer's own. The single definition in code is `RESOLVED_FINDING_OUTCOME` in `effectiveness/models.py`.
2. **One mapping.** `materialize-outcomes` maps an LSP `rule_outcome` whose `outcome` is `finding_resolved` to that class. Every other rule outcome is refused as `rule_outcome_without_an_outcome_class`. Nothing is inferred.
3. **One count.** A resolved finding is counted in `resolved_finding_count`, per rule and per pack, and nowhere else. `effectiveness/metrics.py` removes it before any other class is counted, so it cannot reach:
   - any other count, including `evaluation_count`, `known_outcome_count` and `unknown_outcome_count`;
   - any ratio, as numerator or denominator;
   - `p95_latency_ms`;
   - `observed_rule_count` and `coverage_ratio`;
   - the report's `observation_count`;
   - the minimum sample a recommendation is gated on, any recommendation, or any drift state.
4. **No derivation.** No prevention, acceptance or other existing class is derived from it. `.l9/effectiveness-contract.yaml` `measurement.resolved_finding` lists what it is never counted in.
5. **Schema version.** The change is additive within v1: one enum value. Every document valid before is valid after, and no existing class changes meaning, so measurements before and after stay comparable under the contract's drift rules. No version bump is needed. Outcomes stay append-only; none is rewritten.
6. **Report shape.** `resolved_finding_count` is a new key in each rule row and in `pack_metrics` of `l9.effectiveness-report/v1`. Both objects already admit additional keys, and the key is not required, so earlier reports stay valid. A report that holds resolved findings says so in `limitations`.
7. **Scoring and publication.** The candidate scorer and the publication gates read a corpus snapshot's analytics. They import nothing from the effectiveness package and never see an outcome class. `tests/architecture/test_effectiveness_boundary.py` holds that boundary.

## Not decided here

No store retains delivered LSP events, and none is built by this decision. The corpus keeps a content hash of each event, so `materialize-outcomes` must be given the delivered documents again, and no assembled `defense-pack.json` is on the ingest host. Until both exist, the class is counted only when the command is run by hand on a retained batch.

## Consequences

A corrected warning is visible as its own number. A rule seen only through resolved findings has a row with that count, no evaluation and no recommendation. Whether a resolved finding should ever inform a recommendation is a new decision.
