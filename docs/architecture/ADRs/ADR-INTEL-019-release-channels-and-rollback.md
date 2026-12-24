# ADR-INTEL-019: Release channels retain previous known-good packs
- Status: Accepted
- Phase: INTEL-P5
## Decision
Defense packs may enter experimental, shadow, or stable channels.
Channel indexes identify an explicit active version and previous known-good
version. Shadow and stable publication require rollback metadata.
Rollback activates the previous immutable pack. It never recompiles or mutates
an existing pack.

## Amendment 1, 2026-12-23: the experimental channel publishes by itself

The Founder, on hearing that somebody would still start every publication:
"Publishing a pack would still be started by hand??", after "i want the defense
packs flowing asap". `.l9/publication-contract.yaml` asks for a person on the
`stable` channel only, so nothing required it. No schedule had been written.

`publish-defense-pack.yml` now also runs every day at 12:43Z, after
`l9-deploy`'s nightly corpus ingest. It takes the snapshot of the last 36 hours
and compiles it with this repository's current code. It publishes the next
experimental version only when a rule qualifies that the newest experimental
pack does not carry.

- **People decide what may ship; the schedule decides when.** A pack carries
  only rules on the reviewed list `SDK_RULE_REFERENCES` in
  `compilation/regression.py`, and only after their held-out examples ran.
- **It only adds.** When a published rule no longer qualifies, the run fails and
  names it. Automatic retirement stays prohibited. To withdraw a rule, take it
  off that list and publish by hand.
- **Shadow and stable never publish this way.** They need a request that names
  the snapshot, the version and the channel.
- **To stop it,** disable the workflow, or remove its `schedule`.

## Amendment 2, 2026-12-24: a scheduled run reports its outcome

The run of 2026-12-24 ended green, published nothing and compiled the snapshot
of 2026-12-23, because that night's ingest had failed. Nothing in the run said
so. Amendment 1's 36 hours stand: an earlier snapshot is still compiled, and a
rule it qualifies is still published.

- **Three outcomes.** `published`, `nothing_new_qualified` and `stopped`, in the
  run summary, the job's outputs and `evidence/publication-outcome.json`. Only
  the third is a failure of publication.
- **Tonight is today's UTC date.** The ingest starts at 11:17Z and this job at
  12:43Z. The run records `snapshot_night` (`tonight`, `earlier`, `none`, or
  `named` for a request made by hand) and `ingest_tonight` (`kept_snapshot`,
  `no_snapshot`, `failed`, `running`, `missing`).
- **A scheduled run without tonight's snapshot ends red,** at the step
  "Tonight's ingest kept a snapshot", after everything else has run. An ingest
  that succeeded today and kept no snapshot counts as no snapshot: the run
  cannot tell that from a snapshot that was lost.
