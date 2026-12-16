# AI development workflow

These are operating instructions for a participating session. The [reader](context.py) is a local, read-only helper. There is no background agent launcher, automatic model switch or lock service.

## Assign

Before the first local claim, copy [the template](TASK_REGISTRY.example.md) to `docs/agents/TASK_REGISTRY.md` in the integration workspace. A missing file means zero local claims. The registry and handoffs stay local. Other clones and worktrees must confirm ownership with the coordinator.

1. A solo developer acts as [coordinator](roles/orchestrator.md). From the shared integration workspace run `python3 docs/agents/context.py --ready`. Verify milestone authorization and [local claim rules](TASK_REGISTRY.example.md) separately. Never infer permission from graph readiness.
2. Check dependency completion and milestone gate. Agree on public signatures, schema ownership, error cases and tests before parallel work. Reserve explicit paths including tests. Check ancestor directories, generated files and shared interfaces for conflict. Keep one coordinator for registry, backlog, state, roadmap, dependency locks and shared migration order.
3. Record owner, base, paths and phase before dispatch. Set the issue In progress. Send the issue ID, goal, acceptance, scope, exclusions, base and applicable checks. Share references instead of chat history. Each worker reads its own [role](roles/developer.md) and issue context.
4. With authorized parallel work use separate Git worktrees from the same verified base and branches such as feature/TO-007-parser. Example after Git setup: `git worktree add -b feature/TO-007-parser ../organizer-TO-007 <base-sha>`. Without Git, serialize writes and allow read-only review. Reassign conflicting changes to a single owner. No force cleanup or implicit publishing.

Example after TO-005: TO-006 may own telegram/handlers/tasks and its tests while TO-007 owns modules/tasks/parser.py and parser tests. Freeze the shared command schema first. Coordinate TO-008 category migrations centrally. These examples create no assignments.

## Work and transfer

- Load the relevant section using [context map](CONTEXT_MAP.md). Verify current interfaces and any dependency summary. Keep targeted test output. Expand to neighboring modules on cross-cutting failures.
- On interruption, a model change or insufficient remaining context, save [handoff](templates/handoff.md) under handoffs/TO-NNN.md. Report unfinished edits and exact next check. Coordinator pauses the claim, then transfers it after verifying the prior worker stopped. Successor checks base, diff and tests, then replaces obsolete instructions. Close the handoff with a pointer to the final summary.
- At a completed block the worker writes [task summary](templates/task-summary.md) under summaries/tasks/TO-NNN.md. Group tiny administrative changes in one milestone record. Keep outcomes, contracts, evidence and remaining risks. Never copy transcripts, private reasoning, large logs, credentials or user data.

## Review and integrate

1. Worker reports changed paths, base, candidate revision or fingerprints and tests. Check scope against the claim. An [independent reviewer](roles/reviewer.md) examines the actual diff and acceptance before reading the worker's interpretation. Use [review format](templates/review.md) in the PR or return it to the coordinator. A [tester](roles/tester.md) checks failure cases. Keep review read-only unless separately assigned.
2. Prioritize independent review for security, migrations, scheduling invariants, concurrency and delivery. A solo pass must be labeled self-review. Record unavailable checks and unresolved risk. Never claim independent approval without evidence. Return blocking findings to the owner, then verify the revised diff. Do not mark Done with unmet acceptance or required checks.
3. Integrate in dependency order, one change at a time, only within authorized Git scope. Reconcile conflicts with owners. Rerun affected checks against the combined tree, including migration-head and cross-module contracts. A PR should include issue ID, behavior, migration impact, evidence and recovery notes.
4. Coordinator records integrated source revision or fingerprints, updates [backlog](../BACKLOG.md), releases the claim, refreshes [state](PROJECT_STATE.md) and recomputes readiness. Retain the claim and mark Blocked with cause if work cannot proceed. Remove a worktree only after verifying integration, no unpreserved edits and authorization.
5. When the [roadmap](../ROADMAP.md) gate passes, condense task outcomes into [milestone summary](templates/milestone-summary.md) under summaries/milestones/MN.md. Link exceptions and evidence. Future sessions start there and retrieve individual records only as needed.

## Freshness and invalidation

Backlog and accepted specs establish intent. Current source, diffs and tests establish behavior. Summaries are navigation aids. Resolve discrepancies explicitly. Compare the recorded source revision with the active tree using `git diff <source-sha> -- <paths>` and check untracked files. Include dependencies, contracts, tests, relevant ADRs and policy changes. Before Git use SHA-256 fingerprints of affected source files, excluding the record itself. A missing baseline means unverified.

When inputs change, flag affected records stale, revisit dependent assumptions, rerun relevant tests, then replace or supersede the record and refresh state. A changed candidate invalidates prior review of affected paths. A stale record cannot establish completion.

## Model choice and context budget

Use the available model appropriate to risk and user instructions. Prefer lightweight processing for formatting or extracting evidence, standard reasoning for isolated CRUD and handlers, deeper analysis for planning, security, migration and race conditions. Use [architecture review](roles/architect.md) for cross-module decisions. Avoid extra agents for trivial work. Escalate when evidence conflicts or a failure spans interfaces.

| Item | Soft token ceiling |
|---|---:|
| Root instructions | 800 |
| Current state | 500 |
| One role | 400 |
| Issue summary | 350 |
| Handoff | 400 |
| Review | 300 |
| Milestone summary | 800 |

Aim for under 3,000 initial input tokens per routine issue before code and tools. These are targets, not measured savings. Avoid rereading unchanged material. Use actual usage reporting when available, count all workers and retain essential evidence even if it exceeds the budget.
