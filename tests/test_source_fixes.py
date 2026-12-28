"""اختبار إثبات التصحيحات في سجلاتها (attach_fixes): عنوان باب مضاف، وعنوان مغيَّر، وحديث."""
import pathlib
import sys
import types
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
from extract_shamela import Extractor, attach_fixes  # noqa: E402
from hadith_ids import assign_ids  # noqa: E402


def fix(find, replace, **kw):
    return {"collection": "x", "item": "i", "entry": 5, "find": find, "replace": replace,
            "witnesses": [], "decision": {"by": "owner"}, **kw}


def run(f, recs):
    attach_fixes(types.SimpleNamespace(fixes={f["entry"]: [f]}, fixes_applied=[f]), recs)


class AttachFixes(unittest.TestCase):
    def setUp(self):
        self.bab = {"type": "bab", "title": "بَابُ اللَّبَنِ", "source": {"entry": 5}}
        self.hadith = {"type": "hadith", "numbers": {"printed": [7]}, "source": {"entry": 5}, "text": "نص"}

    def test_inserted_title_before_number(self):
        run(fix("٧ - نص", '<span data-type="title" data-num="٣">بَابُ اللَّبَنِ</span>\n٧ - نص', title=True),
            [self.bab, self.hadith])
        self.assertEqual(len(self.bab["corrections"]), 1)
        self.assertNotIn("corrections", self.hadith)

    def test_title_without_tag(self):
        run(fix("بَابُ اللَّبَنِ\nحدثنا", "بَابُ اللَّبَنِ", title=True), [self.bab, self.hadith])
        self.assertEqual(self.bab["corrections"][0]["to"], "بَابُ اللَّبَنِ")

    def test_hadith_by_number(self):
        run(fix("نض", "نص", number=7), [self.bab, self.hadith])
        self.assertEqual(self.hadith["corrections"][0]["from"], "نض")

    def test_unnumbered_hadith_by_entry(self):
        bare = {"type": "hadith", "numbers": {"printed": [], "unnumbered": True}, "source": {"entry": 5}, "text": "نص"}
        run(fix("نض", "نص", unnumbered=True), [self.bab, self.hadith, bare])
        self.assertEqual(len(bare["corrections"]), 1)
        self.assertNotIn("corrections", self.hadith)

    def test_edge_space_is_kept(self):
        run(fix("فِيمَا", "فِيمَا ", number=7), [self.bab, self.hadith])
        self.assertEqual(self.hadith["corrections"][0]["from"], "فِيمَا")
        self.assertEqual(self.hadith["corrections"][0]["to"], "فِيمَا ")

    def test_mulhaq_by_its_number(self):
        a, b = ({"type": "hadith", "numbers": {"printed": [], "mulhaq": n}, "source": {"entry": 5}} for n in (28, 29))
        run(fix("نض", "نص", mulhaq=28), [a, b])
        self.assertEqual(len(a["corrections"]), 1)
        self.assertNotIn("corrections", b)

    def test_unknown_title_stops(self):
        with self.assertRaises(SystemExit):
            run(fix("أ", "باب آخر", title=True), [self.bab, self.hadith])


class AhmadEntries(unittest.TestCase):
    def extract(self, texts, fixes=()):
        ex = Extractor("ahmad", "25794")
        ex.body_start = 0
        for f in fixes:
            ex.fixes.setdefault(f["entry"], []).append(f)
        for i, t in enumerate(texts):
            ex.entry(i, {"vol": "1", "page": i + 1, "text": t})
        ex.finish()
        return [r for r in ex.records if r["type"] == "hadith"]

    def test_far_sub_number_at_line_start_splits(self):
        recs = self.extract([f"{n} - حدثنا زيد\n" for n in "١٢٣٤"] + ["٥ - حدثنا عمرو\n٢ م - حدثنا وكيع\n"])
        self.assertEqual([(r["numbers"]["printed"][0], r["numbers"].get("sub")) for r in recs[-2:]], [(5, None), (2, "م")])
        self.assertEqual(recs[-2]["text"], "حدثنا عمرو")

    def test_mulhaq_id_does_not_follow_seq(self):
        recs = [{"type": "hadith", "seq": 90, "numbers": {"printed": [], "mulhaq": 14}},
                {"type": "hadith", "seq": 91, "numbers": {"printed": []}}]
        self.assertEqual([r["id"] for r in assign_ids(recs, "ahmad")], ["ahmad:m14", "ahmad:u91"])

    def test_two_marks_before_number(self):
        a, b = self.extract(["١ - حدثنا زيد، قال: نعم\n", "° * ٢ - وجدت في كتاب أبي\n"])
        self.assertEqual(a["text"], "حدثنا زيد، قال: نعم")
        self.assertEqual(b["abdullah_mark"], "wijadat_abdullah")
        self.assertEqual(b["abdullah_marks"], ["wijadat_abdullah", "abdullah_from_father_or_shaykh"])

    def test_dropped_entry(self):
        page = fix("الجزء الثاني", "الجزء الثاني", number=1, drop_entry=True)
        page["entry"] = 1
        a, b = self.extract(["١ - حدثنا زيد، قال: نعم\n", "الجزء الثاني\nمؤسسة\n", "٢ - حدثنا عمرو\n"], [page])
        self.assertEqual(a["text"], "حدثنا زيد، قال: نعم")
        self.assertEqual(b["numbers"]["printed"], [2])
        run(page, [a, b])
        self.assertEqual(a["corrections"][0]["to"], "")


class Recovered(unittest.TestCase):
    """حديث فُصل حديثًا عمّا ابتلعه لا يغيّر معرّف غيره."""

    def test_ids_and_seq_are_stable(self):
        def h(n, entry):
            return {"type": "hadith", "numbers": {"printed": [n] if n else []}, "source": {"entry": entry}, "text": "نص"}
        recs = [h(342, 1), h(343, 5), h(343, 6), h(None, 7)]
        for k, r in enumerate(recs, 1):
            r["seq"] = k
        run(fix("نض", "نص", number=343, recovered=True), recs)
        self.assertEqual([r["seq"] for r in recs], [1, 1.1, 2, 3])
        assign_ids(recs, "x")
        self.assertEqual([r["id"] for r in recs], ["x:342", "x:343.2", "x:343", "x:u3"])

    def h(self, n, entry, **kw):
        return {"type": "hadith", "numbers": {"printed": [n]}, "source": {"entry": entry}, "text": "نص",
                "kitab": {"n": 1}, "bab": {"n": 1, "title": "أ"}, "loc": [{"juz": 1, "page": 9}], **kw}

    def test_corrected_number_keeps_its_id(self):
        recs = [self.h(217, 5, seq=1)]
        run(fix("نض", "نص", number=217, printed_as=216, keep_id=216), recs)
        self.assertEqual(recs[0]["numbers"], {"printed": [217], "printed_as": [216]})
        self.assertEqual(assign_ids(recs, "x")[0]["id"], "x:216")

    def test_two_source_numbers_are_kept(self):
        recs = [self.h(481, 5)]
        run(fix("نض", "نص", number=481, printed_as=[481, 482]), recs)
        self.assertEqual(recs[0]["numbers"]["printed_as"], [481, 482])

    def test_pages_missing_from_the_source(self):
        a, b = self.h(7, 5), self.h(7, 5)
        run(fix("نض", "نص", number=7, page=8), [a])
        run(fix("نض", "نص", number=7, pages=[9, 10]), [b])
        self.assertEqual([[x["page"] for x in r["loc"]] for r in (a, b)], [[8, 9], [9, 10]])

    def test_lost_bab_gets_a_new_number_once(self):
        recs = [self.h(1, 1), self.h(2, 5), self.h(3, 6), self.h(4, 7, bab={"n": 2, "title": "ب"})]
        for n, e in ((2, 5), (3, 6)):
            f = fix("نض", "نص", number=n, bab_title="ج")
            f["entry"] = e
            run(f, recs)
        self.assertEqual([r["bab"]["n"] for r in recs], [1, 3, 3, 2])

    def test_seq_of_text_that_was_a_record_without_number(self):
        recs = [self.h(n, e) for n, e in ((1, 1), (2, 5), (3, 6))]
        run(fix("نض", "نص", number=2, recovered=True, in_place=True, absorbs=1), recs)
        self.assertEqual([r["seq"] for r in recs], [1, 2, 4])


class RepeatedNumber(unittest.TestCase):
    """الدارقطني يطبع 1/470 و2/470، وملف المصدر يكرر «٤٧٠ -» ← حديثان إذا أثبت ذلك إصلاح."""

    def extract(self, texts, *fixes):
        ex = Extractor("daraqutni", "9771")
        for f in fixes:
            ex.fixes.setdefault(f["entry"], []).append(f)
        for i, t in enumerate(texts):
            ex.entry(i, {"vol": "1", "page": i + 1, "text": t})
        ex.finish()
        return [r for r in ex.records if r["type"] == "hadith"]

    def split(self, entry, text):
        return {**fix(text, text, number=2, recovered=True), "entry": entry}

    def test_in_the_next_entry(self):
        texts = ["١ - حدثنا زيد\n٢ - حدثنا بكر\n", "٢ - حدثنا عمرو\n"]
        self.assertEqual([r["text"] for r in self.extract(texts)], ["حدثنا زيد", "حدثنا بكر\nحدثنا عمرو"])
        self.assertEqual([(r["numbers"]["printed"], r["text"]) for r in self.extract(texts, self.split(1, "٢ - حدثنا عمرو"))],
                         [([1], "حدثنا زيد"), ([2], "حدثنا بكر"), ([2], "حدثنا عمرو")])

    def test_in_the_same_entry(self):
        recs = self.extract(["١ - حدثنا زيد\n٢ - حدثنا بكر\n\n٢ - حدثنا عمرو\n٣ - حدثنا سعد\n"], self.split(0, "٢ - حدثنا عمرو"))
        self.assertEqual([(r["numbers"]["printed"], r["text"]) for r in recs],
                         [([1], "حدثنا زيد"), ([2], "حدثنا بكر"), ([2], "حدثنا عمرو"), ([3], "حدثنا سعد")])
        self.assertNotIn("repeated_in_source", recs[1]["numbers"])


if __name__ == "__main__":
    unittest.main()
