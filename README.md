# Accuknox QA Trainee Practical Assessment

This repository contains my solutions for both problem statements in the Accuknox QA Trainee Practical Assessment:

- **Problem Statement 1:** Containerizing and deploying the [Wisecow](https://github.com/nyrahul/wisecow) app on Kubernetes with TLS and a GitHub Actions CI/CD pipeline.
- **Problem Statement 2:** Two Python 3 automation scripts in [problem-statement-2/](problem-statement-2/README.md) — **Log File Analyzer** and **Application Health Checker**.

---

## Problem Statement 1: Wisecow on Kubernetes

### Files
- `wisecow.sh` — Wisecow HTTP server running on port `4499`. Updated with LF line endings, proper HTTP/1.1 headers (`200 OK`, `Content-Type: text/html; charset=utf-8`, `Connection: close`), and signal cleanup for the `response` pipe.
- `Dockerfile` — Builds a slim `debian:bookworm-slim` image with `cowsay`, `fortune-mod`, and `netcat-openbsd`. Adds `/usr/games` to `PATH`, runs as a non-root user (`10001`), and includes a health check.
- `k8s/` — Kubernetes manifests:
  - `namespace.yaml` — `wisecow` namespace
  - `deployment.yaml` — 2 replicas with probes, resource limits, and non-root security settings
  - `service.yaml` — `ClusterIP` service (port `80` -> `4499`)
  - `ingress-tls.yaml` — NGINX Ingress redirecting HTTP to HTTPS using the `wisecow-tls` secret
  - `tls-selfsigned.yaml` — Optional `cert-manager` self-signed issuer and certificate for local testing
  - `cluster-issuer.yaml` — Optional `cert-manager` Let's Encrypt issuer for production domains
- `scripts/generate-local-tls.sh` — Creates a self-signed `wisecow-tls` secret using `openssl` (when not using `cert-manager`).
- `.github/workflows/ci-cd.yml` — Automated CI/CD workflow.

### 1. Run with Docker

```bash
docker build -t wisecow:local .
docker run --rm -p 4499:4499 wisecow:local
curl -i http://localhost:4499/
```

### 2. Deploy to Kubernetes with TLS

Requirements: a Kubernetes cluster (`minikube`, `kind`, `k3s`, or cloud), `kubectl`, and an NGINX Ingress Controller (for example on Minikube: `minikube addons enable ingress`).

Apply the base manifests (image is built automatically at `ghcr.io/chandanamurthy23/assignment-1:latest`):

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl rollout status -n wisecow deployment/wisecow
```

Choose one TLS option:

- **Self-signed with OpenSSL (no `cert-manager` needed):**
  ```bash
  bash scripts/generate-local-tls.sh
  kubectl apply -f k8s/ingress-tls.yaml
  ```
- **Self-signed with `cert-manager`:**
  ```bash
  kubectl apply -f k8s/tls-selfsigned.yaml
  kubectl apply -f k8s/ingress-tls.yaml
  ```
- **Let's Encrypt with `cert-manager`:** Replace `<YOUR_EMAIL>` in `k8s/cluster-issuer.yaml`, uncomment the `cluster-issuer` annotation in `k8s/ingress-tls.yaml`, set your domain, then apply both files.

For local testing, add `<INGRESS_IP> wisecow.local` to your hosts file and test HTTPS:

```bash
curl -kI https://wisecow.local/
```

Or test the service directly without Ingress:

```bash
kubectl port-forward -n wisecow svc/wisecow-service 8080:80
curl http://127.0.0.1:8080/
```

### 3. CI/CD Pipeline (GitHub Actions)

The workflow in `.github/workflows/ci-cd.yml` runs on every push or pull request to `main`:

1. **Lint & Validate:** Checks shell scripts with `shellcheck`, Dockerfile with `hadolint`, Kubernetes YAML files with `kubeconform`, and runs the Python unit tests for Problem Statement 2.
2. **Build, Test & Push:** Builds the Docker image, runs a quick HTTP smoke test on port `4499`, and pushes the tagged image (`<sha>`, branch name, and `latest`) to GitHub Container Registry (`ghcr.io`).
3. **Deploy (CD):** On pushes to `main`, if a base64-encoded `KUBE_CONFIG` secret is added under **Settings -> Secrets and variables -> Actions**, it applies the `k8s/` manifests, updates the deployment image to the new `<sha>` tag, and waits for rollout. If the secret is not set, this step skips cleanly.

---

## Problem Statement 2: Automation Scripts

Both scripts are written in Python 3 using only the standard library (see [problem-statement-2/README.md](problem-statement-2/README.md) for sample output and all flags):

1. **Log File Analyzer** (`problem-statement-2/log_file_analyzer.py`) — Parses Apache/Nginx logs (plain or `.gz`) and summarizes total requests, 404 errors, top requested pages, top client IPs, status codes, and bytes transferred.
   ```bash
   python problem-statement-2/log_file_analyzer.py problem-statement-2/sample_access.log --top 5
   ```
2. **Application Health Checker** (`problem-statement-2/app_health_checker.py`) — Checks one or more HTTP/HTTPS endpoints and reports whether each is `up` or `down` with status code and response time.
   ```bash
   python problem-statement-2/app_health_checker.py http://localhost:4499/
   ```
3. **Tests:**
   ```bash
   python -m unittest discover -s problem-statement-2/tests -v
   ```
