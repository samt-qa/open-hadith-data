"""حقل الخلاف (disputes): مواضع في النص أو في تعيين الراوي فيها قول آخر غير ما اعتمدناه.

    python -X utf8 -I scripts/disputes.py            # يفحص الملفات ويطبع أعدادها
    python -X utf8 -I scripts/disputes.py --build    # يعيد بناء editions وvowels ثم يفحص

الملفات في disputes/:
    reviewed.jsonl  روجع بمرجعه، ويُكتب باليد
    compared.jsonl  مقارنة الرواة بقاعدة خارجية، لم يُحكَّم
    editions.jsonl  لفظ طبعة أخرى، يُبنى من جداول المقابلة vowels/<كتاب>-text-suspects.md
    wording.jsonl   فروق الكلمات مع قاعدة خارجية، لم يُحكَّم فيها
    vowels.jsonl    وجه آخر في الضبط، يُبنى من `reviewed` في vowels/<كتاب>.jsonl ومن vowels/<كتاب>-doubts.jsonl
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


EDGE = " .،؛:؟!\"«»()[]{}-–﴿﴾*…'"   # ترقيم ملتصق بالكلمة
PROJECT = {"book": "مراجعة التشكيل في هذا المشروع", "author": None, "ref": None}
INTERNAL = re.compile(r"للمالك|إذن المالك|كلمة \d|موضع \(?\d|الموضعان \d|قرار|ملف|قاعدة|(?<![ء-ي])[ء-ي] \d+/\d+")   # كلام عن العمل لا يفيد القارئ
BOOKS = {   # الكتب التي رُوجع بها التشكيل
    "إرشاد الساري": "القسطلاني", "فتح الباري": "ابن حجر العسقلاني", "شرح النووي على مسلم": "النووي",
    "إكمال المعلم": "القاضي عياض", "مشارق الأنوار الوهاجة": "محمد بن علي الإثيوبي", "مشارق الأنوار": "القاضي عياض",
    "المفهم": "أبو العباس القرطبي", "البحر المحيط الثجاج": "محمد بن علي الإثيوبي", "ذخيرة العقبى": "محمد بن علي الإثيوبي",
    "شرح ابن رسلان": "ابن رسلان", "عون المعبود": "العظيم آبادي", "معالم السنن": "الخطابي", "تحفة الأحوذي": "المباركفوري",
    "قوت المغتذي": "السيوطي", "النفح الشذي": "ابن سيد الناس", "حاشية السندي": "السندي", "حاشية السيوطي": "السيوطي",
    "مرشد ذوي الحجا": "محمد الأمين الهرري", "شرح الزرقاني": "الزرقاني", "تنوير الحوالك": "السيوطي",
    "التعليق على الموطأ": "الوقشي", "الاقتضاب": "اليفرني", "المنتقى": "الباجي", "الاستذكار": "ابن عبد البر",
    "النهاية": "ابن الأثير", "عقود الزبرجد": "السيوطي", "الفتح الرباني": "الساعاتي", "توضيح المشتبه": "ابن ناصر الدين",
    "تقريب التهذيب": "ابن حجر العسقلاني", "الإكمال": "ابن ماكولا", "المغني": "محمد طاهر الفتني",
}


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
            cited = all(s.get("book") != PROJECT["book"] for o in r.get("others") or () for s in o.get("sources") or ())
            if r.get("reviewed") is not (cited if r.get("verdict") == "alternative" else r.get("verdict") != "compared"):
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


def cite(entry):
    """مصادر قيد المراجعة: الكتاب والجزء والصفحة. والرقم الذي ليس جزءًا وصفحة (اسم ملف مثلًا) لا يُنشر."""
    out = []
    for part in re.split("[؛]", entry.get("source") or entry.get("source_unverified") or ""):
        part = part.strip()
        if not part or part.startswith("http") or re.fullmatch(r"[a-z]+:?[\w.]*", part):   # رابط أو حديث عندنا
            continue
        m = re.fullmatch(r"(.+?) (\d+/\d+(?:-\d+)?(?: و\d+/\d+)?)", part)
        book = m[1] if m else re.split(r"\s*(?:\||،|\(epub| -?\.epub|\.epub|page_)", part)[0].strip()
        book = next((k for k in BOOKS if book.startswith(k) or k in book.split(" = ")[-1]), book)
        src = {"book": book, "author": BOOKS.get(book), "ref": m[2] if m else None}
        if src not in out:
            out.append(src)
    if not out and entry.get("evidence") == "book":   # المصدر مذكور في السبب وحده
        out = [{"book": k, "author": BOOKS[k], "ref": None} for w, k in (("القسطلاني", "إرشاد الساري"), ("الفتح", "فتح الباري"))
               if re.search(f"(?<![{AR}]){w}(?= ?[)،؛0-9]| و)", entry["reason"])]
    return out


def place(text, entry):
    """موضع كلمة القيد في النص المشكول: (البداية، رتبة اللفظ بلا حركات)، أو None إن غابت أو تكررت بلا `occurrence`."""
    word = entry["word"]
    found = []
    for m in re.finditer(WHOLE.format(re.escape(word)), text):
        quote = re.escape(MARKS.sub("", word))
        found.append((m.start(), len(re.findall(f"(?<![{AR}]){quote}(?![{AR}])", MARKS.sub("", text[:m.start()]) + " ")) + 1))
    if entry.get("occurrence"):
        found = [f for f in found if f[1] == entry["occurrence"]]
    return found[0] if len(found) == 1 else None


def same_letters(a, b):
    """هل الحروف واحدة، ولو نقل الوجه الهمزة («إِنْ» و«أَنْ») أو أسقط ألف تنوين النصب («خيرًا» و«خيرٌ»)؟"""
    def shapes(word):
        for w in (word, re.sub("\u064bا$|ا\u064b$", "", word)):
            w = MARKS.sub("", w)
            yield re.sub("ء", "", w.translate(str.maketrans("أإآٱىؤئة", "اااايويه")))
            yield w.translate(str.maketrans("أإؤئ", "ءءءء"))
    return bool({*shapes(a)} & {*shapes(b)})


def reviewed_vowels(rec, canonical):
    """الأوجه التي سجلتها مراجعة الشروح في `reviewed` بقرار `both`: [(موضعها، صفها)]، والقيود التي لم يُعرف موضعها."""
    text, out, lost, seen = canonical(rec["text_vowelled"]), [], [], set()
    for e in rec.get("reviewed") or []:
        if e["decision"] != "both" or e.get("superseded"):
            continue
        word = canonical(e["word"].strip()).strip(EDGE)
        at = place(text, {**e, "word": word})
        alts = [canonical(a).strip(EDGE) for a in re.split("[،/]| أو ", re.sub(r"\s+\(.*", "", e["alternative"].strip()))]
        alts = [a for a in dict.fromkeys(alts) if a and a != word]
        size = len(alts[0].split()) if alts else 0
        ours = [w.strip(EDGE) for w in text[at[0]:].split()[:size]] if at else []
        if not at or not alts or any(
                len(a.split()) != len(ours) or not all(map(same_letters, a.split(), ours)) for a in alts):
            lost.append((rec["id"], e["word"], e["alternative"]))
            continue
        ours = " ".join(ours)
        if not span(MARKS.sub("", text), MARKS.sub("", ours)):   # بين كلمتي العبارة ترقيم، فتُقصر على الكلمة
            lost.append((rec["id"], e["word"], e["alternative"]))
            continue
        occ = at[1] if ours == word else len(re.findall(f"(?<![{AR}]){re.escape(MARKS.sub('', ours))}(?![{AR}])",
                                                        MARKS.sub("", text[:at[0]]) + " ")) + 1
        alts = [a for a in alts if (at[0], a) not in seen and a != ours]
        seen |= {(at[0], a) for a in alts}
        if not alts:
            continue
        cited = cite(e)
        why = re.sub(r"\s*\([^()]*(?<![ء-ي])[ء-ي]{1,2} \d+/\d+[^()]*\)", "", e["reason"]).strip().rstrip(".")   # رمز كتاب مختصر
        if INTERNAL.search(why):
            why = ""
        refs = "؛ ".join(f"{c['book']} {c['ref']}" if c["ref"] else c["book"] for c in cited)
        note = (f"«{ours}»: وفيه وجه آخر: " + "، ".join(f"«{a}»" for a in alts) + (f". {why}" if why else "")
                + (f" ({refs})." if refs else "."))
        r = row(rec["id"], "vowel", MARKS.sub("", ours), occ, "alternative", ours, alts, None, note)
        r["reviewed"] = bool(cited)
        for o in r["others"]:
            o["sources"] = cited or [PROJECT]
        out.append((at[0], word, r))
    return out, lost


def build_vowels(root=ROOT, lost=None):
    """أوجه الضبط: ما سجلته مراجعة الشروح في `reviewed`، ثم ما سُجّل أثناء التشكيل في `doubts` ولم تتناوله المراجعة.

    من `doubts` لا يُؤخذ إلا ما بقيت كلمته في النص المشكول والحروف واحدة، ويُترك الوجه إن كان ضبطنا القديم الذي غيّرته
    المراجعة، أو كان في صفوف المراجعة. والشدة تُقدَّم على الحركة كما في النص، وإلا لم تتطابق الكلمتان."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from vowels_check import canonical   # هنا لا في أول الملف: export_release يستورد هذا الملف
    out = []
    for p in sorted((root / "vowels").glob("*-doubts.jsonl")):
        doubts = collections.defaultdict(list)
        for x in p.read_text(encoding="utf-8").split("\n"):
            if x:
                r = json.loads(x)
                doubts[r["id"]].append(r)
        with (root / "vowels" / p.name.replace("-doubts", "")).open(encoding="utf-8") as f:
            recs = [r for r in map(json.loads, f) if r.get("reviewed") or r["id"] in doubts]
        for rec in recs:
            rows, missing = reviewed_vowels(rec, canonical)
            if lost is not None:
                lost += missing
            out += [r for _, _, r in sorted(rows, key=lambda x: x[0])]
            out += doubted_vowels(rec, doubts[rec["id"]], rows, canonical)
    return out


def doubted_vowels(rec, doubts, rows, canonical):
    """صفوف `doubts` لحديث واحد بعد حذف ما فصلت فيه المراجعة."""
    t, out, seen = canonical(rec["text_vowelled"]), [], set()
    known = {(w, o["text"]) for _, w, r in rows for o in r["others"]}   # أوجه راجعناها
    shown = {(r["quote"], r["occurrence"], o["text"]) for _, _, r in rows for o in r["others"]}
    old = collections.defaultdict(set)   # الكلمة ← ضبطها الذي تُرك
    for e in rec.get("reviewed") or []:
        if e["decision"] == "changed" and e.get("alternative"):
            old[canonical(e["word"].strip()).strip(EDGE)].add(canonical(e["alternative"].strip()).strip(EDGE))
    for r in doubts:
        w = canonical((r.get("word") or "").strip())
        alts = [canonical(a.strip(" .«»")) for a in re.split("[،/]| أو ", r.get("alternative") or "")]
        alts = [a for a in alts if a and a != w and MARKS.sub("", a) == MARKS.sub("", w)]
        if not w or not alts:
            continue
        forms = [w, *alts]
        cur = next((f for f in forms if re.search(WHOLE.format(re.escape(f)), t)), None)
        if not cur or cur in seen:
            continue
        seen.add(cur)
        left, queue = set(), [cur]   # وقد يتغير الضبط أكثر من مرة
        while queue:
            for o in old[queue.pop()] - left:
                left.add(o)
                queue.append(o)
        others = [f for f in dict.fromkeys(forms) if f != cur and f not in left and (cur, f) not in known]
        if not others:
            continue
        q = MARKS.sub("", cur)
        at = re.search(WHOLE.format(re.escape(cur)), t).start()
        occ = len(re.findall(f"(?<![{AR}]){re.escape(q)}(?![{AR}])", MARKS.sub("", t[:at]) + " ")) + 1
        others = [o for o in others if (q, occ, o) not in shown]   # العبارة نفسها في صف سابق
        if not others:
            continue
        shown |= {(q, occ, o) for o in others}
        why = re.sub(r"، (وكذا|ومثله)[^،]* [mu]\d+\b.*", "", (r.get("reason") or "").strip()).rstrip(".")   # رمز دفعة العمل
        note = f"«{cur}»: وفيه وجه آخر: " + "، ".join(f"«{o}»" for o in others) + (f". {why}." if why else ".")
        out.append(row(rec["id"], "vowel", q, occ, "alternative", cur, others, PROJECT, note))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--build" in sys.argv:
        lost = []
        for name, rows in (("editions", build_editions()), ("vowels", build_vowels(lost=lost))):
            (ROOT / f"disputes/{name}.jsonl").write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
        print(f"أوجه في reviewed لم تدخل، لغياب الكلمة أو تكررها أو اختلاف الحروف: {len(lost)}", *lost, sep="\n  ")
    data = load()
    bad = problems(data, texts(set(data)))
    print("\n".join(bad))
    c = collections.Counter((r["kind"], r["verdict"]) for v in data.values() for r in v)
    print(f"{sum(c.values())} خلافًا في {len(data)} حديثًا؛ {dict(c)}؛ المرفوض {len(bad)}")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
