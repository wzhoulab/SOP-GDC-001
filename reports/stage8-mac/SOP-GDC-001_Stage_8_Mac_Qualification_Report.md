# SOP-GDC-001 Stage 8 Mac Exact-Candidate Qualification Report

## Scope and authority

This record covers qualification of the exact WSL-produced v1.0.0 candidate on
native macOS arm64. It does not authorize candidate rebuilding, formal
installation, production-result supersession, push, merge, tag, release,
deployment, or Stage 9.

Applicable instruction: `/Users/cuiyange/Documents/ChatGPT/SOP_Developtmet/AGENTS.md`.
SHA-256: `2a7a41ffdba1931e5185438aa64fe1f5c8a196f176cf061724d9a437e752babc`.
No deeper `AGENTS.md` or `AGENTS.override.md` applies in the isolated clone;
there is no instruction conflict. The Stage 8 Mac contract is the active
task boundary.

## Handoff identity and WSL authority

The transfer directory was resolved to
`/Users/cuiyange/Documents/ChatGPT/SOP_Developtmet`; all four exact basenames
were regular files and matched the frozen identities. Identical copies also
exist in a Downloads/OneDrive directory, but the direct files in the current
development root were used as the explicitly resolved transfer set; no
substitution or regeneration was performed.

| Object | Size | SHA-256 |
| --- | ---: | --- |
| `SOP-GDC-001-v1.0.0.tar.gz` | 33,173,765 | `89dd97b594c4396a2634c289fec0b78186804166886c94f9e77e1a950b86a869` |
| `SOP-GDC-001-v1.0.0.tar.gz.sha256` | 92 | `074c9a55d4658de526cd9dd7cc58d12b78a77992540d47e37e0608383ede43a5` |
| `SOP-GDC-001-dev-v1.0.0-s8wsl-return.gitbundle` | 1,126,948 | `526f0e3df0b494864494b0318341f07eb64d2646ebcac839ee9fbab814774b68` |
| `SOP-GDC-001-dev-v1.0.0-s8wsl-return.gitbundle.sha256` | 112 | `dd53109fbb1912921aad98a19def984611fc0c40247455fd97dac09c880c1583` |

Both sidecars are basename-only and passed direct strict verification. `git
bundle verify` passed and advertised:

```text
95510384ce581a4d0885d48d7594c091a57dde8b refs/heads/dev/v1.0.0
3fd77f2c8c3c703423dfa38501f1f92430c747dc refs/tags/v0.1.0
```

The bundle records a complete history.

The source was cloned without a GitHub remote at
`/private/tmp/sop-gdc-s8-mac-clone.xeofPK/repo`:

- branch: `dev/v1.0.0`
- entry/WSL HEAD: `95510384ce581a4d0885d48d7594c091a57dde8b`
- entry tree: `2c670912ca0e9ef931a2fff90a39fbb867751d18`
- direct parent: `c64f21e8abc43d25b0c277f2c8cdba2bec0ee710`
- source-alignment commit: `453a7fcf6790b0eaf18a88f99a4d23b0707e488b`
- source-alignment tree: `62365922e7b6728d026f1d2b7774ea87436210ed`
- protected base `dev/v0.9.0`: `ef7245003f75b544cc3a4ac04123155904b8516e`
- formal tag object: `3fd77f2c8c3c703423dfa38501f1f92430c747dc`
- peeled formal main: `a0858da81ac42178026fce2f8b1df36cea8fe223`

The source-alignment-to-WSL-tip diff is confined to
`reports/stage8-wsl/`. No product source, candidate payload, or scientific
implementation changed. No local `main` or `v1.0.0` tag exists.

## Mac host baseline

- `sw_vers`: macOS 15.7.7, build 24G720
- `uname -a`: Darwin 24.6.0, native `arm64`
- hardware: MacBook Air / Apple M1 class Apple Silicon
- shell: `/bin/zsh`; system Bash `/bin/bash` 3.2.57(1)-release arm64-apple-darwin24
- Python: `/opt/anaconda3/bin/python3`, Python 3.12.4, Mach-O arm64
- locale: `C.UTF-8`
- tools: BSD tar/libarchive 3.5.3, `shasum` 6.02, Git 2.39.5
- repository filesystem: APFS data volume; `diskutil info /` was unavailable in
  this execution environment, and no case-sensitivity claim is inferred.
  Archive validation independently enforced ASCII names and case-fold collision
  rejection.
- sandbox DNS reported no resolver configuration. An authorized public-network
  retry was used only for metadata-only `--list` and Maintain.

## Candidate structural and payload verification

The archive was sidecar-verified before extraction into
`/private/tmp/sop-gdc-s8-candidate.YLZRIV/SOP-GDC-001-v1.0.0`. Safe extraction
and lifecycle validation passed:

- 19 regular file members, 11 directory members, 30 total members
- one top-level root: `SOP-GDC-001-v1.0.0`
- no absolute paths, traversal, duplicate normalized names, case-fold
  collisions, symlinks, hardlinks, devices, FIFOs, sockets, or other member
  types
- executable modes preserved for launchers, engine and both DTTs; data and
  documentation modes are 0644
- manifest format 2, `VERSION=1.0.0`, 19 manifest files, 18 internal checksum
  rows (17 payload rows plus manifest self-checksum)
- unique engine: `engine/SOP_GDC_001_v1.0.0.py`
- no v0.8/v0.9 engine, old lifecycle source path, tests, fixtures, reports,
  scripts, cache, or `.git` members
- internal `SHA256SUMS` strict readback: all entries `OK`

File members are the frozen 19-member inventory from the WSL report, including
the root launcher, `bin/SOP-GDC-001`, v1.0.0 engine, both platform DTTs, three
Python helpers, GENCODE resources, lifecycle, legacy inventory, and DTT legal
files.

## DTT, reference and legal payloads

- selected Mac DTT: Mach-O arm64 regular executable, 0755, SHA-256
  `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`, direct
  `--version` output `2.3`
- foreign WSL DTT: ELF x86_64 regular executable, SHA-256
  `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`; it was
  identified and hashed but never executed
- dispatcher, Doctor and Maintain selected `macos-arm64` and reported the
  correct Mac DTT identity
- GENCODE table SHA-256:
  `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`
- GENCODE provenance SHA-256:
  `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`
- DTT LICENSE SHA-256:
  `92eec75072e2b37d273909ebc704bc634796f7aa15dec14436e9677406309c4d`
- NOTICE SHA-256:
  `144788f3905f269a6f910098b1d0abc711be8a2f8a8d009fc0b045b5e8a3993d`
- third-party notices SHA-256:
  `d8d0a44303dd493d1b40b34fb69ca80219e8416226e6c97a960151f5ddd27dcb`

## Source and management tests

The exact WSL source clone passed the complete non-live suite: **64/64**.
Focused groups were 27/27 core, 17/17 lifecycle, and 20/20 platform plus
management. Import smoke, `bash -n` for both launchers, and `git diff --check`
passed. Tests covered version/path/imports, Mac dispatcher and DTT selection,
foreign-DTT non-execution, safe archive handling, lifecycle transactions,
Doctor, Maintain, HOME-only, preservation, and failure handoff. No production
scientific download was run.

## Isolated lifecycle qualification

Fresh qualification used HOME
`/private/tmp/sop-gdc-s8-qual.EJ1uk1/home`; transition qualification used
`/private/tmp/sop-gdc-s8-transition.4zyd6Q/home`. Neither is the real user HOME.

- fresh v1.0.0 install: PASS
- repeated install: expected no-clobber refusal; state unchanged
- installed version/help/status: PASS
- bundle and installed Doctor: PASS; native Mac and foreign-DTT status reported
- metadata-only `--list`: authorized retry PASS, 33 TCGA projects, GDC release 46.0
- HOME-only refusal outside temporary HOME: PASS
- candidate traversal and failure-handoff protections: PASS through focused tests
- installed Maintain: authorized retry `NO_REVISION_NEEDED`; active release and
  results unchanged
- retained exact v0.9.0 candidate verified at SHA-256
  `aafc0dcc3bef0a753ac78a29b272745ae84c27873c92358395da49c96e5560e3`
- v0.9.0 install → v1.0.0 upgrade: PASS
- rollback to v0.9.0: PASS; legacy platform-support state was reported without
  asserting unsupported support
- reactivation of retained v1.0.0 candidate: PASS
- uninstall and direct repeated-uninstall check: PASS
- user data and unknown content preserved; product launcher removed only at
  uninstall. A shell 127 from invoking the intentionally removed launcher was
  not treated as a product failure.

## Scientific and protected-object readback

No TCGA-LAML or other production-like scientific download was performed.
Stage 6 canonical raw anchor remains
`663b54927eb66b1422d621a79ec86ed908b321c2527473d0d6393de9bba62e85`, GENCODE
axis remains
`e232d9faba2a4378e45f925fd1f3309cde20972cc1953d30bf0149f1971a6cf1`, and the
protected shape remains `60,660 x 151`. Scientific selection, output schema,
canonical/derived rules, DTT dispatch, supported platforms and lifecycle
semantics were not changed.

Therefore: `NO PRODUCTION-LIKE SCIENTIFIC RERUN REQUIRED`.

Formal main, formal v0.1.0 tag, formal installation, formal TCGA-LAML result,
and Stage 0–7 evidence were only read and remain unchanged.

## Mac evidence and final candidate readback

This commit adds only the following files under `reports/stage8-mac/`:

- `SOP-GDC-001_Stage_8_Mac_Qualification_Report.md`
- `qualification-matrix.tsv`
- `evidence-index.txt`
- `checksums.sha256`

The original handoff archive was re-read after testing: 33,173,765 bytes,
SHA-256 `89dd97b594c4396a2634c289fec0b78186804166886c94f9e77e1a950b86a869`,
sidecar strict verification PASS, 19/11/30 member counts, manifest v2 and
`VERSION=1.0.0`. It was not rebuilt, recompressed, or replaced.

