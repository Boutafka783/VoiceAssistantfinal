# TASK-013 — Zevorix Agent Browser

التاريخ: 2027-01-02 · الحالة: منشورة ومفعلة على `voiceassistantfinal.enzonic.dev` ومختبرة حياً. لا يلزم APK.

## ما يعمل
- فتح الصفحات واستخراج النص والعناوين والجداول والأسعار والمواصفات والروابط (مع JSON-LD).
- متابعة الروابط ذات الصلة (حتى 6 صفحات وعمق 2)، وإرجاع المصادر (الرابط، العنوان، الوقت، بصمة SHA-256).
- JavaScript عبر Chromium (اختياري) عندما تبدو الصفحة فارغة.
- مشاركة النتائج 24 ساعة بين ورشات الجهاز نفسه فقط.

## الوكلاء المربوطون
| الوكيل | متى يستعمل المتصفح |
|---|---|
| الوكيل العام `/api/agent/step` (ليس وضع التحكم بالهاتف) | أداة `browse_web` تُنفَّذ على الخادم |
| الإلكترونيات `/api/ai/circuit`، والورشات الست `/api/ai/lab` | رابط في الطلب، أو `webUrls`، أو `webResearch:true`؛ وفي أوضاع ask/explain/chat تُستعمل نتائج سابقة ذات صلة |
| البرمجة `/api/esp32/ai` (وضع generate) | رابط في الطلب، أو `webUrls`/`webResearch` |

وكيل الاستوديو `/api/studio/agent` لم يُربط.

## الحماية
- http/https على 80 و443 فقط، بلا بيانات دخول في الرابط.
- رفض العناوين الخاصة والمحلية وعناوين الميتاداتا (IPv4/IPv6). يُفحص DNS داخل الاتصال نفسه، وتُفحص كل تحويلة.
- المهلة 12ث للصفحة و15ث للعرض و25ث للبحث من الوكلاء؛ الحجم 2MB بعد فك الضغط؛ 5 تحويلات؛ 4 مهام متزامنة.
- Chromium لا يتصل بالشبكة مباشرة: كل طلب يمر بالحارس، GET فقط، بلا WebSocket.
- محتوى الصفحات يُمرَّر كبيانات غير موثوقة، والنص المخفي الشائع يُحذف. هذا يقلل حقن التعليمات ولا يمنعه تماماً.

## الملفات
- جديدة: `zv_browser.js`, `zv_browser_guard.js`, `zv_browser_extract.js`, `zv_browser_js.js`, `zv_browser_service.js`, `zv_browser.test.js`, `zv_browser_routes.test.js`, `Dockerfile.browser`, `TASK-013.md`.
- معدلة: `index.js`, `Dockerfile`, `package.json`, `verify.sh`, `PROJECT_STATUS.md`.
- لم تُمس: ملفات Repo Agent، مفاتيح التوقيع، كود الفوترة والميزانية، كود Android.

## الاختبارات
- الجديدة: 19/19 (منها Chromium الحقيقي، وكود المسارات الفعلي مع محاكاة النموذج وقاعدة البيانات).
- القديمة: 80/80 قبل التعديل وبعده. `assemble_test.py`: ‏7/7.
- لم يُختبر محلياً قبل النشر: الإنترنت الحقيقي وFirestore (انظر الاختبار الحي).

## الاختبار الحي (2027-01-02، GitHub Actions، تشغيل #2)
`ubuntu-24.04` لأن تثبيت Playwright 1.55.0 فشل على `ubuntu-latest`.

**المواقع (من runner الخاص بـ GitHub، وضع auto)**
| الموقع | النتيجة |
|---|---|
| example.com | نجح (chromium، 916 حرفاً) |
| ar.wikipedia.org/wiki/ESP32 | HTTP_404 في كل الأوضاع؛ استُبدل بالرابط الإنجليزي (لم يُعد تشغيله) |
| docs.espressif.com (get-started) | نجح (http، 4990) |
| arduino.cc/en/hardware | نجح (http، 9478) |
| quotes.toscrape.com/js | نجح (chromium، 1444)؛ static وحده 23 حرفاً |
| books.toscrape.com | نجح (http، 1073، 20 سعراً) |

**الخادم العام**
- `/health` ‏200 (12.9ث).
- الإلكترونيات والورشات الست: 200 مع 4 مصادر لكل منها (1.4–3.3ث).
- الوكيل العام: 200، أعاد السعر £51.77 مع المصدر.
- المخزن المشترك: 8 سجلات (الوكلاء الثمانية أعلاه). `expireAt` رجع بصيغة Timestamp (`_seconds`)، أي أن الحفظ في Firestore.
- معرف الاختبار: `zvlivetestmydtlvb0`.
- النتيجة: فحص فاشل واحد فقط (رابط ويكيبيديا).

**لم يُتحقق منه بعد**
- وكيل البرمجة `/api/esp32/ai` على الخادم (لا يشمله الاختبار الحي).
- نتيجة خطوة `Dockerfile.browser` (`docker.log`, `docker.json`).
- سياسة TTL على `expireAt`.
- سجل Enzonic، والهاتف.

## خدمة Chromium المستقلة
لا حاجة إليها حالياً: من المواقع المختبرة، صفحة JavaScript التجريبية وحدها لم تكفها القراءة الثابتة (وexample.com كفاه الثابت). تُنشر لاحقاً إذا ظهرت مواقع مطلوبة تعود فارغة.

## التفعيل (الحد الأدنى)
`ZV_BROWSER_ENABLED=1` في بيئة الخادم.

| المتغير | الغرض |
|---|---|
| `ZV_BROWSER_ENABLED` | `1` للتشغيل |
| `ZV_BROWSER_JS` | `1` لتشغيل Chromium |
| `ZV_BROWSER_CHROMIUM_PATH` | مسار Chromium (اختياري) |
| `ZV_BROWSER_NO_SANDBOX` | `1` فقط داخل حاوية معزولة لا تسمح بالـ sandbox |
| `ZV_BROWSER_URL` | رابط الخدمة المستقلة (اختياري) |
| `ZV_BROWSER_TOKEN` | سر 32 حرفاً على الأقل، نفسه في الخادمين؛ لازم للـ HTTP API |
| `ZV_BROWSER_BLOCKED_HOSTS` | نطاقات إضافية ممنوعة |
| `ZV_BROWSER_AUTO_URLS` | `0` لإيقاف فتح الروابط المكتوبة في طلبات الورشات تلقائياً |
| `TAVILY_API_KEY` أو `BRAVE_SEARCH_API_KEY` | موجودان سابقاً؛ يحسنان البحث |

- خفيف (موصى به للبداية): داخل الخادم الحالي بلا JavaScript وبلا اعتماديات جديدة.
- مع JavaScript: انشر `Dockerfile.browser` كخدمة منفصلة مع `ZV_BROWSER_TOKEN`، ثم ضع `ZV_BROWSER_URL` و`ZV_BROWSER_TOKEN` و`ZV_BROWSER_ENABLED=1` في الخادم الرئيسي. Chromium يحتاج ذاكرة أكبر (قرابة 1GB تقديراً).
- API: ‏`POST /v1/open`, `/v1/research`, `/v1/results` (وعلى الخادم الرئيسي تحت `/api/browser`) مع `Authorization: Bearer`.
- Firestore: أضف سياسة TTL على الحقل `expireAt` في `zv_browser_research`.

## حدود وملاحظات
- لا تسجيل دخول ولا نماذج ولا نقر؛ المواقع التي تعتمد على POST أو تحجب الروبوتات قد لا تُقرأ. `robots.txt` غير مطبق.
- استخراج الأسعار والمواصفات تقريبي؛ يجب مراجعة المصدر.
- الفوترة لم تتغير، لكن نص الصفحة يزيد رموز طلب المشترك، و`browse_web` يستدعي النموذج مرتين مثل `search_info`.
- خارج المهمة: الحارس القديم `isSafeRemoteUrl` (يستعمله `/api/ai/browse` وغيره) أضعف: يفحص DNS منفصلاً عن الاتصال. يُقترح توحيده لاحقاً.
