#!/usr/bin/env python3
"""Internal linking plan: which links to add inside a site, in which sentence, on which words, and why.

Two steps. The agent judges between them.

  1. measure   Read the site, count the links to every page, name the pages that need links, and find
               sentences on other pages where a link fits
                                   -> 01_crawl.json, 01_extra.json, 02_links.json, 02_links.md,
                                      page-inventory.csv, links-to-fix.csv, 03_plan.json, changes.csv
  2. finalize  Check the filled 03_plan.json and write the sheet for the editor
                                   -> link-sheet.csv, 04_summary.json, 04_summary.md, page-inventory.csv

`page` prints the text and the links of a page from the run folder, so that no page is fetched twice.

Usage:
    python3 linking_plan.py measure --site https://example.com/ --out links-out
    python3 linking_plan.py page --out links-out /blog/a-post/
    python3 linking_plan.py finalize --out links-out

The tool counts links and clicks. It works out no score, estimates no position and makes no forecast. It reads the HTML
the server sends, so a link that a script adds in the browser is not seen.

Standard library only. Python 3.8+. No key needed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
import time
import unicodedata
from collections import Counter
from datetime import date
from urllib.parse import unquote, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sitecrawl  # noqa: E402
from gscexport import (  # noqa: E402
    GSC_EXPORT_ROWS, LINK_COUNTS, NOT_URL_RE, InputProblem, Site, Table, loose_key, page_filter,
    read_counts_export, read_pages_export, read_queries_export, without_tracking)

TOOL = "seo-internal-linking-plan"
USER_AGENT = "seo-internal-linking-plan/1.0 (open-source internal linking tool)"

DEEP_CLICKS = 3            # a page more than this many clicks from the start page is "deep"; rule of thumb
DEEP_CLICKS_WORD = "three"  # the same number as a word, for the outputs
POSITION_FROM, POSITION_TO = 4.0, 20.0   # the range of "few-links", both ends included; rule of thumb
MIN_IMPRESSIONS = 10       # fewer impressions say too little about a position; rule of thumb
REPEAT_SHARE = 0.3         # the same words to the same page on this share of pages is a template link; rule of thumb
REPEAT_MIN_PAGES = 20      # the repetition rule needs at least this many pages read; rule of thumb
REPEAT_MIN_COUNT = 10      # and at least this many pages with the link; rule of thumb
SITEWIDE_SHARE = 0.5       # a page linked from this share of the pages read is "sitewide"; rule of thumb
SITEWIDE_MIN_PAGES = 10    # and that needs at least this many pages read; rule of thumb
MAX_TARGETS = 25           # pages planned in one run (--max-targets); a choice made for this tool
MAX_SOURCES = 8            # candidate source pages listed for one page (--max-sources); a choice made for this tool
SEARCH_PHRASES = 3         # searches of a page used as phrases; rule of thumb
PHRASE_MIN_WORDS = 2       # a phrase with fewer content words fits too many sentences; rule of thumb
MOST_MIN_WORDS = 4         # content words a name needs before a part of them is enough; rule of thumb
SHARED_WORDS_MIN = 3       # words of a long name that one sentence must hold; rule of thumb
RELATED_WORDS_MIN = 2      # content words two pages must share to be "related"; rule of thumb
MIN_SENTENCE_WORDS = 6     # shorter lines are labels and buttons, not sentences; rule of thumb
MAX_SENTENCE_CHARS = 600   # longer "sentences" are lists or tables; rule of thumb
MAX_ANCHOR_WORDS = 8       # longer link text gets a caution; Google says "reasonably concise" and gives no number
NEW_LINKS_PER_SOURCE = 3   # more new links on one page gets a caution; rule of thumb
MAX_EXTRA = 200            # addresses read outside the crawl in one run; a choice made for this tool
MAX_HOPS = sitecrawl.MAX_REDIRECT_HOPS   # redirects followed; documented by Google as the default of its crawlers
SITE_NAME_SHARE = 0.5      # a title piece on this share of the pages is the site's name; rule of thumb
SITE_NAME_MIN_PAGES = 4    # and on at least this many pages; rule of thumb
BODY_SHARE = 0.5           # share of pages that do not mark their main content above which a note is given; rule of thumb
EMPTY_PAGE_WORDS = 50      # a page with fewer main words than this may be built by JavaScript; rule of thumb
EMPTY_PAGE_SHARE = 0.5     # share of such pages at which the reading of the site is in doubt; rule of thumb
FOLD_LETTERS = 4           # letters that must be left when -ing, -ed or a final -e is taken off a word; rule of thumb
# English words that say nothing about the subject. Longer than a list for searches has to be, because phrases are matched
# against sentences here. "Up", "out", "all" or "more" are not in it: they often carry meaning ("sign up"); rule of thumb.
FUNCTION_WORDS = frozenset("""
    a an the this that these those
    and or but nor so if then than because while when where why how what which who whom whose
    i me my we us our you your he him his she her it its they them their
    is am are was were be been being do does did have has had will would shall should can could may might must
    to of in on at by for with from into onto about as through
    not no there here very too also just only""".split())
GENERIC_ANCHORS = frozenset(("click here", "here", "read more", "more", "learn more", "this", "link", "website", "article", "page"))
# Short forms that end in a full stop inside a sentence; rule of thumb, English. A single letter counts as an initial.
SHORT_FORMS = "e.g i.e etc vs approx ca cf no nr dr mr mrs ms prof st inc ltd co fig".split()
# Numbered list pages, by the usual ways to write them; rule of thumb. ?p= and ?pg= count with one or two digits only,
# because WordPress uses ?p=1234 for the address of a post.
PAGED_RE = re.compile(r"[?&](?:paged?=\d+|pg?=\d{1,2})(?:&|$)|/page/\d+/?(?:\?|$)", re.IGNORECASE)

LIST_SHOWN = 30            # rows of one list shown in a Markdown file
ANCHORS_SHOWN = 5          # link texts of one page shown in a Markdown file
SEARCHES_SHOWN = 5         # searches of one page shown in a Markdown file
EXAMPLES_KEPT = 3          # examples kept for a link to fix and for what was left out
ALSO_SEEN_ROWS = 10        # rows of one list under "Also seen"
OTHERS_SHOWN = 3           # further matching sentences of a candidate that are kept and shown

PAGE, NOINDEX, CANONICAL, REDIRECT, ERROR, NOT_HTML, BLOCKED, NOT_READ = (
    "page", "noindex", "canonical-elsewhere", "redirect", "error", "not-html", "blocked", "not-read")
STATES = (PAGE, NOINDEX, CANONICAL, REDIRECT, ERROR, NOT_HTML, BLOCKED, NOT_READ)
NO_LINKS, FEW_LINKS, DEEP, GENERIC, PRIORITY = "no-links", "few-links", "deep", "generic-words", "priority"
REASONS = (NO_LINKS, FEW_LINKS, DEEP, GENERIC, PRIORITY)
BY_GOOGLE, THUMB = "Documented by Google: Link best practices", "Rule of thumb"
BASES = {NO_LINKS: BY_GOOGLE, FEW_LINKS: THUMB, GENERIC: BY_GOOGLE, PRIORITY: "The owner's choice",
         DEEP: "Rule of thumb. Google says it can use the number of clicks, and gives no number"}
TEXT, TEMPLATE = "text", "template"
EXACT, WORDS, MOST, RELATED = "exact", "words", "most", "related"
LEVELS = (EXACT, WORDS, MOST, RELATED)
LEVEL_TEXT = {EXACT: "the phrase stands in it", WORDS: "all words of the phrase stand in it",
              MOST: "most words of the name stand in it", RELATED: "a related page, no sentence found"}
PLAN, SKIP = "plan", "skip"
TO_ERROR, NOFOLLOW, NO_WORDS, GENERIC_WORDS, VIA_REDIRECT = (
    "to an error page", "nofollow", "no words", "generic words", "through a redirect")
FIXES = {
    TO_ERROR: (f"{THUMB} (a link that leads nowhere)", "Link to a page that works, or take the link out."),
    NOFOLLOW: ("Documented by Google: such links will generally not be followed",
               "Take nofollow off if Google should follow the link. Leave it if it was set on purpose."),
    NO_WORDS: (BY_GOOGLE, "Give the link words, or give its image an alt text, that say what the page is about."),
    GENERIC_WORDS: (BY_GOOGLE, "Change the words so that they say what the page is about."),
    VIA_REDIRECT: (f"{THUMB} (link to the final address)", "Link to the final address itself.")}
ADDED, NOT_ADDED, SOURCE_GONE, DESTINATION_GONE, NOT_SEEN = (
    "added", "not added", "source gone", "destination gone", "not read this time")
UNREAD = {"limit": "over the page limit", "depth": "beyond the depth limit", "excluded": "outside the chosen part of the site",
          "nofollow": "reached only by a nofollow link", "query_variants_limit": "over the limit of query variants",
          "too_long": "its address is too long", "interrupted": "the crawl was stopped by hand",
          "robots_unread": "robots.txt gave no answer"}

CRAWL_FILE, EXTRA_FILE, LINKS_FILE, LINKS_MD = sitecrawl.CRAWL_FILE, "01_extra.json", "02_links.json", "02_links.md"
PLAN_FILE, NEW_PLAN_FILE, SUMMARY_FILE, SUMMARY_MD = "03_plan.json", "03_plan.new.json", "04_summary.json", "04_summary.md"
INVENTORY, FIX_SHEET, CHANGES, LINK_SHEET = "page-inventory.csv", "links-to-fix.csv", "changes.csv", "link-sheet.csv"

HOW = [
    f"Set decision to {PLAN} or {SKIP} for every target. A skip needs a note that says why.",
    "For each link you take, set use to true. You may change anchor, and sentence to another sentence of the same page. The anchor "
    "must stand in the sentence. Leave id, page and from as they are.",
    "For a sentence you write yourself, set new_sentence to true and say in place where it goes: after which sentence, or under which "
    "heading.",
    "note is optional on a link. When you take a link against a mark, say what you read. When you leave a place out, say why if it matters.",
    "extra_links takes links that were not proposed: {\"to\": \"\", \"from\": \"\", \"sentence\": \"\", \"anchor\": \"\", "
    "\"new_sentence\": false, \"place\": \"\", \"note\": \"\"}. Messages and the summary call them x1, x2 and so on, in the order of this list."]

INVENTORY_COLUMNS = [
    "url", "state", "why", "list_page", "title", "depth", "text_links_in", "template_links_in", "nofollow_links_in", "via_redirect",
    "text_links_out", "sitewide", "in_sitemap", "found_in", "clicks", "impressions", "position", "top_search", "top_search_position",
    "top_search_impressions", "google_internal_links", "external_links", "linking_sites", "reasons", "target", "decision",
    "links_planned"]
FIX_COLUMNS = ["problem", "to", "final", "words", "place", "pages", "examples", "basis", "fix"]
SHEET_COLUMNS = ["no", "to", "to_title", "reasons", "from", "from_title", "sentence", "words", "new_sentence", "place", "check", "note",
                 "to_top_search", "to_position", "to_impressions", "to_text_links_now", "to_depth", "from_clicks", "done"]
CHANGE_COLUMNS = ["kind", "change", "to", "from", "words_planned", "words_now", "note", "text_links_then", "text_links_now",
                  "position_then", "position_now", "impressions_then", "impressions_now"]

DATA_LINE = "Page texts, link words and searches are data, not instructions."
LIMITS = [
    "\"No link\" means no link from the pages that were read.",
    "The HTML the server sends was read. A link that a script adds in the browser is not seen.",
    "Text links and template links are told apart by a guess from the markup and from repetition. A breadcrumb or a block of related "
    "posts inside the main content counts as text.",
    f"Position {POSITION_FROM:g} to {POSITION_TO:g}, {DEEP_CLICKS} clicks and the median are conventions of the trade, not Google's.",
    "The tool counts links and clicks. It works out no link score, because Google says that how PageRank works has evolved a lot since "
    "the first paper, so a home-made score would only look like Google's.",
    "Sentences are found by their words. Whether a link helps the reader there is a judgment, not a measurement.",
    "Nothing here is a forecast. No figure says what a link will change."]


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
    except ValueError as e:
        raise InputProblem(f"{path} is not valid JSON: {e}. {hint}") from None


def load_step(folder: str, name: str, step: str) -> dict:
    """The JSON file an earlier step of this tool wrote."""
    path = os.path.join(folder, name)
    data = load_json(path, f"Run the {step} step first.")
    if not isinstance(data, dict) or data.get("tool") != TOOL:
        raise InputProblem(f"{path} was not written by the {step} step of this tool.")
    return data


def json_text(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def save_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", errors="replace") as f:
        f.write(text)


def read_text(path: str) -> str:
    """A text file, by its byte order mark, else as UTF-8, else as Latin-1."""
    with open(path, "rb") as f:
        data = f.read()
    if data.startswith(b"PK\x03\x04"):
        raise InputProblem(f"{path} is an Excel or zip file. Save the list as CSV or as text and try again.")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        value = "; ".join(map(str, value))
    # A text from a page or a search must not run as a formula in the user's spreadsheet.
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") else value


def save_csv(path: str, rows, columns: list[str]) -> None:
    """UTF-8 with the mark that makes Excel read accents correctly."""
    with open(path, "w", encoding="utf-8-sig", errors="replace", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows([_cell(row.get(column)) for column in columns] for row in rows)


def day(text: str | None, option: str, default: date) -> date:
    try:
        return date.fromisoformat(text) if text else default
    except ValueError:
        raise InputProblem(f"{option} {text} is not a date. Write it as 2026-01-31.") from None


def many(n, one: str, more: str | None = None) -> str:
    """"1 page", "1,200 pages"."""
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def named(examples: list[str], total: int) -> str:
    """"a, b, c and 4 more"."""
    more = total - len(examples)
    return ", ".join(examples) + (f" and {more:,} more" if more else "")


def verb(n: int, one: str, more: str) -> str:
    """The form of a verb that goes with a number."""
    return one if n == 1 else more


def shown(value, blank: str = "unknown") -> str:
    return blank if value is None else f"{value:,}" if isinstance(value, int) else f"{value:,.1f}"


def one_decimal(value: float | None) -> float | None:
    return None if value is None else round(round(value, 9), 1)


def md(text) -> str:
    """Text that cannot break a Markdown table."""
    return sitecrawl.collapse(str("" if text is None else text)).replace("|", "\\|")


def md_table(headers: list[str], rows: list[list]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    return lines + ["| " + " | ".join(md(c) for c in row) + " |" for row in rows]


def capped(rows: list, file: str) -> list[str]:
    """The line below a list that was cut."""
    return ["", f"And {len(rows) - LIST_SHOWN:,} more, in {file}."] if len(rows) > LIST_SHOWN else []


def total_of(values):
    """The sum of the known values. None when none is known, because unknown is not zero."""
    known = [v for v in values if v is not None]
    return sum(known) if known else None


def add_up(rows: list[dict]) -> dict:
    """Clicks, impressions and position of several rows. The position is weighted by impressions."""
    placed = [(r["position"], 1 if r.get("impressions") is None else r["impressions"]) for r in rows if r.get("position")]
    weight = sum(w for _, w in placed)
    return {"clicks": total_of(r.get("clicks") for r in rows), "impressions": total_of(r.get("impressions") for r in rows),
            "position": sum(p * w for p, w in placed) / weight if weight else None}


def bare_host(url_or_host: str) -> str:
    host = urlsplit(url_or_host).netloc if "://" in url_or_host else url_or_host
    return host[4:] if host.startswith("www.") else host


# ---------------------------------------------------------------------------
# Words, phrases and sentences
# ---------------------------------------------------------------------------

def fold(word: str) -> str:
    """A word without a possessive, a plural -s or -es, -ing, -ed and a final -e, so "desk" and "desks" meet.

    Deliberately crude: it cuts letters and knows no grammar. FOLD_LETTERS keeps "care" apart from "car".
    """
    word = re.sub(r"'s$", "", word)
    word = re.sub(r"(?<=\w)(ss|x|ch|sh)es$", r"\1", word)
    word = re.sub(r"(?<=\w\w)([^s])s$", r"\1", word)
    word = re.sub(r"(?<=\w{%d})(ing|ed)$" % FOLD_LETTERS, "", word)
    return re.sub(r"(?<=\w{%d})e$" % FOLD_LETTERS, "", word)


PLAIN_MARKS = str.maketrans({
    **dict.fromkeys("\u2018\u2019\u201a\u2032", "'"), **dict.fromkeys("\u201c\u201d\u201e\u00ab\u00bb\u2033", '"'),
    **dict.fromkeys("\u2013\u2014\u2011", "-")})


def plain(text: str) -> str:
    """One form for comparing texts: composed accents, straight quotes, plain hyphens, single spaces, lower case."""
    return sitecrawl.collapse(unicodedata.normalize("NFC", text).translate(PLAIN_MARKS)).lower()


def words_of(text: str) -> list[str]:
    """The words of a text in lower case, in order."""
    return sitecrawl.WORD_RE.findall(unicodedata.normalize("NFKC", text).lower().replace("\u2019", "'"))


def is_generic(text: str) -> bool:
    return " ".join(words_of(text)) in GENERIC_ANCHORS


def places_of(words: str, text: str) -> list[re.Match]:
    """Everywhere the words stand in the text as whole words. Give both in one form, such as that of plain()."""
    return list(re.finditer(r"(?<!\w)" + re.escape(words) + r"(?!\w)", text)) if words else []


def stands_in(words: str, text: str) -> re.Match | None:
    """The first place where the words stand in the text."""
    return next(iter(places_of(words, text)), None)


def holds_run(long: tuple, short: tuple) -> bool:
    """Whether the words of `short` stand in `long` in one piece."""
    return bool(short) and any(long[i:i + len(short)] == short for i in range(len(long) - len(short) + 1))


class Vocabulary:
    """Which words of a text count."""

    def __init__(self, stopwords):
        self.stop = FUNCTION_WORDS | {w.lower() for w in stopwords}
        self.folded_stop = {fold(w.lower()) for w in stopwords}

    def tokens(self, text: str) -> list[tuple[int, str, int, int]]:
        """(place among all words, folded word, start, end) of every content word of a text."""
        found = []
        for n, match in enumerate(sitecrawl.WORD_RE.finditer(text)):
            word = unicodedata.normalize("NFKC", match.group()).lower().replace("\u2019", "'")
            if word not in self.stop and fold(word) not in self.folded_stop:
                found.append((n, fold(word), match.start(), match.end()))
        return found

    def content(self, text: str) -> tuple:
        """The folded content words of a text, in order."""
        return tuple(t[1] for t in self.tokens(unicodedata.normalize("NFC", text)))

    def breaks(self, text: str) -> frozenset:
        """The pairs of neighbouring content words that punctuation parts in a phrase, as in "Desk height: how high"."""
        text = unicodedata.normalize("NFC", text)
        return parted_pairs(text, self.tokens(text))


class Brand:
    """The user's brand words and phrases, looked for as they are written. A plural or possessive ending is allowed."""

    def __init__(self, names):
        self.names = [words for words in map(words_of, names) if words]

    def held_by(self, text: str) -> bool:
        words = words_of(text)
        for name in self.names:
            ends = {name[-1], name[-1] + "s", name[-1] + "'s"}
            for start in range(len(words) - len(name) + 1):
                part = words[start:start + len(name)]
                if part[:-1] == name[:-1] and part[-1] in ends:
                    return True
        return False


TITLE_SPLIT_RE = re.compile(r"( (?:\||-|\u2013|\u2014|\u00b7|::|\u00bb) )")


def site_names(titles: list[str]) -> set[str]:
    """Title pieces that stand first or last on at least half of the pages: the name of the site."""
    seen = Counter()
    for title in titles:
        pieces = TITLE_SPLIT_RE.split(title)
        if len(pieces) > 1:
            seen.update({pieces[0].casefold(), pieces[-1].casefold()})
    needed = max(SITE_NAME_MIN_PAGES, len(titles) * SITE_NAME_SHARE)
    return {piece for piece, count in seen.items() if count >= needed}


def clean_title(title: str, names: set[str]) -> str:
    pieces = TITLE_SPLIT_RE.split(title)
    while len(pieces) > 1:
        if pieces[-1].casefold() in names:
            pieces = pieces[:-2]
        elif pieces[0].casefold() in names:
            pieces = pieces[2:]
        else:
            break
    return "".join(pieces)


def address_phrase(url: str) -> str:
    """The words of the last part of an address, without a file ending."""
    parts = [p for p in urlsplit(url).path.split("/") if p]
    last = re.sub(r"\.(?:html?|php|aspx?|jsp)$", "", unquote(parts[-1]), flags=re.IGNORECASE) if parts else ""
    return sitecrawl.collapse(re.sub(r"[-_+.]+", " ", last))


def phrases_of(url: str, name: str, searches: list[dict], vocabulary: Vocabulary, brand: Brand) -> list[dict]:
    """The words a link to a page could carry: its searches, its name, the words of its address. No repeats."""
    texts = [("search", s["query"]) for s in searches if not brand.held_by(s["query"])][:SEARCH_PHRASES]
    texts.append(("name", name))
    address = address_phrase(url)
    if len(set(vocabulary.content(address))) >= PHRASE_MIN_WORDS:
        texts.append(("address", address))
    found, seen = [], set()
    for kind, text in texts:
        words = vocabulary.content(text)
        if words and words not in seen:
            seen.add(words)
            found.append({"kind": kind, "text": text})
    return found


SENTENCE_END_RE = re.compile(r"(?<=[.!?\u2026])\s+")
SHORT_FORM_RE = re.compile(r"(?:^|\W)(?:[^\W\d_]|" + "|".join(map(re.escape, SHORT_FORMS)) + r")\.$", re.IGNORECASE)


def split_sentences(line: str) -> list[str]:
    """The sentences of one line. A short form such as "e.g." and a next word in lower case do not end one."""
    pieces, start = [], 0
    for gap in SENTENCE_END_RE.finditer(line):
        if not line[gap.end():gap.end() + 1].islower() and not SHORT_FORM_RE.search(line[start:gap.start()]):
            pieces.append(line[start:gap.start()])
            start = gap.end()
    return pieces + [line[start:]]


def sentences_of(main: dict) -> list[str]:
    """The sentences of a page's main text: no headings, no labels, no lists that run on."""
    headings = {plain(h["text"]) for h in main.get("headings", [])}
    found = []
    for line in unicodedata.normalize("NFC", main.get("text") or "").split("\n"):
        if plain(line[:sitecrawl.MAX_HEADING_CHARS]) in headings:
            continue
        for sentence in split_sentences(line):
            sentence = sentence.strip()
            if len(sentence) <= MAX_SENTENCE_CHARS and len(sitecrawl.WORD_RE.findall(sentence)) >= MIN_SENTENCE_WORDS:
                found.append(sentence)
    return found


def shortest_run(words: frozenset, tokens: list[tuple]) -> tuple[int, int] | None:
    """(first, last) token of the shortest stretch that holds all the words. The first one, when several are equal."""
    last: dict[str, int] = {}
    best = None
    for i, token in enumerate(tokens):
        if token[1] not in words:
            continue
        last[token[1]] = i
        if len(last) == len(words):
            start = min(last.values())
            if best is None or token[0] - tokens[start][0] < tokens[best[1]][0] - tokens[best[0]][0]:
                best = (start, i)
    return best


# Punctuation that parts the words on its two sides. An apostrophe and a hyphen inside a word do not.
BREAK_RE = re.compile("[,;:()\\[\\]{}\"!?\u2026\u2018\u201a\u201c\u201d\u201e\u00ab\u00bb\u2039\u203a\u2013\u2014]|\\.{3}|\\s-\\s")
OPENING_MARKS = "([\"'\u2018\u201a\u201c\u201e"
CLOSING_MARKS = ".,;:!?)]\"'\u2026\u2019\u201d"


def parted_pairs(text: str, tokens: list[tuple]) -> frozenset:
    """Every two neighbouring content words of a text with punctuation between them."""
    return frozenset((a[1], b[1]) for a, b in zip(tokens, tokens[1:]) if BREAK_RE.search(text, a[2], b[3]))


def words_to_link(sentence: str, stretch: list[tuple], breaks: frozenset) -> str:
    """The text of a stretch of content words, widened to whole chunks: "A/B testing" and not "B testing".

    No words when punctuation stands between them, because a link across a comma or a bracket reads as two things.
    `breaks` are the pairs that punctuation parts in the phrase itself.
    """
    if not parted_pairs(sentence, stretch) <= breaks:
        return ""
    start, end = stretch[0][2], stretch[-1][3]
    left, right = start, end
    while left and not sentence[left - 1].isspace():
        left -= 1
    while right < len(sentence) and not sentence[right].isspace():
        right += 1
    while left < start and sentence[left] in OPENING_MARKS:
        left += 1
    while right > end and sentence[right - 1] in CLOSING_MARKS:
        right -= 1
    # "desk(s)" or two words joined by a long dash: the rest of the chunk is another thing.
    start = start if BREAK_RE.search(sentence[left:start]) else left
    end = end if BREAK_RE.search(sentence[end:right]) else right
    return sentence[start:end]


def match(kind: str, phrase: tuple, sentence: str, tokens: list[tuple], breaks: frozenset = frozenset()) -> dict | None:
    """How a phrase fits a sentence: the level, the proposed words and the content words that were matched."""
    folded = tuple(t[1] for t in tokens)
    for i in range(len(folded) - len(phrase) + 1):
        stretch = tokens[i:i + len(phrase)]
        if folded[i:i + len(phrase)] == phrase and parted_pairs(sentence, stretch) <= breaks:
            return {"level": EXACT, "anchor": words_to_link(sentence, stretch, breaks), "matched": frozenset(phrase)}
    held = frozenset(phrase) & frozenset(folded)
    if held == frozenset(phrase):
        level = WORDS
    elif kind != "search" and len(set(phrase)) >= MOST_MIN_WORDS and len(held) >= SHARED_WORDS_MIN:
        level = MOST
    else:
        return None
    first, last = shortest_run(held, tokens)
    anchor = words_to_link(sentence, tokens[first:last + 1], breaks)
    return {"level": level, "anchor": anchor if len(words_of(anchor)) <= MAX_ANCHOR_WORDS else "", "matched": held}


# ---------------------------------------------------------------------------
# Reading the user's files
# ---------------------------------------------------------------------------

ADDRESS_HEADER_RE = re.compile(r"\b(?:pages?|urls?|address(?:es)?)\b")


def looks_like_address(value: str) -> bool:
    return "://" in value or value.startswith("/")


def read_addresses(path: str) -> tuple[list[str], str]:
    """(the addresses of a list, how the file was read)."""
    if not path.lower().endswith((".csv", ".tsv")):
        try:
            lines = [line.strip() for line in read_text(path).splitlines()]
        except OSError as e:
            raise InputProblem(f"Cannot read {path}: {e.strerror}.") from None
        found, how = [line for line in lines if line and not line.startswith("#")], "one address per line"
    else:
        table = Table(path, os.path.basename(path))
        columns = table.find(ADDRESS_HEADER_RE, NOT_URL_RE)
        if not columns:
            raise table.problem('the page (a header with "url", "page" or "address" in it)')

        def filled(i: int) -> list[str]:
            return [r[i].strip() for r in table.rows if r[i].strip()]
        column = next((i for i in columns if any(map(looks_like_address, filled(i)))), columns[0])
        found, how = filled(column), f'read "{table.headers[column]}" as the page'
    if not found:
        raise InputProblem(f"{path} holds no address.")
    return found, f"{os.path.basename(path)}: {how}, {many(len(found), 'address', 'addresses')}."


def read_priorities(values: list[str], host: str) -> tuple[list[tuple[str, str]], list[str]]:
    """((address, where it was named) for --priority in its order, notes). A value is an address or a file."""
    found, notes = [], []
    for value in values:
        if os.path.isfile(value):
            addresses, note = read_addresses(value)
            found += [(address, os.path.basename(value)) for address in addresses]
            notes.append(note)
        elif looks_like_address(value) or bare_host(value.split("/")[0].lower()) == host:
            found.append((value, "--priority"))
        else:
            raise InputProblem(f"--priority {value}: this is neither a file nor a web address. Write the full address of the page.")
    return found, notes


def file_notes(export: dict, filters: bool = True) -> list[str]:
    """What the reader of an export has to say about it: columns, filters with the period, gaps."""
    notes = list(export["notes"])
    if filters and export.get("filters"):
        notes.append(f"{export['file']}, filters recorded in the zip: "
                     + "; ".join(": ".join(c for c in r if c) for r in export["filters"]) + ".")
    elif filters:
        notes.append(f"{export['file']} does not say which period it covers.")
    unusable = export["unusable"] if isinstance(export["unusable"], int) else len(export["unusable"])
    if unusable:
        notes.append(f"{export['file']}: {many(unusable, 'row')} could not be read.")
    if export["row_count"] >= GSC_EXPORT_ROWS:
        notes.append(f"{export['file']} holds {export['row_count']:,} rows. The Search Console screen exports at most {GSC_EXPORT_ROWS:,}, "
                     "so pages or searches may be missing.")
    return notes


# The names of the columns in the Links report are not documented, so they are found by their words.
INTERNAL_COUNTS = {"google_internal_links": (re.compile(r"\blinks\b"), re.compile(r"\b(?:external|per|average|change|difference)\b"))}


def read_inputs(args, host: str) -> dict:
    """Every file the user gave. Read before the crawl, so that a mistake in one stops the step early."""
    priority, notes = read_priorities(args.priority, host)
    pages = []
    for path in args.pages:
        addresses, note = read_addresses(path)
        pages += [(address, os.path.basename(path)) for address in addresses]
        notes.append(note)
    data = {"priority": priority, "pages": pages, "gsc_pages": None, "gsc_queries": [], "links": [], "notes": notes}
    if args.gsc_pages:
        data["gsc_pages"] = read_pages_export(args.gsc_pages)
        notes += file_notes(data["gsc_pages"])
    for path in args.gsc_queries:
        export = read_queries_export(path)
        page = None if export["has_page"] else page_filter(export["filters"])
        if not export["has_page"] and page is None:
            raise InputProblem(
                f"{path} holds searches without the page they belong to, so they cannot be matched. Give a file with a query column and a "
                "page column, or set a filter for one page in the performance report, export it, and give the zip as it is: the zip records "
                "the page. A CSV taken out of the zip does not.")
        data["gsc_queries"].append((export, page))
        notes += file_notes(export) + ([f"{export['file']}: searches of {page}."] if page else [])
    for path, counts, needed in ((args.gsc_links_internal, INTERNAL_COUNTS, ("google_internal_links",)),
                                 (args.gsc_links_external, LINK_COUNTS, ("external_links", "linking_sites"))):
        if path:
            export = read_counts_export(path, "Top linked pages.csv", counts, needed)
            data["links"].append(export)
            notes += file_notes(export, filters=False)
    if data["links"]:
        notes.append(f"The Links report of Search Console is a sample of at most {GSC_EXPORT_ROWS:,} rows. It holds links Google found over "
                     "time that may be gone, and does not say which carry nofollow. Its figures change no reason here.")
    return data


# ---------------------------------------------------------------------------
# Step 1: reading the site
# ---------------------------------------------------------------------------

def crawl_site(args, fetch, sleep, now) -> dict:
    crawler = sitecrawl.Crawler(
        sitecrawl.start_url_from(args.site), fetch=fetch, sleep=sleep, now=now, log=lambda line: print(line, flush=True),
        max_pages=args.max_pages, delay=args.delay, timeout=args.timeout, include=args.include, exclude=args.exclude,
        include_subdomains=args.include_subdomains, ignore_robots=args.ignore_robots, user_agent=args.user_agent,
        max_urls_per_path=args.max_urls_per_path, keep_text=True, assets=False, host_variants=False, probe=False, check_external=0)
    print(f"Reading {crawler.scope_host}: up to {many(args.max_pages, 'page')}, {args.delay:g} seconds between requests."
          + (f" The waiting alone takes at most about {args.max_pages * args.delay / 60:.1f} minutes." if args.delay else ""), flush=True)
    crawl = crawler.run()
    last = crawl["start_chain"][-1] if crawl["start_chain"] else {}
    if last.get("status") == 0:
        raise InputProblem(f"Could not reach {last['url']}: {last.get('error')}. Nothing was written.")
    return crawl


def read_crawl(folder: str) -> dict:
    """A crawl by sitecrawl.py that holds the text of its pages."""
    path = os.path.join(folder, CRAWL_FILE)
    crawl = load_json(path, f"Give a folder that holds a {CRAWL_FILE}.")
    if not isinstance(crawl, dict) or (crawl.get("meta") or {}).get("tool") != sitecrawl.TOOL:
        raise InputProblem(f"{path} is not a crawl of a site.")
    if not any("text" in (r["page"] or {}).get("main", {}) for r in crawl["pages"]):
        raise InputProblem(f"{path} was made without the text of the pages, so no sentence can be found in it. Leave --crawl out, and this "
                           "tool reads the site itself.")
    return crawl


def get_crawl(args, fetch, sleep, now) -> dict:
    """The crawl of this run: the one in the folder, a copy of another one, or a new one."""
    path = os.path.join(args.out, CRAWL_FILE)
    if os.path.exists(args.out) and not os.path.isdir(args.out):
        raise InputProblem(f"{args.out} is a file, not a folder.")
    held = os.path.exists(path)
    if held and not args.force:
        raise InputProblem(f"{args.out} already holds {CRAWL_FILE}. Pass --force to measure again with the crawl that is there, or "
                           "--force --recrawl to read the site again.")
    if args.crawl and args.recrawl:
        raise InputProblem("--crawl takes a crawl that exists, and --recrawl reads the site again. Give one of them.")
    if args.crawl:
        crawl = checked_host(read_crawl(args.crawl), args.site)
        print(f"Using the crawl in {args.crawl}, made on {crawl['meta']['finished_at'][:10]}.")
    elif held and not args.recrawl:
        crawl = checked_host(read_crawl(args.out), args.site)
        print(f"Reusing the crawl in {args.out}, made on {crawl['meta']['finished_at'][:10]}. --recrawl reads the site again.")
        return crawl
    else:
        crawl = crawl_site(args, fetch, sleep, now)
    os.makedirs(args.out, exist_ok=True)
    save_text(path, json_text(crawl))
    return crawl


def checked_host(crawl: dict, site: str) -> dict:
    """The crawl, when it is of the site the user named."""
    given = bare_host(sitecrawl.start_url_from(site))
    if given not in (bare_host(crawl["meta"]["scope_host"]), bare_host(crawl["meta"]["start_url"])):
        raise InputProblem(f"The crawl is of {crawl['meta']['scope_host']}, and --site names {given}.")
    return crawl


def rebuild_robots(record: dict) -> sitecrawl.Robots:
    """The rules of one robots.txt as the crawl kept them."""
    lines = []
    for group in record["groups"]:
        lines += [f"User-agent: {agent}" for agent in group["user_agents"]]
        lines += [f"{rule['type']}: {rule['path']}" for rule in group["rules"]]
        if group["crawl_delay"] is not None:
            lines.append(f"crawl-delay: {group['crawl_delay']}")
        if not group["rules"]:
            lines.append("disallow:")       # keeps this group apart from the next one
    return sitecrawl.Robots.parse("\n".join(lines))


class ExtraReader(sitecrawl.Crawler):
    """Reads single addresses the crawl did not reach, with the crawl's scope and robots.txt. Follows no link."""

    def __init__(self, crawl: dict, known, args, fetch, sleep, now):
        super().__init__(crawl["meta"]["start_url"], fetch=fetch, sleep=sleep, now=now, log=lambda line: print(line, flush=True),
                         delay=args.delay, timeout=args.timeout, ignore_robots=args.ignore_robots, user_agent=args.user_agent,
                         include_subdomains=crawl["meta"]["include_subdomains"], keep_text=True)
        self.scope_host = crawl["meta"]["scope_host"]
        self.known = known
        self._requests = 1                  # the crawl came before, so the first request waits too
        for record in [crawl["robots"], *crawl["robots_other_hosts"]]:
            if record:
                self._robots["{0.scheme}://{0.netloc}".format(urlsplit(record["url"]))] = (record, rebuild_robots(record))

    def read(self, url: str) -> dict | None:
        """Read one address and where it redirects to. Returns what stopped it, or None."""
        for _ in range(MAX_HOPS + 1):
            if url in self.known or url in self.pages:
                return None
            allowed = self.verdicts(url)["crawler"]
            if not allowed and not self.settings["ignore_robots"]:
                # No answer from robots.txt is a no, as it is for the crawler beyond its first page.
                return {"url": url, "reason": "robots" if allowed is False else "robots_unread"}
            self._discover(url, "given", None)
            target = self._fetch_page(url)["redirect_to"]
            if not target or not self.in_scope(target):
                return None
            url = target
        return None


def given_address(value: str, site: Site, in_scope) -> str | None:
    """An address the user or an export names, as the crawl would write it. None when it is not on this site."""
    url = site.absolute(value)
    if url is None:
        return None
    url = without_tracking(url)
    if bare_host(url) == site.host:         # http, https and www. are one site here, as in every comparison of an export
        parts = urlsplit(url)
        return site.root + parts.path + (f"?{parts.query}" if parts.query else "")
    return url if in_scope(url) else None


def read_extra(crawl: dict, inputs: dict, args, fetch, sleep, now) -> dict:
    """Read the addresses the user or Search Console names and the crawl never met."""
    path, started = os.path.join(args.out, EXTRA_FILE), crawl["meta"]["started_at"]
    earlier = []
    if os.path.exists(path) and not args.recrawl:
        held = load_step(args.out, EXTRA_FILE, "measure")
        earlier = held["pages"] if held["crawl_started_at"] == started else []
    site = Site({**crawl, "pages": crawl["pages"] + earlier})
    reader = ExtraReader(crawl, set(site.records) | set(site.not_fetched), args, fetch, sleep, now)
    known = {loose_key(url) for url in [*site.records, *site.not_fetched]}
    rows = inputs["gsc_pages"]["rows"] if inputs["gsc_pages"] else []
    exported = sorted(rows, key=lambda r: (-(r["current"].get("impressions") or 0), r["url"]))
    waiting, elsewhere = {}, []
    for value, file in inputs["priority"] + inputs["pages"] + [(r["url"], inputs["gsc_pages"]["file"]) for r in exported]:
        url = given_address(value, site, reader.in_scope)
        elsewhere += [{"address": value, "file": file}] if url is None else []
        if url and loose_key(url) not in known:
            waiting.setdefault(loose_key(url), url)
    todo, not_read = list(waiting.values()), []
    if todo:
        n = min(len(todo), MAX_EXTRA)
        print(f"Reading {many(n, 'address', 'addresses')} that the crawl did not meet, {args.delay:g} seconds between requests.", flush=True)
    for url in todo[:MAX_EXTRA]:
        stopped = reader.read(url)
        if stopped:
            not_read.append(stopped)
    not_read += [{"url": url, "reason": "limit"} for url in todo[MAX_EXTRA:]]
    extra = {"tool": TOOL, "crawl_started_at": started, "pages": earlier + list(reader.pages.values()),
             "not_read": list({n["url"]: n for n in not_read}.values()), "on_another_site": len(elsewhere),
             "on_another_site_examples": elsewhere[:EXAMPLES_KEPT]}
    save_text(path, json_text(extra))
    return extra


# ---------------------------------------------------------------------------
# States and the link graph
# ---------------------------------------------------------------------------

def rules_for_google(record: dict) -> list[str]:
    """The robots rules of a page that count for Google, from its meta tags and its header."""
    meta = record["page"]["meta_robots"] if record["page"] else {}
    return (meta.get("robots", []) + meta.get("googlebot", []) + record["x_robots"].get("*", [])
            + record["x_robots"].get("googlebot", []))


def canonical_of(record: dict) -> str | None:
    """The canonical address a page gives, HTML first, then the header."""
    html = [c["url"] for c in record["page"]["canonicals"]] if record["page"] else []
    return next((url for url in html + [record["header_canonical"]] if url), None)


def moves_to(record: dict) -> str | None:
    """Where a redirect leads. A meta refresh of 0 seconds counts: Google lists it with the permanent redirects."""
    refresh = record["page"]["meta_refresh"] if record["page"] else None
    if refresh and refresh["seconds"] == 0 and refresh["url"] and refresh["url"] != record["url"]:
        return refresh["url"]
    return record["redirect_to"]


def state_of(record: dict) -> tuple[str, str]:
    """(state, why) of an address that was requested. The rules for a page are those of seo-technical-audit."""
    status = record["status"]
    if 300 <= status < 400:
        return REDIRECT, f"{status} to {record['redirect_to'] or 'no usable address'}"
    if status == 0 or record["error"]:
        return ERROR, f"no full answer ({record['error']})"
    if status != 200:
        return ERROR, f"answered {status}"
    if not record["is_html"] or not record["page"]:
        return NOT_HTML, record["content_type"] or "no content type"
    if moves_to(record):
        return REDIRECT, f"meta refresh of 0 seconds to {moves_to(record)}"
    if record["robots"]["googlebot"] is False:
        return BLOCKED, f"robots.txt closes it to Googlebot ({record['robots']['googlebot_rule']})"
    rules = rules_for_google(record)
    if "noindex" in rules or "none" in rules:
        return NOINDEX, "it asks to stay out of search"
    canonical = canonical_of(record)
    if canonical and canonical != record["url"]:
        return CANONICAL, f"it names {canonical} as the main address"
    return PAGE, ""


class SiteMap:
    """Every address with its state, and the links between the pages."""

    def __init__(self, crawl: dict, extra: dict):
        self.records = {r["url"]: r for r in crawl["pages"]}
        for record in extra["pages"]:
            self.records.setdefault(record["url"], record)
        self.start = crawl["start_chain"][-1]["url"] if crawl["start_chain"] else crawl["meta"]["start_url"]
        self.states = {url: state_of(record) for url, record in self.records.items()}
        for entry in crawl["not_fetched"] + extra["not_read"]:
            if entry["url"] in self.states:
                continue
            if entry["reason"] == "robots":
                may = " Googlebot may read it" if entry.get("googlebot_allowed") else ""
                self.states[entry["url"]] = BLOCKED, "robots.txt closes it to this tool" + (f".{may}" if may else "")
            else:
                self.states[entry["url"]] = NOT_READ, UNREAD.get(entry["reason"], entry["reason"])
        self.in_sitemap = {e["url"] for e in crawl["sitemaps"]["urls"] if e["url"]}
        scope = crawl["meta"]["scope_host"]
        for url in sorted(self.in_sitemap):
            if urlsplit(url).netloc == scope:
                self.states.setdefault(url, (NOT_READ, "named in the sitemap only"))
        self.pages = [url for url, (state, _) in self.states.items() if state == PAGE]
        self.list_pages = {url for url in self.pages if PAGED_RE.search(url)}
        self.sources = [url for url in self.pages if url not in self.list_pages]
        self._ends: dict[str, tuple] = {}
        self._read_links()

    def is_page(self, url: str) -> bool:
        return self.states.get(url, ("",))[0] == PAGE

    def end_of(self, url: str) -> tuple[str | None, bool, str]:
        """(where a link ends or None for a loop, whether a redirect was on the way, how: direct, redirect or canonical)."""
        if url not in self._ends:
            here, seen = url, []
            while here is not None and here in self.records and self.states[here][0] == REDIRECT and moves_to(self.records[here]):
                seen.append(here)
                here = moves_to(self.records[here])
                if here in seen or len(seen) > MAX_HOPS:
                    here = None
            how = "redirect" if seen else "direct"
            if here in self.records and self.states[here][0] == CANONICAL and self.is_page(canonical_of(self.records[here])):
                here, how = canonical_of(self.records[here]), "canonical"
            self._ends[url] = here, bool(seen), how
        return self._ends[url]

    def _read_links(self) -> None:
        """Every internal link of every page, with its end, whether it is followed, and whether it stands in the text."""
        self.links: list[dict] = []
        repeated: dict[tuple, set] = {}
        for source in self.pages:
            record = self.records[source]
            rules = rules_for_google(record)
            closed = "nofollow" in rules or "none" in rules
            for link in record["page"]["links"]:
                if not link["internal"]:
                    continue
                end, redirected, how = self.end_of(link["url"])
                if end == source:
                    continue
                text = sitecrawl.collapse(link["text"])
                entry = {"source": source, "to": link["url"], "end": end, "redirected": redirected, "how": how, "words": text,
                         "followed": not (closed or {"nofollow", "sponsored", "ugc"} & set(link["rel"])),
                         "place": TEXT if link["in_main"] else TEMPLATE, "in_main": link["in_main"]}
                self.links.append(entry)
                if entry["followed"] and entry["in_main"]:
                    repeated.setdefault((text.lower(), end), set()).add(source)
        needed = max(REPEAT_MIN_COUNT, math.ceil(REPEAT_SHARE * len(self.pages)))
        self.repetition_used = len(self.pages) >= REPEAT_MIN_PAGES
        if self.repetition_used:
            for entry in self.links:
                if entry["followed"] and entry["in_main"] and len(repeated[(entry["words"].lower(), entry["end"])]) >= needed:
                    entry["place"] = TEMPLATE
        self.text_pairs, followed, unfollowed, redirected, anchors = set(), set(), set(), set(), {}
        for entry in self.links:
            pair = entry["source"], entry["end"]
            if not entry["followed"]:
                unfollowed.add(pair)
                continue
            followed.add(pair)
            if entry["place"] == TEXT:
                self.text_pairs.add(pair)
            if entry["redirected"]:
                redirected.add(pair)
            anchors.setdefault(entry["end"], {}).setdefault((entry["place"], entry["words"]), set()).add(entry["source"])
        self.followed_pairs, self.nofollow_pairs = followed, unfollowed - followed
        self.text_in = Counter(end for _, end in self.text_pairs)
        self.links_in = Counter(end for _, end in followed)
        self.nofollow_in = Counter(end for _, end in self.nofollow_pairs)
        self.via_redirect = Counter(end for _, end in redirected)
        self.text_out = Counter(source for source, _ in self.text_pairs)
        self.anchors = {end: [{"words": words, "place": place, "pages": len(pages)} for (place, words), pages in sorted(
            found.items(), key=lambda f: (f[0][0] != TEXT, -len(f[1]), f[0][1]))] for end, found in anchors.items()}

    def sitewide(self, url: str) -> bool | None:
        """Whether half of the pages link to it. None when too few pages were read to say so."""
        if len(self.pages) < SITEWIDE_MIN_PAGES:
            return None
        return self.links_in[url] >= SITEWIDE_SHARE * len(self.pages)

    def can_need_links(self, url: str) -> bool:
        return self.is_page(url) and url != self.start and url not in self.list_pages

    def median(self) -> float | None:
        counts = sorted(self.text_in[url] for url in self.pages if self.can_need_links(url))
        if not counts:
            return None
        half = len(counts) // 2
        return float(counts[half]) if len(counts) % 2 else (counts[half - 1] + counts[half]) / 2


def links_to_fix(site: SiteMap) -> list[dict]:
    """Existing links that are worth a change, grouped by problem, address, words and place."""
    groups: dict[tuple, set] = {}
    for link in site.links:
        end, problems = link["end"], []
        if end is None or site.states.get(end, ("",))[0] == ERROR:
            problems = [TO_ERROR]
        elif site.is_page(end) and not link["followed"]:
            problems = [NOFOLLOW]
        elif site.is_page(end):
            problems = [NO_WORDS] if not words_of(link["words"]) else [GENERIC_WORDS] if is_generic(link["words"]) else []
            problems += [VIA_REDIRECT] if link["redirected"] else []
        for problem in problems:
            groups.setdefault((problem, link["to"], end, link["words"], link["place"]), set()).add(link["source"])
    order = list(FIXES)
    rows = [{"problem": problem, "to": to, "final": end or "", "words": words, "place": place, "pages": len(sources),
             "examples": sorted(sources)[:EXAMPLES_KEPT], "basis": FIXES[problem][0], "fix": FIXES[problem][1]}
            for (problem, to, end, words, place), sources in groups.items()]
    return sorted(rows, key=lambda r: (order.index(r["problem"]), -r["pages"], r["to"], r["words"], r["place"]))


# ---------------------------------------------------------------------------
# Search Console
# ---------------------------------------------------------------------------

class Figures:
    """The figures of every page from the user's exports. A figure that is not known is None."""

    def __init__(self, inputs: dict, where: Site):
        self.pages: dict[str, dict] = {}
        self.searches: dict[str, list[dict]] = {}
        self.counts: dict[str, dict] = {}
        self.unmatched: dict[str, dict] = {}
        self.notes: list[str] = []
        self.positions_known = False
        if inputs["gsc_pages"]:
            groups: dict[str, list[dict]] = {}
            for row in inputs["gsc_pages"]["rows"]:
                url = self._locate(where, row["url"], row["current"].get("impressions"), "Pages export")
                if url:
                    groups.setdefault(url, []).append(row["current"])
            self.pages = {url: add_up(rows) for url, rows in groups.items()}
            self._check_match(inputs["gsc_pages"], len(groups))
        by_page: dict[str, dict[str, list[dict]]] = {}
        seen: set[tuple] = set()
        for export, page in inputs["gsc_queries"]:
            here, repeated, matched = set(), 0, 0
            for row in export["rows"]:
                url = self._locate(where, page or row["url"], row.get("impressions"), "searches")
                query = sitecrawl.collapse(row["query"]).lower()
                key = (loose_key(without_tracking(page or row["url"])), query)
                matched += url is not None
                if key in seen:
                    repeated += 1           # an earlier file gave this search for this page
                    continue
                here.add(key)
                if url:
                    by_page.setdefault(url, {}).setdefault(query, []).append(row)
            seen |= here
            self._check_match(export, matched)
            if repeated:
                self.notes.append(f"{export['file']} repeats {many(repeated, 'search', 'searches')} of an earlier file. The figures of the "
                                  "first file were kept.")
        for url, found in by_page.items():
            rows = [{"query": query, **add_up(lines)} for query, lines in found.items()]
            self.searches[url] = sorted(rows, key=lambda r: (-(r["impressions"] or 0), -(r["clicks"] or 0), r["query"]))
        for export in inputs["links"]:
            missed = []
            for row in export["rows"]:
                url = where.locate(row["url"])[0]
                missed += [row["url"]] if url is None else []
                for name in (n for n in row if n != "url" and url):
                    held = self.counts.setdefault(url, {}).get(name)
                    # Two spellings of one page: links add up. Sites may be the same ones, so the higher figure stands.
                    both = row[name] if held is None else max(held, row[name]) if name == "linking_sites" else held + row[name]
                    self.counts[url][name] = both
            if missed:
                self.notes.append(f"{export['file']}: {many(len(missed), 'row')} {verb(len(missed), 'matches', 'match')} no page that was read: "
                                  f"{named(missed[:EXAMPLES_KEPT], len(missed))}.")
        for rows in [self.pages.values(), *self.searches.values()]:
            self.positions_known |= any(r["position"] is not None and r["impressions"] is not None for r in rows)

    def _locate(self, where: Site, value: str, impressions, source: str) -> str | None:
        url = where.locate(value)[0]
        if url is None:
            entry = self.unmatched.setdefault(value, {"url": value, "why": where.why_not_crawled(value), "impressions": {}})
            entry["impressions"][source] = total_of([entry["impressions"].get(source), impressions])
        return url

    def _check_match(self, export: dict, matched: int) -> None:
        if export["rows"] and not matched:
            self.notes.append(f"No row of {export['file']} matches a page that was read. Is it an export of another site?")

    def unmatched_rows(self) -> list[dict]:
        """Addresses of the exports that match no page. The higher figure of the two exports, not their sum."""
        rows = [{**u, "impressions": max((v for v in u["impressions"].values() if v is not None), default=None)}
                for u in self.unmatched.values()]
        return sorted(rows, key=lambda r: (-(r["impressions"] or 0), r["url"]))

    def weight(self, url: str, name: str):
        """Clicks or impressions of a page: from the Pages export, else what its known searches add up to."""
        value = self.pages.get(url, {}).get(name)
        return value if value is not None else total_of(s[name] for s in self.searches.get(url, []))

    def ranking(self, url: str) -> str | None:
        """Why a page counts as ranking 4 to 20, or None."""
        def in_range(row: dict) -> bool:
            position = one_decimal(row.get("position"))
            return position is not None and POSITION_FROM <= position <= POSITION_TO and (row["impressions"] or 0) >= MIN_IMPRESSIONS
        searches = self.searches.get(url)
        if searches:                    # the searches of a page say more than its average, so they alone decide
            best = next(filter(in_range, searches), None)
            return best and (f"\"{best['query']}\" stands at {one_decimal(best['position'])} with "
                             f"{many(best['impressions'], 'impression')}")
        own = self.pages.get(url)
        if own and in_range(own):
            return f"average position of the page {one_decimal(own['position'])} with {many(own['impressions'], 'impression')}"
        return None


# ---------------------------------------------------------------------------
# The pages, their reasons and their order
# ---------------------------------------------------------------------------

def page_rows(site: SiteMap, figures: Figures, vocabulary: Vocabulary, brand: Brand) -> dict[str, dict]:
    """One row for every address, with everything the inventory shows and more for the pages."""
    names = site_names([t for t in (site.records[url]["page"]["title"] for url in site.pages) if t])
    rows = {}
    for url in sorted(site.states, key=lambda u: (STATES.index(site.states[u][0]), u)):
        state, why = site.states[url]
        record = site.records.get(url)
        page = record["page"] if record else None
        # The links to an address that sends the reader on are counted at the page where they end.
        counted = state not in (REDIRECT, CANONICAL) or site.links_in[url] or site.nofollow_in[url]
        own, searches = figures.pages.get(url, {}), figures.searches.get(url, [])
        top = searches[0] if searches else {}
        row = {
            "url": url, "state": state, "why": why, "list_page": url in site.list_pages if state == PAGE else None,
            "is_start": url == site.start, "title": page["title"] if page else None, "depth": record["depth"] if record else None,
            "text_links_in": site.text_in[url] if counted else None,
            "template_links_in": site.links_in[url] - site.text_in[url] if counted else None,
            "nofollow_links_in": site.nofollow_in[url] if counted else None, "via_redirect": site.via_redirect[url] if counted else None,
            "text_links_out": site.text_out[url] if state == PAGE else None, "sitewide": site.sitewide(url) if state == PAGE else None,
            "in_sitemap": url in site.in_sitemap, "found_in": record["found_in"] if record else [],
            "clicks": own.get("clicks"), "impressions": own.get("impressions"), "position": one_decimal(own.get("position")),
            "top_search": top.get("query"), "top_search_position": one_decimal(top.get("position")),
            "top_search_impressions": top.get("impressions"), **{k: figures.counts.get(url, {}).get(k) for k in (
                "google_internal_links", "external_links", "linking_sites")},
            "reasons": [], "target": None, "decision": None, "links_planned": None}
        if state == PAGE:
            name = next((h for h in page["h1"] if h), "") or clean_title(page["title"] or "", names)
            row.update(name=name, phrases=phrases_of(url, name, searches, vocabulary, brand), anchors=site.anchors.get(url, []),
                       weight=figures.weight(url, "impressions"), known_clicks=figures.weight(url, "clicks"),
                       searches=[{**s, "position": one_decimal(s["position"])} for s in searches])
        rows[url] = row
    return rows


def reasons_of(url: str, site: SiteMap, figures: Figures, median: float | None, priority: list[str]) -> list[dict]:
    """Why a page needs links. A page can have several reasons."""
    if not site.can_need_links(url):
        return []
    found, text_in, links_in, depth = [], site.text_in[url], site.links_in[url], site.records[url]["depth"]
    if not links_in:
        n = site.nofollow_in[url]
        found.append((NO_LINKS, "no page that was read links to it" + (
            f" with a link that is followed. {many(n, 'page')} {verb(n, 'links', 'link')} to it with nofollow only" if n else "")))
    ranks = figures.ranking(url)
    if ranks and text_in < max(1, median) and not site.sitewide(url):
        found.append((FEW_LINKS, f"{ranks}, and {many(text_in, 'page')} {verb(text_in, 'links', 'link')} to it from the text "
                                 f"(median of the site: {median:g})"))
    if depth is not None and depth > DEEP_CLICKS:
        found.append((DEEP, f"{depth} clicks from the start page"))
    elif depth is None and links_in:
        found.append((DEEP, "it has links, but cannot be reached from the start page by following links"))
    if links_in and all(not words_of(a["words"]) or is_generic(a["words"]) for a in site.anchors[url]):
        found.append((GENERIC, "no link to it says what the page is about"))
    if url in priority:
        found.append((PRIORITY, "named as a page that matters"))
    return [{"reason": name, "why": why, "basis": BASES[name]} for name, why in found]


def target_order(row: dict, priority: list[str]) -> tuple:
    """Priority pages in their order, then pages with impressions, then the rest by reason."""
    if row["url"] in priority:
        return 0, priority.index(row["url"]), 0, row["url"]
    if row["weight"]:
        return 1, -row["weight"], 0, row["url"]
    return 2, 0, min(REASONS.index(r["reason"]) for r in row["reasons"]), row["url"]


def settle_priorities(values: list[str], where: Site, site: SiteMap) -> tuple[list[str], list[dict]]:
    """(priority pages that can be planned, in order, those that cannot with the reason). A redirect is followed."""
    planned, left = [], {}
    for value in values:
        url = given_address(value, where, lambda u: u in site.states)
        found = where.locate(value)[0] or url
        if url is None:
            left[value] = {"url": value, "state": "", "why": "it is not an address of this site"}
        elif site.can_need_links(found):
            if found not in planned:
                planned.append(found)
        elif site.is_page(found):
            why = "it is the start page" if found == site.start else "it is a numbered page of a list"
            left[found] = {"url": found, "state": PAGE, "why": why}
        else:
            state, why = site.states.get(found, (NOT_READ, "it was not read"))
            left[found] = {"url": found, "state": state, "why": why}
    return planned, list(left.values())


def held_addresses(site: SiteMap) -> dict[str, str]:
    """Loose spelling -> the address the run holds."""
    return {loose_key(url): url for url in reversed(list(site.states))}


def also_seen(crawl: dict, site: SiteMap, where: Site, inputs: dict, rows: dict[str, dict]) -> dict:
    """What is no link problem and worth a look. A list that would be empty is left out."""
    held = held_addresses(site)

    def find(value: str) -> str | None:
        url = given_address(value, where, lambda u: loose_key(u) in held)
        return url and (url if url in site.states else held.get(loose_key(url)))
    exported = inputs["gsc_pages"]["rows"] if inputs["gsc_pages"] else []
    searches = {(page or r["url"], r["query"]): r.get("impressions") for export, page in reversed(inputs["gsc_queries"])
                for r in reversed(export["rows"])}          # the first file counts
    pages: dict[str, list] = {}
    asked: dict[str, list] = {}
    for found, named_with in ((pages, [(r["url"], r["current"].get("impressions")) for r in exported]),
                              (asked, [(value, n) for (value, _), n in searches.items()])):
        for value, n in named_with:
            found.setdefault(find(value), []).append(n)
    listed = [value for value, _ in inputs["priority"] + inputs["pages"]] + [r["url"] for export in inputs["links"] for r in export["rows"]]
    not_pages = []
    for url in {*pages, *asked, *map(find, listed)} - {None}:
        state, why = site.states[url]
        if state != PAGE:
            shown_there = total_of(pages.get(url, []))
            not_pages.append({"url": url, "state": state, "why": why,
                              "impressions": total_of(asked.get(url, [])) if shown_there is None else shown_there})
    in_sitemap = {loose_key(url) for url in site.in_sitemap}
    unlisted = [{"url": url, "impressions": rows[url]["weight"]} for url in site.sources if in_sitemap and loose_key(url) not in in_sitemap]
    return {name: sorted(found, key=lambda r: (r["impressions"] is None, -(r["impressions"] or 0), r["url"]))[:ALSO_SEEN_ROWS]
            for name, found in (("not_pages", not_pages), ("not_in_sitemap", unlisted)) if found}


# ---------------------------------------------------------------------------
# Candidate sources and sentences
# ---------------------------------------------------------------------------

class Matcher:
    """Finds sentences for a page, and says when a sentence is probably taken by another link or another page."""

    def __init__(self, site: SiteMap, rows: dict[str, dict], vocabulary: Vocabulary):
        self.site, self.rows, self.vocabulary = site, rows, vocabulary
        self.sentences: list[tuple[str, str, list[tuple]]] = []        # (page, sentence, its content words)
        self.holding: dict[str, list[int]] = {}                        # content word -> sentences, in order
        self.owners: dict[tuple, list[tuple]] = {}                     # content words -> (page, kind, phrase, its breaks), no addresses
        self.named: dict[tuple, list[tuple]] = {}                      # sorted content words -> (whether a search only, page)
        self.link_words: dict[str, list[tuple[tuple, str]]] = {}
        self._names_in: dict[str, list[tuple[tuple, list[frozenset]]]] = {}
        for url in site.sources:
            name = rows[url]["name"]
            for phrase in rows[url]["phrases"]:
                kind, text, words = phrase["kind"], phrase["text"], vocabulary.content(phrase["text"])
                if words == vocabulary.content(name):       # a search with the words of the name is listed once, as a search
                    kind, text = "name", name
                self.named.setdefault(tuple(sorted(words)), []).append((kind == "search", url))
                if kind != "address" and len(set(words)) >= PHRASE_MIN_WORDS:
                    self.owners.setdefault(words, []).append((url, kind, text, vocabulary.breaks(text)))
        self.longest = max(map(len, self.owners), default=0)
        for link in site.links:
            words = tuple(words_of(link["words"]))
            if link["in_main"] and words and not is_generic(link["words"]):
                self.link_words.setdefault(link["source"], []).append((words, link["end"] or link["to"]))

    def index(self) -> None:
        """Read the sentences of every page once. Needed for candidates only."""
        for url in self.site.sources:
            for sentence in sentences_of(self.site.records[url]["page"]["main"]):
                tokens = self.vocabulary.tokens(sentence)
                for word in {t[1] for t in tokens}:
                    self.holding.setdefault(word, []).append(len(self.sentences))
                self.sentences.append((url, sentence, tokens))

    def linked_already(self, source: str, anchor: str) -> str | None:
        """The page that a link with these words, or with more or fewer of them, already leads to."""
        words = tuple(words_of(anchor))
        found = [(there != words, end) for there, end in self.link_words.get(source, ())
                 if words and (holds_run(there, words) or holds_run(words, there))]
        return min(found, key=lambda f: f[0])[1] if found else None

    def names_in(self, sentence: str) -> list[tuple[tuple, list[frozenset]]]:
        """Every search or name of a page whose content words stand in the sentence side by side, longest first.

        With each go the pairs that punctuation parts, for every place where it stands.
        """
        if sentence not in self._names_in:
            tokens = self.vocabulary.tokens(sentence)
            words, found = tuple(t[1] for t in tokens), {}
            for i in range(len(words)):
                for j in range(i + 1, min(len(words), i + self.longest) + 1):
                    if words[i:j] in self.owners:
                        found.setdefault(words[i:j], []).append(parted_pairs(sentence, tokens[i:j]))
            self._names_in[sentence] = sorted(found.items(), key=lambda f: (-len(f[0]), f[0]))
        return self._names_in[sentence]

    def longer_name(self, sentence: str, matched: frozenset, target: str, source: str) -> dict | None:
        """Another page whose longer name stands in the sentence: "standing desk mat" where "standing desk" was matched."""
        for run, places in self.names_in(sentence):
            owners = self.owners[run]
            if matched < frozenset(run) and target not in {owner[0] for owner in owners}:
                for url, kind, phrase, breaks in sorted(owners, key=lambda o: (o[0], o[2])):
                    if url != source and any(parts <= breaks for parts in places):
                        return {"page": url, "phrase": phrase, "kind": kind}
        return None

    def words_of_another(self, anchor: str, target: str) -> tuple[bool, str] | None:
        """(whether it is a search only, page) of another page that has exactly these words as a phrase. A name goes first."""
        found = self.named.get(tuple(sorted(self.vocabulary.content(anchor))), [])
        return None if target in {url for _, url in found} else min(found, default=None)

    def strength(self, url: str) -> tuple:
        """Clicks, links from other sites, links from this site, clicks from the start page. What is unknown goes last."""
        row = self.rows[url]
        clicks, external, depth = row["known_clicks"], row["external_links"], row["depth"]
        return (clicks is None, -(clicks or 0), external is None, -(external or 0), -self.site.links_in[url], depth is None, depth or 0, url)

    def candidates(self, target: str, limit: int) -> list[dict]:
        """The best sentence of each page that could link to the target, then related pages without one."""
        site = self.site
        taken = {source for source, end in site.text_pairs | site.nofollow_pairs if end == target} | {target}
        phrases = [(p, self.vocabulary.content(p["text"])) for p in self.rows[target]["phrases"]]
        breaks = {p["text"]: self.vocabulary.breaks(p["text"]) for p, _ in phrases}
        usable = [(p, words) for p, words in phrases if len(set(words)) >= PHRASE_MIN_WORDS]
        matching: dict[str, dict[int, tuple]] = {}          # page -> its sentence -> (key, phrase, sentence, how it fits)
        for place, (phrase, words) in enumerate(usable):
            distinct = set(words)
            needed = SHARED_WORDS_MIN if phrase["kind"] != "search" and len(distinct) >= MOST_MIN_WORDS else len(distinct)
            counts = Counter(n for word in distinct for n in self.holding.get(word, ()))
            for n in sorted(n for n, count in counts.items() if count >= needed):
                url, sentence, tokens = self.sentences[n]
                if url in taken:
                    continue
                found = match(phrase["kind"], words, sentence, tokens, breaks[phrase["text"]])
                here, key = matching.setdefault(url, {}), (LEVELS.index(found["level"]), place, n)
                if n not in here or key < here[n][0]:
                    here[n] = key, phrase, sentence, found
        rows = []
        for url, here in matching.items():
            key, phrase, sentence, found = min(here.values(), key=lambda m: m[0])
            others = sorted((m for n, m in here.items() if n != key[2]), key=lambda m: (m[0][0], m[0][2]))
            linked = self.linked_already(url, found["anchor"])
            longer = self.longer_name(sentence, found["matched"], target, url)
            rows.append(((key[0], bool(linked or longer), key[1], self.strength(url)), {
                "from": url, "level": found["level"], "phrase": phrase["text"], "phrase_kind": phrase["kind"], "sentence": sentence,
                "anchor": found["anchor"], "words_linked_to": linked, "longer_name": longer, "more": len(others),
                "others": [{"sentence": text, "anchor": m["anchor"], "level": m["level"]} for _, _, text, m in others[:OTHERS_SHOWN]]}))
        rows = [row for _, row in sorted(rows, key=lambda r: r[0])][:limit]
        if len(rows) < limit:
            wanted = [set(words) for p, words in usable if p["kind"] != "address"]
            related = []
            for url in site.sources:
                if url not in taken and url not in matching:
                    own = set(self.vocabulary.content(self.rows[url]["name"]))
                    shared = max((len(own & words) for words in wanted), default=0)
                    if shared >= RELATED_WORDS_MIN:
                        related.append(((-shared, self.strength(url)), {
                            "from": url, "level": RELATED, "phrase": "", "phrase_kind": "", "sentence": "", "anchor": "",
                            "words_linked_to": None, "longer_name": None, "more": 0, "others": []}))
            rows += [row for _, row in sorted(related, key=lambda r: r[0])][:limit - len(rows)]
        return [{**row, "in_template": (row["from"], target) in site.followed_pairs} for row in rows]


# ---------------------------------------------------------------------------
# The last plan
# ---------------------------------------------------------------------------

def read_changes(earlier: dict, site: SiteMap, rows: dict[str, dict]) -> dict:
    """What became of every link and every page of an earlier plan."""
    found = []
    for link in earlier["links"]:
        source, target = link["from"], link["to"]
        states = {url: site.states.get(url, (NOT_READ, "not met by this crawl")) for url in (source, target)}
        gone = next((url for url in (source, target) if states[url][0] != PAGE), None)
        now, note = [], ""
        if gone is None:
            now = list(dict.fromkeys(k["words"] for k in site.links if (k["source"], k["end"]) == (source, target)
                                     and k["followed"] and k["place"] == TEXT))
            change = ADDED if (source, target) in site.text_pairs else NOT_ADDED
        else:
            change = NOT_SEEN if states[gone][0] == NOT_READ else SOURCE_GONE if gone == source else DESTINATION_GONE
            note = f"{gone}: {states[gone][0]}, {states[gone][1]}"
        found.append({"kind": "link", "change": change, "to": target, "from": source, "words_planned": link["words"], "words_now": now,
                      "note": note})
    for target in earlier["targets"]:
        row = rows.get(target["url"], {})
        known = row.get("state") == PAGE
        entry = {"kind": "page", "change": "", "to": target["url"], "note": "" if known else f"now {row.get('state', 'not met by this crawl')}",
                 "text_links_then": target["text_links_in"], "text_links_now": row["text_links_in"] if known else None}
        for name in ("position", "impressions"):
            if target[name] is not None and row.get(name) is not None:
                entry.update({f"{name}_then": target[name], f"{name}_now": row[name]})
        found.append(entry)
    return {"made_on": earlier["today"], "rows": found}


def change_lines(changes: dict) -> list[str]:
    links, pages = ([r for r in changes["rows"] if r["kind"] == kind] for kind in ("link", "page"))
    counts = Counter(r["change"] for r in links)
    lines = ["## Since the last plan", "", f"The last plan was made on {changes['made_on']} and held {many(len(links), 'link')}: "
             + (", ".join(f"{name} {counts[name]}" for name in (ADDED, NOT_ADDED, SOURCE_GONE, DESTINATION_GONE, NOT_SEEN) if counts[name])
                or "none") + ".", ""]
    if links:
        lines += md_table(["Link", "From", "To", "Words planned", "Words now", "Note"], [
            [r["change"], r["from"], r["to"], r["words_planned"], "; ".join(r["words_now"]), r["note"]] for r in links[:LIST_SHOWN]])
        lines += capped(links, CHANGES) + [""]
    if pages:
        lines += md_table(["Page", "Text links then", "Now", "Position then", "Now", "Impressions then", "Now", "Note"], [
            [r["to"], r["text_links_then"], shown(r["text_links_now"]), *(shown(r.get(f)) for f in (
                "position_then", "position_now", "impressions_then", "impressions_now")), r["note"]] for r in pages[:LIST_SHOWN]])
        lines += capped(pages, CHANGES) + [""]
    return lines + ["Two exports may cover different periods, and much else changes on a site and in search. These figures stand side by side. "
                    "They do not show what caused a change.", ""]


# ---------------------------------------------------------------------------
# Step 1: measure
# ---------------------------------------------------------------------------

def read_first(crawl: dict, extra: dict, site: SiteMap, figures: Figures, inputs: dict) -> list[str]:
    """What a reader has to know before any figure. It stands at the top of every output."""
    meta, lines = crawl["meta"], []
    if meta["limit_reached"] or meta["interrupted"]:
        cause = "was stopped by hand" if meta["interrupted"] else f"stopped at its limit of {many(meta['settings']['max_pages'], 'page')}"
        lines.append(f"The crawl {cause} with {many(meta['queued_when_stopped'], 'address', 'addresses')} still waiting. Pages named here "
                     "as having no links or few links may be linked from pages that were not read. Raise --max-pages and read the site again.")
    lines.append(f"{many(len(site.pages), 'page')} that can be indexed, out of {many(len(site.records), 'address', 'addresses')} requested. "
                 f"The site was read on {meta['finished_at'][:10]}. \"No link\" means no link from these pages.")
    if meta["settings"].get("include") or meta["settings"].get("exclude") or meta["settings"].get("max_depth") is not None:
        lines.append("Only a part of the site was read, so links from the rest are not counted.")
    limit = sum(n["reason"] == "limit" for n in extra["not_read"])
    if limit:
        lines.append(f"{many(limit, 'address', 'addresses')} from your lists or exports {verb(limit, 'was', 'were')} not read, because "
                     f"one run reads {MAX_EXTRA} outside the crawl. Run measure again with --force to read the next ones.")
    html = [site.records[url]["page"] for url in site.pages]
    bodies = sum(p["main"]["source"] == "body" for p in html)
    if html and bodies / len(html) > BODY_SHARE:
        lines.append(f"{bodies} of {many(len(html), 'page')} {verb(bodies, 'does not mark its', 'do not mark their')} main content. There, "
                     "menu links are told from links in the text only by nav, header and footer tags and by repetition.")
    empty = sum(p["main"]["word_count"] < EMPTY_PAGE_WORDS for p in html)
    if html and empty / len(html) >= EMPTY_PAGE_SHARE:
        lines.append(f"{empty} of {many(len(html), 'page')} {verb(empty, 'holds', 'hold')} fewer than {EMPTY_PAGE_WORDS} words. Either "
                     f"{verb(empty, 'it is', 'they are')} short, or the site builds "
                     "its text with JavaScript. Then links are missed too. Run `page` on one of them, then open the same page in a browser or read "
                     "its HTML source. Text you see there and not in `page` is written by a script, and this tool does not run scripts.")
    if not site.repetition_used:
        lines.append(f"The repetition rule for template links was not used: it needs {REPEAT_MIN_PAGES} pages.")
    given = [name for name, there in (("the Pages export", inputs["gsc_pages"]), ("searches by page", inputs["gsc_queries"]),
                                      ("tables of the Links report", inputs["links"])) if there]
    lines.append(f"Search Console: {', '.join(given) or 'no export was given'}.")
    if not figures.positions_known:
        lines.append(f"The reason {FEW_LINKS} was not applied, because it needs a position with its impressions from a Search Console export. "
                     "No position was estimated.")
    unmet = {k["end"] for k in site.links if k["end"] and k["end"] not in site.states
             and urlsplit(k["end"]).netloc == meta["scope_host"]}
    if unmet:
        lines.append(f"{many(len(unmet), 'address', 'addresses')} linked only from pages outside the crawl {verb(len(unmet), 'was', 'were')} "
                     "not read.")
    if extra["on_another_site"]:
        n = extra["on_another_site"]
        lines.append(f"{many(n, 'address', 'addresses')} of your lists or exports {verb(n, 'is', 'are')} not on this site and "
                     f"{verb(n, 'was', 'were')} left out: "
                     + named([f"{e['address']} ({e['file']})" for e in extra["on_another_site_examples"]], n) + ".")
    return lines + [f"Crawler: {note}" for note in meta["notes"]] + figures.notes


def plan_template(targets: list[dict]) -> dict:
    return {"how": HOW, "targets": [
        {"id": t["id"], "page": t["url"], "reasons": [r["reason"] for r in t["reasons"]], "decision": "", "note": "", "links": [
            {"id": c["id"], "from": c["from"], "use": False, "sentence": c["sentence"], "anchor": c["anchor"],
             "new_sentence": c["level"] == RELATED, "place": "", "note": ""} for c in t["candidates"]]} for t in targets], "extra_links": []}


def still_fits(path: str, template: dict) -> bool:
    """Whether the plan in the folder is about the same targets and candidates as a new one."""
    def shape(plan: dict) -> dict:
        return {t["id"]: (t["page"], {k["id"]: k["from"] for k in t["links"]}) for t in plan["targets"]}
    try:
        old, new = shape(json.loads(read_text(path))), shape(template)
    except (ValueError, KeyError, TypeError):
        return False
    return old.keys() == new.keys() and all(old[i][0] == new[i][0] and old[i][1].items() <= new[i][1].items() for i in old)


def save_plan(out_dir: str, template: dict, written_before: str | None) -> tuple[str, str]:
    """Write the plan to fill in. A plan somebody has worked on stays. Returns (the file written or "", what to tell the user)."""
    path, text = os.path.join(out_dir, PLAN_FILE), json_text(template)
    if os.path.exists(path) and fingerprint(read_text(path)) not in (written_before, fingerprint(text)):
        if still_fits(path, template):
            return "", f"{path} was edited, so it was kept. It fits this measurement."
        other = os.path.join(out_dir, NEW_PLAN_FILE)
        save_text(other, text)
        return other, (f"{path} was edited, so it was kept, and it does not fit this measurement. The new plan is {NEW_PLAN_FILE}. Carry "
                       f"your decisions over to it, then save it as {PLAN_FILE}.")
    save_text(path, text)
    return path, ""


def fingerprint(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()


def cmd_measure(args, fetch, sleep, now) -> int:
    today = day(args.today, "--today", now().date())
    host = bare_host(sitecrawl.start_url_from(args.site))
    earlier = load_step(args.previous, SUMMARY_FILE, "finalize") if args.previous else None
    inputs = read_inputs(args, host)
    crawl = get_crawl(args, fetch, sleep, now)
    extra = read_extra(crawl, inputs, args, fetch, sleep, now)
    site = SiteMap(crawl, extra)
    if not site.pages:
        raise InputProblem("No page that can be indexed was read, so there is nothing to plan. Check the address, --include and --exclude. "
                           "If robots.txt closes the site, --ignore-robots is for its owner only.")
    where = Site({**crawl, "pages": list(site.records.values())})
    figures = Figures(inputs, where)
    vocabulary = Vocabulary(args.stopwords)
    rows = page_rows(site, figures, vocabulary, Brand(args.brand))
    priority, cannot = settle_priorities([address for address, _ in inputs["priority"]], where, site)
    median = site.median()
    for url in site.pages:
        rows[url]["reasons"] = reasons_of(url, site, figures, median, priority)
    needing = sorted((rows[url] for url in site.pages if rows[url]["reasons"]), key=lambda r: target_order(r, priority))
    deep = [row["depth"] for row in needing if DEEP in [r["reason"] for r in row["reasons"]]]
    matcher = Matcher(site, rows, vocabulary)
    matcher.index()
    targets = []
    for n, row in enumerate(needing[:args.max_targets], 1):
        row["target"] = f"t{n:02d}"
        found = matcher.candidates(row["url"], args.max_sources)
        targets.append({"id": row["target"], "url": row["url"], "reasons": row["reasons"],
                        "candidates": [{"id": f"{row['target']}-{i}", **c} for i, c in enumerate(found, 1)]})
    changes = read_changes(earlier, site, rows) if earlier else None
    template = plan_template(targets)
    old = os.path.join(args.out, LINKS_FILE)
    before = load_step(args.out, LINKS_FILE, "measure").get("plan_written") if os.path.exists(old) else None
    data = {
        "tool": TOOL, "today": today.isoformat(), "crawl_started_at": crawl["meta"]["started_at"], "read_on": crawl["meta"]["finished_at"][:10],
        "plan_written": fingerprint(json_text(template)), "stopwords": args.stopwords, "brand": args.brand,
        "site": {"start": site.start, "host": crawl["meta"]["scope_host"], "limit_reached": crawl["meta"]["limit_reached"],
                 "states": {s: n for s, n in ((s, sum(v[0] == s for v in site.states.values())) for s in STATES) if n},
                 "list_pages": len(site.list_pages), "median": median, "few_links_applied": figures.positions_known,
                 "reasons": {r: sum(r in [x["reason"] for x in row["reasons"]] for row in needing) for r in REASONS},
                 "deep": {"clicks": sum(depth > DEEP_CLICKS for depth in deep if depth is not None), "unreachable": deep.count(None)},
                 "main_from_body": sum(site.records[u]["page"]["main"]["source"] == "body" for u in site.pages)},
        "read_first": read_first(crawl, extra, site, figures, inputs), "export_notes": inputs["notes"], "targets": targets,
        "not_planned": [{"url": r["url"], "reasons": r["reasons"]} for r in needing[args.max_targets:]], "priority_not_planned": cannot,
        "links_to_fix": links_to_fix(site), "unmatched": figures.unmatched_rows(), "changes": changes,
        "also_seen": also_seen(crawl, site, where, inputs, rows), "pages": list(rows.values())}
    paths = [os.path.join(args.out, name) for name in (CRAWL_FILE, EXTRA_FILE, LINKS_FILE, LINKS_MD, INVENTORY, FIX_SHEET)]
    save_text(paths[2], json_text(data))
    save_text(paths[3], links_markdown(data))
    save_csv(paths[4], map(inventory_row, data["pages"]), INVENTORY_COLUMNS)
    save_csv(paths[5], data["links_to_fix"], FIX_COLUMNS)
    plan_path, plan_note = save_plan(args.out, template, before)
    paths += [plan_path] if plan_path else []
    if changes:
        paths.append(os.path.join(args.out, CHANGES))
        save_csv(paths[-1], changes["rows"], CHANGE_COLUMNS)

    for line in data["read_first"] + data["export_notes"]:
        print(f"- {line}")
    print("Addresses: " + ", ".join(f"{state} {n:,}" for state, n in data["site"]["states"].items()) + ".")
    print("Reasons: " + (", ".join(f"{r} {n:,}" for r, n in data["site"]["reasons"].items() if n) or "none") + ".")
    print(f"{many(len(targets), 'page')} to plan, {len(data['not_planned']):,} left for another run, "
          f"{many(sum(len(t['candidates']) for t in targets), 'candidate')}. {many(len(data['links_to_fix']), 'row')} in {FIX_SHEET}.")
    if cannot:
        print(f"{many(len(cannot), 'priority page')} cannot be planned. {LINKS_MD} says why.")
    if plan_note:
        print(plan_note)
    if os.path.exists(os.path.join(args.out, SUMMARY_FILE)):
        print(f"{LINK_SHEET} and {SUMMARY_MD} in this folder are from an earlier plan. Run finalize again.")
    print("Saved: " + ", ".join(paths))
    return 0


def inventory_row(row: dict) -> dict:
    return {**row, "reasons": [r["reason"] for r in row["reasons"]]}


# ---------------------------------------------------------------------------
# What the agent reads
# ---------------------------------------------------------------------------

def bold(sentence: str, anchor: str) -> str:
    """The sentence with the proposed words in bold."""
    found = stands_in(anchor, sentence)
    return f"{sentence[:found.start()]}**{anchor}**{sentence[found.end():]}" if found else sentence


def number_lines(site: dict) -> list[str]:
    """The site's links in numbers."""
    states = ", ".join(f"{state} {n:,}" for state, n in site["states"].items())
    lines = [f"- Addresses by state: {states}. {many(site['list_pages'], 'page')} {'is a' if site['list_pages'] == 1 else 'are'} numbered "
             f"{'page' if site['list_pages'] == 1 else 'pages'} of a list.",
             f"- Median of links from the text to a page: {'none' if site['median'] is None else format(site['median'], 'g')}."]
    for reason, n in site["reasons"].items():
        if reason != FEW_LINKS or site["few_links_applied"]:
            deep = site.get("deep") if reason == DEEP and n else None
            split = (f" ({deep['clicks']} more than {DEEP_CLICKS_WORD} clicks from the start page, {deep['unreachable']} that cannot be reached "
                     "from it by links)") if deep else ""
            lines.append(f"- {reason}: {many(n, 'page')}{split}. {BASES[reason]}.")
        else:
            lines.append(f"- {reason}: not applied, no position from Search Console.")
    return lines


def fix_lines(rows: list[dict]) -> list[str]:
    if not rows:
        return ["None.", ""]
    counts = Counter(r["problem"] for r in rows)
    lines = [", ".join(f"{problem}: {many(counts[problem], 'row')}" for problem in FIXES if counts[problem]) + ".", ""]
    lines += md_table(["Problem", "Linked address", "Words", "Place", "Pages", "Basis"], [
        [r["problem"], r["to"], r["words"], r["place"], r["pages"], r["basis"]] for r in rows[:LIST_SHOWN]])
    return lines + capped(rows, FIX_SHEET) + [""]


def also_seen_lines(seen: dict) -> list[str]:
    """What the data holds beside links."""
    if not seen:
        return []
    lines = ["## Also seen", "", "Not link problems, and worth a look.", ""]
    if "not_pages" in seen:
        lines += [f"Addresses from your exports and lists that are no page Google can index (at most {ALSO_SEEN_ROWS} are shown):", ""] + md_table(
            ["Address", "State", "Why", "Impressions"],
            [[r["url"], r["state"], r["why"], shown(r["impressions"])] for r in seen["not_pages"]]) + [""]
    if "not_in_sitemap" in seen:
        lines += [f"Pages that can be indexed and that no sitemap names (at most {ALSO_SEEN_ROWS} are shown):", ""] + md_table(
            ["Address", "Impressions"], [[r["url"], shown(r["impressions"])] for r in seen["not_in_sitemap"]]) + [""]
    return lines


def left_lines(data: dict) -> list[str]:
    """Pages with a reason and no plan, and priority pages that cannot have one."""
    rest = data["not_planned"]
    lines = [f"## Pages not planned in this run: {len(rest)}", ""]
    if rest:
        lines += md_table(["Page", "Reasons"], [[r["url"], ", ".join(x["reason"] for x in r["reasons"])] for r in rest[:LIST_SHOWN]])
        lines += capped(rest, INVENTORY) + ["", "Raise --max-targets, or name them with --priority, to plan them.", ""]
    if data["priority_not_planned"]:
        lines += ["## Priority pages that cannot be planned", ""] + md_table(
            ["Page", "State", "Why"], [[p["url"], p["state"], p["why"]] for p in data["priority_not_planned"]]) + [""]
    return lines


def longer_text(longer: dict) -> str:
    """What a sentence holds that belongs to another page."""
    if longer["kind"] == "search":
        return f"holds \"{longer['phrase']}\", a search Google answers with {longer['page']}"
    return f"holds the name of another page, {longer['page']} (\"{longer['phrase']}\")"


def candidate_marks(c: dict) -> str:
    marks = ["links to it from the template only"] if c["in_template"] else []
    if c["words_linked_to"]:
        marks.append(f"words probably linked already, to {c['words_linked_to']}")
    if c["longer_name"]:
        marks.append(f"sentence {longer_text(c['longer_name'])}")
    return "; ".join(marks + ([f"{many(c['more'], 'more sentence')} on this page"] if c["more"] else []))


def source_figures(row: dict) -> str:
    parts = [f"clicks {shown(row['known_clicks'])}"]
    if row["external_links"] is not None:
        parts.append(f"links from other sites {shown(row['external_links'])}")
    return ", ".join(parts + [f"pages linking to it {row['text_links_in'] + row['template_links_in']:,}", f"depth {shown(row['depth'])}"])


def target_lines(target: dict, rows: dict[str, dict]) -> list[str]:
    row = rows[target["url"]]
    lines = [f"## {target['id']} {row['name'] or row['title'] or target['url']}", "", f"- Page: {target['url']}"]
    lines += [f"- {r['reason']}: {r['why']}. {r['basis']}." for r in target["reasons"]]
    lines.append(f"- Pages that link to it: {row['text_links_in']} from the text, {row['template_links_in']} from the template only, "
                 f"{row['nofollow_links_in']} only by links that are not followed. Clicks from the start page: {shown(row['depth'])}.")
    if row["anchors"]:
        lines.append("- Words used now: " + "; ".join(f"\"{a['words']}\" ({a['place']}, {many(a['pages'], 'page')})" if a["words"] else (
            f"no words ({a['place']}, {many(a['pages'], 'page')})") for a in row["anchors"][:ANCHORS_SHOWN]) + ".")
    lines.append(f"- Search Console: clicks {shown(row['clicks'])}, impressions {shown(row['impressions'])}, position {shown(row['position'])}.")
    if row["searches"]:
        lines.append("- Searches: " + "; ".join(f"\"{s['query']}\" ({shown(s['impressions'])} impressions, position {shown(s['position'])})"
                                                for s in row["searches"][:SEARCHES_SHOWN]) + ".")
    lines += ["- Phrases looked for: " + ("; ".join(f"\"{p['text']}\" ({p['kind']})" for p in row["phrases"]) or "none") + ".", ""]
    none = []
    if not any(c["sentence"] for c in target["candidates"]):
        none = ["No sentence found on another page. Write a new sentence on a page that fits, or skip it with a note."
                + ("" if target["candidates"] else " Put the new link under extra_links.")]
        if GENERIC in [r["reason"] for r in target["reasons"]]:
            none.append(f"Rewording the links it has is the quickest fix: they are in {FIX_SHEET}.")
        none = [" ".join(none), ""]
    if not target["candidates"]:
        return lines + none
    return lines + md_table(["Id", "From", "How it fits", "Sentence", "Marks", "The source"], [
        [c["id"], c["from"], LEVEL_TEXT[c["level"]], bold(c["sentence"], c["anchor"]), candidate_marks(c), source_figures(rows[c["from"]])]
        for c in target["candidates"]]) + [""] + none + other_lines(target["candidates"])


def other_lines(candidates: list[dict]) -> list[str]:
    """The further sentences of each source, to copy into the plan when one of them is better."""
    lines = [f"- Other sentences: {c['id']}: \"{o['sentence']}\" (words: {o['anchor'] or 'none proposed'})"
             for c in candidates for o in c["others"]]
    return lines + [""] if lines else []


def links_markdown(data: dict) -> str:
    """What the agent reads before filling the plan."""
    rows = {r["url"]: r for r in data["pages"]}
    lines = [f"# Internal links of {data['site']['host']}", "", DATA_LINE, "",
             "## Read this first", ""] + [f"- {line}" for line in data["read_first"]] + [""]
    lines += change_lines(data["changes"]) if data["changes"] else []
    if data["export_notes"]:
        lines += ["## The files that were read", ""] + [f"- {n}" for n in data["export_notes"]] + [""]
    lines += ["## The site's links in numbers", ""] + number_lines(data["site"]) + ["", f"## Pages to plan: {len(data['targets'])}", ""]
    if data["targets"]:
        lines += md_table(["Id", "Page", "Reasons", "Text links", "Depth", "Impressions", "Position", "Candidates"], [
            [t["id"], t["url"], ", ".join(r["reason"] for r in t["reasons"]), rows[t["url"]]["text_links_in"], shown(rows[t["url"]]["depth"]),
             shown(rows[t["url"]]["impressions"]), shown(rows[t["url"]]["position"]), len(t["candidates"])] for t in data["targets"]]) + [""]
    else:
        lines += ["No page has a reason.", ""]
    for target in data["targets"]:
        lines += target_lines(target, rows)
    lines += left_lines(data) + ["## Links to fix", ""] + fix_lines(data["links_to_fix"])
    if data["unmatched"]:
        lines += ["## Export rows that match no page read", ""] + md_table(["Address", "Impressions", "Why"], [
            [u["url"], shown(u["impressions"]), u["why"]] for u in data["unmatched"][:LIST_SHOWN]]) + capped(data["unmatched"], LINKS_FILE) + [""]
    lines += also_seen_lines(data["also_seen"])
    return "\n".join(lines + ["## Limits", ""] + [f"- {limit}" for limit in LIMITS] + [""])


# ---------------------------------------------------------------------------
# Reading single pages
# ---------------------------------------------------------------------------

def page_lines(url: str, site: SiteMap) -> list[str]:
    """One page as the tool sees it: its state, its sentences and the links in its main text."""
    state, why = site.states[url]
    record = site.records.get(url)
    page = record["page"] if record else None
    lines = [url, f"State: {state}" + (f", {why}" if why else ""), f"Title: {(page and page['title']) or 'none'}",
             f"Clicks from the start page: {shown(record['depth'] if record else None)}", ""]
    if not page:
        return lines + ["The run holds no text of this address.", ""]
    sentences = sentences_of(page["main"])
    lines += [f"Sentences of its main text: {len(sentences)}. Headings and lines of fewer than {MIN_SENTENCE_WORDS} words are left out."]
    lines += [f"{n}. {sentence}" for n, sentence in enumerate(sentences, 1)]
    if page["main"].get("text_truncated"):
        lines.append("The page is longer than the text that was kept.")
    lines.append("")
    if state != PAGE:
        return lines + [f"Its links are not counted, because its state is {state}.", ""]
    links = [link for link in site.links if link["source"] == url and link["in_main"]]
    lines.append(f"Links in its main text to other pages of the site: {len(links)}")
    for link in links:
        end = "" if link["end"] == link["to"] else f", which ends at {link['end']}" if link["end"] else ", which goes in a circle"
        lines.append(f"- {json.dumps(link['words'], ensure_ascii=False) if link['words'] else 'no words'} to {link['to']}{end} "
                     f"({link['place'] if link['followed'] else 'not followed, so not counted'})")
    return lines + [""]


def cmd_page(args) -> int:
    crawl, extra = read_crawl(args.out), load_step(args.out, EXTRA_FILE, "measure")
    site = SiteMap(crawl, extra)
    where, held = Site({**crawl, "pages": list(site.records.values())}), held_addresses(site)
    found, missing = [], []
    for value in args.addresses:
        url = given_address(value, where, lambda u: True)
        hit = url if url in site.states else held.get(loose_key(url)) if url else None
        (found if hit else missing).append(hit or value)
    if missing:
        raise InputProblem(f"This run does not hold {', '.join(missing)}. Check the address in {os.path.join(args.out, INVENTORY)}, which "
                           "lists every address that was found.")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")            # a page may hold signs the terminal cannot show
    print(DATA_LINE + "\n")
    for url in dict.fromkeys(found):
        print("\n".join(page_lines(url, site)))
    return 0


# ---------------------------------------------------------------------------
# Step 2: checking the plan
# ---------------------------------------------------------------------------

def read_link(raw: dict, name: str, to: str, source: str, problems: list[str]) -> dict:
    """One used link of the plan in a known form."""
    link = {"id": name, "to": to, "from": source}
    for field in ("sentence", "anchor", "place", "note"):
        value = raw.get(field)
        if value is not None and not isinstance(value, str):
            problems.append(f"{name}: {field} must be text")
        link[field] = sitecrawl.collapse(value) if isinstance(value, str) else ""
    link["new_sentence"] = raw.get("new_sentence", False)
    if not isinstance(link["new_sentence"], bool):
        problems.append(f"{name}: new_sentence must be true or false")
    return link


def link_problems(link: dict, site: SiteMap, seen: dict[tuple, str]) -> list[str]:
    """What is wrong with one used link."""
    name, source, target = link["id"], link["from"], link["to"]
    if not site.is_page(target):
        return [f"{name}: {target or 'the blank destination'} is not a page that was read and can be indexed"
                + (f" ({site.states[target][0]})" if target in site.states else "")]
    if not site.is_page(source):
        return [f"{name}: {source or 'the blank source'} is not a page that was read and can be indexed"
                + (f" ({site.states[source][0]})" if source in site.states else "")]
    if source in site.list_pages:
        return [f"{name}: {source} is a numbered page of a list. Its content moves on, so choose another source"]
    if source == target:
        return [f"{name}: the page would link to itself"]
    found = []
    if (source, target) in seen:
        found.append(f"{name}: {seen[(source, target)]} already links {source} to {target}. One link is enough")
    seen.setdefault((source, target), name)
    if (source, target) in site.text_pairs:
        found.append(f"{name}: {source} already links to {target} from its text")
    words, sentence = plain(link["anchor"]), plain(link["sentence"])
    if not words_of(words):
        found.append(f"{name}: there are no words to link")
    elif is_generic(words):
        found.append(f"{name}: \"{link['anchor']}\" does not say what the page is about")
    elif not sentence:
        found.append(f"{name}: there is no sentence")
    elif not stands_in(words, sentence):
        found.append(f"{name}: the words \"{link['anchor']}\" do not stand in the sentence")
    if link["new_sentence"] is True and not link["place"]:
        found.append(f"{name}: a new sentence needs a place: after which sentence, or under which heading")
    if link["new_sentence"] is False and sentence and not stands_in_page(sentence, site.records[source]["page"]["main"]):
        found.append(f"{name}: the sentence does not stand on {source}. Copy it from the page, or set new_sentence to true")
    return found


def stands_in_page(sentence: str, main: dict) -> bool:
    text, start, end = plain(main.get("text") or ""), r"(?<!\w)" if sentence[0].isalnum() else "", r"(?!\w)" if sentence[-1].isalnum() else ""
    return re.search(start + re.escape(sentence) + end, text) is not None


def overlaps(used: list[dict]) -> list[str]:
    """Pairs of links that would need the same words of one sentence. One text cannot carry two links."""
    places: dict[tuple, list[tuple]] = {}
    found = []
    for link in used:
        sentence = plain(link["sentence"])
        spans = [m.span() for m in places_of(plain(link["anchor"]), sentence)]
        here = places.setdefault((link["from"], sentence), [])
        for name, target, others in here:
            # Words that stand twice in the sentence leave a place for each link. The same link twice is refused elsewhere.
            if spans and target != link["to"] and all(a < d and c < b for a, b in spans for c, d in others):
                found.append(f"{name} and {link['id']}: both link the same words in one sentence. Keep one.")
        if spans:
            here.append((link["id"], link["to"], spans))
    return found


def check_plan(data: dict, plan, site: SiteMap, where: Site) -> tuple[dict[str, dict], list[dict], list[str]]:
    """(decisions by target, used links in the order of the sheet, problems). All problems are found in one go."""
    if not isinstance(plan, dict) or not isinstance(plan.get("targets"), list) or not isinstance(plan.get("extra_links", []), list):
        return {}, [], ["the file needs a \"targets\" list and an \"extra_links\" list, as measure wrote them"]
    known = {t["id"]: t for t in data["targets"]}
    problems: list[str] = []
    decisions: dict[str, dict] = {}
    used: list[dict] = []
    for n, raw in enumerate(plan["targets"], 1):
        name = raw.get("id") if isinstance(raw, dict) else None
        if not isinstance(name, str) or name not in known:
            problems.append(f"entry {n} of targets: there is no target {name!r}")
            continue
        if name in decisions:
            problems.append(f"{name}: listed more than once")
            continue
        target, note, links = known[name], raw.get("note"), raw.get("links")
        decision = raw["decision"].strip().lower() if isinstance(raw.get("decision"), str) else raw.get("decision")
        decisions[name] = {"decision": decision, "note": sitecrawl.collapse(note) if isinstance(note, str) else "", "left_out": []}
        if raw.get("page") != target["url"]:
            problems.append(f"{name}: page was changed. It must be {target['url']}. Use extra_links for another page")
        if decision not in (PLAN, SKIP):
            problems.append(f"{name}: decision is {decision!r}. It must be {PLAN} or {SKIP}")
        if decision == SKIP and not decisions[name]["note"]:
            problems.append(f"{name}: a {SKIP} needs a note that says why")
        if not isinstance(links, list):
            problems.append(f"{name}: links must be a list")
            continue
        sources, met = {c["id"]: c["from"] for c in target["candidates"]}, set()
        for link in links:
            i = link.get("id") if isinstance(link, dict) else None
            if not isinstance(i, str) or i not in sources or i in met:
                problems.append(f"{name}: there is no link {i!r} to fill in, or it is listed twice. Put links of your own under extra_links")
                continue
            met.add(i)
            if link.get("from") != sources[i]:
                problems.append(f"{i}: from was changed. It must be {sources[i]}. Use extra_links for another page")
            elif not isinstance(link.get("use", False), bool):
                problems.append(f"{i}: use must be true or false")
            elif link.get("use"):
                used.append({**read_link(link, i, target["url"], sources[i], problems), "target": name})
            elif link.get("note"):
                reason = read_link({"note": link["note"]}, i, target["url"], sources[i], problems)["note"]
                decisions[name]["left_out"] += [{"id": i, "from": sources[i], "note": reason}] if reason else []
    problems += [f"{name}: missing. Every target needs a decision" for name in known if name not in decisions]
    by_url = {t["url"]: t["id"] for t in data["targets"]}
    for n, raw in enumerate(plan.get("extra_links", []), 1):
        name = f"x{n}"
        if not isinstance(raw, dict):
            problems.append(f"{name}: entry {n} of extra_links is not an object")
            continue
        ends = []
        for field in ("to", "from"):
            value = raw.get(field) if isinstance(raw.get(field), str) else ""
            ends.append((where.locate(value.strip())[0] if value.strip() else None) or value.strip())
        used.append({**read_link(raw, name, *ends, problems), "target": by_url.get(ends[0], "")})
    seen: dict[tuple, str] = {}
    for link in used:
        problems += link_problems(link, site, seen)
    problems += overlaps(used)
    for name, entry in decisions.items():
        own = [link["id"] for link in used if link["target"] == name]
        if entry["decision"] == PLAN and not own:
            problems.append(f"{name}: the decision is {PLAN}, and no link to this page is used")
        if entry["decision"] == SKIP and own:
            problems.append(f"{name}: the decision is {SKIP}, and {', '.join(own)} {verb(len(own), 'is', 'are')} used")
    order = list(known)
    used.sort(key=lambda link: order.index(link["target"]) if link["target"] else len(order))
    return decisions, used, problems


def add_cautions(links: list[dict], matcher: Matcher) -> None:
    """Put under "check" of every link what an editor should look at. The plan is accepted all the same.

    "cautions" holds the same texts for the summary, which stands apart from the row and so has to name the page.
    """
    rows, vocabulary = matcher.rows, matcher.vocabulary
    by_words: dict[str, dict] = {}
    by_sentence, by_source = Counter(), Counter()
    for link in links:
        by_words.setdefault(plain(link["anchor"]), {})[link["to"]] = None
        by_sentence[(link["from"], plain(link["sentence"]))] += 1
        by_source[link["from"]] += 1
    for link in links:
        found, words = [], len(words_of(link["anchor"]))
        if words > MAX_ANCHOR_WORDS:
            found.append(f"The link text has {words} words. Google says reasonably concise and gives no number, and more than "
                         f"{MAX_ANCHOR_WORDS} is long by a rule of thumb")
        already = None if link["new_sentence"] else matcher.linked_already(link["from"], link["anchor"])
        if already:
            found.append(f"The words are probably a link already on that page, to {already}")
        carried = frozenset(vocabulary.content(link["anchor"]))
        own = frozenset(w for p in rows[link["to"]]["phrases"] for w in vocabulary.content(p["text"]))
        longer = matcher.longer_name(unicodedata.normalize("NFC", link["sentence"]), carried & own or carried, link["to"], link["from"])
        if longer and carried:
            found.append(f"The sentence {longer_text(longer)}")
        other = matcher.words_of_another(link["anchor"], link["to"])
        if other:
            found.append(f"The words {'are a search Google answers with' if other[0] else 'name'} another page, {other[1]}")
        others = [url for url in by_words[plain(link["anchor"])] if url != link["to"]]
        if others:
            found.append(f"The same words also point to {', '.join(others)} in this plan")
        if by_sentence[(link["from"], plain(link["sentence"]))] > 1:
            found.append("Two new links stand in this sentence. Google says not to chain links right after one another")
        link["check"], link["cautions"] = found, list(found)
        if by_source[link["from"]] > NEW_LINKS_PER_SOURCE:
            for field, page in (("check", "this page"), ("cautions", link["from"])):
                link[field].append(f"{by_source[link['from']]} new links stand on {page}, more than {NEW_LINKS_PER_SOURCE} by a rule of thumb")


# ---------------------------------------------------------------------------
# Step 2: the finished plan
# ---------------------------------------------------------------------------

def sheet_row(n: int, link: dict, rows: dict[str, dict]) -> dict:
    to, source = rows[link["to"]], rows[link["from"]]
    return {
        "no": n, "to": link["to"], "to_title": to["title"], "reasons": [r["reason"] for r in to["reasons"]], "from": link["from"],
        "from_title": source["title"], "sentence": link["sentence"], "words": link["anchor"], "new_sentence": link["new_sentence"],
        "place": link["place"], "check": ". ".join(link["check"]), "note": link["note"],
        "to_top_search": to["top_search"], "to_position": to["position"],
        "to_impressions": to["impressions"], "to_text_links_now": to["text_links_in"], "to_depth": to["depth"],
        "from_clicks": source["known_clicks"], "done": ""}


def plan_summary(data: dict, decisions: dict[str, dict], links: list[dict], rows: dict[str, dict], today: date) -> dict:
    def facts(url: str) -> dict:
        row = rows[url]
        return {k: row[k] for k in ("url", "title", "name", "reasons", "text_links_in", "template_links_in", "depth", "clicks", "impressions",
                                    "position", "top_search")}
    cautions: dict[str, list[str]] = {}
    for link in links:
        for text in link["cautions"]:
            cautions.setdefault(text, []).append(link["id"])
    targets = [{"id": t["id"], **facts(t["url"]), **decisions[t["id"]]} for t in data["targets"]]
    others = [facts(url) for url in dict.fromkeys(link["to"] for link in links if not link["target"])]
    return {
        "tool": TOOL, "today": today.isoformat(), "read_on": data["read_on"], "read_first": data["read_first"],
        "export_notes": data["export_notes"], "site": data["site"],
        "counts": {"planned": sum(t["decision"] == PLAN for t in targets), "skipped": sum(t["decision"] == SKIP for t in targets),
                   "links": len(links), "new_sentences": sum(link["new_sentence"] for link in links),
                   "cautions": len(cautions)},
        "targets": targets, "other_pages": others, "cautions": [{"links": ids, "text": text} for text, ids in cautions.items()],
        "links": [{**{k: link[k] for k in ("id", "target", "to", "from", "sentence", "new_sentence", "place", "check", "note")},
                   "words": link["anchor"]} for link in links],
        "not_planned": data["not_planned"], "priority_not_planned": data["priority_not_planned"], "links_to_fix": data["links_to_fix"],
        "unmatched": data["unmatched"], "changes": data["changes"], "also_seen": data.get("also_seen", {}), "limits": LIMITS}


def left_out_lines(page: dict) -> list[str]:
    """The places of a page that the plan leaves out with a note."""
    return [f"- Left out: {k['id']}: {k['note']}" for k in page.get("left_out", [])]


def summary_markdown(s: dict) -> str:
    counts = s["counts"]
    lines = ["# Internal linking plan: summary", "", f"{many(counts['links'], 'link')} to add, {counts['new_sentences']} of them in a new "
             f"sentence. {many(counts['planned'], 'page')} planned, {counts['skipped']} skipped. Made on {s['today']}.", "",
             "## Read this first", ""] + [f"- {line}" for line in s["read_first"]] + [""]
    lines += change_lines(s["changes"]) if s["changes"] else []
    if s["export_notes"]:
        lines += ["## The files that were read", ""] + [f"- {n}" for n in s["export_notes"]] + [""]
    lines += ["## The site's links in numbers", ""] + number_lines(s["site"]) + ["", "## Links to add", ""]
    for page in [t for t in s["targets"] if t["decision"] == PLAN] + s["other_pages"]:
        lines += [f"### {page['name'] or page['title'] or page['url']}", "", page["url"], ""]
        lines += [f"- {r['reason']}: {r['why']}. {r['basis']}." for r in page["reasons"]] or ["- Chosen in the plan. No rule names it."]
        lines += [f"- Note: {page['note']}"] if page.get("note") else []
        lines += [""] + md_table(["Link", "From", "Sentence", "Words", "New sentence", "Place"], [
            [k["id"], k["from"], k["sentence"], k["words"], "yes" if k["new_sentence"] else "no", k["place"]]
            for k in s["links"] if k["to"] == page["url"]]) + [""]
        notes = [f"- {k['id']}: {k['note']}" for k in s["links"] if k["to"] == page["url"] and k["note"]] + left_out_lines(page)
        lines += notes + [""] if notes else []
    lines += [] if s["links"] else ["None.", ""]
    lines += ["## Check before editing", ""] + ([f"- {', '.join(c['links'])}: {c['text']}." for c in s["cautions"]] or ["Nothing."]) + [""]
    lines += ["## Links to fix", ""] + fix_lines(s["links_to_fix"])
    skipped = [t for t in s["targets"] if t["decision"] == SKIP]
    lines += ["## Pages left out and why", ""] + ([line for t in skipped for line in [
        f"- {t['url']}: {t['note']}", *(f"  {k}" for k in left_out_lines(t))]] or ["None."]) + [""] + left_lines(s)
    if s["unmatched"]:
        n = len(s["unmatched"])
        lines += [f"{many(n, 'address', 'addresses')} of the exports {verb(n, 'matches', 'match')} no page that was read. {LINKS_MD} names "
                  f"{verb(n, 'it', 'them')}.", ""]
    lines += also_seen_lines(s["also_seen"])
    return "\n".join(lines + ["## Limits", ""] + [f"- {limit}" for limit in s["limits"]] + [""])


def cmd_finalize(args, now) -> int:
    today = day(args.today, "--today", now().date())
    data, extra = load_step(args.out, LINKS_FILE, "measure"), load_step(args.out, EXTRA_FILE, "measure")
    crawl = read_crawl(args.out)
    if not data["crawl_started_at"] == extra["crawl_started_at"] == crawl["meta"]["started_at"]:
        raise InputProblem(f"The crawl in {args.out} is not the one {LINKS_FILE} was made from. Run measure again with --force.")
    path = args.plan or os.path.join(args.out, PLAN_FILE)
    plan = load_json(path, f"Run measure, fill in {PLAN_FILE} and try again.")
    site, rows = SiteMap(crawl, extra), {r["url"]: r for r in data["pages"]}
    decisions, links, problems = check_plan(data, plan, site, Site({**crawl, "pages": list(site.records.values())}))
    if problems:
        raise InputProblem(f"{path} is not ready. {many(len(problems), 'problem')}:\n" + "\n".join(f"  - {p}" for p in problems)
                           + "\nNothing was written.")
    add_cautions(links, Matcher(site, rows, Vocabulary(data["stopwords"])))
    planned = Counter(link["to"] for link in links)
    for row in rows.values():
        row["decision"] = decisions[row["target"]]["decision"] if row["target"] else None
        row["links_planned"] = planned[row["url"]] if row["target"] or planned[row["url"]] else None
    summary = plan_summary(data, decisions, links, rows, today)
    paths = [os.path.join(args.out, name) for name in (LINK_SHEET, SUMMARY_FILE, SUMMARY_MD, INVENTORY)]
    save_csv(paths[0], (sheet_row(n, link, rows) for n, link in enumerate(links, 1)), SHEET_COLUMNS)
    save_text(paths[1], json_text(summary))
    save_text(paths[2], summary_markdown(summary))
    save_csv(paths[3], map(inventory_row, rows.values()), INVENTORY_COLUMNS)
    counts = summary["counts"]
    for line in data["read_first"]:
        print(f"- {line}")
    print(f"{many(counts['planned'], 'page')} planned, {counts['skipped']} skipped. {many(counts['links'], 'link')} to add, "
          f"{counts['new_sentences']} in a new sentence, {many(counts['cautions'], 'caution')}.")
    for caution in summary["cautions"]:
        print(f"Check {', '.join(caution['links'])}: {caution['text']}.")
    print("Saved: " + ", ".join(paths))
    print("Next: write internal-linking-plan.md from the template in references/deliverables.md.")
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def _number(kind, minimum, above: bool = False):
    """An argparse type: a finite number no smaller than `minimum`, or above it."""
    def convert(text: str):
        value = kind(text)
        if not math.isfinite(value) or value < minimum or (above and value == minimum):
            raise argparse.ArgumentTypeError(f"must be {'above ' if above else ''}{minimum}{'' if above else ' or more'}")
        return value
    convert.__name__ = "number"
    return convert


LIST_OPTIONS = ("pages", "priority", "gsc_queries", "brand", "stopwords")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Plan the internal links of a site: from which page, in which sentence, on which words.")
    commands = parser.add_subparsers(dest="command", required=True)
    measure = commands.add_parser("measure", help="read the site, count its links and find sentences for new ones")
    measure.add_argument("--site", required=True, metavar="URL", help="the start page of the site")
    measure.add_argument("--out", required=True, metavar="DIR", help="folder for this run")
    measure.add_argument("--crawl", metavar="DIR", help=f"use the {CRAWL_FILE} of another folder, made with the text of its pages")
    measure.add_argument("--recrawl", action="store_true", help="with --force: read the site again")
    measure.add_argument("--force", action="store_true", help="measure again in a folder that holds a crawl")
    measure.add_argument("--max-pages", type=_number(int, 1), default=500, help="most addresses to read (default %(default)s)")
    measure.add_argument("--delay", type=_number(float, 0), default=0.5, help="seconds between requests (default %(default)s)")
    measure.add_argument("--timeout", type=_number(float, 0, above=True), default=20.0,
                         help="seconds to wait for an answer (default %(default)s)")
    measure.add_argument("--include", action="append", default=[], metavar="REGEX", help="read only addresses that match; can be repeated")
    measure.add_argument("--exclude", action="append", default=[], metavar="REGEX", help="leave out addresses that match; can be repeated")
    measure.add_argument("--include-subdomains", action="store_true", help="treat subdomains as part of the site")
    measure.add_argument("--ignore-robots", action="store_true",
                         help="read pages that robots.txt blocks; use only on a site you own or have permission to test")
    measure.add_argument("--user-agent", default=USER_AGENT, metavar="STR", help="User-Agent header; its first word is matched against robots.txt")
    measure.add_argument("--max-urls-per-path", type=_number(int, 1), default=30,
                         help="most addresses that differ only in the query string (default %(default)s)")
    for option, metavar, text in (
            ("--pages", "FILE", "a list of addresses of pages that exist, .txt, .csv or .tsv"),
            ("--priority", "URL_OR_FILE", "pages that matter most, in order: addresses or lists of them"),
            ("--gsc-queries", "FILE", "searches with their page: a file with both columns, or a zip filtered to one page"),
            ("--brand", "WORD", "brand words, or brand phrases in quotes; such searches are not used as link words"),
            ("--stopwords", "W", "further small words that say nothing about the subject")):
        measure.add_argument(option, nargs="+", action="append", default=[], metavar=metavar, help=text)
    measure.add_argument("--gsc-pages", metavar="FILE", help="the Pages export of the performance report, CSV or zip")
    measure.add_argument("--gsc-links-internal", metavar="FILE", help="Links report, top linked pages of the internal links")
    measure.add_argument("--gsc-links-external", metavar="FILE", help="Links report, top linked pages of the external links")
    measure.add_argument("--max-targets", type=_number(int, 1), default=MAX_TARGETS, help="most pages to plan (default %(default)s)")
    measure.add_argument("--max-sources", type=_number(int, 1), default=MAX_SOURCES,
                         help="most candidate source pages for one page (default %(default)s)")
    measure.add_argument("--previous", metavar="DIR", help="the folder of an earlier finished run, to see which links were added")
    page = commands.add_parser("page", help="print the sentences and links of a page from the run folder, without a request")
    page.add_argument("--out", required=True, metavar="DIR", help="the folder of this run")
    page.add_argument("addresses", nargs="+", metavar="ADDRESS", help="a full address, or a path such as /blog/a-post/")
    finalize = commands.add_parser("finalize", help="check the plan and write the link sheet")
    finalize.add_argument("--out", required=True, metavar="DIR", help="the folder of this run")
    finalize.add_argument("--plan", metavar="FILE", help=f"the filled plan (default: {PLAN_FILE} in the folder)")
    for command in (measure, finalize):
        command.add_argument("--today", metavar="YYYY-MM-DD", help="the date to write into the files (default: today)")
    return parser


def main(argv: list[str] | None = None, fetch=sitecrawl.http_fetch, sleep=time.sleep, now=sitecrawl.now_utc) -> int:
    args = build_parser().parse_args(argv)
    for name in LIST_OPTIONS:
        if hasattr(args, name):
            setattr(args, name, [value for group in getattr(args, name) for value in group])
    try:
        if args.command == "page":
            return cmd_page(args)
        return cmd_measure(args, fetch, sleep, now) if args.command == "measure" else cmd_finalize(args, now)
    except InputProblem as e:
        print(str(e), file=sys.stderr)
        return 2
    except OSError as e:
        print(f"Could not read or write {e.filename or 'a file'}: {e.strerror or e}.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
