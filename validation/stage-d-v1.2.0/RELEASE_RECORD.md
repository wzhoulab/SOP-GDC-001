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

## Frozen release and deterministic build

- Exact release source and remote main:
  `7f70b0f1ed2fecd5dde8908066aafe00b5daf93c`.
- That source was non-force pushed to `work/v1.2.0-stage-d` and read back exactly
  before building. Main was re-fetched and remained the expected v1.1.0 baseline;
  normal non-force fast-forward integration preserved accepted Stage A/B/C/D
  ancestry. Integration introduced no new source or payload bytes.
- Two independent executions of the established `scripts/build_bundle.py` at
  that exact source produced byte-identical archives (`cmp` PASS).
- Final archive: `SOP-GDC-001-v1.2.0.tar.gz`, 33,202,366 bytes.
- Final archive SHA-256:
  `e402121cff3d21cc9f60946201b692cfccadb0c723bb092510b2a0737f2aabfe`.
- Exact sidecar contents:

```text
e402121cff3d21cc9f60946201b692cfccadb0c723bb092510b2a0737f2aabfe  SOP-GDC-001-v1.2.0.tar.gz
```

Sidecar SHA-256:
`cc66b4193bdce77412562c9b898a71beacefc5009083ae11b5a84c5290343b2c`.
`check_archive.py` passed for local and downloaded archives: all 19 internal
SHA256SUMS entries, 20 manifest inventory entries, full payload/source equality,
manifest format 2/version 1.2.0/minimum Python 3.11/platform declarations.
RELEASE_MANIFEST SHA-256:
`9f035eeb54e3ca42547c5fbfa31f10b939c3b7cd4276856f5d4b31e15de20dd2`.
Engine SHA-256 remains the qualified identity recorded above.

Pinned DTT 2.3 binary SHA-256:

- WSL2 x86_64: `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`.
- macOS arm64: `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`.

GENCODE v36 table: 60,660 data rows, SHA-256
`ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`;
provenance SHA-256
`0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`.
Supported profiles remain WSL2 x86_64 and native macOS arm64 (macOS >=14),
Python >=3.11. Native Doctor executed macOS DTT and confirmed version 2.3;
foreign WSL payload was hash-verified, not executed on macOS.

Direct archive comparison against the historical Stage C candidate found only
four changed members: README, the lifecycle comment, and their generated
RELEASE_MANIFEST/SHA256SUMS identities. Every other member is byte-identical.
The new Formal digest is intentional; `df316ec7...` is preserved as Stage C
history. Inherited scientific/platform evidence remains applicable.

## Consumer and lifecycle checks

Pre-release archive installed through its bundle-root entry into a new isolated
HOME: version `SOP-GDC-001 1.2.0`, Doctor PASS, status active 1.2.0 /
macos-arm64 / HEALTHY, help consistent with release docs, installed manifest
and every lifecycle-mapped payload exactly matched the archive.

A separate fresh HOME installed authentic Formal v1.1.0 and exercised its
installed archive route: 1.1.0 -> final 1.2.0 (HEALTHY, predecessor retained,
Doctor PASS) -> rollback 1.1.0 (Doctor PASS; accurately reported
LEGACY_ACTIVE_PLATFORM_SUPPORT_NOT_ASSERTED) -> exact 1.2.0 reactivation
(HEALTHY) -> ALREADY_CURRENT. The already-current check left installation
manifest bytes unchanged. Everyday installation and research data were untouched.

## Annotated tag and normal GitHub Release

- New annotated tag: `v1.2.0`; tag-object SHA
  `0919f2998792840de45796567e07c461f17ef8d2`.
- Peeled release commit:
  `7f70b0f1ed2fecd5dde8908066aafe00b5daf93c`, equal to remote main.
- Only the intended new tag was pushed; both refs were read back exactly.
- [Release](https://github.com/wzhoulab/SOP-GDC-001/releases/tag/v1.2.0),
  Release ID 400635716, published 2026-10-01T03:51:56Z; non-draft,
  non-prerelease; visible through the normal latest-Release route.
- Archive asset ID 602378786: `SOP-GDC-001-v1.2.0.tar.gz`.
- Sidecar asset ID 602379329: `SOP-GDC-001-v1.2.0.tar.gz.sha256`.
- Exactly those two product assets were uploaded. Reviewed English notes are
  `RELEASE_NOTES.md`; the published body adds exact asset names/archive digest.

## Published-asset readback and Current Formal

Both assets were independently downloaded from the actual published Release
using the established authenticated GitHub Release asset API consumer route
(credentials retained only in memory; redirect authentication stripped).
Archive and sidecar SHA-256 matched the full identities above; downloaded bytes
also matched local frozen assets exactly. Sidecar, 19/19 internal checksums,
20-entry RELEASE_MANIFEST, version/platform/reference/engine identities and
source equality all passed again.

The downloaded archive installed into another new isolated native macOS HOME.
Installed version 1.2.0, Doctor PASS (native arm64/Rosetta state 0), status
HEALTHY / macos-arm64, help and installed manifest/payload identity passed.
The documented installed `--upgrade --from` route against the actual downloaded
archive reported ALREADY_CURRENT. The real 1.1.0 upgrade/rollback check above
used byte-identical final archive contents.

After those mandatory consumer checks succeeded:
**Current Formal = SOP-GDC-001 v1.2.0.**
Main, exact release source, annotated tag/peeled commit, normal Release, archive,
sidecar, documentation, and installed version are consistent. This transition
uses Issue #8's explicit authority, not qualification self-acceptance.

## Preservation, record location and limitations

Protected historical refs read back unchanged:

- v1.0.0 tag-object `99ce56ef81831c7a134da5ad1b63b17a83181d34`, peeled
  `4fcef41ac38958d6ab692d9e7ba9f5223b1d9cbd`.
- v1.1.0 tag-object `03f8246f5b438ada691a1523c52d15fee0092df7`, peeled
  `f1206efe321490265479bf3841d46d3f875bf182`.

Historical Release IDs/bodies/visibility, asset IDs/names/sizes/full SHA-256 and
asset creation/update times compared unchanged against the pre-Stage-D readback.
v1.0.0 archive digest remains
`89dd97b594c4396a2634c289fec0b78186804166886c94f9e77e1a950b86a869`;
v1.1.0 archive digest remains the baseline above. Accepted historical evidence
is unchanged, including the complete Stage C directory at the Stage D base.

This post-publication record is an evidence-only follow-up on
`work/v1.2.0-stage-d`; it does not change main, the frozen release source,
annotated tag, or distributed payload. The immutable record at the release
commit deliberately predates publication; final public closeout is on Issue #8.

No mandatory release requirement remains blocked. Product limitations remain
TCGA-only/single-project, BRCA-only independent subtype pilot, Primary-Tumor-only
subtype matrices, pinned annotation requirement on first subtype publication,
and the existing supported platform/runtime boundary. No normalization, batch
correction or downstream analysis is added. No full scientific rerun was
required for the documentation/comment-only impact. No v1.3.0 or unrelated next
stage was begun.
