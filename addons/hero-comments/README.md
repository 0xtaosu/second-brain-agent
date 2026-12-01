# Addon: `hero-comments`

**English** | [简体中文](README.zh-CN.md)

Asynchronous, mutually-blind multi-perspective reflection comments triggered on `git commit`, plus an in-chat Advisor Council skill (`sb-advisor-council`).

## Enable

```bash
sb-agent addon enable hero-comments --vault /path/to/your/vault
sb-agent install-hook --vault /path/to/your/vault
```

## Configure

1. Edit `.second-brain/advisors.json` inside your vault to customize advisor lenses, `@mention` aliases, and auto-comment triggers.
2. Provide an OpenAI-compatible API key via environment variable (`SB_LLM_API_KEY` / `OPENAI_API_KEY` / `DEEPSEEK_API_KEY`) or a `chmod 600` file at `~/.config/second-brain-agent/secrets.env`:
   ```bash
   SB_LLM_API_KEY=sk-...
   ```
3. Optional: plug in your own custom advisor skills or community open-source persona skills by placing them under `.agents/skills/<skill-name>/` and setting `"skill": "<skill-name>"` in `.second-brain/advisors.json`. (Third-party persona skills are intentionally **not** bundled here to respect upstream licenses and let every user choose their own advisors.)

## Test Without Writing

```bash
python3 /path/to/your/vault/.agents/scripts/daily_hero_message.py \
  --vault /path/to/your/vault \
  --advisor systems \
  --dry-run
```
