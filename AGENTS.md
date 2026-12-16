# Telegram Organizer

## Start with the smallest useful context

- Respect the user's scope. Planning does not authorize implementation, installations, infrastructure, commits or publishing. Inspect the workspace and preserve unrelated edits.
- Read [current state](docs/agents/PROJECT_STATE.md) once per session. For an assigned implementation issue run `python3 docs/agents/context.py TO-001` with its ID. Without Python, read just that heading in [backlog](docs/BACKLOG.md), dependency statuses and the matching [context map](docs/agents/CONTEXT_MAP.md) row. Open only relevant sections, interfaces and tests. Expand on ambiguity or risk.
- [Roadmap](docs/ROADMAP.md) owns order and gates. Backlog owns status and acceptance. Verify handoffs against current files. Record architecture changes in linked superseding [ADRs](docs/adr/README.md).
- For coordination, review, handoff or integration follow the relevant section of [workflow](docs/agents/WORKFLOW.md). One coordinator maintains [local claims using this template](docs/agents/TASK_REGISTRY.example.md). A solo session fills that role. Delegate only when authorized. Never assume a model, worktree or independent reviewer is available.

## Engineering

- Use English documentation and identifiers, Ukrainian bot copy. Use snake_case, PascalCase types, explicit units and typed public functions. Keep aiogram at the edge, planning pure with an injected clock, and external calls outside transactions.
- Scope all data and actions to the owner. Never record secrets, raw updates or personal schedules. Use one async session per operation. Commit revisions, versions and reminder changes atomically. Preserve history and handle retries safely.
- Keep changes reviewable. Follow [tests](docs/TESTING_STRATEGY.md) and [command contract](docs/DEPLOYMENT.md) as applicable. Add regression coverage for behavior changes. Review migrations and document recovery. For docs verify links, dependencies and totals.

## Before yielding

For each implementation issue write a [task summary](docs/agents/templates/task-summary.md) at completion or a [handoff](docs/agents/templates/handoff.md) if interrupted. Include checks and gaps. On integration the coordinator verifies evidence, updates status and state, releases claims and summarizes a milestone only after its gate passes. No task record for a chat-only answer.
