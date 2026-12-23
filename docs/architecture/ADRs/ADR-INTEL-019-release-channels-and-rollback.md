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
