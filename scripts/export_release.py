"""يبني إصدار البيانات العام open-hadith-data في build/release/.

الاستعمال:
    python -I scripts/export_release.py                 # الافتراضي: النص بلا حركات
    python -I scripts/export_release.py --keep-vowels   # نسخة مشكولة في build/release-vowelled/

المخرجات: jsonl/<col>.jsonl.gz، وcsv/<col>.csv.gz، وextras/<col>.jsonl.gz، وsharh/<col>.jsonl.gz، وopen-hadith-data.sqlite (مع FTS5)،
وmanifest.json، وopen-hadith-data-<version>.zip.

الروابط بين الكتب من links/، وأحكام العلماء منسوبة إليهم من gradings/ (لا من حقل grades الخام).
والشروح من scripts/sharh.py، في ملفات مستقلة لا داخل سجل الحديث. وحقل sharh المحظور في السجل شيء آخر: شرح محقق الطبعة.

قواعد الحقوق: السجل يُبنى بقائمة بيضاء من الحقول، ثم يُفحص آليًّا فلا يدخله حقل محظور
(notes، grades، sharh، meter، colophon، text_source، editor_omitted، from_margin)؛ ويفشل البناء إن وُجد.
التشكيل من عمل محققي الطبعات، فالافتراضي إزالته من كل نص (text، isnad، matn، العناوين، أسماء الرواة).
أما text_vowelled في الكتب التسعة فمن تشكيل المشروع في vowels/، لا من الطبعات. ويفشل البناء إن خالفت حروفه text.
"""
import argparse
import csv
import datetime
import gzip
import hashlib
import io
import json
import re
import shutil
import sqlite3
import sys
import zipfile
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from disputes import load as load_disputes  # noqa: E402
from hadith_ids import COLLECTIONS, load, load_extras  # noqa: E402
import sharh  # noqa: E402

VERSION = "0.13.0"
# معاجم الرواة المكتملة، وملفات ربط الكتب التي لا وسم في نصها
NAME_BOOKS = ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik", "darimi", "ahmad"]
LINK_BOOKS = ["abudawud", "ibnmajah", "malik", "darimi", "ahmad"]
EXPECTED_TOTAL = 256051  # منها 113 مضافة (decisions/added-hadiths.json)، و4,334 من طبعات أخرى (decisions/added-editions/)، و241 فُصلت عما قبلها (source-fixes.json)
FORBIDDEN = {"notes", "grades", "sharh", "meter", "colophon", "text_source", "editor_omitted", "from_margin"}

AR_NAMES = {
    "bukhari": "صحيح البخاري", "muslim": "صحيح مسلم", "abudawud": "سنن أبي داود",
    "tirmidhi": "سنن الترمذي", "nasai": "سنن النسائي (المجتبى)", "ibnmajah": "سنن ابن ماجه",
    "malik": "موطأ مالك", "darimi": "مسند الدارمي", "ahmad": "مسند أحمد",
    "tabaranikabir": "المعجم الكبير للطبراني", "tabaraniawsat": "المعجم الأوسط للطبراني",
    "tabaranisaghir": "المعجم الصغير للطبراني", "tayalisi": "مسند أبي داود الطيالسي",
    "humaydi": "مسند الحميدي", "ibnjarud": "المنتقى لابن الجارود", "adabmufrad": "الأدب المفرد",
    "tahawi": "شرح معاني الآثار", "nasaikubra": "السنن الكبرى للنسائي",
    "ibnabishaybah": "مصنف ابن أبي شيبة", "hakim": "المستدرك على الصحيحين",
    "daraqutni": "سنن الدارقطني", "ibnkhuzaymah": "صحيح ابن خزيمة",
    "ibnhibban": "صحيح ابن حبان (الإحسان)", "abdurrazzaq": "مصنف عبد الرزاق",
    "bayhaqi": "السنن الكبرى للبيهقي", "abuyala": "مسند أبي يعلى", "bazzar": "مسند البزار",
}
# طبعات غير مدرجة في MANIFEST.tsv (الاسم من Docs/hadith-pilot-spec.md 13.3)
EDITION_FALLBACK = {1681: "صحيح البخاري - ط السلطانية (مصوّرة طوق النجاة)"}

# الحركات وعلامات الضبط: تنوين وفتحة وضمة وكسرة وشدة وسكون وما يلحقها، والألف الخنجرية، وعلامات المصحف
HARAKAT = re.compile("[ؐ-ًؚ-ٰٟۖ-ۜ۟-۪ۨ-ۭ࣓-ࣿ]")
TATWEEL = "ـ"
ALEF = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", TATWEEL: None})
WS = re.compile(r"\s+")


def strip_vowels(s):
    return HARAKAT.sub("", s) if isinstance(s, str) else s


def normalize(s):
    """text_plain: بلا حركات ولا تطويل، أ إ آ ٱ ← ا، ى ← ي، ة ← ه، مسافات موحدة."""
    if not s:
        return "" if s is not None else None
    return WS.sub(" ", HARAKAT.sub("", s).translate(ALEF)).strip()


def has_forbidden(obj):
    """يعيد أول مفتاح محظور في أي مستوى من الكائن، أو None."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN:
                return k
            f = has_forbidden(v)
            if f:
                return f
    elif isinstance(obj, list):
        for v in obj:
            f = has_forbidden(v)
            if f:
                return f
    return None


def load_matn_splitter():
    try:
        from matn import split  # scripts/matn.py
        return split
    except Exception as e:  # غير موجود بعد أو فشل استيراده
        print(f"تنبيه: تعذّر استيراد scripts/matn.py ({type(e).__name__}: {e}); "
              "isnad وmatn وmatn_confidence ستكون فارغة، وأعد البناء بعد اكتماله.")
        return None


def load_concordance(path):
    conc = {}
    if not path.exists():
        print(f"تنبيه: {path.relative_to(ROOT)} غير موجود؛ الحقل refs سيكون {{}}.")
        return conc
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            conc.setdefault(d["id"], {}).update(d.get("refs") or {})
    print(f"concordance: {len(conc):,} سجلًّا من {path.relative_to(ROOT)}")
    return conc


def load_links():
    """روابط الكتب التسعة من links/parallels.jsonl (scripts/parallels.py)."""
    with open(ROOT / "links" / "parallels.jsonl", encoding="utf-8") as f:
        return {d.pop("id"): d for d in map(json.loads, f)}


def load_gradings(v):
    """أحكام العلماء منسوبة إليهم من gradings/ (scripts/gradings.py)."""
    out = {}
    for p in sorted((ROOT / "gradings").glob("*.jsonl")):
        with open(p, encoding="utf-8") as f:
            for d in map(json.loads, f):
                d["text"] = v(d["text"])
                if "ref" in d:
                    d["ref"] = v(d["ref"])
                if "also" in d:
                    d["also"] = [v(x) for x in d["also"]]
                out.setdefault(d.pop("id"), []).append(d)
    return out


def load_vowelled(col):
    """تشكيل المشروع لأحد الكتب التسعة من vowels/<col>.jsonl، أو None لغيرها."""
    if col not in NAME_BOOKS:
        return None
    with open(ROOT / "vowels" / f"{col}.jsonl", encoding="utf-8") as f:
        return {d["id"]: d["text_vowelled"] for d in map(json.loads, f)}


def vowelled(hid, text, vowels):
    """النص المشكول للحديث. يفشل البناء إن غاب أو خالفت حروفه text، إلا نصًّا فارغًا في المصدر."""
    if vowels is None or (not text and hid not in vowels):
        return None
    if strip_vowels(vowels.get(hid)) != text:
        sys.exit(f"خطأ: تشكيل {hid} غائب أو لا يطابق حروف النص")
    return vowels[hid]


def load_companions():
    """صحابي الحديث من links/companions.jsonl (scripts/companions.py)."""
    p = ROOT / "links" / "companions.jsonl"
    with open(p, encoding="utf-8") as f:
        return {d["id"]: {"id": d["narrator"], "name": d["name"]} for d in map(json.loads, f)}


_PROPHET = "(?:رسول الله|النبي|نبي الله) ?ﷺ"
SPEECH = re.compile(f"^(?:(?:ف?قال|يقول|سمعت|عن|أن) {_PROPHET}[ :،]*(?:أنه )?(?:قال|يقول)[ :،]+|(?:ف?قال|يقول) {_PROPHET}[ :،]+|(?:قال|قالت|يقول)[ :،]+){{1,3}}")


def taraf(matn, words=10):
    """طرف الحديث: أول المتن بلا حركات، بعد حذف «قال رسول الله ﷺ» ونحوها."""
    t = WS.sub(" ", re.sub("[«»\"“”()\\[\\]]", " ", strip_vowels(matn or ""))).strip(" :،.-")
    t = SPEECH.sub("", t + " ").strip(" :،.-") or t
    w = t.split()
    return " ".join(w[:words]).rstrip(" ،:.-") or None


def load_edition_names():
    names = dict(EDITION_FALLBACK)
    with open(ROOT / "base" / "shamela" / "MANIFEST.tsv", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            try:
                names.setdefault(int(row["id"]), row["name"])
            except (ValueError, KeyError):
                pass
    return names


def load_narrator_fixes():
    """تصحيح معرّفات رواة أخطأ فيها وسم المصدر (decisions/narrator-fixes.json)."""
    out = {}
    for f in json.loads((ROOT / "decisions" / "narrator-fixes.json").read_text(encoding="utf-8"))["fixes"]:
        out.setdefault(f["id"], []).append(f)
    return out


NARRATOR_FIXES = load_narrator_fixes()


def fix_narrators(r):
    """رواة السجل بعد تصحيح الوسم. يفشل إن لم يطابق التصحيحُ السجل."""
    ns = [dict(n) for n in r["narrators"]]
    for f in NARRATOR_FIXES.get(r["id"], []):
        n = ns[f["position"] - 1] if f["position"] <= len(ns) else {}
        if n.get("id") != f["from"] or strip_vowels(n["name"]) != f["name"]:
            sys.exit(f"خطأ: تصحيح الراوي لا يطابق السجل {r['id']}: {f['name']}")
        n["id"] = f["to"]
    return ns


def build_record(r, col, editions, split, conc, links, gradings, disputes, companions, vowels, keep_vowels, stats):
    v = (lambda s: s) if keep_vowels else strip_vowels
    printed = (r.get("numbers") or {}).get("printed") or []
    sid = r["source"].get("shamela")   # الفارغ: نص لم نجده إلا في القاعدة الخارجية
    isnad = matn = conf = method = None
    if split is not None:
        try:
            res = split(r) or {}
            isnad, matn = res.get("isnad"), res.get("matn")
            conf, method = res.get("confidence"), res.get("method")
        except Exception as e:
            stats["split_errors"] += 1
            if stats["split_errors"] <= 3:
                print(f"تنبيه: split فشل في {r['id']}: {type(e).__name__}: {e}")
    stats["matn_confidence"][str(conf)] += 1
    stats["matn_method"][str(method)] += 1
    corrections = [
        {"item": c.get("item") or (c.get("decision") or {}).get("rule") or c.get("diff_id"),
         "witnesses": c.get("witnesses") or ([c["source"]] if c.get("source") else [])}
        for c in r.get("corrections") or []
    ]
    out = OrderedDict()
    out["id"] = r["id"]
    out["collection"] = col
    out["number"] = printed[0] if printed else None
    out["numbers"] = r.get("numbers") or {}
    out["kitab"] = {"n": r["kitab"]["n"], "title": v(r["kitab"]["title"])}
    out["bab"] = {"n": r["bab"]["n"], "title": v(r["bab"]["title"])}
    out["loc"] = r.get("loc") or []
    out["edition"] = {"shamela_id": sid, "name": editions.get(sid) if sid else r["source"]["external"]}
    out["text"] = v(r["text"])
    tv = vowelled(r["id"], strip_vowels(r["text"]), vowels)
    if tv is not None:
        out["text_vowelled"] = tv
    out["text_plain"] = normalize(r["text"])
    out["isnad"] = v(isnad)
    out["matn"] = v(matn)
    out["matn_confidence"] = conf
    out["matn_method"] = method
    if matn:
        out["taraf"] = taraf(matn)
    if r["id"] in companions:
        out["companion"] = companions[r["id"]]
    if r.get("narrators"):
        out["narrators"] = [{"id": n["id"], "name": v(n["name"])} for n in fix_narrators(r)]
    out["refs"] = conc.get(r["id"], {})
    if r["id"] in links:
        out["links"] = links[r["id"]]
    if r["id"] in gradings:
        out["gradings"] = gradings[r["id"]]
    if r["id"] in disputes:   # وفيه كلمات مشكولة من ضبط المشروع لا من ضبط المحققين
        out["disputes"] = disputes[r["id"]]
    out["verse_refs"] = r.get("verse_refs") or []
    if "taqasim" in r:
        out["taqasim"] = r["taqasim"]
    if "abdullah_mark" in r:
        out["abdullah_mark"] = r["abdullah_mark"]
    if "duplicate_fragment" in r:
        out["duplicate_fragment"] = [v(x) for x in r["duplicate_fragment"]]
    if "spelling" in r:
        out["spelling"] = r["spelling"]
    if "added" in r:
        out["added"] = r["added"]
    out["corrected"] = bool(corrections)
    out["corrections"] = corrections
    bad = has_forbidden(out)
    if bad:
        sys.exit(f"خطأ: الحقل المحظور «{bad}» في السجل {r['id']}")
    if not keep_vowels and HARAKAT.search(out["text"] or ""):
        sys.exit(f"خطأ: حركات باقية في text للسجل {r['id']}")
    return out


CSV_COLS = ["id", "collection", "number", "kitab_n", "kitab_title", "bab_n", "bab_title", "juz", "page",
            "edition_id", "text", "text_plain", "isnad", "matn", "matn_confidence", "matn_method",
            "corrected"]


def flat(rec):
    loc0 = rec["loc"][0] if rec["loc"] else {}
    return {
        "id": rec["id"], "collection": rec["collection"], "number": rec["number"],
        "kitab_n": rec["kitab"]["n"], "kitab_title": rec["kitab"]["title"],
        "bab_n": rec["bab"]["n"], "bab_title": rec["bab"]["title"],
        "juz": loc0.get("juz"), "page": loc0.get("page"), "edition_id": rec["edition"]["shamela_id"],
        "text": rec["text"], "text_plain": rec["text_plain"], "isnad": rec["isnad"], "matn": rec["matn"],
        "matn_confidence": rec["matn_confidence"], "matn_method": rec["matn_method"],
        "corrected": int(rec["corrected"]),
    }


SCHEMA_SQL = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE collections (
  key TEXT PRIMARY KEY, name_ar TEXT NOT NULL, edition_id INTEGER, edition_name TEXT,
  hadith_count INTEGER NOT NULL, ord INTEGER NOT NULL);
CREATE TABLE hadiths (
  rowid INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, collection TEXT NOT NULL REFERENCES collections(key),
  ord INTEGER NOT NULL, number INTEGER, numbers TEXT NOT NULL,
  kitab_n INTEGER, kitab_title TEXT, bab_n INTEGER, bab_title TEXT,
  juz INTEGER, page INTEGER, loc TEXT NOT NULL, edition_id INTEGER,
  text TEXT NOT NULL, text_plain TEXT NOT NULL,
  isnad TEXT, matn TEXT, matn_plain TEXT, matn_confidence TEXT, matn_method TEXT,
  narrators TEXT, refs TEXT NOT NULL, verse_refs TEXT NOT NULL, extra TEXT,
  corrected INTEGER NOT NULL, corrections TEXT NOT NULL, taraf TEXT, companion_id, companion TEXT);
CREATE TABLE hadiths_vowelled (  -- تشكيل المشروع (vowels/) للكتب التسعة، لا تشكيل الطبعات؛ وبنزع حركاته يعود hadiths.text حرفًا بحرف
  hadith_id TEXT PRIMARY KEY REFERENCES hadiths(id), text_vowelled TEXT NOT NULL);
CREATE INDEX hadiths_col_num ON hadiths(collection, number);
CREATE INDEX hadiths_col_kitab ON hadiths(collection, kitab_n, bab_n);
CREATE TABLE kutub (
  collection TEXT NOT NULL, n INTEGER NOT NULL, title TEXT, hadith_count INTEGER NOT NULL,
  first_id TEXT, PRIMARY KEY (collection, n));
CREATE TABLE abwab (
  collection TEXT NOT NULL, kitab_n INTEGER NOT NULL, n INTEGER NOT NULL, title TEXT,
  hadith_count INTEGER NOT NULL, first_id TEXT, PRIMARY KEY (collection, kitab_n, n));
CREATE TABLE hadith_narrators (
  hadith_id TEXT NOT NULL, narrator_id INTEGER, name TEXT, position INTEGER NOT NULL,
  PRIMARY KEY (hadith_id, position));
CREATE INDEX hadith_narrators_nid ON hadith_narrators(narrator_id);
CREATE TABLE hadith_refs (hadith_id TEXT NOT NULL, system TEXT NOT NULL, value TEXT NOT NULL);
CREATE INDEX hadith_refs_sv ON hadith_refs(system, value);
CREATE INDEX hadith_refs_h ON hadith_refs(hadith_id);
CREATE TABLE hadith_books (  -- في أي الكتب التسعة وُجد الحديث نفسه عن الصحابي نفسه
  hadith_id TEXT PRIMARY KEY, books TEXT NOT NULL, book_count INTEGER NOT NULL, agreed_upon INTEGER NOT NULL);
CREATE TABLE hadith_links (  -- relation: same / unknown / shahid
  hadith_id TEXT NOT NULL, other_id TEXT NOT NULL, relation TEXT NOT NULL, score REAL,
  PRIMARY KEY (hadith_id, other_id)) WITHOUT ROWID;
CREATE TABLE gradings (
  hadith_id TEXT NOT NULL, scholar TEXT NOT NULL, text TEXT NOT NULL, hadith TEXT, isnad TEXT, general TEXT,
  flaws TEXT, qualified INTEGER NOT NULL, truncated INTEGER NOT NULL,
  ref TEXT, source TEXT, also TEXT, differs INTEGER NOT NULL,
  scope TEXT, part INTEGER NOT NULL, final TEXT);  -- source: NULL من طبعة الكتاب نفسها. scope=matn: الحكم على المتن لا على إسناد هذا الكتاب
CREATE INDEX gradings_h ON gradings(hadith_id);
CREATE TABLE narrators (  -- vowels/names/<collection>.jsonl؛ المعرّف قد يدل في كتابين على شخصين، فالمفتاح مركّب
  collection TEXT NOT NULL, id INTEGER NOT NULL,  -- عدد، أو نص taqrib-<رقم> أو ext-<رقم>
  name TEXT, name_vowelled TEXT, kunya TEXT, grade TEXT, tabaqa INTEGER, sahabi INTEGER,
  death_year INTEGER, death_basis TEXT, taqrib_no INTEGER, taqrib_text TEXT, same_as INTEGER,
  PRIMARY KEY (collection, id));
CREATE INDEX narrators_id ON narrators(id);
CREATE TABLE narrator_links (  -- vowels/names/links/: ربط حسبه المشروع لكتاب لا وسم في نصه؛ method سببه
  hadith_id TEXT NOT NULL, position INTEGER NOT NULL, name TEXT NOT NULL, narrator_id INTEGER, method TEXT, candidates TEXT,
  PRIMARY KEY (hadith_id, position));
CREATE INDEX narrator_links_nid ON narrator_links(narrator_id);
CREATE TABLE disputes (  -- مواضع فيها قول آخر غير ما اعتمدناه (disputes/README.md)
  hadith_id TEXT NOT NULL, kind TEXT NOT NULL, quote TEXT NOT NULL, occurrence INTEGER NOT NULL, verdict TEXT NOT NULL,
  reviewed INTEGER NOT NULL, adopted TEXT NOT NULL, others TEXT NOT NULL, note TEXT NOT NULL);
CREATE INDEX disputes_h ON disputes(hadith_id);
CREATE TABLE extras (  -- نصوص الأبواب والمعلقات وأقوال الأئمة: ليست من عدد الأحاديث
  id TEXT PRIMARY KEY, collection TEXT NOT NULL, kind TEXT NOT NULL, after_id TEXT, kitab_n INTEGER, kitab_title TEXT,
  bab_n INTEGER, bab_title TEXT, loc TEXT NOT NULL, edition_id INTEGER, counted_as TEXT, text TEXT NOT NULL, text_plain TEXT NOT NULL);
CREATE TABLE sharh_works (  -- كتب الشروح
  key TEXT PRIMARY KEY, collection TEXT NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL, death_year INTEGER, source TEXT NOT NULL);
CREATE TABLE sharh (  -- sharh/README.md؛ kind: hadith شرح حديث، bab شرح باب
  id INTEGER PRIMARY KEY, collection TEXT NOT NULL, n INTEGER NOT NULL, work TEXT NOT NULL REFERENCES sharh_works(key),
  kind TEXT NOT NULL, attribution TEXT NOT NULL, source TEXT NOT NULL, ref TEXT, ext TEXT, title TEXT, next_id TEXT,
  text TEXT NOT NULL, UNIQUE (collection, n));
CREATE TABLE sharh_hadiths (  -- link: source ربط المصدر نفسه، وغيره إلحاق حسبه المشروع
  hadith_id TEXT NOT NULL, sharh_id INTEGER NOT NULL REFERENCES sharh(id), link TEXT NOT NULL,
  PRIMARY KEY (hadith_id, sharh_id)) WITHOUT ROWID;
CREATE INDEX sharh_hadiths_s ON sharh_hadiths(sharh_id);
CREATE VIRTUAL TABLE hadiths_fts USING fts5(
  text_plain, matn_plain, content='hadiths', content_rowid='rowid', tokenize='unicode61');
"""


def j(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:,.1f} {u}" if u != "B" else f"{n} B"
        n /= 1024


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keep-vowels", action="store_true", help="نسخة مشكولة (في build/release-vowelled/)")
    ap.add_argument("--out", help="مجلد المخرجات")
    ap.add_argument("--date", help="تاريخ الإصدار YYYY-MM-DD (الافتراضي اليوم)")
    ap.add_argument("--only", nargs="*", help="كتب بعينها (للتجربة؛ يعطّل فحص العدد الكلي)")
    args = ap.parse_args()
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass

    out = Path(args.out) if args.out else ROOT / "build" / ("release-vowelled" if args.keep_vowels else "release")
    date = args.date or datetime.date.today().isoformat()
    cols = args.only or COLLECTIONS
    if out.exists():
        shutil.rmtree(out)
    (out / "jsonl").mkdir(parents=True)
    (out / "csv").mkdir()

    editions = load_edition_names()
    split = load_matn_splitter()
    conc = load_concordance(ROOT / "build" / "concordance.jsonl")
    links = load_links()
    disputes = load_disputes()
    companions = load_companions()
    gradings = load_gradings((lambda s: s) if args.keep_vowels else strip_vowels)

    db_path = out / "open-hadith-data.sqlite"
    db = sqlite3.connect(db_path)
    db.executescript("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;" + SCHEMA_SQL)

    stats = {"split_errors": 0, "matn_confidence": Counter(), "matn_method": Counter()}
    counts, eds, ids_seen, vowelled_counts = OrderedDict(), OrderedDict(), set(), OrderedDict()
    rowid = 0
    for ci, col in enumerate(cols):
        kutub, abwab, narr_rows, ref_rows, rows = OrderedDict(), OrderedDict(), [], [], []
        ed_ids = Counter()
        vowels, vowel_rows = load_vowelled(col), []
        jpath = out / "jsonl" / f"{col}.jsonl.gz"
        cpath = out / "csv" / f"{col}.csv.gz"
        with open(jpath, "wb") as jraw, gzip.GzipFile(fileobj=jraw, mode="wb", mtime=0) as jgz, \
                open(cpath, "wb") as craw, gzip.GzipFile(fileobj=craw, mode="wb", mtime=0) as cgz:
            jw = io.TextIOWrapper(jgz, encoding="utf-8", newline="\n")
            cw_t = io.TextIOWrapper(cgz, encoding="utf-8", newline="")
            cw = csv.DictWriter(cw_t, fieldnames=CSV_COLS)
            cw.writeheader()
            n = 0
            for r in load(col):
                if r.get("type") != "hadith":
                    continue
                rec = build_record(r, col, editions, split, conc, links, gradings, disputes, companions, vowels, args.keep_vowels, stats)
                if rec["id"] in ids_seen:
                    sys.exit(f"خطأ: معرّف مكرر {rec['id']}")
                ids_seen.add(rec["id"])
                n += 1
                rowid += 1
                ed_ids[rec["edition"]["shamela_id"]] += 1
                jw.write(j(rec) + "\n")
                fr = flat(rec)
                cw.writerow(fr)
                extra = {k: rec[k] for k in ("taqasim", "abdullah_mark", "duplicate_fragment", "spelling", "added") if k in rec}
                rows.append((
                    rowid, rec["id"], col, n, rec["number"], j(rec["numbers"]),
                    fr["kitab_n"], fr["kitab_title"], fr["bab_n"], fr["bab_title"], fr["juz"], fr["page"],
                    j(rec["loc"]), fr["edition_id"], rec["text"], rec["text_plain"],
                    rec["isnad"], rec["matn"], normalize(rec["matn"]), None if rec["matn_confidence"] is None
                    else str(rec["matn_confidence"]), rec["matn_method"],
                    j(rec["narrators"]) if "narrators" in rec else None, j(rec["refs"]), j(rec["verse_refs"]),
                    j(extra) if extra else None, int(rec["corrected"]), j(rec["corrections"]),
                    rec.get("taraf"), *((rec["companion"]["id"], rec["companion"]["name"]) if "companion" in rec else (None, None))))
                if "text_vowelled" in rec:
                    vowel_rows.append((rec["id"], rec["text_vowelled"]))
                kn, bn = rec["kitab"]["n"], rec["bab"]["n"]
                k = kutub.setdefault(kn, [rec["kitab"]["title"], 0, rec["id"]])
                k[1] += 1
                b = abwab.setdefault((kn, bn), [rec["bab"]["title"], 0, rec["id"]])
                b[1] += 1
                for pos, nr in enumerate(rec.get("narrators") or [], 1):
                    narr_rows.append((rec["id"], nr["id"], nr["name"], pos))
                for system, val in rec["refs"].items():
                    for x in (val if isinstance(val, list) else [val]):
                        ref_rows.append((rec["id"], system, str(x)))
            jw.flush(); jw.detach()
            cw_t.flush(); cw_t.detach()
        if vowels and len(vowels) != len(vowel_rows):
            sys.exit(f"خطأ: في vowels/{col}.jsonl {len(vowels):,} سجلًّا، ووُضع منها {len(vowel_rows):,}")
        vowelled_counts.update({col: len(vowel_rows)} if vowel_rows else {})
        sid = ed_ids.most_common(1)[0][0] if ed_ids else None
        counts[col] = n
        eds[col] = {"shamela_id": sid, "name": editions.get(sid)}
        db.executemany(f"INSERT INTO hadiths VALUES ({','.join('?' * 30)})", rows)
        db.executemany("INSERT INTO hadiths_vowelled VALUES (?,?)", vowel_rows)
        db.executemany("INSERT INTO kutub VALUES (?,?,?,?,?)",
                       [(col, kn, t, c, f) for kn, (t, c, f) in kutub.items()])
        db.executemany("INSERT INTO abwab VALUES (?,?,?,?,?,?)",
                       [(col, kn, bn, t, c, f) for (kn, bn), (t, c, f) in abwab.items()])
        db.executemany("INSERT INTO hadith_narrators VALUES (?,?,?,?)", narr_rows)
        db.executemany("INSERT INTO hadith_refs VALUES (?,?,?)", ref_rows)
        db.execute("INSERT INTO collections VALUES (?,?,?,?,?,?)",
                   (col, AR_NAMES.get(col, col), sid, editions.get(sid), n, ci + 1))
        print(f"{col:15} {n:7,}  ط {sid}")

    v = (lambda s: s) if args.keep_vowels else strip_vowels
    (out / "extras").mkdir()
    extras, extra_ids = OrderedDict(), set()
    for col in cols:
        es = [{**e, "kitab": {**e["kitab"], "title": v(e["kitab"]["title"])},
               "bab": {**e["bab"], "title": v(e["bab"]["title"])},
               "edition": {"shamela_id": e.pop("source")["shamela"]}, "text": v(e["text"]),
               "text_plain": normalize(e["text"])} for e in load_extras(col)]
        if not es:
            continue
        extras[col] = len(es)
        extra_ids |= {e["id"] for e in es}
        for e in es:                              # نصوص عدّها غيرنا أحاديث، ولها حكم
            if e["id"] in gradings:
                e["gradings"] = gradings[e["id"]]
        if has_forbidden(es):
            sys.exit(f"خطأ: حقل محظور في extras/{col}")
        with open(out / "extras" / f"{col}.jsonl.gz", "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as z:
            z.write("".join(j(e) + "\n" for e in es).encode("utf-8"))
        db.executemany("INSERT INTO extras VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       [(e["id"], col, e["kind"], e["after"], e["kitab"]["n"], e["kitab"]["title"], e["bab"]["n"],
                         e["bab"]["title"], j(e["loc"]), e["edition"]["shamela_id"], e.get("counted_as"), e["text"],
                         e["text_plain"]) for e in es])
    print("نصوص غير معدودة (extras):", dict(extras))

    lk = {k: d for k, d in links.items() if k in ids_seen}
    db.executemany("INSERT INTO hadith_books VALUES (?,?,?,?)",
                   [(k, j(d["books"]), len(d["books"]), int(d["agreed_upon"])) for k, d in lk.items()])
    db.executemany("INSERT INTO hadith_links VALUES (?,?,?,?)",
                   [(k, o, t, s) for k, d in lk.items() for t in ("same", "unknown") for o, s in d.get(t, {}).items()]
                   + [(k, o, "shahid", None) for k, d in lk.items() for o in d.get("shahid", [])])
    texts = ids_seen | extra_ids
    db.executemany("INSERT INTO gradings VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   [(k, g["by"], g["text"], g.get("hadith"), g.get("isnad"), g.get("general"),
                     j(g["flaws"]) if g.get("flaws") else None, int(g.get("qualified", False)), int(g.get("truncated", False)),
                     g.get("ref"), g.get("source"), j(g["also"]) if g.get("also") else None, int(g.get("differs", False)),
                     g.get("scope"), int(g.get("part", False)), j(g["final"]) if g.get("final") else None)
                    for k, L in gradings.items() if k in texts for g in L])
    db.executemany("INSERT INTO disputes VALUES (?,?,?,?,?,?,?,?,?)",
                   [(k, x["kind"], x["quote"], x["occurrence"], x["verdict"], int(x["reviewed"]), j(x["adopted"]),
                     j(x["others"]), x["note"]) for k, L in disputes.items() if k in ids_seen for x in L])
    (out / "sharh").mkdir()
    works = {k: w for k, w in sharh.works().items() if w["book"] in cols}
    db.executemany("INSERT INTO sharh_works VALUES (?,?,?,?,?,?)",
                   [(k, w["book"], w["title"], w["author"], w["death"], w["source"]) for k, w in works.items()])
    (out / "sharh" / "works.json").write_text(json.dumps(works, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    sharh_counts, sid = OrderedDict(), 0
    for col in (c for c in cols if c in sharh.BOOKS):
        rows = sharh.load(col)
        if {i for r in rows for i in r["ids"] + ([r["next"]] if "next" in r else [])} - texts:
            sys.exit(f"خطأ: معرّف في شروح {col} ليس في الأحاديث ولا في extras")
        if any(HARAKAT.search(r["text"] + r.get("title", "")) for r in rows):
            sys.exit(f"خطأ: حركات في شروح {col}، وتشكيل الطبعة لا يُنشر")
        sharh_counts[col] = {"rows": len(rows), "hadiths": len({i for r in rows for i in r["ids"]} & ids_seen)}
        with open(out / "sharh" / f"{col}.jsonl.gz", "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as z:
            z.write("".join(j(r) + "\n" for r in rows).encode("utf-8"))
        ids = range(sid + 1, sid + len(rows) + 1)
        sid += len(rows)
        db.executemany("INSERT INTO sharh VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       [(i, col, r["n"], r["work"], r["kind"], r["attribution"], r["source"], r.get("ref"), r.get("ext"),
                         r.get("title"), r.get("next"), r["text"]) for i, r in zip(ids, rows)])
        db.executemany("INSERT INTO sharh_hadiths VALUES (?,?,?)",
                       [(h, i, r.get("extended", {}).get(h, "source")) for i, r in zip(ids, rows) for h in r["ids"]])
    print("الشروح:", {c: x["hadiths"] for c, x in sharh_counts.items()})
    (out / "narrators" / "links").mkdir(parents=True)

    def pack(rel):
        """ينسخ ملفًّا من vowels/names مضغوطًا، ويعيد سطوره."""
        src = (ROOT / "vowels" / "names" / rel).read_bytes()
        with open(out / "narrators" / (rel + ".gz"), "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as z:
            z.write(src)
        return [json.loads(x) for x in src.decode("utf-8").splitlines()]

    known, same = {}, set()
    for b in NAME_BOOKS:
        ns = pack(f"{b}.jsonl")
        known[b] = {n["id"] for n in ns}
        same |= {n["same_as"] for n in ns if n.get("same_as") is not None}
        db.executemany("INSERT INTO narrators VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   [(b, n["id"], n["forms"][0]["text"] if n["forms"] else None, n["forms"][0]["vowelled"] if n["forms"] else None,
                     n.get("kunya"), n.get("grade"), n.get("tabaqa"), n.get("sahabi"), n.get("death_year"),
                     n.get("death_basis"), n.get("taqrib_no"), n.get("taqrib_text"), n.get("same_as")) for n in ns])
    if same - set().union(*known.values()):   # قد يكون المقصود في معجم كتاب آخر
        sys.exit("خطأ: same_as يشير إلى معرّف ليس في أي معجم")
    for b in LINK_BOOKS:
        ls = pack(f"links/{b}.jsonl")
        if any(HARAKAT.search(x["name"]) for r in ls for x in r["narrators"]):
            sys.exit(f"خطأ: أسماء مشكولة في ملف ربط {b}، وتشكيل الطبعة لا يُنشر")
        if any(x["id"] is not None and x["id"] not in known[b] for r in ls for x in r["narrators"]) \
                or (b in cols and {r["id"] for r in ls} - ids_seen):
            sys.exit(f"خطأ: معرّف في ملف ربط {b} ليس في المعجم أو الأحاديث")
        db.executemany("INSERT INTO narrator_links VALUES (?,?,?,?,?,?)",
                       [(r["id"], pos, x["name"], x["id"], x["by"], j(x["candidates"]) if x.get("candidates") else None)
                        for r in ls for pos, x in enumerate(r["narrators"], 1)])
    if not args.only and (len(lk) != len(links) or (set(disputes) | set(companions)) - ids_seen or set(gradings) - texts):
        sys.exit("خطأ: معرّفات في links أو gradings أو disputes ليست في الأحاديث")

    total = sum(counts.values())
    db.execute("INSERT INTO hadiths_fts(hadiths_fts) VALUES ('rebuild')")
    db.executemany("INSERT INTO meta VALUES (?,?)", [
        ("version", VERSION), ("date", date), ("vowels", "kept" if args.keep_vowels else "stripped"),
        ("total", str(total)), ("license", "CC BY 4.0 (structure); hadith texts public domain; commentaries and rulings not covered; see LICENSE-DATA.md")])
    db.commit()

    # ===== الفحوص =====
    problems = []
    if not args.only and total != EXPECTED_TOTAL:
        problems.append(f"العدد الكلي {total:,} لا يطابق {EXPECTED_TOTAL:,}")
    if len(ids_seen) != total:
        problems.append("المعرّفات غير فريدة")
    db_cols = {r[1] for t in ("hadiths", "collections", "kutub", "abwab", "hadith_narrators", "hadith_refs")
               for r in db.execute(f"PRAGMA table_info({t})")}
    if db_cols & FORBIDDEN:
        problems.append(f"أعمدة محظورة في SQLite: {db_cols & FORBIDDEN}")
    if db.execute("SELECT count(*) FROM hadiths").fetchone()[0] != total:
        problems.append("عدد صفوف hadiths لا يطابق")
    if "bukhari" in cols:
        hit = [r[0] for r in db.execute(
            "SELECT h.id FROM hadiths_fts f JOIN hadiths h ON h.rowid=f.rowid "
            "WHERE hadiths_fts MATCH 'انما الاعمال بالنيات' AND h.collection='bukhari' ORDER BY h.rowid")]
        print(f"FTS «انما الاعمال بالنيات» في البخاري: {len(hit)} نتيجة، أولها {hit[:3]}")
        if "bukhari:1" not in hit:
            problems.append("بحث FTS لم يجد bukhari:1")
    db.execute("PRAGMA optimize")
    db.close()
    with sqlite3.connect(db_path) as db2:
        db2.execute("VACUUM")
    # إعادة فحص jsonl.gz المكتوبة نفسها: لا مفتاح محظور في أي سجل
    rescanned = 0
    for col in cols:
        with gzip.open(out / "jsonl" / f"{col}.jsonl.gz", "rt", encoding="utf-8") as f:
            for line in f:
                bad = has_forbidden(json.loads(line))
                rescanned += 1
                if bad:
                    problems.append(f"حقل محظور {bad} في {col}")
                    break
    if rescanned != total:
        problems.append(f"أُعيد فحص {rescanned:,} سجلًّا لا {total:,}")
    if problems:
        sys.exit("فشل البناء:\n- " + "\n- ".join(problems))
    print(f"الفحوص: العدد {total:,} ok، المعرّفات فريدة ok، لا حقول محظورة ({rescanned:,} سجلًّا) ok")
    if split is None:
        print("تنبيه: matn وisnad فارغة (matn.py غير متاح).")
    if stats["split_errors"]:
        print(f"تنبيه: split فشل في {stats['split_errors']:,} سجلًّا.")

    # ===== README وLICENSE والبيان والحزمة =====
    shutil.copyfile(ROOT / "Docs" / "DATA.md", out / "README_DATA.md")
    shutil.copyfile(ROOT / "LICENSE-DATA.md", out / "LICENSE-DATA.md")
    files = sorted([p for p in out.rglob("*") if p.is_file()], key=lambda p: p.relative_to(out).as_posix())
    manifest = OrderedDict([
        ("name", "open-hadith-data"), ("version", VERSION), ("date", date),
        ("source", "https://github.com/samt-qa/open-hadith-data"),
        ("vowels", "kept" if args.keep_vowels else "stripped"),
        ("total", total), ("counts", counts), ("text_vowelled", vowelled_counts), ("extras", extras),
        ("gradings", {"rulings": sum(map(len, gradings.values())),
                      "hadiths": Counter(k.split(":")[0] for k in sorted(set(gradings) & ids_seen))}),
        ("sharh", sharh_counts), ("editions", eds),
        ("matn", {"splitter": "scripts/matn.py" if split else None,
                  "confidence": dict(stats["matn_confidence"]), "method": dict(stats["matn_method"])}),
        ("refs_source", "build/concordance.jsonl" if conc else None),
        ("excluded_fields", sorted(FORBIDDEN)),
        ("files", OrderedDict((p.relative_to(out).as_posix(),
                               {"bytes": p.stat().st_size, "sha256": sha256(p)}) for p in files)),
    ])
    with open(out / "manifest.json", "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    suffix = "-vowelled" if args.keep_vowels else ""
    zpath = out / f"open-hadith-data-{VERSION}{suffix}.zip"
    zdt = tuple(int(x) for x in date.split("-")) + (0, 0, 0)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in files + [out / "manifest.json"]:
            rel = p.relative_to(out).as_posix()
            zi = zipfile.ZipInfo(f"open-hadith-data-{VERSION}{suffix}/{rel}", date_time=zdt)
            zi.compress_type = zipfile.ZIP_STORED if p.suffix == ".gz" else zipfile.ZIP_DEFLATED
            with open(p, "rb") as src, z.open(zi, "w") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)

    print("\nالأحجام:")
    for p in sorted(out.rglob("*")):
        if p.is_file():
            print(f"  {human(p.stat().st_size):>10}  {p.relative_to(out).as_posix()}")
    print(f"sha256 الحزمة: {sha256(zpath)}")


if __name__ == "__main__":
    main()
