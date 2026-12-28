"""أحكام الألباني من كتبه (scripts/gradings_albani_works.py): decisions/gradings-albani/works.jsonl.gz."""
import gzip
import json
import re
import sys
import unittest
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from gradings import load_finals  # noqa: E402
from gradings_albani_works import BOOKS, GOOD, HELD, MARKS, SAHIHAYN, SUNAN, READ, WORKS, compare, grade_of, hidaya_verdict  # noqa: E402
from hadith_ids import load, load_extras  # noqa: E402

GRADE = ("hadith", "isnad", "general")
WORD = {"sahih": "صحيح|صح(?!ا)|ثابت", "hasan": "حسن", "hasan_sahih": "حسن", "jayyid": "جيد|قوي|لا بأس", "daif": "ضعيف|لا يصح|لم يصح|واه|مضطرب|معضل|منقطع|مرسل", "daif_jiddan": "ضعيف (?:الإسناد )?جدا|واه",
        "munkar": "منكر", "shadh": "شاذ", "mawdu": "موضوع|باطل|كذب|لا أصل"}


@cache
def rows():
    with gzip.open(ROOT / "decisions" / "gradings-albani" / "works.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


@cache
def by_id():
    out = defaultdict(list)
    for r in rows():
        out[r["id"]].append(r)
    return out


def grade(r):
    return next((r[k] for k in GRADE if k in r), None)


def refs(i):
    return {x for r in by_id()[i] for x in r["ref"].split(" | ")} if i in by_id() else set()


class Rows(unittest.TestCase):
    def test_ids_exist(self):
        books = {r["id"].split(":")[0] for r in rows()}
        self.assertLessEqual(books, set(BOOKS))
        ids = {r["id"] for b in books for r in [*load(b), *load_extras(b)] if r.get("id")}
        self.assertEqual({r["id"] for r in rows()} - ids, set())

    def test_no_row_twice(self):
        same = Counter((r["id"], *(r.get(k) for k in GRADE), r.get("qualified"), r.get("part"), None if grade(r) else r["text"]) for r in rows())
        self.assertEqual([k for k, n in same.items() if n > 1], [])

    def test_only_hadiths_without_his_ruling(self):
        have = set()
        for p in sorted((ROOT / "gradings").glob("*.jsonl")):
            for line in p.read_text(encoding="utf-8").splitlines():
                r = json.loads(line)
                if r["by"] == "albani" and r.get("source") != "albani-works":
                    have.add(r["id"])
        # إلا ما أضافه المالك من حكم يخالف الموجود
        more = {i: set(f["add"]) for i, f in load_finals().items() if "add" in f}
        read = {i: {f"{ {**WORKS, **READ}[r['work']][1]} ({r['n']})" for r in f["read"]} for i, f in load_finals().items() if "read" in f}
        self.assertEqual(len(read), 8)
        self.assertEqual(set(more) & set(read), set())
        self.assertEqual(have & set(by_id()), set(more) | (set(read) & have))
        self.assertEqual({i: refs(i) & r for i, r in read.items()}, read)
        self.assertEqual({i: refs(i) for i in more}, more)

    def test_every_row_says_where_it_is_from(self):
        titles = "|".join(re.escape(t) for _, t in [*WORKS.values(), *READ.values()])
        one = rf"(?:{titles}) \(\d+\)"
        for r in rows():
            self.assertEqual((r["by"], r["source"]), ("albani", "albani-works"), r["id"])
            self.assertRegex(r["ref"], rf"^{one}(?: \| {one})*$", r["id"])
            self.assertEqual(len(set(r["ref"].split(" | "))), len(r["ref"].split(" | ")), r["id"])

    def test_class_agrees_with_the_words(self):
        for r in rows():
            g = grade(r)
            self.assertTrue(g or r.get("flaws"), r["id"])
            self.assertNotRegex(r["text"], MARKS.pattern, r["id"])
            if g:
                self.assertRegex(r["text"], WORD[g], (r["id"], g))

    def test_ruling_on_the_isnad_is_not_put_on_the_hadith(self):
        for r in rows():
            if re.match(r"و?(?:هذا )?(?:إسناده?|سنده?)(?!\w)", r["text"]):
                self.assertNotIn("hadith", r, (r["id"], r["text"]))

    def test_scope_is_left_out_only_when_the_ruling_is_on_our_book_or_chain(self):
        own = re.compile(r"أبي داود|سنن النسائي|سنن الترمذي|هداية الرواة|السلسلة|إرواء")
        for r in rows():
            self.assertIn(r.get("scope", "matn"), ("matn",))
            self.assertIn(r.get("part", True), (True,))
            if "scope" not in r:
                self.assertRegex(r["ref"].split(" | ")[0], own, r["id"])


class Sahihayn(unittest.TestCase):
    def test_nothing_but_sound(self):
        """ما انتقده في الصحيحين ينتظر المالك، فلا يخرج هنا."""
        for r in rows():
            if r["id"].split(":")[0] in SAHIHAYN:
                self.assertIn(grade(r), GOOD, r["id"])
                self.assertNotIn("qualified", r, r["id"])

    def test_held_are_absent(self):
        self.assertEqual(set(HELD) & set(by_id()), set())
        self.assertTrue(all(i.split(":")[0] in SAHIHAYN for i in HELD))


class Matching(unittest.TestCase):
    def test_fasting_ramadan_is_not_standing_it(self):
        self.assertFalse(compare("من صام رمضان ايمانا واحتسابا غفر له".split(), "من قام رمضان ايمانا واحتسابا غفر له".split())[3])
        self.assertTrue(compare("من صام رمضان ايمانا واحتسابا غفر له".split(), "من صام رمضان ايمانا واحتسابا غفر له".split())[3])
        self.assertIn("إرواء الغليل (906)", refs("bukhari:37"))      # قام
        self.assertEqual(refs("bukhari:38"), {"صحيح الجامع (6326)"})   # صام

    def test_ruling_on_the_prophets_words_is_not_given_to_a_companions(self):
        """«حذف السلام سنة» ضعّفه مرفوعًا، وهو في الحاكم (939) موقوف."""
        self.assertNotIn("hakim:939", by_id())

    def test_part_of_our_hadith_is_marked(self):
        self.assertTrue(all(r.get("part") for r in by_id()["ahmad:2623"]))
        self.assertTrue(all(r.get("part") for r in by_id()["ahmad:6521"]))
        self.assertEqual({(grade(r), r.get("part", False)) for r in by_id()["ahmad:26634"]}, {("daif", False), ("sahih", True)})

    def test_works_that_disagree_give_a_row_each(self):
        """صحيح الجامع (1255) حسن، ثم ضعفه جدا في الضعيفة (1385)."""
        self.assertEqual({(grade(r), r["ref"]) for r in by_id()["hakim:2010"]}, {("hasan", "صحيح الجامع (1255)"), ("daif_jiddan", "السلسلة الضعيفة (1385)")})

    def test_sound_wording_in_muslim_is_kept(self):
        """الشاذ عنده «آخر الكهف»، ولفظ مسلم هنا «من أول»."""
        self.assertEqual([grade(r) for r in by_id()["muslim:257.4"]], ["sahih"])

    def test_limiting_clause_is_kept(self):
        r, = by_id()["tirmidhi:3604.5"]
        self.assertEqual((r["text"], r.get("qualified"), "scope" in r), ("صحيح دون الرفع", True, False))

    def test_his_book_on_the_same_collection_has_no_scope(self):
        for r in rows():
            if r["id"].split(":")[0] in SUNAN and re.search("أبي داود|سنن النسائي|سنن الترمذي", r["ref"]):
                self.assertNotIn("scope", r, r["id"])


class Words(unittest.TestCase):
    def test_grades(self):
        self.assertEqual(grade_of("صحيح لغيره")[0], "sahih")
        self.assertEqual(grade_of("إسناده ضعيف")[:2], (None, "daif"))
        self.assertTrue(grade_of("صحيح دون قوله كذا")[4])

    def test_note_of_the_editor_is_not_his(self):
        self.assertIsNone(hidaya_verdict("إسناده ضعيف. (ع)"))
        self.assertEqual(hidaya_verdict("قلت: وإسناده ضعيف، فيه فلان بن فلان"), "وإسناده ضعيف")
        self.assertEqual(hidaya_verdict("وإسناده حسن أو صحيح، رجاله ثقات"), "وإسناده حسن أو صحيح، رجاله ثقات")


if __name__ == "__main__":
    unittest.main()
