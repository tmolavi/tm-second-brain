#!/usr/bin/env python3
"""Hermes Agent Council Message Bus.

Manages inter-agent messages, project-guest routing, and council task inspection
across Hermes agents and Pooya Motamedi's AI Surplus Council.
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import pathlib
import sys
import uuid
from typing import Any

HERMES_HOME = pathlib.Path(os.getenv("HERMES_HOME", "/home/taqi/.hermes"))
ROSTER_PATH = HERMES_HOME / "agents" / "roster.json"
COUNCIL_MEM_DIR = HERMES_HOME / "memories" / "agent_council"
MESSAGES_PATH = COUNCIL_MEM_DIR / "council_messages.jsonl"
TASKS_PATH = COUNCIL_MEM_DIR / "council_tasks.json"
DOSSIERS_DIR = pathlib.Path(os.getenv("DOSSIERS_DIR", str(HERMES_HOME / "memories" / "project_dossiers")))

POOYA_COUNCIL_MEMBERS = [
    "pooya-motamedi",
    "council-rep-gpt-oss",
    "council-rep-gemini",
    "council-rep-qwen",
    "council-rep-cohere",
    "council-rep-llama",
    "council-rep-openpool",
    "council-rep-hermes-main",
    "council-rep-nemotron",
    "council-rep-longcat",
    "council-obs-coding",
    "council-obs-seo",
    "council-obs-branding",
    "council-obs-procurement",
    "council-obs-compliance",
    "council-obs-cro",
    "council-obs-geo-ai",
    "council-obs-ui-ux",
    "council-obs-analytics",
    "council-obs-ymyl-medical",
]

BUILTIN_ROLES = {
    "all",
    "owner-antigravity",
    "hermes-main",
    *POOYA_COUNCIL_MEMBERS,
}


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def load_roster() -> dict[str, Any]:
    if ROSTER_PATH.exists():
        return json.loads(ROSTER_PATH.read_text(encoding="utf-8"))
    return {"version": "2.0", "agents": {}, "project_guest_map": {}}


def get_known_roles(roster: dict[str, Any] | None = None) -> set[str]:
    r = roster if roster is not None else load_roster()
    roles = set(BUILTIN_ROLES)
    roles.update(r.get("agents", {}).keys())
    for guest in r.get("project_guest_map", {}).values():
        role = guest.get("agent_role")
        if role:
            roles.add(role)
    return roles


def resolve_project_guest(project: str, roster: dict[str, Any] | None = None) -> dict[str, Any]:
    """Resolve Layer-3 dynamic project guest metadata & target inbox role."""
    r = roster if roster is not None else load_roster()
    slug = (project or "general").strip().lower()
    guest_map = r.get("project_guest_map", {})

    def _normalize_guest(raw_info: dict[str, Any]) -> dict[str, Any]:
        info = dict(raw_info)
        info["project"] = slug
        dpath = info.get("dossier", "")
        if dpath and not pathlib.Path(dpath).exists():
            alt_d = DOSSIERS_DIR / pathlib.Path(dpath).name
            if alt_d.exists():
                info["dossier"] = str(alt_d)
        return info

    if slug in guest_map:
        return _normalize_guest(guest_map[slug])

    alt_slug = slug.replace("-", "_")
    if alt_slug in guest_map:
        return _normalize_guest(guest_map[alt_slug])

    alt_dash = slug.replace("_", "-")
    if alt_dash in guest_map:
        return _normalize_guest(guest_map[alt_dash])

    # Dynamic fallback for any project not explicitly listed yet
    dossier_candidate = DOSSIERS_DIR / f"{slug}.md"
    if not dossier_candidate.exists():
        dossier_candidate = DOSSIERS_DIR / f"{alt_slug}.md"
    return {
        "project": slug,
        "agent_role": f"{slug}-lead",
        "title_fa": f"نماینده پویا پروژه {slug}",
        "domain": slug,
        "dossier": str(dossier_candidate) if dossier_candidate.exists() else "",
    }


def _load_messages() -> list[dict[str, Any]]:
    if not MESSAGES_PATH.exists():
        return []
    items: list[dict[str, Any]] = []
    with MESSAGES_PATH.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return items


def post_message(
    *,
    from_role: str,
    to_role: str,
    domain: str,
    topic: str,
    priority: str = "normal",
    payload: dict[str, Any] | None = None,
    status: str = "open",
) -> dict[str, Any]:
    COUNCIL_MEM_DIR.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "id": uuid.uuid4().hex[:12],
        "timestamp": utc_now_iso(),
        "from_role": from_role,
        "to_role": to_role,
        "domain": domain,
        "topic": topic,
        "priority": priority,
        "status": status,
        "payload": payload or {},
    }
    line = json.dumps(record, ensure_ascii=False) + "\n"
    with MESSAGES_PATH.open("a", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.write(line)
            fh.flush()
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    return record


def read_inbox(
    role: str,
    *,
    status: str = "open",
    limit: int = 20,
    include_broadcast: bool = True,
) -> list[dict[str, Any]]:
    msgs = _load_messages()
    matched: list[dict[str, Any]] = []
    for m in msgs:
        target = m.get("to_role", "")
        if target != role and not (include_broadcast and target == "all"):
            continue
        if status != "all" and m.get("status", "open") != status:
            continue
        matched.append(m)
    matched.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return matched[:limit]


def ack_message(msg_id: str, new_status: str = "done") -> bool:
    if not MESSAGES_PATH.exists():
        return False
    updated = False
    with MESSAGES_PATH.open("r+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            lines = fh.readlines()
            new_lines: list[str] = []
            for raw in lines:
                s = raw.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                except json.JSONDecodeError:
                    new_lines.append(raw)
                    continue
                if obj.get("id") == msg_id:
                    obj["status"] = new_status
                    obj["acked_at"] = utc_now_iso()
                    updated = True
                new_lines.append(json.dumps(obj, ensure_ascii=False) + "\n")
            if updated:
                fh.seek(0)
                fh.truncate()
                fh.writelines(new_lines)
                fh.flush()
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    return updated


def load_tasks(owner: str | None = None, domain: str | None = None) -> list[dict[str, Any]]:
    if not TASKS_PATH.exists():
        return []
    data = json.loads(TASKS_PATH.read_text(encoding="utf-8"))
    tasks = data.get("tasks", [])
    out = []
    for t in tasks:
        if owner and t.get("owner") != owner and owner not in t.get("consult_with", []):
            continue
        if domain and domain.lower() not in str(t.get("domain", "")).lower():
            continue
        out.append(t)
    return out


def cmd_roles(args: argparse.Namespace) -> int:
    roster = load_roster()
    agents = roster.get("agents", {})
    council_cfg = roster.get("pooya_council", {})
    chair = council_cfg.get("chair", "pooya-motamedi")
    core_reps = council_cfg.get("core_reps", [])
    observers = council_cfg.get("specialist_observers", [])

    if args.json:
        print(json.dumps({
            "total_agents": len(agents),
            "pooya_council_count": 1 + len(core_reps) + len(observers),
            "chair": chair,
            "core_reps": core_reps,
            "specialist_observers": observers,
            "all_roles": sorted(get_known_roles(roster)),
        }, ensure_ascii=False, indent=2))
        return 0

    print(f"Hermes Agent Council Roster ({len(agents)} registered agents)")
    print(f"  Pooya AI Council: Chair=1 ({chair}) | Core reps={len(core_reps)} | Specialist observers={len(observers)} | Total=13")
    print("\n[Layer 0 — Chair]")
    if chair in agents:
        print(f"  - {chair}: {agents[chair].get('title_fa', '')}")
    print("\n[Layer 1 — Core Reps]")
    for rid in core_reps:
        print(f"  - {rid}: {agents.get(rid, {}).get('title_fa', '')} ({agents.get(rid, {}).get('primary_model', '')})")
    print("\n[Layer 2 — Specialist Observers]")
    for oid in observers:
        print(f"  - {oid}: {agents.get(oid, {}).get('title_fa', '')}")
    other = [k for k in agents if k != chair and k not in core_reps and k not in observers]
    print(f"\n[Operational & Project Agents ({len(other)})]")
    for k in sorted(other):
        print(f"  - {k}: {agents[k].get('title_fa', '')}")
    return 0


def cmd_post(args: argparse.Namespace) -> int:
    payload: dict[str, Any] = {}
    if args.payload_json:
        payload = json.loads(args.payload_json)
    if args.note:
        payload["note"] = args.note
    rec = post_message(
        from_role=args.from_role,
        to_role=args.to_role,
        domain=args.domain,
        topic=args.topic,
        priority=args.priority,
        payload=payload,
    )
    print(json.dumps(rec, ensure_ascii=False, indent=2))
    return 0


def cmd_inbox(args: argparse.Namespace) -> int:
    msgs = read_inbox(args.role, status=args.status, limit=args.limit)
    if args.json:
        print(json.dumps(msgs, ensure_ascii=False, indent=2))
        return 0
    if not msgs:
        print(f"Inbox for '{args.role}' ({args.status}): empty.")
        return 0
    print(f"Inbox for '{args.role}' ({len(msgs)} messages, status={args.status}):")
    for m in msgs:
        print(f"  [{m.get('id')}] ({m.get('priority','normal')}/{m.get('status','open')}) {m.get('timestamp','')}")
        print(f"    From: {m.get('from_role')} -> To: {m.get('to_role')} | Domain: {m.get('domain')}")
        print(f"    Topic: {m.get('topic')}")
        note = (m.get("payload") or {}).get("note") or (m.get("payload") or {}).get("summary")
        if note:
            print(f"    Note: {str(note)[:240]}")
    return 0


def cmd_ack(args: argparse.Namespace) -> int:
    ok = ack_message(args.id, new_status=args.status)
    if not ok:
        print(f"Message ID not found: {args.id}", file=sys.stderr)
        return 1
    print(f"Message {args.id} marked as '{args.status}'.")
    return 0


def cmd_tasks(args: argparse.Namespace) -> int:
    tasks = load_tasks(owner=args.owner, domain=args.domain)
    print(json.dumps(tasks[: args.limit], ensure_ascii=False, indent=2))
    return 0


def cmd_resolve_guest(args: argparse.Namespace) -> int:
    guest = resolve_project_guest(args.project)
    print(json.dumps(guest, ensure_ascii=False, indent=2))
    return 0


def cmd_summary(_args: argparse.Namespace) -> int:
    msgs = _load_messages()
    open_msgs = [m for m in msgs if m.get("status", "open") == "open"]
    roster = load_roster()
    tasks = load_tasks()
    print(json.dumps({
        "roster_agents": len(roster.get("agents", {})),
        "pooya_council_members": len(POOYA_COUNCIL_MEMBERS),
        "total_messages": len(msgs),
        "open_messages": len(open_msgs),
        "council_tasks": len(tasks),
    }, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Hermes Agent Council Message Bus")
    sub = p.add_subparsers(dest="command", required=True)

    sp_roles = sub.add_parser("roles", aliases=["roster"], help="List registered council roles")
    sp_roles.add_argument("--json", action="store_true")
    sp_roles.set_defaults(func=cmd_roles)

    sp_post = sub.add_parser("post", help="Post a message to a council role inbox")
    sp_post.add_argument("--from-role", "--from", dest="from_role", required=True)
    sp_post.add_argument("--to-role", "--to", dest="to_role", required=True)
    sp_post.add_argument("--domain", default="general")
    sp_post.add_argument("--topic", required=True)
    sp_post.add_argument("--priority", choices=["normal", "high", "critical"], default="normal")
    sp_post.add_argument("--note", default="")
    sp_post.add_argument("--payload-json", default="")
    sp_post.set_defaults(func=cmd_post)

    sp_inbox = sub.add_parser("inbox", help="Read messages for a role")
    sp_inbox.add_argument("--role", required=True)
    sp_inbox.add_argument("--status", choices=["open", "acked", "done", "all"], default="open")
    sp_inbox.add_argument("--limit", type=int, default=20)
    sp_inbox.add_argument("--json", action="store_true")
    sp_inbox.set_defaults(func=cmd_inbox)

    sp_ack = sub.add_parser("ack", help="Acknowledge or close a message")
    sp_ack.add_argument("--id", required=True)
    sp_ack.add_argument("--status", choices=["acked", "done"], default="done")
    sp_ack.set_defaults(func=cmd_ack)

    sp_tasks = sub.add_parser("tasks", help="List council tasks")
    sp_tasks.add_argument("--owner", default=None)
    sp_tasks.add_argument("--domain", default=None)
    sp_tasks.add_argument("--limit", type=int, default=20)
    sp_tasks.set_defaults(func=cmd_tasks)

    sp_guest = sub.add_parser("resolve-guest", help="Resolve dynamic Layer-3 guest for a project")
    sp_guest.add_argument("--project", required=True)
    sp_guest.set_defaults(func=cmd_resolve_guest)

    sp_sum = sub.add_parser("summary", help="Show council bus summary")
    sp_sum.set_defaults(func=cmd_summary)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
