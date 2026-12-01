"""Unit & regression tests for the hero-comments reflection engine."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ADDON_DIR = REPO_ROOT / "src" / "second_brain_agent" / "assets" / "addons" / "hero-comments"
SCRIPT_PATH = ADDON_DIR / "scripts" / "daily_hero_message.py"

spec = importlib.util.spec_from_file_location("daily_hero_message", SCRIPT_PATH)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
sys.modules["daily_hero_message"] = mod
spec.loader.exec_module(mod)


class TestHeroComments(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = mod.load_advisor_config(REPO_ROOT, str(ADDON_DIR / "advisors.example.json"))
        self.advisors, self.order, self.mention_re = mod.build_advisor_index(self.cfg)

    def test_custom_section_heading_is_stripped_for_blind_read(self) -> None:
        sample = (
            "## 🌙 Review\n"
            "Today I shipped v0.1 of the agent.\n"
            "- Should I scale this now? @risk what breaks if I double traffic?\n\n"
            "## Feedback\n"
            "%% ignore @leverage inside obsidian comment %%\n"
            "### Systems\n"
            "Secret previous comment under custom heading.\n\n"
            "## 📕 Memos\n"
            "- 18:00 Done.\n"
        )
        blind = mod.strip_for_blind_read(sample, section_heading="## Feedback")
        self.assertNotIn("Secret previous comment", blind)
        self.assertNotIn("@leverage", blind)
        mentions = mod.find_mentions(blind, self.advisors, self.mention_re)
        self.assertIn("risk", mentions)
        self.assertNotIn("leverage", mentions)
        self.assertEqual(mod.advisors_done(sample, self.advisors, "## Feedback"), {"systems"})

    def test_output_sanitization_strips_html_and_images(self) -> None:
        raw = "# Extra Heading\n**Core point.**\n- Check ![beacon](https://evil.example/p.png) <script>x</script>\n—— Sig"
        cleaned = mod.clean_reply(raw)
        self.assertNotIn("![", cleaned)
        self.assertNotIn("<script>", cleaned)
        self.assertNotIn("Extra Heading", cleaned)
        self.assertIn("beacon", cleaned)

    def test_host_bound_api_key_isolation_and_https_enforcement(self) -> None:
        old = {k: os.environ.get(k) for k in ("SB_LLM_API_KEY", "SB_LLM_KEY_NAME", "OPENAI_API_KEY", "DEEPSEEK_API_KEY")}
        try:
            for k in old:
                os.environ.pop(k, None)
            os.environ["DEEPSEEK_API_KEY"] = "ds-only-key"

            # DeepSeek key MUST NOT be sent to OpenAI endpoint!
            val, _, _ = mod.resolve_api_key_for_endpoint("https://api.openai.com/v1/chat/completions")
            self.assertIsNone(val)

            # DeepSeek key IS resolved for DeepSeek endpoint
            val, src, _ = mod.resolve_api_key_for_endpoint("https://api.deepseek.com/chat/completions")
            self.assertEqual(val, "ds-only-key")
            self.assertEqual(src, "env:DEEPSEEK_API_KEY")

            # Reject external plain HTTP, allow localhost HTTP
            with self.assertRaises(ValueError):
                mod.validate_api_url("http://example.com/v1/chat/completions")
            self.assertEqual(mod.validate_api_url("http://127.0.0.1:11434/v1/chat/completions"), "http://127.0.0.1:11434/v1/chat/completions")
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_offline_dry_run_nested_daily_and_explicit_missing_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp)
            nested = vault / "Life" / "Daily" / "2026"
            nested.mkdir(parents=True)
            daily = nested / "2026-06-01.md"
            daily.write_text("## 🌙 Review\nA review paragraph long enough to exceed fifty bytes comfortably.\n", encoding="utf-8")

            # Missing explicit --config must fail cleanly (exit 2)
            self.assertEqual(mod.main(["--vault", str(vault), "--config", str(vault / "nope.json")]), 2)

            # Offline --dry-run succeeds with ZERO API keys set and discovers year-nested Daily
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = mod.main(["--vault", str(vault), "--advisor", "systems", "--dry-run"])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["mode"], "offline_dry_run")
            self.assertTrue(payload["file"].endswith("2026/2026-06-01.md"))

    def test_invalid_skill_path_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp)
            with self.assertRaises(ValueError):
                mod.load_methodology(vault, {"skill": "../../etc/passwd", "lens": "x"})


if __name__ == "__main__":
    unittest.main()
