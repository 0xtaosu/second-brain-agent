"""Unit tests for sb_secret_store (ensures zero stdlib shadowing and strict 0600 checks)."""

from __future__ import annotations

import os
import secrets as stdlib_secrets
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from second_brain_agent import sb_secret_store  # noqa: E402


class TestSecretStore(unittest.TestCase):
    def test_no_stdlib_secrets_shadowing(self) -> None:
        # Both stdlib `secrets` and `sb_secret_store` coexist cleanly
        token = stdlib_secrets.token_hex(8)
        self.assertEqual(len(token), 16)
        self.assertTrue(callable(sb_secret_store.read_secret))

    def test_explicit_key_takes_priority_over_fallback(self) -> None:
        old = {k: os.environ.get(k) for k in ("CUSTOM_KEY", "FALLBACK_KEY")}
        try:
            os.environ["CUSTOM_KEY"] = "primary-val"
            os.environ["FALLBACK_KEY"] = "fallback-val"
            val, src, _ = sb_secret_store.read_secret("CUSTOM_KEY", fallback_env=("FALLBACK_KEY",))
            self.assertEqual(val, "primary-val")
            self.assertEqual(src, "env:CUSTOM_KEY")
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_0600_file_enforcement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sec = Path(tmp) / "secrets.env"
            sec.write_text("MY_TEST_TOKEN=secret123\n", encoding="utf-8")
            sec.chmod(0o644)
            val, _src, errs = sb_secret_store.read_secret("MY_TEST_TOKEN", secrets_file=str(sec))
            self.assertIsNone(val)
            self.assertTrue(any("insecure file permissions" in e for e in errs))

            sec.chmod(0o600)
            val, src, _ = sb_secret_store.read_secret("MY_TEST_TOKEN", secrets_file=str(sec))
            self.assertEqual(val, "secret123")
            self.assertTrue(src and src.startswith("file:"))


if __name__ == "__main__":
    unittest.main()
