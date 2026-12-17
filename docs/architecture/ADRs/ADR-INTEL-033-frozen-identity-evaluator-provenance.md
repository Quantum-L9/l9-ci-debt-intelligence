# ADR-INTEL-033: Should frozen identities carry evaluator provenance?

- Status: Proposed
- Date: 2026-12-17
- Decider: repository owner (this record states the question; it decides nothing)

## Context

A compilation's identity hashes the provenance of the SDK that evaluated it:
`src/l9_debt_intelligence/compilation/builder.py` puts
`"evaluator_provenance"` (the installed `l9-ci` version and commit, from
`installed_sdk_provenance()`) into the document behind `compilation_id`. A
defense pack also records the SDK pin `uv.lock` names
(`compilation/regression.py` `locked_sdk_pin`). The pack id follows both.

So every SDK pin move changes `compilation_id` and `pack_id`, even when the SDK
release changes nothing about evaluation. l9-ci v2.3.0 to v2.4.0 (#175) is that
case: it touched the SDK's version and its integration observation modules,
not evaluation. Yet `tests/compilation/test_frozen_lsp_pack_lineage.py` began
failing two frozen-identity assertions (`pack_969fc9d1…` expected,
`pack_a30e4dcc…` emitted; only `compilation_id` differed in the lineage).

The frozen values are owned elsewhere. They are recorded in l9-ci-debt-lsp
`tests/fixtures/packs/test-only-frozen/PROVENANCE.json`, and that fixture's
archive was signed once with a key generated for it alone and then destroyed
(CICV-Q4). The frozen pack cannot be rebuilt and re-signed.

## Interim measure (in force now)

The frozen-lineage test rebuilds the pack under the SDK pin it was recorded
under: `tests/fixtures/frozen-sdk-pin/recorded-uv.lock` (the lock before #175,
byte for byte) and the `l9-ci` commit it names, in an environment private to
that test (`tests/compilation/frozen_sdk_pin.py`). The rest of the suite runs
on the locked SDK. No source, hash, frozen value or assertion changed. This is
option 3 below, adopted for the test only and pending this decision.

## Question

Should a frozen identity bind the evaluator that produced it?

## Options

1. **Re-freeze on every SDK move.** Keep provenance in the identity and update
   the frozen values whenever the pin moves. Constraint: the frozen values
   mirror the signed l9-ci-debt-lsp fixture, whose signing key no longer
   exists, so the LSP's pack and this repository's frozen values would diverge
   or the LSP fixture would have to be replaced with a newly signed one.
2. **Remove evaluator provenance from the compilation identity.** Identity then
   reflects only what was compiled. This changes the hashing scheme: every
   existing compilation and pack id changes once, including the frozen
   fixture's, with the same signed-fixture constraint as option 1. Provenance
   would remain recorded beside the identity rather than inside it.
3. **Keep provenance in the identity; reproduce frozen identities under their
   recorded pin.** Every frozen identity carries the SDK lock it was recorded
   under and is rebuilt only in that environment (the interim measure, made
   permanent). The signed fixture stays valid. Cost: the recorded SDK commit
   must stay installable, and the frozen test proves reproducibility under the
   old SDK, not under the current one.

## Consequences

Undecided. Until the owner accepts an option, the interim measure stands and
no identity scheme change is made.
