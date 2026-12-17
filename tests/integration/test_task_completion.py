"""Verify direct completion before scheduled execution is introduced."""

import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, UUID, uuid5

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from organizer.infrastructure.database.models import (
    ProcessedAction,
    Task,
    TaskOccurrence,
    User,
)
from organizer.infrastructure.database.session import (
    create_engine,
    create_session_factory,
)
from organizer.modules.tasks.commands import TaskInput, TaskValidationError
from organizer.modules.tasks.service import (
    TaskConflictError,
    TaskNotFoundError,
    archive_task,
    complete_task,
    create_task,
    get_task,
)


@pytest.fixture
async def completion_store(
    request: pytest.FixtureRequest,
) -> AsyncIterator[tuple[async_sessionmaker[AsyncSession], UUID, UUID]]:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to an isolated migrated PostgreSQL database")
    engine = create_engine(url)
    sessions = create_session_factory(engine)
    owner_ids = tuple(
        uuid5(NAMESPACE_URL, f"organizer/tests/completion/{request.node.name}/{number}")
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
                for model in (TaskOccurrence, Task, ProcessedAction):
                    await session.execute(
                        delete(model).where(model.user_id.in_(owner_ids))
                    )
                await session.execute(delete(User).where(User.id.in_(owner_ids)))
        finally:
            await engine.dispose()


async def test_completion_is_replay_safe_and_archive_preserves_it(completion_store):
    sessions, owner_id, _ = completion_store
    now = datetime(2026, 12, 17, 12, tzinfo=UTC)
    async with sessions.begin() as session:
        created = await create_task(session, owner_id, "create", TaskInput("Study", 60))
        task_id = created.task.id
        version = created.occurrence.version
    async with sessions.begin() as session:
        completed = await complete_task(
            session, owner_id, "complete", task_id, version, now=now
        )
        assert completed.occurrence.status == "completed"
        assert completed.occurrence.remaining_minutes == 0
        assert completed.occurrence.estimate_minutes == 60
        assert completed.occurrence.completed_at == now
        assert completed.occurrence.version == version + 1
    async with sessions.begin() as session:
        replayed = await complete_task(
            session, owner_id, "complete", task_id, version, now=now
        )
        assert replayed.occurrence.version == completed.occurrence.version
        owner = await session.get(User, owner_id)
        assert owner is not None and owner.planning_version == 2
    async with sessions.begin() as session:
        with pytest.raises(TaskConflictError):
            await complete_task(
                session, owner_id, "complete-again", task_id, version + 1, now=now
            )
        archived = await archive_task(
            session, owner_id, "archive", task_id, version + 1
        )
        assert archived.occurrence.status == "completed"
        assert archived.occurrence.completed_at == now
        assert archived.occurrence.remaining_minutes == 0
        assert archived.occurrence.version == version + 1


async def test_completion_checks_owner_version_and_aware_clock(completion_store):
    sessions, owner_id, stranger_id = completion_store
    now = datetime(2026, 12, 17, 12, tzinfo=UTC)
    async with sessions.begin() as session:
        created = await create_task(session, owner_id, "create", TaskInput("Study", 60))
        task_id = created.task.id
        version = created.occurrence.version
    async with sessions.begin() as session:
        with pytest.raises(TaskNotFoundError):
            await complete_task(session, stranger_id, "complete", task_id, version)
        with pytest.raises(TaskConflictError):
            await complete_task(session, owner_id, "stale", task_id, version + 1)
        with pytest.raises(TaskValidationError):
            await complete_task(
                session,
                owner_id,
                "complete",
                task_id,
                version,
                now=now.replace(tzinfo=None),
            )
        unchanged = await get_task(session, owner_id, task_id)
        assert unchanged is not None
        assert unchanged.occurrence.status == "pending"
        assert unchanged.occurrence.remaining_minutes == 60
        assert unchanged.occurrence.completed_at is None
        owner = await session.get(User, owner_id)
        assert owner is not None and owner.planning_version == 1
