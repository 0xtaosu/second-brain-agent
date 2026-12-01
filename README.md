# Second Brain Agent

**English** | [简体中文](README.zh-CN.md)

**A local-first, harness-agnostic, human-in-the-loop AI Agent for Markdown / Obsidian second brains.**

> **Not another Obsidian template.**  
> Most "second brain" repos ask you to abandon your notes and clone a bloated folder template full of fragile plugins. **Second Brain Agent** is an installable AI Agent runtime (CLI + operating protocol + composable skills + deterministic Python tools + event hooks) that **attaches non-destructively to any existing Markdown or Obsidian vault** and works across Claude Code, Codex, Antigravity, Cursor, and OpenClaw.

---

## Why This Agent Exists

When you connect a generic coding agent directly to your personal notes, three things usually go wrong:
1. **Silent overreach** — the AI invents reflections, silently reschedules priorities, or pollutes daily notes with machine IDs and HTML comments.
2. **Client lock-in** — prompts and scripts are duplicated across `.claude/`, `.codex/`, and random shell aliases.
3. **LLM doing deterministic work** — asking an LLM to manually diff calendars or manage file locks wastes tokens and introduces drift.

**Second Brain Agent** solves these with four architectural choices:
- **Human-in-the-Loop by Contract**: Decision workflows (`sb-today-todo`, `sb-gtd`, `sb-weekly-review`, `sb-apple-pim-sync`) enforce a strict `Read → Propose → User Confirms → Incremental Write` loop. Pure capture (`sb-memos`) stays one-step fast.
- **Single Source of Truth Across Harnesses**: All skills live in `.agents/skills/` and are symlinked into `.claude/skills/` and `.codex/skills/` via `sb-agent sync-skills`.
- **Deterministic Tools + LLM Reasoning**: Parsing, diffing, deduplication, file locking, and post-commit triggers are handled by zero-dependency Python 3.9+ stdlib scripts; the LLM focuses on judgment, synthesis, and language.
- **Local-First, Zero-Pollution Memory**: Plain Markdown files remain your memory layer. Sync hashes live in external metadata (e.g., Apple Reminders notes), never cluttering your Daily notes.

---

## Architecture

```mermaid
flowchart LR
    U["User / Agent Harness (Claude Code · Codex · Antigravity · OpenClaw)"]
    P["Protocol Layer (AGENTS.md · SKILL-INDEX.md · Human-in-the-Loop)"]
    S["Core Skills (.agents/skills/sb-*)"]
    A["Optional Addons (hero-comments · apple-pim-sync)"]
    T["Deterministic Tools (CLI · sync_inspect.py · daily_hero_message.py)"]
    V["Your Local Markdown / Obsidian Vault (File-as-Memory)"]

    U --> P --> S --> V
    U --> A --> T --> V
    V -. "git post-commit" .-> T
```

See [docs/architecture.md](docs/architecture.md) and [docs/human-in-the-loop.md](docs/human-in-the-loop.md) for design details.

---

## Quickstart (3 Commands)

Requires **Python 3.9+** (zero third-party runtime dependencies).

```bash
# 1. Install the CLI locally (editable mode)
git clone https://github.com/0xtaosu/second-brain-agent.git
cd second-brain-agent
pip install -e .

# 2. Attach the Agent to an existing (or new) Markdown / Obsidian vault
#    Non-destructive: never overwrites existing user notes or templates.
sb-agent init --vault /path/to/your/vault

# 3. Verify installation
sb-agent doctor --vault /path/to/your/vault
```

> Prefer not to run `pip install`? Run directly with stdlib Python:
> `PYTHONPATH=src python3 -m second_brain_agent.cli init --vault /path/to/your/vault`

---

## Core Agent Skills (Cross-Platform, Zero External Deps)

| Skill | Role | Execution Mode |
|---|---|---|
| `sb-memos` | Timestamped quick thought capture into Daily `Memos` | Direct incremental capture |
| `sb-daily-review` | Structure spoken notes & facts into Daily sections without losing personal voice | Incremental capture / organize |
| `sb-weekly-review` | Aggregate weekly facts, draft insights & next-week plan for user sign-off | **Human-in-the-Loop** |
| `sb-gtd` | Capture tasks, triage `Inbox`, maintain `Next`/`Waiting`/`Someday`/`Archive` | **Human-in-the-Loop** |
| `sb-today-todo` | Synthesize today's shortlist (with optional calendar conflict check) & sync Daily | **Human-in-the-Loop** |
| `sb-area-board` | Keep Area Kanban & project frontmatter aligned with real project directories | Organize |
| `sb-metadata` | Enrich YAML frontmatter (`tags`, `description`, dates) while preserving body & schema | Organize |

---

## Optional Pluggable Addons

List available addons:

```bash
sb-agent addon list
```

### 1. `hero-comments` — Post-Commit Multi-Perspective Reflection Engine
- Triggered asynchronously on `git commit` (works seamlessly with `obsidian-git` or standard Git).
- **Mutually blind advisors**: strips all existing comment sections before calling the LLM so advisors never echo one another.
- **Auto + On-Demand `@mention`**: configured auto-advisors comment once after your `Review` section passes a length & debounce threshold; summon other lenses anytime by writing `@risk` or `@leverage` inline in your Daily note.
- **Bring Your Own Advisors**: ships with 3 generic analytical lenses (Systems / Leverage / Risk) in `.second-brain/advisors.json`, and supports plugging in any custom or community open-source persona skill under `.agents/skills/`.

```bash
sb-agent addon enable hero-comments --vault /path/to/your/vault
sb-agent install-hook --vault /path/to/your/vault
```

Details: [addons/hero-comments/README.md](addons/hero-comments/README.md)

### 2. `apple-pim-sync` — Zero-Pollution macOS Reminders & Calendar Sync
- **Superset vs. Subset**: Apple Reminders/Calendar holds life + study + work; your Markdown vault stays focused on work + study.
- **Read-Only Diff Planner**: `sync_inspect.py` compares `ToDo/Next.md`, today's Daily `To-Do`, `ToDo/Inbox.md`, Apple Reminders, and Apple Calendar, outputting an explicit approval plan before any write occurs.
- **Fully Externalized Config**: list names, calendar routing, and domain keywords live in `.second-brain/apple-pim-sync.json`.

```bash
sb-agent addon enable apple-pim-sync --vault /path/to/your/vault
```

Details: [addons/apple-pim-sync/README.md](addons/apple-pim-sync/README.md)

---

## CLI Reference

| Command | Description |
|---|---|
| `sb-agent init --vault <path>` | Non-destructively attach protocol, core skills, minimal schemas, and harness symlinks |
| `sb-agent sync-skills --vault <path>` | Idempotently link `.agents/skills/*` into `.claude/skills/` and `.codex/skills/` |
| `sb-agent addon list` | Show available optional addons |
| `sb-agent addon enable <name> --vault <path>` | Install an addon's skills, scripts, and example config into a vault |
| `sb-agent install-hook --vault <path>` | Install/update the managed non-blocking `post-commit` hook for `hero-comments` |
| `sb-agent doctor --vault <path>` | Diagnose Python version, skills, symlinks, addon configs, and credentials |

---

## Security & Privacy Model

- **Zero secrets in Git**: API keys resolve from environment variables → `chmod 0600` `~/.config/second-brain-agent/secrets.env` → optional macOS Keychain. Secret values are never logged or passed via CLI arguments.
- **Zero telemetry**: Everything runs locally against your own Markdown files and your own OpenAI-compatible API endpoint.
- **Externalized personal config**: Advisor personas, Apple Reminders lists, Calendar mappings, and classification keywords live strictly in local `.second-brain/*.json` files (gitignored by default).

---

## License

[MIT](LICENSE)
