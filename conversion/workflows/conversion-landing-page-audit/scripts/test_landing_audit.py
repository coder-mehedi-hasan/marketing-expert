"""Tests for landing_audit.py. No network, no key, no sleeping: every request goes to a fake fetch."""
from __future__ import annotations

import contextlib
import csv
import dataclasses
import io
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import landing_audit as la  # noqa: E402
from sitecrawl import Response  # noqa: E402

NOW = datetime(2026, 1, 31, 12, 0, tzinfo=timezone.utc)
URL = "https://www.example.com/"
FILLER = "Plain words about pallets and trucks fill this part of the page. "       # 12 words
KEY = "not-a-real-key"

# The page of worked case 1: a demo page that an ad leads to.
DEMO = """<!doctype html><html><head><title>Pallet planning | Tidewater Freight</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><script src="/app.js"></script></head><body>
<header><nav><a href="/pricing">Pricing</a> <a href="/about">About</a></nav></header>
<main><h1>Welcome to the future of freight</h1>
<p>Tidewater Freight helps warehouse teams plan full trucks from one screen.</p>
<a class="btn" href="/demo">Learn more</a>
<img src="/hero.jpg" alt="A planning screen" loading="lazy">
<h2>Trusted by</h2><ul><li>Oakline Foods</li><li>Harbor Paper</li></ul>
<p>Oakline Foods cut empty truck space by 18% in one season.</p>
<p>""" + FILLER * 6 + """</p>
<form action="/lead" method="post"><label for="n">Name</label><input id="n" name="name" autocomplete="name" required>
<input name="email" type="text" placeholder="Work email" required><input name="phone" type="tel" placeholder="Phone">
<button>Submit</button></form></main>
<footer><a href="https://www.linkedin.com/company/tidewater-example">LinkedIn</a> \u00a9 2026 Tidewater Freight</footer>
</body></html>"""

# The page of worked case 2: a trial page that passes most checks.
TRIAL = """<!doctype html><html><head><title>Rota planning for cafes | Fernhill</title>
<meta name="viewport" content="width=device-width"></head><body>
<main><h1>Plan next week's rota in ten minutes</h1><p>Fernhill is rota software for cafes with 5 to 50 staff.</p>
<a class="button" href="/signup">Start a free 14-day trial</a><p>No credit card needed. Cancel any time.</p>
<blockquote>We stopped fixing the rota by phone on Sunday nights.<footer>Manager, Copper Kettle Cafe</footer></blockquote>
<p>""" + FILLER * 5 + """</p></main></body></html>"""


def html(body: str, head: str = "") -> str:
    return f"<!doctype html><html><head>{head}</head><body>{body}</body></html>"


def read(body: str, head: str = "", url: str = URL, terms: dict | None = None) -> dict:
    return la.PageReader(html(body, head), url, terms).read()


def kinds(page: dict) -> list:
    return [(b["kind"], b["region"], b["text"]) for b in page["blocks"]]


def answer(body="", status: int = 200, kind: str = "text/html; charset=utf-8", ttfb: int = 120, **headers) -> Response:
    data = body.encode("utf-8") if isinstance(body, str) else body
    names = {name.replace("_", "-"): value for name, value in headers.items()}
    return Response(url="", status=status, headers={"content-type": kind, **names}, body=data, ttfb_ms=ttfb, elapsed_ms=ttfb + 40,
                    wire_bytes=len(data))


def redirect(to: str, status: int = 301) -> Response:
    return answer(status=status, location=to)


def lab(score, lcp=2000.0, cls=0.05, tbt=100.0, field=None) -> Response:
    """One answer of the speed API."""
    audits = {name: {"numericValue": value, "displayValue": "shown", "score": 1} for name, value in (
        ("largest-contentful-paint", lcp), ("cumulative-layout-shift", cls), ("total-blocking-time", tbt))}
    data = {"lighthouseResult": {"categories": {"performance": {"score": score}}, "audits": audits}}
    if field:
        data["loadingExperience"] = {"id": URL, "metrics": {"LARGEST_CONTENTFUL_PAINT_MS": {"percentile": 3100, "category": field}}}
    return answer(json.dumps(data), kind="application/json")


def look(text="", actions=(), covering=(), width=375, height=812, **more) -> dict:
    return {"width": width, "height": height, "scale": 1, "scroll_y": 0, "page_width": width, "first_screen_text": text,
            "actions": [box(*a) for a in actions], "covering": [{**box(*c[:5]), "share": c[5]} for c in covering], **more}


def box(text, top=400, left=20, width=200, height=48) -> dict:
    return {"text": text, "top_px": top, "left_px": left, "width_px": width, "height_px": height}


class Folder(unittest.TestCase):
    """A folder for the run, a fake web, and short ways to run the tool."""

    def setUp(self) -> None:
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.out = os.path.join(self.dir, "out")
        self.web: dict = {}
        self.sent: list = []
        self.slept: list = []
        self.agents: set = set()

    def fetch(self, url, method="GET", headers=None, timeout=20.0, max_bytes=0):
        self.sent.append((method, url))
        self.agents.add(json.dumps(headers))
        found = self.web.get((method, url), self.web.get(url))
        if isinstance(found, list):
            found = found.pop(0)
        if found is None:
            found = answer(status=404) if url.endswith("/robots.txt") else answer(status=200, kind="image/png")
        return dataclasses.replace(found, url=url)

    def main(self, *args) -> tuple:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = la.main([str(a) for a in args], fetch=self.fetch, sleep=self.slept.append, now=lambda: NOW)
        return code, out.getvalue(), err.getvalue()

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

    def json(self, name: str, folder: str | None = None) -> dict:
        with open(os.path.join(folder or self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name: str) -> str:
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return f.read()

    def rows(self, name: str) -> list:
        with open(os.path.join(self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def measure(self, page=None, *args, out: str | None = None) -> str:
        """Measure one page over the fake web."""
        if page is not None:
            self.web[URL] = page if isinstance(page, (Response, list)) else answer(page)
        code, printed, err = self.main("measure", "--url", URL, "--out", out or self.out, *args)
        self.assertEqual(code, 0, err)
        return printed

    def checks(self, page=None, *args) -> dict:
        self.measure(page, "--force", *args)
        return {c["id"]: c for c in self.json(la.CHECKS_FILE)["pages"][0]["checks"]}

    def state(self, name: str, body: str, *args, head: str = "") -> str:
        return self.checks(html(body, head), *args)[name]["state"]


# ---------------------------------------------------------------------------
# 1 to 5: reading a page
# ---------------------------------------------------------------------------

class TestReader(unittest.TestCase):
    def test_a_nav_and_a_site_header_are_menu(self):
        page = read("<header>Logo text <a href='/a'>A</a></header><nav>Nav</nav><div role='navigation'>Role</div><p>Body</p>")
        self.assertEqual([b["region"] for b in page["blocks"]], ["menu", "menu", "menu", "body"])

    def test_a_header_with_a_main_heading_or_a_form_is_body(self):
        self.assertEqual(kinds(read("<header><h1>Hero</h1><p>Line</p></header>")), [("heading", "body", "Hero"), ("text", "body", "Line")])
        self.assertEqual({b["region"] for b in read("<header><form><input name=a></form></header>")["blocks"]}, {"body"})

    def test_footer_by_tag_and_by_role_and_a_nav_inside_it(self):
        page = read("<footer>One<nav>Two</nav></footer><div role='contentinfo'>Three</div>")
        self.assertEqual({b["region"] for b in page["blocks"]}, {"footer"})

    def test_what_is_not_seen_is_left_out_and_its_words_are_counted(self):
        page = read("<p>Shown</p><p hidden>one two</p><p aria-hidden='true'>three</p><p style='display: none'>four</p>"
                    "<p style='visibility:hidden'>five</p><dialog>six</dialog><script>a b</script><style>c</style><noscript>d</noscript>"
                    "<template>e</template><svg><text>f</text></svg><!-- g -->")
        self.assertEqual(kinds(page), [("text", "body", "Shown")])
        self.assertEqual(page["hidden_words"], 6)

    def test_an_open_dialog_is_seen(self):
        self.assertEqual(kinds(read("<dialog open>Hello</dialog>")), [("text", "body", "Hello")])

    def test_block_kinds_in_document_order(self):
        page = read("<h2>Head</h2><p>Para</p><ul><li>Item</li></ul><table><tr><td>Cell</td></tr></table><div>Loose</div>"
                    "<img src='/a.png' alt='Pic'><blockquote>Said</blockquote><iframe src='https://video.example/x'></iframe>"
                    "<form><button>Go now</button></form>")
        self.assertEqual([b["kind"] for b in page["blocks"]],
                         ["heading", "text", "text", "text", "text", "image", "quote", "frame", "form", "action"])
        self.assertEqual([b["n"] for b in page["blocks"]], list(range(1, 11)))
        self.assertEqual(page["blocks"][7]["host"], "video.example")

    def test_words_before_counts_the_body_alone(self):
        page = read("<nav>one two three</nav><h1>Two words</h1><p>Three more words</p><a class='btn' href='/x'>Buy</a><p>End</p>")
        self.assertEqual([b["words_before"] for b in page["blocks"]], [0, 0, 2, 5, 6])
        self.assertEqual(page["body_words"], 7)

    def test_inline_tags_keep_a_sentence_whole(self):
        self.assertEqual(kinds(read("<p>Plan <b>every</b> tr<i>uck</i></p>")), [("text", "body", "Plan every truck")])

    def test_the_top_ends_at_the_word_limit(self):
        page = read(f"<p>{'word ' * 99}</p><p>last</p><p>after</p>")
        self.assertEqual([b["text"][:5] for b in la.top_blocks(page)], ["word ", "last"])

    def test_broken_html_never_raises(self):
        for text in ("<p>a<div>b</p></span><b>c", "<![if !IE]><p>x</p>", "<a href=<button>x", "<", "</p></p>", "<p " * 50, "<div>" * 3000 + "deep"):
            with self.subTest(text=text[:20]):
                la.PageReader(text, URL).read()


class TestNotice(Folder):
    """Point 1: a cookie or consent notice is set aside."""
    BAR = ("<div class='cookie-bar'>We use cookies to count visits. <button type='button' class='cookie-accept'>Accept</button></div>")

    def test_a_notice_is_no_part_of_the_top_and_its_button_no_call_to_action(self):
        body = f"{self.BAR}<h1>Our prices</h1><p>{FILLER * 16}</p><a class='btn' href='/news'>Subscribe</a>"
        checks = self.checks(html(body))
        self.assertEqual((checks["A1"]["value"], checks["A2"]["state"], checks["A6"]["value"]),
                         ("1 candidate in the body", "fail", "1 different action: \"Subscribe\" -> /news (1 time)"))
        self.assertIn("comes after 194 words", checks["A2"]["value"])
        self.assertEqual(checks["J5"]["items"], ["\"Subscribe\" -> /news"])
        self.assertIn("\"Subscribe\"", checks["J6"]["value"])
        self.assertNotIn("cookies", " ".join(checks["J1"]["items"]))
        text = self.text(la.CHECKS_MD)
        self.assertIn("\nSet aside as a notice: \"Accept\"\n", text)
        self.assertIn("The HTML holds a notice: \"We use cookies to count visits.\" Whether it covers the page, only a look shows.", text)
        self.assertIn("text (notice, after 0 words): We use cookies to count visits.", self.text("page-1.md"))

    def test_without_a_notice_nothing_is_said_of_one(self):
        self.assertEqual(self.checks(DEMO)["J12"]["items"], [])
        self.assertNotIn("Set aside", self.text(la.CHECKS_MD))

    def test_what_marks_a_notice(self):
        for body in ("<div id='onetrust-banner'>x</div>", "<div aria-label='Cookie settings'>x</div>", "<div class='consentBanner'>x</div>",
                     "<div id='cmp'>x</div>", "<section class='gdpr'><div><p>x</p></div></section>", "<footer><div class='cookies'>x</div></footer>"):
            with self.subTest(body=body):
                self.assertEqual({b["region"] for b in read(body)["blocks"]}, {"notice"})

    def test_what_is_no_notice(self):
        for body in ("<div class='cook'>x</div>", "<div class='cmp-text'>x</div>", "<div class='has-cookie-bar'><h1>x</h1></div>",
                     "<div class='cookie-ready'><main>x</main></div>", "<main class='cookie-ready'>x</main>",
                     "<form><div class='consent'>x</div></form>"):
            with self.subTest(body=body):
                self.assertEqual({b["region"] for b in read(body)["blocks"]}, {"body"})
        page = la.PageReader("<body class='cookie-unset'><p>x</p></body>", URL).read()
        self.assertEqual(page["blocks"][0]["region"], "body")

    def test_terms_add_a_token(self):
        body = "<div class='privacy-bar'>Hello <button>Fine</button></div><p>Text</p>"
        self.assertEqual(self.checks(html(body))["A1"]["state"], "pass")
        terms = self.file("terms.txt", "notice: privacy-bar\n")
        self.assertEqual(self.checks(html(body), "--terms", terms)["A1"]["state"], "fail")
        self.assertEqual({b["region"] for b in read("<div class='privacy'>x</div>", terms=la.read_terms(terms))["blocks"]}, {"body"})


class TestActions(unittest.TestCase):
    def actions(self, body: str) -> list:
        return [(a["text"], a["kind"], a["target"]) for a in read(body)["actions"]]

    def test_every_kind(self):
        self.assertEqual(self.actions(
            "<button>One</button><form action='/f'><button>Two</button><input type='submit' value='Three'><input type='button' value='Four'>"
            "<button type='button'>Five</button></form><a class='btn' href='/six'>Six</a><a role='button' href='/seven'>Seven</a>"
            "<a class='cta' href='/f.pdf' download>Eight</a><a href='tel:+1 555 0100'>Nine</a><a href='mailto:team@example.com?subject=x'>Ten</a>"), [
            ("One", "button", None), ("Two", "submit", "form 1"), ("Three", "submit", "form 1"), ("Four", "button", None), ("Five", "button", None),
            ("Six", "link", URL + "six"), ("Seven", "link", URL + "seven"), ("Eight", "download", URL + "f.pdf"), ("Nine", "call", "tel:+15550100"),
            ("Ten", "email", "mailto:team@example.com")])

    def test_class_and_id_tokens_count_whole_only(self):
        self.assertEqual(self.actions("<a class='subtn' href='/a'>A</a><a class='ctabox' href='/b'>B</a><a href='/c'>C</a>"), [])
        self.assertEqual(len(self.actions("<a class='btn-primary' href='/a'>A</a><a id='main_cta' href='/b'>B</a>")), 2)

    def test_text_from_aria_label_and_from_the_alt_of_an_image(self):
        self.assertEqual([a[0] for a in self.actions("<button aria-label='Open cart'></button><button><img src='/x.png' alt='Buy now'></button>")],
                         ["Open cart", "Buy now"])

    def test_a_place_on_the_page_is_a_target(self):
        self.assertEqual([a[2] for a in self.actions("<a class='btn' href='#plans'>A</a><a class='btn' href='/#plans'>B</a>")], ["#plans", "#plans"])

    def test_the_same_target_or_the_same_words_are_one_action(self):
        page = read("<a class='btn' href='/x'>Start</a><a class='btn' href='/x'>Try it</a><button>Chat</button><button>CHAT</button>")
        self.assertEqual([(d["texts"], d["count"]) for d in la.different_actions(page["actions"])], [(["Start", "Try it"], 2), (["Chat", "CHAT"], 2)])

    def test_menu_footer_and_search_are_not_among_the_body_actions(self):
        page = read("<nav><button>Menu</button></nav><form role='search'><input name='q'><button>Find</button></form><button>Main</button>"
                    "<footer><button>Foot</button></footer>")
        self.assertEqual([a["text"] for a in la.body_actions(page)], ["Main"])

    def test_a_mail_link_inside_a_sentence_leaves_the_sentence_whole(self):
        page = read("<p>Write to <a href='mailto:team@example.com'>our team</a> today.</p>")
        self.assertEqual([(b["kind"], b["text"]) for b in page["blocks"]], [("text", "Write to our team today."), ("action", "our team")])
        self.assertEqual(page["body_words"], 5)


class TestNamedActions(Folder):
    """--action, and the plain links named beside the calls to action."""
    BODY = f"<h1>Prices</h1><p>{FILLER}</p><p>You can <a href='/team'>Choose the Team plan</a> today.</p><a href='/more'>Read more here</a>"

    def test_a_named_link_is_a_call_to_action_and_its_address_is_asked_for(self):
        checks = self.checks(html(self.BODY + "<button>Subscribe</button>"), "--action", " choose the TEAM  plan")
        self.assertEqual((checks["A1"]["state"], checks["A1"]["value"]), ("pass", "2 candidates in the body"))
        self.assertEqual((checks["A2"]["state"], checks["A3"]["state"]), ("pass", "pass"))
        self.assertIn("\"Choose the Team plan\" -> /team comes after 15 words", checks["A2"]["value"])
        self.assertIn("Named with --action: \"Choose the Team plan\" -> /team", checks["J6"]["value"])
        self.assertIn(("HEAD", URL + "team"), self.sent)
        self.assertIn("You can Choose the Team plan today.", self.text("page-1.md"), "the sentence stays whole")
        self.assertIn("- Named as a call to action: choose the TEAM plan", self.text(la.CHECKS_MD))

    def test_only_a_plain_link_named_is_no_button(self):
        check = self.checks(html(self.BODY), "--action", "Choose the Team plan", "--action", "Read more here")["A1"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("plain links by their markup: \"Choose the Team plan\" -> /team (1 time)", check["value"])

    def test_a_named_link_in_the_menu_counts_and_one_in_a_notice_does_not(self):
        nav = "<nav><a href='/start'>Start now</a></nav><p>Text</p>"
        self.assertIn("\"Start now\"", self.checks(html(nav), "--action", "Start now")["A2"]["value"])
        self.web[URL] = answer(html("<div class='cookie-bar'><a href='/p'>Privacy</a></div><p>Text</p>"))
        self.assertIn("no link or button", self.refused("measure", "--url", URL, "--out", self.out, "--force", "--action", "Privacy"))

    def test_a_text_that_stands_nowhere_is_refused(self):
        self.web[URL] = answer(html(self.BODY))
        self.assertIn("--action \"Buy it\": these words stand on no link", self.refused("measure", "--url", URL, "--out", self.out, "--action", "Buy it"))
        self.assertFalse(os.path.exists(self.out))

    def test_plain_links_are_listed_ten_at_most(self):
        self.measure(html(self.BODY + "<a href='#x'>Jump</a><a href='/'>Here</a><a class='btn' href='/b'>Buy</a>"))
        self.assertIn("Plain links in the body, not counted: \"Choose the Team plan\" -> /team, \"Read more here\" -> /more. If one of them is the "
                      "page's real call to action, measure again with --action \"its text\" so that its address is tested.", self.text(la.CHECKS_MD))
        self.measure(html("".join(f"<a href='/{n}'>Link {n}</a>" for n in range(12))), "--force")
        self.assertIn("\"Link 9\" -> /9, and 2 more. If", self.text(la.CHECKS_MD))

    def test_naming_an_action_keeps_the_text_and_so_an_edited_audit_file(self):
        self.measure(html(self.BODY))
        mark = self.json(la.AUDIT_FILE)["fingerprint"]
        self.measure(html(self.BODY), "--force", "--action", "Read more here")
        self.assertEqual(self.json(la.AUDIT_FILE)["fingerprint"], mark)


class TestForms(unittest.TestCase):
    def fields(self, inner: str, attrs: str = "") -> list:
        return read(f"<form {attrs}>{inner}</form>")["forms"][0]["fields"]

    def test_every_way_of_labelling(self):
        fields = self.fields("<label for='a'>For</label><input id='a'><label>Around <input></label><input aria-label='Aria'>"
                             "<span id='s'>By id</span><input aria-labelledby='s'><input title='Title'><input placeholder='Place'><input>")
        self.assertEqual([(f["labelled_by"], f["label"]) for f in fields], [
            ("label for", "For"), ("label around", "Around"), ("aria-label", "Aria"), ("aria-labelledby", "By id"), ("title", "Title"),
            ("placeholder", "Place"), ("nothing", "")])

    def test_a_group_of_radio_buttons_is_one_field(self):
        fields = self.fields("<fieldset><legend>Size</legend><label><input type=radio name=s>S</label><label><input type=radio name=s required>L</label>"
                             "</fieldset>")
        self.assertEqual([(f["label"], f["choices"], f["required"]) for f in fields], [("Size", ["S", "L"], True)])

    def test_types_that_are_no_field_are_left_out(self):
        fields = self.fields("<input type=hidden name=h><input type=submit><input type=reset><input type=image><select name=c></select><textarea name=m></textarea>")
        self.assertEqual([f["type"] for f in fields], ["select", "textarea"])

    def test_search_forms(self):
        for inner, attrs, search in (("<input name=q>", "", True), ("<input type=search name=x>", "", True), ("<input name=a><input name=b>", "role=search", True),
                                     ("<input name=q><input name=email>", "", False), ("<input name=email>", "", False)):
            with self.subTest(inner=inner):
                self.assertEqual(read(f"<form {attrs}>{inner}</form>")["forms"][0]["search"], search)

    def test_purpose_by_autocomplete_then_type_then_words(self):
        for inner, purpose in (("autocomplete='tel' type='email'", "phone"), ("autocomplete='work email'", "email"), ("autocomplete='off' name='email'", "email"),
                               ("type='email' name='phone'", "email"), ("type='number' name='phone'", "number"), ("name='mobile'", "phone"),
                               ("name='firstName'", "name"), ("name='x1' id='zip'", "address"), ("name='x' aria-label='Company name'", "company"),
                               ("name='x' placeholder='Your question'", "message"), ("type='password'", "password"),
                               ("type='checkbox' name='newsletter'", "consent"), ("type='checkbox' name='gift'", "checkbox"), ("name='shoe'", "other")):
            with self.subTest(inner=inner):
                self.assertEqual(self.fields(f"<input {inner}>")[0]["purpose"], purpose)

    def test_required_button_text_and_where_it_sends(self):
        page = read("<form action='https://forms.example/x' method='POST'><input name=a required><input name=b aria-required='true'><input name=c>"
                    "<button type=button>Help</button><button>Book a demo</button></form><form action='/in'></form><form></form>")
        first = page["forms"][0]
        self.assertEqual([f["required"] for f in first["fields"]], [True, True, False])
        self.assertEqual((first["submit_text"], first["method"]), ("Book a demo", "post"))
        self.assertEqual([f["sends_to"] for f in page["forms"]], ["forms.example", "same site", "this page"])

    def test_loose_fields_and_a_field_tied_to_a_form_by_its_id(self):
        page = read("<form id='f'></form><input name='tied' form='f'><input name='loose'>")
        self.assertEqual([f["name"] for f in page["forms"][0]["fields"]], ["tied"])
        self.assertEqual([f["name"] for f in page["loose_fields"]], ["loose"])

    def test_frames_keep_their_host(self):
        self.assertEqual(read("<iframe src='https://www.forms.example/embed'></iframe>")["frames"][0]["host"], "forms.example")


class TestProof(unittest.TestCase):
    def proof(self, body: str, head: str = "") -> dict:
        return read(body, head)["proof"]

    def test_quotations_of_every_kind_with_who_said_it(self):
        quotes = self.proof("<blockquote>Good tool.<cite>Ops lead, Oakline</cite></blockquote><q>Short one</q>"
                            "<div class='testimonial-card'>It saved our team hours every single week</div>"
                            "<figure>Fine work<figcaption>Harbor Paper</figcaption></figure>"
                            "<p>They said \u201cwe plan every truck in half the time\u201d last year.</p>")["quotes"]
        self.assertEqual([(q["how"], q["who"]) for q in quotes], [
            ("blockquote", "Ops lead, Oakline"), ("q", ""), ("class", ""), ("figure", "Harbor Paper"), ("quotation marks", "")])

    def test_a_short_text_in_quotation_marks_is_no_quotation(self):
        self.assertEqual(self.proof("<p>We call it \"the big board\" here.</p>")["quotes"], [])

    def test_a_card_around_a_quotation_is_counted_once(self):
        quotes = self.proof("<div class='review'><blockquote>It works well for us every day</blockquote><cite>Harbor Paper</cite></div>")["quotes"]
        self.assertEqual([(q["text"], q["who"]) for q in quotes], [("It works well for us every day", "Harbor Paper")])

    def test_kinds_of_figures(self):
        for text, expected in (("Cut waste by 18%", ["percent"]), ("Cut waste by 18 percent", ["percent"]), ("Get 3x more", ["multiple"]),
                               ("Get 2.5\u00d7 more", ["multiple"]), ("From $29 a month", ["money"]), ("Only 29 EUR today", ["money"]),
                               ("Rated 4.8/5", ["rating"]), ("Rated 4.8 out of 5", ["rating"]), ("A 5 stars service", ["rating"]),
                               ("Used by 1,200 teams", ["count"]), ("Over 10k users", ["count"])):
            with self.subTest(text=text):
                self.assertEqual(la.figure_kinds(text), expected)

    def test_what_is_no_figure(self):
        for text in ("Founded in 2019 by two friends", "Call +1 555 010 0199 today", "\u00a9 2026 Tidewater, 500 trucks", "Pick 3 plans", "No figure"):
            with self.subTest(text=text):
                self.assertEqual(la.figure_kinds(text), [])

    def test_customers_by_logo_by_block_and_under_a_heading(self):
        customers = self.proof("<img src='/a.png' alt='Oakline logo'><img src='/logo-harbor.svg' alt='Harbor Paper'>"
                               "<div class='clients'><img src='/c.png' alt='Copper Kettle'></div><img src='/x.png' alt='A truck'>"
                               "<h2>Trusted by</h2><ul><li>Fernhill</li></ul><form><label>Name<input></label></form><h2>Prices</h2><p>Not a customer</p>")["customers"]
        self.assertEqual([c["name"] for c in customers], ["Oakline", "Harbor Paper", "Copper Kettle", "Fernhill"])

    def test_ratings_in_structured_data_at_any_depth(self):
        data = {"@graph": [{"@type": "Product", "aggregateRating": {"@type": "AggregateRating", "ratingValue": "4.7", "reviewCount": 31},
                            "review": [{"@type": "Review"}, {"@type": "Review"}]}]}
        ratings = self.proof("<script type='application/ld+json'>" + json.dumps(data) + "</script><script type='application/ld+json'>{bad</script>")["ratings"]
        self.assertEqual(ratings, {"aggregate": [{"value": "4.7", "count": 31}], "reviews": 2})

    def test_reassurance_and_prices(self):
        proof = self.proof("<p>Cancel any time. You pay $20 a month. Trucks are big.</p>")
        self.assertEqual([r["term"] for r in proof["reassurance"]], ["cancel"])
        self.assertEqual([p["text"] for p in proof["prices"]], ["You pay $20 a month."])


class TestWords(unittest.TestCase):
    def test_figures(self):
        self.assertEqual(la.figures_of("20% off 20 trucks, 1,200 teams, 15 percent, 4.50 and 3.0"), {"20%", "20", "1200", "15%", "4.5", "3"})

    def test_content_words_fold_s_and_leave_out_stop_words(self):
        self.assertEqual(la.content_words("The best pallets for the buyer's glass, and pallet", la.STOP_WORDS), ["best", "pallet", "buyer", "glass"])

    def test_quotes_are_compared_without_regard_to_case_space_marks_and_dashes(self):
        self.assertTrue(la.stands_in("It's \"ON\"  time - always", "Yes: it\u2019s \u201con\u201d time \u2013 always."))
        self.assertTrue(la.stands_in("plan every truck.", "plan every truck ."))
        self.assertFalse(la.stands_in("art", "Start here"))

    def test_generic_words_ignore_an_arrow(self):
        self.assertTrue(la.says_nothing("Learn more \u2192", {"terms": la.word_lists()}))
        self.assertFalse(la.says_nothing("Start free trial", {"terms": la.word_lists()}))


class TestInputs(Folder):
    def test_terms_add_to_the_four_lists(self):
        terms = self.file("terms.txt", "# Danish\nbutton: L\u00e6s mere\nproof: Vores kunder\ntrust: opsig n\u00e5r du vil\nstop: og\n")
        checks = self.checks(html("<h1>Lager og vogn</h1><a class=btn href=/x>L\u00e6s mere</a><h2>Vores kunder</h2><p>Oakline</p><p>Opsig n\u00e5r du vil</p>"),
                             "--terms", terms, "--promise", "og lager")
        self.assertEqual(checks["A4"]["state"], "fail")
        self.assertIn("Oakline", checks["J7"]["items"][0])
        self.assertIn("1 candidate", checks["J11"]["value"])
        self.assertIn("found lager; missing none", checks["M4"]["value"])

    def test_a_bad_line_of_terms_is_named(self):
        self.assertIn("line 1", self.refused("measure", "--url", URL, "--out", self.out, "--terms", self.file("t.txt", "colour: red\n")))

    def test_promises_from_a_file_with_kinds_and_a_page(self):
        path = self.file("p.txt", "ad: Plan trucks => https://www.example.com/\n\nPlain line\n")
        self.measure(DEMO, "--promise", path, "keyword: pallet planning")
        self.assertEqual(self.json(la.CHECKS_FILE)["inputs"]["promises"], [
            {"kind": "ad", "text": "Plan trucks", "url": URL}, {"kind": "promise", "text": "Plain line", "url": None},
            {"kind": "keyword", "text": "pallet planning", "url": None}])

    def test_problems_with_the_input_are_refused(self):
        six = [arg for n in range(6) for arg in ("--url", f"https://www.example.com/{n}")]
        for args, words in ((six, "5 at most"), (["--url", URL, "--url", "www.example.com"], "given twice"),
                            (["--url", URL, "--promise", "ad: x => https://other.example/"], "not one of the --url pages"),
                            (["--url", URL, "--promise"] + ["x"] * 11, "10 is the most"), (["--url", URL, "--today", "soon"], "not a date"),
                            (["--url", URL, "--html", "https://other.example/=x"], "must be one of the --url pages"),
                            (["--url", URL, "--html", URL + "=" + os.path.join(self.dir, "none.html")], "there is no file"),
                            (["--url", URL, "--no-fetch"], "needs its HTML from a file"), (["--url", URL, "--facts", os.path.join(self.dir, "none")], "Could not read")):
            with self.subTest(words=words):
                self.assertIn(words, self.refused("measure", "--out", self.out, *args))
        self.assertEqual(self.sent, [])


# ---------------------------------------------------------------------------
# 6: the checks
# ---------------------------------------------------------------------------

class TestChecks(Folder):
    def test_every_check_has_a_record_with_every_field(self):
        checks = self.checks(DEMO)
        self.assertEqual(list(checks), [c.id for c in la.CHECKS])
        for check in checks.values():
            self.assertEqual(set(check), {"id", "group", "title", "state", "certainty", "value", "items", "rule", "basis", "source", "weight", "where"})
            self.assertTrue(check["value"], check["id"])

    def test_R1_a_page_that_does_not_answer(self):
        other = URL + "b"
        self.web[URL] = answer(TRIAL)
        for bad, words in ((answer(status=500), "it answered 500"), (Response(url="", error="timed out"), "timed out"),
                           (answer("x", kind="application/pdf"), "not HTML")):
            with self.subTest(words=words):
                self.web[other] = bad
                code, _, err = self.main("measure", "--url", URL, "--url", other, "--out", self.out, "--force")
                self.assertEqual(code, 0, err)
                first, second = ({c["id"]: c for c in p["checks"]} for p in self.json(la.CHECKS_FILE)["pages"])
                self.assertEqual((first["R1"]["state"], second["R1"]["state"]), ("pass", "fail"))
                self.assertIn(words, second["R1"]["value"])
                self.assertEqual({c["state"] for name, c in second.items() if name != "R1"}, {"not_checked"})

    def test_R2_https(self):
        self.assertEqual(self.checks(DEMO)["R2"]["state"], "pass")
        self.web["http://www.example.com/"] = answer(DEMO)
        self.assertEqual(self.checks(redirect("http://www.example.com/"))["R2"]["state"], "fail")

    def test_R2_and_F6_on_an_address_before_it_goes_live(self):
        for host in ("localhost:8080", "127.0.0.1:8797", "[::1]:3000", "10.1.2.3", "192.168.0.7", "172.16.0.1", "shop.localhost"):
            with self.subTest(host=host):
                self.assertTrue(la.is_local(f"http://{host}/"))
        for host in ("www.example.com", "8.8.8.8", "localhost.example.com"):
            self.assertFalse(la.is_local(f"http://{host}/"), host)
        self.web["http://127.0.0.1:8797/"] = answer(DEMO)
        code, _, err = self.main("measure", "--url", "http://127.0.0.1:8797/", "--out", self.out)
        self.assertEqual(code, 0, err)
        checks = {c["id"]: c for c in self.json(la.CHECKS_FILE)["pages"][0]["checks"]}
        self.assertEqual((checks["R2"]["state"], checks["R2"]["value"]), ("na", "a local or private address, where https is not judged"))
        self.assertEqual((checks["F6"]["state"], checks["F6"]["value"]), ("na", "the page itself is not on https, see R2"))

    def test_F6_is_not_passed_on_a_public_http_page(self):
        self.web["http://www.example.com/"] = answer(DEMO)
        checks = self.checks(redirect("http://www.example.com/"))
        self.assertEqual((checks["R2"]["state"], checks["F6"]["state"]), ("fail", "na"))

    def test_R3_and_R4_redirects(self):
        checks = self.checks(DEMO)
        self.assertEqual((checks["R3"]["state"], checks["R4"]["state"]), ("na", "pass"))
        self.web["https://example.com/a"] = answer(DEMO)
        checks = self.checks(redirect("https://example.com/a"))
        self.assertEqual((checks["R3"]["state"], checks["R4"]["state"]), ("pass", "info"))
        self.web["https://other.example/"] = answer(DEMO)
        self.web["https://example.com/a"] = redirect("https://other.example/")
        checks = self.checks(redirect("https://example.com/a"))
        self.assertEqual((checks["R3"]["state"], checks["R4"]["state"]), ("fail", "fail"))

    def test_R4_names_a_meta_refresh(self):
        self.assertIn("/next", self.checks(html("x", "<meta http-equiv='refresh' content='3; url=/next'>"))["R4"]["value"])

    def test_R4_names_a_page_that_reloads_itself(self):
        for content in ("900;url=/", "900", "900; url=https://www.example.com/#top"):
            with self.subTest(content=content):
                check = self.checks(html("x", f"<meta http-equiv='refresh' content='{content}'>"))["R4"]
                self.assertEqual((check["state"], check["value"]), ("pass", "no redirect. The page reloads itself after 900 seconds"))

    def test_R5_adsbot(self):
        for rules, state in (("User-agent: *\nDisallow: /\n", "pass"), ("User-agent: AdsBot-Google\nDisallow: /\n", "fail"),
                             ("User-agent: AdsBot-Google-Mobile\nDisallow: /\n", "fail"), ("User-agent: AdsBot-Google\nDisallow: /other\n", "pass")):
            with self.subTest(rules=rules):
                self.web[URL + "robots.txt"] = answer(rules, kind="text/plain")
                self.assertEqual(self.checks(DEMO, "--ignore-robots")["R5"]["state"], state)
        self.web[URL + "robots.txt"] = answer(status=503)
        self.assertEqual(self.checks(DEMO, "--ignore-robots")["R5"]["state"], "not_checked")

    def test_R6_too_little_text(self):
        check = self.checks(html("<p>Loading</p>"))["R6"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("1 word", check["value"])
        self.assertIn("--html", check["value"])
        self.assertEqual(self.state("R6", f"<p>{FILLER * 7}</p>"), "pass")

    def test_R6_wants_more_words_from_a_page_a_script_builds(self):
        body = f"<div id='__next'><p>{FILLER * 8}</p></div><script id='__NEXT_DATA__' type='application/json'>{{}}</script>"
        checks = self.checks(html(body))
        hints = self.json(la.PAGES_FILE)["pages"][0]["head"]["js_app_hints"]
        self.assertEqual(checks["R6"]["state"], "fail" if hints else "pass")
        self.assertTrue(hints)

    def test_R6_with_a_copy_is_about_what_the_server_sends(self):
        empty, copy = html("<div id='app'>Loading</div>"), self.file("copy.html", DEMO)
        check = self.checks(empty, "--html", f"{URL}={copy}")["R6"]
        self.assertEqual(check["state"], "fail")
        self.assertRegex(check["value"], r"^the server sends 1 word.*, the copy you gave holds 110: a script builds the page$")
        self.assertNotIn("--html", check["value"])
        self.assertNotIn("words read. Look at", self.text(la.CHECKS_MD), "the other checks read the copy, which holds enough")
        self.assertEqual(self.checks(DEMO, "--html", f"{URL}={copy}")["R6"]["state"], "pass")
        poor = self.checks(empty, "--html", f"{URL}={self.file('poor.html', empty)}")["R6"]["value"]
        self.assertNotIn("a script builds the page", poor, "a copy with no more text shows no such thing")
        self.assertIn("only 1 word was read", self.text(la.CHECKS_MD))

    def test_R6_without_a_request_is_not_checked(self):
        check = self.checks(None, "--no-fetch", "--html", f"{URL}={self.file('copy.html', DEMO)}")["R6"]
        self.assertEqual((check["state"], check["value"]), ("not_checked", "no request was sent (--no-fetch). The copy you gave holds 110 words"))

    def test_R7_viewport(self):
        self.assertEqual(self.state("R7", "x"), "fail")
        self.assertEqual(self.checks(DEMO)["R7"]["state"], "pass")

    def test_R8_assets(self):
        self.assertEqual(self.checks(DEMO)["R8"]["state"], "pass")
        self.web[URL + "hero.jpg"] = answer(status=404)
        check = self.checks(DEMO)["R8"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("hero.jpg (404)", check["value"])
        self.web[URL + "hero.jpg"] = Response(url="", error="timed out")
        self.assertIn("timed out", self.checks(DEMO)["R8"]["value"])
        self.assertEqual(self.checks(DEMO, "--no-assets")["R8"]["state"], "not_checked")
        self.assertEqual(self.state("R8", "x"), "na")

    def test_R9_http_on_an_https_page(self):
        self.assertEqual(self.state("R9", "<img src='http://www.example.com/a.png'>"), "fail")
        self.assertEqual(self.state("R9", "<img src='/a.png'>"), "pass")

    def test_R10_places_on_the_page(self):
        check = self.checks(html("<a href='#gone'>Plans</a><a href='#'>Top</a><a href='#top'>Up</a>"))["R10"]
        self.assertEqual((check["state"], check["items"]), ("fail", ["#gone (\"Plans\")"]))
        self.assertEqual(self.state("R10", "<a href='#here'>A</a><a href='/#old'>B</a><p id='here'>x</p><a name='old'></a>"), "pass")

    def test_R11_is_a_fact(self):
        self.assertEqual(self.checks(DEMO)["R11"]["value"], "open")
        self.assertIn("noindex", self.checks(answer(DEMO, x_robots_tag="noindex"))["R11"]["value"])
        self.assertIn("noindex", self.checks(html("x", "<meta name=robots content=noindex>"))["R11"]["value"])
        self.web[URL + "robots.txt"] = answer("User-agent: Googlebot\nDisallow: /\n", kind="text/plain")
        check = self.checks(DEMO)["R11"]
        self.assertEqual(check["state"], "info")
        self.assertIn("blocked for Googlebot by robots.txt", check["value"])

    def test_M1_and_M2_heading_and_title(self):
        checks = self.checks(html("<h1>A</h1><h1>B</h1>"))
        self.assertEqual((checks["M1"]["state"], checks["M2"]["state"]), ("info", "fail"))
        self.assertEqual(self.state("M1", "<h2>x</h2>"), "fail")
        checks = self.checks(DEMO)
        self.assertEqual((checks["M1"]["state"], checks["M2"]["state"]), ("pass", "pass"))

    def test_M3_figures_of_the_promise(self):
        self.assertEqual(self.checks(DEMO)["M3"]["state"], "not_checked")
        self.assertEqual(self.checks(DEMO, "--promise", "ad: plan trucks")["M3"]["state"], "na")
        self.assertEqual(self.checks(DEMO, "--promise", "ad: 18 percent less empty space")["M3"]["state"], "pass")
        check = self.checks(DEMO, "--promise", "ad: Save 18 hours")["M3"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("18 (\"Save 18 hours\")", check["value"])

    def test_M4_words_of_the_promise(self):
        self.assertEqual(self.checks(DEMO)["M4"]["state"], "not_checked")
        self.assertEqual(self.checks(DEMO, "--promise", "keyword: plan full trucks")["M4"]["state"], "pass")
        self.assertEqual(self.checks(DEMO, "--promise", "robot trucks")["M4"]["state"], "pass", "half of the words is enough")
        check = self.checks(DEMO, "--promise", "robot arm trucks")["M4"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("found truck; missing robot, arm", check["value"])
        self.assertEqual(self.checks(DEMO, "--promise", "the and of")["M4"]["state"], "na")

    def test_A1_and_A2_a_button_and_where_it_stands(self):
        checks = self.checks(html("<p>x</p><a href='/x'>Plain link</a>"))
        self.assertEqual((checks["A1"]["state"], checks["A2"]["state"], checks["A4"]["state"], checks["A5"]["state"]), ("fail", "na", "na", "na"))
        late = f"<p>{'word ' * 101}</p><button>Book a call</button>"
        check = self.checks(html(late))["A2"]
        self.assertEqual((check["state"], check["where"], check["certainty"]), ("fail", 101, "estimate"))
        self.assertEqual(self.state("A2", late.replace("word " * 101, "word " * 100)), "pass")
        self.assertEqual(self.state("A1", late), "pass")

    def test_A3_targets(self):
        self.assertEqual(self.checks(DEMO)["A3"]["state"], "pass")
        self.web[URL + "demo"] = redirect("/book", 302)
        self.assertEqual(self.checks(DEMO)["A3"]["state"], "pass")
        self.web[URL + "demo"] = answer(status=404)
        check = self.checks(DEMO)["A3"]
        self.assertEqual((check["state"], check["weight"]), ("fail", "blocker"))
        self.assertIn("\"Learn more\" -> /demo (404)", check["value"])
        self.assertEqual(self.checks(DEMO, "--no-targets")["A3"]["state"], "not_checked")
        self.assertEqual(self.state("A3", "<button>Chat</button>"), "na")

    def test_A4_words_of_buttons(self):
        check = self.checks(html("<button>Submit</button><button></button><button>Book a call</button>"))["A4"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("2 of 3 buttons", check["value"])
        self.assertEqual(self.state("A4", "<button>Book a call</button>"), "pass")

    def test_A5_a_long_page(self):
        button, half = "<button>Book a call</button>", f"<p>{'word ' * 400}</p>"
        self.assertEqual(self.state("A5", button + half), "na")
        self.assertEqual(self.state("A5", button + half + half), "fail")
        self.assertEqual(self.state("A5", button + half + half + button), "pass")

    def test_A6_and_A7_are_facts(self):
        checks = self.checks(DEMO)
        self.assertEqual((checks["A6"]["state"], checks["A7"]["state"]), ("info", "info"))
        self.assertIn("2 different actions", checks["A6"]["value"])
        self.assertIn("2 menu links that lead away, 1 link to other hosts on the page, 1 of them to social", checks["A7"]["value"])

    def test_form_checks_fail(self):
        checks = self.checks(html(
            "<form action='http://www.example.com/f'><input name=email type=text placeholder=Email><input name=phone autocomplete=off>"
            "<label>Repeat email<input name=email2 type=email></label><button>Send</button></form>"))
        for name in ("F1", "F2", "F3", "F4", "F5", "F6"):
            self.assertEqual(checks[name]["state"], "fail", name)
        self.assertIn("Email (placeholder only)", checks["F1"]["value"])
        self.assertIn("phone (nothing)", checks["F1"]["value"])
        self.assertIn("phone (autocomplete is off)", checks["F3"]["value"])
        self.assertEqual(checks["F6"]["weight"], "blocker")

    def test_form_checks_pass(self):
        checks = self.checks(html("<form action='/f'><label>Email<input type=email name=email autocomplete=email></label>"
                                  "<label>Phone<input type=tel name=phone autocomplete=tel></label><button>Book my demo</button></form>"))
        self.assertEqual([checks[name]["state"] for name in la.FORM_IDS], ["pass"] * 6)
        self.assertEqual(checks["F0"]["state"], "info")

    def test_F3_off_on_the_form_counts(self):
        check = self.checks(html("<form autocomplete=off><input name=email type=email autocomplete=email></form>"))["F3"]
        self.assertIn("off on the form", check["value"])

    def test_form_checks_without_a_form_name_what_was_seen(self):
        checks = self.checks(html("<iframe src='https://forms.example/a'></iframe><input name=loose><form role=search><input name=q></form>"))
        for name in la.FORM_IDS + ("J10",):
            self.assertEqual(checks[name]["state"], "na", name)
        self.assertIn("forms.example", checks["F1"]["value"])
        self.assertIn("1 field outside any form", checks["F1"]["value"])

    def test_S1_the_first_byte(self):
        for ms, state in ((800, "pass"), (801, "info"), (1800, "info"), (1801, "fail")):
            with self.subTest(ms=ms):
                self.assertEqual(self.checks(answer(DEMO, ttfb=ms))["S1"]["state"], state)

    def test_S2_the_first_picture_passes_over_icons(self):
        self.assertEqual(self.checks(DEMO)["S2"]["state"], "fail")
        self.assertEqual(self.state("S2", "<img src='/i.png' width=24 loading=lazy><img src='/a.png'>"), "pass")
        self.assertEqual(self.state("S2", "x"), "na")

    def test_S3_sizes_of_pictures(self):
        self.assertEqual(self.state("S3", "<img src=/a.png width=9 height=9><img src=/b.png style='aspect-ratio:1'><img src=/c.png style='width:1px;height:2px'>"),
                         "pass")
        self.assertEqual(self.state("S3", "<img src=/a.png width=9>"), "fail")
        self.assertEqual(self.state("S3", "<img src=/a.png style='max-width:9px;height:2px'>"), "fail")
        self.assertEqual(self.state("S3", "x"), "na")

    def test_S4_scripts_in_the_head(self):
        self.assertEqual(self.checks(DEMO)["S4"]["state"], "fail")
        good = "<script src=/a.js async></script><script src=/b.js defer></script><script src=/c.js type=module></script><script>x</script>"
        self.assertEqual(self.state("S4", "<script src=/d.js></script>", head=good), "pass")

    def test_S5_and_S6_sizes(self):
        self.web[("HEAD", URL + "hero.jpg")] = answer(kind="image/jpeg", content_length="300001")
        checks = self.checks(DEMO)
        self.assertEqual((checks["S5"]["state"], checks["S6"]["state"]), ("fail", "info"))
        self.assertIn("pictures 300 KB", checks["S6"]["value"])
        self.assertIn("Size unknown for 1 file", checks["S6"]["value"])
        self.web[("HEAD", URL + "hero.jpg")] = answer(kind="image/jpeg", content_length="300000")
        self.assertEqual(self.checks(DEMO)["S5"]["state"], "pass")
        del self.web[("HEAD", URL + "hero.jpg")]
        self.assertEqual(self.checks(DEMO)["S5"]["state"], "not_checked")
        self.assertEqual(self.checks(DEMO, "--no-assets")["S5"]["state"], "not_checked")
        self.assertEqual(self.state("S5", "x"), "na")

    def test_judged_checks_carry_their_evidence(self):
        checks = self.checks(DEMO, "--offer", "Truck planning", "--audience", "Warehouse teams", "--goal", "books a demo")
        self.assertIn("Truck planning", checks["J1"]["value"])
        self.assertIn("Warehouse teams", checks["J2"]["value"])
        self.assertIn("books a demo", checks["J5"]["value"])
        self.assertEqual(checks["J4"]["state"], "na")
        self.assertEqual({checks[name]["state"] for name in la.JUDGED_IDS if name != "J4"} | {checks["P2"]["state"]}, {"judge"})
        self.assertEqual(len(checks["J10"]["items"]), 3)

    def test_failed_checks_are_ordered_by_weight_then_place(self):
        self.web[URL + "demo"] = answer(status=404)
        order = [c["id"] for c in la.failed(list(self.checks(DEMO).values()))]
        self.assertEqual(order[0], "A3")
        weights = [next(c.weight for c in la.CHECKS if c.id == name) for name in order]
        self.assertEqual(weights, sorted(weights, key=la.WEIGHTS.index))
        self.assertLess(order.index("A4"), order.index("F1"))


# ---------------------------------------------------------------------------
# 7 and 8: requests and speed
# ---------------------------------------------------------------------------

class TestRequests(Folder):
    def test_hops_are_kept(self):
        self.web[URL + "b"] = answer(DEMO)
        self.measure(redirect("/b", 302))
        page = self.json(la.PAGES_FILE)["pages"][0]
        self.assertEqual(page["hops"], [{"url": URL, "status": 302, "location": URL + "b"}])
        self.assertEqual(page["final_url"], URL + "b")

    def test_a_hop_limit_and_a_circle(self):
        self.web[URL] = redirect("/1")
        for n in range(1, 8):
            self.web[f"{URL}{n}"] = redirect(f"/{n + 1}")
        self.assertIn("more than 5 redirects", self.refused("measure", "--url", URL, "--out", self.out))
        self.assertEqual(sum("robots" not in url for _, url in self.sent), 6)
        self.web[URL + "1"] = redirect("/")
        self.assertIn("in a circle", self.refused("measure", "--url", URL, "--out", self.out))
        self.assertFalse(os.path.exists(self.out))

    def test_robots_txt_shuts_the_tool_out_until_the_owner_says_so(self):
        self.web[URL + "robots.txt"] = answer("User-agent: *\nDisallow: /\n", kind="text/plain")
        self.web[URL] = answer(DEMO)
        self.assertIn("--ignore-robots", self.refused("measure", "--url", URL, "--out", self.out))
        self.assertNotIn(("GET", URL), self.sent)
        self.measure(DEMO, "--ignore-robots")

    def test_ignore_robots_is_for_the_named_hosts_only(self):
        self.web["https://other.example/robots.txt"] = answer("User-agent: *\nDisallow: /\n", kind="text/plain")
        checks = self.checks(html("<a class=btn href='https://other.example/x'>Book a call</a>"), "--ignore-robots")
        self.assertNotIn(("HEAD", "https://other.example/x"), self.sent)
        self.assertEqual(checks["A3"]["state"], "not_checked")

    def test_read_this_first_groups_what_differs_only_in_the_page(self):
        """Point 12."""
        self.web[URL + "robots.txt"] = answer("User-agent: *\nDisallow: /private/\n", kind="text/plain")
        names = ["", "a", "b", "c", "private/offer", "gone"]
        self.web.update({URL + n: answer(DEMO) for n in names[:4]})
        self.web[URL + "gone"] = answer(status=404)
        with mock.patch.object(la, "MAX_PAGES", 6):
            code, _, err = self.main("measure", *(a for n in names for a in ("--url", URL + n)), "--out", self.out)
        self.assertEqual(code, 0, err)
        lines = self.json(la.CHECKS_FILE)["read_first"]
        self.assertIn("Pages 1 to 4, not checked: R12, A8: only a look at phone size shows it.", lines)
        self.assertEqual(len([line for line in lines if line.startswith("Pages 1 to 4")]), 4)
        self.assertFalse([line for line in lines if line.startswith(("Page 1", "Page 2", "Page 3", "Page 4"))])
        blocked = next(line for line in lines if line.startswith("Page 5"))
        self.assertEqual(blocked.count("/private/offer"), 1)
        self.assertIn(f"Page 6 was not read: it answered 404. {URL}gone", lines)

    def test_lists_of_pages(self):
        for numbers, words in (([2], "Page 2"), ([1, 2], "Pages 1 and 2"), ([1, 2, 3], "Pages 1 to 3"), ([1, 3, 5], "Pages 1, 3 and 5"),
                               ([1, 2, 3, 5], "Pages 1 to 3 and 5")):
            self.assertEqual(la.page_list(numbers), words)

    def test_a_blocked_page_beside_a_read_one_is_not_checked(self):
        self.web[URL + "robots.txt"] = answer("User-agent: *\nDisallow: /shut\n", kind="text/plain")
        self.web[URL] = answer(DEMO)
        code, printed, _ = self.main("measure", "--url", URL, "--url", URL + "shut", "--out", self.out)
        self.assertEqual(code, 0)
        self.assertIn("--ignore-robots", printed)
        self.assertEqual({c["state"] for c in self.json(la.CHECKS_FILE)["pages"][1]["checks"]}, {"not_checked"})

    def test_limits_for_files_and_targets(self):
        body = "".join(f"<img src='/i{n}.png'><a class=btn href='/t{n}'>Go to {n}</a>" for n in range(12))
        checks = self.checks(html(body), "--max-assets", 3)
        self.assertEqual(sum("/i" in url for method, url in self.sent if method == "HEAD"), 3)
        self.assertEqual(sum("/t" in url for method, url in self.sent if method == "HEAD"), 10)
        self.assertIn("9 files not asked for", checks["R8"]["value"])
        self.assertIn("2 addresses not asked for", checks["A3"]["value"])

    def test_a_short_get_where_head_is_not_answered(self):
        self.web[("HEAD", URL + "demo")] = answer(status=405)
        self.assertEqual(self.checks(DEMO)["A3"]["state"], "pass")
        self.assertIn(("GET", URL + "demo"), self.sent)

    def test_never_a_request_to_the_action_of_a_form(self):
        self.measure(DEMO)
        self.assertFalse([url for _, url in self.sent if "/lead" in url])
        self.assertEqual({method for method, _ in self.sent}, {"GET", "HEAD"})
        self.assertNotIn("cookie", "".join(self.agents).lower())

    def test_leaving_out_files_and_targets_sends_no_head(self):
        self.measure(DEMO, "--no-assets", "--no-targets")
        self.assertEqual({method for method, _ in self.sent}, {"GET"})

    def test_no_fetch_reads_a_saved_page(self):
        path = self.file("page=1.html", DEMO)
        checks = self.checks(None, "--no-fetch", "--html", f"{URL}={path}")
        self.assertEqual(self.sent, [])
        self.assertEqual({checks[name]["state"] for name in ("R1", "R2", "R3", "R4", "R5", "R8", "A3", "S1", "S5")}, {"not_checked"})
        self.assertEqual(checks["M1"]["state"], "pass")
        self.assertIn("the file page=1.html", self.text("page-1.md"))
        self.assertNotIn(self.dir, self.text("page-1.md"))

    def test_a_saved_page_is_read_and_the_address_still_fetched(self):
        checks = self.checks(html("<p>Loading</p>"), "--html", f"{URL}={self.file('p.html', DEMO)}")
        self.assertEqual(checks["R1"]["state"], "pass")
        self.assertIn("future of freight", checks["M1"]["value"])

    def test_the_delay_goes_before_every_request_but_the_first(self):
        self.measure(DEMO, "--delay", "0.25")
        self.assertEqual(self.slept, [0.25] * (len(self.sent) - 1))
        self.assertEqual(self.json(la.PAGES_FILE)["meta"]["requests"], len(self.sent))

    def test_the_number_of_requests_is_said_first(self):
        """Point 11: what is known before, and what was done after."""
        printed = self.measure(DEMO)
        self.assertTrue(printed.startswith("1 page. Asked for once: each page, each of its files (60 at most), each address a button leads to (10 at most)"))
        self.assertNotIn("At most", printed)
        self.assertRegex(printed, rf"\n{len(self.sent)} requests made in \d+ seconds?\.\n")
        self.assertNotIn("files", self.measure(DEMO, "--force", "--no-assets", "--no-targets").splitlines()[0])


class TestSpeed(Folder):
    """The fake API answers each call with the next entry of a list."""

    def run_speed(self, answers: list, *args, key: str = KEY) -> dict:
        calls = iter(answers)

        def fetch(url, **more):
            if urlsplit(url).netloc.startswith(("www.example", "example")):
                return Folder.fetch(self, url, **more)
            self.asked.append(parse_qs(urlsplit(url).query))
            return next(calls)
        self.asked: list = []
        self.web[URL] = answer(DEMO)
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"PAGESPEED_API_KEY": key}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = la.main(["measure", "--url", URL, "--out", self.out, "--speed", "--force", *args], fetch=fetch, sleep=self.slept.append, now=lambda: NOW)
        self.printed = out.getvalue() + err.getvalue()
        self.assertEqual(code, 0, self.printed)
        return {c["id"]: c for c in self.json(la.CHECKS_FILE)["pages"][0]["checks"]}

    def test_three_runs_and_the_median_of_each_figure(self):
        checks = self.run_speed([lab(.40, 4000, .3, 900), lab(.60, 2000, .1, 300), lab(.45, 3000, .2, 600)], "--strategy", "mobile")
        self.assertEqual(len(self.asked), 3)
        self.assertEqual(checks["S7"]["value"], "mobile: score 45, LCP 3.0 s, CLS 0.2, blocking time 600 ms (median, 3 of 3 runs answered)")
        self.assertEqual(checks["S7"]["state"], "fail")

    def test_the_bands(self):
        for score, state in ((.49, "fail"), (.50, "info"), (.89, "info"), (.90, "pass")):
            with self.subTest(score=score):
                self.assertEqual(self.run_speed([lab(score)], "--strategy", "mobile", "--speed-runs", "1")["S7"]["state"], state)

    def test_an_even_number_of_answers_and_a_run_that_failed(self):
        bad = answer(json.dumps({"error": {"code": 400, "message": "no luck"}}), status=400, kind="application/json")
        checks = self.run_speed([lab(.60), bad, lab(.70)], "--strategy", "mobile")
        self.assertIn("score 65", checks["S7"]["value"])
        self.assertIn("2 of 3 runs answered", checks["S7"]["value"])

    def test_both_strategies(self):
        checks = self.run_speed([lab(.95)] * 3 + [lab(.3)] * 3)
        self.assertEqual(len(self.asked), 6)
        self.assertEqual(checks["S7"]["state"], "fail")

    def test_S8_real_user_figures(self):
        args = ("--strategy", "mobile", "--speed-runs", "1")
        self.assertEqual(self.run_speed([lab(.9)], *args)["S8"]["state"], "not_checked")
        self.assertEqual(self.run_speed([lab(.9, field="FAST")], *args)["S8"]["state"], "pass")
        check = self.run_speed([lab(.9, field="AVERAGE")], *args)["S8"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("LCP 3100 ms (AVERAGE, mobile)", check["value"])

    def test_the_key_is_in_no_output(self):
        self.run_speed([lab(.9)], "--strategy", "mobile", "--speed-runs", "1")
        self.assertNotIn(KEY, self.printed)
        for name in os.listdir(self.out):
            self.assertNotIn(KEY, self.text(name))

    def test_no_key_a_key_in_the_command_and_a_private_host(self):
        with mock.patch.dict(os.environ, {"PAGESPEED_API_KEY": ""}):
            self.assertIn("No key in the environment variable PAGESPEED_API_KEY", self.refused("measure", "--url", URL, "--out", self.out, "--speed"))
            message = self.refused("measure", "--url", URL, "--out", self.out, "--speed", "--key-env", KEY)
            self.assertNotIn(KEY, message)
            self.assertIn("Google cannot reach", self.refused("measure", "--url", "http://localhost/", "--out", self.out, "--speed"))
        self.assertEqual(self.sent, [])

    def test_speed_without_requests_is_refused(self):
        self.assertIn("--no-fetch", self.refused("measure", "--url", URL, "--out", self.out, "--speed", "--no-fetch"))


# ---------------------------------------------------------------------------
# 9: the statistics
# ---------------------------------------------------------------------------

class TestStatistics(Folder):
    def test_the_wilson_example_of_the_handbook(self):
        self.assertAlmostEqual(la.wilson(26, 200, 1.645)[0], 0.09577, places=5)

    def test_wilson_stays_between_0_and_1(self):
        self.assertEqual(la.wilson(0, 10)[0], 0.0)
        self.assertAlmostEqual(la.wilson(10, 10)[1], 1.0)
        self.assertLessEqual(la.wilson(10, 10)[1], 1.0)

    def test_the_three_tables_of_the_handbook(self):
        for table, p in (((2, 5, 3, 2), 0.26515), ((1, 6, 4, 1), 0.04419), ((0, 7, 5, 0), 0.00126)):
            self.assertAlmostEqual(la.table_probability(*table), p, places=5)
        self.assertAlmostEqual(la.fisher(2, 5, 3, 2), 0.55808, places=5)

    def test_the_pooled_test_against_the_formula(self):
        p = 78 / 2000
        z = (0.030 - 0.048) / math.sqrt(p * (1 - p) * (2 / 1000))
        got = la.pooled(30, 1000, 48, 1000)
        self.assertAlmostEqual(got[0], z)
        self.assertAlmostEqual(got[0], -2.079, places=3)
        self.assertAlmostEqual(got[1], 0.0376, places=4)

    def test_the_exact_test_below_five_in_a_cell(self):
        for conversions, method in ((4, "exact test"), (5, "pooled test")):
            got = la.compare_rates(la.rate_of("A", 100, conversions), la.rate_of("B", 100, 20))
            self.assertEqual(got["method"], method)
        self.assertEqual(la.compare_rates(la.rate_of("A", 100, 96), la.rate_of("B", 100, 50))["method"], "exact test")

    def test_large_counts_are_quick_and_finite(self):
        self.assertTrue(0 < la.fisher(3, 400_000, 9, 400_000) < 1)

    def test_words_for_each_band(self):
        for p, words in ((0.9, "more often than every second time"), (0.5, "more often than every second time"), (0.125, "about 1 in 8 times"),
                         (0.0376, "about 1 in 27 times"), (0.0009, "less than 1 in 1,000 times")):
            self.assertEqual(la.by_chance(p), words)

    def test_rate_prints_the_range_and_the_comparison(self):
        code, printed, _ = self.main("rate", "--visits", 1000, "--conversions", 30, "--visits-b", 1000, "--conversions-b", 48)
        self.assertEqual(code, 0)
        self.assertIn("A: 30 of 1,000 visits, 3.00%. The range that fits this count (95%): 2.11% to 4.25%.", printed)
        self.assertIn("+1.80 percentage points", printed)
        self.assertIn("about 1 in 27 times", printed)
        self.assertIn("unlikely to be chance alone", printed)
        self.assertIn("not a controlled test", printed)
        _, printed, _ = self.main("rate", "--visits", 1000, "--conversions", 30, "--visits-b", 1000, "--conversions-b", 48, "--split", "random")
        self.assertNotIn("not a controlled test", printed)
        self.assertFalse(os.path.exists(self.out))

    def test_rate_refuses_counts_that_cannot_be(self):
        for args in (("--visits", 0, "--conversions", 0), ("--visits", 5, "--conversions", 6), ("--visits", 5, "--conversions", -1),
                     ("--visits", 5, "--conversions", 1, "--visits-b", 5), ("--visits", 5, "--conversions", 1, "--split", "random"),
                     ("--visits", 5, "--conversions", 1, "--visits-b", 5, "--conversions-b", 9)):
            with self.subTest(args=args):
                self.refused("rate", *args)

    def test_figures_file(self):
        path = self.file("f.csv", "url,label,visits,conversions,split\nwww.example.com,Old,\"1,000\",30,random\nwww.example.com,New,1000,48,random\n")
        self.measure(DEMO, "--figures", path)
        entry = self.json(la.CHECKS_FILE)["inputs"]["figures"][0]
        self.assertEqual(len(entry["rates"]), 2)
        self.assertTrue(entry["comparisons"][0]["random"])
        self.assertIn("## Your figures", self.text(la.CHECKS_MD))

    def test_figures_problems_name_the_line(self):
        head = "url,label,visits,conversions\n"
        for text, words in (("url,label\n", "no column visits, conversions"), (head, "no row"), (head + "https://other.example/,A,5,1\n", "line 2"),
                            (head + f"{URL},A,0,0\n", "above 0"), (head + f"{URL},A,5,6\n", "from 0 to"), (head + f"{URL},A,5.5,1\n", "whole number"),
                            (head + f"{URL},A,5,\n", "blank")):
            with self.subTest(words=words):
                self.assertIn(words, self.refused("measure", "--url", URL, "--out", self.out, "--figures", self.file("f.csv", text)))


# ---------------------------------------------------------------------------
# 10: finalize
# ---------------------------------------------------------------------------

PHONE = look("Welcome to the future of freight\nTidewater Freight helps warehouse teams plan full trucks from one screen.\nLearn more",
             [("Learn more", 420)])
COMPUTER = look(PHONE["first_screen_text"], [("Learn more", 380)], width=1351, height=768)


class Audited(Folder):
    """The page of worked case 1, measured, with an audit file that is accepted."""

    def setUp(self) -> None:
        super().setUp()
        self.measure(DEMO, "--promise", "ad: Plan full trucks from one screen")
        self.audit = self.json(la.AUDIT_FILE)
        self.fill(self.audit["pages"][0])

    def fill(self, page: dict) -> None:
        verdicts = {"J1": ("pass", ["plan full trucks from one screen"]), "J2": ("pass", ["warehouse teams"]), "J3": ("fail", []),
                    "J4": ("pass", ["plan full trucks from one screen"]), "J5": ("pass", ["Learn more"]), "J6": ("fail", ["Learn more"]),
                    "J7": ("pass", ["Oakline Foods"]), "J8": ("pass", ["cut empty truck space by 18%"]), "J9": ("fail", []),
                    "J10": ("pass", []), "J11": ("fail", []), "J12": ("pass", [])}
        for judgment in page["judgments"]:
            verdict, quotes = verdicts[judgment["id"]]
            judgment.update(verdict=verdict, quotes=quotes, why="" if verdict == "pass" else "The page does not say it anywhere.")
            if judgment["id"] == "J10":
                judgment["why"] = "The team calls back to agree on a time."
        page.update(
            kind_of_page="site", main_action="Learn more",
            looks=[{"device": "phone", "look": dict(PHONE), "note": ""}, {"device": "computer", "look": dict(COMPUTER), "note": ""}],
            rewrites=[{"id": "r1", "element": "headline", "current": "Welcome to the future of freight", "answers": ["J3"],
                       "options": ["Send fewer half-empty trucks", "Truck planning for warehouse teams", "Cut empty truck space by 18%, as Oakline Foods did"]},
                      {"id": "r2", "element": "button", "current": "Learn more", "answers": ["J6", "A4"],
                       "options": ["Book a demo", "See a plan for my trucks", "Watch the planning screen"]},
                      {"id": "r3", "element": "form_button", "current": "Submit", "answers": ["F5"],
                       "options": ["Ask for my demo", "Send me demo times", "Book my demo"]}],
            fixes=[{"rank": 1, "what": "Say on both buttons what the visitor gets after the click", "checks": ["A4", "F5", "J6"], "effort": "small", "who": "copy"},
                   {"rank": 2, "what": "Give the email and phone fields a label that stays", "checks": ["F1"], "effort": "small", "who": "developer"},
                   {"rank": 3, "what": "Put the result for the visitor into the headline", "checks": ["J3"], "effort": "small"}],
            left_out=[])

    @property
    def page(self) -> dict:
        return self.audit["pages"][0]

    def finalize(self, *args) -> tuple:
        with open(os.path.join(self.out, la.AUDIT_FILE), "w", encoding="utf-8") as f:
            json.dump(self.audit, f)
        return self.main("finalize", "--out", self.out, *args)

    def accept(self) -> dict:
        code, self.printed, err = self.finalize()
        self.assertEqual(code, 0, err)
        page = self.json(la.SUMMARY_FILE)["pages"][0]
        return {c["id"]: c for c in page["checks"]}

    def refuse(self, *words) -> str:
        code, _, err = self.finalize()
        self.assertEqual(code, 2, "accepted")
        for word in words:
            self.assertIn(word, err)
        self.assertNotIn("Traceback", err)
        self.assertFalse(os.path.exists(os.path.join(self.out, la.SUMMARY_FILE)))
        return err

    def cautions(self) -> str:
        self.accept()
        return "\n".join(self.json(la.SUMMARY_FILE)["pages"][0]["cautions"])

    def judgment(self, name: str) -> dict:
        return next(j for j in self.page["judgments"] if j["id"] == name)


class TestRefusals(Audited):
    def test_a_file_that_is_not_json_or_not_ours_or_of_another_measurement(self):
        for text, words in (("{", "not valid JSON"), ("[]", "not an audit file"), (json.dumps({**self.audit, "fingerprint": "x"}), "another measurement"),
                            (json.dumps({"tool": la.TOOL, "fingerprint": self.audit["fingerprint"]}), "\"pages\" list")):
            with self.subTest(words=words):
                self.assertIn(words, self.refused("finalize", "--out", self.out, "--audit", self.file("a.json", text)))

    def test_finalize_before_measure(self):
        self.assertIn("Run the measure step first", self.refused("finalize", "--out", self.dir))

    def test_pages_missing_twice_and_unknown(self):
        page = self.page
        self.audit["pages"] = []
        self.refuse("page 1: missing")
        self.audit["pages"] = [page, page]
        self.refuse("there twice")
        self.audit["pages"] = [page, {**page, "page": 9}]
        self.refuse("no such page")

    def test_kind_and_main_action(self):
        self.page.update(kind_of_page="other", main_action="")
        self.refuse("kind_of_page is 'other'", "main_action is empty")
        self.page.update(kind_of_page="site", main_action="Buy now")
        self.refuse("\"Buy now\" stands on no link or button")

    def test_looks(self):
        phone = self.page["looks"][0]["look"]
        for looks, words in (([{"device": "watch", "look": phone}], "device is 'watch'"),
                             ([{"device": "phone", "look": phone}] * 2, "there twice"),
                             ([{"device": "phone", "look": {"width": 375}}], "height, first_screen_text, actions, covering missing"),
                             ([{"device": "phone", "look": "not json"}], "missing"),
                             ([{"device": "phone", "look": {**phone, "actions": [{"text": "x"}]}}], "does not have the form"),
                             ([{"device": "phone", "look": {**phone, "scroll_y": 40}}], "scrolled (40 pixels)")):
            with self.subTest(words=words):
                self.page["looks"] = looks
                self.refuse(words)

    def test_a_phone_look_is_refused_by_its_shown_width(self):
        self.page["looks"][0]["look"].update(width=980, scale=0.5)
        self.refuse("its screen is 490 pixels wide, and a phone has 480 at most")
        self.page["looks"][0]["look"].update(width=980, height=2122, scale=0.38, page_width=981)
        self.assertNotIn("pixels wide, and a phone", self.finalize()[2])

    def test_a_computer_look_is_refused_by_its_shown_width(self):
        self.page["looks"][1]["look"].update(width=999, scale=1)
        self.refuse("its screen is 999 pixels wide, and a computer has 1000 at least")
        self.page["looks"][1]["look"].update(width=1351, scale=0.5)
        self.refuse("its screen is 676 pixels wide")

    def test_speed_by_hand(self):
        self.page["speed_by_hand"] = [{"strategy": "watch", "score": 50}, {"strategy": "mobile", "score": 101}, {"strategy": "mobile", "score": 50, "cls": -1}]
        self.refuse("strategy is 'watch'", "score is 101", "cls is -1")

    def test_judgments_missing_twice_unknown(self):
        judgments = self.page["judgments"]
        self.page["judgments"] = judgments[1:] + [judgments[1], {"id": "J99", "verdict": "pass"}]
        self.refuse("J1: missing", "J2: it is there twice", "no question 'J99'")

    def test_verdicts_quotes_and_reasons(self):
        self.judgment("J1").update(verdict="yes")
        self.judgment("J2").update(quotes=[])
        self.judgment("J3").update(why="too short")
        self.judgment("J5").update(quotes=["Words that nobody wrote"])
        self.refuse("J1: verdict is 'yes'", "J2: a pass needs", "J3: fail needs a why", "\"Words that nobody wrote\" does not stand on the page")

    def test_a_pass_for_the_first_screen_needs_a_quote_from_it(self):
        self.judgment("J1").update(quotes=["cut empty truck space by 18%"])
        self.refuse("J1: no quote stands on the first screen")
        self.page["looks"] = []
        self.judgment("J12").update(verdict="not_checked", why="Nobody looked at the page yet.")
        self.assertEqual(self.finalize()[0], 0, "the estimate of the top holds these words")

    def test_J12_needs_a_look(self):
        self.page["looks"] = []
        self.refuse("J12: without a look")

    def test_J12_passes_on_a_look_without_a_quote(self):
        self.assertEqual((self.judgment("J12")["quotes"], self.judgment("J12")["why"]), ([], ""))
        check = self.accept()["J12"]
        self.assertEqual((check["state"], check["value"]), ("pass", "looked at on phone and computer"))

    def test_J10_passes_on_a_reason_without_a_quote(self):
        self.assertEqual(self.accept()["J10"]["value"], "The team calls back to agree on a time.")
        os.remove(os.path.join(self.out, la.SUMMARY_FILE))
        self.judgment("J10").update(why="", quotes=["Work email"])
        self.refuse("J10: a pass needs a why of at least 5 words")

    def test_a_verdict_on_a_question_that_does_not_apply(self):
        self.measure(DEMO, "--force", out=os.path.join(self.dir, "b"))
        self.out = os.path.join(self.dir, "b")
        promised, self.audit = self.audit, self.json(la.AUDIT_FILE)
        self.audit["pages"][0] = promised["pages"][0]
        self.refuse("J4: it does not apply to this page")

    def test_rewrites(self):
        first, second, third = self.page["rewrites"]
        first.update(element="slogan", options=["Send fewer half-empty trucks", "send  FEWER half-empty trucks", "Welcome to the Future of freight"])
        second.update(id="r1", current="Buy now", options=["Learn more", "Save 40% today", ""], answers=[])
        third.update(options=["Submit form [here]", "He said \"this is the best tool we ever had\""], answers=["R1", "Z9"])
        self.refuse("element is 'slogan'", "the same as option 1", "the same as the present words", "the id is there twice", "is not the text of a button",
                    "\"Learn more\" does not say what happens", "the figure 40%", "it is empty", "name at least one failed check", "holds a placeholder",
                    "needs 3 options and has 2", "Never write one yourself", "R1 did not fail", "no check 'Z9'")

    def test_every_element_is_looked_for_in_its_place(self):
        for element, current, words in (("headline", "Trusted by", "is not the h1"), ("subheadline", "Submit", "is not a line of the top"),
                                        ("form_button", "Learn more", "is not the button of a form")):
            with self.subTest(element=element):
                self.page["rewrites"][0].update(element=element, current=current)
                self.refuse(words)

    def test_a_figure_from_the_facts_is_allowed(self):
        self.page["rewrites"][0]["options"][0] = "Plan 412 trucks a day"
        self.refuse("the figure 412")
        facts = self.file("facts.txt", "412 trucks are planned each day\n")
        self.measure(DEMO, "--force", "--promise", "ad: Plan full trucks from one screen", "--facts", facts)
        self.accept()

    def test_a_figure_of_the_ad_or_the_offer_is_allowed_with_a_caution(self):
        self.page["rewrites"][0]["options"][0] = "Save 20% on truck planning for 90 days"
        self.refuse("the figure 20%, 90")
        self.measure(DEMO, "--force", "--promise", "email: Save 20% and plan full trucks from one screen", "--offer", "Truck planning, free for 90 days")
        self.page["fixes"][2]["checks"].append("M3")
        cautions = self.cautions()
        self.assertIn("r1: the figure 20% comes from the email or the offer, not from the page or the facts. Ask the user whether it still stands", cautions)
        self.assertIn("r1: the figure 90 comes from the ad or the offer", cautions)
        self.assertNotIn("the figure 18%", cautions, "that one stands on the page")

    def test_the_figure_of_an_ad_for_another_page_is_refused(self):
        inputs = {"offer": "", "promises": [{"kind": "ad", "text": "Save 20%", "url": URL + "other"}]}
        self.assertEqual(la.borrowed_figures({"url": URL}, inputs), {})

    def test_a_headline_for_a_page_that_has_none(self):
        self.page["rewrites"][0]["current"] = ""
        self.refuse("\"\" is not the h1 on this page")
        self.measure(DEMO.replace("h1>", "h2>"), "--force", "--promise", "ad: Plan full trucks from one screen")
        filled, self.audit = self.page, self.json(la.NEW_AUDIT_FILE)
        self.audit["pages"][0] = filled
        self.page["rewrites"][0]["answers"] = ["J3", "M1"]
        self.page["fixes"][2]["checks"] = ["J3", "M1"]
        self.accept()
        self.assertIn("r1, headline, now none (the page has no main heading). Answers", self.text(la.SUMMARY_MD))
        self.assertEqual(self.rows(la.REWRITES_CSV)[0]["current"], "none (the page has no main heading)")
        first, self.out = self.out, os.path.join(self.dir, "later")
        for h1, change, note in (("Truck planning for warehouse teams", "used", "option 2"), (None, "not used", "the page still has no main heading"),
                                 ("Another heading", "not used", "neither the old words nor an option stand there")):
            with self.subTest(h1=h1):
                self.measure(DEMO.replace("Welcome to the future of freight", h1) if h1 else DEMO.replace("h1>", "h2>"), "--force", "--previous", first)
                row = next(r for r in self.rows(la.CHANGES_CSV) if r["id"] == "r1")
                self.assertEqual((row["change"], row["note"], row["then"]), (change, note, "none (the page has no main heading)"))

    def test_a_failed_wording_check_needs_a_rewrite_or_a_reason(self):
        self.page["rewrites"].pop()
        self.refuse("F5 failed on its wording")
        self.page["left_out"] = [{"check": "F5", "why": "The form is replaced by a calendar next week"}]
        self.accept()

    def test_fixes(self):
        fixes = self.page["fixes"]
        fixes[0].update(what="Too short", effort="tiny", who="boss")
        fixes[1].update(rank=5, checks=["F1", "A4", "R1"])
        fixes[2].update(checks=[], what="Put TBD into the headline of the page")
        self.refuse("at least 5 words", "effort is 'tiny'", "who is 'boss'", "without a gap", "A4 is in fix 1 already", "R1 did not fail", "holds a placeholder",
                    "name at least one failed check")

    def test_a_fix_may_cite_a_fact_but_nothing_that_passed(self):
        self.page["fixes"].append({"rank": 4, "what": "Let search engines index this page again", "checks": ["R11", "A6"], "effort": "small"})
        self.accept()
        self.assertEqual({r["id"]: r["fix_rank"] for r in self.rows(la.CHECKS_CSV)}["R11"], "4")
        os.remove(os.path.join(self.out, la.SUMMARY_FILE))
        self.page["fixes"][3]["checks"] = ["R1", "R3", "S7"]
        self.page["rewrites"][0]["answers"] = ["R11"]
        self.refuse("fix 4, checks: R1 did not fail", "fix 4, checks: R3 did not fail", "fix 4, checks: S7 did not fail", "r1, answers: R11 did not fail")

    def test_too_many_fixes(self):
        self.page["fixes"] += [{"rank": n, "what": "Change one more thing on the page", "checks": ["S4"], "effort": "small"} for n in range(4, 12)]
        self.refuse("11 are too many")

    def test_a_major_check_is_not_passed_over(self):
        self.page["fixes"].pop(1)
        self.page["fixes"][1]["rank"] = 2
        self.refuse("F1 failed (major")
        self.page["left_out"] = [{"check": "F1", "why": "short"}, {"check": "R1", "why": "It is right as it is now"}]
        self.refuse("left_out, F1: it needs a why", "R1 did not fail")

    def test_every_problem_is_told_in_one_go(self):
        self.page.update(kind_of_page="", fixes=[], rewrites=[])
        self.assertGreater(self.refuse("page 1, ").count("\n- "), 5)


class TestWorkedOut(Audited):
    def test_A2_from_the_looks(self):
        check = self.accept()["A2"]
        self.assertEqual((check["state"], check["certainty"]), ("pass", "seen"))
        self.page["looks"][0]["look"]["actions"] = [box("Learn more", 812)]
        self.page["fixes"][2]["checks"].append("A2")
        check = self.accept()["A2"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("phone: starts at 812 px, and the first screen ends at 812 px", check["value"])

    def test_A2_under_something_that_covers_it(self):
        self.page["looks"][0]["look"]["covering"] = [{**box("We use cookies", 400, 0, 375, 412), "share": 0.5}]
        self.page["fixes"][2]["checks"].append("A2")
        self.assertIn("It lies under \"We use cookies\"", self.accept()["A2"]["value"])

    def test_A2_a_bar_that_holds_the_button_does_not_cover_it(self):
        self.page["looks"][0]["look"]["covering"] = [{**box("Learn more", 400, 0, 375, 90), "share": 0.11}]
        self.assertEqual(self.accept()["A2"]["state"], "pass")

    def test_A2_when_one_size_has_no_such_action(self):
        self.page["looks"][0]["look"]["actions"] = []
        self.page["fixes"][2]["checks"].append("A2")
        checks = self.accept()
        self.assertIn("phone: the action is not on the page at this size", checks["A2"]["value"])
        self.assertEqual(checks["A8"]["state"], "not_checked")

    def test_R12_a_page_that_fits(self):
        self.assertEqual(self.accept()["R12"]["state"], "pass")
        self.page["looks"][0]["look"]["page_width"] = 376
        self.assertEqual(self.accept()["R12"]["state"], "pass")

    def test_R12_a_page_that_scrolls_sideways(self):
        self.page["looks"][0]["look"].update(page_width=660)
        self.page["fixes"][2]["checks"].append("R12")
        check = self.accept()["R12"]
        self.assertEqual(check["state"], "fail")
        self.assertEqual(check["value"], "the page scrolls sideways: it is 660 px wide on a screen of 375 px")

    def test_R12_a_page_that_is_shown_shrunk(self):
        self.page["looks"][0]["look"].update(width=980, height=2122, scale=0.38, page_width=981)
        self.page["fixes"][2]["checks"].append("R12")
        check = self.accept()["R12"]
        self.assertEqual(check["state"], "fail")
        self.assertEqual(check["value"], "the phone shows the page shrunk to 38%")

    def test_a_look_without_a_scale_counts_as_full_size(self):
        del self.page["looks"][0]["look"]["scale"]
        self.assertEqual(self.accept()["R12"]["state"], "pass")

    def test_A8_measures_the_button_as_the_phone_shows_it(self):
        self.assertEqual(self.accept()["A8"]["state"], "pass")
        self.page["looks"][0]["look"].update(width=980, height=2122, scale=0.38, page_width=981)
        self.page["fixes"][2]["checks"].append("R12")
        check = self.accept()["A8"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("76 by 18.2 px, with the page shrunk to 38%", check["value"])

    def test_A8_at_the_limit(self):
        for height, state in ((24, "pass"), (23, "fail")):
            self.page["looks"][0]["look"]["actions"] = [box("Learn more", 400, 20, 200, height)]
            self.assertEqual(self.accept()["A8"]["state"], state)

    def test_without_a_look_nothing_is_seen(self):
        self.page["looks"] = []
        self.judgment("J12").update(verdict="not_checked", why="There was no browser tool here.")
        checks = self.accept()
        self.assertEqual((checks["A2"]["certainty"], checks["R12"]["state"], checks["A8"]["state"]), ("estimate", "not_checked", "not_checked"))
        self.assertIn("an estimate from the HTML", self.text(la.SUMMARY_MD))

    def test_A2_without_a_look_follows_the_named_main_action(self):
        """Point 2: a plain link that comes early, and a button that comes late."""
        body = f"<h1>Prices</h1><p>{FILLER * 5}</p><a href='/team'>Choose the Team plan</a><p>{FILLER * 6}</p><a class='btn' href='/news'>Subscribe</a>"
        checks = self.checks(html(body))
        self.assertEqual((checks["A2"]["state"], checks["A2"]["value"].split(" (")[0]), ("fail", "\"Subscribe\" -> /news comes after 137 words"))
        page = self.json(la.PAGES_FILE)["pages"][0]
        for name, state, words in (("Choose the Team plan", "pass", 61), ("Subscribe", "fail", 137)):
            settled = {c["id"]: c for c in la.settle_checks(page, list(checks.values()), {}, [], {}, name, "site")}["A2"]
            self.assertEqual((settled["state"], settled["certainty"], settled["where"]), (state, "estimate", words))
            self.assertIn(f"\"{name}\"", settled["value"])
            self.assertIn("judged by the main action", settled["value"])

    def prices(self, *args, body: str = "") -> dict:
        """A page whose real call to action is a plain link, measured. Returns the settled checks for that link as the main action."""
        body = body or (f"<h1>Prices</h1><p>{FILLER}</p><a href='/signup?plan=team'>Choose the Team plan</a>"
                        "<form action='/news'><label>Email<input type='email' name='email'></label><button>Get the newsletter</button></form>")
        self.found = self.checks(html(body), *args)
        page = self.json(la.PAGES_FILE)["pages"][0]
        return {c["id"]: c for c in la.settle_checks(page, list(self.found.values()), {}, [], {}, "Choose the Team plan", "site")}

    def test_A1_and_A3_follow_the_named_main_action(self):
        settled = self.prices()
        self.assertEqual(self.found["A3"]["value"], "no call to action leads to another page")
        self.assertEqual((settled["A1"]["state"], settled["A1"]["value"]),
                         ("fail", "the main action \"Choose the Team plan\" is a plain link, not marked up as a button"))
        self.assertEqual((settled["A3"]["state"], settled["A3"]["value"]), ("not_checked", "the main action \"Choose the Team plan\" -> /signup?plan=team "
                         "is a plain link and its address was not asked for. Measure again with --action \"Choose the Team plan\""))

    def test_A3_after_measuring_with_the_action(self):
        self.assertEqual(self.prices("--action", "choose the  TEAM plan")["A3"]["state"], "pass")
        self.web[URL + "signup?plan=team"] = answer(status=404)
        settled = self.prices("--action", "Choose the Team plan")
        self.assertEqual(settled["A3"]["state"], "fail")
        self.assertIn("(404)", settled["A3"]["value"])

    def test_A3_keeps_a_button_that_is_known_to_be_broken(self):
        self.web[URL + "gone"] = answer(status=404)
        check = self.prices(body="<a class='btn' href='/gone'>Start</a><a href='/team'>Choose the Team plan</a>")["A3"]
        self.assertEqual(check["state"], "fail")
        self.assertIn("Also, the main action \"Choose the Team plan\" -> /team is a plain link", check["value"])

    def test_A3_without_targets_keeps_its_reason(self):
        self.assertEqual(self.prices("--no-targets")["A3"]["value"], "left out (--no-targets)")

    def test_A1_a_button_in_the_menu_is_one(self):
        settled = self.prices(body="<nav><a class='btn' href='/t'>Choose the Team plan</a></nav><p>Text</p>")
        self.assertEqual((self.found["A1"]["state"], settled["A1"]["state"]), ("fail", "pass"))

    def test_a_look_may_be_the_text_the_script_printed(self):
        self.page["looks"][0]["look"] = json.dumps(PHONE)
        self.accept()

    def test_A7_from_the_kind_of_page(self):
        self.assertEqual(self.accept()["A7"]["state"], "info")
        self.page["kind_of_page"] = "campaign"
        self.assertEqual(self.accept()["A7"]["state"], "fail")

    def test_S7_from_runs_typed_in(self):
        self.page["speed_by_hand"] = [{"strategy": "mobile", "score": s, "lcp_s": 3.1} for s in (92, 95, 90)]
        check = self.accept()["S7"]
        self.assertEqual(check["state"], "pass")
        self.assertIn("score 92, LCP 3.1 s (median, 3 runs). Typed in by hand", check["value"])

    def test_P2_from_the_three_kinds_of_proof(self):
        self.assertEqual(self.accept()["P2"]["state"], "pass")
        for name in ("J7", "J8", "J9"):
            self.judgment(name).update(verdict="fail", quotes=[], why="Nothing on the page shows this.")
        self.refuse_after_accept("P2 failed (major")
        self.judgment("J9").update(verdict="not_checked")
        self.assertEqual(self.accept()["P2"]["state"], "not_checked")

    def refuse_after_accept(self, words: str) -> None:
        code, _, err = self.finalize()
        self.assertEqual(code, 2)
        self.assertIn(words, err)


class TestLook(Audited):
    """The look command, and words that lie under something."""

    def give(self, answer_text, *args, page: int = 1) -> tuple:
        path = self.file("look.json", answer_text if isinstance(answer_text, str) else json.dumps(answer_text))
        return self.main("look", "--out", self.out, "--page", page, "--file", path, *args)

    def looks(self) -> list:
        return self.json(la.AUDIT_FILE)["pages"][0]["looks"]

    def test_a_look_is_saved_and_replaces_one_of_its_device(self):
        code, printed, err = self.give(PHONE, "--note", "A banner below")
        self.assertEqual((code, printed), (0, "Page 1, phone look saved: 375 by 812, 1 action, nothing covers the screen.\n"), err)
        self.assertEqual(self.looks(), [{"device": "phone", "look": PHONE, "note": "A banner below"}])
        covered = look("Hello", [], [("We use cookies", 400, 0, 1351, 350, 0.45)], width=1351, height=768)
        self.assertEqual(self.give(covered)[1], "Page 1, computer look saved: 1351 by 768, 0 actions, \"We use cookies\" covers 45% of the screen.\n")
        shrunk = look("Small", width=980, height=2122, scale=0.38)
        self.assertIn("phone look replaced: 980 by 2122 at 38%", self.give(shrunk)[1])
        self.assertEqual([(e["device"], e["look"]["width"], e["note"]) for e in self.looks()], [("phone", 980, ""), ("computer", 1351, "")])

    def test_standard_input_and_an_answer_in_quotation_marks(self):
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps(json.dumps(PHONE)))):
            code, _, err = self.main("look", "--out", self.out, "--page", 1, "--file", "-")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.looks()[0]["look"], PHONE)

    def test_saved_looks_are_accepted_by_finalize(self):
        self.page["looks"] = []
        self.file(os.path.join("out", la.AUDIT_FILE), json.dumps(self.audit))
        for answer_text in (PHONE, COMPUTER):
            self.assertEqual(self.give(answer_text)[0], 0)
        code, _, err = self.main("finalize", "--out", self.out)
        self.assertEqual(code, 0, err)

    def test_what_is_refused(self):
        before = self.text(la.AUDIT_FILE)
        for answer_text, page, words in (
                (look(width=852), 1, "852 pixels wide. A phone has 480 at most and a computer 1000 at least"), (look(scroll_y=40), 1, "the page was scrolled"),
                ("{broken", 1, "not valid JSON"), ("[]", 1, "missing"), ({"width": 375}, 1, "height, first_screen_text"),
                (look(covered_text=5), 1, "does not have the form"), (PHONE, 7, "There is no page 7")):
            with self.subTest(words=words):
                code, _, err = self.give(answer_text, page=page)
                self.assertEqual(code, 2)
                self.assertIn(words, err)
        self.assertEqual(self.text(la.AUDIT_FILE), before)

    def test_a_page_that_was_not_read_and_another_measurement(self):
        self.web[URL + "gone"] = answer(status=404)
        self.main("measure", "--url", URL, "--url", URL + "gone", "--out", self.out, "--force")
        self.assertIn("Page 2 was not read", self.give(PHONE, page=2)[2])
        self.file(os.path.join("out", la.AUDIT_FILE), json.dumps({**self.audit, "fingerprint": "x"}))
        self.assertIn("another measurement", self.give(PHONE)[2])

    def test_a_quote_that_lies_under_a_cover_is_refused(self):
        hidden = look("We use cookies", [("Learn more", 380)], [("We use cookies", 0, 0, 375, 400, 0.45)], covered_text="plan full trucks from one screen")
        self.page["looks"] = [{"device": "phone", "look": hidden, "note": ""}]
        self.refuse("J1: \"plan full trucks from one screen\" lies under \"We use cookies\" on the phone, so the visitor does not see it")
        self.page["looks"].append({"device": "computer", "look": dict(COMPUTER), "note": ""})
        self.assertNotIn("J1:", self.finalize()[2], "it is seen on the computer")

    def test_the_script_in_look_md(self):
        path = os.path.join(os.path.dirname(os.path.abspath(la.__file__)), "..", "references", "look.md")
        with open(path, encoding="utf-8") as f:
            script = f.read().split("```js\n")[1].split("```")[0]
        self.assertTrue(script.startswith("(() => {") and script.rstrip().endswith("})()"))
        for field in (*la.LOOK_FIELDS, "scale", "covered_text", "text_cut", "LOOK_TEXT_MAX = 2500"):
            self.assertIn(field, script)


class TestCautions(Audited):
    def test_minor_fix_above_a_blocker(self):
        self.web[URL + "demo"] = answer(status=404)
        self.measure(DEMO, "--force", "--promise", "ad: Plan full trucks from one screen")
        self.page["fixes"].insert(0, {"rank": 1, "what": "Load the script of the head later", "checks": ["S4"], "effort": "small"})
        self.page["fixes"].append({"rank": 5, "what": "Repair the page behind the main button", "checks": ["A3"], "effort": "small"})
        for n, fix in enumerate(self.page["fixes"], 1):
            fix["rank"] = n
        self.assertIn("Fix 1 holds only minor checks and stands above fix 5", self.cautions())

    def test_looks_missing_or_on_one_device(self):
        self.page["looks"].pop()
        self.assertIn("on a phone only", self.cautions())
        self.page["looks"] = []
        self.judgment("J12").update(verdict="not_checked", why="There was no browser tool here.")
        self.assertIn("was not looked at in a browser", self.cautions())

    def test_lines_a_script_added(self):
        self.page["looks"][0]["look"]["first_screen_text"] += "\nOnly today\nChat with us\nHello there"
        self.assertIn("3 lines of the first screen (phone) do not stand in the HTML that was read: \"Only today\"; \"Chat with us\"", self.cautions())

    def test_a_cover_with_J12_passed(self):
        self.page["looks"][0]["look"]["covering"] = [{**box("Join our list", 0, 0, 375, 250), "share": 0.3}]
        self.assertIn("J12 is a pass, and on the phone something fixed (\"Join our list\") covers 30%", self.cautions())
        self.page["looks"][0]["look"]["covering"][0]["share"] = 0.29
        self.assertNotIn("J12 is a pass", self.cautions())

    def test_long_options(self):
        self.page["rewrites"][0]["options"][0] = "word " * 14 + "more"
        self.page["rewrites"][1]["options"][0] = "Book a demo for my warehouse team"
        cautions = self.cautions()
        self.assertIn("r1, option 1 has 15 words, more than 14", cautions)
        self.assertIn("r2, option 1 has 7 words, more than 6", cautions)

    def test_a_short_quote_and_minor_checks_left_alone(self):
        cautions = self.cautions()
        self.assertIn("J2 is a pass that rests on a quote of fewer than 3 words", cautions)
        for name in ("J1", "J5", "J7", "J10", "J12"):           # long enough, or short by nature
            self.assertNotIn(f"{name} is a pass that", cautions)
        self.assertIn("7 failed minor checks are in no fix and not left out: ", cautions)
        self.page["left_out"] = [{"check": name, "why": "The team knows and will do it later."} for name in ("S2", "S3", "F2", "F3", "J9", "J11")]
        self.assertIn("1 failed minor check is in no fix and not left out: S4", self.cautions())


class TestSummary(Audited):
    def test_files_and_columns(self):
        self.accept()
        for name, columns in ((la.CHECKS_CSV, la.CHECK_COLUMNS), (la.REWRITES_CSV, la.REWRITE_COLUMNS), (la.FIXES_CSV, la.FIX_COLUMNS)):
            self.assertEqual(list(self.rows(name)[0]), columns)
        checks = self.rows(la.CHECKS_CSV)
        self.assertEqual(len(checks), len(la.CHECKS))
        states = [row["state"] for row in checks]
        self.assertEqual(states, sorted(states, key=la.STATES.index))
        self.assertEqual(next(row["fix_rank"] for row in checks if row["id"] == "F1"), "2")
        self.assertEqual({row["done"] for row in self.rows(la.REWRITES_CSV) + self.rows(la.FIXES_CSV)}, {""})

    def test_the_summary_starts_with_the_first_fix(self):
        self.accept()
        lines = [line for line in self.text(la.SUMMARY_MD).splitlines() if line]
        self.assertTrue(lines[1].startswith("Start with this fix: Say on both buttons"))
        self.assertIn(f"(page 1, {URL}; A4, F5, J6)", lines[1])
        self.assertNotIn("Search engines", self.text(la.SUMMARY_MD))
        self.assertIn("## Check before you send this", lines)
        summary = self.json(la.SUMMARY_FILE)
        self.assertEqual({k: summary["counts"][k] for k in ("pages", "fixes", "rewrites")}, {"pages": 1, "fixes": 3, "rewrites": 3})

    def test_the_summary_says_when_search_engines_are_kept_out(self):
        noindex = DEMO.replace("<head>", "<head><meta name='robots' content='noindex'>")
        self.web[URL + "robots.txt"] = answer("User-agent: googlebot\nDisallow: /\n", kind="text/plain")
        self.measure(noindex, "--force", "--promise", "ad: Plan full trucks from one screen")
        self.accept()
        self.assertRegex(self.text(la.SUMMARY_MD), r"\n- Search engines: noindex, blocked for Googlebot by robots\.txt \(.+\)\n")

    def test_words_the_outputs_never_use(self):
        self.accept()
        for name in os.listdir(self.out):
            text = self.text(name).lower()
            for word in ("significant", "winner", "uplift", "out of 100", "\u2013", "\u2014"):
                self.assertNotIn(word, text, name)

    def test_a_cell_that_starts_like_a_formula_is_made_harmless(self):
        self.assertEqual(la._cell("=1+1"), "'=1+1")

    def test_a_page_that_was_not_read_needs_no_entry(self):
        self.out = os.path.join(self.dir, "two")
        self.web[URL], self.web[URL + "gone"] = answer(DEMO), answer(status=404)
        code, _, err = self.main("measure", "--url", URL, "--url", URL + "gone", "--out", self.out, "--promise", "ad: Plan full trucks from one screen")
        self.assertEqual(code, 0, err)
        filled, self.audit = self.page, self.json(la.AUDIT_FILE)
        self.assertEqual(len(self.audit["pages"]), 1)
        self.audit["pages"][0] = filled
        self.accept()
        self.assertIn("Not read: it answered 404", self.text(la.SUMMARY_MD))


# ---------------------------------------------------------------------------
# 11 to 13: a later run, running twice, and the worked cases
# ---------------------------------------------------------------------------

class TestPrevious(Audited):
    def again(self, page: str, *args) -> list:
        self.accept()
        self.earlier, self.out = self.out, os.path.join(self.dir, "later")
        self.measure(page, "--promise", "ad: Plan full trucks from one screen", "--previous", self.earlier, *args)
        return self.rows(la.CHANGES_CSV)

    def test_fixed_broke_heading_and_a_rewrite_in_use(self):
        new = (DEMO.replace("Welcome to the future of freight", "Truck planning for warehouse teams").replace(' loading="lazy"', "")
               .replace(">Learn more<", ">Book a demo<").replace("<title>Pallet planning | Tidewater Freight</title>", ""))
        rows = self.again(new)
        found = {(r["kind"], r["id"], r["change"]) for r in rows}
        for expected in (("check", "S2", "fixed"), ("check", "M2", "broke"), ("h1", "", "changed"), ("main action", "", "changed"),
                         ("rewrite", "r1", "used"), ("rewrite", "r2", "used"), ("rewrite", "r3", "not used")):
            self.assertIn(expected, found)
        self.assertIn("option 2", [r["note"] for r in rows if r["id"] == "r1"])
        self.assertFalse([r for r in rows if r["id"].startswith("J")], "what the agent judges waits for finalize")
        self.assertIn("## Since the last audit (2026-01-31)", self.text(la.CHECKS_MD))
        self.assertEqual(list(rows[0]), la.CHANGE_COLUMNS)

    def test_finalize_adds_what_was_judged(self):
        self.again(DEMO)
        filled, self.audit = self.page, self.json(la.AUDIT_FILE)
        self.audit["pages"][0] = filled
        self.judgment("J11").update(verdict="not_checked")
        self.accept()
        rows = self.rows(la.CHANGES_CSV)
        self.assertEqual([(r["id"], r["change"]) for r in rows if r["kind"] == "check"], [("J11", "no longer checked")])

    def test_a_page_that_was_not_read_in_one_of_two_runs_is_one_row(self):
        gone, args = URL + "gone", ("--promise", "ad: Plan full trucks from one screen")

        def run(name: str, *more) -> list:
            self.out = os.path.join(self.dir, name)
            code, _, err = self.main("measure", "--url", URL, "--url", gone, "--out", self.out, *args, *more)
            self.assertEqual(code, 0, err)
            filled, self.audit = self.page, self.json(la.AUDIT_FILE)
            self.audit["pages"][0] = filled
            return [r for r in self.rows(la.CHANGES_CSV) if r["page"] == "2"] if more else []
        self.web[gone] = answer(status=404)
        run("one")
        self.accept()
        first = self.out
        self.web[gone] = answer(TRIAL)
        rows = run("two", "--previous", first)
        self.assertEqual([(r["kind"], r["change"], r["note"]) for r in rows], [("page", "read now", "Then: it answered 404")])
        self.audit["pages"].pop()
        with open(os.path.join(first, la.SUMMARY_FILE), encoding="utf-8") as f:
            summary = json.load(f)
        summary["pages"][1].update(read=True, why_not_read=None)
        with open(os.path.join(first, la.SUMMARY_FILE), "w", encoding="utf-8") as f:
            json.dump(summary, f)
        self.web[gone] = answer(status=404)
        rows = run("three", "--previous", first)
        self.assertEqual([(r["kind"], r["change"], r["note"]) for r in rows], [("page", "not read now", "it answered 404")])

    def test_a_page_in_one_run_only(self):
        self.accept()
        self.web[URL + "new"] = answer(TRIAL)
        later = os.path.join(self.dir, "later")
        code, _, err = self.main("measure", "--url", URL + "new", "--out", later, "--previous", self.out)
        self.assertEqual(code, 0, err)
        self.out = later
        self.assertEqual([(r["url"], r["change"]) for r in self.rows(la.CHANGES_CSV)],
                         [(URL + "new", "only in this audit"), (URL, "only in the earlier audit")])

    def test_a_folder_that_is_no_finished_run(self):
        self.assertIn("Run the finalize step first", self.refused("measure", "--url", URL, "--out", self.out, "--force", "--previous", self.out))


class TestRunningTwice(Audited):
    def test_a_second_measure_needs_force(self):
        self.assertIn("--force", self.refused("measure", "--url", URL, "--out", self.out))

    def test_an_edited_audit_file_is_kept(self):
        self.finalize()
        edited = self.text(la.AUDIT_FILE)
        printed = self.measure(TRIAL, "--force")
        self.assertEqual(self.text(la.AUDIT_FILE), edited)
        self.assertIn("carry your work over", printed)
        self.assertNotEqual(self.json(la.NEW_AUDIT_FILE)["fingerprint"], self.audit["fingerprint"])
        self.assertIn("another measurement", self.refused("finalize", "--out", self.out))

    def test_an_untouched_audit_file_is_replaced(self):
        out = os.path.join(self.dir, "b")
        self.measure(DEMO, out=out)
        self.measure(TRIAL, "--force", out=out)
        self.assertFalse(os.path.exists(os.path.join(out, la.NEW_AUDIT_FILE)))

    def test_out_is_a_file(self):
        self.assertIn("not a folder", self.refused("measure", "--url", URL, "--out", self.file("x", "")))


class TestEndToEnd(Folder):
    """Worked case 2 of worked-cases.md: a page that passes most checks."""

    def test_measure_fill_and_finalize(self):
        printed = self.measure(TRIAL, "--goal", "starts a trial")
        self.assertIn("1 of 1 page read.", printed)
        audit = self.json(la.AUDIT_FILE)
        page = audit["pages"][0]
        quotes = {"J1": "rota software for cafes", "J2": "cafes with 5 to 50 staff", "J3": "Plan next week's rota in ten minutes",
                  "J5": "Start a free 14-day trial", "J6": "Start a free 14-day trial", "J9": "We stopped fixing the rota by phone", "J11": "Cancel any time"}
        for judgment in page["judgments"]:
            quote = quotes.get(judgment["id"])
            judgment.update(verdict="pass", quotes=[quote]) if quote else judgment.update(verdict="fail", why="Nothing of this stands on the page.")
            if judgment["id"] == "J12":
                judgment.update(verdict="not_checked")
        page.update(kind_of_page="campaign", main_action="Start a free 14-day trial")
        path = os.path.join(self.out, la.AUDIT_FILE)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(audit, f)
        code, _, err = self.main("finalize", "--out", self.out)
        self.assertEqual(code, 0, err)
        summary = self.json(la.SUMMARY_FILE)
        self.assertIsNone(summary["start_with"])
        self.assertEqual([c["id"] for c in la.failed(summary["pages"][0]["checks"])], ["J8", "J7"])
        self.assertIn("Start with this fix: none", self.text(la.SUMMARY_MD))

    def test_failed_checks_of_worked_case_1(self):
        self.web[("HEAD", URL + "hero.jpg")] = answer(kind="image/jpeg", content_length="640000")
        checks = self.checks(DEMO, "--promise", "ad: Cut empty truck space by 20%")
        self.assertEqual([c["id"] for c in la.failed(list(checks.values()))], ["M3", "A4", "F1", "F5", "S4", "S2", "S3", "F2", "F3", "S5"])

    def test_figures_of_the_worked_cases(self):
        for a, b, words in (((1000, 30), (1000, 48), ("2.11% to 4.25%", "3.64% to 6.31%", "about 1 in 27 times")),
                            ((90, 3), (95, 8), ("1.14% to 9.35%", "4.33% to 15.75%", "about 1 in 5 times", "could well be chance"))):
            _, printed, _ = self.main("rate", "--visits", a[0], "--conversions", a[1], "--visits-b", b[0], "--conversions-b", b[1])
            for word in words:
                self.assertIn(word, printed)

    def test_worked_case_2_has_no_failed_check_before_the_judgment(self):
        checks = self.checks(None, "--no-fetch", "--html", f"{URL}={self.file('trial.html', TRIAL)}")
        self.assertEqual(la.failed(list(checks.values())), [])
        self.assertIn("105 words", checks["R6"]["value"])


if __name__ == "__main__":
    unittest.main()
