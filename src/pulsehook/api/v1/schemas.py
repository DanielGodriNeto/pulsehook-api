"""Pydantic v2 request and response schemas for /api/v1."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from pulsehook.domain.models import (
    TaskEntity,
    TaskPriority,
    TaskStatus,
    WebhookEntity,
    WebhookEvent,
)

NonBlankTitle = Annotated[str, Field(min_length=1, max_length=120, pattern=r"\S")]
NonBlankWebhookName = Annotated[str, Field(min_length=2, max_length=80, pattern=r"\S")]
TagStr = Annotated[str, Field(min_length=1, max_length=32, pattern=r"\S")]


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
    description: str | None = Field(default=None, max_length=1000)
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
    description: str | None = Field(default=None, max_length=1000)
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
    target_url: HttpUrl
    events: list[WebhookEvent] = Field(min_length=1, max_length=4)
    is_active: bool = Field(default=True)
    description: str | None = Field(default=None, max_length=300)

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
    target_url: HttpUrl | None = Field(default=None)
    events: list[WebhookEvent] | None = Field(default=None, min_length=1, max_length=4)
    is_active: bool | None = Field(default=None)
    description: str | None = Field(default=None, max_length=300)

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
