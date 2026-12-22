# Changelog

Release notes for `l9-ci-debt-intelligence`. Each release has a dated
`## X.Y.Z - YYYY-MM-DD` section, read by Core's release engine
(`Quantum-L9/l9-ci-core` `tools/l9_release`).

## Unreleased

### Fixed

- **A rebuilt Resolver feedback event is a duplicate delivery, not a second
  corpus record.** The Resolver stamps `occurred_at` when it builds an event,
  and the event id does not cover it. The build time was inside the stored
  payload, so the payload hash, and with it the corpus record id, changed on
  every rebuild of one event. It is now carried once, on the envelope as
  `event_time` (ADR-INTEL-006; INTEL-P1 "Never include arrival time in corpus
  record identity"), as `generated_at` already is for SDK bundles (#190).
  Record ids of Resolver feedback events differ from 0.2.0.
- **Analytics no longer count a corrected record beside its replacement.**
  `load_observations` skips a snapshot row whose `superseded_by` is set, as
  `effectiveness.outcomes` already does.

## 0.2.0 - 2026-12-11

First tagged release. No `vX.Y.Z` tag existed before this one, so this section
covers the repository history from its initial commit (2026-07-02) through the
version declared in `pyproject.toml`.

### Added

- Consolidated INTEL-P0–P6 intelligence build: corpus ingestion, snapshots,
  analytics, compilation, publication and effectiveness pipelines with their
  contracts under `.l9/`.
- Deterministic historical CI mining MVP; the miner fetches the job logs GitHub
  serves and records mining evidence (#65, #150).
- Reachable SDK producer with redaction, and projection of mined repair history
  onto learning observations (#62, #71).
- LSP telemetry batch ingestion (#113) and gzip telemetry decoding with a
  decompressed-size bound (#125).
- Effectiveness: Outcomes materialized from committed corpus events (#122).
- Compilation: evidence-selected SDK rule references (#126); canonical rule
  attribution only from an SDK finding-bundle pair (#151).
- Ingestion qualifies Resolver FW-D8 additions in the feedback consumer (#129).
- `check-pseudonym-join` fails closed unless both repository-pseudonym keys
  align (#137).
- Publication of the `checksums.json` shape its consumer reads (#72), and a
  publish workflow that stages its compilation as a draft release asset (#145).

### Fixed

- Redaction: snapshot ids (#66), cleartext `failure.mechanism` owner and
  `evidence_ref` (#132), quarantine stores a redacted envelope only (#140), and
  no raw repository identity reaches a snapshot (#146).
- One key may no longer serve both pseudonym roles (#63); phantom producers are
  marked planned and refused at ingestion (#50).
- Defense-pack semver regex (#60); outcome records published atomically (#124);
  candidate scoring joined to the rule's own repair evidence (#67); historical
  mining no longer quarantines GitHub object ids (#73) and corrects an
  algorithm replacement instead of claiming twice (#69); a refused bundle pair
  is reported in the receipt rather than raised (#152).

### Changed

- Strict mypy gate and consolidated ruff configuration (#6); dependency
  updates (ruff, cryptography, duckdb, pyarrow).
