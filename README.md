# Second Brain Agent

**English** | [简体中文](README.zh-CN.md)

**A local-first, human-in-the-loop Second Brain workflow, deterministic tooling, and automation kit for AI agent harnesses.**

> **Not another Obsidian template.**  
> Most "second brain" repos ask you to abandon your notes and clone a static folder full of fragile plugins. **Second Brain Agent** is an installable CLI + protocol + skill suite + deterministic Python tooling & Git hook kit that **attaches non-destructively to any existing Markdown or Obsidian vault** so your existing AI agent harness (Claude Code, Codex, Antigravity, Cursor, OpenClaw) operates as a disciplined personal chief-of-staff.

---

## Responsibility Boundary (Code vs. Host Agent)

| Layer | Enforced By | What It Guarantees |
|---|---|---|
| **Installation, Symlinks & Vault Safety** | Python CLI (`sb-agent`) | Non-destructive attach (never overwrites `ToDo/*.md` even under `--force`), strict in-vault path validation, managed `.gitignore` rules, atomic manifest writes. |
| **Deterministic Diffing & Post-Commit Reflection** | Standalone Python scripts | Zero-dependency parsing, per-vault locking, offline `--dry-run` previews, host-bound API key resolution, atomic file writes, degraded-read suppression on Apple PIM failures. |
| **Conversational Routing, Synthesis & Approval Loop** | Host Agent Harness following `AGENTS.md` & `SKILL.md` | Routes user intent to the right skill and follows the two-phase `Read & Propose → User Confirms → Write` contract. |

---

## Architecture

```mermaid
flowchart LR
    U["User + Host Agent Harness (Claude Code · Codex · Antigravity · OpenClaw)"]
    P["Protocol Layer (AGENTS.md · SKILL-INDEX.md · Human-in-the-Loop)"]
    S["Core Skills (.agents/skills/sb-*)"]
    A["Optional Addons (hero-comments · apple-pim-sync)"]
    T["Deterministic Python Tools (sb-agent · sync_inspect.py · daily_hero_message.py)"]
    V["Your Local Markdown / Obsidian Vault (File-as-Memory)"]

    U --> P --> S --> V
    U --> A --> T --> V
    V -. "git post-commit (--commit HEAD)" .-> T
```

See [docs/architecture.md](docs/architecture.md) and [docs/human-in-the-loop.md](docs/human-in-the-loop.md) for details.

---

## Quickstart (3 Commands)

Requires **Python 3.9+** (zero third-party runtime dependencies). Works from both wheel/sdist installs and editable installs.

```bash
# 1. Install the CLI
git clone https://github.com/0xtaosu/second-brain-agent.git
cd second-brain-agent
pip install .

# 2. Attach Second Brain Agent to an existing (or new) Markdown / Obsidian vault
#    Non-destructive: existing user notes, ToDo files, and AGENTS.md are preserved.
sb-agent init --vault /path/to/your/vault

# 3. Verify installation, symlinks, and vault .gitignore protection
sb-agent doctor --vault /path/to/your/vault
```

> Prefer not to run `pip install`? Run directly from the repo with stdlib Python:
> `PYTHONPATH=src python3 -m second_brain_agent.cli init --vault /path/to/your/vault`

---

## Support Matrix

| Dimension | Default Support | Notes |
|---|---|---|
| **Harness Symlinks** | `.claude/skills/`, `.codex/skills/` | Pass `--harnesses .claude,.codex,.cursor` to link any vault-relative harness directory; persisted in `.second-brain/config.json`. |
| **Existing `AGENTS.md`** | Preserved untouched | Review `.second-brain/SKILL-INDEX.md` and link it from your existing `AGENTS.md` if you already maintain one. |
| **Daily Note Layouts** | `Life/Daily/YYYY-MM-DD.md` & `Life/Daily/YYYY/YYYY-MM-DD.md` | Both flat and year-nested layouts are supported by core skills and both addons. |
| **OS Support** | macOS / Linux (full), Windows (core CLI; requires symlink privilege) | `apple-pim-sync` addon is macOS-only. |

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

```bash
sb-agent addon list
```

### 1. `hero-comments` — Commit-Scoped Multi-Perspective Reflection Engine
- Triggered asynchronously via `.git/hooks/post-commit` (`--commit HEAD`), inspecting only Daily notes modified in that commit.
- **Mutually blind advisors**: strips your configured `section_heading` (and legacy `## 💬` sections) plus `%%...%%` comments before calling the LLM.
- **Offline preview vs. live generation**: `--dry-run` performs a 100% offline preview (zero network calls); `--generate-only` calls the LLM without writing back.
- **Bring Your Own Advisors**: ships with 3 generic analytical lenses (Systems / Leverage / Risk) in `.second-brain/advisors.json`, and supports plugging in custom or community persona skills under `.agents/skills/`.

```bash
sb-agent addon enable hero-comments --vault /path/to/your/vault
sb-agent install-hook --vault /path/to/your/vault
```

Details: [hero-comments README](src/second_brain_agent/assets/addons/hero-comments/README.md)

### 2. `apple-pim-sync` — Zero-Pollution macOS Reminders & Calendar Sync
- **Superset vs. Subset**: Apple Reminders/Calendar holds life + study + work; your Markdown vault stays focused on work + study.
- **Read-Only Diff Planner with Degraded-Read Safety**: `sync_inspect.py` never writes; if any Apple query fails or truncates, affected push proposals are suppressed and exit code `3` is returned.
- **Privacy-minimized output**: non-configured Apple calendars appear as redacted busy time slots by default (`--include-all-calendars` to opt in), and external titles are sanitized before Markdown rendering.

```bash
sb-agent addon enable apple-pim-sync --vault /path/to/your/vault
```

Details: [apple-pim-sync README](src/second_brain_agent/assets/addons/apple-pim-sync/README.md)

---

## CLI Reference

| Command | Description |
|---|---|
| `sb-agent init --vault <path>` | Non-destructively attach protocol, core skills, minimal schemas, vault `.gitignore`, and harness symlinks |
| `sb-agent sync-skills --vault <path>` | Idempotently link `.agents/skills/*` into configured harness directories |
| `sb-agent addon list` | Show available optional addons |
| `sb-agent addon enable <name> --vault <path>` | Install an addon's skills, scripts, and example config into an initialized vault |
| `sb-agent install-hook --vault <path>` | Install/update the managed non-blocking `post-commit` hook via `git rev-parse --git-path hooks` |
| `sb-agent doctor --vault <path>` | Diagnose Python, manifest, vault `.gitignore`, skills, symlink targets, and addon health |

---

## Security & Privacy Model

- **Automatic target-vault `.gitignore`**: `sb-agent init` installs a managed block in `<vault>/.gitignore` ignoring `.second-brain/advisors.json`, `.second-brain/apple-pim-sync.json`, `.second-brain/*.local.json`, and `.second-brain/logs/`, and warns if any are already tracked.
- **Zero secrets in Git & host-bound API keys**: credentials resolve via `sb_secret_store.py` (env → `0600` `~/.config/second-brain-agent/secrets.env` verified on a single fd → optional macOS Keychain). Provider fallback keys are matched strictly to their own API host; external non-HTTPS endpoints are rejected.
- **Zero telemetry**: everything runs locally against your Markdown files and your chosen OpenAI-compatible API endpoint.

---

## License

[MIT](LICENSE)
