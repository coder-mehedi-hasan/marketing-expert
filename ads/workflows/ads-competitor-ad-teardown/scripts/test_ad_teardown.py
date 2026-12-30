#!/usr/bin/env python3
"""Offline tests for ad_teardown.py.

No network, no key and no waiting. The companies and their ads are invented. Landing pages come from a stand-in for the network
that also writes down every request and every pause.

Run:
    python3 -m unittest test_ad_teardown -v
"""
from __future__ import annotations

import contextlib
import copy
import csv
import dataclasses
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ad_teardown as at  # noqa: E402
from sitecrawl import Response  # noqa: E402

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
TODAY = "2026-12-30"
LONG_TEXT = "Sleep well on a mattress that is made by hand in our own small workshop. " * 6


def answer(body="", status: int = 200, kind: str = "text/html; charset=utf-8", **headers) -> Response:
    return Response(url="", status=status, headers={"content-type": kind, **headers}, body=body.encode("utf-8"))


def redirect(to: str) -> Response:
    return answer(status=301, location=to)


def page(body: str = "", title: str = "Beds") -> str:
    return f"<html><head><title>{title}</title><script>var x = 77;</script></head><body>{body}<p>{LONG_TEXT}</p></body></html>"


def ago(days: int, day: str = TODAY) -> str:
    return (date.fromisoformat(day) - timedelta(days=days)).isoformat()


def ad(key: str, started: str | None = None, ended: str | None = None, **more) -> dict:
    """An ad row. Its text is made from it with text_of, so that a view holds it."""
    row = {"ad": key, "view": "v1", "library_id": "", "status": "active", "status_words": "", "started": started, "started_as_shown": f"Began {started}" if started else "",
           "ended": ended, "ended_as_shown": f"Last seen {ended}" if ended else "", "format": "image", "versions": None, "versions_as_shown": "", "headline": f"Headline {key}",
           "body": f"Body of {key}", "cta": "", "offer_kind": "none", "offer_as_shown": "", "angle": "comfort", "proof_as_shown": "", "landing_as_shown": "", "landing_url": "",
           "published": [], "note": ""}
    row.update(more)
    if not row["headline"] and not row["body"]:
        row.update(angle="", note=row["note"] or "A picture of a bed")
    return row


def text_of(rows: list[dict]) -> str:
    fields = at.HELD_FIELDS + ("landing_as_shown", "landing_url")
    return "\n".join([line for row in rows for line in [row[f] for f in fields if row[f]] + [p["as_shown"] for p in row["published"]]] + ["End of the list"])


class Folder(unittest.TestCase):
    """A folder for the run, a fake web, and short ways to run the tool."""

    def setUp(self) -> None:
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.out = os.path.join(self.dir, "out")
        self.web: dict = {}
        self.sent: list = []
        self.slept: list = []

    def fetch(self, url, method="GET", headers=None, timeout=20.0, max_bytes=0):
        self.assertEqual(method, "GET")
        self.assertEqual(headers, {"User-Agent": at.USER_AGENT})
        self.sent.append(url)
        found = self.web.get(url, answer(status=404))
        return dataclasses.replace(answer(found) if isinstance(found, str) else found, url=url)

    def main(self, *args) -> tuple:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = at.main([str(a) for a in args], fetch=self.fetch, sleep=self.slept.append, now=lambda: NOW)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *args) -> str:
        code, out, err = self.main(*args)
        self.assertEqual(code, 0, err)
        return out

    def refused(self, *args, lines: int = 1) -> str:
        code, _, err = self.main(*args)
        self.assertEqual(code, 2, err)
        self.assertNotIn("Traceback", err)
        if lines:
            self.assertEqual(len(err.strip().split("\n")), lines, err)
        return err

    def start(self, *more, rivals=("Tarn=tarn.example", "Fell=fell.example"), own="Lumo=lumo.example", libraries=("meta",), out: str = "") -> str:
        args = [a for r in rivals for a in ("--rival", r)] + (["--own", own] if own else []) + [a for key in libraries for a in ("--library", key)]
        return self.ok("start", "--out", out or self.out, "--today", TODAY, *args, *more)

    def look(self, text: str, *more, who: str = "Tarn", library: str = "meta", seen_in: str = "person", how: str = "copied", name: str = "seen.txt", out: str = "", ok: bool = True):
        args = ("look", "--out", out or self.out, "--advertiser", who, "--library", library, "--file", self.file(name, text), "--seen-in", seen_in, "--how", how, "--today", TODAY, *more)
        return self.ok(*args) if ok else self.refused(*args)

    def json(self, name: str, folder: str = "") -> dict:
        with open(os.path.join(folder or self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name: str) -> str:
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return f.read()

    def csv(self, name: str) -> list:
        with open(os.path.join(self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def file(self, name: str, text: str) -> str:
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def edit(self, change, folder: str = "") -> None:
        """Change 03_ads.json with a function that gets the file and its sources by advertiser and library."""
        ads = self.json(at.ADS_FILE, folder)
        change(ads, {(s["advertiser"], s["library"]): s for s in ads["sources"]})
        at.save_json(os.path.join(folder or self.out, at.ADS_FILE), ads)

    def scene(self, ads: dict, *more, looks: dict | None = None, look_args=("--country", "Denmark", "--filters", "all"), out: str = "", own="Lumo=lumo.example", **start) -> None:
        """A started run with one look and the rows for each advertiser in Meta's library."""
        self.start(*more, own=own, out=out, **start)
        for who, rows in ads.items():
            self.look((looks or {}).get(who) or text_of(rows), *look_args, who=who, out=out)

        def fill(file, sources):
            labels = sorted({r["angle"] for rows in ads.values() for r in rows if r["angle"]} | {"comfort"})
            file["angle_labels"] = [{"label": label, "means": f"leads with {label}"} for label in labels]
            for who, rows in ads.items():
                sources[(who, "meta")].update(ads=copy.deepcopy(rows), listed_as="End of the list")
        self.edit(fill, out)

    def result(self, folder: str = "") -> dict:
        self.ok("finalize", "--out", folder or self.out, "--today", TODAY)
        return self.json(at.RESULT_FILE, folder)

    def problems(self) -> str:
        return self.refused("finalize", "--out", self.out, "--today", TODAY, lines=0)

    def found(self, code: str, who: str = "") -> list[dict]:
        return [f for f in self.result()["findings"] if f["code"] == code and who in ("", f["advertiser"])]


# ---------------------------------------------------------------------------
# Words, numbers and dates
# ---------------------------------------------------------------------------

class ReadingWords(unittest.TestCase):
    def test_whole_words(self):
        for needle, text, there in (
                ("Active", "Inactive", False), ("active", "It is ACTIVE now", True), ("Active", "ActiveLibrary", True), ("20", "120 beds", False), ("20", "20.5", False),
                ("20%", "Get 20% off", True), ("20%", "Get 120% off", False), ("Don't  wait", "don\u2019t wait", True), ('"Best bed"', "\u201cBest bed\u201d", True), ("", "x", False)):
            with self.subTest(needle=needle, text=text):
                self.assertEqual(at.holds_words(needle, at.plain(text)), there)

    def test_numbers(self):
        for text, value in (("1,299", 1299), ("1.299,50", 1299.5), ("0.299", 0.299), ("12,5", 12.5), ("1,234,567", 1234567)):
            self.assertEqual(at.read_number(text), value)
        self.assertIsNone(at.read_number("12.11.2026"))
        self.assertEqual(at.figures_in("10k in 2.1.3"), [("10k", 10000), ("2", 2), ("1", 1), ("3", 3)])
        self.assertEqual(at.figures_in("A4 and v2, the 2nd of 7", claims=True), [("7", 7)])

    def test_dates_in_every_form(self):
        for text in ("12 Nov 2026", "Nov 12, 2026", "12 November 2026", "November 12, 2026", "2026-11-12", "2026/11/12", "2026.11.12", "12th Nov 2026", "NOV 12 2026"):
            with self.subTest(text):
                self.assertEqual([d["readings"] for d in at.scan_dates(f"Began {text}.")], [["2026-11-12"]])
        for text in ("25/11/2026", "11/25/2026", "25.11.2026", "25-11-2026"):
            with self.subTest(text):
                self.assertEqual(at.scan_dates(text)[0]["readings"], ["2026-11-25"])

    def test_a_date_with_two_readings(self):
        self.assertEqual(at.scan_dates("03/04/2026")[0]["readings"], ["2026-04-03", "2026-03-04"])
        self.assertEqual(at.scan_dates("04/04/2026")[0]["readings"], ["2026-04-04"])

    def test_what_is_no_date(self):
        for text in ("31 Feb 2026", "12 Nov", "99/99/2026", "Version 1.2.3", "12/11/26", "2026", "Marching 12, 2026"):
            with self.subTest(text):
                self.assertEqual(at.scan_dates(text), [])

    def test_a_range_has_two_dates(self):
        self.assertEqual([d["readings"][0] for d in at.scan_dates("12 Nov 2026 - 3 Dec 2026")], ["2026-11-12", "2026-12-03"])

    def test_tracking_parameters(self):
        self.assertEqual(at.clean_address("https://tarn.example/a?utm_source=x&size=2&GCLID=1&fbclid=3&_hsenc=4#top"), "https://tarn.example/a?size=2")
        self.assertEqual(at.clean_address("https://tarn.example?UTM_Campaign=x"), "https://tarn.example/")
        self.assertEqual(at.clean_address("tarn.example"), "")
        for name in at.TRACKING_PARAMS:
            self.assertEqual(at.clean_address(f"https://tarn.example/a?{name}=1"), "https://tarn.example/a")


# ---------------------------------------------------------------------------
# A look
# ---------------------------------------------------------------------------

def view_of(text: str, html: bool = False, site: str = "tarn.example") -> dict:
    return at.make_view("v1", text.encode("utf-8"), text, html, site)


class ReadingALook(unittest.TestCase):
    def test_plain_text(self):
        view = view_of("  First   line \n\n\u200bSecond line\nSee https://tarn.example/beds?x=1.\n")
        self.assertEqual(view["lines"], ["First line", "Second line", "See https://tarn.example/beds?x=1."])
        self.assertEqual([(link["url"], link["line"]) for link in view["links"]], [("https://tarn.example/beds?x=1", 3)])

    def test_saved_html(self):
        view = view_of("<html><head><title>Not this</title><style>b{}</style></head><body><script>no()</script><template>no</template><svg><text>no</text></svg>"
                       "<noscript>no</noscript><div>Sleep <b>better</b></div><p>Shop<br>now</p><a href='https://tarn.example/a?b=1&amp;c=2'>Go</a>"
                       "<a href='/inner'>Inner</a><a href='mailto:x'>Mail</a></body></html>", True)
        self.assertEqual(view["lines"], ["Sleep better", "Shop", "now", "GoInnerMail"])
        self.assertEqual([(link["url"], link["words"]) for link in view["links"]], [("https://tarn.example/a?b=1&c=2", "Go")])

    def test_an_address_inside_an_address(self):
        view = view_of("<a href='https://click.example/l?u=https%3A%2F%2Ftarn.example%2Fsale%3Futm_campaign%3Dwinter&h=1'>Shop</a>", True)
        self.assertEqual([(link["url"], link["inside"]) for link in view["links"]],
                         [("https://click.example/l?u=https%3A%2F%2Ftarn.example%2Fsale%3Futm_campaign%3Dwinter&h=1", False), ("https://tarn.example/sale?utm_campaign=winter", True)])
        self.assertTrue(at.ViewText(view).holds_address("https://tarn.example/sale?utm_campaign=winter"))

    def test_the_cut(self):
        lines, was_cut = at.kept_lines(["abc", "defgh"], 5)
        self.assertEqual((lines, was_cut), (["abc", "de"], True))
        self.assertEqual(at.kept_lines(["abc", "de"], 5), (["abc", "de"], False))
        view = view_of("x" * (at.MAX_LOOK_CHARS + 10))
        self.assertTrue(view["cut"])
        self.assertEqual(len(view["lines"][0]), at.MAX_LOOK_CHARS)

    def test_lines_that_repeat(self):
        hints = view_of("Sponsor\nID: 11\nSponsor\nID: 12\nSponsor\nID: 13\nID: 14\nTwice\nTwice")["hints"]
        self.assertEqual(hints["same_lines"], [{"text": "Sponsor", "count": 3, "lines": [1, 3, 5]}])
        self.assertEqual(hints["same_shapes"], [{"text": "ID: #", "count": 4, "lines": [2, 4, 6]}])

    def test_offers_and_buttons(self):
        hints = view_of("Get 20% off today\nOnly $1,299 or 49 EUR\nFree trial for you\nSHOP NOW\nshop now\nShop now or later\nA quiet line")["hints"]
        self.assertEqual([(o["line"], o["words"]) for o in hints["offers"]], [(1, ["20%", "off"]), (2, ["$1,299", "49 EUR"]), (3, ["Free trial"])])
        self.assertEqual(hints["buttons"], [{"words": "shop now", "count": 2, "lines": [4, 5]}])

    def test_from_needs_a_price(self):
        for text in ("Typed from the screen.", "Better from the first night", "from 9 try it", "from 20 shops"):
            self.assertEqual(view_of(text)["hints"]["offers"], [], text)
        for text in ("Beds from \u00a39", "From 9 EUR", "from $1,299 a bed"):
            self.assertIn("from", [w.lower() for w in view_of(text)["hints"]["offers"][0]["words"]], text)

    def test_every_offer_word_and_button(self):
        for word in at.OFFER_WORDS:
            self.assertTrue(view_of(f"x {word} y")["hints"]["offers"], word)
        for word in at.BUTTONS:
            self.assertEqual(view_of(word.upper())["hints"]["buttons"][0]["words"], word)

    def test_hosts(self):
        hints = view_of("TARN.EXAMPLE\nshop.tarn.example/beds\nhttps://www.other.example/a\nBuy today.Shop more")["hints"]
        self.assertEqual({(h["host"], h["count"], h["on_site"]) for h in hints["hosts"]},
                         {("tarn.example", 1, True), ("shop.tarn.example", 1, True), ("other.example", 1, False)})

    def test_counts_and_published_figures(self):
        hints = view_of("~120 results\n45 ads\n1,200 results\n3 ads use this picture\nReach: 10,000\nImpressions 1K-2K\nReach out")["hints"]
        self.assertEqual([c["number"] for c in hints["counts"]], [120, 45, 1200])
        self.assertEqual([p["line"] for p in hints["published"]], [5, 6])

    def test_targets(self):
        view = at.ViewText(view_of("SHOP.TARN.EXAMPLE\nwww.fell.example\nrill.example.org\nhttps://tarn.example/autumn-sale"))
        for shown, there in (("shop.tarn.example", True), ("fell.example", True), ("rill.example", False), ("tarn.example/autumn", False), ("tarn.example/autumn-sale", True),
                             ("own.example", False)):
            with self.subTest(shown):
                self.assertEqual(view.holds_target(shown), there)
        self.assertFalse(at.ViewText(view_of("SHOP.TARN.EXAMPLE")).holds_target("tarn.example"))
        self.assertFalse(view.holds_address("https://tarn.example/autumn"))

    def test_the_spread_takes_the_nearest_places(self):
        view = at.ViewText(view_of("\n".join(["Active", "Bed one"] + ["x"] * 60 + ["Active", "Bed two"])))
        self.assertEqual(view.spread(["Active", "Bed two"]), 1)
        self.assertEqual(view.spread(["Bed one", "Bed two"]), 62)


class Looking(Folder):
    def test_who_may_open_what(self):
        self.start(libraries=("meta", "google", "linkedin", "tiktok"))
        for library in ("meta", "linkedin", "tiktok"):
            err = self.look("text", library=library, seen_in="browser", ok=False)
            self.assertIn("robots.txt", err)
            self.assertIn("--seen-in person", err)
            self.look("text", library=library)
        self.look("text", library="google", seen_in="browser")
        self.look("text", library="google")

    def test_another_library_needs_a_note(self):
        self.start("--library-name", "Harbour Ad Archive", libraries=("other",))
        self.assertIn("--allowed-note", self.look("text", library="other", seen_in="browser", ok=False))
        self.look("text", library="other")
        self.look("text", "--allowed-note", "robots.txt is open and the terms allow reading", library="other", seen_in="browser")
        self.assertIn("robots.txt is open and the terms allow reading", self.text(at.FOUND_MD))
        self.assertIn("on facebook.com", self.look("text", "--allowed-note", "fine", "--url", "https://www.facebook.com/x", library="other", seen_in="browser", ok=False))

    def test_a_known_library_cannot_pass_as_another(self):
        for name in ("Facebook ads", "Meta library", "LinkedIn", "Tik Tok ads", "Google Ads"):
            self.assertIn("Use --library", self.refused("start", "--out", self.out, "--rival", "Tarn", "--library", "other", "--library-name", name))

    def test_labels(self):
        self.start()
        self.assertIn("view v1", self.look("one"))
        self.assertIn("view v2", self.look("two"))
        self.assertIn("It replaces the earlier view", self.look("three", "--view", "V1"))
        self.assertEqual([v["lines"] for v in self.json(at.RUN_FILE)["sources"][1]["views"]], [["three"], ["two"]])
        for bad in ("a b", "", "x" * 21, "a/b"):
            self.assertIn("--view", self.look("x", "--view", bad, ok=False))
        for _ in range(at.MAX_VIEWS - 2):
            self.look("more")
        self.assertIn("is the most", self.look("more", ok=False))
        self.look("again", "--view", "v6")

    def test_days(self):
        self.start()
        self.assertIn("later than", self.look("x", "--seen-on", "2026-12-31", ok=False))
        self.assertIn("is not a date", self.look("x", "--seen-on", "30.12.2026", ok=False))
        self.look("x", "--seen-on", "2026-12-01")
        self.assertIn("on 2026-12-01", self.text(at.FOUND_MD))

    def test_files(self):
        self.start()
        self.assertIn("holds no text", self.look(" \n", ok=False))
        self.assertIn("Cannot read", self.refused("look", "--out", self.out, "--advertiser", "Tarn", "--library", "meta", "--file", "missing.txt", "--seen-in", "person",
                                                  "--how", "copied"))
        self.look("<div>Bed</div><a href='https://tarn.example/a'>Go</a>")
        self.assertIn("https://tarn.example/a  Go", self.text("looks/tarn.meta.v1.links.txt"))
        self.assertIn("    1  Bed", self.text("looks/tarn.meta.v1.txt"))
        self.look("Bed", "--view", "v1")
        self.assertFalse(os.path.exists(os.path.join(self.out, "looks/tarn.meta.v1.links.txt")))
        self.look("Plain text in a file with that name", name="seen.html")
        self.assertEqual(self.json(at.RUN_FILE)["sources"][1]["views"][1]["kind"], "html")

    def test_the_full_addresses_are_listed(self):
        self.start()
        inner = "https://click.example/l?u=https%3A%2F%2Ftarn.example%2Fsale"
        self.look(f"<p>Bed</p><a href='{inner}'>Go</a><p>x</p><a href='{inner}'>Go</a>")
        found = self.text(at.FOUND_MD)
        for line in (f"- 2: {inner} (2 times)", "- 2: https://tarn.example/sale [inside another address] (2 times)", "The file is `looks/tarn.meta.v1.links.txt`."):
            self.assertIn(line, found)
        self.assertEqual(found.count("links.txt"), 1)
        self.look("\n".join(f"https://tarn.example/{n}" for n in range(43)), who="Fell")
        found = self.text(at.FOUND_MD)
        self.assertIn("- 40: https://tarn.example/39\n", found)
        self.assertNotIn("https://tarn.example/40", found)
        self.assertIn("And 3 more in `looks/fell.meta.v1.txt`.", found)
        self.look("No address", who="Lumo")
        self.assertEqual(self.text(at.FOUND_MD).count("**Full addresses**"), 2)

    def test_rtf_is_refused(self):
        self.start()
        for text in ("{\\rtf1\\ansi Bed}", "\ufeff\n{\\rtf1 Bed}"):
            self.assertIn("plain text or as HTML", self.look(text, name="seen.txt", ok=False))
        self.look("A line on {\\rtf files")

    def test_what_is_stored_is_printed_and_nothing_is_sent(self):
        self.start()
        self.assertIn("3 looks still to do", self.text(at.FOUND_MD))
        self.assertIn("--seen-in person --how copied", self.text(at.FOUND_MD))
        self.look("~120 results\nOnce\n03/04/2026", "--country", "Denmark", "--filters", "active ads", "--note", "to the end", "--url", "https://www.facebook.com/x", how="typed")
        found = self.text(at.FOUND_MD)
        for words in ("Seen by a person, typed from a picture or a video, on 2026-12-30, from Denmark, filters: active ads", "Note: to the end", "speaks of 120", "two readings",
                      "2 looks still to do", "The check proves only", "Address: https://www.facebook.com/x"):
            self.assertIn(words, found)
        self.assertEqual(self.sent, [])

    def test_the_ready_command_for_google(self):
        self.start(libraries=())
        found = self.text(at.FOUND_MD)
        self.assertIn("--library google --file FILE --seen-in browser", found)
        self.assertIn("--library meta --file FILE --seen-in person", found)
        self.assertIn("up to 5 common variations", found)


# ---------------------------------------------------------------------------
# What finalize refuses
# ---------------------------------------------------------------------------

class Refusals(Folder):
    def setUp(self) -> None:
        super().setUp()
        self.rows = [ad("A1", ago(10), landing_as_shown="tarn.example", landing_url="https://tarn.example/beds"), ad("A2", ago(40))]

    def refuse(self, change, *words: str) -> str:
        """One change to a good file gives exactly one problem, and it names the place."""
        self.scene({"Tarn": self.rows, "Lumo": [ad("L1", ago(5))]}, "--force")
        self.result()
        self.edit(change)
        err = self.problems()
        self.assertIn(" 1 problem:", err)
        for word in words:
            self.assertIn(word, err)
        return err

    def row(self, *words: str, **fields) -> str:
        return self.refuse(lambda file, s: s[("Tarn", "meta")]["ads"][0].update(fields), "Tarn, Meta Ad Library, A1", *words)

    def source(self, *words: str, **fields) -> str:
        return self.refuse(lambda file, s: s[("Tarn", "meta")].update(fields), "Tarn, Meta Ad Library", *words)

    def move(self, *words: str, **fields) -> str:
        good = {"move": "Try a page of its own", "kind": "test", "why": "It repeats", "rests_on": ["Tarn / A1"], "first_step": "Write it", "watch": "Sign-ups"}
        return self.refuse(lambda file, s: file.update(moves=[{**good, **fields}]), "move 1", *words)

    def test_the_file(self):
        self.refuse(lambda file, s: file["run"].update(fingerprint="x"), "the fingerprint is not the one of this run")
        self.refuse(lambda file, s: file["run"].update(made="2020-01-01"), "`run` was changed")
        self.refuse(lambda file, s: file["sources"].remove(s[("Fell", "meta")]), "Fell", "is missing")
        self.refuse(lambda file, s: file["sources"].append(s[("Fell", "meta")]), "stands twice")
        self.refuse(lambda file, s: file["sources"].append({**s[("Fell", "meta")], "advertiser": "Rill"}), "is no source of this run")
        self.source("`role` was changed", role="own")

    def test_unknown_fields_at_every_level(self):
        self.refuse(lambda file, s: file.update(extra=1), '"extra" is no field of the file')
        self.source('"extra" is no field of a source', extra=1)
        self.row('"extra" is no field of a row', extra=1)
        self.row('"extra" is no field of `published`', published=[{"what": "reach", "as_shown": "Body of A1", "extra": 1}])
        self.refuse(lambda file, s: file["angle_labels"][0].update(extra=1), '"extra" is no field of a label')
        self.move('"extra" is no field of a move', extra=1)

    def test_a_source_without_rows_and_rows_without_a_view(self):
        self.source("it has a view and no row", ads=[])
        self.refuse(lambda file, s: s[("Fell", "meta")].update(ads=[ad("F1", headline="", body="")]), "Fell", "no view")

    def test_values_outside_their_lists(self):
        self.row("`status`", status="paused")
        self.row("`format`", format="gif")
        self.row("`offer_kind`", offer_kind="sale", offer_as_shown="Body of A1")
        self.row("`what`", published=[{"what": "clicks", "as_shown": "Body of A1"}])
        self.row("`view`", "v1", view="v9")

    def test_doubles(self):
        self.refuse(lambda file, s: s[("Tarn", "meta")]["ads"][1].update(ad="a1"), "stands twice for Tarn")
        for row in self.rows:
            row["library_id"] = "777"
        self.scene({"Tarn": self.rows}, "--force")
        self.assertIn('same `library_id` "777"', self.problems())

    def test_every_copied_field(self):
        for name in at.HELD_FIELDS:
            if name not in ("started_as_shown", "ended_as_shown", "versions_as_shown", "offer_as_shown"):
                with self.subTest(name):
                    self.row(f'`{name}` "Not there" was not found in view v1', **{name: "Not there"})
        self.row("`started_as_shown`", started_as_shown=f"Begun {ago(10)}")
        self.row("`ended_as_shown`", ended_as_shown="Ended last week")
        self.row("`versions_as_shown`", versions_as_shown="3 versions")
        self.row("`offer_as_shown`", offer_kind="discount", offer_as_shown="10% off")
        self.row("`landing_as_shown`", landing_as_shown="fell.example")
        self.row("`landing_url`", landing_url="https://tarn.example/other")
        self.row("`published`", published=[{"what": "reach", "as_shown": "Reach 5"}])

    def test_dates(self):
        self.row("`started`", "reads as", started=ago(11))
        self.row("`started_as_shown` is empty", started_as_shown="")
        self.row("Write the date as", started="12 Nov 2026")
        self.row("Write the date as", ended="2026-02-31")
        self.row("holds no whole date", started_as_shown="Body of A1")
        self.rows = [ad("A1", ago(10), landing_url="https://tarn.example/beds"), ad("A2", ago(40), ended=ago(20))]
        self.refuse(lambda file, s: s[("Tarn", "meta")]["ads"][1].update(ended=ago(40), ended_as_shown=f"Last seen {ago(20)}"), "`ended`", "reads as")
        self.refuse(lambda file, s: s[("Tarn", "meta")]["ads"][1].update(ended=ago(40), ended_as_shown=f"Began {ago(40)}", started=ago(20), started_as_shown=f"Last seen {ago(20)}"),
                    "before `started`")

    def test_a_start_after_the_look(self):
        self.scene({"Tarn": self.rows}, look_args=("--seen-on", ago(15)))
        self.assertIn("after the day of the look", self.problems())

    def test_versions(self):
        self.row("`versions` is 4", versions=4, versions_as_shown="Body of A1")
        self.row("`versions` is 4", versions=4)

    def test_offers(self):
        self.row("Copy the words of the offer", offer_kind="discount")
        self.row("Name the kind of the offer", offer_as_shown="Body of A1")

    def test_angles(self):
        self.row('"speed", which is not in `angle_labels`', angle="speed")
        self.row("no `angle`", angle="")
        self.row("An ad without readable words has no angle", headline="", body="", note="A bed")
        self.row("no `note`", headline="", body="", angle="")
        self.refuse(lambda file, s: file["angle_labels"][0].update(means=""), "`means` is empty")
        self.refuse(lambda file, s: file["angle_labels"].append({"label": "Comfort", "means": "x"}), "stands twice in `angle_labels`")

    def test_addresses_and_notes(self):
        self.row("no http or https address", landing_url="tarn.example/beds")
        self.row("`note` holds the figure 45", note="Seen 45 times")

    def test_words_of_the_source(self):
        self.source("`listed_as`", listed_as="Tarn Beds Ltd")
        self.source("`stated_count_as_shown`", stated_count_as_shown="45 ads")
        self.source("`stated_count` is 45", stated_count=45, stated_count_as_shown="End of the list")
        self.source("`nothing_found` is filled, and there are rows", nothing_found="End of the list")
        self.source("`nothing_found`", "was not found", nothing_found="No ads", ads=[])

    def test_moves(self):
        for name in ("move", "why", "first_step"):
            self.move(f"`{name}` is empty", **{name: ""})
        self.move("`kind`", kind="say")
        self.move("no `rests_on`", rests_on=[])
        self.move("does not exist", rests_on=["Tarn / A9"])
        self.move("does not exist", rests_on=["D1"])
        self.move("does not exist", rests_on=["Rill"])
        self.move("`watch` is empty", watch="")
        self.move("nothing of your own", kind="fix")
        self.move("the figure 45", why="It ran 45 days")
        self.move("the figure 45", move="Offer 45% off")
        self.refuse(lambda file, s: file.update(moves=[{"move": "Ask", "kind": "ask", "why": "So", "rests_on": ["Tarn"], "first_step": "Mail"}] * 11), "10 is the most")

    def test_moves_that_are_right(self):
        self.scene({"Tarn": self.rows, "Lumo": [ad("L1", ago(5))]})
        self.edit(lambda file, s: file.update(moves=[
            {"move": "Test it", "kind": "test", "why": f"A1 ran 10 days, since {ago(10)}", "rests_on": ["Tarn / A1"], "first_step": "Set 45 aside", "watch": "Cost of 99 sales"},
            {"move": "Fix it", "kind": "fix", "why": "It has 1 ad", "rests_on": ["Lumo"], "first_step": "Now"},
            {"move": "Ask it", "kind": "ask", "why": "2 of 2 ads", "rests_on": ["P2"], "first_step": "Now"}]))
        self.assertEqual(len(self.result()["moves"]), 3)
        self.assertEqual(self.csv(at.MOVES_CSV)[0]["rests_on"], "Tarn / A1")

    def test_everything_is_listed_at_once_and_nothing_is_written(self):
        self.scene({"Tarn": self.rows})
        self.edit(lambda file, s: (s[("Tarn", "meta")]["ads"][0].update(status="x", headline="Nope", format="y"), file.update(moves=[{"move": ""}])))
        err = self.problems()
        for words in ("`status`", "`headline`", "`format`", "move 1: `move` is empty", "are checked once the rows are right"):
            self.assertIn(words, err)
        self.assertFalse(os.path.exists(os.path.join(self.out, at.RESULT_FILE)))

    def test_odd_types_give_a_reason(self):
        self.scene({"Tarn": self.rows})
        self.edit(lambda file, s: (s[("Tarn", "meta")]["ads"][0].update(headline=5, started=7, versions="x", published="y", ad=["A"], landing_url=3, carried=2),
                                   s[("Tarn", "meta")].update(stated_count="4"), s[("Fell", "meta")].update(ads="none"),
                                   file.update(moves=[{"rests_on": [1]}], market=3, angle_labels=[{"label": 4}])))
        self.assertIn("must be", self.problems())


# ---------------------------------------------------------------------------
# The arithmetic
# ---------------------------------------------------------------------------

class Arithmetic(Folder):
    def ads_of(self, rows: list[dict], *look_args) -> dict:
        self.scene({"Tarn": rows}, "--force", look_args=look_args)
        self.outcome = self.result()
        return {r["ad"]: r for r in self.outcome["ads"]}

    def one(self, rows: list[dict]) -> dict:
        self.ads_of(rows)
        return next(f for f in self.outcome["advertisers"] if f["advertiser"] == "Tarn")

    def test_days_running(self):
        ads = self.ads_of([ad("today", TODAY), ad("ended", ago(100), ended=ago(60)), ad("open", ago(100)), ad("unknown", ago(100), status="not shown"), ad("none"),
                           ad("later", ago(10), ended="2027-01-20"), ad("off", ago(100), ended=ago(95), status="inactive")])
        self.assertEqual({k: r["days_running"] for k, r in ads.items()}, {"today": 0, "ended": 40, "open": 100, "unknown": None, "none": None, "later": 10, "off": 5})

    def test_running(self):
        ads = self.ads_of([ad("a", ago(30)), ad("b", ago(31)), ad("c", ago(89)), ad("d", ago(90)), ad("e"), ad("f", ago(200), status="inactive"), ad("g", ago(200), status="not shown")])
        self.assertEqual({k: r["running"] for k, r in ads.items()},
                         {"a": "new", "b": "between", "c": "between", "d": "long", "e": "unknown", "f": "between", "g": "between"})

    def test_days_count_to_the_look_and_not_to_today(self):
        self.assertEqual(self.ads_of([ad("a", ago(50))], "--seen-on", ago(10))["a"]["days_running"], 40)

    def test_two_readings_take_either(self):
        for started in ("2026-03-04", "2026-04-03"):
            self.assertEqual(self.ads_of([ad("a", started, started_as_shown="Began 03/04/2026")])["a"]["started"], started)

    def test_a_range_gives_the_start_and_the_end(self):
        row = self.ads_of([ad("a", "2026-11-12", ended="2026-12-03", started_as_shown="12 Nov 2026 - 3 Dec 2026", ended_as_shown="12 Nov 2026 - 3 Dec 2026")])["a"]
        self.assertEqual(row["days_running"], 21)

    def test_counts_median_and_oldest(self):
        one = self.one([ad("a", ago(10)), ad("b", ago(15)), ad("c", ago(100), format="video"), ad("d", ago(41), cta="Shop now"), ad("e", headline="", body="", status="inactive"),
                        ad("f", ago(300), ended=ago(200), status="not shown", versions=2, versions_as_shown="2 versions")])
        self.assertEqual([one[k] for k in ("ads", "active", "inactive", "status_not_shown", "without_words", "new", "long", "with_versions")], [6, 4, 1, 1, 1, 2, 1, 1])
        self.assertEqual((one["median_days_active"], one["oldest_active"]), (28.0, {"ad": "c", "started": ago(100), "days": 100}))
        self.assertEqual((one["formats"], one["button_words"], one["angle_shares"]), ({"image": 5, "video": 1}, {"shop now": 1}, {"comfort": "5 of 5"}))

    def test_repeats_and_the_main_angle(self):
        one = self.one([ad("a", headline="Sleep better"), ad("b", headline="SLEEP better", angle="price"), ad("c", angle="price"), ad("d"), ad("e", angle="speed")])
        self.assertEqual(one["repeats"]["headline"], [{"words": "Sleep better", "count": 2, "ads": ["a", "b"]}])
        self.assertEqual(sorted(one["main_angle"]), ["comfort", "price"])
        self.assertEqual(self.one([ad("a"), ad("b", angle="price")])["main_angle"], [])

    def test_the_burst(self):
        dates = [100, 99, 98, 94, 93, 50, 49, 48, 44]
        one = self.one([ad(f"a{n}", ago(n)) for n in dates])
        self.assertEqual(one["burst"], {"from": ago(100), "to": ago(94), "count": 4, "ads": ["a100", "a99", "a98", "a94"]})
        self.assertIsNone(self.one([ad(f"a{n}", ago(n)) for n in (100, 99, 98, 93)])["burst"])

    def test_addresses_and_campaigns(self):
        one = self.one([ad("a", landing_url="https://tarn.example/?utm_campaign=Winter%20sale&utm_source=x"), ad("b", landing_url="https://tarn.example/?utm_campaign=Winter%20sale"),
                        ad("c", landing_url="https://tarn.example/beds?size=2&utm_medium=paid", landing_as_shown="tarn.example")])
        self.assertEqual(one["leads"]["urls"], [{"address": "https://tarn.example/", "home": True, "ads": ["a", "b"]},
                                               {"address": "https://tarn.example/beds?size=2", "home": False, "ads": ["c"]}])
        self.assertEqual(one["leads"]["campaigns"], {"utm_campaign": {"Winter sale": 2}, "utm_source": {"x": 1}, "utm_medium": {"paid": 1}})
        self.assertEqual((one["leads"]["shown"], one["leads"]["leads_to"]), ([{"target": "tarn.example", "ads": ["c"]}], "the home page"))

    def test_the_marker(self):
        texts = [at.ViewText(view_of(t)) for t in ("ID: 1\nID: 2\nAd", "id: 2\nID: 2\nID: 3\nAd\nAd")]
        self.assertEqual(at.marker_count("ID: #", texts), 4)
        self.assertEqual(at.marker_count("Ad", texts), 3)
        self.assertEqual(at.marker_count("No: #", texts), 0)

    def test_across_the_rivals(self):
        self.scene({"Tarn": [ad("a", cta="Shop now")], "Fell": [ad("b", angle="price")], "Lumo": [ad("c", angle="price")]})
        across = self.result()["across_rivals"]
        self.assertEqual(across["angles"], [{"value": "price", "rivals": ["Fell"], "you": True}, {"value": "comfort", "rivals": ["Tarn"], "you": False}])
        self.assertEqual(across["button_words"], [{"value": "shop now", "rivals": ["Tarn"], "you": False}])


# ---------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------

class Patterns(Folder):
    def codes(self, rows: list[dict]) -> dict:
        self.scene({"Tarn": rows}, "--force")
        return {f["code"]: f for f in self.result()["findings"]}

    def check(self, code: str, yes: list[dict], no: list[dict], *words: str) -> None:
        found = self.codes(yes)
        self.assertIn(code, found)
        for word in words:
            self.assertIn(word, found[code]["finding"])
        self.assertTrue(found[code]["basis"] and found[code]["rests_on"])
        self.assertNotIn(code, self.codes(no))

    def test_p1_long_runs(self):
        self.check("P1", [ad(f"a{n}", ago(n)) for n in range(90, 96)], [ad("a", ago(89)), ad("b", ago(200), status="inactive")], "6 active ads", 'a95 ("Headline a95"), 95 days', "kept them running")

    def test_p1_a_long_run_with_no_status(self):
        def shown(key, first, last, **more):
            return ad(key, ago(first), ended=ago(last), **{"status": "not shown", **more})
        self.scene({"Tarn": [shown("a", 301, 11), shown("b", 100, 11), ad("c", ago(95))]}, "--force")
        result = self.result()
        first, second = [f for f in result["findings"] if f["code"] == "P1"]
        self.assertIn("Tarn: 1 active ad has run 90 days or more. The longest: c", first["finding"])
        self.assertEqual(second["finding"], f'Tarn: 1 ad with no status shown was shown over 90 days or more: a ("Headline a"), 290 days, from {ago(301)} to {ago(11)}. '
                         "No status was shown for it, so this does not say that it still runs.")
        self.assertEqual(([r["running"] for r in result["ads"]], second["rests_on"], second["figures"]), (["between", "between", "long"], ["Tarn / a"], {"ads": 1, "days": [290]}))
        both = self.codes([shown("a", 301, 11), shown("b", 101, 11)])["P1"]["finding"]
        self.assertIn("2 ads with no status shown were shown", both)
        self.assertIn("No status was shown for them, so this does not say that they still run.", both)
        self.assertIn(f"100 days, from {ago(100)} to {TODAY}", self.codes([shown("a", 100, -5)])["P1"]["finding"])
        for rows in ([shown("a", 100, 11)], [shown("a", 301, 11, status="inactive")], [ad("a", ago(300), status="not shown")]):
            self.assertNotIn("P1", self.codes(rows))

    def test_the_label_other_makes_no_finding(self):
        found = self.codes([ad("a", angle="other"), ad("b", angle="other")])
        self.assertNotIn("P2", found)

    def test_p2_one_angle(self):
        self.check("P2", [ad("a"), ad("b"), ad("c", angle="price"), ad("d", angle="speed")], [ad("a"), ad("b"), ad("c", angle="price"), ad("d", angle="speed"), ad("e", angle="ease")],
                   "comfort stands in 2 of 4")
        self.assertNotIn("P2", self.codes([ad("a")]))

    def test_p3_the_same_offer(self):
        offer = {"offer_kind": "discount", "offer_as_shown": "20% off"}
        self.check("P3", [ad("a", **offer), ad("b", **offer)], [ad("a", **offer), ad("b", offer_kind="discount", offer_as_shown="30% off")], '"20% off" in 2 ads')

    def test_p4_many_offers(self):
        offers = [ad("a", offer_kind="discount", offer_as_shown="20% off"), ad("b", offer_kind="gift", offer_as_shown="A free pillow")]
        self.check("P4", offers + [ad("c"), ad("d")], offers + [ad("c"), ad("d"), ad("e")], "2 of 4 ads carry an offer")

    def test_p5_the_same_words(self):
        self.check("P5", [ad("a", body="One body"), ad("b", body="One body")], [ad("a"), ad("b")], '"One body" in 2 ads (body)')

    def test_p6_a_burst(self):
        self.check("P6", [ad(f"a{n}", ago(n)) for n in (50, 49, 48, 44)], [ad(f"a{n}", ago(n)) for n in (50, 49, 48, 43)], "4 ads within 7 days")

    def test_p7_one_target(self):
        def to(key, path):
            return ad(key, landing_url=f"https://tarn.example{path}")
        self.check("P7", [to("a", "/beds?utm_source=x"), to("b", "/beds"), ad("c")], [to("a", "/beds"), to("b", "/sofas")], "all 2 ads", "https://tarn.example/beds")
        self.assertIn("a home page", self.codes([to("a", "/"), to("b", "/?lang=en")])["P7"]["finding"])
        shown = [ad("s", landing_as_shown="tarn.example"), ad("t", landing_as_shown="TARN.example")]
        self.assertNotIn("P7", self.codes(shown))
        self.assertIn("tarn.example (2 ads)", self.text(at.RESULT_MD))
        self.assertNotIn("P7", self.codes([to("a", "/beds")] + shown))
        self.assertIn("all 2 ads with a full address", self.codes([to("a", "/beds"), to("b", "/beds")] + shown)["P7"]["finding"])

    def test_p8_one_format(self):
        self.check("P8", [ad("a", format="video"), ad("b", format="video"), ad("c"), ad("d", format="text")], [ad("a", format="not said"), ad("b", format="not said")],
                   "video is the format of 2 of 4")

    def test_p9_nothing_found(self):
        self.start(libraries=("meta", "google", "linkedin"))
        for library in ("meta", "google", "linkedin"):
            self.look("No ads here", library=library)
        self.edit(lambda file, s: [source.update(nothing_found="No ads here") for source in s.values() if source["advertiser"] == "Tarn"])
        found = [f["finding"] for f in self.result()["findings"]]
        self.assertEqual(len(found), 3)
        for words, text in zip(("ads that stopped only", "has not completed verification", "No page of LinkedIn was read"), found):
            self.assertIn(words, text)
            self.assertIn("no proof", text)
        self.assertNotIn("P9", self.codes([ad("a")]))

    def test_p10_nothing_new(self):
        self.check("P10", [ad("a", ago(31)), ad("b", ago(80)), ad("c")], [ad("a", ago(30)), ad("b", ago(80))], "none of the 2 with a start date", "1 ad without a start date")
        self.assertNotIn("P10", self.codes([ad("a", ago(80), status="inactive")]))
        self.assertNotIn("P10", self.codes([ad("a")]))

    def test_p11_versions(self):
        self.check("P11", [ad("a", versions=3, versions_as_shown="3 versions")], [ad("a", versions=2, versions_as_shown="2 versions")], ": 3.")

    def test_p12_campaigns(self):
        self.check("P12", [ad("a", landing_url="https://tarn.example/?utm_campaign=winter")], [ad("a", landing_url="https://tarn.example/?utm_source=x")], "winter (1)")


class Differences(Folder):
    def codes(self, own: list[dict], rival: dict, both: bool = True, **more) -> dict:
        self.scene({"Tarn": [ad("t", **rival)], "Fell": [ad("f", **(rival if both else {}))], "Lumo": own}, "--force", **more)
        return {f["code"]: f for f in self.result()["findings"]}

    def check(self, code: str, own: dict, rival: dict, words: str) -> None:
        found = self.codes([ad("l", **own)], rival)
        self.assertIn(code, found)
        self.assertIn(words, found[code]["finding"])
        self.assertEqual(found[code]["advertiser"], "Lumo")
        self.assertNotIn(code, self.codes([ad("l", **rival)], rival))

    def test_d1_and_d2_angles(self):
        self.check("D1", {}, {"angle": "price"}, "2 of 2 rivals use the angle price")
        self.check("D2", {"angle": "speed"}, {"angle": "price"}, "Only your ads use the angle speed")

    def test_the_label_other_is_no_difference(self):
        self.assertNotIn("D1", self.codes([ad("l")], {"angle": "other"}))
        self.assertNotIn("D2", self.codes([ad("l", angle="other")], {}))

    def test_one_of_two_rivals_is_not_most(self):
        self.assertNotIn("D1", self.codes([ad("l")], {"angle": "price"}, both=False))

    def test_no_differences_without_own_ads_or_with_one_rival(self):
        self.scene({"Tarn": [ad("t", angle="price")], "Fell": [ad("f", angle="price")]})
        self.assertEqual([f for f in self.result()["findings"] if f["code"][0] == "D"], [])
        self.scene({"Tarn": [ad("t", angle="price")], "Lumo": [ad("l")]}, "--force")
        self.assertEqual([f for f in self.result()["findings"] if f["code"][0] == "D"], [])

    def test_d3_offers(self):
        offer = {"offer_kind": "discount", "offer_as_shown": "20% off"}
        self.check("D3", {}, offer, "your ads carry none")
        self.check("D3", offer, {}, "2 of 2 rivals run none")

    def test_d4_formats(self):
        self.check("D4", {}, {"format": "video"}, "2 of 2 rivals use the format video")
        self.assertNotIn("D4", self.codes([ad("l", format="not said")], {"format": "video"}))

    def test_d5_a_library(self):
        def run(own_text):
            self.start("--force", libraries=("meta", "google"))
            for who in ("Tarn", "Fell"):
                self.look(text_of([ad("g")]), who=who, library="google")
            self.look(text_of([ad("m")]), who="Lumo")
            if own_text:
                self.look(own_text, who="Lumo", library="google")

            def fill(file, s):
                file["angle_labels"] = [{"label": "comfort", "means": "x"}]
                for who in ("Tarn", "Fell"):
                    s[(who, "google")]["ads"] = [ad("g")]
                s[("Lumo", "meta")]["ads"] = [ad("m")]
                s[("Lumo", "google")]["nothing_found"] = own_text
            self.edit(fill)
            return self.found("D5")
        self.assertIn("2 of 2 rivals have ads in Google Ads Transparency Center", run("No ads found")[0]["finding"])
        self.assertEqual(run(""), [])

    def test_d6_inner_pages(self):
        home, inner = {"landing_url": "https://x.example/"}, {"landing_url": "https://x.example/beds"}
        self.check("D6", home, inner, "rivals lead most of their ads to inner pages")
        self.check("D6", inner, home, "you lead most of yours to inner pages")

    def test_d7_the_oldest_ad(self):
        self.check("D7", {"started": ago(5), "started_as_shown": f"Began {ago(5)}"}, {"started": ago(50), "started_as_shown": f"Began {ago(50)}"}, "younger")
        self.check("D7", {"started": ago(60), "started_as_shown": f"Began {ago(60)}"}, {"started": ago(50), "started_as_shown": f"Began {ago(50)}"}, "older")

    def test_d8_button_words(self):
        self.check("D8", {"cta": "Learn more"}, {"cta": "Shop now"}, 'the button words "shop now"')


# ---------------------------------------------------------------------------
# Landing pages
# ---------------------------------------------------------------------------

BEDS = "https://tarn.example/beds"
ROBOTS = "https://tarn.example/robots.txt"


class Landing(Folder):
    def land(self, *urls, more=(), **row) -> list[dict]:
        self.scene({"Tarn": [ad(f"a{n}", landing_url=url, **row) for n, url in enumerate(urls)]}, "--force")
        self.sent.clear()
        self.slept.clear()
        self.ok("landing", "--out", self.out, "--today", TODAY, *more)
        return self.json(at.LANDINGS_FILE)["pages"]

    def state(self, *urls) -> tuple:
        entry = self.land(*(urls or (BEDS,)))[0]
        return entry["state"], entry["reason"]

    def test_a_page_on_the_site(self):
        self.web = {BEDS: page("<h1>Soft beds</h1><form><input name=a><input type=hidden><select></select><button>Go</button></form>")}
        entry = self.land(BEDS + "?utm_source=x&gclid=1#top", BEDS)[0]
        self.assertEqual(self.sent, [ROBOTS, BEDS])
        self.assertEqual(self.slept, [at.DELAY])
        self.assertEqual([entry[k] for k in ("state", "ads", "title", "h1", "forms", "fields", "home", "file")], ["read", ["a0", "a1"], "Beds", "Soft beds", 1, 2, False, "landings/page-01.txt"])
        self.assertIn("Soft beds", self.text("landings/page-01.txt"))
        self.assertNotIn("77", self.text("landings/page-01.txt"))
        self.assertIn("## Landing pages", self.text(at.FOUND_MD))

    def test_another_host_is_never_asked_for(self):
        pages = self.land("https://click.example/x", "https://nottarn.example/", "https://shop.tarn.example/", "https://www.tarn.example/")
        self.assertEqual([p["reason"] for p in pages[:2]], ["another host", "another host"])
        self.assertEqual({at.host_of(u) for u in self.sent}, {"shop.tarn.example", "tarn.example"})

    def test_no_site(self):
        self.scene({"Tarn": [ad("a", landing_url=BEDS)]}, rivals=("Tarn", "Fell"))
        self.ok("landing", "--out", self.out)
        self.assertEqual((self.json(at.LANDINGS_FILE)["pages"][0]["reason"], self.sent), ("no site given", []))

    def test_robots(self):
        self.web = {ROBOTS: "User-agent: *\nDisallow: /beds", BEDS: page()}
        self.assertEqual(self.state()[0], "closed by robots.txt")
        self.assertEqual(self.sent, [ROBOTS])
        self.web[ROBOTS] = "User-agent: competitor-ad-teardown\nDisallow: /\nUser-agent: *\nAllow: /"
        self.assertEqual(self.state()[0], "closed by robots.txt")
        self.web[ROBOTS] = "User-agent: competitor-ad-teardown\nAllow: /\nUser-agent: *\nDisallow: /"
        self.assertEqual(self.state()[0], "read")
        self.web[ROBOTS] = answer(status=404)
        self.assertEqual(self.state()[0], "read")
        for broken in (answer(status=503), answer(status=429), Response(url="", error="timeout"), redirect("https://other.example/robots.txt")):
            self.web[ROBOTS] = broken
            self.assertEqual(self.state()[0], "not read")
            self.assertEqual(self.sent, [ROBOTS])
        self.web.update({ROBOTS: redirect("https://www.tarn.example/robots.txt"), "https://www.tarn.example/robots.txt": "User-agent: *\nDisallow: /beds"})
        self.assertEqual(self.state()[0], "closed by robots.txt")

    def test_the_crawl_delay(self):
        self.web = {ROBOTS: "User-agent: *\nCrawl-delay: 9", BEDS: page()}
        self.assertEqual((self.state()[0], self.slept), ("read", [9.0]))
        self.web[ROBOTS] = "User-agent: *\nCrawl-delay: 31"
        state, reason = self.state()
        self.assertEqual((state, self.sent), ("not read", [ROBOTS]))
        self.assertIn("31 seconds", reason)

    def test_redirects(self):
        self.web = {BEDS: redirect("/soft"), "https://tarn.example/soft": page()}
        self.assertEqual(self.land(BEDS)[0]["final"], "https://tarn.example/soft")
        self.web = {BEDS: redirect("https://click.example/x")}
        self.assertEqual(self.state()[0], "leads to another host")
        self.assertNotIn("https://click.example/x", self.sent)
        self.web = {ROBOTS: "User-agent: *\nDisallow: /soft", BEDS: redirect("/soft")}
        self.assertEqual(self.state()[0], "closed by robots.txt")
        self.assertNotIn("https://tarn.example/soft", self.sent)
        self.web = {BEDS: redirect("/1"), **{f"https://tarn.example/{n}": redirect(f"/{n + 1}") for n in range(1, 5)}, "https://tarn.example/5": page()}
        self.assertEqual(self.state()[0], "read")
        self.web["https://tarn.example/5"] = redirect("/6")
        self.assertEqual(self.state()[0], "error")
        self.assertNotIn("https://tarn.example/6", self.sent)

    def test_answers(self):
        for given, state in ((answer(status=401), "refused"), (answer(status=403), "refused"), (answer(status=429), "refused"), (answer(status=404), "error"),
                             (answer(status=410), "error"), (answer(status=500), "error"), (Response(url="", error="timeout"), "error"),
                             (answer("x", kind="application/pdf"), "not a web page"), (answer(status=204), "not a web page")):
            self.web = {BEDS: given}
            self.assertEqual(self.state()[0], state)

    def test_the_limits(self):
        pages = self.land(*(f"https://tarn.example/{n}" for n in range(10)))
        self.assertEqual([p["reason"] for p in pages[8:]], ["over the limit"] * 2)
        self.assertEqual(len(self.sent), 1 + at.MAX_LANDINGS_EACH)
        rivals = ("Tarn=tarn.example", "Fell=fell.example")
        self.scene({who: [ad(f"a{n}", landing_url=f"https://{who.lower()}.example/{n}") for n in range(8)] for who in ("Tarn", "Fell", "Lumo")}, "--force", rivals=rivals)
        self.sent.clear()
        self.ok("landing", "--out", self.out)
        self.assertEqual(len(self.sent), 3 + at.MAX_LANDINGS)

    def test_the_match_with_the_ad(self):
        self.web = {BEDS: page("<h1>Better sleep tonight</h1><p>Save 20% on 1,299 beds</p>")}
        match = self.land(BEDS, headline="Better sleep for the family tonight", offer_kind="discount", offer_as_shown="20% off 1299 beds and 99 pillows")[0]["matches"][0]
        self.assertEqual((match["figures"], match["held"], match["missing"], match["whole_offer"], match["headline"]), (["20", "1299", "99"], ["20", "1299"], ["99"], False, "3 of 4"))
        self.web = {BEDS: page("<p>Now 20% off 5120 beds</p>")}
        self.assertTrue(self.land(BEDS, offer_kind="discount", offer_as_shown="20% OFF")[0]["matches"][0]["whole_offer"])
        self.assertEqual(self.land(BEDS, offer_kind="discount", offer_as_shown="120 off")[0]["matches"][0]["missing"], ["120"])

    def test_l1_and_the_thin_page(self):
        offer = {"offer_kind": "discount", "offer_as_shown": "30% off"}
        self.web = {BEDS: page()}
        self.land(BEDS, **offer)
        self.assertIn('a0 says "30% off", and the page lacks 30', self.found("L1")[0]["finding"])
        self.assertEqual(self.csv(at.ADS_CSV)[0]["offer_on_the_page"], "not on it: 30")
        self.web = {BEDS: "<html><body>Loading</body></html>"}
        self.land(BEDS, **offer)
        self.assertEqual(self.found("L1"), [])
        self.assertIn("holds 1 word in its HTML", " ".join(self.result()["cautions"]))
        self.web = {BEDS: page("30% off")}
        self.land(BEDS, **offer)
        self.assertEqual(self.found("L1"), [])

    def test_l2_an_error(self):
        self.land(BEDS)
        self.assertIn("status 404", self.found("L2")[0]["finding"])
        self.web = {BEDS: Response(url="", error="timeout")}
        self.land(BEDS)
        self.assertEqual(self.found("L2"), [])

    def test_l3_leads_elsewhere(self):
        for target, found in (("/soft", 1), ("/beds/", 0), ("https://www.tarn.example/beds?utm_source=x", 0)):
            self.web = {BEDS: redirect(target), "https://tarn.example/soft": page(), "https://tarn.example/beds/": page(), "https://www.tarn.example/beds?utm_source=x": page()}
            self.land(BEDS)
            self.assertEqual(len(self.found("L3")), found, target)
        self.web = {BEDS: redirect("https://other.example/")}
        self.land(BEDS)
        self.assertIn("off the advertiser's site", self.found("L3")[0]["finding"])

    def test_a_second_run_asks_only_for_what_is_new(self):
        self.web = {BEDS: page(), "https://tarn.example/new": page()}
        self.land(BEDS)
        self.sent.clear()
        self.slept.clear()
        self.edit(lambda file, s: s[("Tarn", "meta")]["ads"].append(ad("b", landing_url="https://tarn.example/new")))
        self.ok("landing", "--out", self.out)
        self.assertEqual(self.sent, [ROBOTS, "https://tarn.example/new"])
        self.assertEqual(len(self.slept), 2)
        self.ok("landing", "--out", self.out)
        self.assertEqual(len(self.sent), 2)

    def test_pace_and_file(self):
        self.start()
        for bad in (("--delay", "0.5"), ("--delay", "nan"), ("--timeout", "0")):
            self.assertIn(bad[0], self.refused("landing", "--out", self.out, *bad))
        self.edit(lambda file, s: file["run"].update(fingerprint="x"))
        self.assertIn("another run", self.refused("landing", "--out", self.out))


# ---------------------------------------------------------------------------
# Cautions
# ---------------------------------------------------------------------------

class Cautions(Folder):
    def say(self, *words: str, rows: list[dict] | None = None, look_args=("--country", "Denmark"), looks=None, change=None, there: bool = True) -> None:
        self.scene({"Tarn": rows or [ad("a", ago(5))]}, "--force", look_args=look_args, looks=looks)
        if change:
            self.edit(change)
        self.result()
        part = self.text(at.RESULT_MD).split("## Check before you use it")[1].split("\n## ")[0]
        for word in words:
            (self.assertIn if there else self.assertNotIn)(word, part)

    def test_who_looked_and_who_did_not(self):
        self.say("Fell, Meta Ad Library: not looked at", "- 1 look on 2026-12-30, by a person. It is listed under Who looked and when.")
        self.say("seen by a person", there=False)
        self.assertIn("- Tarn, Meta Ad Library, view v1: seen by a person, copied from the page, on 2026-12-30, from Denmark, filters not given",
                      self.text(at.RESULT_MD).split("## Who looked and when")[1])
        self.assertEqual(self.result()["cautions"][0], "1 look on 2026-12-30, by a person. It is listed under Who looked and when.")

    def test_the_line_that_counts_the_looks(self):
        def view(day, seen_in="person", how="copied"):
            return {"seen_on": day, "seen_in": seen_in, "how": how}
        self.assertEqual(at.looks_line([view("2026-12-20"), view("2026-12-01", "browser"), view("2026-12-02", how="typed")]),
                         "3 looks from 2026-12-01 to 2026-12-20: 2 by a person, 1 by the agent's browser, 1 typed from a picture or a video. Each one is listed under Who looked and when.")
        self.assertEqual(at.looks_line([view(TODAY, "browser")] * 2), f"2 looks on {TODAY}: 2 by the agent's browser. Each one is listed under Who looked and when.")
        self.assertEqual(at.looks_line([view(TODAY, how="typed")]), f"1 look on {TODAY}, by a person, typed from a picture or a video. It is listed under Who looked and when.")
        self.start()
        self.assertFalse(any("Who looked" in c for c in self.result()["cautions"]))

    def test_one_and_many(self):
        self.say("proves only that it matches", look_args=("--how", "typed"))
        self.say("no start date for a. The days it has run", "nothing shows that this ad belongs", rows=[ad("a")], change=lambda file, s: s[("Tarn", "meta")].update(listed_as=""))
        self.say("no start date for a, b. The days they have run", "nothing shows that these ads belong", rows=[ad("a"), ad("b")],
                 change=lambda file, s: s[("Tarn", "meta")].update(listed_as=""))
        silent = [ad(k, headline="", body="") for k in "ab"]
        self.say("no readable words for a. It counts for dates and formats, and has no angle.", rows=silent[:1])
        self.say("no readable words for a, b. They count for dates and formats, and have no angle.", rows=silent)
        reach = [{"what": "reach", "as_shown": "Reach 1K-2K"}, {"what": "impressions", "as_shown": "Shown 5K"}]
        self.say("a figure that the library published is copied for a. It stays", rows=[ad("a", published=reach[:1])])
        self.say("figures that the library published are copied for a. They stay", rows=[ad("a", published=reach)])
        self.scene({"Tarn": [ad("a", ago(95), cta="Subscribe", landing_as_shown="tarn.example")]}, "--force")
        found = {f["code"]: f["finding"] for f in self.result()["findings"]}
        self.assertIn("kept it running", found["P1"])
        self.assertIn("the only ad with a start date did not start in the last 30 days before the look.", found["P10"])
        self.assertIn("- 1 time: subscribe", self.text(at.FOUND_MD))
        self.assertIn("- 1 time: tarn.example", self.text(at.FOUND_MD))
        self.assertNotRegex(self.text(at.FOUND_MD) + self.text(at.RESULT_MD), r"\b1 (?:times|rows|ads|dates|looks|days|words|lines)\b")

    def test_an_old_look(self):
        self.say("the look is 15 days old", look_args=("--seen-on", ago(15)), rows=[ad("a")])
        self.say("days old", look_args=("--seen-on", ago(14)), rows=[ad("a")], there=False)

    def test_typed_text(self):
        self.say("1 row (a) rests on text that somebody typed", look_args=("--how", "typed"))

    def test_fewer_rows_than_counted(self):
        rows = [ad("a", ago(5), library_id="ID 1")]
        text = text_of(rows) + "\nID 2\n45 ads"
        self.say('speaks of "45 ads"', 'the marker "ID #" stands 2 times', rows=rows, looks={"Tarn": text},
                 change=lambda file, s: s[("Tarn", "meta")].update(stated_count=45, stated_count_as_shown="45 ads", marker="ID #"))
        self.say("no line has the shape", change=lambda file, s: s[("Tarn", "meta")].update(marker="Nr #"))

    def test_dates(self):
        self.say("no start date for a", rows=[ad("a")])
        self.say("03/04/2026 has two readings, and the row takes it as 2026-04-03", rows=[ad("a", "2026-04-03", started_as_shown="Began 03/04/2026")])

    def test_words_far_apart(self):
        rows = [ad("a", ago(5))]
        self.say("its words stand", rows=rows, looks={"Tarn": text_of(rows).replace("Body of a", "x\n" * 45 + "Body of a")})
        self.say("its words stand", rows=rows, there=False)

    def test_ads_without_words_and_few_ads(self):
        self.say("no readable words for b", "only 2 ads", rows=[ad("a", ago(5)), ad("b", headline="", body="")])
        self.say("Shares of so few", rows=[ad(f"a{n}", ago(5)) for n in range(5)], there=False)

    def test_names_rivals_and_limits(self):
        self.say("`listed_as` is empty", change=lambda file, s: s[("Tarn", "meta")].update(listed_as=""))
        self.say("1 rival with ads", "its help page promises all active ads", "No moves are written yet")
        self.start("--force", libraries=("google",))
        self.look(text_of([ad("a")]), library="google")
        self.edit(lambda file, s: (file.update(angle_labels=[{"label": "comfort", "means": "x"}]), s[("Tarn", "google")].update(ads=[ad("a")])))
        self.assertIn("Pacific Time", " ".join(self.result()["cautions"]))

    def test_published_figures(self):
        rows = [ad("a", ago(5), published=[{"what": "reach", "as_shown": "Reach 1K-2K"}])]
        self.say("It stays as shown", rows=rows)
        self.assertIn("- a, Reach 1K-2K\n", self.text(at.RESULT_MD))
        self.assertEqual(self.csv(at.ADS_CSV)[0]["published"], "Reach 1K-2K")

    def test_the_label_of_a_published_figure_stands_once(self):
        for what, shown, words in (("times shown", "Times shown: 10K-15K", "Times shown: 10K-15K"), ("reach", "10K people", "reach: 10K people"), ("reach", "Reached 5", "reach: Reached 5")):
            self.assertEqual(at.published_words({"what": what, "as_shown": shown}), words)

    def test_a_source_left_out(self):
        self.say("left out. A namesake", change=lambda file, s: s[("Tarn", "meta")].update(skip="A namesake", ads=[]))

    def test_landing_pages(self):
        rows = [ad("a", landing_url="https://other.example/")]
        self.say("The landing step was not run, so 1 landing page was not read", rows=rows)
        self.ok("landing", "--out", self.out)
        self.assertIn("Tarn: https://other.example/ was not read: another host.", self.result()["cautions"])

    def test_each_landing_reason_is_said_once(self):
        beds, moved = "https://tarn.example/beds", "https://tarn.example/moved"
        for web, reason in (
                ({"https://tarn.example/robots.txt": "User-agent: *\nDisallow: /beds"}, "its robots.txt closes it to this tool"),
                ({"https://tarn.example/robots.txt": "User-agent: *\nDisallow: /moved", beds: redirect("/moved")}, f"it leads to {moved}, which its robots.txt closes to this tool"),
                ({}, "the server answered 404"), ({beds: answer(status=403)}, "the server answered 403"),
                ({beds: answer("x", kind="application/pdf")}, "the answer is application/pdf"),
                ({beds: redirect("https://other.example/x")}, "it leads to https://other.example/x, another host, which was not asked for")):
            with self.subTest(reason):
                self.web = web
                self.scene({"Tarn": [ad("a", landing_url=beds)]}, "--force")
                self.ok("landing", "--out", self.out)
                self.assertIn(f"Tarn: {beds} was not read: {reason}.", self.result()["cautions"])
                self.assertIn(f"- **Tarn**, {beds} (a): not read: {reason}\n", self.text(at.FOUND_MD))
        self.assertEqual(self.csv(at.LANDINGS_CSV)[0]["reason"], "it leads to https://other.example/x, which was not asked for")


# ---------------------------------------------------------------------------
# A later run
# ---------------------------------------------------------------------------

class LaterRun(Folder):
    def again(self, before: list[dict], text: str) -> str:
        """A run with rows, and a second run whose look holds `text`."""
        self.scene({"Tarn": before}, "--market", "Families")
        self.edit(lambda file, s: file.update(moves=[{"move": "Ask", "kind": "ask", "why": "So", "rests_on": ["Tarn"], "first_step": "Mail"}]))
        self.first, self.out = self.out, os.path.join(self.dir, "second")
        self.start("--previous", self.first)
        return self.look(text)

    def rows(self) -> list[dict]:
        return next(s["ads"] for s in self.json(at.ADS_FILE)["sources"] if s["advertiser"] == "Tarn")

    def test_rows_are_carried_by_id_and_by_words(self):
        before = [ad("a", library_id="111"), ad("b"), ad("c", library_id="222"), ad("d"), ad("e", headline="", body="")]
        out = self.again(before, "111\nHeadline b\nBody of b\n2222\nHeadline d")
        self.assertIn("Carried over from the last run: a and b", out)
        self.assertEqual([(r["ad"], r["view"], r["carried"]) for r in self.rows()], [("a", "v1", True), ("b", "v1", True)])
        file = self.json(at.ADS_FILE)
        self.assertEqual((file["market"], file["angle_labels"][0]["label"], file["moves"]), ("Families", "comfort", []))
        self.assertIn('`headline` "Headline a" was not found', self.problems())

    def test_rows_are_not_carried_twice_or_written_over(self):
        self.again([ad("a", library_id="111"), ad("b")], "111\nHeadline a")
        self.edit(lambda file, s: s[("Tarn", "meta")]["ads"].append(ad("B", headline="Another", note="mine")))
        self.look("111\nHeadline b\nBody of b", "--view", "second")
        self.assertEqual([(r["ad"], r["note"]) for r in self.rows()], [("a", ""), ("B", "mine")])

    def test_changes(self):
        offer = {"offer_kind": "discount", "offer_as_shown": "20% off"}
        before = [ad("a", library_id="111"), ad("b"), ad("c", library_id="333", **offer), ad("d", status="inactive")]
        now = [ad("x", library_id="111"), ad("n"), ad("c", library_id="333", offer_kind="discount", offer_as_shown="30% off", cta="Shop now"), ad("d", status="inactive")]
        now[0].update(headline="Headline a", body="Body of a")
        self.again(before, text_of(now))
        self.edit(lambda file, s: s[("Tarn", "meta")].update(ads=now))
        self.look(text_of([ad("f")]), who="Fell")
        self.edit(lambda file, s: s[("Fell", "meta")].update(ads=[ad("f")]))
        self.result()
        rows = [(r["advertiser"], r["ad"], r["change"], r["field"], r["before"], r["after"]) for r in self.csv(at.CHANGES_CSV)]
        self.assertEqual(rows, [("Tarn", "x", "still running", "", "", ""), ("Tarn", "n", "new", "", "", ""), ("Tarn", "c", "changed", "offer", "20% off", "30% off"),
                                ("Tarn", "c", "changed", "button words", "", "Shop now"), ("Tarn", "d", "unchanged", "", "", ""), ("Tarn", "b", "not in this look", "", "", ""),
                                ("Fell", "", "not compared", "", "", "no ads in the last run")])
        self.assertIn("does not prove that an ad stopped", self.text(at.RESULT_MD))

    def test_the_same_folder_and_a_folder_without_a_run(self):
        self.start()
        self.assertIn("same folder", self.refused("start", "--out", self.out, "--rival", "Tarn", "--previous", self.out, "--force"))
        self.assertTrue(os.path.exists(os.path.join(self.out, at.RUN_FILE)))
        self.assertIn("Cannot read", self.refused("start", "--out", self.out + "2", "--rival", "Tarn", "--previous", self.dir))


# ---------------------------------------------------------------------------
# The files and the command line
# ---------------------------------------------------------------------------

class Files(Folder):
    def test_csv_files(self):
        self.scene({"Tarn": [ad("a", headline="=1+1", body="@home"), ad("b", offer_kind="discount", offer_as_shown="-20%")]})
        self.result()
        for name in (at.ADS_CSV, at.ADVERTISERS_CSV, at.ANGLES_CSV, at.OFFERS_CSV, at.LANDINGS_CSV, at.FINDINGS_CSV, at.MOVES_CSV):
            with open(os.path.join(self.out, name), "rb") as f:
                self.assertTrue(f.read().startswith(b"\xef\xbb\xbf"), name)
        self.assertFalse(os.path.exists(os.path.join(self.out, at.CHANGES_CSV)))
        first = self.csv(at.ADS_CSV)[0]
        self.assertEqual((first["headline"], first["body"], first["seen_in"], first["how"], list(first)), ("'=1+1", "'@home", "person", "copied", at.AD_COLUMNS))
        self.assertEqual(self.csv(at.OFFERS_CSV)[0]["words"], "'-20%")
        self.assertEqual([(r["advertiser"], r["library"], r["looked_at"], r["ads"]) for r in self.csv(at.ADVERTISERS_CSV)][2:4],
                         [("Tarn", "Meta Ad Library", "yes", "2"), ("Tarn", at.ALL_LIBRARIES, "", "2")])
        self.assertEqual(self.csv(at.ANGLES_CSV)[0]["ads"], "Tarn: 2 of 2")

    def test_finalize_can_run_again_and_sends_nothing(self):
        self.scene({"Tarn": [ad("a", landing_url=BEDS)]})
        self.assertEqual(self.result(), self.result())
        self.assertEqual(self.sent, [])

    def test_the_first_line_counts_who_was_looked_at_where(self):
        self.start(libraries=("meta", "google", "linkedin"))
        for who, library in (("Tarn", "meta"), ("Tarn", "meta"), ("Fell", "meta"), ("Tarn", "google")):
            self.look("No ads", who=who, library=library)
        self.edit(lambda file, s: [source.update(nothing_found="No ads") for key, source in s.items() if key in (("Tarn", "meta"), ("Fell", "meta"), ("Tarn", "google"))])
        self.result()
        self.assertIn("0 ads of 0 advertisers, looked at in Meta Ad Library (2 advertisers), Google Ads Transparency Center (1 advertiser) and LinkedIn's ad library (no advertiser) "
                      "on 2026-12-30.", self.text(at.RESULT_MD))

    def test_a_run_with_no_look(self):
        self.start()
        self.assertEqual(self.result()["counts"]["ads"], 0)

    def test_the_report_has_every_part_and_no_forbidden_dash(self):
        self.scene({"Tarn": [ad("a", landing_url=BEDS)], "Lumo": [ad("l")]})
        self.result()
        text = self.text(at.RESULT_MD) + self.text(at.FOUND_MD)
        for part in ("Check before you use it", "What this can and cannot show", "Each advertiser's ads", "What repeats", "Angles side by side", "Offers", "Where the ads lead", "Findings",
                     "Moves", "Who looked and when"):
            self.assertIn(f"## {part}\n", text)
        self.assertNotRegex(text, "[\u2013\u2014]")


class CommandLine(Folder):
    def test_start_refuses(self):
        def start(*args):
            return self.refused("start", "--out", self.out, *args)
        self.assertIn("No rival", start())
        self.assertIn("5 is the most", start(*[a for n in range(6) for a in ("--rival", f"R{n}")]))
        for bad in ("", "-Tarn", "Tarn/Fell", "x" * 41, "Tarn=", "Tarn=tarn", "Tarn=ftp://tarn.example", "Tarn=ta rn.example"):
            self.assertIn("--rival", start("--rival", bad))
        self.assertIn("--own", start("--rival", "Tarn", "--own", ""))
        self.assertIn("Case does not count", start("--rival", "Tarn", "--rival", "TARN"))
        self.assertIn("No library is called", start("--rival", "Tarn", "--library", "myspace"))
        self.assertIn("needs --library-name", start("--rival", "Tarn", "--library", "other"))
        self.assertIn("goes with --library other", start("--rival", "Tarn", "--library-name", "X"))
        self.assertIn("is not a date", start("--rival", "Tarn", "--today", "20261230"))
        self.assertFalse(os.path.exists(self.out))

    def test_a_site_may_be_an_address(self):
        self.start(rivals=("Tarn=https://www.Tarn.example/beds?x=1", "Fell & Co. = shop.fell.example"))
        self.assertEqual([(a["name"], a["site"], a["slug"]) for a in self.json(at.RUN_FILE)["advertisers"]][1:],
                         [("Tarn", "tarn.example", "tarn"), ("Fell & Co.", "shop.fell.example", "fell-co")])

    def test_a_folder_that_is_not_empty(self):
        self.scene({"Tarn": [ad("a")]})
        self.result()
        self.assertIn("--force", self.refused("start", "--out", self.out, "--rival", "Tarn"))
        old = self.json(at.ADS_FILE)
        self.assertIn("03_ads.old-1.json", self.start("--force"))
        self.assertEqual(self.json("03_ads.old-1.json"), old)
        self.assertEqual(self.json(at.ADS_FILE)["angle_labels"], [])
        self.assertEqual(sorted(n for n in os.listdir(self.out) if n not in (at.LOOKS_DIR, at.LANDINGS_DIR)), [at.RUN_FILE, at.FOUND_MD, at.ADS_FILE, "03_ads.old-1.json"])
        self.assertIn("03_ads.old-2.json", self.start("--force"))

    def test_force_leaves_files_that_are_not_its_own(self):
        os.makedirs(self.out)
        with open(os.path.join(self.out, "ads.csv"), "w", encoding="utf-8") as f:
            f.write("mine")
        self.start("--force")
        self.assertEqual(self.text("ads.csv"), "mine")

    def test_look_refuses(self):
        self.start()
        self.assertIn("No advertiser", self.look("x", who="Rill", ok=False))
        self.assertIn("not in this run", self.look("x", library="google", ok=False))
        self.assertIn("web address", self.look("x", "--url", "nowhere", ok=False))
        self.assertIn("--how", self.refused("look", "--out", self.out, "--advertiser", "Tarn", "--library", "meta", "--file", "x", "--seen-in", "person"))
        self.assertIn("--seen-in", self.look("x", seen_in="telephone", ok=False))

    def test_folders_and_files_that_do_not_fit(self):
        for command in (("finalize",), ("landing",), ("look", "--advertiser", "Tarn", "--library", "meta", "--file", "x", "--seen-in", "person", "--how", "copied")):
            self.assertIn("Run the start step first", self.refused(command[0], "--out", self.dir, *command[1:]))
        self.start()
        self.file("out/" + at.ADS_FILE, "{no json")
        self.assertIn("not valid JSON", self.refused("finalize", "--out", self.out))
        self.file("out/" + at.ADS_FILE, "[]")
        self.assertIn("is not the file that start wrote", self.refused("finalize", "--out", self.out))
        self.file("out/" + at.RUN_FILE, "{}")
        self.assertIn("was not written by the start step", self.refused("finalize", "--out", self.out))
        self.assertIn("required", self.refused())


if __name__ == "__main__":
    unittest.main()
