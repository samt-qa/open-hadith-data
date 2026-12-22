"""فحص روابط الأحاديث: المعرّفات موجودة، والرابط من الجهتين، والأعلام مطابقة للكتب."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from parallels import NINE, companion, stem  # noqa: E402

FILE = ROOT / "links/parallels.jsonl"


class Links(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with FILE.open(encoding="utf-8") as f:
            cls.rows = {r["id"]: r for r in map(json.loads, f)}

    def test_two_way(self):
        for r in self.rows.values():
            for t in ("same", "unknown"):
                for k, s in r.get(t, {}).items():
                    self.assertEqual(self.rows[k][t][r["id"]], s)
            for k in r.get("shahid", []):
                self.assertIn(r["id"], self.rows[k]["shahid"])

    def test_books(self):
        for r in self.rows.values():
            books = {k.split(":")[0] for k in [r["id"], *r.get("same", {})]}
            self.assertEqual(r["books"], [b for b in NINE if b in books])
            self.assertEqual(r["agreed_upon"], {"bukhari", "muslim"} <= books)

    def test_known(self):
        # حديثا «إنما الأعمال» و«بني الإسلام على خمس» في الصحيحين
        self.assertIn("muslim", self.rows["bukhari:1"]["books"])
        self.assertIn("muslim", self.rows["bukhari:8"]["books"])

    def test_companion(self):
        self.assertEqual(companion("عن هشام بن عروة عن أبيه عن عائشة قالت", ""), "aisha")
        self.assertEqual(companion("عن الأعرج عن أبي هريرة أن رسول الله ﷺ قال", ""), "abuhurayra")

    def test_stem(self):
        self.assertEqual(stem("بالصلاه"), stem("صلاه"))


if __name__ == "__main__":
    unittest.main()
