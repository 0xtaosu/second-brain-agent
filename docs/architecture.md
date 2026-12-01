# Architecture

**English** | [简体中文](architecture.zh-CN.md)

Second Brain Agent is structured into four decoupled layers so it integrates cleanly with your existing Markdown vault and AI agent harness without becoming a monolithic Obsidian template.

## 1. Memory Layer (Your Local Vault)

- Plain Markdown files remain the canonical database.
- `sb-agent init` attaches non-destructively (never overwrites existing `ToDo/*.md` or `AGENTS.md`).
- Minimal schemas bundled in `src/second_brain_agent/assets/schemas/` are installed into `Template/` only if missing.

## 2. Protocol Layer (`assets/protocol/`)

- `AGENTS.md`: workspace operating contract read by the host Agent harness.
- `WORKSPACE-SPEC.md`: directory boundaries, task data flow (`Inbox → Next → Today → Daily`), and wikilink hygiene.
- `SKILL-INDEX.md`: intent-to-skill routing table plus the Human-in-the-Loop approval boundary.

## 3. Capability Layer (`assets/skills/` + `assets/addons/*/skills/`)

- `.agents/skills/` is the **single source of truth**.
- Harness directories (`.claude/skills/`, `.codex/skills/`, or custom `--harnesses`) hold verified relative symlinks maintained by `sb-agent sync-skills`.

## 4. Deterministic Tooling & Automation Layer (`src/second_brain_agent/` + `assets/addons/*/scripts/`)

Tasks requiring determinism, concurrency control, path safety, or exact diffing are implemented in zero-dependency Python 3.9+ stdlib:
- `second_brain_agent.cli`: package-resource-backed installer (`importlib.resources`), strict in-vault boundary enforcement, vault `.gitignore` manager, `git rev-parse --git-path hooks` installer, and `doctor`.
- `second_brain_agent.sb_secret_store`: non-shadowing layered secret resolution (`env` → single-fd `0600` file → macOS Keychain).
- `daily_hero_message.py`: commit-scoped post-commit reflection engine with per-vault lock, host-bound API key resolution, custom-heading mutual blindness, output sanitization, offline `--dry-run`, and atomic temp-file replacement.
- `sync_inspect.py`: read-only bidirectional diff planner with degraded-read suppression (exit code `3`), date-safe deduplication, privacy-minimized calendar output, and strict Markdown/date/time validation.
