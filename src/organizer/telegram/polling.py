"""Poll private updates and send replies only after their transaction commits."""

import asyncio
import logging
from datetime import UTC, datetime

from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    Update,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from organizer.infrastructure.database.models import UserPreferences
from organizer.modules.tasks.conversation import Reply, handle_task_input
from organizer.modules.users.onboarding import (
    find_onboarding_action,
    lock_private_owner,
    onboard_locked,
)


def _private_message(message: Message, owner_id: int) -> bool:
    return message.chat.type == "private" and message.chat.id == owner_id


async def handle_update(
    update: Update,
    owner_id: int,
    sessions: async_sessionmaker[AsyncSession],
    *,
    now: datetime | None = None,
) -> str | Reply | None:
    message = update.message
    callback = update.callback_query
    text: str | None = None
    callback_data: str | None = None

    if callback is not None:
        if (
            callback.from_user.id != owner_id
            or callback.from_user.is_bot
            or not isinstance(callback.message, Message)
            or not _private_message(callback.message, owner_id)
            or not callback.data
            or len(callback.data.encode()) > 64
        ):
            return None
        callback_data = callback.data
    elif message is not None:
        if (
            not _private_message(message, owner_id)
            or message.from_user is None
            or message.from_user.is_bot
            or message.from_user.id != owner_id
            or not message.text
        ):
            return None
        text = message.text.strip()
    else:
        return None

    async with sessions.begin() as session:
        owner = await lock_private_owner(session, owner_id, create=text == "/start")
        if owner is None:
            return None
        prefs = await session.get(UserPreferences, owner.id)
        if text is not None:
            if prefs is None or text == "/start":
                return await onboard_locked(
                    session, owner, prefs, update.update_id, text
                )
            # Timezone input may be redelivered after enrollment completed and a
            # task draft exists. Its original onboarding result still takes priority.
            prior = await find_onboarding_action(session, owner, update.update_id)
            if prior is not None:
                return prior.result_ref
        if prefs is None:
            return None
        return await handle_task_input(
            session,
            owner,
            prefs,
            update.update_id,
            text=text,
            callback_data=callback_data,
            now=now if now is not None else datetime.now(UTC),
        )


async def _acknowledge_callback(bot: Bot, callback: CallbackQuery) -> None:
    try:
        await bot.answer_callback_query(callback_query_id=callback.id)
    except (TelegramForbiddenError, TelegramBadRequest) as error:
        logging.warning(
            "Undeliverable callback acknowledgment (%s)", type(error).__name__
        )


async def _send_reply(bot: Bot, owner_id: int, reply: str | Reply) -> None:
    if isinstance(reply, str):
        await bot.send_message(chat_id=owner_id, text=reply)
    elif reply.rows:
        markup = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text=button.text, callback_data=button.data)
                    for button in row
                ]
                for row in reply.rows
            ]
        )
        await bot.send_message(chat_id=owner_id, text=reply.text, reply_markup=markup)
    else:
        await bot.send_message(chat_id=owner_id, text=reply.text)


async def poll(
    bot: Bot, owner_id: int, sessions: async_sessionmaker[AsyncSession]
) -> None:
    offset = None
    delay = 1
    while True:
        try:
            # Confirm each update before fetching the next one. Otherwise, a crash
            # could replay earlier ignored text after a later update creates a draft.
            updates = await bot.get_updates(
                offset=offset,
                limit=1,
                timeout=30,
                request_timeout=45,
                allowed_updates=["message", "callback_query"],
            )
            for update in updates:
                if isinstance(update.callback_query, CallbackQuery):
                    # Stop the Telegram client's spinner promptly, without placing an
                    # external call inside the transaction. This is not a success reply.
                    await _acknowledge_callback(bot, update.callback_query)
                reply = await handle_update(update, owner_id, sessions)
                if reply is not None:
                    try:
                        await _send_reply(bot, owner_id, reply)
                    except (TelegramForbiddenError, TelegramBadRequest) as error:
                        logging.warning(
                            "Undeliverable reply (%s)", type(error).__name__
                        )
                offset = update.update_id + 1
            delay = 1
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
        except (TelegramNetworkError, TelegramServerError):
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)
