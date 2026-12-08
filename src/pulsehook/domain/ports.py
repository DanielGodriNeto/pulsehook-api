"""Repository protocol ports decoupling domain logic from persistence adapters."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pulsehook.domain.models import (
    TaskEntity,
    TaskPriority,
    TaskStatus,
    WebhookEntity,
    WebhookEvent,
)


@dataclass(frozen=True, slots=True)
class TaskFilter:
    """Filter criteria for listing tasks."""

    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    tag: str | None = None
    search: str | None = None


@dataclass(frozen=True, slots=True)
class WebhookFilter:
    """Filter criteria for listing webhook subscriptions."""

    is_active: bool | None = None
    event: WebhookEvent | None = None


class TaskRepository(Protocol):
    """Persistence contract for Task entities (implemented in memory in v0.2, Postgres in v0.3)."""

    def create(self, entity: TaskEntity) -> TaskEntity:
        """Persist a new task entity."""

    def get(self, task_id: UUID) -> TaskEntity | None:
        """Fetch a task by UUID or return None."""

    def list_all(self, filters: TaskFilter) -> list[TaskEntity]:
        """Return tasks matching filters sorted deterministically by (created_at DESC, id DESC)."""

    def update(self, entity: TaskEntity) -> TaskEntity:
        """Replace an existing task entity."""

    def delete(self, task_id: UUID) -> bool:
        """Delete a task by UUID and return True if removed."""

    def clear(self) -> None:
        """Remove all stored tasks (used in isolated test fixtures)."""


class WebhookRepository(Protocol):
    """Persistence contract for Webhook entities."""

    def create(self, entity: WebhookEntity) -> WebhookEntity:
        """Persist a new webhook subscription."""

    def get(self, webhook_id: UUID) -> WebhookEntity | None:
        """Fetch a webhook by UUID or return None."""

    def find_by_target_url(self, target_url: str) -> WebhookEntity | None:
        """Lookup an existing webhook by target URL to enforce uniqueness."""

    def list_all(self, filters: WebhookFilter) -> list[WebhookEntity]:
        """Return webhooks matching filters sorted deterministically."""

    def update(self, entity: WebhookEntity) -> WebhookEntity:
        """Replace an existing webhook entity."""

    def delete(self, webhook_id: UUID) -> bool:
        """Delete a webhook by UUID and return True if removed."""

    def clear(self) -> None:
        """Remove all stored webhooks (used in isolated test fixtures)."""
