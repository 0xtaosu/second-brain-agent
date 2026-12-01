# Human-in-the-Loop Design

**English** | [简体中文](human-in-the-loop.zh-CN.md)

A personal Second Brain Agent fails the moment it starts thinking *for* you instead of *with* you.

## The Boundary: Capture vs. Decision

Second Brain Agent classifies every workflow into two modes:

| Mode | Examples | Execution |
|---|---|---|
| **Capture / Organize** | `sb-memos`, `sb-daily-review`, `sb-metadata`, `sb-area-board` | Re-read target file, deduplicate, apply incremental edit directly when the user explicitly requests it. |
| **Decision** | `sb-today-todo`, `sb-gtd`, `sb-weekly-review`, `sb-apple-pim-sync` | **Strict two-phase loop**: Read & Propose → User Confirms / Adjusts → Incremental Write. |

## Why This Matters

1. **Priorities are human commitments**: An AI cannot know your real energy level, implicit social commitments, or strategic trade-offs today. Proposing a shortlist takes 5 seconds to review and prevents silent schedule drift.
2. **Reflections must stay yours**: In `sb-weekly-review` and `sb-daily-review`, the agent organizes your stated facts and drafts candidate insights, but never fabricates emotions, motives, or unverified achievements.
3. **External side effects require explicit consent**: Pushing to Apple Reminders/Calendar or closing tasks alters systems outside Git version history—so `sync_inspect.py` is strictly read-only, and writes occur only after user approval.
4. **AI opinions are labeled and isolated**: Advisor comments (`hero-comments`) live inside a dedicated `## 💬` section and are explicitly excluded from being treated as lived facts during weekly reviews.
