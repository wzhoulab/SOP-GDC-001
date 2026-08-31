# SOP-GDC-001 Stage 7 WSL RC qualification record

Status: PASS — WSL candidate qualification complete for the local v0.9.0 RC.
Stage 7 remains open for the separately authorized Mac qualification. This
record does not designate a Formal product, RELEASED product, deployment, or
remote branch state.

## Applicable instructions and authorization

- Applicable instruction: `/home/yangeforever/SOP_GDC_Development/AGENTS.md`
  - SHA-256: `2a7a41ffdba1931e5185438aa64fe1f5c8a196f176cf061724d9a437e752babc`
  - Scope: shared development root and this repository.
- No repository-root or deeper `AGENTS.md` / `AGENTS.override.md` exists.
- The root instruction is applicable first; no conflict was found with the
  direct Stage 7 implementation instruction.
- The authorized scope was limited to local v0.9.0 WSL implementation,
  candidate construction, isolated WSL qualification, local commits, and Mac
  handoff preparation. Mac qualification, push, merge, tag, release, deploy,
  Formal installation, result supersede, and v1.0.0 remain unauthorized.

No fetch, pull, checkout, reset, clean, stash, branch/tag/worktree creation
beyond the authorized `dev/v0.9.0` branch, push, merge, release, deployment,
builder test data download, GDC `/data` request, DTT download, scientific
workflow, Formal installation, or Formal-result mutation was performed. The
only remote reads were the authorized `git ls-remote` checks. Lifecycle tests
used `/tmp/sop-gdc-v09-s7-qualification` as an isolated temporary HOME/output
root; it did not reuse the real HOME, Formal installation, or formal result.

## Entry and branch identity

- Frozen entry branch: `dev/v0.8.0`.
- Entry HEAD: `6341f71992a512e783d883f8da261616bfcfae5c`.
- Entry tree: `51317652df84859e7b1f921d1f4396c163902f68`.
- Entry parent: `b11f8eee683bf8afb42e84232acb42a129c32c29`.
- Entry working tree: clean.
- Local `dev/v0.8.0`, local `origin/dev/v0.8.0`, and live remote
  `refs/heads/dev/v0.8.0` were exact `6341f71992a512e783d883f8da261616bfcfae5c`.
- Local `refs/remotes/origin/main` and live `refs/heads/main` were exact
  `a0858da81ac42178026fce2f8b1df36cea8fe223`. Local `main` was not created.
- Local/live `dev/v0.9.0` and local/live `v0.9.0` tag were absent at entry.
- `dev/v0.9.0` was created directly from the exact entry HEAD. No tag was
  created and unrelated upstream configuration was not changed.

The final RC source authority is commit
`69d200ce1426ca0fcc2cad49f314af182a1d5845`, tree
`ee19e4263e6ec3e11e5356f10d185b9667447fc7`, parent
`1b0b8470398affffe082263efae1a63de688ae6e`, on branch `dev/v0.9.0`.
The source work is represented by the local sequence `aafa019` (version and
sidecar source), `1b0b847` (rollback re-upgrade state), and `69d200c`
(retained-release reactivation). The final tip is the immutable source
authority for the candidate.

## Implemented delta and feature freeze

The changed-path allowlist is exactly:

```text
README.md
SOP-GDC-001
SOP_GDC_001_v0.8.0.py -> SOP_GDC_001_v0.9.0.py
bin/SOP-GDC-001
lifecycle/sop_gdc_lifecycle.py
platform_runtime.py
scripts/build_bundle.py
tests/test_sop_gdc_001.py
tests/test_stage5_lifecycle.py
tests/test_stage6_platform.py
tests/test_stage7_management.py
```

The product identity is consistently `0.9.0`, including `VERSION`, launcher,
engine filename/constant/help, lifecycle paths, builder output, manifest, and
direct test expectations. The v0.8 engine was renamed one-to-one; no current
source or candidate payload contains both versioned engines. The remaining
v0.8 references are intentional: the DTT third-party notice is retained as an
unchanged provenance payload, and the lifecycle predecessor set recognizes
v0.8.0 for the authorized upgrade path.

The existing builder `.sha256` sidecar generation was corrected to write only
`archive basename` after the hash. The observed v0.8.0 sidecar retained the
Mac absolute path and was not changed. This is recorded as the release-facing
portability correction: v0.9.0 sidecars are directly verifiable from the
archive directory on both WSL and Mac.

Qualification also exposed and fixed two direct lifecycle defects: upgrade
state is derived from `active_release` after rollback, and a retained v0.9.0
release is reactivated only after exact manifest-owned byte identity checks.
No scientific selection/reference/transfer/publication logic, command
surface, output contract, DTT bytes, GENCODE bytes, license/provenance bytes,
or lifecycle meaning was otherwise changed.

No `RELEASE_NOTES.md`, standalone feature inventory, known-limitations file,
new command, schema, registry, framework, second evidence system, additional
archive member, or additional platform bundle was created.

## Source verification

- Initial focused checks covered v0.9.0 CLI identity, sidecar basename/direct
  strict check, manifest identity, and predecessor upgrade: `4/4 PASS`.
- Rollback/re-upgrade focused regression: `2/2 PASS`; after the reactivation
  repair the same focused regression remained `2/2 PASS`.
- Final complete non-live source suite: `63/63 PASS`.
- Final Python `py_compile`, `bash -n` for both launchers, and `git diff
  --check`: PASS.
- The source suite uses controlled fixtures and metadata stubs. No live GDC
  `/data`, `gdc-client download`, TCGA-LAML download, or production-like
  scientific run was performed in Stage 7.
- The changed paths remain within the allowlist above. Stage 6 reports and
  evidence have no diff relative to the entry checkpoint.

Because the final production-like delta is restricted to version identity,
archive sidecar portability, and directly required lifecycle release-state
handling, the frozen Stage 6 scientific authority remains applicable:

`NO PRODUCTION-LIKE SCIENTIFIC RERUN REQUIRED`

The Stage 6 scientific readback remains canonical raw SHA-256
`663b54927eb66b1422d621a79ec86ed908b321c2527473d0d6393de9bba62e85`, GENCODE
axis SHA-256 `e232d9faba2a4378e45f925fd1f3309cde20972cc1953d30bf0149f1971a6cf1`,
and `60,660` unique gene rows by `151` unique sample columns.

## Candidate identity and payload

- Canonical candidate: `/home/yangeforever/SOP_GDC_Development/SOP-GDC-001-v0.9.0.tar.gz`.
- Filename: `SOP-GDC-001-v0.9.0.tar.gz`.
- Size: `33,173,401` bytes.
- SHA-256: `aafc0dcc3bef0a753ac78a29b272745ae84c27873c92358395da49c96e5560e3`.
- Sidecar: `/home/yangeforever/SOP_GDC_Development/SOP-GDC-001-v0.9.0.tar.gz.sha256`.
- Sidecar SHA-256: `924836ad1cfe95f023546942ce8c307760f2b160bad5ca5c1ae75b35e599c534`.
- Exact sidecar line: `aafc0dcc3bef0a753ac78a29b272745ae84c27873c92358395da49c96e5560e3  SOP-GDC-001-v0.9.0.tar.gz`.
- Direct archive-directory `sha256sum --check --strict` result: `OK`.
- Manifest format: `2`; manifest file entries: `19`; tar total members: `29`
  (`19` files and `10` directories).
- Safe namespace: PASS; all members are ASCII, regular files/directories under
  the unique archive root; no duplicate, case-fold collision, traversal path,
  symlink, device, or other special member.
- Manifest paths exactly match the `19` file members. The only engine member is
  `engine/SOP_GDC_001_v0.9.0.py`.
- `SHA256SUMS`: `18` total lines, consisting of `17` payload checksum entries
  and the manifest self-checksum; all read back exact. This is the same
  existing v0.8.0 contract, not a new checksum responsibility.
- WSL2 x86_64 DTT 2.3 SHA-256:
  `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`.
- macOS arm64 DTT 2.3 SHA-256:
  `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`;
  it was hashed/file-typed and not executed on WSL.
- GENCODE v36 table SHA-256:
  `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`.
- GENCODE v36 provenance SHA-256:
  `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`.
- License payload hashes retained unchanged: `LICENSE`
  `92eec75072e2b37d273909ebc704bc634796f7aa15dec14436e9677406309c4d`,
  `NOTICE.txt`
  `144788f3905f269a6f910098b1d0abc711be8a2f8a8d009fc0b045b5e8a3993d`, and
  `THIRD_PARTY_NOTICES.txt`
  `d8d0a44303dd493d1b40b34fb69ca80219e8416226e6c97a960151f5ddd27dcb`.
- DTT, GENCODE, license, provenance, legacy inventory, Doctor, and
  maintenance payload bytes are unchanged from the v0.8.0 candidate. The
  versioned engine, version file, launchers, README, platform runtime,
  lifecycle, manifest, and checksum manifest are the expected release delta.

## WSL candidate qualification

All operations below used the final candidate and the isolated temporary root
`/tmp/sop-gdc-v09-s7-qualification`; no temporary state was used as a formal
installation or result.

- Safe extraction through the lifecycle archive validator: PASS.
- Fresh install: PASS; active `0.9.0`, manifest format `2`, `17` installed
  file entries, WSL2 x86_64 and Python `/usr/bin/python3.14` `3.14.4`.
- Repeated install: refused with no-clobber and nonzero status; no files were
  overwritten. A user sentinel remained unchanged.
- Installed version/help/status: PASS; status `HEALTHY` and current help exposed
  the v0.9.0 management surface.
- Bundle Doctor and installed Doctor: PASS. The foreign Mac DTT was reported as
  `NOT_EXECUTED_FOREIGN_PAYLOAD`; WSL DTT reported version `2.3`.
- Installed `--list`: PASS; metadata-only output reported `33` TCGA projects
  and GDC release `46.0`.
- Installed Maintain: `NO_REVISION_NEEDED`; official DTT page metadata returned
  HTTP 200 with no newer candidate. No DTT binary or GDC data was downloaded,
  and active release/reference state remained unchanged.
- Isolated v0.8.0 install to v0.9.0 upgrade: PASS; active `0.9.0`, previous
  `0.8.0`, `31` manifest entries, and both release directories retained.
- Rollback: PASS; active `0.8.0`, previous `0.9.0`, status
  `LEGACY_ACTIVE_PLATFORM_SUPPORT_NOT_ASSERTED`, and user data unchanged.
- Re-upgrade/reactivation: PASS; retained v0.9.0 bytes matched the supplied
  candidate, active returned to `0.9.0`, previous returned to `0.8.0`, and
  status returned `HEALTHY`.
- Uninstall: PASS; product-owned installation removed. Repeated uninstall via
  the bundle lifecycle returned `SOP-GDC-001 is not installed`, and user data
  remained.
- Unknown data protection: PASS; install refused existing unknown product
  content without changing the unknown file.
- Home-only refusal: PASS; an installed Doctor invocation from outside its
  isolated HOME returned `HOME_ONLY_REFUSE` and did not mutate state.

## Protected-object preservation

- Formal main commit object: `a0858da81ac42178026fce2f8b1df36cea8fe223`
  (`commit`).
- Annotated `v0.1.0` tag object:
  `3fd77f2c8c3c703423dfa38501f1f92430c747dc` (`tag`); peeled commit exact
  formal main `a0858da81ac42178026fce2f8b1df36cea8fe223`.
- Formal v0.1.0 launcher:
  `/home/yangeforever/.local/bin/SOP-GDC-001`, size `529`, SHA-256
  `930174ab13f12d01d68e35ae769dca7a09d23a9838132f59a5c2dc04dba8fe94`.
- Formal v0.1.0 core:
  `/home/yangeforever/.local/share/SOP-GDC-001/SOP_GDC_001_v0.1.0.py`, size
  `97,112`, SHA-256
  `13b5eebf271f0450f98bc0f7fa7008160a7df5e2921073a89e0d02ddf9a3edbc`.
- Formal `TCGA_LAML/SUCCESS`, size `139`, SHA-256
  `5c3d275f360740e1d6e86fc27d7151bdcc4a7c2d705e082edbe7171ca2e1948b`.
- Formal `TCGA_LAML/08_manifest/run_manifest.json`, size `1,520`, SHA-256
  `57ea6f9e63ba81e85c78561e07a5cebe7bd1d2429030f7695e3083af001f84e8`.
- Formal `TCGA_LAML/08_manifest/artifact_inventory.tsv`, size `1,968`, SHA-256
  `75192111f01856593579d8b06b7bed99d60d9ede2963ed778b9a3bb8bd6c2467`;
  all `15/15` rows matched current file size and SHA-256.
- Formal canonical raw:
  `/home/yangeforever/Lab_Project/Public_GDC/TCGA_LAML/03_expression/TCGA-LAML_gene_by_case_unstranded_raw_counts.tsv`, size
  `27,312,328`, SHA-256
  `05b3afac273fae2a4ffe157276460adb314cc3ac421977977c6975ff2a4945cd`.

No Formal installation, formal TCGA-LAML result, protected Git object, tag, or
remote ref was modified.

## Evidence and handoff state

This directory reuses the Stage 6 evidence shape without introducing a new
schema or framework:

- `evidence-index.txt`
- `qualification-matrix.tsv`
- `SOP-GDC-001_Stage_7_WSL_RC_Qualification_Report.md`
- `checksums.sha256` (created and verified after these records)

The v0.8.0 historical reports/evidence remain unchanged. The WSL evidence tip
will be committed separately from the RC source authority. The Git bundle will
advertise the WSL evidence tip and annotated `v0.1.0`, with no v0.9.0 tag; the
candidate archive and its basename sidecar remain independent handoff
artifacts. Exact final handoff identities are recorded in the final response
after bundle creation.

## Final WSL status

`STAGE 7 WSL RC QUALIFICATION PASS`

`MAC QUALIFICATION HANDOFF READY`

`STAGE 7 REMAINS OPEN`

`PUSH / MERGE / TAG / RELEASE / v1.0.0 NOT AUTHORIZED`
