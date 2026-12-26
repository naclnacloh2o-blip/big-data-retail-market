"""Nhánh mới P1 và P2: dùng lxml.html + lxml.etree.XPath (bọc thư viện C libxml2).

Tách bạch 2 chế độ để so sánh công bằng trong EXP-01:
- P1 (`enable_dom_rules=False`): giữ ĐÚNG quy tắc JSON-LD như HTMLParser P0 -> đo riêng
  chênh lệch tốc độ & RAM do đổi công cụ (và chứng minh P0 == P1 khớp 100%).
- P2 (`enable_dom_rules=True`): bật thêm đường dẫn XPath khoanh đúng khung mua hàng chính
  trên cây DOM (ví dụ `//div[contains(@class,"grid-area:buy")]//p/text()` ở Hoàng Hà)
  để nhận diện chính xác trạng thái `DISCONTINUED` mà không nhặt nhầm 25 giá gợi ý ở `<article>`.
"""
from __future__ import annotations

from lxml import etree, html

from retail_lakehouse.silver.common import (
    build_status_row,
    decompress_and_verify,
    extract_jsonld_observations,
)

# Biên dịch sẵn biểu thức XPath 1 lần duy nhất (dùng lại cho hàng nghìn trang HTML)
_XPATH_JSONLD = etree.XPath(
    "//script[translate(normalize-space(@type), "
    "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')='application/ld+json']/text()"
)
_XPATH_OG_IMAGE = etree.XPath("//meta[@property='og:image']/@content")
_XPATH_HOANGHA_MAIN_BUY = etree.XPath(
    "//div[contains(@class, 'grid-area:buy')]//p/text()"
)
HOANGHA_BUY_LOCATOR = "xpath://div[contains(@class,'grid-area:buy')]//p"


def parse_request_lxml(request_row: dict, *, enable_dom_rules: bool = True) -> list[dict]:
    """Bóc 1 dòng Bronze bằng lxml + XPath (P1 nếu enable_dom_rules=False, P2 nếu True)."""
    parser_name = "lxml_dom_p2" if enable_dom_rules else "lxml_p1"
    parser_version = "p2-lxml-xpath-v1" if enable_dom_rules else "p1-lxml-same-rules-v1"

    html_text, err_avail, err_issue = decompress_and_verify(
        request_row.get("raw_gzip"),
        request_row.get("raw_sha256"),
        request_row.get("http_status"),
    )
    if err_avail is not None:
        return [
            build_status_row(
                request_row,
                parser_name=parser_name,
                parser_version=parser_version,
                availability=err_avail,
                quality_issue=err_issue or "unknown_error",
                evidence_locator="request/status",
            )
        ]

    # Dựng cây DOM cha–con 1 lần duy nhất cho trang HTML này bằng nhân C libxml2
    try:
        tree = html.fromstring(html_text or "")
    except etree.ParserError:
        return [
            build_status_row(
                request_row,
                parser_name=parser_name,
                parser_version=parser_version,
                availability="ERROR",
                quality_issue="malformed_html",
                evidence_locator="html/root",
            )
        ]

    jsonld_texts = [str(item) for item in _XPATH_JSONLD(tree)]
    og_matches = _XPATH_OG_IMAGE(tree)
    og_image = str(og_matches[0]).strip() if og_matches else None

    observations, meta = extract_jsonld_observations(
        jsonld_texts,
        og_image,
        request_row,
        parser_name=parser_name,
        parser_version=parser_version,
    )
    if observations:
        return observations

    # Nấc 3 (chỉ bật ở P2): khoanh vùng DOM trong khung mua chính nhờ cấu trúc cây cha–con
    if enable_dom_rules and request_row.get("source") == "hoangha":
        buy_texts = " ".join(str(t).strip() for t in _XPATH_HOANGHA_MAIN_BUY(tree)).lower()
        if "ngừng kinh doanh" in buy_texts or "ngừng bán" in buy_texts:
            return [
                build_status_row(
                    request_row,
                    parser_name=parser_name,
                    parser_version=parser_version,
                    availability="DISCONTINUED",
                    quality_issue="discontinued_main_box",
                    evidence_locator=HOANGHA_BUY_LOCATOR,
                    product_name_raw=meta.get("product_name_raw"),
                    brand_raw=meta.get("brand_raw"),
                    sku_raw=meta.get("sku_raw"),
                    image_url=meta.get("image_url") or og_image,
                )
            ]

    return [
        build_status_row(
            request_row,
            parser_name=parser_name,
            parser_version=parser_version,
            availability="UNKNOWN",
            quality_issue="no_jsonld_offer",
            evidence_locator="jsonld/none",
            product_name_raw=meta.get("product_name_raw"),
            brand_raw=meta.get("brand_raw"),
            sku_raw=meta.get("sku_raw"),
            image_url=meta.get("image_url") or og_image,
        )
    ]
