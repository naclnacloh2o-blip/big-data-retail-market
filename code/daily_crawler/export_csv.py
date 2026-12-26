#!/usr/bin/env python3
"""Export a readable CSV from one daily SQLite file on demand."""
from __future__ import annotations

import argparse
from contextlib import closing
import csv
import json
import sqlite3
from pathlib import Path


TABLES = {"requests", "products", "observations", "run_summaries"}


def export(database: Path, table: str, output: Path) -> int:
    if table not in TABLES:
        raise ValueError(f"unsupported table: {table}")
    with closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True)) as connection:
        payloads = [json.loads(row[0]) for row in connection.execute(f"SELECT payload_json FROM {table}")]
    fields = sorted({key for payload in payloads for key in payload})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for payload in payloads:
            writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value for key, value in payload.items()})
    return len(payloads)


def main() -> None:
    parser = argparse.ArgumentParser(description="Xuất CSV thủ công từ một file dữ liệu ngày")
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--table", choices=sorted(TABLES), default="observations")
    args = parser.parse_args()
    print(f"Đã xuất {export(args.database, args.table, args.output)} dòng vào {args.output}")


if __name__ == "__main__":
    main()
