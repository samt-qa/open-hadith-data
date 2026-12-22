"""يقارن ملف تشكيل بتشكيل الطبعة الأساس كلمةً كلمة، لكشف المواضع المشكوك فيها (داخليًّا فقط).

الاستعمال:
    python -I scripts/vowels_compare.py vowels/gold/claude-draft.jsonl         # يكتب work/edition-diff.jsonl
    python -I scripts/vowels_compare.py FILE --out work/x.jsonl

قرار المالك (2026-12-22): يُستعمل تشكيل الطبعة لكشف المواضع المختلفة فقط. لا يُنقل منه شيء آليًّا،
ويُحسم كل موضع بالنحو والرواية وكتب الضبط. الناتج في work/ (خارج git)، لأن فيه تشكيل الطبعة.

ما يُعدّ فرقًا: حرف عليه حركة في الطرفين والحركتان مختلفتان، أو شدة في أحدهما دون الآخر
والحرف محرَّك في الطرفين. ولا يُعدّ فرقًا:
- السكون وغيابه (اختلاف اصطلاح)؛
- حرف لا حركة عليه في الطبعة؛
- تنوين الفتح على الألف في الطبعة («كتاباً») مقابل تنوينه على ما قبلها («كتابًا»)؛
- ما بين ﴿ ﴾ (منقول من المصحف).
كل فرق يُصنَّف: final (آخر الكلمة: إعراب غالبًا) أو internal (بنية الكلمة: ضبط أو صيغة).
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
from hadith_ids import load  # noqa: E402
from vowels_check import ALLOWED, SHADDA, SUKUN, canonical, is_letter, is_mark  # noqa: E402

FATHATAN = "\u064b"


def letters(word):
    """[(حرف، مجموعة العلامات المسموحة)] لحروف الكلمة العربية وحدها."""
    out = []
    for c in word:
        if is_mark(c):
            if out:
                out[-1][1].add(c)
        else:
            out.append([c, set()])
    res = [(c, {m for m in ms if m in ALLOWED}) for c, ms in out if is_letter(c)]
    # تنوين الفتح على الألف الأخيرة (أو الألف المقصورة) يُنقل إلى ما قبلها
    if len(res) >= 2 and res[-1][0] in "اى" and FATHATAN in res[-1][1]:
        res[-2][1].add(FATHATAN)
        res[-1][1].discard(FATHATAN)
    return res


def vowel(ms):
    v = ms - {SHADDA, SUKUN}
    return v.pop() if len(v) == 1 else (None if not v else "?")


def compare_word(mine, ed):
    """يعيد [(موضع الحرف، هل هو آخر حرف)] للحروف المختلفة، أو None إن تعذّرت المقارنة."""
    a, b = letters(mine), letters(ed)
    if [c for c, _ in a] != [c for c, _ in b]:
        return None
    diffs = []
    for k, ((_, ma), (_, mb)) in enumerate(zip(a, b)):
        va, vb = vowel(ma), vowel(mb)
        if va is None or vb is None:
            continue
        if va != vb or ((SHADDA in ma) != (SHADDA in mb)):
            diffs.append((k, k == len(a) - 1))
    return diffs


def mask_quran(s):
    return re.sub(r"﴿[^﴾]*﴾", lambda m: " ".join("\0" for _ in m.group(0).split()), s)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--out", default=str(ROOT / "work" / "edition-diff.jsonl"))
    args = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass

    recs = [json.loads(line) for line in open(args.file, encoding="utf-8") if line.strip()]
    by_col = {}
    for r in recs:
        by_col.setdefault(r["id"].split(":")[0], []).append(r)

    stats, out = Counter(), []
    for col, rs in by_col.items():
        base = {b["id"]: b for b in load(col) if b.get("id")}
        for r in rs:
            ed = canonical((base.get(r["id"]) or {}).get("text") or "")
            mine_w = mask_quran(r["text_vowelled"]).split()
            ed_w = mask_quran(ed).split()
            row = {"id": r["id"], "diffs": []}
            if strip_vowels(ed).split() != strip_vowels(r["text_vowelled"]).split() or len(mine_w) != len(ed_w):
                stats["records_unaligned"] += 1
                row["unaligned"] = True
                out.append(row)
                continue
            stats["records"] += 1
            for i, (mw, ew) in enumerate(zip(mine_w, ed_w)):
                if "\0" in mw:
                    continue
                d = compare_word(mw, ew)
                if d is None:
                    continue
                stats["words"] += 1
                if d:
                    eb = letters(ew)
                    if any(vowel(eb[k][1]) == "?" for k, _ in d):
                        kind = "edition_malformed"  # حركتان على حرف في الطبعة: خطأ طباعي فيها
                    else:
                        kind = "final" if all(last for _, last in d) else "internal"
                    stats[kind] += 1
                    row["diffs"].append({"i": i, "mine": mw, "edition": ew, "kind": kind})
            stats["words_vowelled_in_edition"] += sum(1 for w in ed_w if any(is_mark(c) for c in w))
            out.append(row)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        for row in out:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    n = stats["final"] + stats["internal"] + stats["edition_malformed"]
    print(f"سجلات: {stats['records']} (لم تتطابق حروفها: {stats['records_unaligned']})؛ "
          f"كلمات قورنت: {stats['words']:,}؛ مختلفة: {n:,} "
          f"(آخر الكلمة {stats["final"]:,}، داخلها {stats["internal"]:,}، خطأ في الطبعة {stats["edition_malformed"]:,}) ← {args.out}")


if __name__ == "__main__":
    main()
