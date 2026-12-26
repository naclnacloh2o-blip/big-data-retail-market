"""Kiểm thử tự động cho Bước 2 (Bronze Ingest: daily.sqlite3 -> Bronze Parquet)."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path
import sqlite3

import pyarrow.parquet as pq

from retail_lakehouse.bronze.ingest import ingest_day_to_parquet
from retail_lakehouse.contracts.bronze_schema import BRONZE_SCHEMA


def _create_mock_sqlite(db_path: Path, rows: list[tuple]) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE requests (
            request_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            source TEXT NOT NULL,
            product_url TEXT NOT NULL,
            observed_at_utc TEXT NOT NULL,
            http_status INTEGER,
            raw_gzip BLOB,
            raw_sha256 TEXT,
            payload_json TEXT NOT NULL
        )
        """
    )
    conn.executemany(
        "INSERT INTO requests VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    conn.close()


def test_ingest_day_preserves_rows_bytes_and_handles_null_body(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    out_root = tmp_path / "bronze"
    day = "2026-12-14"

    html_1 = b"<html><body>HONOR 400 5G 11490000</body></html>"
    gz_1 = gzip.compress(html_1, compresslevel=9, mtime=0)
    sha_1 = hashlib.sha256(html_1).hexdigest()

    html_2 = b"<html><body>iPhone 17 23990000</body></html>"
    gz_2 = gzip.compress(html_2, compresslevel=9, mtime=0)
    sha_2 = hashlib.sha256(html_2).hexdigest()

    # Giả lập 1 file SQLite có 3 dòng: 2 trang HTTP 200 và 1 trang redirect HTTP 301 không có body
    _create_mock_sqlite(
        data_root / "cellphones" / day / "daily.sqlite3",
        [
            (
                "req-001", "run-1", "cellphones", "https://cellphones.com.vn/p1",
                "2026-12-14T02:00:00+00:00", 200, gz_1, sha_1,
                json.dumps({"market": "VN", "category": "smartphone", "raw_uncompressed_bytes": len(html_1)}),
            ),
            (
                "req-002", "run-1", "cellphones", "https://cellphones.com.vn/p2",
                "2026-12-14T02:01:00+00:00", 200, gz_2, sha_2,
                json.dumps({"market": "VN", "category": "smartphone", "raw_uncompressed_bytes": len(html_2)}),
            ),
            (
                "req-003", "run-1", "cellphones", "https://cellphones.com.vn/old-link",
                "2026-12-14T02:02:00+00:00", 301, None, None,
                json.dumps({"market": "VN", "category": "smartphone", "raw_uncompressed_bytes": 0}),
            ),
        ],
    )

    # Cố tình đặt batch_size=2 để kiểm chứng vòng lặp while fetchmany(2) không bỏ sót dòng thứ 3
    manifest = ingest_day_to_parquet(
        data_root=data_root,
        crawl_date=day,
        output_root=out_root,
        batch_size=2,
    )

    assert manifest["sqlite_row_count"] == 3
    assert manifest["parquet_row_count"] == 3
    assert manifest["rows_with_body"] == 2
    assert manifest["rows_without_body"] == 1

    out_file = Path(manifest["output_parquet"])
    assert out_file.is_file()

    # 1. Đọc trực tiếp file Parquet -> khớp đúng BRONZE_SCHEMA (không trùng cột phân vùng)
    pf = pq.ParquetFile(out_file)
    assert pf.schema_arrow.equals(BRONZE_SCHEMA)

    # 2. Đọc cả thư mục gốc theo chuẩn Hive partitioning -> tự nhận thêm cột crawl_date từ tên thư mục
    table = pq.read_table(out_root)
    records = table.to_pylist()
    assert [r["request_id"] for r in records] == ["req-001", "req-002", "req-003"]
    assert records[0]["crawl_date"] == day
    assert records[0]["market"] == "VN"
    assert records[0]["category"] == "smartphone"
    assert gzip.decompress(records[0]["raw_gzip"]) == html_1
    assert records[2]["http_status"] == 301
    assert records[2]["raw_gzip"] is None
