"""يقيس تشكيل النماذج على أحاديث العينة (المرحلة 3 من Docs/tashkeel-plan.md).

الاستعمال:
    python -X utf8 -I scripts/vowels_bakeoff.py vowels/bakeoff vowels/bakeoff/key.json --models opus sonnet haiku \\
        --verdicts vowels/bakeoff/verdicts.json

DIR/<model>/out-*.txt: ناتج كل نموذج، بأسطر «### رقم» وتحتها النص. وKEY.json: الرقم ← معرّف الحديث.
المرجع vowels/gold/claude-draft.jsonl. ويكتب work/bakeoff-diffs.json: كل موضع خالف فيه نموذجٌ المرجع.

ما يُعدّ خطأ في الكلمة: حرف تغيّر، أو حركة تخالف المرجع، أو شدة في أحدهما، أو حركة ناقصة.
ولا يُعدّ: السكون وغيابه، وما بين ﴿ ﴾ (تُنقل الآيات من المصحف)، والوجه الآخر الذي سُجّل في المرجع أنه جائز.
ومع --verdicts تُستثنى المواضع التي حُكم فيها بأن وجه النموذج صحيح أيضًا أو أن المرجع هو المخطئ.
"""
import argparse
import difflib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from export_release import strip_vowels  # noqa: E402
from vowels_check import SHADDA, canonical, check_word, is_letter  # noqa: E402
from vowels_compare import letters, mask_quran, vowel  # noqa: E402

GOLD = ROOT / "vowels" / "gold" / "claude-draft.jsonl"
KINDS = ("letters", "missing", "final", "internal")   # أخطاء
PUNCT = "punct"   # تغيّر الترقيم وحده: مخالفة تُصلَح آليًّا، ولا تُحسب خطأ تشكيل


def read_outputs(folder):
    out = {}
    for p in sorted(Path(folder).glob("out-*.txt")):
        for m in re.finditer(r"^### (\d+)[^\n]*\n(.*?)(?=^### \d|\Z)", p.read_text(encoding="utf-8"), re.S | re.M):
            out[int(m.group(1))] = canonical(m.group(2).strip())
    return out


def word_error(ref, got):
    """نوع الخطأ في الكلمة، أو None. letters: حرف تغيّر، final: آخر الكلمة، internal: داخلها."""
    if strip_vowels(ref) != strip_vowels(got):
        same = re.sub(r"\W", "", strip_vowels(ref)) == re.sub(r"\W", "", strip_vowels(got))
        return (word_error(bare(ref), bare(got)) or PUNCT) if same and bare(ref) != ref else (PUNCT if same else "letters")
    a, b = letters(ref), letters(got)
    wrong, missing = [], False
    for k, ((_, ma), (_, mb)) in enumerate(zip(a, b)):
        va, vb = vowel(ma), vowel(mb)
        if va is None:
            continue   # سكون أو حرف مد في المرجع: تُفحص الزيادة أدناه
        if vb is None:
            missing = True
        elif va != vb or (SHADDA in ma) != (SHADDA in mb):
            wrong.append(k)
    for k, ((_, ma), (_, mb)) in enumerate(zip(a, b)):
        if vowel(ma) is None and vowel(mb) is not None:
            wrong.append(k)
    if wrong:
        return "final" if all(k == len(a) - 1 for k in wrong) else "internal"
    return "missing" if missing else None


def allowed_alternatives(rec):
    both = set()
    for r in (rec.get("reviewed") or []) + (rec.get("adjudicated") or []):
        if r.get("decision") == "both" and r.get("alternative"):
            both.add((bare(r["word"]), bare(r["alternative"])))
    return both


def bare(w):
    return re.sub(r"^\W+|[^\w\u064b-\u0652]+$", "", canonical(w))


def score(rec, got):
    """[(رقم الكلمة، المرجع، الناتج، نوع الخطأ أو None)] لكل كلمة عربية خارج الآيات."""
    ref_w = mask_quran(rec["text_vowelled"]).split()
    got_w = mask_quran(got).split()
    pairs = {}
    sm = difflib.SequenceMatcher(None, [strip_vowels(w) for w in ref_w], [strip_vowels(w) for w in got_w], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        for k in range(i2 - i1):
            pairs[i1 + k] = got_w[j1 + k] if j1 + k < j2 else ""
    both, rows = allowed_alternatives(rec), []
    for i, w in enumerate(ref_w):
        if "\0" in w or not any(is_letter(c) for c in w):
            continue
        g = pairs[i]
        e = word_error(w, g)
        if e and (bare(w), bare(g)) in both:
            e = None
        rows.append((i, w, g, e))
    return rows


def interval(per_hadith, n=2000):
    """مجال 95% بإعادة المعاينة على الأحاديث."""
    rnd, k, v = random.Random(1), len(per_hadith), []
    for _ in range(n):
        s = [per_hadith[rnd.randrange(k)] for _ in range(k)]
        v.append(sum(e for e, _ in s) / sum(w for _, w in s))
    v.sort()
    return v[int(n * .025)], v[int(n * .975)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir")
    ap.add_argument("key")
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--verdicts", help='JSON: {"id|i|الكلمة": {"verdict": "ok", "reason": "…"}}')
    args = ap.parse_args()
    sys.stdout.reconfigure(errors="replace")
    key = {int(k): v for k, v in json.load(open(args.key, encoding="utf-8")).items()}
    gold = {r["id"]: r for r in map(json.loads, open(GOLD, encoding="utf-8"))}
    verdicts = json.load(open(args.verdicts, encoding="utf-8")) if args.verdicts else {}
    diffs, wrong = {}, {}
    for m in args.models:
        got = read_outputs(Path(args.dir) / m)
        kinds, per, bad, struct = Counter(), [], set(), 0
        for n, rid in key.items():
            rows = score(gold[rid], got.get(n, ""))
            e = 0
            for i, w, g, kind in rows:
                struct += bool(check_word(g, i))
                if not kind:
                    continue
                if kind == PUNCT:
                    kinds[PUNCT] += 1
                    continue
                diffs.setdefault(f"{rid}|{i}", {"ref": w})[m] = g
                if verdicts.get(f"{rid}|{i}|{bare(g)}", {}).get("verdict") == "ok":
                    continue
                kinds[kind] += 1
                bad.add((rid, i, bare(g)))
                e += 1
            per.append((e, len(rows)))
        wrong[m] = bad
        errs, words = sum(e for e, _ in per), sum(w for _, w in per)
        lo, hi = interval(per)
        print(f"{m}: أحاديث {len(set(got) & set(key))}/{len(key)}؛ كلمات {words:,}؛ أخطاء {errs:,} = {errs / words:.2%} "
              f"(مجال 95%: {lo:.2%} إلى {hi:.2%})؛ أحاديث بلا خطأ {sum(1 for e, _ in per if not e)}؛ "
              + "، ".join(f"{k} {kinds[k]}" for k in KINDS) + f"؛ ترقيم تغيّر {kinds[PUNCT]}؛ كلمات مخالفة للبنية {struct}")
    ms = args.models
    for a in range(len(ms)):
        for b in range(a + 1, len(ms)):
            x, y = ms[a], ms[b]
            split = sum(1 for d in diffs.values() if bare(d.get(x, d["ref"])) != bare(d.get(y, d["ref"])))
            both = len(wrong[x] & wrong[y])
            print(f"{x} و{y}: اختلفا في {split} كلمة ({split / words:.2%}، تُحوَّل إلى التحكيم)؛ "
                  f"واتفقا على الخطأ نفسه في {both} ({both / (words - split):.2%} من المتفق عليه)")
    json.dump(diffs, open(ROOT / "work" / "bakeoff-diffs.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
