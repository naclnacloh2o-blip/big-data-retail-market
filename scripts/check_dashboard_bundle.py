"""Read-only acceptance checks for the December Full48 dashboard handoff."""
import argparse
import hashlib
import json
from pathlib import Path

import duckdb

VERSION = "full48_20261229T151805Z"
DB_HASH = "2696de8e66e585b43df5a3048bcccab556237b3fdbe5904bca2602b47626fc27"


def checked_file(base, name, digest):
    file = (base / name).resolve()
    if not file.is_relative_to(base) or not file.is_file():
        raise ValueError(f"Missing or invalid path: {name}")
    if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {name}")
    return file


def verify(root):
    root = root.resolve()
    gold = root / "runs" / "gold_local" / VERSION
    manifest = json.loads((gold / "manifest.json").read_text())
    db = checked_file(root, gold / "dashboard.duckdb", DB_HASH)
    for name, digest in manifest["files"].items():
        checked_file(gold, name, digest)
    with duckdb.connect(str(db), read_only=True) as conn:
        tables = dict(conn.execute("SELECT table_name, count(*) FROM information_schema.tables "
                                   "WHERE table_schema='main' GROUP BY table_name").fetchall())
        if set(tables) != set(manifest["rows"]):
            raise ValueError("Unexpected table list")
        for table, count in manifest["rows"].items():
            if conn.execute("SELECT count(*) FROM query_table(?)", [table]).fetchone()[0] != count:
                raise ValueError(table)
        photos = conn.execute("SELECT local_path,sha256 FROM image_cache WHERE status='OK'").fetchall()
        for path, digest in photos:
            checked_file(root, path, digest)
        checks = [
            ("VN cards", "SELECT count(*) FROM products_on('2026-12-22','VN')", 114),
            ("VN 11-26 imputed cards", "SELECT count(*) FROM products_on('2026-11-26','VN') WHERE is_imputed", 137),
            ("Observed valid prices", "SELECT count(valid_price) FILTER (NOT is_imputed) FROM dashboard_prices", 11289),
            ("Total valid prices", "SELECT count(valid_price) FROM dashboard_prices", 13275),
            ("Anomaly signals", "SELECT count(*) FROM dashboard_prices WHERE label='ANOMALY_DROP'", 39),
            ("Missing images", "SELECT count(*) FROM dashboard_prices WHERE valid_price IS NOT NULL "
                               "AND local_path IS NULL", 0),
            ("Calendar gap imputed", "SELECT count(*) FROM price_history((SELECT offer_id FROM daily_price "
                                     "WHERE source_key='sku:SM-S741ULGAXAA' LIMIT 1),'2026-11-17','2026-11-19') "
                                     "WHERE day='2026-11-18' AND valid_price=524.99 AND is_imputed "
                                     "AND observation_id IS NULL", 1),
        ]
        for label, sql, expected in checks:
            actual = conn.execute(sql).fetchone()[0]
            if actual != expected:
                raise ValueError(f"{label}: expected {expected}, got {actual}")
            print(label, actual)
        if len(photos) != 477:
            raise ValueError("Unexpected image count")
        print("OK", len(tables), "tables,", len(photos), "images,", db)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle_root", type=Path, help="Directory containing runs/")
    verify(parser.parse_args().bundle_root)
