# SOP-GDC-001

## What SOP-GDC-001 does

SOP-GDC-001 delivers one exact TCGA GDC project as a controlled RNA-seq
expression package. It confirms the project from GDC metadata, selects released
open harmonized STAR - Counts files, applies the approved exclusions, and
organizes canonical and requested derived outputs. It does not perform
normalization, batch correction, downstream statistics, or downstream analysis.

## Supported scope

The valid input is one exact TCGA project ID, such as `TCGA-BRCA`. The product
uses released, open, harmonized RNA-Seq Gene Expression Quantification files
with workflow `STAR - Counts` and format TSV. DNU, `Center QC failed`, and
Redaction exclusions are applied to their entity lineage. For duplicate RNA
file candidates, Broad GDAC RNA precedence is `H > R > T`, followed by later
plate and then the full aliquot barcode.

The supported runtime profiles are:

- `wsl2-x86_64`: WSL2 Linux x86_64 with Python 3.11 or newer.
- `macos-arm64`: native arm64 Python on macOS 14 or newer; Rosetta and Intel
  processes are unsupported.

The launcher does not install or select Python, modify `PATH`, activate conda,
or use a `gdc-client` supplied by `PATH` or an environment override. Native
Linux and other unqualified platforms are unsupported.

## Quick Start

For a formal v1.0.0 release, obtain the archive and its sidecar from the same
GitHub Release. The exact asset URL pattern is:

```text
https://github.com/wzhoulab/SOP-GDC-001/releases/download/v1.0.0/SOP-GDC-001-v1.0.0.tar.gz
https://github.com/wzhoulab/SOP-GDC-001/releases/download/v1.0.0/SOP-GDC-001-v1.0.0.tar.gz.sha256
```

Only an annotated `v1.0.0` tag and the matching archive and sidecar from that
same Release establish the formal release identity. Do not use GitHub's
automatically generated Source code archives as the product bundle.

Transfer both files without changing their bytes. From the archive directory,
verify on WSL with `sha256sum` or on macOS with `shasum`:

```bash
cd ~/Downloads
sha256sum --check --strict SOP-GDC-001-v1.0.0.tar.gz.sha256
# macOS: shasum -a 256 --check SOP-GDC-001-v1.0.0.tar.gz.sha256
tar -xzf SOP-GDC-001-v1.0.0.tar.gz
cd SOP-GDC-001-v1.0.0
./SOP-GDC-001 --install
cd ~
SOP-GDC-001 --doctor
SOP-GDC-001 TCGA-BRCA
```

Routine use and management commands run from the calling user's `HOME`.
Install and upgrade are run from the extracted bundle root. The archive is one
cross-platform bundle containing both official DTT 2.3 binaries; the dispatcher
selects only the binary for the current qualified platform.

## Routine TCGA project run

Run one exact project ID from `HOME`:

```bash
cd ~
SOP-GDC-001 TCGA-BRCA
```

Metadata preflight asks for one of the five approved scopes—All samples, All
tumors, Primary, Relapse and metastasis, or Normal—and a gene type, then asks
for `Proceed [P] / Quit [Q]` before expression transfer. Canonical all-samples,
all-genes raw and display matrices are always produced; a non-default request
also receives its corresponding derived raw/display pair.

## Common commands

The current command surface is:

```text
SOP-GDC-001 <PROJECT_ID>
SOP-GDC-001 --version
SOP-GDC-001 --help
SOP-GDC-001 --list
SOP-GDC-001 --doctor
SOP-GDC-001 --maintain
SOP-GDC-001 --status
SOP-GDC-001 --rollback
SOP-GDC-001 --uninstall
```

`--version`, `--help`, `--list`, `--doctor`, and `--maintain` are HOME-only.
`--list` reads current TCGA project metadata and does not download expression
files. `--doctor` is read-only. `--maintain` performs the existing metadata-only
compatibility and candidate observation checks without activating a candidate,
changing a release, or changing a project result.

## Where to go after a run

Results are written below:

```text
~/Lab_Project/Public_GDC/TCGA_<CODE>/
```

Read the project `README.md` and `08_manifest/` first. `08_manifest/` is the
machine-readable authority; reports explain execution and logs preserve event
history. The next safe action is to inspect the manifest and Methods before
using the matrices in a downstream analysis.

## How to read the output

`COMPLETE` is a fully validated delivery. `PARTIAL` records permanently failed
transfers and omits their samples rather than creating all-NA columns; its
accepted tree remains repairable under the same frozen plan. `COMPLETE_REFUSE`
protects an accepted result from clobbering. Resume is allowed only when the
same project, source universe, planning release, scope, gene type, and frozen
fingerprint remain valid. A failure or stopped review leaves the accepted tree
unchanged; use `SOP-GDC-001 --doctor` from `HOME` to inspect preserved evidence.

Canonical raw matrices contain unstranded counts. Canonical display matrices
contain `log2(FPKM-UQ + 1)` values from source values. The GENCODE v36 product
axis has 60,660 genes and five identity columns; the four STAR technical rows
are excluded. The same canonical axis and sample identity rules are used by
derived matrices. Missing genes, values, or annotations are `NA`; a source
zero remains `0`.

Each project tree includes `08_manifest`, including source and status records,
validation checks, and artifact inventory. The generated Methods describe the
actual GDC metadata confirmation, file selection, Broad GDAC RNA precedence,
GENCODE v36 axis, and canonical/derived transformation. A `PARTIAL` delivery
and any unresolved transfer issue are limitations to resolve before drawing a
complete-project conclusion.

## Install, upgrade, rollback and uninstall

From an extracted bundle root:

```bash
./SOP-GDC-001 --install
./SOP-GDC-001 --upgrade
```

Install stages and validates the bundle before activation. Repeated install or
an existing release collision is refused without clobbering the active release.
Upgrade retains one verified predecessor for rollback and changes the stable
launcher only after the new release is validated. After rollback, a subsequent
upgrade may reactivate the retained v1.0.0 release when its exact bytes still
match the supplied bundle. From `HOME`, the installed launcher provides:

```bash
SOP-GDC-001 --status
SOP-GDC-001 --rollback
SOP-GDC-001 --uninstall
```

Uninstall removes only verified product-owned program objects. It preserves
user data, unknown content, legacy protected content, Doctor/Maintain reports,
and TCGA project results. It does not modify shell profiles, Gatekeeper,
signatures, system settings, or a Python installation.

## Doctor and Maintain

```bash
cd ~
SOP-GDC-001 --doctor
SOP-GDC-001 --maintain
```

Doctor reports preserved incomplete-delivery evidence and read-only runtime,
installation, DTT, GENCODE, license, and provenance observations. Maintain
uses the selected platform's pinned DTT identity and current metadata
compatibility probes; it does not add a downloader, silently upgrade a
reference or DTT, activate a candidate, or supersede a scientific result.

## Dependency, license and provenance boundary

The bundle owns both frozen official GDC Data Transfer Tool 2.3 binaries and
GENCODE v36. `RELEASE_MANIFEST.json` format 2 records the two-platform map,
minimum Python 3.11 runtime, DTT identities, GENCODE table/provenance
identities, and complete release inventory. `SHA256SUMS` covers every bundle
file except itself. DTT license and notice records are under `licenses/dtt/`.

## Boundaries and version identity

This product is TCGA-only and accepts one exact project per invocation. It does
not provide CPTAC, TARGET, clinical, batch-project, or downstream-analysis
workflows; it does not normalize, batch-correct, or infer unsupported values.
It supports only WSL2 x86_64 and native macOS arm64 with Python >=3.11 and
does not support native Linux or other unqualified platforms.

v1.0.0 is the current release-surface target; a formal release claim requires
the annotated tag and same-Release archive/sidecar identity described above.
The repository's development branch, candidate construction process, and
platform handoff are not user instructions and are not release identity.
