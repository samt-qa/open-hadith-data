"""external/: الأعداد توافق stats.json، والمعرّفات موجودة، ولا علامات باقية، ولا نص منسوب إلينا."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from external_import import EXT, LIMIT, SOURCE, check, clean, files, read  # noqa: E402


class External(unittest.TestCase):
    def test_counts_links_and_encoding(self):
        self.assertEqual(check()[:10], [])

    def test_clean_removes_marks_not_words(self):
        self.assertEqual(clean("<div class='x'>قوله R12 ( نص )@@ /45 آخر</div>\r\n"), "قوله ( نص ) آخر")

    def test_source_is_named_and_kept_apart(self):
        src = json.loads((EXT / "sources.json").read_text(encoding="utf-8"))
        self.assertEqual(src["id"], SOURCE)
        self.assertIn("لا تشمل هذا المجلد", src["rights"])
        self.assertTrue(all(p.stat().st_size < LIMIT for p in files()))

    def test_modern_rulings_are_in_their_own_folder(self):
        who = json.loads((EXT / "sources.json").read_text(encoding="utf-8"))["scholars"]
        for folder, modern in (("rulings", False), ("rulings-modern", True)):
            for p in (EXT / folder).glob("*.jsonl.gz"):
                self.assertTrue(all(who[r["by"]]["modern"] is modern for r in read(p)), p.name)

    def test_hadith_text_is_not_copied(self):
        for p in (EXT / "hadiths").glob("*.jsonl.gz"):
            self.assertFalse({"text", "brief", "search_text"} & set(next(iter(read(p)))), p.name)


if __name__ == "__main__":
    unittest.main()
