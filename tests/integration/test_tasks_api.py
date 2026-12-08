"""Integration tests for /api/v1/tasks endpoints."""

from uuid import uuid4

import httpx


async def test_task_full_crud_and_location_header(client: httpx.AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/tasks",
        json={
            "title": "  Configure AWS OIDC  ",
            "description": "Remove static keys",
            "priority": "high",
            "tags": ["AWS", "security", "aws"],
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    task_id = created["id"]
    assert create_resp.headers["Location"] == f"/api/v1/tasks/{task_id}"
    assert created["title"] == "Configure AWS OIDC"
    assert created["status"] == "pending"
    assert created["tags"] == ["aws", "security"]

    get_resp = await client.get(f"/api/v1/tasks/{task_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == task_id

    patch_resp = await client.patch(
        f"/api/v1/tasks/{task_id}",
        json={"status": "in_progress", "description": None},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "in_progress"
    assert patch_resp.json()["description"] is None

    complete_resp = await client.patch(f"/api/v1/tasks/{task_id}", json={"status": "completed"})
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "completed"

    delete_resp = await client.delete(f"/api/v1/tasks/{task_id}")
    assert delete_resp.status_code == 204

    missing_resp = await client.get(f"/api/v1/tasks/{task_id}")
    assert missing_resp.status_code == 404
    assert missing_resp.headers["content-type"].startswith("application/problem+json")


async def test_task_invalid_transition_returns_409_problem(client: httpx.AsyncClient) -> None:
    created = (await client.post("/api/v1/tasks", json={"title": "Cancel flow"})).json()
    task_id = created["id"]

    cancel_resp = await client.patch(f"/api/v1/tasks/{task_id}", json={"status": "cancelled"})
    assert cancel_resp.status_code == 200

    invalid_resp = await client.patch(f"/api/v1/tasks/{task_id}", json={"status": "completed"})
    assert invalid_resp.status_code == 409
    assert invalid_resp.headers["content-type"].startswith("application/problem+json")
    body = invalid_resp.json()
    assert body["type"] == "https://pulsehook.dev/problems/invalid-status-transition"
    assert body["status"] == 409


async def test_task_dual_pagination_and_filters(client: httpx.AsyncClient) -> None:
    for idx in range(5):
        priority = "urgent" if idx % 2 == 0 else "low"
        tag = "ops" if idx < 3 else "api"
        resp = await client.post(
            "/api/v1/tasks",
            json={
                "title": f"Task #{idx}",
                "description": f"Batch item {idx}",
                "priority": priority,
                "tags": [tag],
            },
        )
        assert resp.status_code == 201

    # Walk all pages with cursor pagination
    collected_titles: list[str] = []
    cursor: str | None = None
    while True:
        params: dict[str, str | int] = {"limit": 2}
        if cursor is not None:
            params["cursor"] = cursor
        page_resp = await client.get("/api/v1/tasks", params=params)
        assert page_resp.status_code == 200
        page = page_resp.json()
        assert page["pagination_mode"] == "cursor"
        collected_titles.extend(item["title"] for item in page["items"])
        if not page["has_more"]:
            assert page["next_cursor"] is None
            break
        cursor = page["next_cursor"]

    assert len(collected_titles) == 5
    assert set(collected_titles) == {f"Task #{i}" for i in range(5)}

    # Offset pagination + filtering
    offset_resp = await client.get(
        "/api/v1/tasks",
        params={"pagination": "offset", "limit": 2, "offset": 1, "priority": "urgent"},
    )
    assert offset_resp.status_code == 200
    offset_body = offset_resp.json()
    assert offset_body["pagination_mode"] == "offset"
    assert offset_body["total"] == 3
    assert offset_body["has_prev"] is True
    assert offset_body["has_next"] is False
    assert len(offset_body["items"]) == 2

    # Tag & search filters
    filtered_resp = await client.get("/api/v1/tasks", params={"tag": "ops", "q": "Task #1"})
    assert filtered_resp.status_code == 200
    assert [t["title"] for t in filtered_resp.json()["items"]] == ["Task #1"]


async def test_task_validation_and_pagination_errors_return_rfc9457(
    client: httpx.AsyncClient,
) -> None:
    extra_field_resp = await client.post(
        "/api/v1/tasks",
        json={"title": "Valid", "unknown_field": "boom"},
    )
    assert extra_field_resp.status_code == 422
    assert extra_field_resp.headers["content-type"].startswith("application/problem+json")
    assert extra_field_resp.json()["errors"] is not None

    long_tag_resp = await client.post(
        "/api/v1/tasks",
        json={"title": "Tag check", "tags": ["x" * 33]},
    )
    assert long_tag_resp.status_code == 422

    conflict_cursor = await client.get(
        "/api/v1/tasks",
        params={"pagination": "cursor", "offset": 5},
    )
    assert conflict_cursor.status_code == 400
    assert conflict_cursor.headers["content-type"].startswith("application/problem+json")

    conflict_offset = await client.get(
        "/api/v1/tasks",
        params={"pagination": "offset", "cursor": "abc"},
    )
    assert conflict_offset.status_code == 400

    missing_delete = await client.delete(f"/api/v1/tasks/{uuid4()}")
    assert missing_delete.status_code == 404
