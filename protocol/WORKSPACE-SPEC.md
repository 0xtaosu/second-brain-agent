# Workspace Specification

This specification defines the minimal directory contract that Second Brain Agent reads and writes against. You may keep any additional folders you already use; the agent only touches the paths below when invoked.

## Directory Responsibilities

```text
Life/
  Daily/       # YYYY-MM-DD.md — chronological daily facts, To-Do, Review, Memos
  Weekly/      # YYYY-Www.md   — weekly reflection and direction calibration
  Yearly/      # YYYY.md       — annual review and long-term direction
Area/          # Long-running projects/domains (one folder per Area) + Area Kanban
ToDo/          # GTD execution buffer (Inbox, Next, Waiting, Someday, Habits, Archive)
Studio/        # Publishable outputs only (articles, videos, podcasts, products)
Template/      # Minimal note schemas referenced when creating new notes
.agents/       # Agent skills (single source of truth) and helper scripts
.second-brain/ # Agent manifest, workspace protocol, and addon configs
```

## Task Data Flow

```text
Reality -> ToDo/Inbox.md -> sb-gtd -> ToDo/Next.md -> sb-today-todo -> Life/Daily/YYYY-MM-DD.md
```

- `ToDo/Next.md` is the single active execution source (`## Today`, `## ThisWeek`, `## 已排定（非今天）`).
- Weekly reviews (`sb-weekly-review`) never rewrite the task library directly.
- Keep main lists clean: one line per action, no HTML comment walls, archive completed items and closed `Today` blocks regularly into `ToDo/Archive.md`.

## Reference & Linking Convention

- Reference existing notes, decisions, or rules with descriptive wikilinks (`[[TargetNote#Section|Concrete Topic]]`) rather than opaque numbers.
- Verify target files and headings exist after writing; if a target does not exist yet, keep plain descriptive text instead of inventing broken links.
- Keep `.agents/skills/` as the single source of truth; `.claude/skills/` and `.codex/skills/` are relative symlinks maintained by `sb-agent sync-skills` or `./sync-skills.sh`.
