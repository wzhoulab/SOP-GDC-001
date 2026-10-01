# Stage C macOS arm64 continuation checklist — execution completed

Native execution is now recorded in `macos/MACOS_STAGE_C_REPORT.md`, pending
reviewer acceptance. Direct user instructions and Issue #7 amendment
5923633922 replaced the unavailable transfer dependencies with deterministic
candidate reconstruction and a new isolated **macOS Stage C qualification
reconstruction**. The builder reproduced the exact frozen archive digest;
this does not create a new candidate identity or historical WSL tree identity.

Issue #7 requires focused native macOS arm64 qualification for the affected
v1.2.0 paths. No macOS hardware is reachable from the WSL Stage C execution
environment, so the WSL qualification is complete and the following exact steps
remain for a macOS executor. Do not claim final dual-platform qualification
until these are done and recorded on Issue #7.

## Inputs

- Stage C candidate archive: `SOP-GDC-001-v1.2.0.tar.gz`
  - SHA-256 `df316ec779627cadb8baa9bbc28f5efa7d1e72a039c514fa7e44efbc428a0230`
  - built from the Stage C source commit recorded on Issue #7; it supersedes the
    Stage B candidate `a16cd6085d2006aded118c1598755c1a109e454600c81989e5f8bde0c1a02237`
    because of the non-BRCA subtype-menu fix.
- Stage C branch: `work/v1.2.0-stage-c` (contains the evidence and the exact
  source). The final Stage C candidate was rebuilt at source commit `83a9611`
  after two bounded Stage C product fixes (non-BRCA subtype-menu gate; same
  system additional gene-type publication + gene-type-neutral subtype folder
  README; generated folder README is documentation, not a conflict), so it supersedes candidate `bc7197c6...`.
- Real COMPLETE validation tree for reuse: the newly authorized macOS Stage C
  qualification reconstruction, generated through installed final v1.2.0
  using TCGA-CHOL / All samples / All. Historical WSL transfer is not required.
- Optional formal prerequisite: the published v1.1.0 archive
  (`SOP-GDC-001-v1.1.0.tar.gz`, SHA-256
  `7cd12d9955a34a68b9dd44ecbea56349e28cdb939563a38f9a2d105df6e8497f`) for the
  upgrade path.

## Required profile

- Native macOS arm64, macOS >= 14, native arm64 `python3` >= 3.11 as the first
  `python3` in the calling `PATH` (Rosetta and Intel are unsupported).
- Network access for the authorized real fresh CHOL acquisition and annotation
  first-fetch check; plain local reuse and no-op require neither network nor DTT.

## Steps

1. Verify the candidate archive:
   `shasum -a 256 --check --strict SOP-GDC-001-v1.2.0.tar.gz.sha256`; extract it;
   `shasum -a 256 --check SHA256SUMS` inside the bundle root; inspect
   `RELEASE_MANIFEST.json` (`sop_version` 1.2.0, `engine/SOP_GDC_001_v1.2.0.py`,
   both platform DTT identities, GENCODE v36 60,660 rows, minimum Python 3.11).
2. Install into an **isolated** HOME (never the everyday installation), e.g.
   `HOME=$HOME/SOP_GDC_Validation/stage-c-v1.2.0/home ./SOP-GDC-001 --install`
   from the extracted bundle root; then from that HOME confirm
   `SOP-GDC-001 --version` = `SOP-GDC-001 1.2.0` and `SOP-GDC-001 --doctor` PASS.
3. Optional upgrade path in a second isolated HOME: install the Formal v1.1.0
   archive, then run the v1.2.0 bundle root `./SOP-GDC-001 --upgrade`; confirm
   `1.1.0 -> 1.2.0`, v1.1.0 retained, `--version` 1.2.0, `--doctor` PASS, and
   `--rollback` returns to 1.1.0.
4. Run installed TCGA-CHOL / All samples / All in an empty isolated Home.
   Record actual release/timing/counts/core identity; after COMPLETE verify
   its `SUCCESS`/`artifact_inventory.tsv` binding with
   `python3 validation/stage-c-v1.2.0/audit_stage_c_context.py --root <tree>
   --project TCGA-CHOL --mode fresh`.
5. From that HOME run `SOP-GDC-001 TCGA-CHOL`; confirm CORE_REUSE
   ("Accepted COMPLETE result found.", "Mode: local derived selection"),
   no subtype menu (non-BRCA), choose a non-default pair (for example
   `All tumors` + `protein_coding`), confirm `Proceed`, and verify
   `Expression downloads this run: 0`.
   Then audit with
   `--mode derived --scope "All tumors" --gene-type protein_coding
   --before-canonical-raw <sha> --before-canonical-display <sha>`.
   Re-run the identical request and confirm the already-available no-op leaves
   manifest/SUCCESS/artifact bytes unchanged (`--expect-unchanged`).
6. Focused subtype parser/classifier coverage natively:
   `python3 tests/test_stage_b_subtype.py` (11 tests at the final source) and
   `python3 tests/test_stage_b_reuse.py` (13 tests).
7. With network access, perform a real pinned annotation fetch/hash/parse check
   without publishing the workbook:
   ```bash
   python3 - <<'PY'
   import importlib.util, sys, tempfile
   from pathlib import Path
   spec = importlib.util.spec_from_file_location("sop", "SOP_GDC_001_v1.2.0.py")
   sop = importlib.util.module_from_spec(spec); sys.modules["sop"] = sop; spec.loader.exec_module(sop)
   with tempfile.TemporaryDirectory() as directory:
       artifact, archive_sha = sop.acquire_subtype_evidence(Path(directory))
       assert sop.sha256_file(artifact) == sop.SUBTYPE_EVIDENCE["artifact_sha256"]
       records = sop.read_subtype_workbook(artifact)
   print("inner_sha256", sop.SUBTYPE_EVIDENCE["artifact_sha256"], "records", len(records), "archive_sha256", archive_sha)
   PY
   ```
   Confirm the inner SHA-256 equals
   `a14aafe4acc0700d4d0a40032904380988ba266b3d226ee8e8540df0cc8d623f`, the record
   count is 1198, and no XLSX is written outside the temporary directory.
8. Verify affected user-path wording on macOS: menus, researcher-facing `All`,
   the reuse-mode messages, generated Run README (seven sections, Methods <= 3
   sentences), and the management commands (`--status`, `--rollback`,
   `--uninstall` in the isolated HOME).
9. Record evidence under `validation/stage-c-v1.2.0/macos/` on
   `work/v1.2.0-stage-c`, commit, non-force push, and post the macOS results to
   Issue #7. Do not copy or download the full BRCA project to macOS.
