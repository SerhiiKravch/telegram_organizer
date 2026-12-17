"""Validate time and callback inputs without a Telegram or database connection."""

from datetime import UTC, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest

from organizer.modules.tasks.conversation_fields import (
    CaptureError,
    bounded_text,
    parse_local_instant,
)
from organizer.modules.tasks.conversation_tokens import (
    MAX_VERSION,
    parse_uuid,
    parse_version,
    uuid_token,
    version_token,
)


def test_local_time_rejects_nonexistent_and_ambiguous_instants() -> None:
    zone = ZoneInfo("Europe/Warsaw")
    with pytest.raises(CaptureError):
        parse_local_instant("2026-03-29 02:30", zone)
    with pytest.raises(CaptureError):
        parse_local_instant("2026-10-25 02:30", zone)
    with pytest.raises(CaptureError):
        parse_local_instant("2026-10-25 02:30+03:00", zone)

    assert parse_local_instant("2026-10-25 02:30+02:00", zone) == datetime(
        2026, 10, 25, 0, 30, tzinfo=UTC
    )
    assert parse_local_instant("2026-10-25 02:30+01:00", zone) == datetime(
        2026, 10, 25, 1, 30, tzinfo=UTC
    )
    assert parse_local_instant("2026-12-17 10:00", zone) == datetime(
        2026, 12, 17, 9, 0, tzinfo=UTC
    )


@pytest.mark.parametrize("value", ["", " ", "x\0y", "a" * 121])
def test_text_bounds(value: str) -> None:
    with pytest.raises(CaptureError):
        bounded_text(value, 120)


@pytest.mark.parametrize("version", [0, 1, 36, MAX_VERSION])
def test_callback_tokens_round_trip(version: int) -> None:
    owner_object = UUID("09e983fb-8efe-4d4a-a75d-92892f3b2587")
    token = uuid_token(owner_object)
    assert len(token.encode()) == 22
    assert parse_uuid(token) == owner_object
    assert parse_version(version_token(version)) == version


@pytest.mark.parametrize("value", ["", "-1", "+1", "00", "A", "z" * 13])
def test_invalid_callback_version_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        parse_version(value)
