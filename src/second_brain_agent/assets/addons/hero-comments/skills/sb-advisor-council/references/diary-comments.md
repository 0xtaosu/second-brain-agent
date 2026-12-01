# Daily Reflection Comments Guide

Automated and manual reflection comments powered by `.agents/scripts/daily_hero_message.py`.

## How It Works

1. **Commit-scoped hook**: `.git/hooks/post-commit` passes `--commit HEAD`, so only Daily notes modified in that commit are inspected.
2. **Auto advisors**: listed in `.second-brain/advisors.json` under `auto_advisors` (or `SB_AUTO_ADVISORS`). Triggered once per Daily note after the `## 🌙 Review` section exceeds `review_min_bytes` (default `50`) and passes the debounce window (default `3` minutes).
3. **On-demand `@mention` advisors**: mention `@alias` (e.g., `@risk` or `@leverage`) anywhere in your Daily note, optionally followed by a concrete question.
4. **Mutual blindness**: the script strips your configured `section_heading` (and legacy `## 💬` sections) plus `%%...%%` Obsidian comments before sending the diary to the LLM.
5. **Atomic & idempotent writes**: each advisor writes at most one `### <Name>` subsection per Daily note using atomic temp-file replacement. Delete that subsection to regenerate it.

## Manual Commands

```bash
# Truly offline preview (ZERO network calls; prints target, endpoint, and payload size)
python3 .agents/scripts/daily_hero_message.py --vault . --advisor systems --dry-run

# Call LLM and print output without writing to the Daily file
python3 .agents/scripts/daily_hero_message.py --vault . --advisor risk --generate-only

# Run with hook rules (skip debounce)
SB_DEBOUNCE_MIN=0 python3 .agents/scripts/daily_hero_message.py --vault .

# Target a specific Daily note (supports flat Life/Daily/YYYY-MM-DD.md and nested Life/Daily/YYYY/YYYY-MM-DD.md)
python3 .agents/scripts/daily_hero_message.py --vault . --file Life/Daily/2026-01-15.md --advisor systems
```

## Environment Variables & Key Safety

| Variable | Purpose | Default |
|---|---|---|
| `SB_LLM_API_URL` | OpenAI-compatible HTTPS endpoint (HTTP allowed only for localhost) | `https://api.openai.com/v1/chat/completions` |
| `SB_LLM_KEY_NAME` | Explicit secret name (overrides all fallbacks) | `SB_LLM_API_KEY` |
| `SB_LLM_API_KEY` | Primary API key (host-matched fallback: `OPENAI_API_KEY` only for `api.openai.com`, `DEEPSEEK_API_KEY` only for `api.deepseek.com`) | — |
| `SB_LLM_MODEL` | Model name | `gpt-4o-mini` |
| `SB_LLM_MAX_TOKENS` | Completion token ceiling (prevents truncation) | `2048` |
| `SB_AUTO_ADVISORS` | Comma-separated auto advisor IDs (`none` disables auto mode) | from `advisors.json` |
| `SB_DEBOUNCE_MIN` | Skip files modified less than N minutes ago | `3` |
| `SB_MAX_AGE_HOURS` | Ignore Daily files older than N hours | `36` |
| `SB_LANGUAGE` | Output language (`zh` or `en`) | `zh` |
