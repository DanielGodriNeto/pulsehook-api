"""FastAPI application entrypoint for PulseHook API v0.3.0."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel, Field

from pulsehook.adapters.memory.repositories import (
    InMemoryAnalyticsRepository,
    InMemoryTaskRepository,
    InMemoryWebhookRepository,
)
from pulsehook.adapters.postgres.database import DatabaseSessionManager
from pulsehook.adapters.postgres.repositories import (
    PostgresAnalyticsRepository,
    PostgresTaskRepository,
    PostgresWebhookRepository,
)
from pulsehook.api.v1 import api_v1_router
from pulsehook.core.config import Settings, get_settings
from pulsehook.core.middleware import RequestContextMiddleware
from pulsehook.core.problems import PROBLEM_MEDIA_TYPE, register_problem_handlers


class HealthResponse(BaseModel):
    """Health check payload returned by GET /healthz."""

    status: str = Field(examples=["ok"])
    service: str = Field(examples=["pulsehook-api"])
    version: str = Field(examples=["0.3.0"])
    environment: str = Field(examples=["development"])
    uptime_seconds: float = Field(ge=0.0, examples=[12.45])
    timestamp: datetime


TAGS_METADATA: list[dict[str, str]] = [
    {
        "name": "Health",
        "description": "Liveness probe and runtime metadata.",
    },
    {
        "name": "Tasks",
        "description": (
            "Task lifecycle CRUD with state-machine validation, SQL keyset/offset pagination, "
            "and RFC 9457 error responses."
        ),
    },
    {
        "name": "Webhooks",
        "description": (
            "Webhook subscription registry, dual pagination, and dry-run payload preview."
        ),
    },
    {
        "name": "Analytics",
        "description": (
            "Aggregated task and webhook insights powered by SQL CTEs and Window Functions."
        ),
    },
]


def _normalize_openapi_problem_responses(schema: dict[str, object]) -> None:
    """Ensure FastAPI-generated 422 responses declare application/problem+json + ProblemDetail."""
    paths_obj = schema.get("paths")
    if not isinstance(paths_obj, dict):
        return

    for path_item in paths_obj.values():
        if not isinstance(path_item, dict):
            continue
        for operation in path_item.values():
            if not isinstance(operation, dict):
                continue
            responses = operation.get("responses")
            if not isinstance(responses, dict):
                continue
            resp_422 = responses.get("422")
            if not isinstance(resp_422, dict):
                continue
            resp_422["description"] = "Payload or query validation failed (RFC 9457)"
            resp_422["content"] = {
                PROBLEM_MEDIA_TYPE: {
                    "schema": {"$ref": "#/components/schemas/ProblemDetail"},
                }
            }


def _wire_repositories(application: FastAPI, settings: Settings) -> DatabaseSessionManager | None:
    """Configure PostgreSQL 16 or in-memory repositories on application.state."""
    if settings.database_url:
        db = DatabaseSessionManager(
            settings.database_url,
            use_null_pool=(settings.environment == "test"),
        )
        application.state.db = db
        application.state.task_repo = PostgresTaskRepository(db)
        application.state.webhook_repo = PostgresWebhookRepository(db)
        application.state.analytics_repo = PostgresAnalyticsRepository(db)
        return db

    task_repo = InMemoryTaskRepository()
    webhook_repo = InMemoryWebhookRepository()
    application.state.db = None
    application.state.task_repo = task_repo
    application.state.webhook_repo = webhook_repo
    application.state.analytics_repo = InMemoryAnalyticsRepository(task_repo, webhook_repo)
    return None


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    resolved = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.started_at = datetime.now(UTC)
        yield
        db_manager: DatabaseSessionManager | None = getattr(application.state, "db", None)
        if db_manager is not None:
            await db_manager.close()

    docs_url = "/docs" if resolved.docs_enabled else None
    redoc_url = "/redoc" if resolved.docs_enabled else None

    application = FastAPI(
        title=resolved.app_name,
        version=resolved.app_version,
        description=(
            "Incremental SaaS Tasks & Webhooks REST API backed by PostgreSQL 16, "
            "SQLAlchemy 2.0 async, Alembic migrations, keyset/offset pagination, "
            "CTEs/Window Function analytics, and RFC 9457 `application/problem+json` errors."
        ),
        license_info={"name": "MIT", "url": "https://opensource.org/licenses/MIT"},
        openapi_tags=TAGS_METADATA,
        docs_url=docs_url,
        redoc_url=redoc_url,
        lifespan=lifespan,
    )
    application.state.started_at = datetime.now(UTC)
    _wire_repositories(application, resolved)

    application.add_middleware(RequestContextMiddleware, api_version=resolved.app_version)
    register_problem_handlers(application)
    application.include_router(api_v1_router)

    @application.get(
        "/healthz",
        response_model=HealthResponse,
        tags=["Health"],
        summary="Liveness & version check",
    )
    async def healthz() -> HealthResponse:
        now = datetime.now(UTC)
        started_at: datetime = application.state.started_at
        uptime = max(0.0, round((now - started_at).total_seconds(), 3))
        return HealthResponse(
            status="ok",
            service=resolved.service_slug,
            version=resolved.app_version,
            environment=resolved.environment,
            uptime_seconds=uptime,
            timestamp=now,
        )

    def custom_openapi() -> dict[str, object]:
        if application.openapi_schema is not None:
            return application.openapi_schema
        schema = get_openapi(
            title=application.title,
            version=application.version,
            description=application.description,
            routes=application.routes,
            tags=application.openapi_tags,
            license_info=application.license_info,
        )
        _normalize_openapi_problem_responses(schema)
        application.openapi_schema = schema
        return schema

    application.openapi = custom_openapi  # type: ignore[method-assign]
    return application


app = create_app()
