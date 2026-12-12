#!/usr/bin/env python3
"""Turkey-native Vazeh.com Triboon Keyword-Gap Evergreen Publisher (WP REST API)."""
import base64
import json
import logging
import os
import re
import sqlite3
import ssl
import subprocess
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] fa_vazeh: %(message)s")
log = logging.getLogger("fa_vazeh")

WP_BASE = "https://vazeh.com/wp-json/wp/v2"
WP_USER = "admint"
WP_PASS = "***MASKED***"
TRIBOON_DB = Path("/opt/projects/turkey-automation/memories/triboon_longtail_bank.sqlite3")
GATEWAY_URL = "http://127.0.0.1:8080/v1/chat/completions"
GATEWAY_KEY = os.environ.get("HAMZAD_GATEWAY_KEY", "")
VENV_PY = "/opt/projects/turkey-automation/.venv/bin/python3"
IMAGE_FORGE = "/opt/projects/hamzad-core/skills/hermes-image-forge/scripts/image_forge.py"
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

VAZEH_TOPICS = (
    "01_health_medical",
    "02_tech_software_mobile",
    "04_auto_transport",
    "05_realestate_construction",
    "06_travel_geography",
    "07_education_jobs",
    "08_food_lifestyle",
    "10_legal_gov_services",
)
RED_LINES = ["زندانی سیاسی", "بازداشت", "اعتراضات", "سرکوب", "اوین", "حکم اعدام"]


def wp_headers() -> dict:
    tok = base64.b64encode(f"{WP_USER}:{WP_PASS}".encode()).decode()
    return {"Authorization": f"Basic {tok}", "User-Agent": "VazehTurkeyNewsroom/2.0"}


def already_on_wp(keyword: str) -> bool:
    try:
        q = urllib.parse.quote(keyword[:45])
        req = urllib.request.Request(f"{WP_BASE}/posts?search={q}&per_page=3", headers=wp_headers())
        with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as r:
            return len(json.loads(r.read().decode("utf-8"))) > 0
    except Exception:
        return False


def generate_evergreen(kw: str, topic: str) -> dict | None:
    prompt = (
        f"به عنوان سردبیر ارشد واضح، یک مقاله همیشه‌سبز، کامل و انسانی فارسی (۶۵۰ تا ۹۰۰ کلمه) برای کلمه کلیدی زیر بنویس:\n"
        f"کلمه کلیدی دقیق: «{kw}» (دسته: {topic})\n"
        "خروجی فقط JSON معتبر با کلیدهای title, excerpt, content_html, image_prompt باشد.\n"
        "قوانین:\n"
        "1. عین کلمه کلیدی یا ترکیب طبیعی آن در title (H1) بیاید.\n"
        "2. content_html شامل یک پاراگراف پاسخ مستقیم (Direct Answer) در ابتدا، زیرتیترهای <h2>، مراحل/نکات با <ul>، "
        "یک جدول خلاصه <table> و بخش <h2>پرسش‌های متداول</h2> با ۳ سوال واقعی باشد.\n"
        "3. بدون نام خبرگزاری و بدون کلیشه‌های AI (بی‌شک، شایان ذکر است، در دنیای امروز).\n"
        "4. image_prompt یک پرامپت کوتاه انگلیسی عکاسی مستند مرتبط برای تصویر ۱۶:۹ باشد.\n"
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


def upload_image(prompt: str) -> int | None:
    with tempfile.NamedTemporaryFile(suffix=".webp", delete=False) as tmp:
        out_path = tmp.name
    try:
        res = None
        for q in ("modern office", "technology workspace", "city architecture", "workspace"):
            res = subprocess.run([VENV_PY, IMAGE_FORGE, "stock-remix", "--query", q, "--preset", "editorial-warm", "--aspect", "16:9", "--max-kb", "120", "--out", out_path], capture_output=True, text=True, timeout=60)
            if res.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
                break
        if res.returncode != 0 or not os.path.exists(out_path) or os.path.getsize(out_path) < 1000:
            res = subprocess.run([VENV_PY, IMAGE_FORGE, "generate", "--prompt", prompt, "--aspect", "16:9", "--max-kb", "120", "--out", out_path], capture_output=True, text=True, timeout=60)
        if res.returncode != 0 or not os.path.exists(out_path) or os.path.getsize(out_path) < 1000:
            return None
        hdrs = wp_headers()
        hdrs["Content-Type"] = "image/webp"
        hdrs["Content-Disposition"] = f'attachment; filename="vazeh-{int(datetime.now().timestamp())}.webp"'
        req = urllib.request.Request(f"{WP_BASE}/media", data=Path(out_path).read_bytes(), headers=hdrs, method="POST")
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
            return json.loads(r.read().decode("utf-8")).get("id")
    except Exception as e:
        log.warning("Image upload err: %s", e)
        return None
    finally:
        if os.path.exists(out_path):
            os.unlink(out_path)


def main():
    conn = sqlite3.connect(TRIBOON_DB)
    conn.row_factory = sqlite3.Row
    placeholders = ",".join("?" for _ in VAZEH_TOPICS)
    rows = conn.execute(
        f"SELECT id, keyword, topic_slug FROM keywords WHERE status='unused' AND topic_slug IN ({placeholders}) ORDER BY RANDOM() LIMIT 5",
        VAZEH_TOPICS,
    ).fetchall()
    for row in rows:
        kw = row["keyword"]
        if any(r in kw for r in RED_LINES):
            continue
        if already_on_wp(kw):
            conn.execute("UPDATE keywords SET status='used' WHERE id=?", (row["id"],))
            conn.commit()
            continue
        art = generate_evergreen(kw, row["topic_slug"])
        if not art or not art.get("title") or not art.get("content_html"):
            continue
        if any(r in (art["title"] + art["content_html"]) for r in RED_LINES):
            continue
        media_id = upload_image(art.get("image_prompt", "Clean editorial photography, natural light"))
        payload = {"title": art["title"], "excerpt": art.get("excerpt", ""), "content": art["content_html"], "status": "publish"}
        if media_id:
            payload["featured_media"] = media_id
        hdrs = wp_headers()
        hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(f"{WP_BASE}/posts", data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers=hdrs, method="POST")
        with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
            res = json.loads(r.read().decode("utf-8"))
        conn.execute("UPDATE keywords SET status='used' WHERE id=?", (row["id"],))
        conn.commit()
        log.info("PUBLISHED TRIBOON #%s [%s] kw_id=%s -> %s", res.get("id"), row["topic_slug"], row["id"], res.get("link"))
        return


if __name__ == "__main__":
    main()
