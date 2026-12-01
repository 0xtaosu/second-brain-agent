---
name: sb-today-todo
description: Synthesize today's task candidates from Next.md, recent Daily notes, and optional local calendar events, then write confirmed items into Next.Today and sync today's Daily note only after the user selects and approves them.
---

# Today To-Do Planner

Co-design a realistic, executable plan for today with the user, avoiding duplicates and over-commitment.

## Human-in-the-Loop Contract (Mandatory)

- **Propose first, write only what the user picks**: gather candidates, surface schedule conflicts (when a calendar integration is available), and suggest a concise shortlist. **Never silently commit or write today's schedule without user confirmation**, and never pre-schedule future dates unasked.
- Even when the user asks "what should I do today?", present grouped candidates with brief rationale and wait for selection before editing `ToDo/Next.md` or `Life/Daily/YYYY-MM-DD.md`.
- Exception: if the user explicitly names specific tasks and asks to add them directly to today's list, add them incrementally (still warning about duplicates or time conflicts).

## Candidate Sources

- Read `ToDo/Next.md` and the last 1–2 Daily notes; check `ToDo/Inbox.md`, `ToDo/Habits.md`, and relevant Area recurring tasks as needed.
- **Optional calendar conflict check**: if the `apple-pim-sync` addon (or another local calendar tool) is available, read today's events read-only to evaluate available focus time; skip silently if unavailable.
- Look at explicit commitments inside recent `Review` paragraphs, not only checkboxes, and filter out already-completed or cancelled items.
- Include `Habits` or recurring items only when due today; include `Waiting` items only when a follow-up action is needed today.

## Selection & Clean Write-back

- **Only write confirmed items**: keep unpicked candidates, deferral reasoning, and "TBD" discussions in conversation—never dump HTML comment walls or intermediate candidate notes into `ToDo/Next.md` or Daily.
- Update `ToDo/Next.md` (`## Today`) and today's Daily (`## 📅  To-Do`) incrementally after re-reading both files to preserve user edits and completed tasks. Archive closed previous-day `Today` blocks into `ToDo/Archive.md` so `## Today` holds only the active day.
- **Daily holds today's items only**: tasks scheduled for future dates stay in `ToDo/Next.md` (`ThisWeek` or `已排定（非今天）`) and do not enter today's Daily `To-Do`.
- **Keep Daily `To-Do` spotless**: plain `- [ ]` / `- [x] ... ✅ YYYY-MM-DD` lines only—one task per line, no sync IDs, no bold subheadings, no internal task codes.
- Do not reorganize `ThisWeek` unless requested. If Daily is missing, create it from `Template/Daily.md`.
- If the user wants confirmed items pushed to macOS Reminders/Calendar, hand off to `sb-apple-pim-sync`.
