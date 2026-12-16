# Telegram Organizer

A personal Telegram assistant that distributes tasks across seven local dates and proposes changes when the day goes off plan. The first release serves one owner in a private chat. Every record belongs to a user so the same services can later serve multiple accounts.

**Planning baseline · 16 December 2026**  
Architecture approved. This directory contains planning documents and a local context reader. There is no runnable bot, environment, migration or CI pipeline yet.

## Agent sessions

Start with [AGENTS.md](AGENTS.md) and [current state](docs/agents/PROJECT_STATE.md). Run `python3 docs/agents/context.py --ready` to see unclaimed candidates or `python3 docs/agents/context.py TO-001` for one brief. See [workflow](docs/agents/WORKFLOW.md) for role selection, ownership, reviews and handoffs. Human readers can use the full guide below.

## Start here

1. Read the [product contract](docs/PRODUCT_REQUIREMENTS.md) and [architecture](docs/ARCHITECTURE.md).
2. Pick the next milestone in the [roadmap](docs/ROADMAP.md). Use the [backlog](docs/BACKLOG.md) for issue dependencies, acceptance tests and estimates. Start with **TO-001**.
3. Follow [contributor instructions](AGENTS.md). Use [deployment](docs/DEPLOYMENT.md) for the planned local setup and release checks.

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
