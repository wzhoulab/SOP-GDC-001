#!/usr/bin/env python3
"""SOP-GDC-001 v1.2.2: dual-platform CLI and bundled runtime path.

The module intentionally keeps one execution core. GDC API calls are the
metadata plane; the only expression transfer backend is the dispatcher-selected
release-owned GDC Data Transfer Tool 2.3 in a validated bundle.
"""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import ctypes
import errno
import fcntl
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Iterator, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PRODUCT_NAME = "SOP-GDC-001"
VERSION = "1.2.2"
# Accepted-result manifests from these versions remain loadable so that an
# existing COMPLETE result keeps its no-clobber protection and an existing
# PARTIAL result can still be repaired under its frozen plan after upgrade.
ACCEPTED_RESULT_VERSIONS = frozenset({"0.3.0", "1.0.0", "1.1.0", "1.2.0", "1.2.1", VERSION})
# only these accepted-result versions enter additive local reuse
REUSABLE_CORE_VERSIONS = frozenset({"1.1.0", "1.2.0", "1.2.1", VERSION})
API_BASE = "https://api.gdc.cancer.gov"
USER_AGENT = f"{PRODUCT_NAME}/{VERSION}"
RELEASE_ROOT = Path(__file__).resolve().parent
PYTHON_ROOT = RELEASE_ROOT / "python"
if not PYTHON_ROOT.is_dir():
    raise RuntimeError(f"product Python source directory is unavailable: {PYTHON_ROOT}")
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))
import platform_runtime


GENCODE_RESOURCE = RELEASE_ROOT / "resources" / "gencode_v36_gene_table.tsv"
GENCODE_PROVENANCE = RELEASE_ROOT / "resources" / "gencode_v36_provenance.json"
TRANSFER_VERSION = "2.3.0"
DTT_SHA256_BY_PLATFORM = {
    key: value["dtt_binary_sha256"] for key, value in platform_runtime.PLATFORM_SPECS.items()
}
DTT_TEST_PATH: Path | None = None
DTT_TEST_SHA256: str | None = None
GENCODE_TABLE_SHA256 = "ae202ea47fcb72eb926887bb4e52979f5b8650b29d4fe5ae499f20de8b841355"
GENCODE_PROVENANCE_SHA256 = "0cbb30918aba4466b3ec9c973ea3d2f6afcade7e6f5aafaa4a38416f3035163d"
TRANSFER_CONNECTIONS = 4
# One DTT invocation covers at most 50 selected files.  Each selected file is
# exactly one GDC sample, so a chunk boundary is also a real 50-sample progress
# boundary rather than an arbitrary technical batch.
CHUNK_SIZE = 50
MAX_FILE_ATTEMPTS = 3
MATRIX_SAMPLE_BLOCK_SIZE = 16
MANAGEMENT_COMMANDS = frozenset({"--version", "--help", "--list", "--doctor", "--maintain"})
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
# The numbered Gene type menu shows the common choices.  The parenthetical is
# display text only; the internal value remains the exact gene_type "miRNA".
# An exact gene_type from the current GENCODE v36 reference that is not listed
# here remains an accepted input (for example TEC or processed_pseudogene), so
# the menu does not narrow the supported selection grammar.
GENE_TYPE_MENU = (
    ("All", "ALL"),
    ("protein_coding", "protein_coding"),
    ("lncRNA", "lncRNA"),
    ("miRNA (GDC miRNA-seq recommended; backup only)", "miRNA"),
    ("snRNA", "snRNA"),
    ("snoRNA", "snoRNA"),
    ("rRNA", "rRNA"),
)
SMALL_RNA_GENE_TYPES = ("miRNA", "snRNA", "snoRNA", "rRNA")

# ---------------------------------------------------------------------------
# v1.2.0 accepted-core reuse and TCGA-BRCA subtype classification.
#
# The classification authority is one pinned published supplementary table.
# Its exact SHA-256 is verified before any value is consumed, it is parsed with
# a narrow standard-library reader for this exact workbook, and the raw
# artifact is never published or redistributed.  The two systems are
# independent: neither may infer, repair, fill, or override the other.
# ---------------------------------------------------------------------------
SUBTYPE_SYSTEMS = ("clinical_receptor", "pam50")
SUBTYPE_PROJECT_ID = "TCGA-BRCA"
SUBTYPE_SYSTEM_LABELS = {"clinical_receptor": "Clinical receptor", "pam50": "PAM50"}
SUBTYPE_ELIGIBLE_SCOPES = frozenset({"All samples", "All tumors", "Primary"})
SUBTYPE_SOURCE_ID = "thennavan2021_data_s1"
SUBTYPE_EVIDENCE = {
    "source_id": SUBTYPE_SOURCE_ID,
    "citation": "Thennavan et al., Cell Genomics 2021;1(3):100067",
    "doi": "10.1016/j.xgen.2021.100067",
    "pmcid": "PMC9028992",
    "artifact_name": "mmc2.xlsx",
    "artifact_sha256": "a14aafe4acc0700d4d0a40032904380988ba266b3d226ee8e8540df0cc8d623f",
    "worksheet": "TCGA Histologic type annotation",
    "identity_field": "CLID",
    "tumor_or_normal_field": "Tumor or Normal",
    "archive_url": "https://www.ebi.ac.uk/europepmc/webservices/rest/PMC9028992/supplementaryFiles",
    "archive_member": "mmc2.xlsx",
    "fields": {
        "pam50": "PAM50 and Claudin-low (CLOW) Molecular Subtype",
        "er": "er_status_by_ihc",
        "pr": "pr_status_by_ihc",
        "her2": "HER2.newly.derived",
    },
}
SUBTYPE_REQUIRED_HEADERS = (
    SUBTYPE_EVIDENCE["identity_field"],
    SUBTYPE_EVIDENCE["tumor_or_normal_field"],
    SUBTYPE_EVIDENCE["fields"]["pam50"],
    SUBTYPE_EVIDENCE["fields"]["er"],
    SUBTYPE_EVIDENCE["fields"]["pr"],
    SUBTYPE_EVIDENCE["fields"]["her2"],
)
SUBTYPE_CLASSES = {
    "pam50": (
        ("luminal_a", "Luminal A"),
        ("luminal_b", "Luminal B"),
        ("her2_enriched", "HER2-enriched"),
        ("basal_like", "Basal-like"),
        ("normal_like", "Normal-like"),
        ("unclassified", "Unclassified"),
    ),
    "clinical_receptor": (
        ("hr_pos_her2_neg", "HR+/HER2-"),
        ("hr_pos_her2_pos", "HR+/HER2+"),
        ("hr_neg_her2_pos", "HR-/HER2+"),
        ("tnbc", "TNBC"),
        ("unclassified", "Unclassified"),
    ),
}
PAM50_PUBLISHED_CLASSES = {
    "LumA": "Luminal A",
    "LumB": "Luminal B",
    "HER2E": "HER2-enriched",
    "Basal": "Basal-like",
    "normal-like": "Normal-like",
}
PAM50_CLOW_VALUE = "CLOW"
PAM50_TRUE_NORMAL_VALUE = "True Normal"
PAM50_PUBLISHED_VOCABULARY = frozenset({*PAM50_PUBLISHED_CLASSES, PAM50_CLOW_VALUE, PAM50_TRUE_NORMAL_VALUE})
TUMOR_OR_NORMAL_VOCABULARY = frozenset({"Tumor", "normal"})
RECEPTOR_PUBLISHED_VOCABULARY = {
    "er_status_by_ihc": frozenset({"Positive", "Negative", "[Not Evaluated]", "Indeterminate", "Not Applicable", "N/A"}),
    "pr_status_by_ihc": frozenset({"Positive", "Negative", "[Not Evaluated]", "Indeterminate", "Not Applicable", "N/A"}),
    "HER2.newly.derived": frozenset({"Positive", "Negative", "Indeterminate", "CopyNum Not Available", "Not Applicable", "N/A"}),
}
SUBTYPE_ASSIGNMENT_FIELDS = (
    "classification_system", "generation_run_id", "case_id", "case_submitter_id",
    "sample_id", "sample_submitter_id", "classification_status", "assigned_class",
    "mapping_status", "mapping_reason_code", "evidence_record_id", "evidence_value",
    "evidence_source_id",
)
CLID_RE = re.compile(r"^TCGA-[A-Z0-9]{2}-[A-Z0-9]{4}-\d{2}[A-Z]$")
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
PROJECT_FIELDS = "project_id,name,program.name"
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
SAMPLE_IDENTITY_FIELDS = ("case_id", "case_submitter_id", "sample_id", "sample_submitter_id",
                          "sample_type", "tissue_type", "tumor_descriptor")
LINEAGE_FIELDS = (*SAMPLE_IDENTITY_FIELDS, "portion_id", "portion_submitter_id", "analyte_id",
                  "analyte_submitter_id", "aliquot_id", "aliquot_submitter_id")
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
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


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


def publish_text_no_replace(path: Path, value: str) -> None:
    """Publish one text record atomically without replacing an existing path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            descriptor = -1
            handle.write(value)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
    finally:
        if descriptor != -1:
            os.close(descriptor)
        temporary.unlink(missing_ok=True)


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
    if not isinstance(data, Mapping):
        return {"data_release_version": "", "data_release_date": "", "api_status": "", "api_tag": "", "api_commit": ""}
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

    def notifications(self) -> tuple[dict[str, Any], dict[str, Any]]:
        return self.json_request("notifications")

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
            if observed_total < 0 or count < 0:
                raise TechnicalError(f"Invalid pagination response from {endpoint}", error_code="pagination")
            page = data["hits"]
            if len(page) != count or (total is not None and total != observed_total) or count > page_size:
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
    if file_id and any(not isinstance(case, Mapping) or nested(case, "project", "project_id") != project_id for case in cases):
        raise ReviewError("file crosses project boundaries", error_code="file_identity_conflict")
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
        if key in unique and unique[key] != row:
            raise ReviewError("conflicting records for the same aliquot", error_code="file_identity_conflict")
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
    # Descriptive fields such as tissue type are not lineage identifiers.
    return {project_id} | {value for key, value in lineage.items() if key.endswith("_id") and value}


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


@dataclass(frozen=True)
class LocalDispatch:
    outcome: str
    root: Path
    staging: Path | None = None
    accepted: dict[str, Any] | None = None
    reason: str = ""


def add_status(status_records: list[dict[str, Any]], gate: str, response: Mapping[str, Any]) -> dict[str, str]:
    facts = state_tuple(response)
    status_records.append({"gate": gate, "checked_at_utc": utc_now(), "facts": facts, "response": response})
    if not valid_release_identity(facts):
        raise TechnicalError(f"GDC status tuple incomplete or not OK at {gate}", error_code="gdc_status")
    return facts


def valid_release_identity(facts: Mapping[str, Any]) -> bool:
    version = text(facts.get("data_release_version"))
    return (
        facts.get("api_status") == "OK"
        and re.fullmatch(r"[0-9]+\.[0-9]+", version) is not None
        and bool(text(facts.get("data_release_date")))
        and bool(text(facts.get("api_tag")))
        and bool(text(facts.get("api_commit")))
    )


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
    seen_files: set[str] = set()
    # A missing parent can hide a DNU or redaction. Reconcile candidate
    # aliquots against the case endpoint before applying any exclusions.
    case_aliquots: dict[str, list[dict[str, str]]] = {}
    for row in lineages_for_file({"cases": cases}, project_id):
        case_aliquots.setdefault(row["aliquot_id"], []).append(row)
    aliquot_names: dict[str, str] = {}
    file_aliquots: dict[str, tuple[str, ...]] = {}
    required = ("sample_type", "file_id", "file_name", *(key for key in LINEAGE_FIELDS if key.endswith("_id")))
    lineages_by_sample: dict[str, list[dict[str, str]]] = {sample_id: [] for sample_id in samples}
    for file_obj in files:
        lineages = lineages_for_file(file_obj, project_id)
        sample_ids = {row["sample_id"] for row in lineages if row["sample_id"]}
        if len(lineages) != 1 or len(sample_ids) != 1:
            invalid_files.append(text(file_obj.get("file_id") or file_obj.get("id")))
            continue
        lineage = lineages[0]
        parents = case_aliquots.get(lineage["aliquot_id"], [])
        sample = samples.get(lineage["sample_id"])
        identity = tuple(lineage[key] for key in LINEAGE_FIELDS)
        if (not sample or any(not lineage[key] for key in required) or lineage["file_id"] in seen_files
                or any(lineage[key] != sample[key] for key in SAMPLE_IDENTITY_FIELDS)
                or any(lineage[key] != parent[key] for parent in parents for key in LINEAGE_FIELDS)
                or file_aliquots.setdefault(lineage["aliquot_id"], identity) != identity
                or aliquot_names.setdefault(lineage["aliquot_submitter_id"], lineage["aliquot_id"]) != lineage["aliquot_id"]):
            invalid_files.append(lineage["file_id"])
            continue
        seen_files.add(lineage["file_id"])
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
    try:
        platform_key = platform_runtime.resolve_platform()
    except platform_runtime.PlatformError as exc:
        raise ReviewError(str(exc), error_code="unsupported_platform") from exc
    relative = platform_runtime.platform_spec(platform_key)["dtt_relative_path"]
    bundled = RELEASE_ROOT.joinpath(*PurePosixPath(relative).parts)
    release_manifest = RELEASE_ROOT / "RELEASE_MANIFEST.json"
    if not release_manifest.is_file():
        release_manifest = RELEASE_ROOT.parent / "RELEASE_MANIFEST.json"
    if release_manifest.is_file():
        path = bundled
    else:
        if DTT_TEST_PATH is None or DTT_TEST_SHA256 is None:
            raise ReviewError("release-owned DTT is unavailable outside an installed or extracted bundle", error_code="dtt_missing")
        path = Path(DTT_TEST_PATH)
        try:
            mode = path.lstat().st_mode
        except OSError as exc:
            raise ReviewError("test DTT is unavailable", error_code="dtt_missing") from exc
        if stat.S_ISLNK(mode) or not stat.S_ISREG(mode) or not mode & stat.S_IXUSR or sha256_file(path) != DTT_TEST_SHA256:
            raise ReviewError("test DTT identity is invalid", error_code="dtt_identity")
        result = subprocess.run([str(path), "--version"], check=False, capture_output=True, text=True, timeout=30)
        if result.returncode != 0 or (result.stdout + " " + result.stderr).strip() != "2.3":
            raise ReviewError("test DTT version is invalid", error_code="dtt_version")
        return path, TRANSFER_VERSION, platform_key
    try:
        platform_runtime.validate_dtt(path, platform_key, execute_version=True)
    except platform_runtime.PlatformError as exc:
        raise ReviewError(str(exc), error_code="dtt_identity") from exc
    return path, TRANSFER_VERSION, platform_key


def write_chunk_manifest(path: Path, selected: Mapping[str, Mapping[str, str]], ids: Sequence[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write("id\tfilename\tmd5\tsize\tstate\n")
        for file_id in ids:
            row = selected[file_id]
            handle.write("\t".join((file_id, row["file_name"], row["md5sum"], row["file_size"], "released")) + "\n")


def transfer_files(staging: Path, selected: Mapping[str, Mapping[str, str]], log_lines: list[str]) -> tuple[dict[str, Path], list[dict[str, Any]], Path, str, str, str]:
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
    # Progress counts verified unique samples in the current selection set.
    # source_paths only gains a key after size+md5 validation, so retries and
    # repeated attempts cannot be double counted, and a resumed verified source
    # is counted once as a reuse rather than as a new network download.
    reused = len(source_paths)
    downloads = 0
    total = len(selected)
    next_report_node = 50
    last_reported = -1

    def report(done: int, *, final: bool = False) -> None:
        nonlocal next_report_node, last_reported
        while next_report_node <= done:
            if done != last_reported:
                print(f"Downloaded: {done}/{total} samples", flush=True)
                last_reported = done
            next_report_node += 50
        if final and done != last_reported:
            print(f"Downloaded: {done}/{total} samples", flush=True)
            last_reported = done

    if source_paths:
        log_lines.append(f"[EVENT] resumed validated sources={len(source_paths)} pending={len(pending)}")
        print(f"Reused: {len(source_paths)}/{total} samples were already verified in this staging area and are reused; {len(pending)} samples require transfer.", flush=True)
        report(len(source_paths))
    try:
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
                    downloads += 1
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
                        report(len(source_paths))
                    elif attempt_number >= MAX_FILE_ATTEMPTS:
                        pending.discard(file_id)
                shutil.rmtree(attempt_dir, ignore_errors=True)
                manifest_path.unlink(missing_ok=True)
                json_dump(attempt_record_path, attempts)
    finally:
        # A catchable interruption or transfer failure still reports the known
        # actual verified count; m is never forced and a count already printed
        # as the last line is not repeated.
        report(len(source_paths), final=True)
    backend = (f"GDC Data Transfer Tool {dtt_version} download calls this run: {downloads}. "
               f"Verified local sources reused: {reused}.")
    log_lines.append(f"[EVENT] {backend}")
    return source_paths, attempts, dtt_path, dtt_version, dtt_arch, backend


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


def derive_matrix(source: Path, destination: Path, gene_type: str, sample_ids: set[str]) -> None:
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


def displayable_metadata_value(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and not any(ord(char) < 32 for char in value)


def current_tcga_projects(client: GDCClient) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    rows, calls = client.collection("projects", TCGA_PROJECT_FILTER, PROJECT_FIELDS, page_size=100)
    validated: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, Mapping):
            raise TechnicalError("GDC project record is malformed", error_code="tcga_project_schema")
        project_id = row.get("project_id")
        project_name = row.get("name")
        program = row.get("program")
        if not displayable_metadata_value(project_id) or not displayable_metadata_value(project_name):
            raise TechnicalError("GDC project identity is incomplete", error_code="tcga_project_identity")
        if not isinstance(program, Mapping) or program.get("name") != "TCGA":
            raise TechnicalError("GDC projects response contains a non-TCGA record", error_code="tcga_project_membership")
        if project_id in seen:
            raise TechnicalError(f"GDC returned duplicate project ID: {project_id}", error_code="tcga_project_duplicate")
        seen.add(project_id)
        validated.append({"project_id": project_id, "project_name": project_name})
    if not validated:
        raise TechnicalError("GDC returned no current TCGA projects", error_code="tcga_project_discovery")
    return sorted(validated, key=lambda row: ascii_sort_key(row["project_id"])), calls


def list_output(release: str, projects: Sequence[Mapping[str, str]]) -> str:
    # Left-align both columns on the widest first-column value (the header or
    # an actual project ID) plus exactly two spaces; never rely on tab stops
    # and never truncate a project ID or name.
    identifier_width = max([len("PROJECT ID")] + [len(str(row["project_id"])) for row in projects])
    lines = [f"Current TCGA projects: {len(projects)}", f"GDC release: {release}", "",
             f"{'PROJECT ID':<{identifier_width}}  PROJECT NAME"]
    lines.extend(f"{row['project_id']:<{identifier_width}}  {row['project_name']}" for row in projects)
    lines.extend(("", "Run a project with:", f"{PRODUCT_NAME} TCGA-OV"))
    return "\n".join(lines) + "\n"


def list_current_tcga_projects(client: GDCClient | None = None) -> int:
    api_client = client or GDCClient()
    status_response, _ = api_client.status()
    release = add_status([], "LIST", status_response)["data_release_version"]
    projects, _ = current_tcga_projects(api_client)
    sys.stdout.write(list_output(release, projects))
    return 0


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


def preflight_lines(metadata: MetadataRun, output: Path) -> list[str]:
    delivered = [row for row in metadata.sample_rows if row["disposition"] == "ACCEPTED"]
    counts = {scope: sum(scope_member(row, scope) for row in delivered) for scope in SCOPE_NAMES}
    return [
        f"Project: {metadata.project_id}", f"Output: {output}", f"GDC release: {metadata.state['data_release_version']}",
        f"Expression-available samples: {len(delivered)}", f"Scope counts: {', '.join(f'{key}={counts[key]}' for key in SCOPE_NAMES)}",
        f"Selected source files: {len(metadata.selected_files)}; estimated bytes: {metadata.selected_source_bytes}",
        "Canonical all-samples × ALL-genes raw and display matrices are always generated.",
        "No expression data have been downloaded before Proceed [P].",
    ]


def read_choice(input_fn: Callable[[], str]) -> str:
    try:
        return input_fn().strip()
    except (EOFError, KeyboardInterrupt):
        return "Q"


def _read_control_or_value(input_fn: Callable[[], str]) -> tuple[str, str]:
    """Return ("cancel", "") for Q/Quit, EOF, or interruption; else ("value", answer)."""
    answer = read_choice(input_fn)
    if answer.lower() in {"q", "quit"}:
        return "cancel", ""
    return "value", answer


def choose_scope_and_gene(metadata: MetadataRun, input_fn: Callable[[], str], *, mode: str = "fresh") -> tuple[str, str] | None:
    while True:
        print("Sample scope or Quit [Q]:")
        for index, scope in enumerate(SCOPE_NAMES, 1):
            print(f"  {index}. {scope}")
        print()
        print("Selection:")
        kind, scope_input = _read_control_or_value(input_fn)
        if kind == "cancel":
            return None
        if scope_input.isdigit() and 1 <= int(scope_input) <= len(SCOPE_NAMES):
            scope = SCOPE_NAMES[int(scope_input) - 1]
            break
        if scope_input in SCOPE_NAMES:
            scope = scope_input
            break
        print("Enter a number from 1 to 5, an exact scope name, or Q to quit.")
    print(f"Selected sample scope: {scope}")
    types = sorted({row["gene_type"] for row in load_gene_table()}, key=ascii_sort_key)
    while True:
        print("Gene type or Quit [Q]:")
        for index, (label, _value) in enumerate(GENE_TYPE_MENU, 1):
            print(f"  {index}. {label}")
        print("  Or enter one exact gene_type from the current GENCODE v36 reference.")
        print()
        print("Selection:")
        kind, gene_input = _read_control_or_value(input_fn)
        if kind == "cancel":
            return None
        if gene_input.isdigit() and 1 <= int(gene_input) <= len(GENE_TYPE_MENU):
            gene_type = GENE_TYPE_MENU[int(gene_input) - 1][1]
            break
        if gene_input in {"ALL", "All"}:
            gene_type = "ALL"
            break
        if gene_input in types:
            gene_type = gene_input
            break
        print("Enter a number from 1 to 7, one exact GENCODE v36 gene_type, or Q to quit.")
    selected_count = sum(scope_member(row, scope) for row in metadata.sample_rows if row["disposition"] == "ACCEPTED")
    print(f"Selected gene type: {gene_type_display(gene_type)}")
    reuse = mode == "reuse"
    if scope == "All samples" and gene_type == "ALL":
        if reuse:
            print(f"The accepted canonical all-samples/all-genes pair is reused; no separate derived pair is requested for this selection; samples={selected_count}.")
        else:
            print(f"Canonical all-samples/all-genes raw and display matrices are always generated; no separate derived pair is produced for this default selection; samples={selected_count}.")
    elif reuse:
        print("The accepted canonical pair is reused locally; this selection adds its corresponding derived raw/display pair without expression download.")
    else:
        print("Canonical all-samples/all-genes raw and display matrices are always generated; this selection adds its corresponding derived raw/display pair.")
    return scope, gene_type


def confirm_proceed(input_fn: Callable[[], str]) -> bool:
    """One explicit pre-execution confirmation; True only for P/Proceed."""
    while True:
        print("Proceed [P] / Quit [Q]")
        answer = read_choice(input_fn).lower()
        if answer in {"p", "proceed"}:
            return True
        if answer in {"q", "quit"}:
            return False
        print("Enter P or Proceed to continue, or Q or Quit to cancel.")


def print_stage(step: str) -> None:
    """Show one BENEDICT stage message when the named step actually starts."""
    print(f"[STAGE] {step}...", flush=True)


FAILURE_STEP_NAMES = {
    "metadata_preflight": "metadata preflight",
    "resume_preflight": "resume preflight",
    "pre_transfer": "preflight",
    "transfer": "expression transfer",
    "validation": "source validation",
    "cleanup": "source cleanup",
    "publication": "publication",
    "repair_preflight": "repair preflight",
    "repair_transfer": "repair transfer",
    "repair_validation": "repair validation",
    "repair_publication": "repair publication",
    "reuse_preflight": "accepted core preflight",
    "derived_build": "derived selection",
    "derived_validation": "derived validation",
    "derived_publication": "derived publication",
}


def failure_evidence_path(home: Path, project_id: str, run_id: str, state: str) -> Path:
    return home / "Lab_Project" / "Public_GDC" / "_run_records" / f"{project_id}_{run_id}_{state}"


def print_failure(step: str, state: str, error_code: str, message: str, *, evidence: Path | None) -> None:
    """Report a stopped or failed task with its state, cause, and safe next action."""
    print(f"[FAIL] {PRODUCT_NAME} stopped during {step}.", file=sys.stderr)
    print(f"State: {state}; {error_code}", file=sys.stderr)
    print(f"Reason: {message}", file=sys.stderr)
    if evidence is not None:
        print(f"Evidence: {evidence}", file=sys.stderr)
    else:
        print("Evidence: no run evidence was retained for this early stop.", file=sys.stderr)
    print("For more information, run from Home:", file=sys.stderr)
    print("  cd ~", file=sys.stderr)
    print(f"  {PRODUCT_NAME} --doctor", file=sys.stderr)


def print_cancelled(*, repair: bool = False, reuse: bool = False) -> None:
    """Report a normal pre-execution cancellation without failure guidance."""
    print(f"Cancelled: {PRODUCT_NAME} did not start; the formal action was not executed.", file=sys.stderr)
    print("State: STOPPED_FOR_REVIEW; user_quit", file=sys.stderr)
    if reuse:
        print("The accepted COMPLETE result remains unchanged.", file=sys.stderr)
    elif repair:
        print("The accepted PARTIAL result remains unchanged.", file=sys.stderr)
    else:
        print("No expression data were downloaded.", file=sys.stderr)


def print_success_results(root: Path, status_value: str, delivered: int, planned: int) -> None:
    print(f"[SUCCESS] {PRODUCT_NAME} completed.")
    if status_value == "PARTIAL":
        print(f"Status: PARTIAL; delivered {delivered}/{planned} samples. Failed samples are omitted and recorded in 08_manifest.")
    else:
        print(f"Status: COMPLETE; delivered {delivered}/{planned} samples.")
    print(f"Results: {root}")


def print_reuse_results(root: Path, delivered: int, planned: int, *, annotation_artifacts: int, produced: Sequence[str]) -> None:
    """Report an accepted-core reuse outcome truthfully: no expression download."""
    manifest = _read_json_object(root / "08_manifest" / "run_manifest.json", "accepted_identity")
    core_run_id = text(manifest.get("canonical_core_run_id")) or text(manifest.get("run_id"))
    print(f"[SUCCESS] {PRODUCT_NAME} completed.")
    print(f"Status: COMPLETE; delivered {delivered}/{planned} samples (accepted core reused).")
    print(f"Canonical core run: {core_run_id}; current accepted generation: {text(manifest.get('run_id'))}.")
    print(f"Expression downloads this run: 0; published annotation artifacts acquired: {annotation_artifacts}.")
    for relative in sorted(produced, key=ascii_sort_key):
        print(f"Added: {relative}")
    print(f"Results: {root}")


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


def fingerprint_payload(metadata: MetadataRun, scope: str, gene_type: str, dtt_version: str, technical_platform_key: str = "") -> dict[str, Any]:
    stable_metadata = {
        "selected_files": metadata.selected_files,
        "project_id": metadata.project_id,
        "project": metadata.project,
        "cases": metadata.cases,
        "files": metadata.files,
        "annotations": metadata.annotations,
        "sample_disposition": metadata.sample_rows,
        "sample_file_mapping": metadata.mapping_rows,
    }
    return {
        "sop_version": VERSION, "schema_version": VERSION, "project_id": metadata.project_id,
        "gdc_status": metadata.state,
        "selected_source_manifest_hash": hashlib.sha256(metadata.manifest_text.encode()).hexdigest(),
        "selected_sample_file_mapping_hash": hashlib.sha256(json.dumps(metadata.mapping_rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        "sample_scope": scope, "gene_type": gene_type, "dtt_version": dtt_version,
        "gencode_table_sha256": sha256_file(GENCODE_RESOURCE), "gene_axis_sha256": gene_axis_sha(load_gene_table()),
        "metadata_snapshot_hash": hashlib.sha256(json.dumps(stable_metadata, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
    }


def fingerprint_from_payload(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def fingerprint(metadata: MetadataRun, scope: str, gene_type: str, dtt_version: str, technical_platform_key: str = "") -> str:
    return fingerprint_from_payload(fingerprint_payload(metadata, scope, gene_type, dtt_version))


def request_fingerprint(project_id: str, scope: str = "", gene_type: str = "", *, subtype_system: str | None = None) -> str:
    """Identify a user request without embedding volatile upstream observations."""
    return stable_sha256({
        "sop_name": PRODUCT_NAME,
        "project_id": project_id,
        "sample_scope": scope,
        "gene_type": gene_type,
        "selection_contract": "TCGA expression file selection and GENCODE v36 output contract",
        # Keep historical acquisition identities stable. A local request also
        # distinguishes plain reuse ("") from each independent subtype system.
        **({"subtype_system": subtype_system} if subtype_system is not None else {}),
    })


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


def _read_json_object(path: Path, error_code: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ReviewError(f"unreadable local identity record: {path.name}", error_code=error_code) from exc
    if not isinstance(value, dict):
        raise ReviewError(f"local identity record is not an object: {path.name}", error_code=error_code)
    return value


def _read_required_tsv(root: Path, relative: str, fields: Sequence[str]) -> list[dict[str, str]]:
    path = root / relative
    try:
        rows = read_tsv(path)
    except (OSError, UnicodeError, csv.Error) as exc:
        raise ReviewError(f"required accepted record is unreadable: {relative}", error_code="accepted_identity") from exc
    if not rows or rows[0] != list(fields):
        raise ReviewError(f"accepted record header is invalid: {relative}", error_code="accepted_identity")
    result: list[dict[str, str]] = []
    for row in rows[1:]:
        if len(row) != len(fields):
            raise ReviewError(f"accepted record row is invalid: {relative}", error_code="accepted_identity")
        result.append(dict(zip(fields, row)))
    return result


def _matrix_header(path: Path) -> list[str]:
    try:
        with path.open("r", encoding="utf-8", newline="") as handle:
            header = next(csv.reader(handle, delimiter="\t"))
    except (OSError, UnicodeError, StopIteration, csv.Error) as exc:
        raise ReviewError(f"accepted matrix is unreadable: {path.name}", error_code="accepted_identity") from exc
    if len(header) < 5 or header[:5] != list(GENE_FIELDS):
        raise ReviewError(f"accepted matrix header is invalid: {path.name}", error_code="accepted_identity")
    if len(set(header[5:])) != len(header[5:]):
        raise ReviewError(f"accepted matrix has duplicate sample columns: {path.name}", error_code="accepted_identity")
    return header


def load_accepted_plan(root: Path, project_id: str) -> dict[str, Any]:
    if not root.is_dir() or root.is_symlink():
        raise ReviewError("accepted project root is not a regular directory", error_code="accepted_identity")
    manifest = _read_json_object(root / "08_manifest" / "run_manifest.json", "accepted_identity")
    if manifest.get("sop_version") not in ACCEPTED_RESULT_VERSIONS or manifest.get("schema_version") not in ACCEPTED_RESULT_VERSIONS:
        raise ReviewError("accepted result is not a supported legacy or current record", error_code="accepted_identity")
    if manifest.get("project_id") != project_id or not text(manifest.get("run_id")):
        raise ReviewError("accepted result project or run identity is invalid", error_code="accepted_identity")
    status = text(manifest.get("status"))
    if status not in {"PARTIAL", "COMPLETE"}:
        raise ReviewError("accepted result status is invalid", error_code="accepted_identity")
    fingerprint_value = text(manifest.get("resume_fingerprint"))
    planning_release = text(manifest.get("planning_release") or manifest.get("gdc_data_release"))
    if not fingerprint_value or not planning_release:
        raise ReviewError("accepted result lacks frozen fingerprint or planning release", error_code="accepted_identity")
    source_universe = manifest.get("source_universe")
    if not isinstance(source_universe, Mapping) or source_universe.get("project_id") != project_id or not text(manifest.get("source_universe_hash")):
        raise ReviewError("accepted result lacks frozen source identity", error_code="accepted_identity")
    verify_published(root, project_id)
    if manifest.get("source_cleanup_status") != "PASS":
        raise ReviewError("accepted source cleanup was unsuccessful", error_code="source_cleanup")
    check_publishable_contents(root)
    if stable_sha256(source_universe) != manifest["source_universe_hash"]:
        raise ReviewError("accepted source universe hash disagrees with the frozen plan", error_code="accepted_identity")
    # A v1.2.0 tree records the accepted canonical-core identity; when it is
    # present it must agree with the accepted canonical bytes before the tree
    # may serve as a reusable core or as a derived-generation baseline.
    recorded_core = {key: text(manifest.get(key)) for key in ("canonical_raw_sha256", "canonical_display_sha256")}
    if any(recorded_core.values()):
        canonical_paths = output_paths(root, project_id)
        inventory_digests = _inventory_map(root)
        for key, path in (("canonical_raw_sha256", canonical_paths["canonical_raw"]), ("canonical_display_sha256", canonical_paths["canonical_display"])):
            if recorded_core[key] != inventory_digests.get(path.relative_to(root).as_posix()):
                raise ReviewError("accepted core identity does not match the accepted canonical bytes", error_code="accepted_identity")
    sample_rows = _read_required_tsv(root, "01_metadata/" + f"TCGA_{project_code(project_id)}_sample_disposition.tsv", SAMPLE_FIELDS)
    mapping_rows = _read_required_tsv(root, "01_metadata/" + f"TCGA_{project_code(project_id)}_sample_file_mapping.tsv", MAPPING_FIELDS)
    source_rows = _read_required_tsv(root, "08_manifest/gdc_source_manifest.tsv", SOURCE_MANIFEST_FIELDS)
    if not sample_rows or not mapping_rows or not source_rows:
        raise ReviewError("accepted result lacks a complete frozen plan", error_code="accepted_identity")
    for row in sample_rows + mapping_rows + source_rows:
        if row.get("project_id") != project_id:
            raise ReviewError("accepted result contains a conflicting project identity", error_code="accepted_identity")
    selected_mapping = [row for row in mapping_rows if row.get("selected") == "true"]
    if any(row.get("selected") not in {"true", "false"} for row in mapping_rows):
        raise ReviewError("accepted mapping selection state is invalid", error_code="accepted_identity")
    selected_by_sample: dict[str, dict[str, str]] = {}
    selected_by_file: dict[str, dict[str, str]] = {}
    for row in selected_mapping:
        sample_id, file_id = row.get("sample_id", ""), row.get("file_id", "")
        if not sample_id or not file_id or sample_id in selected_by_sample or file_id in selected_by_file:
            raise ReviewError("accepted plan does not prove one target per planned sample", error_code="accepted_identity")
        selected_by_sample[sample_id] = row
        selected_by_file[file_id] = row
    # The frozen plan contains only accepted samples.  Excluded samples remain
    # in the published disposition evidence, but are not transfer targets.
    dispositions: dict[str, dict[str, str]] = {}
    for row in sample_rows:
        if row.get("disposition") != "ACCEPTED":
            continue
        sample_id = row.get("sample_id", "")
        if not sample_id or sample_id in dispositions:
            raise ReviewError("accepted sample identity is not unique", error_code="accepted_identity")
        dispositions[sample_id] = row
    if set(dispositions) != set(selected_by_sample):
        raise ReviewError("accepted sample plan and selected mapping disagree", error_code="accepted_identity")
    if (len({row["sample_id"] for row in sample_rows}) != len(sample_rows)
            or len({row["sample_submitter_id"] for row in sample_rows}) != len(sample_rows)
            or any(row["transfer_status"] == "DELIVERED" and row["disposition"] != "ACCEPTED" for row in sample_rows)):
        raise ReviewError("sample identity or delivery is inconsistent", error_code="accepted_identity")
    for sample_id, selected in selected_by_sample.items():
        sample = dispositions[sample_id]
        if (sample["selected_file_id"] != selected["file_id"]
                or any(sample[key] != selected[key] for key in SAMPLE_IDENTITY_FIELDS)):
            raise ReviewError("sample disposition and selected mapping disagree", error_code="accepted_identity")
    if any(any(not row.get(field) for field in ("sample_id", "sample_submitter_id", "sample_type")) for row in dispositions.values()):
        raise ReviewError("accepted sample type or identity is incomplete", error_code="accepted_identity")
    source_by_file: dict[str, dict[str, str]] = {}
    for row in source_rows:
        file_id = row.get("file_id", "")
        if not file_id or file_id in source_by_file or any(not row.get(field) for field in ("file_name", "md5sum", "file_size", "gdc_data_release")) or row.get("gdc_data_release") != planning_release:
            raise ReviewError("accepted target file identity is incomplete", error_code="accepted_identity")
        try:
            if int(row["file_size"]) < 0:
                raise ValueError
        except (TypeError, ValueError):
            raise ReviewError("accepted target file size is invalid", error_code="accepted_identity")
        source_by_file[file_id] = row
    if set(source_by_file) != set(selected_by_file):
        raise ReviewError("accepted target file set is not exact", error_code="accepted_identity")
    for file_id, row in selected_by_file.items():
        source = source_by_file[file_id]
        if row.get("file_name") != source.get("file_name") or dispositions[row["sample_id"]].get("selected_file_name") != source.get("file_name"):
            raise ReviewError(f"accepted target filename mismatch for {file_id}", error_code="accepted_identity")
        if row.get("transfer_status") not in {"DELIVERED", "FAILED"}:
            raise ReviewError("accepted target transfer state is incomplete", error_code="accepted_identity")
    successful = {sample_id for sample_id, row in selected_by_sample.items() if row.get("transfer_status") == "DELIVERED"}
    failed = set(selected_by_sample) - successful
    if any(dispositions[sample_id].get("transfer_status") != selected_by_sample[sample_id].get("transfer_status") for sample_id in selected_by_sample):
        raise ReviewError("accepted sample and mapping transfer states disagree", error_code="accepted_identity")
    for key, expected in (("successful_sample_ids", successful), ("failed_sample_ids", failed)):
        if key in manifest and manifest[key] != sorted(expected, key=ascii_sort_key):
            raise ReviewError("accepted target outcomes disagree with transfer records", error_code="accepted_identity")
    planned_ids = manifest.get("planned_sample_ids")
    if planned_ids is not None and (not isinstance(planned_ids, list) or set(planned_ids) != set(selected_by_sample) or len(planned_ids) != len(set(planned_ids))):
        raise ReviewError("accepted planned sample set is inconsistent", error_code="accepted_identity")
    delivered_ids = manifest.get("delivered_sample_ids")
    if not isinstance(delivered_ids, list) or len(delivered_ids) != len(set(delivered_ids)) or set(delivered_ids) != successful:
        raise ReviewError("accepted successful sample set is inconsistent", error_code="accepted_identity")
    if text(manifest.get("delivered_sample_set_hash")) != delivered_sample_set_hash([selected_by_sample[sample_id] for sample_id in successful]):
        raise ReviewError("accepted successful sample hash is inconsistent", error_code="accepted_identity")
    try:
        selected_count = int(manifest.get("selected_file_count", -1))
        delivered_count = int(manifest.get("delivered_sample_count", -1))
        failed_count = int(manifest.get("failed_sample_count", -1))
    except (TypeError, ValueError) as exc:
        raise ReviewError("accepted plan counts are invalid", error_code="accepted_identity") from exc
    if selected_count != len(selected_by_file) or delivered_count != len(successful) or failed_count != len(failed):
        raise ReviewError("accepted plan counts are inconsistent", error_code="accepted_identity")
    if status == "PARTIAL" and not failed:
        raise ReviewError("accepted PARTIAL has no unresolved sample", error_code="accepted_identity")
    if status == "COMPLETE" and failed:
        raise ReviewError("accepted COMPLETE has unresolved samples", error_code="accepted_identity")
    planned_targets = manifest.get("planned_targets")
    if planned_targets is not None:
        if not isinstance(planned_targets, Mapping) or set(planned_targets) != set(selected_by_sample):
            raise ReviewError("accepted target identity map is inconsistent", error_code="accepted_identity")
        for sample_id, target in planned_targets.items():
            selected = selected_by_sample[sample_id]
            source = source_by_file[selected["file_id"]]
            if not isinstance(target, Mapping) or any(target.get(key) != value for key, value in (("sample_id", sample_id), ("sample_submitter_id", selected["sample_submitter_id"]), ("file_id", selected["file_id"]), ("file_name", source["file_name"]), ("md5sum", source["md5sum"]), ("file_size", source["file_size"]))):
                raise ReviewError("accepted target identity map does not match the frozen plan", error_code="accepted_identity")
    scope = text(manifest.get("sample_scope"))
    gene_type = text(manifest.get("gene_type"))
    if scope not in SCOPE_NAMES or gene_type != "ALL" and gene_type not in EXPECTED_GENE_TYPES:
        raise ReviewError("accepted frozen scope is invalid", error_code="accepted_identity")
    raw_header = _matrix_header(root / "03_expression" / f"TCGA_{project_code(project_id)}_all_samples_all_genes_unstranded_raw_counts.tsv")
    display_header = _matrix_header(root / "03_expression" / f"TCGA_{project_code(project_id)}_all_samples_all_genes_log2_fpkm_uq_plus_1.tsv")
    expected_submitters = {selected_by_sample[sample_id]["sample_submitter_id"] for sample_id in successful}
    if raw_header[5:] != display_header[5:] or raw_header[5:] != sorted(expected_submitters, key=ascii_sort_key):
        raise ReviewError("accepted matrices do not prove the successful sample set", error_code="accepted_identity")
    selected_files: dict[str, dict[str, str]] = {}
    for file_id, source in source_by_file.items():
        selected_files[file_id] = {
            "file_id": file_id, "file_name": source["file_name"], "md5sum": source["md5sum"], "file_size": source["file_size"],
            "state": source.get("file_state") or "released", "access": source.get("access", "open"), "repository": source.get("repository", "Harmonized"),
            "data_category": source.get("data_category", "Transcriptome Profiling"), "data_type": source.get("data_type", "Gene Expression Quantification"),
            "experimental_strategy": source.get("experimental_strategy", "RNA-Seq"), "data_format": source.get("data_format", "TSV"),
            "analysis": {"analysis_id": source.get("analysis_id", ""), "workflow_type": source.get("workflow_type", "STAR - Counts"), "workflow_version": source.get("workflow_version", "")},
        }
    stable_request_fingerprint = text(manifest.get("request_fingerprint")) or request_fingerprint(project_id, scope, gene_type)
    snapshot = _read_json_object(output_paths(root, project_id)["snapshot"], "accepted_identity")
    return {
        "root": root, "manifest": manifest, "snapshot": snapshot, "status": status, "project_id": project_id, "run_id": text(manifest["run_id"]),
        "fingerprint": fingerprint_value, "request_fingerprint": stable_request_fingerprint, "planning_release": planning_release, "scope": scope, "gene_type": gene_type,
        "sample_rows": sample_rows, "mapping_rows": mapping_rows, "source_rows": source_rows, "selected_files": selected_files,
        "planned_sample_ids": sorted(selected_by_sample, key=ascii_sort_key),
        "successful_sample_ids": sorted(successful, key=ascii_sort_key), "failed_sample_ids": sorted(failed, key=ascii_sort_key),
        "selected_by_sample": selected_by_sample, "source_by_file": source_by_file,
        "baseline": {"run_id": text(manifest["run_id"]), "success_sha256": sha256_file(root / "SUCCESS"), "run_manifest_sha256": sha256_file(root / "08_manifest/run_manifest.json"), "inventory_sha256": sha256_file(root / "08_manifest/artifact_inventory.tsv")},
    }


_XLSX_MAIN_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_XLSX_REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _xlsx_column_index(reference: str) -> int:
    match = re.match(r"([A-Z]+)", reference or "")
    if not match:
        return -1
    index = 0
    for character in match.group(1):
        index = index * 26 + (ord(character) - 64)
    return index - 1


def _xlsx_cell_value(cell: ET.Element, shared: Sequence[str]) -> str:
    kind = cell.get("t")
    if kind == "inlineStr":
        node = cell.find(f"{_XLSX_MAIN_NS}is")
        return "".join(part.text or "" for part in node.iter(f"{_XLSX_MAIN_NS}t")) if node is not None else ""
    node = cell.find(f"{_XLSX_MAIN_NS}v")
    if node is None or node.text is None:
        return ""
    if kind == "s":
        try:
            return shared[int(node.text)]
        except (ValueError, IndexError) as exc:
            raise ReviewError("published annotation workbook has a broken shared-string reference", error_code="subtype_evidence_structure") from exc
    return node.text


def read_subtype_workbook(path: Path) -> dict[str, dict[str, str]]:
    """Read and structurally validate the pinned annotation worksheet.

    The reader is deliberately narrow: one named worksheet, the frozen header
    set, unique sample-level identities, and the published controlled
    vocabularies.  Any deviation refuses before a value is consumed.  This is
    not a general spreadsheet parser.
    """
    try:
        with zipfile.ZipFile(path) as archive:
            workbook = ET.fromstring(archive.read("xl/workbook.xml"))
            relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
            shared: list[str] = []
            if "xl/sharedStrings.xml" in archive.namelist():
                shared_root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
                for node in shared_root.findall(f"{_XLSX_MAIN_NS}si"):
                    shared.append("".join(part.text or "" for part in node.iter(f"{_XLSX_MAIN_NS}t")))
            targets = {node.get("Id"): node.get("Target") for node in relationships}
            sheets = [(node.get("name"), targets.get(node.get(f"{_XLSX_REL_NS}id"), "")) for node in workbook.iter(f"{_XLSX_MAIN_NS}sheet")]
            matching = [target for name, target in sheets if name == SUBTYPE_EVIDENCE["worksheet"]]
            if len(matching) != 1 or not matching[0]:
                raise ReviewError("published annotation workbook does not contain the expected single worksheet", error_code="subtype_evidence_structure")
            member = "xl/" + matching[0].lstrip("/")
            if member not in archive.namelist():
                raise ReviewError("published annotation worksheet part is missing", error_code="subtype_evidence_structure")
            sheet = ET.fromstring(archive.read(member))
    except (KeyError, OSError, zipfile.BadZipFile, ET.ParseError) as error:
        raise ReviewError("published annotation workbook is unreadable", error_code="subtype_evidence_structure") from error
    rows: list[list[str]] = []
    for row in sheet.iter(f"{_XLSX_MAIN_NS}row"):
        values: list[str] = []
        for cell in row.findall(f"{_XLSX_MAIN_NS}c"):
            position = _xlsx_column_index(cell.get("r", ""))
            if position < 0:
                raise ReviewError("published annotation cell lacks a column reference", error_code="subtype_evidence_structure")
            while len(values) <= position:
                values.append("")
            values[position] = _xlsx_cell_value(cell, shared)
        rows.append(values)
    if not rows:
        raise ReviewError("published annotation worksheet is empty", error_code="subtype_evidence_structure")
    header = [value.strip() for value in rows[0]]
    missing = [name for name in SUBTYPE_REQUIRED_HEADERS if name not in header]
    if missing:
        raise ReviewError(f"published annotation header is missing: {', '.join(missing)}", error_code="subtype_evidence_header")
    positions = {name: header.index(name) for name in SUBTYPE_REQUIRED_HEADERS}
    records: dict[str, dict[str, str]] = {}
    for raw in rows[1:]:
        cells = [value.strip() for value in raw]
        if not any(cells):
            continue
        values = {name: (cells[position] if position < len(cells) else "") for name, position in positions.items()}
        clid = values[SUBTYPE_EVIDENCE["identity_field"]]
        if not CLID_RE.fullmatch(clid):
            raise ReviewError(f"published annotation identity is not an exact TCGA sample barcode: {clid!r}", error_code="subtype_evidence_identity")
        if clid in records:
            raise ReviewError(f"published annotation identity is duplicated: {clid}", error_code="subtype_evidence_identity")
        tumor_or_normal = values[SUBTYPE_EVIDENCE["tumor_or_normal_field"]]
        if tumor_or_normal not in TUMOR_OR_NORMAL_VOCABULARY:
            raise ReviewError(f"published annotation tumor/normal value is unexpected: {tumor_or_normal!r}", error_code="subtype_evidence_vocabulary")
        pam50_value = values[SUBTYPE_EVIDENCE["fields"]["pam50"]]
        if pam50_value not in PAM50_PUBLISHED_VOCABULARY:
            raise ReviewError(f"published PAM50 value is unexpected: {pam50_value!r}", error_code="subtype_evidence_vocabulary")
        for key in ("er", "pr", "her2"):
            field = SUBTYPE_EVIDENCE["fields"][key]
            value = values[field]
            if value not in RECEPTOR_PUBLISHED_VOCABULARY[field]:
                raise ReviewError(f"published receptor value is unexpected for {field}: {value!r}", error_code="subtype_evidence_vocabulary")
        records[clid] = values
    if not records:
        raise ReviewError("published annotation worksheet contains no data rows", error_code="subtype_evidence_structure")
    return records


def acquire_subtype_evidence(workdir: Path) -> tuple[Path, str]:
    """Fetch the pinned supplementary artifact into transient space and verify it."""
    archive_path = workdir / "supplementary-archive.zip"
    artifact_path = workdir / SUBTYPE_EVIDENCE["artifact_name"]
    request = Request(SUBTYPE_EVIDENCE["archive_url"], headers={"User-Agent": USER_AGENT, "Accept": "application/zip"})
    try:
        with urlopen(request, timeout=180) as response:
            content = response.read()
    except (HTTPError, URLError, OSError) as error:
        raise ReviewError(f"published annotation evidence is unavailable: {error}", error_code="subtype_evidence_unavailable") from error
    archive_path.write_bytes(content)
    archive_sha256 = hashlib.sha256(content).hexdigest()
    try:
        with zipfile.ZipFile(archive_path) as archive:
            members = {PurePosixPath(name).name: name for name in archive.namelist()}
            member = members.get(SUBTYPE_EVIDENCE["archive_member"])
            if member is None:
                raise ReviewError("published annotation archive does not contain the pinned artifact", error_code="subtype_evidence_structure")
            artifact_path.write_bytes(archive.read(member))
    except zipfile.BadZipFile as error:
        raise ReviewError("published annotation archive is unreadable", error_code="subtype_evidence_structure") from error
    artifact_sha256 = sha256_file(artifact_path)
    if artifact_sha256 != SUBTYPE_EVIDENCE["artifact_sha256"]:
        raise ReviewError(
            f"published annotation artifact does not match the pinned SHA-256: {artifact_sha256}",
            error_code="subtype_evidence_identity",
        )
    return artifact_path, archive_sha256


def subtype_evidence_record(system: str, archive_sha256: str, retrieved_at: str) -> dict[str, Any]:
    """One machine record per generated system; the raw artifact is never stored."""
    return {
        "source_id": SUBTYPE_SOURCE_ID,
        "classification_system": system,
        "citation": SUBTYPE_EVIDENCE["citation"],
        "doi": SUBTYPE_EVIDENCE["doi"],
        "pmcid": SUBTYPE_EVIDENCE["pmcid"],
        "artifact_name": SUBTYPE_EVIDENCE["artifact_name"],
        "artifact_sha256": SUBTYPE_EVIDENCE["artifact_sha256"],
        "worksheet": SUBTYPE_EVIDENCE["worksheet"],
        "identity_field": SUBTYPE_EVIDENCE["identity_field"],
        "tumor_or_normal_field": SUBTYPE_EVIDENCE["tumor_or_normal_field"],
        "fields": dict(SUBTYPE_EVIDENCE["fields"]),
        "acquisition_route": SUBTYPE_EVIDENCE["archive_url"],
        "acquisition_archive_sha256": archive_sha256,
        "retrieved_at_utc": retrieved_at,
        "assignment_record": f"08_manifest/subtype_assignments_{system}.tsv",
    }


def eligible_primary_samples(plan: Mapping[str, Any]) -> list[dict[str, str]]:
    """Accepted Primary Tumor matrix columns of the accepted COMPLETE core."""
    rows = [
        row for row in plan["sample_rows"]
        if row.get("disposition") == "ACCEPTED" and row.get("transfer_status") == "DELIVERED"
        and row.get("tissue_type") == "Tumor" and row.get("tumor_descriptor") == "Primary"
    ]
    return sorted(rows, key=lambda row: ascii_sort_key(row["sample_submitter_id"]))


def _reason_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip("[] ").lower()).strip("_")


def _clinical_case_evidence(authority: Mapping[str, Mapping[str, str]]) -> dict[str, list[tuple[str, Mapping[str, str]]]]:
    by_case: dict[str, list[tuple[str, Mapping[str, str]]]] = {}
    for clid in sorted(authority, key=ascii_sort_key):
        if not CLID_RE.fullmatch(clid) or not clid.split("-")[3].startswith("01"):
            continue
        by_case.setdefault("-".join(clid.split("-")[:3]), []).append((clid, authority[clid]))
    return by_case


def clinical_call(er: str, pr: str, her2: str) -> tuple[str, str]:
    hr_state = "HR+" if er == "Positive" or pr == "Positive" else "HR-" if (er == "Negative" and pr == "Negative") else "UNRESOLVED"
    if hr_state == "UNRESOLVED":
        if er not in {"Positive", "Negative"} and pr not in {"Positive", "Negative"}:
            reason = "hr_unresolved_er_and_pr_unresolved"
        elif er not in {"Positive", "Negative"}:
            reason = f"hr_unresolved_er_{_reason_token(er)}"
        else:
            reason = f"hr_unresolved_pr_{_reason_token(pr)}"
        return "Unclassified", reason
    if her2 not in {"Positive", "Negative"}:
        return "Unclassified", f"her2_unresolved_{_reason_token(her2)}"
    if hr_state == "HR+" and her2 == "Negative":
        label = "HR+/HER2-"
    elif hr_state == "HR+" and her2 == "Positive":
        label = "HR+/HER2+"
    elif hr_state == "HR-" and her2 == "Positive":
        label = "HR-/HER2+"
    else:
        label = "TNBC"
    return label, "determinate"


def classify_subtype_assignments(system: str, plan: Mapping[str, Any], authority: Mapping[str, Mapping[str, str]], run_id: str) -> list[dict[str, str]]:
    """Map the published annotation to accepted Primary Tumor columns.

    PAM50 uses exact published sample identity and never broadcasts a call to
    another sample of the same case.  Clinical receptor uses the case's
    primary-tumor authority row and applies the resulting class only to the
    accepted Primary Tumor sample(s) of that case.  Unresolved, missing, and
    out-of-taxonomy evidence stay Unclassified with a precise reason.
    """
    if system not in SUBTYPE_SYSTEMS:
        raise CLIError(f"unsupported subtype system: {system}")
    fields = SUBTYPE_EVIDENCE["fields"]
    sample_rows = eligible_primary_samples(plan)
    case_evidence = _clinical_case_evidence(authority) if system == "clinical_receptor" else {}
    rows: list[dict[str, str]] = []
    for sample in sample_rows:
        base = {
            "classification_system": system, "generation_run_id": run_id,
            "case_id": sample["case_id"], "case_submitter_id": sample["case_submitter_id"],
            "sample_id": sample["sample_id"], "sample_submitter_id": sample["sample_submitter_id"],
            "evidence_source_id": SUBTYPE_SOURCE_ID,
        }
        if system == "pam50":
            record = authority.get(sample["sample_submitter_id"])
            if record is None:
                rows.append({**base, "classification_status": "UNCLASSIFIED", "assigned_class": "Unclassified", "mapping_status": "NO_ASSIGNMENT", "mapping_reason_code": "no_published_assignment_for_sample_identity", "evidence_record_id": "", "evidence_value": ""})
                continue
            value = record[fields["pam50"]]
            if record[SUBTYPE_EVIDENCE["tumor_or_normal_field"]] != "Tumor":
                rows.append({**base, "classification_status": "UNCLASSIFIED", "assigned_class": "Unclassified", "mapping_status": "EXACT_SAMPLE", "mapping_reason_code": "authority_row_is_not_a_tumor_record", "evidence_record_id": sample["sample_submitter_id"], "evidence_value": value})
            elif value in PAM50_PUBLISHED_CLASSES:
                rows.append({**base, "classification_status": "ASSIGNED", "assigned_class": PAM50_PUBLISHED_CLASSES[value], "mapping_status": "EXACT_SAMPLE", "mapping_reason_code": "determinate", "evidence_record_id": sample["sample_submitter_id"], "evidence_value": value})
            elif value == PAM50_CLOW_VALUE:
                rows.append({**base, "classification_status": "UNCLASSIFIED", "assigned_class": "Unclassified", "mapping_status": "EXACT_SAMPLE", "mapping_reason_code": "published_class_outside_pam50_taxonomy_clow", "evidence_record_id": sample["sample_submitter_id"], "evidence_value": value})
            else:
                rows.append({**base, "classification_status": "UNCLASSIFIED", "assigned_class": "Unclassified", "mapping_status": "EXACT_SAMPLE", "mapping_reason_code": "published_value_is_not_a_pam50_primary_tumor_class", "evidence_record_id": sample["sample_submitter_id"], "evidence_value": value})
            continue
        pairs = case_evidence.get(sample["case_submitter_id"], [])
        if not pairs:
            rows.append({**base, "classification_status": "UNCLASSIFIED", "assigned_class": "Unclassified", "mapping_status": "NO_ASSIGNMENT", "mapping_reason_code": "no_published_primary_receptor_evidence_for_case", "evidence_record_id": "", "evidence_value": ""})
            continue
        record_ids = ";".join(clid for clid, _ in pairs)
        combinations = {(record[fields["er"]], record[fields["pr"]], record[fields["her2"]]) for _, record in pairs}
        if len(combinations) != 1:
            rows.append({**base, "classification_status": "UNCLASSIFIED", "assigned_class": "Unclassified", "mapping_status": "CASE_PRIMARY", "mapping_reason_code": "conflicting_published_primary_receptor_evidence_for_case", "evidence_record_id": record_ids, "evidence_value": ""})
            continue
        er, pr, her2 = combinations.pop()
        evidence_value = f"ER={er};PR={pr};HER2={her2}"
        label, reason = clinical_call(er, pr, her2)
        rows.append({**base, "classification_status": "ASSIGNED" if reason == "determinate" else "UNCLASSIFIED",
                     "assigned_class": label, "mapping_status": "CASE_PRIMARY", "mapping_reason_code": reason,
                     "evidence_record_id": record_ids, "evidence_value": evidence_value})
    validate_subtype_partition(rows, system, [row["sample_submitter_id"] for row in sample_rows])
    return rows


def validate_subtype_partition(rows: Sequence[Mapping[str, str]], system: str, columns: Sequence[str]) -> dict[str, list[str]]:
    """Verify one assignment row per column and a disjoint class partition."""
    slug_of = {label: slug for slug, label in SUBTYPE_CLASSES[system]}
    partitions: dict[str, list[str]] = {slug: [] for slug, _ in SUBTYPE_CLASSES[system]}
    seen: set[str] = set()
    for row in rows:
        submitter = text(row.get("sample_submitter_id"))
        label = text(row.get("assigned_class"))
        if label not in slug_of:
            raise TechnicalError(f"{system} assigned class is outside the frozen taxonomy: {label}", error_code="subtype_taxonomy")
        if submitter in seen:
            raise TechnicalError(f"{system} assignment repeats a sample column: {submitter}", error_code="subtype_partition")
        seen.add(submitter)
        partitions[slug_of[label]].append(submitter)
    if seen != set(columns) or len(seen) != len(columns):
        raise TechnicalError(f"{system} assignment does not partition the eligible Primary Tumor columns", error_code="subtype_partition")
    for slug in partitions:
        partitions[slug].sort(key=ascii_sort_key)
    return partitions


def load_published_assignments(root: Path, project_id: str, system: str, plan: Mapping[str, Any]) -> list[dict[str, str]]:
    """Reuse an accepted assignment record that verifies against the pinned source identity."""
    path = assignment_path(root, system)
    if not path.is_file():
        raise ReviewError(f"accepted {system} assignment record is missing", error_code="incomplete_existing_derived_selection")
    rows = _read_required_tsv(root, path.relative_to(root).as_posix(), SUBTYPE_ASSIGNMENT_FIELDS)
    evidence = plan["manifest"].get("subtype_evidence")
    record = evidence.get(system) if isinstance(evidence, Mapping) else None
    if not isinstance(record, Mapping) or record.get("source_id") != SUBTYPE_SOURCE_ID or record.get("artifact_sha256") != SUBTYPE_EVIDENCE["artifact_sha256"]:
        raise ReviewError(f"accepted {system} assignment source identity is not the pinned authority", error_code="subtype_evidence_identity")
    eligible = {row["sample_submitter_id"]: row for row in eligible_primary_samples(plan)}
    columns = list(eligible)
    labels = {label for _, label in SUBTYPE_CLASSES[system]}
    case_calls: dict[str, tuple[str, ...]] = {}
    for row in rows:
        if row.get("classification_system") != system or row.get("assigned_class") not in labels or row.get("classification_status") not in {"ASSIGNED", "UNCLASSIFIED"} or row.get("evidence_source_id") != SUBTYPE_SOURCE_ID:
            raise ReviewError(f"accepted {system} assignment record is inconsistent", error_code="subtype_evidence_identity")
        sample = eligible.get(row["sample_submitter_id"])
        assigned = row["classification_status"] == "ASSIGNED"
        if (not sample or any(row[key] != sample[key] for key in ("sample_id", "case_id", "case_submitter_id"))
                or assigned != (row["assigned_class"] != "Unclassified")
                or assigned != (row["mapping_reason_code"] == "determinate") or not row["mapping_reason_code"]):
            raise ReviewError("accepted assignment identity or outcome conflicts", error_code="subtype_evidence_identity")
        if row["mapping_status"] == "NO_ASSIGNMENT":
            if assigned or row["evidence_record_id"] or row["evidence_value"]:
                raise ReviewError("absent assignment has conflicting evidence", error_code="subtype_evidence_identity")
        elif system == "pam50":
            if (row["mapping_status"] != "EXACT_SAMPLE" or row["evidence_record_id"] != row["sample_submitter_id"]
                    or (assigned and PAM50_PUBLISHED_CLASSES.get(row["evidence_value"]) != row["assigned_class"])):
                raise ReviewError("PAM50 assignment conflicts with published call", error_code="subtype_evidence_identity")
        else:
            ids = row["evidence_record_id"].split(";")
            match = re.fullmatch(r"ER=([^;]*);PR=([^;]*);HER2=([^;]*)", row["evidence_value"])
            conflicting = row["mapping_reason_code"] == "conflicting_published_primary_receptor_evidence_for_case"
            if (row["mapping_status"] != "CASE_PRIMARY"
                    or any(not CLID_RE.fullmatch(key) or not key.startswith(row["case_submitter_id"] + "-01") for key in ids)
                    or (conflicting and (len(set(ids)) < 2 or row["evidence_value"]))
                    or (not conflicting and (not match or clinical_call(*match.groups()) != (row["assigned_class"], row["mapping_reason_code"])))):
                raise ReviewError("clinical assignment conflicts with receptor evidence", error_code="subtype_evidence_identity")
        if system == "clinical_receptor":
            # Both vials of one case must carry the same published receptor decision.
            call = tuple(row[field] for field in ("assigned_class", "mapping_reason_code", "evidence_record_id", "evidence_value"))
            if case_calls.setdefault(row["case_id"], call) != call:
                raise ReviewError("clinical assignments conflict within one case", error_code="subtype_evidence_identity")
    validate_subtype_partition(rows, system, columns)
    return rows


def matrix_prefix(project_id: str, selection_token: str, gene_type: str) -> str:
    """One naming helper for derived and subtype matrices."""
    gene_token = "all_genes" if gene_type == "ALL" else gene_type
    return f"TCGA_{project_code(project_id)}_{selection_token}_{gene_token}"


def gene_type_display(value: str) -> str:
    """Researcher-facing gene type label; the machine token remains ALL."""
    return "All" if value == "ALL" else value


def derived_pair_paths(root: Path, project_id: str, scope: str, gene_type: str) -> list[Path]:
    prefix = matrix_prefix(project_id, SCOPE_SLUGS[scope], gene_type)
    folder = root / "03_expression"
    return [folder / f"{prefix}_unstranded_raw_counts.tsv", folder / f"{prefix}_log2_fpkm_uq_plus_1.tsv"]


def subtype_folder(root: Path, system: str) -> Path:
    return root / "03_expression" / system


def assignment_path(root: Path, system: str) -> Path:
    return root / "08_manifest" / f"subtype_assignments_{system}.tsv"


def subtype_matrix_paths(root: Path, project_id: str, system: str, slug: str, gene_type: str) -> list[Path]:
    prefix = matrix_prefix(project_id, f"{system}_{slug}", gene_type)
    folder = subtype_folder(root, system)
    return [folder / f"{prefix}_unstranded_raw_counts.tsv", folder / f"{prefix}_log2_fpkm_uq_plus_1.tsv"]


def expected_derived_units(root: Path, project_id: str, request: Mapping[str, str]) -> tuple[list[list[Path]], list[Path], list[Path]]:
    """Return (selection units, authority records, documentation records).

    A selection unit is a set of artifacts that is produced together and must be
    wholly absent or wholly present; partial presence is an incomplete existing
    selection.  The derived pair is one unit and a system's per-gene-type class
    matrices are one unit.  The assignment record is accepted authority and is
    reused byte-identically when it already exists.  The folder README is a
    product-generated documentation record: it is regenerated with each
    publication and a wording difference between product versions is not an
    artifact conflict.
    """
    units: list[list[Path]] = []
    scope, gene_type = request["scope"], request["gene_type"]
    if scope != "All samples" or gene_type != "ALL":
        units.append(derived_pair_paths(root, project_id, scope, gene_type))
    authority_records: list[Path] = []
    documentation_records: list[Path] = []
    system = request.get("subtype_system", "")
    if system:
        unit: list[Path] = []
        for slug, _ in SUBTYPE_CLASSES[system]:
            unit.extend(subtype_matrix_paths(root, project_id, system, slug, gene_type))
        units.append(unit)
        authority_records.append(assignment_path(root, system))
        documentation_records.append(subtype_folder(root, system) / "README.md")
    return units, authority_records, documentation_records


def expected_derived_artifacts(root: Path, project_id: str, request: Mapping[str, str]) -> list[Path]:
    units, authority_records, documentation_records = expected_derived_units(root, project_id, request)
    return [path for unit in units for path in unit] + authority_records + documentation_records


def registered_expression_paths(root: Path, project_id: str, plan: Mapping[str, Any]) -> set[str]:
    paths = output_paths(root, project_id)
    registered = {
        paths["canonical_raw"].relative_to(root).as_posix(),
        paths["canonical_display"].relative_to(root).as_posix(),
    }
    derived = plan["manifest"].get("derived_artifacts")
    if isinstance(derived, list):
        registered.update(text(value) for value in derived)
    evidence = plan["manifest"].get("subtype_evidence")
    if isinstance(evidence, Mapping):
        for system in evidence:
            registered.add(assignment_path(root, system).relative_to(root).as_posix())
            registered.add((subtype_folder(root, system) / "README.md").relative_to(root).as_posix())
    return registered


def inspect_registered_expression_artifacts(root: Path, project_id: str, plan: Mapping[str, Any]) -> None:
    """An accepted tree may contain only artifacts its own authority registers."""
    registered = registered_expression_paths(root, project_id, plan)
    expression_root = root / "03_expression"
    for path in sorted(expression_root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if relative not in registered:
            raise ReviewError(f"expression artifact is not registered in the accepted authority: {relative}", error_code="unregistered_expression_artifact")
    evidence = plan["manifest"].get("subtype_evidence")
    if isinstance(evidence, Mapping):
        for system in evidence:
            if system not in SUBTYPE_CLASSES or project_id != "TCGA-BRCA":
                raise ReviewError("unexpected accepted subtype system", error_code="subtype_evidence_identity")
            load_published_assignments(root, project_id, system, plan)
            if not subtype_folder(root, system).is_dir():
                raise ReviewError(f"accepted subtype folder is missing for {system}", error_code="incomplete_existing_derived_selection")


def subtype_folder_readme(project_id: str, system: str, partitions: Mapping[str, Sequence[str]], column_count: int) -> str:
    label = SUBTYPE_SYSTEM_LABELS[system]
    class_lines = [
        f"- {class_label}: {len(partitions.get(slug, []))} matrix column(s)"
        for slug, class_label in SUBTYPE_CLASSES[system]
    ]
    scope_rule = (
        "Assignments use exact published sample identity and are never broadcast to another sample of the same case. "
        "Published CLOW (Claudin-low) calls fall outside the five PAM50 classes and are delivered as Unclassified. "
        "The assignment record preserves the original value and reason."
        if system == "pam50"
        else "Assignments use the case's published primary-tumor receptor row and apply only to accepted Primary Tumor columns of that case."
    )
    return "\n".join((
        f"# {label} subtype matrices — {project_id}",
        "",
        f"Classification source: {SUBTYPE_EVIDENCE['citation']} (Data S1, `{SUBTYPE_EVIDENCE['artifact_name']}`, SHA-256 `{SUBTYPE_EVIDENCE['artifact_sha256']}`).",
        "",
        f"This folder contains the raw and display matrices for every {label} class and for `Unclassified`.",
        "",
        *class_lines,
        "",
        f"Columns: the {column_count} eligible Primary Tumor samples of the accepted COMPLETE core; Normal, Recurrent, and Metastatic samples are never included.",
        f"{scope_rule} `Unclassified` means the published evidence was missing, unresolved, conflicting, or outside the selected taxonomy; the exact reason is preserved per column in `../../08_manifest/subtype_assignments_{system}.tsv`.",
        f"Gene axis: each matrix carries its requested gene type on the GENCODE v36 five-column axis and the matrix file name records that gene type. A class with no eligible sample retains the gene columns and has no sample columns.",
        f"Machine record: `../../08_manifest/subtype_assignments_{system}.tsv`.",
        "",
    ))


def write_subtype_outputs(root: Path, project_id: str, system: str, assignments: Sequence[Mapping[str, str]], gene_type: str, genes: Sequence[Mapping[str, str]], columns: Sequence[str]) -> dict[str, Any]:
    """Write one flat subtype folder: class matrices, folder README, assignment record."""
    folder = subtype_folder(root, system)
    folder.mkdir(parents=True, exist_ok=True)
    partitions = validate_subtype_partition(assignments, system, columns)
    canonical_raw = output_paths(root, project_id)["canonical_raw"]
    canonical_display = output_paths(root, project_id)["canonical_display"]
    classes: list[dict[str, Any]] = []
    for slug, label in SUBTYPE_CLASSES[system]:
        samples = partitions[slug]
        raw_path, display_path = subtype_matrix_paths(root, project_id, system, slug, gene_type)
        derive_matrix(canonical_raw, raw_path, gene_type, set(samples))
        derive_matrix(canonical_display, display_path, gene_type, set(samples))
        classes.append({"slug": slug, "label": label, "samples": list(samples), "raw": raw_path, "display": display_path})
    write_tsv(assignment_path(root, system), SUBTYPE_ASSIGNMENT_FIELDS, assignments)
    (folder / "README.md").write_text(subtype_folder_readme(project_id, system, partitions, len(assignments)), encoding="utf-8", newline="\n")
    return {"system": system, "label": SUBTYPE_SYSTEM_LABELS[system], "classes": classes, "assignments": len(assignments), "assignment_path": assignment_path(root, system)}


def metadata_resume_payload(metadata: MetadataRun) -> dict[str, Any]:
    return {
        "project_id": metadata.project_id, "project": metadata.project, "cases": metadata.cases, "files": metadata.files,
        "annotations": metadata.annotations, "samples": metadata.samples, "lineages_by_sample": metadata.lineages_by_sample,
        "annotation_rows": metadata.annotation_rows, "annotation_by_sample": metadata.annotation_by_sample,
        "annotation_counts": metadata.annotation_counts, "sample_rows": metadata.sample_rows, "mapping_rows": metadata.mapping_rows,
        "selected_files": metadata.selected_files, "manifest_text": metadata.manifest_text, "manifest_rows": metadata.manifest_rows,
        "state": metadata.state, "status_records": metadata.status_records, "raw_calls": metadata.raw_calls,
    }


def metadata_from_resume_payload(payload: Mapping[str, Any]) -> MetadataRun:
    try:
        return MetadataRun(
            text(payload["project_id"]), dict(payload["project"]), list(payload["cases"]), list(payload["files"]), list(payload["annotations"]),
            {str(key): dict(value) for key, value in payload["samples"].items()}, {str(key): list(value) for key, value in payload["lineages_by_sample"].items()},
            list(payload["annotation_rows"]), {str(key): list(value) for key, value in payload["annotation_by_sample"].items()}, dict(payload["annotation_counts"]),
            list(payload["sample_rows"]), list(payload["mapping_rows"]), {str(key): dict(value) for key, value in payload["selected_files"].items()},
            text(payload["manifest_text"]), list(payload["manifest_rows"]), dict(payload["state"]), list(payload["status_records"]), list(payload["raw_calls"]),
        )
    except (KeyError, TypeError, AttributeError) as exc:
        raise ReviewError("unfinished staging metadata is incomplete", error_code="staging_identity") from exc


def write_resume_plan(staging: Path, metadata: MetadataRun, scope: str, gene_type: str, fingerprint_value: str, fingerprint_value_payload: Mapping[str, Any], dtt_version: str, technical_platform_key: str) -> None:
    json_dump(staging / "resume_fingerprint.json", {"fingerprint": fingerprint_value, "created_at_utc": utc_now(), "project_id": metadata.project_id, "status": "STAGING"})
    json_dump(staging / "resume_plan.json", {
        "mode": "initial", "project_id": metadata.project_id, "fingerprint": fingerprint_value, "fingerprint_payload": dict(fingerprint_value_payload),
        "sample_scope": scope, "gene_type": gene_type, "dtt_version": dtt_version, "technical_platform_key": technical_platform_key,
        "planning_release": metadata.state["data_release_version"], "metadata": metadata_resume_payload(metadata),
    })


def load_resume_staging(staging: Path, project_id: str) -> dict[str, Any]:
    marker = _read_json_object(staging / "resume_fingerprint.json", "staging_identity")
    plan = _read_json_object(staging / "resume_plan.json", "staging_identity")
    if plan.get("mode") != "initial" or plan.get("project_id") != project_id or marker.get("project_id") != project_id or marker.get("fingerprint") != plan.get("fingerprint"):
        raise ReviewError("unfinished staging project or fingerprint identity is inconsistent", error_code="staging_identity")
    payload = plan.get("metadata")
    if not isinstance(payload, Mapping):
        raise ReviewError("unfinished staging lacks its frozen metadata plan", error_code="staging_identity")
    metadata = metadata_from_resume_payload(payload)
    if metadata.project_id != project_id or plan.get("planning_release") != metadata.state.get("data_release_version"):
        raise ReviewError("unfinished staging project or planning release changed", error_code="staging_identity")
    scope, gene_type = text(plan.get("sample_scope")), text(plan.get("gene_type"))
    dtt_version = text(plan.get("dtt_version"))
    technical_platform_key = text(plan.get("technical_platform_key"))
    if scope not in SCOPE_NAMES or (gene_type != "ALL" and gene_type not in EXPECTED_GENE_TYPES) or not dtt_version or technical_platform_key not in platform_runtime.PLATFORM_SPECS:
        raise ReviewError("unfinished staging scope or transfer identity is incomplete", error_code="staging_identity")
    stored_payload = plan.get("fingerprint_payload")
    if not isinstance(stored_payload, Mapping) or fingerprint_from_payload(stored_payload) != plan.get("fingerprint"):
        raise ReviewError("unfinished staging fingerprint record is invalid", error_code="staging_identity")
    if fingerprint(metadata, scope, gene_type, dtt_version) != plan.get("fingerprint"):
        raise ReviewError("unfinished staging fingerprint does not match its stored metadata", error_code="staging_identity")
    return {"staging": staging, "plan": plan, "metadata": metadata, "scope": scope, "gene_type": gene_type, "fingerprint": text(plan["fingerprint"]), "dtt_version": dtt_version, "technical_platform_key": technical_platform_key}


def repair_state_for(staging: Path, accepted: Mapping[str, Any], project_id: str) -> dict[str, Any]:
    marker = _read_json_object(staging / "resume_fingerprint.json", "staging_identity")
    state = _read_json_object(staging / "repair_state.json", "staging_identity")
    if marker.get("project_id") != project_id or state.get("mode") != "repair" or state.get("project_id") != project_id or state.get("fingerprint") != accepted.get("fingerprint") or marker.get("fingerprint") != accepted.get("fingerprint"):
        raise ReviewError("repair staging is not linked to the accepted result", error_code="staging_identity")
    if state.get("accepted_baseline") != accepted.get("baseline"):
        raise ReviewError("repair staging accepted baseline no longer matches", error_code="staging_identity")
    if state.get("planning_release") != accepted.get("planning_release") or state.get("scope") != accepted.get("scope") or state.get("gene_type") != accepted.get("gene_type"):
        raise ReviewError("repair staging frozen plan is inconsistent", error_code="staging_identity")
    targets = state.get("target_sample_ids")
    if not isinstance(targets, list) or len(targets) != len(accepted["failed_sample_ids"]) or set(targets) != set(accepted["failed_sample_ids"]):
        raise ReviewError("repair staging target set is not the frozen failure set", error_code="staging_identity")
    expected_files = [accepted["selected_by_sample"][sample_id]["file_id"] for sample_id in accepted["failed_sample_ids"]]
    if state.get("target_file_ids") != expected_files:
        raise ReviewError("repair staging target file identity is not frozen", error_code="staging_identity")
    return {"staging": staging, "state": state}


def local_staging_candidates(parent: Path, name: str) -> list[Path]:
    if not parent.is_dir():
        return []
    return sorted((path for path in parent.glob(f".SOP-GDC-001_{name}_*.staging") if path.exists()), key=lambda path: ascii_sort_key(path.name))


def classify_local_state(parent: Path, project_id: str) -> LocalDispatch:
    root = parent / f"TCGA_{project_code(project_id)}"
    name = f"TCGA_{project_code(project_id)}"
    if parent.exists() and not parent.is_dir():
        return LocalDispatch("UNSAFE_REFUSE", root, reason="output parent is not a directory")
    if root.exists():
        try:
            accepted = load_accepted_plan(root, project_id)
        except SOPError as error:
            return LocalDispatch("UNSAFE_REFUSE", root, reason=str(error))
        if accepted["status"] == "COMPLETE":
            # Only versions inside the frozen compatibility contract enter
            # additive local reuse; older accepted results keep their original
            # protection semantics.
            if text(accepted["manifest"].get("sop_version")) in REUSABLE_CORE_VERSIONS:
                return LocalDispatch("CORE_REUSE", root, accepted=accepted, reason="accepted COMPLETE result is reusable for local derived selection")
            return LocalDispatch("COMPLETE_REFUSE", root, accepted=accepted, reason="accepted COMPLETE result is protected")
        candidates = local_staging_candidates(parent, name)
        if len(candidates) > 1:
            return LocalDispatch("UNSAFE_REFUSE", root, accepted=accepted, reason="multiple repair staging candidates exist")
        if candidates:
            try:
                repair_state_for(candidates[0], accepted, project_id)
            except SOPError as error:
                return LocalDispatch("UNSAFE_REFUSE", root, accepted=accepted, reason=str(error))
            return LocalDispatch("RESUME", root, staging=candidates[0], accepted=accepted)
        return LocalDispatch("PARTIAL_REPAIR", root, accepted=accepted)
    candidates = local_staging_candidates(parent, name)
    if len(candidates) > 1:
        return LocalDispatch("UNSAFE_REFUSE", root, reason="multiple unfinished staging candidates exist")
    if not candidates:
        return LocalDispatch("NEW", root)
    try:
        resume = load_resume_staging(candidates[0], project_id)
    except SOPError as error:
        return LocalDispatch("UNSAFE_REFUSE", root, reason=str(error))
    if resume.get("plan", {}).get("mode") != "initial":
        return LocalDispatch("UNSAFE_REFUSE", root, reason="staging mode is not valid without an accepted result")
    return LocalDispatch("RESUME", root, staging=candidates[0])


def rename_noreplace(source: Path, target: Path) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    function = getattr(libc, "renameat2", None)
    if function is not None:
        function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        function.restype = ctypes.c_int
        result = function(-100, os.fsencode(str(source)), -100, os.fsencode(str(target)), 1)
    else:
        function = getattr(libc, "renamex_np", None)
        if function is None:
            raise TechnicalError("atomic no-clobber publication unavailable", error_code="atomic_publish")
        function.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        function.restype = ctypes.c_int
        result = function(os.fsencode(str(source)), os.fsencode(str(target)), 0x00000004)
    if result != 0:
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
        "repair_record": root / "08_manifest" / "repair_record.json",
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
    # Recursive globbing can silently skip unreadable directories. A partial
    # enumeration cannot establish that an accepted tree is safe to retire.
    directories = [root]
    while directories:
        for path in directories.pop().iterdir():
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                directories.append(path)
                continue
            if not stat.S_ISREG(info.st_mode):
                raise TechnicalError("unexpected object in result tree", error_code="artifact_checksums")
            relative = path.relative_to(root).as_posix()
            if relative in {"SUCCESS", "08_manifest/artifact_inventory.tsv", "08_manifest/repair_record.json"}:
                continue
            rows.append({"relative_path": relative, "artifact_role": roles.get(path.name, "artifact"),
                         "size_bytes": str(info.st_size), "sha256": sha256_file(path)})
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
    manifest = _read_json_object(paths["run_manifest"], "publish_readback")
    if (manifest.get("project_id") != project_id or not manifest.get("run_id")
            or success_lines[:2] != [f"status={manifest.get('status')}", f"run_id={manifest['run_id']}"]):
        raise TechnicalError("SUCCESS conflicts with the run manifest", error_code="publish_readback")
    inventory_hash = sha256_file(paths["inventory"])
    if success_lines[2] != f"artifact_inventory_sha256={inventory_hash}":
        raise TechnicalError("published SUCCESS inventory hash is invalid", error_code="publish_readback")
    inventory = read_tsv(paths["inventory"])
    if not inventory or inventory[0] != ["relative_path", "artifact_role", "size_bytes", "sha256"]:
        raise TechnicalError("published inventory header is invalid", error_code="publish_readback")
    verify_inventory(root, [dict(zip(inventory[0], row)) for row in inventory[1:]])


def check_publishable_contents(root: Path) -> None:
    """Use directory readback, including broken links, rather than deletion return codes."""
    try:
        temporary_names = {"verified_sources", "resume_fingerprint.json", "resume_plan.json",
                           "repair_state.json", "transfer_attempts.json"}
        for path in root.iterdir():
            if path.name in temporary_names or path.match("download_attempt_*") or path.match("chunk_*.tsv"):
                raise TechnicalError(f"source cleanup failed: {path.name} remains", error_code="source_cleanup")
        for path in (root / "03_expression").iterdir():
            if path.match(".*.matrix_block_*") or path.match(".*.repair-tmp"):
                raise TechnicalError(f"temporary matrix remains: {path.name}", error_code="source_cleanup")
        for name in ("04_results", "05_figures"):
            if any((root / name).iterdir()):
                raise TechnicalError(f"reserved directory is not empty: {name}", error_code="reserved_directory")
    except OSError as exc:
        raise TechnicalError(f"cannot verify staged cleanup: {exc}", error_code="source_cleanup") from exc


def cleanup_transfer(staging: Path) -> str:
    try:
        shutil.rmtree(staging / "verified_sources", ignore_errors=True)
        for temporary in staging.glob("download_attempt_*"):
            shutil.rmtree(temporary, ignore_errors=True)
        for temporary in staging.glob("chunk_*.tsv"):
            temporary.unlink(missing_ok=True)
        for name in ("resume_fingerprint.json", "resume_plan.json", "repair_state.json", "transfer_attempts.json"):
            (staging / name).unlink(missing_ok=True)
    except OSError as exc:
        raise TechnicalError(f"source cleanup failed: {exc}", error_code="source_cleanup") from exc
    check_publishable_contents(staging)
    return "PASS"


def validation_rows(metadata: MetadataRun, delivered: Sequence[Mapping[str, str]], genes: Sequence[Mapping[str, str]], scope: str, gene_type: str, backend: str, source_cleanup: str, *, repair: bool = False) -> list[dict[str, str]]:
    selection = "Inherited from the accepted selection plan." if repair else "Enforced at metadata preflight."
    matrix = ("Recovered cells checked against verified STAR sources, prior columns against the accepted pair, "
              "and requested subsets against canonical values." if repair else
              "Checked both axes and value formats. No separate source-to-cell comparison.")
    return [
        {"check_id": "project_is_exact_tcga", "status": "PASS", "expected": "TCGA project", "observed": metadata.project_id, "detail": selection},
        {"check_id": "sample_uuid_authority", "status": "PASS", "expected": "unique sample UUIDs", "observed": str(len(metadata.samples)), "detail": "sample UUID drives selection; submitter ID is column label"},
        {"check_id": "sample_header_sort", "status": "PASS", "expected": "C-locale submitter IDs", "observed": str(len(delivered)), "detail": "canonical columns sorted bytewise"},
        {"check_id": "annotation_allowlist", "status": "PASS", "expected": "DNU/Center QC failed/Redaction only", "observed": str(metadata.annotation_counts), "detail": selection},
        {"check_id": "gencode_v36_axis", "status": "PASS", "expected": "60660", "observed": str(len(genes)), "detail": "four STAR technical rows excluded"},
        {"check_id": "canonical_raw_display", "status": "PASS", "expected": "same five gene columns and sample axis", "observed": f"{len(genes)} x {len(delivered)}", "detail": matrix},
        {"check_id": "scope_gene_selection", "status": "PASS", "expected": "selected scope/gene type", "observed": f"{scope}/{gene_type}", "detail": "derived artifacts use canonical facts"},
        {"check_id": "dtt_backend", "status": "PASS", "expected": "pinned DTT 2.3.0 backend or verified local sources", "observed": backend, "detail": "DTT identity checked separately from download use."},
        {"check_id": "source_cleanup", "status": "PASS" if source_cleanup == "PASS" else "FAIL", "expected": "no source/temporary objects", "observed": source_cleanup, "detail": "Checked that no staged source, transfer or matrix temporary files remain."},
        {"check_id": "empty_reserved_dirs", "status": "PASS", "expected": "04_results and 05_figures empty", "observed": "empty", "detail": "no 04_scripts created"},
    ]


# Section 7 of the Run README paraphrases the authoritative validation checks
# for the researcher: it states what each recorded check establishes and where
# its boundary lies, without re-deriving results or creating a second authority.
# The exact check ids, statuses, and observations remain in
# 08_manifest/validation_checks.tsv for machine traceability and investigation.
RESEARCH_CHECK_MEANINGS: dict[str, tuple[str, str]] = {
    "project_is_exact_tcga": ("Exact TCGA project identity", "The run confirmed the exact released TCGA project from GDC metadata before selecting expression files."),
    "sample_uuid_authority": ("Sample identity authority", "Each matrix column is one unique GDC sample; the column label is that sample's submitter ID."),
    "sample_header_sort": ("Deterministic sample order", "Sample columns are sorted in C-locale byte order by submitter ID, so the column order is reproducible."),
    "annotation_allowlist": ("Annotation exclusions", "Only DNU, Center QC failed, and Redaction sample lineages were excluded; other annotations remain recorded in the run metadata."),
    "gencode_v36_axis": ("Gene-axis identity", "The gene axis is the complete GENCODE v36 five-column table; the four STAR technical rows are excluded."),
    "canonical_raw_display": ("Canonical raw/display pair", "The canonical raw and display matrices carry the same gene axis and sample columns."),
    "scope_gene_selection": ("Requested selection consistency", "The delivered matrices reflect the requested sample scope and gene type; a derived matrix, when requested, uses the same sample and gene facts as the canonical pair."),
    "dtt_backend": ("Transfer backend identity", "Transfer uses pinned DTT 2.3 or previously verified local files."),
    "canonical_core_identity": ("Canonical core stability", "The accepted canonical raw and display matrices kept exactly their accepted bytes; derived work did not change the scientific core."),
    "derived_selection": ("Requested derived selection", "The added derived artifacts were filtered from the accepted canonical matrices with the same sample, gene, and axis identity rules."),
    "reuse_no_expression_transfer": ("Local reuse boundary", "This generation reused an accepted COMPLETE core locally: no GDC API call, no GDC Data Transfer Tool invocation, and no expression download occurred."),
    "subtype_classification": ("Subtype evidence identity", "Subtype classes come only from the pinned published annotation; its SHA-256 was verified before any value was consumed and every column keeps its raw evidence and reason."),
    "source_cleanup": ("Temporary source cleanup", "Downloaded source and temporary transfer objects were removed after final validation; the published tree contains the validated result artifacts."),
    "empty_reserved_dirs": ("Reserved directory boundary", "The reserved 04_results and 05_figures directories carry no downstream analysis or figure outputs from this SOP."),
}

SUBTYPE_METHODS_SENTENCES = {
    "pam50": "PAM50 subtype assignments follow the published TCGA-BRCA annotation of Thennavan et al. (Cell Genomics 2021), mapped by exact sample identity to Primary Tumor columns.",
    "clinical_receptor": "Receptor subtypes (HR+/HER2-, HR+/HER2+, HR-/HER2+, TNBC) follow the same publication's curated ER/PR/HER2 annotation, with HR positive when ER or PR is positive and negative only when both are negative.",
}


def accepted_subtype_descriptions(root: Path, manifest: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Describe every subtype system the accepted tree cumulatively contains.

    The Run README distinguishes what this request added from what the accepted
    result tree cumulatively contains.  The cumulative facts come from the
    accepted manifest's ``subtype_evidence`` and each system's accepted
    assignment record; rebuilding documentation never recalculates or
    reinterprets a classification.
    """
    evidence = manifest.get("subtype_evidence")
    if not isinstance(evidence, Mapping) or not evidence:
        return []
    descriptions: list[dict[str, Any]] = []
    for system in sorted(evidence, key=ascii_sort_key):
        record = evidence.get(system)
        if system not in SUBTYPE_CLASSES or not isinstance(record, Mapping):
            raise ReviewError(f"accepted subtype evidence names an unknown system: {system}", error_code="subtype_evidence_identity")
        if record.get("source_id") != SUBTYPE_SOURCE_ID or record.get("artifact_sha256") != SUBTYPE_EVIDENCE["artifact_sha256"]:
            raise ReviewError(f"accepted {system} assignment source identity is not the pinned authority", error_code="subtype_evidence_identity")
        relative = f"08_manifest/subtype_assignments_{system}.tsv"
        if text(record.get("assignment_record")) != relative:
            raise ReviewError(f"accepted {system} evidence record does not match its assignment record", error_code="subtype_evidence_identity")
        rows = _read_required_tsv(root, relative, SUBTYPE_ASSIGNMENT_FIELDS)
        counts = Counter(text(row.get("assigned_class")) for row in rows)
        class_counts = [(label, counts.get(label, 0)) for _, label in SUBTYPE_CLASSES[system]]
        if any(name not in {label for label, _ in class_counts} for name in counts):
            raise ReviewError(f"accepted {system} assignment class is outside the frozen taxonomy", error_code="subtype_evidence_identity")
        folder_readme = subtype_folder(root, system) / "README.md"
        if not folder_readme.is_file():
            raise ReviewError(f"accepted {system} folder README is missing", error_code="incomplete_existing_derived_selection")
        descriptions.append({
            "system": system,
            "label": SUBTYPE_SYSTEM_LABELS[system],
            "assignments": len(rows),
            "class_counts": class_counts,
            "unclassified": counts.get("Unclassified", 0),
            "assignment_record": relative,
            "folder_readme": folder_readme.relative_to(root).as_posix(),
        })
    return descriptions


def subtype_methods_sentence(items: Sequence[Mapping[str, Any]]) -> str:
    """One Methods sentence covering every currently accepted subtype system."""
    if len(items) == 1:
        return SUBTYPE_METHODS_SENTENCES[text(items[0]["system"])]
    labels = [text(item["label"]) for item in items]
    joined = ", ".join(labels[:-1]) + " and " + labels[-1]
    return (
        f"{joined} subtype assignments follow the published TCGA-BRCA annotation of Thennavan et al. (Cell Genomics 2021), "
        "apply only to eligible Primary Tumor columns, and are never recalculated or mixed."
    )


def inherited_repair_columns(plan: Mapping[str, Any]) -> list[str]:
    """Identify inherited display values whose repair may predate the STAR check."""
    manifest, snapshot = plan["manifest"], plan["snapshot"]
    delivered = set(plan["successful_sample_ids"])
    selected = plan["selected_by_sample"]
    repaired = {row["sample_id"] for row in (*plan["sample_rows"], *selected.values())
                if row["transfer_reason"].startswith("md5_size_validated_repair")}
    # The acquisition snapshot stays fixed while later repairs replace the
    # last-round record and local derivations replace the generation version.
    original = snapshot.get("sample_disposition", [])
    if not isinstance(original, list) or not all(isinstance(row, Mapping) for row in original):
        raise ReviewError("invalid original sample disposition", error_code="repair_identity")
    initially_failed = {text(row.get("sample_id")) for row in original if row.get("transfer_status") == "FAILED"}
    repaired.update(initially_failed)

    def recoveries(record: Mapping[str, Any]) -> set[str]:
        ids = record.get("newly_successful_sample_ids", []) if isinstance(record, Mapping) else None
        if not isinstance(ids, list) or not all(isinstance(key, str) for key in ids):
            raise ReviewError("invalid repair sample evidence", error_code="repair_identity")
        return set(ids)

    repair = manifest.get("repair") or {}
    latest = recoveries(repair)
    repaired.update(latest)
    core_id = manifest.get("canonical_core_run_id")
    direct = core_id == plan["run_id"] and manifest.get("derived_generation") is None
    verified_repair = False
    record_path = output_paths(plan["root"], plan["project_id"])["repair_record"]
    if record_path.is_file():
        record = _read_json_object(record_path, "repair_identity")
        if record.get("project_id") == plan["project_id"]:
            recorded = recoveries(record)
            repaired.update(recorded)
            # In v1.0.0 through v1.2.1 this field always held the resume
            # fingerprint. Only a distinct request fingerprint corroborated
            # by the retained core, baseline and exact recovery set rules
            # those producers out after a local derivation changes sop_version.
            request_id = request_fingerprint(plan["project_id"], plan["scope"], plan["gene_type"])
            verified_repair = (
                record.get("record_type") == "PARTIAL_REPAIR" and record.get("replacement_verification") == "PASS"
                and bool(core_id) and record.get("repair_run_id") == core_id and recorded == latest
                and bool(repair.get("accepted_baseline")) and record.get("accepted_baseline") == repair["accepted_baseline"]
                and record.get("request_fingerprint") == manifest.get("request_fingerprint") == request_id
                and request_id != plan["fingerprint"]
            )

    if manifest["sop_version"] == VERSION:
        # Each later repair replaces the last-round record. Preserve the
        # producer of each recovered column in the existing transfer reason.
        repaired.difference_update(
            row["sample_id"] for row in plan["sample_rows"]
            if row["sample_id"] in delivered and row["transfer_reason"] == REPAIR_TRANSFER_REASON
            and selected[row["sample_id"]]["transfer_reason"] == REPAIR_TRANSFER_REASON
        )
        # Pre-fix releases cannot open a 1.2.2 acquisition for repair.
        if snapshot.get("sop_version") == VERSION and snapshot.get("project_id") == plan["project_id"]:
            repaired -= initially_failed
        if (direct or verified_repair) and latest and repair.get("original_run_id"):
            repaired -= latest
    return sorted(selected[key]["sample_submitter_id"] for key in repaired & delivered)


DISPLAY_CAUTION = ("Inherited repair warning. Earlier repairs may have written NA in place of valid display values. "
                   "Delivery status does not establish their numerical accuracy.")
DISPLAY_ACTION = ("Pause use of these columns in canonical, derived and subtype display matrices. "
                  "Preserve a backup and verify against the original STAR files matched by size and MD5. "
                  "Raw counts and NA patterns cannot establish the original FPKM-UQ.")


def print_repair_caution(columns: Sequence[str]) -> None:
    if columns:
        print(f"{DISPLAY_CAUTION} Check {', '.join(columns)}.")
        print(DISPLAY_ACTION)


def write_readme(root: Path, metadata: MetadataRun, delivered: Sequence[Mapping[str, str]], scope: str, gene_type: str, status: str, paths: Mapping[str, Path], derived_paths: Sequence[Path], checks: Sequence[Mapping[str, str]], genes: Sequence[Mapping[str, str]], subtype: Mapping[str, Any] | None = None, core_reuse: Mapping[str, Any] | None = None, accepted_subtypes: Sequence[Mapping[str, Any]] | None = None, *, repair: bool = False, inherited: Sequence[str] = ()) -> None:
    """Generate the researcher-facing Run README.

    The seven sections follow the agreed BENEDICT Run README order and use only
    facts already owned by the run (status, counts, selected scope, matrix
    paths, checks, and the accepted manifest's cumulative subtype evidence).
    Machine traceability stays in 08_manifest; this report never introduces a
    competing authority, and it distinguishes what this request requested or
    added from what the accepted result tree cumulatively contains.
    """
    project_id = metadata.project_id
    prefix = f"TCGA_{project_code(project_id)}"
    planned = len(metadata.selected_files)
    delivered_count = len(delivered)
    failed_count = planned - delivered_count
    accepted_count = sum(1 for row in metadata.sample_rows if row["disposition"] == "ACCEPTED")
    excluded_count = sum(1 for row in metadata.sample_rows if row["disposition"] in {"EXCLUDED", "UNSUPPORTED"})
    ties = sum(row.get("reason_code") == "unresolved_replicate_tie" for row in metadata.sample_rows)
    tie_note = f"Unresolved replicate ties excluded {ties} sample(s) before planning. See the sample disposition record."
    release = metadata.state["data_release_version"]
    release_date = metadata.state["data_release_date"]
    derived_row_count = len([gene for gene in genes if gene_type == "ALL" or gene["gene_type"] == gene_type]) if derived_paths else 0
    subtype_row_count = len([gene for gene in genes if gene_type == "ALL" or gene["gene_type"] == gene_type]) if subtype else 0
    gene_label = gene_type_display(gene_type)
    cumulative_subtypes = [dict(item) for item in (accepted_subtypes or [])]
    request_system = text(subtype["system"]) if subtype else ""
    earlier_subtypes = [item for item in cumulative_subtypes if item["system"] != request_system]
    accepted_systems_line = "; ".join(
        f"{item['label']} ({item['assignments']} Primary Tumor columns, {len(item['class_counts'])} classes)" for item in cumulative_subtypes
    )
    check_rows: list[str] = []
    check_failures: list[str] = []
    for row in checks:
        check_id = text(row.get("check_id"))
        label, meaning = RESEARCH_CHECK_MEANINGS.get(
            check_id,
            (
                check_id.replace("_", " "),
                "This recorded check is part of the run's validation record; its exact definition and observation remain in 08_manifest/validation_checks.tsv.",
            ),
        )
        if check_id == "dtt_backend":
            meaning = text(row.get("observed"))
        elif check_id in {"project_is_exact_tcga", "annotation_allowlist", "canonical_raw_display", "subtype_classification", "source_cleanup"}:
            detail = text(row.get("detail"))
            if detail:
                meaning = f"{meaning} {detail}" if check_id == "annotation_allowlist" else detail
        recorded = text(row.get("status"))
        if recorded == "PASS":
            observed = "Passed"
        else:
            observed = f"Not passed ({recorded or 'unknown'})"
            check_failures.append(label)
            meaning += f" Recorded observation: {text(row.get('observed')) or 'not recorded'}."
        check_rows.append(f"| {label} | {observed} | {meaning} |")
    checks_table = "\n".join(check_rows)

    def rel(path: Path) -> str:
        return path.relative_to(root).as_posix()

    def link(label: str, path: Path) -> str:
        return f"[{label}]({rel(path)})"

    if status == "COMPLETE":
        outcome = "COMPLETE — all planned samples were delivered and validated."
    else:
        outcome = f"PARTIAL — {delivered_count} of {planned} planned samples were delivered; {failed_count} permanently failed samples are omitted."
    if inherited:
        main_limitation = DISPLAY_CAUTION + " See section 7 for the inherited columns."
    elif failed_count:
        main_limitation = f"{failed_count} of {planned} planned samples permanently failed transfer and are omitted from the matrices; the accepted tree remains repairable under its frozen plan."
    elif ties:
        main_limitation = tie_note
    elif check_failures:
        main_limitation = f"Recorded validation checks did not pass: {', '.join(check_failures)}; see section 7 and 08_manifest/validation_checks.tsv."
    elif (derived_paths or subtype) and gene_type in SMALL_RNA_GENE_TYPES:
        main_limitation = f"The {gene_type} derived output is an annotation-row extraction from standard RNA-seq and is not equivalent to a dedicated mature small-RNA quantification."
    else:
        main_limitation = "No run-specific limitation was recorded beyond the documented product boundaries."
    scope_planned = sum(1 for row in metadata.sample_rows if row.get("selected_file_id") and scope_member(row, scope))
    scope_delivered = sum(1 for row in delivered if scope_member(row, scope))
    subtype_line = ""
    subtype_coverage = ""
    if subtype:
        subtype_line = (f" {subtype['label']} subtype matrices cover {subtype['assignments']} Primary Tumor columns"
                        f" in {len(SUBTYPE_CLASSES[subtype['system']])} classes.")
    if cumulative_subtypes:
        subtype_coverage = " Subtype matrices contain only eligible Primary Tumor columns and are never mixed between systems."
    if derived_paths:
        derived_note = "" if scope_delivered else " (no derived sample columns)"
        delivered_line = (f"{delivered_count} of {planned} planned samples (one matrix column each); derived {gene_label} pair covers "
                          f"{scope_delivered} of {scope_planned} planned sample columns in the {scope} scope and {derived_row_count} gene rows{derived_note}." + subtype_line)
        coverage_line = (f"{scope} scope selected; canonical matrices cover all delivered samples and all genes; the derived pair carries its own "
                         f"sample columns for the requested scope and gene type." + subtype_coverage)
    else:
        delivered_line = f"{delivered_count} of {planned} planned samples (one matrix column each); no separate derived pair." + subtype_line
        coverage_line = "All samples and all genes; canonical matrices cover every delivered sample and the full GENCODE v36 axis." + subtype_coverage
    methods = (
        f"Released open harmonized TCGA RNA-seq gene expression quantification files (STAR - Counts, TSV) for {project_id} were selected from GDC data release {release}, "
        "excluding DNU, Center QC failed, and Redaction lineages and resolving sample file replicates with Broad GDAC RNA precedence H > R > T. "
        "Unstranded raw counts and log2(FPKM-UQ + 1) display values were organized on the GENCODE v36 gene axis (60,660 genes); missing values are recorded as NA and source zeros remain 0."
    )
    if failed_count:
        methods += f" This draft covers only the {delivered_count} samples that passed transfer validation; the remaining samples are not represented in the matrices."
    # The Methods draft never exceeds three sentences; one sentence covers every
    # currently accepted subtype system and is only added when subtype output
    # actually exists (which requires a COMPLETE accepted core, so it cannot
    # collide with the PARTIAL coverage sentence).
    if cumulative_subtypes and not failed_count:
        methods += f" {subtype_methods_sentence(cumulative_subtypes)}"
    elif subtype and not failed_count:
        methods += f" {SUBTYPE_METHODS_SENTENCES[subtype['system']]}"

    output_rows = [
        ("Canonical raw counts", paths["canonical_raw"], f"Unstranded counts for all delivered samples and the full GENCODE v36 axis ({len(genes)} genes)", "Primary matrix for count-based analysis; values are source counts without normalization."),
        ("Canonical display values", paths["canonical_display"], f"log2(FPKM-UQ + 1) values for the same samples and gene axis", "Display-scale companion of the canonical raw matrix for the same samples."),
    ]
    if derived_paths:
        output_rows.append(("Derived raw counts", derived_paths[0], f"Unstranded counts restricted to {gene_label} genes ({derived_row_count} rows) for the {scope} scope", "Count matrix for the requested scope and gene type."))
        output_rows.append(("Derived display values", derived_paths[1], "log2(FPKM-UQ + 1) for the same derived selection", "Display-scale companion of the derived raw matrix."))
    if subtype:
        for class_row in subtype["classes"]:
            output_rows.append((f"{subtype['label']} {class_row['label']} raw counts", class_row["raw"], f"Unstranded counts for {len(class_row['samples'])} Primary Tumor column(s) assigned to {class_row['label']} ({subtype_row_count} gene rows)", "Count matrix for this subtype class; each column traces to the machine assignment record."))
            output_rows.append((f"{subtype['label']} {class_row['label']} display values", class_row["display"], "log2(FPKM-UQ + 1) values for the same class columns and gene axis", "Display-scale companion of the class raw matrix."))
        output_rows.append((f"{subtype['label']} assignment record", subtype["assignment_path"], f"One evidence row per Primary Tumor matrix column for {subtype['label']}", "Machine authority for class assignment, mapping status, and reason."))
    # Subtype systems accepted by earlier generations stay discoverable from
    # this researcher entry point even though this request did not produce them.
    for item in earlier_subtypes:
        output_rows.append((
            f"{item['label']} subtype outputs (accepted earlier)",
            root / item["folder_readme"],
            f"Class matrices plus Unclassified and the assignment record accepted in this result tree ({item['assignments']} Primary Tumor columns in {len(item['class_counts'])} classes)",
            f"Entry point for the accepted {item['label']} outputs; {item['assignment_record']} remains the per-column assignment authority.",
        ))
    output_table = "\n".join(
        f"| {label} | {link(path.name, path)} | {contents} | {use} |" for label, path, contents, use in output_rows
    )
    limitations: list[str] = [tie_note] if ties else []
    if inherited:
        limitations.append(f"{DISPLAY_CAUTION} Check {', '.join(inherited)}.")
    if failed_count:
        limitations.append(f"{failed_count} of {planned} planned samples permanently failed transfer and are omitted from the matrices; the accepted tree remains repairable under its frozen plan.")
    if check_failures:
        limitations.append(f"Recorded validation checks did not pass: {', '.join(check_failures)}; see 08_manifest/validation_checks.tsv for the exact records.")
    if (derived_paths or subtype) and gene_type in SMALL_RNA_GENE_TYPES:
        limitations.append(f"The {gene_type} derived output is an annotation-row extraction from standard RNA-seq and is not equivalent to a dedicated mature small-RNA quantification.")
        if gene_type == "miRNA":
            limitations.append("For mature miRNA studies, independent GDC miRNA-seq data are recommended instead of this annotation-row extraction.")
    if cumulative_subtypes:
        for item in cumulative_subtypes:
            limitations.append(f"{item['label']} classes are published annotations; the {item['unclassified']} Unclassified column(s) are not a biological subtype and no class was inferred from another source.")
    elif subtype:
        unclassified_columns = next((len(class_row["samples"]) for class_row in subtype["classes"] if class_row["slug"] == "unclassified"), 0)
        limitations.append(f"{subtype['label']} classes are published annotations; the {unclassified_columns} Unclassified column(s) are not a biological subtype and no class was inferred from another source.")
    if not limitations:
        limitations.append("No run-specific limitation was recorded beyond the documented product boundaries.")
    limitations.append("Normalization, batch correction, statistics, and downstream interpretation are outside this SOP and were not performed.")
    limitations_text = "\n".join(f"- {item}" for item in limitations)
    next_steps = [
        "Use the canonical raw or display matrix, or the derived pair for the requested selection, as the starting point for downstream analysis; the key-output table above gives each file's role."
        if derived_paths
        else "Use the canonical raw or display matrix as the starting point for downstream analysis; the key-output table above gives each file's role.",
        "Keep the derived pair's scope and gene-type selection in mind when combining it with the canonical all-samples/all-genes matrices."
        if derived_paths
        else ("The canonical all-samples/all-genes pair is the delivered core; the subtype folders are the added result for this request."
              if subtype
              else "The canonical all-samples/all-genes pair is the delivered result for this default selection; no separate derived pair was requested."),
    ]
    if inherited:
        next_steps[0] = DISPLAY_ACTION
    if subtype:
        matrices = "raw count matrices" if inherited else "matrices"
        next_steps.append(f"Use the {subtype['label']} class {matrices} for class-level comparisons and keep `08_manifest/subtype_assignments_{subtype['system']}.tsv` as the per-column assignment authority. Unclassified columns are not a biological subtype.")
    if earlier_subtypes:
        next_steps.append(
            "Earlier accepted subtype outputs remain part of this result tree: "
            + ", ".join(item["label"] for item in earlier_subtypes)
            + "; section 3 links each folder entry point and assignment record, and those systems stay independent of this request."
        )
    if failed_count:
        next_steps.append(f"Re-run `SOP-GDC-001 {project_id}` from Home to attempt repair of the remaining {failed_count} samples; the accepted tree remains unchanged if repair is declined or fails.")
    elif not inherited:
        next_steps.append("No recovery action is required for this result.")
    next_steps_text = "\n".join(f"{index}. {item}" for index, item in enumerate(next_steps, 1))
    identity_lines: list[str] = []
    if core_reuse:
        identity_lines = [
            f"- **Canonical core run:** {core_reuse['canonical_core_run_id']}",
            f"- **Current accepted generation:** {core_reuse['generation_run_id']} (this publication; the request reused accepted generation {core_reuse['accepted_run_id']})",
        ]
    if cumulative_subtypes:
        identity_lines.append(f"- **Accepted subtype systems:** {accepted_systems_line}")
    earlier_subtype_rows = "\n".join(
        f"| Accepted {item['label']} subtype columns | {item['assignments']} Primary Tumor samples | Accepted {item['label']} classification from an earlier accepted generation; Normal, Recurrent, and Metastatic samples never inherit a subtype class. |"
        for item in earlier_subtypes
    )
    subtype_labels = [text(item["label"]) for item in cumulative_subtypes]
    if len(subtype_labels) == 1:
        subtype_relationship = (f" Subtype matrices are a Primary-Tumor-only column partition of the same canonical matrices; "
                                f"{subtype_labels[0]} is an independent system and is never mixed with another system.")
    elif subtype_labels:
        subtype_relationship = (f" Subtype matrices are a Primary-Tumor-only column partition of the same canonical matrices; "
                                f"{', '.join(subtype_labels[:-1])} and {subtype_labels[-1]} are independent systems and are never mixed.")
    else:
        subtype_relationship = ""
    accepted_contents_line = (
        f"- **Accepted tree contents:** canonical all samples + all genes core; accepted subtype systems: {accepted_systems_line}."
        if cumulative_subtypes else ""
    )
    outside_scope_line = (
        f"- **Outside this run's scope:** Normalization, batch correction, differential expression, statistical testing, and cross-project integration were not performed. "
        f"Subtype classes are the published {' and '.join(subtype_labels)} annotations recorded per column and are not a new clinical measurement."
        if cumulative_subtypes
        else "- **Outside this run's scope:** Normalization, batch correction, differential expression, statistical testing, clinical interpretation, and cross-project integration were not performed."
    )
    text_value = "\n".join((
        f"# {project_id} — Run report",
        "",
        f"**SOP:** {PRODUCT_NAME} {VERSION}  ",
        f"**Run:** {project_id} · **Date:** {utc_now()}",
        "",
        "## 1. Run summary",
        "",
        f"**Outcome: {outcome}**",
        "",
        (f"The accepted COMPLETE canonical core for {project_id} (GDC data release {release}, {release_date}; canonical core run {core_reuse['canonical_core_run_id']}) was reused locally: "
         "the requested output was organized from the accepted canonical matrices without expression reacquisition."
         if core_reuse
         else f"Released open harmonized TCGA RNA-seq expression data for {project_id} (GDC data release {release}, {release_date}) were selected, transferred, and organized into canonical all-samples/all-genes matrices."),
        "",
        f"- **Delivered:** {delivered_line}",
        f"- **Coverage:** {coverage_line}",
        f"- **Main limitation:** {main_limitation}",
        f"- **Start here:** {link('Canonical raw counts', paths['canonical_raw'])}",
        *identity_lines,
        "",
        "## 2. Methods draft",
        "",
        "*Suggested wording for researcher review and adaptation.*",
        "",
        methods,
        "",
        "## 3. Key outputs",
        "",
        "The canonical raw matrix is the recommended first file for count-based analysis; the display matrix carries the same sample and gene identity on the log2(FPKM-UQ + 1) scale.",
        "",
        "| Output | File | Contents | Intended use |",
        "| --- | --- | --- | --- |",
        output_table,
        "",
        "## 4. Next steps",
        "",
        next_steps_text,
        "",
        "## 5. Inputs and task scope",
        "",
        f"- **Data source and input:** GDC project {project_id} ({text(metadata.project.get('name'))}), released open harmonized RNA-Seq STAR - Counts TSV expression files.",
        "- **Organism:** Homo sapiens (TCGA program).",
        (f"- **Selected task:** Accepted canonical all samples + all genes core"
         + (f"; requested derived selection: {scope} + {gene_label}" if derived_paths else "")
         + (f"; requested subtype system: {subtype['label']}" if subtype else "")
         + "." if core_reuse else
         (f"- **Selected task:** Canonical all samples + all genes; requested derived selection: {scope} + {gene_label}." if derived_paths
          else "- **Selected task:** Canonical all samples + all genes; no separate derived selection was requested.")),
        accepted_contents_line,
        "- **Analysis or delivery unit:** One unique GDC sample per matrix column, named by the exact sample.submitter_id.",
        "",
        "| Scope | Count and unit | Meaning |",
        "| --- | --- | --- |",
        f"| Selected for this task | {accepted_count} samples | Samples with accepted expression files after annotation exclusions and eligibility checks. |",
        f"| Expected delivery | {planned} canonical sample columns" + (f" plus {derived_row_count} derived gene rows and up to {scope_planned} derived sample columns for the {scope} scope" if derived_paths else "") + (" | The canonical pair always covers all delivered samples and genes; the derived pair carries its own sample columns for the requested selection. |" if derived_paths else " | The canonical pair covers every delivered sample and the full gene axis for this selection. |"),
        f"| Accepted or delivered | {delivered_count} canonical samples" + (f"; derived {gene_label} pair carries {scope_delivered} sample columns" if derived_paths else "") + (f"; {subtype['label']} subtype columns: {subtype['assignments']}" if subtype else "") + " | Samples whose selected file passed size and MD5 verification and is present in the matrices. |",
        (f"| Subtype columns | {subtype['assignments']} Primary Tumor samples | Eligible Primary Tumor columns classified by {subtype['label']}; Normal, Recurrent, and Metastatic samples never inherit a subtype class. |" if subtype else ""),
        earlier_subtype_rows,
        f"| Excluded before selection | {excluded_count} samples | Samples excluded by DNU, Center QC failed, Redaction, or unsupported-file eligibility; recorded in 01_metadata. |",
        f"| Not completed | {failed_count} samples | Planned samples whose transfer permanently failed; recorded in 08_manifest. |",
        (f"| Unresolved scope | {ties} sample(s) | {tie_note} |" if ties else "| Unresolved scope | None | No unresolved replicate ties were recorded. |"),
        "",
        "## 6. Processing and interpretation",
        "",
        ("This generation inherited project selection, exclusions, replicate resolution and canonical matrices from the accepted core. Only the requested local outputs were derived."
         if core_reuse else
         "This repair inherited project selection, exclusions and replicate resolution from the frozen plan. Newly verified samples were integrated into the canonical matrices and requested subsets."
         if repair else
         "GDC provided the source expression values. This SOP performed selection, exclusion, replicate resolution, matrix organization and derived filtering."
         if derived_paths
         else "GDC provided the source expression values; this SOP performed selection, exclusion, replicate resolution, and canonical matrix organization. No separate derived filtering was requested for this run (subtype output, when present, is described below)."),
        "",
        "| Processing of the canonical core and requested outputs | Actual method or choice | Effect on the delivered result |",
        "| --- | --- | --- |",
        "| Project metadata confirmation | Released/open TCGA project record | Confirms the exact project identity and release context. |",
        "| Expression file selection | Released open harmonized RNA-Seq STAR - Counts TSV Gene Expression Quantification | Defines the candidate source files. |",
        "| Annotation exclusions | DNU, Center QC failed, Redaction lineages only | Removes affected sample lineages; other annotations remain recorded. |",
        "| Replicate resolution | Broad GDAC RNA precedence H > R > T, then later plate, then full aliquot barcode | Selects exactly one source file per sample. |",
        "| Canonical matrix construction | GENCODE v36 five-column gene axis; 60,660 genes; four STAR technical rows excluded | Produces the canonical raw/display pair. |",
        ("| Derived selection | Exact gene_type and sample-scope filter | Produces the requested derived raw/display pair. |" if derived_paths else "| Derived selection | Not requested | No separate derived pair is produced. |"),
        (f"| Reuse of the accepted core | Local publication from the accepted COMPLETE canonical matrices (canonical core run {core_reuse['canonical_core_run_id']}, accepted generation {core_reuse['accepted_run_id']}; 0 expression downloads) | Adds only the requested artifacts; accepted canonical bytes stay unchanged. |" if core_reuse else ""),
        (f"| Subtype classification | {subtype['label']} based on the pinned published annotation ({SUBTYPE_EVIDENCE['citation']}) | Produces all class matrices and Unclassified; one evidence row per column stays in 08_manifest. |" if subtype else ""),
        (f"| Accepted subtype outputs (earlier generations) | {', '.join(item['label'] for item in earlier_subtypes)} kept byte-identical in this result tree | Earlier accepted subtype systems stay discoverable and unchanged by this request. |" if earlier_subtypes else ""),
        "",
        "- **Reference used:** GENCODE v36 (GRCh38.p13), five-column gene table including gdc_gene_id, official symbol, Entrez, Ensembl, and gene_type.",
        "- **Data organization:** Matrix rows follow the GENCODE v36 axis order; columns are delivered samples named by sample.submitter_id in C-locale byte order.",
        "- **Values and scale:** Raw matrices contain unstranded counts; display matrices contain log2(FPKM-UQ + 1). Missing genes or values are NA; a source zero remains 0.",
        ("- **Relationship between outputs:** The canonical pair always covers all delivered samples and all genes; the derived pair is an exact scope/gene-type subset of the same identity rules." + subtype_relationship
         if derived_paths
         else "- **Relationship between outputs:** The canonical raw and display pair covers all delivered samples and the full gene axis; no separate derived pair was requested." + subtype_relationship),
        outside_scope_line,
        "",
        "## 7. Checks and limitations",
        "",
        "| Check relevant to using this result | Observed outcome | Meaning for the researcher |",
        "| --- | --- | --- |",
        checks_table,
        "",
        "**Limitations affecting use**",
        "",
        limitations_text,
        "",
        f"Status: {status}.",
        "",
    ))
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
            f"- Transfer history including prior attempts and local validation: {len(attempts)} records",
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


def write_failure_record(
    home: Path,
    project_id: str,
    run_id: str,
    error: SOPError,
    started: str,
    metadata: MetadataRun | None,
    context: Mapping[str, Any] | None = None,
) -> None:
    record_dir = home / "Lab_Project" / "Public_GDC" / "_run_records" / f"{project_id}_{run_id}_{error.state}"
    context = context or {}
    staging_ref = text(context.get("candidate_or_staging_ref"))
    evidence_refs = context.get("evidence_refs", [])
    if not isinstance(evidence_refs, list):
        evidence_refs = []
    parent = output_root(home, project_id).parent
    if staging_ref and not (parent / staging_ref).is_dir():
        staging_ref = ""
    evidence_refs = [ref for ref in evidence_refs if (parent / ref).exists()]
    record = {
        "sop_name": PRODUCT_NAME,
        "sop_version": VERSION,
        "project_id": project_id,
        "run_id": run_id,
        "state": error.state,
        "error_code": error.error_code,
        "message": str(error),
        "started_at_utc": started,
        "ended_at_utc": utc_now(),
        "gdc_status": metadata.state if metadata else {},
        "failure_stage": text(context.get("failure_stage")) or "unknown",
        "failure_observed_at_utc": utc_now(),
        "request_scope": text(context.get("request_scope")),
        "request_gene_type": text(context.get("request_gene_type")),
        "request_fingerprint": text(context.get("request_fingerprint")) or request_fingerprint(project_id),
        "evidence_refs": sorted(set(str(item) for item in evidence_refs)),
        "candidate_or_staging_ref": staging_ref,
        "resume_eligibility": text(context.get("resume_eligibility")) or "UNKNOWN",
    }
    if staging_ref:
        record["evidence_refs"] = sorted(set(record["evidence_refs"]) | {staging_ref})
    try:
        record_dir.mkdir(parents=True, exist_ok=False)
        publish_text_no_replace(record_dir / "run_record.json", json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    except OSError:
        pass


def source_manifest_rows_frozen(plan: Mapping[str, Any]) -> list[dict[str, str]]:
    return [dict(row) for row in plan["source_rows"]]


def repair_metadata(plan: Mapping[str, Any], current_state: Mapping[str, str], status_records: Sequence[Mapping[str, Any]], raw_calls: Sequence[Mapping[str, Any]]) -> MetadataRun:
    root = plan["root"]
    snapshot = plan["snapshot"]
    sample_rows = [dict(row) for row in plan["sample_rows"]]
    mapping_rows = [dict(row) for row in plan["mapping_rows"]]
    annotation_rows = _read_required_tsv(root, "02_annotation/" + f"TCGA_{project_code(plan['project_id'])}_entity_annotations.tsv", ANNOTATION_OUTPUT_FIELDS)
    samples = {row["sample_id"]: {key: row.get(key, "") for key in ("sample_id", "sample_submitter_id", "sample_type", "tissue_type", "tumor_descriptor", "specimen_type", "preservation_method", "portion_is_ffpe")} for row in sample_rows}
    selected_files = {key: dict(value) for key, value in plan["selected_files"].items()}
    # Selection stays bound to the planning release even when repair runs later.
    planning_state = dict(snapshot.get("gdc_status_tuple") or current_state)
    planning_state["data_release_version"] = plan["planning_release"]
    return MetadataRun(
        plan["project_id"], dict(snapshot.get("project", {})), list(snapshot.get("cases", [])), list(snapshot.get("eligible_files", [])), list(snapshot.get("annotations", [])),
        samples, {sample_id: [] for sample_id in samples}, annotation_rows, {sample_id: [] for sample_id in samples}, dict(Counter(row["decision"] for row in annotation_rows)),
        sample_rows, mapping_rows, selected_files, metadata_manifest(selected_files), [], planning_state, list(status_records), list(raw_calls),
    )


REPAIR_TRANSFER_REASON = f"md5_size_validated_repair ({PRODUCT_NAME} {VERSION})"


def merge_repair_transfer_records(plan: Mapping[str, Any], new_source_ids: set[str]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    sample_rows = [dict(row) for row in plan["sample_rows"]]
    mapping_rows = [dict(row) for row in plan["mapping_rows"]]
    for row in mapping_rows:
        if row.get("selected") == "true" and row.get("file_id") in new_source_ids:
            row["transfer_status"] = "DELIVERED"
            row["transfer_attempts"] = "validated"
            row["transfer_reason"] = REPAIR_TRANSFER_REASON
    for row in sample_rows:
        if row.get("selected_file_id") in new_source_ids:
            row["transfer_status"] = "DELIVERED"
            row["transfer_reason"] = REPAIR_TRANSFER_REASON
    return sample_rows, mapping_rows


def combine_matrix(existing: Path, destination: Path, source_paths: Mapping[str, Path], new_rows: Sequence[Mapping[str, str]], genes: Sequence[Mapping[str, str]], display: bool) -> None:
    old_header = _matrix_header(existing)
    old_samples = old_header[5:]
    new_by_sample: dict[str, dict[str, dict[str, str]]] = {}
    for row in new_rows:
        sample_id = row.get("sample_submitter_id", "")
        file_id = row.get("file_id", "")
        if not sample_id or sample_id in old_samples or sample_id in new_by_sample or file_id not in source_paths:
            raise TechnicalError("repair matrix sample identity is not exact", error_code="matrix_axis")
        new_by_sample[sample_id] = parse_star_file(source_paths[file_id])
    final_samples = sorted([*old_samples, *new_by_sample], key=ascii_sort_key)
    temporary = destination.with_name(f".{destination.name}.repair-tmp")
    try:
        with existing.open("r", encoding="utf-8", newline="") as source, temporary.open("w", encoding="utf-8", newline="\n") as target:
            reader = csv.reader(source, delimiter="\t")
            header = next(reader)
            old_indexes = {sample_id: index for index, sample_id in enumerate(header[5:], 5)}
            target.write("\t".join([*header[:5], *final_samples]) + "\n")
            for row in reader:
                if len(row) != len(header):
                    raise TechnicalError("accepted matrix row width is invalid", error_code="matrix_axis")
                values = {sample_id: row[index] for sample_id, index in old_indexes.items()}
                for sample_id, records in new_by_sample.items():
                    record = records.get(row[0])
                    if record is None:
                        values[sample_id] = "NA"
                    elif display:
                        values[sample_id] = display_value(record["fpkm_uq"])
                    else:
                        values[sample_id] = record["raw"]
                target.write("\t".join([*row[:5], *(values[sample_id] for sample_id in final_samples)]) + "\n")
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def verify_repair_values(old_paths: Mapping[str, Path], paths: Mapping[str, Path], derived: Sequence[Path],
                         source_paths: Mapping[str, Path], new_rows: Sequence[Mapping[str, str]], gene_type: str) -> None:
    """Check serialized cells before deleting STAR sources. Old columns have only the accepted pair as authority."""
    recovered = {row["sample_submitter_id"]: parse_star_file(source_paths[row["file_id"]]) for row in new_rows}
    for index, key in enumerate(("canonical_raw", "canonical_display")):
        with old_paths[key].open(encoding="utf-8") as old, paths[key].open(encoding="utf-8") as candidate:
            before = csv.reader(old, delimiter="\t")
            after = csv.reader(candidate, delimiter="\t")
            old_labels = next(before)[5:]
            labels = next(after)[5:]
            if set(labels) != set(old_labels) | recovered.keys() or recovered.keys() & set(old_labels):
                raise TechnicalError("repair sample membership changed", error_code="matrix_axis")
            old_columns = [labels.index(label) + 5 for label in old_labels]
            new_columns = {labels.index(label) + 5: records for label, records in recovered.items()}
            for row in after:
                prior = next(before, [])
                if row[:5] + [row[i] for i in old_columns] != prior:
                    raise TechnicalError("repair changed an accepted column", error_code="repair_values")
                for column, records in new_columns.items():
                    record = records.get(row[0])
                    expected = "NA"
                    if record is not None:
                        expected = display_value(record["fpkm_uq"]) if index else record["raw"]
                    if row[column] != expected:
                        raise TechnicalError(f"{key} disagrees with verified STAR source", error_code="repair_values")
            if next(before, None) is not None:
                raise TechnicalError("repair shortened the accepted matrix", error_code="matrix_axis")
        if derived:
            with paths[key].open(encoding="utf-8") as source, derived[index].open(encoding="utf-8") as subset:
                full = csv.reader(source, delimiter="\t")
                filtered = csv.reader(subset, delimiter="\t")
                header = next(full)
                columns = [header.index(name) for name in next(filtered)[5:]]
                for row in full:
                    if gene_type == "ALL" or row[4] == gene_type:
                        if next(filtered, []) != row[:5] + [row[i] for i in columns]:
                            raise TechnicalError("repair derived matrix differs from canonical subset", error_code="repair_values")


def write_repair_record(candidate_root: Path, plan: Mapping[str, Any], run_id: str, status: str, current_release: str, attempted: Sequence[str], newly_successful: Sequence[str], still_failed: Sequence[str]) -> None:
    paths = output_paths(candidate_root, plan["project_id"])
    json_dump(paths["repair_record"], {
        "record_type": "PARTIAL_REPAIR", "project_id": plan["project_id"], "request_fingerprint": plan["request_fingerprint"],
        "original_planning_release": plan["planning_release"], "current_repair_execution_release": current_release,
        "accepted_baseline": plan["baseline"], "successful_count_before_repair": len(plan["successful_sample_ids"]), "failed_count_before_repair": len(plan["failed_sample_ids"]),
        "attempted_sample_ids": sorted(set(attempted), key=ascii_sort_key), "newly_successful_sample_ids": sorted(set(newly_successful), key=ascii_sort_key),
        "still_failed_sample_ids": sorted(set(still_failed), key=ascii_sort_key), "repair_run_id": run_id, "repair_time": utc_now(),
        "final_status": status, "replacement_verification": "PENDING",
    })


class ProjectPublicationLock:
    """Hold the per-project publication lock for one accepted result tree.

    The lock file lives beside the project tree, so replacing the tree cannot
    destroy the lock.  Publication of one project is serialized with
    publication of that same project only, while expensive candidate
    construction stays outside the lock.  The operating system releases the
    lock when the process exits, including an uncatchable termination.
    """

    def __init__(self, root: Path) -> None:
        self.path = root.parent / f".{root.name}.publication.lock"
        self._fd: int | None = None

    def __enter__(self) -> "ProjectPublicationLock":
        self._fd = os.open(self.path, os.O_RDWR | os.O_CREAT | getattr(os, "O_CLOEXEC", 0), 0o600)
        try:
            fcntl.flock(self._fd, fcntl.LOCK_EX)
        except OSError:
            os.close(self._fd)
            self._fd = None
            raise
        return self

    def __exit__(self, *exc_info: object) -> None:
        if self._fd is None:
            return
        try:
            fcntl.flock(self._fd, fcntl.LOCK_UN)
        finally:
            os.close(self._fd)
            self._fd = None


def accepted_tree_identity(root: Path) -> dict[str, str]:
    """Read the generation identity facts used for publication decisions.

    A directory can be moved by the operating system while a catchable
    interruption arrives, so restoration decisions compare the bytes actually
    present at each path instead of trusting remembered rename bookkeeping.
    """
    marker = root / "SUCCESS"

    def digest(path: Path) -> str:
        try:
            return sha256_file(path)
        except OSError:
            return ""

    try:
        success_lines = marker.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        success_lines = []
    run_id = ""
    if len(success_lines) > 1 and success_lines[1].startswith("run_id="):
        run_id = success_lines[1].split("=", 1)[1]
    return {
        "run_id": run_id,
        "success_sha256": digest(marker),
        "run_manifest_sha256": digest(root / "08_manifest" / "run_manifest.json"),
        "inventory_sha256": digest(root / "08_manifest" / "artifact_inventory.tsv"),
    }


def restore_prepublication_tree(old_root: Path, quarantine: Path, failed_candidate: Path, expected_identity: Mapping[str, str], *, tag: str, rollback_code: str) -> None:
    """Return the formal path to its pre-publication object after a failure.

    The actions are chosen from the state actually observed: which paths exist
    and which generation each moved object carries.  A candidate that already
    reached the formal path is isolated for inspection rather than deleted, so
    neither accepted nor candidate bytes are silently discarded.
    """
    if old_root.exists():
        if accepted_tree_identity(old_root) == dict(expected_identity):
            return
        if quarantine.exists() and accepted_tree_identity(quarantine) == dict(expected_identity):
            rename_noreplace(old_root, failed_candidate)
            rename_noreplace(quarantine, old_root)
            return
        raise TechnicalError(f"{tag} cannot identify the pre-publication accepted generation", error_code=rollback_code)
    if quarantine.exists():
        # The rename of the accepted tree completed before the failure; nothing
        # else can be at the formal path, so this object is the one to restore.
        rename_noreplace(quarantine, old_root)
        return
    raise TechnicalError(f"{tag} pre-publication accepted generation is unavailable", error_code=rollback_code)


def _replace_accepted_tree(old_root: Path, candidate_root: Path, project_id: str, expected_baseline: Mapping[str, Any], *, tag: str, run_id: str, changed_code: str, atomicity_code: str, rollback_code: str, accepted_label: str) -> None:
    """Atomically replace an accepted tree with a validated candidate generation.

    One implementation of the existing quarantine/rename/verify/rollback
    pattern serves both the frozen PARTIAL repair path and additive
    derived/subtype publication.  Per-project mutual exclusion, a baseline
    recheck inside the lock, and an identity recheck of the object actually
    moved into quarantine together keep a stale candidate from displacing a
    newer accepted generation.  A catchable interruption anywhere in the
    critical section restores the pre-publication accepted generation from the
    filesystem state actually present.
    """
    with ProjectPublicationLock(old_root):
        _replace_accepted_tree_locked(
            old_root, candidate_root, project_id, expected_baseline, tag=tag, run_id=run_id,
            changed_code=changed_code, atomicity_code=atomicity_code, rollback_code=rollback_code, accepted_label=accepted_label,
        )


def _replace_accepted_tree_locked(old_root: Path, candidate_root: Path, project_id: str, expected_baseline: Mapping[str, Any], *, tag: str, run_id: str, changed_code: str, atomicity_code: str, rollback_code: str, accepted_label: str) -> None:
    expected_identity = dict(expected_baseline)
    if not old_root.exists():
        raise ReviewError(f"{accepted_label} disappeared before publication", error_code=changed_code)
    if accepted_tree_identity(old_root) != expected_identity:
        raise ReviewError(f"{accepted_label} changed before publication", error_code=changed_code)
    parent = old_root.parent
    quarantine = parent / f".{old_root.name}.{tag}-old-{run_id}"
    failed_candidate = parent / f".{old_root.name}.{tag}-candidate-failed-{run_id}"
    if quarantine.exists() or failed_candidate.exists():
        raise TechnicalError(f"{tag} publication quarantine path already exists", error_code=atomicity_code)
    # Only a completed publication verification retires the quarantined old
    # generation; any earlier interruption or failure rolls back to it.
    publication_verified = False
    try:
        rename_noreplace(old_root, quarantine)
        # The object moved into quarantine must be the generation that was
        # checked; otherwise the checked and replaced objects diverged and the
        # candidate may not become accepted.
        if accepted_tree_identity(quarantine) != expected_identity:
            raise ReviewError(f"{accepted_label} changed during publication", error_code=changed_code)
        # The marker alone cannot reveal changed matrix bytes or late user
        # files. Verify the inventory of the actual directory we would retire.
        verify_published(quarantine, project_id)
        rename_noreplace(candidate_root, old_root)
        verify_published(old_root, project_id)
        if tag == "repair":
            record_path = output_paths(old_root, project_id)["repair_record"]
            record = _read_json_object(record_path, "repair_identity")
            record["replacement_verification"] = "PASS"
            record["replaced_at_utc"] = utc_now()
            record["new_final_success_sha256"] = sha256_file(output_paths(old_root, project_id)["success"])
            json_dump(record_path, record)
        publication_verified = True
    except BaseException as error:
        try:
            if not publication_verified:
                restore_prepublication_tree(old_root, quarantine, failed_candidate, expected_identity, tag=tag, rollback_code=rollback_code)
        except Exception as rollback_error:
            raise TechnicalError(f"{tag} rollback failed: {rollback_error}", error_code=rollback_code) from error
        if isinstance(error, SOPError):
            raise
        if isinstance(error, (KeyboardInterrupt, SystemExit)):
            raise
        raise TechnicalError(f"{tag} publication failed: {error}", error_code=atomicity_code) from error
    finally:
        if publication_verified:
            shutil.rmtree(quarantine, ignore_errors=True)


def promote_repair(old_root: Path, candidate_root: Path, plan: Mapping[str, Any], candidate_run_id: str) -> Path:
    candidate_manifest = _read_json_object(candidate_root / "08_manifest" / "run_manifest.json", "repair_identity")
    if candidate_manifest.get("project_id") != plan["project_id"] or candidate_manifest.get("resume_fingerprint") != plan["fingerprint"] or candidate_manifest.get("status") not in {"PARTIAL", "COMPLETE"}:
        raise ReviewError("repair candidate identity is not exact", error_code="repair_identity")
    _replace_accepted_tree(
        old_root, candidate_root, plan["project_id"], plan["baseline"],
        tag="repair", run_id=candidate_run_id,
        changed_code="repair_baseline_changed", atomicity_code="repair_atomicity", rollback_code="repair_rollback",
        accepted_label="accepted PARTIAL",
    )
    return old_root


def promote_derived_generation(old_root: Path, candidate_root: Path, plan: Mapping[str, Any], candidate_run_id: str) -> None:
    """Publish an additive derived/subtype candidate over the accepted COMPLETE tree."""
    candidate_manifest = _read_json_object(candidate_root / "08_manifest" / "run_manifest.json", "derived_identity")
    core_run_id = text(plan["manifest"].get("canonical_core_run_id")) or plan["run_id"]
    if candidate_manifest.get("project_id") != plan["project_id"] or candidate_manifest.get("run_id") != candidate_run_id or candidate_manifest.get("status") != "COMPLETE" or candidate_manifest.get("canonical_core_run_id") != core_run_id:
        raise ReviewError("derived candidate identity is not exact", error_code="derived_identity")
    _replace_accepted_tree(
        old_root, candidate_root, plan["project_id"], plan["baseline"],
        tag="derived", run_id=candidate_run_id,
        changed_code="accepted_core_changed", atomicity_code="derived_atomicity", rollback_code="derived_rollback",
        accepted_label="accepted COMPLETE core",
    )


def frozen_target_files(client: GDCClient, plan: Mapping[str, Any], target_file_ids: Sequence[str]) -> tuple[dict[str, dict[str, str]], list[dict[str, Any]]]:
    if not target_file_ids:
        return {}, []
    filter_value = {"op": "in", "content": {"field": "file_id", "value": sorted(target_file_ids, key=ascii_sort_key)}}
    rows, calls = client.collection("files", filter_value, FILE_FIELDS, page_size=1000)
    expected = {file_id: plan["selected_files"][file_id] for file_id in target_file_ids}
    frozen = {row["file_id"]: row for row in plan["selected_by_sample"].values()}
    available: dict[str, dict[str, str]] = {}
    for row in rows:
        if not isinstance(row, Mapping):
            raise TechnicalError("frozen-target response contains a malformed record", error_code="repair_target_schema")
        file_id = text(row.get("file_id") or row.get("id"))
        if file_id not in expected or file_id in available:
            raise TechnicalError("frozen-target response contains an unexpected or duplicate file", error_code="repair_target_identity")
        expected_row = expected[file_id]
        if any(text(row.get(key)) != expected_row[key] for key in ("file_name", "md5sum", "file_size")):
            raise TechnicalError(f"frozen target identity changed for {file_id}", error_code="repair_target_identity")
        lineages = lineages_for_file(row, plan["project_id"])
        if (not returned_file_matches(row, plan["project_id"]) or len(lineages) != 1
                or any(lineages[0][key] != frozen[file_id][key] for key in LINEAGE_FIELDS)):
            raise TechnicalError(f"frozen target eligibility or lineage changed for {file_id}", error_code="repair_target_identity")
        available[file_id] = expected_row
    return available, calls


def _inventory_map(root: Path) -> dict[str, str]:
    rows = read_tsv(root / "08_manifest" / "artifact_inventory.tsv")
    if not rows or rows[0] != ["relative_path", "artifact_role", "size_bytes", "sha256"]:
        raise ReviewError("accepted artifact inventory header is invalid", error_code="accepted_identity")
    result: dict[str, str] = {}
    for row in rows[1:]:
        if len(row) != 4 or row[0] in result:
            raise ReviewError("accepted artifact inventory rows are invalid", error_code="accepted_identity")
        result[row[0]] = row[3]
    return result


def reuse_preflight_lines(plan: Mapping[str, Any], metadata: MetadataRun, output: Path) -> list[str]:
    manifest = plan["manifest"]
    core_run_id = text(manifest.get("canonical_core_run_id")) or plan["run_id"]
    primary = eligible_primary_samples(plan)
    return [
        f"Project: {plan['project_id']}", f"Output: {output}",
        f"Canonical core run: {core_run_id}",
        f"Current accepted generation: {plan['run_id']}",
        f"GDC release: {metadata.state['data_release_version']} ({metadata.state['data_release_date']})",
        f"Delivered expression samples: {len(plan['successful_sample_ids'])}",
        f"Primary Tumor samples eligible for subtype output: {len(primary)}",
        "Mode: local derived selection from the accepted COMPLETE core (no expression download).",
        "The accepted canonical raw and display matrices stay byte-identical.",
        "A first-time subtype request may acquire only the pinned published annotation evidence.",
        "No expression data are downloaded and the GDC Data Transfer Tool is not invoked.",
    ]


def choose_reuse_subtype(project_id: str, scope: str, input_fn: Callable[[], str]) -> tuple[bool, str]:
    """Return (proceed, system); an empty system means no subtype output.

    The subtype pilot is limited to TCGA-BRCA; other projects never see the
    subtype menu even for an otherwise eligible scope.
    """
    if project_id != SUBTYPE_PROJECT_ID:
        return True, ""
    if scope not in SUBTYPE_ELIGIBLE_SCOPES:
        print(f"Subtype output is not offered for the {scope} scope; eligible scopes are All samples, All tumors, and Primary.")
        return True, ""
    while True:
        print("Subtype system or Quit [Q]:")
        print("  1. No subtype output")
        print("  2. Clinical receptor")
        print("  3. PAM50")
        print()
        print("Selection:")
        kind, answer = _read_control_or_value(input_fn)
        if kind == "cancel":
            return False, ""
        normalized = answer.strip().lower()
        if answer == "1" or normalized in {"none", "no"}:
            return True, ""
        if answer == "2" or normalized in {"clinical receptor", "clinical_receptor"}:
            return True, "clinical_receptor"
        if answer == "3" or normalized == "pam50":
            return True, "pam50"
        print("Enter 1, 2, or 3, or Q to quit.")


def derived_validation_rows(plan: Mapping[str, Any], metadata: MetadataRun, delivered: Sequence[Mapping[str, str]], genes: Sequence[Mapping[str, str]], request: Mapping[str, str], canonical_hashes: Mapping[str, str], subtype_outputs: Mapping[str, Any] | None, annotation_artifacts: int) -> list[dict[str, str]]:
    system = request.get("subtype_system", "")
    observed_selection = f"{request['scope']}/{gene_type_display(request['gene_type'])}" + (f"/{SUBTYPE_SYSTEM_LABELS[system]}" if system else "")
    rows = [
        {"check_id": "project_is_exact_tcga", "status": "PASS", "expected": "TCGA project", "observed": plan["project_id"], "detail": "Project program metadata confirmed TCGA in the accepted core generation"},
        {"check_id": "sample_uuid_authority", "status": "PASS", "expected": "unique sample UUIDs", "observed": str(len(metadata.samples)), "detail": "sample UUID drives selection; submitter ID is column label"},
        {"check_id": "sample_header_sort", "status": "PASS", "expected": "C-locale submitter IDs", "observed": str(len(delivered)), "detail": "canonical columns sorted bytewise"},
        {"check_id": "annotation_allowlist", "status": "PASS", "expected": "DNU/Center QC failed/Redaction only", "observed": str(metadata.annotation_counts), "detail": "inherited from the accepted core; no new annotation decision was made"},
        {"check_id": "gencode_v36_axis", "status": "PASS", "expected": "60660", "observed": str(len(genes)), "detail": "four STAR technical rows excluded"},
        {"check_id": "canonical_raw_display", "status": "PASS", "expected": "same five gene columns and sample axis", "observed": f"{len(genes)} x {len(delivered)}", "detail": "canonical raw and log2(FPKM-UQ+1) pairs unchanged"},
        {"check_id": "canonical_core_identity", "status": "PASS", "expected": "stable accepted canonical bytes", "observed": f"raw {canonical_hashes['canonical_raw_sha256'][:12]}; display {canonical_hashes['canonical_display_sha256'][:12]}", "detail": "canonical raw/display SHA-256 values equal the accepted core bytes"},
        {"check_id": "derived_selection", "status": "PASS", "expected": "requested derived selection", "observed": observed_selection, "detail": "added artifacts are filtered from the accepted canonical matrices with the same identity rules"},
        {"check_id": "reuse_no_expression_transfer", "status": "PASS", "expected": "no expression acquisition", "observed": f"0 expression downloads; DTT not invoked; annotation artifacts acquired: {annotation_artifacts}", "detail": "the accepted canonical core was reused locally in this generation"},
    ]
    if subtype_outputs:
        rows.append({"check_id": "subtype_classification", "status": "PASS", "expected": "pinned published annotation mapping", "observed": f"{subtype_outputs['assignments']} Primary Tumor columns / {subtype_outputs['label']}", "detail": ("Pinned Data S1 SHA-256 verified before classification." if annotation_artifacts else "Reused the accepted assignment record after checking its pinned identity and partition.")})
    rows.extend([
        {"check_id": "source_cleanup", "status": "PASS", "expected": "no source/temporary objects", "observed": "PASS", "detail": "No staged expression sources or transfer files remain. Any transient annotation workspace has been closed."},
        {"check_id": "empty_reserved_dirs", "status": "PASS", "expected": "04_results and 05_figures empty", "observed": "empty", "detail": "no 04_scripts created"},
    ])
    return rows


def verify_carried_forward(accepted_inventory: Mapping[str, str], candidate_inventory: Mapping[str, str], regenerated: set[str]) -> None:
    for relative, digest in accepted_inventory.items():
        if relative in regenerated:
            continue
        if candidate_inventory.get(relative) != digest:
            raise TechnicalError(f"accepted artifact was not carried forward byte-identically: {relative}", error_code="derived_carry_forward")


def write_derived_report(root: Path, plan: Mapping[str, Any], request: Mapping[str, str], produced: Sequence[str], canonical_hashes: Mapping[str, str], annotation_artifacts: int, run_id: str) -> None:
    prefix = f"TCGA_{project_code(plan['project_id'])}"
    system = request.get("subtype_system", "")
    core_run_id = text(plan["manifest"].get("canonical_core_run_id")) or plan["run_id"]
    lines = [
        f"# {PRODUCT_NAME} run report: {plan['project_id']}", "",
        "- Status: COMPLETE",
        f"- Canonical core run: {core_run_id}",
        f"- Current accepted generation: {run_id} (this publication; built from accepted generation {plan['run_id']}, GDC data release {plan['planning_release']})",
        "- This generation: local derived publication from the accepted canonical core",
        f"- Requested sample scope: {request['scope']}; gene type: {gene_type_display(request['gene_type'])}; subtype system: {SUBTYPE_SYSTEM_LABELS.get(system, 'none')}",
        "- Expression downloads this generation: 0; no GDC API call and no GDC Data Transfer Tool invocation",
        f"- Published annotation artifacts acquired: {annotation_artifacts}",
        f"- Canonical raw SHA-256: {canonical_hashes['canonical_raw_sha256']}",
        f"- Canonical display SHA-256: {canonical_hashes['canonical_display_sha256']}",
        f"- Added artifacts: {len(produced)}",
        "- Machine authority: `08_manifest/run_manifest.json`, `08_manifest/artifact_inventory.tsv`, `08_manifest/validation_checks.tsv`, and the subtype assignment record when present.",
        "- README contains the complete Methods; this report is an execution interpretation and does not create a competing Methods source.", "",
    ]
    (root / "06_reports" / f"{prefix}_run_report.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def subtype_authority(root: Path, project_id: str, plan: Mapping[str, Any], system: str, run_id: str) -> tuple[list[dict[str, str]], bool, str]:
    """Reuse an accepted assignment record, or acquire the pinned evidence once."""
    if assignment_path(root, system).is_file():
        return load_published_assignments(root, project_id, system, plan), False, ""
    with tempfile.TemporaryDirectory(prefix=".SOP-GDC-001-annotation-", dir=str(root.parent)) as directory:
        artifact_path, archive_sha256 = acquire_subtype_evidence(Path(directory))
        authority = read_subtype_workbook(artifact_path)
    return classify_subtype_assignments(system, plan, authority, run_id), True, archive_sha256


def build_derived_candidate(staging: Path, root: Path, project_id: str, plan: Mapping[str, Any], request: Mapping[str, str], metadata: MetadataRun, genes: Sequence[Mapping[str, str]], delivered: Sequence[Mapping[str, str]], run_id: str, started: str, inherited: Sequence[str]) -> dict[str, Any]:
    """Build a complete candidate generation from the accepted bytes.

    The accepted tree is only read here; every new artifact is written into
    the candidate staging tree.  The accepted canonical raw/display SHA-256
    values are re-asserted, and every carried-forward artifact is verified
    byte-identical before the candidate may be published.
    """
    print_stage("Building local derived artifacts")
    shutil.copytree(root, staging, dirs_exist_ok=True)
    paths = output_paths(staging, project_id)
    accepted_inventory = _inventory_map(root)
    canonical_hashes = {
        "canonical_raw_sha256": sha256_file(paths["canonical_raw"]),
        "canonical_display_sha256": sha256_file(paths["canonical_display"]),
    }
    for key, path in (("canonical_raw_sha256", paths["canonical_raw"]), ("canonical_display_sha256", paths["canonical_display"])):
        if accepted_inventory.get(path.relative_to(staging).as_posix()) != canonical_hashes[key]:
            raise TechnicalError("accepted canonical matrix bytes changed before derived publication", error_code="canonical_core_changed")
    scope, gene_type, system = request["scope"], request["gene_type"], request["subtype_system"]
    produced: list[str] = []
    derived_paths: list[Path] = []
    expected_derived_genes = [gene for gene in genes if gene_type == "ALL" or gene["gene_type"] == gene_type]
    if scope != "All samples" or gene_type != "ALL":
        derived_paths = derived_pair_paths(staging, project_id, scope, gene_type)
        chosen_sample_ids = {row["sample_submitter_id"] for row in delivered if scope_member(row, scope)}
        derive_matrix(paths["canonical_raw"], derived_paths[0], gene_type, chosen_sample_ids)
        derive_matrix(paths["canonical_display"], derived_paths[1], gene_type, chosen_sample_ids)
        produced.extend(path.relative_to(staging).as_posix() for path in derived_paths)
    accepted_evidence = plan["manifest"].get("subtype_evidence")
    accepted_evidence = dict(accepted_evidence) if isinstance(accepted_evidence, Mapping) else {}
    subtype_outputs: dict[str, Any] | None = None
    annotation_artifacts = 0
    evidence_records: dict[str, Any] = {}
    if system:
        rows, downloaded, archive_sha256 = subtype_authority(root, project_id, plan, system, run_id)
        columns = [row["sample_submitter_id"] for row in eligible_primary_samples(plan)]
        subtype_outputs = write_subtype_outputs(staging, project_id, system, rows, gene_type, genes, columns)
        annotation_artifacts = 1 if downloaded else 0
        for class_row in subtype_outputs["classes"]:
            produced.extend(path.relative_to(staging).as_posix() for path in (class_row["raw"], class_row["display"]))
        produced.append(subtype_outputs["assignment_path"].relative_to(staging).as_posix())
        produced.append((subtype_folder(staging, system) / "README.md").relative_to(staging).as_posix())
        evidence_records[system] = subtype_evidence_record(system, archive_sha256, utc_now()) if downloaded else accepted_evidence[system]
    # Validate every produced matrix before any authority file is regenerated.
    if derived_paths:
        expected_samples = sorted({row["sample_submitter_id"] for row in delivered if scope_member(row, scope)}, key=ascii_sort_key)
        validate_matrix(derived_paths[0], expected_derived_genes, expected_samples, False)
        validate_matrix(derived_paths[1], expected_derived_genes, expected_samples, True)
    if subtype_outputs:
        for class_row in subtype_outputs["classes"]:
            validate_matrix(class_row["raw"], expected_derived_genes, class_row["samples"], False)
            validate_matrix(class_row["display"], expected_derived_genes, class_row["samples"], True)
    derived_artifacts = sorted(set(text(value) for value in (plan["manifest"].get("derived_artifacts") or [])) | {value for value in produced if value.endswith(".tsv") and value.startswith("03_expression/")})
    core_run_id = text(plan["manifest"].get("canonical_core_run_id")) or plan["run_id"]
    new_manifest = dict(plan["manifest"])
    new_manifest.update({
        "schema_version": VERSION, "sop_version": VERSION, "run_id": run_id, "candidate_id": run_id, "status": "COMPLETE",
        "started_at_utc": started, "completed_at_utc": utc_now(),
        "canonical_core_run_id": core_run_id,
        **canonical_hashes,
        "derived_artifacts": derived_artifacts,
        "subtype_evidence": {**accepted_evidence, **evidence_records},
        "derived_generation": {
            "mode": "local_derived_selection",
            "requested_scope": scope, "requested_gene_type": gene_type, "subtype_system": system,
            "accepted_baseline": dict(plan["baseline"]),
            "canonical_core_run_id": core_run_id,
            "expression_downloads": 0, "annotation_artifacts_acquired": annotation_artifacts,
            "produced_artifacts": sorted(produced),
            "created_at_utc": utc_now(),
        },
    })
    json_dump(paths["run_manifest"], new_manifest)
    check_publishable_contents(staging)
    checks = derived_validation_rows(plan, metadata, delivered, genes, request, canonical_hashes, subtype_outputs, annotation_artifacts)
    write_tsv(paths["validation"], VALIDATION_FIELDS, checks)
    accepted_subtypes = accepted_subtype_descriptions(staging, new_manifest)
    write_readme(
        staging, metadata, delivered, scope, gene_type, "COMPLETE", paths, derived_paths, checks, genes,
        subtype=subtype_outputs,
        core_reuse={"canonical_core_run_id": core_run_id, "accepted_run_id": plan["run_id"], "generation_run_id": run_id},
        accepted_subtypes=accepted_subtypes, inherited=inherited,
    )
    write_derived_report(staging, plan, request, sorted(produced), canonical_hashes, annotation_artifacts, run_id)
    paths["log"].write_text("\n".join((
        f"{utc_now()} [EVENT] canonical core run={core_run_id}",
        f"{utc_now()} [EVENT] accepted baseline generation={plan['run_id']}",
        f"{utc_now()} [EVENT] this generation run={run_id}",
        f"{utc_now()} [EVENT] requested scope={scope} gene_type={gene_type} subtype_system={system or 'none'}",
        f"{utc_now()} [EVENT] accepted subtype systems={','.join(item['system'] for item in accepted_subtypes) or 'none'}",
        f"{utc_now()} [EVENT] expression downloads=0",
        f"{utc_now()} [EVENT] annotation artifacts acquired={annotation_artifacts}",
        f"{utc_now()} [EVENT] status=COMPLETE",
        f"{utc_now()} [EVENT] final artifacts fixed before inventory",
    )) + "\n", encoding="utf-8", newline="\n")
    regenerated = set(produced) | {
        "README.md",
        paths["run_manifest"].relative_to(staging).as_posix(),
        paths["validation"].relative_to(staging).as_posix(),
        paths["report"].relative_to(staging).as_posix(),
        paths["log"].relative_to(staging).as_posix(),
    }
    expected_inventory = artifact_rows(staging)
    verify_carried_forward(accepted_inventory, {row["relative_path"]: row["sha256"] for row in expected_inventory}, regenerated)
    write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), expected_inventory)
    verify_inventory(staging, expected_inventory)
    paths["success"].write_text(f"status=COMPLETE\nrun_id={run_id}\nartifact_inventory_sha256={sha256_file(paths['inventory'])}\n", encoding="utf-8", newline="\n")
    return {"produced": sorted(produced), "annotation_artifacts": annotation_artifacts, "subtype": subtype_outputs, "canonical_hashes": canonical_hashes}


def execute_reuse(project_id: str, dispatch: LocalDispatch, input_fn: Callable[[], str], root: Path, started: str, run_id: str) -> int:
    """Additive derived/subtype publication from an accepted COMPLETE core.

    No GDC API call, no DTT invocation, and no expression transfer happens on
    this path; only a first-time subtype request may acquire the pinned public
    annotation artifact into transient space.  The accepted tree is never
    mutated in place: a complete candidate generation is validated and then
    promoted with the existing atomic pattern.
    """
    plan = dispatch.accepted
    if plan is None:
        print("UNSAFE_REFUSE: accepted COMPLETE identity is unavailable", file=sys.stderr)
        return 3
    staging: Path | None = None
    metadata: MetadataRun | None = None
    failure_context: dict[str, Any] = {
        "failure_stage": "reuse_preflight",
        "failure_observed_at_utc": "",
        "request_scope": "",
        "request_gene_type": "",
        "request_fingerprint": request_fingerprint(project_id),
        "evidence_refs": [f"{root.name}/08_manifest/run_manifest.json", f"{root.name}/08_manifest/artifact_inventory.tsv"],
        "candidate_or_staging_ref": "",
        "resume_eligibility": "NOT_APPLICABLE",
    }
    try:
        print_stage("Checking accepted result")
        inspect_registered_expression_artifacts(root, project_id, plan)
        print("Accepted COMPLETE result found.")
        metadata = repair_metadata(plan, dict(plan["manifest"].get("gdc_status") or {}), [], [])
        for line in reuse_preflight_lines(plan, metadata, root):
            print(line)
        inherited = inherited_repair_columns(plan)
        print_repair_caution(inherited)
        genes = load_gene_table()
        delivered = sorted((row for row in plan["sample_rows"] if row.get("transfer_status") == "DELIVERED"), key=lambda row: ascii_sort_key(row["sample_submitter_id"]))
        selection = choose_scope_and_gene(metadata, input_fn, mode="reuse")
        if selection is None:
            print_cancelled(reuse=True)
            return 3
        scope, gene_type = selection
        proceed, subtype_system = choose_reuse_subtype(project_id, scope, input_fn)
        if not proceed:
            print_cancelled(reuse=True)
            return 3
        request = {"scope": scope, "gene_type": gene_type, "subtype_system": subtype_system}
        failure_context.update({
            "request_scope": scope, "request_gene_type": gene_type,
            "request_fingerprint": request_fingerprint(project_id, scope, gene_type, subtype_system=subtype_system),
            "failure_stage": "derived_build",
        })
        if not confirm_proceed(input_fn):
            print_cancelled(reuse=True)
            return 3
        units, authority_records, documentation_records = expected_derived_units(root, project_id, request)
        expected = [path for unit in units for path in unit] + authority_records + documentation_records
        if not expected:
            print_reuse_results(root, len(delivered), len(plan["selected_by_sample"]), annotation_artifacts=0, produced=[])
            print("Requested selection matches the accepted canonical pair; nothing was added.")
            return 0
        partial_units = [unit for unit in units if any(path.exists() for path in unit) and not all(path.exists() for path in unit)]
        if partial_units:
            missing = [path.relative_to(root).as_posix() for unit in partial_units for path in unit if not path.exists()]
            raise ReviewError(f"existing derived selection is incomplete: {', '.join(missing)}", error_code="incomplete_existing_derived_selection")
        failure_context["failure_stage"] = "derived_build"
        staging = root.parent / f".SOP-GDC-001_TCGA_{project_code(project_id)}_{run_id}.staging"
        staging.mkdir(parents=True, exist_ok=False)
        failure_context.update({
            "candidate_or_staging_ref": staging.relative_to(root.parent).as_posix(),
            "resume_eligibility": "NO",
            "evidence_refs": [f"{staging.relative_to(root.parent).as_posix()}/08_manifest/run_manifest.json"],
            "failure_stage": "derived_validation",
        })
        build = build_derived_candidate(staging, root, project_id, plan, request, metadata, genes, delivered, run_id, started, inherited)
        present = [path for path in expected if path.exists()]
        conflict_scope = [path for unit in units for path in unit] + authority_records
        differing = [path.relative_to(root).as_posix() for path in conflict_scope if path.exists() and (staging / path.relative_to(root)).read_bytes() != path.read_bytes()]
        if differing:
            raise ReviewError(f"existing derived artifact conflicts with the requested selection: {differing[0]}", error_code="conflicting_derived_artifact")
        if len(present) == len(expected):
            shutil.rmtree(staging)
            staging = None
            print_reuse_results(root, len(delivered), len(plan["selected_by_sample"]), annotation_artifacts=0, produced=[])
            print("All requested derived artifacts are already available byte-identically; the accepted result is unchanged.")
            return 0
        failure_context["failure_stage"] = "derived_publication"
        promote_derived_generation(root, staging, plan, run_id)
        staging = None
        print(f"PASS: {PRODUCT_NAME} {VERSION} published {root} (COMPLETE)")
        print_reuse_results(root, len(delivered), len(plan["selected_by_sample"]), annotation_artifacts=build["annotation_artifacts"], produced=build["produced"])
        return 0
    except KeyboardInterrupt:
        error = ReviewError("reuse interrupted before derived publication", error_code="keyboard_interrupt")
        write_failure_record(Path.home(), project_id, run_id, error, started, metadata, failure_context)
        print_failure(FAILURE_STEP_NAMES.get(text(failure_context.get("failure_stage")), "execution"), error.state, error.error_code, str(error), evidence=failure_evidence_path(Path.home(), project_id, run_id, error.state))
        return 3
    except ReviewError as error:
        if staging is not None and text(failure_context.get("failure_stage")) == "derived_validation":
            shutil.rmtree(staging, ignore_errors=True)
            if not staging.exists():
                failure_context.update(candidate_or_staging_ref="", evidence_refs=[])
        write_failure_record(Path.home(), project_id, run_id, error, started, metadata, failure_context)
        print_failure(FAILURE_STEP_NAMES.get(text(failure_context.get("failure_stage")), "execution"), error.state, error.error_code, str(error), evidence=failure_evidence_path(Path.home(), project_id, run_id, error.state))
        return 3
    except (SOPError, OSError) as exc:
        error = TechnicalError(f"file operation failed: {exc}", error_code="file_operation") if isinstance(exc, OSError) else exc
        write_failure_record(Path.home(), project_id, run_id, error, started, metadata, failure_context)
        print_failure(FAILURE_STEP_NAMES.get(text(failure_context.get("failure_stage")), "execution"), error.state, error.error_code, str(error), evidence=failure_evidence_path(Path.home(), project_id, run_id, error.state))
        return 1


def retain_failed_stage(staging: Path, context: dict[str, Any]) -> None:
    """Keep evidence but do not resume a finished attempt cycle or a dismantled candidate."""
    failed = staging.with_suffix(".failed")
    context["resume_eligibility"] = "NO"
    try:
        rename_noreplace(staging, failed)
    except SOPError:
        # Leave the original evidence in place on a no-clobber collision.
        return
    context.update(candidate_or_staging_ref=failed.name, evidence_refs=[failed.name])


def publish_initial(staging: Path, root: Path, project_id: str) -> None:
    with ProjectPublicationLock(root):
        identity = staging.stat()
        try:
            rename_noreplace(staging, root)
            verify_published(root, project_id)
        except BaseException as error:
            # An interrupt can arrive after rename returns in the kernel. Only
            # move our own directory back, never a competing publication.
            if not staging.exists() and root.exists() and os.path.samestat(identity, root.lstat()):
                rename_noreplace(root, staging)
            if isinstance(error, (SOPError, KeyboardInterrupt, SystemExit)):
                raise
            raise TechnicalError(f"initial publication failed: {error}", error_code="publish_readback") from error


def lock_staging(staging: Path) -> int:
    """Keep the same writer through resume, cleanup, rename and readback."""
    fd = os.open(staging, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ReviewError("another process is writing this staging directory", error_code="staging_busy") from exc
        if not os.path.samestat(os.fstat(fd), staging.lstat()):
            raise ReviewError("the staging directory changed", error_code="staging_identity")
        return fd
    except BaseException:
        os.close(fd)
        raise


def execute_initial(project_id: str, dispatch: LocalDispatch, input_fn: Callable[[], str], api_client: GDCClient, root: Path, started: str, run_id: str) -> int:
    metadata: MetadataRun | None = None
    staging: Path | None = dispatch.staging
    staging_fd = None
    failure_context: dict[str, Any] = {
        "failure_stage": "metadata_preflight" if dispatch.outcome == "NEW" else "resume_preflight",
        "failure_observed_at_utc": "",
        "request_scope": "",
        "request_gene_type": "",
        "request_fingerprint": request_fingerprint(project_id),
        "evidence_refs": [],
        "candidate_or_staging_ref": "",
        "resume_eligibility": "NOT_APPLICABLE",
    }
    try:
        if dispatch.outcome == "NEW":
            print_stage("Checking project metadata")
            metadata = discover_metadata(api_client, project_id)
            for line in preflight_lines(metadata, root):
                print(line)
            selection = choose_scope_and_gene(metadata, input_fn)
            if selection is None:
                print_cancelled()
                return 3
            scope, gene_type = selection
            failure_context.update({
                "request_scope": scope,
                "request_gene_type": gene_type,
                "request_fingerprint": request_fingerprint(project_id, scope, gene_type),
                "failure_stage": "pre_transfer",
            })
            if not confirm_proceed(input_fn):
                print_cancelled()
                return 3
            dtt_path, dtt_version, dtt_arch = resolve_dtt()
            status_response, status_transport = api_client.status()
            state = add_status(metadata.status_records, "S2", status_response)
            metadata.raw_calls.append({"name": "status", "transport": status_transport, "response": status_response})
            if state != metadata.state:
                raise ReviewError("GDC status changed after Proceed and before transfer", error_code="gdc_state_changed")
            fingerprint_value_payload = fingerprint_payload(metadata, scope, gene_type, dtt_version, dtt_arch)
            fingerprint_value = fingerprint_from_payload(fingerprint_value_payload)
            staging = root.parent / f".SOP-GDC-001_TCGA_{project_code(project_id)}_{run_id}.staging"
            staging.mkdir(parents=True, exist_ok=False)
            staging_fd = lock_staging(staging)
            write_resume_plan(staging, metadata, scope, gene_type, fingerprint_value, fingerprint_value_payload, dtt_version, dtt_arch)
            failure_context.update({
                "candidate_or_staging_ref": staging.relative_to(root.parent).as_posix(),
                "resume_eligibility": "YES",
                "evidence_refs": [
                    f"{staging.relative_to(root.parent).as_posix()}/resume_fingerprint.json",
                    f"{staging.relative_to(root.parent).as_posix()}/resume_plan.json",
                ],
                "failure_stage": "transfer",
            })
        else:
            print_stage("Checking resume state")
            if staging is None:
                raise ReviewError("unfinished staging is missing", error_code="staging_identity")
            staging_fd = lock_staging(staging)
            resume = load_resume_staging(staging, project_id)
            metadata, scope, gene_type = resume["metadata"], resume["scope"], resume["gene_type"]
            fingerprint_value, dtt_version, dtt_arch = resume["fingerprint"], resume["dtt_version"], resume["technical_platform_key"]
            failure_context.update({
                "request_scope": scope,
                "request_gene_type": gene_type,
                "request_fingerprint": request_fingerprint(project_id, scope, gene_type),
                "candidate_or_staging_ref": dispatch.staging.relative_to(root.parent).as_posix() if dispatch.staging else "",
                "resume_eligibility": "YES",
                "evidence_refs": [
                    f"{dispatch.staging.relative_to(root.parent).as_posix()}/{name}"
                    for name in ("resume_fingerprint.json", "resume_plan.json", "transfer_attempts.json")
                ] if dispatch.staging else [],
                "failure_stage": "transfer",
            })
            print(f"Resuming exact staging for {project_id}: {scope} + {gene_type}")
            if not confirm_proceed(input_fn):
                print_cancelled()
                return 3
            dtt_path, actual_version, actual_arch = resolve_dtt()
            if (actual_version, actual_arch) != (dtt_version, dtt_arch) or fingerprint(metadata, scope, gene_type, actual_version, actual_arch) != fingerprint_value:
                raise ReviewError("unfinished staging transfer or fingerprint identity changed", error_code="staging_identity")
            status_response, status_transport = api_client.status()
            state = add_status([], "RESUME", status_response)
            metadata.raw_calls.append({"name": "status", "transport": status_transport, "response": status_response})
            if state != metadata.state:
                raise ReviewError("GDC status changed before exact staging resume", error_code="gdc_state_changed")
        log_lines = [f"[STAGE] project={project_id}", f"[STAGE] selected scope={scope} gene_type={gene_type}"]
        failure_context["failure_stage"] = "transfer"
        print_stage("Downloading expression data")
        source_paths, attempts, dtt_path, dtt_version, dtt_arch, backend = transfer_files(staging, metadata.selected_files, log_lines)
        delivered = update_transfer_records(metadata, source_paths, attempts)
        if not delivered:
            raise TechnicalError("no sample survived transfer validation; accepted tree will not be published", error_code="no_publishable_sample")
        failure_context["failure_stage"] = "validation"
        print_stage("Verifying source files")
        genes = load_gene_table()
        verify_sources(source_paths, {file_id: metadata.selected_files[file_id] for file_id in source_paths}, genes)
        print_stage("Building and integrating matrices")
        make_tree(staging)
        paths = output_paths(staging, project_id)
        build_matrix(paths["canonical_raw"], source_paths, delivered, genes, False)
        build_matrix(paths["canonical_display"], source_paths, delivered, genes, True)
        chosen_sample_ids = {row["sample_submitter_id"] for row in delivered if scope_member(row, scope)}
        derived_paths: list[Path] = []
        if scope != "All samples" or gene_type != "ALL":
            derived_paths = derived_pair_paths(staging, project_id, scope, gene_type)
            derive_matrix(paths["canonical_raw"], derived_paths[0], gene_type, chosen_sample_ids)
            derive_matrix(paths["canonical_display"], derived_paths[1], gene_type, chosen_sample_ids)
        status_value = "COMPLETE" if len(delivered) == len(metadata.selected_files) else "PARTIAL"
        universe_payload = source_universe_payload(metadata)
        universe_hash = stable_sha256(universe_payload)
        json_dump(paths["snapshot"], build_snapshot(metadata, metadata.status_records))
        paths["download_manifest"].write_text(metadata.manifest_text, encoding="utf-8", newline="\n")
        write_tsv(paths["project_summary"], tuple(project_summary(metadata, delivered)), [project_summary(metadata, delivered)])
        write_tsv(paths["sample_disposition"], SAMPLE_FIELDS, metadata.sample_rows)
        write_tsv(paths["mapping"], MAPPING_FIELDS, metadata.mapping_rows)
        shutil.copyfile(GENCODE_RESOURCE, paths["gene_annotation"])
        write_tsv(paths["entity_annotations"], ANNOTATION_OUTPUT_FIELDS, metadata.annotation_rows)
        write_tsv(paths["status"], STATUS_FIELDS, status_tsv_rows(metadata.status_records, metadata.state))
        write_tsv(paths["source_manifest"], SOURCE_MANIFEST_FIELDS, source_manifest_rows(metadata))
        print_stage("Validating and publishing results")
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
        failure_context.update(failure_stage="cleanup", resume_eligibility="NO")
        source_cleanup = cleanup_transfer(staging)
        checks = validation_rows(metadata, delivered, genes, scope, gene_type, backend, source_cleanup)
        write_readme(staging, metadata, delivered, scope, gene_type, status_value, paths, derived_paths, checks, genes)
        write_report(staging, metadata, delivered, scope, gene_type, status_value, attempts)
        write_tsv(paths["validation"], VALIDATION_FIELDS, checks)
        json_dump(paths["run_manifest"], {
            "schema_version": VERSION, "sop_name": PRODUCT_NAME, "sop_version": VERSION, "run_id": run_id, "candidate_id": run_id, "repair": None,
            "canonical_core_run_id": run_id,
            "canonical_raw_sha256": sha256_file(paths["canonical_raw"]), "canonical_display_sha256": sha256_file(paths["canonical_display"]),
            "derived_generation": None, "subtype_evidence": {},
            "request_fingerprint": failure_context["request_fingerprint"],
            "status": status_value, "project_id": project_id, "output_root": str(root), "started_at_utc": started, "completed_at_utc": utc_now(),
            "gdc_status": metadata.state, "gdc_data_release": metadata.state["data_release_version"], "planning_release": metadata.state["data_release_version"], "expression_contract": EXPRESSION_FILTER,
            "sample_unit": "one unique GDC sample per column", "sample_scope": scope, "gene_type": gene_type,
            "canonical_raw": paths["canonical_raw"].relative_to(staging).as_posix(), "canonical_display": paths["canonical_display"].relative_to(staging).as_posix(),
            "canonical_gene_rows": len(genes), "canonical_sample_columns": len(delivered), "derived_artifacts": [path.relative_to(staging).as_posix() for path in paths["canonical_raw"].parent.glob(f"{paths['canonical_raw'].stem.split('_all_samples')[0]}_*.tsv") if path not in {paths["canonical_raw"], paths["canonical_display"]}],
            "selected_file_count": len(metadata.selected_files), "planned_sample_ids": sorted({row["sample_id"] for row in metadata.sample_rows if row.get("selected_file_id")}, key=ascii_sort_key), "delivered_sample_count": len(delivered), "failed_sample_count": len(metadata.selected_files) - len(delivered),
            "planned_targets": {row["sample_id"]: {"sample_id": row["sample_id"], "sample_submitter_id": row["sample_submitter_id"], "file_id": row["selected_file_id"], "file_name": metadata.selected_files[row["selected_file_id"]]["file_name"], "md5sum": metadata.selected_files[row["selected_file_id"]]["md5sum"], "file_size": metadata.selected_files[row["selected_file_id"]]["file_size"]} for row in metadata.sample_rows if row.get("selected_file_id")},
            "download_backend": backend, "dtt_absolute_path": str(dtt_path), "dtt_version": dtt_version, "dtt_architecture": dtt_arch,
            "dtt_connections": TRANSFER_CONNECTIONS, "chunk_size": CHUNK_SIZE, "max_file_attempts": MAX_FILE_ATTEMPTS, "download_attempts": attempts,
            "resume_fingerprint": fingerprint_value, "gencode_table_sha256": sha256_file(GENCODE_RESOURCE), "gene_axis_sha256": gene_axis_sha(genes),
            "source_universe": universe_payload, "source_universe_hash": universe_hash,
            "delivered_sample_ids": sorted({row["sample_id"] for row in delivered}, key=ascii_sort_key), "successful_sample_ids": sorted({row["sample_id"] for row in delivered}, key=ascii_sort_key), "failed_sample_ids": sorted({row["sample_id"] for row in metadata.sample_rows if row.get("selected_file_id")} - {row["sample_id"] for row in delivered}, key=ascii_sort_key), "delivered_sample_set_hash": delivered_sample_set_hash(delivered),
            "source_cleanup_status": source_cleanup, "reserved_empty_directories": ["04_results", "05_figures"], "no_clobber_publication": True,
        })
        paths["log"].write_text("\n".join(f"{utc_now()} {line}" for line in log_lines + [f"[EVENT] status={status_value}", f"[EVENT] source cleanup {source_cleanup}", "[EVENT] final artifacts fixed before inventory"]) + "\n", encoding="utf-8", newline="\n")
        expected_inventory = artifact_rows(staging)
        write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), expected_inventory)
        verify_inventory(staging, expected_inventory)
        paths["success"].write_text(f"status={status_value}\nrun_id={run_id}\nartifact_inventory_sha256={sha256_file(paths['inventory'])}\n", encoding="utf-8", newline="\n")
        failure_context["failure_stage"] = "publication"
        publish_initial(staging, root, project_id)
        staging = None
        print(f"PASS: {PRODUCT_NAME} {VERSION} published {root} ({status_value})")
        print_success_results(root, status_value, len(delivered), len(metadata.selected_files))
        return 0
    except CLIError:
        raise
    except (SOPError, KeyboardInterrupt, OSError) as exc:
        if isinstance(exc, KeyboardInterrupt):
            error = ReviewError("execution interrupted before publication completed", error_code="keyboard_interrupt")
        elif isinstance(exc, OSError):
            error = TechnicalError(f"file operation failed: {exc}", error_code="file_operation")
        else:
            error = exc
        if error.error_code == "staging_busy":
            print_failure("resume", error.state, error.error_code, str(error), evidence=staging)
            return 3
        if staging is not None and staging.is_dir() and (
            failure_context["resume_eligibility"] == "NO"
            or error.error_code in {"no_publishable_sample", "no_additional_sample"}
        ):
            retain_failed_stage(staging, failure_context)
        write_failure_record(Path.home(), project_id, run_id, error, started, metadata, failure_context)
        print_failure(FAILURE_STEP_NAMES.get(text(failure_context.get("failure_stage")), "execution"), error.state, error.error_code, str(error), evidence=failure_evidence_path(Path.home(), project_id, run_id, error.state))
        return 3 if isinstance(error, ReviewError) else 1
    finally:
        if staging_fd is not None:
            os.close(staging_fd)


def execute_repair(project_id: str, dispatch: LocalDispatch, input_fn: Callable[[], str], api_client: GDCClient, root: Path, started: str, run_id: str) -> int:
    plan = dispatch.accepted
    if plan is None:
        print("UNSAFE_REFUSE: accepted PARTIAL identity is unavailable", file=sys.stderr)
        return 3
    staging: Path | None = dispatch.staging
    staging_fd = None
    metadata: MetadataRun | None = None
    failure_context: dict[str, Any] = {
        "failure_stage": "repair_preflight",
        "failure_observed_at_utc": "",
        "request_scope": text(plan.get("scope")),
        "request_gene_type": text(plan.get("gene_type")),
        "request_fingerprint": text(plan.get("request_fingerprint")) or request_fingerprint(project_id, text(plan.get("scope")), text(plan.get("gene_type"))),
        "evidence_refs": [f"{root.name}/08_manifest/run_manifest.json", f"{root.name}/08_manifest/artifact_inventory.tsv"],
        "candidate_or_staging_ref": "",
        "resume_eligibility": "NOT_APPLICABLE",
    }
    try:
        print_stage("Checking accepted result")
        print("Accepted PARTIAL result found.")
        print(f"Completed samples: {len(plan['successful_sample_ids'])}")
        print(f"Samples remaining: {len(plan['failed_sample_ids'])}")
        print("Mode: PARTIAL repair")
        inherited = inherited_repair_columns(plan)
        print_repair_caution(inherited)
        status_response, status_transport = api_client.status()
        current_state = add_status([], "R0", status_response)
        target_file_ids = [plan["selected_by_sample"][sample_id]["file_id"] for sample_id in plan["failed_sample_ids"]]
        available, target_calls = frozen_target_files(api_client, plan, target_file_ids)
        if not confirm_proceed(input_fn):
            print_cancelled(repair=True)
            return 3
        if staging is None:
            staging = root.parent / f".SOP-GDC-001_TCGA_{project_code(project_id)}_{run_id}.staging"
            staging.mkdir(parents=True, exist_ok=False)
            staging_fd = lock_staging(staging)
            json_dump(staging / "resume_fingerprint.json", {"fingerprint": plan["fingerprint"], "created_at_utc": utc_now(), "project_id": project_id, "status": "REPAIR_STAGING"})
            json_dump(staging / "repair_state.json", {"mode": "repair", "project_id": project_id, "fingerprint": plan["fingerprint"], "accepted_baseline": plan["baseline"], "planning_release": plan["planning_release"], "scope": plan["scope"], "gene_type": plan["gene_type"], "target_sample_ids": plan["failed_sample_ids"], "target_file_ids": target_file_ids, "created_at_utc": utc_now()})
        else:
            staging_fd = lock_staging(staging)
            repair_state_for(staging, plan, project_id)
        failure_context.update({
            "candidate_or_staging_ref": staging.relative_to(root.parent).as_posix(),
            "resume_eligibility": "YES",
            "evidence_refs": [
                f"{staging.relative_to(root.parent).as_posix()}/{name}"
                for name in ("resume_fingerprint.json", "repair_state.json", "transfer_attempts.json")
            ],
            "failure_stage": "repair_transfer",
        })
        local_targets: dict[str, dict[str, str]] = {}
        for file_id in target_file_ids:
            local = staging / "verified_sources" / file_id
            expected = plan["selected_files"][file_id]
            if local.is_file() and local.stat().st_size == int(expected["file_size"]) and md5_file(local) == expected["md5sum"]:
                local_targets[file_id] = expected
        selected_for_transfer = {**available, **local_targets}
        log_lines = [f"[REPAIR] project={project_id}", f"[REPAIR] target_samples={len(plan['failed_sample_ids'])}"]
        print_stage("Downloading remaining samples")
        if not selected_for_transfer:
            raise TechnicalError("no frozen repair targets available", error_code="no_additional_sample")
        source_paths, attempts, dtt_path, dtt_version, dtt_arch, backend = transfer_files(staging, selected_for_transfer, log_lines)
        new_source_ids = set(source_paths) - {plan["selected_by_sample"][sample_id]["file_id"] for sample_id in plan["successful_sample_ids"]}
        if not new_source_ids:
            raise TechnicalError("no additional sample succeeded; accepted PARTIAL remains unchanged.", error_code="no_additional_sample")
        failure_context["failure_stage"] = "repair_validation"
        print_stage("Verifying source files")
        genes = load_gene_table()
        verify_sources(source_paths, {file_id: plan["selected_files"][file_id] for file_id in new_source_ids}, genes)
        new_rows = [plan["selected_by_sample"][sample_id] for sample_id in plan["failed_sample_ids"] if plan["selected_by_sample"][sample_id]["file_id"] in new_source_ids]
        print_stage("Building and integrating matrices")
        old_paths = output_paths(root, project_id)
        # Do not carry an old SUCCESS or claims of cleanup into an unfinished repair.
        replaced = {old_paths[key] for key in ("success", "run_manifest", "validation", "inventory", "log", "report", "repair_record")}
        replaced.add(root / "README.md")
        shutil.copytree(root, staging, dirs_exist_ok=True,
                        ignore=lambda folder, names: [name for name in names if Path(folder) / name in replaced])
        paths = output_paths(staging, project_id)
        sample_rows, mapping_rows = merge_repair_transfer_records(plan, new_source_ids)
        current_status_records = [{"gate": "R0", "checked_at_utc": utc_now(), "facts": current_state, "response": status_response}]
        raw_calls = [{"name": "status", "transport": status_transport, "response": status_response}, {"name": "frozen_target_files", "calls": target_calls}]
        metadata = repair_metadata({**plan, "sample_rows": sample_rows, "mapping_rows": mapping_rows}, current_state, current_status_records, raw_calls)
        delivered = sorted((row for row in sample_rows if row.get("transfer_status") == "DELIVERED"), key=lambda row: ascii_sort_key(row["sample_submitter_id"]))
        combine_matrix(old_paths["canonical_raw"], paths["canonical_raw"], {file_id: source_paths[file_id] for file_id in new_source_ids}, new_rows, genes, False)
        combine_matrix(old_paths["canonical_display"], paths["canonical_display"], {file_id: source_paths[file_id] for file_id in new_source_ids}, new_rows, genes, True)
        chosen_sample_ids = {row["sample_submitter_id"] for row in delivered if scope_member(row, plan["scope"])}
        derived_paths: list[Path] = []
        if plan["scope"] != "All samples" or plan["gene_type"] != "ALL":
            derived_paths = derived_pair_paths(staging, project_id, plan["scope"], plan["gene_type"])
            derive_matrix(paths["canonical_raw"], derived_paths[0], plan["gene_type"], chosen_sample_ids)
            derive_matrix(paths["canonical_display"], derived_paths[1], plan["gene_type"], chosen_sample_ids)
        status_value = "COMPLETE" if len(delivered) == len(plan["planned_sample_ids"]) else "PARTIAL"
        attempted_file_ids = {text(record.get("file_id")) for record in attempts if record.get("file_id")}
        attempted_sample_ids = [sample_id for sample_id in plan["failed_sample_ids"] if plan["selected_by_sample"][sample_id]["file_id"] in attempted_file_ids or plan["selected_by_sample"][sample_id]["file_id"] in new_source_ids]
        write_tsv(paths["project_summary"], tuple(project_summary(metadata, delivered)), [project_summary(metadata, delivered)])
        write_tsv(paths["sample_disposition"], SAMPLE_FIELDS, sample_rows)
        write_tsv(paths["mapping"], MAPPING_FIELDS, mapping_rows)
        write_tsv(paths["status"], STATUS_FIELDS, status_tsv_rows(current_status_records, current_state))
        write_tsv(paths["source_manifest"], SOURCE_MANIFEST_FIELDS, source_manifest_rows_frozen(plan))
        print_stage("Validating and publishing results")
        expected_sample_headers = [row["sample_submitter_id"] for row in delivered]
        raw_header, raw_gene_ids = validate_matrix(paths["canonical_raw"], genes, expected_sample_headers, False)
        display_header, display_gene_ids = validate_matrix(paths["canonical_display"], genes, expected_sample_headers, True)
        if raw_header != display_header or raw_gene_ids != display_gene_ids:
            raise TechnicalError("repair canonical raw/display axes differ", error_code="matrix_axis")
        expected_derived_genes = [gene for gene in genes if plan["gene_type"] == "ALL" or gene["gene_type"] == plan["gene_type"]]
        if derived_paths:
            validate_matrix(derived_paths[0], expected_derived_genes, sorted(chosen_sample_ids, key=ascii_sort_key), False)
            validate_matrix(derived_paths[1], expected_derived_genes, sorted(chosen_sample_ids, key=ascii_sort_key), True)
        verify_repair_values(old_paths, paths, derived_paths, source_paths, new_rows, plan["gene_type"])
        failure_context.update(failure_stage="cleanup", resume_eligibility="NO")
        status_cleanup = cleanup_transfer(staging)
        checks = validation_rows(metadata, delivered, genes, plan["scope"], plan["gene_type"], backend, status_cleanup, repair=True)
        write_readme(staging, metadata, delivered, plan["scope"], plan["gene_type"], status_value, paths, derived_paths, checks, genes, repair=True, inherited=inherited)
        write_repair_report(staging, plan, current_state["data_release_version"], delivered, attempts, status_value)
        write_tsv(paths["validation"], VALIDATION_FIELDS, checks)
        new_run_manifest = {
            "schema_version": VERSION, "sop_name": PRODUCT_NAME, "sop_version": VERSION, "run_id": run_id, "candidate_id": run_id,
            "canonical_core_run_id": run_id,
            "canonical_raw_sha256": sha256_file(paths["canonical_raw"]), "canonical_display_sha256": sha256_file(paths["canonical_display"]),
            "derived_generation": None, "subtype_evidence": {},
            "request_fingerprint": failure_context["request_fingerprint"],
            "status": status_value, "project_id": project_id, "output_root": str(root), "started_at_utc": started, "completed_at_utc": utc_now(),
            "gdc_status": current_state, "gdc_data_release": current_state["data_release_version"], "planning_release": plan["planning_release"], "current_repair_execution_release": current_state["data_release_version"], "expression_contract": EXPRESSION_FILTER,
            "sample_unit": "one unique GDC sample per column", "sample_scope": plan["scope"], "gene_type": plan["gene_type"], "canonical_raw": paths["canonical_raw"].relative_to(staging).as_posix(), "canonical_display": paths["canonical_display"].relative_to(staging).as_posix(),
            "canonical_gene_rows": len(genes), "canonical_sample_columns": len(delivered), "derived_artifacts": [path.relative_to(staging).as_posix() for path in paths["canonical_raw"].parent.glob(f"{paths['canonical_raw'].stem.split('_all_samples')[0]}_*.tsv") if path not in {paths["canonical_raw"], paths["canonical_display"]}],
            "selected_file_count": len(plan["selected_files"]), "planned_sample_ids": plan["planned_sample_ids"], "planned_targets": {sample_id: {"sample_id": sample_id, "sample_submitter_id": plan["selected_by_sample"][sample_id]["sample_submitter_id"], "file_id": plan["selected_by_sample"][sample_id]["file_id"], "file_name": plan["source_by_file"][plan["selected_by_sample"][sample_id]["file_id"]]["file_name"], "md5sum": plan["source_by_file"][plan["selected_by_sample"][sample_id]["file_id"]]["md5sum"], "file_size": plan["source_by_file"][plan["selected_by_sample"][sample_id]["file_id"]]["file_size"]} for sample_id in plan["planned_sample_ids"]}, "delivered_sample_count": len(delivered), "failed_sample_count": len(plan["planned_sample_ids"]) - len(delivered), "successful_sample_ids": sorted({row["sample_id"] for row in delivered}, key=ascii_sort_key), "failed_sample_ids": sorted(set(plan["planned_sample_ids"]) - {row["sample_id"] for row in delivered}, key=ascii_sort_key),
            "download_backend": backend, "dtt_absolute_path": str(dtt_path), "dtt_version": dtt_version, "dtt_architecture": dtt_arch, "dtt_connections": TRANSFER_CONNECTIONS, "chunk_size": CHUNK_SIZE, "max_file_attempts": MAX_FILE_ATTEMPTS, "download_attempts": attempts,
            "resume_fingerprint": plan["fingerprint"], "gencode_table_sha256": sha256_file(GENCODE_RESOURCE), "gene_axis_sha256": gene_axis_sha(genes), "source_universe": plan["manifest"].get("source_universe", {"project_id": project_id, "frozen_from_run_id": plan["run_id"]}), "source_universe_hash": plan["manifest"].get("source_universe_hash", ""), "delivered_sample_ids": sorted({row["sample_id"] for row in delivered}, key=ascii_sort_key), "delivered_sample_set_hash": delivered_sample_set_hash(delivered), "repair": {"original_run_id": plan["run_id"], "original_planning_release": plan["planning_release"], "current_repair_execution_release": current_state["data_release_version"], "accepted_baseline": plan["baseline"], "attempted_sample_ids": sorted(attempted_sample_ids, key=ascii_sort_key), "newly_successful_sample_ids": sorted({row["sample_id"] for row in new_rows}, key=ascii_sort_key), "still_failed_sample_ids": sorted(set(plan["planned_sample_ids"]) - {row["sample_id"] for row in delivered}, key=ascii_sort_key)},
            "source_cleanup_status": status_cleanup, "reserved_empty_directories": ["04_results", "05_figures"], "no_clobber_publication": True,
        }
        json_dump(paths["run_manifest"], new_run_manifest)
        write_repair_record(staging, plan, run_id, status_value, current_state["data_release_version"], attempted_sample_ids, [row["sample_id"] for row in new_rows], sorted(set(plan["planned_sample_ids"]) - {row["sample_id"] for row in delivered}, key=ascii_sort_key))
        paths["log"].write_text("\n".join(f"{utc_now()} {line}" for line in log_lines + [f"[EVENT] status={status_value}", f"[EVENT] source cleanup {status_cleanup}", "[EVENT] final artifacts fixed before inventory"]) + "\n", encoding="utf-8", newline="\n")
        expected_inventory = artifact_rows(staging)
        write_tsv(paths["inventory"], ("relative_path", "artifact_role", "size_bytes", "sha256"), expected_inventory)
        verify_inventory(staging, expected_inventory)
        paths["success"].write_text(f"status={status_value}\nrun_id={run_id}\nartifact_inventory_sha256={sha256_file(paths['inventory'])}\n", encoding="utf-8", newline="\n")
        failure_context["failure_stage"] = "repair_publication"
        promote_repair(root, staging, plan, run_id)
        staging = None
        print(f"PASS: {PRODUCT_NAME} {VERSION} repaired {root} ({status_value})")
        print_success_results(root, status_value, len(delivered), len(plan["planned_sample_ids"]))
        return 0
    except (SOPError, KeyboardInterrupt, OSError) as exc:
        if isinstance(exc, KeyboardInterrupt):
            error = ReviewError("execution interrupted before publication completed", error_code="keyboard_interrupt")
        elif isinstance(exc, OSError):
            error = TechnicalError(f"file operation failed: {exc}", error_code="file_operation")
        else:
            error = exc
        if error.error_code == "staging_busy":
            print_failure("resume", error.state, error.error_code, str(error), evidence=staging)
            return 3
        if staging is not None and staging.is_dir() and (
            failure_context["resume_eligibility"] == "NO"
            or error.error_code in {"no_publishable_sample", "no_additional_sample"}
        ):
            retain_failed_stage(staging, failure_context)
        write_failure_record(Path.home(), project_id, run_id, error, started, metadata, failure_context)
        print_failure(FAILURE_STEP_NAMES.get(text(failure_context.get("failure_stage")), "execution"), error.state, error.error_code, str(error), evidence=failure_evidence_path(Path.home(), project_id, run_id, error.state))
        return 3 if isinstance(error, ReviewError) else 1
    finally:
        if staging_fd is not None:
            os.close(staging_fd)


def write_repair_report(root: Path, plan: Mapping[str, Any], current_release: str, delivered: Sequence[Mapping[str, str]], attempts: Sequence[Mapping[str, Any]], status: str) -> None:
    prefix = f"TCGA_{project_code(plan['project_id'])}"
    (root / "06_reports" / f"{prefix}_run_report.md").write_text("\n".join((
        f"# {PRODUCT_NAME} repair report: {plan['project_id']}", "", f"- Status: {status}", f"- Original planning release: {plan['planning_release']}", f"- Current repair execution release: {current_release}",
        f"- Samples delivered: {len(delivered)}; samples remaining: {len(plan['planned_sample_ids']) - len(delivered)}", f"- Repair transfer history including prior attempts and local validation: {len(attempts)} records", f"- Frozen request fingerprint: `{plan['request_fingerprint']}`", "- The accepted PARTIAL baseline remained canonical until candidate validation and transactional publication.", "",
    )) + "\n", encoding="utf-8", newline="\n")


def execute_run(project_id: str, input_fn: Callable[[], str] | None = None, client: GDCClient | None = None) -> int:
    input_fn = input if input_fn is None else input_fn
    project_code(project_id)
    home = Path.home()
    root = output_root(home, project_id)
    try:
        dispatch = classify_local_state(root.parent, project_id)
    except (OSError, UnicodeError, csv.Error) as exc:
        dispatch = LocalDispatch("UNSAFE_REFUSE", root, reason=f"local evidence cannot be read ({exc}). Check file integrity and permissions")
    if dispatch.outcome == "COMPLETE_REFUSE":
        print_failure("preflight", "COMPLETE_REFUSE", "complete_result_protected", "accepted COMPLETE result is protected; no network or mutation.", evidence=None)
        return 3
    if dispatch.outcome == "UNSAFE_REFUSE":
        print_failure("preflight", "UNSAFE_REFUSE", "unsafe_existing_state", f"{dispatch.reason}; no network or mutation.", evidence=None)
        return 3
    started, run_id = utc_now(), new_run_id()
    # An accepted COMPLETE result is reused locally: the derived path makes no
    # GDC API call and never constructs a transfer client, so no expression
    # data can be reacquired by routing here.
    if dispatch.outcome == "CORE_REUSE":
        return execute_reuse(project_id, dispatch, input_fn, root, started, run_id)
    api_client = client or GDCClient()
    if dispatch.outcome in {"PARTIAL_REPAIR"} or (dispatch.outcome == "RESUME" and dispatch.accepted is not None):
        return execute_repair(project_id, dispatch, input_fn, api_client, root, started, run_id)
    return execute_initial(project_id, dispatch, input_fn, api_client, root, started, run_id)


HELP_TEXT = f"""SOP-GDC-001 {VERSION}

Purpose and supported scope:
  Retrieve and organize released TCGA RNA-seq STAR - Counts expression data
  for one exact GDC project. The SOP does not perform normalization, batch
  correction, downstream statistics or analysis. '~' is your HOME directory.

Usage and command roles:
  SOP-GDC-001 <PROJECT_ID>
  SOP-GDC-001 --version
  SOP-GDC-001 --help
  SOP-GDC-001 --list
  SOP-GDC-001 --doctor
  SOP-GDC-001 --maintain
  SOP-GDC-001 --status
  SOP-GDC-001 --upgrade [--from <archive.tar.gz>]
  SOP-GDC-001 --rollback
  SOP-GDC-001 --uninstall

Home-only management commands:
  --version, --help, --list, --doctor and --maintain must be run from HOME.
  Run: cd ~ && SOP-GDC-001 --doctor

Routine TCGA project run:
  Use one exact ID such as SOP-GDC-001 TCGA-BRCA.
  A new project performs metadata preflight, asks for a sample scope and a gene
  type through numbered menus (Q or Quit cancels; exact GENCODE v36 gene_type
  strings remain accepted), then asks Proceed [P] / Quit [Q] before expression
  data are downloaded.
  Canonical all-samples/all-genes raw and display matrices are always made;
  a non-default selection adds its corresponding derived raw/display pair.

Accepted COMPLETE core reuse:
  When an accepted COMPLETE result already exists, the same command opens local
  derived-selection mode instead: the accepted canonical matrices are verified
  and reused, the GDC Data Transfer Tool is not invoked, and expression
  downloads are 0.  The menu adds a derived sample-scope/gene-type pair and,
  for All samples, All tumors, or Primary, an optional TCGA-BRCA subtype
  system (Clinical receptor or PAM50) limited to Primary Tumor columns.
  A first-time subtype request acquires only the pinned published annotation
  evidence; repeating an identical selection is a no-op.  An accepted PARTIAL
  result still continues its repair path first.

  Stages are shown as [STAGE] lines and transfer progress as
  "Downloaded: n/m samples" at a 50-sample interval plus the final count.

Run outcomes and next actions:
  COMPLETE  A complete project tree was published.
  PARTIAL   Permanently failed files are recorded and their samples are omitted;
            the accepted tree remains repairable under its frozen plan.
  A completed run (COMPLETE or an accepted PARTIAL delivery) ends with [SUCCESS]
  and the result path; a PARTIAL summary keeps its missing-sample limitation
  visible. An execution failure, an interrupted/stopped run, or a
  COMPLETE_REFUSE no-clobber refusal ends with [FAIL], the recorded state, a
  short reason, retained evidence when one exists, and the --doctor command.
  Quitting at a menu or at the Proceed [P] / Quit [Q] confirmation, or end of
  input before execution, reports Cancelled and STOPPED_FOR_REVIEW without
  [FAIL]; nothing is downloaded and an accepted result is unchanged.

Default result location:
  ~/Lab_Project/Public_GDC/TCGA_<CODE>/
  Start with README.md, the seven-section Run report; the scientific matrices
  are under 03_expression/. 08_manifest/ holds the machine-readable authority
  (status, selection, checks, inventory) for investigation and traceability.

Lifecycle:
  ./SOP-GDC-001 --install    Install this extracted bundle from its bundle root.
  ./SOP-GDC-001 --upgrade    First upgrade from this extracted bundle root
                             (the route for an installed v1.0.0 layout).
  SOP-GDC-001 --upgrade [--from <archive.tar.gz>]
                             Installed command from HOME: upgrade from one
                             released archive in HOME (or an exact --from path)
                             with its .sha256 sidecar.
  SOP-GDC-001 --status       Read the installed active/available release state.
  SOP-GDC-001 --rollback     Switch to the one verified previous release.
  SOP-GDC-001 --uninstall    Remove only the verified active installation;
                             the confirmation prompt is Continue uninstall? [Y/N].
  Install and the first upgrade run from the extracted bundle root; after
  installation, status, rollback, uninstall and archive upgrades run through
  the installed command from HOME. User project data and reports are preserved.

Doctor and Maintain:
  --doctor   Read the latest uncompleted or failed delivery evidence only.
             It does not network, download, resume, repair or clean results.
  --maintain Check the installed baseline, GDC metadata contract and a possible
             DTT candidate without changing the active release. It writes one
             timestamped maintenance report in HOME.

Examples:
  cd ~
  SOP-GDC-001 --version
  SOP-GDC-001 --list
  SOP-GDC-001 TCGA-BRCA
  SOP-GDC-001 --upgrade --from ~/Downloads/SOP-GDC-001-v1.2.1.tar.gz

Boundaries:
  Active maintenance and qualification cover WSL2 x86_64 Linux only.
  The launcher uses /usr/bin/python3 (Python >=3.11). Native Linux and
  other architectures are outside this scope.
  The macOS arm64 profile is retained for compatibility. macOS maintenance
  is suspended and this candidate is not qualified for macOS. Bundled
  profiles in supported_platforms describe runtime dispatch only.
  The SOP does not install or select a Python distribution, modify PATH,
  activate conda, use Rosetta, publish releases or deploy.
"""


def management_home_error(args: Sequence[str]) -> str:
    if len(args) != 1 or args[0] not in MANAGEMENT_COMMANDS:
        return ""
    raw_home = os.environ.get("HOME", "")
    if not raw_home:
        return f"HOME_ONLY_REFUSE: {args[0]} requires a non-empty HOME; run 'cd ~' and retry"
    try:
        home = Path(raw_home).expanduser()
        if not home.is_absolute() or not home.is_dir():
            return f"HOME_ONLY_REFUSE: HOME is not a usable directory: {raw_home}; run 'cd ~' and retry"
        home = home.resolve()
        current = Path.cwd().resolve()
    except OSError as exc:
        return f"HOME_ONLY_REFUSE: cannot resolve HOME/current directory: {exc}; run 'cd ~' and retry"
    if current != home:
        return f"HOME_ONLY_REFUSE: {args[0]} must run from HOME; current={current}; required={home}; run 'cd ~' and retry"
    return ""


def load_management_module(filename: str) -> Any:
    module_path = RELEASE_ROOT / "python" / filename
    if not module_path.is_file():
        raise TechnicalError(f"management module is missing: {filename}", error_code="management_module")
    module_name = f"_sop_gdc_{filename.replace('.', '_')}"
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise TechnicalError(f"management module cannot be loaded: {filename}", error_code="management_module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_doctor_command() -> int:
    module = load_management_module("doctor.py")
    return int(module.run(Path.home().resolve(), sys.modules[__name__]))


def run_maintenance_command() -> int:
    module = load_management_module("maintenance.py")
    return int(module.run(Path.home().resolve(), sys.modules[__name__]))


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    home_error = management_home_error(args)
    if home_error:
        print(home_error, file=sys.stderr)
        return 2
    if args == ["--help"]:
        print(HELP_TEXT, end="")
        return 0
    if args == ["--version"]:
        print(f"{PRODUCT_NAME} {VERSION}")
        return 0
    if "--supersede-partial" in args:
        print("CLI_MISUSE: --supersede-partial was removed; rerun the ordinary SOP-GDC-001 <PROJECT_ID> command", file=sys.stderr)
        return 2
    if "--list" in args:
        if args != ["--list"]:
            print("CLI_MISUSE: --list is an independent top-level mode", file=sys.stderr)
            return 2
        try:
            return list_current_tcga_projects()
        except SOPError as error:
            print(f"FAILED: {error.error_code}; {error}", file=sys.stderr)
            return 1
    if args == ["--doctor"]:
        try:
            return run_doctor_command()
        except SOPError as error:
            print(f"FAILED: {error.error_code}; {error}", file=sys.stderr)
            return 1
    if args == ["--maintain"]:
        try:
            return run_maintenance_command()
        except SOPError as error:
            print(f"FAILED: {error.error_code}; {error}", file=sys.stderr)
            return 1
    if len(args) != 1 or args[0].startswith("-"):
        print("CLI_MISUSE: expected SOP-GDC-001 --list | --help | --version | --doctor | --maintain | <PROJECT_ID>", file=sys.stderr)
        return 2
    try:
        return execute_run(args[0])
    except CLIError as error:
        print(f"CLI_MISUSE: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
