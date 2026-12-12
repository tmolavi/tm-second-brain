#!/usr/bin/env python3
"""Unified Hermes Main Writer Core for /opt/projects/turkey-automation/.

Loads real Hermes Main skills, project dossiers (TM Second Brain), and Agentic OS
personas, routes inference through hamzad-gateway (127.0.0.1:8080), and logs
telemetry to Hermes learning vault.
"""
from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import ssl
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("hermes_writer_core")

SKILLS_DIR = Path("/opt/projects/hamzad-hermes-dashboard/data/skills")
DOSSIERS_DIR = Path("/opt/projects/tm-second-brain-vaults/project_dossiers")
LEARNING_DB = Path("/opt/projects/hermes_bridge_mcp/hermes_learning_vault.db")
GATEWAY_URL = os.environ.get("HAMZAD_GATEWAY_URL", "http://127.0.0.1:8080/v1/chat/completions")

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

RED_LINES = [
    "زندانی سیاسی", "بازداشت فعالان", "اعتراضات", "سرکوب", "اوین",
    "حکم اعدام", "مهدی محمودیان", "حسین رزاق",
]


def _load_dossier_excerpt(project_slug: str, max_chars: int = 900) -> str:
    p = DOSSIERS_DIR / f"{project_slug}.md"
    if not p.exists():
        return ""
    try:
        txt = p.read_text(encoding="utf-8", errors="ignore")
        return txt[:max_chars].strip()
    except Exception:
        return ""


def _load_skill_excerpt(skill_name: str, max_chars: int = 600) -> str:
    p = SKILLS_DIR / skill_name / "SKILL.md"
    if not p.exists():
        return ""
    try:
        txt = p.read_text(encoding="utf-8", errors="ignore")
        # Strip YAML frontmatter to keep core instructions compact
        if txt.startswith("---"):
            parts = txt.split("---", 2)
            if len(parts) == 3:
                txt = parts[2].strip()
        return txt[:max_chars].strip()
    except Exception:
        return ""


def build_hermes_system_prompt(
    project_slug: str,
    skills: list[str],
    agent_role: str,
    extra_rules: str = "",
) -> str:
    sections = [
        f"You are Hermes Main ({agent_role}) executing inside TM Molavi Agentic OS for project `{project_slug}`.",
        "Follow every loaded Hermes skill, project dossier rule, SEO/GEO standard, and red-line gate strictly.",
    ]
    dossier = _load_dossier_excerpt(project_slug)
    if dossier:
        sections.append(f"## Project Dossier ({project_slug})\n{dossier}")
    for sk in skills:
        excerpt = _load_skill_excerpt(sk)
        if excerpt:
            sections.append(f"## Hermes Skill: {sk}\n{excerpt}")
    if extra_rules:
        sections.append(f"## Additional Rules\n{extra_rules}")
    return "\n\n".join(sections)


def violates_red_lines(text: str) -> bool:
    t = text or ""
    return any(r in t for r in RED_LINES)


def _record_telemetry(project: str, skill: str, outcome: str, notes: str = "") -> None:
    if not LEARNING_DB.exists():
        return
    try:
        import uuid
        conn = sqlite3.connect(LEARNING_DB, timeout=5)
        conn.execute(
            "INSERT INTO project_telemetry (telemetry_id, project_name, contributor, metric_type, skill_used, metric_data_json, evidence_data_json, timestamp_utc) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(uuid.uuid4()),
                project,
                "hermes-main-writer",
                "content_generation",
                skill,
                json.dumps({"outcome": outcome}, ensure_ascii=False),
                json.dumps({"notes": notes[:300]}, ensure_ascii=False),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
        conn.close()
    except Exception:
        pass


def hermes_write_text(
    project_slug: str,
    skills: list[str],
    agent_role: str,
    user_prompt: str,
    model: str = "hamzad-balanced",
    max_tokens: int = 2400,
    temperature: float = 0.4,
    extra_rules: str = "",
    timeout: int = 90,
) -> str:
    gateway_key = os.environ.get("HAMZAD_GATEWAY_KEY", "")
    sys_prompt = build_hermes_system_prompt(project_slug, skills, agent_role, extra_rules=extra_rules)
    models_to_try = list(dict.fromkeys([model, "hamzad-fast", "hamzad-auto"]))
    last_err = None
    txt = ""
    for m_name in models_to_try:
        payload = {
            "model": m_name,
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        req = urllib.request.Request(
            GATEWAY_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {gateway_key}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
                txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
            if txt:
                break
        except Exception as e:
            last_err = e
            log.warning("Gateway model %s failed (%s), trying next", m_name, e)
    if not txt:
        gem_key = os.environ.get("GEMINI_API_KEY", "")
        if gem_key:
            for g_model in ("gemini-3.8-flash", "gemini-3.5-flash-lite"):
                try:
                    g_req = urllib.request.Request(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{g_model}:generateContent?key={gem_key}",
                        data=json.dumps({
                            "systemInstruction": {"parts": [{"text": sys_prompt}]},
                            "contents": [{"parts": [{"text": user_prompt}]}],
                            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature},
                        }, ensure_ascii=False).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(g_req, timeout=35, context=SSL_CTX) as gr:
                        g_res = json.loads(gr.read().decode("utf-8"))
                    txt = g_res["candidates"][0]["content"]["parts"][0]["text"].strip()
                    if txt:
                        break
                except Exception as ge:
                    last_err = ge
                    log.warning("Gemini model %s failed (%s), trying next", g_model, ge)
    if not txt:
        # Fallback: run the same Hermes Main system+user prompt on Cloudflare Workers AI (@cf/mistralai/mistral-small-3.1-24b-instruct)
        try:
            cf_acc = os.environ.get("CF_ACC", "")
            cf_tok = os.environ.get("CF_TOK", "")
            if cf_acc and cf_tok:
                cf_req = urllib.request.Request(
                    f"https://api.cloudflare.com/client/v4/accounts/{cf_acc}/ai/run/@cf/mistralai/mistral-small-3.1-24b-instruct",
                    data=json.dumps({
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "max_tokens": max_tokens,
                        "temperature": temperature,
                    }, ensure_ascii=False).encode("utf-8"),
                    headers={"Authorization": f"Bearer {cf_tok}", "Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(cf_req, timeout=timeout, context=SSL_CTX) as cr:
                    cf_res = json.loads(cr.read().decode("utf-8"))
                txt = (cf_res.get("result") or {}).get("response", "").strip()
        except Exception as cf_err:
            last_err = cf_err
    if not txt:
        _record_telemetry(project_slug, ",".join(skills[:3]), "LOSS", f"role={agent_role} err={last_err}")
        raise last_err
    _record_telemetry(project_slug, ",".join(skills[:3]), "WIN", f"role={agent_role} chars={len(txt)}")
    return txt


def hermes_write_json(
    project_slug: str,
    skills: list[str],
    agent_role: str,
    user_prompt: str,
    model: str = "hamzad-balanced",
    max_tokens: int = 2400,
    temperature: float = 0.4,
    extra_rules: str = "",
    timeout: int = 90,
) -> dict | None:
    txt = hermes_write_text(
        project_slug=project_slug,
        skills=skills,
        agent_role=agent_role,
        user_prompt=user_prompt,
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        extra_rules=extra_rules,
        timeout=timeout,
    )
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0)) if m else None
