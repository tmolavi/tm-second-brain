#!/usr/bin/env python3
import json
import os
import re
import time
import urllib.request
from negah_common import is_safe_topic, load_history, save_history, topic_key, publish_article

PATTERNS_LOG = "/opt/projects/turkey-automation/negah/ghatreh_patterns.jsonl"

PRIORITY_KEYWORDS = [
    ("حقوق", 20), ("یارانه", 20), ("بازنشست", 20), ("تعطیل", 20), ("وام", 18),
    ("برف", 15), ("هواشناسی", 15), ("بیمه", 15), ("بانک", 15), ("سایپا", 15),
    ("استقلال", 15), ("پرسپولیس", 15), ("لیگ", 12), ("قیمت", 15), ("طلا", 15),
]


def fetch_ghatreh_popular():
    req = urllib.request.Request(
        "https://www.ghatreh.com/",
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0"},
    )
    html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="replace")
    idx = html.find("پربیننده")
    if idx == -1:
        return []
    snippet = html[idx:idx + 12000]
    links = re.findall(r'<a[^>]+href=["\']([^"\']*ghatreh\.com/news/[^"\']+)["\'][^>]*>(.*?)</a>', snippet, re.S)
    items = []
    seen = set()
    for href, raw_txt in links:
        title = re.sub(r"<[^>]+>", " ", raw_txt)
        title = re.sub(r"\s+", " ", title).strip()
        if not title or len(title) < 12 or href in seen:
            continue
        seen.add(href)
        items.append({"url": href, "title": title})
    return items[:15]


def score_item(title: str) -> int:
    s = 40
    for kw, pts in PRIORITY_KEYWORDS:
        if kw in title:
            s += pts
    if "؛" in title or ":" in title or "؟" in title:
        s += 10
    if any(ch.isdigit() for ch in title):
        s += 8
    return min(s, 100)


def main():
    items = fetch_ghatreh_popular()
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Fetched {len(items)} Ghatreh popular items")
    if not items:
        return

    # Save pattern snapshot for learning
    with open(PATTERNS_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "ts": int(time.time()),
            "count": len(items),
            "titles": [x["title"] for x in items[:10]],
        }, ensure_ascii=False) + "\n")

    hist = load_history()
    published = 0
    for it in sorted(items, key=lambda x: score_item(x["title"]), reverse=True):
        if published >= 1:
            break
        title = it["title"]
        if not is_safe_topic(title):
            continue
        k = topic_key(title)
        if k in hist["items"]:
            continue
        sc = score_item(title)
        if sc < 55:
            continue
        print(f"Publishing Ghatreh Line-1 (score={sc}): {title}")
        try:
            res = publish_article(
                topic=title,
                source_summary=f"سوژه پربیننده قطره: {title}",
                mode="ghatreh",
                show_in_rss=1,
                extra_tags=[],
                with_audio=False,
                user_id=24,
            )
            print("Result:", res.get("status"), res.get("slug", res))
            if res.get("status") == "success":
                hist["items"][k] = {"ts": time.time(), "title": title, "mode": "ghatreh"}
                published += 1
        except Exception as e:
            print("Publish error:", e)
    save_history(hist)


if __name__ == "__main__":
    main()
