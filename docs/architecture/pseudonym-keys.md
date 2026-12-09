# Repository-pseudonym keys: one identity across producers

A repository's identity in the corpus is `repository_<HMAC-SHA256(key, "owner/name")>`. Two keys
produce that value today, one per producer path, and they must hold the same value. This page is
the contract for that. The determination and its citations are in
[`docs/specs/INT-PSEUDO-JOIN.md`](../specs/INT-PSEUDO-JOIN.md).

| Key (environment variable name) | Who derives with it | Record classes it keys |
|---|---|---|
| `L9_FEEDBACK_PSEUDONYM_KEY` | Resolver, in `resolver-feedback.yml`, before the event leaves CI | `l9.intelligence-feedback-event/v1` `repository_pseudonym`. Intelligence validates only its shape (`^repository_[0-9a-f]{64}$`) and never recomputes it. |
| `L9_INTELLIGENCE_PSEUDONYM_KEY` | Intelligence: `ingest-sdk-finding-bundle` and the historical bootstrap | `l9.finding-bundle/v1` records and historical events |

## They join

Both values land in the same corpus field. The learning projection carries `repository_pseudonym`
into `repository_identity` and the occurrence scope for SDK records and for Resolver feedback alike
(`src/l9_debt_intelligence/ingestion/learning.py`). Analytics then group on `repository_identity`.
Intelligence's derivation is deliberately bit-compatible with the Resolver's, so that one repository
carries one identity "whichever producer a record arrived from"
(`src/l9_debt_intelligence/ingestion/identity.py`, `repository_pseudonym`).

The two variable names are different names for what must be **one secret value**. If the values
differ, nothing errors. Every pseudonym is still well-formed, and the corpus silently partitions by
producer: feedback recurrence never meets SDK-finding recurrence for the same repository.

## The check

```bash
L9_INTELLIGENCE_PSEUDONYM_KEY=… L9_FEEDBACK_PSEUDONYM_KEY=… l9-intelligence check-pseudonym-join
```

- **How it compares.** It derives the pseudonym of the fixed public probe `l9-pseudonym-join-probe/v1`
  under each key and compares only those derived values, in constant time. It renders neither the
  keys nor the derived pseudonyms.
- **Exit 0:** `"status":"aligned"`.
- **Exit 3:** `"status":"misaligned"`, which fails closed.
- **Exit 2:** a key is missing or shorter than 32 bytes. The message names only the variable.
- **Where it runs.** Only somewhere both secrets already exist, such as an operator shell or a CI job
  that is granted both. It does not run at ingestion. The feedback ingress never holds the Resolver's
  key, and giving it one would place the producer's secret on the consumer host for no other purpose.
- **What it does not do.** It never compares stored secret values. Making the two stored values equal
  is an operator action.

## Rules

- Cross-producer joins on `repository_pseudonym` / `repository_identity` are valid only while the
  check reports `aligned`.
- Rotation is the same as any key change. Rotate both keys together, with a corpus migration that
  re-keys or partitions existing records. Rotating one alone splits the join silently.
- `L9_INTELLIGENCE_PATH_KEY` is a different purpose and must differ from both pseudonym keys
  (`require_distinct_keys`).
- The repository README (§ Corpus key material, property 4) predates the Resolver building keyed
  events and says no Resolver key exists to inherit. That is no longer true:
  `resolver-feedback.yml` keys events with `L9_FEEDBACK_PSEUDONYM_KEY`. This page supersedes it on
  that point.
