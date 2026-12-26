"""تصنيف أحكام العلماء (scripts/gradings.py): القائل، والقيد، والإسناد، وكلام غير صاحب الحكم."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from gradings import G, GRADES, MARKS, classify, classify_tirmidhi, load_fixes, tirmidhi  # noqa: E402

ISNAD = re.compile(rf"^(?:{G}) الإسناد(?!\w)")


def rows():
    for p in sorted((ROOT / "gradings").glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            yield json.loads(line)


class Classify(unittest.TestCase):
    def test_isnad_is_not_the_hadith(self):
        self.assertEqual(classify("إسناده ضعيف")[:3], (None, "daif", None))
        self.assertEqual(classify("صحيح الإسناد")[:3], (None, "sahih", None))

    def test_exception_is_marked(self):
        self.assertTrue(classify("ضعيف دون قوله كذا فهو صحيح لغيره")[4])

    def test_each_part_has_its_own_ruling(self):
        self.assertIsNone(classify("إسناده ضعيف. وإلى نهاية الحديث إسناده صحيح")[1])


class Tirmidhi(unittest.TestCase):
    def test_limiting_clause_is_kept(self):
        words, text, limited = tirmidhi("قال أبو عيسى: هذا حديث حسن، وليس إسناده بمتصل. وفي الباب عن فلان.")
        self.assertEqual((words, limited), ("حسن", True))
        self.assertIn("ليس إسناده بمتصل", text)
        self.assertEqual(classify_tirmidhi(words, text)[3], ["munqati"])

    def test_first_ruling_is_the_one_on_this_hadith(self):
        self.assertEqual(tirmidhi("هذا حديث غريب. وحديث فلان حديث حسن صحيح.")[0], "غريب")


class Files(unittest.TestCase):
    """فحوص على الملفات المبنية: ما وُجد خطؤه في مراجعة 2026-12-26 لا يعود."""

    def test_no_other_scholar_at_the_start(self):
        said = {"azami": "قال الألباني", "albani": "قال الأعظمي"}
        bad = [r["id"] for r in rows() if r["by"] in said and re.match(rf"[٠-٩ ]*{said[r['by']]}", MARKS.sub("", r["text"]))]
        self.assertEqual(bad, [])

    def test_ruling_on_the_isnad_is_not_put_on_the_hadith(self):
        bad = [r["id"] for r in rows() if ISNAD.match(MARKS.sub("", r["text"])) and r.get("general")]
        self.assertEqual(bad, [])

    def test_class_has_its_word_in_the_text(self):
        """تصنيف لا توجد كلمته في نص الحكم خطأ، إلا المقتطع وما صُحّح بقيد."""
        fixed = {k for k, f in load_fixes().items() if "set" in f}
        word = {k: re.compile(p + (r"|ليس\b.*\bب(?:القوي|ذاك)" if k == "daif" else "")) for p, k in GRADES}
        bad = []
        for r in rows():
            if r.get("truncated") or (r["id"], r["by"]) in fixed:
                continue
            t = MARKS.sub("", r["text"])
            bad += [(r["id"], k) for k in {r.get("hadith"), r.get("isnad"), r.get("general")} - {None} if not word[k].search(t)]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
