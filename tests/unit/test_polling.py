import asyncio
from unittest.mock import AsyncMock, Mock, call

import pytest

from organizer.telegram import polling


async def test_offset_only_advances_past_processed_updates(monkeypatch):
    first, second = Mock(update_id=22), Mock(update_id=23)
    bot = AsyncMock()
    bot.get_updates.side_effect = [[first, second], [second], asyncio.CancelledError]
    handler = AsyncMock(side_effect=["saved", "retry", "retry"])
    monkeypatch.setattr(polling, "handle_update", handler)
    bot.send_message.side_effect = [
        None,
        polling.TelegramNetworkError(method=Mock(), message="offline"),
        None,
    ]
    sleep = AsyncMock()
    monkeypatch.setattr(polling.asyncio, "sleep", sleep)
    with pytest.raises(asyncio.CancelledError):
        await polling.poll(bot, 42, Mock())
    assert [item.kwargs["offset"] for item in bot.get_updates.await_args_list] == [
        None,
        23,
        24,
    ]
    assert bot.send_message.await_args_list == [
        call(chat_id=42, text=v) for v in ("saved", "retry", "retry")
    ]
    sleep.assert_awaited_once_with(1)


async def test_database_failure_stops_before_confirmation(monkeypatch):
    bot = AsyncMock()
    bot.get_updates.return_value = [Mock(update_id=19)]
    monkeypatch.setattr(
        polling, "handle_update", AsyncMock(side_effect=RuntimeError("rollback"))
    )
    with pytest.raises(RuntimeError, match="rollback"):
        await polling.poll(bot, 42, Mock())
    bot.get_updates.assert_awaited_once()
    bot.send_message.assert_not_awaited()
