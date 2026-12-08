# PostgreSQL 16 `EXPLAIN (ANALYZE, BUFFERS)` Report (50,000 Rows)

Benchmark executed reproducibly via [`scripts/benchmark_explain.py`](../scripts/benchmark_explain.py) against PostgreSQL 16 (`postgres:16-alpine`) populated with **50,000** synthetic task rows and fresh table statistics (`ANALYZE tasks`).

---

## Summary Comparison

| Workload | Plan Before Indexes | Plan After Indexes | Buffers (Before -> After) | Execution Time | Speedup |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **Query A:** Keyset cursor + `status = 'pending'` (`LIMIT 21`) | `Seq Scan` + `top-N heapsort` | `Index Scan` (`ix_tasks_created_id_desc`) | `1,180` -> `5` | `6.012 ms` -> `0.053 ms` | **113.4x** |
| **Query B:** Tag filter `tags @> '{security}'` + sort (`LIMIT 20`) | `Seq Scan` + `top-N heapsort` | `Index Scan` (`ix_tasks_created_id_desc`) | `1,180` -> `5` | `9.158 ms` -> `0.047 ms` | **194.9x** |
| **Query C:** CTE + Window Functions (`SUM() OVER`, `RANK() OVER`) | `Seq Scan` + `HashAggregate` + `WindowAgg` | `Seq Scan` + `HashAggregate` + `WindowAgg` | `1,180` | `11.036 ms` (full 50k aggregation) | — |

> **Planner insight (why Query B used `ix_tasks_created_id_desc` instead of `ix_tasks_tags_gin`):** Because `'security'` appeared in 20% of synthetic rows (`10,000 / 50,000`) and the query requested `ORDER BY created_at DESC, id DESC LIMIT 20`, PostgreSQL's cost-based optimizer proved it was cheaper to walk `ix_tasks_created_id_desc` in reverse order and stop after inspecting 96 tuples (`5` buffers, `0.047 ms`) than to build a 10,000-row bitmap from the GIN index and sort it. For rare tags (<1% selectivity), the GIN index avoids full-table scans.

---

## Query A — Keyset Cursor + Status Filter

```sql
SELECT id, title, status, priority, created_at
FROM tasks
WHERE status = 'pending'
  AND (created_at, id) < ($1, $2)
ORDER BY created_at DESC, id DESC
LIMIT 21;
```

### Before Indexes

```text
Limit  (cost=2223.73..2223.78 rows=21 width=60) (actual time=5.959..5.962 rows=21 loops=1)
  Buffers: shared hit=1180
  ->  Sort  (cost=2223.73..2239.37 rows=6258 width=60) (actual time=5.958..5.959 rows=21 loops=1)
        Sort Key: created_at DESC, id DESC
        Sort Method: top-N heapsort  Memory: 30kB
        Buffers: shared hit=1180
        ->  Seq Scan on tasks  (cost=0.00..2055.00 rows=6258 width=60) (actual time=0.006..5.009 rows=6250 loops=1)
              Filter: (((status)::text = 'pending'::text) AND (ROW(created_at, id) < ROW('2026-01-01 06:56:40+00'::timestamp with time zone, '3035350d-f591-4e1f-9a14-05dd46920eed'::uuid)))
              Rows Removed by Filter: 43750
              Buffers: shared hit=1180
Planning:
  Buffers: shared hit=54 read=1
Planning Time: 0.343 ms
Execution Time: 6.012 ms
```

### After Composite Indexes

```text
Limit  (cost=0.29..11.65 rows=21 width=59) (actual time=0.022..0.032 rows=21 loops=1)
  Buffers: shared hit=3 read=2
  ->  Index Scan using ix_tasks_created_id_desc on tasks  (cost=0.29..3401.10 rows=6287 width=59) (actual time=0.022..0.031 rows=21 loops=1)
        Index Cond: (ROW(created_at, id) < ROW('2026-01-01 06:56:40+00'::timestamp with time zone, '3035350d-f591-4e1f-9a14-05dd46920eed'::uuid))
        Filter: ((status)::text = 'pending'::text)
        Rows Removed by Filter: 63
        Buffers: shared hit=3 read=2
Planning:
  Buffers: shared hit=31 read=3
Planning Time: 0.307 ms
Execution Time: 0.053 ms
```

---

## Query B — Array Tag Containment + Keyset Ordering

```sql
SELECT id, title, tags, created_at
FROM tasks
WHERE tags @> ARRAY['security']::text[]
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

### Before Indexes

```text
Limit  (cost=2072.24..2072.29 rows=20 width=86) (actual time=9.137..9.139 rows=20 loops=1)
  Buffers: shared hit=1180
  ->  Sort  (cost=2072.24..2097.35 rows=10043 width=86) (actual time=9.137..9.138 rows=20 loops=1)
        Sort Key: created_at DESC, id DESC
        Sort Method: top-N heapsort  Memory: 30kB
        Buffers: shared hit=1180
        ->  Seq Scan on tasks  (cost=0.00..1805.00 rows=10043 width=86) (actual time=0.007..7.705 rows=10000 loops=1)
              Filter: (tags @> '{security}'::text[])
              Rows Removed by Filter: 40000
              Buffers: shared hit=1180
Planning:
  Buffers: shared hit=3
Planning Time: 0.073 ms
Execution Time: 9.158 ms
```

### After Composite & GIN Indexes

```text
Limit  (cost=0.29..9.52 rows=20 width=86) (actual time=0.016..0.036 rows=20 loops=1)
  Buffers: shared hit=4 read=1
  ->  Index Scan using ix_tasks_created_id_desc on tasks  (cost=0.29..4601.73 rows=9970 width=86) (actual time=0.016..0.034 rows=20 loops=1)
        Filter: (tags @> '{security}'::text[])
        Rows Removed by Filter: 76
        Buffers: shared hit=4 read=1
Planning:
  Buffers: shared hit=12
Planning Time: 0.112 ms
Execution Time: 0.047 ms
```

---

## Query C — Analytical Aggregation (CTE + Window Functions on 50,000 Rows)

```sql
WITH priority_counts AS (
    SELECT priority, COUNT(*)::int AS cnt
    FROM tasks
    GROUP BY priority
)
SELECT
    priority,
    cnt,
    ROUND((cnt::numeric / NULLIF(SUM(cnt) OVER (), 0)) * 100.0, 2)::float AS share_pct,
    RANK() OVER (ORDER BY cnt DESC)::int AS rank
FROM priority_counts
ORDER BY rank ASC, priority ASC;
```

```text
Sort  (cost=1930.33..1930.34 rows=4 width=21) (actual time=10.924..10.926 rows=4 loops=1)
  Sort Key: (((rank() OVER (?)))::integer), priority_counts.priority
  Sort Method: quicksort  Memory: 25kB
  Buffers: shared hit=1180
  ->  WindowAgg  (cost=1930.09..1930.29 rows=4 width=21) (actual time=10.890..10.907 rows=4 loops=1)
        Buffers: shared hit=1180
        ->  WindowAgg  (cost=1930.09..1930.16 rows=4 width=17) (actual time=10.870..10.875 rows=4 loops=1)
              Buffers: shared hit=1180
              ->  Sort  (cost=1930.09..1930.10 rows=4 width=9) (actual time=10.837..10.838 rows=4 loops=1)
                    Sort Key: priority_counts.cnt DESC
                    Sort Method: quicksort  Memory: 25kB
                    Buffers: shared hit=1180
                    ->  Subquery Scan on priority_counts  (cost=1930.00..1930.05 rows=4 width=9) (actual time=10.814..10.817 rows=4 loops=1)
                          Buffers: shared hit=1180
                          ->  HashAggregate  (cost=1930.00..1930.05 rows=4 width=9) (actual time=10.813..10.815 rows=4 loops=1)
                                Group Key: tasks.priority
                                Batches: 1  Memory Usage: 24kB
                                Buffers: shared hit=1180
                                ->  Seq Scan on tasks  (cost=0.00..1680.00 rows=50000 width=5) (actual time=0.004..3.481 rows=50000 loops=1)
                                      Buffers: shared hit=1180
Planning:
  Buffers: shared hit=18 read=1
Planning Time: 1.080 ms
Execution Time: 11.036 ms
```
