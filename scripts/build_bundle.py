#!/usr/bin/env python3
"""Build the single reproducible SOP-GDC-001 v1.2.0 candidate archive."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from typing import Iterable


ROOT = Path(__file__).resolve().parents[1]
PYTHON_ROOT = ROOT / "python"
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))
import platform_runtime


PRODUCT = "SOP-GDC-001"
VERSION = "1.2.0"
ARCHIVE_ROOT = "SOP-GDC-001-v1.2.0"
ARCHIVE_NAME = f"{ARCHIVE_ROOT}.tar.gz"
DTT_SHA256_BY_PLATFORM = {
    key: value["dtt_binary_sha256"] for key, value in platform_runtime.PLATFORM_SPECS.items()
}
GENCODE_TABLE_SHA256 = "ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355"
GENCODE_PROVENANCE_SHA256 = "0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d"


class BundleError(Exception):
    """A controlled bundle construction failure."""


def source_version(repo: Path) -> str:
    path = repo / "VERSION"
    try:
        value = path.read_text(encoding="ascii")
    except (OSError, UnicodeError) as exc:
        raise BundleError(f"source VERSION is unavailable: {path}") from exc
    if value != VERSION + "\n":
        raise BundleError(f"source VERSION must be exactly {VERSION!r} followed by one newline")
    return value[:-1]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def mode_string(path: Path) -> str:
    return format(stat.S_IMODE(path.lstat().st_mode), "04o")


def _strict_input(path: Path, option: str) -> Path:
    if not path.is_absolute():
        raise BundleError(f"{option} must name an absolute executable file")
    try:
        mode = path.lstat().st_mode
    except OSError as exc:
        raise BundleError(f"{option} is unavailable: {path}") from exc
    if stat.S_ISLNK(mode) or not stat.S_ISREG(mode) or not mode & stat.S_IXUSR:
        raise BundleError(f"{option} must name a regular non-symlink executable file")
    return path


def dtt_version(path: Path) -> str:
    try:
        result = subprocess.run([str(path), "--version"], check=False, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        raise BundleError(f"cannot execute host-compatible DTT: {exc}") from exc
    output = (result.stdout + " " + result.stderr).strip()
    if result.returncode != 0:
        raise BundleError(f"host-compatible DTT --version failed: {output}")
    return output


def validate_dtt_inputs(wsl: Path, mac: Path, *, host_platform: str | None = None) -> dict[str, Path]:
    inputs = {
        "wsl2-x86_64": _strict_input(wsl, "--dtt-wsl2-x86-64"),
        "macos-arm64": _strict_input(mac, "--dtt-macos-arm64"),
    }
    selected = host_platform
    if selected is None:
        try:
            selected = platform_runtime.resolve_platform()
        except platform_runtime.PlatformError as exc:
            raise BundleError(str(exc)) from exc
    if selected not in inputs:
        raise BundleError(f"unsupported builder host platform: {selected}")
    for key, path in inputs.items():
        if sha256_file(path) != DTT_SHA256_BY_PLATFORM[key]:
            raise BundleError(f"{key} DTT hash does not match the frozen identity")
        if key == selected and dtt_version(path) != "2.3":
            raise BundleError(f"{key} DTT version does not match 2.3")
    return inputs


def copy_payload(source: Path, destination: Path, mode: int) -> None:
    try:
        source_mode = source.lstat().st_mode
    except OSError as exc:
        raise BundleError(f"bundle input is unavailable: {source}") from exc
    if stat.S_ISLNK(source_mode) or not stat.S_ISREG(source_mode):
        raise BundleError(f"bundle input is not a regular file: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    destination.chmod(mode)


def output_files(repo: Path, dtts: dict[str, Path]) -> list[tuple[str, Path, int]]:
    return [
        ("README.md", repo / "README.md", 0o644),
        ("SOP-GDC-001", repo / "SOP-GDC-001", 0o755),
        ("bin/SOP-GDC-001", repo / "bin" / "SOP-GDC-001", 0o755),
        ("engine/SOP_GDC_001_v1.2.0.py", repo / "SOP_GDC_001_v1.2.0.py", 0o755),
        ("engine/python/platform_runtime.py", repo / "python" / "platform_runtime.py", 0o644),
        ("engine/python/doctor.py", repo / "python" / "doctor.py", 0o644),
        ("engine/python/maintenance.py", repo / "python" / "maintenance.py", 0o644),
        ("engine/dtt/wsl2-x86_64/gdc-client", dtts["wsl2-x86_64"], 0o755),
        ("engine/dtt/macos-arm64/gdc-client", dtts["macos-arm64"], 0o755),
        ("engine/resources/gencode_v36_gene_table.tsv", repo / "resources" / "gencode_v36_gene_table.tsv", 0o644),
        ("engine/resources/gencode_v36_provenance.json", repo / "resources" / "gencode_v36_provenance.json", 0o644),
        ("lifecycle/legacy_v0.1.0_inventory.json", repo / "lifecycle" / "legacy_v0.1.0_inventory.json", 0o644),
        ("lifecycle/sop_gdc_lifecycle.py", repo / "lifecycle" / "lifecycle.py", 0o644),
        ("config/product_dependencies.tsv", repo / "config" / "product_dependencies.tsv", 0o644),
        ("licenses/dtt/LICENSE", repo / "licenses" / "dtt" / "LICENSE", 0o644),
        ("licenses/dtt/NOTICE.txt", repo / "licenses" / "dtt" / "NOTICE.txt", 0o644),
        ("licenses/dtt/THIRD_PARTY_NOTICES.txt", repo / "licenses" / "dtt" / "THIRD_PARTY_NOTICES.txt", 0o644),
    ]


def build_manifest(root: Path, payloads: Iterable[str]) -> dict[str, object]:
    inventory_paths = list(payloads) + ["RELEASE_MANIFEST.json", "SHA256SUMS"]
    files = []
    for relative in sorted(inventory_paths, key=lambda value: value.encode("ascii")):
        path = root / relative
        files.append({
            "mode": "0644" if relative in {"RELEASE_MANIFEST.json", "SHA256SUMS", "VERSION"} else mode_string(path),
            "path": relative,
            "role": "release_manifest" if relative == "RELEASE_MANIFEST.json" else "checksum_manifest" if relative == "SHA256SUMS" else "payload",
            "sha256": None if relative in {"RELEASE_MANIFEST.json", "SHA256SUMS"} else sha256_file(path),
        })
    supported = {key: dict(value) for key, value in platform_runtime.PLATFORM_SPECS.items()}
    for key in supported:
        supported[key]["dtt_binary_sha256"] = DTT_SHA256_BY_PLATFORM[key]
    return {
        "archive_root": ARCHIVE_ROOT,
        "dependency_ownership": {
            "core_launcher_lifecycle": "BUNDLE_OWNED_PINNED",
            "dtt_gdc_client_2.3": "BUNDLE_OWNED_PINNED",
            "gencode_v36": "BUNDLE_OWNED_PINNED",
            "python3": "PLATFORM_OWNED_DYNAMIC_COMPATIBLE",
            "system_bash": "PLATFORM_OWNED_DYNAMIC_COMPATIBLE",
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
        "manifest_format_version": 2,
        "minimum_python": "3.11",
        "product_id": PRODUCT,
        "sop_version": VERSION,
        "supported_platforms": supported,
    }


def build_tree(repo: Path, output: Path, wsl: Path, mac: Path, *, host_platform: str | None = None) -> Path:
    repo = repo.resolve()
    output = output.resolve()
    if output.name != ARCHIVE_ROOT:
        raise BundleError(f"output tree must be named {ARCHIVE_ROOT}")
    if output.exists():
        raise BundleError(f"refusing to replace existing output: {output}")
    source_version(repo)
    dtts = validate_dtt_inputs(wsl, mac, host_platform=host_platform)
    if sha256_file(repo / "resources" / "gencode_v36_gene_table.tsv") != GENCODE_TABLE_SHA256:
        raise BundleError("GENCODE table identity does not match v36")
    if sha256_file(repo / "resources" / "gencode_v36_provenance.json") != GENCODE_PROVENANCE_SHA256:
        raise BundleError("GENCODE provenance identity does not match v36")
    output.mkdir(parents=True)
    try:
        copied: list[str] = []
        copy_payload(repo / "VERSION", output / "VERSION", 0o644)
        copied.append("VERSION")
        for relative, source, mode in output_files(repo, dtts):
            copy_payload(source, output / relative, mode)
            copied.append(relative)
        manifest = build_manifest(output, copied)
        manifest_path = output / "RELEASE_MANIFEST.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        manifest_path.chmod(0o644)
        copied.append("RELEASE_MANIFEST.json")
        checksum_lines = [f"{sha256_file(output / relative)}  {relative}" for relative in sorted(copied, key=lambda value: value.encode("ascii"))]
        checksum = output / "SHA256SUMS"
        checksum.write_text("\n".join(checksum_lines) + "\n", encoding="ascii", newline="\n")
        checksum.chmod(0o644)
        return output
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


def _tar_paths(root: Path) -> list[Path]:
    return [root] + sorted(root.rglob("*"), key=lambda path: path.relative_to(root.parent).as_posix().encode("ascii"))


def create_archive(tree: Path, archive: Path) -> Path:
    if archive.name != ARCHIVE_NAME:
        raise BundleError(f"archive must be named {ARCHIVE_NAME}")
    if archive.exists():
        raise BundleError(f"refusing to replace existing archive: {archive}")
    archive.parent.mkdir(parents=True, exist_ok=True)
    temporary = archive.parent / f".{ARCHIVE_NAME}.tmp-{os.getpid()}"
    if temporary.exists():
        raise BundleError(f"temporary archive path already exists: {temporary}")
    try:
        with temporary.open("xb") as raw:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as bundle:
                    for path in _tar_paths(tree):
                        relative = path.relative_to(tree.parent).as_posix()
                        if not relative.isascii():
                            raise BundleError(f"non-ASCII archive member: {relative}")
                        info = bundle.gettarinfo(str(path), arcname=relative)
                        if not (info.isdir() or info.isreg()):
                            raise BundleError(f"unsupported archive member type: {relative}")
                        info.uid = info.gid = 0
                        info.uname = info.gname = ""
                        info.mtime = 0
                        if info.isdir():
                            info.mode = 0o755
                            bundle.addfile(info)
                        else:
                            with path.open("rb") as handle:
                                bundle.addfile(info, handle)
        os.replace(temporary, archive)
        return archive
    except Exception:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def create_checksum_sidecar(archive: Path) -> Path:
    """Write the external checksum using only the archive basename."""
    sidecar = archive.with_name(f"{archive.name}.sha256")
    if sidecar.exists():
        raise BundleError(f"refusing to replace existing checksum sidecar: {sidecar}")
    temporary = sidecar.parent / f".{sidecar.name}.tmp-{os.getpid()}"
    if temporary.exists():
        raise BundleError(f"temporary checksum sidecar path already exists: {temporary}")
    try:
        with temporary.open("x", encoding="ascii", newline="\n") as handle:
            handle.write(f"{sha256_file(archive)}  {archive.name}\n")
        os.replace(temporary, sidecar)
        return sidecar
    except Exception:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def build_bundle(repo: Path, archive: Path, wsl: Path, mac: Path, *, host_platform: str | None = None) -> Path:
    archive = archive.resolve()
    if archive.name != ARCHIVE_NAME:
        raise BundleError(f"archive must be named {ARCHIVE_NAME}")
    archive.parent.mkdir(parents=True, exist_ok=True)
    sidecar = archive.with_name(f"{archive.name}.sha256")
    if sidecar.exists():
        raise BundleError(f"refusing to replace existing checksum sidecar: {sidecar}")
    with tempfile.TemporaryDirectory(prefix=".SOP-GDC-001-build-", dir=archive.parent) as directory:
        tree = build_tree(repo, Path(directory) / ARCHIVE_ROOT, wsl, mac, host_platform=host_platform)
        create_archive(tree, archive)
    try:
        create_checksum_sidecar(archive)
    except Exception:
        try:
            archive.unlink()
        except FileNotFoundError:
            pass
        raise
    return archive


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help=f"exact output archive path ending in {ARCHIVE_NAME}")
    parser.add_argument("--dtt-wsl2-x86-64", type=Path, required=True)
    parser.add_argument("--dtt-macos-arm64", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        archive = build_bundle(ROOT, args.output, args.dtt_wsl2_x86_64, args.dtt_macos_arm64)
    except BundleError as exc:
        print(f"BUNDLE_ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Built: {archive}")
    print(f"SHA-256: {sha256_file(archive)}")
    print(f"Checksum sidecar: {archive}.sha256")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
