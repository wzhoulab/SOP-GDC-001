# SOP-GDC-001 v1.1.0 Stage C verification report

## Scope and authority

This record documents the Stage C full-TCGA validation of the accepted v1.1.0
candidate under
[issue #3](https://github.com/wzhoulab/SOP-GDC-001/issues/3). It does not create
a Formal release, tag, or Current Formal designation; v1.0.0 remains Current
Formal.

## Identity

- Accepted base commit: `9145a66f00eda206ca0c1a8e432c4a5936b86d07`; Stage branch
  `work/v1.1.0-stage-c`.
- Candidate: `SOP-GDC-001-v1.1.0.tar.gz`, SHA-256
  `cf5d2b4e5c82c9212aacd4e01f722eb6f7f039dd2a364fe58efef8828c0a9eb6`; built from
  `ee435c7850ba96612ad6f152965fc7f6f809b95c`. Sidecar and internal
  `SHA256SUMS` verified before installation.
- Installed identity: `SOP-GDC-001 1.1.0` through the installed command in the
  persistent isolated Home `/home/yangeforever/SOP_GDC_Validation/stage-c/home`
  (WSL2 x86_64, `/usr/bin/python3` 3.14.4); Doctor PASS.
- Project results: `home/Lab_Project/Public_GDC/TCGA_<CODE>/` under the
  product's normal output contract.

## Official denominator

- Query time 2026-09-26T20:53:47Z; GDC release 46.0 (2026-08-10).
- 33 TCGA projects returned by the official API query; the product
  `--list` output matched the ID set and names exactly at query time.
- Metadata-only candidate estimate (same predicates as the product): 11,505
  released open harmonized STAR-Counts TSV files, 11,370 candidate samples,
  45.40 GiB of candidate source bytes; per-project 0.17-4.86 GiB.
- Files: `project_list_api.json`, `list_command.txt`, `list_comparison.json`,
  `metadata_estimate.tsv`.

## Execution protocol

- Each project was run sequentially through the installed command
  `SOP-GDC-001 <PROJECT_ID>` from the isolated Home with All samples + All
  (`1`, `1`, `P`), with bounded per-project timeout (9000 s) and process-group
  cleanup in the stage harness.
- Terminal output is retained per project under `logs/`; per-project
  verification summaries under `verify/`; the review-facing coverage table is
  `coverage.tsv`.
- Product retry/resume semantics were used; a superseded first attempt for
  TCGA-BLCA (duplicate batch relaunch reclaimed its staging path) exited with a
  staging-path error, and the retained relaunched attempt resumed exact staging
  (103 samples reused, 325 transferred) to COMPLETE. A partially downloaded
  BRCA run (interrupted between tool sessions) was likewise resumed through the
  product's exact-staging path rather than restarted or bypassed.

## Per-project verification

For every project the stage verification re-reads the published tree without
creating a second scientific authority:

- eligibility/identity: planned selected file set, one selected file per
  accepted sample, delivered set is a subset of the planned set, no duplicate
  or foreign sample columns;
- completeness: selected = delivered + failed; COMPLETE requires zero failed;
  disposition DELIVERED rows equal the manifest count;
- matrices: canonical raw and display both 60,660 rows on the five-column
  GENCODE v36 axis, identical headers, byte-sorted unique sample columns equal
  to the delivered set, no STAR technical rows, no derived pair for the
  All samples + All selection (the canonical pair itself);
- values: evenly spaced gene rows and first/middle/last sample columns are
  checked for non-negative integer raw counts, NA propagation to display, and
  raw zero -> display zero; the sample is reproducible and recorded per
  project in `verify/<PROJECT>.json`;
- publication: `SUCCESS` marker agrees with the run manifest and inventory
  hash; every inventory entry matches path, size, and SHA-256; all validation
  checks PASS; the Run README has the seven sections, a Methods draft within
  the sentence limit, correct delivered counts, and no machine-record chores.

## Independent source spot checks

For every COMPLETE project, a small number of published source files are
re-acquired with the product's own bundled DTT and compared cell-by-cell with
the published matrices (unstranded counts and log2(FPKM-UQ + 1) values), with
the source file ID, MD5, and size recorded (fixed seed, 12 evenly spaced gene
rows per file). Results under `spotcheck/`.
Projects spot-checked so far: TCGA-ACC (2 files, 24 values, all matched); TCGA-BLCA (2 files, 24 values, all matched); TCGA-BRCA (2 files, 24 values, all matched); TCGA-CESC (2 files, 24 values, all matched); TCGA-CHOL (2 files, 24 values, all matched); TCGA-DLBC (2 files, 24 values, all matched); TCGA-KIRC (2 files, 24 values, all matched).

## Fixes and evidence inheritance

No product payload change was required by the Stage C scan; any finding is listed in the final issue comment.

## macOS arm64 continuation

No usable macOS route exists in this environment. The exact minimal
continuation is `macos-continuation-checklist.md`; dual-platform completion is
not claimed here.

## Results and limitations

- Official denominator at query time: 33 TCGA projects (query 2026-09-26T20:53:47Z, GDC release 46.0 of 2026-08-10); coverage rows: 7.
- COMPLETE projects: TCGA-ACC, TCGA-BLCA, TCGA-BRCA, TCGA-CESC, TCGA-CHOL, TCGA-DLBC, TCGA-KIRC
- PARTIAL projects: none
- Other outcomes: none
- Projects with verification problems: none
- Final list drift check: {"checked_at_utc": "2026-09-27T02:43:36Z", "initial_release": {"major": 46, "minor": 0, "release_date": "2026-08-10"}, "current_release": {"major": 46, "minor": 0, "release_date": "2026-08-10"}, "initial_count": 33, "current_count": 33, "added": [], "removed": [], "renamed": []}
- Result trees remain under the stage verification Home; matrices and raw downloads are not copied into Git.
