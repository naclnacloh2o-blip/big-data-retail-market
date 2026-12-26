"""Các hàm dùng chung cho MỌI bộ bóc tách HTML (P0 HTMLParser và P1/P2 lxml).

Đặt chung logic giải nén, kiểm tra SHA-256, giải mã JSON-LD và chuẩn hóa giá/trạng thái ở đây
để phép so sánh EXP-01 giữa HTMLParser và lxml hoàn toàn công bằng (cùng luật, chỉ khác công cụ).

Thư viện chuẩn Python sử dụng:
- gzip: giải nén cột raw_gzip.
- hashlib: kiểm tra dấu vân tay 64 ký tự SHA-256 và sinh observation_id tất định.
- json: giải mã chuỗi JSON-LD (giữ số gốc bằng parse_float=str, parse_int=str).
- decimal: chuyển số tiền chính xác không qua float.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import gzip
import hashlib
import html as html_std
import json
import re
from typing import Any

# Bắt các cặp RAM/Storage phổ biến trong tên máy VN: "12GB/256GB", "12GB 512GB", "1TB"
_RAM_STORAGE_RE = re.compile(
    r"\b(\d{1,2})\s*GB\s*[/\-|\s]\s*(\d{2,4})\s*(GB|TB)\b",
    re.IGNORECASE,
)
_STORAGE_ONLY_RE = re.compile(r"\b(64|128|256|512|1024)\s*GB\b|\b(1|2)\s*TB\b", re.IGNORECASE)


def make_observation_id(
    source: str,
    market: str | None,
    request_id: str,
    parser_version: str,
    evidence_locator: str,
) -> str:
    """Sinh mã observation_id tất định bằng SHA-256 (chạy lại cùng đầu vào luôn ra đúng 1 mã)."""
    key = json.dumps(
        [source, market, request_id, parser_version, evidence_locator],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def decompress_and_verify(
    raw_gzip: bytes | None,
    expected_sha256: str | None,
    http_status: int | None,
) -> tuple[str | None, str | None, str | None]:
    """Giải nén HTML và kiểm tra SHA-256.

    Trả về: (html_text, error_availability, quality_issue).
    Nếu thành công -> (html_text, None, None).
    """
    if http_status is not None and 300 <= http_status < 400:
        return None, "REDIRECT", f"http_{http_status}"
    if http_status is not None and http_status != 200:
        return None, "ERROR", f"http_{http_status}"
    if not raw_gzip:
        return None, "ERROR", "missing_body"

    try:
        raw_bytes = gzip.decompress(raw_gzip)
    except OSError:
        return None, "ERROR", "corrupt_gzip"

    if expected_sha256:
        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        if actual_sha != expected_sha256:
            return None, "ERROR", "sha256_mismatch"

    return raw_bytes.decode("utf-8", errors="replace"), None, None


def parse_price_decimal(value: Any) -> Decimal | None:
    """Chuyển chuỗi số tiền sang Decimal(20, 2); loại giá âm hoặc không hợp lệ."""
    if value is None or isinstance(value, bool):
        return None
    cleaned = str(value).strip().replace(",", "")
    if not cleaned:
        return None
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return None
    if not dec.is_finite() or dec < 0:
        return None
    return dec.quantize(Decimal("0.01"))


def normalize_availability(raw: Any) -> str:
    """Chuẩn hóa trạng thái tồn kho từ schema.org về tập giá trị cố định."""
    if not raw:
        return "UNKNOWN"
    text = str(raw).strip().lower()
    if "instock" in text or "in_stock" in text:
        return "IN_STOCK"
    if "outofstock" in text or "out_of_stock" in text or "soldout" in text:
        return "OUT_OF_STOCK"
    if "discontinued" in text:
        return "DISCONTINUED"
    if "preorder" in text or "pre_order" in text:
        return "PREORDER"
    return "UNKNOWN"


def extract_specs_from_name(name: str | None) -> tuple[int | None, int | None]:
    """Rút cặp (ram_gb, storage_gb) bảo thủ từ tên sản phẩm khi có định dạng rõ ràng."""
    if not name:
        return None, None
    pair = _RAM_STORAGE_RE.search(name)
    if pair:
        ram_gb = int(pair.group(1))
        amount = int(pair.group(2))
        unit = pair.group(3).upper()
        storage_gb = amount * 1024 if unit == "TB" else amount
        return ram_gb, storage_gb

    single = _STORAGE_ONLY_RE.search(name)
    if single:
        if single.group(1):
            return None, int(single.group(1))
        if single.group(2):
            return None, int(single.group(2)) * 1024
    return None, None


def _first_image(value: Any, fallback_og: str | None) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str) and item.strip():
                return item.strip()
            if isinstance(item, dict) and isinstance(item.get("url"), str):
                return item["url"].strip()
    if isinstance(value, dict) and isinstance(value.get("url"), str):
        return value["url"].strip()
    return fallback_og


def _brand_name(value: Any) -> str | None:
    if isinstance(value, dict):
        name = value.get("name")
        return str(name).strip() if name else None
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def _iter_product_nodes(doc: Any, base_loc: str):
    """Duyệt các node @type=Product hoặc ProductGroup trong JSON-LD (kể cả @graph và list)."""
    if isinstance(doc, list):
        for i, child in enumerate(doc):
            yield from _iter_product_nodes(child, f"{base_loc}/{i}")
    elif isinstance(doc, dict):
        raw_type = doc.get("@type", [])
        types = [raw_type] if isinstance(raw_type, str) else (raw_type if isinstance(raw_type, list) else [])
        if "Product" in types:
            yield base_loc, doc
        if "ProductGroup" in types and isinstance(doc.get("hasVariant"), list):
            for idx, variant in enumerate(doc["hasVariant"]):
                if isinstance(variant, dict):
                    yield f"{base_loc}/hasVariant/{idx}", variant
        if isinstance(doc.get("@graph"), list):
            yield from _iter_product_nodes(doc["@graph"], f"{base_loc}/@graph")


def build_status_row(
    request_row: dict,
    *,
    parser_name: str,
    parser_version: str,
    availability: str,
    quality_issue: str,
    evidence_locator: str,
    product_name_raw: str | None = None,
    brand_raw: str | None = None,
    sku_raw: str | None = None,
    image_url: str | None = None,
) -> dict:
    """Tạo 1 dòng Silver biểu diễn trạng thái (lỗi, chuyển hướng, ngừng kinh doanh hoặc thiếu giá)."""
    ram_gb, storage_gb = extract_specs_from_name(product_name_raw)
    return {
        "observation_id": make_observation_id(
            request_row["source"],
            request_row.get("market"),
            request_row["request_id"],
            parser_version,
            evidence_locator,
        ),
        "request_id": request_row["request_id"],
        "source": request_row["source"],
        "market": request_row.get("market"),
        "observed_at_utc": request_row["observed_at_utc"],
        "product_url": request_row["product_url"],
        "raw_sha256": request_row.get("raw_sha256"),
        "parser_name": parser_name,
        "parser_version": parser_version,
        "product_name_raw": product_name_raw,
        "brand_raw": brand_raw,
        "sku_raw": sku_raw,
        "storage_gb": storage_gb,
        "ram_gb": ram_gb,
        "color_raw": None,
        "price_raw": None,
        "price_amount": None,
        "currency": None,
        "price_kind": "none",
        "availability": availability,
        "seller_raw": None,
        "image_url": image_url,
        "evidence_locator": evidence_locator,
        "quality_issue": quality_issue,
    }


def extract_jsonld_observations(
    jsonld_texts: list[str],
    og_image: str | None,
    request_row: dict,
    *,
    parser_name: str,
    parser_version: str,
) -> tuple[list[dict], dict[str, Any]]:
    """Giải mã danh sách chuỗi JSON-LD thành các dòng Silver chuẩn hóa.

    Trả về: (danh_sách_dòng_có_giá, metadata_sản_phẩm_tìm_thấy_đầu_tiên).
    """
    observations: list[dict] = []
    first_product_meta: dict[str, Any] = {}

    for script_idx, raw_text in enumerate(jsonld_texts):
        cleaned = raw_text.strip()
        if not cleaned:
            continue
        try:
            doc = json.loads(cleaned, parse_float=str, parse_int=str)
        except json.JSONDecodeError:
            try:
                doc = json.loads(html_std.unescape(cleaned), parse_float=str, parse_int=str)
            except json.JSONDecodeError:
                continue

        for node_loc, product in _iter_product_nodes(doc, f"jsonld[{script_idx}]"):
            name = product.get("name")
            name_str = str(name).strip() if name else None
            brand_str = _brand_name(product.get("brand"))
            sku_str = str(product["sku"]).strip() if product.get("sku") is not None else None
            color_str = str(product["color"]).strip() if product.get("color") else None
            img_url = _first_image(product.get("image"), og_image)
            ram_gb, storage_gb = extract_specs_from_name(name_str)

            if not first_product_meta and name_str:
                first_product_meta = {
                    "product_name_raw": name_str,
                    "brand_raw": brand_str,
                    "sku_raw": sku_str,
                    "image_url": img_url,
                }

            raw_offers = product.get("offers")
            if not raw_offers:
                continue
            offers = [raw_offers] if isinstance(raw_offers, dict) else (raw_offers if isinstance(raw_offers, list) else [])

            for offer_idx, offer in enumerate(offers):
                if not isinstance(offer, dict):
                    continue
                offer_loc = f"{node_loc}/offers" if isinstance(raw_offers, dict) else f"{node_loc}/offers[{offer_idx}]"
                currency = str(offer["priceCurrency"]).strip().upper() if offer.get("priceCurrency") else None
                avail = normalize_availability(offer.get("availability"))
                seller = offer.get("seller")
                seller_str = (
                    str(seller.get("name")).strip()
                    if isinstance(seller, dict) and seller.get("name")
                    else (str(seller).strip() if isinstance(seller, str) and seller.strip() else None)
                )

                for field_key, price_kind in (
                    ("price", "regular"),
                    ("lowPrice", "aggregate_low"),
                    ("highPrice", "aggregate_high"),
                ):
                    if field_key not in offer or offer[field_key] is None:
                        continue
                    price_raw = str(offer[field_key]).strip()
                    price_dec = parse_price_decimal(price_raw)
                    locator = f"{offer_loc}/{field_key}"
                    issue = None
                    if price_dec is None:
                        issue = "invalid_price_value"
                    elif price_dec == Decimal("0.00"):
                        issue = "zero_price"

                    observations.append(
                        {
                            "observation_id": make_observation_id(
                                request_row["source"],
                                request_row.get("market"),
                                request_row["request_id"],
                                parser_version,
                                locator,
                            ),
                            "request_id": request_row["request_id"],
                            "source": request_row["source"],
                            "market": request_row.get("market"),
                            "observed_at_utc": request_row["observed_at_utc"],
                            "product_url": request_row["product_url"],
                            "raw_sha256": request_row.get("raw_sha256"),
                            "parser_name": parser_name,
                            "parser_version": parser_version,
                            "product_name_raw": name_str,
                            "brand_raw": brand_str,
                            "sku_raw": sku_str,
                            "storage_gb": storage_gb,
                            "ram_gb": ram_gb,
                            "color_raw": color_str,
                            "price_raw": price_raw,
                            "price_amount": price_dec,
                            "currency": currency,
                            "price_kind": price_kind,
                            "availability": avail,
                            "seller_raw": seller_str,
                            "image_url": img_url,
                            "evidence_locator": locator,
                            "quality_issue": issue,
                        }
                    )

    return observations, first_product_meta
