from __future__ import annotations

import csv
import gzip
import hashlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

import export_store_stock


BOUND_STOCK_HTML = """<!doctype html>
<section aria-labelledby="store-stock-title-1" data-store-stock>
  <h2 id="store-stock-title-1">Địa chỉ còn hàng</h2>
  <input data-store-search>
  <div data-store-list>
    <div data-store-row data-store-name="272 Đại Lộ Bình Dương"
         data-store-city="Hồ Chí Minh" data-store-ward="Phường Phú Lợi"
         data-sku-available="MG6M4ZP,MG6K4ZP" data-lat="10.9" data-lng="106.6">
      <img src="pin.svg"><p>272 Đại Lộ Bình Dương,<br> Phường Phú Lợi, Hồ Chí Minh</p>
      <a href="https://zalo.me/0908572255">0908572255</a>
      <a href="/store/272" aria-label="Xem chi tiết cửa hàng 272">Xem chi tiết</a>
      <span>Đang sẵn hàng</span>
    </div>
    <div data-store-row data-store-name="Unbound" data-sku-available="">
      <p>Không được xuất</p><span>Đang sẵn hàng</span>
    </div>
    <div hidden="hidden" data-store-row data-store-name="Hidden" data-sku-available="SKU-H">
      <p>Địa chỉ ẩn</p><span>Đang sẵn hàng</span>
    </div>
  </div>
</section>
<section><h2>Hệ thống cửa hàng</h2>
  <div data-store-list><div data-store-row data-sku-available="FAKE">
    <p>Danh sách chung</p><span>Đang sẵn hàng</span>
  </div></div>
</section>"""


class ExportStoreStockTests(unittest.TestCase):
    def database(self, folder: Path) -> Path:
        database = folder / "daily.sqlite3"
        raw = BOUND_STOCK_HTML.encode()
        with sqlite3.connect(database) as connection:
            connection.execute("""CREATE TABLE requests (
                request_id TEXT, run_id TEXT, source TEXT, product_url TEXT,
                observed_at_utc TEXT, raw_gzip BLOB, raw_sha256 TEXT)""")
            connection.execute("CREATE TABLE products (request_id TEXT, payload_json TEXT)")
            connection.execute(
                "INSERT INTO requests VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    "request-1", "run-1", "hoangha", "https://hoanghamobile.com/iphone-17",
                    "2026-11-04T00:00:00+00:00", gzip.compress(raw), hashlib.sha256(raw).hexdigest(),
                ),
            )
            connection.execute(
                "INSERT INTO products VALUES (?, ?)",
                ("request-1", json.dumps({"product_name_raw": "iPhone 17 256GB", "source_product_id": "MG6M4ZP"})),
            )
        return database

    def test_only_exports_sku_bound_rows_from_stock_section(self):
        rows = export_store_stock.parse_store_stock(BOUND_STOCK_HTML)
        self.assertEqual([row["variant_sku"] for row in rows], ["MG6M4ZP", "MG6K4ZP", "SKU-H"])
        self.assertEqual([row["row_hidden"] for row in rows], ["false", "false", "true"])
        self.assertTrue(all(row["stock_evidence"] == "Đang sẵn hàng" for row in rows))

    def test_exports_request_product_variant_address_and_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / "store_stock.csv"
            self.assertEqual(export_store_stock.export(self.database(root), output), 3)
            with output.open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["page_product_name_raw"], "iPhone 17 256GB")
            self.assertEqual(rows[0]["page_source_product_id_raw"], "MG6M4ZP")
            self.assertEqual(rows[0]["store_address"], "272 Đại Lộ Bình Dương, Phường Phú Lợi, Hồ Chí Minh")
            self.assertEqual(rows[0]["store_detail_url"], "https://hoanghamobile.com/store/272")
            self.assertEqual(rows[0]["raw_reference"], "sqlite:requests/request-1/raw_gzip")


if __name__ == "__main__":
    unittest.main()
