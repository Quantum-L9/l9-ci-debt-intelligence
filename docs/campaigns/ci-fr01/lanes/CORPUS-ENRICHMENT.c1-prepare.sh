#!/bin/bash
# CORPUS-ENRICHMENT workstation preparation (operator workstation, not C1).
# Builds corpus-enrichment-inputs.tar.gz: 52 nightly SDK finding bundles
# (downloaded from l9-ci-core Actions, digest-checked) and 18 SDK bundle-pair
# scans regenerated with the admitted SDK (byte-identical to the evidence run,
# digest-checked). Needs: gh (authenticated), git, uv, jq, tar, sha256sum
# (macOS: `shasum -a 256`). Writes only under $OUT.
set -euo pipefail
LANE=${1:?path to docs/campaigns/ci-fr01/lanes of Intelligence main}
OUT=${2:?empty output directory}
SDK_REV=7de738e9d33193f2ca72bbd6f8de4d1b92f5011c
SEMGREP_VERSION=1.188.0
sha() { if command -v sha256sum >/dev/null; then sha256sum | cut -d' ' -f1; else shasum -a 256 | cut -d' ' -f1; fi; }
mkdir -p "$OUT/in/nightly" "$OUT/in/pr" "$OUT/tools" "$OUT/src"
: > "$OUT/in/sdk-list.tsv"; : > "$OUT/in/historical-list.tsv"

# 1. Nightly bundles (selection=ingest rows only).
tail -n +2 "$LANE/CORPUS-ENRICHMENT.bundles.tsv" | awk -F'\t' '$13=="ingest"' |
while IFS=$'\t' read -r _d _run _e _h aid _name repo adig bdig _r _v _n _s; do
  gh api "repos/Quantum-L9/l9-ci-core/actions/artifacts/$aid/zip" > "$OUT/tools/$aid.zip"
  [ "$(sha < "$OUT/tools/$aid.zip")" = "${adig#sha256:}" ] || { echo "ABORT A1: artifact $aid digest"; exit 21; }
  mkdir -p "$OUT/tools/x-$aid" "$OUT/in/nightly/$aid"
  unzip -q -o "$OUT/tools/$aid.zip" -d "$OUT/tools/x-$aid"
  f=$(find "$OUT/tools/x-$aid" -name finding-bundle.json)
  [ "$(sha < "$f")" = "${bdig#sha256:}" ] || { echo "ABORT A1: bundle $aid digest"; exit 21; }
  cp "$f" "$OUT/in/nightly/$aid/finding-bundle.json"
  printf '%s\tnightly/%s/finding-bundle.json\n' "$repo" "$aid" >> "$OUT/in/sdk-list.tsv"
done

# 2. Admitted SDK and the Core-pinned Semgrep, in separate venvs under $OUT.
uv venv -q -p 3.12 "$OUT/tools/sdk"
uv pip install -q -p "$OUT/tools/sdk/bin/python" "l9-ci @ git+https://github.com/Quantum-L9/l9-ci-sdk@$SDK_REV"
uv venv -q -p 3.12 "$OUT/tools/semgrep"
uv pip install -q -p "$OUT/tools/semgrep/bin/python" "semgrep==$SEMGREP_VERSION"

# 3. Regenerate each PR-pair bundle at its recorded generated_at. Raw bytes embed
#    the local ruleset path, so the check is on install-independent content
#    (CORPUS-ENRICHMENT.c1-content.jq); a partial scan (a rule timeout) does not
#    match and aborts; re-running rescans only bundles that do not match.
for repo in Quantum-L9/Cursor-Governance Quantum-L9/l9-ci-core; do
  [ -d "$OUT/src/${repo#*/}" ] || git clone -q --filter=blob:none --no-checkout "https://github.com/$repo" "$OUT/src/${repo#*/}"
done
tail -n +2 "$LANE/CORPUS-ENRICHMENT.pr-bundles.tsv" |
while IFS=$'\t' read -r repo _pr _side rev gen dig; do
  if [ -s "$OUT/in/pr/b-$rev.json" ] \
     && [ "$(jq -S -c -f "$LANE/CORPUS-ENRICHMENT.c1-content.jq" "$OUT/in/pr/b-$rev.json" | sha)" = "$dig" ]; then
    continue
  fi
  tree="$OUT/tools/tree-$rev"; mkdir -p "$tree"
  git -C "$OUT/src/${repo#*/}" archive "$rev" | tar -x -C "$tree"
  ( cd "$tree" && PATH="$OUT/tools/semgrep/bin:$PATH" "$OUT/tools/sdk/bin/l9-ci" semgrep run \
      --language python --no-registry-config --root . --snapshot-id "$rev" --revision "$rev" \
      --no-dirty --generated-at "$gen" --output "$OUT/in/pr/b-$rev.json" \
      --raw-output "$OUT/tools/raw-$rev.json" > /dev/null )
  [ "$(jq -S -c -f "$LANE/CORPUS-ENRICHMENT.c1-content.jq" "$OUT/in/pr/b-$rev.json" | sha)" = "$dig" ] \
    || { echo "ABORT A1: PR bundle $rev content differs (check its coverage status)"; exit 21; }
done
tail -n +2 "$LANE/CORPUS-ENRICHMENT.pr-bundles.tsv" | paste - - |
while IFS=$'\t' read -r repo pr _s base _g _d _r2 _p2 _s2 head _g2 _d2; do
  printf '%s\t%s\tpr/b-%s.json\tpr/b-%s.json\n' "$repo" "$pr" "$base" "$head" >> "$OUT/in/historical-list.tsv"
done

# 4. Package.
[ "$(wc -l < "$OUT/in/sdk-list.tsv")" -eq 52 ] && [ "$(wc -l < "$OUT/in/historical-list.tsv")" -eq 9 ] \
  || { echo "ABORT A1: input counts"; exit 21; }
tar -czf "$OUT/corpus-enrichment-inputs.tar.gz" -C "$OUT" in
echo "inputs sha256=$(sha < "$OUT/corpus-enrichment-inputs.tar.gz")"
