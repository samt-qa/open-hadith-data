"""external/: الأعداد توافق stats.json، والمعرّفات موجودة، ولا علامات باقية، ولا نص منسوب إلينا."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from external_import import EXT, LIMIT, SOURCE, check, clean, files, parse, read  # noqa: E402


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

    def test_parse_keeps_words_and_marks_places(self):
        r = parse("/80 5 ( م ) /80 # 1 : 6 # /4 حَدَّثَنَا /1 L1 R12 زَيْدٌ /1، قَالَ :/69 /3 \" لَا /40 R7 تَفْعَلْ /40 /66 R3 /66، \". /3 /69"
                  " <div class='albany'>حكم الحديث: صحيح</div>")
        t = r["text"]
        self.assertEqual(t, 'حَدَّثَنَا زَيْدٌ، قَالَ : " لَا تَفْعَلْ، ".')
        self.assertEqual(r["label"], "5 ( م )")
        self.assertEqual([(t[a:b], n) for a, b, n in r["narrators"]], [("زَيْدٌ", 12)])
        self.assertEqual([(t[a:b], n) for a, b, n in r["gharib"]], [("تَفْعَلْ", 7)])
        self.assertEqual([t[a:b] for a, b in r["matn"]], ['" لَا تَفْعَلْ، ".'])
        self.assertEqual([(t[:a][-3:], n) for a, n in r["notes"]], [("عَلْ"[-3:], 3)])

    def test_external_text_is_only_in_its_folder(self):
        for p in (EXT / "hadiths").glob("*.jsonl.gz"):
            self.assertFalse({"text", "brief", "search_text"} & set(next(iter(read(p)))), p.name)


if __name__ == "__main__":
    unittest.main()
