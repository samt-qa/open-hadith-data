# معجم الرواة

`bukhari.jsonl`: رواة صحيح البخاري، و`muslim.jsonl`: رواة صحيح مسلم، و`tirmidhi.jsonl`: رواة سنن الترمذي، و`nasai.jsonl`: رواة سنن النسائي، و`malik.jsonl`: رواة موطأ مالك، و`abudawud.jsonl`: رواة سنن أبي داود، و`ibnmajah.jsonl`: رواة سنن ابن ماجه، و`darimi.jsonl`: رواة مسند الدارمي، و`ahmad.jsonl`: رواة مسند أحمد، سطر JSON لكل راوٍ. و`id` في الكتب الأربعة الأولى هو نفسه في حقل `narrators` في بيانات الأحاديث، فبه يُربط الراوي بأحاديثه. أما الموطأ وأبو داود وابن ماجه والدارمي ومسند أحمد فلا وسم في نصها، وربطها في `links/`.

| الحقل | المعنى |
|---|---|
| `id` | معرّف الراوي: عدد من المصدر، أو نص `taqrib-<الرقم>` أو `ext-<الرقم>` (انظر أدناه) |
| `mentions` | عدد مرات ذكره في أسانيد الكتاب |
| `forms` | صور اسمه (حتى 8 صور): `text` بلا حركات، و`vowelled` مشكولة ما عدا آخر كل كلمة، لأن الإعراب يتغير |
| `words` | ضبط كل كلمة: `vowelled`، و`basis`، و`source` (الكتاب والمرجع والنقل)، و`alternative` الوجه الثاني |
| `taqrib_no`، `taqrib_page`، `taqrib_text` | رقم ترجمته في تقريب التهذيب وصفحتها ونصها، دون زيادات المحقق |
| `kunya` | كنيته |
| `sahabi`، `ruya`، `mukhadram` | صحابي، له رؤية، مخضرم |
| `grade` | عبارة ابن حجر في حاله، مثل «ثقة ثبت» |
| `tabaqa` | طبقته عند ابن حجر، 1 إلى 12 |
| `death_year` | سنة الوفاة الهجرية |
| `death_basis` | `text` نصّ عليها، `tabaqa` استُنتجت مئتها من الطبقة، `sahabi` للصحابة ومن في حكمهم، `review` صُحّحت بالمراجعة وسببها في `review_note` |
| `taqrib_death_year` | السنة التي في نص التقريب، إن خالفت السنة المصححة |
| `review_note` | سبب التصحيح أو الخلاف في سنة الوفاة أو الصحبة |
| `death_uncertain`، `death_conflict` | في السنة خلاف أو تقريب، أو تخالف الطبقة |
| `collections` | الكتب التي أخرجت له بحسب رموز ابن حجر |
| `link_note`، `same_as`، `data_issue` | خلاف في تعيينه، ومعرّف آخر له، ومشكلة في المصدر |

قيم `basis`: `text` نص على الحركات، `letters` نص على الحروف فقط، `known` مشهور بلا نقل، `unsure` غير مجزوم به.

## ملفات الربط `links/`

`links/malik.jsonl` و`links/abudawud.jsonl` و`links/ibnmajah.jsonl` و`links/darimi.jsonl` و`links/ahmad.jsonl`: سطر لكل حديث، فيه `id` معرّف الحديث، و`narrators` أسماء سنده بترتيبها. ولكل اسم:

| الحقل | المعنى |
|---|---|
| `name` | الاسم كما هو في نص الحديث، بلا تشكيل |
| `id` | معرّف الراوي في المعجم، أو `null` إن لم يُعيَّن |
| `by` | سبب الربط: `شاهد` من وسم نسخة أخرى أو حاشيتها، و`اسم` بالاسم وحده، و`شيخ` بشيخه، و`تلميذ` بمن يروي عنه، و`مراجعة` عُيّن بعد القراءة |
| `candidates` | المرشحون عند الاشتباه |
| `witness_name` | الاسم في النسخة الشاهدة إن خالف الأساس |

وما كان سببه غير `مراجعة` فهو آلي لم يُقرأ كله. ودقته المقيسة في سجل كل كتاب.

**المعرّفات:**
- `taqrib-<الرقم>`: راوٍ ليس في الكتب الموسومة، فلا معرّف له في المصدر. والرقم رقم ترجمته في تقريب التهذيب، مثل `taqrib-282`. ولا يلتبس بمعرّفات المصدر لأنها أعداد.
- `ext-<الرقم>`: راوٍ لا معرّف له في المصدر ولا رقم في تقريب التهذيب. والرقم رقم سجله (`ext`) في `external/narrators.jsonl.gz`، مثل `ext-8525`. وهذا الملف في مستودع خاص منذ 2027-01-02، فالمعرّف هنا رقم ثابت فقط.
- `0` للمبهم، مثل «رجل»، و`1` لجماعة مبهمين. فلا يدلان على شخص بعينه.

**تنبيهات:**
- في مسند أحمد رواة ليسوا في الكتب الستة، ومظنة تراجمهم «تعجيل المنفعة»، وليس في مصادر المشروع. فأكثرهم بلا تعيين (`null`).
- `same_as` قد يشير إلى معرّف في معجم كتاب آخر، لا في الملف نفسه.
- ما كان `null` فلم يُستخرج، ونصه في `taqrib_text`.
- `grade` حال الراوي عند ابن حجر، وليس حكمًا على الحديث.

```python
import json
rows = [json.loads(l) for l in open("vowels/names/bukhari.jsonl", encoding="utf-8")]
thiqat = [r for r in rows if (r.get("grade") or "").startswith("ثقة")]
```

السجل: [Docs/changes/2026-12-22-names-bukhari.md](../../Docs/changes/2026-12-22-names-bukhari.md)، [Docs/changes/2026-12-22-names-muslim.md](../../Docs/changes/2026-12-22-names-muslim.md)، [Docs/changes/2026-12-24-names-tirmidhi-nasai.md](../../Docs/changes/2026-12-24-names-tirmidhi-nasai.md)، [Docs/changes/2026-12-24-names-malik.md](../../Docs/changes/2026-12-24-names-malik.md)، [Docs/changes/2026-12-24-names-abudawud.md](../../Docs/changes/2026-12-24-names-abudawud.md)، [Docs/changes/2026-12-24-names-ibnmajah.md](../../Docs/changes/2026-12-24-names-ibnmajah.md)، [Docs/changes/2026-12-24-names-darimi.md](../../Docs/changes/2026-12-24-names-darimi.md)، [Docs/changes/2026-12-25-names-missed.md](../../Docs/changes/2026-12-25-names-missed.md)، [Docs/changes/2026-12-25-names-ahmad.md](../../Docs/changes/2026-12-25-names-ahmad.md)، [Docs/changes/2026-12-25-names-namesakes.md](../../Docs/changes/2026-12-25-names-namesakes.md)، [Docs/changes/2026-12-25-names-described.md](../../Docs/changes/2026-12-25-names-described.md)، [Docs/changes/2026-12-25-names-review.md](../../Docs/changes/2026-12-25-names-review.md)، [Docs/changes/2026-12-25-names-sample.md](../../Docs/changes/2026-12-25-names-sample.md)، [Docs/changes/2026-12-29-names-lexicon-applied.md](../../Docs/changes/2026-12-29-names-lexicon-applied.md)
