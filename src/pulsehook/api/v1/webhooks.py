"""Versioned REST endpoints for Webhook subscription management and analytics."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Response, status

from pulsehook.api.dependencies import get_analytics_repository, get_webhook_repository
from pulsehook.api.v1.schemas import (
    WebhookCreate,
    WebhookPreviewData,
    WebhookResponse,
    WebhookStatsResponse,
    WebhookTestPreviewResponse,
    WebhookUpdate,
)
from pulsehook.core.pagination import (
    CursorPage,
    OffsetPage,
    PaginationMode,
    encode_cursor,
)
from pulsehook.core.problems import build_problem_responses
from pulsehook.domain.exceptions import (
    ConflictError,
    InvalidPaginationError,
    ResourceNotFoundError,
)
from pulsehook.domain.models import TaskStatus, WebhookEntity, WebhookEvent
from pulsehook.domain.ports import AnalyticsRepository, WebhookFilter, WebhookRepository

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post(
    "",
    response_model=WebhookResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a webhook subscription",
    responses=build_problem_responses(400, 409, 422),
)
async def create_webhook(
    payload: WebhookCreate,
    response: Response,
    repo: Annotated[WebhookRepository, Depends(get_webhook_repository)],
) -> WebhookResponse:
    target_url = str(payload.target_url)
    if await repo.find_by_target_url(target_url) is not None:
        raise ConflictError(f"A webhook targeting '{target_url}' is already registered.")

    now = datetime.now(UTC)
    entity = WebhookEntity(
        id=uuid4(),
        name=payload.name,
        target_url=target_url,
        events=tuple(payload.events),
        is_active=payload.is_active,
        description=payload.description,
        created_at=now,
        updated_at=now,
    )
    created = await repo.create(entity)
    response.headers["Location"] = f"/api/v1/webhooks/{created.id}"
    return WebhookResponse.from_entity(created)


@router.get(
    "",
    response_model=CursorPage[WebhookResponse] | OffsetPage[WebhookResponse],
    summary="List webhook subscriptions with cursor or offset pagination",
    responses=build_problem_responses(400, 422),
)
async def list_webhooks(
    repo: Annotated[WebhookRepository, Depends(get_webhook_repository)],
    pagination: Annotated[
        PaginationMode,
        Query(description="Pagination strategy: 'cursor' (keyset) or 'offset'."),
    ] = PaginationMode.CURSOR,
    limit: Annotated[int, Query(ge=1, le=100, description="Maximum items per page.")] = 20,
    cursor: Annotated[
        str | None,
        Query(description="Opaque Base64url cursor token (valid with pagination=cursor)."),
    ] = None,
    offset: Annotated[
        int | None,
        Query(ge=0, description="Zero-based offset (valid with pagination=offset)."),
    ] = None,
    is_active: Annotated[
        bool | None,
        Query(description="Filter by active/inactive status."),
    ] = None,
    event: Annotated[
        WebhookEvent | None,
        Query(description="Filter subscriptions listening to a specific event."),
    ] = None,
) -> CursorPage[WebhookResponse] | OffsetPage[WebhookResponse]:
    if pagination == PaginationMode.CURSOR and offset is not None:
        raise InvalidPaginationError(
            "Parameter 'offset' cannot be used with pagination='cursor'. "
            "Pass pagination='offset' instead."
        )
    if pagination == PaginationMode.OFFSET and cursor is not None:
        raise InvalidPaginationError(
            "Parameter 'cursor' cannot be used with pagination='offset'. "
            "Pass pagination='cursor' instead."
        )

    filters = WebhookFilter(is_active=is_active, event=event)

    if pagination == PaginationMode.OFFSET:
        resolved_offset = offset or 0
        items, total = await repo.list_offset(filters, limit=limit, offset=resolved_offset)
        return OffsetPage(
            items=[WebhookResponse.from_entity(item) for item in items],
            total=total,
            limit=limit,
            offset=resolved_offset,
            has_next=(resolved_offset + limit) < total,
            has_prev=resolved_offset > 0 and total > 0,
        )

    items, has_more = await repo.list_cursor(filters, limit=limit, cursor=cursor)
    next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if has_more and items else None
    return CursorPage(
        items=[WebhookResponse.from_entity(item) for item in items],
        limit=limit,
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.get(
    "/stats",
    response_model=WebhookStatsResponse,
    tags=["Analytics"],
    summary="Get aggregated webhook analytics (CTEs & Window Functions)",
)
async def get_webhook_stats(
    analytics: Annotated[AnalyticsRepository, Depends(get_analytics_repository)],
) -> WebhookStatsResponse:
    return WebhookStatsResponse.from_domain(await analytics.get_webhook_analytics())


@router.get(
    "/{webhook_id}",
    response_model=WebhookResponse,
    summary="Retrieve a webhook subscription by ID",
    responses=build_problem_responses(404, 422),
)
async def get_webhook(
    webhook_id: UUID,
    repo: Annotated[WebhookRepository, Depends(get_webhook_repository)],
) -> WebhookResponse:
    entity = await repo.get(webhook_id)
    if entity is None:
        raise ResourceNotFoundError(f"Webhook '{webhook_id}' was not found.")
    return WebhookResponse.from_entity(entity)


@router.patch(
    "/{webhook_id}",
    response_model=WebhookResponse,
    summary="Update a webhook subscription",
    responses=build_problem_responses(400, 404, 409, 422),
)
async def update_webhook(
    webhook_id: UUID,
    payload: WebhookUpdate,
    repo: Annotated[WebhookRepository, Depends(get_webhook_repository)],
) -> WebhookResponse:
    existing = await repo.get(webhook_id)
    if existing is None:
        raise ResourceNotFoundError(f"Webhook '{webhook_id}' was not found.")

    next_url = str(payload.target_url) if payload.target_url is not None else existing.target_url
    conflict = await repo.find_by_target_url(next_url)
    if conflict is not None and conflict.id != existing.id:
        raise ConflictError(f"A webhook targeting '{next_url}' is already registered.")

    fields_set = payload.model_fields_set
    updated = WebhookEntity(
        id=existing.id,
        name=payload.name if payload.name is not None else existing.name,
        target_url=next_url,
        events=tuple(payload.events) if payload.events is not None else existing.events,
        is_active=payload.is_active if payload.is_active is not None else existing.is_active,
        description=(payload.description if "description" in fields_set else existing.description),
        created_at=existing.created_at,
        updated_at=datetime.now(UTC),
    )
    return WebhookResponse.from_entity(await repo.update(updated))


@router.delete(
    "/{webhook_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a webhook subscription",
    responses=build_problem_responses(404, 422),
)
async def delete_webhook(
    webhook_id: UUID,
    repo: Annotated[WebhookRepository, Depends(get_webhook_repository)],
) -> None:
    if not await repo.delete(webhook_id):
        raise ResourceNotFoundError(f"Webhook '{webhook_id}' was not found.")


@router.post(
    "/{webhook_id}/test-preview",
    response_model=WebhookTestPreviewResponse,
    summary="Preview canonical event payload for a webhook without outbound dispatch",
    responses=build_problem_responses(404, 422),
)
async def preview_webhook_payload(
    webhook_id: UUID,
    repo: Annotated[WebhookRepository, Depends(get_webhook_repository)],
    event: Annotated[
        WebhookEvent | None,
        Query(description="Optional event type override; defaults to first subscribed event."),
    ] = None,
) -> WebhookTestPreviewResponse:
    entity = await repo.get(webhook_id)
    if entity is None:
        raise ResourceNotFoundError(f"Webhook '{webhook_id}' was not found.")

    selected_event = event if event is not None else entity.events[0]
    return WebhookTestPreviewResponse(
        delivery_id=uuid4(),
        webhook_id=entity.id,
        target_url=entity.target_url,
        event=selected_event,
        emitted_at=datetime.now(UTC),
        dry_run=True,
        payload=WebhookPreviewData(
            task_id=uuid4(),
            title="Sample task event preview",
            status=TaskStatus.COMPLETED
            if selected_event == WebhookEvent.TASK_COMPLETED
            else TaskStatus.PENDING,
        ),
    )
