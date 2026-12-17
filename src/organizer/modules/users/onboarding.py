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


async def lock_private_owner(
    session: AsyncSession, owner_id: int, *, create: bool = False
) -> User | None:
    """Lock the private owner for the caller's entire inbound operation."""
    if create:
        # Concurrent first deliveries converge on the same unique owner row.
        await session.execute(
            insert(User)
            .values(telegram_user_id=owner_id, private_chat_id=owner_id)
            .on_conflict_do_nothing(index_elements=[User.telegram_user_id])
        )
    return await session.scalar(
        select(User)
        .where(
            User.telegram_user_id == owner_id,
            User.private_chat_id == owner_id,
            User.disabled_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )


async def find_onboarding_action(
    session: AsyncSession, owner: User, update_id: int
) -> ProcessedAction | None:
    return await session.get(
        ProcessedAction, {"user_id": owner.id, "operation_key": f"telegram:{update_id}"}
    )


async def onboard_locked(
    session: AsyncSession,
    owner: User,
    prefs: UserPreferences | None,
    update_id: int,
    text: str,
) -> str | None:
    """Handle a message while the caller owns the transaction and owner lock."""
    prior = await find_onboarding_action(session, owner, update_id)
    if prior is not None:
        return prior.result_ref

    text = text.strip()
    start = text == "/start"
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
        ProcessedAction(
            user_id=owner.id,
            operation_key=f"telegram:{update_id}",
            result_ref=reply,
        )
    )
    return reply


async def onboard(
    owner_id: int, update_id: int, text: str, sessions: async_sessionmaker[AsyncSession]
) -> str | None:
    """Run enrollment independently using the same locked operation."""
    async with sessions.begin() as session:
        owner = await lock_private_owner(
            session, owner_id, create=text.strip() == "/start"
        )
        if owner is None:
            return None
        prefs = await session.get(UserPreferences, owner.id)
        return await onboard_locked(session, owner, prefs, update_id, text)
