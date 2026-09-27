#!/usr/bin/env python3
"""Stage C resumable full-TCGA scan driver.

Runs one project at a time through the installed candidate command with
All samples + All, logs the terminal output, then verifies the published
result tree. Not part of the product bundle.
"""
import argparse
import csv
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

BASE = Path("/home/yangeforever/SOP_GDC_Validation/stage-c")
HOME = BASE / "home"
EVIDENCE = BASE / "evidence"
LOGS = EVIDENCE / "logs"
VERIFY = EVIDENCE / "verify"
COVERAGE = EVIDENCE / "coverage.tsv"

sys.path.insert(0, str(BASE / "harness"))
import verify_project  # noqa: E402

FIELDS = [
    "project_id", "attempt", "started_utc", "finished_utc", "duration_s", "exit_code",
    "status", "scope", "gene_type", "selected_file_count", "delivered_sample_count",
    "failed_sample_count", "gdc_release", "matrix_rows", "matrix_cols", "values_checked",
    "validation_pass", "validation_checks", "inventory_ok", "inventory_entries",
    "readme_sections", "readme_methods_sentences", "selected_source_bytes",
    "run_manifest_sha256", "inventory_sha256", "log_path", "result_root", "problems",
]


def load_projects():
    data = json.loads((EVIDENCE / "project_list_api.json").read_text(encoding="utf-8"))
    return [row["project_id"] for row in data["projects"]]


def load_coverage():
    if not COVERAGE.is_file():
        return {}, 0
    rows = {}
    with COVERAGE.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            rows[row["project_id"]] = row
    return rows, len(rows)


def append_row(row):
    exists = COVERAGE.is_file()
    with COVERAGE.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t")
        if not exists:
            writer.writeheader()
        writer.writerow({field: row.get(field, "") for field in FIELDS})


def selected_source_bytes(project_id):
    code = project_id.replace("TCGA-", "")
    path = HOME / "Lab_Project" / "Public_GDC" / f"TCGA_{code}" / "01_metadata" / f"TCGA_{code}_project_summary.tsv"
    if not path.is_file():
        return ""
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    return rows[0].get("selected_source_bytes", "") if rows else ""


def safe_verify(project_id):
    """Run stage verification without letting an absent or malformed tree kill the batch.

    A legitimate no-result outcome must be recorded as its actual state rather
    than terminating the scan driver.
    """
    try:
        return verify_project.verify(project_id)
    except Exception as exc:  # noqa: BLE001 - the driver records the actual outcome
        code = project_id.replace("TCGA-", "")
        return {
            "project_id": project_id,
            "result_root": str(HOME / "Lab_Project" / "Public_GDC" / f"TCGA_{code}"),
            "status": "VERIFY_ERROR",
            "problems": [f"verification raised {type(exc).__name__}: {exc}"],
        }


def run_project(project_id, attempt, project_timeout, record_only=False):
    LOGS.mkdir(parents=True, exist_ok=True)
    VERIFY.mkdir(parents=True, exist_ok=True)
    log_path = LOGS / f"{project_id}.log"
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    start_clock = time.time()
    command = [str(HOME / ".local" / "bin" / "SOP-GDC-001"), project_id]
    environment = dict(os.environ)
    environment["HOME"] = str(HOME)
    returncode = 0 if record_only else None
    timed_out = False
    if record_only:
        if not log_path.is_file():
            raise SystemExit(f"record-only requires an existing run log: {log_path}")
        duration = 0.0
        finished = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        result = safe_verify(project_id)
        (VERIFY / f"{project_id}.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        row = {
            "project_id": project_id, "attempt": attempt, "started_utc": started, "finished_utc": finished,
            "duration_s": duration, "exit_code": returncode, "status": result.get("status", ""),
            "scope": result.get("scope", ""), "gene_type": result.get("gene_type", ""),
            "selected_file_count": result.get("selected_file_count", ""),
            "delivered_sample_count": result.get("delivered_sample_count", ""),
            "failed_sample_count": result.get("failed_sample_count", ""),
            "gdc_release": result.get("gdc_release", ""), "matrix_rows": result.get("matrix_rows", ""),
            "matrix_cols": result.get("matrix_cols", result.get("matrix_columns", "")), "values_checked": result.get("values_checked", ""),
            "validation_pass": result.get("validation_pass", ""), "validation_checks": result.get("validation_checks", ""),
            "inventory_ok": result.get("inventory_ok", ""), "inventory_entries": result.get("inventory_entries", ""),
            "readme_sections": result.get("readme_sections", ""), "readme_methods_sentences": result.get("readme_methods_sentences", ""),
            "selected_source_bytes": selected_source_bytes(project_id),
            "run_manifest_sha256": result.get("run_manifest_sha256", ""), "inventory_sha256": result.get("inventory_sha256", ""),
            "log_path": str(log_path), "result_root": result.get("result_root", ""),
            "problems": "; ".join(result.get("problems", [])),
        }
        append_row(row)
        print(f"{project_id}: record-only exit={returncode} status={row['status']} delivered={row['delivered_sample_count']}/{row['selected_file_count']}", flush=True)
        return row
    with log_path.open("w", encoding="utf-8", newline="\n") as log_handle:
        process = subprocess.Popen(
            command, cwd=HOME, env=environment, stdin=subprocess.PIPE,
            stdout=log_handle, stderr=subprocess.STDOUT, text=True, start_new_session=True,
        )
        try:
            process.communicate(input="1\n1\nP\nP\nP\nP\n", timeout=project_timeout)
            returncode = process.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            returncode = -9
    duration = round(time.time() - start_clock, 1)
    finished = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    result = safe_verify(project_id)
    (VERIFY / f"{project_id}.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    row = {
        "project_id": project_id,
        "attempt": attempt,
        "started_utc": started,
        "finished_utc": finished,
        "duration_s": duration,
        "exit_code": returncode,
        "status": result.get("status", ""),
        "scope": result.get("scope", ""),
        "gene_type": result.get("gene_type", ""),
        "selected_file_count": result.get("selected_file_count", ""),
        "delivered_sample_count": result.get("delivered_sample_count", ""),
        "failed_sample_count": result.get("failed_sample_count", ""),
        "gdc_release": result.get("gdc_release", ""),
        "matrix_rows": result.get("matrix_rows", ""),
        "matrix_cols": result.get("matrix_cols", result.get("matrix_columns", "")),
        "values_checked": result.get("values_checked", ""),
        "validation_pass": result.get("validation_pass", ""),
        "validation_checks": result.get("validation_checks", ""),
        "inventory_ok": result.get("inventory_ok", ""),
        "inventory_entries": result.get("inventory_entries", ""),
        "readme_sections": result.get("readme_sections", ""),
        "readme_methods_sentences": result.get("readme_methods_sentences", ""),
        "selected_source_bytes": selected_source_bytes(project_id),
        "run_manifest_sha256": result.get("run_manifest_sha256", ""),
        "inventory_sha256": result.get("inventory_sha256", ""),
        "log_path": str(log_path),
        "result_root": result.get("result_root", ""),
        "problems": "; ".join((( ["project timeout after %ss" % project_timeout] if timed_out else []) + result.get("problems", []))),
    }
    append_row(row)
    print(
        f"{project_id}: exit={returncode} status={row['status']} "
        f"delivered={row['delivered_sample_count']}/{row['selected_file_count']} "
        f"({duration}s) problems={len(result.get('problems', []))}",
        flush=True,
    )
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--retry", action="store_true", help="also process projects whose last row is not COMPLETE")
    parser.add_argument("--project", action="append", default=[])
    parser.add_argument("--timeout-seconds", type=int, default=9000)
    parser.add_argument("--record-only", action="store_true")
    parser.add_argument("--reverify", action="store_true", help="re-run stage verification only; refresh verify JSONs without touching coverage")
    args = parser.parse_args()

    projects = load_projects()
    if args.reverify:
        VERIFY.mkdir(parents=True, exist_ok=True)
        for project in projects:
            result = safe_verify(project)
            (VERIFY / f"{project}.json").write_text(
                json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            print(f"{project}: status={result.get('status')} problems={len(result.get('problems', []))}", flush=True)
        return

    coverage, attempts = load_coverage()
    if args.project:
        pending = [project for project in args.project if project in projects]
    else:
        pending = []
        for project in projects:
            row = coverage.get(project)
            if row is None or (args.retry and row.get("status") != "COMPLETE"):
                pending.append(project)
    batch = pending[: args.limit]
    batch_started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    print(f"batch start {batch_started}: {len(batch)} of {len(pending)} pending projects", flush=True)
    for project in batch:
        attempt = int(coverage.get(project, {}).get("attempt", 0) or 0) + 1
        run_project(project, attempt, args.timeout_seconds, record_only=args.record_only)
        coverage, _ = load_coverage()
    print(f"batch done: {len(batch)} projects processed; coverage rows total {len(coverage)}", flush=True)


if __name__ == "__main__":
    main()
