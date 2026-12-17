"""Exercise the Telegram task-creation and editing conversations without a bot."""

import asyncio
import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, uuid5

import pytest
from aiogram.types import Update
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from organizer.infrastructure.database.models import (
    Category,
    ConversationDraft,
    ProcessedAction,
    Task,
    TaskOccurrence,
    User,
    UserPreferences,
)
from organizer.infrastructure.database.session import (
    create_engine,
    create_session_factory,
)
from organizer.modules.tasks.conversation import Reply
from organizer.modules.tasks.service import TaskView, list_tasks
from organizer.telegram.polling import handle_update

_NOW = datetime(2026, 12, 16, 20, tzinfo=UTC)


def _message(actor: int, update_id: int, text: str, *, kind: str = "private") -> Update:
    return Update.model_validate(
        {
            "update_id": update_id,
            "message": {
                "message_id": update_id,
                "date": int(_NOW.timestamp()),
                "chat": {"id": actor if kind == "private" else -10012345, "type": kind},
                "from": {"id": actor, "is_bot": False, "first_name": "Test"},
                "text": text,
            },
        }
    )


def _callback(
    actor: int,
    update_id: int,
    data: str,
    *,
    chat_id: int | None = None,
    kind: str = "private",
) -> Update:
    return Update.model_validate(
        {
            "update_id": update_id,
            "callback_query": {
                "id": str(update_id),
                "chat_instance": "test_instance",
                "from": {"id": actor, "is_bot": False, "first_name": "Test"},
                "data": data,
                "message": {
                    "message_id": update_id,
                    "date": int(_NOW.timestamp()),
                    "chat": {
                        "id": chat_id or actor,
                        "type": kind,
                    },
                },
            },
        }
    )


def _button(reply: Reply, label: str, *, contains: bool = False) -> str:
    matched = [
        button.data
        for row in reply.rows
        for button in row
        if (label in button.text if contains else label == button.text)
    ]
    assert len(matched) == 1, (label, reply)
    assert 0 < len(matched[0].encode("utf-8")) <= 64
    return matched[0]


class Chat:
    """Issue synthetic private updates with stable identifiers and a fixed clock."""

    def __init__(self, actor: int, sessions: async_sessionmaker[AsyncSession]) -> None:
        self.actor = actor
        self.sessions = sessions
        self.next_id = 1
        self.now = _NOW

    def _number(self) -> int:
        number = self.next_id
        self.next_id += 1
        return number

    async def enroll(self) -> None:
        start = await self.send("/start")
        assert isinstance(start, str)
        zone = await self.send("Europe/Warsaw")
        assert isinstance(zone, str) and "Europe/Warsaw" in zone

    async def send(self, message: str) -> str | Reply | None:
        return await handle_update(
            _message(self.actor, self._number(), message),
            self.actor,
            self.sessions,
            now=self.now,
        )

    async def text(self, message: str) -> Reply:
        reply = await self.send(message)
        assert isinstance(reply, Reply), reply
        return reply

    async def click(self, reply: Reply, label: str, *, contains: bool = False) -> Reply:
        return await self.click_data(_button(reply, label, contains=contains))

    def callback(self, data: str) -> Update:
        return _callback(self.actor, self._number(), data)

    async def deliver(self, update: Update) -> str | Reply | None:
        return await handle_update(update, self.actor, self.sessions, now=self.now)

    async def click_data(self, data: str) -> Reply:
        reply = await self.deliver(self.callback(data))
        assert isinstance(reply, Reply), reply
        return reply

    async def tasks(self) -> list[TaskView]:
        async with self.sessions.begin() as session:
            owner_id = await session.scalar(
                select(User.id).where(User.telegram_user_id == self.actor)
            )
            assert owner_id is not None
            return await list_tasks(session, owner_id, include_archived=True)

    async def draft(self) -> ConversationDraft | None:
        async with self.sessions.begin() as session:
            return await session.scalar(
                select(ConversationDraft)
                .join(User, User.id == ConversationDraft.user_id)
                .where(User.telegram_user_id == self.actor)
            )

    async def create_review(self, title: str, minutes: str) -> Reply:
        await self.text("/add")
        await self.text(title)
        return await self.text(minutes)

    async def capture(self, title: str, minutes: str) -> Reply:
        return await self.click(await self.create_review(title, minutes), "Зберегти")

    async def open_task(self, title: str) -> Reply:
        return await self.click(await self.text("/tasks"), title, contains=True)


@pytest.fixture
async def chat_pair(
    request: pytest.FixtureRequest,
) -> AsyncIterator[tuple[Chat, Chat, AsyncEngine]]:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to an isolated migrated PostgreSQL database")
    engine = create_engine(url)
    sessions = create_session_factory(engine)
    actor_ids = [
        10**12
        + uuid5(
            NAMESPACE_URL, f"organizer/tests/conversation/{request.node.name}/{i}"
        ).int
        % 10**12
        for i in range(2)
    ]
    first, second = (Chat(actor_id, sessions) for actor_id in actor_ids)
    try:
        await first.enroll()
        yield first, second, engine
    finally:
        try:
            async with sessions.begin() as session:
                owner_ids = select(User.id).where(User.telegram_user_id.in_(actor_ids))
                for model in (
                    ConversationDraft,
                    TaskOccurrence,
                    Task,
                    Category,
                    ProcessedAction,
                    UserPreferences,
                ):
                    await session.execute(
                        delete(model).where(model.user_id.in_(owner_ids))
                    )
                await session.execute(
                    delete(User).where(User.telegram_user_id.in_(actor_ids))
                )
        finally:
            await engine.dispose()


async def test_capture_survives_restart_and_duplicate_save(chat_pair):
    chat, _, engine = chat_pair
    await chat.text("/add")
    await chat.text("SQL")
    initial_draft = await chat.draft()
    assert initial_draft is not None

    await engine.dispose()
    chat.sessions = create_session_factory(engine)
    await chat.text("/add")
    resumed = await chat.draft()
    assert resumed is not None
    assert resumed.id == initial_draft.id
    assert resumed.step == initial_draft.step
    review = await chat.text("90 хв")
    data = _button(review, "Зберегти")
    event = chat.callback(data)

    original = await chat.deliver(event)
    assert isinstance(original, Reply)
    replayed = await chat.deliver(event)
    assert isinstance(replayed, Reply)
    repeated_click = await chat.click_data(data)
    assert isinstance(repeated_click, Reply)
    tasks = await chat.tasks()
    assert len(tasks) == 1
    assert tasks[0].task.title == "SQL"
    assert tasks[0].occurrence.remaining_minutes == 90
    assert await chat.draft() is None
    _button(await chat.text("/tasks"), "SQL", contains=True)


async def test_cancel_and_expiry_preserve_saved_backlog(chat_pair):
    chat, _, _ = chat_pair
    await chat.capture("SQL", "90")
    await chat.text("/add")
    await chat.text("Discard me")
    await chat.text("/cancel")
    assert await chat.draft() is None

    await chat.text("/add")
    await chat.text("Expire me")
    expired = await chat.draft()
    assert expired is not None
    chat.now = expired.expires_at + timedelta(seconds=1)
    await chat.text("/add")
    replacement = await chat.draft()
    assert replacement is not None
    assert replacement.id != expired.id
    await chat.text("/cancel")
    tasks = await chat.tasks()
    assert [task.task.title for task in tasks] == ["SQL"]


async def test_stale_edit_selection_cannot_overwrite_saved_state(chat_pair):
    chat, _, _ = chat_pair
    await chat.capture("SQL", "90")
    task_details = await chat.open_task("SQL")
    old_edit = _button(task_details, "Редагувати")
    # Change the task version concurrently with the old keyboard remaining visible.
    initial = (await chat.tasks())[0]
    async with chat.sessions.begin() as session:
        occurrence = await session.get(TaskOccurrence, initial.occurrence.id)
        assert occurrence is not None
        occurrence.version += 1

    await chat.click_data(old_edit)
    assert await chat.draft() is None
    latest = (await chat.tasks())[0]
    assert latest.task.title == "SQL"
    assert latest.occurrence.version > initial.occurrence.version


async def test_foreign_or_group_callback_cannot_access_task(chat_pair):
    chat, other, _ = chat_pair
    await other.enroll()
    await chat.capture("Private SQL task", "90")
    owner_list = await chat.text("/tasks")
    task_data = _button(owner_list, "Private SQL task", contains=True)

    # Invalid actors and chat types must be ignored at the edge.
    for event in (
        _callback(other.actor, 100, task_data, chat_id=chat.actor),
        _callback(chat.actor, 101, task_data, chat_id=-10012345, kind="group"),
        _callback(chat.actor, 102, task_data, chat_id=other.actor),
    ):
        assert await chat.deliver(event) is None

    # A legitimate private actor reusing a foreign object's callback still gets
    # no task data and cannot mutate the owner's backlog.
    result = await other.deliver(other.callback(task_data))
    assert result is None or (
        isinstance(result, Reply) and "Private SQL task" not in result.text
    )
    assert not await other.tasks()
    owner_tasks = await chat.tasks()
    assert [task.task.title for task in owner_tasks] == ["Private SQL task"]


async def test_edit_cancel_category_selection_and_archive_confirmation(chat_pair):
    chat, _, _ = chat_pair
    review = await chat.create_review("SQL", "90")
    options = await chat.click(review, "Ще")
    categories = await chat.click(options, "Категорія")
    await chat.click(categories, "Нова категорія")
    review = await chat.text("Study")
    await chat.click(review, "Зберегти")

    tasks = await chat.tasks()
    assert len(tasks) == 1
    original = tasks[0]
    async with chat.sessions.begin() as session:
        category = await session.get(Category, original.task.category_id)
        assert category is not None
        assert category.name == "Study"

    # Existing category appears in the next draft's options and can be selected.
    other_review = await chat.create_review("Practice", "30")
    categories = await chat.click(await chat.click(other_review, "Ще"), "Категорія")
    review = await chat.click(categories, "Study")
    await chat.click(review, "Скасувати")
    assert [task.task.title for task in await chat.tasks()] == ["SQL"]

    details = await chat.open_task("SQL")
    review = await chat.click(details, "Редагувати")
    options = await chat.click(review, "Ще")
    await chat.click(options, "Назва")
    review = await chat.text("Cancelled title")
    await chat.click(review, "Скасувати")
    unchanged = (await chat.tasks())[0]
    assert unchanged.task.title == "SQL"
    assert unchanged.occurrence.version == original.occurrence.version

    review = await chat.click(await chat.open_task("SQL"), "Редагувати")
    options = await chat.click(review, "Ще")
    await chat.click(options, "Назва")
    review = await chat.text("Updated SQL")
    await chat.click(review, "Зберегти")
    edited = (await chat.tasks())[0]
    assert edited.task.id == original.task.id
    assert edited.task.title == "Updated SQL"
    assert edited.occurrence.version > original.occurrence.version

    details = await chat.open_task("Updated SQL")
    archive_confirmation = await chat.click(details, "Архівувати")
    assert (await chat.tasks())[0].task.archived_at is None
    data = _button(archive_confirmation, "Підтвердити архівування")
    await chat.click_data(data)
    await chat.click_data(data)
    archived = (await chat.tasks())[0]
    assert archived.task.archived_at is not None
    assert archived.occurrence.status == "cancelled"
    assert archived.occurrence.version == edited.occurrence.version + 1
    current = await chat.text("/tasks")
    assert not any(
        "Updated SQL" in button.text for row in current.rows for button in row
    )


async def test_complete_confirmation_preserves_history_on_repeated_click(chat_pair):
    chat, _, _ = chat_pair
    await chat.capture("SQL", "90")
    details = await chat.open_task("SQL")
    confirmation = await chat.click(details, "Завершити")
    pending = (await chat.tasks())[0]
    assert pending.occurrence.status == "pending"
    data = _button(confirmation, "Підтвердити завершення")
    await chat.click_data(data)
    await chat.click_data(data)

    completed = (await chat.tasks())[0]
    assert completed.task.id == pending.task.id
    assert completed.occurrence.id == pending.occurrence.id
    assert completed.occurrence.status == "completed"
    assert completed.occurrence.remaining_minutes == 0
    assert completed.occurrence.version == pending.occurrence.version + 1
    assert completed.occurrence.completed_at is not None

    # An archived completed task still carries its completed occurrence.
    listed = await chat.click(await chat.text("/tasks"), "Завершені")
    details = await chat.click(listed, "SQL", contains=True)
    confirmation = await chat.click(details, "Архівувати")
    await chat.click(confirmation, "Підтвердити архівування")
    archived = (await chat.tasks())[0]
    assert archived.task.archived_at is not None
    assert archived.occurrence.status == "completed"
    assert archived.occurrence.completed_at == completed.occurrence.completed_at


async def test_invalid_minutes_and_expired_save_preserve_backlog(chat_pair):
    chat, _, _ = chat_pair
    await chat.text("/add")
    await chat.text("SQL")
    for minutes in ("0", "-5", "invalid"):
        invalid = await chat.text(minutes)
        assert "Некоректне значення" in invalid.text
        assert not await chat.tasks()

    review = await chat.text("60")
    data = _button(review, "Зберегти")
    draft = await chat.draft()
    assert draft is not None
    chat.now = draft.expires_at + timedelta(seconds=1)
    response = await chat.click_data(data)
    assert "Чернетка застаріла." in response.text
    assert not await chat.tasks()
    assert await chat.draft() is None


async def test_existing_edit_draft_rejects_stale_version_on_save(chat_pair):
    chat, _, _ = chat_pair
    await chat.capture("SQL", "90")
    review = await chat.click(await chat.open_task("SQL"), "Редагувати")
    await chat.click(await chat.click(review, "Ще"), "Назва")
    review = await chat.text("Uncommitted title")
    draft = await chat.draft()
    assert draft is not None
    initial = (await chat.tasks())[0]

    async with chat.sessions.begin() as session:
        task = await session.get(Task, initial.task.id)
        occurrence = await session.get(TaskOccurrence, initial.occurrence.id)
        assert task is not None and occurrence is not None
        task.title = "Newer title"
        occurrence.version += 1

    await chat.click(review, "Зберегти")
    current = (await chat.tasks())[0]
    assert current.task.title == "Newer title"
    assert current.occurrence.version > initial.occurrence.version


async def test_replayed_ignored_message_cannot_be_consumed_as_title(chat_pair):
    chat, _, _ = chat_pair
    ignored = _message(chat.actor, chat._number(), "Old message")
    assert await chat.deliver(ignored) is None
    await chat.text("/add")
    waiting_for_title = await chat.draft()
    assert waiting_for_title is not None

    await chat.deliver(ignored)
    current = await chat.draft()
    assert current is not None
    assert current.id == waiting_for_title.id
    assert current.step == waiting_for_title.step
    assert current.validated_fields == waiting_for_title.validated_fields
    assert current.version == waiting_for_title.version
    assert not await chat.tasks()


async def test_concurrent_save_callback_creates_one_occurrence(chat_pair):
    chat, _, _ = chat_pair
    review = await chat.create_review("SQL", "90")
    event = chat.callback(_button(review, "Зберегти"))
    async with chat.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.telegram_user_id == chat.actor)
        )
        assert owner is not None
        version = owner.planning_version

    results = await asyncio.gather(chat.deliver(event), chat.deliver(event))
    assert all(isinstance(result, Reply) for result in results)
    tasks = await chat.tasks()
    assert len(tasks) == 1
    assert tasks[0].task.title == "SQL"
    assert tasks[0].occurrence.remaining_minutes == 90
    assert await chat.draft() is None

    async with chat.sessions.begin() as session:
        owner = await session.scalar(
            select(User).where(User.telegram_user_id == chat.actor)
        )
        assert owner is not None
        occurrences = (
            await session.scalars(
                select(TaskOccurrence).where(TaskOccurrence.user_id == owner.id)
            )
        ).all()
        assert len(occurrences) == 1
        assert owner.planning_version == version + 1


async def test_stale_edit_rolls_back_staged_category_creation(chat_pair):
    chat, _, _ = chat_pair
    await chat.capture("SQL", "90")
    review = await chat.click(await chat.open_task("SQL"), "Редагувати")
    categories = await chat.click(await chat.click(review, "Ще"), "Категорія")
    await chat.click(categories, "Нова категорія")
    review = await chat.text("Rollback category")
    original = (await chat.tasks())[0]

    async def current_categories() -> list[str]:
        async with chat.sessions.begin() as session:
            names = await session.scalars(
                select(Category.name)
                .join(User, User.id == Category.user_id)
                .where(User.telegram_user_id == chat.actor)
            )
            return list(names)

    assert await current_categories() == []
    async with chat.sessions.begin() as session:
        occurrence = await session.get(TaskOccurrence, original.occurrence.id)
        assert occurrence is not None
        occurrence.version += 1

    await chat.click(review, "Зберегти")
    latest = (await chat.tasks())[0]
    assert latest.task.category_id is None
    assert latest.task.title == "SQL"
    assert latest.occurrence.version > original.occurrence.version
    assert await current_categories() == []
