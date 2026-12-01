# Architecture

**English** | [简体中文](architecture.zh-CN.md)

Second Brain Agent is designed around four decoupled layers so it behaves like a durable **AI Agent** rather than a static note template.

## 1. Memory Layer (Your Local Vault)

- Plain Markdown files remain the canonical database.
- `sb-agent init` never requires you to abandon your existing vault or install heavy Obsidian plugins.
- Minimal schemas under `schemas/` exist only so the agent knows what headings to use when creating a brand-new Daily, Weekly, or Area file.

## 2. Protocol Layer (`protocol/`)

- `AGENTS.md`: system-level instructions read automatically by modern agent harnesses.
- `WORKSPACE-SPEC.md`: directory boundaries, task data flow (`Inbox → Next → Today → Daily`), and wikilink hygiene.
- `SKILL-INDEX.md`: intent-to-skill routing table plus the Human-in-the-Loop decision boundary.

## 3. Capability Layer (`skills/` + `addons/*/skills/`)

- `.agents/skills/` is the **single source of truth**.
- Harness-specific directories (`.claude/skills/`, `.codex/skills/`) hold relative symlinks maintained by `sb-agent sync-skills` or `scripts/sync-skills.sh`.
- Skills are intentionally concise and composable: each skill owns a narrow responsibility and hands off across boundaries instead of turning into a monolithic prompt.

## 4. Deterministic Runtime & Automation Layer (`src/` + `addons/*/scripts/`)

Tasks that require reliability, concurrency control, or exact diffing are implemented in zero-dependency Python 3.9+ stdlib:
- `second_brain_agent.cli`: non-destructive installer, addon manager, symlink syncer, Git hook manager, and `doctor`.
- `second_brain_agent.secrets`: layered secret resolution (`env` → strict `0600` file → macOS Keychain).
- `daily_hero_message.py`: non-blocking post-commit reflection engine with file locking, debounce, mutual blindness, truncation checks, and atomic re-read before write.
- `sync_inspect.py`: read-only bidirectional diff planner between Markdown tasks and macOS Reminders/Calendar with externalized config and zero-pollution sync tags.
