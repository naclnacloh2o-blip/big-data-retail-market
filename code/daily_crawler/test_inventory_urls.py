from __future__ import annotations

import gzip
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import collector
import generate_sources
import inventory_urls


class InventoryTests(unittest.TestCase):
    def test_deduplicates_exact_url_and_distinguishes_success(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            batch = data / "tiki" / "2026-11-03" / "batch"
            batch.mkdir(parents=True)
            url = "https://tiki.vn/phone-p1.html?spid=2"
            rows = [
                {"source": "tiki", "initial_url": url, "requested_at_utc": "2026-11-03T18:00:00Z",
                 "http_status": None, "raw_path": None, "raw_uncompressed_bytes": 0},
                {"source": "tiki", "initial_url": url, "requested_at_utc": "2026-11-03T18:01:00Z",
                 "http_status": 200, "raw_path": "raw/page.html.gz", "raw_uncompressed_bytes": 12},
            ]
            (batch / "requests.jsonl").write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
            result = inventory_urls.build_inventory(data)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["day"], "2026-11-04")
            self.assertTrue(result[0]["successful_html"])
            self.assertEqual(len(json.loads(result[0]["evidence"])), 2)
            self.assertEqual(inventory_urls.summarize(result)["tiki"]["unique_urls"], 1)

    def test_reads_post_migration_daily_database_and_keeps_query(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            database = data / "samsung_kr" / "2026-11-04" / "daily.sqlite3"
            connection = collector.open_database(database)
            url = "https://www.samsung.com/sec/smartphones/phone/buy/?modelCode=KR-1"
            payload = {"category": "smartphone", "raw_file": "sqlite:requests/r1/raw_gzip"}
            connection.execute(
                "INSERT INTO requests VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("r1", "run", "samsung_kr", url, "2026-11-04T01:00:00+00:00", 200,
                 gzip.compress(b"html"), "hash", json.dumps(payload)),
            )
            connection.commit()
            connection.close()
            result = inventory_urls.build_inventory(data)
            self.assertEqual(result[0]["url"], url)
            self.assertTrue(result[0]["successful_html"])

    def test_apple_buy_pages_are_products_but_shop_index_is_not(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            database = data / "apple_us" / "2026-11-04" / "daily.sqlite3"
            connection = collector.open_database(database)
            payload = {"category": "smartphone", "raw_file": "sqlite:requests/r1/raw_gzip"}
            rows = [
                ("r1", "https://www.apple.com/shop/buy-iphone/iphone-17"),
                ("r2", "https://www.apple.com/shop/buy-iphone"),
            ]
            for request_id, url in rows:
                connection.execute(
                    "INSERT INTO requests VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (request_id, "run", "apple_us", url, "2026-11-04T01:00:00+00:00", 200,
                     gzip.compress(b"html"), "hash", json.dumps(payload)),
                )
            connection.commit()
            connection.close()
            result = inventory_urls.build_inventory(data)
            self.assertEqual([row["url"] for row in result], [rows[0][1]])
            self.assertTrue(inventory_urls.accepted(
                "apple_kr", "https://www.apple.com/kr/shop/buy-iphone/iphone-17-pro"
            ))
            self.assertFalse(inventory_urls.accepted(
                "apple_kr", "https://www.apple.com/kr/shop/buy-iphone"
            ))

    def test_generate_sources_reads_successful_apple_daily_database(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            database = data / "apple_kr" / "2026-11-04" / "daily.sqlite3"
            connection = collector.open_database(database)
            product = "https://www.apple.com/kr/shop/buy-iphone/iphone-17"
            for request_id, url, status, raw in (
                ("product", product, 200, gzip.compress(b"html")),
                ("index", "https://www.apple.com/kr/shop/buy-iphone", 200, gzip.compress(b"html")),
                ("failed", "https://www.apple.com/kr/shop/buy-iphone/iphone-16", 403, None),
            ):
                connection.execute(
                    "INSERT INTO requests VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (request_id, "run", "apple_kr", url, "2026-11-04T01:00:00+00:00", status,
                     raw, None, "{}"),
                )
            connection.commit()
            connection.close()
            with patch.object(generate_sources, "DATA", data):
                generated = generate_sources.build()
            self.assertEqual(generated["sources"]["apple_kr"]["urls"], [
                {"url": product, "category": "smartphone"}
            ])

    def test_reads_legacy_fields_and_writes_per_local_day(self):
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder)
            batch = data / "historical_shared" / "20261103T200000000000Z"
            batch.mkdir(parents=True)
            url = "https://cellphones.com.vn/dien-thoai-test.html"
            row = {"source": "cellphones", "url": url, "requested_at": "2026-11-03T20:00:00Z",
                   "http_status": 200, "raw_file": "data/run/cellphones/page.html.gz",
                   "raw_bytes": 100, "stored_bytes": 50}
            (batch / "requests.jsonl").write_text(json.dumps(row), encoding="utf-8")
            result = inventory_urls.build_inventory(data)
            self.assertEqual(result[0]["day"], "2026-11-04")
            self.assertTrue(result[0]["successful_html"])
            self.assertEqual(json.loads(result[0]["raw_references"]), [row["raw_file"]])
            written = inventory_urls.write_per_day(result, data)
            self.assertEqual(written, [data / "cellphones" / "2026-11-04" / "urls.csv"])
            self.assertIn(url, written[0].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
