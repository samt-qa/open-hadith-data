"""معرّفات الرواة: لا تضيع ترجمة من التقريب، ولا يبقى لشخص واحد معرّفان بلا same_as."""
import collections
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from names_link import taqrib  # noqa: E402

BOOKS = "bukhari muslim tirmidhi nasai malik abudawud ibnmajah darimi ahmad".split()
NAMES = {b: {r["id"]: r for r in map(json.loads, (ROOT / f"vowels/names/{b}.jsonl").open(encoding="utf-8"))} for b in BOOKS}


class NamesIds(unittest.TestCase):
    @unittest.skipUnless((ROOT / "كتب الضبط/8609/8609.json").exists(), "كتاب التقريب ليس في المستودع")
    def test_taqrib_entries_hidden_by_layout(self):
        got = {t["no"]: t["text"] for t in taqrib()}
        self.assertTrue(got[1070].startswith("حبان ابن واسع"))      # ملتصقة بآخر 1069
        self.assertNotIn("واسع", got[1069])
        self.assertIn(1301, got)
        self.assertTrue(got[7117].startswith("نصر بن عبد الرحمن المكي"))   # بين قوسين

    def test_ids_checked_against_shamela_pages(self):
        for b, i, no in (("tirmidhi", 11149, 7602), ("abudawud", 6963, 7601), ("nasai", 7701, 8697), ("nasai", 6537, 7117),
                         ("abudawud", 2162, 2105), ("ahmad", "taqrib-2522", 2522), ("ibnmajah", 2557, 2521), ("ahmad", 2557, 2521), ("ahmad", 333, 8279)):
            self.assertEqual(NAMES[b][i]["taqrib_no"], no, (b, i))
        self.assertNotIn(2162, NAMES["malik"])                      # «زياد» فيه شبطون
        self.assertEqual(NAMES["malik"][18327]["mentions"], 12)

    def test_one_person_has_no_second_id(self):
        ids = collections.defaultdict(set)
        for d in NAMES.values():
            for i, r in d.items():
                if r["taqrib_no"] and isinstance(i, int):
                    ids[r["taqrib_no"]].add(i)
        bad = [(b, i) for b, d in NAMES.items() for i, r in d.items()
               if str(i).startswith("taqrib-") and ids.get(r["taqrib_no"]) and r.get("same_as") not in ids[r["taqrib_no"]]]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
