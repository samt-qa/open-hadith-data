"""تصنيف أحكام العلماء (scripts/gradings.py): القائل، والقيد، والإسناد، وكلام غير صاحب الحكم."""
import gzip
import hashlib
import json
import re
import sys
import unittest
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from gradings import BY, G, GRADES, MARKS, OURS, classify, classify_quote, classify_tirmidhi, key, load_attribution, load_finals, load_fixes, load_misplaced, load_references, mark_final, read_external, tirmidhi  # noqa: E402
from hadith_ids import COLLECTIONS, load, load_extras  # noqa: E402

ISNAD = re.compile(rf"^(?:{G}) الإسناد(?!\w)")


NEW = ("differs", "also", "ref", "source", "scope", "part", "final")   # حقول أُضيفت 2026-12-28


@cache
def rows():
    return [json.loads(line) for p in sorted((ROOT / "gradings").glob("*.jsonl")) for line in p.read_text(encoding="utf-8").splitlines()]


def read_gz(p):
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


class Classify(unittest.TestCase):
    def test_isnad_is_not_the_hadith(self):
        self.assertEqual(classify("إسناده ضعيف")[:3], (None, "daif", None))
        self.assertEqual(classify("صحيح الإسناد")[:3], (None, "sahih", None))

    def test_exception_is_marked(self):
        self.assertTrue(classify("ضعيف دون قوله كذا فهو صحيح لغيره")[4])

    def test_each_part_has_its_own_ruling(self):
        self.assertIsNone(classify("إسناده ضعيف. وإلى نهاية الحديث إسناده صحيح")[1])


class Tirmidhi(unittest.TestCase):
    def test_limiting_clause_is_kept(self):
        words, text, limited = tirmidhi("قال أبو عيسى: هذا حديث حسن، وليس إسناده بمتصل. وفي الباب عن فلان.")
        self.assertEqual((words, limited), ("حسن", True))
        self.assertIn("ليس إسناده بمتصل", text)
        self.assertEqual(classify_tirmidhi(words, text)[3], ["munqati"])

    def test_first_ruling_is_the_one_on_this_hadith(self):
        self.assertEqual(tirmidhi("هذا حديث غريب. وحديث فلان حديث حسن صحيح.")[0], "غريب")


class Quote(unittest.TestCase):
    """عبارات المتقدمين الطويلة: لا يُؤخذ منها إلا ما يخص كتابنا."""

    def test_grade_after_our_book(self):
        self.assertEqual(classify_quote("رواه أبو داود بإسناد حسن.", OURS["abudawud"])[:3], (None, "hasan", None))
        self.assertEqual(classify_quote("هذا إسناد ضعيف؛ لضعف ليث بن أبي سليم.", OURS["ibnmajah"])[:3], (None, "daif", None))

    def test_weak_hadith_with_a_sound_chain_elsewhere_is_not_guessed(self):
        got = classify_quote("حديث ضعيف، رواه أبو داود وغيره، ورواه الشافعي بإسناد صحيح.", OURS["abudawud"])
        self.assertTrue(got[4])
        self.assertNotIn("sahih", got[:3])

    def test_grade_on_another_book_is_not_ours(self):
        text = "أخرجه الترمذي من حديث عبد الله بن عمرو بسند ضعيف، وقال: غريب، وهو عند الطبراني بسند جيد."
        self.assertEqual(classify_quote(text, OURS["tirmidhi"])[1], "daif")
        self.assertIsNone(classify_quote("رواه البيهقي بإسناد صحيح وابن ماجه.", OURS["ibnmajah"])[1])

    def test_grade_on_another_wording_is_not_ours(self):
        got = classify_quote('رويناه من حديث علي، وهو حديث موضوع والمعروف: "الثلاثة ركب"، رواه أبو داود، والترمذي.', OURS["tirmidhi"])
        self.assertEqual((got[:3], got[4]), ((None, None, None), True))

    def test_sound_isnad_is_not_a_sound_hadith(self):
        self.assertEqual(classify_quote("هذا حديث صحيح الإسناد، ولم يخرجاه", None)[:3], (None, "sahih", None))
        self.assertEqual(classify_quote("هذا حديث صحيح على شرط الشيخين، ولم يخرجاه", None)[0], "sahih")

    def test_symbols_of_suyuti(self):
        self.assertEqual(classify_quote("رمز له بالحسن.", None)[0], "hasan")

    def test_haythami_names_more_than_one_book(self):
        from gradings_classical import haythami_class
        both = {"ahmad", "bazzar"}
        self.assertEqual(haythami_class("رواه أحمد، والبزار، وإسناد أحمد صحيح.", "ahmad", both)[1], "sahih")
        self.assertIsNone(haythami_class("رواه أحمد، والبزار، وإسناد أحمد صحيح.", "bazzar", both)[1])
        self.assertEqual(haythami_class("رواه البزار، وإسناده حسن.", "bazzar", {"bazzar"})[1], "hasan")
        unclear = haythami_class("رواه أحمد والبزار، وإسناده حسن.", "ahmad", both)
        self.assertEqual((unclear[1], unclear[4]), (None, True))


class Files(unittest.TestCase):
    """فحوص على الملفات المبنية: ما وُجد خطؤه في مراجعة 2026-12-26 لا يعود."""

    def test_no_other_scholar_at_the_start(self):
        said = {"azami": "قال الألباني", "albani": "قال الأعظمي"}
        bad = [r["id"] for r in rows() if r["by"] in said and re.match(rf"[٠-٩ ]*{said[r['by']]}", MARKS.sub("", r["text"]))]
        self.assertEqual(bad, [])

    def test_ruling_on_the_isnad_is_not_put_on_the_hadith(self):
        bad = [r["id"] for r in rows() if ISNAD.match(MARKS.sub("", r["text"])) and r.get("general")]
        self.assertEqual(bad, [])

    def test_class_has_its_word_in_the_text(self):
        """تصنيف لا توجد كلمته في نص الحكم خطأ، إلا المقتطع وما صُحّح بقيد."""
        fixed = {k for k, f in load_fixes().items() if "set" in f}
        also = {"daif": r"|ليس\b.*\bب(?:القوي|ذاك)|له بالضعف|ضغيف", "sahih": "|له بالصحة", "hasan": "|له بالحسن",
                "mawdu": "|كذب", "daif_jiddan": "|ضعيف الإسناد جدا"}   # الرموز من الجامع الصغير
        word = {k: re.compile(p + also.get(k, "")) for p, k in GRADES}
        bad = []
        for r in rows():
            if r.get("truncated") or (r["id"], r["by"]) in fixed:
                continue
            t = MARKS.sub("", r["text"])
            bad += [(r["id"], k) for k in {r.get("hadith"), r.get("isnad"), r.get("general")} - {None} if not word[k].search(t)]
        self.assertEqual(bad, [])

    # صفوف الطبعات كما كانت قبل ضم القاعدة الخارجية وكتب المتقدمين: عددها وبصمتها.
    # إن تغيرت عمدًا (قيد جديد في grading-fixes.json، أو تصحيح في التصنيف) فراجع الفرق ثم حدّث البصمة.
    EDITION = {
        "abudawud": (5172, "5f9ecf312b7db3ff"),
        "abuyala": (7081, "ff2c436efaee85e0"),
        "adabmufrad": (1324, "dbea996fa21b2646"),
        "ahmad": (27000, "5b67fd75475ebfc1"),
        "darimi": (3377, "50275e68b55754a4"),
        "hakim": (8037, "28f6444c79395d21"),
        "ibnabishaybah": (20637, "41f3c82423e5b5b2"),
        "ibnhibban": (6308, "f915f84af9a4556f"),
        "ibnkhuzaymah": (1582, "66a5e4ad75d373f6"),
        "ibnmajah": (4298, "89ae16cf09ae42ae"),
        "tirmidhi": (3377, "cadbb50b99ab30ad"),
    }

    def test_edition_rows_are_as_they_were(self):
        got = defaultdict(list)
        for r in rows():
            if "source" not in r:
                got[r["id"].split(":")[0]].append(json.dumps({k: v for k, v in r.items() if k not in NEW}, ensure_ascii=False, separators=(",", ":")))
        self.assertEqual({b: (len(x), hashlib.sha256("\n".join(x).encode()).hexdigest()[:16]) for b, x in got.items()}, self.EDITION)

    @unittest.skipUnless((ROOT / "external").exists(), "external/ في مستودع خاص")
    def test_every_external_ruling_is_here(self):
        """كل حكم في external/ موجود على أحد معرّفاته بلفظه: صفًّا، أو في `also`، أو جزءًا من عبارة طبعتنا."""
        said = defaultdict(list)
        cut = set()
        for r in rows():
            said[r["id"], r["by"]] += [key(r["text"]).replace(" ", "")] + [key(x).replace(" ", "") for x in r.get("also", [])]
            if r.get("truncated"):
                cut.add((r["id"], r["by"]))
        missing, n, moved = [], 0, load_attribution()
        for kind in ("rulings", "rulings-modern", "rulings-unattributed"):
            for p in (ROOT / "external" / kind).glob("*.jsonl.gz"):
                for r in read_external(p, moved):
                    n += 1
                    by, t = r["by"] or "unattributed", key(r["text"]).replace(" ", "")
                    if not any((i, by) in cut or any(t in x for x in said[i, by]) for i in r["ids"]):
                        # أو العبارة نفسها بالدرجة نفسها مع إضافة عندهم، وهي على حديث أخيه في السجل الواحد
                        missing.append(r["ext"])
        self.assertGreater(n, 30000)
        self.assertEqual(missing, [])

    def test_each_author_is_quoted_from_his_own_book(self):
        """«الجامع الصغير» للسيوطي و«مصباح الزجاجة» للبوصيري: خلطت بينهما القاعدة في 11 حكمًا، وصُحّحت بقيود attribution."""
        book = {"busiri": "الجامع الص", "suyuti": "مصباح الزجاجة"}   # مرجع لا يكون لصاحبه
        self.assertEqual([r["id"] for r in rows() if r["by"] in book and (book[r["by"]] in r.get("ref", "") or r["by"] == "busiri" and "رمز له" in r["text"])], [])
        by = {(r["id"], r["by"], r.get("ref")) for r in rows()}
        for f in load_attribution().values():
            self.assertIn((f["id"], f["to"], " ".join(f["ref"].split())), by)

    @unittest.skipUnless((ROOT / "external").exists(), "external/ في مستودع خاص")
    def test_unattributed_stays_unattributed(self):
        n = sum(len(r["ids"]) for p in (ROOT / "external" / "rulings-unattributed").glob("*.jsonl.gz") for r in read_gz(p))
        got = [r for r in rows() if r["by"] == "unattributed"]
        self.assertTrue(all(r["source"] == "external-db" for r in got))
        self.assertLessEqual(len(got), n)
        self.assertGreater(len(got), n * .99)

    def test_ids_exist(self):
        books = {r["id"].split(":")[0] for r in rows()}
        self.assertLessEqual(books, set(COLLECTIONS))
        ids = {r["id"] for b in books for r in load(b) if r.get("id")} | {r["id"] for b in books for r in load_extras(b)}
        self.assertEqual({r["id"] for r in rows()} - ids, set())

    def test_no_row_twice(self):
        same = Counter((r["id"], r["by"], key(r["text"])) for r in rows() if "source" in r)
        self.assertEqual([k for k, n in same.items() if n > 1], [])

    def test_differs_has_what_it_differs_from(self):
        his = defaultdict(list)
        for r in rows():
            his[r["id"], r["by"]].append(r)
        for r in rows():
            if r.get("differs"):
                self.assertTrue(any(o.get(k) and r.get(k) and o[k] != r[k] for o in his[r["id"], r["by"]] for k in ("hadith", "isnad", "general")), r["id"])

    def test_final_ruling_of_albani(self):
        """حيث اختلفت كتبه: سطر واحد معلَّم بحكمه الأخير، والحكم الآخر باقٍ، وما لم يُحسم بلا علامة."""
        want = {i: {k: f["final"][k] for k in ("basis", "verdict", "evidence")} for i, f in load_finals().items() if "final" in f}
        got = [r for r in rows() if "final" in r]
        self.assertEqual({r["id"]: r["final"] for r in got}, want)
        self.assertEqual((len(got), {r["by"] for r in got}), (201, {"albani"}))
        self.assertEqual(Counter(f["basis"] for f in want.values()), {"stated": 51, "later-work": 74, "likely": 76})
        his = defaultdict(list)
        for r in rows():
            if r["by"] == "albani" and r["id"] in load_finals():
                his[r["id"]].append(r)
        one = {i: L[0] for i, L in his.items() if len(L) < 2}
        self.assertEqual([i for i, r in one.items() if r.get("source") != "external-db"], ["abudawud:457"])   # الحكم المخالف فيه لفظ قديم في الكتاب نفسه
        # وما ليس له في النسائي والترمذي إلا سطر واحد فحكمه القديم في أول مرجعه، ولذلك معه qualified
        self.assertEqual([i for i, r in one.items() if i != "abudawud:457" and not (r["qualified"] and re.match(G, r["ref"]))], [])
        self.assertEqual({i.split(":")[0] for i in one} - {"abudawud"}, {"nasai", "tirmidhi"})
        by = {r["id"]: r for r in got}
        self.assertEqual((by["abudawud:4782"]["hadith"], by["tirmidhi:811"]["hadith"], by["abudawud:3680"]["hadith"]), ("daif", "shadh", "sahih"))
        self.assertNotIn("ibnmajah:2306", by)
        self.assertEqual(len(set(load_finals()) - set(by)), 11)
        self.assertEqual([i for i, L in his.items() if i not in by and not any(r.get("differs") for r in L)], [])

    def test_final_must_name_one_row(self):
        L = [{"id": "x:1", "by": "albani", "hadith": "sahih"}, {"id": "x:1", "by": "albani", "hadith": "daif", "ref": "أ (1) | ب (2)", "source": "albani-works"}]
        f = {"id": "x:1", "final": {"row": "ب (2)", "basis": "stated", "verdict": "ضعيف", "evidence": "ب 2"}}
        mark_final(f, L)
        self.assertEqual([("final" in o, o.get("differs")) for o in L], [(False, None), (True, True)])
        with self.assertRaises(SystemExit):
            mark_final({**f, "final": {**f["final"], "row": "ج (3)"}}, L)
        L = [{"id": "x:1", "by": "albani", "hadith": "daif"}, {"id": "x:1", "by": "albani", "hadith": "sahih", "source": "external-db"}]
        mark_final({**f, "final": {**f["final"], "row": "external"}}, L)
        self.assertEqual(["final" in o for o in L], [False, True])
        L[1].pop("final")
        mark_final({**f, "final": {**f["final"], "row": "edition"}}, L)
        self.assertEqual(["final" in o for o in L], [True, False])
        with self.assertRaises(SystemExit):
            mark_final({**f, "final": {**f["final"], "row": "own"}}, L)

    def test_rulings_put_on_the_neighbour_are_moved_back(self):
        """وضعت القاعدة حكم الحديث على جاره. ولا يبقى بعد التصحيح حكم يخالفه."""
        ids, got = {i for f in load_misplaced().values() for i in f.get("ids", [f["id"]])}, defaultdict(set)
        for r in rows():
            if r["by"] == "albani" and r["id"] in ids:
                got[r["id"]].add(r.get("hadith") or r.get("isnad"))
                self.assertNotIn("differs", r, r["id"])
        self.assertEqual(got, {"nasai:1251": {"daif"}, "nasai:1252": {"sahih"}, "nasai:5462": {"sahih"}, "nasai:5463": {"daif"}, "nasai:3857": {"daif"}, "nasai:3858": {"sahih"},
                               "abudawud:3808": {"sahih"}, "abudawud:3809": {"daif"}, "abudawud:3810": {"daif"},
                               "abudawud:671": {"sahih"}, "abudawud:767": {"hasan"}, "abudawud:768": {"hasan"}, "abudawud:1404": {"sahih"}, "abudawud:1405": {"sahih"},
                               "abudawud:1008": {"sahih", None}, "abudawud:1009": {"sahih", None}, "abudawud:1010": {"sahih", None}, "abudawud:1011": {"shadh", None}, "abudawud:1013": {"sahih", None},
                               "abudawud:1471": {"hasan_sahih"}, "abudawud:2245": {"sahih"}, "abudawud:4388": {"sahih"},
                               "tirmidhi:1144": {"daif"}, "tirmidhi:1322": {"daif"}, "tirmidhi:2392": {"sahih"}})

    def test_ruling_moved_to_its_hadith_is_the_one_our_edition_has_there(self):
        his = defaultdict(set)
        for r in rows():
            if r["by"] == "albani":
                his[r["id"]] |= {key(x) for x in [r["text"], *r.get("also", [])]}
        moves = [f for f in load_misplaced().values() if "move" in f]
        self.assertEqual((len(moves), [f["ext"] for f in moves if key(f["from"]) not in his[f["move"]] or f["move"] in f.get("ids", [f["id"]])]), (7, []))
        self.assertEqual([f["ext"] for f in moves if any(key(f["from"]) in his[i] for i in f.get("ids", [f["id"]]))], [])

    def test_reference_of_another_hadith_is_replaced(self):
        want = {f["id"]: f["to"] for f in load_references().values()}
        got = {r["id"]: r["ref"] for r in rows() if r["by"] == "albani" and r["id"] in want}
        self.assertEqual((len(want), got), (3, want))

    def test_every_scholar_and_source_is_documented(self):
        readme = (ROOT / "gradings" / "README.md").read_text(encoding="utf-8")
        for v in {r["by"] for r in rows()} | {r["source"] for r in rows() if "source" in r} | set(NEW):
            self.assertIn(f"`{v}`", readme)
        self.assertLessEqual({r["by"] for r in rows()}, set(BY))

    def test_scope_and_part_are_only_on_rulings_from_other_works(self):
        self.assertEqual([r["id"] for r in rows() if ("scope" in r or "part" in r) and r.get("source") in (None, "external-db")], [])

    def test_classical_rows_come_from_the_extracted_files(self):
        want = Counter(r["id"].split(":")[0] + " " + r["by"] for d in ("gradings-classical", "gradings-albani") for p in (ROOT / "decisions" / d).glob("*.jsonl.gz") for r in read_gz(p))
        got = Counter(r["id"].split(":")[0] + " " + r["by"] for r in rows() if r.get("source") not in (None, "external-db"))
        self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
