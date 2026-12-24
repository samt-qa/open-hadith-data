"""اختبارات تشكيل الدفعات (scripts/vowels_batch.py) ونقل الآيات (scripts/quran_verses.py)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from quran_verses import Mushaf, TANZIL, apply_record, conflict  # noqa: E402
from vowels_batch import apply_reviews, bare_letters, names_by_text, rebuild, sharh_rows  # noqa: E402
from vowels_check import canonical  # noqa: E402


class Batch(unittest.TestCase):
    def test_rebuild_keeps_letters(self):
        text = "قال: نعم، يا رسول الله."
        out, err = rebuild(text, "قَالَ نَعَمْ يَا رَسُولَ اللَّهِ")
        self.assertIsNone(err)
        self.assertEqual(out, canonical("قَالَ: نَعَمْ، يَا رَسُولَ اللَّهِ."))
        self.assertTrue(rebuild(text, "قَالَ نَعَمْ يَا نَبِيَّ اللَّهِ")[1])

    def test_bare_letters(self):
        self.assertTrue(bare_letters("كَتبَ"))
        for ok in ("كَتَبَ", "بِـ", "حم»", "ح", "(ك", "وَالشَّمْسِ", "وَحم،"):
            self.assertFalse(bare_letters(ok), ok)
        self.assertTrue(bare_letters("وحم"))

    def test_apply_reviews(self):
        rec = {"id": "x:1", "text_vowelled": "قَالَ رَجُلٍ، نَعَمْ"}
        n = apply_reviews({"x:1": rec}, [("x:1", 1, "نغيّر", "رَجُلٌ", "فاعل"), ("x:1", 2, "وجهان", "نَعِمْ", "لغة"),
                                         ("x:1", 1, "نغيّر", "رَجُلًا", "سبب"), ("x:1", 0, "نبقي", "قَالَ", "")])
        self.assertEqual((n["نغيّر"], n["مرفوض"]), (1, 1))   # «رجلا» تزيد حرفًا فتُرفض
        self.assertEqual(rec["text_vowelled"], canonical("قَالَ رَجُلٌ، نَعَمْ"))
        self.assertEqual([r["decision"] for r in rec["reviewed"]], ["changed", "both"])

    def test_sharh_replaces_unsourced(self):
        rec = {"id": "x:1", "text_vowelled": "قَالَ رَجُلٍ، نَعَمْ",
               "reviewed": [{"word": "رَجُلٍ،", "decision": "both", "evidence": "memory"}]}
        rows = sharh_rows("x", ["1 | 1 | نبقي\n", "1 | 1 | نغيّر | رَجُلٌ، | بالرفع | ق 1/20، نحو\n",
                                "1 | 2 | لم يُحسم | نَعِمْ | لغة | نحو\n"])
        apply_reviews({"x:1": rec}, rows)
        self.assertEqual([(r["decision"], r["evidence"], r.get("source")) for r in rec["reviewed"]],
                         [("changed", "book", "إرشاد الساري 1/20"), ("both", "grammar", None)])
        self.assertTrue(rec["reviewed"][1]["reason"].startswith("لم يُحسم"))

    def test_sharh_sources_of_muslim(self):
        row = sharh_rows("x", ["1 | 1 | وجهان | رَجُلٌ | لغة | ن 2/60، ع 1/329، ط 1/236، نحو\n"])[0]
        self.assertEqual(row[-1], "شرح النووي على مسلم 2/60؛ إكمال المعلم 1/329؛ المفهم 1/236")

    def test_sharh_sources_of_abudawud(self):
        row = sharh_rows("x", ["1 | 1 | وجهان | رَجُلٌ | لغة | ر 2/60، د 1/329، خ 1/2، ه 3/74\n"])[0]
        self.assertEqual(row[-1], "شرح ابن رسلان 2/60؛ عون المعبود 1/329؛ معالم السنن 1/2؛ النهاية 3/74")
        row = sharh_rows("x", ["1 | 1 | وجهان | رَجُلٌ | لغة | توضيح المشتبه 9/193\n"])[0]   # الهاء آخر كلمة، وليست رمز النهاية
        self.assertEqual(row[-1], "")

    def test_sharh_sources_of_tirmidhi(self):
        row = sharh_rows("x", ["1 | 1 | وجهان | رَجُلٌ | لغة | ت 2/60، و 1/329، ش 1/72، ي 1/2\n"])[0]
        self.assertEqual(row[-1], "تحفة الأحوذي 2/60؛ قوت المغتذي 1/329؛ النفح الشذي 1/72؛ العرف الشذي 1/2")

    def test_sharh_sources_of_nasai(self):
        row = sharh_rows("x", ["1 | 1 | وجهان | رَجُلٌ | لغة | ذ 2/533، س 1/72، ز 6/166، ج 1/99\n"])[0]
        self.assertEqual(row[-1], "ذخيرة العقبى 2/533؛ حاشية السندي 1/72؛ حاشية السيوطي 6/166؛ شروق أنوار المنن 1/99")
        row = sharh_rows("x", ["1 | 1 | وجهان | رَجُلٌ | لغة | ح 2/533، ك 1/72، غ 6/166، ث 1/99\n"])[0]
        self.assertEqual(row[6], "مرشد ذوي الحجا 2/533؛ شرح السيوطي وغيره 1/72؛ شرح مغلطاي 6/166؛ مشارق الأنوار الوهاجة 1/99")

    def test_sharh_sources_of_malik(self):
        row = sharh_rows("x", ["1 | 1 | وجهان | رَجُلٌ | لغة | ل 2/533، ب 1/72، ا 6/166، ص 1/99، ض 2/3، ظ 1/73، ى 1/144\n"])[0]
        self.assertEqual(row[6], "شرح الزرقاني 2/533؛ المنتقى 1/72؛ الاستذكار 6/166؛ التعليق على الموطأ للوقشي 1/99؛ "
                                 "الاقتضاب 2/3؛ مشكلات موطأ مالك 1/73؛ تنوير الحوالك 1/144")

    def test_sharh_sources_of_darimi(self):
        line = ["1 | 1 | وجهان | رَجُلٌ | لغة | ل 2/533، ن 1/72، ه 3/74\n"]
        self.assertEqual(sharh_rows("darimi", line)[0][6], "شرح مسند الدارمي 2/533؛ إرواء الظمي 1/72؛ النهاية 3/74")
        self.assertEqual(sharh_rows("malik", line)[0][6], "شرح الزرقاني 2/533؛ شرح النووي على مسلم 1/72؛ النهاية 3/74")

    def test_sharh_sources_of_ahmad(self):
        line = ["1 | 1 | وجهان | رَجُلٌ | لغة | ح 2/533، ف 1/72، ع 1/72، ه 3/74، م 2/10\n"]
        self.assertEqual(sharh_rows("ahmad", line)[0][6],
                         "حاشية مسند أحمد (ط الرسالة) 2/533؛ الفتح الرباني 1/72؛ عقود الزبرجد 1/72؛ النهاية 3/74؛ مشارق الأنوار 2/10")

    def test_bare_symbols(self):
        for w in ("ص:", "(كهيعص)", "[ظ]", "هـ)", "وَ(ظ", "وَق", "ج"):
            self.assertFalse(bare_letters(w), w)
        self.assertTrue(bare_letters("وَقد"))
        self.assertTrue(bare_letters("ألم"))   # قد تكون «أَلَمْ»

    def test_names_by_text(self):
        known = [{"forms": [{"text": "أبي الزبير", "vowelled": "أَبِي الزُّبَيْر"}],
                  "words": {"الزبير": {"vowelled": "الزُّبَيْر", "basis": "taqrib"}}}]
        taqrib = [{"text": "هناد ابن السري بكسر الراء الخفيفة", "sym": ["د"]},
                  {"text": "صخر ابن وداعة بفتح الواو", "sym": ["ق"]}]
        lines = names_by_text(known, taqrib, {"د"})
        self.assertEqual(lines(["حدثنا هناد بن السري، عن أبو الزبير"]),
                         ["- التقريب: هناد ابن السري بكسر الراء الخفيفة", "- أَبِي الزُّبَيْر"])
        self.assertEqual(lines(["عن صخر بن وداعة"]), [])


@unittest.skipUnless(TANZIL.exists(), "نص المصحف غير موجود")
class Verses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Mushaf()

    def run_one(self, text, readings=None):
        return apply_record({"id": "x:1", "text_vowelled": text}, self.m, readings)[0]

    def test_single_word_takes_nearest(self):
        for w in ("﴿قُلْ﴾", "﴿الْيَمِّ﴾", "﴿قُبُلًا﴾"):
            self.assertEqual(self.run_one(w), canonical(w))

    def test_no_idgham_on_first_word(self):
        self.assertTrue(self.run_one("﴿لَقَدْ كَانَ لَكُمْ﴾").startswith("﴿لَقَدْ"))

    def test_partial_run(self):
        out = self.run_one("﴿ذَلِكَ مَا كُنَّا نَبْغِي فَارْتَدَّا عَلَى آثَارَهُمَا قَصَصًا﴾")
        self.assertIn("آثَارِهِمَا", out)
        self.assertIn("نَبْغِي", out)

    def test_readings_untouched(self):
        t = "﴿بَلْ عَجِبْتُ وَيَسْخَرُونَ﴾"
        self.assertEqual(self.run_one(t, {"x:1": {"بل عجبت ويسخرون": "قراءة"}}), t)
        self.assertNotEqual(self.run_one(t), t)

    def test_conflict_ignores_initial_shadda(self):
        self.assertEqual(conflict("مِنْ", "مِّن"), 0)
        self.assertEqual(conflict("قُلْ", "قَلْ"), 1)


if __name__ == "__main__":
    unittest.main()
