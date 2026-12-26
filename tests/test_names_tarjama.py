"""استخراج سنة الوفاة من نص التقريب (scripts/names_tarjama.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from names_tarjama import parse  # noqa: E402


class DeathYear(unittest.TestCase):
    def test_same_year_phrase_is_not_a_date(self):
        r = parse("ثقة ثبت من العاشرة وكان هو وبندار فرسي رهان وماتا في سنة واحدة ع", ["ع"])
        self.assertIsNone(r["death_year"])

    def test_century_completed_from_tabaqa(self):
        r = parse("ثقة من العاشرة مات سنة ست وخمسين س ق", ["س", "ق"])
        self.assertEqual((r["death_year"], r["death_basis"]), (256, "tabaqa"))


class Grade(unittest.TestCase):
    def grade(self, text):
        return parse(text, ["ع"])["grade"]

    def test_nisba_and_passive_do_not_hide_the_grade(self):
        self.assertEqual(self.grade("أبو الحسن العجلي بصري ثقة من العاشرة ع"), "ثقة")
        self.assertEqual(self.grade("ويقال اسمه عبد الرحمن ثقة ثبت من صغار الثامنة ع"), "ثقة ثبت")

    def test_quoted_praise_is_not_his_grade(self):
        self.assertIsNone(self.grade("قيل لها إدراك وقال العجلي ثقة ع"))

    def test_feminine(self):
        self.assertEqual(self.grade("أم فلان لا تعرف من الثالثة ع"), "لا تعرف")

    def test_other_phrases_of_ibn_hajar(self):
        self.assertEqual(self.grade("القرشي الزهري أبو بكر الفقيه الحافظ متفق على جلالته وإتقانه وهو من رؤوس الطبقة الرابعة ع"),
                         "الفقيه الحافظ متفق على جلالته وإتقانه")
        self.assertIsNone(self.grade("إن كان هو فلانا وإلا فمجهول من الرابعة ع"))


class Companion(unittest.TestCase):
    def test_companionship_without_the_word(self):
        for t in ("أحد المكثرين من الصحابة والعبادلة", "ابن عم رسول الله ﷺ ولد قبل الهجرة", "له ولأبويه صحبة ثم سكن الشام"):
            self.assertTrue(parse(t + " ع", ["ع"])["sahabi"], t)

    def test_disputed_is_not_marked(self):
        self.assertFalse(parse("مختلف في صحبته سكن حمص ت", ["ت"])["sahabi"])


if __name__ == "__main__":
    unittest.main()
