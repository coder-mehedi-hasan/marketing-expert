#!/usr/bin/env python3
"""Offline tests for sitecrawl.py.

Pages come from a fake fetch that answers from a dict, and nothing sleeps. One
small class tests http_fetch against a server on this machine (127.0.0.1).

Run:
    python3 -m unittest test_sitecrawl -v
"""
from __future__ import annotations

import contextlib
import csv
import gzip
import http.server
import io
import json
import os
import random
import socket
import sys
import tempfile
import threading
import unittest
import zlib
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sitecrawl as sc  # noqa: E402

SITE = "https://example.com"
HOME = SITE + "/"
ROBOTS = SITE + "/robots.txt"
# Most crawler tests are about the link crawl, so the extra fetches are switched on one at a time.
QUIET = {"assets": False, "host_variants": False, "probe": False, "delay": 0}


def html(body="", status=200, **headers):
    """A canned HTML answer. Header names are written with underscores."""
    names = {name.replace("_", "-"): value for name, value in headers.items()}
    return {"status": status, "body": body.encode("utf-8"), "headers": {"content-type": "text/html; charset=utf-8", **names}}


def redirect(location, status=301):
    return {"status": status, "headers": {"location": location}}


def text(body, status=200):
    return {"status": status, "body": body.encode("utf-8"), "headers": {"content-type": "text/plain"}}


def xml(body):
    data = body if isinstance(body, bytes) else body.encode("utf-8")
    return {"status": 200, "body": data, "headers": {"content-type": "application/xml"}}


def failure(error):
    return {"status": 0, "error": error}


def links(*hrefs):
    return "<body>" + " ".join(f'<a href="{href}">to {href}</a>' for href in hrefs) + "</body>"


def urlset(*locs):
    entries = "".join(f"<url><loc>{loc}</loc></url>" for loc in locs)
    return f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>'


class FakeWeb:
    """Answers from a dict of URL to canned answer. An answer may differ by method: {"HEAD": ..., "GET": ...}."""

    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def __call__(self, url, method="GET", headers=None, timeout=20.0, max_bytes=sc.MAX_BODY_BYTES):
        self.calls.append((method, url))
        answer = self.pages.get(url, html("<p>Not here</p>", 404))
        answer = answer.get(method, answer)
        body = answer.get("body", b"") if method == "GET" else b""
        return sc.Response(url=url, status=answer["status"], headers=answer.get("headers", {}), body=body[:max_bytes],
                           error=answer.get("error"), truncated=len(body) > max_bytes, wire_bytes=len(body))

    def fetched(self, method="GET"):
        return [url for called, url in self.calls if called == method]


class Clock:
    """Each look at the clock is one second later."""

    def __init__(self):
        self.time = datetime(2026, 12, 1, tzinfo=timezone.utc)

    def __call__(self):
        self.time += timedelta(seconds=1)
        return self.time


def crawl(pages, start=HOME, web=None, sleep=lambda s: None, **settings):
    crawler = sc.Crawler(start, fetch=web or FakeWeb(pages), sleep=sleep, now=Clock(), rng=random.Random(7),
                         **{**QUIET, **settings})
    return crawler.run()


def by_url(result):
    return {page["url"]: page for page in result["pages"]}


def reasons(result):
    return {row["url"]: row["reason"] for row in result["not_fetched"]}


def page_of(markup, url=SITE + "/blog/post", **options):
    return sc.extract_page(markup, url, **options)


class NormalizeUrlTests(unittest.TestCase):
    def check(self, cases, base=None):
        for given, expected in cases.items():
            with self.subTest(given):
                self.assertEqual(sc.normalize_url(given, base), expected)

    def test_absolute_urls(self):
        self.check({
            "HTTPS://Example.COM": HOME,
            "https://example.com:443/a": SITE + "/a",
            "http://example.com:80/a": "http://example.com/a",
            "http://example.com:8080/a": "http://example.com:8080/a",
            "https://example.com/a#part": SITE + "/a",
            "https://example.com/a/./b/../c": SITE + "/a/c",
            "https://example.com/a/..": HOME,
            "https://example.com/../../a": SITE + "/a",
            "https://example.com/Case": SITE + "/Case",
            "https://example.com//a//b": SITE + "//a//b",
            "https://user:secret@example.com/": HOME,
            "https://[::1]:8000/": "https://[::1]:8000/",
        })

    def test_trailing_slash_and_query_are_kept(self):
        self.check({
            SITE + "/a": SITE + "/a",
            SITE + "/a/": SITE + "/a/",
            SITE + "/a?b=2&A=1&b=%c3": SITE + "/a?b=2&A=1&b=%c3",
            SITE + "?q=1": SITE + "/?q=1",
        })

    def test_escaping(self):
        self.check({
            "  https://example.com/a b ": SITE + "/a%20b",
            SITE + "/caf%c3%a9": SITE + "/caf%C3%A9",
            SITE + "/café": SITE + "/caf%C3%A9",
            SITE + "/100%": SITE + "/100%25",
            SITE + "/a?q=a b\"": SITE + "/a?q=a%20b%22",
        })

    def test_international_host(self):
        self.check({"https://bücher.example/": "https://xn--bcher-kva.example/"})

    def test_relative_urls(self):
        self.check({
            "c": SITE + "/a/c",
            "../c": SITE + "/c",
            "/c": SITE + "/c",
            "?x=1": SITE + "/a/b?x=1",
            "//cdn.example.com/x.js": "https://cdn.example.com/x.js",
            "\\c": SITE + "/c",
        }, base=SITE + "/a/b?old=1")

    def test_not_a_web_address(self):
        for given in ("mailto:hello@example.com", "tel:123", "javascript:void(0)", "data:text/plain,x", "#top", "",
                      "https://", "https://exa mple.com/", "https://example.com:port/", "https://a..b/", "ftp://example.com/",
                      None):
            with self.subTest(given):
                self.assertIsNone(sc.normalize_url(given, HOME))
        self.assertIsNone(sc.normalize_url("/relative"))


class RobotsTests(unittest.TestCase):
    def allowed(self, rules, path, agent="*"):
        return sc.Robots.parse(f"User-agent: {agent}\n{rules}").allowed(SITE + path, "googlebot")

    def test_longest_rule_wins(self):
        rules = "Disallow: /shop\nAllow: /shop/sale"
        self.assertFalse(self.allowed(rules, "/shop/x"))
        self.assertTrue(self.allowed(rules, "/shop/sale/1"))

    def test_allow_wins_a_tie(self):
        self.assertTrue(self.allowed("Disallow: /page\nAllow: /page", "/page"))
        self.assertFalse(self.allowed("Allow: /p*e\nDisallow: /page", "/page/x"))

    def test_wildcard_and_end_anchor(self):
        self.assertFalse(self.allowed("Disallow: /*.pdf$", "/files/a.pdf"))
        self.assertTrue(self.allowed("Disallow: /*.pdf$", "/files/a.pdf?v=2"))
        self.assertFalse(self.allowed("Disallow: /*?sort=", "/list?sort=up"))
        self.assertFalse(self.allowed("Disallow: /a*b*c", "/a-1-b-2-c-3"))
        self.assertTrue(self.allowed("Disallow: /a*b*c", "/a-1-c-2-b"))
        self.assertTrue(self.allowed("Disallow: /a$", "/ab"))
        self.assertTrue(self.allowed("Disallow: /ab*b$", "/ab"))

    def test_many_wildcards_do_not_hang(self):
        self.assertTrue(self.allowed("Disallow: /" + "*a" * 60 + "b", "/" + "a" * 2000))

    def test_empty_rule_and_empty_file_allow_everything(self):
        self.assertTrue(self.allowed("Disallow:", "/x"))
        self.assertTrue(sc.Robots.parse("").allowed(HOME, "googlebot"))

    def test_robots_txt_itself_is_always_allowed(self):
        self.assertTrue(self.allowed("Disallow: /", "/robots.txt"))

    def test_paths_are_case_sensitive_and_names_are_not(self):
        robots = sc.Robots.parse("USER-AGENT: GoogleBot\nDISALLOW: /Private")
        self.assertFalse(robots.allowed(SITE + "/Private", "googlebot"))
        self.assertTrue(robots.allowed(SITE + "/private", "googlebot"))

    def test_specific_group_replaces_the_star_group(self):
        robots = sc.Robots.parse("User-agent: *\nDisallow: /\n\nUser-agent: googlebot\nDisallow: /x")
        self.assertEqual(robots.matching_rule(SITE + "/x", "googlebot"),
                         {"allowed": False, "rule": "disallow: /x", "group": "googlebot"})
        self.assertTrue(robots.allowed(SITE + "/y", "googlebot"))
        self.assertEqual(robots.matching_rule(SITE + "/y", "bingbot")["group"], "*")

    def test_no_group_applies(self):
        robots = sc.Robots.parse("User-agent: bingbot\nDisallow: /")
        self.assertEqual(robots.matching_rule(HOME, "googlebot"), {"allowed": True, "rule": None, "group": None})

    def test_groups_for_one_agent_are_merged(self):
        robots = sc.Robots.parse("User-agent: googlebot\nDisallow: /a\nUser-agent: bingbot\nUser-agent: googlebot\nDisallow: /b")
        self.assertFalse(robots.allowed(SITE + "/a", "googlebot"))
        self.assertFalse(robots.allowed(SITE + "/b", "googlebot"))
        self.assertTrue(robots.allowed(SITE + "/a", "bingbot"))
        self.assertEqual([g["user_agents"] for g in robots.groups], [["googlebot"], ["bingbot", "googlebot"]])

    def test_news_group_does_not_apply_to_googlebot(self):
        robots = sc.Robots.parse("User-agent: googlebot-news\nDisallow: /\nUser-agent: googlebot\nDisallow: /x")
        self.assertTrue(robots.allowed(SITE + "/y", "googlebot"))
        self.assertFalse(robots.allowed(SITE + "/y", "googlebot-news"))

    def test_escaped_and_plain_paths_match(self):
        for rule, path in (("/café", "/caf%C3%A9"), ("/caf%c3%a9", "/café"), ("/%7Euser", "/~user"), ("/{id}", "/{id}")):
            with self.subTest(rule):
                self.assertFalse(self.allowed("Disallow: " + rule, path))

    def test_comments_bom_unknown_lines_and_sitemaps(self):
        robots = sc.Robots.parse("\ufeffUser-agent: * # everyone\r\nDisallow: /a # not this\r\n\r\nNoindex: /b\r\n"
                                 "just words\r\nSitemap: https://example.com/s.xml\r\n".encode("utf-8"))
        self.assertEqual(robots.groups, [{"user_agents": ["*"], "crawl_delay": None,
                                          "rules": [{"type": "disallow", "path": "/a", "line": 2}]}])
        self.assertEqual(robots.unknown_lines, [{"line": 4, "text": "Noindex: /b"}, {"line": 5, "text": "just words"}])
        self.assertEqual(robots.sitemaps, [SITE + "/s.xml"])
        self.assertEqual(robots.line_count, 6)

    def test_unknown_lines_are_capped(self):
        self.assertEqual(len(sc.Robots.parse("x: y\n" * 80).unknown_lines), sc.MAX_UNKNOWN_LINES)

    def test_crawl_delay_counts_only_for_the_agents_above_it(self):
        robots = sc.Robots.parse("User-agent: bingbot\nCrawl-delay: 10\nUser-agent: *\nDisallow: /x")
        self.assertEqual(robots.crawl_delay("bingbot"), 10)
        self.assertIsNone(robots.crawl_delay("googlebot"))
        self.assertEqual(robots.groups[0]["crawl_delay"], 10)
        self.assertFalse(robots.allowed(SITE + "/x", "bingbot"))
        self.assertEqual(len(sc.Robots.parse("User-agent: *\nCrawl-delay: soon").unknown_lines), 1)

    def test_content_after_500_kib_is_ignored(self):
        robots = sc.Robots.parse("User-agent: *\n" + "#" * sc.MAX_ROBOTS_BYTES + "\nDisallow: /")
        self.assertTrue(robots.truncated)
        self.assertTrue(robots.allowed(HOME, "googlebot"))


class RobotsStateTests(unittest.TestCase):
    def state(self, answer, **settings):
        pages = {ROBOTS: answer, HOME: html(links("/a")), SITE + "/a": html()}
        return crawl(pages, **settings)

    def test_ok(self):
        result = self.state(text("User-agent: *\nDisallow: /a"))
        self.assertEqual((result["robots"]["state"], result["robots"]["status"]), ("ok", 200))
        self.assertEqual(result["robots"]["content_type"], "text/plain")
        self.assertEqual(result["robots"]["blocks_everything_for"], [])

    def test_client_errors_mean_no_restrictions(self):
        for status in (403, 404):
            result = self.state(text("User-agent: *\nDisallow: /", status))
            self.assertEqual(result["robots"]["state"], "missing")
            self.assertIn(SITE + "/a", by_url(result))

    def test_unreachable_stops_after_the_start_url(self):
        for answer in (text("", 429), text("", 503), failure("timeout")):
            result = self.state(answer)
            self.assertEqual(result["robots"]["state"], "unreachable")
            self.assertEqual(list(by_url(result)), [HOME])
            self.assertEqual(reasons(result), {SITE + "/a": "robots"})
            self.assertIsNone(result["pages"][0]["robots"]["googlebot"])
            self.assertIn("only the start URL", result["meta"]["notes"][0])

    def test_unreachable_is_passed_when_robots_are_ignored(self):
        self.assertIn(SITE + "/a", by_url(self.state(text("", 503), ignore_robots=True)))

    def test_redirects_are_followed_five_times(self):
        def chain(length):
            pages = {ROBOTS: redirect("/r1"), HOME: html()}
            pages.update({f"{SITE}/r{n}": redirect(f"/r{n + 1}") for n in range(1, length)})
            pages[f"{SITE}/r{length}"] = text("User-agent: *\nDisallow: /a")
            return crawl(pages)["robots"]
        five, six = chain(5), chain(6)
        self.assertEqual((five["state"], len(five["redirect_hops"]), five["final_url"]), ("ok", 5, SITE + "/r5"))
        self.assertEqual((six["state"], six["groups"]), ("redirect_limit", []))

    def test_html_answer_and_full_block_are_noticed(self):
        self.assertTrue(self.state(html("<!doctype html><p>Home</p>"))["robots"]["looks_like_html"])
        blocked = self.state(text("User-agent: googlebot\nDisallow: /"))["robots"]
        self.assertEqual(blocked["blocks_everything_for"], ["googlebot"])


FULL_PAGE = """<!doctype html>
<html lang="en-GB"><head>
<meta charset="utf-8"><title> Pump &amp; valve
 care </title>
<meta name="Description" content="How to look after a pump.">
<meta name="ROBOTS" content="NOINDEX, Follow"><meta name="googlebot" content="nosnippet">
<meta name="viewport" content="width=device-width">
<meta http-equiv="refresh" content="5; URL='/new'">
<link rel="canonical" href="/blog/post"><link rel="alternate" hreflang="EN-gb" href="/en">
<link rel="stylesheet" href="/a.css"><script src="/a.js"></script><script>var words = "hidden";</script>
<meta property="og:title" content="Pumps"><meta name="twitter:card" content="summary">
<style>p { color: red }</style>
</head><body>
<nav><a href="/">Home</a></nav>
<h1>Pump <em>care</em></h1><h2>Oil</h2>
<p>Check the oil.</p>
<a href="/x"><b>Read</b> <i>more</i></a> <a href="/x">Read more</a> <a href="/x" rel="NoFollow">Buy</a>
<a href="/img"><img src="/i.png" alt="A pump"></a> <a href="/empty"></a>
<a href="https://other.example/">Other</a>
<a href="mailto:a@example.com">Mail</a> <a href="tel:1">Call</a> <a href="#top">Top</a> <a href="http://[bad">Bad</a>
<img src="/j.png" width="10" height="20" loading="lazy"><img src="data:image/png;base64,AAAA" alt="">
<form action="/send"></form><iframe src="https://video.example/1"></iframe>
<div itemscope itemtype="https://schema.org/Product"></div>
</body></html>"""


class ExtractPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = page_of(FULL_PAGE)

    def test_head_fields(self):
        p = self.page
        self.assertEqual((p["title"], p["titles"], p["title_in_head"]), ("Pump & valve care", ["Pump & valve care"], True))
        self.assertEqual(p["meta_description"], "How to look after a pump.")
        self.assertEqual(p["meta_robots"], {"robots": ["noindex", "follow"], "googlebot": ["nosnippet"]})
        self.assertEqual(p["canonicals"], [{"href_raw": "/blog/post", "url": SITE + "/blog/post", "in_head": True}])
        self.assertEqual(p["hreflang"], [{"hreflang": "en-gb", "href_raw": "/en", "url": SITE + "/en"}])
        self.assertEqual(p["meta_refresh"], {"seconds": 5, "url": SITE + "/new"})
        self.assertEqual((p["lang"], p["viewport"], p["charset_meta"]), ("en-GB", "width=device-width", "utf-8"))
        self.assertEqual((p["open_graph"], p["twitter_card"]), ({"og:title": "Pumps"}, "summary"))

    def test_headings_and_words(self):
        p = self.page
        self.assertEqual(p["h1"], ["Pump care"])
        self.assertEqual(p["headings"], [{"level": 1, "text": "Pump care"}, {"level": 2, "text": "Oil"}])
        self.assertEqual(p["heading_counts"], {"h1": 1, "h2": 1, "h3": 0, "h4": 0, "h5": 0, "h6": 0})
        self.assertTrue(p["text_sample"].startswith("Home Pump care Oil Check the oil."))
        self.assertNotIn("hidden", p["text_sample"])
        self.assertEqual((p["word_count"], p["word_count_method"]), (17, "words"))
        self.assertEqual(p["html_bytes"], len(FULL_PAGE))

    def test_links(self):
        found = {(entry["url"], entry["text"]): entry for entry in self.page["links"]}
        self.assertEqual(found[(SITE + "/x", "Read more")]["count"], 2)
        self.assertEqual(found[(SITE + "/x", "Buy")]["rel"], ["nofollow"])
        self.assertTrue(found[(SITE + "/img", "A pump")]["is_image_link"])
        self.assertFalse(found[("https://other.example/", "Other")]["internal"])
        self.assertNotIn("href_raw", found[("https://other.example/", "Other")])
        self.assertEqual(found[(SITE + "/x", "Buy")]["href_raw"], "/x")
        self.assertEqual(self.page["link_counts"], {
            "internal": 6, "external": 1, "nofollow": 1, "empty_anchor": 1,
            "skipped_schemes": {"mailto": 1, "tel": 1, "javascript": 0}, "fragment_only": 1, "invalid": 1})

    def test_images_scripts_and_the_rest(self):
        p = self.page
        self.assertEqual(p["image_counts"], {"total": 3, "alt_missing": 1, "alt_empty": 1})
        self.assertEqual(p["images"][1], {"url": SITE + "/j.png", "src_raw": "/j.png", "alt": None,
                                          "has_dimensions": True, "loading": "lazy", "in_main": True})
        self.assertIsNone(p["images"][2]["url"])
        self.assertEqual(p["scripts"], {"external": 1, "inline": 1, "urls": [SITE + "/a.js"]})
        self.assertEqual((p["stylesheets"], p["iframes"], p["forms"]), ([SITE + "/a.css"], 1, 1))
        self.assertEqual(p["microdata_types"], ["https://schema.org/Product"])

    def test_empty_document(self):
        p = page_of("")
        self.assertIsNone(p["title"])
        self.assertIsNone(p["meta_refresh"])
        self.assertEqual((p["word_count"], p["main"]["source"], p["links"]), (0, "body", []))

    def test_base_href(self):
        p = page_of('<a href="a">A</a><base href="/docs/"><img src="b.png"><link rel="canonical" href="c">')
        self.assertEqual(p["base_href"], "/docs/")
        self.assertEqual(p["links"][0]["url"], SITE + "/docs/a")
        self.assertEqual(p["images"][0]["url"], SITE + "/docs/b.png")
        self.assertEqual(p["canonicals"][0]["url"], SITE + "/docs/c")

    def test_several_titles_and_descriptions(self):
        p = page_of("<title>One</title><title>Two</title><meta name=description content=A>"
                    "<meta name=description content=B><body><svg><title>Icon</title></svg>")
        self.assertEqual((p["title"], p["titles"]), ("One", ["One", "Two"]))
        self.assertEqual(p["meta_descriptions"], ["A", "B"])

    def test_canonical_in_the_body(self):
        tag = '<link rel="canonical" href="/a">'
        for markup, in_head in ((f"<head>{tag}</head>", True), (f"<title>T</title>{tag}<p>x", True),
                                (f"<head><noscript><img src=x></noscript>{tag}", True), (f"<body>{tag}", False),
                                (f"<head><div>x</div>{tag}</head>", False), (f"<title>T</title>words {tag}", False)):
            with self.subTest(markup):
                self.assertEqual(page_of(markup)["canonicals"][0]["in_head"], in_head)

    def test_broken_html_never_raises(self):
        for markup in ("<", "<a href=", "<p><b><p></b></i>", "<![bad", "<![bad[ x ]]><p>after", "<!", "</", "<!-- open",
                       "<title>open", "<div " * 50, "<div>" * 5000 + "deep", "</table></td>", "&#xD800;&#0;&bogus;",
                       "<script>never closed", "\x00<p\x00>"):
            with self.subTest(markup[:20]):
                json.dumps(page_of(markup))
        self.assertEqual(page_of("<![bad[ x ]]><p>after")["main"]["paragraphs"], 1)
        self.assertIn("deep", page_of("<div>" * 5000 + "deep")["text_sample"])

    def test_random_markup_never_raises(self):
        rng = random.Random(1)
        pieces = ["<p>", "</p>", "<a href='/x'>", "</a>", "<table>", "<td>", "</tr>", "<li>", "</ul>", "<svg/>", "<!--", "-->",
                  "<![", "<!", "<?", "&", "<h1>", "<article>", "</article>", "<script>", "</script>", "word ", "<", ">",
                  "<main>", "<body>", "</head>", "<noscript>", "<title>", "\"", "="]
        for _ in range(300):
            page_of("".join(rng.choice(pieces) for _ in range(30)))

    def test_unclosed_tags(self):
        p = page_of("<ul><li><a href=/a>A<li><a href=/b>B</ul><p>one<p>two<h2>H</h2>")
        self.assertEqual([entry["text"] for entry in p["links"]], ["A", "B"])
        self.assertEqual((p["main"]["paragraphs"], p["headings"][0]["text"]), (2, "H"))

    def test_text_hash_ignores_markup_and_case(self):
        one = page_of("<div>Hello</div><div>big <b>wor</b>ld</div>")
        two = page_of("<p>hello   BIG\nworld</p><script>x</script><!-- y -->")
        self.assertEqual(one["text_hash"], two["text_hash"])
        self.assertNotEqual(one["text_hash"], page_of("<p>hello small world")["text_hash"])

    def test_text_without_spaces_is_estimated(self):
        p = page_of("<p>これは日本語です。")
        self.assertEqual((p["word_count"], p["word_count_method"]), (4, "characters"))
        self.assertEqual(sc.count_words("don't stop, caf\u00e9 cafe\u0301"), (4, "words"))

    def test_nofollow_is_dropped_when_one_copy_may_be_followed(self):
        p = page_of('<a href="/a" rel="nofollow">A</a><a href="/a">A</a>')
        self.assertEqual((p["links"][0]["rel"], p["links"][0]["count"]), ([], 2))

    def test_area_links(self):
        self.assertEqual(page_of('<map><area href="/a" alt="North"></map>')["links"][0]["text"], "North")

    def test_json_ld(self):
        p = page_of('<script type="application/ld+json">{"@graph": [{"@type": "Organization"}, '
                    '{"@type": ["Article", "NewsArticle"], "author": {"@type": "Person"}}]}</script>'
                    '<script type="application/ld+json">{"@type": }</script>')
        self.assertEqual(p["json_ld"][0], {"ok": True, "error": None,
                                           "types": ["Organization", "Article", "NewsArticle", "Person"]})
        self.assertFalse(p["json_ld"][1]["ok"])
        self.assertIn("line 1 column", p["json_ld"][1]["error"])
        self.assertEqual(p["scripts"]["inline"], 0)

    def test_mixed_content_only_on_https(self):
        markup = ('<img src="http://a.example/i.png"><img src="http://a.example/i.png"><img src="/ok.png">'
                  '<link rel=stylesheet href="http://a.example/s.css"><form action="http://a.example/f"></form>'
                  '<a href="http://a.example/">fine</a>')
        self.assertEqual([m["tag"] for m in page_of(markup)["mixed_content"]], ["img", "link", "form"])
        self.assertEqual(page_of(markup, "http://example.com/")["mixed_content"], [])

    def test_meta_refresh_without_a_url(self):
        self.assertEqual(page_of('<meta http-equiv=refresh content="30">')["meta_refresh"], {"seconds": 30, "url": None})

    def test_js_app_hints(self):
        p = page_of('<noscript>You need to enable JavaScript to run this app.</noscript><div id="root"></div>'
                    '<script id="__NEXT_DATA__" type="application/json">{}</script>')
        self.assertEqual(p["js_app_hints"], ["noscript asks for JavaScript", "#root is empty", "__NEXT_DATA__"])
        self.assertEqual(page_of('<html ng-app><div id="app"><p data-reactroot>Hi')["js_app_hints"],
                         ["data-reactroot", "ng-app"])

    def test_charset(self):
        body = '<meta charset="windows-1252"><p>caf\u00e9'.encode("cp1252")
        self.assertEqual(sc.decode_html(body)[1:], ("windows-1252", "meta"))
        self.assertIn("caf\u00e9", sc.decode_html(body)[0])
        self.assertEqual(sc.decode_html("caf\u00e9".encode("utf-8"), "text/html; charset=UTF-8"), ("caf\u00e9", "utf-8", "header"))
        self.assertEqual(sc.decode_html(body, "text/html; charset=made-up")[2], "meta")
        self.assertEqual(sc.decode_html(b"\xef\xbb\xbfhi \xff"), ("hi \ufffd", "utf-8", "default"))


class ArticleTests(unittest.TestCase):
    JSON_LD = ('<script type="application/ld+json">{"@graph": [{"@type": "WebPage", "datePublished": "2020-01-01"},'
               '{"@type": "BlogPosting", "datePublished": "2024-03-02T10:00:00+00:00", "dateModified": "2025-01-10",'
               '"author": {"@id": "#p1"}}, {"@id": "#p1", "@type": "Person", "name": "The Tidewell Team"}]}</script>')
    META = ('<meta property="article:published_time" content="2023-05-06"><meta name="author" content="Meta Name">'
            '<meta property="article:modified_time" content="2023-06-07T01:02:03Z"><meta property="article:section" content="Care">'
            '<meta property="article:tag" content="oil"><meta property="article:tag" content="pumps">')
    TIME = '<main><time datetime="PT5M">5 min</time><time datetime="2022-02-03">Feb</time></main>'
    OTHER = '<meta name="dc.date" content="March 2021"><meta property="og:updated_time" content="2021-04-05"><a rel="author" href="/t">Link Name</a>'

    def facts(self, markup):
        a = page_of(markup)["article"]
        return (a["published_date"], a["published_source"], a["modified_date"], a["modified_source"], a["author"],
                a["author_source"])

    def test_sources_in_order_of_preference(self):
        everything = self.JSON_LD + self.META + self.OTHER + self.TIME
        self.assertEqual(self.facts(everything), (
            "2024-03-02", "json-ld", "2025-01-10", "json-ld", "The Tidewell Team", "json-ld"))
        self.assertEqual(self.facts(self.META + self.OTHER + self.TIME), (
            "2023-05-06", "meta article:published_time", "2023-06-07", "meta article:modified_time", "Meta Name", "meta author"))
        self.assertEqual(self.facts(self.OTHER + self.TIME), (
            "2022-02-03", "time element", "2021-04-05", "meta og:updated_time", "Link Name", "rel=author"))

    def test_a_date_that_cannot_be_read_is_kept_raw(self):
        article = page_of(self.OTHER)["article"]
        self.assertEqual((article["published"], article["published_date"], article["published_source"]),
                         ("March 2021", None, "meta dc.date"))

    def test_section_tags_and_types(self):
        article = page_of(self.META + self.JSON_LD)["article"]
        self.assertEqual((article["section"], article["tags"], article["schema_types"]), ("Care", ["oil", "pumps"], ["BlogPosting"]))

    def test_the_date_of_a_comment_is_not_the_page_date(self):
        p = page_of('<script type="application/ld+json">{"@type": "Product", "review": '
                    '{"@type": "Review", "datePublished": "2024-01-01", "author": "A Buyer"}}</script>')
        self.assertIsNone(p["article"]["published"])
        self.assertIsNone(p["article"]["author"])

    def test_iso_dates(self):
        for raw, expected in {"2024-03-02": "2024-03-02", "20240302": "2024-03-02", "2024-03-02 10:00": "2024-03-02",
                              "2024-03-02T10:00:00.5+02:00": "2024-03-02", "20240302T1000Z": "2024-03-02",
                              "2024-13-02": None, "02/03/2024": None, "2024-03": None, "": None}.items():
            self.assertEqual(sc.iso_date(raw), expected, raw)


class MainContentTests(unittest.TestCase):
    CHROME = "<header>Site name</header><nav>Menu words here</nav>"
    FOOT = "<aside>Side words</aside><form>Join us</form><footer>Foot words</footer>"

    def main(self, markup, **options):
        return page_of(self.CHROME + markup + self.FOOT, **options)["main"]

    def test_the_longest_article_with_its_own_header(self):
        main = self.main("<main>outside<article>Short</article><article><header><h2>Oil care</h2></header>"
                         "<p>Four words are here</p><nav>Skip</nav></article></main>", keep_text=True)
        self.assertEqual((main["source"], main["text"]), ("article", "Oil care\nFour words are here"))
        self.assertEqual((main["word_count"], main["headings"]), (6, [{"level": 2, "text": "Oil care"}]))

    def test_article_cards_in_a_sidebar_are_not_the_content(self):
        self.assertEqual(self.main("<main>The post</main><aside><article>A long card about something</article></aside>")
                         ["source"], "main")

    def test_main_role_and_body(self):
        for markup, source in (("<main><header>Top</header>The post</main>", "main"),
                               ("<div role=main>The post</div>", "role=main"), ("<div>The post</div>", "body")):
            main = self.main(markup, keep_text=True)
            self.assertEqual((main["source"], main["text"]), (source, "The post"))

    def test_counts(self):
        long_words = "This paragraph is long enough to count as the first one."
        main = self.main(f"<main><p>By us</p><p>{long_words}</p><p> </p><ul><li>a</ul><table></table><img src=a><img src=b alt=B>"
                         '<video></video><iframe src="https://www.youtube.com/embed/x"></iframe><iframe src="/map"></iframe>'
                         '<a href="/in">in</a><a href="https://other.example/">out</a><a href="#x">jump</a></main>')
        self.assertEqual(main["first_paragraph"], long_words)
        expected = {"paragraphs": 2, "lists": 1, "tables": 1, "images": 2, "images_alt_missing": 1, "videos": 2,
                    "links_internal": 1, "links_external": 1}
        self.assertEqual({key: main[key] for key in expected}, expected)

    def check_in_main(self, markup, expected):
        """Links and images are marked alike, and the totals in `main` agree with the marks."""
        page = page_of(markup)
        links_in = [entry for entry in page["links"] if entry["in_main"]]
        self.assertEqual({entry["text"] for entry in links_in}, expected)
        self.assertEqual({image["alt"] for image in page["images"] if image["in_main"]}, expected)
        self.assertEqual(page["main"]["images"], sum(image["in_main"] for image in page["images"]))
        for field, internal in (("links_internal", True), ("links_external", False)):
            self.assertEqual(page["main"][field], sum(e["count"] for e in links_in if e["internal"] == internal))

    def test_links_and_images_know_whether_they_are_in_the_main_content(self):
        def item(name, href="/x"):
            return f'<a href="{href}">{name}</a><img src="/i.png" alt="{name}">'
        chrome = "".join(f"<{tag}>{item(tag)}</{tag}>" for tag in ("nav", "header", "footer", "aside", "form"))
        out = item("out", "https://other.example/")
        post = f"<p>{item('post')}{item('post')}{out}</p>"
        self.check_in_main(chrome + post, {"post", "out"})
        self.check_in_main(f"{chrome}<main>{chrome}{post}</main>{item('after')}", {"post", "out"})
        self.check_in_main(f"{chrome}<article>{chrome}{post}</article>{item('after')}", {"post", "out", "header"})
        self.check_in_main('<main><map><area href="/m" alt="map"></map><img src=a alt="map"></main>', {"map"})

    def test_a_link_in_the_menu_and_the_body_gives_two_entries(self):
        link = '<a href="/x">Oil</a>'
        found = page_of(f"<nav>{link}</nav><main>{link}{link}</main>")["links"]
        self.assertEqual([(e["in_main"], e["count"]) for e in found], [(False, 1), (True, 2)])

    def test_text_is_kept_only_when_asked_and_cut(self):
        self.assertNotIn("text", self.main("<main>The post</main>"))
        with mock.patch.object(sc, "MAX_TEXT_CHARS", 5):
            main = self.main("<main>The post</main>", keep_text=True)
        self.assertEqual((main["text"], main["text_truncated"]), ("The p", True))


class HeaderTests(unittest.TestCase):
    def test_x_robots(self):
        self.assertEqual(sc.parse_x_robots("NoIndex, max-snippet: 20, googlebot: nofollow, otherbot: none"), {
            "*": ["noindex", "max-snippet: 20"], "googlebot": ["nofollow"], "otherbot": ["none"]})

    def test_link_header(self):
        canonical, hreflang = sc.parse_link_header(
            '</style.css>; rel=preload; as=style, </a,b>; rel="canonical", <https://example.com/de>; rel="alternate"; hreflang="DE"', HOME)
        self.assertEqual(canonical, SITE + "/a,b")
        self.assertEqual(hreflang, [{"hreflang": "de", "href_raw": SITE + "/de", "url": SITE + "/de"}])


class SitemapTests(unittest.TestCase):
    URL = SITE + "/sitemap.xml"

    def parse(self, body):
        return sc.parse_sitemap(body if isinstance(body, bytes) else body.encode("utf-8"), self.URL)

    def test_urlset_with_namespaces_and_alternates(self):
        parsed = self.parse('<?xml version="1.0"?><s:urlset xmlns:s="http://www.sitemaps.org/schemas/sitemap/0.9" '
                            'xmlns:xhtml="http://www.w3.org/1999/xhtml"><s:url><s:loc> https://example.com/a </s:loc>'
                            '<s:lastmod>2026-01-02</s:lastmod><xhtml:link rel="alternate" hreflang="de" '
                            'href="https://example.com/de"/></s:url><s:url><s:loc>/b</s:loc></s:url></s:urlset>')
        self.assertEqual((parsed["type"], parsed["url_count"], parsed["error"]), ("urlset", 2, None))
        self.assertEqual((parsed["has_lastmod"], parsed["has_hreflang"], parsed["non_absolute"]), (1, 1, 1))
        self.assertEqual(parsed["entries"][0], {
            "loc": SITE + "/a", "url": SITE + "/a", "lastmod": "2026-01-02", "sitemap": self.URL,
            "alternates": [{"hreflang": "de", "href": SITE + "/de"}]})
        self.assertEqual((parsed["entries"][1]["loc"], parsed["entries"][1]["url"]), ("/b", None))

    def test_index(self):
        parsed = self.parse("<sitemapindex><sitemap><loc>https://example.com/s1.xml</loc></sitemap></sitemapindex>")
        self.assertEqual((parsed["type"], parsed["entries"][0]["url"]), ("index", SITE + "/s1.xml"))

    def test_gzip(self):
        plain = urlset(SITE + "/a").encode("utf-8")
        parsed = self.parse(gzip.compress(plain))
        self.assertEqual((parsed["type"], parsed["gzipped"], parsed["size_bytes"]), ("urlset", True, len(plain)))
        self.assertIn("gzip", self.parse(b"\x1f\x8bbroken....")["error"])
        with mock.patch.object(sc, "MAX_SITEMAP_BYTES", 10):
            self.assertIn("larger than", self.parse(gzip.compress(plain))["error"])

    def test_plain_text(self):
        parsed = self.parse("\ufeffhttps://example.com/a\r\n\r\nhttps://example.com/b\r\n")
        self.assertEqual((parsed["type"], [e["url"] for e in parsed["entries"]]), ("text", [SITE + "/a", SITE + "/b"]))

    def test_things_that_are_not_sitemaps(self):
        self.assertIn("<html>", self.parse("<html><body/></html>")["error"])
        self.assertIn("neither", self.parse("hello")["error"])
        self.assertIn("empty", self.parse("  ")["error"])

    def test_broken_xml_keeps_what_was_read(self):
        parsed = self.parse(urlset(SITE + "/a").replace("</urlset>", "<url><loc>x & y</loc>"))
        self.assertEqual((parsed["type"], parsed["url_count"]), ("error", 1))
        self.assertIn("could not be read", parsed["error"])

    def test_entries_past_the_limit_are_counted_only(self):
        with mock.patch.object(sc, "MAX_SITEMAP_URLS_KEPT", 2):
            parsed = self.parse(urlset(*(f"{SITE}/{n}" for n in range(5))))
        self.assertEqual((parsed["url_count"], len(parsed["entries"])), (5, 2))


class CrawlTests(unittest.TestCase):
    def test_breadth_first_and_each_url_once(self):
        web = FakeWeb({HOME: html(links("/a", "/b", "/a#x", "/")), SITE + "/a": html(links("/c", "/b")),
                       SITE + "/b": html(links("/c", "/a"))})
        result = crawl(None, web=web)
        self.assertEqual([(p["url"], p["depth"]) for p in result["pages"]],
                         [(HOME, 0), (SITE + "/a", 1), (SITE + "/b", 1), (SITE + "/c", 2)])
        self.assertEqual(len(web.calls), len(set(web.calls)))
        pages = by_url(result)
        self.assertEqual((pages[HOME]["found_in"], pages[HOME]["first_referrer"]), (["start", "link"], None))
        self.assertEqual(pages[SITE + "/c"]["first_referrer"], SITE + "/a")
        self.assertIsNone(pages[SITE + "/c"]["page"])

    def test_page_record(self):
        result = crawl({HOME: html("<p>Hi", link='</c>; rel="canonical"', x_robots_tag="noindex", etag="abc", server="s",
                                   x_other="no")})
        page = result["pages"][0]
        self.assertEqual(page["headers"], {"x-robots-tag": "noindex", "link": '</c>; rel="canonical"', "etag": True, "server": "s"})
        self.assertEqual((page["header_canonical"], page["x_robots"]["*"]), (SITE + "/c", ["noindex"]))
        self.assertEqual((page["charset"], page["charset_source"], page["bytes"]), ("utf-8", "header", 5))
        self.assertEqual(page["robots"], {"crawler": True, "googlebot": True, "googlebot_rule": None})

    def test_redirect_chain_is_recorded_hop_by_hop(self):
        result = crawl({HOME: html(links("/old", "/z")), SITE + "/old": redirect("/mid"), SITE + "/mid": redirect("new", 302),
                        SITE + "/new": html()})
        self.assertEqual([(p["url"], p["status"], p["redirect_to"], p["depth"]) for p in result["pages"][1:4]],
                         [(SITE + "/old", 301, SITE + "/mid", 1), (SITE + "/mid", 302, SITE + "/new", 1),
                          (SITE + "/new", 200, None, 1)])
        self.assertEqual(by_url(result)[SITE + "/new"]["found_in"], ["redirect"])
        self.assertEqual(by_url(result)[SITE + "/mid"]["location_raw"], "new")
        self.assertEqual(result["meta"]["counts"]["redirects"], 2)

    def test_redirect_gives_its_target_the_smaller_depth(self):
        result = crawl({HOME: html(links("/a", "/old")), SITE + "/a": html(links("/new")), SITE + "/old": redirect("/new"),
                        SITE + "/new": html(links("/deep"))})
        self.assertEqual({p["url"]: p["depth"] for p in result["pages"]}[SITE + "/deep"], 2)
        self.assertEqual(len(result["pages"]), 5)

    def test_redirect_loops_end(self):
        result = crawl({HOME: html(links("/a")), SITE + "/a": redirect("/b"), SITE + "/b": redirect("/a")})
        self.assertEqual(len(result["pages"]), 3)
        result = crawl({HOME: redirect("/a"), SITE + "/a": redirect("/")})
        self.assertEqual(len(result["start_chain"]), 2)
        self.assertIn("loop", result["meta"]["notes"][0])

    def test_scope_host_follows_the_start_redirect(self):
        www = "https://www.example.com/"
        result = crawl({"http://example.com/": redirect(HOME), HOME: redirect(www), www: html(links("/a", HOME)),
                        www + "a": html()}, start="http://example.com/")
        self.assertEqual(result["meta"]["scope_host"], "www.example.com")
        self.assertEqual(result["start_chain"], [
            {"url": "http://example.com/", "status": 301, "location": HOME},
            {"url": HOME, "status": 301, "location": www}, {"url": www, "status": 200}])
        self.assertEqual(result["robots"]["url"], www + "robots.txt")
        self.assertEqual(len(result["robots_other_hosts"]), 2)
        self.assertEqual([e["url"] for e in result["external"]], [HOME])

    def test_external_links_are_counted_and_not_fetched(self):
        web = FakeWeb({HOME: html(links("https://other.example/", "/a", "https://blog.example.com/")),
                       SITE + "/a": html(links("https://other.example/"))})
        result = crawl(None, web=web)
        self.assertEqual(result["external"][0], {
            "url": "https://other.example/", "host": "other.example", "pages": 2, "examples": [HOME, SITE + "/a"],
            "status": None, "error": None, "location": None, "checked": False})
        self.assertFalse([url for _, url in web.calls if not url.startswith(SITE)])

    def test_subdomains_when_asked(self):
        blog = "https://blog.example.com/"
        result = crawl({HOME: html(links(blog, "https://notexample.com/")), blog: html()}, include_subdomains=True)
        self.assertEqual(list(by_url(result)), [HOME, blog])

    def test_nofollow(self):
        pages = {HOME: html('<a href="/cart" rel="nofollow">Add</a>' + links("/n", "/both") + '<a href="/both" rel="nofollow">B</a>'),
                 SITE + "/n": html('<meta name="robots" content="nofollow">' + links("/x")),
                 SITE + "/both": html(links("/h")), SITE + "/h": html(links("/y"), x_robots_tag="none")}
        result = crawl(pages)
        self.assertEqual(reasons(result), {SITE + "/cart": "nofollow", SITE + "/x": "nofollow", SITE + "/y": "nofollow"})
        self.assertEqual(reasons(crawl(pages, follow_nofollow=True)), {})

    def test_robots_blocked_urls_are_listed_with_both_verdicts(self):
        web = FakeWeb({ROBOTS: text("User-agent: *\nDisallow: /private\n\nUser-agent: googlebot\nDisallow: /g"),
                       HOME: html(links("/private", "/g")), SITE + "/g": html(), SITE + "/private": html()})
        result = crawl(None, web=web)
        self.assertEqual(result["not_fetched"], [{"url": SITE + "/private", "reason": "robots", "first_referrer": HOME,
                                                  "googlebot_allowed": True}])
        self.assertEqual(by_url(result)[SITE + "/g"]["robots"],
                         {"crawler": True, "googlebot": False, "googlebot_rule": "disallow: /g"})
        self.assertNotIn(SITE + "/private", web.fetched())
        ignored = crawl(web.pages, ignore_robots=True)
        self.assertFalse(by_url(ignored)[SITE + "/private"]["robots"]["crawler"])
        self.assertTrue(ignored["meta"]["robots_ignored"])

    def test_a_blocked_start_url_is_not_fetched(self):
        web = FakeWeb({ROBOTS: text("User-agent: *\nDisallow: /"), HOME: html()})
        result = crawl(None, web=web, probe=True, host_variants=True)
        self.assertEqual((result["pages"], reasons(result)), ([], {HOME: "robots"}))
        self.assertNotIn(HOME, web.fetched())

    def test_robots_follow_the_name_in_a_custom_user_agent(self):
        pages = {ROBOTS: text("User-agent: mybot\nDisallow: /a"), HOME: html(links("/a"))}
        self.assertEqual(reasons(crawl(pages, user_agent="MyBot/2.0 (test)")), {SITE + "/a": "robots"})
        self.assertEqual(reasons(crawl(pages)), {})

    def test_a_dead_second_host_gets_one_request(self):
        plain = "http://example.com"
        web = FakeWeb({HOME: html(links(plain + "/a", plain + "/b")), plain + "/robots.txt": failure("connection: refused"),
                       plain + "/a": failure("connection: refused")})
        result = crawl(None, web=web)
        self.assertEqual(by_url(result)[plain + "/a"]["error"], "connection: refused")
        self.assertEqual(result["meta"]["counts"]["network_errors"], 1)
        self.assertEqual(reasons(result), {plain + "/b": "robots"})

    def test_page_limit(self):
        result = crawl({HOME: html(links("/a", "/b", "/c"))}, max_pages=2)
        self.assertEqual(len(result["pages"]), 2)
        self.assertTrue(result["meta"]["limit_reached"])
        self.assertEqual(result["meta"]["queued_when_stopped"], 2)
        self.assertEqual(reasons(result), {SITE + "/b": "limit", SITE + "/c": "limit"})
        self.assertFalse(crawl({HOME: html(links("/a"))}, max_pages=2)["meta"]["limit_reached"])

    def test_depth_limit(self):
        result = crawl({HOME: html(links("/a")), SITE + "/a": html(links("/b"))}, max_depth=1)
        self.assertEqual(reasons(result), {SITE + "/b": "depth"})

    def test_query_variant_limit(self):
        result = crawl({HOME: html(links("/l?p=1", "/l?p=2", "/l?p=3", "/m?p=1"))}, max_urls_per_path=2)
        self.assertEqual(reasons(result), {SITE + "/l?p=3": "query_variants_limit"})

    def test_include_and_exclude(self):
        pages = {HOME: html(links("/blog/a", "/shop", "/blog/b.pdf"))}
        result = crawl(pages, include=["/blog/"], exclude=[r"\.pdf$"])
        self.assertEqual(list(by_url(result)), [HOME, SITE + "/blog/a"])
        self.assertEqual(set(reasons(result).values()), {"excluded"})
        with self.assertRaises(sc.InputProblem):
            crawl(pages, include=["("])

    def test_too_long_urls_are_recorded(self):
        long_path = "/" + "a" * sc.MAX_URL_LENGTH
        self.assertEqual(reasons(crawl({HOME: html(links(long_path))})), {SITE + long_path: "too_long"})

    def test_sitemap_only_urls_come_after_the_links(self):
        result = crawl({HOME: html(links("/a", "/b")), SITE + "/sitemap.xml": xml(urlset(SITE + "/only", SITE + "/b", "https://other.example/")),
                        SITE + "/only": html(links("/below"))})
        self.assertEqual([p["url"] for p in result["pages"]], [HOME, SITE + "/a", SITE + "/b", SITE + "/only", SITE + "/below"])
        pages = by_url(result)
        self.assertEqual((pages[SITE + "/only"]["depth"], pages[SITE + "/only"]["found_in"]), (None, ["sitemap"]))
        self.assertIsNone(pages[SITE + "/only"]["first_referrer"])
        self.assertEqual(pages[SITE + "/b"]["found_in"], ["link", "sitemap"])
        self.assertEqual([p["in_sitemap"] for p in result["pages"]], [False, False, True, True, False])

    def test_canonical_hreflang_and_refresh_targets_are_fetched(self):
        result = crawl({HOME: html('<link rel=canonical href="/c"><link rel=alternate hreflang=de href="/de">'
                                   '<meta http-equiv=refresh content="0;url=/r">')})
        found = {p["url"]: (p["found_in"], p["depth"], p["first_referrer"]) for p in result["pages"][1:]}
        self.assertEqual(found, {SITE + "/c": (["canonical"], None, HOME), SITE + "/de": (["hreflang"], None, HOME),
                                 SITE + "/r": (["meta_refresh"], None, HOME)})

    def test_crawl_delay_is_honoured_and_capped(self):
        def waits(robots, **settings):
            slept = []
            result = crawl({ROBOTS: text(robots), HOME: html(links("/a"))}, sleep=slept.append, **settings)
            return slept, result["meta"]["notes"]
        slept, notes = waits("User-agent: *\nCrawl-delay: 3", delay=0.5)
        self.assertEqual(set(slept), {3.0})
        self.assertIn("crawl-delay of 3 seconds", notes[0])
        self.assertEqual(set(waits("User-agent: *\nCrawl-delay: 60", delay=0.5)[0]), {sc.MAX_CRAWL_DELAY})
        self.assertEqual(set(waits("User-agent: *\nCrawl-delay: 0.1", delay=0.5)[0]), {0.5})
        self.assertEqual(waits("User-agent: *\nCrawl-delay: 3", delay=0, ignore_robots=True)[0], [])

    def test_network_error_on_a_page(self):
        page = by_url(crawl({HOME: html(links("/a")), SITE + "/a": failure("timeout")}))[SITE + "/a"]
        self.assertEqual((page["status"], page["error"], page["page"]), (0, "timeout", None))

    def test_files_are_recorded_and_not_parsed(self):
        pdf = {"status": 200, "body": b"<html><title>x", "headers": {"content-type": "application/pdf"}}
        untyped = {"status": 200, "body": b"<!DOCTYPE html><title>Untyped", "headers": {}}
        result = crawl({HOME: html(links("/a.pdf", "/u")), SITE + "/a.pdf": pdf, SITE + "/u": untyped})
        pages = by_url(result)
        self.assertEqual((pages[SITE + "/a.pdf"]["is_html"], pages[SITE + "/a.pdf"]["page"]), (False, None))
        self.assertEqual(pages[SITE + "/u"]["page"]["title"], "Untyped")
        self.assertEqual(result["meta"]["counts"]["non_html"], 1)

    def test_a_long_body_is_truncated_and_still_read(self):
        markup = "<title>Big</title>" + " " * sc.MAX_BODY_BYTES
        page = crawl({HOME: html(markup)})["pages"][0]
        self.assertEqual((page["truncated"], page["bytes"]), (True, len(markup)))
        self.assertEqual((page["page"]["html_bytes"], page["page"]["title"]), (sc.MAX_BODY_BYTES, "Big"))

    def test_interrupt_keeps_what_was_collected(self):
        web = FakeWeb({HOME: html(links("/a", "/b"))})

        def stop_at_a(url, **kwargs):
            if url == SITE + "/a":
                raise KeyboardInterrupt
            return web(url, **kwargs)
        result = crawl(None, web=stop_at_a)
        self.assertTrue(result["meta"]["interrupted"])
        self.assertEqual(list(by_url(result)), [HOME])
        self.assertEqual(reasons(result), {SITE + "/a": "interrupted", SITE + "/b": "interrupted"})

    def test_unknown_setting_and_bad_url(self):
        with self.assertRaises(TypeError):
            sc.Crawler(HOME, max_page=1)
        with self.assertRaises(sc.InputProblem):
            sc.Crawler("mailto:a@example.com")


class ExtraFetchTests(unittest.TestCase):
    def test_host_variants(self):
        web = FakeWeb({HOME: html(), "http://example.com/": redirect(HOME), "https://www.example.com/": redirect(HOME),
                       "http://www.example.com/": redirect("https://www.example.com/")})
        result = crawl(None, web=web, host_variants=True)
        self.assertEqual([(v["url"], v["hop_count"], v["final_url"], v["final_status"]) for v in result["host_variants"]], [
            ("http://example.com/", 1, HOME, 200), (HOME, 0, HOME, 200),
            ("http://www.example.com/", 2, HOME, 200), ("https://www.example.com/", 1, HOME, 200)])
        self.assertEqual(web.fetched().count(HOME), 1)

    def test_www_twin_is_skipped_for_local_hosts(self):
        for host in ("127.0.0.1", "localhost", "example.com:8443"):
            result = crawl({f"https://{host}/": html()}, start=f"https://{host}/", host_variants=True)
            self.assertEqual([v["url"] for v in result["host_variants"]], [f"http://{host}/", f"https://{host}/"])
            self.assertIn("www version", result["meta"]["notes"][-1])

    def test_missing_page_probe(self):
        probe = crawl({HOME: html()}, probe=True)["missing_page_probe"]
        self.assertRegex(probe["url"], r"^https://example\.com/[a-z]{16}-not-a-page$")
        self.assertEqual((probe["status"], probe["word_count"]), (404, 2))
        again = crawl({HOME: html("<p>Welcome home"), probe["url"]: redirect("/", 302)}, probe=True)["missing_page_probe"]
        self.assertEqual((again["status"], again["final_url"], again["final_status"], again["word_count"]), (302, HOME, 200, 2))

    def test_sitemap_index_one_level(self):
        index = "<sitemapindex>{}</sitemapindex>".format
        item = "<sitemap><loc>{}</loc></sitemap>".format
        result = crawl({
            ROBOTS: text(f"Sitemap: {SITE}/index.xml"), HOME: html(),
            SITE + "/index.xml": xml(index(item(SITE + "/s1.xml.gz") + item(SITE + "/nested.xml") + item(SITE + "/gone.xml"))),
            SITE + "/s1.xml.gz": xml(gzip.compress(urlset(SITE + "/a").encode())),
            SITE + "/nested.xml": xml(index(item(SITE + "/never.xml")))})
        files = result["sitemaps"]["files"]
        self.assertEqual([(f["type"], f["listed_in"]) for f in files], [
            ("index", "robots.txt"), ("urlset", SITE + "/index.xml"), ("index", SITE + "/index.xml"), ("not_found", SITE + "/index.xml")])
        self.assertTrue(files[1]["gzipped"])
        self.assertIn("inside another index", files[2]["error"])
        self.assertEqual((result["sitemaps"]["total_urls"], result["sitemaps"]["urls"][0]["url"]), (1, SITE + "/a"))

    def test_default_sitemap_location_and_limits(self):
        pages = {HOME: html(), SITE + "/sitemap.xml": xml(urlset(*(f"{SITE}/{n}" for n in range(4))))}
        with mock.patch.object(sc, "MAX_SITEMAP_URLS_KEPT", 3):
            sitemaps = crawl(pages, max_pages=1)["sitemaps"]
        self.assertEqual((sitemaps["files"][0]["listed_in"], sitemaps["total_urls"], sitemaps["kept_urls"]), ("default location", 4, 3))
        many = {ROBOTS: text("\n".join(f"Sitemap: {SITE}/{n}.xml" for n in range(4))), HOME: html()}
        with mock.patch.object(sc, "MAX_SITEMAP_FILES", 2):
            self.assertEqual(len(crawl(many)["sitemaps"]["files"]), 2)

    def test_assets_by_head_with_get_fallback(self):
        image = {"status": 200, "headers": {"content-type": "image/png", "content-length": "900", "cache-control": "max-age=60"}}
        web = FakeWeb({
            ROBOTS: text("User-agent: googlebot\nDisallow: /s.js\n\nUser-agent: *\nDisallow: /blocked.png"),
            HOME: html('<script src="/s.js"></script><img src="/i.png"><img src="/i.png"><img src="/blocked.png">'
                       '<img src="https://cdn.example/x.png">' + links("/a")),
            SITE + "/a": html('<img src="/i.png"><link rel=stylesheet href="/c.css">'), SITE + "/i.png": image,
            SITE + "/s.js": {"HEAD": {"status": 405}, "GET": {"status": 200, "body": b"x" * 7, "headers": {}}}})
        assets = {a["url"]: a for a in crawl(None, web=web, assets=True)["assets"]}
        self.assertEqual(assets[SITE + "/i.png"], {
            "url": SITE + "/i.png", "kind": "image", "status": 200, "error": None, "content_type": "image/png", "bytes": 900,
            "content_encoding": "", "cache_control": "max-age=60", "pages": 2, "examples": [HOME, SITE + "/a"],
            "robots": {"crawler": True, "googlebot": True}, "checked": True})
        self.assertEqual((assets[SITE + "/s.js"]["status"], assets[SITE + "/s.js"]["bytes"]), (200, 7))
        self.assertFalse(assets[SITE + "/s.js"]["robots"]["googlebot"])
        self.assertFalse(assets[SITE + "/blocked.png"]["checked"])
        self.assertNotIn("https://cdn.example/x.png", assets)
        self.assertEqual(web.fetched("HEAD")[0], SITE + "/i.png")
        one = crawl(web.pages, assets=True, max_assets=1)["assets"]
        self.assertEqual([a["url"] for a in one if a["checked"]], [SITE + "/i.png"])

    def test_external_check(self):
        other, blocked = "https://other.example/", "https://blocked.example/"
        web = FakeWeb({HOME: html(links(other, blocked, "/a")), SITE + "/a": html(links(other)), other: redirect("/moved"),
                       blocked + "robots.txt": text("User-agent: *\nDisallow: /")})
        result = crawl(None, web=web, check_external=5, ignore_robots=True)
        external = {e["url"]: e for e in result["external"]}
        self.assertEqual((external[other]["status"], external[other]["location"]), (301, other + "moved"))
        self.assertFalse(external[blocked]["checked"])
        self.assertNotIn(other + "moved", web.fetched("HEAD") + web.fetched())


class CommandTests(unittest.TestCase):
    PAGES = {
        HOME: html('<title>Home</title><h1>Hi</h1><meta name=robots content="noarchive">' + links("/a", "/gone", "https://other.example/")),
        SITE + "/a": html('<title>A, "quoted"</title><link rel=canonical href="/a"><main><p>Three words here'
                          ' <time datetime="2024-01-02">today</time></main>' + links("/")),
        SITE + "/sitemap.xml": xml(urlset(SITE + "/a", SITE + "/s")),
    }

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = os.path.join(folder.name, "out")

    def run_main(self, *argv, pages=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sc, "http_fetch", FakeWeb(self.PAGES if pages is None else pages)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sc.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def crawl(self, *extra, url="example.com", pages=None):
        return self.run_main("crawl", "--url", url, "--out", self.out, "--delay", "0", *extra, pages=pages)

    def rows(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    def test_full_run_writes_every_file(self):
        code, out, err = self.crawl("--keep-text")
        self.assertEqual((code, err), (0, ""))
        with open(os.path.join(self.out, "01_crawl.json"), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["meta"]["counts"]["fetched"], 4)
        self.assertEqual(data["meta"]["counts"]["html_200"], 2)
        self.assertEqual(len(data["host_variants"]), 4)
        self.assertEqual(data["missing_page_probe"]["status"], 404)

        pages = self.rows("pages.csv")
        self.assertEqual((list(pages[0]), len(pages)), (sc.PAGE_COLUMNS, 4))
        a = pages[1]
        self.assertEqual((a["title"], a["canonical"], a["published_date"], a["in_sitemap"], a["inlinks"], a["main_word_count"]),
                         ('A, "quoted"', SITE + "/a", "2024-01-02", "true", "1", "4"))
        self.assertEqual((pages[0]["meta_robots"], pages[0]["h1"], pages[0]["googlebot_allowed"]), ("noarchive", "Hi", "true"))

        found = self.rows("links.csv")
        self.assertEqual((list(found[0]), len(found)), (sc.LINK_COLUMNS, sum(len(p["page"]["links"]) for p in data["pages"] if p["page"])))
        self.assertEqual([(r["target"], r["internal"], r["in_main"], r["target_status"]) for r in found[1:3]],
                         [(SITE + "/gone", "true", "true", "404"), ("https://other.example/", "false", "true", "")])

        entries = self.rows("sitemap-urls.csv")
        self.assertEqual((list(entries[0]), [r["fetched_status"] for r in entries]), (sc.SITEMAP_COLUMNS, ["200", "404"]))
        for words in ("Crawling example.com: up to 500 pages", "2 client errors", "robots.txt: missing", "Sitemap URLs: 2",
                      "limit not reached", "links.csv"):
            self.assertIn(words, out)

    def test_progress_line(self):
        many = {HOME: html(links(*(f"/{n}" for n in range(30))))}
        self.assertIn("25 pages fetched", self.crawl(pages=many)[1])

    def test_an_earlier_crawl_is_not_overwritten(self):
        self.assertEqual(self.crawl()[0], 0)
        code, _, err = self.crawl()
        self.assertEqual(code, 2)
        self.assertIn("--force", err)
        self.assertEqual(self.crawl("--force")[0], 0)

    def test_bad_scheme(self):
        code, _, err = self.crawl(url="ftp://example.com/")
        self.assertEqual((code, err.count("\n")), (2, 1))

    def test_unreachable_host_writes_nothing(self):
        code, _, err = self.crawl(pages={ROBOTS: failure("dns"), HOME: failure("dns")})
        self.assertEqual((code, err), (2, f"Could not reach {HOME}: dns. Nothing was written.\n"))
        self.assertFalse(os.path.exists(self.out))

    def test_bad_numbers_are_usage_errors(self):
        with self.assertRaises(SystemExit) as caught:
            self.crawl("--max-pages", "0")
        self.assertEqual(caught.exception.code, 2)

    def test_robots_command(self):
        pages = {ROBOTS: text("User-agent: *\nDisallow: /some/")}
        code, out, _ = self.run_main("robots", "--url", SITE + "/some/page", pages=pages)
        self.assertEqual(code, 0)
        self.assertIn("googlebot may not fetch", out)
        self.assertIn("disallow: /some/", out)
        self.assertEqual(self.run_main("robots", "--url", HOME, pages={ROBOTS: failure("dns")})[0], 2)
        self.assertIn("could not be read", self.run_main("robots", "--url", HOME, pages={ROBOTS: text("", 503)})[1])


class LocalHandler(http.server.BaseHTTPRequestHandler):
    seen_headers: dict = {}

    def do_GET(self):
        LocalHandler.seen_headers = {k.lower(): v for k, v in self.headers.items()}
        raw_deflate = zlib.compressobj(wbits=-zlib.MAX_WBITS)
        status, headers, body = {
            "/ok": (200, {"Content-Type": "text/html", "Set-Cookie": "a=b", "X-Robots-Tag": "noindex"}, b"<p>hello"),
            "/moved": (301, {"Location": "/ok"}, b""),
            "/gzip": (200, {"Content-Encoding": "gzip"}, gzip.compress(b"packed " * 100)),
            "/deflate": (200, {"Content-Encoding": "deflate"}, zlib.compress(b"packed")),
            "/raw-deflate": (200, {"Content-Encoding": "deflate"}, raw_deflate.compress(b"packed") + raw_deflate.flush()),
            "/bad-gzip": (200, {"Content-Encoding": "gzip"}, b"not gzip"),
            "/bomb": (200, {"Content-Encoding": "gzip"}, gzip.compress(b"0" * 1_000_000)),
            "/file.pdf": (200, {"Content-Type": "application/pdf"}, b"p" * (sc.MAX_OTHER_BYTES + 10)),
        }[self.path]
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("X-Robots-Tag", "nofollow")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "GET":
            with contextlib.suppress(OSError):      # the client may stop reading early
                self.wfile.write(body)

    do_HEAD = do_GET

    def log_message(self, *args):
        """Keep the test output clean."""


class HttpFetchTests(unittest.TestCase):
    def setUp(self):
        self.server = http.server.HTTPServer(("127.0.0.1", 0), LocalHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01})
        self.thread.start()
        self.root = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def test_get_and_head(self):
        response = sc.http_fetch(self.root + "/ok")
        self.assertEqual((response.status, response.body, response.error, response.wire_bytes), (200, b"<p>hello", None, 8))
        self.assertEqual(response.headers["x-robots-tag"], "noindex, nofollow")
        self.assertNotIn("set-cookie", response.headers)
        self.assertEqual(LocalHandler.seen_headers["user-agent"], sc.DEFAULT_USER_AGENT)
        self.assertFalse({"cookie", "referer", "authorization"} & set(LocalHandler.seen_headers))
        head = sc.http_fetch(self.root + "/ok", method="HEAD")
        self.assertEqual((head.status, head.body, head.wire_bytes), (200, b"", 8))

    def test_redirect_is_not_followed(self):
        response = sc.http_fetch(self.root + "/moved")
        self.assertEqual((response.status, response.headers["location"]), (301, "/ok"))

    def test_compressed_bodies(self):
        packed = sc.http_fetch(self.root + "/gzip")
        self.assertEqual((packed.body, packed.content_encoding), (b"packed " * 100, "gzip"))
        self.assertLess(packed.wire_bytes, len(packed.body))
        for path in ("/deflate", "/raw-deflate"):
            self.assertEqual(sc.http_fetch(self.root + path).body, b"packed")
        self.assertTrue(sc.http_fetch(self.root + "/bad-gzip").error.startswith("decompression: "))

    def test_long_bodies_are_cut(self):
        response = sc.http_fetch(self.root + "/bomb", max_bytes=1000)
        self.assertEqual((len(response.body), response.truncated, response.error), (1000, True, None))
        pdf = sc.http_fetch(self.root + "/file.pdf")
        self.assertEqual((len(pdf.body), pdf.wire_bytes), (sc.MAX_OTHER_BYTES, sc.MAX_OTHER_BYTES + 10))

    def test_refused_connection_and_bad_scheme(self):
        with socket.socket() as unused:
            unused.bind(("127.0.0.1", 0))
            port = unused.getsockname()[1]
        response = sc.http_fetch(f"http://127.0.0.1:{port}/")       # nothing listens there any more
        self.assertEqual((response.status, response.error), (0, "connection: refused"))
        self.assertIn("only http", sc.http_fetch("file:///etc/hosts").error)

    def test_error_names(self):
        for error, expected in ((socket.timeout(), "timeout"), (socket.gaierror(8, "x"), "dns"),
                                (sc.ssl.SSLError(1, "bad"), "tls: "), (ConnectionResetError(54, "Reset"), "connection: Reset")):
            self.assertTrue(sc._error_text(sc.urllib.error.URLError(error)).startswith(expected), error)


if __name__ == "__main__":
    unittest.main()
