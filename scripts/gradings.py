"""يستخرج أحكام العلماء على الأحاديث منسوبة إلى أصحابها في gradings/<book>.jsonl.

الاستعمال: python -X utf8 -I scripts/gradings.py

المصادر، بهذا الترتيب في الملف الواحد لكل حديث:
1. أحكام طبعاتنا (حقل grades في text/، وكلام الترمذي في سننه). وصفوفها بلا حقل source.
2. أحكام المتقدمين المستخرجة من كتبهم: decisions/gradings-classical/ (scripts/gradings_classical.py).
3. أحكام الألباني المستخرجة من كتبه: decisions/gradings-albani/ (scripts/gradings_albani.py وscripts/gradings_albani_works.py).
4. القاعدة الخارجية: external/rulings وrulings-modern وrulings-unattributed. وصفوفها source=external-db.
ولا يُحذف من المصدر الرابع حكم: إما صف، وإما عبارة في also، وإما مرجع في ref، وإما تكرار لعبارة موجودة. والعدّ في account().

لا يُصدر المشروع حكمًا من عنده. `text` عبارة العالم كما هي، والحقول `hadith` و`isnad` و`general`
تصنيف آلي لها يسهّل البحث. وقولهم «إسناده ضعيف» ليس حكمًا على الحديث كله، ولذلك فُصل الحقلان.
وما أخطأ فيه التصنيف الآلي، كأن يأخذه من كلام عالم آخر منقول في العبارة، يُصحَّح بقيد في
decisions/grading-fixes.json. وفيه أيضًا (attribution) ما نسبته القاعدة الخارجية إلى غير صاحبه، و(misplaced) ما وضعته على حديث
وهو لجاره، و(references) ما وضعت معه مرجع حديث آخر. وما اختلف فيه حكم الألباني وعُرف آخره يعلَّم بحقل `final` من decisions/albani-final.json، ولا يُحذف الحكم الآخر.
"""
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from hadith_ids import COLLECTIONS, load, load_extras  # noqa: E402

BY = {
    "tirmidhi": "الإمام الترمذي (من كلامه في السنن)",
    "albani": "محمد ناصر الدين الألباني",
    "arnaout": "شعيب الأرنؤوط ومن معه",
    "husayn_asad": "حسين سليم أسد",
    "shathri": "سعد الشثري",
    "azami": "محمد مصطفى الأعظمي",
    "risala": "محققو طبعة الرسالة العالمية",
    "nawawi": "النووي", "iraqi": "زين الدين العراقي", "busiri": "البوصيري", "ibnhajar": "ابن حجر العسقلاني", "suyuti": "السيوطي",
    "haythami": "نور الدين الهيثمي", "dhahabi": "الذهبي", "hakim": "الحاكم النيسابوري", "daraqutni": "الدارقطني", "bayhaqi": "البيهقي",
    "nasai": "الإمام النسائي",
    "unattributed": "لم يُذكر قائله في المصدر",
}
CLASSICAL = {"nawawi", "iraqi", "busiri", "ibnhajar", "suyuti", "haythami", "dhahabi", "hakim", "daraqutni", "bayhaqi", "nasai"}
WHOLE = {"albani", "arnaout", "azami", "risala"}  # كلمتهم المفردة حكم على الحديث، ولهم في الإسناد عبارة أخرى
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


def load_attribution():
    """أحكام نسبتها القاعدة الخارجية إلى غير صاحبها: {(رقم الحديث في القاعدة، والعالم، والمرجع): القيد}."""
    data = json.loads((ROOT / "decisions" / "grading-fixes.json").read_text(encoding="utf-8"))
    return {(f["ext"], f["from"], f["ref"]): f for f in data["attribution"]["fixes"]}


def load_misplaced():
    """أحكام وضعتها القاعدة الخارجية على حديث وهي لجاره: {("misplaced"، رقم الحديث في القاعدة، والعالم، والعبارة): القيد}."""
    data = json.loads((ROOT / "decisions" / "grading-fixes.json").read_text(encoding="utf-8"))
    return {("misplaced", f["ext"], f["by"], f["from"]): f for f in data["misplaced"]["fixes"]}


def load_references():
    """أحكام صحيحة وضعت القاعدة معها مرجع حديث آخر: {("ref"، رقم الحديث في القاعدة، والعالم): القيد}."""
    data = json.loads((ROOT / "decisions" / "grading-fixes.json").read_text(encoding="utf-8"))
    return {("ref", f["ext"], f["by"]): f for f in data["references"]["fixes"]}


def read_external(path, moved, seen=None):
    """أحكام ملف من external/ بعد تصحيح النسبة والموضع. ولا يُمس الملف نفسه، فهو على ما في القاعدة. و`seen` يجمع ما طُبّق من القيود."""
    out, misplaced, references = read_gz(path), load_misplaced(), load_references()
    for r in out:
        k = "misplaced", r["ext"], r["by"], r["text"]
        if k in misplaced:
            f = misplaced[k]
            if r["ids"] != f.get("ids", [f["id"]]):
                sys.exit(f"خطأ: قيد الموضع لا يطابق الحكم: {k}")
            if "move" in f:   # حكم حديث آخر: يُنقل إليه
                r["ids"] = [f["move"]]
            else:
                r["text"] = f["to"]
            if seen is not None:
                seen.add(k)
        k = "ref", r["ext"], r["by"]
        if k in references:
            f = references[k]
            if r["ids"] != [f["id"]] or r.get("ref") != f["from"]:
                sys.exit(f"خطأ: قيد المرجع لا يطابق الحكم: {k}")
            r["ref"] = f["to"]
            if seen is not None:
                seen.add(k)
        k = r["ext"], r["by"], r.get("ref")
        if k in moved:
            if r["ids"] != [moved[k]["id"]]:
                sys.exit(f"خطأ: قيد النسبة لا يطابق الحكم: {k}")
            r["by"] = moved[k]["to"]
            if seen is not None:
                seen.add(k)
    return out


# ————— عبارات المتقدمين الطويلة —————
ISN = r"(?:ب|و|وب|في )?(?:إسناد(?:ه|ها|هما|هم|اه)?|أسانيد(?:ه|ها|هم)?|سند(?:ه|ها|هما)?)"
WORD_G = rf"(?:{G}|صحيحة|حسنة|ضعيفة|جيدة|قوية|صحيحان|حسنان|ضعيفان)"
FEM = {"صحيحة": "sahih", "حسنة": "hasan", "ضعيفة": "daif", "جيدة": "jayyid", "قوية": "jayyid", "صحيحان": "sahih", "حسنان": "hasan", "ضعيفان": "daif"}
SAID_ISNAD = re.compile(rf"(?<!\w){ISN}(?: (?:هذا|هذه الرواية|الحديث|آخر|له|كل منهما|رجاله ثقات))?،? ({WORD_G})(?!\w)(?! الحديث)")
SAID_HADITH = re.compile(rf"(?<!\w)(?:و?هو |و?هذا |و?هذا ال|و?ال)?(?:حديث|خبر|أثر) ({WORD_G})(?!\w)")
SAID_OPEN = re.compile(rf"({WORD_G})(?!\w)(?! الحديث| الإسناد)")
SOURCE = re.compile(r"(?<!\w)(?:و|ف|ثم |قد |وقد |كما )?(?:رواه|رواها|أخرجه|أخرجها|خرجه|رويناه|روي|رو[يى]|ورد|لل?(?:[ء-ي]+)(?= من (?:حديث|رواية))|في رواية|له من حديث)(?!\w)")
# كلام منقول عن عالم آخر، إلى آخر جملته
OTHER = re.compile(r"(?<!\w)[وف]?(?:قال|عن|حكى|نقل|ذكر)(?: (?!صلى|رسول|النبي)[ء-ي]+){0,5}? ?[:؛] ?[^.]*|(?<!\w)[وف]?قال(?:ا|وا)? (?:الترمذي|الحاكم|الدارقطني|البيهقي|أبو داود|أبو حاتم|أبو زرعة|البخاري|النسائي|أحمد|ابن [ء-ي]+|البزار|الطبراني|الذهبي)(?!\w)[^.]*"
                   r"|(?<!\w)و?(?:إسناده |سنده )?عند (?:الترمذي|الحاكم)[^.،]*")
SELF = re.compile(r"\)[.،]? ?وقال(?: أيضا)?\s?:|(?<!\w)قلت\s?:")  # «المجموع (3/ 105). وقال: …» كلام صاحب العبارة نفسه
QUOTED = re.compile(r"\"[^\"]*\"|«[^»]*»|\((?=[^()]{12,}\))[^()]*\)")
NEGATED = re.compile(r"(?<!\w)(?:لا يصح|لم يصح|غير صحيح|لا يثبت|لم يثبت|غير ثابت|ليس (?:إسناده |سنده |هو )?ب(?:صحيح|ثابت|القوي|قوي|ذاك|متصل)|معلول|أضعف)(?!\w)")
OURS = {  # كيف يُسمى كتابنا في عباراتهم
    "abudawud": r"أبو داود(?! الطيالسي)|أبي داود(?! الطيالسي)|الثلاثة|الأربعة|أصحاب السنن", "tirmidhi": r"الترمذي|الثلاثة|الأربعة|أصحاب السنن",
    "nasai": r"النسائي|الثلاثة|الأربعة|أصحاب السنن", "ibnmajah": r"ابن ماج[هة]|الأربعة|أصحاب السنن", "malik": r"مالك|الموطأ",
    "darimi": r"الدارمي", "ahmad": r"أحمد(?! بن منيع)|المسند"}
GOOD = {"sahih", "hasan_sahih", "hasan", "jayyid"}
NAMED = re.compile(r"أبو داود|أبي داود|الترمذي|النسائي|ابن ماج|مالك|الدارمي|أحمد|البيهقي|الحاكم|الدارقطني|الطبراني|البزار|أبو يعلى|أبي يعلى|الشافعي|ابن حبان|ابن خزيمة"
                   r"|البخاري|مسلم|الشيخان|الشيخين|ابن أبي|الطيالسي|سعيد بن منصور|ابن السني|ابن عدي|أبو نعيم|أبي نعيم|الخطيب|العقيلي|عبد الرزاق|الثلاثة|الأربعة|أصحاب السنن|البغوي|ابن عبد البر")


def word_grade(w):
    return FEM.get(w) or grade(w)


def classify_quote(text, names):
    """تصنيف عبارة عالم متقدم على حديث كتاب بعينه (`names` تعبير يطابق اسم الكتاب في كلامه، أو None).

    العبارة قد تجمع كتبًا وأسانيد شتى، فلا يُؤخذ منها إلا الحكم الذي يخص كتابنا: ما كان في جملة ذكرت كتابنا، أو في عبارة لا تعدد فيها.
    وما تعددت فيه الأحكام واختلفت يُعلَّم `qualified` ويُترك بلا تصنيف. وكلام غيره المنقول فيها لا يُصنَّف.
    """
    t = " ".join(MARKS.sub("", text).split())
    t = re.sub(r"(?<!\w)((?:و|ب|وب)?)اسناد", r"\1إسناد", t).replace(" .", ".").replace(" ،", "،")
    m = re.match(r"\.?ر?م?ز?\s?(?:له) (?:ب?ال)(صحة والحسن|صحة|حسن|ضعف)(?!\w)", t)
    if m:   # رموز السيوطي في الجامع الصغير، وهي على الحديث
        k = {"صحة": "sahih", "حسن": "hasan", "ضعف": "daif"}.get(m.group(1))
        return k, None, None, [], k is None
    # «حديث صحيح الإسناد» حكم على إسناده لا على متنه، و«إسناد هذا الحديث ضعيف» كذلك
    t = re.sub(rf"(?<!\w)(?:و?هذا |و?هو )?(?:(?:ال)?حديث |خبر )?({WORD_G}) الإسناد(?! {WORD_G})(?!\w)", r"إسناده \1", t)
    t = re.sub(r"(?<!\w)(و?)إسناد هذا (?:الحديث|الخبر|الأثر)(?!\w)", r"\1إسناده", t)
    t = QUOTED.sub("…", t)
    t = SELF.sub(lambda m: ("). " if m.group().startswith(")") else ". ") + "… ", t)
    own = OTHER.sub(" ", t)
    quoted = own != t
    # كل حكم وموضعه: أهو في كتابنا؟
    cuts = [0] + [m.start() for m in SOURCE.finditer(own) if m.start()] + [len(own)]
    seg = [own[a:b] for a, b in zip(cuts, cuts[1:])]
    found, blurred, opening = [], False, None
    m = SAID_OPEN.match(own.lstrip(". …"))
    if m:
        opening = word_grade(m.group(1))
    many = len({x for s in seg for x in NAMED.findall(s)}) > 1 and sum(bool(NAMED.search(s)) for s in seg) > 1
    flaws = set()
    for i, s in enumerate(seg):
        named = bool(NAMED.search(s))
        at = re.search(rf"(?<!\w)[ولبف]*(?:{names})(?!\w)", s) if names else None
        here = bool(at) or (not named and i == 0)   # للعلل: «ورواه ابن سعد من وجه آخر مرسلا» ليس لنا. وأما الدرجة فبموضعها من اسم الكتاب
        for scope, rx in (("isnad", SAID_ISNAD), ("hadith", SAID_HADITH)):
            for m in rx.finditer(s):
                if re.match(rf"،? (?:أو|و) {WORD_G}(?!\w)", s[m.end():]):
                    blurred = True   # «حسن أو صحيح»
                    continue
                # الحكم على إسناد المذكور قبله: «رواه البيهقي بإسناد صحيح وابن ماجه» ليس لابن ماجه
                before = at.start() < m.start() if at and NAMED.search(s[:m.start()]) else not NAMED.search(s[:m.start()]) and (i == 0 or bool(at) or not many)
                found.append((scope, word_grade(m.group(1)), before or (scope == "hadith" and i == 0)))
        if here:
            flaws |= {v for k, v in FLAWS.items() if re.search(rf"(?<!\w)(?:و|ل|ال|وال|لا)?{k}(?:ا|ه|ًا)?(?!\w)", s)}
    if opening:
        found.append(("general", opening, True))
    out = {}
    for scope in ("hadith", "isnad", "general"):
        g = {k for sc, k, h in found if sc == scope}
        if len(g) > 1:
            blurred = True
        elif g and all(h for sc, k, h in found if sc == scope):
            out[scope] = g.pop()
        elif g:
            blurred = True
    # حكمان متضادان في العبارة، ولو كان أحدهما على الحديث والآخر على إسناد: لا يُختار أحدهما
    every = {k for _, k, _ in found}
    if (every & GOOD and every - GOOD) or (NEGATED.search(own) and every & GOOD):
        out, blurred = {}, True
    if re.search(r"(?<!\w)(?:والمعروف|وإنما المعروف|والمشهور)(?!\w)", own) and out:   # حكم على لفظ آخر: «وهو حديث موضوع، والمعروف: … رواه الترمذي»
        out, blurred = {}, True
    if blurred and len({k for _, k, _ in found}) > 1 and len(out) and "general" in out and len(every) > 1:
        out = {k: v for k, v in out.items() if k == "hadith"}
    if out.get("hadith") == out.get("general"):
        out.pop("general", None)
    return out.get("hadith"), out.get("isnad"), out.get("general"), sorted(flaws), bool(blurred or QUALIFIED.search(own))


# ————— ضم القاعدة الخارجية وكتب المتقدمين —————
FOLD = str.maketrans("أإآٱىةئؤ٠١٢٣٤٥٦٧٨٩", "اااايهيو0123456789")
CLASSES = ("hadith", "isnad", "general")
EXTERNAL = ("rulings-modern", "rulings", "rulings-unattributed")
ONLY = re.compile(r"\[[^\]]*حديث رقم \((\d+)\)[^\]]*\]")   # «[الحكم خاص بالحديث رقم (26882)]»
ALBANI_BOOKS = r"أبي داود|أبو داود|سنن|الجامع|الترمذي|النسائي|ابن ماج|الترغيب"


def plain(s):
    """نص بلا حركات ولا مسافات زائدة: ما يُكتب في الصفوف الجديدة."""
    return " ".join(MARKS.sub("", s).split())


def key(s):
    """كلمات العبارة للمقابلة وحدها: بلا حركات ولا ترقيم ولا فرق في رسم الهمزات والأرقام."""
    return re.sub(r"(?<!\w)و (?=\w)", "و", " ".join(re.findall(r"\w+", MARKS.sub("", s).translate(FOLD))))


def within(a, b):
    return f" {a} " in f" {b} "


def put(o, had, isn, gen, flaws, q):
    for k, x in (("hadith", had), ("isnad", isn), ("general", gen), ("flaws", flaws), ("qualified", q)):
        if x:
            o[k] = x
    return o


def classes(o):
    return {k: o[k] for k in CLASSES if o.get(k)}


def add_ref(o, ref):
    if ref and key(ref) not in map(key, o.get("ref", "").split(" | ")):
        o["ref"] = f"{o['ref']} | {ref}" if o.get("ref") else ref


def read_gz(path):
    if not path.exists():
        return []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def external_class(by, text, ref, book, kind):
    if kind == "rulings":
        return classify_quote(text, OURS[book])
    text = re.sub(r"(إسناد) هذا الحديث", r"\1ه", text)
    had, isn, gen, flaws, q = classify(text)
    # عبارة تجمع حكمين لحديثين أو إسنادين: «( حديث فلان ) صحيح ، ( حديث فلان ) شاذ»، و«له إسنادان: الأول…»
    parts = [grade(x) for x in re.findall(rf"\)\s*({G})(?!\w)", text)]
    if parts and text.lstrip().startswith("(") and len(set(parts)) == 1:
        had = had or parts[0]
    if len({*parts, had, gen} - {None}) > 1 and parts:
        had, gen, q = None, None, True
    chains = {grade(x) for x in re.findall(rf"(?<!\w)[وب]?(?:إسناده?|اسناده?|سنده?)(?: (?:هذا|الأول|الثاني))? ({G})(?!\w)", text)}
    if len(chains) > 1 or re.search(r"إسنادان|الأول[: ].*الثاني", text):
        isn, q = None, True
    if gen and by in WHOLE:
        had, gen = gen, None
    if by == "albani" and ref:   # ref يبدأ أحيانًا بحكمه في طبعة أخرى، فإن خالف العبارة لم يُكتف بالتصنيف
        m = re.match(rf"({G})(?!\w)(?! (?:{ALBANI_BOOKS}))", MARKS.sub("", ref))
        q = q or bool(m and had and grade(m.group(1)) != had)
    return had, isn, gen, flaws, q


def merge_external(book, rows, full, tally, moved):
    """يضم أحكام القاعدة الخارجية إلى صفوف الكتاب. ويعدّ في `tally` مصير كل حكم مع كل معرّف، فلا يسقط شيء بصمت.

    `full` عبارات طبعتنا كاملة قبل الاقتطاع: {(المعرّف، العالم): العبارة}.
    """
    mine = {(o["id"], o["by"]): o for o in rows if "source" not in o}
    added = defaultdict(list)
    for kind in EXTERNAL:
        for r in read_external(ROOT / "external" / kind / f"{book}.jsonl.gz", moved):
            by, ref = r["by"] or "unattributed", " ".join((r.get("ref") or "").split())
            text = plain(r["text"])
            k, c = key(text), external_class(by, text, ref, book, kind)
            new = put({}, *c)
            ids = r["ids"]
            m = ONLY.search(text) or ONLY.search(ref)
            if m and len(ids) > 1 and f"{book}:{m.group(1)}" in ids:
                tally[kind, by, "named_other_id"] += len(ids) - 1
                ids = [f"{book}:{m.group(1)}"]

            def same(i):
                """العبارة نفسها، أو جزء من عبارتنا بالدرجة نفسها."""
                o = mine.get((i, by))
                if not o:
                    return False
                f = key(full[i, by])
                return k.replace(" ", "") == f.replace(" ", "") or within(k, f) and classes(new).items() <= classes(o).items()

            def fits(i):
                o = classes(mine[i, by]) if (i, by) in mine else {}
                n = classes(new)
                return bool(o.keys() & n.keys()) and all(o[x] == n[x] for x in o.keys() & n.keys())

            here = [i for i in ids if same(i)]
            fit = [i for i in ids if fits(i)]
            for i in ids:
                o = mine.get((i, by))
                if i in here:
                    add_ref(o, ref)
                    tally[kind, by, "same_as_ours"] += 1
                    continue
                if o and (here or fit and i not in fit and classes(o).keys() & classes(new).keys()):   # القاعدة تجمع حديثين بحكميهما، وطبعتنا تفصل: الحكم لأخيه، لا لهذا
                    tally[kind, by, "ours_on_sibling_id"] += 1
                    continue
                if o:
                    a, b = classes(o), classes(new)
                    both = a.keys() & b.keys()
                    if both and all(a[x] == b[x] for x in both) and b.items() <= a.items():
                        if k not in map(key, o.get("also", [])):
                            o.setdefault("also", []).append(text)
                        add_ref(o, ref)
                        tally[kind, by, "also"] += 1
                        continue
                twin = next((x for x in added[i] if x["by"] == by and key(x["text"]) == k), None)
                if twin:   # العبارة نفسها مكررة في القاعدة، وقد يختلف موضعها من كتابه
                    add_ref(twin, ref)
                    tally[kind, by, "repeated"] += 1
                    continue
                x = put({"id": i, "by": by, "text": text}, *c)
                x["source"] = "external-db"
                if ref:
                    x["ref"] = ref
                if o and any(a[y] != b[y] for y in both):
                    x["differs"] = True
                added[i].append(x)
                tally[kind, by, "row_differs" if x.get("differs") else "row"] += 1
    return added


def extracted(book, folder):
    """أحكام مستخرجة من كتب أصحابها: المتقدمون (gradings-classical) والألباني (gradings-albani)."""
    out = defaultdict(list)
    for p in sorted((ROOT / "decisions" / folder).glob("*.jsonl.gz")):
        for r in read_gz(p):
            if r["id"].split(":")[0] == book:
                x = put({"id": r["id"], "by": r["by"], "text": r["text"]}, *(r.get(k) for k in CLASSES), r.get("flaws"), r.get("qualified"))
                x["source"] = r["source"]
                x.update({k: r[k] for k in ("ref", "scope", "part") if r.get(k)})
                out[r["id"]].append(x)
    return out


ORDER = ("id", "by", "text", "truncated", "hadith", "isnad", "general", "flaws", "qualified", "differs", "final", "also", "scope", "part", "ref", "source")


def load_finals():
    """أحكام الألباني التي اختلفت في كتبه: {المعرّف: القيد} من decisions/albani-final.json."""
    data = json.loads((ROOT / "decisions" / "albani-final.json").read_text(encoding="utf-8"))
    return {f["id"]: f for f in data["rulings"]}


def mark_final(f, rows):
    """يعلّم الحكم الأخير للألباني بدليله، ويضع `differs` على ما خالف غيره من أحكامه المستخرجة من كتبه. ولا يغيّر عبارة ولا تصنيفًا."""
    his = [o for o in rows if o["by"] == "albani"]
    for o in his:
        if o.get("source") == "albani-works" and any(x is not o and any(x.get(k) and o.get(k) and x[k] != o[k] for k in ("hadith", "isnad", "general")) for x in his):
            o["differs"] = True
    if "final" in f:
        want = f["final"]["row"]
        hit = [o for o in his if (o.get("source") != "albani-works" if want == "own" else o.get("source") == "external-db" if want == "external" else "source" not in o if want == "edition" else want in o.get("ref", "").split(" | "))]
        if len(hit) != 1:
            sys.exit(f"خطأ: الحكم الأخير لا يعيّن سطرًا واحدًا: {f['id']}: {want}")
        hit[0]["final"] = {k: f["final"][k] for k in ("basis", "verdict", "evidence")}


def account(tally, moved):
    """كل حكم في external/ مضروبًا في معرّفاته يساوي مجموع مصائره. وكل قيد نسبة طُبّق."""
    want, seen = Counter(), set()
    for kind in EXTERNAL:
        for p in (ROOT / "external" / kind).glob("*.jsonl.gz"):
            for r in read_external(p, moved, seen):
                want[kind, r["by"] or "unattributed"] += len(r["ids"])
                if not r["ids"]:
                    sys.exit(f"خطأ: حكم بلا معرّف: {r['ext']}")
    left = (set(moved) | set(load_misplaced()) | set(load_references())) - seen
    if left:
        sys.exit(f"خطأ: قيود على القاعدة الخارجية لم تُطبَّق: {sorted(left, key=str)}")
    got = Counter()
    for (kind, by, fate), n in tally.items():
        got[kind, by] += n
    if want != got:
        sys.exit(f"خطأ: أحكام خارجية لم تُحسب: {want - got} {got - want}")
    for (kind, by) in sorted(want):
        print("external", kind, by, want[kind, by], {f: n for (k, b, f), n in sorted(tally.items()) if (k, b) == (kind, by)})


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    out = ROOT / "gradings"
    out.mkdir(exist_ok=True)
    fixes, moved, finals = load_fixes(), load_attribution(), load_finals()
    used, marked, tally = set(), set(), Counter()
    for book in COLLECTIONS:
        rows, c, order, full = [], Counter(), [], {}
        for r in load(book):
            if not r.get("id"):
                continue
            order.append(r["id"])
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
                if gen and by in WHOLE:
                    had, gen = gen, None
                o = {"id": r["id"], "by": by, "text": v}
                full[r["id"], by] = v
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
        said_by, albani = extracted(book, "gradings-classical"), extracted(book, "gradings-albani")
        added = merge_external(book, rows, full, tally, moved)
        own = defaultdict(list)
        for o in rows:
            own[o["id"]].append(o)
        place = {}
        for i in order:
            place[i] = len(place)
        for e in load_extras(book):   # نص بلا رقم: موضعه بعد الحديث الذي قبله
            place.setdefault(e["id"], place.get(e["after"], -1) + .5)
        lost = (set(own) | set(said_by) | set(albani) | set(added)) - set(place)
        if lost:
            sys.exit(f"خطأ: معرّفات ليست في الكتاب: {sorted(lost)[:5]}")
        rows = [o for i in sorted(place, key=place.get) for o in own[i] + said_by[i] + added[i] + albani[i]]
        his = defaultdict(list)
        for o in rows:
            if o["id"] in finals:
                his[o["id"]].append(o)
        for i, L in his.items():
            mark_final(finals[i], L)
            marked.add(i)
        for o in rows:
            c[o["by"], o.get("source", "edition")] += "source" in o
        if rows:
            (out / f"{book}.jsonl").write_text("".join(json.dumps({k: o[k] for k in ORDER if k in o}, ensure_ascii=False, separators=(",", ":")) + "\n" for o in rows),
                                               encoding="utf-8", newline="\n")
            print(book, len(rows), {k if isinstance(k, str) else ":".join(k): n for k, n in c.items() if n})
    account(tally, moved)
    if set(finals) - marked:
        sys.exit(f"خطأ: أحكام أخيرة لم تُعلَّم: {sorted(set(finals) - marked)}")
    if set(fixes) - used:
        sys.exit(f"خطأ: قيود لم تُطبَّق: {sorted(set(fixes) - used)}")


if __name__ == "__main__":
    main()
