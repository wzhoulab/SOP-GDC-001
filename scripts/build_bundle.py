#!/usr/bin/env python3
"""Build the one supported SOP-GDC-001 v0.7.0 local bundle.

The builder accepts an already qualified DTT executable. It never downloads
dependencies and refuses to replace an existing output directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys


PRODUCT = "SOP-GDC-001"
VERSION = "0.7.0"
ARCHIVE_ROOT = "SOP-GDC-001-v0.7.0"
DTT_SHA256 = "1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96"
GENCODE_TABLE_SHA256 = "ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355"
GENCODE_PROVENANCE_SHA256 = "0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d"


class BundleError(Exception):
    """A controlled bundle construction failure."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def mode_string(path: Path) -> str:
    return format(stat.S_IMODE(path.stat().st_mode), "04o")


def copy_payload(source: Path, destination: Path, mode: int | None = None) -> None:
    if not source.is_file() or source.is_symlink():
        raise BundleError(f"bundle input is not a regular file: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    if mode is None:
        source_mode = stat.S_IMODE(source.stat().st_mode)
        # Recovery copies on a Windows mount may report 0777. The bundle
        # contract records the payload's intended regular-file mode instead.
        os_mode = 0o755 if source_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH) else 0o644
    else:
        os_mode = mode
    if os_mode not in {0o644, 0o755}:
        raise BundleError(f"bundle input has unsupported mode: {source}")
    destination.chmod(os_mode)


def dtt_version(path: Path) -> str:
    try:
        result = subprocess.run([str(path), "--version"], check=False, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        raise BundleError(f"cannot execute qualified DTT: {exc}") from exc
    output = (result.stdout + " " + result.stderr).strip()
    if result.returncode != 0:
        raise BundleError(f"qualified DTT --version failed: {output}")
    return output


def output_files(repo: Path, dtt: Path) -> list[tuple[str, Path]]:
    files = [
        ("README.md", repo / "README.md"),
        ("SOP-GDC-001", repo / "SOP-GDC-001"),
        ("VERSION", None),
        ("bin/SOP-GDC-001", repo / "bin" / "SOP-GDC-001"),
        ("engine/SOP_GDC_001_v0.7.0.py", repo / "SOP_GDC_001_v0.7.0.py"),
        ("engine/doctor.py", repo / "doctor.py"),
        ("engine/maintenance.py", repo / "maintenance.py"),
        ("engine/dtt/gdc-client", dtt),
        ("engine/resources/gencode_v36_gene_table.tsv", repo / "resources" / "gencode_v36_gene_table.tsv"),
        ("engine/resources/gencode_v36_provenance.json", repo / "resources" / "gencode_v36_provenance.json"),
        ("lifecycle/legacy_v0.1.0_inventory.json", repo / "lifecycle" / "legacy_v0.1.0_inventory.json"),
        ("lifecycle/sop_gdc_lifecycle.py", repo / "lifecycle" / "sop_gdc_lifecycle.py"),
        ("licenses/dtt/LICENSE", repo / "licenses" / "dtt" / "LICENSE"),
        ("licenses/dtt/NOTICE.txt", repo / "licenses" / "dtt" / "NOTICE.txt"),
        ("licenses/dtt/THIRD_PARTY_NOTICES.txt", repo / "licenses" / "dtt" / "THIRD_PARTY_NOTICES.txt"),
    ]
    return files


def build_manifest(root: Path, paths: list[str]) -> dict[str, object]:
    files = []
    for relative in sorted(paths + ["RELEASE_MANIFEST.json", "SHA256SUMS"], key=lambda value: value.encode("utf-8")):
        path = root / relative
        files.append({
            "mode": "0644" if relative in {"RELEASE_MANIFEST.json", "SHA256SUMS", "VERSION"} else mode_string(path),
            "path": relative,
            "role": "release_manifest" if relative == "RELEASE_MANIFEST.json" else "checksum_manifest" if relative == "SHA256SUMS" else "payload",
            "sha256": None if relative in {"RELEASE_MANIFEST.json", "SHA256SUMS"} else sha256_file(path),
        })
    return {
        "architecture": "x86_64",
        "archive_root": ARCHIVE_ROOT,
        "dependency_ownership": {
            "core_launcher_lifecycle": "BUNDLE_OWNED_PINNED",
            "dtt_gdc_client_2.3": "BUNDLE_OWNED_PINNED",
            "gencode_v36": "BUNDLE_OWNED_PINNED",
            "usr_bin_python3": "PLATFORM_OWNED_DYNAMIC_COMPATIBLE",
            "wsl_ubuntu_base_libraries": "PLATFORM_OWNED_DYNAMIC_COMPATIBLE",
        },
        "dtt": {
            "binary": "engine/dtt/gdc-client",
            "binary_sha256": DTT_SHA256,
            "platform": "Ubuntu x64",
            "product": "GDC Data Transfer Tool",
            "product_identity": "2.3.0",
            "upstream_archive_md5": "18591d74de07cdcd396dab71c52663da",
            "upstream_archive_sha256": "5805635e5551962280589f5a59d047bde93b380c653de2b9b62460e7336c8189",
            "upstream_url": "https://gdc.cancer.gov/system/files/public/file/gdc-client_2.3_Ubuntu_x64-py3.8-ubuntu-20.04.zip",
            "version_output": "2.3",
        },
        "files": files,
        "gencode": {
            "provenance": "engine/resources/gencode_v36_provenance.json",
            "provenance_sha256": GENCODE_PROVENANCE_SHA256,
            "table": "engine/resources/gencode_v36_gene_table.tsv",
            "table_columns": ["gdc_gene_id", "official_gene_symbol", "entrez_gene_id", "ensembl_gene_id", "gene_type"],
            "table_data_rows": 60660,
            "table_sha256": GENCODE_TABLE_SHA256,
        },
        "manifest_format_version": 1,
        "minimum_python": "3.11",
        "product_id": PRODUCT,
        "sop_version": VERSION,
        "target_platform": "WSL2 Ubuntu 26.04 LTS",
    }


def build_bundle(repo: Path, output: Path, dtt: Path) -> Path:
    repo = repo.resolve()
    output = output.resolve()
    if output.name != ARCHIVE_ROOT:
        raise BundleError(f"output directory must be named {ARCHIVE_ROOT}")
    if output.exists():
        raise BundleError(f"refusing to replace existing output: {output}")
    if not dtt.is_absolute():
        raise BundleError("--dtt must name an absolute executable file")
    try:
        dtt_mode = dtt.lstat().st_mode
    except OSError:
        dtt_mode = 0
    if not stat.S_ISREG(dtt_mode) or not dtt_mode & stat.S_IXUSR:
        raise BundleError("--dtt must name an absolute executable file")
    if sha256_file(dtt) != DTT_SHA256 or dtt_version(dtt) != "2.3":
        raise BundleError("qualified DTT identity does not match 2.3.0")
    if sha256_file(repo / "resources" / "gencode_v36_gene_table.tsv") != GENCODE_TABLE_SHA256:
        raise BundleError("GENCODE table identity does not match v36")
    if sha256_file(repo / "resources" / "gencode_v36_provenance.json") != GENCODE_PROVENANCE_SHA256:
        raise BundleError("GENCODE provenance identity does not match v36")
    output.mkdir(parents=True)
    try:
        copied: list[str] = []
        for relative, source in output_files(repo, dtt):
            destination = output / relative
            if relative == "VERSION":
                destination.write_text(VERSION + "\n", encoding="utf-8", newline="\n")
                destination.chmod(0o644)
            else:
                copy_payload(source, destination)
            copied.append(relative)
        manifest = build_manifest(output, copied)
        (output / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        (output / "RELEASE_MANIFEST.json").chmod(0o644)
        copied.append("RELEASE_MANIFEST.json")
        checksum_lines = [f"{sha256_file(output / relative)}  {relative}" for relative in sorted(copied, key=lambda value: value.encode("utf-8"))]
        (output / "SHA256SUMS").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8", newline="\n")
        (output / "SHA256SUMS").chmod(0o644)
        return output
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dtt", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        root = build_bundle(Path(__file__).resolve().parents[1], args.output, args.dtt)
    except BundleError as exc:
        print(f"BUNDLE_ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Built: {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
