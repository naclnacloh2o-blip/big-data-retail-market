#!/usr/bin/env python3
"""Lệnh chạy mỏng (CLI) cho Bước 2: đóng gói daily.sqlite3 theo ngày thành Bronze Parquet."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from retail_lakehouse.bronze.ingest import ingest_day_to_parquet


def main() -> None:
    parser = argparse.ArgumentParser(description="Chuyển daily.sqlite3 của 1 ngày sang Bronze Parquet.")
    parser.add_argument("--date", required=True, help="Ngày thu thập dạng YYYY-MM-DD (ví dụ 2026-12-14)")
    parser.add_argument("--data-root", type=Path, default=PROJECT_ROOT / "data", help="Thư mục chứa data/")
    parser.add_argument(
        "--output-root",
        type=Path,
        default=PROJECT_ROOT / "runs" / "bronze_requests",
        help="Thư mục xuất file Bronze Parquet",
    )
    parser.add_argument("--source", action="append", help="Lọc riêng 1 hoặc vài nguồn (tùy chọn)")
    parser.add_argument("--batch-size", type=int, default=200, help="Số dòng đọc mỗi lượt fetchmany")
    args = parser.parse_args()

    manifest = ingest_day_to_parquet(
        data_root=args.data_root,
        crawl_date=args.date,
        output_root=args.output_root,
        sources=args.source,
        batch_size=args.batch_size,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
