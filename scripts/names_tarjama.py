"""يحوّل تراجم «تقريب التهذيب» لابن حجر إلى حقول: الاسم والكنية والرتبة والطبقة والوفاة ورموز الكتب.

يُستورد من سكربت بناء المعجم، وتشغيله وحده يطبع إحصاء التغطية:
    python -I scripts/names_tarjama.py          (بعد scripts/names_link.py)

- زيادات المحقق بين المعكوفين [] تُحذف، فالباقي نص ابن حجر.
- المئات في الوفاة: يحذفها ابن حجر غالبًا ويدل عليها بالطبقة. فتُختار المئة التي تقع بها السنة في المدى
  الزمني للطبقة (SPAN)، و death_basis = "tabaqa". هذا استنتاج منا لا نص، وما صُرّح بمئاته basis = "text".
- ما لم يُستخرج يبقى null ولا يُخمَّن.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKS = re.compile("[\u064b-\u0652\u0670\u0640]")
BOOKS = {"خ": ["bukhari"], "خت": ["bukhari_taliq"], "بخ": ["adabmufrad"], "عخ": ["khalq_afal"], "ز": ["juz_qiraah"],
         "ر": ["juz_qiraah"], "ي": ["raf_yadayn"], "م": ["muslim"], "مق": ["muslim_muqaddimah"], "د": ["abudawud"],
         "مد": ["marasil_abudawud"], "صد": ["fadail_ansar"], "خد": ["nasikh"], "قد": ["qadar"], "ف": ["tafarrud"],
         "فد": ["tafarrud"], "ل": ["masail"], "كد": ["musnad_malik_abudawud"], "ت": ["tirmidhi"], "تم": ["shamail"],
         "س": ["nasai"], "عس": ["musnad_ali"], "سي": ["amal_yawm"], "ص": ["khasais_ali"], "كن": ["musnad_malik_nasai"],
         "ق": ["ibnmajah"], "فق": ["tafsir_ibnmajah"], "٤": ["abudawud", "tirmidhi", "nasai", "ibnmajah"],
         "ع": ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah"]}
BOOKS["4"] = BOOKS["٤"]
TAB = {"الأولى": 1, "الثانية": 2, "الثالثة": 3, "الرابعة": 4, "الخامسة": 5, "السادسة": 6, "السابعة": 7, "الثامنة": 8,
       "التاسعة": 9, "العاشرة": 10, "الحادية عشرة": 11, "الحادية عشر": 11, "الثانية عشرة": 12, "الثانية عشر": 12}
UNIT = {"واحدة": 1, "إحدى": 1, "احدى": 1, "إحدي": 1, "اثنتين": 2, "اثنتي": 2, "اثنين": 2, "ثنتين": 2, "ثلاث": 3, "أربع": 4, "خمس": 5, "ست": 6, "سبع": 7,
        "ثمان": 8, "ثماني": 8, "تسع": 9, "عشر": 10}
TEN = {"عشرة": 10, "عشر": 10, "عشرين": 20, "ثلاثين": 30, "أربعين": 40, "خمسين": 50, "ستين": 60, "سبعين": 70, "ثمانين": 80, "تسعين": 90}
HUND = {"مائة": 100, "مئة": 100, "المائة": 100, "ومائة": 100, "مائتين": 200, "المائتين": 200, "ومائتين": 200, "مئتين": 200,
        "ثلاثمائة": 300, "ثلاث مائة": 300}
# الرتبة: أول عبارة منها في الترجمة. الأطول أولًا
GRADE = ["ثقه", "ثقة ثبت", "ثقة حافظ", "ثقة متقن", "ثقة إمام", "ثقة", "ثبت", "متقن", "حافظ", "صدوق", "لا بأس به", "ليس به بأس",
         "مقبولة?", "مستورة?", "مجهولة? الحال", "مجهولة?", "لا (?:يعرف|تعرف|يعرفان)", "لين الحديث", "فيه لين", "لين", "ضعيف", "متروك", "واه", "ساقط",
         "كذاب", "كذبوه", "كذبه", "متهم", "يضع", "سيء الحفظ", "فيه ضعف"]
# ما يقوم مقام الرتبة إن لم تُذكر واحدة منها: عبارة أخرى لابن حجر (الزهري: «الفقيه الحافظ متفق على جلالته وإتقانه»)،
# أو توثيق غيره أو تضعيفه إن اكتفى به («وثقه النسائي»). ولا يُؤخذ ما عُلّق على شرط («وإلا فمجهول»).
GRADE2 = re.compile(r"(?<![\u0621-\u064a])(?:الفقيه الحافظ متفق على|إمام دار الهجرة|جبل الحفظ|المجدد لأمر الدين|أحد (?:الأئمة|الحفاظ|الحفاط|العلماء الأثبات|"
                    r"الفقهاء السبعة)|الحافظ صاحب السنن|فقيه مشهور|(?:منكر|صالح|مستقيم) الحديث|ليس بالقوي|ليس بمشهور|غير مشهور|ما به بأس|"
                    r"لا بأس بحديثه|(?:زاهد|عابد)(?![\u0621-\u064a])|علامة أخباريا|داعية إلى بدعته|و?وثق(?:ه|ها) (?!من )|ضعف(?:ه|ها) |ضعفوه|تركوه|تركه |تكلموا فيه|تكلم فيه|"
                    r"رمي بالوضع|رموه بالوضع|رماه ابن معين بالكذب|اتفق النقاد على تكذيبه|نسبه أبو حاتم إلى الكذب)")
SAHABI = re.compile(r"صحابي|صحابية|الصحابي|(?:له|لها|لأبيه ولجده|لهما) صحبة|أم المؤمنين|أمير المؤمنين|أحد العشرة|"
                    r"من (?:كبار|فضلاء|صغار|مشاهير) الصحابة|زوج النبي|بنت رسول الله|بنت النبي|سبط رسول الله|شاعر رسول الله|سيد القراء|"
                    r"من أهل بدر|أول مشاهده|"
                    r"له ولأبيه صحبة|أحد النقباء|بدري|"
                    # ما دلّت عليه الترجمة بغير لفظ «صحابي» (مراجعة 2026-12-26)
                    r"المكثرين من الصحابة|آخر من مات من الصحابة|(?:له|لها) (?:ولأبويه|ولابنه|ولأبيه ولجده) صحب[ةه]|ثم أسلم وصحب|"
                    r"ابن عم رسول الله|عم النبي|خليفة رسول الله|ربيبة النبي|حاضنة النبي|مولى رسول الله ﷺ|مولى النبي ﷺ|أول وافد على النبي|"
                    r"أول مولود في الإسلام|قدماء المهاجرين|من مسلمة الفتح|أحد السابقين|تأخر إسلامه|فسماه النبي ﷺ عبد الله مشهور|"
                    r"وهو صغير على النبي|"
                    r"خادم رسول الله|شهد (?:بدرا|أحدا|الحديبية|بيعة)|من السابقين|أسلم (?:يوم|عام|قبل|قديما)")


# مدى الوفيات في كل طبقة (تقريبي، أضيق من مئة سنة فلا يحتمل إلا مئة واحدة)
SPAN = {1: (1, 100), 2: (30, 110), 3: (71, 150), 4: (70, 160), 5: (85, 165), 6: (105, 175), 7: (125, 199), 8: (150, 215),
        9: (175, 240), 10: (200, 270), 11: (215, 290), 12: (240, 310)}


def clean(t):
    t = MARKS.sub("", re.sub(r"\[[^\]]*\]", " ", re.sub("<[^>]+>", "", t)))
    t = " ".join(t.split())
    return re.sub(r"(?<= )(ال[\u0621-\u064a]+ع|عشر|ثق)ه(?= )", r"\1ة", t) if re.search(r" (الرابعه|السابعه|عشره|ثقه) ", t) else t


def number(words):
    """سنة من كلمات بعد «سنة». يعيد (العدد، هل ذُكرت المئات) أو None."""
    tot, hund, seen, k = 0, False, False, 0
    while k < len(words):
        raw = words[k].strip("،.()")
        w = raw[1:] if raw.startswith("و") and raw[1:] in {**UNIT, **TEN, **HUND} else raw
        if k and w == raw and w not in ("عشرة", "عشر", "مائة") and seen and w in {**UNIT, **TEN}:
            break
        if w in HUND:
            if seen and not hund or not seen:
                tot += HUND[w]
            hund = seen = True
        elif w in TEN and not (w == "عشر" and not seen):
            tot += TEN[w]
            seen = True
        elif w in UNIT:
            tot += UNIT[w]
            seen = True
        else:
            break
        k += 1
    return (tot, hund) if seen else None


def parse(text, sym):
    t = clean(text)
    out = {"taqrib_text": t, "taqrib_symbols": sym, "collections": sorted({b for s in sym for b in BOOKS.get(s, [])}),
           "kunya": None, "sahabi": False, "ruya": False, "mukhadram": False, "grade": None, "tabaqa": None, "death_year": None, "death_basis": None,
           "death_uncertain": False, "death_conflict": False}
    m = re.search(r"(?:من|رأس|رؤوس|وهو من) (?:كبار |صغار |أواخر |رؤوس |رؤس |قدماء |أوساط |الطبقة )?(?:الطبقة )?(الحادية عشرة?|الثانية عشرة?|الأولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|"
                  r"الثامنة|التاسعة|العاشرة)", t)
    if m:
        out["tabaqa"] = TAB[m.group(1)]
    out["sahabi"] = bool(SAHABI.search(t)) and out["tabaqa"] is None
    out["ruya"] = "له رؤية" in t or "لها رؤية" in t
    out["mukhadram"] = "مخضرم" in t
    best = None
    for g in GRADE:
        m2 = re.search(r"(?<![\u0621-\u064a])" + g + r"(?![\u0621-\u064a])", t)
        # توثيق منقول عن غيره («وقال العجلي تابعي ثقة»)؛ لا «يقال» ولا النسبة («أسلم العجلي بصري ثقة»)
        if m2 and re.search(r"(?<![\u0621-\u064a])(?:و?قال|ثقات|و?ذكره|عن أحمد)(?: [^ ]+){0,3} $", t[:m2.start()]):
            continue
        if m2 and (best is None or m2.start() < best[0]):
            best = (m2.start(), g)
    if not best and out["tabaqa"]:
        m2 = GRADE2.search(t)
        if m2:
            best = (m2.start() + (t[m2.start()] == "و" and t[m2.start() + 1] == "و"), m2.group(0))  # «ووثقه» ← «وثقه»
    if best and not out["sahabi"]:
        # العبارة كاملة كما كتبها ابن حجر، إلى ذكر الطبقة أو الوفاة
        end = min([x.start() for x in (re.search(r" من (?:كبار |صغار |أواخر |رؤوس |رؤس )?ال[\u0621-\u064a]+(?:ة|ى)(?: |$)", t[best[0]:]),
                                       re.search(r" (?:مات|ومات|وله|قتل|استشهد|حتى قال)(?: |$)", t[best[0]:])) if x] or [len(t) - best[0]])
        g = t[best[0]:best[0] + end].split()
        while g and (g[-1] in BOOKS or g[-1] in ("وهو", "وهي")):
            g.pop()
        out["grade"] = " ".join(g)
    head = t[:best[0]] if best else t[:160]
    k = re.search(r"(?<!قال )(?<!وثقه )(?<!ضعفه )(?<!ذكر )(?<!عرف )(?<![\u0621-\u064a])(أبو|أبا|أم) (?!المؤمنين)(عبد (?!الله|الر|ال)|عبد [\u0621-\u064a]+|[\u0621-\u064a]+)", head)
    if k and "ابن " + k.group(0) not in t:
        out["kunya"] = ("أبو" if k.group(1) == "أبا" else k.group(1)) + " " + k.group(2).strip()
    dg = re.search(r"(?<![\u0621-\u064a])مات(?:ت)? سنة ([٠-٩]{2,3})", t)
    if dg:
        out["death_year"], out["death_basis"] = int(dg.group(1)), "text"
        if out["death_year"] < 100 and out["tabaqa"]:
            lo, hi = SPAN[out["tabaqa"]]
            y = next((out["death_year"] + c for c in (0, 100, 200) if lo <= out["death_year"] + c <= hi), None)
            out["death_year"], out["death_basis"] = y, "tabaqa" if y else None
    d = None if dg else re.search(r"(?<![\u0621-\u064a])(?:مات|ماتت|توفي|توفيت|قتل|استشهد|واستشهد|ومات)(?! النبي| رسول)[^.]*?(?<![\u0621-\u064a])سنة (?!واحدة )((?:[\u0621-\u064a]+ ?){1,5})", t)  # «وماتا في سنة واحدة» ليس تاريخًا
    if d:
        between = t[d.start():d.start(1)]
        ws = d.group(1).split()
        n = number(ws)
        # «ثلاث أو أربع وسبعين»: العقد مشترك بين الآحاد
        tail = t[d.start(1):].split()[:9]
        if n and n[0] < 10 and not n[1] and any(x in ("أو", "وقيل", "ويقال") for x in tail[1:3]):
            rest = [x.strip("،.") for x in tail[2:]]
            stop = next((k for k, x in enumerate(rest) if x in ("وله", "خ", "ع", "وهو")), len(rest))
            ten = next((TEN[x[1:]] for x in rest[:stop] if x[:1] == "و" and x[1:] in TEN), 0)
            hun = next((HUND[x[1:]] for x in rest[:stop] if x[:1] == "و" and x[1:] in HUND), 0)
            n = (n[0] + ten + hun, bool(hun)) if ten or hun else None
        if n and len(between.split()) <= 9:
            y, h = n
            basis = "text" if h else None
            if not h and out["tabaqa"]:
                lo, hi = SPAN[out["tabaqa"]]
                y = next((y + c for c in (0, 100, 200) if lo <= y + c <= hi), None)
                basis = "tabaqa" if y else None
            elif not h and (out["sahabi"] or out["ruya"] or out["mukhadram"]):
                basis = "sahabi"
            if basis:
                out["death_year"], out["death_basis"] = y, basis
            tail = t[d.start():d.end() + 60]
            if out["death_year"] and out["tabaqa"]:  # نص صريح يخالف الطبقة: خطأ طباعة محتمل، يُعلَّم ولا يُصحَّح
                lo, hi = SPAN[out["tabaqa"]]
                out["death_conflict"] = not lo <= out["death_year"] <= hi
            out["death_uncertain"] = bool(re.search(r"وقيل|أو |ويقال|بعد|قبل|نحو|حدود|بضع|على الصحيح|تقريبا", tail))
    return out


if __name__ == "__main__":
    import collections
    import random
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    T = [json.loads(x) for x in (ROOT / "work/names/taqrib.jsonl").open(encoding="utf-8")]
    B = [t for t in T if {"خ", "ع", "خت"} & set(t["sym"])]
    R = [(t, parse(t["text"], t["sym"])) for t in B]
    c = collections.Counter()
    for t, p in R:
        for f in ("kunya", "tabaqa", "death_year", "grade"):
            c[f] += p[f] is not None
        c["sahabi"] += p["sahabi"]
        c["لا رتبة ولا صحبة"] += p["grade"] is None and not p["sahabi"]
        c["لا طبقة ولا صحبة"] += p["tabaqa"] is None and not p["sahabi"]
        c["مات بلا سنة"] += "مات" in t["text"] and p["death_year"] is None
    print(len(B), dict(c))
    random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    for t, p in random.sample(R, 22):
        print(p["taqrib_text"], "\n   =>", {k: v for k, v in p.items() if k not in ("taqrib_text", "collections", "taqrib_symbols")})
    print("--- بلا طبقة ولا صحبة")
    for t, p in [x for x in R if x[1]["tabaqa"] is None and not x[1]["sahabi"]][:25]:
        print(t["no"], p["taqrib_text"][:200])
    print("--- بلا رتبة ولا صحبة")
    for t, p in [x for x in R if x[1]["grade"] is None and not x[1]["sahabi"]][:25]:
        print(t["no"], p["taqrib_text"][:200])
