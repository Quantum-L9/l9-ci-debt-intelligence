# Install-independent content of an SDK finding bundle. A bundle's raw bytes
# embed the scanner's ruleset path in every semgrep_check_id, so the same scan
# on two machines differs byte-wise; this projection keeps what attribution
# reads (revision, producer, coverage, rule findings and their locations).
{
  schema,
  revision: .snapshot.revision,
  sdk_version: .SDK_version,
  providers: [.providers[] | {provider_id, provider_version}],
  provider_failures: (.provider_failures | length),
  coverage: [.coverage[] | {provider_id, status, files_analyzed, files_considered}],
  findings: ([.findings[] | {
      rule: .canonical_rule_id,
      path: .locations[0].normalized_path,
      start_line: .locations[0].start_line,
      start_column: .locations[0].start_column,
      end_line: .locations[0].end_line,
      end_column: .locations[0].end_column
    }] | sort_by(.rule, .path, .start_line, .start_column, .end_line, .end_column))
}
