"""Unified secret resolution for Second Brain Agent scripts.

Resolution order (first non-empty value wins):
  1. Environment variables
  2. Strict 0600 env file (default: ~/.config/second-brain-agent/secrets.env or SB_SECRETS_FILE)
  3. macOS Keychain (optional, service configurable via SB_KEYCHAIN_SERVICE)
  4. Obsidian SecretStorage CLI (optional, when SB_OBSIDIAN_VAULT is configured)

Secret values are never logged or embedded in error messages.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
import sys
from pathlib import Path
from typing import Iterable, Optional, Tuple


DEFAULT_KEYCHAIN_SERVICE = "second-brain-agent"
DEFAULT_SECRETS_FILE = "~/.config/second-brain-agent/secrets.env"


class SecretError(RuntimeError):
    """Raised when a secret lookup fails critically."""


def normalize_secret_id(name: str) -> str:
    canonical = name.strip().lower().replace("_", "-")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", canonical):
        raise SecretError(f"Invalid secret name format: {name!r}")
    return canonical


def _candidate_keys(name: str, extra_env: Iterable[str] = ()) -> Tuple[str, list[str], list[str]]:
    try:
        canonical = normalize_secret_id(name)
    except SecretError:
        canonical = name.strip().lower().replace("_", "-")
    upper = canonical.upper().replace("-", "_")

    env_names: list[str] = []
    for key in (*extra_env, name, upper):
        if key and key not in env_names:
            env_names.append(key)

    account_names: list[str] = []
    for key in (canonical, name, upper):
        if key and key not in account_names:
            account_names.append(key)

    return canonical, env_names, account_names


def _read_secrets_file(path_str: str, keys: list[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    path = Path(path_str).expanduser()
    if not path.exists():
        return None, None, "not found"
    try:
        st = path.stat()
    except OSError as exc:
        return None, None, str(exc)

    mode = stat.S_IMODE(st.st_mode)
    if os.name != "nt" and (mode & 0o077):
        return None, None, f"refused insecure file permissions {mode:04o} (require 0600)"

    key_set = set(keys)
    try:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = re.sub(r"^\s*export\s+", "", raw_line.strip())
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip("'\"")
            if k in key_set and v:
                return v, f"file:{path}", None
    except OSError as exc:
        return None, None, str(exc)
    return None, None, "key not present"


def _read_macos_keychain(service: str, accounts: list[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    if sys.platform != "darwin" or not Path("/usr/bin/security").exists():
        return None, None, "unsupported platform"
    last_err = "not found"
    for acct in accounts:
        try:
            res = subprocess.run(
                ["/usr/bin/security", "find-generic-password", "-s", service, "-a", acct, "-w"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return None, None, str(exc)
        if res.returncode == 0:
            val = res.stdout.rstrip("\r\n")
            if val:
                return val, f"keychain:{service}/{acct}", None
        else:
            lines = (res.stderr or "").strip().splitlines()
            last_err = lines[-1][:120] if lines else f"rc={res.returncode}"
    return None, None, last_err


def read_secret(
    name: str,
    *,
    extra_env: Iterable[str] = (),
    secrets_file: Optional[str] = None,
    keychain_service: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str], list[str]]:
    """Resolve a secret safely across env -> 0600 file -> macOS Keychain.

    Returns (value, source, diagnostics). Never includes the secret value in diagnostics.
    """
    canonical, env_names, account_names = _candidate_keys(name, extra_env=extra_env)
    errors: list[str] = []

    # 1. Environment variables
    for env_key in env_names:
        val = os.environ.get(env_key, "").strip()
        if val:
            return val, f"env:{env_key}", errors
    errors.append(f"env({'/'.join(env_names)}): unset")

    # 2. Strict 0600 secrets file
    sec_path = secrets_file or os.environ.get("SB_SECRETS_FILE") or DEFAULT_SECRETS_FILE
    val, src, f_err = _read_secrets_file(sec_path, list(dict.fromkeys(env_names + account_names)))
    if val:
        return val, src, errors
    errors.append(f"file({sec_path}): {f_err}")

    # 3. macOS Keychain fallback
    service = keychain_service or os.environ.get("SB_KEYCHAIN_SERVICE") or DEFAULT_KEYCHAIN_SERVICE
    val, src, kc_err = _read_macos_keychain(service, account_names)
    if val:
        return val, src, errors
    errors.append(f"keychain({service}/{canonical}): {kc_err}")

    return None, None, errors
