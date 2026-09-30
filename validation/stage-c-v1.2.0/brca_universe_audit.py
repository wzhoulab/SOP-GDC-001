#!/usr/bin/env python3
"""Stage C full-universe TCGA-BRCA subtype mapping/provenance audit.

The preserved accepted release-46 TCGA-BRCA result tree is not available in the
Stage C execution environment (see STAGE_C_REPORT.md).  This audit therefore
exercises the real release-46 universe at the classification/mapping/provenance
layer with the product's own code and the pinned published artifact, over the
entire eligible Primary Tumor universe rather than a spot sample.

It does not claim the matrix-level audit of a real accepted BRCA tree, which
requires the unavailable preserved result tree.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

ORACLE = {
    "accepted_samples": 1226,
    "primary_columns": 1106,
    "primary_cases": 1095,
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
    "pam50_missing_samples": 12,
}


def load_engine():
    spec = importlib.util.spec_from_file_location("sop_gdc_001_v1_2_0_stage_c_brca", ROOT / "SOP_GDC_001_v1.2.0.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--assignments-tsv", type=Path)
    parser.add_argument("--skip-fetch", type=Path)
    args = parser.parse_args(argv)
    sop = load_engine()
    problems: list[str] = []
    facts: dict[str, object] = {}

    def check(condition: bool, message: str) -> None:
        if not condition:
            problems.append(message)

    client = sop.GDCClient()
    metadata = sop.discover_metadata(client, "TCGA-BRCA")
    release = metadata.state["data_release_version"]
    plan = {
        "project_id": "TCGA-BRCA",
        "run_id": "stage-c-universe-audit",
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
    accepted = [row for row in metadata.sample_rows if row.get("disposition") == "ACCEPTED"]
    primary = sop.eligible_primary_samples(plan)
    cases = {row["case_submitter_id"] for row in primary}
    facts["gdc_release"] = release
    facts["accepted_samples"] = len(accepted)
    facts["primary_columns"] = len(primary)
    facts["primary_cases"] = len(cases)
    check(len(accepted) == ORACLE["accepted_samples"], f"accepted samples {len(accepted)} != {ORACLE['accepted_samples']}")
    check(len(primary) == ORACLE["primary_columns"], f"primary columns {len(primary)} != {ORACLE['primary_columns']}")
    check(len(cases) == ORACLE["primary_cases"], f"primary cases {len(cases)} != {ORACLE['primary_cases']}")

    if args.skip_fetch:
        artifact = args.skip_fetch
        check(sop.sha256_file(artifact) == sop.SUBTYPE_EVIDENCE["artifact_sha256"], "local workbook hash does not match the pinned identity")
        authority = sop.read_subtype_workbook(artifact)
        archive_sha256 = "local-copy"
    else:
        with tempfile.TemporaryDirectory(prefix=".SOP-GDC-001-stage-c-") as directory:
            artifact, archive_sha256 = sop.acquire_subtype_evidence(Path(directory))
            authority = sop.read_subtype_workbook(artifact)
    facts["artifact_sha256"] = sop.SUBTYPE_EVIDENCE["artifact_sha256"]
    facts["artifact_records"] = len(authority)
    check(len(authority) == 1198, f"published authority rows {len(authority)} != 1198")

    systems = {}
    for system in ("pam50", "clinical_receptor"):
        rows = sop.classify_subtype_assignments(system, plan, authority, "stage-c-audit")
        partitions = sop.validate_subtype_partition(rows, system, [row["sample_submitter_id"] for row in primary])
        counts = Counter(row["assigned_class"] for row in rows)
        reasons = Counter(row["mapping_reason_code"] for row in rows if row["classification_status"] == "UNCLASSIFIED")
        facts[f"{system}_counts"] = dict(sorted(counts.items()))
        facts[f"{system}_reasons"] = dict(sorted(reasons.items()))
        oracle_key = "pam50" if system == "pam50" else "clinical"
        for label, expected in ORACLE[oracle_key].items():
            check(counts.get(label, 0) == expected, f"{system} {label}: {counts.get(label, 0)} != {expected}")
        for reason, expected in ORACLE[f"{oracle_key}_reasons"].items():
            check(reasons.get(reason, 0) == expected, f"{system} reason {reason}: {reasons.get(reason, 0)} != {expected}")
        # one row per eligible primary column; disjoint partition; full union
        check(len(rows) == len(primary), f"{system} assignment rows {len(rows)} != {len(primary)}")
        check(len({row['sample_submitter_id'] for row in rows}) == len(rows), f"{system} assignment identity is duplicated")
        union = [submitter for slugs in partitions.values() for submitter in slugs]
        check(sorted(union) == sorted(row["sample_submitter_id"] for row in primary), f"{system} class union is not the eligible Primary Tumor set")
        # no non-Primary leakage
        primary_set = {row["sample_submitter_id"] for row in primary}
        check(not ({row["sample_submitter_id"] for row in rows} - primary_set), f"{system} contains a non-Primary sample identity")
        # evidence recomputation from the raw published rows
        for row in rows:
            record = authority.get(row["evidence_record_id"].split(";")[0]) if row["evidence_record_id"] else None
            if system == "pam50":
                if row["classification_status"] == "ASSIGNED":
                    check(record is not None and row["evidence_value"] == record[sop.SUBTYPE_EVIDENCE["fields"]["pam50"]], f"PAM50 evidence mismatch for {row['sample_submitter_id']}")
                elif row["mapping_reason_code"] == "published_class_outside_pam50_taxonomy_clow":
                    check(row["evidence_value"] == "CLOW", f"CLOW raw value not preserved for {row['sample_submitter_id']}")
            else:
                if row["classification_status"] == "ASSIGNED":
                    expected_value = f"ER={record[sop.SUBTYPE_EVIDENCE['fields']['er']]};PR={record[sop.SUBTYPE_EVIDENCE['fields']['pr']]};HER2={record[sop.SUBTYPE_EVIDENCE['fields']['her2']]}"
                    check(row["evidence_value"] == expected_value, f"clinical evidence mismatch for {row['sample_submitter_id']}")
        systems[system] = rows

    # PAM50 no case broadcast: the 12 columns without a published sample-level
    # row stay Unclassified even though their case may carry a published call.
    pam50_rows = {row["sample_submitter_id"]: row for row in systems["pam50"]}
    missing = sorted(sample for sample, row in pam50_rows.items() if row["mapping_reason_code"] == "no_published_assignment_for_sample_identity")
    facts["pam50_no_assignment_samples"] = missing
    check(len(missing) == ORACLE["pam50_missing_samples"], f"PAM50 no-assignment samples {len(missing)} != {ORACLE['pam50_missing_samples']}")
    broadcast_cases = []
    for sample in missing:
        case = "-".join(sample.split("-")[:3])
        case_rows = [row for row in systems["pam50"] if row["case_submitter_id"] == case and row["sample_submitter_id"] != sample]
        if case_rows:
            broadcast_cases.append({"sample": sample, "case": case, "case_class": case_rows[0]["assigned_class"]})
            check(pam50_rows[sample]["assigned_class"] == "Unclassified", f"{sample} was case-broadcast")
    facts["pam50_case_broadcast_checked"] = broadcast_cases
    clow = sorted(sample for sample, row in pam50_rows.items() if row["mapping_reason_code"] == "published_class_outside_pam50_taxonomy_clow")
    facts["clow_samples"] = clow
    check(len(clow) == 5, f"CLOW samples {len(clow)} != 5")

    # Multiple accepted Primary Tumor samples per case and the Clinical
    # case-level rule.
    per_case: dict[str, list[str]] = {}
    for row in primary:
        per_case.setdefault(row["case_submitter_id"], []).append(row["sample_submitter_id"])
    multi = {case: sorted(samples) for case, samples in per_case.items() if len(samples) > 1}
    facts["multiple_primary_cases"] = multi
    clinical_rows = {row["sample_submitter_id"]: row for row in systems["clinical_receptor"]}
    for case, samples in multi.items():
        classes = {clinical_rows[sample]["assigned_class"] for sample in samples}
        check(len(classes) == 1, f"Clinical case {case} did not map one class to all Primary samples")

    facts["problems"] = problems
    if args.assignments_tsv:
        with args.assignments_tsv.open("w", encoding="utf-8", newline="\n") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(sop.SUBTYPE_ASSIGNMENT_FIELDS), delimiter="\t")
            writer.writeheader()
            writer.writerows(systems["pam50"])
            writer.writerows(systems["clinical_receptor"])
    if args.json:
        args.json.write_text(json.dumps(facts, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")

    print(f"BRCA_UNIVERSE_AUDIT {'PASS' if not problems else 'FAIL'} gdc_release={release} archive_sha256={archive_sha256}")
    for key in ("accepted_samples", "primary_columns", "primary_cases", "pam50_counts", "pam50_reasons", "clinical_receptor_counts", "clinical_receptor_reasons"):
        print(f"  {key}: {facts.get(key)}")
    print(f"  pam50_no_assignment_samples: {len(missing)}")
    print(f"  pam50_no_assignment_case_broadcast_checks: {len(broadcast_cases)}")
    print(f"  clow_samples: {clow}")
    print(f"  multiple_primary_cases: {len(multi)}")
    for problem in problems:
        print(f"  PROBLEM: {problem}")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
