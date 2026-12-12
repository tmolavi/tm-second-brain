# ردیابی دقیق مسیر یک مقاله واقعی از Trigger تا Publish (`HERMES_PATH.md`)

**مورد واقعی ردیابی‌شده:** پست `#217699` در سایت `vazeh.com` (کلیدواژه: `هوش مصنوعی chefgpt`، شناسه `kw_id=34418`، زمان انتشار: `2026-12-12 16:00:27,494 UTC`).

---

## زنجیره گام‌به‌گام (Trigger → Publish)

### 1. `scheduler`
- **مکانیزم:** `cron.service` در سرور ترکیه (`178.208.187.187`) طبق `crontab -l` کاربر `root`:
  ```cron
  0 * * * * flock -n /tmp/fa_vazeh.lock bash -c "set -a; source /opt/projects/turkey-automation/.gateway_env; set +a; python3 /opt/projects/turkey-automation/vazeh/fa_vazeh_daily_cron.py" >> /var/log/fa_vazeh_cron.log 2>&1
  ```
- **زمان اجرا:** ساعت `16:00:00 UTC` روز `2026-12-12`.

↓

### 2. `script`
- **فایل:** `/opt/projects/turkey-automation/vazeh/fa_vazeh_daily_cron.py`
- **نقطه ورود:** `main()` در خطوط `L107–L144` (بارگذاری متغیرهای `HAMZAD_GATEWAY_KEY` از `.gateway_env` در `L25`).

↓

### 3. `source`
- **فایل منبع:** `/opt/projects/turkey-automation/memories/triboon_longtail_bank.sqlite3` (جدول `keywords`)
- **کد:** `fa_vazeh_daily_cron.py:L108-114`
  ```sql
  SELECT id, keyword, topic_slug FROM keywords WHERE status='unused' AND topic_slug IN (...) ORDER BY RANDOM() LIMIT 5
  ```
- **رکورد انتخاب‌شده (تأیید مستقیم از SQLite و لاگ):**
  `(id=34418, keyword='هوش مصنوعی chefgpt', topic_slug='02_tech_software_mobile', status='used')`

↓

### 4. `Hermes/Gateway`
- **سرویس:** کانتینر `hamzad-gateway` روی پورت `127.0.0.1:8080` (توجه: اینجا `hamzad-gateway` استفاده می‌شود، نه `hermes` CLI/agent مستقیم).
- **کد:** `generate_evergreen(kw, topic)` در `fa_vazeh_daily_cron.py:L60-81` (`POST http://127.0.0.1:8080/v1/chat/completions` با مدل `hamzad-balanced`, `max_tokens=2200`, `temperature=0.4`).
- **وضعیت لاگ:** در لاگ‌های `docker logs --since 2026-12-12T15:59:00Z --until 2026-12-12T16:02:00Z hamzad-gateway` خروجی stdout ثبت نشده بود (`NOT_VERIFIED` در stdout کانتینر)، اما بازگشت JSON معتبر با دریافت `res.get("id")` و چاپ خط نهایی `PUBLISHED` در `L139` اثبات می‌شود.

↓

### 5. `image generation`
- **فایل:** `/opt/projects/hamzad-core/skills/hermes-image-forge/scripts/image_forge.py`
- **کد:** `upload_image()` در `fa_vazeh_daily_cron.py:L84-104`
  - ابتدا `stock-remix` (`L88`) و در صورت نیاز `generate` (`L90`) با خروجی WebP (`--aspect 16:9 --max-kb 120`).
  - سپس آپلود به وردپرس: `POST https://vazeh.com/wp-json/wp/v2/media` (`L96`) که `media_id` را برمی‌گرداند.

↓

### 6. `quality gate`
- **فیلتر خط قرمز پیش از تولید:** `RED_LINES` در `fa_vazeh_daily_cron.py:L42, L117-118`
- **فیلتر ضدتکرار روی وردپرس:** `already_on_wp(kw)` (`GET https://vazeh.com/wp-json/wp/v2/posts?search=...`) در `L50-57, L119-122`
- **گیت سلامت خروجی JSON:** `if not art or not art.get("title") or not art.get("content_html")` در `L124`
- **فیلتر خط قرمز پس از تولید:** `if any(r in (art["title"] + art["content_html"]) for r in RED_LINES)` در `L126-127`

↓

### 7. `CMS/API`
- **اندپوینت:** `POST https://vazeh.com/wp-json/wp/v2/posts` (`WP_BASE` در `L20`)
- **کد:** `fa_vazeh_daily_cron.py:L129-138`
  - ارسال `payload` شامل `title`, `excerpt`, `content`, `status="publish"`, و در صورت موفقیت آپلود تصویر `featured_media=media_id`.
  - پس از پاسخ موفق (`res.get("id")`), به‌روزرسانی دیتابیس `triboon_longtail_bank.sqlite3`: `UPDATE keywords SET status='used' WHERE id=34418` (`L137-138`).

↓

### 8. `published post`
- **فایل لاگ:** `/var/log/fa_vazeh_cron.log`
- **خط لاگ واقعی:**
  ```text
  2026-12-12 16:00:27,494 [INFO] fa_vazeh: PUBLISHED TRIBOON #217699 [02_tech_software_mobile] kw_id=34418 -> https://vazeh.com/%d9%87%d9%88%d8%b4-%d9%85%d8%b5%d9%86%d9%88%d8%b9%db%8c-chefgpt-%d8%af%d8%b3%d8%aa%db%8c%d8%a7%d8%b1-%d9%87%d9%88%d8%b4%d9%85%d9%86%d8%af-%d8%a2%d8%b4%d9%be%d8%b2%db%8c-%d8%b4%d9%85%d8%a7/
  ```
