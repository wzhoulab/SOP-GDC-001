"""Stage B v1.2.x accepted-core reuse lifecycle tests.

Covers dispatch, local publication, cumulative preservation, byte-identical
no-op behavior, conflict/incomplete/unregistered refusal, baseline protection,
atomic rollback, and the zero-expression-reacquisition boundary.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import stage_b_fixtures as F  # noqa: E402

sop = F.sop


def refresh_authority(root: Path) -> None:
    """Recompute the fixture inventory and SUCCESS binding after a deliberate edit."""
    paths = sop.output_paths(root, "TCGA-BRCA")
    rows = sop.artifact_rows(root)
    sop.write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), rows)
    manifest = json.loads((root / "08_manifest" / "run_manifest.json").read_text(encoding="utf-8"))
    paths["success"].write_text(f"status={manifest['status']}\nrun_id={manifest['run_id']}\nartifact_inventory_sha256={sop.sha256_file(paths['inventory'])}\n", encoding="utf-8")


class ReuseLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.home = Path(self._temporary.name) / "home"
        self.root = sop.output_root(self.home, "TCGA-BRCA")

    def build(self, **kwargs):
        return F.write_accepted_tree(self.root, **kwargs)

    def run_reuse(self, inputs):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(Path, "home", return_value=self.home), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = sop.execute_run("TCGA-BRCA", input_fn=iter(inputs).__next__)
        return code, stdout.getvalue(), stderr.getvalue()

    # ---- dispatch -----------------------------------------------------
    def test_dispatch_outcomes(self):
        self.build(version="1.2.1")
        self.assertEqual(sop.classify_local_state(self.root.parent, "TCGA-BRCA").outcome, "CORE_REUSE")
        shutil.rmtree(self.root)
        self.build(version="1.2.0")
        self.assertEqual(sop.classify_local_state(self.root.parent, "TCGA-BRCA").outcome, "CORE_REUSE")
        shutil.rmtree(self.root)
        self.build(version="1.1.0")
        self.assertEqual(sop.classify_local_state(self.root.parent, "TCGA-BRCA").outcome, "CORE_REUSE")
        shutil.rmtree(self.root)
        self.build(version="1.0.0")
        self.assertEqual(sop.classify_local_state(self.root.parent, "TCGA-BRCA").outcome, "COMPLETE_REFUSE")
        shutil.rmtree(self.root)
        self.build(version="1.2.0", status="PARTIAL")
        self.assertEqual(sop.classify_local_state(self.root.parent, "TCGA-BRCA").outcome, "PARTIAL_REPAIR")
        shutil.rmtree(self.root)
        self.assertEqual(sop.classify_local_state(self.root.parent, "TCGA-BRCA").outcome, "NEW")

    def test_conflicting_accepted_authorities_refuse_before_reuse(self):
        self.build(version="1.2.1")
        paths = sop.output_paths(self.root, "TCGA-BRCA")
        success = paths["success"].read_text()
        for bad in (success.replace("COMPLETE", "PARTIAL"), success.replace("run_id=", "run_id=another-")):
            paths["success"].write_text(bad)
            self.assertEqual(self.run_reuse([])[0], 3)
            self.assertEqual(paths["success"].read_text(), bad)
        paths["success"].write_text(success)
        residual = self.root / "verified_sources" / "leftover"
        residual.parent.mkdir()
        residual.write_bytes(b"retained")
        refresh_authority(self.root)
        self.assertEqual(self.run_reuse([])[0], 3)
        self.assertEqual(residual.read_bytes(), b"retained")
        shutil.rmtree(residual.parent)
        rows = sop.read_tsv(paths["sample_disposition"])
        for field in ("sample_submitter_id", "selected_file_id", "case_id", "tissue_type"):
            col = rows[0].index(field)
            rows[1][col], rows[4][col] = rows[4][col], rows[1][col]
            sop.write_tsv(paths["sample_disposition"], rows[0], rows[1:])
            refresh_authority(self.root)
            before = sop.accepted_tree_identity(self.root)
            code, _, stderr = self.run_reuse(["Primary", "ALL", "1", "P"])
            self.assertEqual(code, 3, field)
            self.assertIn("UNSAFE_REFUSE", stderr)
            self.assertEqual(sop.accepted_tree_identity(self.root), before)
            rows[1][col], rows[4][col] = rows[4][col], rows[1][col]

    # ---- plain derived publication -----------------------------------
    def test_plain_derived_reuse_is_local_and_preserves_canonical(self):
        info = self.build(version="1.1.0")
        before = {name: sop.sha256_file(self.root / "03_expression" / name) for name in (
            "TCGA_BRCA_all_samples_all_genes_unstranded_raw_counts.tsv",
            "TCGA_BRCA_all_samples_all_genes_log2_fpkm_uq_plus_1.tsv",
        )}
        def forbidden(*args, **kwargs):
            raise AssertionError("reuse must not construct a client, resolve DTT, or open a URL")

        with patch.object(sop, "GDCClient", forbidden), patch.object(sop, "resolve_dtt", forbidden), patch.object(sop, "urlopen", forbidden):
            code, stdout, stderr = self.run_reuse(["Primary", "ALL", "1", "P"])
        self.assertEqual(code, 0, stderr)
        self.assertIn("Expression downloads this run: 0", stdout)
        self.assertIn("Accepted COMPLETE result found.", stdout)
        self.assertNotIn("Inherited repair", stdout)
        self.assertNotIn("Inherited repair", (self.root / "README.md").read_text())
        derived = sop.derived_pair_paths(self.root, "TCGA-BRCA", "Primary", "ALL")
        self.assertTrue(all(path.is_file() for path in derived))
        self.assertEqual(before, {name: sop.sha256_file(self.root / "03_expression" / name) for name in before})
        manifest = json.loads((self.root / "08_manifest" / "run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["canonical_core_run_id"], info["run_id"])
        self.assertEqual(manifest["canonical_raw_sha256"], before["TCGA_BRCA_all_samples_all_genes_unstranded_raw_counts.tsv"])
        self.assertEqual(manifest["canonical_display_sha256"], before["TCGA_BRCA_all_samples_all_genes_log2_fpkm_uq_plus_1.tsv"])
        self.assertEqual(manifest["derived_generation"]["expression_downloads"], 0)
        self.assertEqual(sorted(manifest["derived_artifacts"]), sorted(path.relative_to(self.root).as_posix() for path in derived))
        sop.verify_published(self.root, "TCGA-BRCA")

    def test_repair_evidence_can_survive_only_in_the_record(self):
        info = self.build(version="1.2.1")
        path = sop.output_paths(self.root, "TCGA-BRCA")["repair_record"]
        sop.json_dump(path, {"project_id": "TCGA-BRCA", "repair_run_id": info["run_id"],
                             "newly_successful_sample_ids": ["sample-1001-01A"]})
        before = sop.accepted_tree_identity(self.root)
        code, stdout, stderr = self.run_reuse(["1", "1", "1", "P"])
        self.assertEqual(code, 0, stderr)
        self.assertIn("TCGA-AA-1001-01A", stdout)
        self.assertIn("Pause", stdout)
        self.assertEqual(sop.accepted_tree_identity(self.root), before)
        sop.json_dump(path, {"project_id": "TCGA-BRCA", "newly_successful_sample_ids": 1})
        code, _, stderr = self.run_reuse([])
        self.assertEqual(code, 3)
        self.assertIn("repair_identity", stderr)
        self.assertEqual(sop.accepted_tree_identity(self.root), before)

    def test_v110_complete_tree_keeps_its_existing_derived_pair(self):
        self.build(version="1.1.0", scope="Primary", gene_type="ALL", derived=True)
        existing = sop.derived_pair_paths(self.root, "TCGA-BRCA", "Primary", "ALL")
        digests = [sop.sha256_file(path) for path in existing]
        with patch.object(sop, "GDCClient", side_effect=AssertionError("no client")), patch.object(sop, "urlopen", side_effect=AssertionError("no network")):
            code, stdout, _ = self.run_reuse(["Primary", "ALL", "1", "P"])
        self.assertEqual(code, 0)
        self.assertIn("already available byte-identically", stdout)
        self.assertEqual(digests, [sop.sha256_file(path) for path in existing])

    def test_repeat_identical_selection_is_a_noop(self):
        self.build(version="1.2.0")
        self.assertEqual(self.run_reuse(["Primary", "protein_coding", "1", "P"])[0], 0)
        manifest = self.root / "08_manifest" / "run_manifest.json"
        success = self.root / "SUCCESS"
        manifest_bytes, success_bytes = manifest.read_bytes(), success.read_bytes()
        code, stdout, _ = self.run_reuse(["Primary", "protein_coding", "1", "P"])
        self.assertEqual(code, 0)
        self.assertIn("already available byte-identically", stdout)
        self.assertEqual(manifest.read_bytes(), manifest_bytes)
        self.assertEqual(success.read_bytes(), success_bytes)

    def test_default_selection_reports_already_available(self):
        self.build(version="1.2.0")
        manifest = self.root / "08_manifest" / "run_manifest.json"
        before = manifest.read_bytes()
        code, stdout, _ = self.run_reuse(["All samples", "ALL", "1", "P"])
        self.assertEqual(code, 0)
        self.assertIn("matches the accepted canonical pair", stdout)
        self.assertEqual(manifest.read_bytes(), before)

    # ---- conflict / incomplete / unregistered ------------------------
    def test_conflicting_registered_artifact_is_refused(self):
        self.build(version="1.2.0", scope="Primary", gene_type="ALL", derived=True)
        target = sop.derived_pair_paths(self.root, "TCGA-BRCA", "Primary", "ALL")[0]
        lines = target.read_text(encoding="utf-8").splitlines()
        cells = lines[1].split("\t")
        cells[-1] = "999999"
        lines[1] = "\t".join(cells)
        target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        refresh_authority(self.root)
        code, _, stderr = self.run_reuse(["Primary", "ALL", "1", "P"])
        self.assertEqual(code, 3)
        self.assertIn("conflicting_derived_artifact", stderr)
        self.assertEqual(target.read_text(encoding="utf-8").splitlines()[1], "\t".join(cells))

    def test_incomplete_registered_selection_is_refused(self):
        self.build(version="1.2.0", scope="Primary", gene_type="ALL", derived=True)
        target = sop.derived_pair_paths(self.root, "TCGA-BRCA", "Primary", "ALL")[1]
        target.unlink()
        refresh_authority(self.root)
        code, _, stderr = self.run_reuse(["Primary", "ALL", "1", "P"])
        self.assertEqual(code, 3)
        self.assertIn("incomplete_existing_derived_selection", stderr)

    def test_unregistered_expression_artifact_is_refused(self):
        self.build(version="1.2.0")
        stray = self.root / "03_expression" / "TCGA_BRCA_stray_matrix.tsv"
        stray.write_text("gdc_gene_id\n", encoding="utf-8")
        refresh_authority(self.root)
        code, _, stderr = self.run_reuse(["Primary", "ALL", "1", "P"])
        self.assertEqual(code, 3)
        self.assertIn("unregistered_expression_artifact", stderr)

    # ---- baseline protection and rollback ----------------------------
    def candidate_generation(self, run_id: str) -> Path:
        candidate = self.root.parent / f".candidate-{run_id}"
        shutil.copytree(self.root, candidate)
        manifest_path = candidate / "08_manifest" / "run_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["run_id"] = run_id
        manifest["candidate_id"] = run_id
        manifest["canonical_core_run_id"] = manifest.get("canonical_core_run_id") or manifest["run_id"]
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        paths = sop.output_paths(candidate, "TCGA-BRCA")
        rows = sop.artifact_rows(candidate)
        sop.write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), rows)
        paths["success"].write_text(f"status=COMPLETE\nrun_id={run_id}\nartifact_inventory_sha256={sop.sha256_file(paths['inventory'])}\n", encoding="utf-8")
        return candidate

    def test_baseline_change_before_publication_is_refused(self):
        self.build(version="1.2.0")
        plan = sop.load_accepted_plan(self.root, "TCGA-BRCA")
        candidate = self.candidate_generation("candidate-run")
        (self.root / "SUCCESS").write_text("status=COMPLETE\nrun_id=someone-else\n", encoding="utf-8")
        with self.assertRaises(sop.ReviewError) as context:
            sop.promote_derived_generation(self.root, candidate, plan, "candidate-run")
        self.assertEqual(context.exception.error_code, "accepted_core_changed")
        self.assertTrue(candidate.is_dir())
        self.assertTrue(self.root.is_dir())

    def test_unreadable_accepted_records_stop_before_dispatch(self):
        self.build()
        paths = sop.output_paths(self.root, "TCGA-BRCA")
        marker = paths["success"].read_bytes()
        inventory = paths["inventory"].read_bytes()
        digest = sop.sha256_file

        def unreadable(path):
            if path == paths["canonical_display"]:
                raise PermissionError("read denied")
            return digest(path)

        for field in ("canonical_display", "success", "inventory"):
            with self.subTest(field=field), patch.object(sop, "GDCClient", side_effect=AssertionError("network")):
                if field != "canonical_display":
                    paths[field].write_bytes(b"\xff")
                if field == "inventory":
                    paths["success"].write_bytes(marker.split(b"artifact_inventory_sha256=")[0]
                                                 + b"artifact_inventory_sha256=" + digest(paths[field]).encode() + b"\n")
                before = paths["success"].read_bytes(), paths["inventory"].read_bytes()
                with patch.object(sop, "sha256_file", side_effect=unreadable if field == "canonical_display" else digest):
                    code, _, stderr = self.run_reuse([])
                self.assertEqual(code, 3)
                self.assertIn("UNSAFE_REFUSE", stderr)
                self.assertIn("Check file integrity and permissions", stderr)
                self.assertEqual((paths["success"].read_bytes(), paths["inventory"].read_bytes()), before)
                paths["success"].write_bytes(marker)
                paths["inventory"].write_bytes(inventory)
        sop.verify_published(self.root, "TCGA-BRCA")

    def test_unreadable_late_directory_prevents_replacement(self):
        self.build()
        plan = sop.load_accepted_plan(self.root, "TCGA-BRCA")
        candidate = self.candidate_generation("candidate-run")
        folder = self.root / "research"
        folder.mkdir()
        (folder / "note.txt").write_text("keep")
        iterdir = Path.iterdir

        def deny_directory(path):
            if path.name == "research":
                raise PermissionError("read denied")
            return iterdir(path)

        with patch.object(Path, "iterdir", new=deny_directory), self.assertRaises(sop.TechnicalError):
            sop.promote_derived_generation(self.root, candidate, plan, "candidate-run")
        self.assertEqual((folder / "note.txt").read_text(), "keep")
        self.assertEqual(sop.accepted_tree_identity(self.root), plan["baseline"])

    def test_late_unregistered_file_is_not_discarded(self):
        self.build()
        promote = sop.promote_derived_generation
        marker = (self.root / "SUCCESS").read_bytes()
        note = self.root / "research.txt"

        def late_file(*args):
            note.write_text("keep")
            return promote(*args)

        with patch.object(sop, "promote_derived_generation", side_effect=late_file):
            code, _, stderr = self.run_reuse(["Normal", "protein_coding", "P"])
        self.assertEqual(code, 1)
        self.assertIn("artifact_checksums", stderr)
        self.assertEqual(note.read_text(), "keep")
        self.assertEqual((self.root / "SUCCESS").read_bytes(), marker)

    def test_doctor_requires_the_actual_derived_request(self):
        from test_stage7_management import doctor

        self.build(scope="Primary", gene_type="protein_coding", derived=True)
        normal = ["Normal", "protein_coding", "P"]
        pam50 = ["Primary", "protein_coding", "3", "P"]

        def diagnosis():
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(doctor.run(self.home, sop), 0)
            return out.getvalue()

        with patch.object(sop, "derive_matrix", side_effect=PermissionError("denied")):
            code, _, stderr = self.run_reuse(normal)
        self.assertEqual(code, 1)
        self.assertIn("file_operation", stderr)
        self.assertIn("INCOMPLETE_DELIVERY_FOUND", diagnosis())
        self.assertEqual(self.run_reuse(normal)[0], 0)
        self.assertIn("DOCTOR: PASS", diagnosis())
        self.assertIn("inherited project selection", (self.root / "README.md").read_text())

        with patch.object(sop, "acquire_subtype_evidence", side_effect=sop.ReviewError("unavailable")):
            self.assertEqual(self.run_reuse(pam50)[0], 3)
        records = [json.loads(path.read_text()) for path in self.root.parent.glob("_run_records/*/run_record.json")]
        self.assertEqual(len(records), 2)
        for record in records:
            for ref in record["evidence_refs"]:
                self.assertTrue((self.root.parent / ref).exists(), ref)
        self.assertEqual(self.run_reuse(["Normal", "lncRNA", "P"])[0], 0)
        self.assertIn("INCOMPLETE_DELIVERY_FOUND", diagnosis())

    def test_publication_failure_rolls_back_the_accepted_tree(self):
        self.build(version="1.2.0")
        plan = sop.load_accepted_plan(self.root, "TCGA-BRCA")
        marker = self.root / "marker.txt"
        marker.write_text("accepted", encoding="utf-8")
        refresh_authority(self.root)
        plan = sop.load_accepted_plan(self.root, "TCGA-BRCA")
        candidate = self.candidate_generation("candidate-run")
        verify = sop.verify_published

        def fail_final_readback(root, project):
            if root == self.root:
                raise RuntimeError("injected publication failure")
            verify(root, project)

        with patch.object(sop, "verify_published", side_effect=fail_final_readback):
            with self.assertRaises(sop.TechnicalError) as context:
                sop.promote_derived_generation(self.root, candidate, plan, "candidate-run")
        self.assertEqual(context.exception.error_code, "derived_atomicity")
        self.assertTrue(self.root.is_dir())
        self.assertEqual(marker.read_text(encoding="utf-8"), "accepted")
        failed = self.root.parent / ".TCGA_BRCA.derived-candidate-failed-candidate-run"
        self.assertTrue(failed.is_dir())
        self.assertFalse((self.root.parent / ".TCGA_BRCA.derived-old-candidate-run").exists())

    # ---- cumulative preservation and no-fetch reuse -------------------
    def test_cumulative_artifacts_and_same_system_reuse_without_fetch(self):
        self.build(version="1.2.0")
        workbook = F.make_workbook(Path(self._temporary.name) / "wb.xlsx", F.workbook_records())
        patcher, _ = F.patch_evidence_hash(workbook)
        acquired = []
        with patcher, patch.object(sop, "acquire_subtype_evidence", side_effect=lambda workdir: (workbook, "fixture-archive")) as acquire:
            code, stdout, stderr = self.run_reuse(["All samples", "ALL", "3", "P"])
            self.assertEqual(code, 0, stderr)
            self.assertEqual(acquire.call_count, 1)
        pam50_assignment = sop.assignment_path(self.root, "pam50")
        pam50_digest = sop.sha256_file(pam50_assignment)
        pam50_matrices = {path.relative_to(self.root).as_posix(): sop.sha256_file(path) for path in sop.subtype_folder(self.root, "pam50").glob("*.tsv")}
        with patcher, patch.object(sop, "acquire_subtype_evidence", side_effect=AssertionError("must not refetch")):
            code, stdout, stderr = self.run_reuse(["Primary", "protein_coding", "1", "P"])
        self.assertEqual(code, 0, stderr)
        self.assertEqual(sop.sha256_file(pam50_assignment), pam50_digest)
        self.assertEqual({path.relative_to(self.root).as_posix(): sop.sha256_file(path) for path in sop.subtype_folder(self.root, "pam50").glob("*.tsv")}, pam50_matrices)
        manifest = json.loads((self.root / "08_manifest" / "run_manifest.json").read_text(encoding="utf-8"))
        self.assertIn("03_expression/pam50/TCGA_BRCA_pam50_unclassified_all_genes_unstranded_raw_counts.tsv", manifest["derived_artifacts"])
        self.assertIn("03_expression/TCGA_BRCA_primary_protein_coding_unstranded_raw_counts.tsv", manifest["derived_artifacts"])
        self.assertIn("pam50", manifest["subtype_evidence"])
        with patcher, patch.object(sop, "acquire_subtype_evidence", side_effect=AssertionError("must not refetch")):
            code, stdout, _ = self.run_reuse(["All samples", "ALL", "3", "P"])
        self.assertEqual(code, 0)
        self.assertIn("already available byte-identically", stdout)

    def test_first_subtype_fetch_is_annotation_only(self):
        self.build(version="1.2.0")
        workbook = F.make_workbook(Path(self._temporary.name) / "wb.xlsx", F.workbook_records())
        patcher, _ = F.patch_evidence_hash(workbook)
        with patcher, patch.object(sop, "GDCClient", side_effect=AssertionError("no GDC client")), patch.object(sop, "resolve_dtt", side_effect=AssertionError("no DTT")), patch.object(sop, "acquire_subtype_evidence", return_value=(workbook, "fixture-archive")):
            code, stdout, stderr = self.run_reuse(["All samples", "ALL", "2", "P"])
        self.assertEqual(code, 0, stderr)
        self.assertIn("annotation artifacts acquired: 1", stdout)
        self.assertEqual(list(self.root.rglob("*.xlsx")), [])
        manifest = json.loads((self.root / "08_manifest" / "run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["derived_generation"]["annotation_artifacts_acquired"], 1)
        self.assertEqual(manifest["subtype_evidence"]["clinical_receptor"]["artifact_sha256"], sop.sha256_file(workbook))

    def test_cancelled_reuse_leaves_the_tree_unchanged(self):
        self.build(version="1.2.0")
        before = sop.sha256_file(self.root / "SUCCESS")
        code, _, stderr = self.run_reuse(["Primary", "ALL", "1", "Q"])
        self.assertEqual(code, 3)
        self.assertIn("The accepted COMPLETE result remains unchanged", stderr)
        self.assertEqual(sop.sha256_file(self.root / "SUCCESS"), before)


if __name__ == "__main__":
    unittest.main()
