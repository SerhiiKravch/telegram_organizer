# Implementation backlog

Issue source of truth. Application issues start **Open**. Keep status in the metadata line and blockers in the body. The coordinator updates [local claims using this template](agents/TASK_REGISTRY.example.md) separately. Status moves from Open to In progress to Done, or Blocked with a recorded cause. A task is ready once its dependencies are done and its milestone is authorized. TO-001 is the entry point when implementation starts. These are local specifications, not published GitHub issues.

Each heading can become an issue title. Estimates include its tests and review. Common definition of done: acceptance observed, listed tests and relevant [quality checks](TESTING_STRATEGY.md) pass, docs and migrations updated where applicable, no new privacy leaks and evidence attached to the PR. Split large later estimates during discovery without reusing IDs. See [roadmap](ROADMAP.md) for gates.

## M0.5 · AI development workflow · Done

Administrative deliverables after M0. See [gate evidence](agents/summaries/milestones/M0.5.md). The [workflow](agents/WORKFLOW.md) defines how to use them.

| ID | Delivered | Acceptance |
|---|---|---|
| AI-001 | [Root instructions](../AGENTS.md) | One session entry point |
| AI-002 | [State](agents/PROJECT_STATE.md) | Current milestone, blockers and next action |
| AI-003 | [Context map](agents/CONTEXT_MAP.md) | One route per implementation issue |
| AI-004 | [Task record](agents/templates/task-summary.md) | Outcomes and verification survive a new session |
| AI-005 | [Milestone record](agents/templates/milestone-summary.md) | One compact record per gate |
| AI-006 | [Handoff](agents/templates/handoff.md) | Next check and unfinished changes explicit |
| AI-007 | [Role briefs](agents/roles/orchestrator.md) | Five distinct responsibilities |
| AI-008 | [Claims](agents/TASK_REGISTRY.example.md) | One coordinator and disjoint write scopes |
| AI-009 | [Review](agents/templates/review.md) | Independent and solo checks distinguished |
| AI-010 | [Budget policy](agents/WORKFLOW.md) | Risk-based selection and soft ceilings |
| AI-011 | [Integration](agents/WORKFLOW.md) | Isolated branches and combined-tree checks |
| AI-012 | [Record freshness](agents/WORKFLOW.md) | Changed contracts invalidate previous evidence |

## M1 · Foundation and private access

### TO-001 · Bootstrap the package

Done · 3–5 h · Depends on M0.5

Create uv metadata, CLI entry, validated settings and ignored local secrets.

- **Accept when** — Clean locked install imports the package and missing config fails safely.
- **Verify** — Smoke test both valid and missing settings.

### TO-002 · Create the database baseline

Done · 4–6 h · Depends on TO-001

Add Compose db, async session factory, Alembic and user ownership keys.

- **Accept when** — Empty database reaches one head and can create two isolated users.
- **Verify** — Migrate a fresh PostgreSQL instance and roll back a failed write.

### TO-003 · Gate private onboarding

Done · 4–7 h · Depends on TO-002

Wire aiogram polling, durable update processing, allowlist and zone capture.

- **Accept when** — Repeated /start resumes a single profile, including after process restart.
- **Verify** — Replay a synthetic update, deny group access and simulate a crash before acknowledgment.

### TO-004 · Establish CI checks

Done · 3–4 h · Depends on TO-001

Configure Ruff, mypy, pytest and GitHub Actions with PostgreSQL.

- **Accept when** — PR checks fail for a type error or a broken migration once migrations land.
- **Verify** — Run positive and intentionally failing checks in a disposable branch.

## M2 · Task capture and daily rules

### TO-005 · Store tasks and occurrences

Done · 5–8 h · Depends on TO-003

Add task, category and occurrence migrations, typed commands and owner-scoped CRUD.

- **Accept when** — One save produces one occurrence and deadline and split validation reject invalid combinations.
- **Verify** — Check duplicate save, invalid bounds and foreign ownership.

### TO-006 · Deliver interactive task management

Blocked · 4–7 h · Depends on TO-005

Implement /add, /tasks, category selection, edits, archive confirmation and resumable drafts.

- **Accept when** — Cancel preserves saved state and a restart resumes incomplete capture.
- **Verify** — Replay keyboard, cancel, expiry and archive scenarios.
- **Blocker** — Candidate implemented and independently reviewed. Run the complete hosted CI suite against native PostgreSQL 15 before marking Done. See [candidate evidence](agents/summaries/tasks/TO-006.md).

### TO-007 · Parse quick entry

Open · 3–5 h · Depends on TO-005

Map structured input into the same validated creation command.

- **Accept when** — Valid text and keyboard input persist equivalent work and invalid fields are named.
- **Verify** — Parameterize quoting, duplicate keys and incomplete deadlines.

### TO-008 · Configure weekly preferences

Open · 6–10 h · Depends on TO-005

Store local availability, category permissions, energy, reserves, workload and quiet hours with preview.

- **Accept when** — Weekends and overnight reservations render in the chosen zone.
- **Verify** — Test DST, empty permissions and overlapping rules.

## M3 · Manual calendar pilot

### TO-009 · Build calendar and revision storage

Open · 5–8 h · Depends on TO-005, TO-008

Migrate fixed events, absences, revision pointer, blocks and range checks. Add event management.

- **Accept when** — A user can add or cancel a meeting. Conflicting commitments cannot silently overlap.
- **Verify** — Race two event writes and test adjacent boundaries.

### TO-010 · Place sessions manually

Open · 5–8 h · Depends on TO-009, TO-006

Add /today, /tomorrow, /week, manual move, locks and transactional revision creation.

- **Accept when** — A move updates the visible agenda and preserves the previous revision.
- **Verify** — Test ownership, locked blocks and rollback.

### TO-011 · Record actual execution

Open · 5–8 h · Depends on TO-010

Add start, pause, resume, finish session, adjust remaining and complete actions with deduplication.

- **Accept when** — One open interval per user. Completion removes redundant allocations.
- **Verify** — Replay progress and race two starts.

### TO-012 · Implement durable due work

Open · 5–8 h · Depends on TO-002

Create job and notification tables, due indexes, leased claims, recovery and idempotent enqueue.

- **Accept when** — Two claimers cannot own the same lease and a crashed job becomes claimable.
- **Verify** — Exercise two connections and stale lease tokens.

### TO-013 · Send session reminders

Open · 5–9 h · Depends on TO-010, TO-011, TO-012

Reconcile pending rows on mutations, deliver reminders and check-ins, respect quiet hours, retry and expiry.

- **Accept when** — Moving a session retires its old alert. Silence never completes work.
- **Verify** — Fake Telegram failures and restart after acceptance.

## M4 · Seven-day scheduling

### TO-014 · Build a deterministic planning snapshot

Open · 5–8 h · Depends on TO-008, TO-009

Normalize UTC intervals, date boundaries, occupancy, locks and work budgets into pure inputs.

- **Accept when** — Seven local dates remain correct across DST and input permutations.
- **Verify** — Use spring, autumn and overnight fixtures.

### TO-015 · Rank and place whole tasks

Open · 6–10 h · Depends on TO-014

Implement hard filters, ranking, daily slot enumeration, normalized scoring and deterministic ties.

- **Accept when** — Indivisible work lands only in legal slots with reasons for uncovered minutes.
- **Verify** — Golden tests for blocked categories and hard versus soft lateness.

### TO-016 · Allocate sessions across days

Open · 6–10 h · Depends on TO-015

Generate legal partitions and account for committed and credited work.

- **Accept when** — A 480-minute task spans days and 130 minutes never leaves an invalid tail.
- **Verify** — Property-test bounds and minute conservation.

### TO-017 · Validate and repair placements

Open · 5–9 h · Depends on TO-016

Implement independent validator, bounded relocation and search-limit diagnostics.

- **Accept when** — Recover a known greedy failure and return a safe partial result on budget exhaustion.
- **Verify** — Compare tiny cases with exhaustive fixtures and shuffle inputs.

### TO-018 · Preview and apply the week

Open · 6–10 h · Depends on TO-017, TO-010, TO-013

Implement /plan, proposal storage, diffs, owner lock, version check and atomic reminder reconciliation.

- **Accept when** — Decline leaves the current week unchanged. Accept once activates exactly one revision.
- **Verify** — Race accepts, mutate before approval and inject a reminder failure.

## M5 · Adaptive assistance

### TO-019 · Repair the smallest affected scope

Open · 6–10 h · Depends on TO-018, TO-011

Implement adjacent, day and week repair for overrun, early finish, urgency, changed availability and lighter or heavier requests.

- **Accept when** — A local fix preserves tomorrow. Unresolved work is visible.
- **Verify** — Compare before and after logical keys for each trigger.

### TO-020 · Expose adaptive actions

Open · 5–8 h · Depends on TO-019

Wire /replan, extend, postpone, skip and missed-work recommendations with scoped differences.

- **Accept when** — Rejection preserves execution facts. Stale buttons offer the latest view.
- **Verify** — Run the overdue, no-reply and repeated-skip journeys.

### TO-021 · Automate local reviews

Open · 5–8 h · Depends on TO-018, TO-012

Generate morning agenda, evening recap and proposed week. Reconcile local jobs on startup and zone change.

- **Accept when** — One review per enabled kind and local date. No obsolete digest burst.
- **Verify** — Advance a fake clock over midnight, DST and downtime.

### TO-022 · Configure delivery modes

Open · 3–5 h · Depends on TO-013, TO-008

Add summaries only, default, guided and per-kind controls, lead time and quiet-hour editing.

- **Accept when** — Changing preferences reconciles future messages without cancelling tasks.
- **Verify** — Test a disabled check-in and overnight deferral.

## M6 · Personal MVP release

### TO-023 · Exercise end-to-end invariants

Open · 6–10 h · Depends on TO-020, TO-021, TO-022, TO-007, TO-004

Join journey fixtures, owner isolation, fault injection, schedule properties and latency measurement in CI or a repeatable benchmark.

- **Accept when** — Publish reproducible test and timing evidence and resolve hard failures.
- **Verify** — Run the release suite with two owners and a restarted worker.

### TO-024 · Package and monitor

Open · 5–8 h · Depends on TO-013, TO-004

Build a tagged image and Compose release config, readiness, heartbeat, sanitized logs and alerting.

- **Accept when** — An isolated deployment detects a stopped worker without exposing personal content.
- **Verify** — Simulate unhealthy database, missed heartbeat and failed rollout.

### TO-025 · Rehearse backup and recovery

Open · 4–7 h · Depends on TO-024

Configure encrypted off-host backups and document isolated restoration and lease reconciliation.

- **Accept when** — A restored database has consistent active plans and no outbound sends during rehearsal.
- **Verify** — Verify counts, permissions and recovery duration.

### TO-026 · Release the personal pilot

Open · 3–5 h · Depends on TO-023, TO-025

Review migration, rollout and rollback evidence. Deploy only in the authorized target environment.

- **Accept when** — One receiver serves the owner and a controlled reminder arrives. Record release and known limitations.
- **Verify** — Smoke-test /today, completion and restart.

## M7 · Routines and personalization

### TO-027 · Materialize recurrence

Open · 10–18 h · Depends on TO-026

Add rules, exceptions, stable keys and bounded generation with per-occurrence editing.

- **Accept when** — Retries do not duplicate daily or weekly work. Past history remains intact.
- **Verify** — Replay generation across DST and series edits.

### TO-028 · Offer habits and autonomy controls

Open · 8–16 h · Depends on TO-027

Define habit outcomes and an opt-in minor-change policy with audit and undo.

- **Accept when** — Only eligible moves apply automatically and significant changes still require consent.
- **Verify** — Exercise threshold boundaries, opt-out and undo.

## M8 · Natural language

### TO-029 · Evaluate typed intent extraction

Open · 8–14 h · Depends on TO-026

Build a consented, minimal-context schema parser, budget guard and ambiguity corpus.

- **Accept when** — The interview example asks for missing duration and emits no unauthorized writes.
- **Verify** — Test multilingual input, malformed output and injection.

### TO-030 · Confirm AI drafts

Open · 6–12 h · Depends on TO-029

Route validated drafts through current services and preview significant changes.

- **Accept when** — Declining a multi-action draft has no side effects.
- **Verify** — Test timeout fallback, repeated confirmation and forged owner fields.

## M9 · Mini App

### TO-031 · Expose scoped API

Open · 10–18 h · Depends on TO-026

Introduce FastAPI with verified launch data, versioned mutations and owner-scoped reads.

- **Accept when** — Expired launch data fails and stale edits cannot overwrite the bot.
- **Verify** — Contract tests for tampering, replay and races.

### TO-032 · Build the week view

Open · 14–26 h · Depends on TO-031

Implement the Mini App agenda, move preview and conflict display with TypeScript.

- **Accept when** — A confirmed move appears in both clients with updated notifications.
- **Verify** — Run cross-client flows and mobile layout checks.

## M10 · Behavioral adaptation

### TO-033 · Report personal trends

Open · 8–14 h · Depends on TO-026

Aggregate consented category durations, sample counts and optional weekly summaries.

- **Accept when** — Small samples are labeled and reports never cross owners.
- **Verify** — Check missing intervals, pauses and mixed zones.

### TO-034 · Evaluate adaptive suggestions

Open · 8–16 h · Depends on TO-033

Compare estimates and break suggestions against a fixed baseline on later observations.

- **Accept when** — Show recommendations only when evidence supports them and permit opt-out.
- **Verify** — Use temporal holdout and check no automatic mutation.
