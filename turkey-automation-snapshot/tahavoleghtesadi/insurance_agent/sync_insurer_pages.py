#!/usr/bin/env python3
"""Sync Insurance Reporter profile (ماهان رادمهر) and all 30 official Iranian
insurance company pillar pages (/topic/{slug}) to tahavoleghtesadi.com."""

import json
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REGISTRY_PATH = BASE_DIR / "insurers_registry.json"
ENV_PATH = BASE_DIR.parent / ".env.server"
BASE_URL = "https://tahavoleghtesadi.com"


def load_token() -> str:
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        if line.startswith("HERMES_API_TOKEN="***MASKED***"=", 1)[1].strip()
    raise RuntimeError("HERMES_API_TOKEN not found in .env.server")


def api_post(path: str, payload: dict, token: str) -> dict:
    req = urllib.request.Request(
        f"{BASE_URL}/api/v1/internal{path}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "TahavolInsuranceReporter/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def upsert_reporter(token: str) -> dict:
    payload = {
        "name": "ماهان رادمهر",
        "slug": "mahan-radmehr",
        "title": "خبرنگار تخصصی بیمه، ریسک و تأمین اجتماعی",
        "biography": (
            "ماهان رادمهر، خبرنگار و تحلیلگر تخصصی حوزه بیمه در تحول اقتصادی است. "
            "او اخبار رسمی بیمه مرکزی و تمامی شرکت‌های بیمه مجاز ایران را به‌صورت لحظه‌ای رصد می‌کند، "
            "بخشنامه‌ها و آیین‌نامه‌های شورای عالی بیمه را تحلیل می‌کند، مقایسه‌های کاربردی بیمه‌نامه‌ها "
            "را تدوین می‌نماید و به پرسش‌های پرتکرار بیمه‌گذاران درباره خسارت، توانگری مالی و قراردادها پاسخ می‌دهد."
        ),
        "avatar_url": "/images/authors/mahan-radmehr.svg",
        "email": "insurance@tahavoleghtesadi.com",
        "social_links": {"role": "insurance_desk", "focus": "صنعت بیمه ایران"},
        "is_ai": True,
    }
    return api_post("/authors", payload, token)


def build_insurer_tag_payload(ins: dict) -> dict:
    name = ins["name"]
    ownership = ins.get("ownership_type", "خصوصی (سهامی عام)")
    founded = ins.get("founded_year")
    website = ins.get("official_website", "")
    phone = ins.get("phone", "")
    news_url = ins.get("news_url")

    founded_str = f"در سال {founded}" if founded else "با مجوز رسمی بیمه مرکزی"
    meta_title = f"{name}؛ آخرین اخبار، معرفی، استعلام و مقایسه خدمات | تحول اقتصادی"
    meta_desc = (
        f"صفحه اختصاصی {name} در تحول اقتصادی: پوشش لحظه‌ای اخبار رسمی {name}، "
        f"مشخصات شرکت ({ownership})، آدرس سایت رسمی، شماره پشتیبانی و پاسخ به سوالات پرتکرار بیمه‌گذاران."
    )[:310]

    direct_answer = (
        f"{name} یکی از شرکت‌های بیمه مجاز و تحت نظارت بیمه مرکزی جمهوری اسلامی ایران است "
        f"که با ساختار مالکیت {ownership} {founded_str} فعالیت خود را آغاز کرده است. "
        f"در این صفحه آخرین اخبار رسمی {name}، اطلاعات تماس و وب‌سایت رسمی ({website}) "
        f"و راهنمای مقایسه و دریافت خسارت این شرکت به‌روزرسانی می‌شود."
    )

    pillar_summary = (
        f"{name} زیر نظر بیمه مرکزی ج.ا.ا در چارچوب قوانین و آیین‌نامه‌های شورای عالی بیمه فعالیت می‌کند. "
        f"بیمه‌گذاران برای بررسی اعتبار بیمه‌نامه، مقایسه سطح توانگری مالی، آگاهی از آخرین بخشنامه‌ها و "
        f"پیگیری اخبار رسمی {name} می‌توانند گزارش‌های تحلیلی و خبری این صفحه را دنبال کنند. "
        f"تمامی خبرهای منتشرشده در این بخش توسط تحریریه تخصصی بیمه تحول اقتصادی (ماهان رادمهر) "
        f"از منابع رسمی {name} و بیمه مرکزی رصد و بازخوانی می‌شوند."
    )

    key_metrics = [
        {"label": "نوع مالکیت و فعالیت", "value": ownership, "note": "تحت نظارت بیمه مرکزی"},
        {"label": "سال تأسیس", "value": str(founded) if founded else "ثبت رسمی", "unit": "شمسی"},
        {"label": "وضعیت مجوز", "value": "مجاز", "note": "پروانه فعالیت بیمه مرکزی"},
        {"label": "تلفن پشتیبانی", "value": phone or "ثبت در پرتال رسمی", "note": "مرکز تماس شرکت"},
    ]

    faqs = [
        {
            "q": f"آیا {name} تحت نظارت بیمه مرکزی است؟",
            "a": f"بله؛ {name} دارای مجوز رسمی فعالیت از بیمه مرکزی جمهوری اسلامی ایران است و تمامی تعهدات، تعرفه‌ها و ذخایر آن زیر نظر نهاد ناظر کنترل می‌شود.",
        },
        {
            "q": f"آدرس سایت رسمی {name} چیست؟",
            "a": f"وب‌سایت رسمی {name} به نشانی {website} در دسترس است و خدمات استعلام بیمه‌نامه، اعلام خسارت و اخبار رسمی شرکت از طریق همین درگاه منتشر می‌شود.",
        },
        {
            "q": f"{name} دولتی است یا خصوصی؟",
            "a": f"ساختار حقوقی و مالکیت {name} به‌صورت «{ownership}» ثبت شده است و از نظر نظارتی تابع مقررات یکسان بیمه مرکزی است.",
        },
    ]

    entity_meta = {
        "official_website": website,
        "news_url": news_url,
        "rss_url": ins.get("rss_url"),
        "ownership_type": ownership,
        "founded_year": founded,
        "phone": phone,
        "license_status": "دارای مجوز رسمی از بیمه مرکزی",
    }

    return {
        "name": name,
        "slug": ins["slug"],
        "meta_title": meta_title[:160],
        "meta_description": meta_desc,
        "target_keyword": f"{name}؛ اخبار، معرفی و خدمات بیمه‌ای",
        "search_queries": [
            f"اخبار {name}",
            f"سایت رسمی {name}",
            f"تلفن پشتیبانی {name}",
            f"{name} دولتی است یا خصوصی",
            f"مقایسه خدمات {name}",
        ],
        "search_intent": "navigational",
        "direct_answer": direct_answer,
        "pillar_summary": pillar_summary,
        "key_metrics": key_metrics,
        "faqs": faqs,
        "is_pillar": True,
        "is_indexable": True,
        "entity_type": "insurance_company",
        "entity_meta": entity_meta,
        "aliases": ins.get("aliases", []),
    }


def main():
    token = load_token()
    rep = upsert_reporter(token)
    print("Reporter synced:", rep.get("data"))

    insurers = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    ok = 0
    for ins in insurers:
        payload = build_insurer_tag_payload(ins)
        try:
            res = api_post("/tags", payload, token)
            ok += 1
            print(f"OK [{ok}/{len(insurers)}] {ins['name']} -> {res['data']['url']} (indexable={res['data']['is_indexable']})")
        except urllib.error.HTTPError as e:
            print(f"ERR {ins['name']}: {e.code} {e.read().decode('utf-8', errors='ignore')}")
        except Exception as e:
            print(f"ERR {ins['name']}: {e}")


if __name__ == "__main__":
    main()
