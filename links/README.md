# ربط الحديث الواحد بين الكتب التسعة

`parallels.jsonl`: سطر JSON لكل حديث في الكتب التسعة.

| الحقل | المعنى |
|---|---|
| `id` | معرّف الحديث |
| `books` | الكتب التي وُجد فيها الحديث نفسه عن الصحابي نفسه، ومنها كتابه |
| `agreed_upon` | وُجد في البخاري ومسلم معًا |
| `same` | المتن نفسه والصحابي نفسه: `{"معرّف": درجة}`، والدرجة من 0 إلى 1 |
| `unknown` | المتن متشابه، ولم يتعين صحابي أحدهما. لا يدخل في `books` |
| `shahid` | لفظ متقارب عن صحابي آخر. لا يدخل في `books` |

**تنبيهات:**
- الربط **آلي**، وليس تخريجًا من عالم. دقته ونقصه في [السجل](../Docs/changes/2026-12-22-parallels.md).
- **غياب الرابط لا يعني أن الحديث غير موجود في الكتاب.** يفوت الربط نحو خُمس المواضع.
- `agreed_upon` حساب لا حكم. ولا يعني `false` أن الحديث ليس متفقًا عليه.

```python
import json
rows = {r["id"]: r for r in map(json.loads, open("links/parallels.jsonl", encoding="utf-8"))}
r = rows["bukhari:1"]
print(r["agreed_upon"], r["books"])
SIX = {"bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah"}
print(SIX <= set(r["books"]))              # في الستة كلها؟
print(len(SIX & set(r["books"])))          # في كم من الستة؟
```

للبناء: `python -I scripts/parallels.py pairs` ثم `train` (يحتاج numpy) ثم `build`.

## companions.jsonl

صحابي الحديث في 48,832 حديثًا من الكتب التسعة: `id` الحديث، و`narrator` معرّف الصحابي في `vowels/names/`، و`name` اسمه كما في السند. يبنيه `scripts/companions.py`، ولا يُكتب إلا إن وافق سندُنا مصدرًا خارجيًا. وغياب الحديث منه يعني أن صحابيه لم يُحسم آليًا.
