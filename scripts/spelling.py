"""توحيد الرسم الذي قرره المالك للكتب كلها (decisions/spelling.json).

الاستعمال:
    python -X utf8 -I scripts/spelling.py            # يعدّ المواضع في كل كتاب
    python -X utf8 -I scripts/spelling.py --vowels   # يطبّق القاعدة نفسها على vowels/<كتاب>.jsonl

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


def _miat(m):
    mim = m["m"] if MARKS.search(m["m"]) or not MARKS.search(m["a"]) else "مِ"
    return f"{m['a']}{mim}ا{m['e']}"


def unify(text):
    """(النص بالرسم الموحّد، [(الأصل، الجديد)])."""
    if not text:
        return text, []
    changes, parts = [], AYA.split(text)

    def sub(f, skip=None):
        def g(m):
            if skip and skip.search(m.string[:m.start()]):
                return m[0]
            new = f(m)
            changes.append((m[0], new))
            return new
        return g

    for i in range(0, len(parts), 2):
        parts[i] = THULTH.sub(sub(lambda m: f"{m['a']}ا{m['b']}ا{m['e']}"), parts[i])
        parts[i] = MIAT.sub(sub(_miat), parts[i])
        parts[i] = ZINA.sub(sub(lambda m: f"{m['a']}ا{m['e']}", VERSE), parts[i])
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
                r[field], ch = unify(r[field])
                if field == "text":
                    log += [{"from": MARKS.sub("", a), "to": MARKS.sub("", b)} for a, b in ch]
        for field in ("kitab", "bab"):
            if isinstance(r.get(field), dict) and r[field].get("title"):
                r[field]["title"], ch = unify(r[field]["title"])
                if r["type"] == "hadith":
                    log += [{"from": MARKS.sub("", a), "to": MARKS.sub("", b), "in": field} for a, b in ch]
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
        new, ch = unify(r["text_vowelled"])
        if ch:
            r["text_vowelled"] = new
            r["text_sha256"] = hashlib.sha256(MARKS.sub("", new).encode("utf-8")).hexdigest()
            r["words_flagged"] = [unify(w)[0] if isinstance(w, str) else w for w in r["words_flagged"]]
            line, n = json.dumps(r, ensure_ascii=False), n + len(ch)
        out.append(line)
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    return n


def main():
    from hadith_ids import load
    total = Counter()
    for c in CONFIG["books"]:
        if "--vowels" in sys.argv:
            print(f"{c:9} {apply_vowels(c)}")
            continue
        k = Counter()
        for r in load(c):
            for s in r.get("spelling", []):
                k["زنا" if "زن" in s["from"] else "مئات", s.get("in", "text"), r["type"]] += 1
        total.update(k)
        print(f"{c:9}", dict(k))
    if total:
        print("المجموع  ", dict(total))


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "scripts"))
    main()
