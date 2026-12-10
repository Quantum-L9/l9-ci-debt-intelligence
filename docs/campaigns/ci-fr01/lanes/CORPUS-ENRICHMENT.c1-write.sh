#!/bin/bash
# CORPUS-ENRICHMENT write session. One mode per approved [write] step.
#   MODE=sdk         ingest the selected nightly SDK finding bundles
#   MODE=historical  historical bootstrap of the 9 PRs with their SDK bundle pairs
# Reads exactly three lines on stdin, never echoed:
#   L9_INTELLIGENCE_PSEUDONYM_KEY, L9_INTELLIGENCE_PATH_KEY, GITHUB_TOKEN
# Required environment (no secrets): CORPUS WORK RUN; optional INGRESS_UNIT.
# Only existing l9-intelligence subcommands of the deployed install are run.
set -euo pipefail
MODE=${1:?mode sdk|historical}
: "${CORPUS:?}" "${WORK:?}" "${RUN:?}"
IFS= read -r L9_INTELLIGENCE_PSEUDONYM_KEY
IFS= read -r L9_INTELLIGENCE_PATH_KEY
IFS= read -r GITHUB_TOKEN
export L9_INTELLIGENCE_PSEUDONYM_KEY L9_INTELLIGENCE_PATH_KEY GITHUB_TOKEN
for dir in "$WORK/in" "$WORK/out" "$WORK/historical-state"; do
  [ -d "$dir" ] || { echo "ABORT A4: missing $dir (create it as the CLI's user first)"; exit 9; }
done
if [ -n "${INGRESS_UNIT:-}" ]; then
  if ! systemctl is-active --quiet "$INGRESS_UNIT"; then
    echo "ABORT A3: $INGRESS_UNIT was not active before this step; not starting it"; exit 10
  fi
  systemctl stop "$INGRESS_UNIT"
  trap 'systemctl start "$INGRESS_UNIT"; systemctl is-active "$INGRESS_UNIT"' EXIT
  if systemctl is-active --quiet "$INGRESS_UNIT"; then
    echo "ABORT A3: $INGRESS_UNIT still active after stop"; exit 10
  fi
  echo "ingress stopped (single writer: this session)"
fi
case "$MODE" in
  sdk)
    i=0
    while IFS=$'\t' read -r repo file; do
      i=$((i + 1)); rc=0
      $RUN l9-intelligence ingest-sdk-finding-bundle "$WORK/in/$file" \
        --repository "$repo" --storage-root "$CORPUS" \
        --output "$WORK/out/sdk-$i.json" > /dev/null || rc=$?
      if [ "$rc" -ne 0 ]; then echo "ABORT A5: sdk bundle $i ($file) rc=$rc"; exit 11; fi
    done < "$WORK/in/sdk-list.tsv"
    echo "sdk bundles ingested: $i"
    ;;
  historical)
    while IFS=$'\t' read -r repo pr base head; do
      rc=0
      $RUN python -m l9_debt_intelligence.historical "$repo" "$pr" \
        --storage-root "$CORPUS" --state-root "$WORK/historical-state" --without-logs \
        --base-bundle "$WORK/in/$base" --head-bundle "$WORK/in/$head" \
        --canonical-rule-id L9-PYTHON-BROAD-EXCEPT > "$WORK/out/hist-$pr.json" || rc=$?
      echo "PR $pr rc=$rc"
      if [ "$rc" -ne 0 ] && [ "$rc" -ne 3 ]; then echo "ABORT A6: PR $pr rc=$rc"; exit 12; fi
    done < "$WORK/in/historical-list.tsv"
    ;;
  *) echo "unknown mode $MODE"; exit 2 ;;
esac
$RUN l9-intelligence verify-store --storage-root "$CORPUS" \
  --output "$WORK/out/store-after-$MODE.json" > /dev/null
echo "verify-store after $MODE: $(cat "$WORK/out/store-after-$MODE.json")"
