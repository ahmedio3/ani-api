# ani-api

API خفيف بـ JSON بيغلّف مصادر الأنمي من مشروع [ani-cli-arabic](https://github.com/np4abdou1/ani-cli-arabic)
عشان تطبيق **ARIA** (أندرويد) يستهلكه مباشرة بدل ما يسكرب المواقع بنفسه.
الـ API بيطلع روابط CDN مباشرة بس، والفيديو نفسه مش بيعدي عليه.

## المصدر والرخصة

الكود الأساسي للمصادر مأخوذ من مشروع **ani-cli-arabic** لأصحابه
(np4abdou1 والمساهمين)، والمرخص تحت **GPL-3.0**. المشروع ده بيحتفظ بنفس
الرخصة (شوف ملف `LICENSE`)، وأي نسخة معدلة منه لازم تفضل مفتوحة المصدر
بنفس الرخصة.

## الـ Endpoints

كل الردود JSON بشكل موحد: `{"ok": true, "data": ..., "error": null}`

| Endpoint | الوصف |
|---|---|
| `GET /api/health` | حالة الخدمة والمصادر المتاحة |
| `GET /api/search?q=naruto&provider=anime3rb` | بحث بالاسم (عربي أو إنجليزي) |
| `GET /api/details?id=death-note&provider=anime3rb` | تفاصيل أنمي |
| `GET /api/episodes?id=death-note&provider=anime3rb` | قائمة الحلقات |
| `GET /api/streams?id=death-note&episode=1&provider=anime3rb` | روابط التشغيل المباشرة بالجودات |
| `GET /api/latest?provider=anime3rb&limit=20` | أحدث الحلقات |

`provider` اختياري وافتراضيه `anime3rb`.

## المصادر وحالتها (مختبرة حيًا على Vercel، 2026-12-18)

| provider | اللغة | الحالة |
|---|---|---|
| `animeify` | ترجمة عربية | ✅ شغال (search/details/episodes/streams/latest) |
| `stardima` | دبلجة عربية | ✅ شغال (search/details/episodes/streams/latest) |
| `stardima_kids` | دبلجة عربية (كرتون) | ✅ شغال (search) |
| `hianime` | ترجمة إنجليزية | ✅ شغال (search/details/episodes/streams/latest) |
| `anime3rb` | ترجمة عربية | ❌ محجوب Cloudflare من IPs الداتا سنتر |
| `anime_slayer` | ترجمة عربية | ❌ HTTP 403 من Vercel |

`/api/health` بيعرض نفس الحالة. على Wispbyte المصادر الجديدة توصل مع أول
restart (Auto Update من GitHub).

## التشغيل محليًا

```bash
pip install -r requirements.txt
python main.py          # http://127.0.0.1:8000
```

## النشر على Vercel

المشروع WSGI بسيط (`app` في `main.py`)، وVercel Python runtime بيكتشفه
تلقائيًا من `requirements.txt`:

1. اربط الريبو دي بمشروع جديد في Vercel (Import Git Repository).
2. Framework Preset: Other — من غير أي إعدادات بناء.
3. Deploy. أي push بعد كده على `main` هيتنشر تلقائيًا.

ملحوظة نقل: بنستخدم `curl_cffi` (محاكاة TLS للمتصفح زي المشروع الأصلي)،
وهي ليها wheels جاهزة لـ Linux فبتتثبت على Vercel عادي. لو فشل استيرادها
لأي سبب، الكود بيرجع تلقائيًا لـ `requests` بدل ما يقع.

## النشر على Wispbyte (سيرفر دائم)

نفس الـ WSGI app بيشتغل كسيرفر دائم من `server.py` (مكتبة قياسية بس،
خفيف على 512MB RAM). البورت بييجي من متغير البيئة `PORT` أو
`SERVER_PORT` (اللي لوحات Pterodactyl زي Wispbyte بتحقنه)، والافتراضي
8000، والربط على `0.0.0.0`.

التشغيل مربوط بـ GitHub عن طريق `start.sh`: كل restart بيجيب أحدث
نسخة من فرع `main` في الريبو دي (`git pull`، أو clone أول مرة)،
وبيثبت الاعتماديات من `requirements.txt`، وبعدين يشغّل `server.py`.
يعني أي push على `main` يوصل للسيرفر بمجرد restart، من غير رفع
ملفات يدويًا.

1. في Wispbyte (wispbyte.com/client): Create Server ← Free Plan ←
   Runtime: **Python** (أحدث نسخة متاحة).
2. ارفع ملف `start.sh` بس في مجلد السيرفر (مرة واحدة في الأول، وهو
   هيجيب باقي المشروع من GitHub بنفسه).
3. في **Startup**:
   - Startup command: `sh start.sh`
   - Packages: مش محتاج تضيف حاجة، السكربت بيثبت من
     `requirements.txt` بنفسه.
4. Start، وبعدين جرّب من المتصفح:
   `http://<عنوان السيرفر>:<البورت المخصص>/api/health`
   البورت المخصص بيظهر في اللوحة جنب عنوان السيرفر، وهو نفسه اللي
   بيتحقن في `SERVER_PORT` فمش محتاج تظبطه بنفسك.
5. ملحوظة: الخطة المجانية بتفضل شغالة 24/7 بشرط تسجيل الدخول في
   اللوحة مرة على الأقل كل أسبوعين.
