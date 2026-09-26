# Changelog

This changelog records version-level changes that affect users. It does not
replace the release identity, run records, or validation evidence.

## 1.1.0 — candidate, not yet released

Status: local v1.1.0 candidate under Stage B review. The current Formal release
remains v1.0.0 until a separate acceptance and release decision; this candidate
is not a published release and has no GitHub Release assets.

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
- Completed tasks end with `[SUCCESS]` and the result path; stopped or failed
  tasks end with `[FAIL]`, the recorded state, a short reason, retained evidence
  (when one exists), and the implemented Doctor command. `PARTIAL` deliveries
  keep their missing-sample limitation visible in the summary.
- `--list` left-aligns `PROJECT ID` and `PROJECT NAME` on the widest
  first-column value with two spaces between the columns.
- The generated project `README.md` follows the seven-section researcher report
  format (Run summary, Methods draft, Key outputs, Next steps, Inputs and task
  scope, Processing and interpretation, Checks and limitations). The Methods
  draft is ordinarily two sentences and never more than three, and small-RNA
  derived outputs state that they are annotation-row extractions from standard
  RNA-seq, not dedicated mature small-RNA quantification.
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

See `validation/README.md` and `validation/stage-b/` for the Stage B source
commit, candidate identity, lifecycle verification, and the focused real-project
run summary.
