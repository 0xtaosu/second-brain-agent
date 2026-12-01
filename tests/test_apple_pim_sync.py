"""Unit & regression tests for the apple-pim-sync read-only diff inspector."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
ADDON_DIR = REPO_ROOT / "src" / "second_brain_agent" / "assets" / "addons" / "apple-pim-sync"
SCHEMA_DAILY = REPO_ROOT / "src" / "second_brain_agent" / "assets" / "schemas" / "Daily.md"
SCRIPT_PATH = ADDON_DIR / "scripts" / "sync_inspect.py"

spec = importlib.util.spec_from_file_location("sync_inspect", SCRIPT_PATH)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
sys.modules["sync_inspect"] = mod
spec.loader.exec_module(mod)


class TestApplePimSync(unittest.TestCase):
    def test_parser_edge_cases_closed_block_empty_checkbox_invalid_date_time(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp)
            (vault / "ToDo").mkdir()
            (vault / "Life" / "Daily" / "2026").mkdir(parents=True)

            # Use repo's actual Daily.md schema (has empty `- [ ] `) in a year-nested folder
            daily_content = SCHEMA_DAILY.read_text(encoding="utf-8") + "\n"
            (vault / "Life" / "Daily" / "2026" / "2026-06-01.md").write_text(daily_content, encoding="utf-8")

            (vault / "ToDo" / "Next.md").write_text(
                "# Next\n\n"
                "## Today\n"
                "### 2026-05-31 closed\n"
                "- [ ] Old closed task that must be skipped\n"
                "### 2026-06-01\n"
                "- [ ] Review project roadmap 14:00–15:00\n"
                "- [ ] Bad time task 29:80–30:99\n"
                "- [ ] \n"
                "```markdown\n"
                "- [ ] Task inside code fence must be ignored\n"
                "```\n\n"
                "## Scheduled\n"
                "- [ ] 📅 2026-06-03 10:00: Review project roadmap\n"
                "- [ ] 📅 2026-02-30: Impossible date task\n"
                "- [ ] 📅 2026-06-25: Far future outside 7d calendar window\n",
                encoding="utf-8",
            )
            (vault / "ToDo" / "Inbox.md").write_text("# Inbox\n", encoding="utf-8")

            cfg = mod.load_config(vault, str(ADDON_DIR / "config.example.json"))
            report = mod.build_report(vault, cfg, date(2026, 6, 1), 7, skip_apple=True)

            push_titles = [i["title"] for i in report["diff"]["to_push_reminders"]]
            # Closed task, empty checkbox, and code-fenced task are all excluded
            self.assertNotIn("Old closed task that must be skipped", push_titles)
            self.assertNotIn("", push_titles)
            self.assertNotIn("Task inside code fence must be ignored", push_titles)

            # Same-titled tasks on DIFFERENT dates (06-01 vs 06-03) are NOT collapsed!
            self.assertEqual(len(push_titles), 4)

            # Invalid time 29:80–30:99 is rejected (start_time=None)
            bad_time_item = next(i for i in report["diff"]["to_push_reminders"] if "Bad time task" in i["title"])
            self.assertIsNone(bad_time_item["start_time"])

            # Invalid date 2026-02-30 routed to scheduled_invalid instead of crashing
            self.assertEqual(len(report["obsidian"]["scheduled_invalid"]), 1)

            # Out-of-window future task (2026-06-25) is NOT proposed for 7-day calendar window
            cal_titles = [i["title"] for i in report["diff"]["to_push_calendar"]]
            self.assertNotIn("Far future outside 7d calendar window", cal_titles)
            self.assertIn("Review project roadmap", cal_titles)

    def test_degraded_apple_read_suppresses_push_and_redacts_private_calendars(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp)
            (vault / "ToDo").mkdir()
            (vault / "Life" / "Daily").mkdir(parents=True)
            (vault / "ToDo" / "Next.md").write_text(
                "# Next\n\n## Today\n### 2026-06-01\n- [ ] Ship code release\n",
                encoding="utf-8",
            )
            cfg = mod.load_config(vault, str(ADDON_DIR / "config.example.json"))

            def fake_run_pim(_pim_dir, script, args, *, limit):
                if script == "reminders.sh" and args[0] == "list" and "Tasks" in args:
                    return {"ok": False, "status": "error", "exit_code": 4, "error": {"code": "PERMISSION_DENIED"}}
                if script == "calendar.sh":
                    return {
                        "ok": True,
                        "status": "ok",
                        "data": [
                            {"calendar": "Work", "start": "2026-06-01T10:00", "end": "2026-06-01T11:00", "title": "Standup\n[inject]"},
                            {"calendar": "MedicalPrivate", "start": "2026-06-01T15:00", "end": "2026-06-01T16:00", "title": "Secret Appt"},
                        ],
                    }
                return {"ok": True, "status": "ok", "data": []}

            with mock.patch.object(mod, "find_apple_pim_dir", return_value=Path("/fake/pim")), \
                 mock.patch.object(mod, "run_pim", side_effect=fake_run_pim):
                report = mod.build_report(vault, cfg, date(2026, 6, 1), 7, skip_apple=False)

            # Degraded read MUST suppress reminder push proposals
            self.assertTrue(report["degraded"])
            self.assertEqual(report["diff"]["to_push_reminders"], [])

            # Private calendar title is redacted by default; Work title is sanitized
            cals = report["apple"]["calendar_events"]
            self.assertEqual(cals[0]["title"], "Standup (inject)")
            self.assertEqual(cals[1]["title"], "(busy)")
            self.assertTrue(cals[1]["redacted"])

    def test_missing_explicit_config_fails_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(mod.main(["--vault", tmp, "--config", str(Path(tmp) / "missing.json")]), 2)


if __name__ == "__main__":
    unittest.main()
