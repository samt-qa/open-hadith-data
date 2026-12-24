"""اختبارات المرحلة 1 من خطة التشكيل: scripts/vowels_check.py وscripts/vowels_stats.py.
لا تحتاج بيانات الإصدار: تصنع إصدارًا صغيرًا في مجلد مؤقت.
التشغيل: make test-vowels   (أو python -I -m unittest discover -s tests -p 'test_*.py')
"""
import gzip
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import vowels_check as vc  # noqa: E402
import vowels_stats as vs  # noqa: E402

SH, FA, DA, KA, SU, FT = vc.SHADDA, vc.FATHA, vc.DAMMA, vc.KASRA, vc.SUKUN, vc.FATHATAN
HAMZA_ABOVE = "\u0654"

# حَدَّثَنَا (الشدة قبل الحركة، مبنية حرفًا حرفًا حتى لا يلتبس الترتيب)
HADDATHANA = "ح" + FA + "د" + SH + FA + "ث" + FA + "ن" + FA + "ا"
TEXT = "حدثنا الحميدي عبد الله بن الزبير، قال: حدثنا سفيان"
# ما يُكتب باليد أو يُطبَّع بـ NFC تأتي فيه الحركة قبل الشدة، فيُرتَّب بـ canonical()
GOOD = vc.canonical(HADDATHANA + " الْحُمَيْدِيُّ عَبْدُ اللَّهِ بْنُ الزُّبَيْرِ، قَالَ: " + HADDATHANA + " سُفْيَانُ")


def reasons(text, vowelled):
    return {r for r, _ in vc.check(text, vowelled)}


class Accept(unittest.TestCase):
    def test_full_sentence(self):
        self.assertEqual(vc.check(TEXT, GOOD), [])

    def test_unvowelled_text_passes(self):
        self.assertEqual(vc.check(TEXT, TEXT), [])

    def test_partial(self):
        self.assertEqual(vc.check("حدثنا سفيان", HADDATHANA + " سفيان"), [])

    def test_fathatan_before_alef(self):
        self.assertEqual(vc.check("رأيت كتابا،", "رَأَيْتُ كِتَابًا،"), [])

    def test_fathatan_before_alef_maqsura(self):
        self.assertEqual(vc.check("هدى", "هُدًى"), [])

    def test_amr(self):
        self.assertEqual(vc.check("حدثنا عمرو", HADDATHANA + " عَمْرٌو"), [])
        self.assertEqual(vc.check("وعمرو", "وَعَمْرٌو"), [])

    def test_tanwin_on_last_letter(self):
        self.assertEqual(vc.check("سماء رجل مدينة", "سَمَاءٌ رَجُلٍ مَدِينَةً"), [])

    def test_shadda_with_tanwin(self):
        self.assertEqual(vc.check("حق", "حَق" + SH + vc.DAMMATAN), [])


class Reject(unittest.TestCase):
    def test_deleted_letter(self):
        bad = GOOD.replace(HADDATHANA + " سُفْيَانُ", "ح" + FA + "د" + SH + FA + "ث" + FA + "ن" + FA + " سُفْيَانُ")
        self.assertIn(vc.R_LETTERS, reasons(TEXT, bad))

    def test_replaced_hamza(self):
        self.assertIn(vc.R_LETTERS, reasons("أخبرنا", "اَخْبَرَنَا"))
        self.assertIn(vc.R_LETTERS, reasons("أخبرنا", "إِخْبَرَنَا"))

    def test_combining_hamza(self):
        # «ا» + همزة مركّبة: يختفي بعد strip_vowels، فيُرفض صراحة قبل النزع
        r = reasons("أخبرنا", "ا" + HAMZA_ABOVE + FA + "خْبَرَنَا")
        self.assertIn(vc.R_MARK, r)
        self.assertIn(vc.R_LETTERS, r)

    def test_extra_word(self):
        self.assertIn(vc.R_WORDS, reasons(TEXT, GOOD + " قَالَ"))

    def test_missing_word(self):
        self.assertIn(vc.R_WORDS, reasons(TEXT, GOOD.rsplit(" ", 1)[0]))

    def test_reordered_words(self):
        self.assertIn(vc.R_LETTERS, reasons("قال حدثنا", HADDATHANA + " قَالَ"))

    def test_whitespace(self):
        self.assertIn(vc.R_SPACE, reasons("قال حدثنا", "قَالَ  " + HADDATHANA))

    def test_two_vowels(self):
        self.assertIn(vc.R_TWO, reasons("حدثنا", "ح" + FA + DA + "د" + SH + FA + "ثَنَا"))
        self.assertIn(vc.R_TWO, reasons("قال", "قَالَ" + SU))
        self.assertIn(vc.R_TWO, reasons("قال", "قَالَ" + FA))

    def test_shadda_without_vowel(self):
        self.assertIn(vc.R_SHADDA0, reasons("حدثنا", "ح" + FA + "د" + SH + "ثَنَا"))
        self.assertIn(vc.R_SHADDA0, reasons("حدثنا", "ح" + FA + "د" + SH + SU + "ثَنَا"))

    def test_double_shadda(self):
        self.assertIn(vc.R_SHADDA2, reasons("حدثنا", "ح" + FA + "د" + SH + SH + FA + "ثَنَا"))

    def test_vowel_before_shadda(self):
        wrong = "ح" + FA + "د" + FA + SH + "ثَنَا"
        self.assertIn(vc.R_ORDER, reasons("حدثنا", wrong))
        self.assertEqual(vc.check("حدثنا", vc.canonical(wrong)), [])

    def test_tanwin_before_closing_quote(self):
        self.assertEqual(reasons("عدو»وقد", vc.canonical("عَدُوٍّ»وَقَدْ")), set())
        self.assertIn(vc.R_TANWIN, reasons("عدو»وقد", vc.canonical("عَدٌوِّ»وَقَدْ")))

    def test_tanwin_before_glued_punctuation(self):
        self.assertEqual(reasons("بخير،ثم", vc.canonical("بِخَيْرٍ،ثُمَّ")), set())

    def test_tanwin_mid_word(self):
        self.assertIn(vc.R_TANWIN, reasons("كتاب", "كًتَابٌ"))
        self.assertIn(vc.R_TANWIN, reasons("كتابا", "كِتَابٍا"))  # تنوين الكسر قبل الألف
        self.assertIn(vc.R_TANWIN, reasons("زيدو", "زَيْدٌو"))   # الواو لعمرو وحده

    def test_mark_without_letter(self):
        self.assertIn(vc.R_ORPHAN, reasons("قال: نعم", "قَالَ:" + FA + " نَعَمْ"))
        self.assertIn(vc.R_ORPHAN, reasons("نعم", FA + "نَعَمْ"))

    def test_mark_outside_convention(self):
        self.assertIn(vc.R_MARK, reasons("هذا", "ه" + "\u0670" + "ذَا"))


class Canonical(unittest.TestCase):
    def test_shadda_first(self):
        import unicodedata
        nfc = unicodedata.normalize("NFC", "د" + SH + FA)
        self.assertEqual(nfc, "د" + FA + SH)  # لهذا لا يُطبَّع النص المشكول بـ NFC
        self.assertEqual(vc.canonical(nfc), "د" + SH + FA)

    def test_letters_untouched(self):
        self.assertEqual(vc.strip_vowels(vc.canonical(GOOD)), TEXT)
        self.assertEqual(vc.canonical(TEXT), TEXT)


class Records(unittest.TestCase):
    TEXTS = {"bukhari:1": ("bukhari", TEXT)}

    def test_ok(self):
        rec = {"id": "bukhari:1", "text_sha256": vc.sha256_text(TEXT), "text_vowelled": GOOD}
        self.assertEqual(vc.check_record(rec, self.TEXTS), [])

    def test_unknown_id(self):
        rec = {"id": "bukhari:2", "text_sha256": vc.sha256_text(TEXT), "text_vowelled": GOOD}
        self.assertEqual(vc.check_record(rec, self.TEXTS)[0][0], vc.R_ID)

    def test_text_changed_since(self):
        rec = {"id": "bukhari:1", "text_sha256": vc.sha256_text(TEXT + " "), "text_vowelled": GOOD}
        self.assertEqual(vc.check_record(rec, self.TEXTS)[0][0], vc.R_SHA)


RECORDS = [
    {"id": "bukhari:1", "text": TEXT, "narrators": [{"id": 10, "name": "الحميدي"}, {"id": 11, "name": "سفيان"}]},
    {"id": "bukhari:2", "text": "حدثنا الحميدي عبد الله بن الزبير، قال: إنما الأعمال بالنيات",
     "narrators": [{"id": 10, "name": "الحميدي"}]},
    {"id": "bukhari:3", "text": "قال: نعم"},
]


def make_release(d, records=RECORDS, col="bukhari"):
    (d / "jsonl").mkdir(parents=True)
    with gzip.open(d / "jsonl" / f"{col}.jsonl.gz", "wt", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


class Stats(unittest.TestCase):
    def test_collection_stats(self):
        st, forms, norms, narr, sents = vs.collection_stats(RECORDS)
        self.assertEqual(st["hadith"], 3)
        self.assertEqual(st["words"], 9 + 10 + 2)
        self.assertIn("الزبير", forms)          # الترقيم محذوف من الطرف
        self.assertEqual(st["narrators"], 2)
        self.assertEqual(st["with_narrators"], 2)
        # «حدثنا الحميدي عبد الله بن الزبير» مرتان، و«إنما الأعمال بالنيات» مرة
        self.assertEqual(st["sentences"], 3)
        self.assertEqual(st["repeated"], 2)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            make_release(t / "rel")
            out = t / "stats.md"
            p = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "vowels_stats.py"),
                                "--release", str(t / "rel"), "--out", str(out), "--only", "bukhari",
                                "--date", "2026-12-21"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            md = out.read_text(encoding="utf-8")
            self.assertIn("| صحيح البخاري (`bukhari`) | 3 | 21 |", md)
            self.assertIn("66.7%", md)


class CheckCli(unittest.TestCase):
    def run_check(self, *args):
        return subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "vowels_check.py"), *args],
                              capture_output=True, text=True)

    def test_all_and_file(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            make_release(t / "rel")
            p = self.run_check("--all", "--release", str(t / "rel"), "--only", "bukhari")
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            good = {"id": "bukhari:1", "text_sha256": vc.sha256_text(TEXT), "text_vowelled": GOOD}
            bad = {"id": "bukhari:3", "text_sha256": vc.sha256_text("قال: نعم"), "text_vowelled": "قَالَ: نَعَمْ زَيْدٌ"}
            f = t / "bukhari.jsonl"
            f.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in (good, bad)) + "\n", encoding="utf-8")
            out = t / "rejects.jsonl"
            p = self.run_check(str(f), "--release", str(t / "rel"), "--only", "bukhari", "--out", str(out))
            self.assertEqual(p.returncode, 1)
            rej = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([r["id"] for r in rej], ["bukhari:3"])
            self.assertEqual(rej[0]["errors"][0]["reason"], vc.R_WORDS)

    def test_release_with_harakat_fails(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            make_release(t / "rel", [{"id": "bukhari:1", "text": "قَالَ"}])
            p = self.run_check("--all", "--release", str(t / "rel"), "--only", "bukhari")
            self.assertEqual(p.returncode, 1)
            self.assertIn("harakat_in_release", p.stdout)


if __name__ == "__main__":
    unittest.main()
