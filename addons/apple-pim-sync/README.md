# Addon: `apple-pim-sync`

**English** | [简体中文](README.zh-CN.md)

Zero-pollution, authorization-first bidirectional sync between your Markdown Second Brain (`ToDo/Next.md`, `Life/Daily/YYYY-MM-DD.md`, `ToDo/Inbox.md`) and macOS Reminders / Calendar.

## Prerequisites

- macOS
- External `apple-pim` skill installed under `~/.agents/skills/apple-pim` (or pointed to via `APPLE_PIM_DIR`)

## Enable

```bash
sb-agent addon enable apple-pim-sync --vault /path/to/your/vault
```

## Configure

Edit `.second-brain/apple-pim-sync.json` inside your vault to match your own Apple Reminders lists, Calendar names, and work/study/life classification keywords.

## Run Read-Only Inspection

```bash
# Offline test (reads vault only)
python3 /path/to/your/vault/.agents/scripts/sync_inspect.py --vault /path/to/your/vault --skip-apple

# Full inspection against Apple Reminders & Calendar
python3 /path/to/your/vault/.agents/scripts/sync_inspect.py --vault /path/to/your/vault
```
