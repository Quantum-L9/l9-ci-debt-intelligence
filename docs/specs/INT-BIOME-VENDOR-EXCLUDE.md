# INT-BIOME-VENDOR-EXCLUDE — exclude verbatim Resolver fixtures from Biome

Campaign CI-CONSTELLATION-OPERATIONAL-CONVERGENCE v4, amendment A3. Coordinator
rulings: CTO ANSWER INTEL-129-BIOME (scope) and S-129-ANS-2 (option C: a
separate one-file lane that merges before #129). Base: `main` `31a8da7`.

## Change

One entry appended to `files.includes` in `biome.json`:

```text
!tests/fixtures/producers/resolver-feedback-fw-d8/resolver-989def3
```

No other Biome rule, path or setting changes.

## Why

PR #129 (INT-FW-D8-CONSUMER) vendors six of the Resolver's own
`failure.mechanism` contract fixtures from `Quantum-L9/l9-ci-debt-resolver`
`989def385b1a49e450163bec87627a2c962ea705` into that directory.
`PROVENANCE.json` records each file's source sha256, and the auditor criterion
on #129 (`52b90c0`) requires the bytes on disk to be the Resolver's exact
bytes. Biome owns `.json` here and would reformat them (it collapses short
arrays), so the two requirements cannot both hold unless the directory is
excluded from Biome. `CONTRIBUTING.md:58-59` sanctions exactly this route:
extra Biome excludes are appended to `files.includes` only.

The exclusion covers only verbatim third-party bytes. Every Intelligence-
authored fixture of #129 stays Biome-owned.

## Spelling

The entry uses Biome's folder form, without a trailing `/**`. Biome 2.5.8
reports the `/**` spelling as `lint/suspicious/useBiomeIgnoreFolder` ("since
2.2.0 ignoring folders doesn't require the trailing /**"); both spellings
exclude the same files, and the folder form adds no diagnostic.

## Order

Merge order (S-129-ANS-3): #132 (INT-MECH-REDACT), then this PR, then #129.
The directory does not exist on `main` until #129 lands; excluding an absent
path changes nothing for the current tree.

## Evidence

- `biome ci` over the changed files (`biome.json`, this spec): clean.
- Whole-tree `biome ci` on `main` `31a8da7` fails on 28 pre-existing files
  outside this change; with this change the failing set is identical.
  Those are outside this lane's scope.
