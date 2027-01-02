"""صحابي الحديث في الكتب التسعة: links/companions.jsonl

    python -X utf8 -I scripts/companions.py            # يبني الملف
    python -X utf8 -I scripts/companions.py --check    # يفحصه على النص

القاعدة: آخر من في السند ممن ثبتت صحبته، من روابط رواتنا (وسم المصدر أو vowels/names/links/). والصحبة من
«تقريب التهذيب» في معاجمنا (sahabi)، أو من الطبقة الأولى في قاعدة المالك إن لم يكن في صحبته خلاف في التقريب.
ولا يُكتب الصحابي إلا إن وافق آخرَ راوٍ في سلسلة قاعدة المالك للحديث نفسه. وما خالف أو لم يُقابَل يُترك بلا حقل.
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from export_release import LINK_BOOKS, NAME_BOOKS, fix_narrators  # noqa: E402
from hadith_ids import load  # noqa: E402
from private_data import PRIVATE, read  # noqa: E402

OUT = ROOT / "links/companions.jsonl"
DOUBT = re.compile("مختلف في صحبت|له رؤية|لها رؤية|معدود في|مذكور في الصحابة|ذكر في الصحابة|لا تصح له صحبة|لا صحبة|تابعي|مخضرم")


def names():
    n = {}
    for b in NAME_BOOKS:
        for line in (ROOT / f"vowels/names/{b}.jsonl").open(encoding="utf-8"):
            r = json.loads(line)
            if r["id"] not in n or r.get("sahabi"):
                n[r["id"]] = r
    return n


def chain(r, links):
    ns = links.get(r["id"]) if links else r.get("narrators") and fix_narrators(r)
    return [(n["id"], n["name"]) for n in ns or [] if n["id"] not in (None, 0, 1)]


def build():
    people = names()
    first = {r["id"] for r in read(PRIVATE / "narrators.jsonl.gz") if r["id"] is not None and r.get("tabaqa") == "1"}
    ok = {i for i, r in people.items() if r.get("sahabi") or i in first and not DOUBT.search(r.get("taqrib_text") or "")}
    ours = {r["ext"]: r["id"] for r in read(PRIVATE / "links/narrators.jsonl.gz")}
    one = lambda i: (people.get(i) or {}).get("same_as") or i  # noqa: E731
    out = []
    for b in NAME_BOOKS:
        links = {r["id"]: r["narrators"] for r in map(json.loads, (ROOT / f"vowels/names/links/{b}.jsonl").open(encoding="utf-8"))} \
            if b in LINK_BOOKS else None
        last = {}
        for r in read(PRIVATE / f"hadiths/{b}.jsonl.gz"):
            if r["type"] == "hadith" and len(r["ids"]) == 1 and r["narrators"]:
                last.setdefault(r["ids"][0], set()).add(one(ours.get(r["narrators"][-1])))
        c = collections.Counter()
        for r in load(b):
            if r["type"] != "hadith":
                continue
            c["الكل"] += 1
            s = [x for x in chain(r, links) if x[0] in ok]
            if not s:
                c["لا صحابي معيّن في السند"] += 1
            elif r["id"] not in last:
                c["بلا مقابل"] += 1
            elif one(s[-1][0]) not in last[r["id"]]:
                c["خالف"] += 1
            else:
                c["كُتب"] += 1
                out.append({"id": r["id"], "narrator": s[-1][0], "name": re.sub("[\u064b-\u0652\u0670]", "", " ".join(s[-1][1].split()))})
        print(b, dict(c))
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8", newline="\n")
    print("المجموع", len(out))


def check():
    """المعرّف في الكتاب، والاسم في النص."""
    rows, bad = [json.loads(x) for x in OUT.open(encoding="utf-8")], []
    text = {r["id"]: " ".join(re.sub("[\u064b-\u0652\u0670]", "", r["text"]).split()) for b in NAME_BOOKS for r in load(b) if r["type"] == "hadith"}
    for r in rows:
        if r["name"] not in text.get(r["id"], ""):
            bad.append(f"{r['id']}: «{r['name']}» ليس في النص")
    return bad + (["معرّف مكرر"] if len({r["id"] for r in rows}) != len(rows) else [])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--check" not in sys.argv:
        build()
    b = check()
    print("\n".join(b[:20]), "\nالمخالفات:", len(b))
    sys.exit(bool(b))
