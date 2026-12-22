"""يبني من مسودة العينة الذهبية ملفَّي المراجعة vowels/gold/{dev,test}-review.md،
وقائمة المواضع التي يُشك في حروفها vowels/gold/text-suspects.md (القرار فيها للمالك).

الاستعمال: python -I scripts/gold_review.py
"""
import json
from pathlib import Path

GOLD = Path(__file__).resolve().parent.parent / "vowels" / "gold"
TITLES = {"dev": "أحاديث التطوير", "test": "أحاديث الاختبار"}
EVIDENCE = {"book": "كتاب شرح", "web": "الشبكة", "database": "رواية موازية", "witness": "نسخة أخرى",
            "grammar": "النحو والسياق", "memory": "من الذاكرة، بلا مرجع مفتوح"}
DECISION = {"ours": "أُبقي تشكيلنا", "both": "الوجهان جائزان", "changed": "عُدّل تشكيلنا"}


def read(name):
    with open(GOLD / name, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def basis(x):
    src = x.get("source") or (f"{x['source_unverified']}، لم يُتحقق منه" if x.get("source_unverified") else "")
    return f"[{EVIDENCE[x['evidence']]}{': ' + src if src else ''}]"


def suspects(recs):
    rows = [(r["id"], x) for r in recs for x in r.get("text_suspect", [])]
    out = [f"# مواضع يُشك في حروفها ({len(rows)})", "",
           "وُجدت أثناء مراجعة تشكيل العينة الذهبية. لا يُصحَّح منها شيء إلا بموافقة المالك.", "",
           f"- صُحِّح منها: {sum(bool(x.get('fixed')) for _, x in rows)}، والسجل في Docs/changes/.",
           f"- بقي كما هو: {sum(not x.get('fixed') for _, x in rows)}.", "",
           "| الحديث | في نصنا قبل التصحيح | المقترح | السبب | الدليل | الحالة |", "|---|---|---|---|---|---|"]
    for i, x in rows:
        cells = [i, x["word"], x.get("suggested_text") or "", x["reason"], basis(x),
                 f"صُحِّح {x['fixed']}" if x.get("fixed") else "لم يُغيَّر"]
        out.append("| " + " | ".join(c.replace("|", "،").replace("\n", " ") for c in cells) + " |")
    with open(GOLD / "text-suspects.md", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


def main():
    split = {r["id"]: r["split"] for r in read("sample.jsonl")}
    recs = read("claude-draft.jsonl")
    suspects(recs)
    for sp, title in TITLES.items():
        part = [r for r in recs if split[r["id"]] == sp]
        unresolved = [r["id"] for r in part if r["status"] == "unresolved"]
        out = [f"# العينة الذهبية: {title} ({len(part)})، مسودة للمراجعة", "",
               "شكّلها Claude (claude-opus-5-5) دون النظر في تشكيل أي طبعة، ثم قورنت بتشكيل الطبعة الأساس"
               " لكشف المواضع المختلفة، ثم رُوجعت المواضع المعلَّمة بالنسخ الأخرى والروايات الموازية وكتب الشروح. راجعها Claude، ولم يراجعها إنسان بعد.", "",
               f"- المواضع التي عُلّمت ثم رُوجعت: {sum(len(r.get('reviewed', [])) for r in part)}.",
               f"- مواضع يُشك في حروفها ولم تُصحَّح: {sum(not x.get('fixed') for r in part for x in r.get('text_suspect', []))} (القائمة في text-suspects.md).",
               f"- مواضع لم تُحسم: {sum(len(r['words_flagged']) for r in part)}.",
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
            items = [f"- لم يُحسم: **{w['word']}**: {w['reason']}" for w in r["words_flagged"]]
            for x in r.get("text_suspect", []):
                head = f"صُحِّحت حروفه {x['fixed']}، وكان" if x.get("fixed") else "الحروف مشكوك فيها"
                items.append(f"- {head}: **{x['word']}**؛ المقترح: {x.get('suggested_text') or 'لا مقترح'}. {x['reason']} {basis(x)}")
            for x in r.get("reviewed", []):
                alt = f"؛ الوجه الآخر: {x['alternative']}" if x["alternative"] else ""
                items.append(f"- {DECISION[x['decision']]}: **{x['word']}**{alt}. {x['reason']} {basis(x)}")
            for a in r.get("adjudicated", []):
                if a.get("superseded"):
                    continue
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
