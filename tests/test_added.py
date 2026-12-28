"""توحيد الرسم (scripts/spelling.py)، والأحاديث المضافة، والنصوص غير المعدودة (scripts/hadith_ids.py)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from export_release import strip_vowels, taraf  # noqa: E402
from hadith_ids import load, load_extras, merge_added  # noqa: E402
from spelling import BOOKS, unify  # noqa: E402


class Spelling(unittest.TestCase):
    def test_hundreds_are_joined(self):
        for a, b in (("ثلاث مائة", "ثلاثمائة"), ("وأربع مئة", "وأربعمائة"), ("بخمس مائة", "بخمسمائة"),
                     ("الثلاث مئة", "الثلاثمائة"), ("ثَلَاثَ مِائَةِ رَجُلٍ", "ثَلَاثَمِائَةِ رَجُلٍ"),
                     ("خمسمئة", "خمسمائة"), ("ثلثمئة", "ثلاثمائة"), ("ثَلَثَمِائَةٍ", "ثَلَاثَمِائَةٍ"), ("سبعمِئَة", "سبعمِائَة"), ("خمسِ\nمئة سنة", "خمسِمِائة سنة")):
            self.assertEqual(unify(a)[0], b)

    def test_zina_noun_only(self):
        self.assertEqual(unify("باب حد الزنى")[0], "باب حد الزنا")
        self.assertEqual(unify("رجل زنى")[0], "رجل زنى")

    def test_ibn_between_name_and_father(self):
        # ما نبّه عليه المالك: «عبدالله ابن عمر»
        for a, b in (("عن عبد الله ابن عمر قال", "عن عبد الله بن عمر قال"), ("عَنْ عَدِيِّ ابْنِ حَاتِمٍ", "عَنْ عَدِيِّ بْنِ حَاتِمٍ"),
                     ("عن عمرٍو ابنِ مرة", "عن عمرٍو بنِ مرة"), ("وحماد ابن سلمة", "وحماد بن سلمة"),
                     ("قلت لعبد الله ابن عمر", "قلت لعبد الله بن عمر"), ("مر بالحسن ابن علي", "مر بالحسن بن علي"),
                     ("عن الحجاج ابن عبيد عن إبراهيم", "عن الحجاج بن عبيد عن إبراهيم"), ("صحبت أبي والأسود ابن يزيد", "صحبت أبي والأسود بن يزيد")):
            self.assertEqual(unify(a)[0], b)

    def test_ibn_elsewhere(self):
        for a, b in (("عن بن عمر", "عن ابن عمر"), ("حَدَّثَنَا بْنُ وَهْبٍ", "حَدَّثَنَا ابْنُ وَهْبٍ"), ("يعني بن أيوب", "يعني ابن أيوب"),
                     ("محمد بن عبد الله بن أخي الزهري", "محمد بن عبد الله ابن أخي الزهري"),
                     ("عبد الله بن أبي بن سلول", "عبد الله بن أبي ابن سلول"), ("عبد الله بن مالك بن بحينة", "عبد الله بن مالك ابن بحينة"),
                     ("المقداد بن عمرو بن الأسود", "المقداد بن عمرو ابن الأسود")):
            self.assertEqual(unify(a)[0], b)
        self.assertEqual(unify("فقال: بن أخي", "ibnhibban")[0], "فقال: ابن أخي")

    def test_ibn_left_as_printed(self):
        for s in ("عيسى ابن مريم", "عيسى بن مريم", "محمد ابن الحنفية", "محمد بن الحنفية", "ولا يصلى على ابن زياد", "يا بن آدم", "يا ابن آدم",
                  "يا بن أخي", "أبن الإناء", "عمرو بن الأسود", "عبد الله بن محمد ابن أبي الدنيا", "فلم يعرفها، قال أبو جعفر: بن منه"):
            self.assertEqual(unify(s), (s, []))
        s = "أخبرنا أبو الحسين ابن الفضل"   # البيهقي يكتب الشهرة بعد الكنية بالألف
        self.assertEqual(unify(s, "bayhaqi"), (s, []))
        s = "قيل لأبي بكر ابن عياش"
        self.assertEqual(unify(s, "bayhaqi"), (s, []))

    def test_ibn_keeps_the_place(self):
        self.assertEqual(unify("عن عدي ابن حاتم")[1], [("عدي ابن حاتم", "عدي بن حاتم")])

    def test_left_as_printed(self):
        # القرار الثاني: «ها هنا» و«بعد ما» كما في كل طبعة. والآيات من المصحف
        for s in ("ها هنا", "هاهنا", "بعد ما", "بعدما", "ثماني مائة", "من الخُمُس مائة وسق", "﴿ولا تقربوا الزنى﴾", "مائة",
                  "ثلاثمائة", "ثَلَاثُمِائَةٍ", "ثلث مائة", "خمس (مائة)", "غرست مئة نخلة"):
            self.assertEqual(unify(s), (s, []))

    def test_no_split_hundred_left(self):
        for c in sorted(BOOKS):
            for r in load(c):
                if r["type"] == "hadith":
                    self.assertEqual(unify(r["text"], c)[1], [], r["id"])


class Added(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads((ROOT / "decisions/added-hadiths.json").read_text(encoding="utf-8"))["added"]
        cls.books = {c: [r for r in load(c) if r["type"] == "hadith"] for c in {a["collection"] for a in cls.rows}}

    def test_each_is_in_its_place(self):
        for a in self.rows:
            ids = [r["id"] for r in self.books[a["collection"]]]
            self.assertEqual(ids.count(a["id"]), 1, a["id"])
            r = self.books[a["collection"]][ids.index(a["id"])]
            self.assertIn("added", r)
            self.assertEqual(strip_vowels(r["text"]).split(), unify(strip_vowels(a["text"]), a["collection"])[0].split())
            if a["mode"] == "insert":
                before = ids[:ids.index(a["id"])]
                self.assertIn(a["after"], before)

    def test_every_one_names_its_source(self):
        for a in self.rows:
            self.assertTrue(a["source"] and a["place"] and a["reason"], a["id"])

    def test_extras_are_not_hadiths(self):
        for c in ("bukhari", "abudawud", "malik"):
            extras = load_extras(c)
            self.assertTrue(extras)
            self.assertFalse({e["id"] for e in extras} & {r["id"] for r in load(c) if r["type"] == "hadith"})

    def test_added_with_its_own_bab(self):
        """باب سقط مع حديثه: إن كان عنوانه في النسخة أُدرج الحديث بعد العنوان، وإلا فبعد سابقه."""
        def h(i, n):
            return {"type": "hadith", "id": i, "numbers": {}, "text": "نص", "kitab": {"n": 1}, "bab": {"n": n, "title": str(n)}}
        recs = [h("x:1", 1), {"type": "bab", "kitab": {"n": 1}, "bab": {"n": 2, "title": "2"}}, h("x:3", 2)]
        row = {"collection": "x", "mode": "insert", "text": "نص", "numbers": {}, "source": {}, "place": "", "reason": ""}
        rows = [{**row, "id": "x:2", "after": "x:1", "bab": {"n": 2, "title": "2"}},
                {**row, "id": "x:4", "after": "x:3", "bab": {"n": 5, "title": "5"}}]
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "decisions").mkdir()
            (Path(d) / "decisions/added-hadiths.json").write_text(json.dumps({"added": rows}), encoding="utf-8")
            got = merge_added(recs, "x", Path(d))
        self.assertEqual([r.get("id") for r in got], ["x:1", None, "x:2", "x:3", "x:4"])
        self.assertEqual([r["bab"]["n"] for r in got], [1, 2, 2, 2, 5])


class Complete(unittest.TestCase):
    """ما كشفه حصر الأحاديث الناقصة (2026-12-28) لا يعود."""

    def test_no_hadith_is_joined_to_the_one_before(self):
        self.assertEqual([r["id"] for r in load("daraqutni") if (r.get("numbers") or {}).get("repeated_in_source")], [])

    def test_lost_pages_of_ibn_hibban_are_here(self):
        rows = [r for r in load("ibnhibban") if r["type"] == "hadith"]
        self.assertLessEqual(set(range(562, 607)), {n for r in rows for n in r["numbers"]["printed"]})
        texts = [strip_vowels(r["text"]).split() for r in rows]
        self.assertEqual([rows[i]["id"] for i in range(1, len(rows)) if texts[i] == texts[i - 1]], [])


class Taraf(unittest.TestCase):
    def test_from_our_matn(self):
        self.assertEqual(taraf("قَالَ رَسُولُ اللَّهِ ﷺ: «إِنَّمَا الْأَعْمَالُ بِالنِّيَّاتِ»"), "إنما الأعمال بالنيات")
        self.assertEqual(taraf("كان النبي ﷺ يصلي"), "كان النبي ﷺ يصلي")
        self.assertIsNone(taraf(None))


if __name__ == "__main__":
    unittest.main()
