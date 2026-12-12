#!/usr/bin/env python3
"""Turkey-native FutureInnovateTech.com Keyword-Bank SEO/GEO Publisher (no RSS)."""
import json
import logging
import os
import re
import sqlite3
import ssl
import subprocess
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] futuretech: %(message)s")
log = logging.getLogger("futuretech")

SITE_BASE = "https://futureinnovatetech.com"
ENV_PATH = Path("/opt/projects/turkey-automation/futureinnovatetech/.env.server")
KW_DB = Path("/opt/projects/turkey-automation/futureinnovatetech/futureinnovatetech_keywords.sqlite3")
GATEWAY_URL = "http://127.0.0.1:8080/v1/chat/completions"
GATEWAY_KEY = os.environ.get("HAMZAD_GATEWAY_KEY", "")
VENV_PY = "/opt/projects/turkey-automation/.venv/bin/python3"
IMAGE_FORGE = "/opt/projects/hamzad-core/skills/hermes-image-forge/scripts/image_forge.py"
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE


def load_token() -> str:
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        if line.startswith("HERMES_API_TOKEN="***MASKED***"=", 1)[1].strip()
    raise RuntimeError("HERMES_API_TOKEN missing")


def api_req(path: str, token: str, payload: dict | None = None) -> dict:
    hdrs = {"Authorization": f"Bearer {token}", "Accept": "application/json", "User-Agent": "FutureTechNewsroom/2.0"}
    data = None
    method = "GET"
    if payload is not None:
        hdrs["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        method = "POST"
    req = urllib.request.Request(f"{SITE_BASE}/api/v1/internal{path}", data=data, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return json.loads(r.read().decode("utf-8"))


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:75].strip("-")


def pick_next_keyword(conn: sqlite3.Connection) -> sqlite3.Row | None:
    conn.row_factory = sqlite3.Row
    last = conn.execute("SELECT platform FROM keywords WHERE status='published' ORDER BY published_at DESC LIMIT 1").fetchone()
    last_plat = last["platform"] if last else ""
    order = ["instagram", "telegram", "facebook"]
    if last_plat in order:
        idx = (order.index(last_plat) + 1) % len(order)
        order = order[idx:] + order[:idx]
    for plat in order:
        row = conn.execute(
            "SELECT * FROM keywords WHERE status='unused' AND platform=? ORDER BY difficulty_tier ASC, priority_score DESC, id ASC LIMIT 1",
            (plat,),
        ).fetchone()
        if row:
            return row
    return conn.execute("SELECT * FROM keywords WHERE status='unused' ORDER BY difficulty_tier ASC, priority_score DESC, id ASC LIMIT 1").fetchone()


def generate_article(kw_row: sqlite3.Row) -> dict | None:
    kw = kw_row["keyword"]
    plat = kw_row["platform"]
    pillar = kw_row["pillar_slug"]
    intent = kw_row["intent"]
    prompt = (
        f"Write an original, authoritative English guide (550-750 words) for FutureInnovateTech.com targeting the exact keyword: '{kw}'.\n"
        f"Platform: {plat} | Pillar: {pillar} | Intent: {intent}\n"
        "Return ONLY valid JSON with keys: title, direct_answer, body, tags, image_prompt, image_alt.\n"
        "Rules:\n"
        "1. title: clear, natural H1 title containing the core target keyword (no pipes '|', no clickbait).\n"
        "2. direct_answer: 40-60 word zero-fluff answer directly answering the query.\n"
        "3. body: clean HTML starting with <h2> sections, actionable numbered steps, a concise HTML comparison/summary <table>, "
        f"an internal link to <a href='https://futureinnovatetech.com/topic/{plat}'>{plat.title()} guides</a>, and a 3-question <h2>Frequently Asked Questions</h2> section. Zero AI fluff.\n"
        "4. tags: list of 2-3 concise English tags (always include the platform name).\n"
        "5. image_prompt: realistic editorial photography prompt (16:9) representing the topic.\n"
    )
    req = urllib.request.Request(
        GATEWAY_URL,
        data=json.dumps({"model": "hamzad-balanced", "messages": [{"role": "user", "content": prompt}], "max_tokens": 2200, "temperature": 0.4}, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {GATEWAY_KEY}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=75, context=SSL_CTX) as r:
        txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0)) if m else None


def upload_image(prompt: str, slug_id: str, token: str) -> str | None:
    with tempfile.NamedTemporaryFile(suffix=".webp", delete=False) as tmp:
        out_path = tmp.name
    try:
        res = None
        for q in ("laptop workspace", "smartphone technology", "social media", "digital office"):
            res = subprocess.run([VENV_PY, IMAGE_FORGE, "stock-remix", "--query", q, "--preset", "tech-cool", "--aspect", "16:9", "--max-kb", "120", "--out", out_path], capture_output=True, text=True, timeout=60)
            if res.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
                break
        if res is None or res.returncode != 0 or not os.path.exists(out_path) or os.path.getsize(out_path) < 1000:
            res = subprocess.run([VENV_PY, IMAGE_FORGE, "generate", "--prompt", prompt, "--aspect", "16:9", "--max-kb", "120", "--out", out_path], capture_output=True, text=True, timeout=60)
        if res.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
            try:
                up = subprocess.run(["curl", "-fsS", "-X", "POST", f"{SITE_BASE}/api/v1/internal/media", "-H", f"Authorization: Bearer {token}", "-F", f"image=@{out_path}", "-F", f"slug={slug_id}"], check=True, capture_output=True, text=True, timeout=45)
                return (json.loads(up.stdout).get("data") or {}).get("url")
            except Exception as direct_err:
                log.warning("Direct media upload failed (%s), trying Iran proxy fallback", direct_err)
                b64_cmd = ["ssh", "-o", "ConnectTimeout=10", "root@37.32.8.40", f"base64 -d > /tmp/{slug_id}.webp && curl -fsS -X POST {SITE_BASE}/api/v1/internal/media -H 'Authorization: Bearer {token}' -F 'image=@/tmp/{slug_id}.webp' -F 'slug={slug_id}' && rm -f /tmp/{slug_id}.webp"]
                import base64
                up = subprocess.run(b64_cmd, input=base64.b64encode(Path(out_path).read_bytes()).decode(), check=True, capture_output=True, text=True, timeout=60)
                return (json.loads(up.stdout).get("data") or {}).get("url")
        else:
            log.warning("image_forge failed: rc=%s stderr=%s", res.returncode if res else None, (res.stderr or "")[:200] if res else "")
    except Exception as e:
        log.warning("Image upload err: %s", e)
    finally:
        if os.path.exists(out_path):
            os.unlink(out_path)
    return None


def main():
    token = load_token()
    conn = sqlite3.connect(KW_DB)
    kw_row = pick_next_keyword(conn)
    if not kw_row:
        log.info("No unused keywords left.")
        return
    kw = kw_row["keyword"]
    slug = slugify(kw)
    art = generate_article(kw_row)
    if not art or not art.get("title") or not art.get("body"):
        log.warning("LLM generation failed for kw_id=%s", kw_row["id"])
        return
    img_url = upload_image(art.get("image_prompt", f"Editorial digital creator workspace for {kw_row['platform']} strategy, natural light"), slug, token)
    if not img_url:
        log.warning("Image upload failed for kw_id=%s", kw_row["id"])
        return
    tags = list(dict.fromkeys([kw_row["platform"]] + (art.get("tags") or [])))[:3]
    payload = {
        "title": art["title"],
        "slug": slug,
        "direct_answer": art.get("direct_answer", "")[:900],
        "body": art["body"],
        "category_slug": kw_row["pillar_slug"] or "how-to-fixes",
        "author_slug": kw_row["author_slug"] or "ethan-mercer",
        "content_type": "analysis",
        "status": "published",
        "featured_image_url": img_url,
        "featured_image_alt": art.get("image_alt", art["title"]),
        "tags": tags,
    }
    res = api_req("/articles", token, payload)
    data = res.get("data") or {}
    pub_url = data.get("url", "")
    art_id = data.get("id")
    conn.execute(
        "UPDATE keywords SET status='published', article_id=?, published_url=?, published_at=? WHERE id=?",
        (art_id, pub_url, datetime.now(timezone.utc).isoformat(), kw_row["id"]),
    )
    conn.commit()
    log.info("PUBLISHED [%s/%s] kw_id=%s '%s' -> %s", kw_row["platform"], kw_row["author_slug"], kw_row["id"], art["title"], pub_url)


if __name__ == "__main__":
    main()
