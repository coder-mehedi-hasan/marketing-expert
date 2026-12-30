#!/usr/bin/env python3
"""Offline tests for podcast_shortlist.py. No network, no real key, no waiting. Every show, person and company is invented.

Run:
    python3 -m unittest test_podcast_shortlist -v
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest import mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import podcast_shortlist as ps  # noqa: E402
import podcastindex  # noqa: E402
from sitecrawl import Response  # noqa: E402

KEY, SECRET = "FAKE-KEY-FOR-TESTS", "fake-secret-for-tests"
TODAY = date(2026, 12, 30)
FEED = "https://feeds.lumo.test/show.xml"
SITE = "https://lumo.test/"
HEAD = ('<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:podcast="https://podcastindex.org/namespace/1.0" '
        'xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom">')
MUTED = "secret-owner@hidden.test"


def ago(days: int) -> str:
    return (TODAY - timedelta(days=days)).isoformat()


def pub(days: int) -> str:
    return (TODAY - timedelta(days=days)).strftime("%a, %d %b %Y 09:00:00 +0000")


def item(title: str, days: int | None = 3, text: str = "", enclosure: bool = True, more: str = "") -> str:
    return (f"<item><title>{title}</title>" + (f"<pubDate>{pub(days)}</pubDate>" if days is not None else "") + f"<guid>g-{title}</guid>"
            + (f"<description><![CDATA[{text}]]></description>" if text else "") + ('<enclosure url="https://a.test/1.mp3" length="1" type="audio/mpeg"/>' if enclosure else "")
            + more + "</item>")


def feed(*items: str, title: str = "Lumo Talks", channel: str = "", description: str = "A show on pricing.", link: str = SITE, language: str = "en") -> str:
    return (f'<?xml version="1.0" encoding="UTF-8"?>{HEAD}<channel><title>{title}</title><link>{link}</link><description><![CDATA[{description}]]></description>'
            + (f"<language>{language}</language>" if language else "") + channel + "".join(items) + "</channel></rss>")


def unix(days: int) -> int:
    return int(datetime(TODAY.year, TODAY.month, TODAY.day, 9, tzinfo=timezone.utc).timestamp()) - days * 86400


def api_feed(number: int, title: str, **more) -> dict:
    return {"id": number, "title": title, "url": f"https://feeds.test/{number}.xml", "originalUrl": f"https://old.test/{number}.xml", "link": f"https://show{number}.test/",
            "description": f"All about {title}.", "author": "Studio North", "ownerName": "Hidden Owner", "language": "en", "dead": 0, "locked": 0, "episodeCount": 40,
            "newestItemPubdate": unix(3), "lastGoodHttpStatusTime": unix(1), "podcastGuid": f"guid-{number}", "categories": {"9": "Business"}, "medium": "podcast", **more}


def api_episode(title: str, days: int = 3, **more) -> dict:
    return {"title": title, "datePublished": unix(days), "guid": f"g-{title}", "link": "https://show.test/e", "description": "On pricing.", "duration": 1800,
            "episodeType": "full", "episode": 5, "season": 1, **more}


class FakeApi:
    """The Podcast Index, from tables. A value that is a number is a status."""

    def __init__(self):
        self.terms, self.titles, self.people, self.episodes, self.feeds, self.sent = {}, {}, {}, {}, {}, []

    def __call__(self, url, headers):
        parts = urlsplit(url)
        q = parse_qs(parts.query)
        value = (q.get("q") or q.get("id"))[0]
        kind = parts.path.split("/api/1.0/")[1]
        self.sent.append((kind, value))
        table, field, empty = {"search/byterm": (self.terms, "feeds", []), "search/bytitle": (self.titles, "feeds", []), "search/byperson": (self.people, "items", []),
                               "episodes/byfeedid": (self.episodes, "items", [api_episode("Pricing with Ana Berg")]), "podcasts/byfeedid": (self.feeds, "feed", {})}[kind]
        answer = table.get(value, empty)
        if isinstance(answer, int):
            return answer, b'{"status": "false", "description": "no"}'
        return 200, json.dumps({"status": "true", field: answer}).encode()


class Case(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.base = holder.name
        self.dir = os.path.join(self.base, "run")
        self.api, self.web, self.requests, self.slept, self.printed = FakeApi(), {}, [], [], ""
        patch = mock.patch.dict(os.environ, {podcastindex.KEY_VAR: KEY, podcastindex.SECRET_VAR: SECRET})
        patch.start()
        self.addCleanup(patch.stop)

    # -- the fake web ------------------------------------------------------

    def fetch(self, url, method="GET", headers=None, timeout=0, max_bytes=0):
        self.requests.append(url)
        self.assertEqual("GET", method)
        self.assertEqual({"User-Agent": ps.USER_AGENT}, headers)
        answer = self.web.get(url, 404)
        if isinstance(answer, Response):
            return answer
        if isinstance(answer, int):
            return Response(url, answer) if answer else Response(url, 0, error="timeout")
        if isinstance(answer, str) and answer.startswith("->"):
            return Response(url, 301, headers={"location": answer[2:]})
        body = answer if isinstance(answer, bytes) else answer.encode()
        kind = "application/rss+xml" if b"<rss" in body[:200] else "text/html; charset=utf-8" if b"<" in body[:20] else "text/plain"
        return Response(url, 200, headers={"content-type": kind}, body=body[:max_bytes], truncated=len(body) > max_bytes)

    # -- running -----------------------------------------------------------

    def run_tool(self, *argv) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ps.main([str(a) for a in argv], api_fetch=self.api, fetch=self.fetch, sleep=self.slept.append, now=lambda: datetime(2026, 12, 30, 12, tzinfo=timezone.utc))
        self.printed += out.getvalue() + err.getvalue()
        return code, out.getvalue(), err.getvalue()

    def ok(self, step, *argv) -> str:
        code, out, err = self.run_tool(step, "--out", self.dir, *argv)
        self.assertEqual((0, ""), (code, err))
        return out

    def refused(self, step, *argv) -> str:
        code, _, err = self.run_tool(step, "--out", self.dir, *argv)
        self.assertEqual(2, code)
        self.assertTrue(err.strip())
        return err

    def collect(self, *argv) -> dict:
        self.ok("collect", "--subject", "pricing", *argv)
        return self.data()

    def one(self, *items, argv=(), **more) -> dict:
        """The show of a run with one feed."""
        self.web[FEED] = feed(*items, **more)
        return self.collect("--feed", FEED, "--force", *argv)["shows"][0]

    def data(self) -> dict:
        return json.loads(self.read(ps.SHOWS_FILE))

    def read(self, name) -> str:
        with open(os.path.join(self.dir, name), encoding="utf-8") as f:
            return f.read()

    def rows(self, name) -> list[dict]:
        with open(os.path.join(self.dir, name), encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def everything(self) -> str:
        text = ""
        for folder, _, names in os.walk(self.base):
            for name in names:
                with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as f:
                    text += f.read()
        return text

    def fill(self, **changes) -> dict:
        """Change the agent's file: s01={...} for a row, any other name for the top."""
        path = os.path.join(self.dir, ps.LIST_FILE)
        chosen = json.loads(self.read(ps.LIST_FILE))
        for name, value in changes.items():
            row = next((r for r in chosen["shows"] if r["show"] == name), None)
            if row is None:
                chosen[name] = value
            else:
                row.update(value)
        ps.save_json(path, chosen)
        return chosen


class FindingTests(Case):
    def test_order_is_by_rank_and_the_first_place_keeps_every_source(self):
        self.api.terms = {"pricing": [api_feed(1, "One"), api_feed(2, "Two")], "saas": [api_feed(3, "Three"), api_feed(1, "One")]}
        self.api.titles = {"Four": [api_feed(9, "Four and more"), api_feed(4, "FOUR")]}
        self.api.people = {"Ana Berg": [{**api_episode("With Ana Berg"), "feedId": 5, "feedTitle": "Five"}, {**api_episode("Again"), "feedId": 5, "feedTitle": "Five"}]}
        self.api.feeds = {"5": api_feed(5, "Five")}
        shows = self.collect("--term", "pricing", "--term", "saas", "--title", "four", "--peer", "Ana Berg")["shows"]
        self.assertEqual(["One", "Three", "Five", "Two"], [s["title"] for s in shows])
        self.api.titles = {"four": [api_feed(9, "Four and more"), api_feed(4, "FOUR")]}
        shows = self.collect("--term", "pricing", "--term", "saas", "--title", "four", "--peer", "Ana Berg", "--force")["shows"]
        self.assertEqual(["One", "Three", "FOUR", "Five", "Two"], [s["title"] for s in shows])
        self.assertEqual([{"by": "term", "value": "pricing"}, {"by": "term", "value": "saas"}], shows[0]["found_by"])
        self.assertEqual(["s01", "s02", "s03", "s04", "s05"], [s["id"] for s in shows])

    def test_a_near_title_is_not_taken_and_is_listed(self):
        self.api.titles = {"Lumo": [api_feed(9, "Lumo Extra")]}
        self.assertEqual([], self.collect("--title", "Lumo")["shows"])
        self.assertIn("The titles that came back: Lumo Extra", self.read(ps.FOUND_MD))

    def test_person_search_is_grouped_and_says_where_the_name_stands(self):
        self.api.people = {"Ana Berg": [{**api_episode("Value with Ana Berg"), "feedId": 5}, {**api_episode("B", description="We hear Ana Berg."), "feedId": 5},
                                        {**api_episode("C"), "feedId": 5}]}
        self.api.feeds = {"5": api_feed(5, "Five")}
        show = self.collect("--peer", "Ana Berg")["shows"][0]
        self.assertEqual(["in the title", "in the description", "not in the text that came back"], [h["where"] for h in show["person_hits"]])
        self.assertEqual([("search/byperson", "Ana Berg"), ("podcasts/byfeedid", "5"), ("episodes/byfeedid", "5")], self.api.sent)
        self.assertEqual("https://show5.test/", show["site_url"])

    def test_cap_counts_what_was_read_and_user_feeds_come_first(self):
        self.web[FEED] = feed(item("A"))
        self.api.terms = {"pricing": [api_feed(1, "Gone", dead=1), api_feed(2, "Deutsch", language="de"), api_feed(3, "Three"), api_feed(4, "Four")]}
        shows = self.collect("--feed", FEED, "--feed", "https://none.test/x", "--term", "pricing", "--lang", "en", "--max-shows", "2")["shows"]
        self.assertEqual([ps.READ, ps.ERROR, ps.DEAD, ps.LEFT_OUT, ps.READ, ps.FOUND_ONLY], [s["state"] for s in shows])
        rows = json.loads(self.read(ps.LIST_FILE))["shows"]
        self.assertEqual(6, len(rows))
        self.assertEqual(("drop", "ended"), (rows[2]["decision"], rows[2]["drop_reason"]))
        self.assertTrue(all(bool(r["skip"]) == (s["state"] != ps.READ) for r, s in zip(rows, shows)))

    def test_the_budget_runs_out_and_the_run_goes_on(self):
        self.api.terms = {"pricing": [api_feed(1, "One"), api_feed(2, "Two")]}
        with mock.patch.object(podcastindex.PodcastIndex.__init__, "__defaults__", (None, None, None, 2, 1.0) + podcastindex.PodcastIndex.__init__.__defaults__[5:]):
            shows = self.collect("--term", "pricing")["shows"]
        self.assertEqual([ps.READ, ps.FOUND_ONLY], [s["state"] for s in shows])
        self.assertIn("the call budget of this run was used up", shows[1]["skip"])

    def test_languages(self):
        for language, wanted, kept in (("en-US", ["en"], True), ("en_GB", ["en"], True), ("", ["en"], True), ("eng", ["en"], False), ("de", ["en", "de"], True), ("de", [], True)):
            self.assertEqual(kept, ps.language_kept(language, wanted), (language, wanted))
        self.web[FEED] = feed(item("A"), language="")
        self.collect("--feed", FEED, "--lang", "en")
        self.assertIn("No language stated: s01", self.read(ps.FOUND_MD))

    def test_a_show_found_and_given_is_read_from_the_feed_once(self):
        for address in ("http://feeds.test/1.xml", "https://old.test/1.xml"):
            self.api.sent, self.requests = [], []
            self.web[address] = feed(item("From the feed"))
            self.api.terms = {"pricing": [api_feed(1, "One")]}
            shows = self.collect("--feed", address, "--term", "pricing", "--force")["shows"]
            self.assertEqual(1, len(shows))
            self.assertEqual(("From the feed", "1", ago(1)), (shows[0]["episodes"][0]["title"], shows[0]["feed_id"], shows[0]["index_pulled"]))
            self.assertEqual([("feed", address), ("term", "pricing")], [(f["by"], f["value"]) for f in shows[0]["found_by"]])
            self.assertEqual([("search/byterm", "pricing")], self.api.sent)

    def test_an_unread_feed_that_the_index_has_is_read_through_the_index(self):
        self.web["https://feeds.test/1.xml"] = 403
        self.api.terms = {"pricing": [api_feed(1, "One")]}
        show = self.collect("--feed", "https://feeds.test/1.xml", "--term", "pricing")["shows"][0]
        self.assertEqual((ps.READ, "api", "One"), (show["state"], show["source"], show["title"]))
        self.assertIn("the feed itself was not read", show["notes"][0])

    def test_me_is_evidence_and_no_candidate(self):
        self.api.terms = {"pricing": [api_feed(1, "One")]}
        self.api.people = {"Mia Holt": [{**api_episode("Old one with Mia Holt", 400), "feedId": 1, "feedTitle": "One"},
                                        {**api_episode("Other"), "feedId": 7, "feedTitle": "Seven"}]}
        data = self.collect("--term", "pricing", "--me", "Mia Holt")
        self.assertEqual(["One"], [s["title"] for s in data["shows"]])
        self.assertEqual("in the title", data["shows"][0]["already_guest"][0]["where"])
        self.assertIn(f'not in this run: Seven. "Other" ({ago(3)}), not in the text that came back.', self.read(ps.FOUND_MD))
        self.assertIn("in the title (not among the episodes read, so no row can name it)", self.read(ps.FOUND_MD))

    def test_an_episode_found_for_two_forms_of_the_name_stands_once(self):
        hit = {"feed_id": "7", "show_title": "", "guid": "g", "title": "A", "date": "2026-12-01"}
        lines = ps.elsewhere_lines([{**hit, "where": "not in the text that came back"}, {**hit, "where": "in the title"}, {**hit, "guid": "h", "title": "B", "date": "2026-12-02", "where": "in the description"}])
        self.assertEqual(["The person search found the guest's name in a show that is not in this run: feed 7. \"B\" (2026-12-02), in the description; \"A\" (2026-12-01), in the title."], lines)

    def test_a_peer_episode_that_was_not_read_is_marked(self):
        self.api.people = {"Ana Berg": [{**api_episode("Pricing with Ana Berg"), "feedId": 5}, {**api_episode("Old with Ana Berg", 700), "feedId": 5}]}
        self.api.feeds = {"5": api_feed(5, "Five")}
        self.collect("--peer", "Ana Berg")
        self.assertIn(f"- Ana Berg: Pricing with Ana Berg ({ago(3)}), in the title\n", self.read(ps.FOUND_MD))
        self.assertIn(f"- Ana Berg: Old with Ana Berg ({ago(700)}), in the title (not among the episodes read, so no row can name it)\n", self.read(ps.FOUND_MD))

    def test_owner_names_are_not_stored(self):
        self.api.terms = {"pricing": [api_feed(1, "One")]}
        self.collect("--term", "pricing")
        self.assertNotIn("Hidden Owner", self.everything())

    def test_api_failures(self):
        self.api.terms = {"pricing": 401}
        self.assertIn("3 minute", self.refused("collect", "--subject", "x", "--term", "pricing"))
        self.assertFalse(os.path.exists(self.dir))
        self.api.terms = {"pricing": 400, "saas": [api_feed(1, "One")]}
        self.assertEqual(1, len(self.collect("--term", "pricing", "--term", "saas")["shows"]))
        self.api.episodes = {"1": 429}
        self.assertEqual(ps.FOUND_ONLY, self.collect("--term", "saas", "--force")["shows"][0]["state"])


class FeedTests(Case):
    def state(self, url=FEED) -> tuple[str, str]:
        show = self.collect("--feed", url, "--force")["shows"][0]
        return show["state"], show["reason"]

    def test_states(self):
        robots = "https://feeds.lumo.test/robots.txt"
        good = feed(item("A"))
        for page, rules, state in ((good, 404, ps.READ), (good, 500, ps.NOT_READ), (good, 0, ps.NOT_READ), (good, 429, ps.NOT_READ),
                                   (good, "User-agent: podcast-shortlist\nDisallow: /", ps.CLOSED), (good, "User-agent: *\nCrawl-delay: 31", ps.NOT_READ),
                                   (good, "User-agent: *\nCrawl-delay: 30", ps.READ), (401, 404, ps.REFUSED), (403, 404, ps.REFUSED), (429, 404, ps.REFUSED),
                                   (404, 404, ps.ERROR), (410, 404, ps.ERROR), (503, 404, ps.ERROR), (0, 404, ps.ERROR), ("<html><body>x</body></html>", 404, ps.NOT_RSS),
                                   ('<feed xmlns="http://www.w3.org/2005/Atom"></feed>', 404, ps.NOT_RSS), ('{"a": 1}', 404, ps.NOT_RSS)):
            self.web = {FEED: page, robots: rules}
            self.requests = []
            self.assertEqual(state, self.state()[0], (page if isinstance(page, int) else page[:30], rules))
            if state in (ps.CLOSED, ps.NOT_READ):
                self.assertEqual([robots], self.requests)
        self.assertIn("--feed-file for a feed", ps.NEXT_STEP[ps.CLOSED])

    def test_robots_redirects(self):
        self.web = {FEED: feed(item("A")), "https://feeds.lumo.test/robots.txt": "->https://r.test/0"}
        self.web.update({f"https://r.test/{n}": f"->https://r.test/{n + 1}" for n in range(4)})
        self.web["https://r.test/4"] = "User-agent: *\nDisallow: /"
        self.assertEqual(ps.CLOSED, self.state()[0])
        self.web["https://r.test/4"], self.web["https://r.test/5"] = "->https://r.test/5", ""
        self.assertEqual(ps.NOT_READ, self.state()[0])

    def test_a_feed_that_moved_to_another_host_is_followed_under_its_robots(self):
        self.web = {FEED: "->https://new.test/f.xml", "https://new.test/f.xml": feed(item("A"))}
        show = self.collect("--feed", FEED)["shows"][0]
        self.assertEqual((ps.READ, "https://new.test/f.xml"), (show["state"], show["feed_url"]))
        self.assertIn("leads to another host", show["notes"][0])
        self.assertIn("https://new.test/robots.txt", self.requests)
        self.web["https://new.test/robots.txt"] = "User-agent: *\nDisallow: /"
        self.assertEqual(ps.CLOSED, self.state()[0])

    def test_pause_between_requests_to_one_host(self):
        self.web[FEED] = feed(item("A"))
        self.collect("--feed", FEED)
        self.assertEqual([2.0], self.slept)

    def test_size_limit_and_a_feed_that_breaks(self):
        self.web[FEED] = feed(item("A"), item("B"), item("C"))
        with mock.patch.object(ps, "MAX_FEED_BYTES", self.web[FEED].index("<item><title>C") + 20):
            show = self.collect("--feed", FEED)["shows"][0]
        self.assertEqual(["A", "B"], [e["title"] for e in show["episodes"]])
        self.assertIn("only its first 2 items could be read", show["notes"][0])
        self.web[FEED] = feed(item("A")).replace("</channel></rss>", "<item><broken")
        self.assertEqual((ps.READ), self.state()[0])
        self.web[FEED] = feed(item("A")).split("</item>")[0]
        self.assertEqual(ps.ERROR, self.state()[0])

    def test_entities_are_refused_before_the_parser(self):
        body = '<?xml version="1.0"?><!DOCTYPE rss [<!entity a "b">]>' + feed(item("A")).split("?>", 1)[1]
        for content in (body, body.encode("utf-16")):
            self.web[FEED] = content
            with mock.patch.object(ps.ET, "iterparse", side_effect=AssertionError):
                self.assertEqual((ps.NOT_READ, "the file declares entities"), self.state())

    def test_namespaces_without_regard_to_case(self):
        text = feed(item("A", more="<podcast:person role='Guest'>Ana Berg</podcast:person>"), channel="<itunes:author>North</itunes:author>")
        self.web[FEED] = text.replace("www.itunes.com/dtds/podcast-1.0.dtd", "www.iTunes.com/DTDs/Podcast-1.0.dtd").replace("podcastindex.org/namespace", "podcastindex.org/Namespace")
        show = self.collect("--feed", FEED)["shows"][0]
        self.assertEqual(("North", ["person tag"]), (show["author"], show["episodes"][0]["signs"]))

    def test_dates_enclosures_and_the_order_of_references(self):
        show = self.one(item("Undated 1", None), item("Old", 20), item("Text only", 1, enclosure=False), item("Trailer", 2, more="<itunes:episodeType>trailer</itunes:episodeType>"),
                        item("Tomorrow", -1), item("Undated 2", None), item("New", 1))
        self.assertEqual(["Tomorrow", "New", "Trailer", "Old", "Undated 1", "Undated 2"], [e["title"] for e in show["episodes"]])
        self.assertEqual("s01/e01", show["episodes"][0]["ref"])
        self.assertEqual((1, 4, ago(1), 2), (show["no_enclosure"], show["figures"]["full_episodes_read"], show["figures"]["latest_date"], show["figures"]["in_last_90_days"]))
        self.assertIn("1 dated after today; 1 trailer or bonus; 1 with no enclosure", self.read(ps.FOUND_MD))

    def test_the_latest_are_kept(self):
        show = self.one(item("Old", 30), item("Undated", None), item("New", 1), argv=("--episodes", "2"))
        self.assertEqual(["New", "Old"], [e["title"] for e in show["episodes"]])

    def test_dates_are_utc(self):
        self.assertEqual("2026-12-30", ps.from_pubdate("Tue, 29 Dec 2026 23:30:00 -0500")[:10])
        self.assertEqual("2026-12-29", ps.from_pubdate("Wed, 30 Dec 2026 01:00:00 +0200")[:10])
        self.assertEqual("", ps.from_pubdate("soon"))
        self.assertEqual("2026-12-30", ps.from_unix(1798588800)[:10])

    def test_tags_that_are_never_read(self):
        channel = (f"<itunes:owner><itunes:name>Hidden Owner</itunes:name><itunes:email>{MUTED}</itunes:email></itunes:owner><managingEditor>{MUTED}</managingEditor>"
                   f"<webMaster>{MUTED}</webMaster><podcast:locked owner=\"{MUTED}\">yes</podcast:locked>")
        show = self.one(item("A", more=f"<author>{MUTED}</author>"), channel=channel)
        self.assertEqual("yes", show["locked"])
        self.fill(s01={"decision": "drop", "drop_reason": "no guests"})
        self.ok("finalize")
        self.assertNotIn(MUTED, self.everything() + self.printed)
        self.assertNotIn("Hidden Owner", self.everything() + self.printed)

    def test_channel_fields(self):
        channel = ('<itunes:category text="Business"><itunes:category text="Careers"/></itunes:category><itunes:type>episodic</itunes:type><itunes:explicit>false</itunes:explicit>'
                   "<podcast:guid>abc</podcast:guid><podcast:medium>podcast</podcast:medium><itunes:summary>A much longer summary of the show than the description.</itunes:summary>"
                   '<itunes:new-feed-url>https://moved.test/f</itunes:new-feed-url><image><title>Wrong</title></image><atom:link rel="self" href="https://self.test/f"/>')
        show = self.one(item("A", more="<itunes:duration>1:02:03</itunes:duration><itunes:episode>7</itunes:episode>"), channel=channel)
        self.assertEqual(["Business", "Careers"], show["categories"])
        self.assertEqual(("Lumo Talks", "abc", "episodic"), (show["title"], show["podcast_guid"], show["itunes_type"]))
        self.assertIn("much longer", show["description"][0])
        self.assertIn("https://moved.test/f", show["notes"][0])
        self.assertEqual((3723, "7"), (show["episodes"][0]["duration"], show["episodes"][0]["number"]))

    def test_feed_file_sends_no_request(self):
        path = os.path.join(self.base, "saved.xml")
        ps.save_text(path, feed(item("A"), channel='<atom:link rel="self" href="https://self.test/f"/>'))
        show = self.collect("--feed-file", path)["shows"][0]
        self.assertEqual(([], ps.READ, "https://self.test/f"), (self.requests, show["state"], show["feed_url"]))
        self.assertNotIn(self.base, self.read(ps.SHOWS_FILE) + self.read(ps.FOUND_MD) + self.read(ps.LIST_FILE))

    def test_feeds_file_and_a_feed_given_twice(self):
        path = os.path.join(self.base, "feeds.txt")
        ps.save_text(path, f"# mine\n\n{FEED}\nhttps://two.test/f\n")
        self.web = {FEED: feed(item("A")), "https://two.test/f": feed(item("B"), title="Two")}
        self.assertEqual(["Lumo Talks", "Two"], [s["title"] for s in self.collect("--feed", FEED, "--feeds-file", path)["shows"]])
        self.assertEqual([], self.api.sent)


class TextTests(Case):
    def test_links_are_written_with_their_address(self):
        self.assertEqual(["Apply here <https://lumo.test/guest>", "Write to us <mailto:hi@lumo.test>"],
                         ps.text_lines('<p>Apply <a href="/guest">here</a></p><p>Write <a href="mailto:hi@lumo.test">to us</a></p>', SITE))
        self.assertEqual(["One", "Two & three", "<https://x.test/a>"], ps.text_lines("One\nTwo &amp; three\r\n<https://x.test/a>"))
        self.assertEqual(["See x <https://x.test/#form>."], ps.text_lines("See <a href='https://x.test/#form'>x</a>."))

    def test_the_cut(self):
        show = self.one(item("A", text="word " * 3000))
        e = show["episodes"][0]
        self.assertTrue(e["cut"])
        self.assertLessEqual(sum(map(len, e["text"])), ps.MAX_EPISODE_CHARS)
        self.assertTrue(e["text"][0].endswith("word"))
        self.assertIn("[cut here by the tool]", self.read("shows/s01.txt"))

    def test_show_file_has_line_numbers(self):
        self.one(item("A", text="First line."))
        self.assertIn("    1  show: Lumo Talks\n", self.read("shows/s01.txt"))
        self.assertIn(f"== s01/e01 | {ago(3)} | no type | A\n", self.read("shows/s01.txt"))


class CountTests(Case):
    def figures(self, *days, **more) -> dict:
        return self.one(*[item(f"E{n}", d) for n, d in enumerate(days)], **more)["figures"]

    def test_status_at_its_bounds(self):
        for days, status in ((0, "active"), (60, "active"), (61, "slow"), (180, "slow"), (181, "silent"), (None, "no dates")):
            f = self.figures(days)
            self.assertEqual((status, days), (f["status"], f["days_since_latest"]))

    def test_ninety_days_and_gaps(self):
        f = self.figures(0, 10, 30, 90, 91)
        self.assertEqual((4, [1, 10, 60]), (f["in_last_90_days"], [f["shortest_gap_days"], f["median_gap_days"] - 5, f["longest_gap_days"]]))
        self.assertFalse(f["in_last_90_days_or_more"])
        f = self.figures(1, 2, 3, 4, argv=("--episodes", "3"))
        self.assertTrue(f["in_last_90_days_or_more"])
        self.assertIn("In the last 90 days: 3 or more", self.read(ps.FOUND_MD))

    def test_rhythm_labels_at_their_bounds(self):
        for gap, label in ((1.5, "daily"), (1.6, "several a week"), (4.5, "several a week"), (4.6, "weekly"), (10.5, "weekly"), (10.6, "every two weeks"), (21, "every two weeks"),
                           (21.5, "monthly"), (45, "monthly"), (45.5, "less than monthly")):
            self.assertEqual(label, ps.rhythm_of(gap), gap)
        self.assertEqual("", self.figures(1, 8, 15)["rhythm"])
        self.assertEqual("weekly", self.figures(1, 8, 15, 22)["rhythm"])

    def test_only_the_latest_twelve_give_the_rhythm(self):
        f = self.figures(*range(1, 13), 100, 200, 300)
        self.assertEqual((11, 1), (f["gaps_measured"], f["median_gap_days"]))

    def test_late_for_its_own_rhythm(self):
        for days, late in (((21, 28, 35, 42), False), ((22, 29, 36, 43), True), ((14, 15, 16, 17), False), ((15, 16, 17, 18), True), ((40, 47), None)):
            self.assertIs(self.figures(*days)["late_for_own_rhythm"], late, days)

    def test_ended_by_each_sign(self):
        for tag, by in (("<itunes:complete>Yes</itunes:complete>", "itunes:complete"), ('<podcast:updateFrequency complete="true">done</podcast:updateFrequency>', "podcast:updateFrequency")):
            f = self.figures(1, channel=tag)
            self.assertEqual(("ended", [by]), (f["status"], f["ended_by"]))
        self.assertEqual("active", self.figures(1, channel="<itunes:complete>no</itunes:complete>")["status"])
        self.api.terms = {"pricing": [api_feed(1, "One", dead=1, url=FEED)]}
        self.assertEqual("ended", self.collect("--feed", FEED, "--term", "pricing", "--force")["shows"][0]["figures"]["status"])

    def test_subject(self):
        show = self.one(item("Pricing now", text="x"), item("B", text="Our PRICING page, https://x.test/pricing"), item("C", text="Repricing at https://x.test/pricing"),
                        item("D", None, text="value based"), argv=("--word", "value based", "--word", "careers"), channel='<itunes:category text="Careers"/>')
        self.assertEqual(1, show["figures"]["subject_episodes"])
        show = self.one(item("Pricing now", text="x"), item("B", text="Our PRICING page, https://x.test/pricing"), item("C", text="Repricing at https://x.test/pricing"),
                        item("Pricing bonus", more="<itunes:episodeType>bonus</itunes:episodeType>"), argv=("--word", "pricing"))
        word = show["figures"]["subject"][0]
        self.assertEqual((1, 2, True, False), (word["episodes_in_title"], word["episodes_in_title_or_text"], word["in_show_description"], word["in_show_title"]))


class GuestTests(Case):
    def test_title_patterns(self):
        for title, names in (
                ("How to price with Ana Berg", ["Ana Berg"]), ("Value w/ Ana Berg", ["Ana Berg"]), ("Value feat. Ana Berg", ["Ana Berg"]), ("Value ft Ana Berg", ["Ana Berg"]),
                ("Featuring Ana Berg", ["Ana Berg"]), ("Guest: Ana Berg", ["Ana Berg"]), ("Interviewing Ana Berg", ["Ana Berg"]), ("Interview with Ana Berg", ["Ana Berg"]),
                ("Tom Hale meets Ana Berg", ["Ana Berg"]), ("Joined by Ana Berg", ["Ana Berg"]), ("Lumo welcomes Ana Berg", ["Ana Berg"]),
                ("Ana Berg: value", ["Ana Berg"]), ("Ana Berg \u2013 value", ["Ana Berg"]), ("Ana Berg \u2014 value", ["Ana Berg"]), ("Ana Berg - value", ["Ana Berg"]),
                ("Ana Berg | value", ["Ana Berg"]), ("Ana Berg on value", ["Ana Berg"]), ("Value | Ana Berg", ["Ana Berg"]), ("Value: Ana Berg", ["Ana Berg"]),
                ("Value (Ana Berg)", ["Ana Berg"]), ("Value [Ana Berg]", ["Ana Berg"]), ("With Ana Berg, Tom Hale and Li Wei", ["Ana Berg", "Tom Hale", "Li Wei"]),
                ("Ana Berg & Tom Hale: value", ["Ana Berg", "Tom Hale"]), ("With Dr. Ana de la Cruz", ["Ana de la Cruz"]), ("With Prof. Jan van der Berg", ["Jan van der Berg"]),
                ("With Ana", []), ("With The Best Team", []), ("Monday News: more", []), ("Ana Berg", []), ("Ana Berg explains: value", []), ("a story without Ana Berg", []),
                ("Ana Berg on Air", ["Ana Berg"]), ("With One Two Three Four Five", [])):
            self.assertEqual(names, ps.title_names(title), title)

    def test_person_tags(self):
        def person(role, name="Ana Berg"):
            return f"<podcast:person{role}>{name}</podcast:person>"
        show = self.one(item("A", 1, more=person(' role="GUEST"')), item("B", 2, more=person("")), item("C", 3, more=person(' role="editor" group="audio"')))
        self.assertEqual([["person tag"], [], []], [e["signs"] for e in show["episodes"]])
        self.assertEqual({"name": "Ana Berg", "role": "host", "group": "cast"}, show["episodes"][1]["persons"][0])
        self.assertEqual((1, 33, True), tuple(show["figures"][k] for k in ("guest_sign_episodes", "guest_sign_percent", "person_tags")))

    def test_repeated_name_and_host_names_are_no_sign(self):
        show = self.one(*[item(f"Topic {n} with Tom Hale", n) for n in range(1, 4)], item("Value with Ana Berg", 5), item("With Mia Holt", 6), item("With Sam Reed", 7),
                        channel="<podcast:person>Mia Holt</podcast:person><itunes:author>Sam Reed and Kim Lo</itunes:author>")
        self.assertEqual(4, show["figures"]["guest_sign_episodes"])
        self.assertEqual([], show["figures"]["repeated_names"])
        show = self.one(*[item(f"Topic {n} with Tom Hale", n) for n in range(1, 4)], item("Value with Ana Berg", 5))
        self.assertEqual((1, ["Tom Hale"], ["Ana Berg"]), (show["figures"]["guest_sign_episodes"], [r["name"] for r in show["figures"]["repeated_names"]],
                                                         [r["name"] for r in show["figures"]["names"]]))
        self.assertEqual(2, self.one(item("With Tom Hale", 1), item("X with Tom Hale", 2))["figures"]["guest_sign_episodes"])

    def test_show_title_is_no_guest(self):
        self.assertEqual([], self.one(item("Value | Lumo Talks"))["episodes"][0]["signs"])

    def test_words(self):
        for cue in ("my guest", "our guest", "today's guest", "today\u2019s guest", "this week's guest", "special guest", "guest today", "joined by", "joins me", "joins us", "sits down with",
                    "sat down with", "interview with", "in conversation with", "talks with", "speaks with", "spoke with", "chats with"):
            self.assertTrue(ps.GUEST_WORDS_RE.search(ps.plain(f"So {cue.title()} someone")), cue)
        show = self.one(item("A", 1, "Ana joins us."), item("B", 2, "Want to be a guest? Our guest form is open."), item("C", 3, "We talk."), item("D", 4, "https://x.test/our guests"))
        self.assertEqual([["words"], [], [], []], [e["signs"] for e in show["episodes"]])

    def test_standing_line_is_pointed_out(self):
        show = self.one(*[item(f"E{n}", n, "Each week our guest tells a story.") for n in range(1, 4)])
        self.assertEqual(3, show["figures"]["standing_lines"][0]["episodes"])
        self.assertIn("may be standing text", self.read(ps.FOUND_MD))


class LineTests(Case):
    def test_route_lines_with_their_addresses(self):
        show = self.one(item("A", 1, "<p>Want to be a guest?</p><p>Go on.</p><p>Write to <a href='mailto:pitch@lumo.test'>Tom</a></p><p>https://far.test/x</p>"),
                        item("B", 2, "We are not accepting guest pitches right now."), description="Get in touch at hello@lumo.test")
        lines = {r["kind"]: r for r in show["route_lines"]}
        self.assertEqual(["mailto:pitch@lumo.test".split(":")[1]], lines["guest"]["addresses"])
        self.assertEqual(("s01/e01", ago(1), 1), (lines["guest"]["where"], lines["guest"]["newest"], lines["guest"]["episodes"]))
        self.assertEqual("s01/e02", lines["closed"]["where"])
        self.assertEqual(("show", ["hello@lumo.test"]), (lines["contact"]["where"], lines["contact"]["addresses"]))

    def test_the_same_line_is_stored_once(self):
        show = self.one(*[item(f"E{n}", n, "Be a guest: https://lumo.test/guest") for n in range(1, 5)])
        self.assertEqual([(4, ago(1))], [(r["episodes"], r["newest"]) for r in show["route_lines"]])

    def test_cues(self):
        for text, kind in (("Pitch us", "guest"), ("Please do not pitch us", "closed"), ("By invitation only", "closed"), ("Reach out", "contact"), ("Our guests are great", ""),
                           ("https://x.test/pitch us", "")):
            self.assertEqual(kind, ps.cue_of(text), text)

    def test_audience_lines(self):
        show = self.one(item("A"), description="<p>Over 20,000 listeners a month.</p><p>Our listeners are great.</p><p>We have 3 hosts.</p>")
        self.assertEqual(["Over 20,000 listeners a month."], [r["line"] for r in show["audience_lines"]])

    def test_already_a_guest_in_stored_text(self):
        self.one(item("Value with Mia Holt", 1), item("B", 2, "Mia Holt is back."), item("C", 3), argv=("--guest", "Mia Holt"))
        self.assertEqual(["s01/e01", "s01/e02"], [h["episode"] for h in self.data()["shows"][0]["already_guest"]])
        self.assertIn("The guest's name stands in 1 show already", self.read(ps.FOUND_MD))
        self.assertEqual([], self.api.sent)


LONG = "<p>" + "We talk about value and work with teams. " * 12 + "</p>"


class SiteCase(Case):
    def setUp(self):
        super().setUp()
        self.web = {FEED: feed(item("Pricing with Ana Berg", 3, "A talk on pricing."), item("Hiring with Li Wei", 10, "Teams of 12."), item("Plans", 17), item("Taxes", 24)),
                    SITE: f"<html><body><nav><a href='/about'>About</a><a href='/contact'>Contact</a><a href='/be-on'>Join</a></nav>{LONG}</body></html>",
                    SITE + "be-on": f"<html><body>{LONG}<p>Be a guest on Lumo.</p><form action='/send'><input name=name><input name=email type=email><textarea name=topic></textarea>"
                                    "<input name=links><input type=submit></form></body></html>",
                    SITE + "contact": f"<html><body>{LONG}<p>Contact us: hello@lumo.test</p></body></html>",
                    SITE + "about": f"<html><body>{LONG}</body></html>"}
        self.collect("--feed", FEED, "--word", "pricing")
        self.requests = []

    def show(self) -> dict:
        return self.data()["shows"][0]

    def pages(self) -> dict:
        return {p["label"]: p for p in self.show()["pages"]}


class RoutesTests(SiteCase):
    def test_page_choice_form_line_and_files(self):
        self.ok("routes", "--show", "s01")
        self.assertEqual([SITE + "robots.txt", SITE, SITE + "be-on", SITE + "contact"], self.requests)
        self.assertEqual([], self.api.sent)
        text = self.read("pages/s01.guest.txt")
        self.assertTrue(text.startswith(f"    1  page: {SITE}be-on\n"))
        self.assertIn("[form: 4 fields: name, email, topic, links]", text)
        self.assertIn("page:guest", [r["where"] for r in self.show()["route_lines"]])
        self.assertIn("pages/s01.guest.txt", self.read(ps.FOUND_MD))
        self.assertIn("read before", self.ok("routes", "--show", "s01"))
        self.assertEqual(4, len(self.requests))

    def test_guest_cue_wins_over_a_list_of_guests(self):
        links = [(SITE + "guests", "Our guests"), (SITE + "faq", "FAQ"), (SITE + "come", "Be a guest"), ("https://other.test/guest", "Guest"), (SITE + "guest.pdf", "Guest kit")]
        self.assertEqual([("guest", SITE + "come"), ("about", SITE + "faq")], ps.choose_links(links, SITE, set(), 2))

    def test_the_decisions_choose_the_shows(self):
        self.assertIn("--show", self.refused("routes"))
        self.fill(s01={"decision": "later"})
        self.ok("routes")
        self.assertEqual(3, len(self.pages()))

    def test_closed_refused_and_another_host(self):
        for change, state in (({SITE + "robots.txt": "User-agent: *\nDisallow: /"}, ps.CLOSED), ({SITE + "robots.txt": 500}, ps.NOT_READ), ({SITE: 403}, ps.REFUSED),
                              ({SITE: 500}, ps.ERROR), ({SITE: "->https://away.test/"}, ps.ANOTHER_HOST), ({SITE: "plain"}, ps.NOT_A_PAGE)):
            kept, self.requests = dict(self.web), []
            self.web.update(change)
            self.ok("routes", "--show", "s01", "--again")
            self.assertEqual(state, self.show()["site"]["state"], change)
            self.assertLessEqual(len(self.requests), 2)
            self.assertIn(f"its site: {state}", self.read(ps.FOUND_MD))
            self.web = kept

    def test_www_is_the_same_host(self):
        self.web[SITE] = "->https://www.lumo.test/"
        self.web["https://www.lumo.test/"] = f"<html><body>{LONG}</body></html>"
        self.ok("routes", "--show", "s01")
        self.assertEqual(ps.READ, self.show()["site"]["state"])

    def test_script_page(self):
        for page in ("<html><body><p>Hi</p></body></html>", f"<html><body><div id='root'></div>{LONG}</body></html>",
                     f"<html><body>{LONG}<noscript>Please enable JavaScript</noscript></body></html>"):
            self.web[SITE] = page
            self.ok("routes", "--show", "s01", "--again")
            self.assertEqual(ps.NEEDS_SCRIPT, self.show()["site"]["state"], page[:60])

    def test_page_option_and_the_three_page_limit(self):
        self.ok("routes", "--page", f"s01={SITE}about")
        self.assertEqual(["given"], list(self.pages()))
        self.ok("routes", "--show", "s01", "--page", f"s01={SITE}about", "--again")
        self.assertEqual(["given", "home", "guest"], list(self.pages()))
        self.assertIn("3 pages", self.refused("routes", "--page", f"s01={SITE}contact"))
        self.assertIn("not in the form", self.refused("routes", "--page", "s01"))

    def test_no_site(self):
        self.web[FEED] = feed(item("A"), link="")
        self.collect("--feed", FEED, "--force")
        self.requests = []
        self.ok("routes", "--show", "s01")
        self.assertEqual((ps.NO_SITE, []), (self.show()["site"]["state"], self.requests))

    def test_search_and_password_forms_are_left_out(self):
        lines = ps.HtmlText("<form role=search><input name=x></form><form><input name=q></form><form><input name=u><input type=password name=p></form><p>x</p>", SITE, True).lines
        self.assertEqual(["x"], lines)


class LookTests(SiteCase):
    def look(self, text: str, *argv, name="seen.txt", refused=False):
        path = os.path.join(self.base, name)
        ps.save_text(path, text)
        return (self.refused if refused else self.ok)("look", "--show", "s01", "--file", path, *argv)

    def test_text_and_html_without_a_request(self):
        self.look("Be a guest\nform.lumo.test/x", "--label", "Guest", "--seen-in", "owner", "--seen-on", ago(2), "--note", "from a phone")
        page = self.pages()["guest"]
        self.assertEqual((["Be a guest", "form.lumo.test/x"], "owner", ago(2), "from a phone"), (page["lines"], page["source"], page["read_on"], page["note"]))
        out = self.look("<p>Be a guest <a href='/x'>here</a></p>", "--label", "guest", "--seen-in", "owner")
        self.assertIn("replaces the earlier page", out)
        self.assertEqual([f"Be a guest here <{SITE}x>"], self.pages()["guest"]["lines"])
        self.assertEqual([], self.requests)

    def test_browser_is_refused_for_a_closed_or_refusing_site(self):
        for change in ({SITE + "robots.txt": "User-agent: *\nDisallow: /"}, {SITE: 403}):
            kept = dict(self.web)
            self.web.update(change)
            self.ok("routes", "--show", "s01", "--again")
            self.assertIn("--seen-in owner", self.look("Be a guest", "--label", "g", "--seen-in", "browser", refused=True))
            self.look("Be a guest", "--label", "g", "--seen-in", "owner")
            self.web = kept

    def test_a_stored_look_ends_the_request_for_one(self):
        self.web[SITE] = "<html><body><p>Hi</p><a href='/guest'>Be a guest</a></body></html>"
        out = self.ok("routes", "--show", "s01")
        self.assertIn("guest error (the server answered 404). Lines stored so far: 1 guest", out)
        self.assertIn("may open it once in a browser", self.read(ps.FOUND_MD))
        self.look("Write to us to be a guest", "--label", "guest", "--seen-in", "browser", "--url", SITE + "guest", "--note", "the tool got 404")
        self.assertIn("A look is stored: page guest, seen in a browser by the agent on 2026-12-30 (the tool got 404).", self.read(ps.FOUND_MD))
        self.assertNotIn("may open it once in a browser", self.read(ps.FOUND_MD))
        self.web[SITE] = 403
        self.ok("routes", "--show", "s01", "--again")
        self.assertIn("No tool opens it, the agent's browser included. A look is stored", self.read(ps.FOUND_MD))

    def test_a_closed_page_of_an_open_site(self):
        self.web[SITE + "robots.txt"] = "User-agent: *\nDisallow: /be-on"
        self.ok("routes", "--show", "s01")
        self.assertIn("--seen-in owner", self.look("x", "--label", "g", "--seen-in", "browser", "--url", SITE + "be-on", refused=True))
        self.look("x", "--label", "g", "--seen-in", "browser")

    def test_refusals(self):
        self.assertIn("--label", self.look("x", "--label", "a b", "--seen-in", "owner", refused=True))
        self.assertIn("--label", self.look("x", "--label", "a" * 21, "--seen-in", "owner", refused=True))
        self.assertIn("no text", self.look(" ", "--label", "a", "--seen-in", "owner", refused=True))
        self.assertIn("later than", self.look("x", "--label", "a", "--seen-in", "owner", "--seen-on", ago(-1), refused=True))
        self.assertIn("no show s09", self.refused("look", "--show", "s09", "--label", "a", "--file", "x", "--seen-in", "owner"))
        self.assertIn("Cannot read", self.refused("look", "--show", "s01", "--label", "a", "--file", os.path.join(self.base, "none"), "--seen-in", "owner"))


class FinalizeCase(SiteCase):
    GOOD = {"decision": "pitch", "order": 1, "fit": "It spoke on pricing with 1 guest on 2026-12-27.", "fit_episodes": ["s01/e01"], "takes_guests": "yes",
            "guests": [{"name": "Ana Berg", "episode": "s01/e01"}], "host": "",
            "route": {"kind": "guest route", "words": "be a guest on  lumo", "where": "page:guest", "address": SITE + "be-on"}, "angle": "A look at price tests.",
            "angle_episodes": ["s01/e01"]}

    def setUp(self):
        super().setUp()
        self.ok("routes", "--show", "s01")
        self.fill(s01=self.GOOD)
        self.good_file = self.read(ps.LIST_FILE)

    def problem(self, **changes) -> str:
        """The one problem that a change to the good row brings."""
        ps.save_text(os.path.join(self.dir, ps.LIST_FILE), self.good_file)
        self.fill(s01=changes)
        err = self.refused("finalize")
        self.assertFalse(os.path.exists(os.path.join(self.dir, ps.RESULT_FILE)))
        self.assertIn("1 problem:", err)
        self.assertIn("s01 Lumo Talks", err)
        return err

    def route(self, **changes) -> dict:
        return {"route": {**self.GOOD["route"], **changes}}


class RefusalTests(FinalizeCase):
    def test_the_good_row_is_accepted_again_and_again(self):
        self.ok("finalize")
        self.ok("finalize")
        self.assertEqual("yes", next(r for r in self.rows(ps.ROUTES_CSV) if r["where"] == "page:guest")["used"])

    def test_01_frame(self):
        self.fill(run={"fingerprint": "other", "made": "2026-12-30"})
        self.assertIn("another run", self.refused("finalize"))

    def test_01_unknown_and_changed_fields(self):
        self.assertIn("unknown field `score`", self.problem(score=9))
        chosen = self.fill(s01={"title": "Else"})
        chosen["shows"][0].pop("score")
        ps.save_json(os.path.join(self.dir, ps.LIST_FILE), chosen)
        self.assertIn("`title` was changed", self.refused("finalize"))
        self.fill(s01={"title": "Lumo Talks"}, guest={"name": "x"}, extra=1)
        err = self.refused("finalize")
        self.assertIn("`guest` was changed", err)
        self.assertIn("Unknown field `extra`", err)

    def test_01_missing_unknown_and_double_shows(self):
        row = self.fill()["shows"][0]
        for rows, said in (([], "has no row"), ([row, {**row, "show": "s07"}], "'s07'"), ([row, row], "two rows"), ([row, 5], "no row")):
            self.fill(shows=rows)
            self.assertIn(said, self.refused("finalize"))

    def test_02_values(self):
        self.assertIn("no decision", self.problem(decision="", order=None))
        self.assertIn("Write `pitch` or `later` or `drop`", self.problem(decision="maybe", order=None))
        self.assertIn("without a `drop_reason`", self.problem(decision="drop", order=None))
        self.assertIn("`note` does not say why", self.problem(decision="drop", order=None, drop_reason="other"))
        self.assertIn("`takes_guests` is", self.problem(takes_guests="often"))
        self.assertIn("Empty the reason", self.problem(drop_reason="ended"))

    def test_03_orders(self):
        self.assertIn("without `order`", self.problem(order=None))
        self.assertIn("whole number from 1", self.problem(order=0))

    def test_03_order_on_another_decision(self):
        self.assertIn("not to be pitched", self.problem(decision="later"))

    def test_04_pitch_against_the_evidence(self):
        self.assertIn("`takes_guests` cannot tell", self.problem(takes_guests="cannot tell"))
        self.assertIn("`takes_guests` no", self.problem(takes_guests="no"))
        self.assertIn("its route says no", self.problem(**self.route(kind="says no")))

    def test_05_needs(self):
        for field, empty in (("fit", ""), ("fit_episodes", []), ("takes_guests", ""), ("guests", []), ("angle", ""), ("angle_episodes", [])):
            self.assertIn(f"without `{field}`", self.problem(**{field: empty}))
        self.assertIn("without `route.kind`", self.problem(route={"kind": "", "words": "", "where": "", "address": ""}))
        self.assertIn("for later without `fit`", self.problem(decision="later", order=None, fit=""))
        self.assertIn("for later without `takes_guests`", self.problem(decision="later", order=None, takes_guests=""))

    def test_06_references(self):
        self.assertIn("does not exist. Its episodes: s01/e01 to s01/e04", self.problem(fit_episodes=["s01/e09"]))
        self.assertIn("another show", self.problem(angle_episodes=["s02/e01"]))

    def test_07_guests(self):
        self.assertIn("Ana Berg does not stand in the title", self.problem(guests=[{"name": "Ana Berg", "episode": "s01/e02"}]))
        self.assertIn("stands twice", self.problem(guests=self.GOOD["guests"] * 2))
        self.assertIn("with a name", self.problem(guests=[{"name": "", "episode": "s01/e01"}]))

    def test_08_host(self):
        self.assertIn("the host Tom Hale does not stand", self.problem(host="Tom Hale"))
        self.assertIn("the host Tom Hale does not stand", self.problem(host="Ana Berg, Tom Hale"))

    def test_08_several_hosts(self):
        for host in ("Ana Berg, Li Wei", "Li Wei and Ana Berg", "Ana Berg & Li Wei"):
            self.fill(s01={"host": host})
            self.ok("finalize")

    def test_09_route(self):
        self.assertIn("do not stand in page:guest", self.problem(**self.route(words="Pitch us now")))
        self.assertIn("without `route.words`", self.problem(**self.route(words="")))
        self.assertIn("without `route.where`", self.problem(**self.route(where="")))
        self.assertIn("the address pitch@lumo.test does not stand", self.problem(**self.route(address="pitch@lumo.test")))
        self.assertIn("no such stored page", self.problem(**self.route(where="page:else")))
        self.assertIn("Write show, an episode", self.problem(**self.route(where="site")))
        self.assertIn("`route.kind` is none found", self.problem(route={"kind": "none found", "words": "", "where": "", "address": "x@lumo.test"}))

    def test_10_audience_words(self):
        self.assertIn("do not stand in show", self.problem(audience_words="20,000 listeners", audience_where="show"))
        self.assertIn("belong together", self.problem(audience_words="A show on pricing"))

    def test_11_numbers(self):
        self.assertIn("holds the number 47", self.problem(fit="It has 47 talks on pricing."))
        self.assertIn("holds the number 20k", self.problem(note="They sold 20k books."))
        self.assertIn("the date 2026-01-01", self.problem(angle="As on 2026-01-01."))
        self.assertIn("holds the number 40,000", self.problem(fit="On its listeners: 40,000."))

    def test_11_figures_on_the_audience(self):
        for text, quoted, word in (("Reach 12 listeners.", "12 listeners", "listeners"), ("It has 40,000 listeners.", "40,000 listeners", "listeners"),
                                   ("With 1.2 million monthly downloads.", "1.2 million monthly downloads", "downloads"), ("For thousands of listeners.", "thousands of listeners", "listeners"),
                                   ("About 50k weekly active subscribers.", "50k weekly active subscribers", "subscribers"), ("Some 20 000 listeners.", "20 000 listeners", "listeners"),
                                   ("An audience of 40,000.", "audience of 40,000", "audience"), ("Its Downloads reached 1 million.", "Downloads reached 1 million", "downloads"),
                                   ("It has listeners over 5k.", "listeners over 5k", "listeners"), ("An audience of thousands.", "audience of thousands", "audience"),
                                   ("Has subscribers 40,000.", "subscribers 40,000", "subscribers"), ("An audience of more than 40,000.", "audience of more than 40,000", "audience"),
                                   ("A million listeners.", "million listeners", "listeners"), ("So 40% of listeners stay.", "40% of listeners", "listeners"),
                                   ("Over 40,000+ listeners.", "40,000+ listeners", "listeners")):
            for field in ("fit", "angle", "note"):
                said = self.problem(**{field: text})
                self.assertIn(f'`{field}` puts a figure on the audience: "{quoted}". A figure on the audience may stand only in `audience_words`, word for word', said)
                self.assertIn(f"move it away from the word {word}.", said)

    def test_11_a_figure_the_show_itself_states_is_free_in_audience_words_only(self):
        path = os.path.join(self.base, "seen.txt")
        ps.save_text(path, "We have 40,000 listeners.")
        self.ok("look", "--show", "s01", "--label", "about", "--file", path, "--seen-in", "owner")
        self.assertIn("puts a figure on the audience", self.problem(fit="It has 40,000 listeners."))
        self.fill(s01={"fit": "Good.", "audience_words": "40,000 listeners", "audience_where": "page:about"})
        self.ok("finalize")

    def test_11_numbers_that_count_something_else(self):
        # 4 episodes were read, 2 of them with a guest sign
        for text in ("The show is about keeping subscribers: 2 of the 4 episodes read hold one of the subject words.", "4 episodes about subscribers", "2 episodes on keeping subscribers",
                     "It is on subscribers. 2 episodes had guests.", "It is on subscribers; 2 episodes had guests.", "On subscribers (2 of 4 episodes)", "On subscribers\n2 of 4 episodes",
                     "On subscribers s01/e02 2 of 4 episodes", "A B2B audience", "The 3rd audience", "Thousands of teams, and one audience"):
            self.fill(s01={"fit": text, "angle": text, "note": text})
            self.ok("finalize")
        for text in ("10 of the 20 episodes on keeping subscribers", "keeping subscribers: 10 of the 20 episodes", "5 episodes about subscribers", "10 episodes on keeping subscribers"):
            self.assertIsNone(ps.AUDIENCE_FIGURE_RE.search(text), text)

    def test_11_numbers_that_are_known(self):
        self.fill(s01={"fit": "4 episodes, 2 with guests, 7 days apart, on 27 December 2026 and December 20, for teams of 12, B2B, the 3rd (s01/e02).", "angle": "Its audience is teams."})
        self.ok("finalize")

    def test_12_long_angle(self):
        self.assertIn("300 is the most", self.problem(angle="word " * 61))

    def test_13_read_again(self):
        self.assertIn("read again", self.problem(read_again=False))
        self.fill(s01={"read_again": True})
        self.ok("finalize")

    def test_every_problem_at_once(self):
        self.fill(s01={"fit": "47 talks", "host": "Tom Hale", "takes_guests": "no"})
        self.assertIn("3 problems:", self.refused("finalize"))


class MoreRefusalTests(Case):
    def test_pitch_for_an_ended_show(self):
        self.one(item("With Ana Berg"), channel="<itunes:complete>yes</itunes:complete>")
        row = json.loads(self.read(ps.LIST_FILE))["shows"][0]
        self.assertEqual(("drop", "ended"), (row["decision"], row["drop_reason"]))
        self.fill(s01={**FinalizeCase.GOOD, "drop_reason": "", "route": {"kind": "none found", "words": "", "where": "", "address": ""}, "fit": "Good.", "angle": "Price."})
        self.assertIn("it has ended (itunes:complete)", self.refused("finalize"))

    def test_too_many_and_double_orders(self):
        self.api.terms = {"pricing": [api_feed(n, f"Show {n}") for n in range(1, 17)]}
        self.collect("--term", "pricing")
        rows = {f"s{n:02d}": {**FinalizeCase.GOOD, "order": min(n, 15), "fit": "Good.", "route": {"kind": "none found", "words": "", "where": "", "address": ""},
                              **{k: [f"s{n:02d}/e01"] for k in ("fit_episodes", "angle_episodes")}, "guests": [{"name": "Ana Berg", "episode": f"s{n:02d}/e01"}]} for n in range(1, 17)}
        self.fill(**rows)
        err = self.refused("finalize")
        self.assertIn("16 shows have the decision pitch, and 15 is the most", err)
        self.assertIn("The order 15 is used by s15 and s16", err)

    def test_a_host_is_no_guest(self):
        self.one(item("With Tom Hale"), channel="<podcast:person>Tom Hale</podcast:person>")
        self.fill(s01={"decision": "later", "fit": "Good.", "takes_guests": "yes", "guests": [{"name": "Tom Hale", "episode": "s01/e01"}], "host": "Tom Hale"})
        self.assertIn("tags Tom Hale as host", self.refused("finalize"))

    def test_route_address_must_be_near(self):
        self.one(item("A", text="<p>Be a guest.</p><p>One</p><p>Mail <a href='mailto:near@lumo.test'>us</a></p><p>far@lumo.test</p>"), description="Pitch us at lumo.test/pitch today")
        base = {"decision": "later", "fit": "Good.", "takes_guests": "sometimes"}
        for where, words, address, fine in (("s01/e01", "Be a guest", "near@lumo.test", True), ("s01/e01", "Be a guest", "mailto:NEAR@lumo.test", True), ("s01/e01", "Be a guest", "far@lumo.test", False),
                                            ("s01/e01", "Be a guest. One Mail us", "near@lumo.test", True), ("show", "pitch us", "https://lumo.test/pitch", True),
                                            ("show", "pitch us", "lumo.test/pitch", True), ("show", "pitch us", "lumo.test/pit", False), ("show", "pitch us", "", True)):
            self.fill(s01={**base, "route": {"kind": "guest route", "words": words, "where": where, "address": address}})
            code = self.run_tool("finalize", "--out", self.dir)[0]
            self.assertEqual(0 if fine else 2, code, (words, address))


class ResultTests(FinalizeCase):
    def test_sheets(self):
        self.ok("finalize")
        row = self.rows(ps.SHORTLIST_CSV)[0]
        self.assertEqual(("1", "pitch", "active", ago(3), "3", "4", "7", "weekly", "no", "2", "4", "Ana Berg", "guest route", "2026-12-30"),
                         tuple(row[k] for k in ("order", "decision", "status", "latest_episode", "days_since", "episodes_in_last_90_days", "median_gap_days", "rhythm",
                                                "late_for_own_rhythm", "guest_sign_episodes", "full_episodes_read", "guests_named", "route_kind", "route_seen")))
        self.assertEqual(ps.SHORTLIST_COLUMNS, list(row))
        self.assertEqual("title", self.rows(ps.GUESTS_CSV)[0]["signs"])
        self.assertEqual(4, len(self.rows(ps.EPISODES_CSV)))
        self.assertEqual(1, len(self.rows(ps.SHOWS_CSV)))
        self.assertFalse(os.path.exists(os.path.join(self.dir, ps.CHANGES_CSV)))
        for heading in ("Check before you use it", "What this can and cannot show", "The shortlist", "For later", "Dropped, by reason", "Where and when it was read"):
            self.assertIn(f"## {heading}\n", self.read(ps.RESULT_MD))

    def test_csv_mark_and_apostrophe(self):
        self.ok("finalize")
        with open(os.path.join(self.dir, ps.SHOWS_CSV), "rb") as f:
            self.assertTrue(f.read().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(["'=1", "'+1", "'-1", "'@a", "a"], [ps._cell(v) for v in ("=1", "+1", "-1", "@a", "a")])

    def test_finalize_and_look_send_nothing(self):
        self.requests = []
        self.ok("finalize")
        self.assertEqual(([], []), (self.requests, self.api.sent))


class CautionTests(Case):
    def cautions(self, **rows) -> str:
        self.fill(**rows)
        self.ok("finalize")
        return "\n".join(json.loads(self.read(ps.RESULT_FILE))["cautions"])

    NONE = {"kind": "none found", "words": "", "where": "", "address": ""}

    def pitch(self, show="s01", order=1, **more) -> dict:
        return {"decision": "pitch", "order": order, "fit": "Good.", "fit_episodes": [f"{show}/e01"], "takes_guests": "yes", "guests": [{"name": "Ana Berg", "episode": f"{show}/e01"}],
                "route": self.NONE, "angle": "Price.", "angle_episodes": [f"{show}/e01"], **more}

    def test_activity_signs_and_routes(self):
        self.one(item("Ana Berg", 70), item("B", 77), item("C", 84), item("D", 91), language="", argv=("--guest", "Ana Berg"))
        said = self.cautions(s01=self.pitch())
        for part in ("no route found: s01", "its status is slow: s01", "late for its own rhythm: s01", "counted no guest sign: s01", "script counted no sign: Ana Berg (s01/e01)",
                     "name stands there already: s01", "No language stated: s01", "0 of 1 show read carry person tags", "Only the latest 20 episodes"):
            self.assertIn(part, said)

    def test_routes(self):
        self.one(item("With Ana Berg", 400, "<p>Get in touch: a@lumo.test</p><p>Tell your story: b@lumo.test</p>"))
        route = {"kind": "general contact", "words": "Get in touch", "where": "s01/e01", "address": "a@lumo.test"}
        said = self.cautions(s01=self.pitch(route=route))
        self.assertIn("general contact that does not mention guests: s01", said)
        self.assertIn("more than 365 days old: s01", said)
        self.assertIn("status is silent", said)
        said = self.cautions(s01=self.pitch(route={**route, "kind": "guest route", "words": "Tell your story", "address": ""}))
        self.assertIn("hold none of the tool's guest cues", said)
        self.assertIn("words and no address", said)

    def test_a_route_from_a_look(self):
        self.one(item("With Ana Berg"))
        path = os.path.join(self.base, "seen.txt")
        ps.save_text(path, "Be a guest: a@lumo.test")
        self.ok("look", "--show", "s01", "--label", "g", "--file", path, "--seen-in", "browser", "--note", "on a phone")
        said = self.cautions(s01=self.pitch(route={"kind": "guest route", "words": "Be a guest", "where": "page:g", "address": "a@lumo.test"}))
        self.assertIn("seen in a browser by the agent on 2026-12-30", said)
        first = self.rows(ps.SHORTLIST_CSV)[0]["check_first"]
        self.assertTrue(first.startswith("the route comes from a look, seen in a browser by the agent on 2026-12-30 (on a phone) | the page g was seen"), first)
        self.assertIn("never checked the robots.txt", said)

    def test_what_was_not_read(self):
        self.api.terms = {"pricing": [api_feed(1, "One", lastGoodHttpStatusTime=unix(15)), api_feed(2, "Two")], "zzz": []}
        self.collect("--term", "pricing", "--term", "zzz", "--max-shows", "1")
        said = self.cautions(s01={"decision": "drop", "drop_reason": "no guests"}, s02={"decision": "later", "fit": "x 99"})
        for part in ("Found and not read: s02 Two", "Searches that brought nothing: zzz (term)", "more than 14 days before the run", "was not checked and is not used: s02"):
            self.assertIn(part, said)
        self.assertEqual("", self.rows(ps.SHOWS_CSV)[1]["decision"])

    def test_check_first_holds_the_lines_of_its_own_show(self):
        self.api.terms = {"pricing": [api_feed(1, "One", lastGoodHttpStatusTime=unix(15)), api_feed(2, "Two"), api_feed(3, "Gone", dead=1)]}
        self.collect("--term", "pricing")
        route = {"kind": "guest route", "words": "On pricing", "where": "s02/e01", "address": ""}
        self.cautions(s01=self.pitch(), s02={"decision": "later", "fit": "Good.", "takes_guests": "yes"})
        rows = self.rows(ps.SHORTLIST_CSV)
        self.assertEqual("check_first", list(rows[0])[-1])
        self.assertEqual("To pitch, with no route found | The index last pulled the feed well more than 14 days before the run, so newer episodes may be missing", rows[0]["check_first"])
        self.assertEqual("", rows[1]["check_first"])
        self.assertIn("That can be right when the page is the show's guest page.", self.cautions(s02={"route": route}))
        self.assertIn("1 to pitch, 1 for later, 0 dropped, 1 not read", self.read(ps.RESULT_MD))
        self.assertIn("- s03 Gone: dead in the index: the index marks the feed dead. Its row says drop, ended.\n", self.read(ps.RESULT_MD))
        self.assertEqual(("drop", "ended"), tuple(self.rows(ps.SHOWS_CSV)[2][k] for k in ("decision", "reason")))

    def test_a_line_that_says_no_and_is_not_used(self):
        words = "We are not accepting guest pitches in 2026"
        self.one(item("With Ana Berg"), description=words, title="The Box Economics Show")
        caution = "says no to pitches, and the row does not use it. Read it once more: s01 The Box Economics Show"
        self.assertIn(caution, self.cautions(s01=self.pitch()))
        self.assertIn(caution, self.cautions(s01={"decision": "later", "order": None}))
        self.assertNotIn("says no to pitches", self.cautions(s01={"route": {"kind": "says no", "words": words, "where": "show", "address": ""}}))
        self.assertNotIn("says no to pitches", self.cautions(s01={"decision": "drop", "drop_reason": "says no to pitches", "route": self.NONE}))

    def test_no_two_empty_lines_in_a_report(self):
        self.one(item("With Ana Berg"))
        for row in (self.pitch(), {"decision": "later", "order": None}, {"decision": "drop", "drop_reason": "no guests"}):
            self.cautions(s01=row)
            for name in (ps.RESULT_MD, ps.FOUND_MD):
                self.assertNotIn("\n\n\n", self.read(name), (name, row["decision"]))
        self.assertIn("## For later\n\nNone.", self.read(ps.RESULT_MD))

    def test_a_cut_feed(self):
        self.web[FEED] = feed(item("A")).replace("</channel></rss>", "<item><broken")
        self.collect("--feed", FEED)
        self.assertIn("cut or broken", self.cautions(s01={"decision": "drop", "drop_reason": "no guests"}))


class LaterRunTests(FinalizeCase):
    def setUp(self):
        super().setUp()
        self.fill(ask=["Which angle?"], notes="Keep.")
        self.ok("finalize")
        self.first = self.dir

    def again(self, *argv) -> dict:
        self.dir = os.path.join(self.base, "later")
        self.collect("--feed", FEED, "--word", "pricing", "--previous", self.first, *argv)
        return json.loads(self.read(ps.LIST_FILE))["shows"][0]

    def test_unchanged(self):
        row = self.again()
        self.assertNotIn("read_again", row)
        self.assertEqual(("pitch", ["s01/e01"]), (row["decision"], row["fit_episodes"]))
        self.assertEqual(["Which angle?"], json.loads(self.read(ps.LIST_FILE))["ask"])
        self.assertEqual("unchanged", self.rows(ps.SINCE_CSV)[0]["change"])
        self.assertTrue(self.pages()["guest"]["carried"])
        self.ok("finalize")
        self.assertEqual([], self.rows(ps.CHANGES_CSV))
        self.assertIn("in an earlier run", self.read(ps.RESULT_MD))
        self.assertNotIn("\n\n\n", self.read(ps.RESULT_MD))
        self.fill(s01={"decision": "later", "order": None})
        self.ok("finalize")
        self.assertNotIn("\n\n\n", self.read(ps.RESULT_MD))

    def test_moved_references_and_new_episodes(self):
        self.web[FEED] = self.web[FEED].replace("<item>", item("News with Sam Reed", 1) + "<item>", 1)
        row = self.again()
        self.assertEqual((["s01/e02"], "s01/e02"), (row["fit_episodes"], row["guests"][0]["episode"]))
        self.assertEqual(("new episodes", "1"), tuple(self.rows(ps.SINCE_CSV)[0][k] for k in ("change", "new_episodes")))
        self.fill(s01={"guests": row["guests"] + [{"name": "Sam Reed", "episode": "s01/e01"}], "route": {"kind": "none found", "words": "", "where": "", "address": ""}})
        self.ok("finalize")
        self.assertEqual(["new guests named", "route changed", "new episodes"], [r["change"] for r in self.rows(ps.CHANGES_CSV)])

    def test_a_lost_reference_asks_for_another_reading(self):
        self.web[FEED] = feed(item("Hiring with Li Wei", 10, "Teams of 12."), item("Plans", 17), item("Taxes", 24))
        row = self.again()
        self.assertEqual(([], [], False), (row["fit_episodes"], row["guests"], row["read_again"]))
        self.assertIn("is no longer among the episodes read", self.read(ps.FOUND_MD))
        self.assertIn("read again", self.refused("finalize"))
        path = os.path.join(self.dir, ps.LIST_FILE)
        chosen = json.loads(self.read(ps.LIST_FILE))
        del chosen["shows"][0]["read_again"]
        ps.save_json(path, chosen)
        self.assertIn("read again", self.refused("finalize"))

    def test_status_and_route_lines(self):
        self.web[FEED] = self.web[FEED].replace("A talk on pricing.", "Pitch us at x@lumo.test")
        row = self.again("--today", ago(-70))
        self.assertIs(False, row["read_again"])
        since = self.rows(ps.SINCE_CSV)[0]
        self.assertEqual(("status changed; route lines changed", "active", "slow"), (since["change"], since["before"], since["now"]))
        self.fill(s01={"read_again": True, "decision": "drop", "order": None, "drop_reason": "not active"})
        self.ok("finalize", "--today", ago(-70))
        self.assertEqual(["left the list", "status changed"], [r["change"] for r in self.rows(ps.CHANGES_CSV)])

    def test_ended_since(self):
        self.web[FEED] = self.web[FEED].replace("<language>", "<itunes:complete>yes</itunes:complete><language>")
        row = self.again()
        self.assertEqual(("drop", "ended", None, False), (row["decision"], row["drop_reason"], row["order"], row["read_again"]))

    def test_a_page_that_changed(self):
        self.again()
        self.web[SITE + "be-on"] = f"<html><body>{LONG}<p>We are not accepting guests.</p></body></html>"
        self.ok("routes", "--show", "s01", "--again")
        self.assertIs(False, json.loads(self.read(ps.LIST_FILE))["shows"][0]["read_again"])
        self.assertFalse(self.pages()["guest"]["carried"])

    def test_new_missing_and_unread_shows(self):
        self.web["https://two.test/f"] = feed(item("With Ana Berg"), title="Two")
        self.dir = os.path.join(self.base, "later")
        self.collect("--feed", "https://two.test/f", "--previous", self.first)
        self.assertEqual(["new in this run", "not in this run"], [r["change"] for r in self.rows(ps.SINCE_CSV)])
        self.fill(s01={"decision": "later", "fit": "Good.", "takes_guests": "yes"})
        self.ok("finalize")
        self.assertEqual(["new on the list", "left the list"], [r["change"] for r in self.rows(ps.CHANGES_CSV)])
        self.web[FEED] = 500
        self.collect("--feed", FEED, "--previous", self.first, "--force")
        self.assertEqual("not read this time", self.rows(ps.SINCE_CSV)[0]["change"])

    def test_matching_goes_by_guid_then_number_then_address(self):
        def show(n, guid="", number="", url=""):
            return {"id": n, "podcast_guid": guid, "feed_id": number, "feed_url": url, "given": ""}
        earlier = {"podcast_guid": "g", "feed_id": "7", "keys": ["a.test/f"]}
        for shows, found in (([show("s01", url="https://a.test/f"), show("s02", guid="g")], "s02"), ([show("s01", url="https://a.test/f"), show("s02", number="7")], "s02"),
                             ([show("s01", url="http://a.test/f")], "s01"), ([show("s01")], "")):
            previous = {"shows": [dict(earlier)]}
            ps.match_previous(shows, previous)
            self.assertEqual(found, previous["shows"][0]["now"])

    def test_a_show_that_died_in_the_index(self):
        self.api.terms = {"pricing": [api_feed(1, "One")]}
        self.dir = os.path.join(self.base, "alive")
        self.collect("--term", "pricing")
        self.fill(s01={"decision": "later", "fit": "Good.", "takes_guests": "yes"})
        first, self.dir = self.dir, os.path.join(self.base, "dead")
        self.api.terms = {"pricing": [api_feed(1, "One", dead=1)]}
        self.collect("--term", "pricing", "--previous", first)
        row = json.loads(self.read(ps.LIST_FILE))["shows"][0]
        self.assertEqual(("drop", "ended", ""), (row["decision"], row["drop_reason"], row["fit"]))
        self.assertEqual("not read this time", self.rows(ps.SINCE_CSV)[0]["change"])
        self.ok("finalize")
        self.assertEqual(["left the list"], [r["change"] for r in self.rows(ps.CHANGES_CSV)])

    def test_same_folder_is_refused(self):
        self.assertIn("same folder", self.refused("collect", "--subject", "x", "--feed", FEED, "--previous", self.dir, "--force"))


class CommandLineTests(Case):
    def bad(self, *argv) -> str:
        err = self.refused("collect", "--subject", "x", *argv)
        self.assertEqual(1, len(err.strip().splitlines()))
        self.assertEqual(([], []), (self.requests, self.api.sent))
        return err

    def test_every_refusal(self):
        some = ("--feed", FEED)
        for argv, said in (((), "where to look"), (tuple(x for n in range(9) for x in ("--term", f"t{n}")), "too many"),
                           (tuple(x for n in range(21) for x in ("--title", f"t{n}")), "too many"), (tuple(x for n in range(6) for x in ("--peer", f"t{n}")), "too many"),
                           (some + tuple(x for n in range(4) for x in ("--me", f"t{n}")), "too many"), (some + tuple(x for n in range(21) for x in ("--word", f"t{n}")), "too many"),
                           (tuple(x for n in range(41) for x in ("--feed", f"https://a.test/{n}")), "too many"), (("--feed", "a.test"), "not a web address"),
                           (("--feed-file", "none.xml"), "no such file"), (("--feeds-file", "none.txt"), "Cannot read"), (some + ("--delay", "0.5"), "--delay"),
                           (some + ("--delay", "nan"), "--delay"), (some + ("--timeout", "0"), "--timeout"), (some + ("--max-shows", "51"), "--max-shows"),
                           (some + ("--max-shows", "0"), "--max-shows"), (some + ("--episodes", "51"), "--episodes"), (some + ("--today", "30.12.2026"), "not a date"),
                           (some + ("--lang", "English please"), "language code"), (some + ("--previous", "none"), "Cannot read")):
            self.assertIn(said, self.bad(*argv), argv)

    def test_missing_key_matters_only_for_the_api(self):
        with mock.patch.dict(os.environ, {podcastindex.KEY_VAR: ""}):
            self.assertIn(podcastindex.SECRET_VAR, self.bad("--term", "x"))
            self.web[FEED] = feed(item("A"))
            self.collect("--feed", FEED, "--me", "Mia Holt")

    def test_folder(self):
        self.web[FEED] = feed(item("A"))
        self.collect("--feed", FEED)
        ps.save_text(os.path.join(self.dir, "mine.txt"), "keep")
        self.requests = []
        self.assertIn("not empty", self.bad("--feed", FEED))
        self.ok("collect", "--subject", "x", "--feed", FEED, "--force")
        self.assertEqual("keep", self.read("mine.txt"))
        self.assertTrue(os.path.exists(os.path.join(self.dir, "03_shortlist.old-1.json")))

    def test_broken_files(self):
        self.assertIn("Run collect first", self.refused("finalize"))
        self.web[FEED] = feed(item("A"))
        self.collect("--feed", FEED)
        self.assertIn("no show s05", self.refused("routes", "--show", "s05"))
        ps.save_text(os.path.join(self.dir, ps.LIST_FILE), "{")
        self.assertIn("not valid JSON", self.refused("finalize"))

    def test_the_key_and_the_secret_stay_out_of_everything(self):
        self.api.terms = {"pricing": [api_feed(1, "One")]}
        self.api.people = {"Ana Berg": 400}
        self.web["https://show1.test/"] = f"<html><body>{LONG}</body></html>"
        self.collect("--term", "pricing", "--peer", "Ana Berg")
        self.ok("routes", "--show", "s01")
        self.fill(s01={"decision": "drop", "drop_reason": "no guests"})
        self.ok("finalize")
        self.dir = os.path.join(self.base, "other")
        self.api.terms = {"pricing": 401}
        self.refused("collect", "--subject", "x", "--term", "pricing")
        for secret in (KEY, SECRET, "Authorization", "X-Auth"):
            self.assertNotIn(secret, self.everything() + self.printed)


if __name__ == "__main__":
    unittest.main()
