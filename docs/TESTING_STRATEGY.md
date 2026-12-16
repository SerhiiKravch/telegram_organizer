# Testing strategy

Use an injected clock, explicit zone and deterministic IDs. No live Telegram calls in CI. Keep reproducible seeds and minimized failing snapshots free of personal data. Use PostgreSQL for transaction, range and locking tests. See [deployment commands](DEPLOYMENT.md).

| Suite | Coverage and pass conditions |
|---|---|
| Unit | Typed command validation, permission checks, progress credit, bounds, ranking and score monotonicity |
| Scheduling | Golden snapshots for seven-day load, hard and soft lateness, stable ties, urgent work, cancelled events, lock protection, early finish and bounded repair |
| Property | Hypothesis generates interval sets, zones, estimates, split bounds, priorities, interruptions and replay sequences. Assert all invariants below. |
| Database | Empty and previous migration paths, composite foreign keys, exclusion constraints, rollback on reminder failure, two simultaneous accepts and two claimers |
| Telegram | Synthetic updates and fake sender exercise onboarding, draft resume, cancel, malformed text, stale callbacks, unknown actors and keyboard actions |
| Worker | Fake time and scripted responses cover 429, 5xx, timeout after send, expired lease, shutdown, quiet hours, superseded blocks and replay |
| End-to-end | Private onboarding → structured task → fixed event → preview → accept → reminder → extend → replan → complete → recap. Restart between acceptance and delivery. |
| Performance | Record host, policy, seed, p50/p95 latency and queue lag for 100 open tasks across seven days. Compare with [pilot targets](PRODUCT_REQUIREMENTS.md). |

## Invariants for every generated result

1. All intervals are positive and half-open. Adjacent boundaries are valid. No mutually exclusive work, event or reservation overlaps.
2. Every new task lies within allowed local windows and categories, respects now, earliest start, mandatory gaps, daily capacity and hard deadlines. Soft lateness is visible.
3. Automatic planning preserves locked and fixed intervals, completed history and unaffected work outside repair scope. Completed tasks receive no new sessions.
4. Outstanding allocated minutes plus unplaced minutes equal remaining work. Each session respects split bounds. Unsplit work has at most one outstanding allocation. No effort disappears at a horizon boundary.
5. Identical inputs produce identical output, even after input row shuffling. A failed search leaves the accepted plan intact. A proposal alone creates no live reminders.
6. Only the active logical session can trigger an eligible pending reminder. Replay cannot double-credit time, double-apply revisions or create duplicate intents. Simulate uncertain external delivery separately.

## Required regression fixtures

- Europe/Warsaw on 2026-03-29 and 2026-10-25. Check gap and repeated 02:30, local midnight, 23/25-hour dates and one daily digest. Include a non-DST zone and overnight quiet hours.
- Split 130 minutes into 60–120 minute sessions. Reject a ten-minute tail. Give a 90-minute indivisible task three disconnected 30-minute gaps and expect NO_CONTIGUOUS_SLOT.
- An eight-hour task across five dates totals 480 minutes. After 210 credited minutes, future allocation plus backlog equals 270. Replay the credit and verify unchanged totals.
- Accept one proposal twice, accept two different proposals from one base version and edit a task before accepting. At most one new revision per base version. Old callbacks return current state.
- Stop after claim, after Telegram acceptance and before database acknowledgment. Check recovery, stale-token rejection, possible duplicate reporting and expiry of outdated reminders.
- Run the full journey with a second owner attempting a foreign callback. Confirm unchanged rows and no leaked title.

Release requires passing relevant suites, reviewed migration and recovery evidence, no unresolved hard-invariant failures and an explicit record of measured target deviations. No tests have run against a bot at the planning stage.
