# TCGA-CHOL — Run report

**SOP:** SOP-GDC-001 1.1.0  
**Run:** TCGA-CHOL · **Date:** 2026-09-27T17:45:57Z

## 1. Run summary

**Outcome: COMPLETE — all planned samples were delivered and validated.**

Released open harmonized TCGA RNA-seq expression data for TCGA-CHOL (GDC data release 46.0, 2026-08-10) were selected, transferred, and organized into canonical all-samples/all-genes matrices.

- **Delivered:** 44 of 44 planned samples (one matrix column each); default selection, no separate derived pair.
- **Coverage:** All samples and all genes; canonical matrices cover every delivered sample and the full GENCODE v36 axis.
- **Main limitation:** No run-specific limitation was recorded beyond the documented product boundaries.
- **Start here:** [Canonical raw counts](03_expression/TCGA_CHOL_all_samples_all_genes_unstranded_raw_counts.tsv)

## 2. Methods draft

*Suggested wording for researcher review and adaptation.*

Released open harmonized TCGA RNA-seq gene expression quantification files (STAR - Counts, TSV) for TCGA-CHOL were selected from GDC data release 46.0, excluding DNU, Center QC failed, and Redaction lineages and resolving sample file replicates with Broad GDAC RNA precedence H > R > T. Unstranded raw counts and log2(FPKM-UQ + 1) display values were organized on the GENCODE v36 gene axis (60,660 genes); missing values are recorded as NA and source zeros remain 0.

## 3. Key outputs

The canonical raw matrix is the recommended first file for count-based analysis; the display matrix carries the same sample and gene identity on the log2(FPKM-UQ + 1) scale.

| Output | File | Contents | Intended use |
| --- | --- | --- | --- |
| Canonical raw counts | [TCGA_CHOL_all_samples_all_genes_unstranded_raw_counts.tsv](03_expression/TCGA_CHOL_all_samples_all_genes_unstranded_raw_counts.tsv) | Unstranded counts for all delivered samples and the full GENCODE v36 axis (60660 genes) | Primary matrix for count-based analysis; values are source counts without normalization. |
| Canonical display values | [TCGA_CHOL_all_samples_all_genes_log2_fpkm_uq_plus_1.tsv](03_expression/TCGA_CHOL_all_samples_all_genes_log2_fpkm_uq_plus_1.tsv) | log2(FPKM-UQ + 1) values for the same samples and gene axis | Display-scale companion of the canonical raw matrix for the same samples. |

## 4. Next steps

1. Use the canonical raw or display matrix, or the derived pair for the requested selection, as the starting point for downstream analysis; the key-output table above gives each file's role.
2. Keep the derived pair's scope and gene-type selection in mind when combining it with the canonical all-samples/all-genes matrices.
3. No recovery action is required for this result.

## 5. Inputs and task scope

- **Data source and input:** GDC project TCGA-CHOL (Cholangiocarcinoma), released open harmonized RNA-Seq STAR - Counts TSV expression files.
- **Organism:** Homo sapiens (TCGA program).
- **Selected task:** Canonical all samples + all genes; requested derived selection: All samples + ALL.
- **Analysis or delivery unit:** One unique GDC sample per matrix column, named by the exact sample.submitter_id.

| Scope | Count and unit | Meaning |
| --- | --- | --- |
| Selected for this task | 44 samples | Samples with accepted expression files after annotation exclusions and eligibility checks. |
| Expected delivery | 44 canonical sample columns | The canonical pair always covers all delivered samples and genes; the derived pair carries its own sample columns for the requested selection. |
| Accepted or delivered | 44 canonical samples | Samples whose selected file passed size and MD5 verification and is present in the matrices. |
| Excluded before selection | 110 samples | Samples excluded by DNU, Center QC failed, Redaction, or unsupported-file eligibility; recorded in 01_metadata. |
| Not completed | 0 samples | Planned samples whose transfer permanently failed; recorded in 08_manifest. |
| Unresolved scope | None | The selection basis was fully resolved from the GDC release recorded for this run. |

## 6. Processing and interpretation

GDC provided the source expression values; this SOP performed selection, exclusion, replicate resolution, matrix organization, and derived filtering.

| Operation performed in this run | Actual method or choice | Effect on the delivered result |
| --- | --- | --- |
| Project metadata confirmation | Released/open TCGA project record | Confirms the exact project identity and release context. |
| Expression file selection | Released open harmonized RNA-Seq STAR - Counts TSV Gene Expression Quantification | Defines the candidate source files. |
| Annotation exclusions | DNU, Center QC failed, Redaction lineages only | Removes affected sample lineages; other annotations remain recorded. |
| Replicate resolution | Broad GDAC RNA precedence H > R > T, then later plate, then full aliquot barcode | Selects exactly one source file per sample. |
| Canonical matrix construction | GENCODE v36 five-column gene axis; 60,660 genes; four STAR technical rows excluded | Produces the canonical raw/display pair. |
| Derived selection | Not requested (default All samples + ALL) | No separate derived pair is produced. |

- **Reference used:** GENCODE v36 (GRCh38.p13), five-column gene table including gdc_gene_id, official symbol, Entrez, Ensembl, and gene_type.
- **Data organization:** Matrix rows follow the GENCODE v36 axis order; columns are delivered samples named by sample.submitter_id in C-locale byte order.
- **Values and scale:** Raw matrices contain unstranded counts; display matrices contain log2(FPKM-UQ + 1). Missing genes or values are NA; a source zero remains 0.
- **Relationship between outputs:** The canonical pair always covers all delivered samples and all genes; the derived pair is an exact scope/gene-type subset of the same identity rules.
- **Outside this run's scope:** Normalization, batch correction, differential expression, statistical testing, clinical interpretation, and cross-project integration were not performed.

## 7. Checks and limitations

| Check | Observed outcome | Detail |
| --- | --- | --- |
| project_is_exact_tcga | PASS | Project program metadata confirmed TCGA |
| sample_uuid_authority | PASS | sample UUID drives selection; submitter ID is column label |
| sample_header_sort | PASS | canonical columns sorted bytewise |
| annotation_allowlist | PASS | ordinary annotations retained as records |
| gencode_v36_axis | PASS | four STAR technical rows excluded |
| canonical_raw_display | PASS | raw and log2(FPKM-UQ+1) pairs |
| scope_gene_selection | PASS | derived artifacts use canonical facts |
| dtt_backend | PASS | no API /data or fallback backend |
| source_cleanup | PASS | cleanup occurred after artifact validation |
| empty_reserved_dirs | PASS | no 04_scripts created |

**Limitations affecting use**

- No run-specific limitation was recorded beyond the documented product boundaries.
- Normalization, batch correction, statistics, and downstream interpretation are outside this SOP and were not performed.

Status: COMPLETE.
