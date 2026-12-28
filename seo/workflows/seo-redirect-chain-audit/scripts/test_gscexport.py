#!/usr/bin/env python3
"""Offline tests for gscexport.py. No network, no key and no waiting.

Like the module, this file is shared: copies in other tools must stay identical.

Run:
    python3 -m unittest test_gscexport -v
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gscexport as gsc  # noqa: E402
import sitecrawl  # noqa: E402

HOST = "https://shop.example.com"


def archive(files):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return data.getvalue()


def crawl(*pages):
    """A small crawl from paths, or (path, path it redirects to) pairs."""
    pairs = [p if isinstance(p, tuple) else (p, None) for p in pages]
    return gsc.Site({"pages": [{"url": HOST + p, "redirect_to": HOST + to if to else None} for p, to in pairs],
                     "not_fetched": [], "start_chain": [], "meta": {"start_url": HOST + "/"}})


class Files(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.folder = holder.name

    def file(self, name, content):
        path = os.path.join(self.folder, name)
        with open(path, "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path


class NumberTest(unittest.TestCase):
    def test_counts(self):
        cases = {"1,234": 1234, "1.234": 1234, "1 234": 1234, "1\u00a0234": 1234, "1\u202f234": 1234, "1'234": 1234,
                 "1,234,567": 1234567, "1.234.567": 1234567, "12,34,567": 1234567, "1,234.50": 1234.5, "12.0": 12,
                 "0.123": 0.123, "7": 7, "-": 0, "~": 0, "": None, "n/a": None, "-5": None, "1.2.3": None}
        for text, value in cases.items():
            self.assertEqual(gsc.parse_count(text), value, text)

    def test_decimals(self):
        cases = {"3.1": 3.1, "3,1": 3.1, "4.40%": 0.044, "4,4 %": 0.044, "0.0415": 0.0415, "1,234.5": 1234.5,
                 "12,345": 12.345, "-": 0, "": None, "high": None}
        for text, value in cases.items():
            self.assertEqual(gsc.parse_decimal(text) if value is None else round(gsc.parse_decimal(text), 6), value, text)


class PagesExportTest(Files):
    def load(self, text, name="Pages.csv"):
        return gsc.read_pages_export(self.file(name, text))

    def test_separators_and_number_styles(self):
        files = ["Top pages,Clicks,Impressions,CTR,Position\nhttps://x.example/a,\"1,850\",\"42,000\",4.40%,3.1\n",
                 "\ufeffTop pages;Clicks;Impressions;CTR;Position\r\nhttps://x.example/a;1.850;42.000;4,4%;3,1\r\n",
                 "Top pages\tClicks\tImpressions\tCTR\tPosition\nhttps://x.example/a\t1850\t42000\t0.044\t3.1\n"]
        for data in files + [files[2].encode("utf-16")]:
            row = self.load(data)["rows"][0]
            self.assertEqual(row, {"url": "https://x.example/a", "current": {
                "clicks": 1850, "impressions": 42000, "ctr": row["current"]["ctr"], "position": 3.1}})
            self.assertAlmostEqual(row["current"]["ctr"], 0.044)

    def test_header_variants(self):
        for header in ("page,clicks,impressions", "URL,Url Clicks,Impressions", "Landing_Page,Clicks,Impressions",
                       "Address (URL),CLICKS,impressions"):
            export = self.load(f"{header}\nhttps://x.example/a,5,10\n")
            self.assertEqual(export["rows"][0]["current"], {"clicks": 5, "impressions": 10})
            self.assertTrue(any("position" in n for n in export["notes"]))      # says what is missing

    def test_the_url_column_is_the_one_that_holds_addresses(self):
        export = self.load("Page type,Page,Page URL,Clicks\nblog,Home,https://x.example/a,5\n")
        self.assertEqual(export["rows"][0]["url"], "https://x.example/a")

    def test_unknown_headers_stop_and_are_listed(self):
        for text in ("Seite,Klicks\nhttps://x.example/a,5\n", "Page,Visits\n/a,3\n"):
            with self.assertRaises(gsc.InputProblem) as caught:
                self.load(text)
            for header in text.split("\n")[0].split(","):
                self.assertIn(header, str(caught.exception))

    def test_empty_files_stop(self):
        for text in ("", "Page,Clicks\n"):
            with self.assertRaises(gsc.InputProblem):
                self.load(text)

    def test_rows_that_cannot_be_used_are_reported(self):
        export = self.load("Page,Clicks\nhttps://x.example/a,many\n,5\nhttps://x.example/b,2\n")
        self.assertEqual(export["row_count"], 3)
        self.assertEqual(len(export["rows"]), 1)
        self.assertEqual([u["url"] for u in export["unusable"]], ["https://x.example/a", ""])

    def compare(self, first, second):
        header = f"Top pages,{first},{second},{first.replace('Clicks', 'Position')},{second.replace('Clicks', 'Position')}"
        export = self.load(header + "\nhttps://x.example/a,1,2,11,12\n")
        self.assertTrue(export["has_previous"])
        row = export["rows"][0]
        self.assertEqual(row["current"]["position"] - 10, row["current"]["clicks"])     # the columns stay together
        return row["current"]["clicks"], export["notes"]

    def test_two_periods_in_one_file(self):
        cases = [("Last 3 months Clicks", "Previous 3 months Clicks", 1), ("Previous 3 months Clicks", "Last 3 months Clicks", 2),
                 ("Same period last year Clicks", "Last 3 months Clicks", 2),
                 ("6/1/26 - 8/31/26 Clicks", "9/1/26 - 11/30/26 Clicks", 2),
                 ("2026-09-01 - 2026-11-30 Clicks", "2026-06-01 - 2026-08-31 Clicks", 1),
                 ("Clicks Jun 1 2026 - Aug 31 2026", "Clicks Sep 1 2026 - Nov 30 2026", 2)]
        for first, second, current in cases:
            clicks, _ = self.compare(first, second)
            self.assertEqual(clicks, current, first)

    def test_periods_that_cannot_be_told_apart_use_the_order_and_say_so(self):
        for first, second in (("Clicks A", "Clicks B"), ("1/2/26 Clicks", "2/1/26 Clicks")):
            clicks, notes = self.compare(first, second)
            self.assertEqual(clicks, 1)
            self.assertTrue(any("Check that this is right" in n for n in notes))

    def test_difference_columns_are_not_a_period(self):
        export = self.load("Page,Last Clicks,Previous Clicks,Clicks Difference\nhttps://x.example/a,1,2,-1\n")
        self.assertEqual(export["rows"][0]["previous"]["clicks"], 2)

    def test_zip(self):
        pages = "Top pages,Clicks\nhttps://x.example/a,5\n"
        export = self.load(archive({"Queries.csv": "Top queries,Clicks\nq,1\n", "export/PAGES.csv": pages,
                                    "Filters.csv": "Filter,Value\nDate,Last 3 months\n"}), "export.zip")
        self.assertEqual(export["rows"][0]["current"]["clicks"], 5)
        self.assertEqual(export["filters"], [["Date", "Last 3 months"]])
        with self.assertRaises(gsc.InputProblem) as caught:
            self.load(archive({"Chart.csv": "a", "Devices.csv": "b"}), "export.zip")
        self.assertIn("Devices.csv", str(caught.exception))
        with self.assertRaises(gsc.InputProblem):
            self.load(archive({"xl/workbook.xml": "x"}), "export.xlsx")

    def test_notes_name_the_earlier_file_as_the_earlier_period(self):
        path = self.file("before.csv", "Page,Clicks\n/a,5\n")
        self.assertIn("before.csv, earlier period:", gsc.read_pages_export(path, earlier=True)["notes"][1])
        self.assertIn("before.csv, current period:", gsc.read_pages_export(path)["notes"][1])


class QueriesExportTest(Files):
    def load(self, text, name="Queries.csv"):
        return gsc.read_queries_export(self.file(name, text))

    def test_one_period(self):
        export = self.load("Top queries,Clicks,Impressions,CTR,Position\nhand drill,5,100,5%,3.2\n")
        self.assertEqual(export["rows"], [{"query": "hand drill", "url": None, "clicks": 5, "impressions": 100,
                                           "ctr": 0.05, "position": 3.2, "previous": None}])
        self.assertFalse(export["has_previous"])
        self.assertEqual(export["filters"], [])
        self.assertEqual(export["notes"], ['Queries.csv: read "Top queries" as query, "Clicks" as clicks, "Impressions" '
                                           'as impressions, "CTR" as ctr, "Position" as position.'])

    def test_two_periods(self):
        for first, second, now in (("Last 3 months", "Previous 3 months", 0), ("Previous 3 months", "Last 3 months", 1)):
            export = self.load(f"Query,Page,{first} Clicks,{second} Clicks,{first} Position,{second} Position\n"
                               "hand drill,/a,1,2,11,12\n")
            row = export["rows"][0]
            self.assertTrue(export["has_previous"])
            self.assertEqual((row["clicks"], row["position"]), (now + 1, now + 11))
            self.assertEqual(row["previous"], {"clicks": 2 - now, "position": 12 - now})
            self.assertEqual((row["query"], row["url"]), ("hand drill", "/a"))
            self.assertIn("told apart by the words in the headers", export["notes"][-1])

    def test_two_periods_that_cannot_be_told_apart_say_so(self):
        self.assertIn("Check that this is right", self.load("Query,Clicks A,Clicks B\nsaw,1,2\n")["notes"][-1])

    def test_two_periods_without_clicks(self):
        row = self.load("Query,Previous Impressions,Last Impressions\nsaw,30,40\n")["rows"][0]
        self.assertEqual((row["impressions"], row["previous"]), (40, {"impressions": 30}))

    def test_columns_that_form_no_periods_use_the_first_of_each(self):
        export = self.load("Query,Clicks,Impressions,Brand impressions\nsaw,1,20,3\n")
        self.assertEqual((export["rows"][0]["impressions"], export["has_previous"]), (20, False))

    def test_a_number_that_cannot_be_read_in_either_period(self):
        export = self.load("Query,Last Clicks,Previous Clicks\nsaw,1,many\naxe,some,2\nfile,1,2\n")
        self.assertEqual((export["unusable"], [r["query"] for r in export["rows"]]), (2, ["file"]))

    def test_missing_columns_stop(self):
        for text in ("Page,Clicks\n/a,1\n", "Query,Position\nsaw,1\n"):
            with self.assertRaises(gsc.InputProblem):
                self.load(text)

    def test_filters_of_a_zip(self):
        export = self.load(archive({"Queries.csv": "Top queries,Clicks\nsaw,1\n", "Pages.csv": "Top pages,Clicks\n/a,1\n",
                                    "Filters.csv": f"Filter,Value\nDate,Last 3 months\nPage,+{HOST}/a\n"}), "export.zip")
        self.assertEqual(export["filters"], [["Date", "Last 3 months"], ["Page", f"+{HOST}/a"]])
        self.assertEqual(gsc.page_filter(export["filters"]), HOST + "/a")


class PageFilterTest(unittest.TestCase):
    def test_what_stands_before_the_address_goes(self):
        page = HOST + "/a-b/?x=1"
        for value in (page, "+" + page, "=" + page, "equals " + page, "Contains: " + page, f' "{page}" '):
            self.assertEqual(gsc.page_filter([["Date", "Last 3 months"], ["Page", value]]), page, value)
        self.assertEqual(gsc.page_filter([["Top pages", "equals", page]]), page)
        self.assertEqual(gsc.page_filter([["Page", "http://shop.example.com/a"]]), "http://shop.example.com/a")

    def test_none_without_one_full_address(self):
        for value in ("", "/a/", "shop.example.com/a", "https://", f"{HOST}/a {HOST}/b", f"{HOST}/a,{HOST}/b",
                      f"{HOST}/a or more", f"{HOST}/(a|b)"):
            self.assertIsNone(gsc.page_filter([["Page", value]]), value)
        for rows in ([], [[]], [["Page"]], [["Query", HOST + "/a"]], [["Homepage", HOST + "/a"]],
                     [["Page", HOST + "/a"], ["Page", HOST + "/b"]]):
            self.assertIsNone(gsc.page_filter(rows), rows)

    def test_a_filter_that_leaves_a_page_out_does_not_count(self):
        for value in ("-", "does not contain ", "doesn't contain ", "excluding "):
            self.assertIsNone(gsc.page_filter([["Page", value + HOST + "/a"]]), value)


class MatchingTest(Files):
    def rows(self, *rows):
        return [{"url": u, "current": {"clicks": c}} for u, c in rows]

    def test_group_rows(self):
        rows = self.rows(("http://www.shop.example.com/a", 3), (HOST + "/a/", 9), (HOST + "/a?utm_source=mail", 9),
                         (HOST + "/a?size=2", 1), (HOST + "/b", 0))
        groups = gsc.group_rows(rows)
        self.assertEqual({k: [r["current"]["clicks"] for r in v] for k, v in groups.items()},
                         {HOST + "/a/": [3, 9, 9], HOST + "/a?size=2": [1], HOST + "/b": [0]})
        self.assertEqual(gsc.group_rows([]), {})

    def test_group_rows_takes_an_export(self):
        path = self.file("p.csv", f"Page,Last Clicks,Previous Clicks\n{HOST}/a,1,50\n{HOST}/a/,2,0\n")
        self.assertEqual(list(gsc.group_rows(gsc.read_pages_export(path)["rows"])), [HOST + "/a/"])

    def test_locate(self):
        site = crawl("/a/", ("/old", "/a/"), ("/loop", "/loop"))
        for value, found in ((HOST + "/a/", (HOST + "/a/", "exact")), ("/a", (HOST + "/a/", "spelling")),
                             ("www.shop.example.com/a/?gclid=1", (HOST + "/a/", "spelling")),
                             ("/old", (HOST + "/a/", "redirect")), ("/loop", (None, "none")), ("/gone", (None, "none"))):
            self.assertEqual(site.locate(value), found, value)

    def test_join_and_period_numbers(self):
        path = self.file("p.csv", "Page,Clicks,Impressions,Position\n/a/,5,100,2\n/old,5,300,6\n/bad/,x,1,1\n")
        joined = gsc.join_pages(crawl("/a/", "/b/", "/bad/", ("/old", "/a/")), gsc.read_pages_export(path),
                                {HOST + "/a/", HOST + "/b/", HOST + "/bad/"}, ["current"])
        self.assertEqual(gsc.period_numbers(joined, "current", HOST + "/a/")[:2],
                         (True, {"clicks": 10, "impressions": 400, "position": 5.0, "ctr": 0.025}))
        self.assertEqual(gsc.period_numbers(joined, "current", HOST + "/b/")[:2], (True, gsc.ZERO))
        self.assertFalse(gsc.period_numbers(joined, "current", HOST + "/bad/")[0])
        joined["at_row_limit"] = True
        self.assertEqual(gsc.period_numbers(joined, "current", HOST + "/b/")[:2], (False, gsc.NO_NUMBERS))
        self.assertFalse(gsc.period_numbers(None, "current", HOST + "/a/")[0])

    def test_one_error_class(self):
        self.assertIs(gsc.InputProblem, sitecrawl.InputProblem)


if __name__ == "__main__":
    unittest.main()
