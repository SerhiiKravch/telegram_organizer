# PostgreSQL data model

Logical design for migrations. Use UUID primary keys, timestamptz instants, date for local dates, time for local wall clocks, integer minutes and explicit enums or checked text. All owned rows carry user_id. Reference users.id and use unique (user_id,id) plus composite foreign keys to prevent cross-owner links. Default to restricted deletes for history.

```mermaid
erDiagram
    USERS ||--|| USER_PREFERENCES : configures
    USERS ||--o{ AVAILABILITY_WINDOWS : defines
    USERS ||--o{ ENERGY_WINDOWS : defines
    USERS ||--o{ RESERVED_WINDOWS : reserves
    USERS ||--o{ CATEGORIES : owns
    AVAILABILITY_WINDOWS ||--o{ WINDOW_CATEGORIES : permits
    CATEGORIES ||--o{ WINDOW_CATEGORIES : selects
    CATEGORIES ||--o{ CATEGORY_PREFERENCES : guides
    CATEGORIES o|--o{ TASKS : groups
    USERS ||--o{ TASKS : owns
    TASKS ||--o{ TASK_WINDOWS : prefers
    TASKS ||--o{ TASK_OCCURRENCES : generates
    TASK_OCCURRENCES ||--o{ TASK_EXECUTIONS : records
    TASK_OCCURRENCES o|--o{ SCHEDULE_BLOCKS : occupies
    USERS ||--o{ CALENDAR_EVENTS : fixes
    USERS ||--o{ SCHEDULE_PROPOSALS : reviews
    USERS ||--o{ SCHEDULE_REVISIONS : accepts
    SCHEDULE_REVISIONS ||--o{ SCHEDULE_BLOCKS : contains
    SCHEDULE_BLOCKS o|--o{ NOTIFICATIONS : triggers
```

## Tables and constraints

| Table | Principal fields and rules |
|---|---|
| users | telegram_user_id bigint unique, private_chat_id bigint, planning_version bigint, active_revision_id nullable, created_at, disabled_at |
| user_preferences | user_id primary key, timezone IANA, daily_limit_minutes positive, break_minutes nonnegative, reserve_percent 0–99, quiet_start/end, morning_at, evening_at, notification_mode, lead_minutes |
| availability_windows | weekday 1–7, local_start/end, ends_next_day, category_mode all or allowlist. Reject ambiguous overlapping policies. |
| window_categories | window_id, category_id unique pair. Empty allowlist permits nothing, including uncategorized tasks. |
| energy_windows, reserved_windows | Same local interval shape. Energy low/medium/high without overlaps. Reservations carry kind sleep/meal/rest/personal. |
| categories, category_preferences | Unique normalized name per owner. Preferred weekday/time windows and energy requirement per category. |
| tasks | category_id optional, title required, description, priority low/medium/high/urgent, estimate_minutes positive, earliest_start_at, deadline_at and hard/soft kind both present or both absent, energy_required, splittable, min/max_session_minutes, created_at, updated_at, archived_at |
| task_windows | task_id, weekday, local_start/end, ends_next_day. Soft preferences override category defaults. |
| task_occurrences | task_id, occurrence_key, status, estimate_minutes, remaining_minutes nonnegative, deadline snapshot and kind, completed_at, version. Unique (task_id,occurrence_key), use once in MVP. |
| task_executions | occurrence_id, optional source_block_id, started_at, ended_at nullable, credited_minutes, outcome. One open interval per owner. Pausing closes the interval. |
| calendar_events | title, kind meeting/absence, start_at, end_at, source_zone, cancelled_at. Positive duration. Preserve cancelled records. |
| schedule_revisions | sequence unique per owner, parent_id, source manual/accepted/fact, created_at. Immutable plan snapshots. |
| schedule_blocks | revision_id, stable logical_key, kind task/break/reserved, occurrence_id required only for task, start_at, end_at, locked, source. Unique (revision_id,logical_key). |
| block_outcomes | logical_key, outcome, recorded_at, occurrence_id, action_key unique per user. Append changes such as skipped, awaiting_confirmation or completed. |
| schedule_proposals | base_version, base_revision_id, candidate JSONB, diff JSONB, reasons, schema_version, expires_at, state pending/applied/rejected/expired/stale, applied_revision_id |
| notifications | kind, block_id optional, logical_key, due_at, expires_at, next_attempt_at, status, attempts, lease_until, lease_token, dedup_key unique per owner, sent_at, provider_message_id, error_class |
| scheduled_jobs | kind, local_date, due_at, status, attempts, lease_until, lease_token, next_attempt_at, unique (user_id,kind,local_date) for daily operations |
| processed_actions | owner, operation_key, result_ref, created_at. Unique (user_id,operation_key). Use user_id as owner column. |
| conversation_drafts | user_id primary key, unique id, flow, step, validated_fields JSONB object, version nonnegative, expires_at. Keep one resumable multi-step draft per owner. The draft ID and version reject stale keyboard actions. |

Split bounds must satisfy 0 < min ≤ max when enabled. Use half-open [start,end) intervals. Instants are compared in UTC. Recurring availability follows local weekdays. Split overnight windows at local midnight. Follow [time rules](SCHEDULING_ENGINE.md) for DST.

## Integrity and access paths

- B-tree indexes on (user_id,status,deadline_at) for occurrences, (user_id,start_at) for active events, (user_id,revision_id,start_at) for blocks and (user_id,occurrence_id,started_at) for executions.
- Partial unique index on task_executions(user_id) where ended_at is null. Partial indexes on (next_attempt_at,id) for pending/retry jobs and notifications and lease_until for processing. Index pending proposals by (user_id,expires_at).
- Use [PostgreSQL range exclusion](https://www.postgresql.org/docs/current/rangetypes.html#RANGETYPES-CONSTRAINT) with btree_gist on (user_id equality, revision_id equality, tstzrange overlap) for blocks within a revision. Apply a separate active-event exclusion per owner. Check cross-table conflicts under the same owner lock. Merge reservations and subtract fixed occupancy before materializing reserved blocks.
- Archive task definitions and cancel open occurrences. Keep execution and revision history. Define retention and erasure before public release.

## State and transactions

1. **Capture.** In one transaction deduplicate the update, lock the owner, create task and occurrence, increment planning_version and store the result reference. Apply the same protocol to edits. Update open occurrence snapshots deliberately, never rewrite completed history.
2. **Plan.** Read all inputs in one repeatable-read snapshot. Compute outside the transaction. Store a pending proposal only if the owner version still matches. Proposals cannot enqueue task reminders.
3. **Accept.** Lock owner then proposal in a consistent order. Return the prior result on replay. Verify owner, pending state, expiry, base_version, active revision and current time. Revalidate constraints, including newly elapsed slots. On failure mark stale and offer regeneration. Otherwise insert a revision, switch active pointer, increment version, reconcile notifications and record acceptance in one commit.
4. **Record facts.** Start, pause, complete and credit progress exactly once. Completion or explicit calendar changes may invalidate future blocks. Commit necessary removals and reminder cancellations immediately. Show displaced minutes in backlog. Propose reallocation separately. For a new event that displaces work, show affected sessions before explicit save. Refuse collisions with other fixed or locked commitments until resolved.
5. **History.** Retain unchanged logical keys across revisions. Preserve sessions outside the recalculated horizon. Execution records link to original blocks. Never derive progress by summing historical plans.

Occurrence transitions are pending → in_progress ↔ paused → completed, with direct completion or cancellation from any open state. Completion sets remaining to zero. A skipped session leaves work open. Derive scheduling coverage from valid outstanding minutes, and overdue from deadline plus open state. A conflict is an additional reason, independent of coverage.

## Later recurrence

Add recurrence_rules(task_id, local_start, zone, frequency, interval, weekdays, until_date) and date exceptions. Materialize bounded occurrences with a stable local occurrence key and unique constraint. A series edit applies to selected future occurrences only. Keep completed history and individual overrides. This is separate from weekly preference windows.
