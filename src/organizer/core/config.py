"""Runtime settings, loaded explicitly at the application boundary."""

from typing import Literal
from urllib.parse import urlsplit

from pydantic import PositiveInt, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "test", "production"] = "development"
    bot_token: SecretStr
    allowed_telegram_user_id: PositiveInt
    database_url: SecretStr
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("bot_token")
    @classmethod
    def validate_token(cls, value: SecretStr) -> SecretStr:
        token = value.get_secret_value()
        bot_id, _, secret = token.partition(":")
        if not bot_id.isdecimal() or not secret or any(c.isspace() for c in token):
            raise ValueError("Expected a Telegram bot token")
        return value

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr) -> SecretStr:
        url = value.get_secret_value()
        try:
            parts = urlsplit(url)
            if (
                parts.scheme == "postgresql+asyncpg"
                and parts.hostname
                and parts.port != 0
                and parts.path.strip("/")
                and not any(c.isspace() for c in url)
            ):
                return value
        except ValueError:
            # Parser errors can contain credentials. Give every failure the same message.
            pass
        raise ValueError("Expected a postgresql+asyncpg URL with host and database")
