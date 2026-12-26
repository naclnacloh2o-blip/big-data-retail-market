"""Đọc tầng Bronze Parquet -> bóc HTML theo nhánh chọn (p0 / p1 / p2) -> ghi Silver Parquet."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import time

import pyarrow as pa
import pyarrow.parquet as pq

from retail_lakehouse.contracts.silver_schema import (
    SILVER_SCHEMA,
    SILVER_SCHEMA_VERSION,
)
from retail_lakehouse.silver.parser_htmlparser import parse_request_htmlparser
from retail_lakehouse.silver.parser_lxml import parse_request_lxml


def get_parser_fn(mode: str):
    if mode == "p0":
        return parse_request_htmlparser
    if mode == "p1":
        return lambda row: parse_request_lxml(row, enable_dom_rules=False)
    if mode == "p2":
        return lambda row: parse_request_lxml(row, enable_dom_rules=True)
    raise ValueError(f"Chế độ parser không hợp lệ: {mode} (chỉ nhận p0, p1, p2)")


def parse_bronze_day_to_silver(
    bronze_parquet: Path,
    crawl_date: str,
    output_root: Path,
    *,
    mode: str = "p2",
    sources: list[str] | None = None,
    category: str | None = "smartphone",
) -> dict:
    """Đọc file Bronze Parquet 1 ngày, bóc tách HTML và ghi ra Silver Parquet theo chuẩn Hive."""
    parser_fn = get_parser_fn(mode)
    pf = pq.ParquetFile(bronze_parquet.resolve())

    partition_dir = output_root.resolve() / f"crawl_date={crawl_date}"
    partition_dir.mkdir(parents=True, exist_ok=True)
    final_parquet = partition_dir / "part-000.parquet"
    tmp_parquet = partition_dir / ".part-000.parquet.tmp"

    allowed_sources = set(sources) if sources else None
    input_requests = 0
    output_rows = 0
    availability_counts: Counter[str] = Counter()
    issue_counts: Counter[str] = Counter()
    per_page_ms: list[float] = []

    started_ns = time.perf_counter_ns()
    try:
        with pq.ParquetWriter(tmp_parquet, SILVER_SCHEMA, compression="snappy") as writer:
            # Đọc từng lô nhỏ từ Parquet thay vì kéo cả file vào RAM
            for record_batch in pf.iter_batches(batch_size=100):
                silver_batch: list[dict] = []
                for row in record_batch.to_pylist():
                    if allowed_sources and row["source"] not in allowed_sources:
                        continue
                    if category and row.get("category") != category:
                        continue
                    input_requests += 1
                    t0 = time.perf_counter_ns()
                    parsed_rows = parser_fn(row)
                    per_page_ms.append((time.perf_counter_ns() - t0) / 1_000_000)

                    for obs in parsed_rows:
                        availability_counts[obs["availability"]] += 1
                        if obs["quality_issue"]:
                            issue_counts[obs["quality_issue"]] += 1
                        silver_batch.append(obs)

                if silver_batch:
                    writer.write_table(pa.Table.from_pylist(silver_batch, schema=SILVER_SCHEMA))
                    output_rows += len(silver_batch)
        tmp_parquet.replace(final_parquet)
    except Exception:
        if tmp_parquet.exists():
            tmp_parquet.unlink()
        raise

    wall_seconds = (time.perf_counter_ns() - started_ns) / 1_000_000_000
    per_page_ms.sort()
    p50_ms = per_page_ms[len(per_page_ms) // 2] if per_page_ms else 0.0
    p95_ms = per_page_ms[int(len(per_page_ms) * 0.95)] if per_page_ms else 0.0

    manifest = {
        "schema_version": SILVER_SCHEMA_VERSION,
        "crawl_date": crawl_date,
        "mode": mode,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "input_requests": input_requests,
        "output_rows": output_rows,
        "wall_seconds": round(wall_seconds, 4),
        "pages_per_second": round(input_requests / wall_seconds, 2) if wall_seconds > 0 else 0.0,
        "p50_ms": round(p50_ms, 3),
        "p95_ms": round(p95_ms, 3),
        "availability_counts": dict(sorted(availability_counts.items())),
        "issue_counts": dict(sorted(issue_counts.items())),
        "output_parquet": str(final_parquet),
    }

    manifest_path = partition_dir / "_manifest.json"
    manifest_tmp = partition_dir / "._manifest.json.tmp"
    manifest_tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest_tmp.replace(manifest_path)
    return manifest
