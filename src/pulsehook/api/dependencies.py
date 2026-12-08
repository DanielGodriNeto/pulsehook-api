"""FastAPI dependency providers bound to application state."""

from typing import cast

from fastapi import Request

from pulsehook.domain.ports import AnalyticsRepository, TaskRepository, WebhookRepository


def get_task_repository(request: Request) -> TaskRepository:
    """Resolve the active TaskRepository from FastAPI application state."""
    return cast(TaskRepository, request.app.state.task_repo)


def get_webhook_repository(request: Request) -> WebhookRepository:
    """Resolve the active WebhookRepository from FastAPI application state."""
    return cast(WebhookRepository, request.app.state.webhook_repo)


def get_analytics_repository(request: Request) -> AnalyticsRepository:
    """Resolve the active AnalyticsRepository from FastAPI application state."""
    return cast(AnalyticsRepository, request.app.state.analytics_repo)
