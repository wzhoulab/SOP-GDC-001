# SOP-GDC-001 v1.2.0 Stage C report (Issue #7)

## 1. Scope, identity, and environment

Impact-based qualification of the accepted v1.2.0 Stage B candidate (Issue #6),
authorized by Issue #7. This is not a release stage; v1.1.0 remains the Current
Formal release.

- Stage branch: `work/v1.2.0-stage-c`, based on the accepted Stage B source
  `4b862c4e8bced45a7be12a9df8019349855d3ee1`.
- Stage C source commits: `2522f11` (bounded product fix, see §8) plus the
  evidence commit on this branch; the exact handoff SHA is recorded in the
  Stage C final Issue comment and in `SOURCE_IDENTITY.txt`.
- Final Stage C candidate: `SOP-GDC-001-v1.2.0.tar.gz`, SHA-256
  `bc7197c6fb72a173ed7fc61d0fc76fc416fcc13034ce7d050b5c3a8a2039e9df`
  (deterministic rebuild reproduced the same digest).
- Stage B candidate `a16cd6085d2006aded118c1598755c1a109e454600c81989e5f8bde0c1a02237`
  remains the accepted historical identity; the Stage C fix changed product
  bytes, so the Stage C candidate is a new identity.
- WSL2 x86_64 (`microsoft-standard-WSL2`), `/usr/bin/python3` 3.14.4, GDC
  release 46.0 (2026-08-10). No macOS hardware or remote route is reachable from
  this environment.
- Formal v1.1.0 archive SHA-256 (inherited identity):
  `7cd12d9955a34a68b9dd44ecbea56349e28cdb939563a38f9a2d105df6e8497f`.

## 2. Candidate and environment identity (Issue #7 §3)

Verified before use, from the accepted Stage B archive and after the Stage C
rebuild: archive sidecar, internal `SHA256SUMS` 20/20, `RELEASE_MANIFEST.json`
format 2 with `sop_version` 1.2.0, `engine/SOP_GDC_001_v1.2.0.py`, minimum
Python 3.11, both supported platforms, both pinned DTT 2.3 identities, and
GENCODE v36 identity with 60,660 rows. Qualification runs used the installed
product entry point from an isolated validation HOME
(`/home/yangeforever/SOP_GDC_Validation/stage-c-v1.2.0/home`), never the user's
everyday installation or result trees. Evidence: `candidate-identity.txt`,
`logs/install.txt`, `logs/version.txt`, `logs/doctor.txt`.

## 3. WSL focused fresh-acquisition regression (Issue #7 §4)

Project: **TCGA-CHOL**, All samples + All, through the installed Stage C
candidate.

- GDC release/state: 46.0 (2026-08-10), 44 expression-available samples,
  185,940,909 selected source bytes.
- Window: 2026-09-30T19:37:36Z -> 2026-09-30T19:40:14Z; exit 0; **COMPLETE**
  with 44/44 delivered.
- Result location:
  `/home/yangeforever/SOP_GDC_Validation/stage-c-v1.2.0/home/Lab_Project/Public_GDC/TCGA_CHOL`
  (41 MB, retained outside Git).
- Verified by `validation/stage-c-v1.2.0/audit_stage_c_context.py --mode fresh`
  (`AUDIT PASS`): NEW routing and confirmation, real DTT transfer, canonical
  matrices with 60,660 gene rows and 44 unique byte-ordered sample columns,
  canonical raw/display axis identity, valid inventory/SUCCESS binding and Run
  README (seven sections, two Methods sentences), `canonical_core_run_id`
  present, and `canonical_raw_sha256` / `canonical_display_sha256` matching the
  actual files. The default fresh run published no derived pair and no subtype
  output; the fresh path exposes no subtype menu for a non-BRCA project.
- Evidence: `logs/TCGA-CHOL-fresh.log`, `logs/audit-fresh.txt`,
  `audit/fresh-context.json`.

## 4. Real non-BRCA accepted COMPLETE reuse (Issue #7 §5)

The real CHOL COMPLETE tree was reused through the installed command **inside a
network namespace with no network access** (`unshare -rn`), on
2026-09-30T19:40:55Z -> 19:40:57Z.

- CORE_REUSE entered after local accepted-authority verification
  ("Accepted COMPLETE result found.", "Mode: local derived selection"); no
  subtype menu was offered for the non-BRCA project.
- One non-default derived pair published: All tumors + protein_coding.
  `Expression downloads this run: 0; published annotation artifacts acquired: 0`.
  No DTT stage ran; the operation completed in ~2 s.
- Independent audit (`AUDIT PASS`, `logs/audit-derived.txt`): the raw and display
  derived files are the exact canonical subset for the requested scope, gene
  axis, accepted sample ordering, and value semantics; canonical raw/display
  bytes and recorded hashes unchanged; `canonical_core_run_id` preserved; one
  current manifest/inventory/SUCCESS authority.
- Identical repeat: successful already-available no-op ("All requested derived
  artifacts are already available byte-identically"); all 18 inventory entries,
  `run_manifest.json`, and `SUCCESS` byte-identical before/after
  (`logs/noop-state-comparison.txt`).
- Real refusal paths in an isolated copy (`refusal-home`): an unregistered
  expression artifact refused with `unregistered_expression_artifact`; a
  registered derived artifact with differing bytes refused with
  `conflicting_derived_artifact`. Both exited 3 with no overwrite and no
  publication; the conflicting bytes were preserved
  (`logs/TCGA-CHOL-refusal-*.log`, `logs/refusal-pre-state.txt`).
- Evidence: `logs/TCGA-CHOL-reuse-derived-nonet.log`,
  `logs/TCGA-CHOL-reuse-noop-nonet.log`, `audit/derived-context.json`.

## 5. Real accepted TCGA-BRCA context (Issue #7 §6) — NOT AVAILABLE

The preserved accepted release-46 TCGA-BRCA COMPLETE result tree is genuinely
unavailable in this execution environment. The exact searches and their empty
results are recorded in `brca-availability.txt`:

- `/home/yangeforever/SOP_GDC_Validation` and
  `/home/yangeforever/SOP_GDC_Validation/stage-c/...` do not exist;
- `~/Lab_Project/Public_GDC/` contains only two stopped TCGA-LAML run records;
- no `TCGA_BRCA`/`TCGA_CHOL`/`TCGA_ACC` result directory exists under `/home`,
  `/mnt/c`, `/opt`, or `/srv` (bounded depth 6-8, heavy directories pruned);
- no `SUCCESS` marker exists under any `TCGA*` path.

Per Issue #7 §6 the full BRCA expression source was **not** re-downloaded and no
different release was substituted. Consequently the following could not be
executed and are recorded as the Stage C evidence gap: the v1.1.0 -> v1.2.0
accepted-tree compatibility sequence, plain derived reuse on the real BRCA tree,
first-fetch/later-reuse PAM50 and Clinical receptor publication on a real BRCA
tree, the full 1106-sample **matrix/output** audit, and the edge review of a real
published BRCA tree.

Substitute qualification performed (real public release-46 data, full universe,
classification/mapping/provenance layer only): `brca_universe_audit.py` rebuilt
the eligible universe with the product's own selection code and classified all
1106 Primary Tumor columns with the product's classifier against the live pinned
artifact. **BRCA_UNIVERSE_AUDIT PASS** (`logs/brca-universe-audit.txt`):

- accepted expression samples 1226; Primary Tumor columns 1106; cases 1095;
- PAM50: Luminal A 565, Luminal B 217, HER2-enriched 82, Basal-like 186,
  Normal-like 39, Unclassified 17 (5 CLOW + 12 without a published sample-level
  assignment); classified coverage 1089/1106;
- Clinical receptor: HR+/HER2- 693, HR+/HER2+ 126, HR-/HER2+ 38, TNBC 180,
  Unclassified 69; classified coverage 1037/1106; reason distribution 48 + 1 + 1
  + 1 + 17 + 1 exactly as frozen;
- one assignment row per eligible column, no duplicate/foreign identity,
  disjoint classes, union = all 1106, no non-Primary leakage, full evidence-field
  re-derivation from the published rows, and 11/11 no-broadcast checks for the
  columns whose case carries a published call.
- Edge review (`audit/brca-edge-review.txt`): all 5 CLOW rows with raw value
  preserved; all 12 no-assignment samples; every Clinical Unclassified reason
  group with its members and evidence values; the 11 multiple-Primary cases with
  sample-level PAM50 and case-level Clinical classes; anomaly scan found no
  unexpected reason code and no non-Primary identity.

The real 2212-row assignment record used for the edge review is retained outside
Git at
`/home/yangeforever/SOP_GDC_Validation/stage-c-v1.2.0/audit/brca-assignments-both-systems.tsv`.

## 6. Native macOS arm64 qualification (Issue #7 §8) — NOT AVAILABLE

No macOS hardware or remote route is reachable from this environment. All safe
WSL qualification items were completed, and the exact continuation checklist is
`MACOS_CONTINUATION_CHECKLIST.md`. No final dual-platform v1.2.0 qualification
is claimed, and Issue #7 remains open.

## 7. Defects, fixes, and rerun impact (Issue #7 §9)

| # | Class | Finding | Correction | Rerun impact |
| --- | --- | --- | --- | --- |
| 1 | Product | A non-BRCA accepted COMPLETE core could still be shown the BRCA subtype system menu in reuse mode (`choose_reuse_subtype` lacked a project gate), which would have allowed a non-pilot project to attempt a BRCA published-annotation classification. Found by the Stage C focused reuse qualification. | `choose_reuse_subtype` now requires the target project to be TCGA-BRCA; a focused test records the gating. Commit `2522f11`. | Product bytes changed: Stage C candidate rebuilt as `bc7197c6...` (Stage B `a16cd608...` preserved as historical). All six suites rerun on the new source (108/108 OK). The CHOL fresh acquisition, reuse, no-op, and refusal evidence were produced with the new candidate. |
| 2 | Audit script | Derived-subset reconstruction misaligned `csv.reader` iteration (zip over source and derived readers). | Consume the derived reader only for the requested gene rows and compare the five gene-identity columns. | Re-ran the derived audit; no product impact. |
| 3 | Audit script | `acquire_subtype_evidence` temporary directory was closed before parsing, and the oracle mapping used a wrong facts key. | Parse inside the temporary-directory context; corrected the fact key. | Re-ran the universe audit; no product impact. |

The Stage B focused tests and oracle replay were rerun on the Stage C source as
part of the 108/108 result; Stage B evidence is superseded by the Stage C rerun
for the affected responsibilities.

## 8. Inherited evidence and justification (Issue #7 §2, §9)

- The accepted v1.1.0 WSL2 33/33 TCGA acquisition/harmonization qualification is
  inherited: Stage C did not change acquisition, exclusion, replicate
  precedence, transfer, canonical construction, GENCODE identity, value
  transformation, or COMPLETE/PARTIAL semantics. The CHOL fresh regression
  re-exercised the fresh path end to end at proportionate scale.
- The accepted v1.1.0 native macOS arm64 lifecycle evidence is inherited for
  platform behavior that Stage C did not change; the v1.2.0 macOS affected-path
  qualification itself remains outstanding (§6).
- The Stage B regression and oracle evidence is inherited only where the Stage C
  fix does not touch it; the full suite was rerun on the Stage C source.

## 9. Remaining limitations and unresolved items

1. No real accepted TCGA-BRCA tree in this environment (exact search in
   `brca-availability.txt`): the real BRCA derived/subtype publication,
   v1.1.0 -> v1.2.0 accepted-tree compatibility, and the 1106-sample
   matrix/output audit remain unexecuted. The full-universe classification,
   mapping, and provenance layer was audited 100% on real release-46 data, but
   matrix-level publication evidence for BRCA is only available from the Stage B
   synthetic accepted-core end-to-end run plus the real CHOL derived-pair audit.
2. No macOS hardware: the affected-path macOS qualification and the final
   dual-platform claim remain outstanding; the exact continuation checklist is
   provided.
3. The Europe PMC supplementary archive is repackaged between fetches (a
   further distinct archive SHA-256 was observed), while the pinned inner
   `mmc2.xlsx` SHA-256 remained byte-stable and was verified by the product
   before any value was consumed; the inner artifact remains the recorded
   identity.
4. The BRCA universe audit depends on the current GDC release (46.0); a later
   release would be a new evidence question.

Stage C is therefore **not complete as a dual-platform, real-BRCA qualification**.
The Issue remains open for reviewer acceptance and completion of the two
recorded continuations.
