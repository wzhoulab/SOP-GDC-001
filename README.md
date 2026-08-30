# SOP-GDC-001 v0.7.0

## Purpose and supported scope

SOP-GDC-001 delivers one exact TCGA GDC project as a controlled RNA-seq
expression data package. The product confirms the TCGA project from GDC
metadata, selects released open harmonized STAR - Counts expression files,
applies the approved DNU, Center QC failed and Redaction exclusions, and
uses Broad GDAC RNA precedence for duplicate sample files.

This version declares the WSL2 Ubuntu x86_64 product path only. It does not
provide macOS, native Windows, automatic product updates, downstream
analysis, or release/deployment behavior.

In WSL, `~` means the WSL user's actual home directory. The installed
launcher and the extracted bundle-root launcher are different entry points:
the bundle-root launcher performs `--install` or `--upgrade` and invokes the
bundle payload; the installed launcher resolves the active release and is
used for routine commands and `--uninstall`.

## Usage and command roles

Build a local bundle from an already qualified DTT executable. The path must
be absolute; the builder never downloads dependencies:

```bash
python3 scripts/build_bundle.py \
  --dtt /absolute/path/to/gdc-client \
  --output /tmp/SOP-GDC-001-v0.7.0
```

From the extracted `SOP-GDC-001-v0.7.0` directory:

```bash
./SOP-GDC-001 --install
./SOP-GDC-001 --upgrade
```

After installation, run management commands from HOME:

```bash
cd ~
SOP-GDC-001 --version
SOP-GDC-001 --help
SOP-GDC-001 --list
SOP-GDC-001 --doctor
SOP-GDC-001 --maintain
```

The five management commands are Home-only. A non-HOME call is rejected
before network access, evidence reading, report generation or state change;
the command does not change the caller's working directory. Install,
upgrade and uninstall retain their lifecycle-specific entry points and are
not expanded by this Home-only rule.

## Routine TCGA project run

The routine command accepts one exact project ID in the form
`TCGA-<PROJECT>`:

```bash
cd ~
SOP-GDC-001 TCGA-BRCA
```

The command performs metadata preflight, asks for a sample scope and gene
type, then asks `Proceed [P] / Quit [Q]` before expression transfer. The
canonical delivery always contains all accepted samples and all product
genes, with raw counts and `log2(FPKM-UQ + 1)` display values. A requested
non-default scope or gene type additionally receives its corresponding
derived raw/display output. Sample UUID is the machine identity and the
exact `sample.submitter_id` is the column label.

Results are written below:

```text
~/Lab_Project/Public_GDC/TCGA_<CODE>/
```

`08_manifest/` is the machine evidence authority. `COMPLETE` is a fully
validated delivery; `PARTIAL` records permanently failed transfers and the
accepted delivered subset; `COMPLETE_REFUSE` protects an existing complete
result from clobbering. A failed or incomplete delivery retains its run
record and available staging evidence; run `SOP-GDC-001 --doctor` from HOME
for the latest diagnosis. Do not treat a zero exit status or a final log
line alone as scientific acceptance.

## Output and dependency records

Project trees contain README, status, metadata, annotation, expression,
report, log and manifest records. The reserved `04_results/` and
`05_figures/` directories remain empty. README is the complete Methods
location; reports explain execution and logs preserve event history.

The bundle owns the core, DTT 2.3 and GENCODE v36 resources. Python and
Bash are platform-owned runtime capabilities, and the GDC API is a remote
dynamic compatibility surface. Routine execution does not use a DTT from
PATH, a development repository, or a recovery directory. The installed DTT
and GENCODE provenance are checked against the release manifest.

## Lifecycle

The complete bundle manifest and checksums are validated before staging.
Install and upgrade keep one active release, preserve user-owned and
unknown content, and use rollback on a failed switch or post-switch
validation. Same-version operations, downgrades, modified predecessors and
unknown ownership fail closed. Uninstall is available from the installed
launcher and removes only manifest-owned program files; it preserves user
data, unknown content, and Doctor/Maintain reports.

## Doctor and Maintain

`--doctor` is a read-only diagnosis of the latest failed or incomplete
scientific delivery that has not been superseded by a later, same-request,
fully validated `COMPLETE` result. With no diagnosis object it prints
`DOCTOR: PASS`, exits zero and creates no report. With a diagnosis object it
publishes one timestamped Markdown report in HOME without replacing an
existing report. It does not access the network, resume, repair, download,
clean up or alter results.

`--maintain` is a read-only maintainer check. It records the installed
baseline, GDC status/notifications and metadata-only compatibility facts for
`TCGA-CHOL / Primary / protein_coding`, and checks official DTT information
and any temporary candidate supplied by the maintenance implementation. It
does not activate candidates or modify releases, references, results or
Python/Bash. It publishes a single timestamped report in HOME. Conclusions
are `NO_REVISION_NEEDED`, `REVISION_RECOMMENDED`, `REVISION_REQUIRED` or
`MAINTENANCE_INCOMPLETE`.

## Examples and next actions

```bash
cd ~
SOP-GDC-001 --doctor
SOP-GDC-001 --maintain
SOP-GDC-001 TCGA-CHOL
```

If a delivery is incomplete, review the Doctor report and preserved machine
evidence before deciding whether to repair. If Maintain reports a possible
change, pass the self-contained report to the maintainer/product decision
route; it is not an updater and does not change the installed product.

## Platform boundary

The supported qualification claim for this product path is current WSL2 /
Ubuntu x86_64 with platform Python capability meeting the bundle minimum.
This documentation does not claim macOS, native Windows, a clean-distro
qualification, a release, deployment, or automatic updates.
