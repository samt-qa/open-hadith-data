"""تصحيح معرّفات الرواة في الكتب الموسومة (decisions/narrator-fixes.json)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import export_release as er  # noqa: E402


class NarratorFixes(unittest.TestCase):
    def setUp(self):
        self.old = er.NARRATOR_FIXES
        er.NARRATOR_FIXES = {"x:1": [{"id": "x:1", "position": 2, "name": "سفيان", "from": 2478, "to": 2472}]}

    def tearDown(self):
        er.NARRATOR_FIXES = self.old

    def rec(self, i=2478, name="سُفْيَانَ"):
        return {"id": "x:1", "narrators": [{"id": 6792, "name": "وكيع"}, {"id": i, "name": name}]}

    def test_applied_without_touching_source(self):
        r = self.rec()
        self.assertEqual([n["id"] for n in er.fix_narrators(r)], [6792, 2472])
        self.assertEqual(r["narrators"][1]["id"], 2478)

    def test_mismatch_fails(self):
        for r in (self.rec(i=1), self.rec(name="شعبة"), {"id": "x:1", "narrators": []}):
            with self.assertRaises(SystemExit):
                er.fix_narrators(r)

    def test_other_records_unchanged(self):
        r = {**self.rec(), "id": "x:2"}
        self.assertEqual(er.fix_narrators(r), r["narrators"])

    def test_decisions_file(self):
        fixes = json.loads((ROOT / "decisions" / "narrator-fixes.json").read_text(encoding="utf-8"))["fixes"]
        self.assertEqual(len({(f["id"], f["position"]) for f in fixes}), len(fixes))
        for f in fixes:
            self.assertNotEqual(f["from"], f["to"])
            self.assertTrue(f["reason"])


if __name__ == "__main__":
    unittest.main()
