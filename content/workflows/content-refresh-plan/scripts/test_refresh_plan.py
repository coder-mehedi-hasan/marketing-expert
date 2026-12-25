#!/usr/bin/env python3
"""Offline tests for refresh_plan.py.

No network, no key and no waiting. The pages come from a stand-in for the network that
returns canned answers, and the exports are small files written for each test.

Run:
    python3 -m unittest test_refresh_plan -v
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refresh_plan as rp  # noqa: E402
import sitecrawl  # noqa: E402

TODAY = date(2026, 12, 1)           # a Tuesday
HOST = "https://tidewell.example"
HEADER = "Top pages,Clicks,Impressions,CTR,Position"
COMPARE = ("Top pages,Last 3 months Clicks,{0} Clicks,Last 3 months Impressions,{0} Impressions,"
           "Last 3 months Position,{0} Position")


def now():
    return datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


def nums(clicks, impressions, position):
    return {"clicks": clicks, "impressions": impressions, "position": position,
            "ctr": clicks / impressions if clicks is not None and impressions else None}


NONE = nums(None, None, None)


def html(title="Prime a pump", body="<p>Fill the pump body with clean water before you start it up.</p>", published=None,
         modified=None, head="", h1=None):
    data = {"@type": "BlogPosting", "datePublished": published, "dateModified": modified}
    data = {k: v for k, v in data.items() if v}
    return (f"<html lang='en'><head><title>{title}</title>{head}<script type='application/ld+json'>{json.dumps(data)}"
            f"</script></head><body><nav><a href='/menu/'>Menu</a></nav><article><h1>{h1 or title}</h1>{body}"
            "</article></body></html>")


def facts(body, today=TODAY, **more):
    page = sitecrawl.extract_page(html(body=body, **more), HOST + "/blog/a/", keep_text=True)
    record = {"page": page, "final_url": HOST + "/blog/a/"}
    found = rp.page_facts(record, today)
    found["broken_links"] = []
    return found


class Folder(unittest.TestCase):
    """A temporary run folder, a stand-in for the network, and a way to run the script that keeps its output."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.dir = holder.name
        self.out = os.path.join(self.dir, "run")
        self.pages, self.asked = {}, []

    def file(self, name, content):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def export(self, name, rows, header=HEADER):
        """One period: (path, clicks, impressions, position) rows."""
        return self.file(name, "\n".join([header] + [f"{p if '://' in p else HOST + p},{c},{i},1%,{pos}"
                                                     for p, c, i, pos in rows]) + "\n")

    def compare(self, name, rows, other="Previous 3 months"):
        """Two periods: path, (clicks, impressions, position) now, and the same before."""
        lines = [f"{p if '://' in p else HOST + p},{a[0]},{b[0]},{a[1]},{b[1]},{a[2]},{b[2]}" for p, a, b in rows]
        return self.file(name, "\n".join([COMPARE.format(other)] + lines) + "\n")

    def zip(self, name, queries, filters=""):
        path = os.path.join(self.dir, name)
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("Queries.csv", queries)
            archive.writestr("Filters.csv", "Filter,Value\nSearch type,Web\n" + filters)
        return path

    def fetch(self, url, method="GET", headers=None, timeout=20.0, max_bytes=0):
        self.asked.append((method, url))
        path = url[len(HOST):] if url.startswith(HOST) else url
        answer = self.pages.get((method, path), self.pages.get(path, (404, {}, "")))
        if isinstance(answer, str):
            answer = (200, {}, answer)
        status, extra, body = answer
        if status == 0:
            return sitecrawl.Response(url, error="timeout")
        return sitecrawl.Response(url, status, headers={"content-type": "text/html; charset=utf-8", **extra},
                                  body=b"" if method == "HEAD" else body.encode("utf-8"))

    def run_main(self, *argv, sleep=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rp.main(list(argv), fetch=self.fetch, sleep=sleep or self.fail, now=now)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *argv, **kw):
        code, out, err = self.run_main(*argv, **kw)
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

    def candidates(self, *argv):
        """Run step 1 and return its pages by path."""
        self.last = self.ok("candidates", "--out", self.out, "--force", *argv)
        return {p["url"].replace(HOST, ""): p for p in self.json("01_candidates.json")["pages"]}

    def read(self, *argv):
        self.last = self.ok("read", "--out", self.out, "--delay", "0", "--force", *argv)
        return {p["url"].replace(HOST, ""): p for p in self.json("02_pages.json")["pages"]}

    def read_named(self, *paths, extra=()):
        self.candidates("--urls", *[HOST + p for p in paths])
        return self.read(*extra)


# ---------------------------------------------------------------------------
# Step 1
# ---------------------------------------------------------------------------

class DiagnosisTest(unittest.TestCase):
    def check(self, expected, before, after):
        self.assertEqual(rp.diagnose(nums(*after), nums(*before))[0], expected)

    def test_a_decline_needs_a_quarter_and_ten_clicks(self):
        self.check("fewer_clicks_same_place", (40, 1000, 5), (30, 1000, 5))
        self.check(None, (41, 1000, 5), (31, 1000, 5))          # 24.4%
        self.check(None, (30, 1000, 5), (21, 1000, 5))          # 9 clicks
        self.check(None, (30, 1000, 5), (60, 1000, 5))

    def test_unknown_numbers_give_no_diagnosis(self):
        self.assertIsNone(rp.diagnose(NONE, nums(100, 1000, 5))[0])
        self.assertIsNone(rp.diagnose(nums(10, 1000, 5), NONE)[0])

    def test_gone(self):
        self.check("gone", (100, 1000, 5), (0, 0, None))
        self.check("lost_position", (100, 1000, 5), (0, 1, 50))

    def test_lost_position_from_two_places(self):
        self.check("lost_position", (100, 1000, 5), (50, 400, 7))
        self.check("fewer_searches", (100, 1000, 5), (50, 400, 6.99))

    def test_fewer_searches_from_a_quarter(self):
        self.check("fewer_searches", (100, 1000, 5), (50, 750, 5))
        self.check("fewer_clicks_same_place", (100, 1000, 5), (50, 751, 5))
        self.check("mixed", (100, 1000, 7), (50, 500, 5))       # shown less, but higher up

    def test_fewer_clicks_in_the_same_place(self):
        self.check("fewer_clicks_same_place", (100, 1000, 5), (75, 1000, 5))
        self.check("mixed", (100, 1000, 5), (75, 990, 5))       # CTR down by 24%
        self.check("mixed", (100, 1000, 5), (75, 1250, 5))      # shown a quarter more often

    def test_missing_columns_leave_the_cause_open(self):
        diagnosis, text = rp.diagnose(nums(50, None, None), nums(100, None, None))
        self.assertEqual(diagnosis, "mixed")
        self.assertIn("lacks", text)


class SeasonTest(unittest.TestCase):
    def check(self, expected, clicks_now, then, shown=1000):
        self.assertEqual(rp.season_check(nums(clicks_now, 1000, 5), nums(then, shown, 5)), expected)

    def test_each_verdict_at_its_boundary(self):
        self.check("down_on_last_year", 75, 100)
        self.check("level_with_last_year", 76, 100)
        self.check("level_with_last_year", 124, 100)
        self.check("up_on_last_year", 125, 100)
        self.check("level_with_last_year", 1, 10)               # 9 clicks are too few to call
        self.check("down_on_last_year", 0, 10)
        self.check("up_on_last_year", 10, 0)

    def test_no_last_year(self):
        self.check("no_last_year", 50, None)
        self.check("no_last_year", 50, 0, shown=0)
        self.assertEqual(rp.season_check(NONE, nums(5, 50, 5)), "no_last_year")


class JudgeTest(unittest.TestCase):
    def judged(self, after=NONE, before=NONE, last_year=NONE, medians=None, **more):
        page = {"url": HOST + "/a", "now": after, "before": before, "last_year": last_year, "named": False,
                "audit_action": None, "audit_note": "", **more}
        rp.judge(page, medians or {})
        return page

    def test_within_reach(self):
        for position, shown, expected in ((8, 100, True), (20, 100, True), (7.9, 100, False), (20.1, 100, False),
                                          (10, 99, False)):
            page = self.judged(nums(1, shown, position))
            self.assertEqual("within_reach" in page["types"], expected, (position, shown))
        self.assertEqual(self.judged(nums(1, 5000, 10))["order_score"], 50)

    def test_low_ctr(self):
        medians = {(4, 10): 0.04}
        page = self.judged(nums(19, 1000, 5), medians=medians)
        self.assertEqual((page["types"], page["clicks_short_of_usual"], page["order_score"]), (["low_ctr"], 21, 21))
        self.assertEqual(self.judged(nums(20, 1000, 5), medians=medians)["types"], [])      # exactly half
        self.assertEqual(self.judged(nums(1, 199, 5), medians=medians)["types"], [])
        self.assertEqual(self.judged(nums(1, 1000, 2), medians=medians)["types"], [])       # another band

    def test_the_sizes_are_added_up(self):
        page = self.judged(nums(10, 1000, 9), nums(100, 1000, 5), medians={(4, 10): 0.04})
        self.assertEqual((page["clicks_lost"], page["clicks_short_of_usual"], page["reach_impressions"]), (90, 30, 1000))
        self.assertEqual(page["order_score"], 130)

    def test_slow_decline(self):
        then = nums(40, 1200, 14)
        page = self.judged(nums(3, 210, 22), nums(9, 400, 19), then)
        self.assertEqual((page["types"], page["diagnosis"], page["clicks_lost"]), (["slow_decline"], "lost_position", 37))
        self.assertEqual(page["reasons"], [
            "Clicks fell from 40 to 3 (-92%) against the same months last year; between the last two periods the fall was too "
            "small to show (9 to 3)", "Against last year, its average position went from 14.0 to 22.0: other results moved ahead of it"])
        self.assertIn("hardly moved (3 to 3)", self.judged(nums(3, 210, 22), nums(3, 210, 22), then)["reasons"][0])
        self.assertIn("is not known", self.judged(nums(3, 210, 22), NONE, then)["reasons"][0])
        self.assertEqual(self.judged(nums(3, 210, 22), nums(13, 400, 22), then)["types"], ["declining"])
        self.assertEqual(self.judged(nums(20, 210, 22), nums(10, 400, 22), nums(200, 1200, 14))["types"], [])   # rising again
        self.assertEqual(self.judged(nums(20, 210, 22), nums(11, 400, 22), nums(200, 1200, 14))["types"], ["slow_decline"])
        for before in (nums(31, 1000, 5), nums(27, 1000, 5)):
            self.assertEqual(self.judged(nums(30, 1000, 5), before, nums(39, 1000, 5))["types"], [])            # 9 clicks
            self.assertEqual(self.judged(nums(30, 1000, 5), before, nums(40, 1000, 5))["types"], ["slow_decline"])

    def test_what_made_it_a_candidate_is_said_first(self):
        page = self.judged(nums(19, 1000, 9), nums(5, 900, 9), nums(5, 900, 9), {(4, 10): 0.04}, named=True)
        self.assertEqual([r.split()[0] for r in page["reasons"]], ["Within", "Seen", "Named", "Clicks", "Clicks"])
        self.assertIn("last year", page["reasons"][-1])
        self.assertTrue(self.judged(nums(50, 500, 5), nums(100, 1000, 5), nums(50, 500, 5))["reasons"][0].startswith("Clicks fell"))

    def test_searches_nobody_makes_are_not_counted_as_lost(self):
        now_, before = nums(50, 500, 5), nums(100, 1000, 5)
        self.assertEqual(self.judged(now_, before, nums(50, 500, 5))["clicks_lost"], 0)
        self.assertEqual(self.judged(now_, before, nums(20, 500, 5))["clicks_lost"], 0)
        self.assertEqual(self.judged(now_, before, nums(100, 900, 5))["clicks_lost"], 50)
        self.assertEqual(self.judged(now_, before)["clicks_lost"], 50)

    def test_ctr_median_needs_five_pages(self):
        pages = [{"now": nums(c, 100, 5)} for c in (1, 2, 3, 4, 5)]
        self.assertEqual(rp.ctr_medians(pages), {(4, 10): 0.03})
        self.assertEqual(rp.ctr_medians(pages[1:]), {})


class CandidatesTest(Folder):
    FILLER = [(f"/blog/f{i}/", 1, 20, 40) for i in range(8)]

    def test_picks_ranks_and_leaves_alone(self):
        rows = [("/blog/star/", (900, 9000, 2), (880, 9000, 2)), ("/blog/fell/", (50, 1000, 8), (150, 1500, 5)),
                ("/blog/near/", (5, 800, 12), (5, 800, 12)), ("/blog/rising/", (40, 900, 9), (10, 500, 12)),
                ("/blog/quiet/", (3, 50, 30), (3, 50, 30))]
        pages = self.candidates("--gsc-pages", self.compare("p.csv", rows))
        self.assertEqual([p for p, v in pages.items() if v["picked"]], ["/blog/fell/", "/blog/near/"])
        self.assertTrue(pages["/blog/star/"]["leave_alone"])
        self.assertTrue(pages["/blog/rising/"]["leave_alone"])
        self.assertFalse(pages["/blog/quiet/"]["leave_alone"])
        self.assertIn("moving up", pages["/blog/rising/"]["not_picked_because"])
        self.assertIn("Clicks fell from 150 to 50 (-67%)", self.last)
        self.assertIn("references/search-console-export.md", self.last)

    def test_a_falling_top_page_is_a_candidate(self):
        pages = self.candidates("--gsc-pages", self.compare("p.csv", [("/a", (100, 900, 2), (300, 900, 2))]))
        self.assertTrue(pages["/a"]["picked"])

    def test_top_limits_the_pick_but_not_the_named_pages(self):
        rows = [("/star", 900, 9000, 2), ("/a", 9, 3000, 9), ("/b", 9, 2000, 9), ("/c", 9, 1000, 9)]
        pages = self.candidates("--gsc-pages", self.export("p.csv", rows), "--top", "1", "--urls", HOST + "/star", HOST + "/new")
        self.assertEqual({p for p, v in pages.items() if v["picked"]}, {"/a", "/star", "/new"})
        self.assertIn("below the first 1", pages["/b"]["not_picked_because"])
        self.assertIsNone(pages["/a"]["before"]["clicks"])

    def test_one_period_says_nothing_about_decline(self):
        pages = self.candidates("--gsc-pages", self.export("p.csv", [("/star", 900, 9000, 2), ("/a", 9, 3000, 9)]))
        self.assertIn("Only one period", self.last)
        self.assertIn("not known", pages["/star"]["not_picked_because"])
        self.assertEqual({p["diagnosis"] for p in pages.values()}, {None})

    def test_two_files_and_spellings_of_one_address(self):
        current = self.export("a.csv", [("/a/", 20, 900, 9), (HOST.replace("https://", "http://www.") + "/a", 5, 100, 19),
                                        ("/a/?utm_source=x", 1, 0, 0)])
        before = self.export("b.csv", [("/a", 100, 900, 5), ("/lost/", 50, 800, 5)])
        pages = self.candidates("--gsc-pages", current, "--gsc-pages-previous", before)
        self.assertEqual(set(pages), {"/a/", "/lost/"})
        self.assertEqual((pages["/a/"]["now"]["clicks"], pages["/a/"]["now"]["position"]), (26, 10.0))
        self.assertEqual(pages["/a/"]["before"]["clicks"], 100)
        self.assertEqual(pages["/lost/"]["diagnosis"], "gone")

    def test_a_page_missing_from_a_full_file_is_not_known(self):
        full = self.export("a.csv", [(f"/x{i}", 1, 10, 50) for i in range(1000)])
        before = self.export("b.csv", [("/lost", 500, 9000, 3)])
        pages = self.candidates("--gsc-pages", full, "--gsc-pages-previous", before)
        self.assertIsNone(pages["/lost"]["now"]["clicks"])
        self.assertIsNone(pages["/lost"]["diagnosis"])
        self.assertEqual(pages["/x1"]["before"]["clicks"], 0)       # the earlier file is short, so this zero is real
        self.assertIn("unknown numbers for the current period, not zero", self.last)
        self.assertIn("Filter the report", self.last)
        short = self.export("a.csv", [(f"/x{i}", 1, 10, 50) for i in range(999)])
        self.assertEqual(self.candidates("--gsc-pages", short, "--gsc-pages-previous", before)["/lost"]["diagnosis"], "gone")

    def test_unreadable_row_is_not_known(self):
        current = self.export("a.csv", [("/a", "x", 10, 5), ("/b", 1, 10, 5)])
        pages = self.candidates("--gsc-pages", current, "--gsc-pages-previous", self.export("b.csv", [("/a", 90, 900, 5)]))
        self.assertIsNone(pages["/a"]["now"]["clicks"])
        self.assertIn("could not be read", self.last)

    def test_last_year_from_one_period_or_two(self):
        rows = [("/a", (50, 500, 5), (100, 1000, 5))]
        main = self.compare("p.csv", rows)
        two = self.compare("y2.csv", [("/a", (50, 500, 5), (52, 510, 5))], "Same period last year")
        one = self.export("y1.csv", [("/a", 52, 510, 5)])
        for path in (one, two):
            page = self.candidates("--gsc-pages", main, "--gsc-pages-last-year", path)["/a"]
            self.assertEqual((page["season_check"], page["last_year"]["clicks"], page["clicks_lost"]),
                             ("level_with_last_year", 52, 0))
            self.assertNotIn("same dates", self.last)
        off = self.compare("y3.csv", [("/a", (49, 500, 5), (52, 510, 5))], "Same period last year")
        self.candidates("--gsc-pages", main, "--gsc-pages-last-year", off)
        self.assertIn("same dates", self.last)

    def test_slow_decline_needs_last_year(self):
        main = self.compare("p.csv", [("/star", (900, 9000, 2), (900, 9000, 2)), ("/fade", (3, 210, 22), (9, 400, 19)),
                                      ("/back", (20, 210, 22), (9, 400, 22))])
        self.assertFalse(self.candidates("--gsc-pages", main)["/fade"]["picked"])
        year = self.export("y.csv", [("/fade", 40, 1200, 14), ("/back", 90, 1200, 14)])
        pages = self.candidates("--gsc-pages", main, "--gsc-pages-last-year", year)
        self.assertEqual([p for p, v in pages.items() if v["picked"]], ["/fade"])
        self.assertIn("0 losing clicks, 1 more fading against last year", self.last)
        self.assertEqual(pages["/back"]["not_picked_because"], "Below last year, but rising again")
        single = self.export("n.csv", [("/star", 900, 9000, 2), ("/fade", 3, 210, 22)])
        self.assertTrue(self.candidates("--gsc-pages", single, "--gsc-pages-last-year", year)["/fade"]["picked"])
        self.assertIn("against last year only", self.last)

    def test_site_and_patterns(self):
        rows = [("/blog/a", 5, 500, 9), ("/shop/b", 5, 500, 9), ("/blog/c", 5, 500, 9), ("https://other.example/x", 9, 900, 9)]
        path = self.export("p.csv", rows)
        pages = self.candidates("--gsc-pages", path, "--include", "/blog/", "--exclude", "/c$")
        self.assertEqual(list(pages), ["/blog/a"])
        self.assertIn("about another host: 1 row", self.last)
        self.assertIn("--include or --exclude: 2 pages", self.last)
        self.assertEqual(list(self.candidates("--gsc-pages", path, "--site", "other.example")), ["https://other.example/x"])

    def test_paths_need_a_site(self):
        path = self.file("p.csv", HEADER + "\n/a,5,500,1%,9\n")
        self.refused("candidates", "--out", self.out, "--gsc-pages", path, words="--site")
        self.assertEqual(list(self.candidates("--gsc-pages", path, "--site", HOST)), ["/a"])

    def test_named_pages_without_numbers(self):
        self.assertTrue(self.candidates("--urls", HOST + "/a")["/a"]["picked"])
        self.assertIn("no Search Console numbers", self.last)

    def test_every_column_is_filled_from_a_real_field(self):
        self.candidates("--gsc-pages", self.compare("p.csv", [("/a", (50, 500, 9), (100, 1000, 5))]))
        page = rp.flat(self.json("01_candidates.json")["pages"][0])
        self.assertEqual([c for c in rp.CANDIDATE_COLUMNS if c not in page], [])
        row = self.rows("candidates.csv")[0]
        self.assertEqual(list(row), rp.CANDIDATE_COLUMNS)
        self.assertEqual((row["picked"], row["clicks_change_pct"], row["types"]), ("true", "-50.0", "declining; within_reach"))

    def test_input_problems(self):
        one = self.export("p.csv", [("/a", 5, 500, 9)])
        two = self.compare("c.csv", [("/a", (5, 50, 9), (6, 60, 9))])
        cases = [([], "Nothing to choose from"), (["--gsc-pages", "nope.csv"], "Cannot read"),
                 (["--gsc-pages-previous", one], "needs --gsc-pages"), (["--gsc-pages-last-year", one], "beside current"),
                 (["--gsc-pages", one, "--gsc-pages-previous", one], "same numbers"),
                 (["--gsc-pages", one, "--gsc-pages-last-year", one], "same numbers"),
                 (["--gsc-pages", two, "--gsc-pages-previous", one], "two periods"),
                 (["--gsc-pages", one, "--include", "("], "regular expression"),
                 (["--gsc-pages", one, "--today", "1 May"], "not a date"),
                 (["--gsc-pages", one, "--site", "wrong.example"], "no row is about"),
                 (["--gsc-pages", one, "--urls", "https://other.example/x"], "not on tidewell.example"),
                 (["--audit", self.dir], "finished content-blog-audit")]
        for extra, words in cases:
            self.refused("candidates", "--out", self.out, *extra, words=words)
        self.assertFalse(os.path.exists(self.out))
        self.candidates("--gsc-pages", one)
        self.refused("candidates", "--out", self.out, "--gsc-pages", one, words="--force")


# ---------------------------------------------------------------------------
# With a finished blog audit
# ---------------------------------------------------------------------------

class AuditTest(Folder):
    """A crawl by the real crawler over the stand-in network, with a small inventory beside it."""

    def setUp(self):
        super().setUp()
        self.audit = os.path.join(self.dir, "audit")
        words = "<p>Every seal wears. Learn how to replace a pump seal before the pump starts to leak on the floor.</p>"
        self.pages.update({
            "/blog/": html("Blog", "".join(f"<a href='/blog/{p}/'>{p}</a>" for p in ("seal", "old-seal", "care", "noise", "expo"))),
            "/blog/seal/": html("Replace a pump seal", words + "<a href='/blog/gone/'>x</a><a href='/blog/old-seal/'>y</a>"
                                                               "<a href='/shop/'>shop</a>"),
            "/blog/old-seal/": (301, {"location": "/blog/seal/"}, ""),
            "/blog/care/": html("Pump care", words), "/blog/noise/": html("Pump noise", words + "<a href='/blog/seal/'>seal</a>"),
            "/blog/expo/": html("Expo", words)})
        crawler = sitecrawl.Crawler(HOST + "/blog/", fetch=self.fetch, sleep=self.fail, delay=0, keep_text=True, probe=False,
                                    host_variants=False, assets=False, include=["/blog/"])
        os.mkdir(self.audit)
        self.crawl = crawler.run()
        posts = [self.post("seal", 50, 100, 2, 1), self.post("care", 5, 5), self.post("noise", 6, 5), self.post("expo", 0, 0)]
        self.inventory = {"tool": "content-blog-audit", "crawled_at": "2026-11-20T09:00:00+00:00", "posts": posts,
                          "other_pages": [{"url": HOST + "/blog/", "links_in": 4}]}
        self.write_audit()
        self.asked = []

    @staticmethod
    def post(name, clicks, before, links_in=1, body=0):
        return {"url": f"{HOST}/blog/{name}/", "title_clean": name, "clicks": clicks, "impressions": clicks * 20,
                "ctr": 0.05 if clicks else None, "position": None if not clicks else 9.0 if name == "seal" else 30.0, "clicks_previous": before,
                "impressions_previous": before * 20, "position_previous": 5.0 if before else None, "links_in": links_in,
                "body_links_in": body, "indexable": True}

    def write_audit(self, decisions=None):
        for name, data in (("01_crawl.json", self.crawl), ("02_inventory.json", self.inventory)):
            self.file(os.path.join("audit", name), json.dumps(data))
        if decisions:
            self.file("audit/blog-audit.csv", "\ufeffurl,title,action,note\n" + "".join(
                f"{HOST}/blog/{name}/,{name},{action},{note}\n" for name, action, note in decisions))

    def test_without_decisions(self):
        pages = self.candidates("--audit", self.audit)
        self.assertEqual((pages["/blog/seal/"]["now"]["clicks"], pages["/blog/seal/"]["before"]["clicks"]), (50, 100))
        self.assertEqual(pages["/blog/seal/"]["diagnosis"], "lost_position")
        self.assertIn("no blog-audit.csv", self.last)
        self.assertIn("2026-11-20", self.last)
        self.assertEqual([p for p, v in pages.items() if v["picked"]], ["/blog/seal/"])

    def test_with_decisions(self):
        self.write_audit([("seal", "merge", "Same topic"), ("care", "expand", "Too short"), ("noise", "keep", ""),
                          ("expo", "remove", "Over")])
        pages = self.candidates("--audit", self.audit)
        self.assertEqual([p for p, v in pages.items() if v["picked"]], ["/blog/care/"])
        self.assertIn("audit", pages["/blog/care/"]["types"])
        self.assertIn('expand ("Too short")', self.last)
        self.assertIn("decided to merge it", pages["/blog/seal/"]["not_picked_because"])
        self.assertIn("settled these: 2", self.last)
        self.assertNotIn("no blog-audit.csv", self.last)
        named = self.candidates("--audit", self.audit, "--urls", HOST + "/blog/seal/")
        self.assertTrue(named["/blog/seal/"]["picked"])

    def test_an_export_beside_the_audit_follows_redirects(self):
        path = self.compare("p.csv", [("/blog/seal/", (20, 400, 9), (30, 400, 5)), ("/blog/old-seal/", (5, 100, 9), (70, 600, 5)),
                                      ("/shop/", (2, 200, 12), (2, 200, 12))])
        pages = self.candidates("--gsc-pages", path, "--audit", self.audit)
        self.assertEqual((pages["/blog/seal/"]["now"]["clicks"], pages["/blog/seal/"]["before"]["clicks"]), (25, 100))
        self.assertNotIn("/blog/old-seal/", pages)
        self.assertTrue(pages["/shop/"]["picked"])          # not in the crawl, so it stands on its own

    def test_pages_come_from_the_crawl(self):
        self.write_audit([("seal", "refresh", "Old")])
        self.pages["/shop/"] = html("Shop")
        self.candidates("--audit", self.audit)
        queries = self.file("q.csv", f"Page,Query,Clicks,Impressions,Position\n{HOST}/blog/old-seal/,replace a pump seal,20,400,9\n")
        page = self.read("--gsc-queries", queries)["/blog/seal/"]
        self.assertEqual(page["read_from"], "audit crawl")
        self.assertEqual(self.asked, [("GET", HOST + "/robots.txt"), ("HEAD", HOST + "/shop/")])
        found = page["facts"]
        self.assertEqual([b["url"] for b in found["broken_links"]], [HOST + "/blog/gone/"])
        self.assertEqual([r["detail"] for r in found["redirected_links"]], [HOST + "/blog/seal/"])
        self.assertEqual((found["links_in"], found["body_links_in"]), (2, 1))
        self.assertEqual(page["main_query"], "replace a pump seal")
        self.assertEqual([i["url"] for i in found["link_ideas"]], [HOST + "/blog/care/", HOST + "/blog/expo/"])

    def test_folders_that_are_not_an_audit(self):
        base = ["candidates", "--out", self.out, "--audit", self.audit]
        self.inventory["tool"] = "something-else"
        self.write_audit()
        self.refused(*base, words="not the run folder of a blog audit")
        self.inventory["tool"] = "content-blog-audit"
        self.crawl["meta"]["settings"]["keep_text"] = False
        self.write_audit()
        self.refused(*base, words="without the words")
        self.crawl["meta"]["settings"]["keep_text"] = True
        self.write_audit()
        self.refused(*base, "--site", "other.example", words="blog audit is of")
        self.file("audit/blog-audit.csv", "address,what\nx,y\n")
        self.refused(*base, words="no column called url or action or note")


# ---------------------------------------------------------------------------
# Step 2: fetching
# ---------------------------------------------------------------------------

class FetchTest(Folder):
    def test_a_plain_page(self):
        self.pages["/a/"] = html(published="2026-01-05", modified="2026-02-05T08:00:00Z")
        page = self.read_named("/a/")["/a/"]
        self.assertEqual((page["status"], page["blockers"], page["read_from"]), (200, [], "fetched"))
        self.assertEqual((page["facts"]["last_touched"], page["facts"]["days_since_touched"]), ("2026-02-05", 299))
        self.assertEqual(page["facts"]["modified_source"], "json-ld")
        self.assertEqual(self.asked[0], ("GET", HOST + "/robots.txt"))
        self.assertIn("1/1", self.last)

    def test_robots_refusal_and_the_flag(self):
        self.pages.update({"/robots.txt": "User-agent: site-audit-crawler\nDisallow: /a/\n", "/a/": html()})
        page = self.read_named("/a/")["/a/"]
        self.assertNotIn(("GET", HOST + "/a/"), self.asked)
        self.assertEqual((page["suggested"], page["blockers"], page["facts"]), ("investigate", [], None))
        self.assertIn("asks this tool not to read it", page["unread"])
        self.assertEqual(page["read_from"], "not read")
        self.assertIn("/a/: not read. robots.txt asks this tool not to read it", self.last)
        self.assertNotIn("(fetched)", self.last)
        self.assertIsNotNone(self.read("--ignore-robots")["/a/"]["facts"])

    def test_robots_that_cannot_be_read(self):
        self.pages.update({"/robots.txt": (503, {}, ""), "/a/": html()})
        self.assertIn("could not be read", self.read_named("/a/")["/a/"]["unread"])

    def test_googlebot_blocked(self):
        self.pages.update({"/robots.txt": "User-agent: googlebot\nDisallow: /a/\n", "/a/": html()})
        page = self.read_named("/a/")["/a/"]
        self.assertIn("robots.txt blocks Googlebot (disallow: /a/)", page["blockers"][0])
        self.assertIsNotNone(page["facts"])

    def test_redirects(self):
        self.pages.update({"/a/": (301, {"location": "/b/"}, ""), "/b/": (302, {"location": "/c/"}, ""), "/c/": html("New"),
                           "/slash": (301, {"location": "/slash/"}, ""), "/slash/": html("Slash"),
                           "/loop": (301, {"location": "/pool"}, ""), "/pool": (301, {"location": "/loop"}, "")})
        self.pages["/away"] = (301, {"location": "https://other.example/"}, "")
        self.pages["https://other.example/"] = html("Other")
        self.pages.update({"/dead": (301, {"location": "/nothing"}, ""), "/hid": (301, {"location": "/noindex"}, ""),
                           "/noindex": html(head="<meta name='robots' content='noindex'>")})
        self.pages.update({f"/h{i}": (301, {"location": f"/h{i + 1}"}, "") for i in range(9)})
        pages = self.read_named("/a/", "/slash", "/loop", "/h0", "/away", "/dead", "/hid")
        self.assertEqual([h["location"] for h in pages["/a/"]["redirects"]], [HOST + "/b/", HOST + "/c/"])
        self.assertIn(f"redirects to {HOST}/c/", pages["/a/"]["blockers"][0])
        self.assertIsNone(pages["/a/"]["facts"])
        self.assertEqual((pages["/slash"]["blockers"], pages["/slash"]["facts"]["title"]), ([], "Slash"))
        self.assertIn("loop", pages["/loop"]["blockers"][0])
        self.assertIn("more than 5 redirects", pages["/h0"]["blockers"][0])
        self.assertNotIn(("GET", HOST + "/h6"), self.asked)
        self.assertEqual({p: v["suggested"] for p, v in pages.items() if p != "/slash"},
                         {"/a/": "leave", "/loop": "investigate", "/h0": "investigate", "/away": "investigate",
                          "/dead": "investigate", "/hid": "investigate"})
        self.assertIn("302", " ".join(pages["/a/"]["suggested_because"]))

    def test_an_old_address_that_redirects(self):
        self.pages.update({"/old/": (301, {"location": "/new/"}, ""), "/new/": html("New pump")})
        rows = [("/old/", (15, 700, 9), (45, 900, 5)), ("/new/", (100, 4000, 9), (300, 5000, 5)), ("/top/", (900, 9000, 2), (900, 9000, 2))]
        self.candidates("--gsc-pages", self.compare("p.csv", rows))
        queries = self.file("q.csv", f"Page,Query,Clicks,Impressions,Position\n{HOST}/new/,new pump,5,900,9\n{HOST}/old/,new pump,9,500,9\n")
        pages = self.read("--gsc-queries", queries)
        old, new = pages["/old/"], pages["/new/"]
        self.assertEqual((old["suggested"], old["diagnosis"], old["clicks_lost"]), ("leave", None, 0))
        self.assertIn(f"It already redirects to {HOST}/new/", old["suggested_because"])
        self.assertIn("Nothing needs doing", old["suggested_because"])
        self.assertEqual(old["reasons"], ["Clicks fell from 45 to 15 (-67%)"])
        self.assertEqual(new["old_addresses"], [{"url": HOST + "/old/", "clicks": 15, "clicks_previous": 45}])
        self.assertEqual((new["stronger_page"], new["queries"][0]["shared_with"]), (None, []))
        line = f"The old address {HOST}/old/ redirects here. The export still counts 15 clicks for it, 45 before."
        self.assertIn(line, self.text("02_facts.md"))
        self.assertNotIn("moved ahead of it", self.text("02_facts.md").split("Address: " + HOST + "/old/")[1].split("## ")[0])
        plan = self.json("03_plan.template.json")
        for entry in plan["pages"]:
            entry.update({"action": entry["suggested"], "priority": 1, "effort_hours": 1, "changes": ["Do it."],
                          "change_date": True} if entry["url"] == HOST + "/new/" else {"action": "leave"})
        self.file("run/03_plan.json", json.dumps(plan))
        self.ok("finalize", "--out", self.out)
        self.assertIn(line, self.text("briefs/01-new.md"))

    def test_answers_that_are_not_a_page(self):
        self.pages.update({"/down": (503, {}, ""), "/slow": (0, {}, ""), "/file": (200, {"content-type": "application/pdf"}, "x")})
        pages = self.read_named("/missing", "/down", "/slow", "/file")
        self.assertIn("status 404. Google treats", pages["/missing"]["blockers"][0])
        self.assertEqual(pages["/down"]["blockers"], ["It answers with status 503"])
        self.assertIn("timeout", pages["/slow"]["blockers"][0])
        self.assertIn("application/pdf", pages["/file"]["unread"])
        self.assertEqual({p["suggested"] for p in pages.values()}, {"investigate"})

    def test_noindex_and_canonical(self):
        def canonical(url):
            return html(head=f"<link rel='canonical' href='{url}'>")
        self.pages.update({
            "/meta": html(head="<meta name='robots' content='NOINDEX'>"), "/header": (200, {"x-robots-tag": "none"}, html()),
            "/other": canonical("/b/"), "/self": canonical(HOST + "/self/"),
            "/link": (200, {"link": f'<{HOST}/b/>; rel="canonical"'}, html()),
            "/two": html(head="<link rel='canonical' href='/two'><link rel='canonical' href='/b/'>")})
        pages = self.read_named("/meta", "/header", "/other", "/self", "/link", "/two")
        for path, words in (("/meta", "noindex"), ("/header", "noindex"), ("/other", HOST + "/b/"), ("/link", HOST + "/b/")):
            self.assertIn(words, " ".join(pages[path]["blockers"]), path)
        self.assertEqual((pages["/self"]["blockers"], pages["/two"]["blockers"]), ([], []))
        self.assertIn("several canonicals", self.last)

    def test_links(self):
        links = "".join(f"<a href='{u}'>{u}</a>" for u in (
            "/ok", "/gone", "/moved", "/no-head", "/b/", "/private", "https://out.example/x", "mailto:x@example.com", "#top"))
        self.pages.update({
            "/robots.txt": "User-agent: *\nDisallow: /private\n", "/a/": html(body=links), "/b/": html(body="<a href='/ok'>ok</a>"),
            "/ok": html(), "/moved": (301, {"location": "/ok"}, ""), ("HEAD", "/no-head"): (405, {}, ""), "/no-head": html(),
            "https://out.example/x": (404, {}, "")})
        found = self.read_named("/a/", "/b/")["/a/"]["facts"]
        self.assertEqual([(b["url"], b["detail"]) for b in found["broken_links"]], [(HOST + "/gone", "status 404")])
        self.assertEqual([(r["url"], r["detail"]) for r in found["redirected_links"]], [(HOST + "/moved", HOST + "/ok")])
        self.assertEqual((found["links_internal"], found["links_external"]), (6, 1))
        self.assertEqual(self.asked.count(("HEAD", HOST + "/ok")), 1)
        for never in (("HEAD", HOST + "/b/"), ("HEAD", HOST + "/private"), ("HEAD", HOST + "/menu/"),
                      ("HEAD", "https://out.example/x")):
            self.assertNotIn(never, self.asked)
        found = self.read("--check-external", "1")["/a/"]["facts"]
        self.assertIn("https://out.example/x", [b["url"] for b in found["broken_links"]])

    def test_link_states(self):
        self.assertEqual(rp.link_state(403, None, None, False)["state"], "refused")
        self.assertEqual(rp.link_state(403, None, None, True)["state"], "broken")
        self.assertEqual(rp.link_state(429, None, None, True)["state"], "refused")
        self.assertIn("timeout", rp.link_state(0, "timeout", None, True)["detail"])

    def test_link_limit(self):
        body = "".join(f"<a href='/l{i}'>x</a>" for i in range(rp.MAX_LINK_CHECKS + 3))
        self.pages.update({"/a/": html(body=body), **{f"/l{i}": html() for i in range(rp.MAX_LINK_CHECKS + 3)}})
        self.read_named("/a/")
        self.assertIn("3 links on the site were not checked", self.last)
        self.assertEqual(sum(method == "HEAD" for method, _ in self.asked), rp.MAX_LINK_CHECKS)

    def test_the_delay_is_kept_between_requests(self):
        self.pages.update({"/a/": html(body="<a href='/ok'>x</a>"), "/ok": html()})
        self.candidates("--urls", HOST + "/a/")
        waits = []
        self.ok("read", "--out", self.out, sleep=waits.append)
        self.assertEqual(waits, [1.0, 1.0])

    def test_nearly_empty_page_and_other_language(self):
        self.pages["/a/"] = html(body="<p>Kurz.</p>").replace("lang='en'", "lang='de'")
        self.read_named("/a/")
        self.assertIn("JavaScript", self.last)
        self.assertIn("marked as de", self.last)

    def test_input_problems(self):
        self.refused("read", "--out", self.out, words="Run the candidates step first")
        self.candidates("--gsc-pages", self.export("p.csv", [("/a", 1, 10, 50)]))
        self.refused("read", "--out", self.out, words="picked no page")
        self.pages["/a/"] = html()
        self.read_named("/a/")
        self.refused("read", "--out", self.out, words="--force")
        self.candidates("--urls", HOST + "/a/")
        self.assertIn("earlier choice of pages", self.last)


# ---------------------------------------------------------------------------
# Step 2: the text
# ---------------------------------------------------------------------------

class TextTest(unittest.TestCase):
    def test_years(self):
        text = "In 2019 and 2024. Costs $2020, 2021% and 2,022 or 2,000 rpm. Runs at 2000 rpm in the 1990s. By 2027, not 2028 or 1980."
        self.assertEqual(rp.years_in(text, TODAY), [2019, 2024, 2027])

    def test_years_mentioned_by_place(self):
        found = facts("<p>Published 2020-01-01 by the workshop</p><h2>Picks for 2024</h2><p>Tested in 2024 and in 2026.</p>",
                      title="Best pumps 2025")
        self.assertEqual([(y["year"], y["title"], y["headings"], y["text"], y["total"]) for y in found["years_mentioned"]],
                         [(2026, 0, 0, 1, 1), (2025, 1, 1, 0, 2), (2024, 0, 1, 1, 2)])
        self.assertEqual((found["latest_year"], found["old_year_in_title"]), (2026, [2025]))
        self.assertEqual(found["headings_with_old_year"], ["Best pumps 2025", "Picks for 2024"])

    def test_dated_sentences(self):
        found = facts("<p>We now ship pumps daily. The latest model arrives soon. Prices rose in March 2026. As of today it "
                      "holds. It was sold in 2023. Seal it as soon as you can. Made in New York by hand.</p>")["dated_sentences"]
        self.assertEqual([s["triggers"] for s in found],
                         [["2023"], ["March 2026"], ['"as of"', '"today"'], ['"latest"', '"soon"'], ['"now"']])
        self.assertEqual([s["old_year"] for s in found], [True, False, False, False, False])

    def test_lists_are_short(self):
        body = "".join(f"<p>In 2020 the pump number {i} cost ${i}5 at the shop{' and more' * 60}.</p>" for i in range(20))
        found = facts(body)
        for name in ("dated_sentences", "figures"):
            self.assertEqual(len(found[name]), rp.MAX_SENTENCES)
            self.assertLessEqual(max(len(s["sentence"]) for s in found[name]), rp.SENTENCE_CHARS)

    def test_figures(self):
        found = facts("<p>It weighs 12 kilos in total. A seal costs $9 there. Sales grew 5 percent since 2022. Use 3 bolts "
                      "here. We like the Vero 64 a lot. It opened in 2021.</p>")["figures"]
        self.assertEqual([(f["sentence"], f["kinds"]) for f in found],
                         [("Sales grew 5 percent since 2022.", ["a percentage"]), ("A seal costs $9 there.", ["a price"]),
                          ("It weighs 12 kilos in total.", ["a number"])])

    def test_signs_of_age(self):
        def signs(body="<p>Plain words about a pump and its seal, nothing more.</p>", **more):
            return rp.signs_of_age(facts(body, **more))
        self.assertEqual(signs(published="2025-12-01"), [])                 # 365 days
        self.assertEqual(signs(published="2025-11-30"), ["last touched 366 days ago"])
        self.assertEqual(signs("<p>We now sell new pumps every day.</p>"), [])
        self.assertEqual(signs("<p>It was sold in 2023 only.</p>"), ["1 sentence names an earlier year"])
        self.assertEqual(signs("<h2>Picks for 2024</h2>"), ["1 heading names an earlier year"])
        self.assertIn("the title names 2024", signs(title="Pumps 2024", h1="Pumps"))

    def test_first_paragraph_skips_the_date_line(self):
        found = facts("<p>Published on 5 January 2025 by the whole workshop team</p><p>Fill the pump body with clean water before "
                      "starting.</p>")
        self.assertTrue(found["first_paragraph"].startswith("Fill the pump"))


class QueryTest(unittest.TestCase):
    PAGE = ("<p>Replace a worn seal with care, and keep the pump dry while you work on it.</p><h2>Which grease to use</h2>"
            "<p>Silicone grease costs little.</p>")

    def row(self, query, now_=(10, 100, 5), before=None, shared=(), title="Pump seals in 2025"):
        found = facts(self.PAGE, title=title)
        text = sitecrawl.extract_page(html(title, self.PAGE), HOST, keep_text=True)["main"]["text"]
        row = {"query": query, "now": nums(*now_), "before": nums(*before) if before else None,
               **rp.coverage(query, found, text), "shared_with": list(shared)}
        return {**row, "marks": rp.query_marks(row, found, TODAY)}

    def test_coverage(self):
        def places(query):
            row = self.row(query)
            return [name for name in ("in_title", "in_headings", "in_first_paragraph", "in_text") if row[name]]
        self.assertEqual(places("the pump's seal"), ["in_title", "in_headings", "in_first_paragraph", "in_text"])
        self.assertEqual(places("grease use"), ["in_headings", "in_text"])
        self.assertEqual(places("replace seals"), ["in_first_paragraph", "in_text"])
        self.assertEqual(places("pump seal 2026"), [])
        self.assertEqual(places("grease seal"), ["in_text"])                # no single heading holds both words

    def test_words_of_a_query(self):
        self.assertEqual(rp.query_words("How to fix the pumps 2026"), {"fix", "pump", "2026"})
        self.assertEqual(rp.query_words("what is it"), set(rp.folded("what is it")))
        self.assertEqual(rp.query_words("glass"), {"glass"})

    def test_word_forms(self):
        for one, other in (("steam", "steaming"), ("tamp", "tamping"), ("descale", "descaling"), ("boxes", "box"),
                           ("cakes", "cake"), ("roasted", "roast"), ("pump's", "pumps")):
            self.assertEqual(rp.fold(one), rp.fold(other))
        for one, other in (("car", "care"), ("grind", "grinder"), ("string", "strong"), ("rat", "rating")):
            self.assertNotEqual(rp.fold(one), rp.fold(other))
        self.assertEqual([rp.fold(w) for w in ("string", "gas", "is", "seed", "glass")], ["string", "gas", "is", "seed", "glass"])
        found = facts("<h2>The tamping myth</h2><p>Espresso needs no hard push.</p>", title="Milk steaming basics for latte art")
        self.assertTrue(rp.coverage("how to steam milk", found, "")["in_title"])
        self.assertTrue(rp.coverage("how hard to tamp espresso", found, "The tamping myth. Espresso needs no hard push.")["in_text"])

    def test_closest_section(self):
        found = facts(self.PAGE, title="Pumps")
        lines = ["Pumps", "Replace a worn seal.", "Which grease to use", "Silicone grease costs little."]
        self.assertEqual(rp.closest_section("silicone grease price", found, lines), {"heading": "Which grease to use", "held": 2, "of": 3})
        self.assertEqual(rp.closest_section("noise", found, lines)["held"], 0)
        lines[1] = "Replace the grease and use a new seal."
        self.assertEqual(rp.closest_section("grease use", found, lines)["heading"], "Which grease to use")
        self.assertIsNone(rp.closest_section("noise", None, []))

    def test_missing_and_no_section(self):
        self.assertEqual(self.row("pump noise", (1, 50, 9))["marks"], ["missing_from_page"])
        self.assertEqual(self.row("pump noise", (1, 49, 9))["marks"], [])
        self.assertEqual(self.row("silicone grease", (1, 50, 9))["marks"], ["no_section"])
        self.assertEqual(self.row("pump seal")["marks"], [])

    def test_question_and_year(self):
        self.assertEqual(self.row("which grease")["marks"], ["question"])
        self.assertEqual(self.row("whichever grease", (1, 10, 9))["marks"], [])
        self.assertEqual(self.row("pump seals 2026", (1, 10, 9))["marks"], ["other_year"])
        self.assertEqual(self.row("pump seals 2025", (1, 10, 9))["marks"], [])

    def test_losing_and_dropped(self):
        def marks(now_, before):
            return self.row("pump seal", now_, before)["marks"]
        self.assertEqual(marks((15, 100, 5), (20, 100, 5)), ["losing"])
        self.assertEqual(marks((11, 100, 5), (15, 100, 5)), [])             # 4 clicks
        self.assertEqual(marks((16, 100, 5), (21, 100, 5)), [])             # 23.8%
        self.assertEqual(marks((20, 100, 7), (20, 100, 5)), ["losing"])
        self.assertEqual(marks((20, 100, 6.9), (20, 100, 5)), [])
        self.assertEqual(marks((0, 0, None), (20, 100, 5)), ["dropped"])
        self.assertEqual(self.row("pump seal", shared=["x"])["marks"], ["shared"])

    def test_script_without_spaces_is_not_matched(self):
        found = facts("<p>" + "\u30dd\u30f3\u30d7\u306e\u4fee\u7406" * 20 + "</p>")
        self.assertFalse(found["words_can_be_matched"])
        self.assertIsNone(rp.coverage("pump", found, "")["in_text"])


class QueryFilesTest(Folder):
    HEAD = "Top queries,Clicks,Impressions,CTR,Position\n"

    def setUp(self):
        super().setUp()
        self.pages.update({"/a/": html(), "/b/?p=1": html("Other")})
        self.candidates("--urls", HOST + "/a/", HOST + "/b/?p=1")

    def test_file_with_pages(self):
        rows = [f"{HOST}/a/,prime a pump,5,900,1%,4", f"{HOST}/A-page/,prime a pump,1,10,1%,30", f"{HOST}/z/,Prime a pump,1,9,1%,30",
                f"{HOST}/a,PRIME a pump,5,100,1%,14"] + [f"{HOST}/a/,word{i},0,{i + 1},1%,40" for i in range(30)]
        page = self.read("--gsc-queries", self.file("q.csv", "Page,Query,Clicks,Impressions,CTR,Position\n" + "\n".join(rows)))["/a/"]
        self.assertEqual((page["main_query"], page["queries_total"], len(page["queries"])), ("prime a pump", 31, rp.QUERIES_KEPT))
        first = page["queries"][0]
        self.assertEqual((first["now"]["clicks"], first["now"]["impressions"], first["now"]["position"]), (10, 1000, 5.0))
        self.assertEqual(first["shared_with"], [HOST + "/A-page/"])         # 9 impressions are too few to count
        self.assertIn("No queries were given for 1 page that could get work, so its brief cannot say", self.last)
        row = self.rows("queries.csv")[0]
        self.assertEqual((list(row), row["in_title"], row["marks"]), (rp.QUERY_COLUMNS, "true", "shared"))
        self.read()
        self.assertIn("No queries were given for 2 pages that could get work, so their briefs cannot say", self.last)

    def test_a_main_search_that_another_page_holds(self):
        def because(theirs):
            rows = f"{HOST}/a/,prime a pump,5,900,4\n{HOST}/z/,prime a pump,{theirs},50,3\n"
            self.page = self.read("--gsc-queries", self.file("q.csv", "Page,Query,Clicks,Impressions,Position\n" + rows))["/a/"]
            return " ".join(self.page["suggested_because"])
        plain = because(5)
        self.assertNotIn("Another page", plain)
        self.assertEqual(self.page["queries"][0]["marks"], ["shared"])
        self.assertIn(f'- {HOST}/z/ (for "prime a pump")', self.text("02_facts.md"))
        self.assertIn("were not read", self.text("02_facts.md"))
        action, text = self.page["suggested"], because(6)
        self.assertIn(f"{HOST}/z/ (6, against 5 here)", text)
        self.assertEqual(self.page["suggested"], action)

    def test_dropped_queries_are_kept_by_their_earlier_size(self):
        lines = ["old pump,0,50,0,900,0,5"] + [f"word{i},0,0,{i + 1},{i + 1},40,40" for i in range(30)]
        path = self.file("q.csv", COMPARE.format("Previous 3 months").replace("Top pages", "Top queries") + "\n" + "\n".join(lines))
        page = self.read("--queries-for", f"{HOST}/a/={path}")["/a/"]
        self.assertIn("dropped", next(q for q in page["queries"] if q["query"] == "old pump")["marks"])
        self.assertEqual(page["main_query"], "word29")

    def test_one_page_files(self):
        named = self.zip("named.zip", self.HEAD + "prime a pump,5,900,1%,4\n", f"Page,+{HOST}/a/\n")
        plain = self.file("plain.csv", self.HEAD + "other things,5,900,1%,4\n")
        pages = self.read("--queries-for", named, "--queries-for", f"{HOST}/b/?p=1={plain}")
        self.assertEqual((pages["/a/"]["main_query"], pages["/b/?p=1"]["main_query"]), ("prime a pump", "other things"))
        self.assertIn(f"matched to {HOST}/a/ (the page filter recorded in the zip)", self.last)
        self.assertIn(f"matched to {HOST}/b/?p=1 (you named the page)", self.last)

    def test_files_that_cannot_be_matched(self):
        silent = self.zip("silent.zip", self.HEAD + "x,5,900,1%,4\n")
        elsewhere = self.zip("elsewhere.zip", self.HEAD + "x,5,900,1%,4\n", f"Page,+{HOST}/zzz/\n")
        paged = self.file("paged.csv", f"Page,Query,Clicks\n{HOST}/a/,x,5\n")
        read = ["read", "--out", self.out, "--delay", "0"]
        self.refused(*read, "--queries-for", silent, words=["does not say which page", "URL="])
        self.refused(*read, "--queries-for", elsewhere, words=["not one of the pages picked", "--urls"])
        self.refused(*read, "--queries-for", paged, words="--gsc-queries")
        self.refused(*read, "--queries-for", HOST + "/a/=nope.csv", words="no file called nope.csv")
        self.refused(*read, "--queries-for", "nope.csv", words="no such file")
        self.refused(*read, "--queries-for", f"{HOST}/a/={silent}", "--queries-for", f"{HOST}/a/={silent}", words="Two --queries-for")
        self.refused(*read, "--gsc-queries", silent, words=["no column with pages", "--queries-for"])


class SuggestTest(unittest.TestCase):
    def check(self, expected, diagnosis=None, season="no_last_year", types=(), signs=(), marks=(), blockers=(), unread=None, words=""):
        types = list(types) or (["declining"] if diagnosis else [])
        queries = [{"query": "pump noise", "now": nums(1, 100, 9), "marks": [m]} for m in marks]
        reasons = ["Within reach of the top results: 9", "Seen but seldom clicked: 1%"]
        action, why = rp.suggest({
            "diagnosis": diagnosis, "diagnosis_text": "What happened" if diagnosis else "", "season_check": season, "types": types,
            "signs_of_age": list(signs), "queries": queries, "queries_known": bool(queries), "blockers": list(blockers),
            "unread": unread, "moved_to": None, "reasons": reasons, "now": nums(1, 10, 5), "last_year": nums(2, 10, 5)})
        self.assertEqual(action, expected, why)
        self.assertIn(words, ". ".join(why))

    def test_investigate_comes_first(self):
        self.check("investigate", "lost_position", blockers=["It is marked noindex"], signs=["old"], words="noindex")
        self.check("investigate", unread="robots.txt asks", types=["named"], words="content is not known")
        self.check("investigate", "gone", signs=["old"], words="Search Console")

    def test_fewer_searches(self):
        self.check("leave", "fewer_searches", "level_with_last_year", signs=["old"], words="season")
        self.check("leave", "fewer_searches", "up_on_last_year")
        self.check("investigate", "fewer_searches", "no_last_year", words="cannot be ruled out")
        self.check("update", "fewer_searches", "down_on_last_year")
        self.check("update", "fewer_searches", "down_on_last_year", types=["slow_decline"])
        self.check("update", "lost_position", "down_on_last_year", types=["slow_decline"], signs=["old"])

    def test_retitle(self):
        self.check("retitle", "fewer_clicks_same_place", types=["declining", "within_reach"], signs=["old"])
        self.check("retitle", types=["low_ctr"], signs=["old"], words="seldom clicked")
        self.check("retitle", types=["low_ctr", "audit", "named"])
        self.check("update", types=["low_ctr", "within_reach"], signs=["old"])

    def test_lost_position_and_mixed(self):
        for diagnosis in ("lost_position", "mixed"):
            self.check("update", diagnosis, signs=["old"], marks=["no_section"], words="shows its age")
            self.check("expand", diagnosis, marks=["no_section"], words="pump noise")
            self.check("expand", diagnosis, marks=["missing_from_page"])
            self.check("update", diagnosis, words="searches are not known")

    def test_within_reach(self):
        self.check("expand", types=["within_reach"], marks=["missing_from_page"], signs=["old"])
        self.check("update", types=["within_reach"], signs=["old"])
        self.check("expand", types=["within_reach"], words="export them before deciding")
        self.check("expand", types=["within_reach"], marks=["question"], words="No gap was found")

    def test_named_or_from_the_audit(self):
        self.check("update", types=["named"], signs=["old"])
        self.check("leave", types=["audit"])


# ---------------------------------------------------------------------------
# Step 3
# ---------------------------------------------------------------------------

class ScheduleTest(unittest.TestCase):
    def weeks(self, *hours, per_week=8):
        items = [{"effort_hours": h} for h in hours]
        rp.schedule(items, date(2026, 12, 7), per_week)
        return items

    def spans(self, *hours, per_week=8):
        return [(i["week"], i["week"] + i["weeks"] - 1) for i in self.weeks(*hours, per_week=per_week)]

    def test_each_job_starts_where_the_last_one_ended(self):
        self.assertEqual(self.spans(5, 3, 5, 4, 2), [(1, 1), (1, 1), (2, 2), (2, 3), (3, 3)])
        self.assertEqual(self.spans(0.5, 6, 0.5, 3, 12, per_week=6), [(1, 1), (1, 2), (2, 2), (2, 2), (2, 4)])
        self.assertEqual(self.spans(*[0.1] * 11, per_week=1), [(1, 1)] * 10 + [(2, 2)])

    def test_a_job_larger_than_a_week(self):
        items = self.weeks(2, 20, 4, 1)
        self.assertEqual([(i["week"], i["weeks"]) for i in items], [(1, 1), (1, 3), (3, 2), (4, 1)])
        self.assertEqual((items[1]["starts_on"], items[1]["ends_on"]), ("2026-12-07", "2026-12-27"))
        self.assertEqual(items[1]["recheck_on"], "2027-02-07")
        self.assertEqual(self.spans(16, 1), [(1, 2), (3, 3)])

    def test_a_quick_job_is_not_split(self):
        self.assertEqual(self.spans(7.5, 1, 7.5), [(1, 1), (2, 2), (2, 3)])
        self.assertEqual(self.spans(7.5, 1.5), [(1, 1), (1, 2)])
        self.assertEqual(self.spans(1, 1, per_week=0.5), [(1, 2), (3, 4)])      # larger than a week: there is no other way

    def test_recheck_is_42_days_after_the_last_week(self):
        item = self.weeks(3)[0]
        self.assertEqual((item["starts_on"], item["ends_on"], item["recheck_on"]), ("2026-12-07", "2026-12-13", "2027-01-24"))

    def test_slugs(self):
        for path, slug in (("/", "home"), ("/blog/Pump_Care.html", "pump-care-html"), ("/%E3%83%9D/", "page"), ("/a/b?x=1", "b")):
            self.assertEqual(rp.slug_of(HOST + path), slug)


class FinalizeTest(Folder):
    """The three commands from the exports to the briefs."""

    def setUp(self):
        super().setUp()
        self.pages.update({
            "/blog/best-pumps-2024/": html(
                "Best pumps in 2024", "<p>The Corvin costs $189 as of May 2024. <a href='/shop/corvin/'>Buy it</a></p>"
                "<h2>Quiet pumps</h2><p>The quiet ones suit a cellar better than a loud one does.</p><img src='/x.jpg'>"
                "<table><tr><td>Corvin</td><td>$189</td></tr></table>",
                published="2024-05-01", head="<meta name='description' content='Our picks.'>"),
            "/blog/seal/": html("Pump seal guide", published="2026-05-01"),
            "/blog/hidden/": html("Hidden", head="<meta name='robots' content='noindex'>"),
            "/blog/care/": html("Pump care", published="2026-05-01")})
        rows = [("/blog/star/", (900, 9000, 2), (900, 9000, 2)), ("/blog/best-pumps-2024/", (100, 4000, 8.5), (300, 5000, 5)),
                ("/blog/seal/", (60, 4000, 5), (120, 4000, 5)), ("/blog/hidden/", (0, 0, 0), (40, 900, 5)),
                ("/blog/care/", (50, 500, 5), (90, 900, 5))]
        year = [(p, a[0], a[1], a[2]) for p, a, _ in rows[-1:]]
        self.candidates("--gsc-pages", self.compare("p.csv", rows), "--gsc-pages-last-year", self.export("y.csv", year))
        head = COMPARE.format("Previous 3 months").replace("Top pages", "Page,Query")
        url = HOST + "/blog/best-pumps-2024/"
        self.found = self.read("--gsc-queries", self.file("q.csv", "\n".join([
            head, f"{url},best pumps,40,200,2000,3000,9,5", f"{url},quiet pumps,30,30,600,600,3,3",
            f"{url},pump under 200,1,1,300,300,12,12", f"{url},best pumps 2024,20,60,300,900,2,2"])))

    def plan(self, change=None, **by_name):
        """The template filled so that it passes, then changed by the last part of the address."""
        data = self.json("03_plan.template.json")
        entries = {p["url"].rstrip("/").rsplit("/", 1)[-1]: p for p in data["pages"]}
        for name, values in {
                "best-pumps-2024": dict(action="update", priority=1, effort_hours=5, changes=["Check every price.", "Name | the pick."],
                                        new_title="Best pumps in 2026", change_date=True),
                "seal": dict(action="retitle", priority=1, effort_hours=0.5, changes=["Set the title."],
                             new_title="How to replace a pump seal", change_date=False),
                "hidden": dict(action="investigate", note="Was noindex meant?"), "care": dict(action="leave")}.items():
            entries[name].update({**values, **by_name.get(name, {})})
        if change:
            change(data["pages"])
        return self.file("run/03_plan.json", json.dumps(data))

    def refuse(self, *words, **kw):
        self.plan(**kw)
        err = self.refused("finalize", "--out", self.out, words=words)
        self.assertFalse(os.path.exists(os.path.join(self.out, "refresh-plan.csv")))
        self.assertFalse(os.path.exists(os.path.join(self.out, "briefs")))
        return err

    def finish(self, *argv, **kw):
        self.plan(**kw)
        self.last = self.ok("finalize", "--out", self.out, *argv)
        return self.rows("refresh-plan.csv")

    def test_the_suggestions(self):
        self.assertEqual({p: v["suggested"] for p, v in self.found.items()},
                         {"/blog/best-pumps-2024/": "update", "/blog/seal/": "retitle", "/blog/hidden/": "investigate",
                          "/blog/care/": "leave"})
        self.assertIn("### Dated sentences", self.text("02_facts.md"))
        template = self.json("03_plan.template.json")
        self.assertIn("03_plan.json", template["how_to_fill"])
        self.assertEqual({k: template["pages"][0][k] for k in ("action", "priority", "changes", "change_date")},
                         {"action": "", "priority": None, "changes": [], "change_date": None})

    def test_every_column_is_filled_from_a_real_field(self):
        page = rp.page_row(self.json("02_pages.json")["pages"][0])
        self.assertEqual([c for c in rp.PAGE_COLUMNS if c not in page], [])
        self.assertEqual(list(self.rows("pages.csv")[0]), rp.PAGE_COLUMNS)
        self.finish()
        row = self.rows("refresh-plan.csv")[1]
        self.assertEqual(list(row), rp.FINAL_COLUMNS)
        self.assertEqual([c for c in rp.FINAL_COLUMNS if not row[c] and c not in ("new_description", "note", "repairs")], [])

    def test_the_sheet_and_the_schedule(self):
        rows = self.finish()
        self.assertEqual([(r["action"], r["week"], r["starts_on"], r["recheck_on"]) for r in rows],
                         [("retitle", "1", "2026-12-07", "2027-01-24"), ("update", "1", "2026-12-07", "2027-01-24"),
                          ("investigate", "", "", ""), ("leave", "", "", "")])
        self.assertEqual((rows[1]["baseline_clicks"], rows[1]["baseline_ctr"], rows[1]["change_date"]), ("100", "0.025", "true"))
        rows = self.finish("--start", "2027-02-03", "--hours-per-week", "2", seal=dict(priority=2))
        self.assertEqual([(r["action"], r["week"], r["weeks"], r["ends_on"]) for r in rows[:2]],
                         [("update", "1", "3", "2027-02-23"), ("retitle", "3", "1", "2027-02-23")])
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "briefs"))), ["01-best-pumps-2024.md", "02-seal.md"])
        self.assertIn("Removed briefs of an earlier plan", self.last)

    def test_quick_jobs_go_first_within_a_priority(self):
        def order(hours, priority=1):
            rows = self.finish("--hours-per-week", "5", seal=dict(effort_hours=hours, priority=priority))
            return [(r["action"], r["week"]) for r in rows[:2]]
        self.assertEqual(order(1), [("retitle", "1"), ("update", "1")])
        self.assertEqual(order(1.5), [("update", "1"), ("retitle", "2")])
        self.assertEqual(order(1, priority=2), [("update", "1"), ("retitle", "2")])

    def test_the_start_is_the_monday_after_today(self):
        self.assertEqual(self.finish("--today", "2026-12-06")[0]["starts_on"], "2026-12-07")
        self.assertEqual(self.finish("--today", "2026-12-07")[0]["starts_on"], "2026-12-14")

    def test_summary(self):
        self.finish()
        summary = self.json("04_summary.json")
        self.assertEqual((summary["pages_with_work"], summary["hours"], summary["weeks"]), (2, 5.5, 1))
        self.assertEqual(summary["clicks_lost_on_pages_with_work"], 260)
        self.assertEqual([r["url"] for r in summary["left_alone"]], [HOST + "/blog/care/"])
        self.assertEqual([r["url"] for r in summary["never_picked"]], [HOST + "/blog/star/"])
        text = self.text("04_summary.md")
        self.assertIn("| leave | 1 |", text)
        self.assertIn("## Read and left alone: 1\n", text)
        self.assertIn("## Strong or rising pages, never picked: 1\n", text)
        self.assertRegex(text, r"/blog/hidden/: Clicks: 0 now, 40 before\. It is marked noindex.*\. Was noindex meant\?")
        self.assertIn("not what the work will bring back", text)
        self.assertIn("## Suggestions changed: 0", text)

    def test_the_brief_of_an_update(self):
        self.finish()
        brief = self.text("briefs/02-best-pumps-2024.md")
        for words in ("# Update: Best pumps in 2024", "- [ ] Check every price.", "- [ ] Name | the pick.",
                      "| Title | Best pumps in 2024 | Best pumps in 2026 |", "| Description | Our picks. | Keep it |",
                      "Clicks fell from 300 to 100 (-67%)", "| Now | 100 | 4,000 | 2.5% | 8.5 |",
                      'shown most for **"best pumps"**', "clicks 200 to 40, position 5.0 to 9.0", "| pump under 200 | 300 | 1 | 12.0 | Not all",
                      '"best pumps 2024" (20 clicks)', "The Corvin costs $189 as of May 2024.", "1 table",
                      f"| Buy it | {HOST}/shop/corvin/ | Broken (status 404)", "1 image has no alt attribute",
                      '"quiet pumps" (position 3.0, 30 clicks): under the heading "Quiet pumps"', "It holds an old year",
                      "Change it, once the changes above are made", "**2027-01-24**", "about 5 hours"):
            self.assertIn(words, brief)

    def test_the_brief_of_a_retitle(self):
        self.finish()
        brief = self.text("briefs/01-seal.md")
        for words in ("How to replace a pump seal", "The text and its headings", "Do not change it.", "not exported", "about 30 minutes"):
            self.assertIn(words, brief)
        self.assertNotIn("Sentences to check", brief)

    def test_what_must_stay(self):
        def query(position, clicks, **places):
            return {"query": "quiet pump", "now": nums(clicks, 100, position),
                    **{"in_headings": False, "in_title": False, "in_text": False, **places}}
        for position, clicks, expected in ((5.0, 5, True), (5.1, 5, False), (5.0, 4, False), (None, 5, False)):
            self.assertEqual(rp.does_well(query(position, clicks)), expected)
        outline = [{"text": "Pumps"}, {"text": "Quiet pumps"}]
        self.assertEqual(rp.where_answered(query(1, 9, in_headings=True), outline), 'under the heading "Quiet pumps"')
        self.assertEqual(rp.where_answered(query(1, 9, in_title=True), []), "in the title")
        for held, of, heading, expected in (
                (2, 3, "Care", 'most of its words are under the heading "Care"'), (2, 2, "Care", 'its words are under the heading "Care"'),
                (2, 5, "Care", '2 of its 5 words are under the heading "Care"'), (1, 1, None, "its words are before the first heading"),
                (1, 3, "Care", "its words are spread through the text"), (0, 3, None, "none of its words are in the text")):
            part = {"heading": heading, "held": held, "of": of}
            self.assertEqual(rp.where_answered(query(1, 9, closest_section=part), outline), expected)
        self.assertIn("could not be matched", rp.where_answered(query(1, 9, closest_section=None), outline))
        path = os.path.join(self.out, "02_pages.json")
        data = self.json("02_pages.json")
        for q in data["pages"][0]["queries"]:
            q["now"]["clicks"] = 4
        rp.save_json(path, data)
        self.finish()
        self.assertIn("Nothing else: no search for this page stands at position 5.0 or better", self.text("briefs/02-best-pumps-2024.md"))

    def test_repairs_on_pages_without_a_brief(self):
        self.finish(**{"best-pumps-2024": dict(action="leave", note="Sold out.", changes=[], change_date=False)})
        link = f'Broken link "Buy it" to {HOST}/shop/corvin/ (status 404)'
        self.assertIn("## Small repairs on pages without a brief: 1", self.text("04_summary.md"))
        self.assertIn(f"- {HOST}/blog/best-pumps-2024/\n  - {link}", self.text("04_summary.md"))
        self.assertEqual([r["repairs"] for r in self.rows("refresh-plan.csv") if r["repairs"]], [link])
        self.finish()
        self.assertNotIn("Small repairs", self.text("04_summary.md"))

    def test_work_on_a_blocked_page_is_a_caution(self):
        self.finish(hidden=dict(action="update", priority=3, effort_hours=1, changes=["Fix it."], change_date=False))
        self.assertIn("Caution", self.last)
        self.assertIn("noindex", self.text("04_summary.md"))

    def test_the_untouched_template_lists_every_problem(self):
        with open(os.path.join(self.out, "03_plan.template.json"), encoding="utf-8") as f:
            self.file("run/03_plan.json", f.read())
        self.refused("finalize", "--out", self.out, words=["4 problems", "action is blank", "Nothing was written"])

    def test_refusals_of_work(self):
        for name in ("best-pumps-2024", "seal"):
            self.refuse("priority must be 1, 2 or 3", **{name: dict(priority=4)})
            self.refuse("priority must be 1, 2 or 3", **{name: dict(priority=None)})
            self.refuse("effort_hours above 0", **{name: dict(effort_hours=0)})
            self.refuse("effort_hours above 0", **{name: dict(effort_hours="2")})
            self.refuse("at least one change", **{name: dict(changes=[" "])})
            self.refuse("list of sentences", **{name: dict(changes="Do it")})
        self.refuse("Use one of", seal=dict(action="improve"))
        self.refuse("retitle needs new_title", seal=dict(new_title=""))
        self.refuse("same as the present title", seal=dict(new_title="pump  seal guide"))
        self.refuse("new_title must be text", seal=dict(new_title=5))

    def test_refusals_of_notes(self):
        self.refuse("needs a note saying what to find out", hidden=dict(note=""))
        self.refuse("differs from the suggestion (update)", **{"best-pumps-2024": dict(action="rewrite")})
        self.refuse("differs from the suggestion (retitle)", seal=dict(action="leave", changes=[]))
        self.refuse("changes are filled in but the action is leave", care=dict(changes=["x"]))

    def test_refusals_of_dates(self):
        for name in ("seal", "hidden", "care"):
            err = self.refuse("change_date must be false", **{name: dict(change_date=True)})
            self.assertIn("Google names changing a page's date", err)
        self.refuse("must be true or false for update", **{"best-pumps-2024": dict(change_date=None)})
        self.refuse("must be true or false", seal=dict(change_date="no"))

    def test_entries_must_match_the_pages(self):
        def change(pages):
            pages[0]["url"] = HOST + "/unknown/"
            pages.append(dict(pages[1]))
            pages.append({"action": "leave"})
        err = self.refuse("not one of the pages that were read", "no entry in the plan", change=change)
        self.assertIn("listed more than once", err)
        self.assertIn("entry 6 has no url", err)

    def test_bad_files_and_options(self):
        self.refused("finalize", "--out", self.out, words="03_plan.template.json")
        for text in ("{", "[]", '{"pages": 3}'):
            self.file("run/mine.json", text)
            self.refused("finalize", "--out", self.out, "--plan", "mine.json")
        self.plan()
        self.refused("finalize", "--out", self.out, "--start", "soon", words="not a date")
        self.refused("finalize", "--out", self.dir, words="Run the read step first")
        for hours in ("0", "-1", "nan"):
            with self.assertRaises(SystemExit) as stopped, contextlib.redirect_stderr(io.StringIO()):
                rp.main(["finalize", "--out", self.out, "--hours-per-week", hours])
            self.assertEqual(stopped.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
