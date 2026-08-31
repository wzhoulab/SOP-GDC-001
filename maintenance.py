#!/usr/bin/env python3
"""Non-activating maintenance checks for SOP-GDC-001.

The module reuses the core's API, selection and reference authorities.  It
records observations for a maintainer and never changes the active release or
scientific result trees.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
import tempfile
import urllib.error
from urllib.parse import urljoin
import urllib.request
import zipfile
from typing import Any, Mapping


DTT_OFFICIAL_PAGE = "https://gdc.cancer.gov/access-data/gdc-data-transfer-tool"


class CompatibilityDriftError(RuntimeError):
    """An observed upstream fact no longer matches the frozen contract."""


def _utc_stamp() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _release_root(core: Any) -> Path:
    root = Path(core.RELEASE_ROOT)
    return root if (root / "RELEASE_MANIFEST.json").is_file() else root.parent if (root.parent / "RELEASE_MANIFEST.json").is_file() else root


def _report_path(home: Path, version: str, stamp: str) -> Path:
    base = home / f"SOP-GDC-001-v{version}-maintenance-report-{stamp}.md"
    candidate = base
    index = 1
    while candidate.exists():
        candidate = home / f"SOP-GDC-001-v{version}-maintenance-report-{stamp}-{index}.md"
        index += 1
    return candidate


def _run_version(path: Path) -> str:
    result = subprocess.run([str(path), "--version"], check=False, capture_output=True, text=True, timeout=30)
    output = (result.stdout + " " + result.stderr).strip()
    if result.returncode != 0:
        raise RuntimeError(f"DTT_VERSION_FAILED:{output}")
    return output


def _baseline(core: Any) -> dict[str, Any]:
    release = _release_root(core)
    manifest = release / "RELEASE_MANIFEST.json"
    result: dict[str, Any] = {
        "release_root": release,
        "manifest": "PASS" if manifest.is_file() else "FAIL",
        "core": "PASS",
        "dtt": "PASS",
        "gencode": "PASS",
        "python": f"{platform.python_version()} ({platform.machine()})",
        "bash": "UNKNOWN",
        "details": [],
    }
    release_entries: dict[str, Mapping[str, Any]] = {}
    release_data: Mapping[str, Any] = {}
    selected_platform = ""
    try:
        release_data = json.loads(manifest.read_text(encoding="utf-8"))
        if not isinstance(release_data, Mapping) or release_data.get("manifest_format_version") != 2 or release_data.get("product_id") != core.PRODUCT_NAME or release_data.get("sop_version") != core.VERSION:
            raise RuntimeError("active release manifest identity is invalid")
        core.platform_runtime.validate_manifest_platforms(release_data.get("supported_platforms"))
        selected_platform = core.platform_runtime.resolve_platform()
        result["platform_key"] = selected_platform
        entries = release_data.get("files")
        if not isinstance(entries, list):
            raise RuntimeError("active release manifest file inventory is invalid")
        for entry in entries:
            if not isinstance(entry, Mapping) or not isinstance(entry.get("path"), str) or entry["path"] in release_entries:
                raise RuntimeError("active release manifest contains invalid or duplicate paths")
            release_entries[entry["path"]] = entry
        checksum_file = release / "SHA256SUMS"
        checksum_paths: set[str] = set()
        for line in checksum_file.read_text(encoding="utf-8").splitlines():
            parts = line.split("  ", 1)
            if len(parts) != 2 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]) or not parts[1] or parts[1] in checksum_paths:
                raise RuntimeError("active release checksum manifest is invalid")
            checksum_paths.add(parts[1])
            if parts[1] not in release_entries:
                raise RuntimeError(f"active release checksum names an unknown path: {parts[1]}")
            source = Path(parts[1])
            if source.is_absolute() or any(part in {"", ".", ".."} for part in source.parts):
                raise RuntimeError(f"active release checksum contains an unsafe path: {parts[1]}")
            if parts[1] == "SHA256SUMS":
                raise RuntimeError("active release checksum manifest contains a self-reference")
            # The installed release is the lifecycle's owned projection of
            # the bundle: engine/ is removed, while bundle-root launchers and
            # VERSION are not installed.
            if parts[1].startswith("engine/"):
                installed_path = release / parts[1][len("engine/"):]
            elif parts[1] == "lifecycle/sop_gdc_lifecycle.py":
                installed_path = release.parent.parent / parts[1]
            elif parts[1] in {"RELEASE_MANIFEST.json", "licenses/dtt/LICENSE", "licenses/dtt/NOTICE.txt", "licenses/dtt/THIRD_PARTY_NOTICES.txt"}:
                installed_path = release / parts[1]
            else:
                continue
            if not installed_path.is_file() or _hash(installed_path) != parts[0]:
                raise RuntimeError(f"active release checksum mismatch: {parts[1]}")
    except (OSError, UnicodeError, json.JSONDecodeError, RuntimeError) as exc:
        result["manifest"] = "FAIL"
        result["details"].append(str(exc) if manifest.is_file() else "active release manifest is unavailable")
    if not manifest.is_file():
        result["details"].append("active release manifest is unavailable")
    install_manifest = release.parent.parent / "INSTALL_MANIFEST.json"
    try:
        installed_data = json.loads(install_manifest.read_text(encoding="utf-8"))
        if not isinstance(installed_data, Mapping) or installed_data.get("product_id") != core.PRODUCT_NAME or installed_data.get("sop_version") != core.VERSION or installed_data.get("active_release") != core.VERSION:
            raise RuntimeError("installed active-release manifest identity is invalid")
    except (OSError, UnicodeError, json.JSONDecodeError, RuntimeError) as exc:
        result["manifest"] = "FAIL"
        result["details"].append(str(exc) if install_manifest.is_file() else "installed active-release manifest is unavailable")
    core_path = Path(core.__file__).resolve()
    expected_core = release / f"SOP_GDC_001_v{core.VERSION}.py"
    core_entry = release_entries.get(f"engine/SOP_GDC_001_v{core.VERSION}.py")
    if not core_path.is_file() or core_path != expected_core or not isinstance(core_entry, Mapping) or _hash(core_path) != core_entry.get("sha256"):
        result["core"] = "FAIL"
        result["details"].append("active core identity is unavailable or does not match the release manifest")
    try:
        dtt_observations = {}
        for key, record in release_data["supported_platforms"].items():
            dtt_path = release.joinpath(*Path(record["dtt_relative_path"]).parts)
            dtt_observations[key] = core.platform_runtime.validate_dtt(dtt_path, key, execute_version=(key == selected_platform))
        result["dtt_observations"] = dtt_observations
        result["dtt_version"] = dtt_observations[selected_platform]["version"]
        result["dtt_sha256"] = dtt_observations[selected_platform]["sha256"]
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        result["dtt"] = "FAIL"
        result["details"].append(str(exc))
    for label, path, expected in (
        ("gencode_table", Path(core.GENCODE_RESOURCE), core.GENCODE_TABLE_SHA256),
        ("gencode_provenance", Path(core.GENCODE_PROVENANCE), core.GENCODE_PROVENANCE_SHA256),
    ):
        try:
            if _hash(path) != expected:
                raise RuntimeError(f"{label} hash does not match the frozen identity")
        except (OSError, RuntimeError) as exc:
            result["gencode"] = "FAIL"
            result["details"].append(str(exc))
    try:
        bash = subprocess.run(["bash", "--version"], check=False, capture_output=True, text=True, timeout=30)
        result["bash"] = (bash.stdout.splitlines() or bash.stderr.splitlines() or ["UNKNOWN"])[0]
        if bash.returncode != 0:
            result["bash"] = "FAIL"
            result["details"].append("platform Bash capability probe failed")
    except (OSError, subprocess.SubprocessError) as exc:
        result["bash"] = "FAIL"
        result["details"].append(f"platform Bash capability probe failed: {exc}")
    return result


def _probe_metadata(client: Any, core: Any, project_id: str = "TCGA-CHOL") -> dict[str, Any]:
    status_start, status_transport = client.status()
    state_start = core.add_status([], "M0", status_start)
    notifications, notification_transport = client.notifications()
    project_response, project_transport = client.project(project_id)
    if not core.valid_project(project_response, project_id):
        raise CompatibilityDriftError(f"metadata probe project is not a released TCGA project: {project_id}")
    case_filter = {"op": "=", "content": {"field": "project.project_id", "value": project_id}}
    cases, case_calls = client.collection("cases", case_filter, core.CASE_FIELDS, page_size=1000)
    files, file_calls = client.collection("files", core.api_filter(core.EXPRESSION_FILTER, project_id), core.FILE_FIELDS, page_size=1000)
    files = [row for row in files if core.returned_file_matches(row, project_id)]
    case_ids = [core.text(row.get("case_id") or row.get("id")) for row in cases]
    if not case_ids or len(case_ids) != len(set(case_ids)):
        raise CompatibilityDriftError("metadata probe returned a non-unique or empty case identity set")
    for row in cases:
        if not isinstance(row, Mapping) or any(not core.text(row.get(field)) for field in ("case_id", "submitter_id")):
            raise CompatibilityDriftError("GDC cases response is missing a required identity field")
    file_fields = ("file_id", "file_name", "md5sum", "file_size", "state", "access", "data_category", "data_type", "experimental_strategy", "data_format")
    for row in files:
        if not isinstance(row, Mapping) or any(not core.text(row.get(field)) for field in file_fields) or not isinstance(row.get("analysis"), Mapping) or not core.text(row["analysis"].get("workflow_type")):
            raise CompatibilityDriftError("GDC files response is missing a required selection field")
    annotations, annotation_calls = client.collection(
        "annotations", {"op": "in", "content": {"field": "case_id", "value": case_ids}}, core.ANNOTATION_FIELDS,
        method="POST", page_size=1000,
    )
    samples, sample_rows, mapping_rows, _, annotation_counts, _ = core.build_disposition(project_id, cases, files, annotations)
    selected_count = sum(row.get("disposition") == "ACCEPTED" for row in sample_rows)
    selected_files = sum(row.get("selected") == "true" for row in mapping_rows)
    status_end, status_end_transport = client.status()
    state_end = core.add_status([], "M1", status_end)
    if state_start != state_end:
        raise RuntimeError("GDC status changed during maintenance metadata probe")
    if not isinstance(notifications, Mapping):
        raise CompatibilityDriftError("GDC notifications response is not an object")
    return {
        "project_id": project_id,
        "status_start": state_start,
        "status_end": state_end,
        "notifications_observed": True,
        "case_count": len(cases),
        "filtered_file_count": len(files),
        "sample_count": len(samples),
        "accepted_sample_count": selected_count,
        "selected_file_count": selected_files,
        "api_paths": ["status", "notifications", f"projects/{project_id}", "cases", "files", "annotations"],
        "pagination_verified": True,
        "transport_observed": [status_transport, notification_transport, project_transport, case_calls, file_calls, annotation_calls, status_end_transport],
    }


def validate_dtt_candidate(path: Path, core: Any) -> dict[str, str]:
    path = Path(path)
    try:
        mode = path.lstat().st_mode
        if not stat.S_ISREG(mode) or stat.S_ISLNK(mode) or not mode & stat.S_IXUSR:
            return {"status": "REJECTED", "reason": "candidate is not a regular executable"}
        version = _run_version(path)
        digest = _hash(path)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        return {"status": "REJECTED", "reason": str(exc)}
    selected = core.platform_runtime.resolve_platform()
    expected_hash = core.platform_runtime.platform_spec(selected)["dtt_binary_sha256"]
    if digest == expected_hash and re.search(r"(?:^|\s)2\.3(?:\.0)?(?:\s|$)", version):
        return {"status": "CURRENT", "version": version, "sha256": digest, "reason": "candidate matches active DTT"}
    match = re.search(r"(?:^|\s)(\d+)\.(\d+)(?:\.(\d+))?(?:\s|$)", version)
    if match is None:
        return {"status": "REJECTED", "reason": f"candidate version is not machine-readable: {version}"}
    candidate_version = tuple(int(value or 0) for value in match.groups())
    active_version = (2, 3, 0)
    if candidate_version <= active_version:
        return {"status": "REJECTED", "version": version, "sha256": digest, "reason": "candidate is not newer than active DTT"}
    return {"status": "VALID_NEWER", "version": version, "sha256": digest, "reason": "newer candidate validated in temporary scope only"}


def _official_dtt_check() -> dict[str, str]:
    request = urllib.request.Request(DTT_OFFICIAL_PAGE, headers={"User-Agent": "SOP-GDC-001-maintain"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            page = response.read(2 * 1024 * 1024).decode("utf-8", errors="replace")
        links = []
        for match in re.finditer(r"href=[\"']([^\"']*gdc-client[^\"']*\.zip)[\"']", page, re.IGNORECASE):
            version_match = re.search(r"(?:^|[_-])v?(\d+)\.(\d+)(?:\.(\d+))?", match.group(1))
            if version_match:
                links.append((tuple(int(value or 0) for value in version_match.groups()), urljoin(DTT_OFFICIAL_PAGE, match.group(1))))
        newer = sorted((item for item in links if item[0] > (2, 3, 0)), reverse=True)
        result: dict[str, str] = {"status": "PASS", "url": DTT_OFFICIAL_PAGE, "http_status": "200"}
        if newer:
            result["candidate_version"] = ".".join(str(value) for value in newer[0][0])
            result["candidate_url"] = newer[0][1]
            nearby = page[max(0, page.find(newer[0][1].rsplit("/", 1)[-1]) - 1000):]
            hash_match = re.search(r"(?i)(?:sha-?256|checksum)[^0-9a-f]*([0-9a-f]{64})", nearby)
            if hash_match:
                result["candidate_archive_sha256"] = hash_match.group(1).lower()
        return result
    except (OSError, urllib.error.URLError, TimeoutError) as exc:
        return {"status": "UNAVAILABLE", "url": DTT_OFFICIAL_PAGE, "reason": str(exc)}


def _safe_extract_candidate(archive: Path, destination: Path) -> Path:
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            relative = Path(member.filename)
            if relative.is_absolute() or "\\" in member.filename or any(part in {"", ".", ".."} for part in relative.parts):
                raise RuntimeError("candidate archive contains a traversal path")
            mode = (member.external_attr >> 16) & 0o170000
            if mode == stat.S_IFLNK:
                raise RuntimeError("candidate archive contains a symlink")
            target = destination / relative
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            if mode not in {0, stat.S_IFREG}:
                raise RuntimeError("candidate archive contains a non-regular member")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(bundle.read(member))
            os.chmod(target, 0o755 if (member.external_attr >> 16) & stat.S_IXUSR else 0o644)
    candidates = [path for path in destination.rglob("gdc-client") if path.is_file() and not path.is_symlink()]
    if len(candidates) != 1:
        raise RuntimeError(f"candidate archive contains {len(candidates)} gdc-client files")
    return candidates[0]


def download_and_validate_official_candidate(info: Mapping[str, str], core: Any) -> dict[str, str]:
    archive_hash = info.get("candidate_archive_sha256", "")
    if not archive_hash:
        return {"status": "INCOMPLETE", "reason": "official candidate has no published archive SHA-256", "source_url": info.get("candidate_url", "")}
    try:
        with tempfile.TemporaryDirectory(prefix="SOP-GDC-001-maintain-") as directory:
            archive = Path(directory) / "candidate.zip"
            with urllib.request.urlopen(info["candidate_url"], timeout=60) as response:
                data = response.read(512 * 1024 * 1024 + 1)
            if len(data) > 512 * 1024 * 1024:
                raise RuntimeError("candidate archive exceeds the bounded temporary download size")
            archive.write_bytes(data)
            observed_archive_hash = _hash(archive)
            if observed_archive_hash != archive_hash:
                return {"status": "INCOMPLETE", "reason": "official candidate archive SHA-256 mismatch", "source_url": info["candidate_url"], "archive_sha256": observed_archive_hash}
            binary = _safe_extract_candidate(archive, Path(directory) / "extracted")
            result = validate_dtt_candidate(binary, core)
            result.update({"source_url": info["candidate_url"], "archive_sha256": observed_archive_hash})
            return result
    except (OSError, RuntimeError, zipfile.BadZipFile, urllib.error.URLError, TimeoutError) as exc:
        return {"status": "INCOMPLETE", "reason": str(exc), "source_url": info.get("candidate_url", "")}


def _report_text(core: Any, baseline: Mapping[str, Any], identity: Mapping[str, Any], probe: Mapping[str, Any] | None, dtt_official: Mapping[str, Any], candidate: Mapping[str, Any] | None, conclusion: str, report_path: Path) -> str:
    selected = baseline.get("platform_key", "unknown")
    selected_spec = core.platform_runtime.PLATFORM_SPECS.get(selected, {})
    lines = [
        "# SOP-GDC-001 maintenance report",
        "",
        "## Maintenance identity",
        "",
        f"- Product: {core.PRODUCT_NAME}",
        f"- Installed version: {core.VERSION}",
        f"- Generated UTC: {_utc_stamp()}",
        "",
        "## Installed product baseline",
        "",
        f"- Release manifest: {baseline.get('manifest')}",
        f"- Core: {baseline.get('core')}",
        f"- DTT: {baseline.get('dtt')} ({baseline.get('dtt_version', 'not observed')}; {baseline.get('dtt_sha256', 'not observed')})",
        f"- Platform key: {selected}",
        f"- DTT upstream archive SHA-256: {selected_spec.get('upstream_archive_sha256', 'not observed')}",
        f"- DTT upstream URL: {selected_spec.get('upstream_url', 'not observed')}",
        f"- GENCODE: {baseline.get('gencode')} (table={core.GENCODE_TABLE_SHA256}; provenance={core.GENCODE_PROVENANCE_SHA256})",
        f"- Platform Python: {baseline.get('python')}",
        f"- Platform Bash: {baseline.get('bash')}",
        *[f"- Baseline finding: {item}" for item in baseline.get("details", [])],
        "",
        "## Current GDC identity",
        "",
        f"- Status probe: {identity.get('status', 'NOT_RUN')}",
        f"- GDC status identity: {identity.get('status_tuple', 'not observed')}",
        f"- Notifications probe: {identity.get('notifications', 'NOT_RUN')}",
        f"- Official DTT source probe: {dtt_official.get('status')}",
        f"- Official DTT source: {dtt_official.get('url')}",
        *[f"- Compatibility finding: {item}" for item in identity.get("contract_findings", [])],
        "",
        "## Metadata compatibility probe",
        "",
    ]
    if probe is None:
        lines.append("- Status: NOT_RUN")
    else:
        lines.extend([
            "- Status: PASS",
            f"- Project: {probe['project_id']}",
            f"- GDC release: {probe['status_start']['data_release_version']}",
            f"- Cases: {probe['case_count']}; filtered files: {probe['filtered_file_count']}; samples: {probe['sample_count']}",
            f"- Accepted samples: {probe['accepted_sample_count']}; selected files: {probe['selected_file_count']}",
            "- Metadata-only: no production expression data downloaded and no DTT invoked",
        ])
    lines.extend([
        "",
        "## DTT maintenance",
        "",
        f"- Active selected DTT identity remains frozen at version 2.3 and SHA-256 {selected_spec.get('dtt_binary_sha256', 'not observed')}.",
        f"- Candidate result: {candidate.get('status') if candidate else 'NOT_RUN'}" if candidate else "- Candidate result: NOT_RUN",
    ])
    if candidate:
        lines.append(f"- Candidate detail: {candidate.get('reason', '')}; version={candidate.get('version', 'not observed')}; sha256={candidate.get('sha256', 'not observed')}")
    lines.extend([
        "",
        "## Observed changes",
        "",
        "- Runtime observations and counts are recorded as compatibility observations, not fixed count baselines.",
        "",
        "## Product impact",
        "",
        "- No active release, GENCODE reference, installed DTT, project result or lifecycle manifest was changed by Maintain.",
        *[f"- Contract impact finding: {item}" for item in identity.get("contract_findings", [])],
        "",
        "## Maintenance conclusion",
        "",
        f"- {conclusion}",
        "",
        "## Recommended action",
        "",
        "- Review this report through the product decision route before any product revision or candidate activation.",
        "",
        "## Non-mutation statement",
        "",
        "- This report summarizes maintenance observations. It is not a runtime state authority.",
        f"- Report path: {report_path}",
        "",
    ])
    return "\n".join(lines)


def run(home: Path, core: Any, *, client: Any | None = None, project_id: str = "TCGA-CHOL", candidate_path: Path | None = None) -> int:
    home = Path(home).resolve()
    baseline = _baseline(core)
    identity: dict[str, Any] = {"status": "NOT_RUN", "notifications": "NOT_RUN"}
    probe: dict[str, Any] | None = None
    errors: list[str] = []
    contract_findings: list[str] = []
    api_client = client or core.GDCClient()
    try:
        status, _ = api_client.status()
        identity["status"] = "PASS" if core.valid_release_identity(core.state_tuple(status)) else "FAIL"
        identity["status_tuple"] = core.state_tuple(status)
        notifications, _ = api_client.notifications()
        identity["notifications"] = "PASS" if isinstance(notifications, Mapping) else "FAIL"
        probe = _probe_metadata(api_client, core, project_id)
    except CompatibilityDriftError as exc:
        contract_findings.append(str(exc))
        identity["contract_findings"] = contract_findings
    except (OSError, RuntimeError, core.SOPError, urllib.error.URLError, TimeoutError, AttributeError, TypeError) as exc:
        errors.append(str(exc))
        if identity["status"] == "NOT_RUN":
            identity["status"] = "UNAVAILABLE"
        if identity["notifications"] == "NOT_RUN":
            identity["notifications"] = "UNAVAILABLE"
    dtt_official = _official_dtt_check()
    candidate = validate_dtt_candidate(candidate_path, core) if candidate_path is not None else None
    if candidate is None and dtt_official.get("candidate_url"):
        candidate = download_and_validate_official_candidate(dtt_official, core)
        if candidate.get("status") == "INCOMPLETE":
            errors.append(candidate.get("reason", "official DTT candidate validation was incomplete"))
    if baseline["manifest"] != "PASS" or baseline["core"] != "PASS" or baseline["dtt"] != "PASS" or baseline["gencode"] != "PASS" or baseline["bash"] == "FAIL" or errors or identity["status"] != "PASS" or identity["notifications"] != "PASS" or dtt_official["status"] != "PASS":
        conclusion = "MAINTENANCE_INCOMPLETE"
    elif contract_findings:
        conclusion = "REVISION_REQUIRED"
    elif candidate and candidate.get("status") == "VALID_NEWER":
        conclusion = "REVISION_RECOMMENDED"
    elif candidate and candidate.get("status") == "INCOMPLETE":
        conclusion = "MAINTENANCE_INCOMPLETE"
    elif candidate and candidate.get("status") == "REJECTED":
        conclusion = "NO_REVISION_NEEDED"
    else:
        conclusion = "NO_REVISION_NEEDED"
    stamp = _utc_stamp()
    report_path = _report_path(home, str(core.VERSION), stamp)
    identity["notifications"] = identity.get("notifications", "NOT_RUN")
    try:
        core.publish_text_no_replace(report_path, _report_text(core, baseline, identity, probe, dtt_official, candidate, conclusion, report_path))
    except OSError as exc:
        print(f"MAINTENANCE_INCOMPLETE: report publication failed: {exc}", file=sys.stderr)
        return 1
    print(f"MAINTENANCE: {conclusion}")
    print(f"Maintenance report: ~/" + report_path.relative_to(home).as_posix())
    for error in errors:
        print(f"- Finding: {error}", file=sys.stderr)
    return 0 if conclusion != "MAINTENANCE_INCOMPLETE" else 1
