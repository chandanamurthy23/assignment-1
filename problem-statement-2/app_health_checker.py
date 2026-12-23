#!/usr/bin/env python3
"""
Application Health Checker (Problem Statement 2 - Objective 4)

Checks the uptime/health of one or more HTTP/HTTPS endpoints by evaluating
HTTP status codes, response latency, and connection errors.

Classifies each application as:
  - 'up'   : reachable and returned an expected/healthy HTTP status code (default: 200-299)
  - 'down' : unreachable, timed out, TLS/DNS failure, or unhealthy status code

Exit codes:
  - 0 : all checked applications are 'up'
  - 1 : one or more applications are 'down'
  - 2 : invalid arguments or configuration error

Zero external dependencies (Python 3 standard library only).
"""

from __future__ import annotations

import argparse
import json
import logging
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Optional handler to disable automatic redirect following."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


def is_healthy_status(status_code: int, expected_codes: set[int] | None) -> bool:
    """Return True if status_code indicates the application is healthy."""
    if expected_codes is not None:
        return status_code in expected_codes
    return 200 <= status_code < 300


def check_url(
    url: str,
    timeout: float = 5.0,
    expected_codes: set[int] | None = None,
    follow_redirects: bool = True,
    insecure: bool = False,
    no_proxy: bool = False,
) -> dict[str, Any]:
    """Check a single URL and return its health status payload."""
    timestamp = datetime.now(timezone.utc).isoformat()
    handlers: list[urllib.request.BaseHandler] = []

    if no_proxy:
        handlers.append(urllib.request.ProxyHandler({}))

    if url.lower().startswith("https://"):
        context = ssl._create_unverified_context() if insecure else ssl.create_default_context()
        handlers.append(urllib.request.HTTPSHandler(context=context))

    if not follow_redirects:
        handlers.append(_NoRedirectHandler())

    opener = urllib.request.build_opener(*handlers)
    request = urllib.request.Request(
        url,
        method="GET",
        headers={"User-Agent": "AppHealthChecker/1.0"},
    )

    start = time.perf_counter()
    status_code: int | None = None
    reason = ""
    status = "down"

    try:
        with opener.open(request, timeout=timeout) as response:
            status_code = response.getcode()
            reason = getattr(response, "reason", "OK") or "OK"
            if is_healthy_status(status_code, expected_codes):
                status = "up"
            else:
                status = "down"
                reason = f"Unexpected HTTP status {status_code} ({reason})"
    except urllib.error.HTTPError as exc:
        status_code = exc.code
        reason = f"HTTP {exc.code}: {exc.reason}"
        if is_healthy_status(status_code, expected_codes):
            status = "up"
        else:
            status = "down"
    except urllib.error.URLError as exc:
        reason = f"Connection error: {exc.reason}"
        status = "down"
    except TimeoutError:
        reason = f"Request timed out after {timeout}s"
        status = "down"
    except ssl.SSLError as exc:
        reason = f"TLS/SSL error: {exc}"
        status = "down"
    except ValueError as exc:
        reason = f"Invalid URL: {exc}"
        status = "down"

    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    return {
        "timestamp": timestamp,
        "url": url,
        "status": status,
        "http_code": status_code,
        "latency_ms": latency_ms,
        "reason": reason,
    }


def load_urls(cli_urls: list[str], urls_file: Path | None) -> list[str]:
    """Collect URLs from CLI arguments and an optional text file."""
    urls: list[str] = list(cli_urls)
    if urls_file is not None:
        if not urls_file.exists():
            raise FileNotFoundError(f"URLs file not found: {urls_file}")
        for line in urls_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                urls.append(stripped)
    return urls


def parse_expected_codes(raw: str | None) -> set[int] | None:
    """Parse a comma-separated list of HTTP status codes."""
    if not raw:
        return None
    codes: set[int] = set()
    for token in raw.split(","):
        token = token.strip()
        if not token.isdigit():
            raise ValueError(f"Invalid HTTP status code: '{token}'")
        code = int(token)
        if not (100 <= code <= 599):
            raise ValueError(f"HTTP status code out of range (100-599): {code}")
        codes.add(code)
    return codes


def close_logger(logger: logging.Logger) -> None:
    """Flush and close all handlers attached to the logger."""
    for handler in list(logger.handlers):
        handler.flush()
        handler.close()
        logger.removeHandler(handler)


def configure_logger(log_file: Path | None) -> logging.Logger:
    logger = logging.getLogger("app_health_checker")
    logger.setLevel(logging.INFO)
    close_logger(logger)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(log_file, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    return logger


def format_result_line(result: dict[str, Any]) -> str:
    code_display = str(result["http_code"]) if result["http_code"] is not None else "N/A"
    return (
        f"[{result['timestamp']}] {result['status'].upper():<4} | "
        f"HTTP {code_display:<3} | {result['latency_ms']:>7.2f} ms | "
        f"{result['url']} | {result['reason']}"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Check application uptime and health via HTTP/HTTPS status codes."
    )
    parser.add_argument("urls", nargs="*", help="One or more application URLs to check.")
    parser.add_argument(
        "--urls-file",
        type=Path,
        default=None,
        help="Path to a file containing one URL per line ('#' comments allowed).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="Request timeout in seconds (default: 5.0).",
    )
    parser.add_argument(
        "--expected-status",
        type=str,
        default=None,
        help="Comma-separated healthy HTTP codes (default: any 2xx code).",
    )
    parser.add_argument(
        "--no-follow-redirects",
        action="store_true",
        help="Do not automatically follow HTTP 3xx redirects.",
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Skip TLS certificate verification (useful for self-signed local certs).",
    )
    parser.add_argument(
        "--no-proxy",
        action="store_true",
        help="Bypass HTTP_PROXY/HTTPS_PROXY environment variables.",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=0.0,
        help="Seconds to sleep between polling rounds (default: 0, run once).",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=1,
        help="Number of check rounds to run (0 = run forever, default: 1).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=None,
        help="Optional log file path to append health check results.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        urls = load_urls(args.urls, args.urls_file)
        if not urls:
            raise ValueError("Provide at least one URL as an argument or via --urls-file.")
        if args.timeout <= 0:
            raise ValueError("--timeout must be greater than 0.")
        if args.interval < 0:
            raise ValueError("--interval cannot be negative.")
        if args.count < 0:
            raise ValueError("--count cannot be negative.")
        expected_codes = parse_expected_codes(args.expected_status)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    logger = configure_logger(args.log_file)
    all_results: list[dict[str, Any]] = []
    any_down = False
    round_num = 0

    try:
        while args.count == 0 or round_num < args.count:
            round_num += 1
            round_results: list[dict[str, Any]] = []

            for url in urls:
                result = check_url(
                    url,
                    timeout=args.timeout,
                    expected_codes=expected_codes,
                    follow_redirects=not args.no_follow_redirects,
                    insecure=args.insecure,
                    no_proxy=args.no_proxy,
                )
                round_results.append(result)
                all_results.append(result)

                if result["status"] != "up":
                    any_down = True

                line = format_result_line(result)
                if args.log_file is not None:
                    logger.info(line)
                if args.format == "text":
                    print(line)

            if args.count == 0 or round_num < args.count:
                if args.interval > 0:
                    time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped by user.", file=sys.stderr)
    finally:
        close_logger(logger)

    if args.format == "json":
        summary = {
            "total_checks": len(all_results),
            "up_count": sum(1 for r in all_results if r["status"] == "up"),
            "down_count": sum(1 for r in all_results if r["status"] == "down"),
            "results": all_results,
        }
        print(json.dumps(summary, indent=2))

    return 1 if any_down else 0


if __name__ == "__main__":
    raise SystemExit(main())
