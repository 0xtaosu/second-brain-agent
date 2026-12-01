#!/usr/bin/env python3
"""Second Brain Agent CLI.

Attaches a harness-agnostic, human-in-the-loop AI Agent to any existing
Markdown / Obsidian vault without overwriting user notes.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any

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
ADDON_CATALOG = {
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


def repo_root() -> Path:
    """Locate the second-brain-agent package root containing skills/addons/schemas."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "skills").is_dir() and (parent / "addons").is_dir():
            return parent
    raise FileNotFoundError("Could not locate second-brain-agent assets (skills/, addons/).")


def copy_tree_safe(src: Path, dst: Path, *, force: bool = False) -> tuple[int, int]:
    """Copy files from src to dst. Returns (copied, skipped)."""
    copied = 0
    skipped = 0
    for item in src.rglob("*"):
        rel = item.relative_to(src)
        target = dst / rel
        if item.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and not force:
            skipped += 1
            continue
        shutil.copy2(item, target)
        copied += 1
    return copied, skipped


def copy_file_safe(src: Path, dst: Path, *, force: bool = False) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and not force:
        return "skipped"
    shutil.copy2(src, dst)
    return "copied"


def sync_skills(vault: Path, harnesses: tuple[str, ...] = DEFAULT_HARNESSES) -> dict[str, Any]:
    src_dir = vault / ".agents" / "skills"
    if not src_dir.is_dir():
        raise FileNotFoundError(f"Missing skills source directory: {src_dir}")

    created: list[str] = []
    broken: list[str] = []
    skill_dirs = sorted(p for p in src_dir.iterdir() if p.is_dir() and not p.name.startswith("."))

    for harness in harnesses:
        target_root = vault / harness / "skills"
        target_root.mkdir(parents=True, exist_ok=True)

        for skill in skill_dirs:
            link_path = target_root / skill.name
            rel_target = Path("..") / ".." / ".agents" / "skills" / skill.name
            if not link_path.exists():
                if link_path.is_symlink():
                    link_path.unlink()
                os.symlink(rel_target, link_path)
                created.append(f"{harness}/skills/{skill.name}")

        for entry in sorted(target_root.iterdir()):
            if entry.is_symlink() and not entry.exists():
                broken.append(f"{harness}/skills/{entry.name}")

    return {
        "source_count": len(skill_dirs),
        "created": created,
        "broken": broken,
        "harnesses": list(harnesses),
    }


def write_minimal_todo_scaffolds(vault: Path, *, force: bool = False) -> list[str]:
    defaults = {
        "ToDo/Inbox.md": "# Inbox\n\n<!-- Unclarified capture buffer. Triage via sb-gtd. -->\n",
        "ToDo/Next.md": (
            "# Next\n\n"
            "## Today\n\n"
            "## ThisWeek\n\n"
            "## 已排定（非今天）\n"
        ),
        "ToDo/Waiting.md": "# Waiting\n\n<!-- Delegated items waiting on others. -->\n",
        "ToDo/Someday.md": "# Someday\n\n<!-- Ideas and deferred possibilities. -->\n",
        "ToDo/Habits.md": "# Habits\n\n<!-- Recurring work reviews and periodic system checks. -->\n",
        "ToDo/Archive.md": "# Archive\n\n<!-- Completed tasks and closed Today blocks. -->\n",
    }
    created: list[str] = []
    for rel, content in defaults.items():
        target = vault / rel
        if target.exists() and not force:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        created.append(rel)
    return created


def cmd_init(args: argparse.Namespace) -> int:
    root = repo_root()
    vault = Path(args.vault).expanduser().resolve()
    vault.mkdir(parents=True, exist_ok=True)
    force = bool(args.force)

    for rel in CORE_DIRS:
        (vault / rel).mkdir(parents=True, exist_ok=True)

    # 1. Install core skills
    skills_copied, skills_skipped = copy_tree_safe(root / "skills", vault / ".agents" / "skills", force=force)

    # 2. Install minimal schemas into Template/ (only missing ones unless --force)
    schemas_copied, schemas_skipped = copy_tree_safe(root / "schemas", vault / "Template", force=force)

    # 3. Install protocol files (AGENTS.md, workspace spec, skill index)
    proto_results = {
        "AGENTS.md": copy_file_safe(root / "protocol" / "AGENTS.md", vault / "AGENTS.md", force=force),
        ".second-brain/WORKSPACE-SPEC.md": copy_file_safe(
            root / "protocol" / "WORKSPACE-SPEC.md", vault / ".second-brain" / "WORKSPACE-SPEC.md", force=force
        ),
        ".second-brain/SKILL-INDEX.md": copy_file_safe(
            root / "protocol" / "SKILL-INDEX.md", vault / ".second-brain" / "SKILL-INDEX.md", force=force
        ),
        "sync-skills.sh": copy_file_safe(root / "scripts" / "sync-skills.sh", vault / "sync-skills.sh", force=force),
    }
    sync_sh = vault / "sync-skills.sh"
    if sync_sh.exists():
        sync_sh.chmod(sync_sh.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    # 4. Install reusable secret helper
    copy_file_safe(
        root / "src" / "second_brain_agent" / "secrets.py",
        vault / ".agents" / "scripts" / "secrets.py",
        force=force,
    )

    # 5. Minimal ToDo buffers (never clobber existing)
    todo_created = write_minimal_todo_scaffolds(vault, force=force)

    # 6. Write agent manifest
    cfg_path = vault / ".second-brain" / "config.json"
    if not cfg_path.exists() or force:
        cfg_data = {
            "version": __version__,
            "vault_name": vault.name,
            "harnesses": list(DEFAULT_HARNESSES),
            "enabled_addons": [],
            "paths": {
                "daily_dir": "Life/Daily",
                "weekly_dir": "Life/Weekly",
                "area_dir": "Area",
                "todo_dir": "ToDo",
                "template_dir": "Template",
            },
        }
        cfg_path.write_text(json.dumps(cfg_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 7. Symlink skills to harnesses
    harnesses = tuple(h.strip() for h in args.harnesses.split(",") if h.strip())
    sync_res = sync_skills(vault, harnesses=harnesses)

    print(f"Initialized Second Brain Agent v{__version__} in: {vault}")
    print(f"  Core skills : {skills_copied} installed, {skills_skipped} preserved")
    print(f"  Note schemas: {schemas_copied} installed, {schemas_skipped} preserved")
    print(f"  ToDo buffers: {len(todo_created)} created")
    print(f"  Protocol    : {proto_results}")
    print(f"  Harness sync: {sync_res['source_count']} skills -> {', '.join(sync_res['harnesses'])} ({len(sync_res['created'])} new links)")
    return 0


def cmd_sync_skills(args: argparse.Namespace) -> int:
    vault = Path(args.vault).expanduser().resolve()
    harnesses = tuple(h.strip() for h in args.harnesses.split(",") if h.strip())
    res = sync_skills(vault, harnesses=harnesses)
    print(f"Synced {res['source_count']} skills to {', '.join(res['harnesses'])}.")
    if res["created"]:
        print("Created links:")
        for item in res["created"]:
            print(f"  + {item}")
    else:
        print("All links already up to date.")
    if res["broken"]:
        print("Broken links detected (review and remove manually if intentional):")
        for item in res["broken"]:
            print(f"  ! {item}")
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

    root = repo_root()
    vault = Path(args.vault).expanduser().resolve()
    addon_dir = root / "addons" / name
    meta = ADDON_CATALOG[name]
    force = bool(args.force)

    # Copy addon skills
    skills_src = addon_dir / "skills"
    copied_skills = 0
    if skills_src.is_dir():
        c, _ = copy_tree_safe(skills_src, vault / ".agents" / "skills", force=force)
        copied_skills = c

    # Copy addon scripts
    copied_scripts = 0
    for rel_script in meta["scripts"]:
        src_script = addon_dir / rel_script
        dst_script = vault / ".agents" / "scripts" / src_script.name
        status = copy_file_safe(src_script, dst_script, force=force)
        if dst_script.exists():
            dst_script.chmod(dst_script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        if status == "copied":
            copied_scripts += 1

    # Ensure shared secrets helper exists
    copy_file_safe(
        root / "src" / "second_brain_agent" / "secrets.py",
        vault / ".agents" / "scripts" / "secrets.py",
        force=False,
    )

    # Seed config from example if missing
    cfg_src = addon_dir / meta["config_example"]
    cfg_dst = vault / meta["config_target"]
    cfg_status = copy_file_safe(cfg_src, cfg_dst, force=force)

    # Update .second-brain/config.json if present
    manifest = vault / ".second-brain" / "config.json"
    if manifest.is_file():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        enabled = data.setdefault("enabled_addons", [])
        if name not in enabled:
            enabled.append(name)
            manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Sync symlinks
    harnesses = tuple(h.strip() for h in args.harnesses.split(",") if h.strip())
    sync_res = sync_skills(vault, harnesses=harnesses)

    print(f"Enabled addon '{name}' in: {vault}")
    print(f"  Skills files copied : {copied_skills}")
    print(f"  Scripts copied      : {copied_scripts}")
    print(f"  Config file         : {meta['config_target']} ({cfg_status})")
    print(f"  Harness links added : {len(sync_res['created'])}")
    return 0


def cmd_install_hook(args: argparse.Namespace) -> int:
    vault = Path(args.vault).expanduser().resolve()
    git_dir = vault / ".git"
    if not git_dir.exists():
        print(f"Error: {vault} is not a Git repository (missing .git). Run `git init` first.", file=sys.stderr)
        return 1

    # Support git worktrees where .git is a file pointing to gitdir
    if git_dir.is_file():
        line = git_dir.read_text(encoding="utf-8").strip()
        if line.startswith("gitdir:"):
            resolved_git = Path(line.split(":", 1)[1].strip())
            if not resolved_git.is_absolute():
                resolved_git = (vault / resolved_git).resolve()
            hooks_dir = resolved_git / "hooks"
        else:
            print(f"Error: unexpected .git file format in {vault}", file=sys.stderr)
            return 1
    else:
        hooks_dir = git_dir / "hooks"

    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_path = hooks_dir / "post-commit"
    script_rel = ".agents/scripts/daily_hero_message.py"

    managed_block = (
        f"{HOOK_START}\n"
        f'REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"\n'
        f'if [ -f "$REPO_ROOT/{script_rel}" ]; then\n'
        f'  (nohup python3 "$REPO_ROOT/{script_rel}" --vault "$REPO_ROOT" >/dev/null 2>&1 &)\n'
        f"fi\n"
        f"{HOOK_END}\n"
    )

    if hook_path.exists():
        existing = hook_path.read_text(encoding="utf-8")
        if HOOK_START in existing and HOOK_END in existing:
            pre = existing.split(HOOK_START, 1)[0]
            post = existing.split(HOOK_END, 1)[1].lstrip("\n")
            updated = pre + managed_block + post
        else:
            updated = existing.rstrip("\n") + "\n\n" + managed_block
    else:
        updated = "#!/usr/bin/env bash\n\n" + managed_block

    hook_path.write_text(updated, encoding="utf-8")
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

    agents_md = vault / "AGENTS.md"
    report("OK" if agents_md.is_file() else "WARN", "Protocol", str(agents_md) if agents_md.is_file() else "AGENTS.md missing")

    skills_dir = vault / ".agents" / "skills"
    if skills_dir.is_dir():
        skills = sorted(p.name for p in skills_dir.iterdir() if p.is_dir() and not p.name.startswith("."))
        report("OK", "Skills", f"{len(skills)} installed ({', '.join(skills)})")
    else:
        report("FAIL", "Skills", f"missing {skills_dir}")

    for harness in DEFAULT_HARNESSES:
        h_dir = vault / harness / "skills"
        if not h_dir.is_dir():
            report("WARN", f"Harness {harness}", "not linked yet (run `sb-agent sync-skills`)")
            continue
        broken = [p.name for p in h_dir.iterdir() if p.is_symlink() and not p.exists()]
        if broken:
            report("WARN", f"Harness {harness}", f"broken symlinks: {', '.join(broken)}")
        else:
            count = sum(1 for p in h_dir.iterdir() if not p.name.startswith("."))
            report("OK", f"Harness {harness}", f"{count} skills linked")

    # Check enabled addons
    manifest = vault / ".second-brain" / "config.json"
    enabled_addons: list[str] = []
    if manifest.is_file():
        try:
            enabled_addons = json.loads(manifest.read_text(encoding="utf-8")).get("enabled_addons", [])
        except json.JSONDecodeError:
            report("FAIL", "Manifest", "invalid JSON in .second-brain/config.json")

    if "hero-comments" in enabled_addons:
        adv_cfg = vault / ".second-brain" / "advisors.json"
        report("OK" if adv_cfg.is_file() else "WARN", "Addon hero-comments", f"config={adv_cfg.exists()}")
        has_key = bool(os.environ.get("SB_LLM_API_KEY") or os.environ.get("OPENAI_API_KEY"))
        report("OK" if has_key else "WARN", "LLM API Key", "env set" if has_key else "unset in env (check secrets.env / Keychain)")

    if "apple-pim-sync" in enabled_addons:
        pim_cfg = vault / ".second-brain" / "apple-pim-sync.json"
        report("OK" if pim_cfg.is_file() else "WARN", "Addon apple-pim-sync", f"config={pim_cfg.exists()}")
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
        description="Second Brain AI Agent CLI — attach skills, protocols, and automation to a local Markdown vault.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Attach Second Brain Agent to an existing or new vault (non-destructive).")
    p_init.add_argument("--vault", default=".", help="Path to target Markdown / Obsidian vault (default: .)")
    p_init.add_argument("--harnesses", default=",".join(DEFAULT_HARNESSES), help="Comma-separated harness dirs to symlink")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing agent files and schemas")
    p_init.set_defaults(func=cmd_init)

    p_sync = sub.add_parser("sync-skills", help="Symlink .agents/skills/ into harness directories (.claude, .codex).")
    p_sync.add_argument("--vault", default=".", help="Path to target vault")
    p_sync.add_argument("--harnesses", default=",".join(DEFAULT_HARNESSES), help="Comma-separated harness dirs")
    p_sync.set_defaults(func=cmd_sync_skills)

    p_addon = sub.add_parser("addon", help="List or enable optional agent addons.")
    addon_sub = p_addon.add_subparsers(dest="addon_cmd", required=True)
    p_addon_list = addon_sub.add_parser("list", help="List available addons.")
    p_addon_list.set_defaults(func=cmd_addon_list)

    p_addon_en = addon_sub.add_parser("enable", help="Enable an addon in a vault.")
    p_addon_en.add_argument("name", choices=sorted(ADDON_CATALOG.keys()), help="Addon name")
    p_addon_en.add_argument("--vault", default=".", help="Path to target vault")
    p_addon_en.add_argument("--harnesses", default=",".join(DEFAULT_HARNESSES), help="Comma-separated harness dirs")
    p_addon_en.add_argument("--force", action="store_true", help="Overwrite existing addon files")
    p_addon_en.set_defaults(func=cmd_addon_enable)

    p_hook = sub.add_parser("install-hook", help="Install non-blocking git post-commit hook for hero-comments.")
    p_hook.add_argument("--vault", default=".", help="Path to target git vault")
    p_hook.set_defaults(func=cmd_install_hook)

    p_doc = sub.add_parser("doctor", help="Check vault, skills, symlinks, and addon health.")
    p_doc.add_argument("--vault", default=".", help="Path to target vault")
    p_doc.set_defaults(func=cmd_doctor)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
