#!/usr/bin/env python3
"""Podcast shortlist: find shows for a guest, read their latest episodes, and check the agent's choices against the stored text.

The agent decides between the steps.

  1. collect   Find shows through the Podcast Index API and read the feeds the user gives
                          -> 01_shows.json, shows/, 02_found.md, 03_shortlist.json, since-last.csv (--previous)
  2. routes    Read the own site of the shows that the agent kept
     look      Store what a browser or a person saw of a show's page
  3. finalize  Check the filled 03_shortlist.json and write the sheets
                          -> shortlist.csv, shows.csv, guests.csv, episodes.csv, routes.csv, changes.csv (--previous),
                             04_shortlist.json, 04_shortlist.md

Usage:
    python3 podcast_shortlist.py collect --out podcast-out --subject "pricing for small software firms" --term pricing --term "software business"
    python3 podcast_shortlist.py routes --out podcast-out
    python3 podcast_shortlist.py look --out podcast-out --show s01 --label guest --file seen.txt --seen-in browser
    python3 podcast_shortlist.py finalize --out podcast-out

The script never decides whether a show fits, gives no score, builds no address and estimates no audience. It counts, and it refuses
a row that the stored text does not hold.

It sends GET requests only, one at a time, with no cookies. robots.txt is always obeyed. `look` and `finalize` send no request.

Standard library only. Python 3.8+. A free Podcast Index key and secret are needed for --term, --title and --peer, not for feeds.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from statistics import median
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import podcastindex  # noqa: E402
import sitecrawl  # noqa: E402
from sitecrawl import InputProblem, collapse, normalize_url  # noqa: E402

TOOL = "outreach-podcast-shortlist"
VERSION = "1.0"

# Asking the API. The terms bar bulk pulls and publish no number, so every number here is this tool's choice.
MAX_TERMS, MAX_TITLES, MAX_PEERS, MAX_ME, MAX_WORDS = 8, 20, 5, 3, 20
PER_SEARCH = 20                     # feeds asked for with one term
PER_TITLE = 5                       # feeds asked for with one title
PER_PERSON = 40                     # episodes asked for with one name
DEFAULT_SHOWS, MAX_SHOWS = 30, 50   # shows read in one run, the user's own feeds included
DEFAULT_EPISODES, MAX_EPISODES = 20, 50     # latest episodes read of one show
MAX_FEEDS = 40                      # feed addresses and saved feed files in one run

# Reading somebody else's host. These limits protect their server. Make them stricter freely, and do not loosen them.
TOKEN = "podcast-shortlist"         # the name matched against robots.txt groups
USER_AGENT = "podcast-shortlist/1.0 (open-source reader of public podcast feeds and show pages; a few pages a site; obeys robots.txt)"
DELAY = 2.0                         # seconds between two requests to one host; this tool's choice
MIN_DELAY = 1.0                     # --delay cannot go below this; this tool's choice
MAX_ASKED_DELAY = 30.0              # a host whose robots.txt asks for more seconds is not read; this tool's choice
MAX_HOPS = 5                        # redirects followed. RFC 9309 asks for at least five for robots.txt; for the rest this tool's choice
MAX_SITE_PAGES = 3                  # pages of one show's site; this tool's choice

# What is kept of a text. All of these are this tool's choice.
MAX_FEED_BYTES = 8 * 1024 * 1024    # read of one feed
MAX_EPISODE_CHARS = 8000            # characters kept of one episode's text, and of a show's description
MAX_LOOK_CHARS = 60_000             # characters kept of a site page or a look
LINE_CHARS = 300                    # characters shown of a route line or an audience line
THIN_WORDS = 50                     # fewer words in the body is a sign that a script draws the page

# Activity. No page read says what an active podcast is, so every number here is this tool's choice.
RECENT_DAYS = 90                    # "in the last 90 days": 0 to 90 days before today
ACTIVE_DAYS = 60                    # latest episode at most this old: active
SILENT_DAYS = 180                   # latest episode older than this: silent. Between the two: slow
RHYTHM_EPISODES = 12                # latest full episodes whose gaps are measured
MIN_GAPS = 3                        # with fewer gaps no rhythm is given
LATE_FACTOR, LATE_MIN_DAYS = 3, 14  # late: more than 3 times the median gap, and more than 14 days, since the latest episode
RHYTHMS = ((1.5, "daily"), (4.5, "several a week"), (10.5, "weekly"), (21, "every two weeks"), (45, "monthly"))     # median gap up to, in days
SLOWEST = "less than monthly"

# The shortlist. All of these are this tool's choice.
MAX_PITCH = 15                      # shows with the decision pitch
MAX_ANGLE_CHARS = 300               # characters of an angle
ROUTE_NEAR_LINES = 2                # an address stands on the line of the words or on one of the next two
INDEX_OLD_DAYS = 14                 # the index's last good pull of a feed is older: a caution
STALE_ROUTE_DAYS = 365              # the newest episode with a pitch line is older: a caution
REPEAT_SHARE, REPEAT_MIN = 0.5, 3   # a name in the titles of more than half of the episodes, and of at least 3, is no guest sign
NAMES_SHOWN = 12                    # names listed in one caution

SHOWS_FILE, FOUND_MD, LIST_FILE = "01_shows.json", "02_found.md", "03_shortlist.json"
RESULT_FILE, RESULT_MD = "04_shortlist.json", "04_shortlist.md"
SHORTLIST_CSV, SHOWS_CSV, GUESTS_CSV, EPISODES_CSV, ROUTES_CSV = "shortlist.csv", "shows.csv", "guests.csv", "episodes.csv", "routes.csv"
SINCE_CSV, CHANGES_CSV = "since-last.csv", "changes.csv"
SHOWS_DIR, PAGES_DIR = "shows", "pages"
MADE_BY_TOOL = (SHOWS_FILE, FOUND_MD, RESULT_FILE, RESULT_MD, SHORTLIST_CSV, SHOWS_CSV, GUESTS_CSV, EPISODES_CSV, ROUTES_CSV, SINCE_CSV, CHANGES_CSV)

# The states of a feed or a site.
READ, NEEDS_SCRIPT, CLOSED, REFUSED = "read", "read, text needs a script", "closed by robots.txt", "refused"
NOT_READ, ERROR, ANOTHER_HOST, NOT_A_PAGE = "not read", "error", "another host", "not a web page"
NOT_RSS, NO_SITE = "not an RSS feed", "no site in the feed"
FOUND_ONLY, LEFT_OUT, DEAD = "found, not read", "left out by language", "dead in the index"
PERSON_MAY_LOOK = "No tool opens it, the agent's browser included. A person may open it and save what they see: "
NEXT_STEP = {
    NEEDS_SCRIPT: "The agent may open it once in a browser and store what it saw: look --seen-in browser.",
    CLOSED: PERSON_MAY_LOOK + "look --seen-in owner for a page, --feed-file for a feed.",
    NOT_READ: "Give another address, or leave it.",
}
NEXT_STEP[REFUSED] = NEXT_STEP[CLOSED]
for _state in (ERROR, ANOTHER_HOST, NOT_A_PAGE, NOT_RSS, NO_SITE):
    NEXT_STEP[_state] = NEXT_STEP[NOT_READ]

STATUSES = ("active", "slow", "silent", "no dates", "ended")        # in the order for reading
DECISIONS = ("pitch", "later", "drop")
DROP_REASONS = ("not the subject", "no guests", "not active", "ended", "says no to pitches", "wrong language", "already a guest", "own show", "other")
TAKES = ("yes", "sometimes", "no", "cannot tell")
GUEST_ROUTE, GENERAL, SAYS_NO, NONE_FOUND = "guest route", "general contact", "says no", "none found"
ROUTE_KINDS = (GUEST_ROUTE, GENERAL, SAYS_NO, NONE_FOUND)
SEEN_IN = ("browser", "owner")

FIGURE_COLUMNS = ["status", "latest_episode", "days_since", "episodes_in_last_90_days", "median_gap_days", "rhythm", "late_for_own_rhythm",
                  "guest_sign_episodes", "full_episodes_read"]
SHORTLIST_COLUMNS = ["order", "show", "title", "decision"] + FIGURE_COLUMNS + [
    "takes_guests", "guests_named", "subject_episodes", "route_kind", "route_words", "route_address", "route_place", "route_seen", "host", "fit", "angle",
    "audience_words", "language", "site", "feed", "found_by", "check_first"]
SHOWS_COLUMNS = ["show", "title", "decision", "reason", "skip", "state"] + FIGURE_COLUMNS + [
    "guest_signs_by_tag", "guest_signs_by_title", "guest_signs_by_words", "subject_episodes", "ended_by", "language", "site", "feed", "found_by"]
GUEST_COLUMNS = ["show", "title", "guest", "episode", "episode_title", "date", "signs"]
EPISODE_COLUMNS = ["show", "episode", "date", "type", "title", "duration", "signs", "candidate_names", "subject_words", "people_tagged"]
ROUTE_COLUMNS = ["show", "title", "cue", "line", "addresses", "where", "newest_date", "episodes", "used"]
SINCE_COLUMNS = ["show", "title", "change", "new_episodes", "before", "now", "note"]
CHANGE_COLUMNS = ["show", "title", "change", "before", "now"]


# ---------------------------------------------------------------------------
# Files and small helpers
# ---------------------------------------------------------------------------

def load_json(path: str, hint: str):
    """Read a JSON file, or stop with a reason and what to do about it."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except OSError as e:
        raise InputProblem(f"Cannot read {path}: {e.strerror}. {hint}") from None
    except (ValueError, RecursionError) as e:
        raise InputProblem(f"{path} is not valid JSON: {e}. {hint}") from None


def load_shows(folder: str) -> dict:
    data = load_json(os.path.join(folder, SHOWS_FILE), "Run collect first, with this folder as --out.")
    if not isinstance(data, dict) or data.get("tool") != TOOL or not isinstance(data.get("shows"), list):
        raise InputProblem(f"{os.path.join(folder, SHOWS_FILE)} was not written by this tool's collect step.")
    return data


def load_list(folder: str) -> dict:
    path = os.path.join(folder, LIST_FILE)
    data = load_json(path, "Correct the file, or run collect again in a new folder.")
    if not isinstance(data, dict) or not isinstance(data.get("shows"), list):
        raise InputProblem(f"{path} has no list `shows`. Correct the file, or run collect again in a new folder.")
    return data


def save_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", errors="replace", newline="\n") as f:
        f.write(text)


def save_json(path: str, data) -> None:
    save_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return num(value)
    if isinstance(value, list):
        value = "; ".join(map(str, value))
    # A text from a feed must not run as a formula in the user's spreadsheet.
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") else value


def save_csv(path: str, rows, columns: list[str]) -> None:
    """UTF-8 with the mark that makes Excel read accents correctly."""
    with open(path, "w", encoding="utf-8-sig", errors="replace", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows([_cell(row.get(column)) for column in columns] for row in rows)


def day(text: str | None, default: date, option: str = "--today") -> str:
    if text and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise InputProblem(f"{option} {text} is not a date. Write it as 2026-12-31.")
    try:
        return (date.fromisoformat(text) if text else default).isoformat()
    except ValueError:
        raise InputProblem(f"{option} {text} is not a date. Write it as 2026-12-31.") from None


def days_between(earlier: str, later: str) -> int:
    return (date.fromisoformat(later) - date.fromisoformat(earlier)).days


def many(n: int, one: str, more: str | None = None) -> str:
    """"1 page", "1,200 pages"."""
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def listed(names) -> str:
    """"a, b and c"."""
    names = [str(n) for n in names]
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def one_of(values) -> str:
    return " or ".join(f"`{v}`" for v in values)


def named(shows: list[dict]) -> str:
    """"s01 Title, s02 Title and 3 more"."""
    names = [f"{s['id']} {s['title']}" for s in shows]
    return listed(names) if len(names) <= NAMES_SHOWN else ", ".join(names[:NAMES_SHOWN]) + f" and {len(names) - NAMES_SHOWN} more"


def num(value) -> str:
    """A number without needless zeros: 7, 10.5."""
    if value is None:
        return ""
    return str(int(value)) if float(value) == int(value) else f"{value:.4f}".rstrip("0")


def md(text) -> str:
    """Text that cannot break a Markdown table or list."""
    return collapse(str("" if text is None else text)).replace("|", "\\|").replace("<", "&lt;")


def md_table(headers: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)] + ["| " + " | ".join(md(c) for c in row) + " |" for row in rows]


def cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rstrip() + "..."


def cut_lines(lines: list[str], limit: int) -> tuple[list[str], bool]:
    """The first `limit` characters of some lines, cut between two words. And whether something was cut."""
    room, kept = limit, []
    for line in lines:
        if len(line) > room:
            part = line[:room]
            part = part.rsplit(" ", 1)[0] if " " in part else part
            return kept + ([part.rstrip()] if part.strip() else []), True
        kept.append(line)
        room -= len(line) + 1
    return kept, False


def bare_host(url: str) -> str:
    host = urlsplit(url).netloc
    return host[4:] if host.startswith("www.") else host


def feed_key(url: str) -> str:
    """The form in which two feed addresses are compared: normalized, and http equals https."""
    return re.sub(r"^https?://", "", normalize_url(url) or "")


def unique(values) -> list:
    return list(dict.fromkeys(values))


def txt(value) -> str:
    """A field of a feed or an answer as one line of text."""
    return collapse(str(value)) if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ""


def whole(value) -> int | None:
    """A whole number from an answer or a tag, or None."""
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Text: one spelling for both sides, and where words stand
# ---------------------------------------------------------------------------

UNSEEN_SIGNS_RE = re.compile("[\u00ad\u200b\u200c\u200d\u2060\ufeff]")
SAME_SIGNS = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
                            "\u2014": "-", "\u2212": "-"})
EMAIL = r"[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"
LINK_SIGN_RE = re.compile(r"\s?<(?:https?://|mailto:)[^<>\s]*>", re.IGNORECASE)         # the address that the tool writes behind a link
ADDRESS_RE = re.compile(rf"(?<![A-Za-z0-9._%+'-])(?:mailto:)?({EMAIL})|((?:https?://|(?<![\w@.-])www\.)[^\s<>\"]+|(?<![\w@./-])[a-z0-9-]+(?:\.[a-z0-9-]+)+/[^\s<>\"]*)", re.IGNORECASE)


def plain(text: str) -> str:
    """White space as one space, and one spelling for curly quotes and the different dashes."""
    return collapse(UNSEEN_SIGNS_RE.sub("", text)).translate(SAME_SIGNS)


def key_of(text) -> str:
    """The form in which two names or titles are compared."""
    return plain(str(text)).casefold()


def without_links(text: str) -> str:
    """The text without the addresses that the tool wrote behind links."""
    return collapse(LINK_SIGN_RE.sub("", text))


def without_addresses(text: str) -> str:
    """The text without any address, so that a word inside an address is not counted."""
    return collapse(ADDRESS_RE.sub(" ", LINK_SIGN_RE.sub("", text)))


def addresses_in(text: str) -> list[str]:
    """Email and web addresses as they stand in a line."""
    return unique((m.group(1) or m.group(2)).rstrip(".,;:!?)]'*") for m in ADDRESS_RE.finditer(text))


def address_key(address: str) -> str:
    """One form for the same address: no mailto:, no scheme, no closing slash, no difference in case."""
    text = plain(address).strip("<>").casefold()
    if text.startswith("mailto:"):
        return text[7:].split("?")[0]
    return re.sub(r"^https?://", "", text).rstrip("/")


def phrase(words: str) -> str:
    """A pattern for whole words, without regard to how the white space is written."""
    text = plain(words)
    body = r"\s+".join(re.escape(part) for part in text.split())
    return (r"(?<!\w)" if text[:1].isalnum() else "") + body + (r"(?!\w)" if text[-1:].isalnum() else "")


def phrases(words) -> re.Pattern:
    """One pattern for a list of cues, the longest first."""
    return re.compile("|".join(phrase(w) for w in sorted(words, key=len, reverse=True)), re.IGNORECASE)


def holds(words: str, text: str) -> bool:
    """Whether a text holds these whole words. Case does not count."""
    return bool(plain(words)) and re.search(phrase(words), plain(text), re.IGNORECASE) is not None


class Passage:
    """Some lines of stored text, ready to be searched. Words that run over two lines are found too."""

    def __init__(self, lines: list[str]):
        self.lines = lines
        self.forms = [self._joined([plain(line) for line in lines]), self._joined([plain(without_links(line)) for line in lines])]

    @staticmethod
    def _joined(lines: list[str]) -> tuple[str, list[tuple[int, int]]]:
        """(all lines as one text, where each line starts in it)."""
        text, starts = "", []
        for number, line in enumerate(lines):
            if line:
                text += " " if text else ""
                starts.append((len(text), number))
                text += line
        return text, starts

    def find(self, words: str) -> list[tuple[int, int]]:
        """(first line, last line) of each place that holds the words."""
        if not plain(words):
            return []
        found = []
        # Without the tool's link addresses the words are looked for only when they name no such address themselves.
        for text, starts in self.forms if not LINK_SIGN_RE.search(words) else self.forms[:1]:
            for m in re.finditer(phrase(words), text, re.IGNORECASE):
                first = max(n for at, n in starts if at <= m.start())
                found.append((first, max(n for at, n in starts if at < m.end())))
        return unique(found)

    def near(self, place: tuple[int, int]) -> list[str]:
        """The lines of a place and the next lines, where an address counts as standing beside the words."""
        return self.lines[place[0]:place[1] + ROUTE_NEAR_LINES + 1]


def address_stands(address: str, lines: list[str]) -> bool:
    """Whether some lines hold this whole address."""
    key = address_key(address)
    if not key or " " in key:
        return False
    if any(key == address_key(a) for line in lines for a in addresses_in(line)):
        return True
    return "." in key and any(re.search(rf"(?<![\w@./-]){re.escape(key)}(?![\w@/-]|\.\w)", plain(line).casefold()) for line in lines)


# ---------------------------------------------------------------------------
# HTML as lines
# ---------------------------------------------------------------------------

LEFT_OUT_TAGS = sitecrawl.UNSEEN_TAGS | frozenset(["option", "datalist"])       # the choices of a closed list are not visible text
BLOCK_RE = re.compile(r"<\s*/?\s*(?:" + "|".join(sorted(sitecrawl.BLOCK_TAGS)) + r")\b", re.IGNORECASE)
RAW_ADDRESS_RE = re.compile(r"<(?=(?:https?://|mailto:|[^\s<>@]+@))", re.IGNORECASE)
GLUED_RE = re.compile(r"(<(?:https?://|mailto:)[^<>\s]*>)(?=\w)", re.IGNORECASE)     # a word directly behind a link address
NO_FIELD_TYPES = frozenset("hidden submit button image reset".split())
SEARCH_NAMES = frozenset("s q query search".split())


class HtmlText:
    """Lines of an HTML text: one for each block element, a link written as its words and its address in angle brackets."""

    def __init__(self, html_text: str, base: str | None, with_forms: bool = False):
        self.base, self.with_forms = base, with_forms
        self.root = sitecrawl._build_tree(html_text).root
        self.lines: list[str] = []
        self.links: list[tuple[str, str]] = []          # (address, words)
        self.forms = 0
        self._parts: list[str] = []
        opened: list[tuple[int, int]] = []              # for each open link: lines and parts before it
        for event, node in sitecrawl._walk(self.root, LEFT_OUT_TAGS):
            if event == "text":
                self._parts.append(node)
                continue
            if node.in_head:
                continue
            if node.tag in sitecrawl.BLOCK_TAGS:
                self._flush()
            if node.tag == "a":
                if event == "open":
                    opened.append((len(self.lines), len(self._parts)))
                elif opened:
                    self._close_link(node, *opened.pop())
            elif node.tag == "form" and event == "open" and with_forms:
                self._read_form(node)
        self._flush()

    def _flush(self) -> None:
        line = GLUED_RE.sub(r"\1 ", collapse(UNSEEN_SIGNS_RE.sub("", "".join(self._parts))))
        self._parts = []
        if line:
            self.lines.append(line)

    def address(self, href: str) -> str:
        """The address of a link as it is written into the text. Empty for anything that is no web or mail address."""
        href = re.sub(r"\s+", "", href)
        if href.lower().startswith("mailto:"):
            return "mailto:" + re.sub(r"[<>]", "", href[7:]) if "@" in href else ""
        known = normalize_url(href, self.base)
        fragment = href.partition("#")[2]
        return re.sub(r"[<>]", "", known + ("#" + fragment if fragment else "")) if known else ""

    def _close_link(self, node, lines_before: int, parts_before: int) -> None:
        address = self.address(node.get("href"))
        if not address:
            return
        words = sitecrawl._text_of(node, LEFT_OUT_TAGS)
        self.links.append((address, words or node.get("aria-label") or node.get("title")))
        if not words and (node.get("aria-label") or node.get("title")):
            self._parts.append(" " + (node.get("aria-label") or node.get("title")))
        if len(self.lines) > lines_before and not "".join(self._parts).strip():
            self.lines[-1] += f" <{address}>"           # the link held a block, which has ended its line already
        else:
            self._parts.append(f" <{address}>")

    def _read_form(self, form) -> None:
        names, kinds = [], []
        for node in sitecrawl._elements(form):
            kind = node.get("type").lower() or "text"
            if node.tag in ("textarea", "select") or (node.tag == "input" and kind not in NO_FIELD_TYPES):
                kinds.append(kind)
                names.append(collapse(node.get("name") or node.get("id") or node.get("aria-label") or node.get("placeholder") or kind))
        names = unique(names)
        is_search = (form.get("role").lower() == "search" or "search" in kinds or "search" in form.get("action").lower()
                     or (len(names) == 1 and names[0].lower() in SEARCH_NAMES))
        if names and not is_search and "password" not in kinds:
            self.forms += 1
            self.lines.append(f"[form: {many(len(names), 'field')}: {', '.join(names)}]")


def text_lines(text: str, base: str | None = None) -> list[str]:
    """The lines of a description, whether it is HTML or plain text."""
    text = RAW_ADDRESS_RE.sub("&lt;", text)             # "<https://...>" in a plain text is no tag
    if not BLOCK_RE.search(text):
        text = re.sub(r"\r\n|\r|\n", "<br>", text)      # no block element: the line breaks are those of a plain text
    return HtmlText(text, base).lines


# ---------------------------------------------------------------------------
# Dates and durations. Every date is a UTC date.
# ---------------------------------------------------------------------------

def from_unix(value) -> str:
    """An ISO moment in UTC from Unix seconds, or ""."""
    seconds = whole(value)
    try:
        return datetime.fromtimestamp(seconds, timezone.utc).isoformat() if seconds and seconds > 0 else ""
    except (OverflowError, OSError, ValueError):
        return ""


def from_pubdate(text: str) -> str:
    """An ISO moment in UTC from the date of an item (RFC 822, or ISO 8601 where a feed uses it), or ""."""
    moment = None
    try:
        moment = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError, OverflowError):
        try:
            moment = datetime.fromisoformat(re.sub(r"[Zz]$", "+00:00", text.strip()))
        except ValueError:
            return ""
    try:
        moment = moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)
        return moment.astimezone(timezone.utc).isoformat()
    except (OverflowError, ValueError):
        return ""


def read_duration(text: str) -> int | None:
    """Seconds from "1800", "30:00" or "1:02:03"."""
    parts = text.strip().split(":")
    if not 1 <= len(parts) <= 3 or not all(re.fullmatch(r"\d{1,6}(?:\.\d+)?", p) for p in parts):
        return None
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + int(float(part))
    return seconds


def clock(seconds: int | None) -> str:
    if not seconds:
        return ""
    hours, rest = divmod(seconds, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"


# ---------------------------------------------------------------------------
# A feed: RSS 2.0 with the tags of Apple, the podcast namespace, content and Atom
# ---------------------------------------------------------------------------

NAMESPACES = {"http://www.itunes.com/dtds/podcast-1.0.dtd": "itunes", "https://podcastindex.org/namespace/1.0": "podcast",
              "http://purl.org/rss/1.0/modules/content/": "content", "http://www.w3.org/2005/atom": "atom"}
ENTITY_RE = re.compile(rb"<!ENTITY", re.IGNORECASE)
# `itunes:owner`, `managingEditor`, `webMaster`, the `author` of an item and the `owner` of `podcast:locked` are never read: no page read
# for this tool describes them as a way to propose a guest.
CHANNEL_TEXTS = {("", "title"): "title", ("", "link"): "link", ("", "language"): "language", ("itunes", "author"): "author", ("itunes", "explicit"): "explicit",
                 ("itunes", "type"): "itunes_type", ("itunes", "new-feed-url"): "new_feed_url", ("podcast", "guid"): "podcast_guid",
                 ("podcast", "medium"): "medium", ("podcast", "locked"): "locked"}
ITEM_TEXTS = {("", "title"): "title", ("itunes", "title"): "itunes_title", ("", "link"): "link", ("", "guid"): "guid", ("", "pubdate"): "date",
              ("itunes", "episodetype"): "type", ("itunes", "duration"): "duration", ("itunes", "episode"): "number", ("itunes", "season"): "season"}
LONGEST_OF = (("", "description"), ("content", "encoded"), ("itunes", "summary"))      # the longest of these is the description


class NoFeed(Exception):
    """A file that cannot be used as a feed: (state, reason)."""


def tag_of(element) -> tuple[str, str]:
    """(short name of the namespace, local name), both without regard to case. ("?", ...) for a namespace this tool does not read."""
    address, _, name = element.tag.rpartition("}") if isinstance(element.tag, str) else ("", "", "")
    address = address.lstrip("{").strip().lower()
    return NAMESPACES.get(address, "?") if address else "", name.lower()


def full_text(element) -> str:
    return "".join(element.itertext())


def person_of(name, role, group) -> dict | None:
    """A person tag. With no role the person is a host, and with no group the group is cast: the documented defaults."""
    name = txt(name)
    return {"name": name, "role": txt(role).lower() or "host", "group": txt(group).lower() or "cast"} if name else None


def read_item(item) -> dict:
    """The fields of one item, as texts."""
    raw = {"description": "", "persons": [], "enclosure": False}
    for child in item:
        tag = tag_of(child)
        if tag in ITEM_TEXTS:
            raw.setdefault(ITEM_TEXTS[tag], collapse(full_text(child)))
        elif tag in LONGEST_OF:
            raw["description"] = max(raw["description"], full_text(child).strip(), key=len)
        elif tag == ("", "enclosure"):
            raw["enclosure"] = True
        elif tag == ("podcast", "person"):
            raw["persons"].append(person_of(full_text(child), child.get("role"), child.get("group")))
    raw["persons"] = [p for p in raw["persons"] if p]
    return raw


def read_channel_tag(channel: dict, element) -> None:
    tag = tag_of(element)
    if tag in CHANNEL_TEXTS:
        channel.setdefault(CHANNEL_TEXTS[tag], collapse(full_text(element)))
    elif tag in LONGEST_OF:
        channel["description"] = max(channel["description"], full_text(element).strip(), key=len)
    elif tag == ("itunes", "category"):
        channel["categories"] += [txt(e.get("text")) for e in element.iter() if tag_of(e) == ("itunes", "category") and txt(e.get("text"))]
    elif tag == ("itunes", "complete"):
        if full_text(element).strip().lower() == "yes":
            channel["complete_by"].append("itunes:complete")
    elif tag == ("podcast", "updatefrequency"):
        channel["update_frequency"] = collapse(full_text(element))
        if (element.get("complete") or "").strip().lower() == "true":
            channel["complete_by"].append("podcast:updateFrequency")
    elif tag == ("podcast", "person"):
        channel["persons"].append(person_of(full_text(element), element.get("role"), element.get("group")))
    elif tag == ("atom", "link") and (element.get("rel") or "").lower() == "self":
        channel.setdefault("self", txt(element.get("href")))


def parse_feed(body: bytes) -> tuple[dict, list[dict], str]:
    """(channel, items, what broke or ""). An item that was complete before the file broke is kept. Raises NoFeed."""
    body = body.lstrip(b" \t\r\n")
    if ENTITY_RE.search(body.replace(b"\x00", b"")):
        raise NoFeed(NOT_READ, "the file declares entities")
    channel = {"description": "", "categories": [], "complete_by": [], "persons": []}
    items: list[dict] = []
    path: list[str] = []
    broke = ""
    try:
        for event, element in ET.iterparse(io.BytesIO(body), events=("start", "end")):
            if event == "start":
                path.append(tag_of(element)[1])
                if len(path) == 1 and path[0] != "rss":
                    raise NoFeed(NOT_RSS, f"the first element is <{path[0]}>")
                continue
            if path == ["rss", "channel", "item"]:
                items.append(read_item(element))
                element.clear()                         # keeps memory flat on a long feed
            elif len(path) == 3 and path[1] == "channel":
                read_channel_tag(channel, element)
            path.pop()
    except (ET.ParseError, ValueError, LookupError) as e:
        if not path and not items:
            raise NoFeed(NOT_RSS, "it could not be read as XML") from None
        broke = collapse(str(e))
    channel["persons"] = [p for p in channel["persons"] if p]
    channel["categories"] = unique(channel["categories"])
    return channel, items, broke


def new_show(source: str) -> dict:
    """Every field of a show, empty."""
    return {"id": "", "title": "", "state": READ, "reason": "", "skip": "", "source": source, "read_on": "", "given": "", "feed_url": "", "feed_id": "", "podcast_guid": "",
            "site_url": "", "author": "", "language": "", "categories": [], "explicit": "", "itunes_type": "", "medium": "", "locked": "", "update_frequency": "",
            "complete_by": [], "dead": False, "description": [], "persons": [], "index_episodes": None, "index_newest": "", "index_pulled": "", "found_by": [],
            "person_hits": [], "me_hits": [], "notes": [], "items_read": 0, "no_enclosure": 0, "episodes": [], "pages": [],
            "site": {"state": "", "reason": "", "url": "", "closed": []}, "carried": False, "read_again_because": []}


def episode(published: str, today: str, lines: list[str], **known) -> dict:
    kept, was_cut = cut_lines(lines, MAX_EPISODE_CHARS)
    return {"ref": "", "title": "", "link": "", "guid": "", "date": published[:10], "published": published, "future": published[:10] > today, "duration": None, "type": "",
            "number": "", "season": "", "persons": [], "text": kept, "cut": was_cut, **known}


def latest_first(rows: list, moment) -> list:
    """Newest first. Rows with no date come last, in the order they came."""
    return sorted((r for r in rows if moment(r)), key=moment, reverse=True) + [r for r in rows if not moment(r)]


def fill_from_feed(show: dict, body: bytes, limit: int, today: str, was_cut: bool) -> None:
    """Read a feed into a show. Raises NoFeed."""
    channel, items, broke = parse_feed(body)
    if (broke or was_cut) and not items:
        raise NoFeed(ERROR, f"the file ends or breaks before its first complete item ({broke or 'longer than this tool reads'})")
    if broke or was_cut:
        why = f"the feed is longer than the {MAX_FEED_BYTES // 1024 // 1024} MB this tool reads" if was_cut else f"the feed breaks in the middle ({broke})"
        show["notes"].append(f"{why}, so only its first {many(len(items), 'item')} could be read")
        show["feed_cut"] = True
    for name in ("title", "author", "language", "explicit", "itunes_type", "new_feed_url", "podcast_guid", "medium", "locked", "update_frequency"):
        show[name] = channel.get(name) or show.get(name, "")
    show["feed_url"] = show["feed_url"] or normalize_url(channel.get("self", "")) or ""
    show["site_url"] = normalize_url(channel.get("link", ""), show["feed_url"] or None) or ""
    show["categories"], show["complete_by"], show["persons"] = channel["categories"], channel["complete_by"], channel["persons"]
    show["description"] = cut_lines(text_lines(channel["description"], show["site_url"] or None), MAX_EPISODE_CHARS)[0]
    if show["new_feed_url"] and feed_key(show["new_feed_url"]) != feed_key(show["feed_url"]):
        show["notes"].append(f"the feed names a new address of its own: {show['new_feed_url']}")
    for raw in items:
        raw["published"] = from_pubdate(raw.get("date", ""))
    real = [raw for raw in items if raw["enclosure"]]
    show["items_read"], show["no_enclosure"] = len(items), len(items) - len(real)
    show["episodes"] = [episode(raw["published"], today, text_lines(raw["description"], show["site_url"] or None),
                                title=raw.get("title") or raw.get("itunes_title", ""), link=normalize_url(raw.get("link", "")) or "", guid=raw.get("guid", ""),
                                duration=read_duration(raw.get("duration", "")), type=raw.get("type", "").lower(), number=raw.get("number", ""),
                                season=raw.get("season", ""), persons=raw["persons"])
                        for raw in latest_first(real, lambda raw: raw["published"])[:limit]]


# ---------------------------------------------------------------------------
# Requests to feeds and sites
# ---------------------------------------------------------------------------

class Web:
    """Sends the requests. Every rule for somebody else's host is kept here.

    GET only, one at a time, a pause between two requests to one host, no cookies, and robots.txt obeyed with no way round it.
    """

    def __init__(self, fetch, sleep, delay: float, timeout: float):
        self.fetch, self.sleep, self.delay, self.timeout = fetch, sleep, delay, timeout
        self.requests = 0
        self._asked: set[str] = set()
        self._robots: dict[str, tuple[str, sitecrawl.Robots]] = {}
        self._delays: dict[str, float] = {}

    def get(self, url: str, max_bytes: int = sitecrawl.MAX_BODY_BYTES) -> sitecrawl.Response:
        host = bare_host(url)
        pause = max(self.delay, self._delays.get(host, 0))
        if host in self._asked and pause > 0:
            self.sleep(pause)
        self._asked.add(host)
        self.requests += 1
        return self.fetch(url, method="GET", headers={"User-Agent": USER_AGENT}, timeout=self.timeout, max_bytes=max_bytes)

    def robots(self, url: str) -> tuple[str, sitecrawl.Robots]:
        """(why it could not be read or "", rules) for the scheme and host of an address. Asked for once in a command."""
        origin = "{0.scheme}://{0.netloc}".format(urlsplit(url))
        if origin not in self._robots:
            self._robots[origin] = problem, robots = self._load_robots(origin + "/robots.txt")
            asked = robots.crawl_delay(TOKEN)
            asked = robots.crawl_delay("*") if asked is None else asked
            if asked is not None:
                self._delays[bare_host(url)] = max(asked, self._delays.get(bare_host(url), 0))
        return self._robots[origin]

    def _load_robots(self, url: str) -> tuple[str, sitecrawl.Robots]:
        nothing = sitecrawl.Robots.parse(b"")
        for _ in range(MAX_HOPS + 1):
            response = self.get(url)
            target = sitecrawl.redirect_target(response)
            if target is None:
                break
            url = target
        else:
            return f"its robots.txt has more than {MAX_HOPS} redirects", nothing
        if response.error:
            return f"its robots.txt could not be read ({response.error})", nothing
        if 200 <= response.status < 300:
            return "", sitecrawl.Robots.parse(response.body)
        if 400 <= response.status < 500 and response.status != 429:
            return "", nothing      # unavailable (4xx): RFC 9309 lets a crawler access anything. Leaving out 429 is this tool's choice
        return f"its robots.txt could not be read (status {response.status})", nothing

    def open(self, url: str, same_host: bool, max_bytes: int = sitecrawl.MAX_BODY_BYTES) -> dict:
        """One address, with its redirects followed by hand: {"state", "reason", "url", "response"}. The kind of answer is not looked at."""
        first = url

        def ended(state: str, reason: str, response=None) -> dict:
            return {"state": state, "reason": reason, "url": url, "response": response}
        for _ in range(MAX_HOPS + 1):
            if same_host and bare_host(url) != bare_host(first):
                return ended(ANOTHER_HOST, f"{first} leads to another host: {url}")
            problem, robots = self.robots(url)
            if problem:
                return ended(NOT_READ, problem)
            asked = self._delays.get(bare_host(url), 0)
            if asked > MAX_ASKED_DELAY:
                return ended(NOT_READ, f"its robots.txt asks for {num(asked)} seconds between requests, and this tool waits {num(MAX_ASKED_DELAY)} at most")
            if not robots.allowed(url, TOKEN):
                return ended(CLOSED, f"robots.txt closes {url} to this tool")
            response = self.get(url, max_bytes)
            target = sitecrawl.redirect_target(response)
            if target is None:
                break
            url = target
        else:
            return ended(ERROR, f"more than {MAX_HOPS} redirects")
        if response.status in (401, 403, 429):
            return ended(REFUSED, f"the server answered {response.status}")
        if response.status and response.status != 200:
            return ended(ERROR, f"the server answered {response.status}")
        if response.error and not response.body:
            return ended(ERROR, f"no usable answer ({response.error})")
        return ended(READ, "", response)


def fetch_feed(web: Web, show: dict, limit: int, today: str) -> None:
    """Read the feed address of a show into it, or note why it was not read."""
    answer = web.open(show["given"], same_host=False, max_bytes=MAX_FEED_BYTES)
    show.update(state=answer["state"], reason=answer["reason"], feed_url=answer["url"])
    if answer["state"] != READ:
        return
    if bare_host(answer["url"]) != bare_host(show["given"]):
        show["notes"].append(f"{show['given']} leads to another host: {answer['url']}. Feeds move between hosts, so it was followed")
    try:
        fill_from_feed(show, answer["response"].body, limit, today, answer["response"].truncated)
    except NoFeed as e:
        show.update(state=e.args[0], reason=e.args[1])


# ---------------------------------------------------------------------------
# Names in a title
# ---------------------------------------------------------------------------

PARTICLES = frozenset("de del della van von der den bin ibn al la le da di dos du".split())
HONORIFIC_RE = re.compile(r"(?:(?:Dr|Prof)\.?|Sir|Dame)\s+")
STOP_WORDS = frozenset("the how why what when where who episode ep part season live bonus trailer best top new podcast show radio monday tuesday wednesday thursday "
                       "friday saturday sunday january february march april may june july august september october november december".split())
SMALL_WORDS = frozenset("a an and are as at about by for from in into is my of on or our the their to vs with your".split())     # with a capital in some titles
NAME_WORD_RE = re.compile(r"[^\W\d_]\.(?:[^\W\d_]\.)*|[^\W\d_]+(?:['-][^\W\d_]+)*")
JOINER_RE = re.compile(r"\s*,\s*(?:(?:and|&)\s+)?|\s+(?:and|&)\s+", re.IGNORECASE)
# "interview with" and "conversation with" end in "with", so "with" finds them too.
TITLE_CUE_RE = re.compile(r"(?<![\w/])(?:(?:with|feat|ft|featuring|guests?(?!\s+host)|interviewing|meets|joined\s+by|welcomes)(?![\w-])\.?|w/)\s*:?\s*", re.IGNORECASE)
FIRST_BREAK_RE = re.compile(r"\s*:|\s+-\s+|\s*\||\s+on\s+", re.IGNORECASE)
ANY_BREAK_RE = re.compile(r":|\s-\s|\|")
BRACKETS_RE = re.compile(r"[(\[]([^()\[\]]+)[)\]]\s*$")


def name_at(text: str, at: int) -> tuple[str, int]:
    """(the name that starts here or "", where the run of words with a capital ends). A name has two to four such words."""
    while HONORIFIC_RE.match(text, at):
        at = HONORIFIC_RE.match(text, at).end()
    words: list[str] = []
    waiting: list[str] = []                 # particles that count only when a word with a capital follows
    capitals, end = 0, at
    while True:
        m = NAME_WORD_RE.match(text, at)
        if not m or re.match(r"[\w&]", text[m.end():m.end() + 1]):
            break
        word = re.sub(r"'s$", "", m.group())
        if word[0].isupper() and word.lower().rstrip(".") not in STOP_WORDS and word.lower() not in SMALL_WORDS:
            words += waiting + [word]
            waiting, capitals, end = [], capitals + 1, m.start() + len(word)
        elif capitals and word in PARTICLES:
            waiting.append(word)
        else:
            break
        space = re.match(r"\s+", text[m.end():])
        if not space or word != m.group():
            break
        at = m.end() + space.end()
    return (" ".join(words) if 2 <= capitals <= 4 else ""), end


def names_at(text: str, at: int = 0) -> tuple[list[str], int, bool]:
    """Names joined by "and", "&" or a comma: (names, where they end, whether every part was a name)."""
    found, whole_names = [], True
    while True:
        name, end = name_at(text, at)
        if end <= at and not name:
            return found, at, False
        found += [name] if name else []
        whole_names = whole_names and bool(name)
        joiner = JOINER_RE.match(text, end)
        if not joiner:
            return found, end, whole_names
        at = joiner.end()


def only_names(text: str) -> list[str]:
    """The names of a part of a title that holds names and nothing else."""
    text = text.strip()
    names, end, whole_names = names_at(text)
    return names if whole_names and end == len(text) else []


def title_names(title: str) -> list[str]:
    """Name candidates of a title: behind a cue, as the whole part before the first break, and as the whole part behind the last one."""
    text, found = plain(title), []
    for cue in TITLE_CUE_RE.finditer(text):
        found += names_at(text, cue.end())[0]
    first = FIRST_BREAK_RE.search(text)
    if first:
        found += only_names(text[:first.start()])
    breaks = list(ANY_BREAK_RE.finditer(text))
    if breaks:
        found += only_names(text[breaks[-1].end():])
    brackets = BRACKETS_RE.search(text)
    if brackets:
        found += only_names(brackets.group(1))
    known: dict[str, str] = {}
    for name in found:
        known.setdefault(name.casefold(), name)
    return list(known.values())


# ---------------------------------------------------------------------------
# Words in descriptions. English only, and all of them this tool's choice
# ---------------------------------------------------------------------------

GUEST_WORDS_RE = phrases(["my guest", "our guest", "today's guest", "this week's guest", "special guest", "guest today", "joined by", "joins me", "joins us", "sits down with",
                          "sat down with", "interview with", "in conversation with", "talks with", "speaks with", "spoke with", "chats with"])
GUEST_CUES_RE = phrases(["be a guest", "become a guest", "as a guest", "guest on the show", "guest on the podcast", "guest on our", "guest application", "guest applications",
                         "guest form", "guest inquiries", "guest enquiries", "guest request", "guest requests", "guest submission", "guest submissions", "guest pitch",
                         "guest pitches", "pitch us", "pitch a guest", "pitch yourself", "suggest a guest", "nominate a guest", "recommend a guest", "come on the show",
                         "apply to be", "book a guest", "guest booking"])
CLOSED_CUES_RE = phrases(["not accepting guest", "not accepting guests", "not accepting pitches", "no guest pitches", "do not accept guest", "do not accept guests",
                          "don't accept guest", "don't accept guests", "does not accept guest", "does not accept guests", "not taking guest", "not taking guests",
                          "not taking pitches", "no unsolicited", "not booking guests", "by invitation only", "invitation only", "invite only", "do not pitch"])
CONTACT_CUES_RE = phrases(["contact us", "get in touch", "email us", "write to us", "reach us", "reach out"])
CUES = (("closed", CLOSED_CUES_RE), ("guest", GUEST_CUES_RE), ("contact", CONTACT_CUES_RE))        # the first that fits names the line
AUDIENCE_WORDS = ("downloads", "listeners", "subscribers", "listens", "plays", "audience")
AUDIENCE_RE = phrases(AUDIENCE_WORDS)


def cue_of(line: str) -> str:
    text = plain(without_addresses(line))
    return next((kind for kind, pattern in CUES if pattern.search(text)), "")


def is_audience_line(line: str) -> bool:
    text = plain(without_addresses(line))
    return bool(re.search(r"\d", text) and AUDIENCE_RE.search(text))


# ---------------------------------------------------------------------------
# What is counted for a show
# ---------------------------------------------------------------------------

def is_full(e: dict) -> bool:
    """A full episode: of the type full or with no type, and not dated after today. Trailers and bonus episodes are left out of every count."""
    return e["type"] not in ("trailer", "bonus") and not e["future"]


def rhythm_of(gap: float) -> str:
    return next((label for most, label in RHYTHMS if gap <= most), SLOWEST)


def activity(show: dict, limit: int, today: str) -> dict:
    """The dates of the full episodes, and what this tool calls them."""
    dates = [e["date"] for e in show["episodes"] if is_full(e) and e["date"]]
    since = days_between(dates[0], today) if dates else None
    gaps = [days_between(b, a) for a, b in zip(dates[:RHYTHM_EPISODES], dates[1:RHYTHM_EPISODES])]
    middle = median(gaps) if gaps else None
    has_rhythm = len(gaps) >= MIN_GAPS
    in_window = sum(days_between(d, today) <= RECENT_DAYS for d in dates)
    ended_by = show["complete_by"] + (["the index marks the feed dead"] if show["dead"] else [])
    status = ("ended" if ended_by else "no dates" if since is None else "active" if since <= ACTIVE_DAYS else "slow" if since <= SILENT_DAYS else "silent")
    return {"status": status, "ended_by": ended_by, "latest_date": dates[0] if dates else "", "days_since_latest": since, "in_last_90_days": in_window,
            # every episode that was read is inside the window, and the show has more of them
            "in_last_90_days_or_more": bool(dates) and in_window == len(dates) and len(show["episodes"]) >= limit,
            "oldest_read_date": dates[-1] if dates else "", "gaps_measured": len(gaps), "median_gap_days": middle,
            "shortest_gap_days": min(gaps) if gaps else None, "longest_gap_days": max(gaps) if gaps else None,
            "rhythm": rhythm_of(middle) if has_rhythm else "",
            "late_for_own_rhythm": since > LATE_FACTOR * middle and since > LATE_MIN_DAYS if has_rhythm else None}


def host_names(persons: list[dict]) -> set[str]:
    return {key_of(p["name"]) for p in persons if p["role"] in ("host", "co-host")}


def no_guest_names(show: dict) -> set[str]:
    """The author, each name inside the author field, the hosts by tag and the title of the show."""
    author = plain(show["author"])
    return {key_of(n) for n in [author, *re.split(r"\s*(?:,|&|/|\||\band\b|\bwith\b)\s*", author), show["title"]] if n} | host_names(show["persons"])


def guest_signs(show: dict) -> dict:
    """Marks each episode with its signs and names, and sums them up for the show."""
    full, left_out = [e for e in show["episodes"] if is_full(e)], no_guest_names(show)
    for e in show["episodes"]:
        e.update(signs=[], names=[], tagged=unique(p["name"] for p in e["persons"] if p["role"] == "guest"))
    for e in full:
        e["names"] = [n for n in title_names(e["title"]) if key_of(n) not in left_out | host_names(e["persons"])]
    counts = Counter(key_of(n) for e in full for n in e["names"])
    repeated = {n for n, c in counts.items() if c > REPEAT_SHARE * len(full) and c >= REPEAT_MIN}
    names: dict[str, dict] = {}
    sayings: dict[str, dict] = {}
    for e in full:
        said = {key_of(line): line for line in e["text"] if not cue_of(line) and GUEST_WORDS_RE.search(plain(without_addresses(line)))}
        for key, line in said.items():
            sayings.setdefault(key, {"line": cut(line, LINE_CHARS), "episodes": 0})["episodes"] += 1
        kinds = {"person tag": bool(e["tagged"]), "title": any(key_of(n) not in repeated for n in e["names"]),
                 "words": bool(said)}
        e["signs"] = [kind for kind, found in kinds.items() if found]
        for name in e["tagged"] + e["names"]:
            row = names.setdefault(key_of(name), {"name": name, "episodes": []})
            row["episodes"] = unique(row["episodes"] + [e["ref"]])
        e["names"] = [n for n in e["names"] if key_of(n) not in repeated]
    tagged = {key_of(n) for e in full for n in e["tagged"]}
    signed = sum(bool(e["signs"]) for e in full)
    return {"full_episodes_read": len(full), "guest_sign_episodes": signed, "guest_sign_percent": round(100 * signed / len(full)) if full else None,
            "by_kind": {kind: sum(kind in e["signs"] for e in full) for kind in ("person tag", "title", "words")},
            "names": [row for key, row in names.items() if key not in repeated or key in tagged],
            "repeated_names": [row for key, row in names.items() if key in repeated and key not in tagged],
            "standing_lines": [row for row in sayings.values() if row["episodes"] > REPEAT_SHARE * len(full) and row["episodes"] >= REPEAT_MIN],
            "person_tags": bool(show["persons"] or any(e["persons"] for e in show["episodes"]))}


def subject_counts(show: dict, words: list[str]) -> dict:
    """How often each subject word stands in the show and in its full episodes. A word inside an address does not count."""
    def held(word: str, lines: list[str]) -> bool:
        return re.search(patterns[word], plain(" ".join(without_addresses(line) for line in lines)), re.IGNORECASE) is not None
    patterns = {word: phrase(word) for word in words}
    for e in show["episodes"]:
        e["subject_words"] = [w for w in words if held(w, [e["title"], *e["text"]])]
    full = [e for e in show["episodes"] if is_full(e)]
    rows = [{"word": w, "in_show_title": held(w, [show["title"]]), "in_show_description": held(w, show["description"]), "in_categories": held(w, show["categories"]),
             "episodes_in_title": sum(held(w, [e["title"]]) for e in full), "episodes_in_title_or_text": sum(w in e["subject_words"] for e in full)} for w in words]
    return {"subject": rows, "subject_episodes": sum(bool(e["subject_words"]) for e in full)}


def stored_lines(show: dict):
    """(place, lines, date, number of the first line) of everything that is searched for route lines."""
    yield "show", show["description"], "", 1
    for e in show["episodes"]:
        yield e["ref"], e["text"], e["date"], 1
    for page in show["pages"]:
        yield f"page:{page['label']}", page["lines"], page["read_on"], 2         # the first line of a stored page is its address


def lines_of_note(show: dict) -> tuple[list[dict], list[dict]]:
    """(route lines, audience lines). A line that many episodes share is kept once, with the place of its newest."""
    routes, audience = {}, {}
    for place, lines, dated, first in stored_lines(show):
        group = "episodes" if "/" in place else place
        for number, line in enumerate(lines):
            cue = cue_of(line)
            for wanted, known in ((cue, routes), (is_audience_line(line), audience)):
                if not wanted:
                    continue
                row = known.setdefault((group, key_of(line)), {"line": cut(line, LINE_CHARS), "where": place, "line_number": first + number, "episodes": 0, "newest": dated})
                row["episodes"] += group == "episodes"
                row["newest"] = max(row["newest"], dated)
                if known is routes:
                    row["kind"] = cue
                    row.setdefault("addresses", unique(a for near in lines[number:number + ROUTE_NEAR_LINES + 1] for a in addresses_in(near)))
    return list(routes.values()), list(audience.values())


def same_episode(a: dict, b: dict) -> bool:
    """By guid when both have one, else by title and date."""
    if a.get("guid") and b.get("guid"):
        return a["guid"] == b["guid"]
    return key_of(a["title"]) == key_of(b["title"]) and a["date"] == b["date"]


def already_guest(show: dict, me: list[str]) -> list[dict]:
    """Episodes that hold a name of the guest: from the stored text, then from the person search."""
    found = []
    for e in show["episodes"]:
        for name in me:
            where = ("in a person tag" if any(key_of(name) == key_of(p["name"]) for p in e["persons"]) else "in the title" if holds(name, e["title"])
                     else "in the description" if Passage(e["text"]).find(name) else "")
            if where:
                found.append({"name": name, "episode": e["ref"], "title": e["title"], "date": e["date"], "guid": e["guid"], "where": where})
                break
    found += [{**h, "episode": ""} for h in show["me_hits"] if not any(same_episode(h, f) for f in found)]
    found += [{"name": name, "episode": "", "title": f"page:{page['label']}", "date": page["read_on"], "guid": "", "where": "on a page of the show"}
              for page in show["pages"] for name in me if Passage(page["lines"]).find(name)]
    return found


def count_show(show: dict, data: dict) -> None:
    """Everything that is worked out for a show. It can run again after a page was added."""
    if show["state"] != READ:
        return
    settings = data["settings"]
    for number, e in enumerate(show["episodes"], 1):
        e["ref"] = f"{show['id']}/e{number:02d}"
    show["figures"] = {**activity(show, settings["episodes"], data["today"]), **guest_signs(show), **subject_counts(show, settings["words"])}
    show["route_lines"], show["audience_lines"] = lines_of_note(show)
    show["already_guest"] = already_guest(show, settings["me"])


# ---------------------------------------------------------------------------
# collect: finding shows
# ---------------------------------------------------------------------------

def rows_of(answer: dict | None, name: str) -> list[dict]:
    rows = (answer or {}).get(name)
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def index_facts(show: dict, feed: dict) -> None:
    """The facts of a feed as the API gives them. The owner's name is not taken. What a feed itself said stays."""
    categories = feed.get("categories")
    facts = {"title": txt(feed.get("title")), "feed_url": normalize_url(txt(feed.get("url"))) or "", "site_url": normalize_url(txt(feed.get("link"))) or "",
             "podcast_guid": txt(feed.get("podcastGuid")), "author": txt(feed.get("author")), "language": txt(feed.get("language")), "medium": txt(feed.get("medium")),
             "categories": [txt(c) for c in categories.values() if txt(c)] if isinstance(categories, dict) else [],
             "description": cut_lines(text_lines(str(feed.get("description") or "")), MAX_EPISODE_CHARS)[0],
             "explicit": {"True": "yes", "False": "no", "1": "yes", "0": "no"}.get(str(feed.get("explicit")), ""),
             "locked": {"1": "yes", "0": "no"}.get(str(feed.get("locked")), "")}
    from_feed = show["source"] != "api" and show["state"] == READ
    for name, value in facts.items():
        if value and not (from_feed and show[name]):
            show[name] = value
    show["feed_id"] = txt(feed.get("id")) or show["feed_id"]
    show["dead"] = show["dead"] or str(feed.get("dead")) in ("1", "True")
    show["index_episodes"] = whole(feed.get("episodeCount")) if feed.get("episodeCount") is not None else show["index_episodes"]
    show["index_newest"] = from_unix(feed.get("newestItemPubdate"))[:10] or show["index_newest"]
    show["index_pulled"] = from_unix(feed.get("lastGoodHttpStatusTime"))[:10] or show["index_pulled"]


class Finder:
    """Asks the API for the user's terms, titles and names, and keeps the candidates in the order of their ranks."""

    def __init__(self, api: podcastindex.PodcastIndex):
        self.api = api
        self.answered = False               # whether any call was answered
        self.stopped = ""                   # why no more calls are made
        self.searches: list[dict] = []
        self.shows: dict[str, dict] = {}    # candidates by the feed number of the API
        self.sources: list[list[str]] = []  # the feed numbers each search brought, in its order
        self.other_addresses: dict[str, set[str]] = {}
        self.me_hits: list[dict] = []

    def ask(self, call, *args) -> tuple[dict | None, str]:
        """(answer, "") or (None, why). The run goes on without the calls that are left when the budget ends or the API stops answering."""
        if self.stopped:
            return None, self.stopped
        try:
            answer = call(*args)
            self.answered = True
            return answer, ""
        except podcastindex.BudgetExceeded:
            self.stopped = "the call budget of this run was used up"
        except podcastindex.ApiError as e:
            if e.status not in (0, 401, 403, 429) and e.status < 500:
                return None, collapse(str(e))       # this one request was not accepted, and the next may be
            if not self.answered:
                raise InputProblem(collapse(f"{e}. {e.advice()}")) from None
            self.stopped = f"the API stopped answering ({collapse(str(e))})"
        return None, self.stopped

    def _add(self, feed_id: str, by: str, value: str) -> dict:
        show = self.shows.setdefault(feed_id, new_show("api"))
        show["feed_id"] = feed_id
        if {"by": by, "value": value} not in show["found_by"]:
            show["found_by"].append({"by": by, "value": value})
        return show

    def _record(self, by: str, value: str, answer, why: str, found: list[str], **more) -> None:
        self.searches.append({"by": by, "value": value, "asked": answer is not None, "problem": why, "feeds": len(found), **more})
        self.sources.append(found)

    def by_feeds(self, by: str, value: str) -> None:
        """A term or a title. Of a title search only a feed with exactly this title is taken."""
        call, most = (self.api.search_byterm, PER_SEARCH) if by == "term" else (self.api.search_bytitle, PER_TITLE)
        answer, why = self.ask(call, value, most)
        feeds = [f for f in rows_of(answer, "feeds") if txt(f.get("id"))][:most]
        came = unique(txt(f.get("title")) for f in feeds)
        if by == "title":
            feeds = [f for f in feeds if key_of(txt(f.get("title"))) == key_of(value)]
        for feed in feeds:
            index_facts(self._add(txt(feed["id"]), by, value), feed)
            self.other_addresses.setdefault(txt(feed["id"]), set()).update(feed_key(txt(feed.get(k))) for k in ("url", "originalUrl"))
        self._record(by, value, answer, why, unique(txt(f["id"]) for f in feeds), titles_that_came=came)

    def by_person(self, by: str, name: str) -> None:
        """A person like the guest, whose shows are candidates, or the guest, whose shows are not."""
        answer, why = self.ask(self.api.search_byperson, name, PER_PERSON)
        items = [i for i in rows_of(answer, "items") if txt(i.get("feedId"))][:PER_PERSON]
        for item in items:
            title, text = txt(item.get("title")), " ".join(text_lines(str(item.get("description") or "")))
            hit = {"name": name, "title": title, "date": from_unix(item.get("datePublished"))[:10], "guid": txt(item.get("guid")),
                   "where": "in the title" if holds(name, title) else "in the description" if holds(name, text) else "not in the text that came back"}
            if by == "me":
                self.me_hits.append({**hit, "feed_id": txt(item["feedId"]), "show_title": txt(item.get("feedTitle"))})
                continue
            known = txt(item["feedId"]) in self.shows
            show = self._add(txt(item["feedId"]), by, name)
            show["person_hits"].append(hit)
            if not known:
                index_facts(show, {"title": item.get("feedTitle"), "url": item.get("feedUrl"), "author": item.get("feedAuthor"), "language": item.get("feedLanguage")})
                self.other_addresses.setdefault(txt(item["feedId"]), set()).add(feed_key(txt(item.get("feedUrl"))))
        feeds = unique(txt(i["feedId"]) for i in items)
        self._record(by, name, answer, why, feeds if by != "me" else [], episodes=len(items))

    def in_order(self) -> list[dict]:
        """By rank: the first of every source in the order given, then the second of every source. The first place of a feed wins."""
        order = [source[rank] for rank in range(max(map(len, self.sources), default=0)) for source in self.sources if rank < len(source)]
        return [self.shows[feed_id] for feed_id in unique(order)]


def language_kept(language: str, wanted: list[str]) -> bool:
    """`en` keeps en, en-us and en-GB. A show that states no language is kept."""
    code = language.lower().replace("_", "-")
    return not wanted or not code or any(code == w or code.startswith(w + "-") for w in wanted)


def leave_out(show: dict, state: str, reason: str) -> None:
    show.update(state=state, reason=reason, episodes=[])


def language_check(show: dict, wanted: list[str]) -> bool:
    if language_kept(show["language"], wanted):
        return True
    leave_out(show, LEFT_OUT, f"it states the language {show['language']}, and this run keeps {listed(wanted)}")
    return False


def read_from_index(finder: Finder, show: dict, limit: int, today: str, wanted: list[str]) -> None:
    """The latest episodes of a candidate through the API."""
    if show["source"] == "api" and all(f["by"] == "peer" for f in show["found_by"]):
        answer, why = finder.ask(finder.api.podcast_byfeedid, show["feed_id"])
        if answer is None:
            return leave_out(show, FOUND_ONLY, why)
        index_facts(show, answer.get("feed") if isinstance(answer.get("feed"), dict) else {})
        if show["dead"]:
            return leave_out(show, DEAD, "the index marks the feed dead")
        if not language_check(show, wanted):
            return None
    answer, why = finder.ask(finder.api.episodes_byfeedid, show["feed_id"], limit)
    if answer is None:
        return leave_out(show, FOUND_ONLY, why)
    rows = []
    for item in rows_of(answer, "items"):
        people = item.get("persons") if isinstance(item.get("persons"), list) else []
        persons = [person_of(p.get("name"), p.get("role"), p.get("group")) for p in people if isinstance(p, dict)]
        rows.append(episode(from_unix(item.get("datePublished")), today, text_lines(str(item.get("description") or "")), title=txt(item.get("title")),
                            link=normalize_url(txt(item.get("link"))) or "", guid=txt(item.get("guid")), duration=whole(item.get("duration")),
                            type=txt(item.get("episodeType")).lower(), number=txt(item.get("episode")), season=txt(item.get("season")), persons=[p for p in persons if p]))
    show["episodes"] = latest_first(rows, lambda e: e["published"])[:limit]
    show["items_read"] = len(rows)
    show.update(state=READ, reason="", read_on=today)
    return None


def read_user_feeds(web: Web, sources: list[tuple[str, str]], settings: dict, today: str) -> tuple[list[dict], list[str]]:
    """(shows, notes) of the feeds that the user gave. They are read first and count toward the shows of the run."""
    shows, notes = [], []
    for kind, given in sources:
        name = os.path.basename(given) if kind == "feed file" else given
        show = {**new_show(kind), "given": name, "found_by": [{"by": kind, "value": name}], "feed_url": "" if kind == "feed file" else given}
        if kind == "feed" and any(feed_key(given) in (feed_key(s["given"]), feed_key(s["feed_url"])) for s in shows):
            notes.append(f"The feed {given} was given twice. It is read once.")
            continue
        if sum(s["state"] == READ for s in shows) >= settings["max_shows"]:
            leave_out(show, FOUND_ONLY, f"this run reads {many(settings['max_shows'], 'show')} at most")
        elif kind == "feed":
            fetch_feed(web, show, settings["episodes"], today)
        else:
            try:
                with open(given, "rb") as f:
                    body = f.read(MAX_FEED_BYTES + 1)
                fill_from_feed(show, body[:MAX_FEED_BYTES], settings["episodes"], today, len(body) > MAX_FEED_BYTES)
            except NoFeed as e:
                show.update(state=e.args[0], reason=e.args[1])
        double = next((s for s in shows if s["state"] == READ == show["state"] and (
            (show["feed_url"] and feed_key(show["feed_url"]) == feed_key(s["feed_url"])) or (show["podcast_guid"] and show["podcast_guid"] == s["podcast_guid"]))), None)
        if double:
            notes.append(f"{name} is the same show as {double['given']}. It is kept once.")
            continue
        if show["state"] == READ:
            show["read_on"] = today
            language_check(show, settings["lang"])
        show["title"] = show["title"] or name
        shows.append(show)
        print(f"  {show['title']}: {show['state']}{'. ' + show['reason'] if show['reason'] else ''}", flush=True)
    return shows, notes


def join_candidate(show: dict, candidate: dict) -> None:
    """A show that the API found and that the user gave as a feed too. The feed's own text stays, and it keeps what found it."""
    index_facts(show, {"id": candidate["feed_id"], "dead": candidate["dead"], "episodeCount": candidate["index_episodes"], "author": candidate["author"],
                       "podcastGuid": candidate["podcast_guid"], "language": candidate["language"]})
    show.update(index_newest=candidate["index_newest"], index_pulled=candidate["index_pulled"], person_hits=candidate["person_hits"])
    show["found_by"] += candidate["found_by"]
    if show["state"] not in (READ, FOUND_ONLY, LEFT_OUT):
        for name in ("title", "feed_url", "site_url", "description", "categories", "medium", "explicit", "locked"):
            show[name] = candidate[name] or show[name]


def gather_shows(finder: Finder | None, users: list[dict], settings: dict, today: str) -> list[dict]:
    """The user's feeds, then the candidates of the API as far as the number of shows and the call budget reach."""
    shows, limit, wanted = list(users), settings["episodes"], settings["lang"]

    def room() -> bool:
        return sum(s["state"] == READ for s in shows) < settings["max_shows"]
    for candidate in finder.in_order() if finder else []:
        addresses = finder.other_addresses.get(candidate["feed_id"], set()) - {""}
        same = next((s for s in users if addresses & {feed_key(s["given"]), feed_key(s["feed_url"])}
                     or (candidate["podcast_guid"] and candidate["podcast_guid"] == s["podcast_guid"])), None)
        if same:
            join_candidate(same, candidate)
            if same["state"] not in (READ, FOUND_ONLY, LEFT_OUT) and not same["dead"] and language_kept(same["language"], wanted) and room():
                before = f"the feed itself was not read ({same['state']}: {same['reason']}). The text comes from the index"
                state, reason = same["state"], same["reason"]
                read_from_index(finder, same, limit, today, wanted)
                if same["state"] == READ:
                    same["source"] = "api"
                    same["notes"].append(before)
                else:
                    same.update(state=state, reason=reason)
            continue
        shows.append(candidate)
        if candidate["dead"]:
            leave_out(candidate, DEAD, "the index marks the feed dead")
        elif language_check(candidate, wanted):
            candidate["state"] = FOUND_ONLY             # until it is read, it takes no place
            if room():
                read_from_index(finder, candidate, limit, today, wanted)
                print(f"  {candidate['title']}: {candidate['state']}{'. ' + candidate['reason'] if candidate['reason'] else ''}", flush=True)
            else:
                candidate["reason"] = f"this run reads {many(settings['max_shows'], 'show')} at most"
    return shows


# ---------------------------------------------------------------------------
# What the agent reads: 02_found.md and the texts
# ---------------------------------------------------------------------------

def found_words(show: dict) -> str:
    return "; ".join(f"{f['by']} {f['value']}" for f in show["found_by"])


def in_window_words(figures: dict) -> str:
    return f"{figures['in_last_90_days']}{' or more' if figures['in_last_90_days_or_more'] else ''}"


def show_text(show: dict) -> str:
    """The stored text of a show with line numbers."""
    lines = [f"show: {show['title']}", f"id: {show['id']}", f"feed: {show['feed_url'] or show['given']}", f"site: {show['site_url'] or 'not given'}",
             f"author: {show['author'] or 'not given'}", "== description"] + show["description"]
    for e in show["episodes"]:
        lines += [f"== {e['ref']} | {e['date'] or 'no date'} | {e['type'] or 'no type'}{' | dated after today' if e['future'] else ''} | {e['title']}"]
        lines += [f"person tag: {p['name']}, {p['role']}" for p in e["persons"]] + e["text"] + (["[cut here by the tool]"] if e["cut"] else [])
    return "".join(f"{n:5}  {line}\n" for n, line in enumerate(lines, 1))


def page_text(page: dict) -> str:
    return "".join(f"{n:5}  {line}\n" for n, line in enumerate([f"page: {page['url'] or 'address not given'}"] + page["lines"], 1))


def page_file(show: dict, page: dict) -> str:
    return f"{show['id']}.{page['label']}.txt"


def page_source(page: dict) -> str:
    """Who read a page, and when."""
    who = {"fetched": "read by the tool", "browser": "seen in a browser by the agent", "owner": "seen by a person"}[page["source"]]
    return f"{who} on {page['read_on']}" + (" in an earlier run" if page["carried"] else "") + (f" ({page['note']})" if page["note"] else "")


def read_shows(data: dict) -> list[dict]:
    return [s for s in data["shows"] if s["state"] == READ]


def reading_order(shows: list[dict]) -> list[dict]:
    """Status, then the share of episodes with a guest sign, then the subject episodes, then the title. An order for reading, not a score."""
    def key(show: dict) -> tuple:
        f = show["figures"]
        return STATUSES.index(f["status"]), -(f["guest_sign_episodes"] / (f["full_episodes_read"] or 1)), -f["subject_episodes"], key_of(show["title"])
    return sorted(shows, key=key)


PLACES_OF_A_NAME = ("in the title", "in the description", "not in the text that came back")      # what the person search can show, the clearest first


def elsewhere_lines(hits: list[dict]) -> list[str]:
    """One line for each show that is not in the run and that the person search found for the guest: every episode with its date and where the name stood."""
    shows: dict[str, dict] = {}
    for hit in sorted(hits, key=lambda h: PLACES_OF_A_NAME.index(h["where"])):          # an episode found for two forms of the name stands once
        shows.setdefault(hit["feed_id"], {}).setdefault((hit["guid"], hit["title"], hit["date"]), hit)
    return [f"The person search found the guest's name in a show that is not in this run: {next(iter(found.values()))['show_title'] or 'feed ' + feed_id}. "
            + "; ".join(f"\"{h['title']}\" ({h['date'] or 'no date'}), {h['where']}" for h in latest_first(list(found.values()), lambda h: h["date"])) + "."
            for feed_id, found in shows.items()]


def look_stored(show: dict) -> str:
    """Who saw a page of the show and when, or "" when no look is stored."""
    looks = [f"page {p['label']}, {page_source(p)}" for p in show["pages"] if p["source"] != "fetched"]
    return f"A look is stored: {'; '.join(looks)}." if looks else ""


def first_lines(data: dict) -> list[str]:
    """"Read this first": what did not work, and what may be done about it."""
    out, shows = [], data["shows"]
    out.append(data["calls"] or "No call to the Podcast Index API was made: only feeds were given.")
    for s in data["searches"]:
        what = {"term": "The term", "title": "The title", "peer": "The person", "me": "The guest's name"}[s["by"]] + f" \"{s['value']}\""
        if not s["asked"]:
            out.append(f"{what} brought nothing: {s['problem']}.")
        elif s["by"] == "title" and not s["feeds"]:
            came = s["titles_that_came"]
            out.append(f"{what} has no exact match. " + ("The titles that came back: " + "; ".join(came) + ". Give one of them with --title in a new run if it is meant."
                                                         if came else "No other title came back."))
        elif s["by"] in ("term", "peer") and not s["feeds"]:
            out.append(f"{what} brought nothing." + (" The term search is documented for titles, authors and owners. Descriptions are not mentioned. Try a word that a show would carry in its name."
                                                     if s["by"] == "term" else ""))
        elif s["by"] == "me":
            out.append(f"{what} came back with {many(s['episodes'], 'episode')}.")
    out += data["notes"]
    for state in (FOUND_ONLY, LEFT_OUT, DEAD):
        for reason in unique(s["reason"] for s in shows if s["state"] == state) if state != LEFT_OUT else [""]:
            these = [s for s in shows if s["state"] == state and reason in ("", s["reason"])]
            if these:
                out.append(f"{state.capitalize()}: {many(len(these), 'show')}{' (' + reason + ')' if reason else ''}: {named(these)}.")
    for show in shows:
        if show["state"] in NEXT_STEP:
            out.append(f"{show['id']} {show['title']}: {show['state']} ({show['reason']}). {NEXT_STEP[show['state']]}")
        if show["read_again_because"]:
            out.append(f"{show['id']} {show['title']}: read it again, because {'; '.join(show['read_again_because'])}.")
    guested = [s for s in read_shows(data) if s["already_guest"]]
    if guested:
        out.append(f"The guest's name stands in {many(len(guested), 'show')} already: {named(guested)}. Look whether it was as a guest.")
    if data["me_elsewhere"]:
        out += elsewhere_lines(data["me_elsewhere"])
    silent = [s for s in read_shows(data) if not s["language"]]
    if silent:
        out.append(f"No language stated: {named(silent)}.")
    for show in shows:
        site = show["site"]
        if site["state"] in NEXT_STEP:
            out.append(f"{show['id']} {show['title']}, its site: {site['state']} ({site['reason']}). "
                       + (("No tool opens it, the agent's browser included. " if site["state"] in (CLOSED, REFUSED) else "") + look_stored(show) if look_stored(show)
                          else NEXT_STEP[site["state"]]))
    return out


def names_words(rows: list[dict]) -> str:
    return "; ".join(f"{r['name']} ({', '.join(ref.split('/')[1] for ref in r['episodes'])})" for r in rows)


NOT_AMONG_READ = " (not among the episodes read, so no row can name it)"


def show_section(show: dict) -> list[str]:
    f = show["figures"]
    out = ["", f"## {show['id']} {md(show['title'])}", "", f"- Found by: {md(found_words(show))}. Read from: {'the index' if show['source'] == 'api' else 'the ' + show['source']}, "
           f"{show['read_on']}", f"- Author: {md(show['author']) or 'not given'}. Language: {md(show['language']) or 'not stated'}. "
           f"Categories: {md(', '.join(show['categories'])) or 'none'}. Site: {md(show['site_url']) or 'not given'}"]
    if show["medium"] and show["medium"].lower() != "podcast":
        out.append(f"- Its medium tag says {md(show['medium'])}")
    ended = f" ({'; '.join(f['ended_by'])})" if f["ended_by"] else ""
    late = {True: ", late for its own rhythm", False: "", None: ""}[f["late_for_own_rhythm"]]
    gaps = (f"median gap {num(f['median_gap_days'])} days ({f['shortest_gap_days']} to {f['longest_gap_days']}), {f['rhythm'] or 'too few gaps for a rhythm'}{late}"
            if f["gaps_measured"] else "no gap to measure")
    out.append(f"- Activity: {f['status']}{ended}. Latest full episode: {f['latest_date'] or 'no date'}"
               + (f", {many(f['days_since_latest'], 'day')} ago" if f["latest_date"] else "") + f". In the last {RECENT_DAYS} days: {in_window_words(f)}. {gaps[0].upper() + gaps[1:]}")
    kinds = f["by_kind"]
    out.append(f"- Guest signs: {f['guest_sign_episodes']} of {many(f['full_episodes_read'], 'full episode')} (by person tag {kinds['person tag']}, in the title {kinds['title']}, "
               f"by words {kinds['words']}). {'The feed carries person tags' if f['person_tags'] else 'No person tag was seen'}")
    out += [f"- The same line stands in {many(row['episodes'], 'episode')}, so it may be standing text and a weak sign: \"{md(row['line'])}\"" for row in f["standing_lines"]]
    rows = [f"{s['word']}: {s['episodes_in_title']} in the title, {s['episodes_in_title_or_text']} in title or text"
            + (", " + listed([w for w, there in (("in the show's title", s["in_show_title"]), ("in its description", s["in_show_description"]),
                                                 ("in its categories", s["in_categories"])) if there])
               if s["in_show_title"] or s["in_show_description"] or s["in_categories"] else "") for s in f["subject"]]
    out.append(f"- Subject: {many(f['subject_episodes'], 'full episode')} with one of the words" + (f" ({md('; '.join(rows))})" if rows else ": no word was given to count"))
    apart = [f"{n} {words}" for n, words in ((sum(e["future"] for e in show["episodes"]), "dated after today"),
                                             (sum(e["type"] in ("trailer", "bonus") for e in show["episodes"]), "trailer or bonus"),
                                             (show["no_enclosure"], "with no enclosure, so no episode"), (sum(e["cut"] for e in show["episodes"]), "with a text that was cut")) if n]
    if apart:
        out.append(f"- Counted apart: {'; '.join(apart)}")
    if show["index_pulled"]:
        out.append(f"- The index last pulled the feed well on {show['index_pulled']}")
    if f["names"]:
        out.append(f"- Names, by tag or by the pattern of the title: {md(names_words(f['names']))}")
    if f["repeated_names"]:
        out.append(f"- Repeated names, likely a host or part of the show's name: {md(names_words(f['repeated_names']))}")
    hosts = unique(p["name"] for p in show["persons"] + [p for e in show["episodes"] for p in e["persons"]] if p["role"] in ("host", "co-host"))
    if hosts:
        out.append(f"- Tagged as host: {md(', '.join(hosts))}")
    for hit in show["person_hits"]:
        out.append(f"- {md(hit['name'])}: {md(hit['title'])} ({hit['date'] or 'no date'}), {hit['where']}"
                   + ("" if any(same_episode(hit, e) for e in show["episodes"]) else NOT_AMONG_READ))
    for hit in show["already_guest"]:
        out.append(f"- The guest's name {md(hit['name'])}: {hit['episode'] or ''} {md(hit['title'])} ({hit['date'] or 'no date'}), {hit['where']}"
                   + ("" if hit["episode"] or hit["where"] not in PLACES_OF_A_NAME else NOT_AMONG_READ))
    out += [f"- Note: {md(n)}" for n in show["notes"]]
    for page in show["pages"]:
        out.append(f"- Page {page['label']}: {md(page['url'])}, {many(page['words'], 'word')}, {many(page['forms'], 'form')}, {md(page_source(page))}, {PAGES_DIR}/{page_file(show, page)}")
    if show["route_lines"]:
        out += ["", "Lines on guests and contact:", ""]
        for r in show["route_lines"]:
            spread = f", in {many(r['episodes'], 'episode')}, newest {r['newest'] or 'no date'}" if r["episodes"] else ""
            page = next((p["url"] for p in show["pages"] if r["where"] == f"page:{p['label']}"), "")
            out.append(f"- [{r['kind']}] {r['where']}{spread}: \"{md(r['line'])}\". Addresses: {md(', '.join(r['addresses'])) or 'none beside it'}"
                       + (f". The page itself: {md(page)}" if page else ""))
    if show["audience_lines"]:
        out += ["", "The show's own words on its audience, which nobody checked:", ""]
        out += [f"- {r['where']}: \"{md(r['line'])}\"" for r in show["audience_lines"]]
    if show["episodes"]:
        out += [""] + md_table(["Episode", "Date", "Type", "Title", "Signs", "Names", "Subject words"], [
            [e["ref"].split("/")[1], (e["date"] or "no date") + (" (after today)" if e["future"] else ""), e["type"], e["title"], ", ".join(e["signs"]),
             ", ".join(unique(e["tagged"] + e["names"])), ", ".join(e["subject_words"])] for e in show["episodes"]])
    return out


def found_markdown(data: dict) -> str:
    shows = reading_order(read_shows(data))
    out = [f"# Found: podcasts on {md(data['guest']['subject'])}", "",
           f"Read on {data['today']}. {many(len(data['shows']), 'show')} found or given, {len(shows)} read, the latest {data['settings']['episodes']} episodes of each at most. "
           f"Subject words: {md(', '.join(data['settings']['words'])) or 'none'}.", "", "## Read this first", ""]
    out += [f"- {md(line)}" for line in first_lines(data)]
    out += ["", "## All shows that were read", "", "This is an order for reading, not a score. Active, slow, silent and the rhythm are this tool's own labels, worked out from dates. "
            "A guest sign is a hint, except for a person tag.", ""]
    out += md_table(["Show", "Title", "Status", "Latest", "Last 90 days", "Rhythm", "Guest signs", "Subject episodes", "Route lines"], [
        [s["id"], s["title"], s["figures"]["status"], s["figures"]["latest_date"] or "no date", in_window_words(s["figures"]), s["figures"]["rhythm"] or "not given",
         f"{s['figures']['guest_sign_episodes']} of {s['figures']['full_episodes_read']}", s["figures"]["subject_episodes"],
         ", ".join(unique(r["kind"] for r in s["route_lines"])) or "none"] for s in shows])
    for show in shows:
        out += show_section(show)
    return "\n".join(out) + "\n"


MADE_FILE_RE = re.compile(r"s\d+(?:\.[a-z0-9-]+)?\.txt")


def clear_texts(folder: str, name: str, keep: set[str]) -> None:
    """Take away texts of this tool that no longer belong to the run. Other files stay."""
    path = os.path.join(folder, name)
    for file in os.listdir(path) if os.path.isdir(path) else []:
        if MADE_FILE_RE.fullmatch(file) and file not in keep:
            os.remove(os.path.join(path, file))


def save_run(folder: str, data: dict) -> None:
    """Everything that was read so far, in its three forms."""
    texts = {SHOWS_DIR: {f"{s['id']}.txt": show_text(s) for s in read_shows(data)},
             PAGES_DIR: {page_file(s, p): page_text(p) for s in data["shows"] for p in s["pages"]}}
    for name, files in texts.items():
        clear_texts(folder, name, set(files))
        if files:
            os.makedirs(os.path.join(folder, name), exist_ok=True)
        for file, text in files.items():
            save_text(os.path.join(folder, name, file), text)
    save_json(os.path.join(folder, SHOWS_FILE), data)
    save_text(os.path.join(folder, FOUND_MD), found_markdown(data))


# ---------------------------------------------------------------------------
# A later run
# ---------------------------------------------------------------------------

def blank_row(show: dict) -> dict:
    ended = show["dead"] or (show["state"] == READ and show["figures"]["status"] == "ended")
    return {"show": show["id"], "title": show["title"], "skip": show["skip"], "decision": "drop" if ended else "", "order": None, "drop_reason": "ended" if ended else "",
            "fit": "", "fit_episodes": [], "takes_guests": "", "guests": [], "host": "", "route": {"kind": "", "words": "", "where": "", "address": ""},
            "angle": "", "angle_episodes": [], "audience_words": "", "audience_where": "", "note": ""}


def route_marks(show: dict) -> list[str]:
    """What a later run compares: the route lines of the feed with their addresses."""
    return sorted({" ".join([r["kind"], key_of(r["line"])] + sorted(map(address_key, r["addresses"]))) for r in show.get("route_lines", []) if not r["where"].startswith("page:")})


def load_previous(folder: str, out: str) -> dict:
    """What a later run needs of an earlier one, so that the earlier folder is not needed again."""
    if os.path.abspath(folder) == os.path.abspath(out):
        raise InputProblem("--previous and --out name the same folder. Give the new run a folder of its own.")
    data, chosen = load_shows(folder), load_list(folder)
    rows = {r.get("show"): r for r in chosen["shows"] if isinstance(r, dict)}
    shows = [{"id": s["id"], "title": s["title"], "podcast_guid": s["podcast_guid"], "feed_id": s["feed_id"], "keys": sorted({feed_key(s["feed_url"]), feed_key(s["given"])} - {""}),
              "state": s["state"], "status": s["figures"]["status"] if s["state"] == READ else "", "latest_date": s["figures"]["latest_date"] if s["state"] == READ else "",
              "episodes": [{k: e[k] for k in ("ref", "guid", "title", "date")} for e in s["episodes"]], "routes": route_marks(s), "row": rows.get(s["id"], {}),
              "site": s["site"], "pages": s["pages"]} for s in data["shows"]]
    return {"read_on": data["today"], "shows": shows, "ask": chosen.get("ask") if isinstance(chosen.get("ask"), list) else [],
            "notes": chosen.get("notes") if isinstance(chosen.get("notes"), str) else ""}


def match_previous(shows: list[dict], previous: dict) -> None:
    """Notes in each earlier show which show of this run it is: by podcast:guid, else by feed number, else by address."""
    for earlier in previous["shows"]:
        tests = (lambda s: s["podcast_guid"] and s["podcast_guid"] == earlier["podcast_guid"], lambda s: s["feed_id"] and s["feed_id"] == earlier["feed_id"],
                 lambda s: {feed_key(s["feed_url"]), feed_key(s["given"])} & set(earlier["keys"]))
        taken = {e.get("now") for e in previous["shows"]}
        earlier["now"] = next((s["id"] for test in tests for s in shows if test(s) and s["id"] not in taken), "")


def earlier_show(data: dict, show_id: str) -> dict | None:
    return next((e for e in (data["previous"] or {"shows": []})["shows"] if e["now"] == show_id), None)


def new_episodes(show: dict, earlier: dict) -> list[dict]:
    """Episodes that the earlier run did not have and that are not older than its latest one."""
    newest = max((e["date"] for e in earlier["episodes"]), default="")
    return [e for e in show["episodes"] if e["date"] >= newest and e["date"] and not e["future"] and not any(same_episode(e, o) for o in earlier["episodes"])]


def carried_row(show: dict, earlier: dict) -> tuple[dict, list[str]]:
    """(the agent's row of last time with its references moved, what was taken out)."""
    row, old, lost = blank_row(show), earlier["row"], []
    ended = row["decision"] == "drop"

    def moved(ref: str, field: str) -> str:
        was = next((e for e in earlier["episodes"] if e["ref"] == ref), None)
        now = next((e["ref"] for e in show["episodes"] if was and same_episode(e, was)), "")
        if not now:
            lost.append(f"the reference {ref} of last time ({was['title'] if was else 'unknown'}) in `{field}` is no longer among the episodes read and was taken out")
        return now
    for name, blank in row.items():
        if name not in ("show", "title", "skip") and (isinstance(old.get(name), type(blank)) or (name == "order" and isinstance(old.get(name), int))):
            row[name] = old[name]
    for name in ("fit_episodes", "angle_episodes"):
        row[name] = [ref for ref in (moved(ref, name) for ref in row[name] if isinstance(ref, str)) if ref]
    guests = [(dict(g), moved(g["episode"], "guests")) for g in row["guests"] if isinstance(g, dict) and isinstance(g.get("episode"), str)]
    row["guests"] = [{**g, "episode": ref} for g, ref in guests if ref]
    row["route"] = {**row["route"]}
    if "/" in str(row["route"].get("where")):
        row["route"]["where"] = moved(row["route"]["where"], "route.where")
    if "/" in row["audience_where"]:
        row["audience_where"] = moved(row["audience_where"], "audience_where")
    if ended:
        row.update(decision="drop", drop_reason="ended", order=None)
    return row, lost


def carry_over(data: dict) -> list[dict]:
    """Rows for 03_shortlist.json. A row that needs another look gets `read_again` false, and the show says why."""
    rows = []
    for show in data["shows"]:
        earlier = earlier_show(data, show["id"])
        if not earlier or show["state"] != READ or not earlier["row"].get("decision") or earlier["row"].get("skip"):
            rows.append(blank_row(show))
            continue
        row, because = carried_row(show, earlier)
        if show["figures"]["status"] != earlier["status"]:
            because.append(f"its status was {earlier['status']} and is {show['figures']['status']}")
        if route_marks(show) != earlier["routes"]:
            because.append("its lines on guests and contact changed")
        if because:
            row["read_again"] = False
        show.update(carried=True, read_again_because=because)
        rows.append(row)
    return rows


def since_rows(data: dict) -> list[dict]:
    """One row a show: what changed since the earlier run."""
    rows = []
    for show in data["shows"]:
        earlier, row = earlier_show(data, show["id"]), {"show": show["id"], "title": show["title"], "new_episodes": None, "note": ""}
        if not earlier:
            row["change"] = "new in this run"
        elif show["state"] != READ:
            row.update(change="not read this time", now=show["state"], note=show["reason"])
            if earlier["row"].get("decision"):
                row["note"] += ". The row of last time stays in the earlier folder"
        elif earlier["state"] != READ:
            row.update(change="new in this run", note="it was found last time and not read")
        else:
            came, changes = new_episodes(show, earlier), []
            changes += ["new episodes"] if came else []
            if show["figures"]["status"] != earlier["status"]:
                changes.append("status changed")
                row.update(before=earlier["status"], now=show["figures"]["status"])
            changes += ["route lines changed"] if route_marks(show) != earlier["routes"] else []
            row.update(change="; ".join(changes) or "unchanged", new_episodes=len(came))
        rows.append(row)
    rows += [{"show": "", "title": e["title"], "change": "not in this run", "before": e["status"] or e["state"]} for e in data["previous"]["shows"] if not e["now"]]
    return rows


# ---------------------------------------------------------------------------
# collect
# ---------------------------------------------------------------------------

def prepare_folder(out: str, force: bool, clear: bool) -> str:
    """Check the folder of a new run and, with `clear`, make room in it. Returns the name an earlier 03_shortlist.json is kept under."""
    if os.path.exists(out) and not os.path.isdir(out):
        raise InputProblem(f"{out} is a file, not a folder.")
    if os.path.isdir(out) and os.listdir(out) and not force:
        raise InputProblem(f"{out} is not empty. Choose another folder, or pass --force to collect again in this one.")
    if not clear:
        return ""
    os.makedirs(out, exist_ok=True)
    for name in MADE_BY_TOOL:
        if os.path.exists(os.path.join(out, name)):
            os.remove(os.path.join(out, name))
    clear_texts(out, SHOWS_DIR, set())
    clear_texts(out, PAGES_DIR, set())
    path, number = os.path.join(out, LIST_FILE), 1
    if not os.path.exists(path):
        return ""
    while os.path.exists(os.path.join(out, f"03_shortlist.old-{number}.json")):
        number += 1
    os.replace(path, os.path.join(out, f"03_shortlist.old-{number}.json"))
    return f"03_shortlist.old-{number}.json"


def checked_pace(args) -> None:
    if not (math.isfinite(args.delay) and args.delay >= MIN_DELAY):
        raise InputProblem(f"--delay {args.delay} is too short. {num(MIN_DELAY)} second is the least, because the hosts belong to someone else.")
    if not (math.isfinite(args.timeout) and args.timeout > 0):
        raise InputProblem("--timeout must be above 0 seconds.")


def web_address(text: str, option: str) -> str:
    address = normalize_url(text if re.match(r"https?://", text.strip(), re.IGNORECASE) else "")
    if not address:
        raise InputProblem(f"{option} {text} is not a web address. Give it in full, such as https://www.example.com/feed.xml.")
    return address


def read_feeds_file(path: str) -> list[str]:
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            lines = [line.strip() for line in f]
    except OSError as e:
        raise InputProblem(f"Cannot read {path}: {e.strerror}. Give a text file with one feed address on each line.") from None
    return [line for line in lines if line and not line.startswith("#")]


def read_choices(args) -> tuple[dict, list[tuple[str, str]], dict]:
    """(settings, feeds, words for the API) from the command line, or a one-line reason why they cannot be used."""
    asked = {name: unique(collapse(v) for v in getattr(args, name) if v.strip()) for name in ("term", "title", "peer", "me", "word")}
    for name, most in (("term", MAX_TERMS), ("title", MAX_TITLES), ("peer", MAX_PEERS), ("me", MAX_ME), ("word", MAX_WORDS)):
        if len(asked[name]) > most:
            raise InputProblem(f"{len(asked[name])} times --{name} is too many. This tool takes {most} at most. The limit is its own choice.")
    if not collapse(args.subject):
        raise InputProblem("--subject is empty. Write one line on what the guest talks about.")
    for name, value, most in (("--max-shows", args.max_shows, MAX_SHOWS), ("--episodes", args.episodes, MAX_EPISODES)):
        if not 1 <= value <= most:
            raise InputProblem(f"{name} {value} is out of range. Give a number from 1 to {most}.")
    feeds = [("feed", web_address(url, "--feed")) for url in args.feed]
    if args.feeds_file:
        feeds += [("feed", web_address(url, f"{args.feeds_file}:")) for url in read_feeds_file(args.feeds_file)]
    for path in args.feed_file:
        if not os.path.isfile(path):
            raise InputProblem(f"Cannot read {path}: there is no such file. Save the feed from a browser and give that file.")
        feeds.append(("feed file", path))
    if len(feeds) > MAX_FEEDS:
        raise InputProblem(f"{len(feeds)} feeds are too many. This tool reads {MAX_FEEDS} at most in one run.")
    if not feeds and not (asked["term"] or asked["title"] or asked["peer"]):
        raise InputProblem("Nothing says where to look. Give at least one --term, --title, --peer, --feed, --feeds-file or --feed-file.")
    lang = unique(code.strip().lower().replace("_", "-") for code in args.lang)
    for code in lang:
        if not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]+)*", code):
            raise InputProblem(f"--lang {code} is not a language code. Write it as en or en-us.")
    settings = {"words": unique_words(asked["term"] + asked["word"]), "me": unique_words(asked["me"] + [collapse(args.guest)]), "lang": lang,
                "max_shows": args.max_shows, "episodes": args.episodes}
    return settings, feeds, asked


def unique_words(words: list[str]) -> list[str]:
    """Each word once, whatever its case."""
    known: dict[str, str] = {}
    for word in words:
        if word:
            known.setdefault(key_of(word), word)
    return list(known.values())


def cmd_collect(args, tools) -> int:
    checked_pace(args)
    settings, feeds, asked = read_choices(args)
    today = day(args.today, tools.now().astimezone(timezone.utc).date())
    previous = load_previous(args.previous, args.out) if args.previous else None
    prepare_folder(args.out, args.force, clear=False)
    finder = None
    if asked["term"] or asked["title"] or asked["peer"]:
        try:
            finder = Finder(podcastindex.PodcastIndex(fetch=tools.api_fetch, clock=lambda: tools.now().timestamp(), sleep=tools.sleep))
        except podcastindex.MissingKey as e:
            raise InputProblem(str(e)) from None
        print("Asking the Podcast Index, one call at a time.", flush=True)
        for name in ("term", "title"):
            for value in asked[name]:
                finder.by_feeds(name, value)
        for name in ("peer", "me"):
            for value in asked[name]:
                finder.by_person(name, value)
    web = Web(tools.fetch, tools.sleep, args.delay, args.timeout)
    users, notes = read_user_feeds(web, feeds, settings, today)
    shows = gather_shows(finder, users, settings, today)
    if finder and finder.stopped:
        notes.insert(0, f"The run stopped asking the API: {finder.stopped}.")
    for number, show in enumerate(shows, 1):
        show["id"] = f"s{number:02d}"
        show["title"] = show["title"] or show["feed_url"] or show["given"]
        show["skip"] = "" if show["state"] == READ else f"{show['state']}: {show['reason']}"
        show["me_hits"] = [{k: h[k] for k in ("name", "title", "date", "guid", "where")} for h in finder.me_hits if h["feed_id"] == show["feed_id"]] if finder else []
    moment = tools.now()
    mark = json.dumps([moment.isoformat(), today, [(s["feed_url"], s["feed_id"], s["state"], len(s["episodes"])) for s in shows]])
    known_feeds = {s["feed_id"] for s in shows}
    data = {"tool": TOOL, "version": VERSION, "today": today, "made_at": moment.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "fingerprint": hashlib.sha1(mark.encode("utf-8", "replace")).hexdigest()[:16], "guest": {"name": collapse(args.guest), "subject": collapse(args.subject)},
            "settings": settings, "calls": finder.api.calls_line() if finder else "", "requests": web.requests, "searches": finder.searches if finder else [], "notes": notes,
            "me_elsewhere": [h for h in finder.me_hits if h["feed_id"] not in known_feeds] if finder else [], "shows": shows, "previous": previous, "since": None}
    if previous:
        match_previous(shows, previous)
        for earlier in previous["shows"]:
            pages, site = earlier.pop("pages"), earlier.pop("site")
            show = next((s for s in shows if s["id"] == earlier["now"] and s["state"] == READ), None)
            if show and (pages or site["state"]):
                show.update(pages=[{**p, "carried": True} for p in pages], site=site)
    for show in shows:
        count_show(show, data)
    rows = carry_over(data)
    if previous:
        data["since"] = since_rows(data)
    kept = prepare_folder(args.out, args.force, clear=True)
    save_run(args.out, data)
    save_json(os.path.join(args.out, LIST_FILE), {"run": {"fingerprint": data["fingerprint"], "made": today}, "guest": data["guest"], "shows": rows,
                                                 "ask": previous["ask"] if previous else [], "notes": previous["notes"] if previous else ""})
    if previous:
        save_csv(os.path.join(args.out, SINCE_CSV), data["since"], SINCE_COLUMNS)
    if kept:
        print(f"The earlier {LIST_FILE} is kept as {kept}.")
    print(f"{many(len(shows), 'show')} found or given, {len(read_shows(data))} read. {data['calls']}".rstrip())
    print(f"{many(web.requests, 'request')} to feeds. Saved in {args.out}: " + ", ".join([SHOWS_FILE, SHOWS_DIR + "/", FOUND_MD, LIST_FILE] + ([SINCE_CSV] if previous else [])))
    print(f"Next: read {FOUND_MD}, give each show a first decision in {LIST_FILE}, then run routes.")
    return 0


# ---------------------------------------------------------------------------
# routes and look: pages of a show
# ---------------------------------------------------------------------------

LINK_CHOICES = (("guest", ("guest", "pitch", "be-on", "apply")), ("contact", ("contact",)), ("about", ("about", "faq")))
FILE_RE = re.compile(r"\.(?:pdf|jpe?g|png|gif|svg|webp|zip|mp3|m4a|mp4|xml|rss|json)$", re.IGNORECASE)


def make_page(label: str, source: str, url: str, read_on: str, html_text: str | None = None, text: str = "", note: str = "") -> dict:
    """Everything kept of one page or one look."""
    page = HtmlText(html_text, url or None, with_forms=True) if html_text is not None else None
    lines = page.lines if page else [collapse(UNSEEN_SIGNS_RE.sub("", line)) for line in text.splitlines()]
    lines, was_cut = cut_lines([line for line in lines if line], MAX_LOOK_CHARS)
    words = sitecrawl.count_words(" ".join(without_links(line) for line in lines if not line.startswith("[form:")))[0]
    return {"label": label, "source": source, "url": url, "read_on": read_on, "note": note, "carried": False, "forms": page.forms if page else 0, "words": words, "cut": was_cut,
            "text_hash": sitecrawl.hash_text("\n".join(lines)), "needs_script": script_signs(page, words) if page else [], "lines": lines}


def script_signs(page: HtmlText, words: int) -> list[str]:
    """Signs that a script draws the text of a page."""
    signs = [f"only {many(words, 'word')} in the HTML"] if words < THIN_WORDS else []
    for node in sitecrawl._elements(page.root, frozenset()):
        if node.tag == "div" and node.get("id") in sitecrawl.APP_ROOT_IDS and not sitecrawl._text_of(node):
            signs.append(f"the element with the id {node.get('id')} is empty")
        elif node.tag == "noscript" and sitecrawl.NEEDS_JS_RE.search(sitecrawl._text_of(node, frozenset(["script", "style"]))):
            signs.append("a noscript text asks for JavaScript")
    return unique(signs)


def choose_links(links: list[tuple[str, str]], home: str, read: set[str], room: int) -> list[tuple[str, str]]:
    """(label, address) of the links to read next: one on guests, then one on contact, then one on the show."""
    chosen: list[tuple[str, str]] = []
    own = [(a.split("#")[0], words) for a, words in links if a.startswith("http") and bare_host(a) == bare_host(home) and not FILE_RE.search(urlsplit(a).path)]
    for label, signs in LINK_CHOICES:
        fitting = [(a, words) for a, words in own if address_key(a) not in read and any(s in f"{words} {urlsplit(a).path}".lower() for s in signs)]
        if label == "guest":        # "Be a guest" before "Our guests", which is often a list of past ones
            fitting.sort(key=lambda link: not (GUEST_CUES_RE.search(plain(link[1])) or any(s in f"{link[1]} {urlsplit(link[0]).path}".lower() for s in signs[1:])))
        if fitting and len(chosen) < room:
            chosen.append((label, fitting[0][0]))
            read.add(address_key(fitting[0][0]))
    return chosen


class SiteReader:
    """Reads at most three pages of a show's site."""

    def __init__(self, web: Web, show: dict, today: str):
        self.web, self.show, self.today = web, show, today
        self.pages: list[dict] = []
        self.said: list[str] = []
        self.links: list[tuple[str, str]] = []

    def read(self, label: str, url: str) -> dict:
        """One page. Returns the answer with its state."""
        answer = self.web.open(url, same_host=True)
        if answer["state"] == READ:
            response = answer["response"]
            kind = response.content_type
            if not (kind in sitecrawl.HTML_TYPES or (not kind and sitecrawl.HTML_START_RE.match(response.body[:1000].decode("utf-8", "replace")))):
                answer.update(state=NOT_A_PAGE, reason=f"the answer is {kind or 'of an unknown kind'}, not a web page")
        if answer["state"] == READ:
            html_text = sitecrawl.decode_html(response.body, response.headers.get("content-type", ""))[0]
            page = make_page(label, "fetched", answer["url"], self.today, html_text)
            page["asked"] = url
            self.pages.append(page)
            if label == "home":
                self.links = HtmlText(html_text, answer["url"]).links
            if page["needs_script"]:
                answer.update(state=NEEDS_SCRIPT, reason="; ".join(page["needs_script"]))
        elif answer["state"] in (CLOSED, REFUSED):
            self.show["site"]["closed"] = unique(self.show["site"]["closed"] + [url, answer["url"]])
        self.said.append(f"{label} {answer['state']}" + (f" ({answer['reason']})" if answer["reason"] else ""))
        return answer

    def read_home(self) -> None:
        """The home page, then up to two pages that it links to, as far as three pages reach."""
        show, room = self.show, MAX_SITE_PAGES - len(self.said) - 1
        if not show["site_url"]:
            show["site"].update(state=NO_SITE, reason="the feed names no website")
            self.said.append(NO_SITE)
            return
        answer = self.read("home", show["site_url"])
        show["site"].update(state=answer["state"], reason=answer["reason"], url=answer["url"])
        if answer["state"] in (READ, NEEDS_SCRIPT):
            read = {address_key(a) for p in self.pages for a in (p["url"], p["asked"])}
            for label, url in choose_links(self.links, answer["url"], read, min(room, 2)):
                if self.read(label, url)["state"] == REFUSED:
                    break


def find_show(data: dict, show_id: str) -> dict:
    show = next((s for s in data["shows"] if s["id"] == show_id.strip().lower()), None)
    if show is None:
        raise InputProblem(f"There is no show {show_id} in this run. Its shows go from s01 to {data['shows'][-1]['id'] if data['shows'] else 's00'}, see {FOUND_MD}.")
    if show["state"] != READ:
        raise InputProblem(f"{show['id']} {show['title']} was not read ({show['state']}: {show['reason']}), so its pages are of no use yet. "
                           + NEXT_STEP.get(show["state"], "Collect again with its feed address to read it."))
    return show


def read_page_options(data: dict, options: list[str]) -> dict[str, list[str]]:
    """The addresses given with --page, by show."""
    pages: dict[str, list[str]] = {}
    for option in options:
        show_id, sign, url = option.partition("=")
        if not sign:
            raise InputProblem(f'--page {option} is not in the form "s01=https://www.example.com/guests".')
        pages.setdefault(find_show(data, show_id)["id"], []).append(web_address(url, "--page"))
    return {show_id: unique(urls) for show_id, urls in pages.items()}


def choose_shows(args, data: dict, chosen: dict, pages: dict) -> list[dict]:
    """The shows named with --show or --page, else those with the decision pitch or later."""
    ids = [find_show(data, show_id)["id"] for show_id in args.show]
    if not ids and not pages:
        ids = [r.get("show") for r in chosen["shows"] if isinstance(r, dict) and r.get("decision") in ("pitch", "later")]
        if not ids:
            raise InputProblem(f"No show in {LIST_FILE} has the decision pitch or later yet. Decide first, or name a show with --show.")
    return [s for s in data["shows"] if s["id"] in [*ids, *pages] and s["state"] == READ]


def read_routes(web: Web, show: dict, given: list[str], home_too: bool, again: bool, today: str) -> str:
    """Read pages of one show and store them. Returns what happened, for the screen."""
    before = [p for p in show["pages"] if p["source"] == "fetched"]
    if not again and not given and (before or show["site"]["state"] in (CLOSED, REFUSED)):
        return "its site was read before. Pass --again to read it anew" if before else f"its site is {show['site']['state']}. Pass --again to ask once more"
    reader = SiteReader(web, show, today)
    if again:
        show["site"] = {"state": "", "reason": "", "url": "", "closed": []}
        given = unique(given + [p["asked"] for p in before if p["label"].startswith("given")])[:MAX_SITE_PAGES - 1]
    kept = [] if again else [p for p in before if p["asked"] not in given]
    taken = {p["label"] for p in kept}
    for url in given:
        label = next(name for name in ["given"] + [f"given-{n}" for n in range(2, 9)] if name not in taken)
        taken.add(label)
        answer = reader.read(label, url)
        if not show["site"]["state"]:
            show["site"].update(state=answer["state"], reason=answer["reason"], url=answer["url"])
    if again or home_too or not given:
        reader.read_home()
    if again and not reader.pages and before:
        return ", ".join(reader.said) + ". Nothing new could be read, so the earlier pages stay"
    if again and show["carried"] and {p["label"]: p["text_hash"] for p in before} != {p["label"]: p["text_hash"] for p in reader.pages}:
        show["read_again_because"] = unique(show["read_again_because"] + ["a page of its site changed"])
    fresh = {p["label"] for p in reader.pages}
    show["pages"] = [p for p in show["pages"] if p["label"] not in fresh and (p["source"] != "fetched" or p in kept)] + reader.pages
    return ", ".join(reader.said)


def cmd_routes(args, tools) -> int:
    checked_pace(args)
    today = day(args.today, tools.now().astimezone(timezone.utc).date())
    data, chosen = load_shows(args.out), load_list(args.out)
    pages = read_page_options(data, args.page)
    shows = choose_shows(args, data, chosen, pages)
    for show in shows:
        stored = [p for p in show["pages"] if p["source"] == "fetched" and p["asked"] not in pages.get(show["id"], [])]
        if len(pages.get(show["id"], [])) + (0 if args.again else len(stored)) > MAX_SITE_PAGES:
            raise InputProblem(f"{show['id']} {show['title']} would have more than {MAX_SITE_PAGES} pages, and this tool reads no more of one site. Pass --again with --page: "
                               "it then reads the page you name, the home page and one more instead of the pages it has.")
        for url in pages.get(show["id"], []):
            if show["site"]["state"] == REFUSED and bare_host(url) == bare_host(show["site"]["url"]) and not args.again:
                raise InputProblem(f"{show['id']} {show['title']}: its site refused this tool ({show['site']['reason']}), so nothing more is asked of it. {NEXT_STEP[REFUSED]}")
    web = Web(tools.fetch, tools.sleep, args.delay, args.timeout)
    named_ids = {s.strip().lower() for s in args.show}
    for show in shows:
        had = list(show["read_again_because"])
        said = read_routes(web, show, pages.get(show["id"], []), show["id"] in named_ids, args.again, today)
        count_show(show, data)
        if show["read_again_because"] != had:
            for row in chosen["shows"]:
                if isinstance(row, dict) and row.get("show") == show["id"]:
                    row["read_again"] = False
        found = Counter(r["kind"] for r in show["route_lines"])
        print(f"  {show['id']} {show['title']}: {said}. Lines stored so far: " + (", ".join(f"{n} {kind}" for kind, n in found.items()) or "none"), flush=True)
    data["requests"] += web.requests
    save_run(args.out, data)
    save_json(os.path.join(args.out, LIST_FILE), chosen)
    print(f"{many(web.requests, 'request')} to sites. Saved in {args.out}: {SHOWS_FILE}, {PAGES_DIR}/, {FOUND_MD}")
    print(f"Next: do the looks that {FOUND_MD} asks for, then fill in {LIST_FILE}.")
    return 0


def read_look_file(path: str) -> tuple[bytes, str]:
    """(bytes, text) of a look."""
    try:
        with open(path, "rb") as f:
            body = f.read()
    except OSError as e:
        raise InputProblem(f"Cannot read {path}: {e.strerror}. Save what was seen as plain text or as HTML and give that file.") from None
    if body.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = body.decode("utf-16", "replace")
        return text.encode("utf-8"), text
    if b"\x00" in body[:4096]:
        raise InputProblem(f"{path} is no text file. Save what was seen as plain text or as HTML.")
    try:
        return body, body.decode("utf-8-sig")
    except UnicodeDecodeError:
        return body, body.decode("cp1252", "replace")


def cmd_look(args, tools) -> int:
    data = load_shows(args.out)
    show, label = find_show(data, args.show), args.label.strip().lower()
    if not re.fullmatch(r"[a-z0-9-]{1,20}", label):
        raise InputProblem(f"--label {args.label} cannot be used. Give 1 to 20 letters, digits and hyphens, such as guest-page.")
    site = show["site"]
    url = web_address(args.url, "--url") if args.url else site["url"] or show["site_url"]
    if args.seen_in == "browser":
        same = not url or bare_host(url) == bare_host(site["url"] or show["site_url"])
        if (site["state"] in (CLOSED, REFUSED) and same) or address_key(url) in map(address_key, site["closed"]):
            raise InputProblem(f"{show['id']} {show['title']}: its site said no to tools ({site['state'] or 'closed'}{': ' + site['reason'] if site['reason'] else ''}), and a browser that an "
                               "agent drives is a tool. A person may open the page and save what they see. Store that with --seen-in owner.")
    today = day(args.today, tools.now().astimezone(timezone.utc).date())
    seen_on = day(args.seen_on, date.min, "--seen-on") if args.seen_on else today
    if seen_on > today:
        raise InputProblem(f"--seen-on {seen_on} is later than {today}. Give the day on which the page was seen.")
    body, text = read_look_file(args.file)
    is_html = args.file.lower().endswith((".html", ".htm")) or text.lstrip().startswith("<")
    page = make_page(label, args.seen_in, url, seen_on, sitecrawl.decode_html(body)[0] if is_html else None, text, collapse(args.note))
    if not page["lines"]:
        raise InputProblem(f"{args.file} holds no text. Nothing was stored.")
    replaced = any(p["label"] == label for p in show["pages"])
    show["pages"] = [p for p in show["pages"] if p["label"] != label] + [page]
    count_show(show, data)
    save_run(args.out, data)
    print(f"{show['id']} {show['title']}: page {label} stored, {many(page['words'], 'word')}, {page_source(page)}.{' It replaces the earlier page with this label.' if replaced else ''}")
    if args.seen_in == "browser" and not site["state"]:
        print("Note: routes has not read this site, so its robots.txt was not checked. Run routes for a show before you open its site in a browser.")
    lines = [r for r in show["route_lines"] if r["where"] == f"page:{label}"]
    print(f"Lines on guests and contact on it: {len(lines)}. See {FOUND_MD} and {PAGES_DIR}/{page_file(show, page)}.")
    return 0


# ---------------------------------------------------------------------------
# finalize: numbers in the agent's sentences
# ---------------------------------------------------------------------------

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
REF_RE = re.compile(r"\bs\d+(?:/e\d+)?\b", re.IGNORECASE)
ISO_DATE_RE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
NUMBER_RE = re.compile(r"(?<![^\W_])(\d+(?:[.,]\d+)*)([^\W\d_]*)")      # not the 2 of "B2B"
BIG_WORDS = {"k": 1000, "thousand": 1000, "m": 1_000_000, "million": 1_000_000, "billion": 1_000_000_000}

# A figure on the audience is a number beside an audience word, with nothing but these words between them. This tool's choice.
FIGURE_WORDS = ("hundred", "hundreds", "thousand", "thousands", "million", "millions", "billion", "billions", "dozen", "dozens")      # a number with no digit
WORDS_AFTER_NUMBER = ("of", "monthly", "weekly", "daily", "yearly", "annual", "total", "unique", "active", "loyal", "new", "paying", "paid", "regular", "email",
                      "newsletter", "podcast")                                                      # "1.2 million monthly downloads". This tool's choice
WORDS_BEFORE_NUMBER = ("of", "over", "about", "around", "above", "nearly", "almost", "roughly", "some", "more", "than", "is", "are", "at", "reached", "reaches",
                       "passed", "exceeds", "to", "up", "count", "number", "total")                 # "an audience of 40,000". This tool's choice
MOST_AFTER_NUMBER, MOST_BEFORE_NUMBER = 2, 3                                                        # how many of them. This tool's choice


def audience_figure_pattern() -> re.Pattern:
    """A number and then an audience word, or an audience word and then a number. Any sign between the two but a space ends the shape."""
    def one(words) -> str:
        return "(?:" + "|".join(words) + ")"
    digits = (r"(?<![^\W_])(?<!\d[.,])(?:\d{1,3}(?: \d{3})+|\d+(?:[.,]\d+)*)(?:\s?(?:k|m|thousand|million|billion))?(?![^\W_]|[.,]\d)[%+]?")
    number = rf"(?:{digits}|\b{one(FIGURE_WORDS)}\b)"
    audience = rf"\b{one(AUDIENCE_WORDS)}\b"
    return re.compile(rf"{number}(?:\s+{one(WORDS_AFTER_NUMBER)}){{0,{MOST_AFTER_NUMBER}}}\s+{audience}"
                      rf"|{audience}(?:\s+{one(WORDS_BEFORE_NUMBER)}){{0,{MOST_BEFORE_NUMBER}}}\s+{number}", re.IGNORECASE)


AUDIENCE_FIGURE_RE = audience_figure_pattern()


def readings(digits: str, unit: str) -> set[float]:
    """What a written number may mean: "1,200" is 1200, "10.5" is 10.5, "20k" is 20000."""
    texts = {digits.replace(",", ""), digits.replace(".", "").replace(",", ".")} if re.search(r"[.,]", digits) else {digits}
    values = set()
    for text in texts:
        try:
            values.add(float(text) * BIG_WORDS.get(unit.lower(), 1))
        except ValueError:
            pass
    return values


def numbers_in(text: str) -> list[tuple[str, set[float]]]:
    """(the number as written, its readings). Ordinals such as 3rd and digits inside a word are no numbers."""
    found = []
    for m in NUMBER_RE.finditer(plain(text)):
        unit = m.group(2)
        if unit.lower() in ("st", "nd", "rd", "th"):
            continue
        after = re.match(r"\s+(thousand|million|billion)\b", plain(text)[m.end():], re.IGNORECASE)
        found.append((m.group(0) + (after.group(0) if after else ""), readings(m.group(1), after.group(1) if after else unit)))
    return found


def written_dates(days: set[str]) -> re.Pattern | None:
    """The known dates as a person writes them: 3 December 2026, Dec 3, 2026, 3 December."""
    forms = set()
    for text in days:
        when = date.fromisoformat(text)
        for month in (MONTHS[when.month - 1], MONTHS[when.month - 1][:3]):
            forms |= {f"{when.day} {month}(?:,? {when.year})?", f"{month} {when.day}(?:,? {when.year})?", f"{month} {when.year}"}
    return re.compile(r"(?<!\w)(?:" + "|".join(sorted(forms, key=len, reverse=True)) + r")(?!\w)", re.IGNORECASE) if forms else None


def numbers_known(show: dict, row: dict, data: dict) -> tuple[set[float], set[str]]:
    """(numbers, dates) that a sentence on a show may hold: from its stored text and from what the tool worked out."""
    f, episodes = show["figures"], show["episodes"]
    texts = [show["title"], show["author"], *show["categories"], *show["description"], *(line for p in show["pages"] for line in p["lines"])]
    texts += [text for e in episodes for text in (e["title"], *e["text"], *(p["name"] for p in e["persons"]))]
    numbers = {value for text in texts for _, values in numbers_in(without_addresses(text)) for value in values}
    figures = [f[k] for k in ("days_since_latest", "in_last_90_days", "gaps_measured", "median_gap_days", "shortest_gap_days", "longest_gap_days",
                              "full_episodes_read", "guest_sign_episodes", "guest_sign_percent", "subject_episodes")]
    figures += [RECENT_DAYS, len(episodes), data["settings"]["episodes"], show["items_read"], show["no_enclosure"], show["index_episodes"], *f["by_kind"].values()]
    figures += [n for s in f["subject"] for n in (s["episodes_in_title"], s["episodes_in_title_or_text"])]
    figures += [len(r["episodes"]) for r in f["names"] + f["repeated_names"]] + [r["episodes"] for r in show["route_lines"]]
    figures += [len(row[k]) for k in ("fit_episodes", "angle_episodes", "guests") if isinstance(row.get(k), list)]
    figures += [n for e in episodes for n in (whole(e["number"]), whole(e["season"]), round(e["duration"] / 60) if e["duration"] else None)]
    dates = {d for d in [data["today"], show["read_on"], *(e["date"] for e in episodes), *(p["read_on"] for p in show["pages"])] if d}
    numbers |= {float(n) for n in figures if n is not None} | {float(d[:4]) for d in dates}
    return numbers, dates


# ---------------------------------------------------------------------------
# finalize: the checks
# ---------------------------------------------------------------------------

ROW_FIELDS = {"decision": str, "drop_reason": str, "fit": str, "fit_episodes": list, "takes_guests": str, "guests": list, "host": str, "route": dict, "angle": str,
              "angle_episodes": list, "audience_words": str, "audience_where": str, "note": str}
FIXED_FIELDS = ("show", "title", "skip")
HOSTS_BETWEEN_RE = re.compile(r"\s*,\s*(?:(?:and|&)\s+)?|\s+(?:and|&)\s+", re.IGNORECASE)      # between two names in `host`
PLACE_HELP = "Write show, an episode such as s01/e02, or page: with the label of a stored page"


class ListCheck:
    """Reads 03_shortlist.json against 01_shows.json and keeps every problem, so that all can be mended at once."""

    def __init__(self, chosen: dict, data: dict):
        self.chosen, self.data = chosen, data
        self.problems: list[str] = []
        self.shows = {s["id"]: s for s in data["shows"]}
        self.rows: dict[str, dict] = {}
        run = chosen.get("run")
        if not isinstance(run, dict) or run.get("fingerprint") != data["fingerprint"]:
            self.problems.append(f"The fingerprint in `run` is not the one of this run, so {LIST_FILE} belongs to another run or was changed. Put back "
                                 f"\"{data['fingerprint']}\" if the rows are for this run, or run collect again")
            return
        self._check_frame()
        self._check_rows()
        self._check_orders()

    def _check_frame(self) -> None:
        chosen, data = self.chosen, self.data
        for name in sorted(set(chosen) - {"run", "guest", "shows", "ask", "notes"}):
            self.problems.append(f"Unknown field `{name}` at the top of {LIST_FILE}. Take it out")
        for name, right in (("run", {"fingerprint": data["fingerprint"], "made": data["today"]}), ("guest", data["guest"])):
            if chosen.get(name) != right:
                self.problems.append(f"`{name}` was changed. Put back {json.dumps(right, ensure_ascii=False)}")
        ask, notes = chosen.get("ask", []), chosen.get("notes", "")
        if not isinstance(ask, list) or not all(isinstance(q, str) for q in ask):
            self.problems.append("`ask` must be a list of sentences. Write [] when nothing is open")
            ask = []
        if not isinstance(notes, str):
            self.problems.append("`notes` must be a text")
            notes = ""
        self.ask, self.notes = [collapse(q) for q in ask if collapse(q)], collapse(notes)

    def _check_rows(self) -> None:
        for number, row in enumerate(self.chosen["shows"], 1):
            show = self.shows.get(row.get("show")) if isinstance(row, dict) and isinstance(row.get("show"), str) else None
            if show is None:
                what = f"the show {row.get('show')!r}" if isinstance(row, dict) else "no row"
                self.problems.append(f"Row {number} of `shows` names {what}, which this run does not have. Put back an id from {FOUND_MD}, or take the row out")
            elif show["id"] in self.rows:
                self.problems.append(f"{show['id']} {show['title']} has two rows. Keep one")
            else:
                self.rows[show["id"]] = row
        for show in self.data["shows"]:
            if show["id"] not in self.rows:
                self.problems.append(f"{show['id']} {show['title']} has no row. Put it back: every show of the run needs one")
            else:
                self.rows[show["id"]] = RowCheck(self, show, self.rows[show["id"]]).row

    def _check_orders(self) -> None:
        pitched = [r for r in self.rows.values() if r["decision"] == "pitch" and not r["skip"]]
        if len(pitched) > MAX_PITCH:
            self.problems.append(f"{len(pitched)} shows have the decision pitch, and {MAX_PITCH} is the most. Give the weaker ones later")
        for order, count in Counter(r["order"] for r in pitched if r["order"] is not None).items():
            if count > 1:
                shows = listed(r["show"] for r in pitched if r["order"] == order)
                self.problems.append(f"The order {order} is used by {shows}. Give each show with the decision pitch a number of its own")


class RowCheck:
    """The checks of one row. `row` is the row with every field in its right type, so that later steps can rely on it."""

    def __init__(self, check: ListCheck, show: dict, raw: dict):
        self.check, self.show, self.name = check, show, f"{show['id']} {show['title']}"
        self.row = self._typed(raw)
        if show["state"] != READ:
            return
        self.episodes = {e["ref"]: e for e in show["episodes"]}
        self._check_values()
        self._check_needs()
        self._check_references()
        self._check_guests()
        self._check_host()
        self._check_route()
        self._check_audience()
        self._check_numbers()

    def say(self, problem: str) -> None:
        self.check.problems.append(f"{self.name}: {problem}")

    def _typed(self, raw: dict) -> dict:
        row = {**blank_row(self.show), "decision": "", "drop_reason": ""}
        self.written = {name: raw[name] if isinstance(raw.get(name), str) else "" for name in ("fit", "angle", "note")}        # with their line breaks
        for name in sorted(set(raw) - set(row) - {"read_again"}):
            self.say(f"unknown field `{name}`. Take it out")
        for name in FIXED_FIELDS:
            if raw.get(name) != row[name]:
                self.say(f"`{name}` was changed. Put back \"{row[name]}\"")
        for name, kind in ROW_FIELDS.items():
            value = raw.get(name)
            if value is None:
                self.say(f"the field `{name}` is missing. Put it back, empty if there is nothing to write")
            elif not isinstance(value, kind):
                self.say(f"`{name}` must be {({str: 'a text', list: 'a list', dict: 'the four fields kind, words, where and address'})[kind]}")
            else:
                row[name] = collapse(value) if kind is str else value
        route = {"kind": "", "words": "", "where": "", "address": ""}
        for name in sorted(set(row["route"]) - set(route)):
            self.say(f"unknown field `route.{name}`. Take it out")
        for name in route:
            value = row["route"].get(name, "")
            if isinstance(value, str):
                route[name] = collapse(value)
            else:
                self.say(f"`route.{name}` must be a text")
        row["route"] = route
        order = raw.get("order")
        self.bad_order = order is not None and (isinstance(order, bool) or not isinstance(order, int) or order < 1)
        if self.bad_order:
            self.say(f"`order` is {order!r}. Write a whole number from 1, or null")
        else:
            row["order"] = order
        again = raw.get("read_again")
        if self.show["state"] == READ and (again is False or (self.show["read_again_because"] and again is not True)):
            because = "; ".join(self.show["read_again_because"]) or "it is marked so"
            self.say(f"it must be read again ({because}). Read it in {FOUND_MD}, correct the row, and set `read_again` to true")
        elif again is not None and not isinstance(again, bool):
            self.say("`read_again` must be true or false")
        return row

    def _check_values(self) -> None:
        row = self.row
        if not row["decision"]:
            self.say(f"it was read and has no decision. Write {one_of(DECISIONS)}")
        for name, value, values in (("decision", row["decision"], DECISIONS), ("drop_reason", row["drop_reason"], DROP_REASONS), ("takes_guests", row["takes_guests"], TAKES),
                                    ("route.kind", row["route"]["kind"], ROUTE_KINDS)):
            if value and value not in values:
                self.say(f"`{name}` is \"{value}\". Write {one_of(values)}")
        if row["decision"] == "drop" and not row["drop_reason"]:
            self.say(f"it is dropped without a `drop_reason`. Write {one_of(DROP_REASONS)}")
        if row["decision"] in ("pitch", "later") and row["drop_reason"]:
            self.say(f"it has the `drop_reason` {row['drop_reason']} and the decision {row['decision']}. Empty the reason, or drop the show")
        if row["drop_reason"] == "other" and not row["note"]:
            self.say("the `drop_reason` is other, and `note` does not say why. Write the reason there")
        if row["order"] is not None and row["decision"] != "pitch":
            self.say(f"it has the order {row['order']} and is not to be pitched. Set `order` to null")
        if len(row["angle"]) > MAX_ANGLE_CHARS:
            self.say(f"`angle` has {len(row['angle'])} characters, and {MAX_ANGLE_CHARS} is the most. Say it in one or two sentences")

    def _check_needs(self) -> None:
        row = self.row
        if row["decision"] == "later":
            for name, what in (("fit", "a sentence on why it fits"), ("takes_guests", one_of(TAKES))):
                if not row[name]:
                    self.say(f"it is kept for later without `{name}`. Write {what}")
        if row["decision"] != "pitch":
            return
        needs = (("order", "a whole number from 1"), ("fit", "a sentence on why it fits"), ("fit_episodes", "at least one episode that shows it"),
                 ("takes_guests", one_of(TAKES[:2])), ("guests", "at least one guest with the episode"), ("angle", "one or two sentences on what to offer"),
                 ("angle_episodes", "at least one episode it is tied to"))
        for name, what in needs:
            if not row[name] and not (name == "order" and self.bad_order):
                self.say(f"it is to be pitched without `{name}`. Write {what}")
        if not row["route"]["kind"]:
            self.say(f"it is to be pitched without `route.kind`. Write {one_of((GUEST_ROUTE, GENERAL, NONE_FOUND))}")
        if self.show["figures"]["status"] == "ended":
            self.say(f"it is to be pitched, and it has ended ({'; '.join(self.show['figures']['ended_by'])}). Drop it with the reason ended")
        if row["takes_guests"] in ("no", "cannot tell"):
            self.say(f"it is to be pitched with `takes_guests` {row['takes_guests']}. Choose later or drop, or find the episodes with guests")
        if row["route"]["kind"] == SAYS_NO:
            self.say("it is to be pitched, and its route says no. Drop it with the reason says no to pitches")

    def _reference(self, ref, field: str) -> dict | None:
        """The episode a reference names, or None after a problem was noted."""
        if isinstance(ref, str) and ref in self.episodes:
            return self.episodes[ref]
        other = isinstance(ref, str) and re.fullmatch(r"(s\d+)/e\d+", ref)
        if other and other.group(1) != self.show["id"]:
            self.say(f"`{field}` names {ref}, an episode of another show. Use an episode of {self.show['id']}")
        else:
            last = f"{self.show['id']}/e01 to {self.show['episodes'][-1]['ref']}" if self.episodes else "none, because the show has no stored episode"
            self.say(f"`{field}` names {ref!r}, which does not exist. Its episodes: {last}")
        return None

    def _check_references(self) -> None:
        for name in ("fit_episodes", "angle_episodes"):
            for ref in self.row[name]:
                self._reference(ref, name)

    def _check_guests(self) -> None:
        seen, rows = set(), []
        for number, guest in enumerate(self.row["guests"], 1):
            field = f"guests[{number}]"
            if not isinstance(guest, dict) or set(guest) != {"name", "episode"} or not isinstance(guest["name"], str) or not collapse(guest["name"]):
                self.say(f'`{field}` must be {{"name": "...", "episode": "{self.show["id"]}/e01"}}, with a name')
                continue
            name, e = collapse(guest["name"]), self._reference(guest["episode"], field)
            if not e:
                continue
            if (key_of(name), e["ref"]) in seen:
                self.say(f"the guest {name} stands twice for {e['ref']}. Keep one row")
            seen.add((key_of(name), e["ref"]))
            if not (holds(name, e["title"]) or Passage(e["text"]).find(name) or any(holds(name, p["name"]) for p in e["persons"])):
                self.say(f"the guest {name} does not stand in the title, the text or the person tags of {e['ref']} \"{cut(e['title'], 80)}\". "
                         f"Look in {SHOWS_DIR}/{self.show['id']}.txt and name the right episode, or take the row out")
            elif key_of(name) in host_names(e["persons"]) | host_names(self.show["persons"]):
                self.say(f"the feed tags {name} as host or co-host, so {e['ref']} does not show a guest of that name. Take the row out")
            rows.append({"name": name, "episode": e["ref"]})
        self.row["guests"] = rows

    def _check_host(self) -> None:
        name, show = self.row["host"], self.show
        if not name:
            return
        lines = [show["title"], show["author"], *show["description"], *(p["name"] for p in show["persons"])]
        passages = [lines] + [[e["title"], *e["text"], *(p["name"] for p in e["persons"])] for e in show["episodes"]] + [p["lines"] for p in show["pages"]]
        if any(Passage(part).find(name) for part in passages):
            return
        for one in [n for n in HOSTS_BETWEEN_RE.split(name) if n] or [name]:
            if any(Passage(part).find(one) for part in passages):
                continue
            self.say(f"the host {one} does not stand in its stored text, its author field or its person tags. Write the name as the show writes it, or leave `host` empty")

    def _place(self, where: str, field: str) -> tuple[list[str], str] | None:
        """(lines, address of the page or "") of a place, or None after a problem was noted."""
        if where == "show":
            return [self.show["title"], *self.show["description"]], ""
        if where.startswith("page:"):
            page = next((p for p in self.show["pages"] if p["label"] == where[5:].strip()), None)
            if page:
                return page["lines"], page["url"]
            labels = listed(f"page:{p['label']}" for p in self.show["pages"]) or "none"
            self.say(f"`{field}` is {where}, and there is no such stored page. Its pages: {labels}. Run routes or look to store one")
        elif "/" in where:
            e = self._reference(where, field)
            if e:
                return [e["title"], *e["text"]], ""
        else:
            self.say(f"`{field}` is \"{where}\". {PLACE_HELP}")
        return None

    def _check_route(self) -> None:
        kind, words, where, address = (self.row["route"][k] for k in ("kind", "words", "where", "address"))
        if not kind or kind == NONE_FOUND:
            filled = [f"route.{k}" for k in ("words", "where", "address") if self.row["route"][k]]
            if filled:
                state = "is none found" if kind else "is empty"
                self.say(f"`route.kind` {state}, and {listed(f'`{f}`' for f in filled)} {'is' if len(filled) == 1 else 'are'} filled. Name the kind of route, or empty the rest")
            return
        if not words or not where:
            missing = listed(f"`route.{k}`" for k in ("words", "where") if not self.row["route"][k])
            self.say(f"the route is a {kind} without {missing}. Copy the show's own words and name the place, or write none found")
            return
        place = self._place(where, "route.where")
        if not place:
            return
        lines, page_address = place
        passage = Passage(lines)
        found = passage.find(words)
        if not found:
            self.say(f"the route words \"{cut(words, 120)}\" do not stand in {where}. Copy them word for word, or name the place that holds them")
        elif address and not (page_address and address_key(address) == address_key(page_address)) and not any(address_stands(address, passage.near(at)) for at in found):
            beside = unique(a for at in found for line in passage.near(at) for a in addresses_in(line))
            self.say(f"the address {address} does not stand on the line of the route words in {where}, nor on the next {ROUTE_NEAR_LINES} lines. "
                     + (f"What stands there: {listed(beside)}" if beside else "No address stands there. Leave `route.address` empty"))

    def _check_audience(self) -> None:
        words, where = self.row["audience_words"], self.row["audience_where"]
        if bool(words) != bool(where):
            self.say("`audience_words` and `audience_where` belong together. Fill both, or empty both")
        elif words:
            place = self._place(where, "audience_where")
            if place and not Passage(place[0]).find(words):
                self.say(f"the audience words \"{cut(words, 120)}\" do not stand in {where}. Copy them word for word, or empty both fields")

    def _check_numbers(self) -> None:
        """A line break, a reference and a known date stand as ";" in the text that is checked, so none of them joins a number to a word."""
        known, dates = numbers_known(self.show, self.row, self.check.data)
        dates_re = written_dates(dates)
        for field in ("fit", "angle", "note"):
            text = REF_RE.sub(" ; ", " ; ".join(plain(line) for line in self.written[field].splitlines()))
            for found in unique(ISO_DATE_RE.findall(text)):
                if found not in dates:
                    self.say(f"`{field}` holds the date {found}, which is no date of a stored episode or page. Correct it or take it out")
            text = ISO_DATE_RE.sub(" ; ", text)
            text = dates_re.sub(" ; ", text) if dates_re else text
            figures = unique(m.group(0) for m in AUDIENCE_FIGURE_RE.finditer(text))
            if figures:
                words = listed(unique(AUDIENCE_RE.search(figure).group(0).lower() for figure in figures))
                self.say(f"`{field}` puts a figure on the audience: " + listed(f'"{figure}"' for figure in figures)
                         + ". A figure on the audience may stand only in `audience_words`, word for word from the show's text. "
                         f"If the number counts something else, move it away from the word {words}")
            for written in unique(w for w, values in numbers_in(AUDIENCE_FIGURE_RE.sub(" ; ", text)) if not values & known):
                self.say(f"`{field}` holds the number {written}, which stands neither in the stored text of the show nor among its figures in {FOUND_MD}. Correct it or take it out")


def refusal(folder: str, problems: list[str]) -> InputProblem:
    lines = [f"{os.path.join(folder, LIST_FILE)} was not accepted, and nothing was written. {many(len(problems), 'problem')}:"]
    return InputProblem("\n".join(lines + [f"- {p}{'' if p.endswith('.') else '.'}" for p in problems]))


# ---------------------------------------------------------------------------
# finalize: rows of the sheets
# ---------------------------------------------------------------------------

def place_group(where: str) -> str:
    return "episodes" if "/" in where else where


def route_uses(row: dict, line: dict) -> bool:
    """Whether the agent's route stands on this route line."""
    route = row["route"]
    if not route["words"] or place_group(route["where"]) != place_group(line["where"]):
        return False
    if holds(route["words"], line["line"]) or holds(route["words"], without_links(line["line"])):
        return True
    return holds(without_links(line["line"]).rstrip("."), route["words"])


def route_seen(show: dict, row: dict) -> str:
    """The date of the newest episode with the route line, or the day on which the show or the page was read."""
    where = row["route"]["where"]
    if not where:
        return ""
    if where.startswith("page:"):
        return next((p["read_on"] for p in show["pages"] if p["label"] == where[5:].strip()), "")
    if where == "show":
        return show["read_on"]
    own = [e["date"] for e in show["episodes"] if e["ref"] == where]
    return max(own + [line["newest"] for line in show["route_lines"] if route_uses(row, line)], default="")


def figure_cells(show: dict) -> dict:
    if show["state"] != READ:
        return {"status": "ended" if show["dead"] else ""}
    f = show["figures"]
    return {"status": f["status"], "latest_episode": f["latest_date"], "days_since": f["days_since_latest"], "episodes_in_last_90_days": in_window_words(f),
            "median_gap_days": f["median_gap_days"], "rhythm": f["rhythm"], "late_for_own_rhythm": f["late_for_own_rhythm"], "guest_sign_episodes": f["guest_sign_episodes"],
            "full_episodes_read": f["full_episodes_read"], "subject_episodes": f["subject_episodes"], "guest_signs_by_tag": f["by_kind"]["person tag"],
            "guest_signs_by_title": f["by_kind"]["title"], "guest_signs_by_words": f["by_kind"]["words"], "ended_by": f["ended_by"]}


def show_row(show: dict, row: dict) -> dict:
    route = row["route"]
    return {"show": show["id"], "title": show["title"], "skip": show["skip"], "state": show["state"], **figure_cells(show), "order": row["order"], "decision": row["decision"],
            "reason": row["drop_reason"], "takes_guests": row["takes_guests"], "guests_named": unique(g["name"] for g in row["guests"]), "route_kind": route["kind"],
            "route_words": route["words"], "route_address": route["address"], "route_place": route["where"], "route_seen": route_seen(show, row), "host": row["host"],
            "fit": row["fit"], "angle": row["angle"], "audience_words": row["audience_words"], "audience_where": row["audience_where"], "note": row["note"],
            "fit_episodes": row["fit_episodes"], "angle_episodes": row["angle_episodes"], "guests": row["guests"], "language": show["language"], "site": show["site_url"],
            "feed": show["feed_url"], "found_by": found_words(show)}


def sheet_rows(shows: list[dict], rows: dict[str, dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """The rows of guests.csv, episodes.csv and routes.csv."""
    guests, episodes, routes = [], [], []
    for show in shows:
        row, by_ref = rows[show["id"]], {e["ref"]: e for e in show["episodes"]}
        for g in row["guests"]:
            e = by_ref[g["episode"]]
            guests.append({"show": show["id"], "title": show["title"], "guest": g["name"], "episode": e["ref"], "episode_title": e["title"], "date": e["date"],
                           "signs": e["signs"]})
        for e in show["episodes"]:
            episodes.append({"show": show["id"], "episode": e["ref"], "date": e["date"], "type": e["type"], "title": e["title"], "duration": clock(e["duration"]),
                             "signs": e["signs"], "candidate_names": e["names"], "subject_words": e["subject_words"],
                             "people_tagged": [f"{p['name']} ({p['role']})" for p in e["persons"]]})
        for line in show["route_lines"]:
            routes.append({"show": show["id"], "title": show["title"], "cue": line["kind"], "line": line["line"], "addresses": line["addresses"], "where": line["where"],
                           "newest_date": line["newest"], "episodes": line["episodes"] or None, "used": route_uses(row, line)})
    return guests, episodes, routes


def change_rows(data: dict, rows: dict[str, dict]) -> list[dict]:
    """What changed since the earlier run, one row for each change."""
    out = []
    on_list = ("pitch", "later")

    def add(show_id: str, title: str, change: str, before="", now="") -> None:
        out.append({"show": show_id, "title": title, "change": change, "before": before, "now": now})
    for show in data["shows"]:
        earlier, row, name = earlier_show(data, show["id"]), rows[show["id"]], (show["id"], show["title"])
        old = earlier["row"] if earlier else {}
        was = old.get("decision") if isinstance(old.get("decision"), str) and not old.get("skip") else ""
        now = row["decision"] if show["state"] == READ else ""
        now_words = now or (show["state"] if show["state"] != READ else "")
        if now in on_list and was not in on_list:
            add(*name, "new on the list", was, now)
        elif was in on_list and now not in on_list:
            add(*name, "left the list", was, now_words + (f": {row['drop_reason']}" if row["drop_reason"] else ""))
        elif was and now and was != now:
            add(*name, "decision changed", was, now)
        if not earlier or show["state"] != READ or earlier["state"] != READ:
            continue
        if show["figures"]["status"] != earlier["status"]:
            add(*name, "status changed", earlier["status"], show["figures"]["status"])
        known = {key_of(g["name"]) for g in old.get("guests") or [] if isinstance(g, dict) and isinstance(g.get("name"), str)}
        new_guests = unique(g["name"] for g in row["guests"] if key_of(g["name"]) not in known)
        if new_guests and was:
            add(*name, "new guests named", "", ", ".join(new_guests))
        old_route = old.get("route") if isinstance(old.get("route"), dict) else {}
        if was and any(key_of(old_route.get(k) or "") != key_of(row["route"][k]) for k in ("kind", "words", "address")):
            add(*name, "route changed", " ".join(str(old_route.get(k) or "") for k in ("kind", "address")).strip(), f"{row['route']['kind']} {row['route']['address']}".strip())
        came = new_episodes(show, earlier)
        if came:
            add(*name, "new episodes", "", "; ".join(f"{e['date']} {e['title']}" for e in came))
    for earlier in data["previous"]["shows"]:
        if not earlier["now"] and earlier["row"].get("decision") in on_list:
            add("", earlier["title"], "left the list", earlier["row"]["decision"], "not in this run")
    return out


# ---------------------------------------------------------------------------
# finalize: cautions and the result
# ---------------------------------------------------------------------------

WHAT_IT_SHOWS = (
    "It shows what the shows publish: dates, titles, descriptions, tags and their own sites. Nobody listened to an episode.",
    "No source read for this tool gives the size of a show's audience, so it holds no figure and no estimate of one. Words of a show on its own audience are its claim.",
    "Active, slow, silent, late and the rhythm are this tool's own labels, worked out from dates.",
    "A guest sign from a title or from words is a pattern of this tool, and English only. A person tag with the role guest, on an episode, names a guest of that episode.",
    "A route is only what the show itself publishes. No address was built or guessed. None found means none was found in what was read.",
    "Fit, the decision and the order are the agent's reading, not a measurement.",
)


def cautions_for(data: dict, rows: dict[str, dict]) -> tuple[list[str], dict[str, list[str]]]:
    """"Check before you use it": nothing here is wrong for certain, and each line is worth a look. (all lines, the lines of each show by its id)."""
    out: list[str] = []
    of_show: dict[str, list[str]] = {}
    shows = data["shows"]
    pitched = sorted((s for s in shows if s["state"] == READ and rows[s["id"]]["decision"] == "pitch"), key=lambda s: rows[s["id"]]["order"])
    kept = pitched + [s for s in shows if s["state"] == READ and rows[s["id"]]["decision"] == "later"]
    today = data["today"]

    def group(these: list[dict], text: str) -> None:
        if these:
            out.append(f"{text}: {named(these)}")
        for show in these:
            of_show.setdefault(show["id"], []).append(text)

    def single(show: dict, text: str) -> None:
        out.append(f"{show['id']} {show['title']}: {text}")
        of_show.setdefault(show["id"], []).append(text)

    def route(show: dict) -> dict:
        return rows[show["id"]]["route"]

    def route_page(show: dict) -> dict | None:
        where = route(show)["where"]
        return next((p for p in show["pages"] if where == f"page:{p['label']}"), None)
    group([s for s in pitched if route(s)["kind"] == NONE_FOUND], "To pitch, with no route found")
    group([s for s in kept if route(s)["kind"] == GENERAL], "The route is a general contact that does not mention guests")
    group([s for s in kept if route(s)["kind"] != SAYS_NO and any(line["kind"] == "closed" for line in s["route_lines"])],
          "A stored line of the show says no to pitches, and the row does not use it. Read it once more")
    group([s for s in kept if route(s)["kind"] in (GUEST_ROUTE, GENERAL) and not route(s)["address"]], "The route has words and no address")
    group([s for s in kept if route(s)["kind"] == GUEST_ROUTE and not GUEST_CUES_RE.search(plain(route(s)["words"]))],
          "The words of the guest route hold none of the tool's guest cues. That can be right when the page is the show's guest page. Read them once more")
    group([s for s in kept if "/" in route(s)["where"] and route_seen(s, rows[s["id"]]) and days_between(route_seen(s, rows[s["id"]]), today) > STALE_ROUTE_DAYS],
          f"The newest episode with the route is more than {STALE_ROUTE_DAYS} days old")
    for show in kept:
        page = route_page(show)
        if page and page["source"] != "fetched":
            single(show, f"the route comes from a look, {page_source(page)}")
        elif page and page["carried"]:
            single(show, f"the route stands on a page that was read on {page['read_on']}, in an earlier run")
        for other in show["pages"]:
            if other["carried"] and other is not page:
                single(show, f"the page {other['label']} was read on {other['read_on']}, in an earlier run")
            if other["source"] == "browser" and not show["site"]["state"]:
                single(show, f"the page {other['label']} was seen in a browser, and the tool never checked the robots.txt of the site")
    for status in ("slow", "silent", "no dates"):
        group([s for s in pitched if s["figures"]["status"] == status], f"To pitch, and its status is {status}")
    group([s for s in pitched if s["figures"]["late_for_own_rhythm"]], "To pitch, and late for its own rhythm")
    group([s for s in pitched if not s["figures"]["guest_sign_episodes"]], "To pitch, and the script counted no guest sign")
    for show in kept:
        signs = {e["ref"]: e["signs"] for e in show["episodes"]}
        bare = [f"{g['name']} ({g['episode']})" for g in rows[show["id"]]["guests"] if not signs[g["episode"]]]
        if bare:
            single(show, f"guests named on episodes where the script counted no sign: {', '.join(bare)}")
    group([s for s in pitched if s["already_guest"]], "To pitch, and the guest's name stands there already")
    group([s for s in shows if s["state"] == FOUND_ONLY], "Found and not read")
    group([s for s in shows if s["state"] in NEXT_STEP], "Given and not read")
    empty = [f"{s['value']} ({s['by']})" for s in data["searches"] if s["by"] != "me" and not s["feeds"]]
    if empty:
        out.append(f"Searches that brought nothing: {', '.join(empty)}")
    read = read_shows(data)
    group([s for s in read if not s["language"]], "No language stated")
    if read:
        out.append(f"{sum(s['figures']['person_tags'] for s in read)} of {many(len(read), 'show')} read carry person tags. In the others a guest is known from titles and text only")
    group([s for s in read if s["source"] == "api" and s["index_pulled"] and days_between(s["index_pulled"], today) > INDEX_OLD_DAYS],
          f"The index last pulled the feed well more than {INDEX_OLD_DAYS} days before the run, so newer episodes may be missing")
    group([s for s in read if s.get("feed_cut")], "The feed was cut or broken, so not every item was read")
    filled = [s for s in shows if s["state"] != READ and rows[s["id"]]["decision"] in ("pitch", "later")]
    group(filled, "Not read, so what was written in the row was not checked and is not used")
    out.append(f"Only the latest {data['settings']['episodes']} episodes of a show were read. An older guest or pitch line is unseen")
    return out, of_show


def episode_words(show: dict, refs: list[str]) -> str:
    known = {e["ref"]: e for e in show["episodes"]}
    return "; ".join(f"{ref} \"{known[ref]['title']}\" ({known[ref]['date'] or 'no date'})" for ref in refs)


def evidence(show: dict, row: dict) -> list[str]:
    """One show with everything its row rests on."""
    f, route = show["figures"], row["route"]
    out = ["", f"### {str(row['order']) + '. ' if row['order'] else ''}{md(show['title'])} ({show['id']})", "", f"- Fit: {md(row['fit'])}"]
    if row["fit_episodes"]:
        out.append(f"- Episodes that show it: {md(episode_words(show, row['fit_episodes']))}")
    out.append(f"- Activity: {f['status']}, latest full episode {f['latest_date'] or 'with no date'}, {in_window_words(f)} in the last {RECENT_DAYS} days, "
               f"rhythm {f['rhythm'] or 'not given'}{', late for its own rhythm' if f['late_for_own_rhythm'] else ''}")
    out.append(f"- Takes guests: {row['takes_guests'] or 'not said'}. Guest signs in {f['guest_sign_episodes']} of {many(f['full_episodes_read'], 'full episode')}")
    if row["guests"]:
        out.append(f"- Guests: {md('; '.join(g['name'] + ', ' + episode_words(show, [g['episode']]) for g in row['guests']))}")
    if row["host"]:
        out.append(f"- Host: {md(row['host'])}")
    if route["words"]:
        out.append(f"- How to pitch ({route['kind']}): \"{md(route['words'])}\" Address: {md(route['address']) or 'none beside the words'}. In {route['where']}, seen {route_seen(show, row) or 'no date'}")
    else:
        out.append(f"- How to pitch: {route['kind'] or 'not looked at'}")
    if row["angle"]:
        out.append(f"- What to offer: {md(row['angle'])} Tied to: {md(episode_words(show, row['angle_episodes'])) or 'no episode'}")
    if row["audience_words"]:
        out.append(f"- The show's own claim on its audience, not checked: \"{md(row['audience_words'])}\" ({row['audience_where']})")
    if row["note"]:
        out.append(f"- Note: {md(row['note'])}")
    return out + [f"- Site: {md(show['site_url']) or 'not given'}. Feed: {md(show['feed_url'] or show['given'])}"]


def result_markdown(result: dict, data: dict, rows: dict[str, dict]) -> str:
    shows = {s["id"]: s for s in data["shows"]}
    counts = result["counts"]
    out = [f"# Podcast shortlist: {md(data['guest']['subject'])}", "",
           f"Read on {data['today']}, written on {result['today']}. " + (f"Guest: {md(data['guest']['name'])}. " if data["guest"]["name"] else "")
           + f"{counts['found']} found or given, {counts['read']} read, {counts['pitch']} to pitch, {counts['later']} for later, {counts['dropped']} dropped, "
           f"{counts['not read']} not read.", "", "## Check before you use it", ""] + [f"- {md(c)}" for c in result["cautions"]]
    out += ["", "## What this can and cannot show", ""] + [f"- {line}" for line in WHAT_IT_SHOWS] + ["", "## The shortlist", ""]
    pitched, later = ([r for r in result["shortlist"] if r["decision"] == d] for d in ("pitch", "later"))
    if pitched:
        out += md_table(["Order", "Show", "Last episode", "Status", "Rhythm", "Guests named", "How to pitch"], [
            [r["order"], r["title"], r["latest_episode"] or "no date", r["status"], r["rhythm"] or "not given", ", ".join(r["guests_named"]),
             r["route_kind"] + (f": {r['route_address']}" if r["route_address"] else "")] for r in pitched])
        for r in pitched:
            out += evidence(shows[r["show"]], rows[r["show"]])
    else:
        out.append("No show has the decision pitch.")
    out += ["", "## For later"] + ([] if later else ["", "None."])
    for r in later:
        out += evidence(shows[r["show"]], rows[r["show"]])
    dropped = [r for r in result["shows"] if r["decision"] == "drop" and r["state"] == READ]
    out += ["", "## Dropped, by reason", ""] + ([] if dropped else ["None."])
    for reason in [r for r in DROP_REASONS if any(d["reason"] == r for d in dropped)]:
        out.append(f"- {reason}: " + md("; ".join(f"{d['show']} {d['title']}" + (f" ({d['note']})" if d["note"] else "") for d in dropped if d["reason"] == reason)))
    unread = [r for r in result["shows"] if r["skip"]]
    if unread:
        out += ["", "## Found or given, and not read", ""] + [f"- {r['show']} {md(r['title'])}: {md(r['skip'])}"
                                                                      + (f". Its row says {r['decision']}, {r['reason']}." if r["decision"] else "") for r in unread]
    if result["changes"] is not None:
        out += ["", f"## What changed since {data['previous']['read_on']}", ""]
        out += md_table(["Show", "Change", "Before", "Now"], [[f"{c['show']} {c['title']}".strip(), c["change"], c["before"], c["now"]] for c in result["changes"]]) \
            if result["changes"] else ["Nothing on the list changed."]
    out += ["", "## Where and when it was read", "", f"- {md(data['calls']) or 'No call to the Podcast Index API was made.'}",
            f"- {many(data['requests'], 'request')} to feeds and sites, robots.txt files included"]
    for show in read_shows(data):
        source = "the Podcast Index API" if show["source"] == "api" else f"the {show['source']}"
        out.append(f"- {show['id']} {md(show['title'])}: {source}, {show['read_on']}"
                   + "".join(f"; page {p['label']} {md(p['url'])}, {md(page_source(p))}" for p in show["pages"]))
    if result["ask"]:
        out += ["", "## Open questions", ""] + [f"- {md(q)}" for q in result["ask"]]
    if result["notes"]:
        out += ["", "## Notes", "", md(result["notes"])]
    return "\n".join(out) + "\n"


def cmd_finalize(args, tools) -> int:
    data, chosen = load_shows(args.out), load_list(args.out)
    today = day(args.today, tools.now().astimezone(timezone.utc).date())
    check = ListCheck(chosen, data)
    if check.problems:
        raise refusal(args.out, check.problems)
    rows = check.rows
    cautions, of_show = cautions_for(data, rows)
    # Nothing in the row of an unread show was checked, so only the tool's own reason stays.
    rows = {show["id"]: rows[show["id"]] if show["state"] == READ else blank_row(show) for show in data["shows"]}
    table = [show_row(s, rows[s["id"]]) for s in data["shows"]]
    shortlist = sorted((r for r in table if r["decision"] == "pitch"), key=lambda r: r["order"]) + [r for r in table if r["decision"] == "later"]
    shortlist = [{**r, "check_first": " | ".join(of_show.get(r["show"], []))} for r in shortlist]
    guests, episodes, routes = sheet_rows(read_shows(data), rows)
    changes = change_rows(data, rows) if data["previous"] else None
    counts = {"found": len(data["shows"]), "read": len(read_shows(data)), "pitch": sum(r["decision"] == "pitch" for r in table), "later": sum(r["decision"] == "later" for r in table),
              "dropped": sum(r["decision"] == "drop" and r["state"] == READ for r in table), "not read": sum(bool(r["skip"]) for r in table)}
    result = {"tool": TOOL, "version": VERSION, "today": today, "read_on": data["today"], "fingerprint": data["fingerprint"], "guest": data["guest"], "counts": counts,
              "cautions": cautions, "what_it_shows": WHAT_IT_SHOWS, "calls": data["calls"], "shortlist": shortlist, "shows": table, "guests": guests, "routes": routes,
              "changes": changes, "previous_read_on": data["previous"]["read_on"] if data["previous"] else "", "ask": check.ask, "notes": check.notes}
    sheets = [(SHORTLIST_CSV, shortlist, SHORTLIST_COLUMNS), (SHOWS_CSV, table, SHOWS_COLUMNS), (GUESTS_CSV, guests, GUEST_COLUMNS),
              (EPISODES_CSV, episodes, EPISODE_COLUMNS), (ROUTES_CSV, routes, ROUTE_COLUMNS)]
    if changes is not None:
        sheets.append((CHANGES_CSV, changes, CHANGE_COLUMNS))
    for name, content, columns in sheets:
        save_csv(os.path.join(args.out, name), content, columns)
    save_json(os.path.join(args.out, RESULT_FILE), result)
    save_text(os.path.join(args.out, RESULT_MD), result_markdown(result, data, rows))
    print(f"{counts['pitch']} to pitch, {counts['later']} for later, {counts['dropped']} dropped, {counts['not read']} not read.")
    print("\n".join(["Check before you use it:"] + [f"- {c}" for c in cautions]))
    print(f"Saved in {args.out}: " + ", ".join([s[0] for s in sheets] + [RESULT_FILE, RESULT_MD]))
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

class Tools:
    """What touches the world: the two ways to fetch, the pause and the clock. Tests put their own in."""

    def __init__(self, api_fetch, fetch, sleep, now):
        self.api_fetch, self.fetch, self.sleep, self.now = api_fetch, fetch, sleep, now


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Find podcasts for a guest, with the evidence for each show.")
    commands = parser.add_subparsers(dest="command", required=True)
    collect = commands.add_parser("collect", help="find shows, read their latest episodes and write the file to fill in")
    collect.add_argument("--subject", required=True, metavar="TEXT", help="one line on what the guest talks about")
    collect.add_argument("--guest", default="", metavar="NAME", help="the guest's name; it is looked for in the stored text")
    for name, meta, text in (("term", "T", f"words a show would carry in its title or its author's name; {MAX_TERMS} at most. Each is a subject word too"),
                             ("title", "TITLE", f"the exact title of a show; {MAX_TITLES} at most"),
                             ("peer", "NAME", f"a person like the guest who appears on podcasts; {MAX_PEERS} at most"),
                             ("me", "NAME", f"the guest's name in one form it is written; {MAX_ME} at most"),
                             ("word", "W", f"a subject word that is counted and not searched; {MAX_WORDS} at most"),
                             ("feed", "URL", "the address of a feed; no key is needed"), ("feed-file", "FILE", "a feed that was saved from a browser"),
                             ("lang", "CODE", "a language to keep, such as en")):
        collect.add_argument(f"--{name}", action="append", default=[], metavar=meta, help=text + "; repeat it for more")
    collect.add_argument("--feeds-file", metavar="FILE", help="a text file with one feed address on each line")
    collect.add_argument("--max-shows", type=int, default=DEFAULT_SHOWS, metavar="N", help=f"shows to read (default %(default)s, {MAX_SHOWS} at most)")
    collect.add_argument("--episodes", type=int, default=DEFAULT_EPISODES, metavar="N", help=f"latest episodes to read of a show (default %(default)s, {MAX_EPISODES} at most)")
    collect.add_argument("--previous", metavar="DIR", help="the folder of an earlier run, whose rows are carried over")
    collect.add_argument("--force", action="store_true", help=f"collect again in a folder that is not empty; an earlier {LIST_FILE} is kept under another name")
    routes = commands.add_parser("routes", help="read the own site of the shows that were kept")
    routes.add_argument("--show", action="append", default=[], metavar="ID", help="a show such as s01 (default: every show with the decision pitch or later)")
    routes.add_argument("--page", action="append", default=[], metavar="ID=URL", help="read exactly this page for a show")
    routes.add_argument("--again", action="store_true", help="read sites anew that were read before")
    look = commands.add_parser("look", help="store what a browser or a person saw, without a request")
    look.add_argument("--show", required=True, metavar="ID", help="a show such as s01")
    look.add_argument("--label", required=True, metavar="LABEL", help="a short name for the page, such as guest")
    look.add_argument("--file", required=True, metavar="FILE", help="what was seen, as plain text or as saved HTML")
    look.add_argument("--seen-in", required=True, choices=SEEN_IN, help="browser: a browser that the agent drives; owner: a person who opened the page")
    look.add_argument("--url", metavar="URL", help="the address that was open (default: the site of the show)")
    look.add_argument("--seen-on", metavar="YYYY-MM-DD", help="the day the page was seen (default: today)")
    look.add_argument("--note", default="", metavar="TEXT", help="anything worth knowing about the look")
    finalize = commands.add_parser("finalize", help=f"check the filled {LIST_FILE} and write the sheets")
    for command in (collect, routes):
        command.add_argument("--delay", type=float, default=DELAY, metavar="S", help="seconds between two requests to one host (default %(default)s, at least 1)")
        command.add_argument("--timeout", type=float, default=20.0, metavar="S", help="seconds to wait for an answer (default %(default)s)")
    for command in (collect, routes, look, finalize):
        command.add_argument("--out", required=True, metavar="DIR", help="the folder of this run")
        command.add_argument("--today", metavar="YYYY-MM-DD", help="the date to count from and to write into the files (default: today, in UTC)")
    return parser


def main(argv: list[str] | None = None, api_fetch=None, fetch=sitecrawl.http_fetch, sleep=time.sleep, now=sitecrawl.now_utc) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")            # a feed may hold signs the terminal cannot show
    try:
        return {"collect": cmd_collect, "routes": cmd_routes, "look": cmd_look, "finalize": cmd_finalize}[args.command](args, Tools(api_fetch, fetch, sleep, now))
    except InputProblem as e:
        print(str(e), file=sys.stderr)
        return 2
    except OSError as e:
        print(f"Could not read or write {e.filename or 'a file'}: {e.strerror or e}.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Stopped by the user.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
