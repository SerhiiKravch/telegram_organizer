# Product requirements

Approved scope from two discovery rounds and architecture review. The [roadmap](ROADMAP.md) sequences delivery. A manual pilot is an intermediate milestone.

## User outcomes and acceptance

| ID | User journey | Observable result |
|---|---|---|
| PR1 | Start in private chat and configure local time, sleep, work, weekends, categories and energy | A preview shows next available periods in the user's zone. Other accounts cannot access them. |
| PR2 | Capture a task by keyboard or structured text | Create, edit, cancel, complete and list tasks with title, description, category, priority, estimate, earliest start, preferred windows, split rules and optional hard or soft deadline. Unplaced minutes stay visible. |
| PR3 | Block a meeting or absence, reserve meals and rest, move or lock a session | Conflicts are explained before saving. Fixed commitments survive regeneration. |
| PR4 | Request a week or receive the evening proposal | Seven local dates show daily load, start and end times, breaks, conflicts and remaining work. Only approval commits algorithmic changes. |
| PR5 | Start, pause, finish early, extend, postpone, skip or add urgent work | Actual history survives. The user sees the smallest feasible change and can reject it. Silence leaves completion unknown. |
| PR6 | Review missed work | Recommend a feasible day using deadline, type, priority and repeated misses. Offer backlog or revised estimate. Never blindly roll everything forward. |
| PR7 | Configure notifications | Default pre-task reminder and end check-in, independent morning overview, evening recap and planning, quiet hours, recovery after downtime. |
| PR8 | Work on a long task over several days | Each session respects its bounds. Progress, remaining effort and unplaced effort are distinct. |

## Business policy

- All areas of life share a calendar. Availability can allow selected categories only. A task may override preferred energy or time, never an explicit prohibition.
- Mandatory reservations block scheduling. Preferred productivity windows influence ranking. Fixed calendar events occupy time independently of task workload.
- A hard deadline disallows late automatic placement. A soft one permits visible lateness. A user must explicitly revise an impossible hard deadline or leave work unresolved.
- User-entered facts such as completion or a cancelled meeting take effect immediately. Bot-proposed changes to other sessions require approval. A declined proposal cannot undo an actual event.
- Keep unconfirmed, missed, overdue and unscheduled states separate. A skipped session does not cancel its task.

## Proposed defaults for pilot validation

| Setting | Initial assumption |
|---|---|
| Calendar | Today plus six local dates, Monday-first weekday settings, explicit IANA zone confirmation |
| UI | Ukrainian, private owner allowlist, editable sample categories |
| Load | 360 task minutes per day, 20% reserve of discretionary time, 10-minute break after a session |
| Planning | 30-minute near-term protection, 5-minute candidate grid, exact deadline and boundary checks |
| Messages | Morning 08:00, evening recap and proposal 21:00, reminder 10 minutes before, quiet 22:00–08:00 |
| Splitting | Off unless enabled, suggested bounds 25–90 minutes |

These are tunable starting values. Confirm during onboarding, including whether work counts towards daily limits. No zone is inferred from language.

## Quality targets and boundaries

Deterministic output for identical snapshots, transactional updates, restart recovery, owner isolation and redacted logs are release requirements. Proposed pilot targets on the intended host are p95 planning under two seconds for 100 open tasks over seven dates and p95 on-time job claims within 30 seconds under healthy conditions. Measure before release. Telegram delivery latency is external.

After MVP consider minor automatic changes by opt-in, recurring tasks and habits, projects and dependencies, adaptive rest, language input, Mini App, external calendars and behavioral analytics. Weekly availability templates are part of MVP. No public sign-up, billing, AI dependency or unattended acceptance in MVP.
