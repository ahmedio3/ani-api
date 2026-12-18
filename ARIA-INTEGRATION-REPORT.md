# تقرير ربط مصادر ani-api بتطبيق ARIA

> **لمن هذا التقرير:** إنستنكت، ليبعته لأوبن كود (الوكيل) قبل بدء التنفيذ.
> **الحالة:** فحص وتخطيط فقط — لم يُعدَّل أي كود في ARIA أو ani-api.
> **التاريخ:** 2026-12-18. كل الحقائق أدناه موثقة بقراءة الكود أو بتجربة حية على الروابط المنشورة في نفس اليوم.

## 1. السياق باختصار

- **ani-api**: API JSON خفيف يغلّف مصادر مشروع ani-cli-arabic المفتوح المصدر (GPL-3.0)، ريبو `ahmedio3/ani-api`. الـ API يرجّع روابط CDN مباشرة فقط؛ الفيديو لا يمر عليه.
  - Vercel: `https://ani-api-beige.vercel.app` (push على main ينشر تلقائيًا)
  - Wispbyte: `http://78.154.103.33:14192` (مربوط بـ GitHub Auto Update، يشد الجديد مع كل restart؛ سيرفر دائم، يحتاج تسجيل دخول للوحة مرة كل أسبوعين وإلا يقف)
  - Endpoints: `/api/health`، `/api/search?q=&provider=`، `/api/details?id=&provider=`، `/api/episodes?id=&provider=`، `/api/streams?id=&episode=&provider=`، `/api/latest?provider=&limit=` — الرد موحّد `{ok, data, error}`.
- **المصادر المطلوبة لأحمد: ترجمة عربية فقط، لا يهتم بالمدبلج.**
  - `animeify` (ترجمة عربية): شغال على الاستضافتين.
  - `anime_slayer` (ترجمة عربية): شغال على Wispbyte فقط، محجوب 403 من Vercel.
  - `hianime` (ترجمة إنجليزية): احتياطي، شغال على الاستضافتين.
  - `anime3rb`: محجوب بتحدي Cloudflare من الاستضافتين — يُستبعد حاليًا.
  - `stardima`/`stardima_kids` (دبلجة): شغالة لكن خارج النطاق بطلب أحمد.
- **ARIA**: ريبو `ahmedio3/wacher`، آخر نسخة مفحوصة 1.2.79 (commit `22de1fb`)، Kotlin + Jetpack Compose + Media3/ExoPlayer 1.4.1 (exoplayer + dash + hls + ui). البيانات من TMDB. المصادر الحالية لم تعد MovieBox/Anime4up فقط: توجد طبقة Stremio addons (Tarboosh، Nuvio، AKO، Armation) في `data/remote/stremio/StremioSource.kt`، واختيار المصدر في `data/SourcePreference.kt` بقيم `auto/stremio/ako/nuvio/moviebox` وlabels ‏Auto/ST/AKO/NUV/MB. أي ربط جديد لازم يحترم البنية دي ولا يكسرها.

## 2. الروابط التي يرجعها كل مصدر (تجربة حية: Attack on Titan حلقة 1)

### Animeify — عبر Vercel
- `GET /api/streams?id=xAttackonTitan1&episode=1&provider=animeify` يرجع `data.streams.Qualities[]` بثلاثة عناصر:
  - `Mediafire > 1080p (FHD)`، `Mediafire > 720p (HD)`، `Mediafire > 480p (SD)` — كلها `ext: "mp4"` في حقل Qualities، وروابط `download239x.mediafire.com` مباشرة.
  - ملحوظة: روابط `CurrentEpisode` الخام فيها نسخة FHD بصيغة `.mkv` (`FRFhdQ`)، بينما Qualities تعرضها mp4. لازم التنفيذ يعتمد على `Qualities[].direct_url` فقط ويتعامل مع احتمال mkv فعلي.
- **Headers:** `headers: {}` — لا Referer ولا Cookies ولا User-Agent خاص.
- **Probe حي (Range bytes=0-1023):** 1080p و720p رجّعا **206** (يدعم Range/Seek)، و480p رجّع 403 في تلك المحاولة (رابط Mediafire قديم/منتهي على الأرجح). يعني روابط Mediafire ليست مضمونة الصلاحية دائمًا، ولازم fallback بين الجودات/السيرفرات وإعادة resolve عند الفشل، زي نمط AKO الحالي.
- **الترجمة:** عربية مضمّنة في الفيديو (hardsub) من طبيعة المصدر؛ الـ API لا يرجع ملف ترجمة منفصلًا. لا يوجد حقل subtitle في الرد.

### Anime Slayer — عبر Wispbyte فقط
- `GET /api/streams?id=2051&episode=1&provider=anime_slayer` يرجع:
  - `CDN > 1080p/720p/480p`: روابط mp4 مباشرة على `b3.ab-hunter.com:8443` بباراميترات `token` و`expires` (الصلاحية المقاسة: ~7200 ثانية = ساعتان من لحظة الإصدار).
  - سيرفرات بديلة: `Fembed > 720p` (رابط API على fembed.com، ليس ملفًا مباشرًا بالضرورة)، `Mixdrop`، `Uptostream` (روابط صفحات/مضيفات، ليست direct mp4 مضمونة).
- **Headers:** `headers: {}` في الرد.
- **تحذير حرج — Probe حي:** روابط CDN رجّعت **403** عند طلبها من شبكة جهاز الفحص، بكل التوليفات: بدون headers، بـ Referer ‏anslayer/a-reslayer، وبـ User-Agent متصفح. التفسير الأرجح: التوكن مربوط بـ IP الذي طلب الرابط (IP سيرفر Wispbyte)، أو بحماية إضافية عند الـ CDN. **هذا يعني أن الرابط كما يرجع من ani-api قد لا يعمل على موبايل أحمد مباشرة.** لم يُختبر بعد من شبكة موبايل حقيقية، فهذا سؤال مفتوح رقم 1 (انظر §7) ولازم يتحسم قبل الاعتماد على Anime Slayer كمصدر أساسي: إما اختبار على جهاز أحمد، أو بروكسي للفيديو عبر Wispbyte (يستهلك باندويث السيرفر المجاني)، أو الاعتماد على سيرفرات بديلة، أو جعل Animeify الأساسي وSlayer تجريبيًا.
- **الترجمة:** عربية مضمّنة (hardsub)، لا ملف منفصل.

### HiAnime — احتياطي إنجليزي
- يرجع عنصرًا واحدًا `Auto`: رابط **HLS m3u8** مع `headers: {"Referer": "https://zokoanime.video/"}`.
- Probe حي: 206 وContent-Type ‏`application/vnd.apple.mpegurl` — شغال بشرط إرسال الـ Referer.
- الترجمة إنجليزية (softsub داخل HLS عادةً)؛ لا حقل ترجمة عربية.

### خلاصة الصيغ
| المصدر | الصيغة | Headers | انتهاء صلاحية | ترجمة |
|---|---|---|---|---|
| Animeify | mp4 مباشر (واحتمال mkv في الخام) | لا | روابط Mediafire قد تنتهي/403 أحيانًا | عربي hardsub |
| Anime Slayer CDN | mp4 مباشر | لا (لكن 403 من IP مختلف) | token ~ساعتين | عربي hardsub |
| HiAnime | HLS m3u8 | Referer إلزامي | غير مقاس | إنجليزي |

## 3. المناسبة لمشغل ARIA الحالي

المشغل الحالي في `ui/screens/OfflinePlayerScreen.kt` (دالة `playStreamFile`) جاهز أكثر مما يبدو:
- يبني `DefaultHttpDataSource.Factory` بـ User-Agent قابل للاستبدال من headers المصدر، `setAllowCrossProtocolRedirects(true)`، timeouts ‏15s/20s، ويمرر `videoFile.headers` كـ default request properties.
- يفرّع حسب الرابط: `.m3u8` ← `HlsMediaSource`، `.mpd` ← Dash، غير ذلك ← `ProgressiveMediaSource` (mp4 وmkv).
- نموذج `VideoFile` (في `data/remote/moviebox/models/MovieBoxModels.kt`) فيه أصلًا: `url, resolution, size, season, episode, resourceId, subtitlesAvailable, hasArabicSubtitle, arabicSubtitleUrl, allSubtitles, codec, duration, sourceUrl, streamType, cookie, headers`. و`StremioAddon.toVideoFile()` مثال جاهز لتحويل مصدر خارجي لهذا النموذج، بما فيه تعليق صريح أن MKV يمر بنفس مسار progressive وأن headers تُمرَّر للمشغل.
- توجد آلية إعادة resolve عند 403/404 (نمط AKO: طلب جديد واستبدال الرابط وتجنّب الهوست الرافض) — تُعاد استخدامها لروابط Mediafire/Slayer المنتهية.

**ما يعمل فورًا بدون تعديل مشغل:** Animeify mp4 (206 وRange)، HiAnime HLS مع Referer عبر headers، اختيار جودة من قائمة Qualities (المشغل عنده أصلًا قائمة ملفات/جودات).
**ما يحتاج انتباهًا لا تعديلًا جذريًا:**
1. **MKV:** Media3 progressive extractor يدعم Matroska، لكن الكودك داخل الملف قد يكون HEVC/10-bit أو صوتًا لا يدعمه Redmi 9C (Android 10) فتفشل الصورة أو الصوت. الحل: تفضيل mp4 دائمًا، وجعل mkv آخر خيار مع رسالة خطأ عربية واضحة وfallback تلقائي للجودة التالية.
2. **Anime Slayer 403 المحتمل على الموبايل:** ليست مشكلة مشغل؛ مشكلة صلاحية رابط/IP. لا تعديل مشغل يحلها (انظر §2 و§7).
3. **hardsub:** لا حاجة لمسار ترجمة خارجي لهذه المصادر؛ عند التشغيل منها يجب تعطيل جلب الترجمة العربية التلقائي الحالي حتى لا تظهر ترجمتان، وتعيين `hasArabicSubtitle=true` و`allSubtitles=emptyList()`.
4. **انتهاء الروابط:** لا تخزّن روابط streams أبدًا؛ resolve عند كل تشغيل (نفس قاعدة Stremio الحالية)، وإعادة resolve مرة واحدة عند 403/404 ثم fallback لمصدر آخر.
5. **Cleartext:** رابط Wispbyte ‏`http://` وليس https. أندرويد 10 يحجب cleartext افتراضيًا ما لم يسمح `networkSecurityConfig`/manifest. لازم فحص الإعداد الحالي وإضافة استثناء ضيّق لهذا الهوست فقط إن لزم، أو وضع دومين/HTTPS أمام Wispbyte. روابط الفيديو نفسها https.
6. **Timeouts:** بحث Animeify أحيانًا بطيء/ينجح عند الإعادة؛ يحتاج timeout سخي (30s مثل Stremio client) وretry واحد في طبقة المصدر، لا في المشغل.

## 4. جلب الحلقات والمطابقة مع TMDB

**لا يوجد TMDB ID في ردود ani-api، وMAL ID غير موثوق:**
- حقول نتيجة البحث/التفاصيل: `id, title_en, title_ar, title_romaji, title_jp, other_names, type, episodes, status, genres, score, premiered, thumbnail, synopsis, mal_id, relation_id, ...`
- `mal_id` عمليًا قيم وهمية: Animeify يرجع `"tempres"` لمعظم النتائج (وظهرت قيم رقمية نادرة مثل 353 و59978)، وAnime Slayer وHiAnime يرجعان `"0"`. لا يمكن الاعتماد عليه للمطابقة.
- `premiered` غير موثوق أيضًا: Animeify يرجع رقم الموسم (`"1"`, `"2"`) لا السنة، وSlayer يرجع `"N/A"`. `episodes` موثوق في Animeify (25، 220، 1180) و`"N/A"` في Slayer.
- كل موسم/فيلم/OVA كيان مستقل في المصادر، بينما TMDB يجمع المواسم تحت مسلسل واحد. مثال حي: بحث "attack on titan" في Animeify يرجع `xAttackonTitan1` ‏(Shingeki no Kyojin، 25 حلقة)، `xAttackonTitan2` ‏(S2، 12)، `xAttackonTitan3`، `Season 3 Part 2`، وOVAs. وفي Slayer: `2051` للموسم الأول و`1699` لـ Season 2 وأفلام منفصلة. بحث "Demon Slayer" يرجع نتائج بعنوان الروماجي "Kimetsu no Yaiba" ومواسم بأسماء آركات (Yuukaku-hen، Katanakaji no Sato-hen...) لا "Season 2/3".

**إذن الربط سيكون: لتاجات الأنمي فقط + مطابقة بالاسم**، مع التصميم التالي:
1. **بوابة أنمي:** لا تُعرض هذه المصادر إلا عندما يكون العنوان أنمي. TMDB genre ‏16 (Animation) وحده لا يكفي (يشمل كرتونًا غربيًا)؛ الأفضل: genre 16 + لغة أصلية يابانية أو بلد منشأ JP. ملحوظة: نماذج TMDB الحالية (`TmdbModels.kt`) لا تحمل `original_language` ولا `origin_country` ولا `genre_ids` في التفاصيل بشكل كامل — لازم إضافتها. البديل الأبسط مرحليًا: إظهار المصادر في قائمة المصادر دائمًا لكنها ترجع فارغة لغير الأنمي (بحث بلا نتيجة)، مع تفضيل البوابة لتقليل طلبات ونتائج خاطئة.
2. **أسماء البحث:** جرّب بالترتيب: `original_name` من TMDB (غالبًا روماجي/ياباني)، ثم الاسم الإنجليزي، ثم الاسم المعروض. المصادر مفهرسة بالروماجي أساسًا وبحثها يقبل الإنجليزي أحيانًا (attack on titan نجح في الثلاثة).
3. **تطبيع ومطابقة:** طبّع الأسماء (حروف صغيرة، حذف علامات الترقيم والمسافات الزائدة، توحيد shippuuden/shippuden ونحوها)، وطابِق الموسم من لاحقة العنوان (S2/Season 2/2nd Season/Part 2) مع رقم موسم TMDB، واستبعد Movie/OVA/Special ما لم يكن العنوان فيلمًا. استخدم عدد حلقات TMDB للموسم كمرشّح مساعد عندما يتوفر من المصدر (Animeify فقط عمليًا)، لا كشرط صارم.
4. **درجة ثقة وfallback:** مطابقة واثقة واحدة ← تشغيل مباشر. أكثر من مرشح متقارب ← اعرض قائمة اختيار صغيرة للمستخدم مرة واحدة واحفظ الاختيار محليًا بمفتاح `tmdbId+season+provider` (نفس فكرة حفظ اختيار المصدر). لا نتيجة ← المصدر التالي في سلسلة Auto ثم MovieBox.
5. **ترقيم الحلقات:** حلقات المصدر مرقمة داخل الموسم (1..N) بما يوافق TMDB غالبًا، لكن انتبه: مواسم مقسومة Part 1/2 في المصدر مقابل موسم واحد في TMDB، وحلقات خاصة/Recap قد تزيح الترقيم. عند الشك، اعرض عدد حلقات المصدر بجانب اختيار المطابقة.
6. **كاش المطابقة:** احفظ `tmdbId+season → providerAnimeId` محليًا بعد أول مطابقة ناجحة/مؤكدة، ولا تحفظ روابط streams.

## 5. تجربة الاستخدام المقترحة

- **مكانها:** نفس اختيار المصدر الحالي (pill المشغل + الإعدادات) عبر `SourcePreference`، بإضافة قيم جديدة مثل `animeify` و`slayer` و`hianime` وlabels قصيرة على نفس النمط (مثلًا AFY / SLR / HI — القرار النهائي لأحمد). لا شاشات جديدة.
- **الافتراضي:** يبقى `auto`، لكن سلسلة Auto للأنمي تصبح: Animeify ← Anime Slayer ← HiAnime ← Stremio الحالي ← MovieBox. لغير الأنمي تبقى السلسلة الحالية كما هي. هذا يحقق طلب أحمد (ترجمة عربية أولًا) دون كسر الأفلام/المسلسلات.
- **الاستضافة لكل مصدر:** Animeify وHiAnime من Vercel أساسًا (https، نشر تلقائي) مع Wispbyte احتياطيًا عند فشل Vercel؛ Anime Slayer من Wispbyte حصرًا (محجوب من Vercel). التطبيق يحتاج قائمة base URLs لكل provider وتبديلًا تلقائيًا عند خطأ شبكة/502، مع مهلة قصيرة حتى لا يعلّق التشغيل. تنبيه: Wispbyte يقف إن لم يُسجَّل دخول للوحة كل أسبوعين، وIP:port قد يتغير إن أعيد إنشاء السيرفر — فلا يُبنى عليه وحده، وAnimeify/Vercel هو الأساس.
- **الجودة:** اعرض Qualities كما هي (1080/720/480) في قائمة الجودات الحالية، والافتراضي أعلى جودة mp4 لا تتجاوز قدرة الجهاز/الشبكة (على Redmi 9C ونت أحمد، 720p بداية آمنة مع إتاحة 1080p يدويًا — قرار لأحمد).
- **التحميل:** روابط mp4 المباشرة قابلة للتحميل بنفس مسار التحميل الحالي (headers فارغة)؛ HLS يبقى بلا تحميل كما هو حاليًا. تحقق من مساحة/حجم غير معروف (`size=0`) في واجهة التحميل.
- **الأخطاء:** رسائل عربية قصيرة على نمط التطبيق («المصدر ده مش متاح دلوقتي، جربنا اللي بعده») دون إظهار أكواد أو روابط.

## 6. خطة تنفيذ مرحلية مقترحة لأوبن كود

> قواعد الريبو ملزمة: اقرأ `docs/design-system.md` أولًا، لا بناء محلي، commit/push على main والبناء عبر GitHub Actions، لا `[release]` دون طلب، HTTP client واحد (`HttpClients.base`)، strings عربية وكود/تعليقات إنجليزية، كل قائمة متغيرة لها `key`.

**المرحلة 0 — حسم سؤال Slayer (قبل أي كود):** اختبار رابط CDN من شبكة موبايل حقيقية (أحمد يفتح رابط streams من متصفح موبايله أو نسخة debug بسيطة). إن عمل: Slayer مصدر كامل. إن 403: إما بروكسي فيديو على Wispbyte (تقييم باندويث/حدود الخطة المجانية أولًا) أو Slayer اختياري تجريبي وAnimeify هو الأساس. لا تبدأ المرحلة 2 قبل الحسم.

**المرحلة 1 — عميل ani-api + Animeify فقط:**
- إنشاء `data/remote/aniapi/AniApiSource.kt` (على نمط `StremioSource.kt`): search/episodes/streams، تحويل Qualities إلى `VideoFile` (mp4 أولًا، headers كما هي، `hasArabicSubtitle=true`)، timeouts وretry واحد، وbase URL قابل للتبديل Vercel/Wispbyte.
- مطابقة اسم/موسم كما في §4 مع كاش محلي، وبوابة أنمي (إضافة `original_language`/`origin_country`/genres لنماذج TMDB إن لزم).
- إضافة قيمة `animeify` إلى `SourcePreference` وإدخالها في سلسلة Auto للأنمي قبل Stremio، دون تغيير سلوك غير الأنمي.
- تعطيل الترجمة الخارجية التلقائية عند التشغيل من هذا المصدر.

**المرحلة 2 — Anime Slayer + HiAnime:** نفس العميل بـ provider مختلف وbase URL خاص (Wispbyte لـ Slayer)، إعادة resolve عند 403/انتهاء token، وإضافة القيم إلى اختيار المصدر.

**المرحلة 3 — صقل:** اختيار مطابقة يدوي عند الغموض وحفظه، fallback جودة/سيرفر داخل المصدر، ومراجعة cleartext لـ Wispbyte.

**اختبارات القبول على Redmi 9C (Android 10، 360dp):**
1. Attack on Titan موسم 1 حلقة 1 من Animeify: تشغيل 720p و1080p، Seek للأمام/الخلف (Range)، ترجمة عربية ظاهرة واحدة فقط.
2. Naruto حلقة 1 وOne Piece حلقة حديثة: مطابقة صحيحة رغم طول القوائم، وبدء تشغيل بلا تعليق.
3. Demon Slayer موسم 2: مطابقة آرك Yuukaku-hen أو عرض اختيار يدوي، لا تشغيل موسم خاطئ بصمت.
4. فيلم أنمي + مسلسل غير أنمي: لا تظهر/لا تتعطل المصادر، وAuto يرجع للسلسلة الحالية.
5. قطع Vercel (وضع طيران جزئي/محاكاة فشل): fallback لـ Wispbyte أو المصدر التالي برسالة عربية، لا شاشة سوداء.
6. رابط منتهي (403): إعادة resolve مرة ثم fallback، على نمط AKO.
7. تحميل حلقة mp4 وتشغيلها offline؛ وفحص أن اختيار المصدر محفوظ بعد إعادة تشغيل التطبيق.
8. لقطة شاشة من الجهاز لأي تغيير شكلي قبل إعلان الاكتمال (قاعدة التسليم).

## 7. أسئلة مفتوحة

1. هل روابط Anime Slayer CDN تعمل من IP موبايل أحمد أم أنها مربوطة بـ IP سيرفر Wispbyte؟ (الفحص من شبكة أخرى أعطى 403 بكل الـ headers.)
2. هل يقبل أحمد labels ‏AFY/SLR/HI وافتراضي جودة 720p على جهازه؟
3. هل يبقى Stremio/Tarboosh في سلسلة Auto للأنمي بعد Animeify/Slayer أم يُستبدل بهما؟ (حاليًا ترجمته العربية غير موثوقة حسب تعليقات الكود.)
4. من يتحمل تذكير تسجيل دخول Wispbyte كل أسبوعين حتى لا يقف سيرفر Slayer؟

## 8. حالة التنفيذ — 2026-12-18

نُفّذ الربط في ARIA v1.3.0 (versionCode 11030، commit `45c8932` على main برسالة `[release]`)، وبناء GitHub Actions نجح ونُشر إصدار رسمي فيه `aria.apk`:
https://github.com/ahmedio3/wacher/releases/download/v1.3.0/aria.apk

- المصادر الثلاثة (Animeify/Slayer/HiAnime) تظهر كاختيارات مستقلة AFY/SLR/HI في إعدادات «مصدر البث» وفي قائمة مصدر المشغل، وAuto للأنمي يبدأ بها قبل Stremio/MovieBox، وغير الأنمي بلا تغيير.
- المطابقة بالاسم والموسم مع كاش محلي واختيار يدوي عند الغموض، تفضيل mp4، تعطيل الترجمة الخارجية مع hardsub، إعادة resolve مرة عند 403/404، واستثناء cleartext لعنوان Wispbyte فقط.
- لم يُختبر على جهاز أحمد بعد؛ أهم اختبار: تشغيل Anime Slayer من شبكة موبايله (احتمال ربط التوكن بـIP السيرفر)، ثم Animeify على Attack on Titan موسم 1 حلقة 1.
- نُشر لينك الإصدار في توبيك «GitHub action» بجروب Muse World (thread 576، رسالة 577؛ أُنشئ التوبيك وقت النشر لأن رقمه لم يكن مسجلًا).

## 9. إصلاح 1.3.1 — 2026-12-18

**السبب الجذري لفشل AFY/SLR في 1.3.0 (crash issue #42: لم يتم العثور على العرض):** مطابقة الاسم في `AniApiSource` كانت تقارن اسم TMDB الإنجليزي بأسماء الروماجي التي تفهرس بها Animeify وAnime Slayer (Attack on Titan مقابل Shingeki no Kyojin)، فلا كلمات مشتركة والنتيجة صفر رغم أن المصدر نفسه أعاد العمل كأول نتيجة لبحث الاسم الإنجليزي. HiAnime أسماؤه إنجليزية فعمل. مشاكل مصاحبة موثقة: ردود JSON من Wispbyte تتقطع أحيانًا (IncompleteRead من خادم wsgiref)، روابط Slayer CDN ‏(ab-hunter) مربوطة بـIP السيرفر الذي حلّها فتعطي 403 من شبكة الموبايل، وAnimeify جودة 480 تالفة و1080 ‏HEVC mkv بينما 720 ‏h264 سليمة.

**الإصلاحات:**
- **ARIA 1.3.1 (versionCode 11031):** المطابقة تعتمد أيضًا على ترتيب نتيجة بحث المصدر نفسه (أول نتيجة لبحث الاسم الإنجليزي هي العمل المطلوب حتى لو الاسم روماجي)، مع بقاء فحص الموسم فوق الترتيب حتى لا يفوز موسم ثانٍ لمجرد ترتيبه. روابط Slayer على ab-hunter تمر عبر بروكسي Wispbyte. الجودة الافتراضية لمصادر ani-api أصبحت 720 بدل 480.
- **ani-api:** endpoint ‏`/api/proxy?url=` يرحّل روابط `ab-hunter.com` فقط (allowlist صارمة، أي هوست آخر 403 — ليست open proxy) مع تمرير Range للـseek، وخادم waitress بدل wsgiref حتى لا تتقطع ردود JSON. نُشر على Vercel وتُحقق حيًا: `/api/health` ‏200، وبروكسي بهوست ممنوع 403 «host not allowed».
- **Wispbyte يحتاج restart من اللوحة** حتى يشد الكود الجديد ويثبّت waitress؛ قبل الـrestart بروكسي Slayer الحقيقي غير متاح من هناك، واختباره الفعلي (رابط ab-hunter حقيقي عبر البروكسي ثم تشغيل SLR على موبايل أحمد) يبقى بعد الـrestart. لم يُختبر أي شيء على جهاز أحمد في هذا الإصلاح.
- **نتيجة البناء والنشر:** بناء GitHub Actions ‏(run 50319250281) نجح ونشر إصدارًا رسميًا v1.3.1 فيه `aria.apk` ‏(5,830,419 بايت، تُحقق بـ200 على رابط التحميل): https://github.com/ahmedio3/wacher/releases/download/v1.3.1/aria.apk — ونُشر اللينك في توبيك «GitHub action» بجروب Muse World (thread 576).
