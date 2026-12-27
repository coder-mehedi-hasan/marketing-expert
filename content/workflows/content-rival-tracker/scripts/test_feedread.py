#!/usr/bin/env python3
"""Offline tests for feedread.py. Every feed here is invented.

Run:
    python3 -m unittest test_feedread -v
"""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedread  # noqa: E402

URL = "https://one.example.com/feed/"
SECRET = "Zanzibarquartz"


def rss(*items, head=""):
    return (f'<?xml version="1.0"?>{head}<rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><title>One</title>'
            f'<link>https://one.example.com/</link>{"".join(f"<item>{i}</item>" for i in items)}</channel></rss>').encode()


def atom(*entries, base=""):
    return (f'<feed xmlns="http://www.w3.org/2005/Atom"{base}><title>Two</title>'
            f'{"".join(f"<entry>{e}</entry>" for e in entries)}</feed>').encode()


def first(body):
    return feedread.parse_feed(body, URL)["items"][0]


class FormatsTest(unittest.TestCase):
    def test_rss_2(self):
        feed = feedread.parse_feed(rss(
            "<title>Waxing boots</title><link>https://one.example.com/boots</link><guid isPermaLink='false'>17</guid>"
            "<pubDate>Tue, 24 Nov 2026 23:30:00 -0500</pubDate><category>Care</category><category>Boots</category>"), URL)
        self.assertEqual((feed["format"], feed["count"], feed["error"], feed["refused"]), ("RSS 2.0", 1, None, False))
        self.assertEqual(feed["items"][0], {"link": "https://one.example.com/boots", "id": "17", "title": "Waxing boots",
                                            "published": "2026-11-24", "updated": None, "categories": ["Care", "Boots"]})

    def test_rss_1(self):
        body = (b'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/" '
                b'xmlns:dc="http://purl.org/dc/elements/1.1/"><channel rdf:about="x"><title>T</title></channel>'
                b'<item rdf:about="https://one.example.com/a"><title>Laces</title><link>https://one.example.com/a</link>'
                b'<dc:date>2026-10-02T08:00:00Z</dc:date><dc:creator>Zanzibarquartz</dc:creator></item></rdf:RDF>')
        feed = feedread.parse_feed(body, URL)
        self.assertEqual(feed["format"], "RSS 1.0")
        self.assertEqual((feed["items"][0]["title"], feed["items"][0]["published"]), ("Laces", "2026-10-02"))
        self.assertEqual(feed["items"][0]["id"], "https://one.example.com/a")

    def test_atom(self):
        item = first(atom(
            "<id>tag:two,1</id><title type='html'>Pitching &lt;b&gt;tents&lt;/b&gt; &amp;amp; tarps</title>"
            "<link rel='self' href='/self'/><link rel='alternate' type='application/pdf' href='/a.pdf'/><link href='tents'/>"
            "<published>2026-09-01T10:00:00Z</published><updated>2026-09-05T10:00:00+02:00</updated><category term='Camp'/>"))
        self.assertEqual(item, {"link": "https://one.example.com/feed/tents", "id": "tag:two,1", "title": "Pitching tents & tarps",
                                "published": "2026-09-01", "updated": "2026-09-05", "categories": ["Camp"]})

    def test_atom_without_published_says_so(self):
        item = first(atom("<id>1</id><title>A</title><link href='/a'/><updated>2026-09-05T10:00:00Z</updated>"))
        self.assertEqual((item["published"], item["updated"]), (None, "2026-09-05"))

    def test_xml_base(self):
        self.assertEqual(first(atom("<id>1</id><title>A</title><link href='a'/>", base=" xml:base='/journal/'"))["link"],
                         "https://one.example.com/journal/a")


class ItemsTest(unittest.TestCase):
    def test_everything_is_optional(self):
        self.assertEqual(first(rss(f"<description>{SECRET}</description>")),
                         {"link": "", "id": "", "title": "", "published": None, "updated": None, "categories": []})

    def test_guid_as_address(self):
        self.assertEqual(first(rss("<title>A</title><guid>https://one.example.com/a</guid>"))["link"], "https://one.example.com/a")
        self.assertEqual(first(rss("<title>A</title><guid isPermaLink='false'>https://one.example.com/a</guid>"))["link"], "")
        self.assertEqual(first(rss("<title>A</title><guid>post-17</guid>"))["link"], "")

    def test_text_and_author_are_never_taken(self):
        body = rss(f"<title>A</title><description>{SECRET}</description><author>{SECRET}</author><dc:creator>{SECRET}</dc:creator>"
                   f"<comments>{SECRET}</comments>")
        self.assertNotIn(SECRET, str(feedread.parse_feed(body, URL)))
        body = atom(f"<id>1</id><title>A</title><summary>{SECRET}</summary><content>{SECRET}</content><author><name>{SECRET}</name>"
                    f"</author><source><title>{SECRET}</title></source>")
        self.assertNotIn(SECRET, str(feedread.parse_feed(body, URL)))

    def test_titles_keep_words_in_angle_brackets(self):
        self.assertEqual(first(rss("<title>Why &lt;main&gt; &lt;em&gt;matters&lt;/em&gt;</title>"))["title"], "Why <main> matters")

    def test_long_titles_are_cut(self):
        self.assertLessEqual(len(first(rss(f"<title>{'word ' * 200}</title>"))["title"]), feedread.MAX_TITLE_CHARS)

    def test_days(self):
        for text, day in (("Tue, 24 Nov 2026 10:00:00 GMT", "2026-11-24"), ("24 Nov 26 10:00 EST", "2026-11-24"),
                          ("2026-11-24", "2026-11-24"), ("2026-11-24T10:00:00.5+01:00", "2026-11-24"), ("2026-02-31", None),
                          ("yesterday", None), ("", None), (None, None), ("Tue, 99 Nov 2026 10:00:00 GMT", None)):
            self.assertEqual(feedread.day_of(text), day, text)


class UntrustedTest(unittest.TestCase):
    def test_entities_are_refused(self):
        bomb = '<!DOCTYPE rss [<!ENTITY a "ha"><!ENTITY b "&a;&a;">]>'
        for body in (rss("<title>&b;</title>", head=bomb), b"<!-- <rss> -->" + rss("<title>&b;</title>", head=bomb).split(b"?>", 1)[1],
                     rss("<title>x</title>", head=bomb).decode().replace('<?xml version="1.0"?>', "").encode("utf-16"),
                     rss("<title>x</title>", head='<!DOCTYPE rss [<!ENTITY % p SYSTEM "file:///etc/hosts">]>')):
            feed = feedread.parse_feed(body, URL)
            self.assertEqual((feed["refused"], feed["items"]), (True, []))

    def test_an_article_about_entities_is_read(self):
        feed = feedread.parse_feed(rss("<title>A</title><description><![CDATA[<!ENTITY x 'y'>]]></description>"), URL)
        self.assertEqual((feed["refused"], len(feed["items"])), (False, 1))

    def test_broken_documents_give_a_reason(self):
        whole = rss("<title>A</title>", "<title>B</title>")
        feed = feedread.parse_feed(whole[:whole.index(b"<title>B")], URL)
        self.assertIn("could not be read", feed["error"])
        self.assertEqual([i["title"] for i in feed["items"]], ["A"])
        for body, words in ((b"", "empty"), (b"<html><body>no</body></html>", "not a feed"), (b"plain words", "could not be read"),
                            (b"\x00\x01\x02", "could not be read"), (b'<?xml version="1.0" encoding="no-such"?><rss/>', "could not be read")):
            feed = feedread.parse_feed(body, URL)
            self.assertIn(words, feed["error"])
            self.assertEqual(feed["items"], [])

    def test_a_broken_address_does_not_raise(self):
        self.assertEqual(first(rss("<title>A</title><link>http://[bad</link>"))["link"], "")


class DiscoveryTest(unittest.TestCase):
    def test_links_in_a_page(self):
        page = """<head><LINK REL="alternate feed" TYPE="application/rss+xml; charset=utf-8" title="Posts" href="/feed/">
            <link rel=alternate type=application/atom+xml href=atom.xml /><link rel="alternate" hreflang="de" href="/de/">
            <link rel="stylesheet" type="application/rss+xml" href="/no"><link rel="alternate" type="application/rss+xml" href="/feed/">"""
        self.assertEqual(feedread.feeds_in_page(page, "https://one.example.com/blog/"),
                         [{"url": "https://one.example.com/feed/", "title": "Posts"},
                          {"url": "https://one.example.com/blog/atom.xml", "title": ""}])

    def test_a_page_with_none(self):
        self.assertEqual(feedread.feeds_in_page("<p>nothing <![bad", "https://one.example.com/"), [])


if __name__ == "__main__":
    unittest.main()
