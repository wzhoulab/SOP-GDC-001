#!/usr/bin/env python3
"""Reproduce the Stage A TCGA-BRCA subtype oracle with the v1.2.0 engine.

This is implementation verification, not authority discovery.  It rebuilds the
eligible TCGA-BRCA universe from GDC metadata with the product's own selection
code (metadata plane only; no expression file is downloaded) and classifies it
with the engine's classifier against the pinned published annotation artifact,
whose SHA-256 the product verifies before any value is consumed.

The raw supplementary workbook is used only inside a transient temporary
directory and is never written into the repository or a result tree.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

ORACLE = {
    "primary_columns": 1106,
    "pam50": {"Luminal A": 565, "Luminal B": 217, "HER2-enriched": 82, "Basal-like": 186, "Normal-like": 39, "Unclassified": 17},
    "pam50_unclassified_reasons": {
        "published_class_outside_pam50_taxonomy_clow": 5,
        "no_published_assignment_for_sample_identity": 12,
    },
    "clinical_receptor": {"HR+/HER2-": 693, "HR+/HER2+": 126, "HR-/HER2+": 38, "TNBC": 180, "Unclassified": 69},
    "clinical_unclassified_reasons": {
        "hr_unresolved_er_and_pr_unresolved": 48,
        "hr_unresolved_er_indeterminate": 1,
        "hr_unresolved_pr_indeterminate": 1,
        "hr_unresolved_pr_not_evaluated": 1,
        "her2_unresolved_indeterminate": 17,
        "her2_unresolved_copynum_not_available": 1,
    },
}


def load_engine():
    spec = importlib.util.spec_from_file_location("sop_gdc_001_v1_2_0_oracle", ROOT / "SOP_GDC_001_v1.2.0.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-fetch", type=Path, help="use a local copy of the pinned workbook instead of fetching it")
    args = parser.parse_args(argv)
    sop = load_engine()
    client = sop.GDCClient()
    metadata = sop.discover_metadata(client, "TCGA-BRCA")
    release = metadata.state["data_release_version"]
    plan = {
        "project_id": "TCGA-BRCA",
        "run_id": "oracle-replay",
        "manifest": {"gdc_data_release": release, "planning_release": release},
        "sample_rows": [
            {**row, "transfer_status": "DELIVERED" if row.get("disposition") == "ACCEPTED" else row.get("transfer_status")}
            for row in metadata.sample_rows
        ],
        "successful_sample_ids": sorted(
            {row["sample_id"] for row in metadata.sample_rows if row.get("disposition") == "ACCEPTED"},
            key=sop.ascii_sort_key,
        ),
    }
    if args.skip_fetch:
        artifact, archive_sha256 = args.skip_fetch, "local-copy-not-verified-by-fetch"
        digest = sop.sha256_file(artifact)
        if digest != sop.SUBTYPE_EVIDENCE["artifact_sha256"]:
            print(f"FAIL: local workbook SHA-256 {digest} does not match the pinned identity", file=sys.stderr)
            return 1
    else:
        with tempfile.TemporaryDirectory(prefix=".SOP-GDC-001-oracle-") as directory:
            artifact, archive_sha256 = sop.acquire_subtype_evidence(Path(directory))
            authority = sop.read_subtype_workbook(artifact)
    if args.skip_fetch:
        authority = sop.read_subtype_workbook(artifact)

    pam50 = sop.classify_subtype_assignments("pam50", plan, authority, "oracle-replay")
    clinical = sop.classify_subtype_assignments("clinical_receptor", plan, authority, "oracle-replay")
    primary = sop.eligible_primary_samples(plan)
    pam50_counts = Counter(row["assigned_class"] for row in pam50)
    clinical_counts = Counter(row["assigned_class"] for row in clinical)
    pam50_reasons = Counter(row["mapping_reason_code"] for row in pam50 if row["classification_status"] == "UNCLASSIFIED")
    clinical_reasons = Counter(row["mapping_reason_code"] for row in clinical if row["classification_status"] == "UNCLASSIFIED")

    problems: list[str] = []
    if len(primary) != ORACLE["primary_columns"]:
        problems.append(f"Primary Tumor columns {len(primary)} != {ORACLE['primary_columns']}")
    for label, expected in ORACLE["pam50"].items():
        if pam50_counts.get(label, 0) != expected:
            problems.append(f"PAM50 {label}: {pam50_counts.get(label, 0)} != {expected}")
    for reason, expected in ORACLE["pam50_unclassified_reasons"].items():
        if pam50_reasons.get(reason, 0) != expected:
            problems.append(f"PAM50 reason {reason}: {pam50_reasons.get(reason, 0)} != {expected}")
    for label, expected in ORACLE["clinical_receptor"].items():
        if clinical_counts.get(label, 0) != expected:
            problems.append(f"Clinical {label}: {clinical_counts.get(label, 0)} != {expected}")
    for reason, expected in ORACLE["clinical_unclassified_reasons"].items():
        if clinical_reasons.get(reason, 0) != expected:
            problems.append(f"Clinical reason {reason}: {clinical_reasons.get(reason, 0)} != {expected}")

    print("== Stage B v1.2.0 TCGA-BRCA subtype oracle replay ==")
    print(f"artifact: {sop.SUBTYPE_EVIDENCE['citation']} Data S1 {sop.SUBTYPE_EVIDENCE['artifact_name']}")
    print(f"artifact_sha256: {sop.SUBTYPE_EVIDENCE['artifact_sha256']}")
    print(f"acquisition_archive_sha256: {archive_sha256}")
    print(f"gdc_release: {release} ({metadata.state['data_release_date']})")
    print(f"expression_available_samples: {len(plan['successful_sample_ids'])}")
    print(f"primary_tumor_columns: {len(primary)}")
    print(f"pam50: {json.dumps(dict(sorted(pam50_counts.items()))) }")
    print(f"pam50_unclassified_reasons: {json.dumps(dict(sorted(pam50_reasons.items())))}")
    print(f"clinical_receptor: {json.dumps(dict(sorted(clinical_counts.items())))}")
    print(f"clinical_unclassified_reasons: {json.dumps(dict(sorted(clinical_reasons.items())))}")
    print(f"classified_coverage: pam50={len(primary) - pam50_counts.get('Unclassified', 0)}/{len(primary)} clinical={len(primary) - clinical_counts.get('Unclassified', 0)}/{len(primary)}")
    if problems:
        print("ORACLE_REPLAY: FAIL")
        for problem in problems:
            print(f"  - {problem}")
        return 1
    print("ORACLE_REPLAY: PASS (all frozen Stage A counts reproduced exactly)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
