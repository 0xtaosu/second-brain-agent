# Agent Skill Index

All project skills live in `.agents/skills/` (single source of truth) and are symlinked into `.claude/skills/` and `.codex/skills/`.

## Core Skills

| Intent | Skill | Mode | Default Target |
|---|---|---|---|
| Capture a quick thought or snippet | `sb-memos` | Capture | `Life/Daily/YYYY-MM-DD.md` → Memos |
| Organize today's notes & write review | `sb-daily-review` | Capture / Organize | Target `Life/Daily/YYYY-MM-DD.md` |
| Summarize a week & align next week | `sb-weekly-review` | **Human-in-the-Loop** | Target `Life/Weekly/YYYY-Www.md` |
| Capture tasks, triage Inbox, maintain GTD | `sb-gtd` | **Human-in-the-Loop** | `ToDo/*.md` & project `Next` |
| Plan today's executable task list | `sb-today-todo` | **Human-in-the-Loop** | `ToDo/Next.md` (`Today`) + Daily `To-Do` |
| Sync Area Kanban & project metadata | `sb-area-board` | Organize | `Area/Area Kanban.md` & Area frontmatter |
| Enrich Markdown frontmatter (tags/summary/dates) | `sb-metadata` | Organize | Target note frontmatter |

## Optional Addons

| Intent | Skill | Mode | Addon |
|---|---|---|---|
| Multi-perspective advisor council & diary comments | `sb-advisor-council` | Discussion / Post-Commit Hook | `hero-comments` |
| Bidirectional sync with macOS Reminders & Calendar | `sb-apple-pim-sync` | **Human-in-the-Loop** | `apple-pim-sync` |

## Human-in-the-Loop Contract

Decision skills (`sb-today-todo`, `sb-gtd`, `sb-weekly-review`, `sb-apple-pim-sync`) always run in two phases:
1. **Read-Only Analysis & Proposal**: inspect relevant notes, surface conflicts/gaps, and present concrete options.
2. **Confirmed Incremental Write**: apply only what the user approves, preserving existing edits and formatting.
