"""Unit/ASGI tests for RFC 9457 error handling."""

import httpx
from fastapi import FastAPI


async def test_unknown_route_returns_rfc9457_problem_json(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 404
    assert body["title"] == "Endpoint or resource not found"
    assert body["instance"] == "/api/v1/does-not-exist"
    assert "request_id" in body


async def test_method_not_allowed_returns_rfc9457_problem_json(
    client: httpx.AsyncClient,
) -> None:
    response = await client.put("/healthz")

    assert response.status_code == 405
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["status"] == 405


async def test_unhandled_exception_returns_500_problem_json_without_stacktrace(
    app: FastAPI,
    client: httpx.AsyncClient,
) -> None:
    @app.get("/_boom")
    async def boom() -> None:
        raise RuntimeError("secret-internal-failure")

    response = await client.get("/_boom")

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 500
    assert body["title"] == "Internal server error"
    assert "secret-internal-failure" not in response.text
