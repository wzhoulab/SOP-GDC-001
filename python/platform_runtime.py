#!/usr/bin/env python3
"""Central runtime and DTT dispatcher for SOP-GDC-001 v1.2.2."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
from typing import Any, Mapping


MIN_PYTHON = (3, 11)
PLATFORM_SPECS: dict[str, dict[str, str]] = {
    "wsl2-x86_64": {
        "os": "Linux",
        "architecture": "x86_64",
        "environment_restriction": "WSL2 evidence required; generic Linux is unsupported",
        "minimum_os": "WSL2",
        "dtt_relative_path": "dtt/wsl2-x86_64/gdc-client",
        "dtt_runtime_version": "2.3",
        "dtt_binary_sha256": "1df9281cbacbb53413607a4b9b682947dcb48b6ac7fade6527748bc025ae8c96",
        "upstream_url": "https://gdc.cancer.gov/system/files/public/file/gdc-client_2.3_Ubuntu_x64-py3.8-ubuntu-20.04.zip",
        "upstream_official_md5": "18591d74de07cdcd396dab71c52663da",
        "upstream_archive_sha256": "5805635e5551962280589f5a59d047bde93b380c653de2b9b62460e7336c8189",
        "nested_archive_sha256": "ca3c4fe09e3456d6cf177b0a5f9f87604792fda2efb6edca066b709a5c532b5b",
        "runtime_dependency_policy": "BUNDLE_OWNED_PINNED",
    },
    "macos-arm64": {
        "os": "Darwin",
        "architecture": "arm64",
        "environment_restriction": "native arm64 process; Rosetta is unsupported",
        "minimum_os": "14.0",
        "dtt_relative_path": "dtt/macos-arm64/gdc-client",
        "dtt_runtime_version": "2.3",
        "dtt_binary_sha256": "c3d3c593699c3b709f3eadd5d24c8f1bd2eb17607f175e8a312a10925f2acc5b",
        "upstream_url": "https://gdc.cancer.gov/system/files/public/file/gdc-client_2.3_OSX_x64-py3.8-macos-14.zip",
        "upstream_official_md5": "56cca3594fa5fb47bc8297f5b6fd0e20",
        "upstream_archive_sha256": "a1ef5d84bda8026e5eff78352ca5681d51353c146e75f476f4fed651bf1d9c04",
        "nested_archive_sha256": "783a7042a672290a1626f9f4e2b3c4742de91326121bf02fc90319b129907dc6",
        "runtime_dependency_policy": "BUNDLE_OWNED_PINNED",
    },
}


class PlatformError(RuntimeError):
    """A controlled unsupported-platform or runtime failure."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _version_tuple(value: str) -> tuple[int, ...]:
    match = re.match(r"^(\d+)(?:\.(\d+))?(?:\.(\d+))?", value)
    if match is None:
        return ()
    return tuple(int(part or 0) for part in match.groups())


def _wsl2_evidence() -> tuple[bool, str]:
    observations: list[str] = []
    for source in (Path("/proc/sys/kernel/osrelease"), Path("/proc/version")):
        try:
            observations.append(source.read_text(encoding="utf-8", errors="replace").strip())
        except OSError:
            continue
    text = " | ".join(observations)
    lowered = text.lower()
    return ("microsoft" in lowered and ("wsl2" in lowered or "microsoft-standard" in lowered), text)


def _translated_state() -> tuple[int | None, str]:
    try:
        result = subprocess.run(
            ["/usr/sbin/sysctl", "-in", "sysctl.proc_translated"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)
    value = result.stdout.strip()
    if result.returncode == 0 and value in {"0", "1"}:
        return int(value), value
    return None, (result.stderr or result.stdout).strip()


def runtime_facts() -> dict[str, Any]:
    wsl2, wsl_text = _wsl2_evidence() if platform.system() == "Linux" else (False, "")
    translated, translated_detail = _translated_state() if platform.system() == "Darwin" else (None, "not macOS")
    return {
        "system": platform.system(),
        "sys_platform": sys.platform,
        "machine": platform.machine(),
        "kernel_release": platform.release(),
        "macos_version": platform.mac_ver()[0],
        "python_executable": str(Path(sys.executable).resolve()),
        "python_version": platform.python_version(),
        "python_version_info": tuple(sys.version_info[:3]),
        "wsl2": wsl2,
        "wsl_evidence": wsl_text,
        "proc_translated": translated,
        "proc_translated_detail": translated_detail,
    }


def resolve_platform(facts: Mapping[str, Any] | None = None) -> str:
    observed = dict(runtime_facts() if facts is None else facts)
    python_version = tuple(observed.get("python_version_info", ()))
    if python_version < MIN_PYTHON:
        rendered = observed.get("python_version", ".".join(str(value) for value in python_version))
        raise PlatformError(f"Python >=3.11 is required; found {rendered}")
    system = observed.get("system")
    sys_platform = observed.get("sys_platform")
    machine = observed.get("machine")
    if system == "Linux":
        if sys_platform != "linux" or machine != "x86_64" or not observed.get("wsl2"):
            raise PlatformError("supported Linux runtime requires x86_64 with explicit WSL2 evidence")
        return "wsl2-x86_64"
    if system == "Darwin":
        if sys_platform != "darwin" or machine != "arm64":
            raise PlatformError("supported macOS runtime requires a native arm64 Python process; Rosetta and Intel are unsupported")
        if observed.get("proc_translated") == 1:
            raise PlatformError("Rosetta-translated macOS processes are unsupported")
        version = _version_tuple(str(observed.get("macos_version", "")))
        if version < (14, 0, 0):
            raise PlatformError(f"macOS >=14.0 is required; found {observed.get('macos_version') or 'unknown'}")
        return "macos-arm64"
    raise PlatformError(f"unsupported operating system: {system or 'unknown'}")


def platform_spec(key: str) -> Mapping[str, str]:
    try:
        return PLATFORM_SPECS[key]
    except KeyError as exc:
        raise PlatformError(f"unsupported platform key: {key}") from exc


def validate_dtt(path: Path, key: str, *, execute_version: bool) -> dict[str, str]:
    spec = platform_spec(key)
    candidate = Path(path)
    try:
        mode = candidate.lstat().st_mode
    except OSError as exc:
        raise PlatformError(f"DTT is unavailable: {candidate}") from exc
    if stat.S_ISLNK(mode) or not stat.S_ISREG(mode):
        raise PlatformError(f"DTT is not a regular non-symlink file: {candidate}")
    if not mode & stat.S_IXUSR or not os.access(candidate, os.X_OK):
        raise PlatformError(f"DTT is not executable: {candidate}")
    digest = sha256_file(candidate)
    if digest != spec["dtt_binary_sha256"]:
        raise PlatformError(f"DTT hash does not match {key}")
    version = "NOT_EXECUTED_FOREIGN_PAYLOAD"
    if execute_version:
        try:
            result = subprocess.run(
                [str(candidate), "--version"], check=False, capture_output=True,
                text=True, timeout=30,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise PlatformError(f"cannot execute selected DTT: {exc}") from exc
        version = (result.stdout + " " + result.stderr).strip()
        if result.returncode != 0 or version != spec["dtt_runtime_version"]:
            raise PlatformError(f"selected DTT version is not {spec['dtt_runtime_version']}: {version}")
    return {"platform_key": key, "path": str(candidate), "sha256": digest, "version": version}


def validate_manifest_platforms(value: Any) -> Mapping[str, Mapping[str, Any]]:
    if not isinstance(value, Mapping) or set(value) != set(PLATFORM_SPECS):
        raise PlatformError("manifest supported_platforms must contain exactly wsl2-x86_64 and macos-arm64")
    for key, frozen in PLATFORM_SPECS.items():
        record = value.get(key)
        if not isinstance(record, Mapping):
            raise PlatformError(f"manifest platform record is invalid: {key}")
        for field, expected in frozen.items():
            if record.get(field) != expected:
                raise PlatformError(f"manifest platform field mismatch: {key}.{field}")
    return value
