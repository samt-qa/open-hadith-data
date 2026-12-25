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


if __name__ == "__main__":
    unittest.main()
