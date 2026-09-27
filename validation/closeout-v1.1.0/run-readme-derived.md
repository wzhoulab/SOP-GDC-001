# TCGA-CHOL — Run report

**SOP:** SOP-GDC-001 1.1.0  
**Run:** TCGA-CHOL · **Date:** 2026-09-27T17:45:57Z

## 1. Run summary

**Outcome: COMPLETE — all planned samples were delivered and validated.**

Released open harmonized TCGA RNA-seq expression data for TCGA-CHOL (GDC data release 46.0, 2026-08-10) were selected, transferred, and organized into canonical all-samples/all-genes matrices.

- **Delivered:** 44 of 44 planned samples (one matrix column each); derived protein_coding pair covers 44 of 44 planned sample columns in the Primary scope and 19962 gene rows.
- **Coverage:** Primary scope selected; canonical matrices cover all delivered samples and all genes; the derived pair carries its own sample columns for the requested scope and gene type.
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
| Derived raw counts | [TCGA_CHOL_primary_protein_coding_unstranded_raw_counts.tsv](03_expression/TCGA_CHOL_primary_protein_coding_unstranded_raw_counts.tsv) | Unstranded counts restricted to protein_coding genes (19962 rows) for the Primary scope | Count matrix for the requested scope and gene type. |
| Derived display values | [TCGA_CHOL_primary_protein_coding_log2_fpkm_uq_plus_1.tsv](03_expression/TCGA_CHOL_primary_protein_coding_log2_fpkm_uq_plus_1.tsv) | log2(FPKM-UQ + 1) for the same derived selection | Display-scale companion of the derived raw matrix. |

## 4. Next steps

1. Use the canonical raw or display matrix, or the derived pair for the requested selection, as the starting point for downstream analysis; the key-output table above gives each file's role.
2. Keep the derived pair's scope and gene-type selection in mind when combining it with the canonical all-samples/all-genes matrices.
3. No recovery action is required for this result.

## 5. Inputs and task scope

- **Data source and input:** GDC project TCGA-CHOL (Cholangiocarcinoma), released open harmonized RNA-Seq STAR - Counts TSV expression files.
- **Organism:** Homo sapiens (TCGA program).
- **Selected task:** Canonical all samples + all genes; requested derived selection: Primary + protein_coding.
- **Analysis or delivery unit:** One unique GDC sample per matrix column, named by the exact sample.submitter_id.

| Scope | Count and unit | Meaning |
| --- | --- | --- |
| Selected for this task | 44 samples | Samples with accepted expression files after annotation exclusions and eligibility checks. |
| Expected delivery | 44 canonical sample columns plus 19962 derived gene rows and up to 44 derived sample columns for the Primary scope | The canonical pair always covers all delivered samples and genes; the derived pair carries its own sample columns for the requested selection. |
| Accepted or delivered | 44 canonical samples; derived protein_coding pair carries 44 sample columns | Samples whose selected file passed size and MD5 verification and is present in the matrices. |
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
| Derived selection | Exact gene_type and sample-scope filter | Produces the requested derived raw/display pair. |

- **Reference used:** GENCODE v36 (GRCh38.p13), five-column gene table including gdc_gene_id, official symbol, Entrez, Ensembl, and gene_type.
- **Data organization:** Matrix rows follow the GENCODE v36 axis order; columns are delivered samples named by sample.submitter_id in C-locale byte order.
- **Values and scale:** Raw matrices contain unstranded counts; display matrices contain log2(FPKM-UQ + 1). Missing genes or values are NA; a source zero remains 0.
- **Relationship between outputs:** The canonical pair always covers all delivered samples and all genes; the derived pair is an exact scope/gene-type subset of the same identity rules.
- **Outside this run's scope:** Normalization, batch correction, differential expression, statistical testing, clinical interpretation, and cross-project integration were not performed.

## 7. Checks and limitations

| Check relevant to using this result | Observed outcome | Meaning for the researcher |
| --- | --- | --- |
| Exact TCGA project identity | Passed | The run confirmed the exact released TCGA project from GDC metadata before selecting expression files. |
| Sample identity authority | Passed | Each matrix column is one unique GDC sample; the column label is that sample's submitter ID. |
| Deterministic sample order | Passed | Sample columns are sorted in C-locale byte order by submitter ID, so the column order is reproducible. |
| Annotation exclusions | Passed | Only DNU, Center QC failed, and Redaction sample lineages were excluded; other annotations remain recorded in the run metadata. |
| Gene-axis identity | Passed | The gene axis is the complete GENCODE v36 five-column table; the four STAR technical rows are excluded. |
| Canonical raw/display pair | Passed | The canonical raw and display matrices carry the same gene axis and sample columns. |
| Requested selection consistency | Passed | The delivered matrices reflect the requested sample scope and gene type; a derived matrix, when requested, uses the same sample and gene facts as the canonical pair. |
| Transfer backend identity | Passed | All expression files were transferred by the bundle-owned GDC Data Transfer Tool 2.3; no GDC API data endpoint or fallback downloader was used. |
| Temporary source cleanup | Passed | Downloaded source and temporary transfer objects were removed after final validation; the published tree contains the validated result artifacts. |
| Reserved directory boundary | Passed | The reserved 04_results and 05_figures directories carry no downstream analysis or figure outputs from this SOP. |

**Limitations affecting use**

- No run-specific limitation was recorded beyond the documented product boundaries.
- Normalization, batch correction, statistics, and downstream interpretation are outside this SOP and were not performed.

Status: COMPLETE.
