"""إحصاءات التشكيل لكل كتاب (المرحلة 1 من Docs/tashkeel-plan.md): تقدير حجم العمل قبل التشكيل.

الاستعمال:
    python -I scripts/vowels_stats.py                         # يقرأ build/release/ ويكتب reports/vowels-stats.md
    python -I scripts/vowels_stats.py --release DIR --out FILE

لكل كتاب: عدد الأحاديث، والكلمات، والكلمات الفريدة (كما كُتبت ومطبَّعة)، والرواة الفريدون
(بمعرّف narrators حيث وُجد)، ونسبة الجمل المتكررة.
- الكلمة: ما بين المسافات وفيه حرف عربي، بعد حذف علامات الترقيم من طرفيه.
- الجملة: ما بين علامات الترقيم، من 3 كلمات فأكثر، مطبَّعة بـ normalize من export_release.py.
  الجملة المتكررة: ما ورد في الكتاب نفسه مرتين فأكثر. والنسبة: مواضع المتكرر ÷ كل المواضع.
  وهي تقدير لما يُشكَّل مرة ويُطبَّق في مواضعه (القسم 4 والقسم 5 من الخطة).
يقرأ نسخة الإصدار بلا حركات وحدها، ولا يقرأ أي نسخة مشكولة.
"""
import argparse
import datetime
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from export_release import AR_NAMES, EXPECTED_TOTAL, normalize  # noqa: E402
from hadith_ids import COLLECTIONS  # noqa: E402

AR_LETTER = re.compile("[\u0621-\u064a\u0671-\u06d3]")
EDGE_PUNCT = re.compile(r"^[^\u0621-\u064a\u0671-\u06d3]+|[^\u0621-\u064a\u0671-\u06d3]+$")
SENT_SPLIT = re.compile(r"[.،,؛;:!?؟«»\"“”()\[\]{}﴿﴾<>\-–—…/\\|*]+")
MIN_SENT_WORDS = 3


def words(text):
    for tok in text.split():
        if AR_LETTER.search(tok):
            yield EDGE_PUNCT.sub("", tok)


def sentences(text):
    for seg in SENT_SPLIT.split(text):
        s = normalize(seg)
        if len(s.split()) >= MIN_SENT_WORDS:
            yield s


def collection_stats(records):
    st = {"hadith": 0, "words": 0, "with_narrators": 0}
    forms, norms, narr_ids, sents = set(), set(), set(), Counter()
    for r in records:
        st["hadith"] += 1
        text = r.get("text") or ""
        for w in words(text):
            st["words"] += 1
            forms.add(w)
            norms.add(normalize(w))
        if r.get("narrators"):
            st["with_narrators"] += 1
            narr_ids.update(n["id"] for n in r["narrators"])
        sents.update(sentences(text))
    total_s = sum(sents.values())
    rep_s = sum(n for n in sents.values() if n > 1)
    st.update(unique_forms=len(forms), unique_norm=len(norms), narrators=len(narr_ids),
              sentences=total_s, repeated=rep_s, ratio=(rep_s / total_s if total_s else 0.0))
    return st, forms, norms, narr_ids, sents


def read_jsonl_gz(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def pct(x):
    return f"{100 * x:.1f}%"


def render(rows, tot, top, date):
    L = [
        "# إحصاءات التشكيل (المرحلة 1)",
        "",
        f"المصدر: نسخة الإصدار بلا حركات · التاريخ: {date} · `scripts/vowels_stats.py`",
        "",
        "- **الكلمة:** ما بين المسافات وفيه حرف عربي، بعد حذف الترقيم من طرفيه.",
        "- **الفريدة مطبَّعة:** بعد توحيد الألف والياء والتاء المربوطة (`normalize`).",
        "- **الرواة:** معرّفات `narrators` الفريدة، و«—» للكتاب الذي لا تُوسَم فيه الرواة في المصدر.",
        f"- **الجمل المتكررة:** مقاطع بين علامات الترقيم من {MIN_SENT_WORDS} كلمات فأكثر وردت في الكتاب مرتين فأكثر،"
        " والنسبة مواضعها من كل المقاطع.",
        "",
        "| الكتاب | الأحاديث | الكلمات | الفريدة كما كُتبت | الفريدة مطبَّعة | الرواة الفريدون | الجمل المتكررة |",
        "|---|--:|--:|--:|--:|--:|--:|",
    ]
    for col, st in rows:
        narr = f"{st['narrators']:,}" if st["with_narrators"] else "—"
        L.append(f"| {AR_NAMES.get(col, col)} (`{col}`) | {st['hadith']:,} | {st['words']:,} | "
                 f"{st['unique_forms']:,} | {st['unique_norm']:,} | {narr} | {pct(st['ratio'])} |")
    L.append(f"| **المجموع** | **{tot['hadith']:,}** | **{tot['words']:,}** | **{tot['unique_forms']:,}** | "
             f"**{tot['unique_norm']:,}** | **{tot['narrators']:,}** | **{pct(tot['ratio'])}** |")
    L += [
        "",
        "في صف المجموع: الفريد فريد على الكتب كلها، ونسبة الجمل المتكررة على الكتب كلها مجتمعة.",
        "",
        f"## أكثر الجمل تكرارًا في الكتب كلها (أول {len(top)})",
        "",
        "| الجملة (مطبَّعة) | مرات ورودها |",
        "|---|--:|",
    ]
    L += [f"| {s} | {n:,} |" for s, n in top]
    if tot["hadith"] != EXPECTED_TOTAL:
        L += ["", f"تنبيه: مجموع الأحاديث {tot['hadith']:,} يخالف عدد الإصدار {EXPECTED_TOTAL:,}."]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release", default=str(ROOT / "build" / "release"))
    ap.add_argument("--out", default=str(ROOT / "reports" / "vowels-stats.md"))
    ap.add_argument("--only", nargs="*", help="كتب بعينها")
    ap.add_argument("--top", type=int, default=30)
    ap.add_argument("--date", help="YYYY-MM-DD (الافتراضي اليوم)")
    args = ap.parse_args()

    rows, all_forms, all_norms, all_narr, all_sents = [], set(), set(), set(), Counter()
    for col in args.only or COLLECTIONS:
        p = Path(args.release) / "jsonl" / f"{col}.jsonl.gz"
        if not p.exists():
            sys.exit(f"خطأ: {p} غير موجود (ابنِ الإصدار بـ make release أو فكّ حزمة v0.1.0 فيه)")
        st, forms, norms, narr, sents = collection_stats(read_jsonl_gz(p))
        rows.append((col, st))
        all_forms |= forms
        all_norms |= norms
        all_narr |= narr
        all_sents.update(sents)
        print(f"{col}: {st['hadith']:,} حديثًا، {st['words']:,} كلمة")
    total_s = sum(all_sents.values())
    tot = {
        "hadith": sum(st["hadith"] for _, st in rows), "words": sum(st["words"] for _, st in rows),
        "unique_forms": len(all_forms), "unique_norm": len(all_norms), "narrators": len(all_narr),
        "ratio": (sum(n for n in all_sents.values() if n > 1) / total_s) if total_s else 0.0,
    }
    date = args.date or datetime.date.today().isoformat()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(rows, tot, all_sents.most_common(args.top), date), encoding="utf-8")
    print(f"كُتب {out}")


if __name__ == "__main__":
    main()
