#!/usr/bin/env python3
"""Stage C per-project verification against the published result tree.

Stage-local validation helper; not part of the product bundle. Reuses the
product's own 08_manifest facts and does not create a second scientific
authority. Matrices are streamed so the largest project stays within memory.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

BASE = Path("/home/yangeforever/SOP_GDC_Validation/stage-c")
HOME = BASE / "home"
PUBLIC = HOME / "Lab_Project" / "Public_GDC"
GENE_ROWS = 60660
SAMPLE_ROWS = 200  # evenly spaced gene rows inspected per project
TECHNICAL_ROWS = {"N_unmapped", "N_multimapping", "N_noFeature", "N_ambiguous"}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_tsv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def verify(project_id):
    code = project_id.replace("TCGA-", "")
    root = PUBLIC / f"TCGA_{code}"
    result = {"project_id": project_id, "result_root": str(root), "problems": []}

    def problem(message):
        result["problems"].append(message)

    if not root.is_dir():
        result["status"] = "MISSING"
        problem("result tree is absent")
        return result

    manifest_path = root / "08_manifest" / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    result.update({
        "status": manifest.get("status", ""),
        "scope": manifest.get("sample_scope", ""),
        "gene_type": manifest.get("gene_type", ""),
        "selected_file_count": int(manifest.get("selected_file_count", -1)),
        "delivered_sample_count": int(manifest.get("delivered_sample_count", -1)),
        "failed_sample_count": int(manifest.get("failed_sample_count", -1)),
        "candidate_id": manifest.get("candidate_id", ""),
        "gdc_release": manifest.get("gdc_data_release", ""),
        "run_manifest_sha256": sha256(manifest_path),
    })
    if result["scope"] != "All samples" or result["gene_type"] != "ALL":
        problem(f"unexpected frozen selection {result['scope']}+{result['gene_type']}")
    if result["selected_file_count"] != result["delivered_sample_count"] + result["failed_sample_count"]:
        problem("selected/delivered/failed counts do not add up")
    if result["status"] == "COMPLETE" and result["failed_sample_count"] != 0:
        problem("COMPLETE with failed samples")
    if result["status"] == "PARTIAL" and result["failed_sample_count"] == 0:
        problem("PARTIAL without failed samples")
    if result["delivered_sample_count"] != int(manifest.get("canonical_sample_columns", -1)):
        problem("delivered count differs from canonical_sample_columns")

    disposition = read_tsv(root / "01_metadata" / f"TCGA_{code}_sample_disposition.tsv")
    delivered_submitters = sorted(row["sample_submitter_id"] for row in disposition if row["transfer_status"] == "DELIVERED")
    if len(delivered_submitters) != result["delivered_sample_count"]:
        problem("disposition DELIVERED count differs from manifest delivered count")

    mapping_rows = read_tsv(root / "01_metadata" / f"TCGA_{code}_sample_file_mapping.tsv")
    selected_rows = [row for row in mapping_rows if row.get("selected") == "true"]
    selected_files = [row["file_id"] for row in selected_rows]
    selected_samples = [row["sample_submitter_id"] for row in selected_rows]
    if any(row["project_id"] != project_id for row in mapping_rows):
        problem("mapping contains foreign project membership")
    if len(selected_files) != len(set(selected_files)):
        problem("a selected file appears more than once in the mapping")
    if len(selected_samples) != len(set(selected_samples)):
        problem("a selected sample appears more than once in the mapping")
    if len(selected_files) != result["selected_file_count"]:
        problem("selected mapping rows differ from the manifest selected_file_count")
    if any(row.get("candidate_status") != "ELIGIBLE" for row in selected_rows):
        problem("a selected mapping row is not ELIGIBLE")
    if not set(delivered_submitters) <= set(selected_samples):
        problem("delivered samples are not a subset of the planned selected set")

    inventory_path = root / "08_manifest" / "artifact_inventory.tsv"
    success_path = root / "SUCCESS"
    inventory_rows = read_tsv(inventory_path)
    success_lines = success_path.read_text(encoding="utf-8").splitlines()
    if success_lines[0] != f"status={result['status']}":
        problem("SUCCESS marker status differs from run manifest")
    if success_lines[2] != f"artifact_inventory_sha256={sha256(inventory_path)}":
        problem("SUCCESS marker inventory hash mismatch")
    result["inventory_sha256"] = sha256(inventory_path)
    result["inventory_entries"] = len(inventory_rows)
    inventory_ok = True
    for row in inventory_rows:
        path = root / row["relative_path"]
        if not path.is_file() or str(path.stat().st_size) != row["size_bytes"] or sha256(path) != row["sha256"]:
            inventory_ok = False
            problem(f"inventory mismatch: {row['relative_path']}")
    result["inventory_ok"] = inventory_ok

    checks = read_tsv(root / "08_manifest" / "validation_checks.tsv")
    statuses = {row["status"] for row in checks}
    result["validation_checks"] = len(checks)
    result["validation_pass"] = sum(1 for row in checks if row["status"] == "PASS")
    if statuses != {"PASS"}:
        problem(f"validation checks not all PASS: {sorted(statuses)}")

    raw = next((root / "03_expression").glob("*all_samples_all_genes_unstranded_raw_counts.tsv"), None)
    display = next((root / "03_expression").glob("*all_samples_all_genes_log2_fpkm_uq_plus_1.tsv"), None)
    if raw is None or display is None:
        problem("canonical matrix pair is missing")
        return result

    sample_indexes = None
    sampled = {}
    seen_ids = set()
    row_count = 0
    sample_indexes_target = sorted({(index * GENE_ROWS) // SAMPLE_ROWS for index in range(SAMPLE_ROWS)})
    sample_indexes_target = set(sample_indexes_target)
    with raw.open(newline="", encoding="utf-8") as raw_handle, display.open(newline="", encoding="utf-8") as display_handle:
        raw_reader = csv.reader(raw_handle, delimiter="\t")
        display_reader = csv.reader(display_handle, delimiter="\t")
        raw_header = next(raw_reader)
        display_header = next(display_reader)
        if raw_header[:5] != ["gdc_gene_id", "official_gene_symbol", "entrez_gene_id", "ensembl_gene_id", "gene_type"]:
            problem("canonical gene identity columns are not the five-column axis")
        if raw_header != display_header:
            problem("canonical raw/display headers differ")
        sample_columns = raw_header[5:]
        sample_indexes = sorted({0, len(sample_columns) // 2, len(sample_columns) - 1})
        for raw_row, display_row in zip(raw_reader, display_reader):
            if raw_row[:5] != display_row[:5]:
                problem(f"gene identity differs between raw and display at row {row_count}")
                break
            gene_id = raw_row[0]
            if gene_id in seen_ids:
                problem(f"duplicate gene id on the canonical axis: {gene_id}")
                break
            seen_ids.add(gene_id)
            if gene_id in TECHNICAL_ROWS:
                problem("STAR technical row present")
                break
            if row_count in sample_indexes_target:
                sampled[row_count] = (raw_row, display_row)
            row_count += 1

    result["matrix_rows"] = row_count
    result["matrix_columns"] = len(sample_columns)
    result["matrix_cols"] = len(sample_columns)
    result["sample_columns"] = len(sample_columns)
    if row_count != GENE_ROWS:
        problem(f"canonical raw rows {row_count} != {GENE_ROWS}")
    if len(set(sample_columns)) != len(sample_columns):
        problem("duplicate sample column labels")
    if set(sample_columns) != set(delivered_submitters):
        problem("sample columns do not match the delivered disposition set")
    if sample_columns != sorted(sample_columns):
        problem("sample columns are not in canonical byte order")

    derived = [path for path in (root / "03_expression").glob("*.tsv") if path not in {raw, display}]
    if derived:
        problem(f"unexpected derived artifacts: {[path.name for path in derived]}")

    checked = 0
    for index in sorted(sampled):
        raw_row, display_row = sampled[index]
        for column in sample_indexes:
            raw_value = raw_row[5 + column]
            display_value = display_row[5 + column]
            checked += 1
            if raw_value == "NA":
                if display_value != "NA":
                    problem(f"raw NA without display NA at row {index} column {column}")
                continue
            try:
                count = int(raw_value)
            except ValueError:
                problem(f"raw value is not an integer at row {index} column {column}: {raw_value!r}")
                continue
            if count < 0:
                problem(f"negative raw count at row {index} column {column}")
            if count == 0 and display_value != "0":
                problem(f"raw zero without display zero at row {index} column {column}: {display_value!r}")
            if count > 0 and display_value == "NA":
                problem(f"positive raw count with NA display at row {index} column {column}")
    result["values_checked"] = checked

    readme = (root / "README.md").read_text(encoding="utf-8")
    headings = [f"## {index}. " for index in range(1, 8)]
    positions = [readme.index(heading) for heading in headings if heading in readme]
    result["readme_sections"] = len(positions)
    if len(positions) != 7:
        problem("Run README does not contain the seven sections")
    elif positions != sorted(positions):
        problem("Run README sections are out of order")
    if "## 2. Methods draft" in readme and "## 3. Key outputs" in readme:
        methods = readme.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0].replace("\n", " ")
        sentences = [part for part in methods.split(". ") if part.strip()]
        result["readme_methods_sentences"] = len(sentences)
        if not 1 <= len(sentences) <= 3:
            problem(f"Methods sentence count {len(sentences)} exceeds the contract")
    expected_line = f"- **Delivered:** {result['delivered_sample_count']} of {result['selected_file_count']} planned samples"
    if expected_line not in readme:
        problem("Run README delivered line does not match the manifest counts")
    if "Machine-readable details" in readme:
        problem("Run README retains the machine-record closing line")

    result["problems_count"] = len(result["problems"])
    return result


def main():
    project_id = sys.argv[1]
    result = verify(project_id)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
