# موارد بدون مدرک مستقیم یا غیرقابل اثبات (`UNKNOWN_OR_UNVERIFIED.md`)

> طبق دستور، هیچ نتیجه‌گیری از روی فایل‌های حافظه (`MEMORY.md` / `project_dossiers`) یا نام فایل‌ها انجام نشده و موارد فاقد مدرک مستقیم با مقدار `NOT_VERIFIED` ثبت شده‌اند.

1. **`en.vazeh.com` (وضعیت اجرا و انتشار فعلی):**
   - روی سرور ترکیه (`crontab`, `/opt/projects/turkey-automation/`, `systemd`) و فنلاند هیچ اسکریپت یا کرون فعالی برای `en.vazeh.com` وجود ندارد.
   - وضعیت احتمالی کرون یا پنل روی هاست خارجی (کیوبو) مستقیماً بررسی نشده -> **`NOT_VERIFIED`**.

2. **`carenpanel.net` (وضعیت اجرا و انتشار فعلی):**
   - در `/opt/projects/turkey-automation/carenpanel/` فقط فایل `.env` وجود دارد و هیچ اسکریپت یا کرون فعالی روی سرور ترکیه یا فنلاند برای آن ثبت نشده است.
   - وضعیت انتشار از سایر سیستم‌ها یا n8n -> **`NOT_VERIFIED`**.

3. **`AIPKit / AI Power` روی `vazeh.com`:**
   - در سرور ترکیه (`/opt/projects/turkey-automation/` و `/opt/projects/hamzad-core/`) هیچ فایل یا کرونی با این نام یافت نشد.
   - بررسی مستقیم لیست افزونه‌های فعال داخل پیشخوان وردپرس `vazeh.com` انجام نشده -> **`NOT_VERIFIED`**.

4. **`hamzad-flow` (n8n روی `127.0.0.1:5678`):**
   - کانتینر `hamzad-flow` در حال اجراست (`Up 7 days (healthy)`)، اما ورک‌فلوهای فعال داخل دیتابیس n8n در این ممیزی read-only بازرسی نشده‌اند -> **`NOT_VERIFIED`**.

5. **خروجی stdout کانتینر `hamzad-gateway` در پنجره `16:00 UTC`:**
   - `docker logs --since 2026-12-12T15:59:00Z --until 2026-12-12T16:02:00Z hamzad-gateway` خط لاگی نشان نداد (`NOT_VERIFIED` از سمت لاگ گیت‌وی)، هرچند موفقیت تولید متن از نتیجه `PUBLISHED TRIBOON #217699` در `/var/log/fa_vazeh_cron.log` اثبات می‌شود.

6. **`rasadvarzeshi.com` — Request ID و URL دقیق در لاگ:**
   - در `/var/log/rasad_sports_cron.log` مقدار `pub_url` پس از `->` خالی چاپ شده و `request_id` ثبت نمی‌شود -> **`NOT_VERIFIED`** در فایل لاگ.

7. **تأیید زنده URLهای منتشرشده روی وب عمومی (HTTP GET روی دامنه‌ها):**
   - در این بررسی فقط لاگ‌های انتشار سرور ترکیه و دیتابیس‌های محلی ممیزی شده‌اند و درخواست HTTP مستقیم به صفحات منتشرشده روی دامنه‌های مقصد ارسال نشده است -> وضعیت فعلی رندر زنده هر URL خاص **`NOT_VERIFIED`** است.
