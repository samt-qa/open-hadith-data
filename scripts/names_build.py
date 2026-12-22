"""يبني معجم رواة صحيح البخاري من ناتج المراجعة: vowels/names/bukhari.jsonl

الاستعمال: python -I scripts/names_build.py

المدخل: work/names/{part,out}-*.jsonl (ناتج الضبط بمراجعه)، و work/names/taqrib.jsonl.
المخرج: سطر لكل راوٍ: ضبط كلمات اسمه بمرجعها، وصور اسمه في الأسانيد مشكولةً ما عدا آخر كل كلمة،
وترجمته من تقريب التهذيب مقسَّمة إلى حقول (scripts/names_tarjama.py).
يفشل إن تغيّر حرف، أو كان النقل غير موجود في كتابه.
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from names_tarjama import parse  # noqa: E402

W = ROOT / "work" / "names"
OUT = ROOT / "vowels" / "names" / "bukhari.jsonl"
MARKS = re.compile("[\u064b-\u0652\u0670]")
WORD = re.compile("[\u0621-\u064a]+")
VOWEL = re.compile("فتح|ضم|كسر|مصغر|تصغير|تشديد|مشدد|شد |شدة|مثقل|ثقيل|تثقيل|خفيف|مخفف|خفة|سكون|ساكن|سكن|بوزن|على وزن|فتوح|كسور|ضموم|بلفظ|حرك")
TITLES = {"taqrib": "تقريب التهذيب", "mughni": "المغني في ضبط الأسماء", "ikmal": "الإكمال لابن ماكولا",
          "tawdih": "توضيح المشتبه", "hadysari": "هدى الساري", "mashariq": "مشارق الأنوار",
          "qastallani": "إرشاد الساري", "fath": "فتح الباري"}
squeeze = lambda s: " ".join(MARKS.sub("", s).replace("\u0640", "").split())  # noqa: E731


def rows(name):
    return [json.loads(x) for x in (W / name).open(encoding="utf-8") if x.strip()]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    fixes = json.loads((ROOT / "decisions/names-fixes.json").read_text(encoding="utf-8"))
    common = json.loads((W / "common.json").read_text(encoding="utf-8"))
    parts, outs = {}, {}
    for n in range(1, 9):
        parts.update({r["id"]: r for r in rows(f"part-{n}.jsonl")})
        outs.update({r["id"]: r for r in rows(f"out-{n}.jsonl")})
    missing = sorted(set(parts) - set(outs))
    if missing:
        sys.exit(f"ناقص: {len(missing)} راويًا، أولهم {missing[:5]}")
    taq = {}
    for t in rows("taqrib.jsonl"):
        taq.setdefault(t["no"], []).append(t)
    links = {r["id"]: r for r in rows("links.jsonl")}
    books, stat, res = {}, collections.Counter(), []

    def find(book, quote):
        """مرجع الصفحة التي فيها النقل، من نص الكتاب نفسه لا من قول المراجع."""
        if book not in books:
            books[book] = [x.rstrip("\n").split("\t", 1) for x in (W / f"books/{book}.txt").open(encoding="utf-8")]
            books[book] = [(a, squeeze(b)) for a, b in books[book]]
        q = squeeze(quote)
        return [a for a, b in books[book] if q in b]

    for i in sorted(parts):
        p, o, fx = parts[i], outs[i], fixes.get(str(i), {})
        words = {}
        for w in [w for f in links[i]["forms"] for w in WORD.findall(f)]:
            if w in words:
                continue
            x = {**o["words"].get(w, {"v": common.get(w), "basis": "known"}), **fx.get("words", {}).get(w, {})}
            if x["v"] is None and x["basis"] != "unsure":
                sys.exit(f"{i}: {w} بلا ضبط")
            if x["v"] and MARKS.sub("", x["v"]) != w:
                sys.exit(f"{i}: تغيّرت حروف {w}")
            e = {"vowelled": x["v"], "basis": x["basis"]}
            if x["basis"] == "text":
                s = x["src"]
                refs = find(s["book"], s["quote"])
                if not refs:
                    sys.exit(f"{i}: النقل غير موجود: {s}")
                ref = s["ref"] if s.get("ref") in refs else refs[0]
                if not VOWEL.search(s["quote"]):
                    e["basis"] = "letters"
                e["source"] = {"book": TITLES[s["book"]], "ref": ref.replace("page_", "epub:"), "quote": s["quote"]}
            if x.get("alt"):
                e["alternative"] = x["alt"]
            if x.get("note"):
                e["note"] = x["note"]
            stat[e["basis"]] += 1
            words[w] = e
        no = fx.get("taqrib_no", o["taqrib_no"])
        forms = [{"text": f, "vowelled": WORD.sub(lambda m: words[m.group(0)]["vowelled"] or m.group(0), f)}
                 for f in links[i]["forms"] if f]
        r = {"id": i, "mentions": p["mentions"], "forms": forms, "words": words, "taqrib_no": no, "taqrib_page": None,
             "link_note": fx.get("link_note", o.get("link_note"))}
        if no:
            c = taq[no]
            t = c[0] if len(c) == 1 else max(c, key=lambda t: sum(w in t["text"].split() for w in words))
            r["taqrib_page"] = t["page"]
            r.update(parse(t["text"], t["sym"]))
            stat["بترجمة"] += 1
        if fx.get("same_as"):
            r["same_as"] = fx["same_as"]
        if fx.get("data_issue"):
            r["data_issue"] = fx["data_issue"]
        res.append(r)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in res), encoding="utf-8", newline="\n")
    print(len(res), dict(stat))
    for f in ("grade", "tabaqa", "death_year", "kunya"):
        print(f, sum(r.get(f) is not None for r in res))
    print("sahabi", sum(bool(r.get("sahabi")) for r in res), "conflict", [r["id"] for r in res if r.get("death_conflict")])


if __name__ == "__main__":
    main()
