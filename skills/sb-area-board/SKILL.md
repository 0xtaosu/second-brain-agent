---
name: sb-area-board
description: Synchronize the Area Kanban board and project metadata against actual folders under Area/ and Area/Archive/, handling additions, moves, and archives while preserving note bodies and existing Kanban layout.
---

# Area Project Board Sync

Keep `Area/Area Kanban.md` (or existing Area Kanban file in `Area/`) aligned with the real project directories under `Area/` and `Area/Archive/`.

## Audit

- Enumerate project folders in `Area/` and `Area/Archive/` and compare them against existing Kanban cards. Identify each folder's actual entry note rather than forcing renames.
- Preserve existing entry filenames. Only create a minimal entry note from `Template/Area.md` when a project folder genuinely has no entry file and needs a Kanban card.
- Preserve the four-lane order (e.g., `Not Started` / `In Progress` / `Long-Term` / `Archived`, or existing localized lane names in the user's board). Folders under `Area/Archive/` map to Archived; active deliverables map to In Progress; ongoing responsibilities map to Long-Term.
- Respect existing manual lane placements when there is no new status change—do not blindly overwrite user-curated lanes.
- Flag ambiguous projects for user review rather than blocking the rest of the sync.

## Update

- Point every card link to its actual entry note. When a project is renamed or moved, update its link; verify before removing any card whose target appears missing.
- Ensure required project frontmatter fields (`status`, `type`, `tags`, `created`, `updated`) are present without overwriting existing non-empty values unless status genuinely changed.
- Infer missing `created` dates from file/git history when possible instead of stamping today's date as the creation date. Update `updated` only when the file is actually modified.
- Preserve existing note bodies, card notes, Kanban frontmatter, and `%% kanban:settings %%` blocks untouched.
- Verify no duplicate cards or broken links remain, then summarize additions, moves, and items needing confirmation.
