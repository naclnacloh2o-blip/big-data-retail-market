#!/usr/bin/env python3
"""Export Hoàng Hà store-level stock that is explicitly bound to a SKU."""
from __future__ import annotations

import argparse
from contextlib import closing
import csv
import gzip
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urljoin


FIELDS = (
    "source", "product_url", "observed_at_utc", "request_id", "run_id",
    "page_product_name_raw", "page_source_product_id_raw", "variant_sku", "store_name",
    "store_address", "store_city", "store_ward", "stock_status", "row_hidden", "phone",
    "store_detail_url", "latitude", "longitude", "section_title",
    "sku_evidence", "stock_evidence", "raw_sha256", "raw_reference",
)

VOID_ELEMENTS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class StoreStockParser(HTMLParser):
    """Read only rows inside Hoàng Hà's explicit store-stock container."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[tuple[str, bool, bool, bool]] = []
        self.stock_section_depth = 0
        self.store_list_depth = 0
        self.row: dict[str, object] | None = None
        self.row_depth = 0
        self.paragraph_depth = 0
        self.heading_depth = 0
        self.section_title_parts: list[str] = []
        self.rows: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value or "" for key, value in attrs}
        # HTMLParser does not emit end tags for HTML void elements, including
        # the non-XHTML `<input>`/`<br>` forms used by real storefront pages.
        if tag in VOID_ELEMENTS:
            return
        starts_section = "data-store-stock" in values
        starts_list = self.stock_section_depth > 0 and "data-store-list" in values
        starts_row = self.store_list_depth > 0 and "data-store-row" in values
        self.stack.append((tag, starts_section, starts_list, starts_row))
        if starts_section:
            self.stock_section_depth += 1
        if starts_list:
            self.store_list_depth += 1
        if starts_row:
            self.row_depth = len(self.stack)
            self.row = {
                "store_name": values.get("data-store-name", ""),
                "store_city": values.get("data-store-city", ""),
                "store_ward": values.get("data-store-ward", ""),
                "row_hidden": "hidden" in values,
                "sku_evidence": values.get("data-sku-available", ""),
                "latitude": values.get("data-lat", ""),
                "longitude": values.get("data-lng", ""),
                "address_parts": [], "text_parts": [], "phone": "",
                "store_detail_url": "",
            }
        if self.row is not None:
            if tag == "p" and not self.paragraph_depth:
                self.paragraph_depth = len(self.stack)
            if tag == "a":
                href = values.get("href", "")
                if "zalo.me/" in href:
                    self.row["phone"] = href.rstrip("/").rsplit("/", 1)[-1]
                elif values.get("aria-label", "").startswith("Xem chi tiết cửa hàng"):
                    self.row["store_detail_url"] = href
        if self.stock_section_depth and tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.heading_depth = len(self.stack)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if self.row is not None:
            text_parts = self.row["text_parts"]
            assert isinstance(text_parts, list)
            text_parts.append(data)
            if self.paragraph_depth:
                address_parts = self.row["address_parts"]
                assert isinstance(address_parts, list)
                address_parts.append(data)
        if self.heading_depth:
            self.section_title_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if not self.stack:
            return
        open_tag, ends_section, ends_list, ends_row = self.stack.pop()
        if open_tag != tag:
            return
        closed_depth = len(self.stack) + 1
        if self.paragraph_depth == closed_depth:
            self.paragraph_depth = 0
        if self.heading_depth == closed_depth:
            self.heading_depth = 0
        if ends_row and self.row is not None and self.row_depth == closed_depth:
            self._finish_row()
        if ends_list:
            self.store_list_depth -= 1
        if ends_section:
            self.stock_section_depth -= 1
            self.section_title_parts = []

    def _finish_row(self) -> None:
        assert self.row is not None
        skus = [sku.strip() for sku in str(self.row["sku_evidence"]).split(",") if sku.strip()]
        address = _normalise("".join(self.row["address_parts"]))
        row_text = _normalise(" ".join(self.row["text_parts"]))
        title = _normalise("".join(self.section_title_parts))
        # These bindings distinguish inventory from an unrelated store directory.
        if skus and address and "Đang sẵn hàng" in row_text:
            for sku in skus:
                self.rows.append({
                    "variant_sku": sku,
                    "store_name": _normalise(str(self.row["store_name"])),
                    "store_address": address,
                    "store_city": _normalise(str(self.row["store_city"])),
                    "store_ward": _normalise(str(self.row["store_ward"])),
                    "stock_status": "Đang sẵn hàng",
                    "row_hidden": str(self.row["row_hidden"]).lower(),
                    "phone": str(self.row["phone"]),
                    "store_detail_url": str(self.row["store_detail_url"]),
                    "latitude": str(self.row["latitude"]),
                    "longitude": str(self.row["longitude"]),
                    "section_title": title,
                    "sku_evidence": str(self.row["sku_evidence"]),
                    "stock_evidence": "Đang sẵn hàng",
                })
        self.row = None
        self.row_depth = 0
        self.paragraph_depth = 0


def parse_store_stock(html: str) -> list[dict[str, str]]:
    parser = StoreStockParser()
    parser.feed(html)
    parser.close()
    return parser.rows


def _product_metadata(connection: sqlite3.Connection) -> dict[str, dict[str, str]]:
    metadata: dict[str, dict[str, str]] = {}
    for request_id, payload_json in connection.execute("SELECT request_id, payload_json FROM products"):
        payload = json.loads(payload_json)
        current = metadata.setdefault(request_id, {})
        if not current:
            current.update(
                page_product_name_raw=str(payload.get("product_name_raw") or ""),
                page_source_product_id_raw=str(payload.get("source_product_id") or ""),
            )
    return metadata


def extract(database: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True)) as connection:
        products = _product_metadata(connection)
        requests = connection.execute(
            """SELECT request_id, run_id, source, product_url, observed_at_utc,
                      raw_gzip, raw_sha256
               FROM requests WHERE raw_gzip IS NOT NULL ORDER BY observed_at_utc, request_id"""
        )
        for request_id, run_id, source, product_url, observed_at, raw_gzip, raw_hash in requests:
            raw = gzip.decompress(raw_gzip)
            computed_hash = sha256(raw).hexdigest()
            if raw_hash and raw_hash != computed_hash:
                raise ValueError(f"SHA-256 không khớp cho request {request_id}")
            product = products.get(request_id, {})
            for stock in parse_store_stock(raw.decode("utf-8", errors="replace")):
                stock["store_detail_url"] = urljoin(product_url, stock["store_detail_url"])
                rows.append({
                    "source": source, "product_url": product_url,
                    "observed_at_utc": observed_at, "request_id": request_id,
                    "run_id": run_id,
                    "page_product_name_raw": product.get("page_product_name_raw", ""),
                    "page_source_product_id_raw": product.get("page_source_product_id_raw", ""),
                    **stock,
                    "raw_sha256": computed_hash,
                    "raw_reference": f"sqlite:requests/{request_id}/raw_gzip",
                })
    return rows


def export(database: Path, output: Path) -> int:
    rows = extract(database)
    if output.exists():
        raise ValueError(f"file đích đã tồn tại: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Xuất tồn kho theo cửa hàng Hoàng Hà từ HTML thô trong SQLite"
    )
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(f"Đã xuất {export(args.database, args.output)} dòng vào {args.output}")


if __name__ == "__main__":
    main()
