"""Stage B v1.2.x subtype authority, parser, mapping, output, and README tests."""
from __future__ import annotations

import contextlib
import csv
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import stage_b_fixtures as F  # noqa: E402

sop = F.sop
IDENTITY = sop.SUBTYPE_EVIDENCE["identity_field"]
TUMOR_NORMAL = sop.SUBTYPE_EVIDENCE["tumor_or_normal_field"]
FIELDS = sop.SUBTYPE_EVIDENCE["fields"]


class SubtypeScienceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.home = Path(self._temporary.name) / "home"
        self.root = sop.output_root(self.home, "TCGA-BRCA")
        self.info = F.write_accepted_tree(self.root)
        self.plan = sop.load_accepted_plan(self.root, "TCGA-BRCA")
        self.workbook = F.make_workbook(Path(self._temporary.name) / "wb.xlsx", F.workbook_records())
        self._patcher, self.digest = F.patch_evidence_hash(self.workbook)
        self._patcher.start()
        self.addCleanup(self._patcher.stop)
        self._acquisition = patch.object(sop, "acquire_subtype_evidence", return_value=(self.workbook, "fixture-archive"))
        self._acquisition.start()
        self.addCleanup(self._acquisition.stop)
        self._network = patch.object(sop, "urlopen", side_effect=AssertionError("no network in tests"))
        self._network.start()
        self.addCleanup(self._network.stop)

    def authorities(self, workbook: Path | None = None):
        return sop.read_subtype_workbook(workbook or self.workbook)

    def assign(self, system: str, workbook: Path | None = None):
        return sop.classify_subtype_assignments(system, self.plan, self.authorities(workbook), "fixture-generation")

    def run_reuse(self, inputs):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(Path, "home", return_value=self.home), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = sop.execute_run("TCGA-BRCA", input_fn=iter(inputs).__next__)
        return code, stdout.getvalue(), stderr.getvalue()

    # ---- menu gating ---------------------------------------------------
    def test_subtype_menu_is_limited_to_the_brca_pilot(self):
        consumed: list[str] = []

        def fake_input() -> str:
            consumed.append("called")
            return "3"

        with contextlib.redirect_stdout(io.StringIO()):
            # a non-BRCA project never sees the subtype menu and consumes no input
            self.assertEqual(sop.choose_reuse_subtype("TCGA-CHOL", "Primary", fake_input), (True, ""))
            self.assertEqual(consumed, [])
            # a non-eligible scope never sees it either
            self.assertEqual(sop.choose_reuse_subtype("TCGA-BRCA", "Normal", fake_input), (True, ""))
            self.assertEqual(consumed, [])
            # the BRCA pilot exposes the choice for an eligible scope
            self.assertEqual(sop.choose_reuse_subtype("TCGA-BRCA", "Primary", lambda: "3"), (True, "pam50"))
            self.assertEqual(sop.choose_reuse_subtype("TCGA-BRCA", "All tumors", lambda: "2"), (True, "clinical_receptor"))
            self.assertEqual(sop.choose_reuse_subtype("TCGA-BRCA", "All samples", lambda: "1"), (True, ""))

    def test_same_system_different_gene_type_publishes_and_reuses_assignment(self):
        code, _, stderr = self.run_reuse(["3", "2", "3", "P"])  # Primary + protein_coding + PAM50
        self.assertEqual(code, 0, stderr)
        assignment = sop.assignment_path(self.root, "pam50")
        digest = sop.sha256_file(assignment)
        protein_matrix = sop.subtype_matrix_paths(self.root, "TCGA-BRCA", "pam50", "luminal_a", "protein_coding")[0]
        self.assertTrue(protein_matrix.is_file())
        code, stdout, stderr = self.run_reuse(["3", "3", "3", "P"])  # Primary + lncRNA + PAM50
        self.assertEqual(code, 0, stderr)
        self.assertIn("published annotation artifacts acquired: 0", stdout)
        self.assertIn("Expression downloads this run: 0", stdout)
        lncrna_matrix = sop.subtype_matrix_paths(self.root, "TCGA-BRCA", "pam50", "luminal_a", "lncRNA")[0]
        self.assertTrue(lncrna_matrix.is_file(), "the same system with another gene type must publish its class matrices")
        self.assertTrue(protein_matrix.is_file(), "the earlier gene-type matrices must remain")
        for path in sop.derived_pair_paths(self.root, "TCGA-BRCA", "Primary", "lncRNA"):
            self.assertTrue(path.is_file(), "the requested derived pair must publish with the subtype matrices")
        self.assertEqual(sop.sha256_file(assignment), digest, "the accepted assignment record must be reused byte-identically")
        folder_readme = (sop.subtype_folder(self.root, "pam50") / "README.md").read_text(encoding="utf-8")
        self.assertIn("the matrix file name records that gene type", folder_readme)
        code, stdout, _ = self.run_reuse(["3", "3", "3", "P"])  # exact repeat of the lncRNA request
        self.assertEqual(code, 0)
        self.assertIn("already available byte-identically", stdout)

    def test_inherited_repair_warning_survives_derivation_subtype_and_noop(self):
        from test_stage_b_reuse import refresh_authority

        paths = sop.output_paths(self.root, "TCGA-BRCA")
        label = "TCGA-AA-1001-01A"
        sample_id = "sample-1001-01A"
        for key in ("sample_disposition", "mapping"):
            rows = sop.read_tsv(paths[key])
            row = next(r for r in rows if r[rows[0].index("sample_id")] == sample_id)
            row[rows[0].index("transfer_reason")] = "md5_size_validated_repair"
            sop.write_tsv(paths[key], rows[0], rows[1:])
        # A consistent pre-fix result with one simulated all-NA recovered column.
        display = paths["canonical_display"]
        lines = display.read_text().splitlines()
        column = lines[0].split("\t").index(label)
        with display.open("w") as handle:
            print(lines[0], file=handle)
            for line in lines[1:]:
                cells = line.split("\t")
                cells[column] = "NA"
                print(*cells, sep="\t", file=handle)
        snapshot = json.loads(paths["snapshot"].read_text())
        snapshot["sop_version"] = "1.2.1"
        sop.json_dump(paths["snapshot"], snapshot)
        manifest = json.loads(paths["run_manifest"].read_text())
        manifest.update(sop_version="1.2.1", schema_version="1.2.1", repair={"newly_successful_sample_ids": [sample_id]},
                        canonical_display_sha256=sop.sha256_file(display))
        sop.json_dump(paths["run_manifest"], manifest)
        refresh_authority(self.root)
        hashes = [sop.sha256_file(paths[key]) for key in ("canonical_raw", "canonical_display")]
        warning = "Inherited repair"
        for selection in (["3", "2", "1", "P"], ["3", "3", "3", "P"]):
            code, stdout, stderr = self.run_reuse(selection)
            self.assertEqual(code, 0, stderr)
            self.assertIn(warning, stdout)
            self.assertIn(label, stdout)
            self.assertIn("Expression downloads this run: 0", stdout)
            self.assertEqual(json.loads(paths["run_manifest"].read_text())["sop_version"], sop.VERSION)
            report = (self.root / "README.md").read_text()
            sections = report.split("\n## ")
            self.assertEqual(len(sections), 8)
            self.assertIn(warning, sections[1])
            self.assertIn(label, sections[7])
            self.assertIn("Pause", sections[4])
            self.assertNotIn("No recovery action is required", report)
            self.assertNotIn("No run-specific limitation", report)
            self.assertNotIn("Use the canonical raw or display", report)
            self.assertEqual(hashes, [sop.sha256_file(paths[key]) for key in ("canonical_raw", "canonical_display")])
            sop.verify_published(self.root, "TCGA-BRCA")
        derived = sop.derived_pair_paths(self.root, "TCGA-BRCA", "Primary", "protein_coding")[1]
        with derived.open() as handle:
            col = next(handle).strip().split("\t").index(label)
            self.assertTrue(all(row.strip().split("\t")[col] == "NA" for row in handle))
        before = sop.accepted_tree_identity(self.root)
        for selection in (["1", "1", "1", "P"], ["3", "3", "3", "P"]):
            code, stdout, stderr = self.run_reuse(selection)
            self.assertEqual(code, 0, stderr)
            self.assertIn(warning, stdout)
            self.assertIn("Pause", stdout)
            self.assertEqual(sop.accepted_tree_identity(self.root), before)

    def test_contradictory_assignment_is_never_carried_into_another_gene_type(self):
        from test_stage_b_reuse import refresh_authority

        self.assertEqual(self.run_reuse(["3", "3", "3", "P"])[0], 0)
        path = sop.assignment_path(self.root, "pam50")
        rows = sop.read_tsv(path)
        row = next(row for row in rows if row[rows[0].index("evidence_value")] == "CLOW")
        for field, value in (("assigned_class", "Luminal A"), ("case_id", "wrong"), ("sample_id", "other")):
            col = rows[0].index(field)
            original, row[col] = row[col], value
            sop.write_tsv(path, rows[0], rows[1:])
            refresh_authority(self.root)
            before = sop.accepted_tree_identity(self.root)
            code, _, stderr = self.run_reuse(["3", "2", "3", "P"])
            self.assertEqual(code, 3)
            self.assertIn("subtype_evidence_identity", stderr)
            self.assertEqual(sop.accepted_tree_identity(self.root), before)
            row[col] = original

    def test_clinical_reuse_checks_published_evidence_and_case_granularity(self):
        from test_stage_b_reuse import refresh_authority

        self.assertEqual(self.run_reuse(["3", "3", "2", "P"])[0], 0)
        path = sop.assignment_path(self.root, "clinical_receptor")
        rows = sop.read_tsv(path)
        self.assertEqual(rows[1][rows[0].index("assigned_class")], "HR+/HER2-")
        rows[1][rows[0].index("assigned_class")] = "TNBC"
        for value in ("ER=Positive;PR=Positive;HER2=Negative", "ER=Negative;PR=Negative;HER2=Negative"):
            rows[1][rows[0].index("evidence_value")] = value
            sop.write_tsv(path, rows[0], rows[1:])
            refresh_authority(self.root)
            before = sop.accepted_tree_identity(self.root)
            code, _, stderr = self.run_reuse(["3", "2", "2", "P"])
            self.assertEqual(code, 3)
            self.assertIn("subtype_evidence_identity", stderr)
            self.assertEqual(sop.accepted_tree_identity(self.root), before)

    def test_regenerated_folder_readme_wording_is_not_a_conflict(self):
        code, _, stderr = self.run_reuse(["3", "2", "3", "P"])  # PAM50 protein_coding
        self.assertEqual(code, 0, stderr)
        folder = sop.subtype_folder(self.root, "pam50")
        readme = folder / "README.md"
        # Simulate a folder README written by an earlier product version and make
        # the tree authoritative again, then request another gene type: generated
        # documentation wording must not be treated as an artifact conflict.
        readme.write_text("# folder note written by an earlier product version\n", encoding="utf-8")
        paths = sop.output_paths(self.root, "TCGA-BRCA")
        rows = sop.artifact_rows(self.root)
        sop.write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), rows)
        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        paths["success"].write_text(f"status=COMPLETE\nrun_id={manifest['run_id']}\nartifact_inventory_sha256={sop.sha256_file(paths['inventory'])}\n", encoding="utf-8")
        code, stdout, stderr = self.run_reuse(["3", "3", "3", "P"])
        self.assertEqual(code, 0, stderr)
        self.assertNotIn("conflicting_derived_artifact", stderr)
        self.assertIn("the matrix file name records that gene type", readme.read_text(encoding="utf-8"))
        self.assertIn("published annotation artifacts acquired: 0", stdout)

    # ---- parser structure --------------------------------------------
    def test_workbook_structure_refusals(self):
        base = F.workbook_records()
        cases = [
            ("wrong sheet", lambda: F.make_workbook(Path(self._temporary.name) / "a.xlsx", base, sheet="Other")),
            ("missing header", lambda: F.make_workbook(Path(self._temporary.name) / "b.xlsx", base, drop_header=FIELDS["pam50"])),
            ("duplicate identity", lambda: F.make_workbook(Path(self._temporary.name) / "c.xlsx", base, duplicate_identity="TCGA-AA-1000-01A")),
            ("bad identity", lambda: F.make_workbook(Path(self._temporary.name) / "d.xlsx", [{**base[0], IDENTITY: "not-a-barcode"}])),
            ("unknown pam50", lambda: F.make_workbook(Path(self._temporary.name) / "e.xlsx", [{**base[0], FIELDS["pam50"]: "LumZ"}])),
            ("unknown receptor", lambda: F.make_workbook(Path(self._temporary.name) / "f.xlsx", [{**base[0], FIELDS["her2"]: "Maybe"}])),
        ]
        for label, factory in cases:
            with self.subTest(label=label):
                with self.assertRaises(sop.ReviewError) as context:
                    sop.read_subtype_workbook(factory())
                self.assertIn(context.exception.error_code, {"subtype_evidence_structure", "subtype_evidence_header", "subtype_evidence_identity", "subtype_evidence_vocabulary"})
        broken = Path(self._temporary.name) / "g.xlsx"
        broken.write_bytes(b"not a zip archive")
        with self.assertRaises(sop.ReviewError) as context:
            sop.read_subtype_workbook(broken)
        self.assertEqual(context.exception.error_code, "subtype_evidence_structure")

    # ---- PAM50 mapping ------------------------------------------------
    def test_pam50_sample_level_mapping_never_broadcasts(self):
        rows = {row["sample_submitter_id"]: row for row in self.assign("pam50")}
        self.assertEqual(len(rows), F.PRIMARY_SAMPLE_COUNT)
        expected = {
            "TCGA-AA-1000-01A": ("Luminal A", "determinate", "LumA"),
            # 1000-01B shares a case with 1000-01A but has no published row.
            "TCGA-AA-1000-01B": ("Unclassified", "no_published_assignment_for_sample_identity", ""),
            "TCGA-AA-1001-01A": ("Unclassified", "published_class_outside_pam50_taxonomy_clow", "CLOW"),
            "TCGA-AA-1004-01A": ("Basal-like", "determinate", "Basal"),
            "TCGA-AA-1005-01A": ("HER2-enriched", "determinate", "HER2E"),
            "TCGA-AA-1008-01A": ("Normal-like", "determinate", "normal-like"),
            "TCGA-AA-1009-01B": ("Luminal B", "determinate", "LumB"),
            "TCGA-AA-1010-01A": ("HER2-enriched", "determinate", "HER2E"),
            "TCGA-AA-1012-01A": ("Unclassified", "authority_row_is_not_a_tumor_record", "True Normal"),
            # a Primary Tumor column with no published sample-level row at all
            "TCGA-AA-1013-01A": ("Unclassified", "no_published_assignment_for_sample_identity", ""),
        }
        for submitter, (label, reason, raw) in expected.items():
            self.assertEqual((rows[submitter]["assigned_class"], rows[submitter]["mapping_reason_code"], rows[submitter]["evidence_value"]), (label, reason, raw), submitter)
        self.assertEqual(rows["TCGA-AA-1000-01A"]["mapping_status"], "EXACT_SAMPLE")
        self.assertEqual(rows["TCGA-AA-1013-01A"]["mapping_status"], "NO_ASSIGNMENT")
        labels = {row["sample_submitter_id"] for row in self.assign("pam50")}
        self.assertNotIn("TCGA-AA-1002-11A", labels)
        self.assertNotIn("TCGA-AA-1003-06A", labels)

    # ---- Clinical receptor -------------------------------------------
    def test_clinical_receptor_truth_table_and_case_mapping(self):
        rows = {row["sample_submitter_id"]: row for row in self.assign("clinical_receptor")}
        expected = {
            "TCGA-AA-1000-01A": ("HR+/HER2-", "determinate"),
            # same case, no published row of its own: case-level receptor applies
            "TCGA-AA-1000-01B": ("HR+/HER2-", "determinate"),
            "TCGA-AA-1001-01A": ("Unclassified", "hr_unresolved_er_indeterminate"),
            "TCGA-AA-1004-01A": ("HR+/HER2+", "determinate"),
            "TCGA-AA-1005-01A": ("HR-/HER2+", "determinate"),
            "TCGA-AA-1006-01A": ("TNBC", "determinate"),
            "TCGA-AA-1007-01A": ("Unclassified", "hr_unresolved_er_and_pr_unresolved"),
            "TCGA-AA-1008-01A": ("Unclassified", "her2_unresolved_copynum_not_available"),
            "TCGA-AA-1009-01A": ("Unclassified", "conflicting_published_primary_receptor_evidence_for_case"),
            "TCGA-AA-1009-01B": ("Unclassified", "conflicting_published_primary_receptor_evidence_for_case"),
            "TCGA-AA-1010-01A": ("Unclassified", "hr_unresolved_pr_indeterminate"),
            "TCGA-AA-1011-01A": ("Unclassified", "hr_unresolved_pr_not_evaluated"),
            "TCGA-AA-1012-01A": ("Unclassified", "hr_unresolved_er_and_pr_unresolved"),
            "TCGA-AA-1013-01A": ("Unclassified", "no_published_primary_receptor_evidence_for_case"),
        }
        for submitter, (label, reason) in expected.items():
            self.assertEqual((rows[submitter]["assigned_class"], rows[submitter]["mapping_reason_code"]), (label, reason), submitter)
        self.assertEqual(rows["TCGA-AA-1000-01B"]["mapping_status"], "CASE_PRIMARY")
        self.assertEqual(rows["TCGA-AA-1000-01B"]["evidence_record_id"], "TCGA-AA-1000-01A")
        self.assertEqual(rows["TCGA-AA-1000-01B"]["evidence_value"], "ER=Positive;PR=Positive;HER2=Negative")
        self.assertEqual({row["sample_submitter_id"] for row in self.assign("clinical_receptor")} - {row["sample_submitter_id"] for row in self.assign("pam50")}, set())

    def test_partition_validation_refusals(self):
        good = self.assign("pam50")
        columns = [row["sample_submitter_id"] for row in good]
        with self.assertRaises(sop.TechnicalError) as context:
            sop.validate_subtype_partition([*good, good[0]], "pam50", columns)
        self.assertEqual(context.exception.error_code, "subtype_partition")
        with self.assertRaises(sop.TechnicalError) as context:
            sop.validate_subtype_partition(good[:-1], "pam50", columns)
        self.assertEqual(context.exception.error_code, "subtype_partition")
        tampered = [{**good[0], "assigned_class": "Luminal Z"}, *good[1:]]
        with self.assertRaises(sop.TechnicalError) as context:
            sop.validate_subtype_partition(tampered, "pam50", columns)
        self.assertEqual(context.exception.error_code, "subtype_taxonomy")

    # ---- outputs, names, empty classes --------------------------------
    def test_subtype_outputs_naming_columns_axis_and_empty_class(self):
        staging = self.root.parent / ".empty-class-staging"
        sop.shutil.copytree(self.root, staging)
        genes = sop.load_gene_table()
        protein_rows = [gene for gene in genes if gene["gene_type"] == "protein_coding"]
        columns = [row["sample_submitter_id"] for row in sop.eligible_primary_samples(self.plan)]
        records = [
            {IDENTITY: "TCGA-AA-1000-01A", TUMOR_NORMAL: "Tumor", FIELDS["pam50"]: "LumA", FIELDS["er"]: "Positive", FIELDS["pr"]: "Positive", FIELDS["her2"]: "Negative"},
            {IDENTITY: "TCGA-AA-1000-01B", TUMOR_NORMAL: "Tumor", FIELDS["pam50"]: "LumA", FIELDS["er"]: "Positive", FIELDS["pr"]: "Positive", FIELDS["her2"]: "Negative"},
        ]
        workbook = F.make_workbook(Path(self._temporary.name) / "lumA.xlsx", records)
        assignments = sop.classify_subtype_assignments("pam50", self.plan, sop.read_subtype_workbook(workbook), "run-x")
        outputs = sop.write_subtype_outputs(staging, "TCGA-BRCA", "pam50", assignments, "protein_coding", genes, columns)
        by_slug = {class_row["slug"]: class_row for class_row in outputs["classes"]}
        raw = by_slug["luminal_a"]["raw"]
        display = by_slug["luminal_a"]["display"]
        self.assertEqual(raw.name, "TCGA_BRCA_pam50_luminal_a_protein_coding_unstranded_raw_counts.tsv")
        self.assertEqual(display.name, "TCGA_BRCA_pam50_luminal_a_protein_coding_log2_fpkm_uq_plus_1.tsv")
        self.assertEqual(raw.parent.name, "pam50")
        header, _ = sop.validate_matrix(raw, protein_rows, ["TCGA-AA-1000-01A", "TCGA-AA-1000-01B"], False)
        self.assertEqual(header[5:], ["TCGA-AA-1000-01A", "TCGA-AA-1000-01B"])
        display_header, _ = sop.validate_matrix(display, protein_rows, ["TCGA-AA-1000-01A", "TCGA-AA-1000-01B"], True)
        self.assertEqual(display_header, header)
        with raw.open(encoding="utf-8") as handle:
            self.assertEqual(sum(1 for _ in handle), len(protein_rows) + 1)
        for slug in ("luminal_b", "her2_enriched", "basal_like", "normal_like"):
            empty = by_slug[slug]["raw"]
            lines = empty.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), len(protein_rows) + 1, slug)
            self.assertEqual(lines[0].split("\t"), list(sop.GENE_FIELDS), slug)
        unclassified = by_slug["unclassified"]["raw"]
        unclassified_header = unclassified.read_text(encoding="utf-8").splitlines()[0].split("\t")
        self.assertEqual(len(unclassified_header), 5 + (F.PRIMARY_SAMPLE_COUNT - 2))
        self.assertEqual(by_slug["unclassified"]["display"].is_file(), True)

    # ---- provenance ---------------------------------------------------
    def test_assignment_and_manifest_provenance_consistency(self):
        code, stdout, stderr = self.run_reuse(["All samples", "ALL", "3", "P"])
        self.assertEqual(code, 0, stderr)
        assignment = sop.assignment_path(self.root, "pam50")
        with assignment.open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        self.assertEqual(list(rows[0]), list(sop.SUBTYPE_ASSIGNMENT_FIELDS))
        primary = [row["sample_submitter_id"] for row in sop.eligible_primary_samples(sop.load_accepted_plan(self.root, "TCGA-BRCA"))]
        self.assertEqual(sorted(row["sample_submitter_id"] for row in rows), sorted(primary))
        for row in rows:
            self.assertEqual(row["classification_system"], "pam50")
            self.assertEqual(row["evidence_source_id"], sop.SUBTYPE_SOURCE_ID)
            self.assertEqual(row["generation_run_id"], json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))["run_id"])
        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        evidence = manifest["subtype_evidence"]["pam50"]
        self.assertEqual(evidence["artifact_sha256"], self.digest)
        self.assertEqual(evidence["citation"], sop.SUBTYPE_EVIDENCE["citation"])
        self.assertEqual(evidence["assignment_record"], "08_manifest/subtype_assignments_pam50.tsv")
        self.assertEqual(evidence["fields"]["pam50"], FIELDS["pam50"])
        assigned = {row["assigned_class"] for row in rows}
        matrix_classes = {class_row["label"] for class_row in sop.SUBTYPE_CLASSES["pam50"] and [{"label": label} for _, label in sop.SUBTYPE_CLASSES["pam50"]]}
        self.assertEqual(assigned, matrix_classes)
        # every class matrix column appears in exactly one class of the system
        seen: list[str] = []
        for slug, label in sop.SUBTYPE_CLASSES["pam50"]:
            raw, _ = sop.subtype_matrix_paths(self.root, "TCGA-BRCA", "pam50", slug, "ALL")
            columns = raw.read_text(encoding="utf-8").splitlines()[0].split("\t")[5:]
            seen.extend(columns)
        self.assertEqual(sorted(seen), sorted(primary))
        self.assertEqual(len(seen), len(set(seen)))
        for slug, _ in sop.SUBTYPE_CLASSES["pam50"]:
            raw, display = sop.subtype_matrix_paths(self.root, "TCGA-BRCA", "pam50", slug, "ALL")
            self.assertIn(raw.relative_to(self.root).as_posix(), manifest["derived_artifacts"])
            self.assertIn(display.relative_to(self.root).as_posix(), manifest["derived_artifacts"])
        inventory = (self.root / "08_manifest/artifact_inventory.tsv").read_text(encoding="utf-8")
        self.assertIn("08_manifest/subtype_assignments_pam50.tsv", inventory)
        self.assertIn("03_expression/pam50/README.md", inventory)
        sop.verify_published(self.root, "TCGA-BRCA")

    # ---- READMEs and wording -----------------------------------------
    def test_run_readme_and_subtype_folder_readme(self):
        code, stdout, stderr = self.run_reuse(["All samples", "ALL", "3", "P"])
        self.assertEqual(code, 0, stderr)
        text = (self.root / "README.md").read_text(encoding="utf-8")
        headings = ["## 1. Run summary", "## 2. Methods draft", "## 3. Key outputs", "## 4. Next steps", "## 5. Inputs and task scope", "## 6. Processing and interpretation", "## 7. Checks and limitations"]
        self.assertEqual([text.index(item) for item in headings], sorted(text.index(item) for item in headings))
        methods = text.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0]
        body = methods.split("*Suggested wording for researcher review and adaptation.*", 1)[1]
        base_sentences = [
            "Released open harmonized TCGA RNA-seq gene expression quantification files (STAR - Counts, TSV) for TCGA-BRCA were selected from GDC data release 46.0, excluding DNU, Center QC failed, and Redaction lineages and resolving sample file replicates with Broad GDAC RNA precedence H > R > T.",
            "Unstranded raw counts and log2(FPKM-UQ + 1) display values were organized on the GENCODE v36 gene axis (60,660 genes); missing values are recorded as NA and source zeros remain 0.",
        ]
        # The Methods draft contains exactly the two base sentences plus the subtype sentence.
        remainder = body
        for sentence in [*base_sentences, sop.SUBTYPE_METHODS_SENTENCES["pam50"]]:
            self.assertIn(sentence, remainder)
            remainder = remainder.replace(sentence, "", 1)
        self.assertEqual(remainder.strip(), "")
        self.assertIn("PAM50 Unclassified raw counts", text)
        self.assertIn("Unclassified column(s) are not a biological subtype", text)
        self.assertIn("Subtype matrices contain only eligible Primary Tumor columns", text)
        folder_readme = (sop.subtype_folder(self.root, "pam50") / "README.md").read_text(encoding="utf-8")
        self.assertIn(sop.SUBTYPE_EVIDENCE["citation"], folder_readme)
        self.assertIn(self.digest, folder_readme)
        self.assertIn("08_manifest/subtype_assignments_pam50.tsv", folder_readme)
        self.assertIn("Primary Tumor", folder_readme)
        self.assertIn("CLOW (Claudin-low)", folder_readme)
        self.assertIn("delivered as Unclassified", folder_readme)
        self.assertIn("original value and reason", folder_readme)
        # A later plain derived publication must not drop the accepted PAM50
        # system from the researcher-facing entry point: the Run README is
        # cumulative, so the Methods keep the two base sentences plus the PAM50
        # sentence and the accepted system stays discoverable.
        code, _, stderr = self.run_reuse(["Primary", "protein_coding", "1", "P"])
        self.assertEqual(code, 0, stderr)
        text = (self.root / "README.md").read_text(encoding="utf-8")
        methods = text.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0]
        body = methods.split("*Suggested wording for researcher review and adaptation.*", 1)[1]
        remainder = body
        for sentence in [*base_sentences, sop.SUBTYPE_METHODS_SENTENCES["pam50"]]:
            self.assertIn(sentence, remainder)
            remainder = remainder.replace(sentence, "", 1)
        self.assertEqual(remainder.strip(), "")
        self.assertIn("Accepted subtype systems:", text)
        self.assertIn("PAM50 subtype outputs (accepted earlier)", text)
        self.assertIn("03_expression/pam50/README.md", text)

    def test_researcher_facing_all_and_machine_token(self):
        code, stdout, stderr = self.run_reuse(["Primary", "ALL", "1", "P"])
        self.assertEqual(code, 0, stderr)
        self.assertIn("Selected gene type: All", stdout)
        text = (self.root / "README.md").read_text(encoding="utf-8")
        self.assertIn("requested derived selection: Primary + All.", text)
        self.assertNotIn("Primary + ALL", text)
        manifest = json.loads((self.root / "08_manifest/run_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["gene_type"], "ALL")
        self.assertEqual(manifest["derived_generation"]["requested_gene_type"], "ALL")


if __name__ == "__main__":
    unittest.main()
