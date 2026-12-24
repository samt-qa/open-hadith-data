"""يفحص تشكيل الأحاديث آليًّا (المرحلة 1 من Docs/tashkeel-plan.md، القسم 5: فحوص الرفض).

الاستعمال:
    python -I scripts/vowels_check.py vowels/bukhari.jsonl      # يفحص ملف تشكيل على نص الإصدار
    python -I scripts/vowels_check.py --all                     # يمرّ على كل كتب الإصدار (فحص الأساس)
    خيارات: --release build/release   --out reports/vowels-rejects.jsonl

ملف التشكيل JSONL، في كل سطر: {"id", "text_sha256", "text_vowelled", ...} (القسم 11 من الخطة).
يُرفض السجل إن:
  - لم يُعرف معرّفه في الإصدار، أو خالفت text_sha256 بصمة text في الإصدار؛
  - كانت فيه علامة خارج الاصطلاح (ومنها الهمزة والمدة المركّبتان U+0653..U+0655)؛
  - لم يُعِد نزعُ الحركات (strip_vowels من export_release.py) نصَّ text حرفًا بحرف،
    أو اختلف عدد الكلمات أو ترتيبها؛
  - كانت علامة بلا حرف، أو حركتان على حرف، أو شدتان، أو شدة بلا حركة، أو الحركة قبل الشدة
    (يصلحها canonical() قبل الفحص)، أو تنوين في وسط الكلمة.
فحص --all يمرّ على text في كل الكتب كما هو (بلا حركات): يتأكد أن الفحص يعمل على النصوص كلها
وأن الإصدار لا حركات فيه. لا يقرأ هذا البرنامج أي نسخة مشكولة من الطبعات.
"""
import argparse
import gzip
import hashlib
import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from export_release import HARAKAT, strip_vowels  # noqa: E402
from hadith_ids import COLLECTIONS  # noqa: E402

FATHATAN, DAMMATAN, KASRATAN = "\u064b", "\u064c", "\u064d"
FATHA, DAMMA, KASRA = "\u064e", "\u064f", "\u0650"
SHADDA, SUKUN = "\u0651", "\u0652"
TANWIN = {FATHATAN, DAMMATAN, KASRATAN}
VOWELS = {FATHA, DAMMA, KASRA} | TANWIN | {SUKUN}   # ما لا يجتمع منه اثنان على حرف
ALLOWED = VOWELS | {SHADDA}                          # الاصطلاح: Docs/vowels-convention.md
LETTER_CHANGING = {"\u0653": "مدة مركّبة", "\u0654": "همزة فوق مركّبة", "\u0655": "همزة تحت مركّبة"}

# أسباب الرفض
R_ID = "unknown_id"
R_SHA = "text_sha256_mismatch"
R_MARK = "mark_not_allowed"
R_WORDS = "word_count_changed"
R_LETTERS = "letters_changed"
R_SPACE = "whitespace_changed"
R_ORPHAN = "mark_without_letter"
R_TWO = "two_vowels_on_letter"
R_SHADDA2 = "double_shadda"
R_SHADDA0 = "shadda_without_vowel"
R_ORDER = "vowel_before_shadda"
R_TANWIN = "tanwin_mid_word"


def sha256_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def canonical(s):
    """يضع الشدة قبل الحركة على كل حرف (الاصطلاح). لا يغيّر حرفًا ولا علامة غيرها.
    تطبيع Unicode (NFC/NFD) يضع الحركة قبل الشدة، فيُطبَّق هذا على ناتج النموذج قبل الفحص."""
    out, marks = [], []
    for c in s + "\0":
        if c != "\0" and is_mark(c):
            marks.append(c)
            continue
        if marks:
            out.extend([m for m in marks if m == SHADDA] + [m for m in marks if m != SHADDA])
            marks = []
        if c != "\0":
            out.append(c)
    return "".join(out)


def is_letter(c):
    return unicodedata.category(c) == "Lo"


def is_mark(c):
    return bool(HARAKAT.match(c)) or unicodedata.category(c) == "Mn"


def _tanwin_tail_ok(mark, tail, bare_word):
    """التنوين على غير آخر حرف: يجوز قبل ألف تنوين النصب أو الألف المقصورة («كتابًا»، «هدًى»)،
    وقبل واو «عمرو» («عَمْرٌو»)."""
    if tail in ("ا", "ى"):
        return mark == FATHATAN
    return tail == "و" and bare_word.endswith("عمرو")


def check_word(word, i):
    """فحص بنية الحركات في كلمة واحدة (i رقمها). يعيد قائمة [(السبب، التفصيل)]."""
    errs = []
    clusters = []  # [حرف، [علامات]]
    for c in word:
        if is_mark(c):
            if c in LETTER_CHANGING:
                errs.append((R_MARK, f"كلمة {i} «{word}»: {LETTER_CHANGING[c]} U+{ord(c):04X}"))
            elif c not in ALLOWED:
                errs.append((R_MARK, f"كلمة {i} «{word}»: U+{ord(c):04X}"))
            if not clusters or not is_letter(clusters[-1][0]):
                errs.append((R_ORPHAN, f"كلمة {i} «{word}»: U+{ord(c):04X}"))
                continue
            clusters[-1][1].append(c)
        else:
            clusters.append([c, []])
    letters = [k for k, (b, _) in enumerate(clusters) if is_letter(b)]
    bare = "".join(b for b, _ in clusters if is_letter(b))
    for k, (base, marks) in enumerate(clusters):
        if not marks:
            continue
        where = f"كلمة {i} «{word}»، الحرف «{base}»"
        vs = [m for m in marks if m in VOWELS]
        if len(vs) > 1:
            errs.append((R_TWO, where))
        n_sh = marks.count(SHADDA)
        if n_sh > 1:
            errs.append((R_SHADDA2, where))
        if n_sh and (not vs or vs == [SUKUN]):
            errs.append((R_SHADDA0, where))
        if n_sh and vs and marks.index(vs[0]) < marks.index(SHADDA):
            errs.append((R_ORDER, where))
        t = [m for m in vs if m in TANWIN]
        if t and k != letters[-1]:
            tail = "".join(clusters[j][0] for j in letters if j > k)
            if any(b in "»،؛[" for b, _ in clusters[k + 1:next(j for j in letters if j > k)]):
                continue   # «عدو»وقد»، «بخير،ثم»: سقطت المسافة بعد العلامة، فالكلمة منتهية عندها
            if not _tanwin_tail_ok(t[0], tail, bare):
                errs.append((R_TANWIN, where))
    return errs


def check(text, vowelled):
    """يقارن النص المشكول بالنص الأصلي. يعيد قائمة [(السبب، التفصيل)]؛ الفارغة تعني القبول."""
    errs = []
    plain = strip_vowels(vowelled)
    if plain != text:
        a, b = text.split(), plain.split()
        if len(a) != len(b):
            errs.append((R_WORDS, f"{len(a)} ← {len(b)}"))
        else:
            diff = [k for k, (x, y) in enumerate(zip(a, b)) if x != y]
            if diff:
                k = diff[0]
                errs.append((R_LETTERS, f"كلمة {k}: «{a[k]}» ← «{b[k]}» ({len(diff)} كلمة مختلفة)"))
            else:
                errs.append((R_SPACE, "المسافات أو الأسطر"))
    for k, w in enumerate(vowelled.split()):
        errs.extend(check_word(w, k))
    return errs


def load_release(release, cols=None):
    """{id: text} من build/release/jsonl/<col>.jsonl.gz (نسخة الإصدار بلا حركات)."""
    out = {}
    for col in cols or COLLECTIONS:
        p = Path(release) / "jsonl" / f"{col}.jsonl.gz"
        if not p.exists():
            sys.exit(f"خطأ: {p} غير موجود (ابنِ الإصدار بـ make release أو فكّ حزمة v0.1.0 فيه)")
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                out[r["id"]] = (col, r["text"] or "")
    return out


def check_record(rec, texts):
    if rec.get("id") not in texts:
        return [(R_ID, str(rec.get("id")))]
    _, text = texts[rec["id"]]
    if rec.get("text_sha256") != sha256_text(text):
        return [(R_SHA, rec["id"])]
    return check(text, rec.get("text_vowelled") or "")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", help="ملفات vowels/<key>.jsonl")
    ap.add_argument("--all", action="store_true", help="فحص الأساس على text في كل كتب الإصدار")
    ap.add_argument("--release", default=str(ROOT / "build" / "release"))
    ap.add_argument("--only", nargs="*", help="كتب بعينها")
    ap.add_argument("--out", help="ملف JSONL للمرفوض")
    args = ap.parse_args()
    if not args.files and not args.all:
        ap.error("أعطِ ملف تشكيل أو --all")
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass

    texts = load_release(args.release, args.only)
    total, rejected, reasons, per_col = 0, [], Counter(), Counter()

    def run(rec, col):
        nonlocal total
        total += 1
        errs = check_record(rec, texts)
        if errs:
            rejected.append({"id": rec.get("id"), "errors": [{"reason": r, "detail": d} for r, d in errs]})
            per_col[col] += 1
            for r, _ in errs:
                reasons[r] += 1

    if args.all:
        for rid, (col, text) in texts.items():
            if HARAKAT.search(text):
                rejected.append({"id": rid, "errors": [{"reason": "harakat_in_release", "detail": ""}]})
                per_col[col] += 1
                reasons["harakat_in_release"] += 1
            run({"id": rid, "text_sha256": sha256_text(text), "text_vowelled": text}, col)
    for fp in args.files:
        with open(fp, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    run(rec, texts.get(rec.get("id"), ("?", ""))[0])

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            for r in rejected:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    n_cols = len({c for c, _ in texts.values()})
    print(f"فُحص {total:,} سجلًّا من {n_cols} كتابًا؛ المرفوض {len(rejected):,}")
    for r, n in reasons.most_common():
        print(f"  {r}: {n:,}")
    for c, n in per_col.most_common():
        print(f"  [{c}] {n:,}")
    for r in rejected[:10]:
        print(f"  {r['id']}: {r['errors'][0]['reason']} — {r['errors'][0]['detail']}")
    sys.exit(1 if rejected else 0)


if __name__ == "__main__":
    main()
