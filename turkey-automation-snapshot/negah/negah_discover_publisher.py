#!/usr/bin/env python3
import asyncio
import base64
import ftplib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from PIL import Image, ImageOps
import edge_tts

CF_ACC = "405c7a096b6f5af6bd75d8904b0ab53d"
CF_TOK = "***MASKED***"

FTP_HOST = "79.127.127.59"
FTP_USER = "dlcdnnegaheirani"
FTP_PASS = "***MASKED***"
CDN_BASE = "https://cdn.negaheiraniannews.ir"

SITE_ADD_URL = "https://negaheiraniannews.ir/api/news/add"


def cf_ai(model, payload, timeout=60):
    req = urllib.request.Request(
        f"https://api.cloudflare.com/client/v4/accounts/{CF_ACC}/ai/run/{model}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {CF_TOK}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def ftp_upload_bytes(remote_dir, filename, data_bytes):
    ftp = ftplib.FTP(FTP_HOST, timeout=20)
    ftp.login(FTP_USER, FTP_PASS)
    ftp.set_pasv(True)
    for part in remote_dir.strip("/").split("/"):
        try:
            ftp.cwd(part)
        except Exception:
            ftp.mkd(part)
            ftp.cwd(part)
    ftp.storbinary(f"STOR {filename}", io.BytesIO(data_bytes))
    ftp.quit()


def ftp_upload_hostdl(remote_dir, filename, data_bytes):
    ftp = ftplib.FTP_TLS("h16.hostdl.co", timeout=20)
    ftp.login("ivnanews", "2ZG41DJEIGBNQLLjv")
    ftp.prot_p()
    ftp.set_pasv(True)
    for part in remote_dir.strip("/").split("/"):
        try:
            ftp.cwd(part)
        except Exception:
            ftp.mkd(part)
            ftp.cwd(part)
    ftp.storbinary(f"STOR {filename}", io.BytesIO(data_bytes))
    ftp.quit()


async def make_tts(text, out_path):
    comm = edge_tts.Communicate(text, "fa-IR-DilaraNeural", rate="+5%")
    await comm.save(out_path)


def generate_article_content(topic):
    prompt = f"""تو سردبیر ارشد سئو و دیسکاور در «ایونا نیوز (نگاه ایرانیان نیوز)» هستی.
درباره موضوع زیر یک مقاله جامع، دقیق، خواندنی و کاملاً کاربردی به فارسی بنویس که استانداردهای Google Discover و GEO (VPA) را رعایت کند:
موضوع: {topic}

خروجی را دقیقاً به صورت JSON معتبر برگردان با این کلیدها:
- title: تیتر جذاب و غیرکلیک‌بیتی بین ۸ تا ۱۴ کلمه
- slug: اسلاگ فارسی با خط تیره (بدون فاصله و بدون نیم‌فاصله)
- description: لید ۲ جمله‌ای واضح و اطلاعات‌محور (حداکثر ۲۲۰ کاراکتر)
- tldr: خلاصه ۳۰ ثانیه‌ای برای ویس‌استوری (بین ۴۵ تا ۷۰ کلمه، روان و رادیویی، بدون علامت عجیب)
- sections: آرایه‌ای از ۴ بخش که هر بخش دارای heading (تیتر h2) و paragraphs (آرایه ۲ تا ۳ پاراگراف ۴۰ تا ۸۰ کلمه‌ای) باشد
- faqs: آرایه‌ای از ۴ سوال متداول با کلیدهای q و a
- image_prompt: پرامپت انگلیسی دقیق و واقع‌گرایانه برای ساخت تصویر ژورنالیستی سرمقاله بدون هیچ متن داخل تصویر
- tags: آرایه‌ای از ۴ تگ فارسی کوتاه

قوانین مهم:
- هیچ عدد یا آمار جعلی نساز؛ اگر دقیق نمی‌دانی به شکل راهنمای عملی و اصولی بنویس.
- در پاراگراف‌ها به جای ضمیر مبهم، نام موضوع را شفاف بیاور.
- فقط JSON خام برگردان بدون markdown fence."""
    res = cf_ai("@cf/mistralai/mistral-small-3.1-24b-instruct", {
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 2200,
        "temperature": 0.4,
    }, timeout=60)
    raw = res["result"]["response"].strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    m = re.search(r"\{.*\}", raw, flags=re.S)
    if m:
        raw = m.group(0)
    return json.loads(raw)


LOGO_PATH = "/opt/projects/turkey-automation/negah/ivna_logo.png"

def generate_discover_webp(image_prompt):
    res = cf_ai("@cf/black-forest-labs/flux-1-schnell", {
        "prompt": image_prompt + ", editorial news photography, high resolution, 16:9 composition, no text, no watermark",
        "steps": 4,
    }, timeout=60)
    raw_bytes = base64.b64decode(res["result"]["image"])
    im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
    if im.size != (1280, 720):
        im = ImageOps.fit(im, (1280, 720), method=Image.Resampling.LANCZOS)
    if os.path.exists(LOGO_PATH):
        logo = Image.open(LOGO_PATH).convert("RGBA")
        target_w = 190
        target_h = int(logo.height * (target_w / logo.width))
        logo = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)
        # Apply subtle high transparency (~42% opacity)
        r, g, b, a = logo.split()
        a = a.point(lambda p: int(p * 0.42))
        logo = Image.merge("RGBA", (r, g, b, a))
        im.alpha_composite(logo, dest=(1280 - target_w - 24, 22))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, format="WEBP", quality=82, method=6)
    return buf.getvalue()


def build_html(art, audio_url):
    parts = []
    parts.append('<div class="ivna-tldr" style="background:#f8fafc;border-right:4px solid #0ea5e9;padding:14px 16px;border-radius:8px;margin-bottom:18px;">')
    parts.append(f'<p style="margin:0 0 8px 0;"><strong>خلاصه ۳۰ ثانیه‌ای:</strong> {art["tldr"]}</p>')
    if audio_url:
        parts.append(
            f'<div style="margin-top:8px;">'
            f'<p style="margin:0 0 6px 0;font-size:13px;color:#334155;"><strong>شنیدن ویس‌استوری خبر:</strong></p>'
            f'<audio controls preload="metadata" style="width:100%;height:38px;">'
            f'<source src="{audio_url}" type="audio/mpeg"></audio></div>'
        )
    parts.append('</div>')

    for sec in art.get("sections", []):
        parts.append(f'<h2>{sec["heading"]}</h2>')
        for p in sec.get("paragraphs", []):
            parts.append(f'<p>{p}</p>')

    faqs = art.get("faqs", [])
    if faqs:
        parts.append('<h2>سوالات متداول</h2>')
        for f in faqs:
            parts.append(f'<h3>{f["q"]}</h3><p>{f["a"]}</p>')
        faq_ld = {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
                for f in faqs
            ],
        }
        parts.append(f'<script type="application/ld+json">{json.dumps(faq_ld, ensure_ascii=False)}</script>')

    if audio_url:
        audio_ld = {
            "@context": "https://schema.org",
            "@type": "AudioObject",
            "name": art["title"],
            "description": art["tldr"],
            "contentUrl": audio_url,
            "encodingFormat": "audio/mpeg",
            "inLanguage": "fa-IR",
        }
        parts.append(f'<script type="application/ld+json">{json.dumps(audio_ld, ensure_ascii=False)}</script>')

    return "\n".join(parts)


def main():
    topic = sys.argv[1] if len(sys.argv) > 1 else "راهنمای کامل مدیریت مصرف برق و گاز خانگی در زمستان ۱۴۰۵ برای جلوگیری از قبض‌های نجومی"
    cat_id = int(sys.argv[2]) if len(sys.argv) > 2 else 16
    user_id = int(sys.argv[3]) if len(sys.argv) > 3 and len(sys.argv[3]) > 0 else 24

    print("1. Generating article JSON via Qwen3...")
    art = generate_article_content(topic)
    ts = str(int(time.time()))

    print("2. Generating 1280x720 WebP via FLUX-1-Schnell...")
    webp_bytes = generate_discover_webp(art["image_prompt"])
    img_name = f"discover_{ts}.webp"
    ftp_upload_bytes("/www/photos/discover", img_name, webp_bytes)
    ftp_upload_hostdl(f"/laravel/storage/app/public/photos/{user_id}", img_name, webp_bytes)
    img_rel_path = f"storage/photos/{user_id}/{img_name}"
    img_url = f"https://negaheiraniannews.ir/{img_rel_path}"
    print(f"   Uploaded image ({len(webp_bytes)} bytes): {img_url}")

    print("3. Generating Persian Voice Story (fa-IR-DilaraNeural)...")
    tmp_mp3 = f"/tmp/voice_{ts}.mp3"
    asyncio.run(make_tts(art["tldr"], tmp_mp3))
    with open(tmp_mp3, "rb") as f:
        mp3_bytes = f.read()
    os.remove(tmp_mp3)
    mp3_name = f"voice_{ts}.mp3"
    ftp_upload_bytes("/www/podcasts/discover", mp3_name, mp3_bytes)
    audio_url = f"{CDN_BASE}/podcasts/discover/{mp3_name}"
    print(f"   Uploaded audio ({len(mp3_bytes)} bytes): {audio_url}")

    html = build_html(art, audio_url)
    slug = re.sub(r"\s+", "-", art["slug"].strip()).strip("-") + "-" + ts[-4:]
    payload = {
        "title": art["title"],
        "slug": slug,
        "description": art["description"],
        "content": html,
        "image": img_rel_path,
        "podcast": audio_url,
        "category_id": cat_id,
        "user_id": user_id,
        "tags": list(dict.fromkeys(art.get("tags", []) + ["جدید امروز"])),
        "status": 1,
        "show_in_rss": 0,
        "show_comments": 1,
        "show_share": 1,
        "show_view_count": 1,
    }
    print("4. Publishing to negaheiraniannews.ir/api/news/add (show_in_rss=0)...")
    req = urllib.request.Request(
        SITE_ADD_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            resp = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print("HTTP ERROR:", e.code, e.read().decode("utf-8", errors="replace"))
        sys.exit(1)
    print("PUBLISH RESPONSE:", json.dumps(resp, ensure_ascii=False))
    print("ARTICLE_URL: https://negaheiraniannews.ir/" + slug)
    print("IMAGE_URL:", img_url)
    print("AUDIO_URL:", audio_url)


if __name__ == "__main__":
    main()
