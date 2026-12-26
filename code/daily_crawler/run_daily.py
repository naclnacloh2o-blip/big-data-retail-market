#!/usr/bin/env python3
"""Run all configured retailer PDP collections through one safe daily entry point."""
from __future__ import annotations

import argparse
import json
import sys
import urllib.robotparser
import urllib.request
import urllib.error
import uuid
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import collector


HERE = Path(__file__).resolve().parent
RETAIL_ROOT = HERE.parents[1]
DEFAULT_CONFIG = HERE / "sources.json"
DEFAULT_USER_AGENT = "BigDataResearch/1.0 (daily academic collector)"
STOP_STATUSES = {401, 403, 429}
VIETNAM_TIMEZONE = ZoneInfo("Asia/Ho_Chi_Minh")


def today_in_vietnam() -> str:
    return datetime.now(VIETNAM_TIMEZONE).date().isoformat()


def parse_day(value: str) -> str:
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise argparse.ArgumentTypeError("ngày phải có dạng YYYY-MM-DD") from exc


def load_config(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if value.get("schema_version") != 1 or not isinstance(value.get("sources"), dict):
        raise ValueError("sources.json không đúng schema_version=1")
    return value


def robots_allowed(robots_url: str, url: str, user_agent: str, cache: dict[str, urllib.robotparser.RobotFileParser]) -> bool:
    parser = cache.get(robots_url)
    if parser is None:
        parser = urllib.robotparser.RobotFileParser(robots_url)
        request = urllib.request.Request(robots_url, headers={"User-Agent": user_agent})
        with urllib.request.urlopen(request, timeout=25) as response:
            parser.parse(response.read().decode("utf-8").splitlines())
        cache[robots_url] = parser
    return parser.can_fetch(user_agent, url)


def run(args: argparse.Namespace, collect_fn=collector.collect, robots_fn=robots_allowed) -> dict:
    config = load_config(Path(args.config))
    selected = list(dict.fromkeys(args.source or config["sources"].keys()))
    unknown = sorted(set(selected) - set(config["sources"]))
    if unknown:
        raise ValueError(f"nguồn không có trong cấu hình: {', '.join(unknown)}")
    run_id = datetime.now().strftime("daily-%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
    summary = {"date": args.date, "run_id": run_id, "dry_run": args.dry_run, "sources": {}}
    robots_cache: dict[str, urllib.robotparser.RobotFileParser] = {}

    for source in selected:
        item = config["sources"][source]
        urls = item["urls"][: args.limit] if args.limit else item["urls"]
        status = {"configured": len(item["urls"]), "attempted": 0, "completed": 0, "duplicates": 0, "stopped_reason": None}
        summary["sources"][source] = status
        if args.dry_run:
            status["would_attempt"] = len(urls)
            continue
        output = RETAIL_ROOT / "data" / source / args.date / "daily.sqlite3"
        for entry in urls:
            url = entry["url"]
            try:
                allowed = robots_fn(item["robots_url"], url, args.user_agent, robots_cache)
            except urllib.error.HTTPError as exc:
                status["stopped_reason"] = f"robots_http_status:{exc.code}"
                break
            except Exception as exc:  # fail closed when robots cannot be checked
                status["stopped_reason"] = f"robots_check_failed:{type(exc).__name__}"
                break
            if not allowed:
                status["stopped_reason"] = "robots_disallowed"
                break
            status["attempted"] += 1
            collect_args = SimpleNamespace(
                output=str(output), source=source, market=item["market"], category=entry.get("category", "unknown"),
                url=url, fixture=None, slot=args.date, idempotency_key=f"{source}|{url}|{args.date}",
                run_id=run_id, max_attempts=1, timeout=args.timeout, user_agent=args.user_agent,
                min_interval=args.min_interval, max_redirects=0,
            )
            try:
                result = collect_fn(collect_args)
            except Exception as exc:
                status["stopped_reason"] = f"collector_error:{type(exc).__name__}"
                break
            if result.get("event") == "duplicate_skipped":
                status["duplicates"] += 1
                continue
            http_status = result.get("http_status")
            parser_errors = result.get("parser_errors") or []
            if http_status in STOP_STATUSES:
                status["stopped_reason"] = f"protected_http_status:{http_status}"
                break
            if http_status is None:
                status["stopped_reason"] = "network_error"
                break
            if http_status != 200:
                status["stopped_reason"] = f"http_status:{http_status}"
                break
            if "suspected_challenge_page" in parser_errors:
                status["stopped_reason"] = "suspected_challenge_page"
                break
            status["completed"] += 1
        collector.store_run_summary(output, run_id, {
            "date": args.date, "run_id": run_id, "source": source, **status,
        })
        status["database_file"] = str(output)
    return summary


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Cào hằng ngày các URL sản phẩm đã biết bằng một lệnh")
    result.add_argument("--date", type=parse_day, default=today_in_vietnam(), help="ngày dữ liệu YYYY-MM-DD; mặc định theo Asia/Ho_Chi_Minh")
    result.add_argument("--source", action="append", help="chỉ chạy nguồn này; lặp lại để chọn nhiều nguồn")
    result.add_argument("--config", default=str(DEFAULT_CONFIG))
    result.add_argument("--dry-run", action="store_true", help="chỉ kiểm tra kế hoạch, không gọi mạng và không ghi data")
    result.add_argument("--limit", type=int, help="giới hạn URL mỗi nguồn để thử nghiệm")
    result.add_argument("--min-interval", type=float, default=3.0)
    result.add_argument("--timeout", type=float, default=25.0)
    result.add_argument("--user-agent", default=DEFAULT_USER_AGENT)
    return result


def main() -> None:
    args = parser().parse_args()
    if args.limit is not None and args.limit <= 0:
        raise SystemExit("--limit phải lớn hơn 0")
    if args.min_interval < 2:
        raise SystemExit("--min-interval phải từ 2 giây")
    if args.timeout <= 0:
        raise SystemExit("--timeout phải lớn hơn 0")
    try:
        summary = run(args)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        if any(item.get("stopped_reason") for item in summary["sources"].values()):
            raise SystemExit(1)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
