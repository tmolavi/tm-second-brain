# خلاصه عملیاتی پایپ‌لاین‌های تولید و انتشار محتوا (2026-12-12)

> **دامنه بررسی:** بررسی صرفاً read-only روی سرور ترکیه (`hamzad-server` / `178.208.187.187`)، فایل‌های `/opt/projects/turkey-automation/`، کرون‌ها، سرویس‌های systemd، کانتینرها و دایرکتوری محلی `/home/taqi/hamzad/inten/newsroom/`. هیچ تغییری اعمال نشده است.

## ۱. تصویر کلی معماری واقعی

موتور فعال انتشار محتوا روی **سرور ترکیه (`178.208.187.187`)** در مسیر **`/opt/projects/turkey-automation/`** مستقر است و از طریق `crontab` کاربر `root` و یک سرویس `systemd` (`khabarlarbot.service`) اجرا می‌شود.

- **منبع محتوا:**
  - بانک کلیدواژه فارسی تریبون: `/opt/projects/turkey-automation/memories/triboon_longtail_bank.sqlite3` (`154,215` کلمه `unused`، `268` کلمه `used`) برای `vazeh.com` و `tahavoleghtesadi.com`.
  - بانک کلیدواژه انگلیسی: `/opt/projects/turkey-automation/futureinnovatetech/futureinnovatetech_keywords.sqlite3` (`10,526` `unused`، `7` `published`، `4` `used`، `1` `merged`) برای `futureinnovatetech.com`.
  - فیدها و وب‌سرویس‌های زنده: `varzesh3.ir` برای `rasadvarzeshi.com`؛ `ghatreh.com` و `trends.google.com` برای `negaheiraniannews.ir`؛ سایت‌های شرکت‌های بیمه + تریبون برای `tahavoleghtesadi.com/insurance`.
- **جایگاه Hermes و Gateway:**
  - اسکریپت‌های `vazeh`, `rasadvarzeshi`, `tahavol_econ`, `tahavol_insurance`, `futureinnovatetech` و `khabarlar` برای تولید متن به کانتینر **`hamzad-gateway` (`http://127.0.0.1:8080/v1/chat/completions`)** متصل‌اند (نه به `hermes` CLI/agent).
  - تولید تصویر در `vazeh`, `rasadvarzeshi`, `tahavol_econ`, `tahavol_insurance` و `futureinnovatetech` از اسکریپت `/opt/projects/hamzad-core/skills/hermes-image-forge/scripts/image_forge.py` استفاده می‌کند.
  - `negaheiraniannews.ir` به `hamzad-gateway` وصل نیست و از **Cloudflare Workers AI** (`api.cloudflare.com`) استفاده می‌کند.
  - خود کانتینر `hamzad-hermes-dashboard` در کرون خود فقط `karpathy_self_learn_tick.py` را اجرا می‌کند و کرون `/etc/cron.d/hermes-growth-autopilot` به علت `ModuleNotFoundError: No module named 'publish_all_clusters'` متوقف است.
- **Publisher نهایی:** خود اسکریپت‌های کرون با اعتبارنامه مستقیم به API/CMS مقصد (`WP REST API`, `Laravel Internal API`, `Newsroom API` از طریق Iran Proxy, `negaheiraniannews.ir/api/news/add`, و Telegram Bot API) ارسال و منتشر می‌کنند.

---

## ۲. وضعیت سایت‌ها و سرویس‌ها

| سایت / سرویس | وضعیت | اسکریپت اجرا | زمان‌بند (Scheduler) | Publisher نهایی |
|---|---|---|---|---|
| `vazeh.com` | ✅ **فعال** | `vazeh/fa_vazeh_daily_cron.py` | `root` crontab (`0 * * * *`) | `https://vazeh.com/wp-json/wp/v2/posts` |
| `rasadvarzeshi.com` | ✅ **فعال** | `rasadvarzeshi/victory_sports_cron.py` | `root` crontab (`*/8 * * * *`) | `https://rasadvarzeshi.com/api/newsroom/posts/create` (از طریق Iran Proxy) |
| `tahavoleghtesadi.com` | ✅ **فعال** | `tahavoleghtesadi/economic_tribun_cron.py` | `root` crontab (`10 */3 * * *`) | `https://tahavoleghtesadi.com/api/v1/internal/articles` |
| `tahavoleghtesadi.com/insurance` | ✅ **فعال** | `tahavoleghtesadi/insurance_agent/insurance_reporter.py` | `root` crontab (`25 */2 * * *`, `--max-posts 3`) | `https://tahavoleghtesadi.com/api/v1/internal/articles` |
| `negaheiraniannews.ir` | ✅ **فعال (۲ لاین)** | `negah/negah_ghatreh_cron.py` و `negah/negah_trends_cron.py` | `root` crontab (`0 */2 * * *` و `15 * * * *`) | `https://negaheiraniannews.ir/api/news/add` + FTP |
| `futureinnovatetech.com` | ✅ **فعال** | `futureinnovatetech/tech_newsroom_cron.py` | `root` crontab (`15 */4 * * *`) | `https://futureinnovatetech.com/api/v1/internal/articles` |
| `ربات خبرلر` | ✅ **فعال** | `khabarlar/bot.py` | `systemd` (`khabarlarbot.service`) | Telegram Bot API |
| `en.vazeh.com` | ⏸️ **غیرفعال / بدون کرون در ترکیه** | یافت نشد | یافت نشد | `NOT_VERIFIED` |
| `carenpanel.net` | ⏸️ **فقط `.env` موجود است** | فقط `carenpanel/.env` وجود دارد | کرون فعالی ندارد | `NOT_VERIFIED` |

---

## ۳. پاسخ صریح به ۶ پرسش کلیدی

1. **آیا `/opt/projects/turkey-automation` واقعاً مسیر فعال اجرای production است؟**
   **بله.** تمام کرون‌های فعال در `crontab` روت سرور ترکیه و سرویس `khabarlarbot.service` مستقیماً فایل‌های این مسیر را اجرا می‌کنند و لاگ‌های `/var/log/*` انتشار زنده امروز (`2026-12-12`) را ثبت کرده‌اند.
2. **آیا `/Users/taghimolavi/hamzad/inten/newsroom` در production استفاده می‌شود یا فقط کد آماده/نمونه است؟**
   **فقط کد آماده/آرشیوی است و در production استفاده نمی‌شود.** مسیر `/Users/taghimolavi/hamzad` یک symlink شکسته به `/home/taqi/Antigravity-Workspaces/hamzad` بود و در مسیر واقعی `/home/taqi/hamzad/inten/newsroom` فایل `newsroom_published.db` صفر بایت است و هیچ کرون یا پروسه‌ای در فنلاند یا ترکیه آن را اجرا نمی‌کند.
3. **آیا هر سایت cron اختصاصی خودش را دارد؟**
   **خیر برای همه.** شش پایپ‌لاین (`vazeh.com`, `rasadvarzeshi.com`, `tahavoleghtesadi.com`, `tahavoleghtesadi.com/insurance`, `futureinnovatetech.com`, `negaheiraniannews.ir` با دو کرون) کرون اختصاصی دارند. `ربات خبرلر` با `systemd` اجرا می‌شود. `en.vazeh.com` و `carenpanel.net` در سرور ترکیه کرون اختصاصی ندارند.
4. **آیا Hermes فقط متن تولید می‌کند یا اختیار publish هم دارد؟**
   در پایپ‌لاین‌های فعال production، **خودِ عامل Hermes عمل publish را انجام نمی‌دهد**؛ اسکریپت‌های کرون متن را از `hamzad-gateway` (`127.0.0.1:8080`) یا Cloudflare AI می‌گیرند و خود اسکریپت با توکن/پسورد مستقیم CMS منتشر می‌کند. کرون `hermes-growth-autopilot` نیز به دلیل `ModuleNotFoundError` متوقف است.
5. **آیا AIPKit/AI Power هنوز مسیر مستقل انتشار برای `vazeh.com` است؟**
   در سرور ترکیه هیچ فایل، کرون یا سرویسی مرتبط با `AIPKit` / `AI Power` یافت نشد. اما وضعیت افزونه‌های فعال داخل پیشخوان وردپرس `vazeh.com` مستقیماً بررسی نشده و **`NOT_VERIFIED`** است.
6. **آیا شورای پویا در مسیر انتشار دخیل است یا فقط ممیزی/گزارش تولید می‌کند؟**
   **فقط ممیزی/گزارش تولید می‌کند.** در کد `/opt/projects/turkey-automation/council/` هیچ فراخوانی به اندپوینت‌های انتشار (`wp-json`, `/api/v1/internal`, `/api/news/add`) وجود ندارد. (ضمناً در `/var/log/pooya_council.log` خطای `ModuleNotFoundError: No module named 'pooya_member_evolution'` ثبت شده است.)
