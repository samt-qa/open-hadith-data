"""يكمّل الناقص من الشروح: يبني sharh/links-<كتاب>.jsonl وsharh/<كتاب>.jsonl.gz.

    python -X utf8 -I scripts/sharh_extract.py                 # الكتب التسعة
    python -X utf8 -I scripts/sharh_extract.py nasai muslim    # كتب بعينها

1) الإلحاق (links): حديث لا شرح له في القاعدة، وفي كتابه شرح ينقل لفظًا من متنه. أنواعه في `by`:
   - lemma:   شرح حديث سابق في الباب نفسه.
   - bab:     شرح الباب الذي فيه الحديث.
   - repeat:  شرح الحديث نفسه حين كرره المصنف في موضع آخر من الكتاب.
   - edition: نص الشرح في القاعدة، وموضعه في الطبعة عند هذا الحديث برقمه.
   والدليل في `lemma`: ألفاظ وردت في الشرح وفي متن الحديث. ولا يُلحق شرح كتاب بحديث كتاب آخر.
2) الطبعات (editions): نص من نسخة محلية للشرح، لما لا شرح له في القاعدة. يُنسخ النص بالحرف بعد حذف
   الحركات وحواشي المحققين وأرقامها وعنوان الباب التالي. ومنها شرح معاني الآثار، ولا شرح له في القاعدة:
   يُحاذى متن الطبعة بمتننا كلمة كلمة، ويُلحق الحديث بالقطعة («ص:» ثم «ش:») التي وقع فيها أوله.
وما قُرئ فوُجد خطأً مسجَّل في REJECTED.
النسخ المحلية في «كتب الضبط/» و«شروح الحديث/»، ولا تُنشر. فلا يعمل السكربت بدونها، وتعمل sharh.py والاختبارات.
"""
import bisect
import collections
import difflib
import gzip
import html
import json
import math
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import hadith_ids  # noqa: E402
from external_import import EXT, read, write  # noqa: E402
from matn import split  # noqa: E402
from sharh import BOOKS, DIR, EXTERNAL, MARKS, tokens  # noqa: E402

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
LEMMA = re.compile(r'\(([^()]{2,1500})\)|"([^"]{2,600})"|«([^»]{2,600})»')
# ألفاظ السند: لا يكون المقطع الذي فيه واحد منها دليلًا
ISNAD = set(tokens("حدثنا حدثني حدثه حدثهم حدثته حدثناه حدثنيه اخبرنا اخبرني اخبره انبانا انباني الاسناد نحوه مثله بمثله بنحوه بن حديث الحديث"))
AFTER_AN = {"ابي", "ابن", "عبد", "ابيه", "جده", "ام"}
ADDRESS = set(tokens("يا رسول الله نبي النبي امير المومنين"))     # كلمات نداء تتكرر في كل باب، لا تُحسب في وزن الدليل
SHORT_REF = re.compile("تقدم|سبق|مر |مضي")


def matn_of(r):
    if r.get("matn"):
        return r["matn"]
    try:
        return split(r).get("matn") or r["text"]
    except Exception:  # نص بلا سند ولا متن مميز
        return r["text"]


class Book:
    def __init__(self, book):
        self.book = book
        self.H = [r for r in hadith_ids.load(book) if r["type"] == "hadith"]
        self.S = list(read(EXT / "sharh" / f"{book}.jsonl.gz")) if book in EXTERNAL else []
        X = list(read(EXT / "hadiths" / f"{book}.jsonl.gz")) if book in EXTERNAL else []
        self.N = len(self.H)
        self.pos = {r["id"]: n for n, r in enumerate(self.H)}
        self.full = [tokens(r["text"]) for r in self.H]
        self.matn = [tokens(matn_of(r)) for r in self.H]
        self.string = [" " + " ".join(t) + " " for t in self.full]
        self.df = collections.Counter(w for t in self.full for w in set(t))
        self.inv = collections.defaultdict(set)
        for n, t in enumerate(self.full):
            for w in t:
                self.inv[w].add(n)
        self.parent = {r["ext"]: r["parent"] for r in X}
        chapter = {r["ext"] for r in X if r["type"] == "chapter"}
        self.exth = {}
        for r in X:
            if r["type"] == "hadith":
                for i in r["ids"]:
                    if i in self.pos:
                        self.exth.setdefault(self.pos[i], r["ext"])
        self.cov = collections.defaultdict(list)     # الحديث ← صفوف شرحه في القاعدة
        for k, r in enumerate(self.S):
            for i in r["ids"]:
                if i in self.pos:
                    self.cov[self.pos[i]].append(k)
        self.babrow = {r["ext"]: k for k, r in enumerate(self.S) if r["ext"] in chapter}
        self.lem = {}
        self.companion = {}
        for line in (ROOT / "links" / "companions.jsonl").read_text(encoding="utf-8").splitlines():
            d = json.loads(line)
            if d["id"] in self.pos:
                self.companion[self.pos[d["id"]]] = d["narrator"]

    def idf(self, w):
        return math.log(self.N / max(.5, self.df.get(w, 0)))

    def info(self, run):
        return sum(self.idf(w) for w in run)

    def holders(self, run):
        """الأحاديث التي فيها المقطع متصلًا."""
        c = set.intersection(*(self.inv.get(w, set()) for w in set(run)))
        k = " " + " ".join(run) + " "
        return {n for n in c if k in self.string[n]}

    def lemmas(self, k):
        if k not in self.lem:
            found = (tokens(m[1] or m[2] or m[3]) for m in LEMMA.finditer(self.S[k]["text"]))
            self.lem[k] = [t for t in found if t]
        return self.lem[k]

    def same_bab(self, a, b):
        x, y = self.H[a], self.H[b]
        if any((x[f]["n"], x[f].get("title")) != (y[f]["n"], y[f].get("title")) for f in ("kitab", "bab")):
            return False
        p, q = self.exth.get(a), self.exth.get(b)
        if p and q:
            return self.parent[p] == self.parent[q]
        return x["bab"]["n"] is not None

    def good(self, run, size):
        """يكفي المقطع دليلًا: مميِّز، وليس من السند. و`size` عدد كلمات اللفظ المنقول الذي هو منه."""
        if any(w in ISNAD for w in run):
            return False
        if any(a == "عن" and b in AFTER_AN for a, b in zip(run, run[1:])):
            return False
        info = self.info(w for w in run if w not in ADDRESS)
        if len(run) == 1:
            return size <= 3 and len(run[0]) >= 3 and self.df[run[0]] <= max(8, self.N * .0015) and info >= 6.8
        if len(run) == 2 and size > 8 and info < 10:
            return False
        return info >= 8 and any(self.idf(w) > 2.2 for w in run)


def runs(lemma, h):
    """المقاطع المتصلة المشتركة بين لفظ الشرح والمتن، كل منها أطول ما يمكن."""
    at = collections.defaultdict(list)
    for j, w in enumerate(h):
        at[w].append(j)
    out, i = [], 0
    while i < len(lemma):
        best = 0
        for j in at.get(lemma[i], ()):
            k = 0
            while i + k < len(lemma) and j + k < len(h) and lemma[i + k] == h[j + k]:
                k += 1
            best = max(best, k)
        if best:
            out.append(tuple(lemma[i:i + best]))
        i += best or 1
    return out


def evidence(B, k, n, limit=10):
    """[(الوزن، المقطع)] مرتبة: ألفاظ الشرح k الموجودة في متن n، ولا تكثر خارج بابه."""
    out = {}
    for lem in B.lemmas(k):
        for r in runs(lem, B.matn[n]):
            if r in out or not B.good(r, len(lem)):
                continue
            if sum(not B.same_bab(d, n) for d in B.holders(r)) <= limit * (1 + B.N // 10000):
                out[r] = B.info(r)
    return sorted(((v, r) for r, v in out.items()), reverse=True)


def only_reference(B, k):
    """شرح ليس فيه إلا إحالة إلى ما تقدم."""
    t = tokens(re.sub(r'\([^()]*\)|"[^"]*"', " ", B.S[k]["text"]))
    return len(t) < 4 or (len(t) < 16 and bool(SHORT_REF.search(" ".join(t))))


# روابط قُرئت في المراجعة فوُجد أن الشرح لغير الحديث: (الحديث، صف القاعدة)
REJECTED = {
    ("muslim:330", "muslim/835"),       # «يشفع الأذان» والحديث في الشفاعة
    ("muslim:100.13", "muslim/3721"),   # بيع فضل الماء، والحديث في بيع الأرض سنتين
    ("bukhari:4440", "bukhari/6458"),   # «مسند الحميدي»، والحديث «مسند إلي ظهره»
    ("bukhari:1617", "bukhari/2581"),   # حديث عائشة في الطواف قبل السعي، والحديث لابن عمر في الرمل
    ("ibnmajah:3203", "ibnmajah/4389"),  # تنبيه على اختلاف النسخ، وليس شرحًا
}


def extend(B):
    """{الحديث: (صف القاعدة، النوع، الحديث القريب أو None، الدليل)}"""
    grams = [set(zip(t, t[1:])) for t in B.matn]
    inv = collections.defaultdict(list)
    for n in sorted(B.cov):
        for g in grams[n]:
            inv[g].append(n)
    empty = {k for k in range(len(B.S)) if only_reference(B, k)}
    out = {}
    for n in range(B.N):
        if n in B.cov:
            continue
        cand = {}
        p = n - 1
        while p >= 0 and n - p <= 60 and B.same_bab(p, n):
            for k in B.cov.get(p, ()):
                cand.setdefault(k, ("lemma", p))
            p -= 1
        bab = B.parent.get(B.exth.get(n))
        if bab in B.babrow and B.book != "ahmad":     # «أبواب» المسند تراجم صحابة
            cand[B.babrow[bab]] = ("bab", None)
        hits = collections.Counter(m for g in sorted(grams[n]) if len(inv[g]) < 60 for m in inv[g])
        for m, _ in sorted(hits.items(), key=lambda x: (-x[1], x[0]))[:12]:
            small = min(len(grams[n]), len(grams[m]))
            share = len(grams[n] & grams[m]) / max(1, small)
            a, b = B.companion.get(n), B.companion.get(m)
            if small < 4 or share < .5 or (a and b and a != b):
                continue
            if not (a and b) and (B.book == "ahmad" or share < .8):
                continue
            for k in B.cov[m]:
                cand.setdefault(k, ("repeat", m))
        found = []
        for k, (by, m) in cand.items():
            if k in empty or (B.H[n]["id"], B.S[k]["ext"]) in REJECTED:
                continue
            ev = evidence(B, k, n)
            if ev:
                found.append((by == "repeat", -sum(v for v, _ in ev), k, by, m, ev))
        if found:
            _, _, k, by, m, ev = min(found, key=lambda x: x[:3])
            out[n] = (k, by, m, [r for _, r in ev[:3]])
    return out


# ---------------------------------------------------------------- الطبعات المحلية
HEAD = "\x01"    # أول سطر العنوان
FRONT = re.compile(rf"{HEAD}?\s*(?:نخب الأفكار\s*(?:\n|$)|حقوق الطبع محفوظة|بسم الله الرحمن الرحيم\s*$)")


def clean(s):
    s = re.sub(r"<sup[^>]*fn[^>]*>.*?</sup>|<div class=\"footnote\">.*?</div>", "", s, flags=re.S)
    s = re.sub(r"<span[^>]*data-type=.title.[^>]*>|<h\d[^>]*>", "\n" + HEAD, s)
    s = re.sub(r"<br[^>]*>|</p>|</h\d>|</div>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    s = re.sub(r"\[[\d٠-٩]+/ ?ق ?[\d٠-٩]+ ?- ?[أب]\]", "", s)                 # أوراق المخطوط
    # رقم حاشية التصق به قوس المتن، فصار القوسان » أو « في الملف: «سلم (^١» من»، و«النار «^٤) ومن»
    s = re.sub(r"«\^[\d٠-٩]{1,3}\)", "(", re.sub(r"\(\^[\d٠-٩]{1,3}»", ")", s))
    s = re.sub(r"\(\^?[\d٠-٩]{1,3}\)|\[خ ?¦[^\]\n]{1,25}\]", "", s)     # أرقام الحواشي، وإحالات المحقق إلى أرقام البخاري
    return MARKS.sub("", s).replace("¬", "").replace("\u200c", "").replace("\u200f", "")


class Edition:
    """نص الكتاب متصلًا، ومواضع صفحاته فيه."""

    def __init__(self, path, after_sep=False):
        self.at, parts, size = [], [], 0
        self.printed = path.endswith(".json")      # نسخة فيها أرقام الأجزاء والصفحات
        p = ROOT / path                        # ملف، أو مجلد فيه أجزاء الكتاب مرتبة بأسمائها
        parted = enumerate(sorted(p.glob("*.epub")), 1) if p.is_dir() else [(None, p)]
        for vol, page, t in ((v or part, p, t) for part, one in parted for v, p, t in self.pages(one)):
            t = re.split(r"\n?_{5,}", t)[0]
            if after_sep:                      # الزرقاني: المتن فوق الخط والشرح تحته
                t = re.split(r"\nــ+\s*\n", t)[-1]
            else:                              # عون المعبود: حاشية ابن القيم تحت الخط، وهي كتاب آخر
                t = re.split(r"\nــ+\s*\n", t)[0]
            t = clean(t).strip(" \n") + "\n"
            if FRONT.match(t):                 # غلاف مجلد أو صفحة حقوقه في وسط الملف
                t = "\n"
            self.at.append((size, vol, page))
            parts.append(t)
            size += len(t)
        self.text = "".join(parts)
        self.starts = [a for a, _, _ in self.at]

    @staticmethod
    def pages(p):
        if p.suffix == ".json":
            for x in json.loads(p.read_text(encoding="utf-8"))["pages"]:
                yield x.get("vol"), x.get("page"), x["text"]
            return
        with zipfile.ZipFile(p) as z:
            names = [n for n in z.namelist() if n.endswith("html") and re.search(r"\d", n.split("/")[-1])]
            for n in sorted(names, key=lambda n: int(re.findall(r"\d+", n)[-1])):
                s = z.read(n).decode("utf-8")
                m = re.search("<body.*?>(.*)</body>", s, re.S)
                yield None, int(re.findall(r"\d+", n)[-1]), m[1] if m else s

    def ref(self, x):
        _, vol, page = self.at[bisect.bisect_right(self.starts, x) - 1]
        if self.printed:
            return f"{vol}/{page}"
        return f"epub:{vol}:{page}" if vol else f"epub:{page}"


# رقم الباب التالي، أو حاشية مبتورة، أو بسملة الكتاب التالي في آخر القطعة
TAIL = r"(?:\s*(?:\*[ *]*\*|«[\^\d٠-٩ )(]*»?\)?|\([\d٠-٩]+ ?م?\)|(?<=\n)[\d٠-٩]+ ?-|\(?بسم الله الرحمن الرحيم\)?\.?))+\s*$"


def tidy(s):
    s = re.sub(TAIL, "", s.replace(HEAD, ""))
    return re.sub(r" *\n\s*", "\n", re.sub(r"[ \t]+", " ", s)).strip()


def printed(r):
    return (r["numbers"].get("printed") or [None])[0]


def abd_al_baqi(r):
    m = re.match(r"\d+", str(r["numbers"].get("abd_al_baqi") or ""))
    return int(m[0]) if m else None


MARK = r"\[ ?([\d٠-٩]{1,5}) ?\]"
# «قوله» التي تبدأ شرح لفظ جديد، لا التي في وسط الكلام: «وهو قوله»، «قوله تعالى»
_BEFORE = "وهو هو في من ان أن إن على عن ومنه كما مع معنى ومعنى لأن لان إلى الى الي بعد قبل عند ظاهر وفي ومن وعن وعلى وأن وان ملاحظة بدليل نحو مثل بين ويؤيده يؤيده عموم وعموم غير لا هذا يكون كان وجه ووجه تفسير فإن فان".split()
QAWL = (r"(?<![\u0621-\u064a])" + "".join(f"(?<!(?<![\u0621-\u064a]){w}\\s)" for w in _BEFORE)
        + r"[وف]?قوله(?![\u0621-\u064a])(?!\s*(?:تعالى|سبحانه|عز وجل|﷿|﵎|﴿))")


def by_marks(B, E, number=printed, before=0, segment=QAWL, mark=MARK, back=0):
    """شرح تتقدمه أرقام الأحاديث، ولا متن فيه. يُقسم إلى قطع، وتُسند القطعة إلى حديث من نافذة الرقم يوافق أولَ لفظها.

    الناتج: [(الحديث، أول القطعة، آخرها، اللفظ)]
    """
    num = collections.defaultdict(list)
    for n, r in enumerate(B.H):
        if number(r):
            num[number(r)].append(n)
    units = [(m.start(), int(m[1].translate(DIGITS)), m.end()) for m in re.finditer(mark, E.text)]
    marks = [u[1] for u in units]
    seq = {u[0]: i for i, u in enumerate(units)}
    units += [(m.start(), None, m.end()) for m in re.finditer(segment, E.text)]
    units += [(m.start(), HEAD, m.end()) for m in re.finditer(HEAD, E.text)]
    units.sort(key=lambda u: u[0])
    out, now, i = [], None, 0
    while i < len(units):
        start, kind, body = units[i]
        i += 1
        if kind == HEAD:
            continue
        if isinstance(kind, int):
            now = seq[start]
            start = body
            # «[١٣٧] قوله: …»: الرقم والقول وحدة واحدة
            if i < len(units) and units[i][1] is None and not tokens(E.text[body:units[i][0]]):
                start, _, body = units[i]
                i += 1
        if now is None:
            continue
        end = units[i][0] if i < len(units) else len(E.text)
        first = marks[max(0, now - back)]
        last = marks[now + 1] if now + 1 < len(marks) else marks[now]
        last = max(marks[now], min(last, marks[now] + 25))
        if first > marks[now]:
            first = marks[now]
        lem = tokens(E.text[body:min(end, body + 400)])[:14]
        best = (0, 0, None)
        for x in range(first, last + 1):
            for n in num.get(x, ()):
                h, size = B.matn[n], 0
                for z in range(len(h)):
                    y = 0
                    while y < len(lem) and z + y < len(h) and lem[y] == h[z + y]:
                        y += 1
                    size = max(size, y)
                best = max(best, (size, -n, n), key=lambda t: t[:2])
        size, _, n = best
        run = tuple(lem[:size])
        if not size or n in B.cov or not B.good(run, 1 if size == 1 else 2) or len(tokens(E.text[body:end])) < size + 3:
            continue
        out.append((n, start, end, run))
    return out


def by_blocks(B, E, mark, stop, by_number=True):
    """شرح ممزوج بالمتن، لكل حديث فيه رقم. يُقبل إن وافق الرقم ووُجدت كلمات الحديث كلها أو جلها في قطعته."""
    marks = [(m.start(), m.end(), [int(x.translate(DIGITS)) for x in re.findall(r"[\d٠-٩]+", m[1] or "")])
             for m in re.finditer(mark, E.text, re.M)]
    blocks = collections.defaultdict(list)
    for i, (_, body, nums) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(E.text)
        h = E.text.find(HEAD, body, end)
        end = h if h >= 0 else end
        m = re.compile(stop, re.M).search(E.text, body, end)      # ترجمة الباب التالي ليست من شرح هذا الحديث
        end = m.start() if m else end
        words = collections.Counter(tokens(E.text[body:end]))
        for x in (nums if by_number else [None]):
            blocks[x].append((body, end, words))
    inv = collections.defaultdict(set)
    if not by_number:
        for j, (_, _, words) in enumerate(blocks[None]):
            for w in words:
                inv[w].add(j)
    out = []
    for n, r in enumerate(B.H):
        if n in B.cov:
            continue
        need = collections.Counter(B.full[n])
        weight = sum(B.idf(w) * c for w, c in need.items())
        if by_number:
            cand = blocks.get(printed(r), [])
        else:
            hit = collections.Counter(j for w in need if len(inv[w]) < 200 for j in inv[w])
            cand = [blocks[None][j] for j, _ in sorted(hit.items(), key=lambda x: (-x[1], x[0]))[:20]]
        scored = sorted(((sum(B.idf(w) * min(c, words[w]) for w, c in need.items()) / max(1, weight), -a, z)
                         for a, z, words in cand), reverse=True)
        if not scored or scored[0][0] < .9 or len(need) < 5:
            continue
        if not by_number and len(scored) > 1 and scored[0][0] - scored[1][0] < .03:
            continue
        _, a, z = scored[0]
        out.append((n, -a, z, ()))
    return out


def by_quotes(B, E):
    """عقود الزبرجد: «رقم - حديث: "لفظ"» تحت مسند كل صحابي. يُقبل إن كان اللفظ كله في المسند لصحابي واحد هو صاحب الترجمة."""
    out, who = [], []
    heads = [m.start() for m in re.finditer(HEAD, E.text)] + [len(E.text)]
    for a, z in zip(heads, heads[1:]):
        line, _, _ = E.text[a:z].partition("\n")
        line = line.replace(HEAD, "").strip()
        m = re.match(r"(?:مسند|حديث) ([^\"\d٠-٩]+)$", line)
        if m:
            who = [w for w in tokens(m[1]) if w not in ("بن", "ابن", "ابي", "ابو", "عبد", "الله", "بنت", "ام", "مسند")]
            continue
        m = re.match(r"[\d٠-٩]+ ?- ?حديث[^\"]{0,40}\"([^\"]+)", line)
        if not m or not who:
            continue
        nxt = re.compile(r"\n[\d٠-٩]+ ?- ?حديث").search(E.text, a + 1, z)
        z = nxt.start() if nxt else z
        lem = tuple(tokens(m[1]))
        if len(lem) < 3 or not B.good(lem, len(lem)) or B.info(lem) < 14 or len(tokens(E.text[a:z])) < len(lem) + 6:
            continue
        hold = B.holders(lem)
        names = {B.companion.get(n) for n in hold}
        if len(names) != 1 or None in names:
            continue
        for n in sorted(hold):
            if n not in B.cov and all(w in B.full[n] for w in who):
                out.append((n, a, z, lem))
    return out


FORMULA = set(tokens("حدثنا ثنا نا حدثني ثني اخبرنا انا اخبرني انبانا قال قالا قالوا ح"))


def aligned(a, b, k=5):
    """مواضع التقابل بين نصي نسختين من كتاب واحد: {موضع الكلمة في a: موضعها في b}، بترتيب واحد."""
    def unique(t):
        c = collections.Counter(zip(*(t[i:] for i in range(k))))
        return {g: i for i, g in enumerate(zip(*(t[i:] for i in range(k)))) if c[g] == 1}
    ub = unique(b)
    pairs = [(i, ub[g]) for g, i in unique(a).items() if g in ub]
    pairs.sort()
    tails, back, last = [], [], []              # أطول سلسلة متزايدة
    for n, (_, j) in enumerate(pairs):
        x = bisect.bisect_left(tails, j)
        back.append(last[x - 1] if x else -1)
        if x == len(tails):
            tails.append(j)
            last.append(n)
        else:
            tails[x], last[x] = j, n
    chain, n = [], last[-1] if last else -1
    while n >= 0:
        chain.append(pairs[n])
        n = back[n]
    out = {i + z: j + z for i, j in reversed(chain) for z in range(k)}
    marks = sorted(out.items())
    for (i, j), (x, y) in zip([(-1, -1)] + marks, marks + [(len(a), len(b))]):
        if 1 < x - i < 3000 and 1 < y - j < 3000:
            m = difflib.SequenceMatcher(None, a[i + 1:x], b[j + 1:y], autojunk=False)
            for p, q, size in m.get_matching_blocks():
                out.update((i + 1 + p + z, j + 1 + q + z) for z in range(size))
    return out


def by_sections(B, E):
    """نخب الأفكار: «ص:» قطعة من متن الكتاب، ثم «ش:» شرحها. يُقابل المتن كله بنصنا كلمة كلمة، ولكل قطعة أحاديثها."""
    marks = [(m.start(), m.end(), m[1]) for m in re.finditer(r"^\s*([صش]) ?: ?", E.text, re.M)]
    ends = [m[0] for m in marks[1:]] + [len(E.text)]
    words, where, sections = [], [], []
    for x, (_, body, kind) in enumerate(marks):
        if kind == "ص":
            t = [w for w in tokens(E.text[body:ends[x]]) if w not in FORMULA]
            words += t
            where += [len(sections)] * len(t)
            sharh = marks[x + 1][1:2] + (ends[x + 1],) if x + 1 < len(marks) and marks[x + 1][2] == "ش" else None
            sections.append(sharh)
    ours, owner = [], []
    for n, t in enumerate(B.full):
        t = [w for w in t if w not in FORMULA]
        ours += t
        owner += [n] * len(t)
    pair, free_a, free_b = {}, range(len(ours)), range(len(words))
    while True:                                 # ترتيب بعض الكتب يختلف بين النسختين: يُعاد التقابل فيما بقي
        got = aligned([ours[i] for i in free_a], [words[j] for j in free_b])
        if len(got) < 500:
            break
        pair.update((free_a[i], free_b[j]) for i, j in got.items())
        busy = collections.Counter(owner[i] for i in pair)
        size = collections.Counter(owner)
        used = set(pair.values())
        free_a = [i for i in range(len(ours)) if busy[owner[i]] < .2 * size[owner[i]]]
        free_b = [j for j in range(len(words)) if j not in used]
    at = collections.defaultdict(list)
    for i, n in enumerate(owner):
        at[n].append(pair.get(i))
    out = []
    for n in range(B.N):
        # صدر الحديث وحده، فقد يتبعه كلام الطحاوي في قطعة تالية
        for size, part in ((40, .85), (15, .9)):
            head = at[n][:size]
            got = [j for j in head if j is not None]
            if len(got) < max(4, part * len(head)):
                continue
            sec, c = collections.Counter(where[j] for j in got).most_common(1)[0]
            if c >= max(4, part * len(head)) and max(got) - min(got) <= 1.5 * len(head):
                break
        else:
            continue
        if sections[sec]:
            out.append((n, *sections[sec], ()))
    return out


QASTALLANI = r"^" + HEAD + r"?((?:[\d٠-٩]{1,4} ?- ?)+)(?=\s*(?:م ?-? ?)?[(«وبق])"
ZURQANI = r"^" + HEAD + r"?(?:([\d٠-٩]{1,4}(?: ?- ?[\d٠-٩]{1,4})?)\s*-\s*(?=\()|()(?=\(مالك[ ،:]*(?:عن|أنه|أن) ))"
NEXT_BAB = r"^" + HEAD + r"?\s*(?:[«(]?[\d٠-٩]+(?: ?م)?[»)]?\s*-?\s*)?(?:\(?بسم الله الرحمن الرحيم\)?[\s.]*)?(?:هذا\s*)?\(?\s*(?:باب|كتاب|أبواب)(?![\u0621-\u064a])"
NUKHAB = "شروح الحديث/نخب الأفكار في تنقيح مباني الأخبار في شرح معاني الآثار"      # مجلد فيه ملفان
PRINTED = "كتب الضبط/{0}/{0}.json"
EDITIONS = {
    "bukhari": [("irshad_alsari", 21701, by_blocks, {"mark": QASTALLANI, "stop": NEXT_BAB})],
    "malik": [("zurqani", 551, by_blocks, {"mark": ZURQANI, "stop": NEXT_BAB, "by_number": False})],
    "nasai": [("sindi_nasai", 522, by_marks, {}), ("suyuti_nasai", 360, by_marks, {})],
    "muslim": [("minhaj", 1711, by_marks, {"number": abd_al_baqi}),
               ("suyuti_muslim", "شروح الحديث/شرح السيوطي على مسلم.epub", by_marks, {"number": abd_al_baqi})],
    "ibnmajah": [("ibnmajah_three", 791, by_marks, {})],
    "abudawud": [("awn_almabud", 5760, by_marks, {}),
                 ("ibn_raslan", 131521, by_marks, {"mark": r"(?m)^([\d٠-٩]{1,4}) ?- ", "back": 4, "segment": r"(?m)^\("})],
    "tirmidhi": [("tuhfat_alahwadhi", 21662, by_marks, {}), ("arf_shadhi", 119, by_marks, {}),
                 ("qut_almughtadhi", 7562, by_marks, {})],
    "ahmad": [("uqud_alzabarjad", 14299, by_quotes, {})],
    "tahawi": [("nukhab_alafkar", NUKHAB, by_sections, {})],
}
IN_EXTERNAL = {"minhaj", "awn_almabud", "tuhfat_alahwadhi", "sindi_nasai"}   # في القاعدة: يُربط الموجود ولا يُكرر


def editions(B):
    """(الصفوف، روابط ما كان نصه في القاعدة)"""
    rows, found = [], {}
    grams = collections.defaultdict(set)
    if any(k in IN_EXTERNAL for k, *_ in EDITIONS[B.book]):
        for k, r in enumerate(B.S):
            t = tokens(r["text"])
            for g in zip(t, t[1:], t[2:], t[3:], t[4:]):
                grams[g].add(k)
    for work, src, method, opts in EDITIONS[B.book]:
        path = PRINTED.format(src) if isinstance(src, int) else src
        E = Edition(path, after_sep=work == "zurqani")
        got = collections.defaultdict(list)
        for n, a, z, run in method(B, E, **opts):
            text = tidy(re.split(r"\n\[[\d٠-٩]{1,5}\]", E.text[a:z])[0])      # رقم الحديث التالي
            if work in IN_EXTERNAL:
                t = tokens(text)[:80]
                g = list(zip(t, t[1:], t[2:], t[3:], t[4:]))
                c = collections.Counter(k for x in g for k in grams.get(x, ()))
                if c:
                    k, v = min(c.items(), key=lambda x: (-x[1], x[0]))
                    if (B.H[n]["id"], B.S[k]["ext"]) in REJECTED:
                        continue
                    if v >= .8 * len(g):
                        found.setdefault(n, (k, "edition", None, [run]))
                        continue
                    if v > .3 * len(g):       # بعضه في القاعدة: لا يُكرر ولا يُربط
                        continue
            got[n].append((a, text, run))
        same = {}
        for n in sorted(got):
            parts = got[n]
            row = {"work": work, "ids": [B.H[n]["id"]], "source": f"shamela:{src}" if isinstance(src, int) else "epub",
                   "ref": E.ref(parts[0][0])}
            if parts[0][2]:
                row["lemma"] = [" ".join(p[2]) for p in parts]
            row["text"] = "\n".join(p[1] for p in parts)
            first = same.setdefault((row["ref"], row["text"]), row)
            if first is not row:                  # شرح واحد لأحاديث: صف واحد
                first["ids"].append(B.H[n]["id"])
                continue
            rows.append((n, row))
    order = [w for w, *_ in EDITIONS[B.book]]
    rows.sort(key=lambda x: (x[0], order.index(x[1]["work"])))
    return [r for _, r in rows], found


def common(run, *texts):
    """أطول جزء من لفظ الدليل ورد متصلًا في النصين معًا كما هما."""
    texts = [" " + " ".join(t) + " " for t in texts]
    run = list(run)
    for size in range(len(run), len(run) // 2, -1):       # دون النصف لا يكفي دليلًا
        for a in range(len(run) - size + 1):
            part = " ".join(run[a:a + size])
            if all(f" {part} " in t for t in texts):
                return part
    return ""


def build(book):
    B = Book(book)
    linked = extend(B) if B.S else {}
    rows, found = editions(B)
    linked.update(found)          # موضعه في الطبعة أقوى من الاستدلال باللفظ
    out = []
    for n in sorted(linked):
        k, by, m, ev = linked[n]
        t, h = tokens(B.S[k]["text"]), B.full[n]
        x = {"id": B.H[n]["id"], "ext": B.S[k]["ext"], "by": by, "lemma": list(dict.fromkeys(filter(None, (common(r, t, h) for r in ev))))}
        if not x["lemma"]:            # لفظ الطبعة عند رقم الحديث، ونص القاعدة يخالفه في حرف
            assert by == "edition", x
            x["printed"] = [" ".join(r) for r in ev]
        if m is not None:
            x["near"] = B.H[m]["id"]
        out.append(x)
    DIR.mkdir(exist_ok=True)
    path = DIR / f"links-{book}.jsonl"
    if out:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in out)
    else:
        path.unlink(missing_ok=True)
    write(DIR / f"{book}.jsonl.gz", rows)
    return book, B.N - len(B.cov), collections.Counter(x["by"] for x in out), collections.Counter(r["work"] for r in rows)


if __name__ == "__main__":
    books = sys.argv[1:] or BOOKS
    with ProcessPoolExecutor(min(8, len(books))) as pool:
        for book, gap, a, b in pool.map(build, books):
            print(f"{book}: {gap} بلا شرح في القاعدة. الإلحاق {dict(a)}، والطبعات {dict(b)}")
