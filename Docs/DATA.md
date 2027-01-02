# open-hadith-data — دليل البيانات / Data guide

الإصدار 0.13.0 · 27 كتابًا · 256,051 حديثًا
Release 0.13.0 · 27 collections · 256,051 hadith records

**أسئلة المطورين:** [`Docs/FAQ.md`](https://github.com/samt-qa/open-hadith-data/blob/main/Docs/FAQ.md)، ومنها الاستعمال التجاري والبحث وأرقام الأحاديث.
**Developer FAQ:** [`Docs/FAQ.md`](https://github.com/samt-qa/open-hadith-data/blob/main/Docs/FAQ.md), including commercial use, search and hadith numbers.

**المصدر والمراجعة:** أُخذت الكتب من المكتبة الشاملة (epub، وملفات تراث)، وحُوّلت إلى JSON، ثم راجعها فريق سمت ودقّقها على طبعات الكتب وصحّح مواضع منها. وراجع الفريق الشروح والأحكام. وما كان منها آليًّا أو لم يثبت مبيَّن في موضعه من هذا الدليل.
**Source and review:** the books were taken from al-Maktaba al-Shamela (epub files and turath), converted to JSON, then reviewed by the Samt team, checked against the editions of each book, and corrected in places. The team also reviewed the commentaries and rulings. Anything automatic or unconfirmed is marked as such in this guide.

يُبنى الإصدار بالأمر `make release` (أو `python -I scripts/export_release.py`) في `build/release/`.
The release is built with `make release` into `build/release/`.

---

## 1. الملفات / Files

| الملف / File | المحتوى / Content |
|---|---|
| `jsonl/<collection>.jsonl.gz` | سجل JSON لكل حديث، كامل الحقول / one JSON record per hadith, all fields |
| `csv/<collection>.csv.gz` | الأعمدة البسيطة فقط، بلا النص المشكول / flat columns only, without the vowelled text |
| `open-hadith-data.sqlite` | كل الكتب في قاعدة واحدة مع بحث FTS5 / everything in one SQLite DB with FTS5 search |
| `narrators/<collection>.jsonl.gz` | رواة الكتب التسعة: البخاري ومسلم وأبي داود والترمذي والنسائي وابن ماجه والموطأ والدارمي ومسند أحمد. أسماؤهم مشكولة، وتراجمهم (القسم 7) / narrators of the nine books, vowelled names and biographies (section 7) |
| `narrators/links/<collection>.jsonl.gz` | ربط أسماء السند برواتها في أبي داود وابن ماجه والموطأ والدارمي ومسند أحمد (القسم 7) / name-to-narrator links for Abu Dawud, Ibn Majah, the Muwatta, al-Darimi and Musnad Ahmad (section 7) |
| `extras/<collection>.jsonl.gz` | نصوص في الكتب التسعة ليست أحاديث معدودة: المعلقات، وأقوال مالك والأئمة، ومقدمة مسلم. الحقول في القسم 2 / texts of the nine books that are not counted hadiths: suspended reports, sayings of Malik and other imams, Muslim's introduction |
| `sharh/<collection>.jsonl.gz` | الشروح، من 0.10.0: شرح الأحاديث والأبواب في تسعة كتب: البخاري ومسلم وأبي داود والترمذي والنسائي وابن ماجه والموطأ ومسند أحمد وشرح معاني الآثار. وأسماؤها ومؤلفوها في `sharh/works.json`. ليست داخل سجل الحديث، بل تُربط به بالمعرّف (القسم 8). **لا تشملها رخصة المشروع** / since 0.10.0: commentaries on nine books, joined to the hadiths by id; titles and authors in `sharh/works.json` (section 8). **Not covered by the project licence** |
| `manifest.json` | الإصدار، والتاريخ، والأعداد، والطبعات، وsha256 كل ملف وحجمه / version, date, counts, editions, sha256 + size of every file |
| `README_DATA.md` | هذا الملف / this file |
| `LICENSE-DATA.md` | الرخصة / license |
| `open-hadith-data-0.13.0.zip` | الحزمة كاملة / the whole bundle |

الترميز UTF-8 في كل الملفات. ترتيب السجلات ترتيب الطبعة.
All files are UTF-8. Records follow the order of the printed edition.

---

## 2. الحقول / Fields

| الحقل / Field | النوع / Type | الشرح | Description |
|---|---|---|---|
| `id` | string | المعرّف الثابت (القسم 3) | stable id (section 3) |
| `collection` | string | مفتاح الكتاب، مثل `bukhari` | collection key |
| `number` | int \| null | أول رقم مطبوع للحديث في الطبعة | first printed number, or null |
| `numbers` | object | كل ترقيمات الطبعة: `printed` (قائمة)، و`abd_al_baqi` (ترقيم عبد الباقي)، و`series` (التسلسل العام)، و`sub` (رقم فرعي)، و`mulhaq` (الملحق)، و`printed_as` (الرقم كما طُبع إن خالف)، و`unnumbered`، و`misprint`، و`repeated_in_source`، و`in_edition` (للمضاف من طبعة أخرى: رقمه فيها) | all numberings in the edition: printed list, Abd al-Baqi numbering, running series, sub-number, appendix, number as misprinted, flags |
| `kitab` | {n, title} | الكتاب الذي فيه الحديث (n ترتيبه) | the book (chapter group) |
| `bab` | {n, title} | الباب (n=0 وtitle=null إن لم يكن باب) | the chapter; n=0 / null if none |
| `loc` | [{juz, page}] | الجزء والصفحة في الطبعة (أكثر من عنصر إن امتد الحديث على صفحات) | volume and page(s) in the edition |
| `edition` | {shamela_id, name} | الطبعة المعتمدة: معرّفها في الشاملة واسمها | base edition: Shamela id and name |
| `text` | string | نص الحديث كاملًا: سنده ومتنه | full text, isnad + matn |
| `text_vowelled` | string | من 0.13.0، الكتب التسعة وحدها: `text` نفسه مشكولًا بتشكيل المشروع، لا بتشكيل طبعة مطبوعة (القسم 4). ولا يظهر إن كان `text` فارغًا | since 0.13.0, Nine Books only: the same `text` with vowels added by this project, not taken from a printed edition (section 4). Absent when `text` is empty |
| `text_plain` | string | النص مطبَّعًا للبحث (القسم 4) | normalised text for search (section 4) |
| `isnad` | string \| null | السند | chain of transmission |
| `matn` | string \| null | المتن | body text |
| `matn_confidence` | string \| null | ثقة الفصل بين السند والمتن (القسم 5) | confidence of the isnad/matn split |
| `matn_method` | string \| null | الطريقة التي فُصل بها | how the split was made |
| `taraf` | string | طرف الحديث: أول عشر كلمات من المتن بعد حذف «قال رسول الله ﷺ» ونحوها. لا يظهر إن لم يُفصل المتن | opening words of the matn (up to ten); absent when the matn is not split |
| `companion` | {id, name} | الكتب التسعة وحدها: الصحابي راوي الحديث، بمعرّفه واسمه كما في السند. لا يظهر إلا إن وافق فيه مصدرٌ آخر. وغيابه يعني أنه لم يُحسم | Nine Books only: the Companion who narrates it, id and name as in the isnad. Present only when a second source agrees |
| `narrators` | [{id, name}] | الرواة بترتيبهم في السند، في الكتب التي فيها ذلك فقط. المعرّف من الشاملة، وما ثبت خطؤه صُحّح في `decisions/narrator-fixes.json` | narrators in chain order (only where the source tags them); ids from Shamela, with documented corrections in `decisions/narrator-fixes.json` |
| `refs` | object | رقم الحديث في ترقيمات أخرى: `{"نظام": قيمة}`. و`shamela-<n>` رقمه في الطبعة الثانية للكتاب، و`n` معرّفها في الشاملة. وما ينتهي بـ`_merged` قيمته قائمة، لأن الطبعتين قسمتا الحديث على وجهين | numbers of this hadith in other numbering systems. `shamela-<n>` is its number in the book's second edition (`n` = Shamela id); with `_merged` the value is a list, because the two editions divide the hadith differently |
| `links` | object | الكتب التسعة وحدها. `books`: الكتب التي وُجد فيها الحديث نفسه، و`agreed_upon`: في الصحيحين معًا، و`same` و`unknown` و`shahid`: المعرّفات المرتبطة. ربط آلي، وغيابه ليس دليلًا على العدم. الشرح: `links/README.md` | Nine Books only: computed links to the same hadith elsewhere. `agreed_upon` = found in both al-Bukhari and Muslim. A missing link is not proof of absence |
| `gradings` | [object] | أحكام العلماء منسوبة إليهم، ومن 0.10.0 كثر أن يكون للحديث الواحد أكثر من حكم لأكثر من عالم، فاقرأ القائمة كلها: `by` و`text`، وتصنيفها في `hadith` (على الحديث) و`isnad` (على الإسناد وحده) و`general`. و`ref` موضع الحكم في كتاب صاحبه، و`source` مصدره إن لم يكن من الطبعة نفسها، و`also` عبارات أخرى له، و`differs` إن خالف حكمًا آخر للعالم نفسه، فاعرض الحكمين معًا. و`final` (للألباني وحده) على حكمه الأخير حيث اختلفت كتبه، ومعه `basis` سند الترجيح و`verdict` و`evidence`، فقدّمه في العرض. و`scope: matn` حكم على المتن لا على إسناد هذا الكتاب، و`part` حكم على قطعة منه. و`by: unattributed` حكم لم يُذكر قائله، فلا تنسبه إلى أحد. الشرح: `gradings/README.md` | rulings attributed to the named scholar; since 0.10.0 many hadiths have several, by different scholars, so read the whole list: verbatim `text`, plus an automatic class for the hadith, for this isnad only, or unspecified. `ref` = where he says it; `source` = where we took it from, when not the base edition; `also` = his other wordings; `differs` = conflicts with another ruling by the same scholar, show both; `final` (al-Albani only) = his last ruling where his books disagree, with its `basis`, `verdict` and `evidence`, so show it first; `scope: matn` = ruling on the text, not on this book's chain; `part` = on part of the hadith only. `by: unattributed` = the source names no scholar |
| `disputes` | [object] | الكتب التسعة وحدها: مواضع فيها قول آخر غير ما اعتمدناه، في اللفظ أو الضبط أو الراوي، لتُعرض حاشيةً. لا تغيّر النص. الحقول ومعنى `verdict` في `disputes/README.md`. **وفي نوع `vowel` كلمات مشكولة من ضبط المشروع.** ومن 0.12.0 تكون `reviewed` فيه `true` إن ذُكر للوجه كتاب في `sources` | Nine Books only: places where another reading, vocalisation or narrator identification exists, for use as footnotes; never alters the text. See `disputes/README.md`. The `vowel` kind contains vocalised words, vocalised by this project; since 0.12.0 its `reviewed` is `true` when `sources` names a book for the other reading |
| `spelling` | [{from, to, in}] | كلمات وُحّد رسمها في الكتب كلها (المئات و«الزنا» و«بن/ابن») وأصلها في الطبعة. ومع «بن» و«ابن» الكلمة التي قبلها والتي بعدها، ليُعرف الموضع. و`in` إن كانت في عنوان الكتاب أو الباب | words whose spelling was unified in all books, with the printed form (for «بن/ابن» together with the neighbouring words); `in` marks a title |
| `added` | object | الحديث ليس في نسخة الأساس فأُضيف: مصدره وشواهده وموضعه. و`disputed` إن حذفه المحقق عمدًا. و`edition` إن أُخذ من طبعة غير الطبعة المعتمدة (القسم 3). و`mode`: `insert` حديث جديد، و`fill` و`complete` نص كان ناقصًا | the hadith was missing from the base copy and was added: source, witnesses, place; `disputed` when the editor left it out on purpose; `edition` when it was taken from an edition other than the base one (section 3) |
| `verse_refs` | [string] | الآيات المحال إليها، مثل `"التوبة: ١٠٨"` | Quran verses referenced |
| `taqasim` | [string] | ابن حبان وحده: موضعه في «التقاسيم والأنواع» | Ibn Hibban only: position in al-Taqasim |
| `abdullah_mark` | string | أحمد وحده: من زيادات ابنه عبد الله | Ahmad only: addition by his son Abdullah |
| `duplicate_fragment` | [string] | ابن حبان وحده: قطعة مكررة في المصدر | Ibn Hibban only: duplicated fragment |
| `corrected` | bool | هل صُحّح النص عن ملف الشاملة | whether the text was corrected |
| `corrections` | [{item, witnesses}] | البند المصحَّح والشهود عليه. «خطأ نسخ»: اللفظ القديم من النسخة الإلكترونية. و«خطأ في المطبوع (ج/ص)»: اللفظ القديم هو لفظ الطبعة نفسها، والشهود من غيرها | the correction and its witnesses. «خطأ نسخ» = an error of the digital copy; «خطأ في المطبوع (vol/page)» = the old wording is what the printed edition itself has |

الحقول `text_vowelled` و`taqasim` و`abdullah_mark` و`duplicate_fragment` و`narrators` و`links` و`gradings` و`disputes` و`spelling` و`added` و`taraf` و`companion` لا تظهر إلا حيث وُجدت.
The fields `text_vowelled`, `taqasim`, `abdullah_mark`, `duplicate_fragment`, `narrators`, `links`, `gradings`, `disputes`, `spelling`, `added`, `taraf` and `companion` appear only where present.

**`extras/`:** ولخمسة نصوص منها `gradings`. وحقولها: `id` و`collection` و`kind` (`bab` نص تحت الباب، و`other` غيره) و`after` (الحديث الذي قبله) و`kitab` و`bab` و`loc` و`edition` و`counted_as` (رقمه عند من عدّه حديثًا) و`text` و`text_plain`. وهي خارج عدد الأحاديث.
**`extras/`** records are outside the hadith count; `after` is the preceding hadith id and `counted_as` its number in collections that count it.

المخطط الكامل: `Docs/record.schema.json` (JSON Schema 2020-12).
Full schema: `Docs/record.schema.json`.

---

## 3. المعرّفات وثباتها / Identifiers

- الصيغة `<collection>:<n>`، وn أول رقم مطبوع للحديث: `bukhari:1`.
- إن تكرر الرقم نفسه في الكتاب: الأول `muslim:5`، والتالي `muslim:5.2`، ثم `.3`.
- أحاديث «الملحق المستدرك» في مسند أحمد: `ahmad:m<n>`، وn رقمه في الملحق (في الطبعة `24009/n`).
- الحديث المضاف وليس في نسخة الأساس: معرّف ما قبله وبعده `m`، مثل `ahmad:381m`، ثم `m2` و`m3`. ومنه ما له رقم في الطبعة فيأخذه، مثل `bukhari:7123`.
- **أحاديث من طبعات أخرى (من 0.11.0):** 4,339 حديثًا ليست في الطبعة المعتمدة، أُخذت من طبعة أخرى للكتاب. لا تختلط بغيرها: اسم الطبعة في `added.edition`، ومعرّفها في `edition.shamela_id`، والجزء والصفحة في `loc` منها. ولاستبعادها احذف كل سجل فيه `added.edition` و`added.mode` فيه `insert`. وفي SQLite: `json_extract(extra, '$.added.edition') IS NOT NULL AND json_extract(extra, '$.added.mode') = 'insert'`. وفي CSV يدل عليها `edition_id`، وهو أحد: 84 و5610 و1353 و1428 و602 و12862 و1339 و9944. ويُستثنى `tabaraniawsat:1116`، فهو في طبعتنا وأُتم نصه من 602.

  | المعرّف | الطبعة | الأحاديث |
  |---|---|---|
  | `abdurrazzaq:t<رقم>` | المصنف، ط دار التأصيل | 655 |
  | `abdurrazzaq:19419` إلى `21033` | الجامع لمعمر، ج10 و11 من المصنف | 1,615 |
  | `tabaranikabir:13655` إلى `14584` | ج13 و14 | 931 |
  | `tabaranikabir:1.11` إلى `216.11` | قطعة من ج21 (الترقيم يُعاد فيها) | 216 |
  | `tabaraniawsat:<سابقه>m` | ما سقط من مطبوع الأوسط | 40 |
  | `bazzar:k<رقم>` | كشف الأستار للهيثمي | 877 |
  | `nasai:648m` و`665m` و`3965m` و`3965m2` | ط الرسالة | 4 |
  | `ibnabishaybah:25951m` | ط الحوت | 1 |

  *Since 0.11.0, 4,339 hadiths missing from the base edition are taken from another edition of the same book (table above). They carry `added.edition`, and `edition.shamela_id` and `loc` refer to that edition. To keep the base edition only, drop records that have `added.edition` and whose `added.mode` is `insert` (in SQLite both are inside `extra`; in CSV their `edition_id` is one of 84, 5610, 1353, 1428, 602, 12862, 1339, 9944; the exception is `tabaraniawsat:1116`, a base-edition hadith completed from 602).*
- **الرقم المطبوع ليس مفتاحًا:** يتكرر في مسلم لأن الترقيم يُعاد في كل كتاب، وفي المعجم الكبير للطبراني لأنه يُعاد في بعض أجزائه (9,744 من 23,189). فاستعمل `id`.
- ما طُبع رقمه خطأً: الصواب في `printed` والمطبوع في `printed_as`. وإن كان للحديث رقمان في مصنف ابن أبي شيبة فالثاني في `second`.
- أرقام الآيات بين قوسين في متون ابن أبي شيبة والبيهقي من نص الطبعة.
- الحديث بلا رقم: `<collection>:u<seq>`، وseq ترتيبه في ملف الاستخراج.
- المعرّف ثابت ما دامت الطبعة ثابتة واستخراجها ثابتًا، ويحرسه فحص الانحدار (`make test`). لن يتغير معرّف في الإصدارات 0.x إلا بتغيير الطبعة، ويُذكر ذلك في سجل التغييرات.
- **استثناء في 0.3.1:** فُصلت في مسند أحمد أحاديث كانت مدموجة، فتغيّر 96 معرّفًا: 91 في الملحق (`u…` صارت `m…`)، و`24009` ← `m1`، و`16663` ← `16662`، و`9478.2` ← `9478.3`، و`9478.3` ← `9478.4`، و`10266.2` ← `10266.3`. والمعرّفات `24009` و`16663` و`9478.2` و`9478.3` و`10266.2` صارت لأحاديث أخرى. الجدول في `Docs/changes/2026-12-24-split-ahmad.md`.
- **استثناء في 0.11.0:** حُذفت سبعة معرّفات من ابن حبان لأنها تكرار للحديث نفسه في ملف المصدر: `1827.2` و`4311.2` و`6111.2` و`6650.2` و`6776.2` و`6846.2` و`6870.2`. والحديث باقٍ بالمعرّف بلا `.2`. وصُحّح رقم 13 حديثًا على المطبوع، وبقي معرّفها على الرقم القديم، فقد يخالف المعرّف `printed` فيها. التفصيل: `Docs/changes/2026-12-28-missing-hadiths.md`.

- Format `<collection>:<n>` where n is the first printed number.
- Added hadiths missing from the base copy get the preceding id plus `m` (`ahmad:381m`, then `m2`…), or their own printed number where the edition has one (`bukhari:7123`).
- **A printed number is not a key:** it repeats in Muslim (numbering restarts in each book) and in al-Tabarani's al-Mu'jam al-Kabir (it restarts in some volumes: 9,744 of 23,189). Use `id`. `printed_as` keeps a misprinted number, and `second` a second number of the same hadith (Ibn Abi Shaybah).
- Repeated numbers get `.2`, `.3`… in file order; unnumbered records get `u<seq>`; the appendix of Musnad Ahmad gets `ahmad:m<n>`.
- Ids are stable as long as the edition and the extraction are unchanged (guarded by the regression test). An id changes only if the base edition changes, and that will be announced.
- **Exception in 0.3.1:** merged hadiths of Musnad Ahmad were split, which changed 96 ids: 91 in the appendix (`u…` became `m…`), plus `24009` → `m1`, `16663` → `16662`, `9478.2` → `9478.3`, `9478.3` → `9478.4`, `10266.2` → `10266.3`. The ids `24009`, `16663`, `9478.2`, `9478.3` and `10266.2` now name other hadiths. Table: `Docs/changes/2026-12-24-split-ahmad.md`.
- **Exception in 0.11.0:** seven Ibn Hibban ids were removed because the source file repeats the same hadith: `1827.2`, `4311.2`, `6111.2`, `6650.2`, `6776.2`, `6846.2`, `6870.2`. The hadith stays under the plain number. The number of 13 hadiths was corrected against the printed edition while their id kept the old number, so `id` and `printed` may differ there.

---

## 4. التطبيع والتشكيل / Normalisation and vocalisation

**التشكيل:** نص الإصدار الافتراضي **بلا حركات**، لأن التشكيل من عمل محققي الطبعات. يسري ذلك على `text` و`isnad` و`matn` والعناوين وأسماء الرواة. يُقطع السند والمتن من النص المشكول، ثم تُزال الحركات. ومن أراد النسخة المشكولة بناها بنفسه بالأمر `python -I scripts/export_release.py --keep-vowels`، فتخرج في `build/release-vowelled/`، وحقوق تشكيلها لأصحاب الطبعات.

**Vocalisation:** the default release is **unvocalised**, because the harakat are the editors' work. This applies to `text`, `isnad`, `matn`, titles and narrator names. The isnad/matn split is made on the vocalised text, then the harakat are removed. A vocalised build can be made locally with `--keep-vowels`, and its vocalisation remains the editors' property.

**النص المشكول `text_vowelled` (من 0.13.0):** في الكتب التسعة وحدها، وهو في حقل مستقل، فبقي `text` وسائر الحقول بلا حركات كما كانت.

- إذا نُزعت منه الحركات (`U+064B` إلى `U+0652`) عاد `text` حرفًا بحرف، والبناء يفشل إن خالفه. فيمكنك أن تأخذ منه السند والمتن المشكولين بمواضعهما في `text`.
- هو من تشكيل المشروع: شُكّل آليًّا، ثم قوبل داخليًّا بتشكيل الطبعات وبقاعدة بيانات أخرى لكشف مواضع الاختلاف وحدها، وحُسم المختلف فيه بالنحو وكتب الشروح والضبط. ثم اعتمده مالك المشروع في 2026-12-30. ولا يُنسب إلى طبعة مطبوعة.
- قيس خطؤه على عينات عشوائية من الكتب التسعة: خطأ واحد في 51,853 كلمة. والقياس أجراه الذي شكّل، لا مراجع مستقل، فقد يكون الخطأ أكثر من ذلك.
- تشكيل الآيات من المصحف (تنزيل). والرموز مثل «ﷺ» بلا حركات.
- ما له ضبط آخر مذكور في `disputes` بنوع `vowel`.
- الشدة فيه قبل الحركة. وتطبيع يونيكود (NFC وNFD) يعكس ترتيبهما، فطبّع الطرفين قبل المقارنة.

**Vowelled text, `text_vowelled` (since 0.13.0):** Nine Books only, in its own field, so `text` and every other field stay unvocalised as before.

- Removing the marks (`U+064B` to `U+0652`) gives back `text` letter for letter; the build fails otherwise. You can therefore cut a vowelled isnad or matn using their offsets in `text`.
- It is this project's work: vowelled automatically, then compared internally with the editions' vowels and another database only to find places that differ. Those places were settled by grammar, the commentaries and the reference works on vocalisation. The project owner approved it on 2026-12-30. Do not attribute it to a printed edition.
- Measured on random samples from the nine books: one error in 51,853 words. The measurement was made by the same agent that did the vowelling, not by an independent reviewer, so the true rate may be higher.
- Quran verses take their vowels from the mushaf (Tanzil). Signs such as «ﷺ» carry none.
- Other accepted vocalisations are listed in `disputes` under `vowel`.
- Shadda comes before the vowel mark. Unicode normalisation (NFC and NFD) reverses them, so normalise both sides before comparing.

**`text_plain`:** حذف الحركات والتطويل، و`أ إ آ ٱ` ← `ا`، و`ى` ← `ي`، و`ة` ← `ه`، وتوحيد المسافات. طبِّع استعلامك بالقواعد نفسها قبل البحث.
**`text_plain`:** no harakat or tatweel; `أ إ آ ٱ → ا`, `ى → ي`, `ة → ه`; whitespace collapsed. Normalise queries the same way.

---

## 5. ثقة المتن / Matn confidence

يفصل `scripts/matn.py` كل حديث إلى سند ومتن. السند والمتن مقطعان حرفيان من النص المشكول، ثم تُزال الحركات (القسم 4). الحقل `matn_method`:

- **`source`:** المتن معلَّم في ملف المصدر نفسه، ووُجد في النص حرفيًّا. ثقته `high`، إلا مواضع قليلة يحيط فيها الوسم بالحديث كله بسنده، فيُفصل السند داخله آليًّا وثقته `medium` أو `low`. (في البخاري ومسلم والترمذي والنسائي والطيالسي وابن الجارود.)
- **`fix`:** حدّ صُحّح بالمراجعة، وهو في `decisions/matn-fixes.json`. ثقته `high`.
- **`heuristic`:** فصل آلي بقواعد صريحة على صيغ الأداء («حدثنا»، «أخبرنا»، «عن»…) وعلامات القول، وعلامة التنصيص «.

ومستويات `matn_confidence` في الطريقة الآلية:

- **`high`:** ذكر النبي ﷺ بعد آخر صيغة أداء («قال رسول الله ﷺ»…)، أو اتفاق القرينة اللفظية وعلامة « على الموضع نفسه.
- **`medium`:** قرينة واحدة متوسطة: فعل قول بعد السند، أو «أن النبي ﷺ»، أو نقطتا القول، أو علامة « وحدها.
- **`low`:** قرينة ضعيفة («أنّ» وحدها، أو إحالة مثل «مثله/نحوه»، أو متن من ثلاث كلمات فأقل)، أو تعارض القرينتين. استعمله بحذر.
- **سند بلا متن:** `matn` فارغ و`isnad` هو النص، وثقته `low` في الفصل الآلي. ومنه الإحالة («بمثله») وما بعد سنده تعليق من المصنف («قال أبو داود:…»).
- **`null`:** لم يُفصل الحديث (لا قرينة، أو أثر بلا سند)، فـ`isnad` و`matn` فارغان، والنص كله في `text`.

توزيع القيم في كل إصدار مسجَّل في `manifest.json` تحت `matn`. و`text` هو المرجع دائمًا، والفصل مساعد. ومقاييس دقة الطريقة الآلية على المعيار الذهبي: `python -I scripts/matn.py --eval`.

`matn_method` is `source` when the source file marks the matn itself (`high`, except a few records where the mark covers the whole hadith and the chain is split off by rule: `medium` or `low`), `fix` when the boundary was corrected by review (`decisions/matn-fixes.json`, `high`), or `heuristic` for rule-based splitting on transmission formulas, speech markers and the « quotation mark. Heuristic confidence: **high** = the Prophet ﷺ is named right after the last transmission formula, or lexical and quotation cues agree; **medium** = one moderate cue (speech verb, "anna al-nabi", colon, or « alone); **low** = weak cue, a back-reference ("mithlahu"), a matn of ≤3 words, or conflicting cues; **null** = no split. The distribution is recorded in `manifest.json` → `matn`. `text` is always authoritative.

---

## 6. ما استُبعد ولماذا / What is excluded and why

| الحقل في المصدر | سبب الاستبعاد | Reason |
|---|---|---|
| `notes` | حواشي المحققين | editors' footnotes |
| `grades` | الحقل الخام. عبارة الحكم منشورة منسوبة إلى صاحبها في `gradings` | raw field; the ruling itself is published, attributed, in `gradings` |
| `sharh` | شرح محقق الطبعة، وهو معاصر. وليس هو الشروح التي في مجلد `sharh/` | the modern editor's commentary; not the classical commentaries in the `sharh/` folder |
| `meter` | بحور الشعر من إضافة المحقق | editor's annotation of poetic meter |
| `colophon` | خاتمة الطبعة، خارج نص الحديث | edition colophon, not hadith text |
| `text_source` | نص ملف الشاملة قبل التصحيح (النص المصحَّح في `text`) | pre-correction source text |
| `editor_omitted` | علامة لما حذفه المحقق، خارج النص | editor-omission flag |
| `from_margin` | ما أُخذ من الهامش | material taken from the margin |

يُبنى السجل بقائمة بيضاء من الحقول، ثم يفحص السكربت كل سجل آليًّا، فيفشل البناء إن وُجد فيه حقل من هذه. وكذلك يُستبعد التشكيل افتراضيًّا (القسم 4). ونصوص الأحاديث نفسها تراث ملك عام، وبنية السجلات والتصحيحات بالرخصة CC BY 4.0، ولا تشمل الرخصة الشروح ولا الأحكام (انظر `LICENSE-DATA.md`).

Records are built from a whitelist and every record is checked automatically; the build fails if any excluded field appears. Hadith texts are public domain; the record structure and corrections are CC BY 4.0. The licence does not cover the commentaries or the rulings (see `LICENSE-DATA.md`).

---

## 7. SQLite

| الجدول / Table | الأعمدة / Columns |
|---|---|
| `collections` | key, name_ar, edition_id, edition_name, hadith_count, ord |
| `hadiths` | rowid, id, collection, ord, number, numbers (JSON), kitab_n, kitab_title, bab_n, bab_title, juz, page, loc (JSON), edition_id, text, text_plain, isnad, matn, matn_plain, matn_confidence, matn_method, narrators (JSON), refs (JSON), verse_refs (JSON), extra (JSON: taqasim / abdullah_mark / duplicate_fragment / spelling / added), corrected, corrections (JSON), taraf, companion_id, companion |
| `hadiths_vowelled` | hadith_id, text_vowelled (الكتب التسعة، من 0.13.0 / Nine Books, since 0.13.0) |
| `kutub` | collection, n, title, hadith_count, first_id |
| `abwab` | collection, kitab_n, n, title, hadith_count, first_id |
| `hadith_narrators` | hadith_id, narrator_id, name, position |
| `hadith_refs` | hadith_id, system, value |
| `hadith_books` | hadith_id, books (JSON), book_count, agreed_upon |
| `hadith_links` | hadith_id, other_id, relation (same / unknown / shahid), score |
| `gradings` | hadith_id, scholar, text, hadith, isnad, general, flaws (JSON), qualified, truncated, ref, source, also (JSON), differs, scope, part, final (JSON) |
| `sharh_works` | key, collection, title, author, death_year, source |
| `sharh` | id, collection, n, work, kind (hadith / bab), attribution, source, ref, ext, title, next_id, text |
| `sharh_hadiths` | hadith_id, sharh_id, link (source / lemma / bab / repeat / edition) |
| `disputes` | hadith_id, kind, quote, occurrence, verdict, reviewed, adopted (JSON), others (JSON), note |
| `extras` | id, collection, kind, after_id, kitab_n, kitab_title, bab_n, bab_title, loc (JSON), edition_id, counted_as, text, text_plain |
| `narrators` | collection, id, name, name_vowelled, kunya, grade, tabaqa, sahabi, death_year, death_basis, taqrib_no, taqrib_text, same_as |
| `narrator_links` | hadith_id, position, name, narrator_id, method, candidates (JSON) |
| `hadiths_fts` | FTS5 على / over `text_plain`, `matn_plain` (external content = `hadiths`) |
| `meta` | key, value |

### الرواة / Narrators

- **تغيّر في 0.4.0:** مفتاح جدول `narrators` صار (`collection`, `id`) بعد أن كان `id` وحده، لأن المعرّف الواحد قد تختلف ترجمته من كتاب إلى كتاب: 5 معرّفات لها ترجمتان مختلفتان، و3 لها ترجمة في كتاب دون آخر. فاربط بالعمودين معًا، وإلا تكررت الصفوف.
- **زاد في 0.5.0:** معجما ابن ماجه والدارمي وربط أسانيدهما، وأسماء كانت ناقصة في ربط أبي داود (382) والموطأ (3) في 0.4.0.
- **زاد في 0.6.0:** معجم مسند أحمد وربط أسانيده. وصُحّح ربط 21 اسمًا في أبي داود و6 في ابن ماجه، أكثرها رواة رُبطوا بمن يشبههم في الاسم. فمن يستعمل ربط إصدار سابق فليأخذ هذا.
- **صُحّح في 0.6.1:** 42 اسمًا كانت مربوطة بغير أصحابها، و23 وسمًا خاطئًا في المصدر في البخاري ومسلم والترمذي والنسائي. وعُيّن 63 اسمًا، وأضيفت تراجم 128 راويًا مذكورين بلفظ «أبيه» ونحوه.
- **صُحّح في 0.7.0:** 111 اسمًا في الكتب التسعة كانت معيَّنة بغير أصحابها، وعُيّن 22 اسمًا كانت مبهمة. وما بقي فيه قول آخر مذكور في `disputes` بنوع `narrator`.
- **صُحّح في 0.9.0:** قوبلت المعرّفات العددية كلها (5,154) بصفحات الرواة في الشاملة. فصُحّح تعيين 34 اسمًا، ومعها 10 أسماء تغيّر معرّفها إلى معرّف آخر للراوي نفسه. وأضيفت تراجم 36 راويًا، وبُدّلت 6 كانت لغير أصحابها، وصُحّحت سنة الوفاة لـ15 راويًا. وسنة التقريب باقية في `taqrib_death_year` إن خالفت.
- **زاد في 0.9.1:** علامة `sahabi` لـ26 صحابيًا، ودرجة 357 راويًا كانت ناقصة، وصُحّحت درجة عشرة. ولم يتغير معرّف راوٍ.
- **المعاجم للكتب التسعة وحدها:** في مسند الطيالسي والمنتقى 269 معرّفًا بلا ترجمة. وأكثرها ورودًا 13865، وهو يونس بن حبيب راوي مسند الطيالسي.
- **`sahabi`:** لمن نص التقريب على صحبته. ومن اختُلف فيه أو له رؤية فلا تُوضع له، وعبارته في `taqrib_text`.
- **`id`:** عدد من الشاملة، أو نص `taqrib-<رقم>` لمن لم يُعرف معرّفه فيها حين رُبط، والرقم رقم ترجمته في تقريب التهذيب (فإن عُرف بعدُ ذُكر في `same_as`)، أو نص `ext-<رقم>` لمن لا ترجمة له فيه (الرقم ثابت). و`0` و`1` و`2` للمبهمين.
- **`same_as`:** معرّف آخر للراوي نفسه. وقد يكون في معجم كتاب آخر، فابحث عنه في كل الكتب لا في كتاب الصف وحده. فإن كان في الصفين رقما ترجمة (`taqrib_no`) مختلفان فليسا شخصًا واحدًا.
- **أبو داود وابن ماجه والموطأ والدارمي ومسند أحمد:** لا وسم لرواتها في النص، فلا يوجد الحقل `narrators` في سجلاتها. وربطها من عمل المشروع في `narrators/links/` وجدول `narrator_links`.
- **`method` (وفي الملف `by`):** `شاهد` من نسخة أخرى أو حاشيتها، و`اسم` بالاسم وحده، و`شيخ` بشيخه، و`تلميذ` بمن يروي عنه، و`مراجعة` بعد القراءة.
- **الدقة:** أكثر الربط في أبي داود وابن ماجه والدارمي ومسند أحمد آلي لم يُقرأ كله. وقيست طريقته على كتب موسومة أُخفي وسمها، فأصابت في 99.2% إلى 99.8% مما ربطته. وقد تكون الدقة في الدارمي أقل، لأن فيه آثارًا كثيرة ليست أسانيدها في تلك الكتب. وفي مسند أحمد رواة ليسوا في الكتب الستة، فالخطأ في أسمائه النادرة أكثر: خطأ واحد في عينة من 100، وقد تصل النسبة إلى نحو 5%. وما لم يُعيَّن فمعرّفه `null`: ‏220 في أبي داود، و72 في ابن ماجه، و4 في الموطأ، و334 في الدارمي، و2,643 في مسند أحمد.
- **ضبط الأسماء** لم يراجعه إنسان. ولكل كلمة مرجعها في `words`، والشرح في `vowels/names/README.md`.

- **Changed in 0.4.0:** the key of `narrators` is now (`collection`, `id`), not `id` alone, because the biography attached to an id can vary by book: 5 ids have two different biographies, and 3 have one in some books only. Join on both columns.
- **Added in 0.5.0:** dictionaries and links for Ibn Majah and al-Darimi, and names missing from the 0.4.0 links of Abu Dawud (382) and the Muwatta (3).
- **Added in 0.6.0:** the dictionary and links of Musnad Ahmad. 21 links in Abu Dawud and 6 in Ibn Majah were corrected, mostly narrators confused with a namesake. If you use the links of an earlier release, please update.
- **Corrected in 0.6.1:** 42 links that pointed to the wrong narrator, and 23 wrong narrator tags in the source of al-Bukhari, Muslim, al-Tirmidhi and al-Nasa'i. 63 names were resolved, and biographies were added for 128 narrators mentioned only as "his father" and the like.
- **Corrected in 0.7.0:** 111 names in the Nine Books that pointed to the wrong narrator, and 22 unnamed narrators were identified. Remaining differences of opinion are in `disputes` with kind `narrator`.
- **Corrected in 0.9.0:** all 5,154 numeric ids were checked against the narrator pages on Shamela. 34 names now point to the right narrator, and 10 more moved to another id of the same person. 36 narrators gained a biography, 6 biographies that belonged to someone else were replaced, and 15 death years were corrected (`taqrib_death_year` keeps the Taqrib's year where it differs).
- **Added in 0.9.1:** the `sahabi` flag for 26 Companions and the missing grade of 357 narrators; 10 grades were corrected. No narrator id changed.
- **The dictionaries cover the Nine Books only:** 269 narrator ids in al-Tayalisi and Ibn al-Jarud have no biography. The most frequent, 13865, is Yunus b. Habib, who transmits Musnad al-Tayalisi.
- **`sahabi`** is set when the Taqrib states that the person was a Companion. Disputed cases are left unset; see `taqrib_text`.
- **`id`** is an integer from Shamela, or the string `taqrib-<n>` (entry number in Taqrib al-Tahdhib) when the Shamela id was not known at linking time (`same_as` gives it if it was found later), or `ext-<n>` (a stable number) for those not in the Taqrib either. `0`, `1` and `2` are unnamed persons.
- **`same_as`** is another id of the same narrator. It may belong to another book's dictionary, so look it up across all collections, not only the row's own. If both rows have a `taqrib_no` and the numbers differ, they are not the same person.
- **Abu Dawud, Ibn Majah, the Muwatta, al-Darimi and Musnad Ahmad** carry no narrator tags in the source, so their records have no `narrators` field. This project's own links are in `narrators/links/` and the `narrator_links` table; `method` (`by` in the file) gives the reason: `شاهد` another edition, `اسم` name alone, `شيخ` teacher, `تلميذ` student, `مراجعة` reviewed.
- **Accuracy:** most links in Abu Dawud, Ibn Majah, al-Darimi and Musnad Ahmad are automatic and not all were read. The method scored 99.2% to 99.8% precision on tagged books with their tags hidden. Al-Darimi may be lower, because many of its reports have chains not found in those books. Musnad Ahmad has narrators outside the six books, so its rare names are less certain: 1 error in a sample of 100, and the true rate may reach about 5%. Unresolved names have a null id: 220 in Abu Dawud, 72 in Ibn Majah, 4 in the Muwatta, 334 in al-Darimi and 2,643 in Musnad Ahmad.
- The vowelling of names has not been reviewed by a human.

---

## 8. الشروح / Commentaries

سطر لكل نص شرح في `sharh/<collection>.jsonl.gz`:

| الحقل / Field | الشرح | Description |
|---|---|---|
| `n` | ترتيبه في ملف الكتاب | running number within the collection |
| `work` | مفتاح كتاب الشرح في `works.json` | key of the commentary in `works.json` |
| `ids` | الأحاديث التي يشرحها. وقد تكون فارغة، وأكثر الفارغ شروح أبواب | the hadiths it explains; may be empty, mostly for chapter commentary |
| `kind` | `hadith` شرح حديث، و`bab` شرح باب، ومعه `title` عنوان الباب و`next` أول حديث فيه إن عُرف | commentary on a hadith or on a chapter (`title`, and `next` = its first hadith when known) |
| `attribution` | ثبوت نسبة النص إلى كتاب الشرح: `verified` قوبل بنسخة أخرى فطابقها، و`partial` طابق بعضه، و`unverified` لم يثبت | how far the text was confirmed against a copy of the named work |
| `extended` | أحاديث ألحقها المشروع بشرح قائم، ونوع الإلحاق: `lemma` لفظ مشترك، أو `bab` شرح الباب، أو `repeat` الحديث نفسه في موضع آخر من الكتاب، أو `edition` موضعه في الطبعة | hadiths this project attached to an existing commentary, with the kind of evidence |
| `source`، `ref`، `ext` | مصدر النص، والجزء والصفحة إن عُرفا، ورقم صفه في المصدر | origin, volume/page when known, row id in the source |
| `text` | نص الشرح | the commentary |

- **جديد في 0.10.0.**
- **ليس لكل حديث شرح.** أكثر ما ينقص في مسند أحمد (34.5% فقط له شرح) والنسائي (68.6%). وليس للدارمي والكتب الـ17 الباقية شرح.
- **مسند أحمد:** أكثر نصوص `sindi_ahmad` نسبتها `unverified`. فلا يُقال «قال السندي» إلا فيما هو `verified`.
- **الإلحاق آلي.** قُرئت منه عينات، وقد يبقى فيه خطأ. ومن أراد ربط المصدر وحده أخذ من `sharh_hadiths` ما `link` فيه `source`، ومن الملفات ما ليس في `extended`.
- الجدول الكامل للكتب والتغطية في `sharh/README.md` في المستودع.

- **New in 0.10.0.**
- **Not every hadith has a commentary.** The largest gaps are Musnad Ahmad (34.5% covered) and al-Nasa'i (68.6%). Al-Darimi and the other 17 collections have none.
- **Musnad Ahmad:** most `sindi_ahmad` texts are `unverified`; do not present them as al-Sindi's words without checking.
- **Links in `extended` are automatic** and only samples were read. For the source's own links alone, use `link = 'source'`.
- Full table of works and coverage: `sharh/README.md` in the repository.

---

## 9. أمثلة / Examples

### Python: قراءة jsonl.gz

```python
import gzip, json

with gzip.open("jsonl/bukhari.jsonl.gz", "rt", encoding="utf-8") as f:
    for line in f:
        h = json.loads(line)
        print(h["id"], h["kitab"]["title"], h["text"][:60])
        break
```

### SQL: البحث النصي / full-text search

```sql
-- طبّع الاستعلام كما طُبّع text_plain (بلا همزات على الألف، ى→ي، ة→ه)
SELECT h.id, h.kitab_title, snippet(hadiths_fts, 0, '[', ']', '…', 12) AS hit
FROM hadiths_fts JOIN hadiths h ON h.rowid = hadiths_fts.rowid
WHERE hadiths_fts MATCH 'انما الاعمال بالنيات'
ORDER BY h.rowid;

-- عبارة متصلة / exact phrase, matn only
SELECT h.id FROM hadiths_fts JOIN hadiths h ON h.rowid = hadiths_fts.rowid
WHERE hadiths_fts MATCH 'matn_plain : "الدين النصيحه"';

-- أحاديث راوٍ معيّن / hadiths of a narrator
SELECT hadith_id, position FROM hadith_narrators WHERE narrator_id = 2478;

-- أسانيد أبي داود بتراجم رواتها / a chain of Abu Dawud with its narrators
SELECT l.position, l.name, n.name_vowelled, n.grade, l.method
FROM narrator_links l LEFT JOIN narrators n ON n.id = l.narrator_id AND n.collection = 'abudawud'
WHERE l.hadith_id = 'abudawud:1' ORDER BY l.position;

-- المتفق عليه مما في البخاري / agreed upon
SELECT h.id FROM hadiths h JOIN hadith_books b ON b.hadith_id = h.id
WHERE h.collection = 'bukhari' AND b.agreed_upon = 1;

-- ما ضعّفه الألباني في سنن أبي داود / graded weak by al-Albani
SELECT hadith_id, text FROM gradings
WHERE scholar = 'albani' AND hadith = 'daif' AND hadith_id LIKE 'abudawud:%';

-- شرح حديث / commentaries on a hadith
SELECT w.title, w.author, s.attribution, s.text
FROM sharh_hadiths l JOIN sharh s ON s.id = l.sharh_id JOIN sharh_works w ON w.key = s.work
WHERE l.hadith_id = 'bukhari:1';

-- ما اختلفت فيه كتب الألباني وعُرف حكمه الأخير / al-Albani's last ruling where his books disagree
SELECT hadith_id, json_extract(final, '$.verdict'), json_extract(final, '$.basis'), ref FROM gradings WHERE final IS NOT NULL;

-- كل ما قيل في الحكم على حديث / every ruling on a hadith
SELECT scholar, text, ref, differs FROM gradings WHERE hadith_id = 'tirmidhi:3';

-- عدد الأحاديث في كل كتاب / counts
SELECT key, name_ar, hadith_count FROM collections ORDER BY ord;
```

### Python + SQLite

```python
import sqlite3
db = sqlite3.connect("open-hadith-data.sqlite")
for (hid,) in db.execute("SELECT h.id FROM hadiths_fts JOIN hadiths h ON h.rowid=hadiths_fts.rowid "
                         "WHERE hadiths_fts MATCH ? LIMIT 5", ("الدين النصيحه",)):
    print(hid)
```

---

## 10. النسبة / Citation

> open-hadith-data by samt-qa — https://github.com/samt-qa/open-hadith-data — CC BY 4.0
