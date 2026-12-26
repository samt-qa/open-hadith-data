"""يربط الحديث الواحد بين الكتب: أيّ حديث في كتاب هو نفسه في كتاب آخر؟

الاستعمال:
    python -I scripts/parallels.py --books nine --eval      القياس على تخريج المحققين (داخلي)
    python -I scripts/parallels.py --books all              ->  build/parallels.jsonl

الطريقة:
1. المتن مطبَّع بلا حركات، يُقطَّع إلى ثلاثيات كلمات، ولكل ثلاثية وزن بندرتها في الكتب كلها.
2. المرشحان ما اشتركا في ثلاثيات نادرة. والدرجة: وزن المشترك إلى وزن أقصر المتنين (cover)، وإلى أطولهما (jac).
3. الصحابي: آخر من في السند، بقائمة أسماء وكنى. فالرابط ثلاثة أنواع:
   same     المتن نفسه والصحابي نفسه       -> هو الحديث نفسه في اصطلاح المحدثين
   shahid   المتن نفسه والصحابي مختلف       -> شاهد، ولا يدخل في «متفق عليه»
   unknown  المتن نفسه ولم يتعين الصحابي في أحدهما
لا يُنقل رقم من تخريج المحققين. يُستعمل للقياس فقط.
"""
import argparse
import collections
import json
import math
import multiprocessing
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from hadith_ids import COLLECTIONS, load  # noqa: E402
from matn import split  # noqa: E402

SIX = ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah"]
NINE = SIX + ["malik", "ahmad", "darimi"]
MARKS = re.compile("[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
HON = re.compile(r"ﷺ|﵁|﵂|﵃|﵄|﵇|﵊|صلي الله عليه وسلم|رضي الله عن(?:هما|هم|ها|ه)|عليه السلام|عز وجل")
STOPSTART = re.compile(r"^(?:و?قال|و?قالت|ان|انه|انها|رسول|النبي|الله|سمعت|يقول|كان|عن|نبي|نحوه|مثله|بمثله|بنحوه)$")


def fold(s):
    s = MARKS.sub("", s)
    s = re.sub("[أإآٱ]", "ا", s).replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    s = HON.sub(" ", s)
    return re.sub(r"[^\u0621-\u064a]+", " ", s).split()


# الصحابي: الصورة -> المفتاح. تُكتب الصور بعد التطبيع، و«ابي/ابو/ابا» سواء، و«بن/ابن» سواء
SAHABA = {
    "ابو هريره": "abuhurayra", "عبد الله ابن عمر": "ibnumar", "ابن عمر": "ibnumar", "عبد الله ابن عمرو": "ibnamr", "ابن عمرو": "ibnamr",
    "عبد الله ابن عباس": "ibnabbas", "ابن عباس": "ibnabbas", "عبد الله ابن مسعود": "ibnmasud", "ابن مسعود": "ibnmasud",
    "انس ابن مالك": "anas", "انس": "anas", "انسا": "anas", "عائشه": "aisha", "ام المومنين عائشه": "aisha", "جابر ابن عبد الله": "jabir", "جابر": "jabir", "جابرا": "jabir",
    "جابر ابن سمره": "jabirsamura", "ابو سعيد الخدري": "abusaid", "ابو سعيد": "abusaid", "عمر ابن الخطاب": "umar", "عمر": "umar",
    "علي ابن ابو طالب": "ali", "علي": "ali", "عليا": "ali", "عثمان ابن عفان": "uthman", "عثمان": "uthman", "ابو بكر الصديق": "abubakr",
    "ابو بكره": "abubakra", "ابو موسي الاشعري": "abumusa", "ابو موسي": "abumusa", "ابو ذر": "abudharr", "ابو الدرداء": "abudarda",
    "معاذ ابن جبل": "muadh", "معاذ": "muadh", "البراء ابن عازب": "bara", "البراء": "bara", "حذيفه ابن اليمان": "hudhayfa", "حذيفه": "hudhayfa",
    "ابو قتاده": "abuqatada", "ابو ايوب الانصاري": "abuayyub", "ابو ايوب": "abuayyub", "ابي ابن كعب": "ubayy", "سهل ابن سعد": "sahl", "سهل ابن سعد الساعدي": "sahl",
    "سهل ابن ابو حثمه": "sahlhathma", "سهل ابن حنيف": "sahlhunayf", "زيد ابن ثابت": "zaydthabit", "زيد ابن ارقم": "zaydarqam", "زيد ابن خالد": "zaydkhalid", "زيد ابن خالد الجهني": "zaydkhalid",
    "عمران ابن حصين": "imran", "المغيره ابن شعبه": "mughira", "عباده ابن الصامت": "ubada", "عقبه ابن عامر": "uqba", "ابو مسعود": "abumasud",
    "ابو مسعود الانصاري": "abumasud", "ابو مسعود البدري": "abumasud", "ام سلمه": "ummsalama", "حفصه": "hafsa", "ميمونه": "maymuna", "ام حبيبه": "ummhabiba", "زينب بنت جحش": "zaynabjahsh",
    "ام عطيه": "ummatiyya", "ام هاني": "ummhani", "اسماء بنت ابو بكر": "asma", "اسماء": "asma", "اسماء ابنه ابو بكر": "asma", "فاطمه بنت قيس": "fatimaqays",
    "سعد ابن ابو وقاص": "saad", "سعد": "saad", "عبد الرحمن ابن عوف": "ibnawf", "عبد الله ابن زيد": "abdullahzayd", "عبد الله ابن الزبير": "ibnzubayr", "ابن الزبير": "ibnzubayr",
    "عبد الله ابن مغفل": "ibnmughaffal", "عبد الله ابن ابو اوفي": "ibnabiawfa", "ابن ابو اوفي": "ibnabiawfa", "عبد الله ابن بحينه": "ibnbuhayna", "ابن بحينه": "ibnbuhayna",
    "عبد الله ابن سلام": "ibnsalam", "عبد الله ابن جعفر": "ibnjafar", "عبد الله ابن بسر": "ibnbusr", "سلمه ابن الاكوع": "salama", "سلمه": "salama", "سمره ابن جندب": "samura", "سمره": "samura",
    "جندب ابن عبد الله": "jundub", "جندب": "jundub", "جرير ابن عبد الله": "jarir", "جرير": "jarir", "النعمان ابن بشير": "numan", "رافع ابن خديج": "rafi",
    "عمار ابن ياسر": "ammar", "عمار": "ammar", "بلال": "bilal", "خباب": "khabbab", "اسامه ابن زيد": "usama", "اسامه": "usama", "معاويه ابن ابو سفيان": "muawiya", "معاويه": "muawiya",
    "كعب ابن مالك": "kaabmalik", "كعب ابن عجره": "kaabujra", "عدي ابن حاتم": "adi", "ابو بردة ابن نيار": "abuburda", "بريده": "burayda", "المقداد": "miqdad", "المسور ابن مخرمه": "miswar",
    "حكيم ابن حزام": "hakim", "جبير ابن مطعم": "jubayr", "عمرو ابن العاص": "amr", "ابو امامه": "abuumama", "ابو برزه": "abubarza", "ابو برزه الاسلمي": "abubarza", "ثوبان": "thawban",
    "ابو سفيان": "abusufyan", "ابو حميد الساعدي": "abuhumayd", "ابو حميد": "abuhumayd", "ابو جحيفه": "abujuhayfa", "وائل ابن حجر": "wail", "واثله ابن الاسقع": "wathila", "ابو ثعلبه الخشني": "abuthalaba",
    "ابو ثعلبه": "abuthalaba", "عوف ابن مالك": "awf", "شداد ابن اوس": "shaddad", "النواس ابن سمعان": "nawwas", "ابو شريح": "abushurayh", "ابو واقد الليثي": "abuwaqid", "مالك ابن الحويرث": "malikhuwayrith",
    "ابو طلحه": "abutalha", "الفضل ابن عباس": "fadl", "الفضل": "fadl", "العباس": "abbas", "ام الفضل": "ummfadl", "ام سليم": "ummsulaym", "ام قيس بنت محصن": "ummqays", "صفيه": "safiyya", "جويريه": "juwayriya",
    "سبيعه": "subaya", "الصعب ابن جثامه": "saab", "عمرو ابن اميه": "amrumayya", "يعلي ابن اميه": "yala", "عبد الله ابن سرجس": "ibnsarjis", "سلمان": "salman", "سلمان الفارسي": "salman", "ابو لبابه": "abulubaba",
    "عروه البارقي": "urwabariqi", "عروه ابن الجعد": "urwabariqi", "ابو اسيد": "abuusayd", "عايشه": "aisha", "المغيره": "mughira", "ابن كعب ابن مالك": "kaabmalik", "سفيان ابن ابو زهير": "sufyanzuhayr",
    "عباس ابن عبد المطلب": "abbas", "قيس ابن ابو غرزه": "qaysgharaza", "سلمه ابن المحبق": "salamamuhabbaq", "ابو رمثه": "aburimtha", "فضاله ابن عبيد": "fadala", "اسماء بنت يزيد": "asmayazid", "سلمان ابن عامر": "salmanamir", "المقداد ابن الاسود": "miqdad", "صهيب": "suhayb", "عمرو ابن خارجه": "amrkharija", "الاسود ابن سريع": "aswadsari", "الاشعث ابن قيس": "ashath", "ابو رزين": "aburazin", "لقيط ابن صبره": "aburazin", "سفينه": "safina", "عمرو ابن حريث": "amrhurayth", "سهل ابن الحنظليه": "sahlhanzaliyya", "اوس ابن اوس": "awsaws", "عبد الرحمن ابن شبل": "ibnshibl", "فاطمه بنت ابو حبيش": "fatimahubaysh", "خزيمه ابن ثابت": "khuzayma", "علي ابن طلق": "alitalq", "طلق ابن علي": "talq", "عبد الله ابن السايب": "ibnsaib", "محمود ابن لبيد": "mahmudlabid", "هشام ابن عامر": "hishamamir",
    "عقبه ابن الحارث": "uqbaharith", "عمر ابن ابو سلمه": "ibnabisalama", "صفوان ابن اميه": "safwan", "المقدام ابن معدي كرب": "miqdam", "المقدام": "miqdam", "طارق ابن شهاب": "tariq",
    "سعد ابن مالك": "saad", "سليمان ابن صرد": "sulaymansurad", "عبد الرحمن ابن ابزي": "ibnabza", "ابو الطفيل": "abutufayl", "رفاعه ابن رافع": "rifaa", "بهز ابن حكيم": "muawiyahayda", "تميم الداري": "tamim", "الزبير": "zubayr", "الزبير ابن العوام": "zubayr", "طلحه ابن عبيد الله": "talha", "سعيد ابن زيد": "saidzayd",
    "ابو عبيده ابن الجراح": "abuubayda", "عتبان ابن مالك": "itban", "محمود ابن الربيع": "mahmud", "السائب ابن يزيد": "saib", "ابو رافع": "aburafi", "ثابت ابن الضحاك": "thabitdahhak", "قيس ابن سعد": "qayssaad",
    "خوله بنت حكيم": "khawla", "الربيع بنت معوذ": "rubayyi", "ابو بكر": "abubakr", "عمرو ابن عوف": "amrawf", "معقل ابن يسار": "maqil", "معيقيب": "muayqib", "عبد الرحمن ابن سمره": "ibnsamura", "عبد الرحمن ابن ابو بكر": "ibnabibakr",
    "ابو مالك الاشعري": "abumalik", "حنظله": "hanzala", "عثمان ابن ابو العاص": "uthmanas", "عمرو ابن عبسه": "amrabasa", "معاويه ابن الحكم": "muawiyahakam", "عياض ابن حمار": "iyad", "ابن ام مكتوم": "ibnummaktum",
}
AMBIG = {"عبد الله", "ابيه", "جده", "امه", "ابي", "رجل", "عمه"}
MAXN = max(len(k.split()) for k in SAHABA)
# أبناء يروون عن آبائهم: «سالم عن أبيه» = ابن عمر
SONS = {"سالم": "ibnumar", "سالم ابن عبد الله": "ibnumar", "عامر ابن سعد": "saad", "مصعب ابن سعد": "saad", "ابو برده": "abumusa", "ابن بريده": "burayda", "عبد الله ابن بريده": "burayda", "سليمان ابن بريده": "burayda",
        "عبد الرحمن ابن ابو بكره": "abubakra", "اياس ابن سلمه": "salama", "محمد ابن جبير ابن مطعم": "jubayr", "عبد الله ابن ابو قتاده": "abuqatada", "عمرو ابن شعيب": "ibnamr", "عون ابن ابو جحيفه": "abujuhayfa",
        "ابو بكر ابن ابو موسي": "abumusa", "عمرو ابن الشريد": "sharid", "ابو المليح": "usamaumayr", "سعيد ابن عبد الرحمن ابن ابزي": "ibnabza", "ابن ابزي": "ibnabza", "جعفر ابن عمرو ابن اميه": "amrumayya", "علقمه ابن وايل": "wail", "عامر ابن عبد الله ابن الزبير": "ibnzubayr", "بهز ابن حكيم": "muawiyahayda", "عبايه ابن رفاعه": "rafi", "عبيد الله ابن عبد الله": "ibnumar", "حمزه ابن عبد الله": "ibnumar", "كثير ابن عبد الله": "amrawf", "علي ابن حسين": None, "عبد الله ابن كعب": "kaabmalik", "عبد الرحمن ابن كعب": "kaabmalik", "ابو سلمه ابن عبد الرحمن": "ibnawf", "عباد ابن تميم": "abdullahzayd", "صفوان ابن يعلي": "yala"}
# «عبد الله» المهمل: يُعيَّن بمن قبله
KUFA = {"علقمه", "الاسود", "ابو وايل", "شقيق", "مسروق", "عبيده", "ابو الاحوص", "ابراهيم", "زر", "عبد الرحمن ابن يزيد", "مره", "ابو معمر", "ابو عثمان", "زيد ابن وهب", "عمرو ابن ميمون", "الحارث ابن سويد", "الربيع ابن خثيم", "ابو عبيده"}
MADINA = {"نافع", "سالم", "عبد الله ابن دينار", "ابن دينار"}


def canon(toks):
    out = []
    for t in toks:
        t = {"بن": "ابن", "ابي": "ابو", "ابا": "ابو", "ابنه": "بنت"}.get(t, t)
        out.append(t)
    return out


TABLE = {tuple(canon(fold(k))): v for k, v in SAHABA.items()}
STABLE = {tuple(canon(fold(k))): v for k, v in SONS.items()}
KT = {tuple(canon(fold(k))): "ibnmasud" for k in KUFA}
KT.update({tuple(canon(fold(k))): "ibnumar" for k in MADINA})
SEP = {"عن", "سمعت", "سمع", "حدثني", "حدثنا", "اخبرني", "اخبرنا", "ان", "انه", "قال", "حدثه", "اخبره", "انبانا", "نا", "ثنا", "سال", "سالت", "حدثهم", "اخبرته", "حدثته", "حدثتني", "اخبرتني", "انها", "قالت", "يقول", "يحدث", "زوج", "الي", "علي"}


# «يقول على المنبر»: حرف الجر، لا اسم «علي»
ON = re.compile(r"(?<![\u0621-\u064a])(?:وهو )?على (?=المنبر|منبر|راحلته|ناقته|بعيره)")


def companion(isnad, matn):
    """مفتاح الصحابي أو None: يُقرأ السند من آخره."""
    raw = fold(ON.sub("", MARKS.sub("", isnad)))
    if len(raw) < 2:
        return None
    t = canon(raw)[-26:]
    names, k = [], 0
    while k < len(t):
        hit = None
        for n in range(min(MAXN, len(t) - k), 0, -1):
            g = tuple(t[k:k + n])
            if g in TABLE:
                hit = (n, TABLE[g])
                break
        prev = t[k - 1] if k else "عن"
        if hit and prev in SEP | {"و"}:
            # اسم من كلمة واحدة يتبعه «ابن» شخص آخر، مثل «انس ابن سيرين»
            nxt = t[k + hit[0]] if k + hit[0] < len(t) else ""
            if nxt not in ("ابن", "مولي", "بنت") or hit[0] >= 3:
                names.append((k, hit[0], hit[1]))
                k += hit[0]
                continue
        k += 1
    # «عن أبيه/جده»
    for p in range(len(t) - 1, max(-1, len(t) - 9), -1):
        if t[p] in ("ابيه", "جده", "ابوه", "اباه", "عمه"):
            if names and names[-1][0] > p:
                break
            q = p - 1
            while q > 0 and t[q] in SEP | {"ابيه"}:
                q -= 1
            for n in range(5, 0, -1):
                if tuple(t[max(0, q - n + 1):q + 1]) in STABLE:
                    return STABLE[tuple(t[max(0, q - n + 1):q + 1])]
            # «فلان بن <صحابي> عن أبيه»، وقد تتبعه نسبة مثل «الأنصاري»
            for e in (q + 1, q):
                for n in range(5, 0, -1):
                    b = e - n
                    if b > 0 and tuple(t[b:e]) in TABLE and t[b - 1] == "ابن" and t[p] != "عمه":
                        return TABLE[tuple(t[b:e])]
            return None
    # «عبد الله» المهمل في آخر السند
    for p in range(len(t) - 2, max(-1, len(t) - 8), -1):
        if t[p] == "عبد" and t[p + 1] == "الله" and (p + 2 >= len(t) or t[p + 2] != "ابن") and t[p - 1] in SEP:
            if names and names[-1][0] > p:
                break
            q = p - 1
            while q > 0 and t[q] in SEP:
                q -= 1
            for n in range(4, 0, -1):
                if tuple(t[max(0, q - n + 1):q + 1]) in KT:
                    return KT[tuple(t[max(0, q - n + 1):q + 1])]
            return None
    if names and len(t) - (names[-1][0] + names[-1][1]) <= 9:
        return names[-1][2]
    return None


def mentioned(toks):
    """كل الصحابة المذكورين في مقطع، لمن لم يتعين صحابيه."""
    t, out = canon(toks), set()
    for k in range(len(t)):
        for n in range(MAXN, 0, -1):
            g = tuple(t[k:k + n])
            if len(g) == n and g in TABLE and (n > 1 or (k and t[k - 1] in SEP | {"و"})) and (k + n >= len(t) or t[k + n] != "ابن"):
                out.add(TABLE[g])
                break
    return out


def relation(a, b):
    if a["sah"] and b["sah"]:
        if a["sah"] == b["sah"]:
            return "same"
        # «عن ابن عمر عن عمر»: قد يُسند مرة إلى أحدهما
        return "same" if a["sah"] in b["men"] and b["sah"] in a["men"] else "shahid"
    if (a["sah"] in b["men"]) or (b["sah"] in a["men"]) or (not a["sah"] and not b["sah"] and a["men"] & b["men"]):
        return "same"
    if not a["sah"] and not b["sah"]:
        ta, tb = [x for x in a["isnad"] if x not in SEP][-4:], [x for x in b["isnad"] if x not in SEP][-4:]
        if len(ta) >= 2 and ta[-2:] == tb[-2:]:
            return "same"
    return "unknown"


REFERS = re.compile(r"(?:^| )(?:ف?ذكر (?:مثله|نحوه|بمثله|بنحوه|الحديث|بمعناه)|بهذا الاسناد|باسناده|(?:عن النبي|عن رسول الله) (?:نحوه|مثله|بمثله|بنحوه)|(?:نحوه|مثله|بمثله|بنحوه|بمعناه|نحوا منه)$)")


def records(books):
    out = []
    for c in books:
        for r in load(c):
            if not r.get("id"):
                continue
            s = split(r)
            isnad, matn = s.get("isnad"), s.get("matn")
            m = fold(matn or r["text"])
            k = 0
            while k < len(m) and k < 8 and STOPSTART.match(m[k]):
                k += 1
            num = r.get("numbers") or {}
            sah, men = companion(isnad or "", matn or ""), mentioned(fold(isnad or "")[-26:] + m[:14] if matn else m[:60])
            if c == "ahmad" and not sah:  # المسند مرتب على الصحابة، فعنوان الباب يعيّن من لم يتعين
                t = re.sub(r"^\W*(?:و?من )?(?:مسند|حديث) ", "", " ".join(fold((r.get("bab") or {}).get("title") or "")))
                t = canon(t.split())
                hit = [TABLE[tuple(t[x:x + n])] for x in range(min(4, len(t))) for n in range(MAXN, 0, -1) if tuple(t[x:x + n]) in TABLE]
                if hit:
                    sah, men = hit[0], men | {hit[0]}
            # «فذكر مثله» و«بهذا الإسناد نحوه»: لا متن فيه يُقارن، وألفاظ إسناده تضلل
            if len(m) - k <= 45 and REFERS.search(" ".join(m[k:])) and len([w for w in REFERS.split(" ".join(m[k:]))[0].split() if w not in SEP]) <= 14:
                m, k = [], 0
            out.append({"id": r["id"], "c": c, "m": m[k:] if len(m) - k >= 3 else m, "sah": sah, "men": men,
                        "isnad": canon(fold(isnad or ""))[-40:],
                        "nar": (r.get("narrators") or [{}])[-1].get("id"), "aba": num.get("abd_al_baqi"), "num": num.get("printed")})
    # المعرّف الأخير في الإسناد: ما غلب عليه صحابي واحد في المواضع المعروفة يُعيّن به الباقي
    seen = collections.defaultdict(collections.Counter)
    for r in out:
        if r["nar"] and r["sah"]:
            seen[r["nar"]][r["sah"]] += 1
    who = {}
    for n, c in seen.items():
        v, x = c.most_common(1)[0]
        if x >= 2 and x / sum(c.values()) >= 0.8:
            who[n] = v
    for r in out:
        if not r["sah"] and r["nar"] in who:
            r["sah"] = who[r["nar"]]
            r["men"] = r["men"] | {r["sah"]}
    return out


FUNC = set("رسول النبي الله قال قالت ان عن من في علي الي ما لا و يا ثم فقال كان هو او نبي يقول ابن بن ابي ابو ابا انه اذا عليه له لم وهو هذا ذلك اني فقالت فقلت قلت".split())


def stem(w):
    """تجريد خفيف: يجمع «الصلاة» و«صلاة» و«بالصلاة»."""
    if len(w) > 4 and w[0] in "وف":
        w = w[1:]
    for p in ("بال", "كال", "لل", "ال"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            w = w[len(p):]
            break
    else:
        if len(w) > 4 and w[0] in "بل":
            w = w[1:]
    for x in ("هما", "تما", "وها", "ها", "هم", "هن", "كم", "نا", "وا", "ون", "ين", "ات", "ان", "ه", "ي", "ا", "ت"):
        if w.endswith(x) and len(w) - len(x) >= 3:
            return w[:-len(x)]
    return w


def features(R):
    N = len(R)
    df, d3, dn = collections.Counter(), collections.Counter(), collections.Counter()
    skip = SEP | {"ابن", "ابو", "بنت", "عبد", "الله"}
    for r in R:
        st = [stem(w) for w in r["m"] if w not in FUNC]
        r["f"] = set(st) | set(zip(st, st[1:]))
        r["t3"] = set(zip(r["m"], r["m"][1:], r["m"][2:]))
        r["is"] = set([w for w in r["isnad"] if w not in skip][-7:])
        df.update(r["f"]), d3.update(r["t3"]), dn.update(r["is"])
    W, W3, WN = ({g: math.log(N / d) for g, d in c.items()} for c in (df, d3, dn))
    dfb = collections.Counter()
    for r in R:
        r["s"], r["s3"], r["sn"] = (sum(w[g] for g in r[k]) or 1e-9 for k, w in (("f", W), ("t3", W3), ("is", WN)))
        r["ks"] = {r["sah"]} if r["sah"] else set(r["men"])
        dfb.update((r["c"], g) for g in r["f"])
    return dfb, W, W3, WN


def candidates(R, part, parts, cap=150, rare=70, keep=40):
    """أزواج بين كتابين مختلفين: داخل الصحابي الواحد بلا تشدد، وخارجه بالألفاظ النادرة وحدها."""
    dfb, W, W3, WN = features(R)
    inv = collections.defaultdict(list)
    for i, r in enumerate(R):
        for g in r["f"]:
            for k in r["ks"]:
                inv[(r["c"], k, g)].append(i)
            if dfb[(r["c"], g)] <= rare:
                inv[(r["c"], None, g)].append(i)
    books = list(dict.fromkeys(r["c"] for r in R))
    pos = {b: n for n, b in enumerate(books)}
    out = []
    for i in range(part, len(R), parts):
        a = R[i]
        for b in books[pos[a["c"]] + 1:]:
            acc = {}
            for g in a["f"]:
                w, seen = W[g], set()
                for k in [*a["ks"], None]:
                    lst = inv.get((b, k, g), ())
                    if len(lst) <= cap:
                        for j in lst:
                            if j not in seen:
                                seen.add(j)
                                acc[j] = acc.get(j, 0) + w
            for j in sorted((j for j, s in acc.items() if s >= 9), key=lambda j: (-acc[j], j))[:keep]:
                y = R[j]
                s = sum(W[g] for g in a["f"] & y["f"])
                lo, hi = sorted((a["s"], y["s"]))
                if s / lo < 0.15:
                    continue
                s3 = sum(W3[g] for g in a["t3"] & y["t3"])
                n = sum(WN[g] for g in a["is"] & y["is"])
                rel = relation(a, y)
                v = [1, s / lo, s / hi, min(s, 150) / 100, s3 / min(a["s3"], y["s3"]), n / min(a["sn"], y["sn"]), min(lo, 120) / 100,
                     rel == "same", rel == "shahid", (s / lo) * min(1, lo / 60)]
                out.append((a["id"], y["id"], rel, [round(float(x), 4) for x in v]))
    return out


def work(arg):
    books, part, parts, path = arg
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for x in candidates(records(books), part, parts):
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return path


def widen(v):
    return v + [v[1] * v[7], v[4] * v[7], v[5] * v[7], v[1] * v[5], v[3] * v[1], v[3] * v[4]]


def score(w, v):
    return 1 / (1 + math.exp(-max(-30, min(30, sum(a * b for a, b in zip(w, v))))))


def gold_bugha():
    """معيار: قول البغا في حاشية البخاري «أخرجه مسلم ... رقم: N». قياس داخلي لا يُنشر."""
    P = json.loads((ROOT / "base/shamela/735/735.json").read_text(encoding="utf-8"))["pages"]
    D = {chr(0x660 + k): str(k) for k in range(10)}
    num = lambda x: int("".join(D.get(ch, ch) for ch in x))  # noqa: E731
    con = {}
    for x in (ROOT / "build/concordance.jsonl").open(encoding="utf-8"):
        x = json.loads(x)
        v = x["refs"].get("shamela-735")
        if x["id"].startswith("bukhari:") and v is not None and not x["refs"].get("shamela-735_merged"):
            for y in v if isinstance(v, list) else [v]:
                con[y] = x["id"]
    gold, seen, cur = {}, set(), None
    for p in P:
        t = MARKS.sub("", re.sub("<[^>]+>", " ", p["text"]))
        for m in re.finditer(r"(?m)^\s*([٠-٩]+)(?:/[٠-٩]+)?\s*[-–]|أخرجه مسلم[^.]{0,260}?رقم:? ?([٠-٩]+)", t):
            if m.group(1):
                cur = num(m.group(1))
                seen.add(con.get(cur))
            elif cur in con:
                gold.setdefault(con[cur], set()).add(num(m.group(2)))
    return gold, seen - {None}


def gold_arnaout():
    """معيار ثانٍ: أرقام الكتب في تخريج طبعة الرسالة للمسند. قياس داخلي لا يُنشر."""
    names = {"البخاري": "bukhari", "مسلم": "muslim", "أبو داود": "abudawud", "الترمذي": "tirmidhi", "ابن ماجه": "ibnmajah"}
    D = {ord(chr(0x660 + k)): str(k) for k in range(10)}
    gold, noted = {}, set()
    for r in load("ahmad"):
        if not r.get("id") or not r.get("notes"):
            continue
        t = MARKS.sub("", " ".join(r["notes"]))
        t = re.split(r"وفي الباب|ويشهد له|وله شاهد|وله شواهد", t)[0].translate(D)
        if "خرجه" in t:
            noted.add(r["id"])
        for m in re.finditer(r"(?<!\w)(?:و)?(البخاري|مسلم|أبو داود|الترمذي|ابن ماجه)\s*((?:و?\s*\(\d[\d،, و]*\)\s*)+)", t):
            b = names[m.group(1)]
            ns = [int(x) for x in re.findall(r"\d+", m.group(2))]
            if b == "muslim":  # (رقم الحديث) (الرقم الفرعي)
                ns = ns[:1]
            gold.setdefault((r["id"], b), set()).update(ns)
    return gold, noted


def pair_files(books, parts):
    d = ROOT / "work/parallels"
    d.mkdir(parents=True, exist_ok=True)
    return [(books, k, parts, str(d / f"pairs-{k}.jsonl")) for k in range(parts)]


def read_pairs():
    for f in sorted((ROOT / "work/parallels").glob("pairs-*.jsonl")):
        for x in f.open(encoding="utf-8"):
            yield json.loads(x)


def train():
    """يتدرب على نصف المعيار ويُقاس على النصف الآخر. يكتب الأوزان والقياس في decisions/parallels-model.json."""
    import numpy as np
    num = {}
    for b in SIX:
        for r in load(b):
            if r.get("id"):
                n = r.get("numbers") or {}
                num[r["id"]] = {int(x) for x in re.findall(r"\d+", str((n.get("abd_al_baqi") if b == "muslim" else n.get("printed")) or ""))}
    gold = dict(gold_arnaout()[0])
    gold.update({(q, "muslim"): v for q, v in gold_bugha()[0].items()})
    D = collections.defaultdict(list)
    for a, b, rel, v in read_pairs():
        if b.startswith("ahmad:"):
            a, b = b, a
        k = (a, b.split(":")[0])
        if k in gold:
            D[k].append((v, rel, b))
    K = sorted(gold)
    random.Random(1).shuffle(K)
    tr, te = K[:len(K) // 2], K[len(K) // 2:]
    X, Y = [], []
    for k in tr:
        top = max([v[1] for v, _, b in D.get(k, ()) if num[b] & gold[k]], default=None)
        for v, _, b in D.get(k, ()) if top is not None else ():
            y = bool(num[b] & gold[k])
            # المكرر في الكتاب نفسه لا يذكره المخرّج دائمًا، فلا يُعد خطأ
            if (y and v[1] < top * 0.6) or (not y and v[7] and v[1] > top * 0.6):
                continue
            X.append(widen(v)), Y.append(float(y))
    X, Y = np.array(X, float), np.array(Y)
    mu, sd = X.mean(0), X.std(0) + 1e-9
    mu[0], sd[0] = 0, 1
    Z = (X - mu) / sd
    w = np.zeros(Z.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-Z @ w))
        w += np.linalg.solve((Z * (p * (1 - p))[:, None]).T @ Z + 0.5 * np.eye(len(w)), Z.T @ (Y - p) - 0.5 * w)
    w = w / sd
    w[0] -= (w[1:] * mu[1:]).sum()
    w = [round(float(x), 5) for x in w]
    ev = {}
    for name, keys in [("ahmad-" + b, [k for k in te if k[0].startswith("ahmad:") and k[1] == b]) for b in SIX if b != "nasai"] + [("bukhari-muslim", [k for k in te if k[0].startswith("bukhari:")])]:
        found = top1 = n = 0
        for k in keys:
            L = [(score(w, widen(v)), b) for v, rel, b in D.get(k, ()) if accept(rel, score(w, widen(v)), v)]
            found += any(num[b] & gold[k] for _, b in L)
            n += bool(L)
            top1 += bool(L) and bool(num[max(L)[1]] & gold[k])
        ev[name] = {"n": len(keys), "recall": round(found / len(keys), 3), "top1_agree": round(top1 / n, 3)}
        print(name, ev[name])
    (ROOT / "decisions/parallels-model.json").write_text(json.dumps({"same": SAME, "unknown": UNKNOWN, "weights": w, "held_out": ev}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


SAME, UNKNOWN = 0.5, 0.7


def accept(rel, s, v):
    """نوع الرابط أو None. الشاهد يُقاس بتطابق اللفظ لا بالدرجة، لأن اختلاف الصحابي يخفضها."""
    if rel == "same":
        return "same" if s >= SAME else None
    if rel == "unknown":
        return "unknown" if s >= UNKNOWN else None
    return None


def shahid(v):
    return v[1] >= 0.6 and v[3] >= 0.3 and v[4] >= 0.3


def build(books):
    w = json.loads((ROOT / "decisions/parallels-model.json").read_text(encoding="utf-8"))["weights"]
    L = {r["id"]: {"id": r["id"], "books": {r["c"]}, "same": {}, "unknown": {}, "shahid": []} for b in books for r in ({"id": x["id"], "c": b} for x in load(b) if x.get("id"))}
    n = collections.Counter()
    for a, b, rel, v in read_pairs():
        s = score(w, widen(v))
        t = accept(rel, s, v) or ("shahid" if rel == "shahid" and shahid(v) else None)
        if not t:
            continue
        n[t] += 1
        for x, y in ((a, b), (b, a)):
            if t == "shahid":
                L[x]["shahid"].append(y)
            else:
                L[x][t][y] = round(s, 2)
                if t == "same":
                    L[x]["books"].add(y.split(":")[0])
    out = ROOT / "links/parallels.jsonl"
    out.parent.mkdir(exist_ok=True)
    c = collections.Counter()
    with out.open("w", encoding="utf-8", newline="\n") as f:
        for x in L.values():
            key = lambda k: (NINE.index(k.split(":")[0]), k)  # noqa: E731
            x["books"] = [b for b in NINE if b in x["books"]]
            x["agreed_upon"] = {"bukhari", "muslim"} <= set(x["books"])
            for t in ("same", "unknown"):
                x[t] = {k: x[t][k] for k in sorted(x[t], key=key)}
            x["shahid"] = sorted(x["shahid"], key=key)
            o = {k: x[k] for k in ("id", "books", "agreed_upon", "same", "unknown", "shahid") if x[k] or k in ("books", "agreed_upon")}
            f.write(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n")
            b = x["id"].split(":")[0]
            c[b, "n"] += 1
            c[b, "linked"] += len(x["books"]) > 1
            c[b, "agreed"] += x["agreed_upon"]
            c[b, "six"] += set(SIX) <= set(x["books"])
    print(dict(n), round(out.stat().st_size / 1e6, 1), "MB")
    for b in books:
        print(b, {k: c[b, k] for k in ("n", "linked", "agreed", "six")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="ربط الحديث الواحد بين الكتب التسعة")
    ap.add_argument("step", choices=["pairs", "train", "build"])
    ap.add_argument("--jobs", type=int, default=9)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.step == "pairs":
        for old in (ROOT / "work/parallels").glob("pairs-*.jsonl"):
            old.unlink()
        with multiprocessing.Pool(a.jobs) as p:
            p.map(work, pair_files(NINE, a.jobs))
    elif a.step == "train":
        train()
    else:
        build(NINE)
