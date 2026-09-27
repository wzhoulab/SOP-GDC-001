# Stage C macOS arm64 continuation checklist

Execution update (2026-09-27): this historical checklist has now been executed
on native macOS; see [macos/REPORT.md](macos/REPORT.md). The original handoff
conditions below are retained for traceability, not a current missing-hardware
claim. Reviewer acceptance remains separate.

Status: the WSL2 x86_64 Stage C scope is accepted at
`0977cf0ddd1d38e481859c6551375b69fe8b27de` on `work/v1.1.0-stage-c`
(issue #3 acceptance comment 5858086239). No usable macOS route exists in the
execution environment, so the macOS arm64 revalidation required by issue #3 §6
is **not executed** and dual-platform completion is not claimed. Complete this
checklist on a native Apple Silicon host (macOS 14 or newer, native arm64
Python >= 3.11; Rosetta and Intel hosts are not supported) before any
dual-platform claim is made. Accepted WSL evidence may be inherited where the
candidate and relevant behavior remain unchanged; any actual Mac-discovered
payload change requires proportionate impact-based revalidation.

## Candidate identity

- Archive: `SOP-GDC-001-v1.1.0.tar.gz`, SHA-256
  `cf5d2b4e5c82c9212aacd4e01f722eb6f7f039dd2a364fe58efef8828c0a9eb6`, built from
  source commit `ee435c7850ba96612ad6f152965fc7f6f809b95c` (release manifest
  format 2). Bundled DTT: `wsl2-x86_64` SHA-256
  `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96` (2.3);
  `macos-arm64` SHA-256
  `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`.
- The only recorded copy of the archive is in the WSL validation space, which
  is a WSL-local path and **not accessible from the Mac**. No v1.1.0 Release
  asset or transfer service exists; do not create one. If a legitimate
  Mac-accessible copy becomes available, prefer it, verify it with
  `shasum -a 256 -c SOP-GDC-001-v1.1.0.tar.gz.sha256`, and skip to the
  installation sections.

## Archive acquisition on macOS (deterministic rebuild)

The existing builder (`scripts/build_bundle.py`) is deterministic (fixed entry
mtime, cleared user/group, `gzip` mtime 0), so the accepted digest is
reproducible from the recorded build source and pinned inputs:

1. Clone and check out the recorded build source:

   ```bash
   git clone https://github.com/wzhoulab/SOP-GDC-001.git
   git -C SOP-GDC-001 checkout ee435c7850ba96612ad6f152965fc7f6f809b95c
   ```

   (The build source and the accepted Stage C branch differ only under
   `validation/`; check out the recorded build source for byte-exact
   reproduction.)

2. Obtain the pinned GDC DTT 2.3 distributions and extract the platform
   executables:

   - macOS input: <https://gdc.cancer.gov/system/files/public/file/gdc-client_2.3_OSX_x64-py3.8-macos-14.zip>
     — upstream SHA-256 `a1ef5d84bda8026e5eff78352ca5681d51353c146e75f476f4fed651bf1d9c04`,
     official MD5 `56cca3594fa5fb47bc8297f5b6fd0e20`; the extracted `gdc-client`
     must hash to `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`.
   - WSL2/Linux input: <https://gdc.cancer.gov/system/files/public/file/gdc-client_2.3_Ubuntu_x64-py3.8-ubuntu-20.04.zip>
     — upstream SHA-256 `5805635e5551962280589f5a59d047bde93b380c653de2b9b62460e7336c8189`,
     official MD5 `18591d74de07cdcd396dab71c52663da`; the extracted `gdc-client`
     must hash to `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`.

3. Build with absolute executable inputs (the builder verifies both DTT
   SHA-256 identities and executes the host DTT, which must report 2.3; the
   GENCODE v36 table and provenance are committed in the repository at the
   recorded commit with SHA-256 `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`
   and `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`):

   ```bash
   cd SOP-GDC-001
   python3 scripts/build_bundle.py \
     --output "$PWD/SOP-GDC-001-v1.1.0.tar.gz" \
     --dtt-wsl2-x86-64 <abs-path>/wsl2-x86_64/gdc-client \
     --dtt-macos-arm64 <abs-path>/macos-arm64/gdc-client
   ```

4. Verify the result and the sidecar the builder writes:

   ```bash
   shasum -a 256 SOP-GDC-001-v1.1.0.tar.gz
   # must equal cf5d2b4e5c82c9212aacd4e01f722eb6f7f039dd2a364fe58efef8828c0a9eb6
   shasum -a 256 -c SOP-GDC-001-v1.1.0.tar.gz.sha256
   ```

   A rebuilt archive whose digest differs is **not** the accepted candidate:
   stop and report the difference before proceeding. If a real product fix is
   needed, the payload changes: build and record a new candidate identity
   (archive digest, source commit, build basis) and revalidate the affected
   evidence on both platforms as required. A changed payload does not retain
   the old digest.

## Isolated installation

1. Use a fresh isolated Home for the direct install check, for example
   `$HOME/SOP_GDC_Validation/stage-c-mac/home-install`, exported as `HOME`.
   Unpack the bundle and run `./SOP-GDC-001 --install` from the bundle root.
   Confirm `SOP-GDC-001 --version` reports `SOP-GDC-001 1.1.0` and `--doctor`
   is PASS with platform key `macos-arm64`, the actual macOS
   ProductVersion/BuildVersion, native arm64 Python, and the macOS DTT identity
   above (the WSL DTT must not be executed on macOS).

## Lifecycle revalidation

2. Use a **second fresh isolated Home** for the first-upgrade test, for example
   `$HOME/SOP_GDC_Validation/stage-c-mac/home-upgrade`, exported as `HOME`.
   Install Formal v1.0.0 (`SOP-GDC-001-v1.0.0.tar.gz` from GitHub Release
   `v1.0.0`, SHA-256
   `89dd97b594c4396a2634c289fec0b78186804166886c94f9e77e1a950b86a869`) in that
   Home only, then perform the first upgrade from the v1.1.0 bundle root with
   `--upgrade`. Confirm `Upgraded: SOP-GDC-001 1.0.0 -> 1.1.0`, retained
   v1.0.0 release for rollback, and preserved user data. Do not install v1.0.0
   into a Home that already holds v1.1.0; that would exercise a
   conflicting/downgrade path, not the first-upgrade test.
3. Installed-archive route (any of the fresh Homes above): identical archive ->
   `ALREADY_CURRENT`; same-version archive with altered content -> refused;
   lower-version archive -> refused; rollback/exact reactivation and
   uninstallation in the isolated Home only. Reuse the generic failure
   protections according to impact instead of re-testing every failure
   combination.
4. Optional, not required for Stage C acceptance: the subsequent-version route
   with a clearly test-only candidate. Stage B exercised v1.1.1 (Stage B
   verification report §3.6; test-only SHA-256
   `249b9e437df09397e6ab65a483fda933ee9daa6d91ced0a529f00e97a33777ad`, built
   with `scripts/build_bundle.py`). A test-only candidate creates no Formal
   identity.

## Interaction, display, terminal outcomes

5. Menus: numbered mapping, immediate scope echo, `Q`/Quit, invalid-input
   retry, EOF/cancel behavior. `--list`: execution-time project count/release
   and aligned columns. Terminal: `[STAGE]` lines, `Downloaded: n/m samples`,
   `[SUCCESS]` with result path, and cancellation without `[FAIL]`. Generated
   Run README: seven sections in order, Methods draft within the sentence
   limit, correct delivered counts, no machine-record burden.

## Real project through the installed entry point

6. Run one suitably sized eligible TCGA project (a small project such as
   TCGA-DLBC or TCGA-CHOL is acceptable) with All samples + All through the
   installed command from the isolated Home. Verify COMPLETE, the 60,660-row
   canonical pair on the five-column GENCODE v36 axis with identical headers
   and byte-sorted unique sample columns, validation checks PASS, artifact
   inventory hashes, Run README counts, and no staging residue. Record the
   project, release, counts, run manifest and inventory digests, and result
   location.
7. Confirm the macOS DTT was the executed transfer tool and that the result
   tree corresponds to the Mac run; do not present WSL run results as macOS
   execution.

## Evidence and return handoff

8. Add the macOS command transcripts and records under
   `validation/stage-c/macos/` (or a clearly named equivalent) on
   `work/v1.1.0-stage-c`, commit, non-force push, verify the remote SHA, and
   report on issue #3. If the Mac exposes a defect, fix it on the same branch
   and source tree; rebuild the same candidate from the exact commit and
   revalidate according to impact on both platforms. Do not merge, tag,
   publish a Release, or change Current Formal.
