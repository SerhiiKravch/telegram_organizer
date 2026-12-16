"""Command-line entry point."""

import argparse
import asyncio
import logging
import sys

from pydantic import ValidationError

from organizer.core.config import Settings


async def run(settings: Settings) -> None:
    from aiogram import Bot

    from organizer.infrastructure.database.session import (
        create_engine,
        create_session_factory,
    )
    from organizer.telegram.polling import poll

    engine = create_engine(settings.database_url.get_secret_value())
    try:
        async with Bot(settings.bot_token.get_secret_value()).context() as bot:
            await poll(
                bot, settings.allowed_telegram_user_id, create_session_factory(engine)
            )
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Telegram Organizer")
    parser.add_argument(
        "--check-config", action="store_true", help="Validate settings offline"
    )
    args = parser.parse_args()
    try:
        settings = Settings()
    except ValidationError as error:
        fields = sorted(str(item["loc"][0]) for item in error.errors() if item["loc"])
        print("Invalid configuration: " + ", ".join(fields), file=sys.stderr)
        return 2
    if args.check_config:
        print("Configuration valid.")
        return 0
    logging.basicConfig(level=settings.log_level)
    try:
        asyncio.run(run(settings))
    except KeyboardInterrupt:
        return 130
    except Exception as error:
        logging.error("Polling stopped (%s)", type(error).__name__)
        return 1
    return 0
