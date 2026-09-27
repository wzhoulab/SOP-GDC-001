#!/usr/bin/env python3
"""Stage C scan supervisor: keeps the resumable TCGA scan and spot checks moving.

Stage-local orchestration only; it never overwrites published results. Projects
whose result tree is already COMPLETE but lack a coverage row are recorded with
--record-only (an exact re-run would be refused by the product); unfinished
projects are resumed through the product's normal entry point; completed
projects get the independent source spot check. The driver stops once every
official project has a terminal coverage row and every COMPLETE project has a
spot check, or after the bounded relaunch/retry budget is spent.
"""
import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

BASE = Path("/home/yangeforever/SOP_GDC_Validation/stage-c")
HOME = BASE / "home"
EVIDENCE = BASE / "evidence"
SPOTCHECK = EVIDENCE / "spotcheck"
COVERAGE = EVIDENCE / "coverage.tsv"
PY = sys.executable
SCAN = BASE / "harness" / "scan.py"
SPOT = BASE / "harness" / "source_spotcheck.py"
SCAN_PATTERN = r"harness/scan\.py"
PRODUCT_PATTERN = r"SOP_GDC_001_v1\.1\.0\.py"


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def log(message):
    line = f"{utc()} supervisor: {message}"
    print(line, flush=True)
    with (EVIDENCE / "scan_supervisor.log").open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def official_projects():
    data = json.loads((EVIDENCE / "project_list_api.json").read_text(encoding="utf-8"))
    return [row["project_id"] for row in data["projects"]]


def latest_rows():
    rows = {}
    if COVERAGE.is_file():
        with COVERAGE.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                rows[row["project_id"]] = row
    return rows


def pgrep(pattern):
    completed = subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True)
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def manifest_status(project_id):
    code = project_id.replace("TCGA-", "")
    path = HOME / "Lab_Project" / "Public_GDC" / f"TCGA_{code}" / "08_manifest" / "run_manifest.json"
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("status")
    except (OSError, ValueError):
        return None


def spotcheck_verdict(project_id):
    path = SPOTCHECK / f"{project_id}.json"
    if not path.is_file():
        return "missing", []
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "missing", []
    problems = value.get("problems") or []
    if not problems:
        return "ok", []
    retryable = all(("re-acquisition failed" in item) or ("identity mismatch" in item) for item in problems)
    return ("retryable" if retryable else "failed"), problems


def run_scan(args, timeout):
    command = [PY, str(SCAN), *args]
    log("run: " + " ".join(command))
    try:
        completed = subprocess.run(command, cwd=BASE, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        log(f"scan command timed out after {timeout}s: {' '.join(args)}")
        return -1
    for line in (completed.stdout or "").splitlines():
        log("scan: " + line)
    if completed.returncode != 0:
        log(f"scan exited {completed.returncode}; stderr: {(completed.stderr or '').strip()[-500:]}")
    return completed.returncode


def run_spotcheck(project_id):
    log(f"spotcheck start {project_id}")
    completed = subprocess.run([PY, str(SPOT), project_id], cwd=BASE, capture_output=True, text=True, timeout=3600)
    for line in (completed.stdout or "").splitlines():
        log("spot: " + line)
    if completed.returncode != 0:
        log(f"spotcheck {project_id} exited {completed.returncode}")
    return completed.returncode


def launch_scan_batch(limit):
    batch_log = EVIDENCE / "scan_supervisor.batch.log"
    with batch_log.open("a", encoding="utf-8") as handle:
        handle.write(f"{utc()} batch launch: --limit {limit} --timeout-seconds 9000\n")
        return subprocess.Popen(
            [PY, str(SCAN), "--limit", str(limit), "--timeout-seconds", "9000"],
            cwd=BASE, stdout=handle, stderr=subprocess.STDOUT, start_new_session=True,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--poll-seconds", type=int, default=60)
    parser.add_argument("--max-relaunches", type=int, default=10)
    parser.add_argument("--max-extra-attempts", type=int, default=2)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    projects = official_projects()
    relaunches = 0
    extra_attempts = {}
    spot_retries = {}
    reverified = False
    last_state = None
    log(f"start: {len(projects)} official projects; poll {args.poll_seconds}s")
    while True:
        rows = latest_rows()
        missing = [project for project in projects if project not in rows]
        by_status = {}
        for project in projects:
            status = rows.get(project, {}).get("status") or "no-row"
            by_status.setdefault(status, []).append(project)
        complete = by_status.get("COMPLETE", [])
        scan_pids = pgrep(SCAN_PATTERN)
        product_pids = pgrep(PRODUCT_PATTERN)
        state = f"scan={bool(scan_pids)} product={bool(product_pids)} rows={len(rows)} complete={len(complete)}"
        if state != last_state:
            log("watch: " + state)
            last_state = state

        for project in complete:
            verdict, problems = spotcheck_verdict(project)
            if verdict == "ok":
                continue
            if verdict == "failed":
                log(f"spotcheck {project} has non-retryable problems: {problems[:2]}")
                continue
            if spot_retries.get(project, 0) >= 3:
                log(f"spotcheck {project} retry budget exhausted: {problems[:2]}")
                continue
            spot_retries[project] = spot_retries.get(project, 0) + 1
            run_spotcheck(project)

        if scan_pids or product_pids:
            if args.once:
                break
            time.sleep(args.poll_seconds)
            continue

        record_only = [project for project in missing if manifest_status(project) == "COMPLETE"]
        if record_only:
            run_scan(["--record-only", "--project", record_only[0]], timeout=3600)
            continue

        if missing:
            if relaunches >= args.max_relaunches:
                log(f"relaunch budget exhausted with missing rows: {missing}")
                break
            relaunches += 1
            launch_scan_batch(40)
            if args.once:
                break
            time.sleep(args.poll_seconds)
            continue

        retryable = [
            project for project in projects
            if rows[project].get("status") != "COMPLETE"
            and extra_attempts.get(project, 0) < args.max_extra_attempts
        ]
        if retryable:
            project = retryable[0]
            extra_attempts[project] = extra_attempts.get(project, 0) + 1
            log(f"retry {extra_attempts[project]}/{args.max_extra_attempts} for non-COMPLETE {project} "
                f"(last status {rows[project].get('status')!r})")
            run_scan(["--retry", "--project", project], timeout=12000)
            continue

        if not reverified:
            reverified = True
            log("final pass: re-run stage verification for every official project")
            run_scan(["--reverify"], timeout=14400)
            continue

        summary = {
            "finished_utc": utc(),
            "projects": len(projects),
            "status_counts": {key: len(value) for key, value in sorted(by_status.items())},
            "spotchecks_ok": len([project for project in complete if spotcheck_verdict(project)[0] == "ok"]),
        }
        (EVIDENCE / "scan_supervisor_summary.json").write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        log("done: " + json.dumps(summary, sort_keys=True))
        break


if __name__ == "__main__":
    main()
