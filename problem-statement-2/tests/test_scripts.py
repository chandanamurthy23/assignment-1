#!/usr/bin/env python3
"""Automated unit & integration tests for Problem Statement 2 scripts."""

from __future__ import annotations

import gzip
import http.server
import json
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import app_health_checker  # noqa: E402
import log_file_analyzer  # noqa: E402


class _MockHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
        elif self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/health")
            self.end_headers()
        elif self.path == "/missing":
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"not found")
        elif self.path == "/error":
            self.send_response(500)
            self.end_headers()
            self.wfile.write(b"boom")
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"<pre>wisecow</pre>")

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        # Silence server stdout during tests
        return


def _find_unused_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class TestLogFileAnalyzer(unittest.TestCase):
    def test_analyze_sample_log(self) -> None:
        sample_log = BASE_DIR / "sample_access.log"
        summary = log_file_analyzer.analyze_log(sample_log, top_n=3)

        self.assertEqual(summary["total_non_empty_lines"], 17)
        self.assertEqual(summary["parsed_requests"], 16)
        self.assertEqual(summary["malformed_lines"], 1)
        self.assertEqual(summary["unique_ips"], 5)
        self.assertEqual(summary["total_404_errors"], 5)
        self.assertEqual(summary["top_requested_pages"][0], {"path": "/", "count": 4})
        self.assertEqual(summary["top_client_ips"][0], {"ip": "203.0.113.10", "count": 6})
        self.assertEqual(summary["status_code_breakdown"][500], 1)
        self.assertEqual(summary["status_code_breakdown"][403], 1)
        self.assertEqual(summary["status_code_breakdown"][301], 1)

    def test_gzip_and_json_output(self) -> None:
        sample_log = BASE_DIR / "sample_access.log"
        with tempfile.TemporaryDirectory() as tmpdir:
            gz_path = Path(tmpdir) / "access.log.gz"
            out_path = Path(tmpdir) / "report.json"

            with sample_log.open("rb") as src, gzip.open(gz_path, "wb") as dst:
                dst.write(src.read())

            exit_code = log_file_analyzer.main(
                [str(gz_path), "--format", "json", "--top", "3", "--output", str(out_path)]
            )
            self.assertEqual(exit_code, 0)
            report = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(report["total_404_errors"], 5)
            self.assertEqual(report["parsed_requests"], 16)


class TestAppHealthChecker(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_healthy_endpoint_is_up(self) -> None:
        result = app_health_checker.check_url(f"{self.base_url}/health", no_proxy=True)
        self.assertEqual(result["status"], "up")
        self.assertEqual(result["http_code"], 200)

    def test_redirect_followed_is_up(self) -> None:
        result = app_health_checker.check_url(
            f"{self.base_url}/redirect", follow_redirects=True, no_proxy=True
        )
        self.assertEqual(result["status"], "up")
        self.assertEqual(result["http_code"], 200)

    def test_redirect_not_followed_is_down_by_default(self) -> None:
        result = app_health_checker.check_url(
            f"{self.base_url}/redirect", follow_redirects=False, no_proxy=True
        )
        self.assertEqual(result["status"], "down")
        self.assertEqual(result["http_code"], 302)

    def test_404_and_500_are_down(self) -> None:
        res_404 = app_health_checker.check_url(f"{self.base_url}/missing", no_proxy=True)
        res_500 = app_health_checker.check_url(f"{self.base_url}/error", no_proxy=True)
        self.assertEqual(res_404["status"], "down")
        self.assertEqual(res_404["http_code"], 404)
        self.assertEqual(res_500["status"], "down")
        self.assertEqual(res_500["http_code"], 500)

    def test_expected_status_override(self) -> None:
        res = app_health_checker.check_url(
            f"{self.base_url}/redirect",
            expected_codes={302},
            follow_redirects=False,
            no_proxy=True,
        )
        self.assertEqual(res["status"], "up")
        self.assertEqual(res["http_code"], 302)

    def test_unreachable_port_is_down(self) -> None:
        closed_port = _find_unused_port()
        res = app_health_checker.check_url(
            f"http://127.0.0.1:{closed_port}/", timeout=1.0, no_proxy=True
        )
        self.assertEqual(res["status"], "down")
        self.assertIsNone(res["http_code"])

    def test_cli_exit_codes_and_logfile(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "health.log"
            rc_up = app_health_checker.main(
                [f"{self.base_url}/health", "--no-proxy", "--log-file", str(log_path)]
            )
            rc_down = app_health_checker.main(
                [f"{self.base_url}/error", "--no-proxy", "--log-file", str(log_path)]
            )
            self.assertEqual(rc_up, 0)
            self.assertEqual(rc_down, 1)
            log_content = log_path.read_text(encoding="utf-8")
            self.assertIn("UP", log_content)
            self.assertIn("DOWN", log_content)


if __name__ == "__main__":
    unittest.main()
