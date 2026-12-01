---
name: sb-weekly-review
description: Aggregate a target week's Daily notes, project updates, and records into a factual summary and draft, then finalize the Weekly note only after the user reflects and approves next week's priorities. Never rewrites the ToDo library directly.
---

# Weekly Review

Partner with the user to summarize the week's facts, distill genuine insights, and decide next week's focus.

## Human-in-the-Loop Contract (Mandatory)

- **Always run in two phases: Fact Summary + Draft → User Reflection & Sign-off → Write**.
- Never finalize or write the following without explicit user input/confirmation:
  1. **Next Week Plan**: which priorities to commit to, defer, or drop;
  2. **Key Insights & Personal Note**: confirm which reflections genuinely represent the user's own thinking (never fabricate motives or conclusions);
  3. **Information Gaps**: missing Daily notes or unclear project statuses.
- Exception: if the user has already dictated their full weekly conclusions and next-week plan in the current conversation and explicitly asks to write them down, write faithfully and note any remaining source gaps.

## Date & Sources

- Honor the user-specified week. "This week" means the current ISO week; an unspecified routine review defaults to the most recent completed Monday–Sunday range (state the exact date range).
- Name the file using the reviewed week's ISO identifier `YYYY-Www.md` under `Life/Weekly/` (respecting any year subdirectory).
- Read Daily notes from that week, the target Weekly note (if it exists), the previous Weekly note, and relevant active Area progress as needed. Explicitly report missing Daily notes.
- Daily `Review`, `Memos`, explicit tasks, and actual work logs are valid sources. AI advisor comments (`## 💬 ...`) are model perspectives and MUST NOT be treated as the user's lived facts or decisions.

## Writing & Boundaries

- Use `Template/Weekly.md` when creating a new Weekly note; keep existing structure when updating.
- Distinguish facts, user reflections, and next-week commitments. Leave empty sections uncluttered instead of padding them.
- **Do not rewrite `ToDo/*.md`** during a weekly review. If the user wants to translate next week's plan into actionable GTD tasks afterward, hand off to `sb-gtd`.
