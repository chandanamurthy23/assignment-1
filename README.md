# Wisecow — Containerization, Kubernetes Deployment, CI/CD & TLS

This repository contains the complete solution for **both Problem Statement 1 and Problem Statement 2** of the **Accuknox QA Trainee Practical Assessment**:
- **Problem Statement 1:** Containerizing and deploying the [Wisecow](https://github.com/nyrahul/wisecow) web application on Kubernetes with an automated GitHub Actions CI/CD pipeline and TLS support.
- **Problem Statement 2:** Two Python 3 automation scripts in [`problem-statement-2/`](./problem-statement-2/README.md) (Objective 3: **Log File Analyzer** and Objective 4: **Application Health Checker**).

## Repository Layout

```text
wisecow/
├── wisecow.sh                      # Cow wisdom HTTP server (port 4499)
├── Dockerfile                      # Slim Debian container running as non-root (UID 10001)
├── .dockerignore                   # Excludes VCS, manifests, docs, and scripts from build context
├── .gitattributes                  # Forces LF line endings for shell scripts, YAML, and Dockerfile
├── .gitignore                      # Ignores generated TLS certificates/keys and temp files
├── k8s/
│   ├── namespace.yaml              # Dedicated 'wisecow' namespace
│   ├── deployment.yaml             # 2-replica Deployment with probes, limits, and securityContext
│   ├── service.yaml                # ClusterIP Service (port 80 -> container port 4499)
│   ├── ingress-tls.yaml            # NGINX Ingress enforcing HTTPS redirect via TLS secret
│   ├── tls-selfsigned.yaml         # Optional cert-manager self-signed Issuer + Certificate (local)
│   └── cluster-issuer.yaml         # Optional cert-manager Let's Encrypt ClusterIssuer (production)
├── scripts/
│   └── generate-local-tls.sh       # OpenSSL helper to create 'wisecow-tls' secret without cert-manager
├── problem-statement-2/            # Problem Statement 2 Python scripts & tests
│   ├── log_file_analyzer.py        # Objective 3: Apache/Nginx Log File Analyzer
│   ├── app_health_checker.py       # Objective 4: HTTP/HTTPS Application Health Checker
│   ├── sample_access.log           # Sample access log for testing
│   ├── tests/test_scripts.py       # Automated unittest suite (9 tests)
│   └── README.md                   # Usage guide & verified sample output
└── .github/
    └── workflows/
        └── ci-cd.yml               # Lint/validate, build & smoke-test, push to GHCR, CD to K8s
```

### Notable Improvements Over Upstream `wisecow.sh`
- Normalized line endings to **LF** so the container never fails with `bash\r` errors when checked out on Windows.
- Added standard HTTP/1.1 response headers (`HTTP/1.1 200 OK`, `Content-Type: text/html; charset=utf-8`, `Connection: close`) so modern browsers, `curl`, and NGINX Ingress parse responses cleanly.
- Added `INT`/`TERM` signal trapping to clean up the named pipe (`response`) on pod shutdown.

## 1. Run Locally with Docker

```bash
docker build -t wisecow:local .
docker run --rm -p 4499:4499 wisecow:local
```

Test it:

```bash
curl -i http://localhost:4499/
```

> **Note:** Debian installs `fortune` and `cowsay` into `/usr/games`, so the `Dockerfile` adds `/usr/games` to `PATH` and installs `netcat-openbsd` (which supports `nc -lN`).

## 2. Deploy to Kubernetes (with TLS)

### Prerequisites
- A Kubernetes cluster (`minikube`, `kind`, `k3s`, AKS, EKS, or GKE)
- `kubectl` configured for your cluster
- NGINX Ingress Controller installed (e.g., on Minikube: `minikube addons enable ingress`)

### Step A — Update Image Name (if deploying manually)
Image built and published automatically by GitHub Actions:

```yaml
image: ghcr.io/chandanamurthy23/assignment-1:latest
```

### Step B — Apply Core Manifests

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl rollout status -n wisecow deployment/wisecow
```

### Step C — Configure TLS (Choose One Option)

#### Option 1: Quick Self-Signed TLS Secret via OpenSSL (No cert-manager required)
```bash
bash scripts/generate-local-tls.sh
kubectl apply -f k8s/ingress-tls.yaml
```

#### Option 2: Local Self-Signed TLS via cert-manager
```bash
kubectl apply -f k8s/tls-selfsigned.yaml
kubectl apply -f k8s/ingress-tls.yaml
```

#### Option 3: Production Let's Encrypt TLS via cert-manager
1. Replace `<YOUR_EMAIL>` in `k8s/cluster-issuer.yaml`.
2. Uncomment `cert-manager.io/cluster-issuer: "letsencrypt-prod"` in `k8s/ingress-tls.yaml` and replace `wisecow.local` with your real domain.
3. Apply:
   ```bash
   kubectl apply -f k8s/cluster-issuer.yaml
   kubectl apply -f k8s/ingress-tls.yaml
   ```

### Step D — Access the Application Over HTTPS

For local testing, map `wisecow.local` to your Ingress IP in `/etc/hosts` (or `C:\Windows\System32\drivers\etc\hosts`):

```text
<INGRESS_IP> wisecow.local
```

Then verify TLS communication (use `-k` for self-signed certs):

```bash
curl -kI https://wisecow.local/
curl -k https://wisecow.local/
```

Without Ingress, you can still inspect the service directly:

```bash
kubectl port-forward -n wisecow svc/wisecow-service 8080:80
curl http://127.0.0.1:8080/
```

## 3. GitHub Actions CI/CD Pipeline

Workflow file: `.github/workflows/ci-cd.yml`

| Stage | Trigger | What It Does |
| --- | --- | --- |
| `lint-and-validate` | Push / PR to `main` or `master` | Runs `shellcheck`, `hadolint`, and `kubeconform` against `k8s/` |
| `build-and-push` | After lint passes | Builds the image, runs a live container **smoke test** on port `4499`, and pushes tagged images (`<sha>`, branch, `latest`) to **GHCR** using the built-in `GITHUB_TOKEN` (no extra registry secrets needed) |
| `deploy` *(CD Challenge Goal)* | Push to `main` / `master` | Automatically applies Kubernetes manifests, injects the freshly built `<sha>` image tag, and waits for rollout completion when `secrets.KUBE_CONFIG` is configured |

### Enabling Automated Continuous Deployment (Optional)
1. Base64-encode your kubeconfig:
   ```bash
   base64 -w 0 ~/.kube/config
   ```
2. In your GitHub repository: **Settings → Secrets and variables → Actions → New repository secret**
   - Name: `KUBE_CONFIG`
   - Value: the base64-encoded kubeconfig string.
3. If `KUBE_CONFIG` is not set, the `deploy` job skips gracefully with a notice so CI never breaks before a cluster is connected.

## 4. Pushing to Your Own GitHub Repository

```bash
git remote rename origin upstream
git remote add origin https://github.com/<YOUR_USERNAME>/wisecow.git
git add .
git commit -m "Add Dockerfile, K8s manifests, TLS config, and GitHub Actions CI/CD"
git push -u origin main
```

> **Note on Visibility:** The assessment PDF lists *"A private GitHub repository"* under *Expected Artifacts*, and *"The GitHub repository should be set to public"* under *Access Control* (while the upstream repo README asks for private with access granted to `nyrahul`). Confirm with the evaluator before submitting which visibility they prefer.
