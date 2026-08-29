# SOP-GDC-001 v0.5.0

## Purpose and status

SOP-GDC-001 is a single-project TCGA RNA-seq delivery flow. This local
v0.5.0 implementation provides the WSL2 Ubuntu x86_64 main path, local bundle
validation, and lifecycle interaction. It accepts one
exact GDC project ID such as `TCGA-BRCA` and confirms the project belongs to
the TCGA program from GDC metadata.

## Runtime and transfer

The metadata plane uses the GDC API for project, case, sample, annotation,
file, status and manifest records. Expression files are transferred only by
the release-owned bundled GDC Data Transfer Tool 2.3.0. A source-tree
development run may use a qualified absolute `SOP_GDC_DTT_PATH`; a validated
bundle never falls back to it. The runtime uses four connections, serial
chunks of at most 100 files, and three per-file attempts, with bounded API
retry. There is no API `/data`, curl, browser or other transfer fallback.
Large matrices are serialized in bounded sample blocks; block files are
staging-only.

The product-owned `resources/gencode_v36_gene_table.tsv` is the only runtime
gene reference. Its provenance, upstream checksums and deterministic build
rules are in `resources/gencode_v36_provenance.json`. The table has 60,660
unique GENCODE v36 genes, the five product columns, and no STAR technical rows.

## Use

Build a local bundle from a qualified DTT executable without downloading
dependencies:

```bash
python3 scripts/build_bundle.py \
  --dtt /absolute/path/to/gdc-client \
  --output /tmp/SOP-GDC-001-v0.5.0
```

Use an extracted bundle from its versioned root:

```bash
cd SOP-GDC-001-v0.5.0
./SOP-GDC-001 --install
SOP-GDC-001 --version
SOP-GDC-001 --help
SOP-GDC-001 --list
SOP-GDC-001 TCGA-BRCA
```

Upgrade is local-only and accepts only the extracted candidate:

```bash
./SOP-GDC-001 --upgrade
SOP-GDC-001 --uninstall
```

The lifecycle validates the complete bundle manifest and checksums before
staging. Same-version installation is a verified no-op; same-version upgrade,
downgrade, modified installations, and unknown files are refused. Upgrade
from the exact installed v0.1.0 program assets is supported; project results
are outside lifecycle ownership. Install and upgrade do not edit shell startup
files, and uninstall removes only manifest-owned program files.

The stable launcher resolves the core, DTT, and references from the installed
release root, independent of the current directory and PATH. The bundle is
qualified for `/usr/bin/python3 >= 3.11` on WSL2 Ubuntu x86_64. No formal
release, deployment, or data transfer is performed by this repository stage.

`SOP-GDC-001 --list` retrieves current GDC status and official TCGA project
metadata, validates the complete paginated response, and prints exact project
IDs and official names. It does not inspect files, samples or transfer data
and creates no files.

The ordinary project command performs the existing-output/local-tree gate,
metadata-only preflight, sample-scope and exact gene-type selection, then asks
`Proceed [P] / Quit [Q]`. Trusted staging resumes automatically. An accepted
`PARTIAL` result automatically enters repair and targets only its unresolved
samples under the original frozen plan.
Canonical all-samples × ALL-genes raw and display matrices are always made;
non-ALL choices add one derived raw/display pair.

## Scientific behavior

Each expression column is one unique GDC sample named by exact
`sample.submitter_id`; sample UUID is the machine authority. The five scopes
are `All samples`, `All tumors`, `Primary`, `Relapse and metastasis`, and
`Normal`. Scope classification uses `tissue_type` and `tumor_descriptor`.
Preservation, specimen and FFPE fields are recorded only.

Only approved DNU, Center QC failed and Redaction annotations exclude an
entity lineage. Notification, Observation, Low Quality and ordinary or
malformed records are retained as evidence. Multiple aliquot/file candidates
for one sample use Broad GDAC RNA precedence H > R > T, then later plate and
full aliquot barcode; unresolved ties remain local unresolved records.

Canonical raw values are unstranded STAR counts. Display values are
`log2(FPKM-UQ + 1)` from the source file. Missing genes, invalid source values
and missing annotations are `NA`; a legal zero remains `0`. No filtering,
normalization, batch correction or downstream analysis is performed.

## Outputs

An accepted project is one no-clobber tree at
`~/Lab_Project/Public_GDC/TCGA_<CODE>`:

```text
README.md  SUCCESS
00_source/  01_metadata/  02_annotation/  03_expression/
04_results/ 05_figures/ 06_reports/ 07_logs/ 08_manifest/
```

`04_results/` and `05_figures/` remain empty, and `04_scripts/` is not
created. All tables are UTF-8, LF, uncompressed TSV files. `08_manifest/` is
machine authority for run, status, source, validation, fingerprint, artifact
and checksum evidence. README is the sole complete Methods location; reports
explain the run; logs preserve event history.

After all artifacts validate, large source files, DTT UUID directories, chunk
manifests, partial files and temporary matrices are removed. A permanently
failed file produces a formally recorded `PARTIAL` result and its sample is
omitted rather than represented by an all-`NA` column. Existing accepted or
legacy trees are never overwritten or migrated automatically. A repair can
replace an accepted `PARTIAL` only with a validated monotonic candidate having
the same frozen request fingerprint and target identities. An accepted
`COMPLETE` result is never reopened.

## Boundaries

This v0.5.0 development path is a WSL CLI and local bundle/lifecycle
qualification. The
metadata-wide examination is callable from the core for Stage-owned evidence
and is not an additional user CLI. Automatic dependency updates, macOS Apple
Silicon, cross-platform qualification, Doctor, `--maintain`, network-based
product upgrade, release/tagging and downstream analysis are not available.
