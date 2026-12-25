"""مراجعة التشكيل: نوع الخلاف، وما يكفيه قرار واحد."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from vowels_review import compare, contextual, group_key  # noqa: E402


class Review(unittest.TestCase):
    def test_kinds(self):
        self.assertIsNone(compare("كِتَابًا", "كِتَاباً"))
        self.assertIsNone(compare("الْكِتَابُ", "الكِتَابُ"))
        self.assertEqual(compare("جَنَازَةٍ", "جِنَازَةٍ"), "بنية")
        self.assertEqual(compare("الشَّعَرِ", "الشَّعْرِ"), "بنية")
        self.assertEqual(compare("رَجُلٌ", "رَجُلٍ"), "إعراب")
        self.assertEqual(compare("قَالَتْ", "قَالَتِ"), "يسير")

    def test_context_words_are_not_grouped(self):
        row = lambda a, b: {"ours": a, "theirs": b}
        for a, b in (("أَنَّ", "إِنَّ"), ("فَذَكَرْتُ", "فَذَكَرَتْ"), ("أَوَّلَهَا", "أَوَّلُهَا"), ("قَلْبُهُ", "قَلْبَهُ")):
            self.assertTrue(contextual(row(a, b)), a)
        self.assertFalse(contextual(row("جَنَازَةٍ", "جِنَازَةٍ")))
        self.assertEqual(group_key(row("جَنَازَةٍ", "جِنَازَةٍ")), group_key(row("جَنَازَةً", "جِنَازَةً")))


if __name__ == "__main__":
    unittest.main()
