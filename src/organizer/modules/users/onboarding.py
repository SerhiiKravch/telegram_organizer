"""Private Telegram enrollment with transactional replay protection."""

from functools import cache
from zoneinfo import available_timezones

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from organizer.infrastructure.database.models import (
    ProcessedAction,
    User,
    UserPreferences,
)

_PROMPT = "Вкажіть свій часовий пояс, наприклад Europe/Warsaw або Europe/Kyiv."
_INVALID = "Невідомий часовий пояс. " + _PROMPT


@cache
def _timezones() -> frozenset[str]:
    return frozenset(available_timezones()) - {"localtime", "posixrules"}


async def onboard(
    owner_id: int, update_id: int, text: str, sessions: async_sessionmaker[AsyncSession]
) -> str | None:
    text = text.strip()
    start = text == "/start"
    key = f"telegram:{update_id}"
    async with sessions.begin() as session:
        if start:
            # Concurrent first deliveries converge on the same unique owner row.
            await session.execute(
                insert(User)
                .values(telegram_user_id=owner_id, private_chat_id=owner_id)
                .on_conflict_do_nothing(index_elements=[User.telegram_user_id])
            )
        owner = await session.scalar(
            select(User)
            .where(User.telegram_user_id == owner_id, User.private_chat_id == owner_id)
            .with_for_update()
        )
        if owner is None or owner.disabled_at is not None:
            return None

        prior = await session.get(
            ProcessedAction, {"user_id": owner.id, "operation_key": key}
        )
        if prior is not None:
            return prior.result_ref

        prefs = await session.get(UserPreferences, owner.id)
        if prefs is not None:
            if not start:
                return None
            reply = f"Ваш часовий пояс — {prefs.timezone}."
        elif start:
            reply = _PROMPT
        elif text not in _timezones():
            reply = _INVALID
        else:
            session.add(UserPreferences(user_id=owner.id, timezone=text))
            owner.planning_version += 1
            reply = f"Часовий пояс збережено — {text}."

        session.add(
            ProcessedAction(user_id=owner.id, operation_key=key, result_ref=reply)
        )
        return reply
