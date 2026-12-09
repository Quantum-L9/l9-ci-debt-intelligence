Brief-SHA256: 4a4203a7ab6e108c5e661287f2a7c7b582756e2016a64f51e2eca0b563bc8451

# INT-PSEUDO-JOIN — feedback and SDK-bundle records join on repository pseudonym

- **Authority:** the master's CTO ANSWER of 2026-12-09 01:21Z, from CTO-INTELLIGENCE's FW-D20 answer, and
  the CTO ASSIGN with send id S-PJ-ASSIGN.
- **Base:** `main` at `31a8da77e98926837f8e96258891038b92110779`.
- **Projection:** coding-agent projection `l9.projection/coding-agent-execution@1`, ADMITTED_AND_CURRENT,
  bundle `@acbd296b0714`, source `.github@ec3f5c67`.

## Determination: the join is intended

Feedback events and SDK-bundle corpus records are **meant to join** on repository pseudonym. Every
citation below is at Intelligence `31a8da77` unless another revision is named.

| # | Evidence | Citation |
|---|---|---|
| 1 | Intelligence's derivation uses the "same construction and `repository_` prefix the Resolver uses … so a repository carries one identity across the corpus whichever producer a record arrived from. Supplying the same key to both producers is what makes that true; supplying different keys silently partitions the corpus by producer." | `src/l9_debt_intelligence/ingestion/identity.py:123-138` |
| 2 | `_keyed_digest` is kept "bit-compatible with the Resolver's, which digests the bare value". | `identity.py:77-97` |
| 3 | The Resolver's construction is identical: `hmac.new(key, repository, sha256)`, prefixed `repository_`. | Quantum-L9/l9-ci-debt-resolver@`989def38` `src/l9_debt_resolver/feedback/identity.py:12-24` |
| 4 | The Resolver keys feedback events with `L9_FEEDBACK_PSEUDONYM_KEY` (default `--pseudonym-key-environment`), "stable across all events". Intelligence's listener supplies it through `secrets: inherit`. | Resolver@`989def38` `src/l9_debt_resolver/cli.py:502-505`, `.github/workflows/resolver-feedback.yml:16,35-38`; Intelligence `.github/workflows/resolver-feedback-listener.yml:39` |
| 5 | Both producers' `repository_pseudonym` lands in the same corpus field: `repository_identity`, plus the occurrence scope, for `l9.finding-bundle/v1` and `l9.intelligence-feedback-event/v1` alike. | `src/l9_debt_intelligence/ingestion/learning.py:60-61,109,205,284` |
| 6 | The README's key property 4: "Shared with any other producer that pseudonymises. One repository must carry one identity across the corpus regardless of which producer a record came from." | `README.md:126-132` |
| 7 | The campaign design: keys "aligned across producers where joins are authorized … never silently join across key epochs". Baseline finding F13: keys "shared among compatible producers". Acceptance case I04 covers "equal or changed pseudonym keys". | Cursor-Governance `d999f5b5` campaign pack `predecessor-v3/design/02-learning-and-effectiveness.md:9`, `predecessor-v3/02-source-baseline.md:35`, `campaign.json:498-508` |
| 8 | Intelligence keys SDK bundles and historical events with `L9_INTELLIGENCE_PSEUDONYM_KEY`. It validates feedback pseudonyms by shape only (`^repository_[0-9a-f]{64}$`) and never by key. | `src/l9_debt_intelligence/cli.py:593` (base), `historical/bootstrap.py:141-143`, `schemas/intelligence/consumers/resolver-feedback.schema.json:41-44` |

No contract says the two record classes must not join. Item 7's "where joins are authorized" is
satisfied by items 1, 5 and 6: Intelligence's own seam asserts the join.

## Change

- **Helper:** `identity.py` gains `PSEUDONYM_JOIN_PROBE = "l9-pseudonym-join-probe/v1"` and
  `pseudonym_keys_align(intelligence_key, feedback_key)`. It derives the probe's pseudonym under each
  key with the existing `repository_pseudonym` and compares the two with `hmac.compare_digest`. The keys
  themselves are never compared or returned.
- **Subcommand:** `cli.py` gains one subcommand, `check-pseudonym-join`. It reads both variables from
  the environment, never from flags. A missing or under-32-byte key raises `ValueError` naming only the
  variable, which gives exit 2. Its output is `{"check","keys":[names],"probe","status"}`, with exit 0
  for `aligned` and exit 3 for `misaligned`. Neither keys nor derived pseudonyms are rendered.
- **Docs:** `docs/architecture/pseudonym-keys.md` records which key keys which record class, the join
  rule and the rotation rule.

### Where the check runs (decision)

The check runs on demand, wherever both secrets are already present: an operator shell, or a CI job
granted both. It does not run at ingestion. The feedback ingress receives finished events and holds no
Resolver key. Giving it `L9_FEEDBACK_PSEUDONYM_KEY` only for this check would put the producer's secret
on the consumer host. Ingestion of SDK bundles holds only `L9_INTELLIGENCE_PSEUDONYM_KEY`.

Wiring the check into a workflow is outside this lane, because workflow files are prohibited here. It
is listed as a follow-up below.

## Witnesses (test keys only; no real secret read)

| Case | Command | Exit | Result |
|---|---|---|---|
| Red: different test keys | `l9-intelligence check-pseudonym-join` with A≠B | 3 | `"status":"misaligned"` |
| Green: equal test keys | same, with A=A | 0 | `"status":"aligned"` |
| Missing key | `L9_FEEDBACK_PSEUDONYM_KEY` unset | 2 | `L9_FEEDBACK_PSEUDONYM_KEY must be set to check the repository-pseudonym join` |
| New tests | `pytest tests/ingestion/test_pseudonym_join.py` | 0 | 9 passed, 2 subtests. Covers red and green, missing and short keys naming only the variable, and a scan of stdout, stderr and `--output` for every 16-byte window of both test keys. |
| Existing tests unchanged | `pytest tests/ingestion tests/test_cli.py tests/historical` | 0 | 184 passed |
| `make validate` / `make check` / `make test-fast` | | 0 / 0 / 0 | test-fast: 182 passed |

Full suite NOT RUN (gate).

## Operator and follow-up items

1. **Stored-value equality (operator).** `L9_FEEDBACK_PSEUDONYM_KEY`, the GitHub secret used by the
   Resolver listener, and `L9_INTELLIGENCE_PSEUDONYM_KEY` (AWS Secrets Manager ref
   `openclaw-igorbot/l9-intelligence-corpus`, `README.md:107-109`) must hold one value. Whether they do
   is UNKNOWN. Run `check-pseudonym-join` where both are present. If it reports `misaligned`, the
   records already in the corpus are partitioned by producer and need the rotation/migration rule.
2. **Scheduled check (workflow owner).** A job that has both secrets runs `check-pseudonym-join` and
   fails on exit 3. Not done here, because workflow files are prohibited in this lane.
3. **README property 4 is stale.** It says the Resolver has no keyed event yet. `README.md` is outside
   this lane's write paths, so `docs/architecture/pseudonym-keys.md` states the current fact.

## Publication note

The first publication, #136, carried an intermediate commit whose test-key literal matched gitleaks'
`generic-api-key` rule. It was a test string, not a secret. CI gitleaks scans the whole PR commit
range, so the finding stayed red even though the head was clean. History is never rewritten here,
so the same final tree is republished as one commit on a fresh branch from `main`, and #136 is
closed in its favour.
