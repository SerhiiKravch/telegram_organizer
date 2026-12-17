"""Short, versioned callback payloads independent of Telegram types."""

from base64 import urlsafe_b64decode, urlsafe_b64encode
from uuid import UUID

MAX_VERSION = 2**63 - 1


def uuid_token(value: UUID) -> str:
    return urlsafe_b64encode(value.bytes).decode("ascii").rstrip("=")


def parse_uuid(value: str) -> UUID:
    if len(value) != 22 or not value.isascii():
        raise ValueError("Invalid object token")
    decoded = UUID(bytes=urlsafe_b64decode(value + "=="))
    if uuid_token(decoded) != value:
        raise ValueError("Invalid object token")
    return decoded


def version_token(value: int) -> str:
    if not 0 <= value <= MAX_VERSION:
        raise ValueError("Invalid version")
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    result = ""
    while value:
        value, remainder = divmod(value, 36)
        result = digits[remainder] + result
    return result or "0"


def parse_version(value: str) -> int:
    if not value or len(value) > 13 or not value.isascii():
        raise ValueError("Invalid version")
    parsed = int(value, 36)
    if version_token(parsed) != value:
        raise ValueError("Invalid version")
    return parsed
