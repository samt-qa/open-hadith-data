<div align="center">

# open-hadith-data

**Arabic hadith texts from 27 collections, the Nine Books among them, as structured JSON and SQLite, reviewed by the Samt team, with every correction documented.**

<p dir="rtl">نصوص 27 كتابًا من كتب الحديث، منها الكتب التسعة، في صيغة JSON وSQLite، بمراجعة فريق سمت، وكل تصحيح موثَّق.</p>

[![Data: CC BY 4.0](https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey.svg)](LICENSE-DATA.md)
[![Code: MIT](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)
![Collections](https://img.shields.io/badge/collections-27-green.svg)
![Hadith](https://img.shields.io/badge/hadith-256%2C000-green.svg)
![Documented fixes](https://img.shields.io/badge/source%20fixes-2820-orange.svg)

[العربية](#العربية) · [English](#english) · [جرّبه / Try it](#try) · [أسئلة المطورين / FAQ](Docs/FAQ.md) · [دليل الحقول / Data guide](Docs/DATA.md) · [التنزيل / Download](https://github.com/samt-qa/open-hadith-data/releases/latest)

</div>

---

<a id="try"></a>
## جرّبه الآن / Try it

ثلاثون سجلًا بلا تنزيل الحزمة / thirty records, without downloading the bundle ([`samples/`](samples/README.md)):

```python
import json, urllib.request

url = "https://raw.githubusercontent.com/samt-qa/open-hadith-data/main/samples/sample.jsonl"
for line in urllib.request.urlopen(url):
    h = json.loads(line)
    print(h["id"], h["text"][:60])
```

سجل حديث، مختصرًا / one record, shortened:

```json
{
  "id": "bukhari:1",
  "collection": "bukhari",
  "number": 1,
  "numbers": {"printed": [1]},
  "kitab": {"n": 1, "title": "بدء الوحي"},
  "bab": {"n": 0, "title": null},
  "loc": [{"juz": 1, "page": 6}],
  "edition": {"shamela_id": 1681, "name": "صحيح البخاري - ط السلطانية (مصوّرة طوق النجاة)"},
  "text": "حدثنا الحميدي عبد الله بن الزبير ، قال: حدثنا …",
  "text_vowelled": "حَدَّثَنَا الْحُمَيْدِيُّ عَبْدُ اللَّهِ بْنُ الزُّبَيْرِ ، قَالَ: حَدَّثَنَا …",
  "isnad": "حدثنا الحميدي عبد الله بن الزبير ، قال: حدثنا …",
  "matn": "«إنما الأعمال بالنيات، وإنما لكل امرئ ما …",
  "matn_confidence": "high",
  "companion": {"id": 4677, "name": "عمر بن الخطاب"},
  "narrators": [{"id": 3654, "name": "الحميدي عبد الله بن الزبير"}],
  "refs": {"fawazahmed0": 1, "shamela-735": 1},
  "links": {"books": ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "ahmad"], "agreed_upon": true}
}
```

الحقول كلها / all fields: [`Docs/DATA.md`](Docs/DATA.md).

---

## العربية

<div dir="rtl">

### كيف أُعدّ

1. **المصدر:** أُخذت الكتب من [المكتبة الشاملة](https://shamela.ws)، من ملفات epub ومن ملفات [تراث](https://app.turath.io).
2. **التحويل:** حُوّلت إلى JSON منظَّم: كتاب، وباب، وحديث، ورقم، وجزء وصفحة.
3. **المراجعة:** راجع فريق سمت الكتب الـ27 كلها ودقّقها على طبعاتها. ومعها مقابلة آلية بطبعة ثانية مستقلة في 18 كتابًا ([جدول الطبعات](Docs/FAQ.md#editions)).
4. **التصحيح:** صحّح الفريق مواضع من نصوص الأحاديث، وهي موثَّقة في [`decisions/source-fixes.json`](decisions/source-fixes.json)، وفي حقل `corrections` مع الحديث.
5. **الشروح والأحكام:** راجعها فريق سمت.

> **المراجعة مستمرة.** ما زلنا نراجع المزيد من الأحاديث، ونتوقع وجود أخطاء أخرى لم تُكتشف بعد. وسنحدّث الإصدارات باستمرار، فخذ دائمًا [آخر إصدار](https://github.com/samt-qa/open-hadith-data/releases/latest)، و[أبلغنا](../../issues/new/choose) بما تجده.

### ما فيه

- **النص:** من طبعة معتمدة لكل كتاب.
- **التشكيل:** الكتب التسعة مشكولة في حقل مستقل، `text_vowelled`. والحقل `text` بلا تشكيل.
- **السند والمتن:** مفصولان، ومع كل فصل درجة الثقة فيه.
- **الأحكام:** نحو 161 ألف حكم، [كل حكم منسوب إلى صاحبه](gradings/README.md) إن ذُكر.
- **الشروح:** [شروح تسعة كتب](sharh/README.md) مربوطة بنحو 50 ألف حديث، منها «فتح الباري» وشرح النووي.
- **الرواة:** [معاجم رواة الكتب التسعة](vowels/names/README.md) بتراجمهم.
- **الروابط:** [الحديث الواحد في الكتب التسعة](links/README.md)، ومنه المتفق عليه. والربط آلي.
- **الخلاف:** [مواضع فيها قول آخر](disputes/README.md) في اللفظ أو الضبط أو الراوي. وأكثرها لم يُراجع.

### التنزيل

من [آخر إصدار](https://github.com/samt-qa/open-hadith-data/releases/latest)، في ملف واحد حجمه نحو 330 ميجابايت:

| في الحزمة | لماذا |
|---|---|
| `open-hadith-data.sqlite` | للتطبيقات. فيها كل شيء ومعه البحث النصي. حجمها بعد الفك نحو 1.1 جيجابايت |
| `jsonl/<book>.jsonl.gz` | ملف لكل كتاب، بكل الحقول |
| `csv/<book>.csv.gz` | للجداول، بلا النص المشكول |
| `sharh/` و`narrators/` و`extras/` | الشروح، والرواة، والمعلقات والأقوال |

### قبل أن تبدأ

1. **المفتاح هو `id`، لا رقم الحديث.** الرقم المطبوع يتكرر في صحيح مسلم وغيره.
2. **طبّع عبارة البحث.** البحث بـ«إنما الأعمال» لا يجد شيئًا، وبـ«انما الاعمال» يجد. [الطريقة هنا](Docs/FAQ.md#search).
3. **اعرض `text`.** الفصل بين السند والمتن أكثره آلي، فانظر `matn_confidence` قبل الاعتماد عليه.
4. **غياب الحكم ليس تضعيفًا.** أكثر أحاديث البخاري ومسلم بلا حكم في البيانات. [السبب هنا](Docs/FAQ.md#no-grading).

بقية الأسئلة، ومنها الاستعمال التجاري وأرقام الأحاديث: [أسئلة المطورين](Docs/FAQ.md). وما تغيّر في كل إصدار: [سجل الإصدارات](Docs/CHANGELOG.md).

### الرخصة

| ماذا | الرخصة |
|---|---|
| متون الأحاديث وأسانيدها | ملك عام |
| عمل المشروع: البنية، والتصحيحات، والتشكيل، والروابط، ومعجم الرواة | [CC BY 4.0](LICENSE-DATA.md): استعمله ولو تجاريًّا، واذكر المشروع |
| الكود | [MIT](LICENSE) |
| الأحكام، والشروح، وترقيم الطبعات | **لا تشملها رخصة المشروع.** اقرأ [`LICENSE-DATA.md`](LICENSE-DATA.md) |

صيغة النسبة: `open-hadith-data by samt-qa — https://github.com/samt-qa/open-hadith-data — CC BY 4.0`

### المصادر

طبعة كل كتاب وشاهده في [`Docs/hadith-pilot-spec.md`](Docs/hadith-pilot-spec.md) (القسم 13.3)، وبيانات الطبعات وحقوقها في [`PROVENANCE.md`](PROVENANCE.md)، وتقرير كل كتاب في [`reports/`](reports/). وحواشي المحققين وتشكيل الطبعات لا تُنشر في الإصدارات.

### المشاركة والبناء

- **وجدت خطأ في نص؟** افتح بلاغًا من [القالب](../../issues/new/choose) ومعه الدليل. والتفصيل في [`CONTRIBUTING.md`](CONTRIBUTING.md).
- **لا تحتاج إلى البناء لتستعمل البيانات.** ومن أراد إعادة بنائها احتاج إلى Python 3 و`make` وbash، وإلى تنزيل ملفات المصدر أولًا:

```bash
python scripts/fetch_turath.py core     # تنزيل طبعات الكتب
make bukhari                            # استخراج كتاب ومقابلته
make additions                          # كتب الزيادات
make test                               # الفحوص، بعد بناء الكتب
```

</div>

---

## English

### How it was made

1. **Source:** the books were taken from [al-Maktaba al-Shamela](https://shamela.ws), as epub files and through [turath](https://app.turath.io).
2. **Conversion:** they were converted to structured JSON: book, chapter, hadith, number, volume and page.
3. **Review:** the Samt team reviewed all 27 collections and checked them against their editions. 18 of them were also compared by script with a second, independent edition ([table of editions](Docs/FAQ.md#editions)).
4. **Correction:** the team corrected some hadith texts. Each correction is documented in [`decisions/source-fixes.json`](decisions/source-fixes.json) and in the record's `corrections` field.
5. **Commentaries and rulings** were reviewed by the Samt team.

> **The review is ongoing.** We are still reviewing more hadiths and expect that there are errors not yet found. We will keep publishing updated releases, so always use the [latest one](https://github.com/samt-qa/open-hadith-data/releases/latest), and please [report](../../issues/new/choose) anything you find.

### What is inside

- **Text:** one base edition per collection.
- **Vowelling:** the Nine Books are fully vowelled in a separate field, `text_vowelled`. `text` itself is unvowelled.
- **Isnad and matn** are split, each with a confidence level.
- **Rulings:** about 161,000, [each attributed to its scholar](gradings/README.md) where the source names one.
- **Commentaries:** [works on nine books](sharh/README.md), linked to about 50,000 hadiths, including Fath al-Bari and al-Nawawi on Muslim.
- **Narrators:** [dictionaries for the Nine Books](vowels/names/README.md), with biographies.
- **Cross-book links:** [the same hadith across the Nine Books](links/README.md), including those agreed upon by al-Bukhari and Muslim. These links are automatic.
- **Disputes:** [places where another reading, vowelling or narrator has been proposed](disputes/README.md). Most have not been reviewed.

Everything is in Arabic. There is no translation.

### Download

One file of about 330 MB from the [latest release](https://github.com/samt-qa/open-hadith-data/releases/latest):

| In the bundle | Use it for |
|---|---|
| `open-hadith-data.sqlite` | apps: everything, with full-text search. About 1.1 GB unpacked |
| `jsonl/<book>.jsonl.gz` | one file per collection, all fields |
| `csv/<book>.csv.gz` | spreadsheets, without the vowelled text |
| `sharh/`, `narrators/`, `extras/` | commentaries, narrators, and reports that are not counted hadiths |

### Before you start

1. **Use `id` as the key, not the hadith number.** Printed numbers repeat in Sahih Muslim and some other books.
2. **Normalise search queries.** «إنما الأعمال» finds nothing; «انما الاعمال» does. [How to](Docs/FAQ.md#search).
3. **Display `text`.** The isnad/matn split is mostly automatic, so check `matn_confidence` before relying on it.
4. **No ruling does not mean weak.** Most hadiths of al-Bukhari and Muslim carry no ruling in the data. [Why](Docs/FAQ.md#no-grading).

More answers, including commercial use and hadith numbers: [developer FAQ](Docs/FAQ.md). Changes in each release: [changelog](Docs/CHANGELOG.md).

### License

| What | License |
|---|---|
| Hadith texts and chains | public domain |
| This project's work: structure, corrections, vowelling, links, narrator dictionaries | [CC BY 4.0](LICENSE-DATA.md): use it, commercially too, and credit the project |
| Code | [MIT](LICENSE) |
| Rulings, commentaries, editions' numbering | **not covered by the project licence**; see [`LICENSE-DATA.md`](LICENSE-DATA.md) |

Credit line: `open-hadith-data by samt-qa — https://github.com/samt-qa/open-hadith-data — CC BY 4.0`

### Sources, errors and building

- Editions and their rights are in [`PROVENANCE.md`](PROVENANCE.md). Modern editors' footnotes and vowelling are not published in the releases.
- Found a text error? [Open an issue](../../issues/new/choose) with your evidence. See [`CONTRIBUTING.md`](CONTRIBUTING.md).
- You do not need to build anything to use the data. To rebuild it, follow the commands in the Arabic section above.
- To cite the dataset, see [`CITATION.cff`](CITATION.cff).

---

## الكتب / Collections

| المفتاح / Key | الكتاب | Collection | الأحاديث / Hadiths |
|---|---|---|---:|
| `bukhari` | صحيح البخاري | Sahih al-Bukhari | 7,484 |
| `muslim` | صحيح مسلم | Sahih Muslim | 7,734 |
| `abudawud` | سنن أبي داود | Sunan Abi Dawud | 5,274 |
| `tirmidhi` | سنن الترمذي | Sunan al-Tirmidhi | 4,345 |
| `nasai` | سنن النسائي (المجتبى) | Sunan al-Nasa'i (al-Mujtaba) | 5,769 |
| `ibnmajah` | سنن ابن ماجه | Sunan Ibn Majah | 4,341 |
| `malik` | موطأ مالك | Muwatta Malik | 1,903 |
| `darimi` | مسند الدارمي | Musnad al-Darimi | 3,545 |
| `ahmad` | مسند أحمد | Musnad Ahmad | 27,817 |
| `tabaranikabir` | المعجم الكبير للطبراني | al-Mu'jam al-Kabir, al-Tabarani | 23,189 |
| `tabaraniawsat` | المعجم الأوسط للطبراني | al-Mu'jam al-Awsat, al-Tabarani | 9,532 |
| `tabaranisaghir` | المعجم الصغير للطبراني | al-Mu'jam al-Saghir, al-Tabarani | 1,198 |
| `tayalisi` | مسند الطيالسي | Musnad al-Tayalisi | 2,891 |
| `humaydi` | مسند الحميدي | Musnad al-Humaydi | 1,334 |
| `ibnjarud` | المنتقى لابن الجارود | al-Muntaqa, Ibn al-Jarud | 1,199 |
| `adabmufrad` | الأدب المفرد | al-Adab al-Mufrad | 1,324 |
| `tahawi` | شرح معاني الآثار | Sharh Ma'ani al-Athar, al-Tahawi | 7,434 |
| `nasaikubra` | السنن الكبرى للنسائي | al-Sunan al-Kubra, al-Nasa'i | 11,972 |
| `ibnabishaybah` | مصنف ابن أبي شيبة | Musannaf Ibn Abi Shaybah | 40,758 |
| `hakim` | المستدرك على الصحيحين | al-Mustadrak, al-Hakim | 9,150 |
| `daraqutni` | سنن الدارقطني | Sunan al-Daraqutni | 4,855 |
| `ibnkhuzaymah` | صحيح ابن خزيمة | Sahih Ibn Khuzaymah | 3,071 |
| `ibnhibban` | صحيح ابن حبان | Sahih Ibn Hibban | 7,491 |
| `abdurrazzaq` | مصنف عبد الرزاق | Musannaf Abd al-Razzaq | 21,670 |
| `bayhaqi` | السنن الكبرى للبيهقي | al-Sunan al-Kubra, al-Bayhaqi | 21,846 |
| `abuyala` | مسند أبي يعلى | Musnad Abi Ya'la | 7,568 |
| `bazzar` | مسند البزار | Musnad al-Bazzar | 11,357 |

---

## ☕ ادعم المشروع / Support the project

إذا أفادك هذا المشروع، يمكنك دعم تطويره عبر PayPal.
If this project helps you, you can support its development via PayPal.

[![PayPal](https://img.shields.io/badge/PayPal-Support-00457C?logo=paypal&logoColor=white)](https://paypal.me/SamtSoftware)

👉 https://paypal.me/SamtSoftware
