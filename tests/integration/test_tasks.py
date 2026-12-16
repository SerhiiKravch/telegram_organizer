"""Verify task persistence and replay against a migrated PostgreSQL database."""

import asyncio
import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from organizer.infrastructure.database.models import (
    Category,
    ProcessedAction,
    Task,
    TaskOccurrence,
    User,
)
from organizer.infrastructure.database.session import (
    create_engine,
    create_session_factory,
)
from organizer.modules.tasks.commands import TaskInput
from organizer.modules.tasks.service import (
    TaskConflictError,
    TaskNotFoundError,
    archive_task,
    create_category,
    create_task,
    edit_task,
    get_task,
    list_categories,
    list_tasks,
)


@pytest.fixture
async def task_store(
    request: pytest.FixtureRequest,
) -> AsyncIterator[tuple[async_sessionmaker[AsyncSession], UUID, UUID]]:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to an isolated migrated PostgreSQL database")
    engine = create_engine(url)
    sessions = create_session_factory(engine)
    owner_ids = tuple(
        uuid5(NAMESPACE_URL, f"organizer/tests/tasks/{request.node.name}/{number}")
        for number in range(2)
    )
    try:
        async with sessions.begin() as session:
            for owner_id in owner_ids:
                telegram_id = 10**12 + owner_id.int % 10**12
                session.add(
                    User(
                        id=owner_id,
                        telegram_user_id=telegram_id,
                        private_chat_id=telegram_id,
                    )
                )
        yield sessions, owner_ids[0], owner_ids[1]
    finally:
        try:
            async with sessions.begin() as session:
                for model in (TaskOccurrence, Task, Category, ProcessedAction):
                    await session.execute(
                        delete(model).where(model.user_id.in_(owner_ids))
                    )
                await session.execute(delete(User).where(User.id.in_(owner_ids)))
        finally:
            await engine.dispose()


async def test_concurrent_save_returns_one_task_and_occurrence(task_store):
    sessions, owner_id, _ = task_store

    async def save():
        async with sessions.begin() as session:
            return await create_task(
                session, owner_id, "save-17", TaskInput("Study SQL", 90)
            )

    first, replay = await asyncio.gather(save(), save())
    assert first.task.id == replay.task.id
    assert first.occurrence.id == replay.occurrence.id

    async with sessions.begin() as session:
        task_count = await session.scalar(
            select(func.count()).select_from(Task).where(Task.user_id == owner_id)
        )
        occurrences = (
            await session.scalars(
                select(TaskOccurrence).where(TaskOccurrence.user_id == owner_id)
            )
        ).all()
        owner = await session.get(User, owner_id)
        assert task_count == 1
        assert len(occurrences) == 1
        assert occurrences[0].task_id == first.task.id
        assert occurrences[0].occurrence_key == "once"
        assert occurrences[0].remaining_minutes == 90
        assert owner is not None and owner.planning_version == 1


async def test_tasks_and_categories_are_scoped_to_owner(task_store):
    sessions, owner_id, stranger_id = task_store
    async with sessions.begin() as session:
        category = await create_category(session, owner_id, "Study")
        created = await create_task(
            session,
            owner_id,
            "save",
            TaskInput("Study SQL", 90, category_id=category.id),
        )

    async with sessions.begin() as session:
        assert await get_task(session, stranger_id, created.task.id) is None
        assert not await list_tasks(session, stranger_id)
        assert not await list_categories(session, stranger_id)

    with pytest.raises(TaskNotFoundError):
        async with sessions.begin() as session:
            await edit_task(
                session,
                stranger_id,
                "edit",
                created.task.id,
                created.occurrence.version,
                TaskInput("Foreign edit", 60),
            )

    with pytest.raises(TaskNotFoundError):
        async with sessions.begin() as session:
            await archive_task(
                session,
                stranger_id,
                "archive",
                created.task.id,
                created.occurrence.version,
            )

    with pytest.raises(TaskNotFoundError):
        async with sessions.begin() as session:
            await create_task(
                session,
                stranger_id,
                "save",
                TaskInput("Cross-owner category", 30, category_id=category.id),
            )

    async with sessions.begin() as session:
        original = await get_task(session, owner_id, created.task.id)
        assert original is not None
        assert original.task.title == "Study SQL"
        assert original.task.archived_at is None
        assert not await list_tasks(session, stranger_id, include_archived=True)


async def test_database_rejects_foreign_category_link(task_store):
    sessions, owner_id, stranger_id = task_store
    async with sessions.begin() as session:
        category = await create_category(session, stranger_id, "Study")
        created = await create_task(
            session, owner_id, "save", TaskInput("Study SQL", 90)
        )

    with pytest.raises(IntegrityError) as failure:
        async with sessions.begin() as session:
            await session.execute(
                update(Task)
                .where(Task.id == created.task.id)
                .values(category_id=category.id)
            )
    assert getattr(failure.value.orig, "sqlstate", None) == "23503"


async def test_edit_and_archive_replay_preserve_one_occurrence(task_store):
    sessions, owner_id, _ = task_store
    async with sessions.begin() as session:
        created = await create_task(
            session, owner_id, "save", TaskInput("Study SQL", 90)
        )
    task_id = created.task.id
    initial_version = created.occurrence.version

    async with sessions.begin() as session:
        edited = await edit_task(
            session,
            owner_id,
            "edit",
            task_id,
            initial_version,
            TaskInput("Practice SQL", 60),
        )
    assert edited.task.title == "Practice SQL"
    assert edited.occurrence.id == created.occurrence.id
    assert edited.occurrence.estimate_minutes == 60
    assert edited.occurrence.remaining_minutes == 60
    assert edited.occurrence.version > initial_version

    async with sessions.begin() as session:
        replay = await edit_task(
            session,
            owner_id,
            "edit",
            task_id,
            initial_version,
            TaskInput("Practice SQL", 60),
        )
        assert replay.occurrence.version == edited.occurrence.version

    with pytest.raises(TaskConflictError):
        async with sessions.begin() as session:
            await archive_task(session, owner_id, "stale", task_id, initial_version)

    async with sessions.begin() as session:
        archived = await archive_task(
            session, owner_id, "archive", task_id, edited.occurrence.version
        )
    assert archived.task.archived_at is not None
    assert archived.occurrence.id == created.occurrence.id
    assert archived.occurrence.status == "cancelled"

    async with sessions.begin() as session:
        replay = await archive_task(
            session, owner_id, "archive", task_id, edited.occurrence.version
        )
        assert replay.occurrence.version == archived.occurrence.version
        assert not await list_tasks(session, owner_id)
        historical = await list_tasks(session, owner_id, include_archived=True)
        assert [item.task.id for item in historical] == [task_id]
        owner = await session.get(User, owner_id)
        assert owner is not None and owner.planning_version == 3


async def test_rollback_leaves_no_task_occurrence_or_replay_record(task_store):
    sessions, owner_id, _ = task_store
    with pytest.raises(RuntimeError, match="abort transaction"):
        async with sessions.begin() as session:
            await create_task(session, owner_id, "save", TaskInput("Study SQL", 90))
            raise RuntimeError("abort transaction")

    async with sessions.begin() as session:
        assert not await list_tasks(session, owner_id, include_archived=True)
        for model in (Task, TaskOccurrence, ProcessedAction):
            count = await session.scalar(
                select(func.count()).select_from(model).where(model.user_id == owner_id)
            )
            assert count == 0
        owner = await session.get(User, owner_id)
        assert owner is not None and owner.planning_version == 0
        retried = await create_task(
            session, owner_id, "save", TaskInput("Study SQL", 90)
        )
        assert retried.occurrence.task_id == retried.task.id


async def test_archive_preserves_a_completed_occurrence(task_store):
    sessions, owner_id, _ = task_store
    async with sessions.begin() as session:
        created = await create_task(
            session, owner_id, "save", TaskInput("Study SQL", 90)
        )
        created.occurrence.status = "completed"
        created.occurrence.remaining_minutes = 0
        created.occurrence.completed_at = datetime(2026, 12, 16, 19, tzinfo=UTC)
        created.occurrence.version += 1

    async with sessions.begin() as session:
        archived = await archive_task(
            session, owner_id, "archive", created.task.id, created.occurrence.version
        )
        assert archived.task.archived_at is not None
        assert archived.occurrence.id == created.occurrence.id
        assert archived.occurrence.status == "completed"
        assert archived.occurrence.completed_at == created.occurrence.completed_at
        assert archived.occurrence.remaining_minutes == 0
        assert archived.occurrence.version == created.occurrence.version


async def test_sequential_save_replay_after_commit(task_store):
    sessions, owner_id, _ = task_store
    task_input = TaskInput("Study SQL", 90)
    async with sessions.begin() as session:
        original = await create_task(session, owner_id, "save", task_input)

    async with sessions.begin() as session:
        replay = await create_task(session, owner_id, "save", task_input)
        assert replay.task.id == original.task.id
        assert replay.occurrence.id == original.occurrence.id
        assert len(await list_tasks(session, owner_id)) == 1
        owner = await session.get(User, owner_id)
        assert owner is not None and owner.planning_version == 1


async def test_edit_checks_version_against_preloaded_rows(task_store):
    sessions, owner_id, _ = task_store
    async with sessions.begin() as session:
        created = await create_task(
            session, owner_id, "save", TaskInput("Study SQL", 90)
        )
    task_id = created.task.id

    with pytest.raises(TaskConflictError):
        async with sessions.begin() as preloaded_session:
            preloaded_owner = await preloaded_session.get(User, owner_id)
            stale = await get_task(preloaded_session, owner_id, task_id)
            assert preloaded_owner is not None and stale is not None
            initial_version = stale.occurrence.version
            async with sessions.begin() as other_session:
                newer = await edit_task(
                    other_session,
                    owner_id,
                    "newer-edit",
                    task_id,
                    initial_version,
                    TaskInput("Practice SQL", 60),
                )
            assert newer.occurrence.version > initial_version
            await edit_task(
                preloaded_session,
                owner_id,
                "stale-edit",
                task_id,
                initial_version,
                TaskInput("Stale title", 30),
            )

    async with sessions.begin() as session:
        latest = await get_task(session, owner_id, task_id)
        assert latest is not None
        assert latest.task.title == "Practice SQL"
        assert latest.occurrence.version == newer.occurrence.version
