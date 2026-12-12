#!/usr/bin/env python3
"""Discover & verify official Iranian insurance company websites and newsrooms
based on the Central Insurance of Iran (centinsur.ir) licensed insurers list."""

import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUT_PATH = BASE_DIR / "insurers_registry.json"

# Official licensed insurers in Iran (per centinsur.ir & sbi.ir)
SEED_INSURERS = [
    {
        "name": "بیمه ایران",
        "slug": "بیمه-ایران",
        "official_website": "https://iraninsurance.ir",
        "ownership_type": "دولتی (سهامی عام)",
        "founded_year": 1314,
        "phone": "021-88908890",
        "aliases": ["شرکت سهامی بیمه ایران", "بیمه مرکزی ایران (اشتباه رایج)"],
    },
    {
        "name": "بیمه آسیا",
        "slug": "بیمه-آسیا",
        "official_website": "https://bimehasia.com",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1338,
        "phone": "021-84220",
        "aliases": ["شرکت بیمه آسیا", "بیمه اسیا"],
    },
    {
        "name": "بیمه البرز",
        "slug": "بیمه-البرز",
        "official_website": "https://alborzinsurance.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1338,
        "phone": "021-84320",
        "aliases": ["شرکت بیمه البرز"],
    },
    {
        "name": "بیمه دانا",
        "slug": "بیمه-دانا",
        "official_website": "https://dana-insurance.com",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1353,
        "phone": "021-82450",
        "aliases": ["شرکت بیمه دانا"],
    },
    {
        "name": "بیمه پارسیان",
        "slug": "بیمه-پارسیان",
        "official_website": "https://parsianinsurance.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1382,
        "phone": "021-8259",
        "aliases": ["شرکت بیمه پارسیان"],
    },
    {
        "name": "بیمه پاسارگاد",
        "slug": "بیمه-پاسارگاد",
        "official_website": "https://pasargadinsurance.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1385,
        "phone": "021-82489",
        "aliases": ["شرکت بیمه پاسارگاد"],
    },
    {
        "name": "بیمه سامان",
        "slug": "بیمه-سامان",
        "official_website": "https://si24.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1383,
        "phone": "021-8943",
        "aliases": ["شرکت بیمه سامان"],
    },
    {
        "name": "بیمه کارآفرین",
        "slug": "بیمه-کارآفرین",
        "official_website": "https://karafarin-insurance.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1382,
        "phone": "021-41802",
        "aliases": ["شرکت بیمه کارآفرین"],
    },
    {
        "name": "بیمه معلم",
        "slug": "بیمه-معلم",
        "official_website": "https://mic.co.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1373,
        "phone": "021-82420",
        "aliases": ["شرکت بیمه معلم"],
    },
    {
        "name": "بیمه ملت",
        "slug": "بیمه-ملت",
        "official_website": "https://melat.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1382,
        "phone": "021-82438",
        "aliases": ["شرکت بیمه ملت"],
    },
    {
        "name": "بیمه سینا",
        "slug": "بیمه-سینا",
        "official_website": "https://sinainsurance.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1382,
        "phone": "021-82491",
        "aliases": ["شرکت بیمه سینا"],
    },
    {
        "name": "بیمه دی",
        "slug": "بیمه-دی",
        "official_website": "https://dayins.com",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1383,
        "phone": "021-2728",
        "aliases": ["شرکت بیمه دی"],
    },
    {
        "name": "بیمه رازی",
        "slug": "بیمه-رازی",
        "official_website": "https://razi24.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1382,
        "phone": "021-83385",
        "aliases": ["شرکت بیمه رازی"],
    },
    {
        "name": "بیمه نوین",
        "slug": "بیمه-نوین",
        "official_website": "https://novininsurance.com",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1384,
        "phone": "021-48100",
        "aliases": ["شرکت بیمه نوین"],
    },
    {
        "name": "بیمه میهن",
        "slug": "بیمه-میهن",
        "official_website": "https://mihaninsurance.com",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1389,
        "phone": "021-43456",
        "aliases": ["شرکت بیمه میهن"],
    },
    {
        "name": "بیمه کوثر",
        "slug": "بیمه-کوثر",
        "official_website": "https://kins.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1389,
        "phone": "021-89382",
        "aliases": ["شرکت بیمه کوثر"],
    },
    {
        "name": "بیمه ما",
        "slug": "بیمه-ما",
        "official_website": "https://bimehma.com",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1390,
        "phone": "021-82464",
        "aliases": ["شرکت بیمه ما"],
    },
    {
        "name": "بیمه آرمان",
        "slug": "بیمه-آرمان",
        "official_website": "https://armanins.com",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1390,
        "phone": "021-83539",
        "aliases": ["شرکت بیمه آرمان"],
    },
    {
        "name": "بیمه تعاون",
        "slug": "بیمه-تعاون",
        "official_website": "https://taavon-ins.ir",
        "ownership_type": "تعاونی سهامی عام",
        "founded_year": 1391,
        "phone": "021-89373",
        "aliases": ["شرکت بیمه تعاون"],
    },
    {
        "name": "بیمه سرمد",
        "slug": "بیمه-سرمد",
        "official_website": "https://sarmadins.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1392,
        "phone": "021-83640",
        "aliases": ["شرکت بیمه سرمد"],
    },
    {
        "name": "بیمه تجارت نو",
        "slug": "بیمه-تجارت-نو",
        "official_website": "https://tejaratnoins.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1395,
        "phone": "021-2779",
        "aliases": ["شرکت بیمه تجارت نو"],
    },
    {
        "name": "بیمه حکمت صبا",
        "slug": "بیمه-حکمت-صبا",
        "official_website": "https://hekmatins.ir",
        "ownership_type": "خصوصی (سهامی عام)",
        "founded_year": 1395,
        "phone": "021-89378",
        "aliases": ["شرکت بیمه حکمت صبا", "بیمه حکمت"],
    },
    {
        "name": "بیمه حافظ",
        "slug": "بیمه-حافظ",
        "official_website": "https://hafezinsurance.ir",
        "ownership_type": "خصوصی (مناطق آزاد و سرزمین اصلی)",
        "founded_year": 1381,
        "phone": "021-88542030",
        "aliases": ["شرکت بیمه حافظ"],
    },
    {
        "name": "بیمه آسماری",
        "slug": "بیمه-آسماری",
        "official_website": "https://asmari-insurance.com",
        "ownership_type": "خصوصی (مناطق آزاد)",
        "founded_year": 1391,
        "phone": "021-88196060",
        "aliases": ["شرکت بیمه آسماری"],
    },
    {
        "name": "بیمه امید",
        "slug": "بیمه-امید",
        "official_website": "https://omidins.com",
        "ownership_type": "خصوصی (مناطق آزاد)",
        "founded_year": 1380,
        "phone": "021-88732085",
        "aliases": ["شرکت بیمه امید"],
    },
    {
        "name": "بیمه ایران معین",
        "slug": "بیمه-ایران-معین",
        "official_website": "https://iranmoein.ir",
        "ownership_type": "مناطق آزاد و ویژه اقتصادی",
        "founded_year": 1382,
        "phone": "021-88777022",
        "aliases": ["شرکت بیمه ایران معین"],
    },
    {
        "name": "بیمه زندگی خاورمیانه",
        "slug": "بیمه-زندگی-خاورمیانه",
        "official_website": "https://melico.ir",
        "ownership_type": "تخصصی بیمه‌های زندگی",
        "founded_year": 1395,
        "phone": "021-82475",
        "aliases": ["بیمه خاورمیانه"],
    },
    {
        "name": "بیمه اتکایی ایرانیان",
        "slug": "بیمه-اتکایی-ایرانیان",
        "official_website": "https://iranianre.com",
        "ownership_type": "اتکایی (سهامی عام)",
        "founded_year": 1388,
        "phone": "021-88652010",
        "aliases": ["شرکت بیمه اتکایی ایرانیان"],
    },
    {
        "name": "بیمه اتکایی امین",
        "slug": "بیمه-اتکایی-امین",
        "official_website": "https://aminre.com",
        "ownership_type": "اتکایی (سهامی عام)",
        "founded_year": 1382,
        "phone": "021-88707090",
        "aliases": ["شرکت بیمه اتکایی امین"],
    },
    {
        "name": "بیمه اتکایی آوای پارس",
        "slug": "بیمه-اتکایی-آوای-پارس",
        "official_website": "https://avayeparsre.com",
        "ownership_type": "اتکایی (سهامی عام)",
        "founded_year": 1400,
        "phone": "021-22040000",
        "aliases": ["بیمه اتکایی آوای پارس"],
    },
]

NEWS_PATHS = ["/news", "/fa/news", "/اخبار", "/news-archive", "/fa/news-archive", "/portal/news"]


def fetch(url: str, timeout: int = 12):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/125.0 Safari/537.36",
            "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return resp.status, resp.geturl(), resp.read().decode("utf-8", errors="ignore")


def probe_insurer(ins: dict) -> dict:
    item = dict(ins)
    base = ins["official_website"].rstrip("/")
    item["reachable"] = False
    item["news_url"] = None
    item["rss_url"] = None

    candidates = [base]
    if base.startswith("https://") and not base.startswith("https://www."):
        candidates.append(base.replace("https://", "https://www.", 1))

    html = ""
    final_base = base
    for cand in candidates:
        try:
            status, final_url, body = fetch(cand)
            if status == 200 and len(body) > 500:
                item["reachable"] = True
                final_base = final_url.rstrip("/")
                item["official_website"] = final_base
                html = body
                break
        except Exception:
            continue

    if html:
        # Look for RSS link
        rss = re.search(r'<link[^>]+type=["\']application/rss\+xml["\'][^>]+href=["\']([^"\']+)["\']', html, re.I)
        if rss:
            item["rss_url"] = urllib.parse.urljoin(final_base + "/", rss.group(1))

        # Look for news links in homepage HTML
        for href, text in re.findall(r'href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
            clean = re.sub(r"<[^>]+>", "", text).strip()
            if any(k in clean for k in ["اخبار", "خبر", "اطلاعیه", "تازه‌ها"]) or any(
                k in href.lower() for k in ["/news", "akhbar", "newslist"]
            ):
                full = urllib.parse.urljoin(final_base + "/", href)
                if urllib.parse.urlparse(full).netloc == urllib.parse.urlparse(final_base).netloc:
                    item["news_url"] = full
                    break

    # Fallback probe common news paths
    if item["reachable"] and not item["news_url"]:
        for p in NEWS_PATHS:
            try:
                u = final_base + urllib.parse.quote(p)
                st, fu, b = fetch(u, timeout=8)
                if st == 200 and len(b) > 1000:
                    item["news_url"] = fu
                    break
            except Exception:
                continue

    return item


def main():
    results = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(probe_insurer, ins): ins["name"] for ins in SEED_INSURERS}
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            print(
                f"{'OK' if res['reachable'] else 'ERR':3s} | {res['name']} | {res['official_website']} | news={res['news_url']}"
            )

    # Preserve original order
    order = {ins["slug"]: idx for idx, ins in enumerate(SEED_INSURERS)}
    results.sort(key=lambda x: order.get(x["slug"], 999))

    OUT_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    reachable_cnt = sum(1 for r in results if r["reachable"])
    news_cnt = sum(1 for r in results if r["news_url"])
    print(f"\nSaved {len(results)} insurers -> {OUT_PATH} (reachable={reachable_cnt}, news_url={news_cnt})")


if __name__ == "__main__":
    main()
