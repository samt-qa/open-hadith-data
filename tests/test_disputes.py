"""حقل الخلاف (scripts/disputes.py)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from disputes import MARKS, build_vowels, load, problems, span, texts, trim  # noqa: E402


class Disputes(unittest.TestCase):
    def test_every_entry_is_valid_and_quoted_from_text(self):
        data = load()
        self.assertTrue(data)
        self.assertEqual(problems(data, texts(set(data)))[:10], [])

    def test_span_needs_whole_word_and_counts_occurrences(self):
        t = "حدثنا أبو سفيان، عن سفيان، عن سفيان"
        self.assertEqual(t[slice(*span(t, "سفيان", 3))], "سفيان")
        self.assertIsNone(span(t, "سفيان", 4))
        self.assertIsNone(span(t, "سفيا"))

    def test_trim_keeps_only_the_difference(self):
        self.assertEqual(trim("ذهب مولى الأنصاري عن أبيه قال", "ذهب مولى الأنصار عن أبيه قال"),
                         ("مولى الأنصاري عن", "مولى الأنصار عن"))
        self.assertIsNone(trim("عن أبيه قال ثم", "عن أبيه قال"))
        self.assertIsNone(trim("أتى رسول الله بضب", "قال بعثه النبي"))

    def test_foreign_quote_is_rejected(self):
        r = dict(kind="text", quote="زيد", occurrence=1, verdict="disputed", reviewed=True, note="ن",
                 adopted={"text": "زيد"}, others=[{"text": "عمرو", "sources": [{"book": "ك"}]}])
        self.assertEqual(problems({"x:1": [r]}, {"x:1": "عن زيد"}), [])
        self.assertEqual(len(problems({"x:1": [r]}, {"x:1": "عن بكر"})), 1)

    def test_shadda_order_does_not_drop_a_vowel_reading(self):
        S, A, U = "\u0651", "\u064e", "\u064f"
        text, other = f"الط{S}{U}هور", f"الط{S}{A}هور"
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "vowels"
            v.mkdir()
            (v / "x.jsonl").write_text(json.dumps({"id": "x:1", "text_vowelled": f"باب {text} له"}) + "\n", encoding="utf-8")
            rows = [{"id": "x:1", "word": f"الط{U}{S}هور", "alternative": f"الط{A}{S}هور", "reason": "ن"},
                    {"id": "x:1", "word": text, "alternative": f"الط{U}{S}هور", "reason": "الوجه نفسه بترتيب آخر"}]
            for r, n in ((rows[0], 1), (rows[1], 0)):
                (v / "x-doubts.jsonl").write_text(json.dumps(r) + "\n", encoding="utf-8")
                out = build_vowels(Path(d))
                self.assertEqual(len(out), n)
                if n:
                    self.assertEqual((out[0]["adopted"]["text"], out[0]["others"][0]["text"]), (text, other))

    def build(self, text, reviewed=(), doubts=()):
        """بناء أوجه الضبط من سجل واحد."""
        with tempfile.TemporaryDirectory() as d:
            v = Path(d) / "vowels"
            v.mkdir()
            rec = {"id": "x:1", "text_vowelled": text, "reviewed": list(reviewed)}
            (v / "x.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
            (v / "x-doubts.jsonl").write_text("".join(json.dumps({"id": "x:1", **r}) + "\n" for r in doubts), encoding="utf-8")
            out = build_vowels(Path(d))
            self.assertEqual(problems({"x:1": out}, {"x:1": MARKS.sub("", text)}), [])
            return out

    def test_reading_from_a_commentary_is_reviewed_and_cites_it(self):
        out = self.build("عن جُنْدُبٍ، قال", [{"word": "جُنْدُبٍ،", "decision": "both", "alternative": "جُنْدَبٍ،", "reason": "وجهان",
                         "evidence": "book", "source": "مشارق الأنوار 1/361؛ تحفة الأحوذي | OEBPS/Text/page_33.xhtml"}])
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0]["reviewed"])
        self.assertEqual((out[0]["adopted"]["text"], out[0]["others"][0]["text"]), ("جُنْدُبٍ", "جُنْدَبٍ"))
        self.assertEqual([(s["book"], s["ref"]) for s in out[0]["others"][0]["sources"]],
                         [("مشارق الأنوار", "1/361"), ("تحفة الأحوذي", None)])

    def test_reading_from_grammar_alone_is_not_reviewed(self):
        out = self.build("لا يُوجَدُ له", [{"word": "يُوجَدُ", "decision": "both", "alternative": "يُوجَدَ", "reason": "ن", "evidence": "grammar"}])
        self.assertEqual([r["reviewed"] for r in out], [False])

    def test_our_corrected_vowelling_is_not_another_reading(self):
        doubt = {"word": "يُحَدِّثُ", "alternative": "يُحَدَّثُ", "reason": "ن"}
        change = {"word": "يُحَدَّثُ", "decision": "changed", "alternative": "يُحَدِّثُ", "reason": "ن", "evidence": "book", "source": "ك 1/1"}
        self.assertEqual(len(self.build("كان يُحَدَّثُ عنه", [], [doubt])), 1)
        self.assertEqual(self.build("كان يُحَدَّثُ عنه", [change], [doubt]), [])
        out = self.build("كان يُحَدَّثُ عنه", [change, {**change, "decision": "both"}], [doubt])
        self.assertEqual([r["reviewed"] for r in out], [True])   # الوجه المراجَع يغني عن غير المراجَع

    def test_repeated_word_needs_its_occurrence(self):
        r = {"word": "مِنْ", "decision": "both", "alternative": "مَنْ", "reason": "ن", "evidence": "grammar"}
        self.assertEqual(self.build("مِنْ أهله مِنْ ملك", [r]), [])
        self.assertEqual([x["occurrence"] for x in self.build("مِنْ أهله مِنْ ملك", [{**r, "occurrence": 2}])], [2])

    def test_alternatives_are_split_and_a_phrase_widens_the_quote(self):
        out = self.build("شَعَرٌ سَبِطَ مِنْ يَوْمِ كذا", [
            {"word": "سَبِطَ", "decision": "both", "alternative": "سَبْطَ / سَبَطَ", "reason": "ن", "evidence": "grammar"},
            {"word": "مِنْ", "decision": "both", "alternative": "مِنْ يَوْمٍ", "reason": "ن", "evidence": "grammar"}])
        self.assertEqual([[o["text"] for o in r["others"]] for r in out], [["سَبْطَ", "سَبَطَ"], ["مِنْ يَوْمٍ"]])
        self.assertEqual((out[1]["quote"], out[1]["adopted"]["text"]), ("من يوم", "مِنْ يَوْمِ"))

    def test_hamza_seat_and_tanween_alif_may_differ_but_other_letters_may_not(self):
        both = {"decision": "both", "reason": "ن", "evidence": "grammar"}
        self.assertEqual(len(self.build("قال إِنْ كان خَيْرًا له", [{**both, "word": "إِنْ", "alternative": "أَنْ"},
                                                                 {**both, "word": "خَيْرًا", "alternative": "خَيْرٌ"}])), 2)
        self.assertEqual(self.build("قال رِيُّهُ", [{**both, "word": "رِيُّهُ", "alternative": "وَرَيُّهُ"}]), [])

    def test_the_same_phrase_is_not_listed_twice(self):
        out = self.build("قال يَا عَبْدُ الله", [{"word": "يَا", "decision": "both", "alternative": "يَا عَبْدَ", "reason": "ن", "evidence": "grammar"}],
                         [{"word": "يَا عَبْدُ", "alternative": "يَا عَبْدَ", "reason": "ن"}])
        self.assertEqual(len(out), 1)


if __name__ == "__main__":
    unittest.main()
