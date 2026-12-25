"""ملفات Excel ليراجع المالك تشكيل الكتب التسعة: مواضع خلاف تشكيلنا لتشكيل القاعدة الخارجية، وخانة للقرار.

    python -X utf8 -I scripts/vowels_review.py --build     # ينشئ «مراجعة التشكيل»/ ولا يمسها إن كان فيها قرار
    python -X utf8 -I scripts/vowels_review.py --read      # يعرض القرارات المكتوبة، ويكتبها في work/vowels-review.jsonl

لا يغيّر شيئًا في vowels/. والمجلد محلي لا يُرفع. والآيات خارج المقارنة، لأن ضبطها من المصحف.
"""
import argparse
import collections
import difflib
import gzip
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "مراجعة التشكيل"
BOOKS = {"bukhari": "صحيح البخاري", "muslim": "صحيح مسلم", "abudawud": "سنن أبي داود", "tirmidhi": "جامع الترمذي",
         "nasai": "سنن النسائي", "ibnmajah": "سنن ابن ماجه", "malik": "موطأ مالك", "darimi": "سنن الدارمي",
         "ahmad": "مسند أحمد"}
CHOICES = ["عندنا", "القاعدة", "كلاهما صحيح", "أخرى"]
REPEAT = 3                                   # الكلمة نفسها بالخلاف نفسه في هذا العدد فأكثر: قرار واحد
SHADDA, SUKUN, FATHATAN = "\u0651", "\u0652", "\u064b"
MARKS = set("\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652")
OTHER = re.compile("[\u0610-\u061a\u0653-\u065f\u0670\u0640\u06d6-\u06ed]")
FOLD = str.maketrans("أإآٱىةؤئ", "ااااىةوي")
WORD = re.compile("[\u0621-\u063a\u0640-\u0652\u0670\u0671]+")
PHRASES = {"\ufd40": "رحمه الله", "\ufd41": "رضي الله عنه", "\ufd42": "رضي الله عنها", "\ufd43": "رضي الله عنهم",
           "\ufd44": "رضي الله عنهما", "\ufd45": "رضي الله عنهن", "\ufd47": "عليه السلام", "\ufd48": "عليهم السلام",
           "\ufd49": "عليهما السلام", "\ufd4a": "عليه الصلاة والسلام", "\ufd4d": "عليها السلام",
           "\ufd4e": "تبارك وتعالى", "\ufdfe": "سبحانه وتعالى", "\ufdff": "عز وجل"}    # للعرض: خطوط Excel لا ترسم رموزها
SPAN = 9                                     # كلمات السياق في كل جهة


def shown(text):
    return re.sub("[\ufd40-\ufd4e\ufdfe\ufdff]", lambda m: PHRASES.get(m[0], m[0]), text)


def letters(word):
    """[حرف، حركاته] بعد نقل تنوين الفتح إلى الحرف الذي قبل الألف."""
    out = []
    for ch in OTHER.sub("", word):
        if ch not in MARKS:
            out.append([ch, set()])
        elif out:
            out[-1][1].add(ch)
    if len(out) > 1 and out[-1][0] in "اى" and FATHATAN in out[-1][1]:
        out[-1][1].discard(FATHATAN)
        out[-2][1].add(FATHATAN)
    return out


def key(word):
    return "".join(c for c, _ in letters(word)).translate(FOLD)


def compare(ours, theirs):
    """None إن اتفقا، وإلا نوع الخلاف: بنية، إعراب، يسير."""
    a, b = letters(ours), letters(theirs)
    if len(a) != len(b):
        return None
    last = len(a) - 1
    if last and FATHATAN in a[last - 1][1] | b[last - 1][1]:
        last -= 1
    kinds = set()
    for i, ((ch, p), (_, q)) in enumerate(zip(a, b)):
        if p - {SUKUN} == q - {SUKUN}:
            continue
        if i == 0 and p ^ q == {SHADDA}:                    # شدة الإدغام في أول الكلمة
            kinds.add("يسير")
        elif not p or not q:                                # علامة ناقصة عند أحد الطرفين
            kinds.add("يسير")
        elif i >= last and SUKUN in p | q:                  # تحريك الساكن قبل همزة الوصل، والوقف
            kinds.add("يسير")
        else:
            kinds.add("إعراب" if i >= last else "بنية")
    return next((k for k in ("بنية", "إعراب", "يسير") if k in kinds), None)


def job(args):
    book, part, parts = args
    ext = collections.defaultdict(list)
    with gzip.open(ROOT / f"external/text/{book}.jsonl.gz", "rt", encoding="utf-8") as f:
        for r in map(json.loads, f):
            if r["type"] == "hadith":
                for i in r["ids"]:
                    ext[i].append(r)
    rows, n = [], 0
    with open(ROOT / f"vowels/{book}.jsonl", encoding="utf-8") as f:
        for k, line in enumerate(f):
            if k % parts != part:
                continue
            r = json.loads(line)
            text, other = r["text_vowelled"], ext.get(r["id"])
            if not other:
                continue
            verses = [m.span() for m in re.finditer("﴿[^﴾]*﴾", text)]
            words = [m.span() for m in WORD.finditer(text)]
            keys, found, same = [key(text[s:e]) for s, e in words], {}, set()
            for x in other:
                xw = [m.span() for m in WORD.finditer(x["text"])]
                xk = [key(x["text"][s:e]) for s, e in xw]
                for i, j, size in difflib.SequenceMatcher(None, keys, xk, autojunk=False).get_matching_blocks():
                    if size < 2 < len(keys):
                        continue
                    for d in range(size):
                        (s, e), (xs, xe) = words[i + d], xw[j + d]
                        if any(a <= s < b for a, b in verses) or any(a <= xs < b for a, b in x.get("verses", [])):
                            continue
                        kind = compare(text[s:e], x["text"][xs:xe])
                        if kind is None:
                            same.add(i + d)
                            found.pop(i + d, None)
                        elif i + d not in same:
                            found[i + d] = (kind, x["text"][xs:xe])
            n += len(same) + len(found)
            for i, (kind, theirs) in sorted(found.items()):
                s, e = words[i]
                a, b = words[max(0, i - SPAN)][0], words[min(len(words) - 1, i + SPAN)][1]
                rows.append({"n": k, "id": r["id"], "w": i, "kind": kind, "ours": text[s:e], "theirs": theirs,
                             "before": ("… " if a else "") + " ".join(text[a:s].split()) + " ",
                             "after": " " + " ".join(text[e:b].split()) + (" …" if b < len(text) - 2 else "")})
    return book, rows, n


def collect():
    jobs = [("ahmad", p, 6) for p in range(6)] + [(b, 0, 1) for b in BOOKS if b != "ahmad"]
    rows, seen = {b: [] for b in BOOKS}, collections.Counter()
    with ProcessPoolExecutor(6) as pool:
        for book, part, n in pool.map(job, jobs):
            rows[book] += part
            seen[book] += n
    for b in rows:
        rows[b].sort(key=lambda r: (r["n"], r["w"]))
    return rows, seen


def group_key(r):
    """الكلمة بلا حركة آخرها إن اتفقا فيها: «الجَنازة» و«الجَنازةِ» كلمة واحدة."""
    a, b = letters(r["ours"]), letters(r["theirs"])
    if a[-1][1] == b[-1][1]:
        a[-1][1], b[-1][1] = set(), set()
    if len(a) > 1 and a[-2][1] == b[-2][1] and FATHATAN in a[-2][1]:
        a[-2][1], b[-2][1] = set(), set()
    show = lambda w: "".join(c + "".join(sorted(m, key=lambda x: x != SHADDA)) for c, m in w)
    return show(a), show(b)


SUFFIX = {"ه", "ها", "هم", "هما", "هن", "ك", "كم", "كما", "كن", "نا", "ي", "ني"}


def contextual(r):
    """هل يتوقف الضبط على السياق، فلا يكفي قرار واحد لمواضع الكلمة؟ (إنّ/أنّ، وتاء الفاعل، وإعراب ما قبل الضمير، والأدوات)"""
    a, b = letters(r["ours"]), letters(r["theirs"])
    if len(a) <= 2 or [c for c, _ in a] != [c for c, _ in b]:
        return True
    diff = [i for i, (x, y) in enumerate(zip(a, b)) if x[1] - {SUKUN} != y[1] - {SUKUN}]
    if a[-1][0] == "ت" and len(a) - 1 in diff:
        return True
    return any(i > 0 and "".join(c for c, _ in a[i + 1:]) in SUFFIX for i in diff)


def sheet(wb, title, heads, widths, rows, pick, first=False):
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as col
    from openpyxl.worksheet.datavalidation import DataValidation
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    ws.sheet_view.rightToLeft = True
    ws.append(heads)
    line = Side(style="thin", color="D9D9D9")
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[col(c)].width = w
        cell = ws.cell(1, c)
        cell.font = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E5F")
        cell.alignment = Alignment(horizontal="center", vertical="center", readingOrder=2)
    ws.row_dimensions[1].height = 26
    big, small = Font(name="Sakkal Majalla", size=18), Font(name="Segoe UI", size=11)
    mid = Alignment(horizontal="center", vertical="center", wrap_text=True, readingOrder=2)
    side = Alignment(horizontal="right", vertical="center", wrap_text=True, readingOrder=2)
    arabic = {"عندنا", "القاعدة", "السياق", "مثال", "النص", "الضبط الصحيح"}
    for row in rows:
        ws.append(row)
        for c, h in enumerate(heads, 1):
            cell = ws.cell(ws.max_row, c)
            cell.font = big if h in arabic else small
            cell.alignment = side if h in ("السياق", "مثال", "النص", "ملاحظتك") else mid
            cell.border = Border(bottom=line)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{col(len(heads))}{max(2, ws.max_row)}"
    if pick and rows:
        c = col(heads.index("قرارك") + 1)
        dv = DataValidation(type="list", formula1='"' + ",".join(CHOICES) + '"', allow_blank=True)
        dv.error, dv.errorTitle = "اختر من القائمة", "قرارك"
        ws.add_data_validation(dv)
        dv.add(f"{c}2:{c}{ws.max_row}")
        ws.conditional_formatting.add(f"A2:{col(len(heads))}{ws.max_row}",
                                      FormulaRule(formula=[f'${c}2<>""'], fill=PatternFill("solid", bgColor="E2F0D9")))
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def context(r):
    from openpyxl.cell.rich_text import CellRichText, TextBlock
    from openpyxl.cell.text import InlineFont
    red = InlineFont(rFont="Sakkal Majalla", sz=18, b=True, color="C00000")
    plain = InlineFont(rFont="Sakkal Majalla", sz=18)
    return CellRichText(*[TextBlock(f, t) for f, t in ((plain, shown(r["before"])), (red, r["ours"]), (plain, shown(r["after"]))) if t.strip()])


def known():
    """الأوجه المسجلة عندنا أثناء التشكيل: (معرّف، كلمة بلا حركات) ."""
    out = {}
    for line in open(ROOT / "disputes/vowels.jsonl", encoding="utf-8"):
        r = json.loads(line)
        out.update({(r["id"], key(w)): True for w in WORD.findall(r["quote"])})
    return out


HEADS = ["رقم الحديث", "عندنا", "القاعدة", "السياق", "نوع الخلاف", "مسجَّل وجهًا", "قرارك", "الضبط الصحيح", "ملاحظتك", "المعرّف"]
WIDTHS = [12, 20, 20, 78, 13, 13, 16, 20, 28, 22]
READ = """مراجعة تشكيل الكتب التسعة
=========================

كل سطر كلمة يختلف تشكيلها عندنا عن تشكيل قاعدتك. والكلمة في السياق باللون الأحمر.

كيف تراجع
1. ابدأ بالملف «1 - الكلمات المتكررة»: قرار واحد فيه يسري على كل مواضع الكلمة.
   وإن استثنيت موضعًا بعينه، فاكتب قراره في الورقة الثانية «كل مواضعها».
2. ثم افتح ملف أي كتاب. ولا يلزم إكمالها كلها، فراجع ما تشاء.
3. في عمود «قرارك» اختر من القائمة:
   عندنا        : تشكيلنا هو الصحيح
   القاعدة      : تشكيل القاعدة هو الصحيح
   كلاهما صحيح  : وجهان جائزان، فيبقى ما عندنا ويُسجَّل الآخر
   أخرى         : كلاهما خطأ، فاكتب الصواب في عمود «الضبط الصحيح»
4. احفظ الملف (Ctrl+S). والسطر الذي قررت فيه يصير أخضر.
5. ما تتركه فارغًا لا يتغير فيه شيء.

الأوراق في ملف كل كتاب (أسفل الشاشة)
- «خلاف»      : يختلف فيها المعنى أو الضبط، وهي الأهم.
- «فروق يسيرة» : علامة ناقصة عند أحد الطرفين، أو تحريك الساكن قبل همزة الوصل. ومراجعتها اختيارية.

مجلد «النص الكامل»: كل أحاديث الكتب التسعة بتشكيلنا. فإن رأيت خطأ وأنت تقرأ، فاكتبه في عمود «ملاحظتك».

تنبيه
- لا تغيّر عمود «المعرّف»، فبه يُعرف موضع الكلمة.
- الآيات خارج المراجعة، لأن ضبطها من المصحف.
- عمود «مسجَّل وجهًا»: «نعم» إن كنا سجلنا في هذه الكلمة وجهًا آخر من قبل.
- لا يتغير شيء في المشروع حتى تقول: طبّق قراراتي.

"""


def decisions():
    from openpyxl import load_workbook
    out = []
    for p in sorted(OUT.rglob("*.xlsx")):
        if p.name.startswith("~$"):
            continue
        wb = load_workbook(p, read_only=True)
        for ws in wb.worksheets:
            it = ws.iter_rows(values_only=True)
            heads = next(it, ())
            for row in it:
                r = {h: v for h, v in zip(heads, row) if v not in (None, "")}
                if any(r.get(h) for h in ("قرارك", "الضبط الصحيح", "ملاحظتك")):
                    out.append({"file": p.relative_to(OUT).as_posix(), "sheet": ws.title, **r})
        wb.close()
    return out


def full(book):
    from openpyxl import Workbook
    wb = Workbook()
    rows = []
    for line in open(ROOT / f"vowels/{book}.jsonl", encoding="utf-8"):
        r = json.loads(line)
        t = shown(r["text_vowelled"])
        for i in range(0, max(1, len(t)), 32000):               # حد الخلية في Excel
            rows.append([r["id"].split(":", 1)[1], t[i:i + 32000], None, r["id"]])
    sheet(wb, "النص", ["رقم الحديث", "النص", "ملاحظتك", "المعرّف"], [12, 130, 40, 22], rows, False, True)
    wb.save(OUT / "النص الكامل" / f"{BOOKS[book]}.xlsx")
    return book, len(rows)


def write_book(args):
    from openpyxl import Workbook
    n, book, rows = args
    alt = known()
    wb = Workbook()
    line = lambda r: [r["id"].split(":", 1)[1], r["ours"], r["theirs"], context(r), r["kind"],
                      "نعم" if (r["id"], key(r["ours"])) in alt else None, None, None, None, f"{r['id']}#{r['w']}"]
    sheet(wb, "خلاف", HEADS, WIDTHS, [line(r) for r in rows if r["kind"] != "يسير"], True, True)
    sheet(wb, "فروق يسيرة", HEADS, WIDTHS, [line(r) for r in rows if r["kind"] == "يسير"], True)
    wb.save(OUT / f"{n} - {BOOKS[book]}.xlsx")


def build():
    from openpyxl import Workbook
    if OUT.exists() and decisions():
        sys.exit("في المجلد قرارات مكتوبة، فلم يُمس. اقرأها أولًا بـ --read")
    (OUT / "النص الكامل").mkdir(parents=True, exist_ok=True)
    rows, seen = collect()
    groups = collections.defaultdict(list)
    for b, v in rows.items():
        for r in v:
            if r["kind"] == "بنية" and not contextual(r):
                groups[group_key(r)].append(r)
    big = sorted(((k, v) for k, v in groups.items() if len(v) >= REPEAT), key=lambda x: -len(x[1]))
    grouped = {(r["id"], r["w"]) for _, v in big for r in v}
    alt, table, places = known(), [], []
    for n, ((ours, theirs), v) in enumerate(big, 1):
        where = collections.Counter(BOOKS[r["id"].split(":")[0]] for r in v)
        table.append([len(v), ours, theirs, context(v[0]), "، ".join(f"{b} {c}" for b, c in where.most_common()),
                      "نعم" if any((r["id"], key(r["ours"])) in alt for r in v) else None, None, None, None, f"م{n}"])
        places += [[f"م{n}", r["ours"], r["theirs"], context(r), None, None, None, f"{r['id']}#{r['w']}"] for r in v]
    wb = Workbook()
    sheet(wb, "الكلمات المتكررة", ["المواضع", "عندنا", "القاعدة", "مثال", "الكتب", "مسجَّل وجهًا", "قرارك", "الضبط الصحيح", "ملاحظتك", "المعرّف"],
          [10, 20, 20, 70, 34, 13, 16, 20, 28, 10], table, True, True)
    sheet(wb, "كل مواضعها", ["رقم الكلمة", "عندنا", "القاعدة", "السياق", "قرارك", "الضبط الصحيح", "ملاحظتك", "المعرّف"],
          [12, 20, 20, 80, 16, 20, 28, 22], places, True)
    wb.save(OUT / "1 - الكلمات المتكررة.xlsx")
    rest = {b: [r for r in v if (r["id"], r["w"]) not in grouped] for b, v in rows.items()}
    with ProcessPoolExecutor(5) as pool:
        texts = [pool.submit(full, b) for b in BOOKS]
        list(pool.map(write_book, [(n, b, rest[b]) for n, b in enumerate(BOOKS, 2)]))
        sizes = dict(t.result() for t in texts)
    stat = {"مقابلة": sum(seen.values()), "متكررة": len(big), "مواضع المتكررة": len(places), "كتب": {}}
    info = ["العدد", f"- الكلمات المتكررة: {len(big):,} كلمة، في {len(places):,} موضعًا"]
    for b in BOOKS:
        hard = sum(r["kind"] != "يسير" for r in rest[b])
        stat["كتب"][b] = {"خلاف": hard, "يسير": len(rest[b]) - hard, "النص": sizes[b]}
        info.append(f"- {BOOKS[b]}: {hard:,} خلافًا، و{len(rest[b]) - hard:,} فرقًا يسيرًا")
    (OUT / "0 - اقرأني أولًا.txt").write_text(READ + "\n".join(info) + "\n", encoding="utf-8-sig", newline="\r\n")
    print(json.dumps(stat, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--read", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.build:
        build()
    if a.read:
        got = decisions()
        (ROOT / "work").mkdir(exist_ok=True)
        with open(ROOT / "work/vowels-review.jsonl", "w", encoding="utf-8", newline="\n") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in got)
        print(len(got), collections.Counter((r["file"], r.get("قرارك")) for r in got))


if __name__ == "__main__":
    main()
