"""بطاقة واحدة لكل راوٍ: external/narrator-cards.jsonl.gz

    python -X utf8 -I scripts/narrator_cards.py            # يبني الملف ثم يفحصه
    python -X utf8 -I scripts/narrator_cards.py --check    # يفحصه: لا قول ولا مصدر ضائع أو مكرر، ولا راوٍ في بطاقتين
    python -X utf8 -I scripts/narrator_cards.py --show 5361 [bukhari:441 …]

تجمع البطاقة معرّفات الراوي في معاجمنا (vowels/names/) وسجله في القاعدة الخارجية (external/narrators وأقواله ومصادره).
كل حقل معه مصدره (from): taqrib لما في معاجمنا من «تقريب التهذيب»، وexternal-db للقاعدة، وisnads لما عُدّ من أسانيدنا.
لا يُجمع راويان إلا بربط موجود: same_as في معاجمنا، أو external/links/narrators. وما اختلف فيه المصدران يُحفظ كله، واسمه في differs.
ولا يُكتب هنا شيء من الترجمة: كل نص منقول من ملف في المشروع.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from external_import import EXT, SOURCE, read, write  # noqa: E402

OUT = EXT / "narrator-cards.jsonl.gz"
BOOKS = ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik", "darimi", "ahmad"]
UNNAMED = (None, 0, 1, 2)        # معرّفات المبهم وغير المعيّن في معاجمنا: ليست شخصًا
OURS, ISNADS = "taqrib", "isnads"

# معرّف في معاجمنا جمع شخصين بين الكتب: سجل القاعدة لأيهما (رقم التقريب)
SPLIT = {3395: 3388, 2008: 2004, 4610: 4600, 9056: None}

# ربط في external/links/narrators لا يصح جعله بطاقة واحدة: السجلان لشخصين، أو لا دليل كافيًا أنهما واحد.
# لا يُحذف الربط من ملفه، وتبقى البطاقتان منفصلتين، وفي كل منهما possible يشير إلى الأخرى مع السبب.
APART = {
    1229: "سجل القاعدة للحسن بن الحسن بن علي، وترجمة التقريب في معجمنا لابنه الحسن بن الحسن بن الحسن",
    1660: "سجل القاعدة لخالد بن عرفطة الذي يروي عنه قتادة (الطبقة 6)، وترجمة التقريب في معجمنا لخالد بن عرفجة (الطبقة 3)",
    2968: "سجل القاعدة لصيفي بن صهيب، وترجمة التقريب في معجمنا لابنه زياد بن صيفي",
    5716: "سجل القاعدة لمحمد بن إبراهيم البزاز شيخ أبي داود، ولم يجزم التقريب من هو، وترجمة معجمنا للأسباطي",
    5745: "سجل القاعدة لابن أبي سمينة، والتقريب يذكره احتمالًا لا جزمًا",
    7136: "سجل القاعدة لنصر بن عبد الرحمن القرشي المكي، وترجمة التقريب في معجمنا لنصر بن عبد الرحمن الكناني الشامي",
    8138: "سجل القاعدة لأبي سعد الأزدي قارئ الأزد، وترجمة التقريب في معجمنا لأبي سعيد الأزدي، وهما ترجمتان في التقريب",
    8504: "سجل القاعدة لابن عمر بن أبي سلمة شيخ ثابت البناني (الطبقة 6)، وترجمة معجمنا لمحمد بن عمر بن أبي سلمة (الطبقة 4)، وهما ترجمتان في التقريب",
    8525: "سجل القاعدة لأبي لاس الخزاعي، وترجمة معجمنا لعبد الله بن عنمة، وقال التقريب في كونهما واحدًا: ولم يصح",
    14006: "سجل القاعدة لعبد الله بن عبد الله بن أنيس، وترجمة معجمنا لضمرة بن عبد الله بن أنيس",
    16596: "سجل القاعدة لأبي سعيد بن عمرو الأموي غير مسمى، وللقاعدة سجل آخر لخالد بن عمرو الأموي الذي في معجمنا",
    23945: "سجل القاعدة لعبد الحميد بن صيفي، وتجعله عمَّ عبد الحميد بن زياد بن صيفي الذي في معجمنا",
    24376: "سجل القاعدة لعبد الله بن عبيد الديلي، وترجمة معجمنا لعبد الله بن عبيد الحميري",
    38858: "سجل القاعدة لعمّي رافع بن خديج معًا، ومعجمنا لظهير بن رافع وحده",
    44654: "سجل القاعدة لعم الأحنف بن قيس الراوي عن جارية بن قدامة، ومعجمنا لجارية نفسه",
}
KIND = {8988: "unnamed", 8992: "group", 38858: "group"}

FACTS = ("kunya", "nasab", "laqab", "known_as", "tabaqa", "places", "birth", "birth_place", "death", "death_place")
VOWELS = re.compile("[\u064b-\u0655\u0670\u0640]")
GRADES = {"صحابي": "صحاب|صحبة", "ثقة": "ثقة", "صدوق": "صدوق", "لا بأس به": "لا بأس|لا باس", "مقبول": "مقبول", "لين": r"\bلين", "ضعيف": "ضعيف",
          "مستور": "مستور", "مجهول": "مجهول|لا يعرف", "متروك": "متروك", "متهم": "كذب|كذاب|وضاع|الوضع|متهم"}


def jl(path):
    with path.open(encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def flat(s):
    return " ".join(VOWELS.sub("", s or "").split())


def trim(s):
    """النص بلا النقطة الختامية المفصولة، للمقابلة بين المصدرين فقط."""
    return re.sub(r"[\s.]+$", "", flat(s)).replace("إ", "ا").replace("أ", "ا")


# ---------- الأشخاص ----------

def persons():
    """يعيد (المجموعات، بيت كل معرّف). المجموعة شخص واحد: قائمة (الكتاب، صف المعجم)."""
    rows = [(b, r) for b in BOOKS for r in jl(ROOT / f"vowels/names/{b}.jsonl") if r["id"] not in UNNAMED]
    up = {}

    def root(x):
        while up.setdefault(x, x) != x:
            x = up[x]
        return x

    for _, r in rows:
        root((r["id"], r["taqrib_no"]))
    for b, r in rows:                       # same_as لا يجمع إلا ما اتفق رقم ترجمته
        if r.get("same_as"):
            to = (r["same_as"], r["taqrib_no"])
            if to not in up:
                sys.exit(f"خطأ: same_as في {b} {r['id']} لا يوافق ترجمة الهدف")
            up[root((r["id"], r["taqrib_no"]))] = root(to)
    groups = collections.defaultdict(list)
    for b, r in rows:
        groups[root((r["id"], r["taqrib_no"]))].append((b, r))
    weight = lambda rs, i=None: sum(r["mentions"] for _, r in rs if i in (None, r["id"]))  # noqa: E731
    owner = {}                              # المعرّف الواحد لشخصين: تأخذه المجموعة الأكثر ذكرًا
    for g, rs in groups.items():
        for i in {r["id"] for _, r in rs}:
            if i not in owner or weight(rs, i) > weight(groups[owner[i]], i):
                owner[i] = g
    out, home = {}, {}
    for g, rs in groups.items():
        mine = [i for i in {r["id"] for _, r in rs} if owner[i] == g]
        cid = max(mine, key=lambda i: (isinstance(i, int), weight(rs, i), str(i))) if mine else f"{rs[0][0]}:{rs[0][1]['id']}"
        out[cid] = rs
        for b, r in rs:
            home[b, r["id"]] = cid
    return out, home


# ---------- الأسانيد ----------

SAY = r"(?:(?:قال|قالا|قالوا|قالت|يقول|أنه|أنها)[\s،:«]*)*"
LINK = re.compile(rf"[\s،:«]*(?:(?:(?:يحدث|كلاهما|كلهم|جميعا|حدثه|أخبره|حدثهم|أخبرهم)[\s،:]*)?عن|{SAY}(?:حدثنا|حدثني|حدثتنا|حدثتني|أخبرنا"
                  r"|أخبرني|أخبرتنا|أخبرتني|أنبأنا|أنبأني|ثنا|سمعت|سمع|سمعت من|سمع من))\s*")
TOLD = re.compile(r"(?:^|[\s،:.])و?(?:قال|زاد)\s*$")
JOINT = re.compile(r"أبيهما|أبويهما|أبيهم|جدهما|أخيهما|عمهما")


def isnads(home, ext_home, rank):
    """عدد أحاديث كل راوٍ في كل كتاب، وأزواج (التلميذ، الشيخ) من أسانيدنا.

    يُقبل الزوج إن تتالى الراويان في النص وليس بينهما إلا صيغة أداء (عن، حدثنا، سمعت…)، ولم تخالفه سلسلة القاعدة للحديث نفسه:
    لا في الترتيب، ولا في التعيين (أحدهما في السلسلة، ومكان الآخر فيها غيره).
    فإن كان الأول بعد «قال» (قال فلان: حدثنا) لم يُقبل إلا بموافقة السلسلة. وإن كان الثاني من شيوخ صاحب الكتاب ومتأخرًا طبقةً عن
    الأول، وبينهما «حدثنا»، فهو أول إسناد جديد بلا (ح). وما عداه يُترك، فالعدد أقل ما ثبت لا كل ما روى.
    """
    from export_release import LINK_BOOKS, fix_narrators
    from hadith_ids import load
    count, pairs, stat = collections.defaultdict(lambda: collections.defaultdict(set)), collections.defaultdict(set), collections.Counter()
    for b in BOOKS:
        links = {r["id"]: r["narrators"] for r in jl(ROOT / f"vowels/names/links/{b}.jsonl")} if b in LINK_BOOKS else None
        chain = collections.defaultdict(list)
        for r in read(EXT / f"hadiths/{b}.jsonl.gz"):
            if r["type"] == "hadith":
                for i in r["ids"]:
                    chain[i].append([ext_home.get(x) for x in r.get("narrators") or []])
        rows = [(r, (links.get(r["id"]) if links else r.get("narrators") and fix_narrators(r)) or []) for r in load(b) if r["type"] == "hadith"]
        first = {home.get((b, ns[0]["id"])) for _, ns in rows if ns}        # شيوخ صاحب الكتاب
        for r, ns in rows:
            text, pos, last = flat(r["text"]), 0, None
            for n in ns:
                who = home.get((b, n["id"]))
                if who is not None:
                    count[who][b].add(r["id"])
                name = flat(n["name"]).strip(" ،:«»-.")
                at = text.find(name, pos) if name else -1
                if at < 0:
                    last = None
                    continue
                if last and who is not None and last[0] is not None and who != last[0] and not JOINT.search(name) \
                        and LINK.fullmatch(text[last[2]:at]):
                    known = [c for c in chain[r["id"]] if last[0] in c and who in c]
                    agree = any((last[0], who) in zip(c, c[1:]) for c in known)
                    other = not known and any(last[0] in c[:-1] and who not in c or who in c[1:] and last[0] not in c for c in chain[r["id"]])
                    told = TOLD.search(text[:last[1]])
                    low, high = rank.get(last[0]), rank.get(who)
                    new = who in first and low and high and high > low and not re.search(r"عن|سمع", text[last[2]:at])
                    key = "إسناد جديد" if new else "وافق" if agree else "خالف" if known else "تعيين مختلف" if other else "بعد قال" if told else "بلا مقابل"
                    stat[key] += 1
                    if key in ("وافق", "بلا مقابل"):
                        pairs[last[0], who].add(r["id"])
                pos = at + len(name)
                last = None if JOINT.search(name) else (who, at, pos)
    return count, pairs, stat


# ---------- الحقول ----------

def years(s):
    """السنوات المكتوبة في النص، وهل فيه مدة أو تقريب (ما بين، قبل، بعد، نحو)."""
    ys = [int(y) for y in re.findall(r"(\d+)\s*هـ|(?<![\d/])(\d{2,3})(?=\s*(?:،|$))", s) for y in y if y]
    return ys, bool(re.search("ما بين|قبل|بعد|تقريب|قريب|نحو|حدود|آخر|أول", s))


def same_year(y, s):
    ys, loose = years(s)
    for a, z in re.findall(r"ما بين\s*(\d+)\s*هـ\s*:\s*(\d+)", s):
        if int(a) <= y <= int(z):
            return True
    if re.search("بعد", s) and any(y >= a for a in ys) or re.search("قبل", s) and any(y <= a for a in ys):
        return True
    return y in ys or loose and any(abs(y - a) <= 5 for a in ys)


def near(r, s):
    """سنة معجمنا توافق نص القاعدة. وما قال فيه التقريب «بعد سنة كذا» أو «قبل» يوافقه ما بعده أو قبله."""
    y, m = r["death_year"], re.search(r"مات[^.]{0,25}?\s(بعد|قبل)\s+(?:سنة|ال)", r.get("taqrib_text") or "")
    if m and any(a >= y if m[1] == "بعد" else a <= y for a in years(s)[0]):
        return True
    return same_year(y, s)


def classes(s):
    s = re.sub("[ًٌٍَُِّْ]", "", s or "")
    return {k for k, p in GRADES.items() if re.search(p, s)}


UNIT = {"أبو", "أبي", "عبد", "أم", "ابن", "بنت"}


def short_name(rs):
    """الاسم من أول ترجمة التقريب («مالك ابن أنس ابن مالك…» فالاسم وآباؤه)، وإلا فأول صورة في الأسانيد."""
    text = next((r["taqrib_text"] for _, r in rs if r.get("taqrib_text")), None)
    if text and not text.startswith(("ابن ", "والثا", "والد")):
        t, out, k = text.split(), [], 0

        def unit():
            nonlocal k
            if k + 1 < len(t) and (t[k] in UNIT or t[k + 1] == "الله"):
                out.append(t[k])
                k += 1
            if k < len(t):
                out.append(t[k])
                k += 1
        unit()
        while k + 1 < len(t) and t[k] in ("ابن", "بنت"):
            out.append("بن" if t[k] == "ابن" else t[k])
            k += 1
            unit()
        if len(out) > 1:
            return " ".join(out), OURS
    forms = [f["text"] for _, r in rs for f in r["forms"]]
    full = [f for f in forms if re.search(r"\s(?:بن|بنت|ابن)\s|^(?:أبو|أم|ابن|عبد)\s\S+\s", f) and not f.startswith("و")]
    return re.sub("^أبي ", "أبو ", (full or forms)[0]), ISNADS


def source(s):
    """نص المصدر كما هو، ومعه الكتاب ومواضعه إن كانت صيغته واضحة لا لبس فيها."""
    out = {"text": s}
    m = re.fullmatch(r"([^()]+?)\s*((?:[،,]?\s*\((?:\d+/\d+|صـ?\s*\d+)\)\s*[،,]?\s*(?:رقم\s*\(\d+\))?\s*)+)[.\s]*", s)
    if m:
        out["book"] = m[1]
        out["places"] = []
        for v, p, q, no in re.findall(r"\((?:(\d+)/(\d+)|صـ?\s*(\d+))\)\s*[،,]?\s*(?:رقم\s*\((\d+)\))?", m[2]):
            a = {"vol": int(v), "page": int(p)} if v else {"page": int(q)}
            out["places"].append({**a, "no": int(no)} if no else a)
    return out


def sources(raw):
    """المصادر بلا تكرار. وما بدأ بقوس («(صـ 107)») تتمةٌ للمصدر الذي قبله."""
    out = []
    for s in raw:
        s = s.strip()
        if s.startswith("(") and out:
            out[-1] += " " + s
        elif s:
            out.append(s)
    return [source(s) for s in dict.fromkeys(out)]


def opinions(rows, scholars):
    """الأقوال مجموعة تحت اسم كل عالم، بترتيب المصدر."""
    out = {}
    for r in rows:
        if not r["text"].strip():
            continue
        o = out.setdefault(r["by"], {"scholar": r["by"], "known_as": r.get("by_known_as"), "card": scholars.get(r["by"]), "sayings": []})
        o["sayings"].append(r["text"])
    return [{k: v for k, v in o.items() if v is not None} for o in out.values()]


def fact(card, key, value, src, **more):
    """يضيف قولًا في الحقل، ومصدره. والمتفق عليه بين المصدرين قول واحد بمصدرين."""
    have = card.setdefault(key, [])
    for h in have:
        if trim(h["text"]) == trim(value) and not (more.keys() - {"years"}):
            h["from"] += [src] if src not in h["from"] else []
            return
    have.append({"text": value, **more, "from": [src]})


def card(cid, rs, e, sayings, srcs, scholars):
    c = {"id": cid, "ext": e["ext"] if e else None}
    if e and e["ext"] in KIND:
        c["kind"] = KIND[e["ext"]]
    if e:
        c["name"] = e.get("short_name") or re.sub(r"\s*[،.].*$", "", e["name"], flags=re.S)
        c["full_name"], c["name_from"] = e["name"], SOURCE
    else:
        c["name"], c["name_from"] = short_name(rs)
    c["entries"] = [{"collection": b, "id": r["id"], "mentions": r["mentions"]} for b, r in rs]
    for k in FACTS:                                         # القاعدة الخارجية أولًا، ثم ما في معاجمنا
        if e and e.get(k):
            ys = years(e[k])[0] if k in ("birth", "death") else None
            fact(c, k, e[k], SOURCE, **({"years": ys} if ys else {}))
        for _, r in rs:
            if k == "kunya" and r.get("kunya"):
                fact(c, k, r["kunya"], OURS)
            elif k == "tabaqa" and r.get("tabaqa") is not None:
                fact(c, k, str(r["tabaqa"]), OURS)
            elif k == "death" and r.get("death_year"):
                have = [h for h in c.get(k, []) if OURS in h["from"]]
                if not any(h["years"] == [r["death_year"]] for h in have):
                    c.setdefault(k, []).append({"text": f"{r['death_year']}هـ", "years": [r["death_year"]], "basis": r["death_basis"],
                                                **({"uncertain": True} if r["death_uncertain"] else {}),
                                                **({"conflict": True} if r["death_conflict"] else {}), "from": [OURS]})
    for k in ("sahabi", "ruya", "mukhadram"):
        if any(r.get(k) for _, r in rs):
            c[k] = True
    hajar = {}
    for _, r in rs:
        if r.get("taqrib_text"):
            hajar.setdefault((r["taqrib_no"], r["taqrib_text"]), {
                "text": r["taqrib_text"], "grade": r["grade"], "no": r["taqrib_no"], "page": r["taqrib_page"],
                "symbols": r["taqrib_symbols"], "from": OURS})
    if e and e.get("ibn_hajar"):
        hajar["db"] = {"text": e["ibn_hajar"], "from": SOURCE}
    if hajar:
        c["ibn_hajar"] = list(hajar.values())
    notes = [{"text": e["notes"], "from": SOURCE}] if e and e.get("notes") else []
    for b, r in rs:
        for k in ("link_note", "data_issue"):
            if r.get(k) and r[k] not in [n["text"] for n in notes]:
                notes.append({"text": r[k], "from": "names", "collection": b})
    if notes:
        c["notes"] = notes
    c["opinions"], c["sources"] = opinions(sayings, scholars), sources(srcs)

    diff = []
    ours = [r for _, r in rs if r.get("death_year")]
    if e and years(e.get("death") or "")[0] and not all(near(r, e["death"]) for r in ours) or len({r["death_year"] for r in ours}) > 1:
        diff.append("death")
    if len(c.get("tabaqa", [])) > 1:
        diff.append("tabaqa")
    g = [classes((r["grade"] or "") + (" صحابي" if r.get("sahabi") else "")) for _, r in rs if r.get("taqrib_text")]
    d = classes(e.get("ibn_hajar")) if e else set()
    if d and any(x and not x & d for x in g):
        diff.append("grade")
    if diff:
        c["differs"] = diff
    return c


def build(verbose=True):
    groups, home = persons()
    links = {r["ext"]: r for r in read(EXT / "links/narrators.jsonl.gz")}
    db = {r["ext"]: r for r in read(EXT / "narrators.jsonl.gz")}
    say, src = collections.defaultdict(list), {}
    for r in read(EXT / "narrator-sayings.jsonl.gz"):
        say[r["narrator"]].append(r)
    for r in read(EXT / "narrator-sources.jsonl.gz"):
        src.setdefault(r["narrator"], []).extend(r["sources"])
    where = collections.defaultdict(set)                    # معرّفنا ← بطاقاته
    for (b, i), cid in home.items():
        where[i].add(cid)

    def target(x, i):
        if i in UNNAMED:
            return None
        got = where[i]
        if len(got) > 1:
            if x not in SPLIT:
                sys.exit(f"خطأ: {x} مربوط بـ{i}، وهو لشخصين. أضفه إلى SPLIT")
            got = {c for c in got if any(r["id"] == i and r["taqrib_no"] == SPLIT[x] for _, r in groups[c])}
        return next(iter(got))

    of, ext_home = {}, {}
    for x, e in db.items():
        t = target(x, e["id"]) if x not in APART else None
        if t is not None and t in of:
            sys.exit(f"خطأ: البطاقة {t} لها سجلان: {of[t]} و{x}")
        if t is not None:
            of[t] = x
        ext_home[x] = t if t is not None else f"ext-{x}"
    full = collections.Counter(e["name"] for e in db.values())
    scholars = {e["name"]: ext_home[x] for x, e in db.items() if full[e["name"]] == 1}

    cards = {cid: card(cid, rs, db.get(of.get(cid)), say[of.get(cid)], src.get(of.get(cid), []), scholars) for cid, rs in groups.items()}
    for x, e in db.items():
        if ext_home[x] == f"ext-{x}":
            cards[f"ext-{x}"] = card(f"ext-{x}", [], e, say[x], src.get(x, []), scholars)

    def possible(x, i, why):
        t = None if i in UNNAMED else target(x, i) if x in SPLIT or len(where[i]) == 1 else None
        for a, z in ((f"ext-{x}", t), (t, f"ext-{x}")) if t is not None else ():
            cards[a].setdefault("possible", []).append({"card": z, "agree": links[x]["agree"], "mentions": links[x]["mentions"], "reason": why})

    for x, why in APART.items():
        possible(x, db[x]["id"], why)
    for x, r in links.items():
        if r["id"] is None and r.get("candidate") is not None:
            possible(x, r["candidate"], "مرشح من محاذاة الأسانيد، ولم يثبت الربط")

    for r in read(EXT / "links/narrator-proposals.jsonl.gz"):      # ربط مقترح لم يُعتمد: يُذكر ولا يجمع البطاقتين
        x, t = f"ext-{r['ext']}", r["card"]
        if x not in cards or t not in cards or cards[t]["ext"] is not None:
            sys.exit(f"خطأ: ربط مقترح لا محل له: {r}")
        for a, z in ((x, t), (t, x)):
            ps = cards[a].setdefault("possible", [])
            if not any(p["card"] == z for p in ps):
                ps.append({"card": z})
            next(p for p in ps if p["card"] == z).update(
                reason="ترجمتهما واحدة في «تقريب التهذيب» (الاسم والطبقة والحكم)، والربط مقترح لم يُعتمد", proposed=True)

    rank = {}                                               # الطبقة إن لم يُختلف فيها
    for cid, c in cards.items():
        got = [h["text"] for h in c.get("tabaqa", [])]
        if len(got) == 1 and got[0].isdigit():
            rank[cid] = int(got[0])
    near_home = {**ext_home, **{r["ext"]: r["card"] for r in read(EXT / "links/narrator-proposals.jsonl.gz")}}
    count, pairs, stat = isnads(home, near_home, rank)
    seen = collections.defaultdict(collections.Counter)     # أحاديث القاعدة بعددها هي
    for b in BOOKS:
        for r in read(EXT / f"hadiths/{b}.jsonl.gz"):
            if r["type"] == "hadith":
                for x in set(r.get("narrators") or []):
                    seen[ext_home.get(x)][b] += 1
    link = {"teachers": collections.defaultdict(list), "students": collections.defaultdict(list)}
    for (low, high), hs in pairs.items():
        link["teachers"][low].append((high, len(hs)))
        link["students"][high].append((low, len(hs)))
    for cid, c in cards.items():
        c["hadiths"] = {}
        if count.get(cid):
            c["hadiths"][ISNADS] = {b: len(count[cid][b]) for b in BOOKS if count[cid].get(b)}
        if seen.get(cid):
            c["hadiths"][SOURCE] = {b: seen[cid][b] for b in BOOKS if seen[cid][b]}
        for k in link:
            c[k] = [{"card": i, "name": cards[i]["name"], "hadiths": n} for i, n in sorted(link[k][cid], key=lambda t: (-t[1], str(t[0])))]
    order = {cid: n for n, cid in enumerate(cards)}
    out = sorted(cards.values(), key=lambda c: (not isinstance(c["id"], int), c["id"] if isinstance(c["id"], int) else 0, order[c["id"]]))
    if verbose:
        print("أزواج الأسانيد:", dict(stat), "والمختلف منها:", len(pairs))
    return out


# ---------- الفحص ----------

def check(cards=None):
    """المنقول يقابل مصادره من غير الاعتماد على ما في البناء: كل سجل وكل قول وكل مصدر مرة واحدة."""
    cards, bad = cards or list(read(OUT)), []
    ids = [c["id"] for c in cards]
    if len(set(map(str, ids))) != len(ids):
        bad.append("معرّف بطاقة مكرر")
    by, at = {c["id"]: c for c in cards}, {}
    for c in cards:
        for e in c["entries"]:
            if at.setdefault((e["collection"], e["id"]), c["id"]) != c["id"]:
                bad.append(f"{e['collection']} {e['id']}: في بطاقتين")
    want = {(b, r["id"]): r for b in BOOKS for r in jl(ROOT / f"vowels/names/{b}.jsonl") if r["id"] not in UNNAMED}
    bad += [f"{k}: ليس في بطاقة" for k in want.keys() - at.keys()] + [f"{k}: ليس في المعاجم" for k in at.keys() - want.keys()]
    for c in cards:                                         # لا تجمع البطاقة ترجمتين
        nos = {want[e["collection"], e["id"]]["taqrib_no"] for e in c["entries"]}
        if len(nos) > 1:
            bad.append(f"{c['id']}: جمعت تراجم مختلفة {nos}")
    exts = collections.Counter(c["ext"] for c in cards if c["ext"] is not None)
    db = {r["ext"]: r for r in read(EXT / "narrators.jsonl.gz")}
    bad += [f"سجل {x}: في {exts[x]} بطاقات" for x in db if exts[x] != 1] + [f"سجل {x}: ليس في القاعدة" for x in exts if x not in db]
    card_of = {c["ext"]: c for c in cards if c["ext"] is not None}
    for x, r in db.items():
        c = card_of.get(x) or {}
        for k in FACTS:
            if r.get(k) and not any(trim(h["text"]) == trim(r[k]) and SOURCE in h["from"] for h in c.get(k, [])):
                bad.append(f"سجل {x}: {k} ضائع")
        for k in ("notes", "ibn_hajar"):
            if r.get(k) and [h["text"] for h in c.get(k, []) if h["from"] == SOURCE] != [r[k]]:
                bad.append(f"سجل {x}: {k} لا يوافق")
        if r["id"] not in UNNAMED and x not in APART and r["id"] not in [e["id"] for e in c.get("entries", [])]:
            bad.append(f"سجل {x}: ربطه بـ{r['id']} لم يُنفَّذ")
    want_say, want_src = collections.defaultdict(list), collections.defaultdict(list)
    for r in read(EXT / "narrator-sayings.jsonl.gz"):
        if r["text"].strip():
            want_say[r["narrator"]].append((r["by"], r["text"]))
    for r in read(EXT / "narrator-sources.jsonl.gz"):
        want_src[r["narrator"]] += [" ".join(s.split()) for s in r["sources"] if s.strip()]
    for c in cards:
        got = [(o["scholar"], s) for o in c["opinions"] for s in o["sayings"]]
        if sorted(got) != sorted(want_say.get(c["ext"], [])) or len(c["opinions"]) != len({o["scholar"] for o in c["opinions"]}):
            bad.append(f"{c['id']}: الأقوال لا توافق المصدر")
        got, raw = [" ".join(s["text"].split()) for s in c["sources"]], want_src.get(c["ext"], [])
        if len(set(got)) != len(got) or any(not any(s in g for g in got) for s in raw) or any(
                re.sub(r"\s", "", g) not in re.sub(r"\s", "", "".join(raw)) for g in got):
            bad.append(f"{c['id']}: المصادر لا توافق")
        for a, z in (("teachers", "students"), ("students", "teachers")):
            for t in c[a]:
                if t["card"] not in by or t["name"] != by[t["card"]]["name"] or t["card"] == c["id"]:
                    bad.append(f"{c['id']}: {a} يشير إلى خطأ {t['card']}")
                elif not any(s["card"] == c["id"] and s["hadiths"] == t["hadiths"] for s in by[t["card"]][z]):
                    bad.append(f"{c['id']}: {a} بلا مقابل في {t['card']}")
        for p in c.get("possible", []) + [o for o in c["opinions"] if "card" in o]:
            if p["card"] not in by:
                bad.append(f"{c['id']}: يشير إلى بطاقة غير موجودة {p['card']}")
        for k in FACTS:
            bad += [f"{c['id']}: {k} بلا مصدر" for h in c.get(k, []) if not h.get("from")]
    if all((ROOT / f"text/{b}/{b}.jsonl").exists() for b in BOOKS):      # النصوص ليست في المستودع كلها
        new = build(False)
        old = {json.dumps(c, ensure_ascii=False) for c in cards}
        bad += [f"{c['id']}: يخالف ما يُبنى الآن" for c in new if json.dumps(c, ensure_ascii=False) not in old]
        if len(new) != len(cards):
            bad.append(f"العدد {len(cards)} لا {len(new)}")
    return bad


def summary(cards):
    c = collections.Counter()
    for x in cards:
        c["البطاقات"] += 1
        c["من المصدرين" if x["entries"] and x["ext"] is not None else "من القاعدة وحدها" if x["ext"] is not None else "من معاجمنا وحدها"] += 1
        c["فيها أقوال"] += bool(x["opinions"])
        c["الأقوال"] += sum(len(o["sayings"]) for o in x["opinions"])
        c["المصادر"] += len(x["sources"])
        c["مصادر مفصلة"] += sum("places" in s for s in x["sources"])
        c["لها شيوخ أو تلاميذ"] += bool(x["teachers"] or x["students"])
        c["لها possible"] += "possible" in x
        c["لها ربط مقترح"] += any(p.get("proposed") for p in x.get("possible", []))
        for d in x.get("differs", []):
            c[f"اختلاف {d}"] += 1
        c["أكثر من معرّف"] += len({e["id"] for e in x["entries"]}) > 1
    return dict(c)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--show", nargs="+")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.show:
        for c in read(OUT):
            if str(c["id"]) in a.show:
                print(json.dumps(c, ensure_ascii=False, indent=1))
        return
    if not a.check:
        write(OUT, build())
    cards = list(read(OUT))
    print(summary(cards))
    bad = check(cards)
    print("\n".join(bad[:40]))
    print("المخالفات:", len(bad))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
