# أسئلة المطورين / Developer FAQ

العربية أولًا، ثم [English](#english). والحقول كلها في [`DATA.md`](DATA.md).

<div dir="rtl">

## الرخصة والاستعمال

<a id="commercial"></a>
### هل أستعمله في تطبيق تجاري، أو بلا إنترنت؟

نعم، لمتون الأحاديث ولعمل المشروع. المتون ملك عام، وعمل المشروع برخصة [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)، وهي تسمح بالاستعمال التجاري وبتوزيع البيانات داخل التطبيق. لا تحتاج إلى إذن خاص منا. والشرط أن تذكر المشروع، وتضع رابط الرخصة، وتبيّن ما غيّرته.

ولا يشمل ذلك الأحكام والشروح وترقيم الطبعات، وهي في السؤالين التاليين. ولا تشمل الرخصة أيضًا عمل المحققين في الطبعات الأخرى التي أُخذت منها أحاديث ناقصة. ومنها 655 أثرًا في مصنف عبد الرزاق (`abdurrazzaq:t…`) من طبعة عليها عبارة تمنع الاقتباس بلا إذن خطي. التفصيل في [`LICENSE-DATA.md`](../LICENSE-DATA.md).

<a id="numbers"></a>
### هل أعرض رقم الحديث؟

لا تمنح رخصة المشروع حقًّا في ترقيم الطبعات، والحقل `id` مبني على الرقم المطبوع في الطبعة المعتمدة. فلا نستطيع أن نعطيك إذنًا في الترقيم نيابة عن أصحابه. واسم كل طبعة وناشرها في [`PROVENANCE.md`](../PROVENANCE.md).

<a id="rulings"></a>
### هل أعرض الأحكام والشروح؟

هي في الحزمة، وراجعها فريق سمت، لكن **لا تشملها رخصة المشروع**، فلا نمنحك فيها إذنًا. الأحكام منقولة منسوبة إلى أصحابها، والشروح أكثرها من قاعدة بيانات قدّمها مالك المشروع. فإن عرضتها فاذكر صاحب كل حكم وشرح. وإن أردت البيانات المشمولة بالرخصة وحدها، فاترك الحقل `gradings` والمجلد `sharh/` والجداول `gradings` و`sharh` و`sharh_works` و`sharh_hadiths`.

### ما صيغة النسبة؟

`open-hadith-data by samt-qa — https://github.com/samt-qa/open-hadith-data — CC BY 4.0`

تكفي في صفحة «عن التطبيق» أو «المصادر». ويحسن أن تذكر اسم الطبعة، وهو في `edition.name`.

## المراجعة والدقة

<a id="review"></a>
### من أين النصوص؟ ومن راجعها؟

**راجع فريق سمت الكتب الـ27 كلها ودقّقها على طبعاتها**، وراجع الشروح والأحكام كذلك.

أُخذت الكتب من المكتبة الشاملة، من ملفات epub ومن ملفات تراث، وحُوّلت إلى JSON. ثم راجعها الفريق وصحّح مواضع منها. ومع مراجعة الفريق قوبل النص الرقمي آليًّا بنص طبعة ثانية مستقلة في 18 كتابًا، وتقاريرها في [`reports/`](../reports/).

<a id="editions"></a>
| الكتاب | Collection | الطبعة المعتمدة / Base edition | الطبعة الثانية / Second edition |
|---|---|---|---|
| صحيح البخاري | Sahih al-Bukhari | السلطانية، بولاق 1311هـ، مصوّرة دار طوق النجاة | مصطفى ديب البغا، دار ابن كثير، ط5، 1414هـ |
| صحيح مسلم | Sahih Muslim | التركية، دار الطباعة العامرة 1334هـ | محمد فؤاد عبد الباقي، عيسى البابي الحلبي 1374هـ |
| سنن أبي داود | Sunan Abi Dawud | محمد محيي الدين عبد الحميد، المكتبة العصرية | شعيب الأرنؤوط ومحمد كامل قره بللي، الرسالة العالمية 1430هـ |
| سنن الترمذي | Sunan al-Tirmidhi | بشار عواد معروف، دار الغرب الإسلامي 1996م | أحمد شاكر ومحمد فؤاد عبد الباقي وإبراهيم عطوة، مصطفى البابي الحلبي 1395هـ |
| سنن النسائي | Sunan al-Nasa'i | المصرية، المكتبة التجارية الكبرى 1348هـ | محمد رضوان عرقسوسي ومحمد أنس الخن وآخرون، الرسالة العالمية 1439هـ |
| سنن ابن ماجه | Sunan Ibn Majah | محمد فؤاد عبد الباقي، دار إحياء الكتب العربية | شعيب الأرنؤوط وآخرون، الرسالة العالمية 1430هـ |
| موطأ مالك | Muwatta Malik | محمد فؤاد عبد الباقي، دار إحياء التراث العربي | محمد مصطفى الأعظمي، مؤسسة زايد 1425هـ |
| مسند الدارمي | Musnad al-Darimi | حسين سليم أسد، دار المغني | مرزوق بن هياس الزهراني، 1436هـ |
| مسند أحمد | Musnad Ahmad | شعيب الأرنؤوط وآخرون، مؤسسة الرسالة 1421هـ | أحمد شاكر، دار الحديث 1416هـ، في الأحاديث 1–8795 (hadiths 1–8795) |
| الأدب المفرد | al-Adab al-Mufrad | محمد فؤاد عبد الباقي، المطبعة السلفية 1379هـ | سمير الزهيري، مكتبة المعارف 1419هـ |
| شرح معاني الآثار | Sharh Ma'ani al-Athar | محمد سيد جاد الحق ومحمد زهري النجار، عالم الكتب 1414هـ | لطيف الرحمن البهرائجي، دار ابن حزم 1442هـ |
| مصنف ابن أبي شيبة | Musannaf Ibn Abi Shaybah | سعد الشثري، كنوز إشبيليا 1436هـ | كمال الحوت، 1409هـ |
| المستدرك | al-Mustadrak | عادل مرشد وآخرون، الرسالة العالمية 1439هـ | مصطفى عبد القادر عطا، دار الكتب العلمية 1411هـ |
| صحيح ابن خزيمة | Sahih Ibn Khuzaymah | محمد مصطفى الأعظمي، المكتب الإسلامي 1412هـ | الطبعة الثالثة للمحقق نفسه، 1424هـ (third edition, same editor) |
| صحيح ابن حبان | Sahih Ibn Hibban | شعيب الأرنؤوط، مؤسسة الرسالة | محمد علي سونمز وخالص آي دمير، دار ابن حزم 1433هـ |
| مصنف عبد الرزاق | Musannaf Abd al-Razzaq | حبيب الرحمن الأعظمي، المجلس العلمي 1403هـ | دار التأصيل، ط2، 1437هـ |
| السنن الكبرى للبيهقي | al-Sunan al-Kubra, al-Bayhaqi | عبد الله التركي، مركز هجر 1432هـ | محمد عبد القادر عطا، دار الكتب العلمية 1424هـ |
| مسند أبي يعلى | Musnad Abi Ya'la | حسين سليم أسد، دار المأمون 1404هـ | سعيد السناري، دار الحديث 1434هـ |
| المعجم الكبير للطبراني | al-Mu'jam al-Kabir | حمدي السلفي، مكتبة ابن تيمية | — |
| المعجم الأوسط للطبراني | al-Mu'jam al-Awsat | طارق بن عوض الله وعبد المحسن الحسيني، دار الحرمين 1415هـ | — |
| المعجم الصغير للطبراني | al-Mu'jam al-Saghir | محمد شكور، المكتب الإسلامي 1405هـ | — |
| مسند الطيالسي | Musnad al-Tayalisi | محمد بن عبد المحسن التركي، دار هجر 1419هـ | — |
| مسند الحميدي | Musnad al-Humaydi | حسن سليم أسد، دار السقا 1996م | — |
| المنتقى لابن الجارود | al-Muntaqa | أبو إسحاق الحويني، دار التقوى 1428هـ | — |
| السنن الكبرى للنسائي | al-Sunan al-Kubra, al-Nasa'i | حسن عبد المنعم شلبي، مؤسسة الرسالة 1421هـ | — |
| سنن الدارقطني | Sunan al-Daraqutni | شعيب الأرنؤوط وآخرون، مؤسسة الرسالة 1424هـ | — |
| مسند البزار | Musnad al-Bazzar | محفوظ الرحمن زين الله وعادل بن سعد وصبري الشافعي، مكتبة العلوم والحكم | — |

«—»: راجعه فريق سمت على طبعته المعتمدة، وليست فيه مقابلة آلية بطبعة ثانية مستقلة. وبيانات النشر كاملة في [`PROVENANCE.md`](../PROVENANCE.md).

### هل النص خالٍ من الأخطاء؟

لا نقول ذلك. المراجعة مستمرة، ونتوقع وجود أخطاء أخرى لم تُكتشف بعد. وسنحدّث الإصدارات باستمرار، فاجعل تطبيقك قادرًا على تحديث البيانات، وخذ دائمًا آخر إصدار. وما يُصحَّح مذكور في [سجل الإصدارات](CHANGELOG.md) وفي حقل `corrections`. وإن وجدت خطأ فأبلغنا.

### هل التشكيل موثوق؟

`text_vowelled` شُكّل آليًّا، ثم قوبل وصُحّح بكتب الشروح والضبط، ثم اعتمده مالك المشروع. وقيس خطؤه على عينات فكان خطأ واحدًا في 51,853 كلمة. وهو قياس داخلي، لا قياس مراجع مستقل. التفصيل في [`DATA.md`](DATA.md)، القسم 4.

### ما الذي هو آلي فينبغي أن أنتبه له؟

- **فصل السند عن المتن** أكثره آلي. الدرجة في `matn_confidence`، والمرجع دائمًا `text`.
- **الروابط بين الكتب** آلية. وغياب الرابط لا يعني أن الحديث ليس في الكتاب الآخر.
- **ربط الرواة** في أبي داود وابن ماجه والدارمي ومسند أحمد أكثره آلي.
- **تصنيف الأحكام** (`sahih` و`daif` ونحوهما) آلي، والمرجع عبارة العالم في `text`.
- **بعض شروح مسند أحمد** لم تثبت نسبتها إلى كتابها، وعلامتها `attribution = unverified`.

<a id="no-grading"></a>
### لماذا أكثر أحاديث البخاري ومسلم بلا حكم؟

لأن مصادر الأحكام عندنا لا تحكم على أحاديث الصحيحين حديثًا حديثًا. **فغياب الحكم لا يعني الضعف**، لا فيهما ولا في غيرهما. معناه أن مصادرنا ليس فيها حكم على ذلك الحديث. فلا تعرض «بلا حكم» بلون تحذير أو ما يُفهم منه التضعيف.

## البحث والأرقام

<a id="search"></a>
### أبحث عن «إنما الأعمال بالنيات» فلا يظهر شيء

الفهرس مبني على `text_plain`، وهو نص موحَّد الهمزات بلا تشكيل. فوحّد عبارة المستخدم بالطريقة نفسها:

</div>

```python
import re, sqlite3

MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ـ": None})

def normalise(s):
    return " ".join(re.sub("[\u064b-\u0652\u0670]", "", s).translate(MAP).split())

db = sqlite3.connect("open-hadith-data.sqlite")
q = '"' + normalise("إنما الأعمال بالنيات").replace('"', "") + '"'      # عبارة متصلة / exact phrase
for hid, text in db.execute("""SELECT h.id, h.text FROM hadiths_fts JOIN hadiths h ON h.rowid = hadiths_fts.rowid
                               WHERE hadiths_fts MATCH ? LIMIT 20""", (q,)):
    print(hid, text[:60])
```

<div dir="rtl">

### أعرف رقم مسلم المشهور (ترقيم عبد الباقي)، فكيف أجده؟

الطبعة المعتمدة لمسلم غير طبعة عبد الباقي، فالرقم 728 عنده يقابله أربعة أحاديث هنا، أولها `muslim:101.7`:

</div>

```sql
SELECT hadith_id FROM hadith_refs WHERE system = 'abd_al_baqi' AND value = '728';
```

<div dir="rtl">

وفي JSON الرقم في `refs.abd_al_baqi`.

<a id="refs"></a>
### ما معنى `shamela-735` و`fawazahmed0` في `refs`؟

رقم الحديث نفسه في طبعة أو مجموعة أخرى:

- **`shamela-<رقم>`:** رقمه في الطبعة الثانية للكتاب، والعدد معرّفها في الشاملة. واسمها في [`PROVENANCE.md`](../PROVENANCE.md). مثال: `shamela-735` طبعة مصطفى البغا لصحيح البخاري.
- **`fawazahmed0`:** رقمه في [hadith-api](https://github.com/fawazahmed0/hadith-api).
- **`abd_al_baqi`:** رقم مسلم في ترقيم عبد الباقي.
- **ما ينتهي بـ`_merged`:** الطبعتان قسمتا الحديث على وجهين، فالقيمة قائمة أرقام لا رقم واحد.

### هل تتغير المعرّفات بين الإصدارات؟

`id` ثابت. وتغيّر في إصدارين فقط: 0.3.1 (96 معرّفًا في مسند أحمد)، و0.11.0 (حُذفت سبعة مكررة من ابن حبان). والجدول في [سجل الإصدارات](CHANGELOG.md).

### لماذا تكرر الرقم نفسه في مسلم؟

لأن الترقيم في الطبعة المعتمدة يُعاد في كل كتاب. فاجعل المفتاح `id`.

## البيانات

### هل توجد ترجمة؟

لا. كل النصوص بالعربية. وإن أضفت ترجمة، فبيّن للقارئ أنها من عندك، وأبقِ الأصل العربي معها.

### هل أنزّل كتابًا واحدًا فقط؟

الإصدار ملف واحد. فنزّله مرة، ثم خذ منه `jsonl/<book>.jsonl.gz`. وللتجربة قبل التنزيل: [`samples/`](../samples/README.md).

### القاعدة كبيرة على الجوال، فكيف أصغّرها؟

خذ ما تحتاجه وحده. الحقلان `id` و`text` لصحيح البخاري نحو 4.4 ميجابايت قبل الضغط، وللكتب الـ27 كلها نحو 135 ميجابايت.

### كيف آخذ المتن المشكول وحده؟

اقطعه من `text_vowelled` بموضع المتن في `text`، لأن النصين واحد إلا في الحركات:

</div>

```python
import re
MARK = re.compile("[\u064b-\u0652]")

def vowelled(h, part="matn"):                    # "matn" أو / or "isnad"
    start = h["text"].rfind(h[part]) if part == "matn" else h["text"].find(h[part])
    end, n, out = start + len(h[part]), 0, []
    for c in h["text_vowelled"]:
        mark = MARK.match(c)
        if start < n <= end if mark else start <= n < end:
            out.append(c)
        n += not mark
    return "".join(out)
```

<div dir="rtl">

### وجدت أحاديث نصها فارغ

هي 13 رقمًا: 11 في مسند أحمد و2 في المستدرك. ترك محقق الطبعة نصها عمدًا وأبقى الرقم. فتخطّها في العرض.

### هل أحتاج إلى بناء المشروع؟

لا. السكربتات لمن أراد أن يعيد الاستخراج من المصادر. وفحص `make test` يحتاج إلى الكتب مبنية عندك.

## التواصل

- **خطأ في نص:** [قالب البلاغ](../../../issues/new/choose) ومعه الدليل.
- **سؤال لم تجد جوابه هنا:** [افتح بلاغًا](../../../issues/new).
- **لك حق في شيء منشور وتعترض عليه:** افتح بلاغًا، ويُزال.

</div>

---

# English

## License and use

### May I use it in a commercial or offline app?

Yes, for the hadith texts and this project's own work. The texts are in the public domain, and the project's work is under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), which allows commercial use and shipping the data inside your app. You do not need separate permission. Credit the project, link the license, and say what you changed.

This does not include the rulings, the commentaries or the editions' numbering; see the next two questions. Nor does it include the work of editors whose editions supplied missing hadiths. One of them, the source of 655 reports in Musannaf Abd al-Razzaq (`abdurrazzaq:t…`), prints a notice forbidding quotation without written permission. Details: [`LICENSE-DATA.md`](../LICENSE-DATA.md).

### May I display hadith numbers?

The project licence grants no rights over the editions' numbering, and `id` is built from the number printed in the base edition. We cannot give permission on behalf of the editors. Each edition and its publisher are listed in [`PROVENANCE.md`](../PROVENANCE.md).

### May I display the rulings and commentaries?

They are in the bundle and were reviewed by the Samt team, but **the project licence does not cover them**, so we grant no permission for them. Rulings are quoted and attributed to their scholars. Most commentaries come from a database supplied by the project owner. If you show them, name the scholar or author. To keep only licensed data, leave out the `gradings` field, the `sharh/` folder, and the tables `gradings`, `sharh`, `sharh_works` and `sharh_hadiths`.

### How do I credit the project?

`open-hadith-data by samt-qa — https://github.com/samt-qa/open-hadith-data — CC BY 4.0`

One line on an About or Sources page is enough. Naming the edition (`edition.name`) is good practice.

## Review and accuracy

### Where do the texts come from, and who reviewed them?

**The Samt team reviewed all 27 collections and checked them against their editions**, and reviewed the commentaries and rulings as well.

The books were taken from al-Maktaba al-Shamela, as epub files and through turath, and converted to JSON. The team then reviewed them and corrected some texts. Alongside the team's review, the digital text of 18 collections was compared by script with that of a second, independent edition; the reports are in [`reports/`](../reports/).

The base and second edition of each collection are in the [table above](#editions). "—" means the Samt team reviewed it against its base edition, and there was no scripted comparison with an independent second edition. Full publication data: [`PROVENANCE.md`](../PROVENANCE.md).

### Is the text free of errors?

We do not claim that. The review is ongoing, and we expect that there are errors not yet found. We will keep publishing updated releases, so build your app to accept data updates and always use the latest one. Corrections are listed in the [changelog](CHANGELOG.md) and in the `corrections` field. If you find an error, please report it.

### How reliable is the vowelling?

`text_vowelled` was vowelled automatically, compared and corrected using commentaries and reference works, then approved by the project owner. Random samples showed one error in 51,853 words. That was an internal measurement, not one by an independent reviewer. See [`DATA.md`](DATA.md), section 4.

### Which parts are automatic?

- **The isnad/matn split**, mostly. See `matn_confidence`; `text` is always the reference.
- **Cross-book links.** A missing link does not mean the hadith is absent from the other book.
- **Narrator links** in Abu Dawud, Ibn Majah, al-Darimi and Musnad Ahmad, mostly.
- **Ruling categories** (`sahih`, `daif` and so on). The scholar's own words in `text` are the reference.
- Some Musnad Ahmad commentaries could not be confirmed as belonging to the named work. They have `attribution = unverified`.

### Why do most hadiths of al-Bukhari and Muslim have no ruling?

Our sources of rulings do not grade the two Sahihs hadith by hadith. **A missing ruling does not mean weak**, in these books or any other. It means our sources contain no ruling on that hadith. Please do not show it as a warning.

## Search and numbers

### Searching for «إنما الأعمال بالنيات» returns nothing

The index is built on `text_plain`, which has no vowels and unified letter forms. Normalise the user's query the same way, using the [Python code above](#search).

### How do I find a hadith by its well-known Muslim number (Abd al-Baqi)?

Our base edition of Muslim uses different numbers. Look it up in `hadith_refs` with `system = 'abd_al_baqi'`, as in the SQL above, or in `refs.abd_al_baqi` in JSON. Number 728, for example, covers four records here, beginning with `muslim:101.7`.

### What do `shamela-735` and `fawazahmed0` mean in `refs`?

They give the same hadith's number elsewhere:

- **`shamela-<n>`:** its number in the book's second edition, where `n` is that edition's Shamela id. Names are in [`PROVENANCE.md`](../PROVENANCE.md); `shamela-735` is al-Bugha's edition of al-Bukhari.
- **`fawazahmed0`:** its number in [hadith-api](https://github.com/fawazahmed0/hadith-api).
- **`abd_al_baqi`:** the Muslim number in Abd al-Baqi's numbering.
- **Keys ending in `_merged`:** the two editions divide the hadith differently, so the value is a list of numbers.

### Do ids change between releases?

`id` is stable. It changed in two releases only: 0.3.1 (96 ids in Musnad Ahmad) and 0.11.0 (seven duplicates removed from Ibn Hibban). See the [changelog](CHANGELOG.md).

### Why does a number repeat in Muslim?

The base edition restarts its numbering in every book. Use `id` as the key.

## Data

### Is there a translation?

No. All texts are in Arabic. If you add a translation, tell readers it is yours and keep the Arabic beside it.

### Can I download a single collection?

Each release is one file. Download it once and take `jsonl/<book>.jsonl.gz` from it. To look at the format first, see [`samples/`](../samples/README.md).

### The database is too large for a mobile app

Take only what you need. `id` and `text` for Sahih al-Bukhari are about 4.4 MB uncompressed, and about 135 MB for all 27 collections.

### How do I get the vowelled matn alone?

Cut it from `text_vowelled` using the matn's position in `text`; the two differ only in vowel marks. The function `vowelled` above does this.

### Some records have an empty text

There are 13: 11 in Musnad Ahmad and 2 in al-Mustadrak. The edition's editor deliberately left out the text and kept the number. Skip them when displaying.

### Do I need to build the project?

No. The scripts are for re-extracting the texts from their sources, and `make test` needs the books built locally.

## Contact

- **Text error:** use the [issue template](../../../issues/new/choose) and give your evidence.
- **Anything not answered here:** [open an issue](../../../issues/new).
- **You hold rights in something published here and object:** open an issue and it will be removed.
