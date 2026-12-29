# Changelog

Release notes for `l9-ci-debt-intelligence`. Each release has a dated
`## X.Y.Z - YYYY-MM-DD` section, read by Core's release engine
(`Quantum-L9/l9-ci-core` `tools/l9_release`).

## Unreleased

### Added

- **A feedback event may state the stage it was observed in.** The Resolver
  consumer view admits an optional `observed_stage` (`pull_request`,
  `merge_group`, `push`, `schedule`, `manual`). Recurrence, co-occurrence,
  effort and rule effectiveness count default-branch observations only, which
  for every event so far is all of them. Pre-merge observations are counted
  beside them in `stage-recurrence-report.json`, written only when a stage is
  stated (ADR-INTEL-037). An event without the property, and a corpus without
  one, keep their identities. The deployed ingress must run this before any
  producer emits the property.
- **The ingress turns LSP events into effectiveness outcomes.**
  `serve-feedback-ingress` takes `--outcomes-root` and `--pack-catalog`, both or
  neither. Each LSP event the corpus commits then goes through the existing
  materializer while its document is in hand, because the corpus keeps only a
  hash and the LSP deletes its copy once acknowledged (ADR-INTEL-036). If the
  catalog or the store is unavailable the ingress answers 503 and the producer
  keeps the batch. The response and one stderr line per batch report counts and
  refusal reasons. No event is retained, and event retention is still missing.
  Without the two options nothing changes. A stored outcome that holds other
  content under the same identity now refuses that one event as
  `outcome_identity_collision` instead of ending the command.
- **A measurement of what a shipped rule changes in merged changes.**
  `effectiveness/prevention.py` reduces one SDK finding bundle, classified
  against the change's first parent, to an `l9.change-observation/v1`, and a set
  of them to an `l9.prevention-measurement/v1`: new occurrences per 100
  evaluated changes before and after the ship time. A change without a complete
  evaluation is unknown, never zero, and no comparison is stated below 20
  evaluated changes in each window. There is no command-line entry yet.
- **A corrected warning is counted, as its own outcome class.** The language
  server's `rule_outcome` / `finding_resolved` event was stored in the corpus
  and refused by `materialize-outcomes` as `event_type_not_an_outcome`. It now
  becomes the outcome class `finding_resolved`, the one class added to
  `l9.effectiveness-outcome/v1` (ADR-INTEL-035, founder decision of
  2026-12-24). An effectiveness report carries it as `resolved_finding_count`
  per rule and per pack. It is never a prevention or an acceptance, and it is
  in no other count, ratio, sample size, recommendation or drift state. Every
  other rule outcome is refused as `rule_outcome_without_an_outcome_class`.
  Not built: nothing retains delivered LSP events and no assembled pack is on
  the ingest host, so the nightly ingest still materializes no outcomes.

### Changed

- **CI installs from `uv.lock`.** `make setup` and every workflow, the signed
  publication included, ran a fresh `pip` resolution, so two runs of one commit
  could test different versions. They now run `uv sync --locked`, which fails
  when the lock is stale. `requirements/snapshot.txt` and
  `requirements/publication.txt` are no longer installed; a test holds the lock
  to their floors. The mypy pin stays in `requirements-ci.txt`.
- **A scheduled publication says what it did, and a missed ingest is not a
  quiet night.** A run that published nothing ended green with one line, and
  it took any snapshot of the last 36 hours without saying whose night it was,
  so on 2026-12-24 a green run hid that the night's ingest had failed.
  `publish-defense-pack.yml` now reports `published`, `nothing_new_qualified`
  or `stopped`, and whether its snapshot is tonight's, in the run summary, the
  job's outputs and `evidence/publication-outcome.json`. A scheduled run whose
  snapshot is not from today's ingest ends red at the step "Tonight's ingest
  kept a snapshot". Nothing new qualifying on tonight's snapshot stays green.
  The gate report is uploaded with the evidence.
- **The publish workflow reads the snapshot itself.** `publish-defense-pack.yml`
  takes `snapshot_commit`, `snapshot_path` and `snapshot_sha256` and reads the
  archive from the private `l9-deploy` repository, where the corpus ingest's
  evidence is kept. `snapshot_release_tag` is gone: it needed a person to attach
  the archive to a draft release.

### Fixed

- **A defense pack is published only on gates that were checked.** The
  publisher wrote nine of the ten release gates as a constant `true`, and
  `rollback_available` was true on the experimental channel with no previous
  pack. Every gate is now decided from evidence on disk as `met`, `not_met` or
  `unknown`, and a manifest is written only when all ten are met. The decision
  is written beside the manifest as `<manifest stem>.gate-report.json`, on
  refusal too. An experimental publication started by hand now needs
  `previous_release_tag`, as the contract always required. The manifest keeps
  its shape. `verify-defense-pack` also refuses a manifest that omits a gate.
- **An explicit valid-finding disposition is an accepted diagnostic, and a
  reverted quick fix is a reverted quick fix.** No language-server event could
  reach `diagnostic_accepted` or `quick_fix_reverted`, so a rule's prevention
  ratio and quick-fix revert ratio could only read zero or be absent. The
  materializer now maps the producer's `valid_finding` disposition to
  `diagnostic_accepted` and its `edit_reverted` quick-fix outcome to
  `quick_fix_reverted`. Both are statements the producer made; nothing is
  inferred. Every other disposition and quick-fix outcome is still refused, so
  a resolved finding is not counted as an acceptance. Not covered: the
  language server has no event for a finding that an agent corrected with no
  explicit verdict (`rule_outcome` is declared in its contract and never
  emitted), so that case still records exposure only.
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
