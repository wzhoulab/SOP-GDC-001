#!/usr/bin/env python3
"""Stage C focused edge review over the audited TCGA-BRCA assignment records.

Reads the assignment TSV produced by brca_universe_audit.py (kept outside Git)
and prints the known edge categories for human review: the CLOW rows, the 12
PAM50 no-assignment samples, every occurring Clinical Unclassified reason, and
the multiple-Primary cases.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assignments", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    with args.assignments.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    pam50 = [row for row in rows if row["classification_system"] == "pam50"]
    clinical = [row for row in rows if row["classification_system"] == "clinical_receptor"]
    clinical_by_sample = {row["sample_submitter_id"]: row for row in clinical}

    lines: list[str] = []
    lines.append("== CLOW rows (PAM50 outside the five-class taxonomy) ==")
    for row in [r for r in pam50 if r["mapping_reason_code"] == "published_class_outside_pam50_taxonomy_clow"]:
        lines.append(f"- {row['sample_submitter_id']} case={row['case_submitter_id']} raw={row['evidence_value']} class={row['assigned_class']} clinical={clinical_by_sample[row['sample_submitter_id']]['assigned_class']}")

    lines.append("")
    lines.append("== PAM50 columns without a published sample-level assignment ==")
    for row in [r for r in pam50 if r["mapping_reason_code"] == "no_published_assignment_for_sample_identity"]:
        lines.append(f"- {row['sample_submitter_id']} case={row['case_submitter_id']} mapping={row['mapping_status']} class={row['assigned_class']}")

    lines.append("")
    lines.append("== Clinical Unclassified reason groups ==")
    grouped: dict[str, list[str]] = defaultdict(list)
    for row in clinical:
        if row["classification_status"] == "UNCLASSIFIED":
            grouped[row["mapping_reason_code"]].append(row["sample_submitter_id"])
    for reason in sorted(grouped):
        lines.append(f"- {reason}: {len(grouped[reason])}")
        for sample in grouped[reason]:
            row = clinical_by_sample[sample]
            lines.append(f"    {sample} case={row['case_submitter_id']} evidence={row['evidence_value']}")

    lines.append("")
    lines.append("== Multiple accepted Primary Tumor samples per case ==")
    per_case: dict[str, list[str]] = defaultdict(list)
    for row in pam50:
        per_case[row["case_submitter_id"]].append(row["sample_submitter_id"])
    for case in sorted(per_case):
        if len(per_case[case]) < 2:
            continue
        for sample in sorted(per_case[case]):
            pam = next(r for r in pam50 if r["sample_submitter_id"] == sample)
            clin = clinical_by_sample[sample]
            lines.append(f"- {case} {sample}: pam50={pam['pam50_class'] if 'pam50_class' in pam else pam['assigned_class']} ({pam['mapping_reason_code']}) clinical={clin['assigned_class']} ({clin['mapping_reason_code']})")

    lines.append("")
    lines.append("== Anomaly scan ==")
    reasons = Counter(row["mapping_reason_code"] for row in rows)
    lines.append(f"- assignment rows: {len(rows)} (pam50={len(pam50)}, clinical={len(clinical)})")
    lines.append(f"- distinct reason codes: {len(reasons)}")
    unexpected = [code for code in reasons if code not in {
        "determinate", "published_class_outside_pam50_taxonomy_clow", "no_published_assignment_for_sample_identity",
        "hr_unresolved_er_and_pr_unresolved", "hr_unresolved_er_indeterminate", "hr_unresolved_pr_indeterminate",
        "hr_unresolved_pr_not_evaluated", "her2_unresolved_indeterminate", "her2_unresolved_copynum_not_available",
    }]
    lines.append(f"- unexpected reason codes: {unexpected or 'none'}")
    non_primary = [row["sample_submitter_id"] for row in rows if not row["sample_submitter_id"].split("-")[3].startswith("01")]
    lines.append(f"- non-Primary sample types inside the subtype universe: {non_primary or 'none'}")

    text = "\n".join(lines) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
