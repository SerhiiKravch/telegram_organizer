"""Use an isolated migrated PostgreSQL database and synthetic Telegram updates."""

import asyncio
import os
from datetime import UTC, datetime
from secrets import randbelow

import pytest
from aiogram.types import Update
from sqlalchemy import delete, func, select

from organizer.infrastructure.database.models import (
    ProcessedAction,
    User,
    UserPreferences,
)
from organizer.infrastructure.database.session import (
    create_engine,
    create_session_factory,
)
from organizer.telegram.polling import handle_update


def event(number, text, actor, *, chat=None, kind="private"):
    return Update.model_validate(
        {
            "update_id": number,
            "message": {
                "message_id": number,
                "date": 1700000000,
                "chat": {"id": chat or actor, "type": kind},
                "from": {"id": actor, "is_bot": False, "first_name": "Test"},
                "text": text,
            },
        }
    )


@pytest.fixture
async def profile():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to an isolated migrated PostgreSQL database")
    engine = create_engine(url)
    sessions = create_session_factory(engine)
    actor = 10**12 + randbelow(10**12)
    try:
        yield actor, engine, sessions
    finally:
        async with sessions.begin() as session:
            user_id = select(User.id).where(User.telegram_user_id == actor)
            for model in (ProcessedAction, UserPreferences):
                await session.execute(delete(model).where(model.user_id.in_(user_id)))
            await session.execute(delete(User).where(User.telegram_user_id == actor))
        await engine.dispose()


async def test_replay_after_commit_before_acknowledgment(profile):
    actor, engine, sessions = profile
    start = event(1, "/start", actor)
    replies = await asyncio.gather(
        *(handle_update(start, actor, sessions) for _ in range(2))
    )
    assert replies[0] and replies[0] == replies[1]
    invalid = await handle_update(event(2, "../UTC", actor), actor, sessions)
    assert "Невідомий" in invalid

    zone = event(3, "Europe/Warsaw", actor)
    original = await handle_update(zone, actor, sessions)
    assert "Europe/Warsaw" in original
    # Lose the connection pool before Telegram acknowledges this committed update.
    await engine.dispose()
    restarted = create_session_factory(engine)
    assert await handle_update(zone, actor, restarted) == original
    assert "Europe/Warsaw" in await handle_update(
        event(4, "/start", actor), actor, restarted
    )
    async with restarted.begin() as session:
        user = (
            await session.scalars(select(User).where(User.telegram_user_id == actor))
        ).one()
        assert user.planning_version == 1
        assert (await session.get(UserPreferences, user.id)).timezone == "Europe/Warsaw"
        assert (
            await session.scalar(
                select(func.count())
                .select_from(ProcessedAction)
                .where(ProcessedAction.user_id == user.id)
            )
            == 4
        )


async def test_access_checks_precede_writes_and_replay(profile):
    actor, _, sessions = profile
    for update in (
        event(1, "/start", actor, kind="group"),
        event(2, "/start", actor, chat=actor + 1),
        event(3, "/start", actor + 1, chat=actor),
        event(4, "Europe/Kyiv", actor),
    ):
        assert await handle_update(update, actor, sessions) is None
    async with sessions.begin() as session:
        assert (
            await session.scalar(select(User).where(User.telegram_user_id == actor))
            is None
        )
    start = event(5, "/start", actor)
    assert await handle_update(start, actor, sessions)
    async with sessions.begin() as session:
        user = await session.scalar(select(User).where(User.telegram_user_id == actor))
        user.disabled_at = datetime.now(UTC)
    assert await handle_update(start, actor, sessions) is None
