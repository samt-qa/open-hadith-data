"""الشروح: كل صف في قاعدة المالك خارج بنصه، والمعرّفات موجودة، ولكل إلحاق دليل، ولا حركات في نص الطبعات."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import hadith_ids  # noqa: E402
from private_data import LIMIT, PRIVATE, SOURCE, read  # noqa: E402
from sharh import BOOKS, DIR, EDITIONS, DB_WORKS, MARKS, coverage, editions, links, load, tokens, works  # noqa: E402

KINDS = {"lemma", "bab", "repeat", "edition"}


def has(run, words):
    return f" {run} " in " " + " ".join(words) + " "


@unittest.skipUnless(PRIVATE.exists(), "الملفات الخاصة ليست هنا")
class Sharh(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {b: load(b) for b in BOOKS}
        cls.ext = {b: list(read(PRIVATE / "sharh" / f"{b}.jsonl.gz")) for b in DB_WORKS}
        cls.hadith = {b: {r["id"]: r for r in hadith_ids.load(b) if r["type"] == "hadith"} for b in BOOKS}
        cls.ids = {b: set(cls.hadith[b]) | {r["id"] for r in hadith_ids.load_extras(b)} for b in BOOKS}

    def test_every_database_row_comes_through_verbatim(self):
        self.assertEqual({p.name.split(".")[0] for p in (PRIVATE / "sharh").glob("*.jsonl.gz")}, set(DB_WORKS))
        for b, src in self.ext.items():
            out = [r for r in self.rows[b] if r["source"] == SOURCE]
            self.assertEqual([(r["ext"], r["text"], r["attribution"]) for r in src],
                             [(r["ext"], r["text"], r["attribution"]) for r in out], b)
            for r, o in zip(src, out):
                more = o.get("extended", {})
                self.assertEqual(o["ids"][:len(r["ids"])], r["ids"])
                self.assertEqual(o["ids"][len(r["ids"]):], list(more))        # الملحق مميَّز من الأصل
                self.assertTrue(set(more.values()) <= KINDS)

    def test_row_format(self):
        known = works()
        for b, rows in self.rows.items():
            self.assertEqual([r["n"] for r in rows], list(range(1, len(rows) + 1)))
            for r in rows:
                self.assertEqual(known[r["work"]]["book"], b)
                self.assertIn(r["kind"], ("hadith", "bab"))
                self.assertIn(r["attribution"], ("verified", "partial", "unverified"))
                self.assertTrue(r["text"].strip())
                self.assertEqual(len(r["ids"]), len(set(r["ids"])), (b, r["n"]))
                self.assertFalse([i for i in r["ids"] if i not in self.ids[b]], (b, r["n"]))
                self.assertEqual("title" in r, r["kind"] == "bab")
                if "next" in r:
                    self.assertIn(r["next"], self.ids[b])

    def test_works_are_documented(self):
        readme = (DIR / "README.md").read_text(encoding="utf-8")
        for key, w in works().items():
            self.assertTrue(w["title"] and w["author"] and w["death"], key)
            self.assertLessEqual(w["death"], 1354, key)                       # لا مؤلف معاصر
            self.assertIn(f"`{key}`", readme)
        self.assertEqual({r["work"] for rows in self.rows.values() for r in rows}, set(works()))

    def test_edition_rows(self):
        for b in BOOKS:
            covered = {i for r in self.ext.get(b, ()) for i in r["ids"]}
            for r in editions(b):
                self.assertFalse(MARKS.search(r["text"]), r["ids"])
                self.assertNotRegex(r["text"], r"<[a-z/]|&[a-z]+;|\x01")
                self.assertNotRegex(r["text"], r"\^|حقوق الطبع|وضبط نصه")      # أرقام حواشٍ، وصفحات غلاف
                self.assertTrue(r["ref"] and (r["source"] == "epub" or r["source"].startswith("shamela:")))
                self.assertFalse(covered & set(r["ids"]), r["ids"])           # للناقص وحده
                self.assertIn(r["work"], set(EDITIONS) | {"sindi_nasai"})
                for run in r.get("lemma", ()):
                    self.assertTrue(has(run, tokens(r["text"])), (r["ids"], run))
                    for i in r["ids"]:
                        self.assertTrue(has(run, tokens(self.hadith[b][i]["text"])), (i, run))

    def test_extended_links_have_evidence(self):
        for b in DB_WORKS:
            text = {r["ext"]: r["text"] for r in self.ext[b]}
            covered = {i for r in self.ext[b] for i in r["ids"]}
            seen, words = set(), {}
            for x in links(b):
                self.assertIn(x["by"], KINDS)
                self.assertNotIn(x["id"], covered)
                self.assertNotIn(x["id"], seen)                               # رابط واحد لكل حديث
                seen.add(x["id"])
                self.assertEqual("near" in x, x["by"] in ("lemma", "repeat"), x)
                self.assertTrue(x["lemma"] or (x["by"] == "edition" and x["printed"]), x)
                t = words.setdefault(x["ext"], tokens(text[x["ext"]]))
                h = tokens(self.hadith[b][x["id"]]["text"])
                for run in x["lemma"]:
                    self.assertTrue(has(run, t), x)
                    self.assertTrue(has(run, h), x)

    def test_coverage_matches_readme(self):
        readme = (DIR / "README.md").read_text(encoding="utf-8")
        for b in BOOKS:
            n, before, linked, after = coverage(b)
            self.assertTrue(before <= linked <= after <= n)
            self.assertIn(f"| {b} | {n:,} | {before:,} | {after:,} |", readme)

    def test_other_books_have_no_rows(self):
        self.assertEqual(load("darimi"), [])

    def test_size(self):
        files = list(DIR.iterdir())
        self.assertTrue(all(p.stat().st_size < LIMIT for p in files))
        self.assertLess(sum(p.stat().st_size for p in files), 40 << 20)


if __name__ == "__main__":
    unittest.main()
