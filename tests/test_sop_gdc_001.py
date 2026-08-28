import csv
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("sop_gdc_001_v0_2_0", ROOT / "SOP_GDC_001_v0.2.0.py")
assert SPEC is not None and SPEC.loader is not None
sop = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = sop
SPEC.loader.exec_module(sop)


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
            sop.derive_matrix(raw, derived, "Primary", "protein_coding", {"TCGA-X-01A"})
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
            with patch.dict(os.environ, {sop.DTT_ENV: str(path)}):
                resolved, version, arch = sop.resolve_dtt()
            self.assertEqual(resolved, path)
            self.assertEqual((version, arch), ("2.3.0", sop.platform.machine()))
            with patch.dict(os.environ, {sop.DTT_ENV: "gdc-client"}):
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
            with patch.dict(os.environ, {sop.DTT_ENV: str(fake), "TRANSFER_LOG": str(log), "TRANSFER_TEMPLATES": str(source_dir)}):
                paths, attempts, _, _, _ = sop.transfer_files(staging, selected, [])
            self.assertEqual(len(paths), 101)
            self.assertEqual(len(attempts), 101)
            self.assertEqual(log.read_text().splitlines(), ["100", "1"])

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
            with patch.dict(os.environ, {sop.DTT_ENV: str(fake)}):
                paths, attempts, _, _, _ = sop.transfer_files(staging, selected, [])
            self.assertEqual(paths, {})
            self.assertEqual([row["attempt"] for row in attempts], [1, 2, 3])
            metadata = SimpleNamespace(sample_rows=[{"selected_file_id": "id-1", "transfer_status": "PENDING", "transfer_reason": ""}], mapping_rows=[])
            delivered = sop.update_transfer_records(metadata, {}, attempts)
            self.assertEqual(delivered, [])
            self.assertEqual(metadata.sample_rows[0]["transfer_status"], "FAILED")

    def test_explicit_supersede_identity_is_read_only_and_legacy_forbidden(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            old = root / "old"; candidate = root / "candidate"
            (old / "08_manifest").mkdir(parents=True); (candidate / "08_manifest").mkdir(parents=True)
            (old / "08_manifest/run_manifest.json").write_text(json.dumps({"sop_version": "0.2.0", "schema_version": "0.2.0", "status": "PARTIAL", "project_id": "TCGA-BRCA", "run_id": "old"}), encoding="utf-8")
            (candidate / "08_manifest/run_manifest.json").write_text(json.dumps({"sop_version": "0.2.0", "schema_version": "0.2.0", "status": "COMPLETE", "project_id": "TCGA-BRCA", "run_id": "new"}), encoding="utf-8")
            self.assertEqual(sop.supersede_relation(old, candidate)["supersedes_run_id"], "old")
            (old / "08_manifest/run_manifest.json").write_text(json.dumps({"sop_version": "0.1.0", "schema_version": "0.1.0", "status": "SUCCESS", "project_id": "TCGA-BRCA", "run_id": "legacy"}), encoding="utf-8")
            with self.assertRaises(sop.ReviewError) as context:
                sop.supersede_relation(old, candidate)
            self.assertEqual(context.exception.error_code, "legacy_supersede_forbidden")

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
        self.assertEqual(sop.main(["--version"]), 0)
        self.assertEqual(sop.main(["--help"]), 0)
        self.assertEqual(sop.main([]), 2)
        self.assertEqual(sop.main(["BRCA"]), 2)


if __name__ == "__main__":
    unittest.main()
