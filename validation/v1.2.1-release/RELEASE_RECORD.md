# v1.2.1 release record (Issue #10)

Authority: Issue #10. Accepted implementation:
`ded6ee90ff1947232c78a4fccb9f4fe621ab4054`; Issue #9 evidence tip:
`1caeafa04946a39b15d95227dd751ed1ebdc51e4`; reviewer acceptance: Issue #9
comment `5932203910`. Adopted BENEDICT revision remains
`3081ead99eb349053aca5753caf92fc9a294c239`.

## Accepted inputs

- Previous Formal: v1.2.0, main
  `7f70b0f1ed2fecd5dde8908066aafe00b5daf93c`.
- v1.2.0 archive SHA-256:
  `e402121cff3d21cc9f60946201b692cfccadb0c723bb092510b2a0737f2aabfe`,
  re-downloaded from the v1.2.0 GitHub Release and verified before it was used
  as the trusted DTT input source.
- Accepted v1.2.1 implementation `ded6ee90...`: no product-source, test, build,
  or lifecycle byte changed after it.
- Evidence tip `1caeafa...`: `validation/v1.2.1-maintenance/MAINTENANCE_RECORD.md`
  only.
- Release documentation commit on `work/v1.2.1-release`:
  `0b8c9db4e9918a346bf32ac5bbf581e38cbd9afd`.
- WSL2 x86_64 and native macOS arm64 qualification: 123/123 each at
  `ded6ee90...`.

## Release source and integration

- Release source: the `work/v1.2.1-release` commit that contains this record,
  a validation-only addition on top of `0b8c9db`; the bundled bytes are
  identical to `0b8c9db`.
- Integration route: normal non-force fast-forward of `main` from `7f70b0f...`
  to that release-source commit (ancestry-preserving; no history rewrite).
- Annotated tag `v1.2.1` is created at that exact commit.

The exact release-source, tag-object, and peeled commit SHAs, the GitHub
Release URL, and the published-asset readback are recorded in the
post-publication update of this record and in Issue #10's final comment; this
source-freeze record precedes publication and is not by itself a Formal
designation.

## Deterministic bundle identity

Build command (WSL2 x86_64):

```bash
python3 -B scripts/build_bundle.py \
  --output <dir>/SOP-GDC-001-v1.2.1.tar.gz \
  --dtt-wsl2-x86-64 <verified-v1.2.0-payload>/dtt-wsl2-x86-64 \
  --dtt-macos-arm64 <verified-v1.2.0-payload>/dtt-macos-arm64
```

DTT inputs were extracted from the verified Formal v1.2.0 archive after its
SHA-256 matched `e402121c...`; the extracted payloads matched the frozen
identities `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`
(DTT 2.3.0, wsl2-x86_64) and
`c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`
(macos-arm64). GENCODE v36 table `ae202ea4...` and provenance `0cbb3091...`
are unchanged repository resources.

- Formal archive: `SOP-GDC-001-v1.2.1.tar.gz`
- Formal archive SHA-256:
  `e3a140a2aa4feacc6e32114023ca4a1ec8098740a29a2e539840eaeb286d0101`
- Sidecar: `SOP-GDC-001-v1.2.1.tar.gz.sha256`, content
  `e3a140a2aa4feacc6e32114023ca4a1ec8098740a29a2e539840eaeb286d0101  SOP-GDC-001-v1.2.1.tar.gz`
- Determinism: two independent builds from the frozen release-source tree
  produced byte-identical archives (`cmp` clean, identical SHA-256).
- Internal `SHA256SUMS`: 19 entries, `sha256sum --check --strict` clean.
- `RELEASE_MANIFEST.json`: manifest format 2, product `SOP-GDC-001`,
  `sop_version` 1.2.1, archive root `SOP-GDC-001-v1.2.1`, complete inventory,
  GENCODE table with 60,660 data rows, and both platform DTT identities above.
- `VERSION` inside the archive: `1.2.1`; engine
  `engine/SOP_GDC_001_v1.2.1.py`; both DTT payload hashes in the archive match
  the frozen identities.

## Pre-release consumer verification (WSL2 x86_64)

Isolated HOME directories only; no everyday installation or real result tree
was touched.

- Fresh install from the exact archive: `./SOP-GDC-001 --install` installed
  1.2.1; `--version` printed `SOP-GDC-001 1.2.1`; `--status` reported active
  release 1.2.1, available releases 1.2.1, platform wsl2-x86_64, state HEALTHY;
  `--doctor` reported PASS and verified both DTT payload identities.
- Upgrade from an installed v1.2.0 using the installed command and the exact
  archive plus sidecar: `--upgrade --from ...` printed
  `Upgraded: SOP-GDC-001 1.2.0 -> 1.2.1`; `--status` listed available releases
  `1.2.1, 1.2.0` (predecessor retained); `--doctor` reported PASS.
- `--rollback` returned to 1.2.0; reactivation from the same verified archive
  printed `Reactivated: SOP-GDC-001 1.2.0 -> 1.2.1` with status HEALTHY.

## Focused release-stage checks

No executable, test, build, or lifecycle byte changed after `ded6ee90...`
(`git diff --name-only` over product, test, build, and lifecycle paths is
empty). Release-surface suites rerun on WSL2 x86_64: `test_sop_gdc_001.py`
38/38, `test_stage5_lifecycle.py` 27/27, `test_stage6_platform.py` 8/8,
`test_stage7_management.py` 13/13 (86/86), all OK.

## Inherited evidence

- Issue #9 WSL2 x86_64 and native macOS arm64 123/123 qualification at the
  exact implementation `ded6ee90...`.
- Accepted v1.2.0 Stage C/D scientific, BRCA, DTT, GENCODE, lifecycle, WSL,
  and native macOS evidence, and v1.1.0 33/33 acquisition evidence, for the
  responsibilities that did not change.

No scientific reacquisition occurred; no expression or annotation data was
acquired for this release.

## Post-publication verification (2026-10-01)

Published under Issue #10 after the source freeze. This evidence-only update is
committed on `work/v1.2.1-release`; it does not alter `main`, the annotated tag,
or the published archive.

### Release identities

- Release source / `main` / tagged commit:
  `b7efa90e30b37dbfcc8aa6380a464d398f45d169`
- Integration route: non-force fast-forward of `main` from
  `7f70b0f1ed2fecd5dde8908066aafe00b5daf93c` to the release-source commit; the
  remote `main` readback equals the release source.
- Annotated tag `v1.2.1` object:
  `ba51105701f8e17491d9693eac5ff9167a0b067d`
- Peeled tag commit:
  `b7efa90e30b37dbfcc8aa6380a464d398f45d169`
- Release URL: `https://github.com/wzhoulab/SOP-GDC-001/releases/tag/v1.2.1`
- State: normal release, non-draft, non-prerelease; `Latest` points to v1.2.1.

### Published assets

| Asset | Size (bytes) | SHA-256 |
| --- | --- | --- |
| `SOP-GDC-001-v1.2.1.tar.gz` | 33206075 | `e3a140a2aa4feacc6e32114023ca4a1ec8098740a29a2e539840eaeb286d0101` |
| `SOP-GDC-001-v1.2.1.tar.gz.sha256` | 92 | `c62e885595f3c27f56af841fa80fbeb4c294acd5fa4e1b718aa0ff6f20a9c729` |

The GitHub API reports the same archive digest
(`sha256:e3a140a2...`) and sidecar digest (`sha256:c62e8855...`) for the
published assets.

### Remote consumer verification

The repository is private, so unauthenticated web asset URLs return 404 by
design; the actual consumer route is the authenticated GitHub client. Verified
through the published Release with the official GitHub CLI:

- `gh release download v1.2.1` (archive and sidecar) followed by
  `sha256sum --check --strict` on the sidecar: OK.
- The downloaded archive is byte-identical to the verified release build
  (`cmp` clean, archive SHA-256 `e3a140a2...`).
- Extracted archive: internal `SHA256SUMS` `sha256sum --check --strict` clean
  (19 entries); `RELEASE_MANIFEST.json` format 2, product `SOP-GDC-001`,
  `sop_version` 1.2.1, archive root `SOP-GDC-001-v1.2.1`, 60,660 GENCODE rows.
- Isolated-HOME install from the remote-downloaded archive:
  `./SOP-GDC-001 --install` installed 1.2.1; `--version` = `SOP-GDC-001 1.2.1`;
  `--status` = active 1.2.1, platform wsl2-x86_64, state HEALTHY;
  `--doctor` = PASS.

### Historical preservation

- Remote tag object SHAs unchanged: v0.1.0 `3fd77f2c...`, v1.0.0 `99ce56ef...`,
  v1.1.0 `03f8246f...`, v1.2.0 `0919f299...`.
- v1.2.0 Release assets unchanged; the v1.2.0 archive digest read back as
  `e402121cff3d21cc9f60946201b692cfccadb0c723bb092510b2a0737f2aabfe`, the
  accepted pre-release identity.
- v1.1.0 and v1.0.0 Releases and their archives/sidecars remain present and
  were not modified.

### Formal state

Current Formal is **v1.2.1**, established by the annotated tag and the
same-Release archive/sidecar above. `main` equals the tagged release source
`b7efa90...`. v1.2.0, v1.1.0, and v1.0.0 remain preserved historical Formal
releases.

## Limitations

- Recovery covers catchable interruption only; uncatchable `SIGKILL`, host
  power loss, and arbitrary filesystem crash consistency are outside the claim.
- Byte-identical no-op correctness is preserved; temporary copy/rebuild
  performance optimization remains deferred.
