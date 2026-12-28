#!/usr/bin/env python3
"""Site crawler: fetch one website politely and write down what was seen.

This module reports facts only. It fetches pages one at a time, follows
robots.txt, reads each HTML page and saves the result. Judging the result is
the job of the tools that import it.

The same file is copied into each workflow that needs it, so that every
workflow folder can be installed on its own. If you change it, change every copy.

Usage:
    python3 sitecrawl.py crawl --url https://example.com --out crawl-out
    python3 sitecrawl.py robots --url https://example.com/some/page --agent googlebot

Files written by crawl:
    01_crawl.json      everything that was fetched and read
    pages.csv          one row per fetched URL
    links.csv          one row per link on each page
    sitemap-urls.csv   one row per sitemap entry

As a library:
    result = sitecrawl.Crawler("https://example.com/", max_pages=50).run()
    page = sitecrawl.extract_page(html_text, "https://example.com/post")

What it does not see: anything a page adds with JavaScript, and anything behind
a login. It sends only GET and HEAD requests, with no cookies and no credentials.

Standard library only. Python 3.8+.
"""
from __future__ import annotations

import argparse
import csv
import functools
import hashlib
import http.client
import io
import ipaddress
import json
import math
import os
import random
import re
import socket
import ssl
import string
import sys
import time
import unicodedata
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from collections import Counter, deque
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from urllib.parse import quote, urlsplit

TOOL = "sitecrawl"
VERSION = "1.0"
CRAWL_FILE = "01_crawl.json"

DEFAULT_USER_AGENT = "site-audit-crawler/1.0 (open-source site audit; run by the site owner)"
CRAWLER_TOKEN = "site-audit-crawler"   # the token matched against robots.txt groups

# Google's documented limits, read on 2026-12-25.
MAX_ROBOTS_BYTES = 500 * 1024          # robots.txt content after 500 KiB is ignored
MAX_ROBOTS_HOPS = 5                    # redirects followed for robots.txt before it counts as missing
MAX_REDIRECT_HOPS = 10                 # redirects Google's crawlers follow by default
MAX_SITEMAP_BYTES = 52_428_800         # 50MB for one uncompressed sitemap file

# This crawler's own limits. They protect the site and the machine, and are not search engine rules.
MAX_BODY_BYTES = 5 * 1024 * 1024       # decompressed bytes read from one page
MAX_OTHER_BYTES = 64 * 1024            # bytes read when the content will not be parsed
MAX_BODY_SECONDS = 60.0                # longest time spent on one body, for servers that send it in drips
READ_CHUNK = 64 * 1024                 # bytes asked for in one read
MAX_URL_LENGTH = 2000                  # longer URLs are recorded but not fetched
MAX_CRAWL_DELAY = 10.0                 # seconds; a longer crawl-delay in robots.txt is cut to this
MAX_UNKNOWN_LINES = 50                 # robots.txt lines kept that are not a known field
MAX_SITEMAP_FILES = 50                 # sitemap files fetched in one crawl
MAX_SITEMAP_URLS_KEPT = 50_000         # sitemap entries kept in total; the rest are only counted
MAX_TREE_DEPTH = 512                   # nested elements followed; deeper ones are flattened
MAX_HEADINGS = 150                     # headings kept for one page
MAX_HEADING_CHARS = 200                # characters kept of one heading
MAX_JSON_LD_TYPES = 20                 # types kept for one JSON-LD block
MAX_TEXT_CHARS = 60_000                # characters of main text kept with keep_text
MAX_SAMPLE_CHARS = 300                 # characters in text_sample
MIN_FIRST_PARAGRAPH = 40               # a shorter paragraph is usually a date or a byline
MAX_FIRST_PARAGRAPH = 500              # characters kept of the first paragraph
MAX_DATA_URI_CHARS = 60                # characters kept of an image written into the page as a data: URI
META_CHARSET_BYTES = 2048              # how far into the page a charset tag is looked for
MAX_EXAMPLES = 5                       # example pages kept for an asset or an external link
PROGRESS_EVERY = 25                    # pages between two progress lines

DEFAULT_SETTINGS = {
    "max_pages": 500,
    "max_depth": None,
    "delay": 0.5,
    "timeout": 20.0,
    "max_urls_per_path": 30,
    "include": [],
    "exclude": [],
    "include_subdomains": False,
    "follow_nofollow": False,
    "ignore_robots": False,
    "user_agent": DEFAULT_USER_AGENT,
    "assets": True,
    "max_assets": 300,
    "check_external": 0,
    "host_variants": True,
    "probe": True,
    "keep_text": False,
}

HTML_TYPES = ("text/html", "application/xhtml+xml")
HTML_START_RE = re.compile(r"\s*(?:<\?xml[^>]*>\s*)?<(?:!doctype\s+html|html|head|body|!--)", re.IGNORECASE)
KEPT_HEADERS = ("x-robots-tag", "link", "cache-control", "strict-transport-security", "content-security-policy",
                "x-content-type-options", "x-frame-options", "referrer-policy", "vary", "last-modified", "etag",
                "server")
PRESENCE_ONLY_HEADERS = ("content-security-policy", "etag")    # stored as true, because the value is long or random
# X-Robots-Tag rules written as "name: value". Any other word before a colon is a user agent.
VALUE_DIRECTIVES = ("max-snippet", "max-image-preview", "max-video-preview", "unavailable_after")
BLOCK_CHECK_TOKENS = ("googlebot", "bingbot", "*")

PAGE_COLUMNS = ["url", "status", "redirect_to", "depth", "content_type", "bytes", "ttfb_ms", "title", "title_count",
                "meta_description", "h1", "h1_count", "word_count", "main_word_count", "published_date",
                "modified_date", "author", "canonical", "meta_robots", "x_robots", "in_sitemap", "googlebot_allowed",
                "inlinks", "error"]
LINK_COLUMNS = ["source", "target", "anchor_text", "rel", "internal", "in_main", "target_status"]
SITEMAP_COLUMNS = ["loc", "lastmod", "sitemap", "fetched_status"]


class InputProblem(Exception):
    """Something the user can fix. Printed on stderr with exit code 2."""


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def collapse(text: str) -> str:
    """Every run of whitespace becomes one space, and the ends are trimmed."""
    return " ".join(text.split())


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

@dataclass
class Response:
    """One HTTP answer, or the reason there was none."""
    url: str
    status: int = 0                    # 0 when no answer came
    reason: str = ""
    headers: dict = field(default_factory=dict)    # lower-case names, repeated headers joined, no set-cookie
    body: bytes = b""                  # already decompressed
    elapsed_ms: int = 0                # to the end of the body
    ttfb_ms: int = 0                   # to the response headers, connection time included
    error: str | None = None           # "timeout", "dns", "tls: ...", "connection: ..." or "decompression: ..."
    truncated: bool = False            # the body was longer than the limit
    wire_bytes: int | None = None      # size as sent, when known
    content_encoding: str = ""

    @property
    def content_type(self) -> str:
        """The media type alone, lower-case, without the charset."""
        return self.headers.get("content-type", "").split(";")[0].strip().lower()


class _AnswerAsIs(urllib.request.HTTPErrorProcessor):
    """Hand every status back untouched: no redirect is followed and no error is raised."""

    def http_response(self, request, response):
        return response

    https_response = http_response


@functools.lru_cache(maxsize=None)
def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(
        _AnswerAsIs, urllib.request.HTTPSHandler(context=ssl.create_default_context()))


class _Decompressor:
    """Unpacks a gzip or deflate stream piece by piece, never past a given size."""

    def __init__(self, encoding: str):
        self.gzip = encoding == "gzip"
        self._stream = zlib.decompressobj(zlib.MAX_WBITS | 16 if self.gzip else zlib.MAX_WBITS)
        self._started = False

    @property
    def finished(self) -> bool:
        return self._stream.eof or not self._started

    def feed(self, data: bytes, limit: int) -> bytes:
        """Unpack `data`, returning at most `limit` bytes. Raises zlib.error on bad data."""
        out = []
        while data and limit > 0:
            try:
                piece = self._stream.decompress(data, limit)
            except zlib.error:
                if self.gzip or self._started:
                    raise
                # Some servers send deflate without the zlib wrapper.
                self._stream = zlib.decompressobj(-zlib.MAX_WBITS)
                piece = self._stream.decompress(data, limit)
            self._started = True
            out.append(piece)
            limit -= len(piece)
            if not self._stream.eof:
                data = self._stream.unconsumed_tail
            elif self.gzip and self._stream.unused_data.startswith(b"\x1f\x8b"):
                data = self._stream.unused_data     # a gzip file may hold several parts, one after another
                self._stream = zlib.decompressobj(zlib.MAX_WBITS | 16)
            else:
                data = b""
        return b"".join(out)


def _error_text(error: BaseException) -> str:
    """A short, stable description of a network failure."""
    if isinstance(error, urllib.error.URLError) and isinstance(error.reason, BaseException):
        error = error.reason
    if isinstance(error, (socket.timeout, TimeoutError)):
        return "timeout"
    if isinstance(error, socket.gaierror):
        return "dns"
    if isinstance(error, ssl.SSLError):
        reason = getattr(error, "verify_message", "") or getattr(error, "reason", "") or "handshake failed"
        return "tls: " + collapse(str(reason)).lower().replace("_", " ")
    if isinstance(error, ConnectionRefusedError):
        return "connection: refused"
    reason = getattr(error, "strerror", None) or str(error) or type(error).__name__
    return "connection: " + collapse(str(reason))[:120]


def _header_text(value: str) -> str:
    """Header bytes arrive read as Latin-1. Put UTF-8 back where that is what was sent."""
    try:
        return value.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return value


def _to_int(text) -> int | None:
    text = str(text or "").strip()
    return int(text) if text.isascii() and text.isdigit() else None


def _body_limit(url: str, content_type: str, max_bytes: int) -> int:
    """A smaller limit for media, PDF and other files that nothing here reads."""
    readable = not content_type or content_type.startswith("text/") or any(
        word in content_type for word in ("xml", "json", "gzip"))
    if readable or urlsplit(url).path.lower().endswith((".gz", ".xml", ".txt")):
        return max_bytes
    return min(max_bytes, MAX_OTHER_BYTES)


def _read_body(raw, response: Response, max_bytes: int, clock_start: float) -> None:
    """Stream the body into `response`, unpacking as it goes and stopping at `max_bytes`."""
    encoding = response.content_encoding
    unpack = None
    if encoding in ("gzip", "deflate"):
        unpack = _Decompressor(encoding)
    elif encoding:
        response.error = f"decompression: {encoding} is not supported"
        return
    pieces, size, wire = [], 0, 0
    try:
        while size <= max_bytes:
            chunk = raw.read1(READ_CHUNK)
            if not chunk:
                break
            wire += len(chunk)
            piece = unpack.feed(chunk, max_bytes + 1 - size) if unpack else chunk
            pieces.append(piece)
            size += len(piece)
            if time.monotonic() - clock_start > MAX_BODY_SECONDS:
                response.error = "timeout"
                break
        else:
            response.truncated = True
        if not response.truncated and not response.error:
            if raw.length:
                response.error = "connection: the body ended early"
            elif unpack and not unpack.finished:
                response.error = "decompression: the compressed data ended early"
    except zlib.error as e:
        response.error = "decompression: " + collapse(str(e))
    except (OSError, http.client.HTTPException) as e:
        response.error = _error_text(e)
    response.body = b"".join(pieces)[:max_bytes]
    if not response.truncated and not response.error:
        response.wire_bytes = wire


def http_fetch(url: str, method: str = "GET", headers: dict | None = None, timeout: float = 20.0,
               max_bytes: int = MAX_BODY_BYTES) -> Response:
    """Send one GET or HEAD request. Never follows a redirect and never raises on a network error.

    `timeout` covers the connection and each wait for data. When the headers arrive
    but the body fails, the status is kept and `error` says what went wrong.
    """
    response = Response(url=url)
    if method not in ("GET", "HEAD"):
        raise ValueError("Only GET and HEAD requests are sent.")
    target = normalize_url(url)
    if target is None:
        response.error = "connection: only http and https URLs can be fetched"
        return response
    sent = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "en",
    }
    sent.update(headers or {})
    start = time.monotonic()
    try:
        with _opener().open(urllib.request.Request(target, headers=sent, method=method), timeout=timeout) as raw:
            response.ttfb_ms = round((time.monotonic() - start) * 1000)
            response.status, response.reason = raw.status, raw.reason or ""
            for name, value in raw.headers.items():
                name, value = name.lower(), _header_text(value)
                if name != "set-cookie":
                    old = response.headers.get(name)
                    response.headers[name] = f"{old}, {value}" if old else value
            encoding = response.headers.get("content-encoding", "").strip().lower()
            response.content_encoding = {"identity": "", "x-gzip": "gzip"}.get(encoding, encoding)
            response.wire_bytes = _to_int(response.headers.get("content-length"))
            if method == "GET":
                _read_body(raw, response, _body_limit(target, response.content_type, max_bytes), start)
    except (OSError, http.client.HTTPException, ValueError) as e:
        response.error = _error_text(e)
    response.elapsed_ms = round((time.monotonic() - start) * 1000)
    return response


# ---------------------------------------------------------------------------
# URLs
# ---------------------------------------------------------------------------

SCHEME_RE = re.compile(r"([a-z][a-z0-9+.-]*):", re.IGNORECASE)
HOST_RE = re.compile(r"[a-z0-9._-]+")
PERCENT_RE = re.compile(r"%([0-9A-Fa-f]{2})?")
PATH_SAFE = "/:@!$&'()*+,;=~%"
QUERY_SAFE = "/:@!$&'()*+,;=~%?[]{}|\\^`"
DEFAULT_PORTS = {"http": 80, "https": 443}


def _encode(text: str, safe: str = PATH_SAFE) -> str:
    """Percent-encode what a path may not hold, and write existing escapes in upper case."""
    return PERCENT_RE.sub(lambda m: m.group(0).upper() if m.group(1) else "%25", quote(text, safe=safe))


def _remove_dot_segments(path: str) -> str:
    segments = path.split("/")[1:]
    kept: list[str] = []
    for segment in segments:
        if segment == "..":
            if kept:
                kept.pop()
        elif segment != ".":
            kept.append(segment)
    if segments[-1] in (".", ".."):
        kept.append("")
    return "/" + "/".join(kept)


def _normalize_host(host: str) -> str | None:
    """Lower-case, international names in punycode, IPv6 in brackets. None if it is not a host."""
    if ":" in host:
        return f"[{ipaddress.IPv6Address(host)}]"
    host = host.encode("idna").decode("ascii").lower()
    return host if HOST_RE.fullmatch(host) else None


def normalize_url(url: str, base: str | None = None) -> str | None:
    """One spelling for each URL, or None when it is not a web address.

    Resolves against `base`, then lower-cases the scheme and host, drops the
    default port, the fragment and any user name, and removes dot segments. The
    query string keeps its order and case. "/a" and "/a/" stay different.
    """
    if not isinstance(url, str):
        return None
    text = re.sub(r"[\t\r\n]", "", url).strip()
    if not text or text.startswith("#"):
        return None
    # Browsers read a backslash in the address part as a slash.
    address = re.match(r"[^?#]*", text).group(0)
    text = address.replace("\\", "/") + text[len(address):]
    scheme = SCHEME_RE.match(text)
    if scheme and scheme.group(1).lower() not in DEFAULT_PORTS:
        return None
    try:
        if not scheme:
            root = normalize_url(base) if base else None
            if root is None:
                return None
            parts = urlsplit(root)
            if text.startswith("//"):
                text = f"{parts.scheme}:{text}"
            elif text.startswith("/"):
                text = f"{parts.scheme}://{parts.netloc}{text}"
            elif text.startswith("?"):
                text = f"{parts.scheme}://{parts.netloc}{parts.path}{text}"
            else:
                folder = parts.path.rsplit("/", 1)[0]
                text = f"{parts.scheme}://{parts.netloc}{folder}/{text}"
        parts = urlsplit(text)
        host = _normalize_host(parts.hostname or "")
        if not host:
            return None
        port = parts.port
        netloc = host if port in (None, DEFAULT_PORTS[parts.scheme]) else f"{host}:{port}"
        path = _remove_dot_segments(_encode(parts.path or "/"))
        query = "?" + quote(parts.query, safe=QUERY_SAFE) if parts.query else ""
    except ValueError:      # a bad port, a bad IPv6 address or a host that cannot be encoded
        return None
    return f"{parts.scheme}://{netloc}{path}{query}"


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def _netloc(url: str) -> str:
    return urlsplit(url).netloc


def redirect_target(response: Response) -> str | None:
    """The normalised Location of a redirect, or None when the answer is not a usable redirect."""
    if 300 <= response.status < 400 and response.status != 304:
        return normalize_url(response.headers.get("location", ""), response.url)
    return None


# ---------------------------------------------------------------------------
# robots.txt
# ---------------------------------------------------------------------------

UNRESERVED_ESCAPE_RE = re.compile(r"%(?:2D|2E|5F|7E|3\d|[46][1-9A-F]|[57][0-9A])")


def _comparable(path: str) -> str:
    """The one form in which URLs and rules are compared: escapes only where they are needed."""
    return UNRESERVED_ESCAPE_RE.sub(lambda m: chr(int(m.group(0)[1:], 16)), _encode(path, PATH_SAFE + "?"))


def _rule_matches(pattern: str, path: str) -> bool:
    """Match one rule path: `*` is any run of characters, `$` at the end is the end of the URL."""
    anchored = pattern.endswith("$")
    first, *rest = (pattern[:-1] if anchored else pattern).split("*")
    if not path.startswith(first):
        return False
    position = len(first)
    if not rest:
        return not anchored or position == len(path)
    for part in rest[:-1]:
        found = path.find(part, position)
        if found < 0:
            return False
        position = found + len(part)
    if anchored:
        return path.endswith(rest[-1]) and len(path) - len(rest[-1]) >= position
    return path.find(rest[-1], position) >= 0


def _product_token(user_agent: str) -> str:
    """"Googlebot/2.1 (...)" becomes "googlebot"."""
    return re.split(r"[/\s]", user_agent.strip(), maxsplit=1)[0].lower()


class Robots:
    """One parsed robots.txt, matched the way Google documents it.

    `groups` lists the groups as they stand in the file. Groups that name the same
    user agent are joined when a URL is checked.
    """

    def __init__(self) -> None:
        self.groups: list[dict] = []
        self.sitemaps: list[str] = []
        self.unknown_lines: list[dict] = []
        self.line_count = 0
        self.truncated = False
        self._delays: dict[str, float] = {}
        self._rules: dict[str, list[tuple[int, bool, str, str]]] = {}    # agent -> (length, allow, pattern, label)

    @classmethod
    def parse(cls, text: str | bytes) -> Robots:
        """Parse the file. Only the first 500 KiB count, as Google documents."""
        robots = cls()
        data = text.encode("utf-8", "replace") if isinstance(text, str) else text
        robots.truncated = len(data) > MAX_ROBOTS_BYTES
        content = data[:MAX_ROBOTS_BYTES].decode("utf-8-sig", "replace")
        lines = re.split(r"\r\n|\r|\n", content)
        if lines[-1] == "":
            lines.pop()
        robots.line_count = len(lines)
        group: dict | None = None
        naming = False                  # still reading the user-agent lines at the top of a group
        for number, line in enumerate(lines, 1):
            name, colon, value = line.split("#", 1)[0].partition(":")
            name, value = name.strip().lower(), value.strip()
            if not name and not colon:
                continue
            if name == "user-agent" and value:
                if not naming:
                    group = {"user_agents": [], "rules": [], "crawl_delay": None}
                    robots.groups.append(group)
                    naming = True
                group["user_agents"].append(value)
                robots._rules.setdefault(_product_token(value), [])
            elif name in ("allow", "disallow") and group:
                naming = False
                group["rules"].append({"type": name, "path": value, "line": number})
                robots._add_rule(group, name, value)
            elif name == "crawl-delay" and group and re.fullmatch(r"\d+(\.\d*)?|\.\d+", value):
                # Google ignores this field, so it does not end the list of user agents. It counts
                # only for the user agents named above it.
                group["crawl_delay"] = float(value)
                for agent in group["user_agents"]:
                    robots._delays[_product_token(agent)] = float(value)
            elif name == "sitemap" and value:
                robots.sitemaps.append(value)
            elif len(robots.unknown_lines) < MAX_UNKNOWN_LINES:
                robots.unknown_lines.append({"line": number, "text": collapse(line)[:200]})
        return robots

    def _add_rule(self, group: dict, name: str, path: str) -> None:
        if not path:
            return              # an empty rule restricts nothing
        pattern = _comparable(path)
        for agent in {_product_token(a) for a in group["user_agents"]}:
            self._rules[agent].append((len(pattern), name == "allow", pattern, f"{name}: {path}"))

    def _group_for(self, token: str) -> str | None:
        """The user agent whose rules apply: the longest that matches, else `*`, else None."""
        token = _product_token(token)
        matches = [a for a in self._rules if a != "*" and (token == a or token.startswith(a + "-"))]
        if matches:
            return max(matches, key=len)
        return "*" if "*" in self._rules else None

    def matching_rule(self, url: str, token: str) -> dict:
        """Whether `token` may fetch `url`, with the deciding rule and the group it came from.

        The longest rule wins, and allow wins a tie. `url` may also be a bare path.
        """
        group = self._group_for(token)
        parts = urlsplit(normalize_url(url) or url)
        path = _comparable((parts.path or "/") + ("?" + parts.query if parts.query else ""))
        if group is None or path == "/robots.txt":
            return {"allowed": True, "rule": None, "group": group}
        matches = [rule for rule in self._rules[group] if _rule_matches(rule[2], path)]
        if not matches:
            return {"allowed": True, "rule": None, "group": group}
        _, allowed, _, label = max(matches, key=lambda rule: rule[:2])
        return {"allowed": allowed, "rule": label, "group": group}

    def allowed(self, url: str, token: str) -> bool:
        return self.matching_rule(url, token)["allowed"]

    def crawl_delay(self, token: str) -> float | None:
        group = self._group_for(token)
        return self._delays.get(group) if group else None


# ---------------------------------------------------------------------------
# HTML: a small tree that survives broken markup
# ---------------------------------------------------------------------------

VOID_TAGS = frozenset("area base br col embed hr img input link meta param source track wbr".split())
HEAD_TAGS = frozenset("title meta link script style base noscript template".split())
RAW_TAGS = frozenset("script style title".split())
INERT_TAGS = frozenset("noscript template svg".split())               # not part of the page a visitor sees
UNSEEN_TAGS = INERT_TAGS | RAW_TAGS                                   # left out of visible text
CHROME_TAGS = frozenset("nav header footer aside form".split())       # left out of the main content
BLOCK_TAGS = frozenset(
    "address article aside blockquote br button caption center dd details dialog div dl dt fieldset figcaption figure "
    "footer form h1 h2 h3 h4 h5 h6 header hr legend li main menu nav ol optgroup option p pre section select "
    "summary table tbody td textarea tfoot th thead tr ul".split())
CLOSES_P = frozenset(
    "address article aside blockquote center details dialog div dl fieldset figcaption figure footer form h1 h2 h3 h4 "
    "h5 h6 header hr main menu nav ol p pre section table ul".split())
HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")
TABLE_TAGS = frozenset("table tbody thead tfoot tr td th caption".split())
CLOSING_LIMITS = frozenset("table td th caption object".split())      # a stray end tag does not reach past these

# Start tags that end an earlier element whose own end tag was left out: what they end, and where the search stops.
IMPLIED_ENDS = {
    "li": (frozenset(["li"]), frozenset(["ul", "ol", "menu"])),
    "dt": (frozenset(["dt", "dd"]), frozenset(["dl"])),
    "dd": (frozenset(["dt", "dd"]), frozenset(["dl"])),
    "option": (frozenset(["option"]), frozenset(["select", "datalist"])),
    "td": (frozenset(["td", "th"]), frozenset(["tr", "table"])),
    "th": (frozenset(["td", "th"]), frozenset(["tr", "table"])),
    "tr": (frozenset(["tr"]), frozenset(["table"])),
    "tbody": (frozenset(["thead", "tbody", "tfoot"]), frozenset(["table"])),
    "tfoot": (frozenset(["thead", "tbody", "tfoot"]), frozenset(["table"])),
    "a": (frozenset(["a"]), CLOSING_LIMITS),
}
CLOSE_P = (frozenset(["p"]), CLOSING_LIMITS | {"button"})
# HTMLParser stops with an error on "<![" followed by a word it does not know.
BAD_SECTION_RE = re.compile(r"<!\[(?!(?:cdata|if|else|endif)\b)", re.IGNORECASE)


class _Node:
    """One element. `children` holds elements and strings in document order."""
    __slots__ = ("tag", "attrs", "children", "parent", "depth", "in_head")

    def __init__(self, tag: str, attrs: dict, parent: _Node | None, in_head: bool):
        self.tag, self.attrs, self.parent, self.in_head = tag, attrs, parent, in_head
        self.children: list = []
        self.depth: int = parent.depth + 1 if parent else 0

    def get(self, name: str) -> str:
        return self.attrs.get(name, "").strip()

    def tokens(self, name: str) -> list[str]:
        return self.attrs.get(name, "").lower().split()


class _TreeBuilder(HTMLParser):
    """Builds the tree. The html, head and body tags set flags and are not nodes themselves."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#document", {}, None, False)
        self.outer_attrs: dict[str, dict] = {"html": {}, "body": {}}
        self.in_head = True             # until <body>, or the first thing that can only stand in a body
        self._open = self.root

    def handle_starttag(self, tag, attrs):
        values: dict[str, str] = {}
        for name, value in attrs:
            values.setdefault(name, value or "")
        if tag in ("html", "head", "body"):
            if tag == "body":
                self.in_head = False
            for name, value in values.items():
                self.outer_attrs.get(tag, {}).setdefault(name, value)
            return
        if self.in_head and tag not in HEAD_TAGS and not self._inside(INERT_TAGS):
            self.in_head = False
        if tag in CLOSES_P:
            self._close_implied(*CLOSE_P)
        if tag in IMPLIED_ENDS:
            self._close_implied(*IMPLIED_ENDS[tag])
        if tag in HEADING_TAGS and self._open.tag in HEADING_TAGS:
            self._open = self._open.parent
        node = _Node(tag, values, self._open, self.in_head)
        self._open.children.append(node)
        if tag not in VOID_TAGS and node.depth < MAX_TREE_DEPTH:
            self._open = node

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        # Outside SVG, HTML ignores the slash in <div/>.
        if self._open.tag == tag and (tag in RAW_TAGS or self._inside(frozenset(["svg", "math"]))):
            self._open = self._open.parent

    def handle_endtag(self, tag):
        limits = frozenset(["table"]) if tag in TABLE_TAGS else CLOSING_LIMITS
        node = self._open
        while node.parent:
            if node.tag == tag:
                self._open = node.parent
                return
            if node.tag in limits:
                return
            node = node.parent

    def handle_data(self, data):
        if self.in_head and self._open is self.root and data.strip():
            self.in_head = False
        self._open.children.append(data)

    def _inside(self, tags: frozenset) -> bool:
        node = self._open
        while node.parent:
            if node.tag in tags:
                return True
            node = node.parent
        return False

    def _close_implied(self, closes: frozenset, limits: frozenset) -> None:
        node = self._open
        while node.parent and node.tag not in closes:
            if node.tag in limits:
                return
            node = node.parent
        if node.parent:
            self._open = node.parent


def _build_tree(html_text: str) -> _TreeBuilder:
    builder = _TreeBuilder()
    try:
        builder.feed(BAD_SECTION_RE.sub("&lt;![", html_text))
        builder.close()
    except (AssertionError, NotImplementedError):
        pass            # html.parser gave up on a malformed declaration: keep what was read before it
    return builder


def _walk(root: _Node, skip: frozenset = frozenset()):
    """Yield ("open", node), ("text", string) and ("close", node) in document order."""
    stack: list[tuple[str, object]] = [("open", root)]
    while stack:
        event, item = stack.pop()
        yield event, item
        if event == "open":
            stack.append(("close", item))
            for child in reversed(item.children):
                if isinstance(child, str):
                    stack.append(("text", child))
                elif child.tag not in skip:
                    stack.append(("open", child))


def _elements(root: _Node, skip: frozenset = INERT_TAGS) -> list[_Node]:
    return [item for event, item in _walk(root, skip) if event == "open" and item is not root]


def _lines_of(root: _Node, skip: frozenset = UNSEEN_TAGS) -> str:
    """Visible text with one line for each block element."""
    parts = []
    for event, item in _walk(root, skip):
        if event == "text":
            parts.append(re.sub(r"\s+", " ", item))
        elif item.tag in BLOCK_TAGS:
            parts.append("\n")
    lines = (collapse(line) for line in "".join(parts).split("\n"))
    return "\n".join(line for line in lines if line)


def _text_of(root: _Node, skip: frozenset = UNSEEN_TAGS) -> str:
    return collapse(_lines_of(root, skip))


def _has_ancestor(node: _Node, tag: str) -> bool:
    while node.parent:
        node = node.parent
        if node.tag == tag:
            return True
    return False


def _raw_text(node: _Node) -> str:
    return "".join(child for child in node.children if isinstance(child, str))


# ---------------------------------------------------------------------------
# HTML: reading the facts
# ---------------------------------------------------------------------------

WORD_RE = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*")
# Thai, Lao, Japanese kana and Chinese characters: scripts written without spaces between words.
UNSPACED_RE = re.compile(r"[\u0E00-\u0EFF\u3040-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uF900-\uFAFF\U00020000-\U0003FFFF]")
META_ROBOTS_NAMES = ("robots", "googlebot", "googlebot-news", "bingbot")
OPEN_GRAPH_KEYS = ("og:title", "og:description", "og:image", "og:url", "og:type")
APP_ROOT_IDS = ("root", "app", "__next", "__nuxt")
NEEDS_JS_RE = re.compile(r"(?:enable|requires?|needs?|turn on|activate)\s+javascript|javascript\s+(?:is\s+)?"
                         r"(?:required|disabled|to be enabled)", re.IGNORECASE)
META_REFRESH_RE = re.compile(r"\s*(\d+)(?:\.\d*)?\s*(?:[;,\s]\s*(?:url\s*=\s*)?(.*))?", re.IGNORECASE | re.DOTALL)
META_CHARSET_RE = re.compile(rb"<meta\b[^>]*?charset\s*=\s*[\"']?\s*([A-Za-z0-9_:.-]+)", re.IGNORECASE)
CHARSET_RE = re.compile(r"charset\s*=\s*[\"']?\s*([^\s\"';,]+)", re.IGNORECASE)
# The attribute that loads something into the page, by tag. Forms are added because they send data.
SUBRESOURCES = {"img": "src", "script": "src", "iframe": "src", "video": "src", "audio": "src", "source": "src",
                "embed": "src", "object": "data", "form": "action"}
VIDEO_HOST_RE = re.compile(r"(?:^|\.)(?:youtube\.com|youtube-nocookie\.com|vimeo\.com|wistia\.(?:com|net)|"
                           r"dailymotion\.com)$")
ISO_DATE_RE = re.compile(r"(\d{4})(-?)(\d{2})\2(\d{2})(?:[T\s]\s*\d{2}(?::?\d{2}.*)?)?")
WRITTEN_WORK_TYPES = frozenset(["Article", "BlogPosting", "NewsArticle", "TechArticle", "HowTo", "Recipe"])
REPORTED_TYPES = WRITTEN_WORK_TYPES | {"FAQPage", "Product", "Review", "VideoObject", "BreadcrumbList"}
# Items inside a page that carry a date or author of their own, which is not the page's.
REPLY_TYPES = frozenset(["Comment", "Review", "UserReview", "CriticReview", "Question", "Answer"])


def _usable_charset(label: str | None) -> str | None:
    """The codec to decode with, or None when Python does not know the label."""
    if not label:
        return None
    try:
        b"a".decode(label, "replace")
    except (LookupError, ValueError):
        return None
    # Browsers read pages labelled Latin-1 or ASCII as Windows-1252, which adds curly quotes and dashes.
    return "cp1252" if label.lower() in ("iso-8859-1", "latin-1", "latin1", "ascii", "us-ascii") else label


def decode_html(body: bytes, content_type: str = "") -> tuple[str, str, str]:
    """(text, charset, where the charset came from: "header", "meta" or "default")."""
    header = CHARSET_RE.search(content_type)
    tag = META_CHARSET_RE.search(body[:META_CHARSET_BYTES])
    labels = [("header", header.group(1) if header else None),
              ("meta", tag.group(1).decode("ascii") if tag else None)]
    for source, label in labels:
        if source == "meta" and label and label.lower().startswith("utf-16"):
            label = "utf-8"         # a tag that can be read as single bytes is not in UTF-16
        codec = _usable_charset(label)
        if codec:
            return body.decode(codec, "replace").lstrip("\ufeff"), label.lower(), source
    return body.decode("utf-8", "replace").lstrip("\ufeff"), "utf-8", "default"


def count_words(text: str) -> tuple[int, str]:
    """(count, method). Words are runs of letters or digits; an apostrophe inside a word does not split it.

    When most of the letters belong to a script written without spaces, those
    characters are counted and divided by 2. That is an estimate, not a word count.
    """
    unspaced = 0
    if not text.isascii():
        unspaced = len(UNSPACED_RE.findall(text))
    if unspaced and unspaced * 2 > sum(map(str.isalnum, text)):
        others = WORD_RE.findall(UNSPACED_RE.sub(" ", text))
        return (unspaced + 1) // 2 + len(others), "characters"
    if not text.isascii():
        # Accents and vowel signs stored as separate characters would otherwise cut words apart.
        text = "".join(c for c in text if not unicodedata.category(c).startswith("M"))
    return len(WORD_RE.findall(text)), "words"


def hash_text(text: str) -> str:
    """The same for two texts that differ only in case and whitespace."""
    return hashlib.sha1(collapse(text).lower().encode("utf-8", "replace")).hexdigest()


def iso_date(raw: str | None) -> str | None:
    """YYYY-MM-DD from an ISO 8601 date or date and time, else None. The zone is not converted."""
    match = ISO_DATE_RE.fullmatch((raw or "").strip())
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(3)), int(match.group(4))).isoformat()
    except ValueError:
        return None


def _directives(content: str) -> list[str]:
    return [d for d in (collapse(part).lower() for part in content.split(",")) if d]


def _add_new(target: list, values) -> None:
    target.extend(v for v in dict.fromkeys(values) if v not in target)


def _heading_rows(elements: list[_Node]) -> list[dict]:
    return [{"level": int(n.tag[1]), "text": _text_of(n)} for n in elements if n.tag in HEADING_TAGS]


def _short_headings(rows: list[dict]) -> list[dict]:
    return [{"level": r["level"], "text": r["text"][:MAX_HEADING_CHARS]} for r in rows[:MAX_HEADINGS]]


class _PageReader:
    """Reads the facts from one parsed document."""

    def __init__(self, html_text: str, url: str, is_internal, keep_text: bool):
        tree = _build_tree(html_text)
        self.url, self.is_internal, self.keep_text = url, is_internal, keep_text
        self.root, self.outer_attrs = tree.root, tree.outer_attrs
        self.elements = _elements(self.root)
        self.base_href = next((n.attrs["href"] for n in self.elements if n.tag == "base" and "href" in n.attrs), None)
        self.base = normalize_url(self.base_href or "", url) or url
        self.metas: dict[str, list[str]] = {}
        for node in self.elements:
            if node.tag == "meta" and "content" in node.attrs:
                for key in {node.get("name").lower(), node.get("property").lower()} - {""}:
                    self.metas.setdefault(key, []).append(collapse(node.attrs["content"]))
        self.linked_data: list = []         # the JSON-LD blocks that could be read

    def resolve(self, href: str) -> str | None:
        return normalize_url(href, self.base)

    def meta(self, name: str) -> str | None:
        """The first non-empty content of a meta tag."""
        return next((value for value in self.metas.get(name, []) if value), None)

    def tagged(self, *tags: str) -> list[_Node]:
        return [n for n in self.elements if n.tag in tags]

    def read(self) -> dict:
        titles = self.tagged("title")
        descriptions = self.metas.get("description", [])
        headings = _heading_rows(self.elements)
        text = _text_of(self.root)
        words, method = count_words(text)
        html_attrs = self.outer_attrs["html"]
        page = {
            "title": _text_of(titles[0]) if titles else None,
            "titles": [_text_of(t) for t in titles],
            "title_in_head": bool(titles and titles[0].in_head),
            "meta_description": descriptions[0] if descriptions else None,
            "meta_descriptions": descriptions,
            "meta_robots": self.meta_robots(),
            "canonicals": [{"href_raw": n.get("href"), "url": self.resolve(n.get("href")), "in_head": n.in_head}
                           for n in self.tagged("link") if "canonical" in n.tokens("rel")],
            "hreflang": [{"hreflang": n.get("hreflang").lower(), "href_raw": n.get("href"),
                          "url": self.resolve(n.get("href"))}
                         for n in self.tagged("link") if "alternate" in n.tokens("rel") and n.get("hreflang")],
            "base_href": self.base_href,
            "meta_refresh": self.meta_refresh(),
            "lang": (html_attrs.get("lang") or html_attrs.get("xml:lang") or "").strip() or None,
            "viewport": self.meta("viewport"),
            "charset_meta": self.charset_meta(),
            "h1": [h["text"] for h in headings if h["level"] == 1],
            "heading_counts": {tag: sum(h["level"] == int(tag[1]) for h in headings) for tag in HEADING_TAGS},
            "headings": _short_headings(headings),
            "word_count": words,
            "word_count_method": method,
            "text_hash": hash_text(text),
            "text_sample": text[:MAX_SAMPLE_CHARS],
        }
        source, container, skip = self.main_container()
        inside = _elements(container, skip | INERT_TAGS)
        in_main = set(inside)
        page.update(self.links(in_main))
        page.update(self.images(in_main))
        page.update(self.scripts_and_styles())
        page.update({
            "json_ld": self.json_ld(),
            "microdata_types": list(dict.fromkeys(t for n in self.elements for t in n.get("itemtype").split())),
            "open_graph": {key: self.metas[key][0] for key in OPEN_GRAPH_KEYS if key in self.metas},
            "twitter_card": self.meta("twitter:card"),
            "mixed_content": self.mixed_content(),
            "forms": len(self.tagged("form")),
            "js_app_hints": self.js_app_hints(),
        })
        page["article"] = self.article(inside)
        page["main"] = self.main(source, container, skip, inside)
        return page

    # -- head ----------------------------------------------------------------

    def meta_robots(self) -> dict:
        found: dict[str, list[str]] = {"robots": [], "googlebot": []}
        for name in META_ROBOTS_NAMES:
            for content in self.metas.get(name, []):
                _add_new(found.setdefault(name, []), _directives(content))
        return found

    def meta_refresh(self) -> dict | None:
        for node in self.tagged("meta"):
            match = META_REFRESH_RE.fullmatch(node.get("content"))
            if match and node.get("http-equiv").lower() == "refresh":
                return {"seconds": int(match.group(1)), "url": self.resolve((match.group(2) or "").strip(" '\""))}
        return None

    def charset_meta(self) -> str | None:
        for node in self.tagged("meta"):
            if node.get("charset"):
                return node.get("charset").lower()
            if node.get("http-equiv").lower() == "content-type":
                match = CHARSET_RE.search(node.get("content"))
                if match:
                    return match.group(1).lower()
        return None

    # -- body ----------------------------------------------------------------

    def links(self, in_main: set[_Node]) -> dict:
        """One entry for each target, anchor text and place: in the main content or outside it."""
        counts = {"internal": 0, "external": 0, "nofollow": 0, "empty_anchor": 0,
                  "skipped_schemes": {"mailto": 0, "tel": 0, "javascript": 0}, "fragment_only": 0, "invalid": 0}
        entries: dict[tuple[str, str, bool], dict] = {}
        for node in self.tagged("a", "area"):
            if "href" not in node.attrs:
                continue
            href = node.get("href")
            url = self.resolve(href)
            if url is None:
                scheme = SCHEME_RE.match(href)
                if href.startswith("#"):
                    counts["fragment_only"] += 1
                elif scheme and scheme.group(1).lower() not in DEFAULT_PORTS:
                    name = scheme.group(1).lower()
                    counts["skipped_schemes"][name] = counts["skipped_schemes"].get(name, 0) + 1
                else:
                    counts["invalid"] += 1
                continue
            text = node.get("alt") if node.tag == "area" else _text_of(node)
            images = [n for n in _elements(node) if n.tag == "img"]
            is_image_link = bool(images) and not text
            if is_image_link:
                text = collapse(" ".join(n.get("alt") for n in images))
            rel = node.tokens("rel")
            internal = self.is_internal(url)
            counts["internal" if internal else "external"] += 1
            counts["nofollow"] += "nofollow" in rel
            counts["empty_anchor"] += not text
            key = (url, text, node in in_main)
            entry = entries.get(key)
            if entry:
                entry["count"] += 1
                if "nofollow" not in rel:       # one copy that may be followed is enough to follow the link
                    entry["rel"] = [r for r in entry["rel"] if r != "nofollow"]
                continue
            entry = entries[key] = {"url": url, "text": text, "rel": rel, "internal": internal, "in_main": key[2],
                                    "count": 1, "is_image_link": is_image_link}
            if href != url:
                entry["href_raw"] = href
        return {"links": list(entries.values()), "link_counts": counts}

    def images(self, in_main: set[_Node]) -> dict:
        images = []
        for node in self.tagged("img"):
            src = node.get("src")
            images.append({
                "url": self.resolve(src),
                "src_raw": src[:MAX_DATA_URI_CHARS] if src.lower().startswith("data:") else src,
                "alt": collapse(node.attrs["alt"]) if "alt" in node.attrs else None,
                "has_dimensions": bool(node.get("width") and node.get("height")),
                "loading": node.get("loading").lower() or None,
                "in_main": node in in_main,
            })
        return {"images": images,
                "image_counts": {"total": len(images), "alt_missing": sum(i["alt"] is None for i in images),
                                 "alt_empty": sum(i["alt"] == "" for i in images)}}

    def scripts_and_styles(self) -> dict:
        scripts = self.tagged("script")
        external = [n for n in scripts if n.get("src")]
        inline = [n for n in scripts if not n.get("src")
                  and (not n.get("type") or n.get("type").lower() == "module" or "javascript" in n.get("type").lower())]
        urls = [self.resolve(n.get("src")) for n in external]
        styles = [self.resolve(n.get("href")) for n in self.tagged("link")
                  if "stylesheet" in n.tokens("rel") and "alternate" not in n.tokens("rel")]
        return {"scripts": {"external": len(external), "inline": len(inline),
                            "urls": list(dict.fromkeys(u for u in urls if u))},
                "stylesheets": list(dict.fromkeys(u for u in styles if u)),
                "iframes": len(self.tagged("iframe"))}

    def mixed_content(self) -> list[dict]:
        """On an https page: what is loaded from, or sent to, an http:// address."""
        if not self.url.startswith("https:"):
            return []
        found = []
        for node in self.elements:
            attribute = SUBRESOURCES.get(node.tag)
            if node.tag == "link" and "stylesheet" in node.tokens("rel"):
                attribute = "href"
            url = self.resolve(node.get(attribute)) if attribute else None
            if url and url.startswith("http:"):
                if {"tag": node.tag, "url": url} not in found:
                    found.append({"tag": node.tag, "url": url})
        return found

    def js_app_hints(self) -> list[str]:
        """Signs that the page is built in the browser. Facts, not a verdict."""
        hints = []
        everything = _elements(self.root, frozenset())
        for node in everything:
            if node.get("id") in APP_ROOT_IDS and not _text_of(node) and not any(
                    n.tag == "img" for n in _elements(node)):
                hints.append(f"#{node.get('id')} is empty")
            if node.tag == "script" and node.get("id") == "__NEXT_DATA__":
                hints.append("__NEXT_DATA__")
            if node.tag == "noscript" and NEEDS_JS_RE.search(_text_of(node)):
                hints.append("noscript asks for JavaScript")
        names = {name for attrs in [n.attrs for n in everything] + list(self.outer_attrs.values()) for name in attrs}
        if "data-reactroot" in names:
            hints.append("data-reactroot")
        if names & {"ng-app", "data-ng-app"}:
            hints.append("ng-app")
        return list(dict.fromkeys(hints))

    # -- structured data and article facts -------------------------------------

    def json_ld(self) -> list[dict]:
        blocks = []
        for node in self.tagged("script"):
            if node.get("type").split(";")[0].strip().lower() != "application/ld+json":
                continue
            try:
                data = json.loads(_raw_text(node))
            except json.JSONDecodeError as e:
                blocks.append({"ok": False, "types": [], "error": f"{e.msg} at line {e.lineno} column {e.colno}"})
            except (ValueError, RecursionError):
                blocks.append({"ok": False, "types": [], "error": "the data is nested too deep or holds a bad number"})
            else:
                self.linked_data.append(data)
                types = dict.fromkeys(t for item in _json_objects(data) for t in _json_types(item))
                blocks.append({"ok": True, "types": list(types)[:MAX_JSON_LD_TYPES], "error": None})
        return blocks

    def article(self, inside: list[_Node]) -> dict:
        """Dates, author and section. `inside` holds the elements of the main content."""
        objects = [item for data in self.linked_data for item in _json_objects(data)]
        types = dict.fromkeys(_short_type(t) for item in objects for t in _json_types(item))
        by_id = {item["@id"]: item for item in objects if isinstance(item.get("@id"), str) and item.get("name")}
        candidates = [o for o in objects if not REPLY_TYPES & {_short_type(t) for t in _json_types(o)}]
        # The written work first, then any other item, such as the WebPage around it.
        candidates.sort(key=lambda o: not WRITTEN_WORK_TYPES & {_short_type(t) for t in _json_types(o)})

        def from_json(key: str, read) -> str | None:
            return next((value for value in (read(o.get(key)) for o in candidates) if value), None)

        def first(*sources: tuple[str, str | None]) -> tuple[str | None, str | None]:
            return next(((value, name) for name, value in sources if value), (None, None))

        published, published_source = first(
            ("json-ld", from_json("datePublished", _json_text)),
            ("meta article:published_time", self.meta("article:published_time")),
            ("time element", _time_value(inside)),
            *((f"meta {name}", self.meta(name)) for name in ("date", "pubdate", "dc.date")))
        modified, modified_source = first(
            ("json-ld", from_json("dateModified", _json_text)),
            ("meta article:modified_time", self.meta("article:modified_time")),
            ("meta og:updated_time", self.meta("og:updated_time")))
        author, author_source = first(
            ("json-ld", from_json("author", lambda value: _json_name(value, by_id))),
            ("meta author", self.meta("author")),
            ("rel=author", next((t for t in (_text_of(n) for n in self.tagged("a") if "author" in n.tokens("rel"))
                                 if t), None)))
        return {
            "published": published, "published_date": iso_date(published), "published_source": published_source,
            "modified": modified, "modified_date": iso_date(modified), "modified_source": modified_source,
            "author": author, "author_source": author_source,
            "section": self.meta("article:section"),
            "tags": [tag for tag in dict.fromkeys(self.metas.get("article:tag", [])) if tag],
            "schema_types": [t for t in types if t in REPORTED_TYPES],
        }

    # -- main content ------------------------------------------------------------

    def main_container(self) -> tuple[str, _Node, frozenset]:
        """(source, element, tags to leave out) for the part of the page that holds its own words.

        A guess from the markup, not a reading of the design. A page that marks up
        its menu as a plain <div> will have the menu counted, and a page that puts
        its text inside a <form> will have the text left out.
        """
        in_article = CHROME_TAGS - {"header"}       # an article's own header usually holds the title
        # An article inside another, such as a comment, is part of the outer one.
        articles = [n for n in _elements(self.root, INERT_TAGS | {"nav", "footer", "aside"})
                    if n.tag == "article" and not _has_ancestor(n, "article")]
        sizes = [count_words(_text_of(n, UNSEEN_TAGS | in_article))[0] for n in articles]
        if any(sizes):
            return "article", articles[sizes.index(max(sizes))], in_article
        by_tag = self.tagged("main")
        by_role = [n for n in self.elements if "main" in n.tokens("role")]
        if by_tag or by_role:
            return "main" if by_tag else "role=main", (by_tag or by_role)[0], CHROME_TAGS
        return "body", self.root, CHROME_TAGS

    def main(self, source: str, container: _Node, skip: frozenset, inside: list[_Node]) -> dict:
        lines = _lines_of(container, UNSEEN_TAGS | skip)
        paragraphs = [t for t in (_text_of(n) for n in inside if n.tag == "p") if t]
        images = [n for n in inside if n.tag == "img"]
        targets = [self.resolve(n.get("href")) for n in inside if n.tag in ("a", "area") and "href" in n.attrs]
        internal = [self.is_internal(url) for url in targets if url]
        embeds = [self.resolve(n.get("src")) for n in inside if n.tag == "iframe"]
        facts = {
            "source": source,
            "word_count": count_words(lines)[0],
            "text_hash": hash_text(lines),
            "paragraphs": len(paragraphs),
            "lists": sum(n.tag in ("ul", "ol") for n in inside),
            "tables": sum(n.tag == "table" for n in inside),
            "images": len(images),
            "images_alt_missing": sum("alt" not in n.attrs for n in images),
            "videos": (sum(n.tag == "video" for n in inside)
                       + sum(bool(url and VIDEO_HOST_RE.search(_netloc(url))) for url in embeds)),
            "links_internal": sum(internal),
            "links_external": len(internal) - sum(internal),
            "headings": _short_headings(_heading_rows(inside)),
            "first_paragraph": next(
                (p[:MAX_FIRST_PARAGRAPH] for p in paragraphs if len(p) >= MIN_FIRST_PARAGRAPH), None),
        }
        if self.keep_text:
            facts["text"] = lines[:MAX_TEXT_CHARS]
            facts["text_truncated"] = len(lines) > MAX_TEXT_CHARS
        return facts


def _json_objects(data):
    """Every object in a JSON-LD block, at any depth, in document order."""
    stack = [data]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            yield item
            stack.extend(reversed(list(item.values())))
        elif isinstance(item, list):
            stack.extend(reversed(item))


def _json_types(item: dict) -> list[str]:
    value = item.get("@type")
    return [t for t in (value if isinstance(value, list) else [value]) if isinstance(t, str)]


def _short_type(name: str) -> str:
    """"https://schema.org/Article" and "schema:Article" become "Article"."""
    return re.split(r"[/#:]", name)[-1]


def _json_text(value) -> str | None:
    if isinstance(value, list):
        value = value[0] if value else None
    return collapse(value) or None if isinstance(value, str) else None


def _json_name(value, by_id: dict) -> str | None:
    """The first author's name: a string, an object with a name, or a reference to one elsewhere on the page."""
    for item in value if isinstance(value, list) else [value]:
        if isinstance(item, dict):
            item = item.get("name") or by_id.get(str(item.get("@id")), {}).get("name")
        name = _json_text(item)
        if name:
            return name
    return None


def _time_value(inside: list[_Node]) -> str | None:
    """The first <time> that holds a date, else the first that is not a duration such as PT5M."""
    values = [n.get("datetime") or _text_of(n) for n in inside
              if n.tag == "time" and ("datetime" in n.attrs or "pubdate" in n.attrs)]
    values = [v for v in values if v and not v.upper().startswith("P")]
    return next((v for v in values if iso_date(v)), values[0] if values else None)


def extract_page(html_text: str, url: str, is_internal=None, keep_text: bool = False) -> dict:
    """Everything read from one HTML document. Never raises on broken HTML.

    `is_internal` is a function(url) -> bool that says which links stay on the
    site; without it, a link is internal when its host is the page's own.
    `keep_text` adds the words of the main content.

    What is inside <noscript>, <template> and <svg> is not counted. The main
    content is a guess from the markup: see _PageReader.main_container.
    """
    host = _netloc(url)
    page = _PageReader(html_text, url, is_internal or (lambda link: _netloc(link) == host), keep_text).read()
    page["html_bytes"] = len(html_text.encode("utf-8", "replace"))
    return page


# ---------------------------------------------------------------------------
# Header facts
# ---------------------------------------------------------------------------

LINK_HEADER_RE = re.compile(r"<([^>]*)>((?:\s*;\s*[\w*-]+(?:\s*=\s*(?:\"[^\"]*\"|[^\",;\s]+))?)*)")
LINK_PARAM_RE = re.compile(r";\s*([\w*-]+)\s*=\s*(?:\"([^\"]*)\"|([^\",;\s]+))")


def parse_x_robots(value: str) -> dict:
    """X-Robots-Tag rules by user agent, with `*` for rules that name none.

    Repeated headers arrive joined with commas. A rule that follows a named user
    agent is read as belonging to it, even if it came in a header of its own.
    """
    found: dict[str, list[str]] = {"*": [], "googlebot": []}
    agent = "*"
    for directive in _directives(value):
        name, colon, rest = directive.partition(":")
        if colon and name.strip() not in VALUE_DIRECTIVES:
            agent, directive = name.strip(), rest.strip()
        if directive:
            _add_new(found.setdefault(agent, []), [directive])
    return found


def parse_link_header(value: str, url: str) -> tuple[str | None, list[dict]]:
    """(canonical URL, hreflang entries) from an HTTP Link header."""
    canonical, hreflang = None, []
    for href, raw_params in LINK_HEADER_RE.findall(value):
        params = {name.lower(): quoted or plain for name, quoted, plain in LINK_PARAM_RE.findall(raw_params)}
        rel = params.get("rel", "").lower().split()
        if "canonical" in rel and canonical is None:
            canonical = normalize_url(href, url)
        if "alternate" in rel and params.get("hreflang"):
            hreflang.append({"hreflang": params["hreflang"].lower(), "href_raw": href, "url": normalize_url(href, url)})
    return canonical, hreflang


# ---------------------------------------------------------------------------
# Sitemaps
# ---------------------------------------------------------------------------

# The root element, and what it means: the type reported and the element that holds one entry.
SITEMAP_ROOTS = {"urlset": ("urlset", "url"), "sitemapindex": ("index", "sitemap")}


def _local_name(tag) -> str:
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def _sitemap_entry(element: ET.Element, url: str) -> dict:
    values = {"loc": "", "lastmod": None}
    alternates = []
    for child in element:
        name = _local_name(child.tag)
        if name in values:
            values[name] = (child.text or "").strip()
        elif name == "link" and child.get("hreflang"):
            alternates.append({"hreflang": child.get("hreflang"), "href": child.get("href", "")})
    entry = {"loc": values["loc"], "url": normalize_url(values["loc"]), "lastmod": values["lastmod"] or None,
             "sitemap": url}
    if alternates:
        entry["alternates"] = alternates
    return entry


def parse_sitemap(body_bytes: bytes, url: str) -> dict:
    """Read one sitemap file: XML, gzipped XML or plain text with one URL per line.

    Returns type ("urlset", "index", "text" or "error"), url_count, size_bytes
    (uncompressed), gzipped, error, has_lastmod, has_hreflang, non_absolute and
    entries. For an index the entries are the sitemaps it lists. When the XML
    breaks part way, the entries read before the break are kept.
    """
    facts = {"type": "error", "url_count": 0, "size_bytes": len(body_bytes), "gzipped": False, "error": None,
             "has_lastmod": 0, "has_hreflang": 0, "non_absolute": 0, "entries": []}

    def add(entry: dict) -> None:
        facts["url_count"] += 1
        facts["has_lastmod"] += bool(entry["lastmod"])
        facts["has_hreflang"] += "alternates" in entry
        facts["non_absolute"] += not re.match(r"https?://", entry["loc"], re.IGNORECASE)
        if len(facts["entries"]) < MAX_SITEMAP_URLS_KEPT:
            facts["entries"].append(entry)

    if body_bytes.startswith(b"\x1f\x8b"):
        facts["gzipped"] = True
        unpack = _Decompressor("gzip")
        try:
            body_bytes = unpack.feed(body_bytes, MAX_SITEMAP_BYTES + 1)
        except zlib.error as e:
            facts["error"] = f"the gzip data could not be read: {e}"
            return facts
        facts["size_bytes"] = len(body_bytes)
        if len(body_bytes) > MAX_SITEMAP_BYTES:
            facts["error"] = f"larger than {MAX_SITEMAP_BYTES:,} bytes uncompressed"
            return facts

    start = body_bytes[:1000].lstrip(b"\xef\xbb\xbf \t\r\n")
    if not start:
        facts["error"] = "the file is empty"
        return facts
    if not start.startswith(b"<") and not start.startswith((b"\xff\xfe", b"\xfe\xff")):
        lines = [line.strip() for line in body_bytes.decode("utf-8-sig", "replace").splitlines() if line.strip()]
        if not any(normalize_url(line) for line in lines):
            facts["error"] = "neither XML nor a list of URLs"
            return facts
        facts["type"] = "text"
        for line in lines:
            add({"loc": line, "url": normalize_url(line), "lastmod": None, "sitemap": url})
        return facts

    root, kind, item_name = None, "error", ""
    try:
        for event, element in ET.iterparse(io.BytesIO(body_bytes), events=("start", "end")):
            if root is None:
                root = element
                name = _local_name(root.tag)
                if name not in SITEMAP_ROOTS:
                    facts["error"] = f"not a sitemap: the first element is <{name}>"
                    return facts
                kind, item_name = SITEMAP_ROOTS[name]
            elif event == "end" and _local_name(element.tag) == item_name:
                add(_sitemap_entry(element, url))
                root.clear()        # keeps memory flat on files with thousands of entries
        facts["type"] = kind
    except (ET.ParseError, ValueError, LookupError) as e:
        facts["error"] = f"the XML could not be read: {e}"
    return facts


# ---------------------------------------------------------------------------
# Crawler
# ---------------------------------------------------------------------------

@dataclass
class _Chain:
    """The result of following redirects by hand."""
    hops: list                         # the redirects, in order
    url: str                           # where it ended
    response: Response | None          # the last answer, or None when robots.txt blocked the last URL
    problem: str | None = None         # why it ended early


class Crawler:
    """Crawls one site. `fetch` and `sleep` can be replaced, so tests need no network and no waiting.

    `fetch` is called as fetch(url, method=, headers=, timeout=, max_bytes=) and
    returns a Response. `now` returns the current time, `rng` picks the letters of
    the URL used to test missing pages, and `log` receives progress lines.
    Settings are the keys of DEFAULT_SETTINGS.
    """

    def __init__(self, start_url: str, fetch=http_fetch, sleep=time.sleep, now=now_utc, rng=None, log=None, **settings):
        unknown = sorted(set(settings) - set(DEFAULT_SETTINGS))
        if unknown:
            raise TypeError(f"Unknown setting: {', '.join(unknown)}")
        self.settings = {**DEFAULT_SETTINGS, **settings}
        self.start_url = normalize_url(start_url)
        if self.start_url is None:
            raise InputProblem(f"Not a web address: {start_url}. Give one that starts with http:// or https://.")
        try:
            self._include = [re.compile(p) for p in self.settings["include"] or []]
            self._exclude = [re.compile(p) for p in self.settings["exclude"] or []]
        except re.error as e:
            raise InputProblem(f"Not a valid regular expression: {e.pattern} ({e}).") from None
        self._fetch, self._sleep, self._now = fetch, sleep, now
        self._rng = rng or random.Random()
        self._log = log or (lambda line: None)
        self.token = _product_token(self.settings["user_agent"]) or CRAWLER_TOKEN

        self.scope_host = _netloc(self.start_url)
        self.pages: dict[str, dict] = {}            # url -> record, in the order fetched
        self.start_chain: list[dict] = []
        self.notes: list[str] = []
        self._requests = 0
        self._robots: dict[str, tuple[dict, Robots]] = {}      # origin -> (record, parsed file)
        self._tried_unreachable: set[str] = set()   # origins with no robots.txt answer that had their one fetch
        self._stopped_by_robots = False
        self._found: dict[str, dict] = {}           # every in-scope URL met: depth, found_in, first_referrer
        self._skipped: dict[str, str] = {}          # url -> why it was not fetched
        self._queue: deque[str] = deque()
        self._hints: list[tuple[str, str, str]] = []           # (url, how, page) from canonical, hreflang, refresh
        self._path_counts: Counter = Counter()      # fetches by URL without its query string
        self._answers: dict[str, Response] = {}     # answers already received, without their bodies
        self._assets: dict[str, dict] = {}
        self._external: dict[str, dict] = {}
        self._sitemaps = {"files": [], "urls": [], "total_urls": 0, "kept_urls": 0}
        self._variants: list[dict] = []
        self._probe: dict | None = None

    def run(self) -> dict:
        """Crawl and return the result described in the module's output files."""
        started = self._now()
        interrupted = False
        try:
            if self._crawl_start():
                self._read_sitemaps()
                self._drain()
                self._crawl_unlinked()
                if self.settings["probe"]:
                    self._probe_missing_page()
                if self.settings["host_variants"]:
                    self._check_host_variants()
                if self.settings["assets"]:
                    self._check_assets()
                if self.settings["check_external"]:
                    self._check_external()
        except KeyboardInterrupt:
            interrupted = True
            self._note("Stopped by the user before the crawl was finished.")
        return self._result(started, interrupted)

    # -- requests ------------------------------------------------------------

    def _note(self, text: str) -> None:
        _add_new(self.notes, [text])

    def delay_for(self, url: str) -> float:
        """Seconds to wait before a request: the setting, or the site's crawl-delay when that is longer."""
        delay = self.settings["delay"]
        if self.settings["ignore_robots"] or _origin(url) not in self._robots:
            return delay
        robots = self._robots[_origin(url)][1]
        asked = robots.crawl_delay(self.token)
        if asked is None:
            asked = robots.crawl_delay("*")
        if asked is None or asked <= delay:
            return delay
        used = max(delay, min(asked, MAX_CRAWL_DELAY))
        self._note(f"robots.txt on {_netloc(url)} asks for a crawl-delay of {asked:g} seconds. "
                   f"The crawler waited {used:g} seconds between requests.")
        return used

    def _request(self, url: str, method: str = "GET", max_bytes: int = MAX_BODY_BYTES) -> Response:
        delay = self.delay_for(url)
        if self._requests and delay > 0:
            self._sleep(delay)
        self._requests += 1
        return self._fetch(url, method=method, headers={"User-Agent": self.settings["user_agent"]},
                           timeout=self.settings["timeout"], max_bytes=max_bytes)

    def _request_head(self, url: str) -> Response:
        """HEAD, then one short GET if the server does not answer HEAD."""
        if url in self._answers:
            return self._answers[url]
        response = self._request(url, "HEAD")
        if response.status in (405, 501) or response.error:
            response = self._request(url, "GET", MAX_OTHER_BYTES)
        return response

    def _follow(self, url: str, max_hops: int, max_bytes: int = MAX_BODY_BYTES, check_robots: bool = True,
                reuse: bool = False) -> _Chain:
        """Follow redirects by hand. `reuse` takes answers already received instead of asking again."""
        hops: list[dict] = []
        while True:
            if check_robots and not self._may_fetch(url):
                return _Chain(hops, url, None, "blocked by robots.txt")
            response = self._answers.get(url) if reuse else None
            if response is None:
                response = self._request(url, max_bytes=max_bytes)
                self._answers[url] = replace(response, body=b"")
            target = redirect_target(response)
            if target is None:
                return _Chain(hops, url, response)
            if len(hops) == max_hops:
                return _Chain(hops, url, response, f"more than {max_hops} redirects")
            hops.append({"url": url, "status": response.status, "location": target})
            if any(hop["url"] == target for hop in hops):
                return _Chain(hops, url, response, "redirect loop")
            url = target

    # -- robots.txt ----------------------------------------------------------

    def robots_for(self, url: str) -> tuple[dict, Robots]:
        """The robots.txt record and rules for the URL's scheme, host and port. Fetched once."""
        origin = _origin(url)
        if origin not in self._robots:
            self._robots[origin] = self._load_robots(origin + "/robots.txt")
        return self._robots[origin]

    def _load_robots(self, url: str) -> tuple[dict, Robots]:
        chain = self._follow(url, MAX_ROBOTS_HOPS, check_robots=False)
        response = chain.response
        if chain.problem:
            state = "redirect_limit"
        elif response.error or response.status == 429 or response.status >= 500:
            state = "unreachable"
        elif 200 <= response.status < 300:
            state = "ok"
        else:
            state = "missing"
        robots = Robots.parse(response.body if state == "ok" else b"")
        size = len(response.body)
        if response.truncated and not response.content_encoding and response.wire_bytes:
            size = response.wire_bytes
        record = {
            "url": url,
            "final_url": chain.url,
            "redirect_hops": chain.hops,
            "status": response.status,
            "state": state,
            "error": response.error,
            "size_bytes": size,
            "truncated": robots.truncated,
            "line_count": robots.line_count,
            "content_type": response.content_type,
            "groups": robots.groups,
            "sitemaps": robots.sitemaps,
            "unknown_lines": robots.unknown_lines,
            "looks_like_html": bool(HTML_START_RE.match(response.body[:1000].decode("utf-8-sig", "replace"))),
            "blocks_everything_for": [t for t in BLOCK_CHECK_TOKENS if not robots.allowed("/", t)],
        }
        return record, robots

    def verdicts(self, url: str, load: bool = True) -> dict:
        """May the crawler, and may googlebot, fetch this URL? None means robots.txt gave no answer."""
        if not load and _origin(url) not in self._robots:
            return {"crawler": None, "googlebot": None, "googlebot_rule": None}
        record, robots = self.robots_for(url)
        if record["state"] == "unreachable":
            return {"crawler": None, "googlebot": None, "googlebot_rule": None}
        google = robots.matching_rule(url, "googlebot")
        return {"crawler": robots.allowed(url, self.token), "googlebot": google["allowed"],
                "googlebot_rule": google["rule"]}

    def _may_fetch(self, url: str, own_site: bool = True) -> bool:
        """Obey robots.txt. The setting to ignore it covers the user's own site only, never other sites."""
        verdict = self.verdicts(url)["crawler"]
        return verdict is not False or (own_site and self.settings["ignore_robots"])

    # -- finding URLs --------------------------------------------------------

    def in_scope(self, url: str) -> bool:
        host = _netloc(url)
        if host == self.scope_host:
            return True
        if not self.settings["include_subdomains"]:
            return False
        site = self.scope_host[4:] if self.scope_host.startswith("www.") else self.scope_host
        return host == site or host.endswith("." + site)

    def _discover(self, url: str, how: str, referrer: str | None) -> dict:
        """Remember that a URL was met, and how. Does not queue it."""
        entry = self._found.setdefault(url, {"depth": None, "found_in": [], "first_referrer": None})
        if entry["first_referrer"] is None and "start" not in entry["found_in"]:
            entry["first_referrer"] = referrer
        _add_new(entry["found_in"], [how])
        return entry

    def _enqueue(self, url: str, depth: int | None, first: bool = False) -> None:
        """Queue a URL unless it is done, or already queued at the same or a smaller depth."""
        entry = self._found[url]
        waiting = entry.get("queued", False)
        closer = depth is not None and (entry["depth"] is None or depth < entry["depth"])
        if url in self.pages or (waiting and not closer):
            return
        if closer:
            entry["depth"] = depth
        entry["queued"] = True
        self._skipped.pop(url, None)
        if first:
            self._queue.appendleft(url)
        else:
            self._queue.append(url)

    def _refusal(self, url: str, load_robots: bool = True) -> str | None:
        """Why a queued URL must not be fetched, or None."""
        entry = self._found[url]
        max_depth = self.settings["max_depth"]
        if len(url) > MAX_URL_LENGTH:
            return "too_long"
        if (self._include and not any(p.search(url) for p in self._include)) or any(
                p.search(url) for p in self._exclude):
            return "excluded"
        if max_depth is not None:
            # A link on a page that no click path reaches has no depth, so a depth limit leaves it out.
            unknown = entry["depth"] is None and entry["found_in"] == ["link"]
            if unknown or (entry["depth"] or 0) > max_depth:
                return "depth"
        if self._stopped_by_robots:
            return "robots"
        if not self.settings["ignore_robots"]:
            if self.verdicts(url, load_robots)["crawler"] is False or _origin(url) in self._tried_unreachable:
                return "robots"
        if self._path_counts[url.split("?")[0]] >= self.settings["max_urls_per_path"]:
            return "query_variants_limit"
        return None

    # -- crawling ------------------------------------------------------------

    def _limit_hit(self) -> bool:
        return len(self.pages) >= self.settings["max_pages"]

    def _crawl_start(self) -> bool:
        """Fetch the start URL and follow its redirects. The last host becomes the scope host.

        Returns whether there is a site to go on with.
        """
        url, previous = self.start_url, None
        while True:
            self.scope_host = _netloc(url)
            self._discover(url, "redirect" if previous else "start", previous)["depth"] = 0
            if not self._may_fetch(url):
                self._skipped[url] = "robots"
                self._note(f"robots.txt does not allow this crawler to fetch {url}, so the crawl had no start page.")
                break
            if self._limit_hit():
                break
            record = self._fetch_page(url)
            step = {"url": url, "status": record["status"]}
            if record["redirect_to"]:
                step["location"] = record["redirect_to"]
            if record["error"]:
                step["error"] = record["error"]
            self.start_chain.append(step)
            target = record["redirect_to"]
            if target is None or target in self.pages or len(self.start_chain) > MAX_REDIRECT_HOPS:
                if target:
                    self._note("The start URL redirects in a loop." if target in self.pages
                               else f"The start URL redirects more than {MAX_REDIRECT_HOPS} times.")
                self._harvest(record)
                break
            previous, url = url, target
        robots = self.robots_for(url)[0]
        if robots["state"] == "unreachable" and not self.settings["ignore_robots"]:
            self._stopped_by_robots = True
            self._note(f"robots.txt could not be read ({robots['error'] or robots['status']}), so only the start URL "
                       "was fetched. A search engine would stop crawling too.")
        answered = not self.start_chain or self.start_chain[-1]["status"] > 0
        return answered and not self._stopped_by_robots

    def _drain(self) -> None:
        """Fetch queued URLs in order until none are left or the page limit is reached."""
        while self._queue and not self._limit_hit():
            url = self._queue.popleft()
            if url in self.pages:
                continue
            reason = self._refusal(url)
            if reason:
                self._skipped[url] = reason
                continue
            self._harvest(self._fetch_page(url))

    def _crawl_unlinked(self) -> None:
        """Fetch what the links did not reach: sitemap URLs, then canonical, hreflang and refresh targets."""
        waiting = [(entry["url"], "sitemap", None) for entry in self._sitemaps["urls"] if entry["url"]]
        while waiting or self._hints:
            waiting += self._hints
            self._hints = []
            for url, how, page in waiting:
                if self.in_scope(url):
                    self._discover(url, how, page)
                    if self._skipped.get(url) in (None, "nofollow"):
                        self._enqueue(url, None)
            waiting = []
            self._drain()

    def _fetch_page(self, url: str) -> dict:
        """Fetch one page and store its record."""
        robots = self.verdicts(url)
        if robots["crawler"] is None:
            self._tried_unreachable.add(_origin(url))
        response = self._request(url)
        self._answers[url] = replace(response, body=b"")
        self._path_counts[url.split("?")[0]] += 1

        body_start = response.body[:1000].decode("utf-8", "replace").lstrip("\ufeff")
        is_html = response.content_type in HTML_TYPES or (
            not response.content_type and bool(HTML_START_RE.match(body_start)))
        page = charset = charset_source = None
        if is_html:
            text, charset, charset_source = decode_html(response.body, response.headers.get("content-type", ""))
            if 200 <= response.status < 300 and not response.error:
                page = extract_page(text, url, self.in_scope, self.settings["keep_text"])
                page["html_bytes"] = len(response.body)
        size = len(response.body)
        if response.truncated and not response.content_encoding and response.wire_bytes:
            size = response.wire_bytes      # the full size, when the server gave it
        canonical, hreflang = parse_link_header(response.headers.get("link", ""), url)
        entry = self._found[url]
        record = {
            "url": url,
            "depth": entry["depth"],
            "found_in": entry["found_in"],
            "first_referrer": entry["first_referrer"],
            "status": response.status,
            "reason": response.reason,
            "error": response.error,
            "redirect_to": redirect_target(response),
            "location_raw": response.headers.get("location"),
            "content_type": response.content_type,
            "charset": charset,
            "charset_source": charset_source,
            "is_html": is_html,
            "bytes": size,
            "wire_bytes": response.wire_bytes,
            "content_encoding": response.content_encoding,
            "truncated": response.truncated,
            "ttfb_ms": response.ttfb_ms,
            "elapsed_ms": response.elapsed_ms,
            "headers": {name: True if name in PRESENCE_ONLY_HEADERS else response.headers[name]
                        for name in KEPT_HEADERS if name in response.headers},
            "x_robots": parse_x_robots(response.headers.get("x-robots-tag", "")),
            "header_canonical": canonical,
            "header_hreflang": hreflang,
            "robots": robots,
            "in_sitemap": False,            # settled in _result, when every sitemap has been read
            "page": page,
        }
        self.pages[url] = record
        if len(self.pages) % PROGRESS_EVERY == 0:
            self._log(f"  {len(self.pages)} pages fetched, {len(self._queue)} waiting")
        return record

    def _harvest(self, record: dict) -> None:
        """Collect the redirect target, links, assets and hints from a fetched page."""
        url, target, page = record["url"], record["redirect_to"], record["page"]
        if target and self.in_scope(target):
            self._discover(target, "redirect", url)
            self._enqueue(target, record["depth"], first=True)
        hints = [(record["header_canonical"], "canonical")]
        hints += [(alternate["url"], "hreflang") for alternate in record["header_hreflang"]]
        if page:
            hints += [(canonical["url"], "canonical") for canonical in page["canonicals"]]
            hints += [(alternate["url"], "hreflang") for alternate in page["hreflang"]]
            hints.append(((page["meta_refresh"] or {}).get("url"), "meta_refresh"))
            self._harvest_links(record)
            self._harvest_assets(url, page)
        self._hints += [(hint, how, url) for hint, how in hints if hint and hint != url]

    def _harvest_links(self, record: dict) -> None:
        url, page = record["url"], record["page"]
        directives = page["meta_robots"]["robots"] + record["x_robots"]["*"]
        page_nofollow = "nofollow" in directives or "none" in directives
        depth = None if record["depth"] is None else record["depth"] + 1
        for target in dict.fromkeys(link["url"] for link in page["links"] if not link["internal"]):
            self._count_use(self._external, target, url, {"host": _netloc(target)})
        for link in page["links"]:
            if not link["internal"]:
                continue
            target = link["url"]
            self._discover(target, "link", url)
            if self.settings["follow_nofollow"] or not (page_nofollow or "nofollow" in link["rel"]):
                self._enqueue(target, depth)
            elif target not in self.pages and not self._found[target].get("queued"):
                self._skipped.setdefault(target, "nofollow")

    def _harvest_assets(self, url: str, page: dict) -> None:
        kinds = [(image["url"], "image") for image in page["images"] if image["url"]]
        kinds += [(script, "script") for script in page["scripts"]["urls"]]
        kinds += [(sheet, "stylesheet") for sheet in page["stylesheets"]]
        counted = set()
        for asset, kind in kinds:
            if asset not in counted and self.in_scope(asset):
                counted.add(asset)
                self._count_use(self._assets, asset, url, {"kind": kind})

    @staticmethod
    def _count_use(table: dict, target: str, page: str, facts: dict) -> None:
        entry = table.setdefault(target, {**facts, "pages": 0, "examples": []})
        entry["pages"] += 1
        if len(entry["examples"]) < MAX_EXAMPLES:
            entry["examples"].append(page)

    # -- extra fetches ---------------------------------------------------------

    def _site_root(self) -> str:
        """Scheme and host of the page the start URL led to."""
        return _origin(self.start_chain[-1]["url"] if self.start_chain else self.start_url)

    def _read_sitemaps(self) -> None:
        """Read the sitemaps named in robots.txt, or /sitemap.xml, and the files one index lists."""
        record, robots = self.robots_for(self._site_root())
        waiting = deque((raw, normalize_url(raw, record["final_url"]), "robots.txt") for raw in robots.sitemaps)
        if not waiting:
            default = self._site_root() + "/sitemap.xml"
            waiting.append((default, default, "default location"))
        done = set()
        while waiting:
            raw, url, listed_in = waiting.popleft()
            if (url or raw) in done:
                continue
            if len(done) == MAX_SITEMAP_FILES:
                self._note(f"Only the first {MAX_SITEMAP_FILES} sitemap files were read.")
                break
            done.add(url or raw)
            file, entries = self._read_sitemap(raw, url, listed_in)
            self._sitemaps["files"].append(file)
            if file["type"] == "index":
                if listed_in in ("robots.txt", "default location"):
                    waiting.extend((e["loc"], e["url"], url) for e in entries)
                else:
                    file["error"] = "an index listed inside another index, so it was not followed"
                continue
            self._sitemaps["total_urls"] += file["url_count"]
            room = MAX_SITEMAP_URLS_KEPT - len(self._sitemaps["urls"])
            self._sitemaps["urls"] += entries[:room]
        self._sitemaps["kept_urls"] = len(self._sitemaps["urls"])

    def _read_sitemap(self, raw: str, url: str | None, listed_in: str) -> tuple[dict, list[dict]]:
        """(facts about one sitemap file, its entries)."""
        file = {"url": url or raw, "final_url": url, "status": None, "type": "error", "url_count": 0, "size_bytes": 0,
                "gzipped": False, "error": None, "listed_in": listed_in, "has_lastmod": 0, "has_hreflang": 0,
                "non_absolute": 0}
        if url is None:
            file["error"] = "not an absolute URL"
            return file, []
        chain = self._follow(url, MAX_REDIRECT_HOPS, max_bytes=MAX_SITEMAP_BYTES)
        response = chain.response
        file["final_url"] = chain.url
        file["status"] = response.status if response else None
        if chain.problem or response.error:
            file["error"] = chain.problem or response.error
            return file, []
        if not 200 <= response.status < 300:
            if 400 <= response.status < 500 and response.status != 429:
                file["type"] = "not_found"
            file["error"] = f"status {response.status}"
            return file, []
        facts = parse_sitemap(response.body, url)
        entries = facts.pop("entries")
        file.update(facts)
        file["gzipped"] = file["gzipped"] or response.content_encoding == "gzip"
        if response.truncated:
            file["type"] = "error"
            file["error"] = f"larger than {MAX_SITEMAP_BYTES:,} bytes uncompressed"
        return file, entries

    def _probe_missing_page(self) -> None:
        """Ask for a page that cannot exist, to see how the site answers."""
        name = "".join(self._rng.choice(string.ascii_lowercase) for _ in range(16))
        url = f"{self._site_root()}/{name}-not-a-page"
        chain = self._follow(url, MAX_REDIRECT_HOPS)
        response = chain.response
        words = None
        if response is not None and response.content_type in HTML_TYPES and not response.error:
            text = decode_html(response.body, response.headers.get("content-type", ""))[0]
            words = extract_page(text, chain.url)["word_count"]
        final_status = response.status if response else None
        self._probe = {
            "url": url,
            "status": chain.hops[0]["status"] if chain.hops else final_status,
            "final_url": chain.url,
            "final_status": final_status,
            "word_count": words,
            "error": chain.problem or (response.error if response else None),
        }

    def _check_host_variants(self) -> None:
        """See where http and https, with and without www, end up."""
        host = self.scope_host
        reason = None
        if urlsplit("//" + host).port:
            reason = "it has a port"
        elif host.startswith("[") or re.fullmatch(r"[\d.]+", host):
            reason = "it is an IP address"
        elif "." not in host:
            reason = "it is a local name"
        if reason:
            hosts = [host]
            self._note(f"The www version of {host} was not checked, because {reason}.")
        else:
            bare = host[4:] if host.startswith("www.") else host
            hosts = [bare, "www." + bare]
        for name in hosts:
            for scheme in ("http", "https"):
                url = f"{scheme}://{name}/"
                chain = self._follow(url, MAX_REDIRECT_HOPS, reuse=True)
                response = chain.response
                self._variants.append({
                    "url": url,
                    "hops": chain.hops,
                    "final_url": chain.url,
                    "final_status": response.status if response else None,
                    "error": chain.problem or (response.error if response else None),
                    "hop_count": len(chain.hops),
                })

    def _check_assets(self) -> None:
        left = self.settings["max_assets"]
        for url, asset in sorted(self._assets.items(), key=lambda item: -item[1]["pages"]):
            if left <= 0:
                break
            if len(url) > MAX_URL_LENGTH or not self._may_fetch(url):
                continue
            left -= 1
            response = self._request_head(url)
            size = _to_int(response.headers.get("content-length"))
            asset.update(status=response.status, error=response.error, checked=True,
                         content_type=response.content_type, content_encoding=response.content_encoding,
                         bytes=response.wire_bytes if size is None else size,
                         cache_control=response.headers.get("cache-control", ""))

    def _check_external(self) -> None:
        """Ask external link targets for their status. Their own robots.txt is always obeyed."""
        left = self.settings["check_external"]
        for url, target in sorted(self._external.items(), key=lambda item: -item[1]["pages"]):
            if left <= 0:
                break
            if len(url) > MAX_URL_LENGTH or not self._may_fetch(url, own_site=False):
                continue
            left -= 1
            response = self._request_head(url)
            target.update(status=response.status, error=response.error, checked=True,
                          location=redirect_target(response))

    # -- result ----------------------------------------------------------------

    def _settle_leftovers(self, interrupted: bool) -> int:
        """Give every URL that was found but not fetched a reason. Returns how many were still waiting."""
        for entry in self._sitemaps["urls"]:        # met in a sitemap, but the crawl stopped before their turn
            if entry["url"] and self.in_scope(entry["url"]):
                self._discover(entry["url"], "sitemap", None)
        for url, how, page in self._hints:
            if self.in_scope(url):
                self._discover(url, how, page)
        waiting = 0
        for url in self._found:
            if url in self.pages or url in self._skipped:
                continue
            reason = self._refusal(url, load_robots=False)
            if reason is None:
                waiting += 1
                reason = "interrupted" if interrupted else "limit"
            self._skipped[url] = reason
        return waiting

    def _result(self, started: datetime, interrupted: bool) -> dict:
        waiting = self._settle_leftovers(interrupted)
        listed = {entry["url"] for entry in self._sitemaps["urls"]}
        pages = list(self.pages.values())
        for record in pages:
            record["in_sitemap"] = record["url"] in listed
        not_fetched = [{"url": url, "reason": reason, "first_referrer": self._found[url]["first_referrer"],
                        "googlebot_allowed": self.verdicts(url, load=False)["googlebot"]}
                       for url, reason in self._skipped.items()]
        asset_blanks = {"kind": None, "status": None, "error": None, "content_type": None, "bytes": None,
                        "content_encoding": None, "cache_control": None}
        assets = []
        for url, asset in self._assets.items():
            verdict = self.verdicts(url, load=False)
            assets.append({"url": url, **asset_blanks, "checked": False, **asset,
                           "robots": {"crawler": verdict["crawler"], "googlebot": verdict["googlebot"]}})
        external = [{"url": url, "status": None, "error": None, "location": None, "checked": False, **target}
                    for url, target in self._external.items()]
        own_origin = self._site_root()
        finished = self._now()

        def status_in(low: int, high: int) -> int:
            return sum(low <= record["status"] <= high for record in pages)

        return {
            "meta": {
                "tool": TOOL,
                "version": VERSION,
                "start_url": self.start_url,
                "scope_host": self.scope_host,
                "include_subdomains": self.settings["include_subdomains"],
                "user_agent": self.settings["user_agent"],
                "started_at": started.isoformat(),
                "finished_at": finished.isoformat(),
                "seconds": round((finished - started).total_seconds(), 1),
                "settings": dict(self.settings),
                "counts": {
                    "fetched": len(pages),
                    "html_200": sum(r["is_html"] and r["status"] == 200 for r in pages),
                    "redirects": status_in(300, 399),
                    "client_errors": status_in(400, 499),
                    "server_errors": status_in(500, 599),
                    "network_errors": status_in(0, 0),
                    "non_html": sum(200 <= r["status"] < 300 and not r["is_html"] for r in pages),
                    "not_fetched": len(not_fetched),
                    "sitemap_urls": self._sitemaps["total_urls"],
                    "assets": len(assets),
                    "external_targets": len(external),
                },
                "limit_reached": waiting > 0 and not interrupted,
                "queued_when_stopped": waiting,
                "robots_ignored": self.settings["ignore_robots"],
                "interrupted": interrupted,
                "notes": self.notes,
            },
            "start_chain": self.start_chain,
            "robots": self._robots[own_origin][0] if own_origin in self._robots else None,
            "robots_other_hosts": [record for origin, (record, _) in self._robots.items() if origin != own_origin],
            "host_variants": self._variants,
            "missing_page_probe": self._probe,
            "sitemaps": self._sitemaps,
            "pages": pages,
            "not_fetched": not_fetched,
            "assets": assets,
            "external": external,
        }


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def check_out_dir(out_dir: str, force: bool = False) -> None:
    """Refuse a folder that already holds a finished crawl, unless `force`."""
    if os.path.exists(out_dir) and not os.path.isdir(out_dir):
        raise InputProblem(f"{out_dir} is a file, not a folder.")
    if not force and os.path.exists(os.path.join(out_dir, CRAWL_FILE)):
        raise InputProblem(f"{out_dir} already holds {CRAWL_FILE}. Choose another folder, "
                           "or pass --force to replace it.")


def _save_csv(path: str, columns: list[str], rows) -> None:
    with open(path, "w", encoding="utf-8", errors="replace", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({c: str(v).lower() if isinstance(v, bool) else v for c, v in row.items()})


def _join_directives(by_agent: dict, everyone: str) -> str:
    """{"robots": ["noindex"], "googlebot": ["nosnippet"]} becomes "noindex; googlebot: nosnippet"."""
    return "; ".join(("" if agent == everyone else f"{agent}: ") + ", ".join(directives)
                     for agent, directives in by_agent.items() if directives)


def _page_rows(result: dict):
    linking: dict[str, set] = {}
    for record in result["pages"]:
        for link in (record["page"] or {}).get("links", []):
            if link["url"] != record["url"]:
                linking.setdefault(link["url"], set()).add(record["url"])
    for record in result["pages"]:
        row = {c: record.get(c) for c in ("url", "status", "redirect_to", "depth", "content_type", "bytes", "ttfb_ms",
                                          "in_sitemap", "error")}
        row["googlebot_allowed"] = record["robots"]["googlebot"]
        row["x_robots"] = _join_directives(record["x_robots"], "*")
        row["inlinks"] = len(linking.get(record["url"], ()))
        row["canonical"] = record["header_canonical"]
        page = record["page"]
        if page:
            article = page["article"]
            row.update({
                "title": page["title"], "title_count": len(page["titles"]),
                "meta_description": page["meta_description"],
                "h1": page["h1"][0] if page["h1"] else None, "h1_count": len(page["h1"]),
                "word_count": page["word_count"], "main_word_count": page["main"]["word_count"],
                "published_date": article["published_date"], "modified_date": article["modified_date"],
                "author": article["author"],
                "meta_robots": _join_directives(page["meta_robots"], "robots"),
            })
            if page["canonicals"]:
                row["canonical"] = page["canonicals"][0]["url"] or page["canonicals"][0]["href_raw"]
        yield row


def write_outputs(result: dict, out_dir: str, force: bool = False) -> list[str]:
    """Write the JSON and the three CSV files. Returns their paths."""
    check_out_dir(out_dir, force)
    statuses = {target["url"]: target["status"] for target in result["external"] if target["checked"]}
    statuses.update((record["url"], record["status"]) for record in result["pages"])
    links = ({"source": record["url"], "target": link["url"], "anchor_text": link["text"],
              "rel": " ".join(link["rel"]), "internal": link["internal"],
              "in_main": link["in_main"], "target_status": statuses.get(link["url"])}
             for record in result["pages"] for link in (record["page"] or {}).get("links", []))
    entries = ({"loc": entry["loc"], "lastmod": entry["lastmod"], "sitemap": entry["sitemap"],
                "fetched_status": statuses.get(entry["url"])} for entry in result["sitemaps"]["urls"])
    paths = [os.path.join(out_dir, name) for name in (CRAWL_FILE, "pages.csv", "links.csv", "sitemap-urls.csv")]
    try:
        os.makedirs(out_dir, exist_ok=True)
        with open(paths[0], "w", encoding="utf-8", errors="replace") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
            f.write("\n")
        _save_csv(paths[1], PAGE_COLUMNS, _page_rows(result))
        _save_csv(paths[2], LINK_COLUMNS, links)
        _save_csv(paths[3], SITEMAP_COLUMNS, entries)
    except OSError as e:
        raise InputProblem(f"Could not write to {out_dir}: {e.strerror}.") from None
    return paths


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def _number(kind, minimum):
    """An argparse type: a finite number no smaller than `minimum`."""
    def convert(text: str):
        value = kind(text)
        if not math.isfinite(value) or value < minimum:
            raise argparse.ArgumentTypeError(f"must be {minimum} or more")
        return value
    convert.__name__ = "number"
    return convert


def add_crawl_arguments(parser: argparse.ArgumentParser) -> None:
    """Add every crawl option, so that other scripts do not repeat the list."""
    default = DEFAULT_SETTINGS
    parser.add_argument("--url", required=True, help="where to start; https:// is added if there is no scheme")
    parser.add_argument("--out", required=True, help="folder for the output files")
    parser.add_argument("--max-pages", type=_number(int, 1), default=default["max_pages"],
                        help="most page URLs to fetch, redirects and errors included (default %(default)s)")
    parser.add_argument("--max-depth", type=_number(int, 0), default=None,
                        help="most link clicks from the start URL (default: no limit)")
    parser.add_argument("--delay", type=_number(float, 0), default=default["delay"],
                        help="seconds between requests (default %(default)s); a longer crawl-delay in robots.txt wins")
    parser.add_argument("--timeout", type=_number(float, 0.1), default=default["timeout"],
                        help="seconds to wait for an answer (default %(default)s)")
    parser.add_argument("--max-urls-per-path", type=_number(int, 1), default=default["max_urls_per_path"],
                        help="most URLs that differ only in the query string (default %(default)s)")
    parser.add_argument("--include", action="append", default=[], metavar="REGEX",
                        help="fetch only URLs that match; can be repeated")
    parser.add_argument("--exclude", action="append", default=[], metavar="REGEX",
                        help="do not fetch URLs that match; can be repeated")
    parser.add_argument("--include-subdomains", action="store_true", help="treat subdomains as part of the site")
    parser.add_argument("--follow-nofollow", action="store_true", help="also follow links marked nofollow")
    parser.add_argument("--ignore-robots", action="store_true",
                        help="fetch pages that robots.txt blocks, and ignore its crawl-delay; "
                             "use only on a site you own or have permission to test")
    parser.add_argument("--user-agent", default=default["user_agent"],
                        help="User-Agent header; its first word is matched against robots.txt")
    parser.add_argument("--no-assets", dest="assets", action="store_false",
                        help="do not check images, scripts and stylesheets")
    parser.add_argument("--max-assets", type=_number(int, 0), default=default["max_assets"],
                        help="most images, scripts and stylesheets to check (default %(default)s)")
    parser.add_argument("--check-external", type=_number(int, 0), default=0, metavar="N",
                        help="check the status of up to N external link targets (default: none)")
    parser.add_argument("--no-host-variants", dest="host_variants", action="store_false",
                        help="do not check http, https, www and non-www")
    parser.add_argument("--no-probe", dest="probe", action="store_false",
                        help="do not ask for a page that cannot exist")
    parser.add_argument("--keep-text", action="store_true", help="store the words of each page's main content")
    parser.add_argument("--force", action="store_true", help="replace an earlier crawl in the output folder")


def start_url_from(text: str) -> str:
    """The URL the user typed, with https:// added when there is no scheme."""
    text = text.strip()
    url = normalize_url(text if "://" in text else "https://" + text)
    if url is None:
        raise InputProblem(f"Not a web address: {text}. Give one that starts with http:// or https://.")
    return url


def _print_summary(result: dict, paths: list[str]) -> None:
    meta, robots, counts = result["meta"], result["robots"], result["meta"]["counts"]
    print(f"Fetched {counts['fetched']} URLs in {meta['seconds']:g} seconds: {counts['html_200']} HTML pages, "
          f"{counts['redirects']} redirects, {counts['client_errors']} client errors (4xx), "
          f"{counts['server_errors']} server errors (5xx), {counts['network_errors']} network errors, "
          f"{counts['non_html']} other files.")
    print(f"Found but not fetched: {counts['not_fetched']}.")
    print(f"robots.txt: {robots['state'] if robots else 'not read'}. Sitemap URLs: {counts['sitemap_urls']}.")
    if meta["limit_reached"]:
        print(f"Page limit reached with {meta['queued_when_stopped']} URLs still waiting. "
              "Raise --max-pages to fetch them.")
    else:
        print("Page limit not reached.")
    for note in meta["notes"]:
        print(f"Note: {note}")
    print("Saved: " + ", ".join(paths))


def crawl_from_args(args: argparse.Namespace, fetch=http_fetch, sleep=time.sleep) -> dict:
    """Crawl with the options from add_crawl_arguments, write the files and print a summary."""
    check_out_dir(args.out, args.force)
    settings = {name: getattr(args, name) for name in DEFAULT_SETTINGS}
    crawler = Crawler(start_url_from(args.url), fetch=fetch, sleep=sleep, log=print, **settings)
    minutes = args.max_pages * args.delay / 60
    # Flushed, so that an error on stderr comes after it.
    print(f"Crawling {crawler.scope_host}: up to {args.max_pages} pages, {args.delay:g} seconds between requests. "
          f"The waiting alone takes at most about {minutes:.1f} minutes for the pages.", flush=True)
    result = crawler.run()
    last = result["start_chain"][-1] if result["start_chain"] else {}
    if last.get("status") == 0:
        raise InputProblem(f"Could not reach {last['url']}: {last.get('error')}. Nothing was written.")
    _print_summary(result, write_outputs(result, args.out, args.force))
    return result


def _robots_command(url: str, agent: str, fetch) -> None:
    """Print whether robots.txt lets `agent` fetch `url`, and which rule decides."""
    url = start_url_from(url)
    record, robots = Crawler(url, fetch=fetch).robots_for(url)
    if record["status"] == 0:
        raise InputProblem(f"Could not reach {record['final_url']}: {record['error']}.")
    print(f"{record['url']}: status {record['status']}, {record['state']}")
    if record["state"] == "unreachable":
        print("The rules could not be read. Google stops crawling a site while its robots.txt answers this way.")
        return
    verdict = robots.matching_rule(url, agent)
    print(f"{agent} {'may' if verdict['allowed'] else 'may not'} fetch {url}")
    print(f"Rule: {verdict['rule'] or 'none matches'}")
    print(f"Group: {verdict['group'] or 'none applies'}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Crawl one website politely and save what was seen.")
    commands = parser.add_subparsers(dest="command", required=True)
    add_crawl_arguments(commands.add_parser("crawl", help="crawl a site and write the files"))
    robots = commands.add_parser("robots", help="check one URL against the site's robots.txt")
    robots.add_argument("--url", required=True, help="the URL to check")
    robots.add_argument("--agent", default="googlebot", help="crawler name to check for (default %(default)s)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "crawl":
            crawl_from_args(args, fetch=http_fetch)
        else:
            _robots_command(args.url, args.agent, http_fetch)
    except InputProblem as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
