# ADR-INTEL-034: Intelligence owns the incident candidate and review contracts

- Status: Accepted
- Date: 2026-12-19
- Decider: repository owner (decision of 2026-12-19, CI constellation shared-diagnosis pilot, GAR finding F3)
- Counterparts: l9-ci-debt-resolver ADR-RESOLVER-031 (observation contract); l9-pr-repair ADR-003 (reviewed diagnosis citation)

> **Note 2026-12-21 (founder decision FO-21): this path is unwired.** Learning comes only from CI failures and the fixes that resolved them, never from reviews or comments. Nothing calls `incident.py`, no review is admitted, and no active-review register will be built. Nothing is deleted (FO-22).

## Context

The shared-diagnosis pilot lets one verified cause, investigated once, be cited by distinct local repair cases in different repositories. Three documents cross repository boundaries: the observation a resolver emits for one failed job, the candidate group Intelligence forms from observations, and the review a human writes to confirm one cause. Before this record they were defined inline in three modules with no owner, and the HMAC observation identity had no decision record. `CLAUDE.md` requires checking the ADRs before an identity or hashing scheme is introduced.

## Decision

1. **Ownership.** Intelligence owns two contracts:
   - `l9.incident-candidate/v1`, at `schemas/intelligence/incident-candidate.schema.json`;
   - `l9.incident-review/v1`, at `schemas/intelligence/incident-review.schema.json`.

   The review schema is self-contained, with the candidate and its members in `$defs`, so a consumer can copy it byte for byte. Its `$defs` must equal the candidate schema, and `tests/test_incident.py` enforces this.
2. **Observation input.** `l9.incident-observation/v1` belongs to l9-ci-debt-resolver (ADR-RESOLVER-031). Intelligence reads it only through the consumer view `schemas/intelligence/consumers/incident-observation.schema.json`. That view is a subset, not a copy, and the resolver remains the sole authority.
3. **Identity check.** `l9_debt_intelligence.incident.candidates` verifies each observation's HMAC as ADR-RESOLVER-031 defines it:
   - the domain tag is `observation-v1\0`;
   - the input is the canonical JSON of the observation without `mac`;
   - the key is a shared observation key of at least 32 bytes.

   An HMAC authenticates the key domain, not an individual producer. Only Intelligence's trusted process holds the observation key.
4. **Grouping rule.** A candidate forms only when one symptom digest is shared by observations from at least two distinct repository pseudonyms. Each observation must be unexpired, and there may be one current request per repository. Duplicate deliveries count once. Output is deterministic for a fixed input set. Every emitted candidate is validated against its schema.
5. **Not a corpus input.** Observations and candidates are never corpus records. They are not declared in `.l9/producer-compatibility.json`, which admits corpus ingestion inputs only. Nothing here infers a diagnosis or promotes a candidate.
6. **Review trust.** A review is authored by a human reviewer with `decision: confirmed`. It is bound to an immutable redacted diagnosis document by SHA-256 and never carries operations. It is trusted only when the SHA-256 of its canonical JSON is the current pin in an independent, revocable active-review register.

## Consequences

- l9-pr-repair consumes `l9.incident-review/v1` as a byte-identical copy listed in its `delegation/schemas/PROVENANCE.json`, with this repository as owner. A change here is a re-copy there, never an edit there.
- The module is dormant: nothing in this repository calls it.
- Activation still needs three things, none provisioned:
  - the active-review register and its reviewer authority;
  - the observation key;
  - an authorized trusted caller.
- A new field or meaning in these contracts is a new version (`/v2`), not an edit of `/v1`.

## Amendment 2026-12-19: opt-in offline CLI caller

This amendment appends to the record above and supersedes one sentence of it: "The module is dormant: nothing in this repository calls it."

1. **Caller.** `l9-intelligence group-incident-candidates <observations.json>... [--output <path>]` now calls `l9_debt_intelligence.incident.candidates`. Each file holds one `l9.incident-observation/v1` row or an array of rows. The result is `l9.incident-candidate-grouping-result/v1`: `observation_count`, `candidate_count`, and `candidates`, a list of `l9.incident-candidate/v1` documents, each validated against its schema before it is written.
2. **Key.** The observation key is read only from the environment variable `L9_INTELLIGENCE_INCIDENT_OBSERVATION_KEY`, as its UTF-8 bytes, at least 32. There is no flag, default or generated fallback. A missing or short key stops the command before any observation file is read, and the key reaches no output.
3. **Opt-in and offline.** The command runs only when an operator invokes it. No workflow in this repository calls it. It adds no dependency and no store, and makes no network call.
4. **Still not a corpus input.** Decision 5 stands. The command does not touch the ingestion path, the corpus store or `.l9/producer-compatibility.json`. Observations and candidates remain outside the corpus.
5. **No review authority.** The command stops at the candidate. It does not create, sign, approve or register an `l9.incident-review/v1`. Reviewer authority and the revocable active-review register remain operator-owned, and neither exists. A candidate this command emits is a proposal and carries no trust.

Of the three activation prerequisites above, this amendment provides only the caller's code path. Provisioning the observation key and authorizing a trusted caller remain operator decisions.
