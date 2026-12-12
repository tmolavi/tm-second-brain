#!/usr/bin/env python3
import asyncio
import base64
import ftplib
import hashlib
import io
import json
import os
import re
import time
import urllib.error
import urllib.request
from PIL import Image, ImageOps
import edge_tts

CF_ACC = "405c7a096b6f5af6bd75d8904b0ab53d"
CF_TOK = "***MASKED***"

CDN_FTP_HOST = "79.127.127.59"
CDN_FTP_USER = "dlcdnnegaheirani"
CDN_FTP_PASS = "***MASKED***"
CDN_BASE = "https://cdn.negaheiraniannews.ir"

HOSTDL_FTP_HOST = "h16.hostdl.co"
HOSTDL_FTP_USER = "ivnanews"
HOSTDL_FTP_PASS = "***MASKED***"

SITE_ADD_URL = "https://negaheiraniannews.ir/api/news/add"
LOGO_PATH = "/opt/projects/turkey-automation/negah/ivna_logo.png"
HISTORY_PATH = "/opt/projects/turkey-automation/negah/published_history.json"

RED_LINE_KEYWORDS = [
    "براندازی", "اغتشاش", "شورش", "توهین", "پورن", "شرطبندی", "سایت شرط",
    "کازینو", "قمار", "سکس", "تجاوز", "خودکشی", "ترور", "بمب‌گذاری",
    "سلمان رشدی", "اسرائیل تبلیغ", "موساد استخدام", "تحریک به اعتصاب",
]


def is_safe_topic(text: str) -> bool:
    t = (text or "").strip().lower()
    if not t or len(t) < 6:
        return False
    for kw in RED_LINE_KEYWORDS:
        if kw in t:
            return False
    return True


def load_history() -> dict:
    if os.path.exists(HISTORY_PATH):
        try:
            with open(HISTORY_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"items": {}}


def save_history(hist: dict):
    # Prune entries older than 72 hours
    cutoff = time.time() - 72 * 3600
    hist["items"] = {k: v for k, v in hist.get("items", {}).items() if v.get("ts", 0) >= cutoff}
    with open(HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, indent=2)


def topic_key(text: str) -> str:
    norm = re.sub(r"[\W_]+", "", (text or "").lower())
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()[:16]


def cf_ai(model: str, payload: dict, timeout: int = 60) -> dict:
    req = urllib.request.Request(
        f"https://api.cloudflare.com/client/v4/accounts/{CF_ACC}/ai/run/{model}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {CF_TOK}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def ftp_upload_cdn(remote_dir: str, filename: str, data_bytes: bytes):
    ftp = ftplib.FTP(CDN_FTP_HOST, timeout=20)
    ftp.login(CDN_FTP_USER, CDN_FTP_PASS)
    ftp.set_pasv(True)
    for part in remote_dir.strip("/").split("/"):
        try:
            ftp.cwd(part)
        except Exception:
            ftp.mkd(part)
            ftp.cwd(part)
    ftp.storbinary(f"STOR {filename}", io.BytesIO(data_bytes))
    ftp.quit()


def ftp_upload_hostdl(remote_dir: str, filename: str, data_bytes: bytes):
    ftp = ftplib.FTP_TLS(HOSTDL_FTP_HOST, timeout=20)
    ftp.login(HOSTDL_FTP_USER, HOSTDL_FTP_PASS)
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


async def _make_tts(text: str, out_path: str):
    comm = edge_tts.Communicate(text, "fa-IR-DilaraNeural", rate="+5%")
    await comm.save(out_path)


def generate_unified_article(topic: str, source_summary: str = "", mode: str = "discover") -> dict:
    style_note = (
        "سبک: خبر وایرالی دقیق و پرکشش (غیرکلیک‌بیتی) منطبق با الگوی پربیننده قطره و اصول خبری رسمی ایران."
        if mode == "ghatreh"
        else "سبک: گزارش تحلیلی-کاربردی ویژه Google Discover و سئو، عمیق، خواندنی و کاملاً ساختاریافته."
    )
    prompt = f"""تو دبیر ارشد تحریریه «ایونا (نگاه ایرانیان نیوز)» هستی.
موضوع: {topic}
اطلاعات منبع (در صورت وجود): {source_summary[:1200]}
{style_note}

قوانین بسیار سخت‌گیرانه (خطا غیرمجاز است):
1. رعایت کامل خطوط قرمز جمهوری اسلامی ایران و قانون مطبوعات؛ اگر موضوع به هر شکلی علیه امنیت ملی، مقدسات، وحدت اجتماعی، یا شایعه تاییدنشده یا غیراخلاقی است، مقدار "safe" را false بگذار و متن ننویس.
2. وحدت ۱۰۰٪ موضوعی: روتیتر (head_title)، تیتر (title)، لید (lead)، متن بخش‌ها و پرامپت تصویر (image_prompt) باید دقیقاً درباره یک موضوع و رویداد واحد باشند؛ هیچ بخشی حرف متناقض یا نامربوط نزند.
3. در لید (lead) حتماً عبارت «ایونا (نگاه ایرانیان نیوز)» را بیاور و در همان جمله اول یا دوم خبر را شفاف، دقیق و جذاب شروع کن.
4. هیچ آمار، عدد، تاریخ یا نقل‌قول جعلی نساز؛ اگر عدد قطعی در منبع نیست، به صورت دقیق و اصولی بنویس.

خروجی را فقط به صورت JSON معتبر برگردان با این کلیدها:
- safe: true یا false
- category_id: یکی از اعداد (5=ورزش، 14=اقتصادی، 15=سیاسی، 16=اجتماعی، 17=فرهنگی، 27=سلامت، 13=آشپزی)
- head_title: روتیتر کوتاه ۴ تا ۷ کلمه‌ای هماهنگ با تیتر
- title: تیتر اصلی ۸ تا ۱۵ کلمه، شفاف و جذاب بدون کلیک‌بیت
- slug: اسلاگ فارسی با خط تیره (بدون فاصله و بدون نیم‌فاصله)
- description: خلاصه متا ۱ تا ۲ جمله (حداکثر ۲۲۰ کاراکتر)
- lead: پاراگراف لید ۲ تا ۳ جمله‌ای که حتماً شامل «ایونا (نگاه ایرانیان نیوز)» باشد
- tldr: خلاصه ۳۵ تا ۶۵ کلمه‌ای روان و رادیویی برای ویس‌استوری (بدون علامت عجیب)
- sections: آرایه ۳ تا ۴ بخشی شامل heading (تیتر h2) و paragraphs (آرایه ۲ پاراگراف ۴۰ تا ۷۵ کلمه‌ای)
- faqs: آرایه ۳ تا ۴ سوال متداول با کلیدهای q و a
- image_prompt: پرامپت انگلیسی دقیق و کاملاً منطبق با تیتر برای ساخت عکس سرمقاله ژورنالیستی (بدون متن و بدون واترمارک)
- tags: آرایه ۳ تا ۴ تگ فارسی مرتبط

فقط JSON خام برگردان بدون markdown."""
    try:
        import sys
        sys.path.insert(0, "/opt/projects/turkey-automation")
        from hermes_writer_core import hermes_write_json
        h_res = hermes_write_json(
            project_slug="negaheiraniannews",
            skills=["iranian-media-journalism", "google-discover-newsroom-playbook", "human-persian-copywriter"],
            agent_role="ivna-rep",
            user_prompt=prompt,
            max_tokens=2300,
            temperature=0.35,
        )
        if h_res and h_res.get("title"):
            return h_res
    except Exception:
        pass
    res = cf_ai("@cf/mistralai/mistral-small-3.1-24b-instruct", {
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 2300,
        "temperature": 0.35,
    }, timeout=60)
    raw = res["result"]["response"].strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    m = re.search(r"\{.*\}", raw, flags=re.S)
    if m:
        raw = m.group(0)
    return json.loads(raw)


def generate_discover_webp(image_prompt: str, add_logo: bool = True) -> bytes:
    res = cf_ai("@cf/black-forest-labs/flux-1-schnell", {
        "prompt": image_prompt + ", editorial news photography, realistic, 16:9 composition, no text, no watermark",
        "steps": 4,
    }, timeout=60)
    raw_bytes = base64.b64decode(res["result"]["image"])
    im = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
    if im.size != (1280, 720):
        im = ImageOps.fit(im, (1280, 720), method=Image.Resampling.LANCZOS)
    if add_logo and os.path.exists(LOGO_PATH):
        logo = Image.open(LOGO_PATH).convert("RGBA")
        target_w = 190
        target_h = int(logo.height * (target_w / logo.width))
        logo = logo.resize((target_w, target_h), Image.Resampling.LANCZOS)
        r, g, b, a = logo.split()
        a = a.point(lambda p: int(p * 0.42))
        logo = Image.merge("RGBA", (r, g, b, a))
        im.alpha_composite(logo, dest=(1280 - target_w - 24, 22))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, format="WEBP", quality=82, method=6)
    return buf.getvalue()


def build_html(art: dict, audio_url: str = "") -> str:
    parts = []
    lead_html = art.get("lead", art.get("description", ""))
    lead_html = lead_html.replace(
        "ایونا (نگاه ایرانیان نیوز)",
        '<a href="https://negaheiraniannews.ir/"><strong>ایونا (نگاه ایرانیان نیوز)</strong></a>',
        1,
    )
    if "negaheiraniannews.ir" not in lead_html:
        lead_html = (
            'به گزارش <a href="https://negaheiraniannews.ir/"><strong>ایونا (نگاه ایرانیان نیوز)</strong></a>، '
            + lead_html
        )
    parts.append(f'<p class="ivna-lead"><strong>{lead_html}</strong></p>')

    parts.append('<div class="ivna-tldr" style="background:#f8fafc;border-right:4px solid #0ea5e9;padding:14px 16px;border-radius:8px;margin:14px 0 18px 0;">')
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


def publish_article(topic: str, source_summary: str = "", mode: str = "discover", show_in_rss: int = 0, extra_tags: list = None, with_audio: bool = True, user_id: int = 24) -> dict:
    if not is_safe_topic(topic):
        return {"status": "skipped_unsafe", "topic": topic}

    art = generate_unified_article(topic, source_summary=source_summary, mode=mode)
    if not art.get("safe", False):
        return {"status": "skipped_llm_redline", "topic": topic}

    ts = str(int(time.time()))
    webp_bytes = generate_discover_webp(art["image_prompt"], add_logo=True)
    img_name = f"{mode}_{ts}.webp"
    ftp_upload_hostdl(f"/laravel/storage/app/public/photos/{user_id}", img_name, webp_bytes)
    img_rel = f"storage/photos/{user_id}/{img_name}"

    audio_url = ""
    if with_audio and art.get("tldr"):
        tmp_mp3 = f"/tmp/voice_{ts}.mp3"
        asyncio.run(_make_tts(art["tldr"], tmp_mp3))
        with open(tmp_mp3, "rb") as f:
            mp3_bytes = f.read()
        os.remove(tmp_mp3)
        mp3_name = f"voice_{ts}.mp3"
        ftp_upload_cdn("/www/podcasts/discover", mp3_name, mp3_bytes)
        audio_url = f"{CDN_BASE}/podcasts/discover/{mp3_name}"

    html = build_html(art, audio_url)
    slug = re.sub(r"\s+", "-", art["slug"].strip()).strip("-") + "-" + ts[-4:]
    tags = list(dict.fromkeys((art.get("tags") or []) + (extra_tags or [])))

    cat_id = int(art.get("category_id") or 16)
    if cat_id not in {5, 13, 14, 15, 16, 17, 27}:
        cat_id = 16

    payload = {
        "head_title": art.get("head_title"),
        "title": art["title"],
        "slug": slug,
        "description": art["description"],
        "content": html,
        "image": img_rel,
        "podcast": audio_url or None,
        "category_id": cat_id,
        "user_id": user_id,
        "tags": tags,
        "status": 1,
        "show_in_rss": show_in_rss,
        "show_comments": 1,
        "show_share": 1,
        "show_view_count": 1,
    }
    req = urllib.request.Request(
        SITE_ADD_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        resp = json.loads(r.read().decode("utf-8"))
    resp["slug"] = slug
    resp["image_rel"] = img_rel
    resp["audio_url"] = audio_url
    return resp
