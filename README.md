<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/hero-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./docs/assets/hero-light.svg">
    <img src="./docs/assets/hero-dark.svg" alt="PulseHook API v0.1.0 banner" width="880">
  </picture>
  <br><br>
  <img src="https://img.shields.io/badge/release-v0.1.0-e0a458?style=flat-square" alt="Release v0.1.0">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-0.165-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/Nginx-TLS_1.3-009639?style=flat-square&logo=nginx&logoColor=white" alt="Nginx TLS 1.3">
  <img src="https://img.shields.io/badge/AWS-OIDC_Keyless-FF9900?style=flat-square&logo=amazonaws&logoColor=white" alt="AWS OIDC">
  <img src="https://img.shields.io/badge/License-MIT-2f74b5?style=flat-square" alt="MIT License">
</div>

## Overview (`v0.1.0` — Cloud Foundation)

`pulsehook-api` is an incremental production-oriented SaaS Tasks & Webhooks API built release by release.
Release **`v0.1.0`** establishes the hardened container runtime, TLS reverse proxy, and keyless AWS OIDC deployment pipeline.

## Infrastructure Architecture

```mermaid
flowchart LR
    Client["Client / curl"] -->|":80 HTTP -> 301"| Nginx["Nginx 1.27 (TLS 1.3 + Security Headers)"]
    Client -->|":443 HTTPS"| Nginx
    Nginx -->|"proxy_pass http://api:8000"| API["FastAPI (non-root, read-only FS)"]
    API --> Health["GET /healthz"]

    GH["GitHub Actions"] -->|"OIDC JWT"| STS["AWS STS"]
    STS -->|"Temp Role Credentials"| S3["Private S3 Bucket (AES256)"]
    GH -.->|"Optional Free Tier Host"| EC2["EC2 t3.micro (SSM, no SSH)"]
```

## Quickstart (Docker Compose + HTTPS)

```bash
docker compose up -d --build
curl -sk https://localhost/healthz
```

Expected response:

```json
{
  "status": "ok",
  "service": "pulsehook-api",
  "version": "0.1.0",
  "environment": "production",
  "uptime_seconds": 1.24,
  "timestamp": "2026-12-08T16:00:00Z"
}
```

Verify HTTP → HTTPS redirect (`301`):

```bash
curl -sI http://localhost/healthz
```

## Local Development (`uv`)

```bash
uv sync --python 3.12 --frozen
uv run ruff check . scripts
uv run pytest -v
```

## AWS Free Tier & Keyless CI (OIDC)

Static `AWS_ACCESS_KEY_ID` secrets are intentionally omitted.
Provision the private S3 bucket, optional Free Tier EC2 host, and scoped IAM OIDC role via [`infra/terraform/`](infra/terraform/main.tf) or [`infra/cloudformation/oidc-s3-free-tier.yaml`](infra/cloudformation/oidc-s3-free-tier.yaml), then set `AWS_ROLE_ARN` in repository secrets. See [`infra/README.md`](infra/README.md).

## Incremental Release Roadmap

| Release | Scope | Status |
| :---: | :--- | :---: |
| `v0.1.0` | Docker multi-stage non-root, Nginx TLS 1.3, `/healthz`, AWS IaC & OIDC CI | ✅ Released |
| `v0.2.0` | `/api/v1` REST API, Dual Pagination, RFC 9457, `mypy --strict`, `pytest-cov`, Contract Tests | ⏳ Next |
| `v0.3.0+` | PostgreSQL 16 + SQLAlchemy 2.0 + Alembic, Auth/HMAC, Redis, Observability & AppSec | 📋 Planned |
