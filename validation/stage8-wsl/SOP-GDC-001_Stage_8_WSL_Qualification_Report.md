# SOP-GDC-001 Stage 8 WSL Qualification Report

## Scope and authority

This record covers the authorized WSL implementation of release-surface
alignment for v1.0.0. It does not establish Formal release status and does not
authorize push, merge, tag, release publication, deployment, Mac qualification,
or production-result supersession.

Applicable instruction: `/home/yangeforever/SOP_GDC_Development/AGENTS.md`,
SHA-256 `2a7a41ffdba1931e5185438aa64fe1f5c8a196f176cf061724d9a437e752babc`.
No deeper instruction file applies in this repository. The Stage 8 contract
is the current authorized implementation boundary.

## Entry and source identity

The entry branch was `dev/v0.9.0` at
`ef7245003f75b544cc3a4ac04123155904b8516e`, tree
`3b4d02010ee8d4b5ce922b67faad0ec8e24b38ef`, with a clean working tree. Local
and live `dev/v0.9.0` matched that commit; local and live `dev/v1.0.0` and
v1.0.0 tags were absent. Formal main remained
`a0858da81ac42178026fce2f8b1df36cea8fe223`; the annotated v0.1.0 tag object
remained `3fd77f2c8c3c703423dfa38501f1f92430c747dc` and peeled to formal main.

Local `dev/v1.0.0` was created directly from the entry commit. The RC source
commit is `453a7fcf6790b0eaf18a88f99a4d23b0707e488b`, tree
`62365922e7b6728d026f1d2b7774ea87436210ed`, parent
`ef7245003f75b544cc3a4ac04123155904b8516e`.

## Implemented source-tree alignment

The primary engine remains at repository root and was renamed one-to-one to
`SOP_GDC_001_v1.0.0.py`. A one-line root `VERSION` containing `1.0.0` is now
the builder-validated release identity. The following implementation files
were moved to root-level lowercase `python/`:

| Source path | Bundle path |
| --- | --- |
| `python/doctor.py` | `engine/python/doctor.py` |
| `python/maintenance.py` | `engine/python/maintenance.py` |
| `python/platform_runtime.py` | `engine/python/platform_runtime.py` |
| `python/sop_gdc_lifecycle.py` | `lifecycle/sop_gdc_lifecycle.py` |

There is no `python/__init__.py`, no old root helper copy, no old source
`lifecycle/sop_gdc_lifecycle.py`, no wrapper, symlink, fallback import, or
second current engine. Builders remain under `scripts/`; tests, resources,
licenses, legacy inventory, and reports retain their responsibilities.
The v0.9-to-v1.0 predecessor was added to the existing lifecycle predecessor
allowlist so the already-defined upgrade, rollback, and retained-release
reactivation semantics work for the current predecessor.

The README was rewritten only for the release-facing user surface: formal
archive/sidecar Quick Start, WSL/macOS checksum commands, current command
surface, output and status interpretation, lifecycle boundaries, management,
scientific/provenance boundaries, exclusions, and v1.0.0 formal-identity
conditions. Builder invocation, candidate/RC wording, Mac handoff wording,
and development paths were removed. No `RELEASE_NOTES.md`, feature inventory,
command, schema, platform, or archive-member responsibility was added.

## Verification

Focused and complete non-live source checks:

- Core scientific/product tests: `27/27 PASS`.
- Lifecycle tests: `17/17 PASS`.
- Platform and management tests: `20/20 PASS`.
- Final complete source suite: `64/64 PASS`.
- `bash -n` for both launchers, import smoke checks, and `git diff --check`:
  `PASS`.
- No live GDC `/data` access, expression download, TCGA-LAML rerun, or
  production-like scientific run was performed.

The final installed metadata-only `--list` read returned 33 TCGA projects at
GDC release 46.0. In an earlier isolated attempt, DNS failure caused
`--list` and `--maintain` to return environment errors; this was not a product
identity failure. Maintain was also exercised through the controlled existing
tests, including both `NO_REVISION_NEEDED` and `REVISION_REQUIRED` paths.
The actual installed Doctor and status paths returned `PASS`/`HEALTHY`.

## Candidate identity and payload

The canonical WSL candidate is the last build after all source fixes:

- Relative handoff path: `../../SOP-GDC-001-v1.0.0.tar.gz` from this directory.
- Size: `33173765` bytes.
- SHA-256: `89dd97b594c4396a2634c289fec0b78186804166886c94f9e77e1a950b86a869`.
- Sidecar: `../../SOP-GDC-001-v1.0.0.tar.gz.sha256`.
- Sidecar SHA-256: `074c9a55d4658de526cd9dd7cc58d12b78a77992540d47e37e0608383ede43a5`.
- Sidecar content is basename-only and direct `sha256sum --check --strict`
  from the archive directory returned `OK`.
- Two independent builds were byte-identical with the SHA above.

The candidate has manifest format 2, 19 file members, 11 directory members,
and 30 total tar members. It contains 17 payload entries and 18 internal
`SHA256SUMS` rows (17 payload rows plus `RELEASE_MANIFEST.json`). The final
candidate was read by the lifecycle validator and passed its manifest,
internal checksum, safe namespace, duplicate/case-fold, member-type, and
platform checks.

File members are:

```text
README.md
RELEASE_MANIFEST.json
SHA256SUMS
SOP-GDC-001
VERSION
bin/SOP-GDC-001
engine/SOP_GDC_001_v1.0.0.py
engine/dtt/macos-arm64/gdc-client
engine/dtt/wsl2-x86_64/gdc-client
engine/python/doctor.py
engine/python/maintenance.py
engine/python/platform_runtime.py
engine/resources/gencode_v36_gene_table.tsv
engine/resources/gencode_v36_provenance.json
licenses/dtt/LICENSE
licenses/dtt/NOTICE.txt
licenses/dtt/THIRD_PARTY_NOTICES.txt
lifecycle/legacy_v0.1.0_inventory.json
lifecycle/sop_gdc_lifecycle.py
```

No old engine/helper path, source `lifecycle/` path, test, fixture, report,
script, cache, or `.git` member is present. Static payloads are byte-identical
to v0.9.0:

| Object | SHA-256 |
| --- | --- |
| WSL DTT 2.3 | `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96` |
| macOS DTT 2.3 | `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b` |
| GENCODE v36 table | `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355` |
| GENCODE provenance | `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d` |
| DTT LICENSE | `92eec75072e2b37d273909ebc704bc634796f7aa15dec14436e9677406309c4d` |
| DTT NOTICE | `144788f3905f269a6f910098b1d0abc711be8a2f8a8d009fc0b045b5e8a3993d` |
| DTT third-party notices | `d8d0a44303dd493d1b40b34fb69ca80219e8416226e6c97a960151f5ddd27dcb` |

## Isolated WSL candidate qualification

Using isolated temporary HOME and output roots, the exact candidate passed:

- fresh install;
- repeated install no-clobber with unchanged install manifest;
- installed `--version`, `--help`, and `--status`;
- installed Doctor with WSL DTT 2.3 selected and foreign macOS DTT not executed;
- metadata-only `--list` (33 projects, GDC release 46.0);
- HOME-only refusal outside HOME;
- v0.9.0 install followed by v1.0.0 upgrade;
- status, rollback to v0.9.0, retained v1.0.0 reactivation, and status;
- uninstall with user and unknown data preserved.

The installed Maintain command honestly returned `MAINTENANCE_INCOMPLETE`
when DNS was unavailable; it did not change the active release or result. The
controlled existing management tests passed the offline maintenance decision
paths. Candidate traversal/safe extraction and failure-handoff coverage remain
protected by the final source suite.

## Scientific and formal protection

The changed primary-engine lines are limited to v1.0.0 identity, the Python
source path/import, and the version-neutral accepted-record diagnostic. No
scientific selection, source identity, output contract, DTT dispatcher,
reference payload, or lifecycle transaction meaning changed. The accepted
Stage 6 anchor remains canonical raw SHA-256
`663b54927eb66b1422d621a79ec86ed908b321c2527473d0d6393de9bba62e85`, with
GENCODE axis SHA-256
`e232d9faba2a4378e45f925fd1f3309cde20972cc1953d30bf0149f1971a6cf1` and
TCGA-LAML shape `60,660 unique gene rows x 151 unique sample columns`.

Therefore: `NO PRODUCTION-LIKE SCIENTIFIC RERUN REQUIRED`.

Formal main, annotated v0.1.0 tag and peeled commit, formal v0.1.0
installation, formal TCGA-LAML result, SUCCESS, and artifact inventory were
read-only protected. The formal legacy installation readback contains only
the recorded launcher (size 529, SHA-256
`930174ab13f12d01d68e35ae769dca7a09d23a9838132f59a5c2dc04dba8fe94`) and core
(size 97112, SHA-256
`13b5eebf271f0450f98bc0f7fa7008160a7df5e2921073a89e0d02ddf9a3edbc`); no
modern `INSTALL_MANIFEST.json` is present in this v0.1.0 legacy installation.
The formal TCGA-LAML readback retained SUCCESS SHA-256
`5c3d275f360740e1d6e86fc27d7151bdcc4a7c2d705e082edbe7171ca2e1948b`, run
manifest SHA-256
`57ea6f9e63ba81e85c78561e07a5cebe7bd1d2429030f7695e3083af001f84e8`,
artifact inventory SHA-256
`75192111f01856593579d8b06b7bed99d60d9ede2963ed778b9a3bb8bd6c2467`
(`15` entries), validation summary `16` checks, and canonical raw path
`03_expression/TCGA-LAML_gene_by_case_unstranded_raw_counts.tsv` size
`27312328`, SHA-256
`05b3afac273fae2a4ffe157276460adb314cc3ac421977977c6975ff2a4945cd`.
Stage 0–7 reports/evidence were not modified. Mac qualification is deferred
to the separately authorized exact-candidate handoff.
