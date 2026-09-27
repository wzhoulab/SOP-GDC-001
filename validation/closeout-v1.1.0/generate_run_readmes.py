#!/usr/bin/env python3
"""Stage D closeout presentation check for the Run README generator.

This is a presentation verification, not a scientific run.  It reconstructs
recorded TCGA-CHOL facts from the accepted Stage C evidence (GDC release 46.0,
44 delivered samples, All samples + All default selection) and exercises the
existing engine `write_readme` generator for the default, derived, PARTIAL, and
failed-check presentations.  Sample and file labels are neutral presentation
placeholders; only the counts, release facts, and selection come from the
preserved evidence.  The generated reports and this check's result are written
next to this script.

Run from the repository root:

    python3 validation/closeout-v1.1.0/generate_run_readmes.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path(__file__).resolve().parent
# Pinned to the preserved Stage C TCGA-CHOL run completion time so the
# presentation fixtures stay byte-stable across regenerations.
PRESENTED_RUN_TIME = "2026-09-27T17:45:57Z"
HEADINGS = [
    "## 1. Run summary",
    "## 2. Methods draft",
    "## 3. Key outputs",
    "## 4. Next steps",
    "## 5. Inputs and task scope",
    "## 6. Processing and interpretation",
    "## 7. Checks and limitations",
]


def load_engine():
    spec = importlib.util.spec_from_file_location("sop_gdc_001_closeout", ROOT / "SOP_GDC_001_v1.1.0.py")
    if spec is None or spec.loader is None:
        raise SystemExit("engine source is unavailable")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


sop = load_engine()


def metadata(count: int, excluded: int = 110) -> SimpleNamespace:
    samples = [f"presented-sample-{index:03d}" for index in range(1, count + 1)]
    rows = [
        {
            "disposition": "ACCEPTED",
            "sample_id": f"presented-sample-{index:03d}",
            "sample_submitter_id": f"PRESENTED-SAMPLE-{index:03d}",
            "selected_file_id": f"presented-file-{index:03d}",
            "tissue_type": "Tumor",
            "tumor_descriptor": "Primary",
        }
        for index in range(1, count + 1)
    ]
    # The accepted Stage C evidence records 110 samples excluded before
    # selection for TCGA-CHOL; keep that preserved population count visible.
    rows.extend({"disposition": "EXCLUDED", "sample_id": f"presented-excluded-{index:03d}"} for index in range(1, excluded + 1))
    return SimpleNamespace(
        project_id="TCGA-CHOL",
        project={"name": "Cholangiocarcinoma"},
        state={"data_release_version": "46.0", "data_release_date": "2026-08-10"},
        selected_files={f"presented-file-{index:03d}": {} for index in range(1, count + 1)},
        sample_rows=rows,
        samples=samples,
        annotation_counts={},
    )


def delivered_rows(count: int) -> list[dict[str, str]]:
    return [
        {
            "sample_submitter_id": f"PRESENTED-SAMPLE-{index:03d}",
            "tissue_type": "Tumor",
            "tumor_descriptor": "Primary",
        }
        for index in range(1, count + 1)
    ]


def methods_sentences(readme: str) -> int:
    methods = readme.split("## 2. Methods draft", 1)[1].split("## 3. Key outputs", 1)[0]
    return len([part for part in methods.replace("\n", " ").split(". ") if part.strip()])


def render(name: str, *, scope: str, gene_type: str, status: str, planned: int, delivered: int, with_derived: bool, cleanup: str) -> tuple[dict[str, object], str]:
    genes = sop.load_gene_table()
    meta = metadata(planned)
    delivered = delivered_rows(delivered)
    checks = sop.validation_rows(meta, delivered, genes, scope, gene_type, Path("presented/dtt/gdc-client"), cleanup)
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        sop.make_tree(root)
        paths = sop.output_paths(root, meta.project_id)
        for key in ("canonical_raw", "canonical_display"):
            paths[key].parent.mkdir(parents=True, exist_ok=True)
            paths[key].write_text("gdc_gene_id\tPRESENTED-SAMPLE-001\n", encoding="utf-8")
        derived_paths = []
        if with_derived:
            prefix = "TCGA_CHOL_primary_protein_coding"
            derived_paths = [
                paths["canonical_raw"].parent / f"{prefix}_unstranded_raw_counts.tsv",
                paths["canonical_display"].parent / f"{prefix}_log2_fpkm_uq_plus_1.tsv",
            ]
            for path in derived_paths:
                path.write_text("gdc_gene_id\tPRESENTED-SAMPLE-001\n", encoding="utf-8")
        original_utc_now = sop.utc_now
        sop.utc_now = lambda: PRESENTED_RUN_TIME
        try:
            sop.write_readme(root, meta, delivered, scope, gene_type, status, paths, derived_paths, checks, genes)
        finally:
            sop.utc_now = original_utc_now
        readme = (root / "README.md").read_text(encoding="utf-8")
    assertions: list[str] = []
    problems: list[str] = []

    positions = [readme.index(heading) for heading in HEADINGS]
    if positions != sorted(positions):
        problems.append("seven sections are not in order")
    assertions.append("seven BENEDICT Run README sections present in order")
    sentence_count = methods_sentences(readme)
    if not 2 <= sentence_count <= 3:
        problems.append(f"Methods sentence count out of range: {sentence_count}")
    assertions.append(f"Methods draft is {sentence_count} sentences (2-3 required)")

    next_steps = readme.split("## 4. Next steps", 1)[1].split("## 5.", 1)[0]
    section_six = readme.split("## 6.", 1)[1].split("## 7.", 1)[0]
    if with_derived:
        if "derived pair" not in next_steps:
            problems.append("derived run does not point the researcher at the derived pair")
        if "derived filtering" not in section_six:
            problems.append("derived run does not record the derived filtering")
        assertions.append("derived run describes the generated derived pair and its filtering")
    else:
        if "derived pair for the requested selection" in next_steps.lower():
            problems.append("default run instructs the researcher to use a nonexistent derived pair")
        if "no separate derived pair was requested" not in next_steps.lower():
            problems.append("default run does not state that no derived pair exists")
        if "matrix organization, and derived filtering" in section_six:
            problems.append("default run claims derived filtering that did not occur")
        if "no separate derived filtering was requested" not in section_six.lower():
            problems.append("default run does not state that derived filtering was not requested")
        assertions.append("default run makes no derived-pair or derived-filtering claim")

    if status == "PARTIAL":
        if "Outcome: PARTIAL" not in readme or "permanently failed transfer" not in readme:
            problems.append("PARTIAL outcome or limitation is not visible")
        assertions.append("PARTIAL outcome keeps its missing-sample limitation visible")

    machine_ids = [str(row.get("check_id")) for row in checks]
    for check_id in machine_ids:
        if check_id in readme:
            problems.append(f"machine check id leaked into the researcher report: {check_id}")
    for machine_text in ("no 04_scripts created", "cleanup occurred after artifact validation", "sample UUID drives selection"):
        if machine_text in readme:
            problems.append(f"machine check detail leaked into the researcher report: {machine_text}")
    assertions.append("section 7 uses researcher-facing check wording with no machine ids or details")
    if cleanup == "FAIL":
        if "Not passed (FAIL)" not in readme or "Recorded validation checks did not pass" not in readme:
            problems.append("failed check is not distinguishable from a pass")
        assertions.append("a failed check stays visible in section 1 and section 7")

    record = {
        "scenario": name,
        "scope": scope,
        "gene_type": gene_type,
        "status": status,
        "planned_samples": planned,
        "delivered_samples": len(delivered),
        "derived_pair": with_derived,
        "source_cleanup_check": cleanup,
        "methods_sentences": sentence_count,
        "assertions": assertions,
        "problems": problems,
        "result": "PASS" if not problems else "FAIL",
    }
    return record, readme


def main() -> int:
    scenarios = [
        ("default", dict(scope="All samples", gene_type="ALL", status="COMPLETE", planned=44, delivered=44, with_derived=False, cleanup="PASS")),
        ("derived", dict(scope="Primary", gene_type="protein_coding", status="COMPLETE", planned=44, delivered=44, with_derived=True, cleanup="PASS")),
        ("partial", dict(scope="All samples", gene_type="ALL", status="PARTIAL", planned=44, delivered=42, with_derived=False, cleanup="PASS")),
        ("check-failure", dict(scope="All samples", gene_type="ALL", status="COMPLETE", planned=44, delivered=44, with_derived=False, cleanup="FAIL")),
    ]
    records = []
    failures = []
    for name, options in scenarios:
        record, readme = render(name, **options)
        (OUTPUT / f"run-readme-{name}.md").write_text(readme, encoding="utf-8", newline="\n")
        records.append(record)
        if record["result"] != "PASS":
            failures.append((name, record["problems"]))
    # A machine-id scan over the generated text is part of the presentation
    # boundary: the authoritative ids stay in 08_manifest/validation_checks.tsv.
    payload = {
        "engine": "SOP_GDC_001_v1.1.0.py",
        "facts_source": "accepted Stage C evidence: TCGA-CHOL, GDC release 46.0, 44 delivered samples",
        "presentation_labels": "neutral placeholder sample/file labels; counts and release facts from the preserved evidence",
        "scenarios": records,
        "result": "PASS" if not failures else "FAIL",
    }
    (OUTPUT / "run-readme-check.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    for name, problems in failures:
        print(f"FAIL {name}: {'; '.join(problems)}", file=sys.stderr)
    print(f"Run README presentation check: {'PASS' if not failures else 'FAIL'} ({len(records)} scenarios)")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
