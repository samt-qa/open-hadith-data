"""حقل الخلاف (scripts/disputes.py)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from disputes import build_vowels, load, problems, span, texts, trim  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
