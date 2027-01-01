#!/usr/bin/env python3
"""Read-only Doctor for preserved SOP-GDC-001 delivery evidence.

The core supplies canonical paths, hashes and version identity.  This module
only projects existing run records, accepted PARTIAL manifests and staging
evidence; it never resumes, repairs, downloads or performs network checks.
"""

from __future__ import annotations

import json
from pathlib import Path
import stat
import subprocess
import sys
from typing import Any, Mapping


FAILURE_STATES = {"FAILED", "STOPPED_FOR_REVIEW"}


def _last_completed_stage(failure_stage: str) -> str:
    return {
        "metadata_preflight": "request established",
        "resume_preflight": "accepted plan and staging established",
        "pre_transfer": "metadata preflight",
        "transfer": "metadata preflight and accepted plan",
        "validation": "expression transfer",
        "publication": "validation",
        "cleanup": "matrix validation",
        "repair_preflight": "accepted plan and prior delivery",
        "repair_transfer": "repair target validation",
        "repair_validation": "repair transfer",
        "repair_publication": "repair validation",
        "reuse_preflight": "accepted core identified",
        "derived_build": "reuse preflight",
        "derived_validation": "reuse preflight",
        "derived_publication": "derived validation",
    }.get(failure_stage, "UNKNOWN")


def _public_root(home: Path) -> Path:
    return home / "Lab_Project" / "Public_GDC"


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _is_real_directory(path: Path) -> bool:
    try:
        return path.is_dir() and not path.is_symlink()
    except OSError:
        return False


def _home_ref(home: Path, path: Path) -> str:
    try:
        return "~/" + path.resolve().relative_to(home.resolve()).as_posix()
    except (OSError, ValueError):
        return str(path)


def _event_time(item: Mapping[str, Any]) -> str:
    value = str(item.get("failure_observed_at_utc") or item.get("completed_at_utc") or item.get("ended_at_utc") or item.get("started_at_utc") or "")
    # Earlier generations recorded whole UTC seconds.
    return value[:-1] + ".000000Z" if len(value) == 20 and value.endswith("Z") else value


def _request_fingerprint(item: Mapping[str, Any]) -> str:
    value = item.get("request_fingerprint")
    return str(value) if isinstance(value, str) and value else "UNPROVEN"


def _failure_records(home: Path) -> tuple[list[dict[str, Any]], list[str]]:
    record_root = _public_root(home) / "_run_records"
    if not _is_real_directory(record_root):
        return [], []
    records: list[dict[str, Any]] = []
    issues: list[str] = []
    try:
        children = sorted(record_root.iterdir(), key=lambda path: path.name)
    except OSError as exc:
        return [], [f"cannot enumerate failure records: {exc}"]
    for child in children:
        if not _is_real_directory(child):
            continue
        record_path = child / "run_record.json"
        if not record_path.exists():
            continue
        record = _read_json(record_path)
        if record is None:
            issues.append(f"unreadable failure record: {_home_ref(home, record_path)}")
            continue
        if str(record.get("state", "")) not in FAILURE_STATES:
            continue
        required = ("project_id", "run_id", "state", "error_code", "ended_at_utc")
        if any(not str(record.get(field, "")) for field in required):
            issues.append(f"incomplete failure record: {_home_ref(home, record_path)}")
            continue
        record["_kind"] = "failure_record"
        record["_record_path"] = _home_ref(home, record_path)
        records.append(record)
    return records, issues


def _project_manifests(home: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    public = _public_root(home)
    partial: list[dict[str, Any]] = []
    complete: list[dict[str, Any]] = []
    issues: list[str] = []
    if not _is_real_directory(public):
        return partial, complete, issues
    try:
        children = sorted(public.iterdir(), key=lambda path: path.name)
    except OSError as exc:
        return partial, complete, [f"cannot enumerate project results: {exc}"]
    for project_root in children:
        if not project_root.name.startswith("TCGA_") or not _is_real_directory(project_root):
            continue
        manifest_path = project_root / "08_manifest" / "run_manifest.json"
        if not manifest_path.exists():
            continue
        manifest = _read_json(manifest_path)
        if manifest is None:
            issues.append(f"unreadable run manifest: {_home_ref(home, manifest_path)}")
            continue
        # Formal legacy results are preserved user data, not current evidence.
        # Their historical schemas cannot be interpreted as current state.
        if str(manifest.get("sop_version", "")) == "0.1.0":
            continue
        status = str(manifest.get("status", ""))
        if status not in {"PARTIAL", "COMPLETE"}:
            issues.append(f"invalid published delivery status: {_home_ref(home, manifest_path)}")
            continue
        item = dict(manifest)
        item["_kind"] = "published_partial" if status == "PARTIAL" else "published_complete"
        item["_project_root"] = _home_ref(home, project_root)
        item["_manifest_path"] = _home_ref(home, manifest_path)
        item["_event_time"] = _event_time(item)
        if status == "PARTIAL":
            partial.append(item)
        else:
            complete.append(item)
    return partial, complete, issues


def _superseded(item: Mapping[str, Any], complete: list[Mapping[str, Any]], home: Path, core: Any) -> bool:
    fingerprint = _request_fingerprint(item)
    if fingerprint == "UNPROVEN":
        return False
    project = str(item.get("project_id", ""))
    for successor in complete:
        if successor.get("project_id") != project or _event_time(successor) <= _event_time(item):
            continue
        if not str(item.get("failure_stage", "")).startswith("derived_"):
            return _request_fingerprint(successor) == fingerprint
        # A local publication retains the acquisition fingerprint. Only
        # verified cumulative artifacts can establish delivery of a local request.
        scope = str(item.get("request_scope", ""))
        gene = str(item.get("request_gene_type", ""))
        if scope not in core.SCOPE_NAMES or (gene != "ALL" and gene not in core.EXPECTED_GENE_TYPES):
            return False
        for system in ("", *core.SUBTYPE_SYSTEMS):
            if core.request_fingerprint(project, scope, gene, subtype_system=system) != fingerprint:
                continue
            try:
                root = core.output_root(home, project)
                core.verify_published(root, project)
                request = {"scope": scope, "gene_type": gene, "subtype_system": system}
                expected = core.expected_derived_artifacts(root, project, request)
                registered = core.registered_expression_paths(root, project, {"manifest": successor})
                return bool(expected) and all(path.is_file() and path.relative_to(root).as_posix() in registered
                                              for path in expected)
            except (core.SOPError, OSError, KeyError, ValueError):
                return False
    return False


def _resolve_staging(home: Path, reference: str) -> Path | None:
    if not reference or reference.startswith("/") or "\\" in reference:
        return None
    public = _public_root(home).resolve()
    candidate = public / Path(reference)
    try:
        resolved = candidate.resolve()
        resolved.relative_to(public)
    except (OSError, ValueError):
        return None
    return resolved if _is_real_directory(resolved) else None


def _evidence_for_record(home: Path, item: Mapping[str, Any]) -> tuple[list[str], str, str]:
    evidence = [str(value) for value in item.get("evidence_refs", []) if value]
    staging = _resolve_staging(home, str(item.get("candidate_or_staging_ref", "")))
    if staging is None:
        return sorted(set(evidence)), "", str(item.get("resume_eligibility", "UNKNOWN"))
    discovered = []
    for name in ("resume_plan.json", "resume_fingerprint.json", "repair_state.json", "transfer_attempts.json"):
        if (staging / name).is_file():
            discovered.append(_home_ref(home, staging / name))
    return sorted(set(evidence + discovered)), _home_ref(home, staging), str(item.get("resume_eligibility", "YES"))


def _candidate_detail(home: Path, item: Mapping[str, Any]) -> dict[str, Any]:
    evidence, staging, eligibility = _evidence_for_record(home, item)
    detail = {
        "project_id": str(item.get("project_id", "UNKNOWN")),
        "request_scope": str(item.get("request_scope") or item.get("sample_scope") or "UNKNOWN"),
        "request_gene_type": str(item.get("request_gene_type") or item.get("gene_type") or "UNKNOWN"),
        "run_id": str(item.get("run_id", "UNKNOWN")),
        "request_fingerprint": _request_fingerprint(item),
        "result_path": str(item.get("_project_root", "")),
        "staging_path": staging,
        "current_state": str(item.get("state") or item.get("status") or "UNKNOWN"),
        "last_completed_stage": str(item.get("last_completed_stage") or _last_completed_stage(str(item.get("failure_stage", "")))),
        "failed_stage": str(item.get("failure_stage") or ("transfer" if item.get("_kind") == "published_partial" else "UNKNOWN")),
        "direct_cause": str(item.get("error_code") or item.get("message") or "incomplete delivery"),
        "cause_detail": str(item.get("message") or ""),
        "preserved_evidence": evidence,
        "resume_eligibility": eligibility,
        "evidence_paths": evidence + ([str(item.get("_manifest_path"))] if item.get("_manifest_path") else []),
        "observed_at_utc": _event_time(item),
    }
    if item.get("_kind") == "published_partial":
        detail["direct_cause"] = "published PARTIAL delivery"
        detail["cause_detail"] = f"failed_sample_count={item.get('failed_sample_count', 'unknown')}"
        detail["last_completed_stage"] = "publication"
        detail["resume_eligibility"] = "PARTIAL_REPAIR"
    return detail


def _report_path(home: Path, version: str, stamp: str) -> Path:
    base = home / f"SOP-GDC-001-v{version}-doctor-report-{stamp}.md"
    candidate = base
    index = 1
    while candidate.exists():
        candidate = home / f"SOP-GDC-001-v{version}-doctor-report-{stamp}-{index}.md"
        index += 1
    return candidate


def _platform_diagnostics(home: Path, core: Any) -> dict[str, Any]:
    release = Path(core.RELEASE_ROOT)
    manifest_path = release / "RELEASE_MANIFEST.json"
    if not manifest_path.is_file():
        manifest_path = release.parent / "RELEASE_MANIFEST.json"
    if not manifest_path.is_file():
        return {"status": "NOT_APPLICABLE_DEVELOPMENT_TREE"}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    runtime = core.platform_runtime
    facts = runtime.runtime_facts()
    key = runtime.resolve_platform(facts)
    platforms = runtime.validate_manifest_platforms(manifest.get("supported_platforms"))
    dtts: dict[str, Any] = {}
    for candidate_key, record in platforms.items():
        path = release.joinpath(*Path(record["dtt_relative_path"]).parts)
        dtts[candidate_key] = runtime.validate_dtt(path, candidate_key, execute_version=(candidate_key == key))
    product_version = build_version = "unavailable"
    if key == "macos-arm64":
        try:
            product_version = subprocess.run(["sw_vers", "-productVersion"], check=False, capture_output=True, text=True, timeout=10).stdout.strip()
            build_version = subprocess.run(["sw_vers", "-buildVersion"], check=False, capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    license_root = manifest_path.parent / "licenses" / "dtt"
    return {
        "status": "PASS",
        "platform_key": key,
        "facts": facts,
        "macos_product_version": product_version,
        "macos_build_version": build_version,
        "manifest_format": manifest.get("manifest_format_version"),
        "dtts": dtts,
        "release_mode": "bundle" if manifest_path.parent.name.startswith("SOP-GDC-001-v") else "installed",
        "release_mode_bits": format(stat.S_IMODE(release.lstat().st_mode), "04o"),
        "home_mode_bits": format(stat.S_IMODE(home.lstat().st_mode), "04o") if home.exists() else "missing",
        "license_presence": all((license_root / name).is_file() for name in ("LICENSE", "NOTICE.txt", "THIRD_PARTY_NOTICES.txt")),
    }


def _diagnostic_lines(diagnostics: Mapping[str, Any]) -> list[str]:
    if diagnostics.get("status") != "PASS":
        return [f"- Runtime diagnostics: {diagnostics.get('status')}"]
    facts = diagnostics["facts"]
    lines = [
        f"- Platform key: {diagnostics['platform_key']}",
        f"- {facts['system']} kernel: {facts.get('kernel_release')}",
        f"- Hardware/process architecture: {facts.get('machine')}",
        f"- Python: {facts.get('python_executable')} / {facts.get('python_version')} / {facts.get('machine')}",
        f"- Release manifest format: {diagnostics['manifest_format']}",
        f"- Filesystem modes: HOME={diagnostics['home_mode_bits']} release={diagnostics['release_mode_bits']}",
        f"- License/provenance payload present: {diagnostics['license_presence']}",
    ]
    if diagnostics["platform_key"] == "macos-arm64":
        lines.extend((
            f"- macOS ProductVersion / BuildVersion: {diagnostics['macos_product_version']} / {diagnostics['macos_build_version']}",
            f"- Rosetta state: {facts.get('proc_translated') if facts.get('proc_translated') is not None else 'unknown'}",
        ))
    for key, value in diagnostics["dtts"].items():
        lines.append(f"- DTT {key}: {value['path']} / {value['sha256']} / {value['version']}")
    return lines


def _report_text(detail: Mapping[str, Any], report_path: Path, diagnostics: Mapping[str, Any]) -> str:
    lines = [
        "# SOP-GDC-001 Doctor report",
        "",
        "DOCTOR: INCOMPLETE_DELIVERY_FOUND",
        "",
        f"- Project: {detail['project_id']}",
        f"- Request scope: {detail['request_scope']}",
        f"- Gene type: {detail['request_gene_type']}",
        f"- Attempt / run identity: {detail['run_id']}",
        f"- Request fingerprint: `{detail['request_fingerprint']}`",
        f"- Result path: {detail['result_path'] or 'none'}",
        f"- Staging path: {detail['staging_path'] or 'none'}",
        f"- Current state: {detail['current_state']}",
        f"- Last completed stage: {detail['last_completed_stage']}",
        f"- Failed stage: {detail['failed_stage']}",
        f"- Direct cause: {detail['direct_cause']}",
        f"- Cause detail: {detail['cause_detail'] or 'not recorded'}",
        f"- Preserved evidence: {', '.join(detail['preserved_evidence']) or 'none recorded'}",
        f"- Resume eligibility: {detail['resume_eligibility']}",
        "",
        "## Runtime and platform diagnostics",
        "",
        *_diagnostic_lines(diagnostics),
        "",
        "## Recommended action",
        "",
        "Review the preserved machine records and logs. Doctor performed no resume, repair, download, cleanup or result modification.",
        "",
        "## Evidence paths",
        "",
    ]
    lines.extend(f"- {path}" for path in detail["evidence_paths"])
    lines.extend(("", "## Report authority", "", "This Markdown summarizes existing machine evidence and is not a new run-state authority.", "", f"Report path: {report_path}", ""))
    return "\n".join(lines)


def run(home: Path, core: Any) -> int:
    try:
        diagnostics = _platform_diagnostics(home, core)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"DOCTOR: DIAGNOSIS_INCOMPLETE; runtime diagnosis failed: {exc}", file=sys.stderr)
        return 1
    records, record_issues = _failure_records(home)
    partial, complete, result_issues = _project_manifests(home)
    issues = record_issues + result_issues
    candidates: list[dict[str, Any]] = records + partial
    unresolved = [item for item in candidates if not _superseded(item, complete, home, core)]
    unresolved.sort(key=lambda item: (_event_time(item), str(item.get("run_id", ""))), reverse=True)
    if issues:
        print("DOCTOR: DIAGNOSIS_INCOMPLETE", file=sys.stderr)
        for issue in issues:
            print(f"- {issue}", file=sys.stderr)
        return 1
    if not unresolved:
        print("DOCTOR: PASS")
        print("No incomplete or failed SOP-GDC-001 delivery was found.")
        for line in _diagnostic_lines(diagnostics):
            print(line)
        return 0
    if len(unresolved) > 1 and _event_time(unresolved[0]) == _event_time(unresolved[1]):
        print("DOCTOR: DIAGNOSIS_INCOMPLETE; multiple latest deliveries have the same timestamp", file=sys.stderr)
        return 1
    detail = _candidate_detail(home, unresolved[0])
    from datetime import datetime, timezone
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_path = _report_path(home, str(core.VERSION), stamp)
    try:
        core.publish_text_no_replace(report_path, _report_text(detail, report_path, diagnostics))
    except OSError as exc:
        print(f"DOCTOR: DIAGNOSIS_INCOMPLETE; report publication failed: {exc}", file=sys.stderr)
        return 1
    print("DOCTOR: INCOMPLETE_DELIVERY_FOUND")
    print(f"Project: {detail['project_id']}")
    print(f"Attempt / run identity: {detail['run_id']}")
    print(f"Current state: {detail['current_state']}")
    print(f"Failed stage: {detail['failed_stage']}")
    print(f"Direct cause: {detail['direct_cause']}")
    print(f"Doctor report: {_home_ref(home, report_path)}")
    return 0
