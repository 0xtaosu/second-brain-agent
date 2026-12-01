"""Unit tests for the hero-comments reflection engine."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "addons" / "hero-comments" / "scripts" / "daily_hero_message.py"

spec = importlib.util.spec_from_file_location("daily_hero_message", SCRIPT_PATH)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
sys.modules["daily_hero_message"] = mod
spec.loader.exec_module(mod)


class TestHeroComments(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = mod.load_advisor_config(REPO_ROOT, str(REPO_ROOT / "addons" / "hero-comments" / "advisors.example.json"))
        self.advisors, self.order, self.mention_re = mod.build_advisor_index(self.cfg)

    def test_mutual_blindness_and_mentions(self) -> None:
        sample = (
            "## 🌙 Review\n"
            "Today I shipped v0.1 of the agent.\n"
            "- Should I scale this now? @risk what breaks if I double traffic?\n\n"
            "## 💬 Comments\n"
            "%% ignore @leverage inside obsidian comment %%\n"
            "### Systems\n"
            "Secret previous comment.\n\n"
            "## 📕 Memos\n"
            "- 18:00 Done.\n"
        )
        blind = mod.strip_for_blind_read(sample)
        self.assertNotIn("Secret previous comment", blind)
        self.assertNotIn("@leverage", blind)
        mentions = mod.find_mentions(blind, self.advisors, self.mention_re)
        self.assertIn("risk", mentions)
        self.assertNotIn("leverage", mentions)

        done = mod.advisors_done(sample, self.advisors, self.cfg["section_heading"])
        self.assertEqual(done, {"systems"})

    def test_insert_comment_ordering_and_preservation(self) -> None:
        sample = (
            "## 🌙 Review\n"
            "Long enough review paragraph for testing comment insertion order.\n\n"
            "## 📕 Memos\n"
            "- 20:00 End of day\n"
        )
        block_risk = mod.render_block(self.advisors["risk"], "**Watch tail risk.**\n\n- Keep buffers.\n\n**Tomorrow**: Add timeout.")
        after_risk = mod.insert_comment(
            sample,
            "risk",
            block_risk,
            self.advisors,
            self.order,
            section_heading=self.cfg["section_heading"],
            review_heading=self.cfg["review_heading"],
        )
        block_sys = mod.render_block(self.advisors["systems"], "**Fix the loop.**\n\n- Add checklist.\n\n**Tomorrow**: Run doctor.")
        after_both = mod.insert_comment(
            after_risk,
            "systems",
            block_sys,
            self.advisors,
            self.order,
            section_heading=self.cfg["section_heading"],
            review_heading=self.cfg["review_heading"],
        )
        self.assertLess(after_both.index("### Systems"), after_both.index("### Risk"))
        self.assertLess(after_both.index("### Risk"), after_both.index("## 📕 Memos"))


if __name__ == "__main__":
    unittest.main()
