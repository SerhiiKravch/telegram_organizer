# Telegram experience

Documentation examples use English translations. The proposed default bot locale is Ukrainian. Use persistent navigation for Today, Tomorrow, Week, Add, Tasks, Replan and Settings. Use inline buttons for actions on one object. Keep date, local zone and remaining minutes visible.

## Entry and capture

| Command | Interaction |
|---|---|
| /start | Verify private identity → confirm IANA zone → choose weekday/weekend availability → reserve sleep and meals → select allowed categories and energy windows → review workload and notifications → save. Offer editable defaults. |
| /settings | Edit one section, preview affected dates, validate overlaps and show displaced work. |
| /add | Request title and estimate. Offer priority, category, earliest start, deadline kind, energy, preferred periods and splitting under More. Save to backlog or save and propose. |
| /tasks | Filter open, unplaced, partial, overdue and completed. Edit, archive with confirmation, record progress or complete. |
| /event | Select local date, start, end, title and kind. Show collisions. Confirm displaced flexible sessions. Edit or cancel an existing event. |
| /today, /tomorrow, /week | Show local agenda, fixed locks, free time, daily load and uncovered minutes. Select a session to move or lock. |
| /plan, /replan | Generate a seven-date preview or repair a changed plan. Compare before and after, then accept, decline or regenerate. |
| /cancel | Clear only the active conversation draft and return to the last saved view. |

Structured grammar for MVP:

```text
/add "Review SQL" 90m due=2026-12-18T14:00 kind=hard priority=high category=Study split=30-60
/add "Groceries" 45m
```

Use a quoted title and positive integer minutes. Parse optional key=value pairs independent of order. Require due and kind together. Reject unknown or duplicate keys, unknown categories and impossible bounds. Show the offending field and retain valid input. Resolve local times using the profile. Ask the user to select an offset for ambiguous times.

## Example day

> **Thursday 17 December · Europe/Warsaw**  
> 09:00–10:00 Review SQL · session 1 of 2  
> 10:00–10:10 Break  
> 10:30–11:30 Interview · fixed  
> 30 minutes still unplaced · View reasons

Before a session offer Start, +15 min, Move and Skip. During work offer Pause, Resume, Extend, Correct remaining and Done. After the planned end ask whether the session finished. Distinguish Finish session from Complete entire task. Confirm cancelling future sessions when completing early. If silent, retain unknown progress and include it in the recap.

> **Extension by 20 minutes**  
> SQL moves from 11:30 to 11:50. Interview unchanged. Groceries move to Friday.  
> **Accept** · **Keep current plan** · **Show week**

A rejected proposal preserves factual progress. An old button returns the newest view without repeating the action. Explain expired proposals and offer a fresh calculation. Keep callback data opaque and short. Check owner, object, version and operation key on every mutation. Acknowledge callbacks promptly.

## Notification and conversation policy

Default to a pre-task reminder and an end check-in. Offer summaries only, guided mode and per-kind controls. Morning shows the accepted day. Evening summarizes completed, unresolved and overdue work and offers a separate proposal. Respect quiet hours.

Persist multi-step drafts with expiry, resume or discard after restart, and provide Back and Cancel at each step. A draft cannot change a plan. For future recurrence offer Edit this occurrence, This and future, or Entire series with a scoped preview. Never alter completed history.
