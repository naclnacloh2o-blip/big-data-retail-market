"""Hợp đồng schema cho tầng Silver (các dòng quan sát giá & trạng thái đã bóc từ HTML).

Lưu ý chuẩn Hive/Spark:
- Cột phân vùng `crawl_date` nằm ở tên thư mục `crawl_date=YYYY-MM-DD/`, không lặp trong file Parquet.
- Cột `price_amount` dùng kiểu `decimal128(20, 2)` (tương ứng `decimal.Decimal` trong Python)
  để tránh sai số làm tròn của số thực nhị phân `float`.
"""
from __future__ import annotations

import pyarrow as pa

SILVER_SCHEMA_VERSION = "silver_observations_v1"

SILVER_SCHEMA = pa.schema(
    [
        pa.field("observation_id", pa.string(), nullable=False),
        pa.field("request_id", pa.string(), nullable=False),
        pa.field("source", pa.string(), nullable=False),
        pa.field("market", pa.string(), nullable=True),
        pa.field("observed_at_utc", pa.string(), nullable=False),
        pa.field("product_url", pa.string(), nullable=False),
        pa.field("raw_sha256", pa.string(), nullable=True),
        pa.field("parser_name", pa.string(), nullable=False),
        pa.field("parser_version", pa.string(), nullable=False),
        pa.field("product_name_raw", pa.string(), nullable=True),
        pa.field("brand_raw", pa.string(), nullable=True),
        pa.field("sku_raw", pa.string(), nullable=True),
        pa.field("storage_gb", pa.int32(), nullable=True),
        pa.field("ram_gb", pa.int32(), nullable=True),
        pa.field("color_raw", pa.string(), nullable=True),
        pa.field("price_raw", pa.string(), nullable=True),
        pa.field("price_amount", pa.decimal128(20, 2), nullable=True),
        pa.field("currency", pa.string(), nullable=True),
        pa.field("price_kind", pa.string(), nullable=False),
        pa.field("availability", pa.string(), nullable=False),
        pa.field("seller_raw", pa.string(), nullable=True),
        pa.field("image_url", pa.string(), nullable=True),
        pa.field("evidence_locator", pa.string(), nullable=True),
        pa.field("quality_issue", pa.string(), nullable=True),
    ]
)
