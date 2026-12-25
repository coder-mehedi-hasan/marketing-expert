#!/usr/bin/env python3
"""Offline tests for topic_research.py.

No network, no key and no waiting. The answers of the public sources and the pages of the
site come from a stand-in for the network, and the user's files are written for each test.

Run:
    python3 -m unittest test_topic_research -v
"""
from __future__ import annotations

import contextlib
import csv
import gzip
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from unittest import mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sitecrawl  # noqa: E402
import topic_research as tr  # noqa: E402

TODAY = date(2026, 12, 1)           # a Tuesday
HOST = "https://hobnail.example"
SEED = "walking boots"


def now():
    return datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


ENGLISH = tr.Vocabulary("en", tr.QUESTION_WORDS, [])


def html(title, body="", head=""):
    return (f"<html lang='en'><head><title>{title}</title>{head}</head><body><nav><a href='/blog/'>Blog</a></nav><article>"
            f"<h1>{title}</h1>{body}</article></body></html>")


def item(title, link="https://outdoors.stackexchange.com/questions/1/x", **more):
    return {"title": title, "link": link, "score": 5, "view_count": 1200, "answer_count": 2, "is_answered": True,
            "creation_date": 1500000000, "tags": ["boots"], "content_license": "CC BY-SA 4.0", **more}


def seen_in(*sources, views=0, impressions=0, count=1):
    """A phrase seen in the named places."""
    made = []
    for source in sources:
        if source == tr.SUGGESTED:
            made.append({"source": source, "probes": ["why boots"]})
        elif source == tr.SEARCH:
            made.append({"source": source, "clicks": 1, "impressions": impressions, "position": 5.0, "page": None})
        elif source == tr.STACK:
            made.append({"source": source, "link": "https://a.example/1", "views": views, "score": 1, "accepted": False,
                         "year": 2020, "site": "a", "license": "CC"})
        else:
            made.append({"source": "list", "label": source, "count": count})
    return {"id": "p001", "text": "x", "seen": made}


def phrases_from(texts, seeds=(SEED,), vocabulary=ENGLISH, label="forum"):
    phrases = tr.merge_phrases([{"text": t, "source": "list", "label": label, "count": 1} for t in texts])
    tr.tie_to_seeds(phrases, list(seeds), vocabulary)
    return phrases


def grouped(texts, seeds=(SEED,), **more):
    """({(seed, label): [texts]}, [single questions], too common)."""
    phrases = phrases_from(texts, seeds, **more)
    by_id = {p["id"]: p["text"] for p in phrases}
    groups, singles, common = tr.make_groups(phrases, list(seeds), ENGLISH)
    return ({(g["seed"], g["label"]): sorted(by_id[i] for i in g["phrases"]) for g in groups},
            [by_id[i] for s in singles for i in s["phrases"]], common)


def head_of(group):
    """The word a group was made for, as its label writes it."""
    return next((w for w in group["label"].split() if tr.fold(w) == group["head"]), tr.SUBJECT_ITSELF)


class Folder(unittest.TestCase):
    """A temporary run folder, a stand-in for the network, and a way to run the script that keeps its output."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.dir = holder.name
        self.out = os.path.join(self.dir, "run")
        self.asked, self.slept = [], []
        self.suggestions = {}       # typed text -> suggestions, or (status, body)
        self.stack = {}             # (site, text) -> (status, wrapper)
        self.pages = {}             # path -> html
        self.wiki = (404, {"detail": "no data"})

    def file(self, name, content):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def fetch(self, url, method="GET", headers=None, timeout=20.0, max_bytes=0):
        self.asked.append((method, url, headers or {}))
        parts, asked = urlsplit(url), {k: v[0] for k, v in parse_qs(urlsplit(url).query, keep_blank_values=True).items()}
        status, kind = 200, "application/json; charset=utf-8"
        if parts.netloc == "suggestqueries.google.com":
            answer = self.suggestions.get(asked["q"], [])
            if isinstance(answer, tuple):
                status, body = answer
            else:
                body = json.dumps([asked["q"], answer, [], {}])
        elif parts.netloc == "api.stackexchange.com":
            status, data = self.stack.get((asked["site"], asked["q"]), (200, {"items": [], "quota_remaining": 250}))
            body = json.dumps(data)
        elif parts.netloc == "wikimedia.org":
            status, data = self.wiki
            body = json.dumps(data)
        else:
            body, kind = self.pages.get(parts.path), "text/html; charset=utf-8"
            if body is None:
                status, body = 404, ""
        return sitecrawl.Response(url, status, headers={"content-type": kind},
                                  body=body if isinstance(body, bytes) else body.encode("utf-8"))

    def typed(self):
        """The texts sent to the suggestion address."""
        return [parse_qs(urlsplit(u).query)["q"][0] for _, u, _ in self.asked if "suggestqueries" in u]

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = tr.main(list(argv), fetch=self.fetch, sleep=self.slept.append, now=now)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *argv):
        code, out, err = self.run_main(*argv)
        self.assertEqual((code, err), (0, ""))
        return out

    def refused(self, *argv, words=()):
        code, _, err = self.run_main(*argv)
        self.assertEqual(code, 2, argv)
        self.assertNotIn("Traceback", err)
        for word in [words] if isinstance(words, str) else words:
            self.assertIn(word, err)
        return err

    def text(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8-sig") as f:
            return f.read()

    def json(self, name):
        return json.loads(self.text(name))

    def rows(self, name):
        return list(csv.DictReader(io.StringIO(self.text(name))))

    def collect(self, *argv, seeds=(SEED,)):
        """Run step 1 and return its phrases by text."""
        self.last = self.ok("collect", "--out", self.out, "--delay", "0", "--force", "--seeds", *seeds, *argv)
        self.data = self.json("01_phrases.json")
        return {p["text"]: p for p in self.data["phrases"]}

    def lists(self, content, name="q.txt", label="customers"):
        return self.collect("--no-suggest", "--questions", f"{label}={self.file(name, content)}")

    def group(self, *argv):
        """Run step 2 and return its groups by the word they were made for."""
        self.last = self.ok("group", "--out", self.out, "--delay", "0", "--force", *argv)
        self.data = self.json("02_groups.json")
        return {head_of(g): g for g in self.data["groups"]}


# ---------------------------------------------------------------------------
# Step 1
# ---------------------------------------------------------------------------

class SuggestionTest(Folder):
    def test_the_probes_of_each_depth(self):
        quick = tr.probes_for(SEED, "quick", tr.QUESTION_WORDS, tr.MODIFIERS)
        self.assertEqual((len(quick), quick[:3], quick[-1]),
                         (14, [SEED, SEED + " ", "how " + SEED], "should " + SEED))
        full = tr.probes_for(SEED, "full", tr.QUESTION_WORDS, tr.MODIFIERS)
        self.assertEqual((len(full), full[14], full[39], full[-1]), (45, SEED + " a", SEED + " z", SEED + " without"))

    def test_what_is_sent_and_kept(self):
        self.suggestions = {SEED: [SEED, "walking boots  sale"], "why " + SEED: ["why walking boots hurt", "Why  Walking boots"]}
        found = self.collect("--lang", "de", "--country", "AT", "--question-words", "why", "--stopwords", "die")
        self.assertEqual(self.typed(), [SEED, SEED + " ", "why " + SEED])
        self.assertIn("client=firefox&hl=de&gl=at&q=walking+boots", self.asked[0][1])
        self.assertEqual((self.asked[0][0], self.asked[0][2]["User-Agent"]), ("GET", tr.USER_AGENT))
        self.assertEqual(set(found), {"walking boots sale", "why walking boots hurt"})
        self.assertEqual(found["why walking boots hurt"]["seen"], [{"source": "suggestions", "probes": ["why walking boots"]}])
        row = self.data["sources"][0]
        self.assertEqual((row["requests"], row["kept"], row["dropped"]), (3, 2, 2))

    def test_full_depth_uses_the_modifiers_given(self):
        self.suggestions = {SEED: ["walking boots sale"]}
        self.collect("--depth", "full", "--modifiers", "versus", "--question-words", "how")
        self.assertEqual((len(self.typed()), self.typed()[-1]), (2 + 1 + 26 + 1, SEED + " versus"))

    def test_the_charset_of_the_answer(self):
        def read(body, kind):
            return tr.suggestions_in(sitecrawl.Response("u", 200, headers={"content-type": kind}, body=body))
        text = json.dumps(["a", ["stövel"]], ensure_ascii=False)
        self.assertEqual(read(text.encode("latin-1"), "text/javascript; charset=ISO-8859-1"), ["stövel"])
        self.assertEqual(read(text.encode("utf-8"), "text/javascript"), ["stövel"])
        self.assertEqual(read(text.encode("utf-8"), "text/javascript; charset=nonsense"), ["stövel"])
        for body in (b"<html>", b"{}", b'["a"]', b'["a", [1]]', b'["a", "b"]'):
            self.assertIsNone(read(body, "text/javascript"))

    def test_it_stops_after_three_failures_in_a_row(self):
        probes = tr.probes_for(SEED, "quick", tr.QUESTION_WORDS, ())
        self.suggestions = {probes[0]: ["walking boots sale"], probes[1]: (429, ""), probes[2]: (200, "<html>"),
                            probes[3]: ["what walking boots"], **{p: (429, "") for p in probes[4:]}}
        found = self.collect()
        self.assertEqual(len(self.typed()), 7)
        self.assertIn("walking boots sale", found)
        self.assertEqual(self.data["sources"][0]["failed"], 5)
        for words in ("not documented", "3 requests in a row (last: status 429)", "1 suggestion"):
            self.assertIn(words, self.last)

    def test_the_request_cap_and_the_delay(self):
        self.suggestions = {SEED: ["walking boots sale"]}
        self.ok("collect", "--out", self.out, "--seeds", SEED, "--max-requests", "4", "--stackexchange", "outdoors")
        self.assertEqual((len(self.asked), self.slept), (4, [1.0, 1.0, 1.0]))
        self.assertTrue(any("limit of 4 requests" in w for w in self.json("01_phrases.json")["warnings"]))

    def test_nothing_collected_writes_nothing(self):
        self.refused("collect", "--out", self.out, "--seeds", SEED, "--delay", "0", words="Nothing was collected")
        self.assertFalse(os.path.exists(self.out))


class StackTest(Folder):
    def collect_stack(self, *argv, seeds=(SEED,), sites=("outdoors",)):
        return self.collect("--no-suggest", "--stackexchange", *sites, *argv, seeds=seeds)

    def test_what_is_kept(self):
        self.stack[("outdoors", SEED)] = (200, {"items": [
            item("Why don&#39;t my &quot;boots&quot; dry?", accepted_answer_id=7), item("Tents in the rain", "https://x.example/2")],
            "quota_remaining": 240, "has_more": True})
        found = self.collect_stack()
        self.assertEqual(self.asked[0][1], "https://api.stackexchange.com/2.3/search/advanced?order=desc&sort=votes"
                                           "&q=walking+boots&site=outdoors&pagesize=50")
        seen = found['Why don\'t my "boots" dry?']["seen"][0]
        self.assertEqual({k: seen[k] for k in ("score", "views", "answers", "is_answered", "accepted", "year", "tags", "license")},
                         {"score": 5, "views": 1200, "answers": 2, "is_answered": True, "accepted": True, "year": 2017,
                          "tags": ["boots"], "license": "CC BY-SA 4.0"})
        row = self.data["sources"][0]
        self.assertEqual((row["kept"], row["dropped"], row["quota_remaining"]), (1, 1, 240))
        self.assertIn("requests left today for this IP address: 240", self.last)

    def test_a_question_found_for_two_seeds_counts_once(self):
        for seed in (SEED, "boot laces"):
            self.stack[("outdoors", seed)] = (200, {"items": [item("Boot laces for walking")], "quota_remaining": 9})
        found = self.collect_stack(seeds=(SEED, "boot laces"))
        self.assertEqual(tr.evidence_of(list(found.values()))["stack_views"], 1200)

    def test_backoff_is_obeyed(self):
        self.stack[("outdoors", SEED)] = (200, {"items": [item("Boots")], "backoff": 12, "quota_remaining": 9})
        self.collect_stack(seeds=(SEED, "boot laces"))
        self.assertEqual((len(self.asked), self.slept), (2, [12]))
        self.stack[("outdoors", SEED)][1]["backoff"] = 61
        self.asked.clear()
        self.collect_stack(seeds=(SEED, "boot laces"))
        self.assertEqual(len(self.asked), 1)
        self.assertIn("pause of 61 seconds", self.last)

    def test_the_quota_ends_the_source(self):
        self.stack[("outdoors", SEED)] = (200, {"items": [item("Boots")], "quota_remaining": 0})
        self.collect_stack(seeds=(SEED, "boot laces"), sites=("outdoors", "diy"))
        self.assertEqual(len(self.asked), 1)
        self.assertIn("quota is used up", self.last)

    def test_an_unknown_site_does_not_stop_the_others(self):
        self.stack[("nosuch", SEED)] = (400, {"error_id": 400, "error_message": "No site found for name `nosuch`"})
        self.stack[("outdoors", SEED)] = (200, {"items": [item("Boots")], "quota_remaining": 9})
        self.assertIn("Boots", self.collect_stack(sites=("nosuch", "https://outdoors.stackexchange.com/")))
        self.assertIn("No site found for name `nosuch`", self.last)

    def test_the_compressed_answer_is_unpacked(self):
        body = gzip.compress(json.dumps({"items": [item("Boots")], "quota_remaining": 5}).encode())

        class Raw(io.BytesIO):
            status, reason, length = 200, "OK", 0
            headers = {"Content-Type": "application/json; charset=utf-8", "Content-Encoding": "gzip"}

        opener = mock.Mock()
        opener.open.side_effect = lambda *a, **k: Raw(body)
        with mock.patch.object(sitecrawl, "_opener", return_value=opener):
            asker = tr.Asker(sitecrawl.http_fetch, self.fail, 0, 5, 9)
            found, rows, warnings = tr.collect_stack(asker, [SEED], ["outdoors"], ENGLISH)
        self.assertEqual(([f["text"] for f in found], rows[0]["quota_remaining"], warnings), (["Boots"], 5, []))

    def test_site_names(self):
        self.assertEqual([tr.stack_site(s) for s in ("coffee", "coffee.stackexchange.com", "https://www.superuser.com/x")],
                         ["coffee", "coffee", "superuser"])
        self.refused("collect", "--out", self.out, "--seeds", SEED, "--stackexchange", "a b", words="first part of its address")


class ListTest(Folder):
    def test_text_with_repeats(self):
        found = self.lists("How do I dry boots?\n\n- how do I dry boots\n2. Do boots shrink?\n-----\nHow do I dry boots?\n")
        self.assertEqual({t: p["seen"][0]["count"] for t, p in found.items()}, {"How do I dry boots?": 3, "Do boots shrink?": 1})
        self.assertEqual(self.data["sources"][0]["dropped"], 1)

    def test_tables(self):
        found = self.lists("date;Question;Times\n1 May;Do boots shrink?;1.200\n2 May;Are boots warm?;\n3 May;;4\n", "q.csv")
        self.assertEqual({t: p["seen"][0]["count"] for t, p in found.items()}, {"Do boots shrink?": 1200, "Are boots warm?": 1})
        self.assertIn('read "Question" as the question and "Times" as how often', self.last)
        self.assertEqual(set(self.lists("what people said\tn\nDo boots shrink?\t2\n", "q.tsv")), {"Do boots shrink?"})
        found = self.lists("Do boots shrink?\nAre boots warm?\n", "bare.csv")
        self.assertEqual(set(found), {"Do boots shrink?", "Are boots warm?"})

    def test_masking(self):
        for text, expected in (
                ("write to jo.x+y@mail.example.com.", "write to [email]."), ("order 123456 late", "order [number] late"),
                ("order 12345 late", "order 12345 late"), ("call +44 (0)20 7946 0018 now", "call [number] now"),
                ("call 555-013-4477", "call [number]"), ("sizes 2023-2024", "sizes 2023-2024"), ("from 10 to 20", "from 10 to 20")):
            self.assertEqual(tr.mask(text), expected)
        self.lists("Is order 987654321 for me@home.example late?\n")
        for name in ("01_phrases.json", "phrases.csv"):
            self.assertNotRegex(self.text(name), "987654321|home.example")
        self.assertIn("masked in 1 line", self.last)

    def test_long_messages(self):
        story = "I bought these boots in spring and " + "walked and " * 12 + "then it rained. "
        self.assertEqual(tr.question_from(story + "How do I dry them? Thanks. Is it bad?"), ("How do I dry them?", True))
        self.assertEqual(tr.question_from(story), (None, False))
        self.assertEqual(tr.question_from("word " * 25), (("word " * 25).strip(), False))
        self.assertEqual(tr.question_from("word " * 26), (None, False))
        self.lists(story + "How do I dry them?\n" + story)
        self.assertIn("1 long message cut to the question; 1 line without a question dropped", self.last)

    def test_labels(self):
        path = self.file("q.txt", "Do boots shrink?\n")
        found = self.collect("--no-suggest", "--questions", f"Sales={path}", "--questions", f"support={path}", "--questions",
                             f"forum={path}")["Do boots shrink?"]
        self.assertEqual([tr.kind_of(s) for s in found["seen"]], [tr.OWN, tr.OWN, "list: forum"])
        evidence = tr.evidence_of([found])
        self.assertEqual((evidence["own_audience_count"], evidence["other_lists_count"], evidence["kinds"]),
                         (2, 1, [tr.OWN, "list: forum"]))

    def test_problems(self):
        base = ("collect", "--out", self.out, "--no-suggest", "--seeds", SEED, "--questions")
        self.refused(*base, "customers", words="LABEL=FILE")
        self.refused(*base, "customers=missing.txt", words="Cannot read")
        self.refused(*base, f"customers={self.file('e.csv', '')}", words="is empty")


class SearchConsoleTest(Folder):
    ROWS = ("boots walking sale,3,90,8.0", "how to lace,2,50,9.0", "leather care,9,900,3.0", "walking boots,0,0,0",
            "is leather warm?,1,10,5.0")

    def export(self, rows=ROWS, header="Top queries,Clicks,Impressions,Position"):
        return self.file("q.csv", "\n".join([header, *rows]) + "\n")

    def test_the_filter(self):
        found = self.collect("--no-suggest", "--gsc-queries", self.export())
        self.assertEqual(set(found), {"boots walking sale", "how to lace", "is leather warm?"})
        self.assertEqual(found["how to lace"]["seen"], [{"source": "Search Console", "clicks": 2, "impressions": 50, "position": 9.0,
                                                         "page": None}])
        self.assertIn("leather care", self.collect("--no-suggest", "--gsc-all", "--gsc-queries", self.export()))

    def test_pages_are_kept_apart(self):
        path = self.export([f"{HOST}/a/,how to lace,2,50,9", f"{HOST}/b/,how to lace,1,150,5", f"{HOST}/a,How to lace,1,50,11"],
                           "Page,Query,Clicks,Impressions,Position")
        seen = self.collect("--no-suggest", "--gsc-queries", path)["how to lace"]["seen"]
        self.assertEqual([(s["page"], s["impressions"], s["position"]) for s in seen],
                         [(HOST + "/a/", 100, 10.0), (HOST + "/b/", 150, 5.0)])
        self.assertIn("Search Console with /b/: the site was shown 150 times, 1 click, position 5.0",
                      tr.seen_text({"seen": seen}))

    def test_a_full_file_is_a_warning(self):
        self.collect("--no-suggest", "--gsc-queries", self.export([f"how to lace {i},1,1,5" for i in range(1000)]))
        self.assertIn("exports no more than that", self.last)


class PhraseTest(Folder):
    def test_normalising(self):
        self.assertEqual({tr.phrase_key(t) for t in ("Do  boots shrink?", "do boots shrink", "\uff24o boots shrink?!")},
                         {"do boots shrink"})
        self.assertEqual(tr.phrase_key("What\u2019s this?"), "what's this")

    def test_the_most_common_spelling_and_every_place(self):
        self.suggestions = {SEED: ["do walking boots shrink"], SEED + " ": ["do walking boots shrink"]}
        path = self.file("q.txt", "Do walking boots shrink?\nDo walking boots shrink?\nDo walking boots shrink?\n")
        found = self.collect("--questions", f"chat={path}")
        self.assertEqual(list(found), ["Do walking boots shrink?"])
        phrase = found["Do walking boots shrink?"]
        self.assertEqual((phrase["id"], phrase["seen"]), ("p001", [
            {"source": "list", "label": "chat", "count": 3}, {"source": "suggestions", "probes": [SEED, SEED + " "]}]))

    def test_every_column_is_filled_from_a_real_field(self):
        self.lists("Do boots shrink?\n")
        self.assertEqual(list(self.rows("phrases.csv")[0]), tr.PHRASE_COLUMNS)
        row = tr.phrase_row(seen_in(tr.STACK, tr.SEARCH, tr.SUGGESTED, "sales"))
        self.assertEqual([c for c in tr.PHRASE_COLUMNS if c not in row], [])

    def test_warnings(self):
        self.lists("Do boots shrink?\n", label="forum")
        self.assertIn("Still missing: questions from the site's own customers (--questions), a Search Console export "
                      "(--gsc-queries), a Stack Exchange site on the subject (--stackexchange) and Google's suggestions.", self.last)
        self.assertIn("no questions from the site's own customers", self.last)
        self.collect("--no-suggest", "--lang", "de", "--questions", f"sales={self.file('q.txt', 'Sind sie warm?')}")
        for words in ("--question-words", "--stopwords", "English only"):
            self.assertIn(words, self.last)

    def test_the_kind_that_is_there_is_not_asked_for_again(self):
        self.lists("Do boots shrink?\n", label="sales")
        self.assertNotIn("--questions", self.data["warnings"][0])
        self.assertIn("Still missing: a Search Console export", self.data["warnings"][0])

    def test_seeds_and_options(self):
        base = ("collect", "--out", self.out, "--no-suggest", "--seeds")
        self.refused(*base, " ", words="blank")
        self.refused(*base, "how to", words="Name the subject")
        self.refused(*base, *[f"boot {i}" for i in range(11)], words="at most 10")
        self.refused(*base, SEED, "--lang", "english!", words="language code")
        self.refused(*base, SEED, "--country", "usa", words="two letters")
        self.refused(*base, SEED, "--today", "soon", words="not a date")
        seeds, warnings = tr.check_seeds([SEED, "Walking  Boots", "old brown leather walking boots"], ENGLISH)
        self.assertEqual((seeds, len(warnings)), ([SEED, "old brown leather walking boots"], 1))
        self.lists("Do boots shrink?\n")
        self.refused(*base, SEED, words="--force")
        self.assertEqual(self.run_main("group", "--out", self.dir)[0], 2)


# ---------------------------------------------------------------------------
# Step 2
# ---------------------------------------------------------------------------

class WordTest(unittest.TestCase):
    def test_folding(self):
        for one, other in (("descale", "descaling"), ("boots", "boot"), ("brushes", "brush"), ("cleaned", "clean"),
                           ("boot's", "boot")):
            self.assertEqual(tr.fold(one), tr.fold(other))
        for one, other in (("care", "car"), ("string", "str"), ("grind", "grinder"), ("glass", "glas")):
            self.assertNotEqual(tr.fold(one), tr.fold(other))

    def test_content_words(self):
        self.assertEqual(ENGLISH.content("Why won't my boots stay dry? I\u2019m [email] [number]"), {"boot", "stay", "dry"})
        self.assertEqual(ENGLISH.content("which is best under 100"), {"best", "100"})
        self.assertEqual(tr.Vocabulary("en", tr.QUESTION_WORDS, ["Sales"]).content("boot sale sales"), {"boot"})
        german = tr.Vocabulary("de", ["warum"], ["die"])
        self.assertEqual(german.content("warum was die stiefel"), {"was", "stiefel"})

    def test_types_in_order(self):
        for text, expected in (
                ("boots vs shoes", "comparison"), ("Boots or shoes?", "comparison"), ("are boots better than shoes", "comparison"),
                ("what is the difference between boots", "comparison"), ("how much do boots cost", "cost"), ("how much wax is normal", "other"), ("boots under 200", "cost"),
                ("boots below \u00a390", "cost"), ("boots for less than $50", "cost"), ("boots under water", "other"),
                ("budget boots", "cost"), ("why are boots expensive", "cost"),
                ("are boots worth it", "cost"), ("how to fix a zip", "problem"), ("why is my boot wet", "problem"),
                ("boots won\u2019t dry", "problem"), ("how do I dry boots", "how_to"), ("when to replace boots", "timing"),
                ("how long do boots last", "timing"), ("wet feet when walking", "other"), ("what is the best boot", "best"),
                ("what is welt", "what_is"), ("why wax boots", "why"), ("Are boots warm?", "yes_no"), ("boots", "other")):
            self.assertEqual(tr.question_type(text, ENGLISH), expected, text)
        german = tr.Vocabulary("de", ["warum"], [])
        self.assertEqual([tr.question_type(t, german) for t in ("warum stiefel", "stiefel warm?", "stiefel or schuhe")],
                         ["question", "question", "other"])


class GroupingTest(unittest.TestCase):
    def seeds_of(self, seeds, *sightings):
        phrases = tr.merge_phrases([{"source": "list", "label": "forum", "count": 1, **s} for s in sightings])
        tr.tie_to_seeds(phrases, seeds, ENGLISH)
        return [p["seed"] for p in phrases]

    def test_the_seed_with_the_most_distinctive_words(self):
        seeds = ["espresso grinder", "descale espresso machine", "steam milk"]
        phrases = phrases_from(["is a burr grinder worth it", "descale nespresso machine", "why is my milk not frothing",
                                "grinder or steam milk", "sour espresso", "espresso machine with grinder"], seeds)
        self.assertEqual([p["seed"] for p in phrases], ["espresso grinder", "descale espresso machine", "steam milk", "steam milk",
                                                        tr.NO_SEED, "espresso grinder"])
        self.assertEqual(phrases[1]["modifiers"], ["nespresso"])
        self.assertEqual(phrases[4]["modifiers"], ["espresso", "sour"])

    def test_a_tie_goes_to_the_seed_it_was_collected_for(self):
        seeds = ["worm bin", "bokashi bucket"]
        text = {"text": "worm bin or bokashi bucket"}
        self.assertEqual(self.seeds_of(seeds, text), ["worm bin"])
        self.assertEqual(self.seeds_of(seeds, {**text, "source": tr.SUGGESTED, "seed": seeds[1], "probe": "bokashi bucket "}), [seeds[1]])
        stack = {**text, "source": tr.STACK, "link": "https://a.example/1", "site": "a"}
        self.assertEqual(self.seeds_of(seeds, {**stack, "seed": seeds[1]}), [seeds[1]])
        self.assertEqual(self.seeds_of(seeds, {**stack, "seed": seeds[1]}, {**stack, "seed": seeds[0]}), [seeds[0]])

    def test_a_suggestion_without_a_distinctive_word(self):
        seeds = ["espresso grinder", "espresso machine"]
        text = {"text": "espresso beans"}
        self.assertEqual(self.seeds_of(seeds, {**text, "source": tr.SUGGESTED, "seed": seeds[1], "probe": "what espresso machine"}),
                         [seeds[1]])
        self.assertEqual(self.seeds_of(seeds, text), [tr.NO_SEED])
        self.assertEqual(self.seeds_of(seeds, {**text, "source": tr.STACK, "link": "https://a.example/1", "seed": seeds[1]}),
                         [tr.NO_SEED])

    def test_a_seed_with_no_word_of_its_own_takes_phrases_that_hold_it_whole(self):
        seeds = ["espresso machine", "descale espresso machine"]
        self.assertEqual(self.seeds_of(seeds, {"text": "best espresso machine"}, {"text": "best machine"},
                                       {"text": "descale a machine"}), [seeds[0], tr.NO_SEED, seeds[1]])

    def test_the_seed_inside_a_typed_text(self):
        phrase = {"seen": [{"source": tr.SUGGESTED, "probes": ["why espresso grinder"]}]}
        self.assertEqual(tr.collected_for(phrase, ["grinder", "espresso grinder", "tamper"]), ["espresso grinder"])

    def test_heads_labels_and_single_questions(self):
        groups, single, _ = grouped(["clean walking boots", "how to clean walking boots", "which walking boots",
                                     "walking boots laces"])
        self.assertEqual(groups, {(SEED, "clean walking boots"): ["clean walking boots", "how to clean walking boots"],
                                  (SEED, "walking boots"): ["which walking boots"]})
        self.assertEqual(single, ["walking boots laces"])

    def test_a_label_is_what_nearly_all_phrases_hold(self):
        texts = ["steel toe walking boots", "are steel toe walking boots heavy", "walking boots with a steel toe"]
        self.assertEqual(list(grouped(texts)[0]), [(SEED, "steel toe walking boots")])
        # 4 of 5 phrases are 80%, 3 of 4 are not.
        self.assertEqual(list(grouped(texts + ["steel toe walking boots uk", "steel walking boots"])[0]),
                         [(SEED, "steel toe walking boots")])
        self.assertEqual(list(grouped(texts + ["steel walking boots"])[0]), [(SEED, "steel walking boots")])

    def test_a_label_leaves_out_seed_words_the_phrases_lack(self):
        self.assertEqual(list(grouped(["wax boots", "wax hiking boots", "boots wax tin"])[0]), [(SEED, "wax boots")])

    def test_ties_go_to_the_longer_word_then_the_alphabet(self):
        found = grouped(["walking boots dry leather", "leather dry walking boots", "walking boots wide zebra", "zebra wide walking boots"])
        phrases = phrases_from(["walking boots dry leather", "leather dry walking boots"])
        self.assertEqual(list(tr.group_seed(phrases)[0]), ["leather"])
        phrases = phrases_from(["walking boots warm hike", "walking boots hike warm"])
        self.assertEqual(list(tr.group_seed(phrases)[0]), ["hike"] if len("hike") == len(tr.fold("warm")) else ["warm"])
        self.assertEqual(len(found[0]), 2)

    def test_the_most_frequent_word_wins(self):
        found, single, _ = grouped(["walking boots wax", "walking boots wax sale", "walking boots wax brush", "walking boots sale"])
        self.assertEqual(list(found), [(SEED, "walking boots wax")])
        self.assertEqual(single, ["walking boots sale"])        # "sale" is in two phrases, and heads only this one

    def test_a_too_common_word_is_the_last_resort(self):
        few = [f"cheap walking boots {c * 5}" for c in "abcd"]
        rest = [f"walking boots {c * 6}" for c in "abcdef"]
        pair = ["cheap walking boots wax", "wax walking boots"]
        phrases = phrases_from(few + pair + rest)           # "cheap" is in 5 of 12 phrases
        groups, single, generic = tr.group_seed(phrases)
        self.assertEqual(generic, {"cheap": 5})
        self.assertEqual({h: [p["text"] for p in g] for h, g in groups.items()}, {"wax": pair, "cheap": few})
        self.assertEqual(len(single), 6)
        phrases = phrases_from(few[:3] + rest + ["walking boots x1", "walking boots x2", "walking boots x3"])
        self.assertEqual(tr.group_seed(phrases)[2], {})      # 3 of 12 is exactly a quarter
        self.assertEqual(tr.group_seed(phrases_from(few))[2], {})       # fewer than 12 phrases

    def test_no_last_resort_without_a_seed(self):
        texts = [f"wool {c * 5}" for c in "abcdefghij"] + ["wool socks", "warm socks"]
        phrases = phrases_from(texts)
        groups, single, generic = tr.group_seed(phrases)
        self.assertEqual((generic, list(groups), len(single)), ({"wool": 11}, ["sock"], 10))

    def test_a_phrase_whose_partner_left_falls_back_on_a_common_word(self):
        texts = ["cheap walking boots zip", "walking boots zip wax", "walking boots wax", "walking boots wax tin",
                 "cheap walking boots aa", "cheap walking boots bb", "cheap walking boots cc"]
        rest = [f"walking boots {c * 6}" for c in "abcde"]
        groups = tr.group_seed(phrases_from(texts + rest))[0]
        self.assertEqual({h: len(g) for h, g in groups.items()}, {"wax": 3, "cheap": 4})

    def test_no_seed(self):
        groups, single, _ = grouped(["wool socks", "warm wool socks", "tent pegs", "what is this"])
        self.assertEqual(list(groups), [(tr.NO_SEED, "wool socks")])
        self.assertEqual(sorted(single), ["tent pegs", "what is this"])

    def same_topics(self, *specs, heads=None):
        """The hints between groups given as (seed, [modifiers], best page or None)."""
        phrases, groups = {}, []
        for n, (seed, words, page) in enumerate(specs):
            phrases[str(n)] = {"modifiers": words}
            groups.append({"id": f"g{n}", "seed": seed, "seed_words": [], "phrases": [str(n)], "head": heads[n] if heads else "",
                           "coverage": {"verdict": "covered" if page else "open", "pages": [{"url": page}] if page else []}})
        tr.find_same_topics(groups, phrases)
        return [g["one_topic_with"] for g in groups]

    def test_may_be_one_topic(self):
        self.assertEqual(self.same_topics((SEED, ["a", "b"], None), (SEED, ["b", "c"], None)), [["g1"], ["g0"]])
        self.assertEqual(self.same_topics((SEED, ["a", "b", "c"], None), (SEED, ["c", "d", "e"], None)), [[], []])
        self.assertEqual(self.same_topics((SEED, ["a"], None), ("tents", ["a"], None)), [[], []])
        self.assertEqual(self.same_topics((SEED, ["a"], None), (tr.NO_SEED, ["a"], None)), [["g1"], ["g0"]])
        self.assertEqual(self.same_topics((SEED, ["a"], "/x"), ("tents", ["b"], "/x")), [["g1"], ["g0"]])

    def test_one_head_that_begins_the_other(self):
        def near(one, other, seed=SEED):
            return self.same_topics((SEED, ["a", "b", "c"], None), (seed, ["d", "e", "f"], None), heads=[one, other])
        self.assertEqual(near("temp", "temperatur"), [["g1"], ["g0"]])
        self.assertEqual(near("temperatur", "temp"), [["g1"], ["g0"]])
        self.assertEqual(near("tem", "temperatur"), [[], []])
        self.assertEqual(near("temp", "temperatur", seed="tents"), [[], []])

    def test_the_result_does_not_change(self):
        texts = ["clean walking boots", "dry walking boots", "clean dry walking boots", "walking boots dry fast"]
        self.assertEqual(grouped(texts), grouped(texts))


class EvidenceTest(unittest.TestCase):
    def label(self, *sources, **more):
        return tr.evidence_of([seen_in(*sources, **more)])["evidence"]

    def test_labels(self):
        self.assertEqual(self.label("customers"), "strong")
        self.assertEqual(self.label("forum"), "thin")
        self.assertEqual(self.label("forum", tr.SUGGESTED), "fair")
        self.assertEqual(self.label("forum", "reviews", tr.SUGGESTED), "strong")
        self.assertEqual((self.label(tr.SEARCH, impressions=99), self.label(tr.SEARCH, impressions=100)), ("thin", "fair"))
        self.assertEqual((self.label(tr.STACK, views=999), self.label(tr.STACK, views=1000)), ("thin", "fair"))
        self.assertEqual(self.label(tr.SUGGESTED), "thin")

    def test_the_order(self):
        rows = [tr.evidence_of([p]) for p in (
            seen_in("customers", count=1), seen_in("customers", count=9), seen_in(tr.SEARCH, impressions=500),
            seen_in(tr.STACK, views=9000), seen_in(tr.SUGGESTED))]
        order = sorted(range(5), key=lambda i: tr.by_evidence(rows[i]))
        self.assertEqual(order, [1, 0, 2, 3, 4])

    def test_a_source_that_saw_nothing_is_blank(self):
        found = tr.evidence_of([seen_in(tr.SUGGESTED)])
        self.assertEqual([found[k] for k in ("own_audience_count", "search_impressions", "stack_views", "other_lists_count")],
                         [None] * 4)

    def test_every_number_says_what_it_is(self):
        kinds = [r[0] for r in tr.evidence_rows(tr.evidence_of([seen_in("sales", tr.SEARCH, tr.STACK, tr.SUGGESTED, "forum")]))]
        self.assertEqual(kinds, ["Your own audience", "Search Console", "Stack Exchange", "Google suggestions", "List: forum"])
        self.assertIn("that question page had 5 views since 2020", tr.seen_text(seen_in(tr.STACK, views=5)))


class CoverageTest(Folder):
    def setUp(self):
        super().setUp()
        self.pages = {
            "/": html("Hobnail", "<a href='/blog/'>Blog</a>"),
            "/blog/": html("Blog | Hobnail", "".join(f"<h2><a href='/blog/{p}/'>{t}</a></h2>" for p, t in (
                ("clean", "Clean your walking boots"), ("care", "Walking boots: the long guide"), ("tents", "Tents"),
                ("hidden", "Laces for walking boots"))) + "<p>More under <a href='/blog/tag/boots/'>boots</a>.</p>"),
            "/blog/clean/": html("Clean your walking boots | Hobnail", "<p>Start with a brush and cold water.</p>"),
            "/blog/care/": html("Walking boots: the long guide | Hobnail",
                                "<h2>How to wax leather</h2><p>Warm the wax in your hands first.</p>"),
            "/blog/tents/": html("Tents | Hobnail", "<p>Leave wet walking boots in the porch. Resole nothing here.</p>"),
            "/blog/hidden/": html("Laces for walking boots | Hobnail", head="<meta name='robots' content='noindex'>"),
            "/blog/tag/boots/": html("Resole walking boots | Hobnail")}

    def found(self, questions, *argv, label="customers"):
        self.lists("\n".join(questions), label=label)
        return self.group(*(argv or ("--site", HOST + "/blog/", "--include", "/blog/")))

    def test_each_verdict(self):
        groups = self.found([f"{a}{b} walking boots" for a in ("clean", "wax", "wet", "resole", "laces") for b in ("", " my")])
        self.assertEqual({k: (g["coverage"]["verdict"], g["suggested"], g["target_page"]) for k, g in groups.items()}, {
            "clean": ("covered", "covered", HOST + "/blog/clean/"), "wax": ("section", "expand", HOST + "/blog/care/"),
            "wet": ("mentioned", "new", None), "resole": ("open", "new", None),
            "laces": ("covered", "covered", HOST + "/blog/hidden/")})
        self.assertEqual(groups["wax"]["coverage"]["pages"][0]["match"], 'heading: "How to wax leather"')
        self.assertIn("speaks of it in passing", groups["wet"]["because"][0])
        self.assertIn("noindex", " ".join(groups["laces"]["because"]))
        self.assertIn(HOST + "/blog/tents/", [i["url"] for i in groups["resole"]["link_ideas"]])
        self.assertIn("numbered pages): 1.", self.last)

    def test_the_words_of_a_link_to_another_page_do_not_count(self):
        self.found(["clean walking boots", "clean walking boots tips"])
        blog = next(p for p in self.data["pages"] if p["url"] == HOST + "/blog/")
        self.assertEqual((blog["title"], blog["headings"]), ("Blog", []))

    def test_thin_evidence_makes_it_weak(self):
        groups = self.found(["resole walking boots", "resole my walking boots", "wax walking boots", "wax my walking boots"],
                            label="forum")
        self.assertEqual({k: g["suggested"] for k, g in groups.items()}, {"resole": "weak", "wax": "expand"})

    def test_without_a_site(self):
        self.lists("resole walking boots\nresole walking boots tips\n")
        group = self.group()["resole"]
        self.assertEqual((group["coverage"]["verdict"], group["suggested"]), ("unknown", "new_or_expand"))
        self.assertIn("No site was given", self.last)
        self.lists("resole walking boots\nresole walking boots tips\n", label="forum")
        self.assertEqual(self.group()["resole"]["suggested"], "weak")

    def test_the_page_search_console_names(self):
        path = self.file("g.csv", f"Page,Query,Clicks,Impressions,Position\n{HOST}/blog/tents,resole walking boots,1,90,12\n"
                                  f"{HOST}/blog/tents/,how to resole walking boots,1,30,8\n")
        self.collect("--no-suggest", "--gsc-queries", path)
        group = self.group("--site", HOST + "/blog/")["resole"]
        self.assertEqual(group["coverage"]["shown"], [{"url": HOST + "/blog/tents/", "searches": 2, "impressions": 120, "clicks": 2,
                                                       "position": 11.0}])
        self.assertIn("Read that page before planning a new one", group["because"][-1])

    def test_pages_from_a_file(self):
        path = self.file("pages.csv", f"url,title,H1,Headings\n{HOST}/a/,Walking boots,,How to wax; Sizes\n{HOST}/x/,Wax,,\n")
        groups = self.found(["wax walking boots", "wax walking boots tips"], "--pages", path, "--exclude", "/x/")
        self.assertEqual(groups["wax"]["coverage"]["verdict"], "section")
        self.assertIn("only their titles and headings were compared", self.last)
        self.refused("group", "--out", self.out, "--force", "--pages", self.file("p.csv", f"url\n{HOST}/a/\n"), words="title")

    def test_pages_from_an_audit(self):
        crawl = sitecrawl.Crawler(HOST + "/blog/", fetch=self.fetch, sleep=self.fail, delay=0, keep_text=True, assets=False,
                                  host_variants=False, probe=False).run()
        crawl["meta"]["finished_at"] = "2026-11-02T10:00:00"
        os.makedirs(os.path.join(self.dir, "audit"))
        path = self.file("audit/01_crawl.json", json.dumps(crawl))
        self.asked.clear()
        folder = os.path.dirname(path)
        groups = self.found(["wax walking boots", "wax walking boots tips"], "--audit", folder)
        self.assertEqual((groups["wax"]["suggested"], self.asked), ("expand", []))
        self.assertIn("found them on 2026-11-02", self.last)
        crawl["meta"]["settings"]["keep_text"] = False
        self.file("audit/01_crawl.json", json.dumps(crawl))
        base = ("group", "--out", self.out, "--force", "--audit")
        self.refused(*base, folder, words="without the words")
        self.refused(*base, self.dir, words="finished content-blog-audit")
        self.refused(*base, folder, "--site", HOST, words="Give one of")

    def test_a_site_that_cannot_be_read(self):
        self.lists("wax walking boots\n")
        self.refused("group", "--out", self.out, "--delay", "0", "--site", HOST + "/nothing/", words="No page with content")
        self.refused("group", "--out", self.out, "--site", HOST, "--include", "(", words="regular expression")
        self.assertFalse(os.path.exists(os.path.join(self.out, "02_groups.json")))

    def test_one_word_and_common_words_in_the_facts(self):
        for n in range(6):
            self.pages[f"/blog/b{n}/"] = html(f"Boots story {n} | Hobnail", "<p>Words.</p>")
        links = "".join(f"<a href='/blog/b{n}/'>x</a>" for n in range(6))
        self.pages["/blog/"] = self.pages["/blog/"].replace("<p>More", links + "<p>More")
        self.found(["walking boots tents", "tents for boots", "boots", "which boots"])
        facts = self.text("02_facts.md")
        self.assertIn('Words left out when a page does not hold the full label, being in the titles of more than 30% of the pages: '
                      '"boots" (9 titles)', facts)
        self.assertIn("**Suggested: new_or_expand.** Only one word was left to compare", facts)
        self.assertIn(f"- Page with that word in the title: Tents ({HOST}/blog/tents/)", facts)

    def test_the_facts_and_the_template(self):
        self.found(["wax walking boots", "wax walking boots tips", "clean walking boots", "clean walking boots fast",
                    "walking boots insoles"])
        facts = self.text("02_facts.md")
        for words in ("Nothing here is a search volume, a difficulty or a forecast", "a sort order, not a measure of demand",
                      ". wax walking boots\n", f'Found under the seed "{SEED}"', "| p001 | wax walking boots | other | customers: asked once | section |",
                      "## walking boots: 1 single question", "## How the groups were made"):
            self.assertIn(words, facts)
        template = self.json("03_plan.template.json")
        self.assertEqual(list(template), ["how_to_fill", "topics", "extra_topics"])
        fields = {line.split(":")[0] for line in template["how_to_fill"]}
        self.assertEqual(set(template["topics"][0]) - {"group", "label", "seed", "suggested", "evidence"} - fields, set())
        self.assertLess(max(map(len, template["how_to_fill"])), 300)
        self.assertEqual(list(template["topics"][0]), [
            "group", "label", "seed", "suggested", "evidence", "decision", "merge_into", "title", "main_question", "format",
            "purpose", "must_answer", "also_answer", "target_page", "priority", "effort_hours", "publish_before", "note"])
        self.assertEqual([t["group"] for t in template["topics"]], ["g01", "g02"])
        self.assertEqual(list(self.rows("groups.csv")[0]), tr.GROUP_COLUMNS)
        self.assertEqual([c for c in tr.GROUP_COLUMNS if c not in tr.group_row(self.data["groups"][0])], [])


# ---------------------------------------------------------------------------
# Step 2: interest over the year
# ---------------------------------------------------------------------------

def series(values, last=(2026, 11)):
    """{"2026-11": value} for monthly values that end with `last`."""
    end = date(*last, 1)
    return {tr.months_before(end, len(values) - 1 - i).strftime("%Y-%m"): v for i, v in enumerate(values)}


class PagesTest(unittest.TestCase):
    """The three rules of the comparison with the site."""

    def pages(self, *rows, fill=0):
        rows = [{"url": f"{HOST}/{n}/", "title": title, "h1": [], "headings": list(headings), "text": text, "noindex": False}
                for n, (title, headings, text) in enumerate(list(rows) + [(f"{chr(97 + i) * 5} notes", (), "") for i in range(fill)])]
        return tr.Pages(rows, ENGLISH)

    def verdict(self, pages, text):
        return pages.coverage(ENGLISH.content(text))["verdict"]

    def test_words_common_to_the_site_are_not_required(self):
        espresso = [(f"Espresso {w}", (), "") for w in ("beans", "cups")]
        pages = self.pages(("Descaling your machine", (), ""), *espresso, ("Best espresso", (), ""), fill=5)
        self.assertEqual((len(pages.rows), pages.common), (9, [{"word": "notes"[:4], "written": "notes", "pages": 5},
                                                               {"word": "espresso", "written": "espresso", "pages": 3}]))
        self.assertEqual(self.verdict(pages, "how to descale an espresso machine"), "covered")
        # 3 titles of 10 are exactly 30%, which is not more than that share.
        pages = self.pages(("Descaling your machine", (), ""), *espresso, ("Best espresso", (), ""), fill=6)
        self.assertNotIn("espresso", pages.common_words)
        self.assertEqual(self.verdict(pages, "how to descale an espresso machine"), "open")

    def test_every_word_is_tried_before_the_common_ones_are_left_out(self):
        rows = [("Why is my espresso sour?", (), ""), ("Drinks", ("Bitter espresso", "Tall cups"), "Milk with espresso.")]
        pages = self.pages(*rows, *[(f"Espresso {w}", (), "") for w in ("beans", "cups", "bars")], fill=4)
        self.assertEqual(pages.common_words & {"espresso"}, {"espresso"})
        found = pages.coverage(ENGLISH.content("sour espresso"))
        self.assertEqual((found["verdict"], found["key_words"], found["pages"][0]["url"]),
                         ("covered", ["espresso", "sour"], f"{HOST}/0/"))
        self.assertEqual(self.verdict(pages, "bitter espresso"), "section")
        self.assertEqual(self.verdict(pages, "milk espresso"), "unknown")       # a sentence does not decide the first pass
        self.assertEqual(self.verdict(pages, "espresso"), "unknown")
        self.assertEqual(self.verdict(pages, "tall espresso cups"), "section")      # second pass: "tall cups"

    def test_a_common_word_alone_does_not_make_a_heading_fit(self):
        pages = self.pages(("Descaling your machine", ("For espresso",), ""), *[(f"Espresso {w}", (), "") for w in
                                                                              ("beans", "cups", "bars")], fill=4)
        self.assertEqual(self.verdict(pages, "descale espresso machine"), "covered")

    def test_few_pages_have_no_common_word(self):
        self.assertEqual(self.pages(*[(f"Espresso {w}", (), "") for w in "abcdefg"]).common, [])
        self.assertEqual(len(self.pages(*[(f"Espresso {w}", (), "") for w in "abcdefgh"]).common), 1)

    def test_a_heading_sits_under_its_title(self):
        pages = self.pages(("Descaling your machine", ("How often to descale", "Vinegar"), "Use a filter with the machine."))
        self.assertEqual(self.verdict(pages, "how often should I descale my machine"), "section")
        self.assertEqual(pages.coverage(ENGLISH.content("how often to descale a machine"))["pages"][0]["match"],
                         'heading: "How often to descale"')
        self.assertEqual(self.verdict(pages, "vinegar machine"), "section")
        self.assertEqual(self.verdict(pages, "vinegar kettle"), "open")
        self.assertEqual(self.verdict(pages, "filter machine"), "mentioned")
        # Some words in one heading and the rest in another do not make a match.
        self.assertEqual(self.verdict(pages, "often vinegar"), "open")

    def test_one_word_is_too_little(self):
        pages = self.pages(("Coffee news", (), "Coffee is up."), ("Tea", (), "Coffee is down."))
        found = pages.coverage(ENGLISH.content("which coffee"))
        self.assertEqual((found["verdict"], found["pages"], [p["title"] for p in found["in_title"]]),
                         ("unknown", [], ["Coffee news"]))
        self.assertEqual(self.verdict(pages, "what is this"), "unknown")

    def test_what_is_suggested_for_one_word(self):
        for strength, expected in (("strong", "new_or_expand"), ("thin", "weak")):
            coverage = {**self.pages(("Coffee news", (), "")).coverage(["coffe"]), "shown": []}
            result, target, why = tr.suggest({"coverage": coverage, "numbers": {"evidence": strength}})
            self.assertEqual((result, target), (expected, None))
            self.assertIn("Only one word was left to compare", why[0])

    def test_joining(self):
        def part(verdict):
            return {"verdict": verdict, "pages": [], "in_title": []}
        for verdicts, expected in ((("open", "unknown"), "unknown"), (("section", "unknown"), "section"), (("open", "open"), "open"),
                                   (("mentioned", "covered"), "covered")):
            self.assertEqual(tr.join_coverage([part(v) for v in verdicts])["verdict"], expected)

    def test_the_page_to_add_to(self):
        target = {"url": HOST, "title": "Descaling your machine", "h1": [], "headings": ["How often to descale", "Hard water"]}
        text = "\n".join(tr.target_lines(target, [{"text": t} for t in (
            "How often should I descale my espresso machine?", "Can I descale with vinegar?", "Which espresso machine?")],
            frozenset(["espresso"]), ENGLISH))
        whole = "\n".join(tr.target_lines({**target, "title": "Fix sour espresso"}, [{"text": "Why is my espresso sour?"}],
                                          frozenset(["espresso"]), ENGLISH))
        self.assertIn('- Why is my espresso sour? (title: "Fix sour espresso")', whole)
        held, rest = text.split("No heading holds these questions:")
        self.assertIn('- How often should I descale my espresso machine? (heading: "How often to descale")', held)
        self.assertIn("Read it first. Add only what the answer there lacks", held)
        self.assertIn('- Can I descale with vinegar? (closest heading: "How often to descale")', rest)
        self.assertIn("too few words to compare. Look for them on the page yourself:\n\n- Which espresso machine?", rest)


class SeasonTest(Folder):
    FLAT = [100] * 12           # December to November

    def test_reading_a_trends_file(self):
        def read(text):
            return tr.read_trends(self.file("t.csv", text), TODAY)
        months, column = read("Category: All\n\nWeek,boots: (UK),tents: (UK)\n2026-10-04,10,1\n2026-10-11,<1,1\n2026-10-18,20,1\n"
                              "2026-11-01,50,1\n2026-12-01,99,1\n")
        self.assertEqual((months, column), ({"2026-10": 10.0, "2026-11": 50.0}, "boots: (UK)"))
        self.assertEqual(read("Month,boots\n2026-10,< 1\n2026-11,7\nnote,x\n")[0], {"2026-10": 0.0, "2026-11": 7.0})
        for text in ("a,b\n1,2\n", "Month,boots\nsoon,3\n", ""):
            with self.assertRaises(tr.InputProblem):
                read(text)

    def test_peaks_and_lows_in_every_year(self):
        year = [130] + [100] * 9 + [70, 100]        # December high, October low; the mean is 100
        season = tr.read_season(series(year * 2))
        self.assertEqual((season["peaks"], season["lows"], season["direction"]), ([12], [10], "level"))
        self.assertEqual(tr.read_season(series(self.FLAT + year))["peaks"], [])
        edge = tr.read_season(series(([125] + [100] * 9 + [80, 95]) * 2))
        self.assertEqual((edge["peaks"], edge["lows"]), ([12], [10]))
        under = tr.read_season(series(([124] + [100] * 9 + [81, 95]) * 2))
        self.assertEqual((under["peaks"], under["lows"]), ([], []))

    def test_direction(self):
        for last, expected in ((115, "up"), (114, "level"), (86, "level"), (85, "down")):
            self.assertEqual(tr.read_season(series(self.FLAT + [last] * 12))["direction"], expected)

    def test_fewer_than_24_months(self):
        season = tr.read_season(series([100] * 23))
        self.assertEqual((season["readable"], season["peaks"]), (False, []))
        self.assertIn("No season can be read from 23 months", tr.season_text({**season, "source": "trends", "name": "x"}))
        months = series([100] * 30)
        del months["2025-01"]
        self.assertEqual(tr.read_season(months)["months"], 22)

    def test_trends_attach_to_the_seed(self):
        self.lists("wax walking boots\nwax walking boots tips\n")
        path = self.file("t.csv", "Month,boots\n" + "".join(f"{m},{v}\n" for m, v in series(([200] + [100] * 11) * 2).items()))
        self.group("--trends", f"{SEED.upper()}={path}")
        self.assertEqual(self.data["seasons"][SEED][0]["peaks"], [12])
        self.assertIn("Interest peaks in December", self.text("02_facts.md"))
        self.assertIn("relative values from 0 to 100, not searches", self.text("02_facts.md"))
        self.refused("group", "--out", self.out, "--force", "--trends", f"tents={path}", words="not one of the seeds")
        self.refused("group", "--out", self.out, "--force", "--trends", f"{SEED}={path}", "--trends", f"{SEED}={path}", words="twice")
        self.refused("group", "--out", self.out, "--force", "--trends", "x", words="SEED=FILE")

    def test_wikipedia(self):
        self.lists("wax walking boots\n")
        items = [{"timestamp": m.replace("-", "") + "0100", "views": v} for m, v in series([300] * 24).items()]
        self.wiki = (200, {"items": items})
        self.group("--wikipedia", f"{SEED}=Hiking boot/A&B", "--contact", "https://hobnail.example/about")
        _, url, headers = self.asked[-1]
        self.assertEqual(url, "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
                              "Hiking_boot%2FA%26B/monthly/2024120100/2026113000")
        self.assertEqual(headers["User-Agent"], "content-topic-research/1.0 (https://hobnail.example/about)")
        self.assertEqual((self.data["seasons"][SEED][0]["months"], self.data["seasons"][SEED][0]["direction"]), (24, "level"))
        self.assertIn("readers of one article, not searches", self.last)
        for name in ("02_groups.json", "02_facts.md"):
            self.assertNotIn("hobnail.example/about", self.text(name))

    def test_wikipedia_without_contact_or_data(self):
        self.lists("wax walking boots\n")
        self.group("--wikipedia", f"{SEED}=Boot")
        self.assertEqual(self.asked, [])
        self.assertIn("policy asks scripts for contact information", self.last)
        self.group("--wikipedia", f"{SEED}=Boott", "--contact", "me")
        self.assertIn('no page views for an article called "Boott"', self.last)
        self.assertEqual(self.data["seasons"], {})
        self.wiki = (500, {})
        self.group("--wikipedia", f"{SEED}=Boot", "--contact", "me")
        self.assertIn("status 500", self.last)

    def test_the_next_peak(self):
        def first(peaks, start):
            return [d.isoformat()[:7] for d in tr.peak_dates(peaks, start)]
        self.assertEqual(first([11, 12], date(2027, 1, 4)), ["2027-11", "2028-11"])
        self.assertEqual(first([11, 12], date(2026, 12, 28)), ["2026-11", "2027-11"])
        self.assertEqual(first([1, 12], date(2027, 1, 4)), ["2026-12", "2027-12"])
        self.assertEqual(first([3, 9], date(2026, 12, 7)), ["2027-03", "2027-09"])

    def test_month_spans(self):
        self.assertEqual([tr.month_span(date(2026, a, 1), date(y, b, 28)) for a, y, b in ((3, 2026, 3), (11, 2026, 12), (12, 2027, 1))],
                         ["March 2026", "November to December 2026", "December 2026 to January 2027"])

    def test_hints(self):
        def hints(peaks, *ends, today=date(2026, 12, 7)):
            season = {"peaks": peaks}
            return tr.season_hints([{"id": f"g{n}", "title": "T", "seed": SEED, "ends_on": e, "seasons": [season]}
                                    for n, e in enumerate(ends)], today)
        self.assertEqual(hints([3], "2027-02-28"), [])
        self.assertEqual(hints([3], "2027-02-28", "2027-03-31", "2027-04-01"), [
            f'Interest in "{SEED}" peaks in March. Today, 2026-12-07, is outside it, and the next peak is March 2027. Finished '
            'inside those months: g1 "T", finished on 2027-03-31. Finished after those months: g2 "T", finished on 2027-04-01. To be ready '
            "before March 2027, give these a higher priority. Otherwise aim for the season that starts in March 2028"])
        self.assertEqual(hints([11, 12], "2027-01-03", "2026-12-31", today=date(2026, 12, 26)), [
            f'Interest in "{SEED}" peaks in November and December. Today, 2026-12-26, is inside the peak of November to December '
            '2026. Finished inside those months: g1 "T", finished on 2026-12-31. Finished after those months: g0 "T", finished on '
            "2027-01-03. The season to aim for now starts in November 2027"])
        across = hints([1, 12], "2027-01-31", today=date(2027, 1, 5))[0]
        self.assertIn("inside the peak of December 2026 to January 2027. Finished inside", across)
        self.assertNotIn("after those", across)
        self.assertEqual(hints([], "2027-03-07"), [])


# ---------------------------------------------------------------------------
# Step 3
# ---------------------------------------------------------------------------

class ScheduleTest(unittest.TestCase):
    def weeks(self, *hours, per_week=8):
        work = [{"effort_hours": h} for h in hours]
        tr.schedule(work, date(2026, 12, 7), per_week)
        return [(w["week"], w["weeks"]) for w in work], work

    def test_each_job_starts_where_the_last_one_ended(self):
        self.assertEqual(self.weeks(5, 5, 6)[0], [(1, 1), (1, 2), (2, 1)])
        self.assertEqual(self.weeks(20, 1)[0], [(1, 3), (3, 1)])

    def test_a_quick_job_is_not_split(self):
        self.assertEqual(self.weeks(7.5, 1, 1)[0], [(1, 1), (2, 1), (2, 1)])
        self.assertEqual(self.weeks(7.5, 1.5)[0], [(1, 1), (1, 2)])

    def test_dates(self):
        work = self.weeks(10)[1][0]
        self.assertEqual((work["starts_on"], work["ends_on"], work["recheck_on"]), ("2026-12-07", "2026-12-20", "2027-03-20"))

    def test_slugs(self):
        self.assertEqual([tr.slug_of(t) for t in ("What's a Caf\u00e9 boot?", "\u9774", "a" * 99)], ["whats-a-cafe-boot", "topic", "a" * 60])


class FinalizeTest(Folder):
    """The three commands from invented data to the briefs."""

    def setUp(self):
        super().setUp()
        self.pages = {
            "/blog/": html("Blog"),
            "/blog/care/": html("Walking boots: the long guide", "<h2>How to wax leather</h2><h2>Drying</h2><p>Keep them off "
                                "the stove.</p>"),
            "/blog/tents/": html("Tents", "<p>Leave wet walking boots in the porch.</p>")}
        self.pages["/blog/"] = html("Blog", "<a href='/blog/care/'>a</a><a href='/blog/tents/'>b</a>")
        self.suggestions = {SEED: ["resole walking boots", "walking boots reddit", "why walking boots reddit"]}
        self.stack[("outdoors", SEED)] = (200, {"items": [
            item("How often should I resole walking boots?", view_count=4000)], "quota_remaining": 90})
        sales = self.file("s.csv", "question,times\nCan you resole walking boots?,7\nHow do I wax walking boots?,2\nwax for walking boots,1\n"
                                   "Do walking boots shrink?,3\n")
        search = self.file("g.csv", f"Page,Query,Clicks,Impressions,Position\n{HOST}/blog/tents/,wet walking boots,4,300,9.5\n"
                                    f"{HOST}/blog/tents/,how to dry wet walking boots,1,50,14\n")
        self.collect("--stackexchange", "outdoors", "--questions", f"sales={sales}", "--gsc-queries", search)
        trends = self.file("t.csv", "Month,boots\n" + "".join(
            f"{m},{v}\n" for m, v in series(([100] * 3 + [200] + [100] * 8) * 2).items()))
        self.groups = self.group("--site", HOST + "/blog/", "--trends", f"{SEED}={trends}")
        self.ids = {p["text"]: p["id"] for p in self.data["phrases"]}
        self.names = {label: g["id"] for label, g in self.groups.items()}

    def plan(self, change=None, **by_label):
        """The template filled so that it passes, then changed by label."""
        data = self.json("03_plan.template.json")
        names = {name: label for label, name in self.names.items()}
        topics = {names.get(t["group"], t["label"]): t for t in data["topics"]}
        ids = self.ids
        for label, values in {
                "resole": dict(decision="new", title="Can walking boots be resoled?", main_question="Can you resole walking boots?",
                               format="explainer", purpose="Sell the repair service.", priority=1, effort_hours=6,
                               must_answer=[ids["Can you resole walking boots?"], ids["How often should I resole walking boots?"]]),
                "wax": dict(decision="expand", title="Which wax to use", main_question="Which wax suits leather boots?", priority=1,
                            effort_hours=1, must_answer=[ids["How do I wax walking boots?"]]),
                "wet": dict(decision="skip"), "reddit": dict(decision="skip")}.items():
            topics[label].update({**values, **by_label.get(label, {})})
        if change:
            change(data, topics)
        return self.file("run/03_plan.json", json.dumps(data))

    def refuse(self, *words, **kw):
        self.plan(**kw)
        err = self.refused("finalize", "--out", self.out, words=words)
        self.assertFalse(os.path.exists(os.path.join(self.out, "topics.csv")))
        self.assertFalse(os.path.exists(os.path.join(self.out, "briefs")))
        return err

    def finish(self, *argv, **kw):
        self.plan(**kw)
        self.last = self.ok("finalize", "--out", self.out, *argv)
        return self.rows("topics.csv")

    def test_the_groups_behind_the_plan(self):
        self.assertEqual({k: (g["numbers"]["evidence"], g["suggested"]) for k, g in self.groups.items()}, {
            "resole": ("strong", "new"), "wax": ("strong", "expand"), "wet": ("fair", "new"), "reddit": ("thin", "weak")})
        self.assertEqual(list(self.groups), ["resole", "wax", "wet", "reddit"])

    def test_the_sheet_and_the_schedule(self):
        rows = self.finish()
        self.assertEqual(list(rows[0]), tr.TOPIC_COLUMNS)
        self.assertEqual([(r["decision"], r["label"].split()[0], r["week"], r["ends_on"]) for r in rows], [
            ("expand", "wax", "1", "2026-12-13"), ("new", "resole", "1", "2026-12-13"), ("skip", "wet", "", ""),
            ("skip", "walking", "", "")])
        self.assertEqual({k: rows[1][k] for k in ("own_audience_count", "stack_views", "suggested_phrases", "search_impressions",
                                                  "coverage", "target_page", "brief")},
                         {"own_audience_count": "7", "stack_views": "4000", "suggested_phrases": "1", "search_impressions": "",
                          "coverage": "open", "target_page": "", "brief": "briefs/02-can-walking-boots-be-resoled.md"})
        self.assertEqual((rows[0]["target_page"], rows[2]["target_page"]), (HOST + "/blog/care/", ""))
        rows = self.finish("--hours-per-week", "4", "--start", "2027-02-01", wax=dict(priority=2))
        self.assertEqual([(r["label"].split()[0], r["week"], r["weeks"]) for r in rows[:2]], [("resole", "1", "2"), ("wax", "2", "1")])
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "briefs"))),
                         ["01-can-walking-boots-be-resoled.md", "02-which-wax-to-use.md"])
        self.assertIn("Removed briefs of an earlier plan", self.last)

    def test_the_brief_of_a_new_page(self):
        self.finish(resole=dict(note="The workshop says two resoles at most.", publish_before="2027-02-01"))
        brief = self.text("briefs/02-can-walking-boots-be-resoled.md")
        self.assertEqual([line[3:] for line in brief.split("\n") if line.startswith("## ")], [
            "The question it answers", "Questions to answer", "Evidence", "What the site already has", "Link to and from", "When",
            "Before writing", "How to tell whether it worked", "Questions from Stack Exchange"])
        for words in ("# New page: Can walking boots be resoled?", "about 6 hours. Week 1, 2026-12-07 to 2026-12-13. Priority 1",
                      "**Format**: explainer", "Sell the repair service.", "Where it was seen: sales: asked 7 times.",
                      "- [ ] How often should I resole walking boots? (outdoors.stackexchange.com: that question page had 4,000 views "
                      "since 2017, no accepted answer)", "- resole walking boots (suggested by Google)", "Do not add a section only",
                      "They are not searches", "No search volume is known", "None of the 3 pages read", f"Tents ({HOST}/blog/tents/)",
                      "Publish before **2027-02-01**", "Interest peaks in March", "The next peak starts in March 2027",
                      "The workshop says two resoles at most.", "did not look at the results page", "**2027-03-13**",
                      "https://outdoors.stackexchange.com/questions/1/x (outdoors.stackexchange.com, asked 2017, CC BY-SA 4.0)"):
            self.assertIn(words, brief)

    def test_the_brief_of_an_addition(self):
        self.finish()
        brief = self.text("briefs/01-which-wax-to-use.md")
        for words in ("# Add to an existing page: Which wax to use", f"add the answers below to {HOST}/blog/care/",
                      "This wording was chosen for the plan", "- How to wax leather\n- Drying", "The page already has a place for these questions. Read it first",
                      '- How do I wax walking boots? (heading: "How to wax leather")' ):
            self.assertIn(words, brief)
        self.finish(wax=dict(must_answer=[self.ids["wax for walking boots"], self.ids["Do walking boots shrink?"]]), change=self.lift(
            "Do walking boots shrink?", decision="merge", merge_into=self.names["wax"]))
        self.assertIn("No heading holds these questions:\n\n- Do walking boots shrink?\n",
                      self.text("briefs/01-which-wax-to-use.md"))

    def lift(self, *texts, **values):
        """A change that adds an extra topic made of these phrases."""
        def change(data, topics):
            data["extra_topics"].append({"phrases": [self.ids[t] for t in texts], **values})
        return change

    def test_the_agents_choice_of_further_questions(self):
        self.finish(resole=dict(also_answer=[self.ids["resole walking boots"]]))
        self.assertIn("Also asked:\n\n- resole walking boots (suggested", self.text("briefs/02-can-walking-boots-be-resoled.md"))
        topic = {"members": [seen_in(tr.SUGGESTED) for _ in range(30)], "must_answer": [], "also_answer": [], "main_question": "y"}
        for n, p in enumerate(topic["members"]):
            p["id"] = f"p{n}"
        self.assertEqual(len(tr.brief_questions(topic)[1]), tr.ALSO_ASKED)

    def test_merging(self):
        rows = self.finish(wet=dict(decision="merge", merge_into=self.names["wax"]),
                           wax=dict(must_answer=[self.ids["wet walking boots"]]))
        self.assertEqual((rows[0]["phrases"], rows[0]["search_impressions"], rows[0]["own_audience_count"]), ("4", "350", "3"))
        self.assertEqual([r["merge_into"] for r in rows if r["decision"] == "merge"], [self.names["wax"]])
        self.assertIn(f'- {self.names["wet"]} wet walking boots, into {self.names["wax"]} "Which wax to use"', self.text("04_summary.md"))

    def test_extra_topics(self):
        rows = self.finish(change=self.lift("Do walking boots shrink?", decision="new", title="Do boots shrink?", format="explainer",
                                            main_question="Do walking boots shrink?", priority=3, effort_hours=2,
                                            must_answer=[self.ids["Do walking boots shrink?"]]))
        extra = rows[2]
        self.assertEqual((extra["group"], extra["seed"], extra["own_audience_count"], extra["evidence"]), ("x1", SEED, "3", "strong"))
        self.assertEqual(self.json("04_summary.json")["single_questions_not_used"]["count"], 0)

    def test_the_name_of_an_extra_topic(self):
        def name(**values):
            self.finish(change=self.lift("Do walking boots shrink?", **{"decision": "merge", "merge_into": self.names["wax"], **values}))
            return self.json("04_summary.json")["merged"][0]["label"]
        self.assertEqual(name(), "Do walking boots shrink?")
        self.assertEqual(name(group="x9", label="X9"), "Do walking boots shrink?")
        self.assertEqual(name(title="Shrinking"), "Shrinking")
        self.assertEqual(name(title="Shrinking", label="shrink"), "shrink")
        self.assertIn('- x1 shrink, into', self.text("04_summary.md"))
        self.assertIn('It includes the phrases of x1 "shrink".', self.text("briefs/01-which-wax-to-use.md"))
        with mock.patch.object(tr, "LABEL_LETTERS", 12):
            self.assertEqual(name(), "Do walkin...")

    def test_one_phrase_that_carries_the_numbers(self):
        stack, resole = self.ids["How often should I resole walking boots?"], self.names["resole"]
        sales = self.ids["Can you resole walking boots?"]
        self.finish(resole=dict(must_answer=[sales]))
        [caution] = self.json("04_summary.json")["cautions"]
        for words in (f'{resole} "Can walking boots be resoled?" gets 4,000 of its 4,000 Stack Exchange views', f'{stack} "How often',
                      f'phrases ["{stack}"], decision skip'):
            self.assertIn(words, caution)
        self.assertIn(caution, self.text("04_summary.md").split("## Sources")[0])
        self.finish(resole=dict(must_answer=[sales], also_answer=[stack]))
        self.assertEqual(self.json("04_summary.json")["cautions"], [])
        self.finish(resole=dict(must_answer=[sales]), change=self.lift("How often should I resole walking boots?", decision="skip",
                                                                      note="x"))
        self.assertEqual(self.json("04_summary.json")["cautions"], [])

    def test_the_share_that_carries_the_numbers(self):
        def cautions(first, second, chosen=None):
            members = [{**seen_in(tr.SEARCH, impressions=n), "id": i} for i, n in (("p1", first), ("p2", second))]
            return tr.dominant_phrases({"id": "g1", "title": "T", "members": members, "numbers": tr.evidence_of(members),
                                        "must_answer": [], "also_answer": [], "chosen_in": chosen or {}})
        self.assertEqual(cautions(50, 50), [])
        self.assertIn('51 of its 100 Search Console impressions from one phrase', cautions(51, 49)[0])
        self.assertIn("delete it from the phrases of x2", cautions(51, 49, {"p1": "x2"})[0])

    def test_an_extra_topic_takes_phrases_out_of_a_group(self):
        rows = self.finish(change=self.lift("resole walking boots", decision="skip"))
        self.assertEqual({r["group"]: r["phrases"] for r in rows}[self.names["resole"]], "2")

    def test_summary(self):
        self.finish(wet=dict(decision="skip", note="Belongs to the shop."), resole=dict(publish_before="2026-12-10"))
        summary = self.json("04_summary.json")
        self.assertEqual({d: f["topics"] for d, f in summary["decisions"].items()}, {"new": 1, "expand": 1, "skip": 2, "merge": 0})
        self.assertEqual((summary["hours"], summary["weeks"], len(summary["cautions"])), (7, 1, 1))
        self.assertEqual([c["label"] for c in summary["changed"]], ["wet walking boots"])
        text = self.text("04_summary.md")
        for words in ("should be published before 2026-12-10", "## Sources", "No number in this plan is a search volume", "## Schedule",
                      f"- {HOST}/blog/care/: Which wax to use", "## Skipped: 2", "Belongs to the shop.", "## Suggestions changed: 1",
                      "Interest peaks in March", "## Single questions not used: 1, of which 1 came from your own audience", "Do walking boots shrink? (sales: asked 3 times)"):
            self.assertIn(words, text)
        self.assertEqual(summary["season_hints"], [])
        self.finish("--today", "2027-02-26", "--start", "2027-03-01")
        self.assertIn("Today, 2027-02-26, is outside it, and the next peak is March 2027. Finished inside those months: ", self.last)

    def test_the_untouched_template_lists_every_problem(self):
        with open(os.path.join(self.out, "03_plan.template.json"), encoding="utf-8") as f:
            self.file("run/03_plan.json", f.read())
        self.refused("finalize", "--out", self.out, words=["4 problems", "decision is blank", "Nothing was written"])

    def test_refusals_of_work(self):
        for label in ("resole", "wax"):
            for values, words in ((dict(title=""), "needs a title"), (dict(main_question=" "), "needs main_question"),
                                  (dict(priority=4), "priority must be 1, 2 or 3"), (dict(priority=True), "priority must be"),
                                  (dict(effort_hours=0), "effort_hours above 0"), (dict(effort_hours="2"), "effort_hours above 0"),
                                  (dict(must_answer=[]), "at least one phrase id in must_answer"),
                                  (dict(must_answer="p001"), "must be a list of phrase ids"),
                                  (dict(must_answer=["p999"]), "no such phrase"), (dict(format="poem"), "format is 'poem'"),
                                  (dict(publish_before="spring"), "is not a date"), (dict(title=3), "title must be text"),
                                  (dict(decision="write"), "decision is 'write'")):
                self.assertIn(self.names[label], self.refuse(words, **{label: values}))
        self.refuse("format is blank", resole=dict(format=""))
        self.refuse("expand needs target_page", wax=dict(target_page=""))
        self.refuse("not among the 3 pages that were read", wax=dict(target_page=HOST + "/blog/other/"))

    def test_the_target_page_in_another_spelling(self):
        self.assertEqual(self.finish(wax=dict(target_page="http://www.hobnail.example/blog/care"))[0]["target_page"],
                         HOST + "/blog/care/")

    def test_refusals_of_notes(self):
        self.refuse("skip needs a note saying why, because the evidence is strong", wax=dict(decision="skip"))
        new = dict(decision="new", title="T", main_question="Q?", format="list", priority=1, effort_hours=1,
                   must_answer=[self.ids["walking boots reddit"]])
        self.refuse("new needs a note saying why, because the evidence is thin", reddit=new)
        self.finish(reddit={**new, "note": "The shop runs that forum."})

    def test_refusals_of_covered_topics(self):
        path = os.path.join(self.out, "02_groups.json")
        data = self.json("02_groups.json")
        data["groups"][0].update(suggested="covered", target_page=HOST + "/blog/care/")
        tr.save_json(path, data)
        self.refuse(f"because a page on it exists ({HOST}/blog/care/)")

    def test_refusals_of_merges(self):
        wax, wet = self.names["wax"], self.names["wet"]
        for into, words in (("", "merge needs merge_into"), ("g99", "no such topic"), (wet, "names the topic itself"),
                            (self.names["reddit"], "itself skipped")):
            self.refuse(words, wet=dict(decision="merge", merge_into=into))
        self.refuse("itself merged", wet=dict(decision="merge", merge_into=self.names["reddit"]),
                    reddit=dict(decision="merge", merge_into=wax))

    def test_refusals_of_phrases(self):
        single, resole = self.ids["Do walking boots shrink?"], self.ids["resole walking boots"]
        self.refuse("two topics would use it", wax=dict(must_answer=[resole]))
        self.refuse(f'phrases ["{single}"], decision merge and merge_into {self.names["wax"]}', wax=dict(must_answer=[single]))

        def twice(data, topics):
            data["extra_topics"] = [{"phrases": [single], "decision": "skip", "note": "x"}] * 2 + [{"phrases": ["p999"]}, {}, 3]
        err = self.refuse(f"{single} is used by two topics: x1 and x2", change=twice)
        for words in ("x3: there is no phrase p999", "x4: an extra topic needs phrases", "entry 5 of extra_topics is not an object"):
            self.assertIn(words, err)
        self.refuse("which belongs to x1", resole=dict(must_answer=[resole]), change=self.lift("resole walking boots", decision="skip"))

    def test_refusals_of_twins(self):
        def twin(data, topics):
            topics["wet"].update({**topics["resole"], "group": topics["wet"]["group"], "label": "wet",
                                  "must_answer": [self.ids["wet walking boots"]], "title": "can walking boots be RESOLED"})
        err = self.refuse("both new with the same title", change=twin)
        self.assertIn("both new with the same main_question", err)

    def test_entries_must_match_the_groups(self):
        def change(data, topics):
            topics["wet"]["group"] = "g77"
            data["topics"] += [dict(topics["resole"]), {"decision": "skip"}]
            topics["wax"]["label"] = "polish"
        err = self.refuse("g77: there is no such group", change=change)
        for words in ("(wet walking boots): no entry in the plan", "listed more than once", "entry 6 of topics has no group", 'its label is "polish"'):
            self.assertIn(words, err)

    def test_any_target_when_the_site_is_not_known(self):
        self.group()
        self.finish(wax=dict(target_page=HOST + "/blog/anything/"))
        brief = self.text("briefs/01-which-wax-to-use.md")
        self.assertIn("was not read for this plan. Read it first", brief)
        self.assertIn("Not known: the site was not read", self.text("briefs/02-can-walking-boots-be-resoled.md"))

    def test_bad_files_and_options(self):
        self.refused("finalize", "--out", self.out, words="03_plan.template.json")
        for text in ("{", "[]", '{"topics": 3}'):
            self.file("run/mine.json", text)
            self.refused("finalize", "--out", self.out, "--plan", "mine.json")
        self.plan()
        self.refused("finalize", "--out", self.out, "--start", "soon", words="not a date")
        self.refused("finalize", "--out", self.dir, words="Run the group step first")
        for hours in ("0", "-1", "nan"):
            with self.assertRaises(SystemExit) as stopped, contextlib.redirect_stderr(io.StringIO()):
                tr.main(["finalize", "--out", self.out, "--hours-per-week", hours])
            self.assertEqual(stopped.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
