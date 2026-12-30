#!/usr/bin/env python3
"""Offline tests for reddit_listening.py.

No network, no key and no waiting. The brands, the communities, the writers and their words are invented. No address in here is opened.

Run:
    python3 -B -m unittest discover -p 'test_*.py'
"""
from __future__ import annotations

import ast
import contextlib
import csv
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import reddit_listening as rl  # noqa: E402

NOW = datetime(2026, 12, 30, 12, 0)
STUDIO, YOGA, GYMS = "r/invented_studio_owners", "r/invented_yoga_teachers", "r/invented_small_gyms"
USER_1, USER_2 = "invented_user_01", "invented_user_02"
LINK = "https://www.reddit.com/r/invented_studio_owners/comments/inv0001/"
OWNER = "the owner said on 2026-12-30 that copying by hand is fine for our own research"
SYNC = "The sync with my work calendar breaks every other week"


def post(title: str, text: str = "", community: str = STUDIO, **keys) -> str:
    lines = [f"title: {title}"] + [f"community: {community}"] * bool(community) + [f"{k}: {v}" for k, v in keys.items()]
    return "\n".join(lines + ["", text])


def comment(text: str, **keys) -> str:
    return "\n".join([f"{k}: {v}" for k, v in keys.items()] + ["", text])


def doc(*blocks) -> str:
    return "\n---\n".join(blocks) + "\n"


def sheet(rows: list, headers=("thread", "community", "text")) -> str:
    out = io.StringIO()
    csv.writer(out).writerows([headers] + rows)
    return out.getvalue()


def point(kind: str, theme: str, quote: str, about: str = "", **more) -> dict:
    return {"kind": kind, "theme": theme, "about": about, "quote": quote, **more}


class Folder(unittest.TestCase):
    """A folder for the run, and short ways to run the tool."""

    def setUp(self) -> None:
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.out = self.path("out")

    def path(self, *names) -> str:
        return os.path.join(self.dir, *names)

    def write(self, name: str, content) -> str:
        with open(self.path(name), "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return self.path(name)

    def main(self, *args) -> tuple:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rl.main([str(a) for a in args], now=lambda: NOW)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *args) -> str:
        code, out, err = self.main(*args)
        self.assertEqual((code, err), (0, ""), out)
        return out

    def refused(self, *args, lines: int = 1) -> str:
        """An expected problem: exit 2, no stack trace, and one line unless `lines` is 0."""
        code, _, err = self.main(*args)
        self.assertEqual(code, 2, err)
        self.assertTrue(err.strip())
        self.assertNotIn("Traceback", err)
        if lines:
            self.assertEqual(len(err.strip().split("\n")), lines, err)
        return err

    def read_args(self, name: str, content=None, *more, how: str = "notes") -> list:
        if content is not None:
            self.write(name, content)
        allowed = ["--allowed-by", OWNER] if how != "notes" and "--allowed-by" not in more else []
        return ["read", "--out", self.out, "--file", self.path(name), "--how", how, *allowed, *more]

    def read(self, name: str, content=None, *more, how: str = "notes") -> str:
        return self.ok(*self.read_args(name, content, *more, how=how))

    def refuse_read(self, name: str, content=None, *more, how: str = "notes", lines: int = 1) -> str:
        return self.refused(*self.read_args(name, content, *more, how=how), lines=lines)

    def prepare(self, *more) -> str:
        return self.ok("prepare", "--out", self.out, *more)

    def text(self, name: str, out: str = "") -> str:
        with open(os.path.join(out or self.out, name), encoding="utf-8") as f:
            return f.read()

    def json(self, name: str, out: str = "") -> dict:
        return json.loads(self.text(name, out))

    def sheet(self, name: str, out: str = "") -> list:
        with open(os.path.join(out or self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def data(self, out: str = "") -> dict:
        return self.json(rl.ITEMS_FILE, out)

    def rows(self) -> list:
        return [r for f in self.data()["files"] for r in f["rows"]]

    def counts(self) -> dict:
        return self.data()["files"][-1]["counts"]

    def threads(self, out: str = "") -> list:
        return rl.threads_of(self.data(out))

    def titles(self) -> list:
        return [t["title"] for t in self.threads()]

    def thread(self, title: str) -> str:
        return next(t["thread"] for t in self.threads() if title in t["title"])

    def item(self, words: str) -> str:
        """The id of the first item whose text, or whose title, holds some words."""
        items = [i for t in self.threads() for i in t["items"]]
        return next(i["id"] for field in ("text", "title") for i in items if words in i["row"][field])

    def coding(self) -> dict:
        return self.json(rl.CODING_FILE)

    def save(self, coding: dict) -> None:
        self.write(os.path.join("out", rl.CODING_FILE), json.dumps(coding))

    def fill(self, points: dict, themes=("Calendar sync", "Price"), others=(), skip=None, moves=(), same=None, **more) -> dict:
        """Code the set: `points` by some words of the item, `skip` by some words of the title, and `no detail` for the rest."""
        coding = rl.coding_template(self.data(), None, None, [])[0]
        by_id = {self.item(words): found for words, found in points.items()}
        skips = {self.thread(title): why for title, why in (skip or {}).items()}
        same_as = {self.item(a): self.item(b) for a, b in (same or {}).items()}
        coding.update(themes=[{"theme": t, "about": f"What belongs to {t}"} for t in themes], others=list(others), moves=list(moves), **more)
        for thread in coding["threads"]:
            thread["skip"] = skips.get(thread["thread"], "")
            for entry in thread["items"]:
                entry.update(points=by_id.get(entry["id"], []), same_as=same_as.get(entry["id"], ""), nothing="")
                if not (thread["skip"] or entry["points"] or entry["same_as"]):
                    entry["nothing"] = "no detail"
        self.save(coding)
        return coding

    def finalize(self) -> str:
        return self.ok("finalize", "--out", self.out)

    def problems(self, *more, command: str = "finalize") -> str:
        return self.refused(command, "--out", self.out, *more, lines=0)

    def counted(self) -> dict:
        self.finalize()
        return self.json(rl.RESULT_FILE)

    def everything(self) -> str:
        """The content of every file of the run folder."""
        found = []
        for folder, _, names in os.walk(self.out):
            for name in names:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    found.append(f.read())
        return "\n".join(found)


# ---------------------------------------------------------------------------
# read
# ---------------------------------------------------------------------------

class TheScript(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(HERE, "reddit_listening.py"), encoding="utf-8") as f:
            self.source = f.read()

    def test_it_imports_nothing_that_can_send_a_request(self):
        found, tree = set(), ast.parse(self.source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                found.add((node.module or "").split(".")[0])
        self.assertFalse(found & {"socket", "urllib", "http", "ssl", "ftplib", "smtplib", "subprocess", "asyncio", "importlib", "webbrowser"})
        self.assertNotIn("__import__", ast.dump(tree))
        self.assertNotIn("os.system", self.source)

    def test_it_holds_no_address_of_an_api(self):
        self.assertEqual(re.findall(r"https?://[a-z]", self.source), [])
        self.assertNotIn("oauth", self.source.lower())


class Decoding(Folder):
    TEXT = post("Une question", "Tr\u00e8s bien et facile")

    def encoding(self, content: bytes) -> str:
        self.said = self.read("a.txt", content, "--replace")
        self.assertEqual(self.rows()[0]["text"], "Tr\u00e8s bien et facile")
        return self.data()["files"][0]["encoding"]

    def test_the_encodings(self):
        self.assertEqual(self.encoding(self.TEXT.encode("utf-8")), "UTF-8")
        self.assertEqual(self.encoding(self.TEXT.encode("utf-8-sig")), "UTF-8")
        self.assertEqual(self.encoding(self.TEXT.encode("utf-16")), "UTF-16")
        self.assertEqual(self.encoding(self.TEXT.encode("utf-16-le")), "UTF-16")
        self.assertEqual(self.encoding(self.TEXT.encode("utf-16-be")), "UTF-16")
        self.assertEqual(self.encoding(self.TEXT.encode("cp1252")), "Windows-1252")
        self.assertIn("read as Windows-1252", self.said)

    def test_what_cannot_be_decoded(self):
        self.assertIn("cannot be decoded", self.refuse_read("a.txt", b"title: \x81\x8d\xff"))
        self.assertIn("workbook", self.refuse_read("a.csv", b"PK\x03\x04zip"))

    def test_json_is_refused(self):
        for name in ("a.json", "a.txt", "a.csv"):
            self.assertIn("this tool reads text files and sheets. It does not read Reddit's JSON", self.refuse_read(name, '[{"title": "x"}]'))
        self.read("b.txt", post("[x] a title"))

    def test_the_separator_of_a_sheet(self):
        for name, sign in (("a.csv", ","), ("b.csv", ";"), ("c.tsv", "\t"), ("d.tab", "\t")):
            self.read(name, sign.join(["thread", "community", "text"]) + "\n" + sign.join(["One", STUDIO, "a word"]) + "\n")
        self.assertEqual([r["text"] for r in self.rows() if r["kind"] == "comment"], ["a word"] * 4)

    def test_the_format_option_wins(self):
        self.read("a.dat", sheet([["One", STUDIO, "a word"]]), "--format", "csv")
        self.assertEqual(self.data()["files"][0]["format"], "csv")


class Blocks(Folder):
    def test_a_title_opens_a_thread_and_the_rest_are_comments(self):
        self.read("a.txt", doc(post("First", "one"), comment("two"), comment("three"), post("Second", community=YOGA), comment("four")))
        self.assertEqual([(r["kind"], r["thread_title"], r["title"], r["text"], r["community"]) for r in self.rows()], [
            ("post", "First", "First", "one", STUDIO), ("comment", "First", "", "two", STUDIO), ("comment", "First", "", "three", STUDIO),
            ("post", "Second", "Second", "", YOGA), ("comment", "Second", "", "four", YOGA)])

    def test_separators(self):
        self.read("a.txt", post("First", "one -- two\n--") + "\n=====\nanother one\n -----  \nlast")
        self.assertEqual([r["text"] for r in self.rows()], ["one -- two\n--", "another one", "last"])

    def test_every_key_and_its_other_spellings(self):
        for n, key in enumerate(("community", "subreddit", "sub", "SUBREDDIT")):
            self.read(f"c{n}.txt", f"title: T{n}\n{key}: r/invented_small_gyms")
        self.assertEqual({r["community"] for r in self.rows()}, {GYMS})
        for n, key in enumerate(("date", "when", "posted", "age", "Date")):
            self.read(f"d{n}.txt", post(f"D{n}", **{key: "2026-11-03"}))
            self.assertEqual(self.rows()[-1]["date"], "2026-11-03")
        for n, key in enumerate(("link", "url")):
            self.read(f"l{n}.txt", post(f"L{n}", **{key: LINK}))
            self.assertEqual(self.rows()[-1]["link"], LINK)

    def test_the_key_lines_end(self):
        self.read("a.txt", doc(post("T"), "who: A\nHere it begins\nwho: B", "who: A\nwho: B", "who: A\n\nlink: is the first word"))
        self.assertEqual([(r["who"], r["text"]) for r in self.rows()[1:]], [("A", "Here it begins\nwho: B"), ("A", "who: B"), ("A", "link: is the first word")])

    def test_empty_lines_before_the_key_lines_do_not_count(self):
        self.read("a.txt", "\n\n" + post("T") + "\n---\n\nwho: A\nby: " + USER_1 + "\nwords")
        self.assertEqual([(r["who"], r["text"]) for r in self.rows()], [("", ""), ("A", "words")])

    def test_a_comment_without_a_post_is_refused(self):
        self.assertIn("block 1: this is a comment, and no post stands above it", self.refuse_read("a.txt", comment("lost")))

    def test_the_community_is_needed(self):
        content = doc(post("T", community=""), comment("x"))
        self.assertIn("block 1: the post names no community", self.refuse_read("a.txt", content))
        self.read("a.txt", content + "---\n" + post("U", community=YOGA), "--community", "invented_small_gyms")
        self.assertEqual([r["community"] for r in self.rows()], [GYMS, GYMS, YOGA])

    def test_a_comment_that_names_another_community_is_refused(self):
        self.assertIn("block 2", self.refuse_read("a.txt", doc(post("T"), comment("x", community=YOGA))))
        self.read("a.txt", doc(post("T"), comment("x", community="Invented_Studio_Owners")))

    def test_an_empty_title_is_refused(self):
        self.assertIn("the title is empty", self.refuse_read("a.txt", "title:\ncommunity: r/invented_small_gyms\ntext"))

    def test_person_keys_are_dropped_and_counted(self):
        keys = ["author", "user", "username", "u", "by", "name", "Posted by", "redditor", "flair", "user flair", "profile", "avatar", "email"]
        self.read("a.txt", doc(post("T"), "\n".join([f"{k}: {USER_1}" for k in keys] + [f"by: {USER_2}", "who: A", "the words"])))
        self.assertEqual(self.counts()["key_lines_that_name_a_person_dropped"], 14)
        self.assertEqual((self.rows()[1]["who"], self.rows()[1]["text"]), ("A", "the words"))
        self.assertNotIn("invented_user", self.everything())

    def test_the_labels_of_writers(self):
        self.read("a.txt", doc(post("T", who="OP"), *[comment(f"c {w}", who=w) for w in ("A", "B2", "ABCD")]))
        self.assertEqual([r["who"] for r in self.rows()], ["OP", "A", "B2", "ABCD"])
        for bad in (USER_1, "a", "ABCDE", "2B", "A B"):
            err = self.refuse_read("b.txt", doc(post("T"), comment("x"), comment("y"), comment("z", who=bad)))
            self.assertIn("block 4: `who` takes a label such as A, B or OP, never a user name", err)

    def test_kind_has_to_agree_with_the_title(self):
        self.read("a.txt", doc(post("T", kind="post"), comment("x", kind="Comment")))
        self.assertIn("block 1: `kind` is \"comment\"", self.refuse_read("b.txt", post("T", kind="comment")))
        self.assertIn("block 2: `kind` is \"post\"", self.refuse_read("b.txt", doc(post("T"), comment("x", kind="post"))))

    def test_placeholders_are_not_stored(self):
        gone = ["[deleted]", "[removed]", "[Deleted by user]", "[removed by moderator]", "[ Removed by Reddit ]", "Comment deleted by user", "Comment removed by moderator."]
        self.read("a.txt", doc(post("T"), *map(comment, gone), comment("They deleted it"), comment("it was removed")))
        self.assertEqual(self.counts()["marked_as_deleted_or_removed_in_the_file"], 7)
        self.assertEqual([r["text"] for r in self.rows()], ["", "They deleted it", "it was removed"])

    def test_a_post_marked_as_removed_is_not_stored_and_its_comments_keep_their_thread(self):
        said = self.read("a.txt", doc(post("Lost post", "[removed]"), comment("still here")))
        self.assertIn("whose post was not stored", said)
        self.assertEqual([(r["kind"], r["thread_title"]) for r in self.rows()], [("comment", "Lost post")])
        self.prepare()
        self.assertIn("The post is not among the items. The title of the thread: Lost post", self.text("threads/invented_studio_owners.txt"))

    def test_the_text_is_kept_as_written(self):
        self.read("a.txt", "title: T\r\ncommunity: r/invented_small_gyms\r\n\r\n\r\n  First &amp; <b>second</b>\r\n\r\nThird  line \r\n\r\n")
        self.assertEqual(self.rows()[0]["text"], "  First &amp; <b>second</b>\n\nThird  line ".rstrip())

    def test_the_byline_hint(self):
        lines = [f"{USER_1} \u2022 5d ago", "OP \u00b7 3 hours ago", "someone | yesterday", "5d ago without a sign", "a line \u2022 of more than eight words that has 5d ago"]
        said = self.read("a.txt", doc(post("T"), *[comment(f"words {n}\n{line}") for n, line in enumerate(lines)]))
        self.assertEqual(said.count("this may be a line with a user name: take it out and read the file again"), 3)
        said = self.read("b.txt", doc(post("T"), *[comment(f"w{n} \u2022 {n}d ago") for n in range(1, 13)]))
        self.assertEqual(said.count("this may be a line with a user name"), 10)
        self.assertIn("And 2 more lines like these", said)

    def test_a_line_in_a_text_that_begins_like_a_person_key(self):
        said = self.read("a.txt", doc(post("T"), comment("words\nname: somebody")))
        self.assertIn("A line in the text of block 2 begins with `name:`", said)
        self.assertEqual(self.rows()[1]["text"], "words\nname: somebody")

    def test_keep(self):
        self.read("a.txt", doc(post("T", plan="Small one"), comment("x", plan="Large")), "--keep", "plan")
        self.assertEqual([r["extra"] for r in self.rows()], [{"plan": "Small one"}, {"plan": "Large"}])
        self.assertIn("no block", self.refuse_read("b.txt", post("T"), "--keep", "plan"))
        self.assertIn("read already", self.refuse_read("b.txt", post("T"), "--keep", "Date"))
        self.assertIn("stands for a person", self.refuse_read("b.txt", post("T"), "--keep", "author"))
        self.assertIn("stands for a person", self.refuse_read("b.txt", post("T"), "--keep", "u"))

    def test_a_column_option_with_text_is_refused(self):
        self.assertIn("text has no columns", self.refuse_read("a.txt", post("T"), "--text", "body"))

    def test_the_key_lines_are_printed_for_reading_back(self):
        said = self.read("a.txt", doc(post("Sync woes", who="OP", date="5 days ago", link=LINK), comment("x", who="A", date="someday"), comment("y")))
        self.assertIn(f'- block 1: {STUDIO}, "Sync woes", OP, "5 days ago" read as 2026-12-25, with link', said)
        self.assertIn('comments: 2, A, "someday" read as no date; 3, no date', said)

    def test_a_long_text_is_cut_and_marked(self):
        self.read("a.txt", doc(post("T"), comment("word " * 3000)))
        row = self.rows()[1]
        self.assertLessEqual(len(row["text"]), rl.MAX_ITEM_CHARS)
        self.assertTrue(row["cut"])
        self.assertEqual(self.counts()["cut_for_length"], 1)
        self.prepare()
        self.assertIn("| cut for length", self.text("threads/invented_studio_owners.txt"))


class Sheets(Folder):
    def test_the_mapping(self):
        rows = [["Sync woes", "invented_small_gyms", "submission", "It breaks", "2026-11-03", LINK, "OP", USER_1, "7"],
                ["Sync woes", "r/invented_small_gyms", "reply", "Same here", "", "", "A", USER_2, "2"]]
        said = self.read("a.csv", sheet(rows, ("Post Title", "Subreddit", "Type", "Body", "Created_UTC", "Permalink", "Speaker", "Author", "Score")))
        self.assertEqual([(r["kind"], r["title"], r["community"], r["text"], r["date"], r["link"], r["who"]) for r in self.rows()], [
            ("post", "Sync woes", GYMS, "It breaks", "2026-11-03", LINK, "OP"), ("comment", "", GYMS, "Same here", "", "", "A")])
        self.assertIn("- thread: Post Title", said)
        self.assertIn("- not used: Score", said)
        self.assertIn("- left out, because the header names a person: Author", said)
        self.assertNotIn("invented_user", self.everything())

    def test_the_header_is_looked_for_in_ten_rows(self):
        self.read("a.csv", "An export\n\nMade today\nthread,community,text\nOne,r/invented_small_gyms,a word\n")
        self.assertEqual(self.rows()[1]["row"], 5)

    def test_no_option_brings_in_a_person(self):
        content = sheet([["One", STUDIO, "x", USER_1]], ("thread", "community", "text", "User Name"))
        for option in ("--text", "--who", "--keep", "--thread", "--link"):
            self.assertIn("stands for a person", self.refuse_read("a.csv", content, option, "User Name"))
        for header in ("author", "Display Name", "user_email", "author_fullname", "Avatar", "flair text", "by", "phone"):
            self.assertTrue(rl.is_person(header), header)
        self.assertFalse(rl.is_person("community"))

    def test_rows_without_a_kind_column_are_comments_below_a_post_with_the_title(self):
        self.read("a.csv", sheet([["One", STUDIO, "x"], ["Two", STUDIO, "y"], ["One", STUDIO, "z"]]))
        self.assertEqual([(r["kind"], r["title"], r["text"]) for r in self.rows()],
                         [("post", "One", ""), ("comment", "", "x"), ("post", "Two", ""), ("comment", "", "y"), ("comment", "", "z")])
        self.assertEqual((self.counts()["rows"], self.counts()["posts"], self.counts()["comments"]), (3, 2, 3))

    def test_a_column_named_type_that_holds_something_else(self):
        said = self.read("a.csv", sheet([["One", STUDIO, "x", "image"]], ("thread", "community", "text", "type")))
        self.assertIn("- kind: none", said)
        self.assertIn("- not used: type", said)
        self.assertIn('row 2: the kind is "image"', self.refuse_read("b.csv", sheet([["One", STUDIO, "x", "image"]], ("thread", "community", "text", "type")), "--kind", "type"))

    def test_a_who_cell_that_is_no_label(self):
        err = self.refuse_read("a.csv", sheet([["One", STUDIO, "x", "A"], ["One", STUDIO, "y", USER_1]], ("thread", "community", "text", "who")))
        self.assertIn("row 3: `who` takes a label", err)
        self.assertNotIn(USER_1, err)

    def test_what_is_needed(self):
        self.assertIn("title of the thread is empty", self.refuse_read("a.csv", sheet([["", STUDIO, "x"]])))
        self.assertIn("names no community", self.refuse_read("a.csv", sheet([["One", "", "x"]])))
        self.read("a.csv", sheet([["One", "", "x"]]), "--community", GYMS)
        self.assertEqual(self.rows()[0]["community"], GYMS)
        self.assertIn("no column that this tool knows as the text", self.refuse_read("b.csv", sheet([["One", STUDIO, "x"]], ("thread", "community", "words"))))
        self.assertIn("no column that this tool knows as the title", self.refuse_read("b.csv", sheet([["One", STUDIO, "x"]], ("topic", "community", "text"))))
        self.assertIn("has no such column", self.refuse_read("b.csv", sheet([["One", STUDIO, "x"]]), "--date", "day"))
        self.assertIn("holds no post", self.refuse_read("b.csv", sheet([])))

    def test_the_column_options(self):
        content = sheet([["One", GYMS, "x", "3/4/2026", "Small"]], ("topic", "place", "words", "day", "plan"))
        self.read("a.csv", content, "--thread", "topic", "--community-col", "place", "--text", "words", "--date", "day", "--keep", "plan", "--date-order", "dmy")
        row = self.rows()[1]
        self.assertEqual((row["thread_title"], row["community"], row["text"], row["date"], row["extra"]), ("One", GYMS, "x", "2026-04-03", {"plan": "Small"}))


class Values(Folder):
    def test_a_mention_of_a_user(self):
        for written, stored in ((f"thanks u/{USER_1};", "thanks [user];"), (f"/u/{USER_1} said", "[user] said"), (f"(U/{USER_1})", "([user])"), (f"u/{USER_1}-x", "[user]"),
                                ("the menu/usage page", "the menu/usage page"), ("a u/s part", "a u/s part"), ("u/invented\\_user\\_01 ok", "[user] ok"),
                                (f"see https://www.reddit.com/u/{USER_1}/", "see https://www.reddit.com/[user]/"),
                                (f"see https://www.reddit.com/user/{USER_1}?x=1", "see https://www.reddit.com/[user]?x=1"), ("the end/user/experience", "the end/user/experience")):
            self.assertEqual(rl.hide_users(written)[0], stored)

    def test_mentions_are_replaced_in_titles_texts_and_everything_else_that_is_stored(self):
        self.read("a.txt", doc(post(f"Ask u/{USER_1}", f"hi /u/{USER_2}", plan=f"of u/{USER_1}"), comment("x", date=f"5 days ago by u/{USER_2}")), "--keep", "plan",
                  "--note", f"from u/{USER_1}")
        self.assertEqual((self.rows()[0]["title"], self.rows()[0]["text"]), ("Ask [user]", "hi [user]"))
        self.assertEqual(self.counts()["mentions_replaced"], 2)
        self.assertNotIn("invented_user", self.everything())

    def test_the_forms_of_a_community(self):
        for written in ("invented_small_gyms", "r/invented_small_gyms", "/r/invented_small_gyms"):
            self.assertEqual(rl.community_name(written, "x"), GYMS)
        # The single letter stands for no community: one sign is too short for a name.
        for bad in ("a", "r/a", "two words", "u/invented_user_01", "x" * 61, "r/invented-one-two", ""):
            with self.assertRaises(rl.InputProblem):
                rl.community_name(bad, "x")
        self.assertEqual(rl.community_name("x" * 60, "x"), "r/" + "x" * 60)

    def test_a_community_keeps_the_spelling_of_its_first_reading(self):
        self.read("a.txt", post("One", community="Invented_Small_Gyms"))
        self.read("b.txt", post("Two", community="r/invented_small_gyms"))
        self.assertEqual([r["community"] for r in self.rows()], ["r/Invented_Small_Gyms"] * 2)

    def date_of(self, written: str, order=None, seen=date(2026, 12, 30)) -> tuple:
        return rl.read_dates([written], seen, order)[0]

    def test_every_absolute_form(self):
        for written in ("2026-11-03", "2026-11-03 08:15", "2026-11-03T08:15:30Z", "2026/11/03", "3 November 2026", "3 Nov 2026", "November 3, 2026", "Nov 3, 2026"):
            self.assertEqual(self.date_of(written), ("2026-11-03", "day"), written)
        self.assertEqual(self.date_of("25/11/2026"), ("2026-11-25", "day"))
        self.assertEqual(self.date_of("11/25/2026"), ("2026-11-25", "day"))
        self.assertEqual(self.date_of("03/04/2026"), ("", ""))
        self.assertEqual(self.date_of("03/04/2026", "dmy"), ("2026-04-03", "day"))
        self.assertEqual(self.date_of("03/04/2026", "mdy"), ("2026-03-04", "day"))
        self.assertEqual(self.date_of("03/03/2026"), ("2026-03-03", "day"))
        self.assertEqual(rl.read_dates(["03/04/2026", "25/04/2026"], date(2026, 12, 30), None)[0], ("2026-04-03", "day"))
        self.assertEqual(rl.read_dates(["03/04/2026", "25/04/2026", "04/25/2026"], date(2026, 12, 30), None)[0], ("", ""))
        for bad in ("2026-02-30", "last spring", "3 Foo 2026", "2026", "1762128000", "00/04/2026"):
            self.assertEqual(self.date_of(bad), ("", ""), bad)

    def test_every_age(self):
        for written in ("just now", "now", "today", "Today"):
            self.assertEqual(self.date_of(written), ("2026-12-30", "day"), written)
        for unit in ("m", "min", "mins", "minute", "minutes", "h", "hr", "hrs", "hour", "hours"):
            self.assertEqual(self.date_of(f"3 {unit} ago"), ("2026-12-30", "day"), unit)
        self.assertEqual(self.date_of("yesterday"), ("2026-12-29", "day"))
        for unit in ("d", "day", "days"):
            self.assertEqual(self.date_of(f"5 {unit} ago"), ("2026-12-25", "day"), unit)
        for unit in ("w", "wk", "wks", "week", "weeks"):
            self.assertEqual(self.date_of(f"2 {unit} ago"), ("2026-12-16", "week"), unit)
        for unit in ("mo", "mos", "month", "months"):
            self.assertEqual(self.date_of(f"13 {unit} ago"), ("2025-11", "month"), unit)
        for unit in ("y", "yr", "yrs", "year", "years"):
            self.assertEqual(self.date_of(f"2 {unit} ago"), ("2024", "year"), unit)
        for written in ("5d", "5d.", "5 D.", "5days", "5d. ago"):
            self.assertEqual(self.date_of(written), ("2026-12-25", "day"), written)
        for bad in ("5 moons ago", "a day ago", "5", "-5d", "3000y", "99999 mo", "5d from now"):
            self.assertEqual(self.date_of(bad), ("", ""), bad)

    def test_an_age_is_counted_back_from_the_day_seen(self):
        self.read("a.txt", post("One", date="5 days ago"), "--seen", "2026-11-10")
        self.read("b.txt", post("Two", date="5 days ago"), "--today", "2026-12-20")
        self.assertEqual([(r["date"], r["date_as_written"]) for r in self.rows()], [("2026-11-05", "5 days ago"), ("2026-12-15", "5 days ago")])

    def test_a_date_that_is_not_read_is_kept_and_counted(self):
        said = self.read("a.txt", post("One", date="last spring"))
        self.assertEqual((self.rows()[0]["date"], self.rows()[0]["date_as_written"], self.counts()["dates_not_read"]), ("", "last spring", 1))
        self.assertIn('1 date could not be read, such as "last spring"', said)

    def test_the_latest_day(self):
        for value, precision, day in (("2026-11-03", "day", "2026-11-03"), ("2026-11-03", "week", "2026-11-03"), ("2024-02", "month", "2024-02-29"), ("2026-12", "month", "2026-12-31"),
                                      ("2025", "year", "2025-12-31"), ("", "", "")):
            self.assertEqual(rl.latest_day(value, precision), day)

    def test_links(self):
        self.assertEqual(rl.read_link(LINK + "?share_id=abc#top"), LINK)
        for bad in (f"https://www.reddit.com/user/{USER_1}/", f"https://www.reddit.com/u/{USER_1}", "www.reddit.com/r/invented_x", "ftp://a.example/b", "javascript:x", "/r/invented_x/comments/1"):
            self.assertEqual(rl.read_link(bad), "", bad)
        self.read("a.txt", doc(post("T", link=LINK), comment("x", link=f"https://www.reddit.com/user/{USER_1}/")))
        self.assertEqual(self.counts()["links_dropped"], 1)
        self.assertNotIn("invented_user", self.everything())


class RawCopy(Folder):
    RAW = f"Sync woes\nu/{USER_1} \u2022 5d ago\nIt breaks every week.\nI asked  u/{USER_2} twice.\nReply\n{USER_2}\nSame here for me\nShare\n"
    SPLIT = doc(post("Sync woes", f"It breaks every week.\nI asked u/{USER_2} twice."), comment("Same here for me"))

    def test_a_split_by_cutting_passes(self):
        raw = self.write("raw.txt", self.RAW)
        self.read("a.txt", self.SPLIT, "--raw", raw, how="pasted")
        self.assertEqual(self.data()["files"][0]["raw"]["name"], "raw.txt")
        self.prepare()
        self.fill({})
        self.finalize()
        self.assertNotIn("invented_user", self.everything())
        self.assertNotIn("not checked against a raw copy", self.text(rl.RESULT_MD))

    def test_a_changed_word_and_another_order_are_refused(self):
        raw = self.write("raw.txt", self.RAW)
        err = self.refuse_read("a.txt", self.SPLIT.replace("every week", "each week"), "--raw", raw, how="pasted", lines=2)
        self.assertIn('block 1: "It breaks each week." is not in the raw copy', err)
        err = self.refuse_read("a.txt", doc(post("Sync woes", f"I asked u/{USER_2} twice.\nIt breaks every week.")), "--raw", raw, how="permitted", lines=2)
        self.assertIn("not behind the lines before it", err)
        self.assertIn("block 1, title", self.refuse_read("a.txt", post("Sync woe"), "--raw", raw, how="pasted", lines=2))
        self.assertFalse(os.path.exists(self.out))

    def test_up_to_ten_lines_are_named(self):
        raw = self.write("raw.txt", "T")
        err = self.refuse_read("a.txt", post("T", "\n".join(f"line {n}" for n in range(12))), "--raw", raw, how="pasted", lines=12)
        self.assertIn("and 2 more lines", err)

    def test_where_it_does_not_go(self):
        raw = self.write("raw.txt", self.RAW)
        self.assertIn("nothing to check a note against", self.refuse_read("a.txt", self.SPLIT, "--raw", raw))
        self.assertIn("is read as CSV", self.refuse_read("a.csv", sheet([["One", STUDIO, "x"]]), "--raw", raw, how="pasted"))

    def test_without_a_raw_copy_the_run_says_so(self):
        self.assertIn("Not checked against a raw copy", self.read("a.txt", self.SPLIT, how="pasted"))
        self.prepare()
        self.assertIn("a.txt (pasted) was not checked against a raw copy", self.text(rl.FOUND_MD))
        self.assertNotIn("Not checked", self.read("b.txt", self.SPLIT))


class HowAndFiles(Folder):
    def test_allowed_by(self):
        for how in ("pasted", "permitted"):
            self.assertIn("needs --allowed-by", self.refuse_read("a.txt", post("T"), "--allowed-by", " ", how=how))
        self.read("a.txt", post("T"))
        said = self.read("b.txt", post("U"), how="pasted")
        self.assertIn("asks developers, moderators, researchers and apps for approval before they reach Reddit data through its services", said)
        self.assertIn("asks people with commercial purposes to talk to Reddit.\nWhether a person may copy", said)
        self.assertIn(f"The call is the user's. Recorded: {OWNER}.", said)
        self.assertIn("our own posts", self.read("c.txt", post("V"), "--allowed-by", "our own posts", how="permitted"))

    def test_a_file_is_known_by_its_name(self):
        self.read("a.txt", doc(post("One"), comment("first")))
        self.assertIn("already has a file named a.txt", self.refuse_read("a.txt", post("Two")))
        self.read("a.txt", post("Two"), "--replace")
        self.assertEqual([r["title"] for r in self.rows()], ["Two"])

    def test_bad_files(self):
        self.assertIn("There is no file", self.refused("read", "--out", self.out, "--file", self.path("none.txt"), "--how", "notes"))
        limit = rl.MAX_FILE_BYTES
        self.addCleanup(setattr, rl, "MAX_FILE_BYTES", limit)
        rl.MAX_FILE_BYTES = 10
        self.assertIn("is larger than", self.refuse_read("a.txt", post("A long title")))
        self.assertIn("holds no post", self.refuse_read("b.txt", "\n\n"))

    def test_a_read_after_prepare_asks_for_prepare(self):
        self.read("a.txt", post("One"))
        self.prepare()
        self.assertIn("Run prepare again", self.read("b.txt", post("Two")))
        for command in ("check", "finalize"):
            self.assertIn("read or forgotten after the last prepare", self.refused(command, "--out", self.out))


# ---------------------------------------------------------------------------
# prepare
# ---------------------------------------------------------------------------

class TheSet(Folder):
    def test_ids_depend_on_the_community_the_title_and_the_text_only(self):
        self.read("a.txt", doc(post("Sync  woes", "One"), comment("Two words", date="5 days ago")))
        self.prepare()
        first = self.threads()[0]
        self.assertEqual(first["thread"], "t-" + rl.digest(STUDIO + "\nsync woes")[:10])
        self.assertEqual([i["id"] for i in first["items"]], ["i-" + rl.digest(first["thread"] + "\npost")[:10], "i-" + rl.digest(first["thread"] + "\ntwo words")[:10]])
        self.out = self.path("later")
        self.read("b.txt", doc(post("SYNC WOES", "Edited", community="Invented_Studio_Owners"), comment("new"), comment("two  words")))
        self.prepare()
        self.assertEqual(self.threads()[0]["thread"], first["thread"])
        self.assertEqual([i["id"] for i in self.threads()[0]["items"]][::2], [i["id"] for i in first["items"]])

    def test_a_comment_that_says_post_has_an_id_of_its_own(self):
        self.read("a.txt", doc(post("T"), comment("Post")))
        self.prepare()
        self.assertEqual(len({i["id"] for i in self.threads()[0]["items"]}), 2)

    def test_the_same_thread_from_two_files_and_the_same_comment_twice(self):
        self.read("a.txt", doc(post("T", "x"), comment("Same words"), comment("same  WORDS"), comment("other", who="A")))
        self.read("b.txt", doc(post("t", "x"), comment("Same words"), comment("new one")))
        said = self.prepare()
        self.assertEqual([[i["row"]["text"] for i in t["items"]] for t in self.threads()], [["x", "Same words", "other", "new one"]])
        self.assertIn("Folded: 2 comments and 1 post read again", said)
        self.assertIn("was read from a.txt and b.txt", self.text(rl.FOUND_MD))

    def test_a_post_read_twice(self):
        self.read("a.txt", post("T", "old text"))
        self.read("b.txt", post("T", "new text"))
        self.read("c.csv", sheet([["T", STUDIO, "a comment"]]))
        self.prepare()
        self.assertEqual([i["row"]["text"] for i in self.threads()[0]["items"]], ["new text", "a comment"])
        self.assertEqual((self.data()["set"]["counts"]["posts_again"], self.data()["set"]["counts"]["posts_with_another_text"]), (2, 1))

    def test_items_without_a_word(self):
        self.read("a.txt", doc(post("T"), comment("?.."), comment("ok"), "who: A"))
        self.prepare()
        self.assertEqual(self.data()["set"]["counts"]["without_words"], 2)
        self.assertEqual(len(self.threads()[0]["items"]), 2)

    def test_since_with_each_precision(self):
        ages = {"day": "2026-11-14", "day in": "2026-11-15", "week": "7 weeks ago", "week in": "6 weeks ago", "month": "2 months ago", "month in": "1 month ago",
                "year": "1 year ago", "year in": "0 years ago", "none": "someday"}
        self.read("a.txt", doc(*[post(t, date=d) for t, d in ages.items()]))
        said = self.prepare("--since", "2026-11-15")
        self.assertEqual(set(self.titles()), {"day in", "week in", "month in", "year in", "none"})
        self.assertIn("4 threads from before 2026-11-15 left out", said)

    def test_the_caps_and_their_order(self):
        self.read("a.txt", doc(post("no date"), post("old", date="2026-01-05"), post("month", date="1 month ago"), post("new", date="2026-12-01"),
                               comment("c1"), comment("c2"), comment("c3"), post("no date 2")))
        self.prepare()
        self.assertEqual(self.titles(), ["new", "month", "old", "no date", "no date 2"])
        said = self.prepare("--max-threads", "4", "--max-per-thread", "3")
        self.assertEqual(self.titles(), ["new", "month", "old", "no date"])
        self.assertEqual([i["row"]["title"] or i["row"]["text"] for i in self.threads()[0]["items"]], ["new", "c1", "c2"])
        self.assertIn("1 thread left out by the cap of 4 threads", said)
        self.assertIn("1 comment left out by the cap of 3 items a thread", said)
        for option in ("--max-threads", "--max-per-thread"):
            for value in ("0", "501"):
                self.assertIn("outside 1 to 500", self.refused("prepare", "--out", self.out, option, value))
            self.assertIn("invalid int value", self.refused("prepare", "--out", self.out, option, "x"))

    def test_nothing_to_prepare(self):
        self.assertIn("holds no run", self.refused("prepare", "--out", self.path("none")))
        self.read("a.txt", post("T", date="2026-01-01"))
        self.assertIn("Nothing is left to code", self.refused("prepare", "--out", self.out, "--since", "2026-02-01"))
        self.read("a.txt", doc(post("T", "[deleted]")), "--replace")
        self.assertIn("nothing is left", self.refused("prepare", "--out", self.out))

    def test_names_are_counted_as_words_with_their_spellings(self):
        self.read("a.txt", doc(post("Fernbook or not", "words"), comment("FERNBOOK, yes"), comment("Fernbooks no"), comment("fern book is fine"),
                               post("Other", "Tidewell here", community=YOGA), comment("the joe\u2019s gym plan")))
        said = self.prepare("--own", "Fernbook", "--rival", "Tidewell", "--rival", "Marlpit", "--topic", "Joe's gym", "--spelling", "Fernbook=fern book")
        found = {n["name"]: (n["role"], n["items"], n["threads"], n["communities"]) for n in self.data()["set"]["names"]}
        self.assertEqual(found, {"Fernbook": ("own", 3, 1, 1), "Tidewell": ("rival", 1, 1, 1), "Marlpit": ("rival", 0, 0, 0), "Joe's gym": ("topic", 1, 1, 1)})
        self.assertIn("Fernbook (own, also fern book) in 3 items", said)
        self.assertIn("Names used: none", self.prepare())

    def test_every_limit_on_names(self):
        self.read("a.txt", post("T"))

        def refused(*more) -> str:
            return self.refused("prepare", "--out", self.out, *more)
        self.assertIn("1 is the most", refused("--own", "Fernbook", "--own", "Marlpit"))
        self.assertIn("5 is the most", refused(*[x for n in range(6) for x in ("--rival", f"R{n}")]))
        self.assertIn("10 is the most", refused(*[x for n in range(11) for x in ("--topic", f"T{n}")]))
        self.assertIn("given twice", refused("--own", "Fernbook", "--rival", "FERNBOOK"))
        self.assertIn("given twice", refused("--own", "Fernbook", "--spelling", "Fernbook=fernbook"))
        for bad in ("x" * 41, "-Fernbook", "Fern/book", ""):
            self.assertIn("is no name this tool takes", refused(f"--own={bad}"))
        self.prepare("--own", "x" * 40, "--topic", "A&B. o'c-d 2")
        self.assertIn("LABEL that is given", refused("--spelling", "Fernbook=fern book"))
        self.assertIn("LABEL=TEXT", refused("--own", "Fernbook", "--spelling", "Fernbook"))
        self.assertIn("more than 5 other spellings", refused("--own", "Fernbook", *[x for n in range(6) for x in ("--spelling", f"Fernbook=F{n}")]))

    def test_the_same_text_in_two_threads(self):
        self.read("a.txt", doc(post("One"), comment(SYNC), comment("short text"), post("Two", SYNC.upper()), comment("short text")))
        self.prepare()
        self.assertEqual(self.data()["set"]["same_text"], [{"a": self.item(SYNC), "b": self.item(SYNC.upper())}])
        self.assertIn("have the same text and stand in two threads", self.text(rl.FOUND_MD))

    def test_lines_worth_a_look(self):
        self.read("a.txt", doc(post("Sync", "Plain words.\nIs it me?"), comment("We switched last year"), comment("I recommended it"), comment("nothing here")))
        self.prepare()
        found = self.text(rl.FOUND_MD).split("## Lines worth a look")[1]
        self.assertIn(f"- {self.item('Is it me')}: Is it me?", found)
        self.assertIn("We switched last year", found)
        self.assertNotIn("recommended", found)

    def test_contact_details_are_left_out_of_what_is_printed(self):
        said = self.read("a.txt", doc(post("Call +1 555 010 7788?", "Mail help@fernbook.example?"), comment("dated 2026-11-03 or 03.11.2026?")))
        said += self.prepare()
        printed = said + self.text(rl.FOUND_MD) + self.text("threads/invented_studio_owners.txt")
        self.assertNotIn("help@fernbook.example", printed)
        self.assertNotIn("7788", printed)
        self.assertIn("[address left out]", printed)
        self.assertIn("[number left out]", printed)
        self.assertIn("dated 2026-11-03 or 03.11.2026?", self.text(rl.FOUND_MD))
        self.assertIn(f"1 item holds an email address or a phone number: {self.item('Mail')}", self.text(rl.FOUND_MD))
        self.assertEqual(self.rows()[0]["text"], "Mail help@fernbook.example?")

    def test_the_file_the_agent_reads(self):
        self.read("a.txt", doc(post("Sync woes", "It breaks each and every week", who="OP", date="2026-11-03"), comment("Same", who="B")), how="pasted")
        self.read("b.txt", doc(post("Sync woes", "It breaks each and every week"), comment("they all say it does not work")))
        self.prepare()
        thread = self.threads()[0]
        ids = [i["id"] for i in thread["items"]]
        self.assertEqual(self.text("threads/invented_studio_owners.txt"), "\n".join([
            f"=== thread 1 of 1 | {thread['thread']} | {STUDIO} | 2026-11-03 | 3 items | pasted and notes ===", "",
            f"--- post | {ids[0]} | OP | 2026-11-03 ---", "[title]", "Sync woes", "[text]", "It breaks each and every week", "",
            f"--- comment 1 | {ids[1]} | B | no date | short ---", "Same", "", f"--- comment 2 | {ids[2]} | no date | note ---", "they all say it does not work", ""]))

    def test_what_stands_first(self):
        self.read("a.txt", doc(post("One", date="2 weeks ago"), comment("x", date="someday")), how="pasted")
        self.read("b.txt", post("Two", plan="Small"), "--keep", "plan", "--note", "from the phone")
        self.prepare()
        found = self.text(rl.FOUND_MD)
        for words in (f"The user's reason for using it, in their own words, which this tool cannot check: {OWNER}",
                      "b.txt holds notes. Its quotes are the note taker's words", "so its items and voices are counts of note lines.", "1 date is an age counted back from 2026-12-30", "1 date could not be read",
                      "2 threads in the set. Below 20", "Note on b.txt: from the phone", "- plan: Small (1).", "| r/invented_studio_owners | threads/invented_studio_owners.txt | 2 | 3 |"):
            self.assertIn(words, found)

    def test_a_community_that_is_no_longer_in_the_set_leaves_no_file(self):
        self.read("a.txt", doc(post("One", date="2026-12-01"), post("Two", community=YOGA, date="2026-01-01")))
        self.prepare()
        self.prepare("--since", "2026-06-01")
        self.assertEqual(os.listdir(self.path("out", "threads")), ["invented_studio_owners.txt"])


# ---------------------------------------------------------------------------
# carrying over
# ---------------------------------------------------------------------------

class CarryingOver(Folder):
    FIRST = doc(post("One", "Bookings never show up here"), comment("I pay far too much"), comment("I pay far too much, really"), post("Two", "off we go", community=YOGA))

    def first_run(self) -> str:
        """A coded and counted run. Returns its folder."""
        self.read("a.txt", self.FIRST)
        self.prepare("--own", "Fernbook")
        self.fill({"never show": [point("problem", "Calendar sync", "never show up here")], "pay far too much": [point("complaint", "Price", "far too much", "Fernbook")]},
                  others=["Spreadsheets"], skip={"Two": "off topic"}, same={"too much, really": "pay far too much"}, audience="Owners of small studios", notes="Mine", ask=["Why?"],
                  moves=[{"move": "Mend it", "kind": "fix", "why": "It breaks", "rests_on": ["problem / Calendar sync"], "first_step": "Ask"}])
        self.finalize()
        return self.out

    def later(self, content: str, previous: str, *more) -> str:
        self.out = self.path("out2")
        self.read("b.txt", content)
        return self.prepare("--previous", previous, *more)

    def save(self, coding: dict) -> None:
        with open(os.path.join(self.out, rl.CODING_FILE), "w", encoding="utf-8") as f:
            json.dump(coding, f)

    def sums(self) -> dict:
        rows = {r["community"]: {k: int(v) for k, v in r.items() if k != "community"} for r in self.sheet(rl.SINCE_CSV)}
        for r in rows.values():
            self.assertEqual(r["items_now"], r["items_carried_over"] + r["items_new"] + r["items_to_code_again"])
            self.assertEqual(r["items_last"], r["items_carried_over"] + r["items_to_code_again"] + r["items_gone"])
            self.assertEqual(r["threads_now"], r["threads_in_both"] + r["threads_new"])
            self.assertEqual(r["threads_last"], r["threads_in_both"] + r["threads_gone"])
        for key in next(iter(rows.values())):
            self.assertEqual(rows["all"][key], sum(r[key] for name, r in rows.items() if name != "all"))
        return rows

    def test_within_a_folder(self):
        self.first_run()
        before = self.coding()
        self.read("c.txt", post("Three", "something new"))
        said = self.prepare("--own", "Fernbook")
        after = self.coding()
        self.assertIn("4 items already coded or skipped, carried over. 1 still to code", said)
        self.assertEqual(self.json("03_coding.old-1.json"), before)
        for field in ("audience", "themes", "others", "moves", "ask", "notes"):
            self.assertEqual(after[field], before[field])
        self.assertEqual({t["thread"]: t for t in after["threads"] if t["thread"] != self.thread("Three")}, {t["thread"]: t for t in before["threads"]})
        self.assertFalse(os.path.exists(os.path.join(self.out, rl.THEMES_CSV)))
        self.prepare("--own", "Fernbook")
        self.assertTrue(os.path.exists(os.path.join(self.out, "03_coding.old-2.json")))
        self.assertIn("The last prepare had Fernbook", self.prepare())

    def test_a_later_run(self):
        previous = self.first_run()
        self.later(self.FIRST + "---\nmore words here\n---\n" + post("Three", "something new", community=GYMS), previous, "--own", "Fernbook")
        coding = self.coding()
        self.assertEqual((coding["audience"], coding["moves"], coding["ask"], coding["notes"], coding["others"]), ("Owners of small studios", [], [], "", ["Spreadsheets"]))
        self.assertEqual([t["skip"] for t in coding["threads"]], ["", "off topic", ""])
        self.assertEqual(coding["threads"][0]["items"][0]["points"][0]["quote"], "never show up here")
        rows = self.sums()
        self.assertEqual(rows["all"], {"threads_last": 2, "threads_now": 3, "threads_in_both": 2, "threads_new": 1, "threads_gone": 0, "items_last": 4, "items_now": 6,
                                       "items_carried_over": 4, "items_new": 2, "items_to_code_again": 0, "items_gone": 0})
        self.assertEqual(rows[GYMS]["threads_new"], 1)

    def test_what_has_to_be_coded_again_and_what_is_gone(self):
        previous = self.first_run()
        coding = self.coding()
        coding["threads"][0]["items"][0].update(points=[], nothing="")
        self.save(coding)
        self.later(doc(post("One", "Bookings never show up here"), comment("I pay far too much, really")), previous, "--own", "Fernbook")
        found = self.text(rl.FOUND_MD)
        self.assertIn("has to be coded again: it was never coded last time", found)
        self.assertRegex(found, r"has to be coded again: it repeated i-[0-9a-f]{10}, and that item is no longer in the set")
        self.assertIn(f"in {YOGA} is gone. Its title is in the earlier folder. If it is gone because it was deleted on Reddit, run `forget --thread` on the earlier folder too.", found)
        rows = self.sums()
        self.assertEqual((rows["all"]["items_to_code_again"], rows["all"]["items_gone"], rows[YOGA]["threads_gone"]), (2, 2, 1))

    def test_a_thread_that_the_files_still_hold_is_not_called_gone_for_good(self):
        previous = self.first_run()
        self.later(self.FIRST, previous, "--max-threads", "1", "--own", "Fernbook")
        self.assertIn("The files still hold it, and --since or the cap left it out", self.text(rl.FOUND_MD))

    def test_an_earlier_folder_without_its_coding(self):
        previous = self.first_run()
        os.remove(os.path.join(previous, rl.CODING_FILE))
        self.assertIn("The earlier folder has no coding file", self.later(self.FIRST, previous))
        self.assertIn("the coding file of the earlier folder is gone", self.text(rl.FOUND_MD))
        self.assertEqual(self.sums()["all"]["items_to_code_again"], 4)

    def test_an_earlier_folder_with_forgotten_texts(self):
        previous = self.first_run()
        self.ok("forget", "--out", previous, "--all-text")
        said = self.later(self.FIRST, previous, "--own", "Fernbook")
        self.assertIn("The texts of the earlier folder were forgotten on 2026-12-30, so it gives counts and no coding", said)
        self.assertEqual(self.sums()["all"]["threads_in_both"], 2)
        self.fill({"never show": [point("problem", "Calendar sync", "never show up here")]})
        self.finalize()
        rows = {(r["kind"], r["theme"]): r for r in self.sheet(rl.CHANGES_CSV)}
        self.assertEqual((rows["problem", "Calendar sync"]["threads_last"], rows["complaint", "Price"]["threads_last"], rows["complaint", "Price"]["threads_now"]), ("1", "1", "0"))

    def test_a_thread_forgotten_in_the_earlier_folder_is_named(self):
        previous = self.first_run()
        thread = self.thread("One")
        self.ok("forget", "--out", previous, "--thread", thread)
        self.later(self.FIRST, previous)
        self.assertIn(f"{thread} was forgotten in the earlier folder", self.text(rl.FOUND_MD))
        self.assertEqual(self.sums()["all"]["threads_last"], 1)

    def test_bad_earlier_folders(self):
        self.read("a.txt", self.FIRST)
        self.assertIn("never prepared", self.refused("prepare", "--out", self.path("out3"), "--previous", self.out) if self.copy_run("out3") else "")
        self.assertIn("folder of this run", self.refused("prepare", "--out", self.out, "--previous", self.out))
        self.assertIn("holds no run", self.refused("prepare", "--out", self.out, "--previous", self.path("none")))

    def copy_run(self, name: str) -> bool:
        shutil.copytree(self.out, self.path(name))
        return True

    def test_changes(self):
        previous = self.first_run()
        self.later(self.FIRST + "---\n" + post("Three", "Bookings never show up there") + "\n---\nIt costs far too much now", previous, "--own", "Fernbook")
        coding = self.coding()
        coding["themes"][0]["theme"] = "calendar  SYNC"
        coding["threads"][-1]["items"][0]["points"] = [point("problem", "Calendar Sync", "never show up there")]
        coding["threads"][-1]["items"][1]["points"] = [point("complaint", "Price", "far too much now", "Fernbook")]
        self.save(coding)
        self.finalize()
        rows = {r["kind"]: list(r.values())[2:] for r in self.sheet(rl.CHANGES_CSV)}
        self.assertEqual(rows, {"problem": ["1", "2", "1", "1", "2", "1"], "complaint": ["1", "2", "1", "1", "2", "1"]})
        self.assertEqual([r["new"] for r in self.sheet(rl.THREADS_CSV)], ["no", "no", "yes"])
        self.assertIn("## What changed since last time", self.text(rl.RESULT_MD))

    def test_changes_without_the_counts_of_last_time(self):
        previous = self.first_run()
        os.remove(os.path.join(previous, rl.THEMES_CSV))
        self.later(self.FIRST, previous, "--own", "Fernbook")
        self.finalize()
        self.assertEqual([(r["threads_last"], r["items_last"], r["threads_now"]) for r in self.sheet(rl.CHANGES_CSV)], [("", "", "1")] * 2)
        self.assertTrue(any("has no themes.csv" in c for c in self.json(rl.RESULT_FILE)["cautions"]))


# ---------------------------------------------------------------------------
# check and finalize
# ---------------------------------------------------------------------------

class Coded(Folder):
    """A small set, coded without a problem."""
    CONTENT = doc(
        post("Sync woes with Fernbook", f"Hello all. {SYNC}. It\u2019s   \u201cvery odd\u201d and\nI want it mended soon.", who="OP", date="2026-12-01", link=LINK),
        comment("Just get Tidewell and be done with it", who="A"), comment(f"Thanks u/{USER_1}, I will do that", who="OP"), comment("Write to help@fernbook.example or 555 010 7788 today"),
        comment("Too dear"), post("What does it cost", "How much is the small plan", community=YOGA), comment("Just get Tidewell and be done with it", who="B"))
    HELLO = "Hello all"

    def setUp(self):
        super().setUp()
        self.read("a.txt", self.CONTENT)
        self.prepare("--own", "Fernbook", "--rival", "Tidewell", "--topic", "small plan")
        self.good = self.fill({self.HELLO: [point("complaint", "Calendar sync", "breaks every other week", "Fernbook")],
                               "How much": [point("question", "Price", "How much is the small plan", "small plan")]}, others=["Spreadsheets"])

    def point(self) -> dict:
        return self.good["threads"][0]["items"][0]["points"][0]

    def with_quote(self, quote: str, *more_points) -> None:
        self.point()["quote"] = quote
        self.good["threads"][0]["items"][0]["points"][1:] = list(more_points)
        self.save(self.good)

    def finds(self, *words, command: str = "finalize", count: int = 1) -> str:
        """The coding as it is now is refused with these words, and nothing is written."""
        self.save(self.good)
        err = self.problems(command=command)
        for w in words:
            self.assertIn(w, err)
        self.assertIn(f". {rl.many(count, 'problem')}:", err)
        self.assertFalse(os.path.exists(os.path.join(self.out, rl.RESULT_FILE)))
        return err


class TheFile(Coded):
    def test_it_is_accepted(self):
        self.finalize()
        self.assertIn("No problem", self.ok("check", "--out", self.out))

    def test_another_fingerprint_and_a_changed_run(self):
        self.good["run"]["fingerprint"] = "0" * 16
        self.finds("the fingerprint is not the one of the prepared set")
        self.good = self.fill({})
        self.good["run"]["made"] = "2026-01-01"
        self.finds("`run` was changed")

    def test_fields_of_the_file(self):
        for field in rl.TOP_FIELDS:
            coding = self.fill({})
            self.good = {k: v for k, v in coding.items() if k != field}
            self.finds(f"the field `{field}` is missing", count=1)
        self.good = {**self.fill({}), "mood": ""}
        self.finds("`mood` is no field of the file")

    def test_fields_of_a_thread_and_of_an_item(self):
        for field in ("skip", "items"):
            self.good = self.fill({})
            del self.good["threads"][1][field]
            self.finds(f"the field `{field}` is missing", self.thread("cost"))
        for field in ("points", "nothing", "same_as"):
            self.good = self.fill({}, skip={"cost": "off topic"})
            del self.good["threads"][1]["items"][0][field]
            self.finds(f"the field `{field}` is missing", self.item("How much"))
        self.good = self.fill({})
        self.good["threads"][0]["mood"] = self.good["threads"][0]["items"][0]["mood"] = ""
        self.finds("`mood` is no field of a thread", "`mood` is no field of an item", count=2)

    def test_threads_and_items_that_are_missing_unknown_or_there_twice(self):
        first, second = self.good["threads"]
        self.good["threads"] = [first]
        self.finds(f"{YOGA}, {second['thread']}: it is missing")
        self.good["threads"] = [first, second, second]
        self.finds("it is there twice")
        self.good["threads"] = [first, second, {**second, "thread": "t-0000000000"}]
        self.finds('has the thread "t-0000000000", which is no thread of this set')
        self.good["threads"] = [first, {k: v for k, v in second.items() if k != "thread"}]
        self.finds("entry 2: the field `thread` is missing")
        items = second["items"]
        for changed, words in ((items[:1], "it is missing"), (items + items[:1], "it is there twice"), (items + [{**items[0], "id": "i-0000000000"}], "is no item of this thread"),
                               ([items[0], {k: v for k, v in items[1].items() if k != "id"}], "entry 2: the field `id` is missing")):
            self.good["threads"] = [first, {**second, "items": changed}]
            self.finds(words)

    def test_wrong_types_do_not_break_it(self):
        for field, value in (("themes", "x"), ("others", [1]), ("threads", {}), ("moves", 3), ("ask", "x"), ("notes", 1)):
            self.good = {**self.fill({}), field: value}
            self.save(self.good)
            self.assertIn(f"`{field}` must be", self.problems())
        self.good = self.fill({})
        self.good["threads"][0]["items"][0].update(points=["x"], nothing="")
        self.save(self.good)
        self.assertIn("`points` must be a list", self.problems())

    def test_a_file_that_is_no_json(self):
        self.write("out/" + rl.CODING_FILE, "{")
        self.assertIn("not valid JSON", self.refused("check", "--out", self.out))
        self.write("out/" + rl.CODING_FILE, "[]")
        self.assertIn("is not the file that prepare wrote", self.refused("finalize", "--out", self.out))

    def test_skip(self):
        self.good["threads"][0]["skip"] = "boring"
        for entry in self.good["threads"][0]["items"]:
            entry.update(points=[], nothing="")
        self.finds('`skip` is "boring"')
        for entry in ({"nothing": "no detail"}, {"same_as": "x"}, {"points": [point("problem", "Price", "How much is the small plan")]}):
            self.good = self.fill({}, skip={"cost": "off topic"})
            self.good["threads"][1]["items"][0].update(entry)
            self.save(self.good)
            self.assertIn("its thread has a `skip`, so it takes no point", self.problems())

    def test_not_coded_yet(self):
        self.good["threads"][0]["items"][1]["nothing"] = ""
        self.finds("it is not coded yet")
        self.assertIn("4 of 5 items coded", self.ok("check", "--out", self.out))
        self.assertFalse(os.path.exists(os.path.join(self.out, rl.RESULT_FILE)))

    def test_points_and_nothing_and_a_wrong_nothing(self):
        self.good["threads"][0]["items"][0]["nothing"] = "no detail"
        self.finds("it has points and `nothing`")
        self.good = self.fill({})
        self.good["threads"][0]["items"][0]["nothing"] = "dull"
        self.finds('`nothing` is "dull"')

    def test_same_as(self):
        entry = self.good["threads"][0]["items"][1]
        entry["same_as"] = self.item(self.HELLO)
        self.finds("it has `same_as` and something else")
        entry.update(nothing="", same_as=entry["id"])
        self.finds("which is the item itself")
        entry["same_as"] = "i-0000000000"
        self.finds("which is no item of this set")
        entry["same_as"] = self.good["threads"][0]["items"][2]["id"]
        self.good["threads"][0]["items"][2].update(nothing="", same_as=self.item(self.HELLO))
        self.finds("which has `same_as` itself")
        self.good = self.fill({}, skip={"cost": "other"}, same={"Just get": "How much"})
        self.finds("which stands in a skipped thread")
        self.good = self.fill({}, same={"Just get": "How much"})
        self.finalize()

    def test_themes(self):
        def themes(*labels, about="x") -> None:
            self.good = self.fill({}, themes=())
            self.good["themes"] = [{"theme": t, "about": about} for t in labels]
        themes(*[f"T{n}" for n in range(31)])
        self.finds("it has 31 themes, and 30 is the most")
        for labels, words in (([""], "`theme` is empty"), (["x" * 41], "41 characters"), (["A", "a"], "stands twice"), (["A / B"], '" / "'), (["Not said"], "keeps the label"),
                              (["not named"], "keeps the label")):
            themes(*labels)
            self.finds(words)
        themes("A", about="")
        self.finds("`about` is empty. Say in one line")
        themes("A", about="x" * 201)
        self.finds("201 characters")
        self.good["themes"] = [{"theme": "A", "about": "x", "mood": ""}]
        self.finds("`mood` is no field of a theme")

    def test_others(self):
        for others, words in (([""], "it is empty"), (["A", "a"], "stands there twice"), (["fernbook"], "is a watched name")):
            self.good = self.fill({}, others=others)
            self.finds(words)

    def test_all_problems_at_once(self):
        self.good["others"] = [""]
        self.point()["kind"] = "mood"
        self.good["threads"][1]["items"][0]["points"][0]["theme"] = "Nowhere"
        self.good["threads"][1]["items"][1]["nothing"] = ""
        err = self.finds("entry 1 of `others`", '`kind` is "mood"', 'the theme "Nowhere" is not in `themes`', "not coded yet", count=4)
        self.assertIn(f"{STUDIO}, {self.thread('Sync')}, {self.item(self.HELLO)}, point 1", err)

    def test_check_of_one_community(self):
        self.point()["kind"] = "mood"
        self.save(self.good)
        self.ok("check", "--out", self.out, "--community", "INVENTED_yoga_teachers")
        self.assertIn('`kind` is "mood"', self.problems("--community", STUDIO, command="check"))
        self.assertIn("is not in this set", self.refused("check", "--out", self.out, "--community", GYMS))


class Points(Coded):
    def test_what_a_point_needs(self):
        for change, words in (({"kind": "mood"}, '`kind` is "mood"'), ({"theme": "Nowhere"}, "is not in `themes`"), ({"theme": "not said"}, "keeps for itself"),
                              ({"about": ""}, "`about` is empty. A complaint says what it speaks of"), ({"about": None}, "`about` is empty"),
                              ({"about": "Marlpit"}, "which is neither a watched name (Fernbook, Tidewell, small plan) nor in `others`"), ({"mood": 1}, "`mood` is no field of a point"),
                              ({"pick": "yes"}, "`pick` must be true or false"), ({"quote": ""}, "`quote` is empty"), ({"kind": "problem", "theme": ""}, "A problem needs one"),
                              ({"kind": "wish", "theme": None}, "A wish needs one"), ({"kind": "question", "theme": ""}, "A question needs one")):
            before = dict(self.point())
            self.point().update(change)
            self.finds(words)
            self.good["threads"][0]["items"][0]["points"][0] = before
        for field in ("theme", "about", "quote"):
            before = dict(self.point())
            del self.point()[field]
            self.finds(f"the field `{field}` is missing")
            self.good["threads"][0]["items"][0]["points"][0] = before

    def test_what_may_be_empty(self):
        for kind in ("praise", "complaint", "advice"):
            self.point().update(kind=kind, theme="", about="spreadsheets")
            self.save(self.good)
            self.finalize()
            row = self.sheet(rl.POINTS_CSV)[0]
            self.assertEqual((row["theme"], row["about"]), ("not said", "Spreadsheets"))
        for kind in ("problem", "question", "wish"):
            self.point().update(kind=kind, theme="price", about="")
            self.save(self.good)
            self.finalize()

    def test_how_a_quote_is_looked_up(self):
        for typed, stored in (("BREAKS   every\nother week", "breaks every other week"), ('it\'s "very odd" and i want', "It\u2019s   \u201cvery odd\u201d and\nI want"),
                              ("Sync woes with", "Sync woes with")):
            self.with_quote(typed)
            self.finalize()
            row = self.sheet(rl.POINTS_CSV)[0]
            self.assertEqual((row["quote"], row["where"]), (stored, "title" if "woes" in stored else "text"))

    def test_quotes_that_are_refused(self):
        for quote, words in (("The sync with my calendar", 'parts at word 5: the quote has "calendar" and the item has "work"'), ("breaks every other wee", "does not hold"),
                             ("Sync woes with Fernbook Hello all", "ends before word 5"), ("entirely other words", "No passage of the item begins like it"),
                             ("every week", "does not hold"), ("other week", "3 is the least unless")):
            self.with_quote(quote)
            self.finds(words)

    def test_a_short_part_may_be_quoted_whole(self):
        entry = self.good["threads"][0]["items"][4]
        entry.update(nothing="", points=[point("complaint", "Price", "too dear", "Fernbook")])
        self.save(self.good)
        self.finalize()

    def test_a_quote_that_is_too_long(self):
        self.read("b.txt", doc(post("Long"), comment("word " * 40)))
        self.prepare("--own", "Fernbook")
        for n, right in ((30, True), (31, False)):
            self.good = self.fill({"word word": [point("problem", "Price", " ".join(["word"] * n))]})
            if right:
                self.finalize()
                self.prepare("--own", "Fernbook")
            else:
                self.finds("has 31 words, and 30 is the most")

    def test_users_and_contact_details_cannot_be_quoted(self):
        for item, quote, words in ((2, "thanks [user], I will", "the place of a user name"), (3, "Write to help@fernbook.example or", "an email address"),
                                   (3, "or 555 010", "7 or more digits"), (3, "write to help", "an email address")):
            self.good = self.fill({})
            self.good["threads"][0]["items"][item].update(nothing="", points=[point("problem", "Price", quote)])
            self.finds(words)

    def test_one_passage_is_one_point(self):
        again = point("problem", "calendar sync", "Breaks every other week")
        self.with_quote("breaks every other week", again)
        self.finds("stands twice in this item with the same theme")
        self.with_quote("breaks every other week", {**again, "theme": "Price"})
        self.finalize()

    def test_voice(self):
        self.read("b.txt", doc(post("Copied"), comment("a passage by hand")), how="pasted")
        self.prepare("--own", "Fernbook")
        self.fill({"by hand": [point("problem", "Price", "a passage by hand")], self.HELLO: [point("problem", "Price", "breaks every other week")]})
        self.finalize()
        self.assertEqual([r["voice"] for r in self.sheet(rl.POINTS_CSV)], ["note", "writer"])
        self.assertIn("a note, not the writer's words", self.text(rl.RESULT_MD))


class Moves(Coded):
    def move(self, **change) -> dict:
        return {"move": "Mend the sync", "kind": "fix", "why": "It breaks for 1 of 2 threads", "rests_on": ["complaint / Calendar sync"], "first_step": "Call 3 people", **change}

    def moves(self, *moves) -> None:
        self.good["moves"] = list(moves)
        self.save(self.good)

    def test_what_a_move_may_rest_on(self):
        for rests in (["complaint / calendar sync"], ["complaint / Calendar sync / Fernbook"], ["Fernbook"], [STUDIO], "Fernbook", ["Spreadsheets", "fernbook"], ["R/INVENTED_studio_owners"]):
            self.moves(self.move(rests_on=rests))
            self.finalize()
        for rests in (["Q1"], ["praise / Price"], ["complaint / Nowhere"], ["complaint / Price / Fernbook"], ["complaint / Calendar sync / Marlpit"], ["Marlpit"], [GYMS], ["Z9"]):
            self.moves(self.move(rests_on=rests, why="x"))
            self.assertIn("which does not exist", self.problems())

    def test_what_is_refused(self):
        for change, words in (({"move": ""}, "`move` is empty"), ({"why": ""}, "`why` is empty"), ({"first_step": ""}, "`first_step` is empty"), ({"kind": "post"}, '`kind` is "post"'),
                              ({"rests_on": []}, "it has no `rests_on`"), ({"mood": 1}, "`mood` is no field of a move"), ({"why": "It breaks for 40%"}, "holds the figure 40"),
                              ({"move": "Mend 7 things"}, "`move` holds the figure 7"), ({"why": 'They say "it never works at all"'}, "no stored item of the set holds it")):
            self.moves(self.move(**change))
            self.assertIn(words, self.problems())
            self.assertIn(". 1 problem:", self.problems())
        self.moves(*[self.move()] * 11)
        self.assertIn("it has 11 moves, and 10 is the most", self.problems())

    def test_what_is_not_tested(self):
        self.moves(self.move(move="Mend it in the 2nd week, B2B too", why='Forty say "breaks every other week," and "very odd"', first_step="Ask 99 people"))
        self.finalize()
        self.prepare("--own", "Fernbook 365")
        self.good = self.fill({self.HELLO: [point("complaint", "Top 10 lists", "breaks every other week", "Fernbook 365")]}, themes=["Top 10 lists"])
        self.moves(self.move(why="Fernbook 365 fails at Top 10 lists", rests_on=["complaint / Top 10 lists"]))
        self.finalize()

    def test_figures_wait_until_everything_is_coded(self):
        self.good["threads"][1]["items"][1]["nothing"] = ""
        self.moves(self.move(why="It breaks for 40%", rests_on=["Q1", "Fernbook"]))
        self.assertIn(rl.MOVES_LATER, self.ok("check", "--out", self.out))
        err = self.problems()
        self.assertNotIn("figure 40", err)
        self.assertIn(rl.MOVES_LATER, err)


# ---------------------------------------------------------------------------
# the counting
# ---------------------------------------------------------------------------

class Counting(Folder):
    def many_threads(self, n: int, with_point: int, community=lambda n: STUDIO, kind: str = "problem", theme: str = "Price", about: str = "", names=()) -> dict:
        """n threads of one post, of which the first ones carry a point."""
        self.read("a.txt", doc(*[post(f"Thread {i:03}", f"Text {i:03} costs too much", community=community(i)) for i in range(n)]), "--replace")
        self.prepare(*names)
        self.fill({f"Text {i:03}": [point(kind, theme, "costs too much", about)] for i in range(with_point)}, others=["Spreadsheets"])
        return self.counted()

    def codes(self, *args, **more) -> list:
        return [f["code"] for f in self.many_threads(*args, **more)["findings"]]

    def test_an_item_counts_once_and_voices(self):
        self.read("a.txt", doc(post("One", "It costs too much. Far too dear for me.", who="OP"), comment("again it costs too much", who="OP"), comment("costs too much here", who="A"),
                               comment("no label but costs too much"), comment("none here and costs too much"), post("Two", "costs too much there", who="OP", community=YOGA)))
        self.prepare()
        price = [point("problem", "Price", "costs too much")]
        self.fill({"Far too dear": price + [point("problem", "Price", "Far too dear")], "again it": price, "much here": price, "no label": price, "none here": price, "much there": price})
        row = self.counted()["themes"][0]
        self.assertEqual({k: row[k] for k in ("items", "threads", "communities", "voices", "of_threads", "share")},
                         {"items": 6, "threads": 2, "communities": 2, "voices": 5, "of_threads": 2, "share": None})

    def test_the_share_and_its_rounding(self):
        self.assertIsNone(self.many_threads(19, 5)["themes"][0]["share"])
        self.assertEqual(self.many_threads(20, 5)["themes"][0]["share"], 25)
        self.assertEqual(self.many_threads(40, 5)["themes"][0]["share"], 13)       # 12.5 goes up
        self.assertEqual(self.many_threads(24, 1)["themes"][0]["share"], 4)        # 4.17 goes down

    def test_a_skipped_thread_and_a_repeated_item_are_not_counted(self):
        self.read("a.txt", doc(post("One", "costs too much"), comment("it costs too much"), post("Two", "off we go"), comment("more of it")))
        self.prepare()
        self.fill({"costs too much": [point("problem", "Price", "costs too much")]}, skip={"Two": "off topic"}, same={"it costs": "costs too much"})
        counts = self.counted()["counts"]
        self.assertEqual({k: counts[k] for k in ("threads", "skipped_threads", "coded_threads", "items", "repeated_items", "coded_items", "items_with_points")},
                         {"threads": 2, "skipped_threads": 1, "coded_threads": 1, "items": 2, "repeated_items": 1, "coded_items": 1, "items_with_points": 1})
        self.assertEqual([(r["thread"] == self.thread("Two"), r["skip"], r["coded_items"]) for r in self.sheet(rl.THREADS_CSV)], [(False, "", "1"), (True, "off topic", "0")])

    def test_by_name_and_by_community(self):
        self.read("a.txt", doc(post("One", "Tidewell costs too much and is slow"), comment("Tidewell is slow too"), post("Two", "I like it a lot", community=YOGA)))
        self.prepare("--own", "Fernbook", "--rival", "Tidewell")
        self.fill({"and is slow": [point("complaint", "Price", "costs too much", "Tidewell"), point("complaint", "", "and is slow", "Tidewell")],
                   "slow too": [point("complaint", "", "is slow too", "Tidewell")], "like it": [point("praise", "", "I like it", "Spreadsheets")]}, others=["Spreadsheets"])
        self.finalize()
        self.assertEqual([tuple(r.values()) for r in self.sheet(rl.NAMES_CSV)], [
            ("Fernbook", "own", "named", "", "0", "0", "0"), ("Tidewell", "rival", "named", "", "2", "1", "1"), ("Tidewell", "rival", "complaint", "", "2", "1", "1"),
            ("Tidewell", "rival", "complaint", "not said", "2", "1", "1"), ("Tidewell", "rival", "complaint", "Price", "1", "1", "1"),
            ("Spreadsheets", "other", "praise", "", "1", "1", "1"), ("Spreadsheets", "other", "praise", "not said", "1", "1", "1")])
        self.assertEqual([tuple(r.values()) for r in self.sheet(rl.COMMUNITIES_CSV)], [
            (STUDIO, "all", "", "2", "1", "1", "1", "2"), (STUDIO, "complaint", "not said", "2", "1", "", "", ""), (STUDIO, "complaint", "Price", "1", "1", "", "", ""),
            (YOGA, "all", "", "1", "1", "1", "1", "1"), (YOGA, "praise", "not said", "1", "1", "", "", "")])
        self.assertEqual(self.sheet(rl.THEMES_CSV)[0]["about_line"], rl.NOT_SAID_ABOUT)

    # -- findings ----------------------------------------------------------------

    def test_p1(self):
        two = lambda n: STUDIO if n else YOGA  # noqa: E731
        self.assertEqual(self.codes(4, 3, two), ["P1"])
        self.assertEqual(self.codes(4, 2, two), [])
        self.assertEqual(self.codes(4, 3), [])

    def test_q1_and_w1(self):
        for code, kind in (("Q1", "question"), ("W1", "wish")):
            self.assertEqual(self.codes(4, 3, kind=kind), [code])
            self.assertEqual(self.codes(4, 2, kind=kind), [])

    def test_b1_to_b4(self):
        names = ["--own", "Fernbook", "--rival", "Tidewell"]
        for code, kind, about in (("B1", "complaint", "Fernbook"), ("B2", "praise", "Fernbook"), ("B3", "complaint", "Tidewell"), ("B4", "praise", "Tidewell")):
            self.assertEqual(self.codes(3, 2, kind=kind, about=about, names=names), [code])
            self.assertEqual(self.codes(3, 1, kind=kind, about=about, names=names), [])

    def test_r1_and_r2(self):
        names = ["--own", "Fernbook", "--rival", "Tidewell"]
        self.assertEqual(self.codes(4, 3, kind="advice", about="Tidewell", theme="", names=names), ["R1"])
        self.assertEqual(self.codes(4, 2, kind="advice", about="Tidewell", theme="", names=names), [])
        self.assertEqual(self.codes(4, 1, kind="advice", about="Fernbook", names=names), ["R2"])

    def test_no_finding_on_names_without_the_names(self):
        for kind in ("complaint", "praise", "advice"):
            self.assertEqual(self.codes(4, 4, kind=kind, about="Spreadsheets"), [])

    def test_the_basis_and_the_figures(self):
        found = self.many_threads(20, 3, kind="question")["findings"][0]
        self.assertEqual(found["finding"], "Price comes up as a question in 3 of 20 coded threads and 1 community.")
        self.assertEqual(found["figures"], {"items": 3, "threads": 3, "communities": 1, "voices": 3, "share": 15, "of_threads": 20})
        self.assertEqual(self.sheet(rl.FINDINGS_CSV)[0]["basis"], "your coding, counted. The threshold is this tool's choice.")


class Cautions(Folder):
    def test_a_run_with_much_to_say(self):
        self.read("a.txt", doc(post("One", "Mail help@fernbook.example now", date="2 weeks ago"), comment(SYNC), comment(f"hi u/{USER_1}", date="someday"),
                               post("Two", SYNC, date="2026-12-01"), post("Three", date="2026-01-01"), post("Four", date="2026-11-01"), post("Five", "skip me", date="2026-12-02"),
                               post("Six", "to forget", date="2026-12-03")), how="pasted")
        self.read("b.txt", post("Seven", date="2026-12-04"))
        self.prepare()
        self.ok("forget", "--out", self.out, "--thread", self.thread("Six"))
        self.prepare("--since", "2026-06-01", "--max-threads", "4", "--max-per-thread", "2")
        self.prepare("--since", "2026-06-01", "--max-threads", "4")
        self.fill({SYNC: [point("problem", "Calendar sync", "breaks every other week")]}, skip={"Five": "not readable"})
        cautions = "\n".join(self.counted()["cautions"])
        for words in ("picked by hand, so they are no sample", "3 coded threads. Below 20", "a.txt (pasted) was not checked against a raw copy", OWNER, "b.txt holds notes",
                      "1 date is an age counted back from 2026-12-30", "1 date could not be read", "1 thread from before 2026-06-01 left out", "1 thread left out by the cap of 4 threads",
                      "1 thread skipped and not counted: not readable 1", f"{STUDIO} holds 3 of 3 coded threads, more than half", "This theme rests on one thread alone: Calendar sync",
                      "1 item holds an email address", "1 mention of a user was replaced with [user]", "have the same text, stand in two threads, and are both counted",
                      "1 thread was forgotten", "No moves are written yet", "are English"):
            self.assertIn(words, cautions)
        self.assertNotIn("help@fernbook.example", self.text(rl.RESULT_MD))

    def test_the_large_ones(self):
        self.read("a.txt", doc(*[b for t in range(3) for b in [post(f"T{t}")] + [comment(f"words {t} {n}") for n in range(210)]]))
        self.prepare("--max-per-thread", "200")
        self.assertNotIn("much to read with care", self.text(rl.FOUND_MD))
        self.prepare("--max-per-thread", "201")
        self.assertIn("There are 603 posts and comments. Above 600", self.text(rl.FOUND_MD))
        self.fill({}, themes=[f"Theme {n}" for n in range(21)])
        cautions = "\n".join(self.counted()["cautions"])
        self.assertIn("There are 21 themes. Above 20", cautions)
        self.assertIn("603 posts and comments", cautions)

    BELOW = "Move 1 rests on no finding: its counts are below the thresholds of this tool. Read it as a thing to check."

    def on_moves(self, n: int, rests_on: list, kind: str = "question", about: str = "") -> list:
        """The cautions on moves, when `n` threads of four carry a point and one move rests on `rests_on`."""
        self.read("a.txt", doc(*[post(f"T{i}", f"text {i} costs too much") for i in range(4)]), "--replace")
        self.prepare("--own", "Fernbook")
        self.fill({f"text {i}": [point(kind, "Price", "costs too much", about)] for i in range(n)}, others=["Spreadsheets"],
                  moves=[{"move": "Look at it", "kind": "watch", "why": "It comes up", "rests_on": rests_on, "first_step": "Read"}])
        cautions = [c for c in self.counted()["cautions"] if c.startswith("Move ")]
        for caution in cautions:
            self.assertIn(f"- {caution}", self.text(rl.RESULT_MD).split("## Check before you use it")[1].split("\n## ")[0])
        return cautions

    def test_a_move_that_rests_on_no_finding(self):
        self.assertEqual(self.on_moves(2, ["question / Price"]), [self.BELOW])
        self.assertEqual(self.on_moves(1, ["complaint / Price / Fernbook"], "complaint", "Fernbook"), [self.BELOW])
        self.assertEqual(self.on_moves(1, ["Fernbook"], "complaint", "Fernbook"), [self.BELOW])

    def test_a_move_that_names_a_finding(self):
        self.assertEqual(self.on_moves(3, ["Q1"]), [])
        self.assertEqual(self.on_moves(3, ["question / Price", "Q1"]), [])

    def test_a_move_is_not_called_below_a_threshold_that_is_met_or_missing(self):
        self.assertEqual(self.on_moves(3, ["question / price"]),
                         ["Move 1 names no finding, and points behind it also stand behind Q1. Name the code in `rests_on` if the move rests on it."])
        for rests_on in ([STUDIO], ["Spreadsheets"], ["praise / Price"]):
            self.assertEqual(self.on_moves(4, rests_on, "praise", "Spreadsheets"),
                             ["Move 1 rests on no finding: this tool has no threshold for what it names. Read it as a thing to check."])

    def test_silent_when_there_is_nothing_to_say(self):
        self.read("a.txt", doc(*[post(f"T{n}", f"text {n}", community=[STUDIO, YOGA][n % 2]) for n in range(20)]))
        self.prepare()
        self.fill({}, moves=[{"move": "Ask", "kind": "ask", "why": "Little is known", "rests_on": [STUDIO], "first_step": "Call"}])
        self.assertEqual(len(self.counted()["cautions"]), 4)           # one of them on the move, which names no finding


class TheFiles(Folder):
    def test_the_marks_of_the_sheets(self):
        self.read("a.txt", doc(post("=SUM(A1) is odd", "-- it costs too much"), comment("+1 costs too much")), "--note", "x")
        self.prepare()
        self.fill({"-- it": [point("problem", "@Price", "- it costs too much")], "+1": [point("problem", "@Price", "+1 costs too much")]}, themes=["@Price"])
        self.finalize()
        names = [n for n in rl.RESULTS if n.endswith(".csv") and n != rl.CHANGES_CSV]
        for name in names:
            with open(os.path.join(self.out, name), "rb") as f:
                self.assertTrue(f.read().startswith(b"\xef\xbb\xbf"), name)
        self.assertEqual(self.sheet(rl.THREADS_CSV)[0]["title"], "'=SUM(A1) is odd")
        self.assertEqual([r["quote"] for r in self.sheet(rl.POINTS_CSV)], ["'- it costs too much", "'+1 costs too much"])
        self.assertEqual(self.sheet(rl.THEMES_CSV)[0]["theme"], "'@Price")
        self.assertEqual(rl.load_previous(self.out, self.path("x"))["themes"][0]["theme"], "@Price")

    def test_every_sheet_has_its_columns(self):
        self.read("a.txt", post("One"))
        self.prepare()
        self.fill({})
        self.finalize()
        for name, columns in ((rl.THREADS_CSV, rl.THREAD_COLUMNS), (rl.ITEMS_CSV, rl.ITEM_COLUMNS), (rl.POINTS_CSV, rl.POINT_COLUMNS), (rl.THEMES_CSV, rl.THEME_COLUMNS),
                              (rl.NAMES_CSV, rl.NAME_COLUMNS), (rl.COMMUNITIES_CSV, rl.COMMUNITY_COLUMNS), (rl.FINDINGS_CSV, rl.FINDING_COLUMNS), (rl.MOVES_CSV, rl.MOVE_COLUMNS)):
            with open(os.path.join(self.out, name), encoding="utf-8-sig", newline="") as f:
                self.assertEqual(next(csv.reader(f)), columns)
        self.assertFalse(os.path.exists(os.path.join(self.out, rl.CHANGES_CSV)))

    def test_the_report_file(self):
        self.read("a.txt", doc(*[post(f"T{n}", f"text {n} costs too much | <b>") for n in range(5)]), how="permitted")
        self.prepare("--own", "Fernbook")
        self.fill({f"text {n}": [point("complaint", "Price", f"text {n} costs too much", "Fernbook", pick=n == 4)] for n in range(5)}, audience="Studios", ask=["Why?"], notes="Mine")
        self.finalize()
        text = self.text(rl.RESULT_MD)
        for heading in ("The counts", "Check before you use it", "How each file was got", "What Reddit's pages say", "Threads by community", "The names", "What people struggle with",
                        "What people ask", "What people wish for", "What people praise", "What people complain about", "What people advise", "What is said about each name",
                        "Community by community", "Findings", "Moves", "How the run was made", "Open questions", "Notes"):
            self.assertIn(f"\n## {heading}\n", text)
        section = text.split("## What people complain about")[1].split("\n## ")[0]
        self.assertEqual(section.count("  - \""), 3)
        self.assertLess(section.index("text 4"), section.index("text 0"))
        self.assertIn(OWNER, text)
        self.assertIn("The User Agreement was not read", text)


# ---------------------------------------------------------------------------
# forget
# ---------------------------------------------------------------------------

class Forgetting(Folder):
    CONTENT = doc(post("One", "Bookings never show up here", link=LINK), comment(SYNC), post("Two", "It costs too much"), comment(SYNC))

    def setUp(self):
        super().setUp()
        self.read("a.txt", self.CONTENT)
        self.prepare()
        self.prepare()
        self.fill({"never show": [point("problem", "Calendar sync", "never show up here")], "It costs": [point("problem", "Price", "costs too much")]})
        self.finalize()

    def test_one_thread(self):
        thread, items = self.thread("One"), [i["id"] for t in self.threads() if t["title"] == "One" for i in t["items"]]
        coding = self.coding()
        coding["threads"][1]["items"][1].update(nothing="", same_as=items[1])
        self.save(coding)
        repeated = coding["threads"][1]["items"][1]["id"]
        said = self.ok("forget", "--out", self.out, "--thread", thread, "--today", "2026-12-31")
        self.assertIn("still hold the thread", said)
        self.assertIn(f"have to be coded now: {repeated}", said)
        self.assertEqual(sorted(os.listdir(self.out)), [rl.ITEMS_FILE, rl.CODING_FILE, "03_coding.old-1.json"])
        left = self.everything()
        for gone in ("Bookings never show", "never show up here", LINK, *items):
            self.assertNotIn(gone, left)
        self.assertEqual(left.count(thread), 1)
        self.assertEqual(self.data()["forgotten"], {"threads": [thread], "log": [{"day": "2026-12-31", "what": "threads", "threads": 1, "items": 2}]})
        for command in ("check", "finalize"):
            self.assertIn("Run prepare again", self.refused(command, "--out", self.out))
        self.read("a.txt", self.CONTENT, "--replace")
        self.assertEqual(self.counts()["forgotten_threads_left_out"], 1)
        self.read("b.txt", self.CONTENT)
        self.assertNotIn("Bookings", self.everything())
        self.assertIn("Forgotten threads left out: 1", self.prepare())
        self.assertEqual(self.titles(), ["Two"])
        self.assertEqual(self.coding()["threads"][0]["items"][0]["points"][0]["quote"], "costs too much")

    def test_what_is_refused(self):
        self.assertIn("this run has no such thread", self.refused("forget", "--out", self.out, "--thread", "t-0000000000"))
        self.assertIn("this run has no such thread", self.refused("forget", "--out", self.out, "--thread", self.thread("One"), "--thread", "x"))
        self.assertTrue(os.path.exists(os.path.join(self.out, rl.RESULT_FILE)))
        self.assertIn("holds no run", self.refused("forget", "--out", self.path("none"), "--all-text"))
        self.assertIn("one of the arguments", self.refused("forget", "--out", self.out))
        self.assertIn("not allowed with", self.refused("forget", "--out", self.out, "--all-text", "--thread", "x"))

    def test_a_broken_coding_file_stops_it_before_anything_is_gone(self):
        self.write("out/" + rl.CODING_FILE, "{")
        self.assertIn("Nothing was forgotten yet", self.refused("forget", "--out", self.out, "--thread", self.thread("One")))
        self.assertEqual(self.titles(), ["One", "Two"])

    def test_every_text(self):
        before = {n: self.sheet(n) for n in (rl.THEMES_CSV, rl.NAMES_CSV, rl.COMMUNITIES_CSV, rl.FINDINGS_CSV, rl.ITEMS_CSV)}
        threads = self.sheet(rl.THREADS_CSV)
        said = self.ok("forget", "--out", self.out, "--all-text")
        self.assertIn("the report that the agent wrote, which holds quotes", said)
        self.assertEqual(sorted(os.listdir(self.out)), sorted([rl.ITEMS_FILE, rl.THREADS_CSV, *before]))
        self.assertEqual({n: self.sheet(n) for n in before}, before)
        self.assertEqual(self.sheet(rl.THREADS_CSV), [{**r, "title": ""} for r in threads])
        self.assertEqual({(r["title"], r["text"], r["thread_title"]) for r in self.rows()}, {("", "", "")})
        for text in ("Bookings", "costs too much", "breaks every other"):
            self.assertNotIn(text, self.everything())
        self.assertEqual(self.data()["texts_forgotten"], "2026-12-30")
        for args in (self.read_args("c.txt", post("Three")), ["prepare", "--out", self.out], ["check", "--out", self.out], ["finalize", "--out", self.out]):
            self.assertIn("were forgotten on 2026-12-30", self.refused(*args))
        self.assertIn("were forgotten already", self.refused("forget", "--out", self.out, "--all-text"))

    def test_every_text_takes_kept_keys_and_unread_dates_along(self):
        self.read("b.txt", post("Three", date="said one evening", plan="Small one"), "--keep", "plan")
        self.prepare()
        self.fill({})
        self.finalize()
        self.ok("forget", "--out", self.out, "--all-text")
        self.assertNotIn("Small one", self.everything())
        self.assertNotIn("one evening", self.everything())


class Privacy(Folder):
    def test_no_user_name_reaches_the_run_folder(self):
        raw = self.write("raw.txt", f"Sync woes\n{USER_1} \u2022 5d ago\nAsk u/{USER_2} about it all\nJust get Tidewell now\n{USER_2}\n")
        self.read("a.txt", doc(f"title: Sync woes\nauthor: {USER_1}\ncommunity: {STUDIO}\nlink: https://www.reddit.com/user/{USER_1}/\n\nAsk u/{USER_2} about it all",
                               f"by: {USER_2}\nJust get Tidewell now"), "--raw", raw, how="pasted")
        self.read("b.csv", sheet([["Sync woes", STUDIO, f"see /u/{USER_1} there", USER_2, "x"]], ("thread", "community", "text", "username", "score")))
        self.prepare("--rival", "Tidewell")
        self.fill({"Just get": [point("advice", "", "Just get Tidewell", "Tidewell")]})
        self.finalize()
        self.assertNotIn("invented_user", self.everything())


class CommandLine(Folder):
    def test_usage_problems_are_one_line(self):
        self.read("a.txt", post("T"))
        for args in ([], ["fetch"], ["read"], self.read_args("a.txt", None, how="scraped"), ["prepare"], ["check", "--out", self.out, "--comm", "x"], ["prepare", "--out", self.out, "--api"]):
            self.refused(*args)

    def test_a_day_seen_after_today_is_refused(self):
        self.assertIn("--seen 2026-12-31 is after today, 2026-12-30. Give the day on which the person looked.", self.refuse_read("a.txt", post("T"), "--seen", "2026-12-31"))
        self.assertIn("--seen 2026-12-02 is after today, 2026-12-01.", self.refuse_read("a.txt", post("T"), "--seen", "2026-12-02", "--today", "2026-12-01"))
        self.assertFalse(os.path.exists(os.path.join(self.out, rl.ITEMS_FILE)))          # a refusal writes nothing
        self.read("a.txt", post("One", date="today"), "--seen", "2026-12-30")             # the day itself passes
        self.read("b.txt", post("Two", date="today"), "--seen", "2026-12-01", "--today", "2026-12-01")
        self.assertEqual([r["date"] for r in self.rows()], ["2026-12-30", "2026-12-01"])

    def test_dates(self):
        for option in ("--today", "--seen"):
            for bad in ("2026-02-30", "30.12.2026", "20261230"):
                self.assertIn("is not a date", self.refuse_read("a.txt", post("T"), option, bad))
        self.read("a.txt", post("T"))
        self.assertIn("is not a date", self.refused("prepare", "--out", self.out, "--since", "soon"))
        for command in ("check", "finalize"):
            self.assertIn("not prepared yet", self.refused(command, "--out", self.out))
        self.prepare("--today", "2026-12-01")
        self.assertEqual(self.data()["set"]["made"], "2026-12-01")
        self.assertIn("is not a date", self.refused("check", "--out", self.out, "--today", "x"))

    def test_a_folder_of_something_else(self):
        os.mkdir(self.out)
        self.write("out/" + rl.ITEMS_FILE, '{"tool": "another"}')
        self.assertIn("was not written by this tool", self.refused("prepare", "--out", self.out))
        self.assertIn("holds no run", self.refused("check", "--out", self.path("none")))

    def test_finalize_can_run_again(self):
        self.read("a.txt", post("T"))
        self.prepare()
        self.fill({})
        self.finalize()
        first = self.everything()
        self.finalize()
        self.assertEqual(self.everything(), first)


if __name__ == "__main__":
    unittest.main()
