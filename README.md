<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/hero-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./docs/assets/hero-light.svg">
    <img src="./docs/assets/hero-dark.svg" alt="PulseHook API v0.2.0" width="880">
  </picture>
  <br><br>
  <a href="#architecture">Architecture</a> &nbsp;·&nbsp;
  <a href="#verified-metrics">Metrics</a> &nbsp;·&nbsp;
  <a href="#engineering-decisions">Engineering Decisions</a> &nbsp;·&nbsp;
  <a href="#quickstart">Quickstart</a> &nbsp;·&nbsp;
  <a href="#release-roadmap">Roadmap</a> &nbsp;·&nbsp;
  <a href="#credentials">Credentials</a>
  <br><br>
  <a href="https://github.com/DanielGodriNeto/pulsehook-api/actions/workflows/ci.yml"><img src="https://github.com/DanielGodriNeto/pulsehook-api/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
  <a href="https://github.com/DanielGodriNeto/pulsehook-api/releases/tag/v0.2.0"><img src="https://img.shields.io/badge/release-v0.2.0-e0a458?style=flat-square" alt="Release v0.2.0"></a>
  <img src="https://img.shields.io/badge/coverage-97.31%25-3fb950?style=flat-square" alt="Coverage 97.31%">
  <img src="https://img.shields.io/badge/mypy-strict%200%20errors-2f74b5?style=flat-square" alt="mypy strict">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-Pydantic%20v2-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/AWS-OIDC%20Keyless-FF9900?style=flat-square&logo=amazonaws&logoColor=white" alt="AWS OIDC">
  <img src="https://img.shields.io/badge/License-MIT-6e7781?style=flat-square" alt="MIT License">
</div>

## Overview

**PulseHook API** is a multi-container SaaS Tasks & Webhooks REST API built incrementally — **one verified course equals one tagged release in the same repository**.

Instead of building a throwaway `localhost` CRUD, this project starts with hardened containers, TLS termination, and keyless AWS OIDC (`v0.1.0`), then layers versioned REST contracts, dual pagination, RFC 9457 error handling, strict static typing, and automated contract fuzzing (`v0.2.0`).

---

## Architecture

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/architecture-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./docs/assets/architecture-light.svg">
    <img src="./docs/assets/architecture-dark.svg" alt="PulseHook API system architecture" width="880">
  </picture>
</div>

<details>
<summary><b>Interactive Swagger UI Preview (served over Nginx TLS 1.3 at <code>https://localhost/docs</code>)</b></summary>
<br>
<p align="center">
  <img src="./docs/assets/swagger-ui.png" alt="Swagger UI showing /healthz, /api/v1/tasks and /api/v1/webhooks" width="880">
</p>
</details>

---

## Verified Metrics

Every figure below was measured directly on the **`v0.2.0`** codebase and Docker Compose HTTPS stack:

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/terminal-checks-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./docs/assets/terminal-checks-light.svg">
    <img src="./docs/assets/terminal-checks-dark.svg" alt="Verified quality and contract checks" width="880">
  </picture>
</div>

| Quality Gate | Tooling | Measured Result |
| :--- | :--- | :--- |
| **Lint & Formatting** | `ruff check` + `ruff format --check` | **0** issues across 33 files |
| **Static Type Safety** | `mypy --strict` (`disallow_any_explicit = true`) | **0** errors across 30 files |
| **Unit, Integration & Fuzzing** | `pytest` + `pytest-cov` + `schemathesis` | **50/50** passed in 10.22s (**97.31%** branch+line coverage) |
| **Live HTTPS E2E Contract** | `newman` against Nginx TLS 1.3 Compose stack | **12/12** requests, **19/19** assertions, **7ms** avg latency |
| **Static AWS Credentials** | GitHub Actions OIDC (`id-token: write`) | **0** static `AWS_ACCESS_KEY_ID` secrets |

---

## Engineering Decisions

| Decision | Why This Choice (Trade-off vs. Common Default) |
| :--- | :--- |
| **Keyless OIDC (`STS`) over `AWS_ACCESS_KEY_ID`** | Static IAM keys in GitHub secrets never expire unless rotated manually. OIDC issues short-lived 1h credentials scoped strictly to `main` and `tags/v*` in [`infra/terraform/main.tf`](infra/terraform/main.tf). |
| **Dual Pagination (`cursor` + `offset`)** | Keyset cursor pagination (`Base64url(created_at, UUID)`) avoids `OFFSET` drift under concurrent writes and works deterministically with identical timestamps; `offset` remains supported via `?pagination=offset` for admin UIs. Combining both raises `400` RFC 9457. |
| **RFC 9457 (`application/problem+json`)** | Every `400`, `404`, `405`, `409`, `422`, and `500` shares one machine-readable `ProblemDetail` schema (`type`, `title`, `status`, `detail`, `instance`, `request_id`, `errors`) instead of mixing FastAPI default `{detail}` dicts. |
| **Domain `Protocol` Ports before Database (`v0.3`)** | Business state-machine rules and `TaskRepository`/`WebhookRepository` `Protocol`s sit in [`src/pulsehook/domain/`](src/pulsehook/domain/). Swapping in-memory storage for PostgreSQL 16 + SQLAlchemy 2.0 in `v0.3.0` touches zero route handlers. |
| **Property-Based OpenAPI Fuzzing (`Schemathesis`)** | Unit tests only check scenarios we think to write. Schemathesis v4 fuzzed every endpoint against `/openapi.json` and caught **4 real contract bugs** before release: missing RFC 9110 `Allow` header on `405`, Pydantic v2 coercing numeric `0` into `due_at` datetime, tag `maxLength` hidden from JSON Schema, and undocumented `400` on malformed JSON bodies. |

---

## Quickstart

### 1. Run Multi-Container HTTPS Stack (Docker Compose)

```bash
git clone https://github.com/DanielGodriNeto/pulsehook-api.git
cd pulsehook-api
docker compose up -d --build
```

Nginx automatically generates a local SAN TLS certificate on first boot (`DNS:localhost, IP:127.0.0.1`), redirects `:80` → `:443` (`301`), and proxies to the non-root read-only FastAPI container:

```bash
# Liveness & version
curl -sk https://localhost/healthz

# Create a task
curl -sk -X POST https://localhost/api/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{"title":"Verify OIDC trust policy","priority":"high","tags":["aws","security"]}'

# List tasks with cursor pagination (default) or offset pagination
curl -sk "https://localhost/api/v1/tasks?pagination=cursor&limit=10"
curl -sk "https://localhost/api/v1/tasks?pagination=offset&limit=10&offset=0"

# Trigger an invalid state transition -> RFC 9457 409 Conflict
# Swagger UI: https://localhost/docs
```

### 2. Run Full Local QA Suite (`uv`)

```bash
uv sync --python 3.12 --frozen
uv run ruff check . scripts
uv run mypy --strict src tests
uv run pytest --cov=pulsehook --cov-report=term-missing --cov-fail-under=80
```

Run live Newman contract assertions against the Compose HTTPS stack:

```bash
npx --yes newman run postman/pulsehook-api.postman_collection.json --env-var baseUrl=https://localhost --insecure
```

---

## API Surface (`v0.2.0`)

| Method | Path | Purpose | Responses |
| :---: | :--- | :--- | :--- |
| `GET` | `/healthz` | Service liveness, version & uptime | `200` |
| `POST` | `/api/v1/tasks` | Create task (`Location` header) | `201`, `400`, `422` |
| `GET` | `/api/v1/tasks` | List tasks (`cursor` or `offset`, filters: `status`, `priority`, `tag`, `q`) | `200`, `400`, `422` |
| `GET` | `/api/v1/tasks/{task_id}` | Fetch task by UUID | `200`, `404`, `422` |
| `PATCH` | `/api/v1/tasks/{task_id}` | Partial update & state-machine transition | `200`, `400`, `404`, `409`, `422` |
| `DELETE` | `/api/v1/tasks/{task_id}` | Delete task | `204`, `404`, `422` |
| `POST` | `/api/v1/webhooks` | Register webhook subscription (unique URL check) | `201`, `400`, `409`, `422` |
| `GET` | `/api/v1/webhooks` | List webhooks (`cursor` or `offset`, filters: `is_active`, `event`) | `200`, `400`, `422` |
| `GET` | `/api/v1/webhooks/{webhook_id}` | Fetch webhook by UUID | `200`, `404`, `422` |
| `PATCH` | `/api/v1/webhooks/{webhook_id}` | Update subscription & URL conflict check | `200`, `400`, `404`, `409`, `422` |
| `DELETE` | `/api/v1/webhooks/{webhook_id}` | Delete webhook subscription | `204`, `404`, `422` |
| `POST` | `/api/v1/webhooks/{webhook_id}/test-preview` | Dry-run canonical event payload preview | `200`, `404`, `422` |

---

## Release Roadmap

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/roadmap-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./docs/assets/roadmap-light.svg">
    <img src="./docs/assets/roadmap-dark.svg" alt="Incremental release roadmap v0.1 to v2.0" width="880">
  </picture>
</div>

| Release | Linked Course / Credential | Delivered Scope | Status |
| :---: | :--- | :--- | :---: |
| [`v0.1.0`](https://github.com/DanielGodriNeto/pulsehook-api/releases/tag/v0.1.0) | **AWS Cloud Essentials – Knowledge Badge** | Non-root Docker, Nginx TLS 1.3, `/healthz`, Terraform/CFN AWS Free Tier & OIDC CI | ✅ Released |
| [`v0.2.0`](https://github.com/DanielGodriNeto/pulsehook-api/releases/tag/v0.2.0) | **HackerRank REST API (Intermediate)** | `/api/v1` FastAPI + Pydantic v2, Dual Pagination, RFC 9457, `mypy --strict`, `97.31%` cov, Schemathesis & Newman | ✅ Released |
| `v0.3.0` | HackerRank SQL | PostgreSQL 16, SQLAlchemy 2.0 async, Alembic migrations & `EXPLAIN ANALYZE` | ⏳ Next |
| `v0.4.0`–`v2.0.0` | TAU Auth · System Design · Redis · AWS Serverless · LFS148 · LFD121 | JWT/Argon2/Stripe HMAC, Async Retries & `cProfile`, Redis Cache/Worker, Lambda, OTel/Grafana/Trivy, DLQ/STRIDE/SBOM | 📋 Planned |

---

## Credentials

- **AWS Cloud Essentials – Knowledge Badge** — Amazon Web Services (applied in `v0.1.0` OIDC IAM, S3, EC2/SSM Free Tier IaC)
- **REST API (Intermediate)** — HackerRank · Credential ID `3D53EE0041DD` · [Verify Certificate](https://www.hackerrank.com/certificates/3d53ee0041dd) (applied in `v0.2.0` pagination, contracts & error handling)

---

## License

MIT — see [`LICENSE`](LICENSE).
