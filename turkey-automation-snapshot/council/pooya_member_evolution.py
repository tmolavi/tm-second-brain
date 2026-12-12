#!/usr/bin/env python3
"""Persistent Per-Member Memory, Skillbook & Post-Session Self-Evolution Engine
for all 20 permanent members of Pooya Motamedi's AI Surplus Council
(1 Chair + 9 Core Representatives + 10 Specialist Observers).

After every council session, each member's brain is updated with:
  - skills_mastered: concrete skills & heuristics proven in real debates
  - mistakes_never_repeat: debunked claims / vetoed ideas so the agent NEVER repeats them
  - winning_patterns: strategies validated by live browser/SERP evidence & client rulings
  - checklist_rules (for Layer-2 observers): sharper audit rules for future sessions
Before every turn, each member receives a compact digest of its own persistent brain.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
from typing import Any

HERMES_HOME = pathlib.Path(os.getenv("HERMES_HOME", "/home/taqi/.hermes"))
COUNCIL_DIR = pathlib.Path(os.getenv("POOYA_COUNCIL_DIR", str(HERMES_HOME / "memories" / "pooya_council")))
BRAINS_DIR = COUNCIL_DIR / "member_brains"


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _empty_brain(member_id: str, persona_fa: str = "", role_type: str = "") -> dict[str, Any]:
    return {
        "member_id": member_id,
        "persona_fa": persona_fa or member_id,
        "role_type": role_type or "member",
        "sessions_experienced": 0,
        "skill_level": 1,
        "updated_at": utc_now_iso(),
        "skills_mastered": [],
        "mistakes_never_repeat": [],
        "winning_patterns": [],
        "audit_checklist_rules": [],
        "session_history": [],
    }


def _dedup_keep_recent(items: list[str], limit: int = 12) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        s = " ".join(str(raw).split()).strip()
        if not s:
            continue
        k = s.lower()[:90]
        if k in seen:
            continue
        seen.add(k)
        out.append(s[:240])
    return out[-limit:]


def load_member_brain(member_id: str, persona_fa: str = "", role_type: str = "") -> dict[str, Any]:
    BRAINS_DIR.mkdir(parents=True, exist_ok=True)
    p = BRAINS_DIR / f"{member_id}.json"
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if persona_fa and not data.get("persona_fa"):
                data["persona_fa"] = persona_fa
            if role_type and not data.get("role_type"):
                data["role_type"] = role_type
            return data
        except Exception:
            pass
    return _empty_brain(member_id, persona_fa, role_type)


def save_member_brain(brain: dict[str, Any]) -> pathlib.Path:
    BRAINS_DIR.mkdir(parents=True, exist_ok=True)
    mid = brain["member_id"]
    brain["updated_at"] = utc_now_iso()
    xp = int(brain.get("sessions_experienced", 0))
    learned = len(brain.get("skills_mastered", [])) + len(brain.get("mistakes_never_repeat", [])) + len(brain.get("audit_checklist_rules", []))
    brain["skill_level"] = min(10, 1 + (xp // 2) + (learned // 4))

    jp = BRAINS_DIR / f"{mid}.json"
    tmp = jp.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(brain, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(jp)

    # Also write readable Markdown skillbook for inspection & Hermes indexing
    md_lines = [
        "---",
        f"name: pooya-member-brain-{mid}",
        f"member_id: {mid}",
        f"role_type: {brain.get('role_type', '')}",
        f"skill_level: {brain['skill_level']}",
        f"sessions_experienced: {xp}",
        f"updated_at: {brain['updated_at']}",
        "labels: [pooya-council, member-memory, self-learning, skillbook]",
        "---",
        "",
        f"# 🧠 حافظه و اسکیل‌بوک یادگیری عضو شورا: {brain.get('persona_fa', mid)} (`{mid}`)",
        "",
        f"- **سطح مهارت فعلی:** Level `{brain['skill_level']}/10` | **جلسات تجربه‌شده:** `{xp}`",
        "",
        "## ✅ مهارت‌ها و اسکیل‌های آموخته‌شده (`skills_mastered`)",
        *(f"- {x}" for x in brain.get("skills_mastered", []) or ["_هنوز ثبت نشده_"]),
        "",
        "## 🚫 اشتباهات باطل‌شده که دیگر هرگز تکرار نمی‌کند (`mistakes_never_repeat`)",
        *(f"- {x}" for x in brain.get("mistakes_never_repeat", []) or ["_هنوز ثبت نشده_"]),
        "",
        "## 🏆 الگوهای برنده و تاییدشده توسط کارفرما/فکت (`winning_patterns`)",
        *(f"- {x}" for x in brain.get("winning_patterns", []) or ["_هنوز ثبت نشده_"]),
        "",
        "## 🛡️ چک‌لیست‌های تخصصی ممیزی (`audit_checklist_rules`)",
        *(f"- {x}" for x in brain.get("audit_checklist_rules", []) or ["_مختص ناظران / هنوز ثبت نشده_"]),
        "",
    ]
    (BRAINS_DIR / f"{mid}.md").write_text("\n".join(md_lines), encoding="utf-8")
    return jp


def format_member_brain_prompt(member_id: str, persona_fa: str = "", role_type: str = "", max_chars: int = 900) -> str:
    """Return a compact Persian prompt block injected into the member's system prompt before speaking."""
    b = load_member_brain(member_id, persona_fa, role_type)
    parts: list[str] = [f"[حافظه و اسکیل‌بوک شخصی تو — سطح {b.get('skill_level', 1)}/10 از {b.get('sessions_experienced', 0)} جلسه قبلی]"]
    if b.get("mistakes_never_repeat"):
        parts.append("اشتباهاتی که قبلاً باطل شده‌اند و دیگر تکرار نمی‌کنی: " + " | ".join(b["mistakes_never_repeat"][-4:]))
    if b.get("skills_mastered"):
        parts.append("مهارت‌های تثبیت‌شده تو: " + " | ".join(b["skills_mastered"][-4:]))
    if b.get("winning_patterns"):
        parts.append("الگوهای برنده اثبات‌شده: " + " | ".join(b["winning_patterns"][-3:]))
    if b.get("audit_checklist_rules"):
        parts.append("چک‌لیست‌های طلایی ممیزی تو: " + " | ".join(b["audit_checklist_rules"][-4:]))
    if len(parts) == 1:
        return ""
    return "\n".join(parts)[:max_chars]


def record_member_learning(
    member_id: str,
    *,
    persona_fa: str = "",
    role_type: str = "",
    session_id: str = "",
    project: str = "",
    skills_add: list[str] | None = None,
    mistakes_add: list[str] | None = None,
    patterns_add: list[str] | None = None,
    checklist_add: list[str] | None = None,
    increment_session: bool = True,
) -> dict[str, Any]:
    b = load_member_brain(member_id, persona_fa, role_type)
    if increment_session:
        b["sessions_experienced"] = int(b.get("sessions_experienced", 0)) + 1
    if skills_add:
        b["skills_mastered"] = _dedup_keep_recent(list(b.get("skills_mastered", [])) + skills_add, 12)
    if mistakes_add:
        b["mistakes_never_repeat"] = _dedup_keep_recent(list(b.get("mistakes_never_repeat", [])) + mistakes_add, 12)
    if patterns_add:
        b["winning_patterns"] = _dedup_keep_recent(list(b.get("winning_patterns", [])) + patterns_add, 10)
    if checklist_add:
        b["audit_checklist_rules"] = _dedup_keep_recent(list(b.get("audit_checklist_rules", [])) + checklist_add, 12)
    if session_id:
        hist = list(b.get("session_history", []))
        if not any(h.get("session_id") == session_id for h in hist):
            hist.append({"session_id": session_id, "project": project, "ts": utc_now_iso()[:10]})
        b["session_history"] = hist[-20:]
    save_member_brain(b)
    return b


def apply_evolution_json(
    raw_text: str,
    *,
    session_id: str,
    project: str,
    roster_agents: dict[str, Any],
    participated_ids: list[str],
) -> int:
    """Parse Pooya's post-session JSON learning digest and persist updates to each member's brain."""
    updated = 0
    parsed: dict[str, Any] = {}
    s = (raw_text or "").strip()
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(s[start : end + 1])
        except Exception:
            parsed = {}

    updates_map = parsed.get("members") if isinstance(parsed.get("members"), dict) else {}
    for mid in participated_ids:
        acfg = roster_agents.get(mid, {})
        item = updates_map.get(mid, {}) if isinstance(updates_map, dict) else {}
        record_member_learning(
            mid,
            persona_fa=acfg.get("persona_fa", mid),
            role_type=acfg.get("role_type", ""),
            session_id=session_id,
            project=project,
            skills_add=item.get("skills_add") if isinstance(item.get("skills_add"), list) else [],
            mistakes_add=item.get("mistakes_add") if isinstance(item.get("mistakes_add"), list) else [],
            patterns_add=item.get("patterns_add") if isinstance(item.get("patterns_add"), list) else [],
            checklist_add=item.get("checklist_add") if isinstance(item.get("checklist_add"), list) else [],
            increment_session=True,
        )
        updated += 1
    return updated


def list_all_brains_summary() -> list[dict[str, Any]]:
    BRAINS_DIR.mkdir(parents=True, exist_ok=True)
    out: list[dict[str, Any]] = []
    for jp in sorted(BRAINS_DIR.glob("*.json")):
        try:
            d = json.loads(jp.read_text(encoding="utf-8"))
            out.append({
                "member_id": d["member_id"],
                "persona_fa": d.get("persona_fa", d["member_id"]),
                "role_type": d.get("role_type", ""),
                "skill_level": d.get("skill_level", 1),
                "sessions": d.get("sessions_experienced", 0),
                "skills": len(d.get("skills_mastered", [])),
                "mistakes_learned": len(d.get("mistakes_never_repeat", [])),
                "patterns": len(d.get("winning_patterns", [])),
                "checklists": len(d.get("audit_checklist_rules", [])),
            })
        except Exception:
            continue
    return out
