---
name: sb-memos
description: Append a quick thought, snippet, or user-specified short record to the Memos section of a Daily note while preserving original meaning, timestamp, and existing tags. Use for quick captures without rewriting the whole Daily note.
---

# Quick Memo Capture

- Resolve the local date and time; if the user specifies an archive date or event time, honor it and distinguish event time from capture time.
- Locate the matching `Life/Daily/YYYY-MM-DD.md` file (including any year subdirectory); if absent, create it from `Template/Daily.md`.
- Append the new entry at the end of the `## 📕 Memos` section using the format: `- HH:MM #Tag content`. Check for duplicates before writing.
- Reuse existing tags when there is an obvious match, or use tags specified by the user; omit tags rather than forcing unnatural categories.
- Keep light edits only—preserve the user's original meaning and voice. Keep one complete thought in a single bullet; use blank lines + two-space indentation for multi-paragraph memos instead of splitting timestamps.
- Do not modify previous Memos or other sections unless explicitly corrected by the user.
- Report the target file path and section written. For full daily reflection use `sb-daily-review`; for explicit tasks use `sb-gtd`.
