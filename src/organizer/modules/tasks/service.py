"""Owner-scoped task operations for a caller-managed database transaction."""

from dataclasses import dataclass
from datetime import UTC, datetime
from unicodedata import normalize
from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from organizer.infrastructure.database.models import (
    Category,
    ProcessedAction,
    Task,
    TaskOccurrence,
    User,
)
from organizer.modules.tasks.commands import TaskInput, TaskValidationError, fits_split

_OCCURRENCE_KEY = "once"
_OPEN_STATUSES = {"pending", "in_progress", "paused"}
_MAX_CATEGORY_NAME_BYTES = 512


class TaskNotFoundError(LookupError):
    """The owner or an owner-scoped object is unavailable."""


class TaskConflictError(ValueError):
    """An operation conflicts with the current task state."""


@dataclass(frozen=True, slots=True)
class TaskView:
    task: Task
    occurrence: TaskOccurrence


async def _lock_owner(session: AsyncSession, owner_id: UUID) -> User:
    owner = await session.scalar(
        select(User)
        .where(User.id == owner_id, User.disabled_at.is_(None))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if owner is None:
        raise TaskNotFoundError("Owner is unavailable")
    return owner


async def _check_category(
    session: AsyncSession, owner_id: UUID, category_id: UUID | None
) -> None:
    if category_id is None:
        return
    found = await session.scalar(
        select(Category.id).where(
            Category.user_id == owner_id, Category.id == category_id
        )
    )
    if found is None:
        raise TaskNotFoundError("Category is unavailable")


async def create_category(session: AsyncSession, owner_id: UUID, name: str) -> Category:
    name = " ".join(name.split())
    if not name:
        raise TaskValidationError("category", "name is required")
    normalized_name = normalize("NFKC", name).casefold()
    if "\0" in normalized_name:
        raise TaskValidationError("category", "name contains a null character")
    if len(normalized_name.encode()) > _MAX_CATEGORY_NAME_BYTES:
        raise TaskValidationError("category", "name is too long")
    await _lock_owner(session, owner_id)
    existing = await session.scalar(
        select(Category).where(
            Category.user_id == owner_id, Category.normalized_name == normalized_name
        )
    )
    if existing is not None:
        return existing
    category = Category(user_id=owner_id, name=name, normalized_name=normalized_name)
    session.add(category)
    await session.flush()
    return category


async def list_categories(session: AsyncSession, owner_id: UUID) -> list[Category]:
    categories = await session.scalars(
        select(Category)
        .join(User, User.id == Category.user_id)
        .where(Category.user_id == owner_id, User.disabled_at.is_(None))
        .order_by(Category.normalized_name, Category.id)
    )
    return list(categories)


def _task_view_query(owner_id: UUID) -> Select[tuple[Task, TaskOccurrence]]:
    return (
        select(Task, TaskOccurrence)
        .join(
            TaskOccurrence,
            (TaskOccurrence.user_id == Task.user_id)
            & (TaskOccurrence.task_id == Task.id),
        )
        .join(User, User.id == Task.user_id)
        .where(
            Task.user_id == owner_id,
            TaskOccurrence.occurrence_key == _OCCURRENCE_KEY,
            User.disabled_at.is_(None),
        )
        .execution_options(populate_existing=True)
    )


async def get_task(
    session: AsyncSession, owner_id: UUID, task_id: UUID
) -> TaskView | None:
    result = await session.execute(_task_view_query(owner_id).where(Task.id == task_id))
    row = result.one_or_none()
    return TaskView(*row) if row is not None else None


async def list_tasks(
    session: AsyncSession, owner_id: UUID, *, include_archived: bool = False
) -> list[TaskView]:
    query = _task_view_query(owner_id).order_by(Task.created_at.desc(), Task.id)
    if not include_archived:
        query = query.where(Task.archived_at.is_(None))
    return [
        TaskView(task, occurrence) for task, occurrence in await session.execute(query)
    ]


def _operation_key(action: str, key: str) -> str:
    if not key.strip():
        raise TaskValidationError("operation_key", "is required")
    return f"task:{action}:{key}"


async def _replay(
    session: AsyncSession, owner_id: UUID, key: str, task_id: UUID | None = None
) -> TaskView | None:
    action = await session.get(
        ProcessedAction, {"user_id": owner_id, "operation_key": key}
    )
    if action is None:
        return None
    if action.result_ref is None:
        raise TaskConflictError("Previous operation result is unavailable")
    prior_id = UUID(action.result_ref)
    if task_id is not None and task_id != prior_id:
        raise TaskConflictError("Operation key already references a different task")
    prior = await get_task(session, owner_id, prior_id)
    if prior is None:
        raise TaskConflictError("Previous operation result is unavailable")
    return prior


def _record_mutation(
    session: AsyncSession, owner: User, key: str, task_id: UUID
) -> None:
    owner.planning_version += 1
    session.add(
        ProcessedAction(user_id=owner.id, operation_key=key, result_ref=str(task_id))
    )


def _set_task_fields(task: Task, data: TaskInput) -> None:
    task.title = data.title.strip()
    task.estimate_minutes = data.estimate_minutes
    task.description = data.description
    task.category_id = data.category_id
    task.priority = data.priority
    task.earliest_start_at = data.earliest_start_at
    task.deadline_at = data.deadline_at
    task.deadline_kind = data.deadline_kind
    task.energy_required = data.energy_required
    task.splittable = data.splittable
    task.min_session_minutes = data.min_session_minutes
    task.max_session_minutes = data.max_session_minutes


async def create_task(
    session: AsyncSession, owner_id: UUID, operation_key: str, data: TaskInput
) -> TaskView:
    """Create one definition and occurrence, or return the existing capture."""
    key = _operation_key("create", operation_key)
    owner = await _lock_owner(session, owner_id)
    prior = await _replay(session, owner_id, key)
    if prior is not None:
        return prior
    await _check_category(session, owner_id, data.category_id)

    task = Task(user_id=owner_id)
    _set_task_fields(task, data)
    session.add(task)
    await session.flush()

    occurrence = TaskOccurrence(
        user_id=owner_id,
        task_id=task.id,
        occurrence_key=_OCCURRENCE_KEY,
        status="pending",
        estimate_minutes=data.estimate_minutes,
        remaining_minutes=data.estimate_minutes,
        deadline_at=data.deadline_at,
        deadline_kind=data.deadline_kind,
    )
    session.add(occurrence)
    _record_mutation(session, owner, key, task.id)
    await session.flush()
    return TaskView(task, occurrence)


async def _current_task(
    session: AsyncSession, owner_id: UUID, task_id: UUID, expected_version: int
) -> TaskView:
    current = await get_task(session, owner_id, task_id)
    if current is None or current.task.archived_at is not None:
        raise TaskNotFoundError("Task is unavailable")
    if current.occurrence.version != expected_version:
        raise TaskConflictError("Task has changed since it was opened")
    return current


async def edit_task(
    session: AsyncSession,
    owner_id: UUID,
    operation_key: str,
    task_id: UUID,
    expected_version: int,
    data: TaskInput,
) -> TaskView:
    """Edit a task and update the open occurrence without discarding progress."""
    key = _operation_key("edit", operation_key)
    owner = await _lock_owner(session, owner_id)
    prior = await _replay(session, owner_id, key, task_id)
    if prior is not None:
        return prior
    current = await _current_task(session, owner_id, task_id, expected_version)
    task, occurrence = current.task, current.occurrence
    if occurrence.status not in _OPEN_STATUSES:
        raise TaskConflictError("Only open tasks can be edited")
    await _check_category(session, owner_id, data.category_id)

    remaining = (
        data.estimate_minutes
        + occurrence.remaining_minutes
        - occurrence.estimate_minutes
    )
    if remaining <= 0:
        raise TaskValidationError("estimate_minutes", "must exceed the credited work")
    minimum, maximum = data.min_session_minutes, data.max_session_minutes
    if (
        minimum is not None
        and maximum is not None
        and not fits_split(remaining, minimum, maximum)
    ):
        raise TaskValidationError("split", "cannot partition the remaining minutes")

    _set_task_fields(task, data)
    task.updated_at = datetime.now(UTC)
    occurrence.estimate_minutes = data.estimate_minutes
    occurrence.remaining_minutes = remaining
    occurrence.deadline_at = data.deadline_at
    occurrence.deadline_kind = data.deadline_kind
    occurrence.version += 1
    _record_mutation(session, owner, key, task.id)
    await session.flush()
    return current


async def archive_task(
    session: AsyncSession,
    owner_id: UUID,
    operation_key: str,
    task_id: UUID,
    expected_version: int,
) -> TaskView:
    """Remove a task from the active backlog and retain its history."""
    key = _operation_key("archive", operation_key)
    owner = await _lock_owner(session, owner_id)
    prior = await _replay(session, owner_id, key, task_id)
    if prior is not None:
        return prior
    current = await _current_task(session, owner_id, task_id, expected_version)
    task, occurrence = current.task, current.occurrence
    task.archived_at = task.updated_at = datetime.now(UTC)
    if occurrence.status in _OPEN_STATUSES:
        occurrence.status = "cancelled"
        occurrence.version += 1
    _record_mutation(session, owner, key, task.id)
    await session.flush()
    return current


async def complete_task(
    session: AsyncSession,
    owner_id: UUID,
    operation_key: str,
    task_id: UUID,
    expected_version: int,
    *,
    now: datetime | None = None,
) -> TaskView:
    """Complete the open occurrence before calendar scheduling exists."""
    key = _operation_key("complete", operation_key)
    owner = await _lock_owner(session, owner_id)
    prior = await _replay(session, owner_id, key, task_id)
    if prior is not None:
        return prior
    current = await _current_task(session, owner_id, task_id, expected_version)
    occurrence = current.occurrence
    if occurrence.status not in _OPEN_STATUSES:
        raise TaskConflictError("Only open tasks can be completed")
    completed_at = datetime.now(UTC) if now is None else now
    if completed_at.utcoffset() is None:
        raise TaskValidationError("completed_at", "must include a time zone")

    occurrence.status = "completed"
    occurrence.remaining_minutes = 0
    occurrence.completed_at = completed_at.astimezone(UTC)
    occurrence.version += 1
    _record_mutation(session, owner, key, task_id)
    await session.flush()
    return current
