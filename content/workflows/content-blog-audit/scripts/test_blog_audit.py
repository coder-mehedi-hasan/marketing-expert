#!/usr/bin/env python3
"""Offline tests for blog_audit.py.

No network, no key and no waiting. Most tests build a small crawl by hand in the
shape sitecrawl.py writes. One runs the real crawler over an invented blog, with a
stand-in for the network, from the crawl to the final sheet.

Run:
    python3 -m unittest test_blog_audit -v
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import os
import random
import re
import sys
import tempfile
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blog_audit as ba  # noqa: E402
import sitecrawl  # noqa: E402

TODAY = date(2026, 12, 1)
HOST = "https://blog.example.com"


def days_ago(n: int) -> str:
    return (TODAY - timedelta(days=n)).isoformat()


def link(path, text="a link", in_main=True):
    url = path if "://" in path else HOST + path
    return {"url": url, "text": text, "rel": [], "internal": url.startswith(HOST), "in_main": in_main, "count": 1,
            "is_image_link": False}


def make_page(path, title="A plain post", words=600, published=days_ago(200), modified=None, links=(), **more):
    """One record as sitecrawl writes it: an empty page read by the crawler, with the given facts put in."""
    url = path if "://" in path else HOST + path
    page = sitecrawl.extract_page("<html><body></body></html>", url, keep_text=True)
    text = more.pop("text", None) or " ".join(f"Line {path}{i}." for i in range(20))
    page.update({
        "title": title, "titles": [title] if title else [], "lang": more.pop("lang", "en"),
        "h1": more.pop("h1", [title] if title else []),
        "meta_description": more.pop("description", f"About {path}"),
        "open_graph": {"og:type": more.pop("og_type")} if "og_type" in more else {},
        "canonicals": [{"href_raw": c, "url": c, "in_head": True} for c in more.pop("canonicals", [url])],
        "links": list(links), "word_count_method": more.pop("counted_by", "words"),
    })
    if more.pop("noindex", False):
        page["meta_robots"]["robots"] = ["noindex"]
    page["article"].update({
        "published": published, "published_date": sitecrawl.iso_date(published),
        "modified": modified, "modified_date": sitecrawl.iso_date(modified),
        "author": more.pop("author", "The team"), "schema_types": more.pop("schema", ["BlogPosting"])})
    page["main"].update({
        "word_count": words, "text": text, "text_hash": sitecrawl.hash_text(text), "text_truncated": False,
        "images": more.pop("images", 0), "images_alt_missing": more.pop("no_alt", 0)})
    record = make_record(url, page=page)
    record["found_in"] = ["link"]
    record["robots"]["googlebot"] = more.pop("googlebot", True)
    record["status"] = more.pop("status", 200)
    assert not more, more
    return record


def make_record(url, status=200, redirect_to=None, error=None, page=None, content_type="text/html"):
    url = url if "://" in url else HOST + url
    redirect_to = HOST + redirect_to if redirect_to and "://" not in redirect_to else redirect_to
    return {"url": url, "depth": 1, "found_in": ["link"], "first_referrer": None, "status": status, "reason": "",
            "error": error, "redirect_to": redirect_to, "content_type": content_type, "is_html": True,
            "x_robots": {"*": [], "googlebot": []}, "header_canonical": None,
            "robots": {"crawler": True, "googlebot": True, "googlebot_rule": None}, "in_sitemap": True, "page": page}


def make_crawl(*records, external=(), not_fetched=(), **meta):
    index = make_page("/blog/", "Blog", words=60, published=None, schema=[], og_type="website",
                      links=[link(r["url"], "in the list") for r in records if r["page"]])
    base = {"tool": "sitecrawl", "start_url": index["url"], "finished_at": "2026-12-01T09:00:00+00:00",
            "limit_reached": False, "queued_when_stopped": 0, "interrupted": False,
            "settings": {"include": [], "keep_text": True}}
    return {"meta": {**base, **meta}, "start_chain": [{"url": index["url"], "status": 200}],
            "robots": {"state": "ok"}, "pages": [index, *records], "external": list(external),
            "not_fetched": [{"url": HOST + p, "reason": why} for p, why in not_fetched]}


class Folder(unittest.TestCase):
    """A temporary run folder, and a way to run the script that keeps its output."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.out = holder.name

    def file(self, name, content):
        path = os.path.join(self.out, name)
        with open(path, "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def pages(self, rows, header="Top pages,Clicks,Impressions,CTR,Position", name="Pages.csv"):
        """A Pages export from (path, clicks, impressions, position) rows."""
        lines = [f"{p if '://' in p else HOST + p},{c},{i},1%,{pos}" for p, c, i, pos in rows]
        return ba.read_pages_export(self.file(name, "\n".join([header, *lines]) + "\n"))

    def run_main(self, *argv, **kw):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ba.main(list(argv), **kw)
        return code, out.getvalue(), err.getvalue()

    def read(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8-sig") as f:
            return f.read()

    def rows(self, name):
        return list(csv.DictReader(io.StringIO(self.read(name))))


def inventory(*records, pages=None, **kw):
    crawl_kw = {k: kw.pop(k) for k in ("external", "not_fetched") if k in kw}
    return ba.build_inventory(make_crawl(*records, **crawl_kw), TODAY, pages, **kw)


def posts_of(inv):
    return {p["url"][len(HOST):]: p for p in inv["posts"]}


def one(record, **kw):
    return posts_of(inventory(record, **kw))[record["url"][len(HOST):]]


class KindTest(unittest.TestCase):
    def kind(self, record, post=None, not_post=None):
        return ba.kind_of(record, {HOST + "/blog/"}, post and re.compile(post), not_post and re.compile(not_post))

    def test_article_markup_makes_a_post(self):
        for name in ("Article", "BlogPosting", "NewsArticle", "TechArticle", "HowTo", "Recipe"):
            kind, reason = self.kind(make_page("/blog/a/", schema=[name], published=None))
            self.assertEqual(kind, "post")
            self.assertIn(name, reason)

    def test_og_article_makes_a_post(self):
        self.assertEqual(self.kind(make_page("/a", schema=[], published=None, og_type="article"))[0], "post")

    def test_date_and_enough_words_make_a_post(self):
        self.assertEqual(self.kind(make_page("/a", schema=[], words=119))[0], "other")
        self.assertEqual(self.kind(make_page("/a", schema=[], words=120))[0], "post")
        self.assertEqual(self.kind(make_page("/a", schema=[], words=900, published=None))[0], "other")

    def test_listings(self):
        for path in ("/category/x/", "/blog/tags/x", "/Author/kim", "/topics/a", "/archive/2020/", "/blog/page/2/",
                     "/blog/x?page=3", "/blog/x?a=1&paged=2", "/blog/"):
            self.assertEqual(self.kind(make_page(path))[0], "listing", path)
        self.assertEqual(self.kind(make_page("/x", og_type="website"))[0], "listing")

    def test_unmarked_page_in_the_blogs_folder_is_a_post(self):
        def plain(path="/blog/a/", words=120, **more):
            return make_page(path, schema=[], published=None, words=words, **more)
        pattern = ba.section_pattern("/blog")

        def kinds(*records, include=(pattern,)):
            crawl = make_crawl(*records, settings={"include": list(include), "keep_text": True})
            inv = ba.build_inventory(crawl, TODAY)
            return {p["url"][len(HOST):]: p for p in inv["posts"]}, inv
        posts, _ = kinds(plain(author=None), plain("/blog/short/", words=119), plain("/shop/"), plain("/blog/tag/x/"),
                         plain("/blog/odd/", status=203))
        self.assertEqual(list(posts), ["/blog/a/"])
        self.assertEqual(posts["/blog/a/"]["kind_reason"], "under the blog's folder with 120 words of main content; no "
                                                           "article markup or date was found")
        self.assertTrue({"no_date", "no_author", "no_article_schema"} <= set(posts["/blog/a/"]["flags"]))
        self.assertEqual(kinds(plain(), include=())[0], {})             # the whole site was crawled
        self.assertEqual(ba.kind_of(plain(), set(), None, re.compile("/a/"), "/blog")[0], "other")
        self.assertIn("structured data", ba.kind_of(make_page("/blog/a/"), set(), None, None, "/blog")[1])

    def test_words_like_page_in_a_slug_are_not_listings(self):
        for path in ("/blog/page/about-us", "/blog/landing-page-2", "/blog/x?homepage=2", "/blog/category-design"):
            self.assertEqual(self.kind(make_page(path))[0], "post", path)

    def test_not_a_page(self):
        cases = [(make_record("/a", 301, "/b"), "redirects to"), (make_record("/a", 404), "404"),
                 (make_record("/a", 0, error="timeout"), "timeout"),
                 (make_record("/a.pdf", content_type="application/pdf"), "application/pdf")]
        for record, words in cases:
            kind, reason = self.kind(record, post=".")
            self.assertEqual(kind, "not_a_page")
            self.assertIn(words, reason)

    def test_patterns_win_and_the_not_pattern_wins_over_both(self):
        self.assertEqual(self.kind(make_page("/tag/x"), post="/tag/")[0], "post")
        self.assertEqual(self.kind(make_page("/blog/a"), not_post="/blog/a")[0], "other")
        self.assertEqual(self.kind(make_page("/blog/a"), post="/blog/", not_post="/blog/a")[0], "other")

    def test_page_that_looks_like_a_missed_post_is_pointed_out(self):
        lost = make_page("/blog/lost/", schema=[], published=None)
        inv = inventory(make_page("/blog/a/"), lost)
        found = next(o for o in inv["other_pages"] if o["url"] == lost["url"])
        self.assertTrue(found["looks_like_a_post"])
        self.assertTrue(any("--post-pattern" in w for w in inv["warnings"]))


class FactsTest(unittest.TestCase):
    def test_site_name_comes_off_the_titles(self):
        records = [make_page(f"/blog/{i}/", f"{word} | Tidewell Pumps") for i, word in
                   enumerate(["Pump care", "Seal swaps", "Valve sizes"])]
        inv = inventory(*records)
        self.assertEqual(inv["site_names_removed"], ["Tidewell Pumps"])
        self.assertEqual(posts_of(inv)["/blog/0/"]["title_clean"], "Pump care")
        self.assertEqual(inv["topic_groups"], [])

    def test_site_name_needs_half_the_pages_and_at_least_three(self):
        self.assertEqual(ba.site_names(["a | X", "b | X"], 2), set())
        self.assertEqual(ba.site_names(["a | X", "b | X", "c | X"], 6), {"x"})
        self.assertEqual(ba.site_names(["a | X", "b | X", "c | X"], 7), set())

    def test_clean_title_keeps_the_inside(self):
        for mark in ("|", "-", "\u2013", "\u2014", "\u00b7", ":"):
            self.assertEqual(ba.clean_title(f"Part 1 {mark} Setup {mark} Acme", {"acme"}), f"Part 1 {mark} Setup")
        self.assertEqual(ba.clean_title("Acme", {"acme"}), "Acme")
        self.assertEqual(ba.clean_title("Acme | Blog", {"acme", "blog"}), "Acme")      # something always stays

    def test_links_in(self):
        a = make_page("/blog/a/")
        b = make_page("/blog/b/", links=[link("/blog/a/", "read a"), link("/blog/a/", "menu", in_main=False)])
        c = make_page("/blog/c/", links=[link("/blog/old-a", "read a")])
        tag = make_page("/tag/x/", links=[link("/blog/a/", "listed")])
        about = make_page("/about/", schema=[], published=None, links=[link("/blog/a/", "side", in_main=False)])
        post = posts_of(inventory(a, b, c, tag, about, make_record("/blog/old-a", 301, "/blog/a/")))["/blog/a/"]
        self.assertEqual((post["links_in"], post["links_in_from_posts"], post["links_in_from_listings"],
                          post["links_in_from_other"]), (5, 2, 2, 1))
        self.assertEqual(post["body_links_in"], 2)
        self.assertEqual(post["anchor_texts"], ["read a"])

    def test_a_copy_of_a_page_is_not_a_second_link(self):
        a = make_page("/blog/a/", links=[])
        copy_of_a = make_page("/blog/a/?ref=x", links=[link("/blog/a/")], canonicals=[HOST + "/blog/a/"])
        self.assertEqual(posts_of(inventory(a, copy_of_a))["/blog/a/"]["body_links_in"], 0)

    def test_links_out(self):
        post = one(make_page("/blog/a/", links=[
            link("/gone"), link("/moved"), link("/moved-to-gone"), link("/fine"), link("/never-fetched"),
            link("https://down.example.org/"), link("https://shy.example.org/"), link("https://new.example.org/"),
            link("/blog/a/"), link("/gone-menu", in_main=False)]),
            external=[{"url": "https://down.example.org/", "status": 404, "error": None, "checked": True},
                      {"url": "https://shy.example.org/", "status": 403, "error": None, "checked": True},
                      {"url": "https://new.example.org/", "status": None, "error": None, "checked": False}])
        # Only what was checked and failed is broken: not the unfetched pages, nor the site that turned a script away.
        self.assertEqual([b["url"] for b in post["broken_links"]], ["https://down.example.org/"])
        self.assertEqual(post["links_out_internal"], 5)
        self.assertEqual(post["links_out_external"], 3)

    def test_broken_and_redirected_links(self):
        inv = inventory(
            make_page("/blog/a/", links=[link("/gone"), link("/moved"), link("/moved-to-gone"), link("/down"),
                                         link("https://off.example.org/"), link("https://shy.example.org/"),
                                         link("/gone-menu", in_main=False)]),
            make_record("/gone", 404), make_record("/moved", 301, "/blog/b/"), make_record("/moved-to-gone", 301, "/gone"),
            make_record("/down", 0, error="timeout"), make_record("/gone-menu", 410), make_page("/blog/b/"),
            external=[{"url": "https://off.example.org/", "status": 500, "error": None, "checked": True},
                      {"url": "https://shy.example.org/", "status": 403, "error": None, "checked": True}])
        post = posts_of(inv)["/blog/a/"]
        self.assertEqual([b["url"] for b in post["broken_links"]],
                         [HOST + "/gone", HOST + "/moved-to-gone", HOST + "/down", "https://off.example.org/"])
        self.assertEqual([b["url"] for b in post["redirected_links"]], [HOST + "/moved"])
        self.assertEqual([b["url"] for b in post["refused_links"]], ["https://shy.example.org/"])
        self.assertIn("4 broken links in the text", post["fixes"])
        self.assertEqual([(b["url"], b["pages"]) for b in inv["broken_menu_links"]], [(HOST + "/gone-menu", 1)])

    def test_canonical_states(self):
        url = HOST + "/blog/a/"
        cases = [([url], "self", True), ([], "missing", True), ([HOST + "/b"], "other", False),
                 ([url, HOST + "/b"], "several", True)]
        for canonicals, state, indexable in cases:
            post = one(make_page("/blog/a/", canonicals=canonicals))
            self.assertEqual((post["canonical"], post["indexable"]), (state, indexable))

    def test_canonical_that_redirects_back_is_self(self):
        records = make_page("/blog/a/", canonicals=[HOST + "/blog/a"]), make_record("/blog/a", 301, "/blog/a/")
        self.assertEqual(posts_of(inventory(*records))["/blog/a/"]["canonical"], "self")

    def test_not_indexable_reasons(self):
        self.assertIn("noindex", one(make_page("/a", noindex=True))["not_indexable_reason"])
        self.assertIn("Googlebot", one(make_page("/a", googlebot=False))["not_indexable_reason"])
        self.assertIn("203", one(make_page("/a", status=203))["not_indexable_reason"])
        by_header = make_page("/a")
        by_header["x_robots"]["googlebot"] = ["none"]
        self.assertFalse(one(by_header)["indexable"])
        self.assertTrue(one(make_page("/a", googlebot=None))["indexable"])      # robots.txt gave no answer

    def test_dates(self):
        post = one(make_page("/a", published=days_ago(900), modified=days_ago(10)))
        self.assertEqual((post["age_days"], post["days_since_touched"], post["last_touched_source"]),
                         (900, 10, "modified"))
        post = one(make_page("/a", published=days_ago(5), modified=days_ago(10)))
        self.assertEqual((post["days_since_touched"], post["last_touched_source"]), (5, "published"))
        post = one(make_page("/a", published="3 March 2024"))
        self.assertIsNone(post["days_since_touched"])
        self.assertNotIn("no_date", post["flags"])
        self.assertTrue(any("3 March 2024" in f for f in post["fixes"]))

    def test_reading_ease_on_known_text(self):
        text = "Intro\nThe cat sat on the mat. The dog ran to the park.\nA short caption"
        ease = ba.reading_ease(text, ["Intro"], "en-GB")
        self.assertEqual((ease["sentences"], ease["words_per_sentence"], ease["words_per_paragraph"]), (2, 6.0, 12.0))
        self.assertEqual(ease["flesch_estimate"], round(206.835 - 1.015 * 6 - 84.6, 1))     # every word has one syllable
        self.assertEqual(ease["long_sentence_share"], 0)

    def test_sentences_are_not_split_at_titles_or_decimals(self):
        ease = ba.reading_ease("Dr. Finch set it to 9.5 bar, e.g. for light roasts. Then it worked.", [], "en")
        self.assertEqual(ease["sentences"], 2)

    def test_no_flesch_score_outside_english(self):
        for lang in ("de", None, "fr-FR"):
            ease = ba.reading_ease("Der Hund lief schnell in den Park.", [], lang)
            self.assertIsNone(ease["flesch_estimate"])
            self.assertEqual(ease["sentences"], 1)
        self.assertIsNone(ba.reading_ease("x. y.", [], "ja", "characters")["sentences"])

    def test_syllables(self):
        self.assertEqual([ba.syllables(w) for w in ("the", "make", "file", "table", "coffee", "rhythm")],
                         [1, 1, 1, 2, 2, 1])


class FlagTest(Folder):
    def flags(self, record=None, **kw):
        return one(record or make_page("/blog/a/", **kw))["flags"]

    def traffic(self, now, before=None):
        """Flags of one post given (clicks, impressions, position) for one or two periods."""
        pages = self.pages([("/blog/a/", *now)])
        previous = self.pages([("/blog/a/", *before)]) if before else None
        return one(make_page("/blog/a/"), pages=pages, pages_previous=previous)["flags"]

    def test_thin(self):
        self.assertIn("thin", self.flags(words=299))
        self.assertNotIn("thin", self.flags(words=300))

    def test_stale(self):
        self.assertNotIn("stale", self.flags(published=days_ago(730)))
        self.assertIn("stale", self.flags(published=days_ago(731)))
        self.assertNotIn("stale", self.flags(published=days_ago(900), modified=days_ago(3)))
        for page, words in ((dict(published=days_ago(900)), "Published 900 days ago, with no later update"),
                            (dict(published=days_ago(999), modified=days_ago(900)), "Last updated 900 days ago")):
            self.assertIn(words, one(make_page("/blog/a/", **page))["flag_details"]["stale"])

    def test_no_date(self):
        self.assertIn("no_date", self.flags(published=None))
        self.assertNotIn("no_date", self.flags(published=None, modified=days_ago(3)))

    def test_old_year(self):
        for title, old in (("Best pumps 2025", True), ("Best pumps 2026", False), ("Pumps 2024 to 2026", False),
                           ("Write 2000+ words", False), ("Save $2000 a year", False), ("Plan for 2027", False)):
            self.assertEqual("old_year_in_title" in self.flags(title=title), old, title)
        self.assertIn("old_year_in_title", self.flags(title="Best pumps", h1=["Best pumps of 2023"]))

    def test_orphan_and_weakly_linked(self):
        index = make_page("/blog/", "Blog", schema=[], published=None)
        lonely = make_page("/blog/a/")
        crawl = make_crawl(lonely)
        crawl["pages"][0] = index
        self.assertIn("orphan", ba.build_inventory(crawl, TODAY)["posts"][0]["flags"])
        self.assertIn("weakly_linked", self.flags())            # only the list links to it
        for count, weak in ((1, True), (2, False)):
            others = [make_page(f"/blog/x{i}/", f"T{i}", links=[link("/blog/a/")]) for i in range(count)]
            flags = posts_of(inventory(lonely, *others))["/blog/a/"]["flags"]
            self.assertEqual("weakly_linked" in flags, weak)
            self.assertNotIn("orphan", flags)

    def test_markup_flags(self):
        flags = self.flags(title=None, h1=[], description=None, author=None, schema=[], og_type="article",
                           images=3, no_alt=1)
        for name in ("missing_title", "missing_h1", "missing_meta_description", "no_author", "no_article_schema",
                     "images_without_alt", "no_links_out"):
            self.assertIn(name, flags)
        clean = self.flags(links=[link("/blog/b/")], images=2)
        self.assertEqual(clean, ["weakly_linked"])
        self.assertIn("several_h1", self.flags(h1=["One", "Two"]))

    def test_long_title_is_measured_without_the_site_name(self):
        self.assertNotIn("long_title", self.flags(title="x" * 60))
        self.assertIn("long_title", self.flags(title="x" * 61))
        records = [make_page(f"/blog/{i}/", str(i) * 55 + " | Tidewell Pumps") for i in range(3)]
        self.assertNotIn("long_title", posts_of(inventory(*records))["/blog/1/"]["flags"])

    def test_duplicates_of_title_and_description(self):
        inv = posts_of(inventory(make_page("/a", "Same", description="d"), make_page("/b", "same", description="d"),
                                 make_page("/c", "Same", description="d", noindex=True)))
        self.assertTrue({"duplicate_title", "duplicate_meta_description"} <= set(inv["/a"]["flags"]))
        self.assertIn("1 other post", inv["/a"]["flag_details"]["duplicate_title"])
        self.assertNotIn("duplicate_title", inv["/c"]["flags"])

    def test_hard_to_read(self):
        def text(n):
            return " ".join(["word"] * n) + "."
        self.assertNotIn("hard_to_read", self.flags(text=text(25)))
        self.assertIn("hard_to_read", self.flags(text=text(26)))

    def test_declining(self):
        self.assertIn("declining", self.traffic((30, 500, 40), (40, 500, 40)))         # exactly 25% and 10 clicks
        self.assertNotIn("declining", self.traffic((76, 500, 40), (100, 500, 40)))     # 24%
        self.assertNotIn("declining", self.traffic((1, 500, 40), (10, 500, 40)))       # 9 clicks
        self.assertNotIn("declining", self.traffic((1, 500, 40)))

    def test_rising(self):
        self.assertIn("rising", self.traffic((50, 500, 40), (40, 500, 40)))
        self.assertNotIn("rising", self.traffic((49, 500, 40), (40, 500, 40)))
        self.assertIn("rising", self.traffic((10, 500, 40), (0, 0, 0)))

    def test_striking_distance(self):
        for position, impressions, expected in ((8, 100, True), (7.9, 100, False), (20, 100, True), (20.1, 100, False),
                                                (9, 99, False)):
            self.assertEqual("striking_distance" in self.traffic((3, impressions, position)), expected)

    def test_no_clicks(self):
        self.assertIn("no_clicks", self.traffic((0, 40, 30)))
        self.assertNotIn("no_clicks", self.traffic((1, 40, 30)))
        self.assertNotIn("no_clicks", self.flags())             # traffic not known

    def band(self, clicks, impressions=200, peers=4):
        """The flags of a post among `peers` others, all at position 8 and a CTR of 10%."""
        rows = [("/blog/a/", clicks, impressions, 8)] + [(f"/blog/p{i}/", 100, 1000, 8) for i in range(peers)]
        records = [make_page("/blog/a/")] + [make_page(f"/blog/p{i}/", f"Topic{i}") for i in range(peers)]
        return posts_of(inventory(*records, pages=self.pages(rows)))["/blog/a/"]["flags"]

    def test_low_ctr(self):
        self.assertIn("low_ctr", self.band(9))
        self.assertNotIn("low_ctr", self.band(10))              # exactly half the median
        self.assertNotIn("low_ctr", self.band(5, impressions=199))
        self.assertNotIn("low_ctr", self.band(5, peers=3))      # too few posts in the band

    def test_ctr_bands(self):
        cases = {1: (1, 3), 3.4: (1, 3), 3.5: (4, 10), 10.4: (4, 10), 10.5: (11, 20), 20.4: (11, 20), 20.5: None, None: None}
        self.assertEqual({p: ba.ctr_band(p) for p in cases}, cases)

    def test_top_posts(self):
        def top(count, clicks=1):
            posts = [{"url": str(i), "clicks": i * clicks, "traffic_known": True, "links_in": 0, "words": 1}
                     for i in range(count)]
            return sorted(ba.top_posts(posts), key=int)
        self.assertEqual(top(5), ["4"])
        self.assertEqual(top(10), ["9"])
        self.assertEqual(top(11), ["9", "10"])
        self.assertEqual(top(70), [str(i) for i in range(63, 70)])
        self.assertEqual(top(5, clicks=0), [])


class CountsTest(Folder):
    def test_analytics_export(self):
        path = self.file("ga.csv", "# ----\n# Pages\n#\n\nPage path and screen class,Views,Views per active user,Key events\n"
                                   ",900,1.1,9\n/blog/a/,800,1.2,3\n/blog/a/?utm_source=mail,100,1,1.5\n(not set),5,1,0\n")
        export = ba.read_counts_export(path, "Pages.csv", ba.ANALYTICS_COUNTS, ("views",))
        inv = posts_of(inventory(make_page("/blog/a/"), make_page("/blog/b/", "Other"), analytics=export))
        self.assertEqual((inv["/blog/a/"]["views"], inv["/blog/a/"]["conversions"]), (900, 4.5))
        self.assertIsNone(inv["/blog/b/"]["views"])         # not in the file: not known

    def test_linked_pages_export(self):
        path = self.file("links.csv", f"Target page,Incoming links,Linking sites\n{HOST}/blog/a/,40,7\n{HOST}/old,5,9\n")
        export = ba.read_counts_export(path, "Top linked pages.csv", ba.LINK_COUNTS, ("external_links", "linking_sites"))
        inv = posts_of(inventory(make_page("/blog/a/"), make_page("/blog/b/", "Other"),
                                 make_record("/old", 301, "/blog/a/"), links=export))
        # Links are added up. The same site may link to both addresses, so sites are not.
        self.assertEqual((inv["/blog/a/"]["external_links"], inv["/blog/a/"]["linking_sites"]), (45, 9))
        self.assertIsNone(inv["/blog/b/"]["external_links"])


class JoinTest(Folder):
    def test_spellings_and_redirects(self):
        rows = [("/blog/a/", 10, 100, 2), (HOST + "/blog/a", 1, 10, 2), ("http://blog.example.com/blog/a/", 2, 10, 2),
                ("https://www.blog.example.com/blog/a/", 3, 10, 2), ("/blog/a/#part", 4, 10, 2), ("/old-a", 5, 100, 10),
                ("/older-a", 6, 100, 10), ("/about/", 7, 10, 1), ("/nowhere/", 8, 10, 1), ("/loop", 9, 10, 1)]
        inv = inventory(make_page("/blog/a/"), make_page("/about/", schema=[], published=None),
                        make_record("/old-a", 301, "/blog/a/"), make_record("/older-a", 302, "/old-a"),
                        make_record("/loop", 301, "/loop"), pages=self.pages(rows))
        post, joined = posts_of(inv)["/blog/a/"], inv["exports"]["pages"]
        self.assertEqual(post["clicks"], 31)
        self.assertEqual(post["impressions"], 340)
        self.assertEqual(post["position"], round((140 * 2 + 200 * 10) / 340, 2))
        self.assertAlmostEqual(post["ctr"], 31 / 340)
        self.assertEqual({k: joined[k] for k in ("rows", "matched_to_posts", "matched_to_other_pages", "not_matched",
                                                 "matched_exactly", "matched_by_spelling", "matched_through_redirect")},
                         {"rows": 10, "matched_to_posts": 7, "matched_to_other_pages": 1, "not_matched": 2,
                          "matched_exactly": 3, "matched_by_spelling": 3, "matched_through_redirect": 2})
        self.assertEqual([u["clicks"] for u in joined["unmatched"]], [9, 8])

    def test_path_only_values(self):
        pages = ba.read_pages_export(self.file("p.csv", "Page,Clicks\n/blog/a/,5\nblog.example.com/blog/a,2\n"))
        self.assertEqual(one(make_page("/blog/a/"), pages=pages)["clicks"], 7)

    def test_two_pages_that_differ_only_in_the_slash_stay_apart(self):
        pages = self.pages([("/blog/a/", 5, 10, 1), ("/blog/a", 3, 10, 1), ("http://blog.example.com/blog/a", 1, 10, 1)])
        inv = posts_of(inventory(make_page("/blog/a/"), make_page("/blog/a", "B"), pages=pages))
        self.assertEqual((inv["/blog/a/"]["clicks"], inv["/blog/a"]["clicks"]), (5, 4))

    def test_reason_for_rows_with_no_page(self):
        pages = self.pages([("/blog/a/", 5, 10, 1), ("/shop/", 4, 10, 1), ("/blog/lost/", 3, 10, 1)])
        inv = inventory(make_page("/blog/a/"), pages=pages, not_fetched=[("/shop/", "excluded")])
        why = [u["why"] for u in inv["exports"]["pages"]["unmatched"]]
        self.assertIn("outside the part", why[0])
        self.assertIn("deleted", why[1])

    def limit(self, count, unusable=0):
        rows = [("/blog/a/", 50, 500, 3)] + [(f"/p{i}", 1, 10, 9) for i in range(count - 1 - unusable)]
        pages = self.pages(rows + [("/x", "bad", 1, 1)] * unusable)
        inv = inventory(make_page("/blog/a/"), make_page("/blog/b/", "Missing one"), pages=pages)
        return posts_of(inv)["/blog/b/"], inv

    def test_under_the_row_limit_a_missing_post_had_no_traffic(self):
        post, inv = self.limit(999)
        self.assertTrue(post["traffic_known"])
        self.assertEqual((post["clicks"], post["impressions"], post["position"]), (0, 0, None))
        self.assertIn("no_clicks", post["flags"])
        self.assertFalse(inv["exports"]["pages"]["at_row_limit"])

    def test_at_the_row_limit_a_missing_post_is_not_known(self):
        for count, unusable in ((1000, 0), (1000, 5), (1200, 0)):       # rows that cannot be read count too
            post, inv = self.limit(count, unusable)
            self.assertFalse(post["traffic_known"])
            self.assertIsNone(post["clicks"])
            self.assertNotIn("no_clicks", post["flags"])
            self.assertTrue(posts_of(inv)["/blog/a/"]["traffic_known"])
            self.assertTrue(any("not known" in w for w in inv["warnings"]))

    def test_the_limit_counts_for_the_earlier_period_on_its_own(self):
        before = self.pages([(f"/p{i}", 1, 10, 9) for i in range(999)] + [("/blog/b/", 1, 10, 9)], name="before.csv")
        inv = inventory(make_page("/blog/a/"), make_page("/blog/b/", "B"),
                        pages=self.pages([("/blog/a/", 50, 500, 3)]), pages_previous=before)
        post = posts_of(inv)["/blog/a/"]
        self.assertEqual((post["clicks"], post["clicks_previous"], post["clicks_change"]), (50, None, None))
        self.assertNotIn("rising", post["flags"])

    def test_a_post_whose_row_cannot_be_read_is_not_known(self):
        post = posts_of(inventory(make_page("/blog/a/"), make_page("/blog/b/", "B"), pages=self.pages(
            [("/blog/a/", "lots", 5, 1), ("/blog/b/", 5, 10, 1)])))["/blog/a/"]
        self.assertFalse(post["traffic_known"])

    def test_an_export_that_matches_no_post_gives_no_zeros(self):
        inv = inventory(make_page("/blog/a/"), pages=self.pages([("/shop/", 5, 10, 1)]))
        self.assertFalse(posts_of(inv)["/blog/a/"]["traffic_known"])
        self.assertTrue(any("matched a post" in w for w in inv["warnings"]))

    def test_a_short_export_with_few_posts_is_questioned(self):
        def warned(in_export, count=1):
            rows = [(f"/blog/p{i}/", 5, 50, 30) for i in range(in_export)] + [(f"/x{i}", 1, 1, 1) for i in range(count)]
            records = [make_page(f"/blog/p{i}/", f"Topic{i}") for i in range(4)] + [make_page("/n/", "Nn", noindex=True)]
            text = [w for w in inventory(*records, pages=self.pages(rows))["warnings"] if "how it was filtered" in w]
            return text[0] if text else ""
        self.assertIn("Only 1 of the 4 posts", warned(1))
        self.assertEqual(warned(2), "")                 # half of them
        self.assertEqual(warned(1, count=999), "")      # at the row limit nothing is read as zero

    def test_an_export_of_another_site_stops(self):
        with self.assertRaises(ba.InputProblem) as caught:
            inventory(make_page("/blog/a/"), pages=self.pages([("https://other.example/a", 5, 10, 1)]))
        self.assertIn("other.example", str(caught.exception))

    def test_change_between_periods(self):
        post = one(make_page("/blog/a/"), pages=self.pages([("/blog/a/", 252, 900, 8.4)]),
                   pages_previous=self.pages([("/blog/a/", 420, 1000, 5.2)]))
        self.assertEqual((post["clicks_change"], post["clicks_change_pct"], post["impressions_change"],
                          post["position_change"]), (-168, -40.0, -100, 3.2))
        self.assertEqual(post["flag_details"]["declining"], "Clicks fell from 420 to 252 (-40%)")

    def test_a_position_of_zero_is_no_position(self):
        post = one(make_page("/blog/a/"), pages=self.pages([("/blog/a/", 8, 640, 24)]),
                   pages_previous=self.pages([("/blog/a/", 0, 0, 0)]))
        self.assertIsNone(post["position_previous"])
        self.assertIsNone(post["position_change"])
        self.assertIsNone(post["clicks_change_pct"])

    def test_no_export_is_said_first(self):
        inv = inventory(make_page("/blog/a/"))
        self.assertIn("No Search Console export", inv["warnings"][0])
        self.assertIsNone(posts_of(inv)["/blog/a/"]["clicks"])


def words_text(seed, count):
    rng = random.Random(seed)
    return " ".join(f"w{rng.randrange(5000)}" for _ in range(count))


class GroupTest(Folder):
    def test_title_words(self):
        words = ba.title_words({"title_clean": "How to Size Pumps in 2024: 7 tips", "h1": "The pump\u2019s size"})
        self.assertEqual(words, {"size", "pump", "tip"})
        self.assertEqual(ba.title_words({"title_clean": "Gross margins", "h1": None}), {"gross", "margin"})

    def test_title_overlap_threshold(self):
        def joined(a, b):
            return bool(inventory(make_page("/a", a), make_page("/b", b))["topic_groups"])
        self.assertTrue(joined("pump seal repair", "pump seal cost"))           # 2 of 4 words
        self.assertFalse(joined("pump seal repair", "pump seal cost list"))     # 2 of 5
        self.assertFalse(joined("pump", "pump"))                                # one word is not enough

    def test_groups_connect_and_carry_what_joined_them(self):
        inv = inventory(make_page("/a", "pump seal repair"), make_page("/b", "pump seal cost"),
                        make_page("/c", "valve sizes"))
        group = inv["topic_groups"][0]
        self.assertEqual(sorted(group["posts"]), [HOST + "/a", HOST + "/b"])
        self.assertEqual(group["shared_title_words"], ["pump", "seal"])
        self.assertIn("overlap", posts_of(inv)["/a"]["flags"])

    def primary(self, pages=None, extra=(), **words):
        records = [make_page(f"/{name}", "pump seal repair", words=count) for name, count in words.items()]
        return inventory(*records, *extra, pages=pages)["topic_groups"][0]["primary"][len(HOST):]

    def test_primary_by_clicks_then_links_then_words(self):
        linker = make_page("/x", "elsewhere", links=[link("/b")])
        clicks = self.pages([("/c", 9, 10, 1), ("/a", 1, 10, 1)])
        self.assertEqual(self.primary(a=900, b=500, c=400), "/a")
        self.assertEqual(self.primary(extra=[linker], a=900, b=500, c=400), "/b")
        self.assertEqual(self.primary(pages=clicks, extra=[linker], a=900, b=500, c=400), "/c")

    def test_near_duplicates(self):
        base = words_text(1, 500)
        close, far = base + " " + words_text(2, 50), words_text(3, 500)
        self.assertGreater(ba.sketch_overlap(ba.sketch(base), ba.sketch(close)), 0.75)
        self.assertLess(ba.sketch_overlap(ba.sketch(base), ba.sketch(far)), 0.1)
        self.assertEqual(ba.sketch_overlap(ba.sketch("too short"), ba.sketch("too short")), 0)
        inv = posts_of(inventory(make_page("/a", "One", text=base), make_page("/b", "Two", text=close),
                                 make_page("/c", "Three", text=far)))
        self.assertIn("near_duplicate", inv["/a"]["flags"])
        self.assertIn("near_duplicate", inv["/b"]["flags"])
        self.assertNotIn("near_duplicate", inv["/c"]["flags"])

    def test_same_text(self):
        text = words_text(1, 300)
        inv = posts_of(inventory(make_page("/a", "One", text=text), make_page("/b", "Two", text=text.upper(), words=5)))
        self.assertIn("duplicate_content", inv["/a"]["flags"])
        self.assertNotIn("near_duplicate", inv["/a"]["flags"])
        self.assertEqual((inv["/a"]["suggested"], inv["/b"]["suggested"]), ("keep", "merge"))

    def test_empty_pages_and_unlisted_posts_are_not_duplicates(self):
        text = words_text(1, 300)
        empty = [make_page(f"/{i}", f"T{i}", words=0, text=" ") for i in range(3)]
        inv = inventory(*empty, make_page("/a", "One", text=text), make_page("/b", "Two", text=text, noindex=True))
        self.assertEqual(inv["topic_groups"], [])

    def queries(self, *rows):
        lines = [f"{HOST}{p},{q},{c},{i}" for p, q, c, i in rows]
        return ba.read_queries_export(self.file("q.csv", "\n".join(["page,query,clicks,impressions", *lines])))

    def test_main_query_shared_by_two_posts_joins_them(self):
        records = [make_page("/a", "Alpha"), make_page("/b", "Beta"), make_page("/hub", "Hub")]
        inv = inventory(*records, queries=self.queries(
            ("/a", "seal kit", 9, 500), ("/b", "Seal kit", 1, 90), ("/hub", "seal kit", 2, 60), ("/hub", "pumps", 80, 900)))
        self.assertEqual(sorted(inv["topic_groups"][0]["posts"]), [HOST + "/a", HOST + "/b"])
        self.assertEqual(inv["topic_groups"][0]["shared_queries"], ["seal kit"])
        shared = inv["shared_queries"][0]
        self.assertEqual(len(shared["posts"]), 3)           # all three are listed, the hub is not joined
        self.assertEqual(shared["main_query_of"], [HOST + "/a", HOST + "/b"])

    def test_shared_query_needs_ten_impressions_each(self):
        for impressions, count in ((9, 0), (10, 1)):
            inv = inventory(make_page("/a", "Alpha"), make_page("/b", "Beta"),
                            queries=self.queries(("/a", "seal", 9, 500), ("/b", "seal", 0, impressions)))
            self.assertEqual(len(inv["shared_queries"]), count)

    def test_top_queries_keep_five_by_clicks_and_add_up_rows(self):
        rows = [("/a", f"q{i}", i, 100) for i in range(7)] + [("/a", "q1", 20, 5)]
        found = one(make_page("/a"), queries=self.queries(*rows))["top_queries"]
        self.assertEqual([(q["query"], q["clicks"]) for q in found],
                         [("q1", 21), ("q6", 6), ("q5", 5), ("q4", 4), ("q3", 3)])

    def test_queries_with_no_page_column(self):
        export = ba.read_queries_export(self.file("q.csv", "Top queries,Clicks,Impressions\npump,5,100\n"))
        inv = inventory(make_page("/a"), queries=export)
        self.assertEqual(inv["property_queries"][0]["query"], "pump")
        self.assertTrue(any("no page column" in w for w in inv["warnings"]))
        self.assertEqual(posts_of(inv)["/a"]["top_queries"], [])


class SuggestTest(Folder):
    """One post, /blog/a/, with 600 words, 200 days old, linked twice from other posts' text."""

    def suggest(self, row=None, before=None, others=(), links_in=2, median=600, export_links=None, **page):
        fillers = [make_page(f"/blog/f{i}/", f"Filler{i}", words=median, links=[link("/blog/a/")] if i < links_in else [])
                   for i in range(3)]
        rows = [(f"/blog/f{i}/", 1, 10, 50) for i in range(3)]
        pages = self.pages(rows + ([("/blog/a/", *row)] if row else [])) if row != () else None
        previous = self.pages(rows + [("/blog/a/", *before)]) if before else None
        links = None
        if export_links:
            links = {"file": "l", "row_count": 1, "unusable": 0, "notes": [],
                     "rows": [{"url": "/blog/a/", "external_links": export_links}]}
        inv = inventory(make_page("/blog/a/", **page), *fillers, *others, pages=pages, pages_previous=previous, links=links)
        return posts_of(inv)["/blog/a/"]

    def check(self, action, *args, **kw):
        post = self.suggest(*args, **kw)
        self.assertEqual(post["suggested"], action, post["reasons"])
        self.assertTrue(post["reasons"])
        return post

    def test_not_indexable_comes_before_everything(self):
        post = self.check("review", noindex=True, words=50, published=days_ago(999), links_in=0)
        self.assertIn("noindex", " ".join(post["reasons"]))

    def test_merge_comes_before_remove(self):
        rival = make_page("/blog/rival/", "pump seal repair", words=2000)
        post = self.check("merge", others=[rival], title="pump seal repair", words=50, published=days_ago(999), links_in=0)
        self.assertEqual(post["suggested_merge_into"], rival["url"])
        self.assertIn("pump, repair, seal", post["reasons"][0])

    def test_post_joined_only_through_another_is_reviewed(self):
        others = [make_page("/blog/b/", "pump seal cost", words=700), make_page("/blog/c/", "pump cost list", words=2000)]
        post = self.check("review", others=others, title="pump seal repair", words=650, links_in=0)
        self.assertIn("only through another post", post["reasons"][0])

    def test_remove_needs_no_clicks_and_two_weak_points(self):
        self.check("remove", words=50, published=days_ago(999))
        self.check("remove", words=50, links_in=1)
        self.check("remove", published=days_ago(999), links_in=0)
        self.check("keep", words=50)
        self.check("keep", (1, 10, 50), words=50, published=days_ago(999), links_in=0)

    def test_unknown_traffic_never_leads_to_remove(self):
        self.check("review", (), words=50, published=days_ago(999), links_in=0)

    def test_new_post_is_not_removed(self):
        self.check("review", words=50, links_in=0, published=days_ago(89))
        self.check("remove", words=50, links_in=0, published=days_ago(90))

    def test_strongest_post_of_a_group_is_not_removed(self):
        rival = make_page("/blog/rival/", "pump seal repair", words=10)
        post = self.check("review", others=[rival], title="pump seal repair", words=50, published=days_ago(999), links_in=1)
        self.assertIn("strongest post", post["reasons"][0])

    def test_remove_names_links_from_other_sites(self):
        post = self.check("remove", words=50, published=days_ago(999), export_links=4)
        self.assertIn("4 links from other sites", post["reasons"][-1])

    def test_declining_is_a_refresh_before_striking_distance(self):
        post = self.check("refresh", (50, 1000, 8), (100, 1000, 6), words=100)
        self.assertEqual(post["reasons"][0], "Clicks fell from 100 to 50 (-50%)")

    def test_old_post_with_impressions_is_a_refresh(self):
        self.check("refresh", (1, 50, 40), published=days_ago(999))
        self.check("keep", (1, 49, 40), published=days_ago(999))
        self.check("refresh", (1, 50, 40), title="Best pumps 2024")

    def test_striking_distance(self):
        self.check("expand", (5, 100, 8), words=299, median=200)
        self.check("expand", (5, 100, 8), words=599)
        self.check("refresh", (5, 100, 8), words=600)
        self.check("keep", (5, 100, 7.9), words=599)

    def test_rising_post_is_left_alone(self):
        for words in (100, 600):
            post = self.check("keep", (50, 1000, 9), (20, 900, 12), words=words)
            self.assertEqual(post["reasons"][0], "Clicks are rising: leave it as it is")
        old = self.check("refresh", (50, 1000, 9), (20, 900, 12), published=days_ago(999))
        self.assertIn("Clicks rose from 20 to 50 (+150%)", old["reasons"])

    def test_low_ctr_is_a_retitle_only_outside_striking_distance(self):
        peers = [make_page(f"/blog/p{i}/", f"Peer{i}") for i in range(4)]

        def run(position):
            rows = [("/blog/a/", 9, 1000, position)] + [(f"/blog/p{i}/", 100, 1000, position) for i in range(4)]
            return posts_of(inventory(make_page("/blog/a/"), *peers, pages=self.pages(rows)))["/blog/a/"]
        self.assertEqual(run(2)["suggested"], "retitle")
        self.assertEqual(run(6)["suggested"], "retitle")
        self.assertEqual(run(8)["suggested"], "refresh")
        self.assertIn("0.9% of searchers", " ".join(run(8)["reasons"]))

    def test_without_traffic(self):
        self.check("refresh", (), published=days_ago(999))
        self.check("refresh", (), title="Best pumps 2024")
        self.check("review", (), title="Best pumps 2024", words=50, published=days_ago(999))
        self.check("review", (), words=50)
        self.check("keep", ())

    def test_top_post_is_never_merged_or_removed(self):
        rows = [("/a", 90, 900, 2), ("/b", 100, 900, 2)] + [(f"/f{i}", 1, 10, 50) for i in range(10)]
        inv = posts_of(inventory(make_page("/a", "pump seal repair"), make_page("/b", "pump seal repair"),
                                 *[make_page(f"/f{i}", f"Filler{i}") for i in range(10)], pages=self.pages(rows)))
        self.assertIn("top_post", inv["/a"]["flags"])
        self.assertEqual(inv["/a"]["suggested"], "review")
        self.assertIn("top post", inv["/a"]["reasons"][0])

    def test_keep_says_when_nobody_clicked(self):
        self.assertIn("nobody clicked", self.check("keep")["reasons"][0])
        self.assertEqual(self.check("keep", (1, 10, 50))["reasons"][0], "No rule asks for a change")


class StepTest(Folder):
    """The inventory and finalize steps through the command line."""

    def setUp(self):
        super().setUp()
        text = words_text(9, 200)
        crawl = make_crawl(
            make_page("/blog/star/", "Pump basics", links=[link("/blog/copy/"), link("/gone")]),
            make_page("/blog/copy/", "Pump basics again", text=text),
            make_page("/blog/dead/", "Holiday hours", words=40, published=days_ago(999)),
            make_page("/blog/hidden/", "Hidden", noindex=True), make_record("/gone", 404),
            make_page("/about/", "About", schema=[], published=None))
        self.file("01_crawl.json", json.dumps(crawl))
        self.gsc = self.file("gsc.csv", f"Page,Clicks,Impressions,Position\n{HOST}/blog/star/,90,900,2\n"
                                        f"{HOST}/blog/copy/,3,90,30\n")
        self.args = ["inventory", "--out", self.out, "--gsc-pages", self.gsc]

    def decide(self, change=None, **by_name):
        """Fill the template so that it passes, then apply changes by the last part of the URL."""
        self.assertEqual(self.run_main(*self.args)[0], 0)
        data = json.loads(self.read("03_decisions.template.json"))
        entries = {p["url"].rstrip("/").rsplit("/", 1)[-1]: p for p in data["posts"]}
        for entry in entries.values():
            entry.update(action="keep", note="Read it. It still helps.")
        for name, values in by_name.items():
            entries[name].update(values)
        if change:
            change(data["posts"])
        self.file("03_decisions.json", json.dumps(data))
        return self.run_main("finalize", "--out", self.out)

    def refused(self, *words, **kw):
        code, _, err = self.decide(**kw)
        self.assertEqual(code, 2)
        for word in words:
            self.assertIn(word, err)
        self.assertFalse(os.path.exists(os.path.join(self.out, "blog-audit.csv")))
        return err

    def test_inventory_files(self):
        code, out, _ = self.run_main(*self.args)
        self.assertEqual(code, 0)
        self.assertIn("post: 4", out)
        self.assertIn('"Page" as page', out)
        posts = self.rows("posts.csv")
        self.assertEqual(list(posts[0]), ba.POST_COLUMNS)
        self.assertEqual(posts[0]["url"], HOST + "/blog/star/")
        self.assertEqual(posts[0]["broken_links_out"], "1")
        self.assertEqual({r["kind"] for r in self.rows("other-pages.csv")}, {"listing", "other", "not_a_page"})
        self.assertIn(HOST + "/gone", self.read("02_summary.md"))
        inv = json.loads(self.read("02_inventory.json"))
        self.assertEqual(inv["today"], "2026-12-01")        # the day of the crawl

    def test_every_column_is_filled_from_a_real_field(self):
        self.run_main(*self.args)
        post = ba.post_row(json.loads(self.read("02_inventory.json"))["posts"][0])
        self.assertEqual([c for c in ba.POST_COLUMNS if c not in post], [])
        own = {"action", "priority", "merge_into", "redirect_to", "note", "changed"}
        self.assertEqual([c for c in ba.FINAL_COLUMNS if c not in post and c not in own], [])

    def test_template(self):
        self.run_main(*self.args)
        data = json.loads(self.read("03_decisions.template.json"))
        self.assertIn("03_decisions.json", data["how_to_fill"])
        entry = next(p for p in data["posts"] if p["url"].endswith("/dead/"))
        self.assertEqual(entry["suggested"], "remove")
        self.assertEqual((entry["action"], entry["merge_into"], entry["redirect_to"], entry["priority"], entry["note"]),
                         ("", "", "", None, ""))
        self.assertTrue(any("40 words" in r for r in entry["reasons"]))
        self.assertEqual(len(data["posts"]), 4)

    def test_today_sets_the_ages(self):
        self.run_main(*self.args, "--today", "2027-12-01")
        ages = {p["url"]: p["age_days"] for p in json.loads(self.read("02_inventory.json"))["posts"]}
        self.assertEqual(ages[HOST + "/blog/star/"], 565)

    def test_patterns(self):
        _, out, _ = self.run_main(*self.args, "--post-pattern", "/about/", "--not-post-pattern", "/blog/dead/")
        self.assertIn("post: 4", out)
        self.assertIn("matches --not-post-pattern", self.read("other-pages.csv"))

    def test_input_problems(self):
        other = self.file("two.csv", f"Page,Last Clicks,Previous Clicks\n{HOST}/blog/star/,1,2\n")
        base = ["inventory", "--out", self.out]
        cases = [(["--today", "1 May"], "not a date"), (["--post-pattern", "("], "regular expression"),
                 (["--gsc-pages", "missing.csv"], "Cannot read"), (["--gsc-pages-previous", self.gsc], "needs --gsc-pages"),
                 (["--gsc-pages", self.gsc, "--gsc-pages-previous", self.gsc], "same numbers"),
                 (["--gsc-pages", other, "--gsc-pages-previous", self.gsc], "two periods")]
        for extra, words in cases:
            code, _, err = self.run_main(*base, *extra)
            self.assertEqual(code, 2, extra)
            self.assertIn(words, err)
            self.assertNotIn("Traceback", err)
        self.assertEqual(self.run_main("inventory", "--out", os.path.join(self.out, "nope"))[0], 2)

    def test_crawl_without_text_is_refused(self):
        crawl = make_crawl(make_page("/a"), settings={"include": [], "keep_text": False})
        self.file("01_crawl.json", json.dumps(crawl))
        code, _, err = self.run_main("inventory", "--out", self.out)
        self.assertEqual(code, 2)
        self.assertIn("own crawl step", err)

    def test_crawl_limits_are_warned_about(self):
        crawl = make_crawl(make_page("/a", words=3), limit_reached=True, queued_when_stopped=12,
                           not_fetched=[("/blog/p/", "robots")])
        text = " ".join(ba.build_inventory(crawl, TODAY)["warnings"])
        for words in ("page limit", "JavaScript", "robots.txt kept"):
            self.assertIn(words, text)

    # -- finalize

    def test_finalize_writes_the_files(self):
        code, out, err = self.decide(
            copy=dict(action="merge", merge_into=HOST + "/blog/star/", priority=2),
            dead=dict(action="remove", redirect_to=HOST + "/about/", priority=1, note=""))
        self.assertEqual((code, err), (0, ""))
        rows = self.rows("blog-audit.csv")
        self.assertEqual(list(rows[0]), ba.FINAL_COLUMNS)
        self.assertEqual([r["action"] for r in rows], ["merge", "remove", "keep", "keep"])
        self.assertEqual([r["url"] for r in rows][2], HOST + "/blog/star/")       # more clicks first
        self.assertEqual([(r["old_url"], r["new_url"]) for r in self.rows("redirects.csv")],
                         [(HOST + "/blog/copy/", HOST + "/blog/star/"), (HOST + "/blog/dead/", HOST + "/about/")])
        summary = json.loads(self.read("04_summary.json"))
        self.assertEqual(summary["actions"]["keep"]["share_of_clicks"], round(90 / 93, 4))
        self.assertEqual(summary["actions"]["remove"]["priority"], {"1": 1, "2": 0, "3": 0})
        self.assertEqual(summary["topic_groups"][0]["posts"][1]["merge_into"], HOST + "/blog/star/")
        self.assertEqual(summary["suggestions_changed"], 1)     # the hidden post: review became keep
        self.assertEqual(summary["fixes_on_posts_that_stay"]["broken_links_out"], 1)
        self.assertIn("## Actions", self.read("04_summary.md"))

    def test_the_untouched_template_is_refused(self):
        self.refused("action is blank", dead=dict(action=""))

    def test_every_problem_is_listed_at_once(self):
        err = self.refused("4 problems", star=dict(action="improve"), copy=dict(action="refresh"),
                           dead=dict(action="review", priority=4), hidden=dict(note=""))
        self.assertIn("priority must be 1, 2 or 3 for refresh", err)
        self.assertIn("differs from the suggestion (review)", err)

    def test_entries_must_match_the_inventory(self):
        def change(posts):
            posts[0]["url"] = HOST + "/blog/unknown/"
            posts.append(dict(posts[1]))
        err = self.refused("not a post in the inventory", "no entry in the decisions file", change=change)
        self.assertIn("listed more than once", err)

    def test_merge_checks(self):
        star, copy = HOST + "/blog/star/", HOST + "/blog/copy/"
        merge = dict(action="merge", priority=1)
        self.refused("needs merge_into", copy=merge)
        self.refused("the post itself", copy=dict(merge, merge_into=copy))
        self.refused("is not a post in the inventory", copy=dict(merge, merge_into=HOST + "/about/"))
        self.refused("is itself set to merge", copy=dict(merge, merge_into=star),
                     star=dict(merge, merge_into=HOST + "/blog/hidden/"))
        self.refused("is itself set to remove", copy=dict(merge, merge_into=star), star=dict(action="remove", priority=1))
        self.refused("merge_into is filled in but the action is keep", copy=dict(merge_into=star))

    def test_redirect_checks(self):
        remove = dict(action="remove", priority=1)
        self.refused("did not return a working page", dead=dict(remove, redirect_to=HOST + "/gone"))
        self.refused("is the post itself", dead=dict(remove, redirect_to=HOST + "/blog/dead/"))
        self.refused("is itself set to merge", dead=dict(remove, redirect_to=HOST + "/blog/copy/"),
                     copy=dict(action="merge", priority=1, merge_into=HOST + "/blog/star/"))
        self.refused("redirect_to is filled in", dead=dict(redirect_to=HOST + "/about/"))

    def test_notes(self):
        self.refused("why no other page fits", dead=dict(action="remove", priority=1, note=" "))
        self.refused("a top post set to remove needs a note", star=dict(action="remove", priority=1, note=""))
        self.assertEqual(self.decide(star=dict(action="remove", priority=1, note="We stopped selling pumps."))[0], 0)

    def test_merge_into_an_unlisted_post_is_a_caution(self):
        code, out, _ = self.decide(copy=dict(action="merge", priority=1, merge_into=HOST + "/blog/hidden/"))
        self.assertEqual(code, 0)
        self.assertIn("Caution", out)

    def test_bad_decision_files(self):
        self.run_main(*self.args)
        code, _, err = self.run_main("finalize", "--out", self.out)
        self.assertEqual(code, 2)
        self.assertIn("03_decisions.template.json", err)
        for text in ("{", "[]", '{"posts": [{"action": "keep"}, 3]}'):
            self.file("mine.json", text)
            code, _, err = self.run_main("finalize", "--out", self.out, "--decisions", "mine.json")
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", err)


class CrawlTest(Folder):
    """The real crawler over an invented blog, from the first request to the final sheet."""

    SITE = "https://tidewell.example"

    def site(self):
        def post(title, body, published="2026-05-01", links=""):
            data = json.dumps({"@type": "BlogPosting", "datePublished": published, "author": {"name": "The workshop"}})
            return (f"<html lang='en'><head><title>{title} | Tidewell Pumps</title><meta name='description' "
                    f"content='{title}'><script type='application/ld+json'>{data}</script></head><body>"
                    f"<nav><a href='/blog/'>Blog</a></nav><article><h1>{title}</h1><p>{body}</p>{links}</article></body></html>")
        index = "".join(f"<a href='/blog/{p}/'>{p}</a>" for p in ("prime-a-pump", "seal-leaks", "expo-2021"))
        return {
            "/blog/": f"<html><head><title>Blog | Tidewell Pumps</title></head><main>{index}<a href='/shop/'>Shop</a></main>",
            "/blog/prime-a-pump/": post("Prime a pump", words_text(1, 400), links="<a href='/blog/seal-leaks/'>leaks</a>"),
            "/blog/seal-leaks/": post("Seal leaks", words_text(2, 500), links="<a href='/blog/old-seals/'>seals</a>"),
            "/blog/expo-2021/": post("Expo 2021", words_text(3, 40), published="2021-03-01"),
            "/shop/": "<html><body><a href='/blog/elsewhere/'>x</a></body></html>",
        }

    def fetch(self, url, method="GET", headers=None, timeout=20.0, max_bytes=0):
        self.asked.append(url)
        path = url[len(self.SITE):]
        if path == "/blog/old-seals/":
            return sitecrawl.Response(url, 301, headers={"location": "/blog/seal-leaks/"})
        body = self.site().get(path)
        return sitecrawl.Response(url, 200 if body else 404, headers={"content-type": "text/html; charset=utf-8"},
                                  body=(body or "gone").encode("utf-8"))

    def crawl(self, *extra, url="/blog/"):
        self.asked = []
        return self.run_main("crawl", "--url", self.SITE + url, "--out", self.out, "--delay", "0", "--no-probe",
                             "--no-host-variants", "--force", *extra, fetch=self.fetch, sleep=self.fail)

    def test_crawl_to_final_sheet(self):
        code, out, _ = self.crawl()
        self.assertEqual(code, 0)
        self.assertIn("Only URLs under /blog/", out)
        self.assertNotIn(self.SITE + "/shop/", self.asked)
        gsc = self.file("gsc.csv", "Top pages,Clicks,Impressions,CTR,Position\n"
                        + f"{self.SITE}/blog/seal-leaks/,40,900,4.4%,3\n{self.SITE}/blog/old-seals/,5,100,5%,7\n")
        self.assertEqual(self.run_main("inventory", "--out", self.out, "--gsc-pages", gsc, "--today", "2026-12-01")[0], 0)
        inv = json.loads(self.read("02_inventory.json"))
        found = {p["url"].split("/")[-2]: p for p in inv["posts"]}
        self.assertEqual({k: p["suggested"] for k, p in found.items()},
                         {"prime-a-pump": "keep", "seal-leaks": "keep", "expo-2021": "remove"})
        self.assertEqual(found["seal-leaks"]["clicks"], 45)
        self.assertEqual(found["seal-leaks"]["title_clean"], "Seal leaks")
        self.assertEqual(found["seal-leaks"]["body_links_in"], 1)       # its link to its own old address does not count
        data = json.loads(self.read("03_decisions.template.json"))
        for entry in data["posts"]:
            entry.update(action=entry["suggested"], priority=1, note="Checked.")
        self.file("03_decisions.json", json.dumps(data))
        self.assertEqual(self.run_main("finalize", "--out", self.out)[0], 0)
        self.assertEqual([r["action"] for r in self.rows("blog-audit.csv")], ["remove", "keep", "keep"])

    def test_whole_site_and_assets(self):
        self.crawl("--whole-site")
        self.assertIn(self.SITE + "/shop/", self.asked)
        settings = json.loads(self.read("01_crawl.json"))["meta"]["settings"]
        self.assertEqual((settings["keep_text"], settings["assets"], settings["include"]), (True, False, []))
        self.crawl("--check-assets")
        self.assertTrue(json.loads(self.read("01_crawl.json"))["meta"]["settings"]["assets"])

    def test_section_of_the_start_url(self):
        cases = {"/": None, "": None, "/blog": "/blog", "/blog/": "/blog", "/en/news/index.html": "/en/news", "/a.html": None}
        self.assertEqual({p: ba.section_of(self.SITE + p) for p in cases}, cases)
        pattern = ba.section_pattern("/blog")
        for path, expected in (("/blog", True), ("/blog/x", True), ("/blog?page=2", True), ("/blogging", False),
                               ("/x/blog/", False)):
            self.assertEqual(bool(re.search(pattern, self.SITE + path)), expected, path)

    def test_crawl_problem_gives_exit_code_2(self):
        self.crawl()
        code, _, err = self.run_main("crawl", "--url", self.SITE + "/blog/", "--out", self.out, fetch=self.fetch)
        self.assertEqual(code, 2)
        self.assertIn("--force", err)


class TotalsTest(unittest.TestCase):
    """The totals the report quotes, so that nobody adds them up by hand."""

    @staticmethod
    def post(url, clicks, before):
        return {"url": url, "clicks": clicks, "clicks_previous": before}

    def test_change_and_top_share(self):
        posts = [self.post("a", 150, 100), self.post("b", 50, 100), self.post("c", 0, 0)]
        totals = ba.click_totals(posts, {"a"})
        self.assertEqual(totals["compared_posts"], 3)
        self.assertEqual((totals["clicks_compared"], totals["clicks_previous"]), (200, 200))
        self.assertEqual(totals["clicks_change_pct"], 0.0)
        self.assertEqual((totals["top_posts"], totals["top_posts_share"]), (1, 0.75))

    def test_a_post_missing_from_one_period_is_left_out_of_the_comparison(self):
        # "b" has no earlier numbers: counting it would read as a rise of 50 clicks.
        posts = [self.post("a", 90, 100), self.post("b", 50, None)]
        totals = ba.click_totals(posts, {"a"})
        self.assertEqual(totals["compared_posts"], 1)
        self.assertEqual((totals["clicks_compared"], totals["clicks_previous"]), (90, 100))
        self.assertEqual(totals["clicks_change_pct"], -10.0)

    def test_one_period_only(self):
        totals = ba.click_totals([self.post("a", 90, None)], {"a"})
        self.assertIsNone(totals["clicks_previous"])
        self.assertIsNone(totals["clicks_change_pct"])
        self.assertEqual(totals["top_posts_share"], 1.0)

    def test_no_clicks_at_all(self):
        totals = ba.click_totals([self.post("a", 0, 0)], set())
        self.assertIsNone(totals["clicks_change_pct"])
        self.assertIsNone(totals["top_posts_share"])


if __name__ == "__main__":
    unittest.main()
