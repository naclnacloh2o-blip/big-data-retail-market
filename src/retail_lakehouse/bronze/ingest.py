"""Bước 2 · Tầng Bronze: đọc daily.sqlite3 (chỉ đọc) và đóng gói thành Bronze Parquet.

Tầng này CHƯA giải nén và CHƯA bóc HTML:
- Chỉ chuyển định dạng từ SQLite (1 máy) sang Parquet (HDFS + Spark 2 máy đọc song song được).
- Chỉ đọc sẵn 3 trường metadata (market, category, raw_uncompressed_bytes) từ cột payload_json
  ra thành cột riêng để bước sau lọc nhanh.

Thư viện dùng:
- sqlite3 (chuẩn Python): mở mode=ro + fetchmany(batch_size) để không tốn RAM và không khóa crawler.
- json (chuẩn Python): đọc chuỗi metadata payload_json.
- pyarrow & pyarrow.parquet: tạo bảng cột đúng BRONZE_SCHEMA và ghi nối từng lô xuống file .parquet.
"""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Iterator

import pyarrow as pa
import pyarrow.parquet as pq

from retail_lakehouse.contracts.bronze_schema import (
    BRONZE_SCHEMA,
    BRONZE_SCHEMA_VERSION,
)

SELECT_REQUESTS_SQL = """
SELECT
    request_id,
    run_id,
    source,
    product_url,
    observed_at_utc,
    http_status,
    raw_gzip,
    raw_sha256,
    payload_json
FROM requests
ORDER BY request_id
"""


def find_sqlite_files_for_date(
    data_root: Path,
    crawl_date: str,
    sources: list[str] | None = None,
) -> list[Path]:
    """Tìm tất cả file data/<source>/<crawl_date>/daily.sqlite3 của một ngày."""
    root = data_root.resolve()
    files = sorted(root.glob(f"*/{crawl_date}/daily.sqlite3"))
    if sources:
        allowed = set(sources)
        files = [path for path in files if path.parent.parent.name in allowed]
    return files


def iter_sqlite_batches(
    sqlite_path: Path,
    data_root: Path,
    crawl_date: str,
    batch_size: int = 200,
) -> Iterator[list[dict]]:
    """Đọc 1 file daily.sqlite3 ở chế độ chỉ đọc và trả từng lô batch_size dòng."""
    uri = f"file:{sqlite_path.resolve()}?mode=ro"
    relpath = str(sqlite_path.resolve().relative_to(data_root.resolve()))

    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.execute("PRAGMA query_only=ON")
        cursor = conn.execute(SELECT_REQUESTS_SQL)
        while True:
            raw_rows = cursor.fetchmany(batch_size)
            if not raw_rows:
                break
            batch: list[dict] = []
            for (
                request_id,
                run_id,
                source,
                product_url,
                observed_at_utc,
                http_status,
                raw_gzip,
                raw_sha256,
                payload_json,
            ) in raw_rows:
                meta = json.loads(payload_json) if payload_json else {}
                uncompressed = meta.get("raw_uncompressed_bytes")
                batch.append(
                    {
                        "request_id": request_id,
                        "run_id": run_id,
                        "source": source,
                        "market": meta.get("market"),
                        "category": meta.get("category"),
                        "product_url": product_url,
                        "observed_at_utc": observed_at_utc,
                        "http_status": int(http_status) if http_status is not None else None,
                        "raw_gzip": bytes(raw_gzip) if raw_gzip is not None else None,
                        "raw_sha256": raw_sha256,
                        "raw_uncompressed_bytes": int(uncompressed) if uncompressed is not None else None,
                        "source_sqlite_relpath": relpath,
                    }
                )
            yield batch


def ingest_day_to_parquet(
    data_root: Path,
    crawl_date: str,
    output_root: Path,
    sources: list[str] | None = None,
    batch_size: int = 200,
    compression: str = "snappy",
) -> dict:
    """Gom toàn bộ daily.sqlite3 của 1 ngày thành 1 file Bronze Parquet + manifest kiểm đếm.

    Ghi vào file tạm trước rồi mới đổi tên (atomic rename) để lỡ mất điện/tắt ngang
    không bao giờ để lại file .parquet bị rách nửa vời.
    """
    sqlite_files = find_sqlite_files_for_date(data_root, crawl_date, sources=sources)
    if not sqlite_files:
        raise FileNotFoundError(f"Không tìm thấy daily.sqlite3 nào cho ngày {crawl_date} trong {data_root}")

    partition_dir = output_root.resolve() / f"crawl_date={crawl_date}"
    partition_dir.mkdir(parents=True, exist_ok=True)
    final_parquet = partition_dir / "part-000.parquet"
    tmp_parquet = partition_dir / ".part-000.parquet.tmp"

    sqlite_row_count = 0
    rows_with_body = 0
    total_sqlite_bytes = 0
    total_raw_gzip_bytes = 0
    total_uncompressed_bytes = 0
    per_source_counts: dict[str, int] = {}

    try:
        with pq.ParquetWriter(tmp_parquet, BRONZE_SCHEMA, compression=compression) as writer:
            for sqlite_path in sqlite_files:
                source_name = sqlite_path.parent.parent.name
                total_sqlite_bytes += sqlite_path.stat().st_size
                source_count = 0
                for batch in iter_sqlite_batches(
                    sqlite_path=sqlite_path,
                    data_root=data_root,
                    crawl_date=crawl_date,
                    batch_size=batch_size,
                ):
                    table = pa.Table.from_pylist(batch, schema=BRONZE_SCHEMA)
                    writer.write_table(table)
                    source_count += len(batch)
                    sqlite_row_count += len(batch)
                    for row in batch:
                        if row["raw_gzip"] is not None:
                            rows_with_body += 1
                            total_raw_gzip_bytes += len(row["raw_gzip"])
                        if row["raw_uncompressed_bytes"] is not None:
                            total_uncompressed_bytes += row["raw_uncompressed_bytes"]
                per_source_counts[source_name] = source_count
        tmp_parquet.replace(final_parquet)
    except Exception:
        if tmp_parquet.exists():
            tmp_parquet.unlink()
        raise

    # Đối soát ngược lại ngay metadata của file Parquet vừa ghi
    parquet_row_count = pq.ParquetFile(final_parquet).metadata.num_rows
    if parquet_row_count != sqlite_row_count:
        raise RuntimeError(
            f"Lệch số dòng đối soát! SQLite={sqlite_row_count}, Parquet={parquet_row_count}"
        )

    manifest = {
        "schema_version": BRONZE_SCHEMA_VERSION,
        "crawl_date": crawl_date,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "compression": compression,
        "batch_size": batch_size,
        "sqlite_file_count": len(sqlite_files),
        "sqlite_row_count": sqlite_row_count,
        "parquet_row_count": parquet_row_count,
        "rows_with_body": rows_with_body,
        "rows_without_body": sqlite_row_count - rows_with_body,
        "total_sqlite_bytes": total_sqlite_bytes,
        "parquet_bytes": final_parquet.stat().st_size,
        "total_raw_gzip_bytes": total_raw_gzip_bytes,
        "total_uncompressed_bytes": total_uncompressed_bytes,
        "per_source_counts": per_source_counts,
        "output_parquet": str(final_parquet),
    }

    manifest_path = partition_dir / "_manifest.json"
    manifest_tmp = partition_dir / "._manifest.json.tmp"
    manifest_tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest_tmp.replace(manifest_path)
    return manifest
