"""Shared synthetic fixtures for the SOP-GDC-001 v1.2.x Stage B tests.

These fixtures build small but structurally exact accepted result trees and a
narrow synthetic workbook that mirrors the pinned published annotation
structure.  They never contact the network and never contain real patient data.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]


def load_engine(name: str = "sop_gdc_001_v1_2_2_stage_b", path: Path | None = None):
    spec = importlib.util.spec_from_file_location(name, path or (ROOT / "SOP_GDC_001_v1.2.2.py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


sop = load_engine()

PROJECT_SUMMARY_FIELDS = (
    "project_id", "project_name", "program_id", "project_state", "project_released", "gdc_data_release",
    "gdc_data_release_date", "project_case_count", "project_sample_count", "expression_available_sample_count",
    "delivered_sample_count", "selected_file_count", "selected_source_bytes", "complete_or_partial",
)

# Three eligible Primary Tumor columns (two of them for the same case), one
# normal and one metastatic column.  Barcodes match the exact TCGA sample
# submitter form the product uses as the matrix column label.
UNIVERSE = [
    {"sample_id": "sample-1000-01A", "sample_submitter_id": "TCGA-AA-1000-01A", "case_id": "case-1000", "case_submitter_id": "TCGA-AA-1000", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1000-01B", "sample_submitter_id": "TCGA-AA-1000-01B", "case_id": "case-1000", "case_submitter_id": "TCGA-AA-1000", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1001-01A", "sample_submitter_id": "TCGA-AA-1001-01A", "case_id": "case-1001", "case_submitter_id": "TCGA-AA-1001", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1002-11A", "sample_submitter_id": "TCGA-AA-1002-11A", "case_id": "case-1002", "case_submitter_id": "TCGA-AA-1002", "sample_type": "Solid Tissue Normal", "tissue_type": "Normal", "tumor_descriptor": "Not Applicable"},
    {"sample_id": "sample-1003-06A", "sample_submitter_id": "TCGA-AA-1003-06A", "case_id": "case-1003", "case_submitter_id": "TCGA-AA-1003", "sample_type": "Metastatic", "tissue_type": "Tumor", "tumor_descriptor": "Metastatic"},
    {"sample_id": "sample-1004-01A", "sample_submitter_id": "TCGA-AA-1004-01A", "case_id": "case-1004", "case_submitter_id": "TCGA-AA-1004", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1005-01A", "sample_submitter_id": "TCGA-AA-1005-01A", "case_id": "case-1005", "case_submitter_id": "TCGA-AA-1005", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1006-01A", "sample_submitter_id": "TCGA-AA-1006-01A", "case_id": "case-1006", "case_submitter_id": "TCGA-AA-1006", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1007-01A", "sample_submitter_id": "TCGA-AA-1007-01A", "case_id": "case-1007", "case_submitter_id": "TCGA-AA-1007", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1008-01A", "sample_submitter_id": "TCGA-AA-1008-01A", "case_id": "case-1008", "case_submitter_id": "TCGA-AA-1008", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1009-01A", "sample_submitter_id": "TCGA-AA-1009-01A", "case_id": "case-1009", "case_submitter_id": "TCGA-AA-1009", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1009-01B", "sample_submitter_id": "TCGA-AA-1009-01B", "case_id": "case-1009", "case_submitter_id": "TCGA-AA-1009", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1010-01A", "sample_submitter_id": "TCGA-AA-1010-01A", "case_id": "case-1010", "case_submitter_id": "TCGA-AA-1010", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1011-01A", "sample_submitter_id": "TCGA-AA-1011-01A", "case_id": "case-1011", "case_submitter_id": "TCGA-AA-1011", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1012-01A", "sample_submitter_id": "TCGA-AA-1012-01A", "case_id": "case-1012", "case_submitter_id": "TCGA-AA-1012", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
    {"sample_id": "sample-1013-01A", "sample_submitter_id": "TCGA-AA-1013-01A", "case_id": "case-1013", "case_submitter_id": "TCGA-AA-1013", "sample_type": "Primary Tumor", "tissue_type": "Tumor", "tumor_descriptor": "Primary"},
]

PRIMARY_SAMPLE_COUNT = 14


def _gene_rows():
    return sop.load_gene_table()


def write_matrix(path: Path, genes, samples, *, raw: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("\t".join([*sop.GENE_FIELDS, *samples]) + "\n")
        for index, gene in enumerate(genes):
            values = []
            for column in range(len(samples)):
                number = (index + column) % 11
                values.append(str(number) if raw else sop.display_value(str(number)))
            handle.write("\t".join([gene[field] for field in sop.GENE_FIELDS] + values) + "\n")


def sample_rows() -> list[dict[str, str]]:
    rows = []
    for order, item in enumerate(UNIVERSE, 1):
        rows.append({
            "sample_order": str(order), "project_id": "TCGA-BRCA",
            "case_id": item["case_id"], "case_submitter_id": item["case_submitter_id"],
            "sample_id": item["sample_id"], "sample_submitter_id": item["sample_submitter_id"],
            "sample_type": item["sample_type"], "tissue_type": item["tissue_type"],
            "tumor_descriptor": item["tumor_descriptor"], "specimen_type": "Solid Tissue",
            "preservation_method": "FFPE", "portion_is_ffpe": "true", "candidate_file_count": "1",
            "selected_file_id": f"file-{item['sample_id']}", "selected_file_name": f"{item['sample_submitter_id']}.tsv",
            "disposition": "ACCEPTED", "reason_code": "broad_gdac_rna_precedence",
            "transfer_status": "DELIVERED", "transfer_reason": "",
        })
    return rows


def mapping_rows() -> list[dict[str, str]]:
    rows = []
    for order, item in enumerate(UNIVERSE, 1):
        rows.append({
            "sample_order": str(order), "project_id": "TCGA-BRCA",
            "case_id": item["case_id"], "case_submitter_id": item["case_submitter_id"],
            "sample_id": item["sample_id"], "sample_submitter_id": item["sample_submitter_id"],
            "sample_type": item["sample_type"], "tissue_type": item["tissue_type"],
            "tumor_descriptor": item["tumor_descriptor"], "specimen_type": "Solid Tissue",
            "preservation_method": "FFPE", "portion_id": f"portion-{item['sample_id']}",
            "portion_submitter_id": f"{item['sample_submitter_id']}-portion", "portion_is_ffpe": "true",
            "analyte_id": f"analyte-{item['sample_id']}", "analyte_submitter_id": f"{item['sample_submitter_id']}-R",
            "analyte_type": "R", "aliquot_id": f"aliquot-{item['sample_id']}",
            "aliquot_submitter_id": f"{item['sample_submitter_id']}-01R-0734", "file_id": f"file-{item['sample_id']}",
            "file_name": f"{item['sample_submitter_id']}.tsv", "plate_key": "0734",
            "candidate_status": "ELIGIBLE", "selected": "true", "selection_reason": "broad_gdac_rna_precedence",
            "annotation_ids": "", "transfer_status": "DELIVERED", "transfer_attempts": "1", "transfer_reason": "",
        })
    return rows


def source_rows() -> list[dict[str, str]]:
    rows = []
    for item in UNIVERSE:
        rows.append({
            "project_id": "TCGA-BRCA", "gdc_data_release": "46.0", "file_id": f"file-{item['sample_id']}",
            "file_name": f"{item['sample_submitter_id']}.tsv", "md5sum": "0" * 32,
            "file_size": "1024", "manifest_state": "released", "access": "open", "file_state": "released",
            "repository": "Harmonized", "data_category": "Transcriptome Profiling",
            "data_type": "Gene Expression Quantification", "experimental_strategy": "RNA-Seq",
            "data_format": "TSV", "analysis_id": "analysis-1", "workflow_type": "STAR - Counts", "workflow_version": "1",
        })
    return rows


def write_accepted_tree(root: Path, *, version: str = sop.VERSION, scope: str = "All samples", gene_type: str = "ALL", derived: bool = False, status: str = "COMPLETE") -> dict[str, object]:
    """Write a structurally exact accepted result tree for reuse tests."""
    genes = _gene_rows()
    samples = sample_rows()
    mappings = mapping_rows()
    sources = source_rows()
    delivered_ids = [item["sample_id"] for item in UNIVERSE]
    if status == "PARTIAL":
        samples[-1]["transfer_status"] = "FAILED"
        samples[-1]["transfer_reason"] = "permanent_transfer_failure_after_three_attempts"
        mappings[-1]["transfer_status"] = "FAILED"
        mappings[-1]["transfer_attempts"] = "failed_after_three_attempts"
        mappings[-1]["transfer_reason"] = "permanent_transfer_failure_after_three_attempts"
        delivered_ids = delivered_ids[:-1]
    root.parent.mkdir(parents=True, exist_ok=True)
    sop.make_tree(root)
    paths = sop.output_paths(root, "TCGA-BRCA")
    json_dump = sop.json_dump
    json_dump(paths["snapshot"], {
        "sop_name": sop.PRODUCT_NAME, "sop_version": version, "project_id": "TCGA-BRCA",
        "gdc_data_release": "46.0", "gdc_status_tuple": {},
        "project": {"project_id": "TCGA-BRCA", "name": "Breast Invasive Carcinoma", "state": "open", "released": True, "program": {"program_id": "TCGA"}},
        "cases": [{"case_id": item["case_id"], "submitter_id": item["case_submitter_id"]} for item in UNIVERSE],
        "eligible_files": [{"file_id": f"file-{item['sample_id']}", "file_name": f"{item['sample_submitter_id']}.tsv"} for item in UNIVERSE],
        "annotations": [], "status_gates": [], "api_calls": [],
        "sample_disposition": samples, "sample_file_mapping": mappings,
    })
    sop.write_tsv(paths["project_summary"], PROJECT_SUMMARY_FIELDS, [{
        "project_id": "TCGA-BRCA", "project_name": "Breast Invasive Carcinoma", "program_id": "TCGA", "project_state": "open",
        "project_released": "true", "gdc_data_release": "46.0", "gdc_data_release_date": "2026-08-10", "project_case_count": "5",
        "project_sample_count": "5", "expression_available_sample_count": "5", "delivered_sample_count": str(len(delivered_ids)),
        "selected_file_count": "5", "selected_source_bytes": "5120", "complete_or_partial": status,
    }])
    sop.write_tsv(paths["sample_disposition"], sop.SAMPLE_FIELDS, samples)
    sop.write_tsv(paths["mapping"], sop.MAPPING_FIELDS, mappings)
    copied = sop.shutil.copyfile(sop.GENCODE_RESOURCE, paths["gene_annotation"])
    sop.write_tsv(paths["entity_annotations"], sop.ANNOTATION_OUTPUT_FIELDS, [])
    delivery_samples = [item["sample_submitter_id"] for item in UNIVERSE if item["sample_id"] in delivered_ids]
    write_matrix(paths["canonical_raw"], genes, delivery_samples, raw=True)
    write_matrix(paths["canonical_display"], genes, delivery_samples, raw=False)
    derived_paths: list[Path] = []
    if derived:
        derived_paths = sop.derived_pair_paths(root, "TCGA-BRCA", scope, gene_type)
        chosen = {row["sample_submitter_id"] for row in samples if row["transfer_status"] == "DELIVERED" and sop.scope_member(row, scope)}
        sop.derive_matrix(paths["canonical_raw"], derived_paths[0], gene_type, chosen)
        sop.derive_matrix(paths["canonical_display"], derived_paths[1], gene_type, chosen)
    sop.write_tsv(paths["status"], sop.STATUS_FIELDS, [{"gate": "S0", "checked_at_utc": "2026-09-30T00:00:00Z", "data_release_version": "46.0", "data_release_date": "2026-08-10", "api_status": "OK", "api_tag": "8.5.0", "api_commit": "commit", "matched_authorized_state": "true"}])
    sop.write_tsv(paths["source_manifest"], sop.SOURCE_MANIFEST_FIELDS, sources)
    sop.write_tsv(paths["validation"], sop.VALIDATION_FIELDS, [{"check_id": "gencode_v36_axis", "status": "PASS", "expected": "60660", "observed": "60660", "detail": "fixture"}])
    selected_mappings = [row for row in mappings if row["transfer_status"] == "DELIVERED"]
    successful_rows = [row for row in selected_mappings if row["sample_id"] in delivered_ids]
    planned_ids = sorted([row["sample_id"] for row in mappings], key=sop.ascii_sort_key)
    successful_ids = sorted(delivered_ids, key=sop.ascii_sort_key)
    failed_ids = sorted(set(planned_ids) - set(successful_ids), key=sop.ascii_sort_key)
    run_id = f"fixture-{version}-run"
    manifest: dict[str, object] = {
        "schema_version": version, "sop_name": sop.PRODUCT_NAME, "sop_version": version,
        "run_id": run_id, "candidate_id": run_id, "repair": None, "status": status, "project_id": "TCGA-BRCA",
        "output_root": str(root), "started_at_utc": "2026-09-30T00:00:00Z", "completed_at_utc": "2026-09-30T01:00:00Z",
        "gdc_status": {"data_release_version": "46.0", "data_release_date": "2026-08-10", "api_status": "OK", "api_tag": "8.5.0", "api_commit": "commit"},
        "gdc_data_release": "46.0", "planning_release": "46.0", "expression_contract": sop.EXPRESSION_FILTER,
        "sample_unit": "one unique GDC sample per column", "sample_scope": scope, "gene_type": gene_type,
        "canonical_raw": paths["canonical_raw"].relative_to(root).as_posix(), "canonical_display": paths["canonical_display"].relative_to(root).as_posix(),
        "canonical_gene_rows": len(genes), "canonical_sample_columns": len(delivery_samples),
        "derived_artifacts": [path.relative_to(root).as_posix() for path in derived_paths],
        "selected_file_count": len(mappings), "planned_sample_ids": planned_ids,
        "planned_targets": {row["sample_id"]: {"sample_id": row["sample_id"], "sample_submitter_id": row["sample_submitter_id"], "file_id": row["file_id"], "file_name": row["file_name"], "md5sum": "0" * 32, "file_size": "1024"} for row in mappings},
        "delivered_sample_count": len(successful_ids), "failed_sample_count": len(failed_ids),
        "delivered_sample_ids": successful_ids, "successful_sample_ids": successful_ids, "failed_sample_ids": failed_ids,
        "delivered_sample_set_hash": sop.delivered_sample_set_hash(successful_rows),
        "download_backend": "GDC Data Transfer Tool 2.3.0", "dtt_absolute_path": "/fixture/gdc-client", "dtt_version": "2.3.0", "dtt_architecture": "wsl2-x86_64",
        "download_attempts": [], "resume_fingerprint": "fixture-fingerprint",
        "request_fingerprint": sop.request_fingerprint("TCGA-BRCA", scope, gene_type),
        "gencode_table_sha256": sop.sha256_file(sop.GENCODE_RESOURCE), "gene_axis_sha256": sop.gene_axis_sha(genes),
        "source_universe": {"project_id": "TCGA-BRCA", "fixture": True}, "source_universe_hash": sop.stable_sha256({"project_id": "TCGA-BRCA", "fixture": True}),
        "source_cleanup_status": "PASS", "reserved_empty_directories": ["04_results", "05_figures"], "no_clobber_publication": True,
    }
    if version in {"1.2.0", "1.2.1", sop.VERSION}:
        manifest.update({
            "canonical_core_run_id": run_id,
            "canonical_raw_sha256": sop.sha256_file(paths["canonical_raw"]),
            "canonical_display_sha256": sop.sha256_file(paths["canonical_display"]),
            "derived_generation": None, "subtype_evidence": {},
        })
    sop.json_dump(paths["run_manifest"], manifest)
    (root / "README.md").write_text(f"# TCGA-BRCA — Run report\n\nfixture {version}\n", encoding="utf-8")
    (paths["report"]).write_text(f"# {sop.PRODUCT_NAME} run report: TCGA-BRCA\n", encoding="utf-8")
    (paths["log"]).write_text("2026-09-30T00:00:00Z fixture\n", encoding="utf-8")
    rows = sop.artifact_rows(root)
    sop.write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), rows)
    paths["success"].write_text(f"status={status}\nrun_id={run_id}\nartifact_inventory_sha256={sop.sha256_file(paths['inventory'])}\n", encoding="utf-8")
    return {"root": root, "manifest": manifest, "run_id": run_id, "delivered_ids": successful_ids, "genes": genes}


def make_workbook(path: Path, records: list[dict[str, str]], *, sheet: str | None = None, headers: list[str] | None = None, duplicate_identity: str | None = None, drop_header: str | None = None) -> Path:
    """Create a narrow synthetic workbook with the pinned structure.

    ``records`` are dicts keyed by column header.  The writer emits inline
    strings, which is one of the two forms the product's narrow reader handles.
    """
    sheet_name = sheet or sop.SUBTYPE_EVIDENCE["worksheet"]
    headers = list(headers or sop.SUBTYPE_REQUIRED_HEADERS)
    if drop_header:
        headers = [name for name in headers if name != drop_header]

    def column_ref(index: int) -> str:
        letters = ""
        index += 1
        while index:
            index, remainder = divmod(index - 1, 26)
            letters = chr(65 + remainder) + letters
        return letters

    def row_xml(number: int, values: list[str]) -> str:
        cells = "".join(f'<c r="{column_ref(index)}{number}" t="inlineStr"><is><t>{escape(value)}</t></is></c>' for index, value in enumerate(values) if value != "")
        return f'<row r="{number}">{cells}</row>'

    rows = [row_xml(1, headers)]
    payload = [dict(record) for record in records]
    if duplicate_identity:
        payload.append({**records[0], sop.SUBTYPE_EVIDENCE["identity_field"]: duplicate_identity} if records else {})
    for number, record in enumerate(payload, 2):
        rows.append(row_xml(number, [str(record.get(header, "")) for header in headers]))
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        + "".join(rows) + "</sheetData></worksheet>"
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{escape(sheet_name)}" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        "</Relationships>"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with sop.zipfile.ZipFile(path, "w", sop.zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/workbook.xml", workbook_xml)
        archive.writestr("xl/_rels/workbook.xml.rels", rels_xml)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return path


def workbook_records() -> list[dict[str, str]]:
    """Published-style rows covering the whole truth table and CLOW/missing cases."""
    identity = sop.SUBTYPE_EVIDENCE["identity_field"]
    tumor_normal = sop.SUBTYPE_EVIDENCE["tumor_or_normal_field"]
    fields = sop.SUBTYPE_EVIDENCE["fields"]

    def row(clid: str, kind: str, pam50: str, er: str, pr: str, her2: str) -> dict[str, str]:
        return {identity: clid, tumor_normal: kind, fields["pam50"]: pam50, fields["er"]: er, fields["pr"]: pr, fields["her2"]: her2}

    return [
        # determinate HR+/HER2-, and the second vial deliberately has no row
        row("TCGA-AA-1000-01A", "Tumor", "LumA", "Positive", "Positive", "Negative"),
        # CLOW is outside the five-class taxonomy and ER is indeterminate
        row("TCGA-AA-1001-01A", "Tumor", "CLOW", "Indeterminate", "Negative", "Indeterminate"),
        # non-Primary rows must never enter subtype matrices
        row("TCGA-AA-1002-11A", "normal", "True Normal", "Not Applicable", "Not Applicable", "Not Applicable"),
        row("TCGA-AA-1003-06A", "Tumor", "HER2E", "N/A", "N/A", "N/A"),
        row("TCGA-AA-1004-01A", "Tumor", "Basal", "Negative", "Positive", "Positive"),
        row("TCGA-AA-1005-01A", "Tumor", "HER2E", "Negative", "Negative", "Positive"),
        row("TCGA-AA-1006-01A", "Tumor", "Basal", "Negative", "Negative", "Negative"),
        row("TCGA-AA-1007-01A", "Tumor", "LumB", "[Not Evaluated]", "[Not Evaluated]", "Negative"),
        row("TCGA-AA-1008-01A", "Tumor", "normal-like", "Positive", "Negative", "CopyNum Not Available"),
        # one case with two Primary samples: PAM50 stays sample-level, receptor conflicts
        row("TCGA-AA-1009-01A", "Tumor", "LumA", "Positive", "Positive", "Negative"),
        row("TCGA-AA-1009-01B", "Tumor", "LumB", "Negative", "Negative", "Negative"),
        # PR indeterminate, PR not evaluated, and a non-tumor row for a Primary column
        row("TCGA-AA-1010-01A", "Tumor", "HER2E", "Negative", "Indeterminate", "Negative"),
        row("TCGA-AA-1011-01A", "Tumor", "HER2E", "Negative", "[Not Evaluated]", "Positive"),
        row("TCGA-AA-1012-01A", "normal", "True Normal", "Not Applicable", "Not Applicable", "Not Applicable"),
    ]


def patch_evidence_hash(workbook: Path):
    """Point the pinned identity at a fixture workbook for the test duration."""
    digest = sop.sha256_file(workbook)
    patcher = sop_patch_dict(workbook, digest)
    return patcher, digest


def sop_patch_dict(workbook: Path, digest: str):
    from unittest.mock import patch
    return patch.dict(sop.SUBTYPE_EVIDENCE, {"artifact_sha256": digest})
