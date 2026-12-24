# معجم الرواة

`bukhari.jsonl`: رواة صحيح البخاري، و`muslim.jsonl`: رواة صحيح مسلم، و`tirmidhi.jsonl`: رواة سنن الترمذي، و`nasai.jsonl`: رواة سنن النسائي، سطر JSON لكل راوٍ. و`id` هو نفسه في حقل `narrators` في بيانات الأحاديث، فبه يُربط الراوي بأحاديثه.

| الحقل | المعنى |
|---|---|
| `id` | معرّف الراوي |
| `mentions` | عدد مرات ذكره في أسانيد الكتاب |
| `forms` | صور اسمه (حتى 8 صور): `text` بلا حركات، و`vowelled` مشكولة ما عدا آخر كل كلمة، لأن الإعراب يتغير |
| `words` | ضبط كل كلمة: `vowelled`، و`basis`، و`source` (الكتاب والمرجع والنقل)، و`alternative` الوجه الثاني |
| `taqrib_no`، `taqrib_page`، `taqrib_text` | رقم ترجمته في تقريب التهذيب وصفحتها ونصها، دون زيادات المحقق |
| `kunya` | كنيته |
| `sahabi`، `ruya`، `mukhadram` | صحابي، له رؤية، مخضرم |
| `grade` | عبارة ابن حجر في حاله، مثل «ثقة ثبت» |
| `tabaqa` | طبقته عند ابن حجر، 1 إلى 12 |
| `death_year` | سنة الوفاة الهجرية |
| `death_basis` | `text` نصّ عليها، `tabaqa` استُنتجت مئتها من الطبقة، `sahabi` للصحابة ومن في حكمهم |
| `death_uncertain`، `death_conflict` | في السنة خلاف أو تقريب، أو تخالف الطبقة |
| `collections` | الكتب التي أخرجت له بحسب رموز ابن حجر |
| `link_note`، `same_as`، `data_issue` | خلاف في تعيينه، ومعرّف آخر له، ومشكلة في المصدر |

قيم `basis`: `text` نص على الحركات، `letters` نص على الحروف فقط، `known` مشهور بلا نقل، `unsure` غير مجزوم به.

**تنبيهان:**
- ما كان `null` فلم يُستخرج، ونصه في `taqrib_text`.
- `grade` حال الراوي عند ابن حجر، وليس حكمًا على الحديث.

```python
import json
rows = [json.loads(l) for l in open("vowels/names/bukhari.jsonl", encoding="utf-8")]
thiqat = [r for r in rows if (r.get("grade") or "").startswith("ثقة")]
```

السجل: [Docs/changes/2026-12-22-names-bukhari.md](../../Docs/changes/2026-12-22-names-bukhari.md)، [Docs/changes/2026-12-22-names-muslim.md](../../Docs/changes/2026-12-22-names-muslim.md)، [Docs/changes/2026-12-24-names-tirmidhi-nasai.md](../../Docs/changes/2026-12-24-names-tirmidhi-nasai.md)
