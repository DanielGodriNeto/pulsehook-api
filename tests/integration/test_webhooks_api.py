"""Integration tests for /api/v1/webhooks endpoints."""

from uuid import uuid4

import httpx


async def test_webhook_crud_conflict_and_preview(client: httpx.AsyncClient) -> None:
    create_resp = await client.post(
        "/api/v1/webhooks",
        json={
            "name": "Deploy Notifier",
            "target_url": "https://hooks.example.com/events",
            "events": ["task.created", "task.completed", "task.created"],
            "description": "Primary receiver",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    webhook_id = created["id"]
    assert create_resp.headers["Location"] == f"/api/v1/webhooks/{webhook_id}"
    assert created["events"] == ["task.created", "task.completed"]
    assert created["is_active"] is True

    # Duplicate target URL triggers 409 Conflict RFC 9457
    dup_resp = await client.post(
        "/api/v1/webhooks",
        json={
            "name": "Duplicate",
            "target_url": "https://hooks.example.com/events/",
            "events": ["task.deleted"],
        },
    )
    assert dup_resp.status_code == 409
    assert dup_resp.headers["content-type"].startswith("application/problem+json")

    # Retrieve and preview
    get_resp = await client.get(f"/api/v1/webhooks/{webhook_id}")
    assert get_resp.status_code == 200

    preview_resp = await client.post(
        f"/api/v1/webhooks/{webhook_id}/test-preview",
        params={"event": "task.completed"},
    )
    assert preview_resp.status_code == 200
    preview = preview_resp.json()
    assert preview["dry_run"] is True
    assert preview["event"] == "task.completed"
    assert preview["payload"]["status"] == "completed"

    # Update & URL conflict check
    other_resp = await client.post(
        "/api/v1/webhooks",
        json={
            "name": "Other Hook",
            "target_url": "https://hooks.example.com/other",
            "events": ["task.created"],
        },
    )
    assert other_resp.status_code == 201
    conflict_patch = await client.patch(
        f"/api/v1/webhooks/{webhook_id}",
        json={"target_url": "https://hooks.example.com/other"},
    )
    assert conflict_patch.status_code == 409

    patch_resp = await client.patch(
        f"/api/v1/webhooks/{webhook_id}",
        json={"is_active": False, "events": ["task.updated"]},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_active"] is False
    assert patch_resp.json()["events"] == ["task.updated"]

    # Cursor next-page traversal
    page1 = await client.get("/api/v1/webhooks", params={"limit": 1})
    assert page1.status_code == 200
    assert page1.json()["has_more"] is True
    page2 = await client.get(
        "/api/v1/webhooks",
        params={"limit": 1, "cursor": page1.json()["next_cursor"]},
    )
    assert page2.status_code == 200
    assert len(page2.json()["items"]) == 1

    # Delete
    assert (await client.delete(f"/api/v1/webhooks/{other_resp.json()['id']}")).status_code == 204
    del_resp = await client.delete(f"/api/v1/webhooks/{webhook_id}")
    assert del_resp.status_code == 204
    assert (await client.get(f"/api/v1/webhooks/{webhook_id}")).status_code == 404


async def test_webhook_pagination_filtering_and_errors(client: httpx.AsyncClient) -> None:
    for idx in range(3):
        resp = await client.post(
            "/api/v1/webhooks",
            json={
                "name": f"Hook {idx}",
                "target_url": f"https://hooks.example.com/h{idx}",
                "events": ["task.created"] if idx < 2 else ["task.deleted"],
                "is_active": idx != 1,
            },
        )
        assert resp.status_code == 201

    cursor_page = await client.get("/api/v1/webhooks", params={"limit": 2})
    assert cursor_page.status_code == 200
    assert cursor_page.json()["has_more"] is True

    offset_page = await client.get(
        "/api/v1/webhooks",
        params={"pagination": "offset", "is_active": "true", "event": "task.created"},
    )
    assert offset_page.status_code == 200
    assert offset_page.json()["total"] == 1
    assert offset_page.json()["items"][0]["name"] == "Hook 0"

    bad_url = await client.post(
        "/api/v1/webhooks",
        json={"name": "Bad", "target_url": "ftp://invalid.local", "events": ["task.created"]},
    )
    assert bad_url.status_code == 422

    bad_pagination = await client.get(
        "/api/v1/webhooks",
        params={"pagination": "offset", "cursor": "invalid"},
    )
    assert bad_pagination.status_code == 400

    missing_preview = await client.post(f"/api/v1/webhooks/{uuid4()}/test-preview")
    assert missing_preview.status_code == 404
    missing_delete = await client.delete(f"/api/v1/webhooks/{uuid4()}")
    assert missing_delete.status_code == 404
