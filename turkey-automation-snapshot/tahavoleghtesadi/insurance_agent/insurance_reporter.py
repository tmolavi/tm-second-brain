#!/usr/bin/env python3
"""
ماهان رادمهر — خبرنگار هوشمند و تخصصی بیمه تحول اقتصادی
Modes:
  --mode monitor : رصد لحظه‌ای اخبار سایت شرکت‌های بیمه مجاز و بازنویسی به سبک تحول اقتصادی
  --mode tribun  : پاسخ به سوالات پرتکرار مردم از بانک تریبون + تولید لیست‌های مقایسه‌ای
  --mode study   : مطالعه مستمر آیین‌نامه‌ها و اخبار بیمه مرکزی (centinsur.ir) و سندیکا (sbi.ir)
  --mode all     : اجرای ترکیبی مطالعه + رصد اخبار + پاسخ به تریبون
"""

import argparse
import hashlib
import html as html_mod
import json
import os
import re
import sqlite3
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REGISTRY_PATH = BASE_DIR / "insurers_registry.json"
STATE_DB = BASE_DIR / "reporter_state.sqlite3"
KNOWLEDGE_PATH = BASE_DIR / "reporter_knowledge.md"
TRIBOON_DB = Path("/opt/projects/turkey-automation/memories/triboon_longtail_bank.sqlite3")
ENV_PATH = BASE_DIR.parent / ".env.server"

SITE_BASE = "https://tahavoleghtesadi.com"
LLM_URL = "http://127.0.0.1:8080/v1/chat/completions"
AUTHOR_SLUG = "mahan-radmehr"


def load_token() -> str:
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        if line.startswith("HERMES_API_TOKEN="***MASKED***"=", 1)[1].strip()
    raise RuntimeError("HERMES_API_TOKEN not found in .env.server")


def init_state_db() -> sqlite3.Connection:
    conn = sqlite3.connect(STATE_DB)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS seen_news (
            url TEXT PRIMARY KEY,
            insurer_slug TEXT,
            title TEXT,
            published_url TEXT,
            seen_at TEXT
        )
        """
    )
    conn.commit()
    return conn


def http_get(url: str, timeout: int = 15, headers: dict | None = None) -> str:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    hdrs = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36",
        "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
    }
    if headers:
        hdrs.update(headers)
    safe_url = url if url.isascii() else urllib.parse.quote(url, safe=":/?&=%#@+,;[]")
    req = urllib.request.Request(safe_url, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception:
        # Fallback via Iran proxy for geo-blocked / slow Iranian insurer sites
        import subprocess, shlex
        ua = hdrs["User-Agent"]
        cmd = ["ssh", "-o", "ConnectTimeout=8", "root@37.32.8.40", f"curl -skL --max-time {timeout} -A {shlex.quote(ua)} {shlex.quote(safe_url)}"]
        res = subprocess.run(cmd, capture_output=True, timeout=timeout + 10)
        if res.returncode == 0 and res.stdout:
            return res.stdout.decode("utf-8", errors="ignore")
        raise


def api_request(path: str, token: str, payload: dict | None = None) -> dict:
    hdrs = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "User-Agent": "TahavolInsuranceReporter/1.0",
    }
    data = None
    method = "GET"
    if payload is not None:
        hdrs["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        method = "POST"
    req = urllib.request.Request(f"{SITE_BASE}/api/v1/internal{path}", data=data, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_llm(system_prompt: str, user_prompt: str, model: str = "hamzad-balanced") -> str:
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.4,
        "max_tokens": 2400,
    }
    req = urllib.request.Request(
        LLM_URL,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('HAMZAD_GATEWAY_KEY', '')}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        return res["choices"][0]["message"]["content"].strip()


def strip_html(raw: str) -> str:
    raw = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    text = html_mod.unescape(re.sub(r"<[^>]+>", " ", raw))
    return re.sub(r"\s+", " ", text).strip()


IMAGE_FORGE = Path("/opt/projects/hamzad-core/skills/hermes-image-forge/scripts/image_forge.py")


def _topic_image_query(title: str) -> tuple[str, str]:
    t = title
    if any(k in t for k in ("دندان", "دندانپزشک")):
        return "dentist dental clinic", "Candid documentary photograph inside a modern dental clinic, dentist examining patient records in soft natural lighting, shot on 35mm f/2.0"
    if any(k in t for k in ("سونوگرافی", "تصویربرداری", "رادیولوژی")):
        return "medical ultrasound", "Candid documentary photograph inside a modern diagnostic ultrasound and radiology clinic, clean clinical lighting, shot on 35mm f/2.0"
    if any(k in t for k in ("عینک", "چشم")):
        return "optician eyeglasses shop", "Candid documentary photograph inside a modern optometry and eyewear clinic, eyeglasses display in natural lighting, shot on 35mm f/2.0"
    if any(k in t for k in ("فیزیوتراپی",)):
        return "physical therapy clinic", "Candid documentary photograph inside a modern physiotherapy rehabilitation clinic, natural lighting, shot on 35mm f/2.0"
    if any(k in t for k in ("بیمارستان", "درمان")):
        return "modern hospital building", "Candid architectural and editorial photograph of a modern hospital medical center in daylight, shot on 35mm f/2.8"
    if any(k in t for k in ("خودرو", "ماشین", "تصادف", "بدنه", "ثالث")):
        return "modern car driving city", "Candid documentary photograph of modern sedan cars driving on a sunlit urban highway, shot on 50mm f/2.0"
    return "business finance office", "Candid documentary photograph of financial and insurance analysts reviewing documents in a modern sunlit office, shot on 35mm f/2.0"


def prepare_and_upload_image(token: str, title: str) -> tuple[str, str]:
    slug_id = "ins-" + hashlib.sha1(title.encode("utf-8")).hexdigest()[:10]
    out_path = Path(f"/tmp/{slug_id}.webp")
    stock_q, gen_prompt = _topic_image_query(title)

    if not out_path.exists():
        r = subprocess.run(
            ["/opt/projects/turkey-automation/.venv/bin/python3", str(IMAGE_FORGE), "stock-remix", "--query", stock_q, "--preset", "tech-cool", "--aspect", "16:9", "--max-kb", "120", "--out", str(out_path)],
            capture_output=True, text=True, timeout=60,
        )
        if r.returncode != 0 or not out_path.exists():
            subprocess.run(
                ["/opt/projects/turkey-automation/.venv/bin/python3", str(IMAGE_FORGE), "generate", "--prompt", gen_prompt, "--aspect", "16:9", "--max-kb", "120", "--out", str(out_path)],
                check=True, capture_output=True, text=True, timeout=90,
            )

    up = subprocess.run(
        ["curl", "-sS", "-X", "POST", f"{SITE_BASE}/api/v1/internal/media", "-H", f"Authorization: Bearer {token}", "-F", f"image=@{out_path}", "-F", f"slug={slug_id}"],
        check=True, capture_output=True, text=True, timeout=45,
    )
    res = json.loads(up.stdout)
    url = res["data"]["url"]
    return url, f"{title} - تحول اقتصادی"


def extract_news_candidates(page_url: str, html_text: str) -> list[dict]:
    base_netloc = urllib.parse.urlparse(page_url).netloc
    candidates = []
    seen = set()
    for href, inner in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html_text, re.S | re.I):
        title = strip_html(inner)
        if len(title) < 22 or len(title) > 180:
            continue
        if any(bad in title for bad in ["ورود", "ثبت نام", "تماس با ما", "درباره ما", "ادامه مطلب", "بیشتر بخوانید", "منو", "جستجو"]):
            continue
        full_url = urllib.parse.urljoin(page_url, href)
        parsed = urllib.parse.urlparse(full_url)
        if parsed.netloc != base_netloc or full_url == page_url:
            continue
        if not any(k in full_url.lower() for k in ["news", "akhbar", "content", "article", "post", "detail", "/fa/"]):
            continue
        if full_url in seen:
            continue
        seen.add(full_url)
        candidates.append({"title": title, "url": full_url})
    return candidates[:8]


def extract_article_text(html_text: str) -> str:
    # Prefer <article> or <main> if present
    m = re.search(r"<article[^>]*>(.*?)</article>", html_text, re.S | re.I)
    if not m:
        m = re.search(r"<main[^>]*>(.*?)</main>", html_text, re.S | re.I)
    chunk = m.group(1) if m else html_text
    paragraphs = [strip_html(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", chunk, re.S | re.I)]
    paragraphs = [p for p in paragraphs if len(p) > 35]
    if paragraphs:
        return "\n\n".join(paragraphs[:14])[:4500]
    return strip_html(chunk)[:3500]


def parse_json_response(raw: str) -> dict:
    raw = raw.encode("utf-8", "ignore").decode("utf-8")
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.M)
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise ValueError("LLM did not return valid JSON")
    return json.loads(m.group(0), strict=False)


def load_knowledge_snippet() -> str:
    if KNOWLEDGE_PATH.exists():
        return KNOWLEDGE_PATH.read_text(encoding="utf-8")[-2000:]
    return ""


def run_study() -> None:
    sources = [
        ("بیمه مرکزی ج.ا.ا", "https://centinsur.ir/fa-IR/DouranPortal/4935/page/%D9%85%D9%88%D8%B3%D8%B3%D8%A7%D8%AA-%D8%A8%DB%8C%D9%85%D9%87"),
        ("سندیکای بیمه‌گران ایران", "https://sbi.ir"),
    ]
    collected = []
    for label, url in sources:
        try:
            body = http_get(url, timeout=15)
            txt = strip_html(body)[:2500]
            collected.append(f"### {label}\n{txt}")
        except Exception as e:
            print(f"[study] skip {label}: {e}")

    if not collected:
        return

    sys_p = "تو ماهان رادمهر، خبرنگار تخصصی بیمه تحول اقتصادی هستی. نکات کلیدی، مصوبات جدید و تحولات صنعت بیمه را در ۵ بولت دقیق و کاربردی به فارسی خلاصه کن."
    summary = call_llm(sys_p, "\n\n".join(collected))
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    entry = f"\n## یادداشت مطالعه ({stamp})\n{summary}\n"
    with KNOWLEDGE_PATH.open("a", encoding="utf-8") as f:
        f.write(entry)
    print(f"[study] updated {KNOWLEDGE_PATH}")


def run_monitor(token: str, max_posts: int, dry_run: bool) -> int:
    conn = init_state_db()
    insurers = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

    # Fetch existing live insurance articles for deduplication
    recent = api_request("/articles?category_slug=insurance&limit=100", token)
    live_titles = {a["title"].strip() for a in recent["data"]["articles"]}
    live_sources = {a.get("source_url") for a in recent["data"]["articles"] if a.get("source_url")}

    knowledge = load_knowledge_snippet()
    published = 0

    for ins in insurers:
        if published >= max_posts:
            break
        news_url = ins.get("news_url")
        if not news_url or not ins.get("reachable"):
            continue

        try:
            listing_html = http_get(news_url, timeout=12)
        except Exception as e:
            print(f"[monitor] {ins['name']} fetch err: {e}")
            continue

        candidates = extract_news_candidates(news_url, listing_html)
        for cand in candidates:
            if published >= max_posts:
                break
            url = cand["url"]
            if url in live_sources or conn.execute("SELECT 1 FROM seen_news WHERE url=?", (url,)).fetchone():
                continue

            try:
                art_html = http_get(url, timeout=12)
                raw_text = extract_article_text(art_html)
                if len(raw_text) < 180:
                    conn.execute(
                        "INSERT OR IGNORE INTO seen_news(url, insurer_slug, title, seen_at) VALUES (?, ?, ?, ?)",
                        (url, ins["slug"], cand["title"], datetime.now(timezone.utc).isoformat()),
                    )
                    conn.commit()
                    continue

                sys_prompt = (
                    "تو «ماهان رادمهر»، خبرنگار تخصصی بیمه در پایگاه خبری «تحول اقتصادی» هستی.\n"
                    "خبر زیر را از سایت رسمی شرکت بیمه بخوان و به زبان تحلیلی، دقیق، شفاف و حرفه‌ای تحول اقتصادی بازنویسی کن.\n"
                    "قوانین:\n"
                    "1. کپی‌برداری ممنوع؛ متن باید کاملاً بازنویسی و با زاویه دید اقتصادی/بیمه‌ای تنظیم شود.\n"
                    "2. فقط JSON معتبر برگردان با کلیدهای: title (تیتر خبری جذاب حداکثر 95 کاراکتر), "
                    "subtitle (روتیتر کوتاه), summary (لید 2 جمله‌ای), direct_answer (پاسخ کوتاه و نکته کلیدی خبر), "
                    "body (متن کامل با زیرتیترهای ## و حداقل 4 پاراگراف تحلیلی؛ در صورت وجود آمار یا مقایسه، جدول مارک‌داون هم بگذار), "
                    "extra_tags (آرایه حداکثر 2 برچسب مرتبط غیر از نام شرکت بیمه).\n"
                    f"دانش پس‌زمینه اخیر:\n{knowledge[:800]}"
                )
                user_prompt = f"شرکت بیمه: {ins['name']}\nتیتر اصلی: {cand['title']}\nلینک منبع: {url}\n\nمتن منبع:\n{raw_text}"
                llm_out = parse_json_response(call_llm(sys_prompt, user_prompt))

                if llm_out["title"].strip() in live_titles:
                    continue

                tags = [ins["name"]] + [t for t in llm_out.get("extra_tags", []) if t != ins["name"]][:2]
                img_url, img_alt = prepare_and_upload_image(token, llm_out["title"][:250])
                payload = {
                    "title": llm_out["title"][:250],
                    "subtitle": llm_out.get("subtitle", f"گزارش اختصاصی تحول اقتصادی از {ins['name']}")[:250],
                    "summary": llm_out.get("summary", "")[:950],
                    "direct_answer": llm_out.get("direct_answer", "")[:950],
                    "body": llm_out["body"],
                    "category_slug": "insurance",
                    "author_slug": AUTHOR_SLUG,
                    "source_url": url,
                    "content_type": "news",
                    "status": "published",
                    "featured_image_url": img_url,
                    "featured_image_alt": img_alt,
                    "tags": tags,
                }

                if dry_run:
                    print(f"[DRY-RUN][monitor] {ins['name']} -> {payload['title']} | tags={tags}")
                    published += 1
                    continue

                res = api_request("/articles", token, payload)
                pub_url = res["data"]["url"]
                conn.execute(
                    "INSERT OR REPLACE INTO seen_news(url, insurer_slug, title, published_url, seen_at) VALUES (?, ?, ?, ?, ?)",
                    (url, ins["slug"], payload["title"], pub_url, datetime.now(timezone.utc).isoformat()),
                )
                conn.commit()
                live_titles.add(payload["title"])
                live_sources.add(url)
                published += 1
                print(f"[monitor] PUBLISHED ({ins['name']}): {payload['title']} -> {pub_url}")
            except Exception as e:
                print(f"[monitor] item err ({ins['name']} {url}): {e}")

    conn.close()
    return published


def run_tribun(token: str, max_posts: int, dry_run: bool) -> int:
    if not TRIBOON_DB.exists():
        print(f"[tribun] DB not found: {TRIBOON_DB}")
        return 0

    tconn = sqlite3.connect(TRIBOON_DB)
    tconn.row_factory = sqlite3.Row
    rows = tconn.execute(
        """
        SELECT id, keyword, intent, topic_slug
        FROM keywords
        WHERE status = 'unused'
          AND keyword LIKE '%بیمه%'
          AND (
            intent = 'Comparison_Decision'
            OR keyword LIKE '%کدام%'
            OR keyword LIKE '%مقایسه%'
            OR keyword LIKE '%طرف قرارداد%'
            OR keyword LIKE '%تفاوت%'
            OR keyword LIKE '%شرایط%'
          )
        ORDER BY CASE WHEN intent = 'Comparison_Decision' THEN 0 ELSE 1 END, id ASC
        LIMIT ?
        """,
        (max_posts * 3,),
    ).fetchall()

    insurers = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    insurer_names = [i["name"] for i in insurers]
    knowledge = load_knowledge_snippet()
    published = 0

    for row in rows:
        if published >= max_posts:
            break
        kw = row["keyword"]
        matched_insurer = next((name for name in insurer_names if name in kw), None)

        sys_prompt = (
            "تو «ماهان رادمهر»، خبرنگار و تحلیلگر تخصصی بیمه در «تحول اقتصادی» هستی.\n"
            "برای پرسش/جستجوی واقعی کاربر از بانک تریبون یک راهنمای کامل، دقیق و کاربردی بنویس.\n"
            "الزامات:\n"
            "1. حتماً یک «پاسخ مستقیم و کوتاه» در ابتدا بده (بدون تکرار عین جمله در خلاصه).\n"
            "2. حداقل ۵۰۰ تا ۸۰۰ کلمه محتوای کامل، کاربردی و پاسخ‌گوی دقیق به نیت جستجوی کاربر بنویس؛ هرگز متن کوتاه زیر ۵۰۰ کلمه تحویل نده.\n"
            "3. حتماً یک **جدول مقایسه‌ای (لیست مقایسه‌ای)** با مارک‌داون داخل متن قرار بده.\n"
            "4. نگارش فارسی استاندارد و انسانی بدون کلیشه‌های AI («در دنیای امروز»، «شایان ذکر است»، «بی‌شک») و با فاصله‌گذاری و نیم‌فاصله دقیق (هرگز کلمات به هم نچسبند).\n"
            "5. از ادعای غیرمستند یا فهرست‌سازی جعلی پرهیز کن؛ اگر سؤال مربوط به مراکز طرف قرارداد است، مسیر استعلام رسمی از پرتال شرکت بیمه، تلفن پشتیبانی، مدارک لازم و نحوه خسارت متفرقه را دقیق توضیح بده.\n"
            "6. خروجی فقط JSON معتبر باشد با کلیدهای: title, subtitle, summary, direct_answer, body, extra_tags.\n"
            f"دانش پس‌زمینه:\n{knowledge[:800]}"
        )
        user_prompt = f"کلیدواژه / سوال کاربر: {kw}\nدسته موضوعی: {row['topic_slug']}\nشرکت بیمه مرتبط: {matched_insurer or 'مقایسه عمومی بیمه‌ها'}"

        try:
            llm_out = parse_json_response(call_llm(sys_prompt, user_prompt))
            if len(llm_out.get("body", "").split()) < 400:
                raise ValueError("Generated body too short (<400 words)")
            tags = ([matched_insurer] if matched_insurer else ["صنعت بیمه"]) + [
                t for t in llm_out.get("extra_tags", []) if t != matched_insurer
            ][:2]
            img_url, img_alt = prepare_and_upload_image(token, llm_out["title"][:250])
            payload = {
                "title": llm_out["title"][:250],
                "subtitle": llm_out.get("subtitle", "راهنمای تخصصی و مقایسه بیمه‌ای")[:250],
                "summary": llm_out.get("summary", "")[:950],
                "direct_answer": llm_out.get("direct_answer", "")[:950],
                "body": llm_out["body"],
                "category_slug": "insurance",
                "author_slug": AUTHOR_SLUG,
                "content_type": "analysis",
                "status": "published",
                "featured_image_url": img_url,
                "featured_image_alt": img_alt,
                "tags": tags,
            }

            if dry_run:
                print(f"[DRY-RUN][tribun] kw='{kw}' -> {payload['title']} | tags={tags}")
                published += 1
                continue

            res = api_request("/articles", token, payload)
            pub_url = res["data"]["url"]
            tconn.execute(
                "UPDATE keywords SET status='used', used_site='tahavoleghtesadi', published_url=?, used_at=? WHERE id=?",
                (pub_url, datetime.now(timezone.utc).isoformat(), row["id"]),
            )
            tconn.commit()
            published += 1
            print(f"[tribun] PUBLISHED kw='{kw}' -> {pub_url}")
        except Exception as e:
            print(f"[tribun] err kw='{kw}': {e}")

    tconn.close()
    return published


def main():
    parser = argparse.ArgumentParser(description="Insurance Reporter Agent (ماهان رادمهر)")
    parser.add_argument("--mode", choices=["monitor", "tribun", "study", "all"], default="all")
    parser.add_argument("--max-posts", type=int, default=3, help="Max articles to publish per run")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    token = load_token()
    if args.mode in ("study", "all"):
        run_study()

    total_pub = 0
    if args.mode in ("monitor", "all"):
        total_pub += run_monitor(token, max_posts=max(1, args.max_posts // (2 if args.mode == "all" else 1)), dry_run=args.dry_run)

    if args.mode in ("tribun", "all") and total_pub < args.max_posts:
        total_pub += run_tribun(token, max_posts=args.max_posts - total_pub, dry_run=args.dry_run)

    print(f"Done. total_published={total_pub}")


if __name__ == "__main__":
    main()
