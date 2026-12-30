"""Tests for campaign_plan.py. Run: python3 -m unittest discover -p 'test_*.py'

Everything runs offline on files built in a temporary folder. All names and figures are invented.
"""
import ast
import contextlib
import copy
import csv
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import campaign_plan as cp  # noqa: E402

URL = "https://tallwick.test/bikes"
TERMS = "Search term,Match type,Campaign,Ad group,Keyword,Clicks,Impr.,Cost,Conversions"
KEYWORDS = "Keyword,Match type,Campaign,Ad group,Clicks,Impr.,Cost,Conversions,Quality Score"
NEGATIVES = "Negative keyword,Match type,Campaign,Ad group,Negative keyword list"
ADS = ("Campaign,Ad group,Ad type,Ad status,Headline 1,Headline 1 position,Headline 2,Headline 3,Description 1,Description 2,"
       "Path 1,Final URL")
RSA = "Responsive search ad"


def table(header, *rows):
    """A CSV file from a header line and rows of cells."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(header.split(","))
    writer.writerows(rows)
    return out.getvalue()


def lines(*texts):
    return [{"text": t, "pin": None} for t in texts]


def ad(*headlines, descriptions=("Try one today.", "Built to last."), **more):
    return {"final_url": "", "path1": "", "path2": "", "headlines": lines(*(headlines or ("Electric Bike Shop", "Free Test Ride", "Visit Us"))),
            "descriptions": lines(*descriptions), **more}


def group(name="Bikes", keywords=(("electric bike", "phrase"),), **more):
    return {"ad_group": name, "from": "", "theme": "Electric bikes", "final_url": URL, "keep_account_ads": False,
            "keywords": [{"text": k[0], "match": k[1]} if isinstance(k, tuple) else k for k in keywords], "negatives": [], "ads": [ad()], **more}


def campaign(name="Search", *groups, **more):
    return {"campaign": name, "from": "", "why_separate": "", "note": "", "negatives": [], "ad_groups": list(groups or [group()]), **more}


class Folder(unittest.TestCase):
    """A temporary folder for each test, and the commands."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.dir, self.out = holder.name, os.path.join(holder.name, "run")

    def write(self, name, content):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cp.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def ok(self, *args):
        code, out, err = self.run_main(*args)
        self.assertEqual((code, err), (0, ""))
        return out

    def refused(self, *args):
        code, _, err = self.run_main(*args)
        self.assertEqual(code, 2)
        self.assertNotIn("Traceback", err)
        return err

    def read(self, *args, out=None):
        """Run `read` with files given as option=content, and return 01_read.json."""
        self.ok("read", "--out", out or self.out, "--today", "2026-12-30", *args)
        return self.json("01_read.json", out)

    def files(self, terms=None, keywords=None, negatives=None, ads=None, phrases=None, planner=None):
        """The options for the files given as rows (or as whole text)."""
        args = []
        for option, header, rows in (("search-terms", TERMS, terms), ("keywords", KEYWORDS, keywords),
                                     ("negatives", NEGATIVES, negatives), ("ads", ADS, ads), ("planner", "", planner)):
            if rows is not None:
                args += ["--" + option, self.write(option + ".csv", rows if isinstance(rows, str) else table(header, *rows))]
        if phrases is not None:
            args += ["--list", self.write("phrases.txt", "\n".join(phrases))]
        return args

    def json(self, name, folder=None):
        with open(os.path.join(folder or self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name, folder=None):
        with open(os.path.join(folder or self.out, name), encoding="utf-8") as f:
            return f.read()

    def rows(self, name, folder=None):
        with open(os.path.join(folder or self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def changes(self, kind):
        return [r for r in self.rows("changes.csv") if r["kind"] == kind]

    def caution(self, plan, words):
        """The one caution that holds these words."""
        found = [c for c in plan["cautions"] if words in c]
        self.assertEqual(len(found), 1, plan["cautions"])
        return found[0]

    def fill(self, *campaigns, folder=None, **more):
        """Put campaigns into the 03_plan.json that `read` wrote."""
        plan = self.json("03_plan.json", folder)
        plan["campaigns"] = [copy.deepcopy(c) for c in campaigns]
        plan.update({"account_negatives": [], "remove_negatives": [], **more})
        self.save_plan(plan, folder)
        return plan

    def save_plan(self, plan, folder=None):
        with open(os.path.join(folder or self.out, "03_plan.json"), "w", encoding="utf-8") as f:
            json.dump(plan, f)

    def finalize(self, *campaigns, folder=None, **more):
        self.fill(*campaigns, folder=folder, **more)
        self.ok("finalize", "--out", folder or self.out, "--today", "2026-12-30")
        return self.json("04_plan.json", folder)

    def problem(self, *campaigns, **more):
        """The complaint of `finalize`, which must have written nothing."""
        self.fill(*campaigns, **more)
        before = sorted(os.listdir(self.out))
        err = self.refused("finalize", "--out", self.out)
        self.assertEqual(sorted(os.listdir(self.out)), before)
        return err


# ---------------------------------------------------------------------------
# Tables and numbers
# ---------------------------------------------------------------------------

class Tables(Folder):
    def terms(self, content):
        return self.read("--search-terms", self.write("t.csv", content), out=os.path.join(self.dir, "r%d" % len(os.listdir(self.dir))))

    def test_each_separator(self):
        for mark in ",;\t":
            data = self.terms(mark.join(("Search term", "Clicks", "Cost")) + "\n" + mark.join(("red bike", "3", "1.50")) + "\n")
            self.assertEqual([(t["text"], t["clicks"], t["cost"]) for t in data["terms"]], [("red bike", 3, 1.5)])

    def test_encodings(self):
        text = "Search term,Clicks\ncafé bike,3\n"
        for data in (text.encode("utf-16"), text.encode("cp1252"), text.encode("utf-8"), text.encode("utf-8-sig")):
            self.assertEqual(self.terms(data)["terms"][0]["text"], "café bike")

    def test_title_lines_and_total_rows(self):
        data = self.terms("Search terms report\n\"December 1, 2026 - December 28, 2026\"\nSearch term,Clicks,Cost\nred bike,3,1\n"
                          "Total: Search terms,3,1\nTOTAL,3,1\n")
        about = data["files"][0]
        self.assertEqual(about["title_lines"], ["Search terms report", "December 1, 2026 - December 28, 2026"])
        self.assertEqual(about["total_rows"], ["Total: Search terms | 3 | 1", "TOTAL | 3 | 1"])
        self.assertEqual(len(data["terms"]), 1)

    def test_a_search_that_begins_with_total_is_data_when_its_row_names_a_place(self):
        data = self.terms("Search term,Campaign,Clicks\ntotal gym,Search,3\nTotal,,3\ntotal account,,3\n")
        self.assertEqual([t["text"] for t in data["terms"]], ["total gym"])
        self.assertEqual(len(data["files"][0]["total_rows"]), 2)

    def test_unknown_is_not_zero_and_unreadable_is_counted(self):
        data = self.terms("Search term,Clicks,Cost\na bike,--,\nb bike,-,\u2014\nc bike,many,2\n,5,5\n")
        self.assertEqual([(t["clicks"], t["cost"]) for t in data["terms"]], [(None, None), (None, None), (None, 2)])
        self.assertEqual((data["files"][0]["cells_not_read"], data["files"][0]["rows_not_usable"]), (1, 1))

    def test_numbers(self):
        for text, value in (("1,299.50", 1299.5), ("1.299,50", 1299.5), ("1,299", 1299), ("1.299", 1299), ("0.125", 0.125), ("0,125", 0.125),
                            ("12.5", 12.5), ("12,5", 12.5), ("1,299,000", 1299000), ("1,29,900", 129900), ("$1,299.00", 1299),
                            ("USD 12.50", 12.5), ("12,50 \u20ac", 12.5), ("1\u00a0299,00 kr", 1299), ("4.5%", 4.5), ("CA$3.20", 3.2),
                            ("1'299.00", 1299), ("1234.567", 1234.567), ("7", 7)):
            self.assertEqual(cp.parse_number(text), (value, True), text)
        for text in ("1.2K", "12 mio", "abc", "1,2,3", "-5", "< 10"):
            self.assertEqual(cp.parse_number(text), (None, False), text)
        for text in ("", "--", " - ", "\u2013"):
            self.assertEqual(cp.parse_number(text), (None, True), text)

    def test_no_usable_header(self):
        err = self.refused("read", "--out", self.out, "--search-terms", self.write("t.csv", "Query,Clicks\nred,3\n"))
        for part in ("'Query'", "'Clicks'", "Search term"):
            self.assertIn(part, err)
        self.assertEqual(err.count("\n"), 1)
        self.assertFalse(os.path.exists(self.out))

    def test_header_below_fifteen_rows_is_not_found(self):
        self.refused("read", "--out", self.out, "--search-terms", self.write("t.csv", "title\n" * 15 + "Search term,Clicks\nred,3\n"))


class Kinds(Folder):
    def test_cost_is_only_the_column_called_cost(self):
        data = self.read("--search-terms", self.write("t.csv", "Search term,Avg. cost,Cost / conv.,Conv. rate,All conv.,Conv. value,Conv.,Cost\n"
                                                      "red,1,2,3%,4,5,6,7\n"))
        t = data["terms"][0]
        self.assertEqual((t["cost"], t["conversions"], t["conv_value"]), (7, 6, 5))
        self.assertEqual(data["files"][0]["not_used"], ["Avg. cost", "Cost / conv.", "Conv. rate", "All conv."])
        data = self.read("--search-terms", self.write("t.csv", "Search term,Cost / conv.,Conv. rate\nred,2,3%\n"), "--force")
        self.assertEqual((data["terms"][0]["cost"], data["terms"][0]["conversions"]), (None, None))

    def test_match_type_from_the_column_and_the_syntax(self):
        data = self.read(*self.files(keywords=[["red bike", "Exact match", "S", "A"], ["[blue bike]", "", "S", "A"],
                                               ['"green bike"', "--", "S", "A"], ["old bike", "", "S", "A"], ["[big bike]", "Phrase", "S", "A"]]))
        self.assertEqual([(k["text"], k["match"]) for k in data["keywords"]],
                         [("red bike", "exact"), ("blue bike", "exact"), ("green bike", "phrase"), ("old bike", "broad"), ("big bike", "phrase")])

    def test_negative_rows_in_a_keyword_file(self):
        data = self.read(*self.files(keywords=[["red bike", "Broad", "S", "A"], ["hire", "Negative phrase", "S", "A"]]))
        self.assertEqual([(n["text"], n["match"], n["level"]) for n in data["negatives"]], [("hire", "phrase", "ad group")])
        self.assertIn("read as negative", data["files"][0]["note"])

    def test_a_search_terms_report_is_no_keyword_file(self):
        self.assertIn("--search-terms", self.refused("read", "--out", self.out, "--keywords", self.write("k.csv", table(TERMS, ["a"] * 9))))

    def test_level_of_a_negative(self):
        data = self.read(*self.files(keywords=[["x", "Broad", "S", "A"]], negatives=[
            ["a", "", "S", "A", ""], ["b", "", "S", "", ""], ["c", "", "", "", "Bad words"], ["d", "", "--", "--", "--"]]))
        self.assertEqual([n["level"] for n in data["negatives"]], ["ad group", "campaign", "list", "account"])
        data = self.read(*self.files(keywords=[["x", "Broad", "S", "A"]]), "--negatives",
                         self.write("n.csv", "Keyword,Level,Campaign,Ad group\na,Campaign,S,A\nb,Ad group,S,A\nc,Account,S,\n"), "--force")
        self.assertEqual([n["level"] for n in data["negatives"]], ["campaign", "ad group", "account"])

    def test_ads(self):
        data = self.read(*self.files(keywords=[["x", "Broad", "S", "A"]], ads=[
            ["S", "A", RSA, "Enabled", "One", "1", "Two", "Three", "D1", "D2", "path", URL], ["S", "A", "Text ad", "Enabled", "Old"],
            ["S", "A", RSA, "Paused", "One"], ["S", "A", RSA, "Campaign removed", "One"], ["S", "A", RSA, "", "One"]]))
        self.assertEqual([a["enabled"] for a in data["ads"]], [True, False, False, True])
        self.assertEqual((data["ads"][0]["lines"][0]["pin"], data["ads"][0]["lines"][1]["pin"], len(data["ads"][0]["lines"])), (1, None, 6))
        self.assertIn("Text ad (1)", data["files"][1]["note"])
        self.assertEqual(len(self.rows("account-ads.csv")), 9)

    def test_editor_export(self):
        content = ("Campaign\tAd Group\tKeyword\tCriterion Type\tHeadline 1\tHeadline 2\tFinal URL\nS\t\t\t\t\t\t\nS\tA\tred bike\tExact\t\t\t\n"
                   "S\tA\thire\tNegative Phrase\t\t\t\nS\t\tjobs\tCampaign Negative Broad\t\t\t\nS\tA\t\t\tOne\tTwo\t" + URL + "\n")
        data = self.read("--editor", self.write("e.csv", content.encode("utf-16")))
        self.assertEqual([(k["text"], k["match"]) for k in data["keywords"]], [("red bike", "exact")])
        self.assertEqual([(n["text"], n["match"], n["level"]) for n in data["negatives"]],
                         [("hire", "phrase", "ad group"), ("jobs", "broad", "campaign")])
        self.assertEqual(len(data["ads"]), 1)
        self.assertIn("Other rows, not read: 1.", data["files"][0]["note"])

    def test_the_same_rows_in_two_files_count_once(self):
        data = self.read(*self.files(keywords=[["red bike", "Exact", "S", "A", 5]]), "--editor",
                         self.write("e.csv", "Campaign,Ad group,Keyword,Type,Final URL\nS,A,red bike,Exact," + URL + "\nS,A,big bike,Broad,\n"))
        self.assertEqual([(k["text"], k["clicks"], k["final_url"]) for k in data["keywords"]], [("red bike", 5, URL), ("big bike", None, "")])
        self.assertIn("counted once", data["notes"][0])

    def test_planner_with_one_figure_and_with_a_range(self):
        data = self.read(*self.files(planner="Keyword Stats\nKeyword,Currency,Avg. monthly searches,Competition,Competition (indexed value),"
                                             "Top of page bid (low range),Top of page bid (high range),Searches: Jan 2026\n"
                                             "red bike,GBP,\"1,300\",Low,12,0.40,1.20,900\nblue bike,GBP,1K \u2013 10K,High,,,,\n"
                                             "odd bike,GBP,lots,,,,,\n"))
        red, blue, odd = data["planner"]
        self.assertEqual((red["searches_low"], red["searches_high"], red["bid_low"], red["bid_high"], red["currency"]), (1300, 1300, 0.4, 1.2, "GBP"))
        self.assertEqual((blue["searches_low"], blue["searches_high"], blue["bid_low"]), (1000, 10000, None))
        self.assertEqual((odd["searches_low"], data["files"][0]["cells_not_read"]), (None, 1))
        self.assertIn("Searches: Jan 2026", data["files"][0]["not_used"])
        data = self.read(*self.files(planner="Keyword,Min search volume,Max search volume\nred bike,100,1000\n"), "--force")
        self.assertEqual((data["planner"][0]["searches_low"], data["planner"][0]["searches_high"]), (100, 1000))

    def test_lists(self):
        text = self.write("own.txt", "red bike\n\n[blue bike]\n")
        sheet = self.write("sheet.csv", "Group,Phrase,Landing page,Clicks\nCity,city bike," + URL + ",9\n")
        plain = self.write("plain.csv", "old bike\nnew bike\n")
        data = self.read("--list", text, "calls=" + sheet, "--list", plain)
        self.assertEqual([(r["text"], r["list"], r["group"], r["page"]) for r in data["lists"]],
                         [("red bike", "own", "", ""), ("blue bike", "own", "", ""), ("city bike", "calls", "City", URL),
                          ("old bike", "plain", "", ""), ("new bike", "plain", "", "")])
        self.assertEqual((data["mode"], data["lists"][1]["match"]), ("list", "exact"))

    def test_masking(self):
        data = self.read(*self.files(terms=[["mail ann@host.test bike", "", "S", "A", "", 1, 1, 1, 5], ["call 07700900123", "", "S", "A", "", 1, 1, 1, 0],
                                            ["bike 123456", "", "S", "A", "", 1, 1, 1, 0]]))
        self.assertEqual([t["text"] for t in data["terms"]], ["mail [email] bike", "call [number]", "bike 123456"])
        self.assertEqual([t["masked"] for t in data["terms"]], [True, True, False])
        self.assertEqual(data["terms"][0]["own_keyword"], "")
        for name in os.listdir(self.out):
            self.assertNotIn("host.test", self.text(name))
        self.assertIn("2 search terms held", self.text("02_found.md"))

    def test_saved_pages(self):
        page = cp.read_words(self.write("p.html", "<title>T</title><style>p{width:9px}</style><script>var a=8</script><p>From <b>&pound;1,2</b>99</p>"
                                                  "<svg><text>7</text></svg><ul><li>One<li>Two</ul><noscript>6</noscript>"))
        self.assertEqual(page, "T\nFrom \u00a31,299\nOne\nTwo")
        self.assertEqual(cp.read_words(self.write("p.txt", "<p>a</p><p>b</p>")), "a\nb")
        self.assertEqual(cp.read_words(self.write("q.txt", "a < b\n\nc")), "a < b\nc")

    def test_page_address_may_hold_the_sign(self):
        page = cp.read_page("https://tallwick.test/p?id=3=" + self.write("a=b.txt", "text"))
        self.assertEqual((page["url"], page["file"]), ("https://tallwick.test/p?id=3", "a=b.txt"))
        self.assertEqual(cp.address_key("http://Tallwick.test/a/?utm_source=x#top"), cp.address_key("https://tallwick.test/a"))
        self.assertNotEqual(cp.address_key("https://tallwick.test/a?id=1"), cp.address_key("https://tallwick.test/a"))


# ---------------------------------------------------------------------------
# Phrases, negatives and counting
# ---------------------------------------------------------------------------

class Blocking(unittest.TestCase):
    def test_googles_three_tables(self):
        # True: the ad could show. The answers of Google's page for the negative keyword "running shoes".
        for phrase, broad, words, exact in (
                ("blue tennis shoes", True, True, True), ("running shoe", True, True, True), ("blue running shoes", False, False, True),
                ("shoes running", False, True, True), ("running shoes", False, False, False)):
            for match, shows in (("broad", broad), ("phrase", words), ("exact", exact)):
                self.assertEqual(cp.blocks("running shoes", match, phrase), not shows, (phrase, match))

    def test_no_close_variant_and_no_case(self):
        self.assertFalse(cp.blocks("flower", "broad", "red flowers"))
        self.assertTrue(cp.blocks("Flowers", "broad", "RED flowers"))
        self.assertFalse(cp.blocks("cafe", "broad", "sidewalk caf\u00e9"))
        self.assertFalse(cp.blocks("socks & shoes", "phrase", "socks and shoes"))
        self.assertTrue(cp.blocks("fifth ave.", "exact", "Fifth Ave"))
        self.assertFalse(cp.blocks("bike*", "broad", "bike"))

    def test_the_sixteenth_word(self):
        words = ["w%d" % i for i in range(1, 16)]
        for match in ("broad", "phrase"):
            self.assertTrue(cp.blocks("discount", match, " ".join(words + ["discount"])))
            self.assertFalse(cp.blocks("discount", match, " ".join(words + ["x", "discount"])))
        self.assertFalse(cp.blocks(" ".join(words + ["x"]), "exact", " ".join(words + ["x", "y"])))

    def test_the_index_gives_the_same_answer(self):
        phrases = ["blue running shoes", "shoes running", "running shoes", "running shoe", "e-bike"]
        for match in cp.MATCHES:
            self.assertEqual(cp.Phrases(phrases).blocked("running shoes", match),
                             [i for i, p in enumerate(phrases) if cp.blocks("running shoes", match, p)])
        self.assertEqual(cp.Phrases(phrases).blocked("e bike", "exact"), [4])

    def test_comparing(self):
        self.assertEqual(cp.norm('  "Red   Bike" '), cp.norm("[red bike]"))
        self.assertNotEqual(cp.norm("caf\u00e9"), cp.norm("cafe"))
        self.assertEqual(cp.words_of("The e-bike, (new) 24-7 socks & c++"), ["the", "e", "bike", "new", "24-7", "socks", "&", "c++"])
        self.assertEqual(cp.words_of("call [number]"), ["call", "[number]"])

    def test_buckets(self):
        for text, bucket in (("buy red bike", "buy"), ("best bike", "buy"), ("bike near me", "buy"), ("how to ride", "learn"),
                             ("what is a bike", "learn"), ("free bike", "other"), ("bike shop jobs", "other"), ("red bike", ""), ("trash can", "")):
            self.assertEqual(cp.bucket_of(cp.intents_of(cp.words_of(text))), bucket, text)

    def test_variants(self):
        groups = cp.variant_groups(["bikes for men", "men bike", "red box", "boxes red", "blue bike", "Blue  bike"])
        self.assertEqual(groups, [["bikes for men", "men bike"], ["red box", "boxes red"]])


class Counting(Folder):
    def test_lengths(self):
        for text, length in (("Electric Bikes", 14), ("  spaced  in ", 10), ("\u65e5\u672c\u8a9e ok", 9), ("caf\u00e9", 4), ("cafe\u0301", 4),
                             ("{KeyWord:Red Bikes} now", 13), ("{keyword:Red Bikes} now", 13), ("{Keyword: Red Bikes } now", 13), ("", 0)):
            self.assertEqual(cp.counted(text), length, text)

    def test_the_command(self):
        out = self.ok("count", "--kind", "headline", "a" * 30, "b" * 31, "{KeyWord:Red}").splitlines()
        self.assertTrue(out[0].startswith("30 of 30  ok"))
        self.assertTrue(out[1].startswith("31 of 30  OVER"))
        self.assertIn("default text", out[2])
        self.assertIn("headline 30 OVER, description 90 ok", self.ok("count", "c" * 31))
        self.assertIn("16 of 15  OVER", self.ok("count", "--kind", "path", "d" * 16))


# ---------------------------------------------------------------------------
# The marks of a search term
# ---------------------------------------------------------------------------

class Marks(Folder):
    def test_waste_with_a_usable_rate(self):
        data = self.read(*self.files(terms=[["good", "", "S", "A", "", 100, 1, 50, 20], ["dear", "", "S", "A", "", 40, 1, 20, 0],
                                            ["thin", "", "S", "A", "", 3, 1, 2, 0], ["no cost", "", "S", "A", "", 1, 1, 0, 0],
                                            ["unknown", "", "S", "A", "", "", 1, 5, ""]]))
        rate = data["rate"]
        self.assertAlmostEqual(rate["rate"], 20 / 144)
        needed = rate["clicks_needed"]
        self.assertLess((1 - rate["rate"]) ** needed, 0.05)
        self.assertGreaterEqual((1 - rate["rate"]) ** (needed - 1), 0.05)
        self.assertEqual([t["waste"] for t in data["terms"]], ["", "strong", "weak", "", ""])
        self.assertAlmostEqual(data["terms"][1]["chance_of_zero"], (1 - 20 / 144) ** 40)
        self.assertIn(f"{needed} clicks without a conversion", self.text("02_found.md"))

    def test_waste_without_any_conversion(self):
        data = self.read(*self.files(terms=[["dear bike", "", "S", "A", "", 400, 1, 20, 0], ["dear car", "", "S", "A", "", 400, 1, 20, 0]]))
        self.assertEqual([t["waste"] for t in data["terms"]], ["not judged"] * 2)
        self.assertIsNone(data["rate"]["clicks_needed"])
        self.assertIn("no conversion at all", self.text("02_found.md"))
        self.assertEqual(data["words"][0]["candidate"], "not judged")

    def test_no_conversions_column(self):
        data = self.read("--search-terms", self.write("t.csv", "Search term,Clicks,Cost\ndear,400,20\n"))
        self.assertEqual((data["terms"][0]["waste"], data["terms"][0]["own_keyword"]), ("", ""))
        self.assertIn("no term is judged as waste", self.text("02_found.md"))
        self.assertTrue(any(line.startswith("A1,") for line in data["not_looked_at"]))

    def test_clicks_needed_for_small_and_large_rates(self):
        for clicks, conversions, needed in ((100, 50, 5), (100, 3, 99), (100, 99, 1), (1000000, 1, 2995731)):
            self.assertEqual(cp.rate_of([{"clicks": clicks, "conversions": conversions}])["clicks_needed"], needed)
        self.assertIsNone(cp.rate_of([{"clicks": 2, "conversions": 2}])["rate"])

    def test_own_keyword_keyword_brand_and_arithmetic(self):
        data = self.read(*self.files(terms=[["Red Bike", "", "S", "A", "", 10, 1, 5, 4], ["cargo bike", "", "S", "A", "", 10, 1, 5, 2],
                                            ["tallwick bike", "", "S", "A", "", 10, 1, 5, 1], ["tallwicks", "", "S", "A", "", 0, 1, 0, 0]],
                                     keywords=[["red bike", "Exact", "S", "A"]]), "--brand", "Tallwick")
        red, cargo, brand, other = data["terms"]
        self.assertEqual((red["is_keyword"], red["keyword_in"], red["own_keyword"]), (True, ["S > A"], ""))
        self.assertEqual((cargo["own_keyword"], brand["own_keyword"]), ("2 or more", "one conversion"))
        self.assertEqual([t["brand"] for t in data["terms"]], [False, False, True, False])
        self.assertEqual((red["cpc"], red["conv_rate"], red["cost_per_conv"], other["cpc"]), (0.5, 0.4, 1.25, None))

    def test_blocked_by_stays_in_its_level(self):
        data = self.read(*self.files(terms=[["bike hire", "", "S", "A", "", 1, 1, 1, 0], ["bike hire", "", "S", "B", "", 1, 1, 1, 0],
                                            ["bike hire", "", "T", "A", "", 1, 1, 1, 0]],
                                     negatives=[["hire", "Broad", "S", "A", ""], ["hire", "Phrase", "S", "", ""], ["bike hire", "Exact", "", "", "L"]]))
        self.assertEqual([t["blocked_by"] for t in data["terms"]], [["n0001", "n0002", "n0003"], ["n0002", "n0003"], ["n0003"]])

    def test_words(self):
        data = self.read(*self.files(terms=[["bike for hire", "", "S", "A", "", 60, 1, 6, 0], ["hire a bike", "", "S", "A", "", 50, 1, 5, 0],
                                            ["red bike", "", "S", "A", "", 100, 1, 9, 30], ["one off", "", "S", "A", "", 100, 1, 9, 0],
                                            ["new car", "", "S", "A", "", 90, 1, 9, 0], ["old car", "", "S", "A", "", 90, 1, 9, ""]],
                                     keywords=[["hire bike", "Broad", "S", "A"]]))
        words = {w["word"]: w for w in data["words"]}
        self.assertEqual((words["hire"]["terms"], words["hire"]["clicks"], words["hire"]["cost"], words["hire"]["candidate"]), (2, 110, 11, "strong"))
        self.assertEqual(words["hire"]["in_keywords"], 1)
        self.assertIn("would block 1 keyword", words["hire"]["note"])
        self.assertEqual((words["bike"]["candidate"], words["off"]["candidate"]), ("", ""))
        self.assertEqual(words["car"]["candidate"], "")       # for one of the two terms the conversions are not known
        self.assertIn("for hire", words)
        self.assertNotIn("for", words)


# ---------------------------------------------------------------------------
# The findings
# ---------------------------------------------------------------------------

class Findings(Folder):
    def codes(self, *args, **files):
        """{code: [findings]} of a run."""
        self.data = self.read(*self.files(**files), *args, *(["--force"] if os.path.exists(self.out) else []))
        found = {}
        for f in self.data["findings"]:
            found.setdefault(f["code"], []).append(f)
        return found

    def missing(self, code):
        return any(line.startswith(code + ",") for line in self.data["not_looked_at"])

    def test_a1_a2_a3(self):
        rows = [["good bike", "", "S", "A", "red", 100, 1, 50, 10], ["bike hire", "", "S", "A", "red", 60, 1, 30, 0], ["car hire", "", "S", "A", "red", 1, 1, 20, 0]]
        found = self.codes(terms=rows)
        self.assertEqual(found["A1"][0]["figures"], {"count": 2, "cost": 50, "share": 0.5, "strong": 1, "strong_cost": 30})
        self.assertIn("caught by red in S > A", found["A2"][0]["items"][0])
        self.assertIn("hire (strong, 2 terms", found["A3"][0]["items"][0])
        self.assertEqual(found["A1"][0]["number"], "A1-1")
        found = self.codes(terms=[["good bike", "", "S", "A", "red", 100, 1, 50, 10]], keywords=[["good bike", "Exact", "S", "A"]])
        self.assertFalse({"A1", "A2", "A3"} & set(found))
        found = self.codes(keywords=[["good bike", "Exact", "S", "A"]])
        self.assertTrue(all(map(self.missing, ("A1", "A2", "A3", "A14", "A15", "A18"))))

    def test_a4(self):
        keywords = [["bike hire", "Broad", "S", "A"], ["bike hire", "Broad", "S", "B"], ["red bike", "Broad", "T", "C"]]
        found = self.codes(keywords=keywords, negatives=[["hire", "Broad", "S", "A", ""], ["red", "Broad", "", "", "L"], ["bikes", "Broad", "S", "", ""],
                                                         ["hire", "Broad", "T", "", ""]])
        self.assertEqual([f["items"] for f in found["A4"]], [["bike hire in S > A"], ["red bike in T > C"]])
        self.assertIn("does not say which campaigns", found["A4"][1]["sentence"])
        self.codes(keywords=keywords)
        self.assertTrue(self.missing("A4"))

    def test_a5_a6_a7(self):
        mixed = [["red shoes", "", "S", "A"], ["blue hats", "", "S", "A"], ["buy socks", "", "S", "A"], ["free gloves", "", "S", "A"], ["tallwick", "", "S", "A"]]
        found = self.codes("--brand", "Tallwick", keywords=mixed)
        self.assertEqual((len(found["A5"]), len(found["A6"]), len(found["A7"])), (1, 1, 1))
        self.assertEqual(found["A6"][0]["figures"], {"buy": 1, "other": 1})
        self.assertEqual(found["A7"][0]["items"], ["tallwick"])
        found = self.codes("--brand", "Tallwick", keywords=[["red bike", "", "S", "A"], ["blue bike", "", "S", "A"], ["old car", "", "S", "A"]])
        self.assertFalse({"A5", "A6", "A7"} & set(found))
        self.assertEqual((self.data["groups"][0]["theme"], self.data["groups"][0]["outside"]), (["bike"], ["old car"]))
        self.codes(keywords=mixed)
        self.assertTrue(self.missing("A7"))
        self.codes(terms=[["a", "", "", "", "", 1, 1, 1, 1]])
        self.assertTrue(self.missing("A5") and self.missing("A6"))

    def test_a8_a9(self):
        found = self.codes(keywords=[["red bike", "Broad", "S", "A"], ["Red  bike", "Exact", "S", "B"], ["bikes red", "Broad", "S", "A"]])
        self.assertEqual(found["A8"][0]["figures"], {"ad_groups": 2})
        self.assertEqual(found["A9"][0]["items"], ["red bike", "bikes red"])
        found = self.codes(keywords=[["red bike", "Broad", "S", "A"], ["red bike", "Exact", "S", "A"], ["bikes red", "Broad", "S", "B"]])
        self.assertFalse({"A8", "A9"} & set(found))
        self.codes(terms=[["a", "", "", "", "", 1, 1, 1, 1]])
        self.assertTrue(self.missing("A8") and self.missing("A9"))

    def test_a10_to_a13(self):
        good = ["S", "A", RSA, "Enabled", "Red Bikes", "", "Red Bike Shop", "New", "D1", "D2", "", URL]
        keywords = [["red bike", "Broad", "S", "A"]]
        found = self.codes(keywords=keywords, ads=[good, good])
        self.assertFalse({"A10", "A11", "A12", "A13"} & set(found))
        found = self.codes(keywords=keywords, ads=[["S", "A", RSA, "Enabled", "x" * 31, "", "Red Bikes", "", "D1", "D2", "", URL]])
        self.assertEqual((len(found["A10"]), len(found["A12"]), len(found["A13"])), (1, 1, 1))
        self.assertEqual(len(found["A12"][0]["items"]), 2)
        found = self.codes(keywords=keywords, ads=[good] * 4)
        self.assertEqual(found["A11"][0]["figures"], {"ads": 4})
        self.codes(keywords=keywords)
        self.assertTrue(all(map(self.missing, ("A10", "A11", "A12", "A13"))))

    def test_a14_to_a16(self):
        terms = [["red", "Exact match", "S", "A", "", 50, 1, 5, 5], ["blue", "Broad match", "S", "A", "", 30, 1, 5, 5]]
        found = self.codes(terms=terms, keywords=[["red", "", "S", "A", 100, 1, 20, 10], ["dear", "", "S", "A", 60, 1, 20, 0]])
        self.assertEqual(found["A14"][0]["figures"], {"clicks": 0.5, "cost": 0.25})
        self.assertEqual(found["A15"][0]["items"][0], "Exact match: 1 term, 50 clicks, cost 5.00, 5 conversions")
        self.assertEqual((found["A16"][0]["figures"]["count"], found["A16"][0]["figures"]["strong"]), (1, 1))
        found = self.codes(terms=terms, keywords=[["red", "", "S", "A", 100, 1, 20, 10]])
        self.assertNotIn("A16", found)
        self.codes(terms="Search term,Clicks\nred,5\n", keywords="Keyword,Campaign\nred,S\n")
        self.assertTrue(all(map(self.missing, ("A14", "A15", "A16"))))

    def test_a17_a18(self):
        terms = [["bike hire", "", "S", "A", "", 5, 1, 5, 0], ["red bike", "", "S", "A", "", 5, 1, 5, 5]]
        found = self.codes(terms=terms, negatives=[["hire", "", "S", "", ""]],
                           keywords=[["red, bike", "", "S", "A"], ["a b c d e f g h i j k", "", "S", "A"], ["b" * 81, "", "S", "A"]])
        self.assertEqual((len(found["A17"]), found["A18"][0]["figures"]), (3, {"count": 1, "clicks": 5, "cost": 5}))
        found = self.codes(terms=terms, negatives=[["cars", "", "S", "", ""]], keywords=[["red bike", "", "S", "A"]])
        self.assertFalse({"A17", "A18"} & set(found))
        self.codes(terms=terms)
        self.assertTrue(self.missing("A17") and self.missing("A18"))

    def test_list_mode(self):
        sheet = self.write("s.csv", "Keyword,Group\nred bike,City\nbikes red,City\nbuy a bike!,Shop\n")
        found = self.codes("--list", sheet)
        self.assertEqual({c: len(f) for c, f in found.items()}, {"L1": 1, "L2": 1, "L3": 1, "L4": 2})
        self.assertEqual(found["L3"][0]["figures"], {"buy": 1, "no intent word": 2})
        found = self.codes(phrases=["red bike", "blue car"])
        self.assertEqual(set(found), {"L3"})
        self.assertIn("no figure from an account", " ".join(self.text("02_found.md").split()))

    def test_planner_figures_beside_the_account(self):
        self.read(*self.files(keywords=[["Red Bike", "", "S", "A"], ["old bike", "", "S", "A"]],
                              planner="Keyword,Avg. monthly searches,Top of page bid (low range)\nred bike,1K - 10K,0.40\n"))
        rows = self.rows("account-keywords.csv")
        self.assertEqual([(r["searches_low"], r["searches_high"], r["bid_low"]) for r in rows], [("1000", "10000", "0.4"), ("", "", "")])
        self.assertIn("Never add these figures", self.text("02_found.md"))


# ---------------------------------------------------------------------------
# What `finalize` refuses
# ---------------------------------------------------------------------------

class Refusals(Folder):
    def setUp(self):
        super().setUp()
        self.read(*self.files(
            terms=[["electric bike", "", "S", "A", "", 100, 1, 50, 10], ["bike hire", "", "S", "A", "", 9, 1, 9, 0], ["x@y.test bike", "", "S", "A", "", 1, 1, 1, 0]],
            keywords=[["electric bike", "Broad", "S", "A"], ["city bike", "Broad", "S", "B"], ["city bike", "Broad", "T", "B"]],
            negatives=[["folding", "Broad", "S", "A", ""], ["cargo", "Broad", "S", "", ""], ["kids", "Broad", "", "", "L"], ["old", "Broad", "", "", ""]],
            phrases=["electric bike", "folding bike", "cargo bike", "kids bike", "old bike", "road bike"]),
            "--page", URL + "=" + self.write("page.txt", "From 1,299 pounds. 24/7 help."))

    def one(self, *parts, groups=None, **more):
        """A plan with one ad group, changed by `more`, is refused with these words."""
        err = self.problem(campaign("Search", *(groups or [group(**more)])))
        for part in parts:
            self.assertIn(part, err)
        return err

    def test_the_plain_plan_passes(self):
        self.finalize(campaign())

    def test_fingerprint_fields_and_types(self):
        self.assertIn("fingerprint", self.problem(campaign(), run={"fingerprint": "other"}))
        self.assertIn("the field budget is not known", self.problem(campaign(), budget=5))
        self.one("the field bid is not known", keywords=[{"text": "electric bike", "match": "broad", "bid": 1}])
        self.one("the field extra is not known", ads=[ad(extra=1)])
        self.one("theme must be text", theme=5)
        self.one("keep_account_ads must be true or false", keep_account_ads="yes")
        self.one("negatives must be a list", negatives={})
        self.one("must be an object", keywords=["electric bike"])
        self.one("pin must be a whole number", ads=[ad(headlines=[{"text": "A", "pin": True}, *lines("B", "C")])])
        self.assertIn("The plan: must be an object", self.wrong_file("[]"))
        self.assertIn("not valid JSON", self.wrong_file("{"))

    def wrong_file(self, text):
        with open(os.path.join(self.out, "03_plan.json"), "w", encoding="utf-8") as f:
            f.write(text)
        return self.refused("finalize", "--out", self.out)

    def test_structure(self):
        self.assertIn("The plan has no campaign", self.problem())
        self.assertIn("has no ad group", self.problem(campaign(ad_groups=[])))
        self.assertIn("campaign 1: has no name", self.problem(campaign("")))
        self.one("ad group 1: has no name", ad_group=" ")
        err = self.problem(campaign("One"), campaign("one ", group("B", [("road bike", "exact")]), why_separate="budget"))
        self.assertIn('2 campaigns are called "one"', err)
        self.assertIn('campaign "One": why_separate is empty', err)
        self.one('2 ad groups are called "bikes"', groups=[group(), group("BIKES", [("road bike", "exact")])])

    def test_from(self):
        self.assertIn('from names "Nope"', self.problem(campaign(**{"from": "Nope"})))
        self.one('from names "Nope"', "A", **{"from": "Nope"})
        self.one("stands in several campaigns", "S > B; T > B", **{"from": "B"})
        self.finalize(campaign("X", group(**{"from": "T > B"})))
        self.finalize(campaign("X", group(**{"from": "b"}), **{"from": "t"}))

    def test_from_in_list_mode(self):
        self.read(*self.files(phrases=["electric bike"]), "--force")
        self.assertEqual(self.problem(campaign("X", group(**{"from": "A"}), **{"from": "S"})).count("has no account files"), 2)

    def test_theme_and_keyword(self):
        self.one("theme is empty", theme="")
        self.one("has no keyword", keywords=[])

    def test_keywords(self):
        for text, match, words in (
                ("electric bike", "Phrase", "Write broad, phrase or exact"), ("", "broad", "the text is empty"), ("[electric bike]", "exact", "match syntax"),
                ('"electric bike"', "phrase", "match syntax"), ("+electric bike", "broad", "begins with +"), ("-electric bike", "broad", "begins with -"),
                ("electric, bike", "broad", "lists as invalid"), ("electric bike*", "broad", '"can only be added to negative keywords"'), ("[email] bike", "broad", "masked part"),
                ("solar bike", "broad", "stands in none")):
            self.one(words, 'ad group "Bikes"', keywords=[{"text": text, "match": match}])
        self.one("stands in none", keywords=[{"text": "solar bike", "match": "broad", "new": True}])
        self.one("stands there 2 times", keywords=[{"text": "electric bike", "match": "broad"}, {"text": "Electric  Bike", "match": "broad"}])
        self.one("stands in several ad groups", groups=[group(), group("Other")])
        self.finalize(campaign("X", group(keywords=[{"text": "solar bike", "match": "broad", "new": True, "why": "sold from May"}]),
                               group("Other", [("electric bike", "phrase"), ("electric bike", "exact")])))

    def test_negatives(self):
        for text, match, words in (("hire", "any", "Write broad"), ("", "broad", "the text is empty"), ("-hire", "broad", "begins with -"),
                                   ("hire, rent", "broad", "lists as invalid"), ("[number]", "broad", "masked part"), ("[hire]", "exact", "match syntax"),
                                   ("solar", "broad", "blocks no search term")):
            self.one(words, negatives=[{"text": text, "match": match}])
        self.one("more than once", negatives=[{"text": "hire", "match": "broad"}, {"text": "HIRE", "match": "broad"}])
        self.finalize(campaign("X", group(negatives=[{"text": "hire", "match": "broad"}, {"text": "hire", "match": "phrase"},
                                                     {"text": "solar*", "match": "broad", "why": "not sold"}])))

    def test_a_negative_that_blocks_a_keyword_in_its_level(self):
        other = group("Road", [("road bike", "exact")])
        bad, why = [{"text": "electric", "match": "broad", "why": "x"}], '"electric bike" in campaign "Search", ad group "Bikes"'
        self.one('negative "electric"', why, negatives=bad)
        self.assertIn(why, self.problem(campaign("Search", group(), other, negatives=bad)))
        self.assertIn(why, self.problem(campaign(), account_negatives=bad))
        self.finalize(campaign("Search", group(), {**other, "negatives": bad}))

    def test_too_many_negatives(self):
        # Words that block nothing, each with a reason, so only the number is wrong.
        many = [{"text": "z%d" % i, "match": "broad", "why": "x"} for i in range(cp.NEGATIVES_PER_CAMPAIGN_MAX + 1)]
        err = self.problem(campaign(negatives=many), account_negatives=many[:cp.ACCOUNT_NEGATIVES_MAX + 1])
        self.assertIn("10,001 negatives", err)
        self.assertIn("1,001 negatives", err)
        self.assertIn("2 problems", err)

    def test_negatives_of_the_account_that_stay(self):
        def plan(text, **more):
            return campaign("X", group(keywords=[{"text": text, "match": "broad"}], **more), **{"from": "S"})

        for text, number, more in (("folding bike", "n0001", {"from": "A"}), ("cargo bike", "n0002", {}), ("kids bike", "n0003", {}), ("old bike", "n0004", {})):
            err = self.problem(plan(text, **more))
            self.assertIn(number, err)
            self.assertIn("remove_negatives", err)
            self.finalize(plan(text, **more), remove_negatives=[{"id": number, "why": "sold now"}])
        self.finalize(plan("folding bike"))
        self.finalize(campaign("X", group(keywords=[{"text": "cargo bike", "match": "broad"}])))

    def test_remove_negatives(self):
        self.assertIn('"n0009" is no negative', self.problem(campaign(), remove_negatives=[{"id": "n0009", "why": "x"}]))
        self.assertIn("why is empty for n0001", self.problem(campaign(), remove_negatives=[{"id": "n0001", "why": ""}]))

    def test_ads(self):
        many = ["H%s" % c for c in "abcdefghijklmnop"]
        for made, words in (
                (ad("A", "B"), "2 headlines. Google takes 3 to 15"), (ad(*many), "16 headlines"), (ad(descriptions=("A",)), "1 description"),
                (ad(descriptions="ABCDE"), "5 descriptions"), (ad("A", "B", ""), "the line is empty"), (ad("A", "B", "x" * 31), "counts 31"),
                (ad("A", "B", "\u65e5" * 16), "counts 32"), (ad(descriptions=("A", "y" * 91)), "counts 91"), (ad(path1="z" * 16), "counts 16"),
                (ad("A", "B", "a "), "is the same as headline 1"), (ad(descriptions=("Go  now", "go now")), "is the same as description 1"),
                (ad("A", "B", "{LOCATION(City)}"), "code in curly brackets"), (ad("A", "B", "{KeyWord:}"), "without a default"),
                (ad("A", "B", "{keyword}"), "without a default"), (ad("A", "B", "{KeyWord:" + "x" * 31 + "}"), "counts 31"),
                (ad(final_url="tallwick.test"), "no address")):
            self.one(words, "ad 1", ads=[made])
        for kind, pin in (("headlines", 4), ("headlines", 0), ("descriptions", 3)):
            made = ad()
            made[kind][0]["pin"] = pin
            self.one(f"pin is {pin}", ads=[made])
        self.one("no final URL", final_url="")
        self.one("final_url nowhere is no address", final_url="nowhere", ads=[ad(final_url=URL)])
        self.one("has 4 ads", ads=[ad()] * 4)
        self.one("has no ad", ads=[])
        self.finalize(campaign("X", group(final_url="", ads=[ad(final_url=URL)])))

    def test_keep_account_ads(self):
        self.one("from is empty", keep_account_ads=True, ads=[])
        self.one("no enabled responsive search ad of S > A", keep_account_ads=True, ads=[], **{"from": "A"})

    def test_figures(self):
        self.finalize(campaign("X", group(ads=[ad("From 1299.00", "Help 24/7", "C", path1="1.299")])))
        self.assertEqual([r["figure_source"] for r in self.rows("ad-lines.csv") if r["figures"]], ["page.txt"] * 3)
        err = self.one("the figure 999", "page.txt", ads=[ad("From 999", "Save 20%", "{KeyWord:Top 5}")])
        self.assertEqual(err.count("was looked for in"), 3)
        self.one("has no source", "--claims", "--page", ads=[ad("From 1299", "B", "C", final_url="https://tallwick.test/other")])

    def test_all_problems_at_once(self):
        err = self.one("theme is empty", "stands in none", "counts 31", "the figure 8", theme="", keywords=[{"text": "solar", "match": "broad"}],
                       ads=[ad("x" * 31, "Only 8", "C")])
        self.assertIn("4 problems", err)
        self.assertIn("Nothing was written", err)


class HaltedKeywords(Folder):
    """Removed keywords are listed and used nowhere. Paused ones belong to the account and do not run."""
    HEAD = "Keyword,Match type,Campaign,Ad group,Keyword status,Clicks,Impr.,Cost,Conversions"

    def look(self, *rows, args=(), **files):
        path = self.write("k.csv", table(self.HEAD, *rows))
        self.data = self.read("--keywords", path, *self.files(**files), *args, *(["--force"] if os.path.exists(self.out) else []))
        return {f["code"] for f in self.data["findings"]}

    def test_removed_is_listed_and_left_out(self):
        rows = [["electric bikes", "Phrase", "S", "Bikes", "Enabled", 100, 1, 50, 10], ["electric bikes", "Phrase", "S", "Repairs", "Removed", 70, 1, 40, 0],
                ["bike repair", "Phrase", "S", "Repairs", "Enabled", 10, 1, 5, 1], ["old, bike hire", "Broad", "S", "Repairs", "Campaign REMOVED", 9, 1, 9, 0]]
        codes = self.look(*rows, terms=[["old bike hire", "", "S", "Repairs", "", 10, 1, 5, 2]], negatives=[["hire", "Broad", "S", "", ""]])
        self.assertFalse({"A4", "A6", "A8", "A16", "A17"} & codes)
        self.assertEqual([(r["id"], r["status"], r["waste"]) for r in self.rows("account-keywords.csv")],
                         [("k0001", "Enabled", ""), ("k0002", "Removed", ""), ("k0003", "Enabled", ""), ("k0004", "Campaign REMOVED", "")])
        group_ = next(g for g in self.data["groups"] if g["ad_group"] == "Repairs")
        self.assertEqual((group_["keywords"], group_["paused"], group_["figures"]["clicks"]["sum"], group_["theme"]), (1, 0, 10, ["bike", "repair"]))
        self.assertEqual((self.data["terms"][0]["is_keyword"], self.data["keyword_rate"]["clicks"]), (False, 110))
        self.assertIn("2 removed keywords left out", self.text("02_found.md"))
        self.assertIn("Removed keywords are not in the figures", self.text("02_found.md"))

    def test_removed_is_nothing_to_the_plan(self):
        self.look(["red bike", "Phrase", "S", "A", "Removed", 5, 1, 5, 5], ["blue bike", "Phrase", "S", "A", "", 5, 1, 5, 5])
        self.assertIn("holds it as removed", self.problem(campaign("S", group("A", [("red bike", "phrase")]))))
        self.finalize(campaign("S", group("A", [("blue bike", "phrase"), {"text": "red bike", "match": "phrase", "new": True, "why": "back"}],
                                          **{"from": "A"}), **{"from": "S"}))
        self.assertEqual([(r["state"], r["seen_in"], r["clicks"]) for r in self.rows("keywords.csv")], [("kept", "account", "5"), ("new", "new", "")])
        self.assertEqual([r["item"] for r in self.rows("changes.csv")], ["blue bike"])

    def test_removed_in_one_file_and_there_in_another(self):
        self.look(["red bike", "Phrase", "S", "A", "Removed", 5, 1, 5, 5],
                  args=["--editor", self.write("e.csv", "Campaign,Ad group,Keyword,Type,Status\nS,A,red bike,Phrase,Enabled\n")])
        self.assertEqual((len(self.data["keywords"]), len(self.data["removed_keywords"])), (1, 1))

    def test_only_removed_keywords(self):
        self.look(["red bike", "Phrase", "S", "A", "Removed", 5, 1, 5, 5])
        self.assertFalse(any("Ad group column" in line for line in self.data["not_looked_at"]))

    def test_paused_is_silent_in_the_findings_on_running_keywords(self):
        run = [["e-bike repair", "Phrase", "S", "Repairs", "Enabled", 100, 1, 50, 10]]
        off = [["e-bike repairs", "Phrase", "S", "Repairs"], ["buy tallwick bike", "Phrase", "S", "Repairs"], ["free bike?", "Phrase", "S", "Repairs"],
               ["e-bike repair", "Phrase", "S", "Other"]]
        more = {"negatives": [["repairs", "Broad", "S", "", ""]], "args": ["--brand", "Tallwick"],
                "ads": [["S", "Repairs", RSA, "Enabled", "Free Bike", "", "Two", "Three", "D1", "D2", "", URL]]}
        watched = {"A4", "A6", "A7", "A8", "A9", "A16", "A17"}
        self.assertEqual(self.look(*run, *([*k, "Enabled", 90, 1, 30, 0] for k in off), **more) & watched, watched)
        self.assertFalse(self.look(*run, *([*k, "Paused", 90, 1, 30, 0] for k in off), **more) & watched)
        g = next(g for g in self.data["groups"] if g["ad_group"] == "Repairs")
        self.assertEqual((g["keywords"], g["paused"], g["theme"], g["buckets"], g["brand"]), (1, 3, ["bike", "e", "repair"], {"no intent word": 1}, 0))
        self.assertIn("Keywords that run: 1 (1 phrase; 0 with a brand word, 1 without), paused: 3", self.text("02_found.md"))
        self.assertIn("Keywords that run: 0, paused: 1", self.text("02_found.md"))
        self.assertIn("4 paused keywords", self.text("02_found.md"))

    def test_paused_and_a5_and_a13(self):
        words = [["red shoes", "", "S", "A"], ["blue hats", "", "S", "A"], ["old gloves", "", "S", "A"]]
        ads = [["S", "A", RSA, "Enabled", "One", "", "Two", "Three", "D1", "D2", "", URL]]
        self.assertLessEqual({"A5", "A13"}, self.look(*([*k, "Enabled"] for k in words), ads=ads))
        self.assertFalse({"A5", "A13"} & self.look(*([*k, "Ad group paused"] for k in words), ads=ads))

    def test_paused_belongs_to_the_account(self):
        self.look(["red bike", "Phrase", "S", "A", "Paused", 5, 1, 5, 5], ["blue bike", "Phrase", "S", "A", "Paused", 5, 1, 5, 0],
                  ["green bike", "Phrase", "S", "B", "Paused", 5, 1, 5, 0], ["old bike", "Phrase", "S", "A", "Paused", 5, 1, 5, 2],
                  ["new bike", "Phrase", "S", "A", "Enabled", 5, 1, 5, 2], terms=[["red bike", "", "S", "A", "", 5, 1, 5, 5]])
        self.assertTrue(self.data["terms"][0]["is_keyword"])
        plan = self.finalize(campaign("S", group("A", [("red bike", "phrase"), ("blue bike", "exact"), ("green bike", "phrase"), ("new bike", "phrase")],
                                                 **{"from": "A"}), **{"from": "S"}))
        self.assertEqual([(r["item"], r["status"], r["change"]) for r in self.changes("keyword")],
                         [("red bike", "paused", "kept"), ("blue bike", "paused", "match changed"), ("green bike", "paused", "moved"),
                          ("old bike", "paused", "not in the plan"), ("new bike", "", "kept")])
        line = next(c for c in plan["cautions"] if "enabled by hand" in c)
        for words in ('`"red bike"` in S > A (kept, paused in S > A)', "`[blue bike]` in S > A (match changed", "(moved, paused in S > B)"):
            self.assertIn(words, line)
        self.assertNotIn("new bike", line)


class AddedTo(Folder):
    """A negatives table that names the place in one column, beside the level."""
    KEYWORDS = "Keyword,Match type,Campaign,Ad group\n"

    def look(self, keywords, negatives, header="Negative keyword,Added to,Level", *args):
        self.data = self.read("--keywords", self.write("k.csv", self.KEYWORDS + keywords), "--negatives",
                              self.write("n.csv", header + "\n" + negatives), *args, *(["--force"] if os.path.exists(self.out) else []))
        return [(n["text"], n["level"], n["campaign"], n["ad_group"], n["list"]) for n in self.data["negatives"]]

    def overlaps(self):
        return [(f["figures"]["negative"], f["items"]) for f in self.data["findings"] if f["code"] == "A4"]

    def test_each_level(self):
        found = self.look("electric bike shop,Broad,Search - Bikes,Electric bikes\nelectric bike hire,Broad,Search - Bikes,Hire\n",
                          'hire,Search - Bikes,Campaign\n"""bike shop""",Electric bikes,Ad group\nfree,Shared exclusions,Negative keyword list\nx,Other list,\n')
        self.assertEqual(found, [("hire", "campaign", "Search - Bikes", "", ""), ("bike shop", "ad group", "Search - Bikes", "Electric bikes", ""),
                                 ("free", "list", "", "", "Shared exclusions"), ("x", "list", "", "", "Other list")])
        self.assertEqual(self.overlaps(), [("n0001", ["electric bike hire in Search - Bikes > Hire"]),
                                           ("n0002", ["electric bike shop in Search - Bikes > Electric bikes"])])

    def test_an_ad_group_name_in_several_campaigns(self):
        found = self.look("red bike,Broad,S,Bikes\nred bike hire,Broad,T,Bikes\nred car,Broad,T,Cars\n", "red,Bikes,Ad group\n")
        self.assertEqual(found, [("red", "ad group", "", "Bikes", "")])
        self.assertEqual(self.overlaps(), [("n0001", ["red bike in S > Bikes", "red bike hire in T > Bikes"])])
        self.assertIn("Each is held against all of these ad groups: n0001 red in S > Bikes and T > Bikes.", self.text("02_found.md"))
        self.assertEqual([(g["campaign"], g["negatives"]) for g in self.data["groups"]], [("S", ["red"]), ("T", ["red"]), ("T", [])])
        self.assertIn("Write one of: S > Bikes; T > Bikes.", self.problem(campaign("X", group(keywords=[("red car", "broad")], **{"from": "Bikes"}))))

    def test_an_ad_group_no_file_names(self):
        self.look("red bike,Broad,S,Bikes\n", "red,Gone,Ad group\n")
        self.assertEqual(self.overlaps(), [])
        self.assertIn("whose ad group no other file names, so nothing was held against them: n0001 red in Gone.", self.text("02_found.md"))

    def test_the_campaign_comes_from_any_file(self):
        editor = self.write("e.csv", "Campaign,Ad group,Keyword,Type\nS,Empty,,\n")
        self.assertEqual(self.look("a,Broad,S,A\n", "red,Empty,Ad group\n", "Negative keyword,Added to,Level", "--editor", editor)[0][2], "S")
        terms = self.files(terms=[["b", "", "U", "Terms", "", 1, 1, 1, 0]])
        self.assertEqual(self.look("a,Broad,S,A\n", "red,Terms,Ad group\n", "Negative keyword,Added to,Level", *terms)[0][2], "U")

    def test_the_other_columns_win(self):
        found = self.look("a,Broad,S,A\n", "red,Elsewhere,Campaign,S,\nblue,Elsewhere,Ad group,S,A\ngreen,A,Ad group,S,\n",
                          "Negative keyword,Added to,Level,Campaign,Ad group")
        self.assertEqual([n[1:4] for n in found], [("campaign", "S", ""), ("ad group", "S", "A"), ("ad group", "S", "A")])


class FiguresFromClaims(Folder):
    def test_claims_and_html(self):
        page, claims = self.write("p.html", "<p>From <b>&pound;1,299</b></p><script>500</script>"), self.write("c.txt", "We serve 40 towns.")
        self.read(*self.files(phrases=["electric bike"]), "--page", URL + "/=" + page, "--claims", claims)
        self.finalize(campaign("X", group(ads=[ad("From \u00a31299", "In 40 Towns", "C")])))
        self.assertEqual([r["figure_source"] for r in self.rows("ad-lines.csv")][:2], ["p.html", "c.txt"])
        self.assertIn("p.html and c.txt", self.problem(campaign("X", group(ads=[ad("500 bikes", "B", "C")]))))

    def test_numbers_in_text(self):
        for text, values in (("24/7", [24, 7]), ("1,299 or 1299.00", [1299, 1299]), ("12.12.2026", [12, 12, 2026]), ("1\u00a0299 kr", [1299]),
                             ("2 for 1", [2, 1]), ("none", []), ("4.5/5", [4.5, 5])):
            self.assertEqual([v for _, v in cp.numbers_in(text)], values, text)


# ---------------------------------------------------------------------------
# What `finalize` works out
# ---------------------------------------------------------------------------

class WorkedOut(Folder):
    def account(self, *more):
        self.read(*self.files(
            terms=[["red bike", "", "S", "A", "red", 100, 1, 50, 10], ["bike hire", "", "S", "A", "red", 60, 1, 30, 0], ["bike hire", "", "S", "B", "red", 40, 1, 20, 0],
                   ["car hire", "", "T", "C", "red", 5, 1, 9, 0], ["cargo bike", "", "S", "A", "red", 10, 1, 5, 3]],
            keywords=[["red bike", "Broad", "S", "A", 100, 1, 50, 10, 7], ["blue bike", "Broad", "S", "A", 20, 1, 8, 2], ["green bike", "Exact", "S", "B", 30, 1, 9, 1],
                      ["lost bike", "Exact", "S", "B", 3, 1, 9, 4]],
            negatives=[["hire", "Broad", "S", "A", ""], ["free", "Broad", "", "", "L"]],
            ads=[["S", "A", RSA, "Enabled", "Red Bike Shop", "1", "Two", "Three", "Built well", "Try one", "bikes", URL], ["S", "A", RSA, "Paused", "Old"]],
            planner="Keyword,Avg. monthly searches,Top of page bid (low range),Top of page bid (high range),Currency\n"
                    "red bike,100 - 1000,0.40,1.00,GBP\nblue bike,500,0.20,2.00,GBP\n"), *more)

    def plan(self):
        return campaign("Search", group("Red", [("red bike", "broad"), ("blue bike", "exact"), ("green bike", "exact"), ("cargo bike", "exact")],
                                        negatives=[{"text": "hire", "match": "broad"}], **{"from": "A"}),
                        negatives=[{"text": "bike hire", "match": "exact"}], **{"from": "S"})

    def test_states_and_figures_of_keywords(self):
        self.account()
        self.finalize(self.plan())
        rows = self.rows("keywords.csv")
        self.assertEqual([r["state"] for r in rows], ["kept", "match changed", "moved", "new"])
        self.assertEqual([r["seen_in"] for r in rows], ["account; search term; planner", "account; planner", "account", "search term"])
        self.assertEqual((rows[0]["clicks"], rows[0]["quality_score"], rows[0]["searches_low"], rows[0]["searches_high"], rows[0]["bid_high"]), ("100", "7", "100", "1000", "1"))
        self.assertEqual((rows[3]["clicks"], rows[3]["as_typed"]), ("", "[cargo bike]"))
        self.assertEqual([r["change"] for r in self.changes("keyword")], ["kept", "match changed", "moved", "not in the plan"])

    def test_a_second_match_type_is_new(self):
        self.account()
        self.finalize(campaign("X", group("Red", [("red bike", "broad"), ("red bike", "exact")], **{"from": "A"}), **{"from": "S"}))
        self.assertEqual([(r["state"], r["clicks"]) for r in self.rows("keywords.csv")], [("kept", "100"), ("new", "")])

    def test_a_move_can_change_the_match_type_too(self):
        self.account()
        self.finalize(campaign("X", group("Green", [("green bike", "phrase")], **{"from": "A"}), **{"from": "S"}))
        self.assertEqual([(r["state"], r["clicks"]) for r in self.rows("keywords.csv")], [("moved", "30")])
        self.assertEqual([r["to_match"] for r in self.rows("changes.csv") if r["change"] == "moved"], ["phrase"])

    def test_what_a_negative_blocks_at_each_level(self):
        self.account()
        plan = self.finalize(self.plan(), account_negatives=[{"text": "hire", "match": "phrase"}])
        rows = {(r["level"], r["negative"]): r for r in self.rows("negatives.csv")}
        for place, terms, clicks, cost in ((("ad group", "hire"), "1", "60", "30"), (("campaign", "bike hire"), "2", "100", "50"), (("account", "hire"), "3", "105", "59")):
            self.assertEqual((rows[place]["blocks_terms"], rows[place]["blocked_clicks"], rows[place]["blocked_cost"]), (terms, clicks, cost), place)
        self.assertEqual((rows["ad group", "hire"]["in_account"], rows["campaign", "bike hire"]["in_account"]), ("yes", "no"))
        self.assertEqual(rows["account", "hire"]["examples"], "bike hire; bike hire; car hire")
        self.assertEqual(plan["waste"], {"cost": 59, "blocked_by_plan": 59})
        self.assertIn("no forecast", self.text("04_plan.md"))

    def test_waste_is_counted_once(self):
        self.account()
        self.assertEqual(self.finalize(self.plan())["waste"], {"cost": 59, "blocked_by_plan": 50})

    def test_a_new_ad_group_is_held_against_every_term(self):
        self.account()
        self.finalize(campaign("New", group("Red", [("red bike", "exact")], negatives=[{"text": "hire", "match": "broad"}])))
        self.assertEqual(self.rows("negatives.csv")[0]["blocks_terms"], "3")
        self.assertIn("held against every term of the file", self.text("04_plan.md"))

    def test_ad_group_figures(self):
        self.account()
        self.finalize(self.plan())
        g = self.rows("ad-groups.csv")[0]
        self.assertEqual((g["keywords"], g["exact"], g["seen_in_account"], g["seen_in_search_terms"], g["clicks"], g["conversions"]), ("4", "3", "3", "2", "130", "11"))
        self.assertEqual((g["lowest_bid_low"], g["highest_bid_high"], g["highest_searches_high"], g["highest_searches_keyword"]), ("0.2", "2", "1000", "red bike"))

    def test_kept_ads(self):
        self.account()
        self.finalize(campaign("X", group("Red", [("red bike", "broad")], ads=[], keep_account_ads=True, final_url="", **{"from": "A"}), **{"from": "S"}))
        rows = self.rows("ad-lines.csv")
        self.assertEqual({r["from_account"] for r in rows}, {"yes"})
        self.assertEqual([(r["kind"], r["pin"]) for r in rows][0], ("headline", "1"))
        self.assertEqual(len(rows), 6)
        self.assertEqual({r["Headline 1"] for r in self.rows("editor-import.csv")}, {""})
        self.assertNotIn("Headline 1 position", self.rows("editor-import.csv")[0])
        text = self.text("04_plan.md")
        self.assertIn("The 1 ad kept from the account is not in the import file. It is in the account already.", text)
        self.assertIn("S > A is X > Red in the plan. Rename them in the account before you import", text)

    def test_how_to_put_it_in(self):
        self.account()
        self.finalize(self.plan())
        text = self.text("04_plan.md")
        self.assertIn("A keyword that moves stays in its old ad group, and a keyword whose match type changes stays there with its old match type", text)
        self.assertNotIn("kept from the account is not in the import file", text)
        self.assertIn("Look at every row among the proposed changes in the account, not only at the negatives.", text)
        self.assertIn("pause the keywords, the ads and the ad groups that are not in the plan", text)
        plan = self.plan()
        plan["ad_groups"][0].update(keep_account_ads=True)
        self.finalize(plan)
        self.assertEqual([r["Headline 1"] for r in self.rows("editor-import.csv") if r["Headline 1"]], ["Electric Bike Shop"])

    def test_the_caution_on_broad_match_names_the_keywords(self):
        self.account()
        line = next(c for c in self.finalize(self.plan())["cautions"] if "Smart Bidding" in c)
        self.assertTrue(line.startswith("1 broad match keyword in the plan: `red bike` in Search > Red. Google's page says"), line)

    def test_cautions(self):
        self.account()
        plan = self.plan()
        plan["ad_groups"][0]["negatives"] = [{"text": "cars", "match": "broad", "why": "not sold"}, {"text": "red", "match": "exact", "why": "x"}]
        plan["ad_groups"][0]["keywords"] = [{"text": "red bike", "match": "broad"}, {"text": "solar bike", "match": "broad", "new": True, "why": "soon"},
                                            {"text": "a b c d e f g h i j k", "match": "exact", "new": True, "why": "long"}]
        plan["ad_groups"][0]["ads"] = [ad("One", "{KeyWord:Bikes}", "-Three", final_url="https://tallwick.test/new")]
        plan["negatives"] = [{"text": "cargo", "match": "broad"}]
        text = "\n".join(self.finalize(plan)["cautions"])
        for words in ("in no file: `solar bike` (soon)", "rest only on their `why`", "blocks search terms with conversions: cargo bike (3)",
                      "with conversions that the plan leaves out: `blue bike`", "fewer than 2 ads", "no headline holds every word",
                      "Final URLs that are in no file", "page was not saved", "{KeyWord:Bikes} (counted 5)", "Smart Bidding with broad match",
                      "11 words", "strong sign of waste that no negative of the plan blocks: bike hire (30.00)", "does not take as a keyword: cargo bike",
                      "applied through a list", "apostrophe"):
            self.assertIn(words, text)
        self.assertTrue(self.text("04_plan.md").index("Check before you use it") < self.text("04_plan.md").index("## Campaign"))

    def test_few_cautions_for_a_careful_plan(self):
        self.account("--page", URL + "=" + self.write("p.txt", "Bikes"))
        plan = campaign("X", group("Red", [("red bike", "exact"), ("cargo bike", "exact"), ("blue bike", "exact"), ("green bike", "exact"), ("lost bike", "exact")],
                                   negatives=[{"text": "hire", "match": "broad"}], ads=[ad("Red Bike Shop", "B", "C"), ad("Red Bike Sale", "B", "C")], **{"from": "A"}),
                        negatives=[{"text": "bike hire", "match": "exact"}], **{"from": "S"})
        self.assertEqual(len(self.finalize(plan)["cautions"]), 1)      # the negative from a list stays

    def test_list_mode_has_no_figure(self):
        self.read(*self.files(phrases=["electric bike"]))
        plan = self.finalize(campaign("X", group(negatives=[{"text": "hire", "match": "broad", "why": "only sells"}])))
        self.assertTrue(any("holds no figure" in c for c in plan["cautions"]))
        row = self.rows("keywords.csv")[0]
        self.assertEqual((row["state"], row["clicks"], row["searches_low"], row["seen_in"]), ("", "", "", "list"))
        self.assertEqual(self.rows("negatives.csv")[0]["blocks_terms"], "")
        self.assertFalse(os.path.exists(os.path.join(self.out, "changes.csv")))


class OldAds(Folder):
    """Ads and ad groups of the account that the plan does not keep."""

    def account(self, enabled=2, **more):
        self.read(*self.files(keywords=[["red bike", "Phrase", "S", "A", 5, 1, 5, 1], ["old bike", "Phrase", "S", "B", 5, 1, 5, 0]],
                              ads=[["S", "A", RSA, "Enabled", f"Red Bike {'XYZ'[n]}", "", "Two", "Three", "Built well", "Try one", "", URL] for n in range(enabled)]
                              + [["S", "A", RSA, "Paused", "Asleep"], ["S", "B", RSA, "Enabled", "Old Bike"],
                                 ["S", "A", "Expanded text ad", "Enabled", "Text"]], **more))

    def plan(self, ads, **more):
        return campaign("S", group("A", [("red bike", "phrase")], ads=[ad(f"Red Bike Shop {'abc'[n]}", "B", "C") for n in range(ads)],
                                   **{"from": "A"}, **more), **{"from": "S"})

    def test_rows_and_lines(self):
        self.account()
        summary = self.finalize(self.plan(1))
        self.assertEqual([(r["ad_group"], r["item"], r["change"], r["to_ad_group"]) for r in self.changes("ad")],
                         [("A", "Red Bike X", "not in the plan", ""), ("A", "Red Bike Y", "not in the plan", ""),
                          ("B", "Old Bike", "not in the plan", "")])
        self.assertEqual([(r["campaign"], r["item"], r["change"], r["why"]) for r in self.changes("ad group")],
                         [("S", "B", "not in the plan", "keywords that run: 1, paused: 0; enabled responsive search ads: 1")])
        self.assertEqual(summary["changes"], {"kept": 1, "not in the plan": 1})        # keywords only, as before
        text = self.text("04_plan.md")
        for words in ("Enabled responsive search ads of the account: kept 0, not in the plan 3.", "| a001 | S > A | Red Bike X |",
                      "- Ad groups to pause, because no ad group of the plan continues them: S > B.",
                      "into the same ad group: a001 in S > A; a002 in S > A; a004 in S > B.",
                      "Ad groups of the account that no ad group of the plan continues.", "| S > B | keywords that run: 1"):
            self.assertIn(words, text)
        for name in ("02_found.md", "04_plan.md"):
            self.assertIn("Expanded text ad (1). They stay in the account untouched", self.text(name))
            self.assertIn("since 30 June 2022, and they still serve", self.text(name))

    def test_kept_ads_are_kept(self):
        self.account()
        self.finalize(self.plan(1, keep_account_ads=True))
        self.assertEqual([(r["change"], r["to_ad_group"]) for r in self.changes("ad")], [("kept", "A"), ("kept", "A"), ("not in the plan", "")])
        self.assertIn("kept 2, not in the plan 1.", self.text("04_plan.md"))

    def test_more_than_three_until_the_old_ones_are_paused(self):
        self.account()
        self.assertFalse([c for c in self.finalize(self.plan(1))["cautions"] if "old ones" in c])      # 1 and 2 are 3
        self.assertIn("pause the old ones first: S > A (2 new and 2 enabled in the account, 4 in all).",
                      self.caution(self.finalize(self.plan(2)), "old ones"))

    def test_without_an_ads_file(self):
        self.read(*self.files(keywords=[["red bike", "Phrase", "S", "A"], ["old bike", "Phrase", "S", "B"]]))
        self.finalize(self.plan(1))
        self.assertEqual(self.changes("ad"), [])
        self.assertIn("no ads file was given", self.changes("ad group")[0]["why"])
        self.assertIn("Every old ad goes on running", self.text("04_plan.md"))

    def test_an_ad_group_named_without_its_campaign_is_no_second_one(self):
        terms = self.write("t.csv", "Search term,Ad group,Clicks\nred bike,A,5\nblue bike,Z,5\n")
        self.read("--search-terms", terms, *self.files(keywords=[["red bike", "Phrase", "S", "A"]]))
        self.finalize(self.plan(1))
        self.assertEqual([r["item"] for r in self.changes("ad group")], ["Z"])
        self.assertIn("may be gone already", self.changes("ad group")[0]["why"])

    def test_a_new_ad_group_with_the_name_of_an_old_one(self):
        self.account()
        self.finalize(campaign("S", group("a", [("red bike", "phrase")]), **{"from": "S"}))
        self.assertEqual(["without `from`" in r["why"] for r in self.changes("ad group")], [True, False])

    def test_pins_that_do_not_put_a_text_into_every_ad(self):
        self.account()
        plan = self.plan(1)
        one = plan["ad_groups"][0]["ads"][0]
        for n, pin in enumerate((1, 2, 3)):
            one["headlines"][n]["pin"] = pin
        for n, pin in enumerate((1, 2)):
            one["descriptions"][n]["pin"] = pin
        self.finalize(plan)
        told = [line for line in self.text("04_plan.md").splitlines() if "a text pinned here" in line]
        self.assertEqual([line.split(" | ")[0] for line in told], ["| headline 3", "| description 2"])
        self.assertIn('| 3. Google says a text pinned here is "not guaranteed to show in every ad" |', told[0])
        self.assertEqual([r["pin"] for r in self.rows("ad-lines.csv")], ["1", "2", "3", "1", "2"])


class Cautions(Folder):
    """What a caution has to name."""

    def test_a_negative_with_its_place_and_the_place_of_the_search(self):
        self.read(*self.files(terms=[["tallwick", "", "S", "A", "red bike", 9, 1, 5, 4], ["tallwick", "", "S", "B", "", 9, 1, 5, 2]],
                              keywords=[["red bike", "Phrase", "S", "A"], ["old bike", "Phrase", "S", "B"]]))
        no = [{"text": "tallwick", "match": "broad"}]
        plan = self.finalize(campaign("S", group("A", [("red bike", "phrase")], negatives=no, **{"from": "A"}),
                                      group("B", [("old bike", "phrase")], negatives=no, **{"from": "B"}),
                                      group("Name", [("tallwick", "exact")]), **{"from": "S"}))
        found = [c for c in plan["cautions"] if c.startswith("The negative")]
        self.assertEqual(found, [f"The negative `tallwick` (ad group level, S > {g}) blocks search terms with conversions: tallwick ({n}, and it "
                                 "is a keyword of the plan in S > Name, so the search still has a place)." for g, n in (("A", 4), ("B", 2))])
        self.assertEqual(len(set(plan["cautions"])), len(plan["cautions"]))
        plan = self.finalize(campaign("S", group("A", [("red bike", "phrase")], **{"from": "A"}), negatives=no, **{"from": "S"}),
                             account_negatives=no)
        self.assertIn("The negative `tallwick` (campaign level, S) blocks search terms with conversions: tallwick (4); tallwick (2).", plan["cautions"])
        self.assertIn("The negative `tallwick` (account level) blocks search terms with conversions: tallwick (4); tallwick (2).", plan["cautions"])

    def test_a_long_list_says_where_the_rest_is(self):
        self.read(*self.files(terms=[["red bike", "", "S", "A", "", 9, 1, 5, 4]]))
        no = [{"text": f"word{n}", "match": "broad", "why": "x"} for n in range(12)]
        plan = campaign("S", group("A", [("red bike", "phrase")], negatives=no))
        self.assertTrue(self.caution(self.finalize(plan), "rest only on").endswith("; and 2 more. All of them: negatives.csv, where blocks_terms is 0."))
        plan["ad_groups"][0]["negatives"] = no[:10]
        self.assertTrue(self.caution(self.finalize(plan), "rest only on").endswith("; `word9`."))

    def test_a_negative_of_a_list_that_is_taken_out(self):
        self.read(*self.files(keywords=[["red bike", "Phrase", "S", "A"]], negatives=[["free", "Broad", "", "", "Shared"], ["hire", "Broad", "S", "", ""]]))
        plan = campaign("S", group("A", [("red bike", "phrase")], **{"from": "A"}), **{"from": "S"})
        summary = self.finalize(plan, remove_negatives=[{"id": "n0001", "why": "x"}, {"id": "n0002", "why": "x"}])
        line = self.caution(summary, "This changes every campaign the list is applied to")
        self.assertTrue(line.endswith("Look the list up in the account first: `free` (n0001, list Shared)."), line)
        summary = self.finalize(plan, remove_negatives=[{"id": "n0002", "why": "x"}])
        self.assertFalse([c for c in summary["cautions"] if "This changes every campaign" in c])

    def test_the_keyword_that_caught_a_converting_search(self):
        caught = (("one", '"red bike"'), ("two", "blue bike"), ("three", "[green bike]"), ("four", "old bike"), ("five", ""), ("six", "gone bike"))
        self.read(*self.files(terms=[[f"{n} wheels", "", "S", "B" if n == "three" else "A", k, 9, 1, 5, 2] for n, k in caught],
                              keywords=[["red bike", "Phrase", "S", "A"], ["red bike", "Exact", "S", "A"], ["blue bike", "Broad", "S", "A"],
                                        ["green bike", "Exact", "S", "B"], ["old bike", "Phrase", "S", "A"]]))
        line = self.caution(self.finalize(campaign("S", group("A", [("red bike", "phrase"), ("blue bike", "exact"), ("green bike", "exact")],
                                                              **{"from": "A"}), **{"from": "S"})), "does not take as a keyword")
        for words in ('one wheels (2 conversions, caught by `"red bike"`, which the plan keeps)', "caught by `blue bike`, which the plan keeps as exact match)",
                      "caught by `[green bike]`, which the plan moves to S > A)", "caught by `old bike`, which the plan does not keep)",
                      "five wheels (2 conversions, the file does not name the keyword that caught it)", "caught by `gone bike`, which the plan does not hold)"):
            self.assertIn(words, line)


class Named(Folder):
    """Rows and cells that could not be used are named."""

    def test_row_column_and_text(self):
        text = "Search terms report\n\nSearch term,Clicks,Cost\nred bike,n/a,5\n,3,2\n\nblue bike,3,1.2K\nTotal,6,7\n"
        data = self.read("--search-terms", self.write("t.csv", text))
        self.assertEqual(data["files"][0]["lost_rows"], [{"row": 5, "column": "Search term", "text": ""}])
        self.assertEqual(data["files"][0]["lost_cells"], [{"row": 4, "column": "Clicks", "text": "n/a"}, {"row": 7, "column": "Cost", "text": "1.2K"}])
        found = self.text("02_found.md")
        self.assertIn('Rows not usable: 1. Row 5, column "Search term": empty.', found)
        self.assertIn('They are unknown, not zero. Row 4, column "Clicks": "n/a"; row 7, column "Cost": "1.2K".', found)

    def test_ten_of_many(self):
        data = self.read("--search-terms", self.write("t.csv", "Search term,Clicks\n" + "red bike,x\n" * 12))
        self.assertEqual((data["files"][0]["cells_not_read"], len(data["files"][0]["lost_cells"])), (12, 10))
        self.assertIn('The first 10: row 2, column "Clicks": "x"', self.text("02_found.md"))

    def test_other_files(self):
        planner = "Keyword,Avg. monthly searches\nred bike,lots\n"
        ads = self.write("a.csv", "Campaign,Ad group,Headline 1\nS,A,\n")
        self.read(*self.files(phrases=["red bike", "", "..."], planner=planner), "--ads", ads)
        found = self.text("02_found.md")
        for words in ('Row 2, column "Avg. monthly searches": "lots"', 'Row 3, column "phrase": "..."', 'Row 2, column "Headline 1": empty'):
            self.assertIn(words, found)

    def test_an_address_in_such_a_cell_is_masked(self):
        self.read("--search-terms", self.write("t.csv", "Search term,Clicks\nred bike,someone@tallwick.test\n"))
        self.assertNotIn("someone@", self.text("02_found.md") + self.text("01_read.json"))


class Money(Folder):
    def test_two_decimals_in_every_sentence(self):
        self.read(*self.files(terms=[["red bike", "", "S", "A", "", 100, 1, 285, 10], ["hire", "", "S", "A", "", 9, 1, 15, 0]],
                              keywords=[["red bike", "Phrase", "S", "A", 200, 1, 600, 10]]))
        found = self.text("02_found.md")
        self.assertIn("of the cost (300.00 of 600.00)", found)
        self.assertIn("clicks 200 (from 1 row), cost 600.00 (from 1 row)", found)
        self.finalize(campaign("S", group("A", [("red bike", "phrase")], negatives=[{"text": "hire", "match": "broad"}], **{"from": "A"}), **{"from": "S"}))
        again = os.path.join(self.dir, "again")
        self.read(*self.files(terms=[["hire", "", "S", "A", "", 9, 1, 12, 0]], keywords=[["red bike", "Phrase", "S", "A", 95, 1, 285, 8]]),
                  "--previous", self.out, out=again)
        rows = {(r["kind"], r["item"]): r for r in self.rows("since-last.csv", again)}
        self.assertEqual(rows["keyword", '"red bike"']["figures"], "clicks 95, cost 285.00, conversions 8")
        self.assertEqual(rows["blocked term", "hire"]["figures"], "clicks 9, cost 12.00, conversions 0")
        total = rows["total", "search terms file, cost"]
        self.assertEqual((total["then"], total["now"]), ("300.00", "12.00"))
        for text in (found, self.text("02_found.md", again), self.text("04_plan.md")):
            self.assertNotRegex(text, r"cost \d[\d,]*(?![\d.,])")


class Written(Folder):
    def test_mark_and_apostrophe(self):
        self.read("--search-terms", self.write("t.csv", "Search term,Clicks\n=1+1 bike,3\n@home,2\n"))
        with open(os.path.join(self.out, "search-terms.csv"), "rb") as f:
            self.assertTrue(f.read().startswith(b"\xef\xbb\xbf"))
        self.assertEqual([r["search_term"] for r in self.rows("search-terms.csv")], ["'=1+1 bike", "'@home"])

    def test_editor_import(self):
        self.read(*self.files(phrases=["electric bike", "road bike"]))
        plan = campaign("X", group("A", [("electric bike", "phrase"), ("road bike", "broad")], negatives=[{"text": "hire", "match": "exact", "why": "x"}]),
                        negatives=[{"text": "jobs", "match": "broad", "why": "x"}])
        self.finalize(plan, account_negatives=[{"text": "free", "match": "broad", "why": "x"}])
        rows = self.rows("editor-import.csv")
        self.assertEqual(list(rows[0]), cp.EDITOR_COLUMNS)
        self.assertEqual([(r["Ad Group"], r["Keyword"], r["Criterion Type"]) for r in rows],
                         [("A", "electric bike", "Phrase"), ("A", "road bike", "Broad"), ("", "jobs", "Campaign Negative Broad"),
                          ("A", "hire", "Negative Exact"), ("A", "", "")])
        self.assertEqual((rows[-1]["Headline 1"], rows[-1]["Description 2"], rows[-1]["Final URL"]), ("Electric Bike Shop", "Built to last.", URL))
        self.assertIn("`free`", self.text("04_plan.md"))
        plan["ad_groups"][0]["ads"][0]["headlines"][1]["pin"] = 2
        self.finalize(plan)
        rows = self.rows("editor-import.csv")
        self.assertEqual((rows[-1]["Headline 2 position"], rows[-1]["Headline 1 position"], len(rows[0])), ("2", "", 26 + 19))

    def test_an_export_of_the_plan_can_be_read_again(self):
        self.read(*self.files(phrases=["electric bike"]))
        self.finalize(campaign("X", group(negatives=[{"text": "hire", "match": "phrase", "why": "x"}])))
        data = self.read("--editor", os.path.join(self.out, "editor-import.csv"), out=os.path.join(self.dir, "again"))
        self.assertEqual((len(data["keywords"]), data["negatives"][0]["match"], len(data["ads"])), (1, "phrase", 1))


# ---------------------------------------------------------------------------
# A later run
# ---------------------------------------------------------------------------

class LaterRun(Folder):
    def setUp(self):
        super().setUp()
        self.next = os.path.join(self.dir, "next")
        self.read(*self.files(terms=[["red bike", "", "S", "A", "", 100, 1, 50, 10], ["bike hire", "", "S", "A", "", 60, 1, 30, 0], ["blue bike", "", "S", "A", "", 60, 1, 30, 3]],
                              keywords=[["red bike", "Broad", "S", "A"], ["old bike", "Broad", "S", "A"]],
                              negatives=[["old", "Broad", "S", "", ""], ["kids", "Broad", "S", "", ""]]))
        self.finalize(campaign("Search", group("Red", [("red bike", "exact"), ("old bike", "phrase"), ("red bike", "broad"), ("blue bike", "exact")],
                                               negatives=[{"text": "hire", "match": "broad"}], **{"from": "A"}),
                               negatives=[{"text": "jobs", "match": "broad", "why": "no jobs"}], **{"from": "S"}),
                      remove_negatives=[{"id": "n0001", "why": "sold again"}, {"id": "n0002", "why": "sold again"}])

    def again(self, **files):
        data = self.read(*self.files(**files), "--previous", self.out, out=self.next)
        self.since = {(r["kind"], r["item"]): r for r in self.rows("since-last.csv", self.next)}
        return data

    def test_every_kind_of_row(self):
        self.again(terms=[["bike hire", "", "Search", "Red", "", 4, 1, 2, 0], ["car hire", "", "Other", "X", "", 4, 1, 2, 0], ["hire", "", "Search", "Red", "", 0, 1, 0, 0]],
                   keywords=[["red bike", "Exact", "Search", "Red", 9], ["old bike", "Broad", "Search", "Red"], ["blue bike", "Exact", "Search", "Blue"]],
                   negatives=[["hire", "Broad", "Search", "Red", ""], ["kids", "Broad", "S", "", ""]],
                   ads=[["Search", "Red", RSA, "Enabled", "electric bike shop", "", "New", "Other", "Try one today.", "D2", "", URL]])
        for item, now in (("[red bike]", "in the account as planned"), ('"old bike"', "in the account with another match type"),
                          ("red bike", "in the account with another match type"), ("[blue bike]", "in the account in another ad group")):
            self.assertEqual(self.since["keyword", item]["now"], now)
        self.assertIn("clicks 9", self.since["keyword", "[red bike]"]["figures"])
        self.assertEqual((self.since["negative", "hire"]["now"], self.since["negative", "jobs"]["now"]), ("in the account", "not in the account"))
        self.assertEqual((self.since["removed negative", "old"]["now"], self.since["removed negative", "kids"]["now"]), ("gone", "still there"))
        self.assertEqual((self.since["ad line", "Electric Bike Shop"]["now"], self.since["ad line", "Visit Us"]["now"]), ("in the account", "not in the account"))
        self.assertEqual([i for k, i in self.since if k == "blocked term"], ["bike hire"])
        self.assertEqual((self.since["total", "search terms file, clicks"]["then"], self.since["total", "search terms file, clicks"]["now"]), ("220", "8"))

    def test_the_carried_plan(self):
        self.again(keywords=[["red bike", "Exact", "Search", "Red"]], negatives=[["kids", "Broad", "S", "", ""], ["x", "Broad", "S", "", ""]])
        plan = self.json("03_plan.json", self.next)
        c = plan["campaigns"][0]
        self.assertEqual((plan["run"]["reviewed"], c["from"], c["ad_groups"][0]["from"]), (False, "Search", "Red"))
        self.assertEqual(plan["remove_negatives"], [{"id": "n0001", "why": "sold again"}])
        self.assertIn("blocked 1 search term", c["ad_groups"][0]["negatives"][0]["why"])
        blue = next(k for k in c["ad_groups"][0]["keywords"] if k["text"] == "blue bike")
        self.assertTrue(blue["new"] and "search term" in blue["why"])
        self.assertIn("reviewed is not true", self.refused("finalize", "--out", self.next))
        plan["run"]["reviewed"] = True
        self.save_plan(plan, self.next)
        self.ok("finalize", "--out", self.next)
        self.assertIn("## Since the last plan", self.text("04_plan.md", self.next))

    def test_comparisons_left_out(self):
        data = self.again(terms=[["bike hire", "", "Search", "Red", "", 4, 1, 2, 0]])
        self.assertEqual({k for k, _ in self.since}, {"blocked term", "total"})
        self.assertEqual(len(data["since_last"]["skipped"]), 3)
        self.assertIn("needs a keyword file", self.text("02_found.md", self.next))

    def test_a_folder_without_a_plan(self):
        empty = os.path.join(self.dir, "empty")
        os.mkdir(empty)
        phrases = self.files(phrases=["a"])
        self.assertIn("04_plan.json", self.refused("read", "--out", self.next, *phrases, "--previous", empty))
        for text in ("{", "[]", '{"tool": "other"}'):
            self.write("empty/04_plan.json", text)
            self.refused("read", "--out", self.next, *phrases, "--previous", empty)
        self.assertIn("new folder", self.refused("read", "--out", self.out, "--force", *phrases, "--previous", self.out))


# ---------------------------------------------------------------------------
# The command line
# ---------------------------------------------------------------------------

class CommandLine(Folder):
    def test_usage_problems(self):
        phrases = self.files(phrases=["red bike"])
        for args in (["read", "--out", self.out], ["read", *phrases], ["read", "--out", self.out, "--list", os.path.join(self.dir, "none.txt")],
                     ["read", "--out", self.out, *phrases, "--page", "tallwick.test=x"], ["read", "--out", self.out, *phrases, "--page", "nothing"],
                     ["read", "--out", self.out, *phrases, "--page", URL + "=" + os.path.join(self.dir, "none.txt")],
                     ["read", "--out", self.out, *phrases, "--today", "soon"], ["read", "--out", self.out, "--negatives", phrases[1]],
                     ["finalize", "--out", self.out], ["count"], ["nothing"], ["read", "--out", self.out, *phrases, "--url", "x"],
                     ["read", "--out", phrases[1], *phrases]):
            err = self.refused(*args)
            self.assertEqual(err.count("\n"), 1, err)
        self.assertFalse(os.path.exists(self.out))

    def test_a_folder_that_is_not_empty(self):
        phrases = self.files(phrases=["electric bike"])
        self.read(*phrases)
        self.assertIn("--force", self.refused("read", "--out", self.out, *phrases))
        self.finalize(campaign())
        filled = self.text("03_plan.json")
        page = ["--page", URL + "=" + self.write("p.txt", "text")]
        self.read(*phrases, *page, "--force")                               # the same tables: the filled plan stays
        self.assertEqual(self.text("03_plan.json"), filled)
        self.assertFalse(os.path.exists(os.path.join(self.out, "04_plan.json")))
        self.read(*self.files(phrases=["road bike"]), "--force")            # other tables: it is moved aside
        self.assertEqual(self.text("03_plan.earlier-1.json"), filled)
        self.assertNotEqual(self.json("03_plan.json")["campaigns"], json.loads(filled)["campaigns"])

    def test_no_network_and_no_other_module(self):
        with open(cp.__file__, encoding="utf-8") as f:
            source = f.read()
        found = set()
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                found.add(node.module.split(".")[0])
        self.assertFalse(found & {"socket", "urllib", "http", "ssl", "subprocess", "ftplib", "asyncio", "ctypes", "importlib"})
        self.assertNotIn("urllib", source)
        self.assertNotIn("import socket", source)


if __name__ == "__main__":
    unittest.main()
