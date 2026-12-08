"""Shared pytest fixtures for async ASGI and PostgreSQL 16 testing."""

from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI

from pulsehook.adapters.postgres.database import DatabaseSessionManager
from pulsehook.core.config import Settings
from pulsehook.main import create_app


@pytest.fixture
def app() -> FastAPI:
    """Provide a fresh FastAPI application instance per test."""
    return create_app(Settings(environment="test"))


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """Provide an isolated async HTTPX client with clean repository state."""
    await app.state.task_repo.clear()
    await app.state.webhook_repo.clear()

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as async_client:
            yield async_client
    finally:
        db_manager: DatabaseSessionManager | None = getattr(app.state, "db", None)
        if db_manager is not None:
            await db_manager.close()
