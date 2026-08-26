import csv
import hashlib
import importlib.util
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
import sys
from unittest.mock import patch

CORE_PATH = Path(__file__).resolve().parents[1] / "SOP_GDC_001_v0.1.0.py"
CORE_SPEC = importlib.util.spec_from_file_location("sop_gdc_001_v0_1_0", CORE_PATH)
assert CORE_SPEC is not None and CORE_SPEC.loader is not None
sop = importlib.util.module_from_spec(CORE_SPEC)
sys.modules[CORE_SPEC.name] = sop
CORE_SPEC.loader.exec_module(sop)


def sample(case_id, suffix="03A", *, primary=True, sample_id=None, with_chain=True):
    sample_id = sample_id or f"sample-{case_id}-{suffix}"
    sample_obj = {
        "sample_id": sample_id,
        "submitter_id": f"{case_id}-{suffix}",
        "sample_type": "Primary Blood Derived Cancer - Peripheral Blood" if primary else "Solid Tissue Normal",
        "tissue_type": "Tumor" if primary else "Normal",
        "tumor_descriptor": "Primary" if primary else "Not Applicable",
        "specimen_type": "Peripheral Blood NOS",
        "preservation_method": "Unknown",
    }
    if with_chain:
        sample_obj["portions"] = [{
            "portion_id": f"portion-{case_id}-{suffix}",
            "submitter_id": f"{case_id}-{suffix}-01",
            "is_ffpe": False,
            "analytes": [{
                "analyte_id": f"analyte-{case_id}-{suffix}",
                "submitter_id": f"{case_id}-{suffix}-01T",
                "analyte_type": "Total RNA",
                "aliquots": [{
                    "aliquot_id": f"aliquot-{case_id}-{suffix}",
                    "submitter_id": f"{case_id}-{suffix}-01T-01",
                }],
            }],
        }]
    return sample_obj


def case(case_id, submitter_id, samples):
    return {"case_id": case_id, "submitter_id": submitter_id, "project": {"project_id": "TCGA-LAML"}, "samples": samples}


def expression_file(case_obj, file_id, *, sample_indexes=(0,)):
    selected = [case_obj["samples"][index] for index in sample_indexes]
    return {
        "file_id": file_id,
        "file_name": f"{file_id}.tsv",
        "md5sum": "md5",
        "file_size": 1,
        "state": "released",
        "access": "open",
        "data_category": "Transcriptome Profiling",
        "data_type": "Gene Expression Quantification",
        "experimental_strategy": "RNA-Seq",
        "data_format": "TSV",
        "analysis": {"analysis_id": "analysis", "workflow_type": "STAR - Counts", "workflow_version": "v"},
        "cases": [{"case_id": case_obj["case_id"], "submitter_id": case_obj["submitter_id"], "project": {"project_id": "TCGA-LAML"}, "samples": selected}],
    }


def annotation(case_id, entity_id, annotation_id, classification="Notification", category="Alternate sample pipeline", status="Approved", notes="note"):
    return {
        "annotation_id": annotation_id,
        "case_id": case_id,
        "case_submitter_id": case_id,
        "entity_id": entity_id,
        "entity_submitter_id": entity_id,
        "entity_type": "case",
        "classification": classification,
        "category": category,
        "status": status,
        "state": "released",
        "created_datetime": "2026-01-01T00:00:00Z",
        "updated_datetime": "2026-01-01T00:00:00Z",
        "notes": notes,
    }


def star_text(genes=(
    ("ENSG00000000001.1", "GENE1", "protein_coding", "1"),
    ("ENSG00000000002.2", "GENE2", "lncRNA", "0"),
)):
    rows = ["# gene-model: GENCODE v36"]
    rows.append("\t".join(sop.STAR_HEADER))
    for name in sop.TECHNICAL_ROWS:
        rows.append("\t".join((name, "", "", "0", "0", "0", "0", "0", "0")))
    for gene_id, gene_name, gene_type, count in genes:
        rows.append("\t".join((gene_id, gene_name, gene_type, count, "0", "0", "0", "0", "0")))
    return "\n".join(rows) + "\n"


class CoreBehaviorTests(unittest.TestCase):
    def test_disposition_covers_frozen_case_branches(self):
        cases = [
            case("c1", "CASE-A", []),
            case("c2", "CASE-B", [sample("c2")]),
            case("c3", "CASE-C", [sample("c3")]),
            case("c4", "CASE-D", [sample("c4")]),
            case("c5", "CASE-E", [sample("c5", with_chain=False)]),
        ]
        files = [
            expression_file(cases[2], "f3"),
            expression_file(cases[3], "f4"),
            expression_file(cases[3], "f5"),
            expression_file(cases[4], "f6"),
        ]
        result, rows, _ = sop.calculate_dispositions(cases, files)
        by_submitter = {row["case_submitter_id"]: row for row in result.rows}
        self.assertEqual(by_submitter["CASE-A"]["reason_code"], "no_primary_tumor_sample")
        self.assertEqual(by_submitter["CASE-B"]["reason_code"], "no_eligible_expression_file")
        self.assertEqual(by_submitter["CASE-C"]["reason_code"], "unique_primary_expression_object")
        self.assertEqual(by_submitter["CASE-D"]["reason_code"], "multiple_eligible_expression_objects")
        self.assertEqual(by_submitter["CASE-E"]["reason_code"], "incomplete_identity_chain")
        self.assertEqual(len(rows), 0)
        self.assertEqual([row["case_submitter_id"] for row in result.rows], ["CASE-A", "CASE-B", "CASE-C", "CASE-D", "CASE-E"])

    def test_annotation_allowlist_notes_and_non_candidate_scope(self):
        c = case("c1", "CASE-A", [sample("c1")])
        f = expression_file(c, "f1")
        lineages, _, _ = sop.build_lineages(f)
        case_id = c["case_id"]
        candidate_file = lineages[0].file_id
        records = [
            annotation(case_id, case_id, "a1", notes="x\ty\nz"),
            annotation(case_id, candidate_file, "a2", classification="CenterNotification", category="Item flagged DNU"),
            annotation(case_id, "unrelated-entity", "a3", classification="Redaction", category="anything"),
        ]
        result, output, counts = sop.calculate_dispositions([c], [f], records)
        self.assertEqual(result.rows[0]["reason_code"], "excluded_by_dnu")
        self.assertEqual(counts, {"RETAIN_WARNING": 1, "EXCLUDE": 1, "UNRESOLVED": 0, "NO_IMPACT": 1})
        by_id = {row["annotation_id"]: row for row in output}
        self.assertEqual(by_id["a1"]["decision"], "RETAIN_WARNING")
        self.assertEqual(by_id["a1"]["notes"], "x y z")
        self.assertEqual(by_id["a3"]["decision_reason_code"], "noncandidate_lineage_no_impact")

    def test_annotation_unknown_and_non_approved_are_unsupported(self):
        c = case("c1", "CASE-A", [sample("c1")])
        f = expression_file(c, "f1")
        records = [annotation(c["case_id"], c["case_id"], "a1", classification="Notification", category="Unknown")]
        result, _, counts = sop.calculate_dispositions([c], [f], records)
        self.assertEqual(result.rows[0]["disposition"], "UNSUPPORTED")
        self.assertEqual(result.rows[0]["reason_code"], "unresolved_annotation")
        self.assertEqual(counts["UNRESOLVED"], 1)
        with self.assertRaises(sop.ReviewError):
            sop.classify_annotations(records, {c["case_id"]: c}, {c["case_id"]: []}, [annotation(c["case_id"], "project", "p1")])

    def test_all_exclusion_reasons_and_priority_are_deterministic(self):
        c = case("c1", "CASE-A", [sample("c1")])
        f = expression_file(c, "f1")
        cid = c["case_id"]
        records = [
            annotation(cid, cid, "a-center", classification="CenterNotification", category="Center QC failed"),
            annotation(cid, cid, "a-redact", classification="Redaction", category="anything"),
            annotation(cid, cid, "a-dnu", classification="CenterNotification", category="Item flagged DNU"),
        ]
        result, output, counts = sop.calculate_dispositions([c], [f], records)
        self.assertEqual(result.rows[0]["reason_code"], "excluded_by_redaction")
        self.assertEqual(counts["EXCLUDE"], 3)
        self.assertEqual({row["decision_reason_code"] for row in output}, {"excluded_by_redaction", "excluded_by_dnu", "excluded_by_center_qc_failed"})

    def test_star_parser_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            valid = root / "valid.tsv"
            valid.write_text(star_text(), encoding="utf-8")
            annotations, version = sop.parse_star_file(valid)
            self.assertEqual(version, "GENCODE v36")
            self.assertEqual(len(annotations), 2)
            bad_version = root / "bad-version.tsv"
            bad_version.write_text(star_text().replace("GENCODE v36", "GENCODE v35"), encoding="utf-8")
            with self.assertRaises(sop.ReviewError):
                sop.parse_star_file(bad_version)
            duplicate = root / "duplicate.tsv"
            duplicate.write_text(star_text((
                ("ENSG00000000001.1", "GENE1", "protein_coding", "1"),
                ("ENSG00000000001.1", "GENE1", "protein_coding", "1"),
            )), encoding="utf-8")
            with self.assertRaises(sop.TechnicalError):
                sop.parse_star_file(duplicate)
            missing_technical = root / "missing-technical.tsv"
            missing_technical.write_text(star_text().replace("N_ambiguous\t\t\t0\t0\t0\t0\t0\t0\n", ""), encoding="utf-8")
            with self.assertRaises(sop.TechnicalError):
                sop.parse_star_file(missing_technical)
            decimal = root / "decimal.tsv"
            decimal.write_text(star_text().replace("ENSG00000000001.1\tGENE1\tprotein_coding\t1", "ENSG00000000001.1\tGENE1\tprotein_coding\t1.0"), encoding="utf-8")
            with self.assertRaises(sop.TechnicalError):
                sop.parse_star_file(decimal)

    def test_matrix_and_metadata_outputs_are_byte_identical(self):
        c1 = case("c1", "CASE-B", [sample("c1")])
        c2 = case("c2", "CASE-A", [sample("c2")])
        f1 = expression_file(c1, "f1")
        f2 = expression_file(c2, "f2")
        mapping = []
        for c, f in ((c1, f1), (c2, f2)):
            lineage, _, _ = sop.build_lineages(f)
            mapping.append(lineage[0].as_mapping())
        mapping.sort(key=lambda row: row["case_submitter_id"].encode())
        for index, row in enumerate(mapping, 1):
            row["case_order"] = str(index)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sources = {}
            for file_id, count in (("f1", "11"), ("f2", "22")):
                path = root / f"{file_id}.tsv"
                path.write_text(star_text((
                    ("ENSG00000000001.1", "GENE1", "protein_coding", count),
                    ("ENSG00000000002.2", "GENE2", "lncRNA", "0"),
                )), encoding="utf-8")
                sources[file_id] = path
            genes, _ = sop.verify_source_files(sources, {file_id: {"md5sum": sop.md5_file(path), "file_size": path.stat().st_size} for file_id, path in sources.items()})
            one = root / "one.tsv"
            two = root / "two.tsv"
            sop.build_matrix(one, sources, mapping, genes)
            sop.build_matrix(two, sources, mapping, genes)
            self.assertEqual(one.read_bytes(), two.read_bytes())
            self.assertEqual(sop.sha256_file(one), sop.sha256_file(two))

    def test_safe_bundle_and_retry_cleanup(self):
        source_text = star_text()
        source_bytes = source_text.encode()
        file_id = "f1"
        approved = {file_id: {"file_name": "f1.tsv", "md5sum": hashlib.md5(source_bytes).hexdigest(), "file_size": len(source_bytes)}}
        manifest = [{"id": file_id, "filename": "f1.tsv", "md5": approved[file_id]["md5sum"], "size": str(len(source_bytes)), "state": "validated"}]
        valid_io = io.BytesIO()
        with tarfile.open(fileobj=valid_io, mode="w:gz") as archive:
            info = tarfile.TarInfo("MANIFEST.txt")
            manifest_text = "id\tfilename\tmd5\tsize\tstate\n" + "\t".join((file_id, "f1/f1.tsv", approved[file_id]["md5sum"], str(len(source_bytes)), "validated")) + "\n"
            info.size = len(manifest_text.encode())
            archive.addfile(info, io.BytesIO(manifest_text.encode()))
            info = tarfile.TarInfo("f1/f1.tsv")
            info.size = len(source_bytes)
            archive.addfile(info, io.BytesIO(source_bytes))
        valid_bundle = valid_io.getvalue()

        class Response:
            def __init__(self, value):
                self.value = value
                self.headers = {"Content-Length": str(len(value))}
            def read(self, _size=-1):
                value, self.value = self.value, b""
                return value
            def close(self):
                pass

        class Client:
            def __init__(self):
                self.responses = [b"not-a-tar", valid_bundle]
            def download_response(self, _ids):
                return Response(self.responses.pop(0))

        with tempfile.TemporaryDirectory() as directory:
            staging = Path(directory)
            logs = []
            sleeps = []
            paths, attempts = sop.download_and_extract(Client(), staging, approved, manifest, logs, sleeps.append)
            self.assertEqual(attempts, 2)
            self.assertEqual(sleeps, [10])
            self.assertEqual(paths[file_id].read_text(encoding="utf-8"), source_text)
            self.assertFalse((staging / "gdc_bundle_1.tar.gz.partial").exists())
            self.assertFalse((staging / "download_attempt_1").exists())
            bad = staging / "bad.tar.gz"
            bad_io = io.BytesIO()
            with tarfile.open(fileobj=bad_io, mode="w:gz") as archive:
                info = tarfile.TarInfo("MANIFEST.txt")
                info.size = len(manifest_text.encode())
                archive.addfile(info, io.BytesIO(manifest_text.encode()))
                info = tarfile.TarInfo("f1/f1.tsv")
                info.size = len(source_bytes)
                archive.addfile(info, io.BytesIO(source_bytes))
                info = tarfile.TarInfo("unexpected.txt")
                info.size = 1
                archive.addfile(info, io.BytesIO(b"x"))
            bad.write_bytes(bad_io.getvalue())
            with self.assertRaises(sop.TechnicalError) as context:
                sop.inspect_and_extract_bundle(bad, staging / "bad-extract", approved, manifest)
            self.assertEqual(context.exception.error_code, "unexpected_member")

    def test_three_failed_downloads_leave_no_partial(self):
        class Response:
            headers = {}
            def __init__(self):
                self.done = False
            def read(self, _size=-1):
                if self.done:
                    return b""
                self.done = True
                return b"bad"
            def close(self):
                pass
        class Client:
            def download_response(self, _ids):
                return Response()
        with tempfile.TemporaryDirectory() as directory:
            staging = Path(directory)
            with self.assertRaises(sop.TechnicalError):
                sop.download_and_extract(Client(), staging, {"f": {"file_name": "f.tsv", "md5sum": "x", "file_size": 1}}, [], [], lambda value: None)
            self.assertEqual(list(staging.iterdir()), [])

    def test_proceed_q_invalid_and_eof_termini(self):
        metadata = type("Metadata", (), {
            "disposition": type("Disposition", (), {"rows": [{"disposition": "ACCEPTED"}]}),
            "approved_files": {"f": {"file_size": 1}},
            "annotation_counts": {"RETAIN_WARNING": 0, "EXCLUDE": 0, "UNRESOLVED": 0, "NO_IMPACT": 0},
            "authorized_state": {"data_release_version": "46.0", "data_release_date": "2026-08-10", "api_status": "OK", "api_tag": "8.5.0", "api_commit": "commit"},
        })()
        self.assertEqual(sop.ask_proceed(metadata, Path("/tmp/result"), 1, lambda: "q"), "Q")
        with self.assertRaises(sop.CLIError):
            sop.ask_proceed(metadata, Path("/tmp/result"), 1, iter(("x", "y", "z")).__next__)

        def eof():
            raise EOFError
        with self.assertRaises(sop.CLIError):
            sop.ask_proceed(metadata, Path("/tmp/result"), 1, eof)

    def test_source_cleanup_and_atomic_no_clobber(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "00_source"
            source.mkdir()
            (source / "TCGA-LAML_gdc_metadata_snapshot.json").write_text("{}\n", encoding="utf-8")
            (source / "TCGA-LAML_gdc_download_manifest.tsv").write_text("id\n", encoding="utf-8")
            attempt = root / "download_attempt_1" / "extracted" / "f"
            attempt.parent.mkdir(parents=True)
            attempt.write_text("source", encoding="utf-8")
            (root / "gdc_bundle.tar.gz.partial").write_bytes(b"partial")
            (root / "MANIFEST.txt").write_text("bad", encoding="utf-8")
            sop.cleanup_source_objects(root, source)
            self.assertEqual({p.name for p in source.iterdir()}, {"TCGA-LAML_gdc_metadata_snapshot.json", "TCGA-LAML_gdc_download_manifest.tsv"})
            self.assertFalse((root / "download_attempt_1").exists())
            self.assertFalse((root / "gdc_bundle.tar.gz.partial").exists())
            self.assertFalse((root / "MANIFEST.txt").exists())

            publish_source = root / "staging"
            publish_target = root / "result"
            publish_source.mkdir()
            publish_target.mkdir()
            marker = publish_target / "keep"
            marker.write_text("user", encoding="utf-8")
            with self.assertRaises(sop.ReviewError) as context:
                sop.rename_noreplace(publish_source, publish_target)
            self.assertEqual(context.exception.error_code, "existing_output")
            self.assertTrue(publish_source.exists())
            self.assertEqual(marker.read_text(encoding="utf-8"), "user")

    def test_existing_output_is_no_clobber_without_api_call(self):
        class BombClient:
            def status(self):
                raise AssertionError("existing output must stop before API access")
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            output = home / sop.OUTPUT_RELATIVE
            output.mkdir(parents=True)
            marker = output / "user-result"
            marker.write_text("keep", encoding="utf-8")
            before = sop.sha256_file(marker)
            with patch.object(Path, "home", return_value=home), patch.object(Path, "cwd", return_value=home):
                self.assertEqual(sop.execute_run(client=BombClient()), 3)
            self.assertEqual(sop.sha256_file(marker), before)

    def test_cli_queries_and_misuse(self):
        self.assertEqual(sop.main(["--version"]), 0)
        self.assertEqual(sop.main(["--help"]), 0)
        self.assertEqual(sop.main([]), 2)
        self.assertEqual(sop.main(["TCGA-OTHER"]), 2)
        with patch.object(Path, "cwd", return_value=Path("/tmp")):
            self.assertEqual(sop.execute_run(), 2)


if __name__ == "__main__":
    unittest.main()
