# SOP-GDC-001 v1.2.0 Stage B report (Issue #6)

## Scope and authority

Implements the v1.2.0 contract accepted in Stage A (Issue #5, reviewer
acceptance comment 5916615945) under Stage B (Issue #6). This is a development
candidate: v1.1.0 remains the Current Formal release.

- Stage branch: `work/v1.2.0-stage-b`, starting from the exact baseline
  `f1206efe321490265479bf3841d46d3f875bf182`.
- Adopted BENEDICT revision: `3081ead99eb349053aca5753caf92fc9a294c239`.

## Implemented changes

- One current engine `SOP_GDC_001_v1.2.0.py`; `VERSION`, launcher, lifecycle,
  build inputs, runtime declarations, tests, README, CHANGELOG, and AGENTS.md
  updated coherently. `SUPPORTED_MANIFEST_PREDECESSORS` now includes `1.1.0`
  so an installed v1.1.0 release can be upgraded and retained for rollback.
- Accepted COMPLETE dispatch now returns `CORE_REUSE` for accepted-result
  versions inside the frozen compatibility contract (v1.1.0 and v1.2.0); older
  accepted versions keep `COMPLETE_REFUSE`, and PARTIAL remains repair-only.
- Local reuse path (`execute_reuse`): verifies the accepted authority, offers
  the existing scope/gene-type menus plus a subtype system choice for
  `All samples`, `All tumors`, and `Primary`, and makes zero GDC API calls, zero
  DTT invocations, and zero expression downloads. A first subtype request may
  acquire only the pinned published annotation artifact; later same-system
  requests reuse the accepted assignment record locally.
- Candidate-generation publication: the candidate is built from the accepted
  bytes in staging, the requested artifacts are validated, previously accepted
  artifacts are proven byte-identical, and publication reuses the existing
  quarantine/rename/verify/rollback pattern with a pre-promotion baseline
  recheck. The accepted tree is never mutated in place.
- Stable core identity in the one existing `run_manifest.json` authority:
  `canonical_core_run_id`, `canonical_raw_sha256`, `canonical_display_sha256`,
  plus a single current `derived_generation` record and cumulative
  `derived_artifacts`. No second inventory, second SUCCESS, or generation
  history subsystem was added.
- Byte-identical no-op, `conflicting_derived_artifact`,
  `incomplete_existing_derived_selection`, `unregistered_expression_artifact`,
  and `accepted_core_changed` refusals.
- TCGA-BRCA subtype pilot: Clinical receptor and published PAM50 from the pinned
  Thennavan et al. 2021 Data S1 (`mmc2.xlsx`, SHA-256
  `a14aafe4acc0700d4d0a40032904380988ba266b3d226ee8e8540df0cc8d623f`), parsed
  with a narrow standard-library reader (`zipfile` + `xml.etree`) that verifies
  the artifact hash, worksheet, headers, identity uniqueness, and controlled
  vocabularies before any value is consumed. The raw workbook is fetched only
  into transient space and is never published or redistributed.
- Flat output folders `03_expression/pam50/` and
  `03_expression/clinical_receptor/`, one machine assignment record per system
  under `08_manifest/`, short folder READMEs, the subtype Methods sentence, the
  `<=3` sentence limit, and researcher-facing `All` wording.

## Focused verification (WSL2 x86_64, /usr/bin/python3 3.14.4)

- Test suites: 107 tests, all OK.
  - `tests/test_sop_gdc_001.py` 38 OK
  - `tests/test_stage5_lifecycle.py` 27 OK
  - `tests/test_stage6_platform.py` 8 OK
  - `tests/test_stage7_management.py` 13 OK
  - `tests/test_stage_b_reuse.py` 13 OK
  - `tests/test_stage_b_subtype.py` 8 OK
- Covered responsibilities: dispatch outcomes (including v1.0.0 protection and
  PARTIAL repair-only), v1.1.0 COMPLETE reuse, unchanged canonical hashes,
  cumulative artifact preservation, local publication, byte-identical no-op,
  conflict/incomplete/unregistered refusal, baseline-change refusal,
  publication rollback, zero GDC/DTT/urlopen access during plain reuse,
  annotation-only first fetch, same-system reuse without refetch, workbook
  structure/hash/header/identity/vocabulary refusals, PAM50 sample-level mapping
  without broadcast, the Clinical receptor truth table and Primary-only
  case-level mapping, partition disjointness/union, output naming, empty-class
  header-only matrices, requested gene-type axis, assignment/manifest
  provenance consistency, README behavior, and the `All` wording.
- Stage A oracle replay (`validation/stage-b-v1.2.0/oracle_replay.py`): the
  eligible TCGA-BRCA universe was rebuilt from GDC release 46.0 metadata with
  the product's own selection code and classified with the v1.2.0 engine against
  the live pinned artifact. Result: **PASS**, reproducing exactly
  1106 Primary Tumor columns, PAM50 565/217/82/186/39/Unclassified 17
  (5 CLOW + 12 without a published sample-level assignment), Clinical receptor
  693/126/38/180/Unclassified 69, and the exact Unclassified reason
  distribution.
- Installed-candidate check: `SOP-GDC-001-v1.2.0.tar.gz` installed into an
  isolated HOME; installed `--version` = `SOP-GDC-001 1.2.0`, `--doctor` PASS,
  and the installed command published a derived pair and a PAM50 subtype folder
  from an accepted core with `expression downloads this run: 0`, preserving the
  accepted canonical bytes and cumulative derived artifacts.

## Candidate identity

- Archive: `SOP-GDC-001-v1.2.0.tar.gz`
- SHA-256: `a16cd6085d2006aded118c1598755c1a109e454600c81989e5f8bde0c1a02237`
- Source commit: recorded in the Stage B final Issue comment.
- Internal `SHA256SUMS` verified 20/20; `RELEASE_MANIFEST.json` format 2 with
  `sop_version` 1.2.0, both platform DTT identities, GENCODE v36 identity, and
  `engine/SOP_GDC_001_v1.2.0.py`.
- The archive and sidecar are build artifacts outside the repository and are not
  committed.

## Evidence inheritance and remaining work

- The accepted v1.1.0 33/33 TCGA acquisition/harmonization qualification, the
  Stage C macOS arm64 lifecycle evidence, and the v1.1.0 closeout verification
  are inherited for untouched core behavior. The 33-project scan was not rerun.
- Remaining for Stage C: the full impact-based qualification (real accepted
  COMPLETE reuse contexts, the full-machine subtype audit on a real accepted
  TCGA-BRCA tree, native macOS arm64 reuse/derived regression) and any
  dual-platform support claim. Stage B makes no final dual-platform v1.2.0
  qualification claim.

## Limitations

- The subtype oracle replay depends on the current GDC release; it reproduced
  the frozen Stage A counts at GDC release 46.0.
- The Europe PMC supplementary archive is repackaged between fetches (observed
  archive SHA-256 values differ), while the pinned inner `mmc2.xlsx` SHA-256 is
  stable; the product identity is the inner artifact, which the product verifies
  before consuming values.
- PAM50 and Clinical receptor remain independent; neither fills, repairs, or
  overrides the other.
