"""يربط رواة كتاب (معرّفات narrators في الإصدار) بتراجمهم في «تقريب التهذيب».

الاستعمال: python -I scripts/names_link.py [bukhari|muslim|tirmidhi|nasai|malik|abudawud|ibnmajah|darimi|ahmad]   ->  links.jsonl و taqrib.jsonl
في work/names للبخاري، و work/names/muslim لمسلم، و work/names2/<الكتاب> للترمذي والنسائي، و work/names3/<الكتاب> للموطأ وأبي داود، و work/names4/<الكتاب> لابن ماجه والدارمي، و work/names5/ahmad لمسند أحمد

المدخل: build/release/jsonl/<الكتاب>.jsonl.gz (وللموطأ وأبي داود وابن ماجه والدارمي وأحمد vowels/names/links/<الكتاب>.jsonl)، وكتب الضبط/8609/8609.json (مرجع محلي لا يُنشر).
الطريقة: ترتيب المعرّفات هجائي كترتيب التقريب. فتُثبَّت أولًا الأسماء التي لا تطابق إلا ترجمة واحدة
من رواة الكتاب، ثم يُستعمل موضعها لحصر المرشحين لما بينها. وما لم يتعين يبقى بمرشحيه للمراجعة.
وفي غير البخاري يؤخذ ربط من سبق في معاجم الكتب التي قبله (PRIOR) كما هو، ويُثبَّت به الترتيب.
وفي الترمذي والنسائي يُثبَّت الترتيب بكل من سبق ربطه، ولو لم يكن من رواة الكتاب.
"""
import bisect
import collections
import gzip
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK_SYMS = {"bukhari": {"خ", "ع", "خت"}, "muslim": {"م", "ع", "مق"}, "tirmidhi": {"ت", "ع", "٤", "4"}, "nasai": {"س", "ع", "٤", "4"},
             "abudawud": {"د", "ع", "٤", "4"}, "ibnmajah": {"ق", "ع", "٤", "4"}}   # والموطأ والدارمي ومسند أحمد ليس لها رمز في التقريب، فمرشحوها كل التراجم
PRIOR = {"bukhari": [], "muslim": ["bukhari"], "tirmidhi": ["bukhari", "muslim"], "nasai": ["bukhari", "muslim", "tirmidhi"],
         "malik": ["bukhari", "muslim", "tirmidhi", "nasai"], "abudawud": ["bukhari", "muslim", "tirmidhi", "nasai", "malik"],
         "ibnmajah": ["bukhari", "muslim", "tirmidhi", "nasai", "malik", "abudawud"],
         "darimi": ["bukhari", "muslim", "tirmidhi", "nasai", "malik", "abudawud"],
         "ahmad": ["bukhari", "muslim", "tirmidhi", "nasai", "malik", "abudawud", "ibnmajah", "darimi"]}
SYMS = {"خ", "خت", "بخ", "عخ", "ز", "ر", "م", "مق", "د", "مد", "قد", "خد", "ف", "فد", "ل", "كد", "كن", "صد",
        "ت", "تم", "س", "عس", "سي", "ص", "ق", "فق", "ع", "٤", "4", "تمييز"}
MARKS = re.compile("[\u064b-\u0652\u0670\u0640]")
STOP = {"ابن", "ابي", "ابو", "ابا", "عبد", "ام", "مولي"}


def workdir(col):
    return ROOT / "work" / {"bukhari": "names", "muslim": "names/muslim", "malik": "names3/malik",
                              "abudawud": "names3/abudawud",
                              "ibnmajah": "names4/ibnmajah", "darimi": "names4/darimi", "ahmad": "names5/ahmad"}.get(col, f"names2/{col}")


def prior(col):
    """الرواة المضبوطون في معاجم الكتب التي قبل هذا الكتاب، والمقدَّم أولها عند التكرار."""
    old = {}
    for b in PRIOR[col]:
        p = ROOT / f"vowels/names/{b}.jsonl"
        if p.exists():
            for r in map(json.loads, p.open(encoding="utf-8")):
                w = old.setdefault(r["id"], r)["words"]
                for k, x in r["words"].items():   # وكلماته التي لم تأت إلا في المعجم اللاحق
                    w.setdefault(k, x)
    return old


def norm(s):
    s = MARKS.sub("", s)
    s = re.sub("[أإآٱ]", "ا", s).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    s = re.sub("[^\u0621-\u064a ]", " ", s)
    return ["ابن" if t == "بن" else t for t in s.split()]


def taqrib():
    pages = json.loads((ROOT / "كتب الضبط/8609/8609.json").read_text(encoding="utf-8"))["pages"]
    out, cut = [], ""                      # cut: رقم في آخر الصفحة، وترجمته في أول ما بعدها
    for p in pages:
        t = re.sub("<[^>]+>", "", p["text"]).split("_________")[0]
        for line in re.split(r"\n|(?=\[\] )|(?<=\S) (?=[٠-٩]{3,4}\s*-\s)", t):
            line = cut + line.strip()
            cut = ""
            if re.fullmatch(r"[٠-٩]+\s*-", line):
                cut = line + " "
                continue
            if re.fullmatch(r"\[[٠-٩]+\s*-.+\]", line):      # ترجمة زادها المحقق بين قوسين
                line = line[1:-1]
            m = re.match(r"([٠-٩]+)\s*-\s*(.+)", line)
            if m:
                w = m.group(2).split()
                sy = []
                while w and w[-1].strip(".،") in SYMS:
                    sy.append(w.pop().strip(".،"))
                out.append({"no": int(m.group(1)), "page": p["page"], "text": m.group(2), "sym": sy[::-1]})
            elif out and line and not line.startswith("[]") and len(line) > 3 and not out[-1]["sym"]:
                out[-1]["text"] += " " + line
                w = line.split()
                sy = []
                while w and w[-1].strip(".،") in SYMS:
                    sy.append(w.pop().strip(".،"))
                out[-1]["sym"] = sy[::-1]
    for a, b, c in zip(out, out[1:], out[2:]):   # رقم مكرر والذي بعده ساقط: «٦٢٢، ٦٢٢، ٦٢٤» ← الثاني ٦٢٣ (موضع واحد)
        if a["no"] == b["no"] == c["no"] - 2:
            b["no"] += 1
    return out


def key(i):
    """ترتيب المعرّفات: معرّفات المصدر عددًا، ثم «taqrib-<الرقم>» برقم الترجمة، ثم «ext-<الرقم>» برقم السجل في external/narrators."""
    if isinstance(i, int):
        return (0, i)
    kind, n = i.split("-")
    return ({"taqrib": 1, "ext": 2}[kind], int(n))


def narrators(col):
    n, ex = collections.defaultdict(collections.Counter), collections.defaultdict(list)
    nb = collections.defaultdict(collections.Counter)
    linked = ROOT / f"vowels/names/links/{col}.jsonl"   # كتاب بلا وسم: رواته من ملف الربط
    src = linked.open(encoding="utf-8") if linked.exists() else gzip.open(ROOT / f"build/release/jsonl/{col}.jsonl.gz", "rt", encoding="utf-8")
    for line in src:
        r = json.loads(line)
        ns = [{"id": x["id"], "name": MARKS.sub("", x["name"])} for x in r.get("narrators") or [] if x["id"] is not None]
        for k, x in enumerate(ns):
            name = " ".join(x["name"].split()).strip(" ،:.")   # الاسم قد ينقسم على سطرين في النص
            n[x["id"]][name] += 1
            if len(ex[x["id"]]) < 3:
                ex[x["id"]].append(r["id"])
            for d, y in (("شيخ", ns[k + 1] if k + 1 < len(ns) else None), ("تلميذ", ns[k - 1] if k else None)):
                if y:
                    nb[x["id"]][d + ": " + " ".join(y["name"].split()).strip(" ،:.")] += 1
    return n, ex, nb


def main(col="bukhari"):
    out = workdir(col)
    out.mkdir(parents=True, exist_ok=True)
    T = taqrib()
    for t in T:
        t[col] = col not in BOOK_SYMS or bool(BOOK_SYMS[col] & set(t["sym"]))
        t["n"] = norm(t["text"])[:28]
    B = [t for t in T if t[col]]
    N, ex, nb = narrators(col)
    byno = {t["no"]: t for t in T}
    direct = sorted((i for i in N if isinstance(i, str)), key=key)   # «taqrib-<الرقم>»: رقم ترجمته في معرّفه
    ids = sorted(i for i in N if isinstance(i, int))

    KUN = {"ابي", "ابا", "ابو"}
    REL = {"ابي", "ابيه", "اباه", "ابوه", "جده", "عمه", "امه", "اخيه", "ابنه", "خالته", "ام", "المومنين", "رجل"}
    LINK = {"هو", "وهو", "يعني", "مولي", "زوج", "النبي", "رضي", "عنه", "عنها", "الله"}

    def forms(i):
        """صور الاسم بعد حذف الواو واللام السابقتين وكلمات الربط، والأطول أولًا."""
        out = []
        for f in N[i]:
            if not 0 < len(f) < 80:
                continue
            w = norm(f)
            w = [t for k, t in enumerate(w) if t not in LINK or (t == "الله" and k and w[k - 1] in ("عبد", "عبيد"))]
            if w and w[0] not in heads and len(w[0]) > 3 and w[0][0] in "ول" and w[0][1:] in heads:
                w[0] = w[0][1:]
            if w and not (len(w) == 1 and w[0] in REL) and w not in out:
                out.append(w)
        return sorted(out, key=len, reverse=True)

    heads = {t["n"][0] for t in T if t["n"]} | KUN | {"ابن", "ام"} | {w for t in T for w in t["n"]}
    F = {i: forms(i) for i in ids}

    def match(w, t):
        it = iter(t["n"])
        return all(any(a == b or (a in KUN and b in KUN) or (a.startswith("ال") and a[2:] == b)
                       or (b.startswith("ال") and b[2:] == a) for b in it) for a in w)

    def score(i, t):
        """مجموع كلمات الصور المطابقة، وموافقة الاسم الأول تُرجِّح."""
        s = 0
        for w in F[i]:
            if match(w, t):
                s += len(w) + (1 if w[0].removeprefix("ال") == t["n"][0].removeprefix("ال") else 0)
        return s

    def best(i, pool):
        sc = sorted(((score(i, t), t["no"]) for t in pool), reverse=True)
        return [(s, n) for s, n in sc if s]

    def increasing(pairs):
        pos, tails, back = [], [], {}
        for i, n in pairs:
            k = bisect.bisect_left(pos, n)
            if k == len(pos):
                pos.append(n), tails.append(i)
            else:
                pos[k], tails[k] = n, i
            back[i] = tails[k - 1] if k else None
        d, x, out = dict(pairs), tails[-1], {}
        while x is not None:
            out[x] = d[x]
            x = back[x]
        return out

    MEN = [t for t in B if t["no"] < 7900]
    wide = len(PRIOR[col]) > 1
    old = {i: r["taqrib_no"] for i, r in prior(col).items()}
    known = {i: n for i, n in old.items() if i in N and isinstance(i, int)}
    first = {i: n for i, n in (old if wide else known).items() if isinstance(i, int) and n and n < 7900}
    for i in ids:
        if i in known:
            continue
        c = [x for x in best(i, MEN)]
        if c and c[0][0] >= 4 and (len(c) == 1 or c[0][0] > c[1][0]):
            first[i] = c[0][1]
    anchor = increasing(sorted(first.items()))
    print("رواة", len(ids), "روابط أولية", len(first), "موافقة للترتيب", len(anchor))
    # جولات: داخل النافذة بين المثبَّتين يكفي سبق أوضح
    for _ in range(4):
        ak, add = sorted(anchor), {}
        used = set(anchor.values())
        for i in ids:
            if i in anchor or i in known:
                continue
            j = bisect.bisect_left(ak, i)
            if j == 0 or j == len(ak):
                continue
            lo, hi = anchor[ak[j - 1]], anchor[ak[j]]
            c = best(i, [t for t in MEN if lo < t["no"] < hi and t["no"] not in used])
            if c and (len(c) == 1 or c[0][0] > c[1][0]):
                add[i] = c[0][1]
        before = len(anchor)
        anchor = increasing(sorted({**anchor, **add}.items()))
        print("بعد الجولة", len(anchor))
        if len(anchor) == before:
            break
    ak = sorted(anchor)
    rows, stat = [], collections.Counter()
    for i in ids:
        j = bisect.bisect_left(ak, i)
        lo = anchor[ak[j - 1]] if j else 0
        hi = anchor[ak[j]] if j < len(ak) else 7900
        if i in known:
            st, c = "known", [byno[known[i]]] if known[i] else []
        elif i in anchor:
            st, c = "linked", [byno[anchor[i]]]
        else:
            st, used = "candidates", set(anchor.values())
            near = [n for _, n in best(i, [t for t in T if lo - 15 <= t["no"] <= hi + 15 and t["no"] not in used])]
            far = [n for _, n in best(i, [t for t in B if t["no"] not in used])]
            c = [byno[n] for n in dict.fromkeys(near[:5] + far[:5])]
        stat[st] += 1
        rows.append({"id": i, "status": st, "mentions": sum(N[i].values()), "forms": [f for f, _ in N[i].most_common(8)],
                     "between": [lo, hi], "taqrib": [{"no": t["no"], "page": t["page"], "text": t["text"]} for t in c],
                     "near": [f for f, _ in nb[i].most_common(6)], "examples": ex[i]})
    for i in direct:
        t = byno[key(i)[1]] if i.startswith("taqrib-") else None   # «ext-<الرقم>»: لا ترجمة له في التقريب
        stat["direct"] += 1
        rows.append({"id": i, "status": "direct", "mentions": sum(N[i].values()), "forms": [f for f, _ in N[i].most_common(8)],
                     "between": None, "taqrib": [{"no": t["no"], "page": t["page"], "text": t["text"]}] if t else [],
                     "near": [f for f, _ in nb[i].most_common(6)], "examples": ex[i]})
    print(dict(stat))
    for name, data in (("links.jsonl", rows), ("taqrib.jsonl", [{k: v for k, v in t.items() if k != "n"} for t in T])):
        (out / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in data), encoding="utf-8", newline="\n")
    nos = [t["no"] for t in T]
    print("تراجم التقريب", len(T), "رواة الكتاب منها", len(B), "أرقام مكررة", len(nos) - len(set(nos)), "أعلى رقم", max(nos))


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
