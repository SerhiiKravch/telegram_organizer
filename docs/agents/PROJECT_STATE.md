# Project state

2026-12-16 · M1 implementation complete through e7b7be8 on feature/m1-foundation.

- See [M1 evidence](summaries/milestones/M1.md). Private onboarding only. Hosted CI, native PostgreSQL 15 and live Telegram checks are outstanding.
- Next eligible issues are TO-005 (M2 task storage) and TO-012 (M3 durable jobs). Prioritize TO-005. Coordinate migration order if parallelized.
- Run `python3 docs/agents/context.py --ready` and check claims in the integration checkout. Verify the current branch and source against recorded revisions before relying on summaries.
- Keep the seven-date engine pure, preserve ownership and replay protection, and require approval for automatic changes. Production deployment is deferred.
