"""Benchmark EXPLAIN (ANALYZE, BUFFERS) on PostgreSQL 16 before and after indexes."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import asyncpg

DEFAULT_DSN = "postgresql://pulsehook:pulsehook@localhost:5432/pulsehook"
ROW_COUNT = 50_000


def _raw_dsn() -> str:
    url = os.getenv("DATABASE_URL", DEFAULT_DSN)
    return url.replace("postgresql+asyncpg://", "postgresql://")


async def _run_explain(conn: asyncpg.Connection, sql: str, *args: object) -> list[str]:
    rows = await conn.fetch(f"EXPLAIN (ANALYZE, BUFFERS) {sql}", *args)
    return [str(r["QUERY PLAN"]) for r in rows]


async def main() -> None:
    conn = await asyncpg.connect(_raw_dsn())
    try:
        await conn.execute("TRUNCATE TABLE tasks")

        base_ts = datetime(2026, 1, 1, tzinfo=UTC)
        statuses = ("pending", "in_progress", "completed", "cancelled")
        priorities = ("low", "medium", "high", "urgent")
        tag_pool = (
            ["ops", "infra"],
            ["aws", "docker"],
            ["api", "python"],
            ["backend", "sql"],
            ["security", "oidc"],
        )

        records = [
            (
                uuid4(),
                f"Benchmark Task #{i}",
                f"Synthetic workload record {i}",
                statuses[i % len(statuses)],
                priorities[i % len(priorities)],
                tag_pool[i % len(tag_pool)],
                None,
                base_ts + timedelta(seconds=i),
                base_ts + timedelta(seconds=i),
            )
            for i in range(ROW_COUNT)
        ]

        await conn.copy_records_to_table(
            "tasks",
            records=records,
            columns=[
                "id",
                "title",
                "description",
                "status",
                "priority",
                "tags",
                "due_at",
                "created_at",
                "updated_at",
            ],
        )

        cursor_ts = base_ts + timedelta(seconds=ROW_COUNT // 2)
        cursor_id = uuid4()

        query_a = (
            "SELECT id, title, status, priority, created_at FROM tasks "
            "WHERE status = 'pending' AND (created_at, id) < ($1, $2) "
            "ORDER BY created_at DESC, id DESC LIMIT 21"
        )
        query_b = (
            "SELECT id, title, tags, created_at FROM tasks "
            "WHERE tags @> ARRAY['security']::text[] "
            "ORDER BY created_at DESC, id DESC LIMIT 20"
        )

        # 1. Drop secondary indexes -> measure Seq Scan baseline
        await conn.execute("DROP INDEX IF EXISTS ix_tasks_created_id_desc")
        await conn.execute("DROP INDEX IF EXISTS ix_tasks_status_created_id_desc")
        await conn.execute("DROP INDEX IF EXISTS ix_tasks_priority_created_id_desc")
        await conn.execute("DROP INDEX IF EXISTS ix_tasks_tags_gin")
        await conn.execute("ANALYZE tasks")

        before_a = await _run_explain(conn, query_a, cursor_ts, cursor_id)
        before_b = await _run_explain(conn, query_b)

        # 2. Recreate composite & GIN indexes -> measure Index Scan
        await conn.execute(
            "CREATE INDEX ix_tasks_created_id_desc ON tasks (created_at DESC, id DESC)"
        )
        await conn.execute(
            "CREATE INDEX ix_tasks_status_created_id_desc "
            "ON tasks (status, created_at DESC, id DESC)"
        )
        await conn.execute(
            "CREATE INDEX ix_tasks_priority_created_id_desc "
            "ON tasks (priority, created_at DESC, id DESC)"
        )
        await conn.execute("CREATE INDEX ix_tasks_tags_gin ON tasks USING gin (tags)")
        await conn.execute("ANALYZE tasks")

        after_a = await _run_explain(conn, query_a, cursor_ts, cursor_id)
        after_b = await _run_explain(conn, query_b)

        query_cte = (
            "WITH priority_counts AS ("
            "  SELECT priority, COUNT(*)::int AS cnt FROM tasks GROUP BY priority"
            ") "
            "SELECT priority, cnt, "
            "ROUND((cnt::numeric / NULLIF(SUM(cnt) OVER (), 0)) * 100.0, 2)::float AS share_pct, "
            "RANK() OVER (ORDER BY cnt DESC)::int AS rank "
            "FROM priority_counts ORDER BY rank ASC, priority ASC"
        )
        cte_plan = await _run_explain(conn, query_cte)

        print("=== QUERY A (BEFORE INDEXES) ===")
        print("\n".join(before_a))
        print("\n=== QUERY A (AFTER INDEXES) ===")
        print("\n".join(after_a))
        print("\n=== QUERY B (BEFORE INDEXES) ===")
        print("\n".join(before_b))
        print("\n=== QUERY B (AFTER INDEXES) ===")
        print("\n".join(after_b))
        print("\n=== QUERY C (CTE + WINDOW FUNCTION ON 50K ROWS) ===")
        print("\n".join(cte_plan))

        await conn.execute("TRUNCATE TABLE tasks")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
