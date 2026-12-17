"""Database mappings for identity, replay protection and owned tasks."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    private_chat_id: Mapped[int] = mapped_column(BigInteger)
    planning_version: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserPreferences(Base):
    __tablename__ = "user_preferences"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    timezone: Mapped[str]


class ProcessedAction(Base):
    __tablename__ = "processed_actions"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    operation_key: Mapped[str] = mapped_column(primary_key=True)
    result_ref: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("user_id", "id", name="uq_categories_user_id_id"),
        UniqueConstraint(
            "user_id", "normalized_name", name="uq_categories_user_id_normalized_name"
        ),
        CheckConstraint("btrim(name) <> ''", name="ck_categories_name"),
        CheckConstraint(
            "btrim(normalized_name) <> ''", name="ck_categories_normalized_name"
        ),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str]
    normalized_name: Mapped[str]


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        UniqueConstraint("user_id", "id", name="uq_tasks_user_id_id"),
        ForeignKeyConstraint(
            ("user_id", "category_id"),
            ("categories.user_id", "categories.id"),
            name="fk_tasks_owned_category",
        ),
        CheckConstraint("btrim(title) <> ''", name="ck_tasks_title"),
        CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')", name="ck_tasks_priority"
        ),
        CheckConstraint("estimate_minutes > 0", name="ck_tasks_estimate"),
        CheckConstraint(
            "(deadline_at IS NULL AND deadline_kind IS NULL) OR "
            "(deadline_at IS NOT NULL AND deadline_kind IS NOT NULL "
            "AND deadline_kind IN ('hard', 'soft'))",
            name="ck_tasks_deadline",
        ),
        CheckConstraint(
            "earliest_start_at IS NULL OR deadline_at IS NULL "
            "OR earliest_start_at < deadline_at",
            name="ck_tasks_date_order",
        ),
        CheckConstraint(
            "energy_required IN ('low', 'medium', 'high')", name="ck_tasks_energy"
        ),
        CheckConstraint(
            "(NOT splittable AND min_session_minutes IS NULL AND max_session_minutes IS NULL) "
            "OR (splittable AND min_session_minutes IS NOT NULL "
            "AND max_session_minutes IS NOT NULL AND min_session_minutes > 0 "
            "AND min_session_minutes <= max_session_minutes)",
            name="ck_tasks_split",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    category_id: Mapped[UUID | None]
    title: Mapped[str]
    description: Mapped[str | None]
    priority: Mapped[str] = mapped_column(server_default="medium")
    estimate_minutes: Mapped[int]
    earliest_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_kind: Mapped[str | None]
    energy_required: Mapped[str | None]
    splittable: Mapped[bool] = mapped_column(server_default=text("false"))
    min_session_minutes: Mapped[int | None]
    max_session_minutes: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TaskOccurrence(Base):
    __tablename__ = "task_occurrences"
    __table_args__ = (
        UniqueConstraint("user_id", "id", name="uq_task_occurrences_user_id_id"),
        UniqueConstraint(
            "task_id", "occurrence_key", name="uq_task_occurrences_task_id_key"
        ),
        ForeignKeyConstraint(
            ("user_id", "task_id"),
            ("tasks.user_id", "tasks.id"),
            name="fk_task_occurrences_owned_task",
        ),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'paused', 'completed', 'cancelled')",
            name="ck_task_occurrences_status",
        ),
        CheckConstraint("estimate_minutes > 0", name="ck_task_occurrences_estimate"),
        CheckConstraint("remaining_minutes >= 0", name="ck_task_occurrences_remaining"),
        CheckConstraint(
            "(deadline_at IS NULL AND deadline_kind IS NULL) OR "
            "(deadline_at IS NOT NULL AND deadline_kind IS NOT NULL "
            "AND deadline_kind IN ('hard', 'soft'))",
            name="ck_task_occurrences_deadline",
        ),
        CheckConstraint("version >= 0", name="ck_task_occurrences_version"),
        Index(
            "ix_task_occurrences_user_status_deadline",
            "user_id",
            "status",
            "deadline_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    task_id: Mapped[UUID]
    occurrence_key: Mapped[str] = mapped_column(server_default="once")
    status: Mapped[str] = mapped_column(server_default="pending")
    estimate_minutes: Mapped[int]
    remaining_minutes: Mapped[int]
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_kind: Mapped[str | None]
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))


class ConversationDraft(Base):
    __tablename__ = "conversation_drafts"
    __table_args__ = (
        CheckConstraint(
            "flow IN ('create', 'edit', 'archive', 'complete')",
            name="ck_conversation_drafts_flow",
        ),
        CheckConstraint("btrim(step) <> ''", name="ck_conversation_drafts_step"),
        CheckConstraint(
            "jsonb_typeof(validated_fields) = 'object'",
            name="ck_conversation_drafts_fields",
        ),
        CheckConstraint("version >= 0", name="ck_conversation_drafts_version"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    id: Mapped[UUID] = mapped_column(
        unique=True, server_default=text("gen_random_uuid()")
    )
    flow: Mapped[str]
    step: Mapped[str]
    validated_fields: Mapped[dict[str, Any]] = mapped_column(JSONB)
    version: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
