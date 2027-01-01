# Changelog

This changelog records version-level changes that affect users. It does not
replace the release identity, run records, or validation evidence.

## 1.2.2 — maintenance release source

The implementation was accepted in Issue #11 on WSL2 x86_64 Linux. Numeric
source version `1.2.2` uses the existing lifecycle format. Formal release
identity requires the verified annotated tag and matching published archive and
sidecar; publication and consumer verification are recorded in PR #12.

- Active maintenance and qualification are limited to WSL2 x86_64 Linux.
  The macOS profile remains for compatibility with maintenance suspended.
- Repair and reuse warn when inherited display columns may originate from
  pre-fix repairs, including requests that add no files.
- PARTIAL repair checks recovered counts and display values against verified
  STAR inputs, retained columns against the accepted pair and derived values
  against the repaired canonical matrices. See the README for earlier results.
- Publication refuses residual transfer files and conflicting sample, file,
  assignment or status records. Reports distinguish local reuse from DTT
  downloads and keep selection tied to its original GDC release.
- A completed transfer cycle without progress retains failure evidence and
  allows another confirmed request. Interrupted first publication, repair
  record finalization and installation switches protect the previous state.
- Resume refuses a second writer to active staging. Replacement rechecks
  the inventory before retiring an accepted tree. Doctor distinguishes
  failed local requests by scope, gene type and subtype system.
- PAM50 folder guidance explains why published Claudin-low calls remain
  Unclassified. Classification and scientific selection rules are unchanged.

## 1.2.1 — Formal release

Status: released. The annotated `v1.2.1` tag and the matching
`SOP-GDC-001-v1.2.1.tar.gz` archive and `.sha256` sidecar from the same GitHub
Release establish the release identity. The maintenance implementation and
dual-platform qualification were accepted in Issue #9, and release publication
was executed under Issue #10. v1.2.1 succeeded v1.2.0 as Current Formal; both
remain protected release identities. The
acquisition/harmonization scientific contract, COMPLETE/PARTIAL semantics,
sample identity, GENCODE v36 axis, values, subtype taxonomies and mapping, and
supported platforms are unchanged.

### User-visible changes

- A catchable `Ctrl+C` during accepted-tree publication no longer leaves the
  accepted project absent from its formal path: recovery restores the
  pre-publication accepted generation from the filesystem state actually
  present, and the command still reports the interruption instead of success.
  Ordinary exception rollback is unchanged, and the shared PARTIAL repair
  publication path uses the same recovery. Uncatchable termination (`SIGKILL`)
  and host power loss are outside this guarantee.
- Publication of one project is serialized with publication of that same
  project only. The accepted baseline is revalidated and the object actually
  moved into quarantine is re-identified inside that lock, so a candidate built
  from an older accepted generation refuses cleanly after a newer generation has
  been published, preserving the newer generation and its cumulative artifacts.
  Unrelated TCGA projects are not serialized against each other.
- The top-level Run README is cumulative: it distinguishes what the latest
  request requested or added from what the accepted result tree contains, so
  earlier accepted subtype systems stay discoverable from the same researcher
  entry point. The Methods draft stays within three sentences and never merges
  the independent subtype systems; `08_manifest` and the assignment records
  remain the machine authority.
- Reuse terminal, report, and README surfaces identify the canonical core
  (`canonical_core_run_id`) separately from the current accepted generation.

### Upgrade and compatibility

From an installed v1.2.0 or v1.1.0 release, verify the v1.2.1 archive/sidecar
and run `SOP-GDC-001 --upgrade --from <absolute-v1.2.1-archive>` from `HOME`.
The verified predecessor is retained for rollback. Accepted v1.1.0 and v1.2.0
COMPLETE cores remain reusable; accepted PARTIAL results still follow their
repair path first. Existing accepted result trees, historical v1.2.0/v1.1.0/
v1.0.0 tags and assets, and user data are unchanged. See the README Quick Start,
`validation/v1.2.1-maintenance/MAINTENANCE_RECORD.md`, and
`validation/v1.2.1-release/RELEASE_RECORD.md`.

## 1.2.0

Qualification: Stage C accepted on WSL2 x86_64 and native macOS arm64 (Issue #7).
The annotated `v1.2.0` tag and matching verified archive/sidecar from the same
GitHub Release establish Formal identity; Issue #8 governs release closeout.
The acquisition/harmonization scientific contract, COMPLETE/PARTIAL
semantics, sample identity, GENCODE v36 axis, values, and supported platforms
are unchanged.

### User-visible changes

- An accepted `COMPLETE` result is now a reusable canonical core. Running the
  same project again opens local derived-selection mode: the accepted canonical
  raw and display matrices keep exactly their accepted bytes, the GDC Data
  Transfer Tool is not invoked, and expression downloads are reported as `0`.
  Additional sample-scope/gene-type raw and display pairs are published from the
  accepted core, and previously accepted derived/subtype outputs are carried
  forward byte-identically.
- TCGA-BRCA subtype pilot: two independent systems, Clinical receptor and
  published PAM50, can be generated from an accepted `COMPLETE` core for the
  `All samples`, `All tumors`, and `Primary` scopes. One system choice produces
  all class matrices plus `Unclassified` under `03_expression/pam50/` or
  `03_expression/clinical_receptor/`, each with a short folder README. Subtype
  matrices contain only eligible Primary Tumor columns.
- Subtype classifications come only from the pinned published annotation
  (Thennavan et al., *Cell Genomics* 2021, Data S1 `mmc2.xlsx`); the artifact
  SHA-256 is verified before any value is consumed, the raw workbook is never
  published or redistributed, and each column keeps its raw value and reason in
  `08_manifest/subtype_assignments_<system>.tsv`. First-time subtype generation
  acquires only that annotation evidence; later requests reuse the accepted
  assignment record locally and do not reclassify or refetch.
  Published PAM50 is not recalculated from the current expression matrix and
  is not interchangeable with Clinical receptor classification.
- An identical selection that is already present is reported as already
  available and changes nothing. A conflicting, incomplete, or unregistered
  expression artifact is refused without overwriting the accepted tree, and an
  accepted-baseline change before publication refuses cleanly.
- The researcher-facing gene type is now `All`; the internal machine/scientific
  token remains `ALL`.
- An accepted `PARTIAL` result still continues its repair path first; subtype
  and additive derived publication require a complete core.
- `run_manifest.json` records the stable core identity
  (`canonical_core_run_id`, `canonical_raw_sha256`, `canonical_display_sha256`)
  and the current `derived_generation` operation, using the single existing
  manifest/inventory/SUCCESS authority.

### Upgrade and compatibility

From an installed v1.1.0 release, verify the v1.2.0 archive/sidecar and run
`SOP-GDC-001 --upgrade --from <absolute-v1.2.0-archive>` from `HOME`.
The verified predecessor is retained for rollback. Accepted v1.1.0 COMPLETE
cores remain reusable; project data is preserved. See the README Quick Start.

## 1.1.0 — historical Formal release

Status: released. The annotated `v1.1.0` tag and the matching
`SOP-GDC-001-v1.1.0.tar.gz` archive and `.sha256` sidecar from the same GitHub
Release establish the release identity. v1.1.0 succeeds v1.0.0, which remains a
protected historical release with its own tag and release assets.

### User-visible changes

- Stage messages `[STAGE] {STEP}...` are shown while metadata, download, source
  verification, matrix building, and validation/publication steps actually run.
- Transfer progress is reported as `Downloaded: n/m samples` every 50 verified
  samples plus the final actual count; `n` counts verified unique GDC samples in
  the current selection, reused verified samples are counted once, and retries
  are not double counted. The DTT transfer chunk is now 50 files.
- Sample scope and gene type are numbered menus with `Q`/`Quit` cancellation and
  re-prompting on invalid or empty input. Exact scope names and exact GENCODE
  v36 `gene_type` strings (including types not shown in the seven-item menu)
  remain accepted; the menu is a convenience display, not a narrowing of the
  supported selection grammar.
- The pre-execution confirmation accepts `P`/`Proceed` and `Q`/`Quit`; invalid
  input asks again, and end of input cancels without starting the action.
- A completed task (`COMPLETE` or an accepted `PARTIAL` delivery) ends with
  `[SUCCESS]` and the result path; `PARTIAL` deliveries keep their
  missing-sample limitation visible in the summary. An execution failure, an
  interrupted or stopped run, or a `COMPLETE_REFUSE` protection refusal ends
  with `[FAIL]`, the recorded state, a short reason, retained evidence (when one
  exists), and the implemented Doctor command. Quitting at a menu or at the
  `Proceed [P] / Quit [Q]` confirmation, or end of input before execution,
  cancels without `[FAIL]`, downloads nothing, and leaves any accepted result
  unchanged.
- `--list` left-aligns `PROJECT ID` and `PROJECT NAME` on the widest
  first-column value with two spaces between the columns.
- The generated project `README.md` follows the seven-section researcher report
  format (Run summary, Methods draft, Key outputs, Next steps, Inputs and task
  scope, Processing and interpretation, Checks and limitations). Derived-output
  steps, processing text, and output relationships appear only when a derived
  pair was actually generated; a default All samples + All run states that no
  separate derived pair was requested instead of pointing at a nonexistent one.
  The checks section explains what each recorded check establishes for the
  researcher; machine check ids and details remain in
  `08_manifest/validation_checks.tsv`. The Methods draft is ordinarily two
  sentences and never more than three, and small-RNA derived outputs state that
  they are annotation-row extractions from standard RNA-seq, not dedicated
  mature small-RNA quantification.
- Help and launcher diagnostics state the actual interpreter choices: the fixed
  `/usr/bin/python3` on WSL2 and the first `python3` in the calling `PATH` on
  macOS. Install and the first upgrade are documented as bundle-root actions;
  installed management commands run from Home.
- Uninstall confirmation is exactly `Continue uninstall? [Y/N]`, accepting
  `Y`/`Yes`/`N`/`No` case-insensitively; blank input, EOF, or interruption
  cancels, and other input asks again.
- The installed command upgrades from one released archive kept in Home:
  `SOP-GDC-001 --upgrade` or `SOP-GDC-001 --upgrade --from <archive.tar.gz>`.
  The archive must be accompanied by its matching `.sha256` sidecar. The
  candidate declaration is read with the installed release's trusted platform
  logic and the candidate's Python is never imported. `ALREADY_CURRENT`
  requires an identical active-release content identity; a same-version archive
  with different content is refused, and ordinary upgrades require a strictly
  newer version (use `--rollback` for the retained predecessor).
- Repository alignment: the lifecycle source is `lifecycle/lifecycle.py`,
  host dependencies are declared in `config/product_dependencies.tsv`, the
  stage evidence moved from `reports/` to `validation/` with a location mapping,
  and a repository-root `AGENTS.md` records the adopted development rules.

### Upgrading from v1.0.0

The installed v1.0.0 command rejects `--upgrade` (it has no archive upgrade
route). The first upgrade uses the existing bundle-root route:

```bash
sha256sum --check --strict SOP-GDC-001-v1.1.0.tar.gz.sha256
tar -xzf SOP-GDC-001-v1.1.0.tar.gz
cd SOP-GDC-001-v1.1.0
./SOP-GDC-001 --upgrade
```

The v1.1.0 bundle root runs its own lifecycle against the installed v1.0.0
layout, retains v1.0.0 for rollback/reactivation, and only then switches the
stable command. After this upgrade, the installed command provides the archive
upgrade route above.

### Effect on existing work

- An accepted v1.0.0 `COMPLETE` result keeps its no-clobber protection.
- An accepted v1.0.0 `PARTIAL` result is still recognized and can be repaired
  under its frozen plan; the repair writes a v1.1.0 run manifest.
- An unfinished v1.0.0 initial staging area cannot resume under v1.1.0: its
  frozen fingerprint records the earlier product version, and the strict
  identity check refuses it without deleting anything. The stage evidence and
  the affected project directory are unchanged; review the staging evidence and
  restart the project after resolving it.
- User project results, archives, reports, and unrelated content are preserved
  by install, upgrade, rollback, and uninstall.

### Evidence

See `validation/README.md` for the location mapping. Stage B lifecycle and
candidate evidence is in `validation/stage-b/`; the accepted Stage C full-TCGA,
independent source-comparison, and native macOS validation is in
`validation/stage-c/` (Issue #3 acceptance); the v1.1.0 presentation
corrections, rebuilt candidate identity, and release verification are in
`validation/closeout-v1.1.0/` (Issue #4).
