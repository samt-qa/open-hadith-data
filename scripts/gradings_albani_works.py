"""يستخرج أحكام الألباني من كتبه على أحاديث كتبنا التي ليس له فيها حكم، إلى decisions/gradings-albani/works.jsonl.gz.
ومعها أحكام خالف بها حكمه الموجود عندنا، سمّاها المالك في decisions/albani-final.json (`add` لما استخرجه السكربت، و`read` لما قُرئ في الكتاب).

    python -X utf8 -I scripts/gradings_albani_works.py             # البناء
    python -X utf8 -I scripts/gradings_albani_works.py --report    # ومعه ملفات المراجعة في work/albani/agent/

الكتب: صحيح الجامع وضعيفه، والسلسلتان، والإرواء، وصحيح الترغيب وضعيفه، وغاية المرام، وحواشيه على هداية الرواة، وكتبه على السنن:
صحيح النسائي وضعيفه، وضعيف الترمذي، وصحيح أبي داود وضعيفه (الأم). وليس هنا صحيح ابن حبان، فله مستخرج آخر.

شروط المطابقة كلها معًا، وما فاته شرط تُرك:
1. المتن الذي حكم عليه موجود في متن حديثنا (نصيب ألفاظه، بلا فرق في عدد ولا نفي ولا في كلمتين متقابلتين كصام وقام)، ونصيبه من متننا محسوب: فإن كان بعضه فمعه `part`،
   وإن كان قليلًا منه تُرك.
2. عزاه هو إلى الكتاب نفسه: برمزه في الجامع، أو باسمه في أول تخريجه. وما ذكره في أثناء الكلام على الشواهد والطرق الأخرى لا يُعتد به.
3. الصحابي واحد. فإن سماه ولم يُعرف صحابي حديثنا، أو خالفه، تُرك.

و`text` عبارته كما هي بلا حركات. ولا يُكتب حكم لم يكتبه: ما ليس في رأسه حكم من الصحيحة تؤخذ جملته في الحكم على الحديث أو الإسناد،
فإن لم تكن له جملة صريحة تُرك. وحكم الإسناد لا يُؤخذ إلا إذا كان رجاله الذين سماهم في إسناد حديثنا.
وما كان على حديث في الصحيحين بغير الصحة والحسن لا يخرج هنا، بل يُكتب في ملف المراجعة لينظر فيه المالك.

الملفات في base/shamela وwork/albani، وليست في المستودع، ولذلك يُحفظ المستخرج في decisions/. تُقرأ ولا يُنفَّذ منها شيء.
"""
import bisect
import collections
import difflib
import gzip
import html
import json
import re
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from gradings import classify, grade, key, put  # noqa: E402
from gradings_classical import DIGITS, MARKS, STOP, content, glue, tokens  # noqa: E402
from hadith_ids import load  # noqa: E402
from matn import split  # noqa: E402

OUT = ROOT / "decisions" / "gradings-albani" / "works.jsonl.gz"
FINAL = ROOT / "decisions" / "albani-final.json"
SCRATCH = ROOT / "work" / "albani" / "agent"
SUNAN = ("abudawud", "tirmidhi", "nasai", "ibnmajah")
BOOKS = SUNAN + ("bukhari", "muslim", "ahmad", "malik", "darimi", "tabaranikabir", "tabaraniawsat", "tabaranisaghir", "hakim", "bazzar", "bayhaqi", "nasaikubra", "abuyala",
                 "daraqutni", "ibnabishaybah", "tayalisi", "humaydi", "tahawi", "ibnkhuzaymah", "abdurrazzaq", "ibnjarud")
SAHIHAYN = ("bukhari", "muslim")
# الكتاب: (رقمه في الشاملة، اسمه في ref). والترتيب ترتيب التفصيل: عند الاتفاق تؤخذ عبارة الأول
WORKS = {
    "sahih_abidawud": (25881, "صحيح أبي داود (الأم)"), "daif_abidawud": (5914, "ضعيف أبي داود (الأم)"),
    "sahih_nasai": (1147, "صحيح سنن النسائي"), "daif_nasai": (1148, "ضعيف سنن النسائي"), "daif_tirmidhi": (1216, "ضعيف سنن الترمذي"),
    "daifa": (12762, "السلسلة الضعيفة"), "sahiha": (9442, "السلسلة الصحيحة"), "irwa": (22592, "إرواء الغليل"),
    "sahih_targhib": (171, "صحيح الترغيب والترهيب"), "daif_targhib": (179, "ضعيف الترغيب والترهيب"),
    "hidaya": (12115, "هداية الرواة"), "ghaya": (682, "غاية المرام"),
    "sahih_jami": (10757, "صحيح الجامع"), "daif_jami": (1663, "ضعيف الجامع"),
}
ORDER = list(WORKS)
# كتب لا يستخرج منها السكربت، ويؤخذ منها ما في `read` من decisions/albani-final.json وحده
READ = {"mawarid_s": (14440, "صحيح موارد الظمآن")}


# ————— قراءة الكتب —————
def raw(i):
    p = ROOT / "base" / "shamela" / str(i) / f"{i}.json"
    p = p if p.exists() else ROOT / "work" / "albani" / f"{i}.json"
    return json.loads(p.read_text(encoding="utf-8"))["pages"]


def clean(s):
    return MARKS.sub("", html.unescape(re.sub(r"<[^>]+>", "", s))).translate(DIGITS)


def text_of(i):
    """متن الكتاب بلا حواشيه. ومن حواشيه ما هو لناشره أو لغيره."""
    return clean("\n".join(re.split(r"\n_{5,}", p["text"])[0] for p in raw(i)))


def entries(t, pattern):
    """[(الرقم، ما بعده إلى الرقم التالي)]. والأرقام داخل الكلام ليست أرقام أحاديث: أطول سلسلة متزايدة هي الأرقام."""
    ms = list(re.finditer(pattern, t, re.M))
    tails, idx, prev = [], [], [None] * len(ms)
    for i, m in enumerate(ms):
        n = int(m[1])
        k = bisect.bisect_left(tails, n)
        tails[k:k + 1], idx[k:k + 1] = [n], [i]
        prev[i] = idx[k - 1] if k else None
    keep, i = set(), idx[-1]
    while i is not None:
        keep.add(i)
        i = prev[i]
    ms = [m for i, m in enumerate(ms) if i in keep]
    return [(m[1], m, t[m.end():(b.start() if b else len(t))]) for m, b in zip(ms, ms[1:] + [None])]


def flat(s):
    return " ".join(s.split())


FOLD = str.maketrans("أإآٱىةئؤ", "اااايهيو")


def fold(s):
    """للبحث وحده: رسم واحد للهمزات والياء والهاء، ولا رموز دعاء."""
    return flat(re.sub("[\ufd40-\ufd4f\ufdf0-\ufdff]", " ", s).translate(FOLD))


# ————— العزو —————
NOTE = r"(?:«|»|\"|“|”|\(|\s)*"
IN = r" ?في " + NOTE + r"(?:كتاب )?"
CITE = {
    "bukhari": rf"البخاري(?!{IN}(?:التاريخ|الادب|خلق|جزء|رفع|القراءه|الكني|الضعفاء|افعال)| تعليقا| معلقا)|الشيخان|متفق عليه|السته(?! ا)|الجماعه(?! ا)",
    "muslim": rf"مسلم(?! ?بن|{IN}(?:التمييز|المقدمه|مقدمه|الكني))|الشيخان|متفق عليه|السته(?! ا)|الجماعه(?! ا)",
    "abudawud": rf"(?<!ابن )اب[وياا] ?داود(?! ?الطيالسي|{IN}(?:المراسيل|مراسيله|الزهد|القدر|الناسخ|المسائل|المسايل))|اصحاب السنن|الاربعه|السته(?! ا)|الجماعه(?! ا)",
    "tirmidhi": rf"(?<!الحكيم )الترمذي(?!{IN}(?:الشمائل|الشمايل|العلل))|اصحاب السنن|الاربعه|السته(?! ا)|الجماعه(?! ا)",
    "nasai": rf"النسايي?(?!{IN}(?:الكني|خصايص|الخصايص|اليوم|عمل))|اصحاب السنن|الاربعه|السته(?! ا)|الجماعه(?! ا)",
    "ibnmajah": rf"ابن ?ماجه(?!{IN}(?:التفسير))|اصحاب السنن|الاربعه|السته(?! ا)|الجماعه(?! ا)",
    "ahmad": rf"(?<!بن )(?<!ابو )(?<!ابي )(?<!ابو نعيم )احمد(?! ?بن |{IN}(?:الزهد|الورع|الاشربه|العلل|فضايل|الفضايل|السنه|الايمان|الناسخ|المسايل))",
    "malik": r"(?<!بن )(?<!انس )(?<!ابي )(?<!ابو )(?<!سعد )مالك(?! ?بن )",
    "darimi": rf"(?<!عثمان )(?<!سعيد )الدارمي(?!{IN}(?:الرد|النقض))",
    "hakim": rf"(?<!ابو احمد )(?<!احمد )الحاكم(?!{IN}(?:علوم|المعرفه|معرفه|التاريخ|تاريخ|الكني|الاكليل|المدخل))",
    "bazzar": r"البزار",
    "bayhaqi": rf"البيهقي(?!{IN}(?:الشعب|شعب|الاسماء|الدلايل|دلايل|الزهد|البعث|المعرفه|معرفه|الاداب|الدعوات|الاعتقاد|القراءه|المدخل|عذاب|اثبات|حياه|القضاء|فضايل|الخلافيات))",
    "nasaikubra": rf"النسايي?(?!{IN}(?:الكني|المجتبي|الصغري))|اصحاب السنن|الاربعه|السته(?! ا)|الجماعه(?! ا)",
    "abuyala": r"اب[وي] ?يعلي(?! ?الخليلي| ?القاضي| ?الفراء)",
    "daraqutni": rf"الدارقطني(?!{IN}(?:العلل|الافراد|الغرايب|غرايب|المؤتلف|الموتلف|الضعفاء|الرويه|النزول|الصفات))",
    "ibnabishaybah": rf"ابن ابي ?شيبه(?!{IN}(?:الايمان|العرش|الادب|الزهد))",
    "tayalisi": r"الطيالسي",
    "humaydi": rf"الحميدي(?!{IN}الجمع)",
    "tahawi": rf"الطحاوي(?!{IN}(?:المشكل|مشكل|شرح المشكل|شرح مشكل|احكام|مختصر|العقيده))",
    "ibnkhuzaymah": rf"ابن ?خزيمه(?!{IN}التوحيد)",
    "abdurrazzaq": rf"عبد ?الرزاق(?! ?بن|{IN}(?:التفسير|تفسيره|الامالي|جزء))",
    "ibnjarud": r"ابن ?الجارود",
}
CITE["humaydi"] = rf"الحميدي(?!{IN}الجمع)"
CITE = {k: re.compile(rf"(?<![ء-ي])[وف]?(?:{v})(?![ء-ي])") for k, v in CITE.items()}
TABARANI = re.compile(r"(?<![ء-ي])[وف]?الطبراني(?![ء-ي])")
TAB_IN = {"tabaranikabir": "الكبير", "tabaraniawsat": "الاوسط", "tabaranisaghir": "الصغير"}
VERB = re.compile(r"(?<![ء-ي])(?:و|ف|ثم |قد |وقد |كذا )?(?:اخرج|خرج|رو[اي]|علق|وصل)(?:ه|ها|هما|اه|وه|)(?![ء-ي])|(?<![ء-ي])و?عنه (?=[ء-ي])|(?<![ء-ي])و?من طريقه[ما]*(?![ء-ي])|(?<![ء-ي])و?كذا(?:لك)?(?![ء-ي])"
                  r"|متفق عليه")
LIST_END = re.compile(r"(?<![ء-ي])(?:(?:و)?(?:من|عن|في) (?:طريق|طرق|طريقين|حديث|وجه|وجهين|اوجه)|و?حدثنا|و?اخبرنا|ثنا|انا|نا|و?قلت|و?قال|و?ذكر|و?لفظه|بلفظ|بسند|باسناد|عن (?!ه)[ء-ي]+|من روايه|و?زاد|و?صححه)(?![ء-ي])|\.(?= )")
# ما بعده كلام على حديث آخر أو طريق أخرى
OTHER = re.compile(r"(?<![ء-ي])[وف]?(?:له شاهد|له شواهد|للحديث شاهد|للحديث شواهد|لل?حديث طرق? اخر|يشهد له|في الباب|شاهد(?:ه|ا)? من|له طريق|له طرق|للحديث طريق|للحديث طرق|طريق اخر[يي]|ومن حديث|قد (?:صح|ثبت|روي|جاء|ورد)|روي من|روي باسناد"
                   r"|المحفوظ|الصحيح ان|انما صح|يغني عنه|في معناه|مما يدل|خالفه|قد خالفه|تنبيه|الثابت|المعروف|وهو (?:في|عند) الصحيح|اصل الحديث|الحديث في الصحيح|الثانيه|الثاني ?:|يخالفه?|بخلاف)(?![ء-ي])")


def span_after(t, a, limit):
    m = LIST_END.search(t, a, limit)
    return m.start() if m else limit


def cited(t):
    """الكتب التي عزا إليها في النص المطويّ: {الكتاب: [الأرقام المذكورة بعد اسمه]}."""
    out = collections.defaultdict(list)
    for v in VERB.finditer(t):
        seg = t[v.start():span_after(t, v.end(), min(len(t), v.end() + 700))]
        names = []
        for b in BOOKS:
            if b in TAB_IN:
                continue
            names += [(m.start(), m.end(), (b,)) for m in CITE[b].finditer(seg)]
        for m in TABARANI.finditer(seg):
            tail = re.split(r"(?<![ء-ي])و(?=[ء-ي])(?!الا|الص|الك|ا?الم|في|«|\")", seg[m.end():m.end() + 160])[0]
            got = tuple(b for b, w in TAB_IN.items() if re.search(rf"(?<![ء-ي]){w}(?![ء-ي])", tail))
            if re.search(r"(?<![ء-ي])(?:معاجمه|الثلاثه)(?![ء-ي])", tail):
                got = tuple(TAB_IN)
            if not got and not re.match(rf"{IN}(?:الدعاء|مكارم|مسند|الشاميين|السنه|حديثه|جزء|الاحاديث|كتاب)", tail):
                got = ("tabaranikabir",)   # الإطلاق للكبير
            names.append((m.start(), m.end(), got))
        names.sort()
        for (a, e, bs), nxt in zip(names, [n[0] for n in names[1:]] + [len(seg)]):
            # أرقامه إلى الكتاب التالي، ولا يقطعها اسمان لموضع واحد («الشيخان»)
            nxt = next((n[0] for n in names if n[0] > a), len(seg))
            nums = [int(x) for x in re.findall(r"\d+", seg[e:nxt])]
            for b in bs:
                out[b] += nums
    return dict(out)


SYMBOLS = {"خ": ("bukhari",), "م": ("muslim",), "ق": SAHIHAYN, "د": ("abudawud",), "ت": ("tirmidhi",), "ن": ("nasai", "nasaikubra"), "ه": ("ibnmajah",),
           "3": ("abudawud", "tirmidhi", "nasai", "nasaikubra"), "4": SUNAN + ("nasaikubra",), "حم": ("ahmad",), "ك": ("hakim",), "طب": ("tabaranikabir",),
           "طس": ("tabaraniawsat",), "طص": ("tabaranisaghir",), "هق": ("bayhaqi",), "قط": ("daraqutni",), "عب": ("abdurrazzaq",), "ش": ("ibnabishaybah",),
           "ع": ("abuyala",), "البزار": ("bazzar",), "الطيالسي": ("tayalisi",), "الطحاوي": ("tahawi",), "مالك": ("malik",), "الدارمي": ("darimi",),
           "الحميدي": ("humaydi",), "خز": ("ibnkhuzaymah",), "خزيمه": ("ibnkhuzaymah",), "الجارود": ("ibnjarud",)}


def symbols(s):
    """رموز الجامع بين المعكوفين. و«هق في الدلائل» و«ك في تاريخه» ليسا كتابينا."""
    t = re.findall(r"[ء-ي]+|\d+", fold(s))
    out = set()
    for i, x in enumerate(t):
        if x in SYMBOLS and not (i + 1 < len(t) and t[i + 1] == "في") and not (i and t[i - 1] in ("في", "بن", "ابو", "انس")):
            out |= set(SYMBOLS[x])
    return out


# ————— أسماء الصحابة —————
FULL = {"جابر": "بن_عبدالله", "انس": "بن_مالك", "معاذ": "بن_جبل", "عمر": "بن_الخطاب", "علي": "بن_ابو_طالب", "عثمان": "بن_عفان", "سعد": "بن_ابو_وقاص", "اسامه": "بن_زيد",
        "سهل": "بن_سعد", "البراء": "بن_عازب", "عمار": "بن_ياسر", "حذيفه": "بن_اليمان", "بلال": "بن_رباح"}
ABD = {"بن_عباس", "بن_عمر", "بن_عمرو", "بن_مسعود", "بن_الزبير"}
NOISE = set("رضي الله عنه عنها عنهما عنهم تعالي النبي صلي عليه وسلم رسول زوج صاحب مولي خادم امير المومنين ام_المومنين معا مرسلا مرفوعا موقوفا مثله نحوه به ايضا وهو هو".split())


def name(s):
    """اسم على صورة واحدة: «عبد الله بن عمر» و«ابن عمر» {عبدالله، بن_عمر}، و«أبي هريرة» {ابو_هريره}."""
    t, out, i = [x for x in glue(tokens(s))], [], 0
    while i < len(t):
        x, y = t[i], ""
        while x in ("بن", "ابن", "ابو", "ابي", "ابا", "ام", "بنت") and i + 1 < len(t):
            y += {"بن": "بن_", "ابن": "بن_", "ابو": "ابو_", "ابي": "ابو_", "ابا": "ابو_", "ام": "ام_", "بنت": "بنت_"}[x]
            i += 1
            x = t[i]
        w = y + x
        if w not in NOISE and x not in NOISE:
            out.append(w)
        i += 1
    out = out[:5]
    if len(out) == 1:
        if out[0] in FULL:
            out.append(FULL[out[0]])
        elif out[0] in ABD:
            out.insert(0, "عبدالله")
    return frozenset(x.removeprefix("ال") for x in out)


def same(a, b):
    if not a or not b:
        return False
    if a <= b or b <= a:
        return True
    one = a if len(a) == 1 else b if len(b) == 1 else None
    return False if one is None else one == {"عبدالله"} and any(x in ABD for x in a | b)


TX = r"(?:و?عن|سمعت|سمع|انه سمع|انها سمعت|و?حدثني|و?حدثنا|و?حدثتني|و?حدثه|و?حدثهم|و?اخبرني|و?اخبرنا|و?اخبرتني|و?اخبره|و?اخبرهم|اخبرته|حدثته|ثنا|نا|انا|ان|سالت|سال|رايت|راي|اتيت|لقيت|قال لي)"
KIN = r"(?:(?:ابن|ابي|ابو|ابا|ام|عبد|بنت) )*"
NAME = (r"((?!(?:النبي|رسول|نبي|الله|هذا|ذلك|من|ما|قال|كان|كنا|لا|امرا|لما|صلاه|شيء|غير|بعض|كل|منه|منها|عنه|عنها|انه|انها|انهم|اني|له|لي|لها|كيف|هل|قلت|شهد)(?![ء-ي]))" + KIN + r"[ء-ي]+(?: ا?بن " + KIN + r"[ء-ي]+| بنت " + KIN + r"[ء-ي]+| ال(?!نبي|له)[ء-ي]+)*)")
TAIL = re.compile(r"(?:^|[^ء-ي])(?=" + TX + r" " + NAME + r")")
PROPHET = re.compile(r"(?<![ء-ي])(?:مولي|زوج|خادم|صاحب|اصحاب|عم|ابنه|بنت) (?:النبي|رسول الله|نبي الله)(?: صلي الله عليه وسلم)?")


TAIL_PROSE = re.compile(r"(?:^|[^ء-ي])(?=(?:و?عن|سمعت|سمع|و?حدثني|رايت|راي|حديث) " + NAME + r")")


def last_name(isnad, tail=TAIL):
    """آخر من روى عنه الإسناد قبل النبي ﷺ أو قبل المتن. و«عن أبيه» يُرد إلى نسب الابن، و«عن جده» إلى المعروف منه، وإلا None."""
    s = re.sub(r"[^ء-ي ،,.:؛\"«»()\-]", " ", fold(isnad))
    s = PROPHET.sub(" ", s)
    m = re.search(r"(?<![ء-ي])(?:النبي|رسول الله|نبي الله)(?![ء-ي])", s)
    s = flat(s[:m.start()] if m else s)
    found = [m for m in tail.finditer(s)]
    if not found:
        return None
    n = found[-1][1]
    if re.fullmatch(r"(?:ابيه|اباه|ابوه|ابي|جده|جدته|امه|عمه|عمته|خالته|اخيه|جدي|عمي|امي|ابيها|جدها|امها|عمها|ابيهم)", n):
        if re.search(r"عمرو بن شعيب", s):
            return name("عبد الله بن عمرو")
        if re.search(r"بهز بن حكيم|حكيم بن معاويه", s):
            return name("معاوية بن حيدة")
        if re.fullmatch(r"(?:ابيه|اباه|ابوه|ابي)", n) and len(found) > 1:
            son = found[-2][1]
            if son == "سالم" or "سالم بن عبد" in son:
                return name("ابن عمر")
            m = re.search(r"(?<![ء-ي])ا?بن ((?:ابي |عبد ?|ام )?[ء-ي]+(?: ا?بن (?:ابي )?[ء-ي]+)?)", son)
            return name(m[1]) if m else None
        return None
    return name(n)


def named(s):
    """الصحابي في كلامه: «عن أبي هريرة وأبي سعيد» اسمان."""
    s = re.sub(r"\(.*?\)", " ", fold(s))
    if re.search(r"(?<![ء-ي])عن (?!النبي|رسول)", s):
        x = last_name("عن " + s, TAIL_PROSE)
        return [x] if x else []
    parts = re.split(r" و(?=(?!اثله|ابصه|ايل|حشي|هب)[ء-ي])| - |،", s)
    return [x for x in map(name, parts) if x]


# «عن فلان مرفوعا»، «عن فلان قال: قال رسول الله»


# ————— عبارة الحكم —————
WORDS = r"(?:صحيح|حسن|ضعيف|موضوع|منكر|شاذ|باطل|لا اصل|لا يصح|كذب|جيد|قوي|مرسل|موقوف|مقطوع|معضل|منقطع|متواتر|مضطرب|واه)"
WEAKEN = re.compile(r"(?<!\w)(?:مرفوعا|موقوفا|بهذا (?:اللفظ|التمام|السياق|الطول|المتن)|بهذه|بهذ ا\w*|بهذ|بزيادة|بذكر|بذ كر|بذلك|بجملة|بالشطر|أوله|بلفظ|بتمامه|المعنى|باللفظ|بمعناه|بغير هذا|عنه|عنهما|أو)(?!\w)")


def verdict_line(s):
    """سطر الحكم في رأس الكلام، إلى أول التخريج."""
    s = flat(re.sub(r"\[\d+\]|\(\*+\)|\(\d\)", " ", s))
    s = re.split(r"(?<!\w)[(«\"]?(?:رواه|أخرجه|أخرجوه|ورواه|وأخرجه|أورده|أخرجها|رواها|علقه|عزاه|ذكره|هو من حديث|وهو يروى|يروى|روي|وهو من حديث|قال في|اخرجه|ووقع|وقد|وفيه|من حديث|فيه|ورد)(?!\w)", s)[0]
    return s.strip(" .،:؛*-–—!…")


def grade_of(v, forced=None):
    """تصنيف عبارته. وما قيّده بلفظ أو رفع أو وقف معه qualified."""
    if forced:
        g = grade(forced[1]) or "jayyid"
        g = "hasan_sahih" if "حسن صحيح" in v else g
        return (g, None, None, [], False) if forced[0] == "hadith" else (None, g, None, [], False)
    v = re.sub(r"(?<!\w)كذب(?!\w)", "مكذوب", v)
    v = re.sub(r"(?<!\w)(ال)?اسناد", r"\1إسناد", re.sub("إسماده", "إسناده", v))
    v = re.sub(r"(?<!\w)[وفب]*(?:هذا )?(?:إسناده?|سنده?)(?= )", "إسناده", v)
    v = re.sub(r"إسناده مرسل صحيح", "إسناده صحيح مرسل", v)
    v = re.sub(r"^وهو (?=ضعيف|حسن|صحيح|واه)", "", v.replace("إسنادها ", "إسناده "))
    v = re.sub(r"^(موقوف|مرسل|مقطوع) و?(ضعيف جدا|ضعيف|صحيح|حسن|موضوع|باطل)", r"\2 \1", v)
    had, isn, gen, flaws, q = classify(v)
    if gen:
        had, gen = gen, None
    if (had or isn) == "daif" and re.search(r"إسناده? جدا|الإسناد جدا", v):
        had, isn = had and "daif_jiddan", isn and "daif_jiddan"
    q = q or (isn and re.search(r"(?<!\w)(?:إلى|لكن\w*|ولكن\w*)(?!\w)", v))
    return had, isn, gen, flaws, bool(q or WEAKEN.search(v))


QUOTE = re.compile(r"\"[^\"]*\"|«[^»]*»")
HAD = r"(?:صحيح لغيره|صحيح بشواهده|حسن لغيره|حسن صحيح|حسن بشواهده|صحيح|حسن)"
WAYS = (r"(?:بمجموع (?:هذه )?(?:الطرق|طرقه|الطريقين|الروايات|الشواهد)|بهذه (?:الطرق|الشواهد|المتابعات|المتابعة)|بمجموعها|بمجموعهما|بطرقه|بشواهده|بهذا الشاهد|بهذين الشاهدين|بذلك|به|عندي|على هذا|بلا (?:ريب|شك)|على كل حال"
        r"|إذن|إذا|على الأقل|من هذا الوجه)")
ON_HADITH = re.compile(rf"(?<!\w)(?:(?:وبالجملة|وجملة القول|والخلاصة|وخلاصة القول)(?: أن| فإن)?،? ?)?[وف]?(?:هذا )?الحديث(?: {WAYS})*،? ({HAD})(?!\w)(?! مسلم| البخاري| أبي| ابن| الجامع| الإسناد| السند)(?: (?:لغيره|بلا ريب|بلا شك|ثابت|{WAYS}|إن شاء الله(?: تعالى)?|على شرط \w+))*")
ON_ISNAD = re.compile(r"(?<!\w)(?:[وف]?هذا (?:إسناد|سند)|[وف]?(?:إسناده|سنده)|[وف]?هو (?:إسناد|سند)) ((?:حسن|صحيح|جيد|قوي|لا بأس به|ضعيف جدا|ضعيف|واه|موضوع))(?!\w)(?: (?:صحيح|لغيره|لذاته|جدا|رجاله (?:كلهم )?ثقات|على شرط (?:الشيخين|البخاري|مسلم|الستة|الجماعة|الصحيح|الصحيحين)|إن شاء الله(?: تعالى)?))*(?= |[^\w]|$)")
WEAK_WORDS = ("ضعيف", "ضعيف جدا", "واه", "موضوع")
# بعد حكمه ما يقيده: «وهذا إسناد حسن، لولا عنعنة فلان»
HEDGE = re.compile(r"(?<!\w)(?:لولا|لو|إن كان|إن سلم|إن ثبت|إذا كان|إلا أن\w*|لكن\w*|ولكن\w*|غير أن\w*|في (?:المتابعات|الشواهد)|دون|والصواب|والمحفوظ|مرسل|موقوف|منقطع|إلى|عن|ظاهر\w*|ليس|بلفظ|إلا)(?!\w)")
QUOTED_BY = re.compile(r"(?<!\w)[وف]?(?:قال|كقول|قول|نقل|ذكر|جزم|زعم)(?:ا|وا|ه)? (?:الترمذي|الحاكم|الهيثمي|المنذري|الحافظ|الذهبي|البوصيري|العراقي|المناوي|الشيخ|ابن \w+|الدارقطني|البزار|البيهقي|أبو نعيم|الطبراني|النووي|السيوطي|أحمد|المعلق\w*)[^.؛]*")


def said_in_sahiha(body):
    """جمل حكمه في الصحيحة: (على الحديث، على إسناد أول تخريجه، الكلام الذي سبق حكم الإسناد). والجملة المقيدة تُترك."""
    t = QUOTE.sub("…", flat(body))
    t = QUOTED_BY.sub(" ", t)
    had = isn = None
    m = re.match(r"\W*(صحيح لغيره|حسن لغيره|حسن صحيح|صحيح|حسن)\s*[.،]", t)   # صدّر به كلامه
    if m:
        had = m[1], m[1]
    for m in ON_HADITH.finditer(t):
        if not HEDGE.match(t[m.end():].lstrip(" ،")) and not re.search(r"(?<!\w)(?:أن|إن|لأن|كون|هل|ليس|لا يعني|يكون|جعل|فيكون|هذا) $", t[max(0, m.start() - 12):m.start()]):
            had = m[0], m[1]
            break
    f = OTHER.search(t.translate(FOLD))
    first = (t[:f.start()] if f else t)[:3000]
    m = ON_ISNAD.search(first)
    if m and not HEDGE.search(re.split(r"[.؛]", t[m.end():m.end() + 160])[0]):
        isn = m[0], m[1], first[:m.start()]
    return had, isn


def tidy(v):
    return re.sub(r"^\W+", "", flat(v)).strip(" .،:؛…(-")


# ————— الكتب، كتابًا كتابًا —————
def entry(work, n, verdict, matn, comps, att, forced=None, chain=None, says=None, own=False, up=None):
    """`forced` (الحقل، التصنيف) لما أُخذ من جملة في أثناء الكلام، و`chain` الإسناد الذي حكم عليه، و`says` أول تخريجه، و`own` كتابه على الكتاب نفسه، و`up` أن حكمه على المرفوع."""
    verdict = re.sub(r"(?<=[ء-ي])\d$", "", flat(verdict))   # رقم حاشية التصق به
    cut = work in ("sahih_jami", "daif_jami", "sahih_targhib", "daif_targhib") and bool(re.search(r"\. ?\.|…", matn))   # حذف من الحديث ما لم يحكم عليه
    if up is None:
        up = work in ("sahih_jami", "daif_jami", "daifa") or work in ("sahih_targhib", "daif_targhib") and "ﷺ" in matn
    return {"up": up and "موقوف" not in verdict, "cut": cut, "work": work, "n": n, "text": verdict, "m": matn, "comps": comps, "att": att, "forced": forced, "chain": chain, "says": says, "own": own}


def jami(work):
    t = text_of(10757) if work == "sahih_jami" else clean("\n".join(p["text"] for p in raw(1663)))
    pat = r"^\s*(\d+) ?- ?(?:\d+ ?- ?)?(?=[«\"“])" if work == "sahih_jami" else r"^\s*(\d+) ?- ?(?=\S)"
    for n, _, b in entries(t, pat):
        if work == "sahih_jami":
            m = re.search(r"\n?\s*\(((?:صحيح|حسن|ضعيف|منكر|شاذ)[^)\n]*)\)", b)
            if not m:
                continue
            matn, v, rest = b[:m.start()], m[1], b[m.end():]
            g = re.match(r"(.*[»\"”])[ .\d]*(\[[^\]]+\]\s*،?\s*عن.*)$", matn, re.S)
            if g:   # رموزه قبل الحكم في بعض المواضع
                matn, rest = g[1], g[2] + " " + rest
        else:
            m = re.search(r"\n\s*(?=\()", b)
            vs = re.findall(r"^\s*(?:<?s0>?)?\s*\(((?:ضعيف|موضوع|منكر|شاذ|باطل|لا أصل)[^)\n]*)\)", b, re.M)
            if not m or not vs:
                continue
            matn, v, rest = b[:m.start()], vs[-1], re.split(r"\n_{5,}", b[m.end():])[0]
        rest = flat(rest)
        groups = re.findall(r"[\[(]([^\])]+)[\])]\s*،?\s*عن ([^\[(.]+)", rest)
        extra = re.search(r"\d{2,}[^:\[]{0,25}: ?([^\[\-–—.]+)(?=\.|$)", rest.split("عن", 1)[-1]) if len(groups) == 1 else None
        for i, (s, who) in enumerate(groups):
            att = symbols(s) | (symbols(extra[1]) if extra else set())
            who = re.split(r" (?:مرسلا|معا|موقوفا|مرفوعا)|\d", who)[0]
            if att:
                yield entry(work, n, v, matn, named(who), {b: [] for b in att})


def targhib(work):
    before = []   # صحابي الحديث السابق، لقوله «وعنه»
    for n, m, b in entries(text_of(WORKS[work][0]), r"^\s*(\d+) ?- ?\(\d+\) ?(?=\[)"):
        g = re.match(r"\[([^\]]+)\]\s*(?:\(\^?\d+\))?\s*(.*)", b, re.S)
        if not g or not re.search(WORDS, g[1].translate(FOLD)):
            continue
        body = re.sub(r"\(\^\d+\)", " ", g[2])
        r = re.search(r"(?<!\w)(?:و?رواه|أخرجه)(?!\w)", body)
        if not r:
            continue
        head, tak = body[:r.start()], body[r.start():]
        again = re.match(r"\s*وعن(?:ه|ها|هما)(?!\w)", head)
        w = again or re.match(r"\s*و?(?:عن|روي عن) ([^:\n\"]+?)(?= (?:قال|قالت|أن|أنه|أنها|يرفعه|عن النبي|عن رسول|قالا|يبلغ|رفعه|في قوله)(?!\w)|[،:\n\"]|$)", head)
        if not w:
            continue
        who = before if again else [last_name("عن " + w[1])] if re.search(r" عن (?:أبيه|جده|[^و]*$)", w[1]) else named(w[1])
        before = [x for x in who if x]
        tak = re.sub(r"،? ?(?:وتقدم لفظه|وتقدم) ?\[[^\]]*\]", " ", tak)
        cut = re.search(r"\n\s*(?:وفي (?:رواية|أخرى|لفظ)|وزاد)", head)
        tak = re.split(r"\n\s*(?:وفي (?:رواية|أخرى|لفظ)|ورواه [^\n]{0,60}من حديث|وتقدم|قال (?:الحافظ|المملي))", tak)[0]
        yield entry(work, n, g[1], head[w.end():cut.start() if cut else len(head)], [x for x in who if x], cited(fold(tak)))


def chain_of(before):
    """الرواة الذين سماهم قبل حكمه على الإسناد، من أول «من طريق» أو «عن»."""
    t = fold(before)
    m = re.search(r"(?<![ء-ي])(?:من (?:طريق|طرق عن|طريقين عن)|عن|حدثنا|ثنا|اخبرنا)(?![ء-ي])", t)
    if not m:
        return None
    return t[m.start():m.start() + 700]


def prose_companion(t):
    """أول صحابي يذكره في تخريجه: «عن أبي هريرة مرفوعا»، «عن أنس قال: قال رسول الله»."""
    m = re.search(r"(?<![ء-ي])(?:مرفوعا|رفعه|يرفعه|(?:ف?ذكره|الحديث)|(?:قال|ان|عن|سمعت|سمع|راي|رايت) ?:? ?(?:ان )?(?:رسول|النبي|نبي))(?![ء-ي])", t)
    if not m:
        return None
    return last_name(t[:m.start()][-400:], TAIL_PROSE)


def main_part(t):
    """من تخريجه ما قبل الكلام على الشواهد والطرق الأخرى."""
    m = OTHER.search(t, 40)
    return t[:m.start()] if m else t


def matn_and_rest(b):
    m = re.match(r"\s*([\"«“(])(.*?)(?:[\"»”)]\s*[.:]?\s*:?\s*\n|[»)]\s*\.\s*:?)", b, re.S)
    if m and len(m[2]) > 8:
        return m[2], b[m.end():]
    return None, None


def daifa():
    for n, _, b in entries(text_of(12762), r"^\s*(\d{1,4}) ?- ?(?=[\"«“(])"):
        matn, rest = matn_and_rest(b)
        if not matn:
            continue
        line = next((x for x in rest.split("\n") if x.strip()), "")
        if not re.match(rf"\W*{WORDS}", line.translate(FOLD)):
            continue
        v = verdict_line(line)
        t = main_part(fold(rest))
        c = prose_companion(t)
        yield entry("daifa", n, v, matn, [c] if c else [], cited(t[:2500]), says=t[:1500])


def sahiha():
    for n, _, b in entries(text_of(9442), r"^\s*(\d{1,4}) ?- ?(?=[\"«“(])"):
        matn, rest = matn_and_rest(b)
        if not matn:
            continue
        t = main_part(fold(rest))
        c = prose_companion(t)
        att = cited(t[:2500])
        had, isn = said_in_sahiha(rest)
        if had:
            yield entry("sahiha", n, tidy(had[0]), matn, [c] if c else [], att, ("hadith", had[1]), says=t[:1500])
        if isn and isn[1] not in WEAK_WORDS:
            yield entry("sahiha", n, tidy(isn[0]), matn, [c] if c else [], cited(fold(isn[2])), ("isnad", isn[1]), chain_of(isn[2]), says=t[:1500])


def irwa():
    for n, _, b in entries(text_of(22592), r"^\s*(?:\* ?)?\(?(\d{1,4})\)?\W{0,6}(?=[(«\"ح])"):
        s = re.search(r"^ ?\* ?(\S.*)$", b, re.M)
        if not s:
            continue
        head, line, rest = b[:s.start()], s[1], b[s.start():]
        if not re.match(rf"\W*{WORDS}", line.translate(FOLD)):
            continue
        h = re.split(r"(?<!\w)(?:رواه|متفق عليه|رواهما|أخرجه|أخرجاه|رواهن)(?!\w)|\(ص ?\d", head)[0]
        q = re.search(r"[\"«](.*)[\"»]", h, re.S)
        if not q or re.search(r"[\"»][^\"«»]{0,40}(?<!\w)(?:وفي (?:لفظ|رواية)|ولفظ|وقوله|وقال)(?!\w)", h):
            continue
        w = re.match(r"\W*(?:و?حديث|و?لحديث|و?عن|و?قول|و?لقول|و?روى|وفى حديث) ([^:\"«]+?)(?: مرفوعا| أن| قال| قالت| فى| في|:|\")", h)
        t = main_part(fold(rest))
        who = named(w[1]) if w else []
        if not who:
            c = prose_companion(t)
            who = [c] if c else []
        yield entry("irwa", n, verdict_line(line), q[1], who, cited(t[:2500]), says=t[:1500], up=bool(re.search(r"ﷺ|مرفوع|^\W*(?:و?(?:ل|وفى )?حديث|و?قوله)(?!\w)", h)))


def ghaya():
    for n, _, b in entries(text_of(682), r"^\s*(\d+) ?- ?(?=\()"):
        g = re.match(r"\(([^)]+)\)\s*(.*)", b, re.S)
        if not g or not re.match(WORDS, g[1].translate(FOLD)):
            continue
        body = g[2].replace("(ص)", "ﷺ").replace("روا ه", "رواه")
        r = re.search(r"(?<!\w)(?:(?:صحيح|حسن|ضعيف)[^\n]{0,30} )?(?:رواه|أخرجه|أخرجاه|متفق عليه)(?!\w)", body)
        if not r:
            continue
        head, t = body[:r.start()], fold(body[r.start():])
        w = re.match(r"\s*(?:عن|حديث) ?(.+?)(?= (?:قال|أن|سمعت|قالت|مرفوعا|عن|في|جاء)(?!\w)|:)", head)
        q = re.search(r"(?<![ء-ي])من حديث ([^.،:]+?)(?= (?:قال|مرفوعا|واسناد|وقال|و?صحيح|بلفظ|ان|وله|وهو)(?![ء-ي])|[.،:]|$)", t)
        who = named(w[1]) if w else named(q[1]) if q else []
        head = head[w.end():] if w else re.sub(r"^\s*(?:وقد |و|ف)?(?:قال|كان|يقول|قوله|والرسول)[^:\n]{0,25}ﷺ[^:\n]{0,10}:?", " ", head)
        yield entry("ghaya", n, g[1], head, who, cited(t), says=t[:600])


HIDAYA = {"البخاري": "bukhari", "مسلم": "muslim", "ابو داود": "abudawud", "الترمذي": "tirmidhi", "النسايي": "nasai", "ابن ماجه": "ibnmajah", "احمد": "ahmad", "مالك": "malik", "الدارمي": "darimi"}


def hidaya():
    """حواشي الشيخ على تخريج ابن حجر. وما ختم بـ(ع) لمحققه علي الحلبي، فلا يؤخذ. والحاشية على اسم كتاب حكم على ما في ذلك الكتاب."""
    out = []
    for k, p in enumerate(raw(12115)):
        body, *foot = re.split(r"\n_{5,}", p["text"])
        foot = clean("\n".join(foot))
        notes = {m[1]: m[2] for m in re.finditer(r"\(\^(\d+)\)(.*?)(?=\n\(\^\d+\)|\Z)", foot, re.S)}
        out.append(re.sub(r"\(\^(\d+)\)", lambda m: f" ⟦{flat(notes.get(m[1], ''))}⟧ ", clean(body)))
    t = "\n".join(out)
    for n, _, b in entries(t, r"^\s*(\d{1,4}) ?- ?(?=\S)"):
        head, dot, tak = b.partition("•")
        if not dot:
            continue
        tak = tak.split("\n\n")[0]
        w = re.match(r"\s*و?(?:عن|قال|قالت) (.+?)(?= ?[:،]| (?:قال|قالت|أن|أنه|أنها|عن النبي)(?!\w)| - )", head)
        who = named(w[1]) if w else []
        m = re.search(r"(?<!\w)(?:عن|من حديث) ([^،.⟦\[]+)", QUOTE.sub(" ", re.sub(r"⟦[^⟧]*⟧", " ", tak)))
        who = who or (named(m[1]) if m else [])
        matn = re.sub(r"⟦[^⟧]*⟧|\[\d+\]", " ", head[w.end():] if w else head)
        for m in re.finditer(r"((?:[ء-ي]+ )?[ء-ي]+)\s*⟦([^⟧]+)⟧\s*(?:[\[(]([^\])]*)[\])])?", tak):
            b_ = next((v for k, v in HIDAYA.items() if re.search(rf"(?<![ء-ي])و?{k}$", fold(m[1]))), None)
            v = hidaya_verdict(m[2])
            if b_ and v:
                yield entry("hidaya", n, v, matn, who, {b_: [int(x) for x in re.findall(r"\d+", m[3] or "")]}, own=True)


def hidaya_verdict(note):
    """أول حاشيته إن كان حكمًا، بعد ما ينقله من كلام الترمذي وغيره: «قلت: إسناده ضعيف جدا؛ من أجل فلان»."""
    if "(ع)" in note:
        return None
    t = flat(QUOTE.sub("", note))
    t = t[t.index("قلت:") + 4:] if "قلت:" in t else t
    t = re.sub(r"^\W+", "", t)
    if not re.match(r"(?:و?هو )?(?:و?(?:ب?إسناده?|ب?سند|و?سنده|حديث|هذا إسناد))? ?(?:صحيح|حسن|ضعيف|جيد|منكر|شاذ|موضوع|واه)(?!\w)", t):
        return None
    parts = re.split(r"(?<=[.؛])\s*", t)
    v = parts[0]
    if len(parts) > 1 and re.match(r"(?:و?لكن|إلا|و?الحديث|وهو حديث|بل|دون)", parts[1]):
        v += " " + parts[1]
    v = re.split(r"،(?!\s*و?(?:لكن|إلا|دون|أو|هو|حديث|رجاله|حسن|صحيح|ضعيف|منكر|شاذ|جيد|بل)(?!\w))", v)[0]
    return re.split(r"(?<!\w)(?:كما (?:بينته|حققته|قال|هو)|وقد (?:خرجته|بينت|بسطت)|وهو مخرج|انظر|وصححه|وقال|ورواه|ووقع فيه)(?!\w)", v)[0].strip(" .،:؛")


REFS = (r"(?:ابن ماج|الإرواء|الارواء|إرواء|المشكاة|مشكاة|صحيح أبي|ضعيف أبي|صحيح الجامع|ضعيف الجامع|الضعيفة|الصحيحة|التعليق|الترمذي \d|الروض|مختصر|المصدر|و?انظر|و?تقدم|و?سيأتي|و?مضى|تخريج"
        r"|الأحكام|أحكام|سبل|صلاة التراويح|صحيح سنن|ضعيف سنن|صحيح ابن|جزء|تيسير|هو في|هذا رقم|برقم|رقم|ق|م|خ|البخاري|مسلم|حجة|آداب|نقد|ظلال|غاية|فقه|تمام|حجاب|شرح|تحريم|الظلال|ص \d)")


def sunan_verdict(v):
    """حكمه بين القوسين مع قيده إن قيّد، بلا إحالاته: «شاذ بذكر التشهد - الإرواء 403»."""
    v = re.split(r"\)?\s*(?:\(\^?\d|\[)|»|\)\s*\.?\s*$|\) ?[-–]", flat(v))[0]
    v = re.split(rf"\s*(?:[-–،:]|\"|\() ?\"? ?{REFS}(?!\w)|\s*\d+ ?[/)]", v)[0]
    v = re.sub(rf"^((?:ضعيف|صحيح|منكر|شاذ|حسن|موضوع)(?: جدا)?) {REFS}.*", r"\1", v)
    v = re.split(r"(?<=[\"\w]) [-–] ?(?:ابن ماجه|الترمذي)(?!\w)|\)?\.? ?(?<!\w)[قمخ](?: ?[-–]|$)|\) (?:الترمذي|الصحيحة) \d", v)[0]
    v = re.sub(r"^([^()]*)\)", r"\1", v)   # قوس الحكم الذي أُغلق قبل قيده
    v = v.strip(" .،:؛-–(")
    v = v + ")" * (v.count("(") - v.count(")"))
    return "" if re.match(r"(?:صحيح|ضعيف) (?:الجامع|أبي|سنن|ابن)", v) else v


def sunan_books():
    """كتبه على السنن أنفسها. وأحكامها على أسانيد الكتاب."""
    G = r"(?:صحيح|حسن|ضعيف|موضوع|منكر|شاذ|باطل|لا أصل|لم أجد)"
    for work, pat, col in (("sahih_nasai", r"^\s*(\d{1,4}) ?- ?(?=\S)", "nasai"), ("daif_nasai", r"^\s*\d{1,3} ?- ?(\d{1,4})(?=\D)", "nasai"),
                           ("daif_tirmidhi", r"(?<!\d)\d{1,3} ?- ?(\d{1,4}) (?:\(\d+\) )?(?=حدثنا|أخبرنا|وحدثنا|حدثني)", "tirmidhi")):
        for n, _, b in entries(text_of(WORKS[work][0]), pat):
            v = re.findall(rf"^\s*\(({G}[^\n]*)", b, re.M)
            if v and sunan_verdict(v[0]):
                yield entry(work, n, sunan_verdict(v[0]), b[:b.find("(" + v[0])], [], {col: [int(n)]}, own=True)
    for work in ("sahih_abidawud", "daif_abidawud"):
        for n, _, b in entries(text_of(WORKS[work][0]), r"^\s*(\d{1,4})(?:/\d+)? ?(?:\(\*\) ?)?[-–] ?(?=\S)"):
            m = re.search(r"\(قلت: (.{4,900}?)\)[ .]*(?=\n|$)", b, re.S)
            if m:
                iss = re.search(r"إسناده: (.{0,600})", b, re.S)
                yield entry(work, n, re.split(r"\. (?=وقد|وأخرج|ورواه)|،? (?:و|كما |وكذا |وكذلك )(?:قال|صححه|قواه|حسنه|أخرجه|رواه|وافقه|سكت|أقره)(?!\w)|؛ ?\w+: هو ", flat(m[1]))[0], b[:m.start()], [], {"abudawud": []}, chain=fold(iss[1]) if iss else None, own=True)


def all_entries():
    out = []
    for g in (jami("sahih_jami"), jami("daif_jami"), targhib("sahih_targhib"), targhib("daif_targhib"), daifa(), sahiha(), irwa(), ghaya(), hidaya(), sunan_books()):
        out += [e for e in g if e["att"] and e["text"]]
    return out


# ————— المطابقة بأحاديثنا —————
RECORDS = {}
NUMBER = re.compile(r"(?:واحد|اثن|ثلاث|اربع|خمس|ست|سبع|ثمان|تسع|عشر|ماي?ه|ميه|مايه|الف|نصف|ثلث|ربع|سدس|ثمن|مرتين|مره)")
NEG = set("لا ليس لم لن غير الا ما".split())
REMARK = re.compile(r"(?<![ء-ي])(?:لم يروه?|لا يرو|لا نعلم|ولا نعلم|و?هذا (?:حديث|الحديث|اسناد|الاسناد)|تفرد|قال ابو (?:القاسم|عيسي|داود|عبد الرحمن|بكر|عبد الله|الحسن|محمد|علي|جعفر)|وقد روي|لم يسند|هكذا روا|و?رواه|و?اخرجه|و?اخرجاه|قال الشيخ|لفظ حديث|صحيح علي"
                    r"|و?كذلك روا|قال ابن وهب|حدثنا|واخبرنا|اخبرنا|وحدثنا|و?في روايه|زاد|قال سفيان|قال مالك|تابعه|قال البخاري|قال شعبه)(?![ء-ي])")


def load_records(books):
    have = set()
    for b in SUNAN + ("ibnkhuzaymah",):
        for line in (ROOT / "gradings" / f"{b}.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["by"] == "albani" and r.get("source") != "albani-works":   # ما خرج من هنا لا يمنع نفسه في البناء التالي
                have.add(r["id"])
    for b in books:
        rows, index = [], collections.defaultdict(set)
        for r in load(b):
            if not r.get("id") or not (r.get("text") or "").strip():
                continue
            c = content(tokens(r["text"]))
            if len(c) < 3:
                continue
            i = len(rows)
            rows.append((r, c, r["id"] in have))
            for g in zip(c, c[1:]):
                index[g].add(i)
        RECORDS[b] = rows, index


SPLIT = {}


def parts_of(r):
    """(إسناد السجل، كلمات متنه)، بلا كلام المؤلف بعده."""
    if r["id"] not in SPLIT:
        s = split({**r, "text": MARKS.sub("", r["text"]), "matn": MARKS.sub("", r["matn"]) if isinstance(r.get("matn"), str) else None})
        SPLIT[r["id"]] = s.get("isnad") or "", s.get("matn")
    return SPLIT[r["id"]]


def norm(t):
    """كلمات المتن بلا ما يتغير بين النسخ: واو العطف وفاؤها، و«مئة» و«مائة»."""
    return [{"مايه": "ميه", "ماه": "ميه"}.get(x, x) for x in t]


def loose(a, b):
    return a == b or a.lstrip("وف") == b.lstrip("وف") or a.rstrip("اه") == b.rstrip("اه")


# كلمات يتغير بها الحكم أو الحديث: «من صام رمضان» غير «من قام رمضان»، و«مع كل وضوء» غير «مع كل صلاة»
APART = [set(x.split()) for x in ("قام صام", "قيام صيام", "اول اخر", "ركعه ركعتين", "وضوء صلاه", "ذهب ورق فضه", "شعبان عده", "يمين يسار شمال", "قبل بعد", "ليل نهار", "حلال حرام", "خف نصل حافر",
                                  "اولاهن احداهن اخراهن", "يتوضا يغتسل", "ميت مريض", "ايمان اسلام", "حر عبد", "بكر ثيب", "ظهر عصر مغرب عشاء فجر", "مشرق مغرب", "مكه مدينه", "حج عمره")]


def bare(w):
    """الكلمة بلا واو ولا فاء ولا حرف جر ولا أداة تعريف."""
    return re.sub(r"^[وف]?(?:لل|[بلك]?ال(?=..))?", "", w)


def apart(miss, extra):
    """أفي موضع الخلاف كلمتان متقابلتان؟"""
    a, b = {bare(x) for x in miss}, {bare(x) for x in extra}
    return any(s & a and s & b - a for s in APART)


def compare(m, t):
    """(نصيب متنه في متننا، ونصيب متننا منه، وكثافته، وأهو سليم من فرق في عدد أو نفي)."""
    blocks = [x for x in difflib.SequenceMatcher(None, m, t, autojunk=False).get_matching_blocks() if x.size]
    if not blocks:
        return 0, 0, 0, False, 0, 0
    big = max(blocks, key=lambda x: x.size)
    blocks = [x for x in blocks if x.size > 1 or abs((x.b - x.a) - (big.b - big.a)) <= 6]
    hit = {x.a + k for x in blocks for k in range(x.size)}
    used = {x.b + k for x in blocks for k in range(x.size)}
    lo, hi = blocks[0].b, blocks[-1].b + blocks[-1].size
    # كلمة قريبة الرسم في الموضع نفسه ليست فرقًا
    near = {j for j in range(lo, hi) if j not in used}
    miss = []
    for k in range(len(m)):
        if k in hit:
            continue
        w = next((j for j in sorted(near) if loose(m[k], t[j])), None)
        if w is None:
            miss.append(m[k])
        else:
            hit.add(k)
            used.add(w)
            near.discard(w)
    ok = not any(NUMBER.search(x) or x in NEG for x in miss) and not apart(miss, [t[j] for j in range(max(0, lo - 2), min(len(t), hi + 2)) if j not in used])
    return len(hit) / len(m), len(used) / len(t), len(used) / max(1, hi - lo), ok, lo, hi


def who_agrees(e, r, isnad, matn):
    """هل صحابي حديثنا هو الذي سماه؟ (نعم، أو سبب الترك)."""
    ours = last_name(isnad)
    if ours is None and r["id"].split(":")[0] in ("ahmad", "tabaranikabir", "abuyala", "bazzar", "tayalisi", "humaydi"):   # بابه مسند الصحابي
        t = re.sub(r"(?<![ء-ي])(?:مسند|حديث|احاديث|مما|ما|اسند|روي|بقيه|من|اسمه|واسمه|اخبار)(?![ء-ي])|عن .*|﵁.*", " ", fold((r.get("bab") or {}).get("title") or ""))
        ours = name(t) or None
    if not e["comps"]:   # لم يُستخرج من كلامه: يكفي أن يكون صحابينا مسمى في أول تخريجه
        if ours and e["says"] and ours <= names_in(e["says"]):
            return True
        return "no_companion"
    if ours:
        return True if any(same(ours, c) for c in e["comps"]) else "companion"
    near = name_window(isnad, matn)
    return True if any(c and c <= near for c in e["comps"]) else "companion"


def names_in(t):
    return name_window(t, "", len(t))


def name_window(isnad, matn, n=160):
    t = fold(isnad)[-n:] + " " + fold(matn or "")[:60]
    x = glue(tokens(t))
    out = set()
    for i in range(len(x)):
        out |= name(" ".join(x[i:i + 3]))
    return out


MARFU = re.compile(r"ﷺ|﵌|صلي الله|رسول|نبي|اب[وا] القاسم|رفع|مرفوع|يبلغ به|ينميه|(?<![ء-ي])(?:نهي|نهينا|امرنا|نومر|يومر|امر الناس|رخص|يرخص|من السنه|السنه ان|كنا|كانوا)(?![ء-ي])")


def raised(r):
    """أفي السجل ما يدل على الرفع؟"""
    return bool(MARFU.search(r["text"] + fold(MARKS.sub("", r["text"]))))


GENERIC = set("محمد احمد عبدالله علي حسن الحسن الحسين يحيي ابراهيم اسماعيل عمرو عمر سعيد خالد يزيد سفيان حدثنا ثنا اخبرنا انا نا عن من طريق به قال مرفوعا ابو ابي ابن بن ام مولي الامام طرق كلاهما جميعا بهذا كلهم عنه وعنه او".split())


def chain_agrees(chain, isnad):
    """كم من الرواة الذين سماهم في إسنادنا."""
    ours = {x.removeprefix("ال") for x in glue(tokens(isnad))}
    names = []
    for m in re.finditer(r"(?<![ء-ي])(?:عن|طريق|حدثنا|ثنا|اخبرنا|حدثني|انا|نا|انبانا) " + NAME, chain):
        t = [x.removeprefix("ال") for x in glue(tokens(m[1])) if x not in GENERIC or len(m[1].split()) == 1]
        if t:
            names.append(t)
    if not names:
        return 0, 0
    return sum(any(x in ours for x in t[:3]) for t in names), len(names)


MORE = re.compile(r"(?:ثم|و?ان رسول|و?ان النبي|[وف]?(?:قال|قالت|قالوا|قلت|قلنا|قيل|كان|كانت|سمعت|سالت|يعني)(?! (?:الشيخ|الامام|البخاري|ابو|ابن|محمد|احمد|علي|يحيي|سليمان|الطبراني|الترمذي|هذا|سفيان|معمر|الوكيعي)))(?![ء-ي])|[«\"]|و[«\"]")


def body_length(matn, n, hi):
    """عدد كلمات المتن بلا كلام المؤلف بعده: «هذا حديث حسن»، «لم يروه عن فلان إلا فلان»."""
    raw_ = tokens(matn)
    at = [i for i, x in enumerate(raw_) if x not in STOP]
    if hi >= n or len(at) != n:
        return n
    start = at[hi - 1] + 1
    for q in re.finditer(r"(?<!:)(?<!: )[»\"]", matn):   # انتهى متنه حيث أُغلق القوس، وليس بعده من الحديث شيء
        c = len(content(tokens(matn[:q.start()])))
        if abs(c - hi) <= 1 and not MORE.match(fold(matn[q.end():]).strip(" .،؛:")) and not re.search(r"[«\"]", REMARK.split(fold(matn[q.end():]))[0]):
            return max(c, hi)
    m = REMARK.search(" ".join(raw_[start:]))
    if not m:
        return n
    cut = start + len(" ".join(raw_[start:])[:m.start()].split())
    return max(hi, sum(i < cut for i in at))


def match_sunan(job):
    """كتابه على السنن نفسها: يسوق الحديث بإسناده أو بصحابيه، فيُقابل بنص السجل كله، ويلزم أن يكون متننا كله عنده."""
    k, e, book = job
    rows, index = RECORDS[book]
    m = norm(content(tokens(e["m"])))
    if len(m) < 4:
        return k, book, [], "short"
    score = collections.Counter(i for g in sorted(set(zip(m, m[1:])), key=lambda g: (len(index.get(g, ())), g))[:60] for i in index.get(g, ()))
    found, why = [], collections.Counter()
    for i, _ in score.most_common(25):
        r, c, have = rows[i]
        isnad, matn = parts_of(r)
        t = norm(content(tokens(matn))) if matn else None
        if not t:
            why["no_matn"] += 1
            continue
        a, _, dens, ok, _, _ = compare(m, norm(c))
        _, _, _, _, lo, hi = compare(m, t)
        end = body_length(matn, len(t), hi)
        own = compare(t[:end], m)[0]
        if a < .85 or own < .8 or not ok:
            why["text"] += 1
            continue
        num = r["numbers"].get("printed") or []
        ch = chain_agrees(e["chain"], isnad) if e["chain"] else None
        if ch and ch[1] > 1 and ch[0] < .6 * ch[1]:
            why["other_chain"] += 1
            continue
        found.append({"id": r["id"], "a": round(a, 2), "own": round(own, 2), "dens": round(dens, 2), "who": True, "num": any(x in (e["att"].get(book) or []) for x in num), "chain": ch, "have": have, "len": len(m)})
    if len(found) > 1:
        rate = lambda f: ((f["chain"][0] / f["chain"][1]) if f["chain"] and f["chain"][1] else 0, f["num"], f["a"] + f["own"])
        top = max(map(rate, found))
        found = [f for f in found if rate(f) == top]
        if len(found) > 1:   # لا يُدرى أيهما أراد
            return k, book, [], "ambiguous"
    return k, book, found, next(iter(k for k, _ in why.most_common(1)), None if found else "no_text")


def match(job):
    """كل أحاديث الكتاب التي توافق هذا الحكم."""
    k, e, book = job
    if e["own"] and e["work"] != "hidaya":
        return match_sunan(job)
    rows, index = RECORDS[book]
    m = norm(content(tokens(e["m"])))
    if len(m) < 2:
        return k, book, [], "short"
    score, grams = collections.Counter(), set(zip(m, m[1:]))
    rare = sorted(grams, key=lambda g: (len(index.get(g, ())), g))[:40]
    for g in rare:
        s = index.get(g, ())
        if len(s) <= 4000:
            for i in s:
                score[i] += 1
    n = len(rare)
    cand = [i for i, c in score.most_common(400) if c >= max(1, .45 * n)]
    found, why = [], collections.Counter()
    v = e["text"]
    weak = bool(re.search("ضعيف|منكر|شاذ|موضوع|باطل|كذب|لا أصل|لا يصح", v))
    need = .97 if re.search("بهذا|بزيادة|بذكر|بتمامه|بهذه", v) else .92 if weak else .87
    for i in cand:
        r, c, have = rows[i]
        isnad, matn = parts_of(r)
        t = norm(content(tokens(matn))) if matn else None
        if not t:
            why["no_matn"] += 1
            continue
        a, own, dens, ok, lo, hi = compare(m, t)
        if a < need or not ok and not (len(m) >= 30 and a >= .95):
            why["text"] += 1
            continue
        own = own * len(t) / max(1, body_length(matn, len(t), hi))
        if dens < .6:
            why["scattered"] += 1
            continue
        if len(m) < 5 and not (a == 1 and own >= .6 and dens >= .9):
            why["short"] += 1
            continue
        if e["up"] and not e["own"] and book not in ("bukhari", "muslim") and not raised(r):   # حكم على المرفوع، وعندنا موقوف أو مقطوع
            why["mawquf"] += 1
            continue
        w = who_agrees(e, r, isnad, matn)
        if w is not True:
            why[w] += 1
            if not (e["own"] and book in SUNAN):
                continue
        num = r["numbers"].get("printed") or []
        nums = e["att"].get(book) or []
        loc = [(x.get("juz"), x.get("page")) for x in r.get("loc") or []]
        hitnum = any(x in nums for x in num) or any(j in nums and p in nums for j, p in loc)
        ch = chain_agrees(e["chain"], isnad) if e["chain"] else None
        found.append({"id": r["id"], "a": round(a, 2), "own": round(min(1, own) if own > .97 or not e["cut"] else min(own, PART - .01), 2), "dens": round(dens, 2), "who": w is True, "num": hitnum, "chain": ch, "have": have, "len": len(m)})
    return k, book, found, next(iter(k for k, _ in why.most_common(1)), None if found else "no_text")


def run(jobs, books):
    load_records(books)
    return [match(j) for j in jobs]


def work_unit(a):
    return run(*a)


GOOD = {"sahih", "hasan_sahih", "hasan", "jayyid"}


def level(c):
    """أصحيح هو أو حسن، أم ضعيف؟ وما لا درجة له None."""
    g = c[0] or c[1] or c[2]
    return None if not g else g in GOOD


def build():
    es = all_entries()
    jobs = collections.defaultdict(list)
    for k, e in enumerate(es):
        for b in e["att"]:
            jobs[b].append((k, e, b))
    units = []   # أحمال متقاربة: يُقسم الكتاب الكبير على أكثر من عامل
    for b, js in jobs.items():
        units += [(js[i:i + 2500], (b,)) for i in range(0, len(js), 2500)]
    units.sort(key=lambda u: (-len(u[0]), u[1], u[0][0][0]))
    with Pool(8, maxtasksperchild=1) as p:
        res = [x for part in p.imap(work_unit, units) for x in part]
    res.sort(key=lambda x: (x[0], x[1]))
    return es, res


PART, LEAST = .8, .25   # نصيب متننا من متنه: ما دون الأول بعضه، وما دون الثاني يُترك


def accept(e, book, found, why):
    """ما يصح من المطابقات لهذا الحكم."""
    out = []
    for f in found:
        if f["own"] < LEAST:
            why["small_part"] += 1
            continue
        if e["forced"] and e["forced"][0] == "isnad" and not (f["chain"] and f["chain"][1] and f["chain"][0] >= .75 * f["chain"][1]):
            why["other_chain"] += 1   # حكم على إسناد ليس إسنادنا
            continue
        out.append(f)
    if e["forced"] and e["forced"][0] == "isnad" and any(f["num"] for f in out):
        out = [f for f in out if f["num"]]
    return out


# أحاديث في السنن خلت من حكمه، قُرئت بالعين فطابقت كلامه، ومنعت المطابقةَ الآلية علةٌ ظاهرة: «وبهذا الإسناد»، أو زيادة كلام المؤلف، أو خلاف يسير في اللفظ
BY_HAND = {
    "abudawud:1917": ("sahih_abidawud", 1674), "abudawud:3058": ("sahih_abidawud", 2691), "tirmidhi:3604.10": ("daif_tirmidhi", 3865), "tirmidhi:2892.3": ("daif_tirmidhi", 3068),
    "tirmidhi:3199.2": ("daif_tirmidhi", 3429), "tirmidhi:511.2": ("daif_tirmidhi", 516),
    "tirmidhi:828": ("sahih_jami", 5770), "tirmidhi:2396.2": ("sahih_jami", 2110), "tirmidhi:3613": ("sahih_jami", 5857), "tirmidhi:3613.2": ("sahih_jami", 781),
    "tirmidhi:2562.2": ("daif_jami", 5852), "tirmidhi:2562.3": ("daif_jami", 1882), "tirmidhi:3524.2": ("sahih_jami", 1250), "tirmidhi:1904.2": ("sahih_targhib", 2504),
    "tirmidhi:1322.2": ("sahih_targhib", 2195), "tirmidhi:1377": ("sahih_jami", 4124), "tirmidhi:1560.2": ("sahih_jami", 1442, "part"),
    "abudawud:3259": ("daif_jami", 6084, "part"), "abudawud:3293": ("irwa", 2592), "abudawud:3395": ("sahih_jami", 6513, "part"), "abudawud:3430": ("daif_jami", 2098, "part"),
    "abudawud:3553": ("sahih_jami", 2716), "abudawud:3486": ("sahih_jami", 1832, "part"), "abudawud:3592": ("daifa", 881, "part"), "abudawud:3938": ("sahih_jami", 6053),
    "abudawud:4052": ("sahih_jami", 864, "part"), "abudawud:5174": ("sahih_jami", 7016, "part"), "abudawud:5177": ("sahih_jami", 4397, "part"), "abudawud:5243": ("sahih_jami", 8096),
}


# أحاديث في الصحيحين انتقدها أو انتقد لفظًا فيها، قُرئ كلامه عليها كاملًا. لا يُكتب لها حكم من هذه الكتب حتى يرى المالك
HELD = {
    "bukhari:59": "السلسلة الضعيفة (6947)", "bukhari:6496": "السلسلة الضعيفة (6947)", "bukhari:2227": "السلسلة الضعيفة (6763)", "bukhari:2270": "السلسلة الضعيفة (6763)",
    "bukhari:2348": "السلسلة الضعيفة (6950)", "bukhari:7519": "السلسلة الضعيفة (6950)", "bukhari:2855": "ضعيف الجامع (4484)", "bukhari:5457": "السلسلة الضعيفة (5675)",
    "bukhari:5613": "السلسلة الضعيفة (6949)", "bukhari:5621": "السلسلة الضعيفة (6949)", "bukhari:6478": "السلسلة الضعيفة (1299)", "bukhari:6587": "السلسلة الضعيفة (6945)",
    "bukhari:6849": "السلسلة الضعيفة (6959)", "muslim:9": "السلسلة الضعيفة (4992)", "muslim:93.11": "السلسلة الضعيفة (4992)", "muslim:3.57": "السلسلة الضعيفة (4992)",
    "muslim:89.4": "السلسلة الضعيفة (976)", "muslim:198.4": "ضعيف أبي داود (الأم) (240)", "muslim:16.8": "ضعيف الترغيب والترهيب (428)", "muslim:18.13": "إرواء الغليل (660)",
    "muslim:19.11": "إرواء الغليل (660)", "muslim:11.15": "إرواء الغليل (858)", "muslim:123.10": "السلسلة الضعيفة (5825)", "muslim:124.11": "السلسلة الضعيفة (5825)",
    "muslim:107.14": "السلسلة الضعيفة (6306)", "muslim:13.41": "إرواء الغليل (1145)", "muslim:116.18": "السلسلة الضعيفة (927)", "muslim:51.36": "السلسلة الضعيفة (5399)",
    "muslim:44.41": "السلسلة الضعيفة (6783)",
}


def by_hand(es, new):
    at = {}
    for e in es:
        at.setdefault((e["work"], int(e["n"])), e)
    for i, (work, n, *part) in BY_HAND.items():
        e = at[work, n]
        if i not in new:
            new[i] = [{"id": i, "work": work, "n": n, "text": e["text"], "class": grade_of(e["text"], e["forced"]), "own_book": e["own"], "sure_chain": False, "a": None, "own": 0 if part else 1}]


def collect(es, res):
    """{المعرّف: [مطابقة]}، والمتروك من أحكام الصحيحين، وما له حكم عندنا."""
    new, doubt, old, why = collections.defaultdict(list), [], collections.defaultdict(list), collections.Counter()
    for k, book, found, cause in res:
        e = es[k]
        if not found:
            why[cause] += 1
        c = grade_of(e["text"], e["forced"])
        for f in accept(e, book, found, why):
            hit = {**f, "work": e["work"], "n": e["n"], "text": e["text"], "class": c, "k": k, "own_book": bool(e["own"] and (book in SUNAN and e["work"] != "hidaya" or f["num"])),
                   "sure_chain": bool(e["forced"] and e["forced"][0] == "isnad" and f["num"] and f["chain"][0] == f["chain"][1])}
            if f["have"]:
                old[f["id"]].append(hit)
            elif book in SAHIHAYN and (level(c) is False or c[4] or not any(c[:3])):
                doubt.append(hit)
            else:
                new[f["id"]].append(hit)
    by_hand(es, new)
    for i in {h["id"] for h in doubt} | set(HELD):
        new.pop(i, None)
    return new, doubt, old, why


def merge(hits):
    """صفوف حديث واحد: صف لكل حكم مختلف، وعبارته من أكثر كتبه تفصيلًا، ومراجع الكتب الأخرى معه."""
    whole = [h for h in hits if h["own"] >= PART or h["own_book"]]
    if whole:   # حكمه على الحديث كله يغني عن حكمه على بعضه، إلا أن يخالفه: صح بعضه ولم يصح كله
        seen = {level(h["class"]) for h in whole} | {None}
        hits = whole + [h for h in hits if h not in whole and level(h["class"]) not in seen]
    else:
        top = max(h["own"] for h in hits)
        seen = {level(h["class"]) for h in hits if h["own"] >= top - .05} | {None}
        hits = [h for h in hits if h["own"] >= top - .05 or level(h["class"]) not in seen]
    hits.sort(key=lambda h: (h not in whole, ORDER.index(h["work"]), -h["own"], int(h["n"])))
    if any(h["own_book"] and h["work"] != "hidaya" for h in hits):   # كتابه على الكتاب نفسه مقدم
        hits = [h for h in hits if h["own_book"] and h["work"] != "hidaya"]
    rows = {}
    for h in hits:
        part = h not in whole
        k = h["class"][:3], h["class"][4], part
        if not any(h["class"][:3]):
            k += (key(h["text"]),)
        ref = f"{WORKS[h['work']][1]} ({h['n']})"
        o = rows.get(k)
        if o:
            if ref not in o["ref"].split(" | "):
                o["ref"] += " | " + ref
            continue
        if not any(h["class"][:4]):
            continue   # «لا أصل له مرفوعا»: لا درجة ولا علة
        o = put({"id": h["id"], "by": "albani", "text": h["text"]}, *h["class"])
        o.update(ref=ref, source="albani-works")
        if not (h["own_book"] or h["sure_chain"]):
            o["scope"] = "matn"
        if part:
            o["part"] = True
        o["match"] = "read" if h["a"] is None else [h["a"], h["own"]]
        rows[k] = o
    return list(rows.values())


def disagreeing(old):
    """أحكام قرر المالك إضافتها إلى حكم له موجود عندنا (`add` في decisions/albani-final.json)، بلفظها في كتابه."""
    out = {}
    for f in json.loads(FINAL.read_text(encoding="utf-8"))["rulings"]:
        if "add" not in f:
            continue
        hits = [h for h in old.get(f["id"], []) if f"{WORKS[h['work']][1]} ({h['n']})" in f["add"]]
        if len(hits) != len(f["add"]):
            sys.exit(f"خطأ: حكم لم يوجد في كتابه: {f['id']}: {f['add']}")
        out[f["id"]] = hits
    return out


def read_rulings():
    """{المعرّف: أسطر} أحكام أخيرة أضافها المالك من كتاب ذكر فيه الحديث ولم يستخرجه السكربت (`read`)، بعد التحقق من أن لفظها في الكتاب عند رقمها."""
    out, books = collections.defaultdict(list), {}
    for f in json.loads(FINAL.read_text(encoding="utf-8"))["rulings"]:
        for r in f.get("read", []):
            num, title = {**WORKS, **READ}[r["work"]]
            t = books[num] = books.get(num) or flat(clean("\n".join(p["text"] for p in raw(num))))
            at = [m.start() for m in re.finditer(rf"(?<!\d){r['n']} - ", t)]
            if not any(r["text"] in t[a:a + 2500] for a in at):
                sys.exit(f"خطأ: حكم لم يوجد في كتابه: {f['id']}: {title} ({r['n']})")
            o = put({"id": f["id"], "by": "albani", "text": r["text"]}, r["hadith"], None, None, [], False)
            o.update(ref=f"{title} ({r['n']})", source="albani-works")
            if "scope" in r:
                o["scope"] = r["scope"]
            o["match"] = "read"
            out[f["id"]].append(o)
    return out


def order(i):
    b, n = i.split(":")
    return BOOKS.index(b), [int(x) if x.isdigit() else 0 for x in re.findall(r"\d+|\D+", n)], n


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    es, res = build()
    new, doubt, old, why = collect(es, res)
    more = disagreeing(old)
    if set(more) & set(new):
        sys.exit(f"خطأ: ليس له حكم آخر عندنا: {sorted(set(more) & set(new))}")
    new.update(more)
    read = read_rulings()
    rows = [o for i in sorted({*new, *read}, key=order) for o in [*(merge(new[i]) if i in new else []), *read.get(i, [])]]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n" for o in rows).encode("utf-8")
    with open(OUT, "wb") as f, gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as z:
        z.write(data)
    print("rows", len(rows), "hadiths", len({o["id"] for o in rows}), "left", dict(why))
    print(collections.Counter(o["id"].split(":")[0] for o in rows))
    print("مقابلة ما له حكم:", len(old), "في الصحيحين بغير الصحة:", len({h["id"] for h in doubt}))
    if "--report" in sys.argv:
        SCRATCH.mkdir(parents=True, exist_ok=True)
        (SCRATCH / "report.json").write_text(json.dumps({"new": new, "doubt": doubt, "old": old}, ensure_ascii=False, default=list), encoding="utf-8")


if __name__ == "__main__":
    main()
