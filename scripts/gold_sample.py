"""يختار العينة الذهبية للتشكيل (المرحلة 2 من Docs/tashkeel-plan.md، القسم 7).

الاستعمال:
    python -I scripts/gold_sample.py                 # يكتب vowels/gold/sample.jsonl
    python -I scripts/gold_sample.py --release DIR --out FILE --seed S

- 500 حديث: الكتب الستة، ومصنَّفا عبد الرزاق وابن أبي شيبة، ومسند البزار (الحصص في QUOTA).
- في كل كتاب ثلاث فئات بعدد الكلمات: قصير (أقل من 30)، ومتوسط (30–119)، وطويل (120–250).
  ويُستبعد ما زاد على 250 كلمة، فتشكيله يدويًّا يستغرق وقتًا لا يقابله نفع في القياس.
- الاختيار حتمي: يُرتَّب كل حديث ببصمة sha256 للبذرة مع معرّفه، فلا يتغير بإعادة التشغيل.
- 100 للتطوير (dev) و400 للاختبار (test)، موزَّعة على الكتب بالنسبة نفسها.
  الاختبار لا يُفتح لتحسين التعليمات، ولا يُقاس عليه إلا عند القياس.
يقرأ نسخة الإصدار بلا حركات وحدها.
"""
import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

QUOTA = {
    "bukhari": 70, "muslim": 70, "abudawud": 50, "tirmidhi": 50, "nasai": 50, "ibnmajah": 50,
    "abdurrazzaq": 55, "ibnabishaybah": 55, "bazzar": 50,
}
BUCKETS = [("short", 1, 29, 0.3), ("medium", 30, 119, 0.5), ("long", 120, 250, 0.2)]
DEV_SHARE = 0.2


def key(seed, rid):
    return hashlib.sha256(f"{seed}:{rid}".encode("utf-8")).hexdigest()


def sha256_text(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def pick(records, n, seed):
    """يختار n سجلًّا من كتاب واحد موزَّعة على الفئات."""
    chosen = []
    counts = [round(n * share) for *_, share in BUCKETS]
    counts[1] += n - sum(counts)
    for (name, lo, hi, _), c in zip(BUCKETS, counts):
        pool = [r for r in records if lo <= r["words"] <= hi]
        pool.sort(key=lambda r: key(seed, r["id"]))
        for r in pool[:c]:
            chosen.append(dict(r, bucket=name))
    return chosen


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--release", default=str(ROOT / "build" / "release"))
    ap.add_argument("--out", default=str(ROOT / "vowels" / "gold" / "sample.jsonl"))
    ap.add_argument("--seed", default="gold-v1")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass

    sample = []
    for col, n in QUOTA.items():
        p = Path(args.release) / "jsonl" / f"{col}.jsonl.gz"
        if not p.exists():
            sys.exit(f"خطأ: {p} غير موجود (ابنِ الإصدار بـ make release)")
        recs = []
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                text = r.get("text") or ""
                recs.append({"id": r["id"], "collection": col, "words": len(text.split()), "text": text})
        part = pick(recs, n, args.seed)
        part.sort(key=lambda r: key(args.seed + ":split", r["id"]))
        n_dev = round(len(part) * DEV_SHARE)
        for k, r in enumerate(part):
            r["split"] = "dev" if k < n_dev else "test"
        sample.extend(part)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for r in sample:
            row = {"id": r["id"], "collection": r["collection"], "split": r["split"], "bucket": r["bucket"],
                   "words": r["words"], "text_sha256": sha256_text(r["text"]), "text": r["text"]}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    dev = sum(r["split"] == "dev" for r in sample)
    words = sum(r["words"] for r in sample)
    print(f"{len(sample)} حديثًا ({dev} تطوير، {len(sample) - dev} اختبار)، {words:,} كلمة ← {out}")


if __name__ == "__main__":
    main()
