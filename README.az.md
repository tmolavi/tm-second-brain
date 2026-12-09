🌐 **[English](README.md) | [فارسی](README.fa.md) | [Türkçe](README.tr.md) | [Azərbaycanca](README.az.md) | [العربية](README.ar.md)**

# TM Second Brain (`tm-second-brain`)

**AI agentləri üçün açıq mənbəli, modeldən asılı olmayan, lokal-əsaslı (local-first) və $0.00 xərcli daimi yaddaş infrastrukturu.**

---

## Layihə İcmalı və İmkanlar

**`tm-second-brain`** Markdown + YAML frontmatter əsasında sessiyalararası daimi yaddaş təmin edir:
- **Ödənişsiz Oflayn Axtarış:** Python stdlib BM25 + SQLite FTS5 + wikilink qraf genişlənməsi.
- **Məxfilik və Açar Mühafizəsi:** API açarlarını və gizli yolları avtomatik maskalayır.
- **MCP Serveri:** `tm-brain mcp` vasitəsilə Codex, Claude Code, Gemini CLI və Antigravity dəstəyi.

---

## Sürətli Başlanğıc

```bash
python3 -m tm_second_brain.cli --vault ./my-vault init --template developer-agent
python3 -m tm_second_brain.cli --vault ./my-vault remember --title "WAL" --body "Enable SQLite WAL." --project core
python3 -m tm_second_brain.cli --vault ./my-vault search "WAL" --project core
```

---

## Süni İntellekt Modelləri, API-lər və İnteqrasiyalar

Standart rejimdə **$0.00 və API açarı olmadan** işləyir. İstəyə bağlı vektor axtarışı üçün lokal Ollama (`BAAI/bge-m3`) və ya standart embedding API-ləri istifadə edilə bilər. Bkz: [`docs/MOLAVI-AI-MODEL-API-STANDARD.md`](docs/MOLAVI-AI-MODEL-API-STANDARD.md). [MIT Lisenziyası](LICENSE).

---

## Əlaqəli Tədqiqatlar və Məqalələr (Molavi.pro)

- **[TM Second Brain: AI agentləri üçün lokal daimi yaddaş](https://molavi.pro/az/notes/tm-second-brain-persistent-memory)** — Lokal daimi yaddaş memarlığı və MCP inteqrasiyası bələdçisi.
