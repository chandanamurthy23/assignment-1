#!/usr/bin/env bash
set -euo pipefail

# Generate a self-signed TLS certificate for wisecow.local and create
# the Kubernetes TLS Secret in the 'wisecow' namespace (no cert-manager required).

NAMESPACE="${NAMESPACE:-wisecow}"
SECRET_NAME="${SECRET_NAME:-wisecow-tls}"
HOST="${HOST:-wisecow.local}"
OUT_DIR="${OUT_DIR:-./certs}"

command -v openssl >/dev/null 2>&1 || {
  echo "Error: openssl is required but not installed." >&2
  exit 1
}

command -v kubectl >/dev/null 2>&1 || {
  echo "Error: kubectl is required but not installed." >&2
  exit 1
}

mkdir -p "$OUT_DIR"

echo "Generating self-signed TLS certificate for CN=$HOST..."
openssl req -x509 -nodes -days 365 \
  -newkey rsa:2048 \
  -keyout "$OUT_DIR/tls.key" \
  -out "$OUT_DIR/tls.crt" \
  -subj "/CN=${HOST}/O=Wisecow" \
  -addext "subjectAltName=DNS:${HOST}"

echo "Ensuring namespace '$NAMESPACE' exists..."
kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f -

echo "Creating/updating TLS secret '$SECRET_NAME' in namespace '$NAMESPACE'..."
kubectl create secret tls "$SECRET_NAME" \
  --cert="$OUT_DIR/tls.crt" \
  --key="$OUT_DIR/tls.key" \
  --namespace="$NAMESPACE" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "Done! TLS secret '$SECRET_NAME' is ready in namespace '$NAMESPACE'."
