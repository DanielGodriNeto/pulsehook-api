<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/hero-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./docs/assets/hero-light.svg">
    <img src="./docs/assets/hero-dark.svg" alt="PulseHook API v0.3.0" width="880">
  </picture>
  <br><br>
  <a href="#architecture">Architecture</a> &nbsp;·&nbsp;
  <a href="#verified-metrics">Metrics</a> &nbsp;·&nbsp;
  <a href="#sql-performance">SQL Performance</a> &nbsp;·&nbsp;
  <a href="#engineering-decisions">Engineering Decisions</a> &nbsp;·&nbsp;
  <a href="#quickstart">Quickstart</a> &nbsp;·&nbsp;
  <a href="#release-roadmap">Roadmap</a> &nbsp;·&nbsp;
  <a href="#credentials">Credentials</a>
  <br><br>
  <a href="https://github.com/DanielGodriNeto/pulsehook-api/actions/workflows/ci.yml"><img src="https://github.com/DanielGodriNeto/pulsehook-api/actions/workflows/ci.yml/badge.svg" alt="CI Status"></a>
  <a href="https://github.com/DanielGodriNeto/pulsehook-api/releases/tag/v0.3.0"><img src="https://img.shields.io/badge/release-v0.3.0-e0a458?style=flat-square" alt="Release v0.3.0"></a>
  <img src="https://img.shields.io/badge/coverage-92.37%25-3fb950?style=flat-square" alt="Coverage 92.37%">
  <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 16">
  <img src="https://img.shields.io/badge/mypy-strict%200%20errors-2f74b5?style=flat-square" alt="mypy strict">
  <img src="https://img.shields.io/badge/FastAPI-SQLAlchemy%202.0-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI + SQLAlchemy 2.0">
  <img src="https://img.shields.io/badge/AWS-OIDC%20Keyless-FF9900?style=flat-square&logo=amazonaws&logoColor=white" alt="AWS OIDC">
  <img src="https://img.shields.io/badge/License-MIT-6e7781?style=flat-square" alt="MIT License">
</div>

## Overview

**PulseHook API** is a multi-container SaaS Tasks & Webhooks REST API built incrementally — **one verified course equals one tagged release in the same repository**.

- **`v0.1.0` (Cloud Foundation):** Non-root `Dockerfile`, Nginx TLS 1.3 reverse proxy, `/healthz`, Terraform/CloudFormation AWS Free Tier IaC & keyless GitHub OIDC CI.
- **`v0.2.0` (REST Contract):** Versioned `/api/v1` endpoints, dual cursor/offset pagination, RFC 9457 `application/problem+json` errors, `mypy --strict`, and Schemathesis + Newman contract suites.
- **`v0.3.0` (Real Persistence & SQL Performance):** **PostgreSQL 16** with persistent Docker volume, **SQLAlchemy 2.0 async + `asyncpg`** swapping in behind the existing `Protocol` ports without changing any route contract, **Alembic** migrations verified on scratch DBs in CI, **2 SQL analytics endpoints** using CTEs & Window Functions, and a reproducible 50,000-row **`EXPLAIN (ANALYZE, BUFFERS)`** benchmark.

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
<summary><b>Interactive Swagger UI Preview (14 routes served over Nginx TLS 1.3 at <code>https://localhost/docs</code>)</b></summary>
<br>
<p align="center">
  <img src="./docs/assets/swagger-ui.png" alt="Swagger UI showing /healthz, /api/v1/tasks, /api/v1/webhooks and /api/v1/analytics/*" width="880">
</p>
</details>

---

## Verified Metrics

Every figure below was measured directly against **`v0.3.0`** running with **PostgreSQL 16** (`postgres:16-alpine`):

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./docs/assets/terminal-checks-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="./docs/assets/terminal-checks-light.svg">
    <img src="./docs/assets/terminal-checks-dark.svg" alt="Verified quality and contract checks" width="880">
  </picture>
</div>

| Quality Gate | Tooling | Measured Result |
| :--- | :--- | :--- |
| **Lint & Formatting** | `ruff check` + `ruff format --check` | **0** issues across 44 files (`src`, `tests`, `scripts`, `alembic`) |
| **Static Type Safety** | `mypy --strict` (`disallow_any_explicit = true`) | **0** errors across 37 files |
| **Unit, Postgres & Fuzzing** | `pytest` + `pytest-cov` + `schemathesis` vs PG16 | **56/56** passed (**92.37%** branch+line coverage) |
| **Alembic Migrations** | `upgrade head -> downgrade base -> upgrade head` | Clean round-trip from zero in CI |
| **Live HTTPS E2E Contract** | `newman` against Compose (PG16 + API + Nginx TLS 1.3) | **14/14** requests, **23/23** assertions, **14ms** avg latency |
| **Static AWS Credentials** | GitHub Actions OIDC (`id-token: write`) | **0** static `AWS_ACCESS_KEY_ID` secrets |

---

## SQL Performance (`EXPLAIN ANALYZE`)

Full execution plans from a 50,000-row PostgreSQL 16 benchmark are documented in [`docs/sql-explain.md`](docs/sql-explain.md) and reproducible via [`scripts/benchmark_explain.py`](scripts/benchmark_explain.py):

| Query Workload (50,000 rows) | Before Indexes | After Composite Indexes | Shared Buffers | Execution Time | Speedup |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **Keyset cursor + `status = 'pending'`** (`LIMIT 21`) | `Seq Scan` + `top-N heapsort` | `Index Scan` (`ix_tasks_created_id_desc`) | `1,180` -> `5` | `6.012 ms` -> `0.053 ms` | **113.4x** |
| **Array tag containment `tags @> '{security}'`** (`LIMIT 20`) | `Seq Scan` + `top-N heapsort` | `Index Scan` (`ix_tasks_created_id_desc`) | `1,180` -> `5` | `9.158 ms` -> `0.047 ms` | **194.9x** |
| **CTE + Window Functions (`SUM() OVER`, `RANK() OVER`)** | `Seq Scan` + `HashAggregate` | `WindowAgg` (full 50k rows) | `1,180` | `11.036 ms` | — |

---

## Engineering Decisions

| Decision | Why This Choice (Trade-off vs. Common Default) |
| :--- | :--- |
| **Swapping In-Memory for PostgreSQL 16 behind `Protocol`s** | Because `v0.2.0` isolated domain rules and `TaskRepository`/`WebhookRepository` `Protocol`s, `v0.3.0` plugged in SQLAlchemy 2.0 async + `asyncpg` with zero breaking changes to `/api/v1/tasks` or `/api/v1/webhooks`. |
| **SQL Keyset Pagination `(created_at, id) < ($1, $2)`** | Executed directly inside PostgreSQL using `ix_tasks_created_id_desc` (`5` buffers, `0.053 ms`) instead of `OFFSET`, which degrades linearly as table depth grows. |
| **Dedicated `/api/v1/analytics/*` Routes** | Placing analytics under `/api/v1/analytics/tasks` and `/api/v1/analytics/webhooks` prevents dynamic `/{task_id}` UUID path collision when clients send unsupported methods (`405 Method Not Allowed` with `Allow: GET` instead of `422`). |
| **`NullPool` in `environment="test"`** | Prevents `asyncpg` `Future attached to a different loop` errors across per-test `pytest-asyncio` event loops while keeping `pool_size=5` in production and Compose. |
| **OpenAPI Schema Parity with PostgreSQL Types** | Schemathesis v4 against live PostgreSQL 16 caught two subtle mismatches: `HttpUrl` default `maxLength: 2083` overflowing `VARCHAR(512)` and Unicode `\\u0085`/`\\x00` payloads; both were constrained in [`src/pulsehook/api/v1/schemas.py`](src/pulsehook/api/v1/schemas.py). |

---

## Quickstart

### 1. Run Multi-Container Stack (PostgreSQL 16 + Alembic + FastAPI + Nginx HTTPS)

```bash
git clone https://github.com/DanielGodriNeto/pulsehook-api.git
cd pulsehook-api
docker compose up -d --build
```

Startup waits for `postgres:16-alpine` (`pg_isready`), runs `alembic upgrade head`, starts the read-only non-root API, and terminates TLS 1.3 at Nginx:

```bash
# Liveness & version
curl -sk https://localhost/healthz

# Create a task (persisted in PostgreSQL 16)
curl -sk -X POST https://localhost/api/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{"title":"Tune keyset index","priority":"high","tags":["sql","postgres"]}'

# Query SQL CTE & Window Function analytics
curl -sk https://localhost/api/v1/analytics/tasks
curl -sk https://localhost/api/v1/analytics/webhooks

# Swagger UI: https://localhost/docs
```

### 2. Run Full Local QA Suite & 50k Benchmark (`uv`)

```bash
uv sync --python 3.12 --frozen
docker compose up -d postgres --wait
$env:DATABASE_URL="postgresql+asyncpg://pulsehook:pulsehook@localhost:5432/pulsehook"  # export DATABASE_URL=... on Linux/macOS
uv run alembic upgrade head
uv run ruff check . scripts alembic
uv run mypy --strict src tests
uv run pytest --cov=pulsehook --cov-report=term-missing --cov-fail-under=80
uv run python scripts/benchmark_explain.py
```

Run live Newman contract assertions against the Compose HTTPS stack:

```bash
npx --yes newman run postman/pulsehook-api.postman_collection.json --env-var baseUrl=https://localhost --insecure
```

---

## API Surface (`v0.3.0`)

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
| `GET` | `/api/v1/analytics/tasks` | Aggregated task metrics via CTEs & `RANK()` | `200` |
| `GET` | `/api/v1/analytics/webhooks` | Aggregated webhook event metrics via `UNNEST` + `DENSE_RANK()` | `200` |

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
| [`v0.2.0`](https://github.com/DanielGodriNeto/pulsehook-api/releases/tag/v0.2.0) | **HackerRank REST API (Intermediate)** | `/api/v1` FastAPI + Pydantic v2, Dual Pagination, RFC 9457, `mypy --strict`, Schemathesis & Newman | ✅ Released |
| [`v0.3.0`](https://github.com/DanielGodriNeto/pulsehook-api/releases/tag/v0.3.0) | **HackerRank SQL (Basic / Interm. / Adv.)** | PostgreSQL 16, SQLAlchemy 2.0 async, Alembic, CTE/Window `/analytics/*` & 50k `EXPLAIN ANALYZE` | ✅ Released |
| `v0.4.0`–`v2.0.0` | TAU Auth · System Design · Redis · AWS Serverless · LFS148 · LFD121 | JWT/Argon2/Stripe HMAC, Async Retries & `cProfile`, Redis Cache/Worker, Lambda, OTel/Grafana/Trivy, DLQ/STRIDE/SBOM | 📋 Planned |

---

## Credentials

- **AWS Cloud Essentials – Knowledge Badge** — Amazon Web Services (applied in `v0.1.0` OIDC IAM, S3, EC2/SSM Free Tier IaC)
- **REST API (Intermediate)** — HackerRank · Credential ID `3D53EE0041DD` · [Verify Certificate](https://www.hackerrank.com/certificates/3d53ee0041dd) (applied in `v0.2.0` pagination, contracts & error handling)
- **SQL (Basic / Intermediate / Advanced)** — HackerRank (applied in `v0.3.0` PostgreSQL 16 schema, composite/GIN indexes, CTEs, Window Functions & `EXPLAIN ANALYZE`)

---

## License

MIT — see [`LICENSE`](LICENSE).
