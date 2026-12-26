"""Hợp đồng schema (tên cột + kiểu dữ liệu) cho tầng Bronze.

Thư viện dùng:
- pyarrow (pa.schema, pa.field): khóa cứng kiểu dữ liệu từng cột khi ghi file Parquet,
  tránh trường hợp cột bị đoán sai kiểu khi gặp giá trị NULL.
"""
from __future__ import annotations

import pyarrow as pa

BRONZE_SCHEMA_VERSION = "bronze_requests_v1"

# Lưu ý chuẩn Hive/Spark partitionBy("crawl_date"):
# Cột phân vùng `crawl_date` nằm ở tên thư mục `crawl_date=YYYY-MM-DD/`, KHÔNG lặp lại bên trong
# file Parquet để Spark / PyArrow / DuckDB tự động nhận cột phân vùng (Partition Pruning) mà không xung đột kiểu.
BRONZE_SCHEMA = pa.schema(
    [
        pa.field("request_id", pa.string(), nullable=False),
        pa.field("run_id", pa.string(), nullable=False),
        pa.field("source", pa.string(), nullable=False),
        pa.field("market", pa.string(), nullable=True),
        pa.field("category", pa.string(), nullable=True),
        pa.field("product_url", pa.string(), nullable=False),
        pa.field("observed_at_utc", pa.string(), nullable=False),
        pa.field("http_status", pa.int32(), nullable=True),
        pa.field("raw_gzip", pa.binary(), nullable=True),
        pa.field("raw_sha256", pa.string(), nullable=True),
        pa.field("raw_uncompressed_bytes", pa.int64(), nullable=True),
        pa.field("source_sqlite_relpath", pa.string(), nullable=False),
    ]
)
