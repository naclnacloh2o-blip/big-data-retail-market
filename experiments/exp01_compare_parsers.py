#!/usr/bin/env python3
"""EXP-01 · So sánh công bằng HTMLParser (P0) vs lxml cùng luật (P1) vs lxml + XPath DOM (P2).

Thiết kế đo công bằng:
- Mỗi nhánh (p0 / p1 / p2) chạy trong 1 tiến trình Python độc lập (`subprocess`) để đo chính xác
  `Peak RSS` của hệ điều hành (`resource.getrusage`), bao gồm cả bộ nhớ C `libxml2` của `lxml`
  mà `tracemalloc` không thấy được, đồng thời không bị `tracemalloc` làm chậm giả `HTMLParser`.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import resource
import subprocess
import sys

import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from retail_lakehouse.silver.pipeline import parse_bronze_day_to_silver


def _peak_rss_mb() -> float:
    """Trả về Peak RSS của tiến trình (MB). Trên macOS ru_maxrss có đơn vị byte."""
    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    divisor = (1024 * 1024) if sys.platform == "darwin" else 1024
    return round(raw / divisor, 2)


def _logical_signature(parquet_path: Path) -> set[tuple]:
    """Rút chữ ký nghiệp vụ (bỏ parser_name/parser_version) để đối soát 2 nhánh."""
    rows = pq.ParquetFile(parquet_path).read().to_pylist()
    return {
        (
            r["request_id"],
            r["source"],
            r["product_name_raw"],
            str(r["price_amount"]),
            r["currency"],
            r["price_kind"],
            r["availability"],
            r["evidence_locator"],
        )
        for r in rows
    }


def _run_single_branch(args: argparse.Namespace) -> None:
    bronze_file = args.bronze_root / f"crawl_date={args.date}" / "part-000.parquet"
    manifest = parse_bronze_day_to_silver(
        bronze_parquet=bronze_file,
        crawl_date=args.date,
        output_root=args.output_root / args.single_mode,
        mode=args.single_mode,
        sources=args.sources,
        category="smartphone",
    )
    manifest["peak_rss_mb"] = _peak_rss_mb()
    print(json.dumps(manifest, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="So sánh P0 (HTMLParser) vs P1/P2 (lxml + XPath).")
    parser.add_argument("--date", default="2026-12-14", help="Ngày phân vùng Bronze (YYYY-MM-DD)")
    parser.add_argument(
        "--bronze-root",
        type=Path,
        default=PROJECT_ROOT / "runs" / "bronze_requests",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=PROJECT_ROOT / "runs" / "exp01_preview",
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        default=["cellphones", "fptshop", "hoangha"],
    )
    parser.add_argument("--single-mode", choices=["p0", "p1", "p2"], help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.single_mode:
        _run_single_branch(args)
        return

    bronze_file = args.bronze_root / f"crawl_date={args.date}" / "part-000.parquet"
    if not bronze_file.is_file():
        raise FileNotFoundError(f"Chưa có file Bronze: {bronze_file}")

    results: dict[str, dict] = {}
    for mode in ("p0", "p1", "p2"):
        cmd = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--date",
            args.date,
            "--bronze-root",
            str(args.bronze_root),
            "--output-root",
            str(args.output_root),
            "--sources",
            *args.sources,
            "--single-mode",
            mode,
        ]
        completed = subprocess.run(cmd, check=True, capture_output=True, text=True)
        results[mode] = json.loads(completed.stdout.strip())

    sig_p0 = _logical_signature(Path(results["p0"]["output_parquet"]))
    sig_p1 = _logical_signature(Path(results["p1"]["output_parquet"]))
    sig_p2 = _logical_signature(Path(results["p2"]["output_parquet"]))

    report = {
        "crawl_date": args.date,
        "sources": args.sources,
        "p0_vs_p1_diff_rows": len(sig_p0 ^ sig_p1),
        "p0_vs_p2_changed_rows": len(sig_p0 - sig_p2),
        "branches": {
            mode: {
                "input_requests": m["input_requests"],
                "output_rows": m["output_rows"],
                "wall_seconds": m["wall_seconds"],
                "pages_per_second": m["pages_per_second"],
                "p50_ms": m["p50_ms"],
                "p95_ms": m["p95_ms"],
                "peak_rss_mb": m["peak_rss_mb"],
                "availability_counts": m["availability_counts"],
                "issue_counts": m["issue_counts"],
            }
            for mode, m in results.items()
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
