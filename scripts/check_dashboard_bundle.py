"""Read-only acceptance checks for the December Full48 dashboard handoff."""
import argparse
import hashlib
import json
from pathlib import Path

import duckdb

VERSION = "full48_20261228T080609Z"
DB_HASH = "421cf4218a1670e85d9fd451a4da9e3de572e93aa26fa1df47d88c4a79cbf8de"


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
            ("Valid prices", "SELECT count(valid_price) FROM dashboard_prices", 11289),
            ("Anomaly signals", "SELECT count(*) FROM dashboard_prices WHERE label='ANOMALY_DROP'", 39),
            ("Missing images", "SELECT count(*) FROM dashboard_prices WHERE valid_price IS NOT NULL "
                               "AND local_path IS NULL", 0),
            ("Calendar gap", "SELECT count(*) FROM price_history((SELECT offer_id FROM daily_price "
                             "WHERE source_key='sku:SM-S741ULGAXAA' LIMIT 1),'2026-11-17','2026-11-19') "
                             "WHERE day='2026-11-18' AND valid_price IS NULL AND observation_id IS NULL", 1),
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
