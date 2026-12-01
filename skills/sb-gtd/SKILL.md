---
name: sb-gtd
description: Maintain the GTD task library (Inbox, Next, Waiting, Someday, Habits, Archive), capture action items, triage Inbox, and synchronize completion states. Supports single-item capture and full reviews; requires user confirmation before committing prioritization, triage, rescheduling, or closure decisions.
---

# GTD Task Management

Place the user's explicit actions and commitments in the right list while preserving source context, owner, and true status.

## Human-in-the-Loop Contract (Mandatory)

- **Propose before writing for any decision**: whenever prioritization, triage, rescheduling, or task closure is involved, first inspect read-only and present a concrete proposal. Wait for user confirmation before writing:
  1. Selecting or pruning `ThisWeek` priorities when overloaded or rolling into a new week;
  2. Triaging ambiguous `Inbox` items (unclear timing, owner, or destination);
  3. Disposing of overdue or unclosed items (mark done / reschedule / move back to `ThisWeek` or `Someday` / cancel);
  4. Moving tasks across lists or changing committed dates.
- **Full review workflow**: `Read-Only Audit & Proposal → User Confirmation (Approve / Adjust / Defer) → Incremental Write`.
- **Single-item pure capture**: if the user explicitly specifies both the task and destination (e.g., "add X to Inbox", "mark Y done"), deduplicate and write directly, then report the exact location.

## Scope

- **Single-item update**: read only the relevant context, target list, and referenced Area note.
- **Full review**: read `ToDo/{Inbox,Next,Waiting,Someday,Habits}.md`, recent Daily notes (default last 7 days), recent Weekly notes, and active Area tasks.

## Triage Routing

| Situation | Destination |
|---|---|
| Committed for the user to do this week | `ToDo/Next.md` → `## ThisWeek` |
| Committed for today | `ToDo/Next.md` → `## Today` (sync Daily via `sb-today-todo`) |
| Waiting on another person or system | `ToDo/Waiting.md` (include owner/dependency) |
| Deferred possibility for later | `ToDo/Someday.md` |
| Recurring work review / periodic system check | `ToDo/Habits.md` |
| Project-internal action or recurring milestone | Corresponding `Area/<Project>` task section |
| Real intent, but timing/owner/scope unclear | `ToDo/Inbox.md` (keep brief context) |

## List Hygiene Rules

- **One line per task, plain language**: `- [ ] Concise action — one-line context + [[Link]]`. Update status in place instead of appending multi-round audit trails on one line.
- **No HTML comment walls**: keep triage discussion in conversation, not embedded in `ToDo/Next.md` or `ToDo/Inbox.md`.
- **Separate active work from history**:
  - Move closed `Today` blocks and completed `[x]` tasks from previous weeks into `ToDo/Archive.md` during regular reviews.
  - Keep main lists focused on active work and items awaiting closure.
- **Reference cleanly**: link project tasks with descriptive wikilinks (`[[Project#Section|Task Name]]`), never bare opaque numbers. Verify links exist.
- **Respect real capacity**: warn when `ThisWeek` is overloaded and propose trade-offs rather than mechanically truncating at an arbitrary count.
- **Keep `Inbox` honest**: allow unclarified items to stay in `Inbox`; never force-classify just to hit Inbox Zero, and never silently drop overdue items without confirmation.
- **Stay in lane**: only update task files and task metadata—do not rewrite project strategy, Daily narratives, or Weekly reflections.

## Write-back

Re-read affected sections right before editing to preserve concurrent changes. Verify no task was lost or duplicated, then summarize additions, moves, completions, and remaining open items.
