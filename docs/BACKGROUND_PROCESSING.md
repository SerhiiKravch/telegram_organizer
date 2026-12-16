# Background processing

## Decision

| Option | Operational trade-off |
|---|---|
| APScheduler | Convenient triggers, but persistent scheduling still requires reconciliation with business state and duplicate handling. |
| PostgreSQL due rows | Chosen. Atomic writes with plan changes and one backup boundary. Requires leases, retries and polling. |
| Redis queue | Useful for bursts and isolated consumers. Adds a service and a database-to-queue handoff. |
| Dedicated worker | Independent scaling and fault isolation. Can reuse PostgreSQL without adding a broker. |

## Scheduling and delivery

1. Materialize morning review, evening recap and planning by owner, job kind and local date. Roll the horizon even when the owner is offline. Reconcile missing upcoming jobs at startup and after settings changes. A planning job only creates a preview. An unchanged plan produces a short summary.
2. On accepted revision, manual edit or completion, create or retire reminder intents inside the same transaction. Use owner + stable logical session + notification kind + scheduled instant for deduplication. Rebind unchanged pending rows to the new revision. Preserve a matching sent record. Re-enable a previously cancelled unsent intent only if it becomes valid again.
3. Poll every five seconds initially. Claim a bounded due batch ordered by next_attempt_at and id using [FOR UPDATE SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html). Assign a unique lease token and 60-second lease, increment attempts and commit. Keep batch size within available sender concurrency.
4. Immediately before delivery recheck lease, owner, preferences, current logical block and due time, completion, expiry and quiet hours. Send outside the transaction with a timeout shorter than the lease. Complete only where token and processing state match. A cancellation racing an in-flight send cannot recall a message. Revalidate every callback.
5. On shutdown stop claiming, drain bounded work and let abandoned leases recover. Reclaim expired leases with a new token. For internal jobs store effects and completion atomically. For external sends acceptance followed by a crash can produce a duplicate. Do not promise exactly-once Telegram delivery.

## Proposed retry policy

| Condition | Action |
|---|---|
| Timeout, transient network or 5xx | Back off with jitter at 5 s, 30 s, 2 min, 10 min. Fail after five total attempts or expire earlier. |
| 429 | Honor retry_after and throttle the sender. Expire if no longer useful. |
| Blocked bot or forbidden chat | Disable delivery, record category and require explicit reactivation. |
| Invalid payload | Fail permanently, alert with sanitized event ID. |
| Quiet hours | Defer to next permissible instant only if still useful. Otherwise expire. |
| Restart after due time | Suppress pre-task alerts once started. Consolidate unanswered check-ins in the next review. Skip old digests and obsolete proposals. |

Daily tasks follow [local time policy](SCHEDULING_ENGINE.md). Distinguish cancellation, expiry and permanent failure. Report oldest due age, retries, expired leases, stale suppressions and failed count. Replay only after current-state checks. If sustained lag exceeds the [pilot target](PRODUCT_REQUIREMENTS.md), profile database and sender first, then move the same claim loop into a worker. Consider a broker with a transactional outbox only if measured throughput requires it.
