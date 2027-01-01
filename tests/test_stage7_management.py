import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


sop = load_module("sop_gdc_001_v1_2_2_management", ROOT / "SOP_GDC_001_v1.2.2.py")
doctor = load_module("sop_gdc_001_doctor", ROOT / "python" / "doctor.py")
maintenance = load_module("sop_gdc_001_maintenance", ROOT / "python" / "maintenance.py")


class Stage7ManagementTests(unittest.TestCase):
    def write_record(self, home, *, run_id="run-1", project="TCGA-CHOL", state="FAILED", observed="2026-08-30T10:00:00Z", fingerprint=None, **extra):
        path = home / "Lab_Project" / "Public_GDC" / "_run_records" / f"{project}_{run_id}_{state}" / "run_record.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "sop_name": sop.PRODUCT_NAME,
            "sop_version": sop.VERSION,
            "project_id": project,
            "run_id": run_id,
            "state": state,
            "error_code": "transfer_error",
            "message": "controlled test failure",
            "started_at_utc": "2026-08-30T09:59:00Z",
            "ended_at_utc": observed,
            "failure_observed_at_utc": observed,
            "failure_stage": "transfer",
            "request_scope": "Primary",
            "request_gene_type": "protein_coding",
            "request_fingerprint": fingerprint or sop.request_fingerprint(project, "Primary", "protein_coding"),
            "evidence_refs": ["resume_plan.json"],
            "candidate_or_staging_ref": "",
            "resume_eligibility": "YES",
        }
        record.update(extra)
        path.write_text(json.dumps(record, sort_keys=True) + "\n", encoding="utf-8")
        return path

    def write_result_manifest(self, home, *, project="TCGA-CHOL", status="COMPLETE", completed="2026-08-30T11:00:00Z", fingerprint=None):
        path = home / "Lab_Project" / "Public_GDC" / f"TCGA_{project.removeprefix('TCGA-')}" / "08_manifest" / "run_manifest.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "sop_name": sop.PRODUCT_NAME,
            "sop_version": sop.VERSION,
            "project_id": project,
            "run_id": "complete-1",
            "status": status,
            "request_fingerprint": fingerprint or sop.request_fingerprint(project, "Primary", "protein_coding"),
            "completed_at_utc": completed,
            "sample_scope": "Primary",
            "gene_type": "protein_coding",
        }, sort_keys=True) + "\n", encoding="utf-8")
        return path

    def test_home_only_gate_is_one_pre_dispatch_check(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            outside = Path(directory) / "outside"
            home.mkdir()
            outside.mkdir()
            before = sorted(path.relative_to(home).as_posix() for path in home.rglob("*"))
            with patch.dict(os.environ, {"HOME": str(home)}), patch.object(Path, "cwd", return_value=outside), \
                    patch.object(sop, "list_current_tcga_projects", side_effect=AssertionError("network")), \
                    patch.object(sop, "run_doctor_command", side_effect=AssertionError("doctor")), \
                    patch.object(sop, "run_maintenance_command", side_effect=AssertionError("maintain")):
                for args in (("--version",), ("--help",), ("--list",), ("--doctor",), ("--maintain",)):
                    stderr = io.StringIO()
                    with contextlib.redirect_stderr(stderr):
                        self.assertEqual(sop.main(list(args)), 2)
                    self.assertIn("cd ~", stderr.getvalue())
            after = sorted(path.relative_to(home).as_posix() for path in home.rglob("*"))
            self.assertEqual(before, after)

    def test_home_only_gate_accepts_resolved_symlink_home(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real_home = root / "real-home"
            home_link = root / "home-link"
            real_home.mkdir()
            home_link.symlink_to(real_home, target_is_directory=True)
            with patch.dict(os.environ, {"HOME": str(home_link)}), patch.object(Path, "cwd", return_value=real_home):
                self.assertEqual(sop.main(["--version"]), 0)

    def test_failure_handoff_is_minimal_and_immutable(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            error = sop.ReviewError("controlled transfer interruption", error_code="transfer_interrupted")
            context = {
                "failure_stage": "transfer",
                "request_scope": "Primary",
                "request_gene_type": "protein_coding",
                "request_fingerprint": sop.request_fingerprint("TCGA-CHOL", "Primary", "protein_coding"),
                "evidence_refs": ["resume_plan.json", "resume_fingerprint.json"],
                "candidate_or_staging_ref": ".SOP-GDC-001_TCGA_CHOL_run.staging",
                "resume_eligibility": "YES",
            }
            with patch.object(sop, "utc_now", side_effect=["2026-08-30T10:00:00Z", "2026-08-30T10:00:01Z"]):
                sop.write_failure_record(home, "TCGA-CHOL", "run-1", error, "2026-08-30T09:59:00Z", None, context)
            path = next((home / "Lab_Project" / "Public_GDC" / "_run_records").rglob("run_record.json"))
            first = path.read_bytes()
            record = json.loads(first)
            self.assertEqual(record["failure_stage"], "transfer")
            self.assertEqual(record["resume_eligibility"], "YES")
            self.assertNotIn("selected_sample_count", record)
            self.assertNotIn("selected_file_count", record)
            with patch.object(sop, "utc_now", return_value="2026-08-30T10:00:09Z"):
                sop.write_failure_record(home, "TCGA-CHOL", "run-1", sop.ReviewError("different", error_code="other"), "2026-08-30T09:59:00Z", None, context)
            self.assertEqual(path.read_bytes(), first)

    def test_doctor_reports_the_observed_kernel_and_reserves_rosetta_for_macos(self):
        record = dict(status="PASS", platform_key="wsl2-x86_64", manifest_format=2, dtts={},
                      facts=dict(system="Linux", kernel_release="WSL2", machine="x86_64"),
                      home_mode_bits="0755", release_mode_bits="0755", license_presence=True)
        lines = "\n".join(doctor._diagnostic_lines(record))
        self.assertIn("Linux kernel: WSL2", lines)
        self.assertNotRegex(lines, "Darwin|arm64|Rosetta")
        record.update(platform_key="macos-arm64", macos_product_version="15", macos_build_version="fixture",
                      facts=dict(system="Darwin", kernel_release="24", machine="arm64", proc_translated=False))
        lines = "\n".join(doctor._diagnostic_lines(record))
        self.assertIn("Darwin kernel: 24", lines)
        self.assertIn("Rosetta state: False", lines)

    def test_doctor_no_failure_is_pass_without_report(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(doctor.run(home, sop), 0)
            self.assertIn("DOCTOR: PASS", stdout.getvalue())
            self.assertEqual(list(home.glob(f"SOP-GDC-001-v{sop.VERSION}-doctor-report-*.md")), [])

    def test_doctor_reports_latest_failure_and_preserved_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            self.write_record(home, run_id="old", observed="2026-08-30T10:00:00Z")
            latest = self.write_record(home, run_id="latest", observed="2026-08-30T11:00:00Z", failure_stage="validation")
            staging = home / "Lab_Project" / "Public_GDC" / ".SOP-GDC-001_TCGA_CHOL_latest.staging"
            staging.mkdir(parents=True)
            (staging / "resume_plan.json").write_text("{}\n", encoding="utf-8")
            record = json.loads(latest.read_text(encoding="utf-8"))
            record["candidate_or_staging_ref"] = staging.name
            latest.write_text(json.dumps(record) + "\n", encoding="utf-8")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(doctor.run(home, sop), 0)
            reports = list(home.glob(f"SOP-GDC-001-v{sop.VERSION}-doctor-report-*.md"))
            self.assertEqual(len(reports), 1)
            report = reports[0].read_text(encoding="utf-8")
            self.assertIn("latest", report)
            self.assertIn("Last completed stage: expression transfer", report)
            self.assertIn("resume_plan.json", report)

    def test_doctor_dynamic_supersede_requires_same_request_fingerprint(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            fingerprint = sop.request_fingerprint("TCGA-CHOL", "Primary", "protein_coding")
            self.write_record(home, fingerprint=fingerprint)
            self.write_result_manifest(home, fingerprint=fingerprint)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(doctor.run(home, sop), 0)
            self.assertIn("DOCTOR: PASS", stdout.getvalue())
            self.assertEqual(list(home.glob(f"SOP-GDC-001-v{sop.VERSION}-doctor-report-*.md")), [])

        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            self.write_record(home, fingerprint=sop.request_fingerprint("TCGA-CHOL", "Primary", "protein_coding"))
            self.write_result_manifest(home, fingerprint=sop.request_fingerprint("TCGA-CHOL", "Normal", "protein_coding"))
            self.assertEqual(doctor.run(home, sop), 0)
            self.assertEqual(len(list(home.glob(f"SOP-GDC-001-v{sop.VERSION}-doctor-report-*.md"))), 1)

    def test_doctor_reports_published_partial_as_incomplete_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            self.write_result_manifest(home, status="PARTIAL", completed="2026-08-30T11:00:00Z")
            self.assertEqual(doctor.run(home, sop), 0)
            report = next(home.glob(f"SOP-GDC-001-v{sop.VERSION}-doctor-report-*.md")).read_text(encoding="utf-8")
            self.assertIn("published PARTIAL delivery", report)
            self.assertIn("PARTIAL_REPAIR", report)
            self.assertIn("Failed stage: transfer", report)
            self.assertIn("Last completed stage: publication", report)

    def test_doctor_ignores_formal_legacy_result_and_fails_closed_on_bad_record(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            legacy = home / "Lab_Project" / "Public_GDC" / "TCGA_LAML" / "08_manifest"
            legacy.mkdir(parents=True)
            (legacy / "run_manifest.json").write_text(json.dumps({"sop_version": "0.1.0", "status": "SUCCESS"}), encoding="utf-8")
            self.assertEqual(doctor.run(home, sop), 0)
            bad = home / "Lab_Project" / "Public_GDC" / "_run_records" / "bad" / "run_record.json"
            bad.parent.mkdir(parents=True)
            bad.write_text("not json\n", encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(doctor.run(home, sop), 1)
            self.assertIn("DIAGNOSIS_INCOMPLETE", stderr.getvalue())

    def fake_client(self):
        release = {"major": 47, "minor": 1, "release_date": "2026-08-30"}
        status = {"data": {"data_release_version": release, "status": "OK", "tag": "tag", "commit": "commit"}}
        case = {"case_id": "case-1", "submitter_id": "CASE-1", "project": {"project_id": "TCGA-CHOL"}, "samples": []}

        class Client:
            def status(self):
                return status, {"path": "status"}

            def notifications(self):
                return {"data": {"notifications": []}}, {"path": "notifications"}

            def project(self, project_id):
                return {"data": {"project_id": project_id, "program": {"name": "TCGA"}, "released": True, "state": "released"}}, {"path": "projects"}

            def collection(self, endpoint, filters, fields, **kwargs):
                return ([case] if endpoint == "cases" else []), [{"path": endpoint}]

        return Client()

    def test_maintenance_report_is_read_only_and_candidate_classification_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            before = sorted(home.rglob("*"))
            baseline = {"manifest": "PASS", "core": "PASS", "dtt": "PASS", "gencode": "PASS", "python": "3.11", "bash": "GNU bash", "details": [], "dtt_version": "2.3", "dtt_sha256": "1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96"}
            official = {"status": "PASS", "url": maintenance.DTT_OFFICIAL_PAGE}
            with patch.object(maintenance, "_baseline", return_value=baseline), patch.object(maintenance, "_official_dtt_check", return_value=official):
                self.assertEqual(maintenance.run(home, sop, client=self.fake_client()), 0)
            reports = list(home.glob(f"SOP-GDC-001-v{sop.VERSION}-maintenance-report-*.md"))
            self.assertEqual(len(reports), 1)
            report = reports[0].read_text(encoding="utf-8")
            self.assertIn("NO_REVISION_NEEDED", report)
            self.assertIn("Metadata compatibility probe", report)
            self.assertEqual([path for path in home.rglob("*") if path != reports[0]], [])
            candidate = home / "candidate"
            candidate.write_text("#!/bin/sh\nprintf '2.4\\n'\n", encoding="utf-8")
            candidate.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            result = maintenance.validate_dtt_candidate(candidate, sop)
            self.assertEqual(result["status"], "VALID_NEWER")
            self.assertEqual(result["sha256"], hashlib.sha256(candidate.read_bytes()).hexdigest())

    def test_atomic_publication_rejects_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "record.md"
            sop.publish_text_no_replace(path, "first\n")
            with self.assertRaises(FileExistsError):
                sop.publish_text_no_replace(path, "second\n")
            self.assertEqual(path.read_text(encoding="utf-8"), "first\n")

    def test_keyboard_interrupt_after_request_creation_writes_failure_handoff(self):
        class InterruptedClient:
            def status(self):
                raise KeyboardInterrupt

        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            root = sop.output_root(home, "TCGA-CHOL")
            with patch.object(Path, "home", return_value=home):
                self.assertEqual(sop.execute_initial("TCGA-CHOL", sop.LocalDispatch("NEW", root), lambda: "", InterruptedClient(), root, "2026-08-30T12:00:00Z", "interrupt-1"), 3)
            records = list((home / "Lab_Project" / "Public_GDC" / "_run_records").rglob("run_record.json"))
            self.assertEqual(len(records), 1)
            self.assertEqual(json.loads(records[0].read_text(encoding="utf-8"))["error_code"], "keyboard_interrupt")

    def test_maintenance_contract_drift_is_revision_required_with_exit_zero(self):
        class DriftClient:
            def status(self):
                return {"data": {"data_release_version": {"major": 47, "minor": 1, "release_date": "2026-08-30"}, "status": "OK", "tag": "tag", "commit": "commit"}}, {}

            def notifications(self):
                return {"data": {"notifications": []}}, {}

            def project(self, project_id):
                return {"data": {"project_id": project_id, "program": {"name": "OTHER"}, "released": True, "state": "released"}}, {}

        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            baseline = {"manifest": "PASS", "core": "PASS", "dtt": "PASS", "gencode": "PASS", "python": "3.11", "bash": "GNU bash", "details": [], "dtt_version": "2.3", "dtt_sha256": "frozen"}
            with patch.object(maintenance, "_baseline", return_value=baseline), patch.object(maintenance, "_official_dtt_check", return_value={"status": "PASS", "url": maintenance.DTT_OFFICIAL_PAGE}):
                self.assertEqual(maintenance.run(home, sop, client=DriftClient()), 0)
            report = next(home.glob(f"SOP-GDC-001-v{sop.VERSION}-maintenance-report-*.md")).read_text(encoding="utf-8")
            self.assertIn("REVISION_REQUIRED", report)
            self.assertIn("released TCGA project", report)

    def test_candidate_archive_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "candidate.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("../gdc-client", "bad")
            with self.assertRaises(RuntimeError):
                maintenance._safe_extract_candidate(archive, root / "extracted")


if __name__ == "__main__":
    unittest.main()
