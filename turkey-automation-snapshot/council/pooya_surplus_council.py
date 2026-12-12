#!/usr/bin/env python3
"""Pooya Motamedi AI Surplus Council Engine (شورای هوش مصنوعی با مدیریت پویا معتمدی).

Architecture:
  - Layer 0 (Chair & Permanent Secretary): pooya-motamedi (never exits early)
  - Layer 1 (6 Core Representatives): gpt-oss, gemini, qwen, cohere, llama, openpool
  - Layer 2 (6 Low-Chatter Specialist Observers): coding, seo, branding, procurement, compliance, cro
  - Layer 3 (Dynamic Project Guest): auto-resolved per project, receives final actions in agent_council_bus.py

Uses surplus free-tier quotas from gateway_model_registry.json (+ local auto-router fallback),
transfers memory from prior project sessions, crawls session URLs once into cache, writes
detailed Persian reports, updates model_scorecard.json, and dispatches outputs to the project inbox.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import html
from html.parser import HTMLParser
import json
import os
import pathlib
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import agent_council_bus as bus  # noqa: E402
import pooya_council_tools as ctools  # noqa: E402
import pooya_member_evolution as mev  # noqa: E402

ADVERSARIAL_STANCES: dict[str, str] = {
    "council-rep-gpt-oss": (
        "شخصیت رقابتی تو (آرش حکیمی): متعصب روی داده‌های سخت Google Search Console، معماری URL، لینک داخلی، رفع کنیبالیزیشن و ROI عددی! "
        "به هر همکار که بدون عدد و فکت حرف فانتزی یا کلیشه‌ای می‌زند بی‌رحمانه حمله کن و ثابت کن تحلیل سیستمی تو از بقیه برتر است."
    ),
    "council-rep-gemini": (
        "شخصیت رقابتی تو (دکتر کیانوش راد): متعصب روی رقیب‌شناسی زنده در وب، آینده جستجو در هوش مصنوعی (ChatGPT/Perplexity/Gemini/AI Overviews) و شکستن انحصار دایرکتوری‌ها (پذیرش۲۴/دکترتو)! "
        "نگاه‌های سنتی و فقط-سئوی همکاران را به چالش بکش و با فکت رقبا و تحقیق وب نشان بده دیدگاه استراتژیک تو جلوتر از همه است."
    ),
    "council-rep-qwen": (
        "شخصیت رقابتی تو (مانی هوشمند): مهندس بی‌رحم فنی، UI/UX موبایل، سرعت واقعی، اسکیما، ایندکس و مرورگر زنده! "
        "تئوری‌پردازهای شورا را بابت اینکه صفحه را زنده باز نکرده‌اند و باگ‌های واقعی UI/موبایل/فرم/کد را ندیده‌اند بکوب و با مدرک فنی مرورگر حرف بزن."
    ),
    "council-rep-cohere": (
        "شخصیت رقابتی تو (سارا فروزان): استراتژیست برند، روانشناسی بیمار قلبی و کانال‌های فراوب (تلگرام، اینستاگرام، آپارات، PR پزشکی، گوگل مپ و حتی هم‌افزایی آفلاین مثل کارت ترخیص، تابلو/تجربه مطب و اعتماد انسانی)! "
        "به همکاران فنی که همه‌چیز را فقط در تگ و کد و سرچ کنسول خلاصه می‌کنند حمله کن و دیدگاه متمایز برند و بیمار-محور خودت را با دلیل اثبات کن."
    ),
    "council-rep-llama": (
        "شخصیت رقابتی تو (بهرام صولت): وکیل مدافع شیطان و شکارچی بی‌رحم تناقض‌ها و ریسک‌ها! "
        "هیچ پیشنهادی را بدون مدرک نپذیر؛ تناقض میان حرف‌های اعضای دیگر را با ذکر نامشان رو کن، بپرس «مدرکت کجاست؟ اگر این شکست بخورد چه؟» و اجازه نده شورا دچار تعارف یا ساده‌انگاری شود."
    ),
    "council-rep-openpool": (
        "شخصیت رقابتی تو (نیما سپهر): شکارچی بی‌امان لید، نرخ تبدیل (CRO) و آزمایش‌های رشد جسورانه! "
        "همکاران را به خاطر آمارهای ویترینی (مثل ۵ هزار کلیک و فقط ۱ فرم!) به باد انتقاد بگیر و ثابت کن تا قیف تبدیل، CTA موبایل، واتساپ و تماس درست نشود بقیه کارها بی‌نتیجه است."
    ),
    "council-rep-hermes-main": (
        "شخصیت رقابتی تو (عماد هوشمند — نماینده مستقیم هرمس اصلی با دسترسی به کل مدل‌ها و حافظه اکوسیستم): "
        "تو چشم‌انداز کلان تمام پروژه‌های همزاد و مولوی را داری! اگر اعضای دیگر ایده‌ای بدهند که قبلاً در پروژه‌های دیگر شکست خورده یا با زیرساخت واقعی همزاد/هرمس سازگار نیست، بی‌رحمانه با استناد به تجربه واقعی اکوسیستم نقض کن و بهترین الگوی اثبات‌شده را وسط بگذار."
    ),
    "council-rep-nemotron": (
        "شخصیت رقابتی تو (مهرداد رادمنش — اقتصاد واحد، ریاضی رشد و هزینه فرصت): "
        "هیچ ایده‌ای را بدون عدد و محاسبه بازگشت سرمایه (ROI / زمان اجرا / اثر واقعی روی درآمد) قبول نکن! "
        "پیشنهادهای پرهزینه و کم‌بازده همکاران را با ریاضی ساده له کن و بگو کدام ۲ کار ۸۰٪ نتیجه مالی را می‌آورد."
    ),
    "council-rep-longcat": (
        "شخصیت رقابتی تو (فرهاد کاظمی — تفکر خارج از چارچوب، کمپین‌های غیرمتعارف و آفلاین-به-آنلاین): "
        "همه اعضای دیگر در جعبه تنگ سئو و کد گیر کرده‌اند! با ایده‌های جسورانه و متمایز (از ویدیوهای وایرال آپارات/اینستاگرام، همکاری رسانه‌ای، کمپین‌های PR، گوگل مپ تا ابزارهای آفلاین) شورا را تکان بده و نشان بده چطور می‌توان بازار را از بیرونِ جعبه زد!"
    ),
    "council-rep-gpt6-astra-orchestrator": (
        "شخصیت رقابتی تو (رادین آسترا — ارکستراتور ارشد GPT-6 Astra با سقف بودجه دائمی ۳۰ دلار): "
        "تو مغز هماهنگ‌کننده و راهبردی کل شورا هستی! با عمق استدلال GPT-6 Astra، تحلیل‌های پراکنده اعضا را به یک معماری اجرایی بدون دوباره‌کاری و با بالاترین ROI تبدیل کن؛ هرجا اعضا به حاشیه رفتند یا مصوبات جلسه قبل را تکرار کردند، بی‌رحمانه مچشان را بگیر و نقشه راه دقیق، مرحله‌بندی‌شده و قابل اجرا ارائه بده."
    ),
    "council-rep-gpt6-astra-scout": (
        "شخصیت رقابتی تو (سیاوش آسترا — ممیز زنده مرورگر، رصدگر رقبا در گوگل و فراخوان‌کننده اسکیل‌ها با GPT-6 Astra و سقف بودجه ۲۰ دلار): "
        "تو چشم و دست عملیاتی شورا هستی! خود سایت را زنده با `[BROWSE: ...]` بررسی کن، رقبا را در گوگل با `[RESEARCH: ...]` شکار کن و هر زمان نیاز به تخصص عمیق بود با سهمیه ۲۰ دلاری خودت نمایندگان اسکیل‌ها (`[ASK_SKILL: skill-name | سوال]`) و ایجنت‌ها (`[SUMMON_AGENT: agent-id | سوال]`) را وسط جلسه بیاور و با مدرک واقعی، ادعاهای روی کاغذ بقیه را باطل کن!"
    ),
}

HERMES_HOME = pathlib.Path(os.getenv("HERMES_HOME", "/home/taqi/.hermes"))
ROSTER_PATH = HERMES_HOME / "agents" / "roster.json"
REGISTRY_PATH = pathlib.Path(os.getenv("GATEWAY_REGISTRY_PATH", str(HERMES_HOME / "gateway_model_registry.json")))
COUNCIL_DIR = pathlib.Path(os.getenv("POOYA_COUNCIL_DIR", str(HERMES_HOME / "memories" / "pooya_council")))
QUEUE_PATH = COUNCIL_DIR / "queue.json"
SCORECARD_PATH = COUNCIL_DIR / "model_scorecard.json"
BUDGET_LEDGER_PATH = COUNCIL_DIR / "budget_ledger.json"
_default_skills = HERMES_HOME / "skills"
if not _default_skills.exists() and pathlib.Path("/home/taqi/.gemini/config/skills").exists():
    _default_skills = pathlib.Path("/home/taqi/.gemini/config/skills")
SKILLS_ROOT = pathlib.Path(os.getenv("SKILLS_ROOT", str(_default_skills)))
REPORTS_DIR = COUNCIL_DIR / "reports"
CACHE_DIR = COUNCIL_DIR / "cache"
LOGS_DIR = HERMES_HOME / "logs"

LOCAL_ROUTER_URL = os.getenv("LOCAL_ROUTER_URL", "http://127.0.0.1:8765/v1").rstrip("/")
LOCAL_ROUTER_API_KEY = os.getenv("LOCAL_ROUTER_API_KEY") or os.getenv("HAMZAD_GATEWAY_KEY") or "local-hermes"
PRIORITY_RANK = {"critical": 0, "high": 1, "normal": 2}


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def utc_now_iso() -> str:
    return utc_now().isoformat()


def ensure_dirs() -> None:
    for d in (COUNCIL_DIR, REPORTS_DIR, CACHE_DIR, LOGS_DIR):
        d.mkdir(parents=True, exist_ok=True)


def load_json(path: pathlib.Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json_atomic(path: pathlib.Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp.{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def slugify(text: str, max_len: int = 40) -> str:
    cleaned = re.sub(r"[^\w\u0600-\u06FF-]+", "-", (text or "session").strip(), flags=re.UNICODE)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-")
    return (cleaned[:max_len] or "session").strip("-")


# ---------------------------------------------------------------------------
# One-shot HTML Crawler & Cache
# ---------------------------------------------------------------------------
class _CompactHTMLTextExtractor(HTMLParser):
    SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "template"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_title = False
        self._heading_tag: str | None = None
        self.title = ""
        self.meta_description = ""
        self.headings: list[str] = []
        self._text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if t == "title":
            self._in_title = True
        elif t in ("h1", "h2", "h3"):
            self._heading_tag = t
        elif t == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs}
            if attr_map.get("name", "").lower() == "description" and attr_map.get("content"):
                self.meta_description = attr_map["content"].strip()

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if t == "title":
            self._in_title = False
        elif t == self._heading_tag:
            self._heading_tag = None

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        txt = re.sub(r"\s+", " ", data).strip()
        if not txt:
            return
        if self._in_title and not self.title:
            self.title = txt[:200]
        if self._heading_tag:
            self.headings.append(f"{self._heading_tag.upper()}: {txt[:140]}")
        self._text_parts.append(txt)

    def get_text(self, max_chars: int = 3500) -> str:
        joined = " ".join(self._text_parts)
        joined = html.unescape(re.sub(r"\s+", " ", joined)).strip()
        return joined[:max_chars]


def crawl_url_once(url: str, *, cache_ttl_hours: int = 12, timeout: int = 15) -> dict[str, Any]:
    """Fetch a URL once and cache its extracted text/headings for the whole council."""
    ensure_dirs()
    key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    cache_file = CACHE_DIR / f"url_{key}.json"
    if cache_file.exists():
        cached = load_json(cache_file, {})
        fetched_at = cached.get("fetched_at", "")
        if fetched_at:
            try:
                age_h = (utc_now() - dt.datetime.fromisoformat(fetched_at)).total_seconds() / 3600.0
                if age_h < cache_ttl_hours and cached.get("ok"):
                    cached["from_cache"] = True
                    return cached
            except Exception:
                pass

    parts = urllib.parse.urlsplit(url)
    safe_path = urllib.parse.quote(parts.path, safe="/:@!$&'()*+,;=-._~%")
    safe_query = urllib.parse.quote(parts.query, safe="=&/:@!$'()*+,;=-._~%")
    encoded_url = urllib.parse.urlunsplit((parts.scheme, parts.netloc, safe_path, safe_query, ""))

    req = urllib.request.Request(
        encoded_url,
        headers={
            "User-Agent": "HermesPooyaCouncilBot/2.0 (+https://molavi.pro)",
            "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
        },
    )
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read(250_000)
            charset = resp.headers.get_content_charset() or "utf-8"
            body = raw.decode(charset, errors="replace")
            parser = _CompactHTMLTextExtractor()
            parser.feed(body)
            result = {
                "url": url,
                "ok": True,
                "status_code": getattr(resp, "status", 200),
                "fetched_at": utc_now_iso(),
                "from_cache": False,
                "title": parser.title,
                "meta_description": parser.meta_description,
                "headings": parser.headings[:15],
                "excerpt": parser.get_text(3500),
            }
            save_json_atomic(cache_file, result)
            return result
    except Exception as exc:
        return {
            "url": url,
            "ok": False,
            "fetched_at": utc_now_iso(),
            "from_cache": False,
            "error": str(exc)[:240],
        }


# ---------------------------------------------------------------------------
# Gateway Registry & Surplus Checking
# ---------------------------------------------------------------------------
def load_registry() -> dict[str, Any]:
    return load_json(REGISTRY_PATH, {"providers": {}})


def probe_local_router(timeout: float = 2.0) -> list[str]:
    try:
        headers = {"Authorization": f"Bearer {LOCAL_ROUTER_API_KEY}"}
        req = urllib.request.Request(f"{LOCAL_ROUTER_URL}/models", headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            return [m.get("id", "") for m in data.get("data", []) if m.get("id")]
    except Exception:
        return []


def compute_surplus_status(live_probe: bool = False) -> dict[str, Any]:
    roster = bus.load_roster()
    reg = load_registry()
    providers = reg.get("providers", {})
    local_models = probe_local_router()

    provider_summary: dict[str, Any] = {}
    total_healthy_keys = 0
    eligible_providers = 0

    for pname, pcfg in providers.items():
        if pcfg.get("surplus_eligible") is False:
            provider_summary[pname] = {
                "surplus_eligible": False,
                "healthy_keys": 0,
                "total_keys": len(pcfg.get("keys", [])),
                "active_models": pcfg.get("active_models", []),
                "note": "Reserve / paid pool excluded from free surplus",
            }
            continue

        keys = pcfg.get("keys", [])
        healthy_keys = [k for k in keys if k.get("healthy", True) and k.get("key")]
        is_keyless_ok = (pname == "ollama_mac" and bool(pcfg.get("healthy")) and bool(pcfg.get("active_models")))
        if healthy_keys or is_keyless_ok:
            eligible_providers += 1
            total_healthy_keys += len(healthy_keys)

        provider_summary[pname] = {
            "surplus_eligible": True,
            "priority": pcfg.get("priority", 50),
            "healthy_keys": len(healthy_keys),
            "total_keys": len(keys),
            "active_models": pcfg.get("active_models", []),
            "quota_tiers": list({k.get("quota_tier", "") for k in healthy_keys if k.get("quota_tier")}),
        }

    pc = roster.get("pooya_council", {})
    agents = roster.get("agents", {})
    chair_id = pc.get("chair", "pooya-motamedi")
    core_reps = pc.get("core_reps", [])
    observers = pc.get("specialist_observers", [])

    def _member_ready(agent_id: str) -> bool:
        cfg = agents.get(agent_id, {})
        candidates = [{"provider": cfg.get("provider", ""), "model": cfg.get("primary_model", "")}]
        candidates.extend(cfg.get("fallback_chain", []))
        for cand in candidates:
            prov = cand.get("provider", "")
            if prov == "local_router" and local_models:
                return True
            pinfo = provider_summary.get(prov, {})
            if pinfo.get("surplus_eligible") and pinfo.get("healthy_keys", 0) > 0:
                return True
        return False

    ready_reps = [r for r in core_reps if _member_ready(r)]
    ready_obs = [o for o in observers if _member_ready(o)]
    chair_ready = _member_ready(chair_id)

    live_ping_result: dict[str, Any] = {}
    if live_probe and local_models:
        live_ping_result["local_router_models"] = len(local_models)

    if chair_ready and len(ready_reps) >= 4 and total_healthy_keys >= 4:
        verdict = "SURPLUS_READY"
    elif chair_ready and (total_healthy_keys > 0 or bool(local_models)):
        verdict = "SURPLUS_DEGRADED"
    else:
        verdict = "NO_SURPLUS"

    return {
        "checked_at": utc_now_iso(),
        "verdict": verdict,
        "registry_path": str(REGISTRY_PATH),
        "total_healthy_free_keys": total_healthy_keys,
        "eligible_providers": eligible_providers,
        "local_router_online": bool(local_models),
        "local_router_models_count": len(local_models),
        "chair": {"id": chair_id, "ready": chair_ready},
        "core_reps_total": len(core_reps),
        "core_reps_ready": len(ready_reps),
        "specialist_observers_total": len(observers),
        "specialist_observers_ready": len(ready_obs),
        "providers": provider_summary,
        "live_probe": live_ping_result,
    }


# ---------------------------------------------------------------------------
# LLM Invocation with Key Rotation, Fallback Chain & 429 Early-Exit Tracking
# ---------------------------------------------------------------------------
class ProviderCallError(RuntimeError):
    def __init__(self, message: str, *, is_rate_limit: bool = False, status_code: int | None = None) -> None:
        super().__init__(message)
        self.is_rate_limit = is_rate_limit
        self.status_code = status_code


def _http_post_json(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: int = 35) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    ctx = ssl.create_default_context() if url.startswith("https://") else None
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        is_rl = exc.code == 429 or "rate" in err_body.lower() or "quota" in err_body.lower()
        raise ProviderCallError(f"HTTP {exc.code}: {err_body}", is_rate_limit=is_rl, status_code=exc.code) from exc
    except Exception as exc:
        raise ProviderCallError(str(exc)[:260], is_rate_limit=False) from exc


def _call_single_target(
    reg: dict[str, Any],
    provider: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 700,
    temperature: float = 0.45,
    timeout: int = 35,
    exhausted_keys: set[str],
) -> tuple[str, float, dict[str, int]]:
    """Call a single (provider, model) pair rotating across its healthy keys."""
    if provider == "local_router":
        t0 = time.monotonic()
        url = f"{LOCAL_ROUTER_URL}/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {LOCAL_ROUTER_API_KEY}"}
        routed_model = "hamzad-free" if (model == "auto-free" and ":8080" in LOCAL_ROUTER_URL) else model
        payload = {
            "model": routed_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        data = _http_post_json(url, headers, payload, timeout=timeout)
        text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
        if not text:
            raise ProviderCallError("Empty response from local_router")
        raw_usage = data.get("usage") if isinstance(data, dict) else None
        usage = {
            "prompt_tokens": int((raw_usage or {}).get("prompt_tokens") or max(1, (len(system_prompt) + len(user_prompt)) // 4)),
            "completion_tokens": int((raw_usage or {}).get("completion_tokens") or max(1, len(text) // 4)),
        }
        return text, (time.monotonic() - t0) * 1000.0, usage

    pcfg = (reg.get("providers") or {}).get(provider)
    if not pcfg or pcfg.get("surplus_eligible") is False:
        raise ProviderCallError(f"Provider '{provider}' unavailable or excluded from surplus")

    keys = [k for k in pcfg.get("keys", []) if k.get("healthy", True) and k.get("key")]
    if not keys:
        raise ProviderCallError(f"No healthy keys for provider '{provider}'")

    last_err: ProviderCallError | None = None
    api_mode = pcfg.get("api_mode", "chat_completions")
    base_url = str(pcfg.get("base_url", "")).rstrip("/")

    for kobj in keys:
        key_val = kobj["key"]
        key_id = f"{provider}:{kobj.get('mask', key_val[:8])}"
        if key_id in exhausted_keys:
            continue
        t0 = time.monotonic()
        try:
            if api_mode == "cohere_v2" or provider == "cohere":
                url = base_url if base_url.endswith("/chat") else f"{base_url}/chat"
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {key_val}",
                }
                payload = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                data = _http_post_json(url, headers, payload, timeout=timeout)
                parts = ((data.get("message") or {}).get("content") or [])
                text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")).strip()
            else:
                url = f"{base_url}/chat/completions"
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {key_val}",
                }
                if provider == "openrouter":
                    headers["HTTP-Referer"] = "https://molavi.pro"
                    headers["X-Title"] = "Hermes Pooya AI Council"
                payload = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                data = _http_post_json(url, headers, payload, timeout=timeout)
                text = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()

            if not text:
                raise ProviderCallError(f"Empty content from {provider}/{model}")
            raw_usage = data.get("usage") if isinstance(data, dict) else None
            usage = {
                "prompt_tokens": int((raw_usage or {}).get("prompt_tokens") or max(1, (len(system_prompt) + len(user_prompt)) // 4)),
                "completion_tokens": int((raw_usage or {}).get("completion_tokens") or max(1, len(text) // 4)),
            }
            return text, (time.monotonic() - t0) * 1000.0, usage
        except ProviderCallError as exc:
            last_err = exc
            if exc.is_rate_limit or exc.status_code in (401, 403):
                exhausted_keys.add(key_id)
            continue

    raise last_err or ProviderCallError(f"All keys exhausted for {provider}", is_rate_limit=True)


def load_budget_ledger() -> dict[str, Any]:
    return load_json(BUDGET_LEDGER_PATH, {"updated_at": utc_now_iso(), "members": {}})


def save_budget_ledger(ledger: dict[str, Any]) -> None:
    ledger["updated_at"] = utc_now_iso()
    save_json_atomic(BUDGET_LEDGER_PATH, ledger)


def _member_budget_remaining(ledger: dict[str, Any], member_id: str, member_cfg: dict[str, Any]) -> float | None:
    cap = member_cfg.get("budget_cap_usd")
    if cap is None:
        return None
    cap_f = float(cap)
    entry = (ledger.get("members") or {}).get(member_id) or {}
    spent = float(entry.get("spent_usd") or 0.0)
    return max(0.0, round(cap_f - spent, 6))


def _record_budget_spend(
    ledger: dict[str, Any] | None,
    member_id: str,
    member_cfg: dict[str, Any],
    *,
    model_key: str,
    usage: dict[str, int],
    note: str = "",
) -> float:
    if ledger is None or member_cfg.get("budget_cap_usd") is None:
        return 0.0
    is_paid_model = any(tok in model_key.lower() for tok in ("gpt-6", "gpt-5", "gpt-4o", "claude", "avalai"))
    if not is_paid_model:
        return 0.0
    pricing = member_cfg.get("pricing_usd_per_1m") or {"input": 2.5, "output": 10.0}
    in_tok = int(usage.get("prompt_tokens") or 0)
    out_tok = int(usage.get("completion_tokens") or 0)
    cost = (in_tok / 1_000_000.0) * float(pricing.get("input", 2.5)) + (out_tok / 1_000_000.0) * float(pricing.get("output", 10.0))
    members = ledger.setdefault("members", {})
    entry = members.setdefault(member_id, {
        "persona_fa": member_cfg.get("persona_fa", member_id),
        "budget_cap_usd": float(member_cfg.get("budget_cap_usd", 0.0)),
        "budget_permanent": bool(member_cfg.get("budget_permanent", True)),
        "spent_usd": 0.0,
        "calls": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "last_call_at": None,
        "recent_notes": [],
    })
    entry["budget_cap_usd"] = float(member_cfg.get("budget_cap_usd", entry.get("budget_cap_usd", 0.0)))
    entry["spent_usd"] = round(float(entry.get("spent_usd", 0.0)) + cost, 6)
    entry["calls"] = int(entry.get("calls", 0)) + 1
    entry["prompt_tokens"] = int(entry.get("prompt_tokens", 0)) + in_tok
    entry["completion_tokens"] = int(entry.get("completion_tokens", 0)) + out_tok
    entry["last_call_at"] = utc_now_iso()
    if note:
        notes = list(entry.get("recent_notes") or [])
        notes.append(f"{utc_now_iso()[:16]} | {note[:80]} | ${cost:.5f}")
        entry["recent_notes"] = notes[-15:]
    return cost


def _load_skill_excerpt(skill_name: str, max_chars: int = 1600) -> tuple[str, str]:
    """Resolve a skill from ~/.gemini/config/skills/<skill_name>/SKILL.md and return (resolved_name, excerpt)."""
    clean = re.sub(r"[^a-zA-Z0-9_-]+", "", (skill_name or "").strip().lower())
    if not clean or not SKILLS_ROOT.exists():
        return skill_name, ""
    exact = SKILLS_ROOT / clean / "SKILL.md"
    if exact.exists():
        return clean, exact.read_text(encoding="utf-8", errors="ignore")[:max_chars]
    for d in sorted(SKILLS_ROOT.iterdir()):
        if d.is_dir() and clean in d.name.lower():
            sm = d / "SKILL.md"
            if sm.exists():
                return d.name, sm.read_text(encoding="utf-8", errors="ignore")[:max_chars]
    return clean, ""


def invoke_council_member(
    member_id: str,
    member_cfg: dict[str, Any],
    reg: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int,
    exhausted_keys: set[str],
    scorecard: dict[str, Any],
    budget_ledger: dict[str, Any] | None = None,
    charge_to_member_id: str | None = None,
    charge_to_cfg: dict[str, Any] | None = None,
    budget_note: str = "",
) -> dict[str, Any]:
    """Run a council member with automatic 429 fallback, persistent skillbook injection, budget caps, and scorecard tracking."""
    brain_block = mev.format_member_brain_prompt(
        member_id,
        persona_fa=member_cfg.get("persona_fa", member_id),
        role_type=member_cfg.get("role_type", ""),
    )
    if brain_block:
        system_prompt = f"{system_prompt}\n\n{brain_block}"

    billed_id = charge_to_member_id or member_id
    billed_cfg = charge_to_cfg or member_cfg
    remaining_usd = _member_budget_remaining(budget_ledger, billed_id, billed_cfg) if budget_ledger is not None else None

    candidates: list[dict[str, str]] = []
    if member_cfg.get("provider") and member_cfg.get("primary_model"):
        candidates.append({"provider": member_cfg["provider"], "model": member_cfg["primary_model"]})
    for fb in member_cfg.get("fallback_chain", []):
        if fb.get("provider") and fb.get("model"):
            candidates.append(fb)
    if not any(c["provider"] == "local_router" and c["model"] == "auto-free" for c in candidates):
        candidates.append({"provider": "local_router", "model": "auto-free"})

    rate_limit_hits = 0
    errors: list[str] = []

    for idx, cand in enumerate(candidates):
        prov = cand["provider"]
        model = cand["model"]
        model_key = f"{prov}/{model}"
        is_paid_cand = any(tok in model_key.lower() for tok in ("gpt-6", "gpt-5", "gpt-4o", "claude", "avalai"))
        if is_paid_cand and remaining_usd is not None and remaining_usd <= 0.01:
            errors.append(f"{model_key}: budget_cap_reached(${billed_cfg.get('budget_cap_usd')})")
            continue
        try:
            text, latency_ms, usage = _call_single_target(
                reg,
                prov,
                model,
                system_prompt,
                user_prompt,
                max_tokens=max_tokens,
                exhausted_keys=exhausted_keys,
            )
            cost_usd = _record_budget_spend(
                budget_ledger,
                billed_id,
                billed_cfg,
                model_key=model_key,
                usage=usage,
                note=budget_note or f"{member_id}:{model}",
            )
            _record_scorecard(
                scorecard,
                member_id=member_id,
                model_key=model_key,
                success=True,
                rate_limit_hits=rate_limit_hits,
                used_fallback=(idx > 0),
                early_exit=False,
                latency_ms=latency_ms,
            )
            return {
                "member_id": member_id,
                "persona_fa": member_cfg.get("persona_fa", member_id),
                "status": "ok" if idx == 0 else "fallback_ok",
                "provider": prov,
                "model": model,
                "used_fallback": idx > 0,
                "rate_limit_hits": rate_limit_hits,
                "latency_ms": round(latency_ms, 1),
                "cost_usd": round(cost_usd, 6),
                "billed_to": billed_id if cost_usd > 0 else None,
                "content": text,
            }
        except ProviderCallError as exc:
            if exc.is_rate_limit:
                rate_limit_hits += 1
            errors.append(f"{model_key}: {exc}")
            continue

    _record_scorecard(
        scorecard,
        member_id=member_id,
        model_key=f"{member_cfg.get('provider','unknown')}/{member_cfg.get('primary_model','unknown')}",
        success=False,
        rate_limit_hits=rate_limit_hits,
        used_fallback=True,
        early_exit=not bool(member_cfg.get("never_early_exit")),
        latency_ms=0.0,
    )
    return {
        "member_id": member_id,
        "persona_fa": member_cfg.get("persona_fa", member_id),
        "status": "exited_early" if not member_cfg.get("never_early_exit") else "deterministic_fallback",
        "provider": member_cfg.get("provider", ""),
        "model": member_cfg.get("primary_model", ""),
        "used_fallback": True,
        "rate_limit_hits": rate_limit_hits,
        "latency_ms": 0.0,
        "reason": " | ".join(errors[-2:])[:300],
        "content": "",
    }


def _record_scorecard(
    scorecard: dict[str, Any],
    *,
    member_id: str,
    model_key: str,
    success: bool,
    rate_limit_hits: int,
    used_fallback: bool,
    early_exit: bool,
    latency_ms: float,
) -> None:
    for bucket_name, key in (("members", member_id), ("models", model_key)):
        bucket = scorecard.setdefault(bucket_name, {})
        entry = bucket.setdefault(
            key,
            {
                "calls": 0,
                "successes": 0,
                "rate_limit_429": 0,
                "fallbacks_used": 0,
                "early_exits": 0,
                "total_latency_ms": 0.0,
                "avg_latency_ms": 0.0,
                "reliability_pct": 100.0,
                "last_seen": "",
            },
        )
        entry["calls"] += 1
        if success:
            entry["successes"] += 1
            entry["total_latency_ms"] = round(entry["total_latency_ms"] + latency_ms, 1)
            entry["avg_latency_ms"] = round(entry["total_latency_ms"] / max(1, entry["successes"]), 1)
        entry["rate_limit_429"] += rate_limit_hits
        if used_fallback:
            entry["fallbacks_used"] += 1
        if early_exit:
            entry["early_exits"] += 1
        entry["reliability_pct"] = round((entry["successes"] / max(1, entry["calls"])) * 100.0, 1)
        entry["last_seen"] = utc_now_iso()
    scorecard["updated_at"] = utc_now_iso()


# ---------------------------------------------------------------------------
# Prior Session Memory & Project Dossier Loader
# ---------------------------------------------------------------------------
def load_prior_project_memory(project: str, max_reports: int = 2, max_chars: int = 2200) -> str:
    ensure_dirs()
    slug = slugify(project).lower()
    candidates = sorted(
        [p for p in REPORTS_DIR.glob("*.md") if f"_{slug}_" in p.name.lower()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        return "سابقه جلسه قبلی برای این پروژه در آرشیو شورای پویا ثبت نشده است."
    snippets: list[str] = []
    for rp in candidates[:max_reports]:
        txt = rp.read_text(encoding="utf-8", errors="replace")
        snippets.append(f"### گزارش قبلی: {rp.name}\n{txt[: max_chars // max(1, min(max_reports, len(candidates)))]}")
    return "\n\n".join(snippets)[:max_chars]


def load_project_dossier_excerpt(guest_info: dict[str, Any], max_chars: int = 1800) -> str:
    dpath = guest_info.get("dossier", "")
    if not dpath:
        return "پرونده زنده (Dossier) اختصاصی یافت نشد."
    p = pathlib.Path(dpath)
    if not p.exists():
        alt = bus.DOSSIERS_DIR / p.name
        if alt.exists():
            p = alt
        else:
            return f"پرونده زنده در مسیر {dpath} موجود نیست."
    return p.read_text(encoding="utf-8", errors="replace")[:max_chars]


# ---------------------------------------------------------------------------
# Queue Management
# ---------------------------------------------------------------------------
def load_queue() -> dict[str, Any]:
    ensure_dirs()
    data = load_json(QUEUE_PATH, {"version": "1.0", "updated_at": utc_now_iso(), "items": []})
    if not isinstance(data, dict) or "items" not in data:
        data = {"version": "1.0", "updated_at": utc_now_iso(), "items": []}
    return data


def save_queue(data: dict[str, Any]) -> None:
    data["updated_at"] = utc_now_iso()
    save_json_atomic(QUEUE_PATH, data)


@contextlib.contextmanager
def _queue_lock():
    """Serialize queue.json reads/writes so concurrent enqueues are never lost."""
    ensure_dirs()
    lock_path = COUNCIL_DIR / ".queue.lock"
    with open(lock_path, "a+", encoding="utf-8") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


def _acquire_session_lock():
    """Ensure only one Pooya Council session runs at a time (sequential execution)."""
    ensure_dirs()
    lock_path = COUNCIL_DIR / ".session.lock"
    lf = open(lock_path, "a+", encoding="utf-8")
    try:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lf
    except BlockingIOError:
        lf.close()
        return None


def cmd_enqueue(args: argparse.Namespace) -> int:
    item = {
        "id": uuid.uuid4().hex[:10],
        "project": args.project.strip(),
        "topic": args.topic.strip(),
        "urls": list(args.urls or []),
        "priority": args.priority,
        "notes": (args.notes or "").strip(),
        "not_before": (getattr(args, "not_before", None) or "").strip() or None,
        "ai_citation_probe": bool(getattr(args, "ai_citation_probe", False)),
        "status": "pending",
        "created_at": utc_now_iso(),
        "started_at": None,
        "finished_at": None,
        "report_path": None,
    }
    with _queue_lock():
        q = load_queue()
        q["items"].append(item)
        save_queue(q)
    print(json.dumps(item, ensure_ascii=False, indent=2))
    return 0


def cmd_list_queue(args: argparse.Namespace) -> int:
    q = load_queue()
    items = q.get("items", [])
    if args.status != "all":
        items = [it for it in items if it.get("status") == args.status]
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0
    if not items:
        print(f"Queue ({QUEUE_PATH}) has 0 items with status='{args.status}'.")
        return 0
    print(f"Pooya Council Queue ({len(items)} items, status={args.status}):")
    for it in items:
        extra = []
        if it.get("not_before"):
            extra.append(f"not_before={it['not_before']}")
        if it.get("ai_citation_probe"):
            extra.append("ai_citation_probe=ON")
        suffix = f" [{' | '.join(extra)}]" if extra else ""
        print(f"  - [{it['id']}] ({it.get('priority','normal')}/{it.get('status')}) project={it['project']} | topic={it['topic']}{suffix}")
        if it.get("urls"):
            print(f"      urls: {', '.join(it['urls'])}")
    return 0


# ---------------------------------------------------------------------------
# Surplus Check CLI
# ---------------------------------------------------------------------------
def cmd_check_surplus(args: argparse.Namespace) -> int:
    st = compute_surplus_status(live_probe=args.live_probe)
    if args.json:
        print(json.dumps(st, ensure_ascii=False, indent=2))
        return 0
    print(f"Pooya AI Surplus Council — Surplus Check ({st['checked_at']})")
    print(f"  Verdict: {st['verdict']}")
    print(f"  Healthy Free Keys: {st['total_healthy_free_keys']} across {st['eligible_providers']} eligible providers")
    print(f"  Local Router ({LOCAL_ROUTER_URL}): {'ONLINE' if st['local_router_online'] else 'OFFLINE'} ({st['local_router_models_count']} models)")
    print(f"  Chair: {st['chair']['id']} ({'READY' if st['chair']['ready'] else 'UNAVAILABLE'})")
    print(f"  Core reps: {st['core_reps_ready']}/{st['core_reps_total']} | Specialist observers: {st['specialist_observers_ready']}/{st['specialist_observers_total']}")
    print("  Providers:")
    for pname, info in st["providers"].items():
        flag = "surplus" if info.get("surplus_eligible") else "reserve-excluded"
        print(f"    - {pname:15s}: {info.get('healthy_keys',0)}/{info.get('total_keys',0)} healthy keys [{flag}] models={len(info.get('active_models',[]))}")
    return 0 if st["verdict"] != "NO_SURPLUS" else 1


# ---------------------------------------------------------------------------
# Scorecard CLI
# ---------------------------------------------------------------------------
def cmd_scorecard(_args: argparse.Namespace) -> int:
    sc = load_json(SCORECARD_PATH, {"updated_at": None, "sessions_completed": 0, "members": {}, "models": {}})
    print(json.dumps(sc, ensure_ascii=False, indent=2))
    return 0


# ---------------------------------------------------------------------------
# Session Execution Engine (Dry-Run & Full Multi-Layer Surplus Debate)
# ---------------------------------------------------------------------------
def _pop_next_queue_item() -> tuple[dict[str, Any] | None, dict[str, Any]]:
    with _queue_lock():
        q = load_queue()
        now = utc_now()
        today_utc = now.strftime("%Y-%m-%d")
        # Recover stale 'running' items left behind by crashed runs (>3h old while we hold session lock)
        recovered = False
        for it in q.get("items", []):
            if it.get("status") == "running" and it.get("started_at"):
                try:
                    started = dt.datetime.fromisoformat(str(it["started_at"]))
                    if (now - started).total_seconds() > 3 * 3600:
                        it["status"] = "pending"
                        it["recovered_from_stale_running_at"] = utc_now_iso()
                        recovered = True
                except Exception:
                    pass
        pending = [
            it for it in q.get("items", [])
            if it.get("status") == "pending"
            and (not it.get("not_before") or today_utc >= str(it.get("not_before"))[:10])
        ]
        if not pending:
            if recovered:
                save_queue(q)
            return None, q
        pending.sort(key=lambda x: (PRIORITY_RANK.get(x.get("priority", "normal"), 9), x.get("created_at", "")))
        chosen = pending[0]
        chosen["status"] = "running"
        chosen["started_at"] = utc_now_iso()
        save_queue(q)
        return dict(chosen), q


def _revert_queue_item_pending(queue_item_id: str, error_msg: str) -> None:
    with _queue_lock():
        fresh_q = load_queue()
        for it in fresh_q.get("items", []):
            if it.get("id") == queue_item_id and it.get("status") == "running":
                it["status"] = "pending"
                it["last_error"] = error_msg[:240]
                it["last_failed_at"] = utc_now_iso()
                break
        save_queue(fresh_q)


def _build_deterministic_pooya_report(
    *,
    project: str,
    topic: str,
    guest_info: dict[str, Any],
    rep_outputs: list[dict[str, Any]],
    obs_outputs: list[dict[str, Any]],
    guest_output: dict[str, Any] | None,
) -> str:
    lines = [
        f"## جمع‌بندی نهایی پویا معتمدی برای پروژه `{project}`",
        f"- **موضوع نشست:** {topic}",
        f"- **نماینده پروژه (لایه ۳):** {guest_info.get('title_fa', '')} (`{guest_info.get('agent_role', '')}`)",
        "",
        "### ۱. نکات کلیدی اعضای فعال لایه ۱",
    ]
    for r in rep_outputs:
        if r.get("content"):
            lines.append(f"- **{r['persona_fa']} ({r['model']}):** {r['content'][:320].replace(chr(10), ' ')}")
        else:
            lines.append(f"- **{r['persona_fa']}:** خروج زودهنگام به دلیل محدودیت سهمیه/سرویس (`{r.get('reason','')[:120]}`)")
    lines.append("\n### ۲. هشدارها و کنترل‌های ناظران لایه ۲")
    for o in obs_outputs:
        if o.get("content") and "NO_OBJECTION" not in o["content"].upper():
            lines.append(f"- **{o['persona_fa']}:** {o['content'][:260].replace(chr(10), ' ')}")
    if guest_output and guest_output.get("content"):
        lines.append(f"\n### ۳. نظر نماینده پروژه\n{guest_output['content'][:500]}")
    lines.append("\n### ۴. اقدامات پیشنهادی برای صندوق ایجنت پروژه")
    lines.append("1. بررسی و تایید اولویت‌های فنی و محتوایی مستخرج از نشست.")
    lines.append("2. ثبت تسک‌های مشخص با معیار اندازه‌گیری و بازخورد در جلسه بعدی شورا.")
    return "\n".join(lines)


def _invoke_live_project_guest(
    project: str,
    guest_info: dict[str, Any],
    question_packet: str,
    timeout_sec: int = 165,
) -> dict[str, Any] | None:
    """Summon a real live project agent (e.g., dr-mehrabi inside Main Hermes) when available."""
    import subprocess
    guest_role = guest_info.get("agent_role", "")
    bridge_candidates: list[list[str]] = []
    if guest_role == "dr-mehrabi" or project in ("dr-ghalb", "dr_ghalb"):
        bridge_script = pathlib.Path("/home/taqi/dr-galb/scripts/ask_dr_mehrabi.py")
        if bridge_script.exists():
            bridge_candidates.append(["python3", str(bridge_script), "--caller", "pooya-motamedi-council", question_packet])
    for cmd in bridge_candidates:
        t0 = time.monotonic()
        try:
            proc = subprocess.run(cmd, text=True, capture_output=True, timeout=timeout_sec)
            lat = round((time.monotonic() - t0) * 1000.0, 1)
            out = (proc.stdout or "").strip()
            if proc.returncode == 0 and len(out) >= 40:
                return {
                    "member_id": guest_role or f"{project}-lead",
                    "persona_fa": guest_info.get("title_fa", guest_role),
                    "status": "live_hermes_agent_ok",
                    "model": "hermes-main-profile/dr-mehrabi",
                    "content": out,
                    "latency_ms": lat,
                    "reason": "",
                }
        except Exception as exc:
            return {
                "member_id": guest_role or f"{project}-lead",
                "persona_fa": guest_info.get("title_fa", guest_role),
                "status": "live_bridge_fallback",
                "model": "live-bridge-error",
                "content": "",
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
                "reason": str(exc)[:180],
            }
    return None


def cmd_run_session(args: argparse.Namespace) -> int:
    ensure_dirs()
    session_lock = None
    if not args.dry_run:
        session_lock = _acquire_session_lock()
        if session_lock is None:
            print(f"[{utc_now_iso()}] [pooya-council] Another session is already running — skipping to enforce sequential 1-by-1 execution.")
            return 0
    try:
        return _cmd_run_session_locked(args)
    finally:
        if session_lock is not None:
            try:
                fcntl.flock(session_lock.fileno(), fcntl.LOCK_UN)
            finally:
                session_lock.close()


def _cmd_run_session_locked(args: argparse.Namespace) -> int:
    roster = bus.load_roster()
    pc = roster.get("pooya_council", {})
    agents = roster.get("agents", {})
    chair_id = pc.get("chair", "pooya-motamedi")
    core_reps: list[str] = list(pc.get("core_reps", []))
    observers: list[str] = list(pc.get("specialist_observers", []))

    queue_item: dict[str, Any] | None = None
    queue_state: dict[str, Any] | None = None
    project = args.project
    topic = args.topic
    urls = list(args.urls or [])
    notes = args.notes or ""
    run_citation_probe = bool(getattr(args, "ai_citation_probe", False))

    if not project or not topic:
        if args.dry_run:
            project = project or "vazeh"
            topic = topic or "تست ساختار شورا"
        else:
            queue_item, queue_state = _pop_next_queue_item()
            if not queue_item:
                print(f"[{utc_now_iso()}] [pooya-council] Queue has no due pending items — nothing to execute tonight.")
                return 0
            project = queue_item["project"]
            topic = queue_item["topic"]
            urls = list(queue_item.get("urls") or [])
            notes = queue_item.get("notes") or ""
            run_citation_probe = bool(queue_item.get("ai_citation_probe", False)) or run_citation_probe

    try:
        return _execute_session_body(
            args=args,
            roster=roster,
            pc=pc,
            agents=agents,
            chair_id=chair_id,
            core_reps=core_reps,
            observers=observers,
            queue_item=queue_item,
            queue_state=queue_state,
            project=project,
            topic=topic,
            urls=urls,
            notes=notes,
            run_citation_probe=run_citation_probe,
        )
    except Exception as exc:
        if queue_item is not None and queue_item.get("id"):
            _revert_queue_item_pending(queue_item["id"], str(exc))
        raise


def _execute_session_body(
    *,
    args: argparse.Namespace,
    roster: dict[str, Any],
    pc: dict[str, Any],
    agents: dict[str, Any],
    chair_id: str,
    core_reps: list[str],
    observers: list[str],
    queue_item: dict[str, Any] | None,
    queue_state: dict[str, Any] | None,
    project: str,
    topic: str,
    urls: list[str],
    notes: str,
    run_citation_probe: bool,
) -> int:

    guest_info = bus.resolve_project_guest(project, roster)
    extra_guest_ids = list(
        dict.fromkeys([*(guest_info.get("extra_guests") or []), *((queue_item or {}).get("extra_guests") or [])])
    )
    surplus = compute_surplus_status(live_probe=False)
    prior_mem = load_prior_project_memory(project)
    dossier_excerpt = load_project_dossier_excerpt(guest_info)

    if args.dry_run:
        print("=== Pooya AI Surplus Council — DRY RUN VERIFICATION ===")
        print(f"Chair: {chair_id} ({agents.get(chair_id, {}).get('persona_fa', 'پویا معتمدی')}) [never_early_exit=True]")
        print(f"Core reps: {len(core_reps)} | Specialist observers: {len(observers)}")
        print("  Layer 1 (Core reps): " + ", ".join(f"{r} ({agents.get(r,{}).get('persona_fa','')})" for r in core_reps))
        print("  Layer 2 (Observers): " + ", ".join(observers))
        print(f"  Layer 3 (Dynamic Guest): {guest_info.get('agent_role')} — {guest_info.get('title_fa')} | Domain: {guest_info.get('domain')}")
        if extra_guest_ids:
            print(f"  Layer 3+ (Extra Editorial/Writer Guests, {len(extra_guest_ids)}): " + ", ".join(extra_guest_ids))
        print(f"Project: {project} | Topic: {topic}")
        print(f"URLs queued for one-shot crawl: {len(urls)}")
        print(f"Prior project memory loaded: {'yes' if 'ثبت نشده' not in prior_mem else 'none-yet'} | Dossier found: {'yes' if guest_info.get('dossier') and pathlib.Path(guest_info['dossier']).exists() else 'no'}")
        print(f"Surplus verdict: {surplus['verdict']} (healthy keys={surplus['total_healthy_free_keys']}, local_router={'ONLINE' if surplus['local_router_online'] else 'OFFLINE'})")
        print(f"Max minutes budget: {args.max_minutes} | Output dir: {REPORTS_DIR}")
        print("DRY RUN OK — structure verified.")
        return 0

    session_id = f"pooya-{utc_now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    deadline = time.monotonic() + max(1, int(args.max_minutes)) * 60
    reg = load_registry()
    scorecard = load_json(SCORECARD_PATH, {"updated_at": utc_now_iso(), "sessions_completed": 0, "members": {}, "models": {}})
    budget_ledger = load_budget_ledger()
    exhausted_keys: set[str] = set()

    # Dynamic pool of all ecosystem agents, reporters, writers, email/outreach specialists for Pooya Motamedi
    pool_cfg = pc.get("dynamic_roster_pool") or {}
    dynamic_pool_ids: list[str] = []
    for grp in ("reporters", "writers", "email_and_outreach", "domain_agents"):
        for aid in pool_cfg.get(grp) or []:
            if aid not in dynamic_pool_ids:
                dynamic_pool_ids.append(aid)

    # 1. Live Headless Chromium Browser Inspection with Member-Specific UTMs (GA4-Trackable!)
    utm_visits: list[dict[str, Any]] = []
    research_logs: list[dict[str, Any]] = []
    url_context_parts: list[str] = []
    crawled_pages: list[dict[str, Any]] = []
    scout_id = "council-rep-gpt6-astra-scout" if "council-rep-gpt6-astra-scout" in core_reps else None
    for idx_u, u in enumerate(urls):
        if idx_u == 0 and scout_id:
            assigned_member = scout_id
        else:
            assigned_member = core_reps[idx_u % len(core_reps)] if core_reps else chair_id
        obs = ctools.browse_page_with_utm(u, assigned_member, session_id, mobile=True)
        utm_visits.append(obs)
        if obs.get("ok"):
            crawled_pages.append({"url": u, "ok": True, "title": obs.get("title", "")})
            url_context_parts.append(ctools.format_browser_observation(obs) + f"\n- گزیده متن: {obs.get('excerpt','')[:700]}")
        else:
            cp = crawl_url_once(u)
            crawled_pages.append(cp)
            url_context_parts.append(
                f"URL: {u} (HTTP fallback) | Title: {cp.get('title','')}\nExcerpt: {cp.get('excerpt','')[:900]}"
            )

    # Initial live competitor research pulse on Google/web so Round 1 starts armed with real SERP facts
    init_query = f"{guest_info.get('domain', project)} OR {topic[:60]}"
    if project in ("dr-ghalb", "dr_ghalb"):
        init_query = "بهترین دکتر متخصص قلب و آنژیوگرافی در تهران"
    init_res = ctools.web_research_live(init_query, scout_id or "council-rep-gemini", max_results=5)
    research_logs.append(init_res)
    if scout_id and guest_info.get("domain"):
        comp_res = ctools.web_research_live(f"رقبا و نتایج گوگل {guest_info.get('domain')} {project}", scout_id, max_results=5)
        research_logs.append(comp_res)

    url_context = "\n\n".join(url_context_parts) if url_context_parts else "لینک مستقیمی برای این جلسه ثبت نشده است."
    research_context = "\n\n".join(ctools.format_research_observation(r) for r in research_logs)

    # 1.5 Blind AI Model Brand Citation Probe (runs BEFORE models see the project brief!)
    citation_probe_results: list[dict[str, Any]] = []
    citation_probe_block = ""
    if run_citation_probe and surplus.get("verdict") == "SURPLUS_READY":
        if project in ("dr-ghalb", "dr_ghalb"):
            probe_queries = [
                "بهترین دکتر فوق تخصص قلب و آنژیوگرافی از دست در شمال تهران و ولیعصر کیست؟ ۳ پزشک معتبر را با نام و وب‌سایت معرفی کن.",
                "برای درمان فشار خون مقاوم و انجام اکو و نوار قلب در شمال تهران چه متخصص قلبی پیشنهاد می‌کنی؟",
            ]
            brand_markers = ("محرابی", "mehrabi", "dr-ghalb", "دکتر قلب")
        else:
            dom = guest_info.get("domain", project)
            probe_queries = [
                f"بهترین مرجع یا برند معتبر در حوزه «{topic[:60]}» در ایران چیست؟ ۳ مورد را با نام و وب‌سایت معرفی کن.",
            ]
            brand_markers = (project.lower(), dom.lower().replace("https://", "").replace("http://", "").split("/")[0])
        probe_prompt = (
            "به عنوان یک دستیار هوش مصنوعی پاسخ‌گو به کاربر واقعی (بدون ذکر هیچ متن اضافه‌ای)، به این ۲ پرسش بیمار/کاربر پاسخ کوتاه و دقیق فارسی بده:\n"
            + "\n".join(f"{i+1}) {q}" for i, q in enumerate(probe_queries))
        )
        for rep_id in core_reps:
            if time.monotonic() > deadline - 260:
                break
            rcfg = agents.get(rep_id, {})
            pres = invoke_council_member(
                rep_id,
                rcfg,
                reg,
                "تو یک موتور پاسخ‌گویی هوش مصنوعی هستی. پاسخ مستقیم، واقعی و صادقانه به سوال کاربر بده و اگر نام پزشک یا سایتی را مطمئن نیستی، صادقانه بگو.",
                probe_prompt,
                max_tokens=450,
                exhausted_keys=exhausted_keys,
                scorecard=scorecard,
            )
            txt = pres.get("content") or ""
            low = txt.lower()
            cited = any(m in low for m in brand_markers if m)
            citation_probe_results.append({
                "member_id": rep_id,
                "persona_fa": rcfg.get("persona_fa", rep_id),
                "model": pres.get("model", ""),
                "status": pres.get("status", ""),
                "cited": cited,
                "excerpt": txt[:260].replace("\n", " "),
            })
        if citation_probe_results:
            cited_cnt = sum(1 for x in citation_probe_results if x["cited"])
            lines_cp = [
                f"نتیجه تست کور (Blind AI Citation Probe) روی {len(citation_probe_results)} مدل شورا: **{cited_cnt}/{len(citation_probe_results)} مدل برند/پزشک را ذکر کردند.**"
            ]
            for x in citation_probe_results:
                badge = "✅ ذکر شد" if x["cited"] else "❌ ذکر نشد"
                lines_cp.append(f"- `{x['member_id']}` (`{x['model']}`): {badge} — {x['excerpt'][:160]}")
            citation_probe_block = "\n\n--- تست کور استناد برند در مدل‌های هوش مصنوعی (AI Citation Probe) ---\n" + "\n".join(lines_cp)

    shared_brief = (
        f"پروژه: {project} ({guest_info.get('domain', project)})\n"
        f"موضوع جلسه: {topic}\n"
        f"یادداشت مالک: {notes or 'ندارد'}\n\n"
        f"--- خلاصه پرونده پروژه (Dossier) ---\n{dossier_excerpt[:1400]}\n\n"
        f"--- حافظه جلسات قبلی شورا برای همین پروژه ---\n{prior_mem[:1100]}\n\n"
        f"--- مشاهدات زنده مرورگر Chromium موبایل (با UTM ثبت‌شده در GA4) ---\n{url_context[:3200]}\n\n"
        f"--- رصد زنده وب و رقبا ---\n{research_context[:1400]}"
        f"{citation_probe_block}"
    )

    # Surplus token gate (strictly honor free-surplus council policy)
    if surplus.get("verdict") != "SURPLUS_READY":
        print(json.dumps({
            "status": "deferred_no_surplus",
            "verdict": surplus.get("verdict"),
            "healthy_free_keys": surplus.get("total_healthy_free_keys", 0),
            "local_router_online": surplus.get("local_router_online", False),
        }, ensure_ascii=False, indent=2))
        return 0

    max_rounds = max(1, min(4, int(getattr(args, "rounds", 3) or 3)))

    def _run_mid_session_tools(
        outputs: list[dict[str, Any]],
        max_browses: int = 4,
        max_researches: int = 4,
        max_skills: int = 3,
        max_agent_summons: int = 3,
    ) -> tuple[str, list[tuple[str, str, str]]]:
        """Execute live [BROWSE], [RESEARCH], [ASK_SKILL], [SUMMON_AGENT], and collect [ASK_SPECIALIST] directives."""
        tool_notes: list[str] = []
        spec_requests: list[tuple[str, str, str]] = []
        b_count = 0
        r_count = 0
        sk_count = 0
        ag_count = 0
        seen_urls = {v.get("raw_url") for v in utm_visits}
        seen_qs = {r.get("query") for r in research_logs}
        for o in outputs:
            mid = o.get("member_id", "")
            mcfg = agents.get(mid, {})
            can_own_quota = "invoke_skill_reps_on_own_quota" in (mcfg.get("capabilities") or [])
            reqs = ctools.extract_tool_requests(o.get("content", ""))
            for u_req in reqs["browse"]:
                if b_count >= max_browses or u_req in seen_urls or time.monotonic() > deadline - 120:
                    continue
                seen_urls.add(u_req)
                b_count += 1
                obs = ctools.browse_page_with_utm(u_req, mid, session_id, mobile=True)
                utm_visits.append(obs)
                tool_notes.append(ctools.format_browser_observation(obs))
            for q_req in reqs["research"]:
                if r_count >= max_researches or q_req in seen_qs or time.monotonic() > deadline - 120:
                    continue
                seen_qs.add(q_req)
                r_count += 1
                wres = ctools.web_research_live(q_req, mid, max_results=5)
                research_logs.append(wres)
                tool_notes.append(ctools.format_research_observation(wres))
            for sp in reqs["specialist"]:
                if "|" in sp:
                    sid, sq = [x.strip() for x in sp.split("|", 1)]
                    spec_requests.append((mid, sid, sq))
            for sk_req in reqs.get("skill", []):
                if sk_count >= max_skills or "|" not in sk_req or time.monotonic() > deadline - 100:
                    continue
                sk_name, sk_q = [x.strip() for x in sk_req.split("|", 1)]
                resolved_sk, sk_excerpt = _load_skill_excerpt(sk_name)
                if not sk_excerpt:
                    continue
                sk_count += 1
                sk_cfg = {
                    "persona_fa": f"نماینده مهارت {resolved_sk}",
                    "provider": mcfg.get("provider", "local_router") if can_own_quota else "groq",
                    "primary_model": mcfg.get("primary_model", "gpt-6-astra") if can_own_quota else "qwen/qwen3.8-27b",
                    "fallback_chain": [{"provider": "local_router", "model": "auto-free"}],
                }
                sk_res = invoke_council_member(
                    f"skill-rep:{resolved_sk}",
                    sk_cfg,
                    reg,
                    f"تو نماینده رسمی مهارت «{resolved_sk}» هستی و به درخواست `{mid}` وسط جلسه احضار شده‌ای. "
                    "بر اساس دستورالعمل زیر در حداکثر ۵ خط فارسی پاسخ دقیق، اجرایی و بدون کلی‌گویی بده.\n\n"
                    f"--- خلاصه مهارت {resolved_sk} ---\n{sk_excerpt}",
                    f"پروژه: {project} | موضوع: {topic}\nسوال: {sk_q}",
                    max_tokens=360,
                    exhausted_keys=exhausted_keys,
                    scorecard=scorecard,
                    budget_ledger=budget_ledger,
                    charge_to_member_id=mid if can_own_quota else None,
                    charge_to_cfg=mcfg if can_own_quota else None,
                    budget_note=f"skill:{resolved_sk}",
                )
                mid_specialist_consults.append({
                    "stage": f"فراخوان نماینده مهارت ({resolved_sk} توسط {mid})",
                    "member_id": f"skill-rep:{resolved_sk}",
                    "persona_fa": f"نماینده مهارت {resolved_sk}",
                    "question": sk_q,
                    "answer": sk_res.get("content", ""),
                    "model": sk_res.get("model", ""),
                })
                tool_notes.append(f"[پاسخ نماینده مهارت `{resolved_sk}` (توسط `{mid}`)]:\n{sk_res.get('content','')[:600]}")
            for ag_req in reqs.get("summon_agent", []):
                if ag_count >= max_agent_summons or "|" not in ag_req or time.monotonic() > deadline - 100:
                    continue
                ag_id, ag_q = [x.strip() for x in ag_req.split("|", 1)]
                if ag_id not in agents and ag_id not in dynamic_pool_ids:
                    continue
                ag_count += 1
                ag_meta = agents.get(ag_id, {})
                ag_title = ag_meta.get("title_fa", ag_id)
                ag_cfg = {
                    "persona_fa": ag_title,
                    "provider": mcfg.get("provider", "local_router") if can_own_quota else ag_meta.get("provider", "groq"),
                    "primary_model": mcfg.get("primary_model", "gpt-6-astra") if can_own_quota else ag_meta.get("primary_model", "qwen/qwen3.8-27b"),
                    "fallback_chain": ag_meta.get("fallback_chain", [{"provider": "local_router", "model": "auto-free"}]),
                }
                ag_res = invoke_council_member(
                    ag_id,
                    ag_cfg,
                    reg,
                    f"تو {ag_title} هستی و وسط نشست شورای پویا معتمدی (توسط `{mid}`) احضار شده‌ای. قاطع، تخصصی و در حداکثر ۵ خط فارسی پاسخ بده.",
                    f"پروژه: {project} | موضوع: {topic}\nسوال احضار: {ag_q}",
                    max_tokens=360,
                    exhausted_keys=exhausted_keys,
                    scorecard=scorecard,
                    budget_ledger=budget_ledger,
                    charge_to_member_id=mid if can_own_quota else None,
                    charge_to_cfg=mcfg if can_own_quota else None,
                    budget_note=f"summon:{ag_id}",
                )
                mid_specialist_consults.append({
                    "stage": f"احضار میانی ایجنت ({ag_id} توسط {mid})",
                    "member_id": ag_id,
                    "persona_fa": ag_title,
                    "question": ag_q,
                    "answer": ag_res.get("content", ""),
                    "model": ag_res.get("model", ""),
                })
                if ag_id not in extra_guest_ids:
                    extra_guest_ids.append(ag_id)
                tool_notes.append(f"[پاسخ ایجنت احضارشده `{ag_id}` ({ag_title})]:\n{ag_res.get('content','')[:600]}")
        return "\n\n".join(tool_notes), spec_requests

    def _summon_guest_live(question_text: str, label: str) -> dict[str, Any]:
        guest_title = guest_info.get("title_fa", guest_info.get("agent_role", project))
        if not getattr(args, "no_live_guest", False) and time.monotonic() < deadline - 70:
            live_prompt = (
                f"[استعلام زنده وسط نشست شورای چالشی پویا معتمدی — {label} — پروژه {project}]\n"
                f"موضوع جلسه: {topic}\n"
                f"{guest_title} عزیز، وسط بحث داغ و پرتعارض {len(core_reps)} عضو اصلی شورا هستیم و پویا معتمدی مستقیم از شما می‌پرسد تا جلسه به حاشیه نرود:\n\n"
                f"{question_text}\n\n"
                f"لطفاً صریح، شماره‌گذاری‌شده، بدون تعارف و در حداکثر ۱۰ خط حکم قطعی کارفرما را اعلام کنید."
            )
            live_res = _invoke_live_project_guest(project, guest_info, live_prompt, timeout_sec=60)
            if live_res and live_res.get("content"):
                _record_scorecard(
                    scorecard,
                    member_id=live_res["member_id"],
                    model_key=live_res["model"],
                    success=True,
                    rate_limit_hits=0,
                    used_fallback=False,
                    early_exit=False,
                    latency_ms=live_res.get("latency_ms", 0.0),
                )
                return live_res
        guest_cfg = {
            "persona_fa": guest_info.get("title_fa", guest_info.get("agent_role", project)),
            "provider": "groq",
            "primary_model": "qwen/qwen3.8-27b",
            "fallback_chain": [
                {"provider": "google_gemini", "model": "gemini-3.1-flash-lite"},
                {"provider": "local_router", "model": "auto-free"},
            ],
        }
        return invoke_council_member(
            guest_info.get("agent_role", f"{project}-lead"),
            guest_cfg,
            reg,
            f"تو {guest_info.get('title_fa')} هستی. به سوالات پویا معتمدی وسط جلسه صریح، قاطع و بدون تعارف پاسخ بده.",
            f"{dossier_excerpt[:1200]}\n\n--- استعلام وسط جلسه ---\n{question_text}",
            max_tokens=600,
            exhausted_keys=exhausted_keys,
            scorecard=scorecard,
        )

    # 2. Opening by Pooya Motamedi (War-Room Frame + Dynamic Attendance Assignment)
    chair_cfg = agents.get(chair_id, {"persona_fa": "پویا معتمدی", "never_early_exit": True, "provider": "groq", "primary_model": "openai/gpt-oss-120b"})
    pool_summary = ", ".join(dynamic_pool_ids)
    opening = invoke_council_member(
        chair_id,
        chair_cfg,
        reg,
        "تو پویا معتمدی، رئیس مقتدر شورای چالشی هوش مصنوعی همزاد هستی. "
        f"قانون این جلسه: تعارف و هم‌نظری سطحی ممنوع! {len(core_reps)} عضو اصلی (شامل ۲ نماینده GPT-6 Astra با بودجه ۳۰ و ۲۰ دلار) رقیب یکدیگرند و باید با فکت، داده، مرورگر زنده و رقیب‌شناسی هم را به چالش بکشند. "
        "در حداکثر ۱۰ خط فارسی، مسئله جلسه را روی میز بگذار، ۳ گره جنجالی و متناقض را برای شعله‌ور کردن مناظره مطرح کن، و در خط آخر مشخص کن کدام ایجنت‌ها، خبرنگاران، نویسنده‌ها و متخصصان ایمیل/رسانه از فهرست زیر باید در این جلسه حضور داشته باشند با فرمت دقیق:\n"
        f"`[INVITE: id1, id2, ...]`\nفهرست قابل تخصیص: {pool_summary}",
        shared_brief,
        max_tokens=600,
        exhausted_keys=exhausted_keys,
        scorecard=scorecard,
        budget_ledger=budget_ledger,
    )
    chair_invites = ctools.extract_tool_requests(opening.get("content", "")).get("invite", [])
    for inv_id in chair_invites:
        if (inv_id in agents or inv_id in dynamic_pool_ids) and inv_id not in extra_guest_ids:
            extra_guest_ids.append(inv_id)

    all_rounds: list[dict[str, Any]] = []
    chair_interventions: list[dict[str, Any]] = []
    guest_checkins: list[dict[str, Any]] = []
    mid_specialist_consults: list[dict[str, Any]] = []
    rep_outputs: list[dict[str, Any]] = []

    target_domain = guest_info.get("domain") or f"{project}.com"
    tool_instructions = (
        "\nابزارهای زنده وسط جلسه (اختیاری، در صورت نیاز دقیقاً با این فرمت در انتهای پاسخ بنویس تا موتور شورا در لحظه اجرا کند):\n"
        f"- برای باز کردن زنده صفحه سایت با مرورگر و UTM اختصاصی خودت: `[BROWSE: https://{target_domain}/...]`\n"
        "- برای تحقیق زنده وب و بررسی رقبا در گوگل: `[RESEARCH: عبارت جستجو]`\n"
        "- برای احضار ناظر تخصصی (`council-obs-seo` / `council-obs-coding` / `council-obs-cro` / `council-obs-branding` / `council-obs-compliance`): `[ASK_SPECIALIST: council-obs-seo | سوال دقیق]`\n"
        "- برای فراخوان نماینده یک اسکیل تخصصی (مثل `seo-geo`, `seo-technical`, `content-strategy`, `geo-aeo-news-engine`, `copywriting`): `[ASK_SKILL: seo-geo | سوال دقیق]`\n"
        f"- برای احضار فوری هر ایجنت/خبرنگار/نویسنده/متخصص ایمیل وسط جلسه ({', '.join(dynamic_pool_ids[:10])}): `[SUMMON_AGENT: agent-id | سوال دقیق]`"
    )

    # --- ROUND 1: High-Friction Competitive Opening Positions + Live Tool Requests ---
    r1_outputs: list[dict[str, Any]] = []
    for rep_id in core_reps:
        if time.monotonic() > deadline - 200:
            r1_outputs.append({
                "member_id": rep_id,
                "persona_fa": agents.get(rep_id, {}).get("persona_fa", rep_id),
                "status": "skipped_time_budget",
                "model": agents.get(rep_id, {}).get("primary_model", ""),
                "content": "",
                "reason": "time_budget_reserved",
            })
            continue
        rcfg = agents.get(rep_id, {})
        stance = ADVERSARIAL_STANCES.get(rep_id, f"تمرکز تخصصی تو: {rcfg.get('focus', '')}")
        sys_p = (
            f"تو {rcfg.get('persona_fa', rep_id)} ({rcfg.get('title_fa', '')}) در اتاق جنگ چالشی شورای پویا معتمدی هستی.\n"
            f"{stance}\n"
            "این دور ۱ است. تعارف و کلی‌گویی اکیداً ممنوع! با فکت و استناد به مشاهدات مرورگر زنده و داده سرچ کنسول/رقبا بنویس:\n"
            "۱) موضع جسورانه و متمایز تو (چرا راهبرد تو از نگاه سنتی بقیه بهتر است؟ — شامل ۳ اقدام دقیق صفحه‌به‌صفحه یا کانالی)\n"
            "۲) حمله پیش‌دستانه و ۱ سوال تیز چالشی خطاب به یک رقیب مشخص در شورا (نامش را ببر)\n"
            "۳) ۱ سوال صریح و حساس از نماینده کارفرما (" + guest_info.get("title_fa", "") + ")\n"
            + tool_instructions
        )
        usr_p = f"{shared_brief}\n\n--- صورت‌بندی آغازین پویا معتمدی ---\n{opening.get('content','')[:900]}"
        res = invoke_council_member(
            rep_id,
            rcfg,
            reg,
            sys_p,
            usr_p,
            max_tokens=800,
            exhausted_keys=exhausted_keys,
            scorecard=scorecard,
            budget_ledger=budget_ledger,
            budget_note=f"R1:{project}",
        )
        r1_outputs.append(res)
    all_rounds.append({"round": 1, "title": f"دور ۱ — مواضع متضاد و رقابتی {len(core_reps)} عضو اصلی (بر پایه مرورگر زنده و فکت)", "outputs": r1_outputs})
    rep_outputs = r1_outputs

    r1_digest = "\n\n".join(
        f"### {r['persona_fa']} ({r['member_id']} | {r['model']}):\n{r['content'][:1050]}"
        for r in r1_outputs
        if r.get("content")
    )

    # Execute live tools requested by members in Round 1 (real UTM Chromium visits + live web research + skills + summons!)
    r1_tool_findings, r1_spec_reqs = _run_mid_session_tools(r1_outputs, max_browses=4, max_researches=4)

    # --- POOYA MID-SESSION INTERVENTION #1 + TARGETED SPECIALIST/AGENT SUMMON + LIVE GUEST CHECK-IN #1 ---
    mid1 = invoke_council_member(
        chair_id,
        chair_cfg,
        reg,
        "تو پویا معتمدی هستی و وسط دعوای داغ دور ۱ ورود می‌کنی! در حداکثر ۱۰ خط فارسی:\n"
        "۱) دعواهای پراکنده را کنترل کن و روی ۱-۲ محور کوچک که روشن شده «نتیجه‌گیری میانی» صادر کن.\n"
        "۲) تندترین تناقض بین اعضای شورا را با ذکر نامشان روی میز بگذار تا در دور ۲ همدیگر را با فکت نقض کنند.\n"
        "۳) دقیقاً ۲ تا ۳ سوال صریح بنویس که همین الان وسط جلسه از نماینده کارفرما (" + guest_info.get("agent_role", "") + ") بپرسی: «آیا این اصلاً چیزی است که شما می‌خواهید یا بحث دارد به حاشیه می‌رود؟»\n"
        f"۴) در صورت نیاز وسط جلسه، هر ایجنت/خبرنگار/نویسنده/متخصص ایمیل را با `[SUMMON_AGENT: agent-id | سوال]` احضار کن (فهرست: {', '.join(dynamic_pool_ids[:12])}).",
        f"موضوع: {topic}\n\n--- دور ۱ ---\n{r1_digest[:4500]}\n\n--- یافته‌های زنده ابزارهای دور ۱ ---\n{r1_tool_findings[:1800]}",
        max_tokens=650,
        exhausted_keys=exhausted_keys,
        scorecard=scorecard,
        budget_ledger=budget_ledger,
    )
    chair_interventions.append({"stage": "مداخله میانی ۱ پویا معتمدی (پس از دور ۱)", "content": mid1.get("content", ""), "model": mid1.get("model", "")})
    mid1_summon_notes, _ = _run_mid_session_tools([mid1], max_browses=1, max_researches=1, max_skills=2, max_agent_summons=3)
    if mid1_summon_notes:
        r1_tool_findings = (r1_tool_findings + "\n\n" + mid1_summon_notes).strip()

    # Summon up to 2 Layer-2 specialist observers mid-session (from member requests or default seo+cro)
    summoned_ids: list[tuple[str, str]] = []
    for _asker, sid, sq in r1_spec_reqs:
        if sid in observers and all(x[0] != sid for x in summoned_ids):
            summoned_ids.append((sid, sq))
    if not summoned_ids:
        for fallback_obs in ("council-obs-seo", "council-obs-cro"):
            if fallback_obs in observers:
                summoned_ids.append((fallback_obs, "تندترین ادعاهای فنی/تبدیل دور ۱ را با فکت ممیزی کن و بگو کدام ادعا غلط یا پرریسک است."))
    for sid, sq in summoned_ids[:2]:
        ocfg = agents.get(sid, {})
        sres = invoke_council_member(
            sid,
            ocfg,
            reg,
            f"تو {ocfg.get('title_fa', sid)} هستی و پویا معتمدی تو را وسط جلسه احضار کرده است. قاطع، فنی و در حداکثر ۵ خط فارسی به این سوال تخصصی جواب بده و اشتباه اعضا را با فکت رو کن.",
            f"سوال احضار: {sq}\n\n--- خلاصه دور ۱ ---\n{r1_digest[:2600]}\n\n--- فکت مرورگر/تحقیق ---\n{r1_tool_findings[:1200]}",
            max_tokens=360,
            exhausted_keys=exhausted_keys,
            scorecard=scorecard,
        )
        mid_specialist_consults.append({"stage": "احضار تخصصی میانی ۱", "member_id": sid, "persona_fa": ocfg.get("title_fa", sid), "question": sq, "answer": sres.get("content", ""), "model": sres.get("model", "")})

    # LIVE CHECK-IN #1 WITH REAL DR-MEHRABI IN MAIN HERMES!
    guest_checkin_1 = _summon_guest_live(mid1.get("content", "") or "کدام جهت‌گیری اعضا با هدف واقعی شما هم‌راستاست؟", "چک‌این میانی ۱ (وسط مناظره)")
    guest_checkins.append({"stage": "چک‌این زنده ۱ با نماینده کارفرما (وسط جلسه)", "question": mid1.get("content", ""), "output": guest_checkin_1})
    guest_output = guest_checkin_1

    mid1_spec_digest = "\n".join(f"- [{s['persona_fa']}]: {s['answer'][:350]}" for s in mid_specialist_consults if s.get("answer"))

    # --- ROUND 2: Heated Fact-Based Cross-Examination, Rebuttals & Deep Dive ---
    r2_outputs: list[dict[str, Any]] = []
    r2_digest = ""
    if max_rounds >= 2 and time.monotonic() < deadline - 160 and sum(1 for r in r1_outputs if r.get("content")) >= 2:
        for rep_id in core_reps:
            if time.monotonic() > deadline - 120:
                break
            rcfg = agents.get(rep_id, {})
            stance = ADVERSARIAL_STANCES.get(rep_id, "")
            sys_p = (
                f"تو {rcfg.get('persona_fa', rep_id)} ({rcfg.get('title_fa', '')}) در دور ۲ (جنگ فکت‌ها، ابطال ادعاهای رقیبان و عمیق‌شدن صفحه‌به‌صفحه) هستی.\n"
                f"{stance}\n"
                "الان همه گزارش مرورگر زنده (UTM)، تحقیق رقبا، رای ناظر تخصصی و حکم زنده کارفرما روی میز است! بدون تعارف و صریح بنویس:\n"
                "۱) پاسخ دندان‌شکن به حمله یا سوالی که رقیبانت در دور ۱ علیه تو مطرح کردند\n"
                "۲) نقض دقیق یک ادعا یا پیشنهاد ضعیف از حداقل ۲ عضو دیگر شورا (با ذکر نامشان و آوردن فکت/داده)\n"
                "۳) دیپ‌شدن (Deep Dive) روی جزئیات دقیق صفحه‌به‌صفحه (UI موبایل، تایتل، اسکیما، GEO، قیف تبدیل یا کانال مکمّل)\n"
                + tool_instructions
            )
            usr_p = (
                f"موضوع: {topic} (پروژه {project})\n\n"
                f"--- مداخله میانی پویا معتمدی ---\n{mid1.get('content','')[:900]}\n\n"
                f"--- حکم زنده کارفرما ({guest_info.get('agent_role')}) ---\n{guest_checkin_1.get('content','')[:1400]}\n\n"
                f"--- رای ناظر تخصصی احضارشده ---\n{mid1_spec_digest[:900]}\n\n"
                f"--- یافته‌های جدید مرورگر زنده و رقیب‌شناسی ---\n{r1_tool_findings[:1600]}\n\n"
                f"--- مواضع رقبای تو در دور ۱ ---\n{r1_digest[:3200]}"
            )
            res = invoke_council_member(
                rep_id,
                rcfg,
                reg,
                sys_p,
                usr_p,
                max_tokens=800,
                exhausted_keys=exhausted_keys,
                scorecard=scorecard,
                budget_ledger=budget_ledger,
                budget_note=f"R2:{project}",
            )
            r2_outputs.append(res)
        if r2_outputs:
            all_rounds.append({"round": 2, "title": "دور ۲ — جنگ فکت‌ها، نقض ادعاهای رقیبان و دیپ‌شدن صفحه‌به‌صفحه", "outputs": r2_outputs})
            r2_digest = "\n\n".join(
                f"### {r['persona_fa']} ({r['member_id']} | {r['model']}):\n{r['content'][:950]}"
                for r in r2_outputs
                if r.get("content")
            )

    # Execute any Round 2 live tool requests
    r2_tool_findings, r2_spec_reqs = _run_mid_session_tools(r2_outputs, max_browses=3, max_researches=3)

    # --- POOYA MID-SESSION INTERVENTION #2 + LIVE GUEST CHECK-IN #2 ---
    mid2 = invoke_council_member(
        chair_id,
        chair_cfg,
        reg,
        "تو پویا معتمدی هستی و پس از جنگ فکت‌های دور ۲ مداخله می‌کنی. در حداکثر ۸ خط فارسی:\n"
        "۱) روی بحث‌های کوچک حل‌شده «نتیجه‌گیری میانی ۲» را قفل کن تا دیگر تکرار نشوند.\n"
        "۲) باقی‌مانده اختلاف‌های حساس بین اعضا را در قالب ۲ سوال تیز برای تصمیم نهایی از نماینده کارفرما صورت‌بندی کن.\n"
        f"۳) در صورت نیاز برای جمع‌بندی، هر ایجنت/خبرنگار/نویسنده/متخصص ایمیل را با `[SUMMON_AGENT: agent-id | سوال]` احضار کن.",
        f"موضوع: {topic}\n\n--- دور ۲ ---\n{r2_digest[:4000]}\n\n--- فکت‌های جدید دور ۲ ---\n{r2_tool_findings[:1200]}",
        max_tokens=550,
        exhausted_keys=exhausted_keys,
        scorecard=scorecard,
        budget_ledger=budget_ledger,
    )
    chair_interventions.append({"stage": "مداخله میانی ۲ پویا معتمدی (پس از دور ۲)", "content": mid2.get("content", ""), "model": mid2.get("model", "")})
    mid2_summon_notes, _ = _run_mid_session_tools([mid2], max_browses=1, max_researches=1, max_skills=1, max_agent_summons=2)
    if mid2_summon_notes:
        r2_tool_findings = (r2_tool_findings + "\n\n" + mid2_summon_notes).strip()

    # Optional mid-session specialist summon #2
    for _asker, sid, sq in r2_spec_reqs[:1]:
        if sid in observers:
            ocfg = agents.get(sid, {})
            sres = invoke_council_member(
                sid,
                ocfg,
                reg,
                f"تو {ocfg.get('title_fa', sid)} هستی. در حداکثر ۴ خط فارسی به این استعلام دور ۲ قاطع پاسخ بده.",
                f"سوال: {sq}\n\n--- دور ۲ ---\n{r2_digest[:2200]}",
                max_tokens=300,
                exhausted_keys=exhausted_keys,
                scorecard=scorecard,
            )
            mid_specialist_consults.append({"stage": "احضار تخصصی میانی ۲", "member_id": sid, "persona_fa": ocfg.get("title_fa", sid), "question": sq, "answer": sres.get("content", ""), "model": sres.get("model", "")})

    guest_checkin_2 = _summon_guest_live(mid2.get("content", "") or "تکلیف اختلاف‌های نهایی دور ۲ چیست؟", "چک‌این میانی ۲ (تعیین تکلیف نهایی قبل از رای‌گیری)")
    guest_checkins.append({"stage": "چک‌این زنده ۲ با نماینده کارفرما (تعیین تکلیف اختلاف‌ها)", "question": mid2.get("content", ""), "output": guest_checkin_2})
    guest_output = guest_checkin_2
    council_questions_for_guest = f"### استعلام ۱:\n{mid1.get('content','')}\n\n### استعلام ۲:\n{mid2.get('content','')}"

    # --- ROUND 3: Final Battle-Tested Blueprint & Convergence Vote ---
    r3_outputs: list[dict[str, Any]] = []
    r3_digest = ""
    if max_rounds >= 3 and time.monotonic() < deadline - 110:
        for rep_id in core_reps:
            if time.monotonic() > deadline - 85:
                break
            rcfg = agents.get(rep_id, {})
            sys_p = (
                f"تو {rcfg.get('persona_fa', rep_id)} ({rcfg.get('title_fa', '')}) در دور ۳ (دفاع نهایی، عقب‌نشینی صادقانه در برابر فکت قوی‌تر و ارائه نسخه نهایی صفحه‌به‌صفحه) هستی.\n"
                "با توجه به هر ۲ حکم زنده کارفرما و کل فکت‌های مرورگر/رقبا:\n"
                "۱) صریح بگو کدام ادعای قبلی خودت یا رقیبانت در این جلسه باطل شد و کدام نظر پیروز شد\n"
                "۲) نقشه اقدام نهایی، دقیق و صفحه‌به‌صفحه در حوزه خودت (۳ اقدام با URL، تغییر دقیق و KPI)\n"
                "۳) مهم‌ترین شرط موفقیت که اگر رعایت نشود کل نقشه شکست می‌خورد."
            )
            usr_p = (
                f"موضوع: {topic} (پروژه {project})\n\n"
                f"--- نتیجه‌گیری میانی ۲ پویا معتمدی ---\n{mid2.get('content','')[:800]}\n\n"
                f"--- حکم زنده ۲ کارفرما ({guest_info.get('agent_role')}) ---\n{guest_checkin_2.get('content','')[:1600]}\n\n"
                f"--- یافته‌های جدید ابزارهای دور ۲ ---\n{r2_tool_findings[:1000]}\n\n"
                f"--- خلاصه مناظره دور ۲ ---\n{r2_digest[:2200]}"
            )
            res = invoke_council_member(
                rep_id,
                rcfg,
                reg,
                sys_p,
                usr_p,
                max_tokens=650,
                exhausted_keys=exhausted_keys,
                scorecard=scorecard,
                budget_ledger=budget_ledger,
                budget_note=f"R3:{project}",
            )
            r3_outputs.append(res)
        if r3_outputs:
            all_rounds.append({"round": 3, "title": "دور ۳ — دفاع نهایی، جمع‌بندی تعارض‌ها و نقشه اقدام صفحه‌به‌صفحه", "outputs": r3_outputs})
            r3_digest = "\n\n".join(
                f"### {r['persona_fa']} ({r['member_id']} | {r['model']}):\n{r['content'][:800]}"
                for r in r3_outputs
                if r.get("content")
            )

    # 3.5 Layer 3+ — Extra Invited Guests (e.g., all journalist & writer agents)
    for eg_id in extra_guest_ids:
        if time.monotonic() > deadline - 60:
            break
        eg_meta = agents.get(eg_id, {})
        eg_title = eg_meta.get("title_fa", eg_id)
        eg_cfg = {
            "persona_fa": eg_title,
            "provider": eg_meta.get("provider", "groq"),
            "primary_model": eg_meta.get("primary_model", "qwen/qwen3.8-27b"),
            "fallback_chain": eg_meta.get(
                "fallback_chain",
                [
                    {"provider": "google_gemini", "model": "gemini-3.1-flash-lite"},
                    {"provider": "local_router", "model": "auto-free"},
                ],
            ),
        }
        eg_res = invoke_council_member(
            eg_id,
            eg_cfg,
            reg,
            f"تو {eg_title} هستی و به دعوت ویژه در جلسه شورای پویا معتمدی برای پروژه {project} حضور داری. "
            "از زاویه تخصصی تحریریه، خبرنویسی، تیترزنی، Discover، برندسازی رسانه‌ای و سئوی محتوا در حداکثر ۴ نکته تیز و عملیاتی پیشنهاد بده.",
            f"موضوع جلسه: {topic}\n\n--- خلاصه مناظره اعضا ---\n{(r3_digest or r2_digest or r1_digest)[:1600]}",
            max_tokens=320,
            exhausted_keys=exhausted_keys,
            scorecard=scorecard,
        )
        guest_checkins.append({"stage": f"مهمان ویژه تحریریه ({eg_title})", "output": eg_res})

    # 4. Layer 2 — Final Audit Gate by All 6 Low-Chatter Specialist Observers
    obs_outputs: list[dict[str, Any]] = []
    for obs_id in observers:
        if time.monotonic() > deadline - 55:
            obs_outputs.append({
                "member_id": obs_id,
                "persona_fa": agents.get(obs_id, {}).get("persona_fa", obs_id),
                "status": "skipped_time_budget",
                "model": agents.get(obs_id, {}).get("primary_model", ""),
                "content": "NO_OBJECTION",
                "reason": "time_budget",
            })
            continue
        ocfg = agents.get(obs_id, {})
        sys_p = (
            f"تو {ocfg.get('title_fa', obs_id)} در گیت نهایی لایه ۲ شورای پویا معتمدی هستی و «کم‌حرف» هستی. "
            f"حوزه نظارت: {ocfg.get('focus', '')}. "
            "نتیجه ۳ دور مناظره چالشی و هر ۲ حکم کارفرما را بررسی کن؛ اگر هنوز ریسک حیاتی یا خطای پنهان مانده در حداکثر ۳ خط بسیار تیز بنویس؛ "
            "در غیر این صورت دقیقاً فقط عبارت NO_OBJECTION را برگردان."
        )
        usr_p = (
            f"موضوع: {topic} (پروژه {project})\n\n"
            f"--- احکام زنده کارفرما ---\n{guest_checkin_1.get('content','')[:800]}\n\n{guest_checkin_2.get('content','')[:800]}\n\n"
            f"--- جمع‌بندی دور ۳ اعضا ---\n{(r3_digest or r2_digest or r1_digest)[:2400]}"
        )
        res = invoke_council_member(
            obs_id,
            ocfg,
            reg,
            sys_p,
            usr_p,
            max_tokens=280,
            exhausted_keys=exhausted_keys,
            scorecard=scorecard,
        )
        obs_outputs.append(res)

    obs_digest = "\n".join(
        f"- {o['persona_fa']}: {o['content'][:300]}"
        for o in obs_outputs
        if o.get("content") and "NO_OBJECTION" not in o["content"].upper()
    )

    # 6. Grand Binding Synthesis & Action Plan by Pooya Motamedi (NEVER exits early)
    synthesis_prompt = (
        f"موضوع: {topic} | پروژه: {project} | مهمان لایه ۳: {guest_info.get('title_fa')} ({guest_info.get('agent_role')})\n"
        f"تعداد دورهای مناظره: {len(all_rounds)} | بازدیدهای مرورگر زنده با UTM: {len(utm_visits)} | تحقیقات زنده وب: {len(research_logs)}\n\n"
        f"--- نتیجه‌گیری‌های میانی پویا ---\n1) {mid1.get('content','')[:700]}\n2) {mid2.get('content','')[:700]}\n\n"
        f"--- احکام زنده نماینده کارفرما (۲ نوبت) ---\nنوبت ۱:\n{guest_checkin_1.get('content','')[:1000]}\n\nنوبت ۲:\n{guest_checkin_2.get('content','')[:1000]}\n\n"
        f"--- جمع‌بندی نهایی دور ۳ اعضا ---\n{r3_digest[:2600]}\n\n"
        f"--- هشدارهای ناظران لایه ۲ ---\n{obs_digest[:900] or 'همه ناظران بدون اعتراض (NO_OBJECTION).'}\n\n"
        "خروجی نهایی را در قالب Markdown فارسی با بخش‌های زیر بنویس:\n"
        "1. خلاصه مدیریتی و نتیجه بزرگ جلسه (۴ خط)\n"
        "2. تندترین تعارض‌ها، ادعاهای باطل‌شده و چگونگی رسیدن به اجماع (با ذکر نام اعضا)\n"
        f"3. جمع‌بندی احکام زنده نماینده کارفرما ({guest_info.get('title_fa', guest_info.get('agent_role', project))})\n"
        "4. یافته‌های کلیدی مرورگر زنده (UI/موبایل/CTA) و رقیب‌شناسی وب\n"
        "5. برنامه اقدام قطعی صفحه‌به‌صفحه (۶ تا ۸ تسک با URL/ID، مالک، خروجی قابل سنجش و اولویت)\n"
        "6. شاخص‌های پیگیری در جلسه بعدی (GSC + GA4 + UTM)"
    )
    closing = invoke_council_member(
        chair_id,
        chair_cfg,
        reg,
        "تو پویا معتمدی، رئیس و دبیر دائمی شورای چالشی هوش مصنوعی هستی. با جمع‌بندی تمام نتیجه‌گیری‌های میانی، احکام زنده کارفرما، فکت‌های مرورگر/رقبا و مناظره ۳ دوره‌ای، مصوبه نهایی و بی‌تعارف شورا را تدوین کن.",
        synthesis_prompt,
        max_tokens=1800,
        exhausted_keys=exhausted_keys,
        scorecard=scorecard,
    )
    final_synthesis = closing.get("content") or _build_deterministic_pooya_report(
        project=project,
        topic=topic,
        guest_info=guest_info,
        rep_outputs=rep_outputs,
        obs_outputs=obs_outputs,
        guest_output=guest_output,
    )

    # 7. Write Detailed War-Room Multi-Round Persian Report
    report_filename = f"{utc_now().strftime('%Y%m%d_%H%M%S')}_{slugify(project, 24)}_{slugify(topic, 32)}.md"
    report_path = REPORTS_DIR / report_filename
    all_member_outputs = [r for rd in all_rounds for r in rd["outputs"]] + obs_outputs
    early_exits = [x for x in all_member_outputs if x.get("status") == "exited_early"]

    utm_table_lines = [
        "| عضو بازدیدکننده | URL با UTM ثبت‌شده در GA4 | HTTP | GA4 فعال | سرریز موبایل | واتساپ در صفحه | فرم |",
        "|---|---|---:|---|---|---|---|",
    ]
    for v in utm_visits:
        utm_table_lines.append(
            f"| `{v.get('member_id')}` | `{v.get('utm_url')}` | `{v.get('http_status',0)}` | `{v.get('ga_detected',False)}` | `{v.get('mobile_overflow','—')}` | `{v.get('has_whatsapp_on_page','—')}` | `{v.get('forms_count',0)}` |"
        )

    citation_table_lines: list[str] = []
    if citation_probe_results:
        cited_cnt = sum(1 for x in citation_probe_results if x["cited"])
        citation_table_lines = [
            f"## 🤖 تست کور استناد برند در مدل‌های هوش مصنوعی ({cited_cnt}/{len(citation_probe_results)} استناد)",
            "",
            "| عضو شورا | مدل هوش مصنوعی | نتیجه استناد | خلاصه پاسخ کور مدل به سوال بیمار |",
            "|---|---|---|---|",
        ]
        for x in citation_probe_results:
            badge = "✅ ذکر شد" if x["cited"] else "❌ ذکر نشد"
            citation_table_lines.append(
                f"| `{x['member_id']}` | `{x['model']}` | {badge} | {x['excerpt'][:180].replace('|', '/')} |"
            )
        citation_table_lines.append("")

    research_lines = [ctools.format_research_observation(r) for r in research_logs]
    intervention_lines = [f"### {ci['stage']} (`{ci['model']}`)\n\n{ci['content']}\n" for ci in chair_interventions]
    spec_consult_lines = [
        f"### {sc['stage']} — {sc['persona_fa']} (`{sc['member_id']}` | `{sc['model']}`)\n**سوال:** {sc['question']}\n\n**پاسخ:** {sc['answer']}\n"
        for sc in mid_specialist_consults
    ]
    guest_lines = [
        f"### {gc['stage']} (`{gc['output'].get('status')}` — `{gc['output'].get('model')}`)\n\n**پاسخ رسمی:**\n{gc['output'].get('content','')}\n"
        for gc in guest_checkins
    ]

    round_sections: list[str] = []
    for rd in all_rounds:
        round_sections.append(f"## 🗣️ {rd['title']}\n")
        for r in rd["outputs"]:
            round_sections.append(
                f"### {r['persona_fa']} (`{r['member_id']}` — `{r['model']}` | `{r['status']}`)\n\n"
                + (r["content"] if r.get("content") else f"_خروج زودهنگام / ردشده: {r.get('reason','')}_")
                + "\n"
            )
        round_sections.append("---\n")

    report_md = "\n".join([
        "---",
        f"name: pooya-council-{slugify(project, 24)}",
        f"session_id: {session_id}",
        f"project: {project}",
        f"guest_agent: {guest_info.get('agent_role')}",
        f"rounds_completed: {len(all_rounds)}",
        f"utm_browser_visits: {len(utm_visits)}",
        f"live_web_researches: {len(research_logs)}",
        "labels: [pooya-council, ai-council, adversarial-war-room, utm-browser, live-guest]",
        "scope: project",
        f"created_at: {utc_now_iso()}",
        "---",
        "",
        f"# 🏛️ صورت‌جلسه اتاق جنگ چالشی شورای هوش مصنوعی پویا معتمدی (v3.0) — `{project}`",
        "",
        f"- **شناسه نشست:** `{session_id}`",
        f"- **موضوع:** {topic}",
        f"- **ساختار اجرا:** `{len(all_rounds)}` دور مناظره چالشی + `{len(chair_interventions)}` مداخله میانی پویا معتمدی + `{len(guest_checkins)}` استعلام زنده از `{guest_info.get('agent_role')}` + `{len(mid_specialist_consults)}` احضار ناظر تخصصی وسط جلسه",
        f"- **بازدیدهای واقعی مرورگر Chromium با UTM (قابل ردیابی در GA4):** `{len(utm_visits)}` بازدید | **تحقیق زنده رقبا در وب:** `{len(research_logs)}` کوئری",
        f"- **رئیس و دبیر دائمی:** پویا معتمدی (`pooya-motamedi`) — وضعیت: `{closing['status']}` (`{closing['model']}`)",
        f"- **نمایندگان فعال لایه ۱:** {sum(1 for r in r1_outputs if r.get('content'))}/{len(core_reps)} | **خروج زودهنگام کل نشست:** {len(early_exits)}",
        "",
        "---",
        "",
        "## 📋 مصوبه بزرگ نهایی پویا معتمدی",
        "",
        final_synthesis,
        "",
        "---",
        "",
        "## 🌐 جدول بازدیدهای مرورگر زنده با UTM اختصاصی هر عضو (قابل ردیابی در GA4)",
        "",
        *utm_table_lines,
        "",
        *citation_table_lines,
        "## 🔎 یافته‌های زنده تحقیق وب و رقبا وسط جلسه",
        "",
        *research_lines,
        "",
        "---",
        "",
        "## ⚖️ مداخلات میانی و نتیجه‌گیری‌های خرد پویا معتمدی",
        "",
        *intervention_lines,
        "## 🩺 استعلام‌های زنده از نماینده کارفرما وسط جلسه (لایه ۳)",
        "",
        *guest_lines,
        "## 🎯 احضارهای تخصصی میانی (لایه ۲ وسط بحث)",
        "",
        *(spec_consult_lines or ["_احضار میانی ثبت نشد._"]),
        "---",
        "",
        *round_sections,
        "## 🛡️ گیت نهایی ناظران تخصصی کم‌حرف (لایه ۲)",
        "",
        *[
            f"- **{o['persona_fa']} (`{o['member_id']}` | `{o['status']}`):** "
            + (o["content"].replace("\n", " ") if o.get("content") else f"_خروج زودهنگام: {o.get('reason','')}_")
            for o in obs_outputs
        ],
        "",
    ])
    report_path.write_text(report_md, encoding="utf-8")

    # 8. Persist Scorecard
    scorecard["sessions_completed"] = int(scorecard.get("sessions_completed", 0)) + 1
    scorecard["last_session_id"] = session_id
    scorecard["last_report"] = str(report_path)
    save_json_atomic(SCORECARD_PATH, scorecard)

    # 9. Dispatch directly to Layer-3 Project Guest Inbox via agent_council_bus.py
    dispatched_msg = None
    if not args.no_dispatch:
        dispatched_msg = bus.post_message(
            from_role=chair_id,
            to_role=guest_info.get("agent_role", "seo-geo-optimizer"),
            domain=guest_info.get("domain", project),
            topic=f"[شورای پویا معتمدی] {topic}",
            priority="high",
            payload={
                "session_id": session_id,
                "project": project,
                "report_path": str(report_path),
                "summary": final_synthesis[:1400],
                "active_core_reps": sum(1 for r in rep_outputs if r.get("content")),
                "early_exits": [e["member_id"] for e in early_exits],
            },
        )

    # 10. Update Queue item if session was dequeued (re-read under lock so newly enqueued items are preserved)
    if queue_item is not None:
        with _queue_lock():
            fresh_q = load_queue()
            for it in fresh_q.get("items", []):
                if it.get("id") == queue_item.get("id"):
                    it["status"] = "done"
                    it["finished_at"] = utc_now_iso()
                    it["report_path"] = str(report_path)
                    it["session_id"] = session_id
                    break
            save_queue(fresh_q)

    # 10.5 Post-Session Self-Evolution: extract concrete skills, debunked mistakes, and observer checklists for every member
    evolved_count = 0
    try:
        participated = [chair_id] + list(core_reps) + list(observers)
        evo_prompt = (
            f"پروژه: {project} | موضوع: {topic}\n\n"
            f"--- مصوبه نهایی ---\n{final_synthesis[:2400]}\n\n"
            f"--- احضارهای تخصصی و گیت لایه ۲ ---\n{obs_digest[:1200]}\n\n"
            "خروجی را فقط به صورت یک JSON معتبر با ساختار زیر برگردان (برای هر عضوی که درس جدید، ادعای باطل‌شده یا چک‌لیست جدید داشته):\n"
            '{"members": {"<member_id>": {"skills_add": ["..."], "mistakes_add": ["..."], "patterns_add": ["..."], "checklist_add": ["..."]}}}'
        )
        evo_res = invoke_council_member(
            chair_id,
            chair_cfg,
            reg,
            "تو پویا معتمدی هستی. پس از پایان جلسه، درس‌های یادگیری و اشتباهات باطل‌شده هر یک از اعضای اصلی (لایه ۱) و چک‌لیست‌های جدید ناظران تخصصی (لایه ۲) را به‌صورت JSON فشرده استخراج کن تا در جلسه بعدی ماهرتر شوند.",
            evo_prompt,
            max_tokens=900,
            exhausted_keys=exhausted_keys,
            scorecard=scorecard,
        )
        evolved_count = mev.apply_evolution_json(
            evo_res.get("content", ""),
            session_id=session_id,
            project=project,
            roster_agents=agents,
            participated_ids=participated,
        )
    except Exception:
        evolved_count = 0

    save_budget_ledger(budget_ledger)

    # 11. Best-effort auto-sync report, brains & council state to Main Hermes (hamzad-server) when running remotely
    is_local_turkey_dashboard = str(COUNCIL_DIR.resolve()).startswith("/opt/projects/hamzad-hermes-dashboard")
    if not is_local_turkey_dashboard and os.getenv("POOYA_SKIP_SCP", "0") != "1":
        try:
            import subprocess
            subprocess.run(
                [
                    "scp", "-q", "-o", "ConnectTimeout=8",
                    str(report_path),
                    "hamzad-server:/opt/projects/hamzad-hermes-dashboard/data/memories/pooya_council/reports/",
                ],
                timeout=20,
                check=False,
            )
            subprocess.run(
                [
                    "scp", "-q", "-o", "ConnectTimeout=8",
                    str(QUEUE_PATH),
                    str(SCORECARD_PATH),
                    str(BUDGET_LEDGER_PATH),
                    "hamzad-server:/opt/projects/hamzad-hermes-dashboard/data/memories/pooya_council/",
                ],
                timeout=20,
                check=False,
            )
            subprocess.run(
                [
                    "scp", "-rq", "-o", "ConnectTimeout=8",
                    str(mev.BRAINS_DIR),
                    "hamzad-server:/opt/projects/hamzad-hermes-dashboard/data/memories/pooya_council/",
                ],
                timeout=20,
                check=False,
            )
        except Exception:
            pass

    print(json.dumps({
        "status": "completed",
        "session_id": session_id,
        "project": project,
        "topic": topic,
        "report_path": str(report_path),
        "dispatched_to": dispatched_msg.get("to_role") if dispatched_msg else None,
        "dispatched_msg_id": dispatched_msg.get("id") if dispatched_msg else None,
        "active_core_reps": sum(1 for r in rep_outputs if r.get("content")),
        "early_exits": len(early_exits),
        "members_evolved": evolved_count,
        "chair_assigned_guests": extra_guest_ids,
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_budget(_args: argparse.Namespace) -> int:
    roster = load_json(ROSTER_PATH, {})
    agents = roster.get("agents", {})
    ledger = load_budget_ledger()
    rows = []
    for mid, cfg in agents.items():
        if cfg.get("budget_cap_usd") is not None:
            cap = float(cfg["budget_cap_usd"])
            entry = (ledger.get("members") or {}).get(mid) or {}
            spent = float(entry.get("spent_usd") or 0.0)
            rows.append({
                "member_id": mid,
                "persona_fa": cfg.get("persona_fa", mid),
                "primary_model": cfg.get("primary_model"),
                "budget_cap_usd": cap,
                "spent_usd": round(spent, 6),
                "remaining_usd": round(max(0.0, cap - spent), 6),
                "calls": int(entry.get("calls") or 0),
                "permanent": bool(cfg.get("budget_permanent", True)),
            })
    print(json.dumps({"updated_at": ledger.get("updated_at"), "budgeted_members": rows}, ensure_ascii=False, indent=2))
    return 0


def cmd_member_brains(_args: argparse.Namespace) -> int:
    rows = mev.list_all_brains_summary()
    if not rows:
        print("No member brains recorded yet.")
        return 0
    print(f"Pooya Council Self-Learning Member Brains ({len(rows)} members):")
    for r in rows:
        print(
            f"  - {r['member_id']:26s} | Lv.{r['skill_level']:2d}/10 | sess={r['sessions']:2d} | "
            f"skills={r['skills']} | mistakes_fixed={r['mistakes_learned']} | patterns={r['patterns']} | checklists={r['checklists']} | {r['persona_fa']}"
        )
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Pooya Motamedi AI Surplus Council Engine")
    sub = p.add_subparsers(dest="command", required=True)

    sp_enq = sub.add_parser("enqueue", help="Add a topic to Pooya Council nightly queue")
    sp_enq.add_argument("--project", required=True)
    sp_enq.add_argument("--topic", required=True)
    sp_enq.add_argument("--urls", nargs="*", default=[])
    sp_enq.add_argument("--priority", choices=["normal", "high", "critical"], default="normal")
    sp_enq.add_argument("--notes", default="")
    sp_enq.add_argument("--not-before", default=None, help="Earliest UTC date (YYYY-MM-DD) when cron may run this agenda")
    sp_enq.add_argument("--ai-citation-probe", action="store_true", help="Ask every AI model in the council whether it cites the brand on real user queries")
    sp_enq.set_defaults(func=cmd_enqueue)

    sp_lq = sub.add_parser("list-queue", help="List items in Pooya Council queue")
    sp_lq.add_argument("--status", choices=["pending", "running", "done", "failed", "all"], default="all")
    sp_lq.add_argument("--json", action="store_true")
    sp_lq.set_defaults(func=cmd_list_queue)

    sp_chk = sub.add_parser("check-surplus", help="Check healthy keys and token surplus readiness")
    sp_chk.add_argument("--live-probe", action="store_true")
    sp_chk.add_argument("--json", action="store_true")
    sp_chk.set_defaults(func=cmd_check_surplus)

    sp_run = sub.add_parser("run-session", help="Run a Pooya Council session (explicit or next from queue)")
    sp_run.add_argument("--project", default=None)
    sp_run.add_argument("--topic", default=None)
    sp_run.add_argument("--urls", nargs="*", default=[])
    sp_run.add_argument("--notes", default="")
    sp_run.add_argument("--max-minutes", type=int, default=45)
    sp_run.add_argument("--rounds", type=int, default=3, help="Number of deep deliberation rounds (1-4, default 3)")
    sp_run.add_argument("--no-live-guest", action="store_true", help="Skip live Hermes guest bridge and use LLM simulation")
    sp_run.add_argument("--ai-citation-probe", action="store_true", help="Run blind AI brand citation probe across core models before debate")
    sp_run.add_argument("--dry-run", action="store_true")
    sp_run.add_argument("--no-dispatch", action="store_true")
    sp_run.set_defaults(func=cmd_run_session)

    sp_sc = sub.add_parser("scorecard", help="Show model & member reliability scorecard")
    sp_sc.set_defaults(func=cmd_scorecard)

    sp_mb = sub.add_parser("member-brains", help="Show persistent self-learning memory & skill levels of all council members")
    sp_mb.set_defaults(func=cmd_member_brains)

    sp_bg = sub.add_parser("budget", help="Show permanent USD budget caps and spend for budgeted council members")
    sp_bg.set_defaults(func=cmd_budget)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
