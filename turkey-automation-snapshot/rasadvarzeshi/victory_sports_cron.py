#!/usr/bin/env python3
"""Turkey-native RasadVarzeshi Sports Newsroom (Varzesh3 RSS + Hamzad Gateway + Image Forge -> Iran Proxy Relay)."""
import base64
import json
import logging
import os
import re
import sqlite3
import ssl
import subprocess
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] rasad: %(message)s")
log = logging.getLogger("rasad")

IRAN_HOST = "root@37.32.8.40"
NEWSROOM_API_KEY = "***MASKED***"
CREATE_URL = "https://rasadvarzeshi.com/api/newsroom/posts/create"
LATEST_URL = "https://rasadvarzeshi.com/api/newsroom/posts/latest"
GATEWAY_URL = "http://127.0.0.1:8080/v1/chat/completions"
GATEWAY_KEY = os.environ.get("HAMZAD_GATEWAY_KEY", "")
VENV_PY = "/opt/projects/turkey-automation/.venv/bin/python3"
IMAGE_FORGE = "/opt/projects/hamzad-core/skills/hermes-image-forge/scripts/image_forge.py"
DB_PATH = Path("/opt/projects/turkey-automation/rasadvarzeshi/rasad_newsroom.db")
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

IMPORTANT_SPORTS_TERMS = [
    "پرسپولیس", "استقلال", "سپاهان", "تراکتور", "تیم ملی", "لیگ برتر", "جام حذفی",
    "طارمی", "آزمون", "قایدی", "جهانبخش", "رئال مادرید", "بارسلونا", "منچستر",
    "لیورپول", "آرسنال", "بایرن", "اینتر", "میلان", "یوونتوس", "پاری سن ژرمن",
    "رونالدو", "مسی", "النصر", "الهلال", "والیبال", "کشتی", "لیگ قهرمانان", "نخبگان آسیا",
]
FORBIDDEN_NOISE = ["ائتلاف هم‌آفرینی", "نظام صنفی", "قیمت دلار", "قیمت خودرو", "شعب کشیک", "فال حافظ", "استیضاح", "زندانی سیاسی", "بازداشت"]


def init_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS published (link TEXT PRIMARY KEY, title TEXT, url TEXT, ts TEXT)")
    conn.commit()
    return conn


def iran_curl_get(url: str) -> dict:
    cmd = ["ssh", "-o", "ConnectTimeout=10", IRAN_HOST, f"curl -s -H 'X-Newsroom-API-Key: {NEWSROOM_API_KEY}' '{url}'"]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
    return json.loads(res.stdout) if res.stdout.strip().startswith("{") else {}


def iran_curl_post(url: str, payload: dict) -> dict:
    cmd = ["ssh", "-o", "ConnectTimeout=15", IRAN_HOST, f"curl -s -X POST -H 'Content-Type: application/json' -H 'X-Newsroom-API-Key: {NEWSROOM_API_KEY}' -d @- '{url}'"]
    res = subprocess.run(cmd, input=json.dumps(payload, ensure_ascii=False), capture_output=True, text=True, timeout=45)
    return json.loads(res.stdout) if res.stdout.strip().startswith("{") else {"raw": res.stdout[:300]}


def generate_sports_article(title: str, desc: str) -> dict | None:
    clean_desc = re.sub(r"<[^>]+>", " ", desc).replace("ورزش۳", "").replace("ورزش سه", "")
    prompt = (
        "به عنوان سردبیر ارشد رصد ورزشی، این خبر ورزشی مهم را برای گوگل سرچ و گوگل دیسکاور بازنویسی کن (۳۸۰ تا ۵۵۰ کلمه).\n"
        "خروجی فقط JSON معتبر با کلیدهای title, lead, content_html, category, tags, image_prompt باشد.\n"
        "قوانین: تیتر ۱۰۰٪ سرچ‌محور باشد (نام تیم/ستاره در ابتدا)، از کلیشه‌های AI استفاده نکن، نام هیچ رسانه دیگری نیاور، "
        "content_html دارای پاراگراف پاسخ مستقیم (Direct Answer) و زیرتیتر <h2> باشد. tags حداکثر ۳ تگ فارسی بدون تاریخ باشد.\n"
        "category یکی از این‌ها باشد: فوتبال ایران، فوتبال جهان، والیبال، کشتی، سایر ورزش‌ها.\n"
        "image_prompt یک پرامپت کوتاه انگلیسی عکاسی ورزشی واقعی برای تصویر شاخص باشد.\n\n"
        f"تیتر منبع: {title}\nخلاصه: {clean_desc[:1000]}"
    )
    req = urllib.request.Request(
        GATEWAY_URL,
        data=json.dumps({"model": "hamzad-balanced", "messages": [{"role": "user", "content": prompt}], "max_tokens": 1600, "temperature": 0.4}, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {GATEWAY_KEY}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60, context=SSL_CTX) as r:
        txt = json.loads(r.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0)) if m else None


def forge_image_b64(prompt: str) -> str | None:
    with tempfile.NamedTemporaryFile(suffix=".webp", delete=False) as tmp:
        out_path = tmp.name
    try:
        res = subprocess.run([VENV_PY, IMAGE_FORGE, "generate", "--prompt", prompt, "--aspect", "16:9", "--max-kb", "120", "--out", out_path], capture_output=True, text=True, timeout=60)
        if res.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
            return base64.b64encode(Path(out_path).read_bytes()).decode()
    except Exception as e:
        log.warning("Image forge err: %s", e)
    finally:
        if os.path.exists(out_path):
            os.unlink(out_path)
    return None


def main():
    conn = init_db()
    latest = iran_curl_get(LATEST_URL)
    recent_titles = {p.get("title", "")[:35] for p in latest.get("recent_posts", [])}
    req = urllib.request.Request("https://www.varzesh3.ir/rss/all", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20, context=SSL_CTX) as r:
        root = ET.fromstring(r.read().decode("utf-8", errors="ignore"))
    for item in root.findall(".//item")[:15]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = (item.findtext("description") or "").strip()
        if not title or not link:
            continue
        if any(n in (title + desc) for n in FORBIDDEN_NOISE):
            continue
        if not any(k in (title + desc) for k in IMPORTANT_SPORTS_TERMS):
            continue
        if conn.execute("SELECT 1 FROM published WHERE link=?", (link,)).fetchone() or title[:35] in recent_titles:
            continue
        art = generate_sports_article(title, desc)
        if not art or not art.get("title") or not art.get("content_html"):
            continue
        img_b64 = forge_image_b64(art.get("image_prompt", "Dramatic football stadium match photography, editorial sports journalism"))
        payload = {
            "title": art["title"],
            "lead": art.get("lead", ""),
            "content_html": art["content_html"],
            "category": art.get("category", "فوتبال ایران"),
            "tags": (art.get("tags") or ["فوتبال", "لیگ برتر"])[:3],
        }
        if img_b64:
            payload["image_base64"] = img_b64
        res = iran_curl_post(CREATE_URL, payload)
        if res.get("success"):
            pub_url = res.get("url", "")
            conn.execute("INSERT OR IGNORE INTO published (link, title, url, ts) VALUES (?, ?, ?, ?)", (link, art["title"], pub_url, datetime.now(timezone.utc).isoformat()))
            conn.commit()
            log.info("PUBLISHED via Iran proxy: %s -> %s", art["title"], pub_url)
            return
        else:
            log.warning("Publish failed: %s", res)
            return


if __name__ == "__main__":
    main()
