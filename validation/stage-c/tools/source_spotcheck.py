#!/usr/bin/env python3
"""Stage C independent source-value spot check.

Re-acquires a small number of published source files with the installed
product's own DTT binary, then compares raw counts and log2(FPKM-UQ + 1)
values with the published matrices. Stage-local; not part of the bundle.
"""
import argparse
import csv
import hashlib
import json
import math
import random
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = Path("/home/yangeforever/SOP_GDC_Validation/stage-c")
HOME = BASE / "home"
PUBLIC = HOME / "Lab_Project" / "Public_GDC"
EVIDENCE = BASE / "evidence"
RELEASE_ROOT = HOME / ".local/share/SOP-GDC-001/releases/1.1.0"
DTT = RELEASE_ROOT / "dtt" / "wsl2-x86_64" / "gdc-client"
ROWS_PER_FILE = 12


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def md5_file(path):
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id")
    parser.add_argument("--files", type=int, default=2)
    parser.add_argument("--seed", type=int, default=20260926)
    args = parser.parse_args()

    code = args.project_id.replace("TCGA-", "")
    root = PUBLIC / f"TCGA_{code}"
    manifest = json.loads((root / "08_manifest" / "run_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("status") != "COMPLETE":
        print(f"{args.project_id}: not COMPLETE; skipping spot check")
        return 0
    source_rows = []
    with (root / "08_manifest" / "gdc_source_manifest.tsv").open(newline="", encoding="utf-8") as handle:
        source_rows = list(csv.DictReader(handle, delimiter="\t"))
    with (root / "01_metadata" / f"TCGA_{code}_sample_file_mapping.tsv").open(newline="", encoding="utf-8") as handle:
        mapping = [row for row in csv.DictReader(handle, delimiter="\t") if row["selected"] == "true"]
    by_file = {row["file_id"]: row for row in mapping}
    rng = random.Random(args.seed)
    chosen = rng.sample(source_rows, min(args.files, len(source_rows)))
    raw_matrix = next((root / "03_expression").glob("*all_samples_all_genes_unstranded_raw_counts.tsv"))
    display_matrix = next((root / "03_expression").glob("*all_samples_all_genes_log2_fpkm_uq_plus_1.tsv"))

    raw_header = open(raw_matrix, newline="", encoding="utf-8").readline().rstrip("\n").split("\t")
    display_header = open(display_matrix, newline="", encoding="utf-8").readline().rstrip("\n").split("\t")
    report = {"project_id": args.project_id, "seed": args.seed, "files": [], "problems": []}
    with tempfile.TemporaryDirectory(prefix=".stage-c-spot-", dir=BASE) as work:
        work_path = Path(work)
        for row in chosen:
            file_id = row["file_id"]
            file_name = row["file_name"]
            mapping_row = by_file.get(file_id)
            if mapping_row is None:
                report["problems"].append(f"{file_id}: not in the selected mapping")
                continue
            sample_submitter = mapping_row["sample_submitter_id"]
            if sample_submitter not in raw_header[5:]:
                report["problems"].append(f"{file_id}: sample {sample_submitter} has no matrix column")
                continue
            column = raw_header.index(sample_submitter)
            manifest_path = work_path / f"{file_id}.manifest"
            manifest_path.write_text(f"id\tfilename\tmd5\tsize\tstate\n{file_id}\t{file_name}\t{row['md5sum']}\t{row['file_size']}\treleased\n", encoding="utf-8")
            destination = work_path / file_id
            destination.mkdir()
            completed = subprocess.run(
                [str(DTT), "download", "--manifest", str(manifest_path), "--dir", str(destination),
                 "--n-processes", "1", "--no-related-files", "--no-annotations", "--no-auto-retry", "--color_off"],
                check=False, capture_output=True, text=True,
            )
            matches = [path for path in destination.rglob(file_name) if path.is_file() and file_id in path.parts]
            if completed.returncode != 0 or len(matches) != 1:
                report["problems"].append(f"{file_id}: re-acquisition failed rc={completed.returncode}")
                continue
            source_file = matches[0]
            if md5_file(source_file) != row["md5sum"] or str(source_file.stat().st_size) != row["file_size"]:
                report["problems"].append(f"{file_id}: re-acquired file identity mismatch")
                continue
            source_values = {}
            with source_file.open(newline="", encoding="utf-8") as handle:
                reader = csv.reader(handle, delimiter="\t")
                header = next(reader)
                for line in reader:
                    if line and line[0] in {"N_unmapped", "N_multimapping", "N_noFeature", "N_ambiguous"}:
                        continue
                    source_values[line[0]] = (line[3], line[8])  # unstranded, fpkm_uq_unstranded
            with raw_matrix.open(newline="", encoding="utf-8") as raw_handle, display_matrix.open(newline="", encoding="utf-8") as display_handle:
                raw_reader = csv.reader(raw_handle, delimiter="\t")
                display_reader = csv.reader(display_handle, delimiter="\t")
                next(raw_reader)
                next(display_reader)
                indexes = sorted({(index * 60660) // ROWS_PER_FILE for index in range(ROWS_PER_FILE)})
                checked, mismatches = 0, 0
                for index, (raw_row, display_row) in enumerate(zip(raw_reader, display_reader)):
                    if index not in indexes:
                        continue
                    gene_id = raw_row[0]
                    if gene_id not in source_values:
                        report["problems"].append(f"{file_id}: gene {gene_id} missing from source")
                        continue
                    source_count, source_fpkm = source_values[gene_id]
                    published_raw = raw_row[column]
                    published_display = display_row[column]
                    checked += 1
                    expected_raw = source_count if source_count not in {"", "NA"} else "NA"
                    try:
                        expected_display = "NA" if source_fpkm in {"", "NA"} else format(math.log2(float(source_fpkm) + 1.0), ".12g")
                    except ValueError:
                        expected_display = "NA"
                    if published_raw != expected_raw or published_display != expected_display:
                        mismatches += 1
                        report["problems"].append(
                            f"{file_id} gene {gene_id}: source=({expected_raw},{expected_display}) matrix=({published_raw},{published_display})"
                        )
            report["files"].append({
                "file_id": file_id, "file_name": file_name, "md5": row["md5sum"], "size": row["file_size"],
                "sample_submitter_id": sample_submitter, "column_index": column,
                "values_checked": checked, "mismatches": mismatches,
            })
            print(f"{args.project_id} {file_id}: checked {checked} values, mismatches {mismatches}", flush=True)
    (EVIDENCE / "spotcheck").mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "spotcheck" / f"{args.project_id}.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"project": args.project_id, "files": len(report["files"]), "problems": report["problems"]}, indent=2))
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
