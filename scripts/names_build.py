"""يبني معجم رواة كتاب من ناتج المراجعة: vowels/names/<الكتاب>.jsonl

الاستعمال: python -I scripts/names_build.py [bukhari|muslim|tirmidhi|nasai|malik|abudawud|ibnmajah|darimi|ahmad]

المدخل: {part,out}-*.jsonl (ناتج الضبط بمراجعه) و taqrib.jsonl في مجلد الكتاب (names_link.workdir).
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
from names_link import key, prior, workdir  # noqa: E402
from names_tarjama import parse  # noqa: E402

W = ROOT / "work" / "names"
NAMES = ROOT / "vowels" / "names"
MARKS = re.compile("[\u064b-\u0652\u0670]")
WORD = re.compile("[\u0621-\u064a]+")
VOWEL = re.compile("فتح|ضم|كسر|مصغر|تصغير|تشديد|مشدد|شد |شدة|مثقل|ثقيل|تثقيل|خفيف|مخفف|خفة|سكون|ساكن|سكن|بوزن|على وزن|فتوح|كسور|ضموم|بلفظ|حرك")
TITLES = {"taqrib": "تقريب التهذيب", "mughni": "المغني في ضبط الأسماء", "ikmal": "الإكمال لابن ماكولا",
          "tawdih": "توضيح المشتبه", "hadysari": "هدى الساري", "mashariq": "مشارق الأنوار",
          "qastallani": "إرشاد الساري", "fath": "فتح الباري", "nawawi": "شرح النووي على مسلم", "taqyid": "تقييد المهمل",
          "ikmalmuslim": "إكمال المعلم", "mufhim": "المفهم"}
squeeze = lambda s: " ".join(MARKS.sub("", s).replace("\u0640", "").split())  # noqa: E731


def rows(name, d=W):
    return [json.loads(x) for x in (d / name).open(encoding="utf-8") if x.strip()]


def main(col="bukhari"):
    d = workdir(col)
    # رواة سبق ضبطهم في معاجم الكتب السابقة: تؤخذ كلماتهم وتراجمهم كما هي، ولا يُضبط إلا ما جدّ من صور أسمائهم
    old = prior(col)
    sys.stdout.reconfigure(encoding="utf-8")
    fixes = json.loads((ROOT / "decisions/names-fixes.json").read_text(encoding="utf-8"))
    common = json.loads((d / "common.json").read_text(encoding="utf-8"))
    parts, outs = {}, {}
    for p in sorted(d.glob("out-*.jsonl")):
        outs.update({r["id"]: r for r in rows(p.name, d)})
        parts.update({r["id"]: r for r in rows(p.name.replace("out", "part"), d)})
    links = {r["id"]: r for r in rows("links.jsonl", d)}
    for i in links:
        if i not in parts and i in old:
            parts[i], outs[i] = links[i], {"words": {}, "taqrib_no": old[i]["taqrib_no"], "link_note": old[i]["link_note"]}
    missing = sorted(set(links if old else parts) - set(outs), key=key)
    if missing:
        sys.exit(f"ناقص: {len(missing)} راويًا، أولهم {missing[:5]}")
    parts = {i: p for i, p in parts.items() if i in links}   # راوٍ لم يبق له موضع بعد تصحيح الربط
    taq = {}
    for t in rows("taqrib.jsonl", d):
        taq.setdefault(t["no"], []).append(t)
    books, stat, res = {}, collections.Counter(), []

    def find(book, quote):
        """مرجع الصفحة التي فيها النقل، من نص الكتاب نفسه لا من قول المراجع."""
        if book not in books:
            books[book] = [x.rstrip("\n").split("\t", 1) for x in (W / f"books/{book}.txt").open(encoding="utf-8")]
            books[book] = [(a, squeeze(b)) for a, b in books[book]]
        q = squeeze(quote)
        return [a for a, b in books[book] if q in b]

    for i in sorted(parts, key=key):
        o, fx = outs[i], fixes.get(f"{col}:{i}") or fixes.get(str(i), {})
        words = {}
        for w in [w for f in links[i]["forms"] for w in WORD.findall(f)]:
            if w in words:
                continue
            was = old[i]["words"] if i in old else {}
            own = fixes.get(f"{col}:{i}", {}).get("words", {})   # قيد بمفتاح الكتاب نفسه يُقدَّم على المعجم السابق
            if w in was and w not in own:
                words[w] = was[w]
                stat["من معجم سابق"] += 1
                continue
            if w[0] == "و" and w not in o["words"] and w not in common:   # «وأيوب»: ضبط «أيوب» بعد واو العطف
                x = words.get(w[1:]) or was.get(w[1:]) or o["words"].get(w[1:]) or {"v": common.get(w[1:]), "basis": "known"}
                v = x.get("vowelled") or x.get("v")
                if v:
                    words[w] = {"vowelled": "وَ" + v, "basis": x["basis"] if x["basis"] == "unsure" else "known"}
                    stat[words[w]["basis"]] += 1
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
        for f in forms:   # كلمة لها ضبطان في صورتين، مثل «مِن» و«مَن»: تُضبط الصورة كلها بقيد
            v = fx.get("forms", {}).get(f["text"])
            if v:
                if MARKS.sub("", v) != f["text"]:
                    sys.exit(f"{i}: تغيّرت حروف الصورة {f['text']}")
                f["vowelled"] = v
        r = {"id": i, "mentions": links[i]["mentions"], "forms": forms, "words": words, "taqrib_no": no, "taqrib_page": None,
             "link_note": fx.get("link_note", o.get("link_note"))}
        if no:
            c = taq[no]
            t = c[0] if len(c) == 1 else max(c, key=lambda t: sum(w in t["text"].split() for w in words))
            r["taqrib_page"] = t["page"]
            r.update(parse(t["text"], t["sym"]))
            stat["بترجمة"] += 1
        gen = fixes.get(str(i), {})              # تصحيح حقل استُخرج من الترجمة، لكل الكتب. ونص الترجمة كما هو
        r.update(gen.get("set", {}))
        if gen.get("review_note"):
            r["review_note"] = gen["review_note"]
        if fx.get("same_as"):
            r["same_as"] = fx["same_as"]
        if fx.get("data_issue"):
            r["data_issue"] = fx["data_issue"]
        for k in ("same_as", "data_issue"):
            if i in old and k in old[i] and k not in fixes.get(f"{col}:{i}", {}):   # قيد الكتاب نفسه يُقدَّم
                r[k] = old[i][k]
        res.append(r)
    (NAMES / f"{col}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in res), encoding="utf-8", newline="\n")
    print(len(res), dict(stat))
    for f in ("grade", "tabaqa", "death_year", "kunya"):
        print(f, sum(r.get(f) is not None for r in res))
    print("sahabi", sum(bool(r.get("sahabi")) for r in res), "conflict", [r["id"] for r in res if r.get("death_conflict")])


if __name__ == "__main__":
    main(*sys.argv[1:])
