"""Nhánh đối chứng P0: dùng html.parser.HTMLParser (thư viện chuẩn Python).

Bản chất:
- Đọc luồng HTML tuần tự từ trên xuống dưới (event-driven), KHÔNG dựng cây DOM cha–con.
- Rất gọn cho việc gom thẻ <script type="application/ld+json"> và <meta property="og:image">.
- Giới hạn: khi trang thiếu JSON-LD (như 16 trang Hoàng Hà ngừng kinh doanh ngày 14/12),
  HTMLParser không biết thẻ <p> nào nằm trong khung mua chính hay khung gợi ý nên chỉ ghi nhận
  được là `UNKNOWN` (`no_jsonld_offer`).
"""
from __future__ import annotations

from html.parser import HTMLParser

from retail_lakehouse.silver.common import (
    build_status_row,
    decompress_and_verify,
    extract_jsonld_observations,
)

PARSER_NAME = "htmlparser_p0"
PARSER_VERSION = "p0-htmlparser-v1"


class _JsonLdAndMetaCollector(HTMLParser):
    """Đọc 1 mạch từ đầu tới cuối trang HTML để gom thẻ script JSON-LD và meta og:image."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self._in_jsonld = False
        self._buffer: list[str] = []
        self.jsonld_scripts: list[str] = []
        self.og_image: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower_tag = tag.lower()
        if lower_tag == "script":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            if attr_map.get("type", "").strip().lower() == "application/ld+json":
                self._in_jsonld = True
                self._buffer = []
        elif lower_tag == "meta" and self.og_image is None:
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            if attr_map.get("property", "").strip().lower() == "og:image":
                content = attr_map.get("content", "").strip()
                if content:
                    self.og_image = content

    def handle_data(self, data: str) -> None:
        if self._in_jsonld:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script" and self._in_jsonld:
            self.jsonld_scripts.append("".join(self._buffer))
            self._in_jsonld = False
            self._buffer = []


def parse_request_htmlparser(request_row: dict) -> list[dict]:
    """Bóc 1 dòng Bronze bằng HTMLParser (P0) -> trả danh sách dòng Silver."""
    html_text, err_avail, err_issue = decompress_and_verify(
        request_row.get("raw_gzip"),
        request_row.get("raw_sha256"),
        request_row.get("http_status"),
    )
    if err_avail is not None:
        return [
            build_status_row(
                request_row,
                parser_name=PARSER_NAME,
                parser_version=PARSER_VERSION,
                availability=err_avail,
                quality_issue=err_issue or "unknown_error",
                evidence_locator="request/status",
            )
        ]

    collector = _JsonLdAndMetaCollector()
    collector.feed(html_text or "")
    collector.close()

    observations, meta = extract_jsonld_observations(
        collector.jsonld_scripts,
        collector.og_image,
        request_row,
        parser_name=PARSER_NAME,
        parser_version=PARSER_VERSION,
    )
    if observations:
        return observations

    return [
        build_status_row(
            request_row,
            parser_name=PARSER_NAME,
            parser_version=PARSER_VERSION,
            availability="UNKNOWN",
            quality_issue="no_jsonld_offer",
            evidence_locator="jsonld/none",
            product_name_raw=meta.get("product_name_raw"),
            brand_raw=meta.get("brand_raw"),
            sku_raw=meta.get("sku_raw"),
            image_url=meta.get("image_url") or collector.og_image,
        )
    ]
