"""Unit tests for the apple-pim-sync read-only diff inspector."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "addons" / "apple-pim-sync" / "scripts" / "sync_inspect.py"

spec = importlib.util.spec_from_file_location("sync_inspect", SCRIPT_PATH)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
sys.modules["sync_inspect"] = mod
spec.loader.exec_module(mod)


class TestApplePimSync(unittest.TestCase):
    def test_offline_report_and_domain_classification(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp)
            (vault / "ToDo").mkdir()
            (vault / "Life" / "Daily").mkdir(parents=True)

            (vault / "ToDo" / "Next.md").write_text(
                "# Next\n\n"
                "## Today\n"
                "### 2026-06-01\n"
                "- [ ] Review project roadmap 14:00–15:00\n"
                "- [ ] Go to gym workout\n\n"
                "## Scheduled\n"
                "- [ ] 📅 2026-06-03 10:00: Study research paper\n"
                "- [ ] 📅 2026-05-20: Overdue client proposal\n",
                encoding="utf-8",
            )
            (vault / "Life" / "Daily" / "2026-06-01.md").write_text(
                "## 📅  To-Do\n"
                "- [ ] Review project roadmap 14:00–15:00\n"
                "- [ ] Deploy agent release\n",
                encoding="utf-8",
            )
            (vault / "ToDo" / "Inbox.md").write_text("# Inbox\n", encoding="utf-8")

            cfg = mod.load_config(vault, str(REPO_ROOT / "addons" / "apple-pim-sync" / "config.example.json"))
            report = mod.build_report(vault, cfg, date(2026, 6, 1), 7, skip_apple=True)

            # Life/habit item is separated out; duplicate title across Next & Daily is deduped
            push_titles = [i["title"] for i in report["diff"]["to_push_reminders"]]
            self.assertIn("Review project roadmap 14:00–15:00", push_titles)
            self.assertIn("Deploy agent release", push_titles)
            self.assertIn("Study research paper", push_titles)
            self.assertEqual(len(push_titles), 3)
            self.assertEqual(len(report["diff"]["obsidian_life_skipped"]), 1)
            self.assertEqual(len(report["obsidian"]["scheduled_overdue"]), 1)

            # Calendar routing uses externalized config names
            cal_map = {i["title"]: i["suggested_calendar"] for i in report["diff"]["to_push_calendar"]}
            self.assertEqual(cal_map["Review project roadmap 14:00–15:00"], "Work")
            self.assertEqual(cal_map["Study research paper"], "Study")


if __name__ == "__main__":
    unittest.main()
