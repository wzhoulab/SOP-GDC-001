# SOP-GDC-001 v0.9.0

## Purpose and supported scope

SOP-GDC-001 delivers one exact TCGA GDC project as a controlled RNA-seq
expression package. It confirms the TCGA project from GDC metadata, selects
released open harmonized STAR - Counts files, applies the approved DNU,
Center QC failed and Redaction exclusions, and uses Broad GDAC RNA precedence
for duplicate sample files. Stage 7 preserves these scientific rules,
GENCODE v36, canonical/derived output meaning, and PARTIAL/resume semantics.

The two supported runtime profiles are:

- `wsl2-x86_64`: Linux x86_64 with explicit WSL2 evidence and
  `/usr/bin/python3` version 3.11 or newer.
- `macos-arm64`: native arm64 Python on macOS 14.0 or newer; Rosetta and Intel
  processes are rejected.

On macOS, the launcher uses the first `python3` found in the calling
environment's `PATH`. It requires Python 3.11 or newer, `sys.platform ==
"darwin"`, and `platform.machine() == "arm64"`. SOP-GDC-001 does not install
or choose a Python distribution, modify `PATH` or a shell profile, activate
conda, or recommend/bind Anaconda, Homebrew, pyenv, or another vendor. Enter a
compatible environment before invoking the SOP.

## Build the single candidate archive

The builder requires both already-qualified official DTT 2.3 binaries. It
does not download dependencies or execute the foreign-platform binary:

```bash
python3 scripts/build_bundle.py \
  --dtt-wsl2-x86-64 /absolute/path/to/linux/gdc-client \
  --dtt-macos-arm64 /absolute/path/to/macos/gdc-client \
  --output /absolute/path/SOP-GDC-001-v0.9.0.tar.gz
```

There is one archive identity only: `SOP-GDC-001-v0.9.0.tar.gz`. The same
bytes are used on WSL2 and macOS. Both installations retain both payloads:

```text
dtt/wsl2-x86_64/gdc-client
dtt/macos-arm64/gdc-client
```

The centralized dispatcher selects exactly one payload. Bundle and installed
validation hash both payloads, but a version probe is executed only for the
selected platform.

From the archive directory, verify the external checksum sidecar directly:

```bash
sha256sum --check --strict SOP-GDC-001-v0.9.0.tar.gz.sha256
```

## Install and lifecycle

After safely extracting the archive, use the bundle-root launcher:

```bash
./SOP-GDC-001 --install
./SOP-GDC-001 --upgrade
```

The installed regular-file launcher is placed at
`~/.local/bin/SOP-GDC-001`. Lifecycle program paths remain under
`~/.local/share/SOP-GDC-001`; project data remains separate. Activation is
last, release collisions fail closed, and the existing active release remains
unchanged if staging or activation fails.

Installed lifecycle commands are:

```bash
SOP-GDC-001 --status
SOP-GDC-001 --rollback
SOP-GDC-001 --uninstall
```

`--status` is read-only. Rollback selects only the one fully inventoried
previous release and atomically changes the active-release manifest.
Uninstall removes only verified product-owned program objects and preserves
user data, unknown content, protected legacy content, Doctor/Maintain reports,
and TCGA results.

## Routine TCGA project run

Run from HOME with one exact project ID:

```bash
cd ~
SOP-GDC-001 TCGA-BRCA
```

The command performs metadata preflight, asks for sample scope and gene type,
then asks `Proceed [P] / Quit [Q]` before expression transfer. Canonical
delivery always contains all accepted samples and all product genes with raw
counts and `log2(FPKM-UQ + 1)` display values. A non-default request also
receives its derived raw/display output.

Results are written below:

```text
~/Lab_Project/Public_GDC/TCGA_<CODE>/
```

`08_manifest/` is the machine evidence authority. `COMPLETE` is a fully
validated delivery; `PARTIAL` records permanently failed transfers and the
accepted delivered subset. `COMPLETE_REFUSE` protects an accepted result from
clobbering. Do not infer scientific acceptance from an exit status or final
log line alone.

## Doctor and Maintain

From HOME:

```bash
SOP-GDC-001 --doctor
SOP-GDC-001 --maintain
```

Doctor remains read-only and reports incomplete delivery evidence when one
exists. Its Stage 6 runtime diagnostics include macOS/Darwin identity,
hardware/process architecture, Rosetta observation, resolved Python,
dispatcher key, selected DTT hash/version, foreign DTT presence/hash without
execution, manifest format, installation state, filesystem modes, and
license/provenance presence.

Maintain preserves the existing metadata-only compatibility and decision
semantics. It uses the centralized dispatcher and selected DTT identity, does
not add a downloader, activate a candidate, modify a release or scientific
result, or put platform/Python paths into the scientific fingerprint.

## Dependency and provenance boundary

The bundle owns both frozen official GDC Data Transfer Tool 2.3 binaries and
GENCODE v36. Python, Bash, and basic OS capabilities are platform-owned
dynamic-compatible dependencies. The GDC API is a remote dynamic
compatibility surface. Routine execution never borrows `gdc-client` from
`PATH` or an environment-variable override.

`RELEASE_MANIFEST.json` format 2 records the exact two-platform map, both DTT
binary and upstream archive identities, minimum runtime facts, GENCODE
identities, and the complete release inventory. `SHA256SUMS` covers every
bundle file except itself.

The DTT license and upstream notice are under `licenses/dtt/`. The official
binary ZIP archives do not contain license or notice members; the repository
license payload is bound separately to the immutable official gdc-client 2.3
source identity documented in the third-party notice.

## Boundaries

This v0.9.0 candidate is a release candidate only, not a Formal product,
RELEASED product, deployment, Current Formal designation, or expanded support
claim. Mac qualification remains a separate handoff step. No product command
modifies conda, persistent `PATH`, shell profiles, Gatekeeper, signatures, or
system settings.
