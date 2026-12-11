# ENROLL-5 — l9-ci-debt-intelligence: enroll in Core's centralized release engine

Brief-SHA256: 4ef30f93119aee465bb5fcd6a675c93828ab623670d7c057ef5598155fa7af22
Campaign: rem-ci-meta-topo (activation step) · Lane: ENROLL-5 · Repository: Quantum-L9/l9-ci-debt-intelligence

## Objective

Enroll this repository in Core's existing consumer release engine
(`Quantum-L9/l9-ci-core` `tools/l9_release`, schema `l9.release/v1`) by
declaring `.l9/release.json`. No version bump, tag, Release or publication is
part of this change.

## Engine revision

All engine evidence is taken at Core
`c11817bc2113472037ee8c1716337f841f8f203f` (CTO ANSWER R-44).

## Acceptance criteria

1. `.l9/release.json` matches Core's documented schema
   (`tools/l9_release/release.schema.json`, `docs/RELEASING.md` §1) and the
   python-uv example `docs/release/examples/l9-constellation-topology.release.json`,
   both at Core `c11817bc`.
2. `l9 release DRY_RUN=1` passes at the PR head (output cited in the PR).
3. `CHANGELOG.md`, where added, reflects only existing tags and history.
4. A retired release workflow is removed only after the dry run proves the
   engine path.
5. No existing test, assertion or coverage is removed, skipped or weakened, and
   every required and non-required check on the PR head is green.
