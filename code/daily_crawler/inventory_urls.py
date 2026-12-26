#!/usr/bin/env python3
"""Inventory exact product URLs by source and Vietnam calendar day.

The command is read-only. It deduplicates full URL strings while retaining query
parameters and records every request-log or SQLite file that supports each row.
"""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from collections import defaultdict
from datetime import datetime
from itertools import chain
from pathlib import Path
from zoneinfo import ZoneInfo

from generate_sources import SOURCE_RULES, accepted


HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE.parents[1] / "data"
VIETNAM = ZoneInfo("Asia/Ho_Chi_Minh")


def vietnam_day(value: object, fallback: str | None = None) -> str | None:
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=VIETNAM)
            return parsed.astimezone(VIETNAM).date().isoformat()
        except ValueError:
            pass
    return fallback


def path_day(path: Path) -> str | None:
    for part in reversed(path.parts):
        candidate = part[:10]
        try:
            return datetime.strptime(candidate, "%Y-%m-%d").date().isoformat()
        except ValueError:
            pass
        candidate = part[:8]
        try:
            return datetime.strptime(candidate, "%Y%m%d").date().isoformat()
        except ValueError:
            pass
    return None


def request_url(row: dict) -> str | None:
    return row.get("product_url") or row.get("initial_url") or row.get("url") or row.get("requested_url")


def is_product_request(source: str, row: dict, url: str) -> bool:
    if source not in SOURCE_RULES or not accepted(source, url):
        return False
    if row.get("category") == "discovery" or row.get("category_normalized") == "discovery":
        return False
    normalized = url.rstrip("/")
    return normalized not in {
        "https://www.samsung.com/sec/smartphones/all-smartphones",
        "https://www.samsung.com/us/smartphones",
    }


def jsonl_requests(data: Path):
    paths = list((data / "historical_shared").glob("*/requests.jsonl"))
    for source in SOURCE_RULES:
        paths.extend((data / source).rglob("requests.jsonl"))
    for path in sorted(set(paths)):
        fallback_day = path_day(path)
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line_number, line in enumerate(handle, 1):
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(row, dict):
                    continue
                source = row.get("source")
                url = request_url(row)
                if not isinstance(source, str) or not isinstance(url, str) or not is_product_request(source, row, url):
                    continue
                raw_reference = row.get("raw_path") or row.get("raw_file") or ""
                raw_bytes = (row.get("raw_uncompressed_bytes") or row.get("raw_compressed_bytes")
                             or row.get("raw_bytes") or row.get("stored_bytes") or 0)
                success = (str(row.get("http_status")) == "200" and not row.get("error")
                           and not row.get("suspected_challenge") and bool(raw_reference) and int(raw_bytes) > 0)
                yield {
                    "source": source, "day": vietnam_day(
                        row.get("requested_at_utc") or row.get("observed_at_utc")
                        or row.get("requested_at") or row.get("observed_at"), fallback_day),
                    "url": url, "success": success,
                    "provenance": f"{path.relative_to(data)}:{line_number}",
                    "raw_reference": raw_reference,
                }


def sqlite_requests(data: Path):
    for path in sorted(data.glob("*/**/*.sqlite3")):
        source_hint = path.relative_to(data).parts[0]
        if source_hint not in SOURCE_RULES:
            continue
        try:
            connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            rows = connection.execute(
                "SELECT request_id, source, product_url, observed_at_utc, http_status, raw_gzip, payload_json FROM requests"
            )
            for request_id, source, url, observed_at, status, raw_gzip, payload_text in rows:
                try:
                    payload = json.loads(payload_text)
                except (TypeError, json.JSONDecodeError):
                    payload = {}
                source = source or source_hint
                if not isinstance(url, str) or not is_product_request(source, payload, url):
                    continue
                yield {
                    "source": source, "day": vietnam_day(observed_at, path_day(path)), "url": url,
                    "success": status == 200 and bool(raw_gzip),
                    "provenance": f"{path.relative_to(data)}#requests/{request_id}",
                    "raw_reference": payload.get("raw_file") or "",
                }
        except sqlite3.DatabaseError:
            continue
        finally:
            if "connection" in locals():
                connection.close()
                del connection


def build_inventory(data: Path) -> list[dict]:
    grouped: dict[tuple[str, str, str], dict] = {}
    for record in chain(jsonl_requests(data), sqlite_requests(data)):
        if not record["day"]:
            continue
        key = record["source"], record["day"], record["url"]
        item = grouped.setdefault(key, {
            "source": record["source"], "day": record["day"], "url": record["url"],
            "successful_html": False, "evidence": set(), "raw_references": set(),
        })
        item["successful_html"] |= record["success"]
        item["evidence"].add(record["provenance"])
        if record["raw_reference"]:
            item["raw_references"].add(record["raw_reference"])
    return [{**item, "evidence": json.dumps(sorted(item["evidence"]), ensure_ascii=False),
             "raw_references": json.dumps(sorted(item["raw_references"]), ensure_ascii=False)}
            for item in sorted(grouped.values(), key=lambda x: (x["source"], x["day"], x["url"]))]


def write_inventory(rows: list[dict], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("source", "day", "url", "successful_html", "evidence", "raw_references"))
        writer.writeheader()
        writer.writerows(rows)


def write_per_day(rows: list[dict], data: Path) -> list[Path]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        grouped[row["source"], row["day"]].append(row)
    written = []
    for (source, day), day_rows in sorted(grouped.items()):
        output = data / source / day / "urls.csv"
        write_inventory(day_rows, output)
        written.append(output)
    return written


def summarize(rows: list[dict]) -> dict[str, dict[str, int]]:
    urls: dict[str, set[str]] = defaultdict(set)
    successful: dict[str, set[str]] = defaultdict(set)
    source_day_rows: dict[str, int] = defaultdict(int)
    for row in rows:
        source = row["source"]
        urls[source].add(row["url"])
        source_day_rows[source] += 1
        if row["successful_html"]:
            successful[source].add(row["url"])
    return {source: {
        "unique_urls": len(urls[source]),
        "successful_html_urls": len(successful[source]),
        "source_day_url_rows": source_day_rows[source],
    } for source in sorted(urls)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Kiểm kê URL sản phẩm chính xác theo nguồn và ngày")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    outputs = parser.add_mutually_exclusive_group()
    outputs.add_argument("--output", type=Path, help="ghi một CSV tổng; nếu bỏ qua chỉ in thống kê")
    outputs.add_argument("--per-day", action="store_true", help="ghi data/<source>/<YYYY-MM-DD>/urls.csv")
    args = parser.parse_args()
    inventory = build_inventory(args.data.resolve())
    if args.output:
        write_inventory(inventory, args.output.resolve())
    elif args.per_day:
        write_per_day(inventory, args.data.resolve())
    print(json.dumps(summarize(inventory), ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
