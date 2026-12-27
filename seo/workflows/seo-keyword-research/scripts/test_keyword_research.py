"""Tests for keyword_research.py. Run: python3 -m unittest discover -p 'test_*.py'

Everything runs offline: a fake fetch function gives canned answers, and nothing sleeps. All names are invented.
"""
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import keyword_research as kr  # noqa: E402
import sitecrawl  # noqa: E402

SITE = "https://example.com"
NOW = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
HEADER = "Top queries,Clicks,Impressions,CTR,Position"


def queries(*rows, page=False):
    """A Search Console queries export: (query, clicks, impressions, position), or with the page second."""
    lines = ["Query,Page,Clicks,Impressions,CTR,Position" if page else HEADER]
    for row in rows:
        *names, clicks, impressions, position = row
        lines.append(",".join([*names, str(clicks), str(impressions), "0%", str(position)]))
    return "\n".join(lines) + "\n"


def suggestions(*texts, status=200):
    return sitecrawl.Response(url="", status=status, body=json.dumps(["typed", list(texts), [], {}]).encode())


class Folder(unittest.TestCase):
    """A folder for each test, and the commands with a fake network."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.dir, self.out = holder.name, os.path.join(holder.name, "run")
        self.asked, self.slept, self.answers = [], [], {}

    def path(self, name):
        return os.path.join(self.dir, name)

    def write(self, name, content):
        data = content if isinstance(content, bytes) else content.encode("utf-8")
        with open(self.path(name), "wb") as f:
            f.write(data)
        return self.path(name)

    def fetch(self, url, method="GET", headers=None, timeout=20, max_bytes=0):
        self.asked.append((method, url, headers))
        if "suggestqueries" in url:
            answer = self.answers.get(parse_qs(urlsplit(url).query)["q"][0], suggestions())
            return answer() if callable(answer) else answer
        html = self.answers.get(url)
        if html is None:
            return sitecrawl.Response(url=url, status=404, headers={"content-type": "text/html"})
        return sitecrawl.Response(url=url, status=200, headers={"content-type": "text/html; charset=utf-8"}, body=html.encode())

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = kr.main(list(args), fetch=self.fetch, sleep=self.slept.append, now=lambda: NOW)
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

    def collect(self, *args, seeds=("standing desk",), suggest=False):
        return self.ok("collect", "--out", self.out, "--seeds", *seeds, *([] if suggest else ["--no-suggest"]), *args)

    def measure(self, *args):
        return self.ok("measure", "--out", self.out, "--delay", "0", *args)

    def json(self, name, folder=None):
        with open(os.path.join(folder or self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return f.read()

    def rows(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def keyword(self, text, name="02_keywords.json"):
        return next(k for k in self.json(name)["keywords"] if text in [s["text"] for s in k["spellings"]])

    def family(self, label):
        return next(f for f in self.json("02_keywords.json")["families"] if f["label"] == label)


# ---------------------------------------------------------------------------

class Words(unittest.TestCase):
    def setUp(self):
        self.words = kr.Vocabulary([])

    def test_normalise(self):
        self.assertEqual(kr.normalise("  “Standing   DESK”?! "), "standing desk")
        self.assertEqual(kr.normalise("ｄｅｓｋ"), "desk")

    def test_spellings_share_a_key(self):
        self.assertEqual(self.words.key("best standing desks"), self.words.key("Standing desk best"))
        self.assertEqual(self.words.key("a desk for the home"), self.words.key("home desk"))

    def test_words_that_change_the_meaning_stay(self):
        for word in ("not", "no", "without", "vs", "or", "near", "with", "how"):
            self.assertNotEqual(self.words.key(f"desk {word} drawers"), self.words.key("desk drawers"), word)

    def test_a_phrase_of_small_words_stays_on_its_own(self):
        self.assertNotEqual(self.words.key("what is"), self.words.key("the"))
        self.assertNotEqual(self.words.key("for the"), self.words.key("to the"))

    def test_further_stopwords(self):
        self.assertEqual(kr.Vocabulary(["der"]).key("der tisch"), kr.Vocabulary(["der"]).key("tisch"))

    def test_brand_words_and_phrases(self):
        brand = kr.Brand(["Nordhelm", "tall oak"])
        for text in ("nordhelm desk", "nordhelm's desk", "desk tall oak"):
            self.assertTrue(brand.held_by(text), text)
        for text in ("oak tall desk", "nordhelmer", "tall desk"):
            self.assertFalse(brand.held_by(text), text)


class Intent(unittest.TestCase):
    CASES = {
        "local": ["standing desk near me", "desk shop nearby", "desk store open now", "desks in my area"],
        "transactional": ["buy standing desk", "order desk", "desk coupon", "desk discount", "desk deal", "desk deals",
                          "desk for sale", "desk shop", "desk store", "desk shipping", "desk delivery", "rent desk", "hire desk",
                          "desk quote"],
        "commercial": ["best desk", "top desks", "desk vs table", "desk versus table", "desk review", "desk reviews",
                       "desk comparison", "compare desks", "desk alternative", "desk alternatives", "cheap desk",
                       "cheapest desk", "desk price", "desk prices", "desk pricing", "desk cost", "desk worth it"],
        "informational": ["how tall", "what desk", "why stand", "when to stand", "where to stand", "who stands", "which desk",
                          "can i stand", "does it wobble", "do desks wobble", "is it safe", "are desks safe", "should i stand",
                          "learn how to stand", "desk guide", "desk tutorial", "desk tips", "desk ideas", "desk examples",
                          "desk meaning", "desk definition", "diy desk", "what's a desk"],
        "unclear": ["standing desk", "desk near window", "stop desk", "the way how"]}

    def test_each_pattern(self):
        intents = kr.Intents(kr.INTENT_WORDS)
        for intent, texts in self.CASES.items():
            for text in texts:
                self.assertEqual(intents.guess(text, False), intent, text)

    def test_the_first_pattern_wins(self):
        intents = kr.Intents(kr.INTENT_WORDS)
        self.assertEqual(intents.guess("buy best desk near me", True), "brand")
        self.assertEqual(intents.guess("buy best desk near me", False), "local")
        self.assertEqual(intents.guess("how to buy the best desk", False), "transactional")
        self.assertEqual(intents.guess("what is the best desk", False), "commercial")


class Figures(unittest.TestCase):
    def test_cells(self):
        cases = {"1,300": (1300, 1300), "1.3K": (1300, 1300), "10K": (10000, 10000), "1M": (1000000, 1000000),
                 "1K – 10K": (1000, 10000), "100-1K": (100, 1000), "10K to 100K": (10000, 100000), "0": (0, 0), "1 300": (1300, 1300)}
        for text, expected in cases.items():
            self.assertEqual(kr.parse_figure(text), expected, text)
        for text in ("", "-", "--", "n/a", "low", "K"):
            self.assertIsNone(kr.parse_figure(text), text)

    def test_money(self):
        for text, expected in {"1.25": 1.25, "1,25": 1.25, "$2": 2.0, "1,234.50": 1234.5, "0.125": 0.125, "": None}.items():
            self.assertEqual(kr.parse_money(text), expected, text)

    def test_months(self):
        self.assertEqual(kr.month_of("searches jan 2026"), "2026-01")
        self.assertEqual(kr.month_of("searches september 2025"), "2025-09")
        self.assertIsNone(kr.month_of("three month change"))

    def test_peak_months(self):
        year = {f"2026-{m:02d}": 100 for m in range(1, 13)}
        self.assertEqual(kr.peak_months(year), [])
        self.assertEqual(kr.peak_months({**year, "2026-11": 400, "2026-01": 300}), ["January", "November"])
        eleven = {k: v for k, v in {**year, "2026-01": 900}.items() if k != "2026-05"}
        self.assertEqual(kr.peak_months(eleven), [])
        many = {**dict.fromkeys(year, 10), "2026-12": 500, "2026-02": 300, "2026-07": 400, "2026-09": 290}
        self.assertEqual(kr.peak_months(many), ["February", "July", "December"])

    def test_a_peak_starts_at_exactly_one_and_a_half_times_the_mean(self):
        # Eleven months at 21 and one at 33 have a mean of 22, and 33 is 1.5 times that.
        year = {**{f"2026-{m:02d}": 21 for m in range(1, 13)}, "2026-06": 33}
        self.assertEqual(kr.peak_months(year), ["June"])
        self.assertEqual(kr.peak_months({**year, "2026-06": 32}), [])


# ---------------------------------------------------------------------------

class Suggestions(Folder):
    def test_quick_probes(self):
        self.collect(suggest=True)
        typed = [parse_qs(urlsplit(u).query, keep_blank_values=True)["q"][0] for _, u, _ in self.asked]
        self.assertEqual(typed, ["standing desk", "standing desk "] + [f"{w} standing desk" for w in kr.BEFORE_WORDS]
                         + [f"standing desk {w}" for w in kr.AFTER_WORDS])
        self.assertEqual(len(typed), 14)
        self.assertEqual(self.slept, [1.0] * 13)
        self.assertTrue(all(method == "GET" for method, _, _ in self.asked))
        self.assertEqual(self.asked[0][2]["User-Agent"], "seo-keyword-research/1.0 (open-source keyword research tool)")

    def test_full_adds_letters_and_words(self):
        self.collect("--depth", "full", "--lang", "de", "--country", "de", "--before-words", "wie", "--after-words", "mit",
                     "--stopwords", "der", suggest=True)
        typed = [parse_qs(urlsplit(u).query)["q"][0] for _, u, _ in self.asked]
        self.assertEqual(len(typed), 4 + 26 + 5)
        self.assertIn("standing desk z", typed)
        self.assertIn("standing desk cheap", typed)
        self.assertIn("hl=de&gl=de", self.asked[0][1])

    def test_the_probe_itself_is_dropped(self):
        self.answers["standing desk"] = suggestions("Standing desk", "standing desk mat")
        self.collect(suggest=True)
        data = self.json("01_keywords.json")
        self.assertEqual(data["suggestions"], [{"text": "standing desk mat", "seed": "standing desk", "probe": "standing desk"}])
        self.assertEqual([k["text"] for k in data["keywords"]], ["standing desk", "standing desk mat"])

    def test_stops_after_three_refusals_in_a_row(self):
        self.answers["standing desk"] = suggestions("standing desk mat")
        for word in ("best", "what", "why", "which"):
            self.answers[f"{word} standing desk"] = suggestions(status=429)
        out = self.collect(suggest=True)
        # best fails, how works, then what, why and which fail in a row.
        self.assertEqual(len(self.asked), 7)
        self.assertIn("refused 3 requests in a row (last: HTTP 429)", out)
        self.assertEqual(len(self.json("01_keywords.json")["suggestions"]), 1)

    def test_an_answer_of_another_shape_is_a_refusal(self):
        for word in ("best", "how", "what"):
            self.answers[f"{word} standing desk"] = sitecrawl.Response(url="", status=200, body=b"<html>")
        self.assertIn("another shape", self.collect(suggest=True))

    def test_failed_requests_are_named(self):
        self.answers["why standing desk"] = suggestions(status=500)
        out = self.collect(suggest=True)
        note = '14 requests, 1 failed: "why standing desk" (HTTP 500)'
        self.assertIn(note, out)
        row = self.json("01_keywords.json")["sources"][0]
        self.assertEqual((row["note"], row["failures"]), (note, [{"text": "why standing desk", "reason": "HTTP 500"}]))
        self.measure()
        self.assertIn(note, self.text("02_facts.md"))

    def test_five_failures_are_named_at_most(self):
        for n, probe in enumerate(kr.probes_for("standing desk", "quick", kr.BEFORE_WORDS, kr.AFTER_WORDS)):
            if n % 2:
                self.answers[probe] = suggestions(status=500)
        self.collect(suggest=True)
        row = self.json("01_keywords.json")["sources"][0]
        self.assertEqual((row["failed"], len(row["failures"])), (7, 5))
        self.assertTrue(row["note"].endswith(" and 2 more"))

    def test_the_request_limit(self):
        self.assertIn("limit of 5 requests", self.collect("--max-requests", "5", suggest=True))
        self.assertEqual(len(self.asked), 5)

    def test_keep_suggestions(self):
        self.answers["standing desk"] = suggestions("standing desk mat")
        self.collect(suggest=True)
        self.asked.clear()
        volumes = self.write("v.csv", "Keyword,Search volume\ndesk riser,50\n")
        self.collect("--force", "--keep-suggestions", "--volumes", f"sheet={volumes}", suggest=True)
        self.assertEqual(self.asked, [])
        self.assertEqual([k["text"] for k in self.json("01_keywords.json")["keywords"]],
                         ["standing desk", "standing desk mat", "desk riser"])

    def test_keep_suggestions_needs_an_earlier_file_and_force(self):
        args = ("collect", "--out", self.out, "--seeds", "desk", "--keep-suggestions")
        self.assertIn("needs an earlier 01_keywords.json", self.refused(*args, "--force"))
        self.collect(seeds=("desk",))
        self.assertIn("--force", self.refused(*args))
        self.assertEqual(self.asked, [])

    def test_a_bad_file_stops_before_any_request(self):
        self.refused("collect", "--out", self.out, "--seeds", "desk", "--volumes", f"x={self.path('none.csv')}")
        self.assertEqual(self.asked, [])
        self.assertFalse(os.path.exists(self.out))


class CollectInputs(Folder):
    def refuse(self, *args, seeds=("desk",)):
        return self.refused("collect", "--out", self.out, "--no-suggest", "--seeds", *seeds, *args)

    def test_seeds(self):
        self.assertIn("more than 4 words", self.refuse(seeds=("a very long seed here",)))
        self.assertIn("at most 10", self.refuse(seeds=[f"seed{chr(97 + i)}" for i in range(11)]))
        self.assertIn("blank", self.refuse(seeds=(" ",)))
        self.assertIn("Name the subject", self.refuse(seeds=("for the",)))
        self.assertIn("spellings of one keyword", self.collect(seeds=("desk", "desks")))

    def test_a_seed_is_a_keyword_without_evidence(self):
        out = self.collect()
        keyword = self.json("01_keywords.json")["keywords"][0]
        self.assertEqual((keyword["id"], keyword["is_seed"]), ("k0001", True))
        self.assertEqual(self.rows("collected.csv")[0]["kinds"], "")
        self.assertIn("No file with figures was given", out)
        self.assertIn("Nothing was collected but the seeds", out)
        self.measure()
        facts = self.text("02_facts.md")
        self.assertIn("No source was used, so only the seeds themselves are known.", facts)
        self.assertIn("Not known: no Search Console file was given.", facts)
        self.assertNotIn("| State | Average position", facts)
        self.assertNotIn("| Source |", out + facts)

    def test_other_options(self):
        self.assertIn("not a date", self.refuse("--today", "soon"))
        self.assertIn("country code", self.refuse("--country", "usa"))
        self.assertIn("language code", self.refuse("--lang", "english!"))
        self.assertIn("google-ads=FILE for a Keyword Planner download", self.refuse("--volumes", "file.csv"))
        self.assertIn("such as calls=FILE", self.refuse("--list", "file.txt"))
        self.assertIn("the seed it was downloaded for", self.refuse("--trends-related", "file.csv"))

    def test_an_earlier_run_is_not_replaced(self):
        self.collect()
        self.assertIn("--force", self.refuse())


class SearchConsole(Folder):
    def test_property_rows_give_the_figures_and_page_rows_the_pages(self):
        whole = self.write("whole.csv", queries(("standing desk", 10, 200, 8.0)))
        pages = self.write("pages.csv", queries(("standing desk", f"{SITE}/a", 6, 150, 8), ("standing desk", f"{SITE}/b", 4, 90, 9),
                                                ("desk mat", f"{SITE}/a", 1, 30, 5), ("desk mat", f"{SITE}/b", 2, 20, 4), page=True))
        self.collect("--gsc-queries", pages, whole)
        desk, mat = self.rows("collected.csv")
        self.assertEqual((desk["gsc_clicks"], desk["gsc_impressions"], desk["gsc_position"], desk["gsc_counted_by"]),
                         ("10", "200", "8.0", "property"))
        self.assertEqual(desk["gsc_page_addresses"], f"{SITE}/a; {SITE}/b")
        # Sums over the pages, and the position of the page with most impressions.
        self.assertEqual((mat["gsc_clicks"], mat["gsc_impressions"], mat["gsc_position"], mat["gsc_counted_by"]),
                         ("3", "50", "5.0", "page"))
        self.measure()
        self.assertIn("two pages shown for one search are both counted", self.text("02_facts.md"))

    def test_a_zip_filtered_to_one_page(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as z:
            z.writestr("Queries.csv", queries(("standing desk", 3, 40, 6)))
            z.writestr("Filters.csv", f"Filter,Value\nSearch type,Web\nPage,{SITE}/a\n")
        out = self.collect("--gsc-queries", self.write("page.zip", data.getvalue()))
        self.assertEqual(self.rows("collected.csv")[0]["gsc_page_addresses"], f"{SITE}/a")
        self.assertIn(f"queries of {SITE}/a", out)
        self.assertIn("filtered to one page", out)

    def test_two_property_files_keep_the_first(self):
        first = self.write("one.csv", queries(("desk", 1, 10, 5)))
        second = self.write("two.csv", queries(("desk", 9, 90, 1), ("mat", 1, 5, 9)))
        out = self.collect("--gsc-queries", first, "--gsc-queries", second, seeds=("desk",))
        self.assertEqual([r["gsc_impressions"] for r in self.rows("collected.csv")], ["10", "5"])
        self.assertIn("two.csv repeats 1 search of an earlier file", out)

    def test_a_full_file_is_pointed_out(self):
        rows = [(f"desk {i}", 0, 1, 50) for i in range(1000)]
        self.assertIn("exactly 1,000 rows", self.collect("--gsc-queries", self.write("q.csv", queries(*rows))))
        self.assertNotIn("exactly 1,000 rows", self.collect("--force", "--gsc-queries", self.write("q.csv", queries(*rows[1:]))))

    def test_spellings_are_added_and_position_is_weighted(self):
        file = self.write("q.csv", queries(("standing desks", 2, 100, 4), ("desk standing", 1, 300, 8)))
        self.collect("--gsc-queries", file)
        row, = self.rows("collected.csv")
        self.assertEqual((row["keyword"], row["gsc_clicks"], row["gsc_impressions"], row["gsc_position"]),
                         ("desk standing", "3", "400", "7.0"))
        self.assertEqual(row["spellings"], "standing desk; standing desks; desk standing")

    def test_bing_stays_apart(self):
        file = self.write("b.csv", "Keyword,Impressions,Clicks,Avg. CTR,Avg. Position\ndesk,70,7,10%,3.2\n")
        out = self.collect("--bing-queries", file, seeds=("desk",))
        row, = self.rows("collected.csv")
        self.assertEqual((row["bing_impressions"], row["bing_clicks"], row["bing_position"], row["gsc_impressions"], row["kinds"]),
                         ("70", "7", "3.2", "", "bing"))
        self.assertIn("Bing counts an impression for each page", out)


class Volumes(Folder):
    PLANNER = ("Keyword Stats 2026-12-26\nJanuary 1, 2026 - December 31, 2026\n"
               "Keyword\tCurrency\tAvg. monthly searches\tThree month change\tYoY change\tCompetition\tCompetition (indexed value)\t"
               "Top of page bid (low range)\tTop of page bid (high range)\t"
               + "\t".join(f"Searches: {m[:3]} 2026" for m in kr.MONTH_NAMES) + "\n"
               "standing desk\tUSD\t1K – 10K\t0%\t+20%\tHigh\t88\t1.10\t4,50\t" + "\t".join(["100"] * 11 + ["900"]) + "\n"
               "standing desks\tUSD\t2,400\t0%\t0%\tLow\t9\t\t\t" + "\t".join(["5"] * 12) + "\n"
               "\tUSD\t10\t\t\t\t\t\t\t\ndesk lamp\tUSD\t--\t\t\t\t\t\t\t\n")

    def test_a_planner_file_in_utf16(self):
        for encoding, mark in (("utf-16-le", b"\xff\xfe"), ("utf-16-be", b"\xfe\xff")):
            file = self.write("planner.csv", mark + self.PLANNER.encode(encoding))
            out = self.collect("--force", "--volumes", f"Google Ads={file}")
            self.measure("--force")
            k = self.keyword("standing desk")
            # The highest low and the highest high of the two spellings, never a sum.
            self.assertEqual((k["ads_low"], k["ads_high"], k["ads_spellings"]), (2400, 10000, 2))
            self.assertEqual((k["ads_competition"], k["ads_competition_index"], k["ads_bid_low"], k["ads_bid_high"]),
                             ("High", "88", 1.1, 4.5))
            self.assertEqual((k["ads_currency"], k["ads_three_month"], k["ads_yoy"], k["ads_peak_months"]),
                             ("USD", "0%", "+20%", ["December"]))
            self.assertEqual(k["kinds"], ["google ads figures"])
            self.assertIn('"Avg. monthly searches" as the figure', out)
            self.assertIn("12 monthly columns", out)
            self.assertIn("2 rows had no keyword or no figure", out)
            self.assertEqual(len(self.json("01_keywords.json")["keywords"]), 1)

    def test_a_comma_file_with_low_and_high_columns(self):
        file = self.write("v.csv", '\ufeffKeyword,Min search volume,Max search volume,Mar 2026 searches\n"desk, oak","1,000",10K,7\n')
        self.collect("--volumes", f"google-ads={file}", seeds=("desk",))
        row = self.rows("collected.csv")[1]
        self.assertEqual((row["keyword"], row["ads_low"], row["ads_high"]), ("desk, oak", "1000", "10000"))

    def test_the_figure_column_order_and_other_labels(self):
        file = self.write("v.csv", "Search term;Impressions;Volume;May 2026 searches\ncaf\xe9 desk;5;70;9\n".encode("latin-1"))
        self.collect("--volumes", f"Sheet={file}", f"bing={file}", seeds=("desk",))
        row = self.rows("collected.csv")[1]
        self.assertEqual((row["keyword"], row["other_volumes"], row["kinds"], row["ads_low"]),
                         ("café desk", "sheet 70; bing 70", "bing; sheet", ""))

    def test_a_month_column_is_never_the_figure(self):
        file = self.write("v.csv", "Keyword,Searches: Mar 2026\ndesk,5\n")
        err = self.refused("collect", "--out", self.out, "--seeds", "desk", "--no-suggest", "--volumes", f"google-ads={file}")
        self.assertIn("no column with a search figure", err)
        self.assertIn("'Searches: Mar 2026'", err)

    def test_no_keyword_column(self):
        file = self.write("v.csv", "Name,Volume\ndesk,5\n")
        err = self.refused("collect", "--out", self.out, "--seeds", "desk", "--no-suggest", "--volumes", f"x={file}")
        self.assertIn("'Name', 'Volume'", err)

    def test_measure_only_adds_figures(self):
        self.collect()
        file = self.write("v.csv", "Keyword,Avg. monthly searches\nstanding desks,500\ndesk lamp,90\n")
        out = self.measure("--volumes", f"google-ads={file}")
        self.assertEqual(self.keyword("standing desk")["ads_low"], 500)
        self.assertEqual(len(self.json("02_keywords.json")["keywords"]), 1)
        self.assertIn("1 row matched no keyword", out)
        self.assertIn("--keep-suggestions", out)
        self.assertNotIn("no monthly search figures", out)
        self.assertIn("matched no keyword", self.text("02_facts.md").split("## Sources")[0])

    def test_a_planner_file_in_step_one_joins_the_list(self):
        file = self.write("ideas.csv", "Keyword,Avg. monthly searches\nstanding desk,500\ndesk riser,90\n")
        self.collect("--volumes", f"google-ads={file}")
        self.measure()
        self.assertEqual((self.keyword("desk riser")["ads_low"], self.keyword("standing desk")["ads_low"]), (90, 500))

    def test_the_planner_upload(self):
        long = " ".join(["desk"] * 9) + " a b"
        list_ = self.write("l.txt", f"desk lamp\nacme desk\n{long}\ndesk {'x' * 80}\nstanding desk mat\n")
        volumes = self.write("v.csv", "Keyword,Avg. monthly searches\ndesk lamp,20\n")
        out = self.collect("--brand", "Acme", "--list", f"notes={list_}", "--volumes", f"google-ads={volumes}")
        self.assertEqual(self.text("for-keyword-planner.csv").split(), ["Keyword", "standing", "desk", "standing", "desk", "mat"])
        self.assertIn("2 keywords with more than 80 characters", out)
        self.assertIn('"Get search volume and forecasts"', out)


class TrendsAndLists(Folder):
    def test_both_sections(self):
        file = self.write("t.csv", "Category: All\n\nTOP\ndesk lamp,100\nDesk mat,<1\n\nrising\ndesk lamp,\"+1,250%\"\n"
                                   "desk treadmill,Breakout\ndesk toy,soon\n")
        out = self.collect("--trends-related", f"Desk={file}", seeds=("desk",))
        self.measure()
        self.assertEqual(self.keyword("desk lamp")["trends"], [{"seed": "desk", "top": 100, "rising": 1250}])
        self.assertEqual(self.keyword("desk mat")["trends"][0]["top"], "<1")
        self.assertIn("Trends, desk: top under 1", self.text("02_facts.md"))
        self.assertEqual(next(r for r in self.rows("keywords.csv") if r["keyword"] == "desk mat")["trends"], "desk: top under 1")
        self.assertEqual(self.keyword("desk treadmill")["trends"][0]["rising"], "Breakout")
        self.assertEqual(self.keyword("desk lamp")["kinds"], ["trends"])
        self.assertIn("1 row had no value", out)

    def test_two_columns_without_a_section_are_a_top_list(self):
        self.collect("--trends-related", f"desk={self.write('t.csv', TOP_LIST)}",
                     seeds=("desk",))
        self.assertEqual(self.rows("collected.csv")[1]["trends"], "desk: top 100")

    def test_other_layouts_are_refused(self):
        for text in ("a,b,c\nd,e,f\n", "a,b\nc,d\n"):
            err = self.refused("collect", "--out", self.out, "--seeds", "desk", "--no-suggest", "--trends-related",
                               f"desk={self.write('t.csv', text)}")
            self.assertIn("--list trends=FILE", err)
        self.assertIn("not one of the seeds", self.refused("collect", "--out", self.out, "--seeds", "desk", "--no-suggest",
                                                          "--trends-related", f"lamp={self.path('t.csv')}"))

    def test_lists_are_masked_and_long_lines_dropped(self):
        text = "- desk for order 1234567\ndesk mail pat@example.com\ndesk call 555 010 0199\n" + "word " * 13 + "\ndesk 12345\n"
        out = self.collect("--list", f"calls={self.write('l.txt', text)}", seeds=("desk",))
        saved = self.text("01_keywords.json")
        for private in ("1234567", "pat@", "0199"):
            self.assertNotIn(private, saved)
        self.assertIn("desk for order [number]", saved)
        self.assertIn("desk 12345", saved)
        self.assertIn("1 line of more than 12 words dropped", out)
        self.assertNotIn("[", self.text("for-keyword-planner.csv"))

    def test_a_table_with_a_count(self):
        file = self.write("l.csv", "Id,Phrase,Times\n1,desk lamp,4\n2,desk lamps,2\n")
        self.collect("--list", f"Sales={file}", seeds=("desk",))
        row = self.rows("collected.csv")[1]
        self.assertEqual((row["keyword"], row["lists"], row["kinds"]), ("desk lamp", "sales 6", "sales"))

    def test_the_name_of_a_keyword(self):
        # No Search Console figure: the spelling with the highest volume figure, else the most sources, else the shortest.
        volumes = self.write("v.csv", "Keyword,Volume\ndesks oak,50\noak desk,10\n")
        list_ = self.write("l.txt", "oak desk\nmats desk\ndesk mat\n")
        other = self.write("m.txt", "mats desk\n")
        self.collect("--volumes", f"s={volumes}", "--list", f"a={list_}", f"b={other}", seeds=("chair",))
        self.assertEqual({k["text"] for k in self.json("01_keywords.json")["keywords"]}, {"chair", "desks oak", "mats desk"})


TOP_LIST = "query,value\ndesk lamp,100\n"


# ---------------------------------------------------------------------------

class Keywords(Folder):
    def searches(self, *rows, args=(), seeds=("desk",), page=False, measure=()):
        self.collect("--force", "--gsc-queries", self.write("q.csv", queries(*rows, page=page)), *args, seeds=seeds)
        return self.measure("--force", *measure)

    def test_states_at_each_boundary(self):
        positions = {3.0: "top", 3.04: "top", 3.06: "page one", 3.1: "page one", 10.0: "page one", 10.1: "close", 20.0: "close",
                     20.04: "close", 20.1: "far"}
        names = {p: f"desk item{n}" for n, p in enumerate(positions)}
        self.searches(*((names[p], 1, 10, p) for p in positions))
        for position, state in positions.items():
            self.assertEqual(self.keyword(names[position])["state"], state, position)
        self.assertEqual(self.keyword("desk")["state"], "not seen")

    def test_without_search_console_the_state_is_unknown(self):
        self.collect()
        self.measure()
        self.assertEqual(self.keyword("standing desk")["state"], "unknown")
        self.assertEqual(self.family("standing desk")["footing"], "unknown")

    def test_the_click_rate_is_worked_out(self):
        self.searches(("desk", 5, 200, 4))
        self.assertEqual(self.keyword("desk")["gsc_ctr"], 0.025)

    def test_a_competing_page_at_its_boundary(self):
        def pair(first, second):
            self.searches(("desk", f"{SITE}/a", 5, first, 4), ("desk", f"{SITE}/b", 1, second, 6), page=True)
            return self.keyword("desk")["competing_page"]
        self.assertEqual(pair(30, 10)["url"], f"{SITE}/b")      # 25% and 10 impressions
        self.assertIsNone(pair(31, 10))                         # under 25%
        self.assertIsNone(pair(9, 9))                           # half, but too few
        self.searches(("desk", f"{SITE}/a", 5, 30, 4), ("desk", f"{SITE}/b", 1, 10, 6), page=True)
        self.assertIn("Two pages for one search: 1", self.text("02_facts.md"))

    def test_the_seed_with_most_words(self):
        self.searches(("standing desk mat", 1, 10, 5), ("lamp", 1, 10, 5), seeds=("desk", "standing desk"))
        self.assertEqual(self.keyword("standing desk mat")["seed"], "standing desk")
        self.assertIsNone(self.keyword("lamp")["seed"])

    def test_intent_words_of_another_language(self):
        words = self.write("w.json", json.dumps({"transactional": ["kaufen"]}))
        self.searches(("desk kaufen", 1, 10, 5), measure=("--intent-words", words))
        self.assertEqual(self.keyword("desk kaufen")["intent"], "transactional")
        bad = self.write("w.json", json.dumps({"shopping": ["x"]}))
        self.assertIn("not a class", self.refused("measure", "--out", self.out, "--force", "--intent-words", bad))


class Demand(unittest.TestCase):
    def levels(self, values):
        keywords = [{"id": i, "ads_low": v, "volumes": {}, "gsc_impressions": None, "bing_impressions": None}
                    for i, v in enumerate(values)]
        measure, = kr.demand_measures(keywords)
        return measure, [measure["levels"].get(i) for i in range(len(values))]

    def test_shares(self):
        measure, levels = self.levels(range(20, 0, -1))
        self.assertEqual(Counter(levels), {"high": 4, "medium": 6, "low": 10})
        self.assertEqual((measure["high_from"], measure["medium_from"]), (17, 11))

    def test_the_products_are_not_rounded(self):
        _, levels = self.levels(range(23, 0, -1))         # 4.6 and 11.5
        self.assertEqual(Counter(levels), {"high": 4, "medium": 7, "low": 12})
        _, levels = self.levels(range(35, 0, -1))         # 7 and 17.5
        self.assertEqual(Counter(levels), {"high": 7, "medium": 10, "low": 18})

    def test_equal_values_share_the_best_rank(self):
        _, levels = self.levels([9, 9, 9, 5, 5, 5, 5, 5] + [1] * 12)
        self.assertEqual(levels, ["high"] * 8 + ["medium"] * 12)
        measure, levels = self.levels([7] * 20)
        self.assertEqual(set(levels), {"high"})
        self.assertIsNone(measure["medium_from"])

    def test_too_few_and_zero(self):
        measure, levels = self.levels(list(range(19, 0, -1)) + [0, 0, None])
        self.assertEqual((measure["used"], measure["keywords"], set(levels)), (False, 19, {None}))


class DemandAcrossMeasures(Folder):
    def test_the_highest_level_wins_and_cut_offs_are_shown(self):
        names = [f"desk item{n}" for n in range(20)]
        volumes = self.write("v.csv", "Keyword,Volume\n" + "".join(f"{t},{n + 1}\n" for n, t in enumerate(names)))
        file = self.write("q.csv", queries(*((t, 0, 1000 - n, 30) for n, t in enumerate(names))))
        self.collect("--gsc-queries", file, "--volumes", f"sheet={volumes}", seeds=("desk",))
        self.measure()
        self.assertEqual(self.keyword(names[0])["demand"], "high")      # last by volume, first by impressions
        self.assertEqual(self.keyword(names[19])["demand"], "high")
        self.assertEqual(self.keyword("desk")["demand"], "unknown")
        facts = self.text("02_facts.md")
        self.assertIn('| Sheet "sheet", low figure | 20 | 17 | 11 |', facts)
        self.assertIn('sheet "sheet": 20', facts)
        self.assertIn("| Search Console impressions | 20 | 997 | 991 |", facts)


# ---------------------------------------------------------------------------

class Families(Folder):
    def build(self, *texts, seeds=("desk",), args=()):
        self.collect("--force", "--list", f"l={self.write('l.txt', chr(10).join(texts))}", *args, seeds=seeds)
        self.measure("--force")
        data = self.json("02_keywords.json")
        names = {k["id"]: k["text"] for k in data["keywords"]}
        return {f["label"]: [names[i] for i in f["keyword_ids"][1:]] for f in data["families"]}

    def test_heads_and_nesting(self):
        families = self.build("standing desk", "standing desk mat", "standing desk oak", "standing desk legs", "desk lamp", "lamp",
                              "lamp shade blue", "lamp shade red")
        self.assertEqual(sorted(families["standing desk"]), ["standing desk legs", "standing desk mat", "standing desk oak"])
        self.assertEqual(families["desk"], ["desk lamp"])
        # One content word is no head without being a seed, and two longer forms are too few.
        self.assertEqual(families["lamp"], [])
        self.assertEqual(families["lamp shade blue"], [])
        self.assertEqual(self.family("standing desk")["parent"], self.family("desk")["family"])
        self.assertIsNone(self.family("desk")["parent"])

    def test_two_longer_forms_make_no_head(self):
        self.assertNotIn("standing desk", self.build("standing desk", "standing desk mat", "standing desk oak"))

    def test_a_seed_is_a_head_with_one_word_or_none_below_it(self):
        self.assertEqual(self.build("lamp shade", seeds=("lamp", "chair")), {"lamp": ["lamp shade"], "chair": []})

    def test_ties_go_by_impressions_then_the_alphabet(self):
        texts = ["oak desk", "tall desk", "oak tall desk", "oak desk mat", "oak desk leg", "tall desk mat", "tall desk leg"]
        self.assertIn("oak tall desk", self.build(*texts)["oak desk"])
        file = self.write("q.csv", queries(("tall desk", 1, 30, 9)))
        self.assertIn("oak tall desk", self.build(*texts, args=("--gsc-queries", file))["tall desk"])

    def test_a_keyword_that_fits_two_heads_equally(self):
        electric, converter = "electric standing desk", "standing desk converter"
        both = "electric standing desk converter"
        self.collect("--list", "a=" + self.write("a.txt", "\n".join(
            [electric, converter, both] + [f"{head} {word}" for head in (electric, converter) for word in ("oak", "pine", "ash")])))
        self.measure()
        k, first, second = self.keyword(both), self.family(electric), self.family(converter)
        self.assertEqual((k["family"], k["also_fits"]), (first["family"], [second["family"]]))
        self.assertEqual(self.keyword(electric + " oak")["also_fits"], [])
        self.assertEqual(self.keyword(converter)["also_fits"], [])
        self.assertIn(f'Fits another family equally well: {k["id"]} "{both}" (also {second["family"]}). Decide where it belongs.',
                      self.text("02_facts.md"))
        plan = self.json("03_plan.template.json")
        self.assertFalse(any(k["id"] in t["supports"] for t in plan["targets"]))
        self.assertTrue(any("also_fits" in line for line in plan["how_to_fill"]))
        self.assertEqual(next(r for r in self.rows("keywords.csv") if r["keyword"] == both)["also_fits"], second["family"])

    def test_brand_keywords_stay_out(self):
        families = self.build("acme desk", "acme desk mat", "acme desk oak", "acme desk leg", "desk mat", args=("--brand", "acme"))
        self.assertEqual(families, {"desk": ["desk mat"]})
        data = self.json("02_keywords.json")
        self.assertEqual(data["brand_family"]["keywords"], 4)
        self.assertEqual(self.keyword("acme desk")["intent"], "brand")
        self.assertEqual(self.rows("families.csv")[-1]["suggested"], "brand")
        self.assertNotIn("brand", [t["family"] for t in self.json("03_plan.template.json")["targets"]])

    def test_recurring_words(self):
        self.build("desk oak small", "desk oak large", "desks oak tall", "desk pine")
        self.assertEqual(self.family("desk")["recurring_words"], [{"word": "oak", "keywords": 3}])

    def test_evidence(self):
        file = self.write("q.csv", queries(("desk", 5, 100, 12), ("desk mat", 9, 50, 2), ("desk oak", 1, 9, 1), ("desk leg", 0, 20, 9)))
        volumes = self.write("v.csv", "Keyword,Avg. monthly searches\ndesk,100\ndesk mat,100-1K\n")
        self.build("desk pine", args=("--gsc-queries", file, "--volumes", f"google-ads={volumes}"))
        f = self.family("desk")
        self.assertEqual((f["keywords"], f["gsc_impressions"], f["gsc_clicks"], f["best_position"], f["on_page_one"], f["footing"]),
                         (5, 179, 15, 2.0, 3, "strong"))
        self.assertEqual((f["head_ads_low"], f["highest_ads_low"], f["highest_ads_high"], f["highest_ads_keyword"]),
                         (100, 100, 1000, "desk mat"))
        self.assertEqual(f["kinds"], ["google ads figures", "search console", "l"])


class Suggested(Folder):
    PAGES = "url,title,h1,headings\n"

    def build(self, *rows, texts=(), pages=(), page=False, seeds=("desk",), args=()):
        files = ["--gsc-queries", self.write("q.csv", queries(*rows, page=page))] if rows else []
        lists = [f"{label}={self.write(label + '.txt', chr(10).join(lines))}" for label, lines in dict(texts).items()]
        self.collect("--force", *files, *(["--list", *lists] if lists else []), *args, seeds=seeds)
        site = ["--pages", self.write("p.csv", self.PAGES + "\n".join(pages) + "\n")] if pages else []
        self.measure("--force", *site)

    def test_keep_and_improve_follow_the_anchor(self):
        for position, suggested in ((3, "keep"), (4, "improve"), (15, "improve"), (40, "improve")):
            self.build(("desk", f"{SITE}/desk", 1, 50, position), page=True)
            f = self.family("desk")
            self.assertEqual((f["suggested"], f["page"]), (suggested, f"{SITE}/desk"))
            self.assertIn("50 impressions", f["because"][0])

    def test_the_anchor_is_the_member_with_most_impressions_when_the_head_is_not_seen(self):
        self.build(("desk mat", 1, 20, 2), ("desk oak", 0, 90, 14))
        f = self.family("desk")
        self.assertEqual((f["anchor_text"], f["anchor_state"], f["suggested"], f["page"]), ("desk oak", "close", "improve", None))
        self.assertIn("does not name the page", f["because"][1])

    def test_the_page_is_the_one_shown_for_the_anchor(self):
        self.build(("desk", f"{SITE}/desks", 2, 100, 8), ("how desk works", f"{SITE}/guide", 50, 300, 4), page=True)
        f = self.family("desk")
        self.assertEqual((f["page"], f["main_page"]), (f"{SITE}/desks", f"{SITE}/guide"))
        self.assertEqual([p["url"] for p in f["pages_split"]], [f"{SITE}/desks"])
        self.assertIn(f"Most clicks in this family go to another page: {SITE}/guide.", self.text("02_facts.md"))
        self.assertEqual(self.json("03_plan.template.json")["targets"][0]["page"], f"{SITE}/desks")

    def test_the_main_page_then_the_candidate_stand_in(self):
        whole = self.write("w.csv", queries(("desk", 2, 100, 8)))
        self.build(("desk mat", f"{SITE}/mats", 1, 20, 5), page=True, args=("--gsc-queries", whole))
        self.assertEqual(self.family("desk")["page"], f"{SITE}/mats")
        self.build(("desk", 2, 100, 8), pages=[f"{SITE}/desk,Desk,,"])
        self.assertEqual(self.family("desk")["page"], f"{SITE}/desk")

    def test_improve_a_page_found_by_its_words(self):
        self.build(("lamp", 1, 20, 5), pages=[f"{SITE}/desk,Desk,,"])
        f = self.family("desk")
        self.assertEqual((f["suggested"], f["page"]), ("improve", f"{SITE}/desk"))
        self.assertIn("found by its words", f["because"][0])
        self.assertIn("not in the export", f["because"][0])

    def test_new_and_thin(self):
        self.build(texts={"a": ["oak desk", "lamp shade"], "b": ["lamp shade"]})
        self.assertEqual({f["label"]: f["suggested"] for f in self.json("02_keywords.json")["families"]},
                         {"desk": "thin", "lamp shade": "new"})

    def test_new_by_demand(self):
        volumes = self.write("v.csv", "Keyword,Volume\n" + "".join(f"item{n + 1},{n + 1}\n" for n in range(20)))
        self.build(args=("--volumes", f"sheet={volumes}"))
        found = {f["label"]: f["suggested"] for f in self.json("02_keywords.json")["families"]}
        self.assertEqual([found[f"item{n}"] for n in (20, 17, 11, 10, 1)], ["new", "new", "new", "thin", "thin"])

    def test_narrower_families(self):
        kinds = [f"kind{n} desk" + end for n in range(12) for end in ("", " aa", " bb", " cc")]
        self.build(texts={"a": kinds})
        f = self.family("desk")
        self.assertEqual(len(f["narrower"]), 12)
        line = next(l for l in self.text("02_facts.md").splitlines() if l.startswith("- Narrower families"))
        self.assertIn("(kind0 desk, 4 keywords)", line)
        self.assertIn(" and 2 more. Together they hold 48 keywords.", line)
        self.assertEqual(line.count("(kind"), 10)
        self.assertEqual(self.family("kind0 desk")["narrower"], [])
        self.assertEqual(len(next(r for r in self.rows("families.csv") if r["label"] == "desk")["narrower"].split("; ")), 12)

    def test_families_that_may_belong_together(self):
        self.build(("alpha", f"{SITE}/a", 5, 90, 5), ("beta", f"{SITE}/a", 1, 80, 5), page=True, seeds=("desk", "riser", "mat"),
                   pages=[f"{SITE}/r,Desk riser,,"])
        facts = self.text("02_facts.md")
        ids = {label: self.family(label)["family"] for label in ("alpha", "beta", "desk", "riser")}
        self.assertEqual(self.family("desk")["may_belong_with"], [ids["riser"]])
        self.assertIn(f"May belong with: {ids['riser']} (riser: same page suggested).", facts)
        self.assertIn(f"May belong with: {ids['beta']} (beta: same main page and same page suggested).", facts)
        self.assertEqual(self.family("mat")["may_belong_with"], [])

    def test_supports_leave_out_messages_and_other_pages(self):
        self.build(("desk", f"{SITE}/desks", 2, 100, 8), ("desk height", f"{SITE}/guide", 1, 50, 4), ("desk oak", f"{SITE}/desks", 1, 40, 4),
                   page=True, texts={"a": ["desk order 1234567", "desk pine"]})
        target = next(t for t in self.json("03_plan.template.json")["targets"] if t["label"] == "desk")
        names = {k["id"]: k["text"] for k in self.json("02_keywords.json")["keywords"]}
        self.assertEqual([names[i] for i in target["supports"]], ["desk oak", "desk pine"])
        first = self.text("02_facts.md").split("## Sources")[0]
        self.assertIn('1 phrase from a list held an address or a long number, so it is a message and no search: "desk order [number]"', first)

    def test_the_order(self):
        rows = [("desk", 1, 50, 2), ("desk mat", 1, 10, 5), ("desk leg", 1, 10, 5),      # keep, with strong footing
                ("alpha", 1, 900, 5), ("beta", 1, 5, 15), ("gamma", 1, 999, 40)]
        lines = ["oak desk", "oak desk aa", "oak desk bb", "oak desk cc", "zeta zed", "delta page", "thin one"]
        self.build(*rows, texts={"a": lines, "b": lines[:-1]}, pages=[f"{SITE}/x,Delta page,,"])
        families = self.json("02_keywords.json")["families"]
        self.assertEqual([f["label"] for f in families],
                         ["oak desk", "desk", "beta", "alpha", "zeta zed", "gamma", "delta page", "thin one"])
        oak = self.family("oak desk")
        self.assertEqual((oak["footing"], oak["parent_footing"]), ("none", "strong"))
        self.assertIn('The site holds 3 first-page places in the broader family "desk"', oak["because"])
        self.assertIn('Footing of the broader family "desk": strong', self.text("02_facts.md"))
        row = next(r for r in self.rows("families.csv") if r["label"] == "oak desk")
        self.assertEqual((row["footing"], row["parent_footing"]), ("none", "strong"))
        self.assertIsNone(self.family("beta")["parent_footing"])

    def test_the_plan_size(self):
        self.build(("alpha", 1, 90, 5), ("beta", 1, 5, 15))
        self.measure("--force", "--plan-size", "1")
        self.assertEqual([t["label"] for t in self.json("03_plan.template.json")["targets"]], ["desk"])
        self.assertEqual([r["in_plan"] for r in self.rows("families.csv")], ["yes", "no", "no"])
        self.assertIn("# Not in the plan: 2", self.text("02_facts.md"))

    def test_the_template_supports_share_the_intent(self):
        self.build(texts={"a": [f"desk x{chr(97 + n)}" for n in range(10)] + ["best desk"]})
        target = self.json("03_plan.template.json")["targets"][0]
        self.assertEqual((target["intent"], len(target["supports"]), target["primary_text"]), ("unclear", 8, "desk"))
        self.assertEqual((target["decision"], target["fit"], target["priority"], target["serp"]), ("", "", None, None))


class SeedsFirst(Folder):
    """What the user asked about leads, however large the export is."""

    build = Suggested.build

    def export(self, *more, seeds=("desk",), args=()):
        self.build(*((f"other{n} thing{n}", 5, 900 - n, 12) for n in range(5)), *more, seeds=seeds, args=args)
        return self.json("02_keywords.json")["families"]

    def test_families_about_a_seed_lead(self):
        families = self.export(("oak desk", 0, 1, 90), seeds=("desk", "lamp"))
        self.assertEqual([(f["label"], f["about_seed"]) for f in families][:3], [("desk", True), ("lamp", True), ("other0 thing0", False)])
        self.assertEqual([r["about_seed"] for r in self.rows("families.csv")], ["yes"] * 2 + ["no"] * 5)
        facts = self.text("02_facts.md")
        self.assertIn("# Families about the seeds: 2\n", facts)
        self.assertIn("# Other families in the files: 5\n", facts)
        self.assertIn("hold none of the seeds", facts)

    def test_a_head_found_by_asking_about_a_seed_is_about_it(self):
        trends = self.write("t.csv", "TOP\nworkbench,50\n")
        families = self.export(args=("--trends-related", f"desk={trends}"))
        self.assertEqual({f["label"] for f in families if f["about_seed"]}, {"desk", "workbench"})
        self.assertEqual({f["label"] for f in families[:2]}, {"desk", "workbench"})
        self.assertTrue(kr.about_seed({"seed": None, "suggested_for": ["desk"], "trends": []}))
        self.assertFalse(kr.about_seed({"seed": None, "suggested_for": [], "trends": []}))

    def test_the_family_of_a_seed_is_always_in_the_plan(self):
        self.export(seeds=("desk", "lamp", "rug"))
        for size, planned in (("1", ["desk", "lamp", "rug"]), ("4", ["desk", "lamp", "rug", "other0 thing0"])):
            self.measure("--force", "--plan-size", size)
            self.assertEqual([t["label"] for t in self.json("03_plan.template.json")["targets"]], planned)

    def test_many_families_outside_the_plan_are_pointed_out(self):
        self.export()
        self.assertIn("4 of 6 families are outside the plan", self.measure("--force", "--plan-size", "2"))
        self.assertNotIn("outside the plan", self.measure("--force", "--plan-size", "3"))


class SitePages(Folder):
    def test_candidates_by_title_then_heading(self):
        rows = [f"{SITE}/long-address,Standing desk,,", f"{SITE}/b,Desk | Standing,,", f"{SITE}/oak-lamp,Things,,Chair mat; Sofa"]
        self.collect(seeds=("standing desk", "oak lamp", "chair mat", "sofa mat"))
        self.measure("--pages", self.write("p.csv", "url,title,h1,headings\n" + "\n".join(rows) + "\n"))
        found = {k["text"]: (k["candidate_page"], k["candidate_by"]) for k in self.json("02_keywords.json")["keywords"]}
        self.assertEqual(found, {"standing desk": (f"{SITE}/b", "title"), "oak lamp": (f"{SITE}/oak-lamp", "heading"),
                                 "chair mat": (f"{SITE}/oak-lamp", "heading"), "sofa mat": (None, None)})

    def test_on_page_values_and_loose_addresses(self):
        file = self.write("q.csv", queries(("standing desk", "http://www.example.com/desks/", 1, 20, 5), page=True))
        self.collect("--gsc-queries", file)
        self.measure("--pages", self.write("p.csv", f"url,title,h1\n{SITE}/desks,Standing desks,Our range\n"))
        k = self.keyword("standing desk")
        self.assertEqual(k["current_page"], f"{SITE}/desks")
        self.assertIsNone(k["candidate_page"])
        self.assertEqual((k["on_page"]["title"], k["on_page"]["h1"], k["on_page"]["address"]), (True, False, False))
        self.assertEqual(len(self.json("02_keywords.json")["pages"]), 1)

    def crawl_site(self):
        self.answers = {
            f"{SITE}/": f'<title>Home</title><body><main><h1>Welcome</h1><a href="{SITE}/desks">desks</a></main></body>',
            f"{SITE}/desks": "<title>Standing desks</title><body><main><h1>Desks</h1><h2>Oak legs</h2></main></body>"}

    def test_a_crawl(self):
        self.crawl_site()
        self.collect(seeds=("standing desk", "oak legs"))
        out = self.measure("--site", SITE)
        self.assertIn("Either these pages are short, or the site builds its text with JavaScript", out)
        self.assertIn("It does not know what you sell.", self.text("02_facts.md"))
        self.assertEqual(self.keyword("standing desk")["candidate_page"], f"{SITE}/desks")
        self.assertEqual(self.keyword("oak legs")["candidate_by"], "heading")
        self.assertTrue(all(method in ("GET", "HEAD") for method, _, _ in self.asked))

    def test_the_folder_of_an_audit(self):
        self.crawl_site()
        with contextlib.redirect_stdout(io.StringIO()):
            crawl = sitecrawl.Crawler(f"{SITE}/", fetch=self.fetch, sleep=self.slept.append, delay=0).run()
        os.mkdir(self.path("audit"))
        self.write("audit/01_crawl.json", json.dumps(crawl))
        self.collect()
        self.measure("--audit", self.path("audit"))
        self.assertEqual(self.keyword("standing desk")["candidate_page"], f"{SITE}/desks")

    def test_refusals(self):
        self.collect()
        base = ("measure", "--out", self.out)
        file = self.write("p.csv", "url,title\n")
        self.assertIn("one of --site, --audit and --pages", self.refused(*base, "--site", SITE, "--pages", file))
        self.assertIn("No page with content", self.refused(*base, "--pages", file))
        self.assertIn("--audit needs", self.refused(*base, "--audit", self.dir))
        self.assertIn("regular expression", self.refused(*base, "--pages", file, "--include", "("))
        self.assertIn("Run the collect step first", self.refused("measure", "--out", self.path("none")))


# ---------------------------------------------------------------------------

class Plan(Folder):
    """A small finished measure step: desk on page one, lamp far down, and two families without a page."""

    def setUp(self):
        super().setUp()
        rows = [("desk", f"{SITE}/desk", 5, 100, 6), ("desk mat", f"{SITE}/desk", 1, 40, 8), ("lamp", f"{SITE}/lamp", 1, 60, 30)]
        lists = self.write("a.txt", "how to clean a desk\ndesk oak\nsofa bed\nsofa bed jobs\nrug wool\n")
        self.collect("--gsc-queries", self.write("q.csv", queries(*rows, page=True)), "--list", f"a={lists}", seeds=("desk", "lamp"))
        self.measure()
        self.ids = {k["text"]: k["id"] for k in self.json("02_keywords.json")["keywords"]}
        self.plan = self.json("03_plan.template.json")
        self.target = {t["label"]: t for t in self.plan["targets"]}
        for t in self.plan["targets"]:
            t.update(decision="skip", fit="core", note="not now")
        self.set("desk", decision="improve", priority=1, page_type="category page", first_step="Rewrite the title",
                 intent="commercial", serp={"looked_on": "2026-12-20", "seen": "shop pages", "questions": ["How high?"]})

    def set(self, label, **fields):
        self.target[label].update(fields)

    def new(self, label, **fields):
        self.set(label, **{**dict(decision="new", priority=2, page_type="guide", first_step="Write an outline",
                                  intent="informational", note=""), **fields})

    def extra(self, *texts, **fields):
        self.plan["extra_targets"].append({
            "label": "extra", "decision": "new", "fit": "core", "intent": "informational", "page_type": "guide", "priority": 3,
            "first_step": "Write", "primary": self.ids[texts[0]], "keywords": [self.ids[t] for t in texts], **fields})

    def finalize(self):
        self.write("run/03_plan.json", json.dumps(self.plan))
        return self.ok("finalize", "--out", self.out)

    def refusal(self, *parts, problems=1):
        self.write("run/03_plan.json", json.dumps(self.plan))
        err = self.refused("finalize", "--out", self.out)
        for part in parts:
            self.assertIn(part, err)
        self.assertEqual(err.count("\n  - "), problems, err)
        self.assertFalse(os.path.exists(os.path.join(self.out, "04_summary.json")))


class Refusals(Plan):
    def test_another_run(self):
        self.plan["facts_id"] = "x"
        self.refusal("another run of measure")

    def test_a_missing_family(self):
        self.plan["targets"] = [t for t in self.plan["targets"] if t["label"] != "lamp"]
        self.refusal("(lamp): no entry in the plan")

    def test_a_family_listed_twice(self):
        self.plan["targets"].append(dict(self.target["lamp"]))
        self.refusal("listed more than once")

    def test_an_unknown_family(self):
        self.plan["targets"].append({**self.target["lamp"], "family": "f99"})
        self.refusal("f99: there is no such family")

    def test_an_unknown_keyword(self):
        self.target["desk"]["supports"] = ["k9999"]
        self.refusal("supports names k9999")

    def test_an_unknown_decision(self):
        self.set("lamp", decision="maybe")
        self.refusal("decision is 'maybe'")

    def test_an_unknown_fit(self):
        self.set("lamp", fit="")
        self.refusal("fit is blank")

    def test_off_is_only_for_skip(self):
        self.set("desk", fit="off")
        self.refusal("must be skip, not improve")

    def test_no_primary(self):
        self.set("desk", primary="")
        self.refusal("improve needs a primary")

    def test_a_keyword_in_two_targets(self):
        self.new("lamp", decision="improve", supports=[self.ids["desk mat"]])
        self.target["desk"]["supports"] = [self.ids["desk mat"]]
        self.refusal("(desk mat) is placed twice, in")

    def test_a_keyword_twice_in_one_target(self):
        self.target["desk"]["supports"] = [self.ids["desk"]]
        self.refusal("(desk) is placed twice, both times in")

    def test_a_keyword_in_two_extra_targets(self):
        self.extra("rug wool")
        self.extra("rug wool")
        self.refusal("(rug wool) is placed twice, in x1 and in x2")

    def test_a_placed_keyword_that_is_excluded(self):
        self.target["desk"]["supports"] = [self.ids["desk mat"]]
        self.plan["exclude"] = [{"contains": "mats", "reason": "other"}]
        self.refusal("left out by the exclude entry")

    def test_improve_without_a_page(self):
        self.set("desk", page="")
        self.refusal("improve needs page")

    def test_keep_with_an_unknown_page(self):
        self.set("lamp", decision="keep", page=f"{SITE}/other")
        self.refusal("is not among the 2 pages known")

    def test_new_with_a_known_page(self):
        self.new("lamp", page="http://www.example.com/lamp/")
        self.refusal("a page the site has")

    def test_two_targets_for_one_page(self):
        self.set("lamp", decision="keep", page=f"{SITE}/desk")
        self.refusal("name the same page")

    def test_missing_fields_of_the_work(self):
        for field, value, text in (("priority", None, "priority of 1, 2 or 3"), ("priority", 4, "priority of 1, 2 or 3"),
                                   ("page_type", "", "needs page_type"),
                                   ("first_step", "", "needs first_step"), ("intent", "unclear", "intent is 'unclear'")):
            with self.subTest(field=field, value=value):
                self.new("lamp", decision="improve", **{field: value})
                self.refusal(text)

    def test_the_results_page_for_priority_one(self):
        for serp, text in ((None, "priority 1 needs serp"), ({}, "priority 1 needs serp"), ({"seen": "x"}, "looked_on and seen"),
                           ({"looked_on": "today", "seen": "x"}, "is not a date"), ("yes", "looked_on and seen")):
            with self.subTest(serp=serp):
                self.set("desk", serp=serp)
                self.refusal(text)

    def test_merge(self):
        self.new("lamp", decision="improve")
        name = {label: t["family"] for label, t in self.target.items()}
        for into, text in (("", "needs merge_into"), (name["rug wool"], "names the target itself"), ("f99", "no such target"),
                           (name["sofa bed"], "whose decision is skip")):
            with self.subTest(into=into):
                self.set("rug wool", decision="merge", merge_into=into)
                self.refusal(text)
        self.set("sofa bed", decision="later")
        self.set("rug wool", merge_into=name["sofa bed"])
        self.refusal("whose decision is later")
        self.set("sofa bed", decision="merge", merge_into=name["desk"])
        self.refusal("whose decision is merge")

    def test_skip_and_later_need_a_note(self):
        for decision in ("skip", "later"):
            self.set("lamp", decision=decision, note=" ")
            self.refusal(f"{decision} needs a note")

    def test_exclude_entries(self):
        for entry, text in (({"reason": "x"}, "contains is missing"), ({"contains": "jobs"}, "reason is missing"),
                            ({"contains": "the", "reason": "x"}, "never compared")):
            with self.subTest(entry=entry):
                self.plan["exclude"] = [entry]
                self.refusal(text)

    def test_an_exclude_entry_that_drops_too_much(self):
        for t in self.plan["targets"]:
            t.update(decision="skip", note="x", primary="", supports=[])
        self.set("desk", serp=None, priority=None)
        self.plan["exclude"] = [{"contains": "desk", "reason": "x"}]
        self.finalize()                                                     # 4 of 8 keywords is half, not more
        os.remove(os.path.join(self.out, "04_summary.json"))
        data = self.json("02_keywords.json")
        data["keywords"].pop()
        self.write("run/02_keywords.json", json.dumps(data))
        self.refusal("drops 4 of 7 keywords")

    def test_extra_targets_need_a_label_and_keywords(self):
        self.extra("rug wool", label="")
        self.refusal("needs a label")
        self.plan["extra_targets"] = []
        self.extra("rug wool", keywords=[])
        self.refusal("needs keywords")

    def test_every_problem_is_listed_at_once(self):
        self.set("lamp", note="")
        self.set("desk", page="", first_step="")
        self.refusal("3 problems", problems=3)

    def test_no_plan_yet(self):
        self.assertIn("Copy 03_plan.template.json", self.refused("finalize", "--out", self.out))


class Finished(Plan):
    def status(self, text):
        return next(r for r in self.rows("keyword-sheet.csv") if r["keyword"] == text)

    def test_the_files(self):
        self.target["desk"]["supports"] = [self.ids["desk mat"]]
        self.new("rug wool", page="/rugs")
        out = self.finalize()
        self.assertIn("improve 1", out)
        rows = self.rows("keyword-map.csv")
        self.assertEqual([(r["keyword"], r["role"], r["page"], r["is_target_page"]) for r in rows],
                         [("desk", "primary", f"{SITE}/desk", "yes"), ("desk mat", "support", f"{SITE}/desk", "yes"),
                          ("rug wool", "primary", f"new page: {SITE}/rugs", "")])
        targets = self.rows("targets.csv")
        self.assertEqual([t["decision"] for t in targets], ["improve", "new", "skip", "skip", "skip"])
        self.assertEqual((targets[0]["results_page_looked_at"], targets[0]["supports"], targets[0]["footing"]),
                         ("2026-12-20", "1", "some"))
        self.assertIn("parent_footing", targets[0])
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "briefs"))), ["01-desk.md", "02-rug-wool.md"])
        self.assertEqual((self.status("lamp")["status"], self.status("lamp")["status_note"]), ("skipped", "not now"))
        self.assertEqual((self.status("desk oak")["status"], self.status("desk mat")["status"]), ("not placed", "support"))
        summary = self.text("04_summary.md")
        for heading in ("Sources", "Decisions", "The keyword map", "Skipped", "Limits"):
            self.assertIn(f"## {heading}", summary)

    def test_the_brief(self):
        self.target["desk"]["supports"] = [self.ids["desk mat"]]
        self.new("rug wool")
        self.finalize()
        brief = self.text("briefs/01-desk.md")
        for part in (f"# Improve {SITE}/desk for: desk", "| primary | desk | no figure | 100 | 5 | 6.0 | page one |",
                     "Google Ads", "That is the page this brief is about", "was not read for this plan", "Footing some",
                     "Looked at on 2026-12-20: shop pages", "- How high?", "- how to clean a desk", "difficulty score",
                     "90 days after that", "--previous"):
            self.assertIn(part, brief)
        other = self.text("briefs/02-rug-wool.md")
        self.assertIn("# New page for: rug wool", other)
        self.assertIn("The results page was not looked at", other)
        self.assertIn("not in the Search Console export", other)
        self.assertNotIn("## When", other)

    def test_merge_and_exclude(self):
        self.set("rug wool", decision="merge", merge_into=self.target["desk"]["family"])
        self.target["desk"]["supports"] = []
        self.plan["exclude"] = [{"contains": "sofa job", "reason": "people looking for work"}, {"contains": "zebra", "reason": "x"}]
        out = self.finalize()
        self.assertEqual((self.status("rug wool")["status"], self.status("rug wool")["target"]),
                         ("support", self.target["desk"]["family"]))
        self.assertEqual((self.status("sofa bed jobs")["status"], self.status("sofa bed jobs")["status_note"]),
                         ("excluded", "sofa job: people looking for work"))
        self.assertEqual(self.status("sofa bed")["status"], "skipped")
        self.assertIn('"zebra" matches no keyword', out)
        self.assertEqual([t["decision"] for t in self.rows("targets.csv")][-1], "merge")

    def test_an_extra_target_takes_its_keywords_along(self):
        self.target["desk"]["supports"] = [self.ids["desk mat"], self.ids["desk oak"]]
        self.extra("desk oak", "sofa bed")
        self.finalize()
        self.assertEqual(self.status("desk oak")["target"], "x1")
        self.assertEqual((self.status("sofa bed")["status"], self.status("desk mat")["target"]),
                         ("support", self.target["desk"]["family"]))
        extra = next(t for t in self.json("04_summary.json")["targets"] if t["target"] == "x1")
        self.assertEqual((extra["parent_label"], extra["footing"]), ("desk", "none"))

    def test_priority_comes_before_the_order(self):
        self.new("rug wool", priority=1, serp="not looked")
        self.set("desk", priority=2)
        self.new("lamp", decision="keep", priority=None)
        out = self.finalize()
        self.assertEqual([t["label"] for t in self.rows("targets.csv")][:3], ["rug wool", "desk", "lamp"])
        self.assertIn("results page was not looked at", out)

    def test_cautions(self):
        self.new("rug wool")
        self.set("lamp", page=f"{SITE}/desk")
        self.new("lamp", decision="improve", page=f"{SITE}/desk")
        self.set("desk", page=f"{SITE}/lamp")
        out = self.finalize()
        self.assertIn('"rug wool" is a new page with no footing and unknown demand', out)
        self.assertIn(f"Google shows {SITE}/lamp for it", out)
        self.assertNotIn("have priority 1", out)

    def summary_target(self, name):
        return next(t for t in self.json("04_summary.json")["targets"] if t["target"] == name)

    def test_figures_come_from_the_keywords_a_target_ends_with(self):
        f = self.target["desk"]["family"]
        self.target["desk"]["supports"] = [self.ids["desk oak"]]
        self.extra("desk mat")
        self.plan["exclude"] = [{"contains": "clean", "reason": "advice"}]
        self.finalize()
        row = {r["target"]: r for r in self.rows("targets.csv")}
        fields = ("keywords", "gsc_impressions", "gsc_clicks", "best_position", "on_page_one")
        self.assertEqual([row[f][c] for c in fields], ["2", "100", "5", "6.0", "1"])
        self.assertEqual([row["x1"][c] for c in fields], ["1", "40", "1", "8.0", "1"])
        line = "2 more searches of this family are not on this page: 1 in target x1, 1 excluded."
        self.assertEqual((self.summary_target(f)["elsewhere"], self.summary_target(f)["gsc_impressions"]), (line, 100))
        self.assertIn(line, self.text("04_summary.md"))
        brief = self.text("briefs/01-desk.md")
        self.assertIn(line, brief)
        self.assertIn("on page one or better for 1 of this page's 2 searches", brief)
        self.assertEqual(self.summary_target("x1")["elsewhere"], "")

    def test_strong_footing_leaves_with_its_keywords(self):
        strong = [{"text": str(n), "ads_low": None, "ads_high": None, "kinds": [], "demand": "low", "gsc_impressions": 20,
                   "gsc_clicks": 1, "gsc_position": 5.0, "gsc_row": True, "state": "page one"} for n in range(3)]
        self.assertEqual([kr.evidence_of(strong[:n], True, strong[0])["footing"] for n in (3, 2, 0)], ["strong", "some", "none"])

    def test_a_merged_target_brings_its_figures(self):
        self.set("lamp", decision="merge", merge_into=self.target["desk"]["family"])
        self.target["desk"]["supports"] = []
        self.finalize()
        self.assertEqual((self.summary_target(self.target["desk"]["family"])["gsc_impressions"],
                          self.summary_target(self.target["lamp"]["family"])["gsc_impressions"]), (160, 60))

    def test_a_skipped_target_keeps_what_is_left(self):
        self.extra("lamp")
        self.set("lamp", decision="later")
        self.finalize()
        lamp = self.summary_target(self.target["lamp"]["family"])
        self.assertEqual((lamp["keywords"], lamp["demand"], lamp["gsc_impressions"], lamp["footing"]), (0, "unknown", None, "none"))
        self.assertIn("1 more search of this family is not in this target: 1 in target x1", lamp["elsewhere"])

    def test_the_intent_of_the_plan_stands_in_the_map(self):
        self.target["desk"]["supports"] = [self.ids["how to clean a desk"]]
        self.finalize()
        self.assertEqual([(r["intent"], r["intent_by_words"]) for r in self.rows("keyword-map.csv")],
                         [("commercial", "unclear"), ("commercial", "informational")])
        self.assertEqual(self.status("how to clean a desk")["intent"], "informational")

    def test_why_a_keyword_is_not_placed(self):
        self.target["desk"]["supports"] = []
        self.finalize()
        self.assertEqual(self.status("desk mat")["status_note"],
                         f"in family {self.target['desk']['family']}, which is in the plan, but not listed as primary or support")
        self.assertEqual([kr.why_not_placed({"family": "f31", "in_plan": False, "keywords": n}) for n in (4, 1)],
                         ["family f31 is outside the plan", "stands alone, in no family"])

    def test_the_list_in_numbers(self):
        self.finalize()
        counts, summary = self.json("04_summary.json")["list"], self.text("04_summary.md")
        self.assertEqual((counts["keywords"], counts["brand"], counts["top"], counts["page one"], counts["far"], counts["not seen"]),
                         (8, 0, 0, 2, 1, 5))
        self.assertEqual(sum(counts["statuses"].values()), 8)
        self.assertIn("| Without brand: at the top or on page one | 2 |", summary)
        self.assertLess(summary.index("## The list in numbers"), summary.index("## Sources"))

    def test_the_heading_of_excludes(self):
        self.plan["exclude"] = [{"contains": "jobs", "reason": "people looking for work"}]
        self.finalize()
        self.assertIn("## Left out by an exclude rule", self.text("04_summary.md"))

    def test_masked_phrases_are_named_until_they_are_dealt_with(self):
        known = [{"id": "k1", "text": "order [number]"}, {"id": "k2", "text": "mail [email]"}, {"id": "k3", "text": "desk"}]
        data = {"keywords": known, "warnings": ["first", kr.masked_warning(known), "last"]}

        def left(*names):
            return kr.warnings_left(data, {k["id"]: {"status": s} for k, s in zip(known, names)})
        self.assertEqual(left("excluded", "skipped", "primary"), ["first", "last"])
        first, middle, last = left("excluded", "not placed", "primary")
        self.assertIn('1 phrase from a list held an address or a long number, so it is a message and no search: "mail [email]"', middle)
        self.assertEqual(left("support", "primary", "primary"), data["warnings"])

    def test_old_briefs_are_taken_away(self):
        self.finalize()
        self.write("run/briefs/notes.md", "mine")
        self.new("rug wool", priority=1, serp="not looked")
        self.set("desk", priority=3)
        self.finalize()
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "briefs"))), ["01-rug-wool.md", "02-desk.md", "notes.md"])


class Cautions(unittest.TestCase):
    """The warnings of finalize at their edges, on bare targets."""

    def cautions(self, *targets, keywords=(), status=None):
        known = [{"id": "k1", "text": "desk", "current_page": None, "demand": "low"}, *keywords]
        full = [{"id": f"t{n}", "label": f"t{n}", "decision": "new", "priority": 2, "page": "", "serp": None, "primary": "k1",
                 **t, "numbers": {"footing": "some", "parent_footing": None, "demand": "low", **t.get("numbers", {})}}
                for n, t in enumerate(targets)]
        placed = {**{k["id"]: {"status": "primary"} for k in known}, **(status or {})}
        return " ".join(kr.plan_cautions(full, {"keywords": known}, placed, [])[0])

    def test_too_many_first_priorities(self):
        def with_first(first, total):
            return "have priority 1" in self.cautions(*({"priority": 1 if n < first else 2} for n in range(total)))
        self.assertTrue(with_first(3, 6))
        self.assertFalse(with_first(2, 6))
        self.assertFalse(with_first(5, 5))

    def test_a_new_page_without_ground(self):
        def warned(**numbers):
            return "no footing" in self.cautions({"numbers": {"footing": "none", "demand": "unknown", **numbers}})
        self.assertTrue(warned())
        self.assertTrue(warned(footing="unknown", parent_footing="unknown"))
        self.assertTrue(warned(parent_footing="some"))
        self.assertFalse(warned(parent_footing="strong"))
        self.assertFalse(warned(demand="low"))
        self.assertFalse(warned(footing="some"))

    def test_strong_keywords_without_a_place(self):
        strong = {"id": "k2", "text": "rug", "current_page": None, "demand": "high", "gsc_impressions": 1, "ads_low": 1, "kinds": []}
        for status, warned in (("not placed", True), ("later", False), ("skipped", False), ("excluded", False), ("brand", False)):
            text = self.cautions(keywords=[strong], status={"k2": {"status": status, "target": "t0"}})
            self.assertEqual("with high demand" in text, warned, status)
            self.assertEqual("1 keyword with high demand has no place in the plan" in text, warned)
            self.assertEqual("Place it, exclude it, or leave it out on purpose" in text, warned)


class Previous(Plan):
    def test_changes(self):
        self.assertEqual([kr.change_of(*pair, True) for pair in (
            (None, 5), (5, None), (None, None), (8, 6), (8, 6.1), (6, 8), (6, 7.9))],
            ["appeared", "gone", "not in either", "better", "level", "worse", "level"])
        self.assertEqual(kr.change_of(5, None, False), "not known")

    def test_what_got_worse_or_is_gone_is_read_first(self):
        row = {"target": "f01", "label": "desks", "primary": "desk", "position_then": 6.0, "position_now": 9.0, "page_shown_now": None,
               "target_page": "a", "is_target_page": None}
        worse, gone, level = (kr.change_warnings({"rows": [{**row, "change": c}]}) for c in ("worse", "gone", "level"))
        self.assertEqual(worse, ['Since the last research, target f01 "desks", keyword "desk": worse, from position 6.0 to 9.0.'])
        self.assertIn("gone. It was at position 6.0", gone[0])
        self.assertEqual(level, [])

    def test_a_second_run(self):
        self.new("rug wool")
        self.finalize()
        first, self.out = self.out, self.path("second")
        file = self.write("q2.csv", queries(("desks", f"{SITE}/other", 9, 200, 3.9), ("rug wool", f"{SITE}/rug", 1, 5, 40), page=True))
        self.collect("--gsc-queries", file, seeds=("desk",))
        self.measure("--previous", first)
        rows = {r["primary"]: r for r in self.rows("changes.csv")}
        self.assertEqual(set(rows), {"desk", "rug wool"})
        desk = rows["desk"]
        self.assertEqual((desk["change"], desk["position_then"], desk["position_now"], desk["clicks_then"], desk["clicks_now"],
                          desk["impressions_then"], desk["impressions_now"], desk["page_shown_now"], desk["is_target_page"]),
                         ("better", "6.0", "3.9", "5", "9", "100", "200", f"{SITE}/other", "no"))
        self.assertEqual(rows["rug wool"]["change"], "appeared")
        facts = self.text("02_facts.md")
        headings = [l for l in facts.splitlines() if l.startswith("## ")]
        self.assertEqual(headings[:3], ["## Read this first", "## Since the last research", "## Sources"])
        self.assertIn(f"Google now shows {SITE}/other, not the target page {SITE}/desk.", facts.split("## Since")[0])
        self.assertIn("may cover different periods", facts)
        self.assertIn("Run the finalize step first", self.refused("measure", "--out", self.out, "--force", "--previous", self.dir))


if __name__ == "__main__":
    unittest.main()
