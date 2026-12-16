# Delivery roadmap

Planning baseline 2026-12-16 · M1 implemented · Local evidence in the [M1 report](agents/summaries/milestones/M1.md)

Use this file for release order and exit criteria. [Backlog](BACKLOG.md) holds per-issue scope, estimates, technical prerequisites and tests. Phases group deliverables. Tasks can start early when prerequisites permit. All estimates are engineering hours for one developer, including issue-level tests. Exclude provider approvals, idle time, major redesigns and post-launch operations.

## Decision summary

- **First usable manual pilot** through M3, 57–93 h. Capture work, place a session, receive a reminder and record completion.
- **Personal MVP** through M6, 122–201 h. Includes approval-based adaptation and recovery drills. Use this bottom-up range in place of the earlier rough 140–226 h estimate.
- **Optional work** M7–M10, 72–134 h if all four tracks are funded. Re-estimate after pilot feedback. Projects, task dependencies and calendar sync remain unestimated options.
- **M0 completed in discovery.** Confirm product rules, inspect the empty workspace, approve architecture, publish [requirements](PRODUCT_REQUIREMENTS.md) and [ADRs](adr/README.md). Gate is a consistent planning set with verified references. No implementation time charged. Remaining risk is unvalidated defaults.

### M0.5 · AI development workflow · Done

After M0, prepare selective context, summaries, handoffs, role briefs, claim coordination, independent review and source freshness checks. [AI-001 through AI-012](BACKLOG.md) are documentation and tooling tasks outside product estimates. See [gate evidence](agents/summaries/milestones/M0.5.md). Exit requires all implementation IDs to resolve to one route, correct readiness and usable review and transfer templates. Runtime enforcement and live parallel execution remain untested.

## Implementation milestones

| Milestone | Deliverable | Issues | Effort |
|---|---|---|---|
| M1 | Foundation and private access | TO-001–TO-004 | 14–22 h |
| M2 | Task capture and daily rules | TO-005–TO-008 | 18–30 h |
| M3 | Manual calendar pilot | TO-009–TO-013 | 25–41 h |
| M4 | Seven-day scheduling | TO-014–TO-018 | 28–47 h |
| M5 | Adaptive assistance | TO-019–TO-022 | 19–31 h |
| M6 | Personal MVP release | TO-023–TO-026 | 18–30 h |
| M7 | Routines and personalization | TO-027–TO-028 | 18–34 h |
| M8 | Natural language | TO-029–TO-030 | 14–26 h |
| M9 | Mini App | TO-031–TO-032 | 24–44 h |
| M10 | Behavioral adaptation | TO-033–TO-034 | 16–30 h |

## Critical path and parallel work

The longest prerequisite chain to release using midpoint estimates is TO-001 → TO-002 → TO-003 → TO-005 → TO-008 → TO-009 → TO-014 → TO-015 → TO-016 → TO-017 → TO-018 → TO-019 → TO-020 → TO-023 → TO-026. This assumes available parallel capacity. A solo developer should budget the full effort above.

- After TO-001 start CI alongside storage. After TO-002 the lease queue can progress alongside onboarding.
- After TO-005 build the wizard, parser and preferences independently. After TO-009 manual placement and snapshot calculations can proceed together.
- Deployment rehearsal can begin after reminder delivery and CI. Reviews and adaptive repair can run independently after proposal acceptance.
- M7 through M10 depend on the personal MVP, not on one another. Prioritize with usage evidence.

## Milestone gates

Each gate requires all listed issues to meet the backlog definition of done plus the observable exit condition. Record evidence with the release revision. A failed gate keeps the milestone open.

### M1 · Foundation and private access · Local checks passed

Deliver a working private /start on a reproducible stack.

- **Prerequisites** — Completed M0.5 workflow baseline.
- **Scope** — Bootstrap the package · Create the database baseline · Gate private onboarding · Establish CI checks.
- **Exit condition** — Owner gets a response after restart and a stranger gets none.
- **Test evidence** — Smoke test both valid and missing settings. Migrate a fresh PostgreSQL instance and roll back a failed write. Replay a synthetic update, deny group access and simulate a crash before acknowledgment. Run positive and intentionally failing checks in a disposable branch.
- **Risks** — Token availability, dependency compatibility and polling offsets.

### M2 · Task capture and daily rules

Produce a persistent, editable personal backlog and local availability preview.

- **Prerequisites** — TO-003.
- **Scope** — Store tasks and occurrences · Deliver interactive task management · Parse quick entry · Configure weekly preferences.
- **Exit condition** — A user can capture, edit, complete and archive work and see next allowed periods.
- **Test evidence** — Check duplicate save, invalid bounds and foreign ownership. Replay keyboard, cancel, expiry and archive scenarios. Parameterize quoting, duplicate keys and incomplete deadlines. Test DST, empty permissions and overlapping rules.
- **Risks** — Ambiguous local times and excessive onboarding steps.

### M3 · Manual calendar pilot

Deliver the first usable day with manual placement, reminders and completion.

- **Prerequisites** — TO-005, TO-008, TO-006, TO-002.
- **Scope** — Build calendar and revision storage · Place sessions manually · Record actual execution · Implement durable due work · Send session reminders.
- **Exit condition** — A placed session survives restart, sends an eligible alert and disappears from outstanding work on completion.
- **Test evidence** — Race two event writes and test adjacent boundaries. Test ownership, locked blocks and rollback. Replay progress and race two starts. Exercise two connections and stale lease tokens. Fake Telegram failures and restart after acceptance.
- **Risks** — Concurrent edits and uncertain external delivery.

### M4 · Seven-day scheduling

Generate a feasible seven-date proposal including split work and visible conflicts.

- **Prerequisites** — TO-008, TO-009, TO-010, TO-013.
- **Scope** — Build a deterministic planning snapshot · Rank and place whole tasks · Allocate sessions across days · Validate and repair placements · Preview and apply the week.
- **Exit condition** — An approved week preserves fixed time, conserves effort and updates reminders atomically.
- **Test evidence** — Use spring, autumn and overnight fixtures. Golden tests for blocked categories and hard versus soft lateness. Property-test bounds and minute conservation. Compare tiny cases with exhaustive fixtures and shuffle inputs. Race accepts, mutate before approval and inject a reminder failure.
- **Risks** — Fragmented capacity and heuristic quality.

### M5 · Adaptive assistance

Support day changes and proactive planning with explicit approval.

- **Prerequisites** — TO-018, TO-011, TO-012, TO-013, TO-008.
- **Scope** — Repair the smallest affected scope · Expose adaptive actions · Automate local reviews · Configure delivery modes.
- **Exit condition** — A delay produces a reviewable minimal change and evening planning never silently commits it.
- **Test evidence** — Compare before and after logical keys for each trigger. Run the overdue, no-reply and repeated-skip journeys. Advance a fake clock over midnight, DST and downtime. Test a disabled check-in and overnight deferral.
- **Risks** — Churn, unanswered prompts and duplicate digests.

### M6 · Personal MVP release

Operate the complete assistant on a recoverable low-cost deployment.

- **Prerequisites** — TO-020, TO-021, TO-022, TO-007, TO-004, TO-013.
- **Scope** — Exercise end-to-end invariants · Package and monitor · Rehearse backup and recovery · Release the personal pilot.
- **Exit condition** — Full journey, reliability, isolation and restore checks pass on a release candidate.
- **Test evidence** — Run the release suite with two owners and a restarted worker. Simulate unhealthy database, missed heartbeat and failed rollout. Verify counts, permissions and recovery duration. Smoke-test /today, completion and restart.
- **Risks** — Unmeasured host capacity, backup credentials and accidental real sends.

### M7 · Routines and personalization

Add recurring work and optional automation after pilot feedback.

- **Prerequisites** — TO-026.
- **Scope** — Materialize recurrence · Offer habits and autonomy controls.
- **Exit condition** — One occurrence per intended local date and user-controlled low-impact adjustments.
- **Test evidence** — Replay generation across DST and series edits. Exercise threshold boundaries, opt-out and undo.
- **Risks** — DST exceptions and user trust.

### M8 · Natural language

Convert language into validated drafts behind an optional provider adapter.

- **Prerequisites** — TO-026.
- **Scope** — Evaluate typed intent extraction · Confirm AI drafts.
- **Exit condition** — Ambiguous input prompts clarification and provider downtime leaves manual capture usable.
- **Test evidence** — Test multilingual input, malformed output and injection. Test timeout fallback, repeated confirmation and forged owner fields.
- **Risks** — Privacy, hallucinations and spend.

### M9 · Mini App

Offer a visual calendar backed by the same use cases.

- **Prerequisites** — TO-026.
- **Scope** — Expose scoped API · Build the week view.
- **Exit condition** — Authenticated edits appear in the bot with identical concurrency checks.
- **Test evidence** — Contract tests for tampering, replay and races. Run cross-client flows and mobile layout checks.
- **Risks** — Public ingress and authentication.

### M10 · Behavioral adaptation

Evaluate recommendations from voluntary execution history.

- **Prerequisites** — TO-026.
- **Scope** — Report personal trends · Evaluate adaptive suggestions.
- **Exit condition** — Users see evidence and can decline every estimate or rest adjustment.
- **Test evidence** — Check missing intervals, pauses and mixed zones. Use temporal holdout and check no automatic mutation.
- **Risks** — Sparse data and biased estimates.
