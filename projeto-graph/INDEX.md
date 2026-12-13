# projeto-graph · pulsehook-api

> **Leia este arquivo primeiro** em qualquer chat novo, junto com `git status`, `git log -n 5` e consultas via MCP **CodeGraph** (`.codegraph/`).

## 1. Propósito & Regra de Evolução
API SaaS multi-container em FastAPI + Pydantic v2 + PostgreSQL 16 construída de forma incremental: **1 curso E1 = 1 release (`git tag`) = 1 post no LinkedIn**.

## 2. Mapa Arquitetural (`src/pulsehook/`)
- `main.py` — entrypoint FastAPI (`/healthz`, lifespan, registro de routers e handlers RFC 9457).
- `domain/` — núcleo puro sem I/O (`models.py`, `ports.py` com `Protocol` ports, `rules.py`, `exceptions.py`).
- `api/` — camada HTTP (`dependencies.py`, `v1/tasks.py`, `v1/webhooks.py`, `v1/analytics.py`, `v1/schemas.py`).
- `adapters/memory/` — repositórios em memória (`repositories.py`, `v0.2.0`).
- `adapters/postgres/` — repositórios SQLAlchemy 2.0 Async + `asyncpg` (`database.py`, `models.py`, `repositories.py`, `v0.3.0`).
- `core/` — `config.py`, `middleware.py`, `pagination.py` (cursor Base64url + offset), `problems.py` (RFC 9457).
- `alembic/` & `docs/sql-explain.md` — migrations versionadas + benchmark 50k linhas `EXPLAIN (ANALYZE, BUFFERS)`.
- `infra/` & `nginx/` — IaC AWS Free Tier (Terraform/CloudFormation + OIDC) e proxy reverso Nginx 1.27 TLS 1.3/HSTS.
- `tests/` & `postman/` — `pytest` + Schemathesis v4 + coleção Newman E2E.

## 3. Releases Concluídas & Métricas Reais
- **`v0.1.0`** *(AWS Cloud Essentials)* — `/healthz`, Dockerfile non-root, Nginx TLS 1.3, Terraform/CloudFormation, CI OIDC.
- **`v0.2.0`** *(HackerRank REST API `3D53EE0041DD`)* — `Protocol` ports, 12 rotas OAS 3.1, paginação dual, RFC 9457 (`97.31%` cov, `50/50` testes).
- **`v0.3.0`** *(PostgreSQL 16 + SQLAlchemy 2.0 Async + Alembic)* — 14 rotas (incl. `/api/v1/analytics/*` com CTEs/Window Functions), keyset cursor `6.012 ms → 0.053 ms` (`113.4x`, `1,180 → 5` buffers), `92.37%` cov, `56/56` testes vs PG16 real, `0` erros `mypy --strict`/`ruff`, Newman `14/14` requests / `23/23` assertions (`14ms` médio).

## 4. Próximo Marco
- Publicar Post 02 da `v0.3.0` após concluir certificado **HackerRank SQL**.
- **`v0.4.0`** *(após TAU API Testing Path)* — JWT (`access` + `refresh`) + OAuth2 Bearer + Argon2, isolamento multi-usuário e webhook Stripe HMAC.
