# Context map

From the project root run `python3 docs/agents/context.py TO-016` or `python3 docs/agents/context.py --ready`. The reader prints only a [backlog](../BACKLOG.md) excerpt and references. For manual lookup match the inclusive numeric range. Documents live in docs/ with .md extension. ADR numbers refer to the [register](../adr/README.md). Read specific headings first. Include relevant tests and changed interfaces.

| Issue range | First sections | ADRs |
|---|---|---|
| TO-001 | DEPLOYMENT local setup, ARCHITECTURE layout | 015 |
| TO-002 | DATA_MODEL users and ownership, DEPLOYMENT migrations | 003,004 |
| TO-003 | TELEGRAM_UX onboarding, SECURITY trust boundaries, DEPLOYMENT polling | 002,011,014 |
| TO-004 | DEPLOYMENT PR checks, TESTING_STRATEGY suites | 015 |
| TO-005 | DATA_MODEL tasks and transactions | 004,008,014 |
| TO-006–TO-007 | TELEGRAM_UX entry and capture, task command schema | 002,008 |
| TO-008 | PRODUCT_REQUIREMENTS defaults, DATA_MODEL windows, SCHEDULING_ENGINE time | 012 |
| TO-009–TO-011 | DATA_MODEL integrity and transactions, TELEGRAM_UX day | 008,010 |
| TO-012–TO-013 | BACKGROUND_PROCESSING delivery, DATA_MODEL due indexes | 009,012 |
| TO-014 | SCHEDULING_ENGINE contract and time, DATA_MODEL windows | 005,006,012 |
| TO-015 | SCHEDULING_ENGINE ordering and placement | 005,007 |
| TO-016 | SCHEDULING_ENGINE splitting and progress, TESTING_STRATEGY 130-minute fixture | 007,008 |
| TO-017 | SCHEDULING_ENGINE initial generation, TESTING_STRATEGY invariants | 005,007 |
| TO-018 | DATA_MODEL accept, ARCHITECTURE proposal lifecycle, BACKGROUND_PROCESSING reconciliation | 010 |
| TO-019–TO-020 | SCHEDULING_ENGINE adaptive repair, TELEGRAM_UX day | 006,010 |
| TO-021–TO-022 | BACKGROUND_PROCESSING daily jobs, TELEGRAM_UX policy | 009,012 |
| TO-023 | TESTING_STRATEGY release fixtures, SECURITY pilot checks | 014 |
| TO-024–TO-026 | DEPLOYMENT personal deployment, SECURITY pilot checks | 009,011,014 |
| TO-027–TO-028 | DATA_MODEL later recurrence, PRODUCT_REQUIREMENTS boundaries | 008,012 |
| TO-029–TO-030 | ARCHITECTURE future AI, SECURITY trust boundaries | 013 |
| TO-031–TO-032 | ARCHITECTURE future clients, SECURITY launch credentials | 001,014 |
| TO-033–TO-034 | DATA_MODEL executions, PRODUCT_REQUIREMENTS later analytics | 008,014 |

For reviews start with acceptance and the candidate diff. For transfer read the active handoff. For background context prefer the most recent relevant milestone summary. Read a full spec when changing its contract.
