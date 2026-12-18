# تقرير بناء ani-api — 2026-12-18

## إيه اللي اتبنى
- مشروع WSGI بسيط (`main.py` فيه `app`) جاهز لـ Vercel Python runtime، من غير فريم وورك تقيل.
- مصدر Anime3rb منقول من ani-cli-arabic (GPL-3.0، مع `LICENSE` وذكر المصدر في README):
  `app/anime3rb_engine.py` + `app/models.py` + `app/search.py` + خرائط الأنواع/الاستوديوهات في `app/config.py`.
- بنية provider قابلة للتوسع (`app/providers/` + registry) لإضافة باقي المصادر بعدين.
- Endpoints: `/api/health`، `/api/search`، `/api/details`، `/api/episodes`، `/api/streams`، `/api/latest`
  — JSON موحد `{ok, data, error}`، أخطاء سريعة واضحة، وCache-Control مناسب لكل endpoint.
- قرار النقل: `curl_cffi` هي الأساس (محاكاة TLS زي المشروع الأصلي، وليها wheels Linux جاهزة
  فبتتثبت على Vercel من `requirements.txt`). لو فشل استيرادها في بيئة النشر،
  `app/transport.py` بيرجع تلقائيًا لـ `requests` بدل ما الخدمة تقع.

## نتائج الاختبار المحلي الحقيقية (2026-12-18، من شبكة الجهاز ده)
- `GET /api/health` → 200، transport=curl_cffi ✅
- `GET /` → 200، قائمة endpoints والمصادر ✅
- أخطاء الإدخال (q ناقص، provider غلط، endpoint غلط) → 400/404 سريعة وواضحة ✅
- `GET /api/search?q=naruto` → 502 `provider error: ConnectionError` في ~0.8 ثانية ❌
- `GET /api/details?id=death-note` → 502 `provider unreachable or empty response` ❌
- `GET /api/episodes?id=death-note` → 502 ❌
- `GET /api/streams?id=death-note&episode=1` → 502 `no streams resolved` ❌
- `GET /api/latest` → 502 ❌

### سبب الفشل (موثق)
موقع anime3rb.com بيقفل الاتصال من شبكة الجهاز ده مباشرة:
- `curl` العادي: رد فاضي (exit 52).
- `requests`: ‏ChunkedEncodingError / connection broken.
- `curl_cffi` بمحاكاة Chrome: ‏`curl: (56) Connection closed abruptly`.
يعني الحجب من طرف الموقع/الشبكة هنا، مش من الكود. الـ API نفسه بيرد بسرعة وبخطأ واضح
بدل التعليق، وده السلوك المطلوب. الحكم النهائي على المصدر هيبان بعد النشر على Vercel
(شبكة مختلفة) — لو اتحجب هناك كمان، الخطوة الجاية إضافة مصدر تاني من نفس المشروع
(animeify مثلًا، واتأكدنا إن نطاقه بيرد 403 من هنا بدل قطع الاتصال، فهو قابل للوصول شبكيًا).

## المتبقي للنشر
1. ربط الريبو بمشروع جديد في Vercel من الداشبورد (Import Git Repository → ani-api → Deploy)،
   من غير أي إعدادات بناء. بعدها كل push على `main` يتنشر تلقائيًا.
2. اختبار الـ endpoints على رابط Vercel الحي، خصوصًا search/streams.
3. لو Anime3rb اشتغل من Vercel: نربطه في تطبيق ARIA كمصدر جديد. لو اتحجب: نضيف animeify.
