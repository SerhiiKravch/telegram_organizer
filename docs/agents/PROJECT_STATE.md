# Project state

2026-12-17 · M2 task capture in progress.

- See [M1 evidence](summaries/milestones/M1.md). Hosted CI and native PostgreSQL 15 checks passed in [CI run 4](https://github.com/SerhiiKravch/telegram_organizer/actions/runs/49928243605). Live Telegram smoke testing remains outstanding.
- [TO-005](summaries/tasks/TO-005.md) completed at `8d53419` with 46 passing tests. [TO-006](summaries/tasks/TO-006.md) is implemented and independently reviewed in the local working tree, pending native PostgreSQL 15 CI. TO-007, TO-008 and TO-012 are independently eligible. Coordinate migration order if parallelized.
- Run `python3 docs/agents/context.py --ready` and check claims in the integration checkout. Verify the current branch and source against recorded revisions before relying on summaries.
- Keep the seven-date engine pure, preserve ownership and replay protection, and require approval for automatic changes. Production deployment is deferred.
