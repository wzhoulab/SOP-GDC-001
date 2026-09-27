#!/usr/bin/env python3
"""Stage C: capture the official TCGA project list and metadata size estimate.

Stage-local validation helper; not part of the product bundle.
"""
import collections
import json
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path("/home/yangeforever/SOP_GDC_Validation/stage-c")
HOME = BASE / "home"
EVIDENCE = BASE / "evidence"
API = "https://api.gdc.cancer.gov"

started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
status = json.load(urllib.request.urlopen(API + "/status", timeout=60))
release = status["data_release_version"]

project_filter = {"op": "=", "content": {"field": "program.name", "value": "TCGA"}}
query = urllib.parse.urlencode({
    "filters": json.dumps(project_filter),
    "fields": "project_id,name",
    "size": "500",
})
projects = json.load(urllib.request.urlopen(f"{API}/projects?{query}", timeout=120))["data"]["hits"]
projects = sorted(projects, key=lambda row: row["project_id"])
(EVIDENCE / "project_list_api.json").write_text(json.dumps({
    "query_started_utc": started,
    "gdc_release": release,
    "project_filter": project_filter,
    "projects": projects,
    "project_count": len(projects),
}, indent=2) + "\n", encoding="utf-8")

listed = subprocess.run(
    [str(HOME / ".local/bin/SOP-GDC-001"), "--list"],
    cwd=HOME, env={"HOME": str(HOME), "PATH": "/usr/bin:/bin"},
    capture_output=True, text=True,
)
(EVIDENCE / "list_command.txt").write_text(listed.stdout, encoding="utf-8")
(EVIDENCE / "list_command.stderr.txt").write_text(listed.stderr, encoding="utf-8")

api_ids = [row["project_id"] for row in projects]
lines = listed.stdout.splitlines()
command_ids = [line.split()[0] for line in lines if line.startswith("TCGA-")]
comparison = {
    "exit_code": listed.returncode,
    "release_line": next((line for line in lines if line.startswith("GDC release:")), ""),
    "count_line": next((line for line in lines if line.startswith("Current TCGA projects:")), ""),
    "exact_id_set": set(api_ids) == set(command_ids),
    "project_count": len(api_ids),
}
(EVIDENCE / "list_comparison.json").write_text(json.dumps(comparison, indent=2) + "\n", encoding="utf-8")

file_filter = {"op": "and", "content": [
    {"op": "=", "content": {"field": "cases.project.program.name", "value": "TCGA"}},
    {"op": "=", "content": {"field": "data_category", "value": "Transcriptome Profiling"}},
    {"op": "=", "content": {"field": "data_type", "value": "Gene Expression Quantification"}},
    {"op": "=", "content": {"field": "experimental_strategy", "value": "RNA-Seq"}},
    {"op": "=", "content": {"field": "analysis.workflow_type", "value": "STAR - Counts"}},
    {"op": "=", "content": {"field": "data_format", "value": "TSV"}},
    {"op": "=", "content": {"field": "access", "value": "open"}},
    {"op": "=", "content": {"field": "state", "value": "released"}},
]}
fields = "file_id,file_size,cases.project.project_id,cases.samples.sample_id"
agg = collections.defaultdict(lambda: {"files": 0, "bytes": 0, "samples": set()})
offset, total = 0, None
while True:
    body = json.dumps({"filters": file_filter, "fields": fields, "format": "JSON", "size": 1000, "from": offset}).encode()
    request = urllib.request.Request(API + "/files", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as response:
        page = json.load(response)
    if total is None:
        total = page["data"]["pagination"]["total"]
    for hit in page["data"]["hits"]:
        project = "?"
        try:
            project = hit.get("cases", [{}])[0].get("project", {}).get("project_id", "?")
        except (AttributeError, IndexError):
            pass
        row = agg[project]
        row["files"] += 1
        row["bytes"] += int(hit.get("file_size") or 0)
        for sample in (hit.get("cases", [{}])[0].get("samples", []) or []):
            if sample.get("sample_id"):
                row["samples"].add(sample["sample_id"])
    offset += 1000
    if offset >= total:
        break

rows = [
    {"project_id": pid, "candidate_files": value["files"], "candidate_samples": len(value["samples"]), "candidate_bytes": value["bytes"]}
    for pid, value in sorted(agg.items())
]
(EVIDENCE / "metadata_estimate.tsv").write_text(
    "project_id\tcandidate_files\tcandidate_samples\tcandidate_bytes\n" + "\n".join(
        f"{row['project_id']}\t{row['candidate_files']}\t{row['candidate_samples']}\t{row['candidate_bytes']}" for row in rows
    ) + "\n", encoding="utf-8")
print("query_started_utc:", started)
print("release:", release)
print("projects:", len(api_ids), "| --list exit:", listed.returncode, "| exact id set:", comparison["exact_id_set"], "|", comparison["release_line"])
print("candidate files:", sum(row["candidate_files"] for row in rows), "| bytes: %.2f GiB" % (sum(row["candidate_bytes"] for row in rows) / 2**30))
print("per-project bytes min/median/max GiB: %.2f %.2f %.2f" % (
    min(row["candidate_bytes"] for row in rows) / 2**30,
    sorted(row["candidate_bytes"] for row in rows)[len(rows) // 2] / 2**30,
    max(row["candidate_bytes"] for row in rows) / 2**30,
))
