"""Pure domain entities and enumerations for tasks and webhooks."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class TaskStatus(StrEnum):
    """Lifecycle status of a task."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TaskPriority(StrEnum):
    """Relative urgency of a task."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class WebhookEvent(StrEnum):
    """Supported domain event types emitted to webhook subscriptions."""

    TASK_CREATED = "task.created"
    TASK_UPDATED = "task.updated"
    TASK_COMPLETED = "task.completed"
    TASK_DELETED = "task.deleted"


@dataclass(frozen=True, slots=True)
class TaskEntity:
    """Canonical representation of a SaaS task."""

    id: UUID
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    tags: tuple[str, ...]
    due_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class WebhookEntity:
    """Canonical representation of a webhook subscription."""

    id: UUID
    name: str
    target_url: str
    events: tuple[WebhookEvent, ...]
    is_active: bool
    description: str | None
    created_at: datetime
    updated_at: datetime
