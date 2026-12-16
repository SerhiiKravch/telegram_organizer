# Development and deployment

M1 supports private onboarding and CI. The production image, health probes and deployment steps below remain planned for M6.

## Local setup

Python 3.12, uv and PostgreSQL 15. Use [the README](../README.md) for installation and startup. Use separate test and production tokens. The offline config check validates settings only. Migrations require DATABASE_URL independently of bot credentials.

For integration tests, point DATABASE_URL at a dedicated disposable PostgreSQL database in the shell, then run:

```sh
uv run alembic upgrade head
TEST_DATABASE_URL="$DATABASE_URL" uv run pytest -q
```

Without TEST_DATABASE_URL, database cases skip. Do not use a production database. The bot stays offline in tests.

## Pull request checks

```sh
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest -q
```

GitHub Actions uses a temporary PostgreSQL service, applies migrations from empty and previous schema, checks for one Alembic head and schema drift, and runs tests. Tagged image builds are planned for TO-024. Review generated migrations manually. Use expand → backfill → contract across releases for destructive changes. Keep real tokens out of pull requests.

## Personal deployment

One always-on small Linux host with Docker Compose, app and db, persistent volume and restart policy. No public database port. Use outbound long polling with one receiver per token per [aiogram guidance](https://docs.aiogram.dev/en/latest/dispatcher/long_polling.html). Webhooks add TLS and ingress but permit multiple receivers. Neither option replaces persistent delivery records. [Telegram updates](https://core.telegram.org/bots/api#getting-updates) expire after at most 24 hours. Durably record or process inbound updates before advancing the polling offset. Test the chosen dispatch mode under crash.

- Release a reviewed immutable image after CI. Back up, stop the old receiver, migrate once, start one new receiver and verify private /today plus a controlled reminder. Avoid simultaneous pollers.
- Liveness checks event-loop heartbeat. Readiness checks database query, schema head, polling progress and worker heartbeat. Use a local command or container health probe. Alert on missed heartbeats, growing due age, repeated API failures and disk pressure. Emit structured JSON with event, correlation ID, duration, attempt, error class and application version.
- On failure stop delivery, return to the prior compatible image, verify schema and reconcile leases. If schema is incompatible use a reviewed forward fix or isolated restore. Never run automatic destructive downgrades.
- Proposed pilot policy: nightly encrypted pg_dump in custom format, separate off-host storage, 14 daily copies and monthly restore drill. Target at most 24 hours of data loss and four hours to recover. Verify row counts, current revision, ownership and pending work in an isolated database with sending disabled. Reconcile stale reminders before enabling the receiver.

See [security](SECURITY.md) and [background processing](BACKGROUND_PROCESSING.md). No hosting provider or running deployment has been selected.
