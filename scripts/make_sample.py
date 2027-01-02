"""عيّنة صغيرة من الإصدار في samples/sample.jsonl: أول حديث له متن من كل كتاب، وأحاديث مختارة.

    python -I scripts/make_sample.py build/release-0.13.0

السجلات منقولة كما هي من ملفات jsonl/ في الإصدار، بلا تغيير.
"""
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "samples" / "sample.jsonl"
# مسلم 728 في ترقيم عبد الباقي، وحديث ضعّفه الألباني، وحديث فيه أكثر من حكم
PICK = {"muslim:101.7", "abudawud:3", "tirmidhi:3"}


def main(release):
    release = Path(release)
    order = json.loads((release / "manifest.json").read_text(encoding="utf-8"))["editions"]
    out = []
    for c in order:
        first = True
        with gzip.open(release / "jsonl" / f"{c}.jsonl.gz", "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if (first and r.get("matn")) or r["id"] in PICK:
                    out.append(line.rstrip("\n"))
                    first = first and not r.get("matn")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(("\n".join(out) + "\n").encode("utf-8"))
    print(len(out), "سجل،", OUT.stat().st_size // 1024, "كيلوبايت")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])
