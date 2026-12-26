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


if __name__ == "__main__":
    unittest.main()
