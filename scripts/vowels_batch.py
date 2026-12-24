"""يقسم كتابًا إلى دفعات للتشكيل، ويفحص كل دفعة، ثم يجمعها في vowels/<key>.jsonl.

الاستعمال:
    python -I scripts/vowels_batch.py prepare bukhari          # work/vowels/bukhari/in/NNN.txt و names/NNN.txt
    python -I scripts/vowels_batch.py check bukhari 001 002    # يفحص out/NNN.txt على in/NNN.txt
    python -I scripts/vowels_batch.py status bukhari
    python -I scripts/vowels_batch.py collect bukhari          # يكتب vowels/bukhari.jsonl
    python -I scripts/vowels_batch.py review bukhari           # يطبّق قرارات review/out-*.txt (مرة واحدة بعد collect).
                                                               # وتُذكر بعده ملفات القرارات التي فُتحت كتبها
    python -I scripts/vowels_batch.py sharh bukhari            # يطبّق قرارات المراجعة بالشروح sharh/out-*.txt (مرة واحدة)

النص من الإصدار (بلا حركات)، ولا تُقرأ هنا نسخة مشكولة من أي طبعة. وأحاديث العينة الذهبية المشكولة لا تُعاد.
الفحص يأخذ من ناتج التشكيل حركاته وحدها ويضعها على حروف النص الأصلي، فلا يتغير ترقيم ولا مسافة.
وإن اختلف حرف واحد رُفض الحديث. ويُعلَّم كل حرف صحيح بقي بلا حركة.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from export_release import strip_vowels  # noqa: E402
from vowels_check import SHADDA, canonical, check, is_letter, is_mark, load_release, sha256_text  # noqa: E402

GOLD = ROOT / "vowels" / "gold" / "claude-draft.jsonl"
WORDS = 4000


def folder(col):
    return ROOT / "work" / "vowels" / col


def blocks(path):
    """{المعرّف: النص} من ملف دفعة: سطر «### المعرّف» وتحته النص."""
    s = Path(path).read_text(encoding="utf-8")
    return {m.group(1): m.group(2).strip("\n")
            for m in re.finditer(r"^### (\S+)[^\n]*\n(.*?)(?=^### \S|\Z)", s, re.S | re.M)}


def rebuild(text, vowelled):
    """حركات vowelled على حروف text. يعيد (النص، None) أو (None، موضع الاختلاف)."""
    got = []
    for c in vowelled:
        if is_mark(c):
            if got:
                got[-1][1] += c
        elif is_letter(c):
            got.append([c, ""])
    want = [c for c in text if is_letter(c)]
    if [c for c, _ in got] != want:
        k = next((i for i, (a, (b, _)) in enumerate(zip(want, got)) if a != b), min(len(want), len(got)))
        return None, (f"الأصل «…{''.join(want[max(0, k - 12):k + 12])}…» "
                      f"والناتج «…{''.join(c for c, _ in got[max(0, k - 12):k + 12])}…»")
    it = iter(got)
    return canonical("".join(c + next(it)[1] if is_letter(c) else c for c in text)), None


def bare_letters(word):
    """هل في الكلمة حرف صحيح بلا حركة؟ يُستثنى حرف المد، وهمزة الوصل، ولام «ال» الشمسية، والهمزة الممدودة."""
    cl = []
    for c in word:
        if is_mark(c):
            if cl:
                cl[-1][1] += c
        elif "\u0621" <= c <= "\u064a":
            cl.append([c, ""])
    if len(cl) > 1 and cl[0] == ["و", "\u064e"] and "".join(c for c, _ in cl[1:]) in ("حم", "الم", "طس", "يس", "ق", "ظ"):
        return False   # «وَحم» و«وَ(ظ ٧)»: عُطف اسم السورة أو رمز النسخة، فالواو وحدها محرّكة
    if "".join(c for c, _ in cl) in ("ح", "خ", "ج", "ك", "ف", "ر", "م", "ص", "ق", "ن", "ب", "س", "ظ", "ه", "هـ", "حم", "كهيعص", "الم", "المص", "الر", "طسم", "طس", "يس"):
        return False   # حاء التحويل، ورمز النسخة، وحروف الهجاء المفردة، والحروف المقطّعة
    if "".join(c for c, _ in cl).endswith("عمرو"):
        cl.pop()       # واو عمرو
    for k, (c, ms) in enumerate(cl):
        if ms or c in "اآىٱـ":
            continue
        if c in "وي" and k and cl[k - 1][1] and cl[k - 1][1][-1] in ("\u064f" if c == "و" else "\u0650"):
            continue
        if c == "ل" and k + 1 < len(cl) and SHADDA in cl[k + 1][1]:
            continue
        return True
    return False


def outside_quran(s):
    return re.sub(r"﴿[^﴾]*﴾", " ", s)


def check_batch(col, n):
    """يعيد ({المعرّف: النص المشكول}، [المشكلات])."""
    d = folder(col)
    src, out, bad = blocks(d / "in" / f"{n}.txt"), {}, []
    p = d / "out" / f"{n}.txt"
    got = blocks(p) if p.exists() else {}
    for rid, text in src.items():
        if rid not in got:
            bad.append((rid, "ناقص من الناتج", ""))
            continue
        v, why = rebuild(text, got[rid])
        if v is None:
            bad.append((rid, "تغيّر حرف", why))
            continue
        for reason, detail in check(text, v):
            bad.append((rid, reason, detail))
        w = [x for x in outside_quran(v).split() if bare_letters(x)]
        if w:
            bad.append((rid, "حرف بلا حركة", "، ".join(w[:12])))
        out[rid] = v
    bad += [(rid, "معرّف زائد", "") for rid in got if rid not in src]
    return out, bad


def names_lines(recs, names):
    """أسماء رواة الدفعة التي نصّت كتب الضبط على شيء من ضبطها، أو فيها وجهان."""
    seen, lines = set(), []
    for r in recs:
        for nar in r.get("narrators") or []:
            e = names.get(nar.get("id"))
            if not e or e["id"] in seen:
                continue
            seen.add(e["id"])
            if all(w.get("basis") == "known" for w in e["words"].values()):
                continue
            name = re.sub(r"[^\w ]", "", nar.get("name") or "").strip()
            same = [f["vowelled"] for f in e["forms"] if f["text"] == name]
            longest = max((f["vowelled"] for f in e["forms"]), key=len)
            forms = "، ".join(dict.fromkeys(same + [longest]))
            alt = "، ".join(f"{w['vowelled']} (وجه آخر: {w['alternative']})" for w in e["words"].values() if w.get("alternative"))
            unsure = "، ".join(w["vowelled"] for w in e["words"].values() if w.get("basis") == "unsure")
            lines.append(f"- {forms}" + (f" | {alt}" if alt else "") + (f" | غير مجزوم: {unsure}" if unsure else ""))
    return lines


DABT = re.compile(r"بفتح|بضم|بكسر|مصغر|بالتصغير|بالفتح|بالضم|بالكسر|بتشديد|بتخفيف|بالتشديد|بالتخفيف|بسكون|بوزن|بلفظ|معجمة|مهملة|"
                  r"موحدة|مثناة|مثلثة|المعجمة|المهملة|الموحدة|المثناة|المثلثة|تحتانية|فوقانية|الراء|الزاي|النون|الميم")
KUNYA = {"أبو", "أبي", "أبا"}
SYMS = {"abudawud": {"د", "ع", "٤", "4"}, "tirmidhi": {"ت", "ع", "٤", "4"},
        "nasai": {"س", "ع", "٤", "4"}, "ibnmajah": {"ق", "ع", "٤", "4"},
        **dict.fromkeys(("malik", "darimi", "ahmad"), {"خ", "م", "د", "ت", "س", "ق", "ع", "٤", "4", "خت", "بخ", "كد", "كن", "مد", "تمييز"})}   # رموز الكتب في التقريب، ولا رمز فيه للموطأ والدارمي وأحمد


def names_by_text(others, taqrib, syms):
    """لكتاب ليس في مصدره معرّفات رواة: يبحث في نص الدفعة عن أسماء معجمَي الصحيحين، وعن أسماء رواة الكتاب
    في التقريب التي نص ابن حجر على ضبطها. يعيد دالة: نصوص الدفعة ← أسطر الأسماء."""
    def toks(t):
        return ["بن" if w == "ابن" else "أبو" if w in KUNYA else w for w in re.findall(r"[\u0621-\u064a]+", t)]
    index = {}
    for e in others:
        hard = {w for w, x in e["words"].items() if x.get("basis") != "known"}
        for f in e["forms"]:
            t = tuple(toks(f["text"]))
            own = hard & set(re.findall(r"[\u0621-\u064a]+", f["text"]))
            if len(t) > 1 and own and "بن" not in (t[0], t[-1]):
                alt = "، ".join(f"{e['words'][w]['vowelled']} (وجه آخر: {e['words'][w]['alternative']})" for w in sorted(own) if e["words"][w].get("alternative"))
                index.setdefault(t[0], {}).setdefault(t, f"- {f['vowelled']}" + (f" | {alt}" if alt else ""))
    common = Counter(w for r in taqrib for w in set(toks(r["text"])[:4]))
    for r in taqrib:
        if not syms & set(r["sym"]) or not DABT.search(r["text"]):
            continue
        t = toks(r["text"])
        m = DABT.search(r["text"])
        n = len(toks(r["text"][:m.start()]))
        first = 2 if t[0] in ("عبد", "أبو", "أم") else 1      # الاسم ثم «بن» ثم اسم الأب
        keys = {tuple(t[:first + 2 + (t[first + 1] in ("عبد", "أبو"))])} if len(t) > first + 2 and t[first] == "بن" else {tuple(t[:first + 1])}
        keys |= {tuple(t[k:k + 2]) for k in range(1, min(n + 1, 12)) if t[k] == "أبو" and common[t[k + 1]] < 6}
        for k in range(min(n + 1, 12)):   # كلمة نادرة في أسماء الرواة تكفي وحدها
            if len(t[k]) > 3 and t[k] not in ("مولى", "المدني", "البصري", "الكوفي") and common[t[k]] <= 1 and k < 6:
                keys.add((t[k],))
        for key in keys:
            index.setdefault(key[0], {})[key] = "- التقريب: " + " ".join(r["text"].split()[:32])

    def lines(texts):
        seen = {}
        for text in texts:
            w = toks(text)
            for i, x in enumerate(w):
                hit = [key for key in index.get(x, {}) if tuple(w[i:i + len(key)]) == key]
                for key in hit:   # أطول صورة من المعجم تكفي عن أجزائها
                    if index[x][key].startswith("- التقريب") or len(key) == max(map(len, hit)):
                        seen[index[x][key]] = None
        return list(seen)
    return lines


def prepare(col):
    import gzip
    d = folder(col)
    gold = {json.loads(line)["id"] for line in open(GOLD, encoding="utf-8")}
    with gzip.open(ROOT / "build" / "release" / "jsonl" / f"{col}.jsonl.gz", "rt", encoding="utf-8") as f:
        recs = [r for r in map(json.loads, f) if r["id"] not in gold and r["text"]]
    np = ROOT / "vowels" / "names" / f"{col}.jsonl"
    names = {e["id"]: e for e in map(json.loads, open(np, encoding="utf-8"))} if np.exists() else {}
    by_text = None
    if not names:
        load_names = [json.loads(x) for c in ("bukhari", "muslim") for x in open(ROOT / "vowels" / "names" / f"{c}.jsonl", encoding="utf-8")]
        taqrib = [json.loads(x) for x in open(ROOT / "work" / "names" / "taqrib.jsonl", encoding="utf-8")]
        by_text = names_by_text(load_names, taqrib, SYMS[col])
    batches, size = [[]], 0
    for r in recs:
        n = len(r["text"].split())
        if batches[-1] and size + n > WORDS:
            batches.append([])
            size = 0
        batches[-1].append(r)
        size += n
    for sub in ("in", "names", "out", "notes"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    for k, b in enumerate(batches, 1):
        (d / "in" / f"{k:03}.txt").write_text("\n".join(f"### {r['id']}\n{r['text']}\n" for r in b), encoding="utf-8", newline="\n")
        (d / "names" / f"{k:03}.txt").write_text("\n".join(by_text([r["text"] for r in b]) if by_text else names_lines(b, names)) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(recs):,} حديثًا في {len(batches)} دفعة ← {d}")


def collect(col, version, by):
    texts = load_release(ROOT / "build" / "release", [col])
    rows, bad = {}, []
    for p in sorted((folder(col) / "in").glob("*.txt")):
        out, b = check_batch(col, p.stem)
        bad += [(p.stem, *x) for x in b]
        failed = {x[0] for x in b if x[1] != "حرف بلا حركة"}
        rows.update({k: v for k, v in out.items() if k not in failed})
    gold = {r["id"]: r for r in map(json.loads, open(GOLD, encoding="utf-8")) if r["id"] in texts}
    with open(ROOT / "vowels" / f"{col}.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for rid, (_, text) in texts.items():
            if rid in gold:
                rec = gold[rid]
            elif rid in rows:
                rec = {"id": rid, "text_sha256": sha256_text(text), "text_vowelled": rows[rid], "status": "draft",
                       "words_flagged": [], "method": {"version": version, "by": by, "reviewed_by": None}}
            else:
                continue
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"{len(rows) + len(gold):,} من {len(texts):,}؛ مشكلات {len(bad)}")
    for b in bad[:40]:
        print("  ", *b)


def apply_reviews(recs, rows):
    """يطبّق قرارات المراجعة [(المعرّف، ترتيب الكلمة، القرار، الكلمة، السبب، [الدليل، المصدر])] على السجلات. يعيد عدد كل قرار.

    «نغيّر» يبدّل حركات الكلمة وحدها ولا يقبل حرفًا مختلفًا، و«وجهان» يسجّل الوجه الآخر ويُبقي تشكيلنا.
    """
    n = Counter()
    for rid, i, decision, word, reason, *evidence in rows:
        words = re.split(r"(\s+)", recs[rid]["text_vowelled"])
        idx = [k for k, w in enumerate(words) if w.strip()]
        old = words[idx[i]]
        if decision == "نبقي":
            n[decision] += 1
            continue
        new, err = rebuild(strip_vowels(old), word)
        if err and decision == "وجهان" and len(evidence) > 1:   # وجهان معًا، أو عبارة من كلمتين: يُسجَّل كما كُتب ولا يمس النص
            new, err = canonical(word), None
        if err or decision not in ("نغيّر", "وجهان"):
            n["مرفوض"] += 1
            print("  مرفوض:", rid, i, old, word, err or decision)
            continue
        if new == canonical(old):
            n["بلا أثر"] += 1
            continue
        n[decision] += 1
        change = decision == "نغيّر"
        if len(evidence) > 1:   # قرار جديد بمصدره يحل محل قرار سابق للكلمة نفسها بلا كتاب
            kept = recs[rid].get("reviewed", [])
            was = next((x for x in kept if x["word"] == old and x["evidence"] != "book"), None)
            if was:
                kept.remove(was)
        entry = {"word": new if change else old, "decision": "changed" if change else "both",
                 "alternative": old if change else new, "reason": reason,
                 "evidence": evidence[0] if evidence else "grammar"}
        if len(evidence) > 1 and evidence[1]:
            entry["source"] = evidence[1]
        recs[rid].setdefault("reviewed", []).append(entry)
        if change:
            words[idx[i]] = new
            recs[rid]["text_vowelled"] = "".join(words)
    return n


BOOKS = re.compile(r"القسطلاني|\(الفتح|والفتح\)|فتح الباري|النووي|ابن حجر|الجوزي|المصباح|النهاية|مروي|رُوي|رواية")


def review(col, checked):
    """checked: أسماء ملفات القرارات التي فُتحت كتبها فعلًا. وما نُسب إلى كتاب في غيرها دليله memory."""
    path = ROOT / "vowels" / f"{col}.jsonl"
    recs = {r["id"]: r for r in map(json.loads, open(path, encoding="utf-8"))}
    rows = {}   # إن تكرر الموضع غلب آخر تغيير
    for p in sorted((folder(col) / "review").glob("out-*.txt")):
        for line in open(p, encoding="utf-8"):
            if line.strip():
                rid, i, decision, word, reason = (x.strip() for x in line.split("|", 4))
                key = (rid, int(i))
                if key not in rows or decision == "نغيّر":
                    cites = bool(BOOKS.search(reason))
                    evidence = ("book" if p.stem in checked else "memory") if cites else "grammar"
                    rows[key] = (*key, decision, word, reason, evidence)
    print(dict(apply_reviews(recs, rows.values())))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in recs.values():
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


SHURUH = {"ق": "إرشاد الساري", "ف": "فتح الباري", "م": "مشارق الأنوار",
          "ن": "شرح النووي على مسلم", "ع": "إكمال المعلم", "ط": "المفهم",
          "ر": "شرح ابن رسلان", "د": "عون المعبود", "خ": "معالم السنن", "ه": "النهاية",
          "ت": "تحفة الأحوذي", "و": "قوت المغتذي", "ش": "النفح الشذي", "ي": "العرف الشذي",
          "ذ": "ذخيرة العقبى", "س": "حاشية السندي", "ز": "حاشية السيوطي", "ج": "شروق أنوار المنن",
          "ح": "مرشد ذوي الحجا", "ك": "شرح السيوطي وغيره", "غ": "شرح مغلطاي", "ث": "مشارق الأنوار الوهاجة",
          "ل": "شرح الزرقاني", "ب": "المنتقى", "ا": "الاستذكار", "ص": "التعليق على الموطأ للوقشي",
          "ض": "الاقتضاب", "ظ": "مشكلات موطأ مالك", "ى": "تنوير الحوالك"}
# استُنفدت الحروف، فلكل كتاب بعد الموطأ رموز تغلب العامة
SHURUH_BY = {"darimi": {"ل": "شرح مسند الدارمي", "ن": "إرواء الظمي", "ت": "توضيح المشتبه", "غ": "المغني في ضبط الأسماء"},
             "ahmad": {"ح": "حاشية مسند أحمد (ط الرسالة)", "ف": "الفتح الرباني", "ع": "عقود الزبرجد"}}


def sharh_rows(col, lines):
    """أسطر مراجعة الشروح ← صفوف apply_reviews. آخر سطر للموضع يغلب، فيُصحَّح القرار بملف لاحق."""
    rows, names = {}, {**SHURUH, **SHURUH_BY.get(col, {})}
    for line in lines:
        if not line.strip():
            continue
        rid, i, decision, *rest = (x.strip() for x in line.split(" | "))
        word, reason, cite = (rest + ["", "", ""])[:3]
        source = "؛ ".join(f"{names[b]} {ref}" for b, ref in re.findall(r"(?<!\S)([قفمنعطردختوشيهذسزجحكغثلباصضظى]) (\d+/\d+(?:-\d+)?)", cite))
        if decision == "لم يُحسم":
            decision, reason = "وجهان", "لم يُحسم: " + reason
        rid = f"{col}:{rid}"
        rows[rid, int(i)] = (rid, int(i), decision, word, reason,
                                          "book" if source else "grammar", source)
    return list(rows.values())


def sharh(col):
    path = ROOT / "vowels" / f"{col}.jsonl"
    recs = {r["id"]: r for r in map(json.loads, open(path, encoding="utf-8"))}
    lines = [x for p in sorted((folder(col) / "sharh").glob("out-*.txt")) for x in open(p, encoding="utf-8")]
    print(dict(apply_reviews(recs, sharh_rows(col, lines))))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in recs.values():
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["prepare", "check", "status", "collect", "review", "sharh"])
    ap.add_argument("col")
    ap.add_argument("batches", nargs="*")
    ap.add_argument("--by", default="claude-opus-5-6")
    ap.add_argument("--version", default="0.2")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if args.cmd == "prepare":
        prepare(args.col)
    elif args.cmd == "collect":
        collect(args.col, args.version, args.by)
    elif args.cmd == "review":
        review(args.col, set(args.batches))
    elif args.cmd == "sharh":
        sharh(args.col)
    elif args.cmd == "check":
        total = 0
        for n in args.batches:
            out, bad = check_batch(args.col, n)
            total += len(bad)
            print(f"{n}: سليم {len(out)}؛ مشكلات {len(bad)}")
            for b in bad[:60]:
                print("  ", *b)
        sys.exit(1 if total else 0)
    else:
        ins = [p.stem for p in sorted((folder(args.col) / "in").glob("*.txt"))]
        res = {n: check_batch(args.col, n)[1] if (folder(args.col) / "out" / f"{n}.txt").exists() else None for n in ins}
        print("تامة:", sum(v == [] for v in res.values()), "من", len(ins))
        print("فيها مشكلات:", {n: len(v) for n, v in res.items() if v})
        print("لم تبدأ:", [n for n, v in res.items() if v is None])


if __name__ == "__main__":
    main()
