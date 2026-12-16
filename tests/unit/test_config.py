from pathlib import Path

import pytest
from pydantic import ValidationError

from organizer.core.config import Settings

ENV = {
    "APP_ENV": "test",
    "BOT_TOKEN": "123:synthetic-secret",
    "ALLOWED_TELEGRAM_USER_ID": "42",
    "DATABASE_URL": "postgresql+asyncpg://app:synthetic-password@localhost:5432/test",
    "LOG_LEVEL": "WARNING",
}


@pytest.fixture(autouse=True)
def isolate_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    for name in ENV:
        monkeypatch.delenv(name, raising=False)
        monkeypatch.delenv(name.lower(), raising=False)


def test_settings_read_dotenv_with_environment_precedence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    Path(".env").write_text("\n".join(f"{key}={value}" for key, value in ENV.items()))
    monkeypatch.setenv("LOG_LEVEL", "ERROR")
    settings = Settings()
    assert settings.allowed_telegram_user_id == 42
    assert settings.app_env == "test"
    assert settings.log_level == "ERROR"
    assert settings.bot_token.get_secret_value() == ENV["BOT_TOKEN"]
    assert settings.database_url.get_secret_value() == ENV["DATABASE_URL"]
    assert "synthetic" not in repr(settings)


def test_missing_settings_are_rejected() -> None:
    with pytest.raises(ValidationError) as exc:
        Settings()
    assert {error["loc"] for error in exc.value.errors()} == {
        ("allowed_telegram_user_id",),
        ("bot_token",),
        ("database_url",),
    }


@pytest.mark.parametrize(
    ("field", "invalid"),
    [
        ("BOT_TOKEN", ""),
        ("BOT_TOKEN", "synthetic-secret"),
        ("BOT_TOKEN", "123:synthetic secret"),
        ("DATABASE_URL", "postgresql://app:synthetic@host/db"),
        ("DATABASE_URL", "postgresql+asyncpg://host:synthetic/db"),
        ("DATABASE_URL", "postgresql+asyncpg://host/"),
        ("DATABASE_URL", "postgresql+asyncpg:///db"),
        ("ALLOWED_TELEGRAM_USER_ID", "0"),
        ("ALLOWED_TELEGRAM_USER_ID", "-1"),
        ("LOG_LEVEL", "synthetic"),
        ("APP_ENV", "synthetic"),
    ],
)
def test_invalid_settings_hide_secrets(
    monkeypatch: pytest.MonkeyPatch, field: str, invalid: str
) -> None:
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv(field, invalid)
    with pytest.raises(ValidationError) as exc:
        Settings()
    assert field.lower() in str(exc.value)
    assert "synthetic" not in str(exc.value)


def test_cli_checks_config_without_exposing_values(tmp_path: Path) -> None:
    import subprocess
    import sys

    command = [sys.executable, "-m", "organizer", "--check-config"]
    for env, status in [(ENV, 0), ({"BOT_TOKEN": "synthetic-secret"}, 2)]:
        result = subprocess.run(
            command, cwd=tmp_path, env=env, capture_output=True, text=True
        )
        assert result.returncode == status
        assert "synthetic" not in result.stdout + result.stderr
