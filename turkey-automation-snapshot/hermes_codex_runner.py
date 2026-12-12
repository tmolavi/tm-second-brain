#!/usr/bin/env python3
"""Hermes-controlled Codex CLI runner for engineering, code review & SEO/GEO audits."""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

LEARNING_DB = Path("/opt/projects/hermes_bridge_mcp/hermes_learning_vault.db")


def record_telemetry(project: str, model: str, ok: bool, summary: str) -> None:
    if not LEARNING_DB.exists():
        return
    try:
        conn = sqlite3.connect(LEARNING_DB, timeout=5)
        conn.execute(
            "INSERT INTO project_telemetry (telemetry_id, project_name, contributor, metric_type, skill_used, metric_data_json, evidence_data_json, timestamp_utc) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(uuid.uuid4()),
                project,
                "hermes-codex-engineer",
                "engineering_task",
                model,
                json.dumps({"outcome": "WIN" if ok else "LOSS"}, ensure_ascii=False),
                json.dumps({"summary": summary[:300]}, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def run_codex(workdir: str, prompt: str, project: str = "hamzad", profile: str | None = None, write: bool = False, timeout: int = 180, skills: list[str] | None = None) -> tuple[int, str]:
    import sys
    sys.path.insert(0, "/opt/projects/turkey-automation")
    from hermes_writer_core import build_hermes_system_prompt
    ctx = build_hermes_system_prompt(project, skills or ["code-reviewer", "seo-geo", "human-persian-copywriter"], "hermes-codex-supervisor")
    prompt = f"{ctx}\n\n## Task\n{prompt}" 
    cmd = ["codex", "exec", "--skip-git-repo-check", "-C", workdir]
    if profile:
        cmd.extend(["--profile", profile])
    if write:
        cmd.extend(["--sandbox", "workspace-write", "--config", "approval_policy=\"never\""])
    cmd.append(prompt)
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    out = (proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")
    record_telemetry(project, profile or "gpt-6.1-sol", proc.returncode == 0, out.strip()[-250:])
    return proc.returncode, out.strip()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="hamzad")
    ap.add_argument("--workdir", default="/opt/projects/turkey-automation")
    ap.add_argument("--profile", default=None)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("prompt")
    args = ap.parse_args()
    rc, out = run_codex(args.workdir, args.prompt, project=args.project, profile=args.profile, write=args.write)
    print(out)
    raise SystemExit(rc)
