"""Thread-safe async in-memory implementations of domain repository ports."""

from collections import Counter
from datetime import UTC, datetime, timedelta
from threading import RLock
from uuid import UUID

from pulsehook.core.pagination import decode_cursor
from pulsehook.domain.models import (
    EventSubscriptionStat,
    PriorityStat,
    StatusStat,
    TaskAnalytics,
    TaskEntity,
    TaskPriority,
    TaskStatus,
    WebhookAnalytics,
    WebhookEntity,
    WebhookEvent,
)
from pulsehook.domain.ports import TaskFilter, WebhookFilter


def _task_sort_key(entity: TaskEntity) -> tuple[datetime, str]:
    ts = (
        entity.created_at.astimezone(UTC)
        if entity.created_at.tzinfo
        else entity.created_at.replace(tzinfo=UTC)
    )
    return (ts, str(entity.id))


def _webhook_sort_key(entity: WebhookEntity) -> tuple[datetime, str]:
    ts = (
        entity.created_at.astimezone(UTC)
        if entity.created_at.tzinfo
        else entity.created_at.replace(tzinfo=UTC)
    )
    return (ts, str(entity.id))


class InMemoryTaskRepository:
    """In-memory task storage implementing async TaskRepository protocol."""

    def __init__(self) -> None:
        self._items: dict[UUID, TaskEntity] = {}
        self._lock = RLock()

    async def create(self, entity: TaskEntity) -> TaskEntity:
        with self._lock:
            self._items[entity.id] = entity
            return entity

    async def get(self, task_id: UUID) -> TaskEntity | None:
        with self._lock:
            return self._items.get(task_id)

    def _filtered_sorted(self, filters: TaskFilter) -> list[TaskEntity]:
        with self._lock:
            items = list(self._items.values())

        result: list[TaskEntity] = []
        needle = filters.search.lower() if filters.search else None
        for task in items:
            if filters.status is not None and task.status != filters.status:
                continue
            if filters.priority is not None and task.priority != filters.priority:
                continue
            if filters.tag is not None and filters.tag not in task.tags:
                continue
            if needle is not None:
                haystack = f"{task.title} {task.description or ''}".lower()
                if needle not in haystack:
                    continue
            result.append(task)

        return sorted(result, key=_task_sort_key, reverse=True)

    async def list_cursor(
        self,
        filters: TaskFilter,
        *,
        limit: int,
        cursor: str | None,
    ) -> tuple[list[TaskEntity], bool]:
        ordered = self._filtered_sorted(filters)
        if cursor is not None:
            pos = decode_cursor(cursor)
            cursor_key = (pos.created_at, str(pos.id))
            ordered = [item for item in ordered if _task_sort_key(item) < cursor_key]
        window = ordered[: limit + 1]
        return window[:limit], len(window) > limit

    async def list_offset(
        self,
        filters: TaskFilter,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[TaskEntity], int]:
        ordered = self._filtered_sorted(filters)
        return ordered[offset : offset + limit], len(ordered)

    async def update(self, entity: TaskEntity) -> TaskEntity:
        with self._lock:
            self._items[entity.id] = entity
            return entity

    async def delete(self, task_id: UUID) -> bool:
        with self._lock:
            return self._items.pop(task_id, None) is not None

    async def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def snapshot(self) -> list[TaskEntity]:
        """Return a thread-safe copy of all stored tasks for analytics."""
        with self._lock:
            return list(self._items.values())


class InMemoryWebhookRepository:
    """In-memory webhook storage implementing async WebhookRepository protocol."""

    def __init__(self) -> None:
        self._items: dict[UUID, WebhookEntity] = {}
        self._lock = RLock()

    async def create(self, entity: WebhookEntity) -> WebhookEntity:
        with self._lock:
            self._items[entity.id] = entity
            return entity

    async def get(self, webhook_id: UUID) -> WebhookEntity | None:
        with self._lock:
            return self._items.get(webhook_id)

    async def find_by_target_url(self, target_url: str) -> WebhookEntity | None:
        normalized = target_url.rstrip("/")
        with self._lock:
            for item in self._items.values():
                if item.target_url.rstrip("/") == normalized:
                    return item
        return None

    def _filtered_sorted(self, filters: WebhookFilter) -> list[WebhookEntity]:
        with self._lock:
            items = list(self._items.values())

        result: list[WebhookEntity] = []
        for webhook in items:
            if filters.is_active is not None and webhook.is_active != filters.is_active:
                continue
            if filters.event is not None and filters.event not in webhook.events:
                continue
            result.append(webhook)

        return sorted(result, key=_webhook_sort_key, reverse=True)

    async def list_cursor(
        self,
        filters: WebhookFilter,
        *,
        limit: int,
        cursor: str | None,
    ) -> tuple[list[WebhookEntity], bool]:
        ordered = self._filtered_sorted(filters)
        if cursor is not None:
            pos = decode_cursor(cursor)
            cursor_key = (pos.created_at, str(pos.id))
            ordered = [item for item in ordered if _webhook_sort_key(item) < cursor_key]
        window = ordered[: limit + 1]
        return window[:limit], len(window) > limit

    async def list_offset(
        self,
        filters: WebhookFilter,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[WebhookEntity], int]:
        ordered = self._filtered_sorted(filters)
        return ordered[offset : offset + limit], len(ordered)

    async def update(self, entity: WebhookEntity) -> WebhookEntity:
        with self._lock:
            self._items[entity.id] = entity
            return entity

    async def delete(self, webhook_id: UUID) -> bool:
        with self._lock:
            return self._items.pop(webhook_id, None) is not None

    async def clear(self) -> None:
        with self._lock:
            self._items.clear()

    def snapshot(self) -> list[WebhookEntity]:
        """Return a thread-safe copy of all stored webhooks for analytics."""
        with self._lock:
            return list(self._items.values())


class InMemoryAnalyticsRepository:
    """In-memory implementation of AnalyticsRepository matching SQL CTE semantics."""

    def __init__(
        self,
        task_repo: InMemoryTaskRepository,
        webhook_repo: InMemoryWebhookRepository,
    ) -> None:
        self._task_repo = task_repo
        self._webhook_repo = webhook_repo

    async def get_task_analytics(self) -> TaskAnalytics:
        tasks = self._task_repo.snapshot()
        total = len(tasks)
        cutoff = datetime.now(UTC) - timedelta(days=7)

        status_counts: Counter[TaskStatus] = Counter(t.status for t in tasks)
        priority_counts: Counter[TaskPriority] = Counter(t.priority for t in tasks)

        completed_count = status_counts.get(TaskStatus.COMPLETED, 0)
        completion_rate = round((completed_count / total) * 100.0, 2) if total else 0.0
        recent_count = sum(1 for t in tasks if _task_sort_key(t)[0] >= cutoff)

        by_status = tuple(
            StatusStat(
                status=st,
                count=cnt,
                share_pct=round((cnt / total) * 100.0, 2) if total else 0.0,
            )
            for st, cnt in sorted(
                status_counts.items(),
                key=lambda item: (-item[1], item[0].value),
            )
        )

        sorted_priorities = sorted(
            priority_counts.items(),
            key=lambda item: (-item[1], item[0].value),
        )
        by_priority: list[PriorityStat] = []
        current_rank = 0
        last_count: int | None = None
        for idx, (prio, cnt) in enumerate(sorted_priorities, start=1):
            if cnt != last_count:
                current_rank = idx
                last_count = cnt
            by_priority.append(
                PriorityStat(
                    priority=prio,
                    count=cnt,
                    share_pct=round((cnt / total) * 100.0, 2) if total else 0.0,
                    rank=current_rank,
                )
            )

        return TaskAnalytics(
            total_tasks=total,
            completion_rate_pct=completion_rate,
            created_last_7_days=recent_count,
            by_status=by_status,
            by_priority=tuple(by_priority),
        )

    async def get_webhook_analytics(self) -> WebhookAnalytics:
        webhooks = self._webhook_repo.snapshot()
        total = len(webhooks)
        active = sum(1 for wh in webhooks if wh.is_active)
        inactive = total - active
        active_rate = round((active / total) * 100.0, 2) if total else 0.0

        event_counts: Counter[WebhookEvent] = Counter()
        for wh in webhooks:
            for ev in wh.events:
                event_counts[ev] += 1

        total_subscriptions = sum(event_counts.values())
        sorted_events = sorted(
            event_counts.items(),
            key=lambda item: (-item[1], item[0].value),
        )
        by_event: list[EventSubscriptionStat] = []
        dense_rank = 0
        last_cnt: int | None = None
        for ev, cnt in sorted_events:
            if cnt != last_cnt:
                dense_rank += 1
                last_cnt = cnt
            by_event.append(
                EventSubscriptionStat(
                    event=ev,
                    subscriber_count=cnt,
                    share_pct=round((cnt / total_subscriptions) * 100.0, 2)
                    if total_subscriptions
                    else 0.0,
                    rank=dense_rank,
                )
            )

        return WebhookAnalytics(
            total_webhooks=total,
            active_webhooks=active,
            inactive_webhooks=inactive,
            active_rate_pct=active_rate,
            by_event=tuple(by_event),
        )
