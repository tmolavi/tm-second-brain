# گزارش آخرین اجراهای موفق و ناموفق (`RECENT_RUNS.md`)

> تمام داده‌ها مستقیماً از لاگ‌های سرور ترکیه (`178.208.187.187`) در تاریخ `2026-12-12` استخراج شده‌اند.

## 1. `vazeh.com`
- **اسکریپت:** `/opt/projects/turkey-automation/vazeh/fa_vazeh_daily_cron.py`
- **لاگ:** `/var/log/fa_vazeh_cron.log`
- **آخرین اجرای موفق:**
  - **زمان:** `2026-12-12 16:00:27,494`
  - **Run/KW ID:** `kw_id=34418`
  - **نتیجه:** `PUBLISHED TRIBOON #217699 [02_tech_software_mobile]`
  - **پست/URL تولیدشده:** `https://vazeh.com/%d9%87%d9%88%d8%b4-%d9%85%d8%b5%d9%86%d9%88%d8%b9%db%8c-chefgpt-%d8%af%d8%b3%d8%aa%db%8c%d8%a7%d8%b1-%d9%87%d9%88%d8%b4%d9%85%d9%86%d8%af-%d8%a2%d8%b4%d9%be%d8%b2%db%8c-%d8%b4%d9%85%d8%a7/` (ID `217699`)
  - **Hermes یا Fallback:** تولید متن از `hamzad-gateway` (`127.0.0.1:8080`) + تصویر از `image_forge.py` (نه `hermes` CLI مستقیم).
- **آخرین خطا/هشدار:**
  - **زمان:** `2026-12-11 22:01:01,645`
  - **خطا:** `[WARNING] fa_vazeh: Image upload err: The read operation timed out` (`TimeoutError: The read operation timed out`).

## 2. `rasadvarzeshi.com`
- **اسکریپت:** `/opt/projects/turkey-automation/rasadvarzeshi/victory_sports_cron.py`
- **لاگ:** `/var/log/rasad_sports_cron.log`
- **آخرین اجرای موفق:**
  - **زمان:** `2026-12-12 16:08:12,620`
  - **Run/Request ID:** در لاگ ثبت نشده (`NOT_VERIFIED`)
  - **نتیجه:** `PUBLISHED via Iran proxy: وریا غفوری: هویت من از استقلال است؛ ارتباط با هواداران فراتر از زمان ->` (URL در لاگ خالی چاپ شده)
  - **Hermes یا Fallback:** تولید متن از `hamzad-gateway` (`127.0.0.1:8080`) + تصویر از `image_forge.py`.
- **آخرین خطا/هشدار:**
  - **زمان:** بین `2026-12-12 09:40:15` و `2026-12-12 12:56:11` (خطای traceback بدون timestamp مستقیم روی خط `HTTPError`)
  - **خطا:** `urllib.error.HTTPError: HTTP Error 500: Internal Server Error`.

## 3. `tahavoleghtesadi.com`
- **اسکریپت:** `/opt/projects/turkey-automation/tahavoleghtesadi/economic_tribun_cron.py`
- **لاگ:** `/var/log/tahavol_econ.log`
- **آخرین اجرای موفق:**
  - **زمان:** `2026-12-12 15:10:12,020`
  - **Run/KW ID:** `kw_id=726`
  - **نتیجه:** `PUBLISHED ECON kw_id=726 'راهنمای جامع مشاهده پرداخت یارانه: روش‌های سریع و دقیق'`
  - **پست/URL تولیدشده:** `https://tahavoleghtesadi.com/tax-finance/%D8%B1%D8%A7%D9%87%D9%86%D9%85%D8%A7%DB%8C-%D8%AC%D8%A7%D9%85%D8%B9-%D9%85%D8%B4%D8%A7%D9%87%D8%AF%D9%87-%D9%BE%D8%B1%D8%AF%D8%A7%D8%AE%D8%AA-%DB%8C%D8%A7%D8%B1%D8%A7%D9%86%D9%87-%D8%B1%D9%88%D8%B4-%D9%87%D8%A7%DB%8C-%D8%B3%D8%B1%DB%8C%D8%B9-%D9%88-%D8%AF%D9%82%DB%8C%D9%82`
  - **Hermes یا Fallback:** تولید متن از `hamzad-gateway` (`127.0.0.1:8080`) + تصویر از `image_forge.py`.
- **آخرین خطا/هشدار:**
  - **زمان:** پیش از `2026-12-12 00:10:12` (traceback بدون timestamp مستقیم روی خط `HTTPError`)
  - **خطا:** `urllib.error.HTTPError: HTTP Error 429: Too Many Requests` (سقف روزانه سایت).

## 4. `tahavoleghtesadi.com/insurance`
- **اسکریپت:** `/opt/projects/turkey-automation/tahavoleghtesadi/insurance_agent/insurance_reporter.py`
- **لاگ:** `/var/log/tahavol_insurance.log`
- **آخرین اجرای موفق:**
  - **زمان:** `2026-12-12 14:28` (بر اساس `mtime` فایل لاگ؛ این اسکریپت روی خطوط خود timestamp چاپ نمی‌کند)
  - **Run/Request ID:** در لاگ ثبت نشده (`NOT_VERIFIED`)
  - **نتیجه:** `Done. total_published=3`
  - **پست/URL تولیدشده:**
    - `https://tahavoleghtesadi.com/insurance/%D8%B1%D8%A7%D9%87%D9%86%D9%85%D8%A7%DB%8C-%D8%AC%D8%A7%D9%85%D8%B9-%D8%A7%D8%B3%D8%AA%D8%B9%D9%84%D8%A7%D9%85-%D9%85%D8%B1%D8%A7%DA%A9%D8%B2-%D8%B7%D8%B1%D9%81-%D9%82%D8%B1%D8%A7%D8%B1%D8%AF%D8%A7%D8%AF-%D8%B3%D9%88%D9%86%D9%88%DA%AF%D8%B1%D8%A7%D9%81%DB%8C-%D8%A8%DB%8C%D9%85%D9%87-%D8%A2%D8%B3%DB%8C%D8%A7`
    - `https://tahavoleghtesadi.com/insurance/%D8%B1%D8%A7%D9%87%D9%86%D9%85%D8%A7%DB%8C-%D8%AC%D8%A7%D9%85%D8%B9-%DB%8C%D8%A7%D9%81%D8%AA%D9%86-%DA%86%D8%B4%D9%85-%D9%BE%D8%B2%D8%B4%DA%A9%D8%A7%D9%86-%D8%B7%D8%B1%D9%81-%D9%82%D8%B1%D8%A7%D8%B1%D8%AF%D8%A7%D8%AF-%D8%A8%DB%8C%D9%85%D9%87-%D8%AF%D8%A7%D9%86%D8%A7-%D8%AF%D8%B1-%D8%AA%D9%87%D8%B1%D8%A7%D9%86`
    - `https://tahavoleghtesadi.com/insurance/%D8%B1%D8%A7%D9%87%D9%86%D9%85%D8%A7%DB%8C-%DA%A9%D8%A7%D9%85%D9%84-%D8%A7%D8%B3%D8%AA%D9%81%D8%A7%D8%AF%D9%87-%D8%A7%D8%B2-%D8%AE%D8%AF%D9%85%D8%A7%D8%AA-%D8%AF%D9%86%D8%AF%D8%A7%D9%86%D9%BE%D8%B2%D8%B4%DA%A9%DB%8C-%D8%B7%D8%B1%D9%81-%D9%82%D8%B1%D8%A7%D8%B1%D8%AF%D8%A7%D8%AF-%D8%A8%DB%8C%D9%85%D9%87-%D9%BE%D8%A7%D8%B1%D8%B3%DB%8C%D8%A7%D9%86-%D8%AF%D8%B1-%D8%A7%D8%B5%D9%81%D9%87%D8%A7%D9%86`
  - **Hermes یا Fallback:** تولید متن از `hamzad-gateway` (`127.0.0.1:8080`) + تصویر از `image_forge.py`.
- **آخرین خطا/هشدار:**
  - در بخش مانیتورینگ همان اجرا (`2026-12-12 14:28`):
    - `[monitor] بیمه ما fetch err: <urlopen error timed out>`
    - `[monitor] بیمه آرمان fetch err: 'ascii' codec can't encode characters in position 20-24: ordinal not in range(128)`
    - `[monitor] بیمه زندگی خاورمیانه fetch err: HTTP Error 403: Forbidden`

## 5. `negaheiraniannews.ir`
- **اسکریپت لاین ۱ (قطره):** `/opt/projects/turkey-automation/negah/negah_ghatreh_cron.py` (`negah_common.py`)
  - **لاگ:** `/var/log/negah_ghatreh_cron.log`
  - **آخرین اجرای موفق:** `2026-12-12 14:00:02` (زمان شروع اجرا) -> `Result: success تغییرات-بیمه-تکمیلی-بازنشستگان-تأمین-اجتماعی-4017` (و پس از آن `مدافع-تیم-و-بودجه-باشگاه-1216`)
  - **آخرین خطا:** `2026-12-12 10:00:01` -> `Publish error: HTTP Error 409: Conflict` (پیش‌تر `HTTP Error 429: Too Many Requests`).
  - **Hermes یا Fallback:** **خیر**؛ از Cloudflare Workers AI (`api.cloudflare.com`) استفاده می‌کند.
- **اسکریپت لاین ۲ (ترندز):** `/opt/projects/turkey-automation/negah/negah_trends_cron.py` (`negah_common.py`)
  - **لاگ:** `/var/log/negah_trends_cron.log`
  - **آخرین اجرای موفق:** `2026-12-12 15:15:02` -> `Result: success ریپل-۵۸-درصد-ریخت-آیا-رالی-بابانوئل-می‌تواند-XRP-را-نجات-دهد-8518` (و مورد بعدی `ترمیم-حقوق-کارمندان-دولت-بودجه-۱۴۰۶-2118`)
  - **آخرین خطا:** `2026-12-12 07:15:02` -> `Publish error: HTTP Error 409: Conflict`.
  - **Hermes یا Fallback:** **خیر**؛ از Cloudflare Workers AI (`api.cloudflare.com`) + `edge-tts` استفاده می‌کند.

## 6. `futureinnovatetech.com`
- **اسکریپت:** `/opt/projects/turkey-automation/futureinnovatetech/tech_newsroom_cron.py`
- **لاگ:** `/var/log/futuretech_cron.log`
- **آخرین اجرای موفق:**
  - **زمان:** `2026-12-12 12:15:10,954`
  - **Run/KW ID:** `kw_id=2476`
  - **نتیجه:** `PUBLISHED [instagram/david-kowalski] kw_id=2476 'How Much Does Instagram Pay for 1K Followers: Real Earnings Data'`
  - **پست/URL تولیدشده:** `https://futureinnovatetech.com/data-benchmarks/How-Much-Does-Instagram-Pay-for-1K-Followers-Real-Earnings-Data`
  - **Hermes یا Fallback:** تولید متن از `hamzad-gateway` (`127.0.0.1:8080`) + تصویر از `image_forge.py`.
- **آخرین خطا/هشدار:**
  - **زمان:** `2026-12-12 16:15:07,793`
  - **خطا:** `[WARNING] futuretech: Image upload failed for kw_id=9355` (سپس اجرا بدون انتشار متوقف شده است).

## 7. `ربات خبرلر`
- **اسکریپت:** `/opt/projects/turkey-automation/khabarlar/bot.py` (`systemd`: `khabarlarbot.service`)
- **لاگ:** `journalctl -u khabarlarbot.service`
- **آخرین اجرای موفق (چرخه بررسی):**
  - **زمان:** `2026-12-12 16:11:16,666`
  - **نتیجه:** `Publish cycle complete: 0 sent`
  - **Hermes یا Fallback:** از `hamzad-gateway` (`127.0.0.1:8080`) استفاده می‌کند و در نبود کلید یا خطا، fallback داخلی متن ساده دارد (`bot.py:167-168, 209`).
- **آخرین خطا/هشدار:**
  - **زمان:** `2026-12-12 16:04:17,554`
  - **خطا:** `[WARNING] khabarlar: getUpdates error: <urlopen error [Errno 101] Network is unreachable>`.

## 8. `en.vazeh.com` و `carenpanel.net`
- هیچ اجرا، کرون یا لاگ فعالی روی سرور ترکیه یافت نشد -> **`NOT_VERIFIED`**.
