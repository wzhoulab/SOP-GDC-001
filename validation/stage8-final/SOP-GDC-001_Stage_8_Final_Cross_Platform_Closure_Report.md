# SOP-GDC-001 Stage 8 Final Cross-Platform Closure Report

## Scope and authority

This record closes the authorized Stage 8 cross-platform evidence and remote
development checkpoint. It does not create Formal release status, a v1.0.0
tag, a GitHub Release, or permission to modify `main`, deploy, or supersede a
production result.

Applicable instruction: `/home/yangeforever/SOP_GDC_Development/AGENTS.md`,
SHA-256 `2a7a41ffdba1931e5185438aa64fe1f5c8a196f176cf061724d9a437e752babc`.
No deeper instruction file applies in this repository. The Stage 8 final
closure contract is the active authorized boundary.

## Entry and Mac return integration

The WSL entry was `dev/v1.0.0` at
`95510384ce581a4d0885d48d7594c091a57dde8b`, tree
`2c670912ca0e9ef931a2fff90a39fbb867751d18`, with a clean working tree.
Formal main remained `a0858da81ac42178026fce2f8b1df36cea8fe223`. The annotated
`v0.1.0` tag object remained
`3fd77f2c8c3c703423dfa38501f1f92430c747dc` and peeled to formal main.

The exact Mac return bundle was read from the development root:

- `SOP-GDC-001-dev-v1.0.0-s8mac-return.gitbundle`, 1,135,797 bytes,
  SHA-256 `10fa4a15991c4503ee44c2363e8544b10cd641130c3d5410800e97f72f0f9ca6`.
- Its basename-only sidecar SHA-256 is
  `00aab8132b8eb651a1e0557cf26b13df5b215b0140fb7174c4643b9569ff15fc` and
  direct strict verification passed.
- `git bundle verify` passed and advertised only the Mac `dev/v1.0.0` tip
  `05aae2efa45ba68a54f25f9e13019824f257654f` and the existing `v0.1.0` tag.

The imported temporary ref showed Mac tip
`05aae2efa45ba68a54f25f9e13019824f257654f`, tree
`3f448b4e05c80a004a4b9f74e5490c2e0ccbb422`, and direct parent
`95510384ce581a4d0885d48d7594c091a57dde8b`. The WSL tip was its direct
ancestor. The diff contained only:

```text
reports/stage8-mac/SOP-GDC-001_Stage_8_Mac_Qualification_Report.md
reports/stage8-mac/qualification-matrix.tsv
reports/stage8-mac/evidence-index.txt
reports/stage8-mac/checksums.sha256
```

Mac evidence hashes were respectively:

- report: `7ffb3bb2138a2771fe23557287cf3431ff20c5562e1ec7d5eacfd5e4185f3c83`
- index: `a4581440ede90966952cafee28551c85c29a167362863cb134c4ac60ec28636e`
- matrix: `63e4160447a3b376c6e71adaade9a18194aab166a67ae935fbb2a800cc27977c`

Mac evidence strict checksums passed. The temporary import ref was removed
after verification. Local `dev/v1.0.0` was advanced by strict fast-forward to
the Mac tip; no merge, cherry-pick, rebase, or history rewrite was used.

## Exact candidate and cross-platform qualification

The same WSL-built candidate was used on both platforms:

- `SOP-GDC-001-v1.0.0.tar.gz`, 33,173,765 bytes,
  SHA-256 `89dd97b594c4396a2634c289fec0b78186804166886c94f9e77e1a950b86a869`.
- Basename-only archive sidecar SHA-256:
  `074c9a55d4658de526cd9dd7cc58d12b78a77992540d47e37e0608383ede43a5`.
- External sidecar, internal `SHA256SUMS`, manifest, safe namespace,
  duplicate/case-fold, member-type and platform validation all passed.
- Manifest format is `2`; file members `19`; directory members `11`; total
  tar members `30`; payload entries `17`; internal checksum rows `18`.
- The bundle contains only `SOP_GDC_001_v1.0.0.py` as the current engine,
  helpers under `engine/python/`, and one lifecycle implementation at
  `lifecycle/sop_gdc_lifecycle.py`. Tests, reports, scripts, cache and `.git`
  are excluded.

WSL qualification was completed on WSL2 x86_64 with Python 3.14.4: source
suite `64/64`, candidate install/no-clobber, command, Doctor, transition
lifecycle, rollback, reactivation, uninstall, preservation and HOME-only
checks passed. Metadata-only `--list` returned 33 TCGA projects at GDC
release 46.0. The actual Maintain live probe was DNS-limited and returned
`MAINTENANCE_INCOMPLETE` without mutation; controlled tests covered both
offline maintenance decision paths.

Mac qualification was completed on native Apple Silicon arm64, macOS 15.7.7,
Python 3.12.4: source suite `64/64`, native Mac DTT selection and execution,
foreign WSL DTT non-execution, exact-candidate validation, lifecycle,
rollback, reactivation, uninstall, HOME-only and preservation checks passed.
Maintain returned `NO_REVISION_NEEDED`.

Both platforms recorded the same frozen scientific and static identities:

- WSL DTT 2.3: `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`
- macOS DTT 2.3: `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`
- GENCODE table: `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`
- GENCODE provenance: `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`
- DTT LICENSE: `92eec75072e2b37d273909ebc704bc634796f7aa15dec14436e9677406309c4d`
- DTT NOTICE: `144788f3905f269a6f910098b1d0abc711be8a2f8a8d009fc0b045b5e8a3993d`
- third-party notices: `d8d0a44303dd493d1b40b34fb69ca80219e8416226e6c97a960151f5ddd27dcb`
- Stage 6 canonical raw anchor:
  `663b54927eb66b1422d621a79ec86ed908b321c2527473d0d6393de9bba62e85`
- GENCODE axis:
  `e232d9faba2a4378e45f925fd1f3309cde20972cc1953d30bf0149f1971a6cf1`
- TCGA-LAML shape: `60,660 unique gene rows x 151 unique sample columns`

No product payload, candidate bytes, Stage 0–7 evidence, formal installation,
formal result, scientific selection, output contract, or lifecycle semantics
were modified. Therefore:

`NO PRODUCTION-LIKE SCIENTIFIC RERUN REQUIRED`

## Formal protection and remote boundary

Formal main and tag identities remained unchanged. Formal v0.1.0 launcher and
core, formal TCGA-LAML SUCCESS, manifests, artifact inventory and canonical
raw were read-only preserved. No formal installation or TCGA-LAML mutation was
performed.

The final local branch is a development checkpoint only. The allowed remote
mutation is limited to the ordinary non-force push of `dev/v1.0.0`; no main,
tag, release, deployment or production supersede operation is authorized.
