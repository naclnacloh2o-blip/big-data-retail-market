#!/usr/bin/env python3
"""Build the daily URL catalog from previously successful local crawl evidence."""
from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
OUTPUT = Path(__file__).with_name("sources.json")

SOURCE_RULES = {
    "apple_us": {"market": "US", "host": "www.apple.com", "prefixes": ("/shop/buy-iphone/",)},
    "apple_kr": {"market": "KR", "host": "www.apple.com", "prefixes": ("/kr/shop/buy-iphone/",)},
    "cellphones": {"market": "VN", "host": "cellphones.com.vn", "prefixes": ("/dien-thoai", "/laptop", "/iphone", "/macbook")},
    "samsung_us": {"market": "US", "host": "www.samsung.com", "prefixes": ("/us/smartphones/",)},
    "samsung_kr": {"market": "KR", "host": "www.samsung.com", "prefixes": ("/sec/smartphones/",)},
    "fptshop": {"market": "VN", "host": "fptshop.com.vn", "prefixes": ("/dien-thoai/", "/may-tinh-xach-tay/")},
    "hoangha": {"market": "VN", "host": "hoanghamobile.com", "prefixes": ("/dien-thoai/", "/laptop/")},
    "tiki": {"market": "VN", "host": "tiki.vn", "prefixes": ("/",)},
}


def rows(path: Path):
    if path.suffix == ".jsonl":
        for line in path.open(encoding="utf-8", errors="replace"):
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict):
                yield value
    elif path.suffix == ".csv":
        with path.open(encoding="utf-8-sig", errors="replace", newline="") as handle:
            yield from csv.DictReader(handle)


def accepted(source: str, url: str) -> bool:
    rule = SOURCE_RULES[source]
    parsed = urlsplit(url)
    if parsed.scheme != "https" or (parsed.hostname or "").lower() != rule["host"]:
        return False
    if not any(parsed.path.startswith(prefix) for prefix in rule["prefixes"]):
        return False
    if source == "tiki":
        return "-p" in parsed.path and parsed.path.endswith(".html")
    return True


def category(source: str, url: str, row: dict) -> str:
    value = row.get("category") or row.get("category_normalized")
    if value in {"smartphone", "laptop"}:
        return value
    path = urlsplit(url).path.lower()
    if source == "fptshop":
        return "laptop" if path.startswith("/may-tinh-xach-tay/") else "smartphone"
    if source == "hoangha":
        return "laptop" if path.startswith("/laptop/") else "smartphone"
    if source == "cellphones":
        return "laptop" if "/laptop" in path or "/macbook" in path else "smartphone"
    return "smartphone" if "phone" in path or source.startswith(("apple_", "samsung_")) else "unknown"


def build() -> dict:
    found: dict[str, dict[str, str]] = {name: {} for name in SOURCE_RULES}

    for source in SOURCE_RULES:
        for path in (DATA / source).rglob("*.sqlite3"):
            try:
                connection = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)
                records = connection.execute(
                    "SELECT product_url FROM requests WHERE http_status=200 AND raw_gzip IS NOT NULL"
                )
                for (url,) in records:
                    if isinstance(url, str) and accepted(source, url):
                        found[source][url] = category(source, url, {})
            except sqlite3.DatabaseError:
                continue
            finally:
                if "connection" in locals():
                    connection.close()
                    del connection

    for path in (DATA / "historical_shared").glob("*/observations.jsonl"):
        for row in rows(path):
            source = row.get("source")
            url = row.get("product_url")
            if source in {"cellphones", "samsung_us", "samsung_kr"} and isinstance(url, str) and accepted(source, url):
                found[source][url] = category(source, url, row)

    for source in ("fptshop", "hoangha", "tiki"):
        for path in (DATA / source).rglob("*.jsonl"):
            if "requests" not in path.name and "observations" not in path.name:
                continue
            for row in rows(path):
                if row.get("http_status") not in (None, 200) and str(row.get("http_status")) != "200":
                    continue
                row_category = row.get("category") or row.get("category_normalized")
                if row_category not in (None, "smartphone", "laptop"):
                    continue
                url = row.get("product_url") or row.get("initial_url") or row.get("url") or row.get("requested_url")
                if isinstance(url, str) and accepted(source, url):
                    found[source][url] = category(source, url, row)
        for path in (DATA / source).rglob("*.csv"):
            if not any(term in path.name for term in ("request", "manifest", "observation")):
                continue
            for row in rows(path):
                status = row.get("http_status") or row.get("status")
                if status not in (None, "", "200", 200):
                    continue
                url = row.get("product_url") or row.get("initial_url") or row.get("url") or row.get("requested_url")
                if isinstance(url, str) and accepted(source, url):
                    found[source][url] = category(source, url, row)

    return {
        "schema_version": 1,
        "generated_from": "retail_market/data: previously successful local observations and request logs",
        "sources": {
            name: {
                "market": rule["market"],
                "host": rule["host"],
                "robots_url": f"https://{rule['host']}/robots.txt",
                "urls": [{"url": url, "category": urls[url]} for url in sorted(urls)],
            }
            for name, rule in SOURCE_RULES.items()
            for urls in (found[name],)
        },
    }


def main() -> None:
    value = build()
    OUTPUT.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: len(item["urls"]) for name, item in value["sources"].items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
