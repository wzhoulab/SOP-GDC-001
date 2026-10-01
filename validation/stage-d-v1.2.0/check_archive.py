"""Check the Stage D archive against its sidecar, inventory and frozen source."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile

sys.dont_write_bytecode = True
repo = Path(__file__).resolve().parents[2]
archive = Path(sys.argv[1]).resolve()
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
assert archive.name == "SOP-GDC-001-v1.2.0.tar.gz"
assert archive.with_name(archive.name + ".sha256").read_text() == f"{digest}  {archive.name}\n"
with tarfile.open(archive, "r:gz") as bundle:
    members = bundle.getmembers()
    assert all(m.isdir() or m.isreg() for m in members)
    assert all(not m.name.startswith("/") and ".." not in Path(m.name).parts for m in members)
    files = {m.name.removeprefix("SOP-GDC-001-v1.2.0/"): bundle.extractfile(m).read()
             for m in members if m.isreg()}
assert len(files) == 20
for line in files["SHA256SUMS"].decode().splitlines():
    expected, name = line.split("  ", 1)
    assert hashlib.sha256(files[name]).hexdigest() == expected, name
assert len(files["SHA256SUMS"].decode().splitlines()) == 19
manifest = json.loads(files["RELEASE_MANIFEST.json"])
assert manifest["product_id"] == "SOP-GDC-001"
assert manifest["sop_version"] == "1.2.0"
assert manifest["manifest_format_version"] == 2
assert manifest["minimum_python"] == "3.11"
assert set(manifest["supported_platforms"]) == {"wsl2-x86_64", "macos-arm64"}
assert {entry["path"] for entry in manifest["files"]} == set(files)
for entry in manifest["files"]:
    if entry["sha256"] is not None:
        assert hashlib.sha256(files[entry["path"]]).hexdigest() == entry["sha256"]
mapping = {"VERSION": "VERSION", "README.md": "README.md", "SOP-GDC-001": "SOP-GDC-001",
           "bin/SOP-GDC-001": "bin/SOP-GDC-001",
           "engine/SOP_GDC_001_v1.2.0.py": "SOP_GDC_001_v1.2.0.py",
           "lifecycle/sop_gdc_lifecycle.py": "lifecycle/lifecycle.py"}
for name in files:
    if name.startswith("engine/python/") or name.startswith("engine/resources/"):
        mapping[name] = name.removeprefix("engine/")
    elif name.startswith(("config/", "licenses/")) or name == "lifecycle/legacy_v0.1.0_inventory.json":
        mapping[name] = name
for bundled, source in mapping.items():
    assert files[bundled] == (repo / source).read_bytes(), source
assert files["VERSION"] == b"1.2.0\n"
assert len(files["engine/resources/gencode_v36_gene_table.tsv"].splitlines()) - 1 == 60660
for key, expected in {
    "wsl2-x86_64": "1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96",
    "macos-arm64": "c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b",
}.items():
    assert hashlib.sha256(files[f"engine/dtt/{key}/gdc-client"]).hexdigest() == expected
    assert manifest["supported_platforms"][key]["dtt_binary_sha256"] == expected
    assert manifest["supported_platforms"][key]["dtt_runtime_version"] == "2.3"
print(json.dumps({"archive_sha256": digest, "sidecar": "MATCH", "internal_checksums": "19/19 PASS",
                  "manifest_sha256": hashlib.sha256(files["RELEASE_MANIFEST.json"]).hexdigest(),
                  "manifest_files": 20, "payload_equals_source": True,
                  "engine_sha256": hashlib.sha256(files["engine/SOP_GDC_001_v1.2.0.py"]).hexdigest(),
                  "gencode": manifest["gencode"], "supported_platforms": manifest["supported_platforms"],
                  "minimum_python": manifest["minimum_python"], "result": "PASS"}, indent=2))
