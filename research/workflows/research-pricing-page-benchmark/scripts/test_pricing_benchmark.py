#!/usr/bin/env python3
"""Offline tests for pricing_benchmark.py.

No network, no key and no waiting. The companies are invented, and their pages come from a stand-in for the network that also
writes down every request and every pause.

Run:
    python3 -m unittest test_pricing_benchmark -v
"""
from __future__ import annotations

import contextlib
import copy
import csv
import dataclasses
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pricing_benchmark as pb  # noqa: E402
from sitecrawl import Response  # noqa: E402

NOW = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)
OWN, TARN, FELL = "https://www.example.com/pricing", "https://tarn.example/pricing", "https://fell.example/pricing"
FILLER = "<p>" + "Plan rooms and shifts with the whole team in one calm place. " * 6 + "</p>"
EURO, POUND, YEN = "\u20ac", "\u00a3", "\u00a5"


def answer(body="", status: int = 200, kind: str = "text/html; charset=utf-8", **headers) -> Response:
    return Response(url="", status=status, headers={"content-type": kind, **headers}, body=body.encode("utf-8"))


def redirect(to: str) -> Response:
    return answer(status=301, location=to)


def page(body: str, title: str = "Pricing", head: str = "") -> str:
    return f"<html lang='en'><head><title>{title}</title>{head}</head><body>{body}{FILLER}</body></html>"


def card(plan: str, month: str = "", year: str = "", items=(), extra: str = "", cta: str = "Start now", unit: str = "per user") -> str:
    price = f"<p>{month} {unit} per month</p>" if month else ""
    price += f"<p hidden>{year} {unit} per month, billed yearly</p>" if year else ""
    return f"<section><h2>{plan}</h2>{extra}{price}<ul>{''.join(f'<li>{i}</li>' for i in items)}</ul><a class='btn' href='/go'>{cta}</a></section>"


def view_of(body: str, **more) -> dict:
    return pb.make_view("page", "fetched", OWN, "now", page(body, **more))


def row(plan: str, price=None, shown: str = "", billed: str = "monthly", per: str = "month", **more) -> dict:
    return {"plan": plan, "kind": "plan", "view": "page", "billed": billed, "per": per, "price": price, "price_as_shown": shown, "price_words": "",
            "published": True, "starts_at": False, "unit": "seat", "unit_words": "", "free": False, "trial_days": None, "trial_words": "", "highlight": "",
            "cta": "", "limits": [], "terms": [], "note": "", **more}


def limit(label: str, shown: str, value=None) -> dict:
    return {"label": label, "as_shown": shown, "value": value}


class Folder(unittest.TestCase):
    """A folder for the run, a fake web, and short ways to run the tool."""

    def setUp(self) -> None:
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.out = os.path.join(self.dir, "out")
        self.web: dict = {}
        self.sent: list = []
        self.slept: list = []

    def fetch(self, url, method="GET", headers=None, timeout=20.0, max_bytes=0):
        self.assertEqual(method, "GET")
        self.assertEqual(headers, {"User-Agent": pb.USER_AGENT})
        self.sent.append(url)
        found = self.web.get(url, answer(status=404))
        return dataclasses.replace(answer(found) if isinstance(found, str) else found, url=url)

    def main(self, *args) -> tuple:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = pb.main([str(a) for a in args], fetch=self.fetch, sleep=self.slept.append, now=lambda: NOW)
        return code, out.getvalue(), err.getvalue()

    def ok(self, *args) -> str:
        code, out, err = self.main(*args)
        self.assertEqual(code, 0, err)
        return out

    def refused(self, *args) -> str:
        code, _, err = self.main(*args)
        self.assertEqual(code, 2, err)
        self.assertNotIn("Traceback", err)
        return err

    def measure(self, *more, own: str | None = OWN, rivals=(("Tarn", TARN), ("Fell", FELL)), out: str = "") -> str:
        args = ["--own", f"Lumo={own}"] if own else []
        for name, url in rivals:
            args += ["--rival", f"{name}={url}"]
        return self.ok("measure", "--out", out or self.out, *args, "--today", "2026-12-29", *more)

    def json(self, name: str, folder: str = "") -> dict:
        with open(os.path.join(folder or self.out, name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name: str) -> str:
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return f.read()

    def csv(self, name: str) -> list:
        with open(os.path.join(self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def file(self, name: str, text: str) -> str:
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def fill(self, rows: dict | None = None, top: dict | None = None, folder: str = "", **sites) -> dict:
        """Write rows and site fields into 03_plans.json. `sites` holds further fields by the name of the site."""
        plans = self.json(pb.PLANS_FILE, folder)
        for entry in plans["sites"]:
            if rows and entry["site"] in rows:
                entry.update({"currency": "USD", "tax": "not said"}, plans=copy.deepcopy(rows[entry["site"]]))
            entry.update(sites.get(entry["site"], {}))
        plans.update(top or {})
        pb.save_json(os.path.join(folder or self.out, pb.PLANS_FILE), plans)
        return plans

    def site(self, name: str) -> dict:
        return next(s for s in self.json(pb.PAGES_FILE)["sites"] if s["name"] == name)

    def result(self) -> dict:
        self.ok("finalize", "--out", self.out, "--today", "2026-12-29")
        return self.json(pb.RESULT_FILE)

    def finding(self, code: str) -> dict | None:
        return next((f for f in self.result()["findings"] if f["code"] == code), None)


# ---------------------------------------------------------------------------
# Prices and words
# ---------------------------------------------------------------------------

class ReadingPrices(unittest.TestCase):
    def one(self, text: str) -> tuple:
        found = pb.scan_prices(pb.plain(text))
        self.assertEqual(len(found), 1, f"{text}: {found}")
        return found[0]["value"], found[0]["code"]

    def test_every_form(self):
        for text, value, code in (
                ("$29", 29, ""), (f"29 {EURO}", 29, "EUR"), ("EUR 29", 29, "EUR"), ("US$ 1,299.00", 1299, "USD"), (f"1.299,00 {EURO}", 1299, "EUR"),
                ("CHF 12.50", 12.5, "CHF"), (f"{POUND}0", 0, "GBP"), ("\u20b9 4,999", 4999, "INR"), ("\u20a915,000", 15000, "KRW"), ("\u20ba99", 99, "TRY"),
                ("\u20aa49", 49, "ILS"), ("49 z\u0142", 49, "PLN"), ("R$ 59,90", 59.9, "BRL"), ("A$15", 15, "AUD"), ("AU$15", 15, "AUD"), ("C$15", 15, "CAD"),
                ("CA$15", 15, "CAD"), ("NZ$15", 15, "NZD"), ("S$15", 15, "SGD"), ("HK$150", 150, "HKD"), ("299 kr", 299, ""), ("kr 299", 299, ""),
                (f"{YEN}1,200", 1200, ""), ("$29 USD", 29, "USD"), ("USD $29", 29, "USD"), ("US $29", 29, "USD"), ("$0.0004", 0.0004, ""), ("$.50", 0.5, ""),
                (f"29,\u2013 {EURO}", 29, "EUR"), ("29\u00a0SEK", 29, "SEK")):
            with self.subTest(text):
                self.assertEqual(self.one(text), (value, code))

    def test_every_code_of_the_list(self):
        self.assertEqual(len(pb.CODES), 30)
        for code in pb.CODES:
            self.assertEqual(self.one(f"{code} 1250"), (1250, code))

    def test_decimal_and_thousands_signs(self):
        for text, value in (("1,299", 1299), ("1.299", 1299), ("0.299", 0.299), ("0,50", 0.5), ("12,5", 12.5), ("1,234,567", 1234567), ("1.234.567,89", 1234567.89),
                            ("1 299", 1299), ("1'299.50", 1299.5), ("12.3456", 12.3456)):
            with self.subTest(text):
                self.assertEqual(pb.read_number(text), value)
        self.assertIsNone(pb.read_number("2.1.3"))
        self.assertEqual(pb.read_number("1.5", "M"), 1500000)

    def test_a_number_before_a_leading_sign_is_not_the_price(self):
        self.assertEqual([m["value"] for m in pb.scan_prices("Plan 2 $29 and 5 users $49")], [29, 49])
        self.assertEqual([m["value"] for m in pb.scan_prices(f"29 {EURO} 12 months, 30{EURO} 5 users")], [29, 30])
        self.assertEqual([m["value"] for m in pb.scan_prices("$29-$49")], [29, 49])

    def test_what_is_no_price(self):
        for text in ("TRY 14 DAYS FREE", "PHP 8.2 hosting", "29 users", "USD", "MACHF 12", "Version 2.1.3"):
            with self.subTest(text):
                self.assertEqual(pb.scan_prices(text), [])

    def test_signs_with_several_readings(self):
        def reading(body, head=""):
            m = view_of(body, head=head)["mentions"][0]
            return m["ambiguous"], m["currency"], m["currency_from"]
        self.assertEqual(reading("<p>$29</p>"), (True, "", ""))
        self.assertEqual(reading("<p>$29</p><p>All prices in USD.</p>"), (False, "USD", "text"))
        self.assertEqual(reading("<p>$29</p><p>PHP 80 hosting</p>"), (True, "", ""))
        self.assertEqual(reading("<p>$29</p><p>Prices in USD or in AUD</p>"), (True, "", ""))
        self.assertEqual(reading("<p>$29</p>", "<meta property='product:price:amount' content='29'><meta property='product:price:currency' content='CAD'>"),
                         (False, "CAD", "markup"))
        self.assertEqual(reading("<p>$29</p><p>Made for CAD software</p>"), (True, "", ""))

    def test_whole_words_and_whole_numbers(self):
        for needle, text, there in (
                ("Pro", "Our Products", False), ("Pro", "ProMost popular", True), ("pro", "The PRO plan", True), ("$29", "$290", False), ("$29", "$29.50", False),
                ("$29", "$29.", True), ("$29", "$29/mo", True), ("29", "$129", False), ("5 users", "15 users", False), ("Don't", "Don\u2019t wait", True),
                ("10", "10k emails", False), ("Up to  5", "Up to 5 users", True), ("", "x", False)):
            with self.subTest(needle=needle, text=text):
                self.assertEqual(pb.find_words(needle, pb.plain(text)) >= 0, there)


class ReadingAPage(unittest.TestCase):
    def test_period_and_unit_words(self):
        for words, period, unit in (
                ("$9/mo", ["/mo"], []), ("$9 per user / month", ["/ month"], ["per user"]), ("$9 a year", ["a year"], []), ("$9, billed annually", ["billed annually"], []),
                ("$9 one-time", ["one-time"], []), ("$9 lifetime", ["lifetime"], []), ("$9 per 1,000 emails", [], ["per 1,000 emails"]), ("$9 per GB", [], ["per GB"]),
                ("$9/seat per week", ["per week"], ["/seat"])):
            with self.subTest(words):
                m = view_of(f"<div>{words}</div>")["mentions"][0]
                self.assertEqual((m["period"], m["unit"]), (period, unit))

    def test_words_on_the_next_line_and_between_two_prices(self):
        a, b = view_of("<div>$9</div><div>per seat, per month</div><div>$90 per year</div>")["mentions"]
        self.assertEqual((a["period"], a["unit"], b["period"]), (["per month"], ["per seat"], ["per year"]))
        a, b = view_of("<p>$9 per month or $90 per year</p>")["mentions"]
        self.assertEqual((a["period"], b["period"]), (["per month"], ["per year"]))

    def test_marks_of_a_mention(self):
        view = view_of("<h2>Studio</h2><p><s>$39</s> <span>$29</span> <span style='display: none'>$24</span></p><p>From</p><p>$5</p>"
                       "<table><tr><td>Price</td><td>$7</td></tr></table>")
        marks = {m["amount"]: (m["crossed_out"], m["hidden"], m["from"], m["table"], m["heading"]) for m in view["mentions"]}
        self.assertEqual(marks, {"$39": (True, False, False, False, "Studio"), "$29": (False, False, False, False, "Studio"),
                                 "$24": (False, True, False, False, "Studio"), "$5": (False, False, True, False, "Studio"), "$7": (False, False, False, True, "Studio")})

    def test_cents_footnotes_and_a_sign_on_its_own_line(self):
        self.assertEqual([m["value"] for m in view_of("<p>$29<sup>99</sup></p><p>$49<sup>1</sup></p>")["mentions"]], [29.99, 49])
        self.assertEqual([m["value"] for m in view_of(f"<div>$</div><div>19</div><div>/mo</div><div>39</div><div>{EURO}</div>")["mentions"]], [19, 39])

    def test_what_the_text_leaves_out(self):
        view = view_of("<nav>Menu $1</nav><header>Top $2</header><script>$3</script><template>$4</template><noscript>$5</noscript><svg><text>$6</text></svg>"
                       "<aside>Side $7</aside><form>Form $8</form><footer>End $9</footer>")
        self.assertEqual([m["amount"] for m in view["mentions"]], ["$2", "$7", "$8"])

    def test_lines_rows_and_hidden_lines(self):
        view = view_of("<div aria-hidden='true'><p>$24</p></div><p>Seen</p><p hidden>Later</p>"
                       "<table><tr><th>Limit</th><th><p>Free</p></th></tr><tr><td>Users</td><td>5</td></tr></table>")
        lines = [(line["text"], line["hidden"]) for line in view["lines"]][:5]
        self.assertEqual(lines, [("$24", True), ("Seen", False), ("Later", True), ("Limit | Free", False), ("Users | 5", False)])
        self.assertEqual(view["tables"][0]["header"], ["Limit", "Free"])
        self.assertEqual((view["tables"][0]["rows"], view["tables"][0]["columns"]), (2, 2))

    def test_a_table_that_lays_out_a_page_is_no_table(self):
        view = view_of("<table><tr><td><h2>Studio</h2><p>$9</p><table><tr><td>a</td><td>b</td></tr></table></td></tr></table>")
        self.assertEqual([line["text"] for line in view["lines"]][:3], ["Studio", "$9", "a | b"])
        self.assertEqual(len(view["tables"]), 1)

    def test_attribute_values(self):
        view = view_of("<span data-price-yearly='290' data-monthly='$29' data-price='call' data-count='7'>x</span>")
        self.assertEqual([(a["name"], a["number"]) for a in view["attributes"]], [("data-price-yearly", 290), ("data-monthly", 29)])

    def test_switches(self):
        view = view_of("<button aria-pressed='true'>Monthly</button><button aria-pressed='false'>Yearly</button><a href='/a'>Annual report</a>"
                       "<label for='q'>Quarterly</label><input type='radio' id='q' checked><button>Start monthly</button>"
                       "<select><option>USD</option><option>EUR</option></select>")
        self.assertEqual([(s["text"], s["on"]) for s in view["switches"]], [("Monthly", True), ("Yearly", False), ("Annual report", None), ("Quarterly", True)])
        self.assertEqual(view["currency_options"], ["USD", "EUR"])
        self.assertIn("Start monthly", [a["text"] for a in view["actions"]])

    def test_buttons_and_outline(self):
        view = view_of(card("Studio", "$29", items=["5 users"]) + "<a href='/blog'>Our blog</a><a href='https://sales.example/x'>Contact sales</a>")
        self.assertEqual([(a["text"], a["path"]) for a in view["actions"]], [("Start now", "/go"), ("Contact sales", "sales.example/x")])
        first = view["outline"][0]
        self.assertEqual((first["text"], first["items"][0]["text"], first["prices"][0]["text"], first["buttons"][0]["text"]), ("Studio", "5 users", "$29", "Start now"))

    def test_words_on_terms(self):
        def terms(text):
            return {t["term"]: t["days"] for t in view_of(f"<p>{text}</p>")["terms"]}
        self.assertEqual(terms("Start your 14-day free trial"), {"free trial": 14})
        self.assertEqual(terms("No credit card required"), {"no credit card": None})
        self.assertEqual(terms("No refunds"), {})
        for text, name in (("30-day money-back promise", "money back"), ("Cancel anytime", "cancel any time"), ("Prices excl. VAT", "tax"), ("Save 20%", "stated saving"),
                           ("2 months free", "months free"), ("Contact sales", "contact sales"), ("Get a quote", "get a quote"), ("Most popular", "most popular"),
                           ("Billed annually", "billed yearly"), ("Free forever", "free plan"), ("Best value", "best value")):
            with self.subTest(text):
                self.assertIn(name, terms(text))

    def test_offers_in_the_markup(self):
        data = {"@type": "Product", "name": "Studio", "offers": [
            {"@type": "Offer", "price": "29.00", "priceCurrency": "usd", "priceSpecification": {"@type": "UnitPriceSpecification", "price": 24}},
            {"@type": "https://schema.org/AggregateOffer", "lowPrice": "9", "highPrice": 99, "priceCurrency": "USD"}]}
        head = f"<script type='application/ld+json'>{json.dumps(data)}</script><script type='application/ld+json'>broken</script>"
        offers = view_of("<p>$29</p>", head=head)["offers"]
        self.assertEqual([(o["type"], o["name"], o["price"], o["low"], o["high"], o["currency"]) for o in offers], [
            ("Offer", "Studio", 29, None, None, "USD"), ("UnitPriceSpecification", "Studio", 24, None, None, "USD"), ("AggregateOffer", "Studio", None, 9, 99, "USD")])

    def test_signs_of_a_script(self):
        def signs(html):
            return pb.make_view("page", "fetched", OWN, "", html)["script_signs"]
        self.assertEqual(len(signs("<title>Lumo</title><body><div id='root'></div><noscript>Please enable JavaScript.</noscript></body>")), 3)
        self.assertEqual(len(signs(page("<h1>Plans for teams</h1>"))), 1)
        self.assertEqual(signs(page("<h1>Plans for teams</h1><p>Contact sales</p>")), [])
        self.assertEqual(signs(page("<h1>Plans</h1><p>$9</p>")), [])

    def test_a_short_page_that_points_to_sales_needs_no_script(self):
        def needs(body, title="Pricing"):
            return pb.make_view("page", "fetched", OWN, "", f"<title>{title}</title><body>{body}</body>")["needs_script"]
        for words in ("Contact us for a quote", "<button>Request a demo</button>", "Talk to sales", "Custom", "Contact sales"):
            self.assertFalse(needs(f"<h1>Plans</h1><p>{words}</p>"), words)
        self.assertTrue(needs("<h1>Plans</h1><p>Loading</p>"))
        self.assertTrue(needs("<h1>Plans</h1><p>Contact sales</p><div id='app'></div>"))
        self.assertTrue(needs("<p>Contact sales</p><noscript>Please enable JavaScript.</noscript>"))
        self.assertTrue(needs(""))
        self.assertFalse(needs("<p data-price='29'>Loading</p>"))
        self.assertFalse(needs(FILLER))

    def test_no_signs_of_a_script_beside_a_price(self):
        self.assertEqual(pb.make_view("page", "fetched", OWN, "", "<title>Pricing</title><p>Solo $9</p><div id='root'></div>")["script_signs"], [])

    def test_words_in_a_table_come_from_the_cell_of_the_price(self):
        row_html = "<table><tr><td>Price from</td><td>$0</td><td>$12 per staff member / month</td><td>from $24 per seat</td><td>Talk to sales</td></tr></table>"
        self.assertEqual([(m["period"], m["unit"], m["from"]) for m in view_of(row_html)["mentions"]],
                         [([], [], False), (["/ month"], ["per staff member"], False), ([], ["per seat"], True)])

    def test_the_next_line_counts_only_when_it_is_short_and_holds_no_digit(self):
        def period(following):
            return view_of(f"<p>0 {EURO}</p><p>{following}</p>")["mentions"][0]["period"]
        self.assertEqual(period("20 bookings a month"), [])
        self.assertEqual(period("a month"), ["a month"])
        self.assertEqual(period("New features added every month"), [])
        self.assertEqual(view_of("<div>$</div><div>19</div><div>/mo</div>")["mentions"][0]["period"], ["/mo"])

    def test_units_outside_the_fixed_list(self):
        for words, unit in (("$12 per staff member / month", ["per staff member"]), ("$0.40 per booking", ["per booking"]), ("$5 / active user", ["/ active user"]),
                            ("$5 / active user / month", ["/ active user"]), ("$5 per month", []), ("$5/mo", []), ("$5 per year and more", []), ("$5 per annum", []),
                            ("$5 per booking billed monthly", ["per booking"]), ("$5 per booking Choose Start", ["per booking"]), ("$5 per user", ["per user"]),
                            ("$5 per very large shared inbox", ["per very large shared"])):
            with self.subTest(words):
                self.assertEqual(view_of(f"<p>{words}</p>")["mentions"][0]["unit"], unit)

    def test_words_that_name_a_currency(self):
        def mention(body):
            return view_of(body)["mentions"][0]
        found = mention("<p>$29</p><p>All prices are in US dollars.</p>")
        self.assertEqual((found["currency"], pb.currency_words(found)), ("USD", "USD (words in the text)"))
        self.assertEqual(mention("<p>$29</p><p>Prices in Canadian dollars</p>")["currency"], "CAD")
        self.assertTrue(mention("<p>$29</p><p>Prices in US dollars or Australian dollars</p>")["ambiguous"])
        self.assertTrue(mention("<p>$29</p><p>Prices in euros or pounds sterling</p>")["ambiguous"])

    def test_the_outline_prints_a_line_once(self):
        view = view_of(f"<h2>Start</h2><ul><li>0 {EURO}</li><li><button>Choose Start</button></li><li>Extra seat $5</li><li>5 users</li></ul>")
        lines = [line.strip() for line in pb.view_lines(view) if line.startswith("  - ")]
        self.assertEqual(lines, [f"- 2: price: 0 {EURO}", '- 4: price: $5, in "Extra seat $5"', "- 5: item: 5 users", "- 3: button: Choose Start"])

    def test_mentions_are_limited(self):
        self.assertEqual(len(view_of("<p>$9</p>" * 250)["mentions"]), pb.MENTIONS_KEPT)


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------

class Requests(Folder):
    def state(self, url: str = TARN) -> dict:
        self.web.setdefault(FELL, page("<p>$9</p>"))
        self.measure(own=None, rivals=(("Tarn", url), ("Fell", FELL)))
        return self.site("Tarn")

    def test_read_with_pauses_only_within_a_host(self):
        self.web[TARN] = page("<p>$9</p>")
        self.assertEqual(self.state()["state"], pb.READ)
        self.assertEqual(self.sent, ["https://tarn.example/robots.txt", TARN, "https://fell.example/robots.txt", FELL])
        self.assertEqual(self.slept, [2.0, 2.0])

    def test_closed_by_robots(self):
        self.web["https://tarn.example/robots.txt"] = answer("User-agent: pricing-page-benchmark\nDisallow: /pricing", kind="text/plain")
        site = self.state()
        self.assertEqual((site["state"], site["views"]), (pb.CLOSED, []))
        self.assertNotIn(TARN, self.sent)
        self.assertIn("closed by robots.txt", self.json(pb.PLANS_FILE)["sites"][0]["skip"])
        self.assertIn("A person may open it", self.text(pb.FOUND_MD))

    def test_robots_that_cannot_be_read(self):
        for response in (answer(status=503), answer(status=429), Response(url="", error="timeout"), redirect("https://other.example/robots.txt"),
                         redirect("https://tarn.example/robots.txt")):
            with self.subTest(response.status):
                shutil.rmtree(self.out, ignore_errors=True)
                self.sent.clear()
                self.web["https://tarn.example/robots.txt"] = response
                self.assertEqual(self.state()["state"], pb.NOT_READ)
                self.assertNotIn(TARN, self.sent)

    def test_crawl_delay(self):
        self.web.update({"https://tarn.example/robots.txt": answer("User-agent: *\nCrawl-delay: 12", kind="text/plain"), TARN: page("<p>$9</p>")})
        self.assertEqual(self.state()["state"], pb.READ)
        self.assertEqual(self.slept[0], 12)
        shutil.rmtree(self.out)
        self.web["https://tarn.example/robots.txt"] = answer("User-agent: *\nCrawl-delay: 31", kind="text/plain")
        site = self.state()
        self.assertEqual(site["state"], pb.NOT_READ)
        self.assertIn("31 seconds", site["reason"])

    def test_redirects(self):
        self.web.update({TARN: redirect("https://www.tarn.example/plans"), "https://www.tarn.example/plans": page("<p>$9</p>")})
        self.assertEqual(self.state()["url"], "https://www.tarn.example/plans")
        self.assertIn("https://www.tarn.example/robots.txt", self.sent)
        shutil.rmtree(self.out)
        self.web[TARN] = redirect("https://other.example/pricing")
        site = self.state()
        self.assertEqual((site["state"], site["url"]), (pb.ANOTHER_HOST, "https://other.example/pricing"))
        self.assertFalse([u for u in self.sent if "other.example" in u])
        shutil.rmtree(self.out)
        self.web[TARN] = redirect(TARN)
        self.assertEqual(self.state()["state"], pb.ERROR)

    def test_a_redirect_into_a_closed_path(self):
        self.web.update({TARN: redirect("https://tarn.example/shut"), "https://tarn.example/robots.txt": answer("User-agent: *\nDisallow: /shut")})
        self.assertEqual(self.state()["state"], pb.CLOSED)
        self.assertNotIn("https://tarn.example/shut", self.sent)

    def test_answers_that_are_no_page(self):
        for response, state in ((answer(status=401), pb.REFUSED), (answer(status=403), pb.REFUSED), (answer(status=429), pb.REFUSED), (answer(status=404), pb.ERROR),
                                (answer(status=500), pb.ERROR), (Response(url="", error="dns"), pb.ERROR), (answer("x", kind="application/pdf"), pb.NOT_A_PAGE)):
            with self.subTest(response.status):
                shutil.rmtree(self.out, ignore_errors=True)
                self.web[TARN] = response
                self.assertEqual(self.state()["state"], state)

    def test_a_home_page_leads_to_the_pricing_page(self):
        home = page("<nav><a href='/plans'>Plans</a><a href='https://x.example/pricing'>Pricing</a><a href='/cost'>Pricing</a></nav><h1>Tarn</h1>", title="Tarn")
        self.web.update({"https://tarn.example/": home, "https://tarn.example/cost": page("<p>$9</p>")})
        site = self.state("https://tarn.example")
        self.assertEqual((site["state"], site["url"]), (pb.READ, "https://tarn.example/cost"))
        self.assertIn("followed its link", site["notes"][0])

    def test_a_link_that_leads_on_and_what_was_sent(self):
        self.web.update({"https://tarn.example/": page("<a href='/pricing'>Pricing</a>", title="Tarn"), TARN: redirect("https://tarn.example/plans"),
                         "https://tarn.example/plans": page("<p>$9</p>"), FELL: page("<p>$9</p>")})
        said = self.measure(own=None, rivals=(("Tarn", "https://tarn.example/"), ("Fell", FELL)))
        self.assertIn(f"followed its link to {TARN}, which led to https://tarn.example/plans", self.site("Tarn")["notes"][0])
        self.assertIn("6 requests: 2 robots.txt, 2 pages, 1 link followed, 1 redirect followed.", said)
        self.assertEqual(len(self.sent), 6)

    def test_where_the_pages_were_read_from(self):
        self.state()
        self.assertIn("Pages read from this computer, country not given.", self.text(pb.FOUND_MD))
        self.measure("--force", "--country", "Bangladesh")
        self.assertIn("Pages read from: Bangladesh.", self.text(pb.FOUND_MD))

    def test_a_home_page_with_a_price_is_the_page(self):
        self.web["https://tarn.example/"] = page("<a href='/pricing'>Pricing</a><p>$9</p>")
        self.assertEqual(self.state("https://tarn.example/")["url"], "https://tarn.example/")

    def test_a_closed_pricing_page_behind_a_home_page_closes_the_site(self):
        self.web.update({"https://tarn.example/": page("<a href='/pricing'>Pricing</a>"), "https://tarn.example/robots.txt": answer("User-agent: *\nDisallow: /pricing")})
        site = self.state("https://tarn.example/")
        self.assertEqual((site["state"], site["views"]), (pb.CLOSED, []))

    def test_a_page_drawn_by_a_script(self):
        self.web[TARN] = "<html><title>Pricing</title><body><div id='root'></div></body></html>"
        self.assertEqual(self.state()["state"], pb.NEEDS_SCRIPT)
        self.assertIn("needs a look", self.text(pb.FOUND_MD))


    def test_a_page_that_only_points_to_sales_is_read(self):
        self.web[TARN] = "<title>Pricing</title><body><h1>Pricing</h1><p>Contact us for a quote</p><a href='/demo'>Request a demo</a></body>"
        self.assertEqual(self.state()["state"], pb.READ)
        found = self.text(pb.FOUND_MD)
        self.assertIn('**Tarn** shows no price, and has words that point to sales (view page, line 2: "Contact us for a quote")', found)
        self.assertNotIn("Signs of a script", found)
        self.assertNotIn("needs a look", found)

    def test_a_long_page_without_a_price_or_words_for_sales(self):
        self.web[TARN] = page("<h1>Plans for teams</h1>")
        self.assertEqual(self.state()["state"], pb.READ)
        self.assertIn("none of the words for sales", self.text(pb.FOUND_MD))

    def test_one_robots_file_a_host(self):
        for given, other in (("tarn.example", "www.tarn.example"), ("www.tarn.example", "tarn.example")):
            with self.subTest(given):
                shutil.rmtree(self.out, ignore_errors=True)
                self.web = {f"https://{given}/robots.txt": redirect(f"https://{other}/robots.txt"), f"https://{given}/pricing": redirect(f"https://{other}/pricing"),
                            f"https://{other}/robots.txt": answer("User-agent: *\nDisallow: /shut"), f"https://{other}/pricing": page("<p>$9</p>")}
                self.sent.clear()
                self.assertEqual(self.state(f"https://{given}/pricing")["state"], pb.READ)
                self.assertEqual([u for u in self.sent if "tarn" in u], [f"https://{given}/robots.txt", f"https://{other}/robots.txt", f"https://{given}/pricing",
                                                                          f"https://{other}/pricing"])

    def test_a_closed_robots_file_behind_a_redirect_still_closes_the_page(self):
        self.web.update({"https://tarn.example/robots.txt": redirect("https://www.tarn.example/robots.txt"), TARN: page("<p>$9</p>"),
                         "https://www.tarn.example/robots.txt": answer("User-agent: *\nDisallow: /pricing")})
        self.assertEqual(self.state()["state"], pb.CLOSED)
        self.assertNotIn(TARN, self.sent)

    def test_the_address_of_a_site_that_was_not_read(self):
        self.web[TARN] = answer(status=500)
        self.state()
        found = self.text(pb.FOUND_MD)
        self.assertIn(f"Address given: {TARN}", found)
        self.assertIn(f"Address read: {FELL}", found)


class FetchAndLook(Folder):
    def setUp(self) -> None:
        super().setUp()
        self.web.update({OWN: page(card("Studio", "$29")), TARN: page(card("Basic", "$19")), FELL: answer(status=403)})
        self.measure()
        self.sent.clear()
        self.slept.clear()

    def look(self, text: str, *more, site="Tarn", view="yearly", seen="browser", name="look.txt"):
        return ["look", "--out", self.out, "--site", site, "--view", view, "--file", self.file(name, text), "--seen-in", seen, *more]

    def test_fetch(self):
        self.web["https://tarn.example/yearly"] = page(card("Basic", "$15"))
        args = ["fetch", "--out", self.out, "--site", "tarn", "--view", "Yearly", "--url", "https://tarn.example/yearly"]
        self.ok(*args)
        self.assertEqual([v["label"] for v in self.site("Tarn")["views"]], ["page", "yearly"])
        self.assertEqual(self.slept, [2.0, 2.0])
        self.assertIn("View `yearly`", self.text(pb.FOUND_MD))
        self.assertIn("$15", self.text("pages/tarn.yearly.txt"))
        self.assertIn("replaces the earlier view", self.ok(*args))

    def test_fetch_refusals(self):
        def fetch(url, site="Tarn", view="yearly"):
            return self.refused("fetch", "--out", self.out, "--site", site, "--view", view, "--url", url)
        self.assertIn("another host", fetch("https://fell.example/x"))
        self.assertIn("refused this tool", fetch("https://fell.example/x", site="Fell"))
        self.assertEqual(self.sent, [])
        self.assertIn("404", fetch("https://tarn.example/none"))
        self.assertIn("No site", fetch("https://tarn.example/x", site="Nobody"))
        self.assertIn("--view", fetch("https://tarn.example/x", view="a b"))
        self.web["https://tarn.example/robots.txt"] = answer("User-agent: *\nDisallow: /shut")
        self.assertIn("closed by robots.txt", fetch("https://tarn.example/shut"))
        self.assertNotIn("https://tarn.example/shut", self.sent)

    def test_look_text_and_html(self):
        self.ok(*self.look("Basic\n$15 per month\n", "--country", "Denmark", "--note", "switch on yearly"))
        view = self.site("Tarn")["views"][1]
        self.assertEqual((view["source"], view["country"], view["note"], view["kind"], view["mentions"][0]["value"]), ("browser", "Denmark", "switch on yearly", "text", 15))
        self.ok(*self.look("<html><body><h2>Basic</h2><p>$14</p></body></html>", view="saved"))
        self.assertEqual(self.site("Tarn")["views"][2]["outline"][0]["text"], "Basic")
        self.assertEqual(self.sent, [])

    def test_stamps(self):
        def read_at(label):
            return next(v["read_at"] for v in self.site("Tarn")["views"] if v["label"] == label)
        self.assertEqual(read_at("page"), "2026-12-29")
        self.assertEqual(self.json(pb.PAGES_FILE)["made_at"], "2026-12-29")
        local = NOW.astimezone().strftime("%Y-%m-%d %H:%M %z")
        self.assertRegex(local, r"^\d{4}-\d\d-\d\d \d\d:\d\d [+-]\d{4}$")
        self.ok(*self.look("$9", view="a"))
        self.assertEqual(read_at("a"), local)
        self.ok(*self.look("$9", "--today", "2026-12-31", view="a"))
        self.assertEqual(read_at("a"), "2026-12-31")
        args = ["fetch", "--out", self.out, "--site", "Tarn", "--view", "b", "--url", TARN]
        self.ok(*args, "--today", "2026-12-30")
        self.assertEqual(read_at("b"), "2026-12-30")
        self.ok(*args)
        self.assertEqual(read_at("b"), local)
        self.sent.clear()
        self.assertIn("--today", self.refused(*args, "--today", "soon"))
        self.assertIn("--today", self.refused(*self.look("$9", "--today", "soon")))
        self.assertEqual(self.sent, [])

    def test_the_day_on_which_a_page_was_seen(self):
        def source():
            return pb.view_source(self.site("Tarn")["views"][1])
        self.ok(*self.look("$9", "--seen-on", "2026-12-20", "--today", "2026-12-29", "--country", "Denmark"))
        self.assertEqual(source(), "seen in a browser, seen on 2026-12-20, from Denmark")
        self.ok(*self.look("$9", "--today", "2026-12-29", seen="owner"))
        self.assertEqual(source(), "pasted by a person, stored on 2026-12-29, country not given")
        self.assertIn("--seen-on soon is not a date", self.refused(*self.look("$9", "--seen-on", "soon")))
        self.assertIn("is later than", self.refused(*self.look("$9", "--seen-on", "2026-12-30", "--today", "2026-12-29")))

    def test_a_side_of_the_switch_with_its_own_address(self):
        switch = ("<a href='/pricing'>Monthly</a><a href='/pricing?billing=yearly&x=$(ls)'>Yearly (2 months free)</a><a href='https://pay.example/q'>Quarterly</a>"
                  "<a href='/news'>Annual report</a>")
        self.web[TARN] = page(switch + card("Basic", "$19"))
        self.measure("--force")
        found = self.text(pb.FOUND_MD)
        first = found.split("| State | Next |")[0]
        address = "https://tarn.example/pricing?billing=yearly&x=$(ls)"
        self.assertIn(f"Yearly (2 months free): a link to {address}", found)
        self.assertIn(f"--site Tarn --view yearly --url '{address}'`", first)
        self.assertIn('the side "Quarterly" of its billing switch leads to another host, https://pay.example/q. This run does not read it.', first)
        self.assertNotIn("Annual report", first)
        self.assertEqual(first.count("pricing_benchmark.py"), 1)
        self.web[address] = page(card("Basic", "$15"))
        self.ok("fetch", "--out", self.out, "--site", "Tarn", "--view", "yearly", "--url", address)
        self.assertNotIn("has its own address", self.text(pb.FOUND_MD))

    def test_the_words_of_a_billing_side(self):
        for text, label in (("Yearly", "yearly"), ("Annual billing", "yearly"), ("Billed annually (save 20%)", "yearly"), ("Yearly Save 20%", "yearly"),
                            ("Pay monthly", "monthly"), ("Annually 2 months free", "yearly")):
            self.assertEqual(pb.side_label(text), label)
        for text in ("Annual report", "Monthly newsletter", "Our yearly review"):
            self.assertFalse(pb.is_billing_side({"text": text, "url": "https://a.example/"}))

    def test_a_currency_switch_is_named_first(self):
        self.web[TARN] = page("<select><option>EUR</option><option>USD</option></select>" + card("Basic", f"19 {EURO}"))
        self.measure("--force")
        self.assertIn("**Tarn** offers these currencies: EUR, USD. From here it shows EUR. ", self.text(pb.FOUND_MD))

    def test_a_page_whose_prices_came_from_looks(self):
        self.web[TARN] = "<title>Pricing</title><div id='root'></div>"
        self.measure("--force")
        self.assertIn("**Tarn** needs a look", self.text(pb.FOUND_MD))
        self.ok(*self.look("Nothing here"))
        self.assertIn("also not in what was stored with look", self.text(pb.FOUND_MD))
        self.ok(*self.look("Basic $9"))
        self.ok(*self.look("Basic $8", view="other"))
        first = self.text(pb.FOUND_MD).split("| State | Next |")[0]
        self.assertIn("They come from 2 looks (view yearly and other)", first)
        self.assertNotIn("in a browser", first)

    def test_too_many_views(self):
        for label in ("a", "b", "c"):
            self.ok(*self.look("$1", view=label))
        self.assertIn("4 is the most", self.refused(*self.look("$1", view="d")))
        self.ok(*self.look("$2", view="c"))

    def test_a_long_look_is_cut(self):
        self.assertIn("were kept", self.ok(*self.look("word " * 20 + "\n" + ("line of text\n" * 6000))))
        self.assertLessEqual(sum(len(line["text"]) for line in self.site("Tarn")["views"][1]["lines"]), pb.MAX_LOOK_CHARS)

    def test_a_browser_may_not_open_what_said_no(self):
        self.assertIn("--seen-in owner", self.refused(*self.look("$9", site="Fell")))
        self.ok(*self.look("Rock\n$9 per month", site="Fell", seen="owner"))
        self.assertEqual(self.json(pb.PLANS_FILE)["sites"][2]["skip"], "")

    def test_a_browser_may_not_open_an_unread_address(self):
        self.assertIn("Run fetch", self.refused(*self.look("$9", "--url", "https://tarn.example/other")))
        self.ok(*self.look("$9", "--url", TARN + "?billing=yearly"))

    def test_a_site_that_was_not_read(self):
        self.web["https://fell.example/robots.txt"] = answer(status=500)
        self.measure("--force")
        self.assertIn("was not read", self.refused(*self.look("$9", site="Fell")))

    def test_files_that_do_not_fit(self):
        self.assertIn("holds no text", self.refused(*self.look("  \n")))
        self.assertIn("Cannot read", self.refused("look", "--out", self.out, "--site", "Tarn", "--view", "x", "--file", os.path.join(self.dir, "none"), "--seen-in", "owner"))


# ---------------------------------------------------------------------------
# finalize
# ---------------------------------------------------------------------------

class Bench(Folder):
    """Three sites with the same simple page. A test changes what it needs."""

    PAGES = {
        "Lumo": (OWN, card("Solo", "$10", "$8", ["3 users"]) + card("Studio", "$30", "$25", ["10 users"])),
        "Tarn": (TARN, card("Basic", "$12", "$9", ["5 users"]) + card("Team", "$40", "$30", ["Unlimited users"])),
        "Fell": (FELL, card("Rock", "$14", "$12", ["4 users"]) + card("Ridge", "$50", "$40", ["20 users"])),
    }
    ROWS = {
        "Lumo": [row("Solo", 10, "$10"), row("Solo", 8, "$8", "yearly"), row("Studio", 30, "$30"), row("Studio", 25, "$25", "yearly")],
        "Tarn": [row("Basic", 12, "$12"), row("Basic", 9, "$9", "yearly"), row("Team", 40, "$40"), row("Team", 30, "$30", "yearly")],
        "Fell": [row("Rock", 14, "$14"), row("Rock", 12, "$12", "yearly"), row("Ridge", 50, "$50"), row("Ridge", 40, "$40", "yearly")],
    }

    def start(self, pages: dict | None = None, rows: dict | None = None, *more, out: str = "", top: dict | None = None, own: bool = True, extra: str = "",
              heads: dict | None = None, **sites) -> None:
        """Measure and fill in. `pages` and `rows` replace those of a site, and `extra` is added to every page."""
        for name, (url, body) in self.PAGES.items():
            self.web[url] = page((pages or {}).get(name, body) + extra, head=(heads or {}).get(name, ""))
        self.measure(*more, own=OWN if own else None, out=out)
        self.fill({**self.ROWS, **(rows or {})}, top, out, **sites)

    def problem(self) -> str:
        err = self.refused("finalize", "--out", self.out)
        self.assertFalse(os.path.exists(os.path.join(self.out, pb.RESULT_FILE)))
        return err

    def own_rows(self, **changes) -> dict:
        """The own rows, with the first one changed."""
        rows = copy.deepcopy(self.ROWS["Lumo"])
        rows[0].update(changes)
        return {"Lumo": rows}

    def facts(self, name: str = "Lumo") -> dict:
        return next(f for f in self.result()["sites"] if f["site"] == name)


class Refusals(Bench):
    def check(self, *words, **changes) -> None:
        self.start(rows=self.own_rows(**changes))
        err = self.problem()
        self.assertIn("Lumo / ", err)
        for word in words:
            self.assertIn(word, err)

    def test_the_file_itself(self):
        self.start(top={"run": {"fingerprint": "other"}})
        self.assertIn("fingerprint", self.problem())

    def test_sites_missing_unknown_twice_or_empty(self):
        self.start()
        plans = self.json(pb.PLANS_FILE)
        plans["sites"][1]["site"] = "Nobody"
        plans["sites"].append(copy.deepcopy(plans["sites"][0]))
        plans["sites"][2]["plans"] = []
        pb.save_json(os.path.join(self.out, pb.PLANS_FILE), plans)
        err = self.problem()
        for words in ('names "Nobody"', "Tarn: it is missing", "Lumo: it stands twice", "Fell: it has a view and no row"):
            self.assertIn(words, err)

    def test_a_site_without_a_view_needs_its_skip(self):
        self.web["https://fell.example/robots.txt"] = answer(status=500)
        self.start(rows={"Fell": []}, Fell={"skip": ""})
        self.assertIn("Fell: nothing was read from it", self.problem())

    def test_values_outside_their_list(self):
        self.check('`kind` is "bundle"', kind="bundle")
        self.fill(self.own_rows(billed="weekly"))
        self.assertIn('`billed` is "weekly"', self.problem())
        self.fill(self.own_rows(per="week"))
        self.assertIn('`per` is "week"', self.problem())
        self.fill(self.own_rows(unit="team"))
        self.assertIn('`unit` is "team"', self.problem())
        self.fill(self.ROWS, Lumo={"tax": "maybe"})
        self.assertIn('`tax` is "maybe"', self.problem())
        self.fill(self.own_rows(view="yearly"), Lumo={"tax": "not said"})
        self.assertIn('`view` is "yearly"', self.problem())

    def test_a_plan_name(self):
        self.check('the plan name "Solar" was not found in view page', plan="Solar")

    def test_a_price_as_shown(self):
        self.check('"$1" was not found', price=1, price_as_shown="$1")

    def test_a_price_that_is_not_the_number(self):
        self.check("`price` is 11", 'reads as 10', price=11)

    def test_two_prices_in_one_cell(self):
        self.start({"Lumo": card("Solo", "$10 $8") + card("Studio", "$30", "$25")}, self.own_rows(price_as_shown="$10 $8"))
        self.assertIn("holds 2 amounts", self.problem())

    def test_currency(self):
        self.start(Lumo={"currency": ""})
        self.assertIn("a price and no currency", self.problem())
        self.fill(Lumo={"currency": "usd"})
        self.assertIn("three capital letters", self.problem())

    def test_no_price(self):
        self.check("`price_words` is empty", price=None, price_as_shown="")
        self.fill(self.own_rows(price=None, price_as_shown="", price_words="Ask us"))
        self.assertIn('`price_words` "Ask us" was not found', self.problem())
        self.fill(self.own_rows(published=False))
        self.assertIn("`published` is false", self.problem())
        self.fill(self.own_rows(free=True))
        self.assertIn("A free plan costs 0", self.problem())

    def test_words_that_the_view_does_not_hold(self):
        for field in ("trial_words", "highlight", "cta", "unit_words"):
            with self.subTest(field):
                shutil.rmtree(self.out, ignore_errors=True)
                self.check(f'`{field}` "Zebra" was not found', **{field: "Zebra"})
        shutil.rmtree(self.out)
        self.check('the term "Zebra" was not found', terms=["Zebra"])

    def test_trial_days(self):
        self.check("holds no such number", trial_days=99, trial_words="Start now")
        self.fill(self.own_rows(trial_days=3))
        self.assertIn("`trial_words` is empty", self.problem())

    def test_limits(self):
        self.check("not in `limit_labels`", '"9 users" was not found', limits=[limit("Users", "9 users", 9)])
        self.fill(self.own_rows(limits=[limit("Users", "3 users", 4)]), {"limit_labels": ["Users"]})
        self.assertIn('the value 4, and "3 users" reads as 3', self.problem())
        self.fill(self.own_rows(limits=[limit("Users", "3 users", "unlimited")]))
        self.assertIn('says neither "unlimited"', self.problem())

    def test_a_limit_written_with_k_or_m(self):
        self.start({"Lumo": card("Solo", "$10", "$8", ["10k emails", "2M events", "No limit on files", "Priority help"]) + card("Studio", "$30", "$25")},
                   self.own_rows(limits=[limit("A", "10k emails", 10000), limit("A", "2M events", 2000000), limit("A", "No limit on files", "unlimited"),
                                         limit("A", "Priority help")]), top={"limit_labels": ["A"]})
        self.assertEqual(len(self.result()["limits"]), 4)

    def test_periods(self):
        self.check("billed` monthly with a price `per` year", per="year")
        self.fill(self.own_rows(billed="once"))
        self.assertIn("`billed` once", self.problem())
        rows = copy.deepcopy(self.ROWS["Lumo"])
        rows[1]["billed"] = "monthly"
        self.fill({"Lumo": rows})
        self.assertIn("2 rows have this plan", self.problem())

    def test_words_of_a_site(self):
        self.start(Lumo={"no_prices": "Prices on request", "stated_saving": 77, "puts_first": "Trusted by 900 teams"})
        err = self.problem()
        for words in ('`no_prices` says "Prices on request"', "`no_prices` is filled", "`stated_saving` is 77", "`puts_first` holds the figure 900"):
            self.assertIn(words, err)
        self.fill(self.own_rows(note="Costs 77 with extras"), Lumo={"no_prices": "", "stated_saving": None, "puts_first": ""})
        self.assertIn("`note` holds the figure 77", self.problem())

    def test_read_again(self):
        self.start(Tarn={"read_again": False})
        self.assertIn('Tarn: "read_again" is false', self.problem())

    def test_fields_the_tool_does_not_know(self):
        self.start(rows=self.own_rows(highlite="Start now", limits=[{**limit("Users", "3 users", 3), "valeu": 3}]), Tarn={"taxes": "included"},
                   top={"limit_labels": ["Users"], "market_": "x", "moves": [{"move": "a", "kind": "say", "why": "b", "first_step": "c", "rests_on": ["Lumo"], "whatch": "d"}]})
        err = self.problem()
        for words in ('Lumo / Solo (monthly): "highlite" is no field of a row', '"valeu" is no field of a limit', 'Tarn: "taxes" is no field of a site',
                      'move 1: "whatch" is no field of a move', '"market_" is no field of the file', "trial_words, highlight, cta", "5 problems"):
            self.assertIn(words, err)

    def test_fields_the_tool_wrote(self):
        self.start(Lumo={"role": "rival"}, Tarn={"state": "error"}, Fell={"site": "fell"})
        plans = self.json(pb.PLANS_FILE)
        plans["run"]["made"] = "2020-01-01"
        pb.save_json(os.path.join(self.out, pb.PLANS_FILE), plans)
        err = self.problem()
        for words in ("Lumo: `role` is", "Tarn: `state` is", "Fell: `site` is", "`run` was changed", "4 problems"):
            self.assertIn(words, err)
        self.assertEqual(err.count("Leave this as the tool wrote it"), 4)

    def test_every_problem_is_listed_at_once(self):
        self.start(rows=self.own_rows(plan="Solar", price=11, cta="Zebra"), Tarn={"tax": "maybe"}, top={"moves": [{"kind": "guess"}]})
        err = self.problem()
        for words in ("Solar", "`price` is 11", "Zebra", "maybe", '`kind` is "guess"', f"{err.count(chr(10) + '- ')} problems", "checked once the rows are right"):
            self.assertIn(words, err)

    def test_wrong_types_are_refused_and_do_not_crash(self):
        self.start(rows={"Lumo": [{"plan": 5, "price": "10", "terms": "x", "limits": [1], "published": "yes", "billed": ["monthly"], "trial_days": "3"}]},
                   Tarn={"plans": "none"}, Fell={"skip": 3, "stated_saving": "20"}, top={"limit_labels": "Users", "ask": 1, "moves": [1]})
        self.assertGreater(self.problem().count("\n- "), 10)


class Moves(Bench):
    def move(self, **changes) -> dict:
        return {"move": "Name the unit", "kind": "say", "why": "The page does not name it", "rests_on": ["Lumo / Solo"], "first_step": "Add 3 words", **changes}

    def with_moves(self, *moves) -> str:
        self.start(top={"moves": list(moves)})
        return self.problem()

    def test_a_good_move(self):
        self.start(top={"moves": [self.move(why="Solo costs $10, or $8 billed yearly, 20% less", rests_on=["lumo / solo"]),
                                  self.move(kind="test", watch="Sign-ups for 4 weeks", rests_on=["Tarn", "G4", "Fell / Rock"], why="Tarn starts at 12 and Fell at 14")]})
        self.assertEqual(len(self.result()["moves"]), 2)
        self.assertEqual(self.csv(pb.MOVES_CSV)[1]["rests_on"], "Tarn; G4; Fell / Rock")

    def test_what_a_move_lacks(self):
        err = self.with_moves({}, self.move(kind="test"), self.move(rests_on=["Lumo / Solar", "G2", "Nobody"]))
        for words in ("move 1: `move` is empty", "move 1: `why` is empty", "move 1: `first_step` is empty", "move 1: `kind`", "move 1: it has no `rests_on`",
                      "move 2: it is a test", 'move 3: it rests on "Lumo / Solar"', 'move 3: it rests on "G2"', 'move 3: it rests on "Nobody"'):
            self.assertIn(words, err)

    def test_a_figure_that_nothing_holds(self):
        err = self.with_moves(self.move(why="It costs 12"), self.move(move="Go to 99"))
        self.assertIn("move 1: `why` holds the figure 12", err)
        self.assertIn("move 2: `move` holds the figure 99", err)

    def test_more_than_ten(self):
        self.assertIn("11 moves", self.with_moves(*[self.move()] * 11))


class Arithmetic(Bench):
    def test_per_month_per_year_and_saving(self):
        body = card("Solo", "$29") + "<h2>Studio</h2><p>$290 a year</p><p>$25 once</p>"
        self.start({"Lumo": body}, {"Lumo": [row("Solo", 29, "$29"), row("Solo", 290, "$290", "yearly", "year"), row("Studio", 25, "$25", "once", "once")]})
        rows = self.result()["plans"][:3]
        self.assertEqual([(r["per_month"], r["per_year"], r["worked_out"]) for r in rows], [(29, 348, "per year"), (24.17, 290, "per month"), (None, None, "")])
        self.assertEqual((rows[1]["saving"]["percent"], rows[1]["saving"]["months"]), (16.7, 2.0))
        self.assertIsNone(rows[0]["saving"])

    def test_no_saving_across_units_or_currencies(self):
        for change in ({"unit": "flat"}, {"currency": "EUR"}):
            self.assertIsNone(pb.saving_of(row("A", 10, "$10", currency="USD"), {**row("A", 8, "$8", "yearly", currency="USD"), **change}))
        self.assertEqual(pb.saving_of(row("A", 10, currency="USD"), row("A", 12, billed="yearly", currency="USD"))["percent"], -20)

    def test_entry_dearest_place_order(self):
        body = card("Free", "$0") + card("Solo", "$19", extra="<p>Most popular</p>") + card("Big", cta="Contact sales") + card("Studio", "$49")
        self.start({"Lumo": body}, {"Lumo": [
            row("Studio", 49, "$49"), row("Free", 0, "$0", free=True), row("Solo", 19, "$19", highlight="Most popular"),
            row("Big", billed="", per="", unit="", price_words="Contact sales", published=False), row("Extra", 9, "$49", kind="add-on")][:4]})
        facts = self.facts()
        self.assertEqual((facts["entry"]["plan"], facts["dearest"]["plan"], facts["highlight_place"], facts["order"]), ("Solo", "Studio", "2 of 4", "cheapest first"))
        self.assertEqual((facts["plans"], facts["plans_with_price"], facts["not_published"], facts["free_plan"], facts["prices_ending_in_9"]), (4, 3, ["Big"], True, 2))

    def test_the_entry_price_of_a_page_with_yearly_billing_only(self):
        self.start(rows={"Lumo": [row("Solo", 8, "$8", "yearly"), row("Studio", 25, "$25", "yearly")]})
        self.assertEqual((self.facts()["entry"]["billed"], self.facts()["entry"]["price"]), ("yearly", 8))
        self.assertIn("another billing view", self.result()["comparison"]["not_compared"][0]["why"])

    def places(self, body: str, *plans) -> list:
        shutil.rmtree(self.out, ignore_errors=True)
        self.start({"Lumo": body}, {"Lumo": list(plans)})
        return [r["place"] for r in self.result()["plans"][:len(plans)]] + [self.facts()["order"]]

    def test_the_place_of_a_plan_named_in_the_headline(self):
        start, salon, chain = row("Start", 10, "$10"), row("Salon", 20, "$20"), row("Chain", 30, "$30")
        headline = "<h1>Pricing that grows with your salon</h1>"
        self.assertEqual(self.places(headline + card("Start", "$10") + card("Salon", "$20") + card("Chain", "$30"), start, salon, chain),
                         ["1 of 3", "2 of 3", "3 of 3", "cheapest first"])
        # The name with its badge, in one line.
        badge = headline + card("Start", "$10") + "<h2>Salon <span>Most popular</span></h2><p>$20</p>" + card("Chain", "$30")
        self.assertEqual(self.places(badge, start, {**salon, "highlight": "Most popular"}, chain)[1], "2 of 3")
        # Only headings that begin with the name, and a name that no line has alone.
        longer = headline + "<h2>Start plan</h2><p>$10</p><h2>Salon plan</h2><p>$20</p><h2>Chain plan</h2><p>$30</p>"
        self.assertEqual(self.places(longer, start, salon, chain)[1], "2 of 3")

    def test_the_place_of_plans_in_one_table_row(self):
        table = ("<p>Chain stores love us</p><table><tr><th></th><th>Start</th><th>Salon Most popular</th><th>Chain</th></tr>"
                 "<tr><td>Price</td><td>$10</td><td>$20</td><td>$30</td></tr></table>")
        self.assertEqual(self.places(table, row("Chain", 30, "$30"), row("Salon", 20, "$20", highlight="Most popular"), row("Start", 10, "$10")),
                         ["3 of 3", "2 of 3", "1 of 3", "cheapest first"])

    def test_the_place_of_a_name_over_two_lines(self):
        text = pb.ViewText(view_of("<p>One</p><p>Small</p><p>Studio</p><p>Big</p>"))
        self.assertEqual((text.place("Small Studio", []), text.place("Big", [])), ((1, 0, 0), (3, 0, 0)))

    def test_a_site_without_a_plan_row(self):
        self.start({"Tarn": "<h1>Pricing</h1><p>Contact sales</p>"}, {"Tarn": []}, Tarn={"no_prices": "Contact sales", "tax": ""})
        facts = self.facts("Tarn")
        self.assertEqual([facts[k] for k in ("free_plan", "trial", "prices_ending_in_9", "order", "highlighted")], [None, None, None, "", []])
        sheet = self.csv(pb.SITES_CSV)[1]
        self.assertEqual([sheet[k] for k in ("free_plan", "trial", "highlighted", "order", "prices_ending_in_9", "not_published")], [""] * 5 + ["no price published"])
        self.assertIn("| Tarn | 0 | 0 |  |  |  |  |  | no price published |  |  |  |", self.text(pb.RESULT_MD))

    def test_prices_that_end_in_9(self):
        for price in (29, 29.0, 4.99, 0.49, 0.0009, 1299):
            self.assertTrue(pb.ends_in_nine(price), price)
        for price in (29.9, 29.5, 290, 0, 0.5, 9.95):
            self.assertFalse(pb.ends_in_nine(price), price)

    def test_a_usage_fee_beside_the_entry_price(self):
        body = self.PAGES["Lumo"][1] + "<h2>Per booking</h2><p>$0.40 per booking</p>"
        self.start({"Lumo": body}, {"Lumo": self.ROWS["Lumo"] + [row("Per booking", 0.4, "$0.40", kind="add-on", unit="usage", unit_words="per booking")]})
        self.assertEqual(self.facts()["entry"]["price"], 10)
        self.assertEqual(self.csv(pb.SITES_CSV)[0]["units"], "seat, plus usage")
        self.assertEqual(self.csv(pb.SITES_CSV)[1]["units"], "seat")
        self.assertEqual(self.text(pb.RESULT_MD).count("plus Per booking: $0.40 per booking"), 2)

    def test_a_free_plan_shows_no_empty_words(self):
        body = "<h2>Seed</h2><p>Free</p>" + self.PAGES["Lumo"][1]
        self.start({"Lumo": body}, {"Lumo": [row("Seed", 0, "Free", billed="other", per="not said", unit="not said", free=True)] + self.ROWS["Lumo"]})
        codes = [f["code"] for f in self.result()["findings"]]
        self.assertFalse({"G2", "G3"} & set(codes))
        line = next(line for line in self.text(pb.RESULT_MD).splitlines() if line.startswith("| Lumo | Seed |"))
        self.assertNotRegex(line, "other|not said")

    def test_only_one_side_of_a_switch(self):
        """Lumo and Fell have monthly rows only. Fell has a switch, so nobody knows whether it has a yearly price."""
        rows = {"Lumo": self.ROWS["Lumo"][::2], "Fell": self.ROWS["Fell"][::2]}
        self.start({"Fell": "<button>Monthly</button><button>Yearly</button>" + self.PAGES["Fell"][1]}, rows)
        self.assertFalse({"D4", "D10"} & {f["code"] for f in self.result()["findings"]})
        self.assertIn("monthly (the other side of the switch was not read)", self.text(pb.RESULT_MD))
        self.assertTrue([c for c in self.result()["cautions"] if c.startswith("Fell: the page has a billing switch")])
        self.start({}, {**rows, "Fell": self.ROWS["Fell"]}, "--force")
        self.assertIn("D4", {f["code"] for f in self.result()["findings"]})

    def test_the_other_side_was_read_and_has_no_rows(self):
        self.start({"Fell": "<button>Yearly</button>" + self.PAGES["Fell"][1]}, {"Fell": self.ROWS["Fell"][::2]})
        self.ok("look", "--out", self.out, "--site", "Fell", "--view", "yearly", "--file", self.file("l.txt", "Rock $12"), "--seen-in", "browser")
        self.result()
        self.assertIn("monthly (the other side of the switch is not in the rows)", self.text(pb.RESULT_MD))

    def test_order_words(self):
        self.assertEqual([pb.order_word(c) for c in ([1, 2, 3], [3, 2], [1, 3, 2], [1], [2, 2])], ["cheapest first", "dearest first", "mixed", "", ""])

    def test_places_across_sites(self):
        self.start()
        comparison = self.result()["comparison"]
        self.assertEqual((comparison["own_place"], comparison["own_saving_place"]), ("1 of 3", "1 of 3"))         # 20%, 20% and 25%
        self.assertEqual([s["site"] for s in comparison["groups"][0]["sites"]], ["Lumo", "Tarn", "Fell"])

    def test_prices_that_differ_in_kind_are_never_compared(self):
        def flat(name, **change):
            return {name: [{**r, **change} for r in self.ROWS[name]]}
        for change, why in (({"currency": "EUR"}, "another currency"), ({"unit": "flat"}, "another unit"), ({"unit": "not said"}, "does not name the unit")):
            with self.subTest(why):
                shutil.rmtree(self.out, ignore_errors=True)
                self.start(rows={**flat("Tarn", **change), **flat("Fell", **change)})
                comparison = self.result()["comparison"]
                self.assertEqual(comparison["own_place"], "")
                self.assertEqual([why in n["why"] for n in comparison["not_compared"]], [True, True])
                self.assertNotIn("D3", [f["code"] for f in self.result()["findings"]])

    def test_usage_prices_need_the_same_unit_words(self):
        base = {"unit": "usage", "unit_words": "per 1,000 emails", "currency": "USD", "billed": "monthly"}
        self.assertEqual(pb.why_apart(base, dict(base), "Tarn"), "")
        self.assertIn("another unit", pb.why_apart(base, {**base, "unit_words": "per GB"}, "Tarn"))

    def test_a_run_of_rivals_only(self):
        self.start(own=False)
        result = self.result()
        self.assertEqual((result["findings"], len(result["comparison"]["groups"]), result["comparison"]["own_place"]), ([], 1, ""))


class GapFindings(Bench):
    def codes(self) -> list:
        return [f["code"] for f in self.result()["findings"]]

    def test_a_plain_page_has_few(self):
        self.start(extra="<p>All prices in USD.</p>", Lumo={"tax": "included"})
        self.assertEqual([c for c in self.codes() if c[0] == "G"], [])

    def test_g1_no_price(self):
        self.start({"Lumo": card("Solo", cta="Contact sales")}, {"Lumo": [row("Solo", billed="", per="", unit="", price_words="Contact sales", published=False)]})
        self.assertIn("Your page publishes no price above 0. 2 of 2 rivals", self.finding("G1")["finding"])
        self.fill({"Lumo": []}, Lumo={"no_prices": "Contact sales", "tax": ""})
        self.assertIn("G1", self.codes())

    def test_g2_g3_what_the_price_is_for(self):
        self.start(rows=self.own_rows(per="not said", unit="not said", billed="other"))
        self.assertIn("Solo", self.finding("G2")["finding"])
        self.assertIn("Solo", self.finding("G3")["finding"])

    def test_g4_currency_and_g5_tax(self):
        self.start()
        self.assertIn("G4", self.codes())
        self.assertIn("G5", self.codes())

    def test_g6_the_stated_saving(self):
        self.start(extra="<p>Save 35%. Save 21%</p>", Lumo={"stated_saving": 35})
        self.assertIn("states a saving of 35%", self.finding("G6")["finding"])
        self.fill(Lumo={"stated_saving": 21})
        self.assertIsNone(self.finding("G6"))

    def test_g7_yearly_is_no_cheaper(self):
        self.start({"Lumo": card("Solo", "$10", "$10") + card("Studio", "$30", "$25")},
                   {"Lumo": [row("Solo", 10, "$10"), row("Solo", 10, "$10", "yearly"), row("Studio", 30, "$30"), row("Studio", 25, "$25", "yearly")]})
        self.assertEqual(self.finding("G7")["finding"], "Solo costs 10 a month either way.")
        self.assertIn("| no saving |", self.text(pb.RESULT_MD))
        self.start({}, None, "--force")
        self.assertIsNone(self.finding("G7"))

    def test_g7_yearly_is_dearer(self):
        self.start({"Lumo": card("Solo", "$10", "$10") + card("Studio", "$45", "$50")},
                   {"Lumo": [row("Solo", 10, "$10"), row("Solo", 10, "$10", "yearly"), row("Studio", 45, "$45"), row("Studio", 50, "$50", "yearly")]})
        self.assertEqual(self.finding("G7")["finding"], "Solo costs 10 a month either way. Studio costs 50 a month billed yearly and 45 billed monthly.")
        self.assertIn("| 11.1% more |", self.text(pb.RESULT_MD))
        self.assertEqual(self.csv(pb.PLANS_CSV)[3]["saving_percent"], "-11.1")

    def test_g4_and_words_that_name_the_currency(self):
        self.start(extra="<p>All prices in US dollars.</p>")
        self.assertIsNone(self.finding("G4"))

    def test_g8_markup(self):
        def head(price):
            return {"Lumo": f"<script type='application/ld+json'>{{\"@type\": \"Offer\", \"price\": \"{price}\"}}</script>"}
        self.start(heads=head("99.00"))
        self.assertEqual(self.finding("G8")["figures"], {"prices in the markup only": ["99"]})
        self.start({}, None, "--force", heads=head("10.00"))
        self.assertIsNone(self.finding("G8"))

    def test_g8_a_meta_tag_is_no_structured_data(self):
        tag = "<meta property='product:price:amount' content='99'>"
        self.start(heads={"Lumo": tag})
        found = self.finding("G8")
        self.assertIn("product:price meta tag", found["finding"])
        self.assertEqual(found["basis"], "fact. The tag and the page show different prices")
        self.start({}, None, "--force", heads={"Lumo": "<script type='application/ld+json'>{\"@type\": \"Offer\", \"price\": 98}</script>" + tag})
        both = [f for f in self.result()["findings"] if f["code"] == "G8"]
        self.assertEqual([f["figures"]["prices in the markup only"] for f in both], [["98"], ["99"]])
        self.assertIn("say not to mark up content that the page does not show to the reader", both[0]["basis"])

    def test_g9_prices_from_a_look(self):
        self.start({"Lumo": "<h1>Pricing</h1>"}, {"Lumo": [row("Solo", 10, "$10", view="seen")]})
        self.ok("look", "--out", self.out, "--site", "Lumo", "--view", "seen", "--file", self.file("l.txt", "Solo\n$10 a month"), "--seen-in", "browser")
        self.assertIn("G9", self.codes())
        self.assertTrue(self.facts()["look_used"])
        self.assertTrue([c for c in self.result()["cautions"] if "seen in a browser" in c])

    def test_g10_crossed_out_and_g11_from(self):
        self.start({"Lumo": "<p><del>$15</del></p>" + self.PAGES["Lumo"][1]}, self.own_rows(starts_at=True))
        self.assertIn("$15", self.finding("G10")["finding"])
        self.assertIn("Solo", self.finding("G11")["finding"])


class DifferenceFindings(Bench):
    """Each finding fires once and stays silent once."""

    def both(self, code: str, words: str, rivals: dict, pages: dict | None = None, **sites) -> dict:
        self.start()
        self.assertIsNone(self.finding(code))
        self.start(pages or {}, rivals, "--force", **sites)
        found = self.finding(code)
        self.assertIsNotNone(found, code)
        self.assertIn(words, found["finding"])
        return found

    def changed(self, names=("Tarn", "Fell"), **changes) -> dict:
        found = {}
        for name in names:
            found[name] = copy.deepcopy(self.ROWS[name])
            found[name][0].update(changes)
        return found

    def with_plan(self, names, plan_row: dict, body: str) -> tuple:
        return ({n: self.ROWS[n] + [plan_row] for n in names}, {n: self.PAGES[n][1] + body for n in names})

    def test_d1_free_plan(self):
        rows, pages = self.with_plan(("Tarn", "Fell"), row("Seed", 0, "Free", billed="", per="", free=True), "<h2>Seed</h2><p>Free</p>")
        found = self.both("D1", "2 of 2 rivals have a free plan", rows, pages)
        self.assertEqual((found["kind"], found["figures"]), ("difference", {"rivals with it": 2, "rivals compared": 2}))
        rows, pages = self.with_plan(("Lumo",), row("Seed", 0, "Free", billed="", per="", free=True), "<h2>Seed</h2><p>Free</p>")
        self.start(pages, rows, "--force")
        self.assertIn("You have a free plan", self.finding("D1")["finding"])

    def test_d2_trial(self):
        pages = {n: self.PAGES[n][1] + "<p>14-day free trial</p>" for n in ("Tarn", "Fell")}
        self.both("D2", "Tarn 14 days; Fell 14 days", self.changed(trial_days=14, trial_words="14-day free trial"), pages)

    def test_half_of_the_rivals_is_not_most(self):
        self.start(rows=self.changed(("Tarn",), highlight="Start now"))
        self.assertIsNone(self.finding("D8"))

    def test_d3_entry_price(self):
        self.start({"Lumo": card("Solo", "$13")}, {"Lumo": [row("Solo", 13, "$13")]})
        self.assertIsNone(self.finding("D3"))
        self.start({}, None, "--force")
        self.assertIn("lowest of the 3", self.finding("D3")["finding"])
        self.start({"Lumo": card("Solo", "$70")}, {"Lumo": [row("Solo", 70, "$70")]}, "--force")
        self.assertIn("highest of the 3", self.finding("D3")["finding"])

    def test_d4_savings(self):
        self.both("D4", "your page gives none", {"Lumo": self.ROWS["Lumo"][::2]})
        self.start({"Lumo": card("Solo", "$10", "$5")}, {"Lumo": [row("Solo", 10, "$10"), row("Solo", 5, "$5", "yearly")]}, "--force")
        self.assertIn("is the highest: 50%", self.finding("D4")["finding"])

    def test_d5_number_of_plans(self):
        self.both("D5", "1 plan. The rivals have 2", {"Lumo": self.ROWS["Lumo"][:2]})

    def test_d6_unit(self):
        self.both("D6", "2 of 2 rivals price by seat", {"Lumo": [{**r, "unit": "flat"} for r in self.ROWS["Lumo"]]})

    def test_d7_limits(self):
        rows = {"Tarn": self.changed(("Tarn",), limits=[limit("Users", "5 users", 5)])["Tarn"], "Fell": self.changed(("Fell",), limits=[limit("Users", "4 users", 4)])["Fell"]}
        self.start(rows=rows, top={"limit_labels": ["Users"]})
        self.assertIn("Users (2 of 2)", self.finding("D7")["finding"])
        self.start({}, self.changed(("Lumo",), limits=[limit("Users", "3 users", 3)]), "--force", top={"limit_labels": ["Users"]})
        self.assertEqual(self.finding("D7")["kind"], "note")

    def test_d8_highlight(self):
        pages = {n: self.PAGES[n][1] + "<p>Most popular</p>" for n in ("Tarn", "Fell")}
        self.both("D8", "2 of 2 rivals highlight a plan", self.changed(highlight="Most popular"), pages)

    def test_d9_sold_through_sales(self):
        rows, pages = self.with_plan(("Tarn", "Fell"), row("Giant", billed="", per="", unit="", price_words="Contact sales", published=False),
                                     "<h2>Giant</h2><p>Contact sales</p>")
        self.both("D9", "2 of 2 rivals have a plan without a published price, and you have none.", rows, pages)

    def test_d10_billing(self):
        self.both("D10", "yearly billing only", {"Lumo": self.ROWS["Lumo"][1::2]})

    def test_d11_terms(self):
        pages = {n: self.PAGES[n][1] + "<p>Cancel anytime. No credit card needed.</p>" for n in ("Tarn", "Fell")}
        self.both("D11", 'of the rival pages read state a term that your page does not: "cancel any time" (2 of 2), "no credit card" (2 of 2)', {}, pages)

    def test_d12_order(self):
        body = card("Studio", "$30", "$25") + card("Solo", "$10", "$8")
        self.both("D12", "You list the plans dearest first", {}, {"Lumo": body})

    def test_d13_currency(self):
        found = self.both("D13", "no price was compared", {n: [{**r, "currency": "CAD"} for r in self.ROWS[n]] for n in ("Tarn", "Fell")})
        self.assertEqual(found["kind"], "note")

    def test_one_rival_gives_no_differences(self):
        self.start(Fell={"skip": "Out of business"})
        result = self.result()
        self.assertFalse([f for f in result["findings"] if f["code"][0] == "D"])
        self.assertTrue([c for c in result["cautions"] if 'there is no "most"' in c])

    def test_every_finding_says_what_it_rests_on(self):
        self.start()
        for f in self.result()["findings"]:
            self.assertRegex(f["basis"], r"^(fact|arithmetic|documented|this tool's choice)")


class Cautions(Bench):
    def cautions(self) -> str:
        return "\n".join(self.result()["cautions"])

    def test_the_usual_ones(self):
        self.start({"Lumo": self.PAGES["Lumo"][1] + "<button>Monthly</button><p>Extra seats $77</p>"}, {"Lumo": self.ROWS["Lumo"][::2]}, Fell={"skip": "It sells to schools"})
        text = self.cautions()
        for words in ("chose USD for $", "monthly prices only", "hidden at load", "in no row: $8, $25, $77", "Fell was left out: It sells to schools", "No moves are written yet"):
            self.assertIn(words, text)

    def test_a_currency_that_the_page_settles(self):
        self.start(extra="<p>All prices in USD.</p>")
        self.assertNotIn("chose", self.cautions())
        self.start({}, {"Lumo": [{**r, "currency": "CAD"} for r in self.ROWS["Lumo"]]}, "--force", extra="<p>All prices in USD.</p>")
        self.assertIn("CAD where the page reads as USD", self.cautions())

    def test_a_crossed_out_price_needs_no_row(self):
        self.start({"Tarn": "<p><s>$77</s></p>" + self.PAGES["Tarn"][1], "Fell": "<p>$78</p>" + self.PAGES["Fell"][1]})
        self.assertNotIn("$77", self.cautions())
        self.assertIn("$78", self.cautions())

    def test_a_page_that_offers_the_currency_of_the_own_page(self):
        choice = "<select><option>EUR</option><option>USD</option></select>"
        euros = [{**r, "price_as_shown": r["price_as_shown"].replace("$", EURO)} for r in self.ROWS["Tarn"]]
        self.start({"Tarn": choice + self.PAGES["Tarn"][1].replace("$", EURO), "Fell": choice + self.PAGES["Fell"][1]}, {"Tarn": euros}, Tarn={"currency": "EUR"})
        text = self.cautions()
        self.assertIn("Tarn: its rows are in EUR, and your page is in USD. The page offers these currencies: EUR, USD.", text)
        self.assertNotIn("Fell: its rows are in", text)

    def test_a_page_that_needed_a_look(self):
        self.start({"Fell": "<div id='root'></div><p>Contact sales</p>"}, {"Fell": []}, Fell={"no_prices": "Contact sales"})
        self.assertIn("Fell: a script seems to draw the prices", self.cautions())

    def test_a_page_that_points_to_sales_needs_no_look(self):
        self.web[FELL] = "<title>Pricing</title><p>Contact us for a quote</p>"
        self.PAGES = {k: v for k, v in Bench.PAGES.items() if k != "Fell"}
        self.start(rows={"Fell": []}, Fell={"no_prices": "Contact us for a quote"})
        self.assertNotIn("a script seems", self.cautions())

    def test_a_price_from_an_attribute(self):
        self.start({"Lumo": "<h2>Solo</h2><p data-price-yearly='96'>Buy</p>"}, {"Lumo": [row("Solo", 96, "96", "yearly", "year")]})
        self.assertIn("comes from an attribute", self.cautions())


class LaterRuns(Bench):
    def setUp(self) -> None:
        super().setUp()
        self.first, self.second = os.path.join(self.dir, "first"), self.out

    def again(self, pages: dict | None = None, **kw) -> None:
        self.start(out=self.first, top={"market": "Studios", "limit_labels": ["Users"], "ask": ["Which country?"], "moves": [{"move": "x"}]})
        for name, (url, body) in self.PAGES.items():
            self.web[url] = page((pages or {}).get(name, body))
        self.measure("--previous", self.first, **kw)

    def test_same_text(self):
        self.again()
        plans = self.json(pb.PLANS_FILE)
        self.assertEqual([len(e["plans"]) for e in plans["sites"]], [4, 4, 4])
        self.assertFalse([e for e in plans["sites"] if "read_again" in e])
        self.assertEqual((plans["market"], plans["limit_labels"], plans["ask"], plans["moves"]), ("Studios", ["Users"], ["Which country?"], []))
        self.assertEqual({r["change"] for r in self.csv(pb.SINCE_CSV)}, {"unchanged"})
        self.assertEqual([r["change"] for r in self.csv_after()], [])

    def csv_after(self) -> list:
        self.result()
        return self.csv(pb.CHANGES_CSV)

    def test_changed_text(self):
        self.again({"Tarn": card("Basic", "$13", "$9", ["5 users"], extra="<p>Most popular</p>") + card("Crew", "$40", "$30"),
                    "Fell": self.PAGES["Fell"][1] + "<p>New words</p>"})
        since = {r["site"]: r for r in self.csv(pb.SINCE_CSV)}
        self.assertEqual((since["Tarn"]["change"], since["Tarn"]["came"], since["Tarn"]["gone"]), ("price mentions changed", "page: $13", "page: $12"))
        self.assertEqual(since["Fell"]["change"], "text changed, same price mentions")
        err = self.refused("finalize", "--out", self.out)
        self.assertIn("Fell: the text of view page is not the text of last time", err)
        self.assertIn('Tarn / Basic (monthly): "$12" was not found', err)
        self.fill({"Tarn": [row("Basic", 13, "$13", highlight="Most popular", limits=[limit("Users", "5 users", 5)]), row("Basic", 9, "$9", "yearly"),
                            row("Crew", 40, "$40")]}, Tarn={"read_again": True}, Fell={"read_again": True})
        changes = {(c["plan"], c["change"], c["field"]): (c["before"], c["after"]) for c in self.csv_after()}
        self.assertEqual(set(changes), {("Basic", "changed", "price"), ("Basic", "changed", "highlight"), ("Basic", "added", "limit: Users"), ("Crew", "added", ""),
                                        ("Team", "removed", "")})
        self.assertEqual(changes[("Basic", "changed", "price")], ("$12 USD, per month, seat", "$13 USD, per month, seat"))

    def test_sites_that_came_went_or_failed(self):
        self.web["https://new.example/pricing"] = page("<p>$5</p>")
        self.start(out=self.first)
        self.web[TARN] = answer(status=500)
        self.measure("--previous", self.first, rivals=(("Tarn", TARN), ("New", "https://new.example/pricing")))
        self.assertEqual({r["site"]: r["change"] for r in self.csv(pb.SINCE_CSV)},
                         {"Lumo": "unchanged", "Tarn": "not read this time", "New": "new in this run", "Fell": "not in this run"})
        self.fill(New={"skip": "Too small"})
        self.assertEqual({c["site"]: c["change"] for c in self.csv_after()}, {"Tarn": "not compared", "New": "not compared", "Fell": "not compared"})

    def look(self, name: str, view: str, text: str, folder: str = "", seen: str = "browser") -> None:
        self.ok("look", "--out", folder or self.out, "--site", name, "--view", view, "--file", self.file("l.txt", text), "--seen-in", seen)

    def entry(self, name: str = "Tarn") -> dict:
        return next(e for e in self.json(pb.PLANS_FILE)["sites"] if e["site"] == name)

    def test_a_new_view_beside_the_old_ones_leaves_the_rows_as_they_are(self):
        self.again()
        self.look("Tarn", "yearly", "$9")
        self.assertNotIn("read_again", self.entry())
        self.assertIn("not in the last run: view yearly", self.csv(pb.SINCE_CSV)[1]["note"])

    def test_looks_with_the_text_of_last_time(self):
        self.start(out=self.first)
        self.look("Tarn", "yearly", "Basic $9", self.first)
        self.look("Tarn", "team", "Team $30", self.first)
        self.measure("--previous", self.first)
        self.assertIn("view yearly and team of last time is not there yet", self.problem())
        self.look("Tarn", "yearly", "Basic $9")
        self.assertIn("view team of last time is not there yet: fetch it or look again", self.problem())
        self.look("Tarn", "team", "Team $31")
        self.assertIn("the text of view team is not the text of last time", self.problem())
        self.look("Tarn", "team", "Team $30")
        self.assertNotIn("read_again", self.entry())
        self.assertEqual(self.csv(pb.SINCE_CSV)[1]["change"], "unchanged")
        self.result()

    def test_came_and_gone_view_by_view(self):
        self.start(out=self.first)
        self.look("Tarn", "yearly", "Basic $10", self.first)
        self.web[TARN] = page(card("Basic", "$14", "$9", ["5 users"]) + card("Team", "$40", "$30", ["Unlimited users"]))
        self.measure("--previous", self.first)
        self.look("Tarn", "yearly", "Basic $12")
        row_now = self.csv(pb.SINCE_CSV)[1]
        self.assertEqual((row_now["came"], row_now["gone"]), ("page: $14; yearly: $12", "page: $12; yearly: $10"))

    def test_rows_of_a_site_that_gives_nothing_this_time(self):
        self.web["https://fell.example/robots.txt"] = answer("User-agent: *\nDisallow: /pricing")
        self.start(out=self.first, rows={"Fell": []})
        self.look("Fell", "seen", "Rock $14", self.first, "owner")
        self.fill({"Fell": [row("Rock", 14, "$14", view="seen")]}, folder=self.first)
        self.measure("--previous", self.first)
        entry = self.entry("Fell")
        self.assertEqual((len(entry["plans"]), entry["read_again"], entry["skip"][:9]), (1, False, "closed by"))
        self.assertIn("**Fell**: what was filled in last time (1 row) is in 03_plans.json", self.text(pb.FOUND_MD))
        self.assertNotIn("Fell", [f["site"] for f in self.result()["sites"]])
        self.look("Fell", "seen", "Rock $14", seen="owner")
        entry = self.entry("Fell")
        self.assertEqual((entry["skip"], len(entry["plans"]), "read_again" in entry), ("", 1, False))
        self.assertIn("Fell", [f["site"] for f in self.result()["sites"]])

    def silent(self, words: str = "Contact sales") -> tuple:
        return {"Tarn": f"<h1>Pricing</h1><p>{words}</p>"}, {"Tarn": []}, {"no_prices": words, "tax": "", "currency": ""}

    def changes_between(self, before: dict | None, after: dict | None) -> list:
        """The changes of Tarn. None stands for the usual page with prices."""
        for silent, extra, out in ((before, (), self.first), (after, ("--previous", self.first), "")):
            pages, rows, fields = silent or ({}, {}, {"no_prices": "", "tax": "not said", "currency": "USD"})
            self.start(pages, rows, *extra, out=out, Tarn={**fields, "read_again": True})
        return [c for c in self.csv_after() if c["site"] == "Tarn"]

    def test_a_site_that_starts_to_publish_prices(self):
        found, = self.changes_between(self.silent(), None)
        self.assertEqual((found["change"], found["before"], found["after"]), ("now publishes prices", "Contact sales", "2 plans"))

    def test_a_site_that_stops_publishing_prices(self):
        found, = self.changes_between(None, self.silent())
        self.assertEqual((found["change"], found["before"], found["after"]), ("no longer publishes prices", "2 plans", "Contact sales"))

    def test_a_site_without_prices_both_times(self):
        self.assertEqual(self.changes_between(self.silent(), self.silent()), [])

    def test_other_words_instead_of_prices(self):
        found, = self.changes_between(self.silent(), self.silent("Get a quote"))
        self.assertEqual((found["change"], found["field"], found["before"], found["after"]), ("changed", "no_prices", "Contact sales", "Get a quote"))

    def test_a_site_that_was_not_read_or_was_left_out_last_time(self):
        self.web["https://fell.example/robots.txt"] = answer(status=500)
        self.start(out=self.first, rows={"Fell": []}, Tarn={"skip": "Too small"})
        del self.web["https://fell.example/robots.txt"]
        self.start({}, None, "--previous", self.first, Tarn={"read_again": True, "skip": ""}, Fell={"skip": ""})
        self.assertEqual({c["site"]: c["after"] for c in self.csv_after()}, {"Fell": "nothing was read of it last time", "Tarn": "it was left out last time"})

    def test_a_view_of_last_time_that_is_missing(self):
        self.start(out=self.first)
        self.ok("look", "--out", self.first, "--site", "Tarn", "--view", "yearly", "--file", self.file("l.txt", "$9"), "--seen-in", "browser")
        self.measure("--previous", self.first)
        self.assertIs(self.json(pb.PLANS_FILE)["sites"][1]["read_again"], False)
        self.assertIn("not read again yet: view yearly", self.csv(pb.SINCE_CSV)[1]["note"])

    def test_the_same_folder_twice(self):
        self.start()
        self.assertIn("same folder", self.refused("measure", "--out", self.out, "--force", "--own", f"Lumo={OWN}", "--rival", f"Tarn={TARN}", "--previous", self.out))


class FilesAndCommandLine(Bench):
    def test_the_files(self):
        self.start({"Lumo": card("Solo", "$10", "$8", ["+3 users"]) + card("Studio", "$30", "$25")}, self.own_rows(limits=[limit("Users", "+3 users", 3)]),
                   top={"limit_labels": ["Users"]})
        self.result()
        for name in (pb.PLANS_CSV, pb.LIMITS_CSV, pb.SITES_CSV, pb.FINDINGS_CSV, pb.MOVES_CSV):
            with open(os.path.join(self.out, name), "rb") as f:
                self.assertTrue(f.read().startswith(b"\xef\xbb\xbf"), name)
        self.assertEqual(self.csv(pb.LIMITS_CSV)[0]["as_shown"], "'+3 users")
        self.assertEqual([pb._cell(v) for v in ("=1", "+1", "-1", "@a", "a", -2.5, True, None, [1, 2])], ["'=1", "'+1", "'-1", "'@a", "a", "-2.5", "yes", "", "1; 2"])
        self.assertFalse(os.path.exists(os.path.join(self.out, pb.CHANGES_CSV)))
        summary = self.text(pb.RESULT_MD)
        for heading in ("Check before you use it", "The plans side by side", "Packaging", "Limits lined up", "Entry prices", "Findings", "Moves", "Where and when"):
            self.assertIn(f"## {heading}", summary)
        self.assertIn("120*", summary)
        self.assertIn("| Code | Kind | Finding | Basis |", summary)
        self.assertIn("3 sites read: your page and 2 rivals, 2 of them with published prices. 6 plans", summary)
        self.assertIn('"no" and "none" mean that the rows name none.', summary)
        self.assertIn("Pages read from this computer, country not given.", summary)
        self.assertEqual(list(self.csv(pb.FINDINGS_CSV)[0]), ["code", "kind", "finding", "figures", "basis"])

    def test_the_header_the_moves_the_questions_and_the_notes(self):
        self.start({"Fell": "<p>Contact sales</p>"}, {"Fell": []}, "--country", "Bangladesh", Fell={"no_prices": "Contact sales"}, Tarn={"skip": "Too small"},
                   top={"ask": ["Who buys?"], "notes": "The sign is USD.",
                        "moves": [{"move": "Name the unit", "kind": "say", "why": "It is not named", "rests_on": ["Lumo"], "first_step": "Ask the web team"}]})
        self.result()
        summary = self.text(pb.RESULT_MD)
        self.assertIn("2 sites read: your page and 1 rival, 0 of them with published prices. 1 site left out. 2 plans", summary)
        self.assertIn("Pages read from: Bangladesh.", summary)
        self.assertIn("| # | Move | Kind | Why | Rests on |", summary)
        self.assertIn("## Open questions\n\n- Who buys?\n\n## Notes\n\nThe sign is USD.", summary)

    def test_look_and_finalize_send_nothing(self):
        self.start()
        self.sent.clear()
        self.result()
        self.ok("look", "--out", self.out, "--site", "Tarn", "--view", "x", "--file", self.file("l.txt", "$9"), "--seen-in", "owner")
        self.assertEqual(self.sent, [])

    def test_finalize_can_run_again(self):
        self.start()
        self.assertEqual(self.result(), self.result())

    def test_a_folder_that_is_not_empty(self):
        self.start()
        args = ["measure", "--out", self.out, "--own", f"Lumo={OWN}", "--rival", f"Tarn={TARN}"]
        self.assertIn("not empty", self.refused(*args))
        self.assertIn("03_plans.old-1.json", self.ok(*args, "--force"))
        self.assertEqual(len(self.json("03_plans.old-1.json")["sites"]), 3)
        self.assertFalse(os.path.exists(os.path.join(self.out, "pages", "fell.page.txt")))

    def test_names_addresses_and_numbers_of_sites(self):
        def measure(*args):
            err = self.refused("measure", "--out", self.out, *args)
            self.assertEqual(err.count("\n"), 1, err)
            self.assertEqual(self.sent, [])
            return err
        self.assertIn("needs two sites", measure("--rival", f"Tarn={TARN}"))
        self.assertIn("8 is the most", measure(*[a for i in range(9) for a in ("--rival", f"R{i}={TARN}")]))
        self.assertIn("does not fit", measure("--own", OWN, "--rival", f"Tarn={TARN}"))
        self.assertIn("does not fit", measure("--own", f"a/b={OWN}", "--rival", f"Tarn={TARN}"))
        self.assertIn("does not fit", measure("--own", f"{'x' * 41}={OWN}", "--rival", f"Tarn={TARN}"))
        self.assertIn("http", measure("--own", "Lumo=www.example.com", "--rival", f"Tarn={TARN}"))
        self.assertIn("http", measure("--own", "Lumo=ftp://www.example.com/", "--rival", f"Tarn={TARN}"))
        self.assertIn("name of its own", measure("--own", f"tarn={OWN}", "--rival", f"Tarn={TARN}"))
        self.assertIn("--delay", measure("--own", f"Lumo={OWN}", "--rival", f"Tarn={TARN}", "--delay", "0.5"))
        self.assertIn("--today", measure("--own", f"Lumo={OWN}", "--rival", f"Tarn={TARN}", "--today", "soon"))
        self.assertFalse(os.path.exists(self.out))

    def test_one_rival_is_enough_with_an_own_page(self):
        self.web.update({OWN: page("<p>$9</p>"), TARN: page("<p>$9</p>")})
        self.measure(rivals=(("Tarn", TARN),))
        self.assertEqual(len(self.json(pb.PLANS_FILE)["sites"]), 2)

    def test_names_that_give_the_same_file_name(self):
        self.assertEqual(pb.slugs_for(["A & B", "A-B", "Caf\u00e9 9"]), ["a-b", "a-b-2", "caf\u00e9-9"])

    def test_missing_and_broken_files(self):
        self.assertIn("Run the measure step first", self.refused("finalize", "--out", self.out))
        self.start()
        pb.save_text(os.path.join(self.out, pb.PLANS_FILE), "{")
        self.assertIn("not valid JSON", self.refused("finalize", "--out", self.out))
        pb.save_text(os.path.join(self.out, pb.PLANS_FILE), "[]")
        self.assertIn("list named sites", self.refused("finalize", "--out", self.out))
        pb.save_text(os.path.join(self.out, pb.PAGES_FILE), "{}")
        self.assertIn("not written by", self.refused("finalize", "--out", self.out))


if __name__ == "__main__":
    unittest.main()
