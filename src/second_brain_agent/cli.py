#!/usr/bin/env python3
"""Second Brain Agent CLI.

Attaches a harness-agnostic, human-in-the-loop Second Brain workflow,
deterministic tooling, and automation kit to any local Markdown / Obsidian
vault without overwriting user notes.
"""

from __future__ import annotations

import argparse
import importlib.resources as importlib_resources
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional

from second_brain_agent import __version__


DEFAULT_HARNESSES = (".claude", ".codex")
CORE_DIRS = (
    "Life/Daily",
    "Life/Weekly",
    "Life/Yearly",
    "Area",
    "ToDo",
    "Studio",
    "Template",
    ".agents/skills",
    ".agents/scripts",
    ".second-brain",
)
ADDON_CATALOG: dict[str, dict[str, Any]] = {
    "hero-comments": {
        "description": "Git post-commit reflection engine + multi-perspective advisor council.",
        "config_example": "advisors.example.json",
        "config_target": ".second-brain/advisors.json",
        "scripts": ["scripts/daily_hero_message.py"],
        "skills": ["sb-advisor-council"],
    },
    "apple-pim-sync": {
        "description": "Zero-pollution bidirectional sync inspector between Markdown tasks and macOS Reminders/Calendar.",
        "config_example": "config.example.json",
        "config_target": ".second-brain/apple-pim-sync.json",
        "scripts": ["scripts/sync_inspect.py"],
        "skills": ["sb-apple-pim-sync"],
    },
}

HOOK_START = "# >>> second-brain-agent:hero-comments >>>"
HOOK_END = "# <<< second-brain-agent:hero-comments <<<"

GITIGNORE_START = "# >>> second-brain-agent >>>"
GITIGNORE_END = "# <<< second-brain-agent <<<"
VAULT_PRIVATE_IGNORES = (
    ".second-brain/advisors.json",
    ".second-brain/apple-pim-sync.json",
    ".second-brain/*.local.json",
    ".second-brain/logs/",
)


class VaultPathError(ValueError):
    """Raised when a target path would escape or corrupt the target vault."""


def package_root():
    return importlib_resources.files("second_brain_agent")


def assets_root():
    return package_root() / "assets"


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def validate_relative_harness(raw: str) -> Path:
    text = raw.strip()
    if not text:
        raise VaultPathError("Harness path cannot be empty.")
    candidate = Path(text)
    if candidate.is_absolute():
        raise VaultPathError(f"Harness path must be relative to vault, got absolute path: {raw!r}")
    if any(part in ("", ".", "..") for part in candidate.parts):
        raise VaultPathError(f"Harness path contains invalid segment: {raw!r}")
    if any(ch in text for ch in ("\x00", "\n", "\r")):
        raise VaultPathError(f"Harness path contains control characters: {raw!r}")
    return candidate


def ensure_within_vault(vault: Path, rel_path: Path, *, allow_existing_symlink: bool = False) -> Path:
    """Validate that every existing ancestor and target stay strictly inside `vault`."""
    vault_real = vault.resolve()
    if rel_path.is_absolute() or any(part == ".." for part in rel_path.parts):
        raise VaultPathError(f"Path escapes vault: {rel_path}")

    current = vault_real
    parts = rel_path.parts
    for idx, part in enumerate(parts):
        current = current / part
        is_last = idx == len(parts) - 1
        if current.is_symlink():
            if is_last and allow_existing_symlink:
                target_real = current.resolve(strict=False)
                if not _is_within(target_real, vault_real):
                    raise VaultPathError(f"Symlink escapes vault: {current} -> {target_real}")
                continue
            raise VaultPathError(f"Refusing to traverse or overwrite symlink inside vault: {current}")
        if current.exists():
            resolved = current.resolve()
            if not _is_within(resolved, vault_real):
                raise VaultPathError(f"Resolved path escapes vault: {current} -> {resolved}")
    return current


def atomic_write_text(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".sb-tmp-", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        if target.exists() and not target.is_symlink():
            try:
                tmp_path.chmod(stat.S_IMODE(target.stat().st_mode))
            except OSError:
                pass
        os.replace(str(tmp_path), str(target))
    except Exception:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise


def copy_resource_file(src_traversable, vault: Path, rel_dst: Path, *, force: bool = False, executable: bool = False) -> str:
    target = ensure_within_vault(vault, rel_dst)
    if target.exists() and not force:
        return "skipped"
    target.parent.mkdir(parents=True, exist_ok=True)
    data = src_traversable.read_bytes()
    fd, tmp_name = tempfile.mkstemp(prefix=".sb-tmp-", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        if executable and os.name != "nt":
            tmp_path.chmod(0o755)
        os.replace(str(tmp_path), str(target))
    except Exception:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise
    return "copied"


def copy_resource_tree(src_traversable, vault: Path, rel_dst_root: Path, *, force: bool = False) -> tuple[int, int]:
    copied = 0
    skipped = 0

    def _walk(node, rel_prefix: Path) -> None:
        nonlocal copied, skipped
        for child in node.iterdir():
            if child.name in ("__pycache__", ".DS_Store") or child.name.endswith(".pyc"):
                continue
            child_rel = rel_prefix / child.name
            if child.is_dir():
                dir_target = ensure_within_vault(vault, child_rel)
                dir_target.mkdir(parents=True, exist_ok=True)
                _walk(child, child_rel)
            else:
                exec_flag = child.name.endswith(".sh") or child.name.endswith(".py")
                status = copy_resource_file(child, vault, child_rel, force=force, executable=exec_flag)
                if status == "copied":
                    copied += 1
                else:
                    skipped += 1

    ensure_within_vault(vault, rel_dst_root).mkdir(parents=True, exist_ok=True)
    _walk(src_traversable, rel_dst_root)
    return copied, skipped


def parse_harnesses_arg(raw: Optional[str], fallback: tuple[str, ...] = DEFAULT_HARNESSES) -> list[str]:
    if not raw:
        return list(fallback)
    out: list[str] = []
    for part in raw.split(","):
        cleaned = part.strip()
        if not cleaned:
            continue
        rel = validate_relative_harness(cleaned)
        norm = rel.as_posix()
        if norm not in out:
            out.append(norm)
    if not out:
        raise VaultPathError("At least one valid harness directory must be specified.")
    return out


def load_manifest(vault: Path) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    cfg_path = vault / ".second-brain" / "config.json"
    if not cfg_path.exists():
        return None, None
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, f"invalid manifest JSON: {exc}"
    if not isinstance(data, dict):
        return None, "invalid manifest JSON: top-level value must be an object"
    return data, None


def save_manifest(vault: Path, data: dict[str, Any]) -> None:
    target = ensure_within_vault(vault, Path(".second-brain/config.json"))
    atomic_write_text(target, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def ensure_vault_gitignore(vault: Path) -> tuple[str, list[str]]:
    """Install/update managed private ignore block in <vault>/.gitignore."""
    gi_target = ensure_within_vault(vault, Path(".gitignore"))
    block = "\n".join([GITIGNORE_START, *VAULT_PRIVATE_IGNORES, GITIGNORE_END]) + "\n"

    if gi_target.exists():
        existing = gi_target.read_text(encoding="utf-8")
        if GITIGNORE_START in existing and GITIGNORE_END in existing:
            pre = existing.split(GITIGNORE_START, 1)[0]
            post = existing.split(GITIGNORE_END, 1)[1].lstrip("\n")
            updated = pre + block + post
            status = "unchanged" if updated == existing else "updated"
        else:
            sep = "" if (not existing or existing.endswith("\n")) else "\n"
            updated = existing + sep + ("\n" if existing.strip() else "") + block
            status = "updated"
        if status != "unchanged":
            atomic_write_text(gi_target, updated)
    else:
        atomic_write_text(gi_target, block)
        status = "created"

    # Warn if any private config files are already tracked in Git
    tracked_warnings: list[str] = []
    if (vault / ".git").exists():
        try:
            res = subprocess.run(
                ["git", "ls-files", "--", *VAULT_PRIVATE_IGNORES],
                cwd=str(vault),
                capture_output=True,
                text=True,
                timeout=5,
            )
            if res.returncode == 0:
                tracked_warnings = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        except (OSError, subprocess.TimeoutExpired):
            pass

    return status, tracked_warnings


def sync_skills(vault: Path, harnesses: list[str]) -> dict[str, Any]:
    vault_real = vault.resolve()
    src_dir = ensure_within_vault(vault_real, Path(".agents/skills"))
    if not src_dir.is_dir():
        raise FileNotFoundError(f"Missing skills source directory: {src_dir}")

    created: list[str] = []
    broken: list[str] = []
    conflicts: list[str] = []
    skill_dirs = sorted(p for p in src_dir.iterdir() if p.is_dir() and not p.name.startswith("."))

    for harness in harnesses:
        h_rel = validate_relative_harness(harness)
        target_root = ensure_within_vault(vault_real, h_rel / "skills")
        target_root.mkdir(parents=True, exist_ok=True)

        for skill in skill_dirs:
            link_path = target_root / skill.name
            expected_target = skill.resolve()
            rel_target = Path(os.path.relpath(expected_target, start=target_root))

            if link_path.is_symlink():
                if link_path.exists():
                    if link_path.resolve() == expected_target:
                        continue
                    conflicts.append(f"{harness}/skills/{skill.name} (points elsewhere)")
                    continue
                # Dangling symlink: replace only if its target stays inside vault
                raw_dest = (link_path.parent / os.readlink(link_path)).resolve(strict=False)
                if not _is_within(raw_dest, vault_real):
                    conflicts.append(f"{harness}/skills/{skill.name} (dangling external symlink)")
                    continue
                link_path.unlink()
            elif link_path.exists():
                conflicts.append(f"{harness}/skills/{skill.name} (non-symlink already exists)")
                continue

            try:
                os.symlink(str(rel_target), str(link_path), target_is_directory=True)
            except OSError as exc:
                raise RuntimeError(
                    f"Failed to create symlink {link_path} -> {rel_target} "
                    f"(on Windows, enable Developer Mode or run with symlink privilege): {exc}"
                ) from exc
            created.append(f"{harness}/skills/{skill.name}")

        for entry in sorted(target_root.iterdir()):
            if entry.is_symlink() and not entry.exists():
                broken.append(f"{harness}/skills/{entry.name}")

    return {
        "source_count": len(skill_dirs),
        "created": created,
        "broken": broken,
        "conflicts": conflicts,
        "harnesses": list(harnesses),
    }


def write_minimal_todo_scaffolds(vault: Path) -> list[str]:
    """Create missing ToDo buffer files ONLY. Never overwrites existing user notes."""
    defaults = {
        "ToDo/Inbox.md": "# Inbox\n\n<!-- Unclarified capture buffer. Triage via sb-gtd. -->\n",
        "ToDo/Next.md": "# Next\n\n## Today\n\n## ThisWeek\n\n## Scheduled\n",
        "ToDo/Waiting.md": "# Waiting\n\n<!-- Delegated items waiting on others. -->\n",
        "ToDo/Someday.md": "# Someday\n\n<!-- Ideas and deferred possibilities. -->\n",
        "ToDo/Habits.md": "# Habits\n\n<!-- Recurring work reviews and periodic system checks. -->\n",
        "ToDo/Archive.md": "# Archive\n\n<!-- Completed tasks and closed Today blocks. -->\n",
    }
    created: list[str] = []
    for rel, content in defaults.items():
        target = ensure_within_vault(vault, Path(rel))
        if target.exists():
            continue
        atomic_write_text(target, content)
        created.append(rel)
    return created


def cmd_init(args: argparse.Namespace) -> int:
    vault = Path(args.vault).expanduser().resolve()
    vault.mkdir(parents=True, exist_ok=True)
    force = bool(args.force)

    try:
        harnesses = parse_harnesses_arg(args.harnesses)
        for rel in CORE_DIRS:
            ensure_within_vault(vault, Path(rel)).mkdir(parents=True, exist_ok=True)
    except VaultPathError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    existing_manifest, manifest_err = load_manifest(vault)
    if manifest_err:
        print(f"Error: {manifest_err}", file=sys.stderr)
        return 1

    assets = assets_root()

    try:
        skills_copied, skills_skipped = copy_resource_tree(assets / "skills", vault, Path(".agents/skills"), force=force)
        schemas_copied, schemas_skipped = copy_resource_tree(assets / "schemas", vault, Path("Template"), force=force)

        proto_results = {
            "AGENTS.md": copy_resource_file(assets / "protocol" / "AGENTS.md", vault, Path("AGENTS.md"), force=force),
            ".second-brain/WORKSPACE-SPEC.md": copy_resource_file(
                assets / "protocol" / "WORKSPACE-SPEC.md", vault, Path(".second-brain/WORKSPACE-SPEC.md"), force=force
            ),
            ".second-brain/SKILL-INDEX.md": copy_resource_file(
                assets / "protocol" / "SKILL-INDEX.md", vault, Path(".second-brain/SKILL-INDEX.md"), force=force
            ),
            "sync-skills.sh": copy_resource_file(
                assets / "scripts" / "sync-skills.sh", vault, Path("sync-skills.sh"), force=force, executable=True
            ),
        }

        # Install non-shadowing secret helper
        copy_resource_file(
            package_root() / "sb_secret_store.py",
            vault,
            Path(".agents/scripts/sb_secret_store.py"),
            force=force,
        )

        # NEVER overwrite existing user ToDo buffers, even with --force
        todo_created = write_minimal_todo_scaffolds(vault)

        # Ensure vault .gitignore protects local configs & logs
        gi_status, gi_tracked = ensure_vault_gitignore(vault)

        # Merge manifest (preserving enabled_addons and custom settings)
        manifest = dict(existing_manifest or {})
        manifest["version"] = __version__
        manifest.setdefault("vault_name", vault.name)
        manifest["harnesses"] = harnesses
        manifest.setdefault("enabled_addons", [])
        manifest.setdefault(
            "paths",
            {
                "daily_dir": "Life/Daily",
                "weekly_dir": "Life/Weekly",
                "area_dir": "Area",
                "todo_dir": "ToDo",
                "template_dir": "Template",
            },
        )
        save_manifest(vault, manifest)

        sync_res = sync_skills(vault, harnesses=harnesses)
    except (VaultPathError, RuntimeError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Initialized Second Brain Agent v{__version__} in: {vault}")
    print(f"  Core skills : {skills_copied} installed, {skills_skipped} preserved")
    print(f"  Note schemas: {schemas_copied} installed, {schemas_skipped} preserved")
    print(f"  ToDo buffers: {len(todo_created)} created (existing notes always preserved)")
    print(f"  Protocol    : {proto_results}")
    print(f"  Vault ignore: .gitignore ({gi_status})")
    print(
        f"  Harness sync: {sync_res['source_count']} skills -> {', '.join(sync_res['harnesses'])} "
        f"({len(sync_res['created'])} new links)"
    )
    if gi_tracked:
        print(
            "  Warning     : private files already tracked by Git (run `git rm --cached` to untrack): "
            + ", ".join(gi_tracked),
            file=sys.stderr,
        )
    if sync_res["conflicts"]:
        print("  Conflicts   : " + "; ".join(sync_res["conflicts"]), file=sys.stderr)
        return 1
    return 0


def cmd_sync_skills(args: argparse.Namespace) -> int:
    vault = Path(args.vault).expanduser().resolve()
    manifest, manifest_err = load_manifest(vault)
    if manifest_err:
        print(f"Error: {manifest_err}", file=sys.stderr)
        return 1

    default_h = tuple(manifest.get("harnesses", DEFAULT_HARNESSES)) if manifest else DEFAULT_HARNESSES
    try:
        harnesses = parse_harnesses_arg(args.harnesses, fallback=default_h)
        res = sync_skills(vault, harnesses=harnesses)
    except (VaultPathError, FileNotFoundError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Synced {res['source_count']} skills to {', '.join(res['harnesses'])}.")
    if res["created"]:
        for item in res["created"]:
            print(f"  + {item}")
    else:
        print("All links already up to date.")
    if res["broken"]:
        print("Broken links detected (review and remove manually if intentional):")
        for item in res["broken"]:
            print(f"  ! {item}")
    if res["conflicts"]:
        print("Conflicts detected:", file=sys.stderr)
        for item in res["conflicts"]:
            print(f"  x {item}", file=sys.stderr)
        return 1
    return 0


def cmd_addon_list(_args: argparse.Namespace) -> int:
    print("Available addons:")
    for name, meta in ADDON_CATALOG.items():
        print(f"  - {name}: {meta['description']}")
    return 0


def cmd_addon_enable(args: argparse.Namespace) -> int:
    name = args.name
    if name not in ADDON_CATALOG:
        print(f"Unknown addon: {name}. Available: {', '.join(ADDON_CATALOG)}", file=sys.stderr)
        return 2

    vault = Path(args.vault).expanduser().resolve()
    manifest, manifest_err = load_manifest(vault)
    if manifest_err:
        print(f"Error: {manifest_err}", file=sys.stderr)
        return 1
    if manifest is None:
        print(
            f"Error: {vault} is not initialized (.second-brain/config.json missing). "
            f"Run `sb-agent init --vault {vault}` first.",
            file=sys.stderr,
        )
        return 1

    meta = ADDON_CATALOG[name]
    force = bool(args.force)
    addon_res = assets_root() / "addons" / name
    default_h = tuple(manifest.get("harnesses", DEFAULT_HARNESSES))

    try:
        harnesses = parse_harnesses_arg(args.harnesses, fallback=default_h)
        copied_skills = 0
        skills_src = addon_res / "skills"
        if skills_src.is_dir():
            copied_skills, _ = copy_resource_tree(skills_src, vault, Path(".agents/skills"), force=force)

        copied_scripts = 0
        for rel_script in meta["scripts"]:
            src_node = addon_res
            for part in Path(rel_script).parts:
                src_node = src_node / part
            dst_rel = Path(".agents/scripts") / Path(rel_script).name
            status = copy_resource_file(src_node, vault, dst_rel, force=force, executable=True)
            if status == "copied":
                copied_scripts += 1

        copy_resource_file(
            package_root() / "sb_secret_store.py",
            vault,
            Path(".agents/scripts/sb_secret_store.py"),
            force=force,
        )

        cfg_status = copy_resource_file(
            addon_res / meta["config_example"],
            vault,
            Path(meta["config_target"]),
            force=force,
        )

        ensure_vault_gitignore(vault)

        enabled = list(manifest.get("enabled_addons", []))
        if name not in enabled:
            enabled.append(name)
        manifest["enabled_addons"] = enabled
        manifest["harnesses"] = harnesses
        save_manifest(vault, manifest)

        sync_res = sync_skills(vault, harnesses=harnesses)
    except (VaultPathError, FileNotFoundError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Enabled addon '{name}' in: {vault}")
    print(f"  Skills files copied : {copied_skills}")
    print(f"  Scripts copied      : {copied_scripts}")
    print(f"  Config file         : {meta['config_target']} ({cfg_status})")
    print(f"  Harness links added : {len(sync_res['created'])}")
    if sync_res["conflicts"]:
        print("  Conflicts           : " + "; ".join(sync_res["conflicts"]), file=sys.stderr)
        return 1
    return 0


def _resolve_git_hooks_dir(vault: Path) -> Path:
    res = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks"],
        cwd=str(vault),
        capture_output=True,
        text=True,
        timeout=5,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError(f"{vault} is not a Git repository (run `git init` first).")
    raw = Path(res.stdout.strip())
    return raw if raw.is_absolute() else (vault / raw).resolve()


def _is_posix_shell_hook(content: str) -> bool:
    first_line = content.splitlines()[0].strip() if content.splitlines() else ""
    if not first_line.startswith("#!"):
        return True
    return bool(re.search(r"(?:/|\s)(?:sh|bash|zsh|dash)\b", first_line))


def cmd_install_hook(args: argparse.Namespace) -> int:
    vault = Path(args.vault).expanduser().resolve()
    script_path = vault / ".agents" / "scripts" / "daily_hero_message.py"
    if not script_path.is_file():
        print(
            f"Error: missing {script_path}. Enable the addon first: "
            f"`sb-agent addon enable hero-comments --vault {vault}`",
            file=sys.stderr,
        )
        return 1

    try:
        hooks_dir = _resolve_git_hooks_dir(vault)
    except (OSError, subprocess.TimeoutExpired, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_path = hooks_dir / "post-commit"
    script_rel = ".agents/scripts/daily_hero_message.py"

    managed_block = (
        f"{HOOK_START}\n"
        f'SB_REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"\n'
        f'if [ -f "$SB_REPO_ROOT/{script_rel}" ]; then\n'
        f'  (nohup python3 "$SB_REPO_ROOT/{script_rel}" --vault "$SB_REPO_ROOT" --commit HEAD >/dev/null 2>&1 &)\n'
        f"fi\n"
        f"{HOOK_END}\n"
    )

    if hook_path.exists():
        try:
            existing = hook_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            print(f"Error: existing hook {hook_path} is not UTF-8 text; refusing to modify.", file=sys.stderr)
            return 1

        if not _is_posix_shell_hook(existing):
            companion = ensure_within_vault(vault, Path(".second-brain/hooks/post-commit-hero.sh"))
            atomic_write_text(companion, "#!/usr/bin/env bash\n\n" + managed_block)
            if os.name != "nt":
                companion.chmod(0o755)
            print(
                f"Existing hook at {hook_path} uses a non-shell interpreter and was left untouched.\n"
                f"Wrote standalone helper to {companion}. Chain it manually from your existing hook.",
                file=sys.stderr,
            )
            return 2

        if HOOK_START in existing and HOOK_END in existing:
            pre = existing.split(HOOK_START, 1)[0]
            post = existing.split(HOOK_END, 1)[1].lstrip("\n")
            updated = pre + managed_block + post
        else:
            if re.search(r"^\s*exit\b", existing, flags=re.M):
                print(
                    f"Warning: existing {hook_path} contains an `exit` statement that may prevent the appended block from running.",
                    file=sys.stderr,
                )
            updated = existing.rstrip("\n") + "\n\n" + managed_block
    else:
        updated = "#!/usr/bin/env bash\n\n" + managed_block

    atomic_write_text(hook_path, updated)
    if os.name != "nt":
        hook_path.chmod(hook_path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"Installed non-blocking post-commit hook at: {hook_path}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    vault = Path(args.vault).expanduser().resolve()
    ok = True

    def report(status: str, label: str, detail: str) -> None:
        nonlocal ok
        if status == "FAIL":
            ok = False
        print(f"[{status:4s}] {label}: {detail}")

    report("OK", "Python", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    report("OK" if vault.is_dir() else "FAIL", "Vault", str(vault))

    manifest, manifest_err = load_manifest(vault)
    if manifest_err:
        report("FAIL", "Manifest", manifest_err)
    elif manifest is None:
        report("WARN", "Manifest", "missing .second-brain/config.json (run `sb-agent init`)")
    else:
        report("OK", "Manifest", f"v{manifest.get('version', 'unknown')}")

    agents_md = vault / "AGENTS.md"
    report("OK" if agents_md.is_file() else "WARN", "Protocol", str(agents_md) if agents_md.is_file() else "AGENTS.md missing")

    gi_path = vault / ".gitignore"
    gi_ok = gi_path.is_file() and GITIGNORE_START in gi_path.read_text(encoding="utf-8")
    report("OK" if gi_ok else "WARN", "Vault .gitignore", "managed privacy rules present" if gi_ok else "missing managed private ignore rules")

    skills_dir = vault / ".agents" / "skills"
    installed_skills: list[str] = []
    if skills_dir.is_dir():
        for p in sorted(skills_dir.iterdir()):
            if p.is_dir() and not p.name.startswith("."):
                if (p / "SKILL.md").is_file():
                    installed_skills.append(p.name)
                else:
                    report("WARN", f"Skill {p.name}", "missing SKILL.md")
        report("OK", "Skills", f"{len(installed_skills)} valid ({', '.join(installed_skills)})")
    else:
        report("FAIL", "Skills", f"missing {skills_dir}")

    harnesses = list(manifest.get("harnesses", DEFAULT_HARNESSES)) if manifest else list(DEFAULT_HARNESSES)
    for harness in harnesses:
        try:
            h_rel = validate_relative_harness(harness)
        except VaultPathError as exc:
            report("FAIL", f"Harness {harness}", str(exc))
            continue
        h_dir = vault / h_rel / "skills"
        if not h_dir.is_dir():
            report("WARN", f"Harness {harness}", "not linked yet (run `sb-agent sync-skills`)")
            continue
        missing_links: list[str] = []
        bad_links: list[str] = []
        for s_name in installed_skills:
            lp = h_dir / s_name
            expected = (skills_dir / s_name).resolve()
            if not lp.exists() and not lp.is_symlink():
                missing_links.append(s_name)
            elif not lp.is_symlink() or not lp.exists() or lp.resolve() != expected:
                bad_links.append(s_name)
        if missing_links or bad_links:
            report("WARN", f"Harness {harness}", f"missing={missing_links or '-'}, mismatched={bad_links or '-'}")
        else:
            report("OK", f"Harness {harness}", f"{len(installed_skills)}/{len(installed_skills)} skills linked cleanly")

    enabled_addons = list(manifest.get("enabled_addons", [])) if manifest else []
    if "hero-comments" in enabled_addons:
        adv_cfg = vault / ".second-brain" / "advisors.json"
        adv_script = vault / ".agents" / "scripts" / "daily_hero_message.py"
        report("OK" if (adv_cfg.is_file() and adv_script.is_file()) else "FAIL", "Addon hero-comments", f"config={adv_cfg.is_file()}, script={adv_script.is_file()}")
        has_key = bool(os.environ.get("SB_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY"))
        report("OK" if has_key else "WARN", "LLM API Key", "env set" if has_key else "unset in env (check secrets.env / Keychain)")

    if "apple-pim-sync" in enabled_addons:
        pim_cfg = vault / ".second-brain" / "apple-pim-sync.json"
        pim_script = vault / ".agents" / "scripts" / "sync_inspect.py"
        report("OK" if (pim_cfg.is_file() and pim_script.is_file()) else "FAIL", "Addon apple-pim-sync", f"config={pim_cfg.is_file()}, script={pim_script.is_file()}")
        pim_candidates = [
            Path(os.environ["APPLE_PIM_DIR"]).expanduser() if os.environ.get("APPLE_PIM_DIR") else None,
            Path.home() / ".agents" / "skills" / "apple-pim",
            Path.home() / ".claude" / "skills" / "apple-pim",
            Path.home() / ".codex" / "skills" / "apple-pim",
        ]
        found = next((p for p in pim_candidates if p and (p / "scripts" / "reminders.sh").is_file()), None)
        report("OK" if found else "WARN", "External apple-pim", str(found) if found else "not installed")

    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sb-agent",
        description="Second Brain Agent CLI — attach workflows, skills, and deterministic tools to a local Markdown vault.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Attach Second Brain Agent to an existing or new vault (non-destructive).")
    p_init.add_argument("--vault", default=".", help="Path to target Markdown / Obsidian vault (default: .)")
    p_init.add_argument("--harnesses", default=None, help="Comma-separated vault-relative harness dirs (default: .claude,.codex)")
    p_init.add_argument("--force", action="store_true", help="Refresh managed agent skills, protocol, and schemas (never overwrites ToDo/*.md)")
    p_init.set_defaults(func=cmd_init)

    p_sync = sub.add_parser("sync-skills", help="Symlink .agents/skills/ into harness directories.")
    p_sync.add_argument("--vault", default=".", help="Path to target vault")
    p_sync.add_argument("--harnesses", default=None, help="Comma-separated vault-relative harness dirs")
    p_sync.set_defaults(func=cmd_sync_skills)

    p_addon = sub.add_parser("addon", help="List or enable optional agent addons.")
    addon_sub = p_addon.add_subparsers(dest="addon_cmd", required=True)
    p_addon_list = addon_sub.add_parser("list", help="List available addons.")
    p_addon_list.set_defaults(func=cmd_addon_list)

    p_addon_en = addon_sub.add_parser("enable", help="Enable an addon in an initialized vault.")
    p_addon_en.add_argument("name", choices=sorted(ADDON_CATALOG.keys()), help="Addon name")
    p_addon_en.add_argument("--vault", default=".", help="Path to target vault")
    p_addon_en.add_argument("--harnesses", default=None, help="Comma-separated vault-relative harness dirs")
    p_addon_en.add_argument("--force", action="store_true", help="Refresh existing addon files")
    p_addon_en.set_defaults(func=cmd_addon_enable)

    p_hook = sub.add_parser("install-hook", help="Install non-blocking git post-commit hook for hero-comments.")
    p_hook.add_argument("--vault", default=".", help="Path to target git vault")
    p_hook.set_defaults(func=cmd_install_hook)

    p_doc = sub.add_parser("doctor", help="Check vault, skills, symlinks, and addon health.")
    p_doc.add_argument("--vault", default=".", help="Path to target vault")
    p_doc.set_defaults(func=cmd_doctor)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
