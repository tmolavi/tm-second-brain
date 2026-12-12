#!/usr/bin/env python3
"""Turkey-native Khabarlar Telegram Bot & Channel Publisher with Second Brain rules & Hermes analytics."""
import html
import json
import logging
import os
import re
import sqlite3
import ssl
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] khabarlar: %(message)s")
log = logging.getLogger("khabarlar")

BOT_TOKEN = os.environ.get("KHABARLAR_BOT_TOKEN", "9119626646:AAG4FckE3PuQ1MKc-BIlCYozHPPb19d4Ils")
GATEWAY_URL = os.environ.get("HAMZAD_GATEWAY_URL", "http://127.0.0.1:8080/v1/chat/completions")
GATEWAY_KEY = os.environ.get("HAMZAD_GATEWAY_KEY", "")
DB_PATH = Path("/opt/projects/turkey-automation/khabarlar/khabarlar.db")
RULES_PATH = Path("/opt/projects/tm-second-brain-vaults/project_dossiers/khabarlar_rules.json")
ANALYTICS_MD_PATH = Path("/opt/projects/tm-second-brain-vaults/project_dossiers/khabarlar_analytics.md")

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

CHANNELS = [
    {"chat_id": "-1005966058350", "name": "@vazehir", "topic": "general", "daily_cap": 20, "footer": "@vazehir"},
    {"chat_id": "-1005827168753", "name": "@newSearchMarketing", "topic": "tech", "daily_cap": 24, "footer": "@newSearchMarketing"},
    {"chat_id": "-1005647554951", "name": "@TatilIran", "topic": "closures", "daily_cap": 12, "footer": "@TatilIran"},
    {"chat_id": "-1002148765929", "name": "@ivnanewsir", "topic": "general", "daily_cap": 15, "footer": "@ivnanewsir"},
    {"chat_id": "-1001142723983", "name": "خبر حوادث", "topic": "havades", "daily_cap": 12, "footer": "@ivnanewsir"},
]

RSS_FEEDS = [
    ("https://www.varzesh3.ir/rss/all", "general"),
    ("https://www.mehrnews.com/rss", "general"),
    ("https://www.isna.ir/rss", "general"),
    ("https://www.zoomit.ir/feed/", "tech"),
    ("https://digiato.com/feed", "tech"),
]

RED_LINE_TERMS = [
    "زندانی سیاسی", "بازداشت فعال", "اعتراضات", "سرکوب", "اوین", "حکم اعدام",
    "مهدی محمودیان", "حسین رزاق", "مسیح علی‌نژاد", "ایران اینترنشنال", "بی‌بی‌سی فارسی",
]
AD_TERMS = ["رپورتاژ", "خرید بلیط", "تور لحظه آخری", "کلینیک زیبایی", "مشاوره رایگان", "وام فوری", "تبلیغات"]
AGENCY_NAMES = ["ایسنا", "مهر", "ایرنا", "فارس", "تسنیم", "فرارو", "خبرآنلاین", "تابناک", "عصر ایران", "قطره", "تجارت‌نیوز", "ورزش۳", "زومیت", "دیجیاتو"]
CLOSURES_KEYWORDS = ("تعطیلی", "تعطیل", "آلودگی هوا", "غیرحضوری", "دورکاری", "لغو امتحان", "زوج و فرد", "قطعی برق", "قطعی آب", "قطعی گاز")
HAVADES_KEYWORDS = ("تصادف", "آتش", "حریق", "حادثه", "زلزله", "فوت", "برخورد", "انفجار")
IRAN_CITIES = ["تهران", "کرج", "البرز", "اصفهان", "شیراز", "مشهد", "تبریز", "قم", "اهواز", "رشت", "ساری", "کرمان", "یزد", "ارومیه", "همدان", "قزوین", "اردبیل", "زنجان", "بوشهر", "بندرعباس"]


def load_rules() -> dict:
    try:
        if RULES_PATH.exists():
            return json.loads(RULES_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        log.warning("Failed to load rules JSON: %s", e)
    return {}


def tehran_now() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=3, minutes=30)


def http_get(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"})
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def http_post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 25) -> tuple[int, dict]:
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), headers=hdrs, method="POST")
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8", errors="ignore"))


def init_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sent_posts (
            link TEXT PRIMARY KEY,
            chat_id TEXT,
            title TEXT,
            sent_at TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS channel_analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT,
            channel_name TEXT,
            topic TEXT,
            source_domain TEXT,
            char_len INTEGER,
            used_llm INTEGER,
            hour_tehran INTEGER,
            sent_at TEXT
        )
    """)
    conn.commit()
    return conn


def violates_red_lines(text: str, extra_leaks: list[str] | None = None) -> bool:
    low = text.lower()
    if any(t in low for t in RED_LINE_TERMS) or any(t in low for t in AD_TERMS):
        return True
    if extra_leaks and any(t in low for t in extra_leaks):
        return True
    return False


def strip_agencies(text: str) -> str:
    for ag in AGENCY_NAMES:
        text = re.sub(rf"به گزارش\s+{re.escape(ag)}[،:\s]*", "", text)
        text = text.replace(ag, "")
    text = text.replace("منبع معتبر", "")
    return re.sub(r"\s+", " ", text).strip()


def sanitize_telegram_html(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"^#{1,4}\s*", "", text, flags=re.MULTILINE)
    text = text.replace("هرمس", "").replace("همزاد", "")
    return text.strip()


def ensure_closures_hashtags(text: str) -> str:
    tags = []
    for city in IRAN_CITIES:
        if city in text and f"#{city}" not in text:
            tags.append(f"#{city}")
            break
    if "مدارس" in text or "مدرسه" in text:
        tags.append("#تعطیلی_مدارس")
    elif "ادار" in text:
        tags.append("#تعطیلی_ادارات")
    elif "برق" in text or "آب" in text or "گاز" in text:
        tags.append("#قطعی_خدمات")
    if "آلودگی" in text:
        tags.append("#آلودگی_هوا")
    if tags:
        existing = set(re.findall(r"#\S+", text))
        add = [t for t in tags if t not in existing]
        if add:
            text = text.rstrip() + "\n" + " ".join(add[:3])
    return text


def rewrite_post(title: str, summary: str, ch: dict, rules_cfg: dict) -> tuple[str, bool]:
    clean_title = strip_agencies(title)
    clean_sum = strip_agencies(re.sub(r"<[^>]+>", " ", summary))[:900]
    topic = ch["topic"]
    ch_rule = (rules_cfg.get("channels") or {}).get(ch["name"], {})
    persona = ch_rule.get("persona", "سردبیر حرفه‌ای تلگرام فارسی")
    extra_rules = "\n".join(f"- {r}" for r in ch_rule.get("rules", []))

    if not GATEWAY_KEY:
        fallback = f"<b>{html.escape(clean_title)}</b>\n\n{html.escape(clean_sum[:350])}\n\n#اخبار #ایران #تازه"
        return fallback, False

    if topic == "tech":
        topic_instruction = (
            "این خبر برای کانال تخصصی هوش مصنوعی، سئو و دیجیتال مارکتینگ (@newSearchMarketing) است.\n"
            "با لحن تحلیلی و کاربردی بنویس: چه تاثیری بر AI، سئو، کسب‌وکار یا ابزارهای دیجیتال دارد.\n"
            "در انتها ۳ هشتگ فارسی چسبیده مرتبط مثل #هوش_مصنوعی #سئو #تکنولوژی بگذار."
        )
    elif topic == "closures":
        topic_instruction = (
            "این خبر برای کانال اطلاع‌رسانی تعطیلی‌ها و قطعی‌ها (@TatilIran) است.\n"
            "حتماً شهر/استان/مناطق، مراکز مشمول، علت، نهاد اعلام‌کننده و روز/ساعت دقیق را مشخص کن."
        )
    else:
        topic_instruction = "پست خبری کوتاه، دقیق، بی‌طرف و حرفه‌ای بنویس و در انتها ۳ هشتگ فارسی چسبیده مرتبط بگذار."

    prompt = (
        f"نقش تو: {persona}\n"
        f"{topic_instruction}\n"
        f"{extra_rules}\n"
        "قوانین الزامی فرمت: طول ۳۰۰ تا ۵۸۰ کاراکتر. فقط تگ‌های HTML مجاز تلگرام (<b>, <i>, <blockquote>) استفاده کن. "
        "از ** یا # برای تیتر استفاده نکن. نام هیچ خبرگزاری بیرونی یا کلمه هرمس/همزاد را نیاور. نیم‌فاصله فارسی را رعایت کن.\n"
        "خط اول: ایموجی مرتبط + تیتر بولد.\n\n"
        f"تیتر: {clean_title}\nمتن: {clean_sum}"
    )
    try:
        import sys
        sys.path.insert(0, "/opt/projects/turkey-automation")
        from hermes_writer_core import hermes_write_text
        raw_out = hermes_write_text(
            project_slug="khabarlar",
            skills=["iranian-media-journalism", "human-persian-copywriter"],
            agent_role=persona,
            user_prompt=prompt,
            max_tokens=500,
            temperature=0.35,
            timeout=30,
        )
        if raw_out:
            txt = sanitize_telegram_html(raw_out)
            if topic == "closures":
                txt = ensure_closures_hashtags(txt)
            return txt[:750], True
    except Exception as e:
        log.warning("Hermes writer rewrite failed: %s", e)

    fallback = f"<b>{html.escape(clean_title)}</b>\n\n{html.escape(clean_sum[:350])}\n\n#اخبار #ایران #فوری"
    return fallback, False


def fetch_rss() -> list[dict]:
    items = []
    for url, topic in RSS_FEEDS:
        try:
            xml_text = http_get(url, timeout=15)
            root = ET.fromstring(xml_text)
            domain = urllib.parse.urlparse(url).netloc.replace("www.", "")
            for item in root.findall(".//item")[:8]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = (item.findtext("description") or "").strip()
                if title and link and not violates_red_lines(title + " " + desc):
                    items.append({"title": title, "link": link, "desc": desc, "topic": topic, "domain": domain})
        except Exception as e:
            log.warning("RSS error %s: %s", url, e)
    return items


def send_telegram(chat_id: str, text: str) -> bool:
    try:
        code, res = http_post_json(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=15,
        )
        if code == 200 and res.get("ok"):
            return True
    except Exception as e:
        log.warning("Telegram send failed %s: %s", chat_id, e)
    return False


def export_hermes_analytics(conn: sqlite3.Connection) -> None:
    try:
        ANALYTICS_MD_PATH.parent.mkdir(parents=True, exist_ok=True)
        rows = conn.execute(
            "SELECT channel_name, topic, COUNT(*), SUM(used_llm), ROUND(AVG(char_len), 0) "
            "FROM channel_analytics GROUP BY channel_name, topic ORDER BY COUNT(*) DESC"
        ).fetchall()
        sources = conn.execute(
            "SELECT source_domain, COUNT(*) FROM channel_analytics GROUP BY source_domain ORDER BY COUNT(*) DESC LIMIT 10"
        ).fetchall()
        lines = [
            "---",
            f"updated_at: {datetime.now(timezone.utc).isoformat()}",
            "source: turkey-khabarlarbot",
            "---",
            "# گزارش تحلیلی و یادگیری ربات خبرلر برای هرمس اصلی",
            "",
            "## آمار انتشار کانال‌ها",
            "| کانال | موضوع | کل پست‌های ثبت‌شده | بازنویسی با LLM | میانگین طول (کاراکتر) |",
            "|---|---|---|---|---|",
        ]
        for r in rows:
            lines.append(f"| {r[0]} | {r[1]} | {r[2]} | {r[3] or 0} | {int(r[4] or 0)} |")
        lines.extend(["", "## منابع پربازده"])
        for s in sources:
            lines.append(f"- `{s[0]}`: {s[1]} پست")
        ANALYTICS_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception as e:
        log.warning("Analytics export failed: %s", e)


def poll_once(conn: sqlite3.Connection) -> int:
    rules_cfg = load_rules()
    t_now = tehran_now()
    active_hours = rules_cfg.get("tehran_active_hours", [6, 23])
    if not (active_hours[0] <= t_now.hour <= active_hours[1]):
        log.info("Outside Tehran active hours (%02d:%02d), skipping publish.", t_now.hour, t_now.minute)
        return 0

    items = fetch_rss()
    sent_count = 0
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for ch in CHANNELS:
        cid = ch["chat_id"]
        cnt_today = conn.execute("SELECT count(*) FROM sent_posts WHERE chat_id=? AND sent_at LIKE ?", (cid, f"{today}%")).fetchone()[0]
        if cnt_today >= ch["daily_cap"]:
            continue
        for it in items:
            if ch["topic"] == "closures" and not any(k in (it["title"] + " " + it["desc"]) for k in CLOSURES_KEYWORDS):
                continue
            if ch["topic"] == "havades" and not any(k in it["title"] for k in HAVADES_KEYWORDS):
                continue
            if ch["topic"] == "tech" and it["topic"] != "tech":
                continue
            exists = conn.execute("SELECT 1 FROM sent_posts WHERE link=? AND chat_id=?", (it["link"], cid)).fetchone()
            if exists:
                continue
            msg, used_llm = rewrite_post(it["title"], it["desc"], ch, rules_cfg)
            if violates_red_lines(msg, rules_cfg.get("forbidden_leaks")):
                continue
            msg += f"\n\n{ch['footer']}"
            if send_telegram(cid, msg):
                now_iso = datetime.now(timezone.utc).isoformat()
                conn.execute("INSERT OR IGNORE INTO sent_posts (link, chat_id, title, sent_at) VALUES (?, ?, ?, ?)", (it["link"], cid, it["title"], now_iso))
                conn.execute(
                    "INSERT INTO channel_analytics (chat_id, channel_name, topic, source_domain, char_len, used_llm, hour_tehran, sent_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (cid, ch["name"], ch["topic"], it["domain"], len(msg), 1 if used_llm else 0, t_now.hour, now_iso),
                )
                conn.commit()
                sent_count += 1
                log.info("Published to %s (llm=%s): %s", ch["name"], used_llm, it["title"][:60])
                break
    export_hermes_analytics(conn)
    return sent_count


def main():
    conn = init_db()
    log.info("Khabarlarbot Turkey Edition (Rules+Analytics) started. DB=%s", DB_PATH)
    offset = 0
    last_publish = 0.0
    while True:
        try:
            code, res = http_post_json(f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates", {"offset": offset, "timeout": 10}, timeout=20)
            if code == 200:
                for upd in res.get("result", []):
                    offset = upd["update_id"] + 1
                    msg = upd.get("message") or {}
                    text = (msg.get("text") or "").strip()
                    chat_id = (msg.get("chat") or {}).get("id")
                    if not chat_id:
                        continue
                    if text in ("/start", "/status", "/ping"):
                        send_telegram(str(chat_id), "✅ ربات خبرلر (نسخه هوشمند ترکیه + اتصال به مغز دوم و هرمس) فعال است.")
                    elif text == "/rules":
                        r = load_rules()
                        chs = ", ".join((r.get("channels") or {}).keys())
                        send_telegram(str(chat_id), f"📋 قوانین فعال از مغز دوم بارگذاری شده‌اند.\nکانال‌ها: {chs}")
                    elif text == "/stats":
                        cnt = conn.execute("SELECT count(*) FROM channel_analytics").fetchone()[0]
                        send_telegram(str(chat_id), f"📊 تعداد کل پست‌های ثبت‌شده در آنالیتیکس جدید: {cnt}\nگزارش زنده در `khabarlar_analytics.md` برای هرمس ذخیره می‌شود.")
        except Exception as e:
            log.warning("getUpdates error: %s", e)
            time.sleep(5)

        if time.time() - last_publish >= 600:
            try:
                n = poll_once(conn)
                log.info("Publish cycle complete: %d sent", n)
            except Exception as e:
                log.warning("Publish cycle error: %s", e)
            last_publish = time.time()


if __name__ == "__main__":
    main()
