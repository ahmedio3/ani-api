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

## تشخيص مشكلة Anime3rb على Vercel — 2026-12-18 (بعد النشر)
الرابط الحي: https://ani-api-beige.vercel.app — health شغال، search بيرجع
502 `Cloudflare challenge`.

### إيه اللي بيحصل فعلًا (موثق بـ /api/diag على الرابط الحي)
- طلب الصفحة الرئيسية من Vercel بيرجع **403** مع هيدر `cf-mitigated: challenge`
  وصفحة «Just a moment...» — ده **Managed Challenge** من Cloudflare
  (تحدي JavaScript للمتصفح)، مش Turnstile ولا كابتشا صريحة.
- اتجربت كل بروفايلات المحاكاة من Vercel نفسها (`/api/diag?imp=`):
  chrome120 / chrome124 / chrome131 / chrome136 / chrome (الأحدث) / safari /
  firefox — **كلها نفس الـ 403 challenge**. يعني المشكلة مش بصمة TLS ولا نسخة متصفح.
- محليًا من شبكة الجهاز ده: نفس التحدي أحيانًا وقطع اتصال أحيانًا.
- الموقع نفسه شغال عادي لمتصفح حقيقي (اتفتح واتقرأ محتواه)، فالموقع مش واقع.
- الاستنتاج: Cloudflare بيصنّف IPs الداتا سنتر (Vercel/AWS) كمصدر بوتات
  وبيفرض عليها التحدي، بينما IPs المستخدمين السكنية بتعدي. المشروع الأصلي
  ani-cli-arabic بيشتغل من جهاز المستخدم نفسه (IP سكني) فمش بيقابل المشكلة دي.

### إصلاحات اتعملت واتدفعت (v0.1.1)
- impersonate بقى `chrome` (الأحدث) بدل chrome120، وقابل للتغيير بـ `ANI_IMPERSONATE`.
- شيلنا هيدرز User-Agent/Sec-CH-UA القديمة اللي كانت بتتعارض مع بصمة TLS.
- `curl_cffi>=0.13`.
- endpoint تشخيصي `/api/diag` (و`?imp=` لتجربة بروفايلات).
- النتيجة بعد النشر: لسه نفس التحدي — الإصلاحات دي صحيحة لكنها مش كفاية
  لأن الحجب على مستوى الـ IP.

### هل تغيير الاستضافة يحلها؟
- أي استضافة سحابية بـ IPs داتا سنتر معروفة (Vercel، AWS، GCP، Azure،
  Render، Railway...) غالبًا هتاخد نفس التحدي — دي سياسة Cloudflare العامة
  ضد نطاقات الداتا سنتر، مش عيب خاص بـ Vercel.
- Cloudflare Workers/Pages: الطلبات طالعة من شبكة Cloudflare نفسها، ومواقع
  كتير ورا Cloudflare بتمنع الـ Workers من الوصول ليها أو بتحديها برضه؛
  مش حل مضمون، ومحتاج تجربة فعلية قبل الاعتماد عليه.
- اللي بيشتغل فعلًا مع النوع ده من الحماية: IP سكني (جهاز المستخدم) أو
  متصفح حقيقي بيحل التحدي — وده بره نطاق API سيرفرلس مجاني من غير
  خدمات مدفوعة (ممنوعة هنا بقرار أحمد).

### الخطوة العملية الجاية
1. إضافة مصادر تانية من ani-cli-arabic (animeify أولًا — نطاقه قابل للوصول)
   وتجربتها على الرابط الحي؛ اللي يعدي من Vercel يبقى مصدر فعلي.
2. Anime3rb يفضل موجود في الكود (لو الحماية خفّت أو اتنقلنا لاستضافة
   تعدي، هيشتغل فورًا) وخطأه واضح وسريع لحد ما ده يحصل.
3. بديل معماري لو احتجنا Anime3rb بالذات: التطبيق نفسه (على موبايل أحمد،
   IP سكني) يجيب الصفحات ويبعتها للـ API يحلّلها — حل أخير لو المصادر
   التانية مكفّتش.

## إضافة باقي المصادر واختبارها حيًا — 2026-12-18
اتنقلت كل مصادر ani-cli-arabic الباقية (GPL-3.0) واحد واحد، وكل مصدر اتدفع
واتختبر على Vercel الحي https://ani-api-beige.vercel.app بعد النشر التلقائي.
Wispbyte (http://78.154.103.33:14192) مربوط بـ GitHub Auto Update لكنه لسه
على النسخة القديمة (anime3rb بس في health) لحد أول restart يشد الجديد.

| المصدر | Vercel | Wispbyte | الدليل |
|---|---|---|---|
| anime3rb (ar-sub) | ❌ محجوب | ❌ محجوب | 403 Cloudflare challenge «Just a moment...» من الاستضافتين |
| animeify (ar-sub) | ✅ شغال | ⏳ بعد restart | search naruto = 17 نتيجة أولها xNaruto/Naruto 220 حلقة؛ details/episodes/streams (Mediafire 720p mp4)/latest كلها 200 |
| hianime (en-sub) | ✅ شغال | ⏳ بعد restart | search naruto أولها naruto-1335؛ episodes 220؛ streams m3u8 مع Referer؛ latest 200. details اتصلح (كان stub) |
| anime_slayer (ar-sub) | ❌ محجوب | ⏳ بعد restart | search/latest = 502 provider error: HTTP 403 من Vercel (ونفسه محليًا) |
| stardima (ar-dub) | ✅ شغال | ⏳ بعد restart | search naruto أولها id=1068 ناروتو مدبلج؛ details/episodes (عناوين عربية)/streams (720p mkv + 360p m3u8)/latest كلها 200 |
| stardima_kids (ar-dub) | ✅ شغال | ⏳ بعد restart | search spongebob = سبونج بوب id=229 |

ملحوظات: /api/health بيعرض كل المصادر وحالتها المعروفة. كتالوج Stardima
(516KB) مضمّن في Vercel بـ includeFiles واشتغل (content_type=anime).
Animeify أحيانًا timeout في البحث (10s) وبينجح في إعادة المحاولة.
