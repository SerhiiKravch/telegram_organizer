"""Use the database URL independently of Telegram credentials."""

import asyncio
import os
from pathlib import Path

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import Connection

from organizer.infrastructure.database.models import Base
from organizer.infrastructure.database.session import create_engine


def run_online(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def migrate(database_url: str) -> None:
    engine = create_engine(database_url)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(run_online)
    finally:
        await engine.dispose()


load_dotenv(Path(__file__).resolve().parents[1] / ".env", interpolate=False)
url = os.getenv("DATABASE_URL")
if not url:
    raise RuntimeError("DATABASE_URL is required for migrations")
if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(migrate(url))
