#!/usr/bin/env python3
"""Export compressed HTML responses from one daily SQLite database."""
from __future__ import annotations

import argparse
from contextlib import closing
import csv
import gzip
import hashlib
import re
import sqlite3
from pathlib import Path


SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]+$")
MANIFEST = "html_manifest.csv"


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def file_name(request_id: str) -> str:
    stem = request_id if SAFE_NAME.fullmatch(request_id) else sha256(request_id.encode("utf-8"))
    return f"{stem}.html"


def export(database: Path, output: Path) -> int:
    if not database.is_file():
        raise ValueError(f"database không tồn tại: {database}")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError(f"thư mục xuất phải chưa tồn tại hoặc đang rỗng: {output}")

    with closing(sqlite3.connect(f"file:{database.resolve()}?mode=ro", uri=True)) as connection:
        stored = connection.execute(
            """SELECT request_id, product_url, http_status, observed_at_utc, raw_sha256, raw_gzip
               FROM requests WHERE raw_gzip IS NOT NULL ORDER BY rowid"""
        ).fetchall()

    rows: list[dict[str, object]] = []
    contents: list[tuple[str, bytes]] = []
    names: set[str] = set()
    for request_id, url, status, observed_at, stored_hash, compressed in stored:
        try:
            raw = gzip.decompress(compressed)
        except (gzip.BadGzipFile, EOFError, OSError) as exc:
            raise ValueError(f"raw_gzip hỏng ở request {request_id}") from exc
        computed_hash = sha256(raw)
        if stored_hash and stored_hash != computed_hash:
            raise ValueError(f"SHA-256 không khớp ở request {request_id}")
        name = file_name(str(request_id))
        if name in names:
            raise ValueError(f"tên file xuất bị trùng: {name}")
        names.add(name)
        contents.append((name, raw))
        rows.append({
            "request_id": request_id,
            "file_name": name,
            "product_url": url,
            "http_status": status,
            "observed_at_utc": observed_at,
            "raw_sha256": stored_hash or computed_hash,
            "computed_sha256": computed_hash,
            "raw_bytes": len(raw),
        })

    output.mkdir(parents=True, exist_ok=True)
    for name, raw in contents:
        (output / name).write_bytes(raw)
    with (output / MANIFEST).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys() if rows else (
            "request_id", "file_name", "product_url", "http_status", "observed_at_utc",
            "raw_sha256", "computed_sha256", "raw_bytes",
        ))
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Xuất HTML gốc từ file SQLite hằng ngày")
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(f"Đã xuất {export(args.database, args.output)} file HTML vào {args.output}")


if __name__ == "__main__":
    main()
