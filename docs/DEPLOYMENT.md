# Development and deployment

Planned command contract for TO-001 and later issues. The planning checkout contains no executable package. Do not run these commands until their referenced files exist.

## Local setup

Target Python 3.12 as a provisional baseline. Resolve compatible aiogram 3, SQLAlchemy 2 async, asyncpg, Alembic, Pydantic and pydantic-settings with uv. Verify interpreter and PostgreSQL image support on Apple Silicon and Linux CI. Pin the tested interpreter, PostgreSQL major and lockfile before releasing. Use Ruff, mypy, pytest, pytest-asyncio and Hypothesis as development dependencies.

1. Copy .env.example to an ignored .env. Set APP_ENV, BOT_TOKEN, ALLOWED_TELEGRAM_USER_ID, DATABASE_URL and LOG_LEVEL. Validate required values at startup. Use a disposable test bot and separate test database.
2. Once scaffolded, use the following commands from the project root. The db service must be healthy before migrations. Configure Alembic to share metadata and load credentials from settings.

```sh
uv sync --locked
docker compose up -d db
uv run alembic upgrade head
uv run python -m organizer
```

The planned module entry point delegates to main.py via __main__.py. Keep the bot disabled for offline tests.

## Pull request checks

```sh
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest -q
```

GitHub Actions should use a temporary PostgreSQL service, apply migrations from empty and previous schema, check for one Alembic head and schema drift, run tests and build a tagged image. Review generated migrations manually. Use expand → backfill → contract across releases for destructive changes. Keep real tokens out of pull requests.

## Personal deployment

One always-on small Linux host with Docker Compose, app and db, persistent volume and restart policy. No public database port. Use outbound long polling with one receiver per token per [aiogram guidance](https://docs.aiogram.dev/en/latest/dispatcher/long_polling.html). Webhooks add TLS and ingress but permit multiple receivers. Neither option replaces persistent delivery records. [Telegram updates](https://core.telegram.org/bots/api#getting-updates) expire after at most 24 hours. Durably record or process inbound updates before advancing the polling offset. Test the chosen dispatch mode under crash.

- Release a reviewed immutable image after CI. Back up, stop the old receiver, migrate once, start one new receiver and verify private /today plus a controlled reminder. Avoid simultaneous pollers.
- Liveness checks event-loop heartbeat. Readiness checks database query, schema head, polling progress and worker heartbeat. Use a local command or container health probe. Alert on missed heartbeats, growing due age, repeated API failures and disk pressure. Emit structured JSON with event, correlation ID, duration, attempt, error class and application version.
- On failure stop delivery, return to the prior compatible image, verify schema and reconcile leases. If schema is incompatible use a reviewed forward fix or isolated restore. Never run automatic destructive downgrades.
- Proposed pilot policy: nightly encrypted pg_dump in custom format, separate off-host storage, 14 daily copies and monthly restore drill. Target at most 24 hours of data loss and four hours to recover. Verify row counts, current revision, ownership and pending work in an isolated database with sending disabled. Reconcile stale reminders before enabling the receiver.

See [security](SECURITY.md) and [background processing](BACKGROUND_PROCESSING.md). No hosting provider or running deployment has been selected.
