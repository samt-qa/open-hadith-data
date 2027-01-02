"""أمثلة Docs/FAQ.md والعيّنة samples/sample.jsonl تعمل كما كُتبت."""
import json
import re
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAQ = (ROOT / "Docs" / "FAQ.md").read_text(encoding="utf-8")
SAMPLE = [json.loads(x) for x in (ROOT / "samples" / "sample.jsonl").read_text(encoding="utf-8").splitlines()]


class Docs(unittest.TestCase):
    def test_sample(self):
        self.assertEqual(len({r["collection"] for r in SAMPLE}), 27)
        fields = set(json.loads((ROOT / "Docs" / "record.schema.json").read_text(encoding="utf-8"))["properties"])
        for r in SAMPLE:
            self.assertLessEqual(set(r), fields, r["id"])

    def test_faq_code(self):
        search, vowelled = re.findall(r"```python\n(.*?)```", FAQ, re.S)
        sql = re.search(r"```sql\n(.*?)```", FAQ, re.S)[1]
        ns = {}
        exec(search.split("db = ")[0], ns)
        exec(vowelled, ns)
        db = sqlite3.connect(":memory:")
        db.execute("CREATE TABLE hadith_refs (hadith_id TEXT, system TEXT, value TEXT)")
        for r in SAMPLE:
            self.assertEqual(ns["normalise"](r["text"]), r["text_plain"], r["id"])
            db.executemany("INSERT INTO hadith_refs VALUES (?,?,?)", [(r["id"], k, str(v)) for k, v in r["refs"].items()])
            for part in ("isnad", "matn"):
                if r.get("text_vowelled") and r.get(part):
                    v = ns["vowelled"](r, part)
                    self.assertEqual(re.sub("[\u064b-\u0652]", "", v), r[part], (r["id"], part))
                    self.assertNotEqual(v, r[part])
        self.assertEqual(db.execute(sql).fetchall(), [("muslim:101.7",)])

    def test_every_question_in_both_languages(self):
        ar, en = FAQ.split("\n# English\n")
        self.assertEqual(ar.count("\n### "), en.count("\n### "))


if __name__ == "__main__":
    unittest.main()
