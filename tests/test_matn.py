"""فصل المتن عن السند (scripts/matn.py): الحديث المعلَّق، والقيود. والنصوص هنا مصنوعة للاختبار."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import matn  # noqa: E402


class Suspended(unittest.TestCase):
    """وسم المصدر يشمل السجل كله، وفي أوله سند معلَّق."""

    def split(self, text):
        return matn.split({"id": "bukhari:0", "text": text, "matn": text})

    def test_chain_after_a_leading_name(self):
        s = self.split("وقال فلان: حدثني زيد، عن عمرو، عن بكر قال: قال النبي ﷺ: كلام للاختبار طويل")
        self.assertEqual(s["matn"], "كلام للاختبار طويل")
        self.assertTrue(s["isnad"].startswith("وقال فلان: حدثني زيد"))

    def test_two_leading_names(self):
        s = self.split("قال أبو عبد الله: وقال فلان: حدثني زيد، عن عمرو، عن بكر قال: كلام للاختبار طويل")
        self.assertEqual(s["matn"], "كلام للاختبار طويل")

    def test_speech_is_not_a_chain(self):
        text = "قال فلان: ورأيت زيدا يصلي ركعتين بعد العصر، ويخبر أن بكرا حدثه"
        self.assertEqual(self.split(text)["matn"], text)

    def test_chain_without_matn(self):
        s = self.split("وحدثناه زيد، حدثنا عمرو، حدثنا بكر بهذا الإسناد")
        self.assertIsNone(s["matn"])


class Fixes(unittest.TestCase):
    TEXT = "حَدَّثَنَا زَيْدٌ، قَالَ: كَلَامٌ أَوَّلُ وَكَلَامٌ ثَانٍ. تَعْلِيقٌ"

    def test_bounds_ignore_vowels(self):
        s = matn.apply_fix(self.TEXT, {"id": "x:1", "start": "كلام أول", "end": "وكلام ثان"})
        self.assertEqual(s["matn"], "كَلَامٌ أَوَّلُ وَكَلَامٌ ثَانٍ")
        self.assertEqual((s["isnad"], s["method"]), ("حَدَّثَنَا زَيْدٌ، قَالَ:", "fix"))

    def test_no_matn(self):
        self.assertIsNone(matn.apply_fix(self.TEXT, {"id": "x:1", "none": True})["matn"])

    def test_phrase_must_be_in_the_text(self):
        with self.assertRaises(ValueError):
            matn.apply_fix(self.TEXT, {"id": "x:1", "start": "ليس في النص"})


if __name__ == "__main__":
    unittest.main()
