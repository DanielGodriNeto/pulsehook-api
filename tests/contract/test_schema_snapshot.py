"""Deterministic contract assertions on the generated OpenAPI specification."""

import httpx

from pulsehook import __version__


async def test_openapi_schema_exposes_versioned_routes_and_rfc9457(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/openapi.json")
    assert response.status_code == 200

    spec = response.json()
    assert spec["info"]["version"] == __version__
    assert spec["info"]["title"] == "PulseHook API"

    expected_paths = {
        "/healthz",
        "/api/v1/tasks",
        "/api/v1/tasks/{task_id}",
        "/api/v1/webhooks",
        "/api/v1/webhooks/{webhook_id}",
        "/api/v1/webhooks/{webhook_id}/test-preview",
        "/api/v1/analytics/tasks",
        "/api/v1/analytics/webhooks",
    }
    assert expected_paths.issubset(set(spec["paths"].keys()))

    # Every documented 422 response must use application/problem+json (RFC 9457)
    for path_item in spec["paths"].values():
        for operation in path_item.values():
            resp_422 = operation.get("responses", {}).get("422")
            if resp_422 is not None:
                assert "application/problem+json" in resp_422["content"]
                assert "application/json" not in resp_422["content"]
