"""ينقل حقول قاعدة بيانات خارجية قدّمها المالك (SQLite) إلى external/، منفصلة عن نصوص طبعاتنا.

    python -X utf8 -I scripts/external_import.py --db <مسار القاعدة>     # يبني external/
    python -X utf8 -I scripts/external_import.py --check                 # يفحص external/ بلا قاعدة
    python -X utf8 -I scripts/external_import.py --package               # build/external.zip، حزمة منفصلة عن الإصدار

نص الأحاديث والأبواب عندهم في external/text/ وحده، منفصلًا بتشكيله: لا يدخل نصنا ولا الإصدار. وما يُنقل تُحذف منه علامات البرنامج (HTML، أرقام R وL،
@@، المحارف الخفية) ولا تتغير كلماته. والربط بمعرّفاتنا من external/links/: ناتج محاذاة النصوص، لا مطابقة الأرقام.
وما لم يُربط يبقى بمعرّفه الأصلي وقائمة ids فيه فارغة.
"""
import argparse
import collections
import gzip
import json
import re
import sqlite3
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
EXT = ROOT / "external"
SOURCE = "external-db"   # الحقل الثابت، وتعريفه في external/sources.json
BOOKS = {7: "bukhari", 5: "muslim", 6: "abudawud", 4: "tirmidhi", 1: "nasai", 2: "ibnmajah", 9: "malik", 8: "darimi", 11: "ahmad"}
SCHOLARS = {   # الاسم في القاعدة ← (الرمز، معاصر؟)
    "شعيب الأرنؤوط": ("arnaout", True), "الألباني": ("albani", True), "حسين أسد": ("husayn_asad", True),
    "السيوطي": ("suyuti", False), "النووي": ("nawawi", False), "زين الدين العراقي": ("iraqi", False),
    "ابن حجر": ("ibnhajar", False), "البوصيري": ("busiri", False)}
LIMIT = 50_000_000
HIDDEN = re.compile("[\u200b\u200d-\u200f\u202a-\u202e\ufeff\x80-\x9f]")
FIELDS = {"Konia": "kunya", "Nasab": "nasab", "Laqab": "laqab", "Shohra": "known_as", "Tabaka": "tabaqa", "Country": "places",
          "DOB": "birth", "DOD": "death", "DeathPos": "death_place", "BirthPos": "birth_place", "Notes": "notes",
          "IbnHajarSay": "ibn_hajar", "ShortName": "short_name"}


def clean(s):
    """يحذف علامات البرنامج ولا يغيّر كلمة."""
    s = re.sub(r"</?[A-Za-z][^>]*>", "", s or "")
    s = s.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("@@", "")
    s = re.sub(r"(?<=\w)\u200c(?=\w)", " ", s).replace("\u200c", "")
    s = HIDDEN.sub("", s)
    s = re.sub(r"(?<!\S)/\d{1,2}(?=\s|$)", "", s)          # رموز التنسيق: /45 /46 /66
    s = re.sub(r"(?<!\S)[RL]\d+(?=\s|$)", "", s)
    s = re.sub(r"\+{2,}|\|", "", s)
    return re.sub(r" *\n\s*", "\n", re.sub(r"[ \t]+", " ", s)).strip()


UNIT = re.compile(r"\s*/66 ((?:R\d+ )+)/66")
MARK = re.compile(r"/(80|69|66|40|21|20|[1-79])(?!\d)")
SPANS = {"1": "narrators", "9": "narrators", "3": "matn", "20": "verses", "21": "verses", "40": "gharib"}


def parse(raw):
    """نص الحديث أو الباب بلا علامات البرنامج، ومواضع ما كانت تعلّمه: [بداية، نهاية(، رقم الراوي أو الغريب)].

    العلامة تُفتح وتُغلق بالرقم نفسه. ولا تتغير كلمة ولا حركة. وحكم الحديث المكتوب بعده في rulings*/، لا هنا.
    """
    s = re.sub(r"<div class='albany'>.*?</div>", "", raw or "", flags=re.S)
    s = HIDDEN.sub("", re.sub(r"</?[A-Za-z][^>]*>", "", s)).replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("\u200c", "")
    out = {}
    m = re.match(r"\s*/80 (.*?) ?/80", s, re.S)
    if m:
        out["label"], s = " ".join(m[1].split()), s[m.end():]
    s = re.sub(r"# \d+ : \d+ # ?", "", s)            # الجزء والصفحة، وهما في hadiths/
    text, start, spans, pos = "", {}, collections.defaultdict(list), 0

    def add(t):
        nonlocal text
        t = re.sub(r" *\n\s*", "\n", re.sub(r"[ \t]+", " ", t))
        if not text or text[-1] in " \n":
            t = t.lstrip()
        text += t

    while pos < len(s):
        m = MARK.search(s, pos)
        if not m:
            add(s[pos:])
            break
        note = UNIT.match(s, m.start())
        code, head = m[1], s[pos:m.start()]
        if code == "66" and note:
            add(head)
            text = text.rstrip(" ")
            spans["notes"] += [[len(text), int(n)] for n in re.findall(r"\d+", note[1])]
            pos = note.end()
        elif code in start:                       # إغلاق
            add(head)
            text = text.rstrip(" ")
            a, ref = start.pop(code)
            if code in SPANS and len(text) > a:
                spans[SPANS[code]].append([a, len(text), *ref])
            pos = m.end()
        elif code in SPANS or code == "69":       # فتح
            add(head)
            if text and text[-1] not in " \n(\"«[" and s[m.end():m.end() + 1] == " ":
                text += " "
            ref = re.compile(r" ?((?:[LR]\d+ ?)*)").match(s, m.end())
            start[code] = (len(text), [int(n) for n in re.findall(r"R(\d+)", ref[1])])
            pos = ref.end()
        else:                                     # /4 /5 /6 /7: نوع الحديث، وهو في الحقل raised
            add(head)
            pos = m.end()
    end = len(text.rstrip())
    for code, (a, ref) in start.items():
        if code in SPANS and end > a:
            spans[SPANS[code]].append([a, end, *ref])
    out["text"] = text.rstrip()
    out.update({k: sorted(v) for k, v in sorted(spans.items())})
    return out


def write(path, rows):
    """jsonl.gz ثابتة البصمة. وما جاوز 50 م.ب يُقسم أجزاءً."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n").encode() for r in rows]
    for old in path.parent.glob(path.name.replace(".jsonl.gz", "") + "*.jsonl.gz"):
        if re.fullmatch(re.escape(path.name[:-9]) + r"(-\d+)?\.jsonl\.gz", old.name):
            old.unlink()
    parts = 1
    while True:
        size = -(-len(data) // parts) or 1
        blobs = [gzip.compress(b"".join(data[i:i + size]), 9, mtime=0) for i in range(0, max(len(data), 1), size)]
        if max(map(len, blobs)) < LIMIT:
            break
        parts += 1
    for k, b in enumerate(blobs, 1):
        (path if parts == 1 else path.with_name(path.name.replace(".jsonl.gz", f"-{k}.jsonl.gz"))).write_bytes(b)
    return len(data)


def read(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def words(s):
    return re.findall("[\u0621-\u064a]+", re.sub("[\u064b-\u0655\u0670\u0640]", "", s or ""))


def build(db):
    from gradings import grade
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    ids = {r["ext"]: r["ids"] for r in read(EXT / "links/hadiths.jsonl.gz")}
    people = {r["ext"]: r["id"] for r in read(EXT / "links/narrators.jsonl.gz")}
    cover = {r["ext"]: r["coverage"] for r in read(EXT / "links/sharh.jsonl.gz")}
    stat = collections.OrderedDict()

    def count(name, total, linked=None):
        stat[name] = {"records": total, **({} if linked is None else {"linked": linked, "unlinked": total - linked})}

    # الأحاديث والأبواب: حقولها الصغيرة، وسلسلة رواتها بمعرّفاتهم
    by_auto, by_org, rows, notes, gharib = {}, {}, collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
    sharh, shown, texts = collections.defaultdict(list), {}, collections.defaultdict(list)
    q = con.execute("select AutoID,HadethID,BookID,ParentID,Text,HadethNumbers,SharhText,Type,FolderNum,PageNum,HadethType,"
                    "OrgID,TabweebPath,RawyAlaa from Hadeths order by BookID,HadethID")
    for auto, hid, book, parent, text, nums, sh, typ, vol, page, kind, org, path, comp in q:
        b = BOOKS[book]
        x = f"{b}/{hid}"
        by_auto[auto] = x
        if typ == 2:
            by_org[book, org] = x
        text = text or ""
        r = {"ext": x, "type": "hadith" if typ == 2 else "chapter", "ids": ids.get(x, []), "parent": f"{b}/{parent}" if parent else None,
             "numbers": [n.strip() for n in (nums or "").split("@") if n.strip()], "volume": vol, "page": page}
        if typ == 2:
            r.update(raised=clean(kind) or None, chapters=clean(path) or None, companion=clean(comp) or None,
                     narrators=[int(n) for n in re.findall(r"/[19] L\d+ R(\d+)", text)])
        rows[b].append(r)
        texts[b].append({"ext": x, "type": r["type"], "ids": r["ids"], **parse(text)})
        for n, w in re.findall(r"/40 R(\d+) (.*?) ?/40", text, re.S):
            gharib[int(n)].append((x, clean(w)))
        for n in re.findall(r"/66 ((?:R\d+ )+)/66", text):
            for k in re.findall(r"\d+", n):
                notes[int(k)].append(x)
        m = re.search(r"<div class='albany'>\s*حكم الحديث:(.*?)</div>", text, re.S)
        if m and clean(m[1]):
            shown[x] = clean(m[1])
        if clean(sh):
            c = cover.get(x)
            sharh[b].append({"ext": x, "ids": r["ids"], "attribution": "verified" if (c or 0) >= .8 else "partial" if (c or 0) >= .5
                             else "unverified", "coverage": c, "text": clean(sh)})
    allr = [r for v in rows.values() for r in v]
    for b, v in rows.items():
        write(EXT / f"hadiths/{b}.jsonl.gz", v)
    had = [r for r in allr if r["type"] == "hadith"]
    count("hadiths", len(had), sum(bool(r["ids"]) for r in had))
    count("chapters", len(allr) - len(had), sum(bool(r["ids"]) for r in allr if r["type"] != "hadith"))
    for f in ("raised", "chapters", "companion"):
        v = [r for r in had if r[f]]
        count(f"hadiths.{f}", len(v), sum(bool(r["ids"]) for r in v))
    count("hadiths.volume_page", sum(r["volume"] is not None for r in allr))
    for b, v in texts.items():
        write(EXT / f"text/{b}.jsonl.gz", v)
        count(f"text/{b}", len(v), sum(bool(r["ids"]) for r in v))
    for b, v in sharh.items():
        write(EXT / f"sharh/{b}.jsonl.gz", v)
        count(f"sharh/{b}", len(v), sum(bool(r["ids"]) for r in v))
        stat[f"sharh/{b}"]["attribution"] = dict(collections.Counter(r["attribution"] for r in v))

    # التخريج: معرّفنا إن رُبط الحديث، وإلا رقم القاعدة
    ref = lambda x: ids[x][0] if ids.get(x) else "ext:" + x  # noqa: E731
    refs, total, linked, lost = collections.defaultdict(lambda: {1: [], 2: [], 3: []}), 0, 0, 0
    for auto, tb, to, tt in con.execute("select HadethAutoId,TakhregBookID,TakhregOrgID,TakhregType from Takhrig order by AutoID"):
        total += 1
        x = by_org.get((tb, to))
        if x is None or auto not in by_auto:
            lost += 1
            continue
        v = ref(x)
        linked += not v.startswith("ext:")
        refs[by_auto[auto]][tt].append(v)
    out = collections.defaultdict(list)
    for r in had:
        t = refs.get(r["ext"])
        if t:
            out[r["ext"].split("/")[0]].append({"ext": r["ext"], "ids": r["ids"], **{f"type{k}": v for k, v in t.items() if v}})
    for b, v in out.items():
        write(EXT / f"takhrij/{b}.jsonl.gz", v)
    count("takhrij", total, linked)
    stat["takhrij"].update(hadiths=sum(map(len, out.values())), target_not_found=lost)

    # الأحكام: ما ليس عندنا في gradings/ أو يخالفه
    ours = collections.defaultdict(list)
    for p in (ROOT / "gradings").glob("*.jsonl"):
        for line in p.read_text(encoding="utf-8").split("\n"):
            if line:
                g = json.loads(line)
                ours[g["id"], g["by"]].append(g["text"])
    rul, cmp, seen = collections.defaultdict(list), collections.Counter(), set()

    def verdict(s):
        s = re.sub("[\u064b-\u0652\u0670]", "", s)
        m = re.match(r"\s*(?:هذا )?(?:إسناده|سنده|إسناد|حديث)?\s*(.*)", s, re.S)
        return grade(m[1])

    def scope(s):   # «إسناده صحيح» حكم على السند، و«صحيح» حكم على الحديث: لا يُقابَل هذا بذاك
        return bool(re.match(r"\s*(?:هذا )?(?:إسناد|سند)", re.sub("[\u064b-\u0652\u0670]", "", s)))

    for auto, hokom, who, src in con.execute("select HadethAutoId,Hokom,Scientist,Source from Ahkam order by HokomId"):
        x, (code, modern), text = by_auto.get(auto), SCHOLARS[who.strip()], clean(hokom)
        if x is None or not text:
            cmp[code, "empty"] += 1
            continue
        seen.add((x, " ".join(words(text))))
        mine = [t for i in ids.get(x, []) for t in ours.get((i, code), [])]
        if not mine:
            st = "new"
        elif any(words(t) == words(text) or words(text)[:len(words(t))] == words(t) or words(t)[:len(words(text))] == words(text) for t in mine):
            st = "same"
        else:
            pair = [(verdict(t), verdict(text)) for t in mine if scope(t) == scope(text)]
            if any(a and a == b for a, b in pair):
                st = "same_grade"
            elif pair and all(a and b for a, b in pair):
                st = "conflict"
            else:
                st = "other_wording"
        cmp[code, st] += 1
        if any(words(t) == words(text) for t in mine):
            continue
        st = "same_grade" if st == "same" else st       # بداية العبارة واحدة، وإحداهما أطول
        r = {"ext": x, "ids": ids.get(x, []), "by": code, "text": text}
        if clean(src):
            r["ref"] = clean(src)
        if st != "new":
            r["status"], r["ours"] = st, mine
        rul["rulings-modern" if modern else "rulings", x.split("/")[0]].append(r)
    extra = 0
    for x, t in shown.items():     # الحكم المكتوب مع النص، إن لم يكن في جدول الأحكام منسوبًا لصاحبه
        if (x, " ".join(words(t))) not in seen:
            rul["rulings-unattributed", x.split("/")[0]].append({"ext": x, "ids": ids.get(x, []), "by": None, "text": t})
            extra += 1
    for (d, b), v in rul.items():
        write(EXT / f"{d}/{b}.jsonl.gz", v)
    count("rulings", sum(cmp.values()))
    stat["rulings"]["compared"] = {c: {s: n for (k, s), n in sorted(cmp.items()) if k == c} for c in dict.fromkeys(k for k, _ in sorted(cmp))}
    count("rulings-unattributed", extra)

    # الرواة وما قيل فيهم
    v = []
    for rid, name, src, aqwal, *rest in con.execute(f"select ID,Name,Source,Aqwal,{','.join(FIELDS)} from Rwah order by ID"):
        r = {"ext": rid, "id": people.get(rid), "name": clean(name)}
        r.update({k: clean(x) for k, x in zip(FIELDS.values(), rest) if clean(x)})
        r.update({k: clean(x) for k, x in (("source_text", src), ("sayings_text", aqwal)) if clean(x)})
        v.append(r)
    write(EXT / "narrators.jsonl.gz", v)
    count("narrators", len(v), sum(r["id"] is not None for r in v))
    for col, k in FIELDS.items():
        count(f"narrators.{k}", sum(k in r for r in v))
    v = [{"narrator": n, "id": people.get(n), "by": clean(name), "by_known_as": clean(known) or None, "text": clean(say)}
         for n, name, known, say in con.execute("select RawyId,Name,Shohra,Say from RwahAqwal order by AqwalId")]
    write(EXT / "narrator-sayings.jsonl.gz", v)
    count("narrator-sayings", len(v), sum(r["id"] is not None for r in v))
    g = collections.OrderedDict()
    for n, s in con.execute("select RawyId,Source from RwahSources order by SourceId"):
        g.setdefault(n, []).append(clean(s))
    write(EXT / "narrator-sources.jsonl.gz", [{"narrator": n, "id": people.get(n), "sources": s} for n, s in g.items()])
    count("narrator-sources", sum(map(len, g.values())), sum(len(s) for n, s in g.items() if people.get(n) is not None))

    # الموضوعات
    par = collections.defaultdict(list)
    for n, p, k in con.execute("select NodeID,ParentID,sort from SubjectsTreeLinks order by ParentID,sort,NodeID"):
        par[n].append([p, k])
    v = [{"node": n, "text": clean(t), "parents": par.get(n, []), "include": str(inc) == "True"}
         for n, t, inc in con.execute("select NodeID,NodeText,Include from SubjectsTree order by NodeID")]
    write(EXT / "subjects.jsonl.gz", v)
    count("subjects", len(v))
    count("subject-links", sum(map(len, par.values())))
    known, g, n, k = {r["ext"] for r in allr}, collections.OrderedDict(), 0, 0
    for h, b, node in con.execute("select HadethID,BookID,NodeID from HadethsSubjects order by NodeID,BookID,HadethID"):
        x, n = f"{BOOKS[b]}/{h}", n + 1
        k += bool(ids.get(x))
        g.setdefault(node, []).append(ref(x) if x in known else "ext:" + x)
    write(EXT / "subject-hadiths.jsonl.gz", [{"node": a, "refs": r} for a, r in g.items()])
    count("subject-hadiths", n, k)

    # الغريب والحواشي
    v = []
    for n, mean in con.execute("select ID,Mean from ghareeb_words order by ID"):
        at = gharib.get(n, [])
        v.append({"ext": n, "meaning": clean(mean), "at": [{"ext": x, "ids": ids.get(x, []), "word": w} for x, w in at]})
    write(EXT / "gharib.jsonl.gz", v)
    count("gharib", len(v), sum(any(a["ids"] for a in r["at"]) for r in v))
    stat["gharib"].update(places=sum(len(r["at"]) for r in v), places_without_meaning=sum(len(a) for n, a in gharib.items()) - sum(len(r["at"]) for r in v))
    v = [{"ext": n, "text": clean(t), "at": [{"ext": x, "ids": ids.get(x, [])} for x in notes.get(n, [])]}
         for n, t in con.execute("select NoteID,NoteText from Notes order by NoteID")]
    write(EXT / "notes.jsonl.gz", v)
    count("notes", len(v), sum(any(a["ids"] for a in r["at"]) for r in v))
    return stat


def files():
    return sorted(p for p in EXT.rglob("*") if p.is_file())


def check():
    """قائمة ما يخالف: عدد لا يوافق stats.json، أو معرّف غير موجود، أو علامة باقية، أو ملف جاوز الحد."""
    from hadith_ids import load, load_extras
    stats = json.loads((EXT / "stats.json").read_text(encoding="utf-8"))
    bad, have, n = [], set(), collections.Counter()
    for b in BOOKS.values():
        have |= {r["id"] for r in load(b) if r["type"] == "hadith"} | {r["id"] for r in load_extras(b)}
    mark = re.compile(r"@@|\r|</?(?:div|span|p|br|a)\b|(?<!\S)/\d{1,2}(?=\s|$)|[\u200b-\u200f\ufeff\ufffd]")
    for p in files():
        if p.stat().st_size >= LIMIT:
            bad.append(f"{p.name}: جاوز 50 م.ب")
        if p.suffix != ".gz" or p.parent.name == "links":
            continue
        rel = p.relative_to(EXT).as_posix().replace(".jsonl.gz", "")
        for r in read(p):
            n[re.sub(r"-\d+$", "", rel)] += 1
            got = list(r.get("ids") or []) + [i for a in r.get("at", []) for i in a["ids"]]
            got += [i for k in ("refs", "type1", "type2", "type3") for i in r.get(k, []) if not i.startswith("ext:")]
            bad += [f"{rel}: معرّف غير موجود {i}" for i in got if i not in have]
            if rel.startswith("text/"):
                size = len(r["text"])
                bad += [f"{rel} {r['ext']}: موضع خارج النص في {k}" for k in ("narrators", "matn", "verses", "gharib")
                        for a in r.get(k, []) if not 0 <= a[0] < a[1] <= size]
                bad += [f"{rel} {r['ext']}: موضع خارج النص في notes" for a in r.get("notes", []) if not 0 <= a[0] <= size]
            for k, s in r.items():
                if isinstance(s, str) and mark.search(s):
                    bad.append(f"{rel} {r.get('ext') or r.get('node')}: علامة باقية في {k}")
    for name, s in stats["fields"].items():
        if "." in name or name.startswith(("takhrij", "rulings", "subject-", "narrator-sources", "hadiths", "chapters")):
            continue
        if n[name] != s["records"]:
            bad.append(f"{name}: {n[name]} لا {s['records']}")
    if sum(v for k, v in n.items() if k.startswith("hadiths/")) != stats["fields"]["hadiths"]["records"] + stats["fields"]["chapters"]["records"]:
        bad.append("hadiths: العدد لا يوافق")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--package", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.db:
        stat = build(a.db)
        (EXT / "stats.json").write_text(json.dumps({"source": SOURCE, "fields": stat}, ensure_ascii=False, indent=1) + "\n",
                                        encoding="utf-8", newline="\n")
        for k, v in stat.items():
            print(k, v)
    if a.package:
        out = ROOT / "build/external.zip"
        with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
            for p in files():
                z.write(p, p.relative_to(ROOT).as_posix())
        print(out, out.stat().st_size)
    if a.check or a.db:
        bad = check()
        print("\n".join(bad[:40]))
        print("المخالفات:", len(bad))
        sys.exit(bool(bad))


if __name__ == "__main__":
    main()
