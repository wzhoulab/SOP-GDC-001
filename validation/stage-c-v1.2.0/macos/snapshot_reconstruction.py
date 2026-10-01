#!/usr/bin/env python3
"""Record exact bytes and authority of the isolated Mac CHOL reconstruction."""
import argparse
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("root", type=Path)
parser.add_argument("output", type=Path)
parser.add_argument("--same-as", type=Path)
args = parser.parse_args()
files = {}
for path in sorted(args.root.rglob("*")):
    if path.is_symlink():
        raise SystemExit(f"Unexpected symlink: {path.relative_to(args.root)}")
    if path.is_file():
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        files[path.relative_to(args.root).as_posix()] = digest.hexdigest()
manifest = json.loads((args.root / "08_manifest/run_manifest.json").read_text())
keys = ("run_id", "status", "project_id", "started_at_utc", "completed_at_utc",
        "gdc_data_release", "planning_release", "sample_scope", "gene_type",
        "canonical_core_run_id", "canonical_raw_sha256", "canonical_display_sha256",
        "delivered_sample_count", "derived_generation")
facts = {"context": "macOS Stage C qualification reconstruction",
         "manifest": {key: manifest.get(key) for key in keys}, "files": files}
facts["manifest"]["planned_sample_count"] = len(manifest["planned_sample_ids"])
if args.same_as:
    previous = json.loads(args.same_as.read_text())
    assert previous["files"] == files, "No-op changed tree file membership/bytes"
    assert previous["manifest"] == facts["manifest"], "No-op changed authority identity"
    facts["byte_identical_noop"] = True
args.output.write_text(json.dumps(facts, indent=2, sort_keys=True) + "\n")
print(json.dumps(facts["manifest"], sort_keys=True))
print("files", len(files), "byte_identical_noop", facts.get("byte_identical_noop"))
