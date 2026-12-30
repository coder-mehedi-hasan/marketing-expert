#!/usr/bin/env python3
"""Offline tests for thread_opportunities.py.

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
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import thread_opportunities as to  # noqa: E402

NOW = datetime(2026, 12, 30, 12, 0)
STUDIO, YOGA, GYMS = "r/invented_studio_owners", "r/invented_yoga_teachers", "r/invented_small_gyms"
USER_1, USER_2 = "invented_user_01", "invented_user_02"
LINK = "https://www.reddit.com/r/invented_studio_owners/comments/inv0001/"
OWNER = "the owner said on 2026-12-30 that copying by hand is fine for our own research"

ROOM, SYNC, POLL = "Two teachers share one room", "Calendar sync between studio and private calendar", "Rant about late payers"
ROOM_ASKS, ROOM_ANSWER = "how do I stop double bookings when two teachers share a room", "we just use a shared spreadsheet"
RULES = ("1. Be kind to everybody.\n2. Vendors may answer questions but may not start\nthreads about their product.\n3. If you work for a company, say so in the first line of your comment.\n"
         "4. Self-promotion posts are removed.")
FACTS = "Fernbook is a booking tool.\nA room can be shared by several calendars, and a booking in one blocks the others.\nWe must not claim a phone app."
LIMIT = {"about": "self-promotion", "says": "limits", "quote": "vendors may answer questions but may not start threads"}
BAR = {"about": "self-promotion", "says": "bars", "quote": "Self-promotion posts are removed"}
SAY_SO = {"about": "affiliation", "says": "asks", "quote": "say so in the first line of your comment"}
CONDITIONS = {"lines": [LIMIT, SAY_SO], "not_said": ["ai text", "links"], "stance": "conditions", "why": "People from a company may answer when they say who they are"}
OPEN = {"lines": [{"about": "other", "says": "asks", "quote": "Be kind to everybody"}], "not_said": list(to.TOPICS), "stance": "open", "why": "Nothing in it limits an answer"}
CLOSED = {"lines": [BAR], "not_said": ["links", "affiliation", "ai text"], "stance": "closed", "why": "It is barred"}
ASK_FIRST = {"lines": [], "not_said": list(to.TOPICS), "stance": "ask", "why": "The rules are unclear"}
QUESTION = {"asked": "yes", "quote": "How do I stop double bookings when two teachers share a room", "need": "A way to block a room for two calendars at once"}
PARTIAL = {"state": "partial", "quote": "we just use a shared spreadsheet", "gap": "Nobody says how to do it inside a booking tool"}
NO_ANSWER = {"state": "none", "quote": "", "gap": ""}
CAN = {"can": "yes", "quote": "A room can be shared by several calendars", "what": "How shared rooms work in a booking tool"}
CANNOT = {"can": "no", "quote": "", "what": "We have nothing on this"}
ASK_TEAM = {"can": "ask", "quote": "", "what": "Does the sync work both ways?"}
COVER = ["How a shared room is set up, step by step", "What happens to bookings that already overlap"]
FULL = {"question": QUESTION, "answer": PARTIAL, "add": CAN, "cover": COVER}


def post(title: str, text: str = "", community: str = STUDIO, **keys) -> str:
    lines = [f"title: {title}"] + [f"community: {community}"] * bool(community) + [f"{k.replace('_', ' ')}: {v}" for k, v in keys.items()]
    return "\n".join(lines + ["", text])


def comment(text: str, **keys) -> str:
    return "\n".join([f"{k.replace('_', ' ')}: {v}" for k, v in keys.items()] + ["", text])


def doc(*blocks) -> str:
    return "\n---\n".join(blocks) + "\n"


def room(*more, title: str = ROOM, community: str = STUDIO, day: str = "2026-12-20", **keys) -> tuple:
    """The blocks of a thread with a question and one answer."""
    return (post(title, f"So {ROOM_ASKS}?", community, date=day, **keys), comment(f"Well, {ROOM_ANSWER}.", who="A", date=day)) + more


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
            code = to.main([str(a) for a in args], now=lambda: NOW)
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

    def args(self, step: str, name: str, content, *more, how: str = "notes") -> list:
        if content is not None:
            self.write(name, content)
        allowed = ["--allowed-by", OWNER] if how != "notes" and "--allowed-by" not in more else []
        return [step, "--out", self.out, "--file", self.path(name)] + ["--how", how] * (step != "facts") + allowed + list(more)

    def read(self, content, *more, name: str = "threads.txt", how: str = "notes") -> str:
        return self.ok(*self.args("read", name, content, *more, how=how))

    def refuse_read(self, content, *more, name: str = "threads.txt", how: str = "notes", lines: int = 1) -> str:
        return self.refused(*self.args("read", name, content, *more, how=how), lines=lines)

    def rules(self, content=RULES, *more, community: str = STUDIO, name: str = "", how: str = "notes") -> str:
        return self.ok(*self.args("rules", name or f"rules-{community[2:]}.txt", content, "--community", community, *more, how=how))

    def refuse_rules(self, content=RULES, *more, name: str = "rules.txt", how: str = "notes", community: str = STUDIO) -> str:
        return self.refused(*self.args("rules", name, content, "--community", community, *more, how=how))

    def facts(self, content=FACTS, *more, name: str = "facts.txt") -> str:
        return self.ok(*self.args("facts", name, content, *more))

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
        return self.json(to.STORE_FILE, out)

    def rows(self) -> list:
        return [r for f in self.data()["files"] for r in f["rows"]]

    def counts(self) -> dict:
        return self.data()["files"][-1]["counts"]

    def found(self) -> str:
        return self.text(to.FOUND_MD)

    def first(self) -> str:
        """What stands under "Read this first"."""
        return self.found().split("## Read this first")[1].split("\n## ")[0]

    def counted(self, title: str = "") -> dict:
        return next(t["counted"] for t in to.threads_of(self.data()) if title in t["title"])

    def id_of(self, title: str) -> str:
        return next(t["thread"] for t in to.threads_of(self.data()) if title in t["title"])

    def review(self) -> dict:
        return self.json(to.REVIEW_FILE)

    def save(self, review: dict) -> None:
        self.write(os.path.join(self.out, to.REVIEW_FILE), json.dumps(review))

    def fill(self, threads: dict, communities=None, **more) -> dict:
        """Fill in the review: the threads by some words of the title, the communities by name."""
        review = self.review()
        ids = {self.id_of(title): entry for title, entry in threads.items()}
        for entry in review["threads"]:
            entry.update(json.loads(json.dumps(ids.get(entry["thread"], {}))))
        for entry in review["communities"]:
            entry.update(json.loads(json.dumps((communities or {}).get(entry["community"], {}))))
        review.update(more)
        self.save(review)
        return review

    def finalize(self, *more) -> str:
        return self.ok("finalize", "--out", self.out, *more)

    def problems(self, *more, command: str = "finalize") -> str:
        return self.refused(command, "--out", self.out, *more, lines=0)

    def result(self) -> dict:
        return self.json(to.RESULT_FILE)

    def row(self, title: str = "") -> dict:
        return next(r for r in self.sheet(to.THREADS_CSV) if title in r["title"])

    def everything(self) -> str:
        found = []
        for folder, _, names in os.walk(self.out):
            for name in names:
                with open(os.path.join(folder, name), encoding="utf-8-sig") as f:
                    found.append(f.read())
        return "\n".join(found)

    def ready(self, *blocks, stance=CONDITIONS, options=("--own", "Fernbook"), read=(), entry=FULL) -> None:
        """One thread, read, prepared and filled in."""
        self.read(doc(*(blocks or room())), "--seen", "2026-12-28", *read)
        self.rules()
        self.facts()
        self.prepare(*options)
        self.fill({ROOM: entry}, {STUDIO: stance})


class NoNetworkTest(unittest.TestCase):
    def setUp(self) -> None:
        with open(to.__file__, encoding="utf-8") as f:
            self.source = f.read()

    def test_it_imports_nothing_that_can_send_a_request(self):
        names = set()
        for node in ast.walk(ast.parse(self.source)):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            if isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
        self.assertFalse(names & {"socket", "urllib", "http", "ssl", "ftplib", "smtplib", "subprocess", "asyncio", "webbrowser", "requests", "ctypes"})
        self.assertNotRegex(self.source, r"__import__|importlib|os\.system|os\.popen")

    def test_it_holds_no_address_of_an_api(self):
        self.assertNotRegex(self.source, r"https?://[a-z]")
        self.assertNotIn("reddit.com", self.source)


class ReadTest(Folder):
    def test_a_sheet_is_refused(self):
        words = "this tool reads text files with one block for each post and comment. A sheet goes through reddit-listening-report."
        for name in ("a.csv", "a.tsv", "a.tab"):
            self.assertIn(words, self.refuse_read("anything", name=name))
        for text in ("thread,community,text\nA,r/invented_small_gyms,b\n", "Title;Body\na;b\n", "note\ncommunity\tcomment\nx\ty\n"):
            self.assertIn(words, self.refuse_read(text, name="a.txt"))
        self.assertFalse(os.path.exists(self.out))

    def test_json_and_bad_files(self):
        self.assertIn("JSON", self.refuse_read('[{"title": "a"}]'))
        self.refuse_read(b"\x00\x01\x02\xff\xfe\x81" * 40)
        self.refuse_read(None, name="missing.txt")
        self.refuse_read("")

    def test_encodings(self):
        for n, encoding in enumerate(("utf-8", "utf-8-sig", "utf-16", "cp1252")):
            self.read(doc(post(f"Caf\u00e9 {n}", "Text")).encode(encoding), name=f"{n}.txt")
        self.assertEqual([r["title"] for r in self.rows()], [f"Caf\u00e9 {n}" for n in range(4)])

    def test_a_title_opens_a_thread_and_the_rest_are_comments(self):
        self.read(doc(post("One", "a"), comment("b"), post("Two", "c"), comment("d")))
        self.assertEqual([(r["kind"], r["thread_title"], r["text"]) for r in self.rows()],
                         [("post", "One", "a"), ("comment", "One", "b"), ("post", "Two", "c"), ("comment", "Two", "d")])

    def test_what_a_block_needs(self):
        self.assertIn("no post stands above", self.refuse_read(doc(comment("a"))))
        self.assertIn("names no community", self.refuse_read(doc(post("One", "a", community=""))))
        self.assertIn("title is empty", self.refuse_read(doc(post("", "a"))))
        self.assertIn("names", self.refuse_read(doc(post("One", "a"), comment("b", community=GYMS))))
        self.assertIn("kind", self.refuse_read(doc(post("One", "a", kind="comment"))))
        self.assertIn("never a user name", self.refuse_read(doc(post("One", "a", who=USER_1))))
        self.read(doc(post("One", "a", community="")), "--community", "invented_small_gyms")
        self.assertEqual(self.rows()[0]["community"], GYMS)

    def test_comments_and_its_other_spelling(self):
        self.read(doc(post("One", "a", comments=12), post("Two", "a", comment_count=0), post("Three", "a")))
        self.assertEqual([r["comments_said"] for r in self.rows()], [12, 0, None])
        for bad in ("12 comments", "-1", "1.5", "many", "", "1,204"):
            self.assertIn("block 2: `comments`", self.refuse_read(doc(post("One", "a"), post("Two", "a", comments=bad)), "--replace"))

    def test_closed_and_its_other_spellings(self):
        self.read(doc(post("One", "a", closed="yes"), post("Two", "a", locked="No"), post("Three", "a", archived="YES"), post("Four", "a")))
        self.assertEqual([r["closed"] for r in self.rows()], ["yes", "no", "yes", ""])
        for bad in ("maybe", "", "locked"):
            self.assertIn("block 1: `closed`", self.refuse_read(doc(post("One", "a", closed=bad)), "--replace"))

    def test_both_keys_belong_to_the_post(self):
        for key, value in (("comments", 3), ("comment_count", 3), ("closed", "yes"), ("locked", "no"), ("archived", "no")):
            self.assertIn("block 2: `comments` and `closed` belong to the post", self.refuse_read(doc(post("One", "a"), comment("b", **{key: value}))))

    def test_the_labels(self):
        self.read(doc(post("One", "a", who="OP"), comment("b", who="WE"), comment("c", who="A"), comment("d")))
        self.assertEqual([r["who"] for r in self.rows()], ["OP", "WE", "A", ""])
        self.assertIn("only OP is counted as the asker", self.read(doc(post("One", "a", who="A")), "--replace"))

    def test_keep(self):
        self.read(doc(post("One", "a", votes="Help"), comment("b")), "--keep", "votes")
        self.assertEqual([r["extra"] for r in self.rows()], [{"votes": "Help"}, {}])
        for bad in ("author", "comments", "nowhere"):
            self.refuse_read(None, "--keep", bad, "--replace")

    def test_person_keys_and_mentions_are_not_stored(self):
        out = self.read(doc(post(f"Ask u/{USER_1}", f"I am u/{USER_1}", author=USER_1), comment(f"hi /u/{USER_2}", user=USER_2)), "--note", f"from u/{USER_1}")
        self.assertEqual(self.counts()["mentions_replaced"], 3)
        self.assertEqual(self.counts()["key_lines_that_name_a_person_dropped"], 2)
        self.assertEqual(self.rows()[0]["title"], "Ask [user]")
        self.assertNotIn("invented_user", self.text(to.STORE_FILE) + out)

    def test_placeholders_are_counted_and_dropped(self):
        out = self.read(doc(post("One", "[removed]", comments=3), comment("[deleted]"), comment("stays")))
        self.assertEqual([(r["thread_title"], r["text"]) for r in self.rows()], [("One", "stays")])
        self.assertEqual(self.counts()["marked_as_deleted_or_removed_in_the_file"], 2)
        self.assertIn("The post of block 1 is a placeholder", out)

    def test_the_byline_hint(self):
        self.assertIn("this may be a line with a user name", self.read(doc(post("One", "somebody \u2022 5 days ago\nThe text"))))

    def test_dates_and_ages(self):
        self.read(doc(post("One", "a", date="5 days ago"), comment("b", date="2 weeks ago"), comment("c", date="1 month ago"), comment("d", date="1 year ago"), comment("e", date="soon")),
                  "--seen", "2026-12-28")
        self.assertEqual([(r["date"], r["date_precision"]) for r in self.rows()],
                         [("2026-12-23", to.DAY), ("2026-12-14", to.WEEK), ("2026-11", to.MONTH), ("2025", to.YEAR), ("", "")])
        self.assertEqual(self.counts()["dates_not_read"], 1)

    def test_a_date_after_the_day_seen(self):
        self.read(doc(post("One", "a", date="2026-12-29"), comment("b", date="2026-12-28"), comment("c", date="2027-01-01"), comment("d", date="3 hours ago")), "--seen", "2026-12-28")
        self.assertEqual([(r["date"], r["date_as_written"]) for r in self.rows()],
                         [("", "2026-12-29"), ("2026-12-28", "2026-12-28"), ("", "2027-01-01"), ("2026-12-28", "3 hours ago")])
        self.assertEqual(self.counts()["dates_not_read"], 2)

    def test_the_date_order(self):
        text = doc(post("One", "a", date="03/04/2026"))
        self.read(text)
        self.assertEqual(self.rows()[0]["date"], "")
        self.read(text, "--date-order", "dmy", "--replace")
        self.assertEqual(self.rows()[0]["date"], "2026-04-03")

    def test_links(self):
        self.read(doc(post("One", "a", link=LINK + "?utm=1"), post("Two", "a", link=f"https://www.reddit.com/user/{USER_1}/")))
        self.assertEqual([r["link"] for r in self.rows()], [LINK, ""])
        self.assertEqual(self.counts()["links_dropped"], 1)

    def test_the_raw_copy(self):
        raw = self.write("raw.txt", f"{ROOM}\n{USER_1}\nSome words here\n{USER_2}\nMore words\n")
        out = self.read(doc(post(ROOM, "Some words here"), comment("More words")), "--raw", raw, how="pasted")
        self.assertIn(OWNER, out)
        self.assertNotIn("invented_user", self.text(to.STORE_FILE))
        self.assertIn("does not hold every line", self.refuse_read(doc(post(ROOM, "Other words here")), "--raw", raw, "--replace", how="pasted", lines=0))
        self.refuse_read(None, "--raw", raw, "--replace")

    def test_allowed_by_is_needed(self):
        for how in ("pasted", "permitted"):
            self.assertIn("--allowed-by", self.refuse_read(doc(post("One", "a")), "--allowed-by", "", how=how))
            self.read(None, "--replace", how=how)

    def test_a_file_is_known_by_its_name(self):
        self.read(doc(post("One", "a")))
        said = self.refuse_read(doc(post("Two", "a")))
        for words in ("threads.txt", "another name", "--replace"):
            self.assertIn(words, said)
        self.read(None, "--replace")
        self.assertEqual([r["title"] for r in self.rows()], ["Two"])

    def test_a_long_text_is_cut(self):
        self.read(doc(post("One", "word " * 3000)))
        self.assertTrue(self.rows()[0]["cut"])
        self.assertLessEqual(len(self.rows()[0]["text"]), to.MAX_ITEM_CHARS)


class RulesAndFactsTest(Folder):
    def test_rules_are_stored_as_written(self):
        out = self.rules(f"\n\n1. No\u00a0ads.\r\n2. Ask u/{USER_1} first.\r\n\r\n", "--link", LINK, "--seen", "2026-12-01", "--note", "short", community="R/Invented_Small_Gyms", name="r.txt")
        entry = self.data()["rules"][0]
        self.assertEqual(entry["text"], "1. No\u00a0ads.\n2. Ask [user] first.")
        self.assertEqual(entry["text_hash"], to.hashlib.sha256(entry["text"].encode()).hexdigest()[:16])
        self.assertEqual((entry["file"], entry["seen"], entry["link"], entry["mentions_replaced"], entry["note"], entry["how"]), ("r.txt", "2026-12-01", LINK, 1, "short", "notes"))
        self.assertEqual(entry["community"].lower(), GYMS)
        self.assertIn("2 lines", out)
        self.assertNotIn(USER_1, self.text(to.STORE_FILE) + out)

    def test_pasted_rules(self):
        self.assertIn("--allowed-by", self.refuse_rules(RULES, "--allowed-by", "", how="pasted"))
        self.assertIn("--allowed-by", self.refuse_rules(RULES, "--allowed-by", "", how="permitted"))
        out = self.rules(how="pasted")
        self.assertIn(to.PASTED_WORDS.format(OWNER), out)

    def test_a_second_text_for_a_community(self):
        self.rules()
        self.assertIn("--replace", self.refuse_rules("Other rules", community=STUDIO.upper().replace("R/", "r/")))
        self.rules("Other rules", "--replace", name="new.txt")
        self.assertEqual([(r["file"], r["text"]) for r in self.data()["rules"]], [("new.txt", "Other rules")])
        self.rules("Newer rules", "--replace", name="new.txt")              # the same community under the same name
        self.assertEqual([(r["file"], r["text"]) for r in self.data()["rules"]], [("new.txt", "Newer rules")])

    def test_a_file_name_stands_for_the_rules_of_one_community(self):
        self.rules(name="rules.txt")
        before = self.text(to.STORE_FILE)
        for more in ([], ["--replace"]):
            with self.subTest(more=more):
                said = self.refuse_rules("Other rules", *more, community=GYMS)
                for words in ("rules.txt", STUDIO, "one text in a run", "another name", "rules-invented_small_gyms.txt"):
                    self.assertIn(words, said)
                self.assertEqual(self.text(to.STORE_FILE), before)
        self.rules("Other rules", community=GYMS)
        before = self.text(to.STORE_FILE)
        self.refuse_rules("Newer rules", "--replace", community=GYMS)       # it has rules of its own, and the name is still held
        self.assertEqual(self.text(to.STORE_FILE), before)
        self.assertEqual([(r["community"], r["file"]) for r in self.data()["rules"]], [(STUDIO, "rules.txt"), (GYMS, "rules-invented_small_gyms.txt")])

    def test_refusals_of_both(self):
        for step, more in (("rules", ["--community", STUDIO]), ("facts", [])):
            for name, content in (("a.csv", "a"), ("a.txt", "title,text\na,b"), ("b.txt", '{"a": 1}'), ("c.txt", " \n - \n"), ("d.txt", "a" * (to.MAX_TEXT_CHARS + 1)),
                                  ("e.txt", b"\x00\x01\x02\xff\xfe\x81" * 40), ("missing.txt", None)):
                with self.subTest(step=step, name=name):
                    self.refused(*self.args(step, name, content, *more))
        self.assertFalse(os.path.exists(self.out))
        self.refused("rules", "--out", self.out, "--file", self.write("r.txt", RULES), "--how", "notes")
        self.refuse_rules(community="not a name")
        self.rules("a" * to.MAX_TEXT_CHARS)

    def test_facts(self):
        out = self.facts(f"  We sell a tool.\r\nWrite to u/{USER_1}. ", "--label", "What we sell")
        entry = self.data()["facts"][0]
        self.assertEqual((entry["label"], entry["file"], entry["text"]), ("What we sell", "facts.txt", "We sell a tool.\nWrite to [user]."))
        self.assertEqual(entry["text_hash"], to.hashlib.sha256(entry["text"].encode()).hexdigest()[:16])
        self.assertIn("Mentions of users replaced: 1.", out)
        self.assertIn("What we sell", out)
        self.assertIn("2 lines", out)
        said = self.refused(*self.args("facts", "facts.txt", "x"))
        for words in ("facts.txt", "another name", "--replace"):
            self.assertIn(words, said)
        self.assertIn("label", self.refused(*self.args("facts", "more.txt", "x", "--label", "what we SELL")))
        self.refused(*self.args("facts", "more.txt", "x", "--label", "x" * 61))
        self.facts("More", name="more.txt")
        self.facts("Again", "--replace")
        self.assertEqual([f["label"] for f in self.data()["facts"]], ["more", "facts"])

    def test_mentions_in_the_facts_and_in_the_label(self):
        self.read(doc(*room()))
        out = self.facts(f"{FACTS}\nAsk u/{USER_1} or /u/{USER_2} about it.", "--label", f"Notes of u/{USER_1}")
        self.assertIn("Mentions of users replaced: 3.", out)
        entry = self.data()["facts"][0]
        self.assertEqual((entry["label"], entry["mentions_replaced"]), ("Notes of [user]", 3))
        self.assertIn("label", self.refused(*self.args("facts", "more.txt", "x", "--label", f"notes of u/{USER_2}")))
        self.prepare("--own", "Fernbook")
        self.assertIn("Notes of [user]", self.found())
        self.assertIn("Ask [user] or [user] about it.", self.everything())
        self.assertNotIn("invented_user", self.everything() + "".join(n for _, _, names in os.walk(self.out) for n in names) + out)
        self.fill({ROOM: dict(FULL, add=dict(FULL["add"], quote="Ask [user] or [user] about it"))})
        self.assertIn("[user]", self.problems())
        self.fill({ROOM: FULL})
        self.finalize()
        self.assertIn("3 mentions of users were replaced", self.text(to.RESULT_MD))


class SetTest(Folder):
    def test_the_three_ids_of_the_neighbour(self):
        for community, title, name in ((STUDIO, "Clients book and never show, third time this month", "t-4907840916"), (YOGA, SYNC, "t-39139689c9"),
                                       (STUDIO, "Which booking software for a new studio?", "t-6b658aee47")):
            self.assertEqual(to.thread_id(community, title), name)
            self.assertEqual(to.thread_id(community.upper(), "  " + title.upper().replace(" ", "  ")), name)

    def test_the_same_thread_from_two_files(self):
        self.read(doc(post("One", "a", comments=3, closed="no"), comment("b")), "--seen", "2026-12-20", name="1.txt")
        self.read(doc(post("one", "A", comments=9, closed="yes"), comment("B"), comment("c")), "--seen", "2026-12-25", name="2.txt", how="pasted")
        self.prepare()
        thread = to.threads_of(self.data())[0]
        self.assertEqual((thread["files"], thread["how"]), (["1.txt", "2.txt"], ["notes", "pasted"]))
        self.assertEqual([i["row"]["text"] for i in thread["items"]], ["a", "b", "c"])
        self.assertEqual((self.counted()["seen"], self.counted()["comments_said"], self.counted()["closed"]), ("2026-12-25", 9, "yes"))
        self.assertIn("read more than once", self.first())

    def twice(self, first: tuple, second: tuple, text: str = "a") -> tuple:
        """(comments_said, closed) of a post that was read twice. Each reading is its day and its key lines."""
        self.out = tempfile.mkdtemp(dir=self.dir)
        os.rmdir(self.out)
        for n, (seen, keys) in enumerate((first, second)):
            self.read(doc(post("One", text if n else "a", **keys), comment("b"), comment("c"), comment("d")), "--seen", seen, name=f"{n}.txt")
        self.prepare()
        return self.counted()["comments_said"], self.counted()["closed"]

    def test_the_latest_look_counts(self):
        early, late = ("2026-12-27", dict(comments=3, closed="yes")), ("2026-12-28", dict(comments=9, closed="no"))
        for pair in ((early, late), (late, early)):
            for text in ("a", "another text"):
                with self.subTest(first=pair[0][0], text=text):
                    self.assertEqual(self.twice(*pair, text=text), (9, "no"))
                    self.assertEqual((self.counted()["brought"], self.counted()["not_brought"]), ("part", 6))
        fewer = ("2026-12-28", dict(comments=2, closed="yes"))
        for pair in ((early, fewer), (fewer, early)):
            self.assertEqual(self.twice(*pair), (2, "yes"))
            self.assertEqual(self.counted()["brought"], "all")

    def test_two_looks_on_one_day(self):
        one, two = ("2026-12-28", dict(comments=9, closed="no")), ("2026-12-28", dict(comments=3, closed="yes"))
        for pair in ((one, two), (two, one)):
            self.assertEqual(self.twice(*pair), (9, "yes"))
        self.assertEqual(self.twice(("2026-12-28", dict(comments=9)), ("2026-12-28", dict(comments=10))), (10, "not said"))

    def test_a_later_look_without_the_line(self):
        early = ("2026-12-27", dict(comments=9, closed="yes"))
        for pair in ((early, ("2026-12-28", {})), (("2026-12-28", {}), early)):
            self.assertEqual(self.twice(*pair), (9, "yes"))
            self.assertIn("not said on 2026-12-28 and 9 on 2026-12-27. The value that counts is 9.", self.first())
        self.assertEqual(self.twice(early, ("2026-12-28", dict(closed="no"))), (9, "no"))          # each line by itself
        self.assertEqual(self.twice(("2026-12-27", {}), ("2026-12-28", {})), (None, "not said"))

    def test_the_line_on_readings_that_differ(self):
        self.twice(("2026-12-27", dict(comments=3, closed="no")), ("2026-12-28", dict(comments=9, closed="no")))
        line = next(row for row in self.first().split("\n") if "read more than once" in row)
        for words in ("9 on 2026-12-28 and 3 on 2026-12-27. The value that counts is 9.", "the latest look", "the higher number", "`yes` before `no`"):
            self.assertIn(words, line)
        self.twice(("2026-12-27", dict(comments=3, closed="no")), ("2026-12-28", dict(comments=3, closed="no")))
        self.assertNotIn("read more than once", self.first())

    def test_the_status_follows_the_latest_look(self):
        for day, comments, closed in (("2026-12-27", 1, "no"), ("2026-12-28", 9, "yes")):
            self.read(doc(*room(comments=comments, closed=closed)), "--seen", day, name=f"{day}.txt")
        self.rules()
        self.facts()
        self.prepare("--own", "Fernbook")
        self.fill({ROOM: FULL}, {STUDIO: CONDITIONS})
        self.finalize()
        self.assertEqual([self.row()[k] for k in ("comments_said", "brought", "not_brought", "closed", "status")], ["9", "part", "8", "yes", "closed to comments"])
        self.assertEqual([self.result()["threads"][0][k] for k in ("comments_said", "closed", "status")], [9, "yes", "closed to comments"])

    def test_a_post_with_another_text_takes_its_place(self):
        self.read(doc(post("One", "a", comments=3)), name="1.txt")
        self.read(doc(post("One", "new text", comments=9)), name="2.txt")
        self.prepare()
        self.assertEqual(self.counted()["comments_said"], 9)

    def test_items_without_a_word(self):
        self.read(doc(post("One", "a", comments=2), comment("..."), comment("b")))
        self.prepare()
        self.assertEqual((self.counted()["comments"], self.counted()["brought"], self.counted()["not_brought"]), (1, "part", 1))

    def test_the_limits_of_the_set(self):
        self.read(doc(*(post(f"Thread {n}", "a") for n in range(to.MAX_THREADS + 1))))
        self.assertIn("300", self.refused("prepare", "--out", self.out))
        self.read(doc(*(post(f"Thread {n}", "a") for n in range(to.MAX_THREADS))), "--replace")
        self.prepare()
        self.read(doc(post("One", "a"), *(comment(f"reply {n}") for n in range(to.MAX_ITEMS_PER_THREAD))), "--replace")
        self.assertIn("500", self.refused("prepare", "--out", self.out))

    def test_names(self):
        self.read(doc(post("One", "a")))
        for bad in (["--own", "A1", "--own", "B1"], sum((["--rival", f"Name{n}"] for n in range(6)), []), ["--own", "x" * 41], ["--own", ""], ["--spelling", "Fernbook=Fern"],
                    ["--own", "Fernbook", "--spelling", "Fernbook"], ["--own", "Fernbook", "--rival", "fernbook"],
                    ["--own", "Fernbook"] + sum((["--spelling", f"Fernbook=F{n} book"] for n in range(6)), []), ["--recent-days", "0"], ["--recent-days", "366"], ["--recent-days", "x"]):
            with self.subTest(bad):
                self.refused("prepare", "--out", self.out, *bad)
        self.prepare("--recent-days", "365")
        self.prepare("--recent-days", "1")

    def test_nothing_to_prepare(self):
        self.refused("prepare", "--out", self.path("nowhere"))
        self.rules()
        self.assertIn("Run read first", self.refused("prepare", "--out", self.out))

    def test_what_prepare_writes(self):
        self.read(doc(*room(comment("Hello there my friend", who="WE"), comments=9, closed="no", link=LINK)), "--seen", "2026-12-28")
        self.rules(None or RULES, "--link", LINK, "--seen", "2026-12-27")
        self.facts(FACTS, "--label", "a/b: facts")
        self.prepare("--own", "Fernbook")
        text = self.text("threads/invented_studio_owners.txt")
        for words in (self.id_of(ROOM), STUDIO, "posted 2026-12-20", "2 comments", "2 answers", "1 by us", "notes", "| WE |", "| A |", ROOM_ASKS):
            self.assertIn(words, text)
        head, body = self.text("rules/invented_studio_owners.txt").split("\n", 1)
        self.assertEqual(body, RULES + "\n")
        for words in (STUDIO, "2026-12-27", "notes", LINK):
            self.assertIn(words, head)
        self.assertEqual([self.text(f"company/{n}") for n in os.listdir(os.path.join(self.out, "company"))], [FACTS + "\n"])
        self.assertEqual(set(self.review()), {"run", "audience", "communities", "threads", "ask", "notes"})
        self.assertEqual(self.review()["communities"], [{"community": STUDIO, "rules_read": True, "lines": [], "not_said": [], "stance": "", "why": ""}])


class CountedTest(Folder):
    def one(self, *blocks, seen: str = "2026-12-28", options=()) -> dict:
        self.read(doc(*blocks), "--seen", seen, *["--replace"] * os.path.exists(self.out))
        self.prepare(*options)
        return self.counted()

    def test_the_days_a_date_can_mean(self):
        for value, precision, first, last in (("2026-12-20", to.DAY, date(2026, 12, 20), date(2026, 12, 20)), ("2026-12-20", to.WEEK, date(2026, 12, 14), date(2026, 12, 20)),
                                              ("2024-02", to.MONTH, date(2024, 2, 1), date(2024, 2, 29)), ("2025", to.YEAR, date(2025, 1, 1), date(2025, 12, 31))):
            self.assertEqual(to.days_of(value, precision), (first, last))
        self.assertIsNone(to.days_of("", ""))

    def test_days(self):
        c = self.one(post("One", "a", date="2026-12-01"), comment("b", date="2026-12-26", who="A"), comment("c", date="2026-12-20", who="OP"), comment("d", who="WE"))
        self.assertEqual((c["age_min"], c["age_max"], c["last_activity"], c["quiet_min"], c["quiet_max"], c["recent"]), (27, 27, "2026-12-26", 2, 2, "yes"))
        self.assertEqual((c["comments"], c["answers"], c["asker_comments"], c["our_comments"], c["labelled"]), (3, 2, 1, 1, "yes"))
        self.assertEqual((c["posted"], c["posted_precision"], c["posted_as_written"]), ("2026-12-01", to.DAY, "2026-12-01"))

    def test_a_week(self):
        c = self.one(post("One", "a", date="4 weeks ago"))
        self.assertEqual((c["posted"], c["age_min"], c["age_max"], c["quiet_min"], c["quiet_max"], c["recent"]), ("2026-11-30", 28, 34, 28, 34, "not sure"))

    def test_a_month(self):
        c = self.one(post("One", "a", date="1 month ago"), comment("b", date="1 year ago"))
        self.assertEqual((c["age_min"], c["age_max"], c["last_activity"], c["quiet_min"], c["quiet_max"], c["recent"]), (28, 57, "2026-11", 28, 57, "not sure"))

    def test_the_two_ends_come_from_different_items(self):
        """The month ends later than the day, and the day begins later than the month."""
        c = self.one(post("One", "a", date="2026-11-15"), comment("b", date="1 month ago"))
        self.assertEqual((c["last_activity"], c["quiet_min"], c["quiet_max"]), ("2026-11", 28, 43))

    def test_equals_go_by_the_order_of_the_thread(self):
        c = self.one(post("One", "a", date="2026-11-30"), comment("b", date="1 month ago"))
        self.assertEqual(c["last_activity"], "2026-11-30")

    def test_without_a_date(self):
        c = self.one(post("One", "a", date="soon"), comment("b"))
        self.assertEqual((c["posted"], c["posted_as_written"], c["age_min"], c["age_max"], c["last_activity"], c["quiet_min"], c["quiet_max"], c["recent"], c["needs_review"]),
                         ("", "soon", None, None, "", None, None, "not known", "yes"))
        self.assertEqual(c["labelled"], "no")

    def test_recent_at_the_line(self):
        for back, options, recent, review in ((30, (), "yes", "yes"), (31, (), "no", "no"), (10, ("--recent-days", "10"), "yes", "yes"), (11, ("--recent-days", "10"), "no", "no")):
            c = self.one(post("One", "a", date=str(date(2026, 12, 28) - timedelta(days=back))), options=options)
            self.assertEqual((c["quiet_max"], c["recent"], c["needs_review"]), (back, recent, review))

    def test_brought(self):
        for said, brought, missing in ((None, "not said", None), (1, "all", None), (0, "all", None), (4, "part", 3)):
            c = self.one(post("One", "a", **({} if said is None else {"comments": said})), comment("b"))
            self.assertEqual((c["comments_said"], c["brought"], c["not_brought"]), (said, brought, missing))

    def test_closed(self):
        self.assertEqual(self.one(post("One", "a"))["closed"], "not said")
        c = self.one(post("One", "a", closed="yes", date="2026-12-27"))
        self.assertEqual((c["closed"], c["needs_review"], c["labelled"]), ("yes", "no", ""))

    def test_names(self):
        blocks = (post("Fernbook or not", "Fernbook?"), comment("I left FERN BOOK", who="OP"), comment("Fernbooks and Tidewell", who="A"), comment("Tidewell", who="B"))
        c = self.one(*blocks, options=("--own", "Fernbook", "--spelling", "Fernbook=Fern book", "--rival", "Marlpit", "--rival", "Tidewell"))
        self.assertEqual((c["own_named"], c["own_named_in"], c["rivals_named"]), (2, ["post", "asker"], ["Tidewell: 2"]))
        c = self.one(*blocks, comment("fernbook it is"), options=("--own", "Fernbook"))
        self.assertEqual((c["own_named"], c["own_named_in"]), (2, ["post", "answers"]))
        self.assertEqual((self.one(*blocks)["own_named"], self.one(*blocks)["own_named_in"]), (None, []))
        self.assertEqual(self.one(*blocks, options=("--own", "Marlpit"))["own_named"], 0)

    def test_a_thread_whose_post_is_missing(self):
        c = self.one(post("One", "[removed]", date="2026-12-20"), comment("b", date="2026-12-21"))
        self.assertEqual((c["posted"], c["age_min"], c["quiet_min"], c["comments"], c["brought"], c["closed"]), ("", None, 7, 1, "not said", "not said"))


class FoundTest(Folder):
    def test_what_stands_first(self):
        self.read(doc(*room(comments=9), post("Old one", "a", GYMS, date="2026-01-01"), post("Shut", "Is this it?\nOr?\nThis?\nFourth?", GYMS, closed="yes"),
                      post("Unlabelled", "Mail me: invented_person@invented-host.test", GYMS, date="soon"), comment("I use Fernbook"), comment("From us", who="WE")), "--seen", "2026-12-20", how="pasted")
        self.rules(RULES, "--seen", "2026-09-30")
        self.prepare("--own", "Fernbook")
        first = self.first()
        for words in (f"The rules of {GYMS} were not read (3 threads). No thread there is put forward until a person opens the rules and brings them", "`add` can only be `no` or `ask`",
                      "threads.txt (pasted) was not checked against a raw copy", OWNER, f"The rules of {STUDIO} were brought as notes", "4 threads were seen more than 7 days ago",
                      "91 days ago", "needs no review: it is not recent", "needs no review: the file says that it takes no comments", "was brought in part: 1 of 9",
                      "by somebody from the company", "already names the own name", "email address or a phone number", "1 date could not be read"):
            self.assertIn(words, first)
        self.assertNotIn("invented_person@invented-host.test", self.found() + self.text("threads/invented_small_gyms.txt"))
        hints = self.found().split("## Lines of a post that end in a question mark")[1]
        self.assertIn("This?", hints)
        self.assertNotIn("Fourth?", hints)

    def test_a_calm_run(self):
        self.ready()
        first = self.first()
        for words in ("were not read", "no facts file", "days ago", "in part", "without labels", "needs no review"):
            self.assertNotIn(words, first)

    def test_unlabelled_comments_and_ages(self):
        self.read(doc(post("One", "a", date="5 days ago"), comment("b")))
        self.prepare()
        self.assertIn("every comment counts as an answer", self.first())
        self.assertIn("1 date is an age counted back from 2026-12-30", self.first())


class ListeningTest(Folder):
    def setUp(self) -> None:
        super().setUp()
        self.read(doc(post(SYNC, "a", YOGA), *room()))
        self.listen = self.path("listen")
        os.makedirs(self.listen)

    def put(self, **more) -> None:
        with open(os.path.join(self.listen, to.LISTENING_FILE), "w", encoding="utf-8") as f:
            json.dump({"tool": to.LISTENING_TOOL, "made": "2026-12-29", "fingerprint": "abc", "threads": [
                {"thread": "t-39139689c9", "community": YOGA, "title": SYNC, "date": "2026-12-01"},
                {"thread": "t-6b658aee47", "community": STUDIO, "title": "Which booking software for a new studio?", "date": "2026-12-02"},
                {"thread": "t-0000000000", "community": STUDIO, "title": "Nothing asked", "date": ""}],
                "points": [{"thread": "t-39139689c9", "kind": k, "quote": "secret words"} for k in ("question", "advice", "problem", "question")]
                + [{"thread": "t-6b658aee47", "kind": "question", "quote": "x"}, {"thread": "t-0000000000", "kind": "praise", "quote": "x"}], **more}, f)

    def test_hints(self):
        self.put()
        self.prepare("--listening", self.listen)
        self.assertEqual((self.counted(SYNC)["in_listening"], self.counted(SYNC)["listening_kinds"]), ("yes", ["problem: 1", "question: 2", "advice: 1"]))
        self.assertEqual((self.counted(ROOM)["in_listening"], self.counted(ROOM)["listening_kinds"]), ("no", []))
        section = self.found().split("## In the listening run and not brought here")[1].split("\n## ")[0]
        for words in ("t-6b658aee47", "Which booking software for a new studio?", "2026-12-02", "Bring them if they are worth a look. This tool reads the same text files."):
            self.assertIn(words, section)
        self.assertNotIn("t-0000000000", section)
        self.assertEqual(self.data()["set"]["listening"], {"made": "2026-12-29", "fingerprint": "abc", "threads": 3, "in_this_set": 1, "not_brought": ["t-6b658aee47"]})
        self.assertNotIn("Which booking software", self.text(to.STORE_FILE))
        self.assertNotIn("secret words", self.text(to.STORE_FILE) + self.found())

    def test_refusals(self):
        self.refused("prepare", "--out", self.out, "--listening", self.listen)
        self.put(tool="something-else")
        self.refused("prepare", "--out", self.out, "--listening", self.listen)
        self.write("listen/" + to.LISTENING_FILE, "no json")
        self.refused("prepare", "--out", self.out, "--listening", self.listen)

    def test_without_it(self):
        self.prepare()
        self.assertEqual((self.counted()["in_listening"], self.counted()["listening_kinds"]), ("", []))


class CarryTest(Folder):
    """What stays of a review when prepare runs again, and in a later run."""

    def later(self, *blocks, rules=RULES, options=()) -> dict:
        """A second folder that follows the first one. Returns the entry of the thread."""
        self.earlier, self.out = self.out, self.path("later")
        self.read(doc(*(blocks or room())), "--seen", "2026-12-30", name="later.txt")
        if rules:
            self.rules(rules)
        self.facts()
        self.printed = self.prepare("--previous", self.earlier, *options)
        return self.review()["threads"][0]

    def filled(self) -> dict:
        return {"skip": "", **json.loads(json.dumps(FULL))}

    def test_the_same_folder(self):
        self.ready()
        review = self.fill({}, audience="Owners", ask=["Why?"], notes="Mine")
        self.prepare("--own", "Fernbook")
        now = self.review()
        self.assertEqual((now["threads"], now["communities"], now["audience"], now["ask"], now["notes"]),
                         (review["threads"], review["communities"], "Owners", ["Why?"], "Mine"))
        self.assertEqual(self.json("03_review.old-1.json"), review)
        self.prepare()
        self.assertTrue(os.path.exists(os.path.join(self.out, "03_review.old-2.json")))

    def test_a_new_comment(self):
        self.ready()
        self.read(doc(*room(comment("Another answer", who="B"))), "--replace")
        self.prepare()
        entry = self.review()["threads"][0]
        self.assertEqual((entry["question"], entry["add"], entry["cover"]), (QUESTION, CAN, COVER))
        self.assertEqual(entry["answer"], {"state": "", "quote": "", "gap": ""})
        section = self.found().split("## Review the answer again")[1].split("\n## ")[0]
        self.assertIn("1 new comment, 0 comments gone, the text of the post is the same", section)

    def test_a_later_run_with_the_same_thread(self):
        self.ready()
        self.fill({}, audience="Owners", ask=["Why?"], notes="Mine")
        entry = self.later()
        entry.pop("thread")
        self.assertEqual(entry, self.filled())
        now = self.review()
        self.assertEqual((now["audience"], now["ask"], now["notes"]), ("Owners", [], ""))
        self.assertEqual({k: now["communities"][0][k] for k in CONDITIONS}, CONDITIONS)
        self.assertNotIn("Review the answer again", self.found())

    def test_a_later_run_with_a_comment_gone(self):
        self.ready(*room(comment("Another answer", who="B")))
        self.assertEqual(self.later()["answer"]["state"], "")
        self.assertIn("0 new comments, 1 comment gone", self.found())

    def test_a_later_run_with_another_post_text(self):
        self.ready()
        self.assertEqual(self.later(post(ROOM, f"Edited: {ROOM_ASKS}?"), room()[1])["answer"]["state"], "")
        self.assertIn("the text of the post changed", self.found())

    def test_rules_that_changed(self):
        self.ready()
        self.later(rules=RULES + " New.")
        self.assertEqual(self.review()["communities"][0]["lines"], [])
        self.assertIn(f"The rules text of {STUDIO} changed: read it again", self.found())

    def test_rules_that_were_not_brought_again(self):
        self.ready()
        self.later(rules="")
        self.assertEqual(self.review()["communities"][0], {"community": STUDIO, "rules_read": False, "lines": [], "not_said": [], "stance": "", "why": ""})

    def test_an_earlier_folder_with_forgotten_texts(self):
        self.ready()
        self.finalize()
        self.ok("forget", "--out", self.out, "--all-text")
        self.assertEqual(self.later()["question"]["asked"], "")
        self.assertIn("were forgotten", self.printed)
        self.fill({ROOM: FULL}, {STUDIO: CONDITIONS})
        self.finalize()
        self.assertEqual([(r["in_last"], r["changed"], r["status_last"]) for r in self.sheet(to.CHANGES_CSV)], [("yes", "", "ready, with conditions")])

    def test_gone_threads_are_named(self):
        self.ready(*room(), post("Gone one", "a"))
        self.later()
        self.assertIn(to.GONE_WORDS, self.found())
        self.assertIn(to.thread_id(STUDIO, "Gone one"), self.found())

    def test_bad_earlier_folders(self):
        self.ready()
        self.refused("prepare", "--out", self.out, "--previous", self.out)
        self.refused("prepare", "--out", self.out, "--previous", self.path("nowhere"))
        first, self.out = self.out, self.path("raw")
        self.read(doc(*room()))
        self.refused("prepare", "--out", first, "--previous", self.out)


class CheckTest(Folder):
    """What check and finalize refuse."""

    def setUp(self) -> None:
        super().setUp()
        self.ready(*room(comment("It did not help me at all", who="OP"), comment("Write to me at invented_person@invented-host.test now", who="B"), comment(f"Ask u/{USER_1} about it", who="B"),
                         comment("Same here", who="B")), post("Quiet one", "Any ideas for this?", GYMS, date="2026-12-20"))
        self.fill({"Quiet": {"question": {"asked": "yes", "quote": "Any ideas for this", "need": "Ideas"}, "answer": NO_ANSWER, "add": ASK_TEAM, "cover": []}})
        self.good = self.review()

    def bad(self, change, *words, command: str = "finalize", count: int = 0) -> str:
        """Change the good review, and look for the words in what is refused."""
        review = json.loads(json.dumps(self.good))
        by_id = {t["thread"]: t for t in review["threads"]}
        change(review, by_id[self.id_of(ROOM)], next(c for c in review["communities"] if c["community"] == STUDIO))
        self.save(review)
        err = self.problems(command=command)
        for w in words:
            self.assertIn(w, err)
        if count:
            self.assertEqual(err.count("\n- "), count, err)
        self.assertFalse(os.path.exists(os.path.join(self.out, to.RESULT_FILE)))
        return err

    def fine(self, change) -> None:
        review = json.loads(json.dumps(self.good))
        change(review, next(t for t in review["threads"] if t["thread"] == self.id_of(ROOM)), next(c for c in review["communities"] if c["community"] == STUDIO))
        self.save(review)
        self.ok("check", "--out", self.out)
        self.finalize()
        to.remove_files(self.out, to.RESULTS)

    def test_the_good_one(self):
        self.assertIn("No problem", self.ok("check", "--out", self.out))
        self.finalize()

    def test_a_stale_set(self):
        for step in (lambda: self.read(doc(post("New", "a")), name="n.txt"), lambda: self.rules(community=GYMS), lambda: self.facts("x", name="n.txt")):
            step()
            self.assertIn("Run prepare again", self.refused("check", "--out", self.out))
            self.assertIn("Run prepare again", self.refused("finalize", "--out", self.out))
            self.prepare("--own", "Fernbook")

    def test_what_the_tool_wrote(self):
        self.bad(lambda r, t, c: r["run"].update(fingerprint="0"), "fingerprint", count=1)
        self.bad(lambda r, t, c: r["run"].update(made="2026-01-01"), "`run` was changed", count=1)
        self.bad(lambda r, t, c: r.pop("run"), "`run` is missing", count=1)
        self.bad(lambda r, t, c: c.update(rules_read=False), STUDIO, "`rules_read` was changed", count=1)
        self.bad(lambda r, t, c: t.update(thread="t-1"), "t-1", self.id_of(ROOM), count=2)
        self.bad(lambda r, t, c: c.update(community="r/other"), "r/other", STUDIO, count=2)

    def test_entries_missing_or_twice(self):
        self.bad(lambda r, t, c: r["threads"].remove(t), self.id_of(ROOM), "missing", count=1)
        self.bad(lambda r, t, c: r["threads"].append(t), self.id_of(ROOM), "twice", count=1)
        self.bad(lambda r, t, c: r["communities"].remove(c), STUDIO, "missing", count=1)
        self.bad(lambda r, t, c: r["communities"].append(c), STUDIO, "twice", count=1)

    def test_fields_at_every_level(self):
        for pick in (lambda r, t, c: r, lambda r, t, c: t, lambda r, t, c: c, lambda r, t, c: t["question"], lambda r, t, c: t["answer"], lambda r, t, c: t["add"], lambda r, t, c: c["lines"][0]):
            self.bad(lambda *a: pick(*a).update(extra=1), "extra", "is no field", count=1)
            for name in list(pick(self.good, next(t for t in self.good["threads"] if t["thread"] == self.id_of(ROOM)), next(c for c in self.good["communities"] if c["community"] == STUDIO))):
                if name not in ("fingerprint", "made"):
                    self.bad(lambda *a: pick(*a).pop(name), f"`{name}` is missing")

    def test_wrong_types_do_not_break_it(self):
        for value in (None, 3, "x", [], {}, [1], [None], {"a": 1}, True):
            for field in ("communities", "threads", "audience", "ask", "notes", "run"):
                self.save({**self.good, field: value})
                self.assertIn(self.main("check", "--out", self.out)[0], (0, 2))
            for name in ("skip", "question", "answer", "add", "cover"):
                self.save({**self.good, "threads": [{**t, name: value} for t in self.good["threads"]]})
                self.assertIn(self.main("finalize", "--out", self.out)[0], (0, 2))
            for name in ("lines", "not_said", "stance", "why"):
                self.save({**self.good, "communities": [{**c, name: value} for c in self.good["communities"]]})
                self.assertIn(self.main("finalize", "--out", self.out)[0], (0, 2))
        self.save([1])
        self.refused("check", "--out", self.out)
        self.write("out/" + to.REVIEW_FILE, "{no json")
        self.refused("check", "--out", self.out)

    def test_a_community_without_rules(self):
        for field, value in (("lines", [LIMIT]), ("not_said", ["links"]), ("stance", "open"), ("why", "Because")):
            self.bad(lambda r, t, c: next(x for x in r["communities"] if x["community"] == GYMS).update({field: value}), GYMS, field, "nobody brought the rules", count=1)

    def test_lines(self):
        def line(**more):
            return lambda r, t, c: c["lines"][0].update(more)
        self.bad(line(about="price"), STUDIO, "line 1", '"price"')
        self.bad(line(says="maybe"), "line 1", '"maybe"')
        self.bad(line(quote=""), "`quote` is empty")
        self.bad(line(quote="Vendors may answer anything they like"), "does not hold", "word 4", '"anything"', '"questions"')
        self.bad(line(quote="Vendors may"), "2 words")
        self.bad(line(quote=ROOM_ANSWER), "does not hold")
        self.bad(lambda r, t, c: c["lines"].append(dict(LIMIT, quote=LIMIT["quote"].upper())), "stands twice", count=1)
        self.fine(lambda r, t, c: c["lines"].append(dict(LIMIT, about="other")))

    def test_topics(self):
        self.bad(lambda r, t, c: c.update(not_said=["links"]), '"ai text" is not reviewed yet', count=1)
        self.bad(lambda r, t, c: c["not_said"].append("links"), "twice", count=1)
        self.bad(lambda r, t, c: c["not_said"].append("affiliation"), "in a line and in `not_said`", count=1)
        self.bad(lambda r, t, c: c["not_said"].append("other"), "none of the four topics", count=1)
        self.save(json.loads(json.dumps(self.good)))
        self.fill({}, {STUDIO: {"not_said": []}})
        self.ok("check", "--out", self.out)

    def test_stances(self):
        self.bad(lambda r, t, c: c.update(stance="maybe"), '"maybe"', count=1)
        self.bad(lambda r, t, c: c.update(stance=""), "no `stance`", count=1)
        self.bad(lambda r, t, c: c.update(stance="closed"), "`closed` needs a line", count=1)
        self.bad(lambda r, t, c: c.update(stance="open"), "`open` does not go", count=1)
        self.bad(lambda r, t, c: c.update(OPEN, stance="conditions"), "`conditions` needs a line", count=1)
        self.bad(lambda r, t, c: c.update(lines=[dict(BAR, about="links")], not_said=["self-promotion", "affiliation", "ai text"], stance="closed"), "`closed` needs a line", count=1)
        self.bad(lambda r, t, c: c.update(why=""), "`why` is empty", command="check", count=1)
        self.bad(lambda r, t, c: c.update(why="x" * 201), "201 characters", count=1)
        self.bad(lambda r, t, c: c.update(why='It says "never ever promote here"'), "quotation marks", count=1)
        for entry in (OPEN, CLOSED, ASK_FIRST, dict(CONDITIONS, why='They "may answer questions" there. ' + "x" * 160)):
            self.fine(lambda r, t, c: c.update(entry))

    def test_skip(self):
        self.bad(lambda r, t, c: t.update(skip="boring", question=to.EMPTY_PARTS["question"], answer=to.EMPTY_PARTS["answer"], add=to.EMPTY_PARTS["add"], cover=[]), '"boring"', count=1)
        self.bad(lambda r, t, c: t.update(skip="off topic"), "question", "`skip`", count=1)
        self.fine(lambda r, t, c: t.update(skip="off topic", question=to.EMPTY_PARTS["question"], answer=to.EMPTY_PARTS["answer"], add=to.EMPTY_PARTS["add"], cover=[]))

    def test_not_reviewed_yet(self):
        self.save({**self.good, "threads": [to.empty_thread(t["thread"]) for t in self.good["threads"]],
                   "communities": [{**c, "lines": [], "not_said": [], "stance": "", "why": ""} for c in self.good["communities"]]})
        self.assertIn("0 of 1 thread reviewed", self.ok("check", "--out", self.out))
        self.assertEqual(self.problems().count("not reviewed yet"), 3)

    def test_the_chain_of_a_thread(self):
        empty = to.EMPTY_PARTS
        for command in ("check", "finalize"):
            for change, words in (
                    (lambda t: t["question"].update(asked="maybe"), ("question.asked", '"maybe"')), (lambda t: t["question"].update(asked=""), ("question.asked", "is empty")),
                    (lambda t: t["question"].update(quote=""), ("question.quote", "is empty")), (lambda t: t["question"].update(need=""), ("question.need", "is empty")),
                    (lambda t: t["question"].update(need="x" * 201), ("question.need", "201 characters")),
                    (lambda t: t.update(answer=empty["answer"], add=empty["add"], cover=[]), ("answer.state", "is empty")),
                    (lambda t: t["answer"].update(state="good"), ("answer.state", '"good"')), (lambda t: t["answer"].update(quote=""), ("answer.quote", "is empty")),
                    (lambda t: t["answer"].update(gap=""), ("answer.gap", "is empty")), (lambda t: t["answer"].update(state="missing", gap="x" * 201), ("answer.gap", "201")),
                    (lambda t: t.update(add=empty["add"], cover=[]), ("add.can", "is empty")), (lambda t: t["add"].update(can="perhaps"), ("add.can", '"perhaps"')),
                    (lambda t: t["add"].update(quote=""), ("add.quote", "is empty")), (lambda t: t["add"].update(what=""), ("add.what", "is empty")),
                    (lambda t: t["add"].update(can="ask"), ("add.quote", "stay empty")), (lambda t: t.update(add=CANNOT), ("cover", "stay empty")),
                    (lambda t: t.update(add=dict(CANNOT, what=""), cover=[]), ("add.what", "is empty")), (lambda t: t.update(cover=[]), ("cover", "1 to 6 points"))):
                self.bad(lambda r, t, c: change(t), self.id_of(ROOM), STUDIO, *words, command=command, count=1)

    def test_what_has_to_stay_empty(self):
        self.bad(lambda r, t, c: t["question"].update(asked="no"), "question.quote", "question.need", "answer", "add", "cover", "stay empty", count=1)
        self.bad(lambda r, t, c: t["answer"].update(state="settled"), "answer.gap", "add", "cover", "stay empty", count=1)
        self.bad(lambda r, t, c: t["answer"].update(state="none"), "answer.quote", "answer.gap", "stay empty", "answers are stored", count=2)
        nothing = {"question": {"asked": "no", "quote": "", "need": ""}, "answer": to.EMPTY_PARTS["answer"], "add": to.EMPTY_PARTS["add"], "cover": []}
        self.fine(lambda r, t, c: t.update(nothing))
        self.fine(lambda r, t, c: t.update(answer={"state": "settled", "quote": ROOM_ANSWER, "gap": ""}, add=to.EMPTY_PARTS["add"], cover=[]))
        self.fine(lambda r, t, c: t.update(add=ASK_TEAM))
        self.fine(lambda r, t, c: t.update(add=ASK_TEAM, cover=[]))
        self.fine(lambda r, t, c: t.update(add=CANNOT, cover=[]))

    def test_states_and_the_number_of_answers(self):
        quiet = self.id_of("Quiet")
        for state in ("missing", "partial"):
            self.bad(lambda r, t, c: next(x for x in r["threads"] if x["thread"] == quiet).update(answer=dict(PARTIAL, state=state)), quiet, "no answer is stored")

    def test_the_quote_of_a_question(self):
        def quote(words):
            return lambda r, t, c: t["question"].update(quote=words)
        self.bad(quote(ROOM_ANSWER), "question.quote", "comment 1", count=1)
        self.bad(quote("how do I stop double payments"), "word 6", '"payments"', '"bookings"', count=1)
        self.bad(quote(f"{ROOM} So how do I"), "may not run from a title into a text", count=1)
        self.bad(quote("double bookings"), "2 words", count=1)
        self.bad(quote("ow do I stop double"), "question.quote", count=1)
        self.fine(quote("It did not help me at all"))
        self.fine(quote(ROOM))
        self.fine(quote("HOW   do i\nstop double"))

    def test_the_quote_of_an_answer(self):
        def quote(words):
            return lambda r, t, c: t["answer"].update(quote=words)
        self.bad(quote(ROOM_ASKS), "answer.quote", "stands in the post", count=1)
        self.bad(quote("something nobody ever wrote"), "answer.quote", count=1)
        self.bad(quote("Write to me at invented_person@invented-host.test"), "email address", count=1)
        self.bad(quote("Ask [user] about it"), "[user]", count=1)
        self.bad(quote(f"Ask u/{USER_1} about it"), "[user]", count=1)
        self.fine(quote("it did not help"))
        self.fine(quote("Same here"))          # the whole text, though it is short

    def test_the_quote_of_what_we_add(self):
        def quote(words):
            return lambda r, t, c: t["add"].update(quote=words)
        self.bad(quote("A room can be painted in every colour"), "add.quote", "word 5", count=1)
        self.bad(quote(ROOM_ANSWER), "add.quote", count=1)
        self.fine(quote("is a booking tool. A room can be shared"))     # over a line break

    def test_a_quote_that_is_too_long(self):
        self.facts(" ".join(f"w{n}" for n in range(50)), name="long.txt")
        self.prepare("--own", "Fernbook")
        self.good = self.review()
        self.bad(lambda r, t, c: t["add"].update(quote=" ".join(f"w{n}" for n in range(41))), "41 words", count=1)
        self.fine(lambda r, t, c: t["add"].update(quote=" ".join(f"w{n}" for n in range(40))))

    def test_without_a_facts_text(self):
        self.out = self.path("none")
        self.read(doc(*room()), "--seen", "2026-12-28")
        self.prepare()
        self.fill({ROOM: FULL})
        self.assertIn("no facts text", self.problems())
        self.fill({ROOM: dict(FULL, add=ASK_TEAM)})
        self.finalize()

    def test_cover(self):
        def cover(*points):
            return lambda r, t, c: t.update(cover=list(points))
        self.bad(cover(*[f"One good point {n}" for n in range(7)]), "7 points", count=1)
        self.bad(cover("Two words"), "point 1", "2 words", count=1)
        self.bad(cover("Fine point here", " ".join(["word"] * 31)), "point 2", "31 words", count=1)
        for address in ("https://example.com", "HTTP://example.com", "www.example.com"):
            self.bad(cover(f"Look at {address} now please"), "web address", count=1)
        self.bad(cover("Ask [user] about it"), "[user]", count=1)
        self.bad(cover(f"Ask u/{USER_1} about it"), "[user]", count=1)
        self.bad(cover("Write to invented_person@invented-host.test for it"), "email address", count=1)
        self.bad(cover("Call us on 555 0100 200 today"), "phone number", count=1)
        self.bad(cover(5), "point 1 is no text", count=1)
        self.bad(cover(""), "point 1 is no text", count=1)
        self.bad(cover('Say "this was never said anywhere" to them'), "quotation marks", count=1)
        self.fine(cover(" ".join(["word"] * 30), "One two three"))

    def test_quoted_words_in_the_lines(self):
        for part, field in (("question", "need"), ("answer", "gap"), ("add", "what")):
            self.bad(lambda r, t, c: t[part].update({field: "They say \u201cwords that nobody wrote\u201d here"}), f"{part}.{field}", "quotation marks", count=1)
            for words in ('"a shared spreadsheet"', '"say so in the first line"', '"must not claim a phone app"', '"two words"'):
                self.fine(lambda r, t, c: t[part].update({field: f"They say {words} here"}))

    def test_all_problems_at_once(self):
        def change(r, t, c):
            c.update(stance="maybe", why="")
            t["question"].update(quote="nobody said this", need="")
            t["answer"].update(state="good")
            t["add"].update(can="perhaps")
            t.update(cover=["no"])
            r["threads"].pop(next(n for n, x in enumerate(r["threads"]) if x is not t))
        err = self.bad(change, "maybe", "`why`", "question.quote", "question.need", "answer.state", "add.can", "point 1", self.id_of("Quiet"), "nothing was written")
        self.assertEqual(err.count("\n- "), 8, err)

    def test_check_of_one_community(self):
        review = json.loads(json.dumps(self.good))
        for t in review["threads"]:
            t["question"]["need"] = ""
        self.save(review)
        self.assertEqual(self.problems(command="check").count("\n- "), 2)
        err = self.problems("--community", "invented_small_gyms", command="check")
        self.assertEqual(err.count("\n- "), 1)
        self.assertIn(GYMS, err)
        self.refused("check", "--out", self.out, "--community", YOGA)

    def test_check_writes_nothing(self):
        before = {n: os.path.getmtime(os.path.join(self.out, n)) for n in os.listdir(self.out)}
        self.ok("check", "--out", self.out)
        self.assertEqual(before, {n: os.path.getmtime(os.path.join(self.out, n)) for n in os.listdir(self.out)})


class StatusTest(Folder):
    def test_every_row_and_the_first_wins(self):
        def of(closed="no", recent="yes", skip="", asked="yes", state="partial", can="yes", stance="open", rules=True):
            entry = {"skip": skip, "question": {"asked": asked}, "answer": {"state": state}, "add": {"can": can}}
            return to.status_of({"closed": closed, "recent": recent}, entry, stance, rules)
        for more, status, steps in (
                (dict(skip="other", closed="yes"), "left out", []), (dict(closed="yes", recent="no"), "closed to comments", []), (dict(recent="no", asked="no"), "not recent", []),
                (dict(asked="no", stance="closed"), "no open question", []), (dict(state="settled", can="", stance="closed"), "already answered", []),
                (dict(can="no", stance="closed"), "nothing to add", []), (dict(stance="closed", recent="not sure"), "rules bar it", []),
                (dict(recent="not sure", rules=False, stance="", can="ask"), "date to check", ["date to check", "rules not read", "ask the team"]),
                (dict(recent="not known"), "date to check", ["date to check"]), (dict(rules=False, stance=""), "rules not read", ["rules not read"]),
                (dict(can="ask", stance="ask"), "ask the team", ["ask the team", "ask the moderators"]), (dict(stance="ask"), "ask the moderators", ["ask the moderators"]),
                (dict(stance="conditions"), "ready, with conditions", []), ({}, "ready", []), (dict(closed="not said", state="none"), "ready", [])):
            self.assertEqual(of(**more), (status, steps), more)

    def test_a_thread_without_rules_is_never_put_forward(self):
        self.read(doc(*room()), "--seen", "2026-12-28")
        self.facts()
        self.prepare()
        self.fill({ROOM: FULL})
        self.finalize()
        row = self.row()
        self.assertEqual((row["group"], row["status"], row["open_steps"], row["rules_read"], row["stance"]), ("one step away", "rules not read", "rules not read", "no", ""))
        self.assertEqual(row["next_step"], "A person opens the rules of the community and brings them.")

    def test_a_thread_that_needs_no_review(self):
        self.ready(*room(closed="yes"), entry={})
        self.finalize()
        self.assertEqual((self.row()["status"], self.row()["asked"]), ("closed to comments", ""))
        self.assertEqual(self.result()["counts"]["reviewed"], 0)
        self.fill({ROOM: dict(FULL, cover=[])})
        self.assertIn("cover", self.problems())
        self.fill({ROOM: FULL})
        self.finalize()
        self.assertEqual((self.row()["status"], self.row()["asked"]), ("closed to comments", "yes"))

    def test_the_order(self):
        def asks(n, day="2026-12-20", answers=1, **keys):
            return (post(f"T{n}", f"So {ROOM_ASKS}?", date=day, **keys),) + tuple(comment(f"{ROOM_ANSWER} {n} {i}", who="A") for i in range(answers))
        blocks = asks(1, answers=2) + asks(2, "2026-12-10") + asks(3, "2026-12-15") + asks(4, "soon") + asks(5, "2026-12-15") + asks(6, closed="yes") + asks(7) + asks(8)
        self.read(doc(*blocks), "--seen", "2026-12-28")
        self.rules()
        self.facts()
        self.prepare()
        self.fill({**{f"T{n}": FULL for n in (1, 2, 3, 4, 5)}, "T6": {}, "T7": {"skip": "other"}, "T8": dict(FULL, add=ASK_TEAM)}, {STUDIO: CONDITIONS})
        self.finalize()
        equal = sorted(("T3", "T5"), key=lambda t: self.id_of(t))
        self.assertEqual([r["title"] for r in self.sheet(to.THREADS_CSV)], equal + ["T2", "T1", "T8", "T4", "T6", "T7"])
        self.assertEqual([r["thread"] for r in self.result()["threads"]], [r["thread"] for r in self.sheet(to.THREADS_CSV)])
        counts = self.result()["counts"]
        self.assertEqual((counts["put_forward"], counts["one_step_away"], counts["not_now"], counts["reviewed"]), (4, 2, 2, 7))
        self.assertEqual(list(counts["statuses"]), list(to.STATUSES))
        self.assertEqual((counts["statuses"]["ready"], counts["statuses"]["ready, with conditions"]), (0, 4))


class OutputTest(Folder):
    def kinds(self) -> list:
        return [r["kind"] for r in self.sheet(to.NOTES_CSV)]

    def test_the_notes(self):
        self.ready()
        self.finalize()
        rows = self.sheet(to.NOTES_CSV)
        self.assertEqual([(r["kind"], r["text"], r["about"], r["says"], r["source"], r["voice"]) for r in rows[:-3]], [
            ("question", ROOM_ASKS, "", "", "thread", "note"), ("need", QUESTION["need"], "", "", "review", "agent"),
            ("closest answer", ROOM_ANSWER, "", "", "thread", "note"), ("gap", PARTIAL["gap"], "", "", "review", "agent"),
            ("we can add", CAN["what"], "", "", "review", "agent"), ("basis", CAN["quote"], "", "", "facts", "company"),
            ("cover", COVER[0], "", "", "review", "agent"), ("cover", COVER[1], "", "", "review", "agent"),
            ("rule", "Vendors may answer questions but may not start\nthreads", "self-promotion", "limits", "rules", "note"),
            ("rule", SAY_SO["quote"], "affiliation", "asks", "rules", "note"),
            ("rules silent", "The rules that were brought say nothing on: links, ai text.", "", "", "tool", "tool")])
        self.assertEqual([r["text"] for r in rows[-3:]], ["Say in the answer itself that you work for Fernbook."] + to.DISCLOSE)
        self.assertTrue(all(r["status"] == "ready, with conditions" and r["title"] == ROOM for r in rows))
        self.assertEqual(self.result()["answer_notes"], [{k: v for k, v in r.items()} for r in rows])

    def test_pasted_words_have_the_voice_of_the_writer(self):
        self.read(doc(*room()), "--seen", "2026-12-28", how="pasted")
        self.rules(how="permitted")
        self.facts()
        self.prepare()
        self.fill({ROOM: FULL}, {STUDIO: CONDITIONS})
        self.finalize()
        voices = {r["kind"]: r["voice"] for r in self.sheet(to.NOTES_CSV)}
        self.assertEqual((voices["question"], voices["closest answer"], voices["rule"]), ("writer", "writer", "writer"))
        self.assertEqual(self.sheet(to.RULES_CSV)[0]["voice"], "writer")
        self.assertEqual(next(r["text"] for r in self.sheet(to.NOTES_CSV) if r["kind"] == "disclose"), "Say in the answer itself which company you work for.")

    def test_no_answer_and_a_question_for_the_team(self):
        self.ready(room()[0], entry=dict(FULL, answer=NO_ANSWER, add=ASK_TEAM, cover=[]), stance=ASK_FIRST)
        self.finalize()
        self.assertEqual(self.kinds(), ["question", "need", "gap", "ask the team", "rules silent", "disclose", "disclose", "disclose"])
        gap = self.sheet(to.NOTES_CSV)[2]
        self.assertEqual((gap["text"], gap["source"], gap["voice"]), ("No answer is stored.", "tool", "tool"))
        self.assertIn("Still open: ask the team; ask the moderators.", self.text(to.RESULT_MD))

    def test_no_notes_for_a_thread_that_is_not_now(self):
        self.ready(stance=CLOSED)
        self.finalize()
        self.assertEqual((self.row()["status"], self.kinds()), ("rules bar it", []))

    def test_the_sheets_have_their_columns_and_marks(self):
        self.ready(*room(link=LINK, comments=4), post("=SUM(1)", "-a", GYMS, closed="yes", date="2026-12-01"), options=("--own", "Fernbook", "--rival", "Tidewell"))
        self.finalize()
        for name, columns in ((to.THREADS_CSV, to.THREAD_COLUMNS), (to.COMMUNITIES_CSV, to.COMMUNITY_COLUMNS), (to.RULES_CSV, to.RULE_COLUMNS), (to.NOTES_CSV, to.NOTE_COLUMNS)):
            with open(os.path.join(self.out, name), "rb") as f:
                self.assertTrue(f.read().startswith(b"\xef\xbb\xbf"))
            self.assertEqual(list(self.sheet(name)[0]), columns)
        self.assertFalse(os.path.exists(os.path.join(self.out, to.CHANGES_CSV)))
        self.assertEqual(self.row("SUM")["title"], "'=SUM(1)")
        row = self.row(ROOM)
        self.assertEqual([row[k] for k in ("link", "how", "file", "seen", "comments", "answers", "comments_said", "brought", "not_brought", "closed", "own_named", "rivals_named", "in_listening",
                                           "needs_review", "skip", "asked", "answer_state", "can_add", "stance", "rules_read", "new", "open_steps")],
                         [LINK, "notes", "threads.txt", "2026-12-28", "1", "1", "4", "part", "3", "not said", "0", "", "", "yes", "", "yes", "partial", "yes", "conditions", "yes", "", ""])

    def test_the_communities(self):
        self.ready(*room(), post("Other", "a", GYMS, closed="yes"), stance=dict(CONDITIONS, lines=[LIMIT, SAY_SO, {"about": "other", "says": "asks", "quote": "Be kind to everybody"}]))
        self.finalize("--today", "2027-01-02")
        gyms, studio = self.sheet(to.COMMUNITIES_CSV)
        self.assertEqual([studio[k] for k in ("community", "threads", "put_forward", "one_step_away", "not_now", "rules_read", "rules_how", "rules_seen", "rules_age_days", "rules_file", "lines",
                                              "bars", "limits", "asks", "allows", "not_said", "rules_since_last")],
                         [STUDIO, "1", "1", "0", "0", "yes", "notes", "2026-12-30", "3", "rules-invented_studio_owners.txt", "3", "0", "1", "2", "0", "links; ai text", ""])
        self.assertEqual((gyms["community"], gyms["rules_read"], gyms["rules_age_days"], gyms["not_now"]), (GYMS, "no", "", "1"))
        self.assertEqual([r["about"] for r in self.sheet(to.RULES_CSV)], ["self-promotion", "affiliation", "other"])

    def test_the_result_file(self):
        self.ready()
        self.finalize()
        self.assertEqual(set(self.result()), set("tool version today made fingerprint audience ask notes options counts cautions what_it_shows reddit_says reddit_says_on_answering outside_reddit hows "
                                                 "files rules_files facts_files threads communities rules answer_notes changes previous_made listening".split()))
        result = self.result()
        self.assertEqual((result["options"], result["changes"], result["listening"]), ({"own": "Fernbook", "rivals": [], "recent_days": 30}, None, None))
        self.assertIsInstance(result["threads"][0]["open_steps"], list)
        self.assertIn("at most 30 days", result["what_it_shows"][4])
        self.assertTrue(all(set(c) == {"n", "text"} for c in result["cautions"]))

    def test_the_report_file(self):
        self.ready()
        self.finalize()
        text = self.text(to.RESULT_MD)
        for heading in ("Check before you use it", "What this list can and cannot show", "What Reddit's pages say", "What Reddit's pages say on answering as a business", "Outside Reddit's own rules",
                        "Put forward", "One step away", "Not now", "The communities and their rules", "How the run was made"):
            self.assertIn(f"\n## {heading}\n", text)
        for line in to.REDDIT_SAYS + to.REDDIT_SAYS_ON_ANSWERING + to.OUTSIDE_REDDIT + [to.NOTES_LINE]:
            self.assertIn(line, text)
        self.assertNotIn("{", text)

    def test_finalize_can_run_again(self):
        self.ready()
        self.finalize()
        before = self.text(to.RESULT_FILE)
        self.finalize()
        self.assertEqual(self.text(to.RESULT_FILE), before)


class CautionTest(Folder):
    def numbers(self) -> list:
        self.finalize()
        return [c["n"] for c in self.result()["cautions"]]

    def said(self, n: int) -> str:
        return " / ".join(c["text"] for c in self.result()["cautions"] if c["n"] == n)

    def test_a_calm_run(self):
        self.read(doc(*room(comments=1)), "--seen", "2026-12-28", "--raw", self.write("raw.txt", doc(*room(comments=1))), how="pasted")
        self.rules(how="permitted")
        self.facts()
        self.prepare("--own", "Fernbook")
        self.fill({ROOM: FULL}, {STUDIO: CONDITIONS})
        self.assertEqual(self.numbers(), [13, 13, 19])
        self.assertIn(OWNER, self.said(13))

    def test_a_run_with_much_to_say(self):
        self.read(doc(*room(comment(f"Fernbook, says u/{USER_1}", who="WE"), comments=9), post("No date", "a", GYMS), comment("invented_person@invented-host.test"),
                      post("Skipped", "a", GYMS, date="5 days ago"), post("Shut", "a", GYMS, closed="yes", date="soon")), "--seen", "2026-12-22", how="pasted")
        self.rules(RULES, "--seen", "2026-10-01")
        self.prepare()
        self.fill({ROOM: dict(FULL, add=ASK_TEAM), "No date": {"question": {"asked": "no", "quote": "", "need": ""}}, "Skipped": {"skip": "off topic"}}, {STUDIO: CONDITIONS})
        self.assertEqual(sorted(set(self.numbers())), [1, 2, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 17, 19])
        self.assertEqual(self.numbers(), sorted(self.numbers()))
        for n, words in ((1, "(3 threads)"), (2, "the lines are the note taker's words, and not those of the community"), (4, "2026-12-22"), (5, "2 threads"), (6, "1 thread was brought in part"),
                         (6, "3 threads do not say"), (7, "every comment counts as an answer"), (8, "already wrote there"), (12, "cannot name the company"), (14, "2026-12-22"),
                         (15, "off topic 1"), (15, "1 thread needed no review"), (17, "1 mention")):
            self.assertIn(words, self.said(n))

    def test_the_limits_in_days(self):
        for seen, rules_seen, expected in (("2026-12-23", "2026-10-01", set()), ("2026-12-22", "2026-09-30", {3, 4})):
            self.out = self.path(seen)
            self.read(doc(*room()), "--seen", seen)
            self.rules(RULES, "--seen", rules_seen)
            self.facts()
            self.prepare()
            self.fill({ROOM: FULL}, {STUDIO: CONDITIONS})
            self.assertEqual(set(self.numbers()) & {3, 4}, expected)

    def test_many_in_one_community(self):
        for n, there in ((3, False), (4, True)):
            self.out = self.path(f"out{n}")
            self.read(doc(*sum((room(title=f"T{i}") for i in range(n)), ())), "--seen", "2026-12-28")
            self.rules()
            self.facts()
            self.prepare()
            self.fill({f"T{i}": FULL for i in range(n)}, {STUDIO: CONDITIONS})
            self.assertEqual(10 in self.numbers(), there)
        self.assertIn("It gives no number. The line of 3 is this tool's choice.", self.said(10))

    def test_the_own_name_in_a_put_forward_thread(self):
        self.ready(*room(comment("Fernbook does it", who="B")))
        self.assertIn(9, self.numbers())
        self.fill({ROOM: {"skip": "other", "question": to.EMPTY_PARTS["question"], "answer": to.EMPTY_PARTS["answer"], "add": to.EMPTY_PARTS["add"], "cover": []}})
        self.assertNotIn(9, self.numbers())

    def test_many_threads(self):
        for n, there in ((60, False), (61, True)):
            self.out = self.path(f"out{n}")
            self.read(doc(*(post(f"T{i}", "a", closed="yes") for i in range(n))))
            self.prepare()
            self.assertEqual(16 in self.numbers(), there)

    def test_forgotten_threads(self):
        self.ready(*room(), post("Gone", "a"))
        self.ok("forget", "--out", self.out, "--thread", self.id_of("Gone"))
        self.prepare("--own", "Fernbook")
        self.assertIn(17, self.numbers())
        self.assertIn("1 thread was forgotten", self.said(17))


class ChangesTest(Folder):
    def go(self, before: tuple, after: tuple, rules=(RULES, RULES), finalize: bool = True, entries=(FULL, FULL)) -> list:
        for n, (blocks, text, entry) in enumerate(zip((before, after), rules, entries)):
            earlier, self.out = self.out, self.path(f"run{n}")
            self.read(doc(*blocks), "--seen", "2026-12-28")
            self.facts()
            if text:
                self.rules(text)
            self.prepare(*["--previous", earlier] * n)
            self.fill({ROOM: entry}, {STUDIO: CONDITIONS} if text else {})
            if n or finalize:
                self.finalize()
        return self.sheet(to.CHANGES_CSV)

    def test_the_same(self):
        rows = self.go(room(), room())
        self.assertEqual(list(rows[0]), to.CHANGE_COLUMNS)
        self.assertEqual(rows, [{"thread": self.id_of(ROOM), "community": STUDIO, "title": ROOM, "in_last": "yes", "in_now": "yes", "status_last": "ready, with conditions",
                                 "status_now": "ready, with conditions", "answers_last": "1", "answers_now": "1", "comments_new": "0", "comments_gone": "0", "post_text": "same", "rules": "same",
                                 "changed": ""}])
        self.assertEqual((self.row()["new"], self.sheet(to.COMMUNITIES_CSV)[0]["rules_since_last"], self.result()["previous_made"]), ("no", "same", "2026-12-30"))
        self.assertNotIn(18, [c["n"] for c in self.result()["cautions"]])

    def test_everything_changed(self):
        after = (post(ROOM, f"Edit. So {ROOM_ASKS}?", date="2026-12-20"), comment("Yes, book it as a room", who="B"), comment("Thanks", who="OP"), post("Fresh", "a", closed="yes"))
        settled = dict(FULL, answer={"state": "settled", "quote": "book it as a room", "gap": ""}, add=to.EMPTY_PARTS["add"], cover=[])
        rows = {r["title"]: r for r in self.go(room() + (post("Old", "a", GYMS, closed="yes"),), after, (RULES, RULES + " New."), entries=(FULL, settled))}
        self.assertEqual([rows[ROOM][k] for k in ("comments_new", "comments_gone", "post_text", "rules", "changed", "status_now")],
                         ["2", "1", "changed", "changed", "status; new comments; comments gone; post text; rules", "already answered"])
        self.assertEqual([rows["Fresh"][k] for k in ("in_last", "in_now", "status_last", "comments_new", "post_text", "rules", "changed")], ["no", "yes", "", "", "", "changed", "new thread"])
        self.assertEqual([rows["Old"][k] for k in ("in_last", "in_now", "status_last", "status_now", "answers_now", "rules", "changed")],
                         ["yes", "no", "closed to comments", "", "", "not read", "not brought again"])

    def test_rules_read_once(self):
        self.assertEqual([(r["rules"], r["changed"]) for r in self.go(room(), room(), (None, RULES))], [("read now, not last time", "status; rules")])

    def test_rules_read_last_time(self):
        self.assertEqual([(r["rules"], r["changed"]) for r in self.go(room(), room(), (RULES, None))], [("read last time, not now", "status; rules")])

    def test_without_the_earlier_sheet(self):
        rows = self.go(room(), room(), finalize=False)
        self.assertEqual([(r["status_last"], r["answers_last"], r["changed"]) for r in rows], [("", "", "")])
        self.assertIn("no threads.csv", " ".join(c["text"] for c in self.result()["cautions"] if c["n"] == 18))


class ForgetTest(Folder):
    def test_one_thread(self):
        self.ready(*room(), post("Secret title", "Secret text", closed="yes"))
        self.finalize()
        self.prepare("--own", "Fernbook")
        self.finalize()
        name = self.id_of("Secret")
        out = self.ok("forget", "--out", self.out, "--thread", name)
        self.assertIn("raw copy still hold the thread", out)
        self.assertNotIn("Secret", self.everything())
        self.assertEqual(sorted(os.listdir(self.out)), [to.STORE_FILE, to.REVIEW_FILE, "03_review.old-1.json"])
        for file in (to.REVIEW_FILE, "03_review.old-1.json"):
            self.assertNotIn(name, self.text(file))
        self.refused("finalize", "--out", self.out)
        self.read(None, "--replace", "--seen", "2026-12-28")
        self.prepare("--own", "Fernbook")
        self.finalize()
        self.assertEqual([r["title"] for r in self.sheet(to.THREADS_CSV)], [ROOM])

    def test_what_is_refused(self):
        self.refused("forget", "--out", self.path("nowhere"), "--all-text")
        self.ready()
        self.refused("forget", "--out", self.out, "--thread", "t-0000000000")
        self.refused("forget", "--out", self.out)
        self.refused("forget", "--out", self.out, "--all-text", "--thread", self.id_of(ROOM))

    def test_every_text(self):
        self.ready(post(ROOM, f"Hush hush. So {ROOM_ASKS}?", date="hush once", votes="hush kept"), room()[1], stance=dict(CONDITIONS, why="A hush reason"), read=("--keep", "votes"))
        self.prepare("--own", "Fernbook")
        self.finalize()
        name = self.id_of(ROOM)
        out = self.ok("forget", "--out", self.out, "--all-text")
        for words in ("raw copies", "your own files", "report"):
            self.assertIn(words, out)
        self.assertEqual(sorted(os.listdir(self.out)), [to.STORE_FILE, to.COMMUNITIES_CSV, to.THREADS_CSV])
        left = self.everything()
        for words in ("hush", "Hush", ROOM, ROOM_ANSWER, "Vendors", "booking tool"):
            self.assertNotIn(words, left)
        self.assertEqual((self.row()["thread"], self.row()["answers"], self.sheet(to.COMMUNITIES_CSV)[0]["why"]), (name, "1", ""))
        self.assertTrue(self.data()["rules"][0]["text_hash"])
        for command in (["prepare"], ["check"], ["finalize"], ["forget", "--all-text"], ["forget", "--thread", name]):
            self.refused(command[0], "--out", self.out, *command[1:])
        self.refuse_read(doc(*room()), name="n.txt")
        self.refuse_rules(community=GYMS)
        self.refused(*self.args("facts", "n.txt", "x"))

    def test_every_text_of_a_later_run(self):
        self.ready()
        self.finalize()
        earlier, self.out = self.out, self.path("later")
        self.read(doc(*room()))
        self.prepare("--previous", earlier)
        self.fill({ROOM: {"skip": "other", "question": to.EMPTY_PARTS["question"], "answer": to.EMPTY_PARTS["answer"], "add": to.EMPTY_PARTS["add"], "cover": []}})
        self.finalize()
        self.ok("forget", "--out", self.out, "--all-text")
        self.assertEqual([(r["title"], r["in_last"]) for r in self.sheet(to.CHANGES_CSV)], [("", "yes")])
        self.assertNotIn(ROOM, self.everything())


class PrivacyTest(Folder):
    def test_no_user_name_reaches_the_run_folder(self):
        title = f"{ROOM} with u/{USER_1}"
        blocks = (post(title, f"u/{USER_1} asks: {ROOM_ASKS}?", author=USER_1, date="2026-12-20"), comment(f"/u/{USER_2} here, {ROOM_ANSWER}", user=USER_2, who="A"))
        raw = self.write("raw.txt", doc(*blocks).replace("---", f"{USER_1}\n{USER_2} replied"))
        self.read(doc(*blocks), "--raw", raw, "--note", f"by u/{USER_1}", "--seen", "2026-12-28", how="pasted")
        self.rules(RULES + f"\nMessage u/{USER_2}.")
        self.facts()
        self.prepare("--own", "Fernbook")
        self.fill({ROOM: dict(FULL, question=dict(QUESTION, need=f"Help for u/{USER_1}"))}, {STUDIO: CONDITIONS})
        self.finalize()
        os.remove(os.path.join(self.out, to.REVIEW_FILE))           # the agent's own file holds what the agent typed
        self.assertNotIn("invented_user", self.everything())


class CommandLineTest(Folder):
    def test_usage_problems_are_one_line(self):
        for args in ([], ["fetch"], ["post", "--out", "x"], ["read"], ["read", "--out", self.out, "--file", "x", "--how", "scraped"], ["prepare"], ["prepare", "--out", self.out, "--topic", "x"],
                     ["forget", "--out", self.out]):
            self.refused(*args)

    def test_dates(self):
        for more in (["--seen", "yesterday"], ["--today", "2026-13-01"]):
            self.refuse_read(doc(post("One", "a")), *more)

    def test_a_day_seen_after_today(self):
        for refuse, content in ((self.refuse_read, doc(post("One", "a"))), (self.refuse_rules, RULES)):
            for seen, today in (("2027-03-01", "2026-12-30"), ("2026-12-31", "")):
                with self.subTest(refuse=refuse.__name__, seen=seen):
                    said = refuse(content, "--seen", seen, *["--today", today] * bool(today))
                    for words in ("--seen", seen, "2026-12-30"):
                        self.assertIn(words, said)
                    self.assertFalse(os.path.exists(self.out))

    def test_a_day_seen_that_is_today(self):
        for more in (["--today", "2027-03-01", "--seen", "2027-03-01"], ["--seen", "2026-12-30", "--replace"]):
            self.read(doc(post("One", "a")), *more)
            self.rules(RULES, *more)
            self.assertEqual({self.data()["files"][0]["seen"], self.data()["rules"][0]["seen"]}, {more[more.index("--seen") + 1]})

    def test_a_folder_of_something_else(self):
        os.makedirs(self.out)
        for command in ("prepare", "check", "finalize"):
            self.assertIn("no run of this tool", self.refused(command, "--out", self.out))
        self.write("out/" + to.STORE_FILE, '{"tool": "other"}')
        self.refused("prepare", "--out", self.out)

    def test_not_prepared_yet(self):
        self.read(doc(post("One", "a")))
        for command in ("check", "finalize"):
            self.assertIn("Run prepare first", self.refused(command, "--out", self.out))


if __name__ == "__main__":
    unittest.main()
