"""End-to-end tests for the Second Brain Agent CLI."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from second_brain_agent import cli  # noqa: E402


class TestCLI(unittest.TestCase):
    def test_init_non_destructive_and_addons_and_hook(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "my-vault"
            vault.mkdir()
            # Pre-existing user note must never be overwritten by `init`
            (vault / "ToDo").mkdir()
            custom_next = "# Custom Next\n\n- [ ] Keep my existing task\n"
            (vault / "ToDo" / "Next.md").write_text(custom_next, encoding="utf-8")

            rc = cli.main(["init", "--vault", str(vault)])
            self.assertEqual(rc, 0)
            self.assertEqual((vault / "ToDo" / "Next.md").read_text(encoding="utf-8"), custom_next)
            self.assertTrue((vault / "AGENTS.md").is_file())
            self.assertTrue((vault / ".agents" / "skills" / "sb-gtd" / "SKILL.md").is_file())
            self.assertTrue((vault / ".claude" / "skills" / "sb-gtd").is_symlink())
            self.assertTrue((vault / ".codex" / "skills" / "sb-gtd").is_symlink())

            # Enable both addons
            self.assertEqual(cli.main(["addon", "enable", "hero-comments", "--vault", str(vault)]), 0)
            self.assertEqual(cli.main(["addon", "enable", "apple-pim-sync", "--vault", str(vault)]), 0)
            self.assertTrue((vault / ".second-brain" / "advisors.json").is_file())
            self.assertTrue((vault / ".second-brain" / "apple-pim-sync.json").is_file())
            self.assertTrue((vault / ".agents" / "scripts" / "daily_hero_message.py").is_file())
            self.assertTrue((vault / ".agents" / "scripts" / "sync_inspect.py").is_file())
            self.assertTrue((vault / ".claude" / "skills" / "sb-advisor-council").is_symlink())
            self.assertTrue((vault / ".codex" / "skills" / "sb-apple-pim-sync").is_symlink())

            manifest = json.loads((vault / ".second-brain" / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(sorted(manifest["enabled_addons"]), ["apple-pim-sync", "hero-comments"])

            # Git init + hook installation (idempotent)
            subprocess.run(["git", "init"], cwd=str(vault), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertEqual(cli.main(["install-hook", "--vault", str(vault)]), 0)
            hook = vault / ".git" / "hooks" / "post-commit"
            self.assertTrue(hook.is_file())
            first_content = hook.read_text(encoding="utf-8")
            self.assertIn("daily_hero_message.py", first_content)
            self.assertEqual(cli.main(["install-hook", "--vault", str(vault)]), 0)
            self.assertEqual(hook.read_text(encoding="utf-8"), first_content)

            # Doctor passes
            self.assertEqual(cli.main(["doctor", "--vault", str(vault)]), 0)


if __name__ == "__main__":
    unittest.main()
