"""Tests for the /healthz endpoint."""

from fastapi.testclient import TestClient

from pulsehook import __version__
from pulsehook.core.config import Settings
from pulsehook.main import create_app


def test_healthz_returns_ok_and_version() -> None:
    app = create_app(Settings(environment="test"))
    with TestClient(app) as client:
        response = client.get("/healthz")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "pulsehook-api"
    assert payload["version"] == __version__
    assert payload["environment"] == "test"
    assert isinstance(payload["uptime_seconds"], float)
    assert payload["uptime_seconds"] >= 0.0
    assert "timestamp" in payload
