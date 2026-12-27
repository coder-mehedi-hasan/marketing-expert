#!/usr/bin/env python3
"""Read a feed: RSS 2.0, RSS 1.0 (RDF) or Atom. Names, addresses and dates only.

A feed is written by somebody else, so it is untrusted input. A document that declares entities is refused before
anything in it is read, sizes are capped, and a broken document gives a reason and never an exception.

From an item this module takes the link, the id, the title, the dates and the categories. It does not take the
description, the summary, the content or the author, so they cannot reach a file by mistake.

As a library:
    feed = feedread.parse_feed(body, "https://example.com/feed/")
    links = feedread.feeds_in_page(html_text, "https://example.com/")

It fetches nothing and imports no other file of its folder. Standard library only. Python 3.8+.
"""
from __future__ import annotations

import html
import io
import re
import xml.etree.ElementTree as ET
from datetime import date
from email.utils import parsedate_tz
from html.parser import HTMLParser
from urllib.parse import urljoin
from xml.parsers import expat

# This module's own limits. They protect the machine and are part of no specification.
MAX_ITEMS = 5000                # items read from one feed
MAX_TITLE_CHARS = 300           # characters kept of one title
MAX_ID_CHARS = 500              # characters kept of one id
MAX_CATEGORIES = 10             # categories kept for one item
MAX_CATEGORY_CHARS = 80

FEED_TYPES = ("application/rss+xml", "application/atom+xml")        # HTML standard, link type "alternate", read 2026-12-26
FORMATS = {"rss": "RSS 2.0", "rdf": "RSS 1.0", "feed": "Atom"}      # the root element, and what it means
ITEM_NAMES = {"rss": "item", "rdf": "item", "feed": "entry"}
ATOM = "http://www.w3.org/2005/Atom"
XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"
ISO_DAY_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:[Tt\s].*)?")
# Titles often carry simple markup, written out as text. Only known tags are taken away: "Why <main> matters" stays whole.
MARKUP_RE = re.compile(r"</?(?:a|abbr|b|big|br|cite|code|em|font|i|mark|q|s|small|span|strong|sub|sup|u)(?:\s[^<>]*)?/?>", re.IGNORECASE)


class _Stop(Exception):
    """Ends the look at the start of a document as soon as the answer is known."""


def declares_entities(body: bytes) -> bool:
    """Whether an XML document declares entities (<!ENTITY ...>).

    Entities can make a small file grow without limit. They can only be declared before the first element, so the parser
    is stopped there. Asking the parser, and not searching the text, also finds a declaration in another encoding and
    leaves an article that only writes about entities alone.
    """
    parser = expat.ParserCreate()

    def declared(*_):
        raise _Stop(True)

    def element(*_):
        raise _Stop(False)

    parser.EntityDeclHandler = declared
    parser.StartElementHandler = element
    try:
        parser.Parse(body, True)
    except _Stop as stop:
        return stop.args[0]
    except (expat.ExpatError, ValueError, LookupError):
        return False                # it cannot be parsed at all, which the reader reports
    return False


def day_of(text: str | None) -> str | None:
    """YYYY-MM-DD from an RFC 822 date (RSS 2.0) or an ISO 8601 date (Atom, RSS 1.0), else None.

    The day is taken as written. The time zone is not converted.
    """
    text = (text or "").strip()
    match = ISO_DAY_RE.fullmatch(text)
    try:
        if match:
            return date(*map(int, match.groups())).isoformat()
        parts = parsedate_tz(text)
        return date(*parts[:3]).isoformat() if parts else None
    except (ValueError, TypeError, IndexError, OverflowError):
        return None


def _name(tag) -> tuple[str, str]:
    """(namespace, name in lower case) of an element."""
    if not isinstance(tag, str):
        return "", ""
    space, _, name = tag.rpartition("}")
    return space.lstrip("{"), name.lower()


def _text(element: ET.Element, limit: int) -> str:
    text = html.unescape(MARKUP_RE.sub("", " ".join("".join(element.itertext()).split())))
    text = " ".join(MARKUP_RE.sub("", text).split())
    return text if len(text) <= limit else text[:limit - 3].rstrip() + "..."


def _atom_link(links: list[ET.Element]) -> str:
    """The address of the page itself: rel is "alternate" or missing. An HTML one comes first."""
    pages = [n for n in links if (n.get("rel") or "alternate").lower() == "alternate" and n.get("href")]
    pages.sort(key=lambda n: (n.get("type") or "text/html").lower() != "text/html")
    return pages[0].get("href", "").strip() if pages else ""


def _item(element: ET.Element, root: str, base: str) -> dict:
    """The kept facts of one item. Every field can be empty: RSS 2.0 makes each of them optional."""
    found: dict = {"link": "", "id": "", "title": "", "published": None, "updated": None, "categories": []}
    links, permalink = [], ""
    for child in element:
        space, name = _name(child.tag)
        atom = space == ATOM
        if name == "title" and not found["title"] and "search.yahoo.com" not in space:
            found["title"] = _text(child, MAX_TITLE_CHARS)
        elif name == "link" and (atom or root == "feed"):
            links.append(child)
        elif name == "link" and not found["link"]:
            found["link"] = (child.text or "").strip()
        elif name in ("guid", "id") and not found["id"]:
            found["id"] = (child.text or "").strip()[:MAX_ID_CHARS]
            if name == "guid" and child.get("isPermaLink", "true").strip().lower() != "false":
                permalink = (child.text or "").strip()
        elif name in ("pubdate", "published") or (name == "date" and root != "feed"):
            found["published"] = found["published"] or day_of(child.text)
        elif name in ("updated", "modified"):
            found["updated"] = found["updated"] or day_of(child.text)
        elif name in ("category", "subject") and len(found["categories"]) < MAX_CATEGORIES:
            word = " ".join((child.get("label") or child.get("term") or child.text or "").split())[:MAX_CATEGORY_CHARS]
            if word and word not in found["categories"]:
                found["categories"].append(word)
    # RSS 2.0: a guid may stand for the address, unless isPermaLink is "false".
    found["link"] = found["link"] or _atom_link(links) or (permalink if re.match(r"https?://", permalink, re.IGNORECASE) else "")
    if found["link"]:
        try:
            found["link"] = urljoin(urljoin(base, element.get(XML_BASE) or ""), found["link"])
        except ValueError:
            found["link"] = ""
    found["id"] = found["id"] or element.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about", "")[:MAX_ID_CHARS]
    return found


def parse_feed(body: bytes, url: str) -> dict:
    """Read one feed.

    Returns format ("RSS 2.0", "RSS 1.0", "Atom" or ""), refused (it declares entities), error (why it could not be read
    to its end, or None), count (items met) and items. When the XML breaks part way, the items before the break are kept.
    """
    facts: dict = {"format": "", "refused": False, "error": None, "count": 0, "items": []}
    body = body.lstrip(b" \t\r\n")
    if not body:
        return {**facts, "error": "the file is empty"}
    if declares_entities(body):
        return {**facts, "refused": True, "error": "it declares entities, so it was not read"}
    root, kind, base = None, "", url
    try:
        for event, element in ET.iterparse(io.BytesIO(body), events=("start", "end")):
            _, name = _name(element.tag)
            if root is None:
                root, kind = element, name
                if kind not in FORMATS:
                    return {**facts, "error": f"not a feed: the first element is <{name[:40]}>"}
                facts["format"] = FORMATS[kind]
                base = urljoin(url, element.get(XML_BASE) or "")
            elif event == "end" and name == ITEM_NAMES[kind]:
                facts["count"] += 1
                if len(facts["items"]) < MAX_ITEMS:
                    facts["items"].append(_item(element, kind, base))
                element.clear()
    except (ET.ParseError, ValueError, LookupError) as e:
        facts["error"] = f"the XML could not be read: {e}"
    return facts


class _FeedLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.found: list[dict] = []
        self.base = ""

    def handle_starttag(self, tag, attrs):
        given = {name: value or "" for name, value in attrs}
        if tag == "base" and not self.base:
            self.base = given.get("href", "")
        if tag == "link" and "alternate" in given.get("rel", "").lower().split() and given.get("href", "").strip():
            if given.get("type", "").split(";")[0].strip().lower() in FEED_TYPES:
                self.found.append({"href": given["href"].strip(), "title": " ".join(given.get("title", "").split())})

    handle_startendtag = handle_starttag


def feeds_in_page(html_text: str, url: str) -> list[dict]:
    """The feeds a page names with <link rel="alternate">, in order: {"url", "title"}. Broken HTML never raises."""
    reader = _FeedLinks()
    try:
        reader.feed(html_text)
    except (AssertionError, ValueError):
        pass                        # what was found before the break is kept
    found: dict[str, dict] = {}
    for link in reader.found:
        try:
            address = urljoin(urljoin(url, reader.base), link["href"])
        except ValueError:
            continue
        found.setdefault(address, {"url": address, "title": link["title"][:MAX_TITLE_CHARS]})
    return list(found.values())
