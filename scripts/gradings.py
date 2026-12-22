"""يستخرج أحكام العلماء على الأحاديث منسوبة إلى أصحابها في gradings/<book>.jsonl.

الاستعمال: python -I scripts/gradings.py

لا يُصدر المشروع حكمًا من عنده. `text` عبارة العالم كما هي، والحقول `hadith` و`isnad` و`general`
تصنيف آلي لها يسهّل البحث. وقولهم «إسناده ضعيف» ليس حكمًا على الحديث كله، ولذلك فُصل الحقلان.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from hadith_ids import COLLECTIONS, load  # noqa: E402

BY = {
    "tirmidhi": "الإمام الترمذي (من كلامه في السنن)",
    "albani": "محمد ناصر الدين الألباني",
    "arnaout": "شعيب الأرنؤوط ومن معه",
    "husayn_asad": "حسين سليم أسد",
    "shathri": "سعد الشثري",
    "azami": "محمد مصطفى الأعظمي",
    "risala": "محققو طبعة الرسالة العالمية",
}
MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u0640]")
MAX = 160
GRADES = [  # الأطول أولًا
    (r"موضوع|باطل|مكذوب", "mawdu"),
    (r"ضعيف(?:ة)? جد[اًّ]*|تالف|واه(?:ي)?|ضعيف بمر[هة]|ساقط", "daif_jiddan"),
    (r"منكر", "munkar"), (r"شاذ", "shadh"),
    (r"ضعيف|لين|فيه ضعف|فيه لين|فيه جهالة|ليس بذاك|ليس بالقوي", "daif"),
    (r"حسن صحيح", "hasan_sahih"),
    (r"صحيح|متفق عليه", "sahih"),
    (r"حسن|محتمل للتحسين", "hasan"),
    (r"قوي|جيد|لا بأس به", "jayyid"),
]
G = "|".join(f"(?:{p})" for p, _ in GRADES)
FLAWS = {"منقطع": "munqati", "انقطاع": "munqati", "مرسل": "mursal", "معضل": "mudal", "مجهول": "majhul", "جهالة": "majhul", "مضطرب": "mudtarib", "اضطراب": "mudtarib",
         "موقوف": "mawquf", "مقطوع": "maqtu", "غريب": "gharib"}
QUALIFIED = re.compile(r"(?<!\w)(?:دون|إلا|لكن|ولكن|غير أن|سوى|عدا|خلا|بلفظ|الشطر|بعض|مدرج|زيادة|والصحيح|والصواب)(?!\w)")


def grade(s):
    for p, k in GRADES:
        if re.match(rf"(?:{p})(?!\w)", s):
            return k
    return None


def classify(text):
    """(الحديث، الإسناد، بلا تحديد، العلل، مقيَّد)."""
    t = " ".join(MARKS.sub("", text).split()).replace("إسناداه صحيحان", "إسناده صحيح")
    had = isn = gen = None
    m = re.search(rf"(?<!\w)(?:إسناده|إسناد|سنده)(?: هذا)? ({G})(?!\w)", t) or re.match(rf"({G}) (?:الإسناد|بهذا الإسناد)(?!\w)", t)
    if m:
        isn = grade(m.group(1))
    m = (re.search(rf"(?<!\w)و?(?:ال)?(?:حديث|خبر|أثر) ({G})(?!\w)", t) or re.search(rf"(?<!\w)({G}) لغيره", t)
         or re.search(rf"(?<!\w)الحديث ({G})(?!\w)", t))
    if m and not re.search(rf"(?:إسناده|إسناد) {re.escape(m.group(1))} لغيره", t):
        had = grade(m.group(1))
    m = re.match(rf"({G})(?!\w)(?! الإسناد| بهذا الإسناد)", t)
    if m and not had:
        gen = grade(m.group(1))
    flaws = sorted({v for k, v in FLAWS.items() if re.search(rf"(?<!\w)(?:و|ل|لا|ال|وال)?{k}(?:ا|ه|ًا)?(?!\w)", t)})
    return had, isn, gen, flaws, bool(QUALIFIED.search(t))


def tirmidhi(text):
    t = MARKS.sub("", text)
    a = r"(?:حسن|صحيح|غريب|ضعيف|منكر|مرسل|جيد|مضطرب|غير محفوظ)"
    got = re.findall(rf"(?<!\w)(?:هذا|وهذا|وهو) حديث ({a}(?: {a})*)", t)
    got += re.findall(rf"(?<!\w)(?:و)?حديث [^.\n]{{2,70}}? حديث ({a}(?: {a})*)", t)
    return " ؛ ".join(dict.fromkeys(got)) or None


def clean(v):
    """في 26 موضعًا من الأدب المفرد التصقت بقية المتن بالحكم؛ يؤخذ ما قبلها."""
    m = re.search("«|[\u0621-\u064a][\u064b-\u0652]", v)
    return (v[:m.start()] if m else v).strip()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    out = ROOT / "gradings"
    out.mkdir(exist_ok=True)
    for book in COLLECTIONS:
        rows, c = [], Counter()
        for r in load(book):
            if not r.get("id"):
                continue
            g = dict(r.get("grades") or {})
            if book == "tirmidhi":
                v = tirmidhi(r["text"])
                g = {"tirmidhi": v} if v else {}
            for by, v in g.items():
                if book == "adabmufrad":
                    v = clean(v)
                v = " ".join(v.split()).strip(' .،"')
                if not v or v.startswith("لم يحكم عليه"):
                    continue
                had, isn, gen, flaws, q = classify(v)
                if gen and by in ("albani", "arnaout", "azami", "risala", "tirmidhi"):
                    had, gen = gen, None  # كلمتهم المفردة حكم على الحديث، ولهم في الإسناد عبارة أخرى
                if by == "tirmidhi" and " ؛ " in v:
                    had, q = None, True
                o = {"id": r["id"], "by": by, "text": v}
                if len(v) > MAX:
                    o["text"], o["truncated"] = v[:MAX].rsplit(" ", 1)[0] + "…", True
                for k, x in (("hadith", had), ("isnad", isn), ("general", gen), ("flaws", flaws), ("qualified", q)):
                    if x:
                        o[k] = x
                rows.append(o)
                c[by] += 1
                c["بلا تصنيف"] += not (had or isn or gen or flaws)
                c["مقتطع"] += "truncated" in o
        if rows:
            (out / f"{book}.jsonl").write_text("".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n" for o in rows), encoding="utf-8", newline="\n")
            print(book, len(rows), dict(c))


if __name__ == "__main__":
    main()
