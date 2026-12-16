"""Process updates sequentially so only committed work gets acknowledged."""

import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import Update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from organizer.modules.users.onboarding import onboard


async def handle_update(
    update: Update, owner_id: int, sessions: async_sessionmaker[AsyncSession]
) -> str | None:
    message = update.message
    if (
        message is None
        or message.chat.type != "private"
        or message.chat.id != owner_id
        or message.from_user is None
        or message.from_user.is_bot
        or message.from_user.id != owner_id
        or not message.text
    ):
        return None

    return await onboard(owner_id, update.update_id, message.text, sessions)


async def poll(
    bot: Bot, owner_id: int, sessions: async_sessionmaker[AsyncSession]
) -> None:
    offset = None
    delay = 1
    while True:
        try:
            updates = await bot.get_updates(
                offset=offset,
                timeout=30,
                request_timeout=45,
                allowed_updates=["message"],
            )
            for update in updates:
                reply = await handle_update(update, owner_id, sessions)
                if reply is not None:
                    try:
                        await bot.send_message(chat_id=owner_id, text=reply)
                    except (TelegramForbiddenError, TelegramBadRequest) as error:
                        logging.warning(
                            "Undeliverable onboarding reply (%s)", type(error).__name__
                        )
                offset = update.update_id + 1
            delay = 1
        except TelegramRetryAfter as error:
            await asyncio.sleep(error.retry_after)
        except (TelegramNetworkError, TelegramServerError):
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30)
