<div dir="rtl" align="right">

🌐 **[English](README.md) | [فارسی](README.fa.md) | [Türkçe](README.tr.md) | [Azərbaycanca](README.az.md) | [العربية](README.ar.md)**

# TM Second Brain (`tm-second-brain`)

**بنية تحتية مفتوحة المصدر ومستقلة عن النماذج للذاكرة الدائمة وإدارة المعرفة لوكلاء الذكاء الاصطناعي بتكلفة افتراضية $0.00.**

---

## نظرة عامة والمزايا

يوفر **`tm-second-brain`** ذاكرة دائمة محلية بصيغة Markdown وYAML Frontmatter تعمل بالكامل دون اتصال بالإنترنت:
- **بحث محلي مجاني:** محرك BM25 مدمج مع SQLite FTS5 وتوسيع الروابط الدلالية.
- **الخصوصية وتنقيح الأسرار:** إخفاء تلقائي لمفاتيح API والمسارات الخاصة.
- **خادم MCP:** دعم قياسي عبر `tm-brain mcp` لوكلاء Codex وClaude Code وGemini CLI وAntigravity.

---

## البدء السريع

```bash
python3 -m tm_second_brain.cli --vault ./my-vault init --template developer-agent
python3 -m tm_second_brain.cli --vault ./my-vault remember --title "WAL" --body "Enable SQLite WAL." --project core
python3 -m tm_second_brain.cli --vault ./my-vault search "WAL" --project core
```

---

## نماذج الذكاء الاصطناعي وواجهات API والتكاملات

يعمل النظام افتراضياً **بتكلفة $0.00 ودون مفاتيح API**. ويمكن ربطه اختيارياً بـ Ollama المحلي (`BAAI/bge-m3`) أو واجهات التضمين السحابية. راجع [`docs/MOLAVI-AI-MODEL-API-STANDARD.md`](docs/MOLAVI-AI-MODEL-API-STANDARD.md). مرخّص بموجب [رخصة MIT](LICENSE).

---

## أبحاث ومقالات ذات صلة على Molavi.pro

- **[TM Second Brain: ذاكرة دائمة محلية لوكلاء الذكاء الاصطناعي](https://molavi.pro/ar/notes/tm-second-brain-persistent-memory)** — دليل شامل للذاكرة المحلية الدائمة وحل التعارضات وتكامل MCP.

</div>
