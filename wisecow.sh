#!/usr/bin/env bash

SRVPORT=4499
RSPFILE=response

rm -f "$RSPFILE"
mkfifo "$RSPFILE"

get_api() {
	read -r line
	echo "$line"
}

handleRequest() {
    # 1) Process the request
	get_api
	mod=$(fortune)
	body="<pre>$(cowsay "$mod")</pre>"

	printf 'HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nConnection: close\r\n\r\n%s\n' "$body" > "$RSPFILE"
}

prerequisites() {
	if ! command -v cowsay >/dev/null 2>&1 ||
		! command -v fortune >/dev/null 2>&1 ||
		! command -v nc >/dev/null 2>&1; then
		echo "Install prerequisites (cowsay, fortune-mod, netcat-openbsd)."
		exit 1
	fi
}

cleanup() {
	rm -f "$RSPFILE"
}

main() {
	trap 'cleanup; exit 0' INT TERM EXIT
	prerequisites
	echo "Wisdom served on port=$SRVPORT..."

	while true; do
		cat "$RSPFILE" | nc -lN "$SRVPORT" | handleRequest
		sleep 0.01
	done
}

main
