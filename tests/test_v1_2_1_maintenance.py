"""v1.2.1 maintenance tests.

Covers the four confirmed v1.2.0 product gaps corrected by Issue #9:

1. publication-critical ``KeyboardInterrupt`` recovery preserves the accepted
   generation at the formal project path;
2. per-project publication serialization refuses a stale candidate and does not
   serialize unrelated TCGA projects;
3. the Run README is cumulative: earlier accepted subtype systems stay
   discoverable from the final top-level README;
4. canonical-core and current-generation identity are displayed as distinct
   facts.

The concurrency evidence uses real independent processes exercising the
production publication path; no test-only production capability is introduced.
"""
from __future__ import annotations

import contextlib
import fcntl
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import stage_b_fixtures as F  # noqa: E402

sop = F.sop

BASE_METHOD_SENTENCES = [
    "Released open harmonized TCGA RNA-seq gene expression quantification files (STAR - Counts, TSV) for TCGA-BRCA were selected from GDC data release 46.0, "
    "excluding DNU, Center QC failed, and Redaction lineages and resolving sample file replicates with Broad GDAC RNA precedence H > R > T.",
    "Unstranded raw counts and log2(FPKM-UQ + 1) display values were organized on the GENCODE v36 gene axis (60,660 genes); "
    "missing values are recorded as NA and source zeros remain 0.",
]

PREAMBLE = """
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import stage_b_fixtures as F
sop = F.sop
"""

WINNER = """
root, candidate, run_id, done = sys.argv[2:6]
plan = sop.load_accepted_plan(Path(root), "TCGA-BRCA")
sop.promote_derived_generation(Path(root), Path(candidate), plan, run_id)
Path(done).write_text("done", encoding="utf-8")
"""

STALE = """
root, candidate, run_id, ready, go, refused = sys.argv[2:8]
plan = sop.load_accepted_plan(Path(root), "TCGA-BRCA")
Path(ready).write_text("ready", encoding="utf-8")
while not Path(go).exists():
    time.sleep(0.01)
try:
    sop.promote_derived_generation(Path(root), Path(candidate), plan, run_id)
except sop.ReviewError as error:
    Path(refused).write_text(f"{error.error_code}: {error}", encoding="utf-8")
    raise SystemExit(0 if error.error_code == "accepted_core_changed" else 9)
raise SystemExit(10)
"""

HOLDER = """
root, locked, go, released = sys.argv[2:6]
with sop.ProjectPublicationLock(Path(root)):
    Path(locked).write_text("locked", encoding="utf-8")
    while not Path(go).exists():
        time.sleep(0.01)
Path(released).write_text("released", encoding="utf-8")
"""

FINISHER = """
root, candidate, run_id, calling, done = sys.argv[2:7]
plan = sop.load_accepted_plan(Path(root), "TCGA-BRCA")
Path(calling).write_text("calling", encoding="utf-8")
sop.promote_derived_generation(Path(root), Path(candidate), plan, run_id)
Path(done).write_text("done", encoding="utf-8")
"""

UNRELATED = """
root, candidate, run_id, done = sys.argv[2:6]
baseline = sop.accepted_tree_identity(Path(root))
sop._replace_accepted_tree(
    Path(root), Path(candidate), "TCGA-OV", baseline,
    tag="derived", run_id=run_id, changed_code="accepted_core_changed",
    atomicity_code="derived_atomicity", rollback_code="derived_rollback",
    accepted_label="accepted COMPLETE core",
)
Path(done).write_text("done", encoding="utf-8")
"""


def wait_for(path: Path, timeout: float = 90.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.exists():
            return
        time.sleep(0.02)
    raise AssertionError(f"timed out waiting for {path}")


def refresh_authority(root: Path, project_id: str = "TCGA-BRCA") -> None:
    """Recompute the fixture inventory and SUCCESS binding after a deliberate edit."""
    paths = sop.output_paths(root, project_id)
    rows = sop.artifact_rows(root)
    sop.write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), rows)
    manifest = json.loads((root / "08_manifest" / "run_manifest.json").read_text(encoding="utf-8"))
    paths["success"].write_text(
        f"status={manifest['status']}\nrun_id={manifest['run_id']}\nartifact_inventory_sha256={sop.sha256_file(paths['inventory'])}\n",
        encoding="utf-8",
    )


def make_candidate(source: Path, destination: Path, run_id: str, *, project_id: str = "TCGA-BRCA", extra_artifact: str = "") -> Path:
    """Copy an accepted tree into a structurally valid candidate generation."""
    shutil.copytree(source, destination)
    if extra_artifact:
        target = destination / extra_artifact
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"candidate {run_id}\n", encoding="utf-8")
    manifest_path = destination / "08_manifest" / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["run_id"] = run_id
    manifest["candidate_id"] = run_id
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    refresh_authority(destination, project_id)
    return destination


def minimal_accepted_tree(root: Path, project_id: str, run_id: str) -> None:
    """A minimal but structurally valid published tree for per-project lock tests."""
    root.mkdir(parents=True, exist_ok=False)
    (root / "08_manifest").mkdir()
    (root / "README.md").write_text(f"# {project_id}\n", encoding="utf-8")
    manifest = {"sop_version": sop.VERSION, "schema_version": sop.VERSION, "project_id": project_id, "run_id": run_id, "candidate_id": run_id, "status": "COMPLETE"}
    (root / "08_manifest" / "run_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    rows = sop.artifact_rows(root)
    sop.write_tsv(root / "08_manifest" / "artifact_inventory.tsv", ("relative_path", "artifact_role", "size_bytes", "sha256"), rows)
    (root / "SUCCESS").write_text(
        f"status=COMPLETE\nrun_id={run_id}\nartifact_inventory_sha256={sop.sha256_file(root / '08_manifest' / 'artifact_inventory.tsv')}\n",
        encoding="utf-8",
    )


class ProcessTestCase(unittest.TestCase):
    """Shared real-process helpers for the publication concurrency evidence."""

    def setUp_processes(self) -> None:
        self._processes: list[subprocess.Popen] = []
        self.addCleanup(self._kill_processes)

    def _kill_processes(self) -> None:
        for process in self._processes:
            if process.poll() is None:
                process.kill()
            process.communicate()

    def spawn(self, script: str, *args: object) -> subprocess.Popen:
        process = subprocess.Popen(
            [sys.executable, "-B", "-c", textwrap.dedent(PREAMBLE + script), str(ROOT / "tests"), *map(str, args)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self._processes.append(process)
        return process

    def wait_process(self, process: subprocess.Popen, timeout: float = 120.0) -> tuple[int, str, str]:
        try:
            out, err = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            out, err = process.communicate()
            self.fail(f"child process timed out; stdout={out[-2000:]!r} stderr={err[-2000:]!r}")
        return process.returncode, out, err


class PublicationRecoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.home = Path(self._temporary.name) / "home"
        self.root = sop.output_root(self.home, "TCGA-BRCA")
        F.write_accepted_tree(self.root)
        (self.root / "accepted-marker.txt").write_text("accepted data\n", encoding="utf-8")
        refresh_authority(self.root)
        self.plan = sop.load_accepted_plan(self.root, "TCGA-BRCA")
        self.candidate = make_candidate(self.root, self.root.parent / ".derived-candidate", "candidate-run")
        self.quarantine = self.root.parent / ".TCGA_BRCA.derived-old-candidate-run"
        self.failed_candidate = self.root.parent / ".TCGA_BRCA.derived-candidate-failed-candidate-run"

    def assert_accepted_generation_preserved(self) -> None:
        self.assertEqual(sop.accepted_tree_identity(self.root), self.plan["baseline"])
        self.assertEqual((self.root / "accepted-marker.txt").read_text(encoding="utf-8"), "accepted data\n")
        self.assertEqual(json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))["run_id"], self.plan["run_id"])
        sop.verify_published(self.root, "TCGA-BRCA")

    def interrupt_after_rename(self, position: int):
        real = sop.rename_noreplace
        calls: list[tuple[str, str]] = []

        def wrapper(source: Path, target: Path) -> None:
            real(source, target)
            calls.append((source.name, target.name))
            if len(calls) == position:
                raise KeyboardInterrupt

        return wrapper, calls

    def test_interrupt_after_old_tree_moved_preserves_accepted_generation(self):
        wrapper, calls = self.interrupt_after_rename(1)
        with patch.object(sop, "rename_noreplace", new=wrapper):
            with self.assertRaises(KeyboardInterrupt):
                sop.promote_derived_generation(self.root, self.candidate, self.plan, "candidate-run")
        self.assert_accepted_generation_preserved()
        self.assertTrue(self.candidate.is_dir(), "the candidate staging tree stays isolated")
        self.assertFalse(self.quarantine.exists())
        self.assertFalse(self.failed_candidate.exists())
        self.assertEqual(len(calls), 2, "one publication rename and one recovery rename")
        # The catchable interruption released the publication lock: the same
        # candidate can be published after recovery.
        sop.promote_derived_generation(self.root, self.candidate, self.plan, "candidate-run")
        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["run_id"], "candidate-run")
        sop.verify_published(self.root, "TCGA-BRCA")

    def test_object_moved_into_quarantine_is_reidentified_before_acceptance(self):
        real = sop.rename_noreplace
        calls: list[int] = []

        def diverge_then_rename(source: Path, target: Path) -> None:
            # Simulate a non-cooperating writer replacing the accepted tree
            # after the baseline check but at the moment of the rename.
            if not calls:
                (source / "SUCCESS").write_text("status=COMPLETE\nrun_id=someone-else\nartifact_inventory_sha256=changed\n", encoding="utf-8")
            real(source, target)
            calls.append(1)

        with patch.object(sop, "rename_noreplace", new=diverge_then_rename):
            with self.assertRaises(sop.ReviewError) as context:
                sop.promote_derived_generation(self.root, self.candidate, self.plan, "candidate-run")
        self.assertEqual(context.exception.error_code, "accepted_core_changed")
        self.assertIn("during publication", str(context.exception))
        # The moved object was restored at the formal path instead of being
        # replaced by the stale candidate, and the candidate was not published.
        self.assertIn("someone-else", (self.root / "SUCCESS").read_text(encoding="utf-8"))
        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["run_id"], self.plan["run_id"])
        self.assertFalse(self.quarantine.exists())
        self.assertTrue(self.candidate.is_dir())
        self.assertFalse(self.failed_candidate.exists())

    def test_interrupt_after_candidate_became_formal_path_preserves_accepted_generation(self):
        wrapper, calls = self.interrupt_after_rename(2)
        with patch.object(sop, "rename_noreplace", new=wrapper):
            with self.assertRaises(KeyboardInterrupt):
                sop.promote_derived_generation(self.root, self.candidate, self.plan, "candidate-run")
        self.assert_accepted_generation_preserved()
        self.assertTrue(self.failed_candidate.is_dir(), "the interrupted candidate is isolated, not discarded")
        self.assertEqual(json.loads((self.failed_candidate / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))["run_id"], "candidate-run")
        self.assertFalse(self.candidate.exists())
        self.assertFalse(self.quarantine.exists())
        self.assertEqual(len(calls), 4, "two publication renames and two recovery renames")

    def test_interrupt_during_final_publication_verification_preserves_accepted_generation(self):
        verify = sop.verify_published

        def fail_final_readback(root, project):
            if root == self.root:
                raise KeyboardInterrupt
            verify(root, project)

        with patch.object(sop, "verify_published", side_effect=fail_final_readback):
            with self.assertRaises(KeyboardInterrupt):
                sop.promote_derived_generation(self.root, self.candidate, self.plan, "candidate-run")
        self.assert_accepted_generation_preserved()
        self.assertTrue(self.failed_candidate.is_dir())
        self.assertFalse(self.quarantine.exists())

    def test_ordinary_exception_rollback_still_isolates_candidate(self):
        verify = sop.verify_published

        def fail_final_readback(root, project):
            if root == self.root:
                raise RuntimeError("injected publication failure")
            verify(root, project)

        with patch.object(sop, "verify_published", side_effect=fail_final_readback):
            with self.assertRaises(sop.TechnicalError) as context:
                sop.promote_derived_generation(self.root, self.candidate, self.plan, "candidate-run")
        self.assertEqual(context.exception.error_code, "derived_atomicity")
        self.assert_accepted_generation_preserved()
        self.assertTrue(self.failed_candidate.is_dir())
        self.assertFalse(self.quarantine.exists())

    def test_reuse_cli_reports_interruption_and_keeps_accepted_tree(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        real = sop.verify_published
        calls = {"count": 0}

        def interrupt_on_publication_verification(root: Path, project_id: str) -> None:
            calls["count"] += 1
            if root == self.root and calls["count"] > 1:
                raise KeyboardInterrupt
            return real(root, project_id)

        with patch.object(Path, "home", return_value=self.home), \
                patch.object(sop, "verify_published", new=interrupt_on_publication_verification), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = sop.execute_run("TCGA-BRCA", input_fn=iter(["Primary", "ALL", "1", "P"]).__next__)
        self.assertEqual(code, 3)
        self.assertIn("keyboard_interrupt", stderr.getvalue())
        self.assertNotIn("[SUCCESS]", stdout.getvalue())
        self.assertEqual(calls["count"], 3)
        self.assert_accepted_generation_preserved()
        failed = sorted(self.root.parent.glob(".TCGA_BRCA.derived-candidate-failed-*"))
        self.assertEqual(len(failed), 1, "the interrupted candidate is isolated, not discarded")


class PartialRepairPublicationTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.home = Path(self._temporary.name) / "home"
        self.root = sop.output_root(self.home, "TCGA-BRCA")
        F.write_accepted_tree(self.root, status="PARTIAL")
        self.plan = sop.load_accepted_plan(self.root, "TCGA-BRCA")
        self.candidate = make_candidate(self.root, self.root.parent / ".repair-candidate", "repair-run")
        # The frozen repair path writes this pending record into its candidate.
        record = {"record_type": "PARTIAL_REPAIR", "project_id": "TCGA-BRCA", "final_status": "PARTIAL", "replacement_verification": "PENDING"}
        (self.candidate / "08_manifest" / "repair_record.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def test_repair_publication_succeeds_and_marks_replacement_verification(self):
        sop.promote_repair(self.root, self.candidate, self.plan, "repair-run")
        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["run_id"], "repair-run")
        record = json.loads((self.root / "08_manifest/repair_record.json").read_text(encoding="utf-8"))
        self.assertEqual(record["replacement_verification"], "PASS")
        self.assertIn("replaced_at_utc", record)
        sop.verify_published(self.root, "TCGA-BRCA")

    def test_interruption_finalizing_repair_record_rolls_back(self):
        with patch.object(sop, "json_dump", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                sop.promote_repair(self.root, self.candidate, self.plan, "repair-run")
        self.assertEqual(sop.accepted_tree_identity(self.root), self.plan["baseline"])
        self.assertFalse((self.root / "08_manifest/repair_record.json").exists())
        sop.verify_published(self.root, "TCGA-BRCA")

    def test_repair_publication_interruption_restores_partial_baseline(self):
        real = sop.rename_noreplace
        calls: list[int] = []

        def wrapper(source: Path, target: Path) -> None:
            real(source, target)
            calls.append(1)
            if len(calls) == 1:
                raise KeyboardInterrupt

        with patch.object(sop, "rename_noreplace", new=wrapper):
            with self.assertRaises(KeyboardInterrupt):
                sop.promote_repair(self.root, self.candidate, self.plan, "repair-run")
        self.assertEqual(sop.accepted_tree_identity(self.root), self.plan["baseline"])
        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], "PARTIAL")
        self.assertEqual(manifest["run_id"], self.plan["run_id"])
        self.assertFalse((self.root / "08_manifest/repair_record.json").exists())
        sop.verify_published(self.root, "TCGA-BRCA")
        self.assertTrue(self.candidate.is_dir())


class ConcurrentPublicationTests(ProcessTestCase):
    def setUp(self) -> None:
        self.setUp_processes()
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.home = Path(self._temporary.name) / "home"
        self.root = sop.output_root(self.home, "TCGA-BRCA")
        F.write_accepted_tree(self.root)
        self.plan = sop.load_accepted_plan(self.root, "TCGA-BRCA")
        self.parent = self.root.parent
        self.signals = Path(self._temporary.name) / "signals"
        self.signals.mkdir()

    def test_real_process_stale_candidate_cannot_overwrite_newer_generation(self):
        stale = make_candidate(self.root, self.parent / ".stale-candidate", "generation-stale")
        winner = make_candidate(
            self.root, self.parent / ".winner-candidate", "generation-b",
            extra_artifact="03_expression/TCGA_BRCA_generation_b_marker.tsv",
        )
        stale_process = self.spawn(STALE, self.root, stale, "generation-stale", self.signals / "ready", self.signals / "go", self.signals / "refused")
        wait_for(self.signals / "ready")
        winner_process = self.spawn(WINNER, self.root, winner, "generation-b", self.signals / "winner-done")
        wait_for(self.signals / "winner-done")
        code, _, err = self.wait_process(winner_process)
        self.assertEqual(code, 0, err)
        newer_identity = sop.accepted_tree_identity(self.root)
        self.assertEqual(newer_identity["run_id"], "generation-b")
        marker = self.root / "03_expression/TCGA_BRCA_generation_b_marker.tsv"
        marker_digest = sop.sha256_file(marker)

        (self.signals / "go").write_text("go", encoding="utf-8")
        code, _, err = self.wait_process(stale_process)
        self.assertEqual(code, 0, err)
        self.assertIn("accepted_core_changed", (self.signals / "refused").read_text(encoding="utf-8"))
        self.assertEqual(sop.accepted_tree_identity(self.root), newer_identity)
        self.assertEqual(sop.sha256_file(marker), marker_digest)
        self.assertTrue(stale.is_dir(), "the refused stale candidate stays isolated at its staging path")
        self.assertFalse((self.parent / ".TCGA_BRCA.derived-candidate-failed-generation-stale").exists())
        sop.verify_published(self.root, "TCGA-BRCA")

    def test_publication_lock_serializes_one_project_and_not_unrelated_projects(self):
        winner = make_candidate(self.root, self.parent / ".winner-candidate", "generation-b")
        sop.promote_derived_generation(self.root, winner, self.plan, "generation-b")
        accepted_b = sop.accepted_tree_identity(self.root)
        finisher = make_candidate(self.root, self.parent / ".finisher-candidate", "generation-c")

        holder_process = self.spawn(HOLDER, self.root, self.signals / "locked", self.signals / "go", self.signals / "released")
        wait_for(self.signals / "locked")
        lock_path = sop.ProjectPublicationLock(self.root).path
        descriptor = os.open(str(lock_path), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            with self.assertRaises(BlockingIOError):
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        finally:
            os.close(descriptor)

        finisher_process = self.spawn(FINISHER, self.root, finisher, "generation-c", self.signals / "calling", self.signals / "finisher-done")
        wait_for(self.signals / "calling")
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            self.assertEqual(sop.accepted_tree_identity(self.root), accepted_b)
            self.assertIsNone(finisher_process.poll(), "same-project publication must wait for the project lock")
            time.sleep(0.05)

        ov_root = self.parent / "TCGA_OV"
        minimal_accepted_tree(ov_root, "TCGA-OV", "ov-1")
        ov_candidate = make_candidate(ov_root, self.parent / ".ov-candidate", "ov-2", project_id="TCGA-OV")
        unrelated_process = self.spawn(UNRELATED, ov_root, ov_candidate, "ov-2", self.signals / "ov-done")
        wait_for(self.signals / "ov-done")
        code, _, err = self.wait_process(unrelated_process)
        self.assertEqual(code, 0, err)
        self.assertEqual(sop.accepted_tree_identity(ov_root)["run_id"], "ov-2")

        (self.signals / "go").write_text("go", encoding="utf-8")
        code, _, err = self.wait_process(holder_process)
        self.assertEqual(code, 0, err)
        code, _, err = self.wait_process(finisher_process)
        self.assertEqual(code, 0, err)
        self.assertEqual(sop.accepted_tree_identity(self.root)["run_id"], "generation-c")
        sop.verify_published(self.root, "TCGA-BRCA")


class ReuseSequenceTests(unittest.TestCase):
    """Real execution-path evidence for cumulative README and identity wording."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.home = Path(self._temporary.name) / "home"
        self.root = sop.output_root(self.home, "TCGA-BRCA")
        self.info = F.write_accepted_tree(self.root)
        workbook = F.make_workbook(Path(self._temporary.name) / "wb.xlsx", F.workbook_records())
        patcher, _ = F.patch_evidence_hash(workbook)
        patcher.start()
        self.addCleanup(patcher.stop)
        acquisition = patch.object(sop, "acquire_subtype_evidence", return_value=(workbook, "fixture-archive"))
        acquisition.start()
        self.addCleanup(acquisition.stop)
        network = patch.object(sop, "urlopen", side_effect=AssertionError("no network in tests"))
        network.start()
        self.addCleanup(network.stop)

    def run_reuse(self, inputs):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(Path, "home", return_value=self.home), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = sop.execute_run("TCGA-BRCA", input_fn=iter(inputs).__next__)
        return code, stdout.getvalue(), stderr.getvalue()

    def readme_text(self) -> str:
        return (self.root / "README.md").read_text(encoding="utf-8")

    def methods_body(self, text: str) -> str:
        methods = text.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0]
        return methods.split("*Suggested wording for researcher review and adaptation.*", 1)[1]

    def subtype_matrix_digests(self, system: str) -> dict[str, str]:
        return {path.relative_to(self.root).as_posix(): sop.sha256_file(path) for path in sop.subtype_folder(self.root, system).glob("*.tsv")}

    def test_real_cli_process_reuse_publication(self):
        environment = {**os.environ, "HOME": str(self.home)}
        result = subprocess.run(
            [sys.executable, "-B", str(ROOT / "SOP_GDC_001_v1.2.2.py"), "TCGA-BRCA"],
            input="Primary\nALL\n1\nP\n", text=True, capture_output=True, timeout=300, env=environment,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["canonical_core_run_id"], self.info["run_id"])
        self.assertIn(f"Canonical core run: {self.info['run_id']}", result.stdout)
        self.assertIn(f"current accepted generation: {manifest['run_id']}.", result.stdout)
        text = self.readme_text()
        self.assertIn(f"- **Canonical core run:** {self.info['run_id']}", text)
        self.assertIn(f"- **Current accepted generation:** {manifest['run_id']}", text)
        sop.verify_published(self.root, "TCGA-BRCA")
        self.assertEqual(list((self.root).rglob("*.xlsx")), [])

    def test_pam50_receptor_plain_derived_sequence_is_cumulative(self):
        code, _, stderr = self.run_reuse(["All samples", "ALL", "3", "P"])  # PAM50
        self.assertEqual(code, 0, stderr)
        pam50_assignment = sop.assignment_path(self.root, "pam50")
        pam50_digest = sop.sha256_file(pam50_assignment)
        text = self.readme_text()
        self.assertIn("PAM50", text)
        self.assertNotIn("Clinical receptor subtype outputs (accepted earlier)", text)
        self.assertNotIn("Accepted subtype outputs (earlier generations)", text)

        code, _, stderr = self.run_reuse(["All samples", "ALL", "2", "P"])  # Clinical receptor
        self.assertEqual(code, 0, stderr)
        receptor_assignment = sop.assignment_path(self.root, "clinical_receptor")
        receptor_digest = sop.sha256_file(receptor_assignment)
        text = self.readme_text()
        self.assertIn("Accepted subtype systems:", text)
        self.assertIn("PAM50 (", text)
        self.assertIn("Clinical receptor (", text)
        self.assertIn("PAM50 subtype outputs (accepted earlier)", text)
        earlier = next(line for line in text.splitlines() if "Accepted subtype outputs (earlier generations)" in line)
        self.assertIn("PAM50", earlier)
        self.assertNotIn("Clinical receptor", earlier)
        pam50_matrices = self.subtype_matrix_digests("pam50")
        receptor_matrices = self.subtype_matrix_digests("clinical_receptor")
        pam50_folder_readme = sop.sha256_file(sop.subtype_folder(self.root, "pam50") / "README.md")

        code, stdout, stderr = self.run_reuse(["Primary", "protein_coding", "1", "P"])  # plain derived
        self.assertEqual(code, 0, stderr)
        text = self.readme_text()
        # Both accepted subtype systems stay present and discoverable.
        self.assertIn("Accepted subtype systems:", text)
        self.assertIn("PAM50 (", text)
        self.assertIn("Clinical receptor (", text)
        self.assertIn("PAM50 subtype outputs (accepted earlier)", text)
        self.assertIn("Clinical receptor subtype outputs (accepted earlier)", text)
        self.assertIn("03_expression/pam50/README.md", text)
        self.assertIn("03_expression/clinical_receptor/README.md", text)
        self.assertIn("08_manifest/subtype_assignments_pam50.tsv", text)
        self.assertIn("08_manifest/subtype_assignments_clinical_receptor.tsv", text)
        # Methods: two base sentences plus one combined subtype sentence.
        combined = sop.subtype_methods_sentence([
            {"system": "clinical_receptor", "label": "Clinical receptor"},
            {"system": "pam50", "label": "PAM50"},
        ])
        remainder = self.methods_body(text)
        for sentence in [*BASE_METHOD_SENTENCES, combined]:
            self.assertIn(sentence, remainder)
            remainder = remainder.replace(sentence, "", 1)
        self.assertEqual(remainder.strip(), "", "Methods must be exactly three sentences")
        self.assertNotIn(sop.SUBTYPE_METHODS_SENTENCES["pam50"], text)
        self.assertNotIn(sop.SUBTYPE_METHODS_SENTENCES["clinical_receptor"], text)
        # The accepted assignments and matrices are the machine authority and
        # do not change merely because documentation was regenerated.
        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(manifest["subtype_evidence"]), ["clinical_receptor", "pam50"])
        for relative in [*pam50_matrices, *receptor_matrices]:
            self.assertIn(relative, manifest["derived_artifacts"])
        self.assertEqual(sop.sha256_file(pam50_assignment), pam50_digest)
        self.assertEqual(sop.sha256_file(receptor_assignment), receptor_digest)
        self.assertEqual(self.subtype_matrix_digests("pam50"), pam50_matrices)
        self.assertEqual(self.subtype_matrix_digests("clinical_receptor"), receptor_matrices)
        self.assertEqual(sop.sha256_file(sop.subtype_folder(self.root, "pam50") / "README.md"), pam50_folder_readme)
        self.assertEqual(manifest["derived_generation"]["requested_gene_type"], "protein_coding")
        self.assertEqual(manifest["derived_generation"]["subtype_system"], "")
        sop.verify_published(self.root, "TCGA-BRCA")

    def test_identity_wording_after_multiple_generations(self):
        code, _, stderr = self.run_reuse(["Primary", "ALL", "1", "P"])
        self.assertEqual(code, 0, stderr)
        first = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        first_run, core = first["run_id"], first["canonical_core_run_id"]
        self.assertNotEqual(first_run, core)

        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(Path, "home", return_value=self.home), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = sop.execute_run("TCGA-BRCA", input_fn=iter(["Primary", "protein_coding", "1", "P"]).__next__)
        self.assertEqual(code, 0, stderr.getvalue())
        preflight = stdout.getvalue()
        self.assertIn(f"Canonical core run: {core}", preflight)
        self.assertIn(f"Current accepted generation: {first_run}", preflight)

        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        second_run = manifest["run_id"]
        self.assertEqual(manifest["canonical_core_run_id"], core)
        self.assertNotIn(second_run, {core, first_run})
        text = self.readme_text()
        self.assertIn(f"- **Canonical core run:** {core}", text)
        self.assertIn(f"- **Current accepted generation:** {second_run}", text)
        report = (self.root / "06_reports/TCGA_BRCA_run_report.md").read_text(encoding="utf-8")
        self.assertIn(f"- Canonical core run: {core}", report)
        self.assertIn(f"- Current accepted generation: {second_run}", report)
        self.assertIn(f"built from accepted generation {first_run}", report)
        log = (self.root / "07_logs/TCGA_BRCA_run.log").read_text(encoding="utf-8")
        self.assertIn(f"canonical core run={core}", log)
        self.assertIn(f"accepted baseline generation={first_run}", log)
        self.assertIn(f"this generation run={second_run}", log)
        self.assertIn(f"Canonical core run: {core}; current accepted generation: {second_run}.", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
