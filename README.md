<div align="center">

# open-hadith-data

**Verified Arabic hadith texts — the Nine Books and 18 further collections — extracted to structured JSON and cross-checked against independent editions.**

<p dir="rtl">نصوص كتب الحديث بالعربية في صيغة JSON منظَّمة، كلٌّ منها مقابَل بطبعة أخرى مستقلة، وكل تصحيح موثَّق بشهوده.</p>

[![Code: MIT](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey.svg)](LICENSE-DATA.md)
![Collections](https://img.shields.io/badge/collections-27-green.svg)
![Hadith](https://img.shields.io/badge/hadith-256%2C000-green.svg)
![Documented fixes](https://img.shields.io/badge/source%20fixes-2820-orange.svg)

[الكتب](#الكتب--collections) · [بنية السجل](#بنية-السجل--record-format) · [البناء](#البناء--build) · [المساهمة](CONTRIBUTING.md) · [الرخصة](#الرخصة--license)

</div>

---

## ما الذي يميّزه / What makes it different

- **مقابلة بالشواهد / Witness collation:** كل كتاب يُستخرج من طبعة أساس، ثم يُقابَل حرفًا بحرف بطبعة ثانية مستقلة. وللكتب الستة شاهد ثالث هو [fawazahmed0/hadith-api](https://github.com/fawazahmed0/hadith-api). كل فرق يدخل طابور مراجعة، ولا يُصحَّح شيء آليًّا.
- **تصحيحات موثَّقة / Documented corrections:** عيوب المصدر الثابتة تُصلَح من ملف واحد هو [`decisions/source-fixes.json`](decisions/source-fixes.json). لكل إصلاح النص قبله وبعده، والشهود، والقرار. والسجل المصحَّح يحمل حقل `corrections`.
- **قابل لإعادة البناء / Reproducible:** المخرجات كلها تُولَّد بالسكربتات (`make <book>`)، وفحص الانحدار يطابق بصمات 57 ملفًا من المخرجات (`make test`).
- **الفصل بين النص وما حوله / Text kept separate:** حواشي المحققين في `notes`، وأحكامهم في `grades.<المحقق>`، ولا يدخل شيء منها في `text`.

- **الحديث في الكتب الأخرى / Cross-book links:** في [`links/`](links/README.md) ربط الحديث الواحد بين الكتب التسعة، ومنه المتفق عليه. الربط آلي، ومقاييسه منشورة.
- **أحكام العلماء / Attributed gradings:** في [`gradings/`](gradings/README.md) نحو 161 ألف حكم على نحو 115 ألف حديث، من المتقدمين والمعاصرين. كل حكم منسوب إلى صاحبه إن ذُكر، وحكم الإسناد مفصول عن حكم الحديث.
- **الشروح / Commentaries:** في [`sharh/`](sharh/README.md) شروح تسعة كتب، مربوطة بالأحاديث، لنحو 50 ألف حديث. منها «فتح الباري» و«المنهاج» للنووي و«عون المعبود» و«تحفة الأحوذي». **لا تشملها رخصة المشروع.**
- **معجم الرواة / Narrators:** في [`vowels/names/`](vowels/names/README.md) رواة البخاري ومسلم والترمذي والنسائي والموطأ وأبي داود وابن ماجه والدارمي ومسند أحمد بأسماء مشكولة وتراجم منظَّمة.
- **الخلاف / Disputes:** في [`disputes/`](disputes/README.md) مواضع فيها قول آخر في اللفظ أو الضبط أو تعيين الراوي، ولكل منها حاشية جاهزة للعرض. وأكثرها لم يُراجع. وعلامة المراجَع `reviewed`، ومنه نحو 7 آلاف وجه في الضبط من كتب الشروح بمصادرها.
- **تخريج وموضوعات / Takhrij and subjects:** في [`external/`](external/README.md) محتوى من قاعدة بيانات خارجية: الشروح والأحكام في أصلها، والتخريج والموضوعات والغريب، ومعه نص الكتب التسعة كما فيها، منفصل عن نصوصنا. **لا تشمله رخصة المشروع.**
- **بطاقات الرواة / Narrator cards:** في [`external/narrator-cards.jsonl.gz`](external/README.md) بطاقة لكل راوٍ: ترجمته، وأقوال العلماء فيه، ومصادرها، وشيوخه وتلاميذه في الكتب التسعة. **لا تشملها رخصة المشروع.**
- **التشكيل / Vowelling:** في [`vowels/bukhari.jsonl`](vowels/bukhari.jsonl) و[`vowels/muslim.jsonl`](vowels/muslim.jsonl) و[`vowels/abudawud.jsonl`](vowels/abudawud.jsonl) و[`vowels/tirmidhi.jsonl`](vowels/tirmidhi.jsonl) و[`vowels/nasai.jsonl`](vowels/nasai.jsonl) و[`vowels/ibnmajah.jsonl`](vowels/ibnmajah.jsonl) الكتب الستة مشكولة كاملة: صحيحا البخاري ومسلم وسنن أبي داود وجامع الترمذي وسنن النسائي وسنن ابن ماجه، ومعها موطأ مالك في [`vowels/malik.jsonl`](vowels/malik.jsonl) وسنن الدارمي في [`vowels/darimi.jsonl`](vowels/darimi.jsonl) ومسند أحمد في [`vowels/ahmad.jsonl`](vowels/ahmad.jsonl)، وبه تمت الكتب التسعة. تشكيل آلي قوبل بكتب الشروح والضبط، ثم [اعتمده مالك المشروع](Docs/changes/2026-12-30-vowels-approved.md) في 2026-12-30، ولا يُنسب إلى طبعة مطبوعة. وتشكيل الآيات من المصحف (تنزيل). التفصيل: [البخاري](Docs/changes/2026-12-22-vowels-bukhari.md) و[مسلم](Docs/changes/2026-12-22-vowels-muslim.md) و[أبو داود](Docs/changes/2026-12-22-vowels-abudawud.md) و[الترمذي](Docs/changes/2026-12-22-vowels-tirmidhi.md) و[النسائي](Docs/changes/2026-12-22-vowels-nasai.md) و[ابن ماجه](Docs/changes/2026-12-24-vowels-ibnmajah.md) و[الموطأ](Docs/changes/2026-12-24-vowels-malik.md) و[الدارمي](Docs/changes/2026-12-24-vowels-darimi.md) و[المسند](Docs/changes/2026-12-24-vowels-ahmad.md).

## الكتب / Collections

| المفتاح | الكتاب | الأحاديث |
|---|---|---:|
| `bukhari` | صحيح البخاري | 7,484 |
| `muslim` | صحيح مسلم | 7,734 |
| `abudawud` | سنن أبي داود | 5,274 |
| `tirmidhi` | سنن الترمذي | 4,345 |
| `nasai` | سنن النسائي (المجتبى) | 5,769 |
| `ibnmajah` | سنن ابن ماجه | 4,341 |
| `malik` | موطأ مالك | 1,903 |
| `darimi` | مسند الدارمي | 3,545 |
| `ahmad` | مسند أحمد | 27,817 |
| `tabaranikabir` / `tabaraniawsat` / `tabaranisaghir` | معاجم الطبراني | 23,189 / 9,532 / 1,198 |
| `tayalisi` | مسند الطيالسي | 2,891 |
| `humaydi` | مسند الحميدي | 1,334 |
| `ibnjarud` | المنتقى لابن الجارود | 1,199 |
| `adabmufrad` | الأدب المفرد | 1,324 |
| `tahawi` | شرح معاني الآثار | 7,434 |
| `nasaikubra` | السنن الكبرى للنسائي | 11,972 |
| `ibnabishaybah` | مصنف ابن أبي شيبة | 40,758 |
| `hakim` | المستدرك على الصحيحين | 9,150 |
| `daraqutni` | سنن الدارقطني | 4,855 |
| `ibnkhuzaymah` | صحيح ابن خزيمة | 3,071 |
| `ibnhibban` | صحيح ابن حبان | 7,491 |
| `abdurrazzaq` | مصنف عبد الرزاق | 21,670 |
| `bayhaqi` | السنن الكبرى للبيهقي | 21,846 |
| `abuyala` | مسند أبي يعلى | 7,568 |
| `bazzar` | مسند البزار | 11,357 |

الطبعة المعتمدة لكل كتاب وشاهده في [`Docs/hadith-pilot-spec.md`](Docs/hadith-pilot-spec.md) (القسم 13.3)، وتقرير كل كتاب في [`reports/`](reports/).

## التنزيل / Download

حمّل آخر إصدار من صفحة [Releases](../../releases). فيه:

- `jsonl/<book>.jsonl.gz`: سجل لكل حديث، ومعه السند والمتن مفصولين، وأرقامه في الترقيمات الأخرى.
- `open-hadith-data.sqlite`: قاعدة جاهزة للتطبيقات، فيها بحث نصي عربي (FTS5).
- `csv/<book>.csv.gz`: للتحليل في الجداول.
- `extras/<book>.jsonl.gz`: المعلقات والأقوال التي لا تُعدّ أحاديث مستقلة.
- `sharh/<book>.jsonl.gz`: شروح تسعة كتب، من الإصدار 0.10.0. ولا تشملها رخصة المشروع.
- `external.zip`: حزمة منفصلة فيها الشروح والتخريج والأقوال، ومن 0.8.0 نص الكتب التسعة بتشكيله من القاعدة الخارجية، ومن 0.9.0 بطاقات الرواة. لا تشملها رخصة المشروع.

دليل الحقول والأمثلة في [`Docs/DATA.md`](Docs/DATA.md). نص الإصدار (`text`) بلا تشكيل، وبلا حواشي المحققين. ومن الإصدار 0.13.0 للكتب التسعة نص مشكول من عمل المشروع في حقل مستقل، `text_vowelled`. وفيه من الإصدار 0.2.0 الروابط بين الكتب، والأحكام منسوبة إلى أصحابها، ومعجم رواة البخاري. وزاد الإصدار 0.4.0 معاجم رواة مسلم وأبي داود والترمذي والنسائي والموطأ، وربط أسانيد أبي داود والموطأ برواتها. وزاد الإصدار 0.5.0 معجمي ابن ماجه والدارمي وربط أسانيدهما، وأكمل أسماء كانت ناقصة في ربط أبي داود والموطأ. وزاد الإصدار 0.6.0 معجم مسند أحمد وربط أسانيده، وصحّح رواة التبسوا بأسمائهم في سنن أبي داود وابن ماجه. وصحّح الإصدار 0.6.1 أخطاء أخرى في تعيين الرواة وستة نصوص في مسند أحمد وسنن الدارمي. وزاد الإصدار 0.7.0 ثلاثين حديثًا، وحقل الخلاف، والمعلقات والأقوال في `extras/`، ووحّد رسم المئات و«الزنا»، وصحّح 60 موضعًا. ووحّد الإصدار 0.8.0 الرسم في بقية الكتب. وقابل الإصدار 0.9.0 معرّفات الرواة بصفحاتهم في الشاملة وصحّح ما ثبت. ووحّد الإصدار 0.9.1 رسم «بن» و«ابن»، وفصل 17 حديثًا كانت داخل غيرها، وصحّح حدود المتن وأحكامًا وأسماء رواة. وأدخل الإصدار 0.10.0 الشروح في الحزمة الأساسية، وزاد الأحكام من 88 ألفًا إلى 139 ألفًا. وزاد الإصدار 0.11.0 نحو 4,600 حديث كانت ناقصة، أكثرها من طبعات أخرى مبيَّنة في كل سجل، وأحكام الألباني من كتبه، فصارت الأحكام 161 ألفًا. وصحّح الإصدار 0.11.1 ما ظهر خطؤه في 137 موضعًا من الأحاديث المأخوذة من طبعات أخرى. وقابل الإصدار 0.11.2 أكثر تلك المواضع بالمطبوع المصوّر وصحّح 14 موضعًا أخرى، وعلّم الحكم الأخير للألباني في 96 حديثًا اختلفت فيها كتبه. وأكملها الإصدار 0.11.3 إلى 149 حديثًا، وصحّح سبعة أحكام كانت على غير حديثها. ثم الإصدار 0.11.4 إلى 201 حديث، ونقل أحكام 13 حديثًا في سنن أبي داود إلى أحاديثها. وصحّح الإصدار 0.12.0 همزات وحروفًا في 102 حديث من الكتب التسعة، وزاد أوجه الضبط في حقل الخلاف إلى 25,786 وجهًا، منها 7,207 منسوبة إلى كتاب. وزادها الإصدار 0.12.1 إلى 25,853 وجهًا، والإصدار 0.12.2 إلى 26,840، ولم يغيّرا نصًّا. وزاد الإصدار 0.13.0 النص المشكول للكتب التسعة: 68,201 حديث.

## بنية السجل / Record format

سطر JSON لكل سجل (`text/<key>/<key>.jsonl`):

```json
{
  "seq": 9,
  "type": "hadith",
  "collection": "bayhaqi",
  "source": {"shamela": 148486, "entry": 184},
  "numbers": {"printed": [1]},
  "kitab": {"n": 1, "title": "كتاب الطهارة"},
  "bab": {"n": 1, "title": "باب التطهر بماء البحر"},
  "loc": [{"juz": 1, "page": 9}],
  "text": "…",
  "notes": ["…"],
  "grades": {"…": "…"},
  "corrections": []
}
```

قيم `type`: `hadith` و`kitab` و`bab` و`other`. وحقول إضافية بحسب الكتاب، مثل `numbers.printed_as` للرقم المطبوع خطأً، و`sharh` و`meter` و`colophon`.

## البناء / Build

```bash
python scripts/fetch_turath.py core     # تنزيل طبعات الكتب
make bukhari                            # استخراج كتاب ومقابلته
make additions                          # كتب الزيادات
make test                               # فحص الانحدار
```

يحتاج Python 3 و`make` وbash. ملفات المصدر الخام لا تُحفظ في المستودع؛ تُنزَّل بالسكربتات، وبصماتها في [`PROVENANCE.md`](PROVENANCE.md).

## المصادر والحقوق / Sources & rights

- النصوص مأخوذة من [المكتبة الشاملة](https://shamela.ws) عبر [تراث](https://app.turath.io). المصادر كلها مسجّلة في [`PROVENANCE.md`](PROVENANCE.md).
- **متون الأحاديث** ملك عام.
- **أحكام العلماء** منسوبة إليهم في `gradings/`.
- **حواشي المحققين** (`notes`) **وتشكيل الطبعات وترقيمها** من عمل أصحابها، ولهم حقوقهم. لذلك لا يُنشر ملف بيانات قبل فصل نسخة نشر خالية منها.

## الرخصة / License

- **الكود** (`scripts/`، `tests/`، `Makefile`): رخصة [MIT](LICENSE).
- **البيانات والقرارات والتوثيق:** رخصة [CC BY 4.0](LICENSE-DATA.md). استعملها كما شئت بشرط ذكر المشروع.
- **`external/`** (الشروح والتخريج والأقوال): من قاعدة بيانات خارجية، ولا تشمله الرخصة.
- **الشروح والأحكام في الحزمة الأساسية** (`sharh/` و`gradings/`): لا تشملها الرخصة.
- **متون الأحاديث:** ملك عام. **وعمل المحققين المعاصرين:** حقٌّ لأصحابه. التفصيل في [`LICENSE-DATA.md`](LICENSE-DATA.md).

للاستشهاد بالمشروع انظر [`CITATION.cff`](CITATION.cff). وللإبلاغ عن خطأ في نص استعمل [قالب البلاغ](../../issues/new/choose).


## ☕ ادعم المشروع / Support the project

إذا أفادك هذا المشروع، يمكنك دعم تطويره عبر PayPal.
If this project helps you, you can support its development via PayPal.

[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?logo=paypal&logoColor=white)](https://paypal.me/SamtSoftware)

👉 https://paypal.me/SamtSoftware
