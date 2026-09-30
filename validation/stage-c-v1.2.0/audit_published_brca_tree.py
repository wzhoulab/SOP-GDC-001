#!/usr/bin/env python3
"""Stage C full real-tree audit for a published TCGA-BRCA subtype generation.

Reads the accepted result tree, verifies the single authority, and for every
published subtype system/gene-type set audits the assignment record against the
published class matrices over the entire eligible Primary Tumor universe:
coverage, partition, ordering, exact canonical value subsets, gene axis,
provenance, inventory, README wording, and the known edge categories.

Read-only.  No network access; the pinned authority identity is compared against
the recorded manifest evidence and the frozen constants.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

ORACLE = {
    "primary_columns": 1106,
    "pam50": {"Luminal A": 565, "Luminal B": 217, "HER2-enriched": 82, "Basal-like": 186, "Normal-like": 39, "Unclassified": 17},
    "pam50_reasons": {"published_class_outside_pam50_taxonomy_clow": 5, "no_published_assignment_for_sample_identity": 12},
    "clinical": {"HR+/HER2-": 693, "HR+/HER2+": 126, "HR-/HER2+": 38, "TNBC": 180, "Unclassified": 69},
    "clinical_reasons": {
        "hr_unresolved_er_and_pr_unresolved": 48,
        "hr_unresolved_er_indeterminate": 1,
        "hr_unresolved_pr_indeterminate": 1,
        "hr_unresolved_pr_not_evaluated": 1,
        "her2_unresolved_indeterminate": 17,
        "her2_unresolved_copynum_not_available": 1,
    },
}
KIND_TOKENS = ("unstranded_raw_counts", "log2_fpkm_uq_plus_1")
MATRIX_RE = re.compile(r"^TCGA_(?P<code>[A-Z0-9]+)_(?P<system>pam50|clinical_receptor)_(?P<rest>.+)\.tsv$")


def load_engine():
    spec = importlib.util.spec_from_file_location("sop_gdc_001_v1_2_0_stage_c_tree_audit", ROOT / "SOP_GDC_001_v1.2.0.py")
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
    parser.add_argument("--edge-out", type=Path)
    args = parser.parse_args(argv)
    sop = load_engine()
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
    check(plan["status"] == "COMPLETE", "accepted status is not COMPLETE")
    facts["status"] = plan["status"]
    facts["run_id"] = plan["run_id"]
    facts["core_run_id"] = sop.text(manifest.get("canonical_core_run_id"))
    primary = sop.eligible_primary_samples(plan)
    primary_columns = [row["sample_submitter_id"] for row in primary]
    facts["primary_columns"] = len(primary_columns)
    check(len(primary_columns) == ORACLE["primary_columns"], f"eligible Primary Tumor columns {len(primary_columns)} != {ORACLE['primary_columns']}")

    # Canonical axis and files.
    genes = sop.load_gene_table()
    expected_samples = sorted({plan["selected_by_sample"][sample_id]["sample_submitter_id"] for sample_id in plan["successful_sample_ids"]}, key=sop.ascii_sort_key)
    raw_header, raw_ids = sop.validate_matrix(paths["canonical_raw"], genes, expected_samples, False)
    display_header, display_ids = sop.validate_matrix(paths["canonical_display"], genes, expected_samples, True)
    check(len(raw_ids) == 60660 and raw_ids == display_ids, "canonical gene axes are not the exact 60,660 GENCODE v36 axis")
    check(raw_header == display_header, "canonical raw/display sample axes differ")
    check(sop.text(manifest.get("canonical_raw_sha256")) == sop.sha256_file(paths["canonical_raw"]), "recorded canonical_raw_sha256 does not match the file")
    check(sop.text(manifest.get("canonical_display_sha256")) == sop.sha256_file(paths["canonical_display"]), "recorded canonical_display_sha256 does not match the file")
    facts["canonical_sample_columns"] = len(raw_header) - 5
    facts["canonical_gene_rows"] = len(raw_ids)

    # Discover published subtype matrix sets.
    class_slugs = {system: {slug for slug, _ in sop.SUBTYPE_CLASSES[system]} for system in sop.SUBTYPE_SYSTEMS}
    sets: dict[tuple[str, str], dict[str, dict[str, Path]]] = defaultdict(lambda: defaultdict(dict))
    for path in sorted((root / "03_expression").rglob("*.tsv")):
        match = MATRIX_RE.match(path.name)
        if not match or match.group("code") != args.project.split("-")[1]:
            continue
        system = match.group("system")
        rest = match.group("rest")
        kind = next((token for token in KIND_TOKENS if rest.endswith("_" + token)), None)
        if kind is None:
            continue
        rest = rest[: -(len(kind) + 1)]
        slug = next((candidate for candidate in sorted(class_slugs[system], key=len, reverse=True) if rest.startswith(candidate + "_")), None)
        if slug is None:
            problems.append(f"unrecognized subtype matrix class in {path.name}")
            continue
        gene_token = rest[len(slug) + 1:]
        gene_type = "ALL" if gene_token == "all_genes" else gene_token
        sets[(system, gene_type)][slug][kind] = path
    facts["subtype_sets"] = {f"{system}/{gene_type}": sorted(classes) for (system, gene_type), classes in sets.items()}
    check(bool(sets), "no published subtype matrix sets were found")
    check(not list(root.rglob("*.xlsx")), "a transient XLSX is present in the accepted tree")

    label_to_slug = {system: {label: slug for slug, label in sop.SUBTYPE_CLASSES[system]} for system in sop.SUBTYPE_SYSTEMS}
    slug_to_label = {system: {slug: label for slug, label in sop.SUBTYPE_CLASSES[system]} for system in sop.SUBTYPE_SYSTEMS}
    evidence = manifest.get("subtype_evidence") if isinstance(manifest.get("subtype_evidence"), dict) else {}

    audit_sets: dict[str, dict[str, object]] = {}
    for (system, gene_type), classes in sorted(sets.items()):
        assignment = sop.assignment_path(root, system)
        check(assignment.is_file(), f"{system} assignment record is missing")
        with assignment.open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        check([field for field in rows[0]] == list(sop.SUBTYPE_ASSIGNMENT_FIELDS) if rows else False, f"{system} assignment header is not the frozen field set")
        # coverage / partition / union
        check(len(rows) == len(primary_columns), f"{system} assignment rows {len(rows)} != eligible columns {len(primary_columns)}")
        submitters = [row["sample_submitter_id"] for row in rows]
        check(len(set(submitters)) == len(submitters), f"{system} assignment identity is duplicated")
        check(set(submitters) == set(primary_columns), f"{system} assignment does not cover the eligible Primary Tumor columns exactly")
        check(not (set(submitters) - set(primary_columns)) and not (set(primary_columns) - set(submitters)), f"{system} assignment has a missing or foreign column")
        counts = Counter(row["assigned_class"] for row in rows)
        reasons = Counter(row["mapping_reason_code"] for row in rows if row["classification_status"] == "UNCLASSIFIED")
        check(sum(counts.values()) == len(rows), f"{system} class counts do not sum to the assignment rows")
        check(all(row["classification_system"] == system for row in rows), f"{system} assignment contains another system")
        check(all(sop.CLID_RE.fullmatch(row["sample_submitter_id"]) for row in rows), f"{system} assignment identity is not an exact TCGA sample barcode")
        check(all(row["sample_submitter_id"].split("-")[3].startswith("01") for row in rows), f"{system} assignment contains a non-Primary sample type")
        # class partition / matrix membership
        by_class: dict[str, list[str]] = defaultdict(list)
        for row in rows:
            by_class[row["assigned_class"]].append(row["sample_submitter_id"])
        slug_members = {label_to_slug[system][label]: sorted(members, key=sop.ascii_sort_key) for label, members in by_class.items()}
        union = [sample for members in slug_members.values() for sample in members]
        check(len(union) == len(primary_columns) and sorted(union) == sorted(primary_columns), f"{system} class partition is not the full eligible universe")
        check(len(union) == len(set(union)), f"{system} class partition is not disjoint")
        for slug, label in sop.SUBTYPE_CLASSES[system]:
            expected_members = slug_members.get(slug, [])
            raw_path = classes.get(slug, {}).get("unstranded_raw_counts")
            display_path = classes.get(slug, {}).get("log2_fpkm_uq_plus_1")
            check(raw_path is not None and display_path is not None, f"{system} class {slug} is missing a raw or display matrix")
            if raw_path is None or display_path is None:
                continue
            with raw_path.open(encoding="utf-8") as handle:
                header = next(csv.reader(handle, delimiter="\t"))
            with display_path.open(encoding="utf-8") as handle:
                display_header_row = next(csv.reader(handle, delimiter="\t"))
            check(header[5:] == expected_members, f"{system} class {slug} raw header does not match its assignment subset in canonical order")
            check(display_header_row == header, f"{system} class {slug} raw/display sample axes differ")
        audit_sets[f"{system}/{gene_type}"] = {
            "classes": {slug: {"label": slug_to_label[system][slug], "columns": len(slug_members.get(slug, []))} for slug, _ in sop.SUBTYPE_CLASSES[system]},
            "counts": dict(sorted(counts.items())),
            "reasons": dict(sorted(reasons.items())),
            "rows": len(rows),
        }
        if system == "pam50":
            oracle_key = "pam50"
        else:
            oracle_key = "clinical"
        if len(primary_columns) == ORACLE["primary_columns"]:
            for label, expected in ORACLE[oracle_key].items():
                check(counts.get(label, 0) == expected, f"{system} {label}: {counts.get(label, 0)} != {expected}")
            for reason, expected in ORACLE[f"{oracle_key}_reasons"].items():
                check(reasons.get(reason, 0) == expected, f"{system} reason {reason}: {reasons.get(reason, 0)} != {expected}")

    # Exact value audit: one pass per canonical file.
    gene_index = {gene["gdc_gene_id"]: index for index, gene in enumerate(genes)}
    wanted_genes = {
        (system, gene_type): {gene["gdc_gene_id"] for gene in genes if gene_type == "ALL" or gene["gene_type"] == gene_type}
        for (system, gene_type) in sets
    }
    # Verify the requested gene axis per class matrix.
    for (system, gene_type), classes in sorted(sets.items()):
        for slug, kinds in classes.items():
            for kind, path in kinds.items():
                observed = 0
                with path.open(encoding="utf-8") as handle:
                    reader = csv.reader(handle, delimiter="\t")
                    next(reader, None)
                    for row in reader:
                        if row and row[0] in wanted_genes[(system, gene_type)]:
                            observed += 1
                check(observed == len(wanted_genes[(system, gene_type)]), f"{system} class {slug} {kind} gene axis is not the exact requested gene type ({observed} != {len(wanted_genes[(system, gene_type)])})")
    # Value equality against the canonical subsets.
    for source_path, kind in ((paths["canonical_raw"], "unstranded_raw_counts"), (paths["canonical_display"], "log2_fpkm_uq_plus_1")):
        open_readers: dict[tuple[str, str, str], csv.reader] = {}
        handles: list = []
        for (system, gene_type), classes in sorted(sets.items()):
            for slug, kinds in classes.items():
                path = kinds.get(kind)
                if path is None:
                    continue
                handle = path.open(encoding="utf-8")
                handles.append(handle)
                reader = csv.reader(handle, delimiter="\t")
                next(reader, None)
                open_readers[(system, gene_type, slug)] = reader
        try:
            with source_path.open(encoding="utf-8") as source_handle:
                reader = csv.reader(source_handle, delimiter="\t")
                source_header = next(reader)
                keep_by_set: dict[tuple[str, str], dict[str, list[int]]] = {}
                for (system, gene_type), classes in sorted(sets.items()):
                    members = {slug: None for slug in classes}
                    assignment = sop.assignment_path(root, system)
                    with assignment.open(encoding="utf-8") as handle:
                        rows = list(csv.DictReader(handle, delimiter="\t"))
                    by_class: dict[str, set[str]] = defaultdict(set)
                    for row in rows:
                        by_class[row["assigned_class"]].add(row["sample_submitter_id"])
                    keep_by_set[(system, gene_type)] = {
                        slug: [index for index, value in enumerate(source_header[5:], 5) if value in by_class.get(slug_to_label[system][slug], set())]
                        for slug in classes
                    }
                seen: Counter = Counter()
                for row in reader:
                    gene_id = row[0]
                    for (system, gene_type), keep_map in keep_by_set.items():
                        if gene_type != "ALL" and genes[gene_index[gene_id]]["gene_type"] != gene_type:
                            continue
                        for slug, keep in keep_map.items():
                            derived_row = next(open_readers[(system, gene_type, slug)], None)
                            if derived_row is None:
                                problems.append(f"{system} class {slug} {kind} ended before its gene axis completed")
                                continue
                            expected = [row[index] for index in keep]
                            if derived_row[:5] != row[:5] or derived_row[5:] != expected:
                                problems.append(f"{system} class {slug} {kind} differs from the canonical subset at gene {gene_id}")
                            seen[(system, gene_type, slug)] += 1
                for (system, gene_type), keep_map in keep_by_set.items():
                    for slug in keep_map:
                        expected_rows = len(wanted_genes[(system, gene_type)])
                        if seen[(system, gene_type, slug)] != expected_rows:
                            problems.append(f"{system} class {slug} {kind} row count {seen[(system, gene_type, slug)]} != {expected_rows}")
        finally:
            for handle in handles:
                handle.close()

    # Provenance / README / inventory.
    for system in sorted({key[0] for key in sets}):
        record = evidence.get(system)
        check(isinstance(record, dict), f"{system} subtype_evidence is missing")
        if isinstance(record, dict):
            check(record.get("source_id") == sop.SUBTYPE_SOURCE_ID, f"{system} subtype_evidence source_id is wrong")
            check(record.get("artifact_sha256") == sop.SUBTYPE_EVIDENCE["artifact_sha256"], f"{system} subtype_evidence artifact hash is not the pinned identity")
            check(record.get("citation") == sop.SUBTYPE_EVIDENCE["citation"], f"{system} subtype_evidence citation is wrong")
            check(record.get("assignment_record") == f"08_manifest/subtype_assignments_{system}.tsv", f"{system} subtype_evidence assignment_record is wrong")
        assignment_rel = sop.assignment_path(root, system).relative_to(root).as_posix()
        readme_rel = (sop.subtype_folder(root, system) / "README.md").relative_to(root).as_posix()
        inventory = (root / "08_manifest/artifact_inventory.tsv").read_text(encoding="utf-8")
        check(assignment_rel in inventory, f"{system} assignment record is missing from the inventory")
        check(readme_rel in inventory, f"{system} subtype folder README is missing from the inventory")
        for (set_system, gene_type), classes in sets.items():
            if set_system != system:
                continue
            for slug, kinds in classes.items():
                for kind, path in kinds.items():
                    check(path.relative_to(root).as_posix() in inventory, f"{system} matrix {path.name} is missing from the inventory")
        folder_readme = (sop.subtype_folder(root, system) / "README.md").read_text(encoding="utf-8")
        check(sop.SUBTYPE_EVIDENCE["citation"] in folder_readme, f"{system} folder README does not cite the pinned publication")
        check(sop.SUBTYPE_EVIDENCE["artifact_sha256"] in folder_readme, f"{system} folder README does not record the artifact hash")
        check(f"subtype_assignments_{system}.tsv" in folder_readme, f"{system} folder README does not point at the assignment record")

    readme = (root / "README.md").read_text(encoding="utf-8")
    headings = ["## 1. Run summary", "## 2. Methods draft", "## 3. Key outputs", "## 4. Next steps", "## 5. Inputs and task scope", "## 6. Processing and interpretation", "## 7. Checks and limitations"]
    positions = [readme.find(item) for item in headings]
    check(all(position >= 0 for position in positions) and positions == sorted(positions), "Run README seven-section order is invalid")
    methods = readme.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0]
    counted = methods.replace("et al.", "et al")
    sentences = [part for part in counted.replace("\n", " ").split(". ") if part.strip()]
    check(len(sentences) <= 3, f"Run README Methods exceeds three sentences ({len(sentences)})")
    published_systems = sorted({key[0] for key in sets})
    present = [system for system in published_systems if sop.SUBTYPE_METHODS_SENTENCES[system] in methods]
    check(len(present) >= 1, "Run README Methods does not identify the generated subtype method")
    check(len(present) <= 1, "Run README Methods identifies more than one subtype method")
    check("not a biological subtype" in readme, "Run README does not describe Unclassified as not a biological subtype")
    check(" + ALL" not in readme, "Run README contains a researcher-facing ALL token")

    # Edge review against the published tree.
    edge_lines: list[str] = []
    for system in sorted({key[0] for key in sets}):
        with sop.assignment_path(root, system).open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        by_sample = {row["sample_submitter_id"]: row for row in rows}
        if system == "pam50":
            edge_lines.append("== PAM50 CLOW rows (published tree) ==")
            for row in sorted((r for r in rows if r["mapping_reason_code"] == "published_class_outside_pam50_taxonomy_clow"), key=lambda r: r["sample_submitter_id"]):
                edge_lines.append(f"- {row['sample_submitter_id']} case={row['case_submitter_id']} raw={row['evidence_value']} class={row['assigned_class']}")
            edge_lines.append("== PAM50 columns without a published sample-level assignment ==")
            for row in sorted((r for r in rows if r["mapping_reason_code"] == "no_published_assignment_for_sample_identity"), key=lambda r: r["sample_submitter_id"]):
                edge_lines.append(f"- {row['sample_submitter_id']} case={row['case_submitter_id']} class={row['assigned_class']}")
        else:
            edge_lines.append("== Clinical Unclassified reason groups (published tree) ==")
            grouped: dict[str, list[str]] = defaultdict(list)
            for row in rows:
                if row["classification_status"] == "UNCLASSIFIED":
                    grouped[row["mapping_reason_code"]].append(row["sample_submitter_id"])
            for reason in sorted(grouped):
                edge_lines.append(f"- {reason}: {len(grouped[reason])}")
                for sample in sorted(grouped[reason]):
                    edge_lines.append(f"    {sample} case={by_sample[sample]['case_submitter_id']} evidence={by_sample[sample]['evidence_value']}")
        per_case: dict[str, list[str]] = defaultdict(list)
        for row in rows:
            per_case[row["case_submitter_id"]].append(row["sample_submitter_id"])
        edge_lines.append(f"== {system} multiple-Primary cases ==")
        for case in sorted(per_case):
            if len(per_case[case]) < 2:
                continue
            classes = sorted({by_sample[sample]["assigned_class"] for sample in per_case[case]})
            edge_lines.append(f"- {case} samples={sorted(per_case[case])} classes={classes}")
        # matrix membership must agree with the assignment for every published set
        for (set_system, gene_type), classes in sets.items():
            if set_system != system:
                continue
            membership: dict[str, str] = {}
            for slug, kinds in classes.items():
                raw_path = kinds.get("unstranded_raw_counts")
                if raw_path is None:
                    continue
                with raw_path.open(encoding="utf-8") as handle:
                    header = next(csv.reader(handle, delimiter="\t"))
                for sample in header[5:]:
                    if sample in membership:
                        edge_lines.append(f"  MEMBERSHIP CONFLICT {gene_type}: {sample} appears in two classes")
                    membership[sample] = slug_to_label[system].get(slug, slug)
            for sample in primary_columns:
                if membership.get(sample) != by_sample[sample]["assigned_class"]:
                    edge_lines.append(f"  MEMBERSHIP MISMATCH {gene_type}: {sample} matrix={membership.get(sample)} assignment={by_sample[sample]['assigned_class']}")
            edge_lines.append(f"  {gene_type}: membership checked for {len(membership)} published columns")
    edge_text = "\n".join(edge_lines) + "\n"
    if args.edge_out:
        args.edge_out.write_text(edge_text, encoding="utf-8")
    check("MEMBERSHIP" not in edge_text, "published matrix membership disagrees with an assignment record")

    facts["audit_sets"] = audit_sets
    facts["problems"] = problems
    if args.json:
        args.json.write_text(json.dumps(facts, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    print(f"BRCA_TREE_AUDIT {'PASS' if not problems else 'FAIL'} root={root}")
    for key in ("status", "run_id", "core_run_id", "primary_columns", "canonical_sample_columns", "canonical_gene_rows", "subtype_sets"):
        print(f"  {key}: {facts.get(key)}")
    for name, summary in sorted(audit_sets.items()):
        print(f"  {name}: counts={summary['counts']}")
        print(f"  {name}: reasons={summary['reasons']}")
    for problem in problems:
        print(f"  PROBLEM: {problem}")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
