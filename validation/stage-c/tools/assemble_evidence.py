#!/usr/bin/env python3
"""Stage C: assemble review-facing evidence into the repository.

Normalizes the coverage table to the latest attempt per official project,
copies logs, verification outputs, list/estimate records, and spot-check
results into validation/stage-c/, performs the final metadata-only list drift
check, fills the Stage C report placeholders, and writes checksums. Run only
after the scan batches and spot checks are complete. Stage-local helper.
"""
import collections
import calendar
import csv
import hashlib
import json
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path("/home/yangeforever/SOP_GDC_Validation/stage-c")
HOME = BASE / "home"
EVIDENCE = BASE / "evidence"
REPO = Path("/home/yangeforever/SOP_GDC_Development/SOP-GDC-001")
TARGET = REPO / "validation" / "stage-c"
API = "https://api.gdc.cancer.gov"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def recover_run_window(project_id):
    """Product-process start/complete times from the run manifest, when captured."""
    code = project_id.replace("TCGA-", "")
    path = HOME / "Lab_Project" / "Public_GDC" / f"TCGA_{code}" / "08_manifest" / "run_manifest.json"
    if not path.is_file():
        return None, None
    value = json.loads(path.read_text(encoding="utf-8"))
    return value.get("started_at_utc"), value.get("completed_at_utc")


def drift_check():
    query = urllib.parse.urlencode({
        "filters": json.dumps({"op": "=", "content": {"field": "program.name", "value": "TCGA"}}),
        "fields": "project_id,name",
        "size": "500",
    })
    status = json.load(urllib.request.urlopen(API + "/status", timeout=60))
    projects = json.load(urllib.request.urlopen(f"{API}/projects?{query}", timeout=120))["data"]["hits"]
    current = sorted((row["project_id"], row["name"]) for row in projects)
    initial = json.loads((EVIDENCE / "project_list_api.json").read_text(encoding="utf-8"))
    initial_pairs = sorted((row["project_id"], row["name"]) for row in initial["projects"])
    return {
        "checked_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "initial_release": initial["gdc_release"],
        "current_release": status["data_release_version"],
        "initial_count": len(initial_pairs),
        "current_count": len(current),
        "added": [pair[0] for pair in current if pair not in initial_pairs],
        "removed": [pair[0] for pair in initial_pairs if pair not in current],
        "renamed": [pair[0] for pair in current if pair in initial_pairs and dict(initial_pairs)[pair[0]] != pair[1]],
    }


def normalize_coverage():
    """Latest attempt per project, in official-list order, with stage verification fields filled."""
    data = json.loads((EVIDENCE / "project_list_api.json").read_text(encoding="utf-8"))
    order = [row["project_id"] for row in data["projects"]]
    lines = (EVIDENCE / "coverage.tsv").read_text(encoding="utf-8").splitlines()
    if not lines:
        raise SystemExit("coverage.tsv is empty; run the scan first")
    header = lines[0].split("\t")
    if "candidate_id" not in header:
        header.append("candidate_id")
    for field in ("record_mode", "recorded_at_utc"):
        if field not in header:
            header.append(field)
    latest = {}
    for row in csv.DictReader(lines, delimiter="\t"):
        latest[row["project_id"]] = row
    rows = []
    for project in order + [project for project in latest if project not in order]:
        if project not in latest:
            continue
        row = latest[project]
        verify_path = EVIDENCE / "verify" / f"{project}.json"
        if verify_path.is_file():
            value = json.loads(verify_path.read_text(encoding="utf-8"))
            for field in (
                "status", "scope", "gene_type", "selected_file_count", "delivered_sample_count",
                "failed_sample_count", "gdc_release", "matrix_rows", "matrix_cols", "values_checked",
                "validation_pass", "validation_checks", "inventory_ok", "inventory_entries",
                "readme_sections", "readme_methods_sentences", "run_manifest_sha256",
                "inventory_sha256", "result_root",
            ):
                if value.get(field) not in (None, ""):
                    row[field] = str(value[field])
            if not row.get("matrix_cols"):
                columns = value.get("matrix_cols", value.get("matrix_columns"))
                if columns not in (None, ""):
                    row["matrix_cols"] = str(columns)
            run_problems = [item.strip() for item in (row.get("problems") or "").split(";") if item.strip()]
            verify_problems = [str(item) for item in value.get("problems") or []]
            timeout_notes = [item for item in run_problems if "timeout" in item]
            combined = []
            for item in timeout_notes + verify_problems:
                if item not in combined:
                    combined.append(item)
            row["problems"] = "; ".join(combined)
            if value.get("candidate_id"):
                row["candidate_id"] = str(value["candidate_id"])
        if row.get("duration_s") == "0.0" and row.get("started_utc") == row.get("finished_utc"):
            # Record-only observation: the product process ran outside the driver
            # (interrupted/orphaned), so its exit code was not captured. Recover the
            # process window from the run manifest when present and keep the
            # observation time separately instead of presenting it as execution.
            row["recorded_at_utc"] = row.get("finished_utc", "")
            started, completed = recover_run_window(project)
            if started and completed:
                row["started_utc"] = started
                row["finished_utc"] = completed
                try:
                    start = time.strptime(started, "%Y-%m-%dT%H:%M:%SZ")
                    end = time.strptime(completed, "%Y-%m-%dT%H:%M:%SZ")
                    row["duration_s"] = f"{calendar.timegm(end) - calendar.timegm(start):.1f}"
                except ValueError:
                    row["duration_s"] = ""
            else:
                row["started_utc"] = ""
                row["finished_utc"] = ""
                row["duration_s"] = ""
                row["problems"] = "; ".join(
                    item for item in (row.get("problems"), "record-only observation without captured product process times") if item
                )
            row["exit_code"] = "NOT_CAPTURED"
            row["record_mode"] = "record-only"
        else:
            row["record_mode"] = "driver"
            row["recorded_at_utc"] = ""
        rows.append(row)
    return data, header, rows


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    for name in ("project_list_api.json", "list_comparison.json", "list_command.txt", "metadata_estimate.tsv"):
        shutil.copyfile(EVIDENCE / name, TARGET / name)
    shutil.copyfile(EVIDENCE / "MAC_HANDOFF_DRAFT.md", TARGET / "macos-continuation-checklist.md")

    data, header, rows = normalize_coverage()
    buffer = ["\t".join(header)]
    buffer.extend("\t".join(row.get(field, "") or "" for field in header) for row in rows)
    (TARGET / "coverage.tsv").write_text("\n".join(buffer) + "\n", encoding="utf-8")

    drift = drift_check()
    (TARGET / "list_drift.json").write_text(json.dumps(drift, indent=2) + "\n", encoding="utf-8")

    for kind in ("logs", "verify", "spotcheck"):
        (TARGET / kind).mkdir(exist_ok=True)
    for log in sorted((EVIDENCE / "logs").glob("*.log")):
        shutil.copyfile(log, TARGET / "logs" / log.name)
    for item in sorted((EVIDENCE / "verify").glob("*.json")):
        shutil.copyfile(item, TARGET / "verify" / item.name)
    for item in sorted((EVIDENCE / "spotcheck").glob("*.json")):
        shutil.copyfile(item, TARGET / "spotcheck" / item.name)

    by_status = collections.defaultdict(list)
    for row in rows:
        by_status[(row.get("status") or "unknown").lower()].append(row["project_id"])
    complete = sorted(by_status.get("complete", []))
    partial = sorted(by_status.get("partial", []))
    other = sorted(
        project for status, projects in by_status.items()
        if status not in {"complete", "partial"} for project in projects
    )

    spot_lines = []
    spot_values = 0
    for item in sorted((EVIDENCE / "spotcheck").glob("*.json")):
        value = json.loads(item.read_text(encoding="utf-8"))
        checked = sum(entry["values_checked"] for entry in value["files"])
        spot_values += checked
        if value.get("problems"):
            spot_lines.append(f"{item.stem} ({len(value['files'])} files, problems: {value['problems']})")
        else:
            spot_lines.append(
                f"{item.stem} ({len(value['files'])} files, {checked} sampled gene positions, "
                f"{checked * 2} scalar comparisons, all matched)")

    problems = [row for row in rows if row.get("problems", "").strip()]
    record_only = [row["project_id"] for row in rows if row.get("record_mode") == "record-only"]
    source_bytes = sum(int(row["selected_source_bytes"]) for row in rows if row.get("selected_source_bytes"))
    initial = data
    results = "\n".join((
        f"- Official denominator at query time: {initial['project_count']} TCGA projects "
        f"(query {initial['query_started_utc']}, GDC release {initial['gdc_release']['major']}."
        f"{initial['gdc_release']['minor']} of {initial['gdc_release']['release_date']}); "
        f"coverage rows: {len(rows)}.",
        f"- COMPLETE projects: {', '.join(complete) if complete else 'none'}",
        f"- PARTIAL projects: {', '.join(partial) if partial else 'none'}",
        f"- Other outcomes: {', '.join(other) if other else 'none'}",
        f"- Record-only observation rows (status taken from the published result tree; product "
        f"process exit code not captured): {', '.join(record_only) if record_only else 'none'}",
        f"- Selected source-file bytes (`selected_source_bytes`; not matrix size and not measured "
        f"network traffic): {source_bytes / 2**30:.2f} GiB",
        f"- Projects with verification problems: "
        f"{', '.join(row['project_id'] for row in problems) if problems else 'none'}",
        f"- Final list drift check: {json.dumps(drift)}",
        "- Result trees remain under the stage verification Home; matrices and raw downloads are not copied into Git.",
    ))

    report_path = TARGET / "STAGE_C_REPORT.md"
    report = (EVIDENCE / "STAGE_C_REPORT.md").read_text(encoding="utf-8")
    report = report.replace("{{SPOTCHECK_DONE}}", "; ".join(spot_lines) if spot_lines else "none")
    fixes_path = EVIDENCE / "stage_c_fixes.md"
    fixes = fixes_path.read_text(encoding="utf-8").strip() if fixes_path.is_file() else (
        "No product payload change was required by the Stage C scan; any finding is listed in the final issue comment."
    )
    report = report.replace("{{FIXES_OR_NONE}}", fixes)
    report = report.replace("{{RESULTS_SECTION}}", results)
    report_path.write_text(report, encoding="utf-8")

    tools_dir = TARGET / "tools"
    tools_dir.mkdir(exist_ok=True)
    for name in ("verify_project.py", "source_spotcheck.py", "scan.py", "supervise.py",
                 "assemble_evidence.py", "list_and_estimate.py"):
        shutil.copyfile(BASE / "harness" / name, tools_dir / name)
    shutil.copyfile(EVIDENCE / "tools" / "README.md", tools_dir / "README.md")

    files = sorted(path for path in TARGET.rglob("*") if path.is_file() and path.name != "checksums.sha256")
    lines = [f"{sha256(path)}  {path.relative_to(TARGET).as_posix()}" for path in files]
    (TARGET / "checksums.sha256").write_text("\n".join(lines) + "\n", encoding="ascii")
    print(json.dumps({
        "evidence_files": len(files),
        "coverage_rows": len(rows),
        "status_counts": {key: len(value) for key, value in sorted(by_status.items())},
        "record_only": record_only,
        "spotcheck_projects": len(spot_lines),
        "spotcheck_positions": spot_values,
        "spotcheck_scalar_comparisons": spot_values * 2,
        "drift": drift,
        "target": str(TARGET),
    }, indent=2))


if __name__ == "__main__":
    main()
