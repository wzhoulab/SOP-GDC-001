# v1.2.0 Stage D release record

Authority: Issue #8; Stage A/B/C accepted, with Stage C reviewer acceptance in
Issue #7. Adopted instruction basis: BENEDICT
`3081ead99eb349053aca5753caf92fc9a294c239`.

## Accepted input identities

- Previous Formal/main: v1.1.0 / `f1206efe321490265479bf3841d46d3f875bf182`.
- Previous Formal archive SHA-256: `7cd12d9955a34a68b9dd44ecbea56349e28cdb939563a38f9a2d105df6e8497f`.
- Stage D base: `c7e2fd02cd5a0e0cddecfb7336043ac0fc54faee`.
- Qualified product source: `83a9611382283575f640856d3c0e1d34215e5dbf`.
- Historical Stage C candidate SHA-256: `df316ec779627cadb8baa9bbc28f5efa7d1e72a039c514fa7e44efbc428a0230`.

## Bounded consistency corrections

README, CHANGELOG, AGENTS and validation navigation now describe completed
v1.2.0 qualification and the release/upgrade route rather than obsolete Stage B
candidate or pending macOS wording. Clinical receptor and published PAM50 stay
separate; PAM50 is explicitly not recalculated. Historical upgrade/release
records remain intact. Lifecycle and builder comments use accurate release
wording. No executable scientific, lifecycle or platform behavior changed.
No new reference, dependency, schema, support claim or scientific download.

Only distributed README and lifecycle comment bytes change relative to the
qualified source. The final archive therefore receives its actual new digest;
the Stage C candidate digest remains historical, not a target for Formal bytes.

## Evidence inheritance

Inherited for untouched behavior: v1.1.0 WSL 33/33 TCGA qualification;
`../stage-c-v1.2.0/STAGE_C_REPORT.md` and its linked WSL and macOS records,
including real release-46 BRCA reconstruction, accepted-result compatibility,
CORE_REUSE, both subtype systems' publication/reuse/no-op, complete 1106-Primary-
Tumor audit, and native macOS arm64 build/install/lifecycle/CHOL/reuse/parser/
annotation evidence. No prior evidence or accepted conclusion is replaced.

## Focused verification before source freeze

Native Apple Silicon arm64, macOS 15.7.7 / 24G720, native Python 3.12.4.
Existing suites passed: lifecycle 27/27, platform 8/8, management 13/13
(48/48 total). These cover build/inventory, installation identity, upgrade/
rollback/no-clobber, runtime dispatch and management surfaces. `git diff --check`
passed. No test expectation was changed.

The engine remains SHA-256
`3a756313e0688df4ec2bb0824904ccd6d00d35aec09993f72bafc63c9a5306f0`.
VERSION, engine, launchers, python helpers, resources, runtime declarations,
licenses and legacy inventory have no diff from the qualified source; the
lifecycle diff is one comment only. Validation paths for Stage C, both platform
records, Stage D notes and this record exist. Historical evidence was not edited.

## Release execution record location

This immutable source-freeze record precedes publication. v1.1.0 remains Current
Formal until mandatory published-asset verification succeeds. Build/consumer
results and remote identities are recorded in the final Issue #8 handoff and
the post-publication version of this record on `work/v1.2.0-stage-d`.
Post-publication evidence-only commits do not retag or alter the frozen release
source/main tree or its archive. This source record is not a Formal designation
or self-acceptance of qualification.
