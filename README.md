# Telegram Organizer

A personal Telegram assistant that distributes tasks across seven local dates and proposes changes when the day goes off plan. The first release serves one owner in a private chat. Every record belongs to a user so the same services can later serve multiple accounts.

**M2 in progress · 17 December 2026**

Private onboarding and task management are implemented. The bot accepts /start from the configured owner, stores an IANA timezone, supports interactive capture and resumes unfinished drafts after restart. The task-management candidate passed local checks and independent review. Native PostgreSQL CI and a live Telegram smoke test remain pending for TO-006. Scheduling and reminders are future milestones.

## Run locally

Use Python 3.12, uv and Docker Compose. Copy .env.example to .env if it does not exist. Set BOT_TOKEN and ALLOWED_TELEGRAM_USER_ID for a private test bot. The sample database password is for local development only. Keep the password in DATABASE_URL consistent with POSTGRES_PASSWORD.

```sh
uv sync --locked
uv run organizer --check-config
docker compose up -d --wait db
uv run alembic upgrade head
uv run python -m organizer
```

Use one poller per token. In a private chat send /start, then Europe/Warsaw, then /start again. A different sender should receive no response.

After enrollment, send /add, enter a title and estimated minutes, and review the task before saving. Use the inline More menu to edit optional parameters. Send /tasks to open the backlog, edit a task or confirm its completion or archival. Send /cancel to discard an active draft without changing saved tasks. An unfinished draft resumes through /add and expires after 24 hours of inactivity during capture.

## Agent sessions

Start with [AGENTS.md](AGENTS.md) and [current state](docs/agents/PROJECT_STATE.md). Run `python3 docs/agents/context.py --ready` to see unclaimed candidates or `python3 docs/agents/context.py TO-001` for one brief. See [workflow](docs/agents/WORKFLOW.md) for role selection, ownership, reviews and handoffs. Human readers can use the full guide below.

## Start here

1. Read the [product contract](docs/PRODUCT_REQUIREMENTS.md) and [architecture](docs/ARCHITECTURE.md).
2. Pick the next milestone in the [roadmap](docs/ROADMAP.md). Use the [backlog](docs/BACKLOG.md) for issue dependencies, acceptance tests and estimates.
3. Follow [contributor instructions](AGENTS.md). Use [deployment](docs/DEPLOYMENT.md) for the local setup and release checks.

## Design guide

| Question | Specification |
|---|---|
| What does the user see? | [Telegram interactions](docs/TELEGRAM_UX.md) |
| What is stored and how are races resolved? | [Data model](docs/DATA_MODEL.md) |
| How are tasks split, scored and repaired? | [Scheduling engine](docs/SCHEDULING_ENGINE.md) |
| What happens after a restart? | [Background processing](docs/BACKGROUND_PROCESSING.md) |
| How are users and secrets protected? | [Security](docs/SECURITY.md) |
| How do we prove a change is safe? | [Testing strategy](docs/TESTING_STRATEGY.md) |
| Why these choices? | [Decision register](docs/adr/README.md) |

## First useful outcome

Add a task, place it around a fixed meeting, receive a reminder and record completion. The next milestone turns that manual plan into a seven-day proposal. Neither a model provider nor an HTTP server is required for the MVP.
