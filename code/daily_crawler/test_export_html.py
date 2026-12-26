from __future__ import annotations

import csv
import gzip
import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

import export_html


class ExportHtmlTests(unittest.TestCase):
    def database(self, folder: Path, *, stored_hash: str | None = None) -> tuple[Path, bytes]:
        database = folder / "daily.sqlite3"
        raw = b"<!doctype html><title>Product</title>"
        with sqlite3.connect(database) as connection:
            connection.execute("""CREATE TABLE requests (
                request_id TEXT, product_url TEXT, http_status INTEGER,
                observed_at_utc TEXT, raw_sha256 TEXT, raw_gzip BLOB)""")
            connection.execute(
                "INSERT INTO requests VALUES(?, ?, ?, ?, ?, ?)",
                ("request-1", "https://example.test/product", 200, "2026-11-04T00:00:00+00:00",
                 stored_hash or hashlib.sha256(raw).hexdigest(), gzip.compress(raw)),
            )
        return database, raw

    def test_exports_html_and_url_manifest_without_overwriting(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            database, raw = self.database(root)
            output = root / "html"
            self.assertEqual(export_html.export(database, output), 1)
            self.assertEqual((output / "request-1.html").read_bytes(), raw)
            with (output / export_html.MANIFEST).open(encoding="utf-8-sig", newline="") as handle:
                row = next(csv.DictReader(handle))
            self.assertEqual(row["product_url"], "https://example.test/product")
            self.assertEqual(row["raw_sha256"], row["computed_sha256"])
            with self.assertRaisesRegex(ValueError, "đang rỗng"):
                export_html.export(database, output)

    def test_rejects_hash_mismatch_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            database, _ = self.database(root, stored_hash="0" * 64)
            output = root / "html"
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                export_html.export(database, output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
