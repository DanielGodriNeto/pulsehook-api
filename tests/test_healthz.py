"""Tests for the /healthz endpoint and middleware headers."""

import httpx

from pulsehook import __version__


async def test_healthz_returns_ok_and_version(client: httpx.AsyncClient) -> None:
    response = await client.get("/healthz", headers={"X-Request-ID": "trace-health-001"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "trace-health-001"
    assert response.headers["X-API-Version"] == __version__
    assert float(response.headers["X-Process-Time-Ms"]) >= 0.0

    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "pulsehook-api"
    assert payload["version"] == __version__
    assert payload["environment"] == "test"
    assert isinstance(payload["uptime_seconds"], float)
    assert payload["uptime_seconds"] >= 0.0
    assert "timestamp" in payload
