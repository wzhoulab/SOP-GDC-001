# Stage C macOS arm64 continuation checklist

Status: the WSL2 x86_64 Stage C work is handed off on issue #3. No usable
macOS route exists in this execution environment, so the macOS arm64
revalidation required by issue #3 §6 is **not executed** and dual-platform
completion is not claimed. Complete this checklist on a native Apple Silicon
host (macOS 14 or newer, native arm64 Python >= 3.11; Rosetta and Intel hosts
are not supported) before any dual-platform claim is made.

## Candidate identity

- Archive: `SOP-GDC-001-v1.1.0.tar.gz`, SHA-256
  `cf5d2b4e5c82c9212aacd4e01f722eb6f7f039dd2a364fe58efef8828c0a9eb6`, built from
  source commit `ee435c7850ba96612ad6f152965fc7f6f809b95c` (release manifest
  format 2). Bundled DTT: `wsl2-x86_64` SHA-256
  `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96` (2.3);
  `macos-arm64` SHA-256
  `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`.
- Prefer the recorded archive: obtain `SOP-GDC-001-v1.1.0.tar.gz` and its
  sidecar from the Stage C validation space used by the WSL executor (see the
  issue #3 handoff comment for the record location) and verify with
  `shasum -a 256 -c SOP-GDC-001-v1.1.0.tar.gz.sha256`. Do not use GitHub's
  automatically generated source archives.
- If the recorded archive is unavailable, a reproducible rebuild from the
  recorded source commit with the existing builder
  (`scripts/build_bundle.py --output <archive> --dtt-wsl2-x86-64 <path>
  --dtt-macos-arm64 <path>`) is allowed; verify that the rebuilt archive digest
  equals the recorded digest before use. If a real product fix is needed, the
  payload changes: build and record a new candidate identity (archive digest,
  source commit, build basis) and revalidate the affected evidence on both
  platforms as required. A changed payload does not retain the old digest.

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
