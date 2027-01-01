#!/usr/bin/env python3
"""Manifest-owned lifecycle for the dual-platform v1.2.2 bundle.

The lifecycle owns only the installed release files listed in its manifest.
It validates a local bundle before staging it and switches the stable command
only after the staged release has passed its identity checks.  Install and
bundle-root upgrade remain available for the first upgrade from an installed
v1.0.0 layout; the installed command additionally upgrades from one released
archive in HOME with its matching .sha256 sidecar.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unicodedata
from typing import Any, Callable, Iterable, Mapping, Sequence


PRODUCT = "SOP-GDC-001"
VERSION = "1.2.2"
ARCHIVE_ROOT = "SOP-GDC-001-v1.2.2"
MIN_PYTHON = (3, 11)
# These manifest-owned installed releases are supported starting points for the
# upgrade to 1.2.2; they also keep their historical rollback/reactivation
# support.  v1.2.1 remains the Current Formal release.
SUPPORTED_MANIFEST_PREDECESSORS = {"0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0", "1.0.0", "1.1.0", "1.2.0", "1.2.1"}
DTT_SHA256_BY_PLATFORM = {
    "wsl2-x86_64": "1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96",
    "macos-arm64": "c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b",
}
GENCODE_TABLE_SHA256 = "ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355"
GENCODE_PROVENANCE_SHA256 = "0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d"
STABLE_COMMAND = ".local/bin/SOP-GDC-001"
PRODUCT_ROOT = ".local/share/SOP-GDC-001"
INSTALL_MANIFEST = f"{PRODUCT_ROOT}/INSTALL_MANIFEST.json"


class LifecycleError(Exception):
    """A controlled lifecycle failure."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_relative(value: Any) -> str:
    if not isinstance(value, str) or not value or "\\" in value:
        raise LifecycleError("manifest contains an unsafe relative path")
    raw_parts = value.split("/")
    if value.startswith("/") or value.endswith("/") or any(part in {"", ".", ".."} for part in raw_parts):
        raise LifecycleError(f"manifest contains an unsafe path: {value!r}")
    parsed = PurePosixPath(value)
    if parsed.is_absolute() or any(part in {"", ".", ".."} for part in parsed.parts):
        raise LifecycleError(f"manifest contains an unsafe path: {value!r}")
    return parsed.as_posix()


def validate_members(members: Sequence[tarfile.TarInfo], expected_root: str) -> list[tarfile.TarInfo]:
    """Validate a complete tar namespace before any extraction.

    Only regular files with mode 0644/0755 and directories with mode 0755 are
    accepted; links, devices, sparse members, and other special types are
    rejected rather than normalized.
    """
    if not members:
        raise LifecycleError("candidate archive is empty")
    normalized: set[str] = set()
    folded: set[str] = set()
    for member in members:
        name = member.name
        if not name or not name.isascii() or "\\" in name or name.startswith("/"):
            raise LifecycleError("candidate archive contains a non-ASCII, empty, absolute, or ambiguous path")
        raw_parts = name.split("/")
        if name.endswith("/") or any(part in {"", ".", ".."} for part in raw_parts):
            raise LifecycleError(f"candidate archive contains an unsafe or ambiguous path: {name}")
        parsed = PurePosixPath(name)
        if any(part in {"", ".", ".."} for part in parsed.parts) or parsed.parts[0] != expected_root:
            raise LifecycleError(f"candidate archive contains an unsafe or unexpected path: {name}")
        canonical = unicodedata.normalize("NFC", parsed.as_posix())
        folded_name = canonical.casefold()
        if canonical in normalized or folded_name in folded:
            raise LifecycleError(f"candidate archive contains a duplicate or filesystem-colliding path: {name}")
        normalized.add(canonical)
        folded.add(folded_name)
        if member.isdir():
            if member.mode != 0o755:
                raise LifecycleError(f"candidate archive directory mode is not allowed: {name}")
            continue
        if not member.isreg() or member.issparse() or member.islnk() or member.issym() or member.isdev() or member.isfifo():
            raise LifecycleError(f"candidate archive contains an unsupported member type: {name}")
        if member.mode not in {0o644, 0o755}:
            raise LifecycleError(f"candidate archive file mode is not allowed: {name}")
    if members[0].name != expected_root or not members[0].isdir():
        raise LifecycleError(f"candidate archive must start with the unique {expected_root} directory")
    return list(members)


def validate_archive_members(archive: Path, expected_root: str = ARCHIVE_ROOT) -> list[tarfile.TarInfo]:
    """Path-based namespace validation wrapper used by focused tests."""
    try:
        bundle = tarfile.open(archive, mode="r:gz")
    except (OSError, tarfile.TarError) as exc:
        raise LifecycleError("candidate archive cannot be read") from exc
    with bundle:
        members = bundle.getmembers()
    return validate_members(members, expected_root)


def read_sidecar_digest(sidecar: Path, archive_name: str) -> str:
    """Read the one standard sha256sum/shasum entry for the archive basename."""
    if not regular_file(sidecar):
        raise LifecycleError(f"archive checksum sidecar is missing: {sidecar.name}")
    try:
        lines = [line.strip() for line in sidecar.read_text(encoding="ascii").splitlines() if line.strip()]
    except (OSError, UnicodeError) as exc:
        raise LifecycleError("archive checksum sidecar cannot be read") from exc
    if len(lines) != 1:
        raise LifecycleError("archive checksum sidecar must contain exactly one entry")
    match = re.fullmatch(r"([0-9a-fA-F]{64})  (.+)", lines[0])
    if not match or match.group(2) != archive_name:
        raise LifecycleError("archive checksum sidecar does not match the archive basename")
    return match.group(1).lower()


def open_candidate_archive(archive: Path, expected_root: str) -> tuple[Any, tarfile.TarFile, list[tarfile.TarInfo]]:
    """Open, sidecar-verify, and namespace-validate one archive on one handle.

    The checksum is computed over the same open object that is then listed and
    extracted, so verified bytes and consumed bytes cannot diverge.
    """
    handle = archive.open("rb")
    try:
        digest = hashlib.sha256()
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
        if digest.hexdigest() != read_sidecar_digest(archive.with_name(f"{archive.name}.sha256"), archive.name):
            raise LifecycleError("archive checksum does not match its sidecar")
        handle.seek(0)
        bundle = tarfile.open(fileobj=handle, mode="r:gz")
    except Exception:
        handle.close()
        raise
    try:
        members = validate_members(bundle.getmembers(), expected_root)
    except Exception:
        bundle.close()
        handle.close()
        raise
    return handle, bundle, members


def extract_verified_archive(bundle: tarfile.TarFile, members: Sequence[tarfile.TarInfo], destination_parent: Path, expected_root: str) -> Path:
    """Extract already-validated members from the same open archive object."""
    destination_parent = destination_parent.resolve()
    destination = destination_parent / expected_root
    if lexical_exists(destination):
        raise LifecycleError(f"refusing to replace existing extraction target: {destination}")
    transaction = Path(tempfile.mkdtemp(prefix=".SOP-GDC-001-extract-", dir=destination_parent))
    try:
        for member in members:
            relative = PurePosixPath(member.name)
            target = transaction.joinpath(*relative.parts)
            if member.isdir():
                target.mkdir(mode=0o755, parents=True, exist_ok=False)
                continue
            target.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
            source = bundle.extractfile(member)
            if source is None:
                raise LifecycleError(f"cannot read archive member: {member.name}")
            with target.open("xb") as output:
                shutil.copyfileobj(source, output)
            target.chmod(stat.S_IMODE(member.mode))
        extracted = transaction / expected_root
        os.rename(extracted, destination)
        return destination
    except Exception:
        shutil.rmtree(transaction, ignore_errors=True)
        raise
    finally:
        try:
            transaction.rmdir()
        except OSError:
            pass


def under(root: Path, relative: str) -> Path:
    safe = safe_relative(relative)
    root = root.resolve()
    candidate = root / Path(*PurePosixPath(safe).parts)
    try:
        candidate.relative_to(root)
    except ValueError:
        raise LifecycleError(f"path escapes its root: {relative}")
    return candidate


def owned_path(home: Path, relative: str) -> Path:
    """Return an installed path without resolving or following its leaf."""
    safe = safe_relative(relative)
    root = Path(home)
    try:
        root_stat = root.lstat()
    except FileNotFoundError:
        return root.joinpath(*PurePosixPath(safe).parts)
    if stat.S_ISLNK(root_stat.st_mode) or not stat.S_ISDIR(root_stat.st_mode):
        raise LifecycleError(f"installed home is not a real directory: {home}")
    parts = PurePosixPath(safe).parts
    current = root
    for part in parts[:-1]:
        current = current / part
        try:
            component_stat = current.lstat()
        except FileNotFoundError:
            return root.joinpath(*parts)
        if stat.S_ISLNK(component_stat.st_mode) or not stat.S_ISDIR(component_stat.st_mode):
            raise LifecycleError(f"installed path component is unsafe: {current}")
    return root.joinpath(*parts)


def regular_file(path: Path) -> bool:
    try:
        return stat.S_ISREG(path.lstat().st_mode)
    except FileNotFoundError:
        return False


def mode_string(path: Path) -> str:
    return format(stat.S_IMODE(path.lstat().st_mode), "04o")


def lexical_exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def all_regular_files(root: Path) -> list[str]:
    if not root.is_dir() or root.is_symlink():
        raise LifecycleError(f"bundle root is not a directory: {root}")
    result: list[str] = []
    for current, dirs, files in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        for name in list(dirs):
            path = current_path / name
            if path.is_symlink() or not path.is_dir():
                raise LifecycleError(f"bundle contains an invalid directory: {path}")
        for name in files:
            path = current_path / name
            if not regular_file(path):
                raise LifecycleError(f"bundle contains a non-regular file: {path}")
            result.append(path.relative_to(root).as_posix())
    return sorted(result, key=lambda value: value.encode("utf-8"))


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise LifecycleError(f"cannot read JSON metadata: {path}") from exc
    if not isinstance(value, dict):
        raise LifecycleError(f"JSON metadata is not an object: {path}")
    return value


def load_runtime(path: Path) -> Any:
    if not regular_file(path):
        raise LifecycleError(f"central platform runtime is unavailable: {path}")
    spec = importlib.util.spec_from_file_location("_sop_gdc_platform_runtime", path)
    if spec is None or spec.loader is None:
        raise LifecycleError("central platform runtime cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bundle_runtime(bundle_root: Path) -> Any:
    return load_runtime(bundle_root / "engine" / "python" / "platform_runtime.py")


def installed_runtime(home: Path, version: str) -> Any:
    return load_runtime(owned_path(home, f"{PRODUCT_ROOT}/releases/{version}/python/platform_runtime.py"))


def check_python(runtime: Any) -> str:
    try:
        return str(runtime.resolve_platform())
    except runtime.PlatformError as exc:
        raise LifecycleError(str(exc)) from exc


def validate_platform_records(runtime: Any, value: Any) -> Mapping[str, Mapping[str, Any]]:
    if not isinstance(value, Mapping) or set(value) != set(DTT_SHA256_BY_PLATFORM):
        raise LifecycleError("manifest supported_platforms identity is invalid")
    for key, frozen in runtime.PLATFORM_SPECS.items():
        record = value.get(key)
        if not isinstance(record, Mapping):
            raise LifecycleError(f"manifest platform record is invalid: {key}")
        for field, expected in frozen.items():
            wanted = DTT_SHA256_BY_PLATFORM[key] if field == "dtt_binary_sha256" else expected
            if record.get(field) != wanted:
                raise LifecycleError(f"manifest platform field mismatch: {key}.{field}")
    return value


def validate_dtt_payload(path: Path, key: str, *, execute_version: bool) -> None:
    try:
        mode = path.lstat().st_mode
    except OSError as exc:
        raise LifecycleError(f"DTT is unavailable: {path}") from exc
    if stat.S_ISLNK(mode) or not stat.S_ISREG(mode) or not mode & stat.S_IXUSR:
        raise LifecycleError(f"DTT is not a regular executable: {path}")
    if sha256_file(path) != DTT_SHA256_BY_PLATFORM[key]:
        raise LifecycleError(f"DTT hash does not match {key}")
    if execute_version and run_version(path) != "2.3":
        raise LifecycleError(f"DTT version does not match {key}")


def run_version(path: Path, *, cwd: Path | None = None) -> str:
    try:
        result = subprocess.run(
            [str(path), "--version"], check=False, capture_output=True, text=True,
            timeout=30, cwd=str(cwd) if cwd else None,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise LifecycleError(f"cannot execute bundled DTT: {exc}") from exc
    output = (result.stdout + " " + result.stderr).strip()
    if result.returncode != 0:
        raise LifecycleError(f"bundled DTT --version failed: {output}")
    return output


def validate_internal_checksums(root: Path, manifest_paths: set[str]) -> None:
    checksum_path = root / "SHA256SUMS"
    if not regular_file(checksum_path):
        raise LifecycleError("bundle SHA256SUMS is missing")
    entries: dict[str, str] = {}
    try:
        lines = checksum_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise LifecycleError("cannot read bundle SHA256SUMS") from exc
    for line in lines:
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            raise LifecycleError("bundle SHA256SUMS has an invalid line")
        path = safe_relative(match.group(2))
        if path == "SHA256SUMS" or path in entries:
            raise LifecycleError("bundle SHA256SUMS has a duplicate or self entry")
        entries[path] = match.group(1)
    expected = manifest_paths - {"SHA256SUMS"}
    if set(entries) != expected:
        raise LifecycleError("bundle SHA256SUMS does not cover the declared payload")
    for relative, expected_hash in entries.items():
        path = under(root, relative)
        if not regular_file(path) or sha256_file(path) != expected_hash:
            raise LifecycleError(f"bundle checksum mismatch: {relative}")


def validate_manifest_entries(root: Path, manifest: Mapping[str, Any]) -> set[str]:
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise LifecycleError("release manifest has no file inventory")
    paths: set[str] = set()
    for entry in files:
        if not isinstance(entry, Mapping):
            raise LifecycleError("release manifest has an invalid file entry")
        relative = safe_relative(entry.get("path"))
        if relative in paths:
            raise LifecycleError(f"release manifest has duplicate path: {relative}")
        paths.add(relative)
        path = under(root, relative)
        if not regular_file(path):
            raise LifecycleError(f"declared payload is missing or not regular: {relative}")
        expected_mode = entry.get("mode")
        if expected_mode not in {"0644", "0755"} or mode_string(path) != expected_mode:
            raise LifecycleError(f"payload mode mismatch: {relative}")
        expected_hash = entry.get("sha256")
        if relative not in {"RELEASE_MANIFEST.json", "SHA256SUMS"}:
            if not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
                raise LifecycleError(f"payload hash is missing: {relative}")
            if sha256_file(path) != expected_hash:
                raise LifecycleError(f"payload checksum mismatch: {relative}")
        elif expected_hash is not None:
            raise LifecycleError(f"generated checksum field must be null: {relative}")
    actual = set(all_regular_files(root))
    if actual != paths:
        extras = sorted(actual - paths)
        missing = sorted(paths - actual)
        detail = f" extras={extras}" if extras else ""
        detail += f" missing={missing}" if missing else ""
        raise LifecycleError(f"release manifest/file disagreement:{detail}")
    return paths


def validate_bundle_declaration(bundle_root: Path, *, expected_root: str, expected_version: str, runtime_factory: Callable[[], Any]) -> dict[str, Any]:
    """Validate one candidate bundle declaration without executing its code.

    ``expected_root`` and ``expected_version`` describe the candidate itself,
    so an installed release can validate a newer archive by reading only its
    declaration.  Payload paths, modes, hashes, and internal checksums are
    validated before ``runtime_factory`` is consulted for the trusted platform
    logic; the archive route passes the installed runtime, so candidate Python
    is never imported.  Bundle-root install/upgrade call the wrapper below,
    which requires the candidate to be this module's own version.
    """
    bundle_root = bundle_root.resolve()
    if bundle_root.name != expected_root:
        raise LifecycleError(f"candidate root must be {expected_root}")
    manifest = read_json(bundle_root / "RELEASE_MANIFEST.json")
    if manifest.get("manifest_format_version") != 2:
        raise LifecycleError("unsupported release manifest format")
    if manifest.get("product_id") != PRODUCT or manifest.get("sop_version") != expected_version:
        raise LifecycleError("candidate product or version identity is wrong")
    if manifest.get("minimum_python") != "3.11" or manifest.get("archive_root") != expected_root:
        raise LifecycleError("candidate runtime identity is wrong")
    if any(field in manifest for field in ("architecture", "target_platform", "dtt")):
        raise LifecycleError("candidate retains an ambiguous legacy single-platform declaration")
    paths = validate_manifest_entries(bundle_root, manifest)
    required = {
        "VERSION", "SOP-GDC-001", "bin/SOP-GDC-001", f"engine/SOP_GDC_001_v{expected_version}.py",
        "engine/python/platform_runtime.py", "engine/python/doctor.py", "engine/python/maintenance.py",
        "engine/dtt/wsl2-x86_64/gdc-client", "engine/dtt/macos-arm64/gdc-client",
        "engine/resources/gencode_v36_gene_table.tsv",
        "engine/resources/gencode_v36_provenance.json", "lifecycle/sop_gdc_lifecycle.py",
        "config/product_dependencies.tsv",
    }
    if not required.issubset(paths):
        raise LifecycleError(f"candidate payload is incomplete: {sorted(required - paths)}")
    validate_internal_checksums(bundle_root, paths)
    if (bundle_root / "VERSION").read_text(encoding="utf-8") != expected_version + "\n":
        raise LifecycleError("candidate VERSION is wrong")
    runtime = runtime_factory()
    try:
        validate_platform_records(runtime, manifest.get("supported_platforms"))
        selected_platform = runtime.resolve_platform()
    except runtime.PlatformError as exc:
        raise LifecycleError(str(exc)) from exc
    for key, record in manifest["supported_platforms"].items():
        dtt_path = bundle_root / "engine" / Path(*PurePosixPath(record["dtt_relative_path"]).parts)
        validate_dtt_payload(dtt_path, key, execute_version=(key == selected_platform))
    resources = manifest.get("gencode")
    if not isinstance(resources, Mapping):
        raise LifecycleError("candidate GENCODE identity is missing")
    table = bundle_root / "engine" / "resources" / "gencode_v36_gene_table.tsv"
    provenance = bundle_root / "engine" / "resources" / "gencode_v36_provenance.json"
    if sha256_file(table) != GENCODE_TABLE_SHA256 or sha256_file(provenance) != GENCODE_PROVENANCE_SHA256:
        raise LifecycleError("candidate GENCODE identity is wrong")
    if resources.get("table_sha256") != GENCODE_TABLE_SHA256 or resources.get("provenance_sha256") != GENCODE_PROVENANCE_SHA256:
        raise LifecycleError("candidate GENCODE manifest identity is wrong")
    for legal in ("licenses/dtt/LICENSE", "licenses/dtt/NOTICE.txt", "licenses/dtt/THIRD_PARTY_NOTICES.txt"):
        if legal not in paths:
            raise LifecycleError(f"required legal payload is missing: {legal}")
    return manifest


def validate_bundle(bundle_root: Path) -> dict[str, Any]:
    """Validate a bundle-root candidate written by this module's own version.

    This route executes the candidate's own lifecycle module, so its sibling
    platform runtime is the trusted runtime for interpreting the declaration;
    it is loaded only after the payload integrity checks above.
    """
    return validate_bundle_declaration(bundle_root, expected_root=ARCHIVE_ROOT, expected_version=VERSION, runtime_factory=lambda: bundle_runtime(bundle_root))


def json_bytes(value: Mapping[str, Any]) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def copy_atomic(source: Path, destination: Path, *, mode: int | None = None) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f".{destination.name}.stage-{os.getpid()}")
    try:
        shutil.copyfile(source, temporary)
        os.chmod(temporary, source.stat().st_mode if mode is None else mode)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def write_atomic(destination: Path, content: bytes, mode: int = 0o644) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(f".{destination.name}.stage-{os.getpid()}")
    try:
        temporary.write_bytes(content)
        os.chmod(temporary, mode)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def manifest_file_entry(path: Path, relative: str, role: str, *, null_hash: bool = False) -> dict[str, Any]:
    return {"path": relative, "sha256": None if null_hash else sha256_file(path), "mode": mode_string(path), "role": role}


def validate_installed_manifest(home: Path, manifest_path: Path | None = None) -> dict[str, Any]:
    manifest_file = manifest_path or owned_path(home, INSTALL_MANIFEST)
    if not regular_file(manifest_file):
        raise LifecycleError("installed manifest is not a regular file")
    manifest = read_json(manifest_file)
    if manifest.get("manifest_format_version") not in {1, 2} or manifest.get("product_id") != PRODUCT:
        raise LifecycleError("installed manifest identity is invalid")
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise LifecycleError("installed manifest has no file inventory")
    seen: set[str] = set()
    for entry in files:
        if not isinstance(entry, Mapping):
            raise LifecycleError("installed manifest has an invalid file entry")
        relative = safe_relative(entry.get("path"))
        if relative in seen:
            raise LifecycleError(f"installed manifest has a duplicate path: {relative}")
        seen.add(relative)
        target = owned_path(home, relative)
        if not regular_file(target):
            raise LifecycleError(f"installed owned file is missing: {relative}")
        if entry.get("mode") not in {"0644", "0755"} or mode_string(target) != entry["mode"]:
            raise LifecycleError(f"installed owned mode changed: {relative}")
        if relative != INSTALL_MANIFEST:
            expected = entry.get("sha256")
            if not isinstance(expected, str) or sha256_file(target) != expected:
                raise LifecycleError(f"installed owned file changed: {relative}")
        elif entry.get("sha256") is not None:
            raise LifecycleError("installed manifest must not contain a self-checksum")
    if manifest.get("stable_command") != STABLE_COMMAND or manifest.get("product_root") != PRODUCT_ROOT:
        raise LifecycleError("installed path identity is invalid")
    if not isinstance(manifest.get("active_release"), str) or not manifest["active_release"]:
        raise LifecycleError("installed active release identity is missing")
    if manifest.get("manifest_format_version") == 2:
        previous = manifest.get("previous_releases")
        if not isinstance(previous, list) or any(not isinstance(value, str) or not value for value in previous) or len(previous) != len(set(previous)) or manifest["active_release"] in previous:
            raise LifecycleError("installed previous-release identity is invalid")
    return manifest


def installed_status(home: Path) -> tuple[str, dict[str, Any] | None]:
    manifest_path = owned_path(home, INSTALL_MANIFEST)
    product = owned_path(home, PRODUCT_ROOT)
    command = owned_path(home, STABLE_COMMAND)
    if lexical_exists(manifest_path):
        return "MANIFEST", validate_installed_manifest(home)
    if not lexical_exists(product) and not lexical_exists(command):
        return "NONE", None
    return "UNKNOWN", None


def load_legacy_inventory(bundle_root: Path) -> dict[str, Any]:
    inventory = read_json(bundle_root / "lifecycle" / "legacy_v0.1.0_inventory.json")
    if inventory.get("product") != PRODUCT or inventory.get("version") != "0.1.0":
        raise LifecycleError("legacy inventory identity is invalid")
    if not isinstance(inventory.get("owned_files"), list) or len(inventory["owned_files"]) != 2:
        raise LifecycleError("legacy inventory is incomplete")
    return inventory


def validate_legacy(home: Path, bundle_root: Path) -> dict[str, Any]:
    inventory = load_legacy_inventory(bundle_root)
    expected: set[str] = set()
    for entry in inventory["owned_files"]:
        if not isinstance(entry, Mapping):
            raise LifecycleError("legacy inventory has an invalid entry")
        relative = safe_relative(entry.get("path"))
        expected.add(relative)
        path = owned_path(home, relative)
        if not regular_file(path) or mode_string(path) != entry.get("mode") or sha256_file(path) != entry.get("sha256"):
            raise LifecycleError(f"known v0.1.0 program asset is missing or modified: {relative}")
    actual = set()
    legacy_root = owned_path(home, PRODUCT_ROOT)
    if lexical_exists(legacy_root):
        actual = {(Path(PRODUCT_ROOT) / relative).as_posix() for relative in all_regular_files(legacy_root)}
    if actual != expected - {STABLE_COMMAND}:
        raise LifecycleError("v0.1.0 installation contains unknown or missing program assets")
    return inventory


def candidate_files(bundle_root: Path, manifest: Mapping[str, Any], version: str = VERSION) -> list[tuple[str, str]]:
    paths = {safe_relative(entry["path"]) for entry in manifest["files"] if isinstance(entry, Mapping)}
    mappings: list[tuple[str, str]] = []
    for source in sorted(paths, key=lambda value: value.encode("utf-8")):
        if source in {"SOP-GDC-001", "README.md", "VERSION", "lifecycle/legacy_v0.1.0_inventory.json"}:
            continue
        if source == "bin/SOP-GDC-001":
            mappings.append((source, STABLE_COMMAND))
            mappings.append((source, f"{PRODUCT_ROOT}/releases/{version}/launcher/SOP-GDC-001"))
            continue
        elif source == "lifecycle/sop_gdc_lifecycle.py":
            target = f"{PRODUCT_ROOT}/lifecycle/sop_gdc_lifecycle.py"
        elif source.startswith("engine/"):
            target = f"{PRODUCT_ROOT}/releases/{version}/{source[len('engine/') :]}"
        elif source.startswith("licenses/") or source.startswith("config/") or source in {"RELEASE_MANIFEST.json", "SHA256SUMS"}:
            target = f"{PRODUCT_ROOT}/releases/{version}/{source}"
        else:
            raise LifecycleError(f"unsupported bundle payload: {source}")
        mappings.append((source, target))
    return mappings


def build_candidate_manifest(stage: Path, bundle_root: Path, manifest: Mapping[str, Any], version: str = VERSION) -> dict[str, Any]:
    entries = []
    for source, target in candidate_files(bundle_root, manifest, version):
        entries.append(manifest_file_entry(stage / target, target, "stable_launcher" if target == STABLE_COMMAND else "release_payload"))
    entries.append({"path": INSTALL_MANIFEST, "sha256": None, "mode": "0644", "role": "install_manifest"})
    entries.sort(key=lambda entry: entry["path"].encode("utf-8"))
    return {
        "manifest_format_version": 2, "product_id": PRODUCT, "sop_version": version,
        "active_release": version, "product_root": PRODUCT_ROOT, "stable_command": STABLE_COMMAND,
        "previous_releases": [],
        "files": entries,
    }


def stage_candidate(home: Path, bundle_root: Path, bundle_manifest: Mapping[str, Any], version: str = VERSION) -> tuple[Path, dict[str, Any]]:
    parent = home / ".local" / "share"
    parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".SOP-GDC-001-stage-", dir=parent))
    try:
        for source, target in candidate_files(bundle_root, bundle_manifest, version):
            source_path = under(bundle_root, source)
            target_path = stage / target
            copy_atomic(source_path, target_path, mode=stat.S_IMODE(source_path.stat().st_mode))
        install_manifest = build_candidate_manifest(stage, bundle_root, bundle_manifest, version)
        write_atomic(stage / INSTALL_MANIFEST, json_bytes(install_manifest))
        validate_installed_manifest(stage)
        return stage, install_manifest
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def record_backup(home: Path, relative: str, backup_dir: Path, label: str) -> Path | None:
    path = owned_path(home, relative)
    if not lexical_exists(path):
        return None
    if not regular_file(path):
        raise LifecycleError(f"existing lifecycle path is not a regular file: {relative}")
    backup = backup_dir / label
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, backup)
    os.chmod(backup, stat.S_IMODE(path.lstat().st_mode))
    return backup


def restore_backup(home: Path, relative: str, backup: Path | None) -> None:
    path = owned_path(home, relative)
    if backup is None:
        if lexical_exists(path):
            if not regular_file(path):
                raise LifecycleError(f"rollback path is not a regular file: {relative}")
            path.unlink()
    else:
        if lexical_exists(path) and not regular_file(path):
            raise LifecycleError(f"rollback path is not a regular file: {relative}")
        copy_atomic(backup, path, mode=stat.S_IMODE(backup.lstat().st_mode))


def normalize_owned_entries(entries: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise LifecycleError("owned manifest has an invalid file entry")
        relative = safe_relative(entry.get("path"))
        if relative in seen:
            raise LifecycleError(f"owned manifest has a duplicate path: {relative}")
        seen.add(relative)
        normalized.append(dict(entry))
    return normalized


def check_owned_entry(home: Path, entry: Mapping[str, Any], *, manifest_identity: Mapping[str, Any] | None = None) -> None:
    relative = safe_relative(entry.get("path"))
    target = owned_path(home, relative)
    if not regular_file(target):
        raise LifecycleError(f"owned path is not a regular file: {relative}")
    expected_mode = entry.get("mode")
    if expected_mode not in {"0644", "0755"} or mode_string(target) != expected_mode:
        raise LifecycleError(f"owned mode changed: {relative}")
    expected_hash = entry.get("sha256")
    if expected_hash is None:
        if relative != INSTALL_MANIFEST:
            raise LifecycleError(f"owned hash is missing: {relative}")
        if manifest_identity is not None and read_json(target) != dict(manifest_identity):
            raise LifecycleError("installed manifest identity changed")
    elif not isinstance(expected_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_hash):
        raise LifecycleError(f"owned hash is invalid: {relative}")
    elif sha256_file(target) != expected_hash:
        raise LifecycleError(f"owned file changed: {relative}")


def preflight_owned_entries(
    home: Path,
    entries: Iterable[Mapping[str, Any]],
    *,
    keep: set[str] | None = None,
    manifest_identity: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    normalized = normalize_owned_entries(entries)
    kept = keep or set()
    if manifest_identity is not None:
        current = validate_installed_manifest(home)
        if current != dict(manifest_identity):
            raise LifecycleError("installed manifest identity changed")
    selected = [entry for entry in normalized if safe_relative(entry["path"]) not in kept]
    for entry in selected:
        check_owned_entry(home, entry, manifest_identity=manifest_identity)
    return selected


def unlink_owned_file(home: Path, relative: str) -> None:
    target = owned_path(home, relative)
    if not regular_file(target):
        raise LifecycleError(f"owned path is not a regular file: {relative}")
    target.unlink()


def remove_owned_files(
    home: Path,
    entries: Iterable[Mapping[str, Any]],
    *,
    keep: set[str] | None = None,
    manifest_identity: Mapping[str, Any] | None = None,
) -> None:
    selected = preflight_owned_entries(home, entries, keep=keep, manifest_identity=manifest_identity)
    selected.sort(key=lambda entry: (safe_relative(entry["path"]).count("/"), safe_relative(entry["path"])), reverse=True)
    for entry in selected:
        relative = safe_relative(entry["path"])
        check_owned_entry(home, entry, manifest_identity=manifest_identity)
        unlink_owned_file(home, relative)


def remove_empty_product_dirs(home: Path, entries: Iterable[Mapping[str, Any]]) -> None:
    product = PurePosixPath(PRODUCT_ROOT)
    allowed: set[str] = set()
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, Mapping):
            raise LifecycleError("owned manifest has an invalid file entry")
        relative = safe_relative(entry.get("path"))
        if relative in seen:
            continue
        seen.add(relative)
        path = PurePosixPath(relative)
        for parent in path.parents:
            if parent == product or product in parent.parents:
                allowed.add(parent.as_posix())
    for relative in sorted(allowed, key=lambda value: (value.count("/"), value), reverse=True):
        path = owned_path(home, relative)
        try:
            path_stat = path.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(path_stat.st_mode) or not stat.S_ISDIR(path_stat.st_mode):
            raise LifecycleError(f"owned parent is not a real directory: {relative}")
        try:
            path.rmdir()
        except OSError:
            pass


def validate_active_release(home: Path, manifest: Mapping[str, Any]) -> None:
    installed = validate_installed_manifest(home)
    if installed != dict(manifest):
        raise LifecycleError("installed manifest identity is not active")
    active_version = str(manifest.get("active_release"))
    release = owned_path(home, f"{PRODUCT_ROOT}/releases/{active_version}")
    try:
        release_stat = release.lstat()
    except FileNotFoundError as exc:
        raise LifecycleError("active release directory is missing") from exc
    if stat.S_ISLNK(release_stat.st_mode) or not stat.S_ISDIR(release_stat.st_mode):
        raise LifecycleError("active release directory is not a real directory")
    core = owned_path(home, f"{PRODUCT_ROOT}/releases/{active_version}/SOP_GDC_001_v{active_version}.py")
    table = owned_path(home, f"{PRODUCT_ROOT}/releases/{active_version}/resources/gencode_v36_gene_table.tsv")
    provenance = owned_path(home, f"{PRODUCT_ROOT}/releases/{active_version}/resources/gencode_v36_provenance.json")
    runtime_path = owned_path(home, f"{PRODUCT_ROOT}/releases/{active_version}/python/platform_runtime.py")
    if not all(regular_file(path) for path in (core, runtime_path, table, provenance)):
        raise LifecycleError("active release payload is incomplete")
    runtime = load_runtime(runtime_path)
    selected_platform = check_python(runtime)
    release_manifest = read_json(release / "RELEASE_MANIFEST.json")
    try:
        validate_platform_records(runtime, release_manifest.get("supported_platforms"))
        for key, record in release_manifest["supported_platforms"].items():
            dtt = release.joinpath(*PurePosixPath(record["dtt_relative_path"]).parts)
            validate_dtt_payload(dtt, key, execute_version=(key == selected_platform))
    except runtime.PlatformError as exc:
        raise LifecycleError(str(exc)) from exc
    if sha256_file(table) != GENCODE_TABLE_SHA256 or sha256_file(provenance) != GENCODE_PROVENANCE_SHA256:
        raise LifecycleError("installed GENCODE validation failed")
    try:
        validation_environment = os.environ.copy()
        validation_environment["HOME"] = str(home.resolve())
        result = subprocess.run(
            [sys.executable, "-B", str(core), "--version"], check=False,
            capture_output=True, text=True, timeout=30, cwd=str(home), env=validation_environment,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise LifecycleError(f"installed core validation failed: {exc}") from exc
    if result.returncode != 0 or result.stdout.strip() != f"{PRODUCT} {active_version}":
        raise LifecycleError("installed core version validation failed")
    result = subprocess.run(
        [sys.executable, "-B", str(core), "--help"], check=False,
        capture_output=True, text=True, timeout=30, cwd=str(home), env=validation_environment,
    )
    if result.returncode != 0 or "--doctor" not in result.stdout or "--maintain" not in result.stdout:
        raise LifecycleError("installed core management help validation failed")


def publish_candidate(home: Path, stage: Path, new_manifest: Mapping[str, Any], old_manifest: Mapping[str, Any] | None, *, legacy_inventory: Mapping[str, Any] | None = None) -> None:
    target_version = str(new_manifest.get("active_release"))
    backup_dir = stage / ".controls-backup"
    controls = [STABLE_COMMAND, f"{PRODUCT_ROOT}/lifecycle/sop_gdc_lifecycle.py", INSTALL_MANIFEST]
    if old_manifest is not None:
        preflight_owned_entries(home, old_manifest["files"], manifest_identity=old_manifest)
    elif legacy_inventory is not None:
        preflight_owned_entries(home, legacy_inventory["owned_files"])
    backups = {relative: record_backup(home, relative, backup_dir, str(index)) for index, relative in enumerate(controls)}
    candidate_paths = {safe_relative(entry["path"]) for entry in new_manifest["files"] if isinstance(entry, Mapping)}
    retained_old_paths = {
        safe_relative(entry["path"]) for entry in (old_manifest.get("files", []) if old_manifest is not None else [])
        if isinstance(entry, Mapping) and str(entry.get("path", "")).startswith(f"{PRODUCT_ROOT}/releases/")
    }
    for retained_version in new_manifest.get("previous_releases", []):
        retained_old_paths.add(f"{PRODUCT_ROOT}/releases/{retained_version}/launcher/SOP-GDC-001")
    cleanup_entries: list[Mapping[str, Any]] = list(new_manifest["files"])
    if old_manifest is not None:
        cleanup_entries.extend(old_manifest["files"])
    if legacy_inventory is not None:
        cleanup_entries.extend(legacy_inventory["owned_files"])
    created: list[str] = []
    release_prefix = f"{PRODUCT_ROOT}/releases/{target_version}/"
    staged_release = stage / PRODUCT_ROOT / "releases" / target_version
    release_parent = owned_path(home, f"{PRODUCT_ROOT}/releases")
    release_destination = owned_path(home, f"{PRODUCT_ROOT}/releases/{target_version}")
    release_identity = None
    controls_changed = False
    try:
        if lexical_exists(release_destination):
            raise LifecycleError(f"candidate path collides with existing content: {PRODUCT_ROOT}/releases/{target_version}")
        if not staged_release.is_dir() or staged_release.is_symlink():
            raise LifecycleError("transaction staging release is incomplete")
        release_parent.mkdir(parents=True, exist_ok=True)
        release_identity = staged_release.stat()
        os.rename(staged_release, release_destination)
        for entry in new_manifest["files"]:
            relative = safe_relative(entry["path"])
            if relative == INSTALL_MANIFEST or relative == STABLE_COMMAND or relative == f"{PRODUCT_ROOT}/lifecycle/sop_gdc_lifecycle.py":
                continue
            if relative in retained_old_paths:
                continue
            if relative.startswith(release_prefix):
                continue
            destination = owned_path(home, relative)
            if lexical_exists(destination):
                raise LifecycleError(f"candidate path collides with existing content: {relative}")
            source = under(stage, relative)
            copy_atomic(source, destination, mode=stat.S_IMODE(source.lstat().st_mode))
            created.append(relative)
        controls_changed = True
        for relative in (f"{PRODUCT_ROOT}/lifecycle/sop_gdc_lifecycle.py", STABLE_COMMAND):
            source = under(stage, relative)
            destination = owned_path(home, relative)
            if lexical_exists(destination) and not regular_file(destination):
                raise LifecycleError(f"owned path is not a regular file: {relative}")
            copy_atomic(source, destination, mode=stat.S_IMODE(source.lstat().st_mode))
        write_atomic(owned_path(home, INSTALL_MANIFEST), json_bytes(new_manifest))
        validate_active_release(home, new_manifest)
    except BaseException:
        if controls_changed:
            for relative in controls:
                restore_backup(home, relative, backups[relative])
        for relative in reversed(created):
            unlink_owned_file(home, relative)
        if (release_identity is not None and lexical_exists(release_destination)
                and os.path.samestat(release_identity, release_destination.lstat())):
            shutil.rmtree(release_destination, ignore_errors=True)
        remove_empty_product_dirs(home, cleanup_entries)
        raise
    else:
        # The switch is verified. Retiring superseded files cannot safely be rolled back halfway.
        if old_manifest is not None:
            remove_owned_files(home, old_manifest["files"], keep=candidate_paths)
        elif legacy_inventory is not None:
            remove_owned_files(home, legacy_inventory["owned_files"], keep=candidate_paths)
        remove_empty_product_dirs(home, cleanup_entries)
    finally:
        shutil.rmtree(backup_dir, ignore_errors=True)


def fresh_install(home: Path, bundle_root: Path, bundle_manifest: Mapping[str, Any]) -> int:
    state, current = installed_status(home)
    if state == "MANIFEST":
        if current and current.get("sop_version") == VERSION and current.get("active_release") == VERSION:
            validate_active_release(home, current)
            raise LifecycleError(f"no-clobber: {PRODUCT} {VERSION} is already installed")
        raise LifecycleError("an existing manifest-owned installation must be upgraded")
    if state == "UNKNOWN":
        if validate_legacy_candidate(home, bundle_root):
            raise LifecycleError("existing production v0.1.0 installation found; run ./SOP-GDC-001 --upgrade")
        raise LifecycleError("unknown or conflicting installation content was preserved")
    stage, new_manifest = stage_candidate(home, bundle_root, bundle_manifest)
    try:
        publish_candidate(home, stage, new_manifest, None)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print(f"Installed: {PRODUCT} {VERSION}")
    print(f"Command: {home / STABLE_COMMAND}")
    return 0


def validate_legacy_candidate(home: Path, bundle_root: Path) -> bool:
    try:
        validate_legacy(home, bundle_root)
        return True
    except LifecycleError:
        return False


def candidate_matches_active_release(home: Path, bundle_root: Path, bundle_manifest: Mapping[str, Any], current: Mapping[str, Any], version: str) -> bool:
    """Compare a same-version candidate with the active release identity.

    The comparison reuses the product's existing bundle-to-install path mapping
    and ownership records. Retained predecessor releases are outside the active
    release identity; the install manifest itself is generated, not payload.
    """
    mappings = candidate_files(bundle_root, bundle_manifest, version)
    candidate_targets = {safe_relative(target) for _, target in mappings}
    release_prefix = f"{PRODUCT_ROOT}/releases/{version}/"
    active_paths: set[str] = set()
    for entry in current.get("files", []):
        if not isinstance(entry, Mapping):
            return False
        path = safe_relative(entry.get("path"))
        if path == INSTALL_MANIFEST:
            continue
        if path.startswith(f"{PRODUCT_ROOT}/releases/") and not path.startswith(release_prefix):
            continue
        active_paths.add(path)
    if candidate_targets != active_paths:
        return False
    for source, target in mappings:
        installed = owned_path(home, target)
        payload = under(bundle_root, source)
        if not regular_file(installed) or mode_string(installed) != mode_string(payload):
            return False
        if sha256_file(installed) != sha256_file(payload):
            return False
    return True


def parse_version(value: Any) -> tuple[int, ...]:
    if not isinstance(value, str) or not re.fullmatch(r"\d+(?:\.\d+)+", value):
        raise LifecycleError("installed version is malformed")
    return tuple(int(part) for part in value.split("."))


def retain_previous_release(home: Path, current: Mapping[str, Any], new_manifest: dict[str, Any]) -> None:
    old_version = str(current.get("active_release", ""))
    # This module may retain its own version as the predecessor when a newer
    # archive is installed; historic manifest-owned releases keep their
    # explicit support set.
    if old_version != VERSION and old_version not in SUPPORTED_MANIFEST_PREDECESSORS:
        raise LifecycleError("installed predecessor cannot be retained for rollback")
    prefix = f"{PRODUCT_ROOT}/releases/{old_version}/"
    retained = [dict(entry) for entry in current.get("files", []) if isinstance(entry, Mapping) and str(entry.get("path", "")).startswith(prefix)]
    if not retained:
        raise LifecycleError("installed predecessor has no complete release inventory")
    paths = {str(entry.get("path")) for entry in new_manifest["files"]}
    for entry in retained:
        if entry["path"] not in paths:
            new_manifest["files"].append(entry)
    new_manifest["files"].sort(key=lambda entry: entry["path"].encode("utf-8"))
    new_manifest["previous_releases"] = [old_version]


def upgrade(home: Path, bundle_root: Path, bundle_manifest: Mapping[str, Any], candidate_version: str = VERSION) -> int:
    state, current = installed_status(home)
    if state == "MANIFEST":
        assert current is not None
        # The active release is the lifecycle state that determines whether
        # this candidate is a same-version refusal or a supported
        # reactivation.  candidate_version is supplied by the archive route
        # after it validates a newer candidate declaration.
        installed_version = str(current.get("active_release"))
        if installed_version == candidate_version:
            raise LifecycleError(f"same-version upgrade is refused; {PRODUCT} {candidate_version} is already active")
        candidate_order = parse_version(candidate_version)
        installed_order = parse_version(installed_version)
        if candidate_order < installed_order:
            raise LifecycleError(f"candidate {candidate_version} is older than the active release {installed_version}; a downgrade is not an ordinary upgrade")
        if installed_version != VERSION and installed_version not in SUPPORTED_MANIFEST_PREDECESSORS:
            raise LifecycleError("unsupported installed version is refused")
        if candidate_version in current.get("previous_releases", []):
            stage, new_manifest = stage_candidate(home, bundle_root, bundle_manifest, candidate_version)
            try:
                # Rollback retains the exact candidate release for a safe,
                # no-copy reactivation. Confirm that retained bytes still
                # match the supplied candidate before changing only the
                # manifest-owned active-release state.
                preflight_owned_entries(home, current["files"], manifest_identity=current)
                current_entries = {safe_relative(entry["path"]): entry for entry in current["files"]}
                for entry in new_manifest["files"]:
                    relative = safe_relative(entry["path"])
                    if relative == INSTALL_MANIFEST:
                        continue
                    retained = current_entries.get(relative)
                    if retained is None or retained.get("mode") != entry.get("mode") or retained.get("sha256") != entry.get("sha256"):
                        raise LifecycleError("retained candidate release does not match the supplied bundle")
                    check_owned_entry(home, retained)
                    staged = under(stage, relative)
                    if mode_string(staged) != entry.get("mode") or sha256_file(staged) != entry.get("sha256"):
                        raise LifecycleError("staged candidate identity is inconsistent")
                old_bytes = owned_path(home, INSTALL_MANIFEST).read_bytes()
                updated = dict(current)
                updated["active_release"] = candidate_version
                updated["previous_releases"] = [installed_version]
                try:
                    write_atomic(owned_path(home, INSTALL_MANIFEST), json_bytes(updated))
                    validate_active_release(home, updated)
                except BaseException:
                    write_atomic(owned_path(home, INSTALL_MANIFEST), old_bytes)
                    raise
            finally:
                shutil.rmtree(stage, ignore_errors=True)
            print(f"Reactivated: {PRODUCT} {installed_version} -> {candidate_version}")
            return 0
        stage, new_manifest = stage_candidate(home, bundle_root, bundle_manifest, candidate_version)
        try:
            retain_previous_release(home, current, new_manifest)
            publish_candidate(home, stage, new_manifest, current)
        finally:
            shutil.rmtree(stage, ignore_errors=True)
        print(f"Upgraded: {PRODUCT} {installed_version} -> {candidate_version}")
        return 0
    if state == "UNKNOWN":
        try:
            inventory = validate_legacy(home, bundle_root)
        except LifecycleError as exc:
            raise LifecycleError(f"unknown or modified installation; no upgrade performed ({exc})") from exc
        stage, new_manifest = stage_candidate(home, bundle_root, bundle_manifest, candidate_version)
        try:
            publish_candidate(home, stage, new_manifest, None, legacy_inventory=inventory)
        finally:
            shutil.rmtree(stage, ignore_errors=True)
        print(f"Upgraded exact production v0.1.0 to: {PRODUCT} {candidate_version}")
        return 0
    raise LifecycleError("no supported installed release found; run ./SOP-GDC-001 --install")


def status(home: Path) -> int:
    state, manifest = installed_status(home)
    if state == "NONE":
        print(f"{PRODUCT} is not installed.")
        return 0
    if state != "MANIFEST" or manifest is None:
        raise LifecycleError("installed state is unknown or damaged")
    active = str(manifest["active_release"])
    available = [active] + [str(value) for value in manifest.get("previous_releases", []) if str(value) != active]
    runtime = installed_runtime(home, VERSION)
    platform_key = check_python(runtime)
    if active == VERSION:
        validate_active_release(home, manifest)
        health = "HEALTHY"
    else:
        release = owned_path(home, f"{PRODUCT_ROOT}/releases/{active}")
        core = owned_path(home, f"{PRODUCT_ROOT}/releases/{active}/SOP_GDC_001_v{active}.py")
        if not release.is_dir() or release.is_symlink() or not regular_file(core):
            raise LifecycleError("active rollback release is incomplete")
        health = "LEGACY_ACTIVE_PLATFORM_SUPPORT_NOT_ASSERTED"
    print(f"Product: {PRODUCT}")
    print(f"Active release: {active}")
    print(f"Available releases: {', '.join(available)}")
    print(f"Platform: {platform_key}")
    print(f"State: {health}")
    return 0


def rollback(home: Path) -> int:
    state, manifest = installed_status(home)
    if state != "MANIFEST" or manifest is None:
        raise LifecycleError("rollback requires a complete manifest-owned installation")
    previous = manifest.get("previous_releases")
    if not isinstance(previous, list) or len(previous) != 1 or not isinstance(previous[0], str):
        raise LifecycleError("rollback requires exactly one verified previous release")
    target = previous[0]
    release = owned_path(home, f"{PRODUCT_ROOT}/releases/{target}")
    core = owned_path(home, f"{PRODUCT_ROOT}/releases/{target}/SOP_GDC_001_v{target}.py")
    if not release.is_dir() or release.is_symlink() or not regular_file(core):
        raise LifecycleError("rollback target is incomplete or unsafe")
    old_bytes = owned_path(home, INSTALL_MANIFEST).read_bytes()
    old_active = str(manifest["active_release"])
    updated = dict(manifest)
    updated["active_release"] = target
    updated["previous_releases"] = [old_active]
    try:
        write_atomic(owned_path(home, INSTALL_MANIFEST), json_bytes(updated))
        validate_installed_manifest(home)
    except BaseException:
        write_atomic(owned_path(home, INSTALL_MANIFEST), old_bytes)
        raise
    print(f"Rolled back: {PRODUCT} {old_active} -> {target}")
    return 0


def uninstall(home: Path, input_fn: Any = input) -> int:
    state, manifest = installed_status(home)
    if state == "NONE":
        print(f"{PRODUCT} is not installed.")
        return 0
    if state != "MANIFEST" or manifest is None:
        raise LifecycleError("installed manifest is missing or malformed; nothing was removed")
    if manifest.get("active_release") == VERSION:
        validate_active_release(home, manifest)
    print(f"Uninstall {PRODUCT} {manifest.get('sop_version')} from {home / PRODUCT_ROOT}")
    print("Product-owned program files are removed; user project data, reports, archives, and unrelated content are preserved.")
    while True:
        print("Continue uninstall? [Y/N]")
        try:
            answer = str(input_fn()).strip().lower()
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer in {"y", "yes"}:
            break
        if answer in {"n", "no", ""}:
            print("Uninstall cancelled; no files were changed.")
            return 0
        print("Enter Y or Yes to uninstall, or N or No to cancel.")
    remove_owned_files(home, manifest["files"], manifest_identity=manifest)
    remove_empty_product_dirs(home, manifest["files"])
    print(f"Uninstalled: {PRODUCT}")
    return 0


def find_home_archive(home: Path) -> Path:
    """Return the single released candidate archive kept directly in Home."""
    candidates = [
        path for path in sorted(home.glob(f"{PRODUCT}-v*.tar.gz"), key=lambda value: value.name)
        if regular_file(path)
    ]
    if not candidates:
        raise LifecycleError(f"no {PRODUCT}-v*.tar.gz archive was found in Home; place one release archive and its .sha256 there, or use --from <archive.tar.gz>")
    if len(candidates) > 1:
        raise LifecycleError(f"multiple candidate archives exist in Home ({', '.join(path.name for path in candidates)}); select one with --from <archive.tar.gz>")
    return candidates[0]


def upgrade_from_archive(home: Path, archive_value: str | None = None) -> int:
    """Upgrade from one released archive kept in Home or selected with --from.

    The candidate is read, sidecar-verified, and namespace-validated on one
    open archive object; its declaration is interpreted with the installed
    release's trusted platform logic and its Python is never imported.  A
    same-version candidate is accepted only when its content identity matches
    the active release; ordinary archive upgrades require a strictly newer
    version and never downgrade (use rollback for a retained predecessor).
    """
    state, current = installed_status(home)
    if state == "NONE":
        raise LifecycleError(f"no installed {PRODUCT} release was found; run ./SOP-GDC-001 --install from the extracted bundle first")
    if state != "MANIFEST" or current is None:
        raise LifecycleError("archive upgrade requires an installed manifest-owned release; use ./SOP-GDC-001 --upgrade from the extracted bundle for a legacy layout")
    active_version = str(current.get("active_release"))
    runtime = installed_runtime(home, active_version)
    if archive_value is None:
        archive = find_home_archive(home)
    else:
        candidate = Path(archive_value)
        archive = candidate if candidate.is_absolute() else home / candidate
        if not regular_file(archive):
            raise LifecycleError(f"selected archive is not a regular file: {archive_value}")
    if not archive.name.endswith(".tar.gz"):
        raise LifecycleError("candidate archive name must end in .tar.gz")
    expected_root = archive.name[: -len(".tar.gz")]
    match = re.fullmatch(rf"{re.escape(PRODUCT)}-v(\d+(?:\.\d+)+)", expected_root)
    if not match:
        raise LifecycleError("candidate archive name does not identify a valid product version")
    candidate_version = match.group(1)
    if parse_version(candidate_version) < parse_version(active_version):
        raise LifecycleError(f"candidate {candidate_version} is older than the active release {active_version}; use the installed --rollback to return to the retained predecessor when that is intended")
    share_parent = home / ".local" / "share"
    share_parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=f".{PRODUCT}-upgrade-", dir=share_parent))
    handle = None
    bundle = None
    try:
        handle, bundle, members = open_candidate_archive(archive, expected_root)
        bundle_root = extract_verified_archive(bundle, members, work, expected_root)
        bundle_manifest = validate_bundle_declaration(
            bundle_root, expected_root=expected_root, expected_version=candidate_version,
            runtime_factory=lambda: runtime,
        )
        current_state, current = installed_status(home)
        if current_state != "MANIFEST" or current is None or current.get("active_release") != active_version:
            raise LifecycleError("installed release identity changed during archive validation")
        if candidate_version == active_version:
            if not candidate_matches_active_release(home, bundle_root, bundle_manifest, current, candidate_version):
                raise LifecycleError(f"same-version candidate identity does not match the active {PRODUCT} {candidate_version} release; refusing to replace it")
            validate_active_release(home, current)
            print(f"ALREADY_CURRENT: {PRODUCT} {candidate_version} is already the active release; no files were changed.")
            return 0
        return upgrade(home, bundle_root, bundle_manifest, candidate_version)
    finally:
        if bundle is not None:
            bundle.close()
        if handle is not None:
            handle.close()
        shutil.rmtree(work, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        if args[:1] in (["install"], ["--install"]):
            if len(args) != 3 or args[1] != "--bundle-root":
                raise LifecycleError("lifecycle invocation is invalid")
            bundle_root = Path(args[2]).resolve()
            bundle_manifest = validate_bundle(bundle_root)
            return fresh_install(Path.home().resolve(), bundle_root, bundle_manifest)
        if args[:1] in (["upgrade"], ["--upgrade"]):
            if len(args) >= 2 and args[1] == "--bundle-root":
                if len(args) != 3:
                    raise LifecycleError("lifecycle invocation is invalid")
                bundle_root = Path(args[2]).resolve()
                bundle_manifest = validate_bundle(bundle_root)
                return upgrade(Path.home().resolve(), bundle_root, bundle_manifest)
            if len(args) >= 2 and args[1] == "--product-root":
                if safe_relative(args[2]) != PRODUCT_ROOT or len(args) not in {3, 5}:
                    raise LifecycleError("lifecycle invocation is invalid")
                archive_value = None
                if len(args) == 5:
                    if args[3] != "--from":
                        raise LifecycleError("lifecycle invocation is invalid")
                    archive_value = args[4]
                return upgrade_from_archive(Path.home().resolve(), archive_value)
            raise LifecycleError("lifecycle invocation is invalid")
        if args[:1] in (["status"], ["rollback"], ["uninstall"]):
            if len(args) != 3 or args[1] != "--product-root":
                raise LifecycleError("lifecycle invocation is invalid")
            home = Path.home().resolve()
            if safe_relative(args[2]) != PRODUCT_ROOT:
                raise LifecycleError("installed product root is invalid")
            action = {"status": status, "rollback": rollback, "uninstall": uninstall}[args[0]]
            return action(home)
        raise LifecycleError("lifecycle invocation is invalid")
    except LifecycleError as exc:
        print(f"LIFECYCLE_ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
