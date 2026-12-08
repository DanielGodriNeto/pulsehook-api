"""Initial tasks and webhooks schema with composite and GIN indexes.

Revision ID: 20261208_0001
Revises:
Create Date: 2026-12-08 13:36:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261208_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("tags", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'cancelled')",
            name="ck_tasks_valid_status",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="ck_tasks_valid_priority",
        ),
    )
    op.create_index(
        "ix_tasks_created_id_desc",
        "tasks",
        [sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
    )
    op.create_index(
        "ix_tasks_status_created_id_desc",
        "tasks",
        ["status", sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
    )
    op.create_index(
        "ix_tasks_priority_created_id_desc",
        "tasks",
        ["priority", sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
    )
    op.create_index(
        "ix_tasks_tags_gin",
        "tasks",
        ["tags"],
        postgresql_using="gin",
    )

    op.create_table(
        "webhooks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("target_url", sa.String(length=512), nullable=False),
        sa.Column("events", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("target_url", name="uq_webhooks_target_url"),
    )
    op.create_index(
        "ix_webhooks_created_id_desc",
        "webhooks",
        [sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
    )
    op.create_index(
        "ix_webhooks_active_created_id_desc",
        "webhooks",
        ["is_active", sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
    )
    op.create_index(
        "ix_webhooks_events_gin",
        "webhooks",
        ["events"],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_webhooks_events_gin", table_name="webhooks")
    op.drop_index("ix_webhooks_active_created_id_desc", table_name="webhooks")
    op.drop_index("ix_webhooks_created_id_desc", table_name="webhooks")
    op.drop_table("webhooks")

    op.drop_index("ix_tasks_tags_gin", table_name="tasks")
    op.drop_index("ix_tasks_priority_created_id_desc", table_name="tasks")
    op.drop_index("ix_tasks_status_created_id_desc", table_name="tasks")
    op.drop_index("ix_tasks_created_id_desc", table_name="tasks")
    op.drop_table("tasks")
