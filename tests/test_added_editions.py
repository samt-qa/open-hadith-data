"""الأقسام المضافة من طبعات أخرى (decisions/added-editions/، وبانيها scripts/added_editions.py)."""
import json
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import added_editions  # noqa: E402
from hadith_ids import edition_entries, load  # noqa: E402

BOOKS = {"abdurrazzaq": 2270, "tabaranikabir": 1147, "tabaraniawsat": 40, "bazzar": 877}


class AddedEditions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = {c: edition_entries(c) for c in BOOKS}
        cls.books = {c: [r for r in load(c) if r["type"] == "hadith"] for c in BOOKS}

    def test_counts_and_unique_ids(self):
        for c, n in BOOKS.items():
            ids = Counter(r["id"] for r in self.books[c])
            self.assertEqual([i for i, k in ids.items() if k > 1], [])
            new = [e for e in self.entries[c] if e["mode"] == "insert"]
            self.assertEqual(len(new), n, c)
            self.assertLessEqual({e["id"] for e in new}, set(ids))

    def test_every_one_names_its_edition(self):
        """لا يختلط المضاف بالطبعة المعتمدة: في السجل اسم الطبعة ومعرّفها ورقم الحديث فيها."""
        for c in BOOKS:
            by_id = {r["id"]: r for r in self.books[c]}
            for e in self.entries[c]:
                r = by_id[e["id"]]
                self.assertIn(r["added"]["edition"], added_editions.EDITIONS.values())
                self.assertTrue(r["added"]["reason"])
                if e["mode"] == "insert":
                    self.assertEqual(added_editions.EDITIONS[str(r["source"]["shamela"])], r["added"]["edition"])
                    self.assertTrue(r["numbers"]["printed"] or r["numbers"].get("in_edition"), r["id"])
                    self.assertTrue(r["loc"], r["id"])

    def test_texts_are_clean(self):
        """بلا تشكيل محقق، ولا أرقام حواش، ولا وسوم، ولا عنوان ملتصق."""
        for c in BOOKS:
            for e in self.entries[c]:
                for t in (e.get("text") or e["before"], (e.get("bab") or {}).get("title") or ""):
                    self.assertIsNone(re.search("[\u064b-\u0652\u0670<>*□٠-٩]|&[a-z]+;", t), e["id"])
                self.assertGreater(len((e.get("text") or e["before"]).split()), 4, e["id"])

    def test_not_already_in_the_book(self):
        """لا يُضاف حديث هو في الكتاب بلفظه كله، إلا إحالات «مثله» والمكرر في الجامع."""
        for c in ("tabaranikabir", "tabaraniawsat", "bazzar"):
            old = {" ".join(re.findall("[ء-ي]+", re.sub("[\u064b-\u0652]", "", r["text"]))) for r in self.books[c]
                   if not (r.get("added") or {}).get("edition")}
            same = [e["id"] for e in self.entries[c] if e["mode"] == "insert" and " ".join(re.findall("[ء-ي]+", e["text"])) in old]
            self.assertEqual(same, [])

    def test_completed_texts(self):
        t = {r["id"]: re.sub("[\u064b-\u0652]", "", r["text"]) for r in self.books["tabaraniawsat"]}
        self.assertNotIn("سقط من أصل", t["tabaraniawsat:1116"])
        self.assertIn("ثم مشى إلى بيت من بيوت الله", t["tabaraniawsat:1117"])

    def test_owner_fixes_are_applied_and_recorded(self):
        """كل تصحيح وافق عليه المالك في نص حديثه، ومثبت في corrections، ولم يبق اللفظ القديم حيث لا يقع في الجديد."""
        fixes = [f for f in json.loads((ROOT / "decisions/source-fixes.json").read_text(encoding="utf-8"))["fixes"] if "id" in f]
        self.assertEqual(len(fixes), 150)
        for f in fixes:
            r = next(r for r in self.books[f["collection"]] if r["id"] == f["id"])
            self.assertIn(f["replace"], r["text"], f["id"])
            if f["find"] not in f["replace"]:
                self.assertNotIn(f["find"], r["text"], f["id"])
            self.assertIn((f["find"], f["replace"]), [(c["from"], c["to"]) for c in r["corrections"]])

    def test_an_error_of_the_print_is_not_called_a_copying_error(self):
        """قوبلت المواضع بالمطبوع: ما كان لفظه القديم لفظ المطبوع نفسه فوصفه «خطأ في المطبوع»، ومعه الجزء والصفحة."""
        fixes = [f for f in json.loads((ROOT / "decisions/source-fixes.json").read_text(encoding="utf-8"))["fixes"] if "id" in f]
        reads = Counter((f.get("print") or {}).get("reads") for f in fixes)
        self.assertEqual(reads, {"find": 84, "replace": 41, None: 25})
        for f in fixes:
            if f.get("print"):
                self.assertEqual(f["item"].startswith(f"خطأ في المطبوع ({f['print']['loc']}): "), f["print"]["reads"] == "find", f["id"])
        text = next(r["text"] for r in self.books["abdurrazzaq"] if r["id"] == "abdurrazzaq:20812")
        self.assertIn("بينكم وبين هؤلاء ردة", text)      # أُرجع إلى لفظ المطبوع

    def test_fix_that_does_not_match_stops_the_build(self):
        f = {"id": "x:1", "find": "أ ب", "replace": "أ ج", "item": "", "witnesses": [], "decision": {}}
        self.assertEqual(added_editions.fix([{"id": "x:1", "text": "أ ب ت"}], [f])[0]["text"], "أ ج ت")
        for text in ("أ ت", "أ ب أ ب"):
            with self.assertRaises(SystemExit):
                added_editions.fix([{"id": "x:1", "text": text}], [f])

    def test_files_are_what_the_script_builds(self):
        if not all((ROOT / "base/shamela" / b / f"{b}.json").exists() for b in added_editions.EDITIONS):
            self.skipTest("ملفات الشاملة ليست هنا")
        built = added_editions.build()
        for c in BOOKS:
            self.assertEqual(built[c], self.entries[c], c)


if __name__ == "__main__":
    unittest.main()
