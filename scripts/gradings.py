"""يستخرج أحكام العلماء على الأحاديث منسوبة إلى أصحابها في gradings/<book>.jsonl.

الاستعمال: python -I scripts/gradings.py

لا يُصدر المشروع حكمًا من عنده. `text` عبارة العالم كما هي، والحقول `hadith` و`isnad` و`general`
تصنيف آلي لها يسهّل البحث. وقولهم «إسناده ضعيف» ليس حكمًا على الحديث كله، ولذلك فُصل الحقلان.
وما أخطأ فيه التصنيف الآلي، كأن يأخذه من كلام عالم آخر منقول في العبارة، يُصحَّح بقيد في
decisions/grading-fixes.json.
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

PARTS = re.compile(r"(?<!\w)و?إلى (?:قوله|نهاية الحديث)|(?<!\w)و?(?:ال)?حديث (?:الأول|الثاني|الثالث)(?!\w)")


def grade(s):
    for p, k in GRADES:
        if re.match(rf"(?:{p})(?!\w)", s):
            return k
    return None


def classify(text):
    """(الحديث، الإسناد، بلا تحديد، العلل، مقيَّد)."""
    t = " ".join(MARKS.sub("", text).split()).replace("إسناداه صحيحان", "إسناده صحيح")
    t = re.sub(r"(?<!\w)(و?)اسناد", r"\1إسناد", t)
    had = isn = gen = None
    m = re.search(rf"(?<!\w)(?:إسناده|إسناد|سنده)(?: هذا)? ({G})(?!\w)", t) or re.match(rf"({G}) (?:الإسناد|بهذا الإسناد)(?!\w)", t)
    if m:
        isn = grade(m.group(1))
    m = (re.search(rf"(?<!\w)و?(?:ال)?(?:حديث|خبر|أثر) ({G})(?!\w)", t) or re.search(rf"(?<!\w)(?<!فهو )({G}) لغيره", t)
         or re.search(rf"(?<!\w)الحديث ({G})(?!\w)", t))
    if m and not re.search(rf"(?:إسناده|إسناد) {re.escape(m.group(1))} لغيره", t):
        had = grade(m.group(1))
    m = re.match(rf"({G})(?!\w)(?! الإسناد| بهذا الإسناد)", t)
    if m and not had:
        gen = grade(m.group(1))
    flaws = sorted({v for k, v in FLAWS.items() if re.search(rf"(?<!\w)(?:و|ل|لا|ال|وال)?{k}(?:ا|ه|ًا)?(?!\w)", t)})
    parts = len(PARTS.findall(t))
    if parts:  # حكم لكل قطعة من الحديث: لا يُصنَّف إلا إن اتفقت أحكام القطع كلها
        each = [grade(x) for x in re.findall(rf"(?<!\w)و?(?:إسناده|إسناد)(?: \w+){{0,3}}? ({G})(?!\w)", t)]
        if len(each) < parts or len(set(each)) > 1:
            isn = None
    return had, isn, gen, flaws, bool(parts or QUALIFIED.search(t))


A = r"(?:حسن|صحيح|غريب|ضعيف|منكر|مرسل|جيد|مضطرب|غير محفوظ)(?!\w)"  # «روي هذا الحديث مرسلا» ليس حكمًا
RULING = re.compile(rf"(?<!\w)(?:هذا|وهذا|وهو) حديث ({A}(?: {A})*)"
                    rf"|(?<!\w)و?حديث [^.\n]{{2,70}}? حديث ({A}(?: {A})*)"
                    rf"|(?<!\w)(?<!إسناد )و?هذا الحديث (?:حديث )?({A}(?: {A})*)"
                    rf"|(?<=[.»] )حديث \w+(?: \w+){{0,4}}? ({A}(?: {A})*)(?= من هذا الوجه| لا نعرفه|،|\.|$)")
# أحاديث لم يحكم فيها إلا على الإسناد
ON_ISNAD = re.compile(rf"(?<!\w)و?هذا (?:حديث )?(إسناده? {A}|ليس إسناده ب\w+)|(?<!\w)و?(إسناد هذا الحديث (?:{A}|ليس بصحيح|ليس بمتصل))")
# بقية كلامه إن قيّد بها حكمه: في الإسناد، أو في سماع راوٍ، أو في ضعفه
LIMIT = re.compile(r"إسناده|ليس له إسناد|وهو إسناد|بمتصل|بمحفوظ|وهو (?:منقطع|عندي حديث مرسل|حديث مرسل|عندي مرسل)"
                   r"|لم يسمع|لم يدرك|سماعا من|يضعف|ضعيف|قد ضعفه|ليس (?:هو )?(?:\w+ )?(?:عندهم |عند أهل الحديث )?ب(?:ذاك|القوي)|مجهول")
STOP = re.compile(r"\.(?: |$)|[،.]? و(?:في الباب|العمل على|(?:قد )?(?:رو[يى]|رواه)|هكذا رو|سألت|سمعت)(?!\w)|، (?:سألت|سمعت)(?!\w)")


def tirmidhi(text, pick=None):
    """حكم الترمذي على حديث السجل: (ألفاظ الحكم، والعبارة، وهل قُيّدت)، أو None.

    الأول في كلامه هو حكمه على حديث السجل، وما بعده في طريق أخرى أو حديث آخر من الباب.
    و`pick` بداية العبارة الصحيحة إن لم تكن الأولى (decisions/grading-fixes.json). والعبارة ألفاظ الحكم،
    ومعها بقية الجملة إن كان فيها قيد، مثل «حسن، وليس إسناده بمتصل».
    """
    t = " ".join(MARKS.sub("", text).split())
    m = RULING.search(t, t.index(pick) if pick else 0)
    words = ""
    if m:
        k = next(i for i in range(1, 5) if m.group(i))
        words = m.group(k)
    else:
        m = ON_ISNAD.search(t)
        if not m:
            return None
        k = 1 if m.group(1) else 2
    rest = t[m.end(k):]
    e = STOP.search(rest)
    rest = (rest[:e.start()] if e else rest).rstrip(" ،")
    tail = bool(rest.startswith(" الإسناد") or LIMIT.search(rest))
    return words, m.group(k) + (rest if tail else ""), tail


def classify_tirmidhi(words, text):
    """تصنيف عبارته: الحديث من ألفاظ الحكم وحدها، والإسناد من بقية الجملة."""
    rest = text[len(words):]
    had = grade(re.sub(r"^غريب ", "", words))
    isn = None
    if rest.startswith(" الإسناد"):
        had, isn = None, had
    m = re.search(rf"(?<!\w)(?<!ليس له )و?(?:إسناده|إسناد|إسناد هذا الحديث) ({G})(?!\w)", rest)
    if m:
        isn = grade(m.group(1))
    elif re.search(r"ليس إسناده ب(?:القوي|ذاك)|إسناده ليس ب(?:القوي|ذاك)", rest):
        isn = "daif"
    flaws = {v for k, v in FLAWS.items() if re.search(rf"(?<!\w){k}(?!\w)", words)}
    for p, k in ((r"(?:ليس|ما أرى) إسناده بمتصل|(?:إسناده|إسناد هذا الحديث) ليس بمتصل|وهو منقطع", "munqati"), (r"إسناده مجهول", "majhul"),
                 (r"وهو (?:عندي )?(?:حديث )?مرسل", "mursal")):
        if re.search(p, rest):
            flaws.add(k)
    return had, isn, None, sorted(flaws)


def clean(v):
    """في 26 موضعًا من الأدب المفرد التصقت بقية المتن بالحكم؛ يؤخذ ما قبلها."""
    m = re.search("«|[\u0621-\u064a][\u064b-\u0652]", v)
    return (v[:m.start()] if m else v).strip()


def shorten(v, had, isn):
    """يقتطع ما زاد على MAX: من أول العبارة، أو من آخرها إن كان لفظ الحكم في آخرها."""
    head = v[:MAX].rsplit(" ", 1)[0]
    if (had, isn) != classify(head)[:2] and (had, isn) == classify(v)[:2]:
        tail = v[-MAX:].split(" ", 1)[1]
        if classify(tail)[:2] == (had, isn):
            return "…" + tail
    return head + "…"


def load_fixes():
    """قيود decisions/grading-fixes.json: {(المعرّف، العالم): القيد}."""
    data = json.loads((ROOT / "decisions" / "grading-fixes.json").read_text(encoding="utf-8"))
    return {(f["id"], f["by"]): f for f in data["fixes"]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    out = ROOT / "gradings"
    out.mkdir(exist_ok=True)
    fixes = load_fixes()
    used = set()
    for book in COLLECTIONS:
        rows, c = [], Counter()
        for r in load(book):
            if not r.get("id"):
                continue
            g = dict(r.get("grades") or {})
            said = None
            if book == "tirmidhi":
                fix = fixes.get((r["id"], "tirmidhi"), {})
                said = tirmidhi(r["text"], fix.get("pick"))
                if fix.get("pick"):
                    used.add((r["id"], "tirmidhi"))
                g = {"tirmidhi": said[1]} if said else {}
            for by, v in g.items():
                if book == "adabmufrad":
                    v = clean(v)
                v = " ".join(v.split()).strip(' .،"')
                if not v or v.startswith("لم يحكم عليه"):
                    continue
                if said:
                    (had, isn, gen, flaws), q = classify_tirmidhi(said[0], v), said[2]
                else:
                    had, isn, gen, flaws, q = classify(v)
                if gen and by in ("albani", "arnaout", "azami", "risala"):
                    had, gen = gen, None  # كلمتهم المفردة حكم على الحديث، ولهم في الإسناد عبارة أخرى
                o = {"id": r["id"], "by": by, "text": v}
                fix = fixes.get((r["id"], by), {})
                if "set" in fix:
                    if fix["quote"] not in " ".join(MARKS.sub("", v).split()):
                        sys.exit(f"خطأ: القيد لا يطابق الحكم: {r['id']}")
                    used.add((r["id"], by))
                    new = {"hadith": had, "isnad": isn, "general": gen, "flaws": flaws, "qualified": q, **fix["set"]}
                    had, isn, gen, flaws, q = (new[k] for k in ("hadith", "isnad", "general", "flaws", "qualified"))
                if len(v) > MAX:
                    o["text"], o["truncated"] = shorten(v, had, isn), True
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
    if set(fixes) - used:
        sys.exit(f"خطأ: قيود لم تُطبَّق: {sorted(set(fixes) - used)}")


if __name__ == "__main__":
    main()
