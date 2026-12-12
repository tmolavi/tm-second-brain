#!/usr/bin/env python3
"""Live Browser (Playwright Chromium + GA4 UTM Tracking) & Web Competitor Research tools
for Pooya Motamedi AI Surplus Council v3.0.

Every page opened by a council member carries an explicit member-specific UTM query:
  ?utm_source=pooya_council&utm_medium=ai_council_browser&utm_campaign=<session_id>&utm_content=<member_id>
Because it uses real headless Chromium (when available), GA4 JavaScript executes and
records the exact visit per agent in Google Analytics.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import os
import pathlib
import re
import ssl
import time
import urllib.parse
import urllib.request
from typing import Any

HERMES_HOME = pathlib.Path(os.getenv("HERMES_HOME", "/home/taqi/.hermes"))
COUNCIL_DIR = pathlib.Path(os.getenv("POOYA_COUNCIL_DIR", str(HERMES_HOME / "memories" / "pooya_council")))
UTM_LOG_PATH = COUNCIL_DIR / "council_utm_visits.jsonl"


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def append_utm(url: str, member_id: str, session_id: str) -> str:
    parts = urllib.parse.urlsplit(url.strip())
    q = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
    q["utm_source"] = ["pooya_council"]
    q["utm_medium"] = ["ai_council_browser"]
    q["utm_campaign"] = [session_id]
    q["utm_content"] = [member_id]
    new_query = urllib.parse.urlencode({k: v[-1] for k, v in q.items()}, doseq=False)
    safe_path = urllib.parse.quote(urllib.parse.unquote(parts.path or "/"), safe="/:@!$&'()*+,;=-._~")
    return urllib.parse.urlunsplit((parts.scheme or "https", parts.netloc, safe_path, new_query, ""))


def _log_utm_visit(entry: dict[str, Any]) -> None:
    COUNCIL_DIR.mkdir(parents=True, exist_ok=True)
    with UTM_LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def browse_page_with_utm(
    url: str,
    member_id: str,
    session_id: str,
    *,
    mobile: bool = True,
    timeout_ms: int = 22000,
) -> dict[str, Any]:
    """Open a live page in real headless Chromium with member-specific UTM so GA4 logs it,
    and extract concrete UI/UX, CTA, Schema, SEO, and technical diagnostics."""
    utm_url = append_utm(url, member_id, session_id)
    t0 = time.monotonic()
    result: dict[str, Any] = {
        "ok": False,
        "engine": "playwright_chromium",
        "member_id": member_id,
        "session_id": session_id,
        "raw_url": url,
        "utm_url": utm_url,
        "viewport": "mobile_390x844" if mobile else "desktop_1440x900",
        "visited_at": utc_now_iso(),
    }

    try:
        from playwright.sync_api import sync_playwright

        console_errors: list[str] = []
        failed_requests: list[str] = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            vp = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900}
            ua = (
                "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
                "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
                if mobile
                else "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
            )
            ctx = browser.new_context(viewport=vp, user_agent=ua, locale="fa-IR")
            page = ctx.new_page()
            page.on("console", lambda m: console_errors.append(m.text[:140]) if m.type == "error" else None)
            page.on("requestfailed", lambda r: failed_requests.append(r.url[:120]))

            resp = page.goto(utm_url, wait_until="domcontentloaded", timeout=timeout_ms)
            # Wait briefly so GA4 / gtag / GTM executes and dispatches the UTM page_view hit
            page.wait_for_timeout(2600)

            diag = page.evaluate(
                """() => {
                    const imgs = Array.from(document.querySelectorAll('img'));
                    const brokenImgs = imgs.filter(i => i.complete && i.naturalWidth === 0).length;
                    const missingAlt = imgs.filter(i => !(i.getAttribute('alt') || '').trim()).length;
                    const scrollW = document.documentElement.scrollWidth;
                    const innerW = window.innerWidth;
                    const h1 = Array.from(document.querySelectorAll('h1')).map(e => e.innerText.trim()).filter(Boolean);
                    const h2 = Array.from(document.querySelectorAll('h2')).map(e => e.innerText.trim()).filter(Boolean).slice(0, 10);
                    const metaDesc = (document.querySelector('meta[name="description"]') || {}).content || '';
                    const canonical = (document.querySelector('link[rel="canonical"]') || {}).href || '';
                    const robots = (document.querySelector('meta[name="robots"]') || {}).content || '';
                    const schemas = [];
                    document.querySelectorAll('script[type="application/ld+json"]').forEach(s => {
                        try {
                            const walk = (o) => {
                                if (Array.isArray(o)) o.forEach(walk);
                                else if (o && typeof o === 'object') {
                                    if (o['@type']) {
                                        if (Array.isArray(o['@type'])) schemas.push(...o['@type']);
                                        else schemas.push(String(o['@type']));
                                    }
                                    Object.values(o).forEach(walk);
                                }
                            };
                            walk(JSON.parse(s.textContent || '{}'));
                        } catch (e) {}
                    });
                    const clickables = Array.from(document.querySelectorAll('a, button'));
                    const aboveFoldCtas = [];
                    let smallTargets = 0;
                    for (const el of clickables) {
                        const r = el.getBoundingClientRect();
                        if (r.width <= 0 || r.height <= 0) continue;
                        if (r.top >= 0 && r.top < window.innerHeight) {
                            if (r.height < 36 || r.width < 36) smallTargets++;
                            const txt = (el.innerText || '').trim().replace(/\\s+/g, ' ');
                            const href = el.getAttribute('href') || '';
                            if (txt || href.startsWith('tel:') || href.includes('wa.me')) {
                                aboveFoldCtas.push({text: txt.slice(0, 50), href: href.slice(0, 90)});
                            }
                        }
                    }
                    const allHrefs = clickables.map(a => a.getAttribute('href') || '');
                    const hasWhatsApp = allHrefs.some(h => h.includes('wa.me') || h.toLowerCase().includes('whatsapp'));
                    const hasTel = allHrefs.some(h => h.startsWith('tel:'));
                    const hasAppointment = allHrefs.some(h => h.includes('/appointment'));
                    const forms = Array.from(document.querySelectorAll('form'));
                    const visibleInputs = document.querySelectorAll('form input:not([type="hidden"]), form textarea, form select').length;
                    const bodyText = (document.body ? document.body.innerText : '').replace(/\\s+/g, ' ').trim();
                    const words = bodyText ? bodyText.split(' ').length : 0;
                    const gaFired = !!(window.gtag || window.dataLayer || window.ga || document.querySelector('script[src*="googletagmanager"]'));
                    return {
                        title: document.title || '',
                        meta_description: metaDesc.slice(0, 220),
                        canonical: decodeURI(canonical || ''),
                        robots,
                        h1,
                        h2,
                        schema_types: Array.from(new Set(schemas)).slice(0, 18),
                        rendered_words: words,
                        excerpt: bodyText.slice(0, 900),
                        mobile_overflow: scrollW > innerW + 2,
                        scroll_width: scrollW,
                        inner_width: innerW,
                        img_count: imgs.length,
                        broken_imgs: brokenImgs,
                        missing_alt: missingAlt,
                        small_tap_targets_above_fold: smallTargets,
                        above_fold_ctas: aboveFoldCtas.slice(0, 10),
                        has_whatsapp_on_page: hasWhatsApp,
                        has_tel_on_page: hasTel,
                        has_appointment_on_page: hasAppointment,
                        forms_count: forms.length,
                        visible_form_inputs: visibleInputs,
                        ga_detected: gaFired
                    };
                }"""
            )
            browser.close()

        result.update(diag)
        result["ok"] = True
        result["http_status"] = resp.status if resp else 0
        result["load_ms"] = round((time.monotonic() - t0) * 1000.0, 1)
        result["console_errors_count"] = len(console_errors)
        result["console_errors_sample"] = console_errors[:4]
        result["failed_requests_count"] = len(failed_requests)
    except Exception as exc:
        result["error"] = str(exc)[:240]
        result["load_ms"] = round((time.monotonic() - t0) * 1000.0, 1)

    _log_utm_visit({
        "ts": result["visited_at"],
        "session_id": session_id,
        "member_id": member_id,
        "utm_url": utm_url,
        "ok": result["ok"],
        "http_status": result.get("http_status", 0),
        "ga_detected": result.get("ga_detected", False),
        "load_ms": result.get("load_ms", 0),
    })
    return result


def format_browser_observation(obs: dict[str, Any]) -> str:
    if not obs.get("ok"):
        return f"[گزارش مرورگر زنده {obs['member_id']} روی {obs['raw_url']}] خطا: {obs.get('error','')}"
    ctas = ", ".join(f"{c['text']}({c['href']})" for c in obs.get("above_fold_ctas", [])[:6]) or "هیچ دکمه واضحی دیده نشد"
    return (
        f"[مشاهده زنده مرورگر Chromium توسط `{obs['member_id']}` | UTM ثبت‌شده: `{obs['utm_url']}`]\n"
        f"- HTTP `{obs.get('http_status')}` | زمان بارگذاری: `{obs.get('load_ms')}ms` | GA4 فعال: `{obs.get('ga_detected')}` | کلمات رندرشده: `{obs.get('rendered_words')}`\n"
        f"- Title: `{obs.get('title')}` | Robots: `{obs.get('robots')}`\n"
        f"- H1: {obs.get('h1')} | نمونه H2: {obs.get('h2', [])[:5]}\n"
        f"- UI/UX موبایل (`{obs.get('viewport')}`): سرریز افقی=`{obs.get('mobile_overflow')}` ({obs.get('scroll_width')}/{obs.get('inner_width')}px) | "
        f"تصاویر=`{obs.get('img_count')}` (خراب=`{obs.get('broken_imgs')}`, بدون Alt=`{obs.get('missing_alt')}`) | "
        f"دکمه‌های ریز بالای صفحه=`{obs.get('small_tap_targets_above_fold')}` | فرم=`{obs.get('forms_count')}` (فیلدهای قابل رویت=`{obs.get('visible_form_inputs')}`)\n"
        f"- تبدیل (CRO): واتساپ در صفحه=`{obs.get('has_whatsapp_on_page')}` | تماس tel=`{obs.get('has_tel_on_page')}` | نوبت=`{obs.get('has_appointment_on_page')}`\n"
        f"- دکمه‌های دیده‌شده در نمای اول موبایل (Above-the-Fold): {ctas}\n"
        f"- اسکیماها: {obs.get('schema_types', [])[:12]} | خطاهای کنسول: `{obs.get('console_errors_count')}`"
    )


def web_research_live(query: str, member_id: str, max_results: int = 6) -> dict[str, Any]:
    """Live Persian/Global web & competitor SERP research (Brave Search + Bing fallback, zero API cost)."""
    from bs4 import BeautifulSoup

    t0 = time.monotonic()
    ctx = ssl.create_default_context()
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept-Language": "fa-IR,fa;q=0.9,en;q=0.8",
    }
    skip_domains = ("brave.com", "hackerone.com", "microsoft.com", "bing.com", "go.microsoft.com")
    results: list[dict[str, str]] = []
    seen_keys: set[tuple[str, str]] = set()
    err = ""

    q_enc = urllib.parse.quote(query)
    endpoints = [
        ("brave", f"https://search.brave.com/search?q={q_enc}"),
        ("bing", f"https://www.bing.com/search?q={q_enc}&setlang=fa"),
    ]
    for _engine, url in endpoints:
        if len(results) >= max_results:
            break
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                raw = resp.read(350_000).decode("utf-8", errors="replace")
            soup = BeautifulSoup(raw, "html.parser")
            for a in soup.select('a[href^="http"]'):
                href = a.get("href", "")
                dom = urllib.parse.urlsplit(href).netloc.lower()
                if not dom or any(sd in dom for sd in skip_domains):
                    continue
                title_c = a.get_text(" ", strip=True)
                if len(title_c) < 12:
                    continue
                key = (dom, title_c[:45])
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                parent = a.find_parent(["div", "li"], class_=lambda c: c and any(k in str(c) for k in ("snippet", "result", "b_algo")))
                snip_c = parent.get_text(" ", strip=True) if parent else ""
                results.append({
                    "title": title_c[:120],
                    "domain": dom,
                    "url": urllib.parse.unquote(href)[:180],
                    "snippet": snip_c[:240],
                })
                if len(results) >= max_results:
                    break
        except Exception as exc:
            err = str(exc)[:180]

    return {
        "ok": len(results) > 0,
        "member_id": member_id,
        "query": query,
        "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
        "results": results,
        "error": err,
    }


def format_research_observation(res: dict[str, Any]) -> str:
    if not res.get("ok"):
        return f"[تحقیق وب `{res['member_id']}` برای «{res['query']}»] نتیجه‌ای برنگشت ({res.get('error','empty')})."
    lines = [f"[یافته‌های زنده وب/رقبا توسط `{res['member_id']}` برای کوئری «{res['query']}» ({res['latency_ms']}ms)]:"]
    for i, item in enumerate(res["results"], 1):
        lines.append(f"  {i}. [{item['domain']}] {item['title']} — {item['snippet']}")
    return "\n".join(lines)


def extract_tool_requests(text: str) -> dict[str, list[str]]:
    """Extract live mid-session tool directives emitted by any council member or the Chair:
      [BROWSE: https://...]
      [RESEARCH: query text]
      [ASK_SPECIALIST: council-obs-seo | question]
      [ASK_SKILL: skill-name | question]
      [SUMMON_AGENT: agent-id | question]
      [INVITE: agent1, agent2, ...]
      [ASK_GUEST: question]
    """
    browses = [m.strip() for m in re.findall(r"\[BROWSE:\s*(https?://[^\]\s]+)\s*\]", text, flags=re.I)]
    researches = [m.strip() for m in re.findall(r"\[RESEARCH:\s*([^\]]+?)\s*\]", text, flags=re.I)]
    specialists = [m.strip() for m in re.findall(r"\[ASK_SPECIALIST:\s*([^\]]+?)\s*\]", text, flags=re.I)]
    skills = [m.strip() for m in re.findall(r"\[ASK_SKILL:\s*([^\]]+?)\s*\]", text, flags=re.I)]
    summon_agents = [m.strip() for m in re.findall(r"\[SUMMON_AGENT:\s*([^\]]+?)\s*\]", text, flags=re.I)]
    invites_raw = re.findall(r"\[INVITE:\s*([^\]]+?)\s*\]", text, flags=re.I)
    invites: list[str] = []
    for chunk in invites_raw:
        for tok in re.split(r"[,،|\s]+", chunk.strip()):
            tok = tok.strip("`'\" ")
            if tok and tok not in invites:
                invites.append(tok)
    guests = [m.strip() for m in re.findall(r"\[ASK_GUEST:\s*([^\]]+?)\s*\]", text, flags=re.I)]
    return {
        "browse": browses[:3],
        "research": researches[:3],
        "specialist": specialists[:3],
        "skill": skills[:3],
        "summon_agent": summon_agents[:4],
        "invite": invites[:8],
        "guest": guests[:2],
    }
