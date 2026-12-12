#!/usr/bin/env python3
"""Turkey-native TahavolEghtesadi Economic Keyword-Gap Publisher (triboon_longtail_bank -> 03_finance_banking_gold)."""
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

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] tahavol_econ: %(message)s")
log = logging.getLogger("tahavol_econ")

SITE_BASE = "https://tahavoleghtesadi.com"
ENV_PATH = Path("/opt/projects/turkey-automation/tahavoleghtesadi/.env.server")
TRIBOON_DB = Path("/opt/projects/turkey-automation/memories/triboon_longtail_bank.sqlite3")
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
    hdrs = {"Authorization": f"Bearer {token}", "Accept": "application/json", "User-Agent": "TahavolEcon/1.0"}
    data = None
    method = "GET"
    if payload is not None:
        hdrs["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        method = "POST"
    req = urllib.request.Request(f"{SITE_BASE}/api/v1/internal{path}", data=data, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=30, context=SSL_CTX) as r:
        return json.loads(r.read().decode("utf-8"))


def generate_econ_article(kw: str) -> dict | None:
    prompt = (
        f"به عنوان سردبیر ارشد تحول اقتصادی، یک راهنمای کامل، دقیق و کاربردی فارسی (۶۵۰ تا ۹۰۰ کلمه) برای کلمه کلیدی زیر بنویس:\n"
        f"کلمه کلیدی دقیق: «{kw}»\n"
        "خروجی فقط JSON معتبر با کلیدهای title, direct_answer, body, tags, image_prompt باشد.\n"
        "قوانین:\n"
        "1. عین کلمه کلیدی یا ترکیب طبیعی آن در title (تیتر H1) بیاید.\n"
        "2. direct_answer: یک پاسخ مستقیم ۴۵ تا ۶۵ کلمه‌ای شفاف و بدون مقدمه.\n"
        "3. body: HTML تمیز با زیرتیترهای <h2>، مراحل عملی، جدول مقایسه <table> و ۳ پرسش متداول در انتها. "
        "هیچ نام خبرگزاری یا کلیشه AI (بی‌شک، شایان ذکر است، در دنیای امروز) نیاور.\n"
        "4. tags: حداکثر ۳ تگ فارسی مرتبط (بدون تاریخ روز).\n"
        "5. image_prompt: پرامپت کوتاه انگلیسی عکاسی مستند اقتصادی/بانکی/بازار مالی برای تصویر ۱۶:۹.\n"
    )
    req = urllib.request.Request(
        GATEWAY_URL,
        data=json.dumps({"model": "hamzad-balanced", "messages": [{"role": "user", "content": prompt}], "max_tokens": 2400, "temperature": 0.4}, ensure_ascii=False).encode("utf-8"),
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
        for q in ("gold coins", "stock market", "banking office", "finance chart"):
            res = subprocess.run([VENV_PY, IMAGE_FORGE, "stock-remix", "--query", q, "--preset", "editorial-warm", "--aspect", "16:9", "--max-kb", "120", "--out", out_path], capture_output=True, text=True, timeout=60)
            if res.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
                break
        if res.returncode != 0 or not os.path.exists(out_path) or os.path.getsize(out_path) < 1000:
            res = subprocess.run([VENV_PY, IMAGE_FORGE, "generate", "--prompt", prompt, "--aspect", "16:9", "--max-kb", "120", "--out", out_path], capture_output=True, text=True, timeout=60)
        if res.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
            up = subprocess.run(["curl", "-sS", "-X", "POST", f"{SITE_BASE}/api/v1/internal/media", "-H", f"Authorization: Bearer {token}", "-F", f"image=@{out_path}", "-F", f"slug={slug_id}"], check=True, capture_output=True, text=True, timeout=45)
            return (json.loads(up.stdout).get("data") or {}).get("url")
    except Exception as e:
        log.warning("Image err: %s", e)
    finally:
        if os.path.exists(out_path):
            os.unlink(out_path)
    return None


def main():
    token = load_token()
    conn = sqlite3.connect(TRIBOON_DB)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT id, keyword FROM keywords WHERE status='unused' AND topic_slug='03_finance_banking_gold' AND keyword NOT LIKE '%بیمه%' ORDER BY id ASC LIMIT 1"
    ).fetchone()
    if not row:
        log.info("No unused economic keywords left.")
        return
    kw = row["keyword"]
    art = generate_econ_article(kw)
    if not art or not art.get("title") or not art.get("body"):
        log.warning("Generation failed for kw_id=%s", row["id"])
        return
    img_url = upload_image(art.get("image_prompt", "Modern financial district and banking analysts office, documentary photography"), f"econ-{row['id']}", token)
    if not img_url:
        log.warning("Image failed for kw_id=%s", row["id"])
        return
    payload = {
        "title": art["title"],
        "direct_answer": art.get("direct_answer", "")[:950],
        "body": art["body"],
        "category_slug": "tax-finance",
        "author_slug": "mahan-radmehr",
        "content_type": "analysis",
        "status": "published",
        "featured_image_url": img_url,
        "featured_image_alt": f"{art['title']} - تحول اقتصادی",
        "tags": (art.get("tags") or ["اقتصاد", "بانکداری"])[:3],
    }
    res = api_req("/articles", token, payload)
    pub_url = (res.get("data") or {}).get("url", "")
    conn.execute("UPDATE keywords SET status='used' WHERE id=?", (row["id"],))
    conn.commit()
    log.info("PUBLISHED ECON kw_id=%s '%s' -> %s", row["id"], art["title"], pub_url)


if __name__ == "__main__":
    main()
