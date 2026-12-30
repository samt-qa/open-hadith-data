"""حقل text_vowelled في الإصدار (scripts/export_release.py): تشكيل المشروع للكتب التسعة وحدها."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from export_release import NAME_BOOKS, load_vowelled, strip_vowels, vowelled  # noqa: E402


class Vowelled(unittest.TestCase):
    def test_letters_must_match(self):
        self.assertEqual(vowelled("x:1", "قال كتب", {"x:1": "قَالَ كَتَبَ"}), "قَالَ كَتَبَ")
        for bad in ("قَالَ كَتَبُوا", "قَالَ  كَتَبَ", "قَالَ", ""):
            with self.assertRaises(SystemExit):
                vowelled("x:1", "قال كتب", {"x:1": bad})

    def test_missing_only_when_text_is_empty(self):
        self.assertIsNone(vowelled("ahmad:2331", "", {}))
        with self.assertRaises(SystemExit):
            vowelled("ahmad:1", "قال", {})

    def test_other_books_have_none(self):
        self.assertIsNone(vowelled("bazzar:1", "قال", None))
        self.assertIsNone(load_vowelled("bazzar"))

    def test_nine_books(self):
        self.assertEqual(len(NAME_BOOKS), 9)
        d = load_vowelled("malik")
        self.assertGreater(len(d), 1900)
        self.assertTrue(all(strip_vowels(s) != s for s in d.values()))


if __name__ == "__main__":
    unittest.main()
