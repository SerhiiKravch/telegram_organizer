"""Validated input shared by task creation and editing."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

_MAX_MINUTES = 2**31 - 1


class TaskValidationError(ValueError):
    """Report a validation error against a specific input field."""

    def __init__(self, field: str, message: str) -> None:
        self.field = field
        super().__init__(f"{field}: {message}")


def _check_minutes(value: int, field: str) -> None:
    if (
        not isinstance(value, int)
        or isinstance(value, bool)
        or not 1 <= value <= _MAX_MINUTES
    ):
        raise TaskValidationError(field, "must be a positive number of minutes")


def _check_instant(value: datetime | None, field: str) -> None:
    if value is not None and value.utcoffset() is None:
        raise TaskValidationError(field, "must include a time zone")


@dataclass(frozen=True, slots=True)
class TaskInput:
    title: str
    estimate_minutes: int
    description: str | None = None
    category_id: UUID | None = None
    priority: str = "medium"
    earliest_start_at: datetime | None = None
    deadline_at: datetime | None = None
    deadline_kind: str | None = None
    energy_required: str | None = None
    splittable: bool = False
    min_session_minutes: int | None = None
    max_session_minutes: int | None = None

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise TaskValidationError("title", "is required")
        if "\0" in self.title:
            raise TaskValidationError("title", "contains a null character")
        if self.description is not None and "\0" in self.description:
            raise TaskValidationError("description", "contains a null character")
        _check_minutes(self.estimate_minutes, "estimate_minutes")
        if self.priority not in {"low", "medium", "high", "urgent"}:
            raise TaskValidationError("priority", "must be low, medium, high or urgent")
        if self.energy_required not in {None, "low", "medium", "high"}:
            raise TaskValidationError("energy_required", "must be low, medium or high")
        self._validate_times()
        self._validate_split()

    def _validate_times(self) -> None:
        _check_instant(self.earliest_start_at, "earliest_start_at")
        _check_instant(self.deadline_at, "deadline_at")
        if (self.deadline_at is None) != (self.deadline_kind is None):
            raise TaskValidationError(
                "deadline", "time and kind must be provided together"
            )
        if self.deadline_kind not in {None, "soft", "hard"}:
            raise TaskValidationError("deadline_kind", "must be soft or hard")
        if (
            self.earliest_start_at is not None
            and self.deadline_at is not None
            and self.deadline_at.astimezone(UTC)
            <= self.earliest_start_at.astimezone(UTC)
        ):
            raise TaskValidationError("deadline_at", "must follow the earliest start")

    def _validate_split(self) -> None:
        minimum, maximum = self.min_session_minutes, self.max_session_minutes
        if not self.splittable:
            if minimum is not None or maximum is not None:
                raise TaskValidationError("split", "bounds require splitting")
            return
        if minimum is None or maximum is None:
            raise TaskValidationError("split", "both session bounds are required")
        _check_minutes(minimum, "min_session_minutes")
        _check_minutes(maximum, "max_session_minutes")
        if minimum > maximum:
            raise TaskValidationError("split", "minimum exceeds maximum")
        if not fits_split(self.estimate_minutes, minimum, maximum):
            raise TaskValidationError("split", "cannot partition the estimated minutes")


def fits_split(minutes: int, minimum: int, maximum: int) -> bool:
    """Check whether whole-minute sessions can use exactly this duration."""
    return (minutes + maximum - 1) // maximum <= minutes // minimum
