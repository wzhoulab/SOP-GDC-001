import copy
import csv
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sop_gdc_001_v1_2_2", ROOT / "SOP_GDC_001_v1.2.2.py")
assert SPEC is not None and SPEC.loader is not None
sop = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = sop
SPEC.loader.exec_module(sop)

LIFE_SPEC = importlib.util.spec_from_file_location("sop_gdc_lifecycle_v1_1_0", ROOT / "lifecycle" / "lifecycle.py")
assert LIFE_SPEC is not None and LIFE_SPEC.loader is not None
life = importlib.util.module_from_spec(LIFE_SPEC)
LIFE_SPEC.loader.exec_module(life)

BUILDER_SPEC = importlib.util.spec_from_file_location("sop_gdc_builder_v1_0_0", ROOT / "scripts" / "build_bundle.py")
assert BUILDER_SPEC is not None and BUILDER_SPEC.loader is not None
builder = importlib.util.module_from_spec(BUILDER_SPEC)
BUILDER_SPEC.loader.exec_module(builder)


def sample(case_id, suffix="03A", *, tissue="Tumor", descriptor="Primary", sample_id=None, analyte="R", plate="0734"):
    sample_id = sample_id or f"sample-{case_id}-{suffix}"
    return {
        "sample_id": sample_id, "submitter_id": f"TCGA-{case_id}-{suffix}",
        "sample_type": "Tumor specimen" if tissue == "Tumor" else "Solid Tissue Normal",
        "tissue_type": tissue, "tumor_descriptor": descriptor,
        "specimen_type": "Frozen", "preservation_method": "Unknown",
        "portions": [{
            "portion_id": f"portion-{case_id}-{suffix}", "submitter_id": f"TCGA-{case_id}-{suffix}-01",
            "is_ffpe": False, "analytes": [{
                "analyte_id": f"analyte-{case_id}-{suffix}", "submitter_id": f"TCGA-{case_id}-{suffix}-01{analyte}",
                "analyte_type": analyte, "aliquots": [{
                    "aliquot_id": f"aliquot-{case_id}-{suffix}-{plate}",
                    "submitter_id": f"TCGA-{case_id}-{suffix}-01{analyte}-{plate}-13",
                }],
            }],
        }],
    }


def case(case_id, submitter, samples):
    return {"case_id": case_id, "submitter_id": submitter, "project": {"project_id": "TCGA-BRCA"}, "samples": samples}


def expression_file(case_obj, sample_indexes=(0,), file_id="file-1", **kwargs):
    selected = [case_obj["samples"][index] for index in sample_indexes]
    return {
        "file_id": file_id, "file_name": f"{file_id}.tsv", "md5sum": "md5", "file_size": "1",
        "state": "released", "access": "open", "repository": "Harmonized",
        "data_category": "Transcriptome Profiling", "data_type": "Gene Expression Quantification",
        "experimental_strategy": "RNA-Seq", "data_format": "TSV",
        "analysis": {"analysis_id": "analysis", "workflow_type": "STAR - Counts", "workflow_version": "v"},
        "cases": [{"case_id": case_obj["case_id"], "submitter_id": case_obj["submitter_id"], "project": {"project_id": "TCGA-BRCA"}, "samples": selected}],
        **kwargs,
    }


def annotation(case_id, entity_id, annotation_id, classification="Notification", category="Alternate sample pipeline", status="Approved"):
    return {
        "annotation_id": annotation_id, "case_id": case_id, "case_submitter_id": "CASE",
        "entity_id": entity_id, "entity_submitter_id": entity_id, "entity_type": "case",
        "classification": classification, "category": category, "status": status, "state": "released",
        "created_datetime": "2026-01-01T00:00:00Z", "updated_datetime": "2026-01-01T00:00:00Z", "notes": "x\ty\nz",
    }


def star_text(rows=None):
    rows = rows or [("ENSG00000000001.1", "GENE1", "protein_coding", "1", "2.0"), ("ENSG00000000002.2", "GENE2", "lncRNA", "0", "NA")]
    lines = ["# gene-model: GENCODE v36", "\t".join(sop.STAR_HEADER)]
    lines.extend("\t".join((name, "", "", "0", "0", "0", "0", "0", "0")) for name in sop.TECHNICAL_ROWS)
    lines.extend("\t".join((gene, symbol, kind, count, "0", "0", "0", "0", fpkm)) for gene, symbol, kind, count, fpkm in rows)
    return "\n".join(lines) + "\n"


class ContractTests(unittest.TestCase):
    def test_exact_project_and_no_network_legacy_gate(self):
        self.assertEqual(sop.project_code("TCGA-BRCA"), "BRCA")
        with self.assertRaises(sop.CLIError):
            sop.project_code("BRCA")
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            root = sop.output_root(home, "TCGA-LAML")
            (root / "08_manifest").mkdir(parents=True)
            (root / "SUCCESS").write_text("status=SUCCESS\n", encoding="utf-8")
            (root / "08_manifest" / "run_manifest.json").write_text(json.dumps({"sop_version": "0.1.0", "schema_version": "0.1.0", "project_id": "TCGA-LAML"}), encoding="utf-8")
            with patch.object(Path, "home", return_value=home):
                self.assertEqual(sop.execute_run("TCGA-LAML", client=type("Bomb", (), {"status": lambda self: (_ for _ in ()).throw(AssertionError("network"))})()), 3)

    def test_unknown_existing_output_is_no_clobber(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            root = sop.output_root(home, "TCGA-BRCA")
            root.mkdir(parents=True)
            marker = root / "keep"
            marker.write_text("user", encoding="utf-8")
            with patch.object(Path, "home", return_value=home):
                self.assertEqual(sop.execute_run("TCGA-BRCA", client=object()), 3)
            self.assertEqual(marker.read_text(encoding="utf-8"), "user")

    def test_sample_identity_all_samples_and_five_scopes(self):
        c = case("c1", "CASE-1", [sample("c1", "01A", tissue="Tumor", descriptor="Primary"), sample("c1", "11A", tissue="Normal", descriptor="Not Applicable")])
        f1 = expression_file(c, file_id="f1", sample_indexes=(0,))
        f2 = expression_file(c, file_id="f2", sample_indexes=(1,))
        samples, rows, mapping, _, _, _ = sop.build_disposition("TCGA-BRCA", [c], [f1, f2], [])
        delivered = [row for row in rows if row["disposition"] == "ACCEPTED"]
        self.assertEqual(len(samples), 2)
        self.assertEqual([row["sample_submitter_id"] for row in delivered], ["TCGA-c1-01A", "TCGA-c1-11A"])
        self.assertEqual(sum(sop.scope_member(row, "All samples") for row in delivered), 2)
        self.assertEqual(sum(sop.scope_member(row, "All tumors") for row in delivered), 1)
        self.assertEqual(sum(sop.scope_member(row, "Primary") for row in delivered), 1)
        self.assertEqual(sum(sop.scope_member(row, "Relapse and metastasis") for row in delivered), 0)
        self.assertEqual(sum(sop.scope_member(row, "Normal") for row in delivered), 1)
        self.assertEqual([row["sample_submitter_id"] for row in mapping], ["TCGA-c1-01A", "TCGA-c1-11A"])

    def test_sample_submitter_collision_is_identity_blocker(self):
        c = case("c1", "CASE-1", [sample("c1", "01A", sample_id="uuid-a"), sample("c1", "02A", sample_id="uuid-b")])
        c["samples"][1]["submitter_id"] = c["samples"][0]["submitter_id"]
        with self.assertRaises(sop.ReviewError):
            sop.sample_records([c], "TCGA-BRCA")

    def test_annotation_allowlist_propagates_and_other_records(self):
        c = case("c1", "CASE-1", [sample("c1")])
        f = expression_file(c)
        lineages = sop.lineages_for_file(f, "TCGA-BRCA")
        records = [annotation("c1", "c1", "a1"), annotation("c1", lineages[0]["file_id"], "a2", classification="CenterNotification", category="Item flagged DNU"), annotation("c1", "unrelated", "a3", classification="Redaction", category="x")]
        _, rows, _, annotation_rows, counts, _ = sop.build_disposition("TCGA-BRCA", [c], [f], records)
        self.assertEqual(rows[0]["disposition"], "EXCLUDED")
        self.assertEqual(rows[0]["reason_code"], "excluded_by_dnu")
        self.assertEqual(counts, {"EXCLUDE": 1, "RETAIN_WARNING": 1, "NO_IMPACT": 1})
        self.assertEqual({row["decision"] for row in annotation_rows}, {"EXCLUDE", "RETAIN_WARNING", "NO_IMPACT"})
        self.assertEqual(annotation_rows[0]["notes"], "x y z")

    def test_broad_replicate_precedence_and_unresolved_tie(self):
        c = case("c1", "CASE-1", [sample("c1", "01A", analyte="T", plate="9999")])
        low = expression_file(c, file_id="low")
        high_case = case("c1", "CASE-1", [sample("c1", "01A", analyte="H", plate="9999")])
        high = expression_file(high_case, file_id="high")
        high["cases"][0]["samples"][0]["portions"][0]["analytes"][0]["analyte_type"] = "H"
        high["cases"][0]["samples"][0]["portions"][0]["analytes"][0]["submitter_id"] = "TCGA-c1-01A-01H"
        self.assertEqual(sop.select_replicate(sop.lineages_for_file(low, "TCGA-BRCA") + sop.lineages_for_file(high, "TCGA-BRCA"))[0]["file_id"], "high")
        c2 = case("c2", "CASE-2", [sample("c2", "01A", analyte="R", plate="0001")])
        a = sop.lineages_for_file(expression_file(c2, file_id="a"), "TCGA-BRCA")[0]
        b = dict(a)
        b["file_id"] = "b"
        self.assertEqual(sop.select_replicate([a, b])[1], "unresolved_replicate_tie")

    def test_parser_missing_na_and_display(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.tsv"
            path.write_text(star_text(), encoding="utf-8")
            records = sop.parse_star_file(path)
            self.assertEqual(records["ENSG00000000001.1"]["raw"], "1")
            self.assertEqual(records["ENSG00000000002.2"]["raw"], "0")
            self.assertEqual(sop.display_value("2.0"), "1.58496250072")
            self.assertEqual(sop.display_value("NA"), "NA")
            self.assertEqual(len(records), 2)

    def test_missing_gene_row_becomes_na_without_axis_shrink(self):
        genes = [{"gdc_gene_id": "ENSG00000000001.1", "official_gene_symbol": "GENE1", "entrez_gene_id": "NA", "ensembl_gene_id": "ENSG00000000001", "gene_type": "protein_coding"}, {"gdc_gene_id": "ENSG00000000002.2", "official_gene_symbol": "GENE2", "entrez_gene_id": "7", "ensembl_gene_id": "ENSG00000000002", "gene_type": "lncRNA"}]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.tsv"
            source.write_text(star_text(rows=[("ENSG00000000001.1", "", "", "0", "NA")]), encoding="utf-8")
            destination = root / "raw.tsv"
            sop.build_matrix(destination, {"f": source}, [{"selected_file_id": "f", "sample_submitter_id": "TCGA-X-01A"}], genes, False)
            with destination.open(newline="") as handle:
                rows = list(csv.reader(handle, delimiter="\t"))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[2][0], "ENSG00000000002.2")
            self.assertEqual(rows[2][-1], "NA")

    def test_matrix_axis_and_derived_pair(self):
        genes = [{"gdc_gene_id": "ENSG00000000001.1", "official_gene_symbol": "GENE1", "entrez_gene_id": "NA", "ensembl_gene_id": "ENSG00000000001", "gene_type": "protein_coding"}, {"gdc_gene_id": "ENSG00000000002.2", "official_gene_symbol": "GENE2", "entrez_gene_id": "7", "ensembl_gene_id": "ENSG00000000002", "gene_type": "lncRNA"}]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "f.tsv"
            source.write_text(star_text(), encoding="utf-8")
            source_rows = [{"selected_file_id": "f", "sample_submitter_id": "TCGA-X-01A"}]
            raw = root / "raw.tsv"
            display = root / "display.tsv"
            sop.build_matrix(raw, {"f": source}, source_rows, genes, False)
            sop.build_matrix(display, {"f": source}, source_rows, genes, True)
            self.assertEqual(raw.read_text().splitlines()[0], "gdc_gene_id\tofficial_gene_symbol\tentrez_gene_id\tensembl_gene_id\tgene_type\tTCGA-X-01A")
            self.assertEqual(display.read_text().splitlines()[1].split("\t")[-1], "1.58496250072")
            derived = root / "derived.tsv"
            sop.derive_matrix(raw, derived, "protein_coding", {"TCGA-X-01A"})
            self.assertEqual(len(derived.read_text().splitlines()), 2)

    def test_reference_is_exactly_60660_and_fingerprint_resume(self):
        genes = sop.load_gene_table()
        self.assertEqual(len(genes), 60660)
        self.assertEqual(len({row["gene_type"] for row in genes}), 40)
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            candidate = parent / ".SOP-GDC-001_TCGA_BRCA_run.staging"
            candidate.mkdir()
            (candidate / "resume_fingerprint.json").write_text(json.dumps({"fingerprint": "same"}), encoding="utf-8")
            self.assertEqual(sop.find_resume_staging(parent, "TCGA_BRCA", "same"), candidate)
            self.assertIsNone(sop.find_resume_staging(parent, "TCGA_BRCA", "different"))

    def test_dtt_absolute_version_and_no_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "gdc-client"
            path.write_text("#!/bin/sh\nprintf '2.3\\n'\n", encoding="utf-8")
            path.chmod(0o755)
            expected_platform = sop.platform_runtime.resolve_platform(sop.platform_runtime.runtime_facts())
            with patch.object(sop, "DTT_TEST_PATH", path), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(path.read_bytes()).hexdigest()):
                resolved, version, arch = sop.resolve_dtt()
            self.assertEqual(resolved, path)
            self.assertEqual((version, arch), ("2.3.0", expected_platform))
            with self.assertRaises(sop.ReviewError):
                sop.resolve_dtt()

    def test_dtt_chunk_boundary_and_verified_file_attempts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir = root / "templates"
            source_dir.mkdir()
            selected = {}
            for index in range(101):
                name = f"file-{index}.tsv"
                content = f"source-{index}".encode()
                (source_dir / name).write_bytes(content)
                selected[f"id-{index}"] = {"file_name": name, "md5sum": hashlib.md5(content).hexdigest(), "file_size": str(len(content))}
            fake = root / "gdc-client"
            fake.write_text("#!/usr/bin/env python3\nimport csv, os, shutil, sys\nfrom pathlib import Path\nif sys.argv[1] == '--version': print('2.3'); raise SystemExit(0)\nmanifest = Path(sys.argv[sys.argv.index('--manifest') + 1])\ndest = Path(sys.argv[sys.argv.index('--dir') + 1])\nwith open(os.environ['TRANSFER_LOG'], 'a') as log: log.write(str(sum(1 for _ in csv.DictReader(manifest.open(), delimiter='\\t')))+'\\n')\nfor row in csv.DictReader(manifest.open(), delimiter='\\t'):\n target = dest / row['id'] / row['filename']; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(Path(os.environ['TRANSFER_TEMPLATES']) / row['filename'], target)\n", encoding="utf-8")
            fake.chmod(0o755)
            log = root / "calls.log"
            staging = root / "staging"
            staging.mkdir()
            with patch.object(sop, "DTT_TEST_PATH", fake), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(fake.read_bytes()).hexdigest()), patch.dict(os.environ, {"TRANSFER_LOG": str(log), "TRANSFER_TEMPLATES": str(source_dir)}):
                paths, attempts, _, _, _, _ = sop.transfer_files(staging, selected, [])
            self.assertEqual(len(paths), 101)
            self.assertEqual(len(attempts), 101)
            self.assertEqual(log.read_text().splitlines(), ["50", "50", "1"])

    def test_permanent_transfer_failure_is_recorded_as_partial_input(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake = root / "gdc-client"
            fake.write_text("#!/usr/bin/env python3\nimport sys\nif sys.argv[1] == '--version': print('2.3')\n", encoding="utf-8")
            fake.chmod(0o755)
            content = b"expected"
            selected = {"id-1": {"file_name": "file.tsv", "md5sum": hashlib.md5(content).hexdigest(), "file_size": str(len(content))}}
            staging = root / "staging"
            staging.mkdir()
            stdout = io.StringIO()
            with patch.object(sop, "DTT_TEST_PATH", fake), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(fake.read_bytes()).hexdigest()), redirect_stdout(stdout):
                paths, attempts, _, _, _, _ = sop.transfer_files(staging, selected, [])
            self.assertEqual(paths, {})
            self.assertEqual([row["attempt"] for row in attempts], [1, 2, 3])
            self.assertIn("Downloaded: 0/1 samples", stdout.getvalue())
            metadata = SimpleNamespace(sample_rows=[{"selected_file_id": "id-1", "transfer_status": "PENDING", "transfer_reason": ""}], mapping_rows=[])
            delivered = sop.update_transfer_records(metadata, {}, attempts)
            self.assertEqual(delivered, [])
            self.assertEqual(metadata.sample_rows[0]["transfer_status"], "FAILED")

    def test_existing_statuses_remain_classified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for status, expected in (("COMPLETE", "COMPLETE_RESULT_PRESENT"), ("PARTIAL", "PARTIAL_RESULT_PRESENT")):
                tree = root / status
                (tree / "08_manifest").mkdir(parents=True)
                (tree / "SUCCESS").write_text("status\n", encoding="utf-8")
                (tree / "08_manifest/run_manifest.json").write_text(json.dumps({"sop_version": "0.3.0", "schema_version": "0.3.0", "status": status, "project_id": "TCGA-BRCA"}), encoding="utf-8")
                self.assertEqual(sop.inspect_existing(tree, "TCGA-BRCA"), expected)

    def test_controlled_partial_candidate_and_automatic_repair(self):
        c = case("c1", "CASE-1", [sample("c1", "01A"), sample("c1", "11A", tissue="Normal", descriptor="Not Applicable"), sample("c1", "12A", tissue="Normal", descriptor="Not Applicable")])
        reference_rows = sop.load_gene_table()[:2]
        content = star_text(rows=[(row["gdc_gene_id"], row["official_gene_symbol"], row["gene_type"], str(index + 1), str(index + 1)) for index, row in enumerate(reference_rows)]).encode("utf-8")
        source_dir_name = "fake-source"
        files = []
        for index, sample_index in enumerate((0, 1), 1):
            file_obj = expression_file(c, sample_indexes=(sample_index,), file_id=f"file-{index}")
            file_obj["md5sum"] = hashlib.md5(content).hexdigest()
            file_obj["file_size"] = str(len(content))
            files.append(file_obj)

        class FakeClient:
            def status(self):
                return {"data": {"data_release_version": {"major": 46, "minor": 0, "release_date": "2026-08-10"}, "status": "OK", "tag": "8.5.0", "commit": "commit"}}, {"path": "status"}

            def project(self, project_id):
                return {"data": {"project_id": project_id, "name": "Fake", "state": "open", "released": True, "program": {"name": "TCGA", "program_id": "p"}}}, {"path": "projects/" + project_id}

            def collection(self, endpoint, filters, fields, **kwargs):
                if endpoint == "cases":
                    return [c], []
                if endpoint == "files":
                    requested = set(kwargs.get("target_file_ids", []))
                    if not requested and isinstance(filters, dict):
                        content = filters.get("content", {})
                        if isinstance(content, dict):
                            requested = set(content.get("value", [])) if content.get("field") == "file_id" else set()
                        elif isinstance(content, list):
                            for item in content:
                                nested = item.get("content", {}) if isinstance(item, dict) else {}
                                if nested.get("field") == "file_id":
                                    requested = set(nested.get("value", []))
                                    break
                    return ([row for row in files if not requested or row["file_id"] in requested], [])
                if endpoint == "annotations":
                    return [], []
                raise AssertionError(endpoint)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            templates = root / source_dir_name
            templates.mkdir()
            for file_obj in files:
                (templates / file_obj["file_name"]).write_bytes(content)
            fake = root / "gdc-client"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import csv, os, shutil, sys\n"
                "from pathlib import Path\n"
                "if sys.argv[1] == '--version': print('2.3'); raise SystemExit(0)\n"
                "manifest = Path(sys.argv[sys.argv.index('--manifest') + 1])\n"
                "dest = Path(sys.argv[sys.argv.index('--dir') + 1])\n"
                "failed = os.environ.get('FAKE_FAIL_ID', '')\n"
                "exit_code = 0\n"
                "for row in csv.DictReader(manifest.open(), delimiter='\\t'):\n"
                "    if row['id'] == failed: exit_code = 1; continue\n"
                "    target = dest / row['id'] / row['filename']; target.parent.mkdir(parents=True, exist_ok=True)\n"
                f"    shutil.copyfile(Path(os.environ['FAKE_TEMPLATES']) / row['filename'], target)\n"
                "raise SystemExit(exit_code)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            home = root / "home"
            client = FakeClient()
            with patch.object(Path, "home", return_value=home), patch.object(sop, "DTT_TEST_PATH", fake), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(fake.read_bytes()).hexdigest()), patch.dict(os.environ, {"FAKE_TEMPLATES": str(templates), "FAKE_FAIL_ID": "file-2"}):
                self.assertEqual(sop.execute_run("TCGA-BRCA", input_fn=iter(["All samples", "ALL", "P"]).__next__, client=client), 0)
                accepted = sop.output_root(home, "TCGA-BRCA")
                partial_manifest = json.loads((accepted / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(partial_manifest["status"], "PARTIAL")
                self.assertEqual(partial_manifest["delivered_sample_count"], 1)
                old_mapping = (accepted / "01_metadata/TCGA_BRCA_sample_file_mapping.tsv").read_bytes()

                with patch.dict(os.environ, {"FAKE_TEMPLATES": str(templates), "FAKE_FAIL_ID": ""}):
                    self.assertEqual(sop.execute_run("TCGA-BRCA", input_fn=iter(["P"]).__next__, client=client), 0)
                final_manifest = json.loads((accepted / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(final_manifest["status"], "COMPLETE")
                self.assertEqual(final_manifest["delivered_sample_count"], 2)
                repair = json.loads((accepted / "08_manifest/repair_record.json").read_text(encoding="utf-8"))
                self.assertEqual(repair["final_status"], "COMPLETE")
                self.assertEqual(repair["replacement_verification"], "PASS")
                self.assertNotEqual(old_mapping, (accepted / "01_metadata/TCGA_BRCA_sample_file_mapping.tsv").read_bytes())
                self.assertEqual(list(accepted.parent.glob(".TCGA_BRCA.repair-*")), [])

    def test_repair_verification_failure_rolls_back_old_result(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            old = parent / "TCGA_BRCA"
            candidate = parent / ".TCGA_BRCA.repair.staging"
            (old / "08_manifest").mkdir(parents=True)
            (candidate / "08_manifest").mkdir(parents=True)
            (old / "marker").write_text("old", encoding="utf-8")
            (candidate / "marker").write_text("candidate", encoding="utf-8")
            sop.json_dump(old / "08_manifest/run_manifest.json", {"project_id": "TCGA-BRCA", "status": "PARTIAL", "run_id": "old"})
            inventory = old / "08_manifest/artifact_inventory.tsv"
            sop.write_tsv(inventory, ("relative_path", "artifact_role", "size_bytes", "sha256"), sop.artifact_rows(old))
            (old / "SUCCESS").write_text(f"status=PARTIAL\nrun_id=old\nartifact_inventory_sha256={sop.sha256_file(inventory)}\n")
            sop.verify_published(old, "TCGA-BRCA")
            (candidate / "08_manifest/run_manifest.json").write_text(json.dumps({"project_id": "TCGA-BRCA", "resume_fingerprint": "fp", "status": "COMPLETE"}), encoding="utf-8")
            relation = {
                "run_id": "old",
                "fingerprint": "fp",
                "baseline": {"run_id": "old", "success_sha256": sop.sha256_file(old / "SUCCESS"), "run_manifest_sha256": sop.sha256_file(old / "08_manifest/run_manifest.json"), "inventory_sha256": sop.sha256_file(old / "08_manifest/artifact_inventory.tsv")},
                "project_id": "TCGA-BRCA",
            }
            verify = sop.verify_published

            def fail_final_readback(root, project):
                if root == old:
                    raise RuntimeError("injected verification failure")
                verify(root, project)

            with patch.object(sop, "verify_published", side_effect=fail_final_readback):
                with self.assertRaises(sop.TechnicalError) as context:
                    sop.promote_repair(old, candidate, relation, "new-run")
            self.assertEqual(context.exception.error_code, "repair_atomicity")
            self.assertTrue(old.is_dir())
            self.assertEqual((old / "marker").read_text(encoding="utf-8"), "old")
            self.assertFalse(candidate.exists())
            failed = parent / ".TCGA_BRCA.repair-candidate-failed-new-run"
            self.assertTrue(failed.is_dir())
            self.assertEqual((failed / "marker").read_text(encoding="utf-8"), "candidate")
            self.assertFalse((parent / ".TCGA_BRCA.repair-old-new-run").exists())

    @contextmanager
    def four_samples(self):
        samples = [sample("c1", suffix, sample_id=f"sample-{index}") for index, suffix in enumerate(("01A", "02A", "03A", "04A"), 1)]
        c = case("c1", "CASE-1", samples)
        reference_rows = [gene for gene in sop.load_gene_table() if gene["gene_type"] == "protein_coding"][:4]
        files = []
        contents = {}
        for index, sample_index in enumerate(range(4), 1):
            # The fourth gene is absent, the third has a count but unknown FPKM-UQ.
            content = star_text([
                (row["gdc_gene_id"], row["official_gene_symbol"], row["gene_type"], str(count), value)
                for row, count, value in zip(reference_rows, (10 + index, 0, index), (str(index), "0", "NA"))
            ]).encode("utf-8")
            file_obj = expression_file(c, sample_indexes=(sample_index,), file_id=f"file-{index}")
            file_obj["md5sum"] = hashlib.md5(content).hexdigest()
            file_obj["file_size"] = str(len(content))
            files.append(file_obj)
            contents[file_obj["file_name"]] = content

        class FakeClient:
            release = 46

            def status(self):
                return {"data": {"data_release_version": {"major": self.release, "minor": 0, "release_date": "2026-08-10"}, "status": "OK", "tag": "8.5.0", "commit": "commit"}}, {"path": "status"}

            def project(self, project_id):
                return {"data": {"project_id": project_id, "name": "Fake", "state": "open", "released": True, "program": {"name": "TCGA", "program_id": "p"}}}, {"path": "projects/" + project_id}

            def collection(self, endpoint, filters, fields, **kwargs):
                if endpoint == "cases":
                    return [c], []
                if endpoint == "files":
                    content = filters.get("content", []) if isinstance(filters, dict) else []
                    requested = set()
                    if isinstance(content, dict) and content.get("field") == "file_id":
                        requested = set(content.get("value", []))
                    else:
                        for item in content if isinstance(content, list) else [content]:
                            nested = item.get("content", {}) if isinstance(item, dict) else {}
                            if nested.get("field") == "file_id":
                                requested = set(nested.get("value", []))
                    return ([row for row in files if not requested or row["file_id"] in requested], [])
                if endpoint == "annotations":
                    return [], []
                raise AssertionError(endpoint)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            templates = root / "templates"
            templates.mkdir()
            for name, content in contents.items():
                (templates / name).write_bytes(content)
            log = root / "transfer.log"
            fake = root / "gdc-client"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import csv, os, shutil, sys\n"
                "from pathlib import Path\n"
                "if sys.argv[1] == '--version': print('2.3'); raise SystemExit(0)\n"
                "manifest = Path(sys.argv[sys.argv.index('--manifest') + 1])\n"
                "dest = Path(sys.argv[sys.argv.index('--dir') + 1])\n"
                "failed = set(filter(None, os.environ.get('FAKE_FAIL_ID', '').split(',')))\n"
                "rows = list(csv.DictReader(manifest.open(), delimiter='\\t'))\n"
                "with open(os.environ['TRANSFER_LOG'], 'a') as handle: handle.write(','.join(row['id'] for row in rows) + '\\n')\n"
                "exit_code = 0\n"
                "for row in rows:\n"
                "    if row['id'] in failed: exit_code = 1; continue\n"
                "    target = dest / row['id'] / row['filename']; target.parent.mkdir(parents=True, exist_ok=True)\n"
                "    shutil.copyfile(Path(os.environ['FAKE_TEMPLATES']) / row['filename'], target)\n"
                "raise SystemExit(exit_code)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            home = root / "home"
            client = FakeClient()
            env = {"FAKE_TEMPLATES": str(templates), "TRANSFER_LOG": str(log), "FAKE_FAIL_ID": "file-3,file-4"}
            with patch.object(Path, "home", return_value=home), patch.object(sop, "DTT_TEST_PATH", fake), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(fake.read_bytes()).hexdigest()), patch.dict(os.environ, env):
                yield home, client, log, templates

    def test_four_sample_repair_is_monotonic_and_targets_only_failures(self):
        with self.four_samples() as (home, client, log, templates):
            with patch.object(sop, "GDCClient", return_value=client), patch.object(sop, "input", side_effect=["Primary", "protein_coding", "P"]):
                self.assertEqual(sop.main(["TCGA-BRCA"]), 0)
            accepted = sop.output_root(home, "TCGA-BRCA")
            first = json.loads((accepted / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(first["successful_sample_ids"], ["sample-1", "sample-2"])
            self.assertEqual(set(first["failed_sample_ids"]), {"sample-3", "sample-4"})
            s1_s2_before = [line.split("\t")[5:7] for line in (accepted / "03_expression/TCGA_BRCA_all_samples_all_genes_unstranded_raw_counts.tsv").read_text(encoding="utf-8").splitlines()[1:3]]
            plan = sop.load_accepted_plan(accepted, "TCGA-BRCA")
            repair_staging = accepted.parent / ".SOP-GDC-001_TCGA_BRCA_interrupted.staging"
            repair_staging.mkdir()
            (repair_staging / "verified_sources").mkdir()
            (repair_staging / "resume_fingerprint.json").write_text(json.dumps({"fingerprint": plan["fingerprint"], "project_id": "TCGA-BRCA"}), encoding="utf-8")
            (repair_staging / "repair_state.json").write_text(json.dumps({"mode": "repair", "project_id": "TCGA-BRCA", "fingerprint": plan["fingerprint"], "accepted_baseline": plan["baseline"], "planning_release": plan["planning_release"], "scope": plan["scope"], "gene_type": plan["gene_type"], "target_sample_ids": plan["failed_sample_ids"], "target_file_ids": [plan["selected_by_sample"][sample_id]["file_id"] for sample_id in plan["failed_sample_ids"]]}), encoding="utf-8")
            self.assertEqual(sop.classify_local_state(accepted.parent, "TCGA-BRCA").outcome, "RESUME")
            with patch.dict(os.environ, {"FAKE_FAIL_ID": "file-4"}):
                with patch.object(sop, "GDCClient", return_value=client), patch.object(sop, "input", return_value="P"):
                    self.assertEqual(sop.main(["TCGA-BRCA"]), 0)
            middle = json.loads((accepted / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(set(middle["successful_sample_ids"]), {"sample-1", "sample-2", "sample-3"})
            self.assertEqual(middle["status"], "PARTIAL")
            record = json.loads((accepted / "08_manifest/repair_record.json").read_text())
            self.assertEqual(record["request_fingerprint"], middle["request_fingerprint"])
            self.assertIn("repair inherited", (accepted / "README.md").read_text())
            self.assertEqual(record["attempted_sample_ids"], ["sample-3", "sample-4"])
            self.assertEqual(middle["repair"]["attempted_sample_ids"], record["attempted_sample_ids"])
            self.assertEqual(middle["repair"]["newly_successful_sample_ids"], ["sample-3"])
            client.release = 47
            with patch.dict(os.environ, {"FAKE_FAIL_ID": ""}):
                with patch.object(sop, "GDCClient", return_value=client), patch.object(sop, "input", return_value="P"):
                    self.assertEqual(sop.main(["TCGA-BRCA"]), 0)
            final = json.loads((accepted / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(final["status"], "COMPLETE")
            self.assertEqual(final["planned_sample_ids"], ["sample-1", "sample-2", "sample-3", "sample-4"])
            self.assertEqual(final["successful_sample_ids"], final["planned_sample_ids"])
            self.assertEqual(final["current_repair_execution_release"], "47.0")
            self.assertIn("selected from GDC data release 46.0", (accepted / "README.md").read_text())
            self.assert_repaired_cells(accepted, templates)
            final_rows = (accepted / "03_expression/TCGA_BRCA_all_samples_all_genes_unstranded_raw_counts.tsv").read_text(encoding="utf-8").splitlines()[1:3]
            self.assertEqual([line.split("\t")[5:7] for line in final_rows], s1_s2_before)
            transfer_targets = [set(filter(None, line.split(","))) for line in log.read_text(encoding="utf-8").splitlines()]
            self.assertTrue(any(targets == {"file-3", "file-4"} for targets in transfer_targets))
            self.assertTrue(any(targets == {"file-4"} for targets in transfer_targets))
            self.assertFalse(any("file-1" in targets or "file-2" in targets for targets in transfer_targets[-6:]))
            accepted_success = (accepted / "SUCCESS").read_bytes()
            with patch.object(sop, "GDCClient", side_effect=AssertionError("network")):
                self.assertEqual(sop.main(["TCGA-BRCA"]), 3)
            self.assertEqual((accepted / "SUCCESS").read_bytes(), accepted_success)
            self.assertNotIn("Inherited repair", (accepted / "README.md").read_text())
            for inputs in (["2", "3", "1", "P"], ["2", "3", "1", "P"]):
                self.assertNotIn("Inherited repair", self.run_four(client, inputs))
                self.assertNotIn("Inherited repair", (accepted / "README.md").read_text())

    def assert_repaired_cells(self, root, templates):
        # Manual .12g log2(x+1) oracle for the retained TSV inputs, independent of the engine.
        display = {"1": "1", "2": "1.58496250072", "3": "2", "4": "2.32192809489", "0": "0", "NA": "NA"}
        truth = {}
        for number in range(1, 5):
            name = f"TCGA-c1-0{number}A"
            with (templates / f"file-{number}.tsv").open() as handle:
                rows = csv.reader(handle, delimiter="\t")
                truth[name] = {r[0]: (r[3], display[r[8]]) for r in rows if r[0].startswith("ENSG")}
        for scope in ("all_samples_all_genes", "primary_protein_coding"):
            for index, measure in enumerate(("unstranded_raw_counts", "log2_fpkm_uq_plus_1")):
                path = root / "03_expression" / f"TCGA_BRCA_{scope}_{measure}.tsv"
                with path.open() as handle, sop.GENCODE_RESOURCE.open() as reference:
                    rows = csv.reader(handle, delimiter="\t")
                    genes = csv.reader(reference, delimiter="\t")
                    self.assertEqual(next(rows), next(genes) + sorted(truth))
                    for gene in genes:
                        if scope.startswith("primary") and gene[4] != "protein_coding":
                            continue
                        expected = [truth[name].get(gene[0], ("NA", "NA"))[index] for name in sorted(truth)]
                        self.assertEqual(next(rows), gene + expected)
                    self.assertIsNone(next(rows, None))

    def run_four(self, client, inputs, failures="", expected=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, {"FAKE_FAIL_ID": failures}), patch.object(sop, "GDCClient", return_value=client), \
                patch.object(sop, "input", side_effect=inputs), redirect_stdout(stdout), redirect_stderr(stderr):
            self.assertEqual(sop.main(["TCGA-BRCA"]), expected, stderr.getvalue())
        if expected:
            self.assertNotIn("[SUCCESS]", stdout.getvalue())
        return stderr.getvalue() if expected else stdout.getvalue()

    def test_mixed_repairs_warn_only_for_inherited_columns(self):
        with self.four_samples() as (home, client, log, templates):
            root = sop.output_root(home, "TCGA-BRCA")
            # Simulate older provenance without changing a single value.
            # Even a non-NA column needs verification when its origin is uncertain.
            with patch.object(sop, "VERSION", "1.2.1"), \
                    patch.object(sop, "REPAIR_TRANSFER_REASON", "md5_size_validated_repair"):
                self.run_four(client, ["3", "2", "P"], "file-3,file-4")
                self.run_four(client, ["P"], "file-4")
            attempts = log.read_bytes()
            stdout = self.run_four(client, ["P"])
            self.assertEqual(log.read_bytes()[len(attempts):], b"file-4\n")
            self.assert_repaired_cells(root, templates)
            for output in (stdout, (root / "README.md").read_text()):
                self.assertIn("Inherited repair warning", output)
                self.assertIn("TCGA-c1-03A", output)
                self.assertNotIn("TCGA-c1-04A", output)
                self.assertIn("Pause", output)
            self.assertIn("status=COMPLETE", (root / "SUCCESS").read_text())
            for gene_type in ("3", "3", "2"):
                stdout = self.run_four(client, ["2", gene_type, "1", "P"])
                for output in (stdout, (root / "README.md").read_text()):
                    self.assertIn("TCGA-c1-03A", output)
                    self.assertNotIn("TCGA-c1-04A", output)
            self.assert_repaired_cells(root, templates)

    def test_corrected_rounds_on_an_old_acquisition_stay_clear(self):
        with self.four_samples() as (home, client, log, templates):
            root = sop.output_root(home, "TCGA-BRCA")
            with patch.object(sop, "VERSION", "1.2.1"):
                self.run_four(client, ["3", "2", "P"], "file-3,file-4")
            self.run_four(client, ["P"], "file-4")
            self.run_four(client, ["P"])
            self.assert_repaired_cells(root, templates)
            calls = log.read_bytes()
            for inputs in (["1", "1", "1", "P"], ["2", "3", "1", "P"], ["2", "3", "1", "P"], ["2", "2", "1", "P"]):
                self.assertNotIn("Inherited repair", self.run_four(client, inputs))
                self.assertNotIn("Inherited repair", (root / "README.md").read_text())
            self.assertEqual(log.read_bytes(), calls)

    def test_unversioned_recovery_needs_linked_evidence_after_reuse(self):
        with self.four_samples() as (home, client, log, templates):
            root = sop.output_root(home, "TCGA-BRCA")
            with patch.object(sop, "VERSION", "1.2.1"):
                self.run_four(client, ["3", "2", "P"], "file-4")
            # First reviewed 1.2.2dev wrote the corrected request fingerprint
            # before column-level producer versions were available.
            with patch.object(sop, "REPAIR_TRANSFER_REASON", "md5_size_validated_repair"):
                self.run_four(client, ["P"])
            for _ in range(2):
                self.assertNotIn("Inherited repair", self.run_four(client, ["2", "3", "1", "P"]))
            paths = sop.output_paths(root, "TCGA-BRCA")
            record = json.loads(paths["repair_record"].read_text())
            manifest = json.loads(paths["run_manifest"].read_text())
            marker = paths["success"].read_bytes()
            for mismatch in ({"repair_run_id": "other"}, {"newly_successful_sample_ids": []},
                             {"request_fingerprint": manifest["resume_fingerprint"]}):
                sop.json_dump(paths["repair_record"], {**record, **mismatch})
                stdout = self.run_four(client, ["1", "1", "1", "P"])
                self.assertIn("TCGA-c1-04A", stdout)
                self.assertEqual(paths["success"].read_bytes(), marker)

    def test_unresolved_tie_is_explained_outside_the_planned_set(self):
        with self.four_samples() as (home, client, log, templates):
            collection = client.collection
            files = collection("files", {}, None)[0]
            files.append(dict(files[0], file_id="same-aliquot", file_name="other.tsv"))
            client.collection = lambda key, *a, **kw: (files, []) if key == "files" else collection(key, *a, **kw)
            self.run_four(client, ["1", "1", "P"])
            root = sop.output_root(home, "TCGA-BRCA")
            manifest = json.loads((root / "08_manifest/run_manifest.json").read_text())
            self.assertEqual(manifest["planned_sample_ids"], ["sample-2", "sample-3", "sample-4"])
            self.assertEqual(manifest["status"], "COMPLETE")
            self.assertIn("Unresolved replicate ties excluded 1", (root / "README.md").read_text())

    def test_late_matrix_edit_prevents_repair_publication(self):
        with self.four_samples() as (home, client, log, templates):
            self.run_four(client, ["3", "2", "P"], "file-3,file-4")
            root = sop.output_root(home, "TCGA-BRCA")
            display = sop.output_paths(root, "TCGA-BRCA")["canonical_display"]
            marker = (root / "SUCCESS").read_bytes()

            def edit_during_confirmation(*args):
                data = display.read_text()
                self.assertIn("\t1\t1.58496250072\n", data)
                display.write_text(data.replace("\t1\t1.58496250072\n", "\t9\t1.58496250072\n"))
                return True

            with patch.object(sop, "confirm_proceed", side_effect=edit_during_confirmation):
                self.assertIn("artifact_checksums", self.run_four(client, ["P"], expected=1))
            self.assertEqual(marker, (root / "SUCCESS").read_bytes())
            self.assertIn("\t9\t1.58496250072\n", display.read_text())

    def test_live_staging_has_one_writer_through_publication(self):
        import subprocess

        with self.four_samples() as (home, client, log, templates):
            root = sop.output_root(home, "TCGA-BRCA")
            dump = sop.json_dump
            other = """
from test_sop_gdc_001 import *
t = ContractTests()
with t.four_samples() as (_, client, *other), patch.object(Path, 'home', return_value=Path(sys.argv[1])):
    with patch.object(sop, 'GDCClient', return_value=client), patch.object(sop, 'input', side_effect=['P']):
        sys.exit(sop.main(['TCGA-BRCA']))
"""
            for repair in (False, True):
                observed = []

                def competing_writer(path, value):
                    if not observed and path.name == "transfer_attempts.json":
                        result = subprocess.run([sys.executable, "-B", "-c", other, str(home)],
                                                cwd=ROOT / "tests", capture_output=True, text=True, timeout=30)
                        observed.append(result.returncode)
                        self.assertIn("staging_busy", result.stderr, result.stdout + result.stderr)
                    return dump(path, value)

                with patch.object(sop, "json_dump", side_effect=competing_writer):
                    if repair:
                        self.run_four(client, ["P"])
                    else:
                        self.run_four(client, ["3", "2", "P"], "file-3,file-4")
                self.assertEqual(observed, [3])
                self.assertIn("status=" + ("COMPLETE" if repair else "PARTIAL"), (root / "SUCCESS").read_text())
                sop.verify_published(root, "TCGA-BRCA")
                self.assertFalse((root.parent / "_run_records").exists())

    def test_corrupt_repair_is_refused_and_local_resume_is_truthful(self):
        with self.four_samples() as (home, client, log, templates):
            self.run_four(client, ["3", "2", "P"], "file-3,file-4")
            root = sop.output_root(home, "TCGA-BRCA")
            before = sop.accepted_tree_identity(root)
            for function in ("combine_matrix", "derive_matrix"):
                real = getattr(sop, function)

                def corrupt(source, destination, *args):
                    real(source, destination, *args)
                    if "log2" in destination.name:
                        data = destination.read_text()
                        self.assertIn("\t2\t2.32192809489\n", data)
                        destination.write_text(data.replace("\t2\t2.32192809489\n", "\t99\t2.32192809489\n", 1))

                with patch.object(sop, function, side_effect=corrupt):
                    self.assertIn("repair_values", self.run_four(client, ["P"], expected=1))
                self.assertEqual(sop.accepted_tree_identity(root), before)
                sop.verify_published(root, "TCGA-BRCA")
            history = log.read_bytes()
            self.run_four(client, ["P"])
            self.assertEqual(log.read_bytes(), history)
            self.assert_repaired_cells(root, templates)
            self.assert_transfer_evidence(root, 0, 2)

    def assert_transfer_evidence(self, root, calls, local):
        paths = sop.output_paths(root, "TCGA-BRCA")
        m = json.loads(paths["run_manifest"].read_text())
        self.assertEqual(m["source_cleanup_status"], "PASS")
        self.assertIn(f"download calls this run: {calls}. Verified local sources reused: {local}.", m["download_backend"])
        for path in (paths["log"], paths["validation"], root / "README.md"):
            self.assertIn(m["download_backend"], path.read_text())
        self.assertIn("source cleanup PASS", paths["log"].read_text())
        self.assertFalse((root / "verified_sources").exists())
        self.assertFalse(list(root.glob("download_attempt_*")) + list(root.glob("chunk_*.tsv")))
        sop.verify_published(root, "TCGA-BRCA")

    def test_cleanup_residue_blocks_fresh_and_repair_publication(self):
        with self.four_samples() as (home, client, log, templates):
            root = sop.output_root(home, "TCGA-BRCA")
            remove = shutil.rmtree

            def keep_sources(path, *args, **kwargs):
                if Path(path).name != "verified_sources":
                    return remove(path, *args, **kwargs)

            for repair in (False, True):
                if repair:
                    self.run_four(client, ["3", "2", "P"], "file-3,file-4")
                    before = sop.accepted_tree_identity(root)
                    self.assert_transfer_evidence(root, 3, 0)
                with patch.object(shutil, "rmtree", side_effect=keep_sources):
                    self.assertIn("source_cleanup", self.run_four(client, ["P"] if repair else ["3", "2", "P"], expected=1))
                if repair:
                    self.assertEqual(sop.accepted_tree_identity(root), before)
                    sop.verify_published(root, "TCGA-BRCA")
                else:
                    self.assertFalse(root.exists())
                records = list((root.parent / "_run_records").glob("*/run_record.json"))
                self.assertEqual(len(records), int(repair) + 1)
                for record in records:
                    failure = json.loads(record.read_text())
                    self.assertEqual(failure["error_code"], "source_cleanup")
                    self.assertEqual(failure["resume_eligibility"], "NO")
                    candidate = root.parent / failure["candidate_or_staging_ref"]
                    self.assertTrue((candidate / "verified_sources").is_dir())
                    self.assertFalse((candidate / "SUCCESS").exists())
            self.run_four(client, ["P"])
            self.assert_repaired_cells(root, templates)

    def test_remaining_chunk_or_download_directory_is_a_cleanup_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "staging"
            sop.make_tree(root)
            for name in ("chunk_1_1.tsv", "download_attempt_2_1"):
                residual = root / name
                residual.touch()
                with patch.object(Path, "unlink"), self.assertRaises(sop.TechnicalError) as failure:
                    sop.cleanup_transfer(root)
                self.assertEqual(failure.exception.error_code, "source_cleanup")
                residual.unlink()

    def test_exhausted_cycle_preserves_evidence_and_next_request_can_recover(self):
        with self.four_samples() as (home, client, log, templates):
            root = sop.output_root(home, "TCGA-BRCA")
            self.run_four(client, ["3", "2", "P"], "file-1,file-2,file-3,file-4", expected=1)
            self.assertEqual(len(log.read_text().splitlines()), 3)
            self.assertFalse(root.exists())
            self.run_four(client, ["3", "2", "P"], "file-3,file-4")
            before = sop.accepted_tree_identity(root)
            self.run_four(client, ["P"], "file-3,file-4", expected=1)
            self.assertEqual(sop.accepted_tree_identity(root), before)
            self.assertEqual(len(list(root.parent.glob(".*.failed/transfer_attempts.json"))), 2)
            self.run_four(client, ["P"])
            self.assert_repaired_cells(root, templates)

    def test_fresh_resume_checks_transfer_targets_and_local_sources(self):
        with self.four_samples() as (home, client, log, templates):
            with patch.object(sop, "verify_sources", side_effect=KeyboardInterrupt):
                self.run_four(client, ["3", "2", "P"], expected=3)
            root = sop.output_root(home, "TCGA-BRCA")
            plan = next(root.parent.glob(".*.staging/resume_plan.json"))
            original = plan.read_bytes()
            altered = json.loads(original)
            altered["metadata"]["selected_files"]["file-1"]["md5sum"] = "0" * 32
            sop.json_dump(plan, altered)
            self.assertIn("UNSAFE_REFUSE", self.run_four(client, [], expected=3))
            plan.write_bytes(original)
            self.run_four(client, ["P"])
            self.assert_transfer_evidence(root, 0, 4)
            self.assert_repaired_cells(root, templates)

    def test_fresh_publication_interruption_restores_absence(self):
        with self.four_samples() as (home, client, log, templates):
            with patch.object(sop, "verify_published", side_effect=KeyboardInterrupt):
                self.run_four(client, ["3", "2", "P"], expected=3)
            root = sop.output_root(home, "TCGA-BRCA")
            self.assertFalse(root.exists())
            self.assertEqual(sop.classify_local_state(root.parent, "TCGA-BRCA").outcome, "NEW")

    def test_conflicting_lineages_duplicate_files_and_annotation_nonidentity(self):
        c = case("c1", "CASE-1", [sample("c1", "01A"), sample("c1", "02A")])
        other = case("c2", "CASE-2", [sample("c2", "11A", sample_id=c["samples"][0]["sample_id"], tissue="Normal")])
        for files in ([expression_file(other)], [expression_file(c), expression_file(c, (1,))]):
            with self.assertRaises(sop.ReviewError):
                sop.build_disposition("TCGA-BRCA", [c], files, [])
        for entity, disposition in (("Tumor", "ACCEPTED"), ("c1", "EXCLUDED")):
            redaction = annotation("c1", entity, "test", classification="Redaction")
            rows = sop.build_disposition("TCGA-BRCA", [c], [expression_file(c)], [redaction])[1]
            self.assertEqual(rows[0]["disposition"], disposition)

    def test_incomplete_or_ambiguous_lineage_refuses_before_transfer(self):
        for mode in ("missing_type", "shared_aliquot", "other_project", "missing_analyte", "different_portion"):
            with self.subTest(mode=mode), self.four_samples() as (home, client, log, templates):
                files = client.collection("files", {}, None)[0]
                target = files[1]["cases"][0]["samples"][0]
                if mode == "missing_type":
                    del target["sample_type"]
                elif mode == "shared_aliquot":
                    target["portions"] = copy.deepcopy(files[0]["cases"][0]["samples"][0]["portions"])
                elif mode == "other_project":
                    files[1]["cases"].append({"project": {"project_id": "TCGA-ACC"}})
                else:
                    files[1]["cases"][0]["samples"][0] = target = copy.deepcopy(target)
                    if mode == "missing_analyte":
                        del target["portions"][0]["analytes"][0]["analyte_id"]
                    else:
                        target["portions"][0]["portion_id"] = "other"
                self.assertIn("file_identity_conflict", self.run_four(client, [], expected=3))
                self.assertFalse(log.exists())
                self.assertFalse(sop.output_root(home, "TCGA-BRCA").exists())

    def test_frozen_target_eligibility_and_lineage_are_checked_before_repair(self):
        with self.four_samples() as (home, client, log, templates):
            self.run_four(client, ["3", "2", "P"], "file-3,file-4")
            root = sop.output_root(home, "TCGA-BRCA")
            before = sop.accepted_tree_identity(root)
            calls = log.read_bytes()
            target = client.collection("files", {}, None)[0][2]
            for obj, field, replacement in ((target, "access", "controlled"),
                                             (target["cases"][0]["samples"][0], "sample_id", "other")):
                with patch.dict(obj, {field: replacement}):
                    self.assertIn("repair_target_identity", self.run_four(client, [], expected=1))
                self.assertEqual(log.read_bytes(), calls)
                self.assertEqual(sop.accepted_tree_identity(root), before)

    def test_metadata_examination_is_deterministic_and_does_not_build_manifest(self):
        c = case("c1", "CASE-1", [sample("c1")])
        f = expression_file(c)
        status = {"data": {"data_release_version": {"major": 46, "minor": 0, "release_date": "2026-08-10"}, "status": "OK", "tag": "8.5.0", "commit": "commit"}}

        class FakeClient:
            def status(self):
                return status, {"path": "status"}

            def project(self, project_id):
                return {"data": {"project_id": project_id, "name": "Breast", "state": "open", "released": True, "program": {"name": "TCGA", "program_id": "program"}}}, {"path": "projects/" + project_id}

            def collection(self, endpoint, filters, fields, **kwargs):
                if endpoint == "projects":
                    return ([{"project_id": "TCGA-BRCA", "name": "Breast", "state": "open", "released": True, "program": {"name": "TCGA"}}], [])
                if endpoint == "cases":
                    return ([c], [])
                if endpoint == "files":
                    return ([f], [])
                if endpoint == "annotations":
                    return ([], [])
                raise AssertionError(endpoint)

            def manifest(self, ids):
                raise AssertionError("metadata examination must not request GDC manifest")

        with tempfile.TemporaryDirectory() as directory:
            result = sop.examine_tcga_projects(FakeClient(), Path(directory) / "examination")
            self.assertEqual(result["evidence"]["project_ids"], ["TCGA-BRCA"])
            self.assertTrue(result["evidence"]["query"]["metadata_only"])
            self.assertFalse(result["evidence"]["query"]["dtt_called"])
            self.assertFalse(result["evidence"]["query"]["api_data_endpoint_called"])

    def test_streaming_matrix_preserves_axis_and_removes_blocks(self):
        genes = [{"gdc_gene_id": "ENSG00000000001.1", "official_gene_symbol": "GENE1", "entrez_gene_id": "NA", "ensembl_gene_id": "ENSG00000000001", "gene_type": "protein_coding"}]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_a = root / "a.tsv"; source_b = root / "b.tsv"
            source_a.write_text(star_text(rows=[("ENSG00000000001.1", "", "", "1", "1.0")]), encoding="utf-8")
            source_b.write_text(star_text(rows=[("ENSG00000000001.1", "", "", "2", "2.0")]), encoding="utf-8")
            output = root / "matrix.tsv"
            sop.build_matrix(output, {"a": source_a, "b": source_b}, [{"selected_file_id": "a", "sample_submitter_id": "TCGA-X-01A"}, {"selected_file_id": "b", "sample_submitter_id": "TCGA-X-02A"}], genes, False)
            self.assertEqual(output.read_text(encoding="utf-8").splitlines()[1].split("\t")[-2:], ["1", "2"])
            self.assertEqual(list(root.glob(".*matrix_block_*")), [])

    def test_output_schema_and_noreplace(self):
        paths = sop.output_paths(Path("/tmp/root"), "TCGA-BRCA")
        self.assertTrue(paths["canonical_raw"].name.startswith("TCGA_BRCA_"))
        self.assertEqual(paths["canonical_raw"].suffix, ".tsv")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, target = root / "source", root / "target"
            source.mkdir(); target.mkdir()
            marker = target / "keep"; marker.write_text("user", encoding="utf-8")
            with self.assertRaises(sop.ReviewError):
                sop.rename_noreplace(source, target)
            self.assertTrue(source.exists())
            self.assertEqual(marker.read_text(encoding="utf-8"), "user")

    def test_cli_contract(self):
        version = io.StringIO()
        help_text = io.StringIO()
        with patch.object(Path, "cwd", return_value=Path.home()):
            with redirect_stdout(version):
                self.assertEqual(sop.main(["--version"]), 0)
            with redirect_stdout(help_text):
                self.assertEqual(sop.main(["--help"]), 0)
        self.assertEqual(version.getvalue(), f"SOP-GDC-001 {sop.VERSION}\n")
        self.assertIn("SOP-GDC-001 --list", help_text.getvalue())
        self.assertIn("Downloaded: n/m samples", help_text.getvalue())
        self.assertIn("WSL2 x86_64 Linux only", help_text.getvalue())
        self.assertIn("not qualified for macOS", help_text.getvalue())
        self.assertIn("supported_platforms describe runtime dispatch only", help_text.getvalue())
        self.assertIn("SOP-GDC-001 <PROJECT_ID>", help_text.getvalue())
        self.assertNotIn("supersede-partial", help_text.getvalue())
        self.assertEqual(sop.main([]), 2)
        self.assertEqual(sop.main(["BRCA"]), 2)

    def test_release_identity_is_consistent_across_authorities(self):
        dtt_paths = {"wsl2-x86_64": ROOT / "unused-wsl-dtt", "macos-arm64": ROOT / "unused-mac-dtt"}
        engine = f"SOP_GDC_001_v{sop.VERSION}.py"
        self.assertEqual((ROOT / "VERSION").read_text(encoding="ascii"), f"{sop.VERSION}\n")
        self.assertEqual(sop.VERSION, "1.2.2")
        self.assertEqual(life.VERSION, sop.VERSION)
        self.assertEqual(builder.VERSION, sop.VERSION)
        self.assertEqual(builder.ARCHIVE_ROOT, f"SOP-GDC-001-v{sop.VERSION}")
        self.assertIn("1.2.1", life.SUPPORTED_MANIFEST_PREDECESSORS)
        self.assertIn("1.2.1", sop.ACCEPTED_RESULT_VERSIONS)
        self.assertIn("1.2.1", sop.REUSABLE_CORE_VERSIONS)
        self.assertIn("1.2.0", life.SUPPORTED_MANIFEST_PREDECESSORS)
        self.assertIn("1.2.0", sop.ACCEPTED_RESULT_VERSIONS)
        self.assertIn("1.2.0", sop.REUSABLE_CORE_VERSIONS)
        self.assertEqual(sop.RELEASE_ROOT / engine, ROOT / engine)
        output_paths = [path for path, _, _ in builder.output_files(ROOT, dtt_paths)]
        self.assertIn(f"engine/{engine}", output_paths)
        self.assertIn("engine/python/platform_runtime.py", output_paths)
        self.assertIn("lifecycle/sop_gdc_lifecycle.py", output_paths)
        self.assertIn(f"engine/{engine}", (ROOT / "SOP-GDC-001").read_text(encoding="utf-8"))
        self.assertIn(sop.VERSION, sop.HELP_TEXT)
        for text in (sop.HELP_TEXT, (ROOT / "README.md").read_text(encoding="utf-8")):
            examples = [line for line in text.splitlines() if "SOP-GDC-001 --upgrade --from " in line]
            self.assertTrue(examples)
            for example in examples:
                self.assertEqual(Path(example.split()[-1].strip('"')).name, builder.ARCHIVE_NAME)
        # Help states the actual entry locations (D3), the terminal outcome
        # distinction including pre-execution cancellation (D4), and the real
        # interpreter choices (D5).
        self.assertIn("./SOP-GDC-001 --install", sop.HELP_TEXT)
        self.assertIn("first upgrade run from the extracted bundle root", sop.HELP_TEXT)
        self.assertIn("Cancelled and STOPPED_FOR_REVIEW without", sop.HELP_TEXT)
        self.assertIn("/usr/bin/python3", sop.HELP_TEXT)
        self.assertNotIn("first PATH result", sop.HELP_TEXT)
        self.assertNotIn("Install, upgrade, status, rollback and uninstall use the installed launcher", sop.HELP_TEXT)

    def test_removed_option_and_list_conflicts_are_pre_network(self):
        for args in (("TCGA-OV", "--list"), ("--list", "TCGA-OV"), ("TCGA-OV", "--supersede-partial")):
            stderr = io.StringIO()
            with patch.object(sop, "list_current_tcga_projects", side_effect=AssertionError("network")), patch.object(sop, "execute_run", side_effect=AssertionError("execution")), redirect_stderr(stderr):
                self.assertEqual(sop.main(list(args)), 2)
            self.assertNotIn("Traceback", stderr.getvalue())

    def test_dynamic_list_is_current_sorted_and_side_effect_free(self):
        status = {"data": {"data_release_version": {"major": 47, "minor": 1, "release_date": "2026-08-28"}, "status": "OK", "tag": "9.0.0", "commit": "live"}}
        rows = [
            {"project_id": "TCGA-ZZZ", "name": "Official Z", "program": {"name": "TCGA"}},
            {"project_id": "TCGA-AAA", "name": "Official A", "program": {"name": "TCGA"}},
        ]

        class FakeClient:
            def __init__(self):
                self.filters = None

            def status(self):
                return status, {"path": "status"}

            def collection(self, endpoint, filters, fields, **kwargs):
                self.filters = (endpoint, filters, fields, kwargs)
                return rows, [{"page": 1}, {"page": 2}]

        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            client = FakeClient()
            stdout = io.StringIO()
            with patch.object(Path, "home", return_value=home), redirect_stdout(stdout):
                self.assertEqual(sop.list_current_tcga_projects(client), 0)
            output = stdout.getvalue()
            self.assertIn("Current TCGA projects: 2", output)
            self.assertIn("GDC release: 47.1", output)
            self.assertIn(f"{'TCGA-AAA':<10}  Official A", output)
            self.assertIn(f"{'TCGA-ZZZ':<10}  Official Z", output)
            self.assertLess(output.index("TCGA-AAA"), output.index("TCGA-ZZZ"))
            header = next(line for line in output.splitlines() if line.startswith("PROJECT ID"))
            row = next(line for line in output.splitlines() if line.startswith("TCGA-AAA"))
            self.assertEqual(header.index("PROJECT NAME"), row.index("Official A"))
            self.assertTrue(output.endswith("Run a project with:\nSOP-GDC-001 TCGA-OV\n"))
            self.assertEqual(client.filters[0], "projects")
            self.assertEqual(client.filters[1], sop.TCGA_PROJECT_FILTER)
            self.assertEqual(list(home.rglob("*")), [])

    def test_dynamic_list_fails_closed_without_partial_output(self):
        status = {"data": {"data_release_version": {"major": 47, "minor": 1, "release_date": "2026-08-28"}, "status": "OK", "tag": "9.0.0", "commit": "live"}}

        class FakeClient:
            def status(self):
                return status, {}

            def collection(self, endpoint, filters, fields, **kwargs):
                return ([{"project_id": "TCGA-AAA", "name": "A", "program": {"name": "TCGA"}}, {"project_id": "TCGA-AAA", "name": "Different", "program": {"name": "TCGA"}}], [])

        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            with self.assertRaises(sop.TechnicalError):
                sop.list_current_tcga_projects(FakeClient())
        self.assertEqual(stdout.getvalue(), "")
        self.assertNotIn("Current TCGA projects", stderr.getvalue())

    def test_dynamic_list_reads_all_pages_before_printing(self):
        status = {"data": {"data_release_version": {"major": 47, "minor": 1, "release_date": "2026-08-28"}, "status": "OK", "tag": "9.0.0", "commit": "live"}}

        class Response:
            status = 200
            headers = {}

            def __init__(self, value):
                self.value = json.dumps(value).encode("utf-8")

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return self.value

        class Opener:
            def __init__(self):
                self.offsets = []

            def __call__(self, request, timeout):
                from urllib.parse import parse_qs, urlparse
                parsed = parse_qs(urlparse(request.full_url).query)
                if request.full_url.endswith("/status"):
                    return Response(status)
                offset = int(parsed["from"][0])
                self.offsets.append(offset)
                pages = {0: [{"project_id": "TCGA-AAA", "name": "A", "program": {"name": "TCGA"}}], 1: [{"project_id": "TCGA-ZZZ", "name": "Z", "program": {"name": "TCGA"}}]}
                return Response({"data": {"hits": pages[offset], "pagination": {"total": 2, "count": 1}}})

        opener = Opener()
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(sop.list_current_tcga_projects(sop.GDCClient(opener=opener)), 0)
        self.assertEqual(opener.offsets, [0, 1])
        self.assertEqual(stdout.getvalue().count("TCGA-"), 3)

    def transfer_fixture(self, root, count):
        source_dir = root / "templates"
        source_dir.mkdir()
        selected = {}
        for index in range(count):
            name = f"file-{index}.tsv"
            content = f"source-{index}".encode()
            (source_dir / name).write_bytes(content)
            selected[f"id-{index}"] = {"file_name": name, "md5sum": hashlib.md5(content).hexdigest(), "file_size": str(len(content))}
        fake = root / "gdc-client"
        fake.write_text("#!/usr/bin/env python3\nimport csv, os, shutil, sys\nfrom pathlib import Path\nif sys.argv[1] == '--version': print('2.3'); raise SystemExit(0)\nmanifest = Path(sys.argv[sys.argv.index('--manifest') + 1])\ndest = Path(sys.argv[sys.argv.index('--dir') + 1])\nfor row in csv.DictReader(manifest.open(), delimiter='\\t'):\n    target = dest / row['id'] / row['filename']; target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(Path(os.environ['TRANSFER_TEMPLATES']) / row['filename'], target)\n", encoding="utf-8")
        fake.chmod(0o755)
        return selected, fake, source_dir

    def run_transfer(self, root, count):
        selected, fake, source_dir = self.transfer_fixture(root, count)
        staging = root / "staging"
        staging.mkdir()
        stdout = io.StringIO()
        with patch.object(sop, "DTT_TEST_PATH", fake), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(fake.read_bytes()).hexdigest()), patch.dict(os.environ, {"TRANSFER_TEMPLATES": str(source_dir)}), redirect_stdout(stdout):
            paths, _, _, _, _, _ = sop.transfer_files(staging, selected, [])
        lines = [line for line in stdout.getvalue().splitlines() if line.startswith("Downloaded:")]
        return lines, paths

    def test_progress_counts_real_samples_at_50_interval_and_final(self):
        self.assertEqual(sop.CHUNK_SIZE, 50)
        with tempfile.TemporaryDirectory() as directory:
            lines, paths = self.run_transfer(Path(directory), 101)
            self.assertEqual(lines, ["Downloaded: 50/101 samples", "Downloaded: 100/101 samples", "Downloaded: 101/101 samples"])
            self.assertEqual(len(paths), 101)
        with tempfile.TemporaryDirectory() as directory:
            lines, _ = self.run_transfer(Path(directory), 3)
            self.assertEqual(lines, ["Downloaded: 3/3 samples"])
        with tempfile.TemporaryDirectory() as directory:
            lines, _ = self.run_transfer(Path(directory), 100)
            self.assertEqual(lines, ["Downloaded: 50/100 samples", "Downloaded: 100/100 samples"])

    def test_interrupt_reports_known_progress_and_reuse_line(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selected, fake, source_dir = self.transfer_fixture(root, 2)
            staging = root / "staging"
            (staging / "verified_sources").mkdir(parents=True)
            shutil.copyfile(source_dir / "file-0.tsv", staging / "verified_sources" / "id-0")
            log_lines: list[str] = []
            stdout = io.StringIO()
            real_run = sop.subprocess.run

            def interrupted_run(command, *args, **kwargs):
                if "download" in command:
                    raise KeyboardInterrupt
                return real_run(command, *args, **kwargs)

            with patch.object(sop, "DTT_TEST_PATH", fake), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(fake.read_bytes()).hexdigest()), patch.dict(os.environ, {"TRANSFER_TEMPLATES": str(source_dir)}), patch.object(sop.subprocess, "run", side_effect=interrupted_run), redirect_stdout(stdout):
                with self.assertRaises(KeyboardInterrupt):
                    sop.transfer_files(staging, selected, log_lines)
            text = stdout.getvalue()
            self.assertIn("Reused: 1/2 samples were already verified", text)
            self.assertIn("Downloaded: 1/2 samples", text)
            self.assertNotIn("Downloaded: 2/2", text)
            self.assertTrue(any("resumed validated sources=1" in line for line in log_lines))

    def test_retry_attempts_do_not_double_count_progress(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source_dir = root / "templates"
            source_dir.mkdir()
            selected = {}
            for index in range(2):
                name = f"file-{index}.tsv"
                content = f"source-{index}".encode()
                (source_dir / name).write_bytes(content)
                selected[f"id-{index}"] = {"file_name": name, "md5sum": hashlib.md5(content).hexdigest(), "file_size": str(len(content))}
            counter = root / "calls"
            fake = root / "gdc-client"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import csv, os, shutil, sys\n"
                "from pathlib import Path\n"
                "if sys.argv[1] == '--version': print('2.3'); raise SystemExit(0)\n"
                "counter = Path(os.environ['TRANSFER_COUNTER'])\n"
                "count = int(counter.read_text()) + 1 if counter.exists() else 1\n"
                "counter.write_text(str(count))\n"
                "manifest = Path(sys.argv[sys.argv.index('--manifest') + 1])\n"
                "dest = Path(sys.argv[sys.argv.index('--dir') + 1])\n"
                "for row in csv.DictReader(manifest.open(), delimiter='\\t'):\n"
                "    if count == 1 and row['id'] == 'id-1': continue\n"
                "    target = dest / row['id'] / row['filename']; target.parent.mkdir(parents=True, exist_ok=True)\n"
                "    shutil.copyfile(Path(os.environ['TRANSFER_TEMPLATES']) / row['filename'], target)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            staging = root / "staging"
            staging.mkdir()
            stdout = io.StringIO()
            with patch.object(sop, "DTT_TEST_PATH", fake), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(fake.read_bytes()).hexdigest()), patch.dict(os.environ, {"TRANSFER_TEMPLATES": str(source_dir), "TRANSFER_COUNTER": str(counter)}), redirect_stdout(stdout):
                paths, attempts, _, _, _, _ = sop.transfer_files(staging, selected, [])
            self.assertEqual(len(paths), 2)
            self.assertEqual(len(attempts), 3)
            lines = [line for line in stdout.getvalue().splitlines() if line.startswith("Downloaded:")]
            self.assertEqual(lines, ["Downloaded: 2/2 samples"])

    def test_preflight_omits_full_gene_type_expansion(self):
        metadata = SimpleNamespace(
            project_id="TCGA-BRCA",
            state={"data_release_version": "46.0"},
            sample_rows=[{"disposition": "ACCEPTED", "tissue_type": "Tumor", "tumor_descriptor": "Primary"}],
            selected_files={"file-0": {}},
            selected_source_bytes=1,
        )
        lines = sop.preflight_lines(metadata, Path("/tmp/out"))
        self.assertFalse(any("Exact gene types" in line for line in lines))
        self.assertTrue(any("Scope counts" in line for line in lines))

    def test_resumed_verified_sources_are_counted_once_as_reuse(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            selected, fake, source_dir = self.transfer_fixture(root, 51)
            staging = root / "staging"
            (staging / "verified_sources").mkdir(parents=True)
            for index in range(51):
                shutil.copyfile(source_dir / f"file-{index}.tsv", staging / "verified_sources" / f"id-{index}")
            log_lines: list[str] = []
            stdout = io.StringIO()
            with patch.object(sop, "DTT_TEST_PATH", fake), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(fake.read_bytes()).hexdigest()), patch.dict(os.environ, {"TRANSFER_TEMPLATES": str(source_dir)}), redirect_stdout(stdout):
                paths, attempts, _, _, _, _ = sop.transfer_files(staging, selected, log_lines)
            self.assertEqual(len(paths), 51)
            self.assertEqual(len(attempts), 51)
            lines = [line for line in stdout.getvalue().splitlines() if line.startswith("Downloaded:")]
            self.assertEqual(lines, ["Downloaded: 51/51 samples"])
            self.assertTrue(any("resumed validated sources=51" in line for line in log_lines))
            self.assertTrue(all(record.get("validated") is True for record in attempts))

    def test_scope_menu_numbers_quit_retry_and_feedback(self):
        metadata = SimpleNamespace(sample_rows=[])
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            result = sop.choose_scope_and_gene(metadata, iter(["9", "All tumors", "ALL"]).__next__)
        text = stdout.getvalue()
        self.assertEqual(result, ("All tumors", "ALL"))
        self.assertIn("Sample scope or Quit [Q]:", text)
        self.assertIn("  1. All samples", text)
        self.assertIn("  5. Normal", text)
        self.assertIn("Selection:", text)
        self.assertIn("Enter a number from 1 to 5", text)
        self.assertIn("Selected sample scope: All tumors", text)
        self.assertIn("Selected gene type: All", text)
        self.assertIn("Canonical all-samples/all-genes", text)
        self.assertLess(text.index("Selected sample scope: All tumors"), text.index("Gene type or Quit [Q]:"))
        with redirect_stdout(io.StringIO()):
            self.assertIsNone(sop.choose_scope_and_gene(metadata, iter(["Q"]).__next__))
        with redirect_stdout(io.StringIO()):
            self.assertIsNone(sop.choose_scope_and_gene(metadata, lambda: (_ for _ in ()).throw(EOFError())))

    def test_gene_type_menu_mapping_and_legacy_exact_strings(self):
        metadata = SimpleNamespace(sample_rows=[])
        cases = [
            (["1", "4"], ("All samples", "miRNA")),
            (["1", "2"], ("All samples", "protein_coding")),
            (["1", "All"], ("All samples", "ALL")),
            (["1", "nope", "6"], ("All samples", "snoRNA")),
            (["1", "misc_RNA"], ("All samples", "misc_RNA")),
            (["1", "TEC"], ("All samples", "TEC")),
        ]
        for answers, expected in cases:
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                result = sop.choose_scope_and_gene(metadata, iter(answers).__next__)
            self.assertEqual(result, expected, answers)
        text = io.StringIO()
        with redirect_stdout(text):
            sop.choose_scope_and_gene(metadata, iter(["1", "4"]).__next__)
        self.assertIn("4. miRNA (GDC miRNA-seq recommended; backup only)", text.getvalue())
        self.assertIn("Or enter one exact gene_type from the current GENCODE v36 reference.", text.getvalue())

    def test_confirm_proceed_accepts_forms_and_retries(self):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            self.assertTrue(sop.confirm_proceed(iter([" P "]).__next__))
            self.assertTrue(sop.confirm_proceed(iter(["Proceed"]).__next__))
            self.assertFalse(sop.confirm_proceed(iter(["quit"]).__next__))
            self.assertFalse(sop.confirm_proceed(iter(["x", "Q"]).__next__))
        text = stdout.getvalue()
        self.assertIn("Proceed [P] / Quit [Q]", text)
        self.assertIn("Enter P or Proceed to continue, or Q or Quit to cancel.", text)
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            sop.print_cancelled()
        text = stderr.getvalue()
        self.assertIn("Cancelled: SOP-GDC-001 did not start", text)
        self.assertIn("State: STOPPED_FOR_REVIEW; user_quit", text)
        self.assertNotIn("[FAIL]", text)
        self.assertNotIn("--doctor", text)

    def test_run_readme_sections_methods_length_and_small_rna_note(self):
        genes = sop.load_gene_table()[:3] + [row for row in sop.load_gene_table() if row["gene_type"] == "miRNA"][:2]
        checks = [{"check_id": "gencode_v36_axis", "status": "PASS", "expected": "60660", "observed": "60660", "detail": "four STAR technical rows excluded"}]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = sop.output_paths(root, "TCGA-BRCA")
            for key in ("canonical_raw", "canonical_display"):
                paths[key].parent.mkdir(parents=True, exist_ok=True)
                paths[key].write_text("gdc_gene_id\tTCGA-X-01A\n", encoding="utf-8")
            metadata = SimpleNamespace(
                project_id="TCGA-BRCA",
                project={"name": "Breast Invasive Carcinoma"},
                state={"data_release_version": "46.0", "data_release_date": "2026-08-10"},
                selected_files={f"file-{index}": {} for index in range(4)},
                sample_rows=[
                    {"disposition": "ACCEPTED"}, {"disposition": "ACCEPTED"},
                    {"disposition": "ACCEPTED"}, {"disposition": "ACCEPTED"},
                    {"disposition": "EXCLUDED"},
                ],
            )
            delivered = [{"sample_submitter_id": "TCGA-X-01A"}, {"sample_submitter_id": "TCGA-X-02A"}]
            sop.write_readme(root, metadata, delivered, "All samples", "ALL", "PARTIAL", paths, [], checks, genes)
            text = (root / "README.md").read_text(encoding="utf-8")
            headings = ["## 1. Run summary", "## 2. Methods draft", "## 3. Key outputs", "## 4. Next steps", "## 5. Inputs and task scope", "## 6. Processing and interpretation", "## 7. Checks and limitations"]
            positions = [text.index(heading) for heading in headings]
            self.assertEqual(positions, sorted(positions))
            methods = text.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0]
            sentences = [part for part in methods.replace("\n", " ").split(". ") if part.strip()]
            self.assertTrue(2 <= len(sentences) <= 3, methods)
            self.assertIn("Outcome: PARTIAL", text)
            self.assertIn("permanently failed transfer", text)
            self.assertIn("**Delivered:** 2 of 4 planned samples", text)
            self.assertNotIn("run_manifest", text.split("## 4. Next steps", 1)[1])
            self.assertNotIn("Machine-readable details", text)
            # D6: a default All samples + ALL run has no generated derived pair,
            # so the report must not claim derived filtering or point the
            # researcher at a derived pair that does not exist.
            next_steps = text.split("## 4. Next steps", 1)[1].split("## 5.", 1)[0]
            self.assertNotIn("derived pair for the requested selection", next_steps.lower())
            self.assertIn("no separate derived pair was requested", next_steps.lower())
            self.assertIn("no separate derived selection was requested", text)
            self.assertIn("No separate derived filtering was requested", text.split("## 6.", 1)[1])
            self.assertNotIn("matrix organization, and derived filtering", text.split("## 6.", 1)[1])
            self.assertIn("no separate derived pair was requested", text)
            # D7: section 7 explains the recorded checks for the researcher
            # instead of dumping machine check ids and details.
            self.assertIn("| Check relevant to using this result | Observed outcome | Meaning for the researcher |", text)
            self.assertIn("| Gene-axis identity | Passed |", text)
            self.assertNotIn("empty_reserved_dirs", text)
            self.assertNotIn("no 04_scripts created", text)

            metadata.selected_files = {f"file-{index}": {} for index in range(2)}
            derived = [root / "derived_raw.tsv", root / "derived_display.tsv"]
            sop.write_readme(root, metadata, delivered, "All samples", "miRNA", "COMPLETE", paths, derived, checks, genes)
            text = (root / "README.md").read_text(encoding="utf-8")
            methods = text.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0]
            sentences = [part for part in methods.replace("\n", " ").split(". ") if part.strip()]
            self.assertTrue(2 <= len(sentences) <= 3, methods)
            self.assertIn("not equivalent to a dedicated mature small-RNA quantification", text)
            self.assertIn("independent GDC miRNA-seq", text)
            self.assertIn("Main limitation:** The miRNA derived output", text)

            derived_metadata = SimpleNamespace(
                project_id="TCGA-BRCA",
                project={"name": "Breast Invasive Carcinoma"},
                state={"data_release_version": "46.0", "data_release_date": "2026-08-10"},
                selected_files={"file-0": {}, "file-1": {}},
                sample_rows=[
                    {"disposition": "ACCEPTED", "selected_file_id": "file-0", "tissue_type": "Tumor"},
                    {"disposition": "ACCEPTED", "selected_file_id": "file-1", "tissue_type": "Tumor"},
                    {"disposition": "ACCEPTED", "tissue_type": "Normal"},
                ],
            )
            tumor_delivered = [{"sample_submitter_id": "TCGA-X-01A", "tissue_type": "Tumor"}, {"sample_submitter_id": "TCGA-X-02A", "tissue_type": "Tumor"}]
            sop.write_readme(root, derived_metadata, tumor_delivered, "All tumors", "miRNA", "COMPLETE", paths, derived, checks, genes)
            text = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("derived miRNA pair covers 2 of 2 planned sample columns in the All tumors scope", text)
            sop.write_readme(root, derived_metadata, tumor_delivered, "Normal", "miRNA", "COMPLETE", paths, derived, checks, genes)
            text = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("derived miRNA pair covers 0 of 0 planned sample columns in the Normal scope", text)
            self.assertIn("(no derived sample columns)", text)

            # A recorded check that does not pass must stay visible in the
            # researcher report instead of being flattened into a success claim.
            failing_checks = [{"check_id": "source_cleanup", "status": "FAIL", "expected": "no source/temporary objects", "observed": "FAIL", "detail": "cleanup did not complete"}]
            sop.write_readme(root, derived_metadata, tumor_delivered, "All tumors", "ALL", "COMPLETE", paths, [], failing_checks, genes)
            failed_text = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("Recorded validation checks did not pass: Temporary source cleanup", failed_text)
            self.assertIn("| Temporary source cleanup | Not passed (FAIL) |", failed_text)
            self.assertIn("Recorded observation: FAIL.", failed_text)

    def test_v10_unfinished_staging_is_refused_without_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            staging = parent / ".SOP-GDC-001_TCGA_BRCA_test.staging"
            staging.mkdir()
            metadata = sop.MetadataRun("TCGA-BRCA", {"project_id": "TCGA-BRCA"}, [], [], [], {}, {}, [], {}, {}, [], [], {}, "", [], {"data_release_version": "46.0", "data_release_date": "2026-08-10", "api_status": "OK", "api_tag": "tag", "api_commit": "commit"}, [], [])
            payload = sop.fingerprint_payload(metadata, "All samples", "ALL", "2.3.0", "macos-arm64")
            value = sop.fingerprint_from_payload(payload)
            sop.write_resume_plan(staging, metadata, "All samples", "ALL", value, payload, "2.3.0", "macos-arm64")
            plan = json.loads((staging / "resume_plan.json").read_text(encoding="utf-8"))
            plan["fingerprint_payload"]["sop_version"] = "1.0.0"
            plan["fingerprint_payload"]["schema_version"] = "1.0.0"
            plan["fingerprint"] = sop.fingerprint_from_payload(plan["fingerprint_payload"])
            (staging / "resume_plan.json").write_text(json.dumps(plan), encoding="utf-8")
            with self.assertRaises(sop.ReviewError) as context:
                sop.load_resume_staging(staging, "TCGA-BRCA")
            self.assertEqual(context.exception.error_code, "staging_identity")
            self.assertTrue((staging / "resume_plan.json").is_file())
            self.assertEqual(sop.classify_local_state(parent, "TCGA-BRCA").outcome, "UNSAFE_REFUSE")

    def test_v10_accepted_result_is_protected_and_repairable_after_upgrade(self):
        c = case("c1", "CASE-1", [sample("c1", "01A"), sample("c1", "11A", tissue="Normal", descriptor="Not Applicable")])
        reference_rows = sop.load_gene_table()[:2]
        content = star_text(rows=[(row["gdc_gene_id"], row["official_gene_symbol"], row["gene_type"], str(index + 1), str(index + 1)) for index, row in enumerate(reference_rows)]).encode("utf-8")
        files = []
        for index, sample_index in enumerate((0, 1), 1):
            file_obj = expression_file(c, sample_indexes=(sample_index,), file_id=f"file-{index}")
            file_obj["md5sum"] = hashlib.md5(content).hexdigest()
            file_obj["file_size"] = str(len(content))
            files.append(file_obj)

        class FakeClient:
            def status(self):
                return {"data": {"data_release_version": {"major": 46, "minor": 0, "release_date": "2026-08-10"}, "status": "OK", "tag": "8.5.0", "commit": "commit"}}, {"path": "status"}

            def project(self, project_id):
                return {"data": {"project_id": project_id, "name": "Fake", "state": "open", "released": True, "program": {"name": "TCGA", "program_id": "p"}}}, {"path": "projects/" + project_id}

            def collection(self, endpoint, filters, fields, **kwargs):
                if endpoint == "cases":
                    return [c], []
                if endpoint == "files":
                    requested = set(kwargs.get("target_file_ids", []))
                    if not requested and isinstance(filters, dict):
                        content = filters.get("content", {})
                        if isinstance(content, dict):
                            requested = set(content.get("value", [])) if content.get("field") == "file_id" else set()
                        elif isinstance(content, list):
                            for item in content:
                                nested_item = item.get("content", {}) if isinstance(item, dict) else {}
                                if nested_item.get("field") == "file_id":
                                    requested = set(nested_item.get("value", []))
                                    break
                    return ([row for row in files if not requested or row["file_id"] in requested], [])
                if endpoint == "annotations":
                    return [], []
                raise AssertionError(endpoint)

        def emulate_v10(accepted):
            paths = sop.output_paths(accepted, "TCGA-BRCA")
            manifest = json.loads(paths["run_manifest"].read_text(encoding="utf-8"))
            manifest["sop_version"] = "1.0.0"
            manifest["schema_version"] = "1.0.0"
            paths["run_manifest"].write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            rows = sop.artifact_rows(accepted)
            sop.write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), rows)
            paths["success"].write_text(f"status={manifest['status']}\nrun_id={manifest['run_id']}\nartifact_inventory_sha256={sop.sha256_file(paths['inventory'])}\n", encoding="utf-8")
            return manifest

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            templates = root / "fake-source"
            templates.mkdir()
            for file_obj in files:
                (templates / file_obj["file_name"]).write_bytes(content)
            fake = root / "gdc-client"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import csv, os, shutil, sys\n"
                "from pathlib import Path\n"
                "if sys.argv[1] == '--version': print('2.3'); raise SystemExit(0)\n"
                "manifest = Path(sys.argv[sys.argv.index('--manifest') + 1])\n"
                "dest = Path(sys.argv[sys.argv.index('--dir') + 1])\n"
                "failed = os.environ.get('FAKE_FAIL_ID', '')\n"
                "exit_code = 0\n"
                "for row in csv.DictReader(manifest.open(), delimiter='\\t'):\n"
                "    if row['id'] == failed: exit_code = 1; continue\n"
                "    target = dest / row['id'] / row['filename']; target.parent.mkdir(parents=True, exist_ok=True)\n"
                "    shutil.copyfile(Path(os.environ['FAKE_TEMPLATES']) / row['filename'], target)\n"
                "raise SystemExit(exit_code)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            home = root / "home"
            client = FakeClient()
            with patch.object(Path, "home", return_value=home), patch.object(sop, "DTT_TEST_PATH", fake), patch.object(sop, "DTT_TEST_SHA256", hashlib.sha256(fake.read_bytes()).hexdigest()), patch.dict(os.environ, {"FAKE_TEMPLATES": str(templates), "FAKE_FAIL_ID": "file-2"}):
                self.assertEqual(sop.execute_run("TCGA-BRCA", input_fn=iter(["1", "1", "P"]).__next__, client=client), 0)
                accepted = sop.output_root(home, "TCGA-BRCA")
                partial = emulate_v10(accepted)
                self.assertEqual(partial["status"], "PARTIAL")
                self.assertEqual(sop.classify_local_state(accepted.parent, "TCGA-BRCA").outcome, "PARTIAL_REPAIR")
                with patch.dict(os.environ, {"FAKE_FAIL_ID": ""}):
                    self.assertEqual(sop.execute_run("TCGA-BRCA", input_fn=iter(["P"]).__next__, client=client), 0)
                repaired = emulate_v10(accepted)
                self.assertEqual(repaired["status"], "COMPLETE")
                self.assertEqual(sop.classify_local_state(accepted.parent, "TCGA-BRCA").outcome, "COMPLETE_REFUSE")

    def test_local_dispatch_new_resume_and_unsafe(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            self.assertEqual(sop.classify_local_state(parent, "TCGA-BRCA").outcome, "NEW")
            staging = parent / ".SOP-GDC-001_TCGA_BRCA_test.staging"
            staging.mkdir()
            metadata = sop.MetadataRun("TCGA-BRCA", {"project_id": "TCGA-BRCA"}, [], [], [], {}, {}, [], {}, {}, [], [], {}, "", [], {"data_release_version": "46.0", "data_release_date": "2026-08-10", "api_status": "OK", "api_tag": "tag", "api_commit": "commit"}, [], [])
            payload = sop.fingerprint_payload(metadata, "All samples", "ALL", "2.3.0", "macos-arm64")
            value = sop.fingerprint_from_payload(payload)
            sop.write_resume_plan(staging, metadata, "All samples", "ALL", value, payload, "2.3.0", "macos-arm64")
            self.assertEqual(sop.classify_local_state(parent, "TCGA-BRCA").outcome, "RESUME")
            (parent / ".SOP-GDC-001_TCGA_BRCA_bad.staging").mkdir()
            self.assertEqual(sop.classify_local_state(parent, "TCGA-BRCA").outcome, "UNSAFE_REFUSE")


if __name__ == "__main__":
    unittest.main()
