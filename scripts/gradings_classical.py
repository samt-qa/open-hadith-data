"""يستخرج أحكام المتقدمين من كتبهم إلى decisions/gradings-classical/<العالم>.jsonl.gz، ويقرؤها scripts/gradings.py.

    python -X utf8 -I scripts/gradings_classical.py                 # كل المصادر
    python -X utf8 -I scripts/gradings_classical.py haythami        # مصدر واحد

المصادر:
- haythami: مجمع الزوائد (ط القدسي)، ويشهد للفظه ط العلمية وط الفكر. ويُربط كل حديث فيه بحديث الكتاب الذي عزاه إليه الهيثمي بالمتن
  والصحابي، ثم بالراوي الذي ذكره في عبارته: إن لم يكن في إسنادنا رُدّ الربط.
- dhahabi: تلخيص المستدرك، من تعليقات ط العلمية بأرقامها.
- hakim وdaraqutni وbayhaqi وnasai: كلام المؤلف نفسه في نص الحديث عندنا.

كتب epub في مجلدات المالك وليست في المستودع، ولذلك يُحفظ المستخرج في decisions/. ولا يُكتب حكم من الذاكرة: كل عبارة منقولة من ملفها.
والملفات تُقرأ ولا يُنفَّذ منها شيء.
"""
import collections
import difflib
import gzip
import html
import json
import re
import sys
import zipfile
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from gradings import WORD_G, classify_quote, key, plain, put, word_grade  # noqa: E402
from hadith_ids import load  # noqa: E402

OUT = ROOT / "decisions" / "gradings-classical"
MAJMA = {"qudsi": "مجمع الزوائد ومنبع الفوائد -.epub", "ilmiyya": "مجمع الزوائد ومنبع الفوائد ط- أخرى -.epub", "fikr": "مجمع الزوائد - الفكر.epub"}
MUSTADRAK = "المستدرك على الصحيحين - ط العلمية (2266).epub"
MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u0640\u06d6-\u06ed]")
FOLD = str.maketrans("أإآٱىةئؤ", "اااايهيو")
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
# كلمات تكثر في كل حديث فلا تدل على أنه هو
STOP = set("قال قالت فقال وقال رسول النبي نبي صلي الله عليه وسلم واله سمعت يقول ان انه عن وعن رضي عنه عنها عنهما تعالي عز وجل يعني كان ايضا اني "
           "رسوله فقالت قالوا".split())
WEAK = set("بن ابن ابي ابو ابا ام بنت الي رجل من اصحاب بعض ايضا الله".split())
COMMON = set("عبدالله محمد احمد علي عمر عبدالرحمن عبدالعزيز عبدالملك ابراهيم سعيد الحسن يحيي زيد يزيد موسي سليمان اسماعيل خالد جعفر حسن الحسين يوسف يعقوب اسحاق "
             "عثمان صالح عمرو عيسي داود".split())


def tokens(s):
    s = re.sub("[\ufd40-\ufd4f\ufdf0-\ufdff]", " ", MARKS.sub("", s)).translate(FOLD)
    return re.findall("[ء-ي]+", s)


def glue(t):
    """«عبد الله» و«عبد الرحمن» كلمة واحدة."""
    out, i = [], 0
    while i < len(t):
        if t[i] == "عبد" and i + 1 < len(t):
            out.append("عبد" + t[i + 1])
            i += 2
        else:
            out.append(t[i])
            i += 1
    return out


def content(t):
    return [x for x in t if x not in STOP]


def pages(path):
    """صفحات الكتاب بترتيبها: (الرقم، النص الخام بلا رأس ولا حواش)."""
    with zipfile.ZipFile(path) as z:
        names = sorted((int(m[1]), i.filename) for i in z.infolist() if (m := re.search(r"page_(?:\d+_)?(\d+)\.xhtml$", i.filename)))
        for k, f in names:
            yield k, re.sub(r"<head>.*?</head>", "", z.read(f).decode("utf-8"), flags=re.S)


def text_of(s):
    return " ".join(MARKS.sub("", html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br[^>]*>", " ", s)))).split())


# ————— الهيثمي —————
BOOKS = ("tabaranikabir", "tabaraniawsat", "tabaranisaghir", "bazzar", "abuyala", "ahmad")
NAMES = {"tabaranikabir": "الكبير", "tabaraniawsat": "الأوسط", "tabaranisaghir": "الصغير", "bazzar": "البزار", "abuyala": "أبو يعلى|أبي يعلى", "ahmad": "أحمد"}
VERDICT = re.compile(r"(?<!\w)[وفب]*(?:ل?رجال(?:ه|هما|هم)?|[إا]سناد(?:ه|ه|ا|ان|هما|ي)?|[إا]سنادين|أسانيد(?:ه|هم)?|سند(?:ه)?|في(?:ه|ها|هما|هم)|ضعيف|ضعفه|ثقات|مرسل|منقطع|صحيح|حسن|متروك|كذاب"
                     r"|لم (?:أعرفه|أعرفهم|يسمع|يدرك|أجد)|منكر|موضوع|مجهول)(?!\w)")
RULING = re.compile(r"رواه (?!كله|كلها)")
MORE = re.compile(r"(?:وفيه|ورجال|وإسناد|وفي إسناد|قلت|وبقية)")
CLAUSE = re.compile(r"[.؛:]|[،]? ?(?<!\w)و?(?:رجال|رجاله|رجالهم|رجالهما|فيه|فيهم|فيهما|فيها|في إسناد|في إسناده|إسناد|إسناده|إسنادهما|أحد|بإسناد|بإسنادين|بأسانيد|هو|قال|بقية|لم|قد|سند|سنده|أسانيد|من طريق"
                    r"|من رواية|عن|إلا|ولفظه|لفظه|زاد|بنحوه|باختصار|في رجال|مرسلا|هكذا)(?!\w)")
HEADING = re.compile(r"[\[(]? ?(?:[\d\- ]+)?[\[(]? ?(?:باب|كتاب|أبواب)(?!\w)")


def majma(edition):
    """أحاديث طبعة من مجمع الزوائد بأرقامها: {الرقم: [الفقرات]}. وأرقام الطبعات الثلاث واحدة."""
    paras = []
    for k, t in pages(ROOT / "كتب التخريج والزوائد" / MAJMA[edition]):
        t = re.sub(r'<hr class="fns"/>.*', "", t, flags=re.S)
        t = re.sub(r'<sup class="fnn">.*?</sup>', "", t, flags=re.S)
        first = True
        for m in re.finditer(r"<(p|h[1-4])\b[^>]*>(.*?)</\1>", t, flags=re.S):
            x = re.sub(r" ?\|\d+(?= |$)", "", text_of(m[2]))   # «|103» رقم صفحة المطبوع في ط الفكر
            if x:
                paras.append((m[1], first, x))
                first = False
    entries, cur = [], None
    for tag, first, x in paras:
        m = re.match(r"\[?(\d{1,5})\]? ?[-–/ ]+(?=\S)", x) if tag == "p" else None
        if m:
            cur = (int(m[1]), [x[m.end():]])
            entries.append(cur)
        elif tag != "p" or HEADING.match(x) and len(x) < 200:
            cur = None
        elif cur:
            if first and edition != "fikr" and not re.search(r"[.»\"!؟?]$", cur[1][-1]):
                cur[1][-1] += " " + x   # فقرة قطعها آخر الصفحة
            else:
                cur[1].append(x)
    # الأرقام داخل النص ليست أرقام أحاديث: أطول سلسلة متزايدة هي الأرقام
    import bisect
    tails, idx, prev = [], [], [None] * len(entries)
    for i, (n, _) in enumerate(entries):
        k = bisect.bisect_left(tails, n)
        tails[k:k + 1], idx[k:k + 1] = [n], [i]
        prev[i] = idx[k - 1] if k else None
    keep, i = set(), idx[-1]
    while i is not None:
        keep.add(i)
        i = prev[i]
    out, nested, last = {}, set(), None
    for i, (n, p) in enumerate(entries):
        if i in keep:
            out[n] = p
            last = n
        elif last:
            nested.add(last)   # ابتلع حديثًا آخر رقمه مضطرب
    return {n: p for n, p in out.items() if n not in nested}


def split_ruling(paras):
    """(المتن، عبارة الهيثمي)، أو None."""
    i = next((i for i, p in enumerate(paras) if RULING.match(p) and cited(p)), None)
    if not i:
        return None
    rul = paras[i]
    for p in paras[i + 1:]:
        if not MORE.match(p):
            break
        rul += " " + p
    return " ".join(p for p in paras[:i] if not re.match(r"قلت ?[:؛]", p)), rul


def clause_books(c):
    """الكتب المسماة في صدر جملة «رواه …». و«الطبراني» وحده هو الكبير في اصطلاحه."""
    m = CLAUSE.search(c, 5)
    c = c[:m.start()] if m else c
    out = set()
    at = re.search("الطبراني|(?:في|و) ?الأوسط", c)
    if at:
        a = c[at.start():]
        out = {b for b in BOOKS[:3] if re.search(rf"(?<!\w)و?{NAMES[b]}(?!\w)", a)}
        if re.search("الثلاثة|معاجمه", a):
            out = set(BOOKS[:3])
        out = out or {"tabaranikabir"}
    for b in BOOKS[3:]:
        if re.search(rf"(?<!\w)و?(?:{NAMES[b]})(?!\w)", c):
            out.add(b)
    if re.match(r"و?رواه عبد الله(?: بن أحمد)?(?! بن)", c):
        out.add("ahmad")
    return out


def cited(rul):
    return clause_books(rul)


def clauses(rul):
    """جمل «رواه…» في العبارة، وكتب كل جملة."""
    cuts = [0] + [m.start() for m in re.finditer(r"(?<!\w)(?:و|ثم )رواه (?=أحمد|الطبراني|البزار|أبو يعلى|في )", rul)] + [len(rul)]
    return [(rul[a:b], clause_books(re.sub(r"^ثم ", "", rul[a:b]).lstrip("و"))) for a, b in zip(cuts, cuts[1:])]


NAME_END = (r"(?= [وف]?(?:هو|هم|هي|قد|لم|ضعفه|ضعف|وثقه|وثق|قال|متروك|ضعيف|كذاب|ثقة|مختلف|تكلم|لين|مدلس|الأكثر|الجمهور|روى|ذكره|غير|بقية|رجال|رجاله|أبوه|فيه|حديثه|جهله|كذبه|ليس|كان|ضعفوه|هذا"
            r"|اختلط|منكر|مجهول|لا|ما|شيخ|قيل|يضع|ونسب|عن|في)(?!\w)|[،.؛:()\-]|$)")
NARRATOR = re.compile(r"(?<!\w)(وفي (?:إسناد|سند|إسنادي|رجال|طريق) (?!ه)\S+(?: في \S+)? |و?في إسناده |و?في سنده |[وف]?فيه |[وف]?فيها )"
                      r"(?!من |رجل|راو|ضعف|كلام|جماعة|رجال|مدلس|انقطاع|نظر|غير |ثلاثة|اثنان|مجاهيل|جهالة|لين|قصة|زيادة|أيضا|قال|أنه|أن |ضعفاء|رواية|شيخ |مقال|بعض|إرسال|علة|امرأة|نسوة|لفظ)(.{2,60}?)" + NAME_END)


def narrators(rul, book):
    """الرواة الذين ذكرهم في إسناد هذا الكتاب: ما قيّده بكتاب آخر لا يدخل."""
    out = []
    for part, books in clauses(rul):
        if books and book not in books:
            continue
        for m in NARRATOR.finditer(part):
            scope = re.match(r"وفي (?:إسناد|سند|إسنادي|رجال|طريق) (.+)", m[1].strip())
            if scope and not re.search(NAMES[book] + ("|الطبراني" if book in BOOKS[:3] else ""), scope[1]):
                continue
            t = [x for x in glue(tokens(m[2])) if x not in WEAK]
            if t:
                out.append(t)
    return out


def present(name, words):
    """أهذا الراوي في الإسناد؟ يكفي أول اسمه إن لم يكن شائعًا، وإلا فاسمان منه."""
    hit = [x in words or "ال" + x in words or x[:-1] in words and x.endswith("ا") for x in name[:4]]
    return sum(hit) >= min(2, len(name)) or hit[0] and name[0] not in COMMON


def companion(p):
    p = re.sub(r"[«»\"\[\]]", "", p)
    p = re.sub(r" - (?:يعني|صلى|رضي)[^-]*-", " ", re.sub(r"^و?عن ", "عن ", p))
    m = re.match(r"عن (.+?)(?= (?:قال|قالت|أن|أنه|أنها|عن|رفعه|يرفعه|رضي|قالا|كان|في|وكان|وكانت|صاحب|رجل|أيضا|مولى|زوج|سمع|سمعت)(?!\w)|[،:.\-(])", p)
    return [x for x in glue(tokens(m[1])) if x not in WEAK] if m else None


RECORDS = {}
AFTER = re.compile(r"(?:لم يرو|لا يرو|لا نعلم|ولا نعلم|وهذا الحديث|هذا الحديث|تفرد|وهذا الكلام|قال ابو القاسم|وقد روي|لم يسند|هكذا رواه|حدثنا)")
SAME = re.compile(r"(?:و?به |وباسناده|و?بهذا الاسناد|وبه$)")


def load_records():
    for b in BOOKS:
        rows, index, before = [], collections.defaultdict(set), []
        for r in load(b):
            if not r.get("id"):
                continue
            t = tokens(r["text"])
            tied = bool(SAME.match(" ".join(t[:3])))
            rows.append((r["id"], t, glue(tokens(f"{r['kitab'].get('title') or ''} {(r.get('bab') or {}).get('title') or ''}")), before if tied else []))
            if not tied:
                before = glue(t[:60])
            c = content(t)
            for g in zip(c, c[1:]):
                index[g].add(len(rows) - 1)
        RECORDS[b] = rows, index


def overlap(m, t):
    """(نصيب متن المجمع الموجود في الحديث، وكثافته فيه، وأوله وآخره)."""
    blocks = [x for x in difflib.SequenceMatcher(None, m, t, autojunk=False).get_matching_blocks() if x.size]
    if not blocks:
        return 0, 0, 0, 0
    main = max(blocks, key=lambda x: x.size)
    blocks = [x for x in blocks if x.size > 1 or abs((x.b - x.a) - (main.b - main.a)) <= 6]
    n, lo, hi = sum(x.size for x in blocks), blocks[0].b, blocks[-1].b + blocks[-1].size
    return n / len(m), n / (hi - lo), lo, hi


# مواضع تساوى فيها أكثر من حديث في اللفظ، وعُيّن الصواب بالقراءة: الصحابي والراوي الذي ذكره الهيثمي
READ = {(623, "ahmad"): "ahmad:16916", (3459, "bazzar"): "bazzar:1220"}


def match(job):
    """معرّف الحديث الوحيد الذي عليه عبارة الهيثمي، أو سبب الترك."""
    book, m, co, names = job["book"], job["m"], job["co"], job["names"]
    if (job["n"], book) in READ:
        return READ[job["n"], book], "read", 1.0, 1.0
    rows, index = RECORDS[book]
    score = collections.Counter()
    for g in sorted(set(zip(m, m[1:]))):
        s = index.get(g, ())
        if len(s) <= 3000:
            for i in s:
                score[i] += 1 / (1 + len(s)) ** .3
    found = []
    for i, _ in sorted(score.items(), key=lambda x: (-round(x[1], 9), x[0]))[:100]:
        rid, t, head, before = rows[i]
        at = [k for k, x in enumerate(t) if x not in STOP]
        a, d, lo, hi = overlap(m, [t[k] for k in at])
        if a < .7 or d < .65:
            continue
        tail = " ".join(t[at[hi - 1] + 1:])
        cut = AFTER.search(tail)
        tail = content((tail[:cut.start()] if cut else tail).split())
        if len(tail) > max(3, .25 * len(m)):
            continue
        start = at[lo]
        near = set(glue(t[max(0, start - 30):at[min(lo + 4, len(at) - 1)] + 1]) + head + before[-25:])
        who = bool(co) and (all(x in near or x.removeprefix("ال") in near for x in co[:3]) or co[0] in near and co[0] not in COMMON)
        found.append((a + d, a, d, rid, who, [present(x, set(glue(t) + before)) for x in names], len(tail)))
    if not found:
        return None, "no_text"
    found = [f for f in found if f[4]]
    if not found:
        return None, "companion"
    best = max(f[0] for f in found)
    top = [f for f in found if f[0] >= best - .12]
    if names:
        top = [f for f in top if f[5][0] and sum(f[5]) * 2 >= len(names)]
        if not top:
            return None, "narrator_absent"
        named = len({f[3] for f in top}) == 1
    else:
        top = [f for f in top if f[1] >= .85 and f[2] >= .8]
        named = False
        if not top:
            return None, "text_weak"
    if len(top) > 1:
        return None, "ambiguous"
    s, a, d, rid, _, _, tail = top[0]
    if len(m) < 4 and not (a == d == 1 and tail == 0):
        return None, "short"
    return rid, "named" if named else "plain", round(a, 2), round(d, 2)


def similar(a, b):
    return difflib.SequenceMatcher(None, tokens(a), tokens(b), autojunk=False).ratio()


def haythami():
    ed = {e: majma(e) for e in MAJMA}
    jobs, why = [], collections.Counter()
    for n, paras in ed["qudsi"].items():
        s = split_ruling(paras)
        if not s:
            why["no_ruling"] += 1
            continue
        body, rul = s
        if not VERDICT.search(re.sub(r"^رواه [^،.]*?(?=[،.]| و?(?:رجال|في|إسناد)|$)", "", rul)):
            why["no_verdict"] += 1
            continue
        others = [split_ruling(ed[e][n]) for e in ("ilmiyya", "fikr") if n in ed[e]]
        if not any(o and similar(rul, o[1]) >= .85 for o in others):
            why["not_witnessed"] += 1   # لا تشهد لعبارته طبعة ثانية
            continue
        co, m = companion(paras[0]), content(tokens(re.sub(r"^\W*و?عن ", "", body)))
        while m and co and (m[0] in co or m[0] in WEAK or m[0] == "عبد" or "عبد" + m[0] in co):
            m = m[1:]
        if len(m) < 2:
            why["no_matn"] += 1
            continue
        for b in BOOKS:
            if b in set().union(*(x for _, x in clauses(rul))):
                jobs.append({"n": n, "book": b, "m": m, "co": co, "names": narrators(rul, b), "rul": rul})
    print("haythami", dict(why), "jobs", len(jobs))
    with Pool(9, initializer=load_records) as p:
        res = p.map(match, jobs, chunksize=100)
    fate, by_id = collections.Counter(), collections.defaultdict(list)
    for j, r in zip(jobs, res):
        fate[j["book"], r[1]] += 1
        if r[0]:
            by_id[r[0]].append((j, r))
    for k in sorted(fate):
        print("  ", *k, fate[k])
    out = []
    for rid, L in by_id.items():
        for j, r in L:
            rul = plain(j["rul"]).strip()
            all_books = set().union(*(x for _, x in clauses(rul)))
            had, isn, gen, flaws, q = haythami_class(rul, j["book"], all_books)
            o = put({"id": rid, "by": "haythami", "text": rul}, had, isn, gen, flaws, q)
            o.update(ref=f"مجمع الزوائد ({j['n']})", source="majma-zawaid", match=[r[1], *r[2:]])
            out.append(o)
    return out


def haythami_class(rul, book, books):
    """«إسناده حسن» بعد كتاب واحد حكم على إسناده. وبعد كتب لا يُعلم أيها أراد، فلا يُصنَّف إلا ما سماه: «وإسناد البزار حسن»، أو جمعه: «وإسنادهما حسن»."""
    names = NAMES[book] + ("|الطبراني" if book in BOOKS[:3] else "")
    # كتاب آخر مذكور في أثناء العبارة: «وهو عند الطبراني في الكبير موقوف»
    late = {b for b in BOOKS if b != book and re.search(rf"(?<!\w)و?(?:في |عند |إسناد |رجال )(?:{NAMES[b]})(?!\w)", rul)}
    if book not in BOOKS[:3] and re.search(r"(?<!\w)و?(?:عند |في |إسناد |رجال |رواه )?الطبراني", rul):
        late.add("tabaranikabir")
    many = re.search(r"(?<!\w)(?:أحدها|أحدهما|أحد إسنادي\w*|بأسانيد|بإسنادين|بعض طرقه|مرفوعا وموقوفا|موقوفا ومرفوعا|مرسلا وم(?:تص|وصو)لا|م(?:تص|وصو)لا ومرسلا)(?!\w)", rul)
    if len(books) == 1 and not late and not many:
        *k, q = classify_quote(re.split(r"(?<!\w)(?:وروى|وقد روى|وله طريق|وقد رواه)(?!\w)", rul)[0], names)   # ما بعدها رواية أخرى
        return *k, q or bool(CONDITION.search(rul))
    tab = sum(b in BOOKS[:3] for b in books | late | {book}) > 1
    m = re.findall(rf"(?<!\w)و?إسناد (?:{NAMES[book] if tab else names}) ({WORD_G})(?!\w)", rul)
    if not m and not late - books and not many:
        m = re.findall(rf"(?<!\w)و?{'إسنادهما' if len(books) == 2 else 'أسانيدهم'} ({WORD_G})(?!\w)", rul)
    return None, word_grade(m[0]) if len(m) == 1 else None, None, [], True


# ————— الذهبي في التلخيص —————
TALKHIS = (r"(?<!\w)[وفبل]*(?:ال)?(?:صحيح|صح|صحته?|يصح|ضعي?ف|ضعفوه|ضعفه|ضعفاء|شرط|شرطهما|منكر|منكرة|مناكير|أنكر\w*|موضوع|باطل|بطل|كذب|كذاب|مرسل|إرسال|منقطع|انقطاع|واه|واهي|واهية|وهاه|متروك|تركوه|تركه|ثقة|ثقات|وثق\w*|مجهول"
           r"|مجهولان|جهالة|لين|لينه|هالك|هلكى|ساقط|غريب|حسن|جيد|قوي|بالقوي|بقوي|حجة|يحتج|يعرف|أعرفه|يدرى|يدري|يدرك|أدرك|يدركه|يلق\w*|يسمع|يسمعه|سمع|تالف|مظلم|متهم|اتهم\w*|خطأ|وهم|علة|معلول|بشيء|لا شيء|عدم|صدوق|سوء|سيء|سيئ"
           r"|عجائب|طامات|يضع|وضع|وضعه|شاذ|صالح|موقوف|أوقفه|وقفه|معضل|مضطرب|نظر|مختلف|بالمعروف|بمعروف|رافضي\w*|دجال|مدلس|بثقة)(?!\w)")


def dhahabi():
    """تعليقات ط العلمية: «[التعليق - من تلخيص الذهبي] ١٠٠٨ - …»، والرقم رقم حديثها. ويُربط حديثها بحديثنا (ط الرسالة) بالنص."""
    had, com, where = {}, {}, {}
    cur = None
    for _, t in pages(ROOT / "كتب السنة" / MUSTADRAK):
        t = re.sub(r"<hr ?/>.*?(?=<p class=\"text-center\">|$)", "", t, flags=re.S)
        page = re.search(r"الجزء: (\d+) - الصفحة: (\d+)", t)
        for m in re.finditer(r"<p\b([^>]*)>(.*?)</p>", t, flags=re.S):
            if "text-center" in m[1]:
                continue
            x = text_of(m[2])
            note = "تلخيص الذهبي]" in x
            x = re.sub(r"^.*?تلخيص الذهبي\] ?", "", x).translate(DIGITS)
            k = re.match(r"(\d{1,4}) - ?", x)
            if note:
                if k:
                    com.setdefault(int(k[1]), []).append(x[k.end():])
                    where[int(k[1])] = page.groups() if page else None
                continue
            if k:
                cur = int(k[1])
                had[cur] = x[k.end():]
            elif cur:
                had[cur] += " " + x
    print("dhahabi", "hadiths", len(had), "comments", len(com), "dup", sum(len(v) > 1 for v in com.values()))
    rows, index = [], collections.defaultdict(set)
    for r in load("hakim"):
        if r.get("id"):
            c = content(tokens(r["text"]))
            rows.append((r["id"], c))
            for g in zip(c, c[1:], c[2:]):
                index[g].add(len(rows) - 1)
    out, why, last = [], collections.Counter(), 0
    for n in sorted(com):
        said = [plain(x).strip(" .،") for x in com[n]]
        if len(said) != 1 or n not in had:
            why["number"] += 1
            continue
        said = said[0]
        if re.search(r"(?<!\w)يعني(?!\w)|رقم \d|كما قال الحاكم|معقبا على|قال الذهبي", said):
            why["editor_words"] += 1   # كلام أدخله ناشر الطبعة في عبارة الذهبي
            continue
        if not re.search(TALKHIS, said):
            why["not_a_ruling"] += 1   # «قد أخرجاه»، «وله شاهد»: استدراك وليس حكمًا
            continue
        if not said or re.match(r"(?:سكت عنه|حذفه|لم يذكره|لم يورده|حذف)", said):
            why["silent"] += 1   # خبر الناشر أن الذهبي سكت، وليس حكمًا
            continue
        c = content(tokens(had[n]))
        score = collections.Counter()
        for g in sorted(set(zip(c, c[1:], c[2:]))):
            for i in index.get(g, ()):
                score[i] += 1
        best = []
        for i, _ in score.most_common(4):
            s = difflib.SequenceMatcher(None, c, rows[i][1], autojunk=False).ratio()
            best.append((s, i))
        best.sort(reverse=True)
        if not best or best[0][0] < .8 or len(best) > 1 and best[1][0] > best[0][0] - .05:
            why["text"] += 1
            continue
        s, i = best[0]
        # «وقد روي بإسناد صحيح»، «وعن وهب بإسناد واه»: حكم على رواية أخرى
        lead = re.split(r"(?<!\w)(?:وقد روي|وروي|ورواه|وله شاهد|وشاهده|وعن )", said)[0]
        lead = re.sub(r"^(?:قلت ?[:؛]? ?)?(?:لا والله )?(?:لا )?(?:بل )?(?:(?:هو|وهو|ذا|هذا|والحديث|والخبر|الحديث|الخبر) (?!حديث|إسناد|خبر))?", "", lead)
        had_, isn, gen, flaws, q = classify_quote(lead, None)
        o = put({"id": rows[i][0], "by": "dhahabi", "text": said}, had_, isn, gen, flaws, q or bool(CONDITION.search(said)))
        o.update(ref="تلخيص المستدرك ({}/ {})، رقم {}".format(*where[n], n), source="talkhis-dhahabi", match=[round(s, 2), n])
        out.append(o)
        why["ok"] += 1
    print("  ", dict(why))
    return out


# ————— كلام المؤلف في كتابه —————
OWN = {"hakim": ("hakim", "المستدرك", "الحاكم|أبو عبد الله"), "daraqutni": ("daraqutni", "سنن الدارقطني", "أبو الحسن|الشيخ أبو الحسن|علي|الشيخ|علي بن عمر"),
       "bayhaqi": ("bayhaqi", "السنن الكبرى للبيهقي", "الشيخ|الشيخ أحمد|الإمام أحمد"), "nasai": ("nasaikubra", "السنن الكبرى للنسائي", "أبو عبد الرحمن")}
EV = (r"(?<!\w)(?:صحيح|حسن|ضعيف|منكر|باطل|موضوع|مرسل|منقطع|غريب|خطأ|محفوظ|بمحفوظ|ثابت|بثابت|بصحيح|بمتصل|يثبت|يصح|موقوف|جيد|مجهول|بالقوي|بقوي|قوي|متصل|لا أصل له|مضطرب|معضل|وهم|ضعف|بالصواب|الصواب|هو الصحيح|هو المحفوظ"
      r"|لين|لا يحتج به|لا تقوم به حجة|مقال|نظر|كلهم ثقات|ثقات|موصول|صحاح)")
WHAT = rf"(?:و?هذا|و?هذه|و?هو|و?كلا|و?ليس)(?! لا يعلل| بخلاف| خلاف| يخالف| شاهد| الحديث رواه| ثابت عن) (?:[^.¶،؛:]{{0,60}}? )??{EV}(?!\w)"
SELF_RULE = re.compile(
    rf"(?:{WHAT}"
    rf"|و?(?:هذا |في )?(?:إسناده?|الإسناد) [^.¶،؛:]{{0,30}}?{EV}(?!\w)"
    rf"|(?:حديث )?(?:صحيح|حسن|ضعيف|مرسل|موقوف|منقطع|منكر|باطل)(?: (?:صحيح|حسن|موقوف|مرسل|الإسناد|متصل|أيضا))?(?= ?[.¶،]| على شرط|$)"
    rf"|(?:و?رجاله|و?رواته|و?كلهم) (?:كلهم )?ثقات(?!\w)"
    rf"|و?(?:لا|لم) (?:يصح|يثبت)(?!\w))")
OTHERS = re.compile(r"[ .،؛¶/]*(?:قاله|قال ذلك|كذا قال|كذلك قال|هكذا قال|وهذا قول|هذا قول|ذكره أبو داود|حكاه)(?!\w)")   # «وهو منكر. قاله أبو داود»
SECOND = re.compile(r"[»\"][ .¶،/]{1,4}(?:[^»\"«]{0,400}?[.¶] ?)?و?(?:قد )?(?:روي|رواه|روى|رويناه?|روينا|خالفه|تابعه|في رواية|في حديث)(?!\w)")
CONDITION = re.compile(r"(?<!\w)(?:إن كان|كان كذلك|إن صح|إن سلم|لو سلم|لولا|إلا أن\w*|غير أن\w*|لكنه?|ولكنه?|فإن سلم|لو صح|والصواب|والمحفوظ|والصحيح|وإن كان)(?!\w)")
WEAKNESS = r"(?:ضعيف|ضعيفان|متروك|متروكان|كذاب|يضع الحديث|مجهول|مجهولان|ليس بالقوي|ليس بقوي|غير قوي|لا يحتج به|غير محتج به|ليس بشيء|سيئ الحفظ|واه|ليس بثقة|غير ثقة|ليس بذاك(?: المشهور)?|لا أعرفه|لا نعرفه|ضعيف جدا|منكر الحديث)"
ON_MAN = re.compile(rf"(?:تفرد به (?:هكذا )?)?([ء-ي][^.¶،:]{{1,60}}?) (?:هذا |و?هو |و?هم |جميعا )?{WEAKNESS}(?!\w)")
CHAIN = re.compile(r"(?<!\w)و?(?:حدثنا|حدثناه|أخبرنا|أخبرناه|أنبأنا|حدثني|أخبرني|نا|ثنا|أنا|أخبرنيه|حدثنيه|أنبأ|قرئ)(?!\w)")
TURN = re.compile(r"(?<!\w)(?:و?رواه|و?روي|و?رو[يى]|و?خالفه|و?تابعه|و?كذلك|و?أما|و?قيل|و?حديث|و?روينا|و?أخرجه|و?رويناه|و?اختلف|و?بمعناه|و?في الباب)(?!\w)")


def sentences(t):
    """الجمل بعد آخر علامة تنصيص، أو بعد آخر سند في النص إن لم يكن له علامة."""
    cut = max(t.rfind("»"), t.rfind('"'))
    return t[cut + 1:] if cut > 0 else None


def own_class(said, man):
    """الدرجة من جملة الحكم الأولى وحدها: ما بعدها كلام في الرواة أو في رواية أخرى."""
    lead = re.split(r"[،؛:.]", said)[0].strip()
    q = bool(CONDITION.search(said))
    if man:
        m = re.search(r"(?<!\w)و?(?:حديثه )?هذا حديث (منكر|باطل|موضوع)(?!\w)", said)
        return word_grade(m[1]) if m else None, None, None, ["majhul"] if re.search(r"(?<!\w)مجهول(?:ان)?(?!\w)", lead) else [], q
    lead = re.sub(r"(?<!\w)حديث (?:(?:كبير|عال|شاهد|عزيز|مشهور|مخرج|جليل) )+", "حديث ", lead)
    lead = re.sub(r"(?<!\w)(غريب) (صحيح|حسن)(?!\w)", r"\2 \1", lead)
    lead = re.sub(r"^و?هذا (?:أيضا )?(?=صحيح|حسن|ضعيف|منكر|باطل)|^و?هو (?=صحيح|حسن|ضعيف|منكر)|^و(?=هذا|هو|إسناد)", "", lead)
    if re.search("الإسناد صحيح|مرسل (?:حسن|جيد)", lead):
        return None, None, None, ["mursal"] if "مرسل" in lead else [], True
    had, isn, gen, flaws, q2 = classify_quote(lead, None)
    if re.search(r"وإن كان (?:موقوفا|مرسلا)", said):
        flaws = sorted({*flaws, "mawquf" if "موقوفا" in said else "mursal"})
    return had, isn, gen, flaws, q or q2


def own(by):
    """أول حكم للمؤلف بعد المتن مباشرة. فما جاء بعد سند آخر، أو بعد ذكر رواية أخرى، لا يُنسب إلى حديث السجل."""
    book, title, me = OWN[by]
    out, why = [], collections.Counter()
    for r in load(book):
        if not r.get("id"):
            continue
        t = " ".join(plain(re.sub(r"\n+", " ¶ ", r["text"])).split())
        if by == "bayhaqi":   # السطر عنده آخر صفحة لا آخر جملة، إلا بعد علامة وقف
            t = re.sub(r"(?<![.:؟!\"»]) ¶ ", " ", t)
        if by == "hakim":   # وكذلك هنا، إلا أن يبدأ السطر بسند أو حكم أو شاهد
            t = re.sub(rf"(?<![.:؟!\"»]) ¶ (?!{CHAIN.pattern}|و?هذا |صحيح |و?شاهده|وله |ولهذا |وقد احتج|﷽)", " ", t)
        tail = sentences(t)
        if tail is None:
            # بلا علامات تنصيص: جملة مستقلة بعد نقطة أو سطر، ولا سند بعد أول السند
            m = re.search(r"[.¶] ?(?=(?:قال (?:%s) ?: ?)?و?(?:هذا (?:حديث|إسناد|مرسل|منقطع|صحيح|ضعيف|باطل|موقوف)|إسناده? (?:صحيح|حسن|ضعيف)))" % me, t)
            if not m:
                continue
            tail = t[m.end():]
            if CHAIN.search(re.split(r"[.¶]", t[:m.start()], maxsplit=1)[-1]):
                why["second_chain"] += 1
                continue
            isnad = t[:m.start()]
        else:
            isnad = t[:len(t) - len(tail)]
        if SECOND.search(isnad):
            why["second_narration"] += 1   # الحكم على رواية أخرى ساقها بعد الحديث
            continue
        tail = re.sub(r"^[ .¶،؛)\]\-]+", "", tail)
        tail = re.sub(rf"^قال (?:{me})(?: ﵀| رحمه الله)? ?[:؛]? ?", "", tail)
        if by == "hakim":   # يذكر حال رواته قبل حكمه أحيانا، ثم يقول «هذا حديث»
            m = re.search(r"(?:^|[.¶] ?)(?=هذا (?:حديث|إسناد) )", tail)
            if m and not CHAIN.search(tail[:m.start()]) and not TURN.search(tail[:m.start()]):
                tail = tail[m.end():]
        m = SELF_RULE.match(tail)
        man = None
        if not m:
            man = ON_MAN.match(tail)
            if man:
                name = [x for x in glue(tokens(re.sub(r"^تفرد به ", "", man[1]))) if x not in WEAK]
                words = set(glue(tokens(isnad)))
                if not name or len(name) > 7 or not present(name, words) or TURN.match(man[0]) or CHAIN.search(man[0]) or re.search(r"(?<!\w)(?:قال|عن|حديث|رواه|غير|لم|ولم)(?!\w)", man[1]):
                    why["man_not_in_isnad"] += 1
                    continue
                m = man
        if not m:
            why["no_ruling"] += 1
            continue
        end = re.search(r"\.(?= |$)|¶", tail[m.end():])
        said = (tail[:m.end() + end.start()] if end else tail).strip(" .،¶")
        if CHAIN.search(said):   # الجملة موصولة بسند آخر
            c = CHAIN.search(said)
            if c.start() < m.end():
                why["chain_in_ruling"] += 1
                continue
            said = said[:c.start()].strip(" .،")
        if by == "nasai":   # «خالفه فلان» وما بعدها مدخل إلى الحديث التالي وعنوانه
            said = re.split(r" ?[،.]? ?(?:خالفه|(?<=[،.] )تابعه|قال أبو عبد الرحمن)(?!\w)", said)[0].strip(" .،")
        if OTHERS.match(tail[m.end() + end.start():] if end else ""):
            why["another_scholar"] += 1
            continue
        if by == "hakim" and re.search("بالصواب", said[:60]):
            why["comparison"] += 1
            continue
        loc = (r.get("loc") or [{}])[-1]
        o = put({"id": r["id"], "by": by, "text": said}, *own_class(said, bool(man)))
        o.update({"ref": f"{title} ({loc['juz']}/ {loc['page']})"} if loc.get("page") else {}, source="own-text", match=["man" if man else "rule"])
        out.append(o)
    print(by, len(out), dict(why))
    return out


SOURCES = {"haythami": haythami, "dhahabi": dhahabi, **{k: (lambda k=k: own(k)) for k in OWN}}


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or SOURCES:
        one = {}
        for o in SOURCES[name]():   # العبارة نفسها على الحديث نفسه في موضعين من الكتاب: صف واحد بمرجعين
            k = o["id"], key(o["text"])
            if k in one:
                if o["ref"] not in one[k]["ref"].split(" | "):
                    one[k]["ref"] += " | " + o["ref"]
            else:
                one[k] = o
        rows = list(one.values())
        rows.sort(key=lambda o: (o["id"].split(":")[0], [int(x) if x.isdigit() else x for x in re.findall(r"\d+|\D+", o["id"].split(":")[1])].__repr__(), o.get("ref", "")))
        data = "".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n" for o in rows).encode("utf-8")
        with open(OUT / f"{name}.jsonl.gz", "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as z:
            z.write(data)
        print(name, len(rows), collections.Counter(o["id"].split(":")[0] for o in rows))


if __name__ == "__main__":
    main()
