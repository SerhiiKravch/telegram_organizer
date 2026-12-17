"""Capture-field validation and JSON representation for resumable drafts."""

import re
from datetime import UTC, datetime
from typing import cast
from unicodedata import normalize
from uuid import UUID
from zoneinfo import ZoneInfo

from organizer.modules.tasks.commands import TaskInput, TaskValidationError
from organizer.modules.tasks.service import TaskView

FieldValues = dict[str, object]

PRIORITIES = {
    "low": "Низький",
    "medium": "Середній",
    "high": "Високий",
    "urgent": "Терміновий",
}
ENERGIES = {"low": "Низька", "medium": "Середня", "high": "Висока"}
DEADLINE_KINDS = {"soft": "Гнучкий", "hard": "Жорсткий"}

FIELD_LABELS = {
    "title": "Назва",
    "estimate_minutes": "Тривалість",
    "description": "Опис",
    "category": "Категорія",
    "priority": "Пріоритет",
    "earliest_start_at": "Найраніший початок",
    "deadline_at": "Дедлайн",
    "deadline": "Дедлайн",
    "deadline_kind": "Тип дедлайну",
    "energy_required": "Енергія",
    "split": "Поділ на сесії",
    "min_session_minutes": "Мінімальна тривалість сесії",
    "max_session_minutes": "Максимальна тривалість сесії",
}


class CaptureError(ValueError):
    """Invalid interactive input with a localized user-facing explanation."""


def display_text(value: str, limit: int) -> str:
    return value if len(value) <= limit else value[: limit - 1] + "…"


def task_fields(view: TaskView) -> FieldValues:
    task = view.task
    return {
        "task_id": str(task.id),
        "task_version": view.occurrence.version,
        "title": task.title,
        "estimate_minutes": task.estimate_minutes,
        "description": task.description,
        "category_id": str(task.category_id) if task.category_id is not None else None,
        "priority": task.priority,
        "earliest_start_at": task.earliest_start_at.isoformat()
        if task.earliest_start_at
        else None,
        "deadline_at": task.deadline_at.isoformat() if task.deadline_at else None,
        "deadline_kind": task.deadline_kind,
        "energy_required": task.energy_required,
        "splittable": task.splittable,
        "min_session_minutes": task.min_session_minutes,
        "max_session_minutes": task.max_session_minutes,
    }


def _datetime_value(fields: FieldValues, key: str) -> datetime | None:
    value = cast(str | None, fields.get(key))
    return datetime.fromisoformat(value) if value is not None else None


def task_input(fields: FieldValues) -> TaskInput:
    category_id = cast(str | None, fields.get("category_id"))
    return TaskInput(
        title=cast(str, fields.get("title", "")),
        estimate_minutes=cast(int, fields.get("estimate_minutes", 0)),
        description=cast(str | None, fields.get("description")),
        category_id=UUID(category_id) if category_id else None,
        priority=cast(str, fields.get("priority", "medium")),
        earliest_start_at=_datetime_value(fields, "earliest_start_at"),
        deadline_at=_datetime_value(fields, "deadline_at"),
        deadline_kind=cast(str | None, fields.get("deadline_kind")),
        energy_required=cast(str | None, fields.get("energy_required")),
        splittable=cast(bool, fields.get("splittable", False)),
        min_session_minutes=cast(int | None, fields.get("min_session_minutes")),
        max_session_minutes=cast(int | None, fields.get("max_session_minutes")),
    )


def validated_update(fields: FieldValues, changes: FieldValues) -> FieldValues:
    updated = {**fields, **changes}
    if updated.get("title") is not None and updated.get("estimate_minutes") is not None:
        task_input(updated)
    return updated


def bounded_text(value: str, limit: int) -> str:
    value = value.strip()
    if not value or len(value) > limit or "\0" in value:
        raise CaptureError(f"Введіть від 1 до {limit} символів.")
    return value


def minutes(value: str) -> int:
    match = re.fullmatch(r"([0-9]{1,10})\s*(?:хв|m)?", value.strip())
    if not match or not 1 <= int(match.group(1)) <= 2**31 - 1:
        raise CaptureError("Вкажіть цілу додатну кількість хвилин.")
    return int(match.group(1))


def category_name(value: str) -> str:
    value = bounded_text(value, 120)
    name = " ".join(value.split())
    if len(normalize("NFKC", name).casefold().encode()) > 512:
        raise CaptureError("Скоротіть назву категорії.")
    return name


def split_bounds(value: str) -> FieldValues:
    match = re.fullmatch(r"([0-9]{1,10})\s*[-–]\s*([0-9]{1,10})", value.strip())
    if not match:
        raise CaptureError("Вкажіть межі у хвилинах, наприклад 30-60.")
    return {
        "splittable": True,
        "min_session_minutes": minutes(match.group(1)),
        "max_session_minutes": minutes(match.group(2)),
    }


def parse_local_instant(value: str, zone: ZoneInfo) -> datetime:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?:[+-]\d{2}:\d{2})?", value):
        raise CaptureError("Введіть дату й час у форматі 2026-12-18 14:30.")
    try:
        parsed = datetime.fromisoformat(value)
        wall = parsed.replace(tzinfo=None)
        valid = {
            instant
            for fold in (0, 1)
            if (instant := wall.replace(tzinfo=zone, fold=fold).astimezone(UTC))
            .astimezone(zone)
            .replace(tzinfo=None)
            == wall
        }
        if not valid:
            raise CaptureError(
                "Такого місцевого часу немає через переведення годинника. Оберіть інший час."
            )
        if parsed.tzinfo is not None:
            explicit = parsed.astimezone(UTC)
            if explicit not in valid:
                raise CaptureError("Зміщення UTC не відповідає місцевому часу.")
            return explicit
        if len(valid) != 1:
            options = " або ".join(
                instant.astimezone(zone).isoformat(timespec="minutes")
                for instant in sorted(valid)
            )
            raise CaptureError(f"Цей час неоднозначний. Введіть {options}.")
        return valid.pop()
    except (OverflowError, ValueError) as error:
        if isinstance(error, CaptureError):
            raise
        raise CaptureError("Введіть коректну дату та час.") from error


def show_instant(value: datetime | None, zone: ZoneInfo) -> str:
    return value.astimezone(zone).strftime("%d.%m.%Y %H:%M %z") if value else "—"


def validation_message(error: TaskValidationError) -> str:
    label = FIELD_LABELS.get(error.field, "Параметри задачі")
    if error.field in {"deadline", "deadline_at", "deadline_kind"}:
        return (
            f"{label}: перевірте послідовність часу початку та дедлайну і тип дедлайну."
        )
    if error.field in {"split", "min_session_minutes", "max_session_minutes"}:
        return f"{label}: тривалість має повністю ділитися на сесії у вказаних межах."
    if error.field == "estimate_minutes":
        return f"{label}: вкажіть додатне число хвилин більше за вже виконану роботу."
    return f"{label}: перевірте значення."
