# SOP-GDC-001 v1.1.0 Stage B Verification Report

## Scope and authority

This record documents the Stage B revision implementation and verification for
the SOP-GDC-001 v1.1.0 candidate under
[issue #2](https://github.com/wzhoulab/SOP-GDC-001/issues/2). It does not create
a Formal release, a tag, a GitHub Release, or a Current Formal designation.
v1.0.0 remains the Current Formal release.

## Source identity

- Base: `4fcef41ac38958d6ab692d9e7ba9f5223b1d9cbd` (v1.0.0).
- Stage branch: `work/v1.1.0-stage-b` (local; not pushed).
- Implementation commit: `ad57e89` (P1-P5, lifecycle, repository alignment).
- Archive-route correction commit: `1014886` (validate a newer candidate by its
  own version instead of the running module's version).
- Working tree at verification: clean.
- Adopted BENEDICT revision: `3081ead99eb349053aca5753caf92fc9a294c239`.

## Candidate identity

- Archive: `SOP-GDC-001-v1.1.0.tar.gz`, 33,180,891 bytes, SHA-256
  `aa9c0a689d58c13001d60baa7620c7c5a4b8e2b3d3530f14a578cb9a83543e7a`.
- Built twice from the committed tree through `scripts/build_bundle.py` with the
  formal v1.0.0 bundle's frozen DTT 2.3 binaries; both builds produced the same
  SHA-256.
- External sidecar verified; internal `SHA256SUMS` verified for every declared
  file; `RELEASE_MANIFEST.json` format 2 declares 20 file members including
  `config/product_dependencies.tsv`; bundle payloads are byte-identical to the
  committed source files.

## Source and focused tests

- 79 focused tests pass on WSL2 x86_64 with `/usr/bin/python3` 3.14.4:
  contract/P1-P5 `35`, lifecycle `24`, platform `7`, management `13`.
- New coverage includes 50-sample progress counts (including <50, exact
  multiples, and resumed verified sources), menu mapping/quit/retry, legacy
  exact gene_type acceptance (including `misc_RNA` and `TEC`), the seven-section
  Run README with Methods length and small-RNA limitations, v1.0.0 accepted
  result recognition and repair, v1.0.0 staging refusal, the exact uninstall
  prompt, archive upgrade discovery/sidecar/ALREADY_CURRENT failures, and the
  candidate declaration parameterization.

## Lifecycle verification (isolated HOME, WSL2 x86_64)

Evidence: `lifecycle-verification.log`.

1. Formal v1.0.0 installed from its published bundle: `SOP-GDC-001 1.0.0`.
2. The installed v1.0.0 command rejects `--upgrade` (`CLI_MISUSE`, exit 2), as
   documented.
3. Candidate bundle-root first upgrade: `Upgraded: SOP-GDC-001 1.0.0 -> 1.1.0`,
   exit 0. Installed manifest: `sop_version 1.1.0`, `active_release 1.1.0`,
   `previous_releases ['1.0.0']`; `--version` 1.1.0; `--status` HEALTHY;
   v1.0.0 release retained for rollback; user sentinel preserved.
4. Installed-command archive route: `--upgrade` with the single archive in Home
   and `--upgrade --from <archive>` both report `ALREADY_CURRENT` (exit 0).
5. Home-only enforcement: invoking `--upgrade` from a Home subdirectory returns
   `HOME_ONLY_REFUSE` (exit 2).
6. Future-version archive route exercised with a clearly test-only v1.1.1
   candidate built from the same source (SHA-256
   `249b9e437df09397e6ab65a483fda933ee9daa6d91ced0a529f00e97a33777ad`):
   `Upgraded: SOP-GDC-001 1.1.0 -> 1.1.1`, manifest active 1.1.1, previous
   `['1.1.0']`; rollback returned to 1.1.0; uninstall with the exact
   `Continue uninstall? [Y/N]` prompt removed only product-owned objects.
7. User data and archives were preserved through upgrade, rollback, and
   uninstall; the product root was removed cleanly.

## Real project verification (candidate installed entry, WSL2 x86_64)

Evidence: `tcga-chol-real-run.log`, `real-run-verification.txt`.

- Project: TCGA-CHOL at GDC release 46.0 (2026-08-10); scope All samples; gene
  type miRNA; 44 selected source files (185,940,909 estimated source bytes).
- Entry: installed `SOP-GDC-001 TCGA-CHOL` from an isolated Home; exit 0;
  status COMPLETE; 44/44 samples delivered; derived miRNA raw/display pair
  produced.
- Terminal behavior: `[STAGE]` lines for metadata, download, verification,
  matrix building, and validation/publication; `Downloaded: 44/44 samples`;
  `[SUCCESS]` with the result path.
- Canonical matrices: 60,660 gene rows x 44 sample columns; derived miRNA:
  1,881 rows. All 10 `validation_checks.tsv` entries are PASS.
- Six-type focused check against the real canonical raw matrix: protein_coding
  19,962, lncRNA 16,901, miRNA 1,881, snRNA 1,901, snoRNA 943, rRNA 47 rows,
  matching the GENCODE v36 reference counts; gene-ID sets and order, values,
  and sample-column order are preserved; the shipped derived miRNA file is
  byte-identical to a fresh derivation from the canonical raw matrix.
- Generated README: seven sections in order; Methods draft two sentences;
  small-RNA limitation present.
- Protection behavior on the same installed product: a repeated run on the
  accepted COMPLETE result ends with `[FAIL]`/`COMPLETE_REFUSE` (exit 3) and no
  network or mutation; `--list` outside Home ends with `HOME_ONLY_REFUSE`
  (exit 2); no staging or verified-source residue remains.

## Version-boundary behavior

- A v1.0.0 accepted COMPLETE result keeps its no-clobber protection; a v1.0.0
  accepted PARTIAL result is still recognized and repairable under its frozen
  plan (focused tests).
- A v1.0.0 unfinished initial staging area is refused as an identity mismatch
  without deleting anything (focused test and CHANGELOG note).
- `reports/` evidence moved to `validation/` with original bytes; stage 7-8
  checksums verify in place and stages 4-6 plus post-stage5 verify through the
  documented prefix mapping.

## Limitations and pending verification

- macOS arm64 was not available in this session. Its lifecycle behaviors and
  the affected menu/progress/terminal paths are not verified here; the
  conditional platform re-verification remains open for Stage B review.
- The real transfer used one small project (TCGA-CHOL) only; it does not
  constitute the P6 full TCGA coverage claim.
- The future-version archive route was verified with a test-only candidate and
  does not create any release identity for it.

## P6 handoff notes

- GDC release and project list must be re-queried at execution time; the Stage A
  snapshot (33 projects, 11,505 candidate files, 11,370 samples, 45.40 GiB at
  2026-09-26T19:21:01Z) is a candidate-source size, not a transfer ceiling.
- Output calibration from this run: 41 MB result tree for 44 samples including
  the derived miRNA pair (36 MB in `03_expression`), about 0.8-0.9 MB per
  sample for canonical-plus-one-derived; an All samples + All full scan should
  be smaller per sample and is roughly 9-11 GB across the current project set.
- Use an isolated Home and the existing no-clobber contract for the full scan;
  do not add a product batch capability.

## Post-review addendum: P4 evidence correction

The Stage B delivery comment cited Stage A's metadata-only `--list` run as
support for P4. That run used the v1.0.0 bundle entry and only reproduced the
old column misalignment; it cannot serve as evidence for the revised v1.1.0
candidate. The Stage A result remains a historical record and is not relabeled
here.

New installed-candidate verification (evidence: `p4-list-verification.log`):

- Candidate: `SOP-GDC-001-v1.1.0.tar.gz` SHA-256
  `aa9c0a689d58c13001d60baa7620c7c5a4b8e2b3d3530f14a578cb9a83543e7a`; the
  installed release core is byte-identical to the candidate engine (SHA-256
  `06ab9d1ae37843100a8f844e8c844b67b3bacdd1f7224621a39cb66dd3a00174`);
  installed active release 1.1.0.
- Commands from the isolated Home: `SOP-GDC-001 --version` returned
  `SOP-GDC-001 1.1.0` with exit 0; `SOP-GDC-001 --list` returned exit 0 and
  is metadata-only. Query time 2026-09-26T20:09:15Z; output reported
  `Current TCGA projects: 33` and `GDC release: 46.0`.
- Alignment: the header is `PROJECT ID  PROJECT NAME`; every row equals the
  project ID left-padded to the first-column width of 10 plus exactly two
  spaces plus the full project name. An independent metadata-only GDC API
  query returned the same 33 project IDs and names; the output is sorted by
  project ID and no identifier or name is truncated.
- Result: P4 is verified for the v1.1.0 candidate installed entry. This
  addendum corrects the earlier cross-version evidence attribution.

## Post-review addendum 2: R1-R4 fixes and re-verification

Fix commit: `ee435c7850ba96612ad6f152965fc7f6f809b95c` (R1-R4 code, tests,
and docs; it also carries the first evidence bundle). Final candidate:
`SOP-GDC-001-v1.1.0.tar.gz`, SHA-256
`cf5d2b4e5c82c9212aacd4e01f722eb6f7f039dd2a364fe58efef8828c0a9eb6`, rebuilt
from that commit after a final wording refinement; the intermediate build
`7fbe0c75...` from `e69f4df` was superseded and is not used for the final
mapping. The earlier Stage B candidate `aa9c0a68...` (from `1014886`) remains
the historical identity of that submission. The verification logs in this
directory record the final candidate run.

### R1 - upgrade identity and version ordering

- Same-version archives are accepted as `ALREADY_CURRENT` only when the
  candidate content identity matches the active release. The comparison reuses
  the existing bundle-to-install path mapping and ownership records; retained
  predecessor releases are outside the active identity.
- Ordinary upgrades require a strictly newer candidate; an older archive is
  refused before any staging. Rollback and exact reactivation semantics are
  unchanged.
- Real-chain evidence (`r1-r4-lifecycle-verification.log`): identical archive
  returns `ALREADY_CURRENT`; a same-version archive with altered content is
  refused (`same-version candidate identity does not match`); a v0.9.0 archive
  is refused (`older than the active release`); the installed release list is
  unchanged after both refusals; user data is preserved.

### R2 - declaration trust boundary and archive verification

- Payload paths, modes, hashes, and internal checksums are validated before any
  runtime is consulted. The archive route passes the installed release's
  platform runtime and never imports candidate Python; the bundle-root route
  loads its own sibling runtime only after the integrity checks.
- Checksum verification, namespace validation, and extraction now share one
  open archive object. Disallowed file modes (not 0644/0755), directory modes
  (not 0755), sparse members, links, and special members are rejected before
  extraction.
- Focused regressions: a candidate whose `platform_runtime.py` writes a
  sentinel is refused without creating the sentinel; mode-violating archives
  are rejected and leave the installation unchanged; the sidecar/checksum and
  namespace failure paths preserve the installation.

### R3 - observable counts on interruption and reuse

- The transfer finally-boundary reports the known verified count when a
  catchable interruption or failure propagates, without forcing m/m and
  without repeating an already printed final line.
- Reused verified sources are explained on the terminal separately from
  downloaded samples (`Reused: n/m ...`), and retries do not double count.
- Focused regressions cover a reused sample followed by an interrupt
  (`Downloaded: 1/2 samples`), a permanent failure (`Downloaded: 0/1
  samples`), and a first-round failure repaired by retry (single `2/2` line).

### R4 - researcher interaction and Run README

- The accepted sample scope is echoed immediately, before the gene-type menu.
- A pre-execution cancellation reports `Cancelled: ... did not start` with the
  existing `STOPPED_FOR_REVIEW` state and no failure marker or Doctor
  troubleshooting guidance.
- Preflight no longer prints the full 40-type gene expansion; the seven-item
  menu plus the exact-input hint remains, and exact gene_type strings stay
  accepted.
- The Run README Next steps no longer require the researcher to inspect
  machine records; the trailing machine-record sentence was removed. Canonical
  and derived counts are reported separately (derived sample columns and gene
  rows), including zero-sample derived selections.
- Regeneration from the published TCGA-CHOL run facts with the fixed generator
  (`readme-regeneration-check.txt`, no download): delivered 44/44, derived
  miRNA covers 44/44 planned sample columns in the All samples scope and 1,881
  gene rows; seven sections in order; Methods two sentences; no machine-record
  burden. CHOL matrix evidence is inherited because the matrix logic is
  unchanged.

### Re-verification scope and remaining limits

- Candidate rebuilt from the fix commit and internally reverified; the
  installed-candidate `--version`/metadata-only `--list` re-check passed on the
  revised candidate (`p4-list-verification-r14.log`): 33 projects, GDC release
  46.0, aligned columns, exact API set.
- The test-only v1.1.1 archive upgrade, rollback, and uninstall still pass with
  the fixed implementation.
- macOS arm64 remains unverified in this environment; P6 has not started; the
  TCGA-CHOL run was not repeated (no new download).
