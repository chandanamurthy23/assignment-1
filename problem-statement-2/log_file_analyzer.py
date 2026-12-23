#!/usr/bin/env python3
"""
Log File Analyzer (Problem Statement 2 - Objective 3)

Analyzes Apache/Nginx access logs (Common or Combined Log Format, plain or .gz)
and outputs a summarized report covering:
  - Total requests, unique IPs, total bytes transferred, malformed lines
  - HTTP status code distribution (including 4xx/5xx totals and exact 404 count)
  - Top 404-generating requested paths
  - Most requested pages/paths
  - IP addresses with the most requests
  - HTTP method distribution

Zero external dependencies (Python 3 standard library only).
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, TextIO

# Matches Apache/Nginx Common and Combined Log Formats.
LOG_PATTERN = re.compile(
    r'^(?P<ip>\S+)\s+'
    r'\S+\s+'
    r'\S+\s+'
    r'\[(?P<timestamp>[^\]]+)\]\s+'
    r'"(?P<request>[^"]*)"\s+'
    r'(?P<status>\d{3})\s+'
    r'(?P<size>\S+)'
    r'(?:\s+"(?P<referer>[^"]*)"\s+"(?P<user_agent>[^"]*)")?'
)


def open_log_file(path: Path) -> TextIO:
    """Open a plain-text or gzip-compressed log file."""
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return path.open("rt", encoding="utf-8", errors="replace")


def parse_request(request_str: str) -> tuple[str, str]:
    """Extract (method, path) from an HTTP request line."""
    parts = request_str.split()
    if len(parts) >= 2:
        method = parts[0]
        raw_path = parts[1]
        # Strip query string so identical pages aggregate together
        path = raw_path.split("?", 1)[0] or "/"
        return method, path
    return "INVALID", request_str or "-"


def analyze_log(file_path: Path, top_n: int = 10) -> dict[str, Any]:
    """Parse the access log and return structured summary statistics."""
    if not file_path.exists():
        raise FileNotFoundError(f"Log file not found: {file_path}")
    if top_n < 1:
        raise ValueError("--top must be a positive integer.")

    total_lines = 0
    parsed_requests = 0
    malformed_lines = 0
    total_bytes = 0

    status_counts: Counter[int] = Counter()
    status_class_counts: Counter[str] = Counter()
    method_counts: Counter[str] = Counter()
    path_counts: Counter[str] = Counter()
    ip_counts: Counter[str] = Counter()
    not_found_paths: Counter[str] = Counter()

    with open_log_file(file_path) as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue
            total_lines += 1

            match = LOG_PATTERN.match(line)
            if not match:
                malformed_lines += 1
                continue

            parsed_requests += 1
            ip = match.group("ip")
            status = int(match.group("status"))
            size_str = match.group("size")
            method, path = parse_request(match.group("request"))

            if size_str.isdigit():
                total_bytes += int(size_str)

            ip_counts[ip] += 1
            method_counts[method] += 1
            path_counts[path] += 1
            status_counts[status] += 1
            status_class_counts[f"{status // 100}xx"] += 1

            if status == 404:
                not_found_paths[path] += 1

    return {
        "log_file": str(file_path),
        "total_non_empty_lines": total_lines,
        "parsed_requests": parsed_requests,
        "malformed_lines": malformed_lines,
        "unique_ips": len(ip_counts),
        "total_bytes_transferred": total_bytes,
        "total_404_errors": status_counts.get(404, 0),
        "status_class_summary": dict(sorted(status_class_counts.items())),
        "status_code_breakdown": dict(sorted(status_counts.items())),
        "method_breakdown": dict(method_counts.most_common()),
        "top_requested_pages": [
            {"path": path, "count": count} for path, count in path_counts.most_common(top_n)
        ],
        "top_client_ips": [
            {"ip": ip, "count": count} for ip, count in ip_counts.most_common(top_n)
        ],
        "top_404_pages": [
            {"path": path, "count": count} for path, count in not_found_paths.most_common(top_n)
        ],
    }


def format_bytes(num_bytes: int) -> str:
    """Format byte counts into a human-readable string."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{num_bytes} B"


def format_text_report(summary: dict[str, Any], top_n: int) -> str:
    """Render the analysis summary as a readable text report."""
    lines = [
        "=" * 64,
        "WEB SERVER LOG ANALYSIS REPORT",
        "=" * 64,
        f"Log File              : {summary['log_file']}",
        f"Total Non-Empty Lines : {summary['total_non_empty_lines']}",
        f"Parsed Requests       : {summary['parsed_requests']}",
        f"Malformed Lines       : {summary['malformed_lines']}",
        f"Unique Client IPs     : {summary['unique_ips']}",
        f"Total Data Transferred: {format_bytes(summary['total_bytes_transferred'])}",
        f"Total 404 Errors      : {summary['total_404_errors']}",
        "",
        "Status Class Summary:",
    ]

    if summary["status_class_summary"]:
        for cls, count in summary["status_class_summary"].items():
            lines.append(f"  {cls:<6} : {count}")
    else:
        lines.append("  (none)")

    lines.append("")
    lines.append("Status Code Breakdown:")
    if summary["status_code_breakdown"]:
        for code, count in summary["status_code_breakdown"].items():
            lines.append(f"  {code:<6} : {count}")
    else:
        lines.append("  (none)")

    lines.append("")
    lines.append("HTTP Methods:")
    if summary["method_breakdown"]:
        for method, count in summary["method_breakdown"].items():
            lines.append(f"  {method:<8} : {count}")
    else:
        lines.append("  (none)")

    lines.append("")
    lines.append(f"Top {top_n} Requested Pages:")
    if summary["top_requested_pages"]:
        for idx, item in enumerate(summary["top_requested_pages"], start=1):
            lines.append(f"  {idx:>2}. {item['path']:<35} {item['count']:>6} requests")
    else:
        lines.append("  (none)")

    lines.append("")
    lines.append(f"Top {top_n} Client IP Addresses:")
    if summary["top_client_ips"]:
        for idx, item in enumerate(summary["top_client_ips"], start=1):
            lines.append(f"  {idx:>2}. {item['ip']:<35} {item['count']:>6} requests")
    else:
        lines.append("  (none)")

    lines.append("")
    lines.append(f"Top {top_n} Pages Returning 404:")
    if summary["top_404_pages"]:
        for idx, item in enumerate(summary["top_404_pages"], start=1):
            lines.append(f"  {idx:>2}. {item['path']:<35} {item['count']:>6} hits")
    else:
        lines.append("  (none)")

    lines.append("=" * 64)
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Analyze Apache/Nginx access logs and produce a summary report."
    )
    parser.add_argument("log_file", type=Path, help="Path to the access log file (.log or .gz).")
    parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="Number of top entries to show for pages, IPs, and 404 URLs (default: 10).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional file path to write the report.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        summary = analyze_log(args.log_file, top_n=args.top)
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.format == "json":
        output_text = json.dumps(summary, indent=2)
    else:
        output_text = format_text_report(summary, top_n=args.top)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output_text + "\n", encoding="utf-8")
        print(f"Report written to {args.output}")
    else:
        print(output_text)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
