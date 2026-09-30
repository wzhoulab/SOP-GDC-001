#!/usr/bin/env python3
"""Write a complete byte/hash baseline of an accepted result tree.

Used before any upgrade or reuse publication so later preservation claims can be
proven against exact per-file SHA-256 values.  Read-only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    root = args.root
    rows = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        rows.append({"relative_path": relative, "size_bytes": path.stat().st_size, "sha256": sha256_file(path)})
    with args.out.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("relative_path\tsize_bytes\tsha256\n")
        for row in rows:
            handle.write(f"{row['relative_path']}\t{row['size_bytes']}\t{row['sha256']}\n")
    summary = {
        "root": str(root),
        "files": len(rows),
        "total_bytes": sum(row["size_bytes"] for row in rows),
        "baseline_sha256": hashlib.sha256(json.dumps(rows, sort_keys=True).encode("utf-8")).hexdigest(),
        "canonical": {row["relative_path"]: row["sha256"] for row in rows if row["relative_path"].startswith("03_expression/") and "all_samples_all_genes" in row["relative_path"]},
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
