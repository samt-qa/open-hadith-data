"""فحوص على نص الأحاديث المستخرج: لا رمز دخيل، ولا عنوان مكسور. يُتخطى إن لم يُستخرج النص (text/ خارج git)."""
import re
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from hadith_ids import COLLECTIONS, load  # noqa: E402

SYMBOL = re.compile(r"[A-Za-z&_¬<>\\=|@#$%^~`]")


def scan(book):
    text, title = [], []
    for r in load(book):
        if r["type"] == "hadith" and SYMBOL.search(r.get("text") or ""):
            text.append(r.get("id"))
        t = r.get("title")
        if t and (SYMBOL.search(t) or re.search(r"\s{2}|\n|(?<!\.)[.،]$", t)):
            title.append((book, t[-40:]))
    return text, title


@unittest.skipUnless(all((ROOT / f"text/{b}/{b}.jsonl").exists() for b in COLLECTIONS), "النص غير مستخرج")
class Text(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ProcessPoolExecutor(6) as p:
            found = list(p.map(scan, COLLECTIONS))
        cls.text = [x for t, _ in found for x in t]
        cls.title = [x for _, t in found for x in t]

    def test_no_stray_symbol_in_a_hadith(self):
        self.assertEqual(self.text, [])

    def test_titles_are_clean(self):
        self.assertEqual(self.title, [])


if __name__ == "__main__":
    unittest.main()
