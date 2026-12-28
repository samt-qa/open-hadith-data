"""أحاديث أقسام ليست في طبعاتنا المعتمدة، تُستخرج من طبعات أخرى: decisions/added-editions/<كتاب>.jsonl.gz.

قرار المالك 2026-12-28: «نعم، أضفها». السجل: Docs/changes/2026-12-28-other-editions.md.
يحتاج ملفات base/shamela (ليست في المستودع). الناتج في المستودع بلا تشكيل، ويدرجه hadith_ids.load.
وما صُحّح منه بموافقة المالك فقيده في decisions/source-fixes.json (ما فيه `id`).
ما يُضاف مفردًا مكانه في decisions/added-editions/selection.json، وما يُضاف قسمًا كاملًا حدوده هنا.

    python -X utf8 -I scripts/added_editions.py            يبني كل الكتب
    python -X utf8 -I scripts/added_editions.py --check    يبني ويقارن بالموجود
"""
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from extract_shamela import AR, VERSE_REF, clean, tidy_title  # noqa: E402

OUT = ROOT / "decisions" / "added-editions"
SPAN = re.compile(r"<span[^>]*data-type=['\"]title['\"][^>]*>(.*?)</span>", re.S)
LEAF = re.compile(r"\s*\[[خظس]:\s*[٠-٩]+\s*/?\s*[أبا]\]\s*")   # ورقة المخطوط في هامش المطبوع
PRINTED = re.compile(r"⦗([٠-٩]+)⦘")
HEAD = re.compile(r"^[^\S\n]*([٠-٩]+)(?: *-| +(?=⦗))\s*", re.M)
METER = re.compile(r"\s*\[(?:البحر )?(?:الطويل|الكامل|الرجز|البسيط|الوافر|الخفيف|المتقارب|السريع|الرمل|المنسرح|المديد|الهزج|المجتث)\]")
SURA1 = re.compile(r"\s*\[[صقن]:\s*[٠-٩]+(?:\s*[-–،,]\s*[٠-٩]+)*\]")       # سورة اسمها حرف واحد
JOINED = re.compile(r"\b(عبد|عبيد)(الله|الرحمن|الرحيم|الرزاق|الملك|العزيز|الوهاب|الواحد|الكريم|الحميد|الأعلى)\b")

EDITIONS = {  # المعرّف في الشاملة: الاسم والجزء الذي أُخذ منه
    "84": "المصنف، ط دار التأصيل الثانية",
    "5610": "الجامع لمعمر بن راشد برواية عبد الرزاق (الجزآن 10 و11 من المصنف، ت الأعظمي)",
    "1353": "المعجم الكبير، قطعة من المجلدين 13 و14، ت فريق بإشراف سعد الحميد وخالد الجريسي",
    "1428": "المعجم الكبير، قطعة من المجلد 21، ت فريق بإشراف سعد الحميد وخالد الجريسي",
    "602": "الأحاديث التي سقطت من مطبوع المعجم الأوسط، ت سعد الحميد",
    "12862": "كشف الأستار عن زوائد البزار للهيثمي، ت الأعظمي",
}


def plain(t):
    """بلا تشكيل: تشكيل الطبعات لا يُنشر. ويُفصل «عبدالله» عن «عبد الله» كسائر الكتب."""
    from export_release import strip_vowels
    return JOINED.sub(r"\1 \2", strip_vowels(t))


def body(html):
    """متن الصفحة بلا حاشيتها ولا علاماتها: أرقام الحواشي، وأوراق المخطوط، وعلامة آخر الآية «*﴾»."""
    t = re.split(r"_{9,}|<hr\s*/?>", html)[0]
    t = re.sub(r"\(¬\*\)|\([¬^][٠-٩]+\)", "", t)
    t = LEAF.sub(" ", t)
    return re.sub(r"\s*\*\s*﴾", "﴾", t)


def tidy(t, slash=False):
    """النص بعد حذف الوسوم. وتُحذف الفراغات التي بقيت مكان رقم الحاشية، والشرطة المائلة إن كانت حدَّ ورقة مخطوط."""
    if slash:
        t = re.sub(r"\s*/\s+|\s+/\s*", " ", t).replace("/", "")
    t = METER.sub("", clean(t)).replace("¬", "").replace("_ج", "﵇")   # «_ج» رسم «عليه السلام» في خط الشاملة (الكبير 14160)
    t = re.sub(r"\s*﴿[٠-٩]+﴾", "", t)                    # رقم الآية داخل الآية
    t = re.sub(r" ?\([٠-٩*]\)|(?<=[ء-ي\u064b-\u0652])٠(?=،)|(?<=، )١(?=عَ?نْ?)", "", t)   # رقم حاشية بقي في المتن
    t = re.sub(r"\s*-١٠ - ٢٣٦٣ - ", "\n", t)              # رقم الحديث أُعيد في أول الصفحة (كشف الأستار 3/111)
    t = re.sub(r"\s*\*\s*", " ", t)                      # نجمة بين الآيتين
    return re.sub(r"[ \t]+([،؛:.؟!»)])", r"\1", t).replace("« ", "«").strip(" ،\n")


def finish(text):
    """← (النص بلا تشكيل، إحالات الآيات). الإحالة «[البقرة: ٢٢٢]» من عمل المحققين، فتُنقل إلى حقلها كسائر الكتب."""
    refs = [m.group(0).strip() for r in (VERSE_REF, SURA1) for m in r.finditer(text)]
    m = re.search(r"(?<=﴾) *بال(بقرة: ٢٠٢)\]", plain(text))   # ط التأصيل 9716: «﴿…﴾ بالبقرة: ٢٠٢]»، قوس مصحَّف
    if m:
        refs, text = [f"[ال{m.group(1)}]"], plain(text).replace(m.group(0), "")
    text = plain(SURA1.sub("", VERSE_REF.sub("", text)))
    text = re.sub(r"[ \t]+([،؛:.؟!»)])", r"\1", re.sub(r"[ \t]{2,}", " ", text)).strip()
    # رسم المصحف الإملائي داخل القوسين: «يا أيها»، وفي الكبير 13853 «م ن ضعف»
    text = re.sub("﴿[^﴾]*﴾", lambda m: re.sub(r"\b(?:ياأيها|يأيها)", "يا أيها", m.group(0)).replace("م ن ضعف", "من ضعف"), text)
    return text, [plain(x) for x in refs]


def joined(before, chunk):
    """تتمة الحديث في الصفحة التالية: سطر جديد إن تم الكلام قبلها، وإلا فمسافة."""
    end = re.sub(r"<[^>]+>|⦗[٠-٩]+⦘", "", before).rstrip()
    return before.rstrip() + ("\n" if not end or end[-1] in '.:؟!»"﴾' else " ") + chunk.lstrip()


def pages(book):
    data = json.loads((ROOT / "base" / "shamela" / book / f"{book}.json").read_text(encoding="utf-8"))
    return data["pages"]


def numbered(book, first, last, start, vol=None, slash=False, misprint=None, skipped=(), repeated=(), stray=()):
    """أحاديث كتاب مرقم، ورقم الحديث في أول السطر. first..last مدخلات المتن، وstart الرقم السابق لأول حديث.

    يُقبل الرقم إن كان التالي لسابقه، وإلا توقف. misprint: {المطبوع: الصواب}، وskipped أرقام لا وجود لها في المطبوع، وrepeated أرقام
    تكررت فيه لحديثين متتاليين (ويُوصف الثاني بـ rep=2). وt رقم العنوان في ترتيب الكتاب، فالعنوانان المتتاليان بلفظ واحد بابان.
    وما بين العنوان وأول حديث بعده ليس من الحديث السابق: يُلحق بالعنوان إن كان علامة، وإلا لزم أن يكون في stray (يُترك).
    """
    out, kitab, title, n, t = [], None, None, start, 0
    state = None                 # آخر علامة: عنوان أو حديث
    left = []
    for i, p in enumerate(pages(book)[first:last], first):
        page = {"juz": int(p["vol"]) if str(p.get("vol") or "").isdigit() else vol, "page": p["page"]}
        html, pos, marks = body(p["text"]), 0, []
        for m in SPAN.finditer(html):
            marks.append((m.start(), m.end(), "title", m.group(1)))
        for m in HEAD.finditer(html):
            k = int(m.group(1).translate(AR))
            k = (misprint or {}).get(k, k)
            while n + 1 in skipped:
                n += 1
            if k == n + 1 or k == n and k in repeated:
                marks.append((m.start(), m.end(), "hadith", k))
                n = k
        marks.sort()
        # عنوان بلا وسم في أول الصفحة (في الكبير 13 موضعان): كل صفحة فيه تبدأ بحديث جديد أو عنوان
        if book == "1353" and marks and marks[0][2] == "hadith" and html[:marks[0][0]].strip():
            marks.insert(0, (0, marks[0][0], "title", html[:marks[0][0]]))
        for a, b, kind, val in marks + [(len(html), len(html), None, None)]:
            chunk = html[pos:a]
            if chunk.strip() and state == "title":
                rest = tidy(chunk)
                if rest == "؟":
                    title += rest
                elif rest and rest not in ("[[", "]]"):
                    left.append(rest)
            elif out and chunk.strip():
                if out[-1]["loc"][-1] != page:
                    out[-1]["loc"].append(dict(page))
                out[-1]["raw"] = joined(out[-1]["raw"], chunk) if pos == 0 else out[-1]["raw"] + chunk
            if kind == "title":
                x = tidy_title(tidy(re.sub(r"\[\[|\]\]", "", val)).replace("\n", " "))
                if book == "12862" and re.match("(?:كتاب|أبواب) ", plain(x)):
                    kitab, title = x, None
                elif x:
                    title, t = x, t + 1
            elif kind == "hadith":
                # أول الصفحة قد يكون تتمة، والصفحة المطبوعة التي يبدأ فيها الحديث بعد آخر علامة صفحة
                seen = PRINTED.findall(html[:b])
                loc = {**page, "page": int(seen[-1].translate(AR))} if seen else dict(page)
                again = {"rep": 2} if out and out[-1]["n"] == val else {}
                out.append({"n": val, **again, "kitab": kitab, "title": title, "t": t, "entry": i, "loc": [loc], "raw": ""})
            state = kind or state
            pos = b
    if out[-1]["n"] - start - len(skipped) + len(repeated) != len(out):
        sys.exit(f"خطأ: {book}: {len(out)} حديثًا، وآخر رقم {out[-1]['n']}")
    odd = [x for x in left if not any(plain(x).startswith(s) for s in stray)]
    if odd or len(left) != len(stray):
        sys.exit(f"خطأ: {book}: نص بعد العنوان لم يُحسم: {[plain(x) for x in left]}")
    for r in out:
        for x in PRINTED.findall(r["raw"]):
            if int(x.translate(AR)) not in {y["page"] for y in r["loc"]}:
                r["loc"].append({"juz": r["loc"][-1]["juz"], "page": int(x.translate(AR))})
        r["loc"].sort(key=lambda x: (x["juz"] or 0, x["page"]))
        r["text"] = tidy(r.pop("raw"), slash)
    return out


def entry(collection, new_id, after, book, r, numbers, reason, **more):
    text, refs = finish(r["text"])
    if not text:
        sys.exit(f"خطأ: {new_id} بلا نص")
    e = {"id": f"{collection}:{new_id}", "collection": collection, "mode": "insert", "after": f"{collection}:{after}",
         "numbers": numbers, "loc": r["loc"], "text": text, "source": {"shamela": int(book), "entry": r["entry"]},
         "edition": EDITIONS[book], "reason": reason}
    if refs:
        e["verse_refs"] = refs
    e.update({k: v for k, v in more.items() if v is not None})
    return e


def section(n, title):
    return {"n": n, "title": plain(title) if title else None}


# ---- مصنف عبد الرزاق ----
def tasil(r):
    """حديث ط دار التأصيل كما استُخرج، بلا علامات الحواشي الباقية في المتن."""
    t = r["text"].split("\n* * *")[0]
    t = re.sub(r"- *ﷺ *-", "ﷺ", t)
    t = re.sub(r" ?\([٠-٩*]\)", "", t)
    t = t.replace("*", "")
    if t.count("[") > t.count("]") and t.lstrip().startswith("["):
        t = t.lstrip()[1:]
    t = re.sub(r"[ \t]{2,}", " ", t)
    return {**r, "entry": r["source"]["entry"], "text": tidy(t)}


def abdurrazzaq(sel):
    path = ROOT / "text" / "abdurrazzaq" / "witness-84.jsonl"
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    rows = [tasil(r) for r in rows if r["type"] == "hadith" and r["numbers"]["printed"]]
    by_n = {r["numbers"]["printed"][0]: r for r in rows}
    strip_no = lambda t: re.sub(r"^\s*[٠-٩]+\s*-\s*", "", t)
    num = lambda n: {"printed": [], "in_edition": n}
    out = []
    for n, place in sel["items"].items():
        r = by_n[int(n)]
        bab = None
        if "bab" in place:
            bab = {"n": place["bab"]}
        elif "bab_new" in place:
            bab = {"n": BAB_IDDA, "title": place["bab_new"]}
        out.append(entry("abdurrazzaq", f"t{n}", place["after"].split(":")[1], "84", r, num(int(n)),
                         "ليس في الطبعة المعتمدة (ت الأعظمي)، وهو في ط دار التأصيل", bab=bab))
    # أكثر كتاب المناسك: ساقط من نسخة الأعظمي
    babs, n0, late = [], 131, None
    for n in range(9601, 10103):
        r = by_n[n]
        key = r["bab"]["n"]
        if late and late[0] == key:     # عنوان لم يوسم في الملف، فبقي آخرَ نص الحديث الذي قبله
            key, title = (key, "بلا وسم"), late[1]
        else:
            late, title = None, strip_no(r["bab"]["title"])
        m = re.search(r"\n[٠-٩]+ - (باب .*)$", plain(r["text"]))
        if m:
            late, r = (r["bab"]["n"], m.group(1)), {**r, "text": r["text"][:r["text"].rindex("\n")]}
        if not babs or babs[-1] != key:
            babs.append(key)
        out.append(entry("abdurrazzaq", f"t{n}", 9270, "84", r, num(n),
                         "ساقط من نسخة الطبعة المعتمدة (ت الأعظمي)، وهو في ط دار التأصيل",
                         bab=section(n0 + len(babs), tidy_title(tidy(re.sub(r"\([٠-٩*]\)|\*", "", title))))))
    # الجامع لمعمر: تتمة ترقيم الطبعة نفسها
    for r in numbered("5610", 1, 1923, 19418, stray=()):
        out.append(entry("abdurrazzaq", r["n"], 19418, "5610", r, {"printed": [r["n"]]},
                         "الجزآن 10 و11 من الطبعة نفسها، وهما في الشاملة كتاب مستقل",
                         kitab=section(32, "كتاب الجامع لمعمر بن راشد"), bab=section(r["t"], r["title"])))
    return out


BAB_IDDA = 0  # يُحسب من المتن: أول رقم باب بعد أبواب كتاب الطلاق


# ---- المعجم الكبير ----
def tabaranikabir(taken):
    out, babs = [], {}
    rows = []
    for r in numbered("1353", 31, 961, 13654, slash=True, misprint={3809: 13809}, stray=("يكنى أبا محمد",)):
        a, b, c = r["text"].partition("[١٣٩١٧م]")      # حديث أعطاه المحققون رقم سابقه وحرف الميم
        rows.append({**r, "text": a.strip()})
        if b:
            rows.append({**r, "text": c.strip(), "m": "m"})
    for r in rows:
        title = ("مسند عبد الله بن عمر بن الخطاب", 1040) if r["n"] <= 14149 else ("عبد الله بن عمرو بن العاص", 1041)
        out.append(entry("tabaranikabir", f"{r['n']}{r.get('m', '')}", 13654, "1353", r,
                         {"printed": [r["n"]], **({"sub": "م"} if r.get("m") else {})},
                         "من المجلدين 13 و14، وليسا في الطبعة المعتمدة (ت السلفي)", bab=section(title[1], title[0])))
    for r in numbered("1428", 17, 233, 0, vol=21, slash=True, stray=("باب",)):
        k = r["n"]
        used = 1
        while (f"tabaranikabir:{k}" if used == 1 else f"tabaranikabir:{k}.{used}") in taken:
            used += 1
        out.append(entry("tabaranikabir", k if used == 1 else f"{k}.{used}", "1096.2", "1428", r, {"printed": [k], "series": 21},
                         "من المجلد 21، وليس في الطبعة المعتمدة (ت السلفي)",
                         kitab=section(32, "مسند النعمان بن بشير"), bab=section(r["t"] + 1, r["title"])))   # أول القطعة بلا عنوان
    return out


# ---- المعجم الأوسط ----
AWSAT = re.compile(r"^\s*\(([٠-٩]+|\.\.)\)\s*(?:([٠-٩]+)\s*/\s*)?([٠-٩]+)(?:\s*/\s*([٠-٩]+))?\s*-\s*", re.M)


def awsat_rows():
    out = []
    for i, p in enumerate(pages("602")[3:28], 3):
        t = re.sub(r"</?span[^>]*>", "", p["text"])
        t = re.sub(r"^\s*(?:السقط (?:الأول|الثاني|الثالث)|من اسمه عثمان)\b.*$", "", body(t), flags=re.M)
        pos = 0
        for m in list(AWSAT.finditer(t)) + [None]:
            chunk = t[pos:m.start() if m else len(t)]
            if out and chunk.strip():
                out[-1]["raw"] = joined(out[-1]["raw"], chunk) if pos == 0 else out[-1]["raw"] + chunk
                if out[-1]["loc"][-1]["page"] != p["page"]:
                    out[-1]["loc"].append({"juz": 19, "page": p["page"]})
            if m is None:
                break
            a, b, c = (int(x.translate(AR)) if x else None for x in m.group(2, 3, 4))
            number, sub = (max(a, b), min(a, b)) if a else (max(b, c), min(b, c)) if c else (b, None)
            k = out[-1]["k"] + 1 if m.group(1) == ".." else int(m.group(1).translate(AR))   # «(..) ٥/ ٣٧٠٠»
            out.append({"k": k, "number": number, "sub": sub, "entry": i,
                        "loc": [{"juz": 19, "page": p["page"]}], "raw": ""})
            pos = m.end()
    if [r["k"] for r in out] != sorted(r["k"] for r in out) or len(out) != 46:
        sys.exit(f"خطأ: 602: ترتيب الأحاديث {[r['k'] for r in out]}")
    for r in out:
        t = re.sub(r"\(\s*﴿|﴾\s*\)", lambda m: m.group(0).strip("() "), tidy(r.pop("raw")))
        t = re.sub(r"\(([^()]*)\)(?=\s*\[[^\]]{2,25}:\s*[٠-٩])", r"﴿\1﴾", t)
        t = t.replace("(", "«").replace(")", "»")
        r["text"] = re.sub(r"صلى الله\s+عليه وسلم", "ﷺ", t)
    return out


def tabaraniawsat():
    out, count = [], {}
    why = "سقط من الطبعة المعتمدة (ط دار الحرمين)، واستُدرك من المخطوط"
    for r in awsat_rows():
        num = {"printed": [], "in_edition": f"{r['number']}/{r['sub']}"}
        if r["sub"] is None or (r["number"], r["sub"]) == (4905, 13):   # ما في المطبوع
            continue
        count[r["number"]] = k = count.get(r["number"], 0) + 1
        bab = section(2, "مَنِ اسْمُهُ عُثْمَانُ") if (r["number"], r["sub"]) == (3700, 12) else None
        out.append(entry("tabaraniawsat", f"{r['number']}m{k if k > 1 else ''}", r["number"], "602", r, num, why, bab=bab))
    for r in awsat_rows():
        if r["sub"] is not None or r["number"] not in (1116, 1117):
            continue
        text, refs = finish(r["text"])
        e = {"id": f"tabaraniawsat:{r['number']}", "collection": "tabaraniawsat", "mode": "complete"}
        if r["number"] == 1116:                 # ليس في المطبوع منه إلا «حدثنا»
            e.update(was="حدثنا. . . . [سقط من أصل الكتاب]", text=text, source={"shamela": 602, "entry": r["entry"]})
        else:                                   # سقط أوله وحده، فيُوصل بما في المطبوع
            e.update(was="إحداهما تحط خطيئة، والأخرى ترفع درجة", before=text[:text.index("إحداهما تحط")].strip())
        out.append({**e, "edition": EDITIONS["602"], "reason": "كان نصه في الطبعة المعتمدة ناقصًا لسقط في المخطوط الذي "
                    "طُبع عنه، وأُتم من مخطوط الكتاب", **({"verse_refs": refs} if refs else {})})
    return out


# ---- مسند البزار ----
def bazzar(sel):
    want, out, babs = set(sel["items"]), [], []
    rows = numbered("12862", 3, 1619, 0, skipped=(222, 1102), repeated=(104, 337, 1251), stray=("قلت", "وأخرت سهوا"))
    for r in rows:
        if r["n"] not in want or r.get("rep"):
            continue
        name = " - ".join(tidy_title(plain(x)) for x in (r["kitab"], r["title"]) if x)
        if not babs or babs[-1] != (r["kitab"], r["t"]):
            babs.append((r["kitab"], r["t"]))
        out.append(entry("bazzar", f"k{r['n']}", "327.2", "12862", r, {"printed": [], "in_edition": r["n"]},
                         "ليس في مطبوع مسند البزار (البحر الزخار)، وذكره الهيثمي في زوائده بإسناد البزار",
                         kitab=section(93, "أحاديث من كشف الأستار عن زوائد البزار"), bab=section(len(babs), name)))
    if len(out) != len(want):
        sys.exit(f"خطأ: البزار: {len(out)} من {len(want)}")
    return out


def fix(rows, fixes):
    """يطبّق تصحيحات المالك (decisions/source-fixes.json) على نص الحديث المضاف، ويثبتها في corrections."""
    by_id = {e["id"]: e for e in rows}
    for f in fixes:
        e = by_id.get(f["id"])
        if not e or e.get("text", "").count(f["find"]) != f.get("times", 1):
            sys.exit(f"خطأ: تصحيح لا ينطبق: {f['id']}: {f['item']}")
        e["text"] = e["text"].replace(f["find"], f["replace"])
        e.setdefault("corrections", []).append({
            "item": f["item"], "from": f["find"], "to": f["replace"], "source": "decisions/source-fixes.json",
            "witnesses": f["witnesses"], "decision": f["decision"]})
    return rows


def build():
    global BAB_IDDA
    from hadith_ids import assign_ids, merge_added
    sel = json.loads((OUT / "selection.json").read_text(encoding="utf-8"))

    def records(col):
        rows = [json.loads(x) for x in (ROOT / "text" / col / f"{col}.jsonl").read_text(encoding="utf-8").splitlines()]
        return merge_added(assign_ids(rows, col), col, editions=False)
    idda = [r for r in records("abdurrazzaq") if r.get("id") == "abdurrazzaq:12894"][0]["kitab"]["n"]
    BAB_IDDA = 1 + max(r["bab"]["n"] or 0 for r in records("abdurrazzaq") if r["type"] == "hadith" and r["kitab"]["n"] == idda)
    taken = {r["id"] for r in records("tabaranikabir") if "id" in r}
    books = {"abdurrazzaq": abdurrazzaq(sel["abdurrazzaq"]), "tabaranikabir": tabaranikabir(taken),
             "tabaraniawsat": tabaraniawsat(), "bazzar": bazzar(sel["bazzar"])}
    fixes = json.loads((ROOT / "decisions" / "source-fixes.json").read_text(encoding="utf-8"))["fixes"]
    return {c: fix(rows, [f for f in fixes if "id" in f and f["collection"] == c]) for c, rows in books.items()}


def main():
    check = "--check" in sys.argv[1:]
    bad = 0
    for col, rows in build().items():
        ids = [r["id"] for r in rows]
        if len(set(ids)) != len(ids):
            sys.exit(f"خطأ: {col}: معرّف مكرر")
        data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")
        path = OUT / f"{col}.jsonl.gz"
        if check:
            same = path.exists() and gzip.decompress(path.read_bytes()) == data
            bad += not same
            print(col, len(rows), "مطابق" if same else "مختلف")
        else:
            path.write_bytes(gzip.compress(data, 9, mtime=0))
            print(col, len(rows), f"{path.stat().st_size:,} بايت")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
