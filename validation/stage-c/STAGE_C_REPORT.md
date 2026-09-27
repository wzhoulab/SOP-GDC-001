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
  TCGA-BLCA exited with a staging-path write error while a relaunched batch
  resumed the same staging (103 samples reused, 325 transferred) to COMPLETE.
  A partially downloaded BRCA run (interrupted between tool sessions) was
  likewise resumed through the product's exact-staging path rather than
  restarted or bypassed.
- Two coverage rows (TCGA-BRCA, TCGA-LIHC) are record-only observations: the
  product process ran to completion outside the driver, so its exit code was
  not captured. For those rows `record_mode = record-only`, `exit_code =
  NOT_CAPTURED`, the run window is recovered from the run manifest
  (`started_at_utc` / `completed_at_utc`), and the observation time is kept in
  `recorded_at_utc`. Status is taken from the published result tree and stage
  verification, not from an inferred process exit code.
- The stage-local verification and spot-check code is preserved verbatim under
  `tools/` (see `tools/README.md`); the per-project and comparison records are
  reproducible from those scripts.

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
- values: 200 evenly spaced gene rows against the first/middle/last delivered
  sample columns (600 sampled positions per project) are checked for
  non-negative integer raw counts, NA propagation to display, and raw zero ->
  display zero; `values_checked` counts these positions, and the sample is
  reproducible and recorded per project in `verify/<PROJECT>.json`;
- publication: `SUCCESS` marker agrees with the run manifest and inventory
  hash; every inventory entry matches path, size, and SHA-256; all validation
  checks PASS; the Run README has the seven sections, a Methods draft within
  the sentence limit, correct delivered counts, and no machine-record chores.

## Independent source spot checks

For every COMPLETE project, the existing stage spot-check script re-acquires a
small number of published source files with the product's own bundled DTT and
compares them cell-by-cell with the published matrices. The script that
produced these records is preserved verbatim under `tools/source_spotcheck.py`:

- selection: fixed seed 20260926 picks 2 files per project from
  `08_manifest/gdc_source_manifest.tsv`; each file maps through the selected
  row of `01_metadata/<PROJECT>_sample_file_mapping.tsv` to one
  `sample_submitter_id`, which is the matrix column label;
- rows: 12 deterministically spaced gene rows, `floor(i * 60660 / 12)` =
  `i * 5055` (i = 0..11) on the 60,660-row canonical axis;
- comparison: exact string equality with the published representation and no
  numeric tolerance; expected raw = source `unstranded` column (index 3) or
  `NA`, expected display = `format(log2(fpkm_uq_unstranded + 1), ".12g")`
  (index 8), the same formatting the product uses, or `NA`;
- counting unit: `values_checked` counts sampled gene positions (12 per file,
  24 per project). Each position performs two scalar comparisons (raw count
  and display value), and `mismatches` counts positions with at least one
  differing comparison. The 33-project record therefore contains 792 sampled
  gene positions / 1,584 scalar comparisons, with zero mismatches.

Source file ID, MD5, and size are verified before comparison; results are under
`spotcheck/`.
Projects spot-checked: TCGA-ACC (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-BLCA (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-BRCA (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-CESC (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-CHOL (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-COAD (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-DLBC (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-ESCA (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-GBM (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-HNSC (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-KICH (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-KIRC (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-KIRP (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-LAML (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-LGG (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-LIHC (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-LUAD (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-LUSC (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-MESO (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-OV (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-PAAD (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-PCPG (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-PRAD (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-READ (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-SARC (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-SKCM (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-STAD (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-TGCT (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-THCA (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-THYM (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-UCEC (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-UCS (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched); TCGA-UVM (2 files, 24 sampled gene positions, 48 scalar comparisons, all matched).

## Fixes and evidence inheritance

No product payload change was required by the Stage C full scan. All 33
official TCGA projects completed through the accepted v1.1.0 candidate with
zero verification problems and zero independent source-value mismatches, so
the candidate digest, build source, and installed identity are unchanged and
the accepted Stage B lifecycle/menu evidence remains applicable.

Findings handled in the stage-local validation harness (not part of the
product bundle):

- The `scan.py` record-only path referenced an undefined variable and
  terminated the 2026-09-27T02:16:04Z relaunch before it wrote a coverage row;
  the already completed TCGA-BRCA tree was then recorded through `--record-only`
  after stage verification.
- The coverage table's `matrix_cols` field was written empty because the
  verifier emitted `matrix_columns`; the verifier now emits both, and the final
  coverage table is rebuilt from the final verification pass.
- Verification exceptions no longer terminate the scan batch; an absent or
  malformed result tree is recorded as its actual state, so a legitimate
  no-result outcome cannot be mistaken for a driver fault.
- Per-project verification was strengthened for this review with selected
  file-to-sample one-to-one mapping, project membership, ELIGIBLE status, and
  delivered-subset-of-planned checks, in addition to the existing
  eligibility/completeness/matrix/value/publication checks; every official
  project was re-verified with the strengthened verifier in the final pass
  (all PASS, zero problems).
- The GDC `/status` field path in the evidence-assembly helper was corrected.
- After a session interruption terminated the first batch driver (TCGA-LIHC's
  product process continued as an orphan), the stage supervisor was re-detached
  with `setsid`; the finished LIHC tree was recorded with `--record-only` and
  the remaining 17 projects ran sequentially to completion under the
  supervisor.

Observed interruption handling on WSL2 x86_64: a superseded first TCGA-BLCA
attempt exited with a staging-path write error while a relaunched batch
resumed the same staging (103 verified samples reused) and completed; TCGA-BRCA
resumed across tool sessions with 1200 reused samples; TCGA-LIHC continued as
an orphaned product process and was recorded after completion. No product
defect was identified.

## macOS arm64 continuation

At the WSL handoff, no usable macOS route existed in that environment. The
historical continuation is `macos-continuation-checklist.md`. Native Mac
execution has since completed on the unchanged candidate; see
[the Mac report](macos/REPORT.md) for exact scope, evidence and limitations.
The WSL records below retain their original platform identity. Independent
reviewer acceptance of the combined Stage C handoff remains outstanding.

## Results and limitations

- Official denominator at query time: 33 TCGA projects (query 2026-09-26T20:53:47Z, GDC release 46.0 of 2026-08-10); coverage rows: 33.
- COMPLETE projects: TCGA-ACC, TCGA-BLCA, TCGA-BRCA, TCGA-CESC, TCGA-CHOL, TCGA-COAD, TCGA-DLBC, TCGA-ESCA, TCGA-GBM, TCGA-HNSC, TCGA-KICH, TCGA-KIRC, TCGA-KIRP, TCGA-LAML, TCGA-LGG, TCGA-LIHC, TCGA-LUAD, TCGA-LUSC, TCGA-MESO, TCGA-OV, TCGA-PAAD, TCGA-PCPG, TCGA-PRAD, TCGA-READ, TCGA-SARC, TCGA-SKCM, TCGA-STAD, TCGA-TGCT, TCGA-THCA, TCGA-THYM, TCGA-UCEC, TCGA-UCS, TCGA-UVM
- PARTIAL projects: none
- Other outcomes: none
- Record-only observation rows (status taken from the published result tree; product process exit code not captured): TCGA-BRCA, TCGA-LIHC
- Selected source-file bytes (`selected_source_bytes`; not matrix size and not measured network traffic): 44.35 GiB
- Projects with verification problems: none
- Final list drift check: {"checked_at_utc": "2026-09-27T17:35:10Z", "initial_release": {"major": 46, "minor": 0, "release_date": "2026-08-10"}, "current_release": {"major": 46, "minor": 0, "release_date": "2026-08-10"}, "initial_count": 33, "current_count": 33, "added": [], "removed": [], "renamed": []}
- Result trees remain under the stage verification Home; matrices and raw downloads are not copied into Git.
