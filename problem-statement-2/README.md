# Problem Statement 2 — Automation Scripts (Python 3)

Per the assessment instructions (*"choose any two objectives from the list below and attempt to achieve them using either Bash or Python"*), this folder implements **Objective 3** and **Objective 4** using dependency-free Python 3 (standard library only — runs identically on Linux, macOS, and Windows):

1. **Objective 3 — Log File Analyzer**: [`log_file_analyzer.py`](./log_file_analyzer.py)
2. **Objective 4 — Application Health Checker**: [`app_health_checker.py`](./app_health_checker.py)

## 1. Log File Analyzer (`log_file_analyzer.py`)

Parses Apache/Nginx Common or Combined Log Format access logs (plain text or `.gz`) and summarizes:
- Total non-empty lines, parsed requests, malformed lines, unique client IPs, total bytes transferred
- Exact **404 error count** and top paths returning `404`
- HTTP status class (`2xx`/`3xx`/`4xx`/`5xx`), status code, and HTTP method breakdowns
- **Most requested pages/paths** (query strings stripped to aggregate cleanly)
- **IP addresses with the most requests**

### Usage

```bash
# Text report to console
python log_file_analyzer.py sample_access.log --top 5

# JSON report saved to a file (also supports .gz logs)
python log_file_analyzer.py /var/log/nginx/access.log.gz --format json --output report.json
```

### Verified Sample Output (`sample_access.log`)

```text
================================================================
WEB SERVER LOG ANALYSIS REPORT
================================================================
Log File              : sample_access.log
Total Non-Empty Lines : 17
Parsed Requests       : 16
Malformed Lines       : 1
Unique Client IPs     : 5
Total Data Transferred: 8.61 KB
Total 404 Errors      : 5

Status Class Summary:
  2xx    : 8
  3xx    : 1
  4xx    : 6
  5xx    : 1

Status Code Breakdown:
  200    : 8
  301    : 1
  403    : 1
  404    : 5
  500    : 1

HTTP Methods:
  GET      : 15
  POST     : 1

Top 5 Requested Pages:
   1. /                                        4 requests
   2. /about                                   2 requests
   3. /api/wisdom                              2 requests
   4. /missing-page                            2 requests
   5. /wp-login.php                            2 requests

Top 5 Client IP Addresses:
   1. 203.0.113.10                             6 requests
   2. 198.51.100.22                            4 requests
   3. 192.0.2.99                               3 requests
   4. 192.0.2.5                                2 requests
   5. 203.0.113.45                             1 requests

Top 5 Pages Returning 404:
   1. /missing-page                            2 hits
   2. /wp-login.php                            2 hits
   3. /favicon.ico                             1 hits
================================================================
```

## 2. Application Health Checker (`app_health_checker.py`)

Checks HTTP/HTTPS endpoints and reports whether each application is **`up`** (default: `200–299` status code) or **`down`** (`4xx`/`5xx`/unexpected status, timeout, TLS error, DNS error, or connection refused), along with response latency in milliseconds.

### Exit Codes
- `0` — all checked applications are `up`
- `1` — one or more applications are `down`
- `2` — invalid arguments or missing URL file

### Usage

```bash
# Single check against Wisecow or any URL
python app_health_checker.py http://localhost:4499/

# Self-signed TLS endpoint + log file + JSON output
python app_health_checker.py https://wisecow.local/ --insecure --format json --log-file health.log

# Continuous polling (every 10s, 5 rounds) from a URLs file
python app_health_checker.py --urls-file urls.txt --interval 10 --count 5

# Bypass HTTP_PROXY / HTTPS_PROXY environment variables for local checks
python app_health_checker.py http://127.0.0.1:4499/ --no-proxy
```

## 3. Running Automated Tests

```bash
python -m unittest discover -s tests -v
```
