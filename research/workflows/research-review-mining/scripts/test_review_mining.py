#!/usr/bin/env python3
"""Offline tests for review_mining.py.

No network, no key and no waiting. The companies, the reviewers and their reviews are invented.

Run:
    python3 -m unittest test_review_mining -v
"""
from __future__ import annotations

import ast
import contextlib
import copy
import csv
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import review_mining as rm  # noqa: E402

NOW = datetime(2026, 12, 30, 12, 0)
OWN, RIVAL = "Fernbook", "Tidewell"
PLAY_HEADERS = ["Package Name", "App Version Code", "App Version Name", "Reviewer Language", "Device", "Review Submit Date and Time",
                "Review Submit Millis Since Epoch", "Review Last Update Date and Time", "Review Last Update Millis Since Epoch", "Star Rating", "Review Title",
                "Review Text", "Developer Reply Date and Time", "Developer Reply Millis Since Epoch", "Developer Reply Text", "Review Link"]
LONG = "The calendar sync with my work account breaks every other week"
WORDS = ("amber birch cedar delta ember fjord grove hazel ivory jade kelp lemon maple nickel olive pearl quartz raven slate topaz umber violet willow xenon yarrow "
         "zinc acorn basil coral dune").split()


def sentence(n: int) -> str:
    """A text of ten words that shares few words with that of another number."""
    return " ".join(WORDS[(n * 7 + i * (n % 5 + 1)) % len(WORDS)] + str(n) for i in range(10))


class Folder(unittest.TestCase):
    """A folder for the run, and short ways to run the tool."""

    def setUp(self) -> None:
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.out = os.path.join(self.dir, "out")

    def path(self, name: str) -> str:
        return os.path.join(self.dir, name)

    def write(self, name: str, content) -> str:
        with open(self.path(name), "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return self.path(name)

    def main(self, *args) -> tuple:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rm.main([str(a) for a in args], now=lambda: NOW)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *args) -> str:
        code, out, err = self.main(*args)
        self.assertEqual((code, err), (0, ""), out)
        return out

    def refused(self, *args) -> str:
        code, _, err = self.main(*args)
        self.assertEqual(code, 2, err)
        self.assertTrue(err.strip())
        self.assertNotIn("Traceback", err)
        return err

    def read_args(self, name: str, content=None, product: str = OWN, role: str = "own", site: str = "Shop A", how: str = "export", out: str = "", more=()) -> list:
        path = self.path(name) if content is None else self.write(name, content)
        return ["read", "--out", out or self.out, "--product", product, "--role", role, "--file", path, "--site", site, "--how", how, *more]

    def read(self, name: str, content=None, **more) -> str:
        return self.ok(*self.read_args(name, content, **more))

    def data(self, out: str = "") -> dict:
        return self.json(rm.REVIEWS_FILE, out)

    def json(self, name: str, out: str = "") -> dict:
        with open(os.path.join(out or self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name: str, out: str = "") -> str:
        with open(os.path.join(out or self.out, name), encoding="utf-8") as f:
            return f.read()

    def sheet(self, name: str, out: str = "") -> list:
        with open(os.path.join(out or self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def rows(self) -> list:
        return [r for f in self.data()["files"] for r in f["rows"]]

    def prepare(self, *more, out: str = "") -> str:
        return self.ok("prepare", "--out", out or self.out, *more)

    def facts(self, product: str = OWN, out: str = "") -> dict:
        return next(p for p in self.data(out)["set"]["products"] if p["product"] == product)

    def ids(self, product: str = OWN, out: str = "") -> list:
        return [r["id"] for r in self.facts(product, out)["reviews"]]


def table(rows: list, headers=("id", "date", "rating", "title", "text")) -> str:
    out = io.StringIO()
    csv.writer(out).writerows([headers] + rows)
    return out.getvalue()


def blocks(*texts) -> str:
    return "\n---\n".join(texts)


# ---------------------------------------------------------------------------
# read
# ---------------------------------------------------------------------------

class TheScript(unittest.TestCase):
    def test_it_imports_nothing_that_can_send_a_request(self):
        with open(os.path.join(HERE, "review_mining.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                found.add((node.module or "").split(".")[0])
        self.assertFalse(found & {"socket", "urllib", "http", "ssl", "ftplib", "smtplib", "subprocess", "asyncio", "importlib"})
        self.assertNotIn("__import__", ast.dump(tree))


class Decoding(Folder):
    TEXT = "text,rating\nTr\u00e8s bien et facile,5\n"

    def encoding(self, content: bytes) -> str:
        out = self.read("a.csv", content, more=["--replace"])
        self.assertEqual(self.rows()[0]["parts"][0]["text"], "Tr\u00e8s bien et facile")
        self.said = out
        return self.data()["files"][0]["encoding"]

    def test_the_encodings(self):
        self.assertEqual(self.encoding(self.TEXT.encode("utf-8")), "UTF-8")
        self.assertEqual(self.encoding(self.TEXT.encode("utf-8-sig")), "UTF-8")
        self.assertEqual(self.encoding(self.TEXT.encode("utf-16")), "UTF-16")
        self.assertEqual(self.encoding(b"\xfe\xff" + self.TEXT.encode("utf-16-be")), "UTF-16")
        self.assertEqual(self.encoding(("text,rating" + "," * 100 + "\n" + self.TEXT.split("\n")[1]).encode("utf-16-le")), "UTF-16")
        self.assertEqual(self.encoding(("text,rating" + "," * 100 + "\n" + self.TEXT.split("\n")[1]).encode("utf-16-be")), "UTF-16")
        self.assertEqual(self.encoding(self.TEXT.encode("cp1252")), "Windows-1252")
        self.assertIn("read as Windows-1252", self.said)

    def test_what_cannot_be_decoded(self):
        self.assertIn("cannot be decoded", self.refused(*self.read_args("a.csv", b"text\nbad \x81\x8d sign\n")))
        self.assertIn("CSV", self.refused(*self.read_args("a.csv", b"PK\x03\x04rest")))
        self.assertFalse(os.path.exists(self.out))

    def test_the_separator_and_a_cell_with_line_breaks(self):
        for separator in ",;\t":
            self.read("a.csv", f'date{separator}text\n2026-01-02{separator}"one, two; three\r\nfour ""five"""\n', more=["--replace"])
            self.assertEqual(self.rows()[0]["parts"], [{"label": "text", "text": 'one, two; three\nfour "five"'}])
        self.read("b.tab", "date\ttext, long\ttext\n2026-01-02\tx\ty z\n")
        self.assertEqual(self.data()["files"][1]["format"], "tsv")

    def test_the_format(self):
        self.read("a.dat", '[{"text": "a fine tool"}]')
        self.read("b.dat", "[not json] but a review")
        self.read("c.dat", "text\nfine tool\n", more=["--format", "csv"])
        self.assertEqual([f["format"] for f in self.data()["files"]], ["json", "text", "csv"])

    def test_a_file_that_is_too_large(self):
        most, rm.MAX_FILE_BYTES = rm.MAX_FILE_BYTES, 10
        try:
            self.assertIn("larger than 10 bytes", self.refused(*self.read_args("a.csv", "text\nlong enough\n")))
        finally:
            rm.MAX_FILE_BYTES = most


class Columns(Folder):
    def file(self) -> dict:
        return self.data()["files"][-1]

    def test_the_play_console_export(self):
        row = ["test.fern.app", "12", "1.2", "en", "pixel", "2026-11-03T10:11:12Z", "1", "2026-11-04T00:00:00Z", "2", "4", "Good", LONG, "2026-11-05T00:00:00Z", "3",
               "Thank you Zebulon", "https://play.test/r/1"]
        self.read("play.csv", table([row], PLAY_HEADERS).encode("utf-16"))
        file = self.file()
        self.assertEqual(file["mapping"], {"text": ["Review Text"], "title": "Review Title", "rating": "Star Rating", "date": "Review Submit Date and Time", "id": "",
                                           "link": "Review Link", "keep": []})
        self.assertEqual(file["reply_columns_left_out"], [h for h in PLAY_HEADERS if h.startswith("Developer Reply")])
        self.assertEqual(file["person_columns_left_out"], [])
        self.assertIn("Reviewer Language", file["not_used"])
        stored = file["rows"][0]
        self.assertEqual((stored["date"], stored["rating"], stored["title"], stored["link"]), ("2026-11-03", 4, "Good", "https://play.test/r/1"))
        self.assertNotIn("Zebulon", self.text(rm.REVIEWS_FILE))

    def test_the_business_profile_fields(self):
        item = {"name": "accounts/1/reviews/2", "reviewId": "abc", "reviewer": {"profilePhotoUrl": "https://shop.test/zeb.png", "displayName": "Zebulon Q", "isAnonymous": False},
                "starRating": "FOUR", "comment": "Easy to book a room", "createTime": "2026-10-02T09:00:00Z", "updateTime": "2026-10-03T09:00:00Z",
                "reviewReply": {"comment": "Thanks Zebulon", "updateTime": "2026-10-04T09:00:00Z"}, "reviewMediaItems": [{"x": 1}], "reviewReplyUrl": "https://shop.test/reply"}
        self.read("gbp.json", json.dumps({"reviews": [item]}))
        file, row = self.file(), self.rows()[0]
        self.assertEqual(file["mapping"]["text"], ["comment"])
        self.assertEqual((row["source_id"], row["rating"], row["rating_as_written"], row["date"]), ("abc", 4, "FOUR", "2026-10-02"))
        self.assertEqual(row["parts"], [{"label": "comment", "text": "Easy to book a room"}])
        self.assertEqual(set(file["person_columns_left_out"]), {"name", "reviewer.profilePhotoUrl", "reviewer.displayName"})
        self.assertEqual(set(file["reply_columns_left_out"]), {"reviewReply.comment", "reviewReply.updateTime", "reviewReplyUrl"})
        self.assertIn("reviewMediaItems", file["not_used"])
        for word in ("Zebulon", "zeb.png", "Thanks"):
            self.assertNotIn(word, self.text(rm.REVIEWS_FILE))

    def test_attributes_are_lifted_and_every_list_key_is_known(self):
        for key in rm.JSON_LISTS:
            self.read("a.json", json.dumps({"x": 1, key: [{"id": "7", "attributes": {"body": "fine tool", "rating": 3, "reviewerNickname": "Zeb"}}, "no object"]}), more=["--replace"])
            row = self.rows()[0]
            self.assertEqual((row["source_id"], row["rating"], row["parts"][0]["text"]), ("7", 3, "fine tool"))
        self.assertIn("no list of reviews", self.refused(*self.read_args("b.json", '{"x": 1}')))
        self.assertIn("not valid JSON", self.refused(*self.read_args("b.json", "{x")))

    def test_pros_and_cons_become_parts_in_the_order_of_the_file(self):
        self.read("a.csv", table([["bad export", "Nice", "fast help", "all fine", "12"]], ["What do you dislike about it?", "Headline", "Pros", "Review", "Likes"]))
        self.assertEqual([p["label"] for p in self.rows()[0]["parts"]], ["What do you dislike about it?", "Pros", "Review"])
        self.assertEqual(self.rows()[0]["title"], "Nice")
        self.assertIn("Likes", self.file()["not_used"])         # a count of likes is no text

    def test_the_first_known_text_header_wins(self):
        self.read("a.csv", table([["a word here", "the review"]], ["Comment", "Review Text"]))
        self.assertEqual(self.file()["mapping"]["text"], ["Review Text"])

    def test_the_header_may_stand_lower(self):
        self.read("a.csv", "My export,\n\nDate,Body\n2026-01-02,works well\n")
        self.assertEqual((self.rows()[0]["row"], self.rows()[0]["date"]), (4, "2026-01-02"))
        far = "x,y\n" * rm.HEADER_ROWS + "Date,Body\n2026-01-02,works well\n"
        self.assertIn("It has: x, y", self.refused(*self.read_args("b.csv", far)))

    def test_every_option_that_names_a_column(self):
        content = table([["it breaks", "often", "Hm", "8", "3/4/2026", "k1", "https://shop.test/1", "Pro"]], ["Q1", "Q2", "Head", "Points", "When", "Key", "Where", "Plan type"])
        self.read("a.csv", content, more=["--text", "Q2", "--text", "q1", "--title", "Head", "--rating", "Points", "--scale", "10", "--date", "When", "--date-order", "dmy",
                                          "--id", "Key", "--link", "Where", "--keep", "Plan type"])
        row = self.rows()[0]
        self.assertEqual([p["text"] for p in row["parts"]], ["often", "it breaks"])
        self.assertEqual((row["title"], row["rating"], row["scale"], row["date"], row["source_id"], row["link"], row["extra"]),
                         ("Hm", 8, 10, "2026-04-03", "k1", "https://shop.test/1", {"Plan type": "Pro"}))
        for option in ("--text", "--title", "--rating", "--date", "--id", "--link", "--keep"):
            more = [option, "Nowhere"] + ([] if option == "--text" else ["--text", "Q1"])
            self.assertIn("no such column", self.refused(*self.read_args("b.csv", content, more=more)), option)

    def test_no_text_column_lists_the_headers(self):
        self.assertIn("It has: Alpha, Beta", self.refused(*self.read_args("a.csv", "Alpha,Beta\n1,2\n")))
        self.assertIn("It has: alpha", self.refused(*self.read_args("a.json", '[{"alpha": 1}]')))

    def test_persons_and_replies_are_barred_from_every_option(self):
        content = table([["fine tool", "Zebulon", "zeb@mail.test", "thanks"]], ["Text", "Reviewer Name", "E-Mail", "Owner response"])
        self.read("a.csv", content)
        self.assertEqual(self.file()["person_columns_left_out"], ["Reviewer Name", "E-Mail"])
        for option in ("--keep", "--text", "--title", "--id"):
            for column in ("Reviewer Name", "E-Mail"):
                self.assertIn("holds a person", self.refused(*self.read_args("b.csv", content, more=[option, column])))
            self.assertIn("holds a reply", self.refused(*self.read_args("b.csv", content, more=[option, "Owner response"])))

    def test_which_headers_name_a_person(self):
        for header in ("name", "Reviewer", "USER", "customer", "By", "review_author", "Nickname", "displayname", "userName", "First Name", "email address", "Phone", "avatar_url"):
            self.assertTrue(rm.is_person(header), header)
        for header in ("Reviewer Language", "Package Name", "App Version Name", "Device", "Review Title", "reviewer.isAnonymous", "Country"):
            self.assertFalse(rm.is_person(header), header)

    def test_which_headers_name_a_postal_address(self):
        for header in ("Address", "address1", "Address Line 2", "billing_address", "billingaddress", "streetAddress", "Street", "Postcode", "post code", "Postal Code", "postalCode", "ZIP",
                       "zipCode", "zip_code", "zipcode"):
            self.assertTrue(rm.is_person(header), header)
        for header in ("Was your problem addressed?", "Streetwear", "Zipper", "Unzipped size", "Postal service"):
            self.assertFalse(rm.is_person(header), header)
        content = table([["fine tool", "12 Fern Lane", "AB1 2CD"]], ["Text", "Address", "Postcode"])
        out = self.read("a.csv", content)
        self.assertIn("names a person or an address: Address, Postcode", out)
        self.assertNotIn("Fern Lane", self.text(rm.REVIEWS_FILE))
        self.assertIn("never stored", self.refused(*self.read_args("b.csv", content, more=["--keep", "Postcode"])))

    def test_an_unused_column_that_looks_like_text_is_named(self):
        self.read("a.csv", table([["fine tool", "I would like it to work with my old phone"]], ["Review", "Second question"]))
        self.assertEqual(self.file()["looks_like_text"], ["Second question"])
        self.prepare()
        self.assertIn("looks like text and was not used: Second question", self.text(rm.FOUND_MD))


class Values(Folder):
    def test_ratings(self):
        for written, value in (("4", 4), ("4.5", 4.5), ("4,5", 4.5), ("4/5", 4), ("4 / 5", 4), ("4 out of 5", 4), ("4 stars", 4), ("1 star", 1), ("ONE", 1), ("two", 2), ("Three", 3),
                               ("FOUR", 4), ("five", 5), ("0", 0), ("", None), ("STAR_RATING_UNSPECIFIED", None), ("6", None), ("-1", None), ("good", None), ("4/10", None)):
            self.assertEqual(rm.parse_rating(written, 5), value, written)
        self.assertEqual(rm.parse_rating("8/10", 10), 8)

    def test_ratings_are_counted_and_kept_as_written(self):
        self.read("a.csv", table([["1", "", r, "", "a b c"] for r in ("5", "", "STAR_RATING_UNSPECIFIED", "9", "great")]))
        counts = self.data()["files"][0]["counts"]
        self.assertEqual((counts["without_rating"], counts["ratings_not_read"]), (2, 2))
        self.assertEqual([r["rating_as_written"] for r in self.rows()], ["5", "", "STAR_RATING_UNSPECIFIED", "9", "great"])

    def test_the_bands(self):
        self.assertEqual([rm.band_of(r, 5) for r in (1, 2, 2.5, 3, 3.5, 4, 5, None)], ["low", "low", "middle", "middle", "high", "high", "high", "no rating"])
        self.assertEqual([rm.band_of(r, 10) for r in (4, 5, 6, 7)], ["low", "middle", "middle", "high"])

    def test_dates_that_need_no_order(self):
        for written in ("2026-11-03", "2026-11-03T23:59:59Z", "2026-11-03T23:59:59.123+02:00", "2026-11-03 08:00", "2026/11/03", "3 November 2026", "November 3, 2026", "Nov 3, 2026",
                        "3 Nov 2026"):
            self.assertEqual(rm.split_date(written), "2026-11-03", written)
        for written in ("13/11/2026", "11/13/2026", "13.11.2026", "13-11-2026"):
            self.assertEqual(rm.split_date(written), "2026-11-13", written)
        for written in ("", "last week", "2026-13-03", "31 Feb 2026", "3 Foo 2026", "13/14/2026", "03/04/26", "2 months ago"):
            self.assertIsNone(rm.split_date(written), written)

    def test_the_order_of_day_and_month_is_never_guessed(self):
        self.assertEqual(rm.read_dates(["03/04/2026"], None), ([None], None))
        self.assertEqual(rm.read_dates(["03/04/2026"], "dmy"), (["2026-04-03"], "dmy"))
        self.assertEqual(rm.read_dates(["03/04/2026"], "mdy"), (["2026-03-04"], "mdy"))
        self.assertEqual(rm.read_dates(["03/04/2026", "25/04/2026"], None)[0], ["2026-04-03", "2026-04-25"])
        self.assertEqual(rm.read_dates(["03/04/2026", "04/25/2026"], None)[0], ["2026-03-04", "2026-04-25"])
        self.assertEqual(rm.read_dates(["03/04/2026", "25/04/2026", "04/25/2026"], None)[0], [None, "2026-04-25", "2026-04-25"])
        out = self.read("a.csv", table([["1", "03/04/2026", "5", "", "a b c"]]))
        self.assertIn("--date-order", out)
        self.assertEqual((self.rows()[0]["date"], self.rows()[0]["date_as_written"], self.data()["files"][0]["counts"]["dates_not_read"]), (None, "03/04/2026", 1))

    def test_text_is_kept_as_it_is(self):
        self.read("a.json", json.dumps([{"text": "  <b>Good</b> &amp; cafe\u0301\u0000 \r\n  two  spaces\t"}]))
        self.assertEqual(self.rows()[0]["parts"][0]["text"], "<b>Good</b> &amp; caf\u00e9 \n  two  spaces")

    def test_a_long_review_is_cut_and_marked(self):
        self.read("a.csv", table([["1", "", "5", "T", "word " * 5000]]))
        row = self.rows()[0]
        self.assertTrue(row["cut"])
        self.assertLessEqual(len(row["title"]) + len(row["parts"][0]["text"]), rm.MAX_REVIEW_CHARS)
        self.assertEqual(self.data()["files"][0]["counts"]["cut_for_length"], 1)
        self.prepare()
        self.assertIn("cut for length", self.text("reviews/fernbook.txt"))


class TextBlocks(Folder):
    def test_header_lines_persons_and_body(self):
        text = ("Rating: 4/5\nDate: 3 Nov 2026\nBy: Zebulon Q\ntitle: Good tool\nid: 9\nlink: https://shop.test/9\nPlan: Pro\n\n  It works.\n\nPros: easy\nRating: high\n\n"
                "=====\n\nemail: zeb@mail.test\nstars: 2\nSecond review here\n-----\n\n---\n")
        out = self.read("a.txt", text, how="pasted", more=["--keep", "plan"])
        first, second = self.rows()
        self.assertEqual((first["rating"], first["date"], first["title"], first["source_id"], first["link"], first["extra"]),
                         (4, "2026-11-03", "Good tool", "9", "https://shop.test/9", {"plan": "Pro"}))
        self.assertEqual(first["parts"], [{"label": "", "text": "  It works.\n\nPros: easy\nRating: high"}])
        self.assertEqual((second["row"], second["rating"], second["parts"][0]["text"]), (2, 2, "Second review here"))
        self.assertEqual(self.data()["files"][0]["counts"]["person_lines_dropped"], 2)
        self.assertIn("Not checked against a raw copy", out)
        self.assertNotIn("Zebulon", self.text(rm.REVIEWS_FILE))
        self.assertNotIn("zeb@", self.text(rm.REVIEWS_FILE))
        self.prepare()
        self.assertIn("[text]\n  It works.", self.text("reviews/fernbook.txt"))

    def test_the_lines_that_were_used_are_printed(self):
        out = self.read("a.txt", blocks("rating: 4\ndate: 2026-01-02\nPlan: Pro\nfine tool", "stars: 2\ntitle:\nbad tool", "no lines at all"), how="pasted", more=["--keep", "Plan"])
        for line in ("- text: the body of each block", "- rating: the `rating:` or `stars:` line of a block, found in 2 of 3 blocks", "- date: the `date:` line of a block, found in 1 of 3 blocks",
                     "- title: none", "- id: none", "- link: none", "- keep: the `Plan:` line of a block, found in 1 of 3 blocks"):
            self.assertIn(line + "\n", out)
        out = self.read("b.txt", "title: T\nid: 1\nlink: https://shop.test/1\nfine tool", how="pasted")
        for name in ("title", "id", "link"):
            self.assertIn(f"- {name}: the `{name}:` line of a block, found in 1 of 1 block\n", out)

    def test_the_options_of_a_text_file(self):
        self.assertIn("holds a person", self.refused(*self.read_args("a.txt", "by: Zeb\nfine", how="pasted", more=["--keep", "by"])))
        self.assertIn("no block", self.refused(*self.read_args("a.txt", "fine", how="pasted", more=["--keep", "Plan"])))
        self.assertIn("no columns", self.refused(*self.read_args("a.txt", "fine", how="pasted", more=["--title", "Head"])))
        self.assertIn("read already", self.refused(*self.read_args("a.txt", "title: x\nfine", how="pasted", more=["--keep", "title"])))
        self.assertIn("holds no review", self.refused(*self.read_args("a.txt", "\n---\n", how="pasted")))

    def test_one_long_block_and_a_name_line_in_a_body(self):
        self.assertIn("one block: is this really one review? It has 301 words, and this question comes above 300", self.read("a.txt", "word " * 301, how="pasted"))
        self.assertNotIn("one block", self.read("b.txt", "word " * 300, how="pasted"))
        out = self.read("c.txt", blocks("fine tool", "Country: here\nReviewer: Zebulon"), how="pasted")
        self.assertIn("block 2 looks like the name", out)
        self.assertNotIn("Zebulon", out)

    def test_the_raw_copy(self):
        raw = self.write("raw.txt", "Zebulon Q\nGood  tool\nIt works\nevery day.\nHelpful\nYolanda P\nIt is slow\nand dear.\n")
        good = blocks("title: Good tool\nIt works\nevery day.", "It is slow and dear.")
        self.assertNotIn("Not checked", self.read("a.txt", good, how="pasted", more=["--raw", raw]))
        file = self.data()["files"][0]
        self.assertEqual(file["raw"]["name"], "raw.txt")
        self.assertNotIn("Zebulon", self.text(rm.REVIEWS_FILE))
        for bad, says in ((blocks("It works well"), 'block 1: "It works well" is not in the raw copy'), (blocks("title: Fine tool\nIt works"), "block 1, title"),
                          (blocks("fine: x", "every day.\nIt works"), "not behind the lines before it"), (blocks("t is slow"), "is not in the raw copy")):
            self.assertIn(says, self.refused(*self.read_args("b.txt", bad, how="pasted", more=["--raw", raw])))
        self.assertEqual(len(self.data()["files"]), 1)
        many = self.refused(*self.read_args("b.txt", "\n".join(f"wrong {i}" for i in range(14)), how="pasted", more=["--raw", raw]))
        self.assertEqual(many.count("is not in the raw copy"), 10)
        self.assertIn("4 more lines", many)
        self.assertIn("--raw is for a text file", self.refused(*self.read_args("c.csv", "text\nIt works\n", how="pasted", more=["--raw", raw])))
        self.assertIn("There is no file", self.refused(*self.read_args("d.txt", "It works", how="pasted", more=["--raw", self.path("none.txt")])))


class ReadCommand(Folder):
    GOOD = "text\nfine tool for me\n"

    def test_names_roles_and_products(self):
        for name in ("", " -Fern", "a/b", "x" * 41, "Fern!"):
            self.assertIn("no name this tool takes", self.refused(*self.read_args("a.csv", self.GOOD, product=name)))
        self.read("a.csv", self.GOOD, product="Fern & Co. 2")
        self.assertEqual(self.data()["products"][0]["slug"], "fern-co-2")
        self.assertIn("keeps its first role", self.refused(*self.read_args("b.csv", self.GOOD, product="fern & co. 2", role="rival")))
        self.assertIn("one only", self.refused(*self.read_args("b.csv", self.GOOD, product="Other", role="own")))
        for i in range(5):
            self.read("b.csv", self.GOOD, product=f"Rival {i}", role="rival")
        self.assertIn("the most", self.refused(*self.read_args("b.csv", self.GOOD, product="Rival 9", role="rival")))
        self.read("b.csv", self.GOOD, product="FERN & CO. 2")
        self.assertEqual(self.data()["files"][-1]["product"], "Fern & Co. 2")

    def test_a_slug_is_used_once(self):
        self.read("a.csv", self.GOOD, product="A.B", role="rival")
        self.read("a.csv", self.GOOD, product="A-B", role="rival")
        self.assertEqual([p["slug"] for p in self.data()["products"]], ["a-b", "a-b-2"])

    def test_replace(self):
        self.read("a.csv", self.GOOD)
        self.assertIn("--replace", self.refused(*self.read_args("a.csv", self.GOOD)))
        self.read("a.csv", "text\nanother text\n", more=["--replace"])
        self.assertEqual([r["parts"][0]["text"] for r in self.rows()], ["another text"])

    def test_a_page_needs_its_permission(self):
        self.assertIn("--allowed-by", self.refused(*self.read_args("a.csv", self.GOOD, how="page")))
        self.read("a.csv", self.GOOD, how="page", more=["--allowed-by", "own site"])
        self.assertEqual(self.data()["files"][0]["allowed_by"], "own site")

    def test_other_refusals(self):
        self.assertIn("There is no file", self.refused(*self.read_args("none.csv")))
        self.assertIn("--site", self.refused(*self.read_args("a.csv", self.GOOD, site=" ")))
        self.assertIn("is not a date", self.refused(*self.read_args("a.csv", self.GOOD, more=["--today", "2026-02-30"])))
        for scale in ("1", "101", "five", "nan"):
            self.assertIn("--scale", self.refused(*self.read_args("a.csv", self.GOOD, more=["--scale", scale])))
        os.makedirs(self.out)
        with open(os.path.join(self.out, rm.REVIEWS_FILE), "w") as f:
            f.write('{"tool": "another"}')
        self.assertIn("not written by this tool", self.refused(*self.read_args("a.csv", self.GOOD)))

    def test_what_is_printed(self):
        out = self.read("a.csv", table([["1", "2026-01-01", "5", "", "x" * 300]]))
        self.assertIn("- text: text", out)
        self.assertIn("x" * 200 + "...", out)
        out = self.read("t.csv", table([["1", "", "5", "Happy so far", "Driving school, two chairs."]]))
        self.assertIn("The first review as stored:\n  [title] Happy so far\n  [text] Driving school, two chairs.\n", out)
        self.prepare()
        self.assertIn("Run prepare again", self.read("b.csv", self.GOOD))


# ---------------------------------------------------------------------------
# prepare
# ---------------------------------------------------------------------------

class Prepare(Folder):
    def counts(self, *names, product: str = OWN) -> tuple:
        return tuple(self.facts(product)[n] for n in names)

    def two(self, one: list, two: list, site_one: str = "Shop A", site_two: str = "Shop A") -> list:
        """The ids left of two rows in two files."""
        out = os.path.join(self.dir, "two")
        shutil.rmtree(out, ignore_errors=True)
        headers = ("id", "date", "rating", "text", "link")
        self.read("one.csv", table([one], headers), site=site_one, out=out)
        self.read("two.csv", table([two], headers), site=site_two, out=out)
        self.prepare(out=out)
        self.last = out
        return self.facts(out=out)["reviews"]

    def test_refusals(self):
        self.assertIn("no run of this tool", self.refused("prepare", "--out", self.out))
        self.assertIn("no run of this tool", self.refused("check", "--out", self.out))
        self.read("a.csv", table([["1", "", "5", "", ""]]))
        self.assertIn("No review is left to code", self.refused("prepare", "--out", self.out))
        self.assertIn("not prepared yet", self.refused("finalize", "--out", self.out))
        self.read("b.csv", table([["1", "", "5", "", LONG]]))
        for n in ("0", "1001"):
            self.assertIn("outside 1 to 1,000", self.refused("prepare", "--out", self.out, "--max-reviews", n))
        self.assertIn("--since", self.refused("prepare", "--out", self.out, "--since", "soon"))
        self.prepare("--max-reviews", "1000")
        data = self.data()
        data["files"], data["set"] = [], None
        rm.save_json(os.path.join(self.out, rm.REVIEWS_FILE), data)
        self.assertIn("No review was read yet", self.refused("prepare", "--out", self.out))

    def test_stars_only_and_empty(self):
        self.read("a.csv", table([["1", "", "5", "", ""], ["2", "", "", "", "..."], ["3", "", "4", "", LONG], ["1", "", "5", "", ""], ["3", "", "1", "", ""]]))
        self.prepare()
        self.assertEqual(self.counts("rows", "stars_only", "empty", "to_code", "repeated"), (5, 1, 1, 1, 2))
        self.assertEqual(self.facts()["stars_all_rows"], {"5 of 5": 1, "4 of 5": 1})
        self.assertEqual(self.facts()["stars_to_code"], {"4 of 5": 1})

    def test_the_same_source_id_or_link(self):
        short = "works fine"
        kept = self.two(["7", "2026-01-01", "5", short, ""], ["7", "2026-02-01", "2", "broken now", ""])
        self.assertEqual([(r["file"], r["also_in"]) for r in kept], [("two.csv", ["Shop A, one.csv"])])
        kept = self.two(["7", "2026-03-01", "5", short, ""], ["7", "2026-02-01", "2", "broken now", ""])
        self.assertEqual([r["file"] for r in kept], ["one.csv"])
        kept = self.two(["7", "", "5", short, ""], ["7", "2026-02-01", "2", "broken now", ""])
        self.assertEqual([r["file"] for r in kept], ["two.csv"])
        self.assertEqual(len(self.two(["", "", "", short, "https://shop.test/r1"], ["", "", "", "broken now", "https://shop.test/r1"])), 1)
        self.assertEqual(len(self.two(["7", "", "", short, ""], ["8", "", "", "broken now", ""])), 2)
        self.assertEqual(len(self.two(["7", "", "", short, ""], ["7", "", "", "broken now", ""], site_two="Shop B")), 2)

    def test_the_address_of_a_page_folds_nothing(self):
        self.read("a.txt", blocks(*[f"link: https://shop.test/product\n{sentence(i)}" for i in range(3)]), how="pasted")
        self.prepare()
        self.assertEqual(self.counts("to_code", "page_links"), (3, ["https://shop.test/product"]))
        self.assertIn("address of a page", self.text(rm.FOUND_MD))

    def test_the_same_long_text(self):
        kept = self.two(["1", "2026-01-01", "5", LONG, ""], ["2", "2026-02-01", "1", LONG.upper().replace(" ", "  "), ""], site_two="Shop B")
        self.assertEqual([(r["file"], r["also_in"]) for r in kept], [("one.csv", ["Shop B, two.csv"])])
        self.assertEqual(len(self.two(["1", "", "", LONG, ""], ["2", "", "", LONG + " now", ""])), 2)

    def test_the_same_short_text(self):
        self.assertEqual(len(self.two(["1", "2026-01-01", "5", "Great app", ""], ["2", "2026-01-01", "5", "great app", ""])), 1)
        self.assertEqual(len(self.two(["1", "", "", "Great app", ""], ["2", "", "", "great app", ""])), 1)
        self.assertEqual(len(self.two(["1", "2026-01-01", "5", "Great app", ""], ["2", "2026-01-02", "5", "Great app", ""])), 2)
        self.assertEqual(len(self.two(["1", "2026-01-01", "5", "Great app", ""], ["2", "2026-01-01", "4", "Great app", ""])), 2)
        self.assertEqual(len(self.two(["1", "2026-01-01", "5", "Great app", ""], ["2", "", "5", "Great app", ""])), 2)
        self.assertEqual(len(self.two(["1", "3/4/2026", "", "Great app", ""], ["2", "5/6/2026", "", "Great app", ""])), 2)

    def test_ids_and_their_suffix(self):
        kept = self.two(["1", "2026-02-01", "5", "Great app", ""], ["2", "2026-01-01", "5", "Great app", ""])
        base = kept[1]["id"]
        self.assertRegex(base, r"^r-[0-9a-f]{10}$")
        self.assertEqual([(r["file"], r["id"]) for r in kept], [("one.csv", base + "-2"), ("two.csv", base)])
        self.assertEqual(base, "r-" + rm.hashlib.sha256(b"fernbook\ngreat app").hexdigest()[:10])
        self.read("x.csv", table([["99", "2020-05-05", "1", "", "GREAT   app"]]), product="FERNBOOK", site="Elsewhere")
        self.prepare()
        self.assertEqual(self.facts("FERNBOOK")["reviews"][0]["id"], base)

    def test_since_and_the_cap(self):
        rows = [[str(i), f"2026-01-{i:02d}", "5", "", sentence(i)] for i in range(1, 7)] + [["8", "", "5", "", sentence(8)], ["9", "some day", "5", "", sentence(9)]]
        self.read("a.csv", table(rows))
        self.prepare("--since", "2026-01-03", "--max-reviews", "5")
        self.assertEqual(self.counts("before_since", "over_the_cap", "over_from", "over_without_date", "to_code", "from", "to", "without_date"),
                         (2, 1, "", 1, 5, "2026-01-03", "2026-01-06", 1))
        self.assertEqual([r["row"] for r in self.facts()["reviews"]], [7, 6, 5, 4, 8])
        self.assertIn("The last prepare had --since", self.prepare("--max-reviews", "2"))
        self.assertEqual(self.counts("over_from", "over_to", "over_the_cap", "over_without_date"), ("2026-01-01", "2026-01-04", 6, 2))

    def test_possibly_the_same(self):
        close = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
        self.read("a.csv", table([["1", "", "", "", LONG + " and nobody helps"], ["2", "", "", "", LONG + "..."], ["3", "", "", "", close], ["4", "", "", "", close + " twenty"],
                                  ["5", "", "", "", close.replace("three", "red").replace("two", "blue")], ["6", "", "", "", "short one"], ["7", "", "", "", "short one too"]]))
        self.prepare()
        ids = {r["row"]: r["id"] for r in self.facts()["reviews"]}
        self.assertEqual({(p["a"], p["b"]) for p in self.facts()["possibly_same"]}, {(ids[2], ids[3]), (ids[4], ids[5])})
        self.read("b.csv", table([["8", "", "", "", close.replace("one two", "two one")]]))
        self.prepare()
        self.assertIn("100% of their words", json.dumps(self.facts()["possibly_same"]))
        self.assertIn("possibly the same review", self.text(rm.FOUND_MD))

    def test_the_same_text_under_two_products(self):
        self.read("a.csv", table([["1", "", "", "", LONG], ["2", "", "", "", "Great app"]]))
        self.read("a.csv", product=RIVAL, role="rival")
        self.prepare()
        self.assertEqual([(p["a_product"], p["b_product"]) for p in self.data()["set"]["same_text"]], [(OWN, RIVAL)])
        self.assertIn("same text stands under", self.text(rm.FOUND_MD))
        self.assertNotEqual(self.ids(OWN)[0], self.ids(RIVAL)[0])

    def test_an_address_or_a_number_in_a_text(self):
        text = "Cannot say.\nWe switched on 2026-11-03, mail zeb@mail.test or call +1 (555) 010-0199 now"
        self.read("a.csv", table([["1", "", "5", "", text, "zeb@mail.test"], ["2", "", "5", "Call 5550100199", "good", "Pro"], ["3", "", "5", "", "switched on 2026-11-03 and on 04.11.2026", "Pro"]],
                                 ["id", "date", "rating", "title", "text", "plan"]), more=["--keep", "plan"])
        self.prepare()
        ids, found = self.ids(), self.text(rm.FOUND_MD)
        self.assertEqual(self.facts()["contacts"], ids[:2])
        first = found.split("## Read this first")[1].split("\n## ")[0]
        self.assertIn(f"the stored text of 2 reviews holds an email address or a phone number: {ids[0]}, {ids[1]}. A passage that holds one cannot be quoted, and the run folder is not for passing on.", first)
        self.assertIn(f"{ids[0]}: We switched on 2026-11-03, mail [address left out] or call [number left out] now", found)
        self.assertIn("switched on 2026-11-03 and on 04.11.2026", found)
        for secret in ("zeb@", "0199", "555"):
            self.assertNotIn(secret, found)
        self.assertEqual(self.rows()[0]["parts"][0]["text"], text)
        self.assertIn(text, self.text("reviews/fernbook.txt"))

    def test_a_long_line_is_masked_before_it_is_cut(self):
        self.read("a.csv", table([["1", "", "", "", "switched " + "x" * 183 + " zeb@mail.test"]]))
        self.prepare()
        self.assertNotIn("zeb", self.text(rm.FOUND_MD))

    def test_what_looks_like_a_phone_number(self):
        for text in ("on 2026-11-03", "2026-11-03 10:15", "2026/11/03", "03.11.2026", "11-25-2026", "2026-11-03 - 2026-11-05", "since 2026-11-03 12 users", "555 010", "24/7 for 3 years"):
            self.assertEqual(rm.contacts_in(text), [], text)
        for text in ("5550100199", "+44 20 5550 0199", "(555) 010-0199", "555.010.0199", "2026-31-31", "555-12-12-2026", "12-12-2026-555"):
            self.assertEqual(rm.without_contacts("a " + text + " b"), "a [number left out] b", text)
        self.assertEqual(rm.without_contacts("5550100199@mail.test, x"), "[address left out], x")

    def test_names_are_counted_as_whole_words(self):
        self.read("a.csv", table([["1", "", "", "", "TIDEWELL was fine, Tidewell again"], ["2", "", "", "", "Tidewells are birds"], ["3", "", "", "Tidewell", "Pen and  paper"]]))
        self.read("b.csv", table([["1", "", "", "", "fernbook is nicer"]]), product=RIVAL, role="rival")
        self.prepare("--also-named", "pen and paper", "--also-named", "Tidewell")
        self.assertEqual(self.facts()["named"], {RIVAL: 2, "pen and paper": 1})
        self.assertEqual(self.facts(RIVAL)["named"], {OWN: 1, "pen and paper": 0})

    def test_lines_worth_a_look(self):
        self.read("a.csv", table([["1", "", "", "", "All good.\nWe Switched in May."], ["2", "", "", "", "unlikely to help"], ["3", "", "", "", "Better  than before"]]))
        self.prepare()
        self.assertEqual([h["line"] for h in self.facts()["worth_a_look"]], ["We Switched in May.", "Better than before"])

    def test_the_files_the_agent_reads(self):
        self.read("a.csv", table([["1", "2026-11-02", "4", "Neat", "It works, mostly"], ["2", "", "", "", "ok then"]]), site="Google Play")
        self.prepare()
        text = self.text("reviews/fernbook.txt")
        first, second = self.ids()
        self.assertIn(f"=== 1 of 2 | {first} | 2026-11-02 | 4 of 5, high | Google Play, export", text)
        self.assertIn("[title]\nNeat\n[text]\nIt works, mostly\n", text)
        self.assertIn(f"=== 2 of 2 | {second} | no date | no rating | Google Play, export | short ===", text)
        found = self.text(rm.FOUND_MD)
        self.assertIn("Below 20 there is no share", found)
        coding = self.json(rm.CODING_FILE)
        self.assertEqual(coding["run"], {"fingerprint": self.data()["set"]["fingerprint"], "made": "2026-12-30"})
        self.assertEqual(coding["reviews"][0], {"id": first, "product": OWN, "points": [], "nothing": "", "same_as": ""})

    def test_found_names_the_sites_the_kept_columns_and_the_pages(self):
        self.read("a.csv", table([["fine tool", "Pro"], ["bad tool", "Free"], ["good tool", "Pro"]], ["text", "Plan"]), more=["--keep", "Plan"])
        self.read("b.txt", "nice tool", product=RIVAL, role="rival", site="Shop B", how="page", more=["--allowed-by", "terms read today"])
        self.prepare()
        found = self.text(rm.FOUND_MD)
        for words in ("come from different sites", "Pro (2), Free (1)", "terms read today", "not checked against a raw copy"):
            self.assertIn(words, found)

    def test_the_fingerprint(self):
        self.read("a.csv", table([["1", "", "", "", LONG]]))
        self.prepare()
        before = self.data()["set"]["fingerprint"]
        self.prepare()
        self.assertEqual(self.data()["set"]["fingerprint"], before)
        self.read("b.csv", table([["2", "", "", "", sentence(1)]]))
        for command in ("check", "finalize"):
            self.assertIn("Run prepare again", self.refused(command, "--out", self.out))
        self.prepare()
        self.assertNotEqual(self.data()["set"]["fingerprint"], before)
        self.ok("check", "--out", self.out)


# ---------------------------------------------------------------------------
# A coded run to work on
# ---------------------------------------------------------------------------

class Coded(Folder):
    """Two products with a few reviews each, coded in a way that is accepted."""
    OWN_REVIEWS = [
        ["1", "2026-11-05", "4", "Mostly good", "The sync with my work calendar breaks every other week.\nSupport is quick, though."],
        ["2", "2026-11-04", "5", "", "We moved over from a spreadsheet because it was free to start"],
        ["3", "2026-11-03", "2", "", "It\u2019s half the price of Tidewell but \u201cthe export\u201d fails"],
        ["4", "2026-11-02", "", "", "ok I guess"],
    ]
    RIVAL_REVIEWS = [
        ["1", "2026-10-05", "1", "", "I left Tidewell for Fernbook after the price went up"],
        ["2", "2026-10-04", "5", "", "Beautiful reports, and the export just works"],
    ]

    def setUp(self) -> None:
        super().setUp()
        self.read("own.csv", table(self.OWN_REVIEWS))
        self.read("rival.csv", table(self.RIVAL_REVIEWS), product=RIVAL, role="rival")
        self.prepare()
        self.o, self.r = self.ids(OWN), self.ids(RIVAL)
        self.good = self.json(rm.CODING_FILE)
        self.good.update(market="Small studios", others=["Spreadsheets"], themes=[
            {"theme": "Calendar sync", "about": "Syncing with outside calendars"}, {"theme": "Price", "about": "What it costs"}, {"theme": "Export", "about": "Getting data out"},
            {"theme": "Support", "about": "Help from people"}])
        self.points(self.o[0], {"kind": "complaint", "theme": "Calendar sync", "quote": "the sync with my work calendar breaks every other week"},
                    {"kind": "praise", "theme": "Support", "quote": "support is quick", "pick": True})
        self.points(self.o[1], {"kind": "switch", "theme": "Price", "quote": "We moved over from a spreadsheet because it was free to start", "other": "Spreadsheets",
                                "other_as_written": "spreadsheet", "direction": "to-this"})
        self.points(self.o[2], {"kind": "comparison", "theme": "Price", "quote": "it's half the price of Tidewell", "other": "tidewell", "other_as_written": "tidewell", "favours": "this"},
                    {"kind": "complaint", "theme": "Export", "quote": '"the export" fails'})
        self.entry(self.o[3])["nothing"] = "no detail"
        self.points(self.r[0], {"kind": "switch", "theme": "Price", "quote": "I left Tidewell for Fernbook", "other": "Fernbook", "other_as_written": "Fernbook", "direction": "from-this"},
                    {"kind": "complaint", "theme": "Price", "quote": "after the price went up"})
        self.points(self.r[1], {"kind": "praise", "theme": "Export", "quote": "the export just works"})

    def entry(self, review_id: str, coding: dict | None = None) -> dict:
        return next(e for e in (coding or self.good)["reviews"] if e["id"] == review_id)

    def points(self, review_id: str, *points, coding: dict | None = None) -> None:
        self.entry(review_id, coding)["points"] = list(points)

    def save(self, coding: dict) -> None:
        rm.save_json(os.path.join(self.out, rm.CODING_FILE), coding)

    def finalize(self, coding: dict | None = None) -> str:
        self.save(coding or self.good)
        return self.ok("finalize", "--out", self.out)

    def problem(self, change, command: str = "finalize") -> str:
        """What the tool says to the good coding after `change(coding)`."""
        coding = copy.deepcopy(self.good)
        change(coding)
        self.save(coding)
        before = set(os.listdir(self.out))
        said = self.refused(command, "--out", self.out)
        self.assertEqual(set(os.listdir(self.out)), before)
        return said

    def point_problem(self, number: int = 0, review_id: str = "", **fields) -> str:
        def change(coding):
            self.entry(review_id or self.o[0], coding)["points"][number].update(fields)
        return self.problem(change)

    def move(self, **fields) -> dict:
        return {"move": "Mend the sync", "kind": "fix", "why": "Reviewers fault it", "rests_on": ["Fernbook / complaint / Calendar sync"], "first_step": "Ask the team for 3 days", **fields}

    def move_problem(self, **fields) -> str:
        return self.problem(lambda c: c.update(moves=[self.move(**fields)]))


class WhatIsRefused(Coded):
    def test_the_good_coding_passes(self):
        self.finalize()

    def test_a_file_that_is_no_json(self):
        with open(os.path.join(self.out, rm.CODING_FILE), "w") as f:
            f.write("{")
        for command in ("check", "finalize", "prepare"):
            self.assertIn("not valid JSON", self.refused(command, "--out", self.out))
        self.save([])
        self.assertIn("a list named reviews", self.refused("check", "--out", self.out))

    # 1
    def test_the_fingerprint_and_the_run(self):
        self.assertIn("another set", self.problem(lambda c: c["run"].update(fingerprint="x")))
        self.assertIn("`run` was changed", self.problem(lambda c: c["run"].update(made="2020-01-01")))

    def test_fields_that_do_not_exist(self):
        self.assertIn("`extra` is no field of the file", self.problem(lambda c: c.update(extra=1)))
        self.assertIn("`note` is no field of a theme", self.problem(lambda c: c["themes"][0].update(note="x")))
        self.assertIn("`stars` is no field of a review", self.problem(lambda c: c["reviews"][0].update(stars=1)))

    def test_a_missing_field_is_a_problem_of_its_own(self):
        for name in rm.TOP_FIELDS:
            for command in ("check", "finalize"):
                said = self.problem(lambda c: c.pop(name), command)
                self.assertIn(f"the field `{name}` is missing. Put it back", said)
                self.assertIn("1 problem:", said, name)
        self.assertIn("the field `themes` is missing. Put it back with its empty value: []", self.problem(lambda c: c.pop("themes")))
        self.assertIn("the field `notes` is missing. Put it back with its empty value: \"\"", self.problem(lambda c: c.pop("notes")))
        for name in rm.ENTRY_FIELDS:
            for command in ("check", "finalize"):
                said = self.problem(lambda c: self.entry(self.o[1], c).pop(name), command)
                self.assertIn(f"the field `{name}` is missing", said)
                self.assertIn(self.o[1], said)
                if name != "points" or command == "check":      # without its points the review is not coded either
                    self.assertIn("1 problem:", said, name)

    def test_all_missing_fields_are_listed_at_once(self):
        def change(coding):
            for name in ("market", "moves", "ask"):
                coding.pop(name)
            self.entry(self.o[3], coding).pop("same_as")
        self.assertIn("4 problems", self.problem(change))

    def test_ids_and_products(self):
        self.assertIn("no review of this set", self.problem(lambda c: c["reviews"][0].update(id="r-0000000000")))
        self.assertIn("it is missing in `reviews`", self.problem(lambda c: c["reviews"].pop(0)))
        self.assertIn("stands twice in `reviews`", self.problem(lambda c: c["reviews"].append(c["reviews"][0])))
        self.assertIn("`product` is \"Other\"", self.problem(lambda c: c["reviews"][0].update(product="Other")))

    # 2
    def test_a_review_that_is_not_coded(self):
        def change(coding):
            self.entry(self.o[3], coding)["nothing"] = ""
        said = self.problem(change)
        self.assertIn(f"{OWN}, {self.o[3]}: it is not coded yet", said)
        self.assertIn("3 of 4 reviews coded", self.ok("check", "--out", self.out))

    def test_points_nothing_and_same_as_exclude_each_other(self):
        self.assertIn("points and `nothing`", self.problem(lambda c: self.entry(self.o[0], c).update(nothing="other")))
        self.assertIn("`same_as` and something else", self.problem(lambda c: self.entry(self.o[0], c).update(same_as=self.o[1])))
        self.assertIn("`same_as` and something else", self.problem(lambda c: self.entry(self.o[3], c).update(same_as=self.o[1])))
        self.assertIn('`nothing` is "bored"', self.problem(lambda c: self.entry(self.o[3], c).update(nothing="bored")))

    # 3
    def test_same_as(self):
        def same(other):
            return self.problem(lambda c: self.entry(self.o[3], c).update(nothing="", same_as=other))
        self.assertIn("no review of this set", same("r-1"))
        self.assertIn("the review itself", same(self.o[3]))
        self.assertIn(f"a review of {RIVAL}", same(self.r[0]))

        def chain(coding):
            self.entry(self.o[3], coding).update(nothing="", same_as=self.o[2])
            self.entry(self.o[2], coding).update(points=[], same_as=self.o[1])
        self.assertIn("has `same_as` itself", self.problem(chain))

    # 4
    def test_themes(self):
        def theme(**fields):
            return self.problem(lambda c: c["themes"].append({"theme": "New", "about": "x", **fields}))
        self.assertIn("31 themes", self.problem(lambda c: c["themes"].extend({"theme": f"T {i}", "about": "x"} for i in range(27))))
        self.assertIn("stands twice in `themes`", theme(theme="PRICE"))
        self.assertIn("`theme` is empty", theme(theme=""))
        self.assertIn("41 characters", theme(theme="x" * 41))
        self.assertIn('holds " / "', theme(theme="a / b"))
        self.assertIn("`about` is empty", theme(about=""))
        self.assertIn("201 characters", theme(about="x" * 201))

    def test_others(self):
        self.assertIn("it is empty", self.problem(lambda c: c["others"].append("")))
        self.assertIn("stands there twice", self.problem(lambda c: c["others"].append("spreadsheets")))
        self.assertIn("is a product of this run", self.problem(lambda c: c["others"].append("tidewell")))

    # 5
    def test_kind_theme_and_fields_of_a_point(self):
        self.assertIn('`kind` is "rant"', self.point_problem(kind="rant"))
        self.assertIn('the theme "Speed" is not in `themes`', self.point_problem(theme="Speed"))
        self.assertIn("`favours` is no field of a complaint", self.point_problem(favours="this"))
        self.assertIn("`favours` is no field of a switch", self.point_problem(review_id=self.o[1], favours="this"))
        self.assertIn("`pick` must be true or false", self.point_problem(pick="yes"))

    # 6
    def test_a_quote_that_the_review_does_not_hold(self):
        said = self.point_problem(quote="the sync with my work calendar fails every other week")
        self.assertIn(f"{OWN}, {self.o[0]}, point 1 (complaint)", said)
        self.assertIn('the quote has "fails" and the review has "breaks"', said)
        self.assertIn("parts at word 7", said)
        self.assertIn('its first word, "a", is not', self.point_problem(quote="a sync with my work calendar"))
        self.assertIn("No passage of the review begins like it", self.point_problem(quote="something else here"))
        self.assertIn("does not hold", self.point_problem(quote="he sync with my work"))        # half a word
        self.assertIn("`quote` is empty", self.point_problem(quote=""))

    def test_a_quote_may_not_run_from_the_title_into_the_text(self):
        self.assertIn("A quote may not run from one part into the next", self.point_problem(quote="Mostly good the sync with my work"))

    # 7
    def test_the_length_of_a_quote(self):
        self.assertIn("has 2 words, and 3 is the least", self.point_problem(quote="work calendar"))
        self.good["reviews"][0]["points"].append({"kind": "praise", "theme": "Price", "quote": "mostly good"})      # the whole title
        self.finalize()

    def test_the_same_quote_twice(self):
        def change(coding, **fields):
            points = self.entry(self.o[0], coding)["points"]
            points.append({**points[0], "quote": points[0]["quote"].upper(), **fields})
        self.assertIn("stands twice in this review", self.problem(change))
        change(self.good, theme="Support")
        self.finalize()

    def test_one_passage_is_one_point(self):
        def change(coding, **fields):
            points = self.entry(self.o[2], coding)["points"]
            points.append({"kind": "praise", "theme": "Price", "quote": "IT\u2019S half the  price of Tidewell", **fields})
        self.assertIn("point 3 (praise): the quote", self.problem(change))
        self.assertIn("with the same theme. One passage is one point", self.problem(change))
        self.assertIn("with the same theme", self.problem(change, "check"))
        change(self.good, theme="Support")                                  # the same words on another theme
        change(self.good, quote="half the price of Tidewell")               # a quote inside another quote is not checked
        self.finalize()

    def test_the_same_words_in_two_parts(self):
        out = self.path("parts")
        self.read("p.csv", table([["too slow", "Slow", "too slow"]], ["Pros", "Title", "Cons"]), out=out)
        self.prepare(out=out)
        coding = self.json(rm.CODING_FILE, out)
        coding["themes"] = [{"theme": "Speed", "about": "x"}]
        coding["reviews"][0]["points"] = [{"kind": k, "theme": "Speed", "quote": "too slow"} for k in ("complaint", "wish")]
        rm.save_json(os.path.join(out, rm.CODING_FILE), coding)
        self.assertIn("stands twice", self.refused("finalize", "--out", out))       # a quote is found in the first part that it fills

    def test_an_empty_theme(self):
        for kind in ("praise", "complaint", "wish"):
            self.assertIn("`theme` is empty. Only a switch or a comparison may leave it empty", self.point_problem(kind=kind, theme=""))
        self.assertIn("the field `theme` is missing", self.problem(lambda c: self.entry(self.o[1], c)["points"][0].pop("theme")))
        self.assertIn("Leave `theme` empty", self.point_problem(review_id=self.o[1], theme="Not said"))
        for name in ("not said", "Not Named"):
            self.assertIn("the tool writes", self.problem(lambda c: c["themes"].append({"theme": name, "about": "x"})))

    # 8
    def test_a_comparison(self):
        self.assertIn("`other` is empty", self.point_problem(review_id=self.o[2], other=""))
        self.assertIn("`other_as_written` is empty", self.point_problem(review_id=self.o[2], other_as_written=""))
        self.assertIn('`favours` is "us"', self.point_problem(review_id=self.o[2], favours="us"))
        self.assertIn("neither a product of this run", self.point_problem(review_id=self.o[2], other="Marlpit"))
        self.assertIn("the product this review is about", self.point_problem(review_id=self.o[2], other="Fernbook"))
        self.assertIn('does not hold "Tidewel"', self.point_problem(review_id=self.o[2], other_as_written="Tidewel"))

    def test_a_switch(self):
        self.assertIn('`direction` is ""', self.point_problem(review_id=self.o[1], direction=""))
        self.assertIn("only one of `other` and `other_as_written`", self.point_problem(review_id=self.o[1], other=""))
        self.assertIn("only one of `other` and `other_as_written`", self.point_problem(review_id=self.o[1], other_as_written=""))
        self.entry(self.o[1])["points"][0].update(other="", other_as_written="")
        self.finalize()
        self.assertIn(("not named", OWN), [(s["from"], s["to"]) for s in self.sheet(rm.SWITCHES_CSV)])

    # 9
    def test_moves(self):
        self.assertIn("11 moves", self.problem(lambda c: c.update(moves=[self.move()] * 11)))
        for name in ("move", "why", "first_step"):
            self.assertIn(f"`{name}` is empty", self.move_problem(**{name: ""}))
        self.assertIn('`kind` is "test"', self.move_problem(kind="test"))
        self.assertIn("no `rests_on`", self.move_problem(rests_on=[]))
        self.assertIn("`watch` is no field of a move", self.move_problem(watch="x"))
        for reference in ("D9", "D1", "Marlpit", "Fernbook / praise / Calendar sync", "Fernbook / rant / Price", "Fernbook / Price"):
            self.assertIn(f'"{reference}", which does not exist', self.move_problem(rests_on=[reference]), reference)

    def test_figures_in_a_move(self):
        self.assertIn("holds the figure 7", self.move_problem(why="7 reviews fault it"))
        self.assertIn("holds the figure 25", self.move_problem(move="Mend the sync for 25% more sign-ups"))
        for more in ({"why": "1 of 4 reviews faults it"}, {"why": "It is the 2nd worst, see D7"},
                     {"why": "2 reviews tell of a switch, 1 from Tidewell", "rests_on": ["W1"]}, {"rests_on": ["Fernbook"], "why": "4 reviews were coded, with a mean of 3.7"}):
            coding = copy.deepcopy(self.good)
            coding["moves"] = [self.move(**more)]
            self.finalize(coding)

    def test_a_digit_in_a_name_is_no_figure(self):
        self.good["themes"].append({"theme": "24/7 help", "about": "Help at night"})
        self.good["moves"] = [self.move(why="Reviewers want 24/7 help")]
        self.finalize()

    def test_a_passage_in_quotation_marks(self):
        self.assertIn("no stored review of the run holds it", self.move_problem(why='They say "it breaks all the time"'))
        self.good["moves"] = [self.move(why="They say \u201cbreaks every other week\u201d and \"so so\"")]
        self.finalize()

    def test_all_problems_are_listed_at_once(self):
        def change(coding):
            coding["themes"][0]["about"] = ""
            self.entry(self.o[0], coding)["points"][0]["quote"] = "not in there at all"
            self.entry(self.o[3], coding)["nothing"] = ""
            self.entry(self.r[1], coding)["points"][0]["kind"] = "rant"
            coding["moves"] = [self.move(kind="", rests_on=["D1"], why="99 reviews")]
        said = self.problem(change)
        self.assertIn("5 problems", said)
        self.assertIn("checked once every review is coded and right", said)
        self.assertNotIn("99", said)

    def test_check_goes_product_by_product(self):
        self.entry(self.o[0])["points"][0]["quote"] = "not in there at all"
        self.save(self.good)
        self.assertIn("1 problem", self.refused("check", "--out", self.out))
        self.assertIn("1 problem", self.refused("check", "--out", self.out, "--product", "fernbook"))
        self.assertIn("Tidewell: 2 of 2 reviews coded", self.ok("check", "--out", self.out, "--product", RIVAL))
        self.assertIn("no product of this run", self.refused("check", "--out", self.out, "--product", "Marlpit"))


class LongQuotes(Folder):
    def test_forty_words_and_no_address_or_number(self):
        long = " ".join(f"word{'abcdefghij'[i % 10]}{'klmnopqrst'[i // 10]}" for i in range(45))
        self.read("a.csv", table([["1", "", "", "", long + " mail me at zeb@mail.test or call +1 (555) 010-0199 at any time since 2026-11-03"]]))
        self.prepare()
        coding = self.json(rm.CODING_FILE)
        coding["themes"] = [{"theme": "T", "about": "x"}]
        words = long.split()

        def with_quote(quote):
            coding["reviews"][0]["points"] = [{"kind": "wish", "theme": "T", "quote": quote}]
            rm.save_json(os.path.join(self.out, rm.CODING_FILE), coding)
            return self.main("finalize", "--out", self.out)
        self.assertEqual(with_quote(" ".join(words[:40]))[0], 0)
        self.assertIn("41 words, and 40 is the most", with_quote(" ".join(words[:41]))[2])
        self.assertIn("an email address", with_quote("mail me at zeb@mail.test")[2])
        self.assertIn("like a phone number", with_quote("or call +1 (555) 010-0199")[2])
        self.assertIn("an email address, or a piece of it", with_quote("mail me at zeb@mail")[2])
        self.assertIn("like a phone number, or a piece of it", with_quote("010-0199 at any time")[2])
        self.assertEqual(with_quote("at any time since 2026-11-03")[0], 0)


class Quotes(Coded):
    def test_the_stored_characters_go_into_every_file(self):
        self.finalize()
        rows = {(p["review"], p["theme"]): p for p in self.sheet(rm.POINTS_CSV)}
        self.assertEqual(rows[(self.o[0], "Calendar sync")]["quote"], "The sync with my work calendar breaks every other week")
        self.assertEqual(rows[(self.o[2], "Price")]["quote"], "It\u2019s half the price of Tidewell")
        self.assertEqual(rows[(self.o[2], "Price")]["other"], "Tidewell")
        self.assertEqual(rows[(self.o[2], "Price")]["other_as_written"], "Tidewell")
        self.assertEqual(rows[(self.o[2], "Export")]["quote"], "\u201cthe export\u201d fails")
        report = self.text(rm.RESULT_MD)
        self.assertIn("\u201cthe export\u201d fails", report)
        self.assertNotIn('"the export" fails', report)
        self.assertIn("The sync with my work calendar", report)
        self.assertIn("It\u2019s half the price", self.text(rm.RESULT_FILE))
        self.assertEqual(rows[(self.o[0], "Support")]["pick"], "yes")
        self.assertEqual(rows[(self.o[0], "Support")]["where"], "text")

    def test_white_space_case_and_nfc(self):
        found = rm.Passages({"title": "", "parts": [{"label": "Pros", "text": "The caf\u00e9\n is  OPEN, late"}, {"label": "Cons", "text": "at night only"}]})
        self.assertEqual(found.find("the cafe\u0301 is open")["stored"], "The caf\u00e9\n is  OPEN")
        self.assertEqual(found.find("AT NIGHT")["where"], "Cons")
        self.assertIsNone(found.find("open, late at night"))
        self.assertTrue(found.find("at night only")["whole"])

    def test_a_whole_part_is_preferred_and_a_script_without_spaces_works(self):
        found = rm.Passages({"title": "Too slow now", "parts": [{"label": "", "text": "Slow"}, {"label": "", "text": "\u3068\u3066\u3082\u4fbf\u5229\u3067\u3059"}]})
        self.assertEqual((found.find("slow")["where"], found.find("slow")["whole"]), ("text", True))
        self.assertEqual(found.find("\u4fbf\u5229\u3067\u3059")["stored"], "\u4fbf\u5229\u3067\u3059")
        self.assertEqual(rm.word_count("\u3068\u3066\u3082\u4fbf\u5229\u3067\u3059"), 4)


# ---------------------------------------------------------------------------
# finalize: the arithmetic
# ---------------------------------------------------------------------------

class Arithmetic(unittest.TestCase):
    def test_the_three_tables_of_the_handbook(self):
        for cells, probability in (((2, 5, 3, 2), 0.26515), ((1, 6, 4, 1), 0.04419), ((0, 7, 5, 0), 0.00126)):
            self.assertAlmostEqual(rm.table_probability(*cells), probability, places=5)

    def test_the_two_sided_sum(self):
        def by_hand(a, n1, b, n2):
            k = a + b
            tables = [rm.table_probability(i, n1 - i, k - i, n2 - k + i) for i in range(max(0, k - n2), min(k, n1) + 1)]
            seen = rm.table_probability(a, n1 - a, b, n2 - b)
            return sum(p for p in tables if p <= seen * (1 + 1e-9))
        for case in ((2, 7, 3, 5), (1, 7, 4, 5), (0, 7, 5, 5), (3, 20, 3, 20), (12, 40, 2, 38), (0, 20, 5, 20)):
            self.assertAlmostEqual(rm.fisher(*case), by_hand(*case), places=12)
        self.assertAlmostEqual(rm.fisher(3, 20, 3, 20), 1.0)
        self.assertAlmostEqual(rm.fisher(0, 7, 5, 5), 1 / 792)          # the table of 0.00126, and none on the other side is as rare

    def test_the_marks(self):
        self.assertEqual(rm.mark_of(10, 19, 0, 40), "too few")
        self.assertEqual(rm.mark_of(10, 40, 0, 19), "too few")
        self.assertEqual(rm.mark_of(4, 20, 0, 20), "too few")
        self.assertEqual(rm.mark_of(5, 20, 1, 20), "not clear")
        self.assertEqual(rm.mark_of(5, 20, 0, 20), "clear")
        self.assertEqual(rm.mark_of(6, 20, 0, 20), "clear")

    def test_a_share(self):
        self.assertIsNone(rm.share_of(10, 19))
        self.assertEqual([rm.share_of(1, 20), rm.share_of(1, 40), rm.share_of(1, 200)], [5, 3, 1])


class SmallCounts(Coded):
    def test_a_review_counts_once(self):
        self.entry(self.o[0])["points"].append({"kind": "complaint", "theme": "Calendar sync", "quote": "breaks every other week"})
        said = self.finalize()
        self.assertIn("6 coded reviews, 9 points", said)
        row = next(t for t in self.sheet(rm.THEMES_CSV) if t["theme"] == "Calendar sync")
        self.assertEqual((row["reviews"], row["of"], row["share"], row["high"], row["low"]), ("1", "4", "", "1", "0"))

    def test_same_as_is_not_counted(self):
        self.entry(self.o[3]).update(nothing="", same_as=self.o[2])
        self.finalize()
        own = self.json(rm.RESULT_FILE)["products"][0]
        self.assertEqual((own["to_code"], own["repeated"], own["coded"], own["with_points"]), (4, 1, 3, 3))
        self.assertEqual(own["stars_coded"], {"5 of 5": 1, "4 of 5": 1, "2 of 5": 1})
        self.assertEqual(own["mean_of_the_stars_in_this_set"], 3.7)

    def test_no_share_and_no_p_value_below_twenty(self):
        self.finalize()
        self.assertNotIn("%", self.text(rm.RESULT_MD).split("## The sets")[1].split("## Findings")[0])
        self.assertTrue(all(c["mark"] == "too few" and not c["larger"] for c in self.sheet(rm.COMPARE_CSV)))
        self.assertEqual(len(self.sheet(rm.COMPARE_CSV)), 2 * 4)
        self.assertEqual({f["code"] for f in self.sheet(rm.FINDINGS_CSV)}, {"W1"})

    def test_the_switches_are_read_from_both_sides(self):
        self.finalize()
        self.assertEqual({(s["product"], s["from"], s["to"], s["theme"]) for s in self.sheet(rm.SWITCHES_CSV)},
                         {(OWN, "Spreadsheets", OWN, "Price"), (RIVAL, RIVAL, OWN, "Price")})
        finding = self.sheet(rm.FINDINGS_CSV)[0]
        self.assertIn("2 reviews tell of a switch to Fernbook. From: Spreadsheets 1, Tidewell 1. Themes: Price 2.", finding["finding"])

    def test_a_switch_and_a_comparison_without_a_reason(self):
        self.entry(self.o[1])["points"][0]["theme"] = ""
        self.entry(self.o[2])["points"][0]["theme"] = " "
        self.good["moves"] = [self.move(why="1 of 4 tells of a switch", rests_on=["W1", "Fernbook / switch / not said"])]
        self.finalize()
        self.assertIn("Themes: not said 1, Price 1.", self.sheet(rm.FINDINGS_CSV)[0]["finding"])
        self.assertEqual({s["theme"] for s in self.sheet(rm.SWITCHES_CSV)}, {"not said", "Price"})
        rows = {(t["kind"], t["theme"]): t for t in self.sheet(rm.THEMES_CSV)}
        self.assertEqual([rows[(kind, "not said")]["reviews"] for kind in ("switch", "comparison")], ["1", "1"])
        self.assertEqual(rows[("switch", "not said")]["about"], "The review gives no reason")
        self.assertIn("not said", [p["theme"] for p in self.sheet(rm.POINTS_CSV)])
        self.assertIn("not said", self.sheet(rm.REVIEWS_CSV)[1]["themes"])
        self.assertIn("- Spreadsheets to Fernbook, not said:", self.text(rm.RESULT_MD))
        self.assertNotIn("one review alone: not said", self.text(rm.RESULT_MD))
        self.assertEqual(self.json(rm.RESULT_FILE)["counts"]["themes"], 4)

    def test_switches_away(self):
        self.entry(self.o[1])["points"][0]["direction"] = "from-this"
        self.entry(self.r[0])["points"][0]["direction"] = "to-this"
        self.finalize()
        findings = {f["code"]: f["finding"] for f in self.sheet(rm.FINDINGS_CSV)}
        self.assertEqual(set(findings), {"W2"})
        self.assertIn("To: Spreadsheets 1, Tidewell 1", findings["W2"])

    def test_the_others(self):
        self.finalize()
        rows = {(o["product"], o["other"]): o for o in self.sheet(rm.OTHERS_CSV)}
        self.assertEqual({k: rows[(OWN, RIVAL)][k] for k in ("reviews_with_the_name", "favour_this", "favour_other", "switched_to_this")},
                         {"reviews_with_the_name": "1", "favour_this": "1", "favour_other": "0", "switched_to_this": "0"})
        self.assertEqual((rows[(OWN, "Spreadsheets")]["reviews_with_the_name"], rows[(OWN, "Spreadsheets")]["switched_to_this"]), ("", "1"))
        self.assertEqual(rows[(RIVAL, OWN)]["switched_from_this"], "1")

    def test_the_moves_and_the_report(self):
        self.good["moves"] = [self.move()]
        self.good.update(ask=["Who pays?"], notes="All read twice")
        self.finalize()
        self.assertEqual(self.sheet(rm.MOVES_CSV)[0]["rests_on"], "Fernbook / complaint / Calendar sync")
        report = self.text(rm.RESULT_MD)
        for words in ("Mend the sync", "Who pays?", "All read twice", "Small studios", "### Tidewell beside Fernbook", "not a sample of all customers"):
            self.assertIn(words, report)
        self.assertNotIn("No moves are written yet", report)

    def test_a_link_or_a_picture_in_a_review_stays_text(self):
        self.assertEqual(rm.md("a | <img src=x> ![p](https://shop.test/p.png)\nb"), "a \\| &lt;img src=x> !\\[p](https://shop.test/p.png) b")


class Large(Folder):
    """Forty reviews of each product, coded by a rule, so that shares and marks appear."""
    THEMES = ("Sync", "Price", "Help")

    def build(self, own: dict, rival: dict | None, n_own: int = 40, n_rival: int = 40, rating: str = "5", role: str = "own", moves=()) -> dict:
        """own and rival: {(kind, theme): how many reviews carry it}."""
        for name, wanted, n, its_role in ((OWN, own, n_own, role), (RIVAL, rival, n_rival, "rival")):
            if wanted is not None:
                rows = [[str(i), "2026-11-02", rating, "", f"{sentence(i)} {name[0]}"] for i in range(n)]
                self.read(name + ".csv", table(rows), product=name, role=its_role)
        self.prepare()
        coding = self.json(rm.CODING_FILE)
        coding["themes"] = [{"theme": t, "about": "x"} for t in self.THEMES]
        coding["moves"] = list(moves)
        places = {OWN: 0, RIVAL: 0}
        for entry in coding["reviews"]:
            place = places[entry["product"]]
            places[entry["product"]] += 1
            wanted = own if entry["product"] == OWN else rival
            text = next(rm.review_text(r["row"]) for r in rm.reviews_of(self.data()) if r["id"] == entry["id"])
            entry["points"] = [{"kind": k, "theme": t, "quote": " ".join(text.split()[rm.KINDS.index(k):][:4])} for (k, t), n in wanted.items() if place < n]
            entry["nothing"] = "" if entry["points"] else "no detail"
        rm.save_json(os.path.join(self.out, rm.CODING_FILE), coding)
        self.said = self.ok("finalize", "--out", self.out)
        return self.json(rm.RESULT_FILE)

    def test_differences_shares_and_the_number_tested(self):
        m = self.build({("praise", "Price"): 12, ("complaint", "Sync"): 14, ("praise", "Help"): 3, ("wish", "Help"): 1}, {("praise", "Price"): 2, ("complaint", "Sync"): 2, ("praise", "Help"): 3},
                       moves=[{"move": "Say the price", "kind": "say", "why": "30% praise it, 12 of 40", "rests_on": ["D1"], "first_step": "Ask"}])
        self.assertEqual({f["code"]: f["finding"] for f in m["findings"]}, {
            "D1": "Fernbook is praised for Price in 12 of 40 (30%) coded reviews, and Tidewell in 2 of 40 (5%).",
            "D3": "Fernbook is faulted for Sync in 14 of 40 (35%) coded reviews, and Tidewell in 2 of 40 (5%).",
            "H1": "14 reviews of Fernbook with a high rating fault Sync. 40 coded reviews have a high rating."})
        self.assertEqual(m["tested"], {"pairs": 3, "clear": 2, "could_pass_by_chance": 0.2})
        row = next(c for c in self.sheet(rm.COMPARE_CSV) if c["theme"] == "Price" and c["kind"] == "praise")
        self.assertEqual((row["own_share"], row["rival_share"], row["mark"], row["larger"]), ("30", "5", "clear", "own"))
        row = next(c for c in self.sheet(rm.COMPARE_CSV) if c["theme"] == "Help" and c["kind"] == "praise")
        self.assertEqual((row["mark"], row["larger"]), ("not clear", "same"))
        report = self.text(rm.RESULT_MD)
        self.assertIn("3 pairs of counts tested, 2 clear. By arithmetic, 3 times 0.05, about 0.2 would pass the line on average if no two products differed and the assumptions "
                      "of the test held. That is no ceiling.", report)
        self.assertNotIn("chance", report)
        self.assertIn(rm.ASSUMES, report)

    def test_no_p_value_is_written_anywhere(self):
        self.build({("praise", "Price"): 12}, {("praise", "Price"): 2})
        p = rm.fisher(12, 40, 2, 40)
        self.assertLess(p, 0.05)
        for name in os.listdir(self.out):
            if os.path.isfile(os.path.join(self.out, name)):
                text = self.text(name)
                for form in (repr(p), f"{p:.3f}", f"{p:.4f}", "p_value", "p value", "p ="):
                    self.assertNotIn(form, text.replace("no p value", ""), name)
        self.assertNotIn(f"{p:.3f}", self.said)

    def test_the_bands_are_explained_once(self):
        self.build({("complaint", "Sync"): 3}, None)
        report = self.text(rm.RESULT_MD)
        line = "On the scale of 5, a rating up to 2 is low, above that and up to 3 is middle, and above 3 is high. These bands are this tool's own choice."
        self.assertEqual(report.count(line), 1)
        self.assertLess(report.index(line), report.index("| Low |"))
        self.assertEqual(rm.band_words([{"scale": 10}, {"scale": 7}, {"scale": 10}]),
                         "On the scale of 7, a rating up to 2.8 is low, above that and up to 4.2 is middle, and above 4.2 is high. On the scale of 10, a rating up to 4 is low, above that "
                         "and up to 6 is middle, and above 6 is high. These bands are this tool's own choice.")

    def test_a_rival_that_does_better_and_worse(self):
        m = self.build({("praise", "Price"): 2, ("complaint", "Sync"): 0}, {("praise", "Price"): 12, ("complaint", "Sync"): 12})
        self.assertEqual([f["code"] for f in m["findings"]], ["D2", "D4"])
        self.assertIn("Tidewell is praised for Price in 12 of 40", m["findings"][0]["finding"])

    def test_h1_needs_three_high_ratings(self):
        self.assertEqual(self.build({("complaint", "Sync"): 3}, None)["findings"][0]["code"], "H1")

    def test_h1_stays_silent(self):
        self.assertEqual(self.build({("complaint", "Sync"): 2}, None)["findings"], [])

    def test_h1_minds_the_band(self):
        self.assertEqual(self.build({("complaint", "Sync"): 9}, None, rating="3")["findings"], [])

    def test_similar_products_give_no_difference(self):
        self.assertEqual(self.build({("praise", "Price"): 8}, {("praise", "Price"): 9})["findings"], [])

    def test_without_an_own_product_there_are_no_findings(self):
        m = self.build({("praise", "Price"): 12, ("complaint", "Sync"): 9}, {("praise", "Price"): 2}, role="rival")
        self.assertEqual((m["findings"], m["compare"]), ([], []))
        self.assertEqual(len(m["themes"]), 3)
        self.assertIn("no product of your own", self.text(rm.RESULT_MD))

    def test_nineteen_reviews_give_no_share(self):
        m = self.build({("praise", "Price"): 12}, {("praise", "Price"): 2}, n_own=20, n_rival=19)
        self.assertEqual([t["share"] for t in m["themes"]], [60, None])
        self.assertEqual({c["mark"] for c in m["compare"]}, {"too few"})
        self.assertIn("Tidewell: 19 coded reviews. Below 20", self.said)
        self.assertNotIn("Fernbook: 20 coded reviews", self.said)


class Cautions(Folder):
    def cautions(self, change=None) -> str:
        coding = self.json(rm.CODING_FILE)
        for entry in coding["reviews"]:
            entry["nothing"] = "no detail"
        if change:
            change(coding)
        rm.save_json(os.path.join(self.out, rm.CODING_FILE), coding)
        self.ok("finalize", "--out", self.out)
        return "\n".join(self.json(rm.RESULT_FILE)["cautions"])

    def test_all_of_them(self):
        close = "one two three four five six seven eight nine ten"
        self.read("a.csv", table([["1", "2026-01-05", "5", "", LONG], ["2", "2026-01-04", "9", "", close], ["3", "03/04/2026", "5", "", close + " eleven"], ["4", "2026-01-01", "5", "", sentence(4)],
                                  ["5", "2025-01-01", "5", "", sentence(5)], ["6", "2026-01-02", "5", "", ""], ["7", "", "5", "", sentence(7)]]))
        self.read("b.txt", blocks(f"date: 2026-05-05\n{LONG}"), product=RIVAL, role="rival", site="Shop B", how="page", more=["--allowed-by", "terms of 2026-12-30"])
        self.prepare("--since", "2026-01-01", "--max-reviews", "4")

        def change(coding):
            coding["themes"] = [{"theme": f"T{i}", "about": "x"} for i in range(21)]
            coding["reviews"][0].update(nothing="", points=[{"kind": "complaint", "theme": "T1", "quote": "the calendar sync with my work"}])
        said = self.cautions(change)
        for words in ("Fernbook: 4 coded reviews. Below 20", "come from different sites", "not checked against a raw copy", "terms of 2026-12-30", "from before 2026-01-01 left out",
                      "left out by the cap of 4: 1, 1 without a date", "1 row holds stars and no words", "1 rating and 1 date could not be read", "do not overlap", "3 of 4 coded reviews carry no point",
                      "rests on one review alone: T1", "There are 21 themes", "same text stands under", "possibly the same review", "No moves are written yet", "rest on English words"):
            self.assertIn(words, said)

    def test_the_periods(self):
        self.read("a.csv", table([["1", "2026-01-05", "5", "", LONG], ["2", "2026-02-05", "5", "", sentence(3)]]))
        self.read("b.csv", table([["1", "2026-01-05", "5", "", sentence(1)]]), product=RIVAL, role="rival")
        self.read("c.csv", table([["1", "", "5", "", sentence(2)]]), product="Oakslot", role="rival")
        self.prepare()
        line = ("The sets cover different periods: Fernbook: 2026-01-05 to 2026-02-05; Tidewell: 2026-01-05 to 2026-01-05; Oakslot: no date that could be read. "
                "A difference between two products can come from the time as well as from the product.")
        self.assertIn(line, self.cautions())
        self.assertIn(line, self.json(rm.RESULT_FILE)["what_it_shows"])
        self.assertEqual(self.text(rm.RESULT_MD).count(line), 2)

    def test_where_the_files_came_from(self):
        self.read("a.csv", table([["1", "2026-01-05", "5", "", LONG]]))
        self.prepare()
        self.cautions()
        brought = "The files were brought by the user. This tool asked no site for anything"
        self.assertIn(brought, self.text(rm.RESULT_MD))
        self.read("b.txt", sentence(1), product=RIVAL, role="rival", site="Shop B", how="page", more=["--allowed-by", "own site"])
        self.prepare()
        self.cautions()
        report = self.text(rm.RESULT_MD)
        self.assertNotIn(brought, report)
        self.assertIn("Saved by a tool from a site: b.txt of Tidewell from Shop B. The words given with --allowed-by", report)
        self.assertIn("The other files were brought by the user.", report)
        self.assertIn("allowed by: own site", report.split("## How the run was made")[1])

    def test_a_quiet_run(self):
        self.read("a.csv", table([["1", "2026-01-05", "5", "", LONG]]))
        self.read("b.csv", table([["1", "2026-01-05", "5", "", sentence(1)]]), product=RIVAL, role="rival")
        self.prepare()
        said = self.cautions()
        for words in ("different sites", "raw copy", "left out", "stars and no words", "could not be read", "overlap", "one review alone", "themes.", "same text", "possibly", "tested, ", "periods"):
            self.assertNotIn(words, said)

    def test_a_pair_that_was_settled_is_not_named(self):
        self.read("a.csv", table([["1", "", "", "", LONG], ["2", "", "", "", LONG + " again"]]))
        self.prepare()
        self.assertIn("both are counted", self.cautions())

        def settle(coding):
            coding["reviews"][1].update(nothing="", same_as=coding["reviews"][0]["id"])
        self.assertNotIn("both are counted", self.cautions(settle))


# ---------------------------------------------------------------------------
# Later runs, files and privacy
# ---------------------------------------------------------------------------

class CarryingOver(Coded):
    def test_within_a_folder(self):
        self.good["moves"], self.good["ask"], self.good["notes"] = [self.move()], ["Why?"], "note"
        self.finalize()
        self.read("more.csv", table([["9", "2026-12-01", "5", "", sentence(9)]]))
        said = self.prepare()
        self.assertIn("kept as 03_coding.old-1.json", said)
        self.assertIn("6 reviews already coded, carried over. 1 still to code", said)
        self.assertFalse(os.path.exists(os.path.join(self.out, rm.RESULT_MD)))
        new, old = self.json(rm.CODING_FILE), self.json("03_coding.old-1.json")
        self.assertEqual(old, self.good)
        for field in ("market", "themes", "others", "moves", "ask", "notes"):
            self.assertEqual(new[field], self.good[field])
        self.assertEqual(self.entry(self.o[0], new), self.entry(self.o[0]))
        self.prepare()
        self.assertTrue(os.path.exists(os.path.join(self.out, "03_coding.old-2.json")))

    def test_same_as_is_dropped_when_the_other_review_is_gone(self):
        self.entry(self.o[3]).update(nothing="", same_as=self.o[0])
        self.finalize()
        self.prepare("--max-reviews", "4")
        self.assertEqual(self.entry(self.o[3], self.json(rm.CODING_FILE))["same_as"], self.o[0])
        self.read("own.csv", table(self.OWN_REVIEWS[1:]), more=["--replace"])
        self.prepare()
        self.assertEqual(self.entry(self.o[3], self.json(rm.CODING_FILE))["same_as"], "")

    def later(self) -> str:
        """A second run: review 3 was changed by its writer, review 4 is gone and review 5 is new."""
        self.good["moves"] = [self.move()]
        self.finalize()
        out = self.path("later")
        changed = [r[:] for r in self.OWN_REVIEWS[:3]] + [["5", "2026-12-01", "5", "", "Support is quick and kind to everyone"]]
        changed[2][4] = "The export works now"
        self.read("own2.csv", table(changed), out=out)
        self.read("rival2.csv", table(self.RIVAL_REVIEWS), product=RIVAL, role="rival", out=out)
        self.prepare("--previous", self.out, out=out)
        return out

    def test_a_later_run(self):
        out = self.later()
        rows = {r["product"]: r for r in self.sheet(rm.SINCE_CSV, out)}
        self.assertEqual(rows[OWN], {"product": OWN, "role": "own", "coded_last_time": "4", "to_code_now": "4", "carried_over": "2", "new": "2", "to_code_again": "0", "no_longer_in_the_set": "2",
                                     "changed_by_writer": "1"})
        self.assertEqual((rows[RIVAL]["carried_over"], rows[RIVAL]["new"]), ("2", "0"))
        coding = self.json(rm.CODING_FILE, out)
        self.assertEqual((coding["market"], coding["themes"], coding["moves"], coding["notes"]), (self.good["market"], self.good["themes"], [], ""))
        self.assertEqual(self.entry(self.o[0], coding), self.entry(self.o[0]))
        for entry in coding["reviews"]:
            if not rm.is_coded(entry):
                quote = "Support is quick and kind" if entry["id"] == self.ids(OWN, out)[0] else "The export works now"
                entry["points"] = [{"kind": "praise", "theme": "Support" if "Support" in quote else "Export", "quote": quote}]
        rm.save_json(os.path.join(out, rm.CODING_FILE), coding)
        self.ok("finalize", "--out", out)
        changes = {(c["product"], c["kind"], c["theme"]): c for c in self.sheet(rm.CHANGES_CSV, out)}
        self.assertEqual([changes[(OWN, "praise", "Support")][k] for k in rm.CHANGE_COLUMNS[3:]], ["1", "4", "2", "4", "1", "2"])
        self.assertEqual([changes[(OWN, "complaint", "Export")][k] for k in rm.CHANGE_COLUMNS[3:]], ["1", "4", "0", "4", "0", "2"])
        self.assertEqual([r["new"] for r in self.sheet(rm.REVIEWS_CSV, out)], ["yes", "no", "no", "yes", "no", "no"])
        self.assertIn("## What changed since last time", self.text(rm.RESULT_MD, out))

    def link_run(self, out: str, files: list, *more) -> dict:
        """The row of since-last.csv, or nothing, for files of (link, date, text) with no id column."""
        for number, rows in enumerate(files):
            self.read(f"month{number}.csv", table(rows, ("Review Link", "Date", "Review Text")), out=out)
        self.prepare(*more, out=out)
        return self.sheet(rm.SINCE_CSV, out)[0] if more else {}

    def test_a_review_changed_by_its_writer_is_known_by_its_link(self):
        first, second = self.path("first"), self.path("second")
        december = [["https://shop.test/r1", "2026-12-05", "The sync is broken"], ["https://shop.test/r2", "2026-12-06", sentence(2)]]
        january = [["https://shop.test/r1", "2027-01-05", "The sync works since the update"]]
        self.link_run(first, [december])
        row = self.link_run(second, [december, january], "--previous", first)
        self.assertEqual((row["to_code_now"], row["new"], row["no_longer_in_the_set"], row["changed_by_writer"]), ("2", "1", "1", "1"))

    def test_the_address_of_a_page_shows_no_change_by_a_writer(self):
        first, second = self.path("first"), self.path("second")
        page = "https://shop.test/product"
        self.link_run(first, [[[page, "", sentence(i)] for i in range(4)]])
        row = self.link_run(second, [[[page, "", sentence(9)]]], "--previous", first)
        self.assertEqual((row["new"], row["no_longer_in_the_set"], row["changed_by_writer"]), ("1", "4", "0"))

    def assert_adds_up(self, row: dict) -> None:
        self.assertEqual(int(row["to_code_now"]), sum(int(row[k]) for k in ("carried_over", "new", "to_code_again")))

    def test_what_has_to_be_coded_again(self):
        self.entry(self.o[3]).update(nothing="", same_as=self.o[0])     # its other review will be gone
        self.entry(self.o[1])["points"] = []                            # never coded
        self.save(self.good)
        out = self.path("later")
        self.read("own2.csv", table(self.OWN_REVIEWS[1:] + [["9", "2026-12-01", "5", "", sentence(9)]]), out=out)
        self.prepare("--previous", self.out, out=out)
        before = self.sheet(rm.SINCE_CSV, out)
        self.assertEqual([before[0][k] for k in ("to_code_now", "carried_over", "new", "to_code_again", "no_longer_in_the_set")], ["4", "1", "1", "2", "1"])
        for row in before:
            self.assert_adds_up(row)
        found = self.text(rm.FOUND_MD, out).split("## Read this first")[1].split("\n## ")[0]
        self.assertIn(f"{self.o[3]} has to be coded again. Its coding said that it repeats {self.o[0]}, and that review is no longer in the set", found)
        self.assertIn(f"1 review was in the last set and never coded there, so there is nothing to carry over: {self.o[1]}.", found)
        coding = self.json(rm.CODING_FILE, out)                         # coded in the new folder, then prepared again
        for entry in coding["reviews"]:
            if not rm.is_coded(entry):
                entry["nothing"] = "no detail"
        rm.save_json(os.path.join(out, rm.CODING_FILE), coding)
        self.prepare("--previous", self.out, out=out)
        self.assertEqual(self.sheet(rm.SINCE_CSV, out), before)
        self.assertNotIn("coded again", self.text(rm.FOUND_MD, out))
        self.assertNotIn("never coded there", self.text(rm.FOUND_MD, out))

    def test_no_reason_and_one_theme_in_two_spellings_last_time(self):
        self.entry(self.o[1])["points"][0]["theme"] = ""
        self.entry(self.o[2])["points"].append({"kind": "complaint", "theme": "calendar SYNC", "quote": "but \u201cthe export\u201d fails"})
        out = self.later()
        coding = self.json(rm.CODING_FILE, out)
        for entry in coding["reviews"]:
            if not rm.is_coded(entry):
                entry["nothing"] = "no detail"
        rm.save_json(os.path.join(out, rm.CODING_FILE), coding)
        self.ok("finalize", "--out", out)
        changes = {(c["product"], c["kind"], c["theme"]): c for c in self.sheet(rm.CHANGES_CSV, out)}
        self.assertEqual([changes[(OWN, "switch", "not said")][k] for k in rm.CHANGE_COLUMNS[3:]], ["1", "4", "1", "4", "0", "2"])
        self.assertEqual([changes[(OWN, "complaint", "Calendar sync")][k] for k in rm.CHANGE_COLUMNS[3:]], ["2", "4", "1", "4", "0", "2"])

    def test_previous_refusals(self):
        self.assertIn("the folder of this run", self.refused("prepare", "--out", self.out, "--previous", self.out))
        self.assertIn("no run of this tool", self.refused("prepare", "--out", self.out, "--previous", self.dir))
        raw = self.path("raw-run")
        self.read("own.csv", out=raw)
        self.assertIn("never prepared", self.refused("prepare", "--out", self.out, "--previous", raw))

    def test_carried_coding_is_checked_like_any_other(self):
        self.entry(self.o[0])["points"][0]["quote"] = "never written by anyone"
        self.save(self.good)
        self.prepare()
        self.assertIn("does not hold", self.refused("check", "--out", self.out))


class Sheets(Folder):
    def test_the_mark_and_the_apostrophe(self):
        self.read("a.csv", table([["=1+1", "", "", "", "=SUM(A1) is all I see here"], ["@x", "", "", "", "- slow on my machine"]]), site="+Shop")
        self.prepare()
        coding = self.json(rm.CODING_FILE)
        coding["themes"] = [{"theme": "T", "about": "x"}]
        coding["reviews"][0]["points"] = [{"kind": "complaint", "theme": "T", "quote": "=sum(a1) is all I see"}]
        coding["reviews"][1]["points"] = [{"kind": "complaint", "theme": "T", "quote": "- slow on my machine"}]
        rm.save_json(os.path.join(self.out, rm.CODING_FILE), coding)
        self.ok("finalize", "--out", self.out)
        names = [n for n in os.listdir(self.out) if n.endswith(".csv")]
        self.assertEqual(set(names), {rm.REVIEWS_CSV, rm.POINTS_CSV, rm.THEMES_CSV, rm.COMPARE_CSV, rm.OTHERS_CSV, rm.SWITCHES_CSV, rm.FINDINGS_CSV, rm.MOVES_CSV})
        for name in names:
            with open(os.path.join(self.out, name), "rb") as f:
                self.assertTrue(f.read().startswith(b"\xef\xbb\xbf"), name)
        self.assertEqual([p["quote"] for p in self.sheet(rm.POINTS_CSV)], ["'=SUM(A1) is all I see", "'- slow on my machine"])
        self.assertEqual([r["source_id"] for r in self.sheet(rm.REVIEWS_CSV)], ["'=1+1", "'@x"])
        self.assertEqual({p["site"] for p in self.sheet(rm.POINTS_CSV)}, {"'+Shop"})
        self.assertEqual(self.json(rm.RESULT_FILE)["points"][0]["quote"], "=SUM(A1) is all I see")

    def test_the_columns(self):
        self.read("a.csv", table([["1", "", "", "", LONG]]))
        self.prepare()
        coding = self.json(rm.CODING_FILE)
        coding["reviews"][0]["nothing"] = "off topic"
        rm.save_json(os.path.join(self.out, rm.CODING_FILE), coding)
        self.ok("finalize", "--out", self.out, "--today", "2027-01-02")
        for name, columns in ((rm.REVIEWS_CSV, rm.REVIEW_COLUMNS), (rm.POINTS_CSV, rm.POINT_COLUMNS), (rm.THEMES_CSV, rm.THEME_COLUMNS), (rm.COMPARE_CSV, rm.COMPARE_COLUMNS)):
            self.assertEqual(self.text(name).lstrip("\ufeff").splitlines()[0], ",".join(columns))
        self.assertEqual(self.json(rm.RESULT_FILE)["today"], "2027-01-02")
        self.assertNotIn("calendar sync", self.text(rm.REVIEWS_CSV).lower())        # no text in this sheet


class Privacy(Folder):
    def test_no_name_address_or_reply_in_any_file(self):
        self.read("a.csv", table([["1", "2026-01-02", "5", LONG, "Zebulon Quist", "zq@mail.test", "Dear Zebulon, sorry"]],
                                 ["id", "date", "rating", "text", "Author", "Email", "Owner reply"]))
        self.read("b.json", json.dumps([{"text": sentence(3), "user": {"name": "Zebulon Quist", "email": "zq@mail.test"}, "reply": {"text": "sorry"}, "username": "zebq"}]))
        raw = self.write("raw.txt", f"Zebulon Quist\n{sentence(5)}\nReply: sorry")
        self.read("c.txt", f"Reviewer: Zebulon Quist\nemail: zq@mail.test\nrating: 3\n{sentence(5)}", how="pasted", more=["--raw", raw])
        said = self.prepare()
        coding = self.json(rm.CODING_FILE)
        for entry in coding["reviews"]:
            entry["nothing"] = "no detail"
        rm.save_json(os.path.join(self.out, rm.CODING_FILE), coding)
        said += self.ok("finalize", "--out", self.out)
        self.prepare()
        seen = 0
        for folder, _, names in os.walk(self.out):
            for name in names:
                seen += 1
                text = self.text(os.path.join(folder, name)) + said
                for secret in ("Zebulon", "Quist", "zq@", "zebq", "sorry"):
                    self.assertNotIn(secret, text, name)
                self.assertNotIn(self.dir, self.text(os.path.join(folder, name)), name)
        self.assertGreater(seen, 4)


class CommandLine(Folder):
    def test_what_argparse_refuses(self):
        for args in ([], ["fetch"], ["read"], ["prepare"], self.read_args("a.csv", "text\nx\n", how="scraped"), self.read_args("a.csv", role="friend")):
            with self.assertRaises(SystemExit) as stop, contextlib.redirect_stderr(io.StringIO()):
                rm.main(args)
            self.assertEqual(stop.exception.code, 2)

    def test_a_bad_today(self):
        self.read("a.csv", table([["1", "", "", "", LONG]]))
        self.assertIn("--today", self.refused("prepare", "--out", self.out, "--today", "30.12.2026"))
        self.prepare()
        self.assertIn("--today", self.refused("finalize", "--out", self.out, "--today", "x"))
        self.assertIn("0 of 1 review coded", self.ok("check", "--out", self.out, "--today", "2026-12-30"))


if __name__ == "__main__":
    unittest.main()
