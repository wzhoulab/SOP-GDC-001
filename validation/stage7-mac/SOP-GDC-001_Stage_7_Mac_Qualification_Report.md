# SOP-GDC-001 Stage 7 Mac Apple Silicon qualification record

Status: PASS — v0.9.0 WSL candidate qualified on native macOS arm64 in an
isolated clone and temporary HOME.

## Scope and applicable instructions

- Applicable instruction: `/Users/cuiyange/Documents/ChatGPT/SOP_Developtmet/AGENTS.md`.
- Instruction SHA-256: `2a7a41ffdba1931e5185438aa64fe1f5c8a196f176cf061724d9a437e752babc`.
- No deeper `AGENTS.md` or `AGENTS.override.md` was present in the isolated clone.
- This record does not alter the accepted candidate, Stage 6 evidence, formal
  installation, formal result, or WSL evidence.

## Handoff artifacts

- WSL source bundle: `SOP-GDC-001-dev-v0.9.0-s7wsl-handoff.gitbundle`,
  1,097,224 bytes, SHA-256
  `8827955f6fedc9b6b7e3e9db312ba858f3989b69f739bd594dda7641eec0e817`.
- Bundle sidecar SHA-256:
  `cf86a4c2a54b98bc03a926b03eeb871da31f6e97d65f7dfbde62553b5347b478`;
  content uses the bundle basename and passes strict verification.
- Candidate: `SOP-GDC-001-v0.9.0.tar.gz`, 33,173,401 bytes, SHA-256
  `aafc0dcc3bef0a753ac78a29b272745ae84c27873c92358395da49c96e5560e3`.
- Candidate sidecar SHA-256:
  `924836ad1cfe95f023546942ce8c307760f2b160bad5ca5c1ae75b35e599c534`;
  basename-only content passes direct strict verification from its archive
  directory.
- `git bundle verify` and advertised refs: PASS. The bundle advertises only
  `refs/heads/dev/v0.9.0` at `2d6a839fab49bc005a248e5ebe708abfea7da03b` and
  annotated `refs/tags/v0.1.0` at
  `3fd77f2c8c3c703423dfa38501f1f92430c747dc`.

## Isolated source clone

- Branch: `dev/v0.9.0`.
- Entry HEAD: `2d6a839fab49bc005a248e5ebe708abfea7da03b`.
- Entry tree: `15677b1dcc8ff997ef6786e113ef96d1524a5317`.
- Direct parent / RC source commit:
  `69d200ce1426ca0fcc2cad49f314af182a1d5845`.
- RC source tree: `ee19e4263e6ec3e11e5356f10d185b9667447fc7`.
- Annotated `v0.1.0` object and peeled commit match
  `3fd77f2c8c3c703423dfa38501f1f92430c747dc` and
  `a0858da81ac42178026fce2f8b1df36cea8fe223`.
- No local `main` branch and no `v0.9.0` tag were created.
- RC-to-WSL tip diff adds only `reports/stage7-wsl/`; no candidate product
  source changed. Clone working tree and `git diff --check`: PASS.

## Mac runtime

- OS: Darwin; hardware/process architecture: arm64; native Apple Silicon.
- Python: `/opt/anaconda3/bin/python3`, version 3.12.4, Mach-O arm64;
  `sys.platform=darwin`, `platform.machine()=arm64`.
- Bash: `/bin/bash` 3.2.57(1)-release, arm64-apple-darwin24.
- Central dispatcher: `macos-arm64`.
- No `/usr/bin/python3`, PATH, profile, conda setting, system setting,
  signature, or Gatekeeper state was changed.

## Candidate archive readback

- External candidate SHA/size and basename-only sidecar: PASS.
- Safe extraction, ASCII namespace, duplicate normalized path check,
  case-fold collision check, and member type check: PASS.
- Tar layout: 29 members, 19 regular files, 10 directories, unique top-level
  `SOP-GDC-001-v0.9.0/`; no links, devices, FIFO, absolute path, traversal, or
  unexpected member.
- Manifest: format 2; product `SOP-GDC-001`; version `0.9.0`; minimum Python
  `3.11`; exactly 19 file entries; only engine
  `SOP_GDC_001_v0.9.0.py` is present.
- Internal `SHA256SUMS`: 18 records (17 payload entries plus manifest
  self-checksum); all pass.
- Selected Mac DTT is a regular 0755 file, SHA-256
  `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`, version
  2.3. The WSL DTT is a regular 0755 file with SHA-256
  `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`; it was
  hash/type checked only and never executed.
- GENCODE table, provenance, and axis identities match
  `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`,
  `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`, and
  `e232d9faba2a4378e45f925fd1f3309cde20972cc1953d30bf0149f1971a6cf1`.
- `licenses/dtt/LICENSE`, `NOTICE.txt`, and
  `THIRD_PARTY_NOTICES.txt` are present and verified.
- No builder was run and no second v0.9.0 archive was created.

## Source and platform-focused tests

- Candidate version/unique engine and fixed-Anaconda-path checks: PASS.
- `tests/test_stage6_platform.py`, `tests/test_stage5_lifecycle.py`, and
  `tests/test_stage7_management.py`: **37/37 PASS** under
  `PYTHONDONTWRITEBYTECODE=1`; test-created fixtures were temporary and did not
  alter the candidate archive.
- Bash 3.2 syntax and clone `git diff --check`: PASS.
- Foreign WSL DTT non-execution proof: PASS.

## Isolated lifecycle qualification

All actions used new temporary HOME/output roots; no real HOME, formal
installation, Stage 6 qualification HOME, or formal result was used.

- Fresh v0.9.0 install: PASS.
- Repeated install no-clobber: PASS.
- Installed version/help/status and single-active release: PASS.
- Bundle Doctor and installed Doctor: PASS; both reported macOS 15.7.7,
  build 24G720, Darwin 24.6.0, native arm64, manifest format 2, selected DTT
  hash/version, and license/provenance presence.
- Metadata-only `--list`: PASS; GDC release 46.0 and 33 current TCGA projects.
  No `/data` endpoint or DTT transfer was invoked.
- Installed Maintain: `NO_REVISION_NEEDED` PASS. An initial sandbox DNS
  failure was retained as an environment observation; the authorized network
  retry passed and did not change active state.
- Exact v0.8.0 candidate source verified at 33,172,971 bytes with SHA-256
  `a0dfa2eef03408748b96bb9b51e52fafa933214fb4366f5338be97187a834491`.
- v0.8.0 install → v0.9.0 upgrade: PASS; active release `0.9.0`.
- Rollback to `0.8.0`: PASS; status reported the retained legacy release.
- Reactivation with the same retained v0.9.0 candidate: PASS; active release
  returned to `0.9.0`.
- Home-only refusal from a non-HOME directory: PASS; no mutation.
- User-data preservation through upgrade/rollback/reactivation/uninstall: PASS.
- Uninstall and idempotent repeated-uninstall state check: PASS. The installed
  launcher was removed as product-owned; the lifecycle entry point then
  returned the expected not-installed state.
- Focused tests also cover unknown-content/no-clobber, symlink, protection,
  and preservation failures.

## Scientific and protected-object gate

`NO PRODUCTION-LIKE SCIENTIFIC RERUN REQUIRED`: this stage validates the exact
WSL candidate on Mac and does not download TCGA-LAML or call a DTT transfer.
Stage 6 canonical raw anchor remains
`663b54927eb66b1422d621a79ec86ed908b321c2527473d0d6393de9bba62e85` with
shape `60,660 x 151`; no candidate-specific scientific or identity risk was
observed. Stage 6 commit `6341f71992a512e783d883f8da261616bfcfae5c`, formal
main `a0858da81ac42178026fce2f8b1df36cea8fe223`, annotated tag object, formal
installation, and formal results were not modified.

## Outcome

Mac RC qualification: PASS. Evidence is confined to `reports/stage7-mac/`;
Stage 6 and `reports/stage7-wsl/` evidence remain unchanged. No push, merge,
tag, release, deployment, formal installation, production supersede, or v1.0.0
operation was performed.
