"""ينقل تشكيل الآيات من المصحف (تنزيل، رواية حفص) إلى ملف تشكيل (vowels/*.jsonl).

الاستعمال:
    python -I scripts/quran_verses.py vowels/gold/claude-draft.jsonl            # يكتب الملف بعد النقل
    python -I scripts/quran_verses.py FILE --dry-run --report work/quran.jsonl
    python -I scripts/quran_verses.py --lookup "إنا لله وإنا إليه راجعون"       # يبحث عن نص في المصحف

القاعدة: الآيات لا تُشكَّل من الذاكرة. كل ما بين ﴿ ﴾ يُطابَق بنص المصحف
(base/tanzil/quran-simple.txt، انظر PROVENANCE.md):
- يُبحث عن موضع المقطع في المصحف بحروفه بعد التطبيع (الألفات والهمزات والياء والتاء المربوطة).
- تُنقل حركات كل كلمة من كلمة المصحف المقابلة، حرفًا بحرف، على الحروف المتطابقة فقط.
  وحروف النص لا تتغير أبدًا. والحرف الذي لا يقابله حرف في المصحف (مثل «السموات» و«السماوات»)
  يبقى بلا حركة ويُعلَّم.
- تُحذف من تشكيل المصحف العلامات التي يمنعها الاصطلاح (الألف الخنجرية U+0670 وغيرها).
- آخر كلمة في المقطع تأخذ حركة المصحف كما هي (وصلًا)، وفق القاعدة 6 من الاصطلاح.
- إن تكرر المقطع في المصحف أُخذ أقرب موضع إلى حروف النص، ثم إلى تشكيل المسودة (﴿قل﴾ ليست «قال»).
- إن لم يوجد المقطع كاملًا (لاختصار أو لفظ مخالف) نُقل تشكيل كل ثلاث كلمات متتالية فأكثر توجد فيه.
- أول كلمة في المقطع لا تأخذ شدة الإدغام، لأن ما أُدغم فيها خارج المقطع.
- الكلمة التي لا تطابق حروفها المصحف وتخالفه حركاتها تبقى كما هي وتُعلَّم.
ما لم يُعثر عليه في المصحف يبقى كما هو ويُعلَّم في التقرير، وكذلك المقاطع التي على غير رواية حفص
(decisions/quran-readings.json: {"المعرّف": {"المقطع بلا حركات": "السبب"}}).
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from export_release import strip_vowels  # noqa: E402
from vowels_check import ALLOWED, SHADDA, SUKUN, canonical, check, is_letter, is_mark  # noqa: E402

TANZIL = ROOT / "base" / "tanzil" / "quran-simple.txt"
READINGS = ROOT / "decisions" / "quran-readings.json"
SPAN = re.compile(r"﴿([^﴾]*)﴾")
LOOSE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي", "ء": ""})


def loose(word):
    """مفتاح المطابقة: الحروف بلا حركات، والألفات والهمزات موحّدة، ولا ألف بعد حرف (السموات = السماوات)."""
    s = strip_vowels(word).translate(LOOSE)
    s = re.sub(r"[^\u0621-\u064a]", "", s)
    s = s[:1] + s[1:].replace("ا", "") if s else s
    return re.sub("و+", "و", s)   # جاؤوا = جاءوا، ورؤوف = رءوف


def has_letter(token):
    """كلمة في المقطع: ما فيه حرف عربي. والفواصل مثل «*» تبقى كما هي ولا تُطابَق."""
    return bool(re.search(r"[\u0621-\u064a]", token))


def clusters(word):
    out = []
    for c in word:
        if is_mark(c) and out:
            out[-1][1].append(c)
        elif not is_mark(c):
            out.append([c, []])
    return out


def transfer(mine, src):
    """يضع على حروف mine حركات src على الحروف المتطابقة. يعيد (الكلمة، هل تطابقت كل الحروف)."""
    a = clusters(strip_vowels(mine))
    b = [[c, [m for m in ms if m in ALLOWED]] for c, ms in clusters(src)]
    la = [c.translate(LOOSE) or "ء" for c, _ in a]
    lb = [c.translate(LOOSE) or "ء" for c, _ in b]
    sm = difflib.SequenceMatcher(None, la, lb, autojunk=False)
    full = True
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                if is_letter(a[i1 + k][0]):
                    a[i1 + k][1] = list(b[j1 + k][1])
        elif any(is_letter(c) for c, _ in a[i1:i2]):
            full = False
    return canonical("".join(c + "".join(ms) for c, ms in a)), full


def plain_letters(word):
    return "".join(c for c in strip_vowels(word) if is_letter(c))


def conflict(old, new):
    """عدد الحروف المحرَّكة في الطرفين بحركتين مختلفتين، أو بشدة في أحدهما. ولا تُعدّ شدة الإدغام أول الكلمة."""
    n = 0
    pairs = [(set(x[1]), set(y[1])) for x, y in zip(clusters(old), clusters(new)) if is_letter(x[0])]
    for k, (a, b) in enumerate(pairs):
        va, vb = a - {SHADDA, SUKUN}, b - {SHADDA, SUKUN}
        if va and vb and (va != vb or (k and (SHADDA in a) != (SHADDA in b))):
            n += 1
    return n


def drop_idgham(word):
    """يحذف الشدة من أول حرف في الكلمة: لا تكون أصلية فيه، بل من إدغام ما قبلها."""
    cs = clusters(word)
    for c in cs:
        if is_letter(c[0]):
            c[1] = [m for m in c[1] if m != SHADDA]
            break
    return "".join(c + "".join(ms) for c, ms in cs)


class Mushaf:
    def __init__(self, path=TANZIL):
        if not Path(path).exists():
            sys.exit(f"خطأ: {path} غير موجود (انظر PROVENANCE.md)")
        self.words = []  # [(sura, aya, word)]
        for line in open(path, encoding="utf-8"):
            if not line.strip() or line.startswith("#"):
                continue
            s, a, t = line.rstrip("\n").split("|", 2)
            for w in t.split():
                self.words.append((int(s), int(a), w))
        self.keys = [loose(w) for _, _, w in self.words]
        self.index = {}
        for k, key in enumerate(self.keys):
            self.index.setdefault(key, []).append(k)

    def positions(self, words):
        """كل مواضع المصحف التي تطابق فيها مفاتيح كل الكلمات."""
        keys = [loose(w) for w in words]
        keys_i = [k for k, key in enumerate(keys) if key]
        if not keys_i:
            return []
        first, out = keys_i[0], []
        for start in self.index.get(keys[first], []):
            s0 = start - first
            if s0 < 0 or s0 + len(keys) > len(self.keys):
                continue
            if all(not keys[k] or self.keys[s0 + k] == keys[k] for k in range(len(keys))):
                out.append(s0)
        return out

    def find(self, words):
        """أقرب موضع: الأقل اختلافًا في الحروف، ثم في الحركات، ثم الأول في ترتيب المصحف. أو None."""
        def cost(s0):
            pairs = [(w, self.words[s0 + k][2]) for k, w in enumerate(words)]
            return (sum(plain_letters(w) != plain_letters(q) for w, q in pairs),
                    sum(conflict(w, transfer(w, q)[0]) for w, q in pairs), s0)
        return min(self.positions(words), key=cost, default=None)

    def runs(self, words):
        """[(أول كلمة، موضعها في المصحف، العدد)]: المقطع كاملًا إن وُجد، وإلا أطول ما يوجد منه (ثلاث كلمات فأكثر)."""
        k = self.find(words)
        if k is not None:
            return [(0, k, len(words))]
        out, i = [], 0
        while i <= len(words) - 3:
            for size in range(len(words) - i, 2, -1):
                k = self.find(words[i:i + size])
                if k is not None:
                    out.append((i, k, size))
                    i += size
                    break
            else:
                i += 1
        return out

    def ref(self, k, n):
        (s1, a1, _), (s2, a2, _) = self.words[k], self.words[k + n - 1]
        return f"{s1}:{a1}" if (s1, a1) == (s2, a2) else f"{s1}:{a1}-{s2}:{a2}"


def apply_record(rec, mushaf, readings=None):
    """ينقل تشكيل كل مقطع ﴿﴾ في السجل. يعيد (النص الجديد، [تقرير لكل مقطع])."""
    v = rec["text_vowelled"]
    out, pos, notes = [], 0, []
    keep = (readings or {}).get(rec["id"], {})
    for m in SPAN.finditer(v):
        out.append(v[pos:m.start(1)])
        body = m.group(1)
        parts = re.split(r"(\s+)", body)
        words = [p for p in parts if has_letter(p)]
        if strip_vowels(body).strip() in keep:
            notes.append({"span": strip_vowels(body), "found": False, "reading": keep[strip_vowels(body).strip()]})
            out.append(body)
            pos = m.end(1)
            continue
        runs = mushaf.runs(words)
        if not runs:
            notes.append({"span": strip_vowels(body), "found": False})
            out.append(body)
        else:
            src = {i + n: k + n for i, k, size in runs for n in range(size)}
            starts = {i for i, _, _ in runs}
            new_parts, wi, partial, clash = [], 0, [], []
            for p in parts:
                if has_letter(p) and wi in src:
                    nw, full = transfer(p, mushaf.words[src[wi]][2])
                    if not full:
                        partial.append(strip_vowels(p))
                    if wi in starts:
                        nw = drop_idgham(nw)
                    if conflict(p, nw):
                        clash.append([p, nw])
                        if not full:
                            nw = p
                    new_parts.append(nw)
                else:
                    new_parts.append(p)
                wi += has_letter(p)
            out.append("".join(new_parts))
            notes.append({"span": strip_vowels(body), "found": len(src) == len(words),
                          "ref": "، ".join(mushaf.ref(k, size) for _, k, size in runs),
                          "partial_words": partial, "conflicts": clash,
                          "missing_words": [strip_vowels(w) for i, w in enumerate(words) if i not in src]})
        pos = m.end(1)
    out.append(v[pos:])
    return "".join(out), notes


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", help="ملف JSONL لتقرير المقاطع")
    ap.add_argument("--lookup", help="نص يُبحث عنه في المصحف")
    args = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass
    mushaf = Mushaf()

    if args.lookup:
        words = args.lookup.split()
        k = mushaf.find(words)
        if k is None:
            print("لم يُعثر عليه")
            sys.exit(1)
        print(mushaf.ref(k, len(words)), " ".join(w for _, _, w in mushaf.words[k:k + len(words)]))
        return
    if not args.file:
        ap.error("أعطِ ملف تشكيل أو --lookup")

    recs = [json.loads(line) for line in open(args.file, encoding="utf-8") if line.strip()]
    readings = json.loads(READINGS.read_text(encoding="utf-8")) if READINGS.exists() else {}
    report, n_span, n_found, n_changed, bad = [], 0, 0, 0, 0
    for rec in recs:
        if "﴿" not in rec["text_vowelled"]:
            continue
        new, notes = apply_record(rec, mushaf, readings)
        plain = strip_vowels(rec["text_vowelled"])
        errs = check(plain, new)
        if errs:
            bad += 1
            notes.append({"error": [r for r, _ in errs]})
        else:
            if new != rec["text_vowelled"]:
                n_changed += 1
            rec["text_vowelled"] = new
        n_span += len([x for x in notes if "span" in x])
        n_found += len([x for x in notes if x.get("found")])
        report.append({"id": rec["id"], "verses": notes})

    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        with open(args.report, "w", encoding="utf-8", newline="\n") as f:
            for r in report:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if not args.dry_run:
        with open(args.file, "w", encoding="utf-8", newline="\n") as f:
            for rec in recs:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"سجلات فيها آيات: {len(report)}؛ المقاطع {n_span}، وُجد في المصحف {n_found}؛ "
          f"تغيّر تشكيل {n_changed} سجلًّا؛ رُفض {bad}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
