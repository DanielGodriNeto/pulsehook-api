"""Direct unit tests for thread-safe in-memory adapters and analytics fallback."""

from datetime import UTC, datetime
from uuid import uuid4

from pulsehook.adapters.memory.repositories import (
    InMemoryAnalyticsRepository,
    InMemoryTaskRepository,
    InMemoryWebhookRepository,
)
from pulsehook.core.pagination import encode_cursor
from pulsehook.domain.models import (
    TaskEntity,
    TaskPriority,
    TaskStatus,
    WebhookEntity,
    WebhookEvent,
)
from pulsehook.domain.ports import TaskFilter, WebhookFilter


async def test_in_memory_task_and_analytics_lifecycle() -> None:
    tasks = InMemoryTaskRepository()
    webhooks = InMemoryWebhookRepository()
    analytics = InMemoryAnalyticsRepository(tasks, webhooks)

    now = datetime.now(UTC)
    t1 = TaskEntity(
        id=uuid4(),
        title="Alpha task",
        description="First item",
        status=TaskStatus.PENDING,
        priority=TaskPriority.HIGH,
        tags=("aws",),
        due_at=None,
        created_at=now,
        updated_at=now,
    )
    t2 = TaskEntity(
        id=uuid4(),
        title="Beta task",
        description=None,
        status=TaskStatus.COMPLETED,
        priority=TaskPriority.LOW,
        tags=("sql",),
        due_at=None,
        created_at=now,
        updated_at=now,
    )
    await tasks.create(t1)
    await tasks.create(t2)

    assert await tasks.get(t1.id) == t1
    items, total = await tasks.list_offset(
        TaskFilter(tag="aws", search="alpha"), limit=10, offset=0
    )
    assert total == 1
    assert items == [t1]

    page1, has_more = await tasks.list_cursor(TaskFilter(), limit=1, cursor=None)
    assert has_more is True
    cursor = encode_cursor(page1[0].created_at, page1[0].id)
    page2, has_more_2 = await tasks.list_cursor(TaskFilter(), limit=1, cursor=cursor)
    assert has_more_2 is False
    assert len(page2) == 1

    updated = TaskEntity(
        id=t1.id,
        title="Alpha updated",
        description=None,
        status=TaskStatus.IN_PROGRESS,
        priority=TaskPriority.URGENT,
        tags=("aws",),
        due_at=None,
        created_at=t1.created_at,
        updated_at=now,
    )
    await tasks.update(updated)
    assert (await tasks.get(t1.id)) == updated

    task_stats = await analytics.get_task_analytics()
    assert task_stats.total_tasks == 2
    assert task_stats.completion_rate_pct == 50.0

    wh1 = WebhookEntity(
        id=uuid4(),
        name="Primary",
        target_url="https://hooks.example.com/p1",
        events=(WebhookEvent.TASK_CREATED, WebhookEvent.TASK_COMPLETED),
        is_active=True,
        description=None,
        created_at=now,
        updated_at=now,
    )
    await webhooks.create(wh1)
    assert await webhooks.find_by_target_url("https://hooks.example.com/p1/") == wh1
    wh_page, wh_more = await webhooks.list_cursor(
        WebhookFilter(is_active=True, event=WebhookEvent.TASK_CREATED),
        limit=5,
        cursor=None,
    )
    assert wh_more is False
    assert wh_page == [wh1]

    wh_stats = await analytics.get_webhook_analytics()
    assert wh_stats.total_webhooks == 1
    assert wh_stats.active_rate_pct == 100.0

    assert await tasks.delete(t1.id) is True
    assert await webhooks.delete(wh1.id) is True
    await tasks.clear()
    await webhooks.clear()
