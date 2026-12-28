"""أحكام الألباني على صحيح ابن حبان (scripts/gradings_albani.py): فصل لفظ الحكم عن عزوه، والقيد، والربط."""
import gzip
import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from gradings_albani import G, OUT, ruling, split_ruling  # noqa: E402
from hadith_ids import load  # noqa: E402


class Split(unittest.TestCase):
    def test_verdict_and_reference(self):
        self.assertEqual(split_ruling("صحيح - «ظلال الجنة» (573): خ."), ("صحيح", "«ظلال الجنة» (573): خ"))
        self.assertEqual(split_ruling("صحيح: ق."), ("صحيح", "ق"))
        self.assertEqual(split_ruling("صحيح: «الأحكام» (ص 116)."), ("صحيح", "«الأحكام» (ص 116)"))
        self.assertEqual(split_ruling("ضعيف. ⦗153⦘"), ("ضعيف", ""))

    def test_exception_stays_with_the_verdict(self):
        self.assertEqual(split_ruling("صحيح دون قوله: «بخواتيمها» - «الصحيحة» (1734).")[0], "صحيح دون قوله: «بخواتيمها»")
        self.assertEqual(split_ruling("منكر - بزيادة: قلت لعائشة.")[0], "منكر - بزيادة: قلت لعائشة")
        self.assertTrue(split_ruling("صحيح - دون قوله: ولا يلبسه؛ فإنه شاذ - «النسائي» (5218).")[0].endswith("فإنه شاذ"))


class Class(unittest.TestCase):
    def test_isnad_is_not_the_hadith(self):
        self.assertEqual(ruling("صحيح الإسناد")[:2], (None, "sahih"))
        self.assertEqual(ruling("ضعيف الإسناد، منكر المتن")[:2], ("munkar", "daif"))

    def test_limits_are_marked(self):
        self.assertFalse(ruling("صحيح لغيره")[4])
        for t in ("صحيح بلفظ: «ألف»", "ضعيف مرفوعا، صحيح موقوفا", "شاذ بذكر النساء", "ضعيف بهذا اللفظ"):
            self.assertTrue(ruling(t)[4], t)

    def test_two_verdicts_are_not_chosen_between(self):
        self.assertEqual(ruling("حسن أو صحيح")[:3], (None, None, None))


class File(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(OUT, "rt", encoding="utf-8") as f:
            cls.rows = [json.loads(x) for x in f]
        cls.ids = [r["id"] for r in load("ibnhibban") if r.get("id")]

    def test_ids_and_order(self):
        place = {i: k for k, i in enumerate(self.ids)}
        got = [place[r["id"]] for r in self.rows]
        self.assertEqual(got, sorted(got))
        self.assertGreater(len(set(got)), len(self.ids) * .99)

    def test_every_row_has_a_verdict_and_a_place(self):
        for r in self.rows:
            self.assertRegex(r["text"], rf"{G}|ضغيف|مقطوع")
            self.assertRegex(r["ref"], r"^التعليقات الحسان \(\d+")
            self.assertNotRegex(r["text"] + r["ref"], r"⦗|<|_____|قال أبو حاتم")

    def test_no_verdict_twice(self):
        self.assertEqual([k for k, n in Counter((r["id"], r["text"], r.get("part")) for r in self.rows).items() if n > 1], [])

    def test_his_order_follows_ours(self):
        """رقم كتابه يساير رقمنا: الفرق بينهما لا يزيد على 60، إلا في أحاديث نقلتها طبعة إلى موضع آخر."""
        far = [r["id"] for r in self.rows for n in [int(re.search(r"\d+", r["ref"]).group())] if abs(n - int(re.search(r"\d+", r["id"]).group())) > 60]
        self.assertLess(len(far), 60)


if __name__ == "__main__":
    unittest.main()
