"""Thread-safe in-memory implementations of domain repository ports."""

from threading import RLock
from uuid import UUID

from pulsehook.domain.models import TaskEntity, WebhookEntity
from pulsehook.domain.ports import TaskFilter, WebhookFilter


class InMemoryTaskRepository:
    """In-memory task storage implementing TaskRepository protocol."""

    def __init__(self) -> None:
        self._items: dict[UUID, TaskEntity] = {}
        self._lock = RLock()

    def create(self, entity: TaskEntity) -> TaskEntity:
        with self._lock:
            self._items[entity.id] = entity
            return entity

    def get(self, task_id: UUID) -> TaskEntity | None:
        with self._lock:
            return self._items.get(task_id)

    def list_all(self, filters: TaskFilter) -> list[TaskEntity]:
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

        return sorted(result, key=lambda item: (item.created_at, str(item.id)), reverse=True)

    def update(self, entity: TaskEntity) -> TaskEntity:
        with self._lock:
            self._items[entity.id] = entity
            return entity

    def delete(self, task_id: UUID) -> bool:
        with self._lock:
            return self._items.pop(task_id, None) is not None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


class InMemoryWebhookRepository:
    """In-memory webhook storage implementing WebhookRepository protocol."""

    def __init__(self) -> None:
        self._items: dict[UUID, WebhookEntity] = {}
        self._lock = RLock()

    def create(self, entity: WebhookEntity) -> WebhookEntity:
        with self._lock:
            self._items[entity.id] = entity
            return entity

    def get(self, webhook_id: UUID) -> WebhookEntity | None:
        with self._lock:
            return self._items.get(webhook_id)

    def find_by_target_url(self, target_url: str) -> WebhookEntity | None:
        normalized = target_url.rstrip("/")
        with self._lock:
            for item in self._items.values():
                if item.target_url.rstrip("/") == normalized:
                    return item
        return None

    def list_all(self, filters: WebhookFilter) -> list[WebhookEntity]:
        with self._lock:
            items = list(self._items.values())

        result: list[WebhookEntity] = []
        for webhook in items:
            if filters.is_active is not None and webhook.is_active != filters.is_active:
                continue
            if filters.event is not None and filters.event not in webhook.events:
                continue
            result.append(webhook)

        return sorted(result, key=lambda item: (item.created_at, str(item.id)), reverse=True)

    def update(self, entity: WebhookEntity) -> WebhookEntity:
        with self._lock:
            self._items[entity.id] = entity
            return entity

    def delete(self, webhook_id: UUID) -> bool:
        with self._lock:
            return self._items.pop(webhook_id, None) is not None

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
