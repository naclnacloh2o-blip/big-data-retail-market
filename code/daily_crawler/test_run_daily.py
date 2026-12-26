from __future__ import annotations

import json
import tempfile
import unittest
import urllib.error
from argparse import Namespace
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

import run_daily


def arguments(config: Path, **overrides) -> Namespace:
    values = {
        "date": "2026-11-03", "source": None, "config": str(config), "dry_run": False,
        "limit": None, "min_interval": 3.0, "timeout": 25.0, "user_agent": "test-agent",
    }
    values.update(overrides)
    return Namespace(**values)


class DailyRunnerTests(unittest.TestCase):
    def config(self, folder: Path, urls=None) -> Path:
        path = folder / "sources.json"
        path.write_text(json.dumps({
            "schema_version": 1,
            "sources": {
                "shop": {
                    "market": "VN", "host": "example.test", "robots_url": "https://example.test/robots.txt",
                    "urls": urls or [
                        {"url": "https://example.test/a?variant=1", "category": "smartphone"},
                        {"url": "https://example.test/b", "category": "laptop"},
                    ],
                }
            },
        }), encoding="utf-8")
        return path

    def test_dry_run_never_checks_robots_or_collects(self):
        with tempfile.TemporaryDirectory() as folder:
            config = self.config(Path(folder))
            collect = Mock()
            robots = Mock()
            result = run_daily.run(arguments(config, dry_run=True), collect, robots)
            self.assertEqual(result["sources"]["shop"]["would_attempt"], 2)
            collect.assert_not_called()
            robots.assert_not_called()

    def test_preserves_query_and_uses_daily_source_output(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            config = self.config(base)
            collect = Mock(return_value={"event": "request_complete", "http_status": 200, "parser_errors": []})
            with patch.object(run_daily, "RETAIL_ROOT", base):
                result = run_daily.run(arguments(config, limit=1), collect, Mock(return_value=True))
            call = collect.call_args.args[0]
            self.assertEqual(call.url, "https://example.test/a?variant=1")
            self.assertEqual(call.idempotency_key, "shop|https://example.test/a?variant=1|2026-11-03")
            self.assertEqual(Path(call.output), base / "data/shop/2026-11-03/daily.sqlite3")
            self.assertEqual(call.max_redirects, 0)
            self.assertEqual(result["sources"]["shop"]["completed"], 1)
            database = base / "data/shop/2026-11-03/daily.sqlite3"
            self.assertTrue(database.exists())
            self.assertEqual(result["sources"]["shop"]["database_file"], str(database))

    def test_protected_response_stops_remaining_urls(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            config = self.config(base)
            collect = Mock(return_value={"event": "request_complete", "http_status": 403, "parser_errors": []})
            with patch.object(run_daily, "RETAIL_ROOT", base):
                result = run_daily.run(arguments(config), collect, Mock(return_value=True))
            self.assertEqual(collect.call_count, 1)
            self.assertEqual(result["sources"]["shop"]["stopped_reason"], "protected_http_status:403")

    def test_challenge_and_network_failure_stop_source(self):
        cases = [
            ({"event": "request_complete", "http_status": 200, "parser_errors": ["suspected_challenge_page"]}, "suspected_challenge_page"),
            ({"event": "request_complete", "http_status": None, "parser_errors": []}, "network_error"),
        ]
        for response, expected in cases:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as folder:
                base = Path(folder)
                config = self.config(base)
                collect = Mock(return_value=response)
                with patch.object(run_daily, "RETAIL_ROOT", base):
                    result = run_daily.run(arguments(config), collect, Mock(return_value=True))
                self.assertEqual(collect.call_count, 1)
                self.assertEqual(result["sources"]["shop"]["stopped_reason"], expected)

    def test_robots_denial_stops_before_request(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            config = self.config(base)
            collect = Mock()
            with patch.object(run_daily, "RETAIL_ROOT", base):
                result = run_daily.run(arguments(config), collect, Mock(return_value=False))
            collect.assert_not_called()
            self.assertEqual(result["sources"]["shop"]["stopped_reason"], "robots_disallowed")

    def test_robots_http_failure_is_not_reported_as_disallow(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            config = self.config(base)
            error = urllib.error.HTTPError("https://example.test/robots.txt", 403, "Forbidden", {}, None)
            collect = Mock()
            with patch.object(run_daily, "RETAIL_ROOT", base), patch.object(run_daily.urllib.request, "urlopen", side_effect=error):
                result = run_daily.run(arguments(config), collect)
            collect.assert_not_called()
            self.assertEqual(result["sources"]["shop"]["stopped_reason"], "robots_http_status:403")

    def test_default_date_uses_vietnam_timezone(self):
        class FakeDatetime:
            @classmethod
            def now(cls, timezone):
                self.assertEqual(timezone.key, "Asia/Ho_Chi_Minh")
                return datetime(2026, 11, 4, 0, 5, tzinfo=timezone)

        with patch.object(run_daily, "datetime", FakeDatetime):
            self.assertEqual(run_daily.parser().parse_args([]).date, "2026-11-04")

    def test_main_exits_nonzero_when_a_source_stops(self):
        parsed = arguments(Path("unused.json"), dry_run=True)
        summary = {"sources": {"shop": {"stopped_reason": "network_error"}}}
        with patch.object(run_daily, "parser") as parser_mock, patch.object(run_daily, "run", return_value=summary):
            parser_mock.return_value.parse_args.return_value = parsed
            with self.assertRaises(SystemExit) as raised:
                run_daily.main()
        self.assertEqual(raised.exception.code, 1)

    def test_main_returns_normally_when_no_source_stops(self):
        parsed = arguments(Path("unused.json"), dry_run=True)
        summary = {"sources": {"shop": {"stopped_reason": None}}}
        with patch.object(run_daily, "parser") as parser_mock, patch.object(run_daily, "run", return_value=summary):
            parser_mock.return_value.parse_args.return_value = parsed
            self.assertIsNone(run_daily.main())


if __name__ == "__main__":
    unittest.main()
