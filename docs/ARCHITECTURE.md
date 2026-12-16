# Architecture

One deployable Python application and PostgreSQL. One aiogram 3 long-polling receiver and supervised async job loops start from the same composition root. The [decision register](adr/README.md) records trade-offs.

```mermaid
flowchart TD
    T["Telegram"] --> H["Handlers and FSM"]
    H --> A["Application services"]
    W["Job loops"] --> A
    F["Future API and AI adapters"] -.-> A
    A --> D["Task and calendar rules"]
    A --> E["Pure scheduling engine"]
    A --> R["Repositories"]
    R --> P[("PostgreSQL")]
    W --> N["Notification sender"]
    N --> T
```

## Boundaries and intended layout

| Path under src/organizer | Responsibility |
|---|---|
| main.py, bootstrap.py, core/ | Configuration, logging, factories, shutdown, injected clock |
| telegram/ | handlers, keyboards, middlewares, states and presenters. Translate updates to typed commands. |
| modules/users, modules/preferences | Identity, settings, category permissions, recurring local windows |
| modules/tasks | Definitions, categories, occurrences, execution intervals and progress |
| modules/calendar | Fixed events, absences, locks and manual moves |
| modules/scheduling | Snapshot assembly, proposals, revision acceptance and conflict explanations |
| modules/scheduling/engine | Pure availability, ranking, splitting, placement, repair and validation functions |
| modules/notifications | Reminder intent, local schedules, retry and expiry policy |
| infrastructure/database, infrastructure/messaging | SQLAlchemy session factory, persistence and Telegram delivery adapter |
| workers/ | Poll due work, handle leases and invoke application operations |

Keep migrations/, tests/{unit,integration,scheduling,property,e2e}, docs/adr and .github/workflows at repository root. Add files when their use case ships. Within a module use service.py for use cases, domain.py for rules, schemas.py for boundary validation and models.py/repository.py for persistence where needed. Avoid a generic base repository.

Handlers and workers call services directly. Services own transaction boundaries and invoke pure domain functions. Infrastructure implements narrowly scoped operations. Domain imports no Telegram, ORM or HTTP types. One AsyncSession per concurrent operation. Use Pydantic for external payloads, immutable typed values for planning. No distributed event bus.

## Proposal lifecycle

```mermaid
sequenceDiagram
    participant U as User
    participant A as Service
    participant D as PostgreSQL
    participant E as Engine
    U->>A: Request change
    A->>D: Read consistent snapshot and version
    A->>E: Compute outside transaction
    E-->>A: Candidate, differences and reasons
    A->>D: Save proposal if version still matches
    A-->>U: Preview
    U->>A: Accept
    A->>D: Lock owner and verify version and time
    A->>D: Commit revision and reminder changes together
    A-->>U: Current plan or stale preview notice
```

See [transaction details](DATA_MODEL.md). Bound CPU search. If profiling shows event-loop stalls, move pure snapshot evaluation to a bounded process executor. Split delivery into a separate process only when queue lag or resource contention warrants independent scaling.

## Future clients and AI

FastAPI can expose the same commands and queries for a Mini App. Validate Telegram launch data server-side, enforce freshness and map the principal independently of the payload. Pass expected version and idempotency key for writes. Next.js, TypeScript and Tailwind are candidates once a calendar UI is justified.

Start with a direct provider SDK behind a small intent parser. Return a strict discriminated schema for create_task, add_event, propose_plan or clarify. Allowlisted tool calls produce drafts. Resolve relative dates using the confirmed zone. Ask about ambiguous times, missing duration and destructive edits. Validate ownership, enums, dates and limits again in application services. Show a preview for multi-write or significant changes and require confirmation. Never expose arbitrary SQL, credentials or arbitrary tool execution.

Treat titles, imported text and model output as untrusted data. Send only required fields with consent, cap tokens and per-user spend, enforce timeouts and provide structured input fallback. Keep a regression corpus for ambiguity and injection. Revisit LangChain for substantial provider/tool integration or LangGraph for resumable multi-step flows only when measured complexity warrants it. The model never stores authoritative state.
