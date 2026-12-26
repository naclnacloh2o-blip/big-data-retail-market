"""Kiểm thử tự động cho Bước 3 (Silver: so sánh HTMLParser P0 vs lxml+XPath P1/P2)."""
from __future__ import annotations

from decimal import Decimal
import gzip
import hashlib
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from retail_lakehouse.contracts.bronze_schema import BRONZE_SCHEMA
from retail_lakehouse.contracts.silver_schema import SILVER_SCHEMA
from retail_lakehouse.silver.parser_htmlparser import parse_request_htmlparser
from retail_lakehouse.silver.parser_lxml import parse_request_lxml
from retail_lakehouse.silver.pipeline import parse_bronze_day_to_silver


def _make_bronze_row(
    *,
    request_id: str,
    source: str,
    html_str: str | None,
    http_status: int = 200,
    corrupt_sha: bool = False,
) -> dict:
    if html_str is None:
        raw_gzip, sha, raw_len = None, None, 0
    else:
        raw_bytes = html_str.encode("utf-8")
        raw_gzip = gzip.compress(raw_bytes, compresslevel=9, mtime=0)
        sha = "0" * 64 if corrupt_sha else hashlib.sha256(raw_bytes).hexdigest()
        raw_len = len(raw_bytes)
    return {
        "request_id": request_id,
        "run_id": "run-test",
        "source": source,
        "market": "VN",
        "category": "smartphone",
        "product_url": f"https://{source}.example/p/{request_id}",
        "observed_at_utc": "2026-12-14T03:00:00+00:00",
        "http_status": http_status,
        "raw_gzip": raw_gzip,
        "raw_sha256": sha,
        "raw_uncompressed_bytes": raw_len,
        "source_sqlite_relpath": f"{source}/2026-12-14/daily.sqlite3",
    }


def test_p0_and_p1_produce_identical_jsonld_price_and_out_of_stock() -> None:
    html_doc = """
    <html><head>
      <meta property="og:image" content="https://cdn.example/honor.png" />
      <script type="application/ld+json">
      {
        "@type": "Product",
        "name": "HONOR 400 5G 12GB 512GB",
        "sku": "honor-400",
        "brand": {"@type": "Brand", "name": "HONOR"},
        "offers": {
          "@type": "Offer",
          "price": "11490000",
          "priceCurrency": "VND",
          "availability": "https://schema.org/OutOfStock",
          "seller": {"@type": "Organization", "name": "CELLPHONES"}
        }
      }
      </script>
    </head><body></body></html>
    """
    row = _make_bronze_row(request_id="r1", source="cellphones", html_str=html_doc)

    p0 = parse_request_htmlparser(row)
    p1 = parse_request_lxml(row, enable_dom_rules=False)

    assert len(p0) == 1 and len(p1) == 1
    assert p0[0]["price_amount"] == Decimal("11490000.00")
    assert p1[0]["price_amount"] == Decimal("11490000.00")
    assert p0[0]["availability"] == "OUT_OF_STOCK"
    assert p1[0]["availability"] == "OUT_OF_STOCK"
    assert p0[0]["ram_gb"] == 12 and p0[0]["storage_gb"] == 512
    assert p0[0]["evidence_locator"] == p1[0]["evidence_locator"] == "jsonld[0]/offers/price"


def test_hoangha_discontinued_trap_lxml_p2_ignores_recommendation_prices() -> None:
    # Trang giả lập đúng cấu trúc thật Hoàng Hà: không có offers trong JSON-LD,
    # khung mua chính [grid-area:buy] ghi "Sản phẩm ngừng kinh doanh",
    # còn dưới trang có thẻ gợi ý <article> chứa giá 11.990.000đ của máy khác!
    html_doc = """
    <html><body>
      <script type="application/ld+json">
        {"@type": "Product", "name": "OPPO Find X9 12GB/256GB", "brand": {"name": "OPPO"}}
      </script>
      <div class="flex flex-col gap-5 max-lg:[grid-area:buy]">
        <section><p class="text-danger-900">Sản phẩm ngừng kinh doanh</p></section>
      </div>
      <section class="recommendations">
        <article class="w-[225px]"><p class="price">11.990.000đ</p></article>
      </section>
    </body></html>
    """
    row = _make_bronze_row(request_id="hh-disc", source="hoangha", html_str=html_doc)

    p0 = parse_request_htmlparser(row)
    p2 = parse_request_lxml(row, enable_dom_rules=True)

    # P0 không đọc cây DOM -> chỉ báo được UNKNOWN (không biết ngừng bán)
    assert p0[0]["availability"] == "UNKNOWN"
    assert p0[0]["price_amount"] is None

    # P2 khoanh cứng XPath trong [grid-area:buy] -> bắt đúng DISCONTINUED và KHÔNG nhặt 11.990.000đ
    assert p2[0]["availability"] == "DISCONTINUED"
    assert p2[0]["price_amount"] is None
    assert p2[0]["quality_issue"] == "discontinued_main_box"
    assert "grid-area:buy" in p2[0]["evidence_locator"]


def test_sha256_mismatch_and_redirect_are_isolated() -> None:
    bad_sha = _make_bronze_row(request_id="bad", source="cellphones", html_str="<html></html>", corrupt_sha=True)
    res_bad = parse_request_lxml(bad_sha, enable_dom_rules=True)
    assert res_bad[0]["availability"] == "ERROR"
    assert res_bad[0]["quality_issue"] == "sha256_mismatch"

    redir = _make_bronze_row(request_id="r301", source="cellphones", html_str=None, http_status=301)
    res_redir = parse_request_lxml(redir, enable_dom_rules=True)
    assert res_redir[0]["availability"] == "REDIRECT"
    assert res_redir[0]["quality_issue"] == "http_301"


def test_bronze_to_silver_parquet_pipeline(tmp_path: Path) -> None:
    bronze_file = tmp_path / "bronze" / "crawl_date=2026-12-14" / "part-000.parquet"
    bronze_file.parent.mkdir(parents=True)
    rows = [
        _make_bronze_row(
            request_id="r1",
            source="fptshop",
            html_str='<script type="application/ld+json">{"@type":"Product","name":"iPhone 17 256GB","offers":{"price":23990000,"priceCurrency":"VND","availability":"https://schema.org/InStock"}}</script>',
        )
    ]
    pq.write_table(pa.Table.from_pylist(rows, schema=BRONZE_SCHEMA), bronze_file)

    manifest = parse_bronze_day_to_silver(
        bronze_parquet=bronze_file,
        crawl_date="2026-12-14",
        output_root=tmp_path / "silver",
        mode="p2",
        sources=["fptshop"],
    )
    assert manifest["input_requests"] == 1
    assert manifest["output_rows"] == 1
    pf = pq.ParquetFile(manifest["output_parquet"])
    assert pf.schema_arrow.equals(SILVER_SCHEMA)
