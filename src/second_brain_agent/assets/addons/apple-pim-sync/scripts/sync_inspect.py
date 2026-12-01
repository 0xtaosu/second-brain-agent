#!/usr/bin/env python3
"""Read-only inspector & diff planner for Markdown Vault <-> Apple Reminders/Calendar sync.

Reads:
  - ToDo/Next.md (active ## Today block + ## Scheduled / ## 已排定（非今天）)
  - Life/Daily/YYYY-MM-DD.md or Life/Daily/YYYY/YYYY-MM-DD.md (## 📅  To-Do)
  - ToDo/Inbox.md (for reverse-sync deduplication)
  - Configured Apple Reminders lists & Apple Calendar events (via external `apple-pim` skill)

Never writes to Obsidian or Apple PIM.
Exit codes:
  0 = completed cleanly (or offline --skip-apple)
  2 = invalid CLI arguments / missing explicit config
  3 = degraded run (one or more Apple queries failed or were truncated; affected actions suppressed)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional


DEFAULT_CONFIG: dict[str, Any] = {
    "sync_tag_prefix": "[second-brain]",
    "reminders": {
        "active_list": "Tasks",
        "inbox_list": "Inbox",
        "ignored_lists": ["Habits", "Waiting", "Someday"],
    },
    "calendars": {
        "work": "Work",
        "study": "Study",
        "personal": "Personal",
    },
    "keywords": {
        "work": ["project", "meeting", "review", "code", "deploy", "项目", "会议", "开发", "复盘", "方案"],
        "study": ["study", "read", "book", "course", "paper", "学习", "读书", "课程", "论文", "笔记"],
        "life_habit": ["gym", "workout", "sleep", "habit", "grocery", "doctor", "运动", "健身", "早睡", "习惯", "家务", "体检"],
    },
}

TASK_LINE_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s*(.*)$")
DATE_ISO_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
TIME_RANGE_RE = re.compile(r"\b(\d{1,2}:\d{2})\s*[–—\-~至]\s*(\d{1,2}:\d{2})\b")
TIME_SINGLE_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")
LIMIT_ACTIVE = 200
LIMIT_INBOX = 100
LIMIT_CAL = 200


def detect_vault(explicit: Optional[str]) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env_vault = os.environ.get("SB_VAULT", "").strip()
    if env_vault:
        return Path(env_vault).expanduser().resolve()
    try:
        top = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if top:
            return Path(top).resolve()
    except (OSError, subprocess.CalledProcessError):
        pass
    return Path.cwd().resolve()


def load_config(vault: Path, explicit_path: Optional[str] = None) -> dict[str, Any]:
    if explicit_path:
        path = Path(explicit_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"Explicit --config file not found: {path}")
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"Config must be a JSON object: {path}")
        return _merge_config(raw)

    candidates = [
        vault / ".second-brain" / "apple-pim-sync.json",
        Path(__file__).resolve().parent.parent / "config.example.json",
    ]
    for path in candidates:
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError(f"Config must be a JSON object: {path}")
            return _merge_config(raw)
    return _merge_config({})


def _merge_config(raw: dict[str, Any]) -> dict[str, Any]:
    merged = dict(DEFAULT_CONFIG)
    merged.update(raw)
    merged["reminders"] = {**DEFAULT_CONFIG["reminders"], **raw.get("reminders", {})}
    merged["calendars"] = {**DEFAULT_CONFIG["calendars"], **raw.get("calendars", {})}
    merged["keywords"] = {**DEFAULT_CONFIG["keywords"], **raw.get("keywords", {})}
    return merged


def find_apple_pim_dir() -> Optional[Path]:
    candidates: list[Path] = []
    if os.environ.get("APPLE_PIM_DIR"):
        candidates.append(Path(os.environ["APPLE_PIM_DIR"]).expanduser())
    home = Path.home()
    candidates.extend(
        [
            home / ".agents" / "skills" / "apple-pim",
            home / ".claude" / "skills" / "apple-pim",
            home / ".codex" / "skills" / "apple-pim",
        ]
    )
    for path in candidates:
        if (path / "scripts" / "reminders.sh").is_file() and (path / "scripts" / "calendar.sh").is_file():
            return path
    return None


def mask_markdown_lines(lines: list[str]) -> list[tuple[int, str]]:
    """Return (original_1_based_line_no, masked_line) skipping HTML comments and fenced code blocks."""
    in_comment = False
    in_fence = False
    out: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        work = line
        if in_comment:
            if "-->" in work:
                work = work.split("-->", 1)[1]
                in_comment = False
            else:
                continue
        while "<!--" in work:
            before, rest = work.split("<!--", 1)
            if "-->" in rest:
                work = before + rest.split("-->", 1)[1]
            else:
                work = before
                in_comment = True
                break
        out.append((idx, work))
    return out


def clean_markdown(text: str) -> str:
    s = re.sub(r"\[\[[^\]|]+\|([^\]]+)\]\]", r"\1", text)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"~~|[*`]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def sanitize_display_text(text: Optional[str]) -> str:
    """Collapse newlines and escape markdown-active brackets/backticks for safe rendering."""
    if not text:
        return ""
    flat = re.sub(r"[\r\n\t]+", " ", str(text))
    flat = re.sub(r"\s+", " ", flat).strip()
    return flat.replace("`", "'").replace("[", "(").replace("]", ")")


def normalize_for_key(text: str) -> str:
    s = clean_markdown(text).lower()
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", s)


def dates_compatible(day_a: str, day_b: str) -> bool:
    if day_a and day_b:
        return day_a == day_b
    return not day_a and not day_b


def titles_overlap(norm_a: str, norm_b: str, day_a: str, day_b: str) -> bool:
    """Compare normalized titles strictly within compatible dates to prevent cross-date collisions."""
    if not norm_a or not norm_b:
        return False
    if not dates_compatible(day_a, day_b):
        return False
    if norm_a == norm_b:
        return True
    if day_a and day_b and day_a == day_b:
        shorter, longer = (norm_a, norm_b) if len(norm_a) <= len(norm_b) else (norm_b, norm_a)
        if len(shorter) >= 4 and shorter in longer:
            return True
    return False


def make_key(source: str, title: str, due_date: Optional[str]) -> str:
    payload = f"{source}|{normalize_for_key(title)}|{due_date or ''}"
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:8]


def extract_title_and_note(raw: str) -> tuple[str, str]:
    body = raw.strip()
    body_no_prefix = re.sub(
        r"^(?:[^\w\u4e00-\u9fff]{1,6}\s*)?📅\s*\*{0,2}\d{4}-\d{2}-\d{2}(?:（[^）]*）|\([^)]*\))?(?:\s*(?:上午|下午|早上|晚上|\d{1,2}:\d{2}(?:\s*[–—\-~至]\s*\d{1,2}:\d{2})?))?\*{0,2}\s*[：:]\s*",
        "",
        body,
    ).strip()
    body_clean = re.sub(r"\s+(?:📅|✅)\s*\d{4}-\d{2}-\d{2}.*$", "", body_no_prefix).strip()
    for sep in ("——", " — ", " -> ", " → "):
        if sep in body_clean:
            head, tail = body_clean.split(sep, 1)
            return clean_markdown(head), clean_markdown(tail)
    return clean_markdown(body_clean), ""


def _valid_hm(hm: str) -> Optional[str]:
    parts = hm.split(":")
    if len(parts) != 2:
        return None
    hh, mm = int(parts[0]), int(parts[1])
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return f"{hh:02d}:{mm:02d}"
    return None


def parse_time_info(raw: str) -> tuple[Optional[str], Optional[str]]:
    m_range = TIME_RANGE_RE.search(raw)
    if m_range:
        start_hm = _valid_hm(m_range.group(1))
        end_hm = _valid_hm(m_range.group(2))
        if start_hm and end_hm:
            return start_hm, end_hm
        return None, None
    m_single = TIME_SINGLE_RE.search(raw)
    if m_single:
        hm = _valid_hm(m_single.group(1))
        if hm:
            return hm, None
    return None, None


def _match_domain(text: str, keywords: dict[str, list[str]]) -> str:
    low = text.lower()
    is_ws = any(k.lower() in low for k in keywords.get("work", [])) or any(
        k.lower() in low for k in keywords.get("study", [])
    )
    is_life = any(k.lower() in low for k in keywords.get("life_habit", []))
    if is_ws and not is_life:
        return "work_study"
    if is_life and not is_ws:
        return "life_habit"
    return "uncertain"


def classify_domain(title: str, note: str, keywords: dict[str, list[str]]) -> str:
    by_title = _match_domain(title, keywords)
    return by_title if by_title != "uncertain" else _match_domain(note, keywords)


def suggest_calendar(title: str, note: str, cfg: dict[str, Any]) -> str:
    combined = f"{title} {note}".lower()
    kw = cfg["keywords"]
    cals = cfg["calendars"]
    if any(k.lower() in combined for k in kw.get("study", [])):
        return cals["study"]
    if any(k.lower() in combined for k in kw.get("work", [])):
        return cals["work"]
    return cals["personal"]


def parse_iso_date_safe(text: Optional[str]) -> tuple[Optional[date], bool]:
    """Return (date_obj, is_valid_or_none)."""
    if not text:
        return None, True
    try:
        return date.fromisoformat(text), True
    except ValueError:
        return None, False


def locate_daily_file(vault: Path, ref_date: date) -> Path:
    """Find Life/Daily/YYYY-MM-DD.md or nested Life/Daily/YYYY/YYYY-MM-DD.md."""
    iso = ref_date.isoformat()
    flat = vault / "Life" / "Daily" / f"{iso}.md"
    if flat.is_file():
        return flat
    nested = vault / "Life" / "Daily" / str(ref_date.year) / f"{iso}.md"
    if nested.is_file():
        return nested
    return flat


def parse_next_md(path: Path, ref_date: date, cfg: dict[str, Any]) -> dict[str, Any]:
    if not path.is_file():
        return {
            "today_block": {"heading": None, "date": None, "is_today": False, "items": []},
            "scheduled_upcoming": [],
            "scheduled_overdue": [],
            "scheduled_vague": [],
            "scheduled_invalid": [],
        }

    clean_lines = mask_markdown_lines(path.read_text(encoding="utf-8").splitlines())
    sections: dict[str, list[tuple[int, str]]] = {}
    current_h2: Optional[str] = None
    for idx, line in clean_lines:
        if line.startswith("## "):
            current_h2 = line[3:].strip()
            sections.setdefault(current_h2, [])
        elif current_h2 is not None:
            sections[current_h2].append((idx, line))

    # 1) Parse active ## Today block (properly skipping closed subheadings and their tasks)
    today_heading: Optional[str] = None
    today_date: Optional[str] = None
    today_items: list[dict[str, Any]] = []
    active_found = False
    in_active = False
    in_closed = False

    for idx, line in sections.get("Today", []):
        if line.startswith("### "):
            heading = line[4:].strip()
            if active_found:
                break
            if "已收盘" in heading or "closed" in heading.lower():
                in_closed = True
                continue
            in_closed = False
            active_found = True
            in_active = True
            today_heading = heading
            m_d = DATE_ISO_RE.search(heading)
            if m_d:
                parsed_d, ok_d = parse_iso_date_safe(m_d.group(1))
                today_date = parsed_d.isoformat() if (ok_d and parsed_d) else None
            continue

        if in_closed:
            continue

        if in_active or not active_found:
            m_t = TASK_LINE_RE.match(line)
            if not m_t:
                continue
            raw = m_t.group(2)
            title, note = extract_title_and_note(raw)
            if not title:
                continue
            if not active_found:
                active_found = True
                in_active = True
                today_heading = ref_date.isoformat()
                today_date = ref_date.isoformat()
            done = m_t.group(1).lower() == "x"
            start_hm, end_hm = parse_time_info(raw)
            due_date = today_date or ref_date.isoformat()
            today_items.append(
                {
                    "line": idx,
                    "source": "Next.Today",
                    "done": done,
                    "title": title,
                    "note": note,
                    "date": due_date,
                    "start_time": start_hm,
                    "end_time": end_hm,
                    "key": make_key("Next.Today", title, due_date),
                    "domain": classify_domain(title, note, cfg["keywords"]),
                    "suggested_calendar": suggest_calendar(title, note, cfg),
                    "raw": raw,
                }
            )

    # 2) Scheduled section (Chinese & English)
    scheduled_lines = sections.get("已排定（非今天）", []) + sections.get("Scheduled", [])
    scheduled_upcoming: list[dict[str, Any]] = []
    scheduled_overdue: list[dict[str, Any]] = []
    scheduled_vague: list[dict[str, Any]] = []
    scheduled_invalid: list[dict[str, Any]] = []

    for idx, line in scheduled_lines:
        m_t = TASK_LINE_RE.match(line)
        if not m_t or m_t.group(1).lower() == "x":
            continue
        raw = m_t.group(2)
        title, note = extract_title_and_note(raw)
        if not title:
            continue
        m_lead = re.search(r"📅\s*\*{0,2}(\d{4}-\d{2}-\d{2})", raw) or DATE_ISO_RE.search(raw)
        due_str = m_lead.group(1) if m_lead else None
        start_hm, end_hm = parse_time_info(raw)
        item = {
            "line": idx,
            "source": "Next.Scheduled",
            "done": False,
            "title": title,
            "note": note,
            "date": due_str,
            "start_time": start_hm,
            "end_time": end_hm,
            "key": make_key("Next.Scheduled", title, due_str),
            "domain": classify_domain(title, note, cfg["keywords"]),
            "suggested_calendar": suggest_calendar(title, note, cfg),
            "raw": raw,
        }
        if not due_str:
            scheduled_vague.append(item)
            continue
        d_val, ok_d = parse_iso_date_safe(due_str)
        if not ok_d or d_val is None:
            scheduled_invalid.append(item)
            continue
        if d_val >= ref_date:
            scheduled_upcoming.append(item)
        else:
            scheduled_overdue.append(item)

    return {
        "today_block": {
            "heading": today_heading,
            "date": today_date,
            "is_today": today_date == ref_date.isoformat(),
            "items": today_items,
        },
        "scheduled_upcoming": scheduled_upcoming,
        "scheduled_overdue": scheduled_overdue,
        "scheduled_vague": scheduled_vague,
        "scheduled_invalid": scheduled_invalid,
    }


def parse_daily_todo(vault: Path, path: Path, ref_date: date, cfg: dict[str, Any]) -> dict[str, Any]:
    rel = str(path.relative_to(vault))
    if not path.is_file():
        return {"path": rel, "exists": False, "items": []}
    masked = mask_markdown_lines(path.read_text(encoding="utf-8").splitlines())
    in_todo = False
    items: list[dict[str, Any]] = []
    due_date = ref_date.isoformat()
    for idx, line in masked:
        if line.startswith("## "):
            in_todo = "To-Do" in line
            continue
        if not in_todo:
            continue
        m_t = TASK_LINE_RE.match(line)
        if not m_t:
            continue
        raw = m_t.group(2)
        title, note = extract_title_and_note(raw)
        if not title:
            continue
        done = m_t.group(1).lower() == "x"
        start_hm, end_hm = parse_time_info(raw)
        items.append(
            {
                "line": idx,
                "file": rel,
                "source": "Daily.ToDo",
                "done": done,
                "title": title,
                "note": note,
                "date": due_date,
                "start_time": start_hm,
                "end_time": end_hm,
                "key": make_key("Daily.ToDo", title, due_date),
                "domain": classify_domain(title, note, cfg["keywords"]),
                "suggested_calendar": suggest_calendar(title, note, cfg),
                "raw": raw,
            }
        )
    return {"path": rel, "exists": True, "items": items}


def parse_inbox_md(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    masked = mask_markdown_lines(path.read_text(encoding="utf-8").splitlines())
    items: list[dict[str, Any]] = []
    for idx, line in masked:
        m_t = TASK_LINE_RE.match(line)
        if not m_t or m_t.group(1).lower() == "x":
            continue
        raw = m_t.group(2)
        title, _note = extract_title_and_note(raw)
        if not title:
            continue
        items.append({"line": idx, "title": title, "norm": normalize_for_key(title), "raw": raw})
    return items


def run_pim(pim_dir: Path, script: str, args: list[str], *, limit: int) -> dict[str, Any]:
    cmd = [str(pim_dir / "scripts" / script), *args]
    try:
        proc = subprocess.run(cmd, cwd=str(pim_dir), capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "status": "error",
            "exit_code": 7,
            "error": {"code": "TIMEOUT", "message": f"{script} timed out after 30s"},
        }
    except OSError as exc:
        return {
            "ok": False,
            "status": "error",
            "exit_code": 1,
            "error": {"code": "EXEC_ERROR", "message": str(exc)},
        }

    stdout = proc.stdout.strip()
    if proc.returncode != 0 and not stdout:
        return {
            "ok": False,
            "status": "error",
            "exit_code": proc.returncode,
            "error": {"code": "NONZERO_EXIT", "message": proc.stderr.strip() or f"exit {proc.returncode}"},
        }
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return {
            "ok": False,
            "status": "error",
            "exit_code": proc.returncode,
            "error": {"code": "BAD_JSON", "message": f"{exc}"},
        }
    if not isinstance(payload, dict):
        return {
            "ok": False,
            "status": "error",
            "exit_code": proc.returncode,
            "error": {"code": "BAD_PAYLOAD", "message": "apple-pim output is not a JSON object"},
        }

    payload["exit_code"] = proc.returncode
    if not payload.get("ok") or proc.returncode != 0:
        payload["ok"] = False
        payload["status"] = "error"
        return payload

    data = payload.get("data")
    if not isinstance(data, list):
        payload["ok"] = False
        payload["status"] = "error"
        payload["error"] = {"code": "BAD_DATA", "message": "expected list under 'data'"}
        return payload

    if payload.get("truncated") or len(data) >= limit:
        payload["status"] = "truncated"
    else:
        payload["status"] = "ok"
    return payload


def extract_sync_key(notes: Optional[str], tag_prefix: str) -> Optional[str]:
    if not notes:
        return None
    pattern = re.compile(re.escape(tag_prefix) + r"\s+key:([0-9a-f]{8})(?:\s+source:(\S+))?(?:\s+date:(\S+))?")
    m = pattern.search(notes)
    return m.group(1) if m else None


def build_report(
    vault: Path,
    cfg: dict[str, Any],
    ref_date: date,
    days: int,
    skip_apple: bool,
    *,
    include_all_calendars: bool = False,
    include_notes: bool = False,
) -> dict[str, Any]:
    window_end = ref_date + timedelta(days=days)
    next_data = parse_next_md(vault / "ToDo" / "Next.md", ref_date, cfg)
    daily_path = locate_daily_file(vault, ref_date)
    daily_data = parse_daily_todo(vault, daily_path, ref_date, cfg)
    inbox_items = parse_inbox_md(vault / "ToDo" / "Inbox.md")

    active_list = cfg["reminders"]["active_list"]
    inbox_list = cfg["reminders"]["inbox_list"]
    tag_prefix = cfg["sync_tag_prefix"]
    configured_calendars = set(cfg["calendars"].values())

    report: dict[str, Any] = {
        "ref_date": ref_date.isoformat(),
        "calendar_window": {"from": ref_date.isoformat(), "to": window_end.isoformat()},
        "vault_root": str(vault),
        "degraded": False,
        "config": {"active_list": active_list, "inbox_list": inbox_list},
        "obsidian": {**next_data, "daily_todo": daily_data},
        "apple": {"skipped": skip_apple, "sources": {}, "errors": []},
        "diff": {
            "to_push_reminders": [],
            "to_push_calendar": [],
            "obsidian_life_skipped": [],
            "obsidian_completed_to_apple": [],
            "apple_completed_to_writeback": [],
            "apple_inbox_to_pull": [],
            "apple_life_skipped": [],
            "already_synced_reminders": [],
        },
    }

    today_unchecked = [i for i in next_data["today_block"]["items"] if not i["done"]]
    today_completed = [i for i in next_data["today_block"]["items"] if i["done"]]
    daily_unchecked = [i for i in daily_data["items"] if not i["done"]]
    daily_completed = [i for i in daily_data["items"] if i["done"]]

    # Dedupe push pool by (normalized_title, due_date) so same-title tasks on different dates stay distinct
    push_pool: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    sources_groups = []
    if next_data["today_block"]["is_today"]:
        sources_groups.append(today_unchecked)
    sources_groups.extend([daily_unchecked, next_data["scheduled_upcoming"]])
    for group in sources_groups:
        for item in group:
            pair = (normalize_for_key(item["title"]), item.get("date") or "")
            if pair not in seen_pairs:
                push_pool.append(item)
                seen_pairs.add(pair)

    def in_calendar_window(item: dict[str, Any]) -> bool:
        d_val, ok_d = parse_iso_date_safe(item.get("date"))
        return bool(ok_d and d_val and ref_date <= d_val <= window_end)

    if skip_apple:
        ws_pool = [i for i in push_pool if i.get("domain") != "life_habit"]
        report["diff"]["obsidian_life_skipped"] = [i for i in push_pool if i.get("domain") == "life_habit"]
        report["diff"]["to_push_reminders"] = ws_pool
        report["diff"]["to_push_calendar"] = [
            i for i in ws_pool if (i["source"] == "Next.Scheduled" or i["start_time"]) and in_calendar_window(i)
        ]
        return report

    pim_dir = find_apple_pim_dir()
    if not pim_dir:
        report["degraded"] = True
        report["apple"]["errors"].append(
            {
                "source": "apple-pim",
                "code": "NOT_INSTALLED",
                "message": "External `apple-pim` skill not found (check $APPLE_PIM_DIR or ~/.agents/skills/apple-pim).",
            }
        )
        return report

    report["apple"]["pim_dir"] = str(pim_dir)
    res_exec_open = run_pim(pim_dir, "reminders.sh", ["list", "--list", active_list, "--limit", str(LIMIT_ACTIVE)], limit=LIMIT_ACTIVE)
    res_exec_synced = run_pim(
        pim_dir,
        "reminders.sh",
        ["search", "--query", tag_prefix, "--list", active_list, "--include-completed", "--limit", str(LIMIT_ACTIVE)],
        limit=LIMIT_ACTIVE,
    )
    res_inbox = run_pim(pim_dir, "reminders.sh", ["list", "--list", inbox_list, "--limit", str(LIMIT_INBOX)], limit=LIMIT_INBOX)
    res_cal = run_pim(
        pim_dir,
        "calendar.sh",
        ["range", "--from", ref_date.isoformat(), "--to", window_end.isoformat(), "--limit", str(LIMIT_CAL)],
        limit=LIMIT_CAL,
    )

    source_map = {
        "reminders_active_open": res_exec_open,
        "reminders_active_synced": res_exec_synced,
        "reminders_inbox": res_inbox,
        "calendar_range": res_cal,
    }
    for key, res in source_map.items():
        st = res.get("status", "error")
        report["apple"]["sources"][key] = st
        if st != "ok":
            report["degraded"] = True
            report["apple"]["errors"].append({"source": key, "status": st, "error": res.get("error")})

    active_complete_data = (
        report["apple"]["sources"]["reminders_active_open"] == "ok"
        and report["apple"]["sources"]["reminders_active_synced"] == "ok"
    )
    inbox_complete_data = report["apple"]["sources"]["reminders_inbox"] == "ok"
    cal_complete_data = report["apple"]["sources"]["calendar_range"] == "ok"

    exec_by_id: dict[str, dict[str, Any]] = {}
    for res in (res_exec_open, res_exec_synced):
        if res.get("ok"):
            for item in res.get("data", []):
                exec_by_id[item.get("id") or f"_anon_{len(exec_by_id)}"] = item
    exec_items = list(exec_by_id.values())
    inbox_rem_items = res_inbox.get("data", []) if res_inbox.get("ok") else []
    raw_cal_items = res_cal.get("data", []) if res_cal.get("ok") else []

    # Minimize private calendar exposure by default
    sanitized_cal_events: list[dict[str, Any]] = []
    for e in raw_cal_items:
        cal_name = str(e.get("calendar") or "")
        is_configured = include_all_calendars or (cal_name in configured_calendars)
        sanitized_cal_events.append(
            {
                "calendar": sanitize_display_text(cal_name) if is_configured else "(other calendar)",
                "start": e.get("start"),
                "end": e.get("end"),
                "allDay": bool(e.get("allDay")),
                "title": sanitize_display_text(e.get("title")) if is_configured else "(busy)",
                "redacted": not is_configured,
            }
        )
    report["apple"]["calendar_events"] = sanitized_cal_events

    exec_by_key: dict[str, dict[str, Any]] = {}
    exec_records: list[tuple[str, str, dict[str, Any]]] = []
    for r in exec_items:
        k = extract_sync_key(r.get("notes"), tag_prefix)
        if k:
            exec_by_key[k] = r
        exec_records.append((normalize_for_key(r.get("title", "")), (r.get("due") or "")[:10], r))

    def find_matching_exec(item: dict[str, Any]) -> tuple[Optional[dict[str, Any]], str]:
        if item["key"] in exec_by_key:
            return exec_by_key[item["key"]], "key"
        i_norm = normalize_for_key(item["title"])
        i_day = item.get("date") or ""
        for r_norm, r_day, r in exec_records:
            if titles_overlap(i_norm, r_norm, i_day, r_day):
                return r, "title+date"
        return None, ""

    cal_by_key: dict[str, dict[str, Any]] = {}
    cal_records: list[tuple[str, str]] = []
    for e in raw_cal_items:
        k = extract_sync_key(e.get("notes"), tag_prefix)
        if k:
            cal_by_key[k] = e
        cal_records.append(((e.get("start") or "")[:10], normalize_for_key(e.get("title", ""))))

    def in_calendar(item: dict[str, Any]) -> bool:
        if item["key"] in cal_by_key:
            return True
        i_norm = normalize_for_key(item["title"])
        i_day = item.get("date") or ""
        return any(titles_overlap(i_norm, c_norm, i_day, c_day) for c_day, c_norm in cal_records)

    all_unchecked = today_unchecked + daily_unchecked + next_data["scheduled_upcoming"] + next_data["scheduled_overdue"]
    obs_by_key = {i["key"]: i for i in all_unchecked}
    all_completed = today_completed + daily_completed

    # Only generate Reminders diff when active Reminders lists loaded cleanly without truncation
    if active_complete_data:
        seen_apple_complete: set[str] = set()
        for item in all_completed:
            matched, match_by = find_matching_exec(item)
            if matched and not matched.get("completed") and matched.get("id") not in seen_apple_complete:
                report["diff"]["obsidian_completed_to_apple"].append(
                    {
                        "obsidian": item,
                        "apple": {"id": matched.get("id"), "title": sanitize_display_text(matched.get("title"))},
                        "match_by": match_by,
                    }
                )
                seen_apple_complete.add(matched.get("id"))

        for item in push_pool:
            if item.get("domain") == "life_habit":
                report["diff"]["obsidian_life_skipped"].append(item)
                continue
            matched, match_by = find_matching_exec(item)
            if matched:
                if matched.get("completed"):
                    report["diff"]["apple_completed_to_writeback"].append(
                        {
                            "obsidian": item,
                            "apple": {
                                "id": matched.get("id"),
                                "title": sanitize_display_text(matched.get("title")),
                                "completedAt": matched.get("completedAt"),
                            },
                            "match_by": match_by,
                        }
                    )
                else:
                    report["diff"]["already_synced_reminders"].append(
                        {"obsidian": item, "apple_id": matched.get("id"), "apple_title": sanitize_display_text(matched.get("title"))}
                    )
            else:
                report["diff"]["to_push_reminders"].append(item)

        # Completion write-back from Apple -> Vault (stop fuzzy matching once exact key matches!)
        seen_wb = {(x["obsidian"]["source"], x["obsidian"]["line"]) for x in report["diff"]["apple_completed_to_writeback"]}
        for r in exec_items:
            if not r.get("completed"):
                continue
            k = extract_sync_key(r.get("notes"), tag_prefix)
            matches: list[tuple[dict[str, Any], str]] = []
            if k and k in obs_by_key:
                matches.append((obs_by_key[k], "key"))
            else:
                r_norm = normalize_for_key(r.get("title", ""))
                r_day = (r.get("due") or "")[:10]
                for o in all_unchecked:
                    if titles_overlap(normalize_for_key(o["title"]), r_norm, o.get("date") or "", r_day):
                        matches.append((o, "title+date"))
            for obs, match_by in matches:
                pair = (obs["source"], obs["line"])
                if pair not in seen_wb:
                    report["diff"]["apple_completed_to_writeback"].append(
                        {
                            "obsidian": obs,
                            "apple": {
                                "id": r.get("id"),
                                "title": sanitize_display_text(r.get("title")),
                                "completedAt": r.get("completedAt"),
                            },
                            "match_by": match_by,
                        }
                    )
                    seen_wb.add(pair)

    # Calendar push proposals ONLY when calendar range loaded cleanly AND date is within inspected window
    if cal_complete_data:
        for item in push_pool:
            if item.get("domain") == "life_habit":
                continue
            if (item["start_time"] or item["source"] == "Next.Scheduled") and in_calendar_window(item):
                if not in_calendar(item):
                    report["diff"]["to_push_calendar"].append(item)

    # Reverse pull from Apple Reminders -> ToDo/Inbox.md (only for cleanly loaded lists)
    inbox_norms = {i["norm"] for i in inbox_items}
    inbox_joined = "\n".join(i["raw"] for i in inbox_items)
    all_obs = all_unchecked + all_completed
    pull_sources: list[tuple[str, list[dict[str, Any]]]] = []
    if inbox_complete_data:
        pull_sources.append((inbox_list, inbox_rem_items))
    if active_complete_data:
        pull_sources.append((active_list, exec_items))

    for src_list, r_list in pull_sources:
        for r in r_list:
            if r.get("completed"):
                continue
            k = extract_sync_key(r.get("notes"), tag_prefix)
            r_norm = normalize_for_key(r.get("title", ""))
            r_day = (r.get("due") or "")[:10]
            if src_list == active_list:
                if k:
                    continue
                if any(titles_overlap(normalize_for_key(o["title"]), r_norm, o.get("date") or "", r_day) for o in all_obs):
                    continue
            if r_norm in inbox_norms or (r.get("id") and r["id"] in inbox_joined):
                continue
            domain = classify_domain(r.get("title", ""), r.get("notes") or "", cfg["keywords"])
            entry: dict[str, Any] = {
                "list": src_list,
                "id": r.get("id"),
                "title": sanitize_display_text(r.get("title")),
                "due": r.get("due"),
                "domain": domain,
            }
            if include_notes:
                entry["notes"] = sanitize_display_text(r.get("notes"))
            if domain == "life_habit":
                report["diff"]["apple_life_skipped"].append(entry)
            else:
                report["diff"]["apple_inbox_to_pull"].append(entry)

    return report


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    ref = report["ref_date"]
    win = report["calendar_window"]
    active_list = report["config"]["active_list"]
    lines.append(f"# Apple PIM Sync — Read-Only Inspection ({ref})")

    if report["degraded"]:
        lines.append("\n## ⚠️ Degraded Read (Affected Proposals Suppressed)")
        for err in report["apple"]["errors"]:
            lines.append(f"- `{err['source']}` ({err.get('status', 'error')}): {err.get('error')}")

    tb = report["obsidian"]["today_block"]
    dt = report["obsidian"]["daily_todo"]
    lines.append("\n## 1. Vault Tasks (Work / Study Subset)")
    if tb["heading"]:
        flag = "active today" if tb["is_today"] else f"stale ({tb['date']}; not auto-pushed)"
        un = [i for i in tb["items"] if not i["done"]]
        lines.append(f"- `ToDo/Next.md`: `{sanitize_display_text(tb['heading'])}` ({flag}, open {len(un)} / done {len(tb['items']) - len(un)})")
    else:
        lines.append("- `ToDo/Next.md`: no active Today block found.")
    if dt["exists"]:
        d_un = [i for i in dt["items"] if not i["done"]]
        lines.append(f"- `{dt['path']}` (`To-Do`): open {len(d_un)} / done {len(dt['items']) - len(d_un)}")

    cal_events = report["apple"].get("calendar_events", [])
    lines.append(f"\n## 2. Apple Calendar ({win['from']} ~ {win['to']}, {len(cal_events)} events)")
    for e in cal_events:
        when = f"{e['start']} ~ {e['end']}" if not e.get("allDay") else f"{e['start']} (all-day)"
        lines.append(f"- [{e.get('calendar')}] {when} · {e.get('title')}")
    if not cal_events:
        lines.append("- No events in window.")

    diff = report["diff"]
    lines.append("\n## 3. Proposed Sync Actions (Approval Required)")

    lines.append(f"- Vault done -> Apple `{active_list}` complete: {len(diff['obsidian_completed_to_apple'])}")
    for pair in diff["obsidian_completed_to_apple"]:
        o, a = pair["obsidian"], pair["apple"]
        lines.append(
            f"  - [{o['source']} L{o['line']}] {sanitize_display_text(o['title'])} ({o['date']}) "
            f"-> Apple `{a['title']}` (id:`{a['id']}`, match:{pair['match_by']})"
        )

    lines.append(f"- Apple done -> Vault write-back: {len(diff['apple_completed_to_writeback'])}")
    for pair in diff["apple_completed_to_writeback"]:
        o, a = pair["obsidian"], pair["apple"]
        lines.append(
            f"  - [{o['source']} L{o['line']}] {sanitize_display_text(o['title'])} ({o['date']}) "
            f"<- Apple `{a['title']}` (match:{pair['match_by']})"
        )

    lines.append(f"- Vault -> Apple `{active_list}` add: {len(diff['to_push_reminders'])}")
    for i in diff["to_push_reminders"]:
        lines.append(f"  - [{i['source']}] {sanitize_display_text(i['title'])} (due: {i['date'] or 'none'}, key:`{i['key']}`)")

    lines.append(f"- Vault -> Apple Calendar add (run --dry-run first): {len(diff['to_push_calendar'])}")
    for i in diff["to_push_calendar"]:
        lines.append(
            f"  - [{i['suggested_calendar']}] {i['date']} {i['start_time'] or '(all-day)'} · "
            f"{sanitize_display_text(i['title'])} (key:`{i['key']}`)"
        )

    lines.append(f"- Apple -> `ToDo/Inbox.md` pull: {len(diff['apple_inbox_to_pull'])}")
    for r in diff["apple_inbox_to_pull"]:
        lines.append(f"  - [{r['list']}][{r['domain']}] {r['title']} (id:`{r['id']}`)")

    overdue = report["obsidian"]["scheduled_overdue"]
    vague = report["obsidian"]["scheduled_vague"]
    invalid = report["obsidian"]["scheduled_invalid"]
    if overdue or vague or invalid:
        lines.append(f"\n## 4. Needs Manual Triage (overdue: {len(overdue)}, undated: {len(vague)}, invalid date: {len(invalid)})")
        for i in overdue:
            lines.append(f"- [overdue {i['date']}] L{i['line']} {sanitize_display_text(i['title'])}")
        for i in vague:
            lines.append(f"- [undated] L{i['line']} {sanitize_display_text(i['title'])}")
        for i in invalid:
            lines.append(f"- [invalid date {i['date']}] L{i['line']} {sanitize_display_text(i['title'])}")

    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only sync inspector for Markdown Vault <-> Apple PIM.")
    parser.add_argument("--vault", help="Path to target vault (default: SB_VAULT or git root)")
    parser.add_argument("--config", help="Path to apple-pim-sync.json")
    parser.add_argument("--date", help="Reference date YYYY-MM-DD (default: today)")
    parser.add_argument("--days", type=int, default=7, help="Calendar lookahead days (1-31, default: 7)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    parser.add_argument("--skip-apple", action="store_true", help="Offline mode: inspect vault only")
    parser.add_argument("--include-all-calendars", action="store_true", help="Show titles of calendars not listed in config")
    parser.add_argument("--include-notes", action="store_true", help="Include sanitized reminder notes in output")
    args = parser.parse_args(argv)

    vault = detect_vault(args.vault)
    try:
        cfg = load_config(vault, args.config)
        ref_date = date.fromisoformat(args.date) if args.date else date.today()
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    days = max(1, min(31, args.days))
    report = build_report(
        vault,
        cfg,
        ref_date,
        days,
        args.skip_apple,
        include_all_calendars=args.include_all_calendars,
        include_notes=args.include_notes,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(report))
    return 3 if report["degraded"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
