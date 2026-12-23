FROM debian:bookworm-slim

# Debian installs fortune and cowsay into /usr/games, which is not in the default PATH
ENV PATH="/usr/games:${PATH}" \
    DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        cowsay \
        fortune-mod \
        netcat-openbsd && \
    rm -rf /var/lib/apt/lists/*

# Create a dedicated non-root user and group with deterministic UID/GID
RUN groupadd --gid 10001 wisecow && \
    useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin wisecow

WORKDIR /app

# Copy application source, normalize line endings for safety, and set permissions
COPY wisecow.sh /app/wisecow.sh
RUN sed -i 's/\r$//' /app/wisecow.sh && \
    chmod 755 /app/wisecow.sh && \
    chown -R wisecow:wisecow /app

USER wisecow

EXPOSE 4499

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD bash -c "printf 'GET / HTTP/1.1\r\nHost: localhost\r\n\r\n' | nc -w 3 127.0.0.1 4499 | grep -q 'HTTP/1.1 200'" || exit 1

CMD ["./wisecow.sh"]
