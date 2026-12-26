"""توحيد الرسم الذي قرره المالك للكتب كلها (decisions/spelling.json).

الاستعمال:
    python -X utf8 -I scripts/spelling.py            # يعدّ المواضع في كل كتاب
    python -X utf8 -I scripts/spelling.py --vowels   # يطبّق القاعدة نفسها على vowels/<كتاب>.jsonl ومعاجم الرواة وروابطها

ومن الرسم «بن» و«ابن»: أسماؤه وكلماته في decisions/ibn-names.json.
القاعدة تُطبَّق عند القراءة (hadith_ids.load)، فيبقى text/ مطابقًا للطبعة. ولا تمس ما بين ﴿ ﴾.
"""
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "decisions" / "spelling.json").read_text(encoding="utf-8"))
BOOKS = frozenset(CONFIG["books"])
NAMES = json.loads((ROOT / "decisions" / "ibn-names.json").read_text(encoding="utf-8"))

H = "[\u064b-\u0652\u0670]*"
MARKS = re.compile("[\u064b-\u0652\u0670]")


def _w(word):
    return "".join(c + H for c in word)


_START = "(?<![\u0621-\u0652])"
_END = "(?![\u0621-\u0652])"
_PRE = f"(?:[وف]{H})?(?:[بلك]{H})?(?:{_w('ال')}|{_w('لل')})?"
_NUM = "|".join(_w(x) for x in ("ثلاث", "أربع", "خمس", "ست", "سبع", "ثمان", "تسع"))
# ويقبل الموصول بلا ألف «خمسمئة»، ومن قُطع بينهما السطر.
# الكسر «خُمُس، سُبُع، تُسُع» مضموم الأول، فليس عددًا مركبًا
MIAT = re.compile(f"{_START}(?P<a>{_PRE}(?!(?:[خست]\u064f))(?:{_NUM}))[ \u00a0\n]*(?:(?<=[ \u00a0\n])|(?=م{H}ئ))(?P<m>م{H})ا?{H}(?P<e>ئ{H}ة{H}){_END}")
ZINA = re.compile(f"{_START}(?P<a>(?:[وف]{H})?(?:(?:[بلك]{H})?{_w('ال')}|{_w('لل')}|[بك]{H})ز{H}ن{H})ى(?P<e>{H}){_END}")
# «ثلثمائة» الموصولة وحدها. أما «ثلث مائة» المفصولة فقد تكون كسرًا
THULTH = re.compile(f"{_START}(?P<a>{_PRE}ث{H}ل{H})(?P<b>ث{H}م{H})ا?{H}(?P<e>ئ{H}ة{H}){_END}")
AYA = re.compile("(﴿[^﴾]*﴾)")
# آية بلا قوسين في عناوين الأبواب: ﴿ولا تقربوا الزنى﴾
VERSE = re.compile(f"{_w('تقربوا')} $")
# «بن» و«ابن» كلمة مستقلة
IBN = re.compile(f"{_START}(?P<a>[اأإ]{H})?(?P<b>ب{H}ن{H}){_END}")
_WORD = "[\u0621-\u0652]+"
_GAP = r"[\s()\[\]]"
# كلمتان بعدها لا يفصل بينهما ترقيم. وأقواس المحقق لا تفصل
_AFTER = re.compile(f"{_GAP}+({_WORD})(?:{_GAP}+({_WORD}))?")
_SPACES = " \t\n\r\u00a0()[]"
_LETTERS = "".join(map(chr, range(0x621, 0x653)))
_ABD = ("عبد", "عبيد")
_KUNYA = ("أبو", "أبي", "أبا", "أبى")
_TWO = ("أبي", "عبد", "عبيد")
_CLITIC = re.compile("^[وف]?[لبك]?")
# طبعة ابن حبان تكتب «بن» بلا ألف في أول الكلام: «قال: بن أخي»، «ﷺ بن صياد»
_OPENS = re.compile("[:ﷺ]\\s*$")


def _miat(m):
    mim = m["m"] if MARKS.search(m["m"]) or not MARKS.search(m["a"]) else "مِ"
    return f"{m['a']}{mim}ا{m['e']}"


def _words_before(s, end):
    """حتى ثلاث كلمات قبل الموضع، أقربها أخيرًا، لا يفصل بينها ترقيم. وقائمة فارغة إن لم تسبقه كلمة."""
    out, rest = [], s[max(0, end - 90):end]
    while len(out) < 3:
        cut = rest.rstrip(_SPACES)
        left = cut.rstrip(_LETTERS)
        if len(cut) == len(rest) or len(left) == len(cut):
            break
        out.insert(0, cut[len(left):])
        rest = left
    return out


def _plain(word):
    return re.sub("ى$", "ي", MARKS.sub("", word or "").replace("\u0640", ""))


def _table(rows):
    return {name: frozenset(_plain(w) if " " not in w else " ".join(map(_plain, w.split())) for w in fathers)
            for name, fathers in rows.items()}


DROP, KUNYA, KUNYA_BAYHAQI = (_table(NAMES[k]) for k in ("drop", "kunya", "kunya_bayhaqi"))
AFTER = frozenset(NAMES["after"])
KIN = frozenset(NAMES["kin"])
KEEP, ADD = (tuple(([_plain(w) for w in k["before"].split()], [_plain(w) for w in k["after"].split()], k.get("in")) for k in NAMES[n]) for n in ("keep", "add"))


def ibn(m, collection=None):
    """«ابن» بين الاسم واسم أبيه «بن»، و«بن» بعد حرف أو فعل وقبل كلمة قرابة «ابن». وما لم يُذكر في القائمة فباقٍ."""
    before, after = _words_before(m.string, m.start()), _AFTER.match(m.string, m.end())
    p3, p2, p1 = [""] * (3 - len(before)) + [MARKS.sub("", w).replace("\u0640", "") for w in before]
    n1, n2 = map(_plain, after.groups() if after else ("", ""))
    left, right = [_plain(p3), _plain(p2), _plain(p1)], [n1, n2]

    def listed(rows):
        return any(left[3 - len(x):] == x and right[:len(y)] == y and where in (None, collection) for x, y, where in rows)

    if listed(KEEP):
        return m[0]
    if not m["a"]:
        needs = p1 in AFTER or f"{p2} {p1}" in AFTER or (n1 in KIN and p1 not in ("يا", "ويا")) or listed(ADD) \
            or (collection == "ibnhibban" and _OPENS.search(m.string, max(0, m.start() - 4), m.start()))
        return "ا" + m[0] if after and needs else m[0]
    whole = "ا" + m[0][1:]  # «أبن» و«إبن» بهمزة: «ابن»
    if not before or not after or listed(ADD):
        return whole
    name, prev = (f"{p2} {p1}", p3) if _CLITIC.sub("", p2) in _ABD else (p1, p2)
    # «أبي والأسود» عطف لا كنية
    kunya = _CLITIC.sub("", prev) in _KUNYA and not name.startswith("وال")
    table = (KUNYA_BAYHAQI if collection == "bayhaqi" else KUNYA) if kunya else DROP
    fathers = table.get(name) or table.get(_CLITIC.sub("", name)) or ()   # «وحماد»، «لعبد الله»
    father = f"{n1} {n2}" if n1 in _TWO and n2 else n1   # «عبيد الله»، و«عبيد» وحده
    return m["b"] if father in fathers or n1 in fathers else whole


def unify(text, collection=None):
    """(النص بالرسم الموحّد، [(الأصل، الجديد)])."""
    if not text:
        return text, []
    changes, parts = [], AYA.split(text)

    def sub(f, skip=None, around=False):
        def g(m):
            if skip and skip.search(m.string[:m.start()]):
                return m[0]
            new = f(m)
            if new != m[0]:
                # «بن» وحدها لا تدل على موضعها، فتُحفظ معها الكلمة قبلها وبعدها
                a, b = (m.string[max(0, m.start() - 40):m.start()].split()[-1:], m.string[m.end():m.end() + 40].split()[:1]) if around else ([], [])
                changes.append((" ".join(a + [m[0]] + b), " ".join(a + [new] + b)))
            return new
        return g

    for i in range(0, len(parts), 2):
        parts[i] = THULTH.sub(sub(lambda m: f"{m['a']}ا{m['b']}ا{m['e']}"), parts[i])
        parts[i] = MIAT.sub(sub(_miat), parts[i])
        parts[i] = ZINA.sub(sub(lambda m: f"{m['a']}ا{m['e']}", VERSE), parts[i])
        parts[i] = IBN.sub(sub(lambda m: ibn(m, collection), around=True), parts[i])
    return "".join(parts), changes


def apply(records, collection):
    """يوحّد الرسم في نص السجلات وعناوينها، ويحفظ الأصل في r["spelling"]."""
    if collection not in BOOKS:
        return records
    for r in records:
        if r.get("type") == "front":
            continue
        log = []
        for field in ("text", "matn", "title"):
            if isinstance(r.get(field), str):
                r[field], ch = unify(r[field], collection)
                if field == "text":
                    log += [{"from": MARKS.sub("", a), "to": MARKS.sub("", b)} for a, b in ch]
        for field in ("kitab", "bab"):
            if isinstance(r.get(field), dict) and r[field].get("title"):
                r[field]["title"], ch = unify(r[field]["title"], collection)
                if r["type"] == "hadith":
                    log += [{"from": MARKS.sub("", a), "to": MARKS.sub("", b), "in": field} for a, b in ch]
        for x in r.get("narrators") or []:   # أسماء السند الموسومة في المصدر
            x["name"] = unify(x["name"], collection)[0]
        if log:
            r["spelling"] = log
    return records


def apply_vowels(collection):
    path = ROOT / "vowels" / f"{collection}.jsonl"
    if not path.exists():  # التشكيل للكتب التسعة وحدها
        return 0
    out, n = [], 0
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        new, ch = unify(r["text_vowelled"], collection)
        if ch:
            r["text_vowelled"] = new
            r["text_sha256"] = hashlib.sha256(MARKS.sub("", new).encode("utf-8")).hexdigest()
            r["words_flagged"] = [unify(w, collection)[0] if isinstance(w, str) else w for w in r["words_flagged"]]
            line, n = json.dumps(r, ensure_ascii=False), n + len(ch)
        out.append(line)
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    return n


def apply_names(collection):
    """صور الأسماء في معجم رواة الكتاب، والأسماء في ملف روابطه. ونص التقريب كما هو."""
    n = 0
    for path in (ROOT / "vowels/names" / f"{collection}.jsonl", ROOT / "vowels/names/links" / f"{collection}.jsonl"):
        if not path.exists():
            continue
        out = []
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            k = 0
            for x in r.get("narrators", []):
                x["name"], ch = unify(x["name"], collection)
                k += len(ch)
            forms = []
            for x in r.get("forms", []):
                x["text"], ch = unify(x["text"], collection)
                x["vowelled"] = unify(x["vowelled"], collection)[0]
                k += len(ch)
                if x["text"] not in [f["text"] for f in forms]:   # صارت كصورة أخرى موجودة
                    forms.append(x)
            if k:
                if forms:
                    r["forms"] = forms
                line, n = json.dumps(r, ensure_ascii=False), n + k
            out.append(line)
        path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    return n


def main():
    from hadith_ids import load
    total = Counter()
    for c in CONFIG["books"]:
        if "--vowels" in sys.argv:
            print(f"{c:9} {apply_vowels(c)} {apply_names(c)}")
            continue
        k = Counter()
        for r in load(c):
            for s in r.get("spelling", []):
                kind = "ابن" if IBN.search(s["from"]) else "زنا" if "زن" in s["from"] else "مئات"
                k[kind, s.get("in", "text"), r["type"]] += 1
        total.update(k)
        print(f"{c:9}", dict(k))
    if total:
        print("المجموع  ", dict(total))


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    main()
