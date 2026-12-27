"""Tests for cluster_map.py. Run: python3 -m unittest discover -p 'test_*.py'

Everything runs offline: a fake fetch function gives canned pages, and nothing sleeps. All names are invented.
"""
import contextlib
import csv
import io
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cluster_map as cm  # noqa: E402
import sitecrawl  # noqa: E402

SITE = "https://example.com"
NOW = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
DESK = ["standing desk", "standing desk converter", "best standing desk converter", "standing desk converter for laptop",
        "cheap standing desk converter", "standing desk mat", "best standing desk mat", "thick standing desk mat",
        "standing desk mat for tiles", "standing desk height"]


def queries(*rows, page=True):
    """A Search Console queries export: (query, page, clicks, impressions, position), or without the page."""
    lines = ["Query,Page,Clicks,Impressions,CTR,Position" if page else "Top queries,Clicks,Impressions,CTR,Position"]
    for row in rows:
        *names, clicks, impressions, position = row
        if page:
            names[1] = SITE + names[1]
        lines.append(",".join([*names, str(clicks), str(impressions), "0%", str(position)]))
    return "\n".join(lines) + "\n"


def html(title, *links, menu=(), h1="", head="", text="word " * 60):
    """A page. A link is a path, or (path, anchor, attributes)."""
    def anchor(link):
        path, name, attributes = link if isinstance(link, tuple) else (link, f"about {link.strip('/') or 'home'}", "")
        return f'<a href="{path}" {attributes}>{name}</a>'
    return (f"<html><head><title>{title}</title>{head}</head><body><nav>{' '.join(map(anchor, menu))}</nav><main><h1>{h1 or title}</h1>"
            f"<p>{text} {' '.join(map(anchor, links))}</p></main></body></html>")


def results(*lists, columns="keyword,url"):
    """A sheet of results pages from (keyword, [address, ...]) pairs."""
    return "\n".join([columns] + [f"{keyword},{url}" for keyword, urls in lists for url in urls]) + "\n"


def urls(*names):
    return [f"https://{n}.example/" for n in names]


class Folder(unittest.TestCase):
    """A folder for each test, and the commands with a fake network."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.dir, self.out = holder.name, os.path.join(holder.name, "run")
        self.asked, self.site = [], {}

    def path(self, name):
        return os.path.join(self.dir, name)

    def write(self, name, content):
        with open(self.path(name), "w", encoding="utf-8") as f:
            f.write(content)
        return self.path(name)

    def fetch(self, url, method="GET", headers=None, timeout=20, max_bytes=0):
        self.asked.append((method, url))
        page = self.site.get(url[len(SITE):]) if url.startswith(SITE) else None
        kind = {"content-type": "text/html; charset=utf-8"}
        if page is None:
            return sitecrawl.Response(url=url, status=404, headers=kind)
        if page.startswith("/"):
            return sitecrawl.Response(url=url, status=301, headers={"location": SITE + page})
        return sitecrawl.Response(url=url, status=200, headers=kind, body=page.encode())

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cm.main(list(args), fetch=self.fetch, sleep=lambda s: None, now=lambda: NOW)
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

    def collect(self, texts=(), *args, gsc=None):
        if texts:
            args = ("--keywords", self.write("list.txt", "\n".join(texts)), *args)
        if gsc:
            args = (*args, "--gsc-queries", self.write("gsc.csv", gsc))
        return self.ok("collect", "--out", self.out, "--force", *args)

    def measure(self, *args):
        return self.ok("measure", "--out", self.out, "--delay", "0", "--force", *args)

    def pages(self, *rows):
        """--pages with rows of (path, title)."""
        return "--pages", self.write("pages.csv", "url,title\n" + "".join(f"{SITE}{path},{title}\n" for path, title in rows))

    def json(self, name, folder=None):
        with open(os.path.join(folder or self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return f.read()

    def rows(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def keyword(self, text, name=cm.MAP_FILE):
        return next(k for k in self.json(name)["keywords"] if text in [s["text"] for s in k["spellings"]])

    def cluster(self, label):
        return next(c for c in self.json(cm.MAP_FILE)["clusters"] if c["label"] == label)

    def pair(self, a, b):
        return next((p for p in self.json(cm.MAP_FILE)["pairs"] if {p["label_a"], p["label_b"]} == {a, b}), None)

    def first(self):
        """The warnings of the facts file."""
        return " ".join(self.json(cm.MAP_FILE)["warnings"])


# ---------------------------------------------------------------------------

class Collect(Folder):
    def test_a_list_and_its_label(self):
        self.collect(["- standing desk", "Standing Desks", "a desk mat"])
        data = self.json(cm.KEYWORDS_FILE)
        self.assertEqual([k["text"] for k in data["keywords"]], ["standing desk", "a desk mat"])
        self.assertEqual(data["keywords"][0]["kinds"], ["list"])
        self.assertEqual([s["text"] for s in data["keywords"][0]["spellings"]], ["standing desk", "standing desks"])

    def test_masked_and_long_lines_are_counted(self):
        out = self.collect(["mail anna@shop.example about desk", "desk order 12345678", " ".join(["desk"] * 13)])
        self.assertIn("1 line of more than 12 words dropped", out)
        self.assertIn("masked in 2 lines", out)
        self.assertNotIn("anna", self.text(cm.KEYWORDS_FILE))
        self.assertNotIn("12345678", self.text(cm.KEYWORDS_FILE))

    def test_a_sheet_with_and_without_figures(self):
        planner = self.write("planner.csv", "Report\n\nKeyword,Min search volume,Max search volume\nstanding desk,1K,10K\ndesk mat,,\n")
        other = self.write("other.csv", "keyword,volume\nstanding desk,1.3K\ndesk lamp,90\n")
        plain = self.write("plain.csv", "keyword;note\ndesk shelf;x\n")
        self.collect((), "--keywords", f"google-ads={planner}", f"tool={other}", plain)
        k = self.keyword("standing desk", cm.KEYWORDS_FILE)
        self.assertEqual((k["ads_low"], k["ads_high"], k["monthly_sheet"]), (1000, 10000, "google-ads"))
        self.assertEqual(k["kinds"], ["google ads figures", "tool"])
        lamp = self.keyword("desk lamp", cm.KEYWORDS_FILE)
        self.assertEqual((lamp["monthly_high"], lamp["monthly_sheet"], lamp["ads_high"]), (90, "tool", None))
        self.assertIsNone(self.keyword("desk mat", cm.KEYWORDS_FILE)["monthly_high"])
        self.assertEqual(self.keyword("desk shelf", cm.KEYWORDS_FILE)["kinds"], ["plain"])

    def test_search_console_alone(self):
        self.collect(gsc=queries(("standing desk", "/a", 3, 40, 4.2), ("standing desk", "/b", 1, 60, 8)))
        k = self.keyword("standing desk", cm.KEYWORDS_FILE)
        self.assertEqual((k["gsc_impressions"], k["gsc_clicks"], k["gsc_position"], k["state"]), (100, 4, 8.0, "page one"))       # the position of the page shown most

    def test_refused_combinations(self):
        gsc = self.write("gsc.csv", queries(("desk", "/", 1, 1, 1)))
        self.assertIn("Give the export to the keyword research", self.refused(
            "collect", "--out", self.out, "--research", self.dir, "--gsc-queries", gsc))
        self.assertIn("There is no list", self.refused("collect", "--out", self.out))
        self.assertIn("no 02_keywords.json", self.refused("collect", "--out", self.out, "--research", self.dir))
        self.write(cm.KEYWORDS_FILE, "{}")
        self.assertIn("Run the measure step", self.refused("collect", "--out", self.out, "--research", self.dir))
        self.assertFalse(os.path.exists(self.out))

    def test_a_folder_of_another_tool(self):
        for name, content, words in (("02_facts.json", '{"tool": "content-gap-analysis"}', "made by content-gap-analysis"),
                                     ("01_keywords.json", '{"tool": "seo-topic-cluster-map"}', "made by this tool, seo-topic-cluster-map")):
            self.write(name, content)
            self.assertIn(words, self.refused("collect", "--out", self.out, "--research", self.dir))

    def test_topic_names_are_checked(self):
        path = self.write("list.txt", "desk")
        for topics, words in ((["one two three four five"], "more than 4 words"), (["for the"], "holds only words"),
                              ([f"topic {n}" for n in range(11)], "at most 10")):
            self.assertIn(words, self.refused("collect", "--out", self.out, "--keywords", path, "--topics", *topics))

    def test_a_topic_name_is_no_evidence(self):
        self.collect(["desk mat"], "--topics", "standing desk")
        k = self.keyword("standing desk", cm.KEYWORDS_FILE)
        self.assertEqual((k["id"], k["is_topic"], k["kinds"]), ("k0001", True, []))

    def test_warnings(self):
        self.assertIn("a list, not a structure", self.collect(["desk"]))
        out = self.collect([f"desk {n}x" for n in range(30)])
        self.assertNotIn("not a structure", out)
        self.assertIn("no Search Console figures", out)

    def test_an_earlier_run_is_not_replaced(self):
        self.collect(["desk"])
        self.assertIn("--force", self.refused("collect", "--out", self.out, "--keywords", self.path("list.txt")))


class Research(Folder):
    """A run folder of the keyword research, as far as this tool reads it."""

    def research(self, plan=True):
        folder = self.path("kr")
        os.makedirs(folder, exist_ok=True)

        def keyword(i, text, seen, pages=(), **more):
            return {"id": i, "text": text, "words": text.split(), "is_seed": False, "is_brand": False,
                    "spellings": [{"text": text, "seen": seen}], "gsc_pages": list(pages), **more}
        search = {"source": "search console", "label": None, "impressions": 200, "clicks": 9, "position": 12.4, "counted_by": "page",
                  "pages": [{"url": SITE + "/old", "impressions": 200, "clicks": 9, "position": 12.4}]}
        keywords = [
            keyword("k0001", "standing desk", [{"source": "seed", "label": None}, search], [{"url": SITE + "/desks"}]),
            keyword("k0002", "desk mat", [{"source": "volumes", "label": "google-ads", "low": 100, "high": 1000, "months": {}}]),
            keyword("k0003", "nordhelm desk", [{"source": "suggestions", "label": None, "asked": "nordhelm"}])]
        page = {"url": SITE + "/desks", "title": "Desks", "h1": ["Desks"], "headings": [], "words": 90, "noindex": False, "read": True}
        data = {"tool": cm.RESEARCH_TOOL, "facts_id": "f1", "today": "2026-12-01", "seeds": ["standing desk"], "lang": "en",
                "brand": ["nordhelm"], "stopwords": [], "gsc_known": True, "site_root": SITE, "pages": [page], "keywords": keywords,
                "sources": [cm.source_row("Search Console", cm.SEARCH, "gsc.csv", rows=1, kept=1, at_row_limit=False, one_page=False)]}
        with open(os.path.join(folder, cm.RESEARCH_MEASURED), "w", encoding="utf-8") as f:
            json.dump(data, f)
        if plan:
            targets = [{"label": "standing desk", "decision": "improve", "page": SITE + "/desks", "page_type": "category page",
                        "intent": "commercial", "primary": {"id": "k0001"}, "supports": []},
                       {"label": "desk mat", "decision": "new", "page": SITE + "/mats", "page_type": "guide", "intent": "commercial",
                        "primary": {"id": "k0002"}, "supports": []}]
            with open(os.path.join(folder, cm.SUMMARY_FILE), "w", encoding="utf-8") as f:
                json.dump({"tool": cm.RESEARCH_TOOL, "facts_id": plan if isinstance(plan, str) else "f1", "targets": targets,
                           "excluded": [{"contains": "jobs", "reason": "work", "keywords": []}]}, f)
        return folder

    def test_with_its_plan(self):
        self.ok("collect", "--out", self.out, "--research", self.research())
        data = self.json(cm.KEYWORDS_FILE)
        self.assertEqual((data["topics"], data["brand"], data["gsc_known"], data["site_root"]), (["standing desk"], ["nordhelm"], True, SITE))
        first, mat, brand = data["keywords"]
        self.assertEqual((first["research_id"], first["research"]["decision"], first["research"]["role"]), ("k0001", "improve", "main"))
        self.assertEqual(first["gsc_pages"][0]["url"], SITE + "/desks")        # the redirect the research followed
        self.assertEqual((mat["ads_high"], brand["is_brand"]), (1000, True))
        self.measure()
        plan = self.json(cm.TEMPLATE_FILE)
        entry, mats = plan["clusters"][:2]
        self.assertEqual(plan["exclude"], [{"contains": "jobs", "reason": "work"}])
        self.assertEqual((entry["page"], entry["page_type"], entry["intent"]), (SITE + "/desks", "category page", "commercial"))
        self.assertIn("The keyword research decided improve", entry["because"][-1])
        self.assertEqual(self.cluster("standing desk")["page_by"], cm.BY_RESEARCH)
        self.assertEqual((mats["suggested"], mats["page"]), ("thin", SITE + "/mats"))
        self.assertEqual(self.asked, [])

    def test_without_a_plan(self):
        self.ok("collect", "--out", self.out, "--research", self.research(plan=False))
        self.assertTrue(all(k["research"] is None for k in self.json(cm.KEYWORDS_FILE)["keywords"]))

    def test_a_plan_of_other_facts_is_left_alone(self):
        self.assertIn("were not taken over", self.ok("collect", "--out", self.out, "--research", self.research(plan="old")))

    def test_with_a_further_list(self):
        self.ok("collect", "--out", self.out, "--research", self.research(), "--keywords", self.write("more.txt", "desk mats\ndesk lamp"))
        self.assertEqual(self.keyword("desk mat", cm.KEYWORDS_FILE)["kinds"], ["google ads figures", "more"])


class Tree(Folder):
    def tree(self):
        data = self.json(cm.MAP_FILE)
        return {c["label"]: [next(k["text"] for k in data["keywords"] if k["id"] == i) for i in c["keyword_ids"]] for c in data["clusters"]}

    def test_heads_members_and_parents(self):
        self.collect(DESK)
        self.measure()
        self.assertEqual(self.tree()["standing desk"], ["standing desk", "standing desk height"])
        self.assertEqual(len(self.tree()["standing desk converter"]), 4)
        mat, root = self.cluster("standing desk mat"), self.cluster("standing desk")
        self.assertEqual((mat["parent"], mat["topic"], root["parent"], root["cluster"]), ("c001", "t01", None, "c001"))
        self.assertFalse(self.json(cm.MAP_FILE)["topics"][0]["named"])

    def test_two_longer_forms_make_no_head(self):
        self.collect(["desk mat", "desk mat thick", "desk mat thin"])
        self.measure()
        self.assertEqual([c["topic"] for c in self.json(cm.MAP_FILE)["clusters"]], ["t00"] * 3)
        self.measure("--cluster-min", "2")
        self.assertEqual(list(self.tree()), ["desk mat"])

    def test_one_word_heads_only_as_a_topic(self):
        texts = ["desk", "desk mat", "desk lamp", "desk shelf"]
        self.collect(texts)
        self.measure()
        self.assertEqual(len(self.tree()), 4)
        self.collect(texts, "--topics", "desk")
        self.measure()
        self.assertEqual(list(self.tree()), ["desk"])

    def test_ties_go_to_impressions_and_are_named(self):
        texts = ["oak desk", "oak desk a1", "oak desk b1", "oak desk c1", "corner desk", "corner desk a1", "corner desk b1", "corner desk c1",
                 "oak corner desk"]
        self.collect(texts)
        self.measure()
        k = self.keyword("oak corner desk")
        self.assertEqual((k["cluster"], k["also_fits"]), (self.cluster("corner desk")["cluster"], [self.cluster("oak desk")["cluster"]]))
        self.collect(texts, gsc=queries(("oak desk", "/", 1, 20, 5)))
        self.measure()
        self.assertEqual(self.keyword("oak corner desk")["cluster"], self.cluster("oak desk")["cluster"])

    def test_the_brand_stays_outside(self):
        self.collect(DESK + ["nordhelm standing desk"], "--brand", "nordhelm")
        self.measure()
        self.assertEqual(self.keyword("nordhelm standing desk")["cluster"], "brand")
        self.assertNotIn("nordhelm standing desk", sum(self.tree().values(), []))

    def test_the_line_of_measure(self):
        self.collect(DESK + ["chair", "lamp"], "--topics", "standing desk")
        self.assertIn("12 keywords. 5 clusters: 3 in 1 topic and 2 outside every topic. 5 in the plan.", self.measure())
        self.collect(DESK)
        self.assertIn("3 clusters: 3 in 1 topic and none outside every topic.", self.measure())

    def test_the_order_of_ids(self):
        self.collect(DESK + ["oak lamp", "oak lamp a1", "oak lamp b1", "oak lamp c1", "chair"], "--topics", "office chair", "standing desk")
        self.measure()
        data = self.json(cm.MAP_FILE)
        self.assertEqual([(t["topic"], t["label"]) for t in data["topics"]], [
            ("t01", "office chair"), ("t02", "standing desk"), ("t03", "oak lamp"), ("t00", cm.LOOSE_LABEL)])
        self.assertEqual([c["label"] for c in data["clusters"]], [
            "office chair", "standing desk", "standing desk converter", "standing desk mat", "oak lamp", "chair"])

    def test_a_head_is_chosen_by_its_subject(self):
        things = ("converter", "mat", "riser")
        self.collect(["standing desk", "best standing desk", "best standing desk for tall people"] + [
            f"{w}standing desk {t}{x}" for t in things for w, x in (("", ""), ("best ", ""), ("", " a1"), ("", " b1"))],
            gsc=queries(("best standing desk riser", "/r", 1, 90, 24)))
        self.measure()
        tree = self.tree()
        self.assertEqual(set(tree), {"standing desk", "best standing desk", *(f"standing desk {t}" for t in things)})
        self.assertEqual(tree["best standing desk"], ["best standing desk", "best standing desk for tall people"])
        self.assertIn("best standing desk riser", tree["standing desk riser"])
        self.assertEqual(self.cluster("standing desk riser")["coverage"], "partly")
        self.assertEqual(self.keyword("best standing desk mat")["also_fits"], [])

    def test_a_hollow_head_is_none(self):
        self.collect(["standing desk"] + [f"{w}standing desk {t}" for w in ("", "best ") for t in ("mat", "mat a1", "mat b1", "mat c1")]
                     + ["best standing desk"])
        self.measure()
        self.assertEqual(self.tree()["standing desk"], ["standing desk", "best standing desk"])
        self.assertNotIn("best standing desk", self.tree())
        self.collect(["best standing desk", "best standing desk mat", "standing desk mat"] + [f"best standing desk mat {x}1" for x in "abc"])
        self.measure()
        self.assertEqual(self.cluster("best standing desk")["topic"], "t00")         # no head is left above it
        self.collect(["standing desk", "best standing desk", "best standing desk mat"], "--topics", "standing desk", "best standing desk",
                     "standing desk mat")
        self.measure()
        self.assertEqual(self.tree()["best standing desk"], ["best standing desk"])     # a topic name stays a head

    def test_one_subject_outside_every_topic_is_one_cluster(self):
        self.collect(["best ergonomic chair", "ergonomic chair", "ergonomic chair price", "office plant", "best price", "cheap"])
        self.measure()
        self.assertEqual({k: sorted(v) for k, v in self.tree().items()}, {
            "ergonomic chair": ["best ergonomic chair", "ergonomic chair", "ergonomic chair price"], "office plant": ["office plant"],
            "best price": ["best price"], "cheap": ["cheap"]})
        chair = self.cluster("ergonomic chair")
        self.assertEqual((chair["topic"], chair["keywords"], chair["suggested"]), ("t00", 3, "new"))

    def test_subject_words(self):
        lists, _ = cm.read_intent_words(None)
        for text, words in (("best standing desk", ["desk", "stand"]), ("how to adjust a desk near me", ["adjust", "desk"]),
                            ("what desk", ["desk"]), ("desk what", ["desk", "what"]), ("best price", [])):
            self.assertEqual(cm.subject_words(text, cm.Intents(lists), cm.Vocabulary([])), sorted(map(cm.fold, words)), text)
        self.collect(["desk", "gute desk"], "--intent-words", self.write("words.json", '{"commercial": ["gute"]}'))
        self.assertEqual(self.keyword("gute desk", cm.KEYWORDS_FILE)["subject_words"], ["desk"])

    def test_a_word_many_small_topics_share(self):
        self.collect(["oak footrest", "pine footrest"])
        self.measure()
        self.assertNotIn("separate clusters", self.first())
        texts = ["oak footrest", "pine footrests", "best ash footrest", "foam footrest", "foam footrest a1", "foam footrest b1",
                 "foam footrest c1"]
        self.collect(texts[:3])
        self.measure()
        self.assertIn('"footrest" stands in 3 separate clusters', self.first())
        self.assertIn('"footrest" added to --topics', self.first())
        self.collect(texts)
        self.measure()
        self.assertIn('"footrest" stands in 4 separate clusters', self.first())        # the root of a found topic counts
        self.assertIn("and 1 more", self.first())
        self.collect(texts[1:], "--topics", "foam footrest")
        self.measure()
        self.assertNotIn("separate clusters", self.first())                          # the named topic does not

    def test_a_head_that_fits_two_heads(self):
        self.collect([f"{w}{x}" for w in ("oak desk", "corner desk", "oak corner desk") for x in ("", " a1", " b1", " c1")])
        self.measure()
        self.assertIn(f"The cluster could also stand below {self.cluster('oak desk')['cluster']} \"oak desk\".", self.text(cm.FACTS_FILE))
        self.assertNotIn("Fits another cluster equally well", self.text(cm.FACTS_FILE))

    def test_a_named_topic_inside_another(self):
        self.collect(DESK, "--topics", "standing desk", "standing desk mat")
        self.measure("--plan-size", "1")
        self.assertEqual(self.cluster("standing desk mat")["parent"], "c001")
        self.assertTrue(self.cluster("standing desk mat")["in_plan"])
        self.assertIn("stands inside t01", self.first())


class Evidence(Folder):
    def test_figures_are_added_only_for_search_console(self):
        sheet = self.write("planner.csv", "keyword,volume\nstanding desk,100\nstanding desk height,900\nstanding desk oak,300\n")
        self.collect(["standing desk ash"], "--keywords", f"google-ads={sheet}", gsc=queries(
            ("standing desk", "/a", 2, 50, 12), ("standing desk height", "/a", 1, 9, 2), ("standing desk oak", "/a", 0, 10, 10)))
        self.measure()
        c = self.cluster("standing desk")
        self.assertEqual((c["gsc_impressions"], c["gsc_clicks"], c["best_position"], c["on_page_one"]), (69, 3, 10.0, 2))
        self.assertEqual((c["main_monthly_high"], c["highest_monthly_high"], c["highest_monthly_keyword"]), (100, 900, "standing desk height"))

    def intents(self, commercial, transactional):
        words = [f"best oak desk {n}x" for n in range(commercial)] + [f"buy oak desk {n}x" for n in range(transactional)]
        self.collect(words, "--topics", "oak desk")
        self.measure()
        return self.cluster("oak desk")["mixed_intent"]

    def test_mixed_intent(self):
        self.assertTrue(self.intents(7, 3))         # 3 of 10 is the share it needs
        self.assertFalse(self.intents(8, 3))
        self.assertTrue(self.intents(2, 2))
        self.assertFalse(self.intents(1, 1))        # one keyword is not enough

    def split(self, second):
        self.collect(gsc=queries(("oak desk", "/a", 9, 100 - second, 5), ("oak desk", "/b", 1, second, 9)))
        self.measure()
        return self.cluster("oak desk")["pages_split"]

    def test_two_pages_for_one_cluster(self):
        self.assertEqual(self.split(25), [SITE + "/b"])
        self.assertEqual(self.split(24), [])
        self.collect(gsc=queries(("oak desk", "/a", 9, 9, 5), ("oak desk", "/b", 1, 9, 9)))
        self.measure()
        self.assertEqual(self.cluster("oak desk")["pages_split"], [])       # half of the impressions, and too few of them

    def test_the_page_proposed(self):
        self.collect(["oak desk", "pine desk", "teak desk", "ash desk"], gsc=queries(("oak desk", "/seen", 1, 10, 5)))
        self.measure(*self.pages(("/oak-desk-guide", "Oak desk"), ("/p-long", "Pine desk"), ("/p", "Our pine desk"), ("/teak-desk", "Wood")))
        self.assertEqual([(self.cluster(f"{w} desk")["page"], self.cluster(f"{w} desk")["page_by"]) for w in ("oak", "pine", "teak", "ash")], [
            (SITE + "/seen", cm.BY_SEARCH), (SITE + "/p", cm.BY_TITLE), (SITE + "/teak-desk", cm.BY_HEADING), (None, None)])

    def test_the_anchor(self):
        self.collect(["oak desk"] + [f"oak desk {n}x" for n in range(3)], gsc=queries(
            ("oak desk 1x", "/a", 1, 10, 5), ("oak desk 2x", "/b", 1, 30, 15)))
        self.measure()
        c = self.cluster("oak desk")
        self.assertEqual((c["anchor_text"], c["page"], c["coverage"]), ("oak desk 2x", SITE + "/b", "partly"))


class Coverage(Folder):
    def coverage(self, position):
        self.collect(gsc=queries(("oak desk", "/a", 1, 50, position)))
        self.measure()
        c = self.cluster("oak desk")
        return c["coverage"], c["suggested"]

    def test_by_position(self):
        self.assertEqual(self.coverage(3.0), ("covered", "keep"))
        self.assertEqual(self.coverage(3.1), ("covered", "improve"))
        self.assertEqual(self.coverage(10.04), ("covered", "improve"))
        self.assertEqual(self.coverage(10.1), ("partly", "improve"))

    def test_without_a_row(self):
        self.collect(["oak desk", "ash desk"], gsc=queries(("pine desk", "/x", 1, 5, 5)))
        self.measure(*self.pages(("/oak", "Oak desk")))
        self.assertEqual((self.cluster("oak desk")["coverage"], self.cluster("oak desk")["suggested"]), ("page not shown", "improve"))
        self.assertEqual(self.cluster("ash desk")["coverage"], "gap")

    def test_without_search_console(self):
        self.collect(["oak desk", "ash desk"])
        self.measure(*self.pages(("/oak", "Oak desk")))
        self.assertEqual((self.cluster("oak desk")["coverage"], self.cluster("oak desk")["suggested"]), ("page by words", "improve"))
        self.assertIn("found by its words", self.cluster("oak desk")["because"][0])
        self.assertEqual(self.cluster("ash desk")["coverage"], "no page by words")

    def test_a_site_that_does_not_exist_yet(self):
        self.collect(DESK)
        self.measure()
        self.assertEqual({c["coverage"] for c in self.json(cm.MAP_FILE)["clusters"]}, {"unknown"})
        self.assertIn("No page of the site is known, so every cluster counts as not covered", self.first())

    def test_new_and_thin(self):
        more = self.write("other.txt", "ash desk")
        self.collect(["ash desk", "oak desk", "pine desk", "pine desk a1", "pine desk b1", "pine desk c1"], "--keywords", more)
        self.measure()
        self.assertEqual([self.cluster(f"{w} desk")["suggested"] for w in ("ash", "oak", "pine")], ["new", "thin", "new"])

    def test_new_by_demand(self):
        sheet = "keyword,volume\n" + "".join(f"item{n} desk,{1000 - n}\n" for n in range(20))
        self.collect((), "--keywords", "tool=" + self.write("tool.csv", sheet))
        self.measure()
        found = [self.cluster(f"item{n} desk") for n in (0, 3, 4, 9, 10)]
        self.assertEqual([(c["demand"], c["suggested"]) for c in found], [
            ("high", "new"), ("high", "new"), ("medium", "new"), ("medium", "new"), ("low", "thin")])

    def narrow(self, members, position=5, pages=()):
        self.collect(["oak desk"] + [f"oak desk mat {n}x" for n in range(members - 1)] + ["oak desk mat"],
                     gsc=queries(("oak desk", "/a", 1, 50, position), *pages))
        self.measure()
        return self.cluster("oak desk mat")["fold_hint"]

    def test_fold_hint(self):
        self.assertTrue(self.narrow(4))
        self.assertFalse(self.narrow(5))
        self.assertFalse(self.narrow(4, position=12))       # no page of its own, and the parent is not covered
        self.assertTrue(self.narrow(4, position=12, pages=[("oak desk mat", "/a", 0, 5, 30)]))
        self.assertFalse(self.narrow(4, pages=[("oak desk mat", "/b", 0, 5, 30)]))


class Pairs(Folder):
    def on_one_page(self, n):
        self.collect(gsc=queries(*[(f"wood{i} desk", "/shop", 1, 50, 12) for i in range(n)]))
        self.measure()
        return self.json(cm.MAP_FILE)

    def test_three_clusters_on_one_page_give_pairs(self):
        data = self.on_one_page(3)
        self.assertEqual([p["reasons"] for p in data["pairs"]], [["same page shown"]] * 3)
        self.assertEqual(data["broad_pages"], [])
        self.assertIn("same page shown as c002", data["clusters"][0]["grouped_by"])

    def test_four_clusters_on_one_page_make_it_a_broad_page(self):
        data = self.on_one_page(4)
        self.assertEqual(data["pairs"], [])
        self.assertEqual(data["broad_pages"], [{"page": SITE + "/shop", "clusters": ["c001", "c002", "c003", "c004"]}])
        section = self.text(cm.FACTS_FILE).split("# One page shown for many clusters")[1].split("\n# ")[0]
        self.assertEqual(section.count(f"{SITE}/shop: 4 clusters"), 1)
        self.assertEqual(self.rows(cm.LOOK_UP_FILE), [])

    def test_a_narrow_cluster_and_its_parent(self):
        self.collect(["oak desk", "oak desk mat", "oak desk mat a1", "oak desk mat b1", "oak desk mat c1"],
                     gsc=queries(("oak desk", "/a", 1, 50, 5)))
        self.measure()
        self.assertEqual(self.pair("oak desk", "oak desk mat")["reasons"], ["narrow"])

    def test_no_pair_rests_on_words(self):
        self.collect(DESK)
        self.measure()
        self.assertEqual(self.json(cm.MAP_FILE)["pairs"], [])

    def compare(self, a, b, *args, columns="keyword,url"):
        self.collect(["oak desk", "ash desk"])
        self.measure("--results", self.write("seen.csv", results(("oak desk", a), ("ash desk", b), columns=columns)), *args)
        return self.pair("oak desk", "ash desk")

    def test_verdicts(self):
        for shared, verdict in ((3, "one page"), (2, "related"), (1, "related"), (0, "apart")):
            a, b = urls(*"abcde"), urls(*"abcde"[:shared], *"vwxyz"[shared:])
            pair = self.compare(a, b)
            self.assertEqual((pair["verdict"], pair["shared"], pair["shared_sites"]), (verdict, shared, shared))
        self.assertEqual(self.compare(urls(*"abcde"), urls(*"abcyz"), "--shared", "4")["verdict"], "related")
        self.assertEqual(self.compare(urls(*"abcde"), urls(*"abcd"))["verdict"], "too few")

    def test_pairs_that_say_nothing_are_counted(self):
        self.compare(urls(*"abcde"), urls(*"vwxyz"))
        facts = self.text(cm.FACTS_FILE)
        self.assertIn("1 other pair of clusters was compared and says nothing to join: apart 1.", facts)
        self.assertIn("# Pairs worth a look: 0", facts)
        self.assertEqual(self.cluster("oak desk")["grouped_by"], ["words"])

    def test_apart_is_shown_beside_another_reason(self):
        self.collect(gsc=queries(("oak desk", "/shop", 1, 50, 12), ("ash desk", "/shop", 1, 50, 12)))
        self.measure("--results", self.write("seen.csv", results(("oak desk", urls(*"abcde")), ("ash desk", urls(*"vwxyz")))))
        self.assertEqual(self.pair("oak desk", "ash desk")["reasons"], ["same page shown", "results"])
        self.assertIn("# Pairs worth a look: 1", self.text(cm.FACTS_FILE))

    def test_lists_are_compared_across_topics(self):
        self.collect(DESK + ["sit stand riser"], "--topics", "standing desk")
        self.measure("--results", self.write("seen.csv", results(
            ("standing desk converter", urls(*"abcde")), ("sit stand riser", urls(*"abcxy")))))
        self.assertEqual(self.pair("standing desk converter", "sit stand riser")["verdict"], "one page")
        self.assertIn("results: one page with c004, 3 shared", self.cluster("standing desk converter")["grouped_by"])

    def test_notes_on_sources_and_days(self):
        def note(source, day):
            rows = [f"oak desk,{u},2026-12-01,Google" for u in urls(*"abcde")] + [f"ash desk,{u},{day},{source}" for u in urls(*"abcde")]
            self.collect(["oak desk", "ash desk"])
            self.measure("--results", self.write("seen.csv", "\n".join(["keyword,url,looked_on,source"] + rows)))
            return self.pair("oak desk", "ash desk")["note"]
        self.assertEqual(note("google", "2026-12-15"), "")
        self.assertEqual(note("Google", "2026-12-16"), "looked at 15 days apart")
        self.assertEqual(note("agent search", "2026-12-01"), "different sources: agent search and Google")


class Results(Folder):
    def read(self, sheet, texts=("oak desk", "ash desk"), gsc=None):
        self.collect(texts, gsc=gsc)
        self.measure("--results", self.write("seen.csv", sheet))
        return self.json(cm.MAP_FILE)["results"]

    def test_file_order_and_the_top_ten(self):
        got = self.read(results(("Oak Desks", urls(*[f"s{n}" for n in range(12)]))))
        self.assertEqual(got[0]["urls"], [f"https://s{n}.example/" for n in range(10)])

    def test_positions_go_before_file_order(self):
        got = self.read("Keyword;Position;URL\noak desk;2;https://b.example/\noak desk;1;https://a.example/\n")
        self.assertEqual(got[0]["hosts"], ["a.example", "b.example"])

    def test_addresses_are_made_alike_and_count_once(self):
        got = self.read(results(("oak desk", [
            "https://A.example/x?utm_source=q&id=2#top", "https://a.example/x?id=2&gclid=9", "www.b.example/y?srsltid=1", "not an address"])))
        self.assertEqual(got[0]["urls"], ["https://a.example/x?id=2", "https://www.b.example/y"])
        self.assertEqual(got[0]["hosts"], ["a.example", "b.example"])
        self.assertIn("1 row had no keyword or no address", self.first())

    def test_a_doubled_address_is_told(self):
        self.collect(["oak desk", "ash desk"])
        self.measure("--results", self.write("seen.csv", results(("oak desk", urls(*"abcab")), ("ash desk", urls(*"abcc")))))
        self.assertIn("| 3 (2 given twice) |", self.text(cm.FACTS_FILE))
        self.assertIn("| 3 (1 given twice) |", self.text(cm.FACTS_FILE))
        self.measure("--results", self.write("seen.csv", results(("oak desk", urls(*"abcaa")), ("ash desk", urls(*"abc")))))
        self.assertIn("| 3 (1 given more than once) |", self.text(cm.FACTS_FILE))
        self.assertIn("| ash desk | 3 |", self.text(cm.FACTS_FILE))

    def test_unmatched_keywords_are_named(self):
        self.read(results(*[(f"lamp {n}x", urls("a")) for n in range(7)], ("oak desk", urls("a"))))
        self.assertIn('7 searches that are not in the list: "lamp 0x"', self.first())
        self.assertIn("and 2 more", self.first())

    def test_own_place(self):
        got = self.read(results(("oak desk", ["https://a.example/", "https://www.example.com/x"])), gsc=queries(("oak desk", "/x", 1, 5, 2)))
        self.assertEqual(got[0]["own_place"], 2)

    def test_an_unfilled_template_gives_nothing(self):
        self.collect(gsc=queries(("oak desk", "/s", 1, 50, 12), ("ash desk", "/s", 1, 50, 12)))
        self.measure()
        self.measure("--results", os.path.join(self.out, cm.RESULTS_TEMPLATE))
        self.assertEqual(self.json(cm.MAP_FILE)["results"], [])

    def test_a_filled_template_is_not_overwritten(self):
        self.collect(gsc=queries(("oak desk", "/s", 1, 50, 12), ("ash desk", "/s", 1, 50, 12)))
        self.measure()
        path = os.path.join(self.out, cm.RESULTS_TEMPLATE)
        filled = self.text(cm.RESULTS_TEMPLATE).replace("ash desk,1,,", "ash desk,1,https://a.example/,", 1)
        with open(path, "w", encoding="utf-8") as f:
            f.write(filled)
        self.assertIn("Save it under another name", self.refused("measure", "--out", self.out, "--force", "--results", path))
        self.assertEqual(self.text(cm.RESULTS_TEMPLATE), filled)

    def test_the_apostrophe_goes_on_and_comes_off(self):
        self.assertEqual([cm._cell(v) for v in ("=1+1", "@x", "-x", "+x", "x=1", -1.5, ["=a", "b"])],
                         ["'=1+1", "'@x", "'-x", "'+x", "x=1", -1.5, "'=a; b"])
        self.assertEqual([cm.without_guard(t) for t in ("'=1", "'x", "=1", "'")], ["=1", "'x", "=1", "'"])
        self.collect(["oak desk"], gsc=queries(("=cmd oak lamp", "/x", 1, 50, 5)))
        self.assertIn("'=cmd oak lamp", self.text("collected.csv"))
        self.measure("--results", self.write("seen.csv", "keyword,url,source\noak desk,https://a.example/,'@phone\n"))
        self.assertEqual(self.json(cm.MAP_FILE)["results"][0]["source"], "@phone")
        self.assertEqual(next(r for r in self.rows("clusters.csv") if r["label"] == "oak desk")["results_source"], "'@phone")

    def test_a_file_without_the_columns(self):
        self.collect(["oak desk"])
        self.assertIn("keyword and the address", self.refused(
            "measure", "--out", self.out, "--results", self.write("seen.csv", "a,b\n1,2\n")))

    def test_what_to_look_up(self):
        self.collect(["oak desk", "oak desk mat", "oak desk mat a1", "oak desk mat b1", "oak desk mat c1"], gsc=queries(
            ("oak desk", "/a", 1, 50, 5), ("pine lamp", "/l", 1, 50, 12), ("ash lamp", "/l", 1, 50, 12)))
        self.measure()
        rows = self.rows(cm.LOOK_UP_FILE)
        self.assertEqual([(r["keyword"], r["compare_with"], r["reason"]) for r in rows], [
            ("ash lamp", "pine lamp", "same page shown"), ("pine lamp", "ash lamp", "same page shown"),
            ("oak desk", "oak desk mat", "narrow"), ("oak desk mat", "oak desk", "narrow")])
        template = self.rows(cm.RESULTS_TEMPLATE)
        self.assertEqual((len(template), template[9]["position"], list(template[0])), (40, "10", cm.RESULTS_COLUMNS))
        self.measure("--look-up", "3")
        self.assertEqual(len(self.rows(cm.LOOK_UP_FILE)), 2)        # a pair is taken whole or not at all
        self.measure("--look-up", "0")
        self.assertEqual(self.rows(cm.LOOK_UP_FILE), [])
        self.measure("--results", self.write("seen.csv", results(("ash lamp", urls(*"abcde")), ("oak desk", urls("a")))))
        self.assertEqual([r["keyword"] for r in self.rows(cm.LOOK_UP_FILE)], ["pine lamp", "oak desk", "oak desk mat"])


class Links(Folder):
    def setUp(self):
        super().setUp()
        self.site = {
            "/": html("Nordhelm", "/d", "/frame"),
            "/d": html("Standing desk", ("/converter", "converters", ""), ("/old-mat", "here", ""), ("/frame", "frames", 'rel="nofollow"'),
                           menu=["/top"], h1="Standing desk"),
            "/converter": html("Standing desk converter", ("/d", "Read more", ""), ("/d", "All desks", "")),
            "/mat": html("Standing desk mat", "/d"),
            "/old-mat": "/mat",
            "/frame": html("Standing desk frame"),
            "/top": html("Standing desk top")}
        words = ("converter", "mat", "frame", "top")
        self.collect(["standing desk"] + [f"standing desk {w}{x}" for w in words for x in ("", " a1", " b1", " c1")])

    def link(self, a, b):
        return next(r for r in self.rows("links.csv") if (r["from"], r["to"]) == (SITE + a, SITE + b))

    def test_states_anchors_and_notes(self):
        self.measure("--site", SITE + "/")
        self.assertEqual([self.link("/d", p)["state"] for p in ("/converter", "/mat", "/frame", "/top")], [
            "in the text", "in the text", "nofollow only", "outside the text"])
        self.assertEqual(self.link("/frame", "/d")["state"], "missing")
        self.assertEqual(self.link("/d", "/mat")["note"], "generic anchor; through a redirect")
        back = self.link("/converter", "/d")
        self.assertEqual((back["anchors"], back["note"], back["direction"]), ("Read more; All desks", "", "page to hub"))
        self.assertEqual((back["links_from_topic"], back["links_in_site"]), ("2", "3"))
        self.assertEqual({m for m, _ in self.asked} - {"GET", "HEAD"}, set())
        self.assertTrue(all(u.startswith(SITE) for _, u in self.asked))

    def test_a_menu_link_does_not_hide_a_note(self):
        self.site["/d"] = html("Standing desk", ("/converter", "click here", ""), ("/old-mat", "desk mats", ""),
                               menu=["/converter", "/mat", "/frame", "/top"])
        self.measure("--site", SITE + "/")
        converter, mat = self.link("/d", "/converter"), self.link("/d", "/mat")
        self.assertEqual((converter["state"], converter["note"], converter["anchors"]), (
            "in the text", "generic anchor", "click here; about converter"))
        self.assertEqual((mat["state"], mat["note"], mat["anchors"]), ("in the text", "through a redirect", "desk mats; about mat"))
        self.assertEqual((self.link("/d", "/top")["state"], self.link("/d", "/top")["note"]), ("outside the text", ""))

    def test_links_to_fix(self):
        self.site["/d"] = html("Standing desk", ("/converter", "click here", ""), ("/old-mat", "desk mats", ""), menu=["/converter", "/mat", "/top"])
        self.measure("--site", SITE + "/")
        plan = self.json(cm.TEMPLATE_FILE)
        plan["topics"][0]["fit"] = "core"
        for c in plan["clusters"]:
            c.update(decision="improve", page=c["page"] or SITE + "/frame", priority=2, page_type="guide", first_step="Look.", intent="mixed")

        def finalize():
            self.write("plan.json", json.dumps(plan))
            self.assertIn("Links to add or fix", self.ok("finalize", "--out", self.out, "--plan", self.path("plan.json")))
            return {r["to"][len(SITE):]: (r["state_now"], r["note"]) for r in self.rows("links-to-add.csv") if r["from"] == SITE + "/d"}
        found = finalize()
        self.assertEqual(found["/converter"], ("in the text", 'the link says "click here", so let its text name the page'))
        self.assertEqual(found["/mat"], ("in the text", f"it goes through a redirect, so link to {SITE}/mat itself"))
        ids = {c["label"]: c["cluster"] for c in plan["clusters"]}
        solid = f"c001 --> {ids['standing desk converter']}\n"
        for name in ("04_summary.md", "topics/01-standing-desk.md"):
            self.assertIn("## Links to add or fix", self.text(name))
            self.assertIn('the link says "click here"', self.text(name))
        self.assertIn(solid, self.text("cluster-map.mmd"))
        plan["skip_links"] = [{"from": "c001", "to": "/converter", "reason": "A button."}]
        self.assertNotIn("/converter", finalize())
        self.assertIn(solid, self.text("cluster-map.mmd"))                            # it still stands in the text
        plan["skip_links"][0].update({"from": ids["standing desk mat"], "to": "c001"})
        self.write("plan.json", json.dumps(plan))
        self.assertIn("links to add or fix", self.refused("finalize", "--out", self.out, "--plan", self.path("plan.json")))

    def test_keep_pages_sends_no_request(self):
        self.assertIn("--keep-pages needs", self.refused("measure", "--out", self.out, "--keep-pages"))
        self.measure("--site", SITE + "/")
        before, asked = self.text("links.csv"), len(self.asked)
        self.measure("--keep-pages")
        self.assertEqual((self.text("links.csv"), len(self.asked)), (before, asked))

    def test_pages_google_shows_that_were_not_read(self):
        rows = [("standing desk", "/d", 1, 90, 9)] + [(f"standing desk {n}x", f"/lost{n}", 1, n * 10, 9) for n in range(1, 8)]
        self.collect(gsc=queries(*rows[:3], ("standing desk 1x", "/lost2", 1, 5, 9)))
        self.measure("--site", SITE + "/")
        self.assertIn(f"2 pages that are not among the pages read: {SITE}/lost2 (25 impressions), {SITE}/lost1 (10 impressions). Either",
                      self.first())
        self.collect(gsc=queries(*rows))
        self.measure("--site", SITE + "/")
        self.assertIn(f"{SITE}/lost3 (30 impressions), and 2 more. Either", self.first())
        self.assertNotIn("/lost2 (", self.first())
        other = queries(rows[0], rows[1]).replace(SITE + "/lost1", "https://shop.example.org/lost1")
        for export in (queries(rows[0], ("standing desk mat", "/old-mat", 1, 9, 9)), other):          # a redirect to a page read, another host
            self.collect(gsc=export)
            self.measure("--site", SITE + "/")
            self.assertNotIn("not among the pages read", self.first())
        self.collect(gsc=queries(*rows[:2]))
        self.measure()                                                                             # no page was read at all
        self.assertNotIn("not among the pages read", self.first())

    def test_a_crawl_cut_short(self):
        self.measure("--site", SITE + "/", "--max-pages", "2")
        self.assertIn("link states are cut short", self.first())

    def test_an_audit_folder(self):
        crawl = sitecrawl.Crawler(SITE + "/", fetch=self.fetch, sleep=lambda s: None, delay=0, log=lambda line: None).run()
        self.write(sitecrawl.CRAWL_FILE, json.dumps(crawl))
        self.asked.clear()
        self.measure("--audit", self.dir)
        self.assertEqual((self.link("/d", "/converter")["state"], self.asked), ("in the text", []))
        self.write(sitecrawl.CRAWL_FILE, "{}")
        self.assertIn("does not hold a crawl", self.refused("measure", "--out", self.out, "--force", "--audit", self.dir))

    def test_pages_from_a_file_have_no_links(self):
        self.measure(*self.pages(("/d", "Standing desk")))
        self.assertEqual(self.rows("links.csv"), [])
        self.assertIn("links between them are unknown", self.first())

    def test_a_page_that_was_not_read(self):
        self.collect(["standing desk", "standing desk mat a1", "standing desk mat b1", "standing desk mat c1"], "--topics", "standing desk",
                     "standing desk mat", gsc=queries(("standing desk mat", "/hidden", 1, 9, 9)))
        self.measure("--site", SITE + "/")
        self.assertEqual((self.link("/hidden", "/d")["state"], self.link("/d", "/hidden")["state"]), ("unknown", "missing"))

    def test_no_hub_page(self):
        self.site = {"/": html("Nordhelm", "/risers", "/floor"), "/risers": html("Risers"), "/floor": html("Floor")}
        self.collect(DESK, gsc=queries(("standing desk converter", "/risers", 1, 9, 9), ("standing desk mat", "/floor", 1, 9, 9)))
        self.measure("--site", SITE + "/")
        rows = self.rows("links.csv")
        self.assertEqual({r["state"] for r in rows}, {"no hub page"})
        self.assertEqual(len(rows), 2)

    def test_hub_by_links(self):
        self.site["/converter"] = html("Standing desk converter", "/d", "/mat", "/top")
        self.site["/d"] = html("Standing desk", "/converter", "/mat", "/frame", "/top")
        self.measure("--site", SITE + "/")
        self.assertIsNone(self.json(cm.MAP_FILE)["topics"][0]["hub_by_links"])       # the hub links to four, more than the other
        self.site["/d"] = html("Standing desk", "/converter", "/top", "/frame")
        self.measure("--site", SITE + "/")
        self.assertIsNone(self.json(cm.MAP_FILE)["topics"][0]["hub_by_links"])       # three against three
        self.site["/"] = html("Nordhelm", "/d", "/converter", "/mat", "/frame", "/top")
        self.site["/d"] = html("Standing desk", "/converter", "/top")
        self.measure("--site", SITE + "/")
        topic = self.json(cm.MAP_FILE)["topics"][0]
        self.assertEqual((topic["hub_by_links"], topic["hub_by_links_count"]), (SITE + "/converter", 3))
        self.site["/converter"] = html("Standing desk converter", "/d", "/mat")
        self.site["/d"] = html("Standing desk", "/converter")
        self.measure("--site", SITE + "/")
        self.assertIsNone(self.json(cm.MAP_FILE)["topics"][0]["hub_by_links"])       # two are not enough

    def test_shared_pages(self):
        self.collect(DESK, gsc=queries(("standing desk", "/desks", 1, 50, 5), ("standing desk mat", "/desks", 1, 50, 5)))
        self.measure()
        self.assertEqual(self.json(cm.MAP_FILE)["topics"][0]["shared_pages"], [{"page": SITE + "/desks", "clusters": ["c001", "c002"]}])

    def test_a_page_shared_across_topics(self):
        self.collect(["standing desk mat", "desk lamp", "desk mat"], "--topics", "standing desk mat", "desk lamp", gsc=queries(
            ("standing desk mat", "/x", 1, 50, 5), ("desk lamp", "/x", 1, 50, 5), ("desk mat", "/x", 1, 50, 5)))
        self.measure()
        lines = [line for line in self.text(cm.FACTS_FILE).splitlines() if "One page proposed for 3 clusters" in line]
        self.assertEqual([line.split("(")[1].split(")")[0] for line in lines], [
            'c001 standing desk mat, c002 desk lamp in t02 "desk lamp" and c003 desk mat, which is outside every topic',
            'c002 desk lamp, c001 standing desk mat in t01 "standing desk mat" and c003 desk mat, which is outside every topic',
            'c003 desk mat, c001 standing desk mat in t01 "standing desk mat" and c002 desk lamp in t02 "desk lamp"'])

    def test_one_page_source_only(self):
        self.assertIn("Give one of --site", self.refused("measure", "--out", self.out, "--site", SITE, "--audit", self.dir))


class Plan(Folder):
    """A measured map with a filled plan. c001 to c003 are one topic, and the lamps stand outside it."""

    def setUp(self):
        super().setUp()
        self.collect(DESK + ["oak lamp", "pine lamp"], "--topics", "standing desk", gsc=queries(
            ("standing desk", "/desks", 30, 900, 8.2), ("standing desk converter", "/converters", 9, 400, 14.3),
            ("oak lamp", "/lamps", 2, 60, 15)))
        self.measure(*self.pages(("/desks", "Standing desk"), ("/converters", "Converters"), ("/mats", "Mats"), ("/lamps", "Lamps")))
        self.plan = self.fill()

    def fill(self, folder=None):
        plan = self.json(cm.TEMPLATE_FILE, folder)
        for t in plan["topics"]:
            t["fit"] = "core"
        for c in plan["clusters"]:
            c["decision"] = {"thin": "skip"}.get(c["suggested"], c["suggested"])
            if c["decision"] in cm.WORK:
                c.update(priority=2, page_type="product page", first_step="Rewrite the title.", intent="commercial")
            if c["decision"] == "skip":
                c["note"] = "Not sold."
        return plan

    def entry(self, label):
        return next(c for c in self.plan["clusters"] if c["label"] == label)

    def finalize(self, *args):
        with open(os.path.join(self.out, cm.PLAN_FILE), "w", encoding="utf-8") as f:
            json.dump(self.plan, f)
        return self.ok("finalize", "--out", self.out, *args)

    def problems(self):
        with open(os.path.join(self.out, cm.PLAN_FILE), "w", encoding="utf-8") as f:
            json.dump(self.plan, f)
        error = self.refused("finalize", "--out", self.out)
        self.assertFalse(os.path.exists(os.path.join(self.out, cm.SUMMARY_FILE)))
        return error

    def only(self, words):
        """The plan is refused for one reason, and for no other."""
        error = self.problems()
        self.assertIn("1 problem:", error)
        self.assertIn(words, error)

    def final(self, label):
        return next(r for r in self.rows("clusters.csv") if r["label"] == label)

    def id(self, text):
        return self.keyword(text)["id"]


class Order(Folder):
    def test_the_groups(self):
        c = {"demand": "unknown", "gsc_impressions": 0, "highest_monthly_high": 0, "kinds": [], "label": "x"}

        def group(suggested, position=None, row=True, covered=False):
            return cm.order_key({**c, "suggested": suggested, "anchor_position": position, "anchor_row": row}, True, covered)[1]
        self.assertEqual([group("improve", 10.1), group("improve", 20.0), group("improve", 10.0), group("new", covered=True), group("new"),
                          group("improve", 20.1), group("improve", row=False), group("keep", 1), group("thin")], [1, 1, 2, 3, 4, 5, 6, 7, 8])

    def test_named_topics_go_first_and_their_roots_are_always_in(self):
        self.collect(["chair"] + DESK, "--topics", "office chair", gsc=queries(("standing desk", "/a", 1, 900, 12)))
        self.measure("--plan-size", "1")
        planned = [c["label"] for c in self.json(cm.MAP_FILE)["clusters"] if c["in_plan"]]
        self.assertEqual((planned, self.cluster("office chair")["order"]), (["office chair"], 1))
        self.assertIn("4 of 5 clusters are outside the plan", self.first())
        self.collect(DESK, "--topics", "standing desk mat", gsc=queries(("standing desk converter", "/a", 1, 900, 12)))
        self.measure("--plan-size", "1")
        self.assertTrue(self.cluster("standing desk mat")["in_plan"])


class Refusals(Plan):
    def test_the_filled_plan_is_fine(self):
        self.finalize()

    def test_another_run(self):
        self.plan["facts_id"] = "x"
        self.only("another run of measure")

    def test_results_do_not_make_a_plan_old(self):
        self.measure("--keep-pages", "--results", self.write("seen.csv", results(("oak lamp", urls(*"abcde")))))
        self.finalize()

    def test_missing_repeated_and_unknown_entries(self):
        self.plan["clusters"].append(dict(self.plan["clusters"][-1]))
        self.only("listed more than once under clusters")
        self.plan["clusters"][-1]["cluster"] = "c999"
        self.only("c999: there is no such cluster")
        self.plan["clusters"] = [c for c in self.plan["clusters"][:-1] if c["label"] != "pine lamp"]
        self.only("no entry under clusters")
        self.plan = self.fill()
        self.plan["topics"].append(dict(self.plan["topics"][1]))
        self.only("t00: listed more than once under topics")
        self.plan["topics"][-1]["topic"] = "t77"
        self.only("t77: there is no such topic")

    def test_a_lost_topic(self):
        del self.plan["topics"][1]
        self.assertIn("t00 (outside every topic): no entry under topics", self.problems())

    def test_topic_fit(self):
        self.plan["topics"][1]["fit"] = "good"
        self.only("fit is 'good'")
        self.plan["topics"][1].update(fit="off")
        self.entry("oak lamp")["decision"] = ""
        self.only("needs a note saying why")

    def test_the_hub(self):
        for hub in ("", "c004", "c999"):
            self.plan["topics"][0]["hub"] = hub
            self.only('Name another hub or write "none"')
        self.plan["topics"][0]["hub"] = "c003"
        self.entry("standing desk mat").update(decision="skip", note="No.")
        self.only("the hub c003")

    def test_a_cluster_topic_that_is_unknown(self):
        self.entry("pine lamp")["topic"] = "t09"
        self.only("topic names t09")

    def test_decisions(self):
        self.entry("pine lamp")["decision"] = ""
        self.only("decision is blank")
        self.entry("pine lamp")["decision"] = "maybe"
        self.only("decision is 'maybe'")

    def test_a_page_in_a_topic_that_is_off(self):
        self.plan["topics"][1].update(fit="off", note="No lamps.")
        self.only("a topic that is off. Move the cluster")

    def test_the_main_keyword(self):
        mat = self.entry("standing desk mat")
        for main, words in (("", "needs a main"), ("k9999", "no such keyword"), (self.id("oak lamp"), "does not end in this cluster")):
            mat["main"] = main
            self.only(words)

    def test_pages(self):
        converter = self.entry("standing desk converter")
        converter["page"] = ""
        self.only("improve needs page")
        converter["page"] = SITE + "/nowhere"
        self.only("is not among the 4 pages known")
        converter["page"] = "/desks/"
        self.only("One page, one cluster")
        converter["page"] = SITE + "/converters"
        self.entry("standing desk mat")["page"] = "/mats"
        self.only(f"new names {SITE}/mats")

    def test_any_address_when_no_page_is_known(self):
        self.collect(["oak desk"], "--topics", "oak desk")
        self.measure()
        self.plan = self.fill()
        self.plan["clusters"][0].update(decision="improve", page="https://shop.example/x", priority=2, page_type="p", first_step="f",
                                        intent="mixed")
        self.finalize()

    def test_the_fields_of_work(self):
        for field, value, words in (("priority", 4, "priority of 1, 2 or 3"), ("priority", None, "priority"), ("page_type", "", "page_type"),
                                    ("first_step", " ", "first_step"), ("intent", "unclear", "intent is 'unclear'")):
            self.plan = self.fill()
            self.entry("standing desk mat")[field] = value
            self.only(words)

    def test_the_results_of_priority_one(self):
        desk = self.entry("standing desk")
        desk["priority"] = 1
        for value, words in ((None, "priority 1 needs results"), ({"looked_on": "2026-12-01"}, "results must be"),
                             ({"looked_on": "yesterday", "seen": "shops"}, "is not a date")):
            desk["results"] = value
            self.only(words)
        desk["results"] = "Not looked"
        self.finalize()

    def test_merges(self):
        lamp = self.entry("pine lamp")
        lamp["decision"] = "merge"
        for into, words in (("", "needs merge_into"), (lamp["cluster"], "names the cluster itself"), ("c999", "no such cluster")):
            lamp["merge_into"] = into
            self.only(words)
        lamp["merge_into"] = "c003"
        self.entry("standing desk mat").update(decision="later", note="Next year.")
        self.only("whose decision is later")
        self.plan = self.fill()
        self.plan["topics"][1].update(fit="off", note="No lamps.")
        self.entry("oak lamp")["decision"] = ""
        self.entry("standing desk mat").update(decision="merge", merge_into=self.entry("oak lamp")["cluster"])
        self.only("whose topic t00 is off")

    def test_skip_and_later_need_a_note(self):
        for decision in ("skip", "later"):
            self.entry("pine lamp").update(decision=decision, note="")
            self.only(f"{decision} needs a note")

    def test_moves(self):
        mat = self.id("best standing desk mat")
        for moves, words in (([{"keyword": "k9999", "to": "c001"}], "no such keyword"), ([{"keyword": mat, "to": "c999"}], "no such cluster"),
                             ([{"keyword": mat, "to": "c001"}] * 2, "is moved twice")):
            self.plan["moves"] = moves
            self.only(words)

    def extra(self, **more):
        self.plan["extra_clusters"].append({
            "label": "laptop risers", "topic": "t01", "keywords": [self.id("standing desk converter for laptop")], "decision": "later",
            "note": "Next year.", **more})

    def test_extra_clusters(self):
        for field, words in (("label", "needs a label"), ("topic", "needs a topic"), ("keywords", "needs keywords")):
            self.plan["extra_clusters"] = []
            self.extra(**{field: ""})
            self.only(words)
        self.plan["extra_clusters"] = []
        self.extra(topic="t44")
        self.only("topic names t44")
        self.plan["extra_clusters"] = []
        self.extra(cluster="mine")
        self.only("must be an x and a number")

    def test_a_keyword_in_two_places(self):
        self.extra()
        self.extra()
        self.only("stands in two extra clusters")
        self.plan["extra_clusters"].pop()
        self.plan["moves"] = [{"keyword": self.id("standing desk converter for laptop"), "to": "c001"}]
        self.only("also named by the extra cluster x01")

    def test_excludes(self):
        for entry, words in (({"contains": "thick"}, "reason is missing"), ({"reason": "no"}, "contains is missing"),
                             ({"contains": "desk", "reason": "no"}, "more than 50%")):
            self.plan["exclude"] = [entry]
            self.assertIn(words, self.problems())
        self.plan["exclude"] = [{"contains": "oak lamp", "reason": "no lamps"}]
        self.only("is left out by the exclude entry")

    def test_skipped_links(self):
        self.plan["skip_links"] = [{"from": "c001", "to": "c002"}]
        self.only("reason is missing")
        self.plan["skip_links"] = [{"from": "c002", "to": "c003", "reason": "no"}]
        self.only("is not in the list of links to add or fix")

    def test_every_problem_is_listed(self):
        self.entry("pine lamp")["note"] = ""
        self.entry("standing desk")["page_type"] = ""
        self.assertIn("2 problems:", self.problems())


class Finalize(Plan):
    def test_untouched_figures(self):
        self.finalize()
        row = self.final("standing desk converter")
        self.assertEqual((row["keywords"], row["gsc_impressions"], row["coverage"], row["grouped_by"]), ("4", "400", "partly", "words"))
        self.assertEqual([r["cluster"] for r in self.rows("clusters.csv")], ["c002", "c001", "c003", "c004", "c005"])

    def test_figures_after_a_merge(self):
        self.entry("oak lamp").update(decision="merge", merge_into="c002", note="One page.")
        self.finalize()
        row, lamp = self.final("standing desk converter"), self.final("oak lamp")
        self.assertEqual((row["keywords"], row["gsc_impressions"], row["gsc_clicks"]), ("5", "460", "11"))
        self.assertEqual((lamp["decision"], lamp["merged_into"], lamp["keywords"], lamp["gsc_impressions"]), ("merge", "c002", "0", ""))
        self.assertIn("merged in the plan: c004", row["grouped_by"])
        came = {r["keyword"]: r["came_by"] for r in self.rows("cluster-map.csv")}
        self.assertEqual((came["oak lamp"], came["standing desk converter"]), ("merged from oak lamp", "words"))

    def test_figures_after_a_move(self):
        self.plan["moves"] = [{"keyword": self.id("standing desk converter"), "to": "c001"}]
        self.entry("standing desk converter")["main"] = self.id("best standing desk converter")
        self.finalize()
        self.assertEqual((self.final("standing desk")["gsc_impressions"], self.final("standing desk")["keywords"]), ("1300", "3"))
        left = self.final("standing desk converter")
        self.assertEqual((left["gsc_impressions"], left["coverage"], left["main_keyword"]), ("", "page not shown", "best standing desk converter"))
        self.assertEqual(next(r for r in self.rows("cluster-map.csv") if r["keyword"] == "standing desk converter")["came_by"], "moved")

    def test_figures_of_an_extra_cluster(self):
        ids = [self.id("oak lamp"), self.id("standing desk height")]
        self.entry("oak lamp")["decision"] = ""
        self.plan["extra_clusters"] = [{"cluster": "x01", "label": "oak things", "topic": "t01", "keywords": ids, "decision": "improve",
                                        "page": "/lamps", "main": ids[0], "priority": 3, "page_type": "guide", "first_step": "Look.",
                                        "intent": "mixed", "results": None}]
        self.finalize()
        row = self.final("oak things")
        self.assertEqual((row["cluster"], row["keywords"], row["gsc_impressions"], row["grouped_by"]), ("x01", "2", "60", "chosen in the plan"))
        self.assertEqual(self.final("oak lamp")["decision"], "emptied")
        self.assertEqual(self.final("standing desk")["keywords"], "1")
        self.assertEqual({r["came_by"] for r in self.rows("cluster-map.csv") if r["cluster"] == "x01"}, {"extra cluster"})

    def test_an_emptied_cluster_needs_no_decision(self):
        self.plan["exclude"] = [{"contains": "pine", "reason": "no pine"}]
        self.entry("pine lamp").update(decision="", note="")
        self.finalize()
        self.assertEqual(self.final("pine lamp")["decision"], "emptied")
        self.assertIn('Excluded: "pine", no pine. 1 keyword: pine lamp.', self.text("04_summary.md"))

    def joined(self):
        """The two sections of the summary, and the topic sheet's lines."""
        text = self.text("04_summary.md")
        self.assertLess(text.index("## Joined with other pages"), text.index("## Left out, and why"))
        return text.split("## Joined with other pages")[1].split("## Left out, and why")[0], text.split("## Left out, and why")[1].split("##")[0]

    def test_where_the_keywords_went(self):
        self.plan["moves"] = [{"keyword": self.id("pine lamp"), "to": "c002"}]
        self.entry("oak lamp").update(decision="merge", merge_into="c002", note="One page.")
        self.finalize()
        joined, left = self.joined()
        self.assertIn('- Joined: c004 oak lamp, into c002 "standing desk converter" (1 keyword). One page.\n', joined)
        self.assertIn('- Joined: c005 pine lamp, into c002 "standing desk converter" (1 keyword).', joined)
        self.assertNotIn("lamp", left)
        self.assertIn('- pine lamp, into "standing desk converter" (1 keyword).', self.text("topics/01-standing-desk.md"))
        self.assertEqual({r["label"]: r["decision"] for r in self.rows("clusters.csv")}["pine lamp"], "emptied")

    def test_emptied_by_an_exclude_entry(self):
        self.plan["exclude"] = [{"contains": "pine", "reason": "no pine"}]
        self.finalize()
        joined, left = self.joined()
        self.assertNotIn("pine", joined)
        self.assertIn('- Emptied: c005 pine lamp. Left out by the exclude entry "pine" (1 keyword).', left)

    def test_emptied_partly_by_an_exclude_entry_and_partly_by_moves(self):
        ids = {t: self.id(t) for t in DESK if "mat" in t}
        self.plan["exclude"] = [{"contains": "tiles", "reason": "no tiles"}]
        self.plan["moves"] = [{"keyword": i, "to": "c001" if t.startswith("thick") else "c002"} for t, i in ids.items() if "tiles" not in t]
        self.plan["topics"][0]["hub"] = "c001"
        self.entry("standing desk mat")["decision"] = ""
        self.finalize()
        joined, left = self.joined()
        self.assertIn('- Joined: c003 standing desk mat, into c002 "standing desk converter" (2 keywords) and c001 "standing desk" (1 keyword). '
                      'Left out by the exclude entry "tiles" (1 keyword).', joined)
        self.assertNotIn("Emptied", left)

    def test_emptied_into_a_cluster_without_a_page(self):
        self.plan["moves"] = [{"keyword": self.id("pine lamp"), "to": "c004"}]
        self.entry("oak lamp").update(decision="skip", note="No lamps.")
        self.finalize()
        joined, left = self.joined()
        self.assertNotIn("lamp", joined)
        self.assertIn('- Emptied: c005 pine lamp, into c004 "oak lamp" (1 keyword, no page: skip).', left)

    def test_one_entry_for_each_search_looked_up(self):
        self.measure("--keep-pages", "--results", self.write("seen.csv", results(
            ("standing desk", ["https://a.example/,2026-12-20,Tool"] + [u + ",," for u in urls("b")]), columns="keyword,url,looked_on,source")))
        self.plan = self.fill()
        self.entry("standing desk").update(priority=1, results={"looked_on": "2026-12-20", "source": "Tool", "seen": "Shops."})
        self.entry("standing desk converter")["results"] = {"looked_on": "2026-12-21", "seen": "Guides"}

        def lines():
            self.finalize()
            text = self.text("topics/01-standing-desk.md").split("## What was looked up")[1].split("##")[0]
            return [line for line in text.splitlines() if line.startswith("- ")]
        self.assertEqual(lines(), [
            '- "standing desk", Tool, 2026-12-20: 2 addresses, from a.example, b.example. This site is not among them. Seen: Shops.',
            '- "standing desk converter", source not named, 2026-12-21: Guides.'])
        self.entry("standing desk")["results"].update(looked_on="2026-12-24", source="Google")
        self.assertIn("Seen (Google, 2026-12-24): Shops.", lines()[0])
        self.entry("standing desk")["results"] = "not looked"
        self.assertTrue(lines()[0].endswith("This site is not among them."))

    def test_status_of_every_keyword(self):
        self.entry("oak lamp").update(decision="later", note="In spring.")
        self.plan["exclude"] = [{"contains": "thick", "reason": "sold out"}]
        self.finalize()
        status = {r["keyword"]: (r["status"], r["status_note"], r["ends_in_cluster"]) for r in self.rows("keyword-sheet.csv")}
        self.assertEqual(status["standing desk"], ("main of a page", "", "c001"))
        self.assertEqual(status["standing desk height"], ("on a page", "", "c001"))
        self.assertEqual(status["thick standing desk mat"], ("excluded", "thick: sold out", ""))
        self.assertEqual(status["oak lamp"], ("in a later cluster", "In spring.", "c004"))
        self.assertEqual(status["pine lamp"], ("in a skipped cluster", "Not sold.", "c005"))
        self.assertEqual(len(status), 12)

    def test_topic_off(self):
        self.plan["topics"][1].update(fit="off", note="No lamps.")
        for label in ("oak lamp", "pine lamp"):
            self.entry(label).update(decision="", note="")
        self.finalize()
        self.assertEqual({self.final(f"{w} lamp")["decision"] for w in ("oak", "pine")}, {"topic off"})
        self.assertEqual({r["status"] for r in self.rows("keyword-sheet.csv") if "lamp" in r["keyword"]}, {"topic off"})

    def test_clusters_outside_the_plan(self):
        self.measure("--keep-pages", "--plan-size", "1")
        whole = self.fill()
        self.assertEqual([c["label"] for c in whole["clusters"]], ["standing desk", "standing desk converter"])
        self.plan = whole
        self.finalize()
        self.assertEqual(self.final("standing desk mat")["decision"], "not decided")
        self.plan["clusters"].append({"cluster": "c003", "decision": "skip", "note": "No mats."})
        self.finalize()
        self.assertEqual(self.final("standing desk mat")["decision"], "skip")
        self.plan["clusters"].append({"cluster": "c005", "decision": "skip", "note": "No lamps."})
        with open(os.path.join(self.out, cm.PLAN_FILE), "w", encoding="utf-8") as f:
            json.dump(self.plan, f)
        self.assertIn("t00 has no entry under topics", self.refused("finalize", "--out", self.out))

    def test_a_cluster_moved_to_another_topic(self):
        self.entry("oak lamp")["topic"] = "t01"
        self.finalize()
        topic = self.rows("topics.csv")[0]
        self.assertEqual((topic["pages_improve"], topic["pages_new"], topic["hub_cluster"]), ("3", "1", "c001"))
        self.assertEqual(len(self.rows("links-to-add.csv")), 6)

    def test_new_pages_and_links_to_add(self):
        self.entry("standing desk mat")["page"] = "/standing-desk-mats"
        self.plan["skip_links"] = [{"from": "/converters", "to": "c001", "reason": "The menu is enough."}]
        self.finalize()
        self.assertEqual([(r["from"], r["to"], r["state_now"], r["suggested_anchor"]) for r in self.rows("links-to-add.csv")], [
            (SITE + "/desks", SITE + "/converters", "unknown", "standing desk converter"),
            (SITE + "/desks", SITE + "/standing-desk-mats", "new page", "standing desk mat"),
            (SITE + "/standing-desk-mats", SITE + "/desks", "new page", "standing desk")])
        self.assertIn("The menu is enough.", self.text("04_summary.md"))
        self.assertIn(f"new page: {SITE}/standing-desk-mats", {r["page"] for r in self.rows("cluster-map.csv")})
        self.assertEqual(self.final("standing desk mat")["coverage"], "gap")

    def test_the_topic_sheet(self):
        self.finalize()
        text = self.text("topics/01-standing-desk.md")
        for title in ("## The map", "## Pages", "## Searches per page", "## Links to add or fix", "## Joined with other pages", "## Left for later",
                      "## Skipped", "## What was looked up", "## What these figures cannot show", "## How to tell whether it worked"):
            self.assertIn(title, text)
        self.assertIn("No results page was looked at for this topic", text)
        self.plan["topics"][0]["label"] = "sit stand"
        self.assertIn("Removed topic sheets", self.finalize())
        self.assertEqual(sorted(os.listdir(os.path.join(self.out, "topics"))), ["01-sit-stand.md", "02-outside-every-topic.md"])

    def test_nothing_written_holds_a_path_of_the_machine(self):
        self.finalize()
        for name in os.listdir(self.out):
            if os.path.isfile(os.path.join(self.out, name)):
                self.assertNotIn(self.dir, self.text(name), name)


class Warnings(Plan):
    def cautions(self):
        self.finalize()
        return " ".join(self.json(cm.SUMMARY_FILE)["cautions"])

    def test_a_quiet_plan(self):
        self.plan["topics"][0]["hub"] = "c001"
        self.assertEqual(self.cautions(), "")

    def test_priority_one_not_looked_at(self):
        self.entry("standing desk").update(priority=1, results="not looked")
        self.assertIn('not looked at for c001 "standing desk"', self.cautions())

    def test_no_hub(self):
        self.plan["topics"][0]["hub"] = "none"
        self.assertIn("has 3 pages and no hub", self.cautions())
        self.entry("standing desk mat").update(decision="later", note="Next year.")
        self.assertNotIn("no hub", self.cautions())

    def test_an_exclude_that_matches_nothing(self):
        self.plan["exclude"] = [{"contains": "jobs", "reason": "work"}]
        self.assertIn('"jobs" matches no keyword', self.cautions())

    def test_google_shows_another_page(self):
        self.entry("standing desk converter")["page"] = "/mats"
        self.assertIn(f"Google shows {SITE}/converters for it", self.cautions())

    def test_a_new_page_where_nothing_stands(self):
        self.entry("pine lamp").update(decision="new", priority=3, page_type="guide", first_step="Look.", intent="mixed", note="")
        self.assertIn('c005 "pine lamp" is a new page with unknown demand', self.cautions())

    def lists(self, a, b):
        self.measure("--keep-pages", "--results", self.write("seen.csv", results(("standing desk converter", a), ("oak lamp", b))))
        self.plan = self.fill()

    def test_one_page_that_ends_as_two(self):
        self.lists(urls(*"abcde"), urls(*"abcxy"))
        self.assertIn("share 3 addresses, which speaks for one page, and the plan has two", self.cautions())
        self.assertIn("speaks for one page", self.text("04_summary.md").split("plan disagree")[1])
        self.entry("oak lamp").update(decision="merge", merge_into="c002")
        self.assertNotIn("speaks for", self.cautions())
        self.assertIn("results: one page with c004, 3 shared", self.final("standing desk converter")["grouped_by"])
        self.assertIn('"standing desk converter" and "oak lamp": one page, 3 shared addresses', self.text("topics/01-standing-desk.md"))

    def test_two_pages_that_end_as_one(self):
        self.lists(urls(*"abcde"), urls(*"vwxyz"))
        self.assertEqual(self.cautions(), "")
        self.entry("oak lamp").update(decision="merge", merge_into="c002")
        self.assertIn("share no address, which speaks for two pages, and the plan makes them one", self.cautions())


class MoreWarnings(Plan):
    def setUp(self):
        Folder.setUp(self)

    def cautions(self):
        self.plan = self.fill()
        self.finalize()
        return " ".join(self.json(cm.SUMMARY_FILE)["cautions"])

    def test_too_many_first_priorities(self):
        def with_first(n):
            self.collect(gsc=queries(*[(f"wood{i} desk", f"/p{i}", 1, 50, 12) for i in range(6)]))
            self.measure()
            self.plan = self.fill()
            for c in self.plan["clusters"][:n]:
                c.update(priority=1, results="not looked")
            self.finalize()
            return " ".join(self.json(cm.SUMMARY_FILE)["cautions"])
        self.assertIn("3 of 6 pages have priority 1", with_first(3))
        self.assertNotIn("have priority 1", with_first(2))

    def test_two_pages_shown(self):
        self.collect(gsc=queries(("oak desk", "/a", 9, 50, 5), ("oak desk", "/b", 1, 50, 9)))
        self.measure()
        self.assertIn(f"{SITE}/a and {SITE}/b", self.cautions())

    def test_two_pages_shown_and_answered_by_the_plan(self):
        self.collect(["oak desk price"], gsc=queries(("oak desk", "/a", 9, 50, 5), ("oak desk", "/b", 1, 50, 9), ("ash lamp", "/b", 1, 50, 9)))
        self.measure()
        self.plan = self.fill()

        def cautions():
            self.finalize()
            return " ".join(self.json(cm.SUMMARY_FILE)["cautions"])
        self.assertEqual([e["page"] for e in self.plan["clusters"] if e["label"] in ("oak desk", "ash lamp")], [SITE + "/a", SITE + "/b"])
        self.assertNotIn("more than one page", cautions())
        for change in ({"decision": "skip", "note": "No lamps."}, {"decision": "merge", "merge_into": self.entry("oak desk")["cluster"]}):
            self.entry("ash lamp").update(change)
            self.assertIn(f"The note of {self.entry('oak desk')['cluster']} should say what happens to the one not chosen", cautions())

    def test_noindex(self):
        self.site = {"/": html("Oak desk", head='<meta name="robots" content="noindex">')}
        self.collect(["oak desk"])
        self.measure("--site", SITE + "/")
        self.assertIn("marked noindex", " ".join(self.cluster("oak desk")["because"]))
        self.assertIn("says noindex", self.cautions())

    def test_strong_keywords_without_a_decision(self):
        sheet = "keyword,volume\n" + "".join(f"item{n} desk,{1000 - n}\n" for n in range(20))
        self.collect((), "--keywords", "tool=" + self.write("tool.csv", sheet))
        self.measure("--plan-size", "3")
        self.assertIn('1 keyword with high demand ends in no decided cluster: k0004 "item3 desk"', self.cautions())


class Diagram(Plan):
    def test_a_topic_with_a_hub(self):
        self.finalize()
        text = self.text("cluster-map.mmd")
        self.assertTrue(text.startswith("flowchart LR\n  classDef hub stroke-width:3px\n"))
        for line in ('  subgraph t01["standing desk"]', '    c001(["standing desk<br/>improve"]):::hub',
                     '    c002["standing desk converter<br/>improve"]', '    c003["standing desk mat<br/>new"]:::new', "    c001 -.-> c003"):
            self.assertIn(line + "\n", text)
        self.assertIn("```mermaid\nflowchart LR", self.text("topics/01-standing-desk.md"))

    def test_a_new_hub(self):
        self.plan["topics"][0]["hub"] = "c003"
        self.finalize()
        self.assertIn('    c003(["standing desk mat<br/>new"]):::hub\n', self.text("cluster-map.mmd"))
        self.assertIn("    class c003 new\n", self.text("cluster-map.mmd"))
        self.assertIn("to be built", self.text("topics/01-standing-desk.md"))

    def test_no_hub(self):
        self.plan["topics"][0]["hub"] = "none"
        self.finalize()
        self.assertFalse(re.search(r"-->|-\.->|:::hub", self.text("cluster-map.mmd")))
        self.assertEqual(self.rows("links-to-add.csv"), [])

    def test_a_label_full_of_syntax(self):
        self.entry("standing desk mat")["label"] = 'mat "a" [b] {c} (d) |e| <f> `g`; h#'
        self.finalize()
        self.assertIn('    c003["mat a b c d e f g h<br/>new"]:::new\n', self.text("cluster-map.mmd"))

    def test_solid_and_skipped_links_and_many_pages(self):
        topic = {"topic": "t01", "label": "x", "hub_cluster": "c0"}
        clusters = [{"topic": "t01", "cluster": f"c{n}", "label": f"p{n}", "decision": "keep"} for n in range(43)]
        links = [{"topic": "t01", "direction": cm.DOWN, "to_cluster": f"c{n}", "state_now": state, "reason": reason}
                 for n, state, reason in ((1, cm.IN_TEXT, None), (2, cm.MISSING, None), (3, cm.MISSING, "no"))]
        lines = cm.mermaid_topic(topic, clusters, links)
        self.assertEqual([line.strip() for line in lines if "->" in line], ["c0 --> c1", "c0 -.-> c2"])
        self.assertIn('    t01more["and 3 more pages"]', lines)
        self.assertEqual(sum("<br/>" in line for line in lines), 40)


class Previous(Plan):
    def test_pages_and_links_then_and_now(self):
        self.entry("standing desk mat")["page"] = "/standing-desk-mats"
        self.finalize()
        old, self.out = self.out, self.path("later")
        self.collect(DESK + ["oak lamp"], "--topics", "standing desk", gsc=queries(
            ("standing desk", "/desks", 40, 950, 6.3), ("standing desk converter", "/desks", 9, 300, 16.3),
            ("standing desk mat", "/standing-desk-mats", 1, 30, 30)))
        self.site = {"/": html("Home", "/desks"), "/desks": html("Standing desk", "/converters", menu=["/standing-desk-mats"]),
                     "/converters": html("Converters"), "/standing-desk-mats": html("Standing desk mat")}
        self.measure("--site", SITE + "/", "--previous", old)
        rows = self.rows("changes.csv")
        changes = {r["label"]: r for r in rows if r["kind"] == "cluster"}
        self.assertEqual({k: v["change"] for k, v in changes.items()}, {
            "standing desk": "level", "standing desk converter": "worse", "standing desk mat": "appeared", "oak lamp": "gone"})
        self.assertEqual((changes["standing desk converter"]["is_planned_page"], changes["standing desk mat"]["planned_page_exists"]), ("no", "yes"))
        self.assertEqual((changes["standing desk mat"]["coverage_then"], changes["standing desk mat"]["coverage_now"]), ("gap", "partly"))
        links = {(r["from"][len(SITE):], r["to"][len(SITE):]): r["change"] for r in rows if r["kind"] == "link"}
        self.assertEqual(links, {("/desks", "/converters"): "added", ("/converters", "/desks"): "not yet in the text",
                                 ("/desks", "/standing-desk-mats"): "not yet in the text",
                                 ("/standing-desk-mats", "/desks"): "not yet in the text"})
        facts = self.text(cm.FACTS_FILE)
        self.assertLess(facts.index("## Read this first"), facts.index("## Since the last map"))
        self.assertLess(facts.index("## Since the last map"), facts.index("## Sources"))
        self.assertIn("may cover different periods", facts)
        self.assertIn("worse, from position 14.3 to 16.3", self.first())

    def test_better_at_two_places(self):
        self.finalize()
        old, self.out = self.out, self.path("later")
        self.collect(["oak lamp"], gsc=queries(("oak lamp", "/lamps", 2, 60, 13), ("standing desk", "/desks", 1, 9, 6.3)))
        self.measure("--previous", old)
        changes = {r["label"]: r["change"] for r in self.rows("changes.csv") if r["kind"] == "cluster"}
        self.assertEqual((changes["oak lamp"], changes["standing desk"], changes["standing desk mat"]), ("better", "level", "not in either"))
        self.assertEqual({r["change"] for r in self.rows("changes.csv") if r["kind"] == "link"}, {"unknown"})

    def later(self, *rows):
        old, self.out = self.out, self.path("later")
        self.collect(DESK, "--topics", "standing desk", gsc=queries(*rows))
        self.site = {"/": html("Home", "/desks"), "/desks": html("Standing desk", "/new-mats"), "/new-mats": html("Mats")}
        self.measure("--site", SITE + "/", "--previous", old)
        return next(r for r in self.rows("changes.csv") if r["label"] == "standing desk mat")

    def test_a_new_page_is_found_through_search_console(self):
        self.finalize()
        self.assertEqual(self.later(("standing desk mat", "/new-mats", 1, 30, 30))["planned_page_exists"], f"found: {SITE}/new-mats")
        links = {(r["from"], r["to"]): r["change"] for r in self.rows("changes.csv") if r["kind"] == "link"}
        self.assertEqual(links[SITE + "/desks", SITE + "/new-mats"], "added")
        self.assertEqual(links[SITE + "/new-mats", SITE + "/desks"], "not yet in the text")
        self.assertIn("Coverage now is that of the cluster", self.text(cm.FACTS_FILE))

    def test_a_page_the_earlier_run_knew_is_not_the_new_one(self):
        self.finalize()
        self.assertEqual(self.later(("standing desk mat", "/converters", 1, 30, 30))["planned_page_exists"], "")
        self.assertEqual([r["change"] for r in self.rows("changes.csv") if "new page: " in r["to"] + r["from"]], ["unknown"] * 2)

    def test_what_became_of_a_link(self):
        for then, now, note, change in (
                (cm.OUTSIDE, cm.OUTSIDE, "", "not yet in the text"), (cm.MISSING, cm.OUTSIDE, "", "not yet in the text"),
                (cm.NOFOLLOW, cm.MISSING, "", "not yet in the text"), (cm.OUTSIDE, cm.IN_TEXT, "", "added"),
                (cm.IN_TEXT, cm.IN_TEXT, "", "fixed"), (cm.IN_TEXT, cm.IN_TEXT, cm.GENERIC, "still to fix"),
                (cm.IN_TEXT, cm.LINK_UNKNOWN, "", "unknown")):
            self.assertEqual(cm.link_change(then, now, note), change)


if __name__ == "__main__":
    unittest.main()
