# SOP-GDC-001

This source contains **v1.2.2**, the maintenance update accepted under Issue #11.
**v1.2.2 becomes Current Formal** once the annotated tag, published archive
and sidecar pass consumer verification. [PR #12](https://github.com/wzhoulab/SOP-GDC-001/pull/12)
records the outcome. Until verification succeeds, v1.2.1 remains Current Formal.

**Before using a repaired result** from v1.0.0, v1.1.0, v1.2.0 or v1.2.1,
preserve the original tree and pause downstream use of its display matrices.
These versions can write `NA` in place of valid values in columns added by
PARTIAL repair. Avoid starting a repair for research use with these earlier
versions; use the qualified v1.2.2 release once available. Check the sample-file mapping for
`md5_size_validated_repair` across all delivered columns. The latest
`repair_record.json` may describe only the last repair. Compare the affected
columns with their exact manifest-matched STAR files, including zeros and
missing genes. Verify or regenerate the canonical display and every dependent
derived or subtype display in a separate, authorized run. If source evidence
is missing, recover verified originals or arrange an independently qualified
fresh acquisition. Raw counts and an all-`NA` column cannot establish the
original FPKM-UQ values. Local reuse and upgrading alone preserve old values.
Fresh COMPLETE runs without repair do not traverse this defect.

On reuse or further repair, v1.2.2 identifies inherited columns that may
come from a pre-fix repair. Check the terminal warning even when the command
adds no files. Newly generated Run READMEs list the columns in section 7.
A newer generation version alone cannot establish how an older display
column was produced. For new recoveries, the existing transfer reason includes
the producer version `md5_size_validated_repair (SOP-GDC-001 1.2.2)`.
This preserves per-column provenance when a later repair replaces the last
repair record. Delivery status and inherited matrix values stay unchanged.

## What SOP-GDC-001 does

SOP-GDC-001 delivers one exact TCGA GDC project as a controlled RNA-seq
expression package. It confirms the project from GDC metadata, selects released
open harmonized STAR - Counts files, applies the approved exclusions, and
organizes canonical and requested derived outputs. An accepted COMPLETE result
can additionally produce local sample-scope, gene-type, and TCGA-BRCA subtype
outputs from its accepted canonical core without downloading expression data
again. It does not perform normalization, batch correction, downstream
statistics, or downstream analysis.

## Supported scope

The valid input is one exact TCGA project ID, such as `TCGA-BRCA`. The product
uses released, open, harmonized RNA-Seq Gene Expression Quantification files
with workflow `STAR - Counts` and format TSV. DNU, `Center QC failed`, and
Redaction exclusions are applied to their entity lineage. For duplicate RNA
file candidates, Broad GDAC RNA precedence is `H > R > T`, followed by later
plate and then the full aliquot barcode.

An accepted `COMPLETE` result is a reusable canonical core. From that core the
product can publish additional derived sample-scope/gene-type raw and display
pairs locally, and, for the TCGA-BRCA pilot, two independent subtype systems:
Clinical receptor and published PAM50. Subtype output is limited to eligible
Primary Tumor columns and is generated only for the `All samples`, `All tumors`,
and `Primary` scopes. A first subtype request may acquire the pinned published
annotation evidence; it never reacquires expression data, and later requests
reuse the accepted assignment record locally.
Clinical receptor and PAM50 remain separate systems. PAM50 uses the frozen
published annotation; it is not recalculated from the canonical expression
matrix.

### Active maintenance and qualification

**WSL2 x86_64 Linux is the only active maintenance and qualification target
for v1.2.2.** The launcher uses `/usr/bin/python3` (Python 3.11 or newer).
This scope excludes native Linux, other architectures and arbitrary distributions.

The bundle retains the native macOS arm64 profile and pinned payload for
compatibility. **macOS maintenance is suspended and v1.2.2 has no
native macOS qualification.** Historical v1.2.1 evidence is unchanged.
The retained profile requires macOS 14 or newer and native arm64 Python 3.11+
as the first `python3` on `PATH`. Rosetta and Intel processes are unsupported.

The launcher does not install or select a Python distribution, modify `PATH`,
activate conda, or use a `gdc-client` supplied by `PATH` or an environment override.

## Quick Start

### v1.2.2 Formal release route

Obtain the archive and sidecar from the same verified
[GitHub Release](https://github.com/wzhoulab/SOP-GDC-001/releases/tag/v1.2.2).
Use an authenticated GitHub session or run the following with GitHub CLI
in the download directory.

```bash
gh release download v1.2.2 --repo wzhoulab/SOP-GDC-001 --pattern 'SOP-GDC-001-v1.2.2.tar.gz*'
```

The expected asset URLs are:

```text
https://github.com/wzhoulab/SOP-GDC-001/releases/download/v1.2.2/SOP-GDC-001-v1.2.2.tar.gz
https://github.com/wzhoulab/SOP-GDC-001/releases/download/v1.2.2/SOP-GDC-001-v1.2.2.tar.gz.sha256
```

Only an annotated `v1.2.2` tag and the matching verified archive and sidecar from that
same Release establish the Formal release identity. Do not use GitHub's
automatically generated Source code archives as the product bundle.

Transfer both files without changing their bytes. From the archive directory,
verify on WSL with `sha256sum`:

```bash
cd ~/Downloads
sha256sum --check --strict SOP-GDC-001-v1.2.2.tar.gz.sha256
tar -xzf SOP-GDC-001-v1.2.2.tar.gz
cd SOP-GDC-001-v1.2.2
./SOP-GDC-001 --install
cd ~
export PATH="$HOME/.local/bin:$PATH"  # Use the installed command in this shell.
SOP-GDC-001 --doctor
SOP-GDC-001 TCGA-BRCA
```

### Upgrading from v1.2.1

Download the v1.2.2 archive and matching sidecar above, verify the sidecar,
then use the installed command from `HOME`:

```bash
cd ~
SOP-GDC-001 --upgrade --from "$HOME/Downloads/SOP-GDC-001-v1.2.2.tar.gz"
SOP-GDC-001 --version
SOP-GDC-001 --doctor
SOP-GDC-001 --status
```

The upgrade retains the verified predecessor for rollback and preserves project
results. Accepted v1.1.0, v1.2.0 and v1.2.1 `COMPLETE` results can
supply the canonical core for v1.2.2 local derived/subtype publication without
expression reacquisition. `PARTIAL` results still follow their repair path first.

### Historical upgrade from v1.0.0 via v1.1.0

An installed v1.0.0 layout is upgraded from the extracted v1.1.0 bundle root;
the installed v1.0.0 command has no archive upgrade entry:

```bash
sha256sum --check --strict SOP-GDC-001-v1.1.0.tar.gz.sha256
tar -xzf SOP-GDC-001-v1.1.0.tar.gz
cd SOP-GDC-001-v1.1.0
./SOP-GDC-001 --upgrade
```

The v1.1.0 bundle root runs its own lifecycle against the installed v1.0.0
layout, retains v1.0.0 for rollback, and switches the stable command only after
the new release is validated. v1.0.0 remains available as a historical release
with its own tag and release assets.

Routine use and management commands run from the calling user's `HOME`. Install
and the first upgrade are run from the extracted bundle root. The archive is one
cross-platform bundle containing both official DTT 2.3 binaries; the dispatcher
selects the binary for the detected runtime profile.

## Routine TCGA project run

Run one exact project ID from `HOME`:

```bash
cd ~
SOP-GDC-001 TCGA-BRCA
```

Metadata preflight shows the project, output location, GDC release, sample
counts, and source-file estimate. The run then asks for a sample scope and a
gene type through numbered menus:

```text
Sample scope or Quit [Q]:
  1. All samples
  2. All tumors
  3. Primary
  4. Relapse and metastasis
  5. Normal
```

```text
Gene type or Quit [Q]:
  1. All
  2. protein_coding
  3. lncRNA
  4. miRNA (GDC miRNA-seq recommended; backup only)
  5. snRNA
  6. snoRNA
  7. rRNA
```

The menus accept their numbers, `Q`/`Quit` (case-insensitive) to cancel, and
invalid or empty input asks again. Exact scope names and exact GENCODE v36
`gene_type` strings, including types not listed in the menu (for example `TEC`),
remain accepted. The selection is echoed as `Selected sample scope:` and
`Selected gene type:`. Effective execution then requires one
`Proceed [P] / Quit [Q]` confirmation; `Proceed` and `Quit` are accepted in
full or as `P`/`Q`.

Canonical all-samples, all-genes raw and display matrices are always produced;
a non-default request also receives its corresponding derived raw/display pair.

### Reusing an accepted COMPLETE core

If the project already has an accepted `COMPLETE` result, the same command
opens local derived-selection mode instead of a fresh acquisition. The accepted
canonical matrices are verified and reused; the GDC Data Transfer Tool is not
invoked and expression downloads are `0`. The menu offers the same sample scope
and gene type, and, for `All samples`, `All tumors`, or `Primary`, a subtype
system choice (`No subtype output`, `Clinical receptor`, or `PAM50`). An
identical request that is already present is reported as already available and
changes nothing. An accepted `PARTIAL` result still continues its repair path
first, and subtype output requires a complete core.

During execution the terminal shows `[STAGE] {STEP}...` messages when each step
starts and `Downloaded: n/m samples` progress at every 50 verified samples plus
the final actual count. `n` counts verified unique samples in the current
selection; reused verified samples are counted once and retries do not count
twice. Download progress does not itself establish delivery success.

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
SOP-GDC-001 --upgrade [--from <archive.tar.gz>]
SOP-GDC-001 --rollback
SOP-GDC-001 --uninstall
```

`--version`, `--help`, `--list`, `--doctor`, and `--maintain` are HOME-only.
`--list` reads current TCGA project metadata, prints left-aligned
`PROJECT ID` / `PROJECT NAME` columns, and does not download expression files.
`--doctor` is read-only. `--maintain` performs the existing metadata-only
compatibility and candidate observation checks without activating a candidate,
changing a release, or changing a project result.

## Where to go after a run

Results are written below:

```text
~/Lab_Project/Public_GDC/TCGA_<CODE>/
```

Start with the project `README.md`, the researcher-facing seven-section Run
report (run summary, Methods draft, key outputs, next steps, inputs and task
scope, processing and interpretation, checks and limitations), and the matrices
it links under `03_expression/`. `08_manifest/` remains the machine-readable
authority for status, selection, checks, and inventory; routine use does not
require reading it, and reports and logs preserve event history for
investigation. The next safe action is to review the report's Methods and
limitations before using the matrices in a downstream analysis.

## How to read the output

`COMPLETE` is a fully validated delivery. `PARTIAL` records permanently failed
transfers and omits their samples rather than creating all-NA columns; its
accepted tree remains repairable under the same frozen plan. An accepted
`COMPLETE` core is reusable for further local derived and subtype selections;
only an accepted-result version inside the frozen compatibility contract (v1.1.0,
v1.2.0, v1.2.1, and v1.2.2 results) enters that reuse, and older accepted results keep their original
protection. `COMPLETE_REFUSE` protects those older accepted results from
clobbering. Resume is allowed only when the same project, source universe,
planning release, scope, gene type, and frozen fingerprint remain valid.
If another process is still using the staging directory, let it finish before
retrying. A failure or stopped review leaves the accepted tree unchanged; use
`SOP-GDC-001 --doctor` from `HOME` to inspect preserved evidence. All copies of
the accepted project are published by replacement, never edited in place:
publication of one project is serialized against another publication of the same
project, a candidate built from an older accepted generation refuses instead of
overwriting a newer one, and a catchable interruption during publication
restores the pre-publication accepted generation. Uncatchable termination
(for example `SIGKILL`) or host power loss is outside this guarantee.

Subtype output lives in flat folders under `03_expression/`: `pam50/` and
`clinical_receptor/`. Each system contains all class matrices plus
`Unclassified` (raw and display per class), a short folder `README.md`, and one
machine assignment record per system at
`08_manifest/subtype_assignments_<system>.tsv`. Subtype matrices always contain
only eligible Primary Tumor columns, use the requested gene type on the
GENCODE v36 axis, and are never mixed between the two independent systems.
`Unclassified` is not a biological subtype; each column keeps its raw published
value and reason in the assignment record. The top-level Run README is
cumulative: it distinguishes what the latest request added from what the
accepted result tree contains, so earlier accepted subtype systems stay
discoverable from that same researcher entry point, while the manifest and
assignment records remain the machine authority for the accepted assignments.

A completed run — `COMPLETE` or an accepted `PARTIAL` delivery — ends with
`[SUCCESS]`, the actual result path, and the delivered count; a `PARTIAL`
delivery keeps its missing-sample limitation visible in that summary. An
execution failure, an interrupted or stopped run, or a `COMPLETE_REFUSE`
protection refusal ends with `[FAIL]`, the recorded state, a short reason,
retained evidence when one exists, and the Doctor command. Quitting at a menu or
at `Proceed [P] / Quit [Q]`, or end of input before execution, cancels before
any download: it reports `Cancelled` with state `STOPPED_FOR_REVIEW` and no
`[FAIL]`, and it does not change an accepted result.

Canonical raw matrices contain unstranded counts. Canonical display matrices
contain `log2(FPKM-UQ + 1)` values from source values. The GENCODE v36 product
axis has 60,660 genes and five identity columns; the four STAR technical rows
are excluded. The same canonical axis and sample identity rules are used by
derived matrices. Missing genes, values, or annotations are `NA`; a source zero
remains `0`. Derived small-RNA outputs (miRNA, snRNA, snoRNA, rRNA) are
annotation-row extractions from standard RNA-seq, not dedicated mature small-RNA
quantification; for mature miRNA studies, independent GDC miRNA-seq is
recommended.

Each project tree includes `08_manifest`, including source and status records,
validation checks, and artifact inventory. The generated Methods describe the
actual GDC metadata confirmation, file selection, Broad GDAC RNA precedence,
GENCODE v36 axis, and canonical/derived transformation. A `PARTIAL` delivery
and any unresolved transfer issue are limitations to resolve before drawing a
complete-project conclusion.

## Install, upgrade, rollback and uninstall

From an extracted bundle root:

```bash
./SOP-GDC-001 --install     # first installation
./SOP-GDC-001 --upgrade     # first upgrade from an installed v1.0.0 layout
```

Install stages and validates the bundle before activation. Repeated install or
an existing release collision is refused without clobbering the active release.

The first upgrade from v1.0.0 uses the bundle-root route above because the
installed v1.0.0 command has no archive upgrade entry. The v1.1.0 bundle root
runs its own lifecycle against the installed v1.0.0 layout, retains v1.0.0 for
rollback, and switches the stable command only after the new release is
validated.

After v1.1.0 is installed, the installed command upgrades from one released
archive kept directly in `HOME`, together with its `.sha256` sidecar:

```bash
cd ~
SOP-GDC-001 --upgrade
# or select one exact archive explicitly:
SOP-GDC-001 --upgrade --from "$HOME/Downloads/SOP-GDC-001-v1.2.2.tar.gz"
```

The sidecar must contain one standard `sha256sum`/`shasum` entry for the archive
basename. Multiple candidate archives in `HOME` require `--from`. The candidate
declaration is interpreted with the installed release's trusted platform logic;
candidate Python is not executed. An already active version reports
`ALREADY_CURRENT` only when its content identity matches the candidate; a
same-version archive with different content is refused, and ordinary upgrades
require a strictly newer version. Rollback retains one verified predecessor,
and a subsequent upgrade may reactivate it when its exact bytes still match the
supplied archive. The installed archive route requires an installed 1.x
manifest-owned release; a legacy v0.1.0 layout uses the bundle-root route above.

From `HOME`, the installed launcher provides:

```bash
SOP-GDC-001 --status
SOP-GDC-001 --rollback
SOP-GDC-001 --uninstall
```

Uninstall removes only verified product-owned program objects. Its confirmation
prompt is exactly `Continue uninstall? [Y/N]` and accepts `Y`/`Yes`/`N`/`No`
case-insensitively; blank input, EOF, or interruption cancels. It preserves user
data, unknown content, legacy protected content, Doctor/Maintain reports, and
TCGA project results. It does not modify shell profiles, Gatekeeper,
signatures, system settings, or a Python installation.

## Doctor and Maintain

```bash
cd ~
SOP-GDC-001 --doctor
SOP-GDC-001 --maintain
```

Doctor reports preserved incomplete-delivery evidence and read-only runtime,
installation, DTT, GENCODE, license, and provenance observations. Maintain uses
the selected platform's pinned DTT identity and current metadata compatibility
probes; it does not add a downloader, silently upgrade a reference or DTT,
activate a candidate, or supersede a scientific result.

## Dependency, license and provenance boundary

The bundle owns both frozen official GDC Data Transfer Tool 2.3 binaries and
GENCODE v36. The existing `supported_platforms` map in `RELEASE_MANIFEST.json`
format 2 describes bundled runtime dispatch and compatibility. A listed
profile does not establish candidate qualification. The manifest records the
minimum Python 3.11 runtime, DTT identities, GENCODE table/provenance
identities, and complete release inventory. `SHA256SUMS` covers every bundle
file except itself. Host runtime requirements are declared in
[`config/product_dependencies.tsv`](config/product_dependencies.tsv). DTT
license and notice records are under `licenses/dtt/`.

## Boundaries and version identity

This product is TCGA-only and accepts one exact project per invocation. It does
not provide CPTAC, TARGET, clinical, batch-project, or downstream-analysis
workflows; it does not normalize, batch-correct, or infer unsupported values.
Active maintenance and qualification are limited to WSL2 x86_64 Linux.

v1.2.2 corrects PARTIAL repair value generation and checks inherited repair
provenance, while strengthening publication, staging, lifecycle and diagnostic
reliability. Earlier affected results are not automatically corrected on upgrade
or local reuse. The scientific selection and subtype classification contracts
are unchanged.

v1.2.1 was the preceding maintenance release for
publication-interruption recovery, same-project publication serialization with
stale-candidate refusal, cumulative Run README semantics across accepted subtype
generations, and explicit canonical-core versus current-generation identity
wording. It preserves the v1.2.0 scientific, selection, and output contract.

v1.2.0 added
accepted-core reuse, the TCGA-BRCA Clinical receptor and PAM50 subtype pilot,
and the researcher-facing `All` gene-type wording, while preserving the
acquisition/harmonization contract. A
Formal claim for any version requires the annotated tag and same-Release
archive/sidecar identity described above. Development branches and locally
built archives are not release identity. v1.2.1 transitioned to Current Formal
only after published-asset consumer verification; the v1.2.1 release record
identifies that transition. v1.2.1, v1.2.0, v1.1.0, and v1.0.0 tags, release assets,
and accepted historical evidence remain protected.
Stage and qualification evidence is organized in the repository's `validation/`
directory with a location mapping. Accepted v1.2.0 Stage C WSL2 x86_64 and
native macOS arm64 qualification is under `validation/stage-c-v1.2.0/`;
release verification is under `validation/stage-d-v1.2.0/`. v1.2.1 maintenance
qualification is recorded in `validation/v1.2.1-maintenance/MAINTENANCE_RECORD.md`;
the v1.2.1 release identities and consumer verification are under
`validation/v1.2.1-release/`.
v1.2.2 maintenance acceptance is recorded in [Issue #11](https://github.com/wzhoulab/SOP-GDC-001/issues/11)
and release verification in [PR #12](https://github.com/wzhoulab/SOP-GDC-001/pull/12).
That evidence is development material and is not part of the product bundle.
