import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, Mock, call

import pytest
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Update

from organizer.modules.tasks.conversation import Button, Reply
from organizer.telegram import polling


async def test_offset_only_advances_past_processed_updates(monkeypatch):
    first, second = Mock(update_id=22), Mock(update_id=23)
    bot = AsyncMock()
    bot.get_updates.side_effect = [[first], [second], [second], asyncio.CancelledError]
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
        23,
        24,
    ]
    assert all(item.kwargs["limit"] == 1 for item in bot.get_updates.await_args_list)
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


def _callback_event(
    *,
    actor=42,
    chat=42,
    kind="private",
    date=1700000000,
    data="draft:test",
    bot_user=False,
):
    callback = {
        "id": "callback-id",
        "from": {"id": actor, "is_bot": bot_user, "first_name": "Test"},
        "chat_instance": "chat-instance",
        "message": {
            "message_id": 4,
            "date": date,
            "chat": {"id": chat, "type": kind},
        },
    }
    if data is not None:
        callback["data"] = data
    return Update.model_validate({"update_id": 19, "callback_query": callback})


def _text_event(text):
    return Update.model_validate(
        {
            "update_id": 20,
            "message": {
                "message_id": 6,
                "date": 1700000000,
                "chat": {"id": 42, "type": "private"},
                "from": {"id": 42, "is_bot": False, "first_name": "Test"},
                "text": text,
            },
        }
    )


@pytest.mark.parametrize(
    "callback_options",
    [
        {"actor": 43},
        {"chat": 43},
        {"kind": "group"},
        {"bot_user": True},
        {"date": 0},
        {"data": None},
        {"data": "я" * 33},
    ],
)
async def test_invalid_callbacks_cannot_open_transaction(callback_options):
    sessions = Mock()
    update = _callback_event(**callback_options)
    assert await polling.handle_update(update, 42, sessions) is None
    sessions.begin.assert_not_called()


def _mock_owner_transaction(monkeypatch, *, enrolled=True):
    owner, prefs = Mock(), Mock() if enrolled else None
    session = AsyncMock()
    session.get.return_value = prefs
    transaction = AsyncMock()
    transaction.__aenter__.return_value = session
    sessions = Mock()
    sessions.begin.return_value = transaction
    lock_owner = AsyncMock(return_value=owner)
    monkeypatch.setattr(polling, "lock_private_owner", lock_owner)
    return owner, prefs, session, transaction, sessions, lock_owner


async def test_callback_dispatch_uses_locked_enrolled_owner_and_injected_clock(
    monkeypatch,
):
    owner, prefs, session, transaction, sessions, lock_owner = _mock_owner_transaction(
        monkeypatch
    )
    now = datetime(2026, 12, 17, tzinfo=UTC)
    reply = Reply("Задача", ((Button("Зберегти", "save"),),))
    handler = AsyncMock(return_value=reply)
    monkeypatch.setattr(polling, "handle_task_input", handler)

    assert (
        await polling.handle_update(_callback_event(), 42, sessions, now=now) == reply
    )
    sessions.begin.assert_called_once_with()
    lock_owner.assert_awaited_once_with(session, 42, create=False)
    handler.assert_awaited_once_with(
        session, owner, prefs, 19, text=None, callback_data="draft:test", now=now
    )
    transaction.__aexit__.assert_awaited_once_with(None, None, None)


async def test_callback_during_unfinished_enrollment_never_dispatches(monkeypatch):
    _, _, _, _, sessions, _ = _mock_owner_transaction(monkeypatch, enrolled=False)
    tasks = AsyncMock()
    onboard = AsyncMock()
    monkeypatch.setattr(polling, "handle_task_input", tasks)
    monkeypatch.setattr(polling, "onboard_locked", onboard)
    assert await polling.handle_update(_callback_event(), 42, sessions) is None
    onboard.assert_not_awaited()
    tasks.assert_not_awaited()


async def test_onboarding_replay_precedes_task_draft_input(monkeypatch):
    owner, _, session, _, sessions, _ = _mock_owner_transaction(monkeypatch)
    original_reply = "Часовий пояс збережено — Europe/Warsaw."
    lookup = AsyncMock(return_value=Mock(result_ref=original_reply))
    tasks = AsyncMock()
    monkeypatch.setattr(polling, "find_onboarding_action", lookup)
    monkeypatch.setattr(polling, "handle_task_input", tasks)
    assert (
        await polling.handle_update(_text_event("Europe/Warsaw"), 42, sessions)
        == original_reply
    )
    lookup.assert_awaited_once_with(session, owner, 20)
    tasks.assert_not_awaited()


async def test_start_still_works_during_enrolled_capture(monkeypatch):
    owner, prefs, session, _, sessions, lock_owner = _mock_owner_transaction(
        monkeypatch
    )
    reply = "Ваш часовий пояс — Europe/Warsaw."
    onboarding = AsyncMock(return_value=reply)
    tasks = AsyncMock()
    monkeypatch.setattr(polling, "onboard_locked", onboarding)
    monkeypatch.setattr(polling, "handle_task_input", tasks)
    assert await polling.handle_update(_text_event("/start"), 42, sessions) == reply
    lock_owner.assert_awaited_once_with(session, 42, create=True)
    onboarding.assert_awaited_once_with(session, owner, prefs, 20, "/start")
    tasks.assert_not_awaited()


async def test_poll_acknowledges_callback_before_dispatch_then_sends_inline_markup(
    monkeypatch,
):
    bot = AsyncMock()
    callback = _callback_event()
    bot.get_updates.side_effect = [[callback], asyncio.CancelledError]
    reply = Reply(
        "Зберегти задачу?", ((Button("Так", "save"), Button("Ні", "cancel")),)
    )

    async def dispatch(update, owner, sessions):
        bot.answer_callback_query.assert_awaited_once_with(
            callback_query_id="callback-id"
        )
        bot.send_message.assert_not_awaited()
        return reply

    monkeypatch.setattr(polling, "handle_update", dispatch)
    with pytest.raises(asyncio.CancelledError):
        await polling.poll(bot, 42, Mock())
    assert bot.get_updates.await_args_list[0].kwargs["allowed_updates"] == [
        "message",
        "callback_query",
    ]
    markup = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Так", callback_data="save"),
                InlineKeyboardButton(text="Ні", callback_data="cancel"),
            ]
        ]
    )
    bot.send_message.assert_awaited_once_with(
        chat_id=42, text=reply.text, reply_markup=markup
    )
    assert bot.get_updates.await_args_list[1].kwargs["offset"] == 20


async def test_unauthorized_callback_is_acknowledged_without_reply():
    bot = AsyncMock()
    bot.get_updates.side_effect = [[_callback_event(actor=43)], asyncio.CancelledError]
    sessions = Mock()
    with pytest.raises(asyncio.CancelledError):
        await polling.poll(bot, 42, sessions)
    bot.answer_callback_query.assert_awaited_once_with(callback_query_id="callback-id")
    bot.send_message.assert_not_awaited()
    sessions.begin.assert_not_called()


async def test_expired_callback_acknowledgment_does_not_prevent_dispatch(monkeypatch):
    bot = AsyncMock()
    bot.get_updates.side_effect = [[_callback_event()], asyncio.CancelledError]
    bot.answer_callback_query.side_effect = polling.TelegramBadRequest(
        method=Mock(), message="query too old"
    )
    handler = AsyncMock(return_value=Reply("Кнопка застаріла."))
    monkeypatch.setattr(polling, "handle_update", handler)
    with pytest.raises(asyncio.CancelledError):
        await polling.poll(bot, 42, Mock())
    handler.assert_awaited_once()
    bot.send_message.assert_awaited_once_with(chat_id=42, text="Кнопка застаріла.")


async def test_callback_database_failure_stops_after_receipt_without_success_reply(
    monkeypatch,
):
    bot = AsyncMock()
    bot.get_updates.return_value = [_callback_event()]
    monkeypatch.setattr(
        polling, "handle_update", AsyncMock(side_effect=RuntimeError("rollback"))
    )
    with pytest.raises(RuntimeError, match="rollback"):
        await polling.poll(bot, 42, Mock())
    bot.answer_callback_query.assert_awaited_once_with(callback_query_id="callback-id")
    bot.send_message.assert_not_awaited()
    bot.get_updates.assert_awaited_once()
