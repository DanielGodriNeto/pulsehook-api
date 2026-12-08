"""Pure domain entities and enumerations for tasks, webhooks and analytics."""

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


@dataclass(frozen=True, slots=True)
class StatusStat:
    """Aggregated task count and share for one lifecycle status."""

    status: TaskStatus
    count: int
    share_pct: float


@dataclass(frozen=True, slots=True)
class PriorityStat:
    """Aggregated task count, share and rank for one priority level."""

    priority: TaskPriority
    count: int
    share_pct: float
    rank: int


@dataclass(frozen=True, slots=True)
class TaskAnalytics:
    """Aggregated task analytics built via CTEs and window functions."""

    total_tasks: int
    completion_rate_pct: float
    created_last_7_days: int
    by_status: tuple[StatusStat, ...]
    by_priority: tuple[PriorityStat, ...]


@dataclass(frozen=True, slots=True)
class EventSubscriptionStat:
    """Aggregated webhook subscriber count and dense rank per event type."""

    event: WebhookEvent
    subscriber_count: int
    share_pct: float
    rank: int


@dataclass(frozen=True, slots=True)
class WebhookAnalytics:
    """Aggregated webhook subscription analytics."""

    total_webhooks: int
    active_webhooks: int
    inactive_webhooks: int
    active_rate_pct: float
    by_event: tuple[EventSubscriptionStat, ...]
