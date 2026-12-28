"""Tests for redirect_audit.py. No network, no key, no sleeping: every request goes to a fake fetch."""
from __future__ import annotations

import contextlib
import csv
import dataclasses
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redirect_audit as ra  # noqa: E402
import sitecrawl  # noqa: E402
from sitecrawl import Response  # noqa: E402

NOW = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)
SITE = "https://www.example.com"
OLD = "http://old.example.net"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAIN = "Plain words about lamps and shades fill this part of the page. " * 6      # 72 words


def answer(body="", status: int = 200, kind: str = "text/html; charset=utf-8", **headers) -> Response:
    data = body.encode("utf-8")
    names = {name.replace("_", "-"): value for name, value in headers.items()}
    return Response(url="", status=status, headers={"content-type": kind, **names}, body=data, ttfb_ms=10, elapsed_ms=12, wire_bytes=len(data))


def to(location: str | None, status: int = 301, **headers) -> Response:
    return answer(status=status, **({} if location is None else {"location": location}), **headers)


def page(title: str = "Lamps", body: str = "", head: str = "", text: str = PLAIN, **headers) -> Response:
    return answer(f"<!doctype html><html><head><title>{title}</title>{head}</head><body><main><h1>{title}</h1><p>{text}</p>{body}</main></body></html>", **headers)


def no_answer(error: str) -> Response:
    return Response(url="", status=0, error=error)


def robots(text: str, status: int = 200) -> Response:
    return answer(text, status, "text/plain")


def sitemap(*urls: str) -> Response:
    rows = "".join(f"<url><loc>{url}</loc></url>" for url in urls)
    return answer(f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>', kind="application/xml")


def links(*paths: str) -> str:
    return "".join(f'<a href="{path}">To {path}</a>' for path in paths)


class Folder(unittest.TestCase):
    """A folder for the run, a fake web, and short ways to run the tool."""

    def setUp(self) -> None:
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.out = os.path.join(self.dir, "out")
        self.web: dict = {"/": page("Home")}
        self.sent: list = []
        self.slept: list = []
        self.methods: set = set()

    def front(self) -> None:
        """A front door in order: every form reaches the main one in one permanent hop."""
        for form in ("http://example.com/", "https://example.com/", "http://www.example.com/"):
            self.web.setdefault(form, to(SITE + "/"))

    def fetch(self, url, method="GET", headers=None, timeout=20.0, max_bytes=0):
        self.sent.append(url)
        self.methods.add(method)
        path = url[len(SITE):] if url.startswith(SITE) else url
        return dataclasses.replace(self.web.get(url, self.web.get(path)) or answer("gone", 404), url=url)

    def main(self, *args) -> tuple:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ra.main([str(a) for a in args], fetch=self.fetch, sleep=self.slept.append, now=lambda: NOW)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *args) -> str:
        code, out, err = self.main(*args)
        self.assertEqual((code, err), (0, ""))
        return out

    def refused(self, *args) -> str:
        code, _, err = self.main(*args)
        self.assertEqual(code, 2, err)
        self.assertNotIn("Traceback", err)
        return err

    def file(self, name: str, text: str) -> str:
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def measure(self, *args, site: str = SITE + "/", crawl: bool = False, params: bool = False) -> str:
        """A run without the crawl and the parameter test, unless a test needs them."""
        self.front()
        extra = ([] if crawl else ["--no-crawl"]) + ([] if params else ["--no-param-test"])
        return self.ok("measure", "--site", site, "--out", self.out, *extra, *args)

    def listed(self, *addresses, **more) -> str:
        return self.measure("--urls", self.file("list.txt", "\n".join(addresses) + "\n"), **more)

    def json(self, name: str):
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name: str) -> str:
        with open(os.path.join(self.out, name), encoding="utf-8-sig") as f:
            return f.read()

    def rows(self, name: str) -> list:
        with open(os.path.join(self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def chain(self, address: str) -> dict:
        url = address if "://" in address else SITE + address
        return next(c for c in self.json("01_chains.json")["chains"] if c["address"] == url)

    def groups(self) -> list:
        return self.json("02_findings.json")["groups"]

    def group(self, finding: str) -> dict:
        return next(g for g in self.groups() if finding in g["findings"])

    def trace(self, url: str = "/a", mine=lambda u: u.startswith(SITE)) -> dict:
        start = url if "://" in url else SITE + url
        watch = ra.Watch(self.fetch, lambda u: True)
        reader = ra.Reader(start, watch, lambda u: False, False, self.slept.append, lambda: NOW)
        return ra.Tracer(reader, mine).follow(ra.normalize_url(start))

    def line_of(self, count: int, end: Response | None = None) -> None:
        """/h0 to the page over `count` redirects."""
        for n in range(count):
            self.web[f"/h{n}"] = to(f"/h{n + 1}")
        self.web[f"/h{count}"] = end or page()


class TracerTest(Folder):
    def test_one_hop_of_each_redirect_status(self):
        for status, permanence in ((301, "permanent"), (302, "temporary"), (303, "temporary"), (307, "temporary"), (308, "permanent")):
            self.web.update({"/a": to("/b", status, cache_control="max-age=60"), "/b": page()})
            chain = self.trace()
            hop = chain["hops"][0]
            self.assertEqual((chain["end"], chain["final"], chain["final_status"], len(chain["hops"])), ("page", SITE + "/b", 200, 1))
            self.assertEqual((hop["status"], hop["kind"], hop["permanence"], hop["location"], hop["cache"], hop["ms"]), (status, "http", permanence, "/b", "max-age=60", 10))
            self.assertEqual(chain["permanence"], permanence)

    def test_a_relative_location_is_read_against_the_address_that_was_asked(self):
        self.web.update({"/one/a": to("b?x=1"), "/one/b?x=1": page()})
        self.assertEqual(self.trace("/one/a")["final"], SITE + "/one/b?x=1")

    def test_a_redirect_without_a_usable_target(self):
        for location in (None, "", "http://[bad", "mailto:someone", "javascript:void(0)", "ftp://example.com/a"):
            self.web["/a"] = to(location)
            chain = self.trace()
            self.assertEqual((chain["end"], chain["hops"], chain["pattern"]), ("no target", [], "=> no target"), location)

    def test_a_3xx_that_is_no_redirect_is_not_followed(self):
        for status in (300, 304, 305, 306):
            self.web["/a"] = to("/b", status)
            self.assertEqual((self.trace()["end"], len(self.trace()["hops"])), ("no target", 0), status)

    def test_loops_of_one_two_and_three_addresses(self):
        self.web["/a"] = to("/a")
        self.assertEqual((self.trace()["end"], len(self.trace()["hops"]), self.trace()["pattern"]), ("loop", 1, "301 => loop"))
        self.web.update({"/a": to("/b"), "/b": to("/a")})
        self.assertEqual((self.trace()["end"], len(self.trace()["hops"]), self.trace()["final"]), ("loop", 2, SITE + "/a"))
        self.web.update({"/b": to("/c"), "/c": to("/b")})
        self.assertEqual((self.trace()["end"], self.trace()["pattern"]), ("loop", "301 path x3 => loop"))

    def test_a_location_with_only_a_fragment_is_a_loop(self):
        self.web["/a"] = to("#top")
        self.assertEqual(self.trace()["end"], "loop")

    def test_ten_eleven_twenty_and_twenty_one_hops(self):
        for count, end, hops in ((10, "page", 10), (11, "page", 11), (20, "page", 20), (21, "more than 20 hops", 20)):
            self.line_of(count)
            chain = self.trace("/h0")
            self.assertEqual((chain["end"], len(chain["hops"])), (end, hops))

    def test_errors_at_once_and_after_a_hop(self):
        for wrong, end, shown in ((answer("x", 404), "error", "404"), (answer("x", 500), "error", "500"), (no_answer("timeout"), "network", "network (timeout)"),
                                  (no_answer("dns"), "network", "network (name not found)"), (no_answer("tls: expired"), "network", "network (certificate)"),
                                  (no_answer("connection: reset by peer"), "network", "network (connection reset)")):
            self.web.update({"/a": to("/b"), "/b": wrong})
            self.assertEqual((self.trace("/b")["end"], self.trace("/b")["pattern"]), (end, f"=> {shown}"))
            self.assertEqual((self.trace("/a")["end"], self.trace("/a")["pattern"]), (end, f"301 path => {shown}"))

    def test_a_fragment_on_the_start_address_is_dropped(self):
        self.web["/a"] = page()
        self.assertEqual(self.trace("/a#part")["address"], SITE + "/a")

    def test_an_address_that_is_too_long(self):
        self.web["/a"] = to("/" + "x" * sitecrawl.MAX_URL_LENGTH)
        chain = self.trace()
        self.assertEqual((chain["end"], len(chain["hops"])), ("too long", 1))
        self.assertIn("this tool's limit", ra.chain_findings(chain, ["list"])["C4"])

    def test_robots_txt_keeps_the_tool_out(self):
        self.web.update({"/robots.txt": robots("User-agent: *\nDisallow: /shut/"), "/a": to("/shut/b")})
        chain = self.trace()
        self.assertEqual((chain["end"], chain["final"], ra.chain_findings(chain, ["list"])), ("robots", SITE + "/shut/b", {}))
        self.assertNotIn(SITE + "/shut/b", self.sent)

    def test_a_robots_txt_that_answers_a_server_error_ends_the_chain(self):
        self.web["/robots.txt"] = robots("", 503)
        self.assertEqual((self.trace()["end"], self.sent), ("robots", [SITE + "/robots.txt"]))

    def test_a_host_that_does_not_answer_is_asked_once(self):
        self.web["/a"] = to("https://gone.example.net/x")
        self.web["https://gone.example.net/robots.txt"] = no_answer("dns")
        chain = self.trace()
        self.assertEqual((chain["end"], chain["error"]), ("network", "name not found"))
        self.assertNotIn("https://gone.example.net/x", self.sent)


class RefreshTest(Folder):
    def test_header_and_meta_tag_with_and_without_a_wait(self):
        meta = '<meta http-equiv="refresh" content="{}">'
        for seconds, permanence, wait in ((0, "permanent", ""), (5, "temporary", " 5s")):
            for value in (f"{seconds}; url=/b", f"{seconds};URL='/b'", f"{seconds}; /b"):
                for kind, start in (("refresh header", page(refresh=value)), ("meta refresh", page(head=meta.format(value)))):
                    self.web.update({"/a": start, "/b": page()})
                    chain = self.trace()
                    self.assertEqual((chain["final"], chain["kinds"], chain["permanence"], chain["hops"][0]["seconds"]), (SITE + "/b", [kind], permanence, seconds), value)
                    self.assertEqual(chain["pattern"], f"{kind}{wait} path => page")

    def test_a_refresh_to_the_same_address_is_no_hop(self):
        for start in (page(refresh="30"), page(refresh="0; url=/a"), page(head='<meta http-equiv="refresh" content="60">')):
            self.web["/a"] = start
            self.assertEqual((self.trace()["hops"], self.trace()["end"]), ([], "page"))

    def test_a_meta_tag_outside_the_head_is_not_read(self):
        tag = '<meta http-equiv="refresh" content="0; url=/b">'
        for start in (page(body=tag), page(head=f"<noscript>{tag}</noscript>")):
            self.web["/a"] = start
            self.assertEqual(self.trace()["hops"], [])


class ScriptTest(Folder):
    FORMS = ("location.href = '/b'", "location.replace('/b')", "location.assign('/b')", "window.location = '/b'", "document.location='/b'", "top.location = '/b'")

    def suspect(self, script: str, text: str) -> bool:
        self.web["/a"] = page(text=text, body=f"<script>{script}</script>")
        chain = self.trace()
        self.assertEqual(chain["hops"], [])
        return chain["script_suspect"]

    def test_each_form_on_a_short_page(self):
        for form in self.FORMS:
            self.assertTrue(self.suspect(form, "Moving on."), form)

    def test_not_on_a_long_page_and_not_for_a_script_that_only_reads(self):
        self.assertFalse(self.suspect(self.FORMS[0], PLAIN))
        self.assertFalse(self.suspect("var x = 1;", "Moving on."))
        self.assertFalse(self.suspect("if (location.href == '/b') {}", "Moving on."))

    def test_both_sides_of_the_word_limit(self):
        # The heading "Lamps" is one more word.
        self.assertTrue(self.suspect(self.FORMS[0], "word " * (ra.SCRIPT_WORDS - 2)))
        self.assertFalse(self.suspect(self.FORMS[0], "word " * (ra.SCRIPT_WORDS - 1)))


class ChangeTest(unittest.TestCase):
    def test_each_word_and_combinations(self):
        base = "https://www.example.com/a"
        for start, end, words in (
                ("http://www.example.com/a", base, "scheme"), (base, "http://www.example.com/a", "scheme-down"), ("https://example.com/a", base, "www"),
                (base, "https://example.com/a", "www"), (base, "https://example.net/a", "host"), (base, base + "/", "slash"), (base, "https://www.example.com/A", "case"),
                (base, base + "?x=1", "query"), (base, "https://www.example.com/b", "path"), (base, "https://www.example.com:8443/a", "port"),
                ("http://example.com/a", base, "scheme+www"), ("https://example.com/a", base + "/", "www+slash"), (base, "https://www.example.com/A/", "slash+case"),
                ("http://example.com/a", "https://example.net/b?x=1", "scheme+host+query+path")):
            self.assertEqual("+".join(ra.change_of(start, end)), words, (start, end))

    def test_a_default_port_is_no_change(self):
        self.assertEqual(ra.change_of(ra.normalize_url("http://example.com:80/a"), ra.normalize_url("https://example.com:443/a")), ["scheme"])


class SummaryOfAChainTest(Folder):
    def test_what_follows_from_the_hops(self):
        self.web.update({"/a": to("http://www.example.com/a", 302), "http://www.example.com/a": to("https://example.net/z"), "https://example.net/z": page()})
        chain = self.trace()
        self.assertEqual((chain["permanence"], chain["down"], chain["leaves_site"], chain["total_ms"], chain["kinds"]), ("temporary", True, True, 30, ["http"]))
        self.assertEqual(chain["pattern"], "302 scheme-down > 301 scheme+host+path => page")
        self.assertEqual(ra.chain_text(chain), f"{SITE}/a > 302 http://www.example.com/a > 301 https://example.net/z => page")

    def test_equal_hops_in_a_row_are_written_once(self):
        for count, pattern in ((2, "301 path > 301 path => page"), (3, "301 path x3 => page"), (11, "301 path x11 => page"), (21, "301 path x20 => more than 20 hops")):
            self.line_of(count)
            self.assertEqual(self.trace("/h0")["pattern"], pattern)
        self.web.update({"/a": to("/b", 302), "/b": to("/h0")})
        self.line_of(3)
        self.assertEqual(self.trace("/a")["pattern"], "302 path > 301 path x4 => page")

    def test_a_chain_of_no_hops(self):
        self.web["/a"] = page()
        chain = self.trace()
        self.assertEqual((chain["pattern"], chain["permanence"], chain["down"], chain["leaves_site"]), ("=> page", "", False, False))

    def test_what_is_read_from_the_final_page(self):
        self.web["/a"] = page("Lamp not found", head='<link rel="canonical" href="/c">', x_robots_tag="googlebot: noindex")
        got = self.trace()["page"]
        self.assertEqual((got["title"], got["h1"], got["canonical"], got["noindex"], got["error_words"]), ("Lamp not found",) * 2 + (SITE + "/c", True, True))


class FindingsTest(Folder):
    def found(self, address: str = "/a", *more) -> dict:
        self.listed(address, *more)
        found = self.chain(address)["findings"]
        shutil.rmtree(self.out)
        return found

    def test_a_chain_in_order_has_no_finding(self):
        self.web.update({"/a": to("/b"), "/b": page()})
        self.listed("/a")
        self.assertEqual(self.chain("/a")["findings"], {})
        self.assertEqual(self.json("02_findings.json")["counts"]["in order"], 4)         # three forms of the host and /a

    def test_c1_loop_without_l1(self):
        self.web.update({"/a": to("/b"), "/b": to("/a")})
        self.assertEqual(list(self.found()), ["C1"])

    def test_c2_after_a_hop_and_c6_without_one(self):
        self.web["/a"] = to("/b")
        self.assertEqual(list(self.found("/a")), ["C2"])
        self.assertEqual(list(self.found("/b")), ["C6"])

    def test_a_network_error_counts_as_c2_and_a_certificate_says_what_a_browser_shows(self):
        self.web.update({"/a": to("/b"), "/b": no_answer("tls: certificate has expired")})
        self.assertRegex(self.found()["C2"], r"certificate \(certificate has expired\)\. The certificate did not pass the check, so no answer was read\. A browser is likely to warn")
        self.web["/b"] = no_answer("timeout")
        self.assertRegex(self.found()["C2"], r"timeout$")

    def test_a_refusal_says_that_a_browser_may_get_the_page(self):
        self.web["/a"] = to("/b")
        for status in (401, 403, 429):
            self.web["/b"] = answer("no", status)
            self.assertIn(ra.REFUSED_LINE, self.found()["C2"])
            self.assertIn(ra.REFUSED_LINE, self.found("/b")["C6"])
        self.web["/b"] = answer("no", 404)
        self.assertNotIn(ra.REFUSED_LINE, self.found()["C2"])

    def test_c3_starts_after_ten_hops_and_l1_holds_from_two_to_ten(self):
        for count, ids in ((1, []), (2, ["L1"]), (3, ["L1"]), (4, ["L1"]), (10, ["L1"]), (11, ["C3"]), (21, ["C3"])):
            self.line_of(count)
            found = self.found("/h0")
            self.assertEqual(list(found), ids, count)
            if ids == ["L1"]:
                self.assertIn("band 2 to 3" if count < 4 else "band 4 to 10", found["L1"])

    def test_c4_c5_k1_k2(self):
        self.web.update({"/a": to("/b"), "/b": to("")})
        self.assertEqual(list(self.found()), ["C4"])
        self.web.update({"/a": to("http://www.example.com/b"), "http://www.example.com/b": page()})
        self.assertEqual(list(self.found()), ["C5"])
        self.web.update({"/a": to("/b", 302), "/b": page()})
        self.assertEqual(list(self.found()), ["K1"])
        self.web["/a"] = page(refresh="0; url=/b")
        self.assertEqual(list(self.found()), ["K2"])
        self.web["/a"] = page(refresh="5; url=/b")
        self.assertEqual(list(self.found()), ["K1", "K2"])

    def test_k3_is_a_suspect(self):
        self.web["/a"] = page(text="Wait.", body="<script>location.href='/b'</script>")
        self.assertIn("suspect", self.found()["K3"])

    def test_c6_for_the_listed_sources_and_not_for_the_front_door(self):
        self.web.update({"/": page("Home", links("/link")), "/sitemap.xml": sitemap(SITE + "/entry")})
        self.web["https://example.com/"] = answer("no", 404)
        self.measure("--urls", self.file("a.txt", "/listed"), "--landing", self.file("b.txt", "/landing"), "--map", self.file("c.csv", "/mapped,/"),
                     "--gsc", self.file("d.csv", f"Top pages,Clicks,Impressions,CTR,Position\n{SITE}/gsc,3,9,33%,2\n"),
                     "--linked", self.file("e.csv", f"Target page,Incoming links,Linking sites\n{SITE}/linked,4,2\n"), crawl=True)
        for path in ("/listed", "/landing", "/mapped", "/gsc", "/linked", "/link", "/entry"):
            self.assertIn("C6", self.chain(path)["findings"], path)
        self.assertEqual(self.chain("https://example.com/")["findings"], {})

    def test_t1_for_the_start_page_leaves_out_forms_of_the_host(self):
        self.web["/a"] = to("/")
        self.listed("/a")
        self.assertEqual(self.group("T1")["addresses"], [SITE + "/a"])      # not the three forms that end there too
        self.assertIn("1 old address ends", self.chain("/a")["findings"]["T1"])

    def test_a_start_page_that_only_forms_of_the_host_end_on_has_no_t1(self):
        self.web["https://old.example.net/"] = to(SITE + "/")
        self.listed("https://old.example.net/")
        self.assertFalse([g for g in self.groups() if "T1" in g["findings"]])

    def test_t1_by_count_on_both_sides_of_the_limit(self):
        self.web["/new"] = page()
        for n in range(ra.MANY_TO_ONE):
            self.web[f"/old-{n}"] = to("/new")
        old = [f"/old-{n}" for n in range(ra.MANY_TO_ONE)]
        self.assertNotIn("T1", self.found("/old-0", *old[:-1], "/new", "/old-0/"))     # the page itself and a second spelling do not count
        self.assertIn(f"{ra.MANY_TO_ONE} old addresses", self.found("/old-0", *old)["T1"])

    def test_t1_does_not_count_addresses_with_the_path_of_a_start_page(self):
        self.web["/new"] = page()
        others = [f"https://h{n}.example.net/" for n in range(3)]
        old = [f"/old-{n}" for n in range(ra.MANY_TO_ONE - 1)]
        self.web.update({a: to(SITE + "/new") for a in others})
        self.web.update({a: to("/new") for a in old})
        self.assertNotIn("T1", self.found("/old-0", *old, *others))

    def test_t2_t3_t4_t5(self):
        self.web.update({"/a": to("/b"), "/b": page(head='<link rel="canonical" href="/c">')})
        self.assertEqual(list(self.found()), ["T2"])
        self.web["/b"] = page(head='<link rel="canonical" href="/b"><meta name="robots" content="noindex">')
        self.assertEqual(list(self.found()), ["T3"])
        for title in ("Page not found", "404", "No longer available", "This page doesn't exist", "Error"):
            self.web["/b"] = page(title)
            self.assertEqual(list(self.found()), ["T4"], title)
        self.web["/b"] = page("Terror in the lamp room")
        self.assertEqual(self.found(), {})
        self.web.update({"/a": to("https://shop.example.net/x"), "https://shop.example.net/x": page()})
        self.assertEqual(list(self.found()), ["T5"])

    def test_every_finding_has_a_basis_and_the_documented_ones_name_a_page(self):
        for finding in ra.FINDINGS:
            self.assertIn(finding.klass, ra.CLASSES)
            self.assertIn(finding.basis, (ra.DOCUMENTED, ra.FACT, ra.THUMB, ra.CHOICE))
            if finding.basis == ra.DOCUMENTED:
                self.assertRegex(finding.source, r"\.(com|org)")


class FrontDoorTest(Folder):
    def states(self, site: str = SITE + "/") -> dict:
        self.ok("measure", "--site", site, "--out", self.out, "--no-crawl", "--no-param-test")
        return {r["form"]: r["state"] for r in self.json("02_findings.json")["front"]}

    def test_every_state(self):
        self.web.update({"http://example.com/": to("https://example.com/"), "https://example.com/": to(SITE + "/"), "http://www.example.com/": to(SITE + "/", 302)})
        self.assertEqual(self.states(), {"http://example.com/": "2 hops", "https://example.com/": "one permanent hop", "http://www.example.com/": "a temporary redirect",
                                         SITE + "/": "the main form"})
        self.assertEqual(self.group("S4")["addresses"], ["http://example.com/", "http://www.example.com/"])
        self.assertEqual(self.json("02_findings.json")["front_skipped"], "")

    def test_answers_by_itself_ends_elsewhere_and_error(self):
        self.web.update({"http://example.com/": page(), "https://example.com/": to("https://park.example.net/"), "https://park.example.net/": page(),
                         "http://www.example.com/": answer("x", 500)})
        self.assertEqual(list(self.states().values()), ["answers by itself", "ends elsewhere", "error", "the main form"])

    def test_a_second_host_that_does_not_exist_is_no_fault(self):
        self.web = {"https://shop.example.com/": page(), "http://shop.example.com/": to("https://shop.example.com/")}
        for scheme in ("http", "https"):
            self.web.update({f"{scheme}://www.shop.example.com/": no_answer("dns"), f"{scheme}://www.shop.example.com/robots.txt": no_answer("dns")})
        states = self.states("https://shop.example.com/")
        self.assertEqual([states[f"{s}://www.shop.example.com/"] for s in ("http", "https")], ["does not exist"] * 2)
        self.assertFalse([g for g in self.groups() if "S4" in g["findings"]])

    def test_the_main_form_is_where_the_site_ends(self):
        self.web["https://example.com/"] = to(SITE + "/")
        self.web["http://example.com/"] = self.web["http://www.example.com/"] = to(SITE + "/")
        self.assertEqual(self.states("http://example.com")[SITE + "/"], "the main form")

    def test_it_is_skipped_for_a_host_without_a_second_form(self):
        for site, reason in (("http://127.0.0.1/", "an IP address"), ("http://localhost/", "a local name"), ("https://www.example.com:8443/", "a port")):
            self.web[site] = page()
            self.assertEqual(self.states(site), {})
            self.assertIn(reason, self.text("02_findings.md"))
            self.assertIn(reason, self.json("02_findings.json")["front_skipped"])
            shutil.rmtree(self.out)

    def test_hsts_is_a_note(self):
        self.front()
        for header, words in (({"strict_transport_security": "max-age=31536000"}, "max-age 31,536,000 seconds"), ({}, "sends no HSTS header")):
            self.web["/"] = page("Home", **header)
            self.states()
            group = self.group("S5")
            self.assertEqual((group["class"], group["fix_kind"]), ("note", "front"))
            self.assertIn(words, group["about"])
            shutil.rmtree(self.out)


class StartSetTest(Folder):
    def test_every_source_and_one_address_from_two(self):
        head = '<link rel="canonical" href="/c"><link rel="alternate" hreflang="de" href="/de">'
        self.web.update({"/": page("Home", links("/x", "/x", "https://other.example.net/y"), head), "/sitemap.xml": sitemap(SITE + "/x", "https://other.example.net/z")})
        self.measure("--urls", self.file("l.txt", "/x\n"), "--map", self.file("m.csv", "old,new\n/m,/n\n"), crawl=True)
        chain = self.chain("/x")
        self.assertEqual((chain["sources"], chain["links_in"], chain["linked_from"]), (["list", "sitemap", "link"], 2, [SITE + "/"]))
        self.assertEqual([self.chain(p)["sources"] for p in ("/c", "/de", "/m", "/n")], [["canonical"], ["hreflang"], ["map"], ["map-new"]])
        self.assertFalse([u for u in self.sent if "other.example.net" in u])
        self.assertIn("1 sitemap entry names another host", self.text("02_findings.md"))

    def test_the_order_of_the_cut_is_the_order_of_the_sources(self):
        self.measure("--urls", self.file("l.txt", "/l1\n/l2"), "--landing", self.file("p.txt", "/p"), "--map", self.file("m.csv", "/m,/n"), "--max-urls", 8)
        self.assertEqual([c["sources"][0] for c in self.json("01_chains.json")["chains"]], ["front"] * 4 + ["map", "map-new", "landing", "list"])
        self.assertIn("--max-urls 8 left out: list 1", self.text("02_findings.md"))

    def test_an_address_on_an_outside_host_is_followed_when_the_user_names_it(self):
        self.web["https://short.example.net/x"] = to(SITE + "/")
        self.listed("https://short.example.net/x")
        self.assertEqual((self.chain("https://short.example.net/x")["end"], self.json("01_chains.json")["outside_requests"]), ("page", 2))     # with its robots.txt

    def test_lists_in_every_form(self):
        site = ra.Site(SITE + "/", [], False)
        full = [SITE + "/a", SITE + "/b"]
        for text in ("# old ones\n/a\n\nb\n", "URL,Last crawled\nhttps://www.example.com/a,2026\n/b,2026\n", "/a,1\n/b,2\n", "Status;Page\n301;/a\n301;/b\n",
                     "url\n/a\n/b\n", "www.example.com/a\nwww.example.com/b\n"):
            self.assertEqual(ra.read_addresses(self.file("l.csv", text), site)[0], full, text)
        self.assertEqual(ra.read_addresses(self.file("l.csv", "/a,b\n"), site)[0], [SITE + "/a"])
        self.assertEqual(site.address("old.example.net/x"), "https://old.example.net/x")
        self.assertEqual(site.address("about.html"), SITE + "/about.html")

    def test_a_zip_of_search_console(self):
        path = os.path.join(self.dir, "drill.zip")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("Table.csv", "URL,Last crawled\nhttps://www.example.com/a,2026-12-01\n")
        self.assertEqual(ra.read_addresses(path, ra.Site(SITE + "/", [], False))[0], [SITE + "/a"])

    def test_maps_with_and_without_a_header(self):
        site = ra.Site(SITE + "/", [], False)
        want = [{"old": SITE + "/a", "new": SITE + "/b"}]
        for text in ("/a,/b\n", "Old URL,New URL\n/a,/b\n", "New address;Note;Old address\n/b;x;/a\n"):
            self.assertEqual(ra.read_map(self.file("m.csv", text), site)[0], want, text)
        rows, notes = ra.read_map(self.file("m.csv", "/a,/b\n/a,/c\n/d,\n/e,/e\n"), site)
        self.assertEqual(rows, want)
        self.assertIn("2 rows left out", " ".join(notes))
        self.assertIn("1 old address has two targets", " ".join(notes))

    def test_input_problems_name_the_file(self):
        gsc = "Top pages,Clicks,Impressions,CTR,Position\n"
        for option, text, words in (("--urls", "", "is empty"), ("--urls", "two words\n", "no web address"), ("--map", "/a\n", "no row with an old and a new"),
                                    ("--gsc", "a,b\n1,2\n", ""), ("--linked", "Page,Colour\n/a,red\n", ""),
                                    ("--gsc", gsc + "https://other.example.net/a,1,2,3%,4\n", "another site"), ("--urls", "PK\x03\x04", "save it as csv")):
            err = self.refused("measure", "--site", SITE, "--out", self.out, option, self.file("bad.csv", text))
            self.assertIn(words, err.lower() if words == "save it as csv" else err)
            self.assertFalse(os.path.exists(self.out))
        self.assertIn("Cannot read", self.refused("measure", "--site", SITE, "--out", self.out, "--urls", os.path.join(self.dir, "none.txt")))
        self.assertEqual(self.sent, [])

    def test_other_input_problems(self):
        for args, words in ((["--also-host", "a b"], "not a host"), (["--user-agent", " "], "is empty"), (["--user-agent", "Googlebot/2.1"], "search engine's crawler"),
                            (["--today", "tomorrow"], "not a date"), (["--previous", self.dir], "went through finalize")):
            self.assertIn(words, self.refused("measure", "--site", SITE, "--out", self.out, *args))
        self.assertEqual(self.refused("measure", "--site", "mailto:x", "--out", self.out).count("\n"), 1)

    def test_a_site_that_does_not_answer_writes_nothing(self):
        self.web["/robots.txt"] = self.web["/"] = no_answer("dns")
        self.assertIn("name not found", self.refused("measure", "--site", SITE, "--out", self.out))
        self.assertFalse(os.path.exists(self.out))


class OtherHostsTest(Folder):
    def test_a_site_that_leads_to_another_host(self):
        new = "https://www.newname.example"
        self.web.update({"/": to(new + "/"), new + "/": page("New name", links("/x")), new + "/x": to("/y"), new + "/y": page()})
        self.ok("measure", "--site", SITE + "/", "--out", self.out, "--no-param-test")
        self.assertIn("--site leads to newname.example, which is another host", self.text("02_findings.md"))
        self.assertEqual((self.chain(new + "/x")["sources"], self.json("01_chains.json")["outside_requests"]), (["link"], 2))      # robots.txt and the start page, before it was known

    def test_subdomains_count_when_they_are_asked_for(self):
        self.web.update({"/": page("Home", links("https://help.example.com/a")), "https://help.example.com/a": to("https://help.example.com/b"), "https://help.example.com/b": page()})
        self.measure(crawl=True)
        self.assertNotIn("https://help.example.com/a", [c["address"] for c in self.json("01_chains.json")["chains"]])
        shutil.rmtree(self.out)
        self.measure("--include-subdomains", crawl=True)
        self.assertEqual((self.chain("https://help.example.com/a")["leaves_site"], self.chain("https://help.example.com/a")["findings"]), (False, {}))


class ExportTest(Folder):
    def test_rows_are_matched_by_the_exact_address_and_columns_are_printed(self):
        self.web.update({"/a": to("/b"), "/b": page()})
        out = self.measure("--urls", self.file("l.txt", "http://example.com/a/\n"),
                           "--gsc", self.file("g.csv", f"Top pages,Clicks,Impressions,CTR,Position\n{SITE}/a,7,9,70%,2\n"),
                           "--linked", self.file("k.csv", "Target page,Incoming links,Linking sites\nhttps://example.com/a,40,6\n"))
        self.assertEqual([self.chain("http://example.com/a/")[k] for k in ("clicks", "linking_sites", "incoming_links")], [None] * 3)
        self.assertEqual([self.chain("https://example.com/a")[k] for k in ("clicks", "linking_sites")], [None, 6])
        chain = self.chain("/a")
        self.assertEqual((chain["clicks"], chain["linking_sites"], chain["incoming_links"]), (7, None, None))
        self.assertIn("Incoming links", out)
        self.assertIn("Linking sites", out)

    def test_each_form_of_an_address_brings_its_own_clicks(self):
        self.web.update({"/a": to("/b"), "/b": answer("x", 404), "/a/": to("/b")})
        self.measure("--urls", self.file("l.txt", "/a\n/a/\n"), "--gsc", self.file("g.csv", f"Top pages,Clicks,Impressions,CTR,Position\n{SITE}/a,7,9,70%,2\n{SITE}/a/,3,9,30%,2\n"))
        group = self.group("C2")
        self.assertEqual((group["count"], group["clicks"], group["linking_sites"]), (2, 10, None))
        self.assertEqual([self.chain(p)["clicks"] for p in ("/a", "/a/")], [7, 3])


class GroupsTest(Folder):
    def test_kinds_order_and_an_address_in_two_groups(self):
        self.web.update({"/a": to("/b"), "/b": to("/"), "/t": to("/u", 302), "/u": page("Page not found"), "/x": to("/gone")})
        self.listed("/a", "/t", "/x")
        got = [(g["id"], g["kind"], g["findings"], g["fix_kind"]) for g in self.groups()]
        self.assertEqual(got[0], ("G1", "pattern", ["C2"], "target"))
        self.assertIn(("pattern", ["L1"], "rows"), [g[1:] for g in got])
        self.assertIn(("target", ["T1"], "page"), [g[1:] for g in got])
        self.assertIn(("pattern", ["K1"], "decide"), [g[1:] for g in got])
        self.assertEqual(got[-1][2], ["S5"])
        self.assertEqual(len([g for g in self.groups() if SITE + "/a" in g["addresses"]]), 2)
        self.assertEqual(len(self.chain("/a")["groups"]), 2)

    def rule_group(self, count: int) -> dict:
        paths = [f"p{n}" for n in range(count)]
        for path in paths:
            self.web.update({f"http://example.com/{path}": to(f"https://example.com/{path}"), f"https://example.com/{path}": to(f"{SITE}/{path}/"), f"/{path}/": page()})
        self.listed(*(f"http://example.com/{p}" for p in paths))
        return self.group("L1")

    def test_one_rule_from_five_addresses_on(self):
        self.assertEqual(self.rule_group(ra.RULE_MIN)["fix_kind"], "rule")
        shutil.rmtree(self.out)
        self.assertEqual(self.rule_group(ra.RULE_MIN - 1)["fix_kind"], "rows")

    def test_more_important_groups_come_first(self):
        self.web.update({"/a": to("/x"), "/b": to("/y", 302)})
        self.web.update({"/x": answer("", 404), "/y": answer("", 404)})
        self.measure("--gsc", self.file("g.csv", f"Top pages,Clicks,Impressions,CTR,Position\n{SITE}/a,1,9,1%,2\n{SITE}/b,5,9,1%,2\n"))
        self.assertEqual([g["clicks"] for g in self.groups()[:2]], [5, 1])


class DetailTest(Folder):
    def test_shared_redirects_on_both_sides_of_the_limit(self):
        self.web.update({"/mid": to("/end"), "/end": page()})
        for n in range(ra.SHARED_MIN):
            self.web[f"/o{n}"] = to("/mid")
        self.listed(*(f"/o{n}" for n in range(ra.SHARED_MIN - 1)))
        self.assertEqual(self.rows("shared-hops.csv"), [])
        shutil.rmtree(self.out)
        self.listed(*(f"/o{n}" for n in range(ra.SHARED_MIN)))
        row = self.rows("shared-hops.csv")[0]
        self.assertEqual((row["address"], row["chains"], row["ends_on"], row["status"]), (SITE + "/mid", "3", SITE + "/end", "301"))

    def test_candidates_need_half_of_the_words(self):
        pages = {SITE + "/lamps/brass": page("Brass"), SITE + "/chairs": page("Chairs")}
        crawl, answers = {"pages": [{"url": u} for u in pages]}, {u: ra.read_answer(u, r) for u, r in pages.items()}
        self.assertEqual([c["address"] for c in ra.candidates_for(SITE + "/old/brass-desk-lamps-2019.html", crawl, answers)], [SITE + "/lamps/brass"])   # 2 of 4 words
        self.assertEqual(ra.candidates_for(SITE + "/old/big/brass-desk-lamps", crawl, answers), [])                                                  # 2 of 5
        self.assertEqual(ra.candidates_for(SITE + "/12/", crawl, answers), [])

    def test_a_page_with_a_finding_of_its_own_is_no_candidate(self):
        url, crawl = SITE + "/lamps", {"pages": [{"url": SITE + "/lamps"}]}
        for found, offered in ((page(), True), (page(head='<link rel="canonical" href="/lamps">'), True), (page(refresh="0; url=/b"), False),
                               (page(head='<meta http-equiv="refresh" content="5; url=/b">'), False), (page(text="Wait.", body="<script>location.href='/b'</script>"), False),
                               (page(head='<meta name="robots" content="noindex">'), False), (page(x_robots_tag="noindex"), False), (page("Lamps not found"), False),
                               (page(head='<link rel="canonical" href="/b">'), False), (page(status=203), False)):
            self.assertEqual(bool(ra.candidates_for(SITE + "/old-lamps", crawl, {url: ra.read_answer(url, found)})), offered, found)

    def test_candidates_come_from_the_crawl_only(self):
        self.web.update({"/": page("Home", links("/lamps")), "/lamps": page("Lamps")})
        self.listed("/old-lamps", crawl=True)
        self.assertEqual(self.json("02_findings.json")["needs"][0]["candidates"][0]["address"], SITE + "/lamps")
        shutil.rmtree(self.out)
        self.listed("/old-lamps")
        self.assertEqual(self.json("02_findings.json")["needs"][0]["candidates"], [])
        self.assertIn("there are no candidates", self.text("02_findings.md"))

    def test_who_needs_a_target(self):
        self.line_of(21)
        self.web.update({f"/k{n}": to(f"/k{n + 1}") for n in range(12)})
        self.web.update({"/k12": page(), "/loop": to("/loop"), "/none": to(""), "/bad": to("/gone")})
        self.listed("/h0", "/k0", "/loop", "/none", "/bad", "/missing")
        self.assertEqual({n["address"][len(SITE):] for n in self.json("02_findings.json")["needs"]}, {"/h0", "/loop", "/none", "/bad", "/missing"})     # not /k0

    def params(self, *args, **web) -> list:
        self.web.update({"/a": to("/b"), "/b": page()})
        self.web.update(web.get("web", {}))
        self.listed("/a", *args, params=True)
        return [r for r in self.rows("params.csv") if r["address"] == SITE + "/a"]

    QUERY = "?utm_source=rca-test&gclid=RcaTest-123"

    def test_parameters_kept(self):
        got = self.params(web={"/a" + self.QUERY: to("/b" + self.QUERY), "/b" + self.QUERY: page()})
        self.assertEqual((got[0]["result"], got[0]["parameters"]), ("kept", ""))

    def test_parameters_dropped_at_the_second_hop(self):
        got = self.params(web={"/a" + self.QUERY: to("/m" + self.QUERY), "/m" + self.QUERY: to("/b")})
        self.assertEqual((got[0]["result"], got[0]["parameters"], got[0]["at_hop"]), ("dropped", "utm_source; gclid", "2"))
        self.assertIn(SITE + "/a", self.group("P1")["addresses"])

    def test_a_parameter_that_comes_out_different(self):
        self.web["/b" + self.QUERY.lower()] = page()
        got = self.params(web={"/a" + self.QUERY: to("/b" + self.QUERY.lower())})
        self.assertEqual((got[0]["result"], got[0]["parameters"], got[0]["new_value"]), ("changed", "gclid", "gclid=rcatest-123"))

    def test_an_error_only_with_parameters(self):
        self.assertEqual(self.params(web={"/a" + self.QUERY: answer("x", 400)})[0]["result"], "error with parameters")

    def test_the_test_can_be_turned_off_and_failing_chains_are_left_out(self):
        self.web["/a"] = to("/b")
        self.listed("/a", params=True)
        self.assertNotIn(SITE + "/a", [r["address"] for r in self.rows("params.csv")])
        shutil.rmtree(self.out)
        self.sent.clear()
        self.listed("/a")
        self.assertFalse([u for u in self.sent if "utm_source" in u])
        self.assertIn("--no-param-test", self.text("02_findings.md"))

    def test_the_parameter_test_has_a_limit_and_landing_addresses_come_first(self):
        self.web["/b"] = page()
        self.web.update({f"/p{n}": to("/b") for n in range(20)})
        self.measure("--landing", self.file("p.txt", "\n".join(f"/p{n}" for n in range(20))), params=True)
        rows = self.rows("params.csv")
        self.assertEqual((len(rows), rows[0]["address"]), (ra.PARAM_TESTS, SITE + "/p0"))
        self.assertIn(f"The parameter test covered {ra.PARAM_TESTS} addresses. 8 more were left out", self.text("02_findings.md"))

    def test_every_state_of_the_map_check(self):
        self.web.update({"/n": page(), "/other": page(), "/1": to("/n"), "/2": to("/2b"), "/2b": to("/n"), "/3": to("/3b", 302), "/3b": to("/n"), "/4": to("/other"),
                         "/5": page(), "/7": to("/7"), "/8": to("/n"), "/moved": to("/n"), "/9": page(), "/shut": page(), "/robots.txt": robots("User-agent: *\nDisallow: /shut")})
        pairs = [("/1", "/n"), ("/2", "/n"), ("/3", "/n"), ("/4", "/n"), ("/5", "/n"), ("/6", "/n"), ("/7", "/n"), ("/8", "/moved"), ("/9", "/nowhere"), ("/shut", "/n")]
        self.measure("--map", self.file("m.csv", "\n".join(",".join(p) for p in pairs)))
        states = [r["state"] for r in self.rows("map-check.csv")]
        self.assertEqual(states, ["as mapped", "by a chain", "temporary", "elsewhere", "not redirected", "error", "loop", "new address moved on", "new address fails", "not known"])
        faults = [g["about"] for g in self.groups() if g["findings"] == ["M1"]]
        self.assertEqual(sorted(faults), sorted(f"map: {s}" for s in ra.MAP_STATES if s != "as mapped"))

    def test_the_new_address_is_looked_at_before_the_old_one(self):
        self.web.update({"/a": to("/a"), "/moved": to("/n"), "/n": page()})
        self.measure("--map", self.file("m.csv", "/a,/moved"))
        self.assertEqual(self.rows("map-check.csv")[0]["state"], "new address moved on")

    def test_links_sitemap_entries_and_tags_to_update(self):
        menu = links("/old")
        self.web.update({"/": page("Home", menu + links("/p", "/q", "/dead")), "/p": page("P", menu, '<link rel="canonical" href="/old">'), "/q": page("Q"),
                         "/old": to("/new"), "/new": page("New"), "/dead": to("/gone"), "/sitemap.xml": sitemap(SITE + "/old", SITE + "/q", SITE + "/lost")})
        self.measure(crawl=True)
        rows = self.rows("links-to-update.csv")
        self.assertEqual([(r["page"], r["link"], r["use_instead"], r["on_pages"], r["spread"]) for r in rows], [
            (SITE + "/", "/old", SITE + "/new", "2", "on most pages"), (SITE + "/p", "/old", SITE + "/new", "2", "on most pages"), (SITE + "/", "/dead", "", "1", "")])
        self.assertEqual([(r["address"], r["end"]) for r in self.rows("sitemap-to-update.csv")], [(SITE + "/old", "page"), (SITE + "/lost", "404")])
        self.assertEqual([(r["page"], r["tag"], r["use_instead"]) for r in self.rows("tags-to-update.csv")], [(SITE + "/p", "canonical", SITE + "/new")])
        self.assertEqual([self.group(i)["fix_kind"] for i in ("S1", "S2", "S3")], ["links", "sitemap", "tags"])

    def test_a_refused_end_is_not_known_in_the_sheets(self):
        words = "not known: this tool was refused (403)"
        self.web.update({"/": page("Home", links("/members"), '<link rel="canonical" href="/members">'), "/members": to("/members/"), "/members/": answer("no", 403),
                         "/sitemap.xml": sitemap(SITE + "/members", SITE + "/members/")})
        self.measure(crawl=True)
        for name, count in (("links-to-update.csv", 1), ("sitemap-to-update.csv", 2), ("tags-to-update.csv", 1)):
            self.assertEqual([(r["end"], r["use_instead"]) for r in self.rows(name)], [(words, "")] * count, name)
        self.assertIn(f"| {SITE}/members | {words} |", self.text("02_findings.md"))


class RequestsTest(Folder):
    def test_no_address_twice_and_get_only(self):
        self.web.update({"/": page("Home", links("/a", "/b")), "/a": to("/b"), "/b": page(), "/sitemap.xml": sitemap(SITE + "/a")})
        self.listed("/a", "/b", crawl=True, params=True)
        self.assertEqual(len(self.sent), len(set(self.sent)))
        self.assertEqual(self.methods, {"GET"})
        self.assertTrue(self.slept and set(self.slept) == {0.5})

    def test_robots_is_obeyed_outside_even_when_it_is_set_aside_at_home(self):
        shut = robots("User-agent: *\nDisallow: /")
        self.web.update({"/robots.txt": shut, "https://out.example.net/robots.txt": shut, "/a": to("https://out.example.net/x"), "https://out.example.net/x": page()})
        self.measure("--urls", self.file("l.txt", "/a"), "--ignore-robots")
        self.assertEqual(self.chain("/a")["end"], "robots")
        self.assertNotIn("https://out.example.net/x", self.sent)
        self.assertEqual(self.sent.count("https://out.example.net/robots.txt"), 1)
        text = self.text("02_findings.md")
        self.assertIn("could not be followed to the end", text)
        self.assertIn("--ignore-robots", text)

    def test_the_limit_for_outside_hosts(self):
        self.addCleanup(setattr, ra, "OUTSIDE_REQUESTS", ra.OUTSIDE_REQUESTS)
        ra.OUTSIDE_REQUESTS = 3
        outside = [f"https://out.example.net/{n}" for n in range(4)]
        self.web.update({u: page() for u in outside})
        self.listed(*outside)
        self.assertEqual([self.chain(u)["end"] for u in outside], ["page", "page", "not followed", "not followed"])
        self.assertEqual(self.chain(outside[3])["findings"], {})
        self.assertEqual(len([u for u in self.sent if "out.example.net" in u]), 3)
        self.assertIn("The limit of 3 requests to outside hosts was reached", self.text("02_findings.md"))

    def test_a_longer_delay_of_robots_txt_is_kept(self):
        self.web["/robots.txt"] = robots("User-agent: *\nCrawl-delay: 3")
        self.listed("/a")
        self.assertIn(3, self.slept)


class AgainTest(Folder):
    def test_a_second_run_needs_force_and_then_asks_for_nothing(self):
        self.web.update({"/": page("Home", links("/a")), "/a": to("/b"), "/b": page()})
        self.measure(crawl=True, params=True)
        self.assertIn("--force", self.refused("measure", "--site", SITE, "--out", self.out))
        before, chains = len(self.sent), self.json("01_chains.json")["chains"]
        self.measure("--force", crawl=True, params=True)
        self.assertEqual((len(self.sent), self.json("01_chains.json")["chains"]), (before, chains))
        self.measure("--force", "--recrawl", crawl=True, params=True)
        self.assertEqual(len(self.sent), 2 * before)

    def test_a_folder_of_another_site_is_refused(self):
        self.measure()
        self.assertIn("another folder", self.refused("measure", "--site", "https://other.example.net/", "--out", self.out, "--force"))

    def test_an_edited_audit_file_is_kept(self):
        self.web["/a"] = to("/b")
        self.listed("/a")
        audit = self.json(ra.AUDIT_FILE)
        audit["ask"] = ["Which page?"]
        with open(os.path.join(self.out, ra.AUDIT_FILE), "w", encoding="utf-8") as f:
            json.dump(audit, f)
        self.assertIn("was edited, so it was kept", self.measure("--urls", self.file("l.txt", "/a\n/c"), "--force"))
        self.assertEqual(self.json(ra.AUDIT_FILE)["ask"], ["Which page?"])
        self.assertNotEqual(self.json(ra.NEW_AUDIT_FILE)["fingerprint"], audit["fingerprint"])
        self.assertIn("belongs to another measurement", self.refused("finalize", "--out", self.out))


class Decided(Folder):
    """Ways to fill the audit file."""

    def audit(self, change=None, decision: str = "fix", why: str = "it was read and judged", targets=None) -> dict:
        """Decide every group alike, choose targets, name everything in one fix, then change what a test is about."""
        audit = self.json(ra.AUDIT_FILE)
        live = {g["id"] for g in ra.Looked(ra.Measured(self.out), audit["looks"]).groups}
        for group in audit["groups"]:
            group.update(decision=decision, why=why)
        for entry in audit["targets"]:
            entry.update(target=(targets or {}).get(entry["address"][len(SITE):], "gone"))
        if decision == "fix":
            audit["fixes"] = [{"rank": 1, "what": "Send each old address straight to its page", "groups": [g["id"] for g in audit["groups"] if g["id"] in live], "effort": "small",
                               "who": "developer"}]
        if change:
            change(audit)
        with open(os.path.join(self.out, ra.AUDIT_FILE), "w", encoding="utf-8") as f:
            json.dump(audit, f)
        return audit

    def problems(self, change=None, **more) -> str:
        self.audit(change, **more)
        err = self.refused("finalize", "--out", self.out)
        self.assertFalse(os.path.exists(os.path.join(self.out, ra.SUMMARY_FILE)))
        self.assertIn("nothing was written", err)
        return err

    def finalize(self, change=None, **more) -> str:
        self.audit(change, **more)
        return self.ok("finalize", "--out", self.out)

    def id_of(self, finding: str) -> str:
        return self.group(finding)["id"]


class LookTest(Decided):
    def suspect(self) -> None:
        self.web.update({"/a": to("/b"), "/b": page(text="Wait.", body="<script>location.href='/c'</script>"), "/c": page("Goal")})
        self.listed("/a", "/c")

    def look(self, address: str, landed: str, *more) -> str:
        return self.ok("look", "--out", self.out, "--address", SITE + address, "--landed", SITE + landed, *more)

    def test_the_browser_lands_somewhere_else(self):
        self.suspect()
        sent = len(self.sent)
        self.assertIn(f"K3: a script redirect leads to {SITE}/c", self.look("/b", "/c"))
        self.assertEqual(len(self.sent), sent)
        self.finalize()
        self.assertEqual([(r["from"], r["to"]) for r in self.rows("redirect-map.csv") if r["from"].endswith("/a")], [(SITE + "/a", SITE + "/c")])
        shown = self.text("04_summary.md").split("## What a browser showed")[1].split("## What to ask")[0]
        self.assertIn(f"{SITE}/b lands on {SITE}/c and shows a page", shown)
        self.assertIn(f"{SITE}/a: K3: a script redirect leads to {SITE}/c", shown)

    def test_a_suspect_without_a_hop_needs_a_look_before_it_can_be_fixed(self):
        self.web.update({"/s": page(text="Wait.", body="<script>location.href='/c'</script>"), "/c": page("Goal")})
        self.listed("/s", "/c")
        name = self.id_of("K3")
        self.assertEqual(self.group("K3")["fix_kind"], "look")
        self.assertIn(f"{name}: nobody has opened these pages in a browser. Open one, store what it shows with `look`, or decide `ask`", self.problems())
        self.look("/s", "/c")
        self.finalize()
        self.assertIn((SITE + "/s", SITE + "/c", "rows"), [(r["from"], r["to"], r["fix_kind"]) for r in self.rows("redirect-map.csv")])

    def test_suspects_that_nobody_looked_at_can_be_a_question(self):
        self.web["/s"] = page(text="Wait.", body="<script>location.href='/c'</script>")
        self.listed("/s")
        name = self.id_of("K3")
        self.finalize(lambda a: (next(g for g in a["groups"] if g["id"] == name).update(decision="ask"), a["fixes"][0]["groups"].remove(name)))

    def test_finalize_refuses_a_look_at_an_address_that_is_not_in_the_run(self):
        self.suspect()
        entry = {"address": SITE + "/zzz", "landed": SITE + "/c", "shows": "page"}
        self.assertIn(f"looks: {SITE}/zzz is neither a start address nor the end of a chain", self.problems(lambda a: a["looks"].append(entry)))

    def test_the_same_address_and_a_page_clears_a_suspect(self):
        self.suspect()
        cleared = self.id_of("K3")
        self.assertIn("the suspect is cleared", self.look("/b", "/b"))
        alone = {"rank": 2, "what": "Repair the script", "groups": [cleared], "effort": "small", "who": ""}
        self.assertIn(f"a look has cleared {cleared}", self.problems(lambda a: a["fixes"].append(alone)))
        self.finalize(lambda a: a["fixes"][0]["groups"].append(cleared))           # beside other groups it is passed over
        group = next(g for g in self.json("04_summary.json")["groups"] if g["id"] == cleared)
        self.assertEqual(group["decision"], "no longer holds: a browser gets a page")
        self.assertNotIn(cleared, self.json("04_summary.json")["fixes"][0]["groups"])
        self.assertNotIn("may redirect by script", self.text("04_summary.md"))

    def test_a_refusal_that_a_browser_does_not_get(self):
        self.web.update({"/a": to("/b"), "/b": answer("no", 403)})
        self.listed("/a")
        self.assertIn("C2 no longer holds", self.look("/b", "/b"))
        out = self.finalize()
        self.assertEqual((self.rows("needs-a-target.csv"), "nobody has looked" in out), ([], False))
        self.assertNotIn("The server treats this tool differently", out)
        summary = self.json("04_summary.json")
        self.assertIn("The server treats this tool differently", summary["browser"][0]["follows"][0]["what"])
        self.assertFalse([c for c in summary["cautions"] if "look" in c])
        self.assertIn("0 addresses need a target (0 open). 1 when measured, 0 now: a look showed a page for 1 address.", out)

    def test_an_error_in_the_browser_makes_a_new_group_that_needs_a_decision(self):
        self.web.update({"/a": to("/b"), "/b": page()})
        self.listed("/a")
        out = self.look("/a", "/x", "--shows", "error")
        self.assertIn("New group L1", out)
        self.assertEqual(self.json(ra.AUDIT_FILE)["targets"], [{"address": SITE + "/a", "target": None, "why": ""}])
        self.assertIn("L1", self.problems(lambda a: a["groups"][-1].update(decision=None)))
        self.finalize(targets={"/a": SITE + "/"})
        self.assertEqual(self.rows("needs-a-target.csv")[0]["decision"], "target")

    def test_a_second_look_takes_the_place_of_the_first(self):
        self.web.update({"/a": to("/b"), "/b": page()})
        self.listed("/a")
        self.look("/a", "/x")
        self.assertIn("in place of the earlier look", self.look("/a", "/b"))
        audit = self.json(ra.AUDIT_FILE)
        self.assertEqual((len(audit["looks"]), [g for g in audit["groups"] if g["id"].startswith("L")]), (1, []))

    def test_what_look_refuses(self):
        self.suspect()
        self.assertIn("neither a start address", self.refused("look", "--out", self.out, "--address", SITE + "/zzz", "--landed", SITE + "/"))
        for landed in ("not an address", "about:blank", "/c"):
            self.assertIn("no http or https address", self.refused("look", "--out", self.out, "--address", SITE + "/b", "--landed", landed))


class FinalizeTest(Decided):
    def setUp(self) -> None:
        super().setUp()
        self.web.update({"/a": to("/b"), "/b": to("/c"), "/c": to("/d"), "/d": page("Desk lamps"), "/bad": to("/gone"), "/home": to("/"), "/t": to("/d", 302)})

    def run_it(self, *more) -> None:
        self.listed("/a", "/bad", "/home", "/t", *more)

    def test_the_map(self):
        self.run_it("/b")
        self.finalize(targets={"/bad": SITE + "/d"})
        rows = {r["from"][len(SITE):]: r for r in self.rows("redirect-map.csv")}
        self.assertEqual(sorted(rows), ["/a", "/b", "/bad", "/t"])         # /c is one hop from the end, /home already goes there in one
        self.assertEqual({r["to"] for r in rows.values()}, {SITE + "/d"})
        self.assertEqual((rows["/a"]["code"], rows["/a"]["hops_now"], rows["/a"]["why"], rows["/bad"]["fix_kind"]), ("301", "3", "L1", "target"))

    def test_an_address_in_the_middle_gets_a_row_once(self):
        self.web["/a2"] = to("/b")
        self.run_it("/a2")
        self.finalize()
        froms = [r["from"] for r in self.rows("redirect-map.csv")]
        self.assertEqual((froms.count(SITE + "/b"), len(froms), len(set(froms))), (1, len(set(froms)), len(froms)))

    def test_a_middle_address_on_an_outside_host_gets_no_row(self):
        self.web.update({"/o": to("https://out.example.net/1"), "https://out.example.net/1": to("https://out.example.net/2"), "https://out.example.net/2": to("/d"),
                         "https://out.example.net/d": page()})
        self.listed("/o")
        self.finalize()
        self.assertEqual([r["from"] for r in self.rows("redirect-map.csv")], [SITE + "/o"])

    def test_a_kept_group_gets_no_row(self):
        self.run_it()
        self.finalize(lambda a: [g.update(decision="keep", why="it is meant for now") for g in a["groups"] if g["id"] == self.id_of("K1")] and
                      a["fixes"][0]["groups"].remove(self.id_of("K1")))
        self.assertNotIn(SITE + "/t", [r["from"] for r in self.rows("redirect-map.csv")])

    def test_a_better_target_for_an_address_that_ends_on_the_start_page(self):
        self.run_it()
        self.finalize(lambda a: a["targets"].append({"address": SITE + "/home", "target": SITE + "/d", "why": ""}))
        self.assertIn((SITE + "/home", SITE + "/d"), [(r["from"], r["to"]) for r in self.rows("redirect-map.csv")])

    def test_what_was_decided_about_targets(self):
        self.web["/bad2"] = to("/gone2")
        self.run_it("/bad2")
        self.finalize(lambda a: a["targets"][1].update(target=None, why="the owner knows the range"))
        self.assertEqual([(r["decision"], r["target"], r["note"]) for r in self.rows("needs-a-target.csv")], [("gone", "", "it was read and judged"), ("open", "", "the owner knows the range")])
        self.assertIn("the owner knows the range", self.text("04_summary.md").split("## What to ask the owner")[1])

    def test_groups_need_decisions(self):
        self.run_it()
        name = self.id_of("C2")
        self.assertIn(f"{name} (C2, 301 path => 404): it has no decision", self.problems(lambda a: a["groups"][0].update(decision=None)))
        self.assertIn("it has no decision", self.problems(lambda a: next(g for g in a["groups"] if g["id"] == self.id_of("L1")).update(decision=None)))
        self.assertIn("the decision is 'maybe'", self.problems(lambda a: a["groups"][0].update(decision="maybe")))
        self.assertIn("`keep` needs a `why`", self.problems(lambda a: a["groups"][0].update(decision="keep", why="fine")))
        self.assertIn("`ask` needs a `why`", self.problems(lambda a: a["groups"][0].update(decision="ask", why="")))
        self.assertIn("whether the page fits", self.problems(lambda a: next(g for g in a["groups"] if g["id"] == self.id_of("T1")).update(why="")))
        self.assertIn("there is no group G99", self.problems(lambda a: a["groups"].append({"id": "G99", "decision": "fix"})))

    def test_t4_needs_a_why(self):
        self.web["/d"] = page("Page not found")
        self.run_it()
        self.assertIn("what the page shows", self.problems(lambda a: next(g for g in a["groups"] if g["id"] == self.id_of("T4")).update(why="")))

    def test_fixes_are_checked(self):
        self.run_it()
        first = self.id_of("C2")

        def fix(**change):
            return lambda a: a["fixes"][0].update(**change)
        self.assertIn(f"{first}: it is decided `fix`, and no fix names it", self.problems(lambda a: a["fixes"][0]["groups"].remove(first)))
        self.assertIn("there is no group G77", self.problems(lambda a: a["fixes"][0]["groups"].append("G77")))
        self.assertIn(f"{first} is not decided `fix`", self.problems(lambda a: a["groups"][0].update(decision="keep", why="it is meant so")))
        self.assertIn("`what` is empty", self.problems(fix(what="")))
        self.assertIn("effort is 'tiny'", self.problems(fix(effort="tiny")))
        self.assertIn("name the groups", self.problems(fix(groups=[])))
        self.assertIn("ranks", self.problems(fix(rank=2)))
        self.assertIn("ranks", self.problems(lambda a: a["fixes"].append(dict(a["fixes"][0]))))

    def test_targets_are_checked(self):
        self.run_it()
        for target, words in ((SITE + "/nowhere", "no address of this run"), (SITE + "/gone", "answered 404"), (SITE + "/c", "redirects itself"), (7, "an address, `gone` or null")):
            self.assertIn(words, self.problems(targets={"/bad": target}))
        self.assertIn("say in `why`", self.problems(lambda a: a["targets"][0].update(target=None, why="")))
        self.assertIn("a group with T1, T2, T3, T4 or M1 that is decided `fix`. Take the entry out", self.problems(lambda a: a["targets"].append({"address": SITE + "/t", "target": SITE + "/d", "why": ""})))
        self.assertIn("two entries", self.problems(lambda a: a["targets"].append(dict(a["targets"][0]))))
        self.assertIn("nothing would carry this target out", self.problems(lambda a: a["groups"][0].update(decision="keep", why="it is meant so")))
        self.assertIn("there is no entry for this address", self.problems(lambda a: a["targets"].clear()))

    def test_every_problem_is_printed_at_once(self):
        self.run_it()
        err = self.problems(lambda a: (a["groups"][0].update(decision=None), a["fixes"][0].update(effort="", what=""), a.update(ask="no list")))
        self.assertGreaterEqual(err.count("\n- "), 4)

    def test_cautions(self):
        self.web["/no"] = to("/no2")
        self.web["/no2"] = answer("x", 403)
        self.web["/s"] = page(text="Wait.", body="<script>location.href='/c'</script>")
        self.run_it("/no", "/s")
        out = self.finalize(lambda a: (next(g for g in a["groups"] if g["id"] == self.id_of("T1")).update(decision="keep", why="the page was merged"),
                                       a["fixes"][0]["groups"].remove(self.id_of("T1")),
                                       next(g for g in a["groups"] if g["id"] == self.id_of("K3")).update(decision="ask", why="does this page lead on?"),
                                       a["fixes"][0]["groups"].remove(self.id_of("K3")), a["groups"][-1].update(decision=None),
                                       a["fixes"][0]["groups"].remove(a["groups"][-1]["id"])), targets={"/bad": SITE + "/d"})
        for words in ("401, 403 or 429", "chosen by hand", "1 old address keeps ending on", "1 group has no decision", "may redirect by script"):
            self.assertIn(words, out)

    def test_cautions_about_limits(self):
        self.web["/"] = page("Home", links("/a", "/bad"))
        self.measure("--urls", self.file("l.txt", "/a\n/bad"), "--max-pages", 1, "--max-urls", 5, crawl=True)
        out = self.finalize()
        self.assertIn("left out by --max-urls", out)
        self.assertIn("the crawl stopped at its limit", out)

    def test_improve_groups_past_the_first_twenty_may_stay_open(self):
        for n in range(ra.DECIDE_TOP + 2):
            self.web[f"/z{n}-0"] = to(f"/z{n}-1", 302)
            self.web[f"/z{n}-1"] = page(f"T{n}", head='<meta name="robots" content="noindex">')
        self.listed(*(f"/z{n}-0" for n in range(ra.DECIDE_TOP + 2)))
        must = ra.must_decide(self.groups())
        self.assertEqual(len([g for g in self.groups() if g["id"] in must and g["class"] == "improve"]), ra.DECIDE_TOP)
        out = self.finalize(lambda a: ([g.update(decision=None) for g in a["groups"] if g["id"] not in must],
                                       a["fixes"][0].update(groups=[g["id"] for g in a["groups"] if g["decision"]])))
        self.assertIn("groups have no decision", out)

    def test_the_files_and_their_columns(self):
        self.run_it()
        self.finalize()
        for name, columns in (("chains.csv", ra.CHAIN_COLUMNS), ("hops.csv", ra.HOP_COLUMNS), ("shared-hops.csv", ra.SHARED_COLUMNS), ("links-to-update.csv", ra.LINK_COLUMNS),
                              ("sitemap-to-update.csv", ra.SITEMAP_COLUMNS), ("tags-to-update.csv", ra.TAG_COLUMNS), ("params.csv", ra.PARAM_COLUMNS),
                              ("redirect-map.csv", ra.REDIRECT_MAP_COLUMNS), ("needs-a-target.csv", ra.TARGET_COLUMNS), ("fixes.csv", ra.FIX_COLUMNS)):
            with open(os.path.join(self.out, name), "rb") as f:
                self.assertTrue(f.read(3) == b"\xef\xbb\xbf", name)
            self.assertEqual(self.text(name).splitlines()[0].split(","), columns, name)
        self.assertFalse(os.path.exists(os.path.join(self.out, "changes.csv")))
        order = re.findall(r"^## (.+)$", self.text("04_summary.md"), re.M)
        self.assertEqual(order, ["The front door", "Fixes, in order", "Groups, and what was decided", "The redirect map", "Addresses that need a target",
                                 "Links, sitemap entries and tags to update", "Tracking parameters", "The map check", "What a browser showed", "What to ask the owner", "Check before you send this", "Counts",
                                 "Limits"])
        order = re.findall(r"^## (.+)$", self.text("02_findings.md"), re.M)
        self.assertEqual(order, ["Read this first", "The front door", "Groups", "Shared redirects", "Addresses that need a target", "Many addresses, one page", "Tracking parameters",
                                 "Links, sitemap entries and tags to update", "The map check", "Script suspects", "What to decide", "Limits"])

    def test_a_rule_group_is_said_in_words(self):
        for n in range(ra.RULE_MIN):
            self.web.update({f"http://example.com/r{n}": to(f"https://example.com/r{n}"), f"https://example.com/r{n}": to(f"{SITE}/r{n}"), f"/r{n}": page()})
        self.listed(*(f"http://example.com/r{n}" for n in range(ra.RULE_MIN)))
        self.finalize()
        self.assertIn("one rule on the server does all 5. It has to set the final form of scheme, www in one redirect", self.text("04_summary.md"))

    def test_a_text_from_a_page_cannot_run_as_a_formula(self):
        self.web.update({"/f": to("/g", 302), "/g": page("=SUM(A1)")})
        self.listed("/f")
        self.assertIn("'=SUM(A1)", {r["title"] for r in self.rows("chains.csv")})


class SecondRoundTest(Decided):
    """What a first user of the tool ran into."""
    QUERY = "?utm_source=rca-test&gclid=RcaTest-123"

    def mapped(self, *rows, **more) -> None:
        self.measure("--map", self.file("plan.csv", "\n".join(rows) + "\n"), **more)

    def about(self, text: str) -> str:
        return next(g["id"] for g in self.groups() if g["about"].startswith(text))

    def set(self, **words):
        """A change that gives groups, named by their id, another decision than `fix`."""
        def change(audit):
            for name, word in words.items():
                next(g for g in audit["groups"] if g["id"] == name)["decision"] = word
                audit["fixes"][0]["groups"].remove(name)
        return change

    def map_rows(self) -> dict:
        return {r["from"].replace(SITE, ""): r for r in self.rows("redirect-map.csv")}

    def cautions(self) -> str:
        return "\n".join(self.json("04_summary.json")["cautions"])

    # 1. the map check
    def test_fix_on_the_map_check_does_what_the_map_says(self):
        self.web.update({"/n": page(), "/x": page(), "/self": page(), "/else": to("/x"), "/temp": to("/n", 302), "/chain": to("/m"), "/m": to("/n")})
        self.mapped("/self,/n", "/else,/n", "/temp,/n", "/chain,/n")
        self.finalize()
        rows = self.map_rows()
        self.assertEqual({k: (r["to"], r["why"], r["code"]) for k, r in rows.items()}, {
            "/self": (SITE + "/n", "M1", "301"), "/else": (SITE + "/n", "M1", "301"), "/temp": (SITE + "/n", "M1", "301"), "/chain": (SITE + "/n", "L1", "301")})
        self.assertNotIn("nothing in the sheets", "\n".join(c for c in self.json("04_summary.json")["cautions"] if self.about("map: ") in c))

    def test_a_chosen_target_wins_over_the_map(self):
        self.web.update({"/n": page(), "/x": page(), "/self": page()})
        self.mapped("/self,/n", "/x,/n")
        self.finalize(lambda a: a["targets"].append({"address": SITE + "/self", "target": SITE + "/x", "why": ""}))
        self.assertEqual({k: r["to"] for k, r in self.map_rows().items()}, {"/self": SITE + "/n", "/x": SITE + "/n"})     # /x is sent on itself, so the row goes to the end
        self.finalize(lambda a: a["targets"][0].update(target=SITE + "/"))
        self.assertEqual(self.map_rows()["/self"]["to"], SITE + "/")

    def test_a_new_address_that_moved_on_or_is_no_page(self):
        self.web.update({"/n": page(), "/moved": to("/n"), "/right": to("/n"), "/self": page(), "/other": page(), "/dead": to("/gone")})
        self.mapped("/right,/moved", "/self,/moved", "/other,/nowhere", "/dead,/nowhere")
        self.finalize(lambda a: a["targets"][0].update(target=None, why="the owner has to choose"))
        self.assertEqual({k: r["to"] for k, r in self.map_rows().items()}, {"/self": SITE + "/n"})
        self.assertIn("1 address of 2 already goes to the last page in one permanent redirect. There is nothing to change on the server. Correct the map.", self.text("04_summary.md"))
        needs = {r["address"].replace(SITE, ""): r for r in self.rows("needs-a-target.csv")}
        self.assertEqual((needs["/other"]["decision"], needs["/other"]["note"], needs["/other"]["why"]), ("open", f"The map's new address {SITE}/nowhere is no page: 404.", "M1"))
        self.assertEqual((needs["/dead"]["why"], needs["/dead"]["note"]), ("C2", "the owner has to choose"))
        self.assertIn("1 when measured, 2 now: the map's new address is no page for 1 address.", self.text("04_summary.md"))
        self.assertNotIn("nothing in the sheets carries it out", "\n".join(c for c in self.json("04_summary.json")["cautions"] if self.about("map: ") in c))

    def test_a_kept_redirect_wins_over_the_map(self):
        self.web.update({"/n": page(), "/temp": to("/n", 302)})
        self.mapped("/temp,/n")
        kept, plan = self.id_of("K1"), self.about("map: temporary")
        self.finalize(self.set(**{kept: "keep"}))
        self.assertEqual(self.map_rows(), {})
        self.assertIn(f"{kept} is decided keep and {plan} is decided fix, and both hold {SITE}/temp. The kept redirect wins", self.cautions())

    def test_a_fix_that_nothing_carries_out_is_said(self):
        self.web.update({"/a": to("/b"), "/b": page(head='<meta name="robots" content="noindex">')})
        self.listed("/a")
        self.finalize()
        for name in (self.id_of("T3"), self.id_of("S5")):
            self.assertIn(f"{name} is decided fix, and nothing in the sheets carries it out", self.cautions())

    # 2. who may get a target
    def test_every_group_that_may_take_a_target(self):
        for name, head in (("T2", '<link rel="canonical" href="/other">'), ("T3", '<meta name="robots" content="noindex">')):
            self.web.update({"/a": to("/b"), "/b": page(head=head), "/other": page()})
            self.listed("/a", "/other")
            self.assertIn(name, [i for g in self.groups() for i in g["findings"]])
            self.finalize(lambda a: a["targets"].append({"address": SITE + "/a", "target": SITE + "/other", "why": ""}))
            self.assertEqual(self.map_rows()["/a"]["to"], SITE + "/other", name)
            shutil.rmtree(self.out)

    def test_gone_for_an_address_that_ends_on_the_start_page(self):
        self.web["/old"] = to("/")
        self.listed("/old")
        out = self.finalize(lambda a: a["targets"].append({"address": SITE + "/old", "target": "gone", "why": ""}))
        row = self.rows("needs-a-target.csv")[0]
        self.assertEqual((row["address"], row["decision"], row["why"], row["note"]),
                         (SITE + "/old", "gone", "T1", "Take the redirect away, so that the address answers 404 or 410."))
        self.assertEqual(self.map_rows(), {})
        self.assertIn("0 addresses need a target (0 open). 1 address that ends on a page today is decided `gone`", out)
        self.assertNotIn(f"{self.id_of('T1')} is decided fix, and nothing", self.cautions())

    # 3 and 4. parameters
    def tracked(self) -> None:
        self.web.update({"/b": page(), "/drop": to("/b"), "/error": to("/b"), "/low": to("/b"), "/two": to("/m"), "/m": to("/b"), "/b" + self.QUERY.lower(): page(),
                         "/drop" + self.QUERY: to("/b"), "/error" + self.QUERY: answer("x", 404), "/low" + self.QUERY: to("/b" + self.QUERY.lower()),
                         "/two" + self.QUERY: to("/b")})
        for form in ("http://example.com/", "https://example.com/", "http://www.example.com/"):
            self.web[form + self.QUERY] = to(SITE + "/" + self.QUERY)
        self.web["/" + self.QUERY] = page()
        self.measure("--landing", self.file("ads.txt", "/drop\n/error\n/low\n/two\n"), params=True)

    def test_an_error_with_parameters_is_a_problem_of_its_own(self):
        self.tracked()
        group = self.group("P2")
        self.assertEqual((group["class"], group["about"], group["fix_kind"], group["addresses"]), ("problem", "error with parameters: 301 path => page", "tracking", [SITE + "/error"]))
        self.assertNotIn(SITE + "/error", [a for g in self.groups() if "P1" in g["findings"] for a in g["addresses"]])
        self.assertIn(group["id"], ra.must_decide(self.groups()))
        self.assertEqual(len(ra.FINDINGS), 23)

    def test_the_note_about_the_query_string(self):
        self.tracked()
        self.finalize()
        rows = self.map_rows()
        self.assertEqual({k: (r["note"], r["fix_kind"], r["why"]) for k, r in rows.items() if r["note"]}, {
            "/drop": ("Pass the query string on unchanged. Today utm_source and gclid are dropped at hop 1.", "tracking", "P1"),
            "/low": ("Pass the query string on unchanged. Today the value of gclid is changed at hop 1.", "tracking", "P1"),
            "/error": ("Pass the query string on unchanged. Today the address ends on 404 when it carries parameters.", "tracking", "P2"),
            "/two": ("Pass the query string on unchanged. Today utm_source and gclid are dropped at hop 1.", "rows", "L1")})
        self.assertIn("4 rows carry a note", self.text("04_summary.md"))

    def test_one_parameter_dropped_and_one_changed(self):
        row = {"result": "dropped", "parameters": ["utm_source"], "new_value": "gclid=x", "at_hop": 2}
        self.assertEqual(ra.param_note(row), "Pass the query string on unchanged. Today utm_source is dropped and the value of gclid is changed, first at hop 2.")

    def test_a_row_for_an_address_that_does_not_answer_says_so(self):
        self.web.update({"/n": page(), "https://dead.example.net/robots.txt": no_answer("tls: expired")})
        self.listed("https://dead.example.net/x", "/n")
        self.finalize(lambda a: a["targets"][0].update(target=SITE + "/n"))
        self.assertEqual(self.map_rows()["https://dead.example.net/x"]["note"], "This address does not answer today (certificate). The row works only once it does.")

    # 5. a temporary redirect that is kept
    def test_links_to_a_kept_temporary_redirect_stay(self):
        self.web.update({"/": page("Home", links("/sale", "/old"), '<link rel="canonical" href="/sale">'), "/sale": to("/s", 302), "/s": page(), "/old": to("/s"),
                         "/sitemap.xml": sitemap(SITE + "/sale")})
        self.measure(crawl=True)
        self.assertNotIn(ra.KEPT_LINK, self.text("links-to-update.csv"))
        self.finalize(self.set(**{self.id_of("K1"): "keep"}))
        self.assertEqual({r["link"]: r["use_instead"] for r in self.rows("links-to-update.csv")}, {"/sale": ra.KEPT_LINK, "/old": SITE + "/s"})
        for name in ("sitemap-to-update.csv", "tags-to-update.csv"):
            self.assertEqual([r["use_instead"] for r in self.rows(name)], [ra.KEPT_LINK], name)
        text = self.text("04_summary.md")
        self.assertIn("Of these, 1 link, 1 sitemap entry, 1 tag can stay as they are, because the redirect is kept.", text)
        self.assertIn(f"| {SITE}/sale | {ra.KEPT_LINK} |", text)
        self.assertIn(f"{self.id_of('S2')} is decided fix, and nothing in the sheets carries it out", self.cautions())
        self.finalize()                                                     # decided `fix` after all: the sheets follow
        self.assertNotIn(ra.KEPT_LINK, self.text("links-to-update.csv"))

    # 6. after a look
    def test_the_sheets_and_the_groups_follow_a_look(self):
        self.web.update({"/": page("Home", links("/members", "/stay")), "/members": to("/members/"), "/members/": answer("no", 403), "/stay": to("/stay/"), "/stay/": answer("no", 403),
                         "/account": page()})
        self.measure(crawl=True)
        name, count = self.id_of("C2"), len(self.groups())
        for address, landed in (("/members", "/account"), ("/stay", "/stay")):
            self.ok("look", "--out", self.out, "--address", SITE + address, "--landed", SITE + landed)
        self.finalize(lambda a: next(g for g in a["groups"] if g["id"] == name).update(decision="what", why=""))
        self.assertEqual([(r["link"], r["end"], r["use_instead"]) for r in self.rows("links-to-update.csv")], [("/members", "page (seen in a browser)", SITE + "/account")])
        summary = self.json("04_summary.json")
        self.assertEqual((summary["counts"]["groups"], summary["counts"]["groups that no longer hold"], summary["update_counts"]["links"]), (count, 1, 1))
        self.assertIn(f"| {name} | problem | C2 | 301 slash => 403 | 2 | no longer holds: a browser gets a page |", self.text("04_summary.md"))
        self.assertEqual([g["count"] for g in summary["groups"] if g["findings"] == ["S1"]], [1])

    # third round: what the sheets say after the decisions, and wordings
    def test_the_sheets_name_the_target_that_was_decided(self):
        self.web.update({"/": page("Home", links("/dead", "/gone1", "/open", "/temp", "/fine"), '<link rel="canonical" href="/dead">'), "/dead": to("/x"), "/gone1": to("/x"),
                         "/open": to("/x"), "/temp": to("/n", 302), "/fine": to("/n"), "/n": page(), "/p": page(), "/sitemap.xml": sitemap(SITE + "/dead", SITE + "/gone1")})
        self.mapped("/fine,/p", "/dead,/p", crawl=True)
        self.assertEqual({r["use_instead"] for r in self.rows("links-to-update.csv") if r["link"] == "/dead"}, {""})

        def choose(audit):
            for entry in audit["targets"]:
                entry.update({"/dead": {"target": SITE + "/p"}, "/open": {"target": None, "why": "the owner has to choose"}}.get(entry["address"][len(SITE):], {}))
            self.set(**{self.id_of("K1"): "keep"})(audit)
        self.finalize(choose)
        want = {"/dead": SITE + "/p", "/gone1": ra.GONE_LINK, "/open": "", "/temp": ra.KEPT_LINK, "/fine": SITE + "/p"}
        self.assertEqual({r["link"]: r["use_instead"] for r in self.rows("links-to-update.csv")}, want)
        self.assertEqual({r["address"][len(SITE):]: r["use_instead"] for r in self.rows("sitemap-to-update.csv")}, {k: want[k] for k in ("/dead", "/gone1")})
        self.assertEqual([r["use_instead"] for r in self.rows("tags-to-update.csv")], [SITE + "/p"])
        self.assertIn(f"| {SITE}/gone1 | {ra.GONE_LINK} |", self.text("04_summary.md"))

    def test_the_caution_for_a_kept_page_gives_the_number(self):
        self.web.update({f"/o{n}": to("/") for n in range(3)})
        for count, words in ((3, "3 old addresses keep ending on"), (1, "1 old address keeps ending on")):
            self.listed(*(f"/o{n}" for n in range(count)))
            self.finalize(self.set(**{self.id_of("T1"): "keep"}))
            self.assertIn(words, self.cautions())
            self.assertIn("Google's page on site moves warns about many old addresses", self.cautions())
            self.assertEqual("It says nothing about a single address" in self.cautions(), count == 1)
            shutil.rmtree(self.out)

    def test_what_is_said_about_long_chains(self):
        self.line_of(11)
        value = ra.chain_findings(self.trace("/h0"), ["list"])["C3"]
        self.assertEqual(value, "11 hops: within the 20 redirects the Fetch standard allows a browser, and more than the 10 hops Google's crawlers follow by default. "
                                "Not every browser or other client follows that many")
        self.line_of(21)
        self.assertIn("past the 10 hops Google's crawlers follow by default, and past the 20", ra.chain_findings(self.trace("/h0"), ["list"])["C3"])

    def test_the_skipped_http_hop_is_named_only_with_hsts(self):
        for header, said in (({}, False), ({"strict_transport_security": "max-age=100"}, True)):
            self.web["/"] = page("Home", **header)
            self.measure()
            self.finalize()
            for name in ("02_findings.md", "04_summary.md"):
                self.assertEqual("skips the http hop" in self.text(name), said, name)
            shutil.rmtree(self.out)

    # 7. decide
    def test_a_decided_group_is_not_called_decide_any_more(self):
        self.web.update({"/t": to("/d", 302), "/d": page()})
        self.listed("/t")
        self.finalize()
        self.assertEqual(self.map_rows()["/t"]["fix_kind"], "rows")
        self.assertNotIn("decide 1", self.text("04_summary.md"))

    # 8. some of many
    def test_a_target_for_only_some_of_the_addresses_on_one_page(self):
        self.web.update({"/d": page(), **{f"/o{n}": to("/") for n in range(4)}})
        self.listed("/d", *(f"/o{n}" for n in range(4)))
        name = self.id_of("T1")
        self.finalize(lambda a: a["targets"].append({"address": SITE + "/o1", "target": SITE + "/d", "why": ""}))
        self.assertIn(f"{name}: 1 of 4 addresses got another target. The other 3 keep ending on {SITE}/", self.cautions())
        def choose(targets):
            return lambda a: a.update(targets=[{"address": f"{SITE}/o{n}", "target": target, "why": ""} for n, target in targets.items()])
        self.finalize(choose({1: SITE + "/d", 2: "gone"}))
        self.assertIn(f"{name}: 2 of 4 addresses got another target or `gone`. The other 2 keep", self.cautions())
        self.finalize(choose(dict.fromkeys(range(4), SITE + "/d")))
        self.assertNotIn("got another target", self.cautions())

    # 9. two groups, two decisions
    def test_a_question_and_a_fix_on_one_address(self):
        self.web.update({"/n": page(), "/temp": to("/n", 302)})
        self.mapped("/temp,/n")
        asked = self.id_of("K1")
        self.finalize(self.set(**{asked: "ask"}))
        self.assertIn(f"{asked} is a question for the owner", self.cautions())

    def test_keeping_the_page_and_shortening_the_way_do_not_clash(self):
        self.web.update({"/a": to("/b"), "/b": to("/")})
        self.listed("/a")
        self.finalize(self.set(**{self.id_of("T1"): "keep"}))
        self.assertIn("/a", self.map_rows())
        self.assertNotIn("is decided keep and", self.cautions())

    def test_a_kept_redirect_gets_no_row_for_its_parameters(self):
        self.web.update({"/t": to("/b", 302), "/b": page()})
        self.measure("--landing", self.file("ads.txt", "/t"), params=True)
        kept = self.id_of("K1")
        self.finalize(self.set(**{kept: "keep"}))
        self.assertNotIn("/t", self.map_rows())
        self.assertIn(f"{kept} is decided keep and", self.cautions())

    # 11. one name, two files
    def test_a_map_with_the_name_of_the_map_that_is_written(self):
        self.web.update({"/a": to("/b"), "/b": page()})
        out = self.measure("--map", self.file("redirect-map.csv", "/a,/b\n"))
        self.assertIn(f"The new one will be {os.path.join(self.out, 'redirect-map.csv')}", out)
        self.finalize()
        self.sent.clear()
        err = self.refused("measure", "--site", SITE, "--out", self.out, "--force", "--map", os.path.join(self.out, "redirect-map.csv"))
        self.assertIn("is the file that finalize writes", err)
        self.assertEqual(self.sent, [])

    # an earlier audit
    def test_a_later_audit_after_one_without_p2_and_without_notes(self):
        self.tracked()
        self.finalize()
        path = os.path.join(self.out, ra.SUMMARY_FILE)
        old = self.json(ra.SUMMARY_FILE)
        for row in old["map"]:
            row.pop("note")
        for row in old["compare"]["map"]:
            row.pop("params", None)
        old["compare"]["counts"].pop("addresses with P2")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(old, f)
        earlier, self.out = self.out, os.path.join(self.dir, "second")
        self.measure("--landing", self.file("ads.txt", "/drop\n/error\n/low\n/two\n"), "--previous", earlier, params=True)
        self.finalize()
        counts = {r["note"]: (r["then"], r["now"]) for r in self.rows("changes.csv") if r["kind"] == "count"}
        self.assertEqual(counts["addresses with P2"], ("not counted", "1"))
        self.assertIn("addresses with P1 (then with those that ended on an error)", counts)

    def test_a_row_about_the_query_string_is_done_only_when_the_test_says_so(self):
        self.tracked()
        self.finalize()
        self.web.update({"/drop" + self.QUERY: to("/b" + self.QUERY), "/b" + self.QUERY: page(), "/two": to("/b")})
        earlier, self.out = self.out, os.path.join(self.dir, "second")
        self.measure("--landing", self.file("ads.txt", "/drop\n/error\n/two\n"), "--previous", earlier, params=True)
        got = {r["address"].replace(SITE, ""): r["change"] for r in self.json("02_findings.json")["changes"] if r["kind"] == "map row"}
        self.assertEqual({k: got[k] for k in ("/drop", "/error", "/two", "/low")}, {"/drop": "done", "/error": "not done", "/two": "partly", "/low": "not known"})


class PreviousTest(Decided):
    def test_words_for_a_map_row_and_a_chain(self):
        ends = page("End")
        for name in ("done", "same", "part", "temp", "else", "broke"):
            self.web.update({f"/{name}": to(f"/{name}1"), f"/{name}1": to(f"/{name}2"), f"/{name}2": to(f"/{name}3"), f"/{name}3": ends})
        self.web.update({"/heal": to("/none"), "/grow": to("/g1", 302), "/g1": ends})
        first = [f"/{n}" for n in ("done", "same", "part", "temp", "else", "broke", "heal", "grow")]
        self.listed(*first)
        self.finalize()
        self.web.update({"/done": to("/done3"), "/part": to("/part2"), "/temp": to("/temp3", 302), "/else": to("/"), "/broke": to("/broken"), "/heal": to("/g1"),
                         "/grow": to("/g0"), "/g0": to("/g1"), "http://example.com/": page()})
        earlier, self.out = self.out, os.path.join(self.dir, "second")
        self.measure("--urls", self.file("l2.txt", "\n".join(p for p in first if p != "/done")), "--previous", earlier)
        self.finalize()
        rows = self.rows("changes.csv")
        by = {(r["kind"], r["address"][len(SITE):]): r["change"] for r in rows if r["kind"] in ("map row", "chain")}
        want = {"/done": "done", "/same": "not done", "/part": "partly", "/temp": "partly", "/else": "different", "/broke": "broke"}
        self.assertEqual({k: by["map row", k] for k in want}, want)
        self.assertEqual({k: by["chain", k] for k in ("/part", "/else", "/broke", "/heal", "/grow")},
                         {"/part": "shorter", "/else": "ends elsewhere", "/broke": "broke", "/heal": "fixed", "/grow": "longer"})
        self.assertNotIn(("chain", "/same"), by)
        self.assertEqual([(r["then"], r["now"]) for r in rows if r["kind"] == "front door"], [("one permanent hop", "answers by itself")])
        self.assertIn("addresses with L1", {r["note"] for r in rows if r["kind"] == "count"})
        self.assertEqual(list(dict.fromkeys(r["kind"] for r in rows)), ["front door", "chain", "map row", "count"])
        self.assertEqual([r["change"] for r in rows if r["kind"] == "chain"], sorted((r["change"] for r in rows if r["kind"] == "chain"), key=ra.CHAIN_WORDS.index))
        words = [r["change"] for r in rows if r["kind"] == "map row"]
        self.assertEqual((words[0], words[-1], words), ("broke", "done", sorted(words, key=ra.ROW_WORDS.index)))
        self.assertEqual({r["then"] for r in rows if r["kind"] == "map row" and r["address"] == SITE + "/same"}, {"301 path x3 => page"})
        for name in ("02_findings.md", "04_summary.md"):
            since = self.text(name).split("## Since the last audit")[1].split("## Limits")[0]
            self.assertEqual(re.findall(r"^### (.+)$", since, re.M), ["Front door", "Chains that changed", "Rows of the last map", "Counts"])
        for name in ("02_findings.md", "04_summary.md"):
            self.assertIn("## Since the last audit (2026-12-28)", self.text(name))
            self.assertIn("Nothing here shows what a change did to traffic or rankings", self.text(name))


class ChangesTest(unittest.TestCase):
    def test_a_trail_gives_the_pattern_of_its_chain(self):
        trail = ["meta refresh 5s https://example.com/a", "301 https://www.example.com/a", "301 https://www.example.com/b", "404"]
        self.assertEqual(ra.trail_pattern("http://example.com/a", trail), "meta refresh 5s scheme > 301 www > 301 path => 404")
        self.assertEqual(ra.trail_pattern(SITE + "/a", ["404"]), "=> 404")

    def test_each_table_has_its_own_limit(self):
        def rows(kind, change, count):
            return [{"kind": kind, "address": f"{SITE}/{change}{n}", "change": change, "then": "x", "now": "y", "note": ""} for n in range(count)]
        text = "\n".join(ra.change_lines({"today": "2026-12-01"}, rows("chain", "broke", 2) + rows("map row", "not done", ra.CHANGES_SHOWN + 5)))
        self.assertIn(f"{SITE}/broke1", text)
        self.assertIn("And 5 more.", text)
        self.assertNotIn("### Front door", text)


class MainTest(Decided):
    def test_trace_prints_a_chain_and_writes_nothing(self):
        self.web.update({"/a": to("/b", 302), "/b": answer("x", 404)})
        out = self.ok("trace", SITE + "/a")
        self.assertIn("| 1 | 302 | http | path |", out)
        self.assertIn(f"End: 404, at {SITE}/b. 1 hop", out)
        self.assertIn("C2 The chain ends in an error", out)
        self.assertEqual(os.listdir(self.dir), [])
        self.refused("trace", "mailto:x")

    def test_usage_problems(self):
        for args in ((), ("measure",), ("measure", "--site", SITE, "--out", self.out, "--max-pages", "0")):
            with self.assertRaises(SystemExit) as stop:
                self.main(*args)
            self.assertEqual(stop.exception.code, 2)
        self.assertIn("Run the measure step first", self.refused("finalize", "--out", self.out))


FORBIDDEN = re.compile(r"link equity|link juice|\b\d+ ?% of (?:the )?(?:ranking|authority|value)", re.IGNORECASE)


class WorkedCases(Decided):
    """The two cases of references/worked-cases.md, with the numbers that stand there."""

    def test_case_one_a_shop_that_changed_its_domain(self):
        new, old = "https://www.brackwater.example", "brackwater-kites.example"
        kites = ("delta", "box", "parafoil", "stunt", "sled", "rokkaku")
        self.web = {f"{new}/": page("Brackwater Kites", links(*(f"/kites/{k}" for k in kites), "/service", "/repairs")), "http://brackwater.example/": to("https://brackwater.example/"),
                    "https://brackwater.example/": to(f"{new}/"), "http://www.brackwater.example/": to(f"{new}/"), f"{new}/service": page("Service and repairs"),
                    f"{new}/repairs": to("/service", 302), f"https://{old}/sale-2019": to(f"{new}/")}
        for k in kites:
            self.web.update({f"http://{old}/shop/{k}": to(f"https://{old}/shop/{k}"), f"https://{old}/shop/{k}": to(f"{new}/shop/{k}"), f"{new}/shop/{k}": to(f"/kites/{k}"),
                             f"{new}/kites/{k}": page(f"{k.title()} kites")})
        listed = [f"http://{old}/shop/{k}" for k in kites] + [f"https://{old}/shop/sled-kites", f"https://{old}/sale-2019"]
        out = self.ok("measure", "--site", new + "/", "--out", self.out, "--also-host", old, "--no-param-test", "--urls", self.file("old.txt", "\n".join(listed)))
        self.assertIn("20 addresses were followed", out)
        got = [(g["id"], g["findings"], g["about"], g["count"], g["fix_kind"]) for g in self.groups()]
        self.assertEqual(got, [
            ("G1", ["C6"], "=> 404", 1, "target"), ("G2", ["K1"], "302 path => page", 1, "decide"), ("G3", ["S1"], "internal links to redirecting addresses", 1, "links"),
            ("G4", ["L1"], "301 scheme > 301 host > 301 path => page", 6, "rows"), ("G5", ["L1"], "301 scheme > 301 www => page", 1, "rows"),
            ("G6", ["S4"], "forms of the host", 1, "front"), ("G7", ["T1"], f"{new}/", 1, "page"), ("G8", ["S5"], f"HSTS: {new}/ sends no HSTS header", 1, "front")])
        need = self.json("02_findings.json")["needs"][0]
        self.assertEqual(need["candidates"][0]["address"], f"{new}/kites/sled")
        audit = self.json(ra.AUDIT_FILE)
        for group in audit["groups"]:
            group.update({"G2": {"decision": "ask", "why": "Is the move of repairs to service for good?"}, "G3": {"decision": "ask", "why": "It waits for the answer on G2"},
                          "G7": {"decision": "keep", "why": "The sale is over and nothing replaced it"},
                          "G8": {"decision": "ask", "why": "Does every page work on https?"}}.get(group["id"], {"decision": "fix"}))
        audit["targets"][0].update(target=f"{new}/kites/sled")
        audit["fixes"] = [{"rank": 1, "what": "Send the old shop addresses straight to the kite pages", "groups": ["G4", "G1"], "effort": "medium", "who": "developer"},
                          {"rank": 2, "what": "Send http without www straight to the main form", "groups": ["G5", "G6"], "effort": "small", "who": "developer"}]
        with open(os.path.join(self.out, ra.AUDIT_FILE), "w", encoding="utf-8") as f:
            json.dump(audit, f)
        out = self.ok("finalize", "--out", self.out)
        self.assertIn("2 fixes, 14 rows in the redirect map, 1 address needs a target (0 open)", out)
        self.assertEqual({r["from"].split("/")[0] for r in self.rows("redirect-map.csv") if old in r["from"]}, {"http:", "https:"})
        self.assertEqual(len([r for r in self.rows("redirect-map.csv") if r["group"] == "G4"]), 12)

    def test_case_two_a_map_that_was_half_carried_out(self):
        site = "https://www.tallowfinch.example"
        self.web = {f"{site}/": page("Tallow and Finch"), **{f"{s}://{h}tallowfinch.example/": to(f"{site}/") for s, h in (("http", ""), ("https", ""), ("http", "www."))}}
        for path in ("courses/german", "courses/french", "courses/latin", "prices"):
            self.web[f"{site}/{path}"] = page(path)
        self.web.update({f"{site}/german.php": to("/courses/german"), f"{site}/french.php": to("/french"), f"{site}/french": to("/courses/french"),
                         f"{site}/latin.php": to("/courses/latin", 302), f"{site}/fees.php": to("/"), f"{site}/start": to("/prices"),
                         f"{site}/start?utm_source=rca-test&gclid=RcaTest-123": to("/prices")})
        test = "?utm_source=rca-test&gclid=RcaTest-123"             # every redirect but /start passes the parameters on
        for url, found in list(self.web.items()):
            if "?" not in url and url != f"{site}/start":
                self.web[url + test] = to(found.headers["location"] + test, found.status) if "location" in found.headers else found
        plan = "old,new\n/german.php,/courses/german\n/french.php,/courses/french\n/latin.php,/courses/latin\n/fees.php,/prices\n/greek.php,/courses/greek\n"
        self.ok("measure", "--site", site, "--out", self.out, "--no-crawl", "--map", self.file("map.csv", plan), "--landing", self.file("ads.txt", "/start"))
        self.assertEqual([r["state"] for r in self.rows("map-check.csv")], ["as mapped", "by a chain", "temporary", "elsewhere", "new address fails"])
        first = self.rows("params.csv")[0]
        self.assertEqual((first["address"], first["result"], first["parameters"], first["at_hop"]), (f"{site}/start", "dropped", "utm_source; gclid", "1"))
        audit = self.json(ra.AUDIT_FILE)
        for group in audit["groups"]:
            group.update(decision="fix", why="it does not do what was planned")
        self.assertEqual([t["address"] for t in audit["targets"]], [f"{site}/greek.php"])
        audit["targets"][0]["why"] = "The Greek course is not published yet"
        audit["targets"].append({"address": f"{site}/fees.php", "target": f"{site}/prices", "why": ""})
        audit["fixes"] = [{"rank": 1, "what": "Carry out the plan", "groups": [g["id"] for g in audit["groups"]], "effort": "small", "who": ""}]
        with open(os.path.join(self.out, ra.AUDIT_FILE), "w", encoding="utf-8") as f:
            json.dump(audit, f)
        out = self.ok("finalize", "--out", self.out)
        self.assertNotIn("chosen by hand", out)             # it is the new address of the owner's map
        self.assertEqual({(r["from"], r["to"]) for r in self.rows("redirect-map.csv")}, {
            (f"{site}/french.php", f"{site}/courses/french"), (f"{site}/latin.php", f"{site}/courses/latin"), (f"{site}/fees.php", f"{site}/prices"), (f"{site}/start", f"{site}/prices")})
        self.assertEqual([r["note"] for r in self.rows("redirect-map.csv") if r["note"]], ["Pass the query string on unchanged. Today utm_source and gclid are dropped at hop 1."])


class WordsTest(Decided):
    def documents(self) -> dict:
        paths = [os.path.join(ROOT, "SKILL.md")] + [os.path.join(ROOT, "references", n) for n in sorted(os.listdir(os.path.join(ROOT, "references")))]
        found = {}
        for path in paths:
            with open(path, encoding="utf-8") as f:
                found[os.path.basename(path)] = f.read()
        return found

    def test_no_output_gives_a_figure_for_lost_ranking(self):
        self.web.update({"/": page("Home", links("/a")), "/a": to("/b"), "/b": to("/c", 302), "/c": page(), "/x": to("/gone")})
        out = self.listed("/a", "/x", crawl=True, params=True) + self.finalize()
        self.assertIsNone(FORBIDDEN.search(out))
        for name in os.listdir(self.out):
            self.assertIsNone(FORBIDDEN.search(self.text(name)), name)

    def test_the_documents_use_the_names_of_the_script(self):
        docs = self.documents()
        self.assertEqual(sorted(docs), ["SKILL.md", "deliverables.md", "method.md", "sources.md", "worked-cases.md"])
        for name, text in docs.items():
            self.assertIsNone(FORBIDDEN.search(text), name)
            self.assertIsNone(re.search("[\u2013\u2014]", text), name)
        for finding in ra.FINDINGS:
            self.assertRegex(docs["method.md"], rf"(?m)^\| {finding.id} \| {finding.klass} \| {re.escape(finding.title)} \|")
        for word in (*ra.MAP_STATES, ra.MAIN_FORM, ra.ONE_HOP, ra.FRONT_TEMPORARY, ra.ANSWERS, ra.FRONT_ELSEWHERE, ra.NO_HOST, ra.NOT_KNOWN, ra.PARAM_ERROR, ra.NO_TARGET,
                     ra.TOO_MANY, ra.NOT_FOLLOWED, ra.TOO_LONG, "rule", "rows", "look", "target", "decide", "links", "sitemap", "tags", "tracking", "front", "plan", "page"):
            self.assertIn(f"`{word}`", docs["method.md"], word)
        for columns in (ra.CHAIN_COLUMNS, ra.HOP_COLUMNS, ra.SHARED_COLUMNS, ra.LINK_COLUMNS, ra.SITEMAP_COLUMNS, ra.TAG_COLUMNS, ra.PARAM_COLUMNS, ra.MAP_CHECK_COLUMNS,
                        ra.REDIRECT_MAP_COLUMNS, ra.TARGET_COLUMNS, ra.FIX_COLUMNS, ra.CHANGE_COLUMNS):
            for column in columns:
                self.assertIn(f"`{column}`", docs["deliverables.md"], column)
        for name in ("GOOGLE_HOPS", "BROWSER_HOPS", "MANY_TO_ONE", "SHARED_MIN", "RULE_MIN", "SCRIPT_WORDS", "PARAM_TESTS", "OUTSIDE_REQUESTS", "TARGET_ROWS", "DECIDE_TOP", "MAX_START", "REPEAT_MIN", "CHANGES_SHOWN"):
            self.assertRegex(docs["method.md"], rf"(?m)^\| `{name}` \| {getattr(ra, name):,} \|")

    def test_the_skill_file_keeps_to_its_limits(self):
        text = self.documents()["SKILL.md"]
        self.assertLess(text.count("\n"), 500)
        self.assertLessEqual(len(re.search(r"^description: (.+)$", text, re.M).group(1)), 1024)
        self.assertIn("name: seo-redirect-chain-audit\n", text)


if __name__ == "__main__":
    unittest.main()
