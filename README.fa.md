<div dir="rtl" align="right">

🌐 **[English](README.md) | [فارسی](README.fa.md) | [Türkçe](README.tr.md) | [Azərbaycanca](README.az.md) | [العربية](README.ar.md)**

# TM Second Brain (`tm-second-brain`)

**زیرساخت حافظه ماندگار، محلی (Local-First) و مستقل از مدل برای ایجنت‌های هوش مصنوعی و تیم‌های انسانی با هزینه پیش‌فرض ۰ دلار.**

---

## معرفی و مسئله‌ای که حل می‌کند

ایجنت‌های هوش مصنوعی بین جلسات کاری حافظه خود را از دست می‌دهند یا به سرویس‌های ابری گران وابسته می‌شوند. **`tm-second-brain`** یک سیستم حافظه مبتنی بر Markdown + YAML Frontmatter (`mem_<YYYYMMDD>_<hash>`) ارائه می‌دهد که بدون نیاز به اینترنت یا کلید API پولی، از بازیابی BM25/FTS5، تاریخچه اصلاحات (`.tm-brain/corrections.jsonl`)، سانسور خودکار کلیدهای محرمانه و سرور استاندارد MCP (`tm-brain mcp`) پشتیبانی می‌کند.

---

## ویژگی‌های کلیدی

- **حافظه ماندگار با چرخه حیات:** `draft` → `active` → `superseded` → `archived` همراه با تاریخچه عدم تعارض.
- **بازیابی آفلاین با هزینه صفر:** موتور BM25 و SQLite FTS5 پایتون + بسط گراف ویکی‌لینک‌ها.
- **حریم خصوصی و سانسور اسرار:** حذف خودکار کلیدها و توکن‌ها در خروجی‌ها و مسیرهای `private_paths`.
- **پشتیبانی از Obsidian و ایجنت‌های کدنویسی:** سازگار با Codex، Claude Code، Gemini CLI، OpenCode، Goose و Antigravity.
- **پشتیبان‌گیری امن:** فایل‌های `.tar.gz` با تاییدیه SHA-256 و سه قالب آماده Vault.

---

## نصب و نمونه استفاده

```bash
python3 -m tm_second_brain.cli --vault ./my-vault init --template developer-agent
python3 -m tm_second_brain.cli --vault ./my-vault remember --title "WAL" --body "Enable SQLite WAL." --project core
python3 -m tm_second_brain.cli --vault ./my-vault search "WAL" --project core
```

---

## مدل‌های هوش مصنوعی، APIها و یکپارچه‌سازی‌ها

این پروژه به‌طور پیش‌فرض **بدون نیاز به هیچ مدل پولی ($0.00)** کار می‌کند. برای بازیابی برداری یا بازرتبه‌بندی اختیاری می‌توانید از Ollama محلی (`BAAI/bge-m3`) یا ارائه‌دهندگان ابری استاندارد استفاده کنید. سند [`docs/MOLAVI-AI-MODEL-API-STANDARD.md`](docs/MOLAVI-AI-MODEL-API-STANDARD.md) را مطالعه کنید.

---

## امنیت، مشارکت و مجوز

تمام کلیدها از محیط خوانده شده و در خروجی‌ها سانسور می‌شوند. منتشرشده تحت مجوز [MIT](LICENSE).

---

## پژوهش‌ها و مقالات مرتبط در Molavi.pro

- **[TM Second Brain: حافظه ماندگار محلی برای ایجنت‌های هوش مصنوعی](https://molavi.pro/fa/notes/tm-second-brain-persistent-memory)** — راهنمای کامل معماری حافظه ماندگار، مدیریت تعارض و اتصال MCP با هزینه صفر.

</div>
