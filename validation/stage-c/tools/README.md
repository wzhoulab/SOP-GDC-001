# Stage C validation tools (stage-local)

These files are verbatim copies of the stage-local validation harness used for
the Stage C full-TCGA run. They are **not part of the product bundle** and add
no product behavior. They are included so the per-project verification and the
independent source comparison can be reproduced from these records.

| File | Purpose |
| --- | --- |
| `verify_project.py` | Per-project verification of a published result tree: eligibility/identity (selected file-to-sample one-to-one mapping, membership, ELIGIBLE, delivered subset), completeness, canonical matrix axes/header/ordering, sampled value semantics, `SUCCESS`/inventory hashes, validation checks, Run README. |
| `source_spotcheck.py` | Independent source-value spot check: re-acquires two published source files per COMPLETE project with the bundled DTT and compares them cell-by-cell with the published matrices. |
| `scan.py` | Sequential per-project driver: installed command with All samples + All, bounded per-project timeout, coverage rows, per-project verification JSON. |
| `supervise.py` | Stage supervisor: spot checks, record-only of completed orphaned trees, bounded retries for non-COMPLETE rows, final all-project re-verification. |
| `assemble_evidence.py` | Builds the normalized coverage table and the review-facing evidence under `validation/stage-c/`. |
| `list_and_estimate.py` | Captures the official project list and the product `--list` comparison, plus the metadata-only candidate estimate. |

## Invocation (stage space)

```bash
python3 harness/scan.py --limit 40 --timeout-seconds 9000
python3 harness/scan.py --reverify
python3 harness/source_spotcheck.py TCGA-CHOL
python3 harness/verify_project.py TCGA-CHOL
python3 harness/assemble_evidence.py
```

## Source-value comparison semantics (`source_spotcheck.py`)

- Sample selection: for a COMPLETE project, `random.Random(20260926).sample()`
  picks 2 files from `08_manifest/gdc_source_manifest.tsv`. Each file maps
  through the selected row of `01_metadata/<PROJECT>_sample_file_mapping.tsv`
  (`selected == true`) to one `sample_submitter_id`; that value is located as a
  column label in the published raw matrix header.
- Row selection: the 12 sampled gene rows are `floor(i * 60660 / 12)` =
  `i * 5055` for `i = 0..11` (0, 5055, ..., 55550), deterministic over the
  60,660-row canonical axis.
- Source columns: STAR-Counts TSV `unstranded` (column index 3) and
  `fpkm_uq_unstranded` (column index 8); the `N_unmapped`, `N_multimapping`,
  `N_noFeature`, and `N_ambiguous` technical rows are skipped.
- Comparison: **exact string equality** with the published representation; no
  numeric tolerance is applied. Expected raw = source `unstranded` value, or
  `NA` when the source value is empty/`NA`. Expected display =
  `format(log2(float(fpkm_uq) + 1.0), ".12g")`, or `NA` when the source value
  is empty/`NA`; the product uses the same `.12g` formatting for display values
  (`display_value`, engine line 1065).
- Counting units: `values_checked` counts **sampled gene positions** (12 per
  file, 24 per project). Each position performs **two scalar comparisons**
  (raw count and display value), so the 33-project record is 792 sampled gene
  positions / 1,584 scalar comparisons. `mismatches` counts positions where at
  least one of the two comparisons differs. Source file ID, MD5, and size are
  verified before comparison.
- Per-project verifier counting: `verify_project.py` checks 600 sampled
  positions per project (200 evenly spaced gene rows × the first/middle/last
  delivered sample columns); its `values_checked` counts those positions.
- Reproducibility check (2026-09-27): re-running
  `python3 harness/source_spotcheck.py TCGA-CHOL` reproduced a byte-identical
  JSON, SHA-256
  `bf300133399428e41f1278163cf8b52eae89f73dbd6d16ee0cfa1ff832709e21`.

## Version note

These are the exact final versions used for the recorded runs: the final
all-project re-verification used `verify_project.py` with the
mapping/eligibility checks, and `source_spotcheck.py` is unchanged since the
first recorded spot check. File checksums are listed in
`../checksums.sha256`.
