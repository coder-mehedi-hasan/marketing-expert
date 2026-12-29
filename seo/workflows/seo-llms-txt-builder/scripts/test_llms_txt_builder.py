"""Tests for llms_txt_builder.py. No network, no key, no sleeping: every request goes to a fake fetch."""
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
import time
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import llms_txt_builder as lb  # noqa: E402
import sitecrawl  # noqa: E402
from sitecrawl import Response  # noqa: E402

NOW = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
SITE = "https://www.example.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOOD = """# Fernhill Tea

> Loose tea by post from a shop in Wales.

## Teas

- [Green teas](https://www.example.com/teas/green): Six green teas with prices and brewing times
- [Black teas](https://www.example.com/teas/black): Nine black teas, sorted by strength
"""


def answer(body="", status: int = 200, kind: str = "text/html; charset=utf-8", **headers) -> Response:
    data = body if isinstance(body, bytes) else body.encode("utf-8")
    names = {name.replace("_", "-"): value for name, value in headers.items()}
    return Response(url="", status=status, headers={**({"content-type": kind} if kind else {}), **names}, body=data, ttfb_ms=10, elapsed_ms=12, wire_bytes=len(data))


def to(location: str, status: int = 301) -> Response:
    return answer(status=status, location=location)


def text(body="", status: int = 200, kind: str = "text/plain; charset=utf-8", **headers) -> Response:
    return answer(body, status, kind, **headers)


def prose(topic: str) -> str:
    """Sixty words and more that no other page has."""
    return f"Everything here is about {topic} and how our small shop handles {topic} from day to day. " * 5


def page(title: str = "Teas", body: str = "", head: str = "", words: str | None = None, lang: str = "en", **headers) -> Response:
    return answer(f'<!doctype html><html lang="{lang}"><head><title>{title} | Fernhill Tea</title>{head}</head><body><nav><a href="/">Home</a></nav><main><h1>{title}</h1>'
                  f"<p>{prose(title.lower()) if words is None else words}</p>{body}</main><footer>Footer words</footer></body></html>", **headers)


def links(*paths: str) -> str:
    return "".join(f'<p><a href="{path}">To {path}</a></p>' for path in paths)


def sitemap(*urls: str) -> Response:
    rows = "".join(f"<url><loc>{SITE + u if u.startswith('/') else u}</loc><lastmod>2026-11-02</lastmod></url>" for u in urls)
    return answer(f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>', kind="application/xml")


def ids(findings: list) -> list:
    return [f["id"] for f in findings]


def format_ids(content: str, base: str | None = SITE + "/llms.txt", pages_found: int | None = None) -> list:
    return ids(lb.format_findings(lb.read_llms(content, base), pages_found))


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

    def fetch(self, url, method="GET", headers=None, timeout=20.0, max_bytes=0):
        self.sent.append(url)
        self.methods.add(method)
        path = url[len(SITE):] if url.startswith(SITE) else url
        found = dataclasses.replace(self.web.get(url) or self.web.get(path) or answer("gone", 404), url=url)
        return dataclasses.replace(found, body=found.body[:max_bytes], truncated=len(found.body) > max_bytes)

    def main(self, *args) -> tuple:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = lb.main([str(a) for a in args], fetch=self.fetch, sleep=self.slept.append, now=lambda: NOW)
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

    def file(self, name: str, content) -> str:
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def path(self, name: str) -> str:
        return os.path.join(self.out, name)

    def json(self, name: str):
        with open(self.path(name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name: str) -> str:
        with open(self.path(name), encoding="utf-8", newline="") as f:
            return f.read()

    def rows(self, name: str) -> list:
        with open(self.path(name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def measure(self, *args, site: str = SITE + "/", probe: bool = False) -> str:
        return self.ok("measure", "--site", site, "--out", self.out, "--delay", 0, *([] if probe else ["--no-md-probe"]), *args)

    def pages(self) -> dict:
        return {p["url"].replace(SITE, "") or p["url"]: p for p in self.json("02_candidates.json")["pages"]}

    def proposal(self) -> dict:
        return {s["name"]: [u.replace(SITE, "") for u in s["pages"]] for s in self.json("02_candidates.json")["sections"]}


# ---------------------------------------------------------------------------
# The reader
# ---------------------------------------------------------------------------

EVERY_PART = """# Quillmark Docs
> Quillmark turns plain notes into printed books.
Base URL: https://docs.quillmark.example/guide

It is a program for the command line.

### What it is not

- no text editor

## Getting started

From the first install to the first book.

- [Install](install.md): Needs Python and 40 MB of space
- [First book](/first.md)

## Elsewhere

- [Paper sizes](https://paper.example/sizes)
"""


class ReaderTest(unittest.TestCase):
    def test_every_part_of_the_format(self):
        found = lb.read_llms(EVERY_PART, SITE + "/llms.txt")
        self.assertEqual((found["title"], found["summary"], found["base"]),
                         ("Quillmark Docs", "Quillmark turns plain notes into printed books.", "https://docs.quillmark.example/guide/"))
        self.assertIn("### What it is not", found["info"])
        self.assertEqual([(s["name"], s["summary"], len(s["entries"])) for s in found["sections"]],
                         [("Getting started", "From the first install to the first book.", 2), ("Elsewhere", "", 1)])
        self.assertEqual([(e["name"], e["address"], e["url"], e["notes"], e["line"]) for e in found["entries"]], [
            ("Install", "install.md", "https://docs.quillmark.example/guide/install.md", "Needs Python and 40 MB of space", 15),
            ("First book", "/first.md", "https://docs.quillmark.example/first.md", "", 16),
            ("Paper sizes", "https://paper.example/sizes", "https://paper.example/sizes", "", 20)])
        self.assertEqual([(m["line"], "Version 2.1 of the proposal allows it" in m["what"]) for m in found["misread"]], [(13, True)])
        self.assertEqual(format_ids(EVERY_PART), ["F15", "F17"])

    def test_relative_addresses(self):
        content = "# A\n\n## B\n\n- [c](c.md): d\n- [e](/e): f\n"
        urls = lambda base, text=content: [e["url"] for e in lb.read_llms(text, base)["entries"]]
        self.assertEqual(urls(SITE + "/docs/llms.txt"), [SITE + "/docs/c.md", SITE + "/e"])
        self.assertEqual(urls(None), [None, None])
        self.assertEqual(urls(SITE + "/llms.txt", content.replace("# A\n", "# A\n\nBase URL: https://other.example/x/\n", 1)), ["https://other.example/x/c.md", "https://other.example/e"])

    def test_byte_order_mark_and_line_ends(self):
        plain = lb.read_llms(GOOD)
        for changed in ("\ufeff" + GOOD, GOOD.replace("\n", "\r\n"), "\ufeff\r\n" + GOOD.replace("\n", "\r\n"), GOOD.replace("\n", "\r")):
            found = lb.read_llms(changed)
            self.assertTrue(found["begins_with_h1"])
            self.assertEqual([(e["name"], e["url"], e["notes"]) for e in found["entries"]], [(e["name"], e["url"], e["notes"]) for e in plain["entries"]])
            self.assertEqual((found["title"], found["summary"]), (plain["title"], plain["summary"]))

    def test_links_in_many_forms(self):
        for line, name, address in (
                ("[a](b)", "a", "b"), ("[a [b] c](d)", "a [b] c", "d"), (r"[a \[b\]](c)", "a [b]", "c"), ("[a](<b c>)", "a", "b c"), ('[a](b "title")', "a", "b"),
                ("[a](b_(c))", "a", "b_(c)"), ("![p](q) [a](b)", "a", "b"), ("[x] [a](b)", "a", "b"), ("[](b)", "", "b"), ("[a]()", "a", "")):
            found = lb.links_in(line)[0]
            self.assertEqual((found["name"], found["address"]), (name, address), line)
        for line in ("[a]", "[a] (b)", "a (b)", "![a](b)", "[a](b", "[a"):
            self.assertEqual(lb.links_in(line), [], line)
        self.assertEqual([link["name"] for link in lb.links_in("[a](b), [c](d) and [e]")], ["a", "c"])

    def test_headings(self):
        for line, wanted in (("# A", (1, "A")), ("## A b ##", (2, "A b")), ("# C#", (1, "C#")), ("###", (3, "")), ("#A", (0, "")), ("####### A", (0, "")), ("##\tA", (2, "A")), ("# #", (1, ""))):
            self.assertEqual(lb.heading_of(line), wanted, line)

    def test_a_file_made_to_slow_the_reader_down(self):
        size = 200_000
        for content in ("# A\n\n## B\n- " + "[" * size, "# A\n\n## B\n- " + "[a](" * size, "# A" + " " * size + "x", "# A\n## B\n" + "plain words\n" * (size // 10)):
            started = time.perf_counter()
            format_ids(content)
            self.assertLess(time.perf_counter() - started, 10, content[:20])

    def test_what_the_other_parser_makes_of_a_line(self):
        content = ("# A\n> one\n> two\n\n```\n## no section\n```\n\n## B\n\nIntro.\n\n- [a](/a): x\n* [b](/b): x\n- **[c](/c)**: x\n- [d](/d) - x\n- https://example.com/e\n"
                   "### Deep\nLoose words\n")
        found = lb.read_llms(content, SITE + "/llms.txt")
        self.assertEqual([m["line"] for m in found["misread"]], [3, 6, 11, 14, 15, 16, 17, 18, 19])
        self.assertEqual([s["name"] for s in found["sections"]], ["B"])
        self.assertEqual([e["name"] for e in found["entries"]], ["a", "b", "c", "d"])

    def test_code_and_rules_in_a_section_are_no_lost_entries(self):
        content = GOOD + "\n---\n\n```\n- plain\n# one\n## two\n- [x](/x)\n```\n"
        self.assertNotIn("F9", format_ids(content))
        notes = [m["what"] for m in lb.read_llms(content, SITE + "/llms.txt")["misread"]]
        self.assertEqual(["no link" in n for n in notes], [True, True, True, True, False, False, True])
        self.assertIn("splits at every line that begins with ##", notes[4])
        self.assertIn("reads it as an entry", notes[5])
        self.assertEqual(lb.read_llms("# A\n\n```\n# not a title\n```\n")["misread"], [])


class FormatFindingTest(unittest.TestCase):
    def test_a_good_file_has_no_finding(self):
        self.assertEqual(format_ids(GOOD), [])

    def test_each_finding(self):
        entry = "- [Green teas](https://www.example.com/teas/green): Six green teas with prices and brewing times\n"
        summary = "> Loose tea by post from a shop in Wales.\n"
        cases = {
            "F1": ["", "Fernhill Tea\n" + GOOD, GOOD.replace("# Fernhill", "## Fernhill", 1), GOOD.replace("# Fernhill", "#Fernhill", 1), "#\n" + GOOD[15:]],
            "F2": [GOOD + "\n# Another\n"],
            "F3": [GOOD.replace(summary, "")],
            "F4": [GOOD.replace(summary, summary + "> And cups.\n")],
            "F5": [GOOD.replace(summary, "Some words.\n\n" + summary), GOOD.replace(summary, "Base URL: https://a.example/\n\n" + summary)],
            "F6": [GOOD.replace(summary, summary + "\nBase URL: /docs/\n"), GOOD.replace(summary, summary + "\nWords.\n\nBase URL: https://a.example/\n"),
                   GOOD.replace(summary, summary + "\nBase URL: https://a.example/\nBase URL: https://b.example/\n"), GOOD + "\nBase URL: https://a.example/\n"],
            "F7": ["# Fernhill Tea\n\n> Tea.\n"],
            "F8": [GOOD + "\n## Empty\n\nWords only.\n"],
            "F9": [GOOD + "- https://www.example.com/x\n", GOOD + "- just words\n", GOOD + "https://www.example.com/x\n", GOOD + "- **[a](/a)**: b\n"],
            "F10": [GOOD + "* [a](https://www.example.com/a): b\n", GOOD + "+ [a](https://www.example.com/a): b\n", GOOD + "1. [a](https://www.example.com/a): b\n"],
            "F11": [GOOD + "- [a](https://www.example.com/a) - b\n", GOOD + "- [a](https://www.example.com/a) : b\n"],
            "F12": [GOOD + "- [](https://www.example.com/a): b\n", GOOD + "- [a](): b\n", GOOD + "- [a](mailto:tea@example.com): b\n", GOOD + "- [a](javascript:go): b\n",
                    GOOD + "- [a](#top): b\n", GOOD + "- [a](/my page): b\n"],
            "F13": [GOOD + "\n### Deep\n"],
            "F14": [GOOD + entry],
            "F15": [GOOD + "- [a](https://www.example.com/a)\n"],
            "F16": [GOOD + "- [White teas](https://www.example.com/a): white teas.\n"],
            "F17": [GOOD + "- [a](/a): b\n"],
            "F18": [GOOD + "\n## Optional\n\n- [a](https://www.example.com/a): b\n"],
            "F19": [GOOD.replace(summary, summary + "\n" + "tea " * 25_001 + "\n")],
            "F20": [GOOD + "".join(f"- [t{n}](https://www.example.com/{n}): n{n}\n" for n in range(149))],
            "F21": [GOOD + "\n<!-- made by hand -->\n", GOOD.replace("Six green teas", "<b>Six</b> green teas")],
        }
        self.assertEqual(list(cases), [name for name in lb.FINDINGS if name.startswith("F")])
        for name, faulty in cases.items():
            for content in faulty:
                self.assertIn(name, format_ids(content), (name, content[:300]))

    def test_what_is_no_fault(self):
        for name, content in (("F6", EVERY_PART), ("F13", EVERY_PART), ("F9", GOOD.replace("## Teas\n", "## Teas\n\nAll we sell.\n")), ("F21", GOOD.replace("Six green", "The `<main>` of <https://a.example>")),
                              ("F4", GOOD.replace("## Teas", "> a quote of its own\n\n## Teas")), ("F19", GOOD + "x" * 1000), ("F2", GOOD.replace("## Teas", "```\n# x\n```\n\n## Teas")),
                              ("F7", "# A\n\n[b](https://b.example/)\n"), ("F1", "\n\n" + GOOD), ("F20", GOOD), ("F18", GOOD.replace("## Teas", "## Optional extras"))):
            self.assertNotIn(name, format_ids(content), name)

    def test_severity_and_lines(self):
        def one(content, name):
            return next(f for f in lb.format_findings(lb.read_llms(content, SITE + "/")) if f["id"] == name)
        bad_base = GOOD.replace("## Teas", "Base URL: /x\n\n## Teas")
        self.assertEqual((one(bad_base, "F6")["severity"], one(bad_base + "- [a](/a): b\n", "F6")["severity"]), ("minor", "major"))
        bare = "- [a](https://www.example.com/{0})\n"
        self.assertEqual(one(GOOD + bare.format(1), "F15")["severity"], "info")
        self.assertEqual(one(GOOD + "".join(bare.format(n) for n in range(3)), "F15")["severity"], "minor")
        self.assertEqual(one(GOOD + "- words\n", "F9")["lines"], [{"line": 9, "text": "- words"}])
        both = lb.read_llms(GOOD + "- [a](/a)\n- [b](/b) - words\n", SITE + "/")
        self.assertEqual((one(GOOD + "- [a](/a)\n- [b](/b) - words\n", "F15")["count"], lb.sizes_of(both)["links"] - lb.sizes_of(both)["links_with_notes"]), (2, 2))
        self.assertIn("2 of 4 entries. 1 of them has text after the link that is not read as notes, see F11", one(GOOD + "- [a](/a)\n- [b](/b) - words\n", "F15")["detail"])
        order = [f["severity"] for f in lb.format_findings(lb.read_llms("x\n## A\n* [a](/a)\n- b\n"))]
        self.assertEqual(order, sorted(order, key=lb.SEVERITIES.index))

    def test_a_local_file_says_which_addresses_stay_open(self):
        found = next(f for f in lb.format_findings(lb.read_llms(GOOD + "- [a](/a): b\n")) if f["id"] == "F17")
        self.assertIn("cannot be resolved", found["detail"])

    def test_like_a_sitemap_when_the_number_of_pages_is_known(self):
        content = GOOD + "".join(f"- [t{n}](https://www.example.com/{n}): n{n}\n" for n in range(99))
        self.assertIn("F20", format_ids(content, pages_found=150))
        self.assertNotIn("F20", format_ids(content, pages_found=300))
        self.assertNotIn("F20", format_ids(content))


# ---------------------------------------------------------------------------
# check
# ---------------------------------------------------------------------------

class CheckTest(Folder):
    def check(self, *args) -> list:
        self.ok("check", "--site", SITE, "--out", self.out, "--delay", 0, *args)
        return ids(self.json("llms-check.json")["findings"])

    def test_how_the_file_is_served(self):
        good = text(GOOD)
        for name, response in (("A1", answer("no", 404)), ("A1", answer("no", 410)), ("A2", answer("x", 500)), ("A2", Response(url="", error="timeout")), ("A4", page("Home")),
                               ("A4", text("<!doctype html><html></html>")), ("A5", text(GOOD, kind="application/octet-stream")), ("A5", text(GOOD, kind="text/html")), ("A5", text(GOOD, kind="")),
                               ("A6", text(GOOD.encode() + b"\xff\xfe\n")), ("A8", answer("x", 401)), ("A8", answer("x", 403)), ("A8", answer("x", 429))):
            self.web["/llms.txt"] = response
            self.assertEqual(self.check(), [name], (name, response.status))
        self.web["/llms.txt"] = good
        self.assertEqual(self.check(), [])
        self.web["/llms.txt"] = text(GOOD, kind="text/markdown")
        self.assertEqual(self.check(), [])

    def test_lighthouse_is_named_only_for_a_file_in_the_root(self):
        def basis(path, response):
            self.web[path] = response
            self.ok("check", "--site", SITE + path, "--delay", 0, "--out", self.out)
            return self.json("llms-check.json")["findings"][0]["basis"]
        for response, there, below in ((answer("no", 404), "Lighthouse", "nobody has to have a file"), (answer("no", 410), "nobody has to have a file", "nobody has to have a file"),
                                       (answer("x", 500), "Lighthouse", "fact"), (Response(url="", error="timeout"), "fact", "fact")):
            self.assertIn(there, basis("/llms.txt", response))
            self.assertIn(below, basis("/docs/llms.txt", response))
            self.assertNotIn("Lighthouse", basis("/docs/llms.txt", response))

    def test_a_redirect_and_a_loop(self):
        self.web.update({"/llms.txt": to("/files/llms.txt"), "/files/llms.txt": text(GOOD)})
        self.assertEqual(self.check(), ["A3"])
        self.web["/files/llms.txt"] = to("/llms.txt")
        self.assertEqual(self.check(), ["A2", "A3"])

    def test_robots_that_closes_the_file(self):
        self.web.update({"/llms.txt": text(GOOD), "/robots.txt": text("User-agent: *\nDisallow: /llms.txt\n")})
        self.assertEqual(self.check(), ["A7"])
        self.assertNotIn(SITE + "/llms.txt", self.sent)
        self.assertIn("not read", self.json("llms-check.json")["note"])
        self.assertEqual(self.check("--ignore-robots"), ["A7"])
        self.assertIn(SITE + "/llms.txt", self.sent)
        self.web["/robots.txt"] = text("User-agent: *\nDisallow: /private\n")
        self.assertEqual(self.check(), [])

    def test_which_address_is_asked_for(self):
        for site, wanted in ((SITE, "/llms.txt"), (SITE + "/docs/", "/docs/llms.txt"), (SITE + "/docs", "/docs/llms.txt"), (SITE + "/docs/start.html", "/docs/llms.txt"),
                             (SITE + "/a/llms.txt", "/a/llms.txt")):
            self.sent.clear()
            self.ok("check", "--site", site, "--delay", 0)
            self.assertEqual(self.sent, [SITE + "/robots.txt", SITE + wanted])

    def test_a_local_file_sends_no_request(self):
        out = self.ok("check", "--file", self.file("draft.txt", GOOD + "- words\n"))
        self.assertIn("**major** F9", out)
        self.assertIn("line 9: - words", out)
        self.assertRegex(out, r"about \d+ tokens")
        self.ok("check", "--file", self.file("draft.txt", GOOD + "- [a](/a): b\n"), "--site", SITE)
        self.assertEqual(self.sent, [])
        self.assertFalse(os.path.exists(self.out))

    def test_each_finding_on_the_links(self):
        self.web.update({
            "/robots.txt": text("User-agent: *\nDisallow: /closed\n"), "/ok": page("Fine"), "/bad": answer("x", 404), "/moved": to("/ok"), "/wall": answer("x", 403),
            "/quiet": page("Quiet", head='<meta name="robots" content="noindex">'), "/quiet2": page("Quiet", x_robots_tag="noindex"), "/closed": page("Closed"),
            "/twin": page("Twin", head='<link rel="canonical" href="/ok">'), "/fake.md": page("Not Markdown"), "/real.md": text("# Real", kind="text/markdown", x_robots_tag="noindex"),
            "/hascopy": page("Copy", head='<link rel="alternate" type="text/markdown" href="/hascopy.md">'), "https://other.example/x": page("Other"),
            "https://other.example/away": to("https://third.example/")})
        cases = {"/ok": [], "/bad": ["L1"], "/moved": ["L2"], "/wall": ["L3"], "/quiet": ["L4"], "/quiet2": ["L4"], "/closed": ["L5"], "/twin": ["L6"], "/fake.md": ["L7"], "/real.md": [],
                 "/hascopy": ["L8"], "https://other.example/x": ["L9"], "https://other.example/away": ["L9", "L2"], "mailto:a": ["L10"]}
        self.web["/llms.txt"] = text("# A\n\n> b\n\n## C\n\n" + "".join(f"- [n{n}]({url}): words {n}\n" for n, url in enumerate(cases)))
        found = self.check("--links")
        self.assertEqual({f for f in found if f[0] == "L"}, {n for n in lb.FINDINGS if n[0] == "L"})
        rows = {r["address"]: r for r in self.rows("llms-links.csv")}
        for url, wanted in cases.items():
            self.assertEqual([i for i in rows[url]["findings"].split("; ") if i], wanted, url)
        self.assertEqual(rows["/moved"]["final"], SITE + "/ok")
        self.assertNotIn(SITE + "/closed", self.sent)
        self.assertNotIn("https://third.example/", self.sent)
        self.assertEqual(len(self.sent), len(set(self.sent)))
        self.assertEqual(self.methods, {"GET"})

    def test_the_limits_on_links(self):
        self.web["/llms.txt"] = text("# A\n\n## B\n\n" + "".join(f"- [n{n}](/p{n}): words {n}\n" for n in range(5)))
        self.assertIn("L10", self.check("--links", "--max-links", 3))
        self.assertEqual(sum("/p" in url for url in self.sent), 3)
        self.sent.clear()
        self.web["/llms.txt"] = text("# A\n\n## B\n\n" + "".join(f"- [n{n}](https://other.example/{n}): words {n}\n" for n in range(35)))
        self.assertIn("L10", self.check("--links"))
        self.assertEqual(sum(url.startswith("https://other.example/") and "robots" not in url for url in self.sent), lb.OTHER_SITE_MAX)

    def test_a_file_that_is_not_utf8_gives_one_finding(self):
        out = self.ok("check", "--file", self.file("draft.txt", GOOD.encode("utf-16")))
        self.assertIn("A6", out)
        self.assertIn("The rest of the file was not read.", out)
        self.assertNotRegex(out, r" [FL]\d+:")

    def test_a_long_file_cut_inside_a_letter_is_no_fault(self):
        whole = GOOD.encode() + "\u00e9".encode() * lb.MAX_LLMS_BYTES
        self.web["/llms.txt"] = text(whole if (lb.MAX_LLMS_BYTES - len(GOOD)) % 2 else b"\n" + whole)
        self.assertNotIn("A6", self.check())

    def test_links_of_a_local_file(self):
        self.web["/a"] = page("A")
        out = self.ok("check", "--file", self.file("draft.txt", "# A\n\n> b\n\n## C\n\n- [a](https://www.example.com/a): d\n- [e](e): f\n"), "--links", "--delay", 0)
        self.assertIn("L10", out)
        self.assertEqual(self.sent, [SITE + "/robots.txt", SITE + "/a"])

    def test_the_wait_between_requests(self):
        self.web["/llms.txt"] = text(GOOD)
        self.ok("check", "--site", SITE, "--links", "--delay", 2)
        self.assertEqual(self.slept, [2.0] * (len(self.sent) - 1))

    def test_wrong_input(self):
        self.assertIn("--file or --site", self.refused("check"))
        self.assertIn("Cannot read", self.refused("check", "--file", os.path.join(self.dir, "none.txt")))
        self.assertIn("Not a web address", self.refused("check", "--site", "ftp://example.com"))


# ---------------------------------------------------------------------------
# The converter
# ---------------------------------------------------------------------------

class MarkdownTest(unittest.TestCase):
    def read(self, body: str) -> dict:
        return lb.read_page(f"<html><body>{body}</body></html>", SITE + "/docs/a")

    def markdown(self, body: str) -> str:
        return self.read(f"<main>{body}</main>")["markdown"]

    def test_blocks(self):
        for body, wanted in (
                ("<h1>Teas</h1><p>One\n two<br>three</p>", "# Teas\n\nOne two three"),
                ("<h3>Sub <a href='#sub'>#</a></h3>", "### Sub"),
                ("<p>See <a href='b?x=1#y'>the <b>list</b></a>, <a href='mailto:x'>mail</a> <a href='#n'>note</a></p>", f"See [the list]({SITE}/docs/b?x=1), mail note"),
                ("<p><a href='/a(b) c'>x [y]</a></p>", f"[x \\[y\\]]({SITE}/a%28b%29%20c)"),
                ("<ul><li>a<ul><li>b</li><li>c<ol><li>d</li></ol></li></ul></li><li>e</li></ul>", "- a\n  - b\n  - c\n    1. d\n- e"),
                ("<ol start='3'><li><p>a</p><p>b</p></li><li>c</li></ol>", "3. a\n\n   b\n4. c"),
                ("<ul><li>a</li><ul><li>b</li></ul></ul>", "- a\n  - b"),
                ("<pre><code>if x:\n    <b>go</b>\n</code></pre>", "```\nif x:\n    go\n```"),
                ("<pre>a\n```\nb</pre>", "````\na\n```\nb\n````"),
                ("<p>Use <code>tea --hot</code></p>", "Use `tea --hot`"),
                ("<blockquote><p>a</p><p>b</p></blockquote>", "> a\n>\n> b"),
                ("<table><tr><th>Tea</th><th>Price</th></tr><tr><td>Green | mint</td><td>4</td></tr><tr><td>Black</td></tr></table>",
                 "| Tea | Price |\n|---|---|\n| Green \\| mint | 4 |\n| Black |  |"),
                ("<table><tr><td><h2>Layout</h2><p>x</p></td></tr></table>", "## Layout\n\nx"),
                ("<p># no heading</p><p>1. no list</p><p>- none</p><p>&gt; none</p>", "\\# no heading\n\n1\\. no list\n\n\\- none\n\n\\> none"),
                ("<div>a<div>b</div>c</div>", "a\n\nb\n\nc"),
                ("<a href='/x'><div>Card</div><p>text</p></a>", f"[Card text]({SITE}/x)")):
            self.assertEqual(self.markdown(body), wanted, body)

    def test_what_is_left_out(self):
        around = "<nav>n</nav><aside>a</aside><form>f</form><footer>o</footer><script>s</script><style>t</style><img src='x' alt='picture'><noscript>w</noscript><template>m</template>"
        self.assertEqual(self.markdown(around + "<header><h1>T</h1></header><p>x</p>"), "# T\n\nx")
        self.assertEqual(self.read(around + "<header>h</header><p>x</p>")["markdown"], "x")

    def test_which_part_is_the_main_one(self):
        self.assertEqual(self.read("<p>out</p><main><p>in</p></main><article>no</article>")["text"], "in")
        self.assertEqual(self.read("<p>out</p><div role='main'><p>in</p></div>")["text"], "in")
        self.assertEqual(self.read("<p>out</p><article><p>in</p></article>")["text"], "in")
        self.assertEqual(self.read("<p>out</p><article>a</article><article>b</article>")["text"], "out\na\nb")

    def test_deep_and_broken_markup(self):
        self.assertIn("deep", self.markdown("<div>" * 900 + "deep" + "</div>" * 900))
        self.assertIn("deep", self.markdown("<span>" * 900 + "deep"))
        self.assertIn("deep", self.markdown("<ul><li>" * 400 + "deep"))
        self.assertEqual(self.markdown("<p>a<p>b</div></span><li>c"), "a\n\nb\n\nc")

    def test_what_the_markup_names(self):
        head = '<link rel="alternate" type="text/markdown" href="a.md"><link rel="describedby" href="/llms.txt"><meta property="og:site_name" content="Fernhill">'
        found = lb.read_page(f"<html><head>{head}</head><body>x</body></html>", SITE + "/docs/a")
        self.assertEqual((found["copies"], found["described"], found["site_names"]), ([{"url": SITE + "/docs/a.md", "how": "named in the page"}], True, ["Fernhill"]))
        found = lb.read_page("<html><body>x</body></html>", SITE + "/docs/a", '</docs/a.md>; rel="alternate"; type="text/markdown", </docs/llms.txt>; rel="describedby"')
        self.assertEqual((found["copies"], found["described"]), ([{"url": SITE + "/docs/a.md", "how": "named in a header"}], True))
        block = '<script type="application/ld+json">{"@graph": [{"@type": "Organization", "name": "Org"}, {"@type": "WebSite", "name": "Site"}]}</script>'
        self.assertEqual(lb.read_page(f"<html><head>{block}</head></html>", SITE)["site_names"], ["Site", "Org"])


# ---------------------------------------------------------------------------
# Kinds, figures and small rules
# ---------------------------------------------------------------------------

class RuleTest(unittest.TestCase):
    def test_kinds_from_paths(self):
        for path, kind in (("/", "start"), ("/products/kettle", "product"), ("/use-cases/cafes", "product"), ("/pricing", "pricing"), ("/pricing.html", "pricing"), ("/plans-and-pricing", "pricing"),
                           ("/docs/api/login", "docs"), ("/help/", "docs"), ("/blog/", "article"), ("/blog/how-we-set-pricing", "article"), ("/blog/index.html", "article"),
                           ("/customers/mill", "customers"), ("/about", "company"), ("/about-us", "company"), ("/Contact_us", "company"), ("/privacy-policy", "policy"),
                           ("/shipping-and-returns", "policy"), ("/careers/barista", "careers"), ("/jobs", "careers"), ("/login", "account"), ("/shop/cart", "account"), ("/account/orders", "account"),
                           ("/search", "search"), ("/?s=tea", "search"), ("/teas?q=green", "search"), ("/tag/green", "listing"), ("/blog/category/tea", "listing"), ("/blog/author/mo", "listing"),
                           ("/blog/page/2", "listing"), ("/blog?page=3", "listing"), ("/blog/2026/05/", "listing"), ("/2026", "listing"), ("/blog/2026/05/new-teas", "article"),
                           ("/blog/2026/05/12", "listing"), ("/our-story", "other"), ("/teas/green", "other"), ("/how-to-pick-a-job-for-life", "other")):
            self.assertEqual(lb.kind_of(SITE + path), kind, path)

    def test_kinds_from_types_only_where_the_path_says_nothing(self):
        self.assertEqual(lb.kind_of(SITE + "/teas/green", types={"Product", "Article"}), "product")
        self.assertEqual(lb.kind_of(SITE + "/teas/green", types={"BlogPosting"}), "article")
        self.assertEqual(lb.kind_of(SITE + "/teas/green", types={"Organization"}), "other")
        self.assertEqual(lb.kind_of(SITE + "/pricing", types={"Product"}), "pricing")

    def test_kinds_below_a_scope(self):
        self.assertEqual(lb.kind_of(SITE + "/docs/", scope="/docs/"), "start")
        self.assertEqual(lb.kind_of(SITE + "/docs/pricing", scope="/docs/"), "pricing")
        self.assertEqual(lb.kind_of(SITE + "/docs/install", scope="/docs/"), "docs")

    def test_figures(self):
        held = "We ship 1,200 boxes at 4.50 each, 1.300 bags, 12 500 tins, 40% off, \u00a35, since 2019-05-07, version 2.1.3, 100,000 cups, 0.5 l, 1.234,50 in all."
        for line in ("1200 boxes", "1,200", "1 200 boxes", "4.5", "4,50", "1300 bags", "1.3", "12,500 tins", "40 percent", "40%", "$5", "2019", "7 May", "2.1.3", "100000", "100.000", "0.50", "1234.5", "none"):
            self.assertEqual(lb.figures_missing(line, held), [], line)
        for line, missing in (("1201", ["1201"]), ("13", ["13"]), ("450", ["450"]), ("41% of 5", ["41"]), ("2.1.4", ["2.1.4"]), ("1.2", ["1.2"]), ("6 and 6", ["6"])):
            self.assertEqual(lb.figures_missing(line, held), missing, line)

    def test_paths(self):
        self.assertEqual([lb.folder_of(SITE + p) for p in ("", "/", "/docs", "/docs/", "/docs/a.html", "/a/b")], ["/", "/", "/docs/", "/docs/", "/docs/", "/a/b/"])
        self.assertTrue(lb.under("/blog/tag", "/blog/tag") and lb.under("/blog/tag/x", "/blog/tag/") and lb.under("/x", "/"))
        self.assertFalse(lb.under("/blog/tagine", "/blog/tag"))

    def test_addresses_of_copies(self):
        for path, wanted in (("/docs/page.html", ["/docs/page.html.md", "/docs/page.md"]), ("/docs/", ["/docs/index.html.md", "/docs/index.md"]), ("/pricing", ["/pricing.md"]),
                             ("/", ["/index.html.md", "/index.md"]), ("/a?b=1", []), ("/v1.2", ["/v1.2.md"])):
            self.assertEqual(lb.copy_addresses(SITE + path), [SITE + w for w in wanted], path)

    def test_names(self):
        page_of = lambda **more: {"h1": "", "title": "", "url": SITE + "/green-teas", **more}
        self.assertEqual(lb.page_name(page_of(h1="Teas [new]"), "F"), "Teas (new)")
        self.assertEqual(lb.page_name(page_of(title="Teas | Fernhill"), "Fernhill"), "Teas")
        self.assertEqual(lb.page_name(page_of(title="Teas - green"), "Fernhill"), "Teas - green")
        self.assertEqual(lb.page_name(page_of(), "Fernhill"), "Green teas")
        titles = ["Loose tea by post | Fernhill", "Green teas | Fernhill", "Black teas | Fernhill"]
        self.assertEqual(lb.name_guess({"title": titles[0]}, None, titles), "Fernhill")
        self.assertEqual(lb.name_guess({"title": titles[0]}, {"site_names": ["Fernhill Tea"]}, titles), "Fernhill Tea")
        self.assertEqual(lb.name_guess(None, None, []), "")

    def test_moving_headings_down(self):
        self.assertEqual(lb.moved_down("# A\n\n```\n# code\n```\n\n## B\n\n###### C"), "### A\n\n```\n# code\n```\n\n#### B\n\n###### C")
        self.assertEqual(lb.moved_down("### A\n\n#### B"), "### A\n\n#### B")


# ---------------------------------------------------------------------------
# measure
# ---------------------------------------------------------------------------

class MeasureTest(Folder):
    def site(self, *paths: str) -> None:
        """A start page that links to simple pages."""
        self.web["/"] = page("Home", links(*paths))
        for path in paths:
            self.web.setdefault(path, page(path.strip("/").replace("/", " ") or "x"))

    def test_every_reason_to_leave_a_page_out(self):
        self.web.update({
            "/robots.txt": text("User-agent: *\nDisallow: /shut\n"), "/shut": page("Shut"), "/broken": answer("x", 500), "/wall": answer("x", 403), "/old": to("/new"), "/new": page("New"),
            "/list.pdf": answer("%PDF", kind="application/pdf"), "/quiet": page("Quiet", head='<meta name="robots" content="noindex, follow">'),
            "/copy": page("Copy", head=f'<link rel="canonical" href="{SITE}/new">'), "/self": page("Self", head='<link rel="canonical" href="/self">'), "/de": page("Tee", lang="de"),
            "/en-gb": page("British", lang="en-GB"), "/login": page("Login"), "/search": page("Search"), "/tag/green": page("Tag"), "/careers": page("Careers"),
            "/thin": page("Thin", words="Few words."), "/app": page("App", '<div id="root"></div>', words="x"), "/twin": page("New"), "/hidden/a": page("Hidden"), "/skip": page("Skip")})
        self.web["/"] = page("Home", links(*[p for p in self.web if p not in ("/", "/robots.txt")]))
        self.measure("--leave-out", "/hidden", "--exclude", "/skip$")
        pages = self.pages()
        for path, code in {"/shut": "not-read", "/broken": "error", "/wall": "error", "/old": "redirect", "/new": "", "/list.pdf": "not-html", "/quiet": "noindex", "/copy": "canonical", "/self": "",
                           "/de": "language", "/en-gb": "", "/login": "account", "/search": "search", "/tag/green": "listing", "/careers": "careers", "/thin": "thin", "/app": "thin",
                           "/twin": "duplicate", "/hidden/a": "excluded", "/skip": "excluded"}.items():
            self.assertEqual(pages[path]["code"], code, path)
        self.assertIn("built by a script", pages["/app"]["reason"])
        self.assertNotIn("script", pages["/thin"]["reason"])
        self.assertIn(SITE + "/new", pages["/twin"]["reason"])
        for path in ("/shut", "/hidden/a", "/skip"):
            self.assertNotIn(SITE + path, self.sent)
        summary = self.text("02_candidates.md")
        for code in set(p["code"] for p in pages.values()) - {""}:
            self.assertIn(f"**{code}**", summary)
        self.assertIn("may be built by a script", summary)
        self.assertIn("**not-read**, 1 page (cannot be listed: the owner decides. --ignore-robots exists", summary)
        self.assertIn("**error**, 1 page (cannot be listed: it refused this tool, so its text was not read. It may be fine in a browser)", summary)
        self.assertIn("an agent would find nothing there", summary)
        self.assertEqual((pages["/hidden/a"]["reason"], pages["/skip"]["reason"]), ("left out with --leave-out", "left out with --exclude"))

    def test_hints_go_by_the_cause(self):
        self.site("/shut", "/a", "/b")
        self.web["/robots.txt"] = text("User-agent: *\nDisallow: /shut\n")
        self.measure("--max-pages", 2)
        summary = self.text("02_candidates.md")
        self.assertIn("**not-read**, 1 page (cannot be listed: the owner decides.", summary)
        self.assertIn("**not-read**, 1 page (cannot be listed: raise --max-pages or name it with --must)", summary)
        self.measure("--include", "/a$", "--force")
        self.assertEqual(self.pages()["/b"]["reason"], "outside what --include allows")

    def test_the_page_limit(self):
        self.site("/a", "/b", "/c")
        self.measure("--max-pages", 2)
        self.assertEqual(sorted(p["code"] for p in self.pages().values()), ["", "", "not-read", "not-read"])
        self.assertIn("stopped at --max-pages 2", self.text("02_candidates.md"))

    def test_a_part_of_the_site(self):
        self.web.update({"/docs/": page("Docs", links("/docs/install", "/pricing")), "/docs/install": page("Install"), "/pricing": page("Pricing")})
        for site in ("/docs/", "/docs"):
            self.web["/docs"] = to("/docs/")
            self.sent.clear()
            self.measure("--force", site=SITE + site)
            data = self.json("02_candidates.json")
            self.assertEqual((data["scope"], data["file_address"]), ("/docs/", SITE + "/docs/llms.txt"))
            self.assertEqual((self.pages()["/pricing"]["code"], self.pages()["/docs/"]["kind"], self.pages()["/docs/install"]["code"]), ("out-of-scope", "start", ""))
            self.assertNotIn(SITE + "/pricing", self.sent)
            self.assertIn(SITE + "/docs/llms.txt", self.sent)

    def test_the_language_can_be_named(self):
        self.site("/de")
        self.web["/de"] = page("Tee", lang="de-AT")
        self.measure("--lang", "de")
        self.assertEqual((self.pages()["/de"]["code"], self.pages()["/"]["code"]), ("", "language"))

    def test_pages_come_from_the_sitemap_and_the_current_file_too(self):
        self.web.update({"/sitemap.xml": sitemap("/lone"), "/lone": page("Lone"), "/filed": page("Filed"), "/llms.txt": text(GOOD + "- [f](/filed): g\n")})
        self.measure()
        pages = self.pages()
        self.assertEqual((pages["/lone"]["in_sitemap"], pages["/lone"]["lastmod"], pages["/filed"]["in_current"], pages["/lone"]["depth"]), (True, "2026-11-02", True, None))

    def test_points(self):
        base = {"start_links": False, "clicks": None, "depth": None, "inlinks": 0, "in_current": False, "in_sitemap": False, "must": False}
        clicks = list(range(100, 0, -5))        # 20 pages with clicks
        for start, change, points in ((True, {}, 5), (False, {"start_links": True}, 3), (False, {"depth": 1}, 2), (False, {"depth": 2}, 1), (False, {"depth": 3}, 0), (False, {"inlinks": 2}, 0),
                                      (False, {"inlinks": 3}, 1), (False, {"inlinks": 9}, 1), (False, {"inlinks": 10}, 2), (False, {"in_current": True}, 2), (False, {"in_sitemap": True}, 1),
                                      (False, {"clicks": 100}, 3), (False, {"clicks": 95}, 3), (False, {"clicks": 90}, 2), (False, {"clicks": 80}, 2), (False, {"clicks": 75}, 1), (False, {"clicks": 5}, 1),
                                      (False, {"clicks": 0}, 0)):
            got, why = lb.points_of({**base, **change}, start, clicks)
            self.assertEqual(got, points, change)
            self.assertEqual(sum(map(int, re.findall(r"\((\d)\)", why))), points)

    def test_ties_and_must(self):
        self.site("/bb", "/b", "/a", "/linked")
        self.web["/a"] = page("A", links("/linked"))
        self.web["/deep"] = page("Deep")
        self.web["/sitemap.xml"] = sitemap("/deep")
        self.measure("--must", "/deep")
        order = [u.replace(SITE, "") for u in self.json("02_candidates.json")["order"]]
        self.assertEqual(order, ["/deep", "/", "/linked", "/a", "/b", "/bb"])

    def test_clicks_from_search_console(self):
        self.site("/a", "/b")
        export = self.file("Pages.csv", f"Top pages,Clicks,Impressions,CTR,Position\n{SITE}/b,40,900,4.4%,3.1\n{SITE}/gone,5,90,5%,9\n")
        self.measure("--gsc", export)
        self.assertEqual((self.pages()["/b"]["clicks"], self.pages()["/b"]["points"], self.pages()["/a"]["clicks"]), (40, 8, 0))
        self.assertIn("1 of them match no page", self.text("02_candidates.md"))
        self.assertIn("no Search Console export was given".lower(), self.again("--no-md-probe").lower())

    def again(self, *args) -> str:
        self.measure("--force", *args)
        return self.text("02_candidates.md")

    def test_an_export_of_another_site_is_not_used(self):
        self.site("/a")
        export = self.file("Pages.csv", "Top pages,Clicks,Impressions,CTR,Position\nhttps://other.example/b,40,900,4.4%,3.1\n")
        self.measure("--gsc", export)
        self.assertIsNone(self.json("02_candidates.json")["clicks"])
        self.assertIn("was not used", self.text("02_candidates.md"))

    def test_sections_caps_and_the_last_section(self):
        blog = [f"/blog/p{n:02}" for n in range(18)]
        self.site("/pricing", "/products/kettle", "/about", *blog)
        self.measure("--more", 2)
        proposal = self.proposal()
        self.assertEqual(list(proposal), ["Overview", "Products and services", "Pricing", "Guides and articles", "Company", "More"])
        self.assertEqual((proposal["Guides and articles"], proposal["More"]), (blog[:15], blog[15:17]))
        self.assertEqual(self.pages()["/blog/p17"]["decision"], "not listed")
        self.measure("--force", "--list", 3, "--more", 0)
        self.assertEqual(sum(map(len, self.proposal().values())), 3)
        self.assertNotIn("More", self.proposal())

    def test_a_named_page_that_the_tool_would_leave_out(self):
        self.site("/thin", "/gone", "/careers")
        self.web.update({"/thin": page("Thin", words="Few."), "/gone": answer("x", 404)})
        self.measure("--must", "/thin", self.file("must.txt", f"# mine\n{SITE}/gone\nwww.example.com/careers\n"))
        plan = self.json("03_plan.json")
        entries = {e["url"]: e for s in plan["sections"] for e in s["pages"]}
        self.assertIn("--must", entries[SITE + "/thin"]["override"])
        self.assertIn(SITE + "/careers", entries)
        self.assertEqual(plan["left_out"], [{"url": SITE + "/gone", "why": ""}])
        line = f"The owner named {SITE}/gone with --must, and it cannot be listed: it answers 404. Tell the owner."
        self.assertIn(line, self.json("02_candidates.json")["notes"])
        self.assertIn(line, self.text("02_candidates.md").split("## The proposal")[0])
        self.assertEqual(self.text("02_candidates.md").count("with --must, and it cannot be listed"), 1)

    def test_a_list_that_is_cut_says_so(self):
        extra = [f"/p{n}" for n in range(60)]
        self.site("/careers", *extra)
        self.web["/llms.txt"] = text("# Old\n\n## A\n\n" + "".join(f"- [n{n}]({SITE}/none{n}): a b\n" for n in range(43)))
        self.measure("--list", 60, "--more", 0)
        summary = self.text("02_candidates.md")
        self.assertIn("- and 3 more. All of them are in current-links.csv", summary)
        self.assertRegex(summary, r"- and \d+ more\. All of them are in pages\.csv")
        self.assertEqual(sum(r["decision"] == "left out" for r in self.rows("current-links.csv")), 43)
        self.assertEqual(lb.cut_list(["- a"] * lb.ROWS_SHOWN, "x.csv"), ["- a"] * lb.ROWS_SHOWN)
        content = GOOD + "".join(f"* [e{n}](/e{n}): x\n" for n in range(50))
        self.ok("check", "--file", self.file("long.txt", content), "--out", self.path("checked"))
        with open(os.path.join(self.path("checked"), "llms-check.md"), encoding="utf-8") as handle:
            self.assertIn("And 10 more. All of them are in llms-check.json.", handle.read())

    def test_named_pages_are_asked_for_first(self):
        self.site("/a", "/b", "/z")
        self.measure("--must", "/z", "--max-pages", 2)
        self.assertEqual(self.pages()["/z"]["code"], "")

    def test_copies_named_by_the_page(self):
        self.site("/a", "/b", "/c")
        self.web.update({"/a": page("A", head='<link rel="alternate" type="text/markdown" href="/a.md">'), "/a.md": text("# A", kind="text/markdown"),
                         "/b": page("B", link='</b.md>; rel="alternate"; type="text/markdown"'), "/b.md": text("# B", kind="text/markdown"),
                         "/c": page("C", head='<link rel="alternate" type="text/markdown" href="/c.md">')})
        self.measure(probe=True)
        pages = self.pages()
        self.assertEqual([(pages[p]["md_copy"].replace(SITE, ""), pages[p]["md_how"]) for p in ("/a", "/b", "/c")], [("/a.md", "named in the page"), ("/b.md", "named in a header"), ("", "")])
        self.assertIn("does not answer with text", self.text("02_candidates.md"))
        self.sent.clear()
        self.measure("--force")
        self.assertNotIn(SITE + "/a.md", self.sent)
        self.assertEqual(self.pages()["/c"]["md_copy"], SITE + "/c.md")

    def test_copies_at_the_addresses_the_proposal_names(self):
        paths = ["/a.html", "/b.html", "/docs/", "/help/", "/pricing", "/x1", "/x2"]
        self.site(*paths)
        self.web.update({p: text("# copy", kind="text/markdown") for p in ("/a.html.md", "/b.md", "/docs/index.html.md", "/help/index.md", "/pricing.md", "/x2.md")})
        self.web["/x1.md"] = page("Everything is a page here")
        self.measure(probe=True)
        pages = self.pages()
        self.assertEqual([pages[p]["md_copy"].replace(SITE, "") for p in paths], ["/a.html.md", "/b.md", "/docs/index.html.md", "/help/index.md", "/pricing.md", "", "/x2.md"])

    def test_the_search_for_copies_stops(self):
        self.site(*[f"/p{n}" for n in range(9)])
        self.measure(probe=True)
        self.assertEqual(sum(u.endswith(".md") for u in self.sent), 6)      # two addresses for the start page, one for each of four pages
        copies = self.json("02_candidates.json")["copies"]
        self.assertEqual((copies["stopped"], copies["tried"], copies["not_tried"], copies["asked"]), (True, 5, 5, 6))
        summary = self.text("02_candidates.md")
        self.assertIn("5 pages that name no working copy were tried", summary)
        self.assertIn("none of them has one. The tool stopped there. 5 other pages were not tried", summary)
        self.assertNotIn("serves no Markdown copies", summary)

    def test_a_named_copy_that_works_opens_the_search_for_all(self):
        plain = [f"/features/f{n}" for n in range(7)]
        self.site(*plain, "/docs/a", "/docs/b/", "/docs/c")
        self.web.update({"/docs/a": page("A", head='<link rel="alternate" type="text/markdown" href="/docs/a.md">'), "/docs/a.md": text("# A", kind="text/markdown"),
                         "/docs/b/index.md": text("# B", kind="text/markdown"), "/features/f6.md": text("# F", kind="text/markdown")})
        out = self.measure(probe=True)
        pages, copies = self.pages(), self.json("02_candidates.json")["copies"]
        self.assertEqual([pages[p]["md_copy"].replace(SITE, "") for p in ("/docs/a", "/docs/b/", "/docs/c", "/features/f6")], ["/docs/a.md", "/docs/b/index.md", "", "/features/f6.md"])
        self.assertEqual((copies["confirmed"], copies["tried"], copies["found"], copies["stopped"], copies["not_tried"]), (1, 10, 2, False, 0))
        self.assertIn("The search for Markdown copies adds requests too, up to 160", out.splitlines()[0])
        self.assertEqual(self.json("02_candidates.json")["requests"], len(self.sent))
        self.assertNotIn("adds requests too", self.measure("--force").splitlines()[0])

    def test_a_named_copy_that_fails_opens_nothing(self):
        self.site(*[f"/p{n}" for n in range(9)])
        self.web["/p0"] = page("P", head='<link rel="alternate" type="text/markdown" href="/none.md">')
        self.measure(probe=True)
        copies = self.json("02_candidates.json")["copies"]
        self.assertEqual((copies["confirmed"], len(copies["failed"]), copies["stopped"], copies["tried"]), (0, 1, True, 5))

    def test_the_sample_is_spread_over_the_sections(self):
        def entry(url, kind, section):
            return {"url": url, "kind": kind, "section": section}
        pages = [entry("s", "start", "Overview")] + [entry(f"f{n}", "product", "Products") for n in range(4)] + [entry("d1", "docs", "Docs"), entry("d2", "docs", "Docs"), entry("c", "company", "Company")]
        self.assertEqual([p["url"] for p in lb.copy_sample(pages)], ["d1", "d2", "s", "f0", "c"])
        self.assertEqual([p["url"] for p in lb.copy_sample(pages[:5])], ["s", "f0", "f1", "f2", "f3"])

    def test_one_docs_page_with_a_copy_behind_many_others(self):
        self.site(*[f"/features/f{n}" for n in range(7)], "/docs/a/", "/docs/b/")
        self.web.update({"/docs/a/index.md": text("# A", kind="text/markdown"), "/docs/b/index.md": text("# B", kind="text/markdown")})
        self.measure(probe=True)
        self.assertEqual([self.pages()[p]["md_copy"].replace(SITE, "") for p in ("/docs/a/", "/docs/b/")], ["/docs/a/index.md", "/docs/b/index.md"])

    def test_where_the_name_was_guessed(self):
        self.web = {"/docs/": answer(self.web["/"].body.decode().replace("Home | Fernhill Tea", "Documentation | Marlow Ledger")), "/": page("Home")}
        self.measure(site=SITE + "/docs/")
        note = 'The name "Documentation" is a guess from the start page\'s title ("Documentation | Marlow Ledger"). Check it.'
        self.assertIn(note, self.json("02_candidates.json")["notes"])
        self.assertIn(f"- {note}\n", self.text("02_candidates.md").split("## The proposal")[0])
        self.web["/"] = page("Home", head='<meta property="og:site_name" content="Fernhill">')
        self.measure("--force")
        self.assertEqual((self.json("02_candidates.json")["name_guess"], self.json("02_candidates.json")["notes"]), ("Fernhill", []))

    def test_one_point(self):
        self.web["/sitemap.xml"] = sitemap("/lone")
        self.web["/lone"] = page("Lone")
        self.measure()
        self.assertIn("why: 1 point: in a sitemap (1)", self.text("02_candidates.md"))
        self.assertNotIn(" 1 points", self.text("02_candidates.md"))

    def test_a_live_file_that_is_not_utf8(self):
        self.web["/llms.txt"] = text(GOOD.encode("utf-16"))
        self.measure()
        self.assertEqual(ids(self.json("02_candidates.json")["current"]["findings"]), ["A6"])
        self.assertIn("The rest of the file was not read", self.text("02_candidates.md"))
        self.assertFalse(os.path.exists(self.path("current-links.csv")))

    def test_the_current_file(self):
        self.site("/a", "/b", "/login")
        self.web.update({"/llms.txt": text("# Old\n\n## Main\n\n- [A](/a): words\n- [In](/login): sign in\n- [Gone](/gone): x y\n* [O](https://other.example/): z w\n"),
                         "/llms-full.txt": text("# All\n")})
        self.measure()
        data = self.json("02_candidates.json")
        self.assertEqual(ids(data["current"]["findings"]), ["L1", "F3", "F10", "F17", "L9"])
        self.assertEqual([(r["address"], r["decision"]) for r in self.rows("current-links.csv")],
                         [("/a", "proposed"), ("/login", "left out"), ("/gone", "left out"), ("https://other.example/", "another site")])
        self.assertEqual(data["missing_in_current"], [SITE + "/", SITE + "/b"])
        self.assertTrue(data["current_full"]["there"])
        self.assertEqual(len(self.sent), len(set(self.sent)))
        self.assertEqual(self.methods, {"GET"})

    def test_a_web_page_is_no_current_file(self):
        self.web["/llms.txt"] = page("Home")
        self.measure()
        self.assertEqual(ids(self.json("02_candidates.json")["current"]["findings"]), ["A4"])
        self.assertFalse(os.path.exists(self.path("current-links.csv")))

    def test_robots_groups(self):
        self.site("/a", "/b")
        self.web["/robots.txt"] = text("User-agent: ExampleBot\nUser-agent: OtherBot\nDisallow: /a\n\nUser-agent: ThirdBot\nDisallow: /zzz\n\nUser-agent: *\nDisallow: /b\n")
        self.measure()
        self.assertEqual(self.json("02_candidates.json")["robots"], [{"agents": ["ExampleBot", "OtherBot"], "closed": 1, "of": 2, "pages": [SITE + "/a"]}])
        self.assertIn("run ai-visibility-site-audit", self.text("02_candidates.md"))

    def test_files_and_sheets(self):
        self.site("/a")
        self.web["/a"] = page("=1+1")
        self.measure()
        self.assertEqual(sorted(os.listdir(self.out)), ["01_crawl.json", "02_candidates.json", "02_candidates.md", "03_plan.json", "pages.csv"])
        with open(self.path("pages.csv"), "rb") as f:
            self.assertTrue(f.read().startswith(b"\xef\xbb\xbf"))
        self.assertEqual([r["h1"] for r in self.rows("pages.csv")], ["Home", "'=1+1"])
        crawl = self.json("01_crawl.json")
        self.assertTrue(crawl["pages"][0]["markdown"].startswith("# Home"))
        plan = self.json("03_plan.json")
        self.assertEqual((plan["name"], plan["name_guess"], plan["sections"][0]["pages"][0]["note"]), ("", "Fernhill Tea", ""))

    def test_the_folder(self):
        self.measure()
        self.assertIn("not empty", self.refused("measure", "--site", SITE, "--out", self.out))
        plan = self.json("03_plan.json")
        plan["name"] = "Mine"
        lb.save_text(self.path("03_plan.json"), lb.json_text(plan))
        out = self.measure("--force")
        self.assertIn("was edited, so it was kept", out)
        self.assertEqual((self.json("03_plan.json")["name"], self.json("03_plan-new.json")["name"]), ("Mine", ""))

    def test_wrong_input(self):
        run = lambda *args, site=SITE: self.refused("measure", "--site", site, "--out", self.out, *args)
        self.assertIn("Not a web address", run(site="http://"))
        self.assertIn("another host", run("--must", "https://other.example/a"))
        self.assertIn("neither a file nor an address", run("--must", "none.txt"))
        self.assertIn("lies outside /docs/", run("--must", "/pricing", site=SITE + "/docs/"))
        self.assertIn("lies under --leave-out", run("--must", "/a/b", "--leave-out", "/a"))
        self.assertIn("left out by --include", run("--must", "/a", "--exclude", "a$"))
        self.assertIn("whole site", run("--leave-out", "/"))
        self.assertIn("is not a date", run("--today", "soon"))
        self.assertIn("is empty", run("--user-agent", " "))
        for name in ("Googlebot/2.1", "Mozilla/5.0 (compatible; GPTBot/1.0)"):
            self.assertIn("another operator's crawler", run("--user-agent", name))
        self.assertIn("no such folder", run("--previous", os.path.join(self.dir, "none")))
        self.assertIn("same folder", run("--previous", self.out))
        self.assertIn("Cannot read", run("--gsc", os.path.join(self.dir, "none.csv")))
        self.assertEqual(self.sent, [])
        self.web = {"/": Response(url="", error="dns"), "/robots.txt": Response(url="", error="dns")}
        self.assertIn("Could not reach", run())
        self.web = {"/": page(), "/robots.txt": text("User-agent: *\nDisallow: /\n")}
        self.assertIn("robots.txt does not allow", run())
        self.assertFalse(os.path.exists(self.out))


# ---------------------------------------------------------------------------
# read and finalize
# ---------------------------------------------------------------------------

GREEN = f"Six green teas from two gardens, sold loose in bags of 100 g for 1,250 yen. {prose('green leaves')}"
QUESTIONS = ["Which green teas are there?", "What does delivery cost?", "Who runs the shop?", "Where is the start?", "Can I send tea back?"]


class PlanTest(Folder):
    """A small shop that was measured, and a plan that is accepted."""

    def setUp(self) -> None:
        super().setUp()
        self.web = {"/": page("Home", links("/products/green", "/delivery", "/about", "/careers", "/list.pdf")), "/products/green": page("Green teas", words=GREEN),
                    "/delivery": page("Delivery", "<h2>Abroad</h2><p>Tea goes to 14 countries.</p>"), "/about": page("About us"), "/careers": page("Careers"),
                    "/list.pdf": answer("%PDF", kind="application/pdf")}

    LINES = {"/": "The start page: everything about home and the small shop", "/products/green": "Six green teas from two gardens, in bags of 100 g",
             "/delivery": "How delivery works, and the 14 countries tea goes to", "/about": "Who runs the shop, and how it works from day to day"}

    def prepare(self, *args, **more) -> dict:
        self.measure(*args, **more)
        plan = self.json("03_plan.json")
        plan.update(name="Fernhill Tea", summary="Loose tea by post from a small shop.", tests=[{"question": q, "link": SITE + "/about", "found": True} for q in QUESTIONS])
        for section in plan["sections"]:
            for entry in section["pages"]:
                entry["note"] = entry["note"] or self.LINES.get(entry["url"].replace(SITE, ""), "")
        return plan

    def finalize(self, plan: dict, *args) -> str:
        lb.save_text(self.path("03_plan.json"), lb.json_text(plan))
        self.sent.clear()
        out = self.ok("finalize", "--out", self.out, *args)
        self.assertEqual(self.sent, [])
        return out

    def rejected(self, plan: dict) -> str:
        lb.save_text(self.path("03_plan.json"), lb.json_text(plan))
        err = self.refused("finalize", "--out", self.out)
        self.assertFalse(os.path.exists(self.path("llms.txt")))
        return err

    @staticmethod
    def entry(plan: dict, path: str) -> dict:
        return next(e for s in plan["sections"] for e in s["pages"] if e["url"] == SITE + path)


class ReadTest(PlanTest):
    def test_one_page(self):
        self.prepare()
        self.sent.clear()
        out = self.ok("read", "--out", self.out, "--page", "/products/green", "--words", 12)
        for part in ("kind: product", "H1: Green teas", "# Green teas", "Six green teas from two gardens, sold loose", "[cut after 12 words]"):
            self.assertIn(part, out)
        self.assertEqual(self.sent, [])
        self.assertIn("holds no text", self.ok("read", "--out", self.out, "--page", "/list.pdf"))

    def test_the_pages_without_a_line(self):
        plan = self.prepare()
        self.entry(plan, "/about")["note"] = ""
        self.entry(plan, "/delivery")["note"] = " "
        lb.save_text(self.path("03_plan.json"), lb.json_text(plan))
        out = self.ok("read", "--out", self.out, "--missing", "--limit", 1)
        self.assertEqual(out.count("\n=== "), 1)
        self.assertIn("1 more page waits", out)
        for path in ("/about", "/delivery"):
            self.entry(plan, path)["note"] = self.LINES[path]
        self.finalize(plan)
        self.assertIn("has its line", self.ok("read", "--out", self.out, "--missing"))

    def test_wrong_input(self):
        self.assertIn("no such folder", self.refused("read", "--out", self.out, "--missing"))
        self.prepare()
        self.assertIn("Say which pages", self.refused("read", "--out", self.out))
        self.assertIn("does not know", self.refused("read", "--out", self.out, "--page", "/none"))


class RefusalTest(PlanTest):
    def test_each_refusal_by_itself(self):
        self.prepare()
        green, delivery, about = "/products/green", "/delivery", "/about"

        def on(path, **changes):
            return lambda plan: self.entry(plan, path).update(changes)

        def top(**changes):
            return lambda plan: plan.update(changes)

        def add(section=0, **entry):
            return lambda plan: plan["sections"][section]["pages"].append({"name": "N", "note": "Some words here", **entry})

        def drop(path):
            def change(plan):
                for section in plan["sections"]:
                    section["pages"] = [e for e in section["pages"] if e["url"] != SITE + path]
                plan["sections"] = [s for s in plan["sections"] if s["pages"]]
            return change
        cases = [
            (top(fingerprint="x"), "belongs to another run"), (top(name=" "), "no name for the site"), (top(name="A\nB"), "more than one line"), (top(summary=""), "no summary"),
            (top(summary="a\nb"), "more than one line"), (top(summary="a" * 301), "300 is the limit"), (top(name=5), "must be a text"), (top(summary="<b>x</b>"), "HTML tag"),
            (lambda p: p["sections"][0].update(name=""), "it has no name"), (lambda p: p["sections"][0].update(name=p["sections"][1]["name"].upper()), "two sections"),
            (lambda p: p["sections"][0].update(name="A # B"), "holds a #"), (lambda p: p["sections"][0].update(name="A\nB"), "more than one line"),
            (lambda p: p["sections"].append({"name": "Empty", "pages": []}), "holds no page"), (lambda p: p["sections"][0].update(summary="- a"), "begins like a list"),
            (lambda p: p["sections"].append("x"), "must hold a name"),
            (add(url=SITE + "/unknown"), "does not know this page"), (add(url=SITE + about), "listed twice"), (add(url=SITE + "/careers"), "the tool left it out"),
            (add(url=""), "no usable address"), (add(url=SITE + "/x", external=True), "lies on this site"),
            (on(about, name=""), "it has no name"), (on(about, name="a]b"), "square bracket"), (on(about, name="a\nb"), "more than one line"),
            (on(about, note=""), "1 page has no line yet"), (on(about, note=None), "1 page has no line yet"), (on(about, note="a\nb"), "more than one line"), (on(about, note="shop " * 41), "200 is the limit"),
            (on(about, note="About us."), "only repeats"), (on(delivery, name="Post", note="delivery | Fernhill Tea"), "only repeats"),
            (on(green, note="Seven kinds, 7 in all"), "does not hold the figure 7"), (on(delivery, note="Tea goes to 14 countries in 3 days"), "the figure 3"),
            (drop(green), "was proposed for Products and services"), (lambda p: p["left_out"].append({"url": SITE + about, "why": "x"}), "listed and left out at once"),
            (lambda p: p["left_out"].append({"url": SITE + "/careers", "why": ""}), "say why"), (lambda p: p["left_out"].append({"url": "/none", "why": "x"}), "does not know this page"),
            (lambda p: p["left_out"].append({"url": "", "why": "Sold out"}), 'an entry gives a reason ("Sold out") but no address'),
            (top(details=["Fine.\n## Not fine"]), "H1 and H2 are reserved"), (top(details=["# Not fine"]), "H1 and H2 are reserved"), (top(details=["Base URL: https://a.example/"]), "Base URL"),
            (top(details=["```\nopen"]), "not closed"), (top(details="text"), "list of paragraphs"),
            (lambda p: p["tests"].pop(), "there are 4 questions"), (lambda p: p["tests"][0].update(link=SITE + "/careers"), "does not list"), (lambda p: p["tests"][0].update(link=""), "does not list"),
            (lambda p: p["tests"][0].update(found="yes"), "true or false"), (top(ask="x"), "list of questions"), (top(left_out="x"), "left_out"), (top(tests={}), "tests")]
        for change, reason in cases:
            plan = self.fresh()
            change(plan)
            err = self.rejected(plan)
            self.assertIn(reason, err)
            self.assertIn("1 problem:", err, (reason, err))

    def test_an_untouched_plan(self):
        self.measure()
        err = self.refused("finalize", "--out", self.out)
        self.assertIn(f"4 pages have no line yet: {SITE}/, {SITE}/products/green, {SITE}/about and 1 more. Run read --out {self.out} --missing, and", err)
        self.assertEqual(err.count("no line"), 1)

    def test_a_plan_without_sections(self):
        plan = self.prepare()
        plan["sections"] = []
        self.assertIn("the plan has no section", self.rejected(plan))

    def fresh(self) -> dict:
        """The accepted plan again, without measuring again."""
        if not hasattr(self, "accepted"):
            self.accepted = json.dumps(self.prepare("--force"))
        return json.loads(self.accepted)

    def test_reasons_that_allow_no_override(self):
        self.web["/"] = page("Home", links("/about", "/old", "/gone", "/hidden/x"))
        self.web["/old"] = to("/about")
        plan = self.prepare("--leave-out", "/hidden")
        for path in ("/old", "/gone", "/hidden/x"):
            plan["sections"][0]["pages"].append({"url": SITE + path, "name": "N", "note": "Words", "override": "I want it"})
        self.assertEqual(self.rejected(plan).count("cannot be listed"), 3)

    def test_a_test_without_a_question(self):
        plan = self.prepare()
        for blank in ("", "  ", "?", None):
            plan["tests"][len(QUESTIONS):] = [{"question": blank, "link": SITE + "/about", "found": True}]
            err = self.rejected(plan)
            self.assertIn(f"tests, entry {len(QUESTIONS) + 1}: it has no question", err)
            self.assertIn("1 problem:", err)

    def test_a_named_page_has_to_be_settled(self):
        plan = self.prepare("--must", "/careers")
        plan["sections"] = [{**s, "pages": [e for e in s["pages"] if e["url"] != SITE + "/careers"]} for s in plan["sections"]]
        plan["sections"] = [s for s in plan["sections"] if s["pages"]]
        self.assertIn("named it with --must", self.rejected(plan))
        plan["left_out"] = [{"url": "/careers", "why": "No job is open"}]
        self.finalize(plan)

    def test_every_problem_is_named_at_once(self):
        plan = self.prepare()
        plan.update(name="", summary="")
        self.entry(plan, "/about")["note"] = ""
        self.assertIn("3 problems:", self.rejected(plan))

    def test_a_plan_that_cannot_be_read(self):
        self.prepare()
        for content in ("{", "[]"):
            lb.save_text(self.path("03_plan.json"), content)
            self.assertIn("03_plan.json", self.refused("finalize", "--out", self.out))
        self.assertIn("no such folder", self.refused("finalize", "--out", os.path.join(self.dir, "none")))


class FinalizeTest(PlanTest):
    def test_both_files_byte_for_byte(self):
        plan = self.prepare()
        plan["details"] = ["The shop sells no coffee.", "### Post\n\nParcels leave on weekdays."]
        plan["sections"][1].update(name="Teas", summary="All we sell.")
        for section in plan["sections"]:
            if section["name"] == "Policies":
                section["more"] = True
        self.finalize(plan, "--full")
        with open(self.path("llms.txt"), "rb") as f:
            self.assertEqual(f.read().decode("utf-8"), f"""# Fernhill Tea

> Loose tea by post from a small shop.

The shop sells no coffee.

### Post

Parcels leave on weekdays.

## Overview

- [Home]({SITE}/): The start page: everything about home and the small shop

## Teas

All we sell.

- [Green teas]({SITE}/products/green): Six green teas from two gardens, in bags of 100 g

## Company

- [About us]({SITE}/about): Who runs the shop, and how it works from day to day

## Policies

- [Delivery]({SITE}/delivery): How delivery works, and the 14 countries tea goes to
""")
        home = links("/products/green", "/delivery", "/about", "/careers", "/list.pdf")
        shown = "\n\n".join(f"[To {p}]({SITE}{p})" for p in re.findall(r'href="([^"]+)"', home))
        with open(self.path("llms-full.txt"), "rb") as f:
            self.assertEqual(f.read().decode("utf-8"), f"""# Fernhill Tea

> Loose tea by post from a small shop.

This file holds the main text of the pages that llms.txt lists, outside its last section. It was made on 2026-12-29.

## Home

Source: {SITE}/

### Home

{prose('home').strip()}

{shown}

## Green teas

Source: {SITE}/products/green

### Green teas

{GREEN.strip()}

## About us

Source: {SITE}/about

### About us

{prose('about us').strip()}
""")

    def test_headings_of_a_page_move_down_together(self):
        self.finalize(self.prepare(), "--full")
        self.assertIn("### Delivery\n", self.text("llms-full.txt"))
        self.assertIn("#### Abroad\n", self.text("llms-full.txt"))
        self.finalize(self.json("03_plan.json"))
        self.assertFalse(os.path.exists(self.path("llms-full.txt")))

    def test_the_file_passes_its_own_check(self):
        self.finalize(self.prepare())
        self.assertIn("Nothing was found", self.ok("check", "--file", self.path("llms.txt")))

    def test_an_error_of_the_tool_is_said(self):
        plan = self.prepare()
        writer, lb.llms_text = lb.llms_text, lambda check: "# Other\n\n## A\n"
        try:
            self.assertIn("error of the tool", self.rejected(plan))
        finally:
            lb.llms_text = writer

    def test_copies_are_linked_unless_asked_otherwise(self):
        self.web["/about.md"] = text("# About", kind="text/markdown")
        plan = self.prepare(probe=True)
        plan["tests"][0]["link"] = SITE + "/about.md"
        self.finalize(plan)
        self.assertIn(f"- [About us]({SITE}/about.md): ", self.text("llms.txt"))
        self.finalize(plan, "--html-links")
        self.assertIn(f"- [About us]({SITE}/about): ", self.text("llms.txt"))

    def test_two_pages_with_one_copy(self):
        head = '<link rel="alternate" type="text/markdown" href="/all.md">'
        self.web.update({"/about": page("About us", head=head), "/delivery": page("Delivery", "<p>14</p>", head=head)})
        self.finalize(self.prepare())
        self.assertEqual(self.text("llms.txt").count("/all.md"), 1)

    def test_an_address_with_brackets(self):
        self.web["/"] = page("Home", links("/products/tea_(green)"))
        self.web["/products/tea_(green)"] = page("Tea")
        plan = self.prepare()
        self.entry(plan, "/products/tea_(green)")["note"] = "All about tea in the shop"
        plan["tests"] = [{**t, "link": SITE + "/"} for t in plan["tests"]]
        self.finalize(plan)
        self.assertIn(f"({SITE}/products/tea_%28green%29)", self.text("llms.txt"))

    def test_figures_as_the_page_or_the_reader_writes_them(self):
        plan = self.prepare()
        for line in ("Green teas at 1250 yen for bags of 100 g", "Green teas for \u00a51,250", "Green teas, 100% loose, from two gardens"):
            self.entry(plan, "/products/green")["note"] = line
            self.finalize(plan)

    def test_every_caution(self):
        plan = self.prepare()
        self.assertIn("rests on links alone", self.finalize(plan))
        self.entry(plan, "/about")["note"] = "Wonderful holidays beside golden beaches"
        self.entry(plan, "/delivery")["note"] = "Learn more about delivery of tea"
        self.entry(plan, "/")["note"] = "learn more about Delivery of tea"
        plan["summary"] = "Tea since 1931."
        plan["sections"][0]["pages"] += [
            {"url": SITE + "/careers", "name": "Jobs", "note": "How the shop handles careers", "override": "Two jobs are open"},
            {"url": SITE + "/list.pdf", "name": "Price list", "note": "All 99 prices", "override": "Buyers ask for it"},
            {"url": "https://guild.example/tea", "name": "Guild", "note": "The guild of 300 tea shops", "external": True}]
        plan["tests"].append({"question": "Is there a phone number?", "link": "", "found": False})
        plan["ask"] = ["Is the list of prices up to date?"]
        out = self.finalize(plan)
        for part in ("shares 0 of its 5 longer words", "begins with filler", "The same line stands at", "Two jobs are open", "Buyers ask for it", "1 page of other sites was not read",
                     "1 listed file is no web page", "figures that no page of the crawl holds: 1931", "No link was found for the question \"Is there a phone number?\""):
            self.assertIn(part, out)
        self.assertIn("up to date?", self.text("04_build.md"))
        rows = {r["url"]: r for r in self.rows("page-choices.csv")}
        self.assertEqual((rows[SITE + "/careers"]["decision"], rows[SITE + "/careers"]["reason"], rows["https://guild.example/tea"]["kind"]), ("listed", "Two jobs are open", "another site"))

    def test_a_reason_that_ends_with_a_full_stop(self):
        plan = self.prepare()
        for reason, end in (("Two jobs are open.", "Two jobs are open."), ("Why not?", "Why not?"), ("Open", "Open.")):
            plan["sections"][0]["pages"] = plan["sections"][0]["pages"][:1] + [{"url": SITE + "/careers", "name": "Jobs", "note": "How the shop handles careers", "override": reason}]
            for shown in (self.finalize(plan), self.text("04_build.md")):
                self.assertIn(f"The reason given: {end}\n", shown)
        self.assertEqual([lb.sentence(t) for t in ("a", "a.", 'a "b?"', "a (b)")], ["a.", "a.", 'a "b?"', "a (b)."])

    def test_why_a_link_was_removed(self):
        self.web.update({"/llms.txt": text("# Old\n\n## A\n\n- [w](/docs/w.md): a b\n- [r](/real.md): c d\n- [m](mailto:x): e f\n- [o](https://other.example/): g h\n"),
                         "/docs/w.md": page("Webhooks"), "/real.md": text("# Real", kind="text/markdown")})
        self.finalize(self.prepare())
        self.assertEqual({r["old_address"]: r["reason"] for r in self.rows("changes.csv") if r["change"] == "removed"}, {
            "/docs/w.md": "the address ends in .md but answers with a web page", "/real.md": "it answers 200, and it is no page that the crawl met",
            "mailto:x": "it is no web address that can be asked for", "https://other.example/": "it answers 404"})
        row = {"about": lb.OVER_LIMIT, "findings": ["L10"], "status": None, "final": "", "url": SITE}
        self.assertEqual(lb.link_words(row), "")

    def test_cautions_about_size_and_scripts(self):
        paths = [f"/products/p{n}" for n in range(24)]
        self.web = {"/": page("Home", links(*paths, "/app")), "/app": page("App", '<div id="root"></div>', words="x"), **{p: page(f"Kettle {p[-3:]}") for p in paths}}
        plan = self.prepare("--list", 20, "--more", 2)
        plan["tests"] = [{**t, "link": SITE + "/"} for t in plan["tests"]]
        entries = [{"url": SITE + p, "name": f"Kettle {n}", "note": f"Everything about the kettle {p[-3:].strip('/')}"} for n, p in enumerate(paths)]
        plan["sections"] = [plan["sections"][0], {"name": "Kettles", "pages": entries}]
        out = self.finalize(plan)
        for part in ("Kettles holds 24 pages", "lists 25 pages, more than the 22", "may be built by a script"):
            self.assertIn(part, out)

    def test_a_long_file_is_a_caution_and_no_error(self):
        plan = self.prepare()
        plan["details"] = ["tea " * 25_100]
        self.assertIn("more than 100,000 characters", self.finalize(plan))

    def test_a_page_closed_to_all_crawlers(self):
        self.web["/robots.txt"] = text("User-agent: *\nDisallow: /about\n")
        self.assertIn("closes 1 listed page to all crawlers", self.finalize(self.prepare("--ignore-robots")))

    def test_the_sheets_and_the_build(self):
        self.web["/llms.txt"] = text(f"# Old\n\n> s\n\n## Company\n\n- [About us]({SITE}/about): {self.LINES['/about']}\n- [Post]({SITE}/delivery): Old line\n"
                                     f"- [Jobs]({SITE}/careers): Work here\n- [Lost]({SITE}/lost): Nothing\n")
        plan = self.prepare("--gsc", self.file("Pages.csv", f"Page,Clicks\n{SITE}/about,3\n"))
        plan["sections"] = [s for s in plan["sections"] if s["name"] != "Products and services"]
        plan["left_out"] = [{"url": SITE + "/products/green", "why": "Sold out until spring"}]
        out = self.finalize(plan)
        self.assertNotIn("rests on links alone", out)
        changes = {r["old_address"] or r["new_address"]: r for r in self.rows("changes.csv")}
        self.assertEqual({k.replace(SITE, ""): r["change"] for k, r in changes.items()},
                         {"/about": "kept", "/delivery": "kept, moved, name changed, line changed", "/careers": "removed", "/lost": "removed", "/": "added"})
        self.assertEqual((changes[SITE + "/careers"]["reason"], changes[SITE + "/lost"]["reason"]), ("a page about jobs", "it answers 404"))
        rows = {r["url"].replace(SITE, ""): r for r in self.rows("page-choices.csv")}
        self.assertEqual({k: r["decision"] for k, r in rows.items()}, {"/": "listed", "/about": "listed", "/delivery": "listed", "/careers": "left out by the tool", "/list.pdf": "left out by the tool",
                                                                       "/lost": "left out by the tool", "/products/green": "left out by you"})
        build = self.text("04_build.md")
        for part in ("Sold out until spring", "What the new file changes", "Google Search does not use the file", "check --site " + SITE + "/llms.txt --links", "19.5%", QUESTIONS[0]):
            self.assertIn(part, build)
        self.assertEqual(self.json("04_build.json")["counts"]["left out by you"], 1)

    def test_crawlers_that_robots_names(self):
        self.web["/robots.txt"] = text("User-agent: ExampleBot\nUser-agent: OtherBot\nDisallow: /about\nDisallow: /delivery\n\nUser-agent: ThirdBot\nDisallow: /careers\n")
        plan = self.prepare()
        line = f"robots.txt closes 2 listed pages to ExampleBot, OtherBot: {SITE}/about, {SITE}/delivery. The owner decides whether that rule is meant"
        out = self.finalize(plan)
        build = self.text("04_build.md")
        for shown in (out, build):
            self.assertIn(line, shown)
        self.assertNotIn("ThirdBot", build)
        self.assertNotIn("to all crawlers", out)
        self.assertIn(f"- ExampleBot, OtherBot: 2 of 4 listed pages closed: {SITE}/about, {SITE}/delivery", build)
        closed = {r["url"].replace(SITE, ""): r["closed_to"] for r in self.rows("page-choices.csv")}
        self.assertEqual((closed["/"], closed["/about"], closed["/careers"]), ("", "ExampleBot; OtherBot", "ThirdBot"))

    def test_crawlers_shut_out_one_by_one_are_one_caution(self):
        names = [f"Bot{n}" for n in range(1, 8)]
        self.web["/robots.txt"] = text("".join(f"User-agent: {name}\nDisallow: /\n\n" for name in names) + "User-agent: LastBot\nDisallow: /about\n")
        out = self.finalize(self.prepare())
        self.assertEqual(out.count("The owner decides whether that rule is meant"), 2)
        self.assertIn("robots.txt closes 4 listed pages to Bot1, Bot2, Bot3, Bot4, Bot5 and 2 more: ", out)
        self.assertIn(f"robots.txt closes 1 listed page to LastBot: {SITE}/about. ", out)
        self.assertIn("- Bot1, Bot2, Bot3, Bot4, Bot5 and 2 more: 4 of 4 listed pages closed: ", self.text("04_build.md"))
        closed = {r["url"].replace(SITE, ""): r["closed_to"] for r in self.rows("page-choices.csv")}
        self.assertEqual(closed["/about"], "; ".join(names + ["LastBot"]))

    def test_pages_not_tried_for_a_copy(self):
        self.web.update({"/products/green.md": text("# Green", kind="text/markdown"), "/products/green": page("Green teas", words=GREEN, head='<link rel="alternate" type="text/markdown" href="/products/green.md">')})
        plan = self.prepare(probe=True)
        self.assertNotIn("not tried for one", self.finalize(plan))
        plan["sections"][0]["pages"].append({"url": SITE + "/careers", "name": "Jobs", "note": "How the shop handles careers", "override": "Two jobs are open"})
        self.assertIn(f"1 listed page was not tried for one, because it had no place in the proposal: {SITE}/careers", self.finalize(plan))
        self.assertNotIn("not tried for one", self.finalize(plan, "--html-links"))

    def test_a_named_page_that_cannot_be_listed_is_a_caution(self):
        plan = self.prepare("--must", "/gone")
        plan["left_out"][0]["why"] = "It is gone"
        out = self.finalize(plan)
        self.assertIn(f"The owner named {SITE}/gone with --must, and it cannot be listed: it answers 404. Tell the owner.\n", out)
        self.assertIn(f"The owner named {SITE}/gone with --must", self.text("04_build.md"))

    def test_links_that_lead_nowhere_are_plain_text_in_the_full_file(self):
        body = ('<p>See <a href="/gone#x">the [old] page</a>, <a href="/old">moved</a>, <a href="/wall">wall</a>, <a href="/hidden/a">hidden</a>, <a href="/skip">skip</a>, '
                '<a href="/shut">shut</a>, <a href="/delivery">delivery</a> and <a href="https://other.example/">other</a>.</p><pre>[x](https://www.example.com/gone)</pre>')
        self.web.update({"/about": page("About us", body), "/old": to("/gone"), "/wall": answer("x", 403), "/hidden/a": page("Hidden"), "/skip": page("Skip"), "/shut": page("Shut"),
                         "/robots.txt": text("User-agent: *\nDisallow: /shut\n")})
        self.finalize(self.prepare("--leave-out", "/hidden", "--exclude", "/skip$"), "--full")
        full = self.text("llms-full.txt")
        self.assertIn(f"See the \\[old\\] page, moved, [wall]({SITE}/wall), hidden, skip, shut, [delivery]({SITE}/delivery) and [other](https://other.example/).", full)
        self.assertIn(f"[x]({SITE}/gone)", full)
        build = self.text("04_build.md")
        for part in ("5 links inside the page texts were written as plain text", "answers an error 2", "left out with --leave-out 1", "left out with --exclude 1", "closed by robots.txt to all crawlers 1"):
            self.assertIn(part, build)

    def test_the_full_file_is_named_when_it_was_made(self):
        plan = self.prepare()
        self.finalize(plan)
        self.assertNotIn("Put llms-full.txt", self.text("04_build.md"))
        self.finalize(plan, "--full")
        build = self.text("04_build.md")
        for part in (f"Put llms-full.txt beside it, at {SITE}/llms-full.txt", "convention of documentation platforms", "needs a new run", "This is this tool's advice"):
            self.assertIn(part, build)

    def test_what_finalize_prints(self):
        out = self.finalize(self.prepare())
        command = next(line for line in out.splitlines() if " check --file " in line)
        for part in (os.path.join(self.out, "llms.txt"), f"--site {SITE}/llms.txt", "--links"):
            self.assertIn(part, command)
        self.assertEqual((out.count("4 links"), out.count("4 sections"), out.count("4 pages")), (1, 1, 0), out)

    def test_the_full_file_that_is_live_today(self):
        self.finalize(self.prepare())
        self.assertIn("none is live today", self.text("04_build.md") + self.text("02_candidates.md"))

    @unittest.skipUnless(hasattr(time, "tzset"), "needs time.tzset")
    def test_the_date_is_that_of_this_computer(self):
        before = os.environ.get("TZ")

        def back():
            os.environ.pop("TZ", None) if before is None else os.environ.update(TZ=before)
            time.tzset()
        self.addCleanup(back)
        for zone, day in (("XXX-14", "2026-12-30"), ("XXX+13", "2026-12-28")):
            os.environ["TZ"] = zone
            time.tzset()
            shutil.rmtree(self.out, ignore_errors=True)
            self.finalize(self.prepare(), "--full")
            self.assertEqual(self.json("02_candidates.json")["today"], day)
            self.assertIn(f"It was made on {day}.", self.text("llms-full.txt"))
            self.ok("check", "--site", SITE, "--delay", 0, "--out", self.path("checked"))
            with open(os.path.join(self.path("checked"), "llms-check.json"), encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["checked_on"], day)

    def test_a_file_below_the_root(self):
        self.web = {"/docs/": page("Docs", links("/docs/install")), "/docs/install": page("Install")}
        plan = self.prepare(site=SITE + "/docs/")
        for section in plan["sections"]:
            for entry in section["pages"]:
                entry["note"] = f"What the shop says about {entry['name'].lower()} from day to day"
        plan["tests"] = [{**t, "link": SITE + "/docs/"} for t in plan["tests"]]
        self.finalize(plan)
        self.assertIn(f"Put llms.txt at {SITE}/docs/llms.txt", self.text("04_build.md"))


class LaterRunTest(PlanTest):
    def test_what_is_carried_over(self):
        self.web["/"] = page("Home", links("/products/green", "/delivery", "/about", "/careers", "/products/red", "/products/blue"))
        self.web.update({"/products/red": page("Red teas"), "/products/blue": page("Blue teas")})
        plan = self.prepare()
        self.entry(plan, "/products/red")["note"] = "Everything about red teas in the shop"
        plan["sections"] = [{**s, "pages": [e for e in s["pages"] if not e["url"].endswith("/blue")]} for s in plan["sections"]]
        plan["left_out"] = [{"url": SITE + "/products/blue", "why": "Not sold"}]
        plan["sections"][1]["name"] = "Teas"
        plan["sections"][0]["pages"] += [{"url": SITE + "/careers", "name": "Jobs", "note": "How the shop handles careers", "override": "Two jobs are open"},
                                         {"url": "https://guild.example/", "name": "Guild", "note": "The guild of tea shops", "external": True}]
        self.finalize(plan)

        first, self.out = self.out, os.path.join(self.dir, "second")
        self.web.update({"/delivery": page("Delivery", "<p>Tea goes to 15 countries.</p>"), "/products/red": answer("x", 404), "/products/white": page("White teas"),
                         "/about": answer(self.web["/about"].body.decode().replace("<title>About us", "<title>The people"))})
        self.web["/"] = answer(self.web["/"].body.decode().replace("To /products/red", "To /products/red").replace("</footer>", '<a href="/products/white">w</a></footer>'))
        self.measure("--previous", first)
        rows = {r["page"].replace(SITE, ""): (r["change"], r["section"]) for r in self.rows("since-last.csv")}
        self.assertEqual(rows, {"/": ("unchanged", "Overview"), "/careers": ("unchanged", "Overview"), "https://guild.example/": ("another site, not checked", "Overview"),
                                "/products/green": ("unchanged", "Teas"), "/products/red": ("gone: it answers 404", "Teas"), "/about": ("title changed", "Company"),
                                "/delivery": ("text changed", "Policies"), "/products/white": ("new page", "Teas")})
        plan = self.json("03_plan.json")
        self.assertEqual((plan["name"], plan["summary"], plan["left_out"]), ("Fernhill Tea", "Loose tea by post from a small shop.", [{"url": SITE + "/products/blue", "why": "Not sold"}]))
        delivery, white = self.entry(plan, "/delivery"), self.entry(plan, "/products/white")
        self.assertEqual((delivery["changed"], delivery["reviewed"], delivery["note"], white["note"], white.get("carried")), (True, False, self.LINES["/delivery"], "", None))
        self.assertEqual(self.entry(plan, "/careers")["override"], "Two jobs are open")

        white["note"] = "Everything about white teas in the shop"
        plan["tests"] = [{"question": q, "link": SITE + "/", "found": True} for q in QUESTIONS]
        err = self.rejected(plan)
        self.assertIn("does not hold the figure 14", err)
        self.assertIn("text changed since the line was written", err)
        self.assertIn("=== " + SITE + "/delivery", self.ok("read", "--out", self.out, "--missing"))
        delivery.update(note="How delivery works, and the 15 countries tea goes to", reviewed=True)
        del delivery["changed"]
        self.finalize(plan)
        self.assertIn("text changed: 1", self.text("04_build.md"))

    def test_an_earlier_run_has_to_be_finished(self):
        self.prepare()
        self.assertIn("finished with finalize", self.refused("measure", "--site", SITE, "--out", os.path.join(self.dir, "b"), "--previous", self.out))


# ---------------------------------------------------------------------------
# The documents
# ---------------------------------------------------------------------------

class DocumentTest(unittest.TestCase):
    @staticmethod
    def read(name: str) -> str:
        with open(os.path.join(ROOT, name), encoding="utf-8") as f:
            return f.read()

    def test_the_method_names_every_rule(self):
        method = self.read("references/method.md")
        for name in lb.FINDINGS:
            self.assertRegex(method, rf"\| {name} \|", name)
        for code in lb.CODES:
            self.assertIn(f"`{code}`", method)
        for word in [*lb.KIND_OF_WORD, *lb.LISTING_WORDS, *lb.KIND_OF_TYPE]:
            self.assertRegex(method, rf"\b{re.escape(word)}\b", word)
        for name in ("LIST_PAGES", "MORE_PAGES", "SECTION_CAP", "NOTE_MAX", "SUMMARY_MAX", "THIN_WORDS", "BIG_FILE_CHARS", "MANY_LINKS", "MD_PROBE_FIRST", "LINK_CHECK_MAX",
                     "OTHER_SITE_MAX", "MAX_LLMS_BYTES", "WORD_OVERLAP_MIN"):
            self.assertIn(f"`{name}`", method)

    def test_the_deliverables_name_every_column(self):
        deliverables = self.read("references/deliverables.md")
        for column in {*lb.PAGE_COLUMNS, *lb.CURRENT_COLUMNS, *lb.SINCE_COLUMNS, *lb.CHOICE_COLUMNS, *lb.CHANGE_COLUMNS}:
            self.assertIn(f"`{column}`", deliverables)

    def test_the_skill_file(self):
        skill = self.read("SKILL.md")
        description = re.search(r"^description: (.*)$", skill, re.MULTILINE).group(1)
        self.assertLessEqual(len(description), 1024)
        self.assertLess(skill.count("\n"), 500)
        options = {o for action in lb.build_parser()._subparsers._group_actions[0].choices.values() for a in action._actions for o in a.option_strings if o.startswith("--")}
        for option in set(re.findall(r"(?<![\w-])--[a-z][a-z-]+", skill)):
            self.assertIn(option, options)

    def test_no_long_dash_anywhere(self):
        for folder, _, names in os.walk(ROOT):
            for name in names:
                if name.endswith((".md", ".py")) and name not in ("sitecrawl.py", "gscexport.py", "test_sitecrawl.py", "test_gscexport.py"):
                    self.assertNotRegex(self.read(os.path.relpath(os.path.join(folder, name), ROOT)), "[\u2013\u2014]", name)

    def test_the_examples_in_the_worked_cases_follow_the_format(self):
        blocks = re.findall(r"```markdown\n(# .*?)```", self.read("references/worked-cases.md"), re.DOTALL)
        self.assertTrue(blocks)
        for block in blocks:
            self.assertEqual([f for f in lb.format_findings(lb.read_llms(block)) if f["severity"] != "info"], [])


if __name__ == "__main__":
    unittest.main()
