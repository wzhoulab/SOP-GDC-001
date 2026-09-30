#!/usr/bin/env python3
"""Stage C WSL continuation driver (BRCA reconstruction follow-up).

Runs the owner-authorized Stage C continuation steps through the installed
product in the dedicated isolated validation HOME and records each step's
terminal output.  Hard invariants stop the sequence on the first unexpected
result; deep verification stays with the dedicated audit scripts.

Steps (after the Formal v1.1.0 reconstruction has completed):
  1. verify the reconstruction and write the pre-upgrade baseline
  2. verify + extract the final Stage C v1.2.0 candidate, upgrade, verify
     identity, and prove the accepted tree is byte-identical to the baseline
  3. CORE_REUSE compatibility run on the default selection (no publication,
     tree unchanged)
  4. real derived pair publication (All tumors + lncRNA), prior artifacts and
     canonical bytes unchanged
  5. identical repeat -> byte-identical no-op
  6. PAM50 additional gene type (Primary + lncRNA) -> local assignment reuse
  7. PAM50 existing gene type (Primary + protein_coding) -> no-op
  8. Clinical receptor first publication (Primary + protein_coding)
  9. Clinical receptor additional gene type (Primary + lncRNA) -> local reuse
 10. Clinical receptor exact repeat -> no-op
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
VALIDATION = Path("/home/yangeforever/SOP_GDC_Validation/stage-c-v1.2.0")
BRCA = VALIDATION / "brca"
HOME = BRCA / "home"
LOGS = BRCA / "logs"
TREE = HOME / "Lab_Project/Public_GDC/TCGA_BRCA"
COMMAND = HOME / ".local/bin/SOP-GDC-001"
CANDIDATE = Path("/tmp/opencode/stageC-candidate-final2/SOP-GDC-001-v1.2.0.tar.gz")
CANDIDATE_SHA256 = "df316ec779627cadb8baa9bbc28f5efa7d1e72a039c514fa7e44efbc428a0230"
CANONICAL_RAW = "03_expression/TCGA_BRCA_all_samples_all_genes_unstranded_raw_counts.tsv"
CANONICAL_DISPLAY = "03_expression/TCGA_BRCA_all_samples_all_genes_log2_fpkm_uq_plus_1.tsv"
PAM50_SHA = "a14aafe4acc0700d4d0a40032904380988ba266b3d226ee8e8540df0cc8d623f"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def tree_digest(root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): sha256_file(path) for path in sorted(root.rglob("*")) if path.is_file()}


def expression_artifacts(root: Path) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): sha256_file(path) for path in sorted((root / "03_expression").rglob("*")) if path.is_file()}


def run_product(inputs: list[str], log_name: str) -> tuple[int, str]:
    environment = dict(os.environ, HOME=str(HOME))
    completed = subprocess.run(
        [str(COMMAND), "TCGA-BRCA"],
        input="\n".join(inputs) + "\n", text=True, capture_output=True, cwd=str(HOME), env=environment, timeout=14400,
    )
    output = completed.stdout + completed.stderr
    (LOGS / log_name).write_text(output, encoding="utf-8")
    return completed.returncode, output


def require(condition: bool, message: str) -> None:
    if not condition:
        print(f"DRIVER FAIL: {message}")
        raise SystemExit(1)
    print(f"  ok: {message}")


def load_baseline(path: Path) -> dict[str, str]:
    baseline = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) == 3:
            baseline[parts[0]] = parts[2]
    return baseline


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-at", type=int, default=3)
    parser.add_argument("--stop-after", type=int, default=10)
    args = parser.parse_args(argv)
    baseline_path = BRCA / "audit/pre-upgrade-baseline.tsv"
    baseline = load_baseline(baseline_path) if baseline_path.is_file() else {}
    run_steps = set(range(args.start_at, args.stop_after + 1))
    snapshot: dict[str, str] = {}

    if 1 in run_steps:
        print("== step 1: verify reconstruction and write baseline ==")
        result = subprocess.run([sys.executable, str(SCRIPTS / "verify_brca_reconstruction.py"), "--root", str(TREE), "--engine", str(BRCA / "tree-v1.1.0/SOP-GDC-001-v1.1.0/engine/SOP_GDC_001_v1.1.0.py"), "--json", str(BRCA / "audit/reconstruction-verify.json"), "--out", str(BRCA / "audit/reconstruction-identity.txt")], capture_output=True, text=True)
        print(result.stdout)
        require(result.returncode == 0, "Formal v1.1.0 reconstruction verification passed")
        result = subprocess.run([sys.executable, str(SCRIPTS / "baseline_tree.py"), "--root", str(TREE), "--out", str(baseline_path)], capture_output=True, text=True)
        print(result.stdout)
        require(result.returncode == 0, "pre-upgrade baseline written")
        baseline = load_baseline(baseline_path)

    if 2 in run_steps:
        print("== step 2: final candidate verify + upgrade + byte-identity ==")
        require(sha256_file(CANDIDATE) == CANDIDATE_SHA256, "final Stage C candidate archive digest matches df316ec7...")
        candidate_parent = BRCA / "tree-v1.2.0-final2"
        candidate_tree = candidate_parent / "SOP-GDC-001-v1.2.0"
        if not candidate_tree.is_dir():
            candidate_parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["tar", "-xzf", str(CANDIDATE), "-C", str(candidate_parent)], check=True)
        subprocess.run(["sha256sum", "-c", "--strict", "SHA256SUMS"], cwd=str(candidate_tree), check=True, capture_output=True)
        completed = subprocess.run(["./SOP-GDC-001", "--upgrade"], cwd=str(candidate_tree), env=dict(os.environ, HOME=str(HOME)), capture_output=True, text=True, timeout=1800)
        (LOGS / "upgrade-v1.2.0-final.log").write_text(completed.stdout + completed.stderr, encoding="utf-8")
        require(completed.returncode == 0, "supported lifecycle upgrade completed")
        print((LOGS / "upgrade-v1.2.0-final.log").read_text(encoding="utf-8").strip())
        version = subprocess.run([str(COMMAND), "--version"], cwd=str(HOME), env=dict(os.environ, HOME=str(HOME)), capture_output=True, text=True)
        require(version.stdout.strip() == "SOP-GDC-001 1.2.0", "installed --version is 1.2.0")
        doctor = subprocess.run([str(COMMAND), "--doctor"], cwd=str(HOME), env=dict(os.environ, HOME=str(HOME)), capture_output=True, text=True)
        require("DOCTOR: PASS" in doctor.stdout, "installed --doctor PASS")
        install_manifest = json.loads((HOME / ".local/share/SOP-GDC-001/INSTALL_MANIFEST.json").read_text(encoding="utf-8"))
        require(install_manifest.get("active_release") == "1.2.0" and "1.1.0" in (install_manifest.get("previous_releases") or []), "Formal v1.1.0 retained for rollback")
        require(tree_digest(TREE) == baseline, "accepted BRCA tree byte-identical to the pre-upgrade baseline")
        snapshot = tree_digest(TREE)

    if 3 in run_steps:
        print("== step 3: CORE_REUSE compatibility run (default selection) ==")
        before = snapshot or tree_digest(TREE)
        code, output = run_product(["1", "1", "1", "P"], "TCGA-BRCA-reuse-compatibility-final.log")
        require(code == 0, "compatibility run exited 0")
        require("Accepted COMPLETE result found." in output, "CORE_REUSE entry message present")
        require("matches the accepted canonical pair" in output, "default selection reported as already available")
        require("Expression downloads this run: 0" in output, "expression downloads 0")
        require(tree_digest(TREE) == before, "tree byte-identical after the compatibility run")
        require(sha256_file(TREE / CANONICAL_RAW) == baseline[CANONICAL_RAW], "canonical raw unchanged")

    if 4 in run_steps:
        print("== step 4: real derived pair publication (All samples + lncRNA) ==")
        prior = expression_artifacts(TREE)
        code, output = run_product(["1", "3", "1", "P"], "TCGA-BRCA-derived-pair-all-samples-lncrna-final.log")
        require(code == 0, "derived publication exited 0")
        require("Expression downloads this run: 0; published annotation artifacts acquired: 0." in output, "zero downloads and zero annotation artifacts")
        derived = [TREE / "03_expression/TCGA_BRCA_all_samples_lncRNA_unstranded_raw_counts.tsv", TREE / "03_expression/TCGA_BRCA_all_samples_lncRNA_log2_fpkm_uq_plus_1.tsv"]
        require(all(path.is_file() for path in derived), "derived raw/display pair published")
        require(sha256_file(TREE / CANONICAL_RAW) == baseline[CANONICAL_RAW] and sha256_file(TREE / CANONICAL_DISPLAY) == baseline[CANONICAL_DISPLAY], "canonical bytes unchanged")
        after_prior = {key: value for key, value in expression_artifacts(TREE).items() if key in prior}
        require(after_prior == prior, "previously accepted expression artifacts preserved byte-identically")
        manifest = json.loads((TREE / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        require(manifest.get("canonical_core_run_id") is not None and manifest["canonical_raw_sha256"] == baseline[CANONICAL_RAW], "canonical_core identity preserved")
        require(not list(TREE.rglob("*.xlsx")), "no XLSX published")

    if 5 in run_steps:
        print("== step 5: derived pair exact repeat -> no-op ==")
        before = {"manifest": sha256_file(TREE / "08_manifest/run_manifest.json"), "success": sha256_file(TREE / "SUCCESS"), "inventory": sha256_file(TREE / "08_manifest/artifact_inventory.tsv")}
        code, output = run_product(["1", "3", "1", "P"], "TCGA-BRCA-derived-pair-all-samples-lncrna-noop-final.log")
        require(code == 0, "no-op run exited 0")
        require("already available byte-identically" in output, "already-available no-op reported")
        after = {"manifest": sha256_file(TREE / "08_manifest/run_manifest.json"), "success": sha256_file(TREE / "SUCCESS"), "inventory": sha256_file(TREE / "08_manifest/artifact_inventory.tsv")}
        require(before == after, "manifest/inventory/SUCCESS unchanged by the no-op")
        require(sha256_file(TREE / CANONICAL_RAW) == baseline[CANONICAL_RAW], "canonical raw unchanged by the no-op")

    if 6 in run_steps:
        print("== step 6: PAM50 additional gene type (Primary + lncRNA) -> local reuse ==")
        assignment = TREE / "08_manifest/subtype_assignments_pam50.tsv"
        assignment_before = sha256_file(assignment)
        code, output = run_product(["3", "3", "3", "P"], "TCGA-BRCA-pam50-lncrna-final.log")
        require(code == 0, "PAM50 lncRNA publication exited 0")
        require("Expression downloads this run: 0; published annotation artifacts acquired: 0." in output, "accepted PAM50 assignment authority reused without refetch")
        require(sha256_file(assignment) == assignment_before, "accepted PAM50 assignment record reused byte-identically")
        require((TREE / "03_expression/pam50/TCGA_BRCA_pam50_luminal_a_lncRNA_unstranded_raw_counts.tsv").is_file(), "PAM50 lncRNA class matrices published")
        require((TREE / "03_expression/pam50/TCGA_BRCA_pam50_luminal_a_protein_coding_unstranded_raw_counts.tsv").is_file(), "earlier PAM50 gene type retained")
        require(not list(TREE.rglob("*.xlsx")), "no XLSX published")
        require(sha256_file(TREE / CANONICAL_RAW) == baseline[CANONICAL_RAW], "canonical raw unchanged")

    if 7 in run_steps:
        print("== step 7: PAM50 existing gene type (Primary + protein_coding) -> no-op ==")
        before = {"manifest": sha256_file(TREE / "08_manifest/run_manifest.json"), "success": sha256_file(TREE / "SUCCESS"), "assignment": sha256_file(TREE / "08_manifest/subtype_assignments_pam50.tsv")}
        code, output = run_product(["3", "2", "3", "P"], "TCGA-BRCA-pam50-protein-coding-noop-final.log")
        require(code == 0 and "already available byte-identically" in output, "PAM50 protein_coding exact repeat is a no-op")
        after = {"manifest": sha256_file(TREE / "08_manifest/run_manifest.json"), "success": sha256_file(TREE / "SUCCESS"), "assignment": sha256_file(TREE / "08_manifest/subtype_assignments_pam50.tsv")}
        require(before == after, "PAM50 no-op left the authority unchanged")

    if 8 in run_steps:
        print("== step 8: Clinical receptor first publication (Primary + protein_coding) ==")
        code, output = run_product(["3", "2", "2", "P"], "TCGA-BRCA-clinical-protein-coding-final.log")
        require(code == 0, "Clinical publication exited 0")
        require("Expression downloads this run: 0; published annotation artifacts acquired: 1." in output, "annotation-only first fetch with zero expression downloads")
        assignment = TREE / "08_manifest/subtype_assignments_clinical_receptor.tsv"
        require(assignment.is_file(), "subtype_assignments_clinical_receptor.tsv published")
        manifest = json.loads((TREE / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        evidence = manifest.get("subtype_evidence", {}).get("clinical_receptor", {})
        require(evidence.get("artifact_sha256") == PAM50_SHA, "manifest subtype_evidence carries the pinned artifact hash")
        require(not list(TREE.rglob("*.xlsx")), "no XLSX published")
        require(sha256_file(TREE / CANONICAL_RAW) == baseline[CANONICAL_RAW], "canonical raw unchanged")

    if 9 in run_steps:
        print("== step 9: Clinical additional gene type (Primary + lncRNA) -> local reuse ==")
        assignment = TREE / "08_manifest/subtype_assignments_clinical_receptor.tsv"
        assignment_before = sha256_file(assignment)
        code, output = run_product(["3", "3", "2", "P"], "TCGA-BRCA-clinical-lncrna-final.log")
        require(code == 0, "Clinical lncRNA publication exited 0")
        require("Expression downloads this run: 0; published annotation artifacts acquired: 0." in output, "accepted Clinical assignment authority reused without refetch")
        require(sha256_file(assignment) == assignment_before, "accepted Clinical assignment record reused byte-identically")
        require((TREE / "03_expression/clinical_receptor/TCGA_BRCA_clinical_receptor_tnbc_lncRNA_unstranded_raw_counts.tsv").is_file(), "Clinical lncRNA class matrices published")

    if 10 in run_steps:
        print("== step 10: Clinical exact repeat -> no-op ==")
        before = {"manifest": sha256_file(TREE / "08_manifest/run_manifest.json"), "success": sha256_file(TREE / "SUCCESS"), "assignment": sha256_file(TREE / "08_manifest/subtype_assignments_clinical_receptor.tsv")}
        code, output = run_product(["3", "2", "2", "P"], "TCGA-BRCA-clinical-noop-final.log")
        require(code == 0 and "already available byte-identically" in output, "Clinical exact repeat is a no-op")
        after = {"manifest": sha256_file(TREE / "08_manifest/run_manifest.json"), "success": sha256_file(TREE / "SUCCESS"), "assignment": sha256_file(TREE / "08_manifest/subtype_assignments_clinical_receptor.tsv")}
        require(before == after, "Clinical no-op left the authority unchanged")

    state_path = BRCA / "audit/driver-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.is_file() else {}
    state["last_step"] = args.stop_after
    state_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("DRIVER: all requested steps completed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
