#!/usr/bin/env python3
"""Stage C real-context audit for an accepted SOP-GDC-001 result tree.

Verifies the Stage C checklists for the focused fresh-acquisition regression and
for accepted-core derived publication, using the product's own accepted-plan
verification plus independent matrix reconstruction.  It never mutates the tree.

Usage:
  audit_stage_c_context.py --root <TCGA_XXX tree> --project TCGA-CHOL --mode fresh
  audit_stage_c_context.py --root <TCGA_XXX tree> --project TCGA-CHOL --mode derived \
      --scope "All tumors" --gene-type protein_coding \
      --before-manifest <sha> --before-success <sha> --before-canonical-raw <sha> --before-canonical-display <sha>
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_engine():
    spec = importlib.util.spec_from_file_location("sop_gdc_001_v1_2_0_stage_c_audit", ROOT / "SOP_GDC_001_v1.2.0.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--mode", choices=("fresh", "derived"), required=True)
    parser.add_argument("--scope", default="")
    parser.add_argument("--gene-type", default="")
    parser.add_argument("--before-manifest", default="")
    parser.add_argument("--before-success", default="")
    parser.add_argument("--before-canonical-raw", default="")
    parser.add_argument("--before-canonical-display", default="")
    parser.add_argument("--expect-unchanged", action="store_true")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    sop = load_engine()
    root = args.root
    problems: list[str] = []
    facts: dict[str, object] = {"root": str(root), "project": args.project, "mode": args.mode}

    def check(condition: bool, message: str) -> None:
        if not condition:
            problems.append(message)

    plan = sop.load_accepted_plan(root, args.project)
    sop.verify_published(root, args.project)
    manifest = plan["manifest"]
    paths = sop.output_paths(root, args.project)
    facts["status"] = plan["status"]
    facts["accepted_run_id"] = plan["run_id"]
    facts["core_run_id"] = sop.text(manifest.get("canonical_core_run_id"))
    facts["delivered_samples"] = len(plan["successful_sample_ids"])

    check(plan["status"] == "COMPLETE", "accepted status is not COMPLETE")
    check(bool(facts["core_run_id"]), "canonical_core_run_id is missing")
    for key in ("canonical_raw_sha256", "canonical_display_sha256"):
        recorded = sop.text(manifest.get(key))
        check(bool(recorded), f"{key} is missing")
        facts[key] = recorded
    check(sop.text(manifest.get("canonical_raw_sha256")) == sop.sha256_file(paths["canonical_raw"]), "canonical_raw_sha256 does not match the canonical raw file")
    check(sop.text(manifest.get("canonical_display_sha256")) == sop.sha256_file(paths["canonical_display"]), "canonical_display_sha256 does not match the canonical display file")

    # Canonical matrix axis and value semantics, full universe.
    genes = sop.load_gene_table()
    expected_samples = sorted({plan["selected_by_sample"][sample_id]["sample_submitter_id"] for sample_id in plan["successful_sample_ids"]}, key=sop.ascii_sort_key)
    raw_header, raw_gene_ids = sop.validate_matrix(paths["canonical_raw"], genes, expected_samples, False)
    display_header, display_gene_ids = sop.validate_matrix(paths["canonical_display"], genes, expected_samples, True)
    check(len(genes) == 60660 and len(raw_gene_ids) == 60660, "canonical raw is not 60,660 gene rows")
    check(raw_header == display_header and raw_gene_ids == display_gene_ids, "canonical raw/display axes differ")
    check(raw_header[5:] == expected_samples, "canonical sample columns are not the delivered set in byte order")
    check(len(set(raw_header[5:])) == len(raw_header[5:]), "duplicate canonical sample column")
    facts["canonical_gene_rows"] = len(raw_gene_ids)
    facts["canonical_sample_columns"] = len(raw_header) - 5

    # Run README contract.
    readme = (root / "README.md").read_text(encoding="utf-8")
    headings = ["## 1. Run summary", "## 2. Methods draft", "## 3. Key outputs", "## 4. Next steps", "## 5. Inputs and task scope", "## 6. Processing and interpretation", "## 7. Checks and limitations"]
    positions = [readme.find(item) for item in headings]
    check(all(position >= 0 for position in positions) and positions == sorted(positions), "Run README seven-section order is invalid")
    methods = readme.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0]
    sentences = [part for part in methods.replace("\n", " ").split(". ") if part.strip()]
    facts["methods_sentences"] = len(sentences)
    check(len(sentences) <= 3, "Run README Methods exceeds three sentences")

    # Expression tree inventory: only registered expression artifacts.
    registered = sop.registered_expression_paths(root, args.project, plan)
    for path in sorted((root / "03_expression").rglob("*")):
        if path.is_file() and path.relative_to(root).as_posix() not in registered:
            problems.append(f"unregistered expression artifact: {path.relative_to(root).as_posix()}")
    subtype_folders = sorted(path.name for path in (root / "03_expression").iterdir() if path.is_dir())
    facts["subtype_folders"] = subtype_folders
    if args.project != sop.SUBTYPE_PROJECT_ID:
        check(not subtype_folders, "non-BRCA project published a subtype folder")
    check(not list(root.rglob("*.xlsx")), "a raw annotation workbook is present in the accepted tree")
    facts["derived_artifacts"] = sorted(sop.text(value) for value in (manifest.get("derived_artifacts") or []))

    if args.mode == "fresh":
        # A default All samples + All fresh run must not add a derived pair.
        check(facts["derived_artifacts"] == [], "default fresh run published derived artifacts")
        check(manifest.get("derived_generation") in (None, ""), "default fresh run recorded a derived generation")
        check(not manifest.get("subtype_evidence"), "default fresh run recorded subtype evidence")
    else:
        scope, gene_type = args.scope, args.gene_type
        expected = sop.derived_pair_paths(root, args.project, scope, gene_type)
        for path in expected:
            check(path.is_file(), f"requested derived artifact is missing: {path.name}")
        if all(path.is_file() for path in expected):
            # Independent reconstruction: the derived files must be the exact
            # sample/gene subset of the accepted canonical matrices.
            delivered = [row for row in plan["sample_rows"] if row.get("transfer_status") == "DELIVERED"]
            chosen = sorted({row["sample_submitter_id"] for row in delivered if sop.scope_member(row, scope)}, key=sop.ascii_sort_key)
            gene_ids = [gene["gdc_gene_id"] for gene in genes if gene_type == "ALL" or gene["gene_type"] == gene_type]
            for index, (source, derived) in enumerate(((paths["canonical_raw"], expected[0]), (paths["canonical_display"], expected[1]))):
                wanted_columns = set(chosen)
                with source.open(encoding="utf-8", newline="") as source_handle, derived.open(encoding="utf-8", newline="") as derived_handle:
                    source_reader = csv.reader(source_handle, delimiter="\t")
                    derived_reader = csv.reader(derived_handle, delimiter="\t")
                    source_header = next(source_reader)
                    derived_header = next(derived_reader)
                    keep = [0, 1, 2, 3, 4] + [i for i, value in enumerate(source_header[5:], 5) if value in wanted_columns]
                    check(derived_header == [source_header[i] for i in keep], f"derived header is not the requested subset: {derived.name}")
                    wanted_genes = set(gene_ids)
                    seen_genes = 0
                    for source_row in source_reader:
                        if source_row[0] not in wanted_genes:
                            continue
                        derived_row = next(derived_reader, None)
                        if derived_row is None:
                            problems.append(f"derived file ended before the gene axis completed: {derived.name}")
                            break
                        seen_genes += 1
                        if derived_row[:5] != source_row[:5] or derived_row != [source_row[i] for i in keep]:
                            problems.append(f"derived values differ from the canonical subset: {derived.name}")
                            break
                    check(seen_genes == len(gene_ids), f"derived gene axis is not exact: {derived.name}")
                    check(next(derived_reader, None) is None, f"derived file has extra rows: {derived.name}")
            facts["derived_pair"] = [path.relative_to(root).as_posix() for path in expected]
            generation = manifest.get("derived_generation") or {}
            check(generation.get("requested_scope") == scope and generation.get("requested_gene_type") == gene_type, "derived_generation request does not match")
            check(generation.get("expression_downloads") == 0, "derived_generation recorded non-zero expression downloads")
        if args.expect_unchanged:
            check(args.before_manifest == sop.sha256_file(root / "08_manifest/run_manifest.json"), "manifest changed during the identical-request no-op")
            check(args.before_success == sop.sha256_file(root / "SUCCESS"), "SUCCESS changed during the identical-request no-op")

    if args.before_canonical_raw:
        check(args.before_canonical_raw == sop.sha256_file(paths["canonical_raw"]), "canonical raw bytes changed across the operation")
    if args.before_canonical_display:
        check(args.before_canonical_display == sop.sha256_file(paths["canonical_display"]), "canonical display bytes changed across the operation")

    facts["problems"] = problems
    print(f"AUDIT {'PASS' if not problems else 'FAIL'} mode={args.mode} project={args.project}")
    for key in ("status", "accepted_run_id", "core_run_id", "delivered_samples", "canonical_gene_rows", "canonical_sample_columns", "methods_sentences", "subtype_folders", "derived_artifacts"):
        print(f"  {key}: {facts.get(key)}")
    for problem in problems:
        print(f"  PROBLEM: {problem}")
    if args.json:
        args.json.write_text(json.dumps(facts, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
