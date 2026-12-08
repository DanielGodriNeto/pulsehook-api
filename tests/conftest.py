"""Shared pytest fixtures for async ASGI testing."""

from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI

from pulsehook.core.config import Settings
from pulsehook.main import create_app


@pytest.fixture
def app() -> FastAPI:
    """Provide a fresh FastAPI application instance per test."""
    return create_app(Settings(environment="test"))


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """Provide an isolated async HTTPX client wired directly to the ASGI app."""
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
