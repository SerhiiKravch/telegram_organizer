"""Exercise a migrated PostgreSQL database without retaining fixture rows."""

import os
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from organizer.infrastructure.database.models import (
    ProcessedAction,
    User,
    UserPreferences,
)
from organizer.infrastructure.database.session import (
    create_engine,
    create_session_factory,
)


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a migrated test database")
    db = create_engine(url)
    try:
        yield db
    finally:
        await db.dispose()


@pytest.mark.asyncio
async def test_failure_rolls_back_both_profiles(engine: AsyncEngine) -> None:
    sessions = create_session_factory(engine)
    first_id = uuid4().int % (2**50) + 2**40
    first = User(telegram_user_id=first_id, private_chat_id=first_id)
    second = User(telegram_user_id=first_id + 1, private_chat_id=first_id + 1)
    async with sessions() as session:
        with pytest.raises(IntegrityError) as failure:
            async with session.begin():
                session.add_all([first, second])
                await session.flush()
                owner_a, owner_b = first.id, second.id
                assert owner_a != owner_b
                for owner, zone in [(owner_a, "Europe/Warsaw"), (owner_b, "UTC")]:
                    session.add(UserPreferences(user_id=owner, timezone=zone))
                    session.add(ProcessedAction(user_id=owner, operation_key="start"))
                await session.flush()
                session.expunge_all()
                a = await session.get(UserPreferences, owner_a)
                b = await session.get(UserPreferences, owner_b)
                assert a and a.timezone == "Europe/Warsaw"
                assert b and b.timezone == "UTC"
                session.add(ProcessedAction(user_id=owner_a, operation_key="start"))
                await session.flush()
        assert getattr(failure.value.orig, "sqlstate", None) == "23505"

    async with sessions.begin() as check:
        for owner in (owner_a, owner_b):
            assert await check.get(User, owner) is None
            assert await check.get(UserPreferences, owner) is None
            assert await check.get(ProcessedAction, (owner, "start")) is None


@pytest.mark.asyncio
async def test_missing_owner_is_rejected(engine: AsyncEngine) -> None:
    sessions = create_session_factory(engine)
    with pytest.raises(IntegrityError) as failure:
        async with sessions.begin() as session:
            session.add(UserPreferences(user_id=uuid4(), timezone="UTC"))
    assert getattr(failure.value.orig, "sqlstate", None) == "23503"
