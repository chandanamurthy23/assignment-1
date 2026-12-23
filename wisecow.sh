#!/usr/bin/env bash
set -uo pipefail

SRVPORT="${SRVPORT:-4499}"

prerequisites() {
	if ! command -v cowsay >/dev/null 2>&1 ||
		! command -v fortune >/dev/null 2>&1 ||
		! command -v nc >/dev/null 2>&1; then
		echo "Install prerequisites (cowsay, fortune-mod, netcat-openbsd)." >&2
		exit 1
	fi
}

build_response() {
	local mod body content_length
	mod=$(fortune 2>/dev/null || echo "Keep calm and ship code!")
	body="<pre>$(printf '%s\n' "$mod" | cowsay)</pre>"
	content_length=$(printf '%s\n' "$body" | wc -c | tr -d ' ')

	printf 'HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: %s\r\nConnection: close\r\n\r\n%s\n' \
		"$content_length" "$body"
}

main() {
	trap 'exit 0' INT TERM
	prerequisites
	echo "Wisdom served on port=$SRVPORT..."

	while true; do
		build_response | nc -l -q 1 "$SRVPORT" >/dev/null
		sleep 0.01
	done
}

main
