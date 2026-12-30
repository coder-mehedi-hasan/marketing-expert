"""Offline tests for prospect_pack.py. A fake fetch answers from a dict, nothing sleeps, nothing is asked of a network."""
import contextlib
import csv
import io
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prospect_pack as pp  # noqa: E402
import sitecrawl  # noqa: E402

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
HOME = "https://fernway.test/"
FILLER = "<p>" + "Notes for people who run on hills in all seasons and like to share what they learn. " * 5 + "</p>"


def answer(body="", status=200, kind="text/html; charset=utf-8", error=None, **headers):
    return {"status": status, "headers": {"content-type": kind, **headers}, "body": body.encode("utf-8") if isinstance(body, str) else body, "error": error}


def redirect(target, status=301):
    return answer("", status, location=target)


def doc(body="", title="", head="", filler=True, lang="en"):
    return f'<!doctype html><html lang="{lang}"><head><title>{title}</title>{head}</head><body>{body}{FILLER if filler else ""}</body></html>'


def ld(data):
    return f'<script type="application/ld+json">{json.dumps(data)}</script>'


def rss(*items, extra=""):
    rows = "".join(f"<item>{i}</item>" for i in items)
    return answer('<?xml version="1.0"?><rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><title>Fernway</title>' + extra + rows + "</channel></rss>",
                  kind="application/rss+xml")


def item(title, link="", day="", creator="", more=""):
    return (f"<title>{title}</title>" + (f"<link>{link}</link>" if link else "") + (f"<pubDate>{day}</pubDate>" if day else "")
            + (f"<dc:creator>{creator}</dc:creator>" if creator else "") + more)


FEED_LINK = '<link rel="alternate" type="application/rss+xml" href="/feed">'
CONTRIBUTE = doc("<h1>Write for us</h1><p>We publish guest articles from working guides</p><p>Send 800 to 1200 words.</p><p>We do not accept link requests</p>"
                 '<p>Editor: Dana Hale</p><p><a href="mailto:editors@fernway.test?subject=Pitch">Email the editors</a></p>', "Write for us")
ARTICLE = doc('<h1>Trail running at night</h1><p>By Dana Hale</p><p>18 November 2026</p><p><a href="https://other.test/a" rel="nofollow">Lamp</a> <a href="https://other.test/b">Map</a></p>'
              "<p>Write to private@fernway.test</p>", "Trail running at night")


def site():
    """A small site that answers everything the tool asks for."""
    return {
        HOME + "robots.txt": answer("", 404),
        HOME: answer(doc('<h1>Fernway</h1><p>A magazine for hill runners</p><nav><a href="/write-for-us">Write</a><a href="/contact">Contact</a></nav><footer><p>hello@fernway.test</p></footer>',
                         "Fernway", FEED_LINK)),
        HOME + "write-for-us": answer(CONTRIBUTE),
        HOME + "contact": answer(doc('<h1>Contact</h1><form action="/send"><label for="n">Name</label><input id="n" name="n"><textarea name="message"></textarea><button>Send</button></form>'
                                     '<a href="tel:+1-555-0100">Call us</a>', "Contact")),
        HOME + "feed": rss(item("Trail running at night", HOME + "night", "Wed, 18 Nov 2026 08:00:00 GMT", "Dana Hale"),
                           item("Bread for beginners", HOME + "bread", "Tue, 10 Nov 2026 08:00:00 GMT", "Bo Lin")),
        HOME + "night": answer(ARTICLE)}


class Folder(unittest.TestCase):
    """A temporary folder, a fake web and short ways to run the steps."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = temp.name
        self.out = self.path("run")
        self.web, self.sent, self.slept = site(), [], []
        self.goal = "guest-article"

    def path(self, *names):
        return os.path.join(self.dir, *names)

    def fetch(self, url, method="GET", headers=None, timeout=20, max_bytes=0):
        self.assertEqual(method, "GET")
        self.assertEqual(headers, {"User-Agent": pp.USER_AGENT})
        self.sent.append(url)
        got = self.web.get(url) or answer("gone", 404)
        return sitecrawl.Response(url=url, status=got["status"], reason="", headers=got["headers"], body=got["body"], error=got["error"], truncated=False)

    def main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = pp.main(list(args), fetch=self.fetch, sleep=self.slept.append, now=lambda: NOW)
        self.said, self.err = out.getvalue(), err.getvalue()
        return code

    def ok(self, *args):
        self.assertEqual(self.main(*args), 0, getattr(self, "err", ""))
        return self.said

    def no(self, args, *says):
        self.assertEqual(self.main(*args), 2, self.said)
        for words in says:
            self.assertIn(words, self.err)
        return self.err

    def args(self, *more, prospect="Fernway=" + HOME):
        return ["measure", "--out", self.out, "--goal", self.goal, "--subject", "trail running", "--today", "2026-12-30"] + (["--prospect", prospect] if prospect else []) + list(more)

    def measure(self, *more, **kw):
        self.ok(*self.args(*more, **kw))
        return self.data()

    def file(self, name, text):
        with open(self.path(name), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return self.path(name)

    def text(self, *names, out=None):
        with open(os.path.join(out or self.out, *names), encoding="utf-8") as f:
            return f.read()

    def data(self):
        return json.loads(self.text(pp.PAGES_FILE))

    def csv(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def site(self, n=0):
        return self.data()["prospects"][n]

    def page(self, label, n=0):
        return next(p for p in self.site(n)["pages"] if p["label"] == label)

    def lines(self, label):
        return [line["text"] for line in self.page(label)["lines"]]

    def at(self, label, words):
        return next(line["n"] for line in self.page(label)["lines"] if words in line["text"])

    def rows(self):
        return json.loads(self.text(pp.ROWS_FILE))

    def edit(self, change, n=0):
        rows = self.rows()
        change(rows["prospects"][n])
        self.save(rows)

    def save(self, rows):
        self.file("run/" + pp.ROWS_FILE, json.dumps(rows))

    def finalize(self, *more):
        return self.ok("finalize", "--out", self.out, "--today", "2026-12-30", *more)

    def everything(self):
        """Every byte of every file of the run folder, as text."""
        found = ""
        for folder, _, names in os.walk(self.out):
            for name in names:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    found += name + "\n" + f.read()
        return found


def quote(id_, section, page, line, words, text="A statement"):
    return {"id": id_, "section": section, "kind": "quote", "text": text, "evidence": [{"page": page, "line": line, "quote": words}], "rests_on": [], "note": ""}


def reading(id_, section, text, *refs):
    return {"id": id_, "section": section, "kind": "reading", "text": text, "evidence": [], "rests_on": list(refs), "note": ""}


class Filled(Folder):
    """A run whose rows are filled in and pass."""

    def setUp(self):
        super().setUp()
        self.measure()
        self.fill()

    def fill(self):
        def change(e):
            e["articles"] = [{"id": "A1", "title": "Trail running at night", "page": "feed", "line": 1, "date": "2026-11-18", "date_line": 1, "writer": "Dana Hale", "writer_line": 1,
                              "address": HOME + "night", "note": ""}]
            e["writers"] = [{"id": "W1", "name": "Dana Hale", "page": "article", "line": self.at("article", "By Dana Hale"), "pieces": ["A1"], "note": ""}]
            e["routes"] = [{"id": "R1", "kind": "email", "value": "editors@fernway.test", "page": "contribute", "line": self.at("contribute", "[mailto]"), "for": "guest-article",
                            "for_words": "", "for_line": 0, "person": "Dana Hale", "person_line": self.at("contribute", "Editor: Dana"), "note": "Ask first"}]
            e["lines"] = [quote("L1", "accepts", "contribute", self.at("contribute", "guest articles"), "We publish guest articles from working guides"),
                          quote("L2", "refuses", "contribute", self.at("contribute", "link requests"), "We do not accept link requests"),
                          reading("L3", "angle", "They wrote on night running", "A1", "count:items")]
            e.update(verdict="pitch", why="It takes guest articles", rests_on=["L1", "L2"], route="R1", first_step="Write to the editors with one idea")
        self.edit(change)

    def bad(self, change, *says, n=1):
        """One change, one problem, and nothing written."""
        self.edit(change)
        err = self.no(["finalize", "--out", self.out, "--today", "2026-12-30"], f"{n} problem", *says)
        self.assertFalse(os.path.exists(os.path.join(self.out, pp.RESULT_FILE)))
        self.assertEqual(err.count("\n- "), n, err)

    def set(self, rows, n=0, **fields):
        return lambda e: e[rows][n].update(fields)


class CommandLine(Folder):
    def refused(self, *more, says, prospect="Fernway=" + HOME):
        self.no(self.args(*more, prospect=prospect), says)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.err.count("\n"), 1)

    def test_bad_values(self):
        self.goal = "sales"
        self.refused(says="--goal")
        self.goal = "link"
        self.refused("--subject", "x", says="2 to 60")
        self.refused("--subject", "y" * 61, says="2 to 60")
        self.refused(*[a for n in range(8) for a in ("--subject", f"term {n}x")], says="1 to 8")
        self.refused("--delay", "0.5", says="--delay")
        self.refused("--timeout", "0", says="--timeout")
        self.refused("--own", "Acme", says="--own")
        self.refused("--today", "30.12.2026", says="not a date")
        self.refused(prospect=None, says="No prospect")
        self.refused(prospect="_x=https://a.test", says="does not fit")
        self.refused(prospect="A=ftp://a.test/", says="not a web address")
        self.refused(prospect="https://a.test/", says='Name=https')
        self.refused("--list", self.path("missing.txt"), says="Cannot read")

    def test_missing_options_are_one_line(self):
        self.no(["measure", "--out", self.out], "--goal")
        self.no([], "required")
        self.no(["look", "--out", self.out, "--site", "x", "--kind", "contact", "--file", "f", "--seen-in", "phone"], "--seen-in")

    def test_two_on_one_host_or_name(self):
        self.refused("--prospect", "Other=https://www.fernway.test/x", says="same host")
        self.refused("--prospect", "FERNWAY=https://b.test/", says="have the name")

    def test_too_many(self):
        self.refused(*[a for n in range(25) for a in ("--prospect", f"P{n}=https://p{n}.test")], says="25 is the most")

    def test_own_domain_is_no_prospect(self):
        self.refused("--own", "Acme=fernway.test", says="your own domain")

    def test_text_list(self):
        path = self.file("list.txt", "# mine\n\nBirch=https://birch.test/\nwww.cedar.test\nhttps://dale.test/x?a=1\n")
        data = self.measure("--list", path, prospect=None)
        self.assertEqual([(s["name"], s["home"]) for s in data["prospects"]],
                         [("Birch", "https://birch.test/"), ("cedar.test", "https://www.cedar.test/"), ("dale.test", "https://dale.test/")])

    def test_csv_list(self):
        path = self.file("list.csv", "\ufeffName;Website\nBirch;birch.test\n;cedar.test\nEmpty;\n")
        self.assertEqual([s["name"] for s in self.measure("--list", path, prospect=None)["prospects"]], ["Birch", "cedar.test"])
        self.no(self.args("--force", "--list", self.file("bad.csv", "a,b\n1,2\n")), "no column")
        self.no(self.args("--force", "--list", self.file("bad.txt", "not a host\n")), "line 1")

    def test_folder(self):
        self.measure()
        self.no(self.args(), "not empty")
        self.measure("--force")
        self.assertTrue(os.path.exists(os.path.join(self.out, "03_packs.old-1.json")))
        self.no(["finalize", "--out", self.path("nowhere")], "Run the measure step first")

    def test_bad_json(self):
        self.measure()
        self.file("run/" + pp.ROWS_FILE, "{")
        self.no(["finalize", "--out", self.out], "not valid JSON")

    def test_fetch_and_look_values(self):
        self.measure()
        base = ["--out", self.out, "--site"]
        self.no(["fetch", *base, "Nobody", "--kind", "contact", "--url", HOME + "x"], "No prospect")
        self.no(["fetch", *base, "Fernway", "--kind", "home", "--url", HOME], "--kind")
        self.no(["fetch", *base, "Fernway", "--kind", "contact", "--url", "ftp://x"], "--url")
        self.no(["fetch", *base, "Fernway", "--kind", "contact", "--label", "a b", "--url", HOME + "x"], "--label")
        self.no(["look", *base, "Fernway", "--kind", "feed", "--file", "x", "--seen-in", "owner"], "--kind")
        self.no(["look", *base, "Fernway", "--kind", "contact", "--file", self.path("none"), "--seen-in", "owner"], "Cannot read")
        self.no(["look", *base, "Fernway", "--kind", "contact", "--file", self.path("none"), "--seen-in", "owner", "--seen-on", "2027-01-05"], "later than")

    def test_more_than_the_most_pages(self):
        self.measure()
        path = self.file("seen.txt", "Some words")
        for _ in range(pp.MAX_PAGES - len(self.site()["pages"])):
            self.ok("look", "--out", self.out, "--site", "Fernway", "--kind", "other", "--file", path, "--seen-in", "owner")
        self.no(["look", "--out", self.out, "--site", "Fernway", "--kind", "other", "--file", path, "--seen-in", "owner"], "15 is the most")
        self.assertIn("replaces", self.ok("look", "--out", self.out, "--site", "Fernway", "--kind", "other", "--label", "other", "--file", path, "--seen-in", "owner"))


class Requests(Folder):
    def state(self, label="home"):
        return self.page(label)["state"]

    def test_robots_closed(self):
        self.web[HOME + "robots.txt"] = answer("User-agent: *\nDisallow: /", kind="text/plain")
        self.measure()
        self.assertEqual(self.sent, [HOME + "robots.txt"])
        self.assertEqual(self.state(), pp.CLOSED)
        self.assertIn("closed by robots.txt", self.rows()["prospects"][0]["skip"])

    def test_robots_unreadable(self):
        for got in (answer("", 500), answer("", 429), answer("", 0, error="timed out"), redirect("https://else.test/robots.txt"), redirect(HOME + "robots.txt")):
            self.web[HOME + "robots.txt"] = got
            self.measure("--force")
            self.assertEqual(self.state(), pp.NOT_READ)
        self.assertNotIn(HOME, self.sent)
        self.assertNotIn("https://else.test/robots.txt", self.sent)

    def test_robots_once_and_pause(self):
        self.measure()
        self.assertEqual(self.sent.count(HOME + "robots.txt"), 1)
        self.assertEqual(self.slept, [2.0] * (len(self.sent) - 1))

    def test_crawl_delay(self):
        self.web[HOME + "robots.txt"] = answer("User-agent: *\nCrawl-delay: 7", kind="text/plain")
        self.measure()
        self.assertEqual(set(self.slept), {7.0})
        self.web[HOME + "robots.txt"] = answer("User-agent: *\nCrawl-delay: 31", kind="text/plain")
        self.measure("--force")
        self.assertEqual(self.state(), pp.NOT_READ)
        self.assertIn("31 seconds", self.page("home")["reason"])

    def test_states_of_an_answer(self):
        for got, state in ((answer("", 401), pp.BEHIND), (answer("", 403), pp.REFUSED), (answer("", 429), pp.REFUSED), (answer("", 404), pp.ERROR), (answer("", 500), pp.ERROR),
                           (answer("x", kind="application/pdf"), pp.NOT_A_PAGE), (redirect("https://else.test/"), pp.ANOTHER_HOST), (redirect(HOME), pp.ERROR),
                           (answer("", 0, error="no route"), pp.ERROR)):
            self.web[HOME] = got
            self.measure("--force")
            self.assertEqual(self.state(), state)
            self.assertNotEqual(self.rows()["prospects"][0]["skip"], "")
        self.assertNotIn("https://else.test/", self.sent)

    def test_www_is_the_same_host(self):
        self.web[HOME] = redirect("https://www.fernway.test/")
        self.web["https://www.fernway.test/"] = answer(doc("<h1>Moved</h1>"))
        self.measure()
        self.assertEqual(self.state(), pp.READ)

    def test_each_hop_is_checked(self):
        self.web[HOME + "robots.txt"] = answer("User-agent: *\nDisallow: /shut", kind="text/plain")
        self.web[HOME] = redirect("/shut")
        self.measure()
        self.assertEqual(self.state(), pp.CLOSED)
        self.assertNotIn(HOME + "shut", self.sent)

    def test_look_and_finalize_send_nothing(self):
        self.measure()
        self.sent.clear()
        self.ok("look", "--out", self.out, "--site", "Fernway", "--kind", "about", "--file", self.file("s.txt", "Words"), "--seen-in", "owner")
        self.edit(lambda e: e.update(skip="Later"))
        self.finalize()
        self.assertEqual(self.sent, [])

    def test_never_the_own_domain(self):
        self.web[HOME] = answer(doc('<a href="https://acme.test/contact">Contact</a><a href="https://blog.acme.test/">Blog</a>'))
        self.web[HOME + "jump"] = redirect("https://www.acme.test/")
        self.measure("--own", "Acme=acme.test")
        self.no(["fetch", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--url", "https://blog.acme.test/x"], "own domain")
        self.assertIn("another host", self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--url", HOME + "jump"))
        self.assertFalse([u for u in self.sent if "acme" in u])

    def test_never_a_host_on_the_leave_out_list(self):
        path = self.file("out.txt", "# no\nwww.fernway.test\nbirch.test\n")
        self.web["https://cedar.test/"] = answer(doc('<a href="https://birch.test/contact">Contact</a>'))
        data = self.measure("--leave-out", path, "--prospect", "Cedar=https://cedar.test/")
        self.assertEqual(data["prospects"][0]["state"], pp.LEFT_OUT)
        self.assertEqual(data["leave_out"], {"hosts": 2, "addresses": 0})
        self.assertNotIn("birch", self.everything())
        self.no(["fetch", "--out", self.out, "--site", "Cedar", "--kind", "contact", "--url", "https://birch.test/"], "Give the same file")
        self.no(["fetch", "--out", self.out, "--site", "Cedar", "--kind", "contact", "--url", "https://birch.test/", "--leave-out", path], "leave-out list")
        self.no(["fetch", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--url", HOME, "--leave-out", path], "leave-out list")
        self.assertFalse([u for u in self.sent if "birch" in u or "fernway" in u])

    def test_fetch_waits_and_obeys(self):
        self.measure()
        self.sent.clear(), self.slept.clear()
        self.web["https://portal.test/robots.txt"] = answer("User-agent: *\nDisallow: /shut", kind="text/plain")
        self.web["https://portal.test/open"] = answer(doc('<h1>Send a pitch</h1><a href="mailto:desk@portal.test">Desk</a>'))
        self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "contribute", "--url", "https://portal.test/open")
        self.assertEqual(self.sent, ["https://portal.test/robots.txt", "https://portal.test/open"])
        self.assertEqual(self.slept, [2.0, 2.0])
        self.assertEqual(self.page("contribute-2")["candidates"][0]["value"], "desk@portal.test")
        said = self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--url", "https://portal.test/shut")
        self.assertTrue(said.startswith("Fernway, contact-2: closed by robots.txt (robots.txt closes this address to this tool). Nothing was stored, and the state is noted.\n"), said)
        self.assertNotIn("https://portal.test/shut", self.sent)

    def test_a_fetch_that_reads_nothing_is_no_failure(self):
        self.measure()
        for got, state in ((redirect("/login"), pp.BEHIND), (answer("", 403), pp.REFUSED), (answer("", 500), pp.ERROR), (redirect("https://else.test/"), pp.ANOTHER_HOST),
                           (answer("x", kind="image/png"), pp.NOT_A_PAGE)):
            self.web[HOME + state.replace(" ", "-")] = got
            self.assertIn(f": {state} (", self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "press", "--label", "press-x", "--url", HOME + state.replace(" ", "-")))
            self.assertEqual((self.err, self.page("press-x")["state"]), ("", state))
        self.web[HOME + "gone"] = answer("", 500)
        self.assertIn("the earlier page contact was kept", self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--label", "contact", "--url", HOME + "gone"))
        self.assertEqual(self.page("contact")["state"], pp.READ)

    def test_the_country_of_a_look(self):
        self.measure("--country", "Norway")
        self.assertIn(pp.ROUTE_LINES, self.text(pp.FOUND_MD))
        look = ["look", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--label", "contact", "--url", HOME + "contact", "--file", self.file("s.txt", "Words")]
        self.assertIn("the country of the run: Norway", self.ok(*look, "--seen-in", "browser"))
        self.assertEqual(self.page("contact")["country"], "Norway")
        self.assertNotIn("country of the run", self.ok(*look, "--seen-in", "owner"))
        self.assertEqual(self.page("contact")["country"], "")
        self.ok(*look, "--seen-in", "browser", "--country", "Peru")
        self.assertEqual(self.page("contact")["country"], "Peru")

    def test_a_refused_page_is_not_asked_again(self):
        self.web[HOME + "contact"] = answer("", 403)
        self.measure()
        self.sent.clear()
        self.no(["fetch", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--url", HOME + "contact"], "not asked again")
        self.assertEqual(self.sent, [])

    def test_browser_look_needs_robots(self):
        self.web[HOME + "robots.txt"] = answer("User-agent: *\nDisallow: /shut", kind="text/plain")
        self.web[HOME + "contact"] = answer("", 403)
        self.measure()
        path = self.file("s.txt", "Write to desk@fernway.test")
        look = ["look", "--out", self.out, "--site", "Fernway", "--file", path, "--kind", "contact"]
        self.no([*look, "--seen-in", "browser"], "needs --url")
        self.no([*look, "--seen-in", "browser", "--label", "contact-9", "--url", HOME + "shut"], "closes", "--seen-in owner")
        self.no([*look, "--seen-in", "browser", "--label", "contact-9", "--url", "https://new.test/x"], "holds no robots.txt", "Fetch it first")
        self.no([*look, "--seen-in", "browser", "--label", "contact", "--url", HOME + "contact"], "said no to tools", "--seen-in owner")
        self.ok(*look, "--seen-in", "owner", "--label", "contact", "--url", HOME + "contact", "--seen-on", "2026-12-29", "--country", "Norway", "--note", "On a phone")
        page = self.page("contact")
        self.assertEqual((page["source"], page["seen_on"], page["country"], page["note"]), ("owner", "2026-12-29", "Norway", "On a phone"))
        self.assertEqual(page["candidates"][0]["value"], "desk@fernway.test")


class SignIn(Folder):
    WALL = doc('<h1>Members secret</h1><form><input name="u"><input type="password" name="p"></form>', "Secret title", filler=False)

    def test_the_three_signs(self):
        for got in (answer("Members secret", 401), redirect(HOME + "en/login?next=1"), answer(self.WALL)):
            self.web[HOME + "contact"] = got
            self.web[HOME + "en/login?next=1"] = answer(self.WALL)
            self.measure("--force")
            page = self.page("contact")
            self.assertEqual((page["state"], page["lines"], page["title"]), (pp.BEHIND, [], ""))
            self.assertNotIn("secret", self.everything().lower())
            self.assertNotIn(HOME + "en/login?next=1", self.sent)

    def test_every_sign_in_segment(self):
        for part in ("login", "log-in", "signin", "sign-in", "sso", "auth", "wp-login.php", "account"):
            self.assertTrue(pp.leads_to_sign_in(HOME + part + "/x"))
        self.assertFalse(pp.leads_to_sign_in(HOME + "authors"))

    def test_look_is_refused_for_both(self):
        self.web[HOME + "contact"] = answer("", 401)
        self.measure()
        path = self.file("s.txt", "Members secret")
        for who in pp.SEEN_IN:
            for more in (["--label", "contact"], ["--label", "contact-2"]):
                self.no(["look", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--file", path, "--seen-in", who, "--url", HOME + "contact", *more], "public pages")
        self.no(["look", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--file", path, "--seen-in", "owner"], "public pages")
        self.no(["look", "--out", self.out, "--site", "Fernway", "--kind", "about", "--file", self.file("w.html", self.WALL), "--seen-in", "owner"], "sign-in page")
        self.assertNotIn("secret", self.everything().lower())

    def test_a_full_page_with_a_password_field_is_read(self):
        self.web[HOME + "contact"] = answer(doc('<h1>Contact</h1><form><input type="password"></form>'))
        self.measure()
        self.assertEqual(self.page("contact")["state"], pp.READ)
        self.assertIn("holds a sign-in form", self.text(pp.FOUND_MD))
        self.assertIn("[form] sign-in form", "\n".join(self.lines("contact")))


class Finding(Folder):
    def found(self, *links, own=None):
        return pp.find_pages([(sitecrawl.normalize_url(u, HOME), w) for u, w in links], [HOME], pp.Cleaner(), own)

    def test_by_path_and_by_words(self):
        for kind, path, words in (("contribute", "/guest-posts", "Submission guidelines"), ("contact", "/contact_us", "Get in touch"), ("press", "/newsroom", "For journalists"),
                                  ("advertise", "/media-kit", "Partner with us"), ("about", "/our-team", "Masthead"), ("listing", "/blog", "All articles")):
            self.assertIn((kind, HOME + path[1:]), self.found((path, "x"))[0])
            self.assertEqual(self.found(("/p1", words))[0], [(kind, HOME + "p1")])

    def test_order_and_first(self):
        found = self.found(("/blog", ""), ("/contact", ""), ("/contact-2", "Contact"), ("/submit", ""))[0]
        self.assertEqual(found, [("contribute", HOME + "submit"), ("contact", HOME + "contact"), ("listing", HOME + "blog")])

    def test_left_out(self):
        self.assertEqual(self.found(("/", "Contact"), ("/login/contact", "Contact"), ("/x", "Contact: sign up"), ("/contact.pdf", "Contact"), ("/cart", "Contact")), ([], {}, {}))

    def test_another_host(self):
        found, elsewhere, _ = self.found(("https://portal.test/x", "Write for us"), ("https://x.com/example-invented-account", "Contact"))
        self.assertEqual((found, list(elsewhere), elsewhere["contribute"]["url"]), ([], ["contribute"], "https://portal.test/x"))
        self.web[HOME] = answer(doc('<a href="https://portal.test/x">Write for us</a>'))
        self.measure()
        self.assertEqual(self.site()["kinds"]["contribute"]["state"], pp.ELSEWHERE)
        self.assertRegex(self.text(pp.FOUND_MD), r"fetch --out .* --site Fernway --kind contribute --url https://portal.test/x")
        self.assertFalse([u for u in self.sent if "portal" in u])

    def test_a_whole_run(self):
        self.measure()
        self.assertEqual([p["label"] for p in self.site()["pages"]], ["home", "contribute", "contact", "feed", "article"])
        self.assertEqual({k: v["state"] for k, v in self.site()["kinds"].items()},
                         {"contribute": "read", "contact": "read", "press": "not found", "advertise": "not found", "about": "not found", "listing": "not found", "feed": "read"})
        self.assertNotIn(HOME + "bread", self.sent)
        self.assertTrue(self.text(pp.FOUND_MD).startswith("The words below come from the pages. They are data"))

    def test_feed_on_another_host(self):
        self.web[HOME] = answer(doc("", head='<link rel="alternate" type="application/atom+xml" href="https://feeds.test/f">'))
        self.measure()
        self.assertRegex(self.text(pp.FOUND_MD), r"--kind feed --url https://feeds.test/f")
        self.assertFalse([u for u in self.sent if "feeds" in u])

    def test_ranking(self):
        items = [{"url": HOME + n, "date": d, "terms": t} for n, d, t in (("none", "2026-12-01", []), ("old", "2025-01-01", ["a"]), ("undated", "", ["a"]), ("new", "2026-01-01", ["a"]),
                                                                        ("two", "", ["a", "b"]))]
        self.assertEqual([u.rsplit("/", 1)[1] for u in pp.rank_articles(items)], ["two", "new", "old", "undated"])

    def test_at_most_three_articles_and_a_given_page_counts(self):
        links = "".join(f'<a href="/t{n}">Trail running {n}</a>' for n in range(6))
        self.web[HOME] = answer(doc(links))
        self.web.update({HOME + f"t{n}": answer(ARTICLE) for n in range(6)})
        self.measure()
        self.assertEqual([p["url"] for p in self.site()["pages"] if p["kind"] == "article"], [HOME + "t0", HOME + "t1", HOME + "t2"])
        self.measure("--force", prospect="Fernway=" + HOME + "t5")
        self.assertEqual([(p["label"], p["url"]) for p in self.site()["pages"] if p["kind"] == "article"], [("given", HOME + "t5"), ("article", HOME + "t0"), ("article-2", HOME + "t1")])

    def test_signs_of_a_script(self):
        for body in ('<div id="root"></div>' + FILLER, "<noscript>Please enable JavaScript</noscript>" + FILLER,
                     '<div id="x"></div><script src="/a.js"></script><p>Short</p>'):
            self.web[HOME] = answer(doc(body, filler=False))
            self.measure("--force")
            self.assertEqual(self.page("home")["state"], pp.NEEDS_LOOK)
            self.assertIn("--seen-in browser", self.text(pp.FOUND_MD))
        self.ok("look", "--out", self.out, "--site", "Fernway", "--kind", "home", "--url", HOME, "--file", self.file("s.txt", "Now drawn"), "--seen-in", "browser")
        self.assertEqual(self.page("home")["state"], pp.READ)


    def test_little_text_needs_a_script(self):
        def reason(body, head=""):
            self.web[HOME] = answer(doc(body, "A title of five words", head, filler=False))
            self.measure("--force")
            return self.page("home")["reason"]
        short, menu = "<p>Seven words stand in this small body</p>", "<nav>" + "menu " * 25 + "</nav>"
        self.assertEqual(reason(short + '<div id="x"></div><script src="/a.js"></script>'), "the body has 7 words, fewer than 50, and the page loads a script")
        for script in ("<script>a()</script>", '<script type="module" src="a"></script>', '<script type="Text/JavaScript"></script>', '<script type="application/javascript"></script>'):
            self.assertIn("loads a script", reason(short + script))
        self.assertIn("loads a script", reason(short, '<script src="/a.js"></script>'))
        for quiet in ("", ld({"@type": "Thing"}), '<script type="application/json">{}</script>', '<script type="importmap">{}</script>', '<script type="text/template">x</script>',
                      "<template><script>a()</script></template>", '<script src="/a.js"></script>' + menu + "<footer>" + "foot " * 25 + "</footer>",
                      '<script src="/a.js"></script><form><input type="password"></form>' + menu * 2):
            self.assertNotIn("loads a script", reason(short + quiet))
        self.assertEqual(self.page("home")["state"], pp.BEHIND)        # the wall still counts the stored text, without the menu

    def test_the_longest_phrase_takes_a_link(self):
        for path, words, kinds in (("/guest-posts", "Guest posts", ["contribute"]), ("/x", "Media kit", ["advertise"]), ("/media-kit", "Media", ["advertise"]), ("/press", "Press", ["press"]),
                                   ("/x", "Media relations", ["press"]), ("/x", "Partner stories", ["advertise", "listing"]), ("/x", "Shop", [])):
            self.assertEqual(pp.kinds_of_link([words, pp.as_words(path[1:])]), kinds)
        self.assertEqual(self.found(("/guest-posts", "Guest posts"), ("/posts", "Posts")), ([("contribute", HOME + "guest-posts"), ("listing", HOME + "posts")], {}, {}))
        self.assertEqual(self.found(("/guest-posts", "Guest posts")), ([("contribute", HOME + "guest-posts")], {}, {}))
        self.assertEqual(self.found(("/x", "Partner stories"))[2], {"listing": "advertise"})
        self.assertEqual(list(self.found(("https://portal.test/", "Media kit"))[1]), ["advertise"])


class HomeStoredLater(Folder):
    def setUp(self):
        super().setUp()
        self.web = {HOME: answer(doc('<div id="root"></div>', filler=False))}
        self.measure()
        self.assertEqual(self.site()["kinds"]["press"]["state"], pp.NOT_SOUGHT)
        self.sent.clear()

    def look(self, text, name="home.html"):
        self.ok("look", "--out", self.out, "--site", "Fernway", "--kind", "home", "--url", HOME, "--file", self.file(name, text), "--seen-in", "browser")
        self.assertEqual(self.sent, [])
        return self.site()["kinds"]

    PAGE = doc('<a href="/press">Press</a><a href="/partner">Partner stories</a><a href="https://portal.test/w">Write for us</a>', head=FEED_LINK)

    def test_the_links_are_searched(self):
        kinds = self.look(self.PAGE)
        self.assertEqual({k: (v["state"], v["url"]) for k, v in kinds.items()}, {
            "press": (pp.NOT_READ, HOME + "press"), "advertise": (pp.NOT_READ, HOME + "partner"), "listing": (pp.NOT_READ, HOME + "partner"), "feed": (pp.NOT_READ, HOME + "feed"),
            "contribute": (pp.ELSEWHERE, "https://portal.test/w"), "contact": (pp.NOT_FOUND, ""), "about": (pp.NOT_FOUND, "")})
        self.assertEqual((kinds["press"]["reason"], kinds["contact"]["reason"]), (pp.FOUND_LATER, ""))
        found = self.text(pp.FOUND_MD)
        for kind, url in (("press", HOME + "press"), ("advertise", HOME + "partner"), ("feed", HOME + "feed"), ("contribute", "https://portal.test/w")):
            self.assertIn(f"--kind {kind} --url {url}", found)
        self.assertNotIn("--kind listing", found)
        self.assertNotIn("no links to search", found)

    def test_a_page_that_is_read_leaves_the_list(self):
        self.look(self.PAGE)
        self.web.update({HOME + "partner": answer(doc("<h1>Partners</h1>")), HOME + "press": answer("", 404)})
        self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "advertise", "--url", HOME + "partner")
        self.assertIn("404", self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "press", "--url", HOME + "press"))
        kinds = self.site()["kinds"]
        self.assertEqual((kinds["advertise"]["state"], kinds["listing"]["state"], kinds["listing"]["reason"], kinds["press"]["state"]), (pp.READ, pp.READ, "the same page as advertise", pp.ERROR))
        self.sent.clear()
        self.assertEqual(self.look(self.PAGE)["advertise"]["state"], pp.READ)

    def test_a_page_without_links(self):
        self.assertEqual(self.look("Only words", "home.txt")["press"]["state"], pp.NOT_SOUGHT)
        self.look(self.PAGE)
        self.assertEqual(self.look("Only words", "home.txt")["press"]["state"], pp.NOT_READ)

    def test_a_home_page_that_failed(self):
        self.web[HOME] = answer("", 403)
        self.measure("--force")
        self.sent.clear()
        self.ok("look", "--out", self.out, "--site", "Fernway", "--kind", "home", "--file", self.file("h.html", self.PAGE), "--seen-in", "owner")
        self.assertEqual((self.sent, self.site()["kinds"]["press"]["state"]), ([], pp.NOT_READ))


class StoredText(Folder):
    def read(self, body, kind="contact", head="", title=""):
        return pp.make_page("p", kind, "fetched", HOME + "p", "2026-12-30 12:00", pp.Context(["trail running"], {"name": "Acme", "domain": "acme.test"}, pp.Cleaner(), HOME),
                            html_text=doc(body, title, head))

    def texts(self, *args, **kw):
        return [line["text"] for line in self.read(*args, **kw)["lines"] if not line["text"].startswith("Notes for")]

    def test_head_and_body(self):
        self.assertEqual(self.texts("<h1>Hi</h1><nav>Menu</nav><script>x</script><table><tr><td>A</td><td>B</td></tr></table><img src=i alt='A map'><aside>Side</aside><footer>Foot</footer>",
                                    head='<meta name="description" content="What we do"><meta name="author" content="Dana Hale">', title="T"),
                         ["[title] T", "[description] What we do", "[author] Dana Hale", "Hi", "A | B", "[image: A map]", "Side"])

    def test_footer_on_home_only(self):
        self.assertIn("Foot", self.texts("<footer>Foot</footer>", kind="home"))
        self.assertNotIn("Foot", self.texts("<footer>Foot</footer>", kind="about"))

    def test_hidden(self):
        page = self.read('<p>Seen</p><p hidden>One</p><p aria-hidden="true">Two</p><p style="display: none">Three</p>')
        self.assertEqual([page["lines"][n - 1]["text"] for n in page["hidden_lines"]], ["One", "Two", "Three"])

    def test_forms(self):
        def form(inner, attrs=""):
            return next((t for t in self.texts(f"<form {attrs}>{inner}</form>") if t.startswith("[form]")), None)
        self.assertEqual(form('<label>Your name <input name="n"></label><input type="hidden" name="h"><textarea placeholder="Message"></textarea><button>Send</button>', 'action="https://forms.test/x"'),
                         "[form] contact form | fields: Your name, Message | button: Send | sends to: forms.test")
        self.assertIn("sign-up form", form('<input type="email" name="e">'))
        self.assertIn("sign-in form", form('<input name="u"><input type="password" name="p">'))
        self.assertIn("search form", form('<input name="q">'))
        self.assertIn("search form", form('<input name="z">', 'role="search"'))
        self.assertIn("sends to: this site", form('<input name="a"><input name="b">'))
        self.assertIsNone(form("<button>Go</button>"))
        self.assertEqual([c["kind"] for c in self.read('<form><input name="q"></form><form><textarea name="t"></textarea></form>')["candidates"]], ["form"])

    def test_links(self):
        many = "".join(f'<a href="https://h{n}.test/">L{n}</a> ' for n in range(40))
        self.assertEqual(sum(t.startswith("[link]") for t in self.texts(many)), pp.MAX_LINKS_LISTED)
        body = '<a href="https://h.test/">Portal</a><a href="https://www.instagram.com/example-invented-account">Photos</a><a href="/kit.pdf">Kit</a><a href="/x">In</a>'
        self.assertEqual([t for t in self.texts(body) if t.startswith("[link]")],
                         ["[link] Portal | https://h.test/", "[link] Photos | https://www.instagram.com/example-invented-account", "[link] Kit | https://fernway.test/kit.pdf"])
        self.assertEqual([t for t in self.texts(body, kind="home") if t.startswith("[link]")], ["[link] Photos | https://www.instagram.com/example-invented-account"])
        self.assertFalse([t for t in self.texts(body, kind="article") if t.startswith("[link]")])

    def test_markup(self):
        article = {"@type": "NewsArticle", "headline": "Night", "author": [{"name": "Dana Hale"}, {"name": "Bo Lin"}], "datePublished": "2026-11-18T08:00:00Z", "dateModified": "2026-11-20"}
        company = {"@type": "Organization", "name": "Fernway", "contactPoint": {"contactType": "PR", "email": "pr@fernway.test", "telephone": "+1 555"}}
        texts = self.texts(ld([article, company]))
        self.assertIn("[markup Article] Night | author: Dana Hale; Bo Lin | published 2026-11-18 | modified 2026-11-20", texts)
        self.assertIn("[markup Organization] Fernway | contact point: PR | email: pr@fernway.test | telephone: +1 555", texts)
        self.assertFalse([t for t in self.texts(ld(company), kind="article") if "Organization" in t])

    def test_names(self):
        page = self.read('<p>By Bo Lin</p><p>By the sea we ran</p><a rel="author" href="/a">Cy Moe</a>' + ld({"@type": "Article", "author": {"name": "Dana Hale"}}), kind="article",
                         head='<meta name="author" content="Eve Orr">')
        self.assertEqual({(n["name"], n["from"]) for n in page["names"]}, {("Bo Lin", "byline"), ("Cy Moe", "author link"), ("Dana Hale", "markup"), ("Eve Orr", "author tag")})

    def test_dates(self):
        page = self.read("<p>18 November 2026</p><p>Nov 3, 2026</p><p>03/04/2026</p><p>June 2025</p><p>2026-02-30</p><p><time datetime='2026-01-02'>Friday</time></p>", kind="article")
        self.assertEqual([d["dates"] for d in page["dated"]], [["2026-11-18"], ["2026-11-03"], ["2025-06"], ["2026-01-02"]])

    def test_links_out(self):
        page = self.read('<a href="https://a.test" rel="sponsored">1</a><a href="https://b.test" rel="ugc">2</a><a href="https://c.test">3</a><a href="/in">4</a><footer><a href="https://d.test">5</a></footer>',
                         kind="article")
        self.assertEqual(page["links_out"], {"all": 3, "qualified": 2})

    def test_own(self):
        page = self.read('<p>We like Acme tools</p><p>Acmes</p><p><a href="https://www.acme.test/x" rel="nofollow">Tool</a></p>')
        self.assertEqual([(o["what"], o["line"] > 0, o["rel"]) for o in page["own"]], [("name", True, ""), ("link", True, "nofollow")])

    def test_says_no_and_payment(self):
        page = self.read("<p>We DON\u2019T accept posts</p><p>Unsolicited mail</p><p>Accepting ideas</p><p>No guest posting here</p><p>No guest post</p><p>A sponsored post is welcome</p><p>Our rate</p>"
                         "<p>It is 90 minutes</p><p>$90 a month</p>")
        self.assertEqual([e["words"] for e in page["says_no"]], ["don't accept", "unsolicited", "no guest posts"])
        self.assertEqual([e["words"] for e in page["payment"]], ["sponsored post", "rates"])
        self.assertEqual([e["words"] for e in self.read("<p>$90 a month</p><p>EUR 200</p>", kind="advertise")["payment"]], ["$90", "EUR 200"])
        self.assertEqual(self.read("<p>We do not accept sponsored posts</p>", kind="article")["says_no"], [])
        both = self.read("<p>We do not accept sponsored posts</p>")
        self.assertTrue(both["says_no"] and both["payment"])

    def test_cut(self):
        page = self.read("".join(f"<p>{'word ' * 200}</p>" for _ in range(300)))
        self.assertTrue(page["cut"])
        self.assertLessEqual(sum(len(line["text"]) + 1 for line in page["lines"]), pp.MAX_PAGE_CHARS)

    def test_subject_net(self):
        for text, held in (("Trail Running shoes", True), ("trails running", True), ("A trail-running day", True), ("Trail and running", False), ("Contrail running", False)):
            self.assertEqual(bool(pp.terms_in(text, ["trail running"])), held, text)
        self.assertEqual(pp.terms_in("A shoe", ["shoes"]), ["shoes"])


class Masking(Folder):
    ADDRESS = "private@fernway.test"

    def test_content_pages_keep_no_address(self):
        body = (f'<p>Ask {self.ADDRESS} or PRIVATE@Fernway.test</p><a href="mailto:{self.ADDRESS}">{self.ADDRESS}</a><a href="/trail?m=private%40fernway.test">Trail running {self.ADDRESS}</a>'
                + ld({"@type": "Article", "headline": f"By {self.ADDRESS}", "author": {"name": self.ADDRESS}}))
        head = f'<meta name="author" content="{self.ADDRESS}"><meta name="description" content="{self.ADDRESS}">'
        for name in ("night", "blog"):
            self.web[HOME + name] = answer(doc(body, f"Trail running {self.ADDRESS}", head))
        self.web[HOME] = answer(doc('<a href="/blog">Blog</a><a href="/night">Trail running</a>', head=FEED_LINK))
        self.web[HOME + "feed"] = rss(item(f"Trail running {self.ADDRESS}", HOME + "night", "", self.ADDRESS, f"<author>{self.ADDRESS}</author><category>{self.ADDRESS}</category>"),
                                      extra=f"<managingEditor>{self.ADDRESS}</managingEditor><webMaster>{self.ADDRESS}</webMaster>")
        self.measure()
        self.ok("look", "--out", self.out, "--site", "Fernway", "--kind", "other", "--file", self.file("s.txt", f"Ask {self.ADDRESS}"), "--seen-in", "owner", "--note", self.ADDRESS)
        self.assertEqual({p["kind"] for p in self.site()["pages"]}, {"home", "listing", "feed", "article", "other"})
        self.edit(lambda e: e["lines"].append(quote("L1", "covers", "other", 1, "Ask [address not kept]")))
        self.finalize()
        everything = self.everything().lower()
        self.assertNotIn("private@", everything)
        self.assertNotIn("private%40", everything)
        self.assertIn(pp.NOT_KEPT, everything)

    def test_an_address_in_pieces(self):
        self.web[HOME + "robots.txt"] = answer("User-agent: *\nDisallow: /u/private@fernway.test/", kind="text/plain")
        self.web[HOME + "contact"] = redirect(HOME + "c/private@fernway.test")
        self.web[HOME + "night"] = answer(doc("<p>priv<b>ate</b>@<span>fernway.test</span></p><p>priv&#97;te&#64;fernway.test</p><img alt='private@fernway.test' src='x'>"
                                              "<a rel='author' href='/a'>private@fernway.test</a><p>By private@fernway.test</p>"))
        self.measure()
        self.assertNotIn(self.ADDRESS, self.everything())
        self.assertNotIn(self.ADDRESS, self.said)
        self.assertEqual(self.data()["robots"]["https://fernway.test"]["rules"], ["disallow: /u/"])

    def test_contact_page_keeps_it(self):
        self.measure()
        self.assertIn("editors@fernway.test", self.everything())
        self.assertNotIn(self.ADDRESS, self.everything())

    def test_profiles(self):
        self.web[HOME] = answer(doc('<a href="https://www.linkedin.com/in/example-invented-account">Dana</a><a href="https://www.linkedin.com/company/example-invented-company">Us</a><p>linkedin.com/in/example-invented-account</p>'))
        self.measure()
        self.assertNotIn("example-invented-account", self.everything())
        self.assertIn("linkedin.com/company/example-invented-company", self.everything())

    def test_leave_out(self):
        self.web[HOME + "contact"] = answer(doc('<p>Old@Fernway.test or new@fernway.test</p><a href="mailto:old@fernway.test">Old</a><a href="https://birch.test/x">B</a><p>See birch.test/y</p>'))
        path = self.file("out.txt", "old@fernway.test\nbirch.test\n")
        self.assertEqual(self.measure("--leave-out", path)["leave_out"], {"hosts": 1, "addresses": 1})
        everything = self.everything().lower()
        self.assertNotIn("old@", everything)
        self.assertNotIn("birch", everything)
        self.assertIn(pp.LEFT_OUT_MARK, everything)
        self.assertEqual([c["value"] for c in self.page("contact")["candidates"]], ["new@fernway.test"])
        self.edit(lambda e: e.update(first_step="Write to old@fernway.test"))
        self.no(["finalize", "--out", self.out], "old@fernway.test is not one the tool listed")
        self.no(["measure", *self.args("--force", "--leave-out", self.file("bad.txt", "two words\n"))[1:]], "line 1")

    def test_leave_out_covers_subdomains(self):
        self.web[HOME + "contact"] = answer(doc('<p>a@mail.birch.test or see blog.birch.test/x or notbirch.test</p><a href="https://blog.birch.test/x">Blog</a>'))
        self.measure("--leave-out", self.file("out.txt", "birch.test\n"), "--prospect", "Sub=https://www.shop.birch.test/")
        self.assertEqual(self.site(1)["state"], pp.LEFT_OUT)
        self.assertEqual([t for t in self.lines("contact") if "or see" in t], [f"{pp.LEFT_OUT_MARK} or see {pp.LEFT_OUT_MARK} or notbirch.test"])
        self.assertNotIn("blog.birch", self.everything())
        self.assertFalse([u for u in self.sent if "birch" in u])

    def test_mailto(self):
        self.assertEqual(pp.read_mailto("mailto:a%2Bb@x.test,%63@y.test?subject=Hello%20there&body=z@z.test"), (["a+b@x.test", "c@y.test"], "Hello there"))
        self.web[HOME + "contact"] = answer(doc('<a href="MAILTO:a@fernway.test,b@fernway.test?subject=Your%20pitch">Write</a>'))
        self.measure()
        self.assertEqual([t for t in self.lines("contact") if "[mailto]" in t],
                         ["[mailto] a@fernway.test | words: Write | subject: Your pitch", "[mailto] b@fernway.test | words: Write | subject: Your pitch"])

    def test_words_are_not_rebuilt(self):
        self.assertEqual(pp.addresses_in("dana at fernway dot test"), [])

    def test_address_kinds(self):
        for address, kind in (("info@a.test", "role"), ("press-desk@a.test", "role"), ("uk.sales@a.test", "role"), ("dana@a.test", "named or unclear"), ("dana.hale@a.test", "named or unclear"),
                              ("no-reply@a.test", "no reply"), ("DoNotReply@a.test", "no reply"), ("noreply+news@a.test", "no reply")):
            self.assertEqual(pp.address_kind(address), kind, address)
        self.assertEqual(pp.address_domain("a@fernway.test", "blog.fernway.test"), "the site's")
        self.assertEqual(pp.address_domain("a@mail.test", "fernway.test"), "another domain")


class Feeds(Folder):
    def feed(self, body):
        return pp.read_feed(body["body"] if isinstance(body, dict) else body.encode(), HOME + "feed")

    def test_rss(self):
        problem, feed = self.feed(rss(item("One &amp; two", "/a", "Wed, 18 Nov 2026 23:00:00 -0500", "Dana Hale", "<category>Runs</category><category>Hills</category>"),
                                      item("Two", more="<author>bo@a.test (Bo Lin)</author>"), item("Three", more="<author>bo@a.test</author>")))
        self.assertEqual((problem, [pp.feed_line(i) for i in feed["items"]]),
                         ("", ["2026-11-18 | One & two | by Dana Hale | in Runs; Hills", "no date | Two | by Bo Lin", "no date | Three"]))

    def test_atom(self):
        body = ('<feed xmlns="http://www.w3.org/2005/Atom"><title>F</title><author><name>Desk</name><email>d@a.test</email></author>'
                '<entry><title>One</title><link href="/one"/><updated>2026-05-02T00:00:00Z</updated><published>2026-05-01T00:00:00Z</published><author><name>Bo Lin</name></author></entry>'
                "<entry><title>Two</title><updated>2026-04-01T00:00:00Z</updated></entry></feed>")
        self.assertEqual([pp.feed_line(i) for i in self.feed(body)[1]["items"]], ["2026-05-01 | One | by Bo Lin", "2026-04-01 | Two | by Desk"])

    def test_not_read(self):
        self.assertIn("DOCTYPE", self.feed('<!DOCTYPE rss [<!ENTITY a "b">]><rss><channel/></rss>')[0])
        self.assertIn("could not be read", self.feed("<rss><channel>")[0])
        self.assertIn("no feed", self.feed("<urlset/>")[0])

    def test_at_most(self):
        self.assertEqual(len(self.feed(rss(*[item(f"T{n}") for n in range(120)]))[1]["items"]), pp.FEED_ITEMS)

    def test_names_are_counted(self):
        self.measure()
        self.assertEqual([(n["name"], n["items"], n["subject"]) for n in self.page("feed")["names"]], [("Dana Hale", 1, 1), ("Bo Lin", 1, 0)])

    def test_fetch_reads_a_feed(self):
        self.web[HOME] = answer(doc())
        self.measure()
        self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "feed", "--url", HOME + "feed")
        self.assertEqual(self.page("feed")["line_count"], 2)


class Refusals(Filled):
    def test_it_passes(self):
        self.finalize()

    def test_run(self):
        rows = self.rows()
        rows["run"]["fingerprint"] = "x"
        self.save(rows)
        self.bad(lambda e: None, "run is not the one")

    def test_prospects(self):
        self.bad(lambda e: e.update(site="fernway"), "is no prospect of this run", "missing", n=2)

    def test_missing_prospect(self):
        rows = self.rows()
        rows["prospects"] = []
        self.save(rows)
        self.no(["finalize", "--out", self.out], "1 problem", "missing from the file")

    def test_state(self):
        self.bad(lambda e: e.update(state="error"), "state was changed")

    def test_unknown_fields(self):
        self.bad(lambda e: e.update(score=9), "field score is not known")

    def test_unknown_field_in_a_row(self):
        self.bad(self.set("routes", verified="yes"), "field verified is not known")

    def test_unknown_field_in_evidence(self):
        self.bad(lambda e: e["lines"][0]["evidence"][0].update(url="x"), "field url is not known")

    def test_unknown_field_at_the_top(self):
        rows = self.rows()
        rows["extra"] = 1
        self.save(rows)
        self.bad(lambda e: None, "field extra is not known")

    def test_type(self):
        self.bad(self.set("lines", 2, rests_on="A1"), "has to be a list", "rests_on is empty", n=2)
        self.edit(self.set("lines", 2, rests_on=["A1"]))
        self.bad(self.set("writers", note=3), "note has to be a text")

    def test_nothing_filled(self):
        self.bad(lambda e: e.update(lines=[], routes=[], writers=[], articles=[], verdict="", why="", rests_on=[], route="", first_step=""), "no line and no route row")

    def test_id_form(self):
        self.bad(self.set("lines", 2, id="3L"), "the id")

    def test_id_twice(self):
        self.bad(self.set("lines", 2, id="A1"), "used twice")

    def test_section(self):
        self.bad(self.set("lines", section="fees"), 'section "fees"')

    def test_kind_of_a_line(self):
        self.bad(self.set("lines", 2, kind="guess"), 'kind "guess"')

    def test_section_takes_quotes_only(self):
        self.bad(self.set("lines", 2, section="asks"), "takes the kind")

    def test_section_takes_readings_only(self):
        self.bad(self.set("lines", 0, section="caution"), "takes the kind")

    def test_empty_text(self):
        self.bad(self.set("lines", text=" "), "text is empty")

    def test_long_text(self):
        self.bad(self.set("lines", text="a" * 301), "300 is the most")

    def test_no_evidence(self):
        self.bad(self.set("lines", evidence=[]), "1 to 5 evidence")

    def test_too_much_evidence(self):
        self.bad(lambda e: e["lines"][0].update(evidence=e["lines"][0]["evidence"] * 6), "1 to 5 evidence")

    def quoted(self, **fields):
        return lambda e: e["lines"][0]["evidence"][0].update(fields)

    def test_unknown_page(self):
        self.bad(self.quoted(page="team"), "Its pages are home, contribute, contact, feed and article")

    def test_line_outside(self):
        self.bad(self.quoted(line=99), "not on page contribute")

    def test_empty_quote(self):
        self.bad(self.quoted(quote=" "), "quote is empty")

    def test_short_quote(self):
        self.bad(self.quoted(quote="We"), "shorter than 8")

    def test_short_whole_line_is_fine(self):
        self.edit(lambda e: e["lines"].append(quote(
            "L9", "site", "home", next(line["n"] for line in self.page("home")["lines"] if line["text"] == "Fernway"), "Fernway")))
        self.finalize()

    def test_long_quote(self):
        self.bad(self.quoted(quote="a" * 301), "300 is the most")

    def test_quote_not_there(self):
        self.bad(self.quoted(quote="We publish everything we get"), "on no page of this prospect")

    def test_quote_on_another_line(self):
        right = self.at("contribute", "guest articles")
        self.bad(self.quoted(line=right + 1), f"They stand on line {right} of that page")

    def test_quote_on_another_page(self):
        self.bad(self.quoted(quote="A magazine for hill runners"), "They stand on the page home")

    def test_quote_spelling(self):
        self.edit(self.quoted(quote="we PUBLISH  guest articles"))
        self.finalize()

    def test_quote_with_rests_on(self):
        self.bad(self.set("lines", rests_on=["A1"]), "empty rests_on")

    def test_reading_with_evidence(self):
        self.bad(lambda e: e["lines"][2].update(evidence=e["lines"][0]["evidence"]), "a reading has no evidence")

    def rests(self, *refs):
        return self.set("lines", 2, rests_on=list(refs))

    def test_reading_on_nothing(self):
        self.bad(self.rests(), "rests_on is empty")

    def test_reading_on_a_missing_row(self):
        self.bad(self.rests("L7"), "does not exist")

    def test_reading_on_itself(self):
        self.bad(self.rests("L3"), "nothing rests on a reading")

    def test_count_key(self):
        self.bad(self.rests("count:traffic"), "is no count")

    def test_empty_count(self):
        self.web = {HOME: answer(doc('<a href="/write-for-us">W</a>')), HOME + "write-for-us": answer(CONTRIBUTE)}
        self.measure("--force")
        self.edit(lambda e: e.update(lines=[reading("L1", "angle", "Quiet", "count:items.days_since_newest")]))
        self.no(["finalize", "--out", self.out], "1 problem", "has no value")

    def test_absent(self):
        self.edit(self.rests("absent:press"))
        self.finalize()

    def test_absent_that_is_there(self):
        self.bad(self.rests("absent:contact"), 'the state of contact is "read"')

    def test_absent_unknown(self):
        self.bad(self.rests("absent:forum"), "names no kind")

    def test_signal(self):
        self.edit(self.rests("signal:S4"))
        self.finalize()

    def test_signal_not_there(self):
        self.bad(self.rests("signal:S1"), "has no signal S1")

    def test_figure_in_a_quote(self):
        self.edit(lambda e: e["lines"].append(quote("L5", "asks", "contribute", self.at("contribute", "1200"), "Send 800 to 1200 words", "Wants 800 to 1,200 words")))
        self.finalize()
        os.remove(os.path.join(self.out, pp.RESULT_FILE))
        self.bad(self.set("lines", 3, text="Wants 900 words"), "the figure 900 in text")

    def test_figure_in_a_reading(self):
        self.edit(self.set("lines", 2, text="They wrote on it in November 2026, one of 2 items"))
        self.finalize()
        os.remove(os.path.join(self.out, pp.RESULT_FILE))
        self.bad(self.set("lines", 2, text="They have 40 items"), "the figure 40 in text")

    def test_figure_in_why(self):
        self.bad(lambda e: e.update(why="It has 70000 readers"), "the figure 70000 in why")

    def test_a_built_address_anywhere(self):
        built = "dana.hale@fernway.test"
        changes = [self.set("lines", text=f"Write to {built}"), lambda e: e.update(why=built), lambda e: e.update(first_step=built), self.set("routes", note=built)]
        good = self.rows()
        for change in changes:
            self.save(good)
            self.bad(change, built, "never builds or guesses")
        for field, value in (("notes", f"Try {built}"), ("ask", [f"Is {built} right?"])):
            self.save({**good, field: value})
            self.bad(lambda e: None, built, "never builds or guesses")

    def test_a_listed_address_is_fine_in_a_text(self):
        self.edit(lambda e: e.update(first_step="Write to editors@fernway.test"))
        self.finalize()

    def test_a_built_address_as_a_route(self):
        self.bad(self.set("routes", value="dana@fernway.test"), "never builds or guesses", n=2)

    def test_route_on_a_content_page(self):
        self.bad(self.set("routes", page="article", line=1, person=""), "no page for contact")

    def test_route_on_the_wrong_line(self):
        right = self.at("contribute", "[mailto]")
        self.bad(self.set("routes", line=right - 1), f"It listed it on line {right}")

    def test_route_kinds(self):
        def add(**fields):
            base = {"id": "R2", "kind": "form", "value": "", "page": "contact", "line": self.at("contact", "[form]"), "for": "general"}
            return lambda e: e.update(routes=e["routes"][:1] + [{**base, **fields}])
        self.edit(add())
        self.finalize()
        self.edit(add(kind="phone", value="+1-555-0100", line=self.at("contact", "[tel]")))
        self.finalize()
        os.remove(os.path.join(self.out, pp.RESULT_FILE))
        self.bad(add(value="x"), "empty for a form")
        self.bad(add(kind="phone", value="+1-555-0199", line=self.at("contact", "[tel]")), "listed no phone route")
        self.bad(add(kind="fax"), 'kind "fax"')
        self.bad(add(**{"for": "fun"}), 'for "fun"')
        self.bad(add(**{"for": "press"}), 'Use "general", or quote the words')
        self.bad(add(**{"for": "press"}, for_words="For journalists", for_line=1), "for_words", "is not on line 1")

    def test_for_words_are_a_basis(self):
        self.edit(self.set("routes", **{"for": "press"}, for_words="Email the editors", for_line=self.at("contribute", "Email the editors")))
        self.finalize()
        self.assertEqual(self.csv(pp.ROUTES_CSV)[0]["basis"], "the site's words")
        self.assertIn('| press, "Email the editors" |', self.text(pp.PACKS_DIR, "fernway.md"))

    def test_person(self):
        self.bad(self.set("routes", person="Bo Lin"), 'person "Bo Lin"')

    def test_person_too_far(self):
        self.bad(self.set("routes", person_line=1), "more than 3 lines")

    def test_route_twice(self):
        self.bad(lambda e: e["routes"].append({**e["routes"][0], "id": "R2"}), "the same kind, page, line and value")

    def test_writer_name(self):
        self.bad(self.set("writers", line=1), 'name "Dana Hale" is not on line 1')

    def test_writer_without_pieces(self):
        self.bad(self.set("writers", pieces=[]), "pieces is empty")

    def test_writer_with_an_unknown_piece(self):
        self.bad(self.set("writers", pieces=["L1"]), "is no article row")

    def test_writer_of_another_piece(self):
        self.bad(self.set("articles", writer=""), 'the writer of A1 is ""')

    def test_too_many_writers(self):
        self.bad(lambda e: e.update(writers=[{**e["writers"][0], "id": f"W{n}"} for n in range(6)]), "5 is the most")

    def test_article_title(self):
        self.bad(self.set("articles", title="Night running"), 'title "Night running"')

    def test_article_date_form(self):
        self.bad(self.set("articles", date="18.11.2026"), "does not fit")

    def test_article_date_not_there(self):
        self.bad(self.set("articles", date="2026-11-19"), "It reads 2026-11-18 there")

    def test_article_month(self):
        self.edit(self.set("articles", date="2026-11"))
        self.finalize()

    def test_article_lines_too_far(self):
        self.bad(self.set("articles", date_line=9), "more than 5 lines")

    def test_article_writer(self):
        self.bad(self.set("articles", writer="Cy Moe"), 'writer "Cy Moe"', "the writer of A1", n=2)

    def test_article_address(self):
        self.bad(self.set("articles", address=HOME + "made-up"), "not one the tool holds")

    def test_article_twice(self):
        self.bad(lambda e: e["articles"].append({**e["articles"][0], "id": "A2"}), "the same page and line")

    def test_verdict_word(self):
        self.bad(lambda e: e.update(verdict="maybe"), '"maybe" is not known')

    def test_pitch_needs(self):
        self.bad(lambda e: e.update(first_step=""), "pitch needs first_step")
        self.bad(lambda e: e.update(first_step="x", route=""), "pitch needs route")
        self.bad(lambda e: e.update(route="R1", why=""), "pitch needs why")
        self.bad(lambda e: e.update(why="x", rests_on=[]), "pitch needs rests_on", "L2", n=2)

    def test_hold_and_drop_need(self):
        for verdict in ("hold", "drop"):
            self.bad(lambda e: e.update(verdict=verdict, why="", rests_on=["L1"]), f"{verdict} needs why")
            self.bad(lambda e: e.update(verdict=verdict, why="x", rests_on=[]), f"{verdict} needs rests_on")

    def test_verdict_route(self):
        self.bad(lambda e: e.update(route="A1"), "is no route row")

    def test_verdict_reference(self):
        self.bad(lambda e: e.update(rests_on=["L2", "X9"]), '"X9" does not exist')

    def test_pitch_against_a_no(self):
        self.bad(lambda e: e.update(rests_on=["L1"]), "the site says no to something (L2)")
        self.edit(lambda e: e.update(verdict="hold"))
        self.finalize()

    def test_read_again(self):
        self.bad(lambda e: e.update(read_again=False), "set read_again to true")

    def test_all_at_once(self):
        def change(e):
            e["lines"][0].update(section="fees", text="")
            e["articles"][0]["title"] = "Nope"
            e["routes"][0]["person"] = "Nobody"
        self.bad(change, "fees", "text is empty", "Nope", "Nobody", n=4)

    def test_skip_needs_no_rows(self):
        self.edit(lambda e: e.update(lines=[], routes=[], skip="Not a fit"))
        self.finalize()
        self.assertEqual(self.csv(pp.PROSPECTS_CSV), [])
        self.assertIn("Skipped: Not a fit.", self.text(pp.RESULT_MD))


class Signals(Folder):
    def signals(self, *more, today="2026-12-30", chosen="", **kw):
        self.measure("--force", *more, **kw)
        return {s["code"]: s for s in pp.signals_of(self.site(), self.data(), date.fromisoformat(today), chosen)}

    def only(self, contact="", home="", feed=None, head=""):
        self.web = {HOME: answer(doc('<a href="/contact">Contact</a>' + home, head=FEED_LINK if feed else head)), HOME + "contact": answer(doc(contact))}
        if feed:
            self.web[HOME + "feed"] = feed

    FORM = '<form><textarea name="t"></textarea></form>'

    def test_s1(self):
        self.only('<a href="https://x.com/example-invented-account">X</a><a href="https://portal.test/">Portal</a>')
        self.assertIn("S1", self.signals())
        for route in (self.FORM, '<a href="tel:123">Call</a>', "<p>hello@fernway.test</p>"):
            self.only(route)
            self.assertNotIn("S1", self.signals())

    def test_s2(self):
        self.only(self.FORM + '<a href="https://x.com/example-invented-account">X</a>')
        self.assertEqual(self.signals()["S2"]["figures"], [1])
        for more in ('<a href="tel:123">Call</a>', "<p>hello@fernway.test</p>"):
            self.only(self.FORM + more)
            self.assertNotIn("S2", self.signals())
        self.only()
        self.assertNotIn("S2", self.signals())

    def test_s3(self):
        self.only()
        self.assertIn("S3", self.signals())
        self.goal = "press"
        self.assertNotIn("S3", self.signals())
        self.goal, self.web = "guest-article", site()
        self.assertNotIn("S3", self.signals())

    def test_s4_and_s5(self):
        self.only("<p>We do not accept sponsored posts</p>")
        found = self.signals()
        self.assertEqual((found["S4"]["kind"], found["S5"]["kind"]), ("caution", "caution"))
        self.assertEqual(found["S4"]["sentence"], "1 line may say no: contact line 1. Read it before you decide.")
        self.assertIn('rel="sponsored"', found["S5"]["sentence"])
        self.assertIn("contact line 1. Read it: a line can refuse payment as well as ask for it.", found["S5"]["sentence"])
        self.assertIn(pp.ITS_LIST, found["S5"]["basis"])
        self.only("<p>We do not accept sponsored posts</p><p>We do not accept link requests</p>")
        self.assertEqual(self.signals()["S4"]["sentence"], "2 lines may say no: contact line 1, contact line 2. Read them before you decide.")
        self.only("<p>All are welcome</p>")
        self.assertFalse({"S4", "S5"} & set(self.signals()))

    def test_s6(self):
        self.only(feed=rss(item("Old", day="Mon, 29 Dec 2025 08:00:00 GMT"), item("Undated"), item("Future", day="Fri, 01 Jan 2027 08:00:00 GMT")))
        self.assertEqual(self.signals()["S6"]["figures"], [366, 365])
        self.assertNotIn("S6", self.signals(today="2026-12-29"))
        self.only(feed=rss(item("Undated")))
        self.assertNotIn("S6", self.signals())
        self.only()
        self.assertNotIn("S6", self.signals())

    def test_s7(self):
        self.only('<p>Thanks to Acme</p>', home='<footer><a href="https://acme.test" rel="nofollow">x</a></footer>')
        found = self.signals("--own", "Acme=acme.test")["S7"]
        self.assertIn("contact line", found["sentence"])
        self.assertIn("rel: nofollow", found["sentence"])
        self.assertNotIn("S7", self.signals("--own", "Zeta=zeta.test"))

    def test_s8(self):
        self.goal = "link"
        found = self.signals()["S8"]
        self.assertEqual(found["figures"], [2, 1])
        self.assertNotIn("Your goal", found["sentence"])
        self.web[HOME + "night"] = answer(ARTICLE.replace('b">Map', 'b" rel="ugc">Map'))
        self.assertIn("every one of these links is qualified", self.signals()["S8"]["sentence"])
        self.web[HOME + "night"] = answer(doc("<h1>None</h1>"))
        self.assertNotIn("S8", self.signals())

    def test_s9_and_s13(self):
        self.only("<p>dana@fernway.test</p><p>noreply@fernway.test</p>")
        found = self.signals(chosen="dana@fernway.test")
        self.assertIn("The route you chose is one of them", found["S9"]["sentence"])
        self.assertNotIn("The route you chose", found["S13"]["sentence"])
        self.only("<p>info@fernway.test</p>")
        self.assertFalse({"S9", "S13"} & set(self.signals()))

    def test_s10(self):
        for status, state in ((401, pp.BEHIND), (403, pp.REFUSED)):
            self.only()
            self.web[HOME + "contact"] = answer("", status)
            self.assertIn(f"contact ({state})", self.signals()["S10"]["sentence"])
        self.web[HOME + "robots.txt"] = answer("User-agent: *\nDisallow: /contact", kind="text/plain")
        self.assertIn(pp.CLOSED, self.signals()["S10"]["sentence"])
        self.web = site()
        self.web[HOME + "night"] = answer("", 403)          # an article is no page of a contact kind
        self.assertNotIn("S10", self.signals())

    def test_s11(self):
        self.only()
        self.assertIn("S11", self.signals())
        self.web[HOME + "page"] = answer(doc())
        self.assertNotIn("S11", self.signals(prospect="Fernway=" + HOME + "page"))
        self.only(home='<nav><a href="/t">Trail running</a></nav>')
        self.assertNotIn("S11", self.signals())

    def test_s12(self):
        one = [item(f"T{n}", creator="Dana Hale") for n in range(3)]
        self.only(feed=rss(*one, item("Unsigned")))
        self.assertEqual(self.signals()["S12"]["figures"], [3])
        for items in (one[:2], one + [item("Other", creator="Bo Lin")]):
            self.only(feed=rss(*items))
            self.assertNotIn("S12", self.signals())

    def test_nothing_read_no_signal(self):
        self.web = {HOME: answer("", 403)}
        self.assertEqual(self.signals(), {})


class Results(Filled):
    def to_check(self):
        self.finalize()
        return "\n".join(json.loads(self.text(pp.RESULT_FILE))["prospects"][0]["to_check"])

    def test_quiet(self):
        self.assertEqual(self.to_check(), "")

    def test_no_verdict(self):
        self.edit(lambda e: e.update(verdict="", why="", rests_on=[], route="", first_step=""))
        self.assertIn("no verdict yet", self.to_check())
        self.assertIn("write the angle and the verdict for Fernway", self.said)

    def test_the_angle_of_a_drop(self):
        def angle():
            self.finalize()
            return self.text(pp.PACKS_DIR, "fernway.md").split("## The angle\n\n")[1].split("\n\n## ")[0]
        for verdict in ("drop", "hold", "pitch", ""):
            self.edit(lambda e: e.update(verdict=verdict))
            self.assertIn("- Reading: ", angle())
        self.edit(lambda e: e.update(lines=[r for r in e["lines"] if r["section"] != "angle"]))
        for verdict, words in (("drop", "None. A drop needs no angle."), ("hold", "Not written yet."), ("pitch", "Not written yet."), ("", "Not written yet.")):
            self.edit(lambda e: e.update(verdict=verdict))
            self.assertEqual(angle(), words)

    def test_form_and_purpose_and_unquoted_no(self):
        def change(e):
            e["routes"].append({"id": "R2", "kind": "form", "value": "", "page": "contact", "line": self.at("contact", "[form]"), "for": "general"})
            e.update(route="R2", rests_on=["L1"], lines=[r for r in e["lines"] if r["id"] != "L2"])
        self.edit(change)
        found = self.to_check()
        self.assertIn("R2 is a form", found)
        self.assertIn("no line of the section refuses quotes", found)
        rows = self.rows()
        self.goal = "press"
        self.measure("--force")
        self.save({**rows, "run": self.rows()["run"]})
        self.edit(lambda e: e.update(route="R1"))
        self.assertIn("for guest-article, and your goal is press", self.to_check())

    def test_address_kind_look_byline_cut_and_age(self):
        seen = self.file("seen.txt", "Trail running by day\nBy Cy Moe\nPitch dana@fernway.test")
        self.ok("look", "--out", self.out, "--site", "Fernway", "--kind", "about", "--file", seen, "--seen-in", "owner", "--seen-on", "2026-11-01")

        def change(e):
            e["routes"].append({"id": "R2", "kind": "email", "value": "dana@fernway.test", "page": "about", "line": 3, "for": "general"})
            e["articles"].append({"id": "A2", "title": "Trail running by day", "page": "about", "line": 1, "writer": "Cy Moe", "writer_line": 2})
            e["writers"].append({"id": "W2", "name": "Cy Moe", "page": "about", "line": 2, "pieces": ["A2"]})
            e["route"] = "R2"
        self.edit(change)
        data = self.data()
        next(p for p in data["prospects"][0]["pages"] if p["label"] == "home")["cut"] = True
        self.file("run/" + pp.PAGES_FILE, json.dumps(data))
        found = self.to_check()
        for words in ("of the kind named or unclear", "Rows rest on a look, page about: seen by a person, seen on 2026-11-01", "W2, Cy Moe", "Page home was cut", "59 days ago"):
            self.assertIn(words, found)
        self.assertNotIn("W1", found)

    def test_counts(self):
        self.finalize()
        counts = json.loads(self.text(pp.RESULT_FILE))["prospects"][0]["counts"]
        self.assertEqual(set(counts), set(pp.COUNT_KEYS))
        self.assertEqual(counts, {
            "pages": 5, "pages.look": 0, "candidates": 4, "candidates.email": 2, "candidates.form": 1, "candidates.link": 0, "candidates.phone": 1, "items": 2, "items.subject": 1,
            "items.days_since_newest": 42, "items.365d": 2, "names": 2, "articles.read": 1, "links.out": 2, "links.out.qualified": 1, "routes": 1, "writers": 1, "articles": 1, "lines": 3})

    def test_pack(self):
        self.finalize()
        pack = self.text(pp.PACKS_DIR, "fernway.md")
        for words in pp.FIXED_SENTENCES:
            self.assertIn(words, pack)
        line = self.at("contribute", "[mailto]")
        self.assertIn(f"| R1 | email | editors@fernway.test | guest-article (basis: the kind of the page (contribute)) | Dana Hale | contribute line {line} | {HOME}write-for-us | 2026-12-30 | role |", pack)
        order = [pack.index("## " + t) for t in ("The verdict", "What the site is", "Whom it is for", "What it covers", "Who writes there", "What it published", "How it says", "What it asks",
                                                "What it says it does not want", "The angle", "Cautions and signals", "What was not read")]
        self.assertEqual(order, sorted(order))
        self.assertIn("Reading: They wrote on night running (L3, rests on A1, count:items)", pack)
        self.assertIn("press: not found", pack)

    def test_result_page(self):
        rows = self.rows()
        self.save({**rows, "notes": "Look at the shop", "ask": ["Which article first?"]})
        self.finalize()
        text = self.text(pp.RESULT_MD)
        for words in ("## Check before you use it", "Look at the shop", "Which article first?", "R1: Ask first", pp.NOT_THIS, "The tool looked in them only for addresses"):
            self.assertIn(words, text)

    def test_a_chosen_form_and_the_first_line(self):
        def change(e):
            e["routes"].append({"id": "R2", "kind": "form", "value": "", "page": "contact", "line": self.at("contact", "[form]"), "for": "general"})
            e["route"] = "R2"
        self.edit(change)
        self.finalize()
        self.assertIn("1 point to check. Every quote and address was found where the file says. Figures were checked", self.said)
        self.assertIn(f"the form on {HOME}contact", self.text(pp.RESULT_MD))
        row = self.csv(pp.PROSPECTS_CSV)[0]
        self.assertEqual((row["route_value"], row["route_address"], row["to_check"]), ("", HOME + "contact", "1"))

    def test_closed_pages_stand_under_the_routes(self):
        rows = self.rows()
        self.web[HOME] = answer(self.web[HOME]["body"].decode().replace("<nav>", '<nav><a href="/press">Press</a><a href="/about">About</a>'))
        self.web.update({HOME + "press": answer("", 403), HOME + "about": answer("", 401)})
        self.measure("--force")
        self.save({**rows, "run": self.rows()["run"]})
        self.finalize()
        part = self.text(pp.PACKS_DIR, "fernway.md").split("## How it says")[1].split("## ")[0]
        self.assertIn(f"|\n\n- Its press page ({HOME}press) was refused by the server.", part)
        self.assertIn(f"- Its page about itself ({HOME}about) is behind a sign-in. Nobody opened it.", part)

    def test_sheets(self):
        self.finalize()
        for name in (pp.PROSPECTS_CSV, pp.ROUTES_CSV, pp.WRITERS_CSV, pp.ARTICLES_CSV, pp.LINES_CSV, pp.SIGNALS_CSV):
            with open(os.path.join(self.out, name), "rb") as f:
                self.assertTrue(f.read().startswith(b"\xef\xbb\xbf"), name)
            self.assertTrue(self.csv(name), name)
        route = self.csv(pp.ROUTES_CSV)[0]
        self.assertEqual((route["address_kind"], route["domain"], route["chosen"], route["seen_by"], route["read_on"]), ("role", "the site's", "yes", "the tool", "2026-12-30"))
        self.assertEqual(self.csv(pp.ARTICLES_CSV)[0]["terms"], "trail running")
        self.assertEqual(self.csv(pp.WRITERS_CSV)[0]["titles"], "Trail running at night")

    def test_apostrophe(self):
        for sign in "=+-@":
            self.assertEqual(pp._cell(sign + "x"), "'" + sign + "x")
        self.assertEqual((pp._cell(-3), pp._cell("a=b"), pp._cell(None)), (-3, "a=b", ""))

    def test_finalize_again_after_a_skip(self):
        self.finalize()
        self.edit(lambda e: e.update(skip="No"))
        self.finalize()
        self.assertFalse(os.path.exists(os.path.join(self.out, pp.PACKS_DIR, "fernway.md")))


class LaterRun(Filled):
    def again(self, *more):
        self.first, self.out = self.out, self.path("again")
        self.ok(*self.args("--previous", self.first, *more))
        self.file_name = "again/" + pp.ROWS_FILE

    def save(self, rows):
        with open(os.path.join(self.out, pp.ROWS_FILE), "w", encoding="utf-8") as f:
            json.dump(rows, f)

    def test_same(self):
        self.again()
        entry = self.rows()["prospects"][0]
        self.assertNotIn("read_again", entry)
        self.assertEqual([len(entry[k]) for k in pp.ROW_LISTS], [3, 1, 1, 1])
        self.assertEqual((entry["verdict"], entry["why"], entry["rests_on"], entry["route"], entry["first_step"]), ("", "", [], "", ""))
        self.assertEqual({r["change"] for r in self.csv(pp.SINCE_CSV)}, {"unchanged"})
        self.finalize()
        self.assertEqual([(c["what"], c["before"], c["after"]) for c in self.csv(pp.CHANGES_CSV)], [("verdict", "pitch", "none yet")])

    def test_changed(self):
        self.web[HOME + "write-for-us"] = answer(CONTRIBUTE.replace("<p>We do not accept link requests</p>", "<p>New line</p><p>Another</p>"))
        self.web[HOME + "contact"] = answer("", 500)
        self.web[HOME] = answer(self.web[HOME]["body"].decode().replace("<nav>", '<nav><a href="/about">About</a>'))
        self.web[HOME + "about"] = answer(doc("<h1>About</h1>"))
        self.again()
        self.assertEqual({r["label"]: r["change"] for r in self.csv(pp.SINCE_CSV)},
                         {"home": "unchanged", "contribute": "text changed", "contact": "not read this time", "about": "new in this run", "feed": "unchanged", "article": "unchanged"})
        row = next(r for r in self.csv(pp.SINCE_CSV) if r["label"] == "contribute")
        self.assertEqual((row["lines_came"], row["lines_went"], row["came"]), ("2", "1", "New line / Another"))
        self.assertIs(self.rows()["prospects"][0]["read_again"], False)
        err = self.no(["finalize", "--out", self.out], "set read_again to true", "We do not accept link requests", "It listed it on line")
        self.assertIn("contact (not there)", err)

        def change(e):
            e["read_again"] = True
            e["lines"] = [r for r in e["lines"] if r["id"] != "L2"] + [quote("L4", "refuses", "contribute", self.at("contribute", "New line"), "New line")]
            e["routes"][0].update(line=self.at("contribute", "[mailto]"), person_line=self.at("contribute", "Editor"))
        self.edit(change)
        self.finalize()
        self.assertEqual([(c["what"], c["name"], c["change"]) for c in self.csv(pp.CHANGES_CSV)], [("refuses", "L4", "came"), ("refuses", "L2", "went"), ("verdict", "Fernway", "changed")])

    def test_the_mark_goes_away(self):
        good = self.web[HOME + "contact"]
        self.web[HOME + "contact"] = answer("", 500)
        self.again()
        self.assertIs(self.rows()["prospects"][0]["read_again"], False)
        self.web[HOME + "contact"] = good
        self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "contact", "--url", HOME + "contact")
        self.assertNotIn("read_again", self.rows()["prospects"][0])

    def test_removing_the_mark_does_not_help(self):
        self.web[HOME + "contact"] = answer("", 500)
        self.again()
        self.edit(lambda e: e.pop("read_again"))
        self.no(["finalize", "--out", self.out], "set read_again to true")

    def test_an_address_that_is_gone(self):
        self.web[HOME + "write-for-us"] = answer(CONTRIBUTE.replace("mailto:editors@", "mailto:desk@"))
        self.again()
        self.edit(lambda e: e.update(read_again=True))
        self.no(["finalize", "--out", self.out], "editors@fernway.test is not one the tool listed")

    def test_leave_out_counts_for_the_old_run(self):
        self.again("--leave-out", self.file("out.txt", "editors@fernway.test\n"))
        self.assertNotIn("editors@", self.everything())
        self.assertEqual(self.rows()["prospects"][0]["routes"], [])

    def test_nothing_last_time(self):
        self.again("--prospect", "Birch=https://birch.test/")
        self.web["https://birch.test/"] = answer(doc("<h1>Birch</h1>"))
        self.ok("fetch", "--out", self.out, "--site", "Birch", "--kind", "other", "--url", "https://birch.test/")
        self.edit(lambda e: e.update(skip="Later"), n=1)
        self.finalize()
        self.assertIn("not compared: nothing was read of it last time", [c["change"] for c in self.csv(pp.CHANGES_CSV)])

    def test_nothing_read_this_time(self):
        good = self.web
        self.web = {HOME: answer("", 500)}
        self.again()
        entry = self.rows()["prospects"][0]
        self.assertEqual(entry["skip"], "error: the server answered 500")
        self.assertNotIn("read_again", entry)
        self.assertEqual([entry[k] for k in pp.ROW_LISTS], [[], [], [], []])
        self.assertIn("the rows of last time were not carried over", self.text(pp.FOUND_MD))
        self.finalize()
        self.assertEqual([c["change"] for c in self.csv(pp.CHANGES_CSV)], ["not compared: it is skipped this time"])
        self.web = good
        self.ok("fetch", "--out", self.out, "--site", "Fernway", "--kind", "contribute", "--url", HOME + "write-for-us")
        entry = self.rows()["prospects"][0]
        self.assertEqual((entry["skip"], entry["state"], entry["lines"]), ("", pp.READ, []))
        self.assertNotIn("read_again", entry)
        self.edit(lambda e: e["lines"].append(quote("L1", "accepts", "contribute", self.at("contribute", "guest articles"), "We publish guest articles")))
        self.finalize()

    def test_same_folder(self):
        self.no(self.args("--force", "--previous", self.out), "same folder")


class TheFiles(unittest.TestCase):
    """The script itself: what it says it does."""

    def test_no_other_method_and_no_way_round_robots(self):
        with open(pp.__file__, encoding="utf-8") as f:
            source = f.read()
        self.assertEqual(set(re.findall(r'method="(\w+)"', source)), {"GET"})
        self.assertNotIn("ignore-robots", source)


if __name__ == "__main__":
    unittest.main()
