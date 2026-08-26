# SOP-GDC-001 v0.1.0

## Purpose and status

SOP-GDC-001 is a single-project GDC RNA-seq qualification flow. Version 0.1.0 is a release candidate for the WSL environment and supports one data entry: `TCGA-LAML`.

## Supported scope

The flow accepts GDC open-access, released, harmonized RNA-seq `STAR - Counts` gene-expression files. A Primary Tumor case enters the matrix only when it has exactly one eligible expression object with a complete identity chain. The product uses non-negative integer `unstranded` raw counts, removes the four STAR summary rows (`N_unmapped`, `N_multimapping`, `N_noFeature`, and `N_ambiguous`), and assembles an all-gene-by-case matrix using versioned GENCODE v36 Ensembl gene IDs.

The supported runtime is WSL with Python 3.11 or newer and the Python standard library. Other GDC projects, macOS, native Windows, clinical or downstream analysis are outside v0.1.0.

## Installation and use

The launcher and Python core are manually deployed as:

```text
~/.local/bin/SOP-GDC-001
~/.local/share/SOP-GDC-001/SOP_GDC_001_v0.1.0.py
```

Run the supported data action from the WSL home directory:

```bash
cd ~
SOP-GDC-001 TCGA-LAML
```

`SOP-GDC-001 --help` prints the supported command summary. `SOP-GDC-001 --version` prints `SOP-GDC-001 0.1.0`.

## Outputs

Successful results are written to `~/Lab_Project/Public_GDC/TCGA_LAML` with the contract-defined navigation from `00_source/` through `08_manifest/`:

- `00_source/`: lossless GDC metadata snapshot and the approved download manifest.
- `01_metadata/`: project summary, complete case disposition, and accepted case-to-file mapping.
- `02_annotation/`: gene annotation and entity annotation decisions.
- `03_expression/`: the unstranded raw-count matrix.
- `04_results/`: validation summary.
- `05_figures/`: empty in v0.1.0.
- `06_reports/`: human-readable run report.
- `07_logs/`: run log.
- `08_manifest/`: run manifest, GDC status checks, source manifest, and artifact inventory.

The root `SUCCESS` marker is written only after validation, source cleanup, inventory verification, and atomic publication succeed.

## Behavior and limitations

Exit status `0` means successful atomic publication, `1` means a technical or execution failure, `2` means CLI misuse, and `3` means a review stop. Before downloading, the run displays a metadata-only preflight. `P` proceeds only when the authorized GDC state remains stable; `Q` stops without downloading expression data. Invalid input or EOF is treated according to the CLI contract.

Existing formal output is never overwritten. Download attempts use one API bundle with bounded retry and no resume or fallback. Any failure or review stop does not publish a formal result.

Version 0.1.0 does not provide clinical analysis, downstream analysis, other GDC projects, resume, Doctor, installer, upgrade, macOS support, or native Windows support.

## Validation and version identity

SOP-GDC-001 v0.1.0 passed real qualification on GDC Data Release 46. That qualification is historical evidence, not a guarantee of future case counts, gene counts, source objects, or matrix hashes.

The source repository's Git commit or tag identifies the product source tree. The GDC data release and API revision identify the upstream state observed during a run. The `08_manifest/run_manifest.json` file records facts for that individual run, including its output and result identity; it is not a replacement for either source Git identity or GDC API identity.
