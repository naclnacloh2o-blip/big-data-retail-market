from __future__ import annotations

import gzip
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import collector
import export_csv
from collector import parse_page


def product_html() -> bytes:
    value = {"@type": "Product", "name": "Test Laptop", "sku": "SKU-1", "offers": {"@type": "Offer", "price": 1000, "priceCurrency": "USD"}}
    return b'<script type="application/ld+json">' + json.dumps(value).encode() + b"</script>"


def args(database: Path, *, run_id: str = "run-a", key: str = "shop|url|day") -> SimpleNamespace:
    return SimpleNamespace(output=str(database), source="shop", market="VN", category="laptop", url="https://example.invalid/product", fixture=None, slot="2026-11-03", idempotency_key=key, run_id=run_id, max_attempts=1, timeout=1, user_agent="test", min_interval=0, max_redirects=0)


class CollectorTests(unittest.TestCase):
    def test_product_group_variants_are_parsed(self):
        group = {"@type": "ProductGroup", "hasVariant": [{"@type": "Product", "sku": "KR-1",
                  "offers": {"@type": "Offer", "price": "100", "priceCurrency": "KRW"}}]}
        raw = ('<script type="application/ld+json">' + json.dumps(group) + '</script>').encode()
        products, observations, errors = collector.parse_jsonld(raw, {"request_id": "test"})
        self.assertEqual(products[0]["source_product_id"], "KR-1")
        self.assertEqual(observations[0]["currency"], "KRW")
        self.assertEqual(errors, [])

    def test_jsonld_preserves_html_entities_inside_json_strings(self):
        common = {"request_id": "test"}
        product = {"@type": "Product", "sku": "phone", "name": "Phone 6&quot;", "offers": {
            "@type": "Offer", "price": "100"}}
        raw = ('<script type="application/ld+json">' + json.dumps(product) + '</script>').encode()
        products, observations, errors = collector.parse_jsonld(raw, common)
        self.assertEqual(products[0]["source_product_id"], "phone")
        self.assertEqual(observations[0]["price_raw"], "100")
        self.assertEqual(errors, [])

    def test_one_database_contains_raw_requests_products_and_observations(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "2026-11-03.sqlite3"
            with patch("collector.request_once", return_value=(200, product_html(), {"Content-Type": "text/html"}, None)):
                result = collector.collect(args(database))
            self.assertEqual(result["observation_count"], 1)
            self.assertEqual([p.name for p in Path(folder).iterdir()], [database.name])
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(connection.execute("SELECT count(*) FROM requests").fetchone()[0], 1)
                self.assertEqual(connection.execute("SELECT count(*) FROM products").fetchone()[0], 1)
                self.assertEqual(connection.execute("SELECT count(*) FROM observations").fetchone()[0], 1)
                raw = connection.execute("SELECT raw_gzip FROM requests").fetchone()[0]
                self.assertEqual(gzip.decompress(raw), product_html())

    def test_successful_url_day_is_idempotent(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "day.sqlite3"
            with patch("collector.request_once", return_value=(200, product_html(), {}, None)) as request:
                first = collector.collect(args(database))
                duplicate = collector.collect(args(database, run_id="run-b"))
            self.assertEqual(first["event"], "request_complete")
            self.assertEqual(duplicate["event"], "duplicate_skipped")
            self.assertEqual(request.call_count, 1)
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(connection.execute("SELECT count(*) FROM requests").fetchone()[0], 1)
                self.assertEqual(connection.execute("SELECT count(*) FROM duplicate_events").fetchone()[0], 1)

    def test_failure_is_saved_but_releases_idempotency_for_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "day.sqlite3"
            with patch("collector.request_once", return_value=(403, b"denied", {}, "HTTP 403")):
                first = collector.collect(args(database))
                second = collector.collect(args(database, run_id="run-b"))
            self.assertFalse(first["idempotency_retained"])
            self.assertEqual(second["event"], "request_complete")
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(connection.execute("SELECT count(*) FROM requests").fetchone()[0], 2)
                self.assertEqual(connection.execute("SELECT count(*) FROM idempotency").fetchone()[0], 0)

    def test_redirect_transactions_keep_separate_compressed_raw(self):
        responses = [(302, b"redirect", {"Location": "/product"}, "HTTP 302"), (200, product_html(), {}, None)]
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "day.sqlite3"
            value = args(database); value.max_redirects = 1
            with patch("collector.request_once", side_effect=responses):
                result = collector.collect(value)
            self.assertEqual(result["transaction_count"], 2)
            with closing(sqlite3.connect(database)) as connection:
                raws = connection.execute("SELECT raw_gzip FROM requests ORDER BY rowid").fetchall()
            self.assertEqual([gzip.decompress(row[0]) for row in raws], [b"redirect", product_html()])

    def test_cross_host_redirect_is_not_followed(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "day.sqlite3"
            value = args(database); value.max_redirects = 5
            response = (302, b"redirect", {"Location": "https://other.invalid/product"}, "HTTP 302")
            with patch("collector.request_once", return_value=response):
                result = collector.collect(value)
            self.assertEqual(result["error"], "cross_host_redirect_blocked")

    def test_exception_releases_reservation_and_leaves_valid_database(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "day.sqlite3"
            with patch("collector.request_once", side_effect=RuntimeError("boom")):
                with self.assertRaises(RuntimeError): collector.collect(args(database))
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(connection.execute("SELECT count(*) FROM idempotency").fetchone()[0], 0)
                self.assertEqual(connection.execute("SELECT count(*) FROM requests").fetchone()[0], 0)

    def test_fresh_in_progress_reservation_blocks_concurrent_duplicate(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "day.sqlite3"; key_hash = collector.sha256_bytes(b"key")
            reserved, _ = collector.reserve_database_key(database, key_hash, "first")
            duplicate, existing = collector.reserve_database_key(database, key_hash, "second")
            self.assertTrue(reserved); self.assertFalse(duplicate); self.assertEqual(existing["state"], "in_progress")

    def test_jsonld_deduplicates_offer(self):
        product = {"@type": "Product", "name": "Phone", "sku": "P-1", "offers": [{"price": 10, "priceCurrency": "USD"}, {"price": 10, "priceCurrency": "USD"}]}
        raw = (f'<script type="application/ld+json">{json.dumps([product, product])}</script>').encode()
        products, observations, errors = parse_page(raw, {"request_id": "r", "source": "test"})
        self.assertEqual((len(products), len(observations), errors), (1, 1, []))

    def test_challenge_page_never_becomes_product_data(self):
        result = parse_page(b"<div class='g-recaptcha'>Verify you are human</div>", {"source": "retailer"})
        self.assertEqual(result, ([], [], ["suspected_challenge_page"]))

    def test_output_must_be_sqlite_file(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "sqlite3"): collector.collect(args(Path(folder) / "directory"))

    def test_csv_export_is_manual_and_reads_observations(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "day.sqlite3"
            output = Path(folder) / "prices.csv"
            with patch("collector.request_once", return_value=(200, product_html(), {}, None)):
                collector.collect(args(database))
            self.assertEqual(export_csv.export(database, "observations", output), 1)
            self.assertIn("observation_id", output.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
