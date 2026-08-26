#!/usr/bin/env python3
"""SOP-GDC-001 v0.1.0: the single-project GDC RNA-seq qualification flow."""

from __future__ import annotations

import argparse
import csv
import ctypes
import errno
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import sys
import tarfile
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


PRODUCT_NAME = "SOP-GDC-001"
VERSION = "0.1.0"
PROJECT_ID = "TCGA-LAML"
API_BASE = "https://api.gdc.cancer.gov"
USER_AGENT = f"{PRODUCT_NAME}/{VERSION} (WSL)"
OUTPUT_RELATIVE = Path("Lab_Project") / "Public_GDC" / "TCGA_LAML"
PROJECT_OUTPUT_NAME = "TCGA_LAML"
GB = 1024**3
TECHNICAL_ROWS = ("N_unmapped", "N_multimapping", "N_noFeature", "N_ambiguous")
STAR_HEADER = (
    "gene_id",
    "gene_name",
    "gene_type",
    "unstranded",
    "stranded_first",
    "stranded_second",
    "tpm_unstranded",
    "fpkm_unstranded",
    "fpkm_uq_unstranded",
)
GENE_ID_RE = re.compile(r"^ENSG\d+\.\d+(?:_PAR_Y)?$|^ENSG\d+_PAR_Y\.\d+$")

CASE_FIELDS = ",".join(
    (
        "case_id",
        "submitter_id",
        "project.project_id",
        "samples.sample_id",
        "samples.submitter_id",
        "samples.sample_type",
        "samples.tissue_type",
        "samples.tumor_descriptor",
        "samples.specimen_type",
        "samples.preservation_method",
        "samples.portions.portion_id",
        "samples.portions.submitter_id",
        "samples.portions.is_ffpe",
        "samples.portions.analytes.analyte_id",
        "samples.portions.analytes.submitter_id",
        "samples.portions.analytes.analyte_type",
        "samples.portions.analytes.aliquots.aliquot_id",
        "samples.portions.analytes.aliquots.submitter_id",
    )
)
FILE_FIELDS = ",".join(
    (
        "file_id",
        "file_name",
        "md5sum",
        "file_size",
        "state",
        "access",
        "data_category",
        "data_type",
        "experimental_strategy",
        "data_format",
        "cases.case_id",
        "cases.submitter_id",
        "cases.project.project_id",
        "cases.samples.sample_id",
        "cases.samples.submitter_id",
        "cases.samples.sample_type",
        "cases.samples.tissue_type",
        "cases.samples.tumor_descriptor",
        "cases.samples.specimen_type",
        "cases.samples.preservation_method",
        "cases.samples.portions.portion_id",
        "cases.samples.portions.submitter_id",
        "cases.samples.portions.is_ffpe",
        "cases.samples.portions.analytes.analyte_id",
        "cases.samples.portions.analytes.submitter_id",
        "cases.samples.portions.analytes.analyte_type",
        "cases.samples.portions.analytes.aliquots.aliquot_id",
        "cases.samples.portions.analytes.aliquots.submitter_id",
        "analysis.analysis_id",
        "analysis.workflow_type",
        "analysis.workflow_version",
    )
)
ANNOTATION_FIELDS = ",".join(
    (
        "annotation_id",
        "case_id",
        "case_submitter_id",
        "entity_id",
        "entity_submitter_id",
        "entity_type",
        "classification",
        "category",
        "status",
        "state",
        "created_datetime",
        "updated_datetime",
        "notes",
    )
)
CASE_DISPOSITION_FIELDS = (
    "project_id",
    "case_id",
    "case_submitter_id",
    "primary_tumor_sample_count",
    "candidate_expression_object_count",
    "selected_expression_object_count",
    "disposition",
    "reason_code",
)
MAPPING_FIELDS = (
    "case_order",
    "project_id",
    "case_id",
    "case_submitter_id",
    "sample_id",
    "sample_submitter_id",
    "sample_type",
    "tissue_type",
    "tumor_descriptor",
    "specimen_type",
    "preservation_method",
    "portion_id",
    "portion_submitter_id",
    "portion_is_ffpe",
    "analyte_id",
    "analyte_submitter_id",
    "analyte_type",
    "aliquot_id",
    "aliquot_submitter_id",
    "file_id",
    "file_name",
)
ANNOTATION_OUTPUT_FIELDS = (
    "annotation_id",
    "case_id",
    "case_submitter_id",
    "entity_id",
    "entity_submitter_id",
    "entity_type",
    "classification",
    "category",
    "status",
    "state",
    "created_datetime",
    "updated_datetime",
    "notes",
    "decision",
    "decision_reason_code",
)
SOURCE_MANIFEST_FIELDS = (
    "project_id",
    "gdc_data_release",
    "file_id",
    "file_name",
    "md5sum",
    "file_size",
    "manifest_state",
    "access",
    "file_state",
    "data_category",
    "data_type",
    "experimental_strategy",
    "data_format",
    "analysis_id",
    "workflow_type",
    "workflow_version",
)
STATUS_FIELDS = (
    "gate",
    "checked_at_utc",
    "data_release_version",
    "data_release_date",
    "api_status",
    "api_tag",
    "api_commit",
    "matched_authorized_state",
)
VALIDATION_FIELDS = ("check_id", "status", "expected", "observed", "detail")


class SOPError(Exception):
    """A classified terminal or retryable execution error."""

    def __init__(self, message: str, *, state: str = "FAILED", error_code: str = "execution", retryable: bool = False):
        super().__init__(message)
        self.state = state
        self.error_code = error_code
        self.retryable = retryable


class CLIError(SOPError):
    def __init__(self, message: str):
        super().__init__(message, state="CLI_MISUSE", error_code="cli_misuse")


class ReviewError(SOPError):
    def __init__(self, message: str, *, error_code: str = "review_required"):
        super().__init__(message, state="STOPPED_FOR_REVIEW", error_code=error_code)


class TechnicalError(SOPError):
    def __init__(self, message: str, *, error_code: str = "execution", retryable: bool = False):
        super().__init__(message, state="FAILED", error_code=error_code, retryable=retryable)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + hashlib.sha256(os.urandom(16)).hexdigest()[:8]


def ascii_sort_key(value: Any) -> bytes:
    return str(value or "").encode("utf-8", "surrogateescape")


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def annotation_notes(value: Any) -> str:
    return clean_text(value).replace("\t", " ").replace("\r", " ").replace("\n", " ")


def human_iec(value: int) -> str:
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    number = float(value)
    index = 0
    while number >= 1024 and index < len(units) - 1:
        number /= 1024
        index += 1
    if index == 0:
        return f"{int(number)} {units[index]}"
    return f"{number:.2f} {units[index]}"


def json_dump(path: Path, value: Any) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")


def write_tsv(path: Path, fields: Sequence[str], rows: Iterable[Mapping[str, Any] | Sequence[Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(fields)
        for row in rows:
            if isinstance(row, Mapping):
                writer.writerow([clean_text(row.get(field, "")) for field in fields])
            else:
                writer.writerow([clean_text(value) for value in row])


def read_tsv(path: Path) -> list[list[str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle, delimiter="\t"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def nested_value(obj: Mapping[str, Any], *keys: str) -> Any:
    current: Any = obj
    for key in keys:
        if not isinstance(current, Mapping):
            return None
        current = current.get(key)
    return current


def state_tuple(status_response: Mapping[str, Any]) -> dict[str, str]:
    data = status_response.get("data", status_response)
    release = data.get("data_release_version") or {}
    if isinstance(release, Mapping):
        version = f"{release.get('major')}.{release.get('minor')}"
        date = clean_text(release.get("release_date"))
    else:
        version = clean_text(release)
        match = re.search(r"(\d+(?:\.\d+)?)", clean_text(data.get("data_release")))
        version = version or (match.group(1) if match else "")
        date = ""
    return {
        "data_release_version": version,
        "data_release_date": date,
        "api_status": clean_text(data.get("status")),
        "api_tag": clean_text(data.get("tag")),
        "api_commit": clean_text(data.get("commit")),
    }


class GDCClient:
    def __init__(self, base_url: str = API_BASE, timeout: float = 90.0, opener: Callable[..., Any] = urlopen):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = opener

    def _url(self, path: str) -> str:
        return self.base_url + "/" + path.lstrip("/")

    def _request_bytes(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, Any] | None = None,
        payload: Mapping[str, Any] | None = None,
        accept: str = "application/json",
    ) -> tuple[bytes, dict[str, Any]]:
        url = self._url(path)
        body: bytes | None = None
        headers = {"User-Agent": USER_AGENT, "Accept": accept}
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif params:
            query = {key: json.dumps(value, ensure_ascii=False, separators=(",", ":")) if isinstance(value, (dict, list)) else str(value) for key, value in params.items()}
            url += "?" + urlencode(query)
        request = Request(url, data=body, headers=headers, method=method)
        try:
            with self.opener(request, timeout=self.timeout) as response:
                content = response.read()
                status = int(getattr(response, "status", 200))
                headers_out = {str(key): str(value) for key, value in response.headers.items()}
        except HTTPError as exc:
            retryable = exc.code in (408, 429) or exc.code >= 500
            raise TechnicalError(f"GDC HTTP {exc.code} for {path}", error_code=f"http_{exc.code}", retryable=retryable) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise TechnicalError(f"GDC request failed for {path}: {exc}", error_code="network", retryable=True) from exc
        if status < 200 or status >= 300:
            raise TechnicalError(f"GDC HTTP {status} for {path}", error_code=f"http_{status}", retryable=status in (408, 429) or status >= 500)
        return content, {"status": status, "headers": headers_out, "url": url, "method": method}

    def json_request(self, path: str, *, params: Mapping[str, Any] | None = None, payload: Mapping[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
        content, transport = self._request_bytes("POST" if payload is not None else "GET", path, params=params, payload=payload)
        try:
            value = json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise TechnicalError(f"Invalid JSON response from {path}", error_code="api_schema") from exc
        if not isinstance(value, dict):
            raise TechnicalError(f"Unexpected JSON response from {path}", error_code="api_schema")
        return value, transport

    def status(self) -> tuple[dict[str, Any], dict[str, Any]]:
        return self.json_request("status")

    def project(self) -> tuple[dict[str, Any], dict[str, Any]]:
        return self.json_request(f"projects/{PROJECT_ID}", params={"expand": "program,summary"})

    def collection(
        self,
        endpoint: str,
        filters: Mapping[str, Any],
        fields: str,
        *,
        expand: str | None = None,
        page_size: int = 100,
        method: str = "GET",
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        hits: list[dict[str, Any]] = []
        calls: list[dict[str, Any]] = []
        offset = 0
        expected_total: int | None = None
        while expected_total is None or offset < expected_total:
            params: dict[str, Any] = {"filters": filters, "fields": fields, "size": page_size, "from": offset}
            if expand:
                params["expand"] = expand
            if method == "POST":
                response, transport = self.json_request(endpoint, payload=params)
                request_record = {"method": "POST", "path": endpoint, "body": params}
            else:
                response, transport = self.json_request(endpoint, params=params)
                request_record = {"method": "GET", "path": endpoint, "params": params}
            data = response.get("data")
            if not isinstance(data, Mapping) or not isinstance(data.get("hits"), list) or not isinstance(data.get("pagination"), Mapping):
                raise TechnicalError(f"Malformed pagination response from {endpoint}", error_code="api_schema")
            pagination = data["pagination"]
            try:
                total = int(pagination["total"])
                count = int(pagination["count"])
            except (KeyError, TypeError, ValueError) as exc:
                raise TechnicalError(f"Missing pagination facts from {endpoint}", error_code="api_schema") from exc
            page_hits = data["hits"]
            if count != len(page_hits):
                raise TechnicalError(f"Pagination count mismatch from {endpoint}", error_code="pagination")
            if expected_total is None:
                expected_total = total
            elif expected_total != total:
                raise TechnicalError(f"Pagination total changed from {endpoint}", error_code="pagination")
            calls.append({"request": request_record, "transport": transport, "response": response, "fetched_at_utc": utc_now()})
            hits.extend(page_hits)
            if not page_hits and offset < total:
                raise TechnicalError(f"Pagination ended before total from {endpoint}", error_code="pagination")
            offset += len(page_hits)
        if expected_total is None:
            expected_total = 0
        if len(hits) != expected_total:
            raise TechnicalError(f"Collected {len(hits)} of {expected_total} records from {endpoint}", error_code="pagination")
        return hits, calls

    def manifest(self, ids: Sequence[str]) -> tuple[str, dict[str, Any]]:
        content, transport = self._request_bytes("POST", "manifest", payload={"ids": list(ids)}, accept="text/tab-separated-values")
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise TechnicalError("GDC manifest is not UTF-8", error_code="api_schema") from exc
        return text, {"request": {"method": "POST", "path": "manifest", "body": {"ids": list(ids)}}, "transport": transport, "response_text": text, "fetched_at_utc": utc_now()}

    def download_response(self, ids: Sequence[str]) -> Any:
        body = json.dumps({"ids": list(ids)}, separators=(",", ":")).encode("utf-8")
        request = Request(self._url("data"), data=body, headers={"User-Agent": USER_AGENT, "Accept": "application/gzip", "Content-Type": "application/json"}, method="POST")
        try:
            return self.opener(request, timeout=self.timeout)
        except HTTPError as exc:
            retryable = exc.code in (408, 429) or exc.code >= 500
            raise TechnicalError(f"GDC download HTTP {exc.code}", error_code=f"http_{exc.code}", retryable=retryable) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise TechnicalError(f"GDC download failed: {exc}", error_code="network", retryable=True) from exc


def validate_manifest_text(text: str, files: Mapping[str, Mapping[str, Any]]) -> list[dict[str, str]]:
    rows = list(csv.DictReader(io.StringIO(text), delimiter="\t"))
    if not rows or list(rows[0].keys()) != ["id", "filename", "md5", "size", "state"]:
        raise TechnicalError("GDC download manifest header is invalid", error_code="manifest_schema")
    seen: set[str] = set()
    for row in rows:
        file_id = clean_text(row.get("id"))
        if not file_id or file_id in seen or file_id not in files:
            raise TechnicalError("GDC download manifest UUID set is not exact", error_code="manifest_uuid_set")
        seen.add(file_id)
        metadata = files[file_id]
        if clean_text(row.get("filename")) != clean_text(metadata.get("file_name")) or clean_text(row.get("md5")) != clean_text(metadata.get("md5sum")) or clean_text(row.get("size")) != clean_text(metadata.get("file_size")):
            raise TechnicalError(f"GDC manifest metadata mismatch for {file_id}", error_code="manifest_metadata")
    if seen != set(files):
        raise TechnicalError("GDC download manifest UUID set is not exact", error_code="manifest_uuid_set")
    return rows


def parse_manifest_rows(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text), delimiter="\t"))


def manifest_identity_tuple(row: Mapping[str, Any]) -> tuple[str, str, str, str]:
    # The API manifest uses the bare filename; data bundles may prefix it with
    # the UUID directory used for extraction.  UUID, MD5, and size remain exact.
    filename = clean_text(row.get("filename"))
    if "/" in filename:
        filename = PurePosixPath(filename).name
    return clean_text(row.get("id")), filename, clean_text(row.get("md5")), clean_text(row.get("size"))


@dataclass
class Lineage:
    case_id: str
    case_submitter_id: str
    sample_id: str
    sample_submitter_id: str
    sample_type: str
    tissue_type: str
    tumor_descriptor: str
    specimen_type: str
    preservation_method: str
    portion_id: str
    portion_submitter_id: str
    portion_is_ffpe: str
    analyte_id: str
    analyte_submitter_id: str
    analyte_type: str
    aliquot_id: str
    aliquot_submitter_id: str
    file_id: str
    file_name: str

    def as_mapping(self) -> dict[str, str]:
        return {
            "case_id": self.case_id,
            "case_submitter_id": self.case_submitter_id,
            "sample_id": self.sample_id,
            "sample_submitter_id": self.sample_submitter_id,
            "sample_type": self.sample_type,
            "tissue_type": self.tissue_type,
            "tumor_descriptor": self.tumor_descriptor,
            "specimen_type": self.specimen_type,
            "preservation_method": self.preservation_method,
            "portion_id": self.portion_id,
            "portion_submitter_id": self.portion_submitter_id,
            "portion_is_ffpe": self.portion_is_ffpe,
            "analyte_id": self.analyte_id,
            "analyte_submitter_id": self.analyte_submitter_id,
            "analyte_type": self.analyte_type,
            "aliquot_id": self.aliquot_id,
            "aliquot_submitter_id": self.aliquot_submitter_id,
            "file_id": self.file_id,
            "file_name": self.file_name,
        }


def portion_is_ffpe(value: Any) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    return clean_text(value)


def primary_samples(case: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    samples = case.get("samples")
    if not isinstance(samples, list):
        return []
    return [sample for sample in samples if isinstance(sample, Mapping) and sample.get("tissue_type") == "Tumor" and sample.get("tumor_descriptor") == "Primary"]


def build_lineages(file_obj: Mapping[str, Any], project_id: str = PROJECT_ID) -> tuple[list[Lineage], set[str], set[str]]:
    cases = file_obj.get("cases")
    if not isinstance(cases, list):
        return [], set(), set()
    lineages: list[Lineage] = []
    primary_case_ids: set[str] = set()
    all_case_ids: set[str] = set()
    for case in cases:
        if not isinstance(case, Mapping):
            continue
        project = nested_value(case, "project", "project_id")
        if project != project_id:
            continue
        case_id = clean_text(case.get("case_id") or case.get("id"))
        case_submitter_id = clean_text(case.get("submitter_id"))
        if case_id:
            all_case_ids.add(case_id)
        for sample in primary_samples(case):
            primary_case_ids.add(case_id)
            sample_id = clean_text(sample.get("sample_id"))
            sample_submitter_id = clean_text(sample.get("submitter_id"))
            portions = sample.get("portions")
            if not isinstance(portions, list):
                continue
            for portion in portions:
                if not isinstance(portion, Mapping):
                    continue
                portion_id = clean_text(portion.get("portion_id"))
                portion_submitter_id = clean_text(portion.get("submitter_id"))
                analytes = portion.get("analytes")
                if not isinstance(analytes, list):
                    continue
                for analyte in analytes:
                    if not isinstance(analyte, Mapping):
                        continue
                    analyte_id = clean_text(analyte.get("analyte_id"))
                    analyte_submitter_id = clean_text(analyte.get("submitter_id"))
                    aliquots = analyte.get("aliquots")
                    if not isinstance(aliquots, list):
                        continue
                    for aliquot in aliquots:
                        if not isinstance(aliquot, Mapping):
                            continue
                        lineages.append(
                            Lineage(
                                case_id=case_id,
                                case_submitter_id=case_submitter_id,
                                sample_id=sample_id,
                                sample_submitter_id=sample_submitter_id,
                                sample_type=clean_text(sample.get("sample_type")),
                                tissue_type=clean_text(sample.get("tissue_type")),
                                tumor_descriptor=clean_text(sample.get("tumor_descriptor")),
                                specimen_type=clean_text(sample.get("specimen_type")),
                                preservation_method=clean_text(sample.get("preservation_method")),
                                portion_id=portion_id,
                                portion_submitter_id=portion_submitter_id,
                                portion_is_ffpe=portion_is_ffpe(portion.get("is_ffpe")),
                                analyte_id=analyte_id,
                                analyte_submitter_id=analyte_submitter_id,
                                analyte_type=clean_text(analyte.get("analyte_type")),
                                aliquot_id=clean_text(aliquot.get("aliquot_id")),
                                aliquot_submitter_id=clean_text(aliquot.get("submitter_id")),
                                file_id=clean_text(file_obj.get("file_id") or file_obj.get("id")),
                                file_name=clean_text(file_obj.get("file_name")),
                            )
                        )
    return lineages, primary_case_ids, all_case_ids


def candidate_entity_ids(lineages: Iterable[Lineage], case_id: str) -> set[str]:
    ids = {case_id}
    for lineage in lineages:
        if lineage.case_id == case_id:
            ids.update(
                value
                for value in (
                    lineage.sample_id,
                    lineage.portion_id,
                    lineage.analyte_id,
                    lineage.aliquot_id,
                    lineage.file_id,
                )
                if value
            )
    return ids


def annotation_decision(annotation: Mapping[str, Any]) -> tuple[str, str]:
    status = clean_text(annotation.get("status"))
    classification = clean_text(annotation.get("classification"))
    category = clean_text(annotation.get("category"))
    if status == "Approved" and classification == "Notification" and category == "Alternate sample pipeline":
        return "RETAIN_WARNING", "alternate_sample_pipeline_warning"
    if status == "Approved" and classification == "CenterNotification" and category == "Item flagged DNU":
        return "EXCLUDE", "excluded_by_dnu"
    if status == "Approved" and classification == "CenterNotification" and category == "Center QC failed":
        return "EXCLUDE", "excluded_by_center_qc_failed"
    if status == "Approved" and classification == "Redaction":
        return "EXCLUDE", "excluded_by_redaction"
    return "UNRESOLVED", "unresolved_annotation"


def classify_annotations(
    annotations: Sequence[Mapping[str, Any]],
    cases: Mapping[str, Mapping[str, Any]],
    lineages_by_case: Mapping[str, Sequence[Lineage]],
    project_annotations: Sequence[Mapping[str, Any]] = (),
) -> tuple[list[dict[str, str]], dict[str, list[dict[str, str]]], dict[str, int]]:
    if project_annotations:
        raise ReviewError("A related project-level annotation cannot be safely classified", error_code="review_required")
    output: list[dict[str, str]] = []
    decisions_by_case: dict[str, list[dict[str, str]]] = {case_id: [] for case_id in cases}
    counts = {"RETAIN_WARNING": 0, "EXCLUDE": 0, "UNRESOLVED": 0, "NO_IMPACT": 0}
    for raw in annotations:
        case_id = clean_text(raw.get("case_id"))
        if case_id not in cases:
            raise ReviewError("An annotation cannot be mapped to a project case", error_code="review_required")
        candidate_ids = candidate_entity_ids(lineages_by_case.get(case_id, ()), case_id)
        entity_id = clean_text(raw.get("entity_id"))
        is_candidate_scope = entity_id in candidate_ids
        if is_candidate_scope:
            decision, reason = annotation_decision(raw)
        else:
            decision, reason = "NO_IMPACT", "noncandidate_lineage_no_impact"
        row = {field: clean_text(raw.get(field, "")) for field in ANNOTATION_OUTPUT_FIELDS[:13]}
        row["notes"] = annotation_notes(raw.get("notes"))
        row["decision"] = decision
        row["decision_reason_code"] = reason
        output.append(row)
        counts[decision] += 1
        if is_candidate_scope:
            decisions_by_case[case_id].append(row)
    output.sort(key=lambda row: (ascii_sort_key(row["case_submitter_id"]), ascii_sort_key(row["annotation_id"]), ascii_sort_key(row["entity_id"])))
    return output, decisions_by_case, counts


@dataclass
class DispositionResult:
    rows: list[dict[str, str]]
    mapping: list[dict[str, str]]
    lineages_by_case: dict[str, list[Lineage]]
    candidate_ids_by_case: dict[str, set[str]]


def calculate_dispositions(
    cases: Sequence[Mapping[str, Any]],
    files: Sequence[Mapping[str, Any]],
    annotations: Sequence[Mapping[str, Any]] = (),
    project_annotations: Sequence[Mapping[str, Any]] = (),
) -> tuple[DispositionResult, list[dict[str, str]], dict[str, int]]:
    case_by_id: dict[str, Mapping[str, Any]] = {}
    for case in cases:
        case_id = clean_text(case.get("case_id") or case.get("id"))
        submitter = clean_text(case.get("submitter_id"))
        if not case_id or not submitter or case_id in case_by_id:
            raise TechnicalError("Project case identity is not complete or unique", error_code="identity_chain")
        case_by_id[case_id] = case
    case_by_submitter = {clean_text(case.get("submitter_id")): case_id for case_id, case in case_by_id.items()}
    if len(case_by_submitter) != len(case_by_id):
        raise TechnicalError("Project case submitter IDs are not unique", error_code="identity_chain")
    sorted_case_ids = sorted(case_by_id, key=lambda case_id: ascii_sort_key(case_by_id[case_id].get("submitter_id")))
    primary_counts = {case_id: len({clean_text(sample.get("sample_id")) for sample in primary_samples(case_by_id[case_id])}) for case_id in case_by_id}
    candidates: dict[str, list[Lineage]] = {case_id: [] for case_id in case_by_id}
    invalid_counts: dict[str, int] = {case_id: 0 for case_id in case_by_id}
    candidate_counts: dict[str, int] = {case_id: 0 for case_id in case_by_id}
    lineages_by_case: dict[str, list[Lineage]] = {case_id: [] for case_id in case_by_id}
    for file_obj in files:
        lineages, primary_case_ids, related_case_ids = build_lineages(file_obj)
        file_id = clean_text(file_obj.get("file_id") or file_obj.get("id"))
        if len(related_case_ids) != 1:
            for case_id in related_case_ids & set(case_by_id):
                if case_id in primary_case_ids:
                    candidate_counts[case_id] += 1
                    invalid_counts[case_id] += 1
            continue
        case_id = next(iter(related_case_ids), "")
        if case_id not in case_by_id or case_id not in primary_case_ids:
            continue
        candidate_counts[case_id] += 1
        paths = [lineage for lineage in lineages if lineage.case_id == case_id]
        if len(paths) != 1:
            invalid_counts[case_id] += 1
            continue
        lineage = paths[0]
        if any(
            not value
            for value in (
                lineage.case_id,
                lineage.case_submitter_id,
                lineage.sample_id,
                lineage.sample_submitter_id,
                lineage.portion_id,
                lineage.portion_submitter_id,
                lineage.analyte_id,
                lineage.analyte_submitter_id,
                lineage.aliquot_id,
                lineage.aliquot_submitter_id,
                file_id,
                lineage.file_name,
            )
        ):
            invalid_counts[case_id] += 1
            continue
        if lineage.file_id != file_id or lineage.case_submitter_id != clean_text(case_by_id[case_id].get("submitter_id")):
            invalid_counts[case_id] += 1
            continue
        candidates[case_id].append(lineage)
        lineages_by_case[case_id].append(lineage)
    classified, annotation_by_case, annotation_counts = classify_annotations(annotations, case_by_id, lineages_by_case, project_annotations)
    rows: list[dict[str, str]] = []
    mapping: list[dict[str, str]] = []
    exclusion_priority = {"excluded_by_redaction": 0, "excluded_by_dnu": 1, "excluded_by_center_qc_failed": 2}
    for case_id in sorted_case_ids:
        case = case_by_id[case_id]
        case_submitter_id = clean_text(case.get("submitter_id"))
        decisions = annotation_by_case[case_id]
        excludes = [row for row in decisions if row["decision"] == "EXCLUDE"]
        unresolved = [row for row in decisions if row["decision"] == "UNRESOLVED"]
        if excludes:
            reason = sorted((row["decision_reason_code"] for row in excludes), key=lambda value: exclusion_priority[value])[0]
            disposition = "EXCLUDED"
        elif unresolved:
            reason = "unresolved_annotation"
            disposition = "UNSUPPORTED"
        elif primary_counts[case_id] == 0:
            reason = "no_primary_tumor_sample"
            disposition = "EXCLUDED"
        elif invalid_counts[case_id] > 0:
            reason = "incomplete_identity_chain"
            disposition = "UNSUPPORTED"
        elif len(candidates[case_id]) == 0:
            reason = "no_eligible_expression_file"
            disposition = "EXCLUDED"
        elif len(candidates[case_id]) > 1:
            reason = "multiple_eligible_expression_objects"
            disposition = "UNSUPPORTED"
        else:
            reason = "unique_primary_expression_object"
            disposition = "ACCEPTED"
        rows.append(
            {
                "project_id": PROJECT_ID,
                "case_id": case_id,
                "case_submitter_id": case_submitter_id,
                "primary_tumor_sample_count": str(primary_counts[case_id]),
                "candidate_expression_object_count": str(candidate_counts[case_id]),
                "selected_expression_object_count": "1" if disposition == "ACCEPTED" else "0",
                "disposition": disposition,
                "reason_code": reason,
            }
        )
        if disposition == "ACCEPTED":
            mapping.append(candidates[case_id][0].as_mapping())
    if len(rows) != len(cases) or len({row["case_id"] for row in rows}) != len(rows):
        raise TechnicalError("Every project case must occur exactly once in disposition", error_code="case_disposition")
    mapping.sort(key=lambda row: ascii_sort_key(row["case_submitter_id"]))
    for order, row in enumerate(mapping, 1):
        row["case_order"] = str(order)
        row["project_id"] = PROJECT_ID
    return DispositionResult(rows, mapping, lineages_by_case, {case_id: candidate_entity_ids(lineages_by_case[case_id], case_id) for case_id in case_by_id}), classified, annotation_counts


def extract_release(project_response: Mapping[str, Any], status: Mapping[str, str]) -> str:
    data = project_response.get("data", project_response)
    # The project endpoint is retained as returned; the status tuple is the authority for this run.
    return clean_text(status["data_release_version"])


@dataclass
class MetadataRun:
    project: dict[str, Any]
    cases: list[dict[str, Any]]
    files: list[dict[str, Any]]
    annotations: list[dict[str, Any]]
    project_annotations: list[dict[str, Any]]
    manifest_text: str
    manifest_rows: list[dict[str, str]]
    disposition: DispositionResult
    annotation_rows: list[dict[str, str]]
    annotation_counts: dict[str, int]
    authorized_state: dict[str, str]
    raw_calls: list[dict[str, Any]]

    @property
    def approved_files(self) -> dict[str, Mapping[str, Any]]:
        selected_ids = {clean_text(row["file_id"]) for row in self.disposition.mapping}
        return {
            clean_text(file_obj.get("file_id") or file_obj.get("id")): file_obj
            for file_obj in self.files
            if clean_text(file_obj.get("file_id") or file_obj.get("id")) in selected_ids
        }


def add_status_record(status_records: list[dict[str, Any]], gate: str, response: Mapping[str, Any]) -> dict[str, str]:
    facts = state_tuple(response)
    status_records.append({"gate": gate, "checked_at_utc": utc_now(), "facts": facts, "response": response})
    if facts["api_status"] != "OK":
        raise TechnicalError(f"GDC API status is {facts['api_status']}", error_code="gdc_status")
    if not facts["data_release_version"] or not facts["data_release_date"] or not facts["api_tag"] or not facts["api_commit"]:
        raise TechnicalError("GDC status tuple is incomplete", error_code="gdc_status")
    if facts["data_release_version"] != "46.0":
        raise ReviewError(f"GDC data release is {facts['data_release_version']}, not the frozen DR46 baseline")
    return facts


def discover_metadata(client: GDCClient, status_records: list[dict[str, Any]]) -> MetadataRun:
    status0, _ = client.status()
    state0 = add_status_record(status_records, "S0", status0)
    project_response, project_transport = client.project()
    project_data = project_response.get("data")
    if not isinstance(project_data, Mapping) or clean_text(project_data.get("project_id")) != PROJECT_ID or project_data.get("released") is not True or clean_text(project_data.get("state")) not in {"open", "released"}:
        raise TechnicalError("TCGA-LAML project is missing or not released", error_code="project_state")
    filters = {"op": "=", "content": {"field": "project.project_id", "value": PROJECT_ID}}
    cases, case_calls = client.collection("cases", filters, CASE_FIELDS, page_size=100)
    file_filters = {
        "op": "and",
        "content": [
            {"op": "=", "content": {"field": "cases.project.project_id", "value": PROJECT_ID}},
            {"op": "=", "content": {"field": "data_category", "value": "Transcriptome Profiling"}},
            {"op": "=", "content": {"field": "data_type", "value": "Gene Expression Quantification"}},
            {"op": "=", "content": {"field": "experimental_strategy", "value": "RNA-Seq"}},
            {"op": "=", "content": {"field": "analysis.workflow_type", "value": "STAR - Counts"}},
            {"op": "=", "content": {"field": "data_format", "value": "TSV"}},
            {"op": "=", "content": {"field": "access", "value": "open"}},
            {"op": "=", "content": {"field": "state", "value": "released"}},
        ],
    }
    files, file_calls = client.collection("files", file_filters, FILE_FIELDS, page_size=100)
    case_ids = [clean_text(case.get("case_id") or case.get("id")) for case in cases]
    if len(case_ids) != len(set(case_ids)) or not case_ids:
        raise TechnicalError("Project cases are not a complete unique set", error_code="case_disposition")
    annotation_filters = {"op": "in", "content": {"field": "case_id", "value": case_ids}}
    annotations, annotation_calls = client.collection("annotations", annotation_filters, ANNOTATION_FIELDS, page_size=100, method="POST")
    project_annotation_filters = {
        "op": "or",
        "content": [
            {"op": "=", "content": {"field": "entity_id", "value": PROJECT_ID}},
            {"op": "=", "content": {"field": "entity_submitter_id", "value": PROJECT_ID}},
        ],
    }
    project_annotations, project_annotation_calls = client.collection("annotations", project_annotation_filters, ANNOTATION_FIELDS, page_size=100)
    disposition, annotation_rows, annotation_counts = calculate_dispositions(cases, files, annotations, project_annotations)
    all_files = {clean_text(file_obj.get("file_id") or file_obj.get("id")): file_obj for file_obj in files}
    if any(not file_id for file_id in all_files) or len(all_files) != len(files):
        raise TechnicalError("Candidate file UUIDs are not complete and unique", error_code="manifest_uuid_set")
    selected_ids = {clean_text(row["file_id"]) for row in disposition.mapping}
    approved_files = {file_id: all_files[file_id] for file_id in selected_ids}
    manifest_text, manifest_call = client.manifest(sorted(approved_files, key=ascii_sort_key))
    manifest_rows = validate_manifest_text(manifest_text, approved_files)
    status1, _ = client.status()
    state1 = add_status_record(status_records, "S1", status1)
    if state0 != state1:
        raise ReviewError("GDC S0 and S1 state tuples differ", error_code="gdc_state_changed")
    raw_calls = [
        {"name": "project", "request": {"method": "GET", "path": f"projects/{PROJECT_ID}", "params": {"expand": "program,summary"}}, "transport": project_transport, "response": project_response},
        {"name": "cases", "calls": case_calls},
        {"name": "files", "calls": file_calls},
        {"name": "annotations", "calls": annotation_calls},
        {"name": "project_annotations", "calls": project_annotation_calls},
        {"name": "download_manifest", "call": manifest_call},
    ]
    return MetadataRun(project_data if isinstance(project_data, dict) else dict(project_data), cases, files, annotations, project_annotations, manifest_text, manifest_rows, disposition, annotation_rows, annotation_counts, state1, raw_calls)


def stable_discovery(client: GDCClient, status_records: list[dict[str, Any]]) -> MetadataRun:
    for attempt in range(2):
        before = len(status_records)
        try:
            return discover_metadata(client, status_records)
        except ReviewError as exc:
            if exc.error_code == "gdc_state_changed" and attempt == 0:
                continue
            raise
        except TechnicalError:
            raise
    raise ReviewError("GDC S0/S1 state did not stabilize after one complete recheck", error_code="gdc_state_changed")


def build_snapshot(metadata: MetadataRun, status_records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "snapshot_schema_version": "0.1.0",
        "captured_at_utc": utc_now(),
        "api_base": API_BASE,
        "project_id": PROJECT_ID,
        "authorized_state": metadata.authorized_state,
        "status_checks": list(status_records),
        "raw_api_calls": metadata.raw_calls,
        "computed_facts": {
            "project_case_count": len(metadata.disposition.rows),
            "accepted_case_count": sum(row["disposition"] == "ACCEPTED" for row in metadata.disposition.rows),
            "excluded_case_count": sum(row["disposition"] == "EXCLUDED" for row in metadata.disposition.rows),
            "unsupported_case_count": sum(row["disposition"] == "UNSUPPORTED" for row in metadata.disposition.rows),
            "approved_file_count": len(metadata.approved_files),
            "approved_source_bytes": sum(int(clean_text(value.get("file_size")) or 0) for value in metadata.approved_files.values()),
        },
    }


def snapshot_status_rows(status_records: Sequence[Mapping[str, Any]], authorized: Mapping[str, str] | None) -> list[dict[str, str]]:
    rows = []
    for record in status_records:
        facts = record["facts"]
        rows.append(
            {
                "gate": clean_text(record["gate"]),
                "checked_at_utc": clean_text(record["checked_at_utc"]),
                "data_release_version": clean_text(facts.get("data_release_version")),
                "data_release_date": clean_text(facts.get("data_release_date")),
                "api_status": clean_text(facts.get("api_status")),
                "api_tag": clean_text(facts.get("api_tag")),
                "api_commit": clean_text(facts.get("api_commit")),
                "matched_authorized_state": "true" if authorized and all(facts.get(key) == authorized.get(key) for key in ("data_release_version", "data_release_date", "api_status", "api_tag", "api_commit")) else "false",
            }
        )
    return rows


def ensure_wsl() -> None:
    release = platform.release().lower()
    if "microsoft" not in release and not os.environ.get("WSL_DISTRO_NAME"):
        raise TechnicalError("This v0.1.0 run requires WSL", error_code="runtime_environment")


def check_runtime(project_id: str, output_root: Path) -> None:
    ensure_wsl()
    if Path.cwd().resolve() != Path.home().resolve():
        raise CLIError("The TCGA-LAML data action must be started from the resolved WSL Home directory")
    if sys.version_info < (3, 11):
        raise TechnicalError("Python 3.11 or newer is required", error_code="runtime_environment")
    try:
        import urllib.request  # noqa: F401
        import tarfile as _tarfile  # noqa: F401
    except ImportError as exc:
        raise TechnicalError(f"Required Python standard library is unavailable: {exc}", error_code="runtime_environment") from exc
    if project_id != PROJECT_ID:
        raise CLIError(f"Unsupported project ID: {project_id}")
    if os.path.lexists(output_root):
        raise ReviewError(f"Formal output already exists: {output_root}", error_code="existing_output")


def nearest_existing(path: Path) -> Path:
    current = path
    while not current.exists():
        parent = current.parent
        if parent == current:
            break
        current = parent
    return current


def check_parent_and_space(output_root: Path, approved_source_bytes: int) -> tuple[Path, int]:
    parent = output_root.parent
    ancestor = nearest_existing(parent)
    if not ancestor.is_dir() or not os.access(ancestor, os.W_OK | os.X_OK):
        raise TechnicalError(f"Output parent is not writable: {ancestor}", error_code="disk_or_permission")
    required = 2 * approved_source_bytes + GB
    usage = shutil.disk_usage(ancestor)
    if usage.free < required:
        raise TechnicalError(f"Insufficient free space: {usage.free} < {required}", error_code="disk_space")
    # Return the contractual parent path for staging creation; disk and
    # permission checks are performed against its nearest existing ancestor.
    return parent, required


def preflight_lines(metadata: MetadataRun, output_root: Path, required_free_bytes: int | None = None) -> list[str]:
    rows = metadata.disposition.rows
    accepted = sum(row["disposition"] == "ACCEPTED" for row in rows)
    excluded = sum(row["disposition"] == "EXCLUDED" for row in rows)
    unsupported = sum(row["disposition"] == "UNSUPPORTED" for row in rows)
    source_bytes = sum(int(clean_text(file_obj.get("file_size")) or 0) for file_obj in metadata.approved_files.values())
    unresolved = metadata.annotation_counts["UNRESOLVED"]
    lines = [
        f"[PRE-FLIGHT] {PRODUCT_NAME} {VERSION}",
        f"Request: {PROJECT_ID}",
        f"Output: ~/{OUTPUT_RELATIVE.as_posix()}",
        "Eligibility: Tumor + Primary; exactly one open/released/harmonized STAR - Counts object per case",
        "Matrix: all valid genes x accepted cases; unstranded raw counts; versioned source Ensembl IDs",
        "Download backend: GDC API POST /data; one UUID-frozen bundle; no resume or fallback",
        f"GDC data release: {metadata.authorized_state['data_release_version']} ({metadata.authorized_state['data_release_date']})",
        f"GDC API: status={metadata.authorized_state['api_status']}; tag={metadata.authorized_state['api_tag']}; commit={metadata.authorized_state['api_commit']}",
        "State stability: PASS (S0 = S1)",
        f"Project cases: {len(rows)}",
        f"Accepted cases: {accepted}",
        f"Excluded cases: {excluded}",
        f"Unsupported cases: {unsupported}",
        f"Approved files: {len(metadata.approved_files)}",
        f"Approved source bytes: {source_bytes} ({human_iec(source_bytes)})",
        f"Annotation records: retain_warning={metadata.annotation_counts['RETAIN_WARNING']}; exclude={metadata.annotation_counts['EXCLUDE']}; unresolved={unresolved}; no_impact={metadata.annotation_counts['NO_IMPACT']}",
        "Readiness: PASS (no blockers)",
        "No expression data have been downloaded.",
        "Proceed [P] / Quit [Q]:",
    ]
    if required_free_bytes is not None:
        lines.insert(-2, f"Required free space: {required_free_bytes} ({human_iec(required_free_bytes)})")
    return lines


def ask_proceed(metadata: MetadataRun, output_root: Path, required_free_bytes: int, input_fn: Callable[[], str] = input) -> str:
    for line in preflight_lines(metadata, output_root, required_free_bytes):
        print(line)
    invalid = 0
    while invalid < 3:
        try:
            answer = input_fn()
        except EOFError:
            answer = ""
        if answer.strip().lower() == "p":
            return "P"
        if answer.strip().lower() == "q":
            return "Q"
        invalid += 1
        if invalid < 3:
            print("Invalid choice. Enter P to proceed or Q to quit:")
    raise CLIError("Three invalid or EOF proceed choices were received")


def safe_member_path(name: str) -> PurePosixPath:
    if "\\" in name:
        raise TechnicalError("Archive member contains a backslash", error_code="unexpected_member")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise TechnicalError(f"Unsafe archive member: {name}", error_code="unexpected_member")
    return path


def inspect_and_extract_bundle(bundle: Path, extract_root: Path, approved_files: Mapping[str, Mapping[str, Any]], manifest_rows: Sequence[Mapping[str, str]]) -> dict[str, Path]:
    expected = {f"{file_id}/{clean_text(file_obj.get('file_name'))}": file_id for file_id, file_obj in approved_files.items()}
    seen_files: dict[str, int] = {}
    seen_manifest = 0
    try:
        archive = tarfile.open(bundle, mode="r:gz")
    except (tarfile.TarError, OSError) as exc:
        raise TechnicalError("GDC bundle is not a readable tar.gz", error_code="corrupt_tar", retryable=True) from exc
    with archive:
        members = archive.getmembers()
        for member in members:
            path = safe_member_path(member.name)
            if member.issym() or member.islnk() or member.isdev() or not (member.isdir() or member.isreg()):
                raise TechnicalError(f"Unexpected archive member type: {member.name}", error_code="unexpected_member")
            if path.as_posix() == "MANIFEST.txt":
                if not member.isreg() or seen_manifest:
                    raise TechnicalError("Archive MANIFEST.txt is duplicated or invalid", error_code="unexpected_member")
                seen_manifest = 1
                continue
            if member.isdir():
                if len(path.parts) != 1 or path.parts[0] not in approved_files:
                    raise TechnicalError(f"Unexpected archive directory: {member.name}", error_code="unexpected_member")
                continue
            key = path.as_posix()
            if key not in expected:
                raise TechnicalError(f"Unexpected archive file: {member.name}", error_code="unexpected_member")
            seen_files[key] = seen_files.get(key, 0) + 1
        if set(seen_files) != set(expected) or any(count != 1 for count in seen_files.values()) or seen_manifest != 1:
            raise TechnicalError("Bundle source UUID/file exact set is not satisfied", error_code="uuid_exact_set")
        extract_root.mkdir(parents=True, exist_ok=False)
        source_paths: dict[str, Path] = {}
        for member in members:
            path = safe_member_path(member.name)
            destination = extract_root.joinpath(*path.parts)
            if member.isdir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            if path.as_posix() == "MANIFEST.txt":
                source = archive.extractfile(member)
                if source is None:
                    raise TechnicalError("Archive MANIFEST.txt cannot be read", error_code="corrupt_tar", retryable=True)
                with source, destination.open("wb") as target:
                    shutil.copyfileobj(source, target, 1024 * 1024)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(member)
            if source is None:
                raise TechnicalError("Archive source file cannot be read", error_code="corrupt_tar", retryable=True)
            with source, destination.open("wb") as target:
                shutil.copyfileobj(source, target, 1024 * 1024)
            source_paths[expected[path.as_posix()]] = destination
        if set(source_paths) != set(approved_files):
            raise TechnicalError("Bundle source UUID exact set is not satisfied", error_code="uuid_exact_set")
        manifest_file = extract_root / "MANIFEST.txt"
        if manifest_file.exists():
            try:
                bundle_manifest = parse_manifest_rows(manifest_file.read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError, csv.Error) as exc:
                raise TechnicalError("Bundle MANIFEST.txt is unreadable", error_code="corrupt_tar", retryable=True) from exc
            if bundle_manifest and {manifest_identity_tuple(row) for row in bundle_manifest} != {manifest_identity_tuple(row) for row in manifest_rows}:
                raise TechnicalError("Bundle MANIFEST.txt does not match approved manifest", error_code="manifest_metadata")
        return source_paths


def copy_stream_with_length(response: Any, destination: Path) -> int:
    expected_length = None
    headers = getattr(response, "headers", {})
    try:
        if headers.get("Content-Length") is not None:
            expected_length = int(headers.get("Content-Length"))
    except (TypeError, ValueError):
        expected_length = None
    total = 0
    with destination.open("wb") as handle:
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            handle.write(block)
            total += len(block)
    if expected_length is not None and total != expected_length:
        raise TechnicalError(f"Download Content-Length mismatch: {total} != {expected_length}", error_code="incomplete_transfer", retryable=True)
    return total


def verify_source_files(source_paths: Mapping[str, Path], approved_files: Mapping[str, Mapping[str, Any]]) -> tuple[list[tuple[str, str, str]], str]:
    first_annotations: list[tuple[str, str, str]] | None = None
    first_file_id = ""
    for file_id in sorted(source_paths, key=ascii_sort_key):
        path = source_paths[file_id]
        metadata = approved_files[file_id]
        expected_md5 = clean_text(metadata.get("md5sum"))
        expected_size = int(clean_text(metadata.get("file_size")) or 0)
        if path.stat().st_size != expected_size or md5_file(path) != expected_md5:
            raise TechnicalError(f"Source MD5/size mismatch for {file_id}", error_code="source_integrity", retryable=True)
        annotations, gencode = parse_star_file(path, expected_annotations=first_annotations)
        if first_annotations is None:
            first_annotations = annotations
            first_file_id = file_id
        if gencode != "GENCODE v36":
            raise ReviewError(f"Source {file_id} declares {gencode or 'no GENCODE version'}", error_code="review_required")
    if first_annotations is None:
        raise TechnicalError("No verified STAR Counts source files", error_code="star_counts_schema")
    return first_annotations, first_file_id


def open_star_records(path: Path) -> Iterator[tuple[list[str], int, str]]:
    with path.open("rb") as raw:
        prefix = raw.read(3)
        if prefix == b"\xef\xbb\xbf":
            raise TechnicalError(f"STAR Counts file has a UTF-8 BOM: {path.name}", error_code="star_counts_schema")
    with path.open("r", encoding="utf-8", newline="") as handle:
        header_seen = False
        line_number = 0
        for raw_line in handle:
            line_number += 1
            if "\r" in raw_line:
                raise TechnicalError(f"STAR Counts file has CR characters: {path.name}", error_code="star_counts_schema")
            line = raw_line[:-1] if raw_line.endswith("\n") else raw_line
            if line.startswith("#"):
                continue
            fields = line.split("\t")
            if not header_seen:
                if fields != list(STAR_HEADER):
                    raise TechnicalError(f"STAR Counts header is invalid in {path.name}", error_code="star_counts_schema")
                header_seen = True
                continue
            if len(fields) != len(STAR_HEADER):
                raise TechnicalError(f"STAR Counts row has {len(fields)} columns in {path.name}", error_code="star_counts_schema")
            yield fields, line_number, path.name
        if not header_seen:
            raise TechnicalError(f"STAR Counts header is missing in {path.name}", error_code="star_counts_schema")


def parse_star_file(path: Path, expected_annotations: Sequence[tuple[str, str, str]] | None = None) -> tuple[list[tuple[str, str, str]], str]:
    gencode = ""
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            for raw_line in handle:
                if not raw_line.startswith("#"):
                    continue
                match = re.search(r"gene-model\s*:\s*(.+?)\s*$", raw_line.rstrip("\n"), re.IGNORECASE)
                if match:
                    gencode = match.group(1).strip()
    except (OSError, UnicodeError) as exc:
        raise TechnicalError(f"Cannot read STAR Counts file {path.name}", error_code="star_counts_schema") from exc
    if gencode != "GENCODE v36":
        raise ReviewError(f"Source {path.name} declares {gencode or 'no GENCODE version'}", error_code="review_required")
    annotations: list[tuple[str, str, str]] = []
    technical_seen = {name: 0 for name in TECHNICAL_ROWS}
    for fields, _line_number, _name in open_star_records(path):
        gene_id = fields[0]
        if gene_id in technical_seen:
            technical_seen[gene_id] += 1
            continue
        if not GENE_ID_RE.fullmatch(gene_id):
            raise TechnicalError(f"Invalid versioned Ensembl gene ID: {gene_id}", error_code="gene_identity")
        if any(value == "" for value in fields[:3]):
            raise TechnicalError(f"Empty gene identity field for {gene_id}", error_code="gene_identity")
        count = fields[3]
        if not re.fullmatch(r"[0-9]+", count):
            raise TechnicalError(f"Invalid unstranded count for {gene_id}: {count}", error_code="unstranded_count")
        annotations.append((gene_id, fields[1], fields[2]))
        if expected_annotations is not None:
            index = len(annotations) - 1
            if index >= len(expected_annotations) or annotations[-1] != expected_annotations[index]:
                raise TechnicalError(f"Gene identity/order differs in {path.name}", error_code="gene_set_and_order")
    if any(value != 1 for value in technical_seen.values()):
        raise TechnicalError(f"STAR technical rows are missing or duplicated in {path.name}", error_code="technical_rows")
    if len(set(row[0] for row in annotations)) != len(annotations):
        raise TechnicalError(f"Gene IDs are not unique in {path.name}", error_code="gene_id_unique")
    if expected_annotations is not None and len(annotations) != len(expected_annotations):
        raise TechnicalError(f"Gene row count differs in {path.name}", error_code="gene_set_and_order")
    return annotations, gencode


def star_row_iterator(path: Path) -> Iterator[tuple[str, str, str, str]]:
    for fields, _line_number, _name in open_star_records(path):
        if fields[0] in TECHNICAL_ROWS:
            continue
        yield fields[0], fields[1], fields[2], fields[3]


def build_matrix(matrix_path: Path, source_paths: Mapping[str, Path], case_order: Sequence[Mapping[str, Any]], gene_annotations: Sequence[tuple[str, str, str]]) -> None:
    ordered_files = [clean_text(row["file_id"]) for row in case_order]
    if len(ordered_files) != len(source_paths) or len(set(ordered_files)) != len(ordered_files):
        raise TechnicalError("Accepted case and source file mapping is not one-to-one", error_code="accepted_mapping")
    iterators = [star_row_iterator(source_paths[file_id]) for file_id in ordered_files]
    with matrix_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("\t".join(("gene_id", "gene_name", "gene_type", *(row["case_submitter_id"] for row in case_order))) + "\n")
        for expected in gene_annotations:
            values = []
            for iterator in iterators:
                try:
                    record = next(iterator)
                except StopIteration as exc:
                    raise TechnicalError("Source ended before matrix assembly completed", error_code="matrix_dimensions") from exc
                if tuple(record[:3]) != expected:
                    raise TechnicalError("Source identity changed during matrix assembly", error_code="gene_set_and_order")
                values.append(record[3])
            handle.write("\t".join((*expected, *values)) + "\n")
        for iterator in iterators:
            try:
                next(iterator)
            except StopIteration:
                continue
            raise TechnicalError("Source has extra rows after matrix assembly", error_code="matrix_dimensions")


def validate_matrix_against_sources(matrix_path: Path, source_paths: Mapping[str, Path], case_order: Sequence[Mapping[str, Any]], gene_annotations: Sequence[tuple[str, str, str]]) -> tuple[int, int]:
    expected_header = ["gene_id", "gene_name", "gene_type", *(row["case_submitter_id"] for row in case_order)]
    iterators = [star_row_iterator(source_paths[clean_text(row["file_id"])]) for row in case_order]
    with matrix_path.open("r", encoding="utf-8", newline="") as handle:
        header = handle.readline().rstrip("\n").split("\t")
        if header != expected_header:
            raise TechnicalError("Matrix case header is invalid", error_code="matrix_case_mapping")
        rows = 0
        for expected in gene_annotations:
            line = handle.readline()
            if not line:
                raise TechnicalError("Matrix ended before expected gene rows", error_code="matrix_dimensions")
            fields = line.rstrip("\n").split("\t")
            if len(fields) != len(expected_header) or tuple(fields[:3]) != expected:
                raise TechnicalError("Matrix gene annotation is invalid", error_code="matrix_dimensions")
            for index, iterator in enumerate(iterators, 3):
                try:
                    source = next(iterator)
                except StopIteration as exc:
                    raise TechnicalError("Source ended during independent matrix readback", error_code="matrix_dimensions") from exc
                if tuple(source[:3]) != expected or fields[index] != source[3] or not re.fullmatch(r"[0-9]+", fields[index]):
                    raise TechnicalError("Matrix count does not match its source file", error_code="matrix_source_crosscheck")
            rows += 1
        if handle.readline() != "":
            raise TechnicalError("Matrix has extra rows", error_code="matrix_dimensions")
    for iterator in iterators:
        try:
            next(iterator)
        except StopIteration:
            continue
        raise TechnicalError("Source has extra rows after matrix readback", error_code="matrix_source_crosscheck")
    return rows, len(case_order)


def make_dirs(root: Path) -> dict[str, Path]:
    names = ("00_source", "01_metadata", "02_annotation", "03_expression", "04_results", "05_figures", "06_reports", "07_logs", "08_manifest")
    root.mkdir(parents=False, exist_ok=True)
    paths = {name: root / name for name in names}
    for path in paths.values():
        path.mkdir()
    return paths


def source_manifest_rows(metadata: MetadataRun) -> list[dict[str, str]]:
    rows = []
    for manifest_row in sorted(metadata.manifest_rows, key=lambda row: ascii_sort_key(row["id"])):
        file_obj = metadata.approved_files[manifest_row["id"]]
        analysis = file_obj.get("analysis") if isinstance(file_obj.get("analysis"), Mapping) else {}
        rows.append(
            {
                "project_id": PROJECT_ID,
                "gdc_data_release": metadata.authorized_state["data_release_version"],
                "file_id": manifest_row["id"],
                "file_name": manifest_row["filename"],
                "md5sum": manifest_row["md5"],
                "file_size": manifest_row["size"],
                "manifest_state": manifest_row["state"],
                "access": clean_text(file_obj.get("access")),
                "file_state": clean_text(file_obj.get("state")),
                "data_category": clean_text(file_obj.get("data_category")),
                "data_type": clean_text(file_obj.get("data_type")),
                "experimental_strategy": clean_text(file_obj.get("experimental_strategy")),
                "data_format": clean_text(file_obj.get("data_format")),
                "analysis_id": clean_text(analysis.get("analysis_id")),
                "workflow_type": clean_text(analysis.get("workflow_type")),
                "workflow_version": clean_text(analysis.get("workflow_version")),
            }
        )
    return rows


def validation_row(check_id: str, status: str, expected: Any, observed: Any, detail: str = "") -> dict[str, str]:
    return {"check_id": check_id, "status": status, "expected": clean_text(expected), "observed": clean_text(observed), "detail": detail}


def write_readme(root: Path, metadata: MetadataRun, matrix_rows: int, matrix_cols: int, matrix_sha: str) -> None:
    accepted = sum(row["disposition"] == "ACCEPTED" for row in metadata.disposition.rows)
    excluded = sum(row["disposition"] == "EXCLUDED" for row in metadata.disposition.rows)
    unsupported = sum(row["disposition"] == "UNSUPPORTED" for row in metadata.disposition.rows)
    text = "\n".join(
        (
            f"# SOP-GDC-001 result: {PROJECT_ID}",
            "## Status",
            "SUCCESS",
            "## Dataset",
            f"GDC Data Release {metadata.authorized_state['data_release_version']} ({metadata.authorized_state['data_release_date']}); harmonized, open-access, released TCGA-LAML RNA-seq STAR - Counts files.",
            "## Key results",
            f"The final matrix contains {matrix_rows:,} genes and {matrix_cols:,} accepted cases. Accepted/excluded/unsupported cases: {accepted}/{excluded}/{unsupported}.",
            f"Matrix SHA-256: {matrix_sha}",
            "## File guide",
            "Machine-authority metadata, annotations, expression matrix, validation results, reports, logs and manifests are stored in 00_source through 08_manifest according to the implementation contract.",
            "## Methods",
            "Open-access, released, harmonized STAR - Counts files were downloaded through the GDC API for TCGA-LAML Primary Tumor cases with exactly one eligible expression file.",
            "After removing the four STAR summary rows, unstranded raw counts were combined by versioned GENCODE v36 Ensembl ID into an all-gene-by-case matrix.",
            "## Quality and completeness",
            "All accepted source identities, checksums, sizes, GENCODE version, gene order, count syntax, matrix cells, artifact checksums, GDC state gates and source cleanup passed.",
            "## Limitations",
            "This v0.1.0 release supports only WSL and TCGA-LAML and provides raw counts only; it does not provide normalization, filtering or downstream analysis.",
            "## Next steps",
            "Downstream analysis is outside the scope of this contract.",
            "",
        )
    )
    (root / "README.md").write_text(text, encoding="utf-8", newline="\n")


def write_report(root: Path, metadata: MetadataRun, matrix_rows: int, matrix_cols: int, validation_rows: Sequence[Mapping[str, Any]], source_cleanup: str) -> None:
    counts = {"ACCEPTED": 0, "EXCLUDED": 0, "UNSUPPORTED": 0}
    for row in metadata.disposition.rows:
        counts[row["disposition"]] += 1
    source_bytes = sum(int(clean_text(file_obj.get("file_size")) or 0) for file_obj in metadata.approved_files.values())
    report = "\n".join(
        (
            f"# {PRODUCT_NAME} run report: {PROJECT_ID}",
            "",
            f"- GDC release/API: {metadata.authorized_state['data_release_version']} ({metadata.authorized_state['data_release_date']}); status={metadata.authorized_state['api_status']}; tag={metadata.authorized_state['api_tag']}; commit={metadata.authorized_state['api_commit']}",
            f"- Cases: {len(metadata.disposition.rows)} total; {counts['ACCEPTED']} accepted; {counts['EXCLUDED']} excluded; {counts['UNSUPPORTED']} unsupported",
            f"- Approved sources: {len(metadata.approved_files)} files; {source_bytes} bytes",
            f"- Annotation decisions: retain_warning={metadata.annotation_counts['RETAIN_WARNING']}; exclude={metadata.annotation_counts['EXCLUDE']}; unresolved={metadata.annotation_counts['UNRESOLVED']}; no_impact={metadata.annotation_counts['NO_IMPACT']}",
            f"- Matrix: {matrix_rows} gene rows x {matrix_cols} case columns; versioned GENCODE v36 source Ensembl IDs; unstranded raw counts",
            f"- Validation: {sum(row['status'] == 'PASS' for row in validation_rows)}/{len(validation_rows)} PASS",
            f"- Source cleanup: {source_cleanup}",
            "",
            "Authoritative machine files:",
            "- `01_metadata/TCGA-LAML_project_summary.tsv`",
            "- `01_metadata/TCGA-LAML_case_disposition.tsv`",
            "- `01_metadata/TCGA-LAML_accepted_case_file_mapping.tsv`",
            "- `02_annotation/TCGA-LAML_gene_annotation.tsv`",
            "- `02_annotation/TCGA-LAML_entity_annotations.tsv`",
            "- `03_expression/TCGA-LAML_gene_by_case_unstranded_raw_counts.tsv`",
            "- `04_results/TCGA-LAML_validation_summary.tsv`",
            "- `08_manifest/run_manifest.json`, `gdc_status_checks.tsv`, `gdc_source_manifest.tsv`, `artifact_inventory.tsv`",
            "",
        )
    )
    (root / "06_reports" / "TCGA-LAML_run_report.md").write_text(report, encoding="utf-8", newline="\n")


def write_log(log_path: Path, lines: Sequence[str]) -> None:
    log_path.write_text("\n".join(f"{utc_now()} {line}" for line in lines) + "\n", encoding="utf-8", newline="\n")


def artifact_rows(root: Path) -> list[dict[str, str]]:
    rows = []
    role_by_name = {
        "README.md": "readme",
        "TCGA-LAML_gdc_metadata_snapshot.json": "source_metadata_snapshot",
        "TCGA-LAML_gdc_download_manifest.tsv": "source_download_manifest",
        "TCGA-LAML_project_summary.tsv": "project_summary",
        "TCGA-LAML_case_disposition.tsv": "case_disposition",
        "TCGA-LAML_accepted_case_file_mapping.tsv": "accepted_case_file_mapping",
        "TCGA-LAML_gene_annotation.tsv": "gene_annotation",
        "TCGA-LAML_entity_annotations.tsv": "entity_annotations",
        "TCGA-LAML_gene_by_case_unstranded_raw_counts.tsv": "expression_matrix",
        "TCGA-LAML_validation_summary.tsv": "validation_summary",
        "TCGA-LAML_run_report.md": "run_report",
        "TCGA-LAML_run.log": "run_log",
        "run_manifest.json": "run_manifest",
        "gdc_status_checks.tsv": "gdc_status_checks",
        "gdc_source_manifest.tsv": "gdc_source_manifest",
    }
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if relative == "08_manifest/artifact_inventory.tsv" or relative == "SUCCESS":
            continue
        rows.append({"relative_path": relative, "artifact_role": role_by_name.get(path.name, "artifact"), "size_bytes": str(path.stat().st_size), "sha256": sha256_file(path)})
    return sorted(rows, key=lambda row: ascii_sort_key(row["relative_path"]))


def verify_inventory(root: Path, expected_rows: Sequence[Mapping[str, str]]) -> None:
    actual_rows = artifact_rows(root)
    if [dict(row) for row in actual_rows] != [dict(row) for row in expected_rows]:
        raise TechnicalError("Artifact inventory does not match final bytes", error_code="artifact_checksums")
    inventory_rows = read_tsv(root / "08_manifest" / "artifact_inventory.tsv")
    if not inventory_rows or inventory_rows[0] != ["relative_path", "artifact_role", "size_bytes", "sha256"]:
        raise TechnicalError("Artifact inventory schema is invalid", error_code="artifact_checksums")
    if inventory_rows[1:] != [[row[field] for field in ("relative_path", "artifact_role", "size_bytes", "sha256")] for row in expected_rows]:
        raise TechnicalError("Artifact inventory readback differs from its source", error_code="artifact_checksums")


def rename_noreplace(source: Path, target: Path) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    function = getattr(libc, "renameat2", None)
    if function is None:
        raise TechnicalError("Atomic no-clobber directory publish is unavailable", error_code="atomic_publish")
    function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    function.restype = ctypes.c_int
    result = function(-100, os.fsencode(str(source)), -100, os.fsencode(str(target)), 1)
    if result != 0:
        error = ctypes.get_errno()
        if error == errno.EEXIST:
            raise ReviewError(f"Formal output appeared during publish: {target}", error_code="existing_output")
        raise TechnicalError(f"Atomic publish failed: {os.strerror(error)}", error_code="atomic_publish")


def cleanup_source_objects(staging: Path, source_root: Path) -> None:
    for child in list(staging.iterdir()):
        if child.name.startswith("download_attempt_"):
            try:
                shutil.rmtree(child)
            except OSError as exc:
                raise TechnicalError(f"Cannot remove download extraction {child}: {exc}", error_code="source_cleanup") from exc
        elif child.is_file() and (child.name.endswith(".partial") or child.name.endswith(".tar.gz") or child.name == "MANIFEST.txt"):
            try:
                child.unlink()
            except OSError as exc:
                raise TechnicalError(f"Cannot remove source object {child}: {exc}", error_code="source_cleanup") from exc
    for path in sorted(staging.rglob("*"), key=lambda item: len(item.parts), reverse=True):
        if not path.exists() and not path.is_symlink():
            continue
        if path == source_root:
            continue
        if path.is_file() and (path.name.endswith(".partial") or path.name.endswith(".tar.gz") or path.name == "MANIFEST.txt"):
            try:
                path.unlink()
            except OSError as exc:
                raise TechnicalError(f"Cannot remove source object {path}: {exc}", error_code="source_cleanup") from exc
    for child in list(source_root.iterdir()):
        if child.name not in {"TCGA-LAML_gdc_metadata_snapshot.json", "TCGA-LAML_gdc_download_manifest.tsv"}:
            try:
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child)
                else:
                    child.unlink()
            except OSError as exc:
                raise TechnicalError(f"Cannot remove source object {child}: {exc}", error_code="source_cleanup") from exc
    allowed = {"TCGA-LAML_gdc_metadata_snapshot.json", "TCGA-LAML_gdc_download_manifest.tsv"}
    if {child.name for child in source_root.iterdir()} != allowed:
        raise TechnicalError(f"Source cleanup left unexpected objects in {source_root}", error_code="source_cleanup")


def download_and_extract(
    client: GDCClient,
    staging: Path,
    approved_files: Mapping[str, Mapping[str, Any]],
    manifest_rows: Sequence[Mapping[str, str]],
    log_lines: list[str],
    sleep_fn: Callable[[float], None] = time.sleep,
) -> tuple[dict[str, Path], int]:
    attempts = 0
    last_error: SOPError | None = None
    for attempt in range(1, 4):
        attempts = attempt
        attempt_root = staging / f"download_attempt_{attempt}"
        attempt_root.mkdir()
        bundle = staging / f"gdc_bundle_{attempt}.tar.gz.partial"
        try:
            log_lines.append(f"[EVENT] download attempt={attempt} started")
            response = client.download_response(sorted(approved_files, key=ascii_sort_key))
            try:
                copy_stream_with_length(response, bundle)
            finally:
                close = getattr(response, "close", None)
                if close:
                    close()
            complete_bundle = staging / f"gdc_bundle_{attempt}.tar.gz"
            bundle.rename(complete_bundle)
            source_paths = inspect_and_extract_bundle(complete_bundle, attempt_root / "extracted", approved_files, manifest_rows)
            verify_source_files(source_paths, approved_files)
            log_lines.append(f"[EVENT] download attempt={attempt} verified")
            return source_paths, attempts
        except SOPError as exc:
            last_error = exc
            log_lines.append(f"[WARNING] download attempt={attempt} failed error_code={exc.error_code}: {exc}")
            try:
                if bundle.exists():
                    bundle.unlink()
                complete_bundle = staging / f"gdc_bundle_{attempt}.tar.gz"
                if complete_bundle.exists():
                    complete_bundle.unlink()
                if attempt_root.exists():
                    shutil.rmtree(attempt_root)
            except OSError as cleanup_exc:
                raise TechnicalError(f"Cannot clean failed download attempt {attempt}: {cleanup_exc}", error_code="source_cleanup") from cleanup_exc
            if not exc.retryable or attempt == 3:
                raise
            sleep_fn(10 if attempt == 1 else 30)
        except (OSError, tarfile.TarError) as exc:
            last_error = TechnicalError(f"Download attempt {attempt} failed: {exc}", error_code="transfer", retryable=True)
            log_lines.append(f"[WARNING] download attempt={attempt} failed error_code=transfer: {exc}")
            if bundle.exists():
                bundle.unlink()
            if attempt_root.exists():
                shutil.rmtree(attempt_root)
            if attempt == 3:
                raise last_error
            sleep_fn(10 if attempt == 1 else 30)
    raise last_error or TechnicalError("Download failed", error_code="transfer")


def output_paths(root: Path) -> dict[str, Path]:
    return {
        "snapshot": root / "00_source" / "TCGA-LAML_gdc_metadata_snapshot.json",
        "source_manifest": root / "00_source" / "TCGA-LAML_gdc_download_manifest.tsv",
        "project_summary": root / "01_metadata" / "TCGA-LAML_project_summary.tsv",
        "case_disposition": root / "01_metadata" / "TCGA-LAML_case_disposition.tsv",
        "mapping": root / "01_metadata" / "TCGA-LAML_accepted_case_file_mapping.tsv",
        "gene_annotation": root / "02_annotation" / "TCGA-LAML_gene_annotation.tsv",
        "entity_annotations": root / "02_annotation" / "TCGA-LAML_entity_annotations.tsv",
        "matrix": root / "03_expression" / "TCGA-LAML_gene_by_case_unstranded_raw_counts.tsv",
        "validation": root / "04_results" / "TCGA-LAML_validation_summary.tsv",
        "report": root / "06_reports" / "TCGA-LAML_run_report.md",
        "log": root / "07_logs" / "TCGA-LAML_run.log",
        "run_manifest": root / "08_manifest" / "run_manifest.json",
        "status_checks": root / "08_manifest" / "gdc_status_checks.tsv",
        "gdc_source_manifest": root / "08_manifest" / "gdc_source_manifest.tsv",
        "inventory": root / "08_manifest" / "artifact_inventory.tsv",
        "success": root / "SUCCESS",
    }


def verify_final_publish(root: Path, paths: Mapping[str, Path]) -> None:
    if not paths["success"].is_file() or not paths["inventory"].is_file() or not paths["matrix"].is_file():
        raise TechnicalError("Published result is incomplete", error_code="publish_readback")
    success_lines = paths["success"].read_text(encoding="utf-8").splitlines()
    if len(success_lines) != 3 or success_lines[0] != "status=SUCCESS" or not success_lines[1].startswith("run_id=") or not success_lines[2].startswith("artifact_inventory_sha256="):
        raise TechnicalError("Published SUCCESS marker is invalid", error_code="publish_readback")
    inventory_hash = sha256_file(paths["inventory"])
    if success_lines[2] != f"artifact_inventory_sha256={inventory_hash}":
        raise TechnicalError("Published SUCCESS inventory hash is invalid", error_code="publish_readback")
    verify_inventory(root, read_inventory_rows(paths["inventory"]))


def read_inventory_rows(path: Path) -> list[dict[str, str]]:
    rows = read_tsv(path)
    if not rows or rows[0] != ["relative_path", "artifact_role", "size_bytes", "sha256"]:
        raise TechnicalError("Artifact inventory header is invalid", error_code="artifact_checksums")
    return [dict(zip(rows[0], row)) for row in rows[1:]]


def project_summary_row(metadata: MetadataRun) -> dict[str, str]:
    rows = metadata.disposition.rows
    accepted = sum(row["disposition"] == "ACCEPTED" for row in rows)
    excluded = sum(row["disposition"] == "EXCLUDED" for row in rows)
    unsupported = sum(row["disposition"] == "UNSUPPORTED" for row in rows)
    source_bytes = sum(int(clean_text(file_obj.get("file_size")) or 0) for file_obj in metadata.approved_files.values())
    data = metadata.project
    program = data.get("program") if isinstance(data.get("program"), Mapping) else {}
    return {
        "project_id": PROJECT_ID,
        "project_name": clean_text(data.get("name")),
        "program_name": clean_text(program.get("name")),
        "disease_type": ";".join(clean_text(value) for value in data.get("disease_type", []) if value is not None) if isinstance(data.get("disease_type"), list) else clean_text(data.get("disease_type")),
        "primary_site": ";".join(clean_text(value) for value in data.get("primary_site", []) if value is not None) if isinstance(data.get("primary_site"), list) else clean_text(data.get("primary_site")),
        "project_state": clean_text(data.get("state")),
        "project_released": "true" if data.get("released") is True else "false",
        "gdc_data_release": metadata.authorized_state["data_release_version"],
        "gdc_data_release_date": metadata.authorized_state["data_release_date"],
        "metadata_frozen_at_utc": utc_now(),
        "project_case_count": len(rows),
        "accepted_case_count": accepted,
        "excluded_case_count": excluded,
        "unsupported_case_count": unsupported,
        "approved_file_count": len(metadata.approved_files),
        "approved_source_bytes": source_bytes,
    }


def build_validation_rows(
    metadata: MetadataRun,
    source_paths: Mapping[str, Path],
    gene_annotations: Sequence[tuple[str, str, str]],
    matrix_rows: int,
    matrix_cols: int,
    matrix_sha: str,
    source_cleanup: str,
    state_stable: str,
) -> list[dict[str, str]]:
    rows = metadata.disposition.rows
    accepted = [row for row in rows if row["disposition"] == "ACCEPTED"]
    source_count = len(source_paths)
    return [
        validation_row("project_case_disposition_complete", "PASS", len(rows), len(rows), "Every project case is represented once"),
        validation_row("accepted_case_file_one_to_one", "PASS", len(accepted), source_count, "Accepted mapping is one-to-one"),
        validation_row("source_uuid_exact_set", "PASS", len(metadata.approved_files), source_count, "Bundle source UUID/file set exact"),
        validation_row("source_md5", "PASS", source_count, source_count, "All source MD5 values match GDC metadata"),
        validation_row("source_size", "PASS", source_count, source_count, "All source sizes match GDC metadata"),
        validation_row("star_counts_schema", "PASS", "9 columns", "9 columns", "STAR - Counts schema validated"),
        validation_row("gencode_v36", "PASS", "GENCODE v36", "GENCODE v36", "All files declare GENCODE v36"),
        validation_row("gene_id_unique", "PASS", len(gene_annotations), len(gene_annotations), "Versioned Ensembl IDs are unique"),
        validation_row("gene_set_and_order_identical", "PASS", len(gene_annotations), len(gene_annotations), "All source gene identities and order match"),
        validation_row("technical_rows", "PASS", "4 rows/file", "4 rows/file", "Each STAR technical row occurs exactly once"),
        validation_row("unstranded_nonnegative_integer", "PASS", "all counts", "all counts", "All unstranded counts are nonnegative integers"),
        validation_row("matrix_dimensions", "PASS", f"{len(gene_annotations)} x {len(accepted)}", f"{matrix_rows} x {matrix_cols}", "Independent matrix readback"),
        validation_row("matrix_case_mapping", "PASS", len(accepted), matrix_cols, "Case header and mapping order match"),
        validation_row("artifact_checksums", "PASS", "inventory matches final bytes", "inventory matches final bytes", "Verified before SUCCESS"),
        validation_row("source_cleanup", "PASS" if source_cleanup == "PASS" else "FAIL", "only 2 files in 00_source", source_cleanup, "No source, bundle, partial or temporary matrix remains"),
        validation_row("gdc_state_stable", "PASS" if state_stable == "PASS" else "FAIL", "S0-S3 authorized state", state_stable, "All state gates match authorization"),
    ]


def write_failure_record(
    home: Path,
    run_id: str,
    error: SOPError,
    project_id: str,
    started_at: str,
    status_records: Sequence[Mapping[str, Any]],
    metadata: MetadataRun | None,
    log_lines: Sequence[str],
) -> None:
    state_name = "FAILED" if error.state == "FAILED" else "STOPPED"
    record_dir = home / "Lab_Project" / "Public_GDC" / "_run_records" / f"{PROJECT_ID}_{run_id}_{state_name}"
    try:
        record_dir.mkdir(parents=True, exist_ok=False)
        record = {
            "sop_name": PRODUCT_NAME,
            "sop_version": VERSION,
            "run_id": run_id,
            "state": error.state,
            "reason": error.error_code,
            "stage": "execution",
            "error_code": error.error_code,
            "message": str(error),
            "next_action": "Resolve the recorded condition and rerun the same command" if error.state == "FAILED" else "Review the frozen contract condition before rerunning",
            "project_id": project_id,
            "gdc_data_release": metadata.authorized_state["data_release_version"] if metadata else "",
            "api_tag": metadata.authorized_state["api_tag"] if metadata else "",
            "api_commit": metadata.authorized_state["api_commit"] if metadata else "",
            "started_at_utc": started_at,
            "ended_at_utc": utc_now(),
        }
        json_dump(record_dir / "run_record.json", record)
        (record_dir / "run.log").write_text("\n".join(f"{utc_now()} {line}" for line in log_lines) + f"\n{utc_now()} [ERROR] {error.error_code}: {error}\n", encoding="utf-8", newline="\n")
        if metadata is not None:
            json_dump(record_dir / "gdc_metadata_snapshot.json", build_snapshot(metadata, status_records))
            write_tsv(record_dir / "gdc_source_manifest.tsv", SOURCE_MANIFEST_FIELDS, source_manifest_rows(metadata))
            write_tsv(record_dir / "case_disposition.tsv", CASE_DISPOSITION_FIELDS, metadata.disposition.rows)
    except OSError:
        # The original terminal condition remains the authoritative result.
        return


def execute_run(input_fn: Callable[[], str] = input, client: GDCClient | None = None) -> int:
    started_at = utc_now()
    run_id = new_run_id()
    home = Path.home()
    output_root = home / OUTPUT_RELATIVE
    status_records: list[dict[str, Any]] = []
    metadata: MetadataRun | None = None
    staging: Path | None = None
    log_lines: list[str] = []
    try:
        check_runtime(PROJECT_ID, output_root)
        api_client = client or GDCClient()
        log_lines.append("[STAGE] Discovering and freezing eligible GDC expression objects")
        metadata = stable_discovery(api_client, status_records)
        source_bytes = sum(int(clean_text(file_obj.get("file_size")) or 0) for file_obj in metadata.approved_files.values())
        output_parent, required_free = check_parent_and_space(output_root, source_bytes)
        choice = ask_proceed(metadata, output_root, required_free, input_fn)
        if choice == "Q":
            print("STOPPED_FOR_REVIEW: user_quit; no expression data were downloaded.")
            return 3
        status2_response, _ = api_client.status()
        state2 = add_status_record(status_records, "S2", status2_response)
        if state2 != metadata.authorized_state:
            log_lines.append("[WARNING] S2 did not match the authorized preflight state; recomputing metadata preflight")
            metadata = stable_discovery(api_client, status_records)
            source_bytes = sum(int(clean_text(file_obj.get("file_size")) or 0) for file_obj in metadata.approved_files.values())
            output_parent, required_free = check_parent_and_space(output_root, source_bytes)
            choice = ask_proceed(metadata, output_root, required_free, input_fn)
            if choice == "Q":
                print("STOPPED_FOR_REVIEW: user_quit; no expression data were downloaded.")
                return 3
            status2_response, _ = api_client.status()
            state2 = add_status_record(status_records, "S2", status2_response)
            if state2 != metadata.authorized_state:
                raise ReviewError("GDC S2 changed again after reauthorization", error_code="gdc_state_changed")
        output_parent.mkdir(parents=True, exist_ok=True)
        staging = output_parent / f".SOP-GDC-001_TCGA_LAML_{run_id}.staging"
        staging.mkdir()
        log_lines.append("[STAGE] Downloading approved STAR Counts files")
        source_paths, download_attempts = download_and_extract(api_client, staging, metadata.approved_files, metadata.manifest_rows, log_lines)
        log_lines.append("[STAGE] Verifying source files and scientific identity")
        make_dirs(staging)
        paths = output_paths(staging)
        result_root = staging
        snapshot = build_snapshot(metadata, status_records)
        json_dump(paths["snapshot"], snapshot)
        paths["source_manifest"].write_text(metadata.manifest_text, encoding="utf-8", newline="\n")
        write_tsv(paths["project_summary"], tuple(project_summary_row(metadata)), [project_summary_row(metadata)])
        write_tsv(paths["case_disposition"], CASE_DISPOSITION_FIELDS, metadata.disposition.rows)
        write_tsv(paths["mapping"], MAPPING_FIELDS, metadata.disposition.mapping)
        gene_annotations, _ = verify_source_files(source_paths, metadata.approved_files)
        write_tsv(paths["gene_annotation"], ("gene_id", "gene_name", "gene_type"), [dict(zip(("gene_id", "gene_name", "gene_type"), row)) for row in gene_annotations])
        write_tsv(paths["entity_annotations"], ANNOTATION_OUTPUT_FIELDS, metadata.annotation_rows)
        log_lines.append("[STAGE] Building the gene-by-case raw-count matrix")
        build_matrix(paths["matrix"], source_paths, metadata.disposition.mapping, gene_annotations)
        matrix_rows, matrix_cols = validate_matrix_against_sources(paths["matrix"], source_paths, metadata.disposition.mapping, gene_annotations)
        if matrix_rows != len(gene_annotations) or matrix_cols != len(metadata.disposition.mapping):
            raise TechnicalError("Matrix dimensions do not match scientific identity", error_code="matrix_dimensions")
        matrix_sha = sha256_file(paths["matrix"])
        log_lines.append("[STAGE] Validating and publishing the result")
        status3_response, _ = api_client.status()
        state3 = add_status_record(status_records, "S3", status3_response)
        if state3 != metadata.authorized_state:
            raise ReviewError("GDC S3 state differs from authorized state", error_code="gdc_state_changed")
        write_tsv(paths["status_checks"], STATUS_FIELDS, snapshot_status_rows(status_records, metadata.authorized_state))
        write_tsv(paths["gdc_source_manifest"], SOURCE_MANIFEST_FIELDS, source_manifest_rows(metadata))
        cleanup_source_objects(staging, paths["snapshot"].parent)
        source_cleanup = "PASS"
        write_readme(result_root, metadata, matrix_rows, matrix_cols, matrix_sha)
        validation_rows = build_validation_rows(metadata, source_paths, gene_annotations, matrix_rows, matrix_cols, matrix_sha, source_cleanup, "PASS")
        write_tsv(paths["validation"], VALIDATION_FIELDS, validation_rows)
        write_report(result_root, metadata, matrix_rows, matrix_cols, validation_rows, source_cleanup)
        bash_version = os.environ.get("BASH_VERSION", "unknown")
        run_manifest = {
            "schema_version": "0.1.0",
            "sop_name": PRODUCT_NAME,
            "sop_version": VERSION,
            "run_id": run_id,
            "status": "SUCCESS",
            "command": f"{PRODUCT_NAME} {PROJECT_ID}",
            "started_at_utc": started_at,
            "completed_at_utc": utc_now(),
            "project_id": PROJECT_ID,
            "output_root": str(output_root),
            "gdc_data_release": metadata.authorized_state["data_release_version"],
            "gdc_data_release_date": metadata.authorized_state["data_release_date"],
            "authorized_api_status": metadata.authorized_state["api_status"],
            "authorized_api_tag": metadata.authorized_state["api_tag"],
            "authorized_api_commit": metadata.authorized_state["api_commit"],
            "eligibility_contract": "Tumor + Primary; exactly one open/released/harmonized STAR - Counts object per case",
            "matrix_contract": "all genes x accepted cases; unstranded raw counts; versioned GENCODE v36 Ensembl IDs",
            "download_backend": "GDC API POST /data",
            "download_attempts": download_attempts,
            "project_case_count": len(metadata.disposition.rows),
            "accepted_case_count": sum(row["disposition"] == "ACCEPTED" for row in metadata.disposition.rows),
            "excluded_case_count": sum(row["disposition"] == "EXCLUDED" for row in metadata.disposition.rows),
            "unsupported_case_count": sum(row["disposition"] == "UNSUPPORTED" for row in metadata.disposition.rows),
            "approved_file_count": len(metadata.approved_files),
            "approved_source_bytes": sum(int(clean_text(file_obj.get("file_size")) or 0) for file_obj in metadata.approved_files.values()),
            "matrix_relative_path": "03_expression/TCGA-LAML_gene_by_case_unstranded_raw_counts.tsv",
            "matrix_gene_rows": matrix_rows,
            "matrix_case_columns": matrix_cols,
            "matrix_size_bytes": paths["matrix"].stat().st_size,
            "matrix_sha256": matrix_sha,
            "source_cleanup_status": source_cleanup,
            "source_cleanup_verified": True,
            "bash_version": bash_version,
            "python_version": platform.python_version(),
            "wsl_kernel": platform.release(),
        }
        json_dump(paths["run_manifest"], run_manifest)
        write_log(paths["log"], log_lines + ["[EVENT] all final artifacts fixed before inventory"])
        inventory_expected = artifact_rows(result_root)
        write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), inventory_expected)
        verify_inventory(result_root, inventory_expected)
        success_content = f"status=SUCCESS\nrun_id={run_id}\nartifact_inventory_sha256={sha256_file(paths['inventory'])}\n"
        paths["success"].write_text(success_content, encoding="utf-8", newline="\n")
        if os.path.lexists(output_root):
            raise ReviewError(f"Formal output appeared during publish: {output_root}", error_code="existing_output")
        rename_noreplace(result_root, output_root)
        verify_final_publish(output_root, output_paths(output_root))
        print(f"PASS: {PRODUCT_NAME} {VERSION} published {output_root}")
        return 0
    except CLIError as error:
        print(f"CLI_MISUSE: {error}", file=sys.stderr)
        return 2
    except ReviewError as error:
        if error.error_code == "existing_output":
            if staging is not None and staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            print(f"STOPPED_FOR_REVIEW: existing_output; {error}", file=sys.stderr)
            return 3
        if staging is not None and staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        log_lines.append(f"[ERROR] {error.error_code}: {error}")
        write_failure_record(home, run_id, error, PROJECT_ID, started_at, status_records, metadata, log_lines)
        print(f"STOPPED_FOR_REVIEW: {error.error_code}; {error}", file=sys.stderr)
        return 3
    except SOPError as error:
        if staging is not None and staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        log_lines.append(f"[ERROR] {error.error_code}: {error}")
        write_failure_record(home, run_id, error, PROJECT_ID, started_at, status_records, metadata, log_lines)
        print(f"FAILED: {error.error_code}; {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, csv.Error) as error:
        wrapped = TechnicalError(f"Internal execution error: {error}", error_code="internal")
        if staging is not None and staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        log_lines.append(f"[ERROR] {wrapped.error_code}: {wrapped}")
        write_failure_record(home, run_id, wrapped, PROJECT_ID, started_at, status_records, metadata, log_lines)
        print(f"FAILED: {wrapped.error_code}; {wrapped}", file=sys.stderr)
        return 1


HELP_TEXT = """SOP-GDC-001 0.1.0
Usage: SOP-GDC-001 TCGA-LAML
       SOP-GDC-001 --help
       SOP-GDC-001 --version
"""


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--help"]:
        print(HELP_TEXT, end="")
        return 0
    if args == ["--version"]:
        print(f"{PRODUCT_NAME} {VERSION}")
        return 0
    if args != [PROJECT_ID]:
        print("CLI_MISUSE: expected exactly SOP-GDC-001 TCGA-LAML", file=sys.stderr)
        return 2
    return execute_run()


if __name__ == "__main__":
    raise SystemExit(main())
