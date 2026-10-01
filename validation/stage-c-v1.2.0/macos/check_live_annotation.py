"""Native live check of the final product's pinned acquisition and parser."""
import importlib.util
import json
import platform
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[3]
engine = root / "SOP_GDC_001_v1.2.0.py"
spec = importlib.util.spec_from_file_location("stage_c_native_annotation", engine)
sop = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = sop
spec.loader.exec_module(sop)
assert platform.system() == "Darwin" and platform.machine() == "arm64"
with tempfile.TemporaryDirectory(prefix="sop-gdc-stage-c-annotation-") as directory:
    transient = Path(directory)
    artifact, outer_digest = sop.acquire_subtype_evidence(transient)
    inner_digest = sop.sha256_file(artifact)
    assert inner_digest == sop.SUBTYPE_EVIDENCE["artifact_sha256"]
    assert artifact.parent == transient and artifact.name == "mmc2.xlsx"
    # Acquisition verifies the inner digest before the parser consumes any values.
    records = sop.read_subtype_workbook(artifact)
    assert len(records) == 1198
    assert all(set(sop.SUBTYPE_REQUIRED_HEADERS) <= set(row) for row in records.values())
assert not transient.exists()
print(json.dumps({
    "result": "PASS", "engine_sha256": sop.sha256_file(engine),
    "python": sys.version.split()[0], "architecture": platform.machine(),
    "inner_artifact": "mmc2.xlsx", "inner_sha256": inner_digest,
    "hash_verified_before_parse": True, "worksheet": sop.SUBTYPE_EVIDENCE["worksheet"],
    "required_headers": list(sop.SUBTYPE_REQUIRED_HEADERS), "parsed_records": len(records),
    "outer_archive_sha256_non_authoritative": outer_digest,
    "transient_storage_removed": True, "published_xlsx": False,
}, indent=2))
