"""SQLAlchemy 2.0 async repositories implementing keyset cursor pagination and CTE analytics."""

from uuid import UUID

from sqlalchemy import ColumnElement, delete, func, or_, select, text, tuple_
from sqlalchemy.exc import IntegrityError

from pulsehook.adapters.postgres.database import DatabaseSessionManager
from pulsehook.adapters.postgres.models import TaskModel, WebhookModel
from pulsehook.core.pagination import decode_cursor
from pulsehook.domain.exceptions import ConflictError
from pulsehook.domain.models import (
    EventSubscriptionStat,
    PriorityStat,
    StatusStat,
    TaskAnalytics,
    TaskEntity,
    TaskPriority,
    TaskStatus,
    WebhookAnalytics,
    WebhookEntity,
    WebhookEvent,
)
from pulsehook.domain.ports import TaskFilter, WebhookFilter


def _to_task_entity(row: TaskModel) -> TaskEntity:
    return TaskEntity(
        id=row.id,
        title=row.title,
        description=row.description,
        status=TaskStatus(row.status),
        priority=TaskPriority(row.priority),
        tags=tuple(row.tags),
        due_at=row.due_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _to_webhook_entity(row: WebhookModel) -> WebhookEntity:
    return WebhookEntity(
        id=row.id,
        name=row.name,
        target_url=row.target_url,
        events=tuple(WebhookEvent(ev) for ev in row.events),
        is_active=row.is_active,
        description=row.description,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _build_task_conditions(filters: TaskFilter) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.status is not None:
        conditions.append(TaskModel.status == filters.status.value)
    if filters.priority is not None:
        conditions.append(TaskModel.priority == filters.priority.value)
    if filters.tag is not None:
        conditions.append(TaskModel.tags.contains([filters.tag]))
    if filters.search is not None:
        pattern = f"%{filters.search}%"
        conditions.append(
            or_(
                TaskModel.title.ilike(pattern),
                TaskModel.description.ilike(pattern),
            )
        )
    return conditions


def _build_webhook_conditions(filters: WebhookFilter) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filters.is_active is not None:
        conditions.append(WebhookModel.is_active.is_(filters.is_active))
    if filters.event is not None:
        conditions.append(WebhookModel.events.contains([filters.event.value]))
    return conditions


class PostgresTaskRepository:
    """Async PostgreSQL implementation of TaskRepository with SQL keyset pagination."""

    def __init__(self, db: DatabaseSessionManager) -> None:
        self._db = db

    async def create(self, entity: TaskEntity) -> TaskEntity:
        model = TaskModel(
            id=entity.id,
            title=entity.title,
            description=entity.description,
            status=entity.status.value,
            priority=entity.priority.value,
            tags=list(entity.tags),
            due_at=entity.due_at,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )
        async with self._db.session() as session:
            session.add(model)
            await session.commit()
            await session.refresh(model)
            return _to_task_entity(model)

    async def get(self, task_id: UUID) -> TaskEntity | None:
        async with self._db.session() as session:
            row = await session.get(TaskModel, task_id)
            return _to_task_entity(row) if row is not None else None

    async def list_cursor(
        self,
        filters: TaskFilter,
        *,
        limit: int,
        cursor: str | None,
    ) -> tuple[list[TaskEntity], bool]:
        conditions = _build_task_conditions(filters)
        if cursor is not None:
            pos = decode_cursor(cursor)
            conditions.append(tuple_(TaskModel.created_at, TaskModel.id) < (pos.created_at, pos.id))

        stmt = (
            select(TaskModel)
            .where(*conditions)
            .order_by(TaskModel.created_at.desc(), TaskModel.id.desc())
            .limit(limit + 1)
        )
        async with self._db.session() as session:
            rows = list((await session.scalars(stmt)).all())

        has_more = len(rows) > limit
        return [_to_task_entity(r) for r in rows[:limit]], has_more

    async def list_offset(
        self,
        filters: TaskFilter,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[TaskEntity], int]:
        conditions = _build_task_conditions(filters)
        count_stmt = select(func.count()).select_from(TaskModel).where(*conditions)
        data_stmt = (
            select(TaskModel)
            .where(*conditions)
            .order_by(TaskModel.created_at.desc(), TaskModel.id.desc())
            .offset(offset)
            .limit(limit)
        )
        async with self._db.session() as session:
            total = int(await session.scalar(count_stmt) or 0)
            rows = list((await session.scalars(data_stmt)).all())
        return [_to_task_entity(r) for r in rows], total

    async def update(self, entity: TaskEntity) -> TaskEntity:
        async with self._db.session() as session:
            row = await session.get(TaskModel, entity.id)
            if row is None:
                raise ConflictError(f"Task '{entity.id}' disappeared during update.")
            row.title = entity.title
            row.description = entity.description
            row.status = entity.status.value
            row.priority = entity.priority.value
            row.tags = list(entity.tags)
            row.due_at = entity.due_at
            row.updated_at = entity.updated_at
            await session.commit()
            await session.refresh(row)
            return _to_task_entity(row)

    async def delete(self, task_id: UUID) -> bool:
        async with self._db.session() as session:
            row = await session.get(TaskModel, task_id)
            if row is None:
                return False
            await session.delete(row)
            await session.commit()
            return True

    async def clear(self) -> None:
        async with self._db.session() as session:
            await session.execute(delete(TaskModel))
            await session.commit()


class PostgresWebhookRepository:
    """Async PostgreSQL implementation of WebhookRepository."""

    def __init__(self, db: DatabaseSessionManager) -> None:
        self._db = db

    async def create(self, entity: WebhookEntity) -> WebhookEntity:
        model = WebhookModel(
            id=entity.id,
            name=entity.name,
            target_url=entity.target_url.rstrip("/"),
            events=[ev.value for ev in entity.events],
            is_active=entity.is_active,
            description=entity.description,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )
        async with self._db.session() as session:
            session.add(model)
            try:
                await session.commit()
            except IntegrityError as exc:
                await session.rollback()
                raise ConflictError(
                    f"A webhook targeting '{entity.target_url}' is already registered."
                ) from exc
            await session.refresh(model)
            return _to_webhook_entity(model)

    async def get(self, webhook_id: UUID) -> WebhookEntity | None:
        async with self._db.session() as session:
            row = await session.get(WebhookModel, webhook_id)
            return _to_webhook_entity(row) if row is not None else None

    async def find_by_target_url(self, target_url: str) -> WebhookEntity | None:
        normalized = target_url.rstrip("/")
        stmt = select(WebhookModel).where(
            WebhookModel.target_url.in_([normalized, f"{normalized}/"])
        )
        async with self._db.session() as session:
            row = await session.scalar(stmt)
            return _to_webhook_entity(row) if row is not None else None

    async def list_cursor(
        self,
        filters: WebhookFilter,
        *,
        limit: int,
        cursor: str | None,
    ) -> tuple[list[WebhookEntity], bool]:
        conditions = _build_webhook_conditions(filters)
        if cursor is not None:
            pos = decode_cursor(cursor)
            conditions.append(
                tuple_(WebhookModel.created_at, WebhookModel.id) < (pos.created_at, pos.id)
            )

        stmt = (
            select(WebhookModel)
            .where(*conditions)
            .order_by(WebhookModel.created_at.desc(), WebhookModel.id.desc())
            .limit(limit + 1)
        )
        async with self._db.session() as session:
            rows = list((await session.scalars(stmt)).all())

        has_more = len(rows) > limit
        return [_to_webhook_entity(r) for r in rows[:limit]], has_more

    async def list_offset(
        self,
        filters: WebhookFilter,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[WebhookEntity], int]:
        conditions = _build_webhook_conditions(filters)
        count_stmt = select(func.count()).select_from(WebhookModel).where(*conditions)
        data_stmt = (
            select(WebhookModel)
            .where(*conditions)
            .order_by(WebhookModel.created_at.desc(), WebhookModel.id.desc())
            .offset(offset)
            .limit(limit)
        )
        async with self._db.session() as session:
            total = int(await session.scalar(count_stmt) or 0)
            rows = list((await session.scalars(data_stmt)).all())
        return [_to_webhook_entity(r) for r in rows], total

    async def update(self, entity: WebhookEntity) -> WebhookEntity:
        async with self._db.session() as session:
            row = await session.get(WebhookModel, entity.id)
            if row is None:
                raise ConflictError(f"Webhook '{entity.id}' disappeared during update.")
            row.name = entity.name
            row.target_url = entity.target_url.rstrip("/")
            row.events = [ev.value for ev in entity.events]
            row.is_active = entity.is_active
            row.description = entity.description
            row.updated_at = entity.updated_at
            try:
                await session.commit()
            except IntegrityError as exc:
                await session.rollback()
                raise ConflictError(
                    f"A webhook targeting '{entity.target_url}' is already registered."
                ) from exc
            await session.refresh(row)
            return _to_webhook_entity(row)

    async def delete(self, webhook_id: UUID) -> bool:
        async with self._db.session() as session:
            row = await session.get(WebhookModel, webhook_id)
            if row is None:
                return False
            await session.delete(row)
            await session.commit()
            return True

    async def clear(self) -> None:
        async with self._db.session() as session:
            await session.execute(delete(WebhookModel))
            await session.commit()


_TASK_SUMMARY_SQL = text(
    """
    WITH totals AS (
        SELECT
            COUNT(*)::int AS total_tasks,
            COUNT(*) FILTER (WHERE status = 'completed')::int AS completed_tasks,
            COUNT(*) FILTER (WHERE created_at >= NOW() - INTERVAL '7 days')::int AS recent_tasks
        FROM tasks
    )
    SELECT
        total_tasks,
        COALESCE(
            ROUND((completed_tasks::numeric / NULLIF(total_tasks, 0)) * 100.0, 2),
            0.0
        )::float AS completion_rate_pct,
        recent_tasks
    FROM totals
    """
)

_TASK_STATUS_CTE_SQL = text(
    """
    WITH status_counts AS (
        SELECT status, COUNT(*)::int AS cnt
        FROM tasks
        GROUP BY status
    ),
    status_with_window AS (
        SELECT
            status,
            cnt,
            ROUND((cnt::numeric / NULLIF(SUM(cnt) OVER (), 0)) * 100.0, 2)::float AS share_pct
        FROM status_counts
    )
    SELECT status, cnt, share_pct
    FROM status_with_window
    ORDER BY cnt DESC, status ASC
    """
)

_TASK_PRIORITY_CTE_SQL = text(
    """
    WITH priority_counts AS (
        SELECT priority, COUNT(*)::int AS cnt
        FROM tasks
        GROUP BY priority
    ),
    priority_ranked AS (
        SELECT
            priority,
            cnt,
            ROUND((cnt::numeric / NULLIF(SUM(cnt) OVER (), 0)) * 100.0, 2)::float AS share_pct,
            RANK() OVER (ORDER BY cnt DESC)::int AS rank
        FROM priority_counts
    )
    SELECT priority, cnt, share_pct, rank
    FROM priority_ranked
    ORDER BY rank ASC, priority ASC
    """
)

_WEBHOOK_SUMMARY_SQL = text(
    """
    WITH totals AS (
        SELECT
            COUNT(*)::int AS total_webhooks,
            COUNT(*) FILTER (WHERE is_active IS TRUE)::int AS active_webhooks
        FROM webhooks
    )
    SELECT
        total_webhooks,
        active_webhooks,
        (total_webhooks - active_webhooks)::int AS inactive_webhooks,
        COALESCE(
            ROUND((active_webhooks::numeric / NULLIF(total_webhooks, 0)) * 100.0, 2),
            0.0
        )::float AS active_rate_pct
    FROM totals
    """
)

_WEBHOOK_EVENTS_CTE_SQL = text(
    """
    WITH expanded_events AS (
        SELECT UNNEST(events) AS event_name
        FROM webhooks
    ),
    event_counts AS (
        SELECT event_name, COUNT(*)::int AS subscriber_count
        FROM expanded_events
        GROUP BY event_name
    ),
    event_ranked AS (
        SELECT
            event_name,
            subscriber_count,
            ROUND(
                (subscriber_count::numeric / NULLIF(SUM(subscriber_count) OVER (), 0)) * 100.0,
                2
            )::float AS share_pct,
            DENSE_RANK() OVER (ORDER BY subscriber_count DESC)::int AS rank
        FROM event_counts
    )
    SELECT event_name, subscriber_count, share_pct, rank
    FROM event_ranked
    ORDER BY rank ASC, event_name ASC
    """
)


class PostgresAnalyticsRepository:
    """Async PostgreSQL analytics repository executing CTE and Window Function queries."""

    def __init__(self, db: DatabaseSessionManager) -> None:
        self._db = db

    async def get_task_analytics(self) -> TaskAnalytics:
        async with self._db.session() as session:
            summary_row = (await session.execute(_TASK_SUMMARY_SQL)).mappings().one()
            status_rows = (await session.execute(_TASK_STATUS_CTE_SQL)).mappings().all()
            priority_rows = (await session.execute(_TASK_PRIORITY_CTE_SQL)).mappings().all()

        by_status = tuple(
            StatusStat(
                status=TaskStatus(str(row["status"])),
                count=int(row["cnt"]),
                share_pct=float(row["share_pct"]),
            )
            for row in status_rows
        )
        by_priority = tuple(
            PriorityStat(
                priority=TaskPriority(str(row["priority"])),
                count=int(row["cnt"]),
                share_pct=float(row["share_pct"]),
                rank=int(row["rank"]),
            )
            for row in priority_rows
        )
        return TaskAnalytics(
            total_tasks=int(summary_row["total_tasks"]),
            completion_rate_pct=float(summary_row["completion_rate_pct"]),
            created_last_7_days=int(summary_row["recent_tasks"]),
            by_status=by_status,
            by_priority=by_priority,
        )

    async def get_webhook_analytics(self) -> WebhookAnalytics:
        async with self._db.session() as session:
            summary_row = (await session.execute(_WEBHOOK_SUMMARY_SQL)).mappings().one()
            event_rows = (await session.execute(_WEBHOOK_EVENTS_CTE_SQL)).mappings().all()

        by_event = tuple(
            EventSubscriptionStat(
                event=WebhookEvent(str(row["event_name"])),
                subscriber_count=int(row["subscriber_count"]),
                share_pct=float(row["share_pct"]),
                rank=int(row["rank"]),
            )
            for row in event_rows
        )
        return WebhookAnalytics(
            total_webhooks=int(summary_row["total_webhooks"]),
            active_webhooks=int(summary_row["active_webhooks"]),
            inactive_webhooks=int(summary_row["inactive_webhooks"]),
            active_rate_pct=float(summary_row["active_rate_pct"]),
            by_event=by_event,
        )
