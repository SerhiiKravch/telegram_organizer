"""Transactional task management conversation, without Telegram dependencies."""

from datetime import datetime, timedelta
from typing import cast
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from organizer.infrastructure.database.models import (
    ConversationDraft,
    ProcessedAction,
    User,
    UserPreferences,
)
from organizer.modules.tasks.commands import TaskValidationError
from organizer.modules.tasks.conversation_fields import (
    DEADLINE_KINDS,
    ENERGIES,
    PRIORITIES,
    CaptureError,
    FieldValues,
    bounded_text,
    category_name,
    minutes,
    parse_local_instant,
    split_bounds,
    task_fields,
    task_input,
    validated_update,
    validation_message,
)
from organizer.modules.tasks.conversation_tokens import (
    parse_uuid,
    parse_version,
)
from organizer.modules.tasks.conversation_views import (
    MORE_FIELDS,
    OPEN_STATUSES,
    TASK_FILTERS,
    ConversationViews,
)
from organizer.modules.tasks.conversation_views import Button as Button
from organizer.modules.tasks.conversation_views import Reply as Reply
from organizer.modules.tasks.conversation_views import prefixed as _prefixed
from organizer.modules.tasks.service import (
    TaskConflictError,
    TaskNotFoundError,
    TaskView,
    archive_task,
    complete_task,
    create_category,
    create_task,
    edit_task,
    get_task,
    list_categories,
)

_DRAFT_LIFETIME = timedelta(hours=24)


def _valid_page(value: str) -> int:
    if not value.isascii() or not value.isdecimal() or len(value) > 9:
        raise ValueError("Invalid page")
    return int(value)


class _Conversation:
    def __init__(
        self, session: AsyncSession, owner: User, prefs: UserPreferences, now: datetime
    ) -> None:
        self.session = session
        self.owner = owner
        self.zone = ZoneInfo(prefs.timezone)
        self.now = now
        self.draft: ConversationDraft | None = None
        self.expired = False
        self.reference = "list"

    async def load(self) -> None:
        self.draft = await self.session.get(ConversationDraft, self.owner.id)
        if self.draft is not None and self.draft.expires_at <= self.now:
            self.expired = True
            await self.remove_draft()
            await self.session.flush()

    async def remove_draft(self) -> ConversationDraft | None:
        old = self.draft
        if old is not None:
            await self.session.delete(old)
            self.draft = None
        return old

    def start_draft(self, flow: str, step: str, fields: FieldValues) -> None:
        self.draft = ConversationDraft(
            user_id=self.owner.id,
            id=uuid4(),
            flow=flow,
            step=step,
            validated_fields=fields,
            version=0,
            expires_at=self.now + _DRAFT_LIFETIME,
        )
        self.session.add(self.draft)

    def transition(
        self, draft: ConversationDraft, step: str, fields: FieldValues | None = None
    ) -> None:
        draft.step = step
        if fields is not None:
            draft.validated_fields = fields
        draft.version += 1
        draft.expires_at = self.now + _DRAFT_LIFETIME

    def views(self) -> ConversationViews:
        return ConversationViews(
            self.session, self.owner.id, self.zone, self.now, self.draft
        )

    async def list_view(self, filter_name: str = "open", page: int = 0) -> Reply:
        self.reference = "list"
        return await self.views().list_view(filter_name, page)

    async def task_view(self, view: TaskView) -> Reply:
        self.reference = (
            "list" if view.task.archived_at is not None else f"task:{view.task.id}"
        )
        return await self.views().task_view(view)

    async def draft_view(self) -> Reply:
        self.reference = "draft" if self.draft is not None else "list"
        return await self.views().draft_view()

    async def current_view(self) -> Reply:
        return (
            await self.draft_view()
            if self.draft is not None
            else await self.list_view()
        )

    async def stale(self) -> Reply:
        return _prefixed(await self.current_view(), "Ця кнопка застаріла.")

    async def cancel(self) -> Reply:
        old = await self.remove_draft()
        if old is not None and old.flow != "create":
            task_id = UUID(cast(str, old.validated_fields["task_id"]))
            view = await get_task(self.session, self.owner.id, task_id)
            if view is not None:
                return _prefixed(await self.task_view(view), "Чернетку скасовано.")
        return _prefixed(
            await self.list_view(),
            "Чернетку скасовано." if old else "Немає активної чернетки.",
        )

    async def replay(self, reference: str | None) -> Reply:
        if self.draft is not None:
            return await self.draft_view()
        if reference and reference.startswith("task:"):
            view = await get_task(self.session, self.owner.id, UUID(reference[5:]))
            if view is not None:
                return await self.task_view(view)
        return await self.list_view()

    async def process(
        self, text: str | None, callback_data: str | None
    ) -> Reply | None:
        if text == "/add":
            if self.draft is None:
                self.start_draft("create", "title", {})
            reply = await self.draft_view()
            return (
                _prefixed(reply, "Чернетка застаріла. Почнімо заново.")
                if self.expired
                else reply
            )
        if text == "/tasks":
            reply = await self.list_view()
            return _prefixed(reply, "Чернетка застаріла.") if self.expired else reply
        if text == "/cancel":
            return await self.cancel()
        if text is not None and text.startswith("/add "):
            return Reply("Для покрокового додавання введіть /add.")
        if self.expired and (callback_data is not None or text is not None):
            return _prefixed(
                await self.list_view(),
                "Чернетка застаріла. Почніть заново командою /add.",
            )
        if callback_data is not None:
            if not callback_data.startswith(("td:", "tt:", "ts:")):
                return None
            return await self.callback(callback_data)
        if text is not None and self.draft is not None:
            if text.startswith("/"):
                return _prefixed(
                    await self.draft_view(),
                    "Продовжіть або скасуйте чернетку командою /cancel.",
                )
            return await self.accept_text(self.draft, text)
        return None

    async def callback(self, data: str) -> Reply:
        if len(data.encode("utf-8")) > 64:
            return await self.stale()
        parts = data.split(":")
        try:
            if len(parts) == 3 and parts[0] == "ts" and parts[1] in TASK_FILTERS:
                return await self.list_view(parts[1], _valid_page(parts[2]))
            if len(parts) == 4 and parts[0] == "tt":
                return await self.open_task(
                    parts[1], parse_uuid(parts[2]), parse_version(parts[3])
                )
            if len(parts) == 4 and parts[0] == "td":
                draft = self.draft
                if (
                    draft is not None
                    and draft.id == parse_uuid(parts[1])
                    and draft.version == parse_version(parts[2])
                ):
                    return await self.draft_callback(draft, parts[3])
        except ValueError:
            return await self.stale()
        return await self.stale()

    async def open_task(self, action: str, task_id: UUID, version: int) -> Reply:
        if action not in {"view", "edit", "archive", "complete"}:
            return await self.stale()
        view = await get_task(self.session, self.owner.id, task_id)
        if view is None or view.task.archived_at is not None:
            return _prefixed(await self.current_view(), "Задача недоступна.")
        if view.occurrence.version != version:
            reply = (
                await self.current_view()
                if self.draft is not None
                else await self.task_view(view)
            )
            return _prefixed(reply, "Ця кнопка застаріла.")
        if action == "view":
            return await self.task_view(view)
        if self.draft is not None:
            return _prefixed(
                await self.draft_view(),
                "Спочатку завершіть або скасуйте активну чернетку.",
            )
        if (
            action in {"edit", "complete"}
            and view.occurrence.status not in OPEN_STATUSES
        ):
            return _prefixed(
                await self.task_view(view), "Задачу вже завершено або скасовано."
            )
        self.start_draft(
            action, "review" if action == "edit" else "confirm", task_fields(view)
        )
        return await self.draft_view()

    async def back(self, draft: ConversationDraft) -> Reply:
        if draft.step == "confirm":
            return await self.cancel()
        if draft.step == "title" and "title" not in draft.validated_fields:
            return await self.cancel()
        if draft.step == "review":
            step = "estimate_minutes"
        elif draft.step == "estimate_minutes":
            step = "title"
        elif draft.step == "title":
            step = "review" if "estimate_minutes" in draft.validated_fields else "title"
        elif draft.step == "more":
            step = "review"
        elif draft.step == "category_name":
            step = "category"
        elif draft.step == "deadline_kind":
            step = "deadline_at"
        else:
            step = "more"
        self.transition(draft, step)
        return await self.draft_view()

    async def draft_callback(self, draft: ConversationDraft, action: str) -> Reply:
        if action == "resume":
            return await self.draft_view()
        if action == "cancel":
            return await self.cancel()
        if action == "back":
            return await self.back(draft)
        if draft.step in {"review", "confirm"} and action == "save":
            return await self.save(draft)
        if draft.step == "review" and action == "more":
            self.transition(draft, "more")
        elif draft.step == "more" and action in MORE_FIELDS:
            self.transition(
                draft,
                MORE_FIELDS[action],
                {**draft.validated_fields, "category_page": 0},
            )
        elif draft.step == "category":
            return await self.select_category(draft, action)
        else:
            try:
                changes = self.option_changes(draft, action)
                if changes is None:
                    return await self.stale()
                self.transition(
                    draft, "review", validated_update(draft.validated_fields, changes)
                )
            except TaskValidationError as error:
                return _prefixed(
                    await self.draft_view(),
                    f"Некоректне значення. {validation_message(error)}",
                )
        return await self.draft_view()

    def option_changes(
        self, draft: ConversationDraft, action: str
    ) -> FieldValues | None:
        step = draft.step
        if step == "priority" and action in PRIORITIES:
            return {"priority": action}
        if step == "energy_required" and (action in ENERGIES or action == "none"):
            return {step: action if action != "none" else None}
        if step == "deadline_kind" and action in DEADLINE_KINDS:
            return {
                "deadline_at": draft.validated_fields["pending_deadline"],
                "deadline_kind": action,
                "pending_deadline": None,
            }
        if action == "none":
            if step == "deadline_at":
                return {
                    "deadline_at": None,
                    "deadline_kind": None,
                    "pending_deadline": None,
                }
            if step in {"description", "earliest_start_at"}:
                return {step: None}
            if step == "split":
                return {
                    "splittable": False,
                    "min_session_minutes": None,
                    "max_session_minutes": None,
                }
        return None

    async def select_category(self, draft: ConversationDraft, action: str) -> Reply:
        fields = draft.validated_fields
        if action == "new":
            self.transition(draft, "category_name")
        elif action == "none":
            self.transition(
                draft, "review", {**fields, "category_id": None, "category_name": None}
            )
        elif action.startswith("p"):
            page = _valid_page(action[1:])
            self.transition(draft, "category", {**fields, "category_page": page})
        elif action.startswith("k"):
            category_id = parse_uuid(action[1:])
            categories = await list_categories(self.session, self.owner.id)
            if not any(category.id == category_id for category in categories):
                return await self.stale()
            self.transition(
                draft,
                "review",
                {**fields, "category_id": str(category_id), "category_name": None},
            )
        else:
            return await self.stale()
        return await self.draft_view()

    async def accept_text(self, draft: ConversationDraft, text: str) -> Reply:
        step = draft.step
        fields = draft.validated_fields
        try:
            next_step = "review"
            changes: FieldValues
            if step == "title":
                changes = {"title": bounded_text(text, 200)}
                next_step = (
                    "estimate_minutes" if "estimate_minutes" not in fields else "review"
                )
            elif step == "estimate_minutes":
                changes = {step: minutes(text)}
            elif step == "description":
                changes = {step: bounded_text(text, 1500)}
            elif step == "category_name":
                changes = {"category_name": category_name(text), "category_id": None}
            elif step == "earliest_start_at":
                changes = {step: parse_local_instant(text, self.zone).isoformat()}
            elif step == "deadline_at":
                changes = {
                    "pending_deadline": parse_local_instant(text, self.zone).isoformat()
                }
                next_step = "deadline_kind"
            elif step == "split":
                changes = split_bounds(text)
            else:
                raise CaptureError("Скористайтесь кнопками нижче.")
            self.transition(draft, next_step, validated_update(fields, changes))
        except CaptureError as error:
            return _prefixed(await self.draft_view(), f"Некоректне значення. {error}")
        except TaskValidationError as error:
            return _prefixed(
                await self.draft_view(),
                f"Некоректне значення. {validation_message(error)}",
            )
        return await self.draft_view()

    async def save(self, draft: ConversationDraft) -> Reply:
        fields = draft.validated_fields.copy()
        key = f"draft:{draft.id}"
        try:
            async with self.session.begin_nested():
                if draft.flow in {"create", "edit"}:
                    data = task_input(fields)
                    new_category = cast(str | None, fields.get("category_name"))
                    if new_category:
                        category = await create_category(
                            self.session, self.owner.id, new_category
                        )
                        data = task_input({**fields, "category_id": str(category.id)})
                    if draft.flow == "create":
                        view = await create_task(self.session, self.owner.id, key, data)
                    else:
                        view = await edit_task(
                            self.session,
                            self.owner.id,
                            key,
                            UUID(cast(str, fields["task_id"])),
                            cast(int, fields["task_version"]),
                            data,
                        )
                else:
                    task_id = UUID(cast(str, fields["task_id"]))
                    version = cast(int, fields["task_version"])
                    if draft.flow == "archive":
                        view = await archive_task(
                            self.session, self.owner.id, key, task_id, version
                        )
                    else:
                        view = await complete_task(
                            self.session,
                            self.owner.id,
                            key,
                            task_id,
                            version,
                            now=self.now,
                        )
        except TaskValidationError as error:
            return _prefixed(
                await self.draft_view(),
                f"Некоректне значення. {validation_message(error)}",
            )
        except (TaskNotFoundError, TaskConflictError):
            await self.remove_draft()
            if draft.flow != "create":
                latest = await get_task(
                    self.session, self.owner.id, UUID(cast(str, fields["task_id"]))
                )
                if latest is not None:
                    return _prefixed(
                        await self.task_view(latest),
                        "Дані змінилися. Відкрийте задачу знову.",
                    )
            return _prefixed(
                await self.list_view(), "Дані змінилися. Відкрийте задачу знову."
            )
        await self.remove_draft()
        if draft.flow == "archive":
            return _prefixed(await self.list_view(), "Задачу архівовано.")
        message = (
            "Задачу завершено." if draft.flow == "complete" else "Задачу збережено."
        )
        return _prefixed(await self.task_view(view), message)


async def handle_task_input(
    session: AsyncSession,
    owner: User,
    prefs: UserPreferences,
    update_id: int,
    *,
    text: str | None = None,
    callback_data: str | None = None,
    now: datetime,
) -> Reply | None:
    """Handle one authorized update inside the caller's locked owner transaction."""
    key = f"task-ui:{update_id}"
    prior = await session.get(ProcessedAction, (owner.id, key))
    if prior is not None and prior.result_ref is None:
        # An ignored message must stay ignored if a later update opens a draft.
        return None
    conversation = _Conversation(session, owner, prefs, now)
    await conversation.load()
    if prior is not None:
        return await conversation.replay(prior.result_ref)
    reply = await conversation.process(
        text.strip() if text is not None else None, callback_data
    )
    session.add(
        ProcessedAction(
            user_id=owner.id,
            operation_key=key,
            result_ref=conversation.reference if reply is not None else None,
        )
    )
    return reply
