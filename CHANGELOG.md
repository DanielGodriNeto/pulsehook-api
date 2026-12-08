# Changelog

All notable changes to this project are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-12-08

### Added
- **PostgreSQL 16 (`postgres:16-alpine`)** service in `docker-compose.yml` with persistent volume, `pg_isready` healthcheck, and startup Alembic migrations.
- **SQLAlchemy 2.0 Async + `asyncpg`** persistence adapters (`PostgresTaskRepository`, `PostgresWebhookRepository`, `PostgresAnalyticsRepository`) implementing the existing `Protocol` ports without breaking any `/api/v1` route contracts.
- **SQL Keyset Cursor Pagination** executed directly in PostgreSQL (`(created_at, id) < ($1, $2)` with `ORDER BY created_at DESC, id DESC LIMIT limit + 1`) backed by composite descending and GIN indexes.
- **Async Alembic migrations** (`alembic/env.py`, `20261208_0001_initial_schema.py`) creating `tasks` and `webhooks` tables, check/unique constraints, composite indexes, and GIN indexes, verified with `upgrade -> downgrade -> upgrade` in CI.
- **Two SQL Analytics Endpoints** (`GET /api/v1/analytics/tasks` and `GET /api/v1/analytics/webhooks`) powered by **CTEs** and **Window Functions** (`SUM(...) OVER ()`, `RANK() OVER (...)`, `DENSE_RANK() OVER (...)`, `UNNEST(events)`).
- Reproducible 50,000-row benchmark (`scripts/benchmark_explain.py`) and `EXPLAIN (ANALYZE, BUFFERS)` report in [`docs/sql-explain.md`](docs/sql-explain.md) showing `6.012 ms -> 0.053 ms` (`113.4x`) on keyset cursor + status filtering and `9.158 ms -> 0.047 ms` (`194.9x`) on array tag queries (`1,180 -> 5` shared buffers).

### Fixed
- Isolated `asyncpg` connections via `NullPool` when `environment="test"` to prevent cross-loop `Future` errors under `pytest-asyncio`.
- Separated analytics routes under `/api/v1/analytics/*` to eliminate dynamic `{task_id}` / `{webhook_id}` UUID path collision on `405 Method Not Allowed` checks.
- Aligned OpenAPI JSON Schema constraints (`WebhookUrl` `maxLength: 512` and null-byte exclusion patterns) directly with PostgreSQL `VARCHAR(512)` and UTF-8 column rules caught by Schemathesis v4.

## [0.2.0] - 2026-12-08

### Added
- Versioned REST API under `/api/v1/tasks` and `/api/v1/webhooks` built with FastAPI and Pydantic v2 (`ConfigDict(extra="forbid", str_strip_whitespace=True)`).
- Dual pagination (`pagination=cursor|offset`): opaque URL-safe Base64 keyset cursors with deterministic `(created_at DESC, id DESC)` tie-breaking, alongside standard offset envelopes (`CursorPage[T]` / `OffsetPage[T]`).
- Task workflow state-machine rules (`pending` -> `in_progress` -> `completed` / `cancelled`) enforcing valid transitions with `409 Conflict`.
- Uniform **RFC 9457 (`application/problem+json`)** error responses across domain errors, validation failures, HTTP exceptions, and unexpected 500s.
- Correlation middleware injecting `X-Request-ID`, `X-API-Version`, and `X-Process-Time-Ms` on every response.
- Clean repository `Protocol` ports (`TaskRepository`, `WebhookRepository`) with thread-safe in-memory adapters ready for PostgreSQL 16 swap in `v0.3.0`.
- `mypy --strict` (`disallow_any_explicit = true`), `pytest-cov` (`97.31%` total coverage, threshold `>= 80%`), property-based OpenAPI fuzzing with Schemathesis (`13/13` passed), and Postman/Newman HTTPS collection (`12/12` requests, `19/19` assertions passed).

### Fixed
- Forwarded `Allow` headers on `405 Method Not Allowed` responses (RFC 9110 compliance caught by Schemathesis).
- Rejected numeric timestamps (such as `0`) on `due_at` so JSON behavior strictly matches OpenAPI `string($date-time)`.
- Exposed tag length and non-whitespace constraints directly in the OpenAPI JSON Schema (`TagStr`, `NonBlankTitle`).
- Documented `400 Bad Request` (`application/problem+json`) on `POST`/`PATCH` routes for malformed JSON payloads.

## [0.1.0] - 2026-12-08

### Added
- Minimal FastAPI service exposing `GET /healthz` with version, environment, UTC timestamp, and uptime.
- Multi-stage non-root `Dockerfile` using `uv` and read-only root filesystem hardening in `docker-compose.yml`.
- Nginx 1.27 reverse proxy enforcing HTTPS (`TLS 1.2`/`1.3`), HTTP-to-HTTPS `301` redirect, HSTS/security headers, and automatic self-signed SAN certificate generation for local development.
- AWS Free Tier Infrastructure-as-Code in both Terraform and CloudFormation: private encrypted S3 artifacts bucket, optional `t3.micro` EC2 host with SSM (no exposed SSH), and GitHub Actions OIDC IAM role with least-privilege trust policy.
- Keyless GitHub Actions CI (`ruff` + Docker HTTPS smoke test) and AWS OIDC deployment workflow.
