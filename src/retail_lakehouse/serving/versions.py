"""Local publication of immutable, externally supplied Gold bundles."""

import argparse
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

import duckdb

REPO = Path(__file__).resolve().parents[3]
STORE = Path(os.getenv("SERVING_DIR", REPO / ".serving"))
TABLES = {
    "daily_price",
    "dashboard_prices",
    "dashboard_ranges",
    "gold_price_stats",
    "observation_bindings",
    "image_cache",
    "product_image",
    "review_queue",
}
DEFAULT_VERSION = "full48_20261229T151805Z"


def digest(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inside(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Tệp nằm ngoài bản công bố hoặc không tồn tại")
    return path


def atomic_write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w") as f:
        json.dump(obj, f)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def publish(root, version=DEFAULT_VERSION, store=STORE):
    root = Path(root).resolve()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,103}", version):
        raise ValueError("Mã phiên bản không hợp lệ")
    folder = root / "runs/gold_local" / version
    manifest = inside(root, folder / "manifest.json")
    info = json.loads(manifest.read_text())
    if info["status"] != "LOCAL_PREVIEW" or set(info["rows"]) != TABLES:
        raise ValueError("Không đúng hợp đồng LOCAL_PREVIEW")
    db = inside(root, folder / "dashboard.duckdb")
    if "dashboard.duckdb" not in info["files"]:
        raise ValueError("Thiếu mã kiểm tra DuckDB")
    for name, checksum in info["files"].items():
        if digest(inside(folder, name)) != checksum:
            raise ValueError(f"Sai SHA-256: {name}")
    with duckdb.connect(str(db), read_only=True) as conn:
        if {x[0] for x in conn.execute("SHOW TABLES").fetchall()} != TABLES:
            raise ValueError("Sai danh sách bảng")
        for table in TABLES:
            if (
                conn.execute("SELECT count(*) FROM query_table(?)", [table]).fetchone()[
                    0
                ]
                != info["rows"][table]
            ):
                raise ValueError(table)
        for sql in [
            "select 1 from daily_price group by offer_id,business_date having count(*)>1",
            "select 1 from gold_price_stats group by offer_id,business_date,currency,window_days having count(*)>1",
            "select 1 from observation_bindings group by observation_id having count(*)>1",
            *[
                check
                for table in ("dashboard_prices", "dashboard_ranges")
                for check in (
                    f"select 1 from {table} group by offer_id,business_date having count(*)>1",
                    f"select 1 from {table} where not is_imputed group by observation_id having count(*)>1",
                    f"select 1 from {table} where is_imputed is distinct from (observation_id is null)",
                    f"""select 1 from {table} p join daily_price d using(offer_id,business_date)
                        where p.is_imputed""",
                )
            ],
            """select 1 from dashboard_prices where is_imputed and
                (label is distinct from 'IMPUTED' or raw_sha256 is not null or preview_rank is not null
                or delta_pct is not null or valid_price<=0)""",
            "select 1 from image_cache group by image_url having count(*)>1",
            "select 1 from daily_price group by offer_id having count(distinct currency)>1 or count(distinct network)>1",
            """select 1 from daily_price where variant_candidate_id is not null
               group by variant_candidate_id having count(distinct market)>1 or count(distinct currency)>1
               or count(distinct network)>1 or count(distinct ram)>1 or count(distinct storage)>1
               or count(distinct color)>1""",
            "select 1 from daily_price where comparison_eligible or price_rank is not null",
            "select 1 from daily_price anti join observation_bindings using(observation_id)",
            """select 1 from daily_price where valid_price is not null and
                (availability != 'IN_STOCK' or valid_price<=0 or currency is null or
                (market,currency) not in (('VN','VND'),('KR','KRW'),('US','USD')))""",
            """select 1 from dashboard_prices p left join daily_price d using(observation_id)
               where (not p.is_imputed and (p.valid_price is distinct from d.valid_price or d.offer_id is null))
                 or (p.valid_price is not null and p.local_path is null)""",
            """select 1 from dashboard_prices p anti join image_cache i
               on i.image_url=p.image_src and i.status='OK' where p.valid_price is not null""",
        ]:
            if conn.execute(sql).fetchone():
                raise ValueError("Vi phạm khóa hoặc điều kiện giá")
        images = {}
        for name, sha in conn.execute(
            "select local_path,sha256 from image_cache where status='OK'"
        ).fetchall():
            path = inside(root, name)
            if (
                not path.is_relative_to(root / "runs/gold_images/files")
                or digest(path) != sha
            ):
                raise ValueError(f"Ảnh không hợp lệ: {name}")
            images[sha] = name
    # The version key includes the DB hash. Never replace an old version's data files.
    key = version + "-" + info["files"]["dashboard.duckdb"][:16]
    marker = store / "versions" / key / "_VALIDATED"
    atomic_write(
        marker,
        {
            "root": str(root),
            "db": str(db),
            "images": images,
            "manifest_sha256": digest(manifest),
            "silver": info["silver_version"],
        },
    )
    atomic_write(store / "current_version.json", {"data_version": key})
    return key


def pin(version=None, store=STORE):
    key = (
        version
        or json.loads((store / "current_version.json").read_text())["data_version"]
    )
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", key):
        raise ValueError("Mã phiên bản không hợp lệ")
    return key, json.loads((store / "versions" / key / "_VALIDATED").read_text())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root")
    parser.add_argument("--version", default=DEFAULT_VERSION)
    args = parser.parse_args()
    print("Gold:", publish(args.root, args.version))
