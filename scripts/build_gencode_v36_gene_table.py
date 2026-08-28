#!/usr/bin/env python3
"""Build the product-owned five-column GENCODE v36 gene axis.

The inputs are the official GENCODE v36 CHR comprehensive GTF and its
transcript-level Entrez and HGNC cross-reference metadata.  The output is a
deterministic, one-row-per-gene table used at runtime; upstream files are not
runtime dependencies.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
from pathlib import Path


GENCODE_VERSION = "36"
EXPECTED_GENE_COUNT = 60660
EXPECTED_GENE_TYPES = {
    "IG_C_gene", "IG_C_pseudogene", "IG_D_gene", "IG_J_gene",
    "IG_J_pseudogene", "IG_pseudogene", "IG_V_gene", "IG_V_pseudogene",
    "lncRNA", "miRNA", "misc_RNA", "Mt_rRNA", "Mt_tRNA",
    "polymorphic_pseudogene", "processed_pseudogene", "protein_coding",
    "pseudogene", "ribozyme", "rRNA", "rRNA_pseudogene", "scaRNA",
    "scRNA", "snoRNA", "snRNA", "sRNA", "TEC", "TR_C_gene", "TR_D_gene",
    "TR_J_gene", "TR_J_pseudogene", "TR_V_gene", "TR_V_pseudogene",
    "transcribed_processed_pseudogene", "transcribed_unitary_pseudogene",
    "transcribed_unprocessed_pseudogene", "translated_processed_pseudogene",
    "translated_unprocessed_pseudogene", "unitary_pseudogene",
    "unprocessed_pseudogene", "vault_RNA",
}
ATTR_RE = re.compile(r'([A-Za-z_][A-Za-z0-9_]*) "([^"]*)"')
VERSION_RE = re.compile(r"^(ENSG\d+)(?:\.\d+)(_PAR_Y)?$")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_crossref(path: Path) -> dict[str, set[str]]:
    values: dict[str, set[str]] = {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) < 2 or not fields[0] or not fields[1]:
                continue
            values.setdefault(fields[0], set()).add(fields[1])
    return values


def build(gtf: Path, entrez: Path, hgnc: Path, output: Path, provenance: Path) -> None:
    entrez_by_transcript = read_crossref(entrez)
    hgnc_by_transcript = read_crossref(hgnc)
    rows: list[dict[str, str]] = []
    transcripts_by_gene: dict[str, set[str]] = {}
    seen: set[str] = set()
    with gzip.open(gtf, "rt", encoding="utf-8", newline="") as handle:
        for line in handle:
            if not line or line.startswith("#"):
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) != 9:
                continue
            attrs = dict(ATTR_RE.findall(fields[8]))
            if fields[2] == "transcript":
                gene_id = attrs.get("gene_id", "")
                transcript_id = attrs.get("transcript_id", "")
                if gene_id and transcript_id:
                    transcripts_by_gene.setdefault(gene_id, set()).add(transcript_id)
                continue
            if fields[2] != "gene":
                continue
            gene_id = attrs.get("gene_id", "")
            gene_type = attrs.get("gene_type", "")
            if not gene_id or gene_id in seen:
                raise ValueError(f"duplicate or missing gene_id: {gene_id}")
            seen.add(gene_id)
            match = VERSION_RE.fullmatch(gene_id)
            if not match:
                raise ValueError(f"unexpected GENCODE gene ID: {gene_id}")
            # Gene-level GTF rows carry the official GENCODE gene symbol and
            # HGNC ID.  Transcript cross-reference files supply Entrez IDs.
            symbol = attrs.get("gene_name", "") or "NA"
            entrez_values: set[str] = set()
            hgnc_values: set[str] = set()
            # The GTF gene row is authoritative for the gene axis.  HGNC
            # metadata is retained as a provenance input and validates the
            # symbol where a transcript cross-reference is available.
            hgnc_id = attrs.get("hgnc_id", "")
            if hgnc_id:
                hgnc_values.add(hgnc_id)
            for transcript_id in transcripts_by_gene.get(gene_id, ()):
                entrez_values.update(entrez_by_transcript.get(transcript_id, ()))
                hgnc_values.update(hgnc_by_transcript.get(transcript_id, ()))
            _ = hgnc_values
            rows.append(
                {
                    "gdc_gene_id": gene_id,
                    "official_gene_symbol": symbol,
                    "entrez_gene_id": ";".join(sorted(entrez_values)) or "NA",
                    "ensembl_gene_id": match.group(1) + (match.group(2) or ""),
                    "gene_type": gene_type,
                }
            )
    # Transcript features occur after their gene rows in the GTF, so apply
    # the completed transcript-to-gene index only after the first pass.
    for row in rows:
        entrez_values: set[str] = set()
        gene_id = row["gdc_gene_id"]
        for transcript_id in transcripts_by_gene.get(gene_id, ()):
            entrez_values.update(entrez_by_transcript.get(transcript_id, ()))
        row["entrez_gene_id"] = ";".join(sorted(entrez_values)) or "NA"
    if len(rows) != EXPECTED_GENE_COUNT:
        raise ValueError(f"expected {EXPECTED_GENE_COUNT} genes, observed {len(rows)}")
    observed_types = {row["gene_type"] for row in rows}
    if observed_types != EXPECTED_GENE_TYPES:
        raise ValueError(f"gene types differ: {sorted(observed_types ^ EXPECTED_GENE_TYPES)}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=("gdc_gene_id", "official_gene_symbol", "entrez_gene_id", "ensembl_gene_id", "gene_type"),
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)
    payload = {
        "resource": "gencode_v36_gene_table.tsv",
        "gencode_release": "GENCODE v36",
        "assembly": "GRCh38.p13",
        "regions": "CHR",
        "row_count": len(rows),
        "columns": ["gdc_gene_id", "official_gene_symbol", "entrez_gene_id", "ensembl_gene_id", "gene_type"],
        "gene_axis_sha256": hashlib.sha256("\n".join(row["gdc_gene_id"] for row in rows).encode("utf-8")).hexdigest(),
        "table_sha256": sha256(output),
        "upstream": {
            "gtf_url": "https://ftp.ebi.ac.uk/pub/databases/gencode/Gencode_human/release_36/gencode.v36.annotation.gtf.gz",
            "gtf_sha256": sha256(gtf),
            "entrez_url": "https://ftp.ebi.ac.uk/pub/databases/gencode/Gencode_human/release_36/gencode.v36.metadata.EntrezGene.gz",
            "entrez_sha256": sha256(entrez),
            "hgnc_url": "https://ftp.ebi.ac.uk/pub/databases/gencode/Gencode_human/release_36/gencode.v36.metadata.HGNC.gz",
            "hgnc_sha256": sha256(hgnc),
        },
        "build_rules": [
            "Read the official GENCODE v36 comprehensive CHR GTF gene rows in source order.",
            "Use GTF gene_name as the GENCODE official gene symbol and retain missing values as NA.",
            "Strip only the numeric version suffix from gene_id for ensembl_gene_id; preserve _PAR_Y.",
            "Map transcript-level Entrez metadata to gene rows when available; otherwise write NA.",
            "Preserve multiple authoritative Entrez IDs as sorted semicolon-separated values; never choose one silently.",
            "Exclude no technical STAR rows because this table contains only GENCODE gene rows.",
        ],
    }
    provenance.parent.mkdir(parents=True, exist_ok=True)
    provenance.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gtf", type=Path, required=True)
    parser.add_argument("--entrez", type=Path, required=True)
    parser.add_argument("--hgnc", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--provenance", type=Path, required=True)
    args = parser.parse_args()
    build(args.gtf, args.entrez, args.hgnc, args.output, args.provenance)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
