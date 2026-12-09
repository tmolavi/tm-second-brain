🌐 **[English](README.md) | [فارسی](README.fa.md) | [Türkçe](README.tr.md) | [Azərbaycanca](README.az.md) | [العربية](README.ar.md)**

# TM Second Brain (`tm-second-brain`)

**Yapay zeka ajanları ve ekipler için açık kaynaklı, modelden bağımsız, yerel öncelikli (local-first) ve $0.00 maliyetli kalıcı bellek altyapısı.**

---

## Proje Özeti ve Özellikler

**`tm-second-brain`**, oturumlar arası kalıcı belleği Markdown + YAML frontmatter formatında sunar:
- **Sıfır Maliyetli Çevrimdışı Arama:** Python stdlib BM25 + SQLite FTS5 + wikilink grafik genişletmesi.
- **Çakışma Tespiti ve Geçmiş:** `.tm-brain/corrections.jsonl` ile değiştirilemez düzeltme günlüğü.
- **Gizlilik ve Sır Maskeleme:** API anahtarlarını ve özel yolları otomatik olarak maskeler.
- **MCP Sunucusu ve Ajan Adaptörleri:** `tm-brain mcp` ile Codex, Claude Code, Gemini CLI, Cursor ve Antigravity uyumu.

---

## Hızlı Başlangıç

```bash
python3 -m tm_second_brain.cli --vault ./my-vault init --template developer-agent
python3 -m tm_second_brain.cli --vault ./my-vault remember --title "WAL" --body "Enable SQLite WAL." --project core
python3 -m tm_second_brain.cli --vault ./my-vault search "WAL" --project core
```

---

## Yapay Zeka Modelleri, API'ler ve Entegrasyonlar

Varsayılan olarak **$0.00 ve API anahtarsız** çalışır. İsteğe bağlı vektör arama için yerel Ollama (`BAAI/bge-m3`) veya bulut embedding API'leri bağlanabilir. Bkz: [`docs/MOLAVI-AI-MODEL-API-STANDARD.md`](docs/MOLAVI-AI-MODEL-API-STANDARD.md). [MIT Lisansı](LICENSE) ile sunulmaktadır.

---

## İlgili Araştırmalar ve Makaleler (Molavi.pro)

- **[TM Second Brain: Yapay Zeka Ajanları İçin Kalıcı Bellek](https://molavi.pro/tr/notes/tm-second-brain-persistent-memory)** — Yerel öncelikli bellek, çakışma çözümü ve MCP entegrasyonu rehberi.
