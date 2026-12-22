"""يبني ملفَّي المراجعة vowels/gold/{dev,test}-review.md من مسودة العينة الذهبية.

الاستعمال: python -I scripts/gold_review.py
"""
import json
from pathlib import Path

GOLD = Path(__file__).resolve().parent.parent / "vowels" / "gold"
TITLES = {"dev": "أحاديث التطوير", "test": "أحاديث الاختبار"}
DECISION = {"ours": "أُبقي تشكيلنا", "both": "الوجهان جائزان", "changed": "عُدّل تشكيلنا"}


def read(name):
    with open(GOLD / name, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    split = {r["id"]: r["split"] for r in read("sample.jsonl")}
    recs = read("claude-draft.jsonl")
    for sp, title in TITLES.items():
        part = [r for r in recs if split[r["id"]] == sp]
        unresolved = [r["id"] for r in part if r["status"] == "unresolved"]
        out = [f"# العينة الذهبية: {title} ({len(part)})، مسودة للمراجعة", "",
               "شكّلها Claude (claude-opus-5-5) دون النظر في تشكيل أي طبعة، ثم قورنت بتشكيل الطبعة الأساس"
               " لكشف المواضع المختلفة، وحُسم كل موضع على حدة. لم يراجعها إنسان بعد.", "",
               f"- المواضع المعلَّمة: {sum(len(r['words_flagged']) for r in part)}.",
               f"- المواضع المحسومة بعد المقارنة: {sum(len(r.get('adjudicated', [])) for r in part)}.",
               f"- غير المحسوم (unresolved): {'، '.join(unresolved) or 'لا شيء'}.",
               "- الآيات منقولة من المصحف (تنزيل، رواية حفص)، ومواضعها مذكورة تحت كل حديث.", ""]
        col = None
        for r in part:
            c = r["id"].split(":")[0]
            if c != col:
                out += [f"# {c}", ""]
                col = c
            out += [f"## {r['id']}" + (" (unresolved)" if r["status"] == "unresolved" else ""), "",
                    r["text_vowelled"].replace("\n", "  \n"), ""]
            items = [f"- **{w['word']}**: {w['reason']}" for w in r["words_flagged"]]
            for a in r.get("adjudicated", []):
                alt = f"؛ الوجه الآخر: {a['alternative']}" if a["alternative"] else ""
                items.append(f"- {DECISION[a['decision']]}: **{a['word']}**{alt}. {a['reason']}")
            if r.get("quran"):
                items.append(f"- المصحف: {r['quran']}")
            if items:
                out += items + [""]
        with open(GOLD / f"{sp}-review.md", "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(out))


if __name__ == "__main__":
    main()
