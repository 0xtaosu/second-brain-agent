#!/usr/bin/env python3
"""Read-only inspector & diff planner for Markdown Vault <-> Apple Reminders/Calendar sync.

Reads:
  - ToDo/Next.md (active ## Today block + ## 已排定（非今天） / ## Scheduled)
  - Life/Daily/YYYY-MM-DD.md (## 📅  To-Do)
  - ToDo/Inbox.md (for reverse-sync deduplication)
  - Configured Apple Reminders lists & Apple Calendar events (via external `apple-pim` skill)

Never writes to Obsidian or Apple PIM.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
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

TASK_LINE_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s+(.*)$")
DATE_ISO_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
TIME_RANGE_RE = re.compile(r"\b(\d{1,2}:\d{2})\s*[–—\-~至]\s*(\d{1,2}:\d{2})\b")
TIME_SINGLE_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")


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
    candidates = []
    if explicit_path:
        candidates.append(Path(explicit_path).expanduser())
    candidates.extend(
        [
            vault / ".second-brain" / "apple-pim-sync.json",
            Path(__file__).resolve().parent.parent / "config.example.json",
        ]
    )
    for path in candidates:
        if path.is_file():
            raw = json.loads(path.read_text(encoding="utf-8"))
            merged = dict(DEFAULT_CONFIG)
            merged.update(raw)
            merged["reminders"] = {**DEFAULT_CONFIG["reminders"], **raw.get("reminders", {})}
            merged["calendars"] = {**DEFAULT_CONFIG["calendars"], **raw.get("calendars", {})}
            merged["keywords"] = {**DEFAULT_CONFIG["keywords"], **raw.get("keywords", {})}
            return merged
    return dict(DEFAULT_CONFIG)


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


def strip_html_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def clean_markdown(text: str) -> str:
    s = re.sub(r"\[\[[^\]|]+\|([^\]]+)\]\]", r"\1", text)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"~~|[*`]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def normalize_for_key(text: str) -> str:
    s = clean_markdown(text).lower()
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", s)


def titles_overlap(norm_a: str, norm_b: str, same_date: bool) -> bool:
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True
    if same_date:
        shorter, longer = (norm_a, norm_b) if len(norm_a) <= len(norm_b) else (norm_b, norm_a)
        if len(shorter) >= 4 and shorter in longer:
            return True
        for i in range(len(shorter) - 4):
            if shorter[i : i + 5] in longer:
                return True
    return False


def make_key(source: str, title: str, due_date: Optional[str]) -> str:
    payload = f"{source}|{normalize_for_key(title)}|{due_date or ''}"
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:8]


def extract_title_and_note(raw: str) -> tuple[str, str]:
    body = raw.strip()
    # Strip leading scheduled prefix first, e.g. "📅 2026-06-03 10:00: Task" or "📅 **2026-06-03（周一）11:00**：Task"
    body_no_prefix = re.sub(
        r"^(?:[^\w\u4e00-\u9fff]{1,6}\s*)?📅\s*\*{0,2}\d{4}-\d{2}-\d{2}(?:（[^）]*）|\([^)]*\))?(?:\s*(?:上午|下午|早上|晚上|\d{1,2}:\d{2}(?:\s*[–—\-~至]\s*\d{1,2}:\d{2})?))?\*{0,2}\s*[：:]\s*",
        "",
        body,
    ).strip()
    # Then strip trailing Tasks-plugin date/completion markers
    body_clean = re.sub(r"\s+(?:📅|✅)\s*\d{4}-\d{2}-\d{2}.*$", "", body_no_prefix).strip()
    for sep in ("——", " — ", " -> ", " → "):
        if sep in body_clean:
            head, tail = body_clean.split(sep, 1)
            return clean_markdown(head), clean_markdown(tail)
    return clean_markdown(body_clean), ""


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


def parse_time_info(raw: str) -> tuple[Optional[str], Optional[str]]:
    m_range = TIME_RANGE_RE.search(raw)
    if m_range:
        s_h, s_m = m_range.group(1).split(":")
        e_h, e_m = m_range.group(2).split(":")
        return f"{int(s_h):02d}:{s_m}", f"{int(e_h):02d}:{e_m}"
    m_single = TIME_SINGLE_RE.search(raw)
    if m_single:
        hh, mm = m_single.group(1).split(":")
        if 0 <= int(hh) <= 23 and 0 <= int(mm) <= 59:
            return f"{int(hh):02d}:{mm}", None
    return None, None


def parse_next_md(path: Path, ref_date: date, cfg: dict[str, Any]) -> dict[str, Any]:
    if not path.is_file():
        return {
            "today_block": {"heading": None, "date": None, "is_today": False, "items": []},
            "scheduled_upcoming": [],
            "scheduled_overdue": [],
            "scheduled_vague": [],
        }

    lines = path.read_text(encoding="utf-8").splitlines()
    in_comment = False
    clean_lines: list[tuple[int, str]] = []
    for idx, line in enumerate(lines, start=1):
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
        clean_lines.append((idx, work))

    sections: dict[str, list[tuple[int, str]]] = {}
    current_h2: Optional[str] = None
    for idx, line in clean_lines:
        if line.startswith("## "):
            current_h2 = line[3:].strip()
            sections.setdefault(current_h2, [])
        elif current_h2 is not None:
            sections[current_h2].append((idx, line))

    # 1) Active ## Today sub-block
    today_heading: Optional[str] = None
    today_date: Optional[str] = None
    today_items: list[dict[str, Any]] = []
    active_found = False
    in_active = False
    for idx, line in sections.get("Today", []):
        if line.startswith("### "):
            heading = line[4:].strip()
            if active_found:
                break
            if "已收盘" in heading or "closed" in heading.lower():
                continue
            active_found = True
            in_active = True
            today_heading = heading
            m_d = DATE_ISO_RE.search(heading)
            today_date = m_d.group(1) if m_d else None
            continue
        if in_active or not active_found:
            m_t = TASK_LINE_RE.match(line)
            if not m_t:
                continue
            if not active_found:
                active_found = True
                in_active = True
                today_heading = ref_date.isoformat()
                today_date = ref_date.isoformat()
            done = m_t.group(1).lower() == "x"
            raw = m_t.group(2)
            title, note = extract_title_and_note(raw)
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

    # 2) Scheduled section (supports both Chinese and English headings)
    scheduled_lines = sections.get("已排定（非今天）", []) + sections.get("Scheduled", [])
    scheduled_upcoming: list[dict[str, Any]] = []
    scheduled_overdue: list[dict[str, Any]] = []
    scheduled_vague: list[dict[str, Any]] = []
    for idx, line in scheduled_lines:
        m_t = TASK_LINE_RE.match(line)
        if not m_t or m_t.group(1).lower() == "x":
            continue
        raw = m_t.group(2)
        title, note = extract_title_and_note(raw)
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
        if date.fromisoformat(due_str) >= ref_date:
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
    }


def parse_daily_todo(vault: Path, path: Path, ref_date: date, cfg: dict[str, Any]) -> dict[str, Any]:
    rel = str(path.relative_to(vault))
    if not path.is_file():
        return {"path": rel, "exists": False, "items": []}
    lines = path.read_text(encoding="utf-8").splitlines()
    in_todo = False
    items: list[dict[str, Any]] = []
    due_date = ref_date.isoformat()
    for idx, line in enumerate(lines, start=1):
        if line.startswith("## "):
            in_todo = "To-Do" in line
            continue
        if not in_todo:
            continue
        m_t = TASK_LINE_RE.match(line)
        if not m_t:
            continue
        done = m_t.group(1).lower() == "x"
        raw = m_t.group(2)
        title, note = extract_title_and_note(raw)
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
    text = strip_html_comments(path.read_text(encoding="utf-8"))
    items: list[dict[str, Any]] = []
    for idx, line in enumerate(text.splitlines(), start=1):
        m_t = TASK_LINE_RE.match(line)
        if not m_t or m_t.group(1).lower() == "x":
            continue
        raw = m_t.group(2)
        title, _note = extract_title_and_note(raw)
        items.append({"line": idx, "title": title, "norm": normalize_for_key(title), "raw": raw})
    return items


def run_pim(pim_dir: Path, script: str, args: list[str]) -> dict[str, Any]:
    cmd = [str(pim_dir / "scripts" / script), *args]
    proc = subprocess.run(cmd, cwd=str(pim_dir), capture_output=True, text=True)
    stdout = proc.stdout.strip()
    if not stdout:
        return {
            "ok": False,
            "exit_code": proc.returncode,
            "error": {"code": "EMPTY_OUTPUT", "message": proc.stderr.strip() or "No output from apple-pim"},
        }
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        return {
            "ok": False,
            "exit_code": proc.returncode,
            "error": {"code": "BAD_JSON", "message": f"{exc}: {stdout[:200]}"},
        }
    payload["exit_code"] = proc.returncode
    return payload


def extract_sync_key(notes: Optional[str], tag_prefix: str) -> Optional[str]:
    if not notes:
        return None
    pattern = re.compile(re.escape(tag_prefix) + r"\s+key:([0-9a-f]{8})(?:\s+source:(\S+))?(?:\s+date:(\S+))?")
    m = pattern.search(notes)
    return m.group(1) if m else None


def build_report(vault: Path, cfg: dict[str, Any], ref_date: date, days: int, skip_apple: bool) -> dict[str, Any]:
    next_data = parse_next_md(vault / "ToDo" / "Next.md", ref_date, cfg)
    daily_data = parse_daily_todo(vault, vault / "Life" / "Daily" / f"{ref_date.isoformat()}.md", ref_date, cfg)
    inbox_items = parse_inbox_md(vault / "ToDo" / "Inbox.md")

    active_list = cfg["reminders"]["active_list"]
    inbox_list = cfg["reminders"]["inbox_list"]
    tag_prefix = cfg["sync_tag_prefix"]

    report: dict[str, Any] = {
        "ref_date": ref_date.isoformat(),
        "calendar_window": {"from": ref_date.isoformat(), "to": (ref_date + timedelta(days=days)).isoformat()},
        "vault_root": str(vault),
        "config": {"active_list": active_list, "inbox_list": inbox_list},
        "obsidian": {**next_data, "daily_todo": daily_data},
        "apple": {"skipped": skip_apple, "errors": []},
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

    push_pool: list[dict[str, Any]] = []
    seen_norms: set[str] = set()
    sources = []
    if next_data["today_block"]["is_today"]:
        sources.append(today_unchecked)
    sources.extend([daily_unchecked, next_data["scheduled_upcoming"]])
    for group in sources:
        for item in group:
            norm = normalize_for_key(item["title"])
            if norm not in seen_norms:
                push_pool.append(item)
                seen_norms.add(norm)

    if skip_apple:
        ws_pool = [i for i in push_pool if i.get("domain") != "life_habit"]
        report["diff"]["obsidian_life_skipped"] = [i for i in push_pool if i.get("domain") == "life_habit"]
        report["diff"]["to_push_reminders"] = ws_pool
        report["diff"]["to_push_calendar"] = [i for i in ws_pool if i["source"] == "Next.Scheduled" or i["start_time"]]
        return report

    pim_dir = find_apple_pim_dir()
    if not pim_dir:
        report["apple"]["errors"].append(
            {
                "source": "apple-pim",
                "code": "NOT_INSTALLED",
                "message": "External `apple-pim` skill not found (check $APPLE_PIM_DIR or ~/.agents/skills/apple-pim).",
            }
        )
        return report

    report["apple"]["pim_dir"] = str(pim_dir)
    res_exec_open = run_pim(pim_dir, "reminders.sh", ["list", "--list", active_list, "--limit", "200"])
    res_exec_synced = run_pim(
        pim_dir,
        "reminders.sh",
        ["search", "--query", tag_prefix, "--list", active_list, "--include-completed", "--limit", "200"],
    )
    res_inbox = run_pim(pim_dir, "reminders.sh", ["list", "--list", inbox_list, "--limit", "100"])
    res_cal = run_pim(
        pim_dir,
        "calendar.sh",
        ["range", "--from", ref_date.isoformat(), "--to", (ref_date + timedelta(days=days)).isoformat(), "--limit", "200"],
    )

    for label, res in (
        (f"reminders:{active_list}(open)", res_exec_open),
        (f"reminders:{active_list}(synced)", res_exec_synced),
        (f"reminders:{inbox_list}", res_inbox),
        ("calendar:range", res_cal),
    ):
        if not res.get("ok"):
            report["apple"]["errors"].append({"source": label, "exit_code": res.get("exit_code"), "error": res.get("error")})

    exec_by_id: dict[str, dict[str, Any]] = {}
    for res in (res_exec_open, res_exec_synced):
        if res.get("ok"):
            for item in res.get("data", []):
                exec_by_id[item.get("id") or f"_anon_{len(exec_by_id)}"] = item
    exec_items = list(exec_by_id.values())
    inbox_rem_items = res_inbox.get("data", []) if res_inbox.get("ok") else []
    cal_items = res_cal.get("data", []) if res_cal.get("ok") else []

    report["apple"]["reminders_exec_count"] = len(exec_items)
    report["apple"]["reminders_inbox_count"] = len(inbox_rem_items)
    report["apple"]["calendar_events"] = cal_items

    exec_by_key: dict[str, dict[str, Any]] = {}
    exec_records: list[tuple[str, str, dict[str, Any]]] = []
    for r in exec_items:
        k = extract_sync_key(r.get("notes"), tag_prefix)
        if k:
            exec_by_key[k] = r
        exec_records.append((normalize_for_key(r.get("title", "")), (r.get("due") or "")[:10], r))

    def find_matching_exec(item: dict[str, Any]) -> Optional[dict[str, Any]]:
        if item["key"] in exec_by_key:
            return exec_by_key[item["key"]]
        i_norm = normalize_for_key(item["title"])
        i_day = item.get("date") or ""
        for r_norm, r_day, r in exec_records:
            if titles_overlap(i_norm, r_norm, bool(i_day and r_day and i_day == r_day)):
                return r
        return None

    cal_by_key: dict[str, dict[str, Any]] = {}
    cal_records: list[tuple[str, str]] = []
    for e in cal_items:
        k = extract_sync_key(e.get("notes"), tag_prefix)
        if k:
            cal_by_key[k] = e
        cal_records.append(((e.get("start") or "")[:10], normalize_for_key(e.get("title", ""))))

    def in_calendar(item: dict[str, Any]) -> bool:
        if item["key"] in cal_by_key:
            return True
        i_norm = normalize_for_key(item["title"])
        i_day = item.get("date") or ""
        return any(titles_overlap(i_norm, c_norm, bool(i_day and c_day and i_day == c_day)) for c_day, c_norm in cal_records)

    all_unchecked = today_unchecked + daily_unchecked + next_data["scheduled_upcoming"] + next_data["scheduled_overdue"]
    obs_by_key = {i["key"]: i for i in all_unchecked}
    all_completed = today_completed + daily_completed

    seen_apple_complete: set[str] = set()
    for item in all_completed:
        matched = find_matching_exec(item)
        if matched and not matched.get("completed") and matched.get("id") not in seen_apple_complete:
            report["diff"]["obsidian_completed_to_apple"].append({"obsidian": item, "apple": matched})
            seen_apple_complete.add(matched.get("id"))

    for item in push_pool:
        if item.get("domain") == "life_habit":
            report["diff"]["obsidian_life_skipped"].append(item)
            continue
        matched = find_matching_exec(item)
        if matched:
            if matched.get("completed"):
                report["diff"]["apple_completed_to_writeback"].append({"obsidian": item, "apple": matched})
            else:
                report["diff"]["already_synced_reminders"].append(
                    {"obsidian": item, "apple_id": matched.get("id"), "apple_title": matched.get("title")}
                )
        else:
            report["diff"]["to_push_reminders"].append(item)

        if (item["start_time"] or item["source"] == "Next.Scheduled") and not in_calendar(item):
            report["diff"]["to_push_calendar"].append(item)

    seen_wb = {(x["obsidian"]["source"], x["obsidian"]["line"]) for x in report["diff"]["apple_completed_to_writeback"]}
    for r in exec_items:
        if not r.get("completed"):
            continue
        k = extract_sync_key(r.get("notes"), tag_prefix)
        r_norm = normalize_for_key(r.get("title", ""))
        r_day = (r.get("due") or "")[:10]
        matches: list[dict[str, Any]] = []
        if k and k in obs_by_key:
            matches.append(obs_by_key[k])
        for o in all_unchecked:
            if o not in matches and titles_overlap(normalize_for_key(o["title"]), r_norm, bool((o.get("date") or "") == r_day and r_day)):
                matches.append(o)
        for obs in matches:
            pair = (obs["source"], obs["line"])
            if pair not in seen_wb:
                report["diff"]["apple_completed_to_writeback"].append({"obsidian": obs, "apple": r})
                seen_wb.add(pair)

    inbox_norms = {i["norm"] for i in inbox_items}
    inbox_joined = "\n".join(i["raw"] for i in inbox_items)
    all_obs = all_unchecked + all_completed
    for src_list, r_list in ((inbox_list, inbox_rem_items), (active_list, exec_items)):
        for r in r_list:
            if r.get("completed"):
                continue
            k = extract_sync_key(r.get("notes"), tag_prefix)
            r_norm = normalize_for_key(r.get("title", ""))
            r_day = (r.get("due") or "")[:10]
            if src_list == active_list:
                if k:
                    continue
                if any(
                    titles_overlap(normalize_for_key(o["title"]), r_norm, bool((o.get("date") or "") == r_day and r_day))
                    for o in all_obs
                ):
                    continue
            if r_norm in inbox_norms or (r.get("id") and r["id"] in inbox_joined):
                continue
            domain = classify_domain(r.get("title", ""), r.get("notes") or "", cfg["keywords"])
            entry = {
                "list": src_list,
                "id": r.get("id"),
                "title": r.get("title"),
                "due": r.get("due"),
                "notes": r.get("notes"),
                "domain": domain,
            }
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

    if report["apple"].get("errors"):
        lines.append("\n## Warnings / Apple PIM Errors")
        for err in report["apple"]["errors"]:
            lines.append(f"- `{err['source']}`: {err.get('error')}")

    tb = report["obsidian"]["today_block"]
    dt = report["obsidian"]["daily_todo"]
    lines.append("\n## 1. Vault Tasks (Work / Study Subset)")
    if tb["heading"]:
        flag = "active today" if tb["is_today"] else f"stale ({tb['date']}; not auto-pushed)"
        un = [i for i in tb["items"] if not i["done"]]
        lines.append(f"- `ToDo/Next.md`: `{tb['heading']}` ({flag}, open {len(un)} / done {len(tb['items']) - len(un)})")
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
    lines.append(f"- Apple done -> Vault write-back: {len(diff['apple_completed_to_writeback'])}")
    lines.append(f"- Vault -> Apple `{active_list}` add: {len(diff['to_push_reminders'])}")
    for i in diff["to_push_reminders"]:
        lines.append(f"  - [{i['source']}] {i['title']} (due: {i['date'] or 'none'}, key:`{i['key']}`)")
    lines.append(f"- Vault -> Apple Calendar add (run --dry-run first): {len(diff['to_push_calendar'])}")
    for i in diff["to_push_calendar"]:
        lines.append(f"  - [{i['suggested_calendar']}] {i['date']} {i['start_time'] or '(all-day)'} · {i['title']} (key:`{i['key']}`)")
    lines.append(f"- Apple -> `ToDo/Inbox.md` pull: {len(diff['apple_inbox_to_pull'])}")
    for r in diff["apple_inbox_to_pull"]:
        lines.append(f"  - [{r['list']}][{r['domain']}] {r['title']} (id:`{r['id']}`)")

    overdue = report["obsidian"]["scheduled_overdue"]
    vague = report["obsidian"]["scheduled_vague"]
    if overdue or vague:
        lines.append(f"\n## 4. Needs Manual Triage (overdue: {len(overdue)}, undated: {len(vague)})")
        for i in overdue:
            lines.append(f"- [overdue {i['date']}] L{i['line']} {i['title']}")
        for i in vague:
            lines.append(f"- [undated] L{i['line']} {i['title']}")

    return "\n".join(lines)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only sync inspector for Markdown Vault <-> Apple PIM.")
    parser.add_argument("--vault", help="Path to target vault (default: SB_VAULT or git root)")
    parser.add_argument("--config", help="Path to apple-pim-sync.json")
    parser.add_argument("--date", help="Reference date YYYY-MM-DD (default: today)")
    parser.add_argument("--days", type=int, default=7, help="Calendar lookahead days (1-31, default: 7)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON")
    parser.add_argument("--skip-apple", action="store_true", help="Offline mode: inspect vault only")
    args = parser.parse_args(argv)

    vault = detect_vault(args.vault)
    cfg = load_config(vault, args.config)
    ref_date = date.fromisoformat(args.date) if args.date else date.today()
    days = max(1, min(31, args.days))

    report = build_report(vault, cfg, ref_date, days, args.skip_apple)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
