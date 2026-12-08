"""Versioned REST endpoints for Task management and analytics."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Response, status

from pulsehook.api.dependencies import get_analytics_repository, get_task_repository
from pulsehook.api.v1.schemas import TaskCreate, TaskResponse, TaskStatsResponse, TaskUpdate
from pulsehook.core.pagination import (
    CursorPage,
    OffsetPage,
    PaginationMode,
    encode_cursor,
)
from pulsehook.core.problems import build_problem_responses
from pulsehook.domain.exceptions import InvalidPaginationError, ResourceNotFoundError
from pulsehook.domain.models import TaskEntity, TaskPriority, TaskStatus
from pulsehook.domain.ports import AnalyticsRepository, TaskFilter, TaskRepository
from pulsehook.domain.rules import validate_task_transition

router = APIRouter(prefix="/tasks", tags=["Tasks"])


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task",
    responses=build_problem_responses(400, 422),
)
async def create_task(
    payload: TaskCreate,
    response: Response,
    repo: Annotated[TaskRepository, Depends(get_task_repository)],
) -> TaskResponse:
    now = datetime.now(UTC)
    entity = TaskEntity(
        id=uuid4(),
        title=payload.title,
        description=payload.description,
        status=TaskStatus.PENDING,
        priority=payload.priority,
        tags=tuple(payload.tags),
        due_at=payload.due_at,
        created_at=now,
        updated_at=now,
    )
    created = await repo.create(entity)
    response.headers["Location"] = f"/api/v1/tasks/{created.id}"
    return TaskResponse.from_entity(created)


@router.get(
    "",
    response_model=CursorPage[TaskResponse] | OffsetPage[TaskResponse],
    summary="List tasks with cursor or offset pagination",
    responses=build_problem_responses(400, 422),
)
async def list_tasks(
    repo: Annotated[TaskRepository, Depends(get_task_repository)],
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
    status_filter: Annotated[
        TaskStatus | None,
        Query(alias="status", description="Filter by task status."),
    ] = None,
    priority: Annotated[
        TaskPriority | None,
        Query(description="Filter by task priority."),
    ] = None,
    tag: Annotated[
        str | None,
        Query(min_length=1, max_length=32, description="Filter by exact lowercase tag."),
    ] = None,
    search: Annotated[
        str | None,
        Query(alias="q", min_length=1, max_length=100, description="Case-insensitive text search."),
    ] = None,
) -> CursorPage[TaskResponse] | OffsetPage[TaskResponse]:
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

    filters = TaskFilter(
        status=status_filter,
        priority=priority,
        tag=tag.strip().lower() if tag else None,
        search=search,
    )

    if pagination == PaginationMode.OFFSET:
        resolved_offset = offset or 0
        items, total = await repo.list_offset(filters, limit=limit, offset=resolved_offset)
        return OffsetPage(
            items=[TaskResponse.from_entity(item) for item in items],
            total=total,
            limit=limit,
            offset=resolved_offset,
            has_next=(resolved_offset + limit) < total,
            has_prev=resolved_offset > 0 and total > 0,
        )

    items, has_more = await repo.list_cursor(filters, limit=limit, cursor=cursor)
    next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if has_more and items else None
    return CursorPage(
        items=[TaskResponse.from_entity(item) for item in items],
        limit=limit,
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.get(
    "/stats",
    response_model=TaskStatsResponse,
    tags=["Analytics"],
    summary="Get aggregated task analytics (CTEs & Window Functions)",
)
async def get_task_stats(
    analytics: Annotated[AnalyticsRepository, Depends(get_analytics_repository)],
) -> TaskStatsResponse:
    return TaskStatsResponse.from_domain(await analytics.get_task_analytics())


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Retrieve a task by ID",
    responses=build_problem_responses(404, 422),
)
async def get_task(
    task_id: UUID,
    repo: Annotated[TaskRepository, Depends(get_task_repository)],
) -> TaskResponse:
    entity = await repo.get(task_id)
    if entity is None:
        raise ResourceNotFoundError(f"Task '{task_id}' was not found.")
    return TaskResponse.from_entity(entity)


@router.patch(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Update task fields or transition status",
    responses=build_problem_responses(400, 404, 409, 422),
)
async def update_task(
    task_id: UUID,
    payload: TaskUpdate,
    repo: Annotated[TaskRepository, Depends(get_task_repository)],
) -> TaskResponse:
    existing = await repo.get(task_id)
    if existing is None:
        raise ResourceNotFoundError(f"Task '{task_id}' was not found.")

    next_status = payload.status if payload.status is not None else existing.status
    validate_task_transition(existing.status, next_status)

    fields_set = payload.model_fields_set
    updated = TaskEntity(
        id=existing.id,
        title=payload.title if payload.title is not None else existing.title,
        description=(payload.description if "description" in fields_set else existing.description),
        status=next_status,
        priority=payload.priority if payload.priority is not None else existing.priority,
        tags=tuple(payload.tags) if payload.tags is not None else existing.tags,
        due_at=payload.due_at if "due_at" in fields_set else existing.due_at,
        created_at=existing.created_at,
        updated_at=datetime.now(UTC),
    )
    return TaskResponse.from_entity(await repo.update(updated))


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a task by ID",
    responses=build_problem_responses(404, 422),
)
async def delete_task(
    task_id: UUID,
    repo: Annotated[TaskRepository, Depends(get_task_repository)],
) -> None:
    if not await repo.delete(task_id):
        raise ResourceNotFoundError(f"Task '{task_id}' was not found.")
