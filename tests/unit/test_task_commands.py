from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest

from organizer.modules.tasks.commands import TaskInput, TaskValidationError


@pytest.mark.parametrize("title", ["", "  ", "\n\t", "Read\0"])
def test_title_must_be_valid_database_text(title: str) -> None:
    with pytest.raises(TaskValidationError, match="title"):
        TaskInput(title=title, estimate_minutes=60)


@pytest.mark.parametrize("minutes", [0, -1, 2**31, True, 1.5])
def test_estimate_requires_positive_database_integer(minutes: int) -> None:
    with pytest.raises(TaskValidationError, match="estimate_minutes"):
        TaskInput(title="Read", estimate_minutes=minutes)


def test_deadline_requires_both_kind_and_time() -> None:
    with pytest.raises(TaskValidationError, match="together"):
        TaskInput("Read", 60, deadline_at=datetime(2027, 1, 4, tzinfo=UTC))
    with pytest.raises(TaskValidationError, match="together"):
        TaskInput("Read", 60, deadline_kind="soft")


def test_naive_instants_are_invalid() -> None:
    with pytest.raises(TaskValidationError, match="time zone"):
        TaskInput("Read", 60, earliest_start_at=datetime(2027, 1, 4))


def test_deadline_order_uses_instants_during_dst_fold() -> None:
    warsaw = ZoneInfo("Europe/Warsaw")
    first = datetime(2026, 10, 25, 2, 45, tzinfo=warsaw, fold=0)
    second = datetime(2026, 10, 25, 2, 15, tzinfo=warsaw, fold=1)
    TaskInput(
        "Read", 60, earliest_start_at=first, deadline_at=second, deadline_kind="soft"
    )

    with pytest.raises(TaskValidationError, match="must follow"):
        TaskInput(
            "Read",
            60,
            earliest_start_at=second,
            deadline_at=first,
            deadline_kind="soft",
        )


@pytest.mark.parametrize(
    ("enabled", "minimum", "maximum"),
    [(False, 20, 40), (True, None, 60), (True, 0, 60), (True, 60, 30), (True, 60, 60)],
)
def test_invalid_split_bounds_are_rejected(
    enabled: bool, minimum: int | None, maximum: int | None
) -> None:
    with pytest.raises(TaskValidationError):
        TaskInput(
            "Read",
            100,
            splittable=enabled,
            min_session_minutes=minimum,
            max_session_minutes=maximum,
        )


def test_valid_split_allows_one_or_more_sessions() -> None:
    for estimate in [60, 70, 130]:
        TaskInput(
            "Read",
            estimate,
            splittable=True,
            min_session_minutes=60,
            max_session_minutes=120,
        )
