"""Store private task definitions and their first occurrences."""

import sqlalchemy as sa
from alembic import op

revision = "0002_tasks"
down_revision = "0001_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "categories",
        _id_column(),
        _owner_column(),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("normalized_name", sa.String(), nullable=False),
        sa.UniqueConstraint("user_id", "id", name="uq_categories_user_id_id"),
        sa.UniqueConstraint(
            "user_id", "normalized_name", name="uq_categories_user_id_normalized_name"
        ),
        sa.CheckConstraint("btrim(name) <> ''", name="ck_categories_name"),
        sa.CheckConstraint(
            "btrim(normalized_name) <> ''", name="ck_categories_normalized_name"
        ),
    )
    op.create_table(
        "tasks",
        _id_column(),
        _owner_column(),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("priority", sa.String(), server_default="medium", nullable=False),
        sa.Column("estimate_minutes", sa.Integer(), nullable=False),
        sa.Column("earliest_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline_kind", sa.String(), nullable=True),
        sa.Column("energy_required", sa.String(), nullable=True),
        sa.Column(
            "splittable", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("min_session_minutes", sa.Integer(), nullable=True),
        sa.Column("max_session_minutes", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("user_id", "id", name="uq_tasks_user_id_id"),
        sa.ForeignKeyConstraint(
            ("user_id", "category_id"),
            ("categories.user_id", "categories.id"),
            name="fk_tasks_owned_category",
        ),
        sa.CheckConstraint("btrim(title) <> ''", name="ck_tasks_title"),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')", name="ck_tasks_priority"
        ),
        sa.CheckConstraint("estimate_minutes > 0", name="ck_tasks_estimate"),
        _deadline_constraint("ck_tasks_deadline"),
        sa.CheckConstraint(
            "earliest_start_at IS NULL OR deadline_at IS NULL "
            "OR earliest_start_at < deadline_at",
            name="ck_tasks_date_order",
        ),
        sa.CheckConstraint(
            "energy_required IN ('low', 'medium', 'high')", name="ck_tasks_energy"
        ),
        sa.CheckConstraint(
            "(NOT splittable AND min_session_minutes IS NULL AND max_session_minutes IS NULL) "
            "OR (splittable AND min_session_minutes IS NOT NULL "
            "AND max_session_minutes IS NOT NULL AND min_session_minutes > 0 "
            "AND min_session_minutes <= max_session_minutes)",
            name="ck_tasks_split",
        ),
    )
    op.create_table(
        "task_occurrences",
        _id_column(),
        _owner_column(),
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("occurrence_key", sa.String(), server_default="once", nullable=False),
        sa.Column("status", sa.String(), server_default="pending", nullable=False),
        sa.Column("estimate_minutes", sa.Integer(), nullable=False),
        sa.Column("remaining_minutes", sa.Integer(), nullable=False),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deadline_kind", sa.String(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "version", sa.BigInteger(), server_default=sa.text("0"), nullable=False
        ),
        sa.UniqueConstraint("user_id", "id", name="uq_task_occurrences_user_id_id"),
        sa.UniqueConstraint(
            "task_id", "occurrence_key", name="uq_task_occurrences_task_id_key"
        ),
        sa.ForeignKeyConstraint(
            ("user_id", "task_id"),
            ("tasks.user_id", "tasks.id"),
            name="fk_task_occurrences_owned_task",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'paused', 'completed', 'cancelled')",
            name="ck_task_occurrences_status",
        ),
        sa.CheckConstraint("estimate_minutes > 0", name="ck_task_occurrences_estimate"),
        sa.CheckConstraint(
            "remaining_minutes >= 0", name="ck_task_occurrences_remaining"
        ),
        _deadline_constraint("ck_task_occurrences_deadline"),
        sa.CheckConstraint("version >= 0", name="ck_task_occurrences_version"),
    )
    op.create_index(
        "ix_task_occurrences_user_status_deadline",
        "task_occurrences",
        ["user_id", "status", "deadline_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_task_occurrences_user_status_deadline", table_name="task_occurrences"
    )
    op.drop_table("task_occurrences")
    op.drop_table("tasks")
    op.drop_table("categories")


def _id_column() -> sa.Column[object]:
    return sa.Column(
        "id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True
    )


def _owner_column() -> sa.Column[object]:
    return sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False)


def _deadline_constraint(name: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(
        "(deadline_at IS NULL AND deadline_kind IS NULL) OR "
        "(deadline_at IS NOT NULL AND deadline_kind IS NOT NULL "
        "AND deadline_kind IN ('hard', 'soft'))",
        name=name,
    )
