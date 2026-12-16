# Project state

Updated 2026-12-16 · Planning snapshot · No Git baseline yet

- M0 design approved. [M0.5 workflow](summaries/milestones/M0.5.md) documented and checked. M1 application work has not started.
- Next candidate **TO-001** after authorization. All 34 application issues are open. No active assignments or handoffs. Check the [registry setup](TASK_REGISTRY.example.md) before assigning work.
- No bot, dependencies, migrations, CI, Git worktrees or deployment yet. Python 3.12 is provisional for the application. The context reader uses the standard library.
- Preserve the modular monolith, deterministic seven-date planner, owner isolation, approval before automatic schedule changes and durable PostgreSQL reminders. Configuration defaults still need pilot validation.
- Start with `python3 docs/agents/context.py TO-001`. For coordination read [workflow](WORKFLOW.md). Recompute readiness after integration.

Coordinator replaces this snapshot after integration, a material blocker or a milestone change. Keep 300–500 tokens or fewer. Link evidence instead of appending a diary.
