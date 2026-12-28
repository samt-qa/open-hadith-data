"""يستخرج أحكام الألباني على صحيح ابن حبان من كتابه «التعليقات الحسان» (تراث 641) في decisions/gradings-albani/hibban.jsonl.gz.

الاستعمال: python -X utf8 -I scripts/gradings_albani.py [--report ملف]

في الكتاب بعد كل حديث عنوان «[تعليق الشيخ الألباني]» وتحته سطر الحكم: «صحيح - «الصحيحة» (1734): ق.».
يُؤخذ لفظ الحكم كما هو في `text`، وما بعده من عزوه في `ref` بعد رقم الحديث في كتابه. ولا تُؤخذ الحواشي ولا كلام ابن حبان.
ويُربط الحديث بنصه كاملًا، إسنادًا ومتنًا. والرقم الثاني في كتابه (بين هلالين) رقم طبعة الرسالة التي منها نصنا، فيُرجَّح به بين المتشابهين.
وما لم يُطمأن إلى ربطه يُترك، ويُكتب في التقرير.
"""
import argparse
import gzip
import html
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from gradings import G, MARKS, classify, grade, put  # noqa: E402
from hadith_ids import load  # noqa: E402

SRC = ROOT / "base" / "shamela" / "641" / "641.json"
OUT = ROOT / "decisions" / "gradings-albani" / "hibban.jsonl.gz"
MARK = "[تعليق الشيخ الألباني]"
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
FOLD = str.maketrans("أإآٱىةئؤ", "اااايهيو")
HEAD = re.compile(r"^\s*(?:(\d+) ?- ?|\[(\d+ ?/ ?[م*])\] ?-? ?)(?=\S)", re.M)
CODE = r"(?:ق|خ|م|خت)(?!\w)"
# ما يفصل لفظ الحكم عن عزوه
# قيد في الحكم بعد الفاصلة، فهو منه: «صحيح - دون قوله: …»
MORE = r"(?!دون|إلا|لكن|بزيادة|بلفظ|المرفوع|والمرفوع|والصحيح:|مقطوعا|موقوفا|عن أبي هريرة، والأصح|على ان المراد)"
CUT = re.compile(rf"\s*(?:_\s*(?=«)| - {MORE}|- (?=«|انظر|مضى|{CODE})|: ?-|: ?(?={CODE})|: (?=انظر|مضى|وهو مكرر)|، (?=وهو مكرر|وانظر|وسيأتي|ويأتي)|؛ (?=وهو مكرر)| (?=انظر))")
PLAIN = re.compile(rf"(?:{G})(?: لغيره| متواتر| الإسناد| الاسناد)?(?: بما (?:قبله|بعده)(?: وما بعده)?)?")
MIXED = re.compile(r"حسن أو صحيح|^صحيح عن .* وشاذ عن|^صحيح بذكر: .*والعكس شاذ")   # حكمان لا يُختار أحدهما
TYPO = {"ضغيف": "ضعيف"}   # خطأ طباعة في النسخة: يُنقل كما هو ويُصنَّف على الصواب


def clean(s):
    return MARKS.sub("", html.unescape(re.sub(r"<[^>]+>", "", s))).translate(DIGITS)


def words(s):
    return re.sub(r"[^ء-ي]+", " ", re.sub(r"[ﷺ﵇-﵏]", " ", s).translate(FOLD)).split()


def grams(w, n=3):
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def split_ruling(line):
    """(لفظ الحكم، والعزو) من سطر الحكم."""
    line = " ".join(re.sub(r"⦗\d+⦘|\(\d\)(?=\s*(?:[.:-]|$))", " ", line).split()).replace("- ﷺ -", "ﷺ").lstrip(") ")
    depth, at = 0, None
    m = re.match(rf"({G})(?: لغيره| الإسناد)?: (?=«[^»]+» ?(?:تحت )?(?:\(|/))", line)   # «صحيح: «الأحكام» (ص 116)»
    if m:
        return line[:m.end()].rstrip(": "), line[m.end():].strip(" .")
    for i, c in enumerate(line):
        depth += (c in "«(") - (c in "»)")
        if depth <= 0:
            m = CUT.match(line, i)
            if m:
                at = m
                break
    said, ref = (line[:at.start()], line[at.end():]) if at else (line, "")
    return said.strip(" .:"), ref.strip(" .-")


def entries():
    """(رقمه، ورقم الرسالة، ونص الحديث، ولفظ الحكم، والعزو، وهل هو على قطعة منه) لكل حكم في الكتاب."""
    held, number = "", None   # حديث انقطع بين صفحتين
    for p in json.loads(SRC.read_text(encoding="utf-8"))["pages"]:
        t = clean(p["text"])
        if MARK not in t:
            held = (held + "\n" + t) if held and not HEAD.match(t) else t if HEAD.match(t) else ""
            continue
        parts = t.split(MARK)
        for k in range(len(parts) - 1):
            body = parts[k] if k == 0 else "\n".join(parts[k].split("\n\n")[1:])
            if k == 0 and not HEAD.match(body):
                body = held + "\n" + body
            heads = list(HEAD.finditer(body))
            after = parts[k + 1].split("\n_____")[0].strip()
            line = re.sub(r"^⦗\d+⦘\s*", "", after)
            line = line.split("\n")   # ما بعد السطر الأول كلام ابن حبان أو عنوان الباب
            more = line[1] if len(line) > 1 and re.match(r"\(\d+/", line[1]) else ""   # تمام رقم المرجع في سطر تال
            line = " ".join((line[0] + " " + more).split())
            n = heads[-1] if heads else None
            text = body[n.end():] if n else body
            name = (n.group(1) or n.group(2).replace(" ", "")) if n else None
            part = not n   # قطعة ثانية من الحديث نفسه لها حكمها
            number = name = name or number
            m = re.search(r"\n\s*= ?(?:\((\d+)\))?", text)
            yield name, m and m.group(1), text[:m.start()] if m else text, *split_ruling(line), part
        held = ""


def link(entry, by_number, sets, index):
    """معرّف حديثنا، ومقدار الموافقة، أو (None، سبب)."""
    n, other, text = entry[:3]
    g = grams(words(text))
    if not g:
        return None, 0

    def like(i):
        return len(g & sets[i]) / max(1, min(len(g), len(sets[i])))

    near = Counter(i for x in g for i in index.get(x, ()))
    near = sorted(near.items(), key=lambda x: (-x[1], x[0]))[:8]   # التساوي يُحسم بالمعرّف، فلا يختلف البناء من مرة إلى مرة
    got = sorted(((like(i), i in by_number.get(other or n, ()), i) for i in {i for i, _ in near} | set(by_number.get(other or n, ()))), reverse=True)
    if not got or got[0][0] < .6:
        return None, got[0][0] if got else 0
    top = [x for x in got if x[0] >= got[0][0] - .08]
    pick = [x for x in top if x[1]] or (top if len(top) == 1 and got[0][0] >= .8 else [])
    if not pick or not pick[0][1] and pick[0][0] < .9:   # رقم غير رقمه: لا يُقبل إلا النص نفسه
        return None, got[0][0]
    return pick[0][2], pick[0][0], pick[0][1]


def ruling(said):
    had, isn, gen, flaws, q = classify(re.sub(r"\S+", lambda m: TYPO.get(m.group(), m.group()), said))
    had, gen = had or gen, None
    if MIXED.search(said):
        had = isn = None
    m = re.search(rf"({G}) المتن(?!\w)", said)
    if m:
        had = grade(m.group(1))
    return had, isn, gen, flaws, bool(q or not PLAIN.fullmatch(said))


def build():
    recs = [r for r in load("ibnhibban") if r.get("id")]
    sets, index, by_number = {}, defaultdict(set), defaultdict(list)
    for r in recs:
        sets[r["id"]] = grams(words(clean(r["text"])))
        for x in sets[r["id"]]:
            index[x].add(r["id"])
        by_number[r["id"].split(":")[1].split(".")[0]].append(r["id"])
    index = {k: v for k, v in index.items() if len(v) < 400}
    out, left, seen = [], [], defaultdict(list)
    for e in entries():
        i, score, *same = link(e, by_number, sets, index)
        said, ref, part = e[3:]
        if not i or not said or not re.search(G, re.sub("ضغيف", "ضعيف", said)):
            left.append((e[0], e[1], round(score, 2), said, " ".join(e[2].split())[:150]))
            continue
        row = put({"id": i, "by": "albani", "text": said}, *ruling(said))
        row["ref"] = f"التعليقات الحسان ({e[0]})" + (f": {ref}" if ref else "")
        row["source"] = "taliqat-hisan"
        if part:
            row["part"] = True
        seen[i].append((row, same[0], score))
        out.append((row, score, e))
    for L in seen.values():   # القطعة التي هي عندنا حديث مستقل ليست قطعة
        for r, _, _ in L:
            if r.get("part") and not any(x is not r and "part" not in x and x["ref"].split(":")[0] == r["ref"].split(":")[0] for x, _, _ in L):
                del r["part"]
    order = {r["id"]: k for k, r in enumerate(recs)}
    rows = []
    for i in sorted(seen, key=order.get):
        exact = any(s for _, s, _ in seen[i])
        for r, s, score in seen[i]:   # حديث كرره كتابه بحكم واحد: صف واحد بالمرجعين
            if exact and not s and score < .97:   # شبيه بحديثنا، وحديثنا له حكمه برقمه
                left.append((r["ref"], None, round(score, 2), r["text"], i))
                continue
            twin = next((x for x in rows[-4:] if x["id"] == i and x["text"] == r["text"]), None)
            if twin:
                twin["ref"] += " | " + r["ref"]
            else:
                rows.append(r)
    return rows, out, left, recs


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser()
    a.add_argument("--report")
    a = a.parse_args()
    rows, out, left, recs = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows)
    OUT.write_bytes(gzip.compress(data.encode("utf-8"), 9, mtime=0))
    ids = {r["id"] for r in rows}
    print(f"أحكام الكتاب {len(out) + len(left)}، صفوف {len(rows)} على {len(ids)} من {len(recs)} حديثًا، تُرك {len(left)}")
    if a.report:
        Path(a.report).write_text(json.dumps({"left": left, "bare": [r["id"] for r in recs if r["id"] not in ids],
                                              "links": [(r["id"], s, e[0], e[1], r["text"], r["ref"]) for r, s, e in out]}, ensure_ascii=False, indent=0), encoding="utf-8")


if __name__ == "__main__":
    main()
