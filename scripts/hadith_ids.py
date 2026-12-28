"""معرّفات ثابتة لسجلات الأحاديث، مشتركة بين التصدير والفهارس.

المعرّف: "<collection>:<n>" حيث n أول رقم مطبوع للحديث.
- إن تكرر الرقم نفسه في الكتاب: الأول "<col>:<n>"، والتالي "<col>:<n>.2" ثم ".3"…
- إن كان في ملحق المسند: "ahmad:m<رقمه في الملحق>"، فلا يتأثر بترتيب السجلات.
- إن لم يكن للحديث رقم: "<col>:u<seq>".
- المفصول حديثًا عمّا ابتلعه (recovered، من decisions/source-fixes.json): يُعيَّن معرّفه بعد غيره، فإن كان رقمه
  مستعملًا أخذ «.2» وما بعدها، ولا يتغير معرّف سجل سابق.
- ما صُحّح رقمه على المطبوع بعد النشر (keep_id في القيد نفسه): يبقى معرّفه على الرقم القديم، ورقمه الصحيح في
  numbers.printed، ورقم ملف المصدر في numbers.printed_as.
- المضاف من نسخة أخرى (decisions/added-hadiths.json): معرّفه مكتوب في قيده، مثل "ahmad:381m"، ويُدرج
  بعد تعيين المعرّفات، فلا يغيّر معرّف سجل قبله ولا بعده.
- المضاف من طبعة أخرى (decisions/added-editions/<كتاب>.jsonl.gz، يبنيه scripts/added_editions.py): مثله. و«t» قبل الرقم
  رقمه في ط دار التأصيل لمصنف عبد الرزاق، و«k» رقمه في كشف الأستار.
الترتيب ترتيب الملف (seq)، فالمعرّف ثابت ما دام الاستخراج ثابتًا (يحرسه tests/regression.sh).
"""
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

COLLECTIONS = [
    "bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik", "darimi", "ahmad",
    "tabaranikabir", "tabaraniawsat", "tabaranisaghir", "tayalisi", "humaydi", "ibnjarud", "adabmufrad",
    "tahawi", "nasaikubra", "ibnabishaybah", "hakim", "daraqutni", "ibnkhuzaymah", "ibnhibban",
    "abdurrazzaq", "bayhaqi", "abuyala", "bazzar",
]


def assign_ids(records, collection):
    """يضيف الحقل "id" لكل سجل hadith (يعدّل السجلات في مكانها) ويعيدها."""
    seen = Counter()
    for r in sorted(records, key=lambda r: bool(r.get("recovered"))):  # الفرز ثابت: ترتيب الملف، والمفصول حديثًا آخرًا
        if r.get("type") != "hadith":
            continue
        printed = (r.get("numbers") or {}).get("printed") or []
        if not printed:
            extra = (r.get("numbers") or {}).get("mulhaq")
            r["id"] = f"{collection}:m{extra}" if extra else f"{collection}:u{r['seq']}"
            continue
        n = r.get("keep_id") or printed[0]
        seen[n] += 1
        r["id"] = f"{collection}:{n}" if seen[n] == 1 else f"{collection}:{n}.{seen[n]}"
    return records


def edition_entries(collection, root=ROOT):
    """ما أُخذ من طبعات أخرى لأنه ليس في الطبعة المعتمدة."""
    path = Path(root) / "decisions" / "added-editions" / f"{collection}.jsonl.gz"
    if not path.exists():
        return []
    return [json.loads(line) for line in gzip.decompress(path.read_bytes()).decode("utf-8").splitlines()]


def added_entries(collection, root=ROOT):
    data = json.loads((Path(root) / "decisions" / "added-hadiths.json").read_text(encoding="utf-8"))
    return [e for e in data["added"] if e["collection"] == collection]


def merge_added(records, collection, root=ROOT, editions=True):
    """يدرج الأحاديث المضافة بقيد: سجلًّا جديدًا بعد `after`، أو نصًّا لسجل فارغ (`fill`)، أو تمام نص ناقص (`complete`)."""
    entries = added_entries(collection, root) + (edition_entries(collection, root) if editions else [])
    if not entries:
        return records
    pos = {r["id"]: i for i, r in enumerate(records) if "id" in r}
    babs = {(r["kitab"]["n"], r["bab"]["n"]): i for i, r in enumerate(records) if r["type"] == "bab"}
    after = {}
    for e in entries:
        new = {**{k: e[k] for k in ("text", "source") if k in e},
               "added": {k: e[k] for k in ("mode", "edition", "reason", "place", "witnesses", "disputed") if k in e}}
        if e.get("loc"):
            new["loc"] = e["loc"]
        if e.get("narrators"):
            new["narrators"] = e["narrators"]
        if e.get("abdullah_mark"):
            new["abdullah_mark"] = e["abdullah_mark"]
        for k in ("verse_refs", "corrections"):
            if e.get(k):
                new[k] = e[k]
        if e["mode"] == "fill":
            r = records[pos[e["fill"]]]
            if r["text"].strip():
                sys.exit(f"خطأ: {e['id']} له نص، فلا يُملأ")
            r.update(new)
            continue
        if e["mode"] == "complete":
            r = records[pos[e["id"]]]
            if not re.sub("[\u064b-\u0652\u0670]", "", r["text"]).startswith(e["was"]):
                sys.exit(f"خطأ: {e['id']} نصه غير الذي قُرر إتمامه")
            if "before" in e:  # سقط أول الحديث وحده
                new["text"] = f"{e['before']} {r['text']}"
            r.update(new)
            continue
        if e["id"] in pos:
            sys.exit(f"خطأ: المعرّف المضاف {e['id']} موجود")
        # القيد المتأخر قد يلي قيدًا مضافًا قبله (381m ثم 381m2)
        anchor = pos[e["after"]] if e["after"] in pos else after[e["after"]]
        kitab = e.get("kitab") or records[anchor]["kitab"]
        bab = e.get("bab") or records[anchor]["bab"]
        # عنوان بابه في النسخة بعد سابقه ← يُدرج بعد العنوان
        row = babs.get((kitab["n"], bab["n"]), -1) if e.get("bab") else -1
        if "title" not in bab:  # باب من أبواب الطبعة يُذكر برقمه وحده
            bab = records[row]["bab"]
        anchor = max(anchor, row)
        base = records[anchor]
        after[e["id"]] = anchor
        rec = {"seq": None, "type": "hadith", "collection": collection, "numbers": e["numbers"],
               "kitab": dict(kitab), "bab": dict(bab), "id": e["id"], **new}
        rec.setdefault("loc", list(base.get("loc") or []))
        base.setdefault("_after", []).append(rec)
    out = []
    for r in records:
        extra = r.pop("_after", [])
        out.append(r)
        out += extra
    return out


def load(collection, root=ROOT):
    """يقرأ text/<col>/<col>.jsonl ويعيد السجلات كلها (لا الأحاديث وحدها) مع المعرّفات.

    ويدرج الأحاديث المضافة، ويوحّد الرسم الذي قرره المالك (scripts/spelling.py).
    """
    from spelling import apply
    path = Path(root) / "text" / collection / f"{collection}.jsonl"
    with open(path, encoding="utf-8") as f:
        recs = [json.loads(line) for line in f]
    return apply(merge_added(assign_ids(recs, collection), collection, root), collection)


def load_extras(collection, root=ROOT):
    """نصوص الأبواب والمعلقات وأقوال الأئمة التي ليست أحاديث معدودة (decisions/extras.json).

    المعرّف "<collection>:x<seq>"، و`after` معرّف آخر حديث قبلها في الكتاب.
    """
    conf = json.loads((Path(root) / "decisions" / "extras.json").read_text(encoding="utf-8"))
    ruled = conf["ruled"].get(collection)
    if not ruled:
        return []
    numbers = conf["numbers"].get(collection, {})
    out, last = [], None
    for r in load(collection, root):
        if r["type"] == "hadith":
            last = r["id"]
            continue
        text = (r.get("text") or "").strip()
        if ruled == "all":
            if r["type"] not in ("bab", "other", "kitab") or len(re.findall("[\u0621-\u064a][\u0621-\u0652]*", text)) < 3:
                continue
        elif r["seq"] not in ruled:
            continue
        kind = {"bab": "chapter_text", "kitab": "book_text", "other": "unnumbered"}[r["type"]]
        e = {"id": f"{collection}:x{r['seq']}", "collection": collection, "kind": kind,
             "after": last, "kitab": r["kitab"], "bab": r.get("bab") or {"n": None, "title": None},
             "loc": r.get("loc") or [], "source": r["source"], "text": text}
        if str(r["seq"]) in numbers:
            e["counted_as"] = numbers[str(r["seq"])]
        out.append(e)
    return out
