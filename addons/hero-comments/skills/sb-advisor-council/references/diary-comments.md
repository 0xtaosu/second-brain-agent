# Daily Reflection Comments Guide

Automated and manual reflection comments powered by `.agents/scripts/daily_hero_message.py`.

## How It Works

1. **Auto advisors**: listed in `.second-brain/advisors.json` under `auto_advisors` (or `SB_AUTO_ADVISORS`). Triggered once per Daily note after the `## 🌙 Review` section exceeds `review_min_bytes` (default `50`) and passes the debounce window (default `3` minutes).
2. **On-demand `@mention` advisors**: mention `@alias` (e.g., `@risk` or `@leverage`) anywhere in your Daily note, optionally followed by a concrete question.
3. **Mutual blindness**: the script strips all `## 💬` comment sections and `%%...%%` Obsidian comments before sending the diary to the LLM, so advisors never echo each other.
4. **Idempotency**: each advisor writes at most one `### <Name>` subsection per Daily note. Delete that subsection to regenerate it.

## Manual Commands

```bash
# Run with hook rules (skip debounce)
SB_DEBOUNCE_MIN=0 python3 .agents/scripts/daily_hero_message.py --vault .

# Force specific advisor(s) immediately
python3 .agents/scripts/daily_hero_message.py --vault . --advisor risk
python3 .agents/scripts/daily_hero_message.py --vault . --advisor systems,leverage --dry-run

# Target a specific historical Daily note
python3 .agents/scripts/daily_hero_message.py --vault . --file Life/Daily/2026-01-15.md --advisor systems
```

## Environment Variables

| Variable | Purpose | Default |
|---|---|---|
| `SB_LLM_API_URL` | OpenAI-compatible chat completions endpoint | `https://api.openai.com/v1/chat/completions` |
| `SB_LLM_API_KEY` | API key (also falls back to `OPENAI_API_KEY` / `DEEPSEEK_API_KEY` / `secrets.env` / Keychain) | — |
| `SB_LLM_MODEL` | Model name | `gpt-4o-mini` |
| `SB_LLM_MAX_TOKENS` | Completion token ceiling (prevents truncation) | `2048` |
| `SB_AUTO_ADVISORS` | Comma-separated auto advisor IDs (`none` disables auto mode) | from `advisors.json` |
| `SB_DEBOUNCE_MIN` | Skip files modified less than N minutes ago | `3` |
| `SB_MAX_AGE_HOURS` | Ignore Daily files older than N hours | `36` |
| `SB_LANGUAGE` | Output language (`zh` or `en`) | `zh` |
