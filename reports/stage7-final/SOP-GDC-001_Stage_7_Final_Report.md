# SOP-GDC-001 Stage 7 local RC close report

Status: LOCAL RC CLOSE — WSL and native macOS arm64 qualification evidence
integrated by strict fast-forward. Stage 7 remains open pending the separately
authorized remote `dev/v0.9.0` checkpoint.

## Applicable instructions and boundary

- Applicable instruction: `/home/yangeforever/SOP_GDC_Development/AGENTS.md`.
- Instruction SHA-256:
  `2a7a41ffdba1931e5185438aa64fe1f5c8a196f176cf061724d9a437e752babc`.
- Scope: shared development root and this repository.
- No repository-root or deeper `AGENTS.md` or `AGENTS.override.md` exists.
- Order: the shared-root instruction applies to the repository; the direct
  Stage 7 user authorization supplies the narrower current operation boundary.
  No conflict was found.
- This close performed no candidate rebuild, platform/source/lifecycle/scientific
  rerun, push, merge to main, tag, release, deployment, Formal installation,
  production supersede, or v1.0.0 operation.

## Entry and Stage 7 identity

The WSL integration entry was exact and clean:

- Branch: `dev/v0.9.0`.
- HEAD: `2d6a839fab49bc005a248e5ebe708abfea7da03b`.
- Tree: `15677b1dcc8ff997ef6786e113ef96d1524a5317`.
- Direct parent / RC source commit: `69d200ce1426ca0fcc2cad49f314af182a1d5845`.
- RC source tree: `ee19e4263e6ec3e11e5356f10d185b9667447fc7`.
- Working tree: clean.
- Local `refs/remotes/origin/dev/v0.9.0` and local tag `v0.9.0`: absent.
- Live remote `refs/heads/dev/v0.9.0` and live `refs/tags/v0.9.0`: absent.
- Local `dev/v0.8.0`, local `refs/remotes/origin/dev/v0.8.0`, and live
  `refs/heads/dev/v0.8.0`: `6341f71992a512e783d883f8da261616bfcfae5c`.
- Local `refs/remotes/origin/main` and live `refs/heads/main`:
  `a0858da81ac42178026fce2f8b1df36cea8fe223`.
- Local annotated `v0.1.0` tag object:
  `3fd77f2c8c3c703423dfa38501f1f92430c747dc`; peeled commit:
  `a0858da81ac42178026fce2f8b1df36cea8fe223`.

The current `dev/v0.9.0` branch was fast-forwarded from the WSL evidence tip
to the returned Mac evidence tip. It was not merged to another branch.

## Canonical candidate readback

- Path: `/home/yangeforever/SOP_GDC_Development/SOP-GDC-001-v0.9.0.tar.gz`.
- Filename: `SOP-GDC-001-v0.9.0.tar.gz`.
- Size: `33,173,401` bytes.
- SHA-256: `aafc0dcc3bef0a753ac78a29b272745ae84c27873c92358395da49c96e5560e3`.
- Sidecar: `/home/yangeforever/SOP_GDC_Development/SOP-GDC-001-v0.9.0.tar.gz.sha256`.
- Sidecar SHA-256:
  `924836ad1cfe95f023546942ce8c307760f2b160bad5ca5c1ae75b35e599c534`.
- Sidecar content is basename-only:
  `aafc0dcc3bef0a753ac78a29b272745ae84c27873c92358395da49c96e5560e3  SOP-GDC-001-v0.9.0.tar.gz`.
- Direct archive-directory `sha256sum --check --strict`: PASS.
- Tar readback: manifest format `2`; `19` file members; `29` total members
  (`19` files and `10` directories); safe regular-file/directory namespace.
- Internal `SHA256SUMS`: `18` records (`17` payload entries plus manifest
  self-checksum); all records PASS. The only engine is
  `engine/SOP_GDC_001_v0.9.0.py`.
- WSL DTT 2.3 SHA-256:
  `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`.
- macOS arm64 DTT 2.3 SHA-256:
  `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`.
- GENCODE v36 table SHA-256:
  `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`.
- GENCODE v36 provenance SHA-256:
  `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`.
- GENCODE axis SHA-256:
  `e232d9faba2a4378e45f925fd1f3309cde20972cc1953d30bf0149f1971a6cf1`.
- Stage 6 canonical raw SHA-256:
  `663b54927eb66b1422d621a79ec86ed908b321c2527473d0d6393de9bba62e85`;
  shape `60,660` unique gene rows by `151` unique sample columns.
- DTT, GENCODE, license, provenance, and lifecycle inventory identities match
  the accepted WSL evidence; no second candidate was built.

## Mac return verification and integration

Return bundle:

- Path: `/home/yangeforever/SOP_GDC_Development/SOP-GDC-001-dev-v0.9.0-s7mac-return.gitbundle`.
- Size: `1,103,744` bytes.
- SHA-256:
  `dc36861f5086b99bacf1cd51b631d1c83fbf5498fbbed2daa45b1b0ec1945a49`.
- Sidecar:
  `/home/yangeforever/SOP_GDC_Development/SOP-GDC-001-dev-v0.9.0-s7mac-return.gitbundle.sha256`.
- Sidecar SHA-256:
  `7fd1a9ab0a73ec891840be019263ffdb6a48c6cd06247b36b87eb24c0c98bbbc`.
- Sidecar direct strict check: PASS; content uses the bundle basename.
- `git bundle verify`: PASS; complete SHA-1 history.
- Advertised refs: `refs/heads/dev/v0.9.0` at
  `403659467b6cc4578c67551c9f3001c9e3ffa5a3` and annotated
  `refs/tags/v0.1.0` at
  `3fd77f2c8c3c703423dfa38501f1f92430c747dc`.
- The formal tag object is type `tag` and peels to formal main
  `a0858da81ac42178026fce2f8b1df36cea8fe223`.

The bundle branch was imported only to the temporary ref
`refs/remotes/stage7-mac/dev/v0.9.0`. Before integration, its exact readback
was:

- Tip: `403659467b6cc4578c67551c9f3001c9e3ffa5a3`.
- Direct parent: `2d6a839fab49bc005a248e5ebe708abfea7da03b`.
- Tree: `9580d5a58cb9d07274f38caccd5d36e4ab4faf61`.
- `2d6a839fab49bc005a248e5ebe708abfea7da03b` was an ancestor.
- Diff and `git diff --check`: only these four added files, with no manual
  evidence copy:

```text
reports/stage7-mac/SOP-GDC-001_Stage_7_Mac_Qualification_Report.md
reports/stage7-mac/qualification-matrix.tsv
reports/stage7-mac/evidence-index.txt
reports/stage7-mac/checksums.sha256
```

`git merge --ff-only refs/remotes/stage7-mac/dev/v0.9.0` succeeded. The
temporary ref was then deleted and verified absent. Post-integration identity:

- HEAD: `403659467b6cc4578c67551c9f3001c9e3ffa5a3`.
- Tree: `9580d5a58cb9d07274f38caccd5d36e4ab4faf61`.
- Direct parent: `2d6a839fab49bc005a248e5ebe708abfea7da03b`.
- Working tree: clean.
- Product source and canonical candidate: unchanged.

## Platform evidence readback

Existing platform evidence was not rewritten and was verified from its
committed strict checksum records:

- WSL: `reports/stage7-wsl/`; evidence tip
  `2d6a839fab49bc005a248e5ebe708abfea7da03b`, tree
  `15677b1dcc8ff997ef6786e113ef96d1524a5317`, RC source
  `69d200ce1426ca0fcc2cad49f314af182a1d5845`; strict checksums PASS;
  complete source suite recorded as `63/63 PASS`; WSL lifecycle and candidate
  records are consistent.
- Mac: `reports/stage7-mac/`; evidence tip
  `403659467b6cc4578c67551c9f3001c9e3ffa5a3`, tree
  `9580d5a58cb9d07274f38caccd5d36e4ab4faf61`; strict checksums PASS;
  focused tests recorded as `37/37 PASS`; native Darwin arm64, Python 3.12.4,
  lifecycle, rollback/reactivation, preservation, and Home-only records are
  consistent.
- Mac evidence records the expected initial sandbox DNS observation and the
  authorized metadata retry; the retry was successful and did not change
  active state. This is an environment observation, not a product identity
  failure.

### Combined qualification matrix

| Area | WSL | Mac | Combined requirement | Result |
|---|---|---|---|---|
| Candidate archive | `aafc0dcc3bef0a753ac78a29b272745ae84c27873c92358395da49c96e5560e3` | same exact SHA | byte-identical | MATCH |
| Sidecar | basename-only; direct strict PASS | basename-only; direct strict PASS | direct strict PASS | MATCH |
| Manifest | v2 | v2 | MATCH | MATCH |
| File/total members | 19/29 | 19/29 | MATCH | MATCH |
| Engine | v0.9.0 only | v0.9.0 only | MATCH | MATCH |
| DTT selection | WSL2 x86_64 binary | macOS arm64 binary | correct dispatcher | MATCH |
| Foreign DTT | not executed | not executed | MATCH | MATCH |
| GENCODE | frozen table/provenance/axis hashes | same frozen hashes | MATCH | MATCH |
| Fresh lifecycle | PASS | PASS | PASS | MATCH |
| Repeated install | PASS | PASS | PASS | MATCH |
| Doctor/Maintain | PASS | PASS | PASS | MATCH |
| `--list` | metadata-only; 33 projects | metadata-only; 33 projects | metadata-only | MATCH |
| Upgrade | v0.8→v0.9 PASS | PASS | PASS | MATCH |
| Rollback | PASS | PASS | PASS | MATCH |
| Retained reactivation | PASS | PASS | PASS | MATCH |
| Uninstall | PASS | PASS | PASS | MATCH |
| Home-only/preservation | PASS | PASS | PASS | MATCH |
| Scientific rerun | not required | not required | no rerun | MATCH |
| Formal protection | unchanged | unchanged | MATCH | MATCH |

Runtime paths, timestamps, and platform-specific diagnostic fields need not be
byte-identical; the scientific, product, candidate, and lifecycle identities
are exact across the two records.

## Feature freeze and scientific decision

The accepted Stage 7 product delta is limited to the already qualified:

- v0.9.0 version identity and one-to-one engine filename收束;
- basename-only existing `.sha256` sidecar generation;
- retained-release reactivation after rollback with exact manifest-owned byte
  identity checks;
- directly necessary README/help consistency updates.

No `RELEASE_NOTES.md`, standalone feature inventory, known-limitations file,
new command, schema, framework, supported platform, archive member, or second
evidence system was added. No Stage 6 evidence was modified.

The source and platform evidence establish that scientific selection,
reference, transfer, publication, output contract, DTT bytes, GENCODE bytes,
and lifecycle meaning were not changed beyond the listed release-state repair.
Therefore:

`NO PRODUCTION-LIKE SCIENTIFIC RERUN REQUIRED`

No source suite, lifecycle, metadata, Maintain, platform qualification, or
scientific run was repeated in this integration turn; these are strict
readbacks of the already accepted exact candidate and platform records.

## Formal protection and remote checkpoint

Protected readback remains unchanged:

- Formal main commit: `a0858da81ac42178026fce2f8b1df36cea8fe223` (type
  `commit`).
- Annotated `v0.1.0` tag object: `3fd77f2c8c3c703423dfa38501f1f92430c747dc`
  (type `tag`), peeled formal main exact.
- Formal launcher `/home/yangeforever/.local/bin/SOP-GDC-001`: size `529`,
  SHA-256 `930174ab13f12d01d68e35ae769dca7a09d23a9838132f59a5c2dc04dba8fe94`.
- Formal core `/home/yangeforever/.local/share/SOP-GDC-001/SOP_GDC_001_v0.1.0.py`:
  size `97,112`, SHA-256
  `13b5eebf271f0450f98bc0f7fa7008160a7df5e2921073a89e0d02ddf9a3edbc`.
- Formal `TCGA_LAML/SUCCESS`: SHA-256
  `5c3d275f360740e1d6e86fc27d7151bdcc4a7c2d705e082edbe7171ca2e1948b`.
- Formal `run_manifest.json`: SHA-256
  `57ea6f9e63ba81e85c78561e07a5cebe7bd1d2429030f7695e3083af001f84e8`.
- Formal `artifact_inventory.tsv`: SHA-256
  `75192111f01856593579d8b06b7bed99d60d9ede2963ed778b9a3bb8bd6c2467`;
  existing inventory readback remains `15/15`.
- Formal canonical raw: size `27,312,328`, SHA-256
  `05b3afac273fae2a4ffe157276460adb314cc3ac421977977c6975ff2a4945cd`.

Live remote verification retains the protected v0.8.0 and formal main/tag
identities and confirms live `dev/v0.9.0` is absent. Local
`refs/remotes/origin/dev/v0.9.0` and local/live `v0.9.0` tags remain absent.
No push was performed; the remote v0.9.0 checkpoint is pending separate
authorization.

## Local close evidence

This directory contains only the final evidence records in the established
Stage 6/Stage 7 evidence style:

- `SOP-GDC-001_Stage_7_Final_Report.md`
- `combined-qualification-matrix.tsv`
- `evidence-index.txt`
- `checksums.sha256`

Final evidence checksums use relative paths and are verified from this
directory with `sha256sum --check --strict`. The close commit is required to
have direct parent Mac evidence commit `403659467b6cc4578c67551c9f3001c9e3ffa5a3`;
relative to that parent it adds only `reports/stage7-final/`. Candidate and
handoff artifacts remain outside Git.
