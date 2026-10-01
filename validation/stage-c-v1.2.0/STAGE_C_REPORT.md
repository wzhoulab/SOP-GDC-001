# SOP-GDC-001 v1.2.0 Stage C report (Issue #7)

## 1. Scope, identity, and environment

Impact-based qualification of the accepted v1.2.0 Stage B candidate (Issue #6),
authorized by Issue #7 and the owner-authorized continuation amendment (Issue #7
comment `5918771714`). This is not a release stage; v1.1.0 remains the Current
Formal release.

- Stage branch: `work/v1.2.0-stage-c`, based on the accepted Stage B source
  `4b862c4e8bced45a7be12a9df8019349855d3ee1`.
- Stage C source commits: `2522f11` (non-BRCA subtype-menu gate), `8ed0fd5`
  (same-system additional gene-type publication + gene-type-neutral folder
  README), `83a9611` (generated folder README wording is documentation, not a
  conflict) plus the evidence commits; the exact handoff SHA is recorded in the
  Stage C final Issue comment and in `SOURCE_IDENTITY.txt`.
- Candidate chain (all deterministic rebuilds):
  - Stage B accepted (historical): `a16cd6085d2006aded118c1598755c1a109e454600c81989e5f8bde0c1a02237`
  - Stage C first fix: `bc7197c6fb72a173ed7fc61d0fc76fc416fcc13034ce7d050b5c3a8a2039e9df` (historical)
  - Stage C second fix: `948b51e822acb52b9f12e8cdfa47a02099bc8e0c2c9ad9d21ffaec4aec74b919` (historical)
  - **final Stage C candidate: `df316ec779627cadb8baa9bbc28f5efa7d1e72a039c514fa7e44efbc428a0230`**
- WSL2 x86_64 (`microsoft-standard-WSL2`), `/usr/bin/python3` 3.14.4, GDC
  release 46.0 (2026-08-10). This was the WSL execution environment; native
  macOS continuation is now recorded in `macos/MACOS_STAGE_C_REPORT.md`.
- Formal v1.1.0 archive SHA-256 (verified from the actual Release asset):
  `7cd12d9955a34a68b9dd44ecbea56349e28cdb939563a38f9a2d105df6e8497f`.

## 2. Candidate and environment identity

Verified before use: archive sidecar, internal `SHA256SUMS` (19/19 covered,
consistent with the 20-entry manifest), `RELEASE_MANIFEST.json` format 2 with
`sop_version` 1.2.0, `engine/SOP_GDC_001_v1.2.0.py`, minimum Python 3.11, both
supported platforms, both pinned DTT 2.3 identities, and GENCODE v36 identity
with 60,660 rows. Qualification ran through the installed product in isolated
validation HOME(s); the user's everyday installation and result trees were not
used.

## 3. Historical Stage C WSL evidence (unchanged)

- Focused real TCGA-CHOL fresh-acquisition regression through the installed
  candidate: COMPLETE 44/44, 60,660 canonical rows, 44 unique byte-ordered
  sample columns, valid inventory/SUCCESS/README, no unnecessary derived pair,
  no subtype menu for a non-BRCA project.
- Real non-BRCA accepted-COMPLETE reuse, performed inside a network namespace
  with no network access: CORE_REUSE, derived pair published with expression
  downloads 0, exact canonical subset verified independently, identical repeat a
  byte-identical no-op, and real `unregistered_expression_artifact` /
  `conflicting_derived_artifact` refusals without overwrite.
- Full release-46 TCGA-BRCA classification/mapping/provenance universe audit
  (1106 Primary Tumor columns) with the frozen PAM50 and Clinical receptor counts
  and reasons.
- Evidence: `logs/TCGA-CHOL-*.log`, `logs/audit-*.txt`, `logs/brca-universe-audit.txt`,
  `audit/*.json`, `brca-availability.txt`, `MACOS_CONTINUATION_CHECKLIST.md`.

The preserved historical accepted release-46 TCGA-BRCA tree remains unavailable;
its absence is recorded in `brca-availability.txt`.

## 4. Owner-authorized real TCGA-BRCA reconstruction (Formal v1.1.0)

Per Issue #7 comment `5918771714`, a new validation-only real accepted BRCA tree
was built with the **exact Formal v1.1.0 product** at GDC release 46.0.

- Formal v1.1.0 archive verified (digest, sidecar, internal `SHA256SUMS`,
  manifest, engine v1.1.0, GENCODE, DTT WSL identity), installed into the
  dedicated isolated validation HOME, `--version` = 1.1.0, `--doctor` PASS.
- Real installed-product acquisition: TCGA-BRCA, All samples + All,
  2026-09-30T20:11:44Z -> 2026-09-30T21:10:34Z, exit 0, **COMPLETE
  1226/1226**, no failed samples, no repair needed.
- Result tree: `/home/yangeforever/SOP_GDC_Validation/stage-c-v1.2.0/brca/home/Lab_Project/Public_GDC/TCGA_BRCA`
  (retained outside Git; 2.5 GB with all continuation publications).
- Independently verified (`brca-reconstruction-identity.txt`,
  `brca-reconstruction-verify.json`): GDC release 46.0; run id
  `20260930T201144Z_f1604e91`; **1226 delivered expression samples, 1106 Primary
  Tumor samples, 1095 cases**; 60,660 GENCODE v36 gene rows; 1226 unique
  byte-ordered canonical sample columns; canonical raw/display axes identical;
  Run README seven sections with two Methods sentences; no derived artifacts and
  no subtype output (v1.1.0 default run).
- Canonical identity of the reconstruction:
  - raw `03_expression/TCGA_BRCA_all_samples_all_genes_unstranded_raw_counts.tsv`
    SHA-256 `ff745cbcb14d37d458240853c4cdaf46ccef869a49063801c404d7e44337416f`
  - display `03_expression/TCGA_BRCA_all_samples_all_genes_log2_fpkm_uq_plus_1.tsv`
    SHA-256 `ba10423b735d51fd4a3d3b8bcb73a882779d26e84a81c63872b533dfe55c3591`
  - pre-upgrade complete byte/hash baseline: `brca-pre-upgrade-baseline.tsv`
    (18 files, 922,222,943 bytes, baseline SHA-256 `b90abc8b4cbcf663513ead9dd026757fdc505a2aa948c942a07053448b55372c`).
- This tree is Stage C qualification evidence generated with Formal v1.1.0; it is
  **not** the lost historical v1.1.0 Stage C tree.

## 5. Real v1.1.0 -> final v1.2.0 compatibility

Established on the same isolated validation installation (`brca-lifecycle-compat.txt`):

- Formal v1.1.0 installed and verified (`--version` 1.1.0, `--doctor` PASS).
- Supported lifecycle upgrade to the final candidate: `Upgraded: SOP-GDC-001 1.1.0 -> 1.2.0`;
  installed `--version` 1.2.0; `--doctor` PASS; v1.1.0 retained for rollback
  (`previous_releases` `['1.1.0']`, both release trees present).
- **The accepted BRCA tree is byte-identical across the reinstall and the
  upgrade** (38/38 files at the pre-upgrade snapshot; observed PASS for both
  transitions).
- Re-running `TCGA-BRCA` verified the accepted authority locally and entered
  CORE_REUSE (entry message present), not NEW and not COMPLETE_REFUSE; the
  default selection was reported as already available and the tree was
  byte-identical afterwards.
- The stable core remains identical to the reconstruction baseline after all
  continuation publications: canonical raw/display and the `00_source` /
  `01_metadata` / `02_annotation` records are unchanged; `canonical_core_run_id`
  remains `20260930T201144Z_f1604e91`.

## 6. Real BRCA derived and subtype publication (final candidate)

All runs used the installed final candidate; each reported
`Expression downloads this run: 0` with no DTT invocation.

- Plain derived reuse: All samples + lncRNA raw/display pair published from the
  accepted core; an independent audit confirms the pair is the exact canonical
  subset with the requested gene axis and accepted ordering; previously accepted
  expression artifacts were preserved byte-identically; the exact repeat was a
  byte-identical already-available no-op (manifest/inventory/SUCCESS unchanged).
- PAM50: the historical first publication (Primary + protein_coding, candidate
  `bc7197c6...`) demonstrated annotation-only acquisition (1 artifact), inner
  `mmc2.xlsx` SHA-256 verification before use, transient-only workbook, no XLSX
  published, `subtype_assignments_pam50.tsv`, exact manifest `subtype_evidence`,
  the flat `pam50/` folder with all five classes + Unclassified, and exact
  sample-level identity without case broadcast. Under the final candidate,
  Primary + lncRNA published its class matrices while **reusing the accepted
  PAM50 assignment record byte-identically with no annotation refetch**
  (`... acquired: 0`); the existing protein_coding selection remains a
  byte-identical no-op.
- Clinical receptor: first publication under the final candidate (Primary +
  protein_coding) performed the annotation-only first fetch (1 artifact, inner
  SHA verified, 0 expression downloads) and published
  `subtype_assignments_clinical_receptor.tsv` plus all class matrices; Primary +
  lncRNA then reused the accepted Clinical assignment record with no refetch;
  the exact repeat was a no-op.
- Final generation authority: `run_id` `20260930T212906Z_82a6ce6a`, status
  COMPLETE, 54 cumulative derived artifacts, both `subtype_evidence` entries,
  one `run_manifest.json` / `artifact_inventory.tsv` / `SUCCESS`; no XLSX
  anywhere in the tree.

## 7. Full published-tree 1106-sample audit

`audit_published_brca_tree.py` audited the real published tree over all 1106
eligible Primary Tumor columns for both systems and both published gene types
(protein_coding and lncRNA): **BRCA_TREE_AUDIT PASS**
(`logs/published-tree-audit.log`, `brca-published-tree-audit.json`).

- PAM50 (both gene types): Luminal A **565**, Luminal B **217**, HER2-enriched
  **82**, Basal-like **186**, Normal-like **39**, Unclassified **17**
  (**5 CLOW** + **12** without a published sample-level assignment); classified
  coverage **1089/1106**.
- Clinical receptor (both gene types): HR+/HER2- **693**, HR+/HER2+ **126**,
  HR-/HER2+ **38**, TNBC **180**, Unclassified **69**; classified coverage
  **1037/1106**; reasons exactly **48** ER and PR both `[Not Evaluated]`,
  **1** ER Indeterminate, **1** PR Indeterminate, **1** PR `[Not Evaluated]`,
  **17** HER2 Indeterminate, **1** HER2 `CopyNum Not Available`.
- Machine checks over the whole universe for every published set: exactly one
  assignment row per eligible column, no duplicate/foreign/missing identity,
  disjoint class partitions unioning to all 1106, class matrix headers exactly
  equal to the assignment subsets in accepted canonical order, raw/display axes
  identical, raw and display values exactly equal to the canonical subsets, the
  requested gene axis exact per class matrix, assignment evidence fully
  re-derived, inventory covering every published artifact, manifest
  `subtype_evidence` matching the pinned identity, folder READMEs consistent,
  Run README seven sections with <= 3 Methods sentences and the subtype sentence
  present, no transient XLSX.
- Published-tree edge review (`brca-published-tree-edge-review.txt`): all 5 CLOW
  rows with the raw value preserved, all 12 no-assignment samples, every Clinical
  Unclassified reason group with members and evidence, all 11 multiple-Primary
  cases, and matrix-membership agreement for all four published sets
  (1106 columns each) with no membership conflict or mismatch.

## 8. Defects, fixes, and rerun impact

| # | Class | Finding | Correction | Rerun impact |
| --- | --- | --- | --- | --- |
| 1 | Product | A non-BRCA accepted COMPLETE core could still be offered the BRCA subtype menu in reuse mode. Found by the focused reuse qualification. | Project gate on the subtype choice; focused test. `2522f11`. | Candidate rebuilt `bc7197c6...`; suites rerun; CHOL evidence re-established. |
| 2 | Audit script | Derived-subset reconstruction misaligned `csv.reader` iteration; annotation temp directory closed before parsing; wrong facts key. | Corrected the audit scripts. | Audits re-run; no product impact. |
| 3 | Product | Requesting an already-published subtype system with a different gene type was refused as `incomplete_existing_derived_selection` because the shared system records were treated as part of each per-request set. Found by the real-tree qualification. | `expected_derived_units` now separates selection units from shared system records; documentation records are excluded from conflict comparison; focused test. `8ed0fd5` / `83a9611`. | Candidate rebuilt `948b51e8...` then `df316ec7...`; all six suites rerun (110/110 OK) and the real-tree continuation re-run end to end. |
| 4 | Environment/audit | Loading the Formal v1.1.0 engine from the extracted bundle wrote `__pycache__` into the bundle tree, which the lifecycle then refused as inventory extras. | Bytecode writing disabled in the audit script; the extracted bundle cleaned; the preserved pre-fix refusal record moved to `audit/preserved-run-records/` as evidence. | Reinstall/upgrade sequence re-run cleanly; no product impact. |

Historical candidate identities are preserved; the final candidate is
`df316ec7...` from source `83a9611`.

## 9. Inherited evidence and justification

- The accepted v1.1.0 WSL2 33/33 TCGA acquisition/harmonization qualification
  remains inherited: Stage C changed no acquisition, exclusion,
  replicate-precedence, transfer, canonical-construction, GENCODE, value, or
  COMPLETE/PARTIAL behavior. The real BRCA reconstruction additionally
  re-exercised that path at full scale (1226/1226, one repair-free COMPLETE run).
- The accepted v1.1.0 native macOS lifecycle evidence is inherited for unchanged
  platform behavior. The v1.2.0 native macOS arm64 affected-path qualification
  execution is complete against the final candidate; see
  `macos/MACOS_STAGE_C_REPORT.md` and its linked evidence. Stage C remains
  pending reviewer acceptance.
- The historical Stage C CHOL and universe-audit evidence remains valid for the
  layers it proves; the real-tree audit supersedes the earlier
  classification-layer-only substitution for the matrix/output/provenance
  evidence.

## 10. Retained results and committed evidence

- Retained outside Git:
  - reconstructed tree `/home/yangeforever/SOP_GDC_Validation/stage-c-v1.2.0/brca/home/Lab_Project/Public_GDC/TCGA_BRCA`
    (1226 canonical columns; canonical hashes above; 76 files).
  - validation HOME, extracted Formal v1.1.0 and candidate bundles, run logs,
    baselines, audits, and the preserved pre-fix refusal records under
    `/home/yangeforever/SOP_GDC_Validation/stage-c-v1.2.0/brca/`.
- Committed under `validation/stage-c-v1.2.0/`: `STAGE_C_REPORT.md`,
  `coverage.tsv`, `candidate-identity.txt`, `SOURCE_IDENTITY.txt`,
  `MACOS_CONTINUATION_CHECKLIST.md`, `brca-availability.txt`,
  `brca-reconstruction-identity.txt`, `brca-reconstruction-verify.json`,
  `brca-pre-upgrade-baseline.tsv`, `brca-pre-upgrade-snapshot-v2.tsv`,
  `brca-lifecycle-compat.txt`, `brca-published-tree-audit.json`,
  `brca-published-tree-edge-review.txt`, the audit scripts, and focused
  `logs/`. No matrices, expression downloads, raw `mmc2.xlsx`, candidate
  archives, credentials, or caches were committed.

## 11. Remaining limitations

1. Native macOS arm64 affected-path execution is now finished against the
   exact final candidate `df316ec7...` from source `83a9611`, pending reviewer
   acceptance. See `macos/MACOS_STAGE_C_REPORT.md`. Authorized deterministic
   candidate reconstruction reproduced the frozen digest; the CHOL context is
   explicitly a new macOS Stage C qualification reconstruction, not the
   unavailable historical WSL tree. Both native lifecycle and real
   COMPLETE -> CORE_REUSE -> derived -> byte-identical no-op passed.
2. The reconstructed BRCA tree is new qualification evidence generated with
   Formal v1.1.0; it is not the lost historical Stage C tree, and the historical
   tree's absence remains recorded in `brca-availability.txt`.
3. The Europe PMC outer supplementary archive is repackaged between fetches; the
   pinned inner `mmc2.xlsx` SHA-256 remains the verified identity.
4. The reconstruction and audit depend on GDC release 46.0; a later release would
   be a new evidence question.

WSL and native Mac execution evidence is ready for reviewer disposition.
This is not self-acceptance, Formal designation, or Stage D authorization.
Issue #7 remains open for reviewer acceptance.
