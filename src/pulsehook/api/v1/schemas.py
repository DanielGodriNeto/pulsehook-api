"""Pydantic v2 request and response schemas for /api/v1."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, UrlConstraints, field_validator

from pulsehook.domain.models import (
    TaskAnalytics,
    TaskEntity,
    TaskPriority,
    TaskStatus,
    WebhookAnalytics,
    WebhookEntity,
    WebhookEvent,
)

_NON_BLANK_NO_NULL = r"^[^\u0000]*[^\u0000\u0085\s][^\u0000]*$"
_SAFE_TEXT = r"^[^\u0000]*$"

NonBlankTitle = Annotated[str, Field(min_length=1, max_length=120, pattern=_NON_BLANK_NO_NULL)]
NonBlankWebhookName = Annotated[str, Field(min_length=2, max_length=80, pattern=_NON_BLANK_NO_NULL)]
TagStr = Annotated[str, Field(min_length=1, max_length=32, pattern=_NON_BLANK_NO_NULL)]
SafeDescription = Annotated[str, Field(max_length=1000, pattern=_SAFE_TEXT)]
SafeWebhookDescription = Annotated[str, Field(max_length=300, pattern=_SAFE_TEXT)]
WebhookUrl = Annotated[HttpUrl, UrlConstraints(max_length=512)]


def _dedupe_str_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for raw in values:
        cleaned = raw.strip().lower()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)
    return ordered


def _reject_numeric_datetime(value: object) -> object:
    if isinstance(value, (bool, int, float)):
        raise ValueError("Datetime value must be an ISO-8601 string, not a numeric timestamp.")
    return value


class TaskCreate(BaseModel):
    """Input payload for creating a task."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {
                "title": "Provision OIDC role for staging",
                "description": "Replace static IAM keys with GitHub OIDC trust policy",
                "priority": "high",
                "tags": ["aws", "security"],
            }
        },
    )

    title: NonBlankTitle
    description: SafeDescription | None = Field(default=None)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    tags: list[TagStr] = Field(default_factory=list, max_length=10)
    due_at: datetime | None = Field(default=None)

    @field_validator("due_at", mode="before")
    @classmethod
    def validate_due_at_type(cls, value: object) -> object:
        return _reject_numeric_datetime(value)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str]) -> list[str]:
        return _dedupe_str_list(value)


class TaskUpdate(BaseModel):
    """Partial update payload for PATCH /api/v1/tasks/{task_id}."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {
                "status": "in_progress",
                "priority": "urgent",
            }
        },
    )

    title: NonBlankTitle | None = Field(default=None)
    description: SafeDescription | None = Field(default=None)
    status: TaskStatus | None = Field(default=None)
    priority: TaskPriority | None = Field(default=None)
    tags: list[TagStr] | None = Field(default=None, max_length=10)
    due_at: datetime | None = Field(default=None)

    @field_validator("due_at", mode="before")
    @classmethod
    def validate_due_at_type(cls, value: object) -> object:
        return _reject_numeric_datetime(value)

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _dedupe_str_list(value)


class TaskResponse(BaseModel):
    """Public representation of a task resource."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    tags: list[str]
    due_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: TaskEntity) -> "TaskResponse":
        return cls(
            id=entity.id,
            title=entity.title,
            description=entity.description,
            status=entity.status,
            priority=entity.priority,
            tags=list(entity.tags),
            due_at=entity.due_at,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class WebhookCreate(BaseModel):
    """Input payload for registering a webhook subscription."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {
                "name": "Billing Alerts",
                "target_url": "https://hooks.example.com/pulsehook",
                "events": ["task.created", "task.completed"],
                "description": "Receives task lifecycle notifications",
            }
        },
    )

    name: NonBlankWebhookName
    target_url: WebhookUrl
    events: list[WebhookEvent] = Field(min_length=1, max_length=4)
    is_active: bool = Field(default=True)
    description: SafeWebhookDescription | None = Field(default=None)

    @field_validator("events")
    @classmethod
    def dedupe_events(cls, value: list[WebhookEvent]) -> list[WebhookEvent]:
        seen: set[WebhookEvent] = set()
        ordered: list[WebhookEvent] = []
        for event in value:
            if event not in seen:
                seen.add(event)
                ordered.append(event)
        return ordered


class WebhookUpdate(BaseModel):
    """Partial update payload for PATCH /api/v1/webhooks/{webhook_id}."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: NonBlankWebhookName | None = Field(default=None)
    target_url: WebhookUrl | None = Field(default=None)
    events: list[WebhookEvent] | None = Field(default=None, min_length=1, max_length=4)
    is_active: bool | None = Field(default=None)
    description: SafeWebhookDescription | None = Field(default=None)

    @field_validator("events")
    @classmethod
    def dedupe_events(cls, value: list[WebhookEvent] | None) -> list[WebhookEvent] | None:
        if value is None:
            return None
        seen: set[WebhookEvent] = set()
        ordered: list[WebhookEvent] = []
        for event in value:
            if event not in seen:
                seen.add(event)
                ordered.append(event)
        return ordered


class WebhookResponse(BaseModel):
    """Public representation of a webhook subscription."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    target_url: str
    events: list[WebhookEvent]
    is_active: bool
    description: str | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity: WebhookEntity) -> "WebhookResponse":
        return cls(
            id=entity.id,
            name=entity.name,
            target_url=entity.target_url,
            events=list(entity.events),
            is_active=entity.is_active,
            description=entity.description,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class WebhookPreviewData(BaseModel):
    """Sample task summary embedded in a webhook test preview envelope."""

    task_id: UUID
    title: str
    status: TaskStatus


class WebhookTestPreviewResponse(BaseModel):
    """Canonical webhook event envelope generated without performing external HTTP calls."""

    delivery_id: UUID
    webhook_id: UUID
    target_url: str
    event: WebhookEvent
    emitted_at: datetime
    dry_run: bool = True
    payload: WebhookPreviewData


class TaskStatusBreakdown(BaseModel):
    """Task count and percentage share for one status."""

    status: TaskStatus
    count: int = Field(ge=0)
    share_pct: float = Field(ge=0.0, le=100.0)


class TaskPriorityBreakdown(BaseModel):
    """Task count, share and SQL window rank for one priority."""

    priority: TaskPriority
    count: int = Field(ge=0)
    share_pct: float = Field(ge=0.0, le=100.0)
    rank: int = Field(ge=1)


class TaskStatsResponse(BaseModel):
    """Aggregated task analytics computed via CTEs and window functions."""

    total_tasks: int = Field(ge=0)
    completion_rate_pct: float = Field(ge=0.0, le=100.0)
    created_last_7_days: int = Field(ge=0)
    by_status: list[TaskStatusBreakdown]
    by_priority: list[TaskPriorityBreakdown]

    @classmethod
    def from_domain(cls, stats: TaskAnalytics) -> "TaskStatsResponse":
        return cls(
            total_tasks=stats.total_tasks,
            completion_rate_pct=stats.completion_rate_pct,
            created_last_7_days=stats.created_last_7_days,
            by_status=[
                TaskStatusBreakdown(status=s.status, count=s.count, share_pct=s.share_pct)
                for s in stats.by_status
            ],
            by_priority=[
                TaskPriorityBreakdown(
                    priority=p.priority,
                    count=p.count,
                    share_pct=p.share_pct,
                    rank=p.rank,
                )
                for p in stats.by_priority
            ],
        )


class WebhookEventBreakdown(BaseModel):
    """Webhook subscriber count, share and dense rank for one event type."""

    event: WebhookEvent
    subscriber_count: int = Field(ge=0)
    share_pct: float = Field(ge=0.0, le=100.0)
    rank: int = Field(ge=1)


class WebhookStatsResponse(BaseModel):
    """Aggregated webhook subscription analytics computed via CTEs and window functions."""

    total_webhooks: int = Field(ge=0)
    active_webhooks: int = Field(ge=0)
    inactive_webhooks: int = Field(ge=0)
    active_rate_pct: float = Field(ge=0.0, le=100.0)
    by_event: list[WebhookEventBreakdown]

    @classmethod
    def from_domain(cls, stats: WebhookAnalytics) -> "WebhookStatsResponse":
        return cls(
            total_webhooks=stats.total_webhooks,
            active_webhooks=stats.active_webhooks,
            inactive_webhooks=stats.inactive_webhooks,
            active_rate_pct=stats.active_rate_pct,
            by_event=[
                WebhookEventBreakdown(
                    event=e.event,
                    subscriber_count=e.subscriber_count,
                    share_pct=e.share_pct,
                    rank=e.rank,
                )
                for e in stats.by_event
            ],
        )
