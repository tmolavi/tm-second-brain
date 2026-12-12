#!/usr/bin/env python3
import re
import time
import urllib.request
from negah_common import is_safe_topic, load_history, save_history, topic_key, publish_article


def fetch_google_trends_ir():
    req = urllib.request.Request(
        "https://trends.google.com/trending/rss?geo=IR",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    xml = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="replace")
    items = re.findall(r"<item>(.*?)</item>", xml, re.S)
    out = []
    for item in items:
        t_m = re.search(r"<title>(.*?)</title>", item)
        if not t_m:
            continue
        title = t_m.group(1).strip()
        # Focus on Persian-script Iranian trends for Persian audience
        if not re.search(r"[\u0600-\u06FF]", title):
            continue
        news_titles = re.findall(r"<ht:news_item_title>(.*?)</ht:news_item_title>", item)
        out.append({"title": title, "context": " | ".join(news_titles[:3])})
    return out


def main():
    trends = fetch_google_trends_ir()
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Fetched {len(trends)} Persian Google Trends (IR)")
    hist = load_history()

    for tr in trends:
        title = tr["title"]
        if not is_safe_topic(title):
            continue
        k = topic_key(title)
        if k in hist["items"]:
            continue
        print(f"Publishing Google Trend Line-2: {title}")
        try:
            res = publish_article(
                topic=title,
                source_summary=tr["context"],
                mode="discover",
                show_in_rss=0,
                extra_tags=["جدید امروز"],
                with_audio=True,
                user_id=24,
            )
            print("Result:", res.get("status"), res.get("slug", res))
            if res.get("status") == "success":
                hist["items"][k] = {"ts": time.time(), "title": title, "mode": "discover"}
                break
        except Exception as e:
            print("Publish error:", e)
    save_history(hist)


if __name__ == "__main__":
    main()
