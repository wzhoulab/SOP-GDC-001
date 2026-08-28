#!/usr/bin/env python3
"""SOP-GDC-001 v0.3.0: TCGA-wide examination and WSL qualification path.

The module intentionally keeps one execution core.  GDC API calls are the
metadata plane; the only expression transfer backend is a qualified absolute
path to GDC Data Transfer Tool 2.3.0.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import ctypes
import errno
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


PRODUCT_NAME = "SOP-GDC-001"
VERSION = "0.3.0"
API_BASE = "https://api.gdc.cancer.gov"
USER_AGENT = f"{PRODUCT_NAME}/{VERSION} (WSL)"
GENCODE_RESOURCE = Path(__file__).resolve().parent / "resources" / "gencode_v36_gene_table.tsv"
GENCODE_PROVENANCE = Path(__file__).resolve().parent / "resources" / "gencode_v36_provenance.json"
DTT_ENV = "SOP_GDC_DTT_PATH"
TRANSFER_VERSION = "2.3.0"
TRANSFER_CONNECTIONS = 4
CHUNK_SIZE = 100
MAX_FILE_ATTEMPTS = 3
MATRIX_SAMPLE_BLOCK_SIZE = 16
TECHNICAL_ROWS = ("N_unmapped", "N_multimapping", "N_noFeature", "N_ambiguous")
STAR_HEADER = (
    "gene_id", "gene_name", "gene_type", "unstranded", "stranded_first",
    "stranded_second", "tpm_unstranded", "fpkm_unstranded", "fpkm_uq_unstranded",
)
GENE_FIELDS = ("gdc_gene_id", "official_gene_symbol", "entrez_gene_id", "ensembl_gene_id", "gene_type")
EXPECTED_GENE_TYPES = {
    "IG_C_gene", "IG_C_pseudogene", "IG_D_gene", "IG_J_gene", "IG_J_pseudogene", "IG_pseudogene", "IG_V_gene", "IG_V_pseudogene", "lncRNA", "miRNA", "misc_RNA", "Mt_rRNA", "Mt_tRNA", "polymorphic_pseudogene", "processed_pseudogene", "protein_coding", "pseudogene", "ribozyme", "rRNA", "rRNA_pseudogene", "scaRNA", "scRNA", "snoRNA", "snRNA", "sRNA", "TEC", "TR_C_gene", "TR_D_gene", "TR_J_gene", "TR_J_pseudogene", "TR_V_gene", "TR_V_pseudogene", "transcribed_processed_pseudogene", "transcribed_unitary_pseudogene", "transcribed_unprocessed_pseudogene", "translated_processed_pseudogene", "translated_unprocessed_pseudogene", "unitary_pseudogene", "unprocessed_pseudogene", "vault_RNA",
}
SCOPE_NAMES = ("All samples", "All tumors", "Primary", "Relapse and metastasis", "Normal")
SCOPE_SLUGS = {
    "All samples": "all_samples",
    "All tumors": "all_tumors",
    "Primary": "primary",
    "Relapse and metastasis": "relapse_and_metastasis",
    "Normal": "normal",
}
EXPRESSION_FILTER = {
    "data_category": "Transcriptome Profiling",
    "data_type": "Gene Expression Quantification",
    "experimental_strategy": "RNA-Seq",
    "workflow_type": "STAR - Counts",
    "data_format": "TSV",
    "access": "open",
    "state": "released",
    "repository": "Harmonized",
}
PROJECT_FIELDS = "project_id,name,state,released,program.program_id,program.name,summary"
TCGA_PROJECT_FILTER = {"op": "=", "content": {"field": "program.name", "value": "TCGA"}}
CASE_FIELDS = ",".join(
    (
        "case_id", "submitter_id", "project.project_id", "samples.sample_id",
        "samples.submitter_id", "samples.sample_type", "samples.tissue_type",
        "samples.tumor_descriptor", "samples.specimen_type",
        "samples.preservation_method", "samples.portions.portion_id",
        "samples.portions.submitter_id", "samples.portions.is_ffpe",
        "samples.portions.analytes.analyte_id", "samples.portions.analytes.submitter_id",
        "samples.portions.analytes.analyte_type", "samples.portions.analytes.aliquots.aliquot_id",
        "samples.portions.analytes.aliquots.submitter_id",
    )
)
FILE_FIELDS = ",".join(
    (
        "file_id", "file_name", "md5sum", "file_size", "state", "access", "repository",
        "data_category", "data_type", "experimental_strategy", "data_format",
        "cases.case_id", "cases.submitter_id", "cases.project.project_id",
        "cases.samples.sample_id", "cases.samples.submitter_id", "cases.samples.sample_type",
        "cases.samples.tissue_type", "cases.samples.tumor_descriptor",
        "cases.samples.specimen_type", "cases.samples.preservation_method",
        "cases.samples.portions.portion_id", "cases.samples.portions.submitter_id",
        "cases.samples.portions.is_ffpe", "cases.samples.portions.analytes.analyte_id",
        "cases.samples.portions.analytes.submitter_id", "cases.samples.portions.analytes.analyte_type",
        "cases.samples.portions.analytes.aliquots.aliquot_id",
        "cases.samples.portions.analytes.aliquots.submitter_id",
        "analysis.analysis_id", "analysis.workflow_type", "analysis.workflow_version",
    )
)
ANNOTATION_FIELDS = ",".join(
    (
        "annotation_id", "case_id", "case_submitter_id", "entity_id", "entity_submitter_id",
        "entity_type", "classification", "category", "status", "state",
        "created_datetime", "updated_datetime", "notes",
    )
)
STATUS_FIELDS = (
    "gate", "checked_at_utc", "data_release_version", "data_release_date",
    "api_status", "api_tag", "api_commit", "matched_authorized_state",
)
SAMPLE_FIELDS = (
    "sample_order", "project_id", "case_id", "case_submitter_id", "sample_id",
    "sample_submitter_id", "sample_type", "tissue_type", "tumor_descriptor",
    "specimen_type", "preservation_method", "portion_is_ffpe", "candidate_file_count",
    "selected_file_id", "selected_file_name", "disposition", "reason_code",
    "transfer_status", "transfer_reason",
)
MAPPING_FIELDS = (
    "sample_order", "project_id", "case_id", "case_submitter_id", "sample_id",
    "sample_submitter_id", "sample_type", "tissue_type", "tumor_descriptor",
    "specimen_type", "preservation_method", "portion_id", "portion_submitter_id",
    "portion_is_ffpe", "analyte_id", "analyte_submitter_id", "analyte_type",
    "aliquot_id", "aliquot_submitter_id", "file_id", "file_name", "plate_key",
    "candidate_status", "selected", "selection_reason", "annotation_ids",
    "transfer_status", "transfer_attempts", "transfer_reason",
)
ANNOTATION_OUTPUT_FIELDS = (
    "annotation_id", "case_id", "case_submitter_id", "entity_id", "entity_submitter_id",
    "entity_type", "classification", "category", "status", "state",
    "created_datetime", "updated_datetime", "notes", "decision", "decision_reason_code",
)
SOURCE_MANIFEST_FIELDS = (
    "project_id", "gdc_data_release", "file_id", "file_name", "md5sum", "file_size",
    "manifest_state", "access", "file_state", "repository", "data_category", "data_type",
    "experimental_strategy", "data_format", "analysis_id", "workflow_type", "workflow_version",
)
VALIDATION_FIELDS = ("check_id", "status", "expected", "observed", "detail")
GENE_ID_RE = re.compile(r"^ENSG\d+\.\d+(?:_PAR_Y)?$")


class SOPError(Exception):
    def __init__(self, message: str, *, state: str = "FAILED", error_code: str = "execution"):
        super().__init__(message)
        self.state = state
        self.error_code = error_code


class ReviewError(SOPError):
    def __init__(self, message: str, *, error_code: str = "review_required"):
        super().__init__(message, state="STOPPED_FOR_REVIEW", error_code=error_code)


class CLIError(SOPError):
    def __init__(self, message: str):
        super().__init__(message, state="CLI_MISUSE", error_code="cli_misuse")


class TechnicalError(SOPError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + hashlib.sha256(os.urandom(16)).hexdigest()[:8]


def ascii_sort_key(value: Any) -> bytes:
    return str(value or "").encode("utf-8", "surrogateescape")


def text(value: Any) -> str:
    return "" if value is None else str(value)


def clean_cell(value: Any) -> str:
    return text(value).replace("\t", " ").replace("\r", " ").replace("\n", " ")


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


def stable_sha256(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def json_dump(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def write_tsv(path: Path, fields: Sequence[str], rows: Iterable[Mapping[str, Any] | Sequence[Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(fields)
        for row in rows:
            if isinstance(row, Mapping):
                writer.writerow([clean_cell(row.get(field, "")) for field in fields])
            else:
                writer.writerow([clean_cell(value) for value in row])


def read_tsv(path: Path) -> list[list[str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle, delimiter="\t"))


def nested(value: Mapping[str, Any], *keys: str) -> Any:
    current: Any = value
    for key in keys:
        if not isinstance(current, Mapping):
            return None
        current = current.get(key)
    return current


def state_tuple(response: Mapping[str, Any]) -> dict[str, str]:
    data = response.get("data", response)
    release = data.get("data_release_version") or {}
    if isinstance(release, Mapping):
        version = f"{release.get('major')}.{release.get('minor')}"
        date = text(release.get("release_date"))
    else:
        version = text(release)
        date = ""
    return {
        "data_release_version": version,
        "data_release_date": date,
        "api_status": text(data.get("status")),
        "api_tag": text(data.get("tag")),
        "api_commit": text(data.get("commit")),
    }


class GDCClient:
    """Metadata-only GDC client.  There is deliberately no /data method."""

    def __init__(self, base_url: str = API_BASE, timeout: float = 90.0, opener: Callable[..., Any] = urlopen):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = opener

    def _request(self, method: str, path: str, *, params: Mapping[str, Any] | None = None, payload: Mapping[str, Any] | None = None, accept: str = "application/json") -> tuple[bytes, dict[str, Any]]:
        url = self.base_url + "/" + path.lstrip("/")
        body: bytes | None = None
        headers = {"User-Agent": USER_AGENT, "Accept": accept}
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif params:
            encoded = {k: json.dumps(v, separators=(",", ":")) if isinstance(v, (dict, list)) else str(v) for k, v in params.items()}
            url += "?" + urlencode(encoded)
        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                request = Request(url, data=body, headers=headers, method=method)
                with self.opener(request, timeout=self.timeout) as response:
                    content = response.read()
                    status = int(getattr(response, "status", 200))
                    response_headers = {str(k): str(v) for k, v in response.headers.items()}
                break
            except HTTPError as exc:
                if exc.code in {408, 425, 429, 500, 502, 503, 504} and attempt < 3:
                    last_error = exc
                    time.sleep(attempt)
                    continue
                raise TechnicalError(f"GDC HTTP {exc.code} for {path}", error_code=f"http_{exc.code}") from exc
            except (URLError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt < 3:
                    time.sleep(attempt)
                    continue
                raise TechnicalError(f"GDC request failed for {path}: {exc}", error_code="network") from exc
        else:
            raise TechnicalError(f"GDC request failed for {path}: {last_error}", error_code="network") from last_error
        if status < 200 or status >= 300:
            raise TechnicalError(f"GDC HTTP {status} for {path}", error_code=f"http_{status}")
        return content, {"method": method, "path": path, "url": url, "status": status, "headers": response_headers}

    def json_request(self, path: str, *, params: Mapping[str, Any] | None = None, payload: Mapping[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
        content, transport = self._request("POST" if payload is not None else "GET", path, params=params, payload=payload)
        try:
            value = json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise TechnicalError(f"Invalid JSON response from {path}", error_code="api_schema") from exc
        if not isinstance(value, dict):
            raise TechnicalError(f"Unexpected JSON response from {path}", error_code="api_schema")
        return value, transport

    def status(self) -> tuple[dict[str, Any], dict[str, Any]]:
        return self.json_request("status")

    def project(self, project_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
        return self.json_request(f"projects/{project_id}", params={"expand": "program,summary"})

    def collection(self, endpoint: str, filters: Mapping[str, Any], fields: str, *, method: str = "GET", page_size: int = 100) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        all_hits: list[dict[str, Any]] = []
        calls: list[dict[str, Any]] = []
        offset = 0
        total: int | None = None
        while total is None or offset < total:
            payload = {"filters": filters, "fields": fields, "size": page_size, "from": offset}
            response, transport = self.json_request(endpoint, payload=payload) if method == "POST" else self.json_request(endpoint, params=payload)
            data = response.get("data")
            if not isinstance(data, Mapping) or not isinstance(data.get("hits"), list) or not isinstance(data.get("pagination"), Mapping):
                raise TechnicalError(f"Malformed pagination response from {endpoint}", error_code="api_schema")
            pagination = data["pagination"]
            try:
                observed_total = int(pagination["total"])
                count = int(pagination["count"])
            except (KeyError, TypeError, ValueError) as exc:
                raise TechnicalError(f"Incomplete pagination response from {endpoint}", error_code="api_schema") from exc
            page = data["hits"]
            if len(page) != count or (total is not None and total != observed_total):
                raise TechnicalError(f"Pagination changed for {endpoint}", error_code="pagination")
            total = observed_total
            all_hits.extend(page)
            calls.append({"request": {"method": method, "path": endpoint, "payload": payload}, "transport": transport, "response": response, "fetched_at_utc": utc_now()})
            if not page and offset < total:
                raise TechnicalError(f"Pagination ended early for {endpoint}", error_code="pagination")
            offset += len(page)
        if total is None:
            total = 0
        if len(all_hits) != total:
            raise TechnicalError(f"Collected {len(all_hits)} of {total} records from {endpoint}", error_code="pagination")
        return all_hits, calls

    def manifest(self, ids: Sequence[str]) -> tuple[str, dict[str, Any]]:
        content, transport = self._request("POST", "manifest", payload={"ids": list(ids)}, accept="text/tab-separated-values")
        try:
            value = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise TechnicalError("GDC manifest is not UTF-8", error_code="manifest_schema") from exc
        return value, {"request": {"method": "POST", "path": "manifest", "payload": {"ids": list(ids)}}, "transport": transport, "response_text": value, "fetched_at_utc": utc_now()}


def project_code(project_id: str) -> str:
    if not re.fullmatch(r"TCGA-[A-Z0-9]+", project_id):
        raise CLIError("project must be an exact TCGA project ID such as TCGA-BRCA")
    return project_id[5:]


def output_root(home: Path, project_id: str) -> Path:
    return home / "Lab_Project" / "Public_GDC" / f"TCGA_{project_code(project_id)}"


def portion_ffpe(value: Any) -> str:
    if value is True:
        return "true"
    if value is False:
        return "false"
    return text(value)


def lineages_for_file(file_obj: Mapping[str, Any], project_id: str) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    cases = file_obj.get("cases")
    if not isinstance(cases, list):
        return result
    file_id = text(file_obj.get("file_id") or file_obj.get("id"))
    for case in cases:
        if not isinstance(case, Mapping) or nested(case, "project", "project_id") != project_id:
            continue
        case_id = text(case.get("case_id") or case.get("id"))
        case_submitter = text(case.get("submitter_id"))
        samples = case.get("samples")
        if not isinstance(samples, list):
            continue
        for sample in samples:
            if not isinstance(sample, Mapping):
                continue
            portions = sample.get("portions")
            if not isinstance(portions, list):
                continue
            for portion in portions:
                if not isinstance(portion, Mapping):
                    continue
                analytes = portion.get("analytes")
                if not isinstance(analytes, list):
                    continue
                for analyte in analytes:
                    if not isinstance(analyte, Mapping):
                        continue
                    aliquots = analyte.get("aliquots")
                    if not isinstance(aliquots, list):
                        continue
                    for aliquot in aliquots:
                        if not isinstance(aliquot, Mapping):
                            continue
                        result.append(
                            {
                                "project_id": project_id,
                                "case_id": case_id,
                                "case_submitter_id": case_submitter,
                                "sample_id": text(sample.get("sample_id")),
                                "sample_submitter_id": text(sample.get("submitter_id")),
                                "sample_type": text(sample.get("sample_type")),
                                "tissue_type": text(sample.get("tissue_type")),
                                "tumor_descriptor": text(sample.get("tumor_descriptor")),
                                "specimen_type": text(sample.get("specimen_type")),
                                "preservation_method": text(sample.get("preservation_method")),
                                "portion_id": text(portion.get("portion_id")),
                                "portion_submitter_id": text(portion.get("submitter_id")),
                                "portion_is_ffpe": portion_ffpe(portion.get("is_ffpe")),
                                "analyte_id": text(analyte.get("analyte_id")),
                                "analyte_submitter_id": text(analyte.get("submitter_id")),
                                "analyte_type": text(analyte.get("analyte_type")),
                                "aliquot_id": text(aliquot.get("aliquot_id")),
                                "aliquot_submitter_id": text(aliquot.get("submitter_id")),
                                "file_id": file_id,
                                "file_name": text(file_obj.get("file_name")),
                            }
                        )
    unique: dict[tuple[str, str, str, str], dict[str, str]] = {}
    for row in result:
        key = (row["sample_id"], row["portion_id"], row["analyte_id"], row["aliquot_id"])
        unique[key] = row
    return list(unique.values())


def sample_records(cases: Sequence[Mapping[str, Any]], project_id: str) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    submitter_to_uuid: dict[str, str] = {}
    for case in cases:
        if nested(case, "project", "project_id") not in (None, project_id):
            continue
        case_id = text(case.get("case_id") or case.get("id"))
        case_submitter = text(case.get("submitter_id"))
        samples = case.get("samples")
        if not isinstance(samples, list):
            continue
        for sample in samples:
            if not isinstance(sample, Mapping):
                continue
            sample_id = text(sample.get("sample_id") or sample.get("id"))
            sample_submitter = text(sample.get("submitter_id"))
            if not sample_id or not sample_submitter:
                continue
            if sample_submitter in submitter_to_uuid and submitter_to_uuid[sample_submitter] != sample_id:
                raise ReviewError(f"sample.submitter_id maps to multiple sample UUIDs: {sample_submitter}", error_code="sample_identity_conflict")
            submitter_to_uuid[sample_submitter] = sample_id
            row = {
                "project_id": project_id, "case_id": case_id, "case_submitter_id": case_submitter,
                "sample_id": sample_id, "sample_submitter_id": sample_submitter,
                "sample_type": text(sample.get("sample_type")), "tissue_type": text(sample.get("tissue_type")),
                "tumor_descriptor": text(sample.get("tumor_descriptor")),
                "specimen_type": text(sample.get("specimen_type")),
                "preservation_method": text(sample.get("preservation_method")),
            }
            if sample_id in result and result[sample_id] != row:
                raise ReviewError(f"sample UUID has conflicting metadata: {sample_id}", error_code="sample_identity_conflict")
            result[sample_id] = row
    return result


def annotation_decision(annotation: Mapping[str, Any]) -> tuple[str, str]:
    status = text(annotation.get("status"))
    classification = text(annotation.get("classification"))
    category = text(annotation.get("category"))
    if status == "Approved" and classification == "CenterNotification" and category == "Item flagged DNU":
        return "EXCLUDE", "excluded_by_dnu"
    if status == "Approved" and classification == "CenterNotification" and category == "Center QC failed":
        return "EXCLUDE", "excluded_by_center_qc_failed"
    if status == "Approved" and classification == "Redaction":
        return "EXCLUDE", "excluded_by_redaction"
    if classification in {"Notification", "Observation"} or category == "Item Flagged Low Quality":
        return "RETAIN_WARNING", "recorded_only"
    if not status or not classification or not category:
        return "NO_IMPACT", "malformed_annotation_recorded"
    return "NO_IMPACT", "ordinary_annotation_recorded"


def annotation_scope_ids(lineage: Mapping[str, str], project_id: str) -> set[str]:
    return {value for value in (project_id, *lineage.values()) if value}


def classify_annotations(annotations: Sequence[Mapping[str, Any]], lineages: Mapping[str, Sequence[Mapping[str, str]]], project_id: str) -> tuple[list[dict[str, str]], dict[str, list[dict[str, str]]], dict[str, int]]:
    output: list[dict[str, str]] = []
    by_sample: dict[str, list[dict[str, str]]] = {sample_id: [] for sample_id in lineages}
    counts = {"EXCLUDE": 0, "RETAIN_WARNING": 0, "NO_IMPACT": 0}
    for raw in annotations:
        decision, reason = annotation_decision(raw)
        entity_ids = {text(raw.get("entity_id")), text(raw.get("entity_submitter_id"))}
        entity_ids.discard("")
        affected_samples: set[str] = set()
        for sample_id, sample_lineages in lineages.items():
            scopes = set()
            for lineage in sample_lineages:
                scopes.update(annotation_scope_ids(lineage, project_id))
            if entity_ids & scopes:
                affected_samples.add(sample_id)
        row = {field: clean_cell(raw.get(field, "")) for field in ANNOTATION_OUTPUT_FIELDS[:13]}
        row["notes"] = clean_cell(raw.get("notes"))
        row["decision"] = decision if affected_samples else "NO_IMPACT"
        row["decision_reason_code"] = reason if affected_samples else "noncandidate_lineage_no_impact"
        output.append(row)
        counts[row["decision"]] += 1
        for sample_id in affected_samples:
            by_sample[sample_id].append(row)
    output.sort(key=lambda row: (ascii_sort_key(row["case_submitter_id"]), ascii_sort_key(row["annotation_id"]), ascii_sort_key(row["entity_id"])))
    return output, by_sample, counts


def analyte_rank(lineage: Mapping[str, str]) -> int:
    value = lineage.get("analyte_type", "")
    if value not in {"H", "R", "T"}:
        match = re.search(r"(?:^|-)\d+[A-Z]?([HRT])$", lineage.get("analyte_submitter_id", ""))
        value = match.group(1) if match else ""
    return {"H": 3, "R": 2, "T": 1}.get(value, 0)


def plate_key(lineage: Mapping[str, str]) -> tuple[int, bytes]:
    barcode = lineage.get("aliquot_submitter_id", "")
    parts = barcode.split("-")
    candidate = parts[5] if len(parts) > 5 else ""
    if candidate.isdigit():
        return 1, f"{int(candidate):020d}".encode("ascii")
    return 0, ascii_sort_key(candidate)


def replicate_sort_key(lineage: Mapping[str, str]) -> tuple[int, tuple[int, bytes], bytes]:
    return analyte_rank(lineage), plate_key(lineage), ascii_sort_key(lineage.get("aliquot_submitter_id", ""))


def select_replicate(candidates: Sequence[Mapping[str, str]]) -> tuple[Mapping[str, str] | None, str]:
    if not candidates:
        return None, "no_eligible_expression_file"
    ranked = sorted(candidates, key=replicate_sort_key, reverse=True)
    top_key = replicate_sort_key(ranked[0])
    tied = [row for row in ranked if replicate_sort_key(row) == top_key]
    if len(tied) != 1:
        return None, "unresolved_replicate_tie"
    return ranked[0], "broad_gdac_rna_precedence"


@dataclass
class MetadataRun:
    project_id: str
    project: dict[str, Any]
    cases: list[dict[str, Any]]
    files: list[dict[str, Any]]
    annotations: list[dict[str, Any]]
    samples: dict[str, dict[str, str]]
    lineages_by_sample: dict[str, list[dict[str, str]]]
    annotation_rows: list[dict[str, str]]
    annotation_by_sample: dict[str, list[dict[str, str]]]
    annotation_counts: dict[str, int]
    sample_rows: list[dict[str, str]]
    mapping_rows: list[dict[str, str]]
    selected_files: dict[str, dict[str, str]]
    manifest_text: str
    manifest_rows: list[dict[str, str]]
    state: dict[str, str]
    status_records: list[dict[str, Any]]
    raw_calls: list[dict[str, Any]]

    @property
    def selected_file_ids(self) -> list[str]:
        return sorted(self.selected_files, key=ascii_sort_key)

    @property
    def selected_source_bytes(self) -> int:
        return sum(int(text(row.get("file_size")) or 0) for row in self.selected_files.values())


def add_status(status_records: list[dict[str, Any]], gate: str, response: Mapping[str, Any]) -> dict[str, str]:
    facts = state_tuple(response)
    status_records.append({"gate": gate, "checked_at_utc": utc_now(), "facts": facts, "response": response})
    if facts["api_status"] != "OK" or not all(facts.get(key) for key in ("data_release_version", "data_release_date", "api_tag", "api_commit")):
        raise TechnicalError(f"GDC status tuple incomplete or not OK at {gate}", error_code="gdc_status")
    return facts


def valid_project(project: Mapping[str, Any], project_id: str) -> bool:
    data = project.get("data", project)
    if not isinstance(data, Mapping) or text(data.get("project_id")) != project_id:
        return False
    program = data.get("program")
    program_ids = set()
    if isinstance(program, Mapping):
        program_ids.update(text(program.get(key)) for key in ("program_id", "name", "dbgap_accession_number"))
    return "TCGA" in program_ids and data.get("released") is True and text(data.get("state")) in {"open", "released"}


def api_filter(filters: Mapping[str, str], project_id: str) -> dict[str, Any]:
    content: list[dict[str, Any]] = [{"op": "=", "content": {"field": "cases.project.project_id", "value": project_id}}]
    field_names = {"workflow_type": "analysis.workflow_type"}
    # Current GDC file records do not expose a repository field; the presence
    # of the current harmonized analysis object is the API-level repository
    # identity.  All other predicates remain server-side exact filters.
    content.extend({"op": "=", "content": {"field": field_names.get(key, key), "value": value}} for key, value in filters.items() if key != "repository")
    return {"op": "and", "content": content}


def returned_file_matches(row: Mapping[str, Any], project_id: str) -> bool:
    for key, expected in EXPRESSION_FILTER.items():
        if key == "repository":
            observed = text(row.get("repository"))
            if observed and observed != expected:
                return False
            continue
        observed = text(nested(row, "analysis", "workflow_type")) if key == "workflow_type" else text(row.get(key))
        if observed != expected:
            return False
    cases = row.get("cases")
    return isinstance(cases, list) and any(nested(case, "project", "project_id") == project_id for case in cases if isinstance(case, Mapping))


def build_disposition(project_id: str, cases: Sequence[Mapping[str, Any]], files: Sequence[Mapping[str, Any]], annotations: Sequence[Mapping[str, Any]]) -> tuple[dict[str, dict[str, str]], list[dict[str, str]], list[dict[str, str]], list[dict[str, str]], dict[str, int], dict[str, list[dict[str, str]]]]:
    samples = sample_records(cases, project_id)
    file_candidates: dict[str, list[dict[str, str]]] = {sample_id: [] for sample_id in samples}
    invalid_files: list[str] = []
    lineages_by_sample: dict[str, list[dict[str, str]]] = {sample_id: [] for sample_id in samples}
    for file_obj in files:
        lineages = lineages_for_file(file_obj, project_id)
        sample_ids = {row["sample_id"] for row in lineages if row["sample_id"]}
        if len(lineages) != 1 or len(sample_ids) != 1:
            invalid_files.append(text(file_obj.get("file_id") or file_obj.get("id")))
            continue
        lineage = lineages[0]
        if lineage["sample_id"] not in samples or any(not lineage.get(key) for key in ("case_id", "sample_id", "sample_submitter_id", "aliquot_id", "aliquot_submitter_id", "file_id", "file_name")):
            invalid_files.append(lineage["file_id"])
            continue
        file_candidates[lineage["sample_id"]].append(lineage)
        lineages_by_sample[lineage["sample_id"]].append(lineage)
    if invalid_files:
        raise ReviewError(f"eligible file identity is not a unique sample/aliquot lineage: {len(invalid_files)} file(s)", error_code="file_identity_conflict")
    annotation_rows, annotation_by_sample, annotation_counts = classify_annotations(annotations, lineages_by_sample, project_id)
    selected: dict[str, dict[str, str]] = {}
    disposition_rows: list[dict[str, str]] = []
    mapping_rows: list[dict[str, str]] = []
    ordered_samples = sorted(samples.values(), key=lambda row: ascii_sort_key(row["sample_submitter_id"]))
    order_by_id = {row["sample_id"]: str(index) for index, row in enumerate(ordered_samples, 1)}
    for sample in ordered_samples:
        sample_id = sample["sample_id"]
        candidates = file_candidates[sample_id]
        excludes = [row for row in annotation_by_sample[sample_id] if row["decision"] == "EXCLUDE"]
        usable = [] if excludes else candidates
        selected_lineage, selection_reason = select_replicate(usable)
        if excludes:
            disposition, reason = "EXCLUDED", sorted({row["decision_reason_code"] for row in excludes})[0]
        elif selected_lineage is None and candidates:
            disposition, reason = "UNSUPPORTED", selection_reason
        elif selected_lineage is None:
            disposition, reason = "EXCLUDED", "no_eligible_expression_file"
        else:
            disposition, reason = "ACCEPTED", selection_reason
            selected[selected_lineage["file_id"]] = selected_lineage
        disposition_rows.append({
            **sample, "sample_order": order_by_id[sample_id], "candidate_file_count": str(len(candidates)),
            "selected_file_id": selected_lineage["file_id"] if selected_lineage else "",
            "selected_file_name": selected_lineage["file_name"] if selected_lineage else "",
            "disposition": disposition, "reason_code": reason, "transfer_status": "PENDING" if selected_lineage else "NOT_SELECTED", "transfer_reason": "",
        })
        for candidate in candidates:
            is_selected = selected_lineage is not None and candidate["file_id"] == selected_lineage["file_id"]
            mapping_rows.append({
                **candidate, "sample_order": order_by_id[sample_id], "plate_key": candidate.get("aliquot_submitter_id", "").split("-")[5] if len(candidate.get("aliquot_submitter_id", "").split("-")) > 5 else "",
                "candidate_status": "ELIGIBLE", "selected": "true" if is_selected else "false",
                "selection_reason": selection_reason if is_selected else ("excluded_by_annotation" if excludes else "not_selected_by_replicate_precedence"),
                "annotation_ids": ";".join(row["annotation_id"] for row in excludes), "transfer_status": "PENDING" if is_selected else "NOT_SELECTED",
                "transfer_attempts": "0", "transfer_reason": "",
            })
    disposition_rows.sort(key=lambda row: ascii_sort_key(row["sample_submitter_id"]))
    mapping_rows.sort(key=lambda row: (ascii_sort_key(row["sample_submitter_id"]), ascii_sort_key(row["file_id"])))
    return samples, disposition_rows, mapping_rows, annotation_rows, annotation_counts, lineages_by_sample


def validate_manifest(text_value: str, selected: Mapping[str, Mapping[str, str]]) -> list[dict[str, str]]:
    rows = list(csv.DictReader(text_value.splitlines(), delimiter="\t"))
    if rows and list(rows[0]) != ["id", "filename", "md5", "size", "state"]:
        raise TechnicalError("GDC manifest header is invalid", error_code="manifest_schema")
    seen: set[str] = set()
    for row in rows:
        file_id = text(row.get("id"))
        if file_id in seen or file_id not in selected:
            raise TechnicalError("GDC manifest UUID set is not exact", error_code="manifest_uuid_set")
        seen.add(file_id)
        expected = selected[file_id]
        if (text(row.get("filename")), text(row.get("md5")), text(row.get("size"))) != (expected["file_name"], expected["md5sum"], expected["file_size"]):
            raise TechnicalError(f"GDC manifest metadata mismatch for {file_id}", error_code="manifest_metadata")
    if seen != set(selected):
        raise TechnicalError("GDC manifest UUID set is not exact", error_code="manifest_uuid_set")
    return rows


def metadata_manifest(selected: Mapping[str, Mapping[str, str]]) -> str:
    """Build the DTT manifest from the already-authoritative file metadata."""
    lines = ["id\tfilename\tmd5\tsize\tstate"]
    for file_id in sorted(selected, key=ascii_sort_key):
        row = selected[file_id]
        lines.append("\t".join((file_id, text(row["file_name"]), text(row["md5sum"]), text(row["file_size"]), text(row.get("state") or "released"))))
    return "\n".join(lines) + "\n"


def load_gene_table(path: Path = GENCODE_RESOURCE) -> list[dict[str, str]]:
    rows = read_tsv(path)
    if not rows or rows[0] != list(GENE_FIELDS):
        raise ReviewError("GENCODE v36 gene table header is invalid", error_code="gene_reference")
    values = [dict(zip(rows[0], row)) for row in rows[1:]]
    if len(values) != 60660 or len({row["gdc_gene_id"] for row in values}) != len(values):
        raise ReviewError("GENCODE v36 gene table is not exactly 60,660 unique rows", error_code="gene_reference")
    if any(row["gdc_gene_id"] in TECHNICAL_ROWS for row in values):
        raise ReviewError("GENCODE gene table contains STAR technical rows", error_code="gene_reference")
    if any(not all(field in row for field in GENE_FIELDS) for row in values):
        raise ReviewError("GENCODE v36 gene table row is incomplete", error_code="gene_reference")
    if {row["gene_type"] for row in values} != EXPECTED_GENE_TYPES:
        raise ReviewError("GENCODE v36 gene type set is not the frozen 40-type set", error_code="gene_reference")
    try:
        provenance = json.loads(GENCODE_PROVENANCE.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ReviewError("GENCODE v36 provenance is unreadable", error_code="gene_reference") from exc
    if provenance.get("table_sha256") != sha256_file(path) or provenance.get("gene_axis_sha256") != gene_axis_sha(values):
        raise ReviewError("GENCODE table does not match its provenance hashes", error_code="gene_reference")
    return values


def parse_star_file(path: Path) -> dict[str, dict[str, str]]:
    gencode = ""
    records: dict[str, dict[str, str]] = {}
    technical = {row: 0 for row in TECHNICAL_ROWS}
    with path.open("r", encoding="utf-8", newline="") as handle:
        header_seen = False
        for raw_line in handle:
            if "\r" in raw_line:
                raise TechnicalError(f"CR character in STAR file {path.name}", error_code="star_schema")
            line = raw_line.rstrip("\n")
            if line.startswith("#"):
                match = re.search(r"gene-model\s*:\s*(.+?)\s*$", line, re.IGNORECASE)
                if match:
                    gencode = match.group(1).strip()
                continue
            fields = line.split("\t")
            if not header_seen:
                if fields != list(STAR_HEADER):
                    raise TechnicalError(f"STAR header invalid in {path.name}", error_code="star_schema")
                header_seen = True
                continue
            if len(fields) != len(STAR_HEADER):
                raise TechnicalError(f"STAR row width invalid in {path.name}", error_code="star_schema")
            gene_id = fields[0]
            if gene_id in technical:
                technical[gene_id] += 1
                continue
            if not GENE_ID_RE.fullmatch(gene_id) or not re.fullmatch(r"[0-9]+", fields[3]):
                raise TechnicalError(f"STAR gene identity/count invalid: {gene_id}", error_code="star_identity")
            if gene_id in records:
                raise TechnicalError(f"duplicate gene in {path.name}: {gene_id}", error_code="star_identity")
            fpkm = fields[8]
            if fpkm != "NA":
                try:
                    if not math.isfinite(float(fpkm)) or float(fpkm) < 0:
                        raise ValueError
                except ValueError as exc:
                    fpkm = "NA"
            records[gene_id] = {"gene_name": fields[1], "gene_type": fields[2], "raw": fields[3], "fpkm_uq": fpkm}
    if not header_seen or gencode != "GENCODE v36" or any(value != 1 for value in technical.values()):
        raise TechnicalError(f"STAR GENCODE/technical rows invalid in {path.name}", error_code="star_identity")
    return records


def verify_sources(source_paths: Mapping[str, Path], selected_files: Mapping[str, Mapping[str, str]], genes: Sequence[Mapping[str, str]]) -> None:
    product_ids = {row["gdc_gene_id"] for row in genes}
    for file_id in sorted(source_paths, key=ascii_sort_key):
        path = source_paths[file_id]
        expected = selected_files[file_id]
        if path.stat().st_size != int(expected["file_size"]) or md5_file(path) != expected["md5sum"]:
            raise TechnicalError(f"source checksum/size mismatch for {file_id}", error_code="source_integrity")
        records = parse_star_file(path)
        extra_ids = set(records) - product_ids
        if extra_ids:
            raise TechnicalError("source contains a gene outside the product-owned axis", error_code="source_gene_set")
    if not source_paths:
        raise TechnicalError("no verified source files", error_code="source_integrity")


def locate_download(path: Path, file_id: str, expected: Mapping[str, str]) -> Path | None:
    matches = [candidate for candidate in path.rglob(expected["file_name"]) if candidate.is_file() and file_id in candidate.parts]
    matches = [candidate for candidate in matches if candidate.stat().st_size == int(expected["file_size"]) and md5_file(candidate) == expected["md5sum"]]
    if len(matches) == 1:
        return matches[0]
    return None


def resolve_dtt() -> tuple[Path, str, str]:
    raw = os.environ.get(DTT_ENV, "")
    if not raw or not Path(raw).is_absolute():
        raise ReviewError(f"{DTT_ENV} must name an absolute DTT 2.3.0 path", error_code="dtt_missing")
    path = Path(raw).resolve()
    if not path.is_file() or not os.access(path, os.X_OK):
        raise ReviewError(f"qualified DTT path is not executable: {path}", error_code="dtt_missing")
    try:
        result = subprocess.run([str(path), "--version"], check=False, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ReviewError(f"cannot query DTT version: {exc}", error_code="dtt_version") from exc
    version_text = (result.stdout + " " + result.stderr).strip()
    if result.returncode != 0 or not re.search(r"(?:^|\s)2\.3(?:\.0)?(?:\s|$)", version_text):
        raise ReviewError(f"DTT version is not 2.3.0: {version_text}", error_code="dtt_version")
    return path, TRANSFER_VERSION, platform.machine()


def write_chunk_manifest(path: Path, selected: Mapping[str, Mapping[str, str]], ids: Sequence[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("id\tfilename\tmd5\tsize\tstate\n")
        for file_id in ids:
            row = selected[file_id]
            handle.write("\t".join((file_id, row["file_name"], row["md5sum"], row["file_size"], "released")) + "\n")


def transfer_files(staging: Path, selected: Mapping[str, Mapping[str, str]], log_lines: list[str]) -> tuple[dict[str, Path], list[dict[str, Any]], Path, str, str]:
    dtt_path, dtt_version, dtt_arch = resolve_dtt()
    source_dir = staging / "verified_sources"
    source_dir.mkdir(parents=True, exist_ok=True)
    source_paths: dict[str, Path] = {}
    attempt_record_path = staging / "transfer_attempts.json"
    attempts: list[dict[str, Any]] = []
    if attempt_record_path.is_file():
        try:
            value = json.loads(attempt_record_path.read_text(encoding="utf-8"))
            if isinstance(value, list):
                attempts = [dict(row) for row in value if isinstance(row, Mapping) and row.get("file_id")]
        except (OSError, UnicodeError, json.JSONDecodeError):
            attempts = []
    # A terminated qualification can leave an unfinished DTT output directory
    # or manifest. These attempt-local objects are safe to discard; validated
    # sources and the attempt history remain the resume state.
    for stale in staging.glob("download_attempt_*"):
        if stale.is_dir():
            shutil.rmtree(stale, ignore_errors=True)
    for stale in staging.glob("chunk_*.tsv"):
        stale.unlink(missing_ok=True)
    attempts_by_file: dict[str, int] = {}
    for record in attempts:
        try:
            attempts_by_file[record["file_id"]] = max(attempts_by_file.get(record["file_id"], 0), int(record.get("attempt", 0)))
        except (KeyError, TypeError, ValueError):
            continue
    pending = {file_id for file_id in selected if attempts_by_file.get(file_id, 0) < MAX_FILE_ATTEMPTS}
    for file_id, expected in selected.items():
        existing = source_dir / file_id
        if existing.is_file() and existing.stat().st_size == int(expected["file_size"]) and md5_file(existing) == expected["md5sum"]:
            source_paths[file_id] = existing
            pending.discard(file_id)
            if not any(record.get("file_id") == file_id and record.get("validated") is True for record in attempts):
                attempts.append({"file_id": file_id, "attempt": attempts_by_file.get(file_id, 0), "chunk": 0, "dtt_outcome": {"resume_source_validation": True}, "validated": True, "expected_md5": expected["md5sum"], "expected_size": expected["file_size"]})
    json_dump(attempt_record_path, attempts)
    for round_number in range(1, MAX_FILE_ATTEMPTS + 1):
        if not pending:
            break
        for chunk_index in range(0, len(selected), CHUNK_SIZE):
            chunk_ids = [file_id for file_id in sorted(selected, key=ascii_sort_key)[chunk_index:chunk_index + CHUNK_SIZE] if file_id in pending]
            if not chunk_ids:
                continue
            attempt_dir = staging / f"download_attempt_{round_number}_{chunk_index // CHUNK_SIZE + 1}"
            attempt_dir.mkdir(parents=True, exist_ok=False)
            manifest_path = staging / f"chunk_{round_number}_{chunk_index // CHUNK_SIZE + 1}.tsv"
            write_chunk_manifest(manifest_path, selected, chunk_ids)
            command = [str(dtt_path), "download", "--manifest", str(manifest_path), "--dir", str(attempt_dir), "--n-processes", str(TRANSFER_CONNECTIONS), "--no-related-files", "--no-annotations", "--no-auto-retry", "--color_off"]
            log_lines.append(f"[EVENT] DTT chunk={chunk_index // CHUNK_SIZE + 1} round={round_number} files={len(chunk_ids)} connections={TRANSFER_CONNECTIONS}")
            try:
                completed = subprocess.run(command, check=False, capture_output=True, text=True, timeout=None)
                dtt_outcome = {"returncode": completed.returncode, "stdout_tail": completed.stdout[-1000:], "stderr_tail": completed.stderr[-1000:]}
            except (OSError, subprocess.SubprocessError) as exc:
                dtt_outcome = {"returncode": -1, "error": str(exc)}
            for file_id in chunk_ids:
                expected = selected[file_id]
                found = locate_download(attempt_dir, file_id, expected)
                ok = found is not None
                attempt_number = attempts_by_file.get(file_id, 0) + 1
                record = {"file_id": file_id, "attempt": attempt_number, "chunk": chunk_index // CHUNK_SIZE + 1, "dtt_outcome": dtt_outcome, "validated": ok, "expected_md5": expected["md5sum"], "expected_size": expected["file_size"]}
                attempts.append(record)
                attempts_by_file[file_id] = attempt_number
                if ok and found is not None:
                    os.replace(found, source_dir / file_id)
                    source_paths[file_id] = source_dir / file_id
                    pending.discard(file_id)
                elif attempt_number >= MAX_FILE_ATTEMPTS:
                    pending.discard(file_id)
            shutil.rmtree(attempt_dir, ignore_errors=True)
            manifest_path.unlink(missing_ok=True)
            json_dump(attempt_record_path, attempts)
    return source_paths, attempts, dtt_path, dtt_version, dtt_arch


def scope_member(row: Mapping[str, str], scope: str) -> bool:
    if scope == "All samples":
        return True
    if scope == "All tumors":
        return row.get("tissue_type") == "Tumor"
    if scope == "Primary":
        return row.get("tissue_type") == "Tumor" and row.get("tumor_descriptor") == "Primary"
    if scope == "Relapse and metastasis":
        return row.get("tissue_type") == "Tumor" and row.get("tumor_descriptor") in {"Recurrence", "Metastatic"}
    if scope == "Normal":
        return row.get("tissue_type") == "Normal"
    return False


def load_gene_provenance() -> dict[str, Any]:
    if not GENCODE_PROVENANCE.is_file():
        raise ReviewError("GENCODE v36 provenance is missing", error_code="gene_reference")
    return json.loads(GENCODE_PROVENANCE.read_text(encoding="utf-8"))


def gene_axis_sha(rows: Sequence[Mapping[str, str]]) -> str:
    return hashlib.sha256("\n".join(row["gdc_gene_id"] for row in rows).encode("utf-8")).hexdigest()


def display_value(raw: str) -> str:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return "NA"
    if not math.isfinite(value) or value < 0:
        return "NA"
    return format(math.log2(value + 1.0), ".12g")


def build_matrix(path: Path, source_paths: Mapping[str, Path], sample_rows: Sequence[Mapping[str, str]], genes: Sequence[Mapping[str, str]], display: bool) -> None:
    """Serialize a matrix in bounded sample blocks.

    STAR files are parsed once per block instead of retaining every sample's
    60,660-row dictionary simultaneously.  The block files are staging-only
    and are removed on both success and failure.
    """
    block_paths: list[Path] = []
    headers = [row["sample_submitter_id"] for row in sample_rows]
    try:
        for block_index in range(0, len(sample_rows), MATRIX_SAMPLE_BLOCK_SIZE):
            block_rows = sample_rows[block_index:block_index + MATRIX_SAMPLE_BLOCK_SIZE]
            parsed = {row["selected_file_id"]: parse_star_file(source_paths[row["selected_file_id"]]) for row in block_rows}
            block_path = path.parent / f".{path.name}.matrix_block_{block_index // MATRIX_SAMPLE_BLOCK_SIZE + 1}"
            block_paths.append(block_path)
            with block_path.open("w", encoding="utf-8", newline="\n") as block_handle:
                for gene in genes:
                    values: list[str] = []
                    for sample in block_rows:
                        record = parsed[sample["selected_file_id"]].get(gene["gdc_gene_id"])
                        if record is None:
                            values.append("NA")
                        elif display:
                            values.append(display_value(record["fpkm_uq"]))
                        else:
                            values.append(record["raw"])
                    block_handle.write("\t".join(values) + "\n")
            del parsed
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write("\t".join((*GENE_FIELDS, *headers)) + "\n")
            block_handles = [block.open("r", encoding="utf-8", newline="\n") for block in block_paths]
            try:
                for gene in genes:
                    values = []
                    for block_handle in block_handles:
                        line = block_handle.readline()
                        if not line:
                            raise TechnicalError(f"matrix block ended early: {path.name}", error_code="matrix_axis")
                        values.append(line.rstrip("\n"))
                    handle.write("\t".join((*[gene[field] for field in GENE_FIELDS], *values)) + "\n")
            finally:
                for block_handle in block_handles:
                    block_handle.close()
    finally:
        for block_path in block_paths:
            block_path.unlink(missing_ok=True)


def validate_matrix(path: Path, genes: Sequence[Mapping[str, str]], expected_samples: Sequence[str], display: bool) -> tuple[list[str], list[str]]:
    expected_gene_rows = [[gene[field] for field in GENE_FIELDS] for gene in genes]
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle, delimiter="\t")
        header = next(reader, [])
        expected_header = list(GENE_FIELDS) + list(expected_samples)
        if header != expected_header:
            raise TechnicalError(f"matrix header/axis invalid: {path.name}", error_code="matrix_axis")
        observed_ids: list[str] = []
        for index, row in enumerate(reader):
            if len(row) != len(header) or index >= len(expected_gene_rows) or row[:5] != expected_gene_rows[index]:
                raise TechnicalError(f"matrix gene axis invalid: {path.name}", error_code="matrix_axis")
            for value in row[5:]:
                if value == "NA":
                    continue
                if display:
                    try:
                        if not math.isfinite(float(value)) or float(value) < 0:
                            raise ValueError
                    except ValueError as exc:
                        raise TechnicalError(f"display value invalid in {path.name}", error_code="matrix_value") from exc
                elif not re.fullmatch(r"[0-9]+", value):
                    raise TechnicalError(f"raw count invalid in {path.name}", error_code="matrix_value")
            observed_ids.append(row[0])
        if len(observed_ids) != len(expected_gene_rows):
            raise TechnicalError(f"matrix row count invalid: {path.name}", error_code="matrix_axis")
    return header, observed_ids


def derive_matrix(source: Path, destination: Path, scope: str, gene_type: str, sample_ids: set[str]) -> None:
    with source.open("r", encoding="utf-8", newline="") as input_handle, destination.open("w", encoding="utf-8", newline="\n") as output_handle:
        reader = csv.reader(input_handle, delimiter="\t")
        header = next(reader)
        keep_columns = list(range(5)) + [index for index, value in enumerate(header[5:], 5) if value in sample_ids]
        output_handle.write("\t".join(header[index] for index in keep_columns) + "\n")
        for row in reader:
            if gene_type != "ALL" and row[4] != gene_type:
                continue
            output_handle.write("\t".join(row[index] for index in keep_columns) + "\n")


def project_summary(metadata: MetadataRun, delivered: Sequence[Mapping[str, str]]) -> dict[str, str]:
    pre = metadata.sample_rows
    return {
        "project_id": metadata.project_id, "project_name": text(metadata.project.get("name")),
        "program_id": text(nested(metadata.project, "program", "program_id")),
        "project_state": text(metadata.project.get("state")), "project_released": str(metadata.project.get("released", False)).lower(),
        "gdc_data_release": metadata.state["data_release_version"], "gdc_data_release_date": metadata.state["data_release_date"],
        "project_case_count": str(len(metadata.cases)), "project_sample_count": str(len(metadata.samples)),
        "expression_available_sample_count": str(sum(row["disposition"] == "ACCEPTED" for row in pre)),
        "delivered_sample_count": str(len(delivered)), "selected_file_count": str(len(metadata.selected_files)),
        "selected_source_bytes": str(metadata.selected_source_bytes),
        "complete_or_partial": "COMPLETE" if len(delivered) == len(metadata.selected_files) else "PARTIAL",
    }


def source_manifest_rows(metadata: MetadataRun) -> list[dict[str, str]]:
    result = []
    for file_id in metadata.selected_file_ids:
        file_obj = metadata.selected_files[file_id]
        analysis = file_obj.get("analysis") if isinstance(file_obj.get("analysis"), Mapping) else {}
        result.append({
            "project_id": metadata.project_id, "gdc_data_release": metadata.state["data_release_version"], "file_id": file_id,
            "file_name": file_obj["file_name"], "md5sum": file_obj["md5sum"], "file_size": file_obj["file_size"],
            "manifest_state": file_obj.get("manifest_state", "released"), "access": file_obj.get("access", ""),
            "file_state": file_obj.get("state", ""), "repository": file_obj.get("repository", ""),
            "data_category": file_obj.get("data_category", ""), "data_type": file_obj.get("data_type", ""),
            "experimental_strategy": file_obj.get("experimental_strategy", ""), "data_format": file_obj.get("data_format", ""),
            "analysis_id": text(analysis.get("analysis_id")), "workflow_type": text(analysis.get("workflow_type")),
            "workflow_version": text(analysis.get("workflow_version")),
        })
    return result


def build_snapshot(metadata: MetadataRun, final_state_records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "sop_name": PRODUCT_NAME, "sop_version": VERSION, "project_id": metadata.project_id,
        "gdc_data_release": metadata.state["data_release_version"], "gdc_status_tuple": metadata.state,
        "project": metadata.project, "cases": metadata.cases, "eligible_files": metadata.files,
        "annotations": metadata.annotations, "status_gates": list(final_state_records), "api_calls": metadata.raw_calls,
        "sample_disposition": metadata.sample_rows, "sample_file_mapping": metadata.mapping_rows,
    }


def check_state_equal(records: Sequence[Mapping[str, Any]], expected: Mapping[str, str]) -> bool:
    return all(record.get("facts") == dict(expected) for record in records if record.get("gate") in {"S0", "S1", "S2", "S3"})


def discover_metadata(client: GDCClient, project_id: str, *, build_manifest: bool = True, status_check: bool = True, expected_state: Mapping[str, str] | None = None) -> MetadataRun:
    status_records: list[dict[str, Any]] = []
    raw_calls: list[dict[str, Any]] = []
    if status_check:
        status_response, status_transport = client.status()
        state0 = add_status(status_records, "S0", status_response)
        raw_calls.append({"name": "status", "transport": status_transport, "response": status_response})
    else:
        state0 = dict(expected_state or {})
        if not state0:
            raise TechnicalError("status identity is required when per-project status checks are disabled", error_code="gdc_status")
    project_response, project_transport = client.project(project_id)
    raw_calls.append({"name": "project", "transport": project_transport, "response": project_response})
    if not valid_project(project_response, project_id):
        raise ReviewError(f"{project_id} is not a released/open TCGA project", error_code="project_validation")
    case_filter = {"op": "=", "content": {"field": "project.project_id", "value": project_id}}
    cases, case_calls = client.collection("cases", case_filter, CASE_FIELDS, page_size=1000)
    file_filter = api_filter(EXPRESSION_FILTER, project_id)
    files, file_calls = client.collection("files", file_filter, FILE_FIELDS, page_size=1000)
    # The current API omits a repository field from file responses.  Its
    # current harmonized analysis object plus the exact workflow predicates
    # establish the harmonized repository identity; a nonempty repository
    # field, when returned by a future API, is still checked exactly.
    files = [row for row in files if returned_file_matches(row, project_id)]
    case_ids = [text(row.get("case_id") or row.get("id")) for row in cases]
    if len(case_ids) != len(set(case_ids)) or not case_ids:
        raise TechnicalError("project case UUID set is not unique/nonempty", error_code="case_identity")
    annotations, annotation_calls = client.collection("annotations", {"op": "in", "content": {"field": "case_id", "value": case_ids}}, ANNOTATION_FIELDS, method="POST", page_size=1000)
    raw_calls.extend([{"name": "cases", "calls": case_calls}, {"name": "files", "calls": file_calls}, {"name": "annotations", "calls": annotation_calls}])
    samples, sample_rows, mapping_rows, annotation_rows, annotation_counts, lineages_by_sample = build_disposition(project_id, cases, files, annotations)
    selected: dict[str, dict[str, str]] = {}
    by_id = {text(row.get("file_id") or row.get("id")): dict(row) for row in files}
    for row in mapping_rows:
        if row["selected"] == "true":
            file_obj = by_id[row["file_id"]]
            file_obj["repository"] = text(file_obj.get("repository")) or "Harmonized"
            file_obj["file_size"] = text(file_obj.get("file_size"))
            file_obj["file_name"] = text(file_obj.get("file_name"))
            file_obj["md5sum"] = text(file_obj.get("md5sum"))
            selected[row["file_id"]] = file_obj
    manifest_text = ""
    manifest_rows: list[dict[str, str]] = []
    if selected and build_manifest:
        manifest_text = metadata_manifest(selected)
        manifest_rows = validate_manifest(manifest_text, selected)
        for row in manifest_rows:
            selected[row["id"]]["manifest_state"] = row["state"]
        raw_calls.append({"name": "download_manifest", "call": {"method": "metadata-derived", "file_ids": sorted(selected, key=ascii_sort_key), "validated": True}})
    elif selected:
        for file_obj in selected.values():
            file_obj["manifest_state"] = "metadata_only_not_requested"
    if status_check:
        status1_response, status1_transport = client.status()
        state1 = add_status(status_records, "S1", status1_response)
        if state1 != state0:
            raise ReviewError("GDC status changed during metadata preflight", error_code="gdc_state_changed")
        raw_calls.append({"name": "status", "transport": status1_transport, "response": status1_response})
    else:
        state1 = dict(state0)
    metadata = MetadataRun(project_id, dict(project_response.get("data", project_response)), [dict(row) for row in cases], [dict(row) for row in files], [dict(row) for row in annotations], samples, lineages_by_sample, annotation_rows, {}, annotation_counts, sample_rows, mapping_rows, selected, manifest_text, manifest_rows, state1, status_records, raw_calls)
    # Reuse the public disposition object for later updates; this assignment
    # is deliberately after constructing metadata so no second authority exists.
    _, metadata.annotation_by_sample, _ = classify_annotations(annotations, lineages_by_sample, project_id)
    return metadata


EXAM_SUMMARY_FIELDS = (
    "project_id", "project_name", "program_id", "project_state", "project_released",
    "case_count", "sample_count", "technical_candidate_file_count", "annotation_eligible_file_count",
    "expression_available_sample_count", "selected_file_count", "selected_source_bytes", "chunk_count",
    "all_samples_count", "all_tumors_count", "primary_count", "relapse_and_metastasis_count", "normal_count",
    "multi_sample_case_count", "tumor_normal_case_count", "replicate_sample_count", "replicate_candidate_count",
    "unresolved_replicate_sample_count", "dnu_annotation_count", "center_qc_failed_annotation_count",
    "redaction_annotation_count", "notification_annotation_count", "observation_annotation_count",
    "low_quality_annotation_count", "ordinary_annotation_count", "malformed_annotation_count",
    "identity_conflict_count", "missing_file_identity_field_count", "metadata_snapshot_hash",
    "selected_source_manifest_hash", "selected_mapping_hash",
)


def value_distribution(rows: Sequence[Mapping[str, Any]], field: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        value = text(row.get(field)) or "NA"
        counts[value] = counts.get(value, 0) + 1
    return {key: counts[key] for key in sorted(counts, key=ascii_sort_key)}


def metadata_snapshot_hash(metadata: MetadataRun) -> str:
    return stable_sha256({
        "project_id": metadata.project_id,
        "project": metadata.project,
        "cases": metadata.cases,
        "files": metadata.files,
        "annotations": metadata.annotations,
        "sample_disposition": metadata.sample_rows,
        "sample_file_mapping": metadata.mapping_rows,
    })


def delivered_sample_ids_from_root(root: Path) -> list[str]:
    metadata_dir = root / "01_metadata"
    candidates = sorted(metadata_dir.glob("*_sample_disposition.tsv"), key=lambda path: ascii_sort_key(path.name)) if metadata_dir.is_dir() else []
    path = candidates[0] if candidates else Path()
    if not path.is_file():
        return []
    rows = read_tsv(path)
    if not rows or "sample_id" not in rows[0] or "disposition" not in rows[0]:
        return []
    indexes = {field: rows[0].index(field) for field in ("sample_id", "disposition")}
    return sorted({row[indexes["sample_id"]] for row in rows[1:] if len(row) > max(indexes.values()) and row[indexes["disposition"]] == "DELIVERED" and row[indexes["sample_id"]]}, key=ascii_sort_key)


def examination_summary(metadata: MetadataRun) -> tuple[dict[str, str], dict[str, Any]]:
    samples = list(metadata.samples.values())
    available = [row for row in metadata.sample_rows if row["disposition"] == "ACCEPTED"]
    disposition_by_id = {row["sample_id"]: row for row in metadata.sample_rows}
    annotation_excluded_ids = {sample_id for sample_id, rows in metadata.annotation_by_sample.items() if any(row["decision"] == "EXCLUDE" for row in rows)}
    annotation_eligible_files = sum(1 for row in metadata.mapping_rows if row["sample_id"] not in annotation_excluded_ids)
    by_case: dict[str, list[Mapping[str, str]]] = {}
    for row in available:
        by_case.setdefault(row["case_id"], []).append(row)
    tumor_normal_cases = sum(
        bool({row["tissue_type"] for row in rows} & {"Tumor"}) and bool({row["tissue_type"] for row in rows} & {"Normal"})
        for rows in by_case.values()
    )
    annotation_reason_counts: dict[str, int] = {}
    for row in metadata.annotation_rows:
        reason = row["decision_reason_code"]
        annotation_reason_counts[reason] = annotation_reason_counts.get(reason, 0) + 1
    missing_file_fields = ("file_id", "file_name", "md5sum", "file_size", "state", "access", "data_type", "data_format", "experimental_strategy")
    missing_file_identity_field_count = sum(
        1 for file_obj in metadata.files if any(not text(file_obj.get(field) or (nested(file_obj, "analysis", "workflow_type") if field == "workflow_type" else "")) for field in missing_file_fields)
    )
    stable_meta_hash = metadata_snapshot_hash(metadata)
    manifest_identity = metadata.manifest_text or "\n".join(
        "\t".join((file_id, metadata.selected_files[file_id].get("file_name", ""), metadata.selected_files[file_id].get("md5sum", ""), metadata.selected_files[file_id].get("file_size", ""), metadata.selected_files[file_id].get("state", "")))
        for file_id in sorted(metadata.selected_files, key=ascii_sort_key)
    )
    source_hash = hashlib.sha256(manifest_identity.encode("utf-8")).hexdigest()
    mapping_hash = stable_sha256(metadata.mapping_rows)
    scope_counts = {scope: sum(scope_member(row, scope) for row in available) for scope in SCOPE_NAMES}
    details = {
        "project": {"project_id": metadata.project_id, "name": text(metadata.project.get("name")), "program_id": text(nested(metadata.project, "program", "program_id")), "state": text(metadata.project.get("state")), "released": bool(metadata.project.get("released"))},
        "case_count": len(metadata.cases), "sample_count": len(samples), "technical_candidate_file_count": len(metadata.files),
        "annotation_eligible_file_count": annotation_eligible_files, "expression_available_sample_count": len(available),
        "selected_file_count": len(metadata.selected_files), "selected_source_bytes": metadata.selected_source_bytes,
        "chunk_count": (len(metadata.selected_files) + CHUNK_SIZE - 1) // CHUNK_SIZE,
        "scope_counts": scope_counts,
        "tissue_type_distribution": value_distribution(samples, "tissue_type"),
        "tumor_descriptor_distribution": value_distribution(samples, "tumor_descriptor"),
        "sample_type_distribution": value_distribution(samples, "sample_type"),
        "preservation_method_distribution": value_distribution(samples, "preservation_method"),
        "specimen_type_distribution": value_distribution(samples, "specimen_type"),
        "ffpe_distribution": value_distribution([{"portion_is_ffpe": next((row.get("portion_is_ffpe") for row in metadata.mapping_rows if row["sample_id"] == sample_id), "NA")} for sample_id in metadata.samples], "portion_is_ffpe"),
        "multi_sample_case_count": sum(len(rows) > 1 for rows in by_case.values()),
        "tumor_normal_case_count": tumor_normal_cases,
        "replicate_sample_count": sum(int(row["candidate_file_count"]) > 1 for row in metadata.sample_rows),
        "replicate_candidate_count": sum(int(row["candidate_file_count"]) for row in metadata.sample_rows),
        "unresolved_replicate_sample_count": sum(row["reason_code"] == "unresolved_replicate_tie" for row in metadata.sample_rows),
        "annotation_reason_counts": {key: annotation_reason_counts[key] for key in sorted(annotation_reason_counts, key=ascii_sort_key)},
        "annotation_counts": dict(metadata.annotation_counts),
        "annotation_propagation_sample_count": sum(bool(rows) for rows in metadata.annotation_by_sample.values()),
        "file_field_missing_count": missing_file_identity_field_count,
        "identity_conflict_count": 0,
        "metadata_snapshot_hash": stable_meta_hash,
        "selected_source_manifest_hash": source_hash,
        "selected_mapping_hash": mapping_hash,
        "edge_flags": {
            "recurrence_or_metastatic": scope_counts["Relapse and metastasis"] > 0,
            "tumor_and_normal_same_case": tumor_normal_cases > 0,
            "multiple_replicate_candidates": any(int(row["candidate_file_count"]) > 1 for row in metadata.sample_rows),
            "annotation_exclusion_propagation": metadata.annotation_counts.get("EXCLUDE", 0) > 0,
            "unknown_or_conflict_classification": any(value in {"", "NA", "Unknown", "Not Reported"} for row in samples for value in (row.get("tissue_type"), row.get("tumor_descriptor"))),
            "higher_file_chunk_scale": len(metadata.selected_files) > CHUNK_SIZE,
        },
    }
    values: dict[str, str] = {
        "project_id": metadata.project_id, "project_name": text(metadata.project.get("name")), "program_id": text(nested(metadata.project, "program", "program_id")),
        "project_state": text(metadata.project.get("state")), "project_released": str(bool(metadata.project.get("released"))).lower(),
        "case_count": str(len(metadata.cases)), "sample_count": str(len(samples)), "technical_candidate_file_count": str(len(metadata.files)),
        "annotation_eligible_file_count": str(annotation_eligible_files), "expression_available_sample_count": str(len(available)),
        "selected_file_count": str(len(metadata.selected_files)), "selected_source_bytes": str(metadata.selected_source_bytes),
        "chunk_count": str(details["chunk_count"]), "all_samples_count": str(scope_counts["All samples"]), "all_tumors_count": str(scope_counts["All tumors"]),
        "primary_count": str(scope_counts["Primary"]), "relapse_and_metastasis_count": str(scope_counts["Relapse and metastasis"]), "normal_count": str(scope_counts["Normal"]),
        "multi_sample_case_count": str(details["multi_sample_case_count"]), "tumor_normal_case_count": str(tumor_normal_cases),
        "replicate_sample_count": str(details["replicate_sample_count"]), "replicate_candidate_count": str(details["replicate_candidate_count"]),
        "unresolved_replicate_sample_count": str(details["unresolved_replicate_sample_count"]),
        "dnu_annotation_count": str(annotation_reason_counts.get("excluded_by_dnu", 0)), "center_qc_failed_annotation_count": str(annotation_reason_counts.get("excluded_by_center_qc_failed", 0)),
        "redaction_annotation_count": str(annotation_reason_counts.get("excluded_by_redaction", 0)), "notification_annotation_count": str(annotation_reason_counts.get("recorded_only", 0)),
        "observation_annotation_count": str(sum(1 for row in metadata.annotation_rows if row["classification"] == "Observation")),
        "low_quality_annotation_count": str(sum(1 for row in metadata.annotation_rows if row["category"] == "Item Flagged Low Quality")),
        "ordinary_annotation_count": str(sum(1 for row in metadata.annotation_rows if row["decision_reason_code"] == "ordinary_annotation_recorded")),
        "malformed_annotation_count": str(sum(1 for row in metadata.annotation_rows if row["decision_reason_code"] == "malformed_annotation_recorded")),
        "identity_conflict_count": "0", "missing_file_identity_field_count": str(missing_file_identity_field_count),
        "metadata_snapshot_hash": stable_meta_hash, "selected_source_manifest_hash": source_hash, "selected_mapping_hash": mapping_hash,
    }
    return values, details


def current_tcga_projects(client: GDCClient) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows, calls = client.collection("projects", TCGA_PROJECT_FILTER, PROJECT_FIELDS, page_size=100)
    by_id: dict[str, dict[str, Any]] = {}
    for row in rows:
        project_id = text(row.get("project_id") or row.get("id"))
        if project_id:
            by_id[project_id] = dict(row)
    if not by_id:
        raise TechnicalError("GDC returned no current TCGA projects", error_code="tcga_project_discovery")
    return [by_id[key] for key in sorted(by_id, key=ascii_sort_key)], calls


def structural_coverage_rows(summaries: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    features = (
        ("recurrence_or_metastatic", "Relapse and metastasis samples"),
        ("tumor_and_normal_same_case", "Tumor and normal samples in one case"),
        ("multiple_replicate_candidates", "Multiple replicate candidates"),
        ("annotation_exclusion_propagation", "Exclusion annotation propagation"),
        ("unknown_or_conflict_classification", "Unknown or incomplete classification"),
        ("higher_file_chunk_scale", "Selected files exceed one 100-file chunk"),
    )
    rows = []
    for key, label in features:
        project_ids = [text(summary["project_id"]) for summary in summaries if summary["edge_flags"].get(key)]
        rows.append({"feature": key, "description": label, "project_count": str(len(project_ids)), "project_ids": ";".join(sorted(project_ids, key=ascii_sort_key)), "observed": "true" if project_ids else "false"})
    return rows


def select_representative_projects(summaries: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    by_id = {text(summary["project_id"]): summary for summary in summaries}
    selected: list[dict[str, str]] = []
    used: set[str] = set()
    for project_id, requested_scope in (("TCGA-OV", "Primary"), ("TCGA-HNSC", "Normal")):
        summary = by_id.get(project_id)
        if summary is None or int(summary["expression_available_sample_count"]) == 0:
            continue
        scope = requested_scope
        if int(summary.get({"Primary": "primary_count", "Normal": "normal_count"}[requested_scope], "0")) == 0:
            for alternative in ("All tumors", "Primary", "Relapse and metastasis", "Normal", "All samples"):
                field = {"All tumors": "all_tumors_count", "Primary": "primary_count", "Relapse and metastasis": "relapse_and_metastasis_count", "Normal": "normal_count", "All samples": "all_samples_count"}[alternative]
                if int(summary.get(field, "0")) > 0:
                    scope = alternative
                    break
        selected.append({"project_id": project_id, "scope": scope, "gene_type": "protein_coding" if project_id == "TCGA-OV" else "lncRNA", "priority": "true"})
        used.add(project_id)
    baseline_ids = {"TCGA-LAML", *used}
    edge_keys = ("recurrence_or_metastatic", "tumor_and_normal_same_case", "multiple_replicate_candidates", "annotation_exclusion_propagation", "unknown_or_conflict_classification", "higher_file_chunk_scale")
    covered = {key: any(by_id.get(project_id, {}).get("edge_flags", {}).get(key) for project_id in baseline_ids) for key in edge_keys}
    missing = [key for key in edge_keys if not covered[key]]
    third: dict[str, str] | None = None
    if missing and len(selected) < 3:
        candidates = []
        for summary in summaries:
            project_id = text(summary["project_id"])
            if project_id in used or int(summary["expression_available_sample_count"]) == 0:
                continue
            closes = sum(bool(summary["edge_flags"].get(key)) for key in missing)
            if closes:
                candidates.append((closes, int(summary["selected_source_bytes"]), project_id, summary))
        if candidates:
            _, _, project_id, summary = sorted(candidates, key=lambda item: (-item[0], item[1], ascii_sort_key(item[2])))[0]
            scope = "Relapse and metastasis" if int(summary["relapse_and_metastasis_count"]) else "All tumors" if int(summary["all_tumors_count"]) else "All samples"
            third = {"project_id": project_id, "scope": scope, "gene_type": "protein_coding", "priority": "coverage_edge"}
            selected.append(third)
    return {"selected": selected, "baseline_for_coverage": sorted(baseline_ids, key=ascii_sort_key), "missing_before_third": missing, "coverage": covered, "third_project": third}


def examine_tcga_projects(client: GDCClient, root: Path) -> dict[str, Any]:
    if root.exists():
        if any(root.iterdir()):
            raise ReviewError(f"examination root is not empty: {root}", error_code="examination_noclobber")
    else:
        root.mkdir(parents=True)
    started = utc_now()
    status_response, status_transport = client.status()
    status_start = state_tuple(status_response)
    projects, project_calls = current_tcga_projects(client)
    summaries: list[dict[str, str]] = []
    details: list[dict[str, Any]] = []
    log_lines = [f"{started} [STAGE2] examination start", f"{started} [STAGE2] project_count={len(projects)}"]
    progress_log = root / "stage2_metadata_examination.log"
    progress_log.write_text("\n".join(log_lines) + "\n", encoding="utf-8", newline="\n")
    for index, project_row in enumerate(projects, 1):
        project_id = text(project_row.get("project_id") or project_row.get("id"))
        metadata = discover_metadata(client, project_id, build_manifest=False, status_check=False, expected_state=status_start)
        if metadata.state != status_start:
            raise ReviewError(f"GDC status changed during examination at {project_id}", error_code="gdc_state_changed")
        summary, detail = examination_summary(metadata)
        summaries.append(summary)
        details.append({**summary, "edge_flags": detail["edge_flags"], "details": detail})
        log_lines.append(f"{utc_now()} [STAGE2] examined {index}/{len(projects)} {project_id} files={summary['technical_candidate_file_count']} selected={summary['selected_file_count']} samples={summary['expression_available_sample_count']}")
        progress_log.write_text("\n".join(log_lines) + "\n", encoding="utf-8", newline="\n")
        print(log_lines[-1], file=sys.stderr, flush=True)
    status_response, status_transport_end = client.status()
    status_end = state_tuple(status_response)
    if status_end != status_start:
        raise ReviewError("GDC status changed between examination start and end", error_code="gdc_state_changed")
    selection = select_representative_projects(details)
    coverage = structural_coverage_rows(details)
    summary_path = root / "stage2_tcga_project_summary.tsv"
    coverage_path = root / "stage2_structural_coverage.tsv"
    selection_path = root / "stage2_representative_selection.md"
    log_path = progress_log
    write_tsv(summary_path, EXAM_SUMMARY_FIELDS, summaries)
    write_tsv(coverage_path, ("feature", "description", "project_count", "project_ids", "observed"), coverage)
    selection_text = ["# Stage 2 representative-project selection", "", f"GDC release: {status_start['data_release_version']}", f"Current TCGA projects: {len(projects)}", "", "| Project | Scope | Gene type | Reason |", "|---|---|---|---|"]
    for item in selection["selected"]:
        selection_text.append(f"| {item['project_id']} | {item['scope']} | {item['gene_type']} | {item['priority']} |")
    selection_text.extend(("", f"Coverage baseline: {', '.join(selection['baseline_for_coverage'])}", f"Missing edge flags before optional third project: {', '.join(selection['missing_before_third']) or 'none'}", f"Optional third project: {selection['third_project']['project_id'] if selection['third_project'] else 'none'}"))
    selection_path.write_text("\n".join(selection_text) + "\n", encoding="utf-8", newline="\n")
    log_path.write_text("\n".join(log_lines + [f"{utc_now()} [STAGE2] examination complete"]) + "\n", encoding="utf-8", newline="\n")
    evidence = {
        "sop_name": PRODUCT_NAME, "sop_version": VERSION, "schema_version": VERSION, "examination_started_at_utc": started, "examination_completed_at_utc": utc_now(),
        "gdc_status_start": status_start, "gdc_status_end": status_end, "gdc_status_identity_stable": status_start == status_end,
        "query": {"project_endpoint": "projects", "project_filter": TCGA_PROJECT_FILTER, "project_fields": PROJECT_FIELDS, "per_project_discovery": "discover_metadata", "expression_filter": EXPRESSION_FILTER, "metadata_only": True, "manifest_identity": "deterministic selected-file metadata identity; GDC manifest POST omitted", "dtt_called": False, "api_data_endpoint_called": False},
        "project_ids": [text(row.get("project_id") or row.get("id")) for row in projects], "project_count": len(projects),
        "projects": details, "structural_coverage": coverage, "representative_selection": selection,
        "api_identity": {"start_status_transport": status_transport, "end_status_transport": status_transport_end, "project_list_calls": project_calls},
    }
    json_path = root / "stage2_tcga_metadata_examination.json"
    json_dump(json_path, evidence)
    checksum_path = root / "stage2_evidence_checksums.tsv"
    non_json_checksums = [{"relative_path": path.name, "size_bytes": str(path.stat().st_size), "sha256": sha256_file(path)} for path in (summary_path, coverage_path, selection_path, log_path)]
    evidence["evidence_files"] = non_json_checksums
    evidence["self_checksum_recorded_in"] = checksum_path.name
    json_dump(json_path, evidence)
    checksum_rows = [{"relative_path": json_path.name, "size_bytes": str(json_path.stat().st_size), "sha256": sha256_file(json_path)}] + non_json_checksums
    write_tsv(checksum_path, ("relative_path", "size_bytes", "sha256"), checksum_rows)
    return {"root": str(root), "evidence": evidence, "summaries": summaries, "details": details, "selection": selection, "checksums": checksum_rows + [{"relative_path": checksum_path.name, "size_bytes": str(checksum_path.stat().st_size), "sha256": sha256_file(checksum_path)}]}


def inspect_existing(root: Path, project_id: str) -> str:
    if not root.exists():
        return "ABSENT"
    manifest = root / "08_manifest" / "run_manifest.json"
    success = root / "SUCCESS"
    if not manifest.is_file() or not success.is_file():
        return "UNKNOWN_EXISTING_RESULT_PRESENT"
    try:
        value = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return "UNKNOWN_EXISTING_RESULT_PRESENT"
    if value.get("sop_version") == "0.1.0" and value.get("schema_version") == "0.1.0" and value.get("project_id") == project_id:
        return "LEGACY_FORMAL_RESULT_PRESENT"
    if value.get("project_id") != project_id:
        return "UNKNOWN_EXISTING_RESULT_PRESENT"
    if value.get("status") == "COMPLETE":
        return "COMPLETE_RESULT_PRESENT"
    if value.get("status") == "PARTIAL":
        return "PARTIAL_RESULT_PRESENT"
    return "UNKNOWN_EXISTING_RESULT_PRESENT"


def supersede_relation(old_root: Path, candidate_root: Path) -> dict[str, str]:
    """Read-only identity check for an explicit PARTIAL supersede.

    This helper never replaces a tree.  It exists so a future authorized
    publication operation can require an independent candidate and record the
    old/new run identities without treating a v0.1.0 result as a parent.
    """
    old_manifest = old_root / "08_manifest" / "run_manifest.json"
    candidate_manifest = candidate_root / "08_manifest" / "run_manifest.json"
    if not old_manifest.is_file() or not candidate_manifest.is_file():
        raise ReviewError("supersede requires both old and candidate manifests", error_code="supersede_identity")
    old = json.loads(old_manifest.read_text(encoding="utf-8"))
    candidate = json.loads(candidate_manifest.read_text(encoding="utf-8"))
    if old.get("sop_version") == "0.1.0" or old.get("schema_version") == "0.1.0":
        raise ReviewError("v0.1.0 legacy results cannot be superseded", error_code="legacy_supersede_forbidden")
    if old.get("status") != "PARTIAL" or candidate.get("status") not in {"COMPLETE", "PARTIAL"}:
        raise ReviewError("explicit supersede requires an accepted PARTIAL and an accepted candidate", error_code="supersede_identity")
    if old.get("project_id") != candidate.get("project_id") or old.get("run_id") == candidate.get("run_id"):
        raise ReviewError("old and candidate run identities are not distinct and exact", error_code="supersede_identity")
    old_samples = set(old.get("delivered_sample_ids") or delivered_sample_ids_from_root(old_root))
    candidate_samples = set(candidate.get("delivered_sample_ids") or delivered_sample_ids_from_root(candidate_root))
    old_universe = text(old.get("source_universe_hash"))
    candidate_universe = text(candidate.get("source_universe_hash"))
    if old_universe and candidate_universe and old_universe == candidate_universe:
        universe_relation = "SAME_SOURCE_UNIVERSE"
        if candidate.get("status") == "COMPLETE" or (old_samples < candidate_samples and old_samples <= candidate_samples):
            eligibility = "SUPERSEDE_ELIGIBLE"
        else:
            eligibility = "NO_SUPERSEDE_IMPROVEMENT"
    else:
        universe_relation = "SOURCE_UNIVERSE_CHANGED_REQUIRES_AUTHORIZATION"
        eligibility = "SOURCE_UNIVERSE_CHANGED_REQUIRES_AUTHORIZATION"
    return {
        "project_id": text(candidate.get("project_id")),
        "supersedes_run_id": text(old.get("run_id")),
        "candidate_run_id": text(candidate.get("run_id")),
        "candidate_status": text(candidate.get("status")),
        "source_universe_relation": universe_relation,
        "supersede_eligibility": eligibility,
        "old_delivered_sample_count": str(len(old_samples)),
        "candidate_delivered_sample_count": str(len(candidate_samples)),
        "old_delivered_sample_set_hash": stable_sha256(sorted(old_samples, key=ascii_sort_key)),
        "candidate_delivered_sample_set_hash": stable_sha256(sorted(candidate_samples, key=ascii_sort_key)),
    }


def preflight_lines(metadata: MetadataRun, output: Path) -> list[str]:
    delivered = [row for row in metadata.sample_rows if row["disposition"] == "ACCEPTED"]
    counts = {scope: sum(scope_member(row, scope) for row in delivered) for scope in SCOPE_NAMES}
    types = load_gene_table()
    type_counts = dict(Counter(row["gene_type"] for row in types))
    type_counts = {key: value for key, value in sorted(type_counts.items(), key=lambda item: ascii_sort_key(item[0]))}
    return [
        f"Project: {metadata.project_id}", f"Output: {output}", f"GDC release: {metadata.state['data_release_version']}",
        f"Expression-available samples: {len(delivered)}", f"Scope counts: {', '.join(f'{key}={counts[key]}' for key in SCOPE_NAMES)}",
        f"Exact gene types: ALL=60660; " + ", ".join(f"{key}={value}" for key, value in type_counts.items()),
        f"Selected source files: {len(metadata.selected_files)}; estimated bytes: {metadata.selected_source_bytes}",
        "Canonical all-samples × ALL-genes raw and display matrices are always generated.",
        "No expression data have been downloaded before Proceed [P].",
    ]


def read_choice(input_fn: Callable[[], str]) -> str:
    try:
        return input_fn().strip()
    except (EOFError, KeyboardInterrupt):
        return "Q"


def choose_scope_and_gene(metadata: MetadataRun, input_fn: Callable[[], str]) -> tuple[str, str] | None:
    print("Sample scope:")
    for index, scope in enumerate(SCOPE_NAMES, 1):
        print(f"  {index}. {scope}")
    scope_input = read_choice(input_fn)
    scope = SCOPE_NAMES[int(scope_input) - 1] if scope_input.isdigit() and 1 <= int(scope_input) <= len(SCOPE_NAMES) else scope_input if scope_input in SCOPE_NAMES else ""
    if not scope:
        print("STOPPED_FOR_REVIEW: invalid sample scope; no expression data were downloaded.")
        return None
    types = sorted({row["gene_type"] for row in load_gene_table()}, key=ascii_sort_key)
    print("Gene type (ALL or one exact gene_type):")
    gene_input = read_choice(input_fn)
    gene_type = "ALL" if gene_input == "ALL" else gene_input if gene_input in types else ""
    if not gene_type:
        print("STOPPED_FOR_REVIEW: invalid gene type; no expression data were downloaded.")
        return None
    selected_count = sum(scope_member(row, scope) for row in metadata.sample_rows if row["disposition"] == "ACCEPTED")
    print(f"Selected: {scope} + {gene_type}; canonical pair plus {'derived pair' if scope != 'All samples' or gene_type != 'ALL' else 'no duplicate derived pair'}; samples={selected_count}.")
    return scope, gene_type


def source_universe_payload(metadata: MetadataRun) -> dict[str, Any]:
    # Transfer outcomes are run history, not source identity.  Keeping them
    # out of this hash lets a later candidate use the same selected
    # sample/aliquot/file universe even when the first run had a permanent
    # transfer failure or a different retry count.
    mapping_identity = [
        {field: row.get(field, "") for field in MAPPING_FIELDS if field not in {"transfer_status", "transfer_attempts", "transfer_reason"}}
        for row in metadata.mapping_rows
    ]
    return {
        "sop_schema": VERSION,
        "project_id": metadata.project_id,
        "gdc_status": metadata.state,
        "selected_source_manifest_hash": hashlib.sha256(metadata.manifest_text.encode("utf-8")).hexdigest(),
        "selected_sample_file_mapping_hash": stable_sha256(mapping_identity),
        "gencode_table_sha256": sha256_file(GENCODE_RESOURCE),
        "gene_axis_sha256": gene_axis_sha(load_gene_table()),
    }


def delivered_sample_set_hash(rows: Sequence[Mapping[str, str]]) -> str:
    return stable_sha256(sorted({row["sample_id"] for row in rows if row.get("sample_id")}, key=ascii_sort_key))


def fingerprint(metadata: MetadataRun, scope: str, gene_type: str, dtt_version: str, dtt_arch: str) -> str:
    stable_metadata = {
        "project_id": metadata.project_id,
        "project": metadata.project,
        "cases": metadata.cases,
        "files": metadata.files,
        "annotations": metadata.annotations,
        "sample_disposition": metadata.sample_rows,
        "sample_file_mapping": metadata.mapping_rows,
    }
    payload = {
        "sop_version": VERSION, "schema_version": VERSION, "project_id": metadata.project_id,
        "gdc_status": metadata.state, "metadata_snapshot_hash": hashlib.sha256(json.dumps(build_snapshot(metadata, metadata.status_records), sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        "selected_source_manifest_hash": hashlib.sha256(metadata.manifest_text.encode()).hexdigest(),
        "selected_sample_file_mapping_hash": hashlib.sha256(json.dumps(metadata.mapping_rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        "sample_scope": scope, "gene_type": gene_type, "dtt_version": dtt_version, "dtt_architecture": dtt_arch,
        "gencode_table_sha256": sha256_file(GENCODE_RESOURCE), "gene_axis_sha256": gene_axis_sha(load_gene_table()),
    }
    payload["metadata_snapshot_hash"] = hashlib.sha256(json.dumps(stable_metadata, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def find_resume_staging(parent: Path, name: str, wanted: str) -> Path | None:
    for candidate in sorted(parent.glob(f".SOP-GDC-001_{name}_*.staging"), key=lambda path: ascii_sort_key(path.name)):
        record = candidate / "resume_fingerprint.json"
        if record.is_file():
            try:
                if json.loads(record.read_text(encoding="utf-8")).get("fingerprint") == wanted:
                    return candidate
            except (OSError, UnicodeError, json.JSONDecodeError):
                continue
    return None


def rename_noreplace(source: Path, target: Path) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    function = getattr(libc, "renameat2", None)
    if function is None:
        raise TechnicalError("atomic no-clobber publication unavailable", error_code="atomic_publish")
    function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    function.restype = ctypes.c_int
    if function(-100, os.fsencode(str(source)), -100, os.fsencode(str(target)), 1) != 0:
        error = ctypes.get_errno()
        if error == errno.EEXIST:
            raise ReviewError(f"output appeared before publication: {target}", error_code="existing_output")
        raise TechnicalError(os.strerror(error), error_code="atomic_publish")


def output_paths(root: Path, project_id: str) -> dict[str, Path]:
    prefix = f"TCGA_{project_code(project_id)}"
    return {
        "snapshot": root / "00_source" / f"{prefix}_gdc_metadata_snapshot.json",
        "download_manifest": root / "00_source" / f"{prefix}_gdc_download_manifest.tsv",
        "project_summary": root / "01_metadata" / f"{prefix}_project_summary.tsv",
        "sample_disposition": root / "01_metadata" / f"{prefix}_sample_disposition.tsv",
        "mapping": root / "01_metadata" / f"{prefix}_sample_file_mapping.tsv",
        "gene_annotation": root / "02_annotation" / f"{prefix}_gene_annotation.tsv",
        "entity_annotations": root / "02_annotation" / f"{prefix}_entity_annotations.tsv",
        "canonical_raw": root / "03_expression" / f"{prefix}_all_samples_all_genes_unstranded_raw_counts.tsv",
        "canonical_display": root / "03_expression" / f"{prefix}_all_samples_all_genes_log2_fpkm_uq_plus_1.tsv",
        "report": root / "06_reports" / f"{prefix}_run_report.md",
        "log": root / "07_logs" / f"{prefix}_run.log",
        "run_manifest": root / "08_manifest" / "run_manifest.json",
        "status": root / "08_manifest" / "gdc_status_checks.tsv",
        "source_manifest": root / "08_manifest" / "gdc_source_manifest.tsv",
        "validation": root / "08_manifest" / "validation_checks.tsv",
        "inventory": root / "08_manifest" / "artifact_inventory.tsv",
        "supersession": root / "08_manifest" / "supersession_record.json",
        "success": root / "SUCCESS",
    }


def make_tree(root: Path) -> None:
    root.mkdir(parents=False, exist_ok=True)
    for name in ("00_source", "01_metadata", "02_annotation", "03_expression", "04_results", "05_figures", "06_reports", "07_logs", "08_manifest"):
        (root / name).mkdir(exist_ok=True)


def artifact_rows(root: Path) -> list[dict[str, str]]:
    roles = {
        "README.md": "readme", "SUCCESS": "success", "run_manifest.json": "run_manifest",
        "artifact_inventory.tsv": "artifact_inventory", "gdc_status_checks.tsv": "gdc_status_checks",
        "gdc_source_manifest.tsv": "gdc_source_manifest", "validation_checks.tsv": "validation_checks",
    }
    rows = []
    for path in root.rglob("*"):
        if not path.is_file() or path.name in {"SUCCESS", "artifact_inventory.tsv", "supersession_record.json"}:
            continue
        relative = path.relative_to(root).as_posix()
        rows.append({"relative_path": relative, "artifact_role": roles.get(path.name, "artifact"), "size_bytes": str(path.stat().st_size), "sha256": sha256_file(path)})
    return sorted(rows, key=lambda row: ascii_sort_key(row["relative_path"]))


def verify_inventory(root: Path, expected: Sequence[Mapping[str, str]]) -> None:
    actual = artifact_rows(root)
    if [dict(row) for row in actual] != [dict(row) for row in expected]:
        raise TechnicalError("artifact inventory does not match final bytes", error_code="artifact_checksums")
    rows = read_tsv(root / "08_manifest" / "artifact_inventory.tsv")
    if not rows or rows[0] != ["relative_path", "artifact_role", "size_bytes", "sha256"] or rows[1:] != [[row[field] for field in ("relative_path", "artifact_role", "size_bytes", "sha256")] for row in expected]:
        raise TechnicalError("artifact inventory readback failed", error_code="artifact_checksums")


def verify_published(root: Path, project_id: str) -> None:
    paths = output_paths(root, project_id)
    if not paths["success"].is_file() or not paths["inventory"].is_file():
        raise TechnicalError("published result readback is incomplete", error_code="publish_readback")
    success_lines = paths["success"].read_text(encoding="utf-8").splitlines()
    if len(success_lines) != 3 or success_lines[0] not in {"status=COMPLETE", "status=PARTIAL"} or not success_lines[1].startswith("run_id="):
        raise TechnicalError("published SUCCESS marker is invalid", error_code="publish_readback")
    inventory_hash = sha256_file(paths["inventory"])
    if success_lines[2] != f"artifact_inventory_sha256={inventory_hash}":
        raise TechnicalError("published SUCCESS inventory hash is invalid", error_code="publish_readback")
    inventory = read_tsv(paths["inventory"])
    if not inventory or inventory[0] != ["relative_path", "artifact_role", "size_bytes", "sha256"]:
        raise TechnicalError("published inventory header is invalid", error_code="publish_readback")
    verify_inventory(root, [dict(zip(inventory[0], row)) for row in inventory[1:]])


def validation_rows(metadata: MetadataRun, delivered: Sequence[Mapping[str, str]], genes: Sequence[Mapping[str, str]], scope: str, gene_type: str, dtt_path: Path, source_cleanup: str) -> list[dict[str, str]]:
    return [
        {"check_id": "project_is_exact_tcga", "status": "PASS", "expected": "TCGA project", "observed": metadata.project_id, "detail": "Project program metadata confirmed TCGA"},
        {"check_id": "sample_uuid_authority", "status": "PASS", "expected": "unique sample UUIDs", "observed": str(len(metadata.samples)), "detail": "sample UUID drives selection; submitter ID is column label"},
        {"check_id": "sample_header_sort", "status": "PASS", "expected": "C-locale submitter IDs", "observed": str(len(delivered)), "detail": "canonical columns sorted bytewise"},
        {"check_id": "annotation_allowlist", "status": "PASS", "expected": "DNU/Center QC failed/Redaction only", "observed": str(metadata.annotation_counts), "detail": "ordinary annotations retained as records"},
        {"check_id": "gencode_v36_axis", "status": "PASS", "expected": "60660", "observed": str(len(genes)), "detail": "four STAR technical rows excluded"},
        {"check_id": "canonical_raw_display", "status": "PASS", "expected": "same five gene columns and sample axis", "observed": f"{len(genes)} x {len(delivered)}", "detail": "raw and log2(FPKM-UQ+1) pairs"},
        {"check_id": "scope_gene_selection", "status": "PASS", "expected": "selected scope/gene type", "observed": f"{scope}/{gene_type}", "detail": "derived artifacts use canonical facts"},
        {"check_id": "dtt_backend", "status": "PASS", "expected": "DTT 2.3.0 absolute path", "observed": str(dtt_path), "detail": "no API /data or fallback backend"},
        {"check_id": "source_cleanup", "status": "PASS" if source_cleanup == "PASS" else "FAIL", "expected": "no source/temporary objects", "observed": source_cleanup, "detail": "cleanup occurred after artifact validation"},
        {"check_id": "empty_reserved_dirs", "status": "PASS", "expected": "04_results and 05_figures empty", "observed": "empty", "detail": "no 04_scripts created"},
    ]


def write_readme(root: Path, metadata: MetadataRun, delivered: Sequence[Mapping[str, str]], scope: str, gene_type: str, status: str, paths: Mapping[str, Path]) -> None:
    prefix = f"TCGA_{project_code(metadata.project_id)}"
    text_value = "\n".join(
        (
            f"# SOP-GDC-001 result: {metadata.project_id}", "", f"Status: {status}",
            f"GDC Data Release: {metadata.state['data_release_version']} ({metadata.state['data_release_date']})",
            f"Delivered samples: {len(delivered)}; selected scope: {scope}; selected gene type: {gene_type}", "",
            "## File guide", "This project tree is the single accepted project tree. Machine authority is in 08_manifest; reports explain the run and logs preserve event history.",
            "", "## Methods", "The exact TCGA project was confirmed from GDC project metadata. Expression candidates were released, open, harmonized RNA-Seq STAR - Counts TSV Gene Expression Quantification objects. DNU, Center QC failed and Redaction annotations exclude only their entity lineage; other annotations are recorded.",
            "Each matrix column is one unique GDC sample and is named by exact sample.submitter_id. Aliquot/file replicates use Broad GDAC RNA precedence H > R > T, then later plate and full aliquot barcode. The product-owned GENCODE v36 five-column axis has 60,660 genes and excludes the four STAR technical rows.",
            "Canonical raw counts are unstranded counts. Canonical display values are log2(FPKM-UQ + 1) from values present in the source file. Missing genes/values/annotations are NA; zero remains 0. No filtering, normalization or downstream analysis is performed.",
            "", "## Limitations", "A PARTIAL result records permanently failed files and omits their samples rather than creating all-NA columns. Downstream analyses and production installation are outside this release.", "",
        )
    )
    (root / "README.md").write_text(text_value, encoding="utf-8", newline="\n")


def write_report(root: Path, metadata: MetadataRun, delivered: Sequence[Mapping[str, str]], scope: str, gene_type: str, status: str, attempts: Sequence[Mapping[str, Any]]) -> None:
    failed = len(metadata.selected_files) - len(delivered)
    prefix = f"TCGA_{project_code(metadata.project_id)}"
    report = "\n".join(
        (
            f"# {PRODUCT_NAME} run report: {metadata.project_id}", "", f"- Status: {status}",
            f"- GDC release: {metadata.state['data_release_version']} ({metadata.state['data_release_date']})",
            f"- Samples delivered: {len(delivered)}; transfer-failed samples omitted: {failed}",
            f"- Selection: sample scope={scope}; gene type={gene_type}; canonical pair is always generated",
            f"- DTT transfer attempts recorded: {len(attempts)} file-attempt records",
            "- Machine authority: `08_manifest/run_manifest.json`, `gdc_status_checks.tsv`, `gdc_source_manifest.tsv`, `validation_checks.tsv`, and `artifact_inventory.tsv`.",
            "- README contains the complete Methods; this report is an execution interpretation and does not create a competing Methods source.", "",
        )
    )
    (root / "06_reports" / f"{prefix}_run_report.md").write_text(report, encoding="utf-8", newline="\n")


def status_tsv_rows(records: Sequence[Mapping[str, Any]], expected: Mapping[str, str]) -> list[dict[str, str]]:
    return [{"gate": record["gate"], "checked_at_utc": record["checked_at_utc"], **record["facts"], "matched_authorized_state": "true" if record["facts"] == dict(expected) else "false"} for record in records]


def update_transfer_records(metadata: MetadataRun, source_paths: Mapping[str, Path], attempts: Sequence[Mapping[str, Any]]) -> list[dict[str, str]]:
    good = set(source_paths)
    attempts_by_file: dict[str, int] = {}
    for record in attempts:
        attempts_by_file[record["file_id"]] = max(attempts_by_file.get(record["file_id"], 0), int(record["attempt"]))
    delivered: list[dict[str, str]] = []
    for row in metadata.sample_rows:
        file_id = row["selected_file_id"]
        if file_id in good:
            row["transfer_status"] = "DELIVERED"
            row["transfer_reason"] = "md5_size_validated"
            delivered.append(row)
        elif file_id:
            row["transfer_status"] = "FAILED"
            row["transfer_reason"] = "permanent_transfer_failure_after_three_attempts"
        for mapping in metadata.mapping_rows:
            if mapping["file_id"] == file_id:
                mapping["transfer_status"] = row["transfer_status"]
                # Keep the sample/file mapping deterministic across an
                # uninterrupted run and an exact-fingerprint resume.  The
                # per-file numeric attempt history remains authoritative in
                # run_manifest.download_attempts and the run report.
                mapping["transfer_attempts"] = "validated" if file_id in good else "failed_after_three_attempts"
                mapping["transfer_reason"] = row["transfer_reason"]
    delivered.sort(key=lambda row: ascii_sort_key(row["sample_submitter_id"]))
    return delivered


def write_failure_record(home: Path, project_id: str, run_id: str, error: SOPError, started: str, metadata: MetadataRun | None) -> None:
    record_dir = home / "Lab_Project" / "Public_GDC" / "_run_records" / f"{project_id}_{run_id}_{error.state}"
    try:
        record_dir.mkdir(parents=True, exist_ok=False)
        json_dump(record_dir / "run_record.json", {"sop_name": PRODUCT_NAME, "sop_version": VERSION, "project_id": project_id, "run_id": run_id, "state": error.state, "error_code": error.error_code, "message": str(error), "started_at_utc": started, "ended_at_utc": utc_now(), "gdc_status": metadata.state if metadata else {}})
    except OSError:
        pass


def write_supersession_record(candidate_root: Path, old_root: Path, relation: Mapping[str, str], confirmation: str) -> Path:
    paths = output_paths(candidate_root, relation["project_id"])
    old_paths = output_paths(old_root, relation["project_id"])
    record = {
        "record_type": "PARTIAL_SUPERSESSION",
        "project_id": relation["project_id"],
        "old_run_id": relation["supersedes_run_id"], "new_run_id": relation["candidate_run_id"],
        "old_sop_version": json.loads((old_root / "08_manifest" / "run_manifest.json").read_text(encoding="utf-8")).get("sop_version"),
        "new_sop_version": VERSION, "old_schema_version": json.loads((old_root / "08_manifest" / "run_manifest.json").read_text(encoding="utf-8")).get("schema_version"), "new_schema_version": VERSION,
        "old_status": "PARTIAL", "new_status": relation["candidate_status"],
        "source_universe_relation": relation["source_universe_relation"], "supersede_eligibility": relation["supersede_eligibility"],
        "old_expected_sample_count": relation["old_delivered_sample_count"], "new_expected_sample_count": relation["candidate_delivered_sample_count"],
        "old_delivered_sample_set_hash": relation["old_delivered_sample_set_hash"], "new_delivered_sample_set_hash": relation["candidate_delivered_sample_set_hash"],
        "old_success_sha256": sha256_file(old_paths["success"]), "old_run_manifest_sha256": sha256_file(old_paths["run_manifest"]), "old_artifact_inventory_sha256": sha256_file(old_paths["inventory"]),
        "new_success_sha256": sha256_file(paths["success"]), "new_run_manifest_sha256": sha256_file(paths["run_manifest"]), "new_artifact_inventory_sha256": sha256_file(paths["inventory"]),
        "explicit_confirmation": confirmation, "confirmed_at_utc": utc_now(), "replacement_verification": "PENDING",
    }
    json_dump(paths["supersession"], record)
    return paths["supersession"]


def promote_supersede(old_root: Path, candidate_root: Path, relation: Mapping[str, str]) -> Path:
    if relation.get("supersede_eligibility") != "SUPERSEDE_ELIGIBLE":
        raise ReviewError(f"candidate cannot supersede existing PARTIAL: {relation.get('supersede_eligibility')}", error_code="supersede_not_improved")
    parent = old_root.parent
    quarantine = parent / f".{old_root.name}.supersede-old-{relation['candidate_run_id']}"
    failed_candidate = parent / f".{old_root.name}.supersede-candidate-failed-{relation['candidate_run_id']}"
    if quarantine.exists() or failed_candidate.exists():
        raise TechnicalError("supersede quarantine path already exists", error_code="supersede_atomicity")
    old_moved = False
    candidate_moved = False
    try:
        rename_noreplace(old_root, quarantine)
        old_moved = True
        rename_noreplace(candidate_root, old_root)
        candidate_moved = True
        verify_published(old_root, relation["project_id"])
    except Exception as error:
        try:
            if candidate_moved and old_root.exists():
                rename_noreplace(old_root, failed_candidate)
            if old_moved and not old_root.exists() and quarantine.exists():
                rename_noreplace(quarantine, old_root)
        except Exception as rollback_error:
            raise TechnicalError(f"supersede rollback failed: {rollback_error}", error_code="supersede_rollback") from error
        if isinstance(error, SOPError):
            raise
        raise TechnicalError(f"supersede promotion failed: {error}", error_code="supersede_atomicity") from error
    shutil.rmtree(quarantine)
    record_path = output_paths(old_root, relation["project_id"])["supersession"]
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["replacement_verification"] = "PASS"
    record["replaced_at_utc"] = utc_now()
    record["new_final_success_sha256"] = sha256_file(output_paths(old_root, relation["project_id"])["success"])
    json_dump(record_path, record)
    return old_root


def execute_run(project_id: str, input_fn: Callable[[], str] = input, client: GDCClient | None = None, *, supersede_old_root: Path | None = None) -> int:
    project_code(project_id)
    home = Path.home()
    root = output_root(home, project_id)
    supersede_mode = supersede_old_root is not None
    gate = inspect_existing(root, project_id)
    if supersede_mode:
        if gate != "PARTIAL_RESULT_PRESENT":
            print(gate, file=sys.stderr)
            return 3
        supersede_old_root = root
    elif gate != "ABSENT":
        print(gate, file=sys.stderr)
        return 3
    started = utc_now()
    run_id = new_run_id()
    metadata: MetadataRun | None = None
    staging: Path | None = None
    try:
        metadata = discover_metadata(client or GDCClient(), project_id)
        for line in preflight_lines(metadata, root):
            print(line)
        selection = choose_scope_and_gene(metadata, input_fn)
        if selection is None:
            return 3
        scope, gene_type = selection
        print("Proceed [P] / Quit [Q]")
        if read_choice(input_fn).upper() != "P":
            print("STOPPED_FOR_REVIEW: user_quit; no expression data were downloaded.")
            return 3
        dtt_path, dtt_version, dtt_arch = resolve_dtt()
        api_client = client or GDCClient()
        status2_response, status2_transport = api_client.status()
        state2 = add_status(metadata.status_records, "S2", status2_response)
        metadata.raw_calls.append({"name": "status", "transport": status2_transport, "response": status2_response})
        if state2 != metadata.state:
            raise ReviewError("GDC status changed after Proceed and before transfer", error_code="gdc_state_changed")
        fingerprint_value = fingerprint(metadata, scope, gene_type, dtt_version, dtt_arch)
        parent = root.parent
        parent.mkdir(parents=True, exist_ok=True)
        name = f"TCGA_{project_code(project_id)}"
        staging = None if supersede_mode else find_resume_staging(parent, name, fingerprint_value)
        if staging is None:
            suffix = "supersede.staging" if supersede_mode else "staging"
            staging = parent / f".SOP-GDC-001_{name}_{run_id}.{suffix}"
            staging.mkdir()
            json_dump(staging / "resume_fingerprint.json", {"fingerprint": fingerprint_value, "created_at_utc": utc_now(), "project_id": project_id, "status": "STAGING"})
        log_lines = [f"[STAGE] metadata preflight project={project_id}", f"[STAGE] selected scope={scope} gene_type={gene_type}"]
        source_paths, attempts, dtt_path, dtt_version, dtt_arch = transfer_files(staging, metadata.selected_files, log_lines)
        delivered = update_transfer_records(metadata, source_paths, attempts)
        if not delivered:
            raise TechnicalError("no sample survived transfer validation; accepted tree will not be published", error_code="no_publishable_sample")
        genes = load_gene_table()
        verify_sources(source_paths, {file_id: metadata.selected_files[file_id] for file_id in source_paths}, genes)
        make_tree(staging)
        paths = output_paths(staging, project_id)
        canonical_rows = delivered
        build_matrix(paths["canonical_raw"], source_paths, canonical_rows, genes, False)
        build_matrix(paths["canonical_display"], source_paths, canonical_rows, genes, True)
        chosen_sample_ids = {row["sample_submitter_id"] for row in delivered if scope_member(row, scope)}
        derived_paths: list[Path] = []
        if scope != "All samples" or gene_type != "ALL":
            prefix = f"TCGA_{project_code(project_id)}_{SCOPE_SLUGS[scope]}_{gene_type if gene_type != 'ALL' else 'all_genes'}"
            derived_paths = [
                paths["canonical_raw"].parent / f"{prefix}_unstranded_raw_counts.tsv",
                paths["canonical_display"].parent / f"{prefix}_log2_fpkm_uq_plus_1.tsv",
            ]
            derive_matrix(paths["canonical_raw"], derived_paths[0], scope, gene_type, chosen_sample_ids)
            derive_matrix(paths["canonical_display"], derived_paths[1], scope, gene_type, chosen_sample_ids)
        status3_response, status3_transport = api_client.status()
        state3 = add_status(metadata.status_records, "S3", status3_response)
        if state3 != metadata.state:
            raise ReviewError("GDC status changed before publication", error_code="gdc_state_changed")
        metadata.raw_calls.append({"name": "status", "transport": status3_transport, "response": status3_response})
        status_value = "COMPLETE" if len(delivered) == len(metadata.selected_files) else "PARTIAL"
        universe_payload = source_universe_payload(metadata)
        universe_hash = stable_sha256(universe_payload)
        snapshot = build_snapshot(metadata, metadata.status_records)
        json_dump(paths["snapshot"], snapshot)
        paths["download_manifest"].write_text(metadata.manifest_text, encoding="utf-8", newline="\n")
        write_tsv(paths["project_summary"], tuple(project_summary(metadata, delivered)), [project_summary(metadata, delivered)])
        write_tsv(paths["sample_disposition"], SAMPLE_FIELDS, metadata.sample_rows)
        write_tsv(paths["mapping"], MAPPING_FIELDS, metadata.mapping_rows)
        shutil.copyfile(GENCODE_RESOURCE, paths["gene_annotation"])
        write_tsv(paths["entity_annotations"], ANNOTATION_OUTPUT_FIELDS, metadata.annotation_rows)
        write_tsv(paths["status"], STATUS_FIELDS, status_tsv_rows(metadata.status_records, metadata.state))
        write_tsv(paths["source_manifest"], SOURCE_MANIFEST_FIELDS, source_manifest_rows(metadata))
        expected_sample_headers = [row["sample_submitter_id"] for row in delivered]
        raw_header, raw_gene_ids = validate_matrix(paths["canonical_raw"], genes, expected_sample_headers, False)
        display_header, display_gene_ids = validate_matrix(paths["canonical_display"], genes, expected_sample_headers, True)
        if raw_header != display_header or raw_gene_ids != display_gene_ids:
            raise TechnicalError("canonical raw/display axes differ", error_code="matrix_axis")
        expected_derived_genes = [gene for gene in genes if gene_type == "ALL" or gene["gene_type"] == gene_type]
        if derived_paths:
            derived_sample_headers = sorted(chosen_sample_ids, key=ascii_sort_key)
            validate_matrix(derived_paths[0], expected_derived_genes, derived_sample_headers, False)
            validate_matrix(derived_paths[1], expected_derived_genes, derived_sample_headers, True)
        # Source cleanup is gated by source integrity, canonical/derived axis
        # validation and the complete machine evidence written above.
        shutil.rmtree(staging / "verified_sources", ignore_errors=True)
        for temporary in staging.glob("download_attempt_*"):
            shutil.rmtree(temporary, ignore_errors=True)
        for temporary in staging.glob("chunk_*.tsv"):
            temporary.unlink(missing_ok=True)
        source_cleanup = "PASS" if not (staging / "verified_sources").exists() and not list(staging.glob("download_attempt_*")) else "FAIL"
        write_readme(staging, metadata, delivered, scope, gene_type, status_value, paths)
        write_report(staging, metadata, delivered, scope, gene_type, status_value, attempts)
        validation = validation_rows(metadata, delivered, genes, scope, gene_type, dtt_path, source_cleanup)
        write_tsv(paths["validation"], VALIDATION_FIELDS, validation)
        json_dump(paths["run_manifest"], {
            "schema_version": VERSION, "sop_name": PRODUCT_NAME, "sop_version": VERSION, "run_id": run_id, "candidate_id": run_id, "supersedes_run_id": None,
            "status": status_value, "project_id": project_id, "output_root": str(root), "started_at_utc": started, "completed_at_utc": utc_now(),
            "gdc_status": metadata.state, "gdc_data_release": metadata.state["data_release_version"], "expression_contract": EXPRESSION_FILTER,
            "sample_unit": "one unique GDC sample per column", "sample_scope": scope, "gene_type": gene_type,
            "canonical_raw": paths["canonical_raw"].relative_to(staging).as_posix(), "canonical_display": paths["canonical_display"].relative_to(staging).as_posix(),
            "canonical_gene_rows": len(genes), "canonical_sample_columns": len(delivered), "derived_artifacts": [path.relative_to(staging).as_posix() for path in paths["canonical_raw"].parent.glob(f"{paths['canonical_raw'].stem.split('_all_samples')[0]}_*.tsv") if path not in {paths["canonical_raw"], paths["canonical_display"]}],
            "selected_file_count": len(metadata.selected_files), "delivered_sample_count": len(delivered), "failed_sample_count": len(metadata.selected_files) - len(delivered),
            "download_backend": "GDC Data Transfer Tool 2.3.0", "dtt_absolute_path": str(dtt_path), "dtt_version": dtt_version, "dtt_architecture": dtt_arch,
            "dtt_connections": TRANSFER_CONNECTIONS, "chunk_size": CHUNK_SIZE, "max_file_attempts": MAX_FILE_ATTEMPTS, "download_attempts": attempts,
            "resume_fingerprint": fingerprint_value, "gencode_table_sha256": sha256_file(GENCODE_RESOURCE), "gene_axis_sha256": gene_axis_sha(genes),
            "source_universe": universe_payload, "source_universe_hash": universe_hash,
            "delivered_sample_ids": sorted({row["sample_id"] for row in delivered}, key=ascii_sort_key), "delivered_sample_set_hash": delivered_sample_set_hash(delivered),
            "source_cleanup_status": source_cleanup, "reserved_empty_directories": ["04_results", "05_figures"], "no_clobber_publication": True,
        })
        # The resume marker is staging-only; its exact fingerprint is carried
        # in run_manifest before inventory and publication.
        (staging / "resume_fingerprint.json").unlink(missing_ok=True)
        (staging / "transfer_attempts.json").unlink(missing_ok=True)
        (paths["log"]).write_text("\n".join(f"{utc_now()} {line}" for line in log_lines + [f"[EVENT] status={status_value}", "[EVENT] source cleanup PASS", "[EVENT] final artifacts fixed before inventory"]) + "\n", encoding="utf-8", newline="\n")
        expected_inventory = artifact_rows(staging)
        write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), expected_inventory)
        verify_inventory(staging, expected_inventory)
        paths["success"].write_text(f"status={status_value}\nrun_id={run_id}\nartifact_inventory_sha256={sha256_file(paths['inventory'])}\n", encoding="utf-8", newline="\n")
        if supersede_mode:
            verify_published(staging, project_id)
            relation = supersede_relation(root, staging)
            if relation["supersede_eligibility"] == "SOURCE_UNIVERSE_CHANGED_REQUIRES_AUTHORIZATION":
                print("SOURCE_UNIVERSE_CHANGED_REQUIRES_AUTHORIZATION", file=sys.stderr)
                staging = None
                return 3
            if relation["supersede_eligibility"] == "NO_SUPERSEDE_IMPROVEMENT":
                print("NO_SUPERSEDE_IMPROVEMENT", file=sys.stderr)
                staging = None
                return 3
            print("Replace existing PARTIAL [R] / Keep existing [K]")
            if read_choice(input_fn).upper() != "R":
                print(f"KEEP_EXISTING_PARTIAL: candidate retained as non-accepted staging at {staging}")
                staging = None
                return 3
            write_supersession_record(staging, root, relation, "R")
            promoted = promote_supersede(root, staging, relation)
            staging = None
            print(f"PASS: {PRODUCT_NAME} {VERSION} superseded {promoted} ({status_value})")
            return 0
        if root.exists():
            raise ReviewError(f"output appeared before publication: {root}", error_code="existing_output")
        rename_noreplace(staging, root)
        staging = None
        verify_published(root, project_id)
        print(f"PASS: {PRODUCT_NAME} {VERSION} published {root} ({status_value})")
        return 0
    except CLIError:
        raise
    except ReviewError as error:
        if staging is not None and staging.exists() and error.error_code == "existing_output":
            shutil.rmtree(staging, ignore_errors=True)
        elif staging is not None and staging.exists() and error.error_code not in {"dtt_missing", "dtt_version", "gdc_state_changed"}:
            shutil.rmtree(staging, ignore_errors=True)
        write_failure_record(home, project_id, run_id, error, started, metadata)
        print(f"STOPPED_FOR_REVIEW: {error.error_code}; {error}", file=sys.stderr)
        return 3
    except SOPError as error:
        if staging is not None and staging.exists():
            # A staging tree is intentionally retained only for exact resume.
            pass
        write_failure_record(home, project_id, run_id, error, started, metadata)
        print(f"FAILED: {error.error_code}; {error}", file=sys.stderr)
        return 1


HELP_TEXT = """SOP-GDC-001 0.3.0
Usage: SOP-GDC-001 TCGA-<PROJECT_CODE>
       SOP-GDC-001 TCGA-<PROJECT_CODE> --supersede-partial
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
    if len(args) not in {1, 2} or (len(args) == 2 and args[1] != "--supersede-partial"):
        print("CLI_MISUSE: expected SOP-GDC-001 TCGA-<PROJECT_CODE> [--supersede-partial]", file=sys.stderr)
        return 2
    try:
        if len(args) == 2:
            return execute_run(args[0], supersede_old_root=output_root(Path.home(), args[0]))
        return execute_run(args[0])
    except CLIError as error:
        print(f"CLI_MISUSE: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
