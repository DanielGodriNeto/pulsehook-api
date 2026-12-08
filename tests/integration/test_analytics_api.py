"""Integration tests for CTE & Window Function analytics endpoints."""

import httpx


async def test_analytics_endpoints_return_zeros_when_empty(client: httpx.AsyncClient) -> None:
    task_stats = await client.get("/api/v1/analytics/tasks")
    assert task_stats.status_code == 200
    assert task_stats.json() == {
        "total_tasks": 0,
        "completion_rate_pct": 0.0,
        "created_last_7_days": 0,
        "by_status": [],
        "by_priority": [],
    }

    wh_stats = await client.get("/api/v1/analytics/webhooks")
    assert wh_stats.status_code == 200
    assert wh_stats.json() == {
        "total_webhooks": 0,
        "active_webhooks": 0,
        "inactive_webhooks": 0,
        "active_rate_pct": 0.0,
        "by_event": [],
    }


async def test_task_stats_cte_and_window_ranking(client: httpx.AsyncClient) -> None:
    payloads = [
        {"title": "T1", "priority": "urgent"},
        {"title": "T2", "priority": "urgent"},
        {"title": "T3", "priority": "high"},
        {"title": "T4", "priority": "low"},
    ]
    created_ids: list[str] = []
    for item in payloads:
        resp = await client.post("/api/v1/tasks", json=item)
        assert resp.status_code == 201
        created_ids.append(resp.json()["id"])

    # Mark one task completed and one cancelled
    assert (
        await client.patch(f"/api/v1/tasks/{created_ids[0]}", json={"status": "completed"})
    ).status_code == 200
    assert (
        await client.patch(f"/api/v1/tasks/{created_ids[3]}", json={"status": "cancelled"})
    ).status_code == 200

    stats_resp = await client.get("/api/v1/analytics/tasks")
    assert stats_resp.status_code == 200
    body = stats_resp.json()

    assert body["total_tasks"] == 4
    assert body["completion_rate_pct"] == 25.0
    assert body["created_last_7_days"] == 4

    status_map = {item["status"]: item for item in body["by_status"]}
    assert status_map["pending"]["count"] == 2
    assert status_map["pending"]["share_pct"] == 50.0
    assert status_map["completed"]["count"] == 1
    assert status_map["cancelled"]["count"] == 1

    priority_map = {item["priority"]: item for item in body["by_priority"]}
    assert priority_map["urgent"]["rank"] == 1
    assert priority_map["urgent"]["count"] == 2
    assert priority_map["high"]["rank"] == 2
    assert priority_map["low"]["rank"] == 2


async def test_webhook_stats_cte_and_dense_rank(client: httpx.AsyncClient) -> None:
    webhooks = [
        {
            "name": "W1",
            "target_url": "https://hooks.example.com/w1",
            "events": ["task.created", "task.completed"],
            "is_active": True,
        },
        {
            "name": "W2",
            "target_url": "https://hooks.example.com/w2",
            "events": ["task.created"],
            "is_active": True,
        },
        {
            "name": "W3",
            "target_url": "https://hooks.example.com/w3",
            "events": ["task.deleted"],
            "is_active": False,
        },
    ]
    for wh in webhooks:
        assert (await client.post("/api/v1/webhooks", json=wh)).status_code == 201

    stats_resp = await client.get("/api/v1/analytics/webhooks")
    assert stats_resp.status_code == 200
    body = stats_resp.json()

    assert body["total_webhooks"] == 3
    assert body["active_webhooks"] == 2
    assert body["inactive_webhooks"] == 1
    assert body["active_rate_pct"] == 66.67

    event_map = {item["event"]: item for item in body["by_event"]}
    assert event_map["task.created"]["subscriber_count"] == 2
    assert event_map["task.created"]["rank"] == 1
    assert event_map["task.completed"]["rank"] == 2
    assert event_map["task.deleted"]["rank"] == 2
