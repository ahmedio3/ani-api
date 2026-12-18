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

`provider` اختياري وافتراضيه `anime3rb` (المصدر الوحيد حاليًا، والبنية
جاهزة لإضافة anime_slayer وanimeify وhianime وstardima من المشروع الأصلي).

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
