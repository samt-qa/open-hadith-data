"""حقل الخلاف (disputes): مواضع في النص أو في تعيين الراوي فيها قول آخر غير ما اعتمدناه.

    python -X utf8 -I scripts/disputes.py            # يفحص الملفات ويطبع أعدادها
    python -X utf8 -I scripts/disputes.py --build    # يعيد بناء editions وvowels ثم يفحص

الملفات في disputes/:
    reviewed.jsonl  روجع بمرجعه، ويُكتب باليد
    compared.jsonl  مقارنة الرواة بقاعدة خارجية، لم يُحكَّم
    editions.jsonl  لفظ طبعة أخرى، يُبنى من جداول المقابلة vowels/<كتاب>-text-suspects.md
    wording.jsonl   فروق الكلمات مع قاعدة خارجية، لم يُحكَّم فيها
    vowels.jsonl    وجه آخر في الضبط، يُبنى من vowels/<كتاب>-doubts.jsonl
معنى الحقول في disputes/README.md. ولا يغيّر هذا الحقل نصًا ولا تعيينًا.
"""
import collections
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ("reviewed", "editions", "wording", "compared", "vowels")
KINDS = {"text", "narrator", "vowel"}
VERDICTS = {"disputed", "doubtful", "supported", "compared", "alternative"}
EDITIONS = {   # الطبعة التي قوبل بها نص كل كتاب
    "abudawud": ("سنن أبي داود، ط دار الرسالة العالمية", "شعيب الأرنؤوط"),
    "tirmidhi": ("سنن الترمذي، ط أحمد شاكر", "أحمد شاكر وآخرون"),
    "nasai": ("سنن النسائي، ط الرسالة", None),
    "ibnmajah": ("سنن ابن ماجه، ط دار الرسالة العالمية", "شعيب الأرنؤوط"),
    "malik": ("موطأ مالك، ط الأعظمي", "محمد مصطفى الأعظمي"),
    "darimi": ("مسند الدارمي، ط الزهراني", "مرزوق بن هياس الزهراني"),
    "ahmad": ("مسند أحمد، ط أحمد شاكر", "أحمد شاكر"),
}
MARKS = re.compile("[\u064b-\u0652\u0670\u0653-\u0655\u0640]")
AR = "\u0621-\u064a\u0671"
WHOLE = f"(?<![{AR}\u064b-\u0655\u0670]){{}}(?![{AR}\u064b-\u0655\u0670])"   # كلمة مشكولة كاملة


def load(root=ROOT):
    """المعرّف ← قائمة الخلافات فيه، والمراجَع منها أولًا."""
    out = collections.OrderedDict()
    for f in FILES:
        p = root / f"disputes/{f}.jsonl"
        for x in p.read_text(encoding="utf-8").split("\n") if p.exists() else ():
            if not x:
                continue
            r = json.loads(x)
            out.setdefault(r.pop("id"), []).append(r)
    return out


def span(text, quote, occurrence=1):
    """موضع اللفظ في النص الخالي من الحركات: (البداية، النهاية)، أو None."""
    m = list(re.finditer(f"(?<![{AR}]){re.escape(quote)}(?![{AR}])", text))
    return m[occurrence - 1].span() if len(m) >= occurrence > 0 else None


def vowelled(ids, root=ROOT):
    """النص المشكول من ملفات التشكيل المتتبَّعة."""
    out = {}
    for b in sorted({i.split(":")[0] for i in ids}):
        p = root / f"vowels/{b}.jsonl"
        if not p.exists():
            continue
        with p.open(encoding="utf-8") as f:
            for x in f:
                r = json.loads(x)
                if r["id"] in ids:
                    out[r["id"]] = r["text_vowelled"]
    return out


def texts(ids, root=ROOT):
    """النص نفسه بلا حركات."""
    return {i: MARKS.sub("", t) for i, t in vowelled(ids, root).items()}


def problems(data, text):
    """قائمة ما يخالف الشكل، أو لفظ ليس في نص الحديث."""
    bad = []
    for i, rows in data.items():
        for r in rows:
            at = f"{i} «{r.get('quote')}»"
            if r.get("kind") not in KINDS or r.get("verdict") not in VERDICTS:
                bad.append(f"{at}: نوع أو حكم غير معروف")
            if r.get("reviewed") is not (r.get("verdict") not in ("compared", "alternative")):
                bad.append(f"{at}: reviewed لا يوافق verdict")
            if not r.get("note") or not r.get("others"):
                bad.append(f"{at}: بلا حاشية أو بلا قول آخر")
            for o in [r["adopted"], *r["others"]]:
                if not (o.get("text") or o.get("name")):
                    bad.append(f"{at}: قول بلا نص ولا اسم")
            for o in r["others"]:
                if not o.get("sources"):
                    bad.append(f"{at}: قول بلا مصدر")
            if i not in text:
                bad.append(f"{i}: معرّف غير موجود")
            elif not span(text[i], r["quote"], r["occurrence"]):
                bad.append(f"{at}: اللفظ ليس في النص")
    return bad


def row(i, kind, quote, occ, verdict, ours, others, src, note):
    return {"id": i, "kind": kind, "quote": quote, "occurrence": occ, "verdict": verdict, "reviewed": False,
            "adopted": {"text": ours}, "others": [{"text": o, "sources": [src]} for o in others], "note": note}


def trim(ours, theirs):
    """موضع الفرق وحده ومعه كلمة قبله وكلمة بعده. وNone إن كان الموضعان لا يتقابلان."""
    a, b = ours.split(), theirs.split()
    key = lambda w: "".join(re.findall(f"[{AR}]+", w)) or w  # noqa: E731
    ops = [o for o in difflib.SequenceMatcher(None, [*map(key, a)], [*map(key, b)], False).get_opcodes()]
    if sum(o[2] - o[1] for o in ops if o[0] == "equal") < 0.5 * min(len(a), len(b)):
        return None
    def cut(o):   # نافذتا المقابلة لا تبدآن وتنتهيان معًا، فالزيادة في الطرف ليست فرقًا
        return o[0] != "equal" and (o[0] != "replace" or o[2] - o[1] != o[4] - o[3])

    while ops and cut(ops[0]):
        ops = ops[1:]
    while ops and cut(ops[-1]):
        ops = ops[:-1]
    d = [o for o in ops if o[0] != "equal"]
    if not d:
        return None
    x, y = max(d[0][1] - 1, 0), min(d[-1][2] + 1, len(a))
    u, v = max(d[0][3] - 1, 0), min(d[-1][4] + 1, len(b))
    return tuple(" ".join(w).strip(" ،؛:.\"«»") for w in (a[x:y], b[u:v]))


def build_editions(root=ROOT):
    """صفوف جداول المقابلة التي بقي لفظنا فيها في النص، ولفظ الطبعة الأخرى غيره في الحروف."""
    seen, out, letters = set(), [], lambda s: re.findall(f"[{AR}]+", MARKS.sub("", s))
    for b, (title, author) in EDITIONS.items():
        cells = [[c.strip() for c in x.strip().strip("|").split("|")]
                 for x in (root / f"vowels/{b}-text-suspects.md").read_text(encoding="utf-8").split("\n") if x.startswith("| ")]
        cells = [c for c in cells if len(c) == 4 and re.fullmatch(r"[\w.]+", c[0])]
        text = texts({f"{b}:{c[0]}" for c in cells}, root)
        for n, ours, theirs, _ in cells:
            i, ours = f"{b}:{n}", MARKS.sub("", ours)
            if theirs == "كذا" or theirs.startswith("لم ") or letters(ours) == letters(theirs) or not letters(theirs):
                continue
            if i in text and span(text[i], ours):
                pair = trim(ours, MARKS.sub("", theirs))
                if not pair or not span(text[i], pair[0]) or (i, pair) in seen:
                    continue
                seen.add((i, pair))
                ours, theirs = pair
                out.append(row(i, "text", ours, 1, "compared", ours, [theirs],
                               {"book": title, "author": author, "ref": None}, f"في {title}: «{theirs}»."))
    return out


def build_vowels(root=ROOT):
    """الأوجه الأخرى التي سُجّلت أثناء التشكيل، إن بقيت الكلمة في النص المشكول وكانت الحروف واحدة.
    والشدة تُقدَّم على الحركة كما في النص، وإلا لم تتطابق الكلمتان."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from vowels_check import canonical   # هنا لا في أول الملف: export_release يستورد هذا الملف
    out, seen = [], set()
    src = {"book": "مراجعة التشكيل في هذا المشروع", "author": None, "ref": None}
    for p in sorted((root / "vowels").glob("*-doubts.jsonl")):
        rows = [json.loads(x) for x in p.read_text(encoding="utf-8").split("\n") if x]
        text = vowelled({r["id"] for r in rows}, root)
        for r in rows:
            t, w = text.get(r["id"]), canonical((r.get("word") or "").strip())
            alts = [canonical(a.strip(" .«»")) for a in re.split("[،/]| أو ", r.get("alternative") or "")]
            alts = [a for a in alts if a and a != w and MARKS.sub("", a) == MARKS.sub("", w)]
            if not t or not w or not alts:
                continue
            forms = [w, *alts]
            cur = next((f for f in forms if re.search(WHOLE.format(re.escape(f)), t)), None)
            if not cur or (r["id"], cur) in seen:
                continue
            seen.add((r["id"], cur))
            q = MARKS.sub("", cur)
            at = re.search(WHOLE.format(re.escape(cur)), t).start()
            occ = len(re.findall(f"(?<![{AR}]){re.escape(q)}(?![{AR}])", MARKS.sub("", t[:at]) + " ")) + 1
            others = [f for f in dict.fromkeys(forms) if f != cur]
            why = (r.get("reason") or "").strip().rstrip(".")
            note = f"«{cur}»: وفيه وجه آخر: " + "، ".join(f"«{o}»" for o in others) + (f". {why}." if why else ".")
            out.append(row(r["id"], "vowel", q, occ, "alternative", cur, others, src, note))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--build" in sys.argv:
        for name, rows in (("editions", build_editions()), ("vowels", build_vowels())):
            (ROOT / f"disputes/{name}.jsonl").write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    data = load()
    bad = problems(data, texts(set(data)))
    print("\n".join(bad))
    c = collections.Counter((r["kind"], r["verdict"]) for v in data.values() for r in v)
    print(f"{sum(c.values())} خلافًا في {len(data)} حديثًا؛ {dict(c)}؛ المرفوض {len(bad)}")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
