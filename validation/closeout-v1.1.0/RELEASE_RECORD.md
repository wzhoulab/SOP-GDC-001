# SOP-GDC-001 v1.1.0 closeout and release record (Issue #4)

## Scope and authority

Stage D closeout corrections D1-D7 for the v1.1.0 Formal release, authorized by
the repository owner in
[Issue #4](https://github.com/wzhoulab/SOP-GDC-001/issues/4) (2026-09-27).
Starting point: accepted Stage C commit
`0c69843d33dba98baae5f95d2f94c34c510359e4` on `work/v1.1.0-stage-c`; closeout
branch `work/v1.1.0-closeout`.

## Corrections completed

- **D1 — documentation and evidence navigation.** README and CHANGELOG now
  target the exact v1.1.0 package (release asset URLs, first-upgrade route);
  AGENTS.md records the released identity state; validation navigation includes
  Stage C and this closeout record.
- **D2 — stale version descriptions.** Engine and `platform_runtime` module
  docstrings corrected. Remaining `v1.0.0` references are intentional migration
  logic, the historical release, or the upgrade route.
- **D3 — lifecycle command guidance.** HELP_TEXT now states that install and the
  first upgrade run from the extracted bundle root, while installed management
  commands run from Home, matching README behavior.
- **D4 — terminal outcome wording.** HELP_TEXT, README, and CHANGELOG now
  distinguish pre-execution cancellation (`Cancelled` /
  `STOPPED_FOR_REVIEW`, no `[FAIL]`) from execution failure or a stopped run
  (`[FAIL]` with state, reason, evidence, Doctor) and from an accepted `PARTIAL`
  delivery shown as `[SUCCESS]` with its missing-sample limitation.
- **D5 — Python prerequisite diagnostics.** Both launchers now name the real
  interpreter choices: the fixed `/usr/bin/python3` on WSL2 and the first
  `python3` in the calling PATH on macOS. Dependency guidance updated.
  Interpreter selection, platform profiles, and PATH handling are unchanged.
- **D6 — Run README derived-output prose.** Derived-output next steps,
  processing text, output relationships, and task-scope wording appear only when
  a derived pair was actually generated. A default All samples + All run states
  that no separate derived pair was requested instead of pointing at a
  nonexistent pair.
- **D7 — researcher-facing checks and navigation.** Run README section 7
  paraphrases what each authoritative check establishes; a failed check remains
  visible in section 1 and section 7, while machine ids and details stay in
  `08_manifest/validation_checks.tsv`. README and help keep the Run README and
  the scientific matrices as the normal first reading path.

## Candidate identity

- Archive: `SOP-GDC-001-v1.1.0.tar.gz`
- SHA-256: `7cd12d9955a34a68b9dd44ecbea56349e28cdb939563a38f9a2d105df6e8497f`
- Built from the `work/v1.1.0-closeout` release source with the existing
  deterministic `scripts/build_bundle.py` and the pinned inputs: WSL2 DTT 2.3
  `1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96`, macOS DTT
  2.3 `c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b`,
  GENCODE v36 table
  `ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355` and
  provenance
  `0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d`.
  Manifest format 2; `sop_version` 1.1.0; 20 manifest files.
- Previous accepted candidate (historical identity, not reassigned):
  `cf5d2b4e5c82c9212aacd4e01f722eb6f7f039dd2a364fe58efef8828c0a9eb6`, built
  from `ee435c7850ba96612ad6f152965fc7f6f809b95c`.
- Changed payload bytes: `README.md`, `SOP-GDC-001`, `bin/SOP-GDC-001`,
  `SOP_GDC_001_v1.1.0.py`, `python/platform_runtime.py`,
  `lifecycle/lifecycle.py` (comment only), and
  `config/product_dependencies.tsv`. CHANGELOG, AGENTS, tests, and `validation/`
  are repository documentation and evidence, not bundle payload. Impact is
  presentation, help, and diagnostic wording only: no scientific selection,
  matrix value or identity, status semantics, completeness rule, output path, or
  lifecycle behavior changed.

## Verification (2026-09-27, WSL2 x86_64, /usr/bin/python3 3.14.4)

- Focused tests: **86/86 OK** (38 + 27 + 8 + 13; `test-results.txt`).
- Run README presentation check: **4/4 scenarios PASS** (default, derived,
  PARTIAL, failed check; `run-readme-check.json` and `run-readme-*.md`).
- Archive: sidecar verified; internal `SHA256SUMS` 20/20 OK;
  `RELEASE_MANIFEST.json` format 2 with `sop_version` 1.1.0; candidate payload
  bytes equal the release source tree.
- Isolated fresh install: `--install` OK; installed `--version` =
  `SOP-GDC-001 1.1.0`; installed `--help` shows the corrected lifecycle,
  outcome, and interpreter text; installed `--doctor` PASS.
- Authentic first upgrade: the published v1.0.0 archive (sidecar verified) was
  installed in a separate fresh isolated Home and upgraded from the v1.1.0
  bundle root: `1.0.0 -> 1.1.0`, v1.0.0 retained, state HEALTHY, installed
  `--version` 1.1.0, `--doctor` PASS.
- Launcher diagnostics: both launchers were exercised under controlled platform
  dispatch (fake Darwin `uname` with a failing or absent first-PATH `python3`);
  each refused cleanly with the platform-accurate message, and the WSL2 branch
  keeps the fixed `/usr/bin/python3`.

## Evidence inheritance and limits

- Accepted Stage C WSL2 full-TCGA coverage, independent source spot checks, and
  native macOS lifecycle/TCGA-CHOL evidence are inherited for unchanged
  behavior and unchanged frozen inputs (DTT 2.3, GENCODE v36). The 33-project
  scan was not repeated.
- The macOS-specific message wording is verified by controlled dispatch and
  source inspection on WSL, not by a new macOS execution; the macOS interpreter
  selection and lifecycle behavior are unchanged and remain covered by the
  accepted Stage C macOS evidence.
- Presentation checks regenerate Run READMEs from preserved facts with neutral
  sample and file labels and a report date pinned to the preserved Stage C run
  completion time, so the fixtures are byte-stable; no scientific run or matrix
  was recomputed.
- The Release publication, remote readback, published-asset re-download, and
  final consumer-path verification are recorded on Issue #4. This repository
  record predates publication and does not itself create release identity.
