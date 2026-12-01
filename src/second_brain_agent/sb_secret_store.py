"""Unified secret resolution for Second Brain Agent scripts.

Named `sb_secret_store` (instead of `secrets`) so standalone copies placed inside
`<vault>/.agents/scripts/` never shadow Python's standard library `secrets` module.

Resolution order (first non-empty value wins):
  1. Environment variables (explicit key name strictly before fallback aliases)
  2. Strict private env file (default: ~/.config/second-brain-agent/secrets.env or SB_SECRETS_FILE)
     - On POSIX: verified via same-fd fstat (regular file, owned by current uid, mode 0600 or stricter)
     - On Windows: regular file check only (rely on user-profile NTFS ACLs)
  3. macOS Keychain (optional, service configurable via SB_KEYCHAIN_SERVICE)

Secret values are never logged or embedded in diagnostics.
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


def _candidate_keys(name: str, fallback_env: Iterable[str] = ()) -> Tuple[str, list[str], list[str]]:
    """Build ordered env & keychain lookup names with explicit `name` strictly first."""
    try:
        canonical = normalize_secret_id(name)
    except SecretError:
        canonical = name.strip().lower().replace("_", "-")
    upper = canonical.upper().replace("-", "_")

    env_names: list[str] = []
    for key in (name, upper, *fallback_env):
        if key and key not in env_names:
            env_names.append(key)

    account_names: list[str] = []
    for key in (canonical, name, upper):
        if key and key not in account_names:
            account_names.append(key)

    return canonical, env_names, account_names


def _read_secrets_file(path_str: str, keys: list[str]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    path = Path(path_str).expanduser()
    flags = os.O_RDONLY
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(str(path), flags)
    except FileNotFoundError:
        return None, None, "not found"
    except OSError as exc:
        return None, None, str(exc)

    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            return None, None, "refused non-regular file"
        if os.name != "nt":
            if hasattr(os, "geteuid") and st.st_uid != os.geteuid():
                return None, None, "refused file owned by another user"
            mode = stat.S_IMODE(st.st_mode)
            if mode & 0o077:
                return None, None, f"refused insecure file permissions {mode:04o} (require 0600 or stricter)"
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            fd = -1  # ownership transferred to file object
            parsed: dict[str, str] = {}
            for raw_line in fh:
                line = re.sub(r"^\s*export\s+", "", raw_line.strip())
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                if k and v:
                    parsed[k] = v
    except OSError as exc:
        return None, None, str(exc)
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass

    for key in keys:
        if key in parsed:
            return parsed[key], f"file:{path}", None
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
    fallback_env: Iterable[str] = (),
    secrets_file: Optional[str] = None,
    keychain_service: Optional[str] = None,
) -> Tuple[Optional[str], Optional[str], list[str]]:
    """Resolve a secret safely across env -> private 0600 file -> macOS Keychain.

    Explicit `name` always has higher priority than `fallback_env`.
    Returns (value, source, diagnostics). Never includes the secret value in diagnostics.
    """
    canonical, env_names, account_names = _candidate_keys(name, fallback_env=fallback_env)
    errors: list[str] = []

    # 1. Environment variables (strict priority: explicit `name` first)
    for env_key in env_names:
        val = os.environ.get(env_key, "").strip()
        if val:
            return val, f"env:{env_key}", errors
    errors.append(f"env({'/'.join(env_names)}): unset")

    # 2. Private secrets file (same-fd fstat verified)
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
