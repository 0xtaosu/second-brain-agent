"""End-to-end regression tests for Second Brain Agent CLI (covers P0/P1/P2 audit items)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from second_brain_agent import cli  # noqa: E402


class TestCLI(unittest.TestCase):
    def test_init_force_preserves_all_todo_files_and_enabled_addons(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "vault"
            vault.mkdir()
            (vault / "ToDo").mkdir()
            todo_files = {
                "Inbox.md": "# Inbox\n- [ ] user inbox item\n",
                "Next.md": "# Next\n- [ ] user next item\n",
                "Waiting.md": "# Waiting\n- [ ] waiting on Alice\n",
                "Someday.md": "# Someday\n- [ ] learn Rust\n",
                "Habits.md": "# Habits\n- [ ] weekly review\n",
                "Archive.md": "# Archive\n- [x] shipped v0\n",
            }
            for name, content in todo_files.items():
                (vault / "ToDo" / name).write_text(content, encoding="utf-8")

            self.assertEqual(cli.main(["init", "--vault", str(vault), "--harnesses", ".claude,.cursor"]), 0)
            self.assertEqual(cli.main(["addon", "enable", "hero-comments", "--vault", str(vault)]), 0)

            # Re-run with --force: MUST preserve all 6 ToDo files byte-for-byte AND keep enabled_addons
            self.assertEqual(cli.main(["init", "--vault", str(vault), "--harnesses", ".claude,.cursor", "--force"]), 0)
            for name, content in todo_files.items():
                self.assertEqual((vault / "ToDo" / name).read_text(encoding="utf-8"), content)

            manifest = json.loads((vault / ".second-brain" / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["enabled_addons"], ["hero-comments"])
            self.assertEqual(manifest["harnesses"], [".claude", ".cursor"])
            self.assertTrue((vault / ".cursor" / "skills" / "sb-gtd").is_symlink())
            self.assertTrue((vault / ".agents" / "scripts" / "sb_secret_store.py").is_file())
            self.assertFalse((vault / ".agents" / "scripts" / "secrets.py").exists())
            self.assertEqual(cli.main(["doctor", "--vault", str(vault)]), 0)

    def test_path_boundary_rejects_traversal_and_external_symlinks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            vault = base / "vault"
            outside = base / "outside"
            vault.mkdir()
            outside.mkdir()

            # Reject absolute and .. harness paths
            self.assertEqual(cli.main(["init", "--vault", str(vault), "--harnesses", "../outside"]), 2)
            self.assertEqual(cli.main(["init", "--vault", str(vault), "--harnesses", str(outside)]), 2)

            # Reject symlinked directory escaping vault
            os.symlink(str(outside), str(vault / "Template"))
            self.assertEqual(cli.main(["init", "--vault", str(vault)]), 2)
            self.assertEqual(list(outside.iterdir()), [])

    def test_addon_enable_requires_initialized_vault(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "uninit"
            vault.mkdir()
            self.assertEqual(cli.main(["addon", "enable", "hero-comments", "--vault", str(vault)]), 1)
            self.assertFalse((vault / ".agents" / "scripts" / "daily_hero_message.py").exists())

    def test_vault_gitignore_and_hook_execution_with_core_hooks_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "git-vault"
            vault.mkdir()
            subprocess.run(["git", "init", "-b", "main"], cwd=str(vault), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(vault), check=True)
            subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(vault), check=True)

            # Use custom core.hooksPath with a pre-existing shell hook
            custom_hooks = vault / ".githooks"
            custom_hooks.mkdir()
            subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=str(vault), check=True)
            marker = vault / "preexisting-hook-ran.txt"
            pre_hook = custom_hooks / "post-commit"
            pre_hook.write_text(f"#!/usr/bin/env bash\necho ran > \"{marker}\"\n", encoding="utf-8")
            pre_hook.chmod(0o755)

            self.assertEqual(cli.main(["init", "--vault", str(vault)]), 0)
            # Hook installation before enabling hero-comments must fail
            self.assertEqual(cli.main(["install-hook", "--vault", str(vault)]), 1)

            self.assertEqual(cli.main(["addon", "enable", "hero-comments", "--vault", str(vault)]), 0)
            self.assertEqual(cli.main(["install-hook", "--vault", str(vault)]), 0)

            # Verify vault .gitignore actually ignores local private configs via git check-ignore
            chk = subprocess.run(
                ["git", "check-ignore", ".second-brain/advisors.json", ".second-brain/logs/hero.log"],
                cwd=str(vault),
                capture_output=True,
                text=True,
            )
            self.assertEqual(chk.returncode, 0)

            # Verify real git commit runs existing hook AND preserves managed block
            (vault / "note.md").write_text("# Hello\n", encoding="utf-8")
            subprocess.run(["git", "add", "note.md"], cwd=str(vault), check=True)
            subprocess.run(["git", "commit", "-m", "test commit"], cwd=str(vault), check=True, stdout=subprocess.DEVNULL)
            self.assertTrue(marker.is_file())
            self.assertIn("--commit HEAD", pre_hook.read_text(encoding="utf-8"))

    def test_install_hook_refuses_corrupting_python_hook(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "py-hook-vault"
            vault.mkdir()
            subprocess.run(["git", "init"], cwd=str(vault), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertEqual(cli.main(["init", "--vault", str(vault)]), 0)
            self.assertEqual(cli.main(["addon", "enable", "hero-comments", "--vault", str(vault)]), 0)

            py_hook = vault / ".git" / "hooks" / "post-commit"
            orig = "#!/usr/bin/env python3\nprint('custom hook')\n"
            py_hook.write_text(orig, encoding="utf-8")
            py_hook.chmod(0o755)

            self.assertEqual(cli.main(["install-hook", "--vault", str(vault)]), 2)
            self.assertEqual(py_hook.read_text(encoding="utf-8"), orig)
            self.assertTrue((vault / ".second-brain" / "hooks" / "post-commit-hero.sh").is_file())


if __name__ == "__main__":
    unittest.main()
