#!/usr/bin/env python3
"""Verify the Stage C Formal-v1.1.0 TCGA-BRCA reconstruction and write its record.

Checks the real v1.1.0 accepted tree against the frozen release-46 oracle
expectations and emits the reconstruction identity record used by the Stage C
continuation evidence.  Read-only.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

ORACLE = {"delivered": 1226, "primary": 1106, "cases": 1095, "rows": 60660}


def load_engine(engine_path: Path):
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("sop_gdc_001_stage_c_verify", engine_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--project", default="TCGA-BRCA")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--engine", type=Path, required=True, help="product engine module to verify with (Formal v1.1.0 extracted engine for the reconstruction; Stage C engine after upgrade)")
    args = parser.parse_args(argv)
    sop = load_engine(args.engine)
    root = args.root
    problems: list[str] = []
    facts: dict[str, object] = {"root": str(root)}

    def check(condition: bool, message: str) -> None:
        if not condition:
            problems.append(message)

    plan = sop.load_accepted_plan(root, args.project)
    sop.verify_published(root, args.project)
    manifest = plan["manifest"]
    paths = sop.output_paths(root, args.project)
    facts["status"] = plan["status"]
    facts["run_id"] = plan["run_id"]
    facts["gdc_data_release"] = manifest.get("gdc_data_release")
    facts["planning_release"] = plan["planning_release"]
    facts["started_at_utc"] = manifest.get("started_at_utc")
    facts["completed_at_utc"] = manifest.get("completed_at_utc")
    facts["source_universe_hash"] = manifest.get("source_universe_hash")
    facts["resume_fingerprint"] = manifest.get("resume_fingerprint")
    check(plan["status"] == "COMPLETE", "v1.1.0 reconstruction status is not COMPLETE")
    check(facts["gdc_data_release"] == "46.0", f"reconstruction GDC release {facts['gdc_data_release']} != 46.0")
    facts["delivered_samples"] = len(plan["successful_sample_ids"])
    check(len(plan["successful_sample_ids"]) == ORACLE["delivered"], f"delivered samples {len(plan['successful_sample_ids'])} != {ORACLE['delivered']}")
    check(len(plan["failed_sample_ids"]) == 0, "reconstruction contains failed samples")
    primary = [row for row in plan["sample_rows"] if row.get("disposition") == "ACCEPTED" and row.get("tissue_type") == "Tumor" and row.get("tumor_descriptor") == "Primary"]
    cases = {row["case_submitter_id"] for row in primary}
    facts["primary_samples"] = len(primary)
    facts["cases"] = len(cases)
    check(len(primary) == ORACLE["primary"], f"Primary Tumor samples {len(primary)} != {ORACLE['primary']}")
    check(len(cases) == ORACLE["cases"], f"Primary Tumor cases {len(cases)} != {ORACLE['cases']}")

    genes = sop.load_gene_table()
    expected_samples = sorted({plan["selected_by_sample"][sample_id]["sample_submitter_id"] for sample_id in plan["successful_sample_ids"]}, key=sop.ascii_sort_key)
    raw_header, raw_ids = sop.validate_matrix(paths["canonical_raw"], genes, expected_samples, False)
    display_header, display_ids = sop.validate_matrix(paths["canonical_display"], genes, expected_samples, True)
    check(len(raw_ids) == ORACLE["rows"] == len(display_ids), "canonical gene axis is not 60,660 rows")
    check(raw_header == display_header, "canonical raw/display axes differ")
    check(raw_header[5:] == expected_samples, "canonical columns are not the delivered samples in canonical order")
    facts["canonical_raw"] = {"path": str(paths["canonical_raw"]), "size": paths["canonical_raw"].stat().st_size, "sha256": sop.sha256_file(paths["canonical_raw"])}
    facts["canonical_display"] = {"path": str(paths["canonical_display"]), "size": paths["canonical_display"].stat().st_size, "sha256": sop.sha256_file(paths["canonical_display"])}
    facts["canonical_gene_rows"] = len(raw_ids)
    facts["canonical_sample_columns"] = len(raw_header) - 5

    readme = (root / "README.md").read_text(encoding="utf-8")
    headings = ["## 1. Run summary", "## 2. Methods draft", "## 3. Key outputs", "## 4. Next steps", "## 5. Inputs and task scope", "## 6. Processing and interpretation", "## 7. Checks and limitations"]
    positions = [readme.find(item) for item in headings]
    check(all(position >= 0 for position in positions) and positions == sorted(positions), "Run README seven-section order is invalid")
    methods = readme.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0]
    sentences = [part for part in methods.replace("\n", " ").split(". ") if part.strip()]
    facts["methods_sentences"] = len(sentences)
    check(len(sentences) <= 3, "Run README Methods exceeds three sentences")

    subtype_folders = sorted(path.name for path in (root / "03_expression").iterdir() if path.is_dir())
    facts["subtype_folders"] = subtype_folders
    check(subtype_folders == [], "v1.1.0 reconstruction unexpectedly contains subtype folders")
    derived = sorted(sop.text(value) for value in (manifest.get("derived_artifacts") or []))
    facts["derived_artifacts"] = derived
    check(derived == [], "default All samples + All reconstruction unexpectedly contains derived artifacts")
    check(not manifest.get("subtype_evidence"), "v1.1.0 reconstruction contains subtype evidence")
    check(not list(root.rglob("*.xlsx")), "a transient XLSX is present in the reconstruction tree")
    facts["inventory_entries"] = len(list(csv.DictReader((root / "08_manifest/artifact_inventory.tsv").open(encoding="utf-8"), delimiter="\t")))

    facts["problems"] = problems
    text = "\n".join(f"{key}\t{json.dumps(value, sort_keys=True) if isinstance(value, dict) else value}" for key, value in sorted(facts.items()) if key != "problems") + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    if args.json:
        args.json.write_text(json.dumps(facts, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    print(f"BRCA_RECONSTRUCTION_VERIFY {'PASS' if not problems else 'FAIL'}")
    for key in ("status", "run_id", "gdc_data_release", "started_at_utc", "completed_at_utc", "delivered_samples", "primary_samples", "cases", "canonical_gene_rows", "canonical_sample_columns", "methods_sentences", "derived_artifacts", "subtype_folders"):
        print(f"  {key}: {facts.get(key)}")
    print(f"  canonical_raw_sha256: {facts['canonical_raw']['sha256']}")
    print(f"  canonical_display_sha256: {facts['canonical_display']['sha256']}")
    for problem in problems:
        print(f"  PROBLEM: {problem}")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
