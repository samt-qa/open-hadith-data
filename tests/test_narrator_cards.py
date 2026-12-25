"""بطاقات الرواة: المنقول كامل بلا تكرار، والمصدر مذكور، ولا يُجمع راويان بلا ربط."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from external_import import SOURCE, read  # noqa: E402
from narrator_cards import APART, OUT, check, same_year, source, sources, years  # noqa: E402

CARDS = {c["id"]: c for c in read(OUT)}


class NarratorCards(unittest.TestCase):
    def test_nothing_lost_repeated_or_merged(self):
        self.assertEqual(check(list(CARDS.values()))[:10], [])

    def test_malik(self):
        c = CARDS[5361]
        self.assertEqual((c["name"], c["ext"], len(c["opinions"]), len(c["sources"])), ("مالك بن أنس", 6442, 23, 30))
        self.assertEqual(c["kunya"], [{"text": "أبو عبد الله", "from": [SOURCE, "taqrib"]}])
        self.assertEqual(c["death"][0]["years"], [179, 178])
        self.assertEqual({t["card"] for t in c["teachers"][:2]}, {5917, 6509})   # الزهري ونافع

    def test_one_id_for_two_people_is_split(self):
        self.assertEqual(CARDS[3714]["ext"], 3395)                               # عبد الله بن صالح
        self.assertNotIn(("bukhari", 3714), {(e["collection"], e["id"]) for e in CARDS[3714]["entries"]})
        self.assertIn(("bukhari", 3714), {(e["collection"], e["id"]) for e in CARDS[3997]["entries"]})   # عبد الله بن يوسف

    def test_wrong_links_stay_apart_with_a_reason(self):
        for x, why in APART.items():
            self.assertEqual(CARDS[f"ext-{x}"]["entries"], [])
            self.assertIn(why, [p["reason"] for p in CARDS[f"ext-{x}"]["possible"]])

    def test_disagreement_keeps_both(self):
        c = CARDS[2181]                                                          # زيد بن الحباب
        self.assertIn("death", c["differs"])
        self.assertEqual({tuple(h["from"]) for h in c["death"]}, {(SOURCE,), ("taqrib",)})

    def test_years(self):
        self.assertEqual(years("179هـ ، وقيل : 178هـ .")[0], [179, 178])
        self.assertTrue(same_year(145, "ما بين 140هـ : 150هـ ."))
        self.assertFalse(same_year(230, "203هـ"))

    def test_source_is_parsed_only_when_clear(self):
        self.assertEqual(source("الجرح والتعديل (2/235) رقم (828) .")["places"], [{"vol": 2, "page": 235, "no": 828}])
        self.assertEqual(source("تاريخ ابن معين (3/116،201) ."), {"text": "تاريخ ابن معين (3/116،201) ."})
        self.assertEqual([s["text"] for s in sources(["كتاب", "(صـ 5) .", "", "كتاب آخر (صـ 1) .", "كتاب آخر (صـ 1) ."])],
                         ["كتاب (صـ 5) .", "كتاب آخر (صـ 1) ."])


if __name__ == "__main__":
    unittest.main()
