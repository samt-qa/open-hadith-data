"""اختبار إثبات التصحيحات في سجلاتها (attach_fixes): عنوان باب مضاف، وعنوان مغيَّر، وحديث."""
import pathlib
import sys
import types
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
from extract_shamela import attach_fixes  # noqa: E402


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

    def test_unknown_title_stops(self):
        with self.assertRaises(SystemExit):
            run(fix("أ", "باب آخر", title=True), [self.bab, self.hadith])


if __name__ == "__main__":
    unittest.main()
