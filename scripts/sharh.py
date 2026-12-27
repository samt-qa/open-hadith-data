"""الشروح: يجمع شرح كل كتاب من مصادره في صف واحد الشكل، لحزمة الإصدار الأساسية.

    from sharh import load, works
    load("muslim")   # قائمة الصفوف
    works()          # مفاتيح الكتب: العنوان والمؤلف وسنة الوفاة

المصادر:
- external/sharh/<كتاب>.jsonl.gz: القاعدة الخارجية، كل صفوفها بنصها وترتيبها. لا تُنسخ هنا.
- sharh/links-<كتاب>.jsonl: أحاديث أُلحقت بشرح موجود، ودليل كل إلحاق (scripts/sharh_extract.py).
- sharh/<كتاب>.jsonl.gz: شروح من طبعات محلية لما لا شرح له في القاعدة (scripts/sharh_extract.py).

    python -X utf8 -I scripts/sharh.py    # يطبع التغطية قبل وبعد
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from external_import import EXT, SOURCE, read  # noqa: E402

DIR = ROOT / "sharh"
BOOKS = ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik", "ahmad", "tahawi"]

# كتاب القاعدة لكل كتاب عندنا (العنوان والمؤلف في external/sources.json)
EXTERNAL = {"bukhari": "fath_albari", "muslim": "minhaj", "abudawud": "awn_almabud", "tirmidhi": "tuhfat_alahwadhi",
            "nasai": "sindi_nasai", "ibnmajah": "sindi_ibnmajah", "malik": "muntaqa", "ahmad": "sindi_ahmad"}

# كتب أُخذت من طبعاتها المحلية وليست في القاعدة. مصدر سنة الوفاة في sharh/README.md
EDITIONS = {
    "irshad_alsari": ("bukhari", "إرشاد الساري لشرح صحيح البخاري", "القسطلاني", 923),
    "suyuti_muslim": ("muslim", "شرح السيوطي على مسلم", "السيوطي", 911),
    "suyuti_nasai": ("nasai", "حاشية السيوطي على سنن النسائي", "السيوطي", 911),
    "ibnmajah_three": ("ibnmajah", "شرح سنن ابن ماجه: مجموع من ثلاثة شروح (مصباح الزجاجة، وإنجاح الحاجة، وما يليق من حل اللغات)",
                       "السيوطي، وعبد الغني المجددي، وفخر الحسن الكنكوهي", 1315),
    "ibn_raslan": ("abudawud", "شرح سنن أبي داود", "ابن رسلان", 844),
    "arf_shadhi": ("tirmidhi", "العرف الشذي شرح سنن الترمذي", "الكشميري", 1353),
    "qut_almughtadhi": ("tirmidhi", "قوت المغتذي على جامع الترمذي", "السيوطي", 911),
    "zurqani": ("malik", "شرح الزرقاني على الموطأ", "الزرقاني", 1122),
    "nukhab_alafkar": ("tahawi", "نخب الأفكار في تنقيح مباني الأخبار في شرح معاني الآثار", "بدر الدين العيني", 855),
    "uqud_alzabarjad": ("ahmad", "عقود الزبرجد على مسند الإمام أحمد", "السيوطي", 911),
}

# ---------------------------------------------------------------- كلمات المطابقة: للدليل وحده، لا للنص المنشور
MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
_HON = re.compile(r"صلي الله (?:تعالي )?عليه (?:واله )?(?:وعلي اله )?وسلم|ﷺ|رضي الله (?:تعالي )?عنه(?:ما|م|ن|ا)?|"
                  r"عليه السلام|عليه الصلاه والسلام|عز وجل|[﵀-﵏﷽﷿]")
_FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})


def norm(s):
    return _HON.sub(" ", MARKS.sub("", s).translate(_FOLD))


def tokens(s):
    """كلمات النص بلا حركات ولا همز ولا واو العطف وفائه، ليُقابَل لفظ الشرح بلفظ الحديث."""
    out = []
    for w in re.findall("[\u0621-\u064a]+", norm(s)):
        w = w.replace("ء", "")
        if len(w) >= 4 and w[0] in "وف":
            w = w[1:]
        if w:
            out.append(w)
    return out


# ---------------------------------------------------------------- القراءة
def works():
    """{المفتاح: {title, author, death, book, source}}"""
    src = json.loads((EXT / "sources.json").read_text(encoding="utf-8"))["sharh"]
    out = {}
    for book, key in EXTERNAL.items():
        s = src[book]
        out[key] = {"title": s["book"], "author": s["author"], "death": s["death_hijri"], "book": book, "source": SOURCE}
    for key, (book, title, author, death) in EDITIONS.items():
        out[key] = {"title": title, "author": author, "death": death, "book": book, "source": "edition"}
    return out


def links(book):
    p = DIR / f"links-{book}.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def editions(book):
    p = DIR / f"{book}.jsonl.gz"
    return list(read(p)) if p.exists() else []


def load(book):
    """صفوف الشرح لكتاب: صفوف القاعدة كلها بترتيبها، ثم صفوف الطبعات بترتيب الأحاديث."""
    if book not in BOOKS:
        return []
    kind, first, title, out = {}, {}, {}, []
    if book not in EXTERNAL:
        return _editions(book, out)
    for r in read(EXT / "hadiths" / f"{book}.jsonl.gz"):
        kind[r["ext"]] = "bab" if r["type"] == "chapter" else "hadith"
        if r["type"] == "hadith" and r["ids"] and r["parent"]:
            first.setdefault(r["parent"], r["ids"][0])
    for r in read(EXT / "text" / f"{book}.jsonl.gz"):
        if r["type"] == "chapter":
            title[r["ext"]] = MARKS.sub("", r["text"]).strip()
    more = {}
    for x in links(book):
        more.setdefault(x["ext"], []).append(x)
    for r in read(EXT / "sharh" / f"{book}.jsonl.gz"):
        row = {"n": len(out) + 1, "work": EXTERNAL[book], "ids": list(r["ids"]), "kind": kind[r["ext"]],
               "attribution": r["attribution"], "source": SOURCE, "ext": r["ext"]}
        if row["kind"] == "bab":
            row["title"] = title[r["ext"]]
            if r["ext"] in first:
                row["next"] = first[r["ext"]]
        if r["ext"] in more:
            row["ids"] += [x["id"] for x in more[r["ext"]]]
            row["extended"] = {x["id"]: x["by"] for x in more[r["ext"]]}
        row["text"] = r["text"]
        out.append(row)
    return _editions(book, out)


def _editions(book, out):
    for r in editions(book):
        out.append({"n": len(out) + 1, "work": r["work"], "ids": r["ids"], "kind": "hadith", "attribution": "verified",
                    "source": r["source"], "ref": r["ref"], "text": r["text"]})
    return out


def coverage(book):
    """(عدد الأحاديث، ما كان له شرح في القاعدة، بعد الإلحاق، بعد الطبعات)"""
    import hadith_ids
    ours = {r["id"] for r in hadith_ids.load(book) if r["type"] == "hadith"}
    a = {i for r in read(EXT / "sharh" / f"{book}.jsonl.gz") for i in r["ids"]} & ours if book in EXTERNAL else set()
    b = a | ({x["id"] for x in links(book)} & ours)
    return len(ours), len(a), len(b), len(b | ({i for r in editions(book) for i in r["ids"]} & ours))


if __name__ == "__main__":
    for bk in BOOKS:
        rows = load(bk)
        n, a, b, c = coverage(bk)
        print(f"{bk:9} rows {len(rows):6}  hadiths {n:6}  before {a:6} ({a / n:.1%})  links {b:6}  all {c:6} ({c / n:.1%})")
