# Scheduling engine

Pure function over an immutable snapshot. The same ordered inputs, clock, policy version and search budget must yield the same plan and reason codes. The engine cannot commit changes.

## Strategy

| Approach | Effort and runtime | Quality and flexibility | Explanation, maintenance and tests |
|---|---|---| 
| Rules alone | Low, linear checks | Strong feasibility checks, weak trade-offs | Direct predicates, simple unit tests |
| Greedy | Low, scans candidate slots | Fast local choices may strand tasks | Stable ordering, fixture tests |
| Weighted scoring | Moderate, per candidate | Balances preferences, sensitive to weights | Log component scores, test monotonicity |
| Constraint programming | High, search can grow rapidly | Models interactions across dates | Requires model validation and infeasibility analysis |
| OR-Tools CP-SAT | High, bounded solver search | Integer intervals, strong global objectives | Extra dependency, benchmark solver limits and reproducibility |
| Selected hybrid | Moderate, bounded repair | Balances feasibility and stability without optimality guarantee | Pure stages, invariant tests and repair traces |

Compare alternatives on identical fixtures using hard violations, placed hard-deadline minutes, soft lateness, moves and latency. Investigate CP-SAT if bounded repair repeatedly misses known feasible schedules.

## Contract and time

Input includes owner version, injected now, IANA zone, seven local dates starting today, weekly availability and permissions, reservations, energy, category rules, workload settings, events, current blocks, execution outcomes, open occurrences, trigger and policy. Output includes proposed blocks, kept logical keys, change list, score breakdown, unplaced minutes by occurrence, conflicts and base version.

- Construct each local midnight independently. A seven-date horizon can cross a DST transition. Compare [start,end) instants in UTC and count elapsed minutes. Use [zoneinfo](https://docs.python.org/3/library/zoneinfo.html) and UTC round trips to detect gaps and folds.
- Ask about ambiguous manual input and reject nonexistent local times with alternatives. For recurring settings advance a gap boundary to the first valid minute. Use the earlier instant for repeated starts and later for ends. Drop empty windows. Run a daily job once per local date.
- Rebuild future local windows after a zone change. Keep fixed instants and show converted times. Clip the first day at now. A date-only deadline means the next local midnight, exclusive for starts. Ending exactly at the boundary is valid.
- Normalize availability, subtract sleep, reserved time, events and protected occupancy. Track remaining capacity per day as min(daily limit, floor(discretionary minutes × (1 − reserve fraction))) less committed task minutes, clamped to zero. Compute discretionary time over the full local day before task placement. Count elapsed work and outstanding commitments once. Breaks consume space but do not earn task credit.

## Ordering and placement

Hard filters enforce eligibility, allowed categories, earliest start, remaining work, non-overlap, breaks, daily caps, session bounds, strict deadlines and immutable events. Protect running, locked and completed work. Preserve the next 30 minutes unless directly invalidated or explicitly released. Never move a lock to repair a conflict.

Rank first by threatened hard deadlines, then least slack (eligible minutes before the cutoff minus required minutes), priority descending (urgent 4 to low 1), earliest deadline, creation time and stable ID. For work due beyond the horizon report remaining future work without claiming its deadline is impossible. Expired hard tasks require a new deadline. Soft lateness remains visible.

Weekly placement ranks feasible dates using actual contiguous daily slots and remaining load. Daily placement enumerates starts on a five-minute grid plus exact interval edges, previous starts and latest feasible starts. Durations remain exact. Include preceding and following mandatory gaps between task sessions, allowing existing free rest to satisfy a gap once. Never count a busy meeting as a break.

Normalize each benefit to [0,1]. Initial score = 25 energy match + 20 preferred-window overlap fraction + 20 stability + 15 deadline margin + 10 remaining capacity fraction + 5 same-category adjacency + 5 low fragmentation. Energy uses 1 for a match, 0.5 one level away and 0 otherwise. Stability uses 1 unchanged, 0.5 same date and 0 moved date. Margin falls linearly from 1 at one day early to 0 at one day late. Fragmentation uses session length divided by allowed maximum, capped at 1. Missing signals receive 0.5. Break ties by fewer moved blocks, earlier UTC start, longer session and stable ID. Weights and limits are pilot hypotheses.

## Splitting and progress

For R remaining minutes and bounds m through M, an exact partition exists ignoring availability when ceil(R/M) ≤ floor(R/m). For each proposed length L check that R−L is zero or still admits a partition. Enumerate legal integer lengths, preferring fewer sessions. Example: 130 minutes with bounds 60–120 can use 70 + 60. Reject 120 + 10. A non-splittable task needs one continuous slot. If a progress edit leaves less than m, ask for a bounds change or explicit manual resolution.

Keep feasible partial sessions and expose the remainder. For each open occurrence, outstanding scheduled minutes plus unplaced minutes equals remaining work, including any unfinished running allocation exactly once. Exclude protected allocations before solving. Active elapsed time is evidence, not proof of completion. Credit confirmed progress once, request a new estimate if exhausted but unfinished, and remove redundant future sessions on completion.

## Initial generation

```text
generate(snapshot, scope):
    timeline = normalize_and_protect(snapshot, scope)
    for occurrence in rank(open_work_minus_protected_allocations):
        while occurrence has allocatable minutes:
            dates = rank_dates_with_contiguous_space(timeline, occurrence)
            candidates = legal_sessions(dates, occurrence, timeline)
            if candidates empty:
                try bounded relocation of lower-ranked flexible blocks
                if no strict improvement: record remainder and break
                refresh candidates or stop if budget exhausted
            reserve best candidate and required gaps
            subtract newly allocated minutes
    validate full horizon, conservation, locks and workload
    return diff, candidate, reasons and uncovered minutes
```

Start with repair depth two and 200 attempted relocations per run. Use stable enumeration and visited states. Compare feasible alternatives lexicographically by hard-deadline coverage, priority-weighted minutes, lower soft lateness, fewer disruptions and score. Never publish an invalid result. Report SEARCH_LIMIT separately from proven constraint failures. A time watchdog may abort the entire run and preserve the current plan.

## Adaptive repair

```text
repair(snapshot, trigger):
    preserve recorded facts and all unaffected blocks
    if existing plan is valid and no requested change: return no change
    for scope in [adjacent blocks, rest of day, remaining horizon]:
        candidate = generate(snapshot with outside scope frozen, scope)
        validate against all seven dates
        if trigger resolved without new uncovered obligations:
            return smallest valid proposed difference
    return best feasible partial proposal with unresolved reasons
```

An early finish normally leaves free time. An extension first consumes spare time, then proposes local moves. A new urgent task, absence, cancelled or moved meeting, skipped session or explicit lighter/heavier load request reopens only affected work. Adjust load within hard limits. Silence creates a check-in outcome, never an inferred completion. Do not retry unchanged proposals on every timer tick.

Return actionable reasons such as NO_CONTIGUOUS_SLOT, CATEGORY_BLOCKED, DAILY_CAP, HARD_DEADLINE, SPLIT_BOUNDS, LOCKED_CONFLICT or SEARCH_LIMIT. Include affected minutes and a suggested user action. See [acceptance protocol](DATA_MODEL.md).
