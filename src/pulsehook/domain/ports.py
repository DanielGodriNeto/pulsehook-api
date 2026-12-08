"""Async repository protocol ports decoupling domain logic from persistence adapters."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pulsehook.domain.models import (
    TaskAnalytics,
    TaskEntity,
    TaskPriority,
    TaskStatus,
    WebhookAnalytics,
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
    """Async persistence contract for Task entities."""

    async def create(self, entity: TaskEntity) -> TaskEntity:
        """Persist a new task entity."""

    async def get(self, task_id: UUID) -> TaskEntity | None:
        """Fetch a task by UUID or return None."""

    async def list_cursor(
        self,
        filters: TaskFilter,
        *,
        limit: int,
        cursor: str | None,
    ) -> tuple[list[TaskEntity], bool]:
        """Return (items, has_more) sliced deterministically via keyset pagination."""

    async def list_offset(
        self,
        filters: TaskFilter,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[TaskEntity], int]:
        """Return (items, total) sliced deterministically via offset pagination."""

    async def update(self, entity: TaskEntity) -> TaskEntity:
        """Replace an existing task entity."""

    async def delete(self, task_id: UUID) -> bool:
        """Delete a task by UUID and return True if removed."""

    async def clear(self) -> None:
        """Remove all stored tasks (used in isolated test fixtures)."""


class WebhookRepository(Protocol):
    """Async persistence contract for Webhook entities."""

    async def create(self, entity: WebhookEntity) -> WebhookEntity:
        """Persist a new webhook subscription."""

    async def get(self, webhook_id: UUID) -> WebhookEntity | None:
        """Fetch a webhook by UUID or return None."""

    async def find_by_target_url(self, target_url: str) -> WebhookEntity | None:
        """Lookup an existing webhook by target URL to enforce uniqueness."""

    async def list_cursor(
        self,
        filters: WebhookFilter,
        *,
        limit: int,
        cursor: str | None,
    ) -> tuple[list[WebhookEntity], bool]:
        """Return (items, has_more) sliced deterministically via keyset pagination."""

    async def list_offset(
        self,
        filters: WebhookFilter,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[WebhookEntity], int]:
        """Return (items, total) sliced deterministically via offset pagination."""

    async def update(self, entity: WebhookEntity) -> WebhookEntity:
        """Replace an existing webhook entity."""

    async def delete(self, webhook_id: UUID) -> bool:
        """Delete a webhook by UUID and return True if removed."""

    async def clear(self) -> None:
        """Remove all stored webhooks (used in isolated test fixtures)."""


class AnalyticsRepository(Protocol):
    """Async read-only analytics contract backed by CTEs and Window Functions."""

    async def get_task_analytics(self) -> TaskAnalytics:
        """Compute task breakdowns by status, priority rank and 7-day creation volume."""

    async def get_webhook_analytics(self) -> WebhookAnalytics:
        """Compute active/inactive webhook ratios and event subscription rankings."""
