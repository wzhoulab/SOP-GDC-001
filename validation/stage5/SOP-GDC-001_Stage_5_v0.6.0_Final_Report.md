# SOP-GDC-001 Stage 5 v0.6.0 final report

## Scope and boundary

Stage 5 was completed as an **isolated temporary-HOME qualification on the current WSL host**. No disposable WSL distribution was created, so this is not clean-distro qualification. WSL2/Ubuntu x86_64 is the only qualified platform in this report. macOS, native Windows, release, deployment, and Stage 6 were not entered.

The authorized entry was `dev/v0.5.0` at `30cb9ca983683dc7004a5ae90d90ed80cf7cb8ab`, parent `2e0097f244d7aa137173cb86ccfaa4c9edff2bdd`, tree `8b3ad8476d7e2af667bc638dfc534cedcb5d4c33`, with a clean working tree. Protected identities were unchanged: `origin/main` `a0858da81ac42178026fce2f8b1df36cea8fe223`, annotated `v0.1.0` tag object `3fd77f2c8c3c703423dfa38501f1f92430c747dc` (peeled commit `a0858da81ac42178026fce2f8b1df36cea8fe223`), and `origin/dev/v0.5.0` `30cb9ca983683dc7004a5ae90d90ed80cf7cb8ab`. Local and remote `dev/v0.6.0` were absent at entry.

Live `ls-remote` verification was attempted and was unavailable because DNS could not resolve `github.com`. The exact local refs and tracking metadata were complete; this is recorded as a remote metadata gap, not as a local identity mismatch.

## Implementation outcome

The local branch `dev/v0.6.0` was created from the exact Stage 4 commit. Version identity was mechanically advanced to `0.6.0`, including the core filename, launcher, builder, lifecycle text, tests, and directly related documentation. The single bundle identity is `SOP-GDC-001-v0.6.0.tar.gz`; no platform-suffixed formal variant was created.

The lifecycle implementation retains the existing lexical/lstat, ownership, symlink, parent, mutation revalidation, rollback, and deepest-first empty-directory protections. The Stage 5 repair filters the accepted transfer plan to `ACCEPTED` samples while retaining excluded samples in evidence. Upgrade accepts the exact supported v0.5.0 manifest predecessor and the byte-verified legacy v0.1.0 state; unsupported or modified predecessors fail closed. The obsolete Stage 4 environment fault-injection interface was removed. No new scientific function, Doctor, maintenance mode, updater, platform implementation, output schema, selection rule, reference, or result meaning was added.

## Environment and immutable dependencies

The host was Ubuntu 26.04 LTS under WSL2, kernel `6.18.33.2-microsoft-standard-WSL2`, x86_64, `/bin/bash`, Python `/usr/bin/python3` 3.14.4. Each lifecycle scenario used a task-specific temporary HOME and process-local HOME/XDG environment; the real HOME, shell startup files, formal v0.1.0 installation, and formal `TCGA_LAML` were not modified.

Final bundle:

- name: `SOP-GDC-001-v0.6.0.tar.gz`
- SHA-256: `174904d8064c4e6880effabc351140ffe22d6a649dbc145cc90f1e9eea54b745`
- tar members: 23; manifest payload files: 15
- bundle manifest and internal strict `SHA256SUMS` verification: PASS

DTT identity was preserved exactly: version `2.3`, binary SHA-256 `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`, upstream archive SHA-256 `5805635e5551962280589f5a59d047bde93b380c653de2b9b62460e7336c8189`. The final bundle owns the executable and runtime did not use an external DTT, recovery directory, repository, or build directory. GENCODE table SHA-256 is `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355`; provenance SHA-256 is `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`. Reference content was not updated.

## Metadata preflight and representative run

The read-only preflight used the current GDC metadata for the frozen combination `TCGA-CHOL`, `Primary`, `protein_coding`. GDC identity was data release `46.0`, API tag `8.5.0`, API commit `8f7c2a51ab0084b216ad1b62a3fae8b945439c53`. It found 51 cases, 154 samples, 44 selected expression files, 44 accepted expression samples, 274 annotations, and 185,940,909 selected source bytes. The disposition was 44 `ACCEPTED` samples, with selection reason `broad_gdac_rna_precedence`, and 110 `EXCLUDED` samples, with reason `no_eligible_expression_file`. The canonical pool contains 44 samples: 35 primary tumor samples and 9 normal samples. The Primary derived output uses the Primary scope and contains only the 35 primary tumor samples. There were no relapse/metastasis samples. The preflight did not download production data or use a synthetic fixture.

Using the final bundle in temporary HOME A, the real production-like run completed with status `COMPLETE`: 44 files selected and delivered, 44 canonical sample columns in the canonical pool, and both canonical and derived outputs were successful. The Primary derived output contained only the 35 primary tumor samples. Manifest, inventory, validation, result hashes, and the 18-row artifact inventory were complete and matched. The exact repeated request returned `COMPLETE_REFUSE` with no network or mutation; the result-tree hashes before and after were identical. Moving the extracted bundle source directory after installation did not affect installed version/help/list or the completed run. The run used release-owned DTT and reference paths.

## Lifecycle matrix summary

- **A — fresh v0.6.0:** install, active-release uniqueness, manifest, version/help/list, source relocation, external-DTT-path pollution resistance, same-version no-op/refusal, production-like `COMPLETE`, no-clobber repeat, cancel uninstall, confirmed uninstall, and second uninstall all PASS. Unknown files, unknown directories, and user project data were preserved.
- **B — v0.5.0 to v0.6.0:** exact v0.5.0 predecessor was built from the frozen Stage 4 commit without switching the development worktree. Fresh install and upgrade PASS; only v0.6.0 remained active; owned predecessor content was removed; sentinel, unknown files, unknown empty directory, and project results were unchanged. Same-version, downgrade, and unknown predecessor operations failed safely without mutation.
- **C — v0.1.0 to v0.6.0:** the temporary legacy state used launcher/core bytes matching the formal main/tag objects. Exact legacy recognition and upgrade PASS; user data was preserved; a modified legacy core failed closed without overwrite or deletion.
- **Rollback and ownership:** candidate collision, active-switch failure, and post-switch validation failure tests PASS. Old active content remained usable until successful switch and validation; candidate cleanup was owned-only. Symlink leaf/parent, non-directory parent, identity mismatch, TOCTOU, unknown content, and uninstall preservation tests PASS.

## Evidence and verification

The repository retains only the four Stage 5 evidence files:

- `reports/stage5/SOP-GDC-001_Stage_5_v0.6.0_Final_Report.md`
- `reports/stage5/qualification-matrix.tsv`
- `reports/stage5/evidence-index.txt`
- `reports/stage5/checksums.sha256`

The matrix records the A/B/C lifecycle, production-like run, rollback, ownership, preservation, protected-object, and regression outcomes. The checksum file contains repository-relative tracked paths only and excludes itself.

Evidence run:

- Python compile: PASS.
- Shell syntax checks: PASS.
- Lifecycle focused suite: 15/15 PASS.
- core/contract focused suite: 26/26 PASS.
- Full repository suite: 41/41 PASS.
- `git diff --check`: PASS.
- strict bundle manifest/checksum qualification: PASS.
- `git fsck --full --strict`: PASS.
- final repository checksum verification: performed after the evidence files were added and again after the close commit.

Formal v0.1.0 launcher/core hashes and formal `TCGA_LAML` `SUCCESS` and `run_manifest.json` hashes were unchanged. The historical Stage 4 checksum record was not rewritten to disguise its v0.5.0 scope; the Stage 5 checksum record is the current strict repository check.

## Close and governance

The local close commit is the exact authorized commit message `SOP-GDC-001 v0.6.0 Stage 5 WSL lifecycle qualification`. Its HEAD, parent, and tree are reported in the final web handoff after commit creation to avoid a self-referential identity claim inside this report.

No push, merge, tag movement/creation, release, deployment, main-branch change, formal v0.1.0 change, or Stage 6 action was taken. This report records WSL qualification evidence for the Candidate implementation; it does not itself designate Formal status or constitute scientific acceptance.
