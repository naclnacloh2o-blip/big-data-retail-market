#!/usr/bin/env python3
"""Append-only staging collector with immutable raw responses and safe reruns."""
from __future__ import annotations

import argparse
from contextlib import closing
import gzip
import hashlib
import html as html_module
import json
import re
import sqlite3
import threading
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

PARSER_VERSION = "jsonld-productgroup-offer+rsc-default-sku-v4"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
PROTECTED_STATUS = {401, 403}
REDIRECT_STATUS = {301, 302, 303, 307, 308}
SCHEMA_VERSION = 1
_RATE_LIMIT_LOCK = threading.Lock()
_LAST_REQUEST_BY_HOST: dict[str, float] = {}


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def slug(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned[:60] or "source"


def validate_run_id(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", value):
        raise ValueError("run_id must be a safe filename component (max 100 characters)")
    return value


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def open_database(path: Path) -> sqlite3.Connection:
    """Open the one-file daily database and create its append-only schema."""
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.execute("PRAGMA journal_mode=DELETE")
    connection.execute("PRAGMA synchronous=FULL")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=30000")
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS idempotency (
            key_sha256 TEXT PRIMARY KEY,
            state TEXT NOT NULL CHECK(state IN ('in_progress', 'complete')),
            run_id TEXT, request_id TEXT, updated_at_utc TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS requests (
            request_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, source TEXT NOT NULL,
            product_url TEXT NOT NULL, observed_at_utc TEXT NOT NULL, http_status INTEGER,
            raw_gzip BLOB, raw_sha256 TEXT, payload_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS products (
            row_id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id TEXT NOT NULL REFERENCES requests(request_id), payload_json TEXT NOT NULL,
            UNIQUE(request_id, payload_json)
        );
        CREATE TABLE IF NOT EXISTS observations (
            observation_id TEXT PRIMARY KEY,
            request_id TEXT NOT NULL REFERENCES requests(request_id), payload_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS duplicate_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT, at_utc TEXT NOT NULL,
            key_sha256 TEXT NOT NULL, payload_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS run_summaries (
            run_id TEXT PRIMARY KEY, recorded_at_utc TEXT NOT NULL, payload_json TEXT NOT NULL
        );
        """
    )
    connection.execute(
        "INSERT OR IGNORE INTO metadata(key, value) VALUES('schema_version', ?)",
        (str(SCHEMA_VERSION),),
    )
    connection.commit()
    return connection


def reserve_database_key(database: Path, key_sha256: str, run_id: str) -> tuple[bool, dict]:
    """Reserve an URL/day key atomically across concurrent processes."""
    now = utc_now()
    with closing(open_database(database)) as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT state, run_id, request_id, updated_at_utc FROM idempotency WHERE key_sha256=?",
            (key_sha256,),
        ).fetchone()
        if existing:
            if existing[0] == "in_progress":
                try:
                    age = datetime.now(UTC) - datetime.fromisoformat(existing[3])
                except (TypeError, ValueError):
                    age = None
                if age is not None and age.total_seconds() > 900:
                    connection.execute("DELETE FROM idempotency WHERE key_sha256=?", (key_sha256,))
                    existing = None
            if existing:
                connection.commit()
                return False, {
                    "state": existing[0], "run_id": existing[1],
                    "request_id": existing[2], "updated_at_utc": existing[3],
                }
        connection.execute(
            "INSERT INTO idempotency(key_sha256, state, run_id, updated_at_utc) VALUES(?, 'in_progress', ?, ?)",
            (key_sha256, run_id, now),
        )
        connection.commit()
    return True, {}


def store_run_summary(database: Path, run_id: str, summary: dict) -> None:
    with closing(open_database(database)) as connection:
        connection.execute(
            "INSERT OR REPLACE INTO run_summaries(run_id, recorded_at_utc, payload_json) VALUES(?, ?, ?)",
            (run_id, utc_now(), json_text(summary)),
        )
        connection.commit()


def jsonld_nodes(raw_html: str) -> list[dict]:
    nodes: list[dict] = []
    pattern = r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>'
    for text in re.findall(pattern, raw_html, flags=re.I | re.S):
        try:
            value = json.loads(text.strip())
        except json.JSONDecodeError:
            try:
                value = json.loads(html_module.unescape(text.strip()))
            except json.JSONDecodeError:
                continue
        queue = value if isinstance(value, list) else [value]
        for item in queue:
            if isinstance(item, dict) and isinstance(item.get("@graph"), list):
                nodes.extend(x for x in item["@graph"] if isinstance(x, dict))
            elif isinstance(item, dict):
                nodes.append(item)
    return nodes


def property_map(product: dict) -> dict[str, object]:
    result = {}
    for item in product.get("additionalProperty") or []:
        if isinstance(item, dict) and item.get("name"):
            result[str(item["name"])] = item.get("value")
    return result


def parse_jsonld(raw: bytes, common: dict) -> tuple[list[dict], list[dict], list[str]]:
    text = raw.decode("utf-8", errors="replace")
    products: list[dict] = []
    observations: list[dict] = []
    errors: list[str] = []
    seen_products: set[str] = set()
    seen_offers: set[tuple] = set()
    nodes = jsonld_nodes(text)
    for group in list(nodes):
        types = group.get("@type")
        if types == "ProductGroup" or isinstance(types, list) and "ProductGroup" in types:
            variants = group.get("hasVariant") or []
            variants = variants if isinstance(variants, list) else [variants]
            nodes.extend(variant for variant in variants if isinstance(variant, dict))
    for node in nodes:
        types = node.get("@type")
        types = types if isinstance(types, list) else [types]
        if "Product" not in types:
            continue
        attrs = property_map(node)
        brand = node.get("brand")
        product_id = node.get("sku") or node.get("mpn") or node.get("url")
        if not product_id:
            errors.append("jsonld_product_missing_identifier")
            continue
        product = {
            **common,
            "product_name_raw": node.get("name"),
            "brand_raw": brand.get("name") if isinstance(brand, dict) else brand,
            "source_product_id": product_id,
            "source_variant_id": None,
            "variant_name_raw": None,
            "model_raw": node.get("mpn"),
            "ram_raw": attrs.get("RAM") or attrs.get("Dung lượng RAM"),
            "storage_raw": attrs.get("Ổ cứng") or attrs.get("Bộ nhớ trong") or attrs.get("storage"),
            "cpu_raw": attrs.get("Loại CPU") or attrs.get("CPU") or attrs.get("Chipset"),
            "gpu_raw": attrs.get("Loại card đồ họa") or attrs.get("GPU"),
            "color_raw": node.get("color") or attrs.get("Màu sắc") or attrs.get("Màu"),
            "attributes_raw": attrs,
        }
        if str(product_id) not in seen_products:
            products.append(product)
            seen_products.add(str(product_id))
        raw_offers = node.get("offers") or []
        offers = raw_offers if isinstance(raw_offers, list) else [raw_offers]
        for index, offer in enumerate(offers):
            if not isinstance(offer, dict):
                continue
            seller = offer.get("seller")
            seller_name = seller.get("name") if isinstance(seller, dict) else seller
            if offer.get("price") is None:
                continue
            offer_key = (
                str(product_id), str(seller_name), str(offer.get("price")),
                str(offer.get("priceCurrency")), str(offer.get("availability")),
            )
            if offer_key in seen_offers:
                continue
            seen_offers.add(offer_key)
            observations.append({
                **common,
                "observation_id": hashlib.sha256(
                    f"{common['request_id']}|{product_id}|{index}".encode()
                ).hexdigest()[:24],
                "source_product_id": product_id,
                "source_variant_id": None,
                "seller_raw": seller_name,
                "price_raw": offer.get("price"),
                "currency": offer.get("priceCurrency"),
                "availability_raw": offer.get("availability"),
                "condition_raw": offer.get("itemCondition"),
                "price_valid_until_raw": offer.get("priceValidUntil"),
                "original_price_raw": None,
                "discount_raw": None,
                "price_basis": "page_jsonld_offer_unverified",
                "extraction_method": "jsonld",
                "offer_index": index,
            })
    if not products:
        errors.append("no_jsonld_product")
    if products and not observations:
        errors.append("no_usable_jsonld_offer")
    return products, observations, errors


def escaped_json_object_after(raw_html: str, key: str) -> dict:
    """Decode one JSON object embedded in a Next RSC escaped string."""
    marker = "__RSC_ESCAPED_QUOTE__"
    normalized = raw_html.replace('\\\\\\"', marker).replace('\\"', '"').replace(marker, '\\"')
    key_at = normalized.find(key)
    object_at = normalized.find("{", key_at) if key_at >= 0 else -1
    if object_at < 0:
        return {}
    try:
        value, _ = json.JSONDecoder().raw_decode(normalized[object_at:])
    except (ValueError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def enrich_fpt_rsc(
    raw: bytes, products: list[dict], observations: list[dict]
) -> list[str]:
    """Bind FPT price evidence only when JSON-LD and the default RSC SKU agree."""
    text = raw.decode("utf-8", errors="replace")
    variant_result = escaped_json_object_after(text, "variantResult")
    advance = escaped_json_object_after(text, "productAdvanceInfo")
    default_skus = [
        sku for sku in variant_result.get("skus", [])
        if isinstance(sku, dict) and sku.get("isDefaultSku") is True
    ]
    if not default_skus or not advance:
        return ["no_fpt_rsc_default_sku"]
    default_sku = default_skus[0]
    sku = str(default_sku.get("code") or "")
    advance_sku = str(advance.get("sku") or "")
    if not sku or sku != advance_sku:
        return ["fpt_rsc_sku_binding_mismatch"]

    matching_products = [p for p in products if str(p.get("source_product_id") or "") == sku]
    matching_observations = [o for o in observations if str(o.get("source_product_id") or "") == sku]
    final_price = advance.get("finalPrice")
    rsc_price = default_sku.get("price")
    if not matching_products or not matching_observations:
        return ["fpt_rsc_jsonld_sku_mismatch"]
    if final_price != rsc_price or any(o.get("price_raw") != final_price for o in matching_observations):
        return ["fpt_rsc_price_binding_mismatch"]

    for product in matching_products:
        product["source_variant_id"] = sku
        product["variant_name_raw"] = default_sku.get("name")
    for observation in matching_observations:
        observation["source_variant_id"] = sku
        observation["original_price_raw"] = advance.get("price")
        observation["discount_raw"] = advance.get("discount")
        observation["price_basis"] = "page_offer_bound_to_default_sku_unverified_checkout"
        observation["extraction_method"] = "jsonld+rsc_default_sku"
    return []


def parse_page(raw: bytes, common: dict) -> tuple[list[dict], list[dict], list[str]]:
    text = raw[:2_000_000].decode("utf-8", errors="replace").lower()
    challenge_markers = (
        "g-recaptcha", "cf-chl-captcha", "verify you are human",
        "are you a robot", "robot or human", "captcha challenge",
    )
    if any(marker in text for marker in challenge_markers):
        return [], [], ["suspected_challenge_page"]
    products, observations, errors = parse_jsonld(raw, common)
    if common.get("source", "").lower() == "fptshop" and products and observations:
        errors.extend(enrich_fpt_rsc(raw, products, observations))
    return products, observations, errors


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def wait_for_host_slot(root: Path, url: str, minimum_interval: float) -> None:
    """Serialize request starts per host within the unified runner process."""
    host = (urlparse(url).hostname or "unknown-host").lower()
    with _RATE_LIMIT_LOCK:
        previous = _LAST_REQUEST_BY_HOST.get(host, 0)
        delay = max(0.0, previous + minimum_interval - time.time())
        if delay:
            time.sleep(delay)
        _LAST_REQUEST_BY_HOST[host] = time.time()


def request_once(url: str, timeout: float, user_agent: str) -> tuple[int | None, bytes, dict, str | None]:
    opener = build_opener(NoRedirect())
    try:
        request = Request(url, headers={"User-Agent": user_agent, "Accept": "text/html,application/xhtml+xml"})
        with opener.open(request, timeout=timeout) as response:
            body = response.read()
            return response.status, body, dict(response.headers.items()), None
    except HTTPError as exc:
        body = exc.read()
        return exc.code, body, dict(exc.headers.items()), str(exc)
    except (URLError, TimeoutError) as exc:
        return None, b"", {}, str(exc)


def fetch(
    root: Path, url: str, attempts: int, timeout: float, user_agent: str,
    minimum_interval: float, max_redirects: int,
) -> list[dict]:
    """Return every HTTP transaction, including redirects and retry failures."""
    transactions: list[dict] = []
    attempts = min(max(attempts, 1), 3)
    expected_host = (urlparse(url).hostname or "").lower()
    for attempt in range(1, attempts + 1):
        current_url = url
        for redirect_index in range(max_redirects + 1):
            wait_for_host_slot(root, current_url, minimum_interval)
            observed_at = utc_now()
            status, body, headers, error = request_once(current_url, timeout, user_agent)
            transaction = {
                "request_id": uuid.uuid4().hex,
                "attempt": attempt,
                "redirect_index": redirect_index,
                "requested_url": current_url,
                "observed_at_utc": observed_at,
                "http_status": status,
                "body": body,
                "response_headers": headers,
                "error": error,
            }
            transactions.append(transaction)
            location = headers.get("Location") or headers.get("location")
            if status in REDIRECT_STATUS and location:
                redirect_url = urljoin(current_url, location)
                redirect_host = (urlparse(redirect_url).hostname or "").lower()
                if redirect_host != expected_host:
                    transaction["error"] = "cross_host_redirect_blocked"
                    return transactions
                if redirect_index == max_redirects:
                    transaction["error"] = "maximum_redirects_exceeded"
                    return transactions
                current_url = redirect_url
                continue
            break
        final_status = transactions[-1]["http_status"]
        retryable = final_status is None or final_status in RETRYABLE_STATUS
        if final_status in PROTECTED_STATUS or not retryable:
            return transactions
        if attempt < attempts:
            retry_after = transactions[-1]["response_headers"].get("Retry-After")
            try:
                delay = min(max(float(retry_after), 0), 30) if retry_after else min(2 ** (attempt - 1), 4)
            except ValueError:
                delay = min(2 ** (attempt - 1), 4)
            time.sleep(delay)
    return transactions


def collect(args: argparse.Namespace) -> dict:
    database = Path(args.output).resolve()
    if database.suffix != ".sqlite3":
        raise ValueError("output must be one daily .sqlite3 file")
    fixture_bytes = None
    if args.fixture:
        fixture_path = Path(args.fixture)
        fixture_bytes = gzip.decompress(fixture_path.read_bytes()) if fixture_path.suffix == ".gz" else fixture_path.read_bytes()
    default_key_material = f"{args.source}|{args.url}|{sha256_bytes(fixture_bytes) if fixture_bytes is not None else args.slot}"
    idem_key = args.idempotency_key or default_key_material
    idem_hash = hashlib.sha256(idem_key.encode()).hexdigest()
    run_id = validate_run_id(
        args.run_id or datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid.uuid4().hex[:8]
    )
    reserved, existing = reserve_database_key(database, idem_hash, run_id)
    if not reserved:
        duplicate = {
            "event": "duplicate_skipped", "at_utc": utc_now(), "source": args.source,
            "url": args.url, "idempotency_key_sha256": idem_hash,
            "original_request_id": existing.get("request_id"), "existing_state": existing.get("state"),
        }
        with closing(open_database(database)) as connection:
            connection.execute(
                "INSERT INTO duplicate_events(at_utc, key_sha256, payload_json) VALUES(?, ?, ?)",
                (duplicate["at_utc"], idem_hash, json_text(duplicate)),
            )
            connection.commit()
        return duplicate
    try:
        if fixture_bytes is not None:
            transactions = [{
                "request_id": uuid.uuid4().hex, "attempt": 1, "redirect_index": 0,
                "requested_url": args.url, "observed_at_utc": utc_now(), "http_status": 200,
                "body": fixture_bytes, "response_headers": {}, "error": None, "mode": "fixture",
            }]
        else:
            transactions = fetch(
                database, args.url, args.max_attempts, args.timeout, args.user_agent,
                args.min_interval, args.max_redirects,
            )

        final = transactions[-1]
        final_raw_hash = None
        if final["body"]:
            final_raw_hash = sha256_bytes(final["body"])
        common = {
            "run_id": run_id, "request_id": final["request_id"], "source": args.source,
            "market": args.market, "category": args.category, "product_url": args.url,
            "requested_url": final["requested_url"],
            "observed_at_utc": final["observed_at_utc"], "http_status": final["http_status"],
            "raw_file": f"sqlite:requests/{final['request_id']}/raw_gzip" if final["body"] else None,
            "raw_sha256": final_raw_hash,
            "raw_sha256_basis": "uncompressed_http_response_bytes", "parser_version": PARSER_VERSION,
        }
        products, observations, parser_errors = ([], [], [])
        if final["http_status"] == 200 and final["body"]:
            products, observations, parser_errors = parse_page(final["body"], common)
        release_idempotency = (
            final["http_status"] is None
            or final["http_status"] != 200
            or "suspected_challenge_page" in parser_errors
        )

        request_rows: list[tuple[dict, bytes]] = []
        for position, transaction in enumerate(transactions):
            transaction = dict(transaction)
            body = transaction.pop("body")
            headers = transaction.pop("response_headers")
            raw_hash = None
            raw_compressed_bytes = 0
            compressed = b""
            if body:
                compressed = gzip.compress(body, compresslevel=9, mtime=0)
                raw_hash = sha256_bytes(body)
                raw_compressed_bytes = len(compressed)
            is_final = position == len(transactions) - 1
            row = {
                "run_id": run_id, **transaction, "source": args.source, "market": args.market,
                "category": args.category, "product_url": args.url,
                "event": "request_complete", "method": "FIXTURE" if fixture_bytes is not None else "GET",
                "raw_file": f"sqlite:requests/{transaction['request_id']}/raw_gzip" if body else None,
                "raw_sha256": raw_hash,
                "raw_sha256_basis": "uncompressed_http_response_bytes",
                "raw_uncompressed_bytes": len(body), "raw_compressed_bytes": raw_compressed_bytes,
                "redirect_location": headers.get("Location") or headers.get("location"),
                "retry_after": headers.get("Retry-After") or headers.get("retry-after"),
                "content_type": headers.get("Content-Type") or headers.get("content-type"),
                "parser_version": PARSER_VERSION, "parser_errors": parser_errors if is_final else [],
                "product_count": len(products) if is_final else 0,
                "observation_count": len(observations) if is_final else 0,
                "is_final_transaction": is_final,
                "transaction_count": len(transactions),
                "idempotency_key_sha256": idem_hash,
                "idempotency_retained": not release_idempotency,
            }
            request_rows.append((row, compressed))
        request_row = request_rows[-1][0]

        # One FULL-synchronous transaction commits raw, logs, parsed rows and idempotency together.
        with closing(open_database(database)) as connection:
            connection.execute("BEGIN IMMEDIATE")
            for row, compressed in request_rows:
                connection.execute(
                    """INSERT INTO requests(
                        request_id, run_id, source, product_url, observed_at_utc, http_status,
                        raw_gzip, raw_sha256, payload_json
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        row["request_id"], row["run_id"], row["source"], row["product_url"],
                        row["observed_at_utc"], row["http_status"], compressed or None,
                        row["raw_sha256"], json_text(row),
                    ),
                )
            for row in products:
                connection.execute(
                    "INSERT INTO products(request_id, payload_json) VALUES(?, ?)",
                    (row["request_id"], json_text(row)),
                )
            for row in observations:
                connection.execute(
                    "INSERT INTO observations(observation_id, request_id, payload_json) VALUES(?, ?, ?)",
                    (row["observation_id"], row["request_id"], json_text(row)),
                )
            if release_idempotency:
                connection.execute("DELETE FROM idempotency WHERE key_sha256=?", (idem_hash,))
            else:
                connection.execute(
                    """UPDATE idempotency SET state='complete', request_id=?, updated_at_utc=?
                       WHERE key_sha256=?""",
                    (request_row["request_id"], utc_now(), idem_hash),
                )
            connection.commit()
        return request_row
    except Exception:
        with closing(open_database(database)) as connection:
            connection.execute(
                "DELETE FROM idempotency WHERE key_sha256=? AND state='in_progress' AND run_id=?",
                (idem_hash, run_id),
            )
            connection.commit()
        raise


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser()
    result.add_argument("--output", required=True)
    result.add_argument("--source", required=True)
    result.add_argument("--market", required=True)
    result.add_argument("--category", choices=["smartphone", "laptop", "unknown"], default="unknown")
    result.add_argument("--url", required=True)
    result.add_argument("--fixture", help="Offline HTML or HTML.GZ; avoids all network access")
    result.add_argument("--slot", help="Scheduled slot, e.g. 2026-11-03, used in live idempotency")
    result.add_argument("--idempotency-key")
    result.add_argument("--run-id")
    result.add_argument("--max-attempts", type=int, choices=[1, 2, 3], default=3)
    result.add_argument("--max-redirects", type=int, choices=range(0, 11), default=5)
    result.add_argument("--min-interval", type=float, default=2.0,
                        help="Minimum seconds between request starts for the same host")
    result.add_argument("--timeout", type=float, default=25)
    result.add_argument("--user-agent", default="BigDataResearch/1.0 (staging collector)")
    return result


def main() -> None:
    args = parser().parse_args()
    if args.min_interval < 0:
        raise SystemExit("--min-interval must be non-negative")
    if args.timeout <= 0:
        raise SystemExit("--timeout must be positive")
    if not args.fixture and not args.slot and not args.idempotency_key:
        raise SystemExit("live collection requires --slot or --idempotency-key for safe reruns")
    print(json.dumps(collect(args), ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
