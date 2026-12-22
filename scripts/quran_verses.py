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
ما لم يُعثر عليه في المصحف يبقى كما هو ويُعلَّم في التقرير.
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
from vowels_check import ALLOWED, canonical, check, is_letter, is_mark  # noqa: E402

TANZIL = ROOT / "base" / "tanzil" / "quran-simple.txt"
SPAN = re.compile(r"﴿([^﴾]*)﴾")
LOOSE = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي", "ء": ""})


def loose(word):
    """مفتاح المطابقة: الحروف بلا حركات، والألفات والهمزات موحّدة، ولا ألف بعد حرف (السموات = السماوات)."""
    s = strip_vowels(word).translate(LOOSE)
    s = re.sub(r"[^\u0621-\u064a]", "", s)
    return s[:1] + s[1:].replace("ا", "") if s else s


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

    def find(self, words):
        """يعيد أول موضع في المصحف تطابق فيه مفاتيح كل الكلمات، أو None."""
        keys = [loose(w) for w in words]
        keys_i = [k for k, key in enumerate(keys) if key]
        if not keys_i:
            return None
        first = keys_i[0]
        for start in self.index.get(keys[first], []):
            s0 = start - first
            if s0 < 0 or s0 + len(keys) > len(self.keys):
                continue
            if all(not keys[k] or self.keys[s0 + k] == keys[k] for k in range(len(keys))):
                return s0
        return None

    def ref(self, k, n):
        (s1, a1, _), (s2, a2, _) = self.words[k], self.words[k + n - 1]
        return f"{s1}:{a1}" if (s1, a1) == (s2, a2) else f"{s1}:{a1}-{s2}:{a2}"


def apply_record(rec, mushaf):
    """ينقل تشكيل كل مقطع ﴿﴾ في السجل. يعيد (النص الجديد، [تقرير لكل مقطع])."""
    v = rec["text_vowelled"]
    out, pos, notes = [], 0, []
    for m in SPAN.finditer(v):
        out.append(v[pos:m.start(1)])
        body = m.group(1)
        parts = re.split(r"(\s+)", body)
        words = [p for p in parts if has_letter(p)]
        k = mushaf.find(words)
        if k is None:
            notes.append({"span": strip_vowels(body), "found": False})
            out.append(body)
        else:
            new_parts, wi, partial = [], 0, []
            for p in parts:
                if has_letter(p):
                    nw, full = transfer(p, mushaf.words[k + wi][2])
                    if not full:
                        partial.append(strip_vowels(p))
                    new_parts.append(nw)
                    wi += 1
                else:
                    new_parts.append(p)
            out.append("".join(new_parts))
            notes.append({"span": strip_vowels(body), "found": True, "ref": mushaf.ref(k, len(words)),
                          "partial_words": partial})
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
    report, n_span, n_found, n_changed, bad = [], 0, 0, 0, 0
    for rec in recs:
        if "﴿" not in rec["text_vowelled"]:
            continue
        new, notes = apply_record(rec, mushaf)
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
