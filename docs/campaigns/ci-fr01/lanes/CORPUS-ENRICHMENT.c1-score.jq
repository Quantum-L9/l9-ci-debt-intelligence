# Read-only restatement of compilation/scoring.py:16-71 (weights, capped_ratio,
# candidate_state) over an analysis directory's own reports, for the
# L9-PYTHON-BROAD-EXCEPT static_finding candidate. The authoritative score is
# compile-candidates in publish-defense-pack.yml; this only previews it.
def cap(v; t): if v == null then 0 else ([5, ([0, (v / t * 5)] | max)] | min) end;
($rec[0].rows[] | select(.canonical_rule_id == "L9-PYTHON-BROAD-EXCEPT" and .event_class == "static_finding")) as $r
| ($eff[0].rows[] | select(.canonical_rule_id == "L9-PYTHON-BROAD-EXCEPT")) as $e
| ([$eat[0].rows[] | select(.event_class == "static_finding") | .mean_minutes | select(. != null)]) as $m
| {
    recurrence: cap($r.occurrence_count; 10),
    scope_breadth: cap($r.distinct_scope_count; 5),
    effort: (if ($m | length) == 0 then 0 else cap(($m | add) / ($m | length); 120) end),
    repair_success: (if $e.success_ratio == null then 0 else $e.success_ratio * 5 end),
    false_positive_safety: (if $e.false_positive_ratio == null then 0 else (1 - $e.false_positive_ratio) * 5 end),
    repairs_passed: $e.successful_count,
    repairs_failed: $e.failed_count,
    true_positives: $e.confirmed_true_positive_count,
    false_positives: $e.confirmed_false_positive_count
  }
| .total = (.recurrence * 0.30 + .scope_breadth * 0.20 + .effort * 0.15 + .repair_success * 0.15 + .false_positive_safety * 0.20)
| .state = (if .total >= 4.0 then "promotion_eligible" elif .total >= 3.0 then "compiled_candidate" else "deferred" end)
