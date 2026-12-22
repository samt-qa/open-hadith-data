"""اختبار مقياس المرحلة 3 (scripts/vowels_bakeoff.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from vowels_bakeoff import score, word_error  # noqa: E402


class Bakeoff(unittest.TestCase):
    def test_kinds(self):
        self.assertIsNone(word_error("قَالَ", "قَالَ"))
        self.assertIsNone(word_error("مِنْ", "مِن"))            # السكون وغيابه
        self.assertEqual(word_error("كِتَابُ", "كِتَابِ"), "final")
        self.assertEqual(word_error("فَدُفِعَ", "فَدَفَعَ"), "internal")
        self.assertEqual(word_error("قَالَ", "قال"), "missing")
        self.assertEqual(word_error("يُقِيمُ", "يَقُومُ"), "letters")
        self.assertEqual(word_error("شُعْبَةُ", "شُعْبَةُ،"), "punct")
        self.assertEqual(word_error("سَلَامٍ", "سَلَّامٍ"), "internal")

    def test_dropped_word_and_alternative(self):
        rec = {"text_vowelled": "قَالَ نَعَمْ يُغِيثُنَا", "reviewed": [
            {"word": "يُغِيثُنَا", "decision": "both", "alternative": "يَغِيثُنَا"}]}
        self.assertEqual([e for *_, e in score(rec, "قَالَ يَغِيثُنَا")], [None, "letters", None])


if __name__ == "__main__":
    unittest.main()
