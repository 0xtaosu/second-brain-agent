---
name: sb-advisor-council
description: Run multi-perspective decision analysis using configured advisor personas (single-advisor consultation, independent multi-advisor council, or manual/automated Daily note reflection comments). Defaults to in-chat replies unless the user explicitly asks to write into a Daily note.
---

# Advisor Council & Daily Reflection Comments

Consult distinct mental-model advisors without blending away their disagreements.

## Mode Selection

- **In-chat consultation (default)**: decision analysis, multi-perspective council, single-advisor follow-up, or "analyze today's diary". Reply in chat; do not run the comment-insertion script.
- **Daily note comments**: only when the user explicitly asks to write advisor comments into a Daily note (or inspect automated hook status), read `references/diary-comments.md` and use `.agents/scripts/daily_hero_message.py`.

## Configuring Advisors

Advisors are defined in `.second-brain/advisors.json` (each with an `id`, `question`, `focus`, and optional `skill` pointing to `.agents/skills/<skill-name>/SKILL.md`).
Users can use the built-in generic lenses (Systems, Leverage, Risk) or plug in any custom or community open-source persona skills.

## Independent Multi-Advisor Council

1. Prepare a single neutral fact brief: the decision, concrete numbers, constraints, deadlines, known facts, and open gaps. Do not inject one advisor's framing into the brief.
2. When subagents are available, invoke each advisor independently with the same neutral brief and its own methodology—none sees another advisor's reply. Ask each for: conclusion, key reasoning, main risk/concern, and one concrete next step.
3. If subagents are unavailable, state clearly that independent parallel review is unavailable and offer a single-agent multi-lens analysis without pretending it came from independent runs.
4. Synthesize agreements, sharp disagreements, and trade-offs by domain relevance—never settle a decision by vote count.

## Integrity Rules

- Advisor outputs are analytical inferences, not verbatim quotes from real people.
- Value trade-offs belong to the user; explain assumptions and costs, and stop asking for confirmation once the user has chosen.
- Never write comments into a Daily note unless explicitly requested (or triggered by the user's installed Git hook).
