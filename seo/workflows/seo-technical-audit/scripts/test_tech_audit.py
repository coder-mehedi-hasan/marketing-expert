#!/usr/bin/env python3
"""Offline tests for tech_audit.py.

No network, no key and no waiting. Most tests build a small crawl by hand in the
shape sitecrawl.py writes. One runs the real crawler over an invented site, with a
stand-in for the network, from the crawl to the fix list.

Run:
    python3 -m unittest test_tech_audit -v
"""
from __future__ import annotations

import ast
import contextlib
import copy
import csv
import io
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import date
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pagespeed  # noqa: E402
import sitecrawl  # noqa: E402
import tech_audit as ta  # noqa: E402

TODAY = date(2026, 12, 26)
HOST = "https://www.example.com"
ROOT = HOST + "/"


def full(path):
    return path if path is None or "://" in path else HOST + path


def link(path, text="a link", rel=(), count=1, image=False):
    url = full(path)
    return {"url": url, "text": text, "rel": list(rel), "internal": "//www.example.com/" in url, "in_main": True,
            "count": count, "is_image_link": image}


def make_page(url, status=200, title="", canonical="self", robots=(), googlebot_rules=(), x_robots="", links=(),
              words=300, text=None, main_text=None, redirect_to=None, error=None, html=True, googlebot=True, depth=1,
              in_sitemap=True, header_canonical=None, hreflang=(), header_hreflang=(), images=(), headers=None, ttfb=100,
              size=5000, encoding="gzip", truncated=False, found_in=("link",), content_type="text/html", **facts):
    """One record as sitecrawl writes it: an empty page read by the crawler, with the given facts put in.

    By default nothing on the page is at fault. `facts` replaces keys of the page itself.
    """
    url = full(url)
    page = None
    if html and status == 200 and not error:
        page = sitecrawl.extract_page("<html><body></body></html>", url)
        title = f"A plain title for {url}" if title == "" else title
        title = title[:60] if title else title
        canonicals = [url] if canonical == "self" else [] if canonical is None else canonical
        canonicals = [canonicals] if isinstance(canonicals, str) else canonicals
        page.update({
            "title": title, "titles": [title] if title is not None else [], "title_in_head": True,
            "meta_description": f"What a visitor finds on the page {url}, in one sentence.",
            "meta_robots": {"robots": list(robots), "googlebot": list(googlebot_rules)},
            "canonicals": [c if isinstance(c, dict) else {"href_raw": c, "url": sitecrawl.normalize_url(c, url),
                                                          "in_head": True} for c in canonicals],
            "hreflang": [{"hreflang": code.lower(), "href_raw": raw, "url": sitecrawl.normalize_url(raw, url)}
                         for code, raw in hreflang],
            "lang": "en", "viewport": "width=device-width", "h1": ["A heading"], "word_count": words,
            "text_hash": sitecrawl.hash_text(text or url), "links": list(links),
            "open_graph": {"og:title": "t", "og:image": "i"}, "html_bytes": size,
            "images": [{"url": full(i.get("url", "/i.png")), "alt": i.get("alt", "x"),
                        "has_dimensions": i.get("sized", True)} for i in images],
        })
        page["image_counts"] = {"total": len(images), "alt_missing": sum(i.get("alt", "x") is None for i in images),
                                "alt_empty": 0}
        page["main"].update({"word_count": words, "text_hash": sitecrawl.hash_text(main_text or text or url)})
        assert set(facts) <= set(page), set(facts) - set(page)
        page.update(facts)
    return {"url": url, "depth": depth, "found_in": list(found_in), "first_referrer": None, "status": status,
            "reason": "", "error": error, "redirect_to": full(redirect_to), "location_raw": redirect_to,
            "content_type": content_type, "is_html": html, "bytes": size, "wire_bytes": size,
            "content_encoding": encoding, "truncated": truncated, "ttfb_ms": ttfb, "elapsed_ms": ttfb,
            "headers": {"strict-transport-security": "max-age=1"} if headers is None else headers,
            "x_robots": sitecrawl.parse_x_robots(x_robots), "header_canonical": full(header_canonical),
            "header_hreflang": [{"hreflang": code.lower(), "href_raw": raw, "url": sitecrawl.normalize_url(raw, url)}
                                for code, raw in header_hreflang],
            "robots": {"crawler": True, "googlebot": googlebot, "googlebot_rule": None if googlebot else "disallow: /x"},
            "in_sitemap": in_sitemap, "page": page}


def robots_file(text="", **more):
    parsed = sitecrawl.Robots.parse(text)
    return {"url": ROOT + "robots.txt", "final_url": ROOT + "robots.txt", "redirect_hops": [], "status": 200,
            "state": "ok", "error": None, "size_bytes": len(text), "truncated": parsed.truncated,
            "line_count": parsed.line_count, "content_type": "text/plain", "groups": parsed.groups,
            "sitemaps": parsed.sitemaps, "unknown_lines": parsed.unknown_lines, "looks_like_html": False,
            "blocks_everything_for": [t for t in ("googlebot", "bingbot", "*") if not parsed.allowed("/", t)], **more}


def form(url, *hops, final=ROOT, status=200, error=None):
    """One host form. `hops` are (status, location) pairs."""
    steps, here = [], url
    for code, location in hops:
        steps.append({"url": here, "status": code, "location": location})
        here = location
    return {"url": url, "hops": steps, "final_url": here if hops else final, "final_status": status, "error": error,
            "hop_count": len(steps)}


def good_forms():
    return [form("http://example.com/", (301, ROOT)), form("https://example.com/", (301, ROOT)),
            form("http://www.example.com/", (301, ROOT)), form(ROOT)]


def asset(url, kind="image", status=200, size=1000, pages=1, error=None, encoding="gzip", cache="max-age=60",
          checked=True, googlebot=True):
    return {"url": full(url), "kind": kind, "status": status if checked else None, "error": error,
            "content_type": None, "bytes": size, "content_encoding": encoding, "cache_control": cache,
            "checked": checked, "pages": pages, "examples": [], "robots": {"crawler": True, "googlebot": googlebot}}


def outside(url, status=200, error=None, checked=True):
    return {"url": url, "host": "other.example", "pages": 1, "examples": [], "status": status if checked else None,
            "error": error, "location": None, "checked": checked}


def sitemap_file(url=ROOT + "sitemap.xml", **more):
    return {"url": url, "final_url": url, "status": 200, "type": "urlset", "url_count": 1, "size_bytes": 100,
            "gzipped": False, "error": None, "listed_in": "robots.txt", "has_lastmod": 1, "has_hreflang": 0,
            "non_absolute": 0, **more}


def entry(loc, lastmod="2026-01-02", alternates=()):
    found = {"loc": loc, "url": sitecrawl.normalize_url(loc), "lastmod": lastmod, "sitemap": ROOT + "sitemap.xml"}
    if alternates:
        found["alternates"] = [{"hreflang": code, "href": href} for code, href in alternates]
    return found


def make_crawl(*records, home=None, robots=None, forms=None, probe="default", files=None, entries=None, assets=(),
               external=(), not_fetched=(), settings=None, host="www.example.com", **meta):
    """A crawl in the shape of 01_crawl.json. The start page links to every record unless `home` is given."""
    if home is None:
        home = make_page("/", depth=0, found_in=("start",), links=[link(r["url"]) for r in records])
    pages = [home, *records] if home else list(records)
    if entries is None:
        entries = [entry(r["url"]) for r in pages if r["in_sitemap"]]
    if probe == "default":
        probe = {"url": ROOT + "abc-not-a-page", "status": 404, "final_url": ROOT + "abc-not-a-page",
                 "final_status": 404, "word_count": 5, "error": None}

    def between(low, high):
        return sum(low <= r["status"] <= high for r in pages)

    counts = {"fetched": len(pages), "html_200": sum(r["is_html"] and r["status"] == 200 for r in pages),
              "redirects": between(300, 399), "client_errors": between(400, 499), "server_errors": between(500, 599),
              "network_errors": between(0, 0), "non_html": 0, "not_fetched": len(not_fetched),
              "sitemap_urls": len(entries), "assets": len(assets), "external_targets": len(external)}
    return {
        "meta": {"tool": "sitecrawl", "version": "1.0", "start_url": home["url"] if home else ROOT, "scope_host": host,
                 "include_subdomains": False, "finished_at": "2026-12-20T10:00:00+00:00",
                 "settings": {**sitecrawl.DEFAULT_SETTINGS, **(settings or {})}, "counts": counts,
                 "limit_reached": False, "queued_when_stopped": 0, "robots_ignored": False, "interrupted": False,
                 "notes": [], **meta},
        "start_chain": [{"url": home["url"], "status": home["status"]}] if home else [],
        "robots": robots or robots_file("User-agent: *\nDisallow:"), "robots_other_hosts": [],
        "host_variants": good_forms() if forms is None else forms, "missing_page_probe": probe,
        "sitemaps": {"files": [sitemap_file()] if files is None else files, "urls": entries,
                     "total_urls": len(entries), "kept_urls": len(entries)},
        "pages": pages, "not_fetched": [
            {"url": full(u), "reason": why, "first_referrer": None, "googlebot_allowed": allowed}
            for u, why, allowed in not_fetched],
        "assets": list(assets), "external": list(external)}


def facts(*records, traffic=None, speed=None, **crawl):
    return ta.Facts(make_crawl(*records, **crawl), TODAY, traffic, speed)


TABLE = {c.id: c for c in ta.CHECKS}


def run_check(name, *records, **kw):
    return TABLE[name].run(facts(*records, **kw))


def paths(found):
    return [i["url"].replace(HOST, "") for i in found.items]


class Base(unittest.TestCase):
    def fires(self, name, *records, expect=None, **kw):
        found = run_check(name, *records, **kw)
        self.assertTrue(found.items, name)
        if expect is not None:
            self.assertEqual(sorted(paths(found)), sorted(expect))
        return found

    def quiet(self, name, *records, **kw):
        found = run_check(name, *records, **kw)
        self.assertEqual(found.items, [], name)
        return found

    def not_run(self, name, *records, **kw):
        with self.assertRaises(ta.NotRun) as caught:
            run_check(name, *records, **kw)
        return str(caught.exception)


class TableTest(Base):
    def test_every_check_is_complete_and_honest(self):
        self.assertEqual(len(TABLE), len(ta.CHECKS))
        for one in ta.CHECKS:
            self.assertIn(one.level, ta.LEVELS)
            self.assertIn(one.group, ta.GROUPS)
            self.assertIn(one.unit, ta.UNITS)
            self.assertIn(one.basis, ta.BASES)
            self.assertTrue(one.why and one.fix and one.source)
            if one.basis == "documented":
                self.assertIn(one.source, ta.SOURCES.values(), one.id)
            elif one.basis in ("rule_of_thumb", "widely_reported"):
                self.assertNotIn("google", (one.why + one.title).lower(), one.id)
            self.assertFalse(one.source.startswith(ta.BASES[one.basis]), one.id)      # the report prints both
            for text in (one.why, one.fix, one.title):
                self.assertNotIn("!", text)

    def test_every_source_has_a_page_and_a_date(self):
        for source in ta.SOURCES.values():
            self.assertRegex(source, r"read 2026-12-2[56]")
            if "." in source.split(" (")[-1]:       # an address is given in full or not at all
                self.assertRegex(source, r"\((developers\.google\.com/\S+/\S+|\S*google\.com/\S+|web\.dev/\S+|"
                                         r"\S*chrome\.com/\S+), read")

    def test_a_clean_site_has_no_findings(self):
        findings, passed, not_run = ta.run_checks(facts(make_page("/a"), make_page("/b")))
        self.assertEqual([f["id"] for f in findings], [])
        self.assertEqual(len(passed) + len(not_run), len(ta.CHECKS))

    def test_code_lists(self):
        self.assertEqual((len(ta.LANGUAGES), len(ta.REGIONS)), (184, 249))

    def test_references_name_every_check_and_no_other(self):
        for name, second in (("method.md", "(?:blocker|problem|improve|note)"), ("fixes.md", "")):
            with open(os.path.join(HERE, "..", "references", name), encoding="utf-8") as f:
                rows = re.findall(r"^\| `([a-z0-9-]+)` \| " + second, f.read(), re.MULTILINE)
            self.assertEqual(sorted(rows), sorted(TABLE), name)

    def test_method_gives_the_level_and_basis_of_the_table(self):
        with open(os.path.join(HERE, "..", "references", "method.md"), encoding="utf-8") as f:
            rows = re.findall(r"^\| `([a-z0-9-]+)` \| (\w+)[^|]*\|.*\| ([^|]+) \|$", f.read(), re.MULTILINE)
        self.assertEqual(len(rows), len(TABLE))
        for name, level, basis in rows:
            self.assertEqual(level, TABLE[name].level, name)
            self.assertTrue(basis.startswith(ta.BASES[TABLE[name].basis]), (name, basis))

    def test_only_the_crawler_talks_to_the_network(self):
        for name in ("tech_audit.py", "pagespeed.py", "gscexport.py"):
            with open(os.path.join(HERE, name), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            used = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
            used |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
            self.assertFalse(used & {"socket", "subprocess", "smtplib", "ftplib", "http"}, name)


class FactsTest(Base):
    def reasons(self, record, **kw):
        return facts(record, **kw).verdicts[record["url"]]["reasons"]

    def test_every_reason(self):
        cases = [
            (make_page("/a", 301, redirect_to="/b"), "redirect"), (make_page("/a", 404), "client_error"),
            (make_page("/a", 500), "server_error"), (make_page("/a", 429), "server_error"),
            (make_page("/a", 0, error="timeout"), "network_error"), (make_page("/a", 200, error="timeout"), "network_error"),
            (make_page("/a", html=False), "not_html"), (make_page("/a", robots=["noindex"]), "noindex"),
            (make_page("/a", robots=["none"]), "noindex"), (make_page("/a", googlebot_rules=["noindex"]), "noindex"),
            (make_page("/a", x_robots="noindex"), "noindex"), (make_page("/a", x_robots="googlebot: none"), "noindex"),
            (make_page("/a", canonical=ROOT + "b"), "canonical_elsewhere"),
            (make_page("/a", canonical=None, header_canonical="/b"), "canonical_elsewhere"),
            (make_page("/a", googlebot=False), "blocked_for_googlebot"), (make_page("/a", 204), "other_status")]
        for record, reason in cases:
            self.assertEqual(self.reasons(record), [reason])

    def test_indexable(self):
        for record in (make_page("/a"), make_page("/a", canonical=None), make_page("/a", x_robots="bingbot: noindex"),
                       make_page("/a", canonical="HTTPS://WWW.EXAMPLE.COM/a#top"), make_page("/a", robots=["nofollow"]),
                       make_page("/a", canonical="self", header_canonical="/b")):      # the HTML one counts first
            self.assertEqual(self.reasons(record), [])

    def test_an_immediate_refresh_is_a_redirect(self):
        def page(seconds, url):
            return make_page("/a", words=5, meta_refresh={"seconds": seconds, "url": url})
        away = page(0, HOST + "/b")
        self.assertEqual(self.reasons(away), ["meta_refresh"])
        for name in ("thin-pages", "canonical-missing"):
            self.quiet(name, away)
        for record in (page(5, HOST + "/b"), page(0, HOST + "/a"), page(0, None)):
            self.assertEqual(self.reasons(record), [])
            self.fires("thin-pages", record, expect=["/a"])

    def test_two_reasons_at_once(self):
        self.assertEqual(self.reasons(make_page("/a", robots=["noindex"], canonical=ROOT + "b")),
                         ["noindex", "canonical_elsewhere"])
        self.assertEqual(self.reasons(make_page("/a", 404, googlebot=False)), ["client_error", "blocked_for_googlebot"])

    def test_link_graph_leaves_out_self_links_and_keeps_nofollow(self):
        a = make_page("/a", links=[link("/a"), link("/b", rel=["nofollow"]), link("/b", "again")])
        site = facts(a, make_page("/b"), home=make_page("/", links=[link("/a")]))
        self.assertEqual(list(site.inlinks[HOST + "/a"]), [ROOT])
        self.assertEqual([entry["follow"] for entry in site.inlinks[HOST + "/b"][HOST + "/a"]], [False, True])

    def test_page_level_nofollow_covers_every_link(self):
        site = facts(make_page("/a", robots=["nofollow"], links=[link("/b")]), make_page("/b"), home=make_page("/"))
        self.assertFalse(site.inlinks[HOST + "/b"][HOST + "/a"][0]["follow"])

    def test_sections(self):
        for path, section in (("/", "/"), ("/a", "/"), ("/a/", "/"), ("/blog/a", "/blog/"), ("/blog/a/b/", "/blog/")):
            self.assertEqual(ta.section_of(HOST + path), section)

    def chain(self, length, last=200):
        """/r0 redirects `length` times and ends at /end. Only redirects lead to the later hops."""
        hops = [make_page(f"/r{i}", 301, redirect_to=f"/r{i + 1}" if i < length - 1 else "/end", in_sitemap=False,
                          found_in=("redirect",) if i else ("link",)) for i in range(length)]
        return hops + [make_page("/end", last)]

    def test_redirect_kinds(self):
        def kind(*records, start="/r0"):
            return facts(*records).redirects[HOST + start]
        self.assertEqual(kind(*self.chain(1))["kind"], "ok")
        two = kind(*self.chain(2))
        self.assertEqual((two["kind"], len(two["hops"]), two["final_url"], two["final_status"]),
                         ("chain", 2, HOST + "/end", 200))
        self.assertEqual(kind(*self.chain(10))["kind"], "chain")
        self.assertEqual(kind(*self.chain(11))["kind"], "too_long")
        self.assertEqual(kind(*self.chain(1, last=404))["kind"], "to_error")
        self.assertEqual(kind(make_page("/r0", 301, redirect_to="/r1"), make_page("/r1", 302, redirect_to="/r0"))["kind"],
                         "loop")
        self.assertEqual(kind(make_page("/r0", 301, redirect_to="/r0"))["kind"], "loop")
        away = kind(make_page("/r0", 301, redirect_to="https://other.example/"))
        self.assertEqual((away["kind"], away["final_status"]), ("leaves_site", None))
        self.assertEqual(kind(make_page("/r0", 301, redirect_to="/not-read"))["kind"], "not_followed")
        self.assertEqual(kind(make_page("/r0", 301))["kind"], "to_error")

    def test_robots_rules_are_rebuilt_for_urls_that_were_not_fetched(self):
        site = facts(robots=robots_file("User-agent: a\nUser-agent: googlebot\nDisallow: /x\nAllow: /x/y\n\n"
                                        "User-agent: *\nDisallow: /"))
        self.assertEqual(site.googlebot(HOST + "/x/1"), (False, "disallow: /x"))
        self.assertTrue(site.googlebot(HOST + "/x/y")[0])
        self.assertTrue(site.googlebot(HOST + "/z")[0])
        self.assertEqual(facts(robots=robots_file(state="unreachable")).googlebot(HOST + "/z"), (None, None))


class AccessTest(Base):
    def test_robots_file(self):
        cases = {
            "robots-unreachable": dict(state="unreachable", status=503),
            "robots-redirect-limit": dict(state="redirect_limit", status=301),
            "robots-is-html": dict(looks_like_html=True),
            "robots-missing": dict(state="missing", status=404),
            "robots-too-big": dict(truncated=True)}
        for name, state in cases.items():
            self.fires(name, robots=robots_file(**state))
            self.quiet(name)

    def test_too_big_limit_is_the_documented_one(self):
        line = "# " + "x" * 97 + "\n"
        limit = 500 * 1024
        text = (line * (limit // 100 + 1))[:limit]
        for size, truncated in ((limit - 1, False), (limit, False)):
            self.assertEqual(sitecrawl.Robots.parse(text[:size]).truncated, truncated)
        self.fires("robots-too-big", robots=robots_file(text + "#"))

    def test_blocks_all(self):
        found = self.fires("robots-blocks-all", robots=robots_file("User-agent: *\nDisallow: /"))
        self.assertIn("googlebot and *", found.items[0]["detail"])
        found = self.fires("robots-blocks-all", robots=robots_file("User-agent: *\nDisallow: /\n\nUser-agent: googlebot\n"
                                                                    "Disallow: /cart"))
        self.assertIn("may fetch it", found.items[0]["detail"])
        self.quiet("robots-blocks-all", robots=robots_file("User-agent: *\nDisallow: /cart"))

    def test_unknown_lines_and_crawl_delay(self):
        robots = robots_file("User-agent: *\nCrawl-delay: 5\nNoindex: /a\nDisalow: /b\nCrawl-delay: soon")
        found = self.fires("robots-unknown-lines", robots=robots)
        self.assertEqual(len(found.items), 2)
        self.assertEqual(found.facts, ["noindex lines: 1"])
        self.assertEqual(len(self.fires("robots-crawl-delay", robots=robots).items), 2)
        self.quiet("robots-unknown-lines")
        self.quiet("robots-crawl-delay")
        self.not_run("robots-unknown-lines", robots=robots_file(looks_like_html=True))

    def test_blocked_addresses(self):
        robots = robots_file("User-agent: *\nDisallow: /cart\nDisallow: /find")
        home = make_page("/", links=[link("/cart"), link("/find?q=1"), link("/find?q=2"), link("/a")])
        kw = dict(home=home, robots=robots, entries=[entry(HOST + "/cart"), entry(HOST + "/a")],
                  not_fetched=[("/cart", "robots", False)])
        self.fires("blocked-in-sitemap", make_page("/a"), expect=["/cart"], **kw)
        found = self.fires("blocked-linked", make_page("/a"), expect=["/cart", "/find?q=1", "/find?q=2"], **kw)
        self.assertEqual(found.facts[0], "disallow: /find: 2 URLs")
        self.quiet("blocked-in-sitemap", make_page("/a"))
        self.quiet("blocked-linked", make_page("/a"))
        self.not_run("blocked-in-sitemap", files=[], entries=[])

    def test_blocked_assets(self):
        robots = robots_file("User-agent: *\nDisallow: /files/")
        home = make_page("/", stylesheets=[HOST + "/files/s.css"])
        assets = [asset("/files/s.css", "stylesheet"), asset("/files/i.png"), asset("/ok.js", "script")]
        found = self.fires("blocked-assets", home=home, robots=robots, assets=assets, expect=["/files/s.css"])
        self.assertEqual(found.items[0]["page"], ROOT)
        self.assertIn("used on 1 page: https://www.example.com/", found.items[0]["detail"])
        users = [make_page(f"/p{i}", stylesheets=[HOST + "/files/s.css"]) for i in range(5)]
        many = self.fires("blocked-assets", *users, robots=robots, assets=[{**assets[0], "pages": 5}]).items[0]["detail"]
        self.assertTrue(many.endswith("/p2 and 2 more"), many)
        self.assertEqual(found.facts, ["blocked images, not counted as a problem: 1"])
        self.quiet("blocked-assets", assets=assets)
        self.not_run("blocked-assets")

    def test_host_forms(self):
        self.quiet("host-not-single")
        self.quiet("host-variant-error")
        self.quiet("host-redirect-weak")
        two = good_forms()
        two[1] = form("https://example.com/", final="https://example.com/")
        self.assertEqual(len(self.fires("host-not-single", forms=two).items), 4)
        broken = good_forms()
        broken[1] = form("https://example.com/", status=0, error="tls: certificate has expired")
        self.fires("host-variant-error", forms=broken)
        broken[1] = form("https://example.com/", status=403)
        self.fires("host-variant-error", forms=broken)
        broken[1] = form("https://example.com/", status=None, error="blocked by robots.txt")
        self.assertEqual(self.quiet("host-variant-error", forms=broken).could_not_check, 1)
        for name in ("host-not-single", "host-variant-error", "host-redirect-weak"):
            self.not_run(name, forms=good_forms()[:2])
            self.not_run(name, forms=[])

    def test_www_of_a_subdomain_may_be_missing(self):
        forms = good_forms()
        forms[0] = form("http://www.shop.example.com/", status=0, error="dns")
        found = self.quiet("host-variant-error", forms=forms)
        self.assertIn("usual for a subdomain", found.facts[0])

    def test_weak_host_redirects(self):
        forms = good_forms()
        forms[0] = form("http://example.com/", (302, ROOT))
        self.assertIn("temporary", self.fires("host-redirect-weak", forms=forms).items[0]["detail"])
        forms[0] = form("http://example.com/", (301, "https://example.com/"), (301, ROOT))
        self.assertIn("2 hops", self.fires("host-redirect-weak", forms=forms).items[0]["detail"])
        # The home page sends everybody on to /en/. That is no fault of the host forms.
        forms = [form(f["url"], *[(h["status"], h["location"]) for h in f["hops"]], (302, ROOT + "en/"))
                 for f in good_forms()]
        self.quiet("host-redirect-weak", forms=forms)

    def test_soft_404(self):
        self.quiet("soft-404-site")
        probe = {"url": ROOT + "x-not-a-page", "status": 200, "final_url": ROOT + "x-not-a-page", "final_status": 200,
                 "word_count": 5, "error": None}
        self.fires("soft-404-site", probe=probe)
        found = self.fires("soft-404-site", probe={**probe, "status": 302, "final_url": ROOT})
        self.assertIn("after a redirect", found.items[0]["detail"])
        self.not_run("soft-404-site", probe=None)
        self.not_run("soft-404-site", probe={**probe, "final_status": 0, "error": "timeout"})

    def test_needs_javascript(self):
        hints = ["#root is empty"]
        self.fires("needs-javascript", make_page("/a", words=49, js_app_hints=hints), expect=["/a"])
        self.quiet("needs-javascript", make_page("/a", words=50, js_app_hints=hints))
        self.quiet("needs-javascript", make_page("/a", words=10))

    def test_mostly_javascript_from_half_of_the_pages(self):
        app = [make_page(f"/a{i}", words=5, js_app_hints=["x"]) for i in range(2)]
        self.assertTrue(ta.coverage_of(facts(*app, make_page("/b")), None)["mostly_javascript"])
        self.assertFalse(ta.coverage_of(facts(*app, make_page("/b"), make_page("/c")), None)["mostly_javascript"])


class LinksTest(Base):
    def test_broken_internal_links(self):
        home = make_page("/", links=[link("/gone", "Offer"), link("/down"), link("/busy"), link("/ok"), link("/unread")])
        found = self.fires("broken-internal-links", make_page("/gone", 404), make_page("/down", 0, error="timeout"),
                           make_page("/busy", 429), make_page("/ok"), make_page("/alone", 404), home=home,
                           expect=["/gone", "/down"])
        self.assertEqual(found.could_not_check, 1)
        self.assertIn('404; linked from 1 page: https://www.example.com/ ("Offer")', found.items[0]["detail"])
        self.quiet("broken-internal-links", make_page("/a"))

    def test_server_errors(self):
        self.fires("server-errors", make_page("/a", 503), make_page("/b", 429), make_page("/c", 404), expect=["/a", "/b"])
        self.quiet("server-errors", make_page("/c", 404))

    def test_links_to_redirects(self):
        found = self.fires("links-to-redirects", make_page("/old", 301, redirect_to="/new"), make_page("/new"),
                           home=make_page("/", links=[link("/old", count=3)]), expect=["/old"])
        self.assertEqual(found.facts, ["links in all: 3"])
        self.quiet("links-to-redirects", make_page("/old", 301, redirect_to="/new"), make_page("/new"),
                   home=make_page("/", links=[link("/new")]))

    def test_redirect_chains(self):
        def records(in_sitemap):
            return [make_page("/r0", 301, redirect_to="/r1", in_sitemap=in_sitemap, found_in=("redirect",)),
                    make_page("/r1", 301, redirect_to="/end", in_sitemap=False, found_in=("redirect",)), make_page("/end")]
        self.fires("redirect-chains", *records(False), home=make_page("/", links=[link("/r0")]), expect=["/r0"])
        self.fires("redirect-chains", *records(True), home=make_page("/"), expect=["/r0"])
        self.quiet("redirect-chains", *records(False), home=make_page("/"))
        self.quiet("redirect-chains", make_page("/r1", 301, redirect_to="/end"), make_page("/end"))

    def test_redirect_broken(self):
        chain, home = FactsTest().chain, make_page("/", links=[link("/r0")])
        self.fires("redirect-broken", *chain(1, last=404), home=home, expect=["/r0"])
        self.fires("redirect-broken", *chain(3, last=404), home=home, expect=["/r0"])
        self.fires("redirect-broken", *chain(11), home=home, expect=["/r0"])
        self.quiet("redirect-broken", *chain(10), home=home)
        self.fires("redirect-broken", make_page("/a", 301, redirect_to="/a"), expect=["/a"])
        away = self.quiet("redirect-broken", make_page("/a", 301, redirect_to="https://other.example/"))
        self.assertEqual(away.could_not_check, 1)

    def test_a_hop_is_listed_only_when_something_else_leads_to_it(self):
        def loop(how, in_sitemap=False):
            return [make_page("/a", 301, redirect_to="/b", in_sitemap=False),
                    make_page("/b", 301, redirect_to="/a", in_sitemap=in_sitemap, found_in=how)]
        home = make_page("/", links=[link("/a")])
        self.fires("redirect-broken", *loop(("redirect",)), home=home, expect=["/a"])
        for how in ("link", "sitemap", "canonical", "hreflang", "start", "meta_refresh"):
            self.fires("redirect-broken", *loop(("redirect", how)), home=home, expect=["/a", "/b"])
        self.fires("redirect-broken", *loop(("redirect",), True), home=home, expect=["/a", "/b"])
        site = facts(*loop(("redirect",)), home=home)
        self.assertEqual(len(list(ta.redirect_rows(site))), 2)      # redirects.csv keeps every hop

    def test_redirect_temporary(self):
        for status in (302, 303, 307):
            self.fires("redirect-temporary", make_page("/a", status, redirect_to="/b"), make_page("/b"), expect=["/a"])
        for status in (301, 308):
            self.quiet("redirect-temporary", make_page("/a", status, redirect_to="/b"), make_page("/b"))

    def test_meta_refresh(self):
        self.fires("meta-refresh", make_page("/a", meta_refresh={"seconds": 0, "url": HOST + "/b"}), expect=["/a"])
        both = [make_page(f"/{n}", meta_refresh={"seconds": n, "url": HOST + "/b"}) for n in (0, 5)]
        found = self.fires("meta-refresh", *both, make_page("/b", found_in=("meta_refresh",)), home=make_page("/"),
                           expect=["/0", "/5"])
        self.assertIn("after 0 seconds to https://www.example.com/b", found.items[0]["detail"])
        self.assertNotIn("/b", paths(self.fires("orphan-pages", *both, make_page("/b"), home=make_page("/"))))
        self.quiet("meta-refresh", make_page("/a", meta_refresh={"seconds": 60, "url": HOST + "/a"}))
        self.quiet("meta-refresh", make_page("/a", meta_refresh={"seconds": 60, "url": None}))

    def test_broken_assets(self):
        home = make_page("/", images=[{"url": "/no.png"}])
        assets = [asset("/no.png", status=404), asset("/ok.png"), asset("/busy.png", status=429),
                  asset("/later.png", checked=False), asset("/down.js", "script", status=0, error="timeout")]
        found = self.fires("broken-assets", home=home, assets=assets, expect=["/no.png", "/down.js"])
        self.assertEqual(found.could_not_check, 2)
        self.assertEqual(found.items[0]["page"], ROOT)
        self.quiet("broken-assets", assets=[asset("/ok.png")])
        self.not_run("broken-assets", assets=assets, settings={"assets": False})
        self.not_run("broken-assets")

    def test_broken_external_links(self):
        there = "https://other.example/"
        home = make_page("/", links=[link(there + "404")])
        targets = [outside(there + str(s), s) for s in (200, 301, 401, 403, 404, 405, 410, 429, 500)]
        targets += [outside(there + "dns", 0, "dns"), outside(there + "slow", 0, "timeout")]
        found = self.fires("broken-external-links", home=home, external=targets,
                           expect=[there + p for p in ("404", "410", "500", "dns")])
        self.assertEqual(found.could_not_check, 5)
        self.quiet("broken-external-links", external=targets[:2])
        self.assertIn("--check-external", self.not_run("broken-external-links", external=[outside(there, checked=False)]))

    def test_mixed_content_and_http_links(self):
        self.fires("mixed-content", make_page("/a", mixed_content=[{"tag": "img", "url": "http://x.example/i.png"}]),
                   expect=["/a"])
        self.quiet("mixed-content", make_page("/a"))
        plain = "http://www.example.com/a"
        self.fires("http-links", home=make_page("/", links=[link(plain)]), expect=[plain])
        self.quiet("http-links", make_page("/a"))
        plain_home = make_page("http://www.example.com/", headers={})
        for name in ("http-links", "mixed-content", "canonical-to-http", "hsts-missing"):
            self.assertEqual(self.not_run(name, home=plain_home), "the site itself runs on http")
        # A few https pages on such a site are still looked at.
        self.fires("hsts-missing", make_page("/a", headers={}), home=plain_home, expect=["/a"])

    def test_empty_anchor_and_nofollow(self):
        home = make_page("/", links=[link("/a", ""), link("/b", "", image=True), link("/c", rel=["nofollow"])])
        found = self.fires("empty-anchor-links", home=home, expect=["/a", "/b"])
        self.assertIn("image without alt", found.items[1]["detail"])
        self.assertIn("on 1 page: https://www.example.com/", found.items[0]["detail"])
        many = [make_page(f"/p{i}", links=[link("/a", "")]) for i in range(5)]
        detail = self.fires("empty-anchor-links", *many, home=make_page("/"), expect=["/a"]).items[0]["detail"]
        self.assertEqual(detail.count(HOST), 3)
        self.assertTrue(detail.endswith(" and 2 more"), detail)
        self.fires("nofollow-internal", home=home, expect=["/c"])
        self.quiet("empty-anchor-links", make_page("/a"))
        self.quiet("nofollow-internal", make_page("/a"))


class IndexingTest(Base):
    def test_noindex(self):
        listed, unlisted = make_page("/a", robots=["noindex"]), make_page("/b", x_robots="noindex", in_sitemap=False)
        self.fires("noindex-in-sitemap", listed, unlisted, expect=["/a"])
        self.fires("noindex-pages", listed, unlisted, expect=["/a", "/b"])
        self.quiet("noindex-in-sitemap", unlisted)
        self.quiet("noindex-pages", make_page("/a"))
        self.fires("noindex-blocked", make_page("/a", robots=["noindex"], googlebot=False), expect=["/a"])
        self.quiet("noindex-blocked", listed)
        skipped = [("/x", "robots", False), ("/y", "robots", True), ("/z", "limit", True)]
        reason = self.not_run("noindex-blocked", listed, not_fetched=skipped)
        self.assertIn("did not read 2 addresses, so a noindex there cannot be seen", reason)
        self.quiet("noindex-blocked", listed, not_fetched=skipped[2:])
        found = self.fires("noindex-blocked", make_page("/a", robots=["noindex"], googlebot=False), not_fetched=skipped)
        self.assertEqual(found.could_not_check, 2)

    def test_robots_meta(self):
        self.fires("robots-meta-conflict", make_page("/a", robots=["index", "follow"], x_robots="noindex"), expect=["/a"])
        self.fires("robots-meta-conflict", make_page("/a", robots=["all"], googlebot_rules=["nofollow"]))
        self.quiet("robots-meta-conflict", make_page("/a", robots=["noindex", "follow"]))
        self.quiet("robots-meta-conflict", make_page("/a", robots=["noindex"], googlebot_rules=["nosnippet"]))
        found = self.fires("robots-meta-unused", make_page("/a", robots=["index", "noarchive", "noodp"]), expect=["/a"])
        self.assertEqual(found.items[0]["detail"], "noarchive, noodp")
        self.quiet("robots-meta-unused", make_page("/a", robots=[
            "index", "follow", "all", "max-snippet:-1", "max-image-preview: large", "unavailable_after: friday",
            "25 jun 2027 15:00:00 pst"]))

    def test_canonical_form(self):
        self.fires("canonical-missing", make_page("/a", canonical=None), expect=["/a"])
        self.quiet("canonical-missing", make_page("/a", canonical=None, header_canonical="/a"))
        self.quiet("canonical-missing", make_page("/a", canonical=None, robots=["noindex"]))
        self.fires("canonical-multiple", make_page("/a", canonical=[HOST + "/a", HOST + "/b"]), expect=["/a"])
        self.fires("canonical-multiple", make_page("/a", header_canonical="/b"), expect=["/a"])
        self.quiet("canonical-multiple", make_page("/a", canonical=[HOST + "/a", "/a"], header_canonical="/a"))
        body = {"href_raw": HOST + "/a", "url": HOST + "/a", "in_head": False}
        self.fires("canonical-outside-head", make_page("/a", canonical=[body]), expect=["/a"])
        self.quiet("canonical-outside-head", make_page("/a"))
        for raw in ("/a", "a", "//www.example.com/a"):
            self.fires("canonical-relative", make_page("/a", canonical=raw), expect=["/a"])
        self.quiet("canonical-relative", make_page("/a"))
        self.fires("canonical-fragment", make_page("/a", canonical=HOST + "/a#x"), expect=["/a"])
        self.quiet("canonical-fragment", make_page("/a"))

    def test_canonical_broken(self):
        targets = [make_page("/b", 404), make_page("/b", 301, redirect_to="/c"), make_page("/b", 500),
                   make_page("/b", robots=["noindex"]), make_page("/b", googlebot=False)]
        for target in targets:
            self.fires("canonical-broken", make_page("/a", canonical=HOST + "/b"), target, expect=["/a"])
        self.quiet("canonical-broken", make_page("/a", canonical=HOST + "/b"), make_page("/b"))
        found = self.quiet("canonical-broken", make_page("/a", canonical=HOST + "/b"))
        self.assertEqual(found.could_not_check, 1)
        self.assertEqual(self.quiet("canonical-broken", make_page("/a", canonical="https://o.example/")).could_not_check, 0)

    def test_canonical_targets(self):
        a = make_page("/a", canonical=HOST + "/b")
        self.fires("canonical-chain", a, make_page("/b", canonical=HOST + "/c"), expect=["/a"])
        self.quiet("canonical-chain", a, make_page("/b"))
        self.fires("canonical-to-http", make_page("/a", canonical="http://www.example.com/a"), expect=["/a"])
        self.quiet("canonical-to-http", a)
        self.fires("canonical-other-host", make_page("/a", canonical="https://other.example/a"), expect=["/a"])
        self.quiet("canonical-other-host", a)
        self.fires("canonicalised-in-sitemap", a, expect=["/a"])
        self.quiet("canonicalised-in-sitemap", make_page("/a", canonical=HOST + "/b", in_sitemap=False))

    def test_many_to_one_needs_five_pages_with_other_text(self):
        def wrong(n):
            return [make_page(f"/w{i}", canonical=ROOT) for i in range(n)]
        self.quiet("canonical-many-to-one", *wrong(4))
        self.assertEqual(len(self.fires("canonical-many-to-one", *wrong(5)).items), 5)
        # 24 of 123 HTML pages. The size of the site plays no part.
        found = self.fires("canonical-many-to-one", *wrong(24), *[make_page(f"/p{i}") for i in range(98)])
        self.assertEqual(found.facts, [f"{ROOT}: named by 24 pages"])

        def copies(n, target):
            return [make_page(f"/w{i}", canonical=HOST + "/t", text="same") for i in range(n)] + target
        same = [make_page("/t", text="same")]
        self.quiet("canonical-many-to-one", *copies(9, same))
        self.quiet("canonical-many-to-one", *copies(9, same), make_page("/x", canonical=HOST + "/t"))
        for target in ([], [make_page("/t", 404)], [make_page("/t", 301, redirect_to="/")]):    # no page to be a copy of
            self.assertEqual(len(self.fires("canonical-many-to-one", *copies(5, target)).items), 5)
        self.quiet("canonical-many-to-one", *[make_page(f"/shop?sort={i}", canonical=HOST + "/shop") for i in range(9)])

    def test_every_page_with_another_canonical_is_listed(self):
        records = [make_page("/copy", canonical=HOST + "/t", text="same"), make_page("/own", canonical=HOST + "/t"),
                   make_page("/s?sort=1", canonical=HOST + "/gone"), make_page("/away", canonical="https://o.example/"),
                   make_page("/t", text="same"), make_page("/hidden", 404)]
        found = self.fires("canonical-elsewhere", *records, expect=["/copy", "/own", "/s?sort=1"])
        details = {i["url"].replace(HOST, ""): i["detail"] for i in found.items}
        self.assertEqual(details["/copy"], "canonical https://www.example.com/t; same text as the target")
        self.assertTrue(details["/own"].endswith("; its own text"))
        self.assertIn("no page to compare", details["/s?sort=1"])
        self.quiet("canonical-elsewhere", make_page("/a"), make_page("/b", canonical=None))
        self.assertIn("Decide first which", TABLE["canonicalised-in-sitemap"].fix)

    def test_a_target_with_an_immediate_refresh_is_broken(self):
        def target(seconds):
            return make_page("/t", meta_refresh={"seconds": seconds, "url": HOST + "/new"})
        naming = make_page("/a", canonical=HOST + "/t")
        found = self.fires("canonical-broken", naming, target(0), expect=["/a"])
        self.assertIn("redirects at once by meta refresh to https://www.example.com/new", found.items[0]["detail"])
        self.quiet("canonical-broken", naming, target(5))
        naming = make_page("/a", hreflang=[("en", HOST + "/a"), ("de", HOST + "/t")])
        self.fires("hreflang-broken-target", naming, target(0), expect=["/t"])
        self.quiet("hreflang-broken-target", naming, target(5))

    def test_duplicates(self):
        def pair(words, **kw):
            return make_page("/a", words=words, text="same", **kw), make_page("/b", words=words, text="same")
        found = self.fires("duplicate-pages", *pair(50), expect=["/a", "/b"])
        self.assertEqual(ta.count_of(found.items), 1)
        self.quiet("duplicate-pages", *pair(49))
        self.quiet("duplicate-pages", *pair(50, robots=["noindex"]))
        self.quiet("duplicate-main-content", *pair(50))         # already counted as fully the same

        def main_pair(words):
            return [make_page(p, words=words, text=p, main_text="same") for p in ("/a", "/b")]
        self.fires("duplicate-main-content", *main_pair(50), expect=["/a", "/b"])
        self.quiet("duplicate-main-content", *main_pair(49))

    def test_url_variants(self):
        for other in ("/Shop/a", "/shop/a/", "/shop/a/index.html", "/shop/a/index.php"):
            self.fires("url-variants", make_page("/shop/a"), make_page(other), expect=["/shop/a", other])
        self.quiet("url-variants", make_page("/shop/a"), make_page("/shop/b"), make_page("/shop/a?x=1"))
        for one in self.fires("url-variants", make_page("/a"), make_page("/A"), make_page("/a/")).items:
            others = one["detail"].replace("also at ", "").split(", ")
            self.assertEqual({one["url"], *others}, {HOST + "/a", HOST + "/A", HOST + "/a/"})
            self.assertEqual(len(others), 2)

    def test_parameter_urls(self):
        found = self.fires("parameter-urls", make_page("/s?sort=1&size=2"), make_page("/s?sort=2"),
                           not_fetched=[("/s?sort=3", "query_variants_limit", True)])
        self.assertEqual(found.facts[0], "parameter sort: 2 URLs")
        self.assertIn("limit of query strings for https://www.example.com/s", found.facts[-1])
        self.quiet("parameter-urls", make_page("/s"))

    def test_orphans(self):
        alone = make_page("/alone", found_in=("sitemap",), depth=None)
        found = self.fires("orphan-pages", alone, home=make_page("/"), expect=["/alone"])
        self.assertEqual(found.facts, [])
        self.assertTrue(self.fires("orphan-pages", alone, home=make_page("/"), limit_reached=True).facts)
        self.quiet("orphan-pages", alone)
        self.quiet("orphan-pages", make_page("/old", 301, redirect_to="/alone"), alone,
                   home=make_page("/", links=[link("/old")]))

    def test_deep_and_http_pages(self):
        found = self.fires("deep-pages", make_page("/a", depth=4), make_page("/b", depth=3), expect=["/a"])
        self.assertEqual(found.facts, ["4 clicks: 1 page"])
        calendar = [make_page(f"/m{depth}", depth=depth) for depth in range(1, 32)]
        self.assertEqual(self.fires("deep-pages", *calendar).facts,
                         [f"{n} clicks: 1 page" for n in range(4, 9)] + ["9 clicks or more: 23 pages, the deepest at 31"])
        self.quiet("deep-pages", make_page("/a", depth=3), make_page("/b", depth=None))
        self.fires("http-pages", make_page("http://www.example.com/a"), expect=["http://www.example.com/a"])
        self.quiet("http-pages", make_page("/a"))
        self.not_run("http-pages", home=make_page("http://www.example.com/"))


class SitemapsTest(Base):
    def test_none(self):
        miss = sitemap_file(type="not_found", status=404, error="status 404", listed_in="default location", url_count=0)
        found = self.fires("sitemap-none", files=[miss], entries=[])
        self.assertEqual(found.level, "note")
        pages = [make_page(f"/p{i}", in_sitemap=False) for i in range(500)]
        self.assertEqual(self.fires("sitemap-none", *pages[:499], files=[miss], entries=[]).level, "note")
        self.assertEqual(self.fires("sitemap-none", *pages, files=[miss], entries=[]).level, "improve")
        html = {**miss, "type": "error", "status": 200, "error": "not a sitemap: the first element is <html>"}
        self.fires("sitemap-none", files=[html], entries=[])
        self.quiet("sitemap-none")
        self.not_run("sitemap-none", files=[], entries=[])
        for name in ("sitemap-not-in-robots", "sitemap-errors", "sitemap-bad-urls", "sitemap-non-200",
                     "sitemap-missing-pages", "sitemap-lastmod"):
            self.not_run(name, files=[miss], entries=[])

    def test_files(self):
        self.fires("sitemap-not-in-robots", files=[sitemap_file(listed_in="default location")])
        self.quiet("sitemap-not-in-robots")
        size = sitecrawl.MAX_SITEMAP_BYTES
        for bad in (dict(type="not_found", status=404, error="status 404"), dict(error="the XML could not be read: x"),
                    dict(type="index", error="an index listed inside another index, so it was not followed"),
                    dict(url_count=50_001), dict(size_bytes=size + 1)):
            self.fires("sitemap-errors", files=[sitemap_file(**bad)])
        self.quiet("sitemap-errors", files=[sitemap_file(url_count=50_000, size_bytes=size)])
        blocked = self.quiet("sitemap-errors", files=[sitemap_file(type="error", error="blocked by robots.txt")])
        self.assertEqual(blocked.could_not_check, 1)

    def test_entries(self):
        self.fires("sitemap-bad-urls", entries=[entry("/a"), entry("https://o.example/"), entry(ROOT), entry(""),
                                                entry("http://www.example.com/a")],
                   expect=["/a", "https://o.example/", "(empty)", "http://www.example.com/a"])
        self.quiet("sitemap-bad-urls")
        found = self.fires("sitemap-non-200", make_page("/a", 404), make_page("/b", 301, redirect_to="/c"), make_page("/c"),
                           entries=[entry(HOST + p) for p in ("/a", "/b", "/c", "/d")], expect=["/a", "/b"])
        self.assertEqual(found.could_not_check, 1)
        self.quiet("sitemap-non-200", make_page("/c"))
        found = self.fires("sitemap-missing-pages", make_page("/a", in_sitemap=False), expect=["/a"])
        self.assertEqual(found.facts, ["50% of the pages without a query string that can be indexed"])
        self.fires("sitemap-missing-pages", make_page("/a", in_sitemap=False), make_page("/a?sort=1", in_sitemap=False),
                   expect=["/a"])
        self.quiet("sitemap-missing-pages", make_page("/a?sort=1", in_sitemap=False))
        self.assertIn("parameter-urls", TABLE["sitemap-missing-pages"].threshold)
        self.quiet("sitemap-missing-pages", make_page("/a"))

    def test_lastmod(self):
        good = ("2026", "2026-12", "2026-12-26", "2026-12-20T10:00Z", "2026-12-20T10:00:00.5+01:00")
        for value in good:
            self.assertIsNone(ta.lastmod_fault(value, TODAY), value)
        bad = {"2026-12-27": "future", "26.12.2026": "W3C", "2026-13-01": "W3C", "2026-12-20T10:00": "zone",
               "2026-12-20T25:00Z": "W3C", "yesterday": "W3C"}
        for value, word in bad.items():
            self.assertIn(word, ta.lastmod_fault(value, TODAY), value)
            self.fires("sitemap-lastmod", entries=[entry(ROOT, value)])
        self.fires("sitemap-lastmod", entries=[entry(ROOT, None)])

        def stamped(n):
            return [entry(f"{HOST}/{i}", "2026-01-01") for i in range(n)]
        self.assertEqual(len(self.fires("sitemap-lastmod", entries=stamped(10)).items), 1)
        self.quiet("sitemap-lastmod", entries=stamped(9))


class TagsTest(Base):
    def test_titles(self):
        self.fires("title-missing", make_page("/a", title=None), make_page("/b", titles=[""], title=None), expect=["/a", "/b"])
        self.quiet("title-missing", make_page("/a"), make_page("/b", title=None, robots=["noindex"]))
        self.fires("title-duplicate", make_page("/a", title="Our  Shop today"), make_page("/b", title="our shop TODAY"),
                   expect=["/a", "/b"])
        self.quiet("title-duplicate", make_page("/a", title=None), make_page("/b", title=None))
        self.fires("title-multiple", make_page("/a", titles=["x", "y"]), make_page("/b", title_in_head=False),
                   expect=["/a", "/b"])
        self.quiet("title-multiple", make_page("/a"), make_page("/b", title=None, title_in_head=False))
        self.fires("title-length", make_page("/a", title="x" * 14), expect=["/a"])
        self.quiet("title-length", make_page("/a", title="x" * 15), make_page("/b", title="y" * 60))
        long = make_page("/a")
        long["page"]["title"] = "x" * 61
        self.assertEqual(self.fires("title-length", long).facts[0], "over 60 characters: 1")

    def test_descriptions(self):
        def page(text, url="/a"):
            return make_page(url, meta_description=text)
        self.fires("description-missing", page(None), page("", "/b"), expect=["/a", "/b"])
        self.quiet("description-missing", make_page("/a"))
        self.fires("description-duplicate", page("Same words"), page("same  words", "/b"), expect=["/a", "/b"])
        self.quiet("description-duplicate", page(None), page(None, "/b"))
        for length, bad in ((49, True), (50, False), (160, False), (161, True)):
            (self.fires if bad else self.quiet)("description-length", page("x" * length))

    def test_headings_and_page_tags(self):
        self.fires("h1-missing", make_page("/a", h1=[]), make_page("/b", h1=[""]), expect=["/a", "/b"])
        self.quiet("h1-missing", make_page("/a"))
        self.fires("h1-multiple", make_page("/a", h1=["x", "y"]), expect=["/a"])
        self.quiet("h1-multiple", make_page("/a"))
        self.fires("lang-missing", make_page("/a", lang=None), expect=["/a"])
        self.quiet("lang-missing", make_page("/a"))
        self.fires("viewport-missing", make_page("/a", viewport=None), expect=["/a"])
        self.quiet("viewport-missing", make_page("/a"))
        self.fires("open-graph-missing", make_page("/a", open_graph={"og:title": "t"}), expect=["/a"])
        self.quiet("open-graph-missing", make_page("/a"))

    def test_images(self):
        found = self.fires("images-no-alt", make_page("/a", images=[{"alt": None}, {"alt": ""}]), expect=["/a"])
        self.assertEqual(found.items[0]["detail"], "1 of 2 images")
        self.quiet("images-no-alt", make_page("/a", images=[{"alt": ""}]))
        self.fires("images-no-dimensions", make_page("/a", images=[{"sized": False}]), expect=["/a"])
        self.quiet("images-no-dimensions", make_page("/a", images=[{}]))

    def test_words_structured_data_and_size(self):
        self.fires("thin-pages", make_page("/a", words=99), expect=["/a"])
        self.quiet("thin-pages", make_page("/a", words=100))
        self.fires("structured-data-invalid", make_page("/a", json_ld=[{"ok": False, "types": [], "error": "x"}]),
                   expect=["/a"])
        self.quiet("structured-data-invalid", make_page("/a", json_ld=[{"ok": True, "types": ["Product"], "error": None}]))
        limit = 2 * 1024 * 1024
        self.fires("html-too-big", make_page("/a", size=limit + 1), expect=["/a"])
        self.fires("html-too-big", make_page("/a", truncated=True), expect=["/a"])
        self.quiet("html-too-big", make_page("/a", size=limit))

    def test_url_form(self):
        at_limit = "/" + "x" * (115 - len(ROOT))
        found = self.fires("url-form", make_page("/Big"), make_page("/a_b"), make_page(at_limit + "x"),
                           expect=["/Big", "/a_b", at_limit + "x"])
        self.assertIn("underscores: 1 URL", found.facts)
        self.quiet("url-form", make_page(at_limit), make_page("/caf%C3%A9"))

    def test_structured_data_types_are_facts(self):
        types = ta.structured_data_types(facts(
            make_page("/a", json_ld=[{"ok": True, "types": ["Product"], "error": None}]),
            make_page("/b", json_ld=[{"ok": True, "types": ["Product"], "error": None}] * 2,
                      microdata_types=["https://schema.org/Offer"])))
        self.assertEqual(types[0], {"type": "Product", "format": "JSON-LD", "pages": 2})
        self.assertEqual(types[1]["format"], "microdata")


class InternationalTest(Base):
    EN, DE = HOST + "/en", HOST + "/de"

    def pair(self, en=None, de=None, **kw):
        both = [("en", self.EN), ("de", self.DE), ("x-default", self.EN)]
        return (make_page("/en", hreflang=both if en is None else en, **kw),
                make_page("/de", hreflang=both if de is None else de))

    def test_values(self):
        for value in ("en", "en-GB", "EN-gb", "zh-Hant", "zh-Hans-US", "x-default", "X-Default", "be", "pt-br"):
            self.assertIsNone(ta.hreflang_fault(value), value)
        for value, word in {"en-UK": "GB", "es-419": "form", "GB": "region", "iw": "use he", "xx": "not in the ISO lists",
                            "en_GB": "en-GB", "": "empty", "en-EU": "reserved", "en-UN": "reserved", "en-XX": "2026-12-19",
                            "eng": "not in the ISO lists", "bh": "out of use", "en-GB-Latn": "form",
                            "UK-en": None}.items():
            fault = ta.hreflang_fault(value)
            if word:
                self.assertIn(word, fault or "", value)
        self.assertIn("EN", ta.hreflang_fault("uk-en"))      # uk is Ukrainian, and EN is no region

    def test_a_good_pair(self):
        for one in ta.CHECKS:
            if one.group == "international":
                self.quiet(one.id, *self.pair())

    def test_not_used(self):
        for one in ta.CHECKS:
            if one.group == "international":
                self.assertIn("does not use hreflang", self.not_run(one.id, make_page("/a")))

    def test_faults_on_one_page(self):
        en, de = ("en", self.EN), ("de", self.DE)
        self.fires("hreflang-invalid-code", *self.pair(en=[en, ("en-uk", self.DE)]), expect=["/en"])
        self.fires("hreflang-no-self", *self.pair(en=[de]), expect=["/en"])
        found = self.fires("hreflang-no-return", *self.pair(de=[de]), expect=["/de"])
        self.assertIn("1 page that names it", found.items[0]["detail"])
        self.fires("hreflang-relative", *self.pair(en=[en, ("de", "/de")]), expect=["/en"])
        self.fires("hreflang-relative", *self.pair(en=[en, ("de", "//www.example.com/de")]), expect=["/en"])
        self.fires("hreflang-duplicate-code", *self.pair(en=[en, de, ("en", self.DE)]), expect=["/en"])
        found = self.fires("hreflang-no-x-default", *self.pair(en=[en, de], de=[en, de]), expect=["/en", "/de"])
        self.assertEqual(ta.count_of(found.items), 1)

    def test_targets(self):
        en = [("en", self.EN), ("de", self.DE)]
        source = make_page("/en", hreflang=en)
        self.assertEqual(self.quiet("hreflang-no-return", source).could_not_check, 1)
        self.assertEqual(self.quiet("hreflang-broken-target", source).could_not_check, 1)
        for target in (make_page("/de", 404), make_page("/de", 301, redirect_to="/en"), make_page("/de", 500),
                       make_page("/de", robots=["noindex"]), make_page("/de", canonical=self.EN)):
            self.fires("hreflang-broken-target", source, target, expect=["/de"])
        self.quiet("hreflang-no-return", source, make_page("/de", 404))

    def test_methods_are_read_together(self):
        both = [("en", self.EN), ("de", self.DE)]
        en = make_page("/en", hreflang=both)
        de = make_page("/de", header_hreflang=both)
        found = self.fires("hreflang-mixed-methods", en, de)
        self.assertEqual(ta.count_of(found.items), 2)
        self.assertEqual(ta.counted(2, TABLE["hreflang-mixed-methods"].unit), "2 methods")
        self.quiet("hreflang-no-return", en, de)
        listed = [entry(self.EN, alternates=both), entry(self.DE, alternates=both)]
        self.quiet("hreflang-mixed-methods", make_page("/en"), make_page("/de"), entries=listed)
        self.quiet("hreflang-no-return", make_page("/en"), make_page("/de"), entries=listed)


def speed_result(url=ROOT, strategy="mobile", score=0.95, field=None, origin=None, fallback=False):
    def experience(metrics):
        return {"id": url, "overall_category": None, "origin_fallback": fallback, "metrics": {
            name: {"percentile": p, "category": c} for name, (p, c) in (metrics or {}).items()}}
    result = pagespeed.parse_response({"lighthouseResult": {"categories": {"performance": {"score": score}}}})
    return {"url": url, "strategy": strategy, **result, "field": experience(field), "origin": experience(origin)}


def speed_data(*results):
    return {"tool": ta.TOOL, "tested_on": "2026-12-21", "pages": [], "results": list(results), "errors": [], "stopped": None,
            "has_field_data": any(pagespeed.has_field_data(r) for r in results)}


class SpeedTest(Base):
    LCP = "LARGEST_CONTENTFUL_PAINT_MS"

    def test_slow_response(self):
        found = self.fires("slow-response", make_page("/a", ttfb=801), make_page("/b", ttfb=800),
                           make_page("/c", ttfb=1801), make_page("/d", ttfb=1800), expect=["/a", "/c", "/d"])
        self.assertEqual(found.facts, ["over 1800 ms: 1 page", "median of all pages: 801 ms",
                                       "90th percentile of all pages: 1801 ms"])
        self.quiet("slow-response", make_page("/b", ttfb=800))

    def test_no_compression(self):
        found = self.fires("no-compression", make_page("/a", encoding="", size=1024), make_page("/b", encoding="", size=1023),
                           make_page("/c", encoding="br"), assets=[
                               asset("/s.css", "stylesheet", encoding="", size=1024), asset("/i.png", encoding=""),
                               asset("/t.js", "script", encoding="", size=1023),
                               asset("/u.js", "script", encoding="", size=None)], expect=["/a", "/s.css"])
        self.assertEqual(found.could_not_check, 1)
        self.quiet("no-compression", make_page("/a"))

    def test_large_files(self):
        images = [asset("/a.png", size=200_000), asset("/b.png", size=200_001), asset("/c.png", size=900_000),
                  asset("/d.png", size=None)]
        found = run_check("large-images", assets=images)
        self.assertEqual(paths(found), ["/c.png", "/b.png"])
        self.assertEqual(found.could_not_check, 1)
        self.quiet("large-images", assets=images[:1])
        self.fires("large-scripts-styles", assets=[asset("/a.js", "script", size=300_001)])
        self.quiet("large-scripts-styles", assets=[asset("/a.js", "script", size=300_000)])
        self.not_run("large-scripts-styles", assets=images)

    def test_headers(self):
        self.fires("no-cache-headers", assets=[asset("/a.png", cache="")], expect=["/a.png"])
        self.quiet("no-cache-headers", assets=[asset("/a.png")])
        self.fires("hsts-missing", make_page("/a", headers={}), expect=["/a"])
        self.quiet("hsts-missing", make_page("/a"), make_page("http://www.example.com/b", headers={}))

    def test_field_data(self):
        page = {self.LCP: (4100, "SLOW"), "INTERACTION_TO_NEXT_PAINT": (150, "FAST"), "OTHER_METRIC": (1, "SLOW")}
        found = self.fires("cwv-field-not-good", speed=speed_data(speed_result(field=page)), expect=["/"])
        self.assertEqual(found.items[0]["detail"], "this page: LCP 4100 ms (SLOW, mobile)")
        whole = self.fires("cwv-field-not-good", speed=speed_data(speed_result(field=page, fallback=True)))
        self.assertIn("the whole site: LCP 4100 ms", whole.items[0]["detail"])
        self.assertEqual(whole.items[0]["page"], "")
        self.assertEqual(len(self.fires("cwv-field-not-good", speed=speed_data(speed_result(field=page, origin=page))).items),
                         2)
        shift = {"CUMULATIVE_LAYOUT_SHIFT_SCORE": (12, "AVERAGE"), "INTERACTION_TO_NEXT_PAINT": (300, "AVERAGE")}
        detail = self.fires("cwv-field-not-good", speed=speed_data(speed_result(field=shift))).items[0]["detail"]
        self.assertIn("CLS 12 as sent (AVERAGE, mobile)", detail)
        self.assertIn("INP 300 ms (AVERAGE, mobile)", detail)
        self.quiet("cwv-field-not-good", speed=speed_data(speed_result(field={self.LCP: (2000, "FAST")})))
        self.assertIn("no real-user figures", self.not_run("cwv-field-not-good", speed=speed_data(speed_result())))

    def test_lab_score(self):
        data = speed_data(speed_result(score=0.49), speed_result(HOST + "/a", score=0.5), speed_result(HOST + "/b", score=None),
                          speed_result(HOST + "/c", score=0.9))
        found = self.fires("lab-performance-poor", speed=data, expect=["/"])
        self.assertEqual(found.facts, ["needs improvement: https://www.example.com/a 50 (mobile)"])
        self.assertEqual(found.could_not_check, 1)
        self.quiet("lab-performance-poor", speed=speed_data(speed_result(score=0.5)))

    def test_without_a_speed_test(self):
        for name in ("cwv-field-not-good", "lab-performance-poor"):
            self.assertEqual(self.not_run(name), "no speed test was run; see the speed step")


class Folder(Base):
    """A temporary run folder, and a way to run the script that keeps its output."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.top = holder.name
        self.out = self.folder("run")

    def folder(self, name):
        path = os.path.join(self.top, name)
        os.makedirs(path, exist_ok=True)
        return path

    def main(self, *argv, **kw):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ta.main([*argv, "--today", TODAY.isoformat()], **kw)
        return code, out.getvalue(), err.getvalue()

    def put(self, crawl, folder=None):
        ta.save_json(os.path.join(folder or self.out, "01_crawl.json"), crawl)

    def checks(self, crawl=None, *argv, folder=None):
        if crawl:
            self.put(crawl, folder)
        code, out, err = self.main("checks", "--out", folder or self.out, *argv)
        self.assertEqual((code, err), (0, ""))
        return self.data(folder=folder), out

    def data(self, name="03_findings.json", folder=None):
        with open(os.path.join(folder or self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return f.read()

    def rows(self, name):
        return list(csv.DictReader(io.StringIO(self.text(name))))

    def write(self, name, text):
        path = os.path.join(self.top, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def refused(self, words, *argv, **kw):
        code, out, err = self.main(*argv, **kw)
        self.assertEqual(code, 2, out)
        self.assertIn(words, err)
        self.assertNotIn("Traceback", err)
        return err


def sample_crawl():
    """A small shop with a broken link, two noindex pages, a redirect and an unlinked page."""
    home = make_page("/", links=[link("/shop/a"), link("/gone", "Offer"), link("/cart"), link("/old"), link("/thanks")],
                     depth=0, found_in=("start",), images=[{"url": "/i.png"}],
                     hreflang=[("en", ROOT), ("de", HOST + "/de")])
    return make_crawl(make_page("/shop/a", links=[link("/gone", "More")]), make_page("/gone", 404, in_sitemap=False),
                      make_page("/cart", robots=["noindex"], in_sitemap=False),
                      make_page("/thanks", robots=["noindex"], in_sitemap=False),
                      make_page("/old", 301, redirect_to="/shop/a", in_sitemap=False), home=home,
                      assets=[asset("/i.png", status=404)], not_fetched=[("/private", "robots", True)])


GSC = ("Top pages,Clicks,Impressions,CTR,Position\n"
       "https://www.example.com/shop/a,50,900,5%,3\nhttp://example.com/old,7,100,7%,5\n"
       "https://www.example.com/lost,30,400,7%,6\nhttps://www.example.com/private,4,40,10%,6\n")


class ChecksStepTest(Folder):
    def test_every_file_is_written_and_can_be_read_back(self):
        data, out = self.checks(sample_crawl(), "--gsc", self.write("Pages.csv", GSC))
        for name in ("03_findings.json", "03_findings.md", "issue-urls.csv", "indexability.csv", "redirects.csv",
                     "broken-links.csv", "hreflang.csv", "03_plan.template.json"):
            self.assertIn(name, out)
            self.assertTrue(self.text(name))
        self.assertNotIn("changes.csv", os.listdir(self.out))
        self.assertEqual(len(self.rows("indexability.csv")), 6)
        cart = next(r for r in self.rows("indexability.csv") if r["url"].endswith("/cart"))
        self.assertEqual((cart["indexable"], cart["reasons"], cart["meta_robots"], cart["inlinks"]),
                         ("false", "noindex", "noindex", "1"))
        self.assertEqual(self.rows("redirects.csv")[0]["kind"], "ok")
        broken = self.rows("broken-links.csv")
        self.assertEqual(sorted((r["kind"], r["anchor_text"]) for r in broken),
                         [("image", ""), ("page", "More"), ("page", "Offer")])
        self.assertEqual({r["returns"] for r in self.rows("hreflang.csv") if r["code"] == "de"}, {""})
        self.assertEqual(sum(len(f["urls"]) for f in data["findings"]), len(self.rows("issue-urls.csv")))
        for name, columns in (("issue-urls.csv", ta.ISSUE_COLUMNS), ("indexability.csv", ta.INDEX_COLUMNS),
                              ("hreflang.csv", ta.HREFLANG_COLUMNS), ("redirects.csv", ta.REDIRECT_COLUMNS)):
            self.assertEqual(list(self.rows(name)[0]), columns)

    def test_a_finding(self):
        data, _ = self.checks(sample_crawl(), "--gsc", self.write("Pages.csv", GSC))
        found = next(f for f in data["findings"] if f["id"] == "broken-internal-links")
        self.assertEqual((found["count"], found["pages_affected"], found["clicks"], found["impressions"]), (1, 2, 57, 1000))
        self.assertEqual(found["share_of_pages"], 0.5)          # 2 of 4 HTML pages
        self.assertEqual(found["urls"][0]["page"], HOST + "/shop/a")        # the page with clicks comes first
        self.assertEqual(found["sections"], [{"section": "/shop/", "count": 1}, {"section": "/", "count": 1}])
        self.assertEqual(data["health"], {"html_pages": 4, "with_blocker_or_problem": 2, "share_without": 0.5,
                                          "indexable": 2})

    def test_export_join(self):
        data, out = self.checks(sample_crawl(), "--gsc", self.write("Pages.csv", GSC))
        self.assertEqual(data["traffic"][HOST + "/shop/a"]["clicks"], 57)       # the old address is added in
        self.assertEqual([n["url"] for n in data["never_met"]], [HOST + "/lost"])
        self.assertEqual(data["coverage"]["export"]["rows_matched"], 2)
        self.assertIn("2 of 4 rows matched", out)
        self.assertIn("never met", self.text("03_findings.md"))
        self.assertEqual(data["coverage"]["export"]["clicks_total"], 91)
        self.assertIn("4 rows, 2 matched to a crawled page, 91 clicks in all rows.", self.text("03_findings.md"))
        self.assertIn("1 address with clicks was never met", " ".join(self.data("03_plan.template.json")["how_to_fill"]))
        self.checks(sample_crawl())
        self.assertNotIn("never met", " ".join(self.data("03_plan.template.json")["how_to_fill"]))

    def test_export_of_another_site_is_refused(self):
        self.put(sample_crawl())
        path = self.write("Pages.csv", "Page,Clicks\nhttps://other.example/,5\n")
        self.refused("no row is about", "checks", "--out", self.out, "--gsc", path)
        self.assertEqual(os.listdir(self.out), ["01_crawl.json"])

    def test_without_an_export_clicks_are_absent_not_zero(self):
        data, _ = self.checks(sample_crawl())
        self.assertTrue(all("clicks" not in f for f in data["findings"]))
        self.assertIn("clicks are not known", self.text("03_findings.md"))

    def test_report_text(self):
        self.checks(sample_crawl())
        text = self.text("03_findings.md")
        for part in ("## What this rests on", "Documented by Google", "Rule of thumb", "## Passed", "## Not run",
                     "**Those pages were not checked.**", "2 of 4 HTML pages (50%)"):
            self.assertIn(part, text)
        self.assertLess(text.index("## Problems"), text.index("## Good to know"))
        self.assertNotIn("!", text)

    def test_each_group_gives_one_example(self):
        big = [make_page(f"/big{i}", title="Same") for i in range(6)]
        small = [make_page(f"/small{i}", title="Other") for i in range(2)]
        self.put(make_crawl(*big, *small, make_page("/About", title="One"),
                            make_page("/about", title="Two")))
        data, _ = self.checks()
        found = next(f for f in data["findings"] if f["id"] == "title-duplicate")
        self.assertEqual((found["count"], len(found["urls"]), [len(e["members"]) for e in found["examples"]]),
                         (2, 8, [6, 2]))
        text = self.text("03_findings.md")
        self.assertIn(", ".join(f"{HOST}/big{i}" for i in range(4)) + " and 2 more: ", text)
        self.assertIn(f"{HOST}/small0, {HOST}/small1: ", text)
        self.assertIn("the same address apart from capital letters", text)
        plan = self.data("03_plan.template.json")
        for one in plan["findings"]:
            one.update(decision="fix", priority=1, owner="content")
            if one["id"] == "title-duplicate":
                one["intended_urls"] = [HOST + "/big0", HOST + "/big1"]
        ta.save_json(os.path.join(self.out, "03_plan.json"), plan)
        self.assertEqual(self.main("finalize", "--out", self.out)[0], 0)
        row = next(r for r in self.rows("fix-list.csv") if r["id"] == "title-duplicate")
        self.assertTrue(row["example_1"].startswith(", ".join(f"{HOST}/big{i}" for i in range(2, 6)) + " ("))
        self.assertIn("/small1", row["example_2"])
        self.assertEqual(row["example_3"], "")

    def test_reasons_for_what_could_not_be_checked(self):
        home = make_page("/", links=[link(p) for p in ("/gone", "/r1", "/r2", "/n", "/q?a=1", "/half")])
        unread = [("/r1", "robots", True), ("/r2", "robots", True), ("/n", "nofollow", True),
                  ("/q?a=1", "query_variants_limit", True)]
        self.put(make_crawl(make_page("/gone", 404), home=home, not_fetched=unread))
        data, _ = self.checks()
        found = next(f for f in data["findings"] if f["id"] == "broken-internal-links")
        self.assertEqual(found["could_not_check"], sum(found["could_not_check_why"].values()))
        self.assertIn("- Could not be checked: 5 (2 blocked by robots.txt, 1 reached only by a nofollow link, 1 over the "
                      "limit of query strings, 1 not met by the crawl)", self.text("03_findings.md"))
        self.put(make_crawl(home=home, not_fetched=unread))
        self.checks()
        passed = self.text("03_findings.md").split("## Passed")[1]
        self.assertIn("nothing found. Could not be checked: 6 (2 ", passed)
        self.assertIn("2 not met by the crawl", passed)
        for one in data["findings"] + data["passed"]:
            self.assertEqual(one["could_not_check"], sum(one["could_not_check_why"].values()), one["id"])

    def test_examples_are_capped_and_the_order_follows_clicks(self):
        pages = [make_page(f"/p{i}", title=None) for i in range(12)]
        crawl = make_crawl(*pages)
        site = ta.Facts(crawl, TODAY, {HOST + "/p7": {"clicks": 9, "impressions": 90}})
        found = next(f for f in ta.run_checks(site)[0] if f["id"] == "title-missing")
        self.assertEqual((found["count"], len(found["examples"])), (12, 10))
        self.assertEqual(found["examples"][0]["url"], HOST + "/p7")

    def test_mostly_javascript_is_said_at_the_top(self):
        self.checks(make_crawl(*[make_page(f"/a{i}", words=3, js_app_hints=["x"]) for i in range(3)]))
        self.assertIn("look empty without JavaScript", self.text("03_findings.md").split("##")[0])

    def test_partial_crawls_are_described(self):
        crawl = make_crawl(limit_reached=True, queued_when_stopped=40, robots_ignored=True,
                           settings={"assets": False, "include": ["^x"], "max_depth": 2})
        path = self.write("other.json", json.dumps(crawl))
        data, _ = self.checks(None, "--crawl", path)
        text = " ".join(data["coverage"]["notes"]) + self.text("03_findings.md")
        for words in ("were not checked in this crawl", "limited to a part", "40 URLs", "ignored robots.txt", "2 clicks"):
            self.assertIn(words, text)

    def test_a_crawl_that_read_nothing(self):
        crawl = make_crawl(home=False, robots=robots_file("User-agent: *\nDisallow: /"), files=[], entries=[], forms=[],
                           probe=None, not_fetched=[("/", "robots", False)])
        data, _ = self.checks(crawl)
        self.assertEqual([f["id"] for f in data["findings"]], ["robots-blocks-all"])
        self.assertIn("title-missing", [n["id"] for n in data["not_run"]])
        self.assertIsNone(data["health"]["share_without"])

    def test_existing_plan_is_protected(self):
        self.checks(sample_crawl())
        self.write("run/03_plan.json", "{}")
        self.refused("--force", "checks", "--out", self.out)
        self.checks(None, "--force")

    def test_leftover_files_are_removed(self):
        self.checks(sample_crawl())
        self.assertIn("hreflang.csv", os.listdir(self.out))
        self.checks(make_crawl(make_page("/a")))
        self.assertNotIn("hreflang.csv", os.listdir(self.out))

    def test_bad_input(self):
        self.refused("Run the crawl step first", "checks", "--out", self.out)
        self.write("run/01_crawl.json", "[]")
        self.refused("not a crawl file", "checks", "--out", self.out)
        self.write("run/01_crawl.json", "{")
        self.refused("not valid JSON", "checks", "--out", self.out)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            ta.main(["checks", "--out", self.out, "--today", "26.12.2026"])
        self.assertEqual(caught.exception.code, 2)


class ComparisonTest(Folder):
    def audits(self, before, after, speed=None):
        old = self.folder("old")
        self.checks(before, folder=old)
        if speed:
            ta.save_json(os.path.join(self.out, "02_speed.json"), speed)
        return self.checks(after, "--previous", old)[0]

    def change(self, data, name):
        return next(c for c in data["comparison"]["by_check"] if c["id"] == name)

    def test_new_still_fixed_and_not_seen(self):
        before = make_crawl(*[make_page(p, title=None) for p in ("/still", "/fixed", "/away")])
        after = make_crawl(make_page("/still", title=None), make_page("/fixed"), make_page("/new", title=None),
                           finished_at="2026-12-25T10:00:00+00:00")
        data = self.audits(before, after)
        change = self.change(data, "title-missing")
        self.assertEqual([change[k] for k in ("new", "still", "fixed", "not_seen")], [1, 1, 1, 1])
        found = next(f for f in data["findings"] if f["id"] == "title-missing")
        self.assertEqual(found["since_previous"], {"new": 1, "fixed": 1, "still": 1, "not_seen": 1})
        rows = {r["url"].replace(HOST, ""): r["change"] for r in self.rows("changes.csv") if r["check"] == "title-missing"}
        self.assertEqual(rows, {"/still": "still", "/fixed": "fixed", "/away": "not_seen", "/new": "new"})
        self.assertIn("Since the audit of 2026-12-20", self.text("03_findings.md"))
        self.assertEqual({r["change"] for r in self.rows("issue-urls.csv") if r["check"] == "title-missing"},
                         {"new", "still"})

    def test_a_removed_link_is_fixed_by_the_page_that_carried_it(self):
        def home(*links):
            return make_page("/", links=[link(p) for p in links])
        before = make_crawl(make_page("/gone", 404, in_sitemap=False), home=home("/gone"))
        self.assertEqual(self.change(self.audits(before, make_crawl(home=home())), "broken-internal-links")["fixed"], 1)
        # Still linked, and not read this time: nothing can be said.
        after = make_crawl(home=home("/gone"), not_fetched=[("/gone", "limit", True)])
        self.assertEqual(self.change(self.audits(before, after), "broken-internal-links")["not_seen"], 1)
        # The server failed this time.
        after = make_crawl(make_page("/gone", 503, in_sitemap=False), home=home("/gone"))
        self.assertEqual(self.change(self.audits(before, after), "broken-internal-links")["not_seen"], 1)

    def test_a_check_that_did_not_run_settles_nothing(self):
        before = make_crawl(assets=[asset("/i.png", status=404)], home=make_page("/", images=[{"url": "/i.png"}]))
        after = make_crawl(settings={"assets": False})
        self.assertEqual(self.change(self.audits(before, after), "broken-assets")["not_seen"], 1)

    def test_speed_findings_need_a_speed_test_of_the_same_page(self):
        old = self.folder("old")
        ta.save_json(os.path.join(old, "02_speed.json"), speed_data(speed_result(score=0.2),
                                                                   speed_result(HOST + "/a", score=0.2)))
        data = self.audits(make_crawl(make_page("/a")), make_crawl(make_page("/a")), speed=speed_data(speed_result()))
        change = self.change(data, "lab-performance-poor")
        self.assertEqual((change["fixed"], change["not_seen"]), (1, 1))

    def test_robots_lines_are_told_apart(self):
        before = make_crawl(robots=robots_file("Host: a\nClean: b"))
        data = self.audits(before, make_crawl(robots=robots_file("Host: a")))
        change = self.change(data, "robots-unknown-lines")
        self.assertEqual((change["still"], change["fixed"]), (1, 1))

    def test_checks_added_and_gone(self):
        old = self.folder("old")
        self.checks(make_crawl(), folder=old)
        path = os.path.join(old, "03_findings.json")
        data = self.data(folder=old)
        data["passed"] = [p for p in data["passed"] if p["id"] != "title-missing"] + [{"id": "gone-check", "title": "x"}]
        ta.save_json(path, data)
        now = self.checks(make_crawl(), "--previous", old)[0]["comparison"]
        self.assertEqual((now["checks_added"], now["checks_gone"]), (["title-missing"], ["gone-check"]))

    def test_refusals(self):
        old = self.folder("old")
        self.checks(make_crawl(host="shop.example"), folder=old)
        self.put(make_crawl())
        self.refused("not of www.example.com", "checks", "--out", self.out, "--previous", old)
        self.refused("folder of this run", "checks", "--out", self.out, "--previous", self.out)
        self.refused("Run the checks step first", "checks", "--out", self.out, "--previous", self.folder("empty"))


class PlanTest(Folder):
    def setUp(self):
        super().setUp()
        self.checks(sample_crawl(), "--gsc", self.write("Pages.csv", GSC))
        self.plan = self.data("03_plan.template.json")
        for one in self.plan["findings"]:
            if one["level"] != "note":
                one.update(decision="fix", priority=2, owner="developer")

    def one(self, name):
        return next(e for e in self.plan["findings"] if e["id"] == name)

    def finalize(self):
        ta.save_json(os.path.join(self.out, "03_plan.json"), self.plan)
        return self.main("finalize", "--out", self.out)

    def problem(self, words):
        code, _, err = self.finalize()
        self.assertEqual(code, 2)
        self.assertIn(words, err)
        self.assertNotIn("04_audit.json", os.listdir(self.out))
        return err

    def test_clean_pass(self):
        self.one("noindex-pages").update(decision="fix", priority=1, owner="seo", intended_urls=[HOST + "/cart"])
        self.one("broken-assets").update(decision="intended", priority=None, owner="", note="The picture comes back in May.")
        self.one("links-to-redirects").update(decision="later", priority=None, owner="", note="No time.")
        self.plan["extra"] = [{"title": "Two menus", "what": "The phone menu lacks the shop.", "priority": 2,
                               "owner": "content", "note": ""}]
        code, out, err = self.finalize()
        self.assertEqual((code, err), (0, ""))
        listed = self.rows("fix-list.csv")
        self.assertEqual(list(listed[0]), ta.FIX_COLUMNS)
        self.assertEqual((listed[0]["id"], listed[0]["count"], listed[0]["pages_affected"]), ("noindex-pages", "1", "1"))
        self.assertEqual([r["priority"] for r in listed], sorted(r["priority"] for r in listed))
        self.assertIn("extra-1", [r["id"] for r in listed])
        urls = self.rows("fix-urls.csv")
        self.assertIn(HOST + "/thanks", [r["url"] for r in urls])
        self.assertNotIn(HOST + "/cart", [r["url"] for r in urls])
        summary = self.text("04_summary.md")
        for part in ("## Fix list", "## On purpose", "1 of 2 addresses are on purpose: https://www.example.com/cart. Reason: none", "The picture comes back",
                     "## Put off", "Two menus", "## Good to know", "carry no blocker"):
            self.assertIn(part, summary)
        self.assertEqual(self.data("04_audit.json")["decisions"]["later"][0]["id"], "links-to-redirects")
        self.assertEqual(self.finalize()[0], 0)         # running it again rewrites the files

    def test_a_reason_for_a_part_of_a_finding(self):
        entry = self.one("noindex-pages")
        self.assertEqual(entry["intended_note"], "")
        entry.update(decision="fix", priority=1, owner="seo", intended_urls=[HOST + "/cart"],
                     note="Take the tag off the thank-you page.", intended_note="The cart stays out of search.")
        self.assertEqual(self.finalize()[0], 0)
        text = self.text("04_summary.md")
        self.assertIn("On purpose inside findings that get fixed: 1 address in 1 finding.", text)
        part = text.split("## On purpose")[1].split("## ")[0]
        self.assertIn("1 of 2 addresses are on purpose: https://www.example.com/cart. Reason: The cart stays out", part)
        self.assertNotIn("thank-you", part)
        for one in self.plan["findings"]:       # a plan from before this field was there
            one.pop("intended_note")
        self.assertEqual(self.finalize()[0], 0)
        self.assertIn("Reason: Take the tag off", self.text("04_summary.md").split("## On purpose")[1])
        entry.update(intended_urls=[], intended_note="The cart stays out of search.")
        code, _, err = self.finalize()
        self.assertEqual(code, 2)
        self.assertIn("intended_note needs the addresses", err)

    def test_addresses_the_crawl_never_met_are_in_the_summary(self):
        self.assertEqual(self.finalize()[0], 0)
        text = self.text("04_summary.md")
        self.assertIn("## Pages with clicks that the crawl never met", text)
        self.assertIn(f"- {HOST}/lost: 30 clicks", text)
        self.assertNotIn("On purpose inside", text)

    def test_findings_of_the_whole_site(self):
        crawl = sample_crawl()
        crawl["missing_page_probe"].update(status=200, final_status=200)
        self.checks(crawl, "--gsc", self.write("Pages.csv", GSC))
        data = self.data()
        whole = next(f for f in data["findings"] if f["id"] == "soft-404-site")
        self.assertFalse({"clicks", "impressions"} & set(whole))
        self.assertIn("**1 URL**, whole site", self.text("03_findings.md"))
        self.plan = self.data("03_plan.template.json")
        for one in self.plan["findings"]:
            one.update(decision="fix", priority=2, owner="developer")
        self.plan["extra"] = [{"title": "Two menus", "what": "The phone menu lacks the shop.", "priority": 2,
                               "owner": "content", "note": ""}]
        self.assertEqual(self.finalize()[0], 0)
        listed = self.rows("fix-list.csv")
        row = next(r for r in listed if r["id"] == "soft-404-site")
        self.assertEqual((row["pages_affected"], row["clicks"]), ("whole site", ""))
        self.assertIn("| problem | 1 URL | whole site |  | developer |", self.text("04_summary.md"))
        self.assertEqual([r["id"] for r in listed], [f["id"] for f in data["findings"]] + ["extra-1"])
        self.assertEqual((listed[-1]["pages_affected"], listed[-1]["clicks"]), ("", ""))

    def test_a_note_may_stay_open(self):
        self.assertEqual(self.finalize()[0], 0)

    def test_refusals(self):
        cases = [
            (lambda: self.plan.update(findings_id="other"), "findings_id does not match"),
            (lambda: self.plan.update(more=1), "unknown field more"),
            (lambda: self.one("broken-assets").update(id="nothing"), "unknown id nothing"),
            (lambda: self.plan["findings"].pop(0), "missing from the plan"),
            (lambda: self.plan["findings"].append(dict(self.plan["findings"][0])), "listed twice"),
            (lambda: self.one("broken-assets").update(why="x"), "unknown field why"),
            (lambda: self.one("broken-assets").update(decision="skip"), 'decision "skip"'),
            (lambda: self.one("broken-assets").update(owner="boss"), 'owner "boss"'),
            (lambda: self.one("broken-assets").update(decision=""), "needs a decision, because its level is problem"),
            (lambda: self.one("links-to-redirects").update(decision=""), "needs a decision, because its level is improve"),
            (lambda: self.one("broken-assets").update(priority=None), "needs a priority"),
            (lambda: self.one("broken-assets").update(priority=True), "needs a priority"),
            (lambda: self.one("broken-assets").update(owner=""), "needs an owner"),
            (lambda: self.one("noindex-pages").update(decision="intended", priority=2), "only fix takes a priority"),
            (lambda: self.one("noindex-pages").update(decision="ask"), "needs a note with the question"),
            (lambda: self.one("noindex-pages").update(decision="later"), "needs a note with the reason"),
            (lambda: self.one("broken-assets").update(decision="intended", priority=None, note="x" * 14), "at least 15"),
            (lambda: self.one("broken-assets").update(intended_urls=[HOST + "/x"]), "not an address of this finding"),
            (lambda: self.one("broken-assets").update(intended_urls=[HOST + "/i.png"]), "the decision is intended"),
            (lambda: self.one("broken-assets").update(intended_urls="x"), "must be a list"),
            (lambda: self.plan.update(extra=[{"title": "x", "priority": 1, "owner": "seo"}]), "extra 1: what is missing"),
            (lambda: self.plan.update(extra=[{"title": "x", "what": "y", "owner": "seo"}]), "extra 1: priority"),
            (lambda: self.plan.update(extra=[{"title": "x", "what": "y", "priority": 1}]), "extra 1: owner"),
        ]
        clean = copy.deepcopy(self.plan)
        for change, words in cases:
            self.plan = copy.deepcopy(clean)
            change()
            with self.subTest(words):
                self.problem(words)

    def test_note_of_fifteen_characters_is_enough(self):
        self.one("broken-assets").update(decision="intended", priority=None, note="x" * 15)
        self.assertEqual(self.finalize()[0], 0)

    def test_all_problems_are_listed_at_once(self):
        self.one("broken-assets").update(owner="")
        self.one("links-to-redirects").update(priority=None)
        self.assertIn("2 problems", self.problem("Nothing was written"))

    def test_missing_files(self):
        self.refused("Copy 03_plan.template.json", "finalize", "--out", self.out)
        self.refused("Run the checks step first", "finalize", "--out", self.folder("empty"))


class BlockerTest(Folder):
    def test_a_blocker_is_not_waved_through(self):
        data, _ = self.checks(make_crawl(robots=robots_file("User-agent: *\nDisallow: /")))
        plan = ta.plan_template(data)
        one = next(e for e in plan["findings"] if e["id"] == "robots-blocks-all")
        for change, ok in ((dict(decision="fix", priority=1, owner="developer"), True),
                           (dict(decision="fix", priority=2, owner="developer"), False),
                           (dict(decision="fix", priority=2, owner="developer", note="Opens in January."), True),
                           (dict(decision="later", priority=None, owner="", note="Not now."), False),
                           (dict(decision="ask", priority=None, owner="", note="Is this a test copy?"), True)):
            one.update({"note": "", **change})
            problems = [p for p in ta.check_plan(data, plan) if p.startswith("robots-blocks-all")]
            self.assertEqual(not problems, ok, change)


class SpeedStepTest(Folder):
    KEY = "test-key-0123456789"

    def speed(self, *argv, fetch=None, env=None, sleep=None):
        def no_call(*args, **kw):
            raise AssertionError("a call was made")
        with mock.patch.dict(os.environ, {"PAGESPEED_API_KEY": self.KEY} if env is None else env, clear=True):
            return self.main("speed", "--out", self.out, "--delay", "0", *argv, fetch=fetch or no_call,
                             sleep=sleep or (lambda s: None))

    @staticmethod
    def answer(url, **kw):
        body = {"lighthouseResult": {"categories": {"performance": {"score": 0.4}}}}
        return sitecrawl.Response(url=url, status=200, body=json.dumps(body).encode())

    def sectioned(self):
        records = [make_page(p) for p in ("/shop/a", "/shop/b", "/shop/c", "/blog/x", "/blog/y", "/about")]
        records[1]["page"]["links"] = [link("/shop/c")]
        return make_crawl(*records, make_page("/cart/z", robots=["noindex"]))

    def test_pages_are_picked_by_links_without_an_export(self):
        picked = ta.pick_pages(ta.Facts(self.sectioned(), TODAY), 8)
        self.assertEqual([p["url"].replace(HOST, "") for p in picked], ["/", "/shop/c", "/about", "/blog/x"])
        self.assertIn("most internal links (2)", picked[1]["why"])
        self.assertEqual(len(ta.pick_pages(ta.Facts(self.sectioned(), TODAY), 2)), 2)

    def test_pages_are_picked_by_clicks_with_an_export(self):
        traffic = {HOST + "/shop/a": {"clicks": 9, "impressions": 90}}
        picked = ta.pick_pages(ta.Facts(self.sectioned(), TODAY, traffic), 8)
        self.assertEqual(picked[1], {"url": HOST + "/shop/a", "why": "most clicks (9) in /shop/, 3 pages"})

    def test_run_writes_files_that_checks_reads(self):
        self.put(self.sectioned())
        code, out, err = self.speed("--strategy", "both", "--max-urls", "2", fetch=self.answer)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("4 calls", out)
        self.assertIn("10 to 40 seconds (a rule of thumb)", out)
        self.assertEqual(len(self.rows("speed.csv")), 4)
        data, _ = self.checks()
        self.assertIn("lab-performance-poor", [f["id"] for f in data["findings"]])
        self.assertIn("cwv-field-not-good", [n["id"] for n in data["not_run"]])

    def test_the_key_is_nowhere(self):
        self.put(self.sectioned())

        def fetch(url, **kw):
            self.assertIn(self.KEY, url)
            if "shop" in url:
                body = json.dumps({"error": {"message": f"Bad request: {url}", "status": "INVALID_ARGUMENT"}})
                return sitecrawl.Response(url=url, status=400, body=body.encode())
            if "blog" in url:
                return sitecrawl.Response(url=url, error=f"connection: {url} and {self.KEY}")
            body = {"lighthouseResult": {"runWarnings": [f"loaded {url}"], "runtimeError": {"code": "X", "message": url}}}
            return sitecrawl.Response(url=url, status=200, body=json.dumps(body).encode())
        code, out, err = self.speed(fetch=fetch)
        self.assertEqual(code, 0)
        everything = out + err + "".join(self.text(name) for name in os.listdir(self.out))
        self.assertNotIn(self.KEY, everything)
        self.assertIn("[hidden]", everything)

    def test_no_key(self):
        self.put(self.sectioned())
        for env in ({}, {"PAGESPEED_API_KEY": "  "}):
            code, _, err = self.speed(env=env)
            self.assertEqual(code, 2)
            self.assertIn("PAGESPEED_API_KEY", err)
            self.assertIn("optional", err)
            self.assertEqual(err.count("\n"), 1)

    def test_a_key_given_as_the_name_is_not_repeated(self):
        code, out, err = self.speed("--url", ROOT, "--key-env", "a-pasted-key")
        self.assertEqual(code, 2)
        self.assertNotIn("pasted", out + err)

    def test_private_hosts_are_refused_before_any_call(self):
        for url in ("http://localhost:8000/", "http://127.0.0.1/", "http://192.168.1.5/", "http://10.0.0.1/",
                    "http://shop/", "https://shop.test/", "https://a.local/", "https://a.internal/", "http://[::1]/"):
            code, _, err = self.speed("--url", url)
            self.assertEqual(code, 2, url)
            self.assertIn("No call was made", err)

    def test_nothing_measured_writes_nothing(self):
        def quota(url, **kw):
            return sitecrawl.Response(url=url, status=429, body=b"{}")
        code, _, err = self.speed("--url", ROOT, fetch=quota)
        self.assertEqual(code, 2)
        self.assertIn("quota", err)
        self.assertEqual(os.listdir(self.out), [])

    def test_too_many_named_pages(self):
        code, _, err = self.speed("--url", ROOT, "--url", ROOT + "a", "--max-urls", "1")
        self.assertEqual(code, 2)
        self.assertIn("--max-urls", err)


class EndToEndTest(Folder):
    """The real crawler over an invented shop, with a stand-in for the network."""

    PAGES = {
        "/": '<a href="/shop/lamp">Lamp</a> <a href="/shop/chair">Chair</a> <a href="/old">Sale</a> <a href="/gone">Offer</a>'
             '<a href="/cart">Cart</a><img src="/big.jpg">',
        "/shop/lamp": '<a href="/">Home</a><p>' + "A lamp for the desk. " * 30,
        "/shop/chair": '<a href="/">Home</a><p>' + "A chair for the hall. " * 30,
        "/cart": '<meta name="robots" content="noindex"><p>Your cart',
    }

    def fetch(self, url, method="GET", headers=None, timeout=0, max_bytes=0):
        parts = ta.urlsplit(url)
        headers, status, body = {"content-type": "text/html; charset=utf-8"}, 200, b""
        if parts.scheme == "http" or parts.netloc != "shop.example":
            status, headers = 301, {"location": "https://shop.example" + parts.path}
        elif parts.path == "/robots.txt":
            headers, body = {"content-type": "text/plain"}, b"User-agent: *\nDisallow: /admin\nSitemap: https://shop.example/s.xml"
        elif parts.path == "/s.xml":
            headers = {"content-type": "application/xml"}
            body = b"<urlset><url><loc>https://shop.example/shop/lamp</loc></url></urlset>"
        elif parts.path == "/old":
            status, headers = 302, {"location": "/shop/lamp"}
        elif parts.path == "/big.jpg":
            headers = {"content-type": "image/jpeg", "content-length": "900000"}
        elif parts.path in self.PAGES:
            body = f"<html lang=en><title>Page {parts.path}</title><h1>x</h1>{self.PAGES[parts.path]}".encode()
        else:
            status = 404
        size = int(headers.get("content-length", len(body)))
        return sitecrawl.Response(url=url, status=status, headers=headers, body=body, ttfb_ms=50, wire_bytes=size)

    def crawl(self, *argv, fetch=None):
        return self.main("crawl", "--url", "shop.example", "--out", self.out, "--delay", "0", *argv,
                         fetch=fetch or self.fetch, sleep=lambda s: self.fail("the test waited"))

    def test_from_crawl_to_finalize(self):
        code, out, err = self.crawl()
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("Only a part of the site", out)
        data, _ = self.checks()
        ids = {f["id"] for f in data["findings"]}
        self.assertLessEqual({"broken-internal-links", "links-to-redirects", "redirect-temporary", "noindex-pages",
                              "large-images", "canonical-missing", "images-no-alt", "sitemap-missing-pages"}, ids)
        self.assertFalse({"soft-404-site", "host-not-single", "robots-missing", "orphan-pages"} & ids)
        plan = ta.plan_template(data)
        for one in plan["findings"]:
            if one["level"] != "note":
                one.update(decision="fix", priority=1, owner="developer")
        ta.save_json(os.path.join(self.out, "03_plan.json"), plan)
        code, _, err = self.main("finalize", "--out", self.out)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("https://shop.example/gone", self.text("fix-urls.csv"))
        self.assertIn("04_summary.md", os.listdir(self.out))

    def test_page_limit_is_explained(self):
        self.assertIn("Only a part of the site was read", self.crawl("--max-pages", "2")[1])

    def test_unreachable_robots_is_explained(self):
        def fetch(url, **kw):
            answer = self.fetch(url, **kw)
            return sitecrawl.Response(url=url, status=503) if url.endswith("robots.txt") else answer
        code, out, _ = self.crawl(fetch=fetch)
        self.assertEqual(code, 0)
        self.assertIn("last good copy", out)
        self.assertEqual(self.checks()[0]["findings"][0]["id"], "robots-unreachable")

    def test_javascript_site_is_explained(self):
        def fetch(url, **kw):
            answer = self.fetch(url, **kw)
            if answer.status == 200 and answer.content_type == "text/html":
                answer.body = b"<html><title>App</title><body><div id=root></div>"
            return answer
        self.assertIn("look empty without JavaScript (2 of 2)", self.crawl(fetch=fetch)[1])

    def test_unreachable_site(self):
        self.refused("Could not reach", "crawl", "--url", "shop.example", "--out", self.out, "--delay", "0",
                     fetch=lambda url, **kw: sitecrawl.Response(url=url, error="dns"), sleep=lambda s: None)


if __name__ == "__main__":
    unittest.main()
