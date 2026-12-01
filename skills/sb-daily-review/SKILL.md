---
name: sb-daily-review
description: Organize spoken notes, conversation context, and factual records into a Daily note's sections (Observations, To-Do, Build, Review) while preserving the user's personal voice and updating only sections with new information.
---

# Daily Review & Capture

Structure the user's actual daily experiences and reflections into `Life/Daily/YYYY-MM-DD.md`, preserving concrete details, sequence, and voice.

## Input & Target

- Use the date specified by the user, or local today by default. Search `Life/Daily/` (including year subdirectories) before creating a new file to prevent duplicates.
- When creating a new Daily note, follow `Template/Daily.md`; when updating an existing file, preserve its existing headings and never rebuild the entire file.
- Only read `ToDo/Next.md` or related Area notes when task verification is explicitly needed—do not scan the entire vault for a simple diary update.

## Section Boundaries

| Section | What belongs here |
|---|---|
| `Observations` | Objective external signals & user viewpoints (keep facts and opinions distinct; non-relevant life/tooling notes belong in `Build` or `Review`). |
| `To-Do` | **Strict opt-in**: only record tasks explicitly completed today or explicitly requested by the user to be added to today's list. Do not auto-schedule tasks or convert vague thoughts into commitments. Mark `✅ YYYY-MM-DD` only with clear confirmation or evidence. |
| `Trades` | Optional section (if present in the user's template): actual executed actions only; separate plans from executions and realized from unrealized results. |
| `Build` | Concise index of project progress; keep full narrative experiences in `Review`. |
| `Review` | Natural first-person paragraphs ordered by timeline or theme. Preserve concrete phrasing and details. Do not force subheadings, bullet lists, or consulting-style summaries unless asked. Never invent feelings or next-day plans the user did not state. |

## Safe Incremental Write

- Re-read the target file immediately before writing; merge incrementally and deduplicate.
- Preserve existing links, Dataview queries, Memos, advisor comments, and inline `@mention` triggers untouched.
- By default, update only the target Daily note. If the user also asks to log or triage tasks, hand off to `sb-gtd`.
- Report the updated file path and a brief summary of what was added.
