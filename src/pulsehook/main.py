"""Minimal FastAPI service entrypoint for v0.1.0 cloud foundation."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI
from pydantic import BaseModel, Field

from pulsehook.core.config import Settings, get_settings


class HealthResponse(BaseModel):
    """Health check payload returned by GET /healthz."""

    status: str = Field(examples=["ok"])
    service: str = Field(examples=["pulsehook-api"])
    version: str = Field(examples=["0.1.0"])
    environment: str = Field(examples=["development"])
    uptime_seconds: float = Field(ge=0.0, examples=[12.45])
    timestamp: datetime


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    resolved = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.started_at = datetime.now(UTC)
        yield

    docs_url = "/docs" if resolved.docs_enabled else None
    redoc_url = "/redoc" if resolved.docs_enabled else None

    application = FastAPI(
        title=resolved.app_name,
        version=resolved.app_version,
        description="SaaS Tasks & Webhooks API — Cloud Foundation (v0.1.0).",
        docs_url=docs_url,
        redoc_url=redoc_url,
        lifespan=lifespan,
    )
    application.state.started_at = datetime.now(UTC)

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

    return application


app = create_app()
