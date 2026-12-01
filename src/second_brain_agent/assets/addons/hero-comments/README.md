# Addon: `hero-comments`

**English** | [简体中文](README.zh-CN.md)

Commit-scoped, mutually-blind multi-perspective reflection comments triggered asynchronously on `git commit`, plus an in-chat Advisor Council skill (`sb-advisor-council`).

## Enable

```bash
sb-agent addon enable hero-comments --vault /path/to/your/vault
sb-agent install-hook --vault /path/to/your/vault
```

## Configure

1. Edit `.second-brain/advisors.json` inside your vault to customize advisor lenses, `@mention` aliases, and auto-comment triggers.
2. Provide an OpenAI-compatible API key via environment variable (`SB_LLM_API_KEY`, or host-matched `OPENAI_API_KEY` for `api.openai.com` / `DEEPSEEK_API_KEY` for `api.deepseek.com`) or a `chmod 600` file at `~/.config/second-brain-agent/secrets.env`:
   ```bash
   SB_LLM_API_KEY=sk-...
   ```
   For custom providers, set `SB_LLM_API_URL` (HTTPS required for non-localhost hosts) and `SB_LLM_MODEL`.
3. Optional: plug in your own custom advisor skills or community open-source persona skills by placing them under `.agents/skills/<skill-name>/` and setting `"skill": "<skill-name>"` in `.second-brain/advisors.json`.

## Preview & Test

```bash
# Truly offline preview (ZERO network calls; verifies target file, endpoint, and payload size)
python3 /path/to/your/vault/.agents/scripts/daily_hero_message.py \
  --vault /path/to/your/vault \
  --advisor systems \
  --dry-run

# Live LLM call without modifying the Daily file
python3 /path/to/your/vault/.agents/scripts/daily_hero_message.py \
  --vault /path/to/your/vault \
  --advisor systems \
  --generate-only
```
