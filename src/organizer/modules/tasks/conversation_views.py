"""Read-only view construction for the task conversation."""

from dataclasses import dataclass
from datetime import datetime
from typing import cast
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from organizer.infrastructure.database.models import ConversationDraft
from organizer.modules.tasks.conversation_fields import (
    DEADLINE_KINDS,
    ENERGIES,
    FIELD_LABELS,
    PRIORITIES,
    FieldValues,
    display_text,
    show_instant,
    task_fields,
    task_input,
)
from organizer.modules.tasks.conversation_tokens import uuid_token, version_token
from organizer.modules.tasks.service import TaskView, list_categories, list_tasks

_PAGE_SIZE = 8
OPEN_STATUSES = frozenset({"pending", "in_progress", "paused"})
TASK_FILTERS = {
    "open": "Відкриті",
    "overdue": "Прострочені",
    "unplaced": "Нерозплановані",
    "partial": "Часткові",
    "done": "Завершені",
}
_STATUS = {
    "pending": "Відкрита",
    "in_progress": "В роботі",
    "paused": "Призупинена",
    "completed": "Завершена",
    "cancelled": "Скасована",
}
MORE_FIELDS = {
    "title": "title",
    "minutes": "estimate_minutes",
    "category": "category",
    "priority": "priority",
    "description": "description",
    "start": "earliest_start_at",
    "deadline": "deadline_at",
    "energy": "energy_required",
    "split": "split",
}
_PROMPTS = {
    "title": "Введіть назву задачі.",
    "estimate_minutes": "Введіть тривалість задачі у хвилинах, наприклад 60.",
    "description": "Введіть опис задачі або очистіть його кнопкою.",
    "earliest_start_at": "Введіть найраніший початок (РРРР-ММ-ДД ГГ:ХХ).",
    "deadline_at": "Введіть місцеву дату й час дедлайну (РРРР-ММ-ДД ГГ:ХХ).",
    "deadline_kind": "Оберіть тип дедлайну.",
    "priority": "Оберіть пріоритет.",
    "energy_required": "Оберіть потрібний рівень енергії.",
    "category": "Оберіть категорію задачі.",
    "category_name": "Введіть назву нової категорії.",
    "split": "Введіть межі тривалості сесій у хвилинах, наприклад 30-60, або вимкніть поділ.",
}


@dataclass(frozen=True, slots=True)
class Button:
    text: str
    data: str


@dataclass(frozen=True, slots=True)
class Reply:
    text: str
    rows: tuple[tuple[Button, ...], ...] = ()


def prefixed(reply: Reply, message: str) -> Reply:
    return Reply(f"{message}\n\n{reply.text}", reply.rows)


def _draft_button(draft: ConversationDraft, text: str, action: str) -> Button:
    return Button(
        text, f"td:{uuid_token(draft.id)}:{version_token(draft.version)}:{action}"
    )


def _list_button(
    label: str = "До списку", filter_name: str = "open", page: int = 0
) -> Button:
    return Button(label, f"ts:{filter_name}:{page}")


def _task_button(view: TaskView, label: str, action: str) -> Button:
    return Button(
        label,
        f"tt:{action}:{uuid_token(view.task.id)}:{version_token(view.occurrence.version)}",
    )


def _draft_nav(draft: ConversationDraft) -> tuple[Button, ...]:
    return (
        _draft_button(draft, "Назад", "back"),
        _draft_button(draft, "Скасувати", "cancel"),
    )


def _draft_action_rows(
    draft: ConversationDraft, choices: dict[str, str]
) -> list[tuple[Button, ...]]:
    return [(_draft_button(draft, label, action),) for action, label in choices.items()]


class ConversationViews:
    def __init__(
        self,
        session: AsyncSession,
        owner_id: UUID,
        zone: ZoneInfo,
        now: datetime,
        draft: ConversationDraft | None,
    ) -> None:
        self.session = session
        self.owner_id = owner_id
        self.zone = zone
        self.now = now
        self.draft = draft

    async def list_view(self, filter_name: str = "open", page: int = 0) -> Reply:
        views = await list_tasks(self.session, self.owner_id)
        views = [view for view in views if self.matches_filter(view, filter_name)]
        page = min(page, max(0, (len(views) - 1) // _PAGE_SIZE))
        visible = views[page * _PAGE_SIZE : (page + 1) * _PAGE_SIZE]
        text = f"Задачі · {TASK_FILTERS[filter_name]} · {self.zone.key}\n"
        text += (
            "\n".join(
                f"{display_text(view.task.title, 60)} — {view.occurrence.remaining_minutes} хв"
                for view in visible
            )
            or "Список порожній."
        )
        rows: list[tuple[Button, ...]] = [
            (_task_button(view, display_text(view.task.title, 60), "view"),)
            for view in visible
        ]
        pages = []
        if page:
            pages.append(_list_button("←", filter_name, page - 1))
        if (page + 1) * _PAGE_SIZE < len(views):
            pages.append(_list_button("→", filter_name, page + 1))
        if pages:
            rows.append(tuple(pages))
        filters = tuple(
            _list_button(label, name) for name, label in TASK_FILTERS.items()
        )
        rows.extend((filters[:2], filters[2:4], filters[4:]))
        if self.draft is not None:
            rows.append((_draft_button(self.draft, "Продовжити чернетку", "resume"),))
        return Reply(text, tuple(rows))

    def matches_filter(self, view: TaskView, filter_name: str) -> bool:
        occurrence = view.occurrence
        if filter_name == "done":
            return occurrence.status == "completed"
        if occurrence.status not in OPEN_STATUSES:
            return False
        if filter_name == "overdue":
            return (
                occurrence.deadline_at is not None
                and occurrence.deadline_at <= self.now
            )
        if filter_name == "partial":
            return occurrence.remaining_minutes < occurrence.estimate_minutes
        # All outstanding work is unplaced until calendar scheduling is introduced.
        return filter_name in {"open", "unplaced"}

    async def summary(self, fields: FieldValues) -> str:
        data = task_input(fields)
        categories = await list_categories(self.session, self.owner_id)
        selected = next(
            (
                category.name
                for category in categories
                if category.id == data.category_id
            ),
            "—",
        )
        selected = cast(str, fields.get("category_name") or selected)
        split = (
            f"{data.min_session_minutes}–{data.max_session_minutes} хв"
            if data.splittable
            else "Без поділу"
        )
        deadline = show_instant(data.deadline_at, self.zone)
        if data.deadline_kind is not None:
            deadline += f" ({DEADLINE_KINDS[data.deadline_kind]})"
        lines = [
            f"Назва: {display_text(data.title, 200)}",
            f"Тривалість: {data.estimate_minutes} хв",
            f"Категорія: {display_text(selected, 120)}",
            f"Пріоритет: {PRIORITIES[data.priority]}",
            f"Опис: {display_text(data.description or '—', 1500)}",
            f"Найраніший початок: {show_instant(data.earliest_start_at, self.zone)}",
            f"Дедлайн: {deadline}",
            f"Енергія: {ENERGIES.get(data.energy_required or '', '—')}",
            f"Поділ на сесії: {split}",
            f"Часовий пояс: {self.zone.key}",
        ]
        return "\n".join(lines)

    async def task_view(self, view: TaskView) -> Reply:
        if view.task.archived_at is not None:
            return prefixed(await self.list_view(), "Задача в архіві.")
        text = await self.summary(task_fields(view))
        text += f"\nСтан: {_STATUS[view.occurrence.status]}\nЗалишилось: {view.occurrence.remaining_minutes} хв"
        rows: list[tuple[Button, ...]] = []
        if view.occurrence.status in OPEN_STATUSES:
            rows.append(
                (
                    _task_button(view, "Редагувати", "edit"),
                    _task_button(view, "Завершити", "complete"),
                )
            )
        rows.append((_task_button(view, "Архівувати", "archive"),))
        rows.append((_list_button(),))
        return Reply(text, tuple(rows))

    async def draft_view(self) -> Reply:
        draft = self.draft
        if draft is None:
            return await self.list_view()
        fields = draft.validated_fields
        nav = _draft_nav(draft)
        if draft.step == "confirm":
            title = display_text(cast(str, fields["title"]), 200)
            if draft.flow == "archive":
                text = f"Архівувати задачу «{title}»?"
                label = "Підтвердити архівування"
            else:
                text = f"Завершити задачу «{title}»? Залишок буде обнулено."
                label = "Підтвердити завершення"
            return Reply(text, ((_draft_button(draft, label, "save"),), nav))
        if draft.step == "review":
            text = "Перевірте дані задачі.\n" + await self.summary(fields)
            return Reply(
                text,
                (
                    (
                        _draft_button(draft, "Зберегти", "save"),
                        _draft_button(draft, "Ще", "more"),
                    ),
                    nav,
                ),
            )
        if draft.step == "more":
            more_rows = _draft_action_rows(
                draft,
                {action: FIELD_LABELS[field] for action, field in MORE_FIELDS.items()},
            )
            return Reply("Оберіть параметр для зміни.", (*more_rows, nav))
        if draft.step == "category":
            return await self.category_view(draft)
        rows: list[tuple[Button, ...]] = []
        if draft.step == "priority":
            rows = _draft_action_rows(draft, PRIORITIES)
        elif draft.step == "deadline_kind":
            rows = _draft_action_rows(draft, DEADLINE_KINDS)
        elif draft.step == "energy_required":
            rows = _draft_action_rows(draft, {**ENERGIES, "none": "Без вимоги"})
        elif draft.step == "split":
            rows = [(_draft_button(draft, "Без поділу", "none"),)]
        elif draft.step in {"description", "earliest_start_at", "deadline_at"}:
            rows = [(_draft_button(draft, "Очистити", "none"),)]
        elif draft.step == "title" and draft.flow == "create" and "title" not in fields:
            nav = (_draft_button(draft, "Скасувати", "cancel"),)
        text = _PROMPTS[draft.step]
        if draft.step in {"earliest_start_at", "deadline_at"}:
            text += f" Часовий пояс: {self.zone.key}."
        value = fields.get(draft.step)
        if value is not None and draft.step in {
            "title",
            "estimate_minutes",
            "description",
        }:
            text += f"\nПоточне значення: {display_text(str(value), 200)}"
        return Reply(text, (*rows, nav))

    async def category_view(self, draft: ConversationDraft) -> Reply:
        categories = await list_categories(self.session, self.owner_id)
        page = min(
            cast(int, draft.validated_fields.get("category_page", 0)),
            max(0, (len(categories) - 1) // _PAGE_SIZE),
        )
        visible = categories[page * _PAGE_SIZE : (page + 1) * _PAGE_SIZE]
        rows: list[tuple[Button, ...]] = [
            (
                _draft_button(
                    draft,
                    display_text(category.name, 60),
                    "k" + uuid_token(category.id),
                ),
            )
            for category in visible
        ]
        pages = []
        if page:
            pages.append(_draft_button(draft, "←", f"p{page - 1}"))
        if (page + 1) * _PAGE_SIZE < len(categories):
            pages.append(_draft_button(draft, "→", f"p{page + 1}"))
        if pages:
            rows.append(tuple(pages))
        rows.extend(
            [
                (
                    _draft_button(draft, "Без категорії", "none"),
                    _draft_button(draft, "Нова категорія", "new"),
                ),
                _draft_nav(draft),
            ]
        )
        return Reply(_PROMPTS["category"], tuple(rows))
