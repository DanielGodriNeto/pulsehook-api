"""Versioned REST endpoints for SQL analytics (CTEs & Window Functions)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from pulsehook.api.dependencies import get_analytics_repository
from pulsehook.api.v1.schemas import TaskStatsResponse, WebhookStatsResponse
from pulsehook.domain.ports import AnalyticsRepository

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/tasks",
    response_model=TaskStatsResponse,
    summary="Get aggregated task analytics (CTEs & Window Functions)",
)
async def get_task_analytics(
    analytics: Annotated[AnalyticsRepository, Depends(get_analytics_repository)],
) -> TaskStatsResponse:
    return TaskStatsResponse.from_domain(await analytics.get_task_analytics())


@router.get(
    "/webhooks",
    response_model=WebhookStatsResponse,
    summary="Get aggregated webhook analytics (CTEs & Window Functions)",
)
async def get_webhook_analytics(
    analytics: Annotated[AnalyticsRepository, Depends(get_analytics_repository)],
) -> WebhookStatsResponse:
    return WebhookStatsResponse.from_domain(await analytics.get_webhook_analytics())
