#!/usr/bin/env python3
"""Google Ads search campaign plan: what the account's own files say, and a checked plan of campaigns, keywords,
negative keywords and responsive search ads.

Two steps. The agent judges and writes between them.

  1. read      Read the exports, lists and saved pages the user gives -> 01_read.json, 02_found.md, search-terms.csv,
                                                                         words.csv, account-keywords.csv, account-ads.csv,
                                                                         account-findings.csv, 03_plan.json, since-last.csv
  2. finalize  Check the filled 03_plan.json and write the plan       -> keywords.csv, negatives.csv, ad-lines.csv,
                                                                         ad-groups.csv, changes.csv, editor-import.csv,
                                                                         04_plan.json, 04_plan.md
     count     Count ad lines against Google's limits. Needs no folder

Usage:
    python3 campaign_plan.py read --out ads-plan --search-terms terms.csv --keywords keywords.csv --brand Tallwick
    python3 campaign_plan.py count --kind headline "Electric bikes in Leeds"
    python3 campaign_plan.py finalize --out ads-plan

The script opens the files it is given and nothing else. It sends no request. It writes no keyword, no negative and no
ad line of its own. Every figure stands in a file of the user, or is arithmetic on two figures of one file.

Standard library only. Python 3.8+. No key needed.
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
import unicodedata
from collections import Counter
from datetime import date
from html.parser import HTMLParser

TOOL = "ads-google-campaign-plan"

# Google's documented limits, read 2026-12-30 (references/sources.md names the pages).
HEADLINE_MAX, DESCRIPTION_MAX, PATH_MAX = 30, 90, 15
HEADLINES_MIN, HEADLINES_MAX = 3, 15
DESCRIPTIONS_MIN, DESCRIPTIONS_MAX = 2, 4
RSA_ENABLED_MAX = 3                 # enabled responsive search ads in one ad group
RSA_ADVISED = 2                     # Google's advice, not a limit
WIDE_COUNTS = 2                     # Google: a double-width character counts as 2. Which ones: this tool's reading
WIDE_CLASSES = ("W", "F")           # East Asian Width in Python's unicodedata. This tool's reading
NEGATIVE_WORDS_CHECKED = 16         # documented: the ad "might still show" when the negative follows the 16th word. The cut: this tool's reading
NEGATIVES_PER_CAMPAIGN_MAX = 10_000     # documented
ACCOUNT_NEGATIVES_MAX = 1_000           # documented
HEADLINE_PINS, DESCRIPTION_PINS = (1, 2, 3), (1, 2)     # documented positions

# Keyword Planner's limits for one keyword. No page that was read says they hold for a keyword in an ad group: a caution only.
PLANNER_MAX_CHARS, PLANNER_MAX_WORDS = 80, 10

# This tool's choices. No page that was read names such a threshold.
CHANCE_LINE = 0.05                  # below this chance, "no conversion" is unlikely to be luck
OWN_KEYWORD_MIN_CONVERSIONS = 2     # conversions that make a search term a candidate for its own keyword
WORD_MIN_TERMS = 2                  # a word is a candidate when it stands in at least this many search terms
THEME_SHARE = 0.5                   # a theme word stands in at least this share of an ad group's keywords
THEME_MIN_KEYWORDS = 3              # with fewer keywords a missing theme is not pointed out
HEADER_ROWS = 15                    # rows in which the header row is looked for
SHOWN = 30                          # rows of a table shown in 02_found.md. The rest is in the CSV
NAMES_SHOWN = 10                    # items named in one line of 04_plan.md
LOST_SHOWN = 10                     # rows and cells that could not be used, named for each file
LOST_TEXT = 60                      # characters shown of such a cell
EXAMPLES = 3                        # search terms named beside a negative
MASKED_DIGITS = 7                   # digits in a row before a number is masked

# Words that say nothing about the subject. This tool's list, English.
FUNCTION_WORDS = frozenset("a an the of for to in on and or is are i my your with at by from".split())

# The trade's usual classes of intent, matched by words. No page that was read gives such a label. English.
INTENT_WORDS = {
    "local": ("near me", "nearby", "open now", "in my area"),
    "transactional": ("buy", "order", "coupon", "discount", "deal", "deals", "for sale", "shop", "store", "shipping",
                      "delivery", "rent", "hire", "quote"),
    "commercial": ("best", "top", "vs", "versus", "review", "reviews", "comparison", "compare", "alternative",
                   "alternatives", "cheap", "cheapest", "price", "prices", "pricing", "cost", "worth"),
    "question_words": ("how", "what", "why", "when", "where", "who", "which", "can", "does", "do", "is", "are", "should"),
    "informational": ("how to", "guide", "tutorial", "tips", "ideas", "examples", "meaning", "definition", "diy"),
    "free": ("free",),
    "jobs": ("job", "jobs", "career", "careers", "salary", "hiring", "internship", "vacancy", "vacancies")}
# The first class found decides the bucket. Jobs come first: "bike shop jobs" is no wish to buy. This tool's order.
BUCKET_ORDER = (("jobs", "other"), ("transactional", "buy"), ("commercial", "buy"), ("local", "buy"),
                ("informational", "learn"), ("question_words", "learn"), ("free", "other"))
BUCKETS = ("buy", "learn", "other")

# Google's lists of symbols that give an error, read 2026-12-30. The asterisk is on neither list: the page on keywords says that it
# "can only be added to negative keywords".
INVALID_IN_KEYWORD = "@\\^,=!`<>[]()%|?;~*"
INVALID_IN_NEGATIVE = ",!@%^()={};~`<>?\\|"

MATCHES = ("broad", "phrase", "exact")
LEVELS = ("ad group", "campaign", "account")
READ_FILE, FOUND_FILE, PLAN_FILE, FINAL_FILE = "01_read.json", "02_found.md", "03_plan.json", "04_plan.json"
FINALIZE_FILES = ("keywords.csv", "negatives.csv", "ad-lines.csv", "ad-groups.csv", "changes.csv", "editor-import.csv",
                  FINAL_FILE, "04_plan.md")
UNKNOWN_CELLS = ("", "--", "-", "\u2013", "\u2014", "\u2212", "\u2015")

TERM_COLUMNS = ["id", "search_term", "match_type", "added_excluded", "campaign", "ad_group", "keyword", "clicks",
                "impressions", "cost", "conversions", "conv_value", "currency", "cpc", "conv_rate", "cost_per_conv",
                "is_keyword", "keyword_in", "brand", "intent", "bucket", "blocked_by", "waste", "chance_of_zero",
                "own_keyword", "masked", "file"]
WORD_COLUMNS = ["word", "terms", "clicks", "cost", "conversions", "in_keywords", "brand", "candidate", "note"]
KEYWORD_COLUMNS = ["id", "campaign", "ad_group", "keyword", "match", "status", "clicks", "impressions", "cost",
                   "conversions", "cpc", "conv_rate", "cost_per_conv", "quality_score", "final_url", "currency", "brand",
                   "intent", "bucket", "waste", "searches_low", "searches_high", "bid_low", "bid_high", "file"]
AD_COLUMNS = ["id", "campaign", "ad_group", "status", "enabled", "kind", "number", "text", "counted", "limit", "over", "pin",
              "final_url", "file"]
FINDING_COLUMNS = ["code", "number", "basis", "sentence", "items"]
SINCE_COLUMNS = ["kind", "item", "campaign", "ad_group", "then", "now", "figures"]
PLAN_KEYWORD_COLUMNS = ["campaign", "ad_group", "keyword", "match", "as_typed", "state", "seen_in", "final_url", "clicks",
                        "cost", "conversions", "quality_score", "searches_low", "searches_high", "bid_low", "bid_high",
                        "currency"]
PLAN_NEGATIVE_COLUMNS = ["level", "campaign", "ad_group", "negative", "match", "as_typed", "in_account", "blocks_terms",
                         "blocked_clicks", "blocked_cost", "blocked_conversions", "examples", "why"]
PLAN_LINE_COLUMNS = ["campaign", "ad_group", "ad", "kind", "number", "text", "counted", "limit", "pin", "holds_keyword",
                     "figures", "figure_source", "from_account"]
PLAN_GROUP_COLUMNS = ["campaign", "ad_group", "from", "theme", "final_url", "keywords", "broad", "phrase", "exact",
                      "seen_in_account", "seen_in_search_terms", "seen_in_planner", "seen_in_list", "seen_nowhere",
                      "negatives", "ads", "clicks", "cost", "conversions", "lowest_bid_low", "highest_bid_high",
                      "highest_searches_low", "highest_searches_high", "highest_searches_keyword", "currency"]
CHANGE_COLUMNS = ["kind", "campaign", "ad_group", "item", "match", "status", "change", "to_campaign", "to_ad_group", "to_match",
                  "clicks", "cost", "conversions", "why"]


class InputProblem(Exception):
    """Something the user can put right. Shown as one line, without a stack trace."""


# ---------------------------------------------------------------------------
# Files and small helpers
# ---------------------------------------------------------------------------

def read_bytes(path: str) -> bytes:
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError as e:
        raise InputProblem(f"Cannot read {path}: {e.strerror}.") from None


def decode(data: bytes) -> str:
    """Text by its UTF-16 mark, else as UTF-8 with or without a mark, else as cp1252."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def read_text(path: str) -> str:
    data = read_bytes(path)
    if data.startswith(b"PK\x03\x04"):
        raise InputProblem(f"{path} is an Excel or zip file. Save the table as CSV and try again.")
    return decode(data)


def load_json(path: str, hint: str):
    try:
        return json.loads(read_bytes(path).decode("utf-8-sig"))
    except InputProblem as e:
        raise InputProblem(f"{e} {hint}") from None
    except ValueError as e:
        raise InputProblem(f"{path} is not valid JSON: {e}. {hint}") from None


def load_step(folder: str, name: str, hint: str) -> dict:
    """A JSON file that this tool wrote."""
    path = os.path.join(folder, name)
    data = load_json(path, hint)
    if not isinstance(data, dict) or data.get("tool") != TOOL:
        raise InputProblem(f"{path} was not written by this tool. {hint}")
    return data


def save_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8", errors="replace") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def save_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", errors="replace") as f:
        f.write(text)


def _cell(value):
    """A value for a CSV cell. Text that a spreadsheet would run as a formula gets an apostrophe in front."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (list, tuple)):
        value = "; ".join(map(str, value))
    if isinstance(value, float):
        value = tidy(value)
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") else value


def save_csv(path: str, rows, columns: list[str]) -> None:
    """UTF-8 with the mark that makes Excel read accents correctly."""
    with open(path, "w", encoding="utf-8-sig", errors="replace", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows([_cell(row.get(column)) for column in columns] for row in rows)


def day(text: str | None, default: date) -> date:
    try:
        return date.fromisoformat(text) if text else default
    except ValueError:
        raise InputProblem(f"--today {text} is not a date. Write it as 2026-01-31.") from None


def collapse(text: str) -> str:
    return " ".join(text.split())


def key(name: str) -> str:
    """Two names of a campaign or an ad group are the same when only case and spacing differ."""
    return collapse(name or "").lower()


def tidy(value):
    """A number without the noise of floating point, as a whole number when it is one."""
    if value is None or isinstance(value, int):
        return value
    value = round(value, 6)
    return int(value) if value == int(value) else value


def many(n, one: str, more: str | None = None) -> str:
    return f"{number_text(n)} {one if n == 1 else more or one + 's'}"


def some(value, one: str) -> str:
    """"1 click", "1,200 clicks", or "unknown clicks" for a value that no file gives."""
    return f"unknown {one}s" if value is None else many(value, one)


def number_text(value, unknown: str = "unknown") -> str:
    """"1,200", "12.5", or the word for a value that is not known."""
    value = tidy(value)
    if value is None:
        return unknown
    return f"{value:,}" if isinstance(value, int) else f"{value:,.2f}"


def money(value, currency: str = "", unknown: str = "unknown") -> str:
    return unknown if value is None else f"{value:,.2f}" + (f" {currency}" if currency else "")


def figure_text(field: str, value) -> str:
    """A figure in a sentence. Money always has two decimals."""
    return money(value) if field == "cost" else number_text(value)


def percent(share: float) -> str:
    return f"{100 * share:.1f}%"


def named(items, shown: int = NAMES_SHOWN) -> str:
    """The first names of a list and how many follow."""
    items = list(items)
    rest = len(items) - shown
    return "; ".join(items[:shown]) + (f"; and {rest:,} more" if rest > 0 else "")


def listing(items, where: str) -> str:
    """The first names of a list. When some are left out, also where all of them stand."""
    items = list(items)
    return named(items) + (f". All of them: {where}" if len(items) > NAMES_SHOWN else "")


def md(text) -> str:
    """Text that cannot break a Markdown table."""
    return collapse(str("" if text is None else text)).replace("|", "\\|")


def md_table(headers: list[str], rows: list[list], shown: int | None = None, rest: str = "") -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(md(c) for c in row) + " |" for row in rows[:shown]]
    if shown is not None and len(rows) > shown:
        lines += ["", f"{len(rows) - shown:,} more rows are in {rest}."]
    return lines + [""]


def total(rows: list[dict], field: str):
    """(the sum of the known values or None, how many rows it rests on). Unknown is never read as zero."""
    known = [r[field] for r in rows if r.get(field) is not None]
    return (tidy(math.fsum(known)) if known else None), len(known)


def currency_of(rows: list[dict]) -> str:
    """The currency of the rows when they name exactly one."""
    found = {r["currency"] for r in rows if r.get("currency")}
    return found.pop() if len(found) == 1 else ""


# ---------------------------------------------------------------------------
# Numbers
# ---------------------------------------------------------------------------

SPACE_RE = re.compile(r"\s+")
UNIT_WORDS = ("bn", "mio", "mln", "mrd", "mil", "tsd")      # "12 mio" is no plain number
CODE_RE = re.compile(r"^([^\W\d_]{2,3})\.?(?=[\d.,])|(?<=\d)([^\W\d_]{2,3})\.?$")
GROUPED = r"\d{1,3}(?:%s\d{2,3})*%s\d{3}"                   # 1,299 and 1,299,000 and the Indian 1,29,900


def plain_number(text: str):
    """The value of digits with dots, commas or apostrophes, or None.

    With both a dot and a comma the last one is the decimal sign. One mark before exactly three last digits separates
    thousands, unless only a zero stands before it.
    """
    text = re.sub(r"['\u2019](?=\d{3}(?!\d))", "", text)
    if not re.fullmatch(r"\d*(?:[.,]\d+)*", text) or not re.search(r"\d", text):
        return None
    marks = [c for c in text if c in ".,"]
    if not marks:
        return int(text)
    last = marks[-1]
    whole, _, rest = text.rpartition(last)
    if len(set(marks)) == 2:
        other = "," if last == "." else "."
        mark = re.escape(other)
        if last in whole or not re.fullmatch(GROUPED % (mark, mark) + r"|\d+", whole):
            return None
        return tidy(float(f"{whole.replace(other, '')}.{rest}"))
    mark = re.escape(last)
    if len(marks) > 1:
        return int(text.replace(last, "")) if re.fullmatch(GROUPED % (mark, mark), text) else None
    if len(rest) == 3 and whole.strip("0") and len(whole) <= 3:
        return int(whole + rest)
    return tidy(float(f"{whole or 0}.{rest}"))


def parse_number(cell: str) -> tuple:
    """(value or None, whether the cell could be read). An empty cell or a dash is unknown, and that is no failure."""
    text = cell.strip()
    if text in UNKNOWN_CELLS:
        return None, True
    text = SPACE_RE.sub("", text).rstrip("%")
    text = re.sub(r"^[^\W\d_]{1,2}(?=[^\w\s.,])", "", text) if any(unicodedata.category(c) == "Sc" for c in text) else text
    text = "".join(c for c in text if unicodedata.category(c) != "Sc")
    code = CODE_RE.search(text)
    if code and (code.group(1) or code.group(2)).lower() not in UNIT_WORDS:
        text = text[:code.start()] + text[code.end():]
    value = plain_number(text)
    return value, value is not None


NUMBER_IN_TEXT_RE = re.compile(r"\d{1,3}(?:[\u00a0\u202f]\d{3})+(?!\d)(?:[.,]\d+)?|\d+(?:[.,'\u2019]\d+)*")


def numbers_in(text: str) -> list[tuple[str, float]]:
    """[(as written, value)] of every number in a text. "24/7" is 24 and 7. A row such as 12.12.2026 is three numbers."""
    found = []
    for match in NUMBER_IN_TEXT_RE.finditer(text):
        written = match.group()
        value = plain_number(re.sub(r"[\u00a0\u202f]", "", written))
        if value is None:
            found += [(part, int(part)) for part in re.findall(r"\d+", written)]
        else:
            found.append((written, value))
    return found


# ---------------------------------------------------------------------------
# Phrases, and what a negative keyword blocks
# ---------------------------------------------------------------------------

EMAIL_RE = re.compile(r"[^\s@<>()\[\],;:\"']+@[^\s@<>()\[\],;:\"']+\.[^\W\d_]{2,}")
DIGITS_RE = re.compile(r"\d{%d,}" % MASKED_DIGITS)
MASKED_RE = re.compile(r"\[(?:email|number)\]")
EXACT_RE = re.compile(r"\[([^\[\]]*)\]")
PHRASE_RE = re.compile(r"[\"\u201c\u201d]([^\"\u201c\u201d]*)[\"\u201c\u201d]")
LETTER_HYPHEN_RE = re.compile(r"(?<=[^\W\d_])[-\u2010\u2011](?=[^\W\d_])")
OTHER_MARKS = "`|~<>=^"
KEPT_MARKS = "&*"                   # Google: they make a different keyword, or are allowed in a negative


def mask(text: str) -> str:
    """Email addresses and long numbers taken out. Names cannot be found this way."""
    return DIGITS_RE.sub("[number]", EMAIL_RE.sub("[email]", text))


def take_syntax(text: str) -> tuple[str, str | None]:
    """(the text without match syntax, the match type the syntax names or None)."""
    text = collapse(text)
    if MASKED_RE.fullmatch(text):
        return text, None
    for pattern, match in ((EXACT_RE, "exact"), (PHRASE_RE, "phrase")):
        found = pattern.fullmatch(text)
        if found:
            return collapse(found.group(1)), match
    return text, None


def norm(text: str) -> str:
    """The form in which two phrases are compared: no match syntax, lower case, single spaces, no periods."""
    return collapse(unicodedata.normalize("NFC", take_syntax(text)[0]).lower().replace(".", ""))


def _drop(char: str) -> bool:
    return char not in KEPT_MARKS and (unicodedata.category(char).startswith("P") or char in OTHER_MARKS)


def words_of(text: str) -> list[str]:
    """The words of a phrase in order. A masked part stays one word of its own."""
    found = []
    for part in LETTER_HYPHEN_RE.sub(" ", norm(text)).split():
        if not MASKED_RE.fullmatch(part):
            while part and _drop(part[-1]):
                part = part[:-1]
            while part and (_drop(part[0]) or part[0] == "+"):
                part = part[1:]
        if part:
            found.append(part)
    return found


def stands_in(words: list[str], row: list[str]) -> bool:
    """Whether the words stand in the row next to each other and in the same order."""
    n = len(words)
    return bool(n) and any(row[i:i + n] == words for i in range(len(row) - n + 1))


def blocks_words(negative: list[str], match: str, phrase: list[str]) -> bool:
    """Google's three rules for negative keywords, on words. No close variant is matched."""
    if not negative:
        return False
    seen = phrase[:NEGATIVE_WORDS_CHECKED]
    if match == "exact":
        return len(phrase) <= NEGATIVE_WORDS_CHECKED and seen == negative
    return stands_in(negative, seen) if match == "phrase" else set(negative) <= set(seen)


def blocks(negative: str, match: str, phrase: str) -> bool:
    """Whether a negative keyword blocks a phrase, by the letters."""
    return blocks_words(words_of(negative), match, words_of(phrase))


class Phrases:
    """Phrases that can be asked which of them a negative blocks, without comparing each with each."""

    def __init__(self, texts):
        self.words = [words_of(t) for t in texts]
        self.holding = {}
        for i, words in enumerate(self.words):
            for word in set(words):
                self.holding.setdefault(word, []).append(i)

    def blocked(self, negative: str, match: str) -> list[int]:
        words = words_of(negative)
        if not words:
            return []
        rarest = min((self.holding.get(w, []) for w in words), key=len)
        return [i for i in rarest if blocks_words(words, match, self.words[i])]


def as_typed(text: str, match: str) -> str:
    return {"exact": f"[{text}]", "phrase": f'"{text}"'}.get(match, text)


def in_ticks(text: str) -> str:
    """A phrase as typed, in a form that Markdown leaves alone."""
    return "`" + text.replace("`", "'") + "`"


def applies(negative: dict, campaign: str, ad_group: str) -> bool:
    """Whether a negative of the account is set for this place. A list is taken to apply to every campaign."""
    if negative["level"] in ("account", "list"):
        return True
    same_campaign = key(negative["campaign"]) == key(campaign)
    if negative["level"] == "campaign":
        return bool(key(campaign)) and same_campaign
    unknown = not key(negative["campaign"]) or not key(campaign)
    return bool(key(ad_group)) and key(negative["ad_group"]) == key(ad_group) and (same_campaign or unknown)


INTENT_PHRASES = {name: [p.split() for p in phrases] for name, phrases in INTENT_WORDS.items()}


def intents_of(words: list[str]) -> list[str]:
    """The classes whose words a phrase holds. A question word counts only as the first word: "trash can" asks nothing."""
    found = []
    for name, phrases in INTENT_PHRASES.items():
        if name == "question_words":
            held = bool(words) and words[0] in INTENT_WORDS[name]
        else:
            held = any(stands_in(p, words) for p in phrases)
        if held:
            found.append(name)
    return found


def bucket_of(intents: list[str]) -> str:
    return next((bucket for name, bucket in BUCKET_ORDER if name in intents), "")


def holds_brand(words: list[str], brands: list[list[str]]) -> bool:
    return any(stands_in(b, words) for b in brands)


def variant_groups(texts: list[str]) -> list[list[str]]:
    """Groups of phrases that are close variants by their letters: order, function words, a final s or es."""
    distinct = {}
    for text in texts:
        distinct.setdefault(norm(text), text)
    split = {n: [w for w in words_of(n) if w not in FUNCTION_WORDS] or words_of(n) for n in distinct}
    known = {w for words in split.values() for w in words}

    def singular(word: str) -> str:
        for end in ("es", "s"):
            stem = word[:-len(end)]
            if word.endswith(end) and len(stem) > 1 and stem in known:
                return singular(stem)
        return word

    groups = {}
    for n, words in split.items():
        if words:
            groups.setdefault(tuple(sorted(map(singular, words))), []).append(distinct[n])
    return [g for g in groups.values() if len(g) > 1]


def wrong_symbols(text: str, invalid: str, what: str) -> list[str]:
    """What Google's pages say against the symbols of a keyword or a negative."""
    found = sorted({c for c in text if c in invalid})
    listed = [c for c in found if c != "*"]
    said = [f"holds {' '.join(listed)}, which Google lists as invalid in a {what}"] if listed else []
    return said + (['holds *, which Google says "can only be added to negative keywords"'] if "*" in found else [])


def keyword_doubts(text: str) -> list[str]:
    """What Google's lists and Keyword Planner's limits say against a keyword."""
    doubts = []
    doubts += wrong_symbols(text, INVALID_IN_KEYWORD, "keyword")
    if len(text) > PLANNER_MAX_CHARS:
        doubts.append(f"has {len(text)} characters, and Keyword Planner takes {PLANNER_MAX_CHARS}")
    if len(text.split()) > PLANNER_MAX_WORDS:
        doubts.append(f"has {len(text.split())} words, and Keyword Planner takes {PLANNER_MAX_WORDS}")
    return doubts


# ---------------------------------------------------------------------------
# Counting an ad line
# ---------------------------------------------------------------------------

INSERTION_RE = re.compile(r"\{\s*keyword\s*:([^{}]*)\}", re.IGNORECASE)
INSERTION_NAME_RE = re.compile(r"\{\s*keyword\s*:?\s*\}", re.IGNORECASE)
LINE_LIMITS = {"headline": HEADLINE_MAX, "description": DESCRIPTION_MAX, "path": PATH_MAX}


def with_default(text: str) -> str:
    """The line with the default text in place of each keyword insertion code."""
    return INSERTION_RE.sub(lambda m: m.group(1).strip(), text).strip()


def counted(text: str) -> int:
    """The length Google's limits are held against: 1 for a character, 2 for a double-width one."""
    return sum(WIDE_COUNTS if unicodedata.east_asian_width(c) in WIDE_CLASSES else 1
               for c in unicodedata.normalize("NFC", with_default(text)))


def cmd_count(args) -> int:
    for text in args.text:
        length, line = counted(text), collapse(text)
        note = "  (keyword insertion, counted with its default text)" if INSERTION_RE.search(text) else ""
        if args.kind:
            limit = LINE_LIMITS[args.kind]
            print(f"{length} of {limit}  {'ok' if length <= limit else 'OVER'}  {line}{note}")
        else:
            results = ", ".join(f"{kind} {LINE_LIMITS[kind]} {'ok' if length <= LINE_LIMITS[kind] else 'OVER'}"
                                for kind in ("headline", "description"))
            print(f"{length}  {results}  {line}{note}")
    return 0


# ---------------------------------------------------------------------------
# Reading a table
# ---------------------------------------------------------------------------

def header_words(header: str) -> str:
    """"landingPage" and "Landing_page" both become "landing page"."""
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", header)
    return " ".join(re.sub(r"[^\w]|_", " ", spaced).lower().split())


PLACE = {"campaign": ("campaign", "campaign name"), "ad_group": ("ad group", "ad group name")}
FIGURES = {"clicks": ("clicks",), "impressions": ("impr", "impressions"), "cost": ("cost",),
           "conversions": ("conversions", "conv")}
MONEY = {"currency": ("currency", "currency code")}
URL_COLUMN = {"final_url": ("final url", "final urls")}
LINE_COLUMNS = {**{f"headline_{n}": (f"headline {n}",) for n in range(1, HEADLINES_MAX + 1)},
                **{f"headline_{n}_position": (f"headline {n} position",) for n in range(1, HEADLINES_MAX + 1)},
                **{f"description_{n}": (f"description {n}",) for n in range(1, DESCRIPTIONS_MAX + 1)},
                **{f"description_{n}_position": (f"description {n} position",) for n in range(1, DESCRIPTIONS_MAX + 1)},
                "path_1": ("path 1",), "path_2": ("path 2",)}

# Column by column, the headers that are taken for it. The first one that is there counts. Spaces do not count.
COLUMNS = {
    "search-terms": {"term": ("search term",), "match_type": ("match type",), "added_excluded": ("added excluded",), **PLACE,
                     "keyword": ("keyword",), **FIGURES, "conv_value": ("conv value",), **MONEY},
    "keywords": {"keyword": ("keyword", "search keyword", "keyword text"), "match_type": ("match type", "criterion type"),
                 **PLACE, "status": ("keyword status", "status"), **FIGURES, "quality_score": ("quality score",), **URL_COLUMN,
                 **MONEY},
    "negatives": {"keyword": ("negative keyword", "keyword"), "match_type": ("match type",), "level": ("level",), **PLACE,
                  "list": ("negative keyword list", "list"), "added_to": ("added to",)},
    "ads": {**PLACE, "ad_type": ("ad type",), "status": ("status",), "ad_status": ("ad status",), **LINE_COLUMNS,
            **URL_COLUMN, **FIGURES, **MONEY},
    "editor": {**PLACE, "keyword": ("keyword", "keyword text"),
               "match_type": ("criterion type", "keyword type", "match type", "type"), "level": ("level",),
               "list": ("negative keyword list", "list"), "added_to": ("added to",), "ad_type": ("ad type",), "status": ("status",),
               "keyword_status": ("keyword status",), "ad_status": ("ad status",), **LINE_COLUMNS, **URL_COLUMN, **FIGURES,
               "quality_score": ("quality score",), **MONEY},
    "list": {"text": ("keyword", "query", "phrase", "term", "search term", "text"),
             "group": ("ad group", "group", "family", "label", "cluster", "target", "topic", "theme"),
             "page": ("page", "url", "landing page", "final url")}}
NEEDED = {"search-terms": "Search term", "keywords": "Keyword or Search keyword", "negatives": "Negative keyword or Keyword",
          "ads": "Headline 1", "editor": "Campaign, and Keyword or Headline 1",
          "planner": "Keyword, and Avg. monthly searches or Search volume"}
NUMBER_FIELDS = ("clicks", "impressions", "cost", "conversions", "conv_value", "quality_score")


def place_columns(names: list[str], wanted: dict) -> dict[str, int]:
    """{field: the place of its column} for the headers that are there."""
    tight = [n.replace(" ", "") for n in names]
    found = {}
    for field, headers in wanted.items():
        at = next((tight.index(h.replace(" ", "")) for h in headers if h.replace(" ", "") in tight), None)
        if at is not None:
            found[field] = at
    return found


MONTH_RE = re.compile(r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:tember)?"
                      r"|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b.*\b(?:19|20)\d{2}\b")
PLANNER_KEYWORD_RE = re.compile(r"\b(?:keywords?|query|queries|search terms?|phrases?)\b")
FIGURE_HEADERS = tuple(map(re.compile, (r"\bmonthly searches\b", r"\bsearch volumes?\b", r"\bvolumes?\b", r"\bsearches\b")))
NOT_A_FIGURE_RE = re.compile(r"\b(?:change|difference|yo ?y|trend|share|bid)\b")
LOW_RE, HIGH_RE = re.compile(r"\b(?:min|minimum|low|lowest)\b"), re.compile(r"\b(?:max|maximum|high|highest)\b")
SEARCHES_RE = re.compile(r"\b(?:search|searches|volumes?)\b")
PLANNER_MORE = {"competition": re.compile(r"^competition$"), "competition_index": re.compile(r"\bcompetition\b.*\bindex"),
                "bid_low": re.compile(r"\bbid\b.*\blow\b|\blow\b.*\bbid\b"),
                "bid_high": re.compile(r"\bbid\b.*\bhigh\b|\bhigh\b.*\bbid\b"), "currency": re.compile(r"\bcurrency\b")}


def planner_columns(names: list[str]) -> dict[str, int]:
    """The columns of a Keyword Planner download: one figure, or a low and a high one. Monthly columns are left alone."""
    usable = [(i, n) for i, n in enumerate(names) if not MONTH_RE.search(n)]
    figures = [(i, n) for i, n in usable if not NOT_A_FIGURE_RE.search(n)]
    text = next((i for i, n in usable if PLANNER_KEYWORD_RE.fullmatch(n)),
                next((i for i, n in usable if PLANNER_KEYWORD_RE.search(n) and not SEARCHES_RE.search(n)), None))
    low = [i for i, n in figures if LOW_RE.search(n) and SEARCHES_RE.search(n)]
    high = [i for i, n in figures if HIGH_RE.search(n) and SEARCHES_RE.search(n)]
    found = {}
    if low and high and low[0] != high[0]:
        found = {"searches_low": low[0], "searches_high": high[0]}
    else:
        one = next((i for pattern in FIGURE_HEADERS for i, n in figures if pattern.search(n) and i != text), None)
        if one is not None:
            found = {"searches": one}
    if text is None or not found:
        return {}
    found["text"] = text
    for field, pattern in PLANNER_MORE.items():
        at = next((i for i, n in usable if pattern.search(n)), None)
        if at is not None:
            found[field] = at
    return found


def columns_for(kind: str, names: list[str]) -> dict[str, int]:
    """The columns a kind of file gives, or nothing when the row is no header row for it."""
    if kind == "planner":
        return planner_columns(names)
    found = place_columns(names, COLUMNS[kind])
    usable = {"search-terms": "term" in found, "negatives": "keyword" in found, "list": "text" in found,
              "keywords": "keyword" in found and "searchterm" not in [n.replace(" ", "") for n in names],
              "ads": any(f"headline_{n}" in found for n in range(1, HEADLINES_MAX + 1)),
              "editor": "campaign" in found and ("keyword" in found or "headline_1" in found)}[kind]
    return found if usable else {}


class Row(list):
    """The cells of one row, with its number in the file. Empty lines count, as in a spreadsheet."""

    def __init__(self, cells, number: int = 0):
        super().__init__(cells)
        self.number = number


def lost_cell(number: int, column: str, text: str) -> dict:
    """A row or a cell that could not be used, for the reader. An address or a long number in it is masked."""
    text = mask(collapse(text))
    return {"row": number, "column": column, "text": text[:LOST_TEXT] + ("..." if len(text) > LOST_TEXT else "")}


class Table:
    """The rows of a file, with its header row found by the words in it."""

    def __init__(self, path: str, kind: str):
        self.path, self.kind, self.name = path, kind, os.path.basename(path)
        self.unreadable = self.unusable = 0
        self.lost_rows, self.lost_cells = [], []        # the first of them, named
        text = read_text(path)
        best, widest = None, []
        for separator in "\t,;":
            rows = self.split(text, separator)
            head = [[c.strip() for c in r] for r in rows[:HEADER_ROWS]]
            widest = max([widest] + head, key=lambda r: sum(map(bool, r)))
            for i, cells in enumerate(head):
                filled = sum(map(bool, cells))
                columns = columns_for(kind, list(map(header_words, cells))) if filled >= (1 if kind == "list" else 2) else {}
                if columns:
                    if best is None or filled > best[0]:
                        best = (filled, separator, rows, i, columns)
                    break
        self.recognised = best is not None
        if best is None and kind == "list":
            separator = max("\t,;", key=lambda s: sum(len(r) > 1 for r in self.split(text, s)[:HEADER_ROWS]))
            rows = self.split(text, separator)
            # With one column there is nothing to say that the first line is a header, so it is read as a phrase.
            alone = all(sum(bool(c.strip()) for c in r) < 2 for r in rows)
            best = (1, separator, [["phrase"]] + rows if alone else rows, 0, {"text": 0})
        if best is None or not best[2]:
            self.refuse(widest)
        _, separator, rows, start, self.columns = best
        self.headers = [c.strip() for c in rows[start]]
        self.title_lines = [separator.join(r).strip().strip(separator).strip() for r in rows[:start]]
        self.total_rows, self.rows = [], []
        for raw in rows[start + 1:]:
            cells = Row([c.strip() for c in raw] + [""] * (len(self.headers) - len(raw)), raw.number)
            if self.is_total(cells):
                self.total_rows.append(" | ".join(c for c in cells if c))
            else:
                self.rows.append(cells)

    @staticmethod
    def split(text: str, separator: str) -> list[list[str]]:
        try:
            return [Row(r, n) for n, r in enumerate(csv.reader(io.StringIO(text, newline=""), delimiter=separator), 1)
                    if any(c.strip() for c in r)]
        except csv.Error:
            return []

    def refuse(self, widest: list[str]) -> None:
        if self.kind == "keywords" and any(header_words(c) == "search term" for c in widest):
            raise InputProblem(f"{self.path} has a Search term column, so it is a search terms report. Give it with "
                               "--search-terms.")
        headers = ", ".join(repr(c) for c in widest if c) or "nothing"
        raise InputProblem(f"{self.path}: no header row for --{self.kind} was found in the first {HEADER_ROWS} rows. Headers "
                           f"found: {headers}. Needed: {NEEDED.get(self.kind, 'Keyword')}.")

    def is_total(self, cells: list[str]) -> bool:
        """A row of totals. A search such as "total gym" in a row that names its campaign or match type is data."""
        at = next((i for i, c in enumerate(cells) if c), None)
        if at is None or not cells[at].lower().startswith("total"):
            return False
        phrase = self.columns.get("term", self.columns.get("keyword", self.columns.get("text")))
        if at != phrase or not re.match(r"total\w*\s+[^\s:]", cells[at], re.IGNORECASE) or ":" in cells[at]:
            return True
        if self.kind == "list":
            return False
        others = [self.columns[f] for f in ("campaign", "ad_group", "keyword", "match_type", "competition", "currency")
                  if f in self.columns and self.columns[f] != at]
        return not any(cells[i] not in UNKNOWN_CELLS for i in others)

    def text(self, cells: list[str], field: str) -> str:
        """The cell of a column. A dash is how a report shows nothing."""
        at = self.columns.get(field)
        value = collapse(cells[at]) if at is not None else ""
        return "" if value in UNKNOWN_CELLS else value

    def figure(self, cells: list[str], field: str):
        at = self.columns.get(field)
        if at is None:
            return None
        value, readable = parse_number(cells[at])
        if not readable:
            self.not_read(cells, field)
        return value

    def named_cell(self, cells: list[str], field: str) -> dict:
        at = self.columns[field]
        return lost_cell(cells.number, self.headers[at] or f"column {at + 1}", cells[at])

    def not_read(self, cells: list[str], field: str) -> None:
        """Count a cell that is no number, and name the first ones."""
        self.unreadable += 1
        if len(self.lost_cells) < LOST_SHOWN:
            self.lost_cells.append(self.named_cell(cells, field))

    def not_usable(self, cells: list[str]) -> None:
        """Count a row without a phrase or a headline, and name the first ones."""
        self.unusable += 1
        field = next((f for f in ("term", "keyword", "text", "headline_1") if f in self.columns), next(iter(self.columns)))
        if len(self.lost_rows) < LOST_SHOWN:
            self.lost_rows.append(self.named_cell(cells, field))

    def figures(self, cells: list[str], fields=NUMBER_FIELDS) -> dict:
        return {f: self.figure(cells, f) for f in fields}

    def about(self, used: int, label: str = "", other: str = "", other_ads: dict | None = None) -> dict:
        """What the run remembers of this file."""
        taken = [f'"{self.headers[i]}" as {f.replace("_", " ")}' for f, i in self.columns.items()] if self.recognised else []
        places = set(self.columns.values())
        return {"kind": self.kind, "file": self.name, "label": label, "rows": len(self.rows), "rows_used": used,
                "rows_not_usable": self.unusable, "cells_not_read": self.unreadable, "lost_rows": self.lost_rows,
                "lost_cells": self.lost_cells, "title_lines": self.title_lines,
                "total_rows": self.total_rows, "columns": taken, "fields": sorted(self.columns) if self.recognised else [],
                "not_used": [h for i, h in enumerate(self.headers) if h and i not in places] if self.recognised else [],
                "note": other, "other_ads": dict(other_ads or {})}


# ---------------------------------------------------------------------------
# The kinds of file
# ---------------------------------------------------------------------------

def match_of(cell: str, syntax: str | None) -> str:
    """The match type of a keyword: from its column, else from its syntax, else broad."""
    return next((m for m in MATCHES if m in cell.lower()), syntax or "broad")


def read_terms(path: str) -> tuple[list[dict], dict]:
    table, found = Table(path, "search-terms"), []
    for cells in table.rows:
        written = table.text(cells, "term")
        text = mask(written)
        if not words_of(text):
            table.not_usable(cells)
            continue
        row = {f: table.text(cells, f) for f in ("match_type", "added_excluded", "campaign", "ad_group", "keyword", "currency")}
        found.append({"text": text, **row, **table.figures(cells, NUMBER_FIELDS[:5]), "masked": text != written,
                      "file": table.name})
    return found, table.about(len(found))


def keyword_entry(table: Table, cells: list[str]) -> dict | None:
    text, syntax = take_syntax(table.text(cells, "keyword"))
    if not words_of(text):
        return None
    return {"text": text, "match": match_of(table.text(cells, "match_type"), syntax), "campaign": table.text(cells, "campaign"),
            "ad_group": table.text(cells, "ad_group"), "file": table.name}


def positive_entry(table: Table, cells: list[str], entry: dict) -> dict:
    status = " / ".join(filter(None, (table.text(cells, f) for f in ("keyword_status", "status"))))
    return {**entry, "status": status, **table.figures(cells, ("clicks", "impressions", "cost", "conversions", "quality_score")),
            "final_url": table.text(cells, "final_url"), "currency": table.text(cells, "currency")}


def negative_entry(table: Table, cells: list[str], entry: dict) -> dict:
    """A negative with its level: as the file names it, else by the cells that are filled.

    The column "Added to" is the campaign or the ad group when the level says so, else the name of a list. A filled cell
    of the Campaign, Ad group or list column goes before it.
    """
    told = table.text(cells, "level").lower()
    kind = table.text(cells, "match_type").lower()
    listed, added_to = table.text(cells, "list"), table.text(cells, "added_to")
    level = next((n for n in ("ad group", "campaign", "list", "account") if n in told), None)
    if "campaign negative" in kind:
        level = "campaign"
    if level is None:
        level = ("ad group" if entry["ad_group"] else "campaign" if entry["campaign"] else
                 "list" if listed or added_to else "account")
    field = {"ad group": "ad_group", "campaign": "campaign"}.get(level)
    if field:
        entry = {**entry, field: entry[field] or added_to}
    return {**entry, "level": level, "list": listed or ("" if field else added_to), "in_campaigns": []}


def place_negatives(negatives: list[dict], places: set) -> None:
    """Look up the campaign of each ad group negative that names none, among the (campaign, ad group) the files name.

    One campaign: it is taken. Several: the campaign stays empty, which holds the negative against each of them, and
    `in_campaigns` names them. None: nothing is held against it.
    """
    known = {}
    for campaign, ad_group in sorted(places):
        if key(campaign) and key(ad_group):
            known.setdefault(key(ad_group), {}).setdefault(key(campaign), campaign)
    for n in negatives:
        if n["level"] == "ad group" and n["ad_group"] and not n["campaign"]:
            found = list(known.get(key(n["ad_group"]), {}).values())
            if len(found) == 1:
                n["campaign"] = found[0]
            else:
                n["in_campaigns"] = found


def ad_entry(table: Table, cells: list[str]) -> dict | None:
    lines = []
    for kind, most in (("headline", HEADLINES_MAX), ("description", DESCRIPTIONS_MAX)):
        for n in range(1, most + 1):
            text = table.text(cells, f"{kind}_{n}")
            pin = re.search(r"\d", table.text(cells, f"{kind}_{n}_position"))
            if text:
                lines.append({"kind": kind, "number": n, "text": text, "pin": int(pin.group()) if pin else None})
    if not any(line["kind"] == "headline" for line in lines):
        return None
    lines += [{"kind": "path", "number": n, "text": table.text(cells, f"path_{n}"), "pin": None}
              for n in (1, 2) if table.text(cells, f"path_{n}")]
    status = " / ".join(filter(None, (table.text(cells, f) for f in ("ad_status", "status"))))
    return {"campaign": table.text(cells, "campaign"), "ad_group": table.text(cells, "ad_group"), "status": status,
            "enabled": not re.search("paused|removed", status, re.IGNORECASE), "lines": lines,
            "final_url": table.text(cells, "final_url"), **table.figures(cells, tuple(FIGURES)),
            "currency": table.text(cells, "currency"), "file": table.name}


def is_other_type(table: Table, cells: list[str]) -> bool:
    return "ad_type" in table.columns and "responsive search" not in table.text(cells, "ad_type").lower()


def types_note(types: Counter) -> str:
    """What becomes of the ads that are no responsive search ads."""
    if not types:
        return ""
    text = "Ads of another type, not read: " + ", ".join(f"{t} ({n})" for t, n in types.items()) + (
        ". They stay in the account untouched: the plan neither keeps nor replaces them.")
    if any("expanded text" in t.lower() for t in types):
        text += " Expanded text ads can no longer be created or edited since 30 June 2022, and they still serve."
    return text


def read_keywords(path: str) -> tuple[list[dict], list[dict], dict]:
    """(keywords, the negatives that stand among them, about the file)."""
    table, found, negatives = Table(path, "keywords"), [], []
    for cells in table.rows:
        entry = keyword_entry(table, cells)
        if entry is None:
            table.not_usable(cells)
        elif "negative" in table.text(cells, "match_type").lower():
            negatives.append(negative_entry(table, cells, entry))
        else:
            found.append(positive_entry(table, cells, entry))
    note = f"{many(len(negatives), 'row')} with a negative match type read as negative keywords." if negatives else ""
    return found, negatives, table.about(len(found) + len(negatives), other=note)


def read_negatives(path: str) -> tuple[list[dict], dict]:
    table, found = Table(path, "negatives"), []
    for cells in table.rows:
        entry = keyword_entry(table, cells)
        if entry is None:
            table.not_usable(cells)
        else:
            found.append(negative_entry(table, cells, entry))
    return found, table.about(len(found))


def read_ads(path: str) -> tuple[list[dict], dict]:
    table, found, types = Table(path, "ads"), [], Counter()
    for cells in table.rows:
        if is_other_type(table, cells):
            types[table.text(cells, "ad_type") or "no type named"] += 1
            continue
        entry = ad_entry(table, cells)
        if entry is None:
            table.not_usable(cells)
        else:
            found.append(entry)
    return found, table.about(len(found), other=types_note(types), other_ads=types)


def read_editor(path: str) -> tuple[list[dict], list[dict], list[dict], set, dict]:
    """(keywords, negatives, ads, the ad groups of the other rows, about the file) from an export of Google Ads Editor."""
    table, keywords, negatives, ads, types, others = Table(path, "editor"), [], [], [], Counter(), 0
    places = set()
    for cells in table.rows:
        if table.text(cells, "keyword"):
            entry = keyword_entry(table, cells)
            if entry is None:
                table.not_usable(cells)
            elif "negative" in table.text(cells, "match_type").lower():
                negatives.append(negative_entry(table, cells, entry))
            else:
                keywords.append(positive_entry(table, cells, entry))
            continue
        places.add((table.text(cells, "campaign"), table.text(cells, "ad_group")))
        ad = ad_entry(table, cells)
        if ad is None:
            others += 1
        elif is_other_type(table, cells):
            types[table.text(cells, "ad_type") or "no type named"] += 1
        else:
            ads.append(ad)
    note = (f"{many(len(keywords), 'keyword')}, {many(len(negatives), 'negative')}, {many(len(ads), 'ad')}. "
            f"Other rows, not read: {others:,}. {types_note(types)}").strip()
    return keywords, negatives, ads, places, table.about(len(keywords) + len(negatives) + len(ads), other=note,
                                                           other_ads=types)


ONE_FIGURE = r"(\d[\d.,'\u2019\s]*?)\s*([kmb])?"
RANGE_RE = re.compile(rf"{ONE_FIGURE}(?:\s*(?:-|\u2013|\u2014|\u2212|\bto\b)\s*{ONE_FIGURE})?", re.IGNORECASE)
MULTIPLES = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}


def parse_figure(text: str) -> tuple | None:
    """(low, high) of a cell such as "1,300", "1.3K", "1K - 10K" or "10K to 100K". None when it is no figure."""
    match = RANGE_RE.fullmatch(text.strip())
    if not match:
        return None

    def one(digits: str, multiple: str | None):
        digits = SPACE_RE.sub("", digits)
        if multiple is None:
            return plain_number(digits)
        if not re.fullmatch(r"\d+(?:[.,]\d+)?", digits):
            return None
        return tidy(float(digits.replace(",", ".")) * MULTIPLES[multiple.lower()])

    low = one(match.group(1), match.group(2))
    high = low if match.group(3) is None else one(match.group(3), match.group(4))
    return None if low is None or high is None else (min(low, high), max(low, high))


def read_planner(path: str) -> tuple[list[dict], dict]:
    table, found = Table(path, "planner"), []
    for cells in table.rows:
        text = take_syntax(table.text(cells, "text"))[0]
        if not words_of(text):
            table.not_usable(cells)
            continue
        read = []
        for field in ("searches", "searches_low", "searches_high"):
            written = table.text(cells, field)
            if written:
                figure = parse_figure(written)
                if figure is None:
                    table.not_read(cells, field)
                read += figure or ()
        entry = {"text": text, "searches_low": min(read, default=None), "searches_high": max(read, default=None)}
        entry.update({f: table.figure(cells, f) for f in ("bid_low", "bid_high")})
        entry.update({f: table.text(cells, f) for f in ("competition", "competition_index", "currency")})
        found.append({**entry, "file": table.name})
    return found, table.about(len(found))


def read_list(value: str) -> tuple[list[dict], dict]:
    label, sign, path = value.partition("=")
    if not sign or os.path.exists(value) or "/" in label or os.sep in label:
        label, path = os.path.splitext(os.path.basename(value))[0], value
    label = collapse(label) or "list"
    found = []
    if path.lower().endswith(".txt"):
        lines, lost = [(n, line) for n, line in enumerate(read_text(path).splitlines(), 1) if line.strip()], []
        for n, line in lines:
            text, syntax = take_syntax(line)
            if words_of(text):
                found.append({"text": text, "match": syntax, "group": "", "page": "", "list": label})
            else:
                lost.append(lost_cell(n, "phrase", line))
        about = {"kind": "list", "file": os.path.basename(path), "label": label, "rows": len(lines), "rows_used": len(found),
                 "rows_not_usable": len(lines) - len(found), "cells_not_read": 0, "lost_rows": lost[:LOST_SHOWN], "lost_cells": [],
                 "title_lines": [], "total_rows": [], "columns": [], "fields": [], "not_used": [], "note": "One phrase a line.",
                 "other_ads": {}}
        return found, about
    table = Table(path, "list")
    searches = "text" in table.columns and header_words(table.headers[table.columns["text"]]) == "search term"
    for cells in table.rows:
        text, syntax = take_syntax(table.text(cells, "text"))
        text = mask(text) if searches else text
        if words_of(text):
            found.append({"text": text, "match": syntax, "group": table.text(cells, "group"), "page": table.text(cells, "page"),
                          "list": label})
        else:
            table.not_usable(cells)
    note = "" if table.recognised else ("No header was recognised, so the first column was read as the phrase"
                                        + (" and the first line as its header." if table.headers != ["phrase"] else "."))
    return found, table.about(len(found), label, note)


class PageText(HTMLParser):
    """The visible text of a saved page. A block element ends a line."""

    LEFT_OUT = frozenset(("script", "style", "template", "svg", "noscript"))
    BLOCKS = frozenset("address article aside blockquote body br button caption dd details div dl dt fieldset figcaption figure "
                       "footer form h1 h2 h3 h4 h5 h6 head header hr legend li main nav ol option p pre section select summary "
                       "table tbody td tfoot th thead title tr ul".split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.inside = [], []

    def handle_starttag(self, tag, attrs):
        if tag in self.LEFT_OUT:
            self.inside.append(tag)
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.inside:
            while self.inside.pop() != tag:
                pass
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.inside:
            self.parts.append(re.sub(r"[ \t\r\n\f]+", " ", data))


def read_words(path: str) -> str:
    """The text of a saved page or a claims file."""
    text = read_text(path)
    if path.lower().endswith((".html", ".htm")) or text.lstrip().startswith("<"):
        parser = PageText()
        parser.feed(text)
        parser.close()
        text = "".join(parser.parts)
    return "\n".join(line.strip(" \t\r") for line in text.splitlines() if line.strip())


ADDRESS_RE = re.compile(r"https?://([^\s/?#]+)([^\s?#]*)(?:\?([^\s#]*))?(?:#\S*)?", re.IGNORECASE)


def is_address(url: str) -> bool:
    return bool(ADDRESS_RE.fullmatch(url))


def address_key(url: str) -> str:
    """The same for http and https, a slash at the end, a fragment and utm_ tags."""
    match = ADDRESS_RE.fullmatch(url.strip())
    if not match:
        return url.strip()
    query = "&".join(p for p in (match.group(3) or "").split("&") if p and not p.lower().startswith("utm_"))
    return match.group(1).lower() + match.group(2).rstrip("/") + ("?" + query if query else "")


def read_page(value: str) -> dict:
    """URL=FILE. An address can hold the sign too, so the split that names a file is taken."""
    cuts = [m.start() for m in re.finditer("=", value)]
    if not cuts:
        raise InputProblem(f"--page {value}: write it as URL=FILE.")
    cut = next((c for c in reversed(cuts) if os.path.isfile(value[c + 1:])), cuts[-1])
    url, path = value[:cut].strip(), value[cut + 1:].strip()
    if not is_address(url) or not path:
        raise InputProblem(f"--page {value}: write it as URL=FILE, with an address that begins with http:// or https://.")
    return {"url": url, "file": os.path.basename(path), "text": read_words(path)}


# ---------------------------------------------------------------------------
# Arithmetic
# ---------------------------------------------------------------------------

def rate_of(rows: list[dict]) -> dict:
    """The conversion rate of a file, and how many clicks without a conversion are more than chance."""
    both = [r for r in rows if r.get("clicks") is not None and r.get("conversions") is not None]
    clicks, conversions = total(both, "clicks")[0], total(both, "conversions")[0]
    result = {"clicks": clicks, "conversions": conversions, "rate": None, "clicks_needed": None, "why": ""}
    if not clicks:
        result["why"] = "no row has both clicks and conversions, or the clicks add up to 0"
    elif not conversions:
        result["why"] = "the file shows no conversion at all, so it gives no rate to judge by"
    elif conversions >= clicks:
        result["why"] = "the file shows as many conversions as clicks or more, so its rate is of no use here"
    else:
        rate = conversions / clicks
        needed = max(1, int(math.log(CHANCE_LINE) / math.log1p(-rate)) - 1)
        while (1 - rate) ** needed >= CHANCE_LINE:
            needed += 1
        result.update(rate=rate, clicks_needed=needed)
    return result


def judge_waste(row: dict, rate: dict) -> tuple[str, float | None]:
    """("strong", "weak", "not judged" or "", the chance of no conversion at the file's rate)."""
    if not row.get("cost") or row["cost"] <= 0 or row.get("conversions") != 0:
        return "", None
    if rate["rate"] is None or row.get("clicks") is None:
        return "not judged", None
    chance = (1 - rate["rate"]) ** row["clicks"]
    return ("strong" if chance < CHANCE_LINE else "weak"), chance


def ratios(row: dict) -> dict:
    """Figures worked out from two figures of one row. Arithmetic, never read from a file."""
    clicks, cost, conversions = row.get("clicks"), row.get("cost"), row.get("conversions")

    def share(a, b):
        return None if a is None or not b else round(a / b, 6)

    return {"cpc": share(cost, clicks), "conv_rate": share(conversions, clicks), "cost_per_conv": share(cost, conversions)}


# ---------------------------------------------------------------------------
# Step 1: marks, words and the account as it stands
# ---------------------------------------------------------------------------

def place_text(campaign: str, ad_group: str = "") -> str:
    return " > ".join(filter(None, (campaign, ad_group))) or "no place named"


def merge_in(known: list[dict], new: list[dict], identity) -> int:
    """Add rows of another file. A row that an earlier file gave already only fills what is missing there."""
    seen = {}
    for row in known:
        seen.setdefault(identity(row), row)
    joined = 0
    for row in new:
        old = seen.get(identity(row))
        if old is None:
            known.append(row)
            continue
        joined += 1
        for field, value in row.items():
            if old.get(field) in (None, ""):
                old[field] = value
    return joined


def halted(row: dict) -> str:
    """"removed" or "paused" when the status of a keyword holds that word, else "". Removed goes first."""
    status = row.get("status", "").lower()
    return next((word for word in ("removed", "paused") if word in status), "")


def running(keywords: list[dict]) -> list[dict]:
    return [k for k in keywords if not halted(k)]


def text_identity(row: dict) -> tuple:
    return key(row["campaign"]), key(row["ad_group"]), norm(row["text"]), row["match"]


def keyword_identity(row: dict) -> tuple:
    """A removed keyword and the same one that is there again are two rows."""
    return text_identity(row) + (halted(row) == "removed",)


def negative_identity(row: dict) -> tuple:
    return (row["level"], key(row["list"]) if row["level"] == "list" else "") + text_identity(row)


def ad_identity(row: dict) -> tuple:
    return key(row["campaign"]), key(row["ad_group"]), row["final_url"], tuple((x["kind"], x["text"]) for x in row["lines"])


def number_ids(rows: list[dict], letter: str, width: int = 4) -> None:
    for i, row in enumerate(rows, 1):
        row["id"] = f"{letter}{i:0{width}d}"


def mark_phrases(rows: list[dict], brands: list[list[str]]) -> None:
    for row in rows:
        words = words_of(row["text"])
        row["brand"] = holds_brand(words, brands)
        row["intent"] = intents_of(words)
        row["bucket"] = bucket_of(row["intent"])


def mark_terms(data: dict) -> None:
    """Every mark of a search term."""
    terms, places = data["terms"], {}
    for k in data["keywords"]:
        places.setdefault(norm(k["text"]), []).append(place_text(k["campaign"], k["ad_group"]))
    phrases = Phrases(t["text"] for t in terms)
    for t in terms:
        found = places.get(norm(t["text"]), [])
        t["is_keyword"] = bool(found) if data["have"]["keywords"] else None
        t["keyword_in"] = list(dict.fromkeys(found))
        t["blocked_by"] = []
        t.update(ratios(t))
        t["waste"], t["chance_of_zero"] = judge_waste(t, data["rate"])
        conversions = t["conversions"]
        t["own_keyword"] = ""
        if conversions is not None and not found and not t["masked"]:
            t["own_keyword"] = ("2 or more" if conversions >= OWN_KEYWORD_MIN_CONVERSIONS else
                                "one conversion" if conversions == 1 else "")
    for n in data["negatives"]:
        for i in phrases.blocked(n["text"], n["match"]):
            if applies(n, terms[i]["campaign"], terms[i]["ad_group"]):
                terms[i]["blocked_by"].append(n["id"])


def count_words(data: dict) -> list[dict]:
    """Every word and every two neighbouring words of the search terms, with the figures of the terms that hold them."""
    holding = {}
    for t in data["terms"]:
        words = words_of(t["text"])
        plain = [w for w in words if not MASKED_RE.fullmatch(w)]
        held = {(w,) for w in plain if w not in FUNCTION_WORDS}
        held |= {(a, b) for a, b in zip(words, words[1:])
                 if not MASKED_RE.fullmatch(a) and not MASKED_RE.fullmatch(b) and not {a, b} <= FUNCTION_WORDS}
        for word in held:
            holding.setdefault(word, []).append(t)
    in_keywords = Counter()
    for k in data["keywords"]:
        words = words_of(k["text"])
        in_keywords.update({(w,) for w in words} | set(zip(words, words[1:])))
    needed, rows = data["rate"]["clicks_needed"], []
    for word, terms in holding.items():
        distinct = len({norm(t["text"]) for t in terms})
        (clicks, _), (cost, _), (conversions, known) = (total(terms, f) for f in ("clicks", "cost", "conversions"))
        candidate = note = ""
        if conversions == 0 and known == len(terms) and cost and distinct >= WORD_MIN_TERMS:
            candidate = "not judged" if needed is None or clicks is None else "strong" if clicks >= needed else "weak"
            if in_keywords[word]:
                note = f"a negative of this word would block {many(in_keywords[word], 'keyword')} of the account"
        rows.append({"word": " ".join(word), "terms": distinct, "clicks": clicks, "cost": cost, "conversions": conversions,
                     "in_keywords": in_keywords[word] if data["have"]["keywords"] else None,
                     "brand": any(stands_in(list(word), b) or stands_in(b, list(word)) for b in data["brand_words"]),
                     "candidate": candidate, "note": note})
    order = {"strong": 0, "weak": 1, "not judged": 1, "": 2}
    return sorted(rows, key=lambda r: (order[r["candidate"]], -(r["cost"] or 0), -r["terms"], r["word"]))


def describe_groups(data: dict) -> list[dict]:
    """One entry for each ad group that a file names."""
    groups = {}

    def entry(row: dict) -> dict:
        return groups.setdefault((key(row["campaign"]), key(row["ad_group"])), {
            "campaign": row["campaign"], "ad_group": row["ad_group"], "k": [], "n": [], "a": [], "t": []})

    for kind, letter in (("keywords", "k"), ("ads", "a"), ("terms", "t")):
        for row in data[kind]:
            if row["ad_group"]:
                entry(row)[letter].append(row)
    for n in data["negatives"]:
        if n["level"] == "ad group" and n["ad_group"]:
            places = [{**n, "campaign": c} for c in n["in_campaigns"]] or [n]
            for place in places:
                entry(place)["n"].append(n)
    result = []
    for g in groups.values():
        everything, keywords, terms = g["k"], running(g["k"]), g["t"]
        split = [set(words_of(k["text"])) for k in keywords]
        counts = Counter(w for words in split for w in sorted(words) if w not in FUNCTION_WORDS)
        theme = [w for w, n in counts.most_common() if n >= THEME_SHARE * len(keywords)]
        costs = {b: total([t for t in terms if t["bucket"] == b], "cost")[0] for b in BUCKETS + ("",)}
        cost = total(terms, "cost")[0]
        off = total([t for t in terms if not set(theme) & set(words_of(t["text"]))], "cost")[0]
        figures = {f: dict(zip(("sum", "rows"), total(everything, f))) for f in ("clicks", "cost", "conversions")}
        result.append({
            "campaign": g["campaign"], "ad_group": g["ad_group"], "keywords": len(keywords),
            "paused": len(everything) - len(keywords), "by_match": {m: sum(k["match"] == m for k in keywords) for m in MATCHES},
            "brand": sum(k["brand"] for k in keywords), "not_brand": sum(not k["brand"] for k in keywords), "figures": figures,
            "currency": currency_of(everything or terms), "theme": theme,
            "outside": [k["text"] for k, words in zip(keywords, split) if not words & set(theme)],
            "buckets": dict(Counter(k["bucket"] or "no intent word" for k in keywords)),
            "negatives": [as_typed(n["text"], n["match"]) for n in g["n"]], "ads": len(g["a"]),
            "enabled_ads": sum(a["enabled"] for a in g["a"]),
            "final_urls": list(dict.fromkeys(a["final_url"] for a in g["a"] if a["final_url"])), "terms": len(terms),
            "terms_cost": cost, "terms_cost_by_bucket": {b or "no intent word": c for b, c in costs.items() if c is not None},
            "off_theme_share": round((off or 0) / cost, 6) if theme and cost else None})
    return result


def what_is_there(data: dict, files: list[dict]) -> dict:
    """Which files and columns the findings can rest on. A column without one known value counts as missing."""
    kinds = {f["kind"] for f in files}
    editor = {field for f in files if f["kind"] == "editor" for field in f["fields"]}
    have = {"terms": "search-terms" in kinds, "keywords": "keywords" in kinds or "keyword" in editor,
            "negatives": "negatives" in kinds or bool(data["negatives"]) or {"keyword", "match_type"} <= editor,
            "ads": "ads" in kinds or "headline_1" in editor, "planner": "planner" in kinds, "brand": bool(data["brand"]),
            "terms.match": any(t["match_type"] for t in data["terms"]),
            "terms.keyword": any(t["keyword"] for t in data["terms"]),
            "terms.campaign": any(t["campaign"] for t in data["terms"]),
            "terms.ad_group": any(t["ad_group"] for t in data["terms"]),
            "keywords.ad_group": any(k["ad_group"] for k in data["keywords"] + data["removed_keywords"]),
            "ads.ad_group": any(a["ad_group"] for a in data["ads"])}
    for kind in ("terms", "keywords"):
        for field in ("clicks", "cost", "conversions"):
            have[f"{kind}.{field}"] = any(
                r[field] is not None for r in data[kind] + (data["removed_keywords"] if kind == "keywords" else []))
    return have


# ---------------------------------------------------------------------------
# Step 1: the findings
# ---------------------------------------------------------------------------

THIS_TOOL = "this tool's choice"
NEED_TEXT = {"terms": "a search terms file", "keywords": "a keyword file", "negatives": "a negative keywords file",
             "ads": "an ads file", "brand": "the brand words (--brand)", "terms.match": "a Match type column in the search terms file",
             "keywords.ad_group": "an Ad group column in the keyword file", "ads.ad_group": "an Ad group column in the ads file",
             **{f"{kind}.{f}": f"{f} in the {name} file" for kind, name in (("terms", "search terms"), ("keywords", "keyword"))
                for f in ("clicks", "cost", "conversions")}}


def keyword_name(k: dict) -> str:
    """A keyword as typed, with a word on its status when it does not run."""
    return as_typed(k["text"], k["match"]) + (f" ({halted(k)})" if halted(k) else "")


def term_figures(t: dict) -> str:
    return f"{some(t['clicks'], 'click')}, cost {money(t['cost'], t['currency'])}, {some(t['conversions'], 'conversion')}"


def finding(sentence: str, basis: str, items=(), **figures) -> dict:
    return {"sentence": sentence, "basis": basis, "items": list(items), "figures": figures}


def waste_finding(rows: list[dict], what: str, where: str, name) -> list[dict]:
    """A1 and A16: rows with cost and no conversion."""
    waste = sorted((r for r in rows if r["waste"]), key=lambda r: -r["cost"])
    if not waste:
        return []
    strong = [r for r in waste if r["waste"] == "strong"]
    cost, everything, hard = (total(r, "cost")[0] for r in (waste, rows, strong))
    currency = currency_of(rows)
    sentence = (f"{len(waste):,} of {many(len(rows), what)} cost money and brought no conversion: {money(cost, currency)}, "
                f"{percent(cost / everything)} of the cost of all {where}. ")
    if all(r["waste"] == "not judged" for r in waste):
        sentence += "None could be judged strong or weak."
    else:
        sentence += f"Strong: {len(strong):,}, with {money(hard or 0, currency)}."
    return [finding(sentence, f"fact and arithmetic; the {CHANCE_LINE:.0%} line is {THIS_TOOL}",
                    [f"{name(r)} ({r['waste']}, {some(r['clicks'], 'click')}, {money(r['cost'], r['currency'])})" for r in waste],
                    count=len(waste), cost=cost, share=round(cost / everything, 6), strong=len(strong), strong_cost=hard or 0)]


def find_own_keywords(data: dict) -> list[dict]:
    found = sorted((t for t in data["terms"] if t["own_keyword"] == "2 or more"), key=lambda t: -t["conversions"])
    if not found:
        return []
    single = sum(t["own_keyword"] == "one conversion" for t in data["terms"])
    sentence = f"{many(len(found), 'search term')} brought {OWN_KEYWORD_MIN_CONVERSIONS} or more conversions and "
    sentence += "is no keyword of the account." if len(found) == 1 else "are no keyword of the account."
    if not data["have"]["keywords"]:
        sentence += " No keyword file was given, so some may be keywords already."
    if single:
        sentence += f" {many(single, 'more term')} brought exactly one."
    items = [f"{t['text']} ({term_figures(t)}; caught by {t['keyword'] or 'a keyword the file does not name'} in "
             f"{place_text(t['campaign'], t['ad_group'])})" for t in found]
    return [finding(sentence, f"fact; the threshold is {THIS_TOOL}", items, count=len(found),
                    conversions=total(found, "conversions")[0], one_conversion=single)]


def find_words(data: dict) -> list[dict]:
    found = [w for w in data["words"] if w["candidate"]]
    if not found:
        return []
    strong = sum(w["candidate"] == "strong" for w in found)
    return [finding(
        f"{many(len(found), 'word or pair of words', 'words and pairs of words')} found in {WORD_MIN_TERMS} or more search terms, "
        f"all without a conversion. Strong: {strong:,}. One term can hold several of them, so their costs must not be added.",
        f"fact and arithmetic; the thresholds are {THIS_TOOL}",
        [f"{w['word']} ({w['candidate']}, {many(w['terms'], 'term')}, {some(w['clicks'], 'click')}, {money(w['cost'])}"
         + (f"; {w['note']}" if w["note"] else "") + ")" for w in found], count=len(found), strong=strong)]


def find_overlaps(data: dict) -> list[dict]:
    keywords, found = running(data["keywords"]), []
    phrases = Phrases(k["text"] for k in keywords)
    for n in data["negatives"]:
        hit = [keywords[i] for i in phrases.blocked(n["text"], n["match"])
               if applies(n, keywords[i]["campaign"], keywords[i]["ad_group"])]
        if hit:
            where = {"ad group": f"of {place_text(n['campaign'], n['ad_group'])}", "campaign": f"of campaign {n['campaign']}",
                     "list": f"of the list {n['list'] or 'without a name'} (the file does not say which campaigns the list is "
                             "applied to, so it is held against all)", "account": "of the account"}[n["level"]]
            found.append(finding(
                f"The negative keyword {as_typed(n['text'], n['match'])} ({n['match']}, {n['id']}) {where} blocks "
                f"{many(len(hit), 'keyword')} in its level.",
                'documented: "Make sure that your negative keywords don\'t overlap with your regular keywords, because this will '
                'cause your ad not to show." (google-ads/answer/7102466 and 7102995); the rules are applied to letters',
                [f"{keyword_name(k)} in {place_text(k['campaign'], k['ad_group'])}" for k in hit], negative=n["id"],
                keywords=len(hit)))
    return found


def by_group(rows: list[dict]) -> dict[tuple, list[dict]]:
    groups = {}
    for row in rows:
        if row["ad_group"]:
            groups.setdefault((key(row["campaign"]), key(row["ad_group"])), []).append(row)
    return groups


def group_name(rows: list[dict]) -> str:
    return place_text(rows[0]["campaign"], rows[0]["ad_group"])


def find_group_doubts(data: dict, code: str) -> list[dict]:
    """A5, A6 and A7: what the keywords of one ad group have in common."""
    found, keywords = [], by_group(running(data["keywords"]))
    for g in data["groups"]:
        name = place_text(g["campaign"], g["ad_group"])
        own = keywords.get((key(g["campaign"]), key(g["ad_group"])), [])
        if code == "A5" and g["keywords"] >= THEME_MIN_KEYWORDS and not g["theme"]:
            found.append(finding(f"{name}: no word stands in at least half of its {g['keywords']} keywords.",
                                 "this tool's measure", map(keyword_name, own), keywords=g["keywords"]))
        buckets = {b: n for b, n in g["buckets"].items() if b in BUCKETS}
        if code == "A6" and len(buckets) > 1:
            found.append(finding(f"{name}: its keywords fall into {len(buckets)} intent buckets: "
                                 + ", ".join(f"{b} {buckets[b]}" for b in BUCKETS if b in buckets) + ".", "this tool's word lists",
                                 [f"{keyword_name(k)} ({k['bucket']})" for k in own if k["bucket"]], **buckets))
        if code == "A7" and g["brand"] and g["not_brand"]:
            found.append(finding(f"{name}: {many(g['brand'], 'keyword')} with a brand word beside "
                                 f"{many(g['not_brand'], 'other keyword')}. Keeping them apart is a habit of the trade.",
                                 "fact, by the brand words given", [keyword_name(k) for k in own if k["brand"]],
                                 brand=g["brand"], not_brand=g["not_brand"]))
    return found


def find_repeats(data: dict) -> list[dict]:
    texts, found = {}, []
    for k in running(data["keywords"]):
        if k["ad_group"]:
            texts.setdefault(norm(k["text"]), []).append(k)
    for rows in texts.values():
        places = by_group(rows)
        if len(places) > 1:
            found.append(finding(
                f"The keyword {rows[0]['text']} stands in {len(places)} ad groups. Google says that keywords "
                "\"targeting the same domain\" do not compete with each other, only one of them can trigger an ad, and Google's own "
                "order decides which. The tool does not compare the domains.",
                "fact; documented (google-ads/answer/2756257)",
                [f"{keyword_name(k)} in {place_text(k['campaign'], k['ad_group'])}" for k in rows], ad_groups=len(places)))
    return found


VARIANT_BASIS = f"documented kinds of close variant (google-ads/answer/9342105); the test on letters is {THIS_TOOL}"


def find_variants(data: dict) -> list[dict]:
    return [finding(f"{group_name(rows)}: {len(texts)} keywords are close variants of each other by their letters and may overlap.",
                    VARIANT_BASIS, texts, keywords=len(texts))
            for rows in by_group(running(data["keywords"])).values() for texts in variant_groups([k["text"] for k in rows])]


RSA_ADVICE = ("documented as Google's advice (google-ads/answer/7684791), which asks for ads \"with 'Good' or 'Excellent' Ad Strength\" and "
              "\"a unique final URL for each\". The tool cannot see Ad Strength and does not act on the final URL half")


def find_ad_counts(data: dict, code: str) -> list[dict]:
    found, ads = [], by_group(data["ads"])
    if code == "A10":
        for place, rows in by_group(data["keywords"]).items():
            enabled = sum(a["enabled"] for a in ads.get(place, []))
            if enabled < RSA_ADVISED:
                found.append(finding(f"{group_name(rows)}: {many(enabled, 'enabled responsive search ad')} in the file. Google "
                                     f"advises at least {RSA_ADVISED}.", RSA_ADVICE,
                                     ads=enabled))
        return found
    for rows in ads.values():
        enabled = [a["id"] for a in rows if a["enabled"]]
        if len(enabled) > RSA_ENABLED_MAX:
            found.append(finding(f"{group_name(rows)}: {len(enabled)} enabled responsive search ads in the file. The limit is "
                                 f"{RSA_ENABLED_MAX}.", "documented limit (google-ads/answer/6372658)", enabled, ads=len(enabled)))
    return found


def find_line_doubts(data: dict) -> list[dict]:
    found = []
    for a in data["ads"]:
        items = [f"{x['kind']} {x['number']} counts {counted(x['text'])} of {LINE_LIMITS[x['kind']]}: {x['text']}"
                 for x in a["lines"] if counted(x["text"]) > LINE_LIMITS[x["kind"]]]
        for kind, least in (("headline", HEADLINES_MIN), ("description", DESCRIPTIONS_MIN)):
            there = sum(x["kind"] == kind for x in a["lines"])
            if there < least:
                items.append(f"{many(there, kind)}, and the minimum is {least}")
        if items:
            found.append(finding(f"The ad {a['id']} in {place_text(a['campaign'], a['ad_group'])} does not fit Google's limits.",
                                 "documented limits (google-ads/answer/7684791); the way of counting is this tool's reading", items))
    return found


def holds_a_keyword(text: str, keywords: list[str]) -> bool:
    """Whether a line holds every word of at least one of the keywords."""
    words = set(words_of(with_default(text)))
    return any(set(words_of(k)) <= words for k in keywords if words_of(k))


def find_missing_keyword(data: dict) -> list[dict]:
    found, keywords = [], by_group(running(data["keywords"]))
    for a in data["ads"]:
        own = [k["text"] for k in keywords.get((key(a["campaign"]), key(a["ad_group"])), [])] if a["ad_group"] else []
        headlines = [x["text"] for x in a["lines"] if x["kind"] == "headline"]
        if own and not any(holds_a_keyword(h, own) for h in headlines):
            found.append(finding(f"The ad {a['id']} in {place_text(a['campaign'], a['ad_group'])}: no headline holds every word of "
                                 "one of the keywords of its ad group.", "documented as Google's advice (google-ads/answer/7684791)",
                                 headlines))
    return found


def find_coverage(data: dict) -> list[dict]:
    parts, figures = [], {}
    for field in ("clicks", "cost"):
        some, everything = total(data["terms"], field)[0], total(data["keywords"], field)[0]
        if some is not None and everything:
            figures[field] = round(some / everything, 6)
            parts.append(f"{percent(some / everything)} of the {field} ({figure_text(field, some)} of {figure_text(field, everything)})")
    if not parts:
        return []
    return [finding(f"The search terms file holds {' and '.join(parts)} of the keyword file. This only means something when both "
                    "files cover the same dates, and the tool cannot check that."
                    + (" Removed keywords are not in the figures of the keyword file." if data["removed_keywords"] else ""),
                    "arithmetic", **figures)]


def find_by_match(data: dict) -> list[dict]:
    groups = {}
    for t in data["terms"]:
        groups.setdefault(t["match_type"] or "no match type named", []).append(t)
    items = []
    for name, rows in groups.items():
        clicks, cost, conversions = (total(rows, f)[0] for f in ("clicks", "cost", "conversions"))
        items.append(f"{name}: {many(len(rows), 'term')}, {some(clicks, 'click')}, cost {money(cost, currency_of(rows))}, "
                     f"{some(conversions, 'conversion')}")
    return [finding("Clicks, cost and conversions by the match type of the search term. This is not the match type of the keyword.",
                    "arithmetic", items)]


def find_keyword_symbols(rows: list[dict], name) -> list[dict]:
    """A17 and L2."""
    return [finding(f"{name(r)} {' and '.join(doubts)}.",
                    "documented list (google-ads/answer/2453981); the two numbers are Keyword Planner's limits and a caution only")
            for r in rows for doubts in [keyword_doubts(r["text"])] if doubts]


def find_blocked_terms(data: dict) -> list[dict]:
    found = [t for t in data["terms"] if t["blocked_by"] and t["clicks"]]
    if not found:
        return []
    texts = {n["id"]: as_typed(n["text"], n["match"]) + (" (from a list)" if n["level"] == "list" else "") for n in data["negatives"]}
    clicks, cost = total(found, "clicks")[0], total(found, "cost")[0]
    return [finding(f"{many(len(found), 'search term')} with clicks in the file would be blocked by a negative keyword of the "
                    f"account: {some(clicks, 'click')}, cost {money(cost, currency_of(found))}. The tool cannot know when the "
                    "negative was added.", "fact, by the documented rules applied to letters",
                    [f"{t['text']} ({term_figures(t)}; blocked by {', '.join(texts[i] for i in t['blocked_by'])})" for t in found],
                    count=len(found), clicks=clicks, cost=cost)]


AD_GROUP_KEYWORDS = ("keywords", "keywords.ad_group")
ACCOUNT_FINDINGS = (
    ("A1", "Search terms with cost and no conversion", ("terms", "terms.clicks", "terms.cost", "terms.conversions"),
     lambda d: waste_finding(d["terms"], "search term", "terms in the file", lambda t: t["text"])),
    ("A2", "Converting search terms that are no keyword", ("terms", "terms.conversions"), find_own_keywords),
    ("A3", "Words that stand only in terms without a conversion", ("terms", "terms.cost", "terms.conversions"), find_words),
    ("A4", "Negative keywords that block a keyword", ("negatives", "keywords"), find_overlaps),
    ("A5", "Ad groups without a common word", AD_GROUP_KEYWORDS, lambda d: find_group_doubts(d, "A5")),
    ("A6", "Ad groups that mix intents", AD_GROUP_KEYWORDS, lambda d: find_group_doubts(d, "A6")),
    ("A7", "Ad groups that mix brand keywords with others", AD_GROUP_KEYWORDS + ("brand",), lambda d: find_group_doubts(d, "A7")),
    ("A8", "The same keyword in several ad groups", AD_GROUP_KEYWORDS, find_repeats),
    ("A9", "Close variants in one ad group", AD_GROUP_KEYWORDS, find_variants),
    ("A10", "Ad groups with fewer ads than Google advises", AD_GROUP_KEYWORDS + ("ads", "ads.ad_group"),
     lambda d: find_ad_counts(d, "A10")),
    ("A11", "Ad groups with more enabled ads than the limit", ("ads", "ads.ad_group"), lambda d: find_ad_counts(d, "A11")),
    ("A12", "Ads that do not fit the limits", ("ads",), find_line_doubts),
    ("A13", "Ads without a keyword in a headline", AD_GROUP_KEYWORDS + ("ads", "ads.ad_group"), find_missing_keyword),
    ("A14", "How much of the keyword file the search terms cover", ("terms", "terms.clicks", "keywords", "keywords.clicks"),
     find_coverage),
    ("A15", "Figures by the match type of the search term", ("terms", "terms.match"), find_by_match),
    ("A16", "Keywords with cost and no conversion", ("keywords", "keywords.clicks", "keywords.cost", "keywords.conversions"),
     lambda d: waste_finding(running(d["keywords"]), "running keyword", "running keywords in the file", keyword_name)),
    ("A17", "Keywords with a symbol or a length to check", ("keywords",),
     lambda d: find_keyword_symbols(running(d["keywords"]), lambda k: f"{keyword_name(k)} in {place_text(k['campaign'], k['ad_group'])}")),
    ("A18", "Search terms that a negative keyword should block", ("terms", "terms.clicks", "negatives"), find_blocked_terms))


def list_phrases(data: dict) -> list[dict]:
    """The phrases of a run without an account, each once: the lists first, then the Planner rows."""
    seen = {}
    for row in data["lists"] + data["planner"]:
        seen.setdefault(norm(row["text"]), row)
    return list(seen.values())


def find_list_buckets(data: dict) -> list[dict]:
    counts = Counter(r["bucket"] or "no intent word" for r in list_phrases(data))
    return [finding("The phrases by intent bucket: " + ", ".join(f"{b} {n:,}" for b, n in counts.most_common()) + ".",
                    "this tool's word lists", **counts)]


def find_list_groups(data: dict) -> list[dict]:
    groups = {}
    for row in data["lists"]:
        if row["group"]:
            groups.setdefault(key(row["group"]), []).append(row)
    return [finding(f"The list names the group {rows[0]['group']} with {many(len(rows), 'phrase')}.", "fact",
                    [r["text"] for r in rows], phrases=len(rows)) for rows in groups.values()]


LIST_FINDINGS = (
    ("L1", "Close variants", (), lambda d: [
        finding(f"{len(texts)} phrases are close variants of each other by their letters and may overlap.", VARIANT_BASIS, texts,
                phrases=len(texts)) for texts in variant_groups([r["text"] for r in list_phrases(d)])]),
    ("L2", "Phrases with a symbol or a length to check", (), lambda d: find_keyword_symbols(list_phrases(d), lambda r: r["text"])),
    ("L3", "Phrases by intent", (), find_list_buckets),
    ("L4", "Groups the list names", (), find_list_groups))


def look(data: dict) -> tuple[list[dict], list[str]]:
    """(the findings, a line for each one that could not be looked at)."""
    found, missing = [], []
    for code, title, needs, find in ACCOUNT_FINDINGS if data["mode"] == "account" else LIST_FINDINGS:
        lacking = [n for n in needs if not data["have"][n]]
        # A missing file explains its missing columns.
        lacking = [n for n in lacking if "." not in n or n.split(".")[0] not in lacking]
        if lacking:
            missing.append(f"{code}, {title[0].lower() + title[1:]}: needs {' and '.join(NEED_TEXT[n] for n in lacking)}.")
            continue
        for i, entry in enumerate(find(data), 1):
            found.append({"code": code, "number": f"{code}-{i}", "title": title, **entry})
    return found, missing


# ---------------------------------------------------------------------------
# A later run: what became of the last plan
# ---------------------------------------------------------------------------

def figures_line(rows: list[dict]) -> str:
    """The figures of some rows in one cell. Empty when no file gives any."""
    parts = [f"{field} {figure_text(field, total(rows, field)[0])}" for field in ("clicks", "cost", "conversions")
             if total(rows, field)[0] is not None]
    return ", ".join(parts)


def covered(account: list[dict], entry: dict) -> list[dict]:
    """The negatives of the account with the same text and match type that reach the place of this one."""
    same = [n for n in account if norm(n["text"]) == norm(entry["text"]) and n["match"] == entry["match"]]
    if entry["level"] == "account":
        return [n for n in same if n["level"] in ("account", "list")]
    if entry["level"] == "campaign":
        return [n for n in same if n["level"] != "ad group" and applies(n, entry["campaign"], "")]
    return [n for n in same if applies(n, entry["campaign"], entry["ad_group"])]


def compare_with_last(last: dict, data: dict) -> dict:
    """What the new files say about every item of the last plan."""
    rows, skipped, have = [], [], data["have"]

    def row(kind, item, entry, then, now, figures=""):
        rows.append({"kind": kind, "item": item, "campaign": entry.get("campaign", ""), "ad_group": entry.get("ad_group", ""),
                     "then": then, "now": now, "figures": figures})

    if have["keywords"]:
        known = {}
        for k in data["keywords"]:
            known.setdefault(norm(k["text"]), []).append(k)
        for p in last["keywords"]:
            same = known.get(norm(p["text"]), [])
            here = [k for k in same if (key(k["campaign"]), key(k["ad_group"])) == (key(p["campaign"]), key(p["ad_group"]))]
            planned = [k for k in here if k["match"] == p["match"]]
            state, hit = (("in the account as planned", planned) if planned else
                          ("in the account with another match type", here) if here else
                          ("in the account in another ad group", same) if same else ("not in the account", []))
            where = "" if planned or not hit else "found as " + named(
                f"{keyword_name(k)} in {place_text(k['campaign'], k['ad_group'])}" for k in hit)
            asleep = "paused in the account" if planned and all(map(halted, planned)) else ""
            row("keyword", as_typed(p["text"], p["match"]), p, "in the plan", state,
                "; ".join(filter(None, (where, asleep, figures_line(hit)))))
    else:
        skipped.append("The keywords of the last plan were not compared: that needs a keyword file.")
    if have["negatives"]:
        for p in last["negatives"]:
            row("negative", as_typed(p["text"], p["match"]), p, f"in the plan, {p['level']} level",
                "in the account" if covered(data["negatives"], p) else "not in the account")
        for p in last["removed"]:
            there = any(negative_identity(n) == negative_identity(p) for n in data["negatives"])
            row("removed negative", as_typed(p["text"], p["match"]), p, "to be taken out", "still there" if there else "gone")
    else:
        skipped.append("The negatives of the last plan were not compared: that needs a negative keywords file.")
    if have["ads"]:
        lines = {}
        for a in data["ads"]:
            lines.setdefault((key(a["campaign"]), key(a["ad_group"])), set()).update((x["kind"], key(x["text"])) for x in a["lines"])
        for p in last["lines"]:
            there = (p["kind"], key(p["text"])) in lines.get((key(p["campaign"]), key(p["ad_group"])), set())
            row("ad line", p["text"], p, f"{p['kind']} {p['number']} of ad {p['ad']}",
                "in the account" if there else "not in the account")
    else:
        skipped.append("The ad lines of the last plan were not compared: that needs an ads file.")
    if have["terms"]:
        compare_terms(last, data, row, skipped)
    else:
        skipped.append("The search terms were not compared: that needs a search terms file.")
    return {"made": last["made"], "rows": rows, "skipped": skipped}


def compare_terms(last: dict, data: dict, row, skipped: list[str]) -> None:
    """Terms that still bring clicks though the last plan would block them, and the totals then and now."""
    terms, held = data["terms"], {}
    phrases = Phrases(t["text"] for t in terms)
    for p in last["negatives"]:
        for i in phrases.blocked(p["text"], p["match"]):
            t = terms[i]
            campaigns = {key(p["campaign"]), key(p.get("from_campaign", ""))} - {""}
            groups = {key(p["ad_group"]), key(p.get("from_ad_group", ""))} - {""}
            inside = (p["level"] == "account" or (key(t["campaign"]) in campaigns
                                                  and (p["level"] == "campaign" or key(t["ad_group"]) in groups)))
            if t["clicks"] and inside:
                held.setdefault(i, []).append(as_typed(p["text"], p["match"]))
    for i, negatives in sorted(held.items()):
        row("blocked term", terms[i]["text"], terms[i], "blocked by " + ", ".join(negatives), "has clicks in the new file",
            figures_line([terms[i]]))
    before = last.get("terms_total")
    if not before:
        skipped.append("The totals of the search terms were not compared: the last run had no search terms file.")
        return
    now = terms_total(data)
    files = "then: " + (" / ".join(before["title_lines"]) or "no title lines") + ". now: " + (
        " / ".join(now["title_lines"]) or "no title lines")
    for field in ("terms", "clicks", "cost", "conversions"):
        row("total", f"search terms file, {field}", {}, figure_text(field, before[field]), figure_text(field, now[field]), files)
    if before["total_rows"] or now["total_rows"]:
        row("total", "total rows as written", {}, " / ".join(before["total_rows"]) or "none", " / ".join(now["total_rows"]) or "none",
            files)


def terms_total(data: dict) -> dict | None:
    files = [f for f in data["files"] if f["kind"] == "search-terms"]
    if not files:
        return None
    return {"terms": len(data["terms"]), **{f: total(data["terms"], f)[0] for f in ("clicks", "cost", "conversions")},
            "title_lines": files[0]["title_lines"], "total_rows": files[0]["total_rows"]}


def since_lines(since: dict) -> list[str]:
    counts = Counter((r["kind"], r["now"]) for r in since["rows"] if r["kind"] != "total")
    lines = [f"Compared with the plan of {since['made']}. Every row is in since-last.csv.", ""]
    lines += [f"- {kind}: {n:,} {now}" for (kind, now), n in counts.items()]
    still = [r for r in since["rows"] if r["kind"] == "blocked term"]
    if still:
        lines += ["- Terms that the last plan would block and that have clicks: "
                  + named(f"{r['item']} ({r['figures']})" for r in still)
                  + ". The tool cannot know when a negative went in. Look at the dates of the file."]
    lines += [f"- {r['item']}: {r['then']} then, {r['now']} now ({r['figures']})" for r in since["rows"] if r["kind"] == "total"]
    return lines + [f"- {s}" for s in since["skipped"]] + [""]


def carry_plan(last: dict, data: dict) -> dict:
    """The last plan for a new run: names and ids are looked up again in the new files, and what cannot be found says so."""
    plan = json.loads(json.dumps(last["plan"]))
    account = AccountPlaces(data)
    seen = known_phrases(data)
    earlier = f"the plan of {last['made']}"
    sources = {(key(k["campaign"]), key(k["ad_group"]), norm(k["text"]), k["match"]): k["seen_in"] for k in last["keywords"]}
    blocked = {negative_place(n): n["blocks_terms"] for n in last["negatives"]}

    def carry_negatives(entries, level, campaign="", ad_group=""):
        for n in entries:
            count = blocked.get(negative_place({"level": level, "campaign": campaign, "ad_group": ad_group, **n}))
            if not n.get("why") and count:
                n["why"] = f"Carried from {earlier}, where it blocked {many(count, 'search term')}."

    for c in plan["campaigns"]:
        c["from"] = account.campaign(c["campaign"]) or account.campaign(c.get("from", "")) or ""
        carry_negatives(c.get("negatives", []), "campaign", c["campaign"])
        for g in c["ad_groups"]:
            place = (account.ad_groups(g["ad_group"], c["from"]) or account.ad_groups(g.get("from", ""), c["from"]) or [None])[0]
            g["from"] = (place[1] if place and key(place[0]) == key(c["from"]) else place_text(*place)) if place else ""
            carry_negatives(g.get("negatives", []), "ad group", c["campaign"], g["ad_group"])
            for k in g["keywords"]:
                if norm(k["text"]) not in seen and not k.get("new"):
                    source = sources.get((key(c["campaign"]), key(g["ad_group"]), norm(k["text"]), k["match"])) or ["a file"]
                    k.update(new=True, why=f"Carried from {earlier}, where it was seen in: {', '.join(source)}.")
    carry_negatives(plan.get("account_negatives", []), "account")
    here = {negative_identity(n): n["id"] for n in data["negatives"]}
    plan["remove_negatives"] = [{"id": here[negative_identity(n)], "why": n["why"]} for n in last["removed"]
                                if negative_identity(n) in here]
    plan["run"] = {"fingerprint": data["fingerprint"], "made": data["made"], "mode": data["mode"], "reviewed": False}
    return plan


def negative_place(n: dict) -> tuple:
    return n["level"], key(n["campaign"]), key(n["ad_group"]), norm(n["text"]), n["match"]


# ---------------------------------------------------------------------------
# Step 1: the command
# ---------------------------------------------------------------------------

def template(data: dict) -> dict:
    line = {"text": "", "pin": None}
    return {
        "run": {"fingerprint": data["fingerprint"], "made": data["made"], "mode": data["mode"]}, "goal": "", "market": "",
        "campaigns": [{
            "campaign": "", "from": "", "why_separate": "", "note": "", "negatives": [],
            "ad_groups": [{"ad_group": "", "from": "", "theme": "", "final_url": "", "keep_account_ads": False,
                           "keywords": [{"text": "", "match": ""}], "negatives": [],
                           "ads": [{"final_url": "", "path1": "", "path2": "", "headlines": [dict(line) for _ in range(3)],
                                    "descriptions": [dict(line) for _ in range(2)]}]}]}],
        "account_negatives": [], "remove_negatives": [], "ask": [], "notes": ""}


def fingerprint_of(data: dict, last: dict | None) -> str:
    """The same for the same tables. Saved pages, claims and the date do not count, so they can be added later."""
    kept = {kind: data[kind] for kind in ("keywords", "removed_keywords", "terms", "negatives", "ads", "planner", "lists")}
    text = json.dumps([kept, last and last["fingerprint"]], sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def gather(args) -> dict:
    """Everything the files hold."""
    files, notes = [], []
    keywords, negatives, ads, places, minus_files = [], [], [], set(), []

    def add(known, new, identity, what, about):
        joined = merge_in(known, new, identity) if known else known.extend(new) or 0
        if joined:
            notes.append(f"{about['file']}: {many(joined, what)} stood in another file already and were counted once.")

    terms, about = read_terms(args.search_terms) if args.search_terms else ([], None)
    files += [about] if about else []
    if args.keywords:
        found, among, about = read_keywords(args.keywords)
        files.append(about)
        keywords += found
        minus_files.append((among, about))
    if args.negatives:
        found, about = read_negatives(args.negatives)
        files.append(about)
        minus_files.append((found, about))
    if args.ads:
        found, about = read_ads(args.ads)
        files.append(about)
        ads += found
    if args.editor:
        more, minus, shown, places, about = read_editor(args.editor)
        files.append(about)
        add(keywords, more, keyword_identity, "keyword", about)
        minus_files.append((minus, about))
        add(ads, shown, ad_identity, "ad", about)
    there = [k for k in keywords if halted(k) != "removed"]
    places |= {(row["campaign"], row["ad_group"]) for row in there + ads + terms + [n for f, _ in minus_files for n in f]}
    for found, about in minus_files:
        place_negatives(found, places)
        add(negatives, found, negative_identity, "negative", about)
    planner, about = read_planner(args.planner) if args.planner else ([], None)
    files += [about] if about else []
    lists = []
    for value in args.list:
        found, about = read_list(value)
        files.append(about)
        lists += found
    for rows, letter, width in ((keywords, "k", 4), (terms, "t", 4), (negatives, "n", 4), (ads, "a", 3), (planner, "p", 4),
                                (lists, "l", 4)):
        number_ids(rows, letter, width)
    pages = [read_page(value) for value in args.page]
    claims = [{"file": os.path.basename(path), "text": read_words(path)} for path in args.claims]
    account = any((args.search_terms, args.keywords, args.negatives, args.ads, args.editor))
    brand = [b for b in map(collapse, args.brand) if words_of(b)]
    return {"mode": "account" if account else "list", "files": files, "notes": notes, "brand": brand,
            "brand_words": [words_of(b) for b in brand], "keywords": there,
            "removed_keywords": [k for k in keywords if halted(k) == "removed"], "terms": terms, "negatives": negatives, "ads": ads,
            "planner": planner, "lists": lists, "pages": pages, "claims": claims}


def planner_by_text(data: dict) -> dict[str, dict]:
    rows = {}
    for p in data["planner"]:
        rows.setdefault(norm(p["text"]), p)
    return rows


def check_folder(args) -> None:
    if os.path.exists(args.out) and not os.path.isdir(args.out):
        raise InputProblem(f"{args.out} is a file, not a folder.")
    if os.path.isdir(args.out) and os.listdir(args.out) and not args.force:
        raise InputProblem(f"{args.out} is not empty. Choose another folder, or pass --force to replace an earlier run in it.")
    if not any((args.search_terms, args.keywords, args.editor, args.planner, args.list)):
        raise InputProblem("No source of keywords. Give at least one of --search-terms, --keywords, --editor, --planner, --list.")
    if args.previous and os.path.abspath(args.previous) == os.path.abspath(args.out):
        raise InputProblem("--previous names the folder of this run. Choose a new folder for --out.")


def keep_filled_plan(folder: str, fingerprint: str) -> tuple[bool, str]:
    """(whether 03_plan.json stays as it is, a note). A plan for other files is moved aside and never overwritten."""
    path = os.path.join(folder, PLAN_FILE)
    if not os.path.exists(path):
        return False, ""
    try:
        run = load_json(path, "").get("run")
        if isinstance(run, dict) and run.get("fingerprint") == fingerprint:
            return True, f"{PLAN_FILE} was kept as it is: the tables are the same as before."
    except (InputProblem, AttributeError):
        pass
    n = 1
    while os.path.exists(os.path.join(folder, f"03_plan.earlier-{n}.json")):
        n += 1
    os.rename(path, os.path.join(folder, f"03_plan.earlier-{n}.json"))
    return False, f"The plan that was in the folder is now 03_plan.earlier-{n}.json."


def cmd_read(args) -> int:
    today = day(args.today, date.today())
    check_folder(args)
    last = None
    if args.previous:
        last = load_step(args.previous, FINAL_FILE, "--previous needs the folder of a run that was finalized.")
    data = {"tool": TOOL, "made": today.isoformat(), "fingerprint": "", **gather(args)}
    data["fingerprint"] = fingerprint_of(data, last)
    data["have"] = what_is_there(data, data["files"])
    for kind in ("keywords", "removed_keywords", "terms", "planner", "lists"):
        mark_phrases(data[kind], data["brand_words"])
    data["rate"], data["keyword_rate"] = rate_of(data["terms"]), rate_of(running(data["keywords"]))
    figures = planner_by_text(data)
    every_keyword = sorted(data["keywords"] + data["removed_keywords"], key=lambda k: k["id"])
    for k in every_keyword:
        k.update(ratios(k))
        k["waste"] = "" if halted(k) else judge_waste(k, data["keyword_rate"])[0]
    mark_terms(data)
    data["words"] = count_words(data)
    data["groups"] = describe_groups(data)
    data["findings"], data["not_looked_at"] = look(data)
    data["since_last"] = compare_with_last(last, data) if last else None

    os.makedirs(args.out, exist_ok=True)
    keep, note = keep_filled_plan(args.out, data["fingerprint"])
    for name in FINALIZE_FILES + ("since-last.csv",):       # files of an earlier plan would contradict the new reading
        if os.path.exists(os.path.join(args.out, name)):
            os.remove(os.path.join(args.out, name))
    paths = {n: os.path.join(args.out, n) for n in (READ_FILE, FOUND_FILE, "search-terms.csv", "words.csv", "account-keywords.csv",
                                                    "account-ads.csv", "account-findings.csv", PLAN_FILE)}
    save_json(paths[READ_FILE], data)
    save_text(paths[FOUND_FILE], found_markdown(data))
    save_csv(paths["search-terms.csv"], ({**t, "search_term": t["text"]} for t in data["terms"]), TERM_COLUMNS)
    save_csv(paths["words.csv"], data["words"], WORD_COLUMNS)
    save_csv(paths["account-keywords.csv"], ({**planner_figures(figures.get(norm(k["text"]))), **k, "keyword": k["text"]}
                                             for k in every_keyword), KEYWORD_COLUMNS)
    save_csv(paths["account-ads.csv"], ({**a, **x, "counted": counted(x["text"]), "limit": LINE_LIMITS[x["kind"]],
                                         "over": counted(x["text"]) > LINE_LIMITS[x["kind"]]}
                                        for a in data["ads"] for x in a["lines"]), AD_COLUMNS)
    save_csv(paths["account-findings.csv"], data["findings"], FINDING_COLUMNS)
    if not keep:
        save_json(paths[PLAN_FILE], carry_plan(last, data) if last else template(data))
    if last:
        paths["since-last.csv"] = os.path.join(args.out, "since-last.csv")
        save_csv(paths["since-last.csv"], data["since_last"]["rows"], SINCE_COLUMNS)

    print(f"Mode: {data['mode']}.")
    for f in data["files"]:
        print(file_line(f))
    counts = Counter(f["code"] for f in data["findings"])
    print("Findings: " + (", ".join(f"{code} {n}" for code, n in counts.items()) or "none") + ".")
    if note:
        print(note)
    print("Saved: " + ", ".join(paths.values()))
    return 0


# ---------------------------------------------------------------------------
# 02_found.md
# ---------------------------------------------------------------------------

def lost_text(count: int, named_ones: list[dict] | None) -> str:
    """Where the rows or cells stand that could not be used."""
    if not named_ones:
        return ""
    text = "; ".join(f'row {c["row"]}, column "{c["column"]}": ' + (f'"{c["text"]}"' if c["text"] else "empty") for c in named_ones)
    return (f" The first {len(named_ones)}: {text}." if count > len(named_ones) else f" {text[0].upper()}{text[1:]}.")


def file_line(f: dict) -> str:
    text = f"{f['file']} ({f['kind']}): {f['rows_used']:,} of {many(f['rows'], 'row')} used."
    if f["rows_not_usable"]:
        text += f" Rows not usable: {f['rows_not_usable']:,}." + lost_text(f["rows_not_usable"], f.get("lost_rows"))
    if f["cells_not_read"]:
        text += (f" Cells that could not be read: {f['cells_not_read']:,}. They are unknown, not zero."
                 + lost_text(f["cells_not_read"], f.get("lost_cells")))
    if f["columns"]:
        text += " Read " + ", ".join(f["columns"]) + "."
    if f["not_used"]:
        text += " Columns not used: " + ", ".join(f'"{h}"' for h in f["not_used"]) + "."
    return text + (f" {f['note']}" if f["note"] else "")


def what_is_missing(data: dict) -> list[str]:
    """What a missing file or column means for the reader."""
    have, lines = data["have"], []
    if data["mode"] == "list":
        lines.append("No account export was given. The plan has structure, match types, negatives by reasoning and ads, and no "
                     "figure from an account.")
    else:
        if not have["terms"]:
            lines.append("No search terms file: nothing can be said about wasted cost, and every negative needs a `why`.")
        elif not have["terms.conversions"]:
            lines.append("No conversions in the search terms file: no term is judged as waste.")
        if have["terms"] and not have["terms.keyword"]:
            lines.append("No Keyword column in the search terms file, so the keyword that caught a term is not known. Google does "
                         "not show it by default. It is turned on in the report under the columns icon, Attributes, Keyword.")
        if not have["keywords"]:
            lines.append("No keyword file: the plan cannot be compared with the keywords of the account.")
        if not have["negatives"]:
            lines.append("No negative keywords file: overlaps between negatives and keywords were not looked at.")
        if not have["ads"]:
            lines.append("No ads file: the ads of the account were not looked at.")
    if not have["planner"]:
        lines.append("No Keyword Planner file: there is no search volume and no bid range.")
    if not data["pages"] and not data["claims"]:
        lines.append("No saved page and no claims file: `finalize` refuses every figure in an ad line.")
    return lines


def read_first(data: dict) -> list[str]:
    lines = ["## Read this first", "", f"- Mode: {data['mode']}."]
    lines += [f"- {file_line(f)}" for f in data["files"]] + [f"- {n}" for n in data["notes"]]
    lines += [f"- Saved page for {p['url']}: {p['file']}, {many(len(p['text'].split()), 'word')}." for p in data["pages"]]
    lines += [f"- Claims file: {c['file']}, {many(len(c['text'].split()), 'word')}." for c in data["claims"]]
    lines += [f"- {line}" for line in what_is_missing(data)]
    if data["mode"] == "account":
        lines.append("- Dates: the search terms report and the keyword table have to cover the same dates, and the tool cannot check "
                     "that. The negatives and ads tables are the account as it stands and may show no date. A Keyword Planner download "
                     "covers its own months. When a file states no date, ask the user which dates it covers.")
    masked = sum(t["masked"] for t in data["terms"])
    if masked:
        lines.append(f"- {many(masked, 'search term')} held an email address or a long number, which was masked. A masked term cannot "
                     "become a keyword or a negative. Names cannot be found by the script.")
    if data["removed_keywords"]:
        lines.append(f"- {many(len(data['removed_keywords']), 'removed keyword')} left out. Removed keywords stand in "
                     "account-keywords.csv with their status and are used nowhere else.")
    paused = len(data["keywords"]) - len(running(data["keywords"]))
    if paused:
        lines.append(f"- {many(paused, 'paused keyword')}. They count as keywords of the account, but the findings A4 to A9, A13, "
                     "A16 and A17 and the theme and intent of an ad group look only at keywords that run.")
    listed = [n for n in data["negatives"] if n["level"] == "list"]
    if listed:
        lines.append(f"- {many(len(listed), 'negative')} from a negative keyword list. The file does not say which campaigns a "
                     "list is applied to, so the tool treats them as applying to every campaign. No page that was read names the "
                     "columns of that table.")
    lost = [n["id"] for n in data["negatives"] if n["level"] == "campaign" and not n["campaign"]
            or n["level"] == "ad group" and not n["ad_group"]]
    apart = [n for n in data["negatives"] if n["level"] == "ad group" and n["ad_group"] and not n["campaign"]]
    several = [n for n in apart if n["in_campaigns"]]
    if several:
        lines.append(f"- {many(len(several), 'ad group negative')} whose file names no campaign, and several campaigns have an ad group "
                     "of that name. Each is held against all of these ad groups: "
                     + named(f"{n['id']} {as_typed(n['text'], n['match'])} in "
                             + " and ".join(place_text(c, n["ad_group"]) for c in n["in_campaigns"]) for n in several) + ".")
    groups = {key(row["ad_group"]) for kind in ("keywords", "ads", "terms") for row in data[kind]}
    unknown = [n for n in apart if not n["in_campaigns"] and key(n["ad_group"]) not in groups]
    if unknown:
        lines.append(f"- {many(len(unknown), 'ad group negative')} whose ad group no other file names, so nothing was held against "
                     "them: " + named(f"{n['id']} {as_typed(n['text'], n['match'])} in {n['ad_group']}" for n in unknown) + ".")
    if lost:
        lines.append(f"- {many(len(lost), 'negative')} with a level but no place, so nothing was held against them: "
                     f"{named(lost)}.")
    for kind, rows in (("search terms", data["terms"]), ("keyword", data["keywords"])):
        currencies = sorted({r["currency"] for r in rows if r["currency"]})
        if len(currencies) > 1:
            lines.append(f"- The {kind} file holds several currencies ({', '.join(currencies)}). Costs are added as if they were one, "
                         "so no sum of cost can be used.")
    if data["terms"]:
        lines.append("- The search terms report leaves out searches that few people made, so it is not every search.")
    stood = [(f["file"], what, line) for f in data["files"] for what, field in (("above the table", "title_lines"),
                                                                                ("total row", "total_rows")) for line in f[field]]
    if stood:
        lines += ["", "Lines above the tables and total rows, as written. The tool does not interpret them. Look for the "
                  "dates here.", ""]
        lines += [f"- {name}, {what}: {md(line)}" for name, what, line in stood]
    return lines + [""]


def rate_lines(rate: dict, what: str) -> list[str]:
    if rate["rate"] is None:
        return [f"- {what}: no rate, because {rate['why']}. Rows with cost and no conversion are marked `not judged`."]
    return [f"- {what}: {some(rate['conversions'], 'conversion')} from {some(rate['clicks'], 'click')}, a rate of "
            f"{100 * rate['rate']:.2f}% (arithmetic). At this rate it takes {many(rate['clicks_needed'], 'click')} without a "
            f"conversion before chance is an unlikely reason (below {CHANCE_LINE:.0%})."]


def group_lines(data: dict) -> list[str]:
    lines = ["## The account as it stands", ""]
    if any(g["off_theme_share"] is not None for g in data["groups"]):
        lines += ["Theme words are the words that at least half of the running keywords of an ad group share. \"Share of the cost on terms "
                  "that hold no theme word\" is the part of the ad group's search term cost that went to searches with none of these "
                  "words. When it is high, read those searches: they may belong in another ad group, or be waste. It is a measure of "
                  "this tool.", ""]
    for campaign in dict.fromkeys(key(g["campaign"]) for g in data["groups"]):
        groups = [g for g in data["groups"] if key(g["campaign"]) == campaign]
        lines += [f"### {groups[0]['campaign'] or 'No campaign named'}", ""]
        own = [in_ticks(as_typed(n["text"], n["match"])) for n in data["negatives"]
               if n["level"] == "campaign" and key(n["campaign"]) == campaign]
        if own:
            lines += [f"Campaign negatives: {named(own, SHOWN)}", ""]
        for g in groups:
            lines += [f"**{g['ad_group']}**", ""]
            if g["keywords"] or g["paused"]:
                parts = ", ".join(f"{n} {m}" for m, n in g["by_match"].items() if n)
                if data["brand"] and parts:
                    parts += f"; {g['brand']} with a brand word, {g['not_brand']} without"
                line = f"- Keywords that run: {g['keywords']}" + (f" ({parts})" if parts else "") + f", paused: {g['paused']}"
                known = [f"{f} {figure_text(f, v['sum'])} (from {many(v['rows'], 'row')})" for f, v in g["figures"].items() if v["rows"]]
                lines.append(line + "." + (f" Added up{', paused ones included' if g['paused'] else ''}: "
                                                 f"{', '.join(known)}." if known else ""))
            if g["keywords"]:
                lines.append(f"- Theme words: {', '.join(g['theme']) or 'none'}." + (
                    f" Keywords that hold none of them: {named(g['outside'])}." if g["theme"] and g["outside"] else ""))
                lines.append("- Intent of its keywords: " + ", ".join(f"{b} {n}" for b, n in g["buckets"].items()) + ".")
            if g["negatives"]:
                lines.append(f"- Negatives: {named(map(in_ticks, g['negatives']), SHOWN)}")
            if data["have"]["ads"]:
                lines.append(f"- Responsive search ads: {g['ads']}, enabled {g['enabled_ads']}. Final URLs: "
                             f"{named(g['final_urls']) or 'none in the file'}")
            if g["terms"]:
                line = f"- Search terms: {g['terms']:,}, cost {money(g['terms_cost'], g['currency'])}"
                if g["terms_cost_by_bucket"]:
                    line += " (" + ", ".join(f"{b} {money(c)}" for b, c in g["terms_cost_by_bucket"].items()) + ")"
                if g["off_theme_share"] is not None:
                    line += f". Share of the cost on terms that hold no theme word: {percent(g['off_theme_share'])}"
                lines.append(line + ".")
            lines.append("")
    wide = [f"{in_ticks(as_typed(n['text'], n['match']))} ({n['level']}{' ' + n['list'] if n['list'] else ''})"
            for n in data["negatives"] if n["level"] in ("account", "list")]
    if wide:
        lines += [f"Negatives of the account and of lists: {named(wide, SHOWN)}", ""]
    if data["negatives"]:
        lines += ["Ids of the negatives, for `remove_negatives`:", ""] + md_table(
            ["Id", "Negative", "Level", "Place"], [[n["id"], in_ticks(as_typed(n["text"], n["match"])), n["level"],
                                                    place_text(n["campaign"], n["ad_group"]) if n["campaign"] or n["ad_group"]
                                                    else n["list"]] for n in data["negatives"]], SHOWN, READ_FILE)
    return lines


def planner_rows(data: dict) -> list[list]:
    figures, rows = planner_by_text(data), {}
    for row in data["keywords"] + data["lists"] + (data["planner"] if data["mode"] == "list" else []):
        p = figures.get(norm(row["text"]))
        if p:
            rows.setdefault(norm(row["text"]), [row["text"], searches_text(p), money(p["bid_low"], unknown=""),
                                                money(p["bid_high"], unknown=""), p["currency"], p["competition"]])
    return list(rows.values())


def searches_text(p: dict) -> str:
    low, high = p["searches_low"], p["searches_high"]
    return "" if low is None else number_text(low) if low == high else f"{number_text(low)} to {number_text(high)}"


PLANNER_NOTE = ("The monthly figure covers a keyword and its close variants and is rounded, so two keywords can carry one and the "
                "same figure. Never add these figures. The low and the high bid are approximations of the 20th and the 80th percentile of "
                "what advertisers paid for a place at the top of the page in the last 30 days.")

HOW_TO_FILL = """## How to fill 03_plan.json

The script checks this file and writes none of its content. Fill in every field that is empty in the template, and add campaigns, ad groups, keywords, negatives and ads as copies of the forms below.

- `from`: the name of the campaign or ad group of the account that this one continues. Empty for a new one. When two campaigns hold an ad group of that name, write `Campaign > Ad group`.
- `why_separate`: needed on every campaign when there are two or more.
- `theme`: one line that says what all keywords of the ad group are about.
- A keyword: `{"text": "electric bike", "match": "phrase"}`. No quotes and no brackets in the text. `match` is `broad`, `phrase` or `exact`. A keyword that stands in no file also needs `"new": true` and a `why`.
- A negative: `{"text": "hire", "match": "broad", "why": ""}`, in `negatives` of an ad group or a campaign, or in `account_negatives`. `why` is needed when it blocks no search term of the file.
- `remove_negatives`: `{"id": "n0007", "why": "it blocks a keyword of the plan"}`. Taking out a negative of a list changes every campaign the list is applied to.
- An ad: 3 to 15 headlines and 2 to 4 descriptions, each `{"text": "", "pin": null}`. `pin` is 1, 2 or 3 for a headline and 1 or 2 for a description. Only headline 1, headline 2 and description 1 put a text into every ad. Google says that a text pinned to headline 3 or description 2 is "not guaranteed to show in every ad". `final_url` may stay empty when the ad group has one.
- `keep_account_ads`: `true` copies the enabled ads of the ad group named in `from`.
- `ask`: open questions for the user, as a list of sentences. `goal`, `market`, `note` and `notes` are printed in the plan.
- With `--previous`: read the carried plan, change it, and set `reviewed` under `run` to `true`.
"""


def found_markdown(data: dict) -> str:
    lines = [f"# What the files say, {data['made']}", ""] + read_first(data)
    have = data["have"]
    if have["terms.conversions"] or have["keywords.conversions"]:
        lines += ["## The rate behind strong and weak", ""]
        lines += rate_lines(data["rate"], "Search terms") if have["terms.conversions"] else []
        lines += rate_lines(data["keyword_rate"], "Keywords that run") if have["keywords.conversions"] else []
        lines += ["- The line and the arithmetic are this tool's choice. It assumes that every click has the same chance. \"No "
                  "conversion\" is not \"worthless\": a weak term has too few clicks to say.", ""]
    if data["since_last"]:
        lines += ["## Since the last plan", ""] + since_lines(data["since_last"])
    lines += ["## Findings", ""]
    for code in dict.fromkeys(f["code"] for f in data["findings"]):
        group = [f for f in data["findings"] if f["code"] == code]
        lines += [f"### {code}: {group[0]['title']}", ""]
        for f in group[:SHOWN]:
            lines.append(f"- **{f['number']}** {md(f['sentence'])} Basis: {f['basis']}.")
            if f["items"]:
                lines.append(f"  - {md(named(f['items']))}")
        lines += [f"- {len(group) - SHOWN:,} more are in account-findings.csv."] if len(group) > SHOWN else []
        lines.append("")
    if not data["findings"]:
        lines += ["None.", ""]
    if data["groups"]:
        lines += group_lines(data)
    lines += term_tables(data)
    if data["planner"]:
        rows = planner_rows(data)
        lines += ["## Keyword Planner figures", "", PLANNER_NOTE, ""] + (
            md_table(["Keyword", "Monthly searches", "Bid low", "Bid high", "Currency", "Competition"], rows, SHOWN, READ_FILE)
            if rows else ["No keyword of the files is identical to a row of the Planner file.", ""])
    if data["lists"]:
        lines += ["## The lists", ""] + md_table(
            ["Id", "Phrase", "List", "Group", "Page", "Intent"],
            [[r["id"], r["text"], r["list"], r["group"], r["page"], r["bucket"]] for r in data["lists"]], SHOWN, READ_FILE)
    if data["not_looked_at"]:
        lines += ["## What could not be looked at", ""] + [f"- {line}" for line in data["not_looked_at"]] + [""]
    return "\n".join(lines) + "\n" + HOW_TO_FILL


def term_tables(data: dict) -> list[str]:
    def row(t, last):
        return [t["text"], number_text(t["clicks"], ""), money(t["cost"], unknown=""), number_text(t["conversions"], ""), t["bucket"], t["keyword"],
                place_text(t["campaign"], t["ad_group"]), last]

    headers, lines = ["Search term", "Clicks", "Cost", "Conversions", "Intent", "Keyword", "Place"], []
    waste = sorted((t for t in data["terms"] if t["waste"]), key=lambda t: -t["cost"])
    if waste:
        lines += ["## Search terms with cost and no conversion", "",
                  "The level rests on the column `chance_of_zero` in search-terms.csv: the chance that a term with this many clicks shows "
                  f"no conversion, if it converted at the rate of the whole file. Below {CHANCE_LINE:.0%} the level is `strong`, else `weak`.", ""]
        lines += md_table(headers + ["Level"], [row(t, t["waste"]) for t in waste], SHOWN, "search-terms.csv")
    own = sorted((t for t in data["terms"] if t["own_keyword"]), key=lambda t: -t["conversions"])
    if own:
        lines += ["## Search terms that converted and are no keyword", ""]
        lines += md_table(headers + ["Conversions count as"], [row(t, t["own_keyword"]) for t in own], SHOWN, "search-terms.csv")
    if data["words"]:
        candidates = [w for w in data["words"] if w["candidate"]] or data["words"]
        lines += ["## Words in the search terms", "",
                  "Whether a word is safe as a negative is your judgment. Read `note` and the terms that hold it first.", ""]
        lines += md_table(["Word", "Terms", "Clicks", "Cost", "Conversions", "In keywords", "Brand", "Candidate", "Note"],
                          [[w["word"], w["terms"], number_text(w["clicks"], ""), money(w["cost"], unknown=""),
                            number_text(w["conversions"], ""), number_text(w["in_keywords"], ""), "yes" if w["brand"] else "",
                            w["candidate"], w["note"]] for w in candidates], SHOWN, "words.csv")
    return lines


# ---------------------------------------------------------------------------
# Step 2: the form of the plan
# ---------------------------------------------------------------------------

TYPE_WORDS = {str: "text", bool: "true or false", list: "a list", dict: "an object"}
FORMS = {
    "plan": {"run": dict, "goal": str, "market": str, "campaigns": list, "account_negatives": list, "remove_negatives": list,
             "ask": list, "notes": str},
    "run": {"fingerprint": str, "made": str, "mode": str, "reviewed": bool},
    "campaign": {"campaign": str, "from": str, "why_separate": str, "note": str, "negatives": list, "ad_groups": list},
    "ad group": {"ad_group": str, "from": str, "theme": str, "final_url": str, "keep_account_ads": bool, "keywords": list,
                 "negatives": list, "ads": list},
    "keyword": {"text": str, "match": str, "new": bool, "why": str},
    "negative": {"text": str, "match": str, "why": str},
    "removal": {"id": str, "why": str},
    "ad": {"final_url": str, "path1": str, "path2": str, "headlines": list, "descriptions": list},
    "line": {"text": str, "pin": int}}


def take_form(value, form: str, where: str, problems: list[str]) -> dict:
    """An object with every field of its form. An unknown field or a wrong type is a problem, and the field is then empty."""
    fields = FORMS[form]
    result = {f: None if t is int else t() for f, t in fields.items()}
    if not isinstance(value, dict):
        problems.append(f"{where}: must be an object with the fields {', '.join(fields)}.")
        return result
    for field, given in value.items():
        wanted = fields.get(field)
        if wanted is None:
            problems.append(f"{where}: the field {field} is not known. The fields are {', '.join(fields)}.")
        elif wanted is int:
            if given is not None and (not isinstance(given, int) or isinstance(given, bool)):
                problems.append(f"{where}: {field} must be a whole number or null.")
            else:
                result[field] = given
        elif not isinstance(given, wanted):
            problems.append(f"{where}: {field} must be {TYPE_WORDS[wanted]}.")
        else:
            result[field] = given.strip() if wanted is str else given
    return result


def take_plan(raw, problems: list[str]) -> dict:
    """The whole plan in its form."""
    plan = take_form(raw, "plan", "The plan", problems)
    plan["run"] = take_form(plan["run"], "run", "run", problems)

    def negatives(entries, where):
        return [take_form(n, "negative", f"{where}, negative {i}", problems) for i, n in enumerate(entries, 1)]

    campaigns = []
    for i, entry in enumerate(plan["campaigns"], 1):
        given = entry.get("campaign") if isinstance(entry, dict) else None
        where = f'campaign "{given}"' if isinstance(given, str) and given.strip() else f"campaign {i}"
        c = take_form(entry, "campaign", where, problems)
        c["where"], c["negatives"], groups = where, negatives(c["negatives"], where), []
        for j, entry_g in enumerate(c["ad_groups"], 1):
            given = entry_g.get("ad_group") if isinstance(entry_g, dict) else None
            inside = f'{where}, ad group "{given}"' if isinstance(given, str) and given.strip() else f"{where}, ad group {j}"
            g = take_form(entry_g, "ad group", inside, problems)
            g["where"], g["negatives"] = inside, negatives(g["negatives"], inside)
            g["keywords"] = [take_form(k, "keyword", f"{inside}, keyword {n}", problems) for n, k in enumerate(g["keywords"], 1)]
            ads = []
            for n, entry_a in enumerate(g["ads"], 1):
                a = take_form(entry_a, "ad", f"{inside}, ad {n}", problems)
                for kind in ("headline", "description"):
                    a[kind + "s"] = [take_form(x, "line", f"{inside}, ad {n}, {kind} {m}", problems)
                                     for m, x in enumerate(a[kind + "s"], 1)]
                ads.append(a)
            g["ads"] = ads
            groups.append(g)
        c["ad_groups"] = groups
        campaigns.append(c)
    plan["campaigns"] = campaigns
    plan["account_negatives"] = negatives(plan["account_negatives"], "account level")
    plan["remove_negatives"] = [take_form(r, "removal", f"remove_negatives {i}", problems)
                                for i, r in enumerate(plan["remove_negatives"], 1)]
    if not all(isinstance(q, str) for q in plan["ask"]):
        problems.append("ask: must be a list of sentences.")
        plan["ask"] = [q for q in plan["ask"] if isinstance(q, str)]
    return plan


# ---------------------------------------------------------------------------
# Step 2: the checks
# ---------------------------------------------------------------------------

class AccountPlaces:
    """The campaigns and ad groups that the account files name."""

    def __init__(self, data: dict):
        self.campaigns, self.places = {}, {}
        for row in data["keywords"] + data["ads"] + data["negatives"] + data["terms"]:
            if row.get("in_campaigns"):         # the ad groups it may belong to stand in other rows
                continue
            if row["campaign"]:
                self.campaigns.setdefault(key(row["campaign"]), row["campaign"])
            if row["ad_group"]:
                self.places.setdefault((key(row["campaign"]), key(row["ad_group"])), (row["campaign"], row["ad_group"]))

    def campaign(self, name: str) -> str | None:
        return self.campaigns.get(key(name))

    def ad_groups(self, name: str, campaign: str = "") -> list[tuple[str, str]]:
        """The ad groups meant by a name: in the campaign given, else wherever the name stands."""
        if not key(name):
            return []
        inside = self.places.get((key(campaign), key(name)))
        if inside:
            return [inside]
        return [p for p in self.places.values() if key(p[1]) == key(name) or key(place_text(*p)) == key(name)]


def known_phrases(data: dict) -> dict[str, list[str]]:
    """{the compared form of a phrase: the kinds of file it stands in}."""
    seen = {}
    for name, rows in (("account", data["keywords"]), ("search term", data["terms"]), ("planner", data["planner"]),
                       ("list", data["lists"])):
        for row in rows:
            places = seen.setdefault(norm(row["text"]), [])
            if name not in places:
                places.append(name)
    return seen


def text_problems(text: str, match: str, invalid: str, what: str) -> list[str]:
    """What is wrong with the text and match type of a keyword or a negative."""
    problems = []
    if match not in MATCHES:
        problems.append(f"match is {match or 'empty'!r}. Write broad, phrase or exact.")
    if not text:
        return problems + ["the text is empty. Fill it in or take the entry out."]
    if MASKED_RE.search(text):
        return problems + ["the text holds a masked part. A masked search term cannot be used."]
    if take_syntax(text)[1]:
        return problems + ["the text still holds match syntax. Take the quotes or brackets off and set match."]
    if text[0] in "+-":
        problems.append(f"the text begins with {text[0]}. Take the sign off.")
    symbols = wrong_symbols(text, invalid, what)
    if symbols:
        problems += [f"the text {said}. Take it out." for said in symbols]
    elif not words_of(text):
        problems.append("the text holds no word.")
    return problems


class Checker:
    """Looks at the whole plan and collects every problem."""

    def __init__(self, data: dict, plan: dict, problems: list[str]):
        self.data, self.plan, self.problems = data, plan, problems
        self.account, self.seen = AccountPlaces(data), known_phrases(data)
        self.terms = Phrases(t["text"] for t in data["terms"])
        self.pages, self.known_urls = {}, set()
        for p in data["pages"]:
            self.pages.setdefault(address_key(p["url"]), []).append(p)
        for url in [a["final_url"] for a in data["ads"]] + [k["final_url"] for k in data["keywords"]] + [
                r["page"] for r in data["lists"]] + [p["url"] for p in data["pages"]]:
            if url:
                self.known_urls.add(address_key(url))
        self.numbers = {id(source): {value for _, value in numbers_in(source["text"])} for source in data["pages"] + data["claims"]}
        self.negatives = []         # every negative of the plan with its place, filled by check_negatives

    def add(self, where: str, text: str) -> None:
        self.problems.append(f"{where}: {text}")

    def check(self) -> None:
        run = self.plan["run"]
        if run["fingerprint"] != self.data["fingerprint"]:
            self.add("run", f"the fingerprint is {run['fingerprint'] or 'empty'}, and this run's is {self.data['fingerprint']}. The plan "
                     "was made for other files. Fill in the 03_plan.json that the last `read` wrote.")
        if self.data["since_last"] and not run["reviewed"]:
            self.add("run", "reviewed is not true. Go through the plan carried over from the last run, then set it to true.")
        self.check_structure()
        for c in self.plan["campaigns"]:
            for g in c["ad_groups"]:
                self.check_keywords(c, g)
                self.check_ads(g)
        self.check_repeats()
        self.check_negatives()
        self.check_account_negatives()

    def check_structure(self) -> None:
        campaigns = self.plan["campaigns"]
        if not campaigns:
            self.problems.append("The plan has no campaign.")
        names = Counter(key(c["campaign"]) for c in campaigns if c["campaign"])
        for name, n in names.items():
            if n > 1:
                self.problems.append(f'{n} campaigns are called "{name}". Give each its own name. Case does not count.')
        for c in campaigns:
            if not c["campaign"]:
                self.add(c["where"], "has no name.")
            if len(campaigns) > 1 and not c["why_separate"]:
                self.add(c["where"], "why_separate is empty. With two or more campaigns, say why this one stands apart, such as "
                                     "another budget or location.")
            c["from_campaign"] = self.resolve_campaign(c)
            if not c["ad_groups"]:
                self.add(c["where"], "has no ad group.")
            groups = Counter(key(g["ad_group"]) for g in c["ad_groups"] if g["ad_group"])
            for name, n in groups.items():
                if n > 1:
                    self.add(c["where"], f'{n} ad groups are called "{name}". Give each its own name. Case does not count.')
            for g in c["ad_groups"]:
                if not g["ad_group"]:
                    self.add(g["where"], "has no name.")
                if not g["theme"]:
                    self.add(g["where"], "theme is empty. Say in one line what its keywords are about.")
                if not g["keywords"]:
                    self.add(g["where"], "has no keyword.")
                if g["final_url"] and not is_address(g["final_url"]):
                    self.add(g["where"], f"final_url {g['final_url']} is no address that begins with http:// or https://.")
                g["place"] = self.resolve_group(g, c)

    def resolve_campaign(self, c: dict) -> str:
        if not c["from"]:
            return ""
        if self.data["mode"] == "list":
            self.add(c["where"], f'from names "{c["from"]}", and this run has no account files. Leave it empty.')
            return ""
        found = self.account.campaign(c["from"])
        if found is None:
            self.add(c["where"], f'from names "{c["from"]}", and no file of the account names such a campaign. The names are: '
                     f"{named(self.account.campaigns.values()) or 'none'}. Correct it, or leave it empty for a new campaign.")
        return found or ""

    def resolve_group(self, g: dict, c: dict) -> tuple[str, str] | None:
        if not g["from"]:
            return None
        if self.data["mode"] == "list":
            self.add(g["where"], f'from names "{g["from"]}", and this run has no account files. Leave it empty.')
            return None
        found = self.account.ad_groups(g["from"], c["from_campaign"])
        if len(found) == 1:
            return found[0]
        if found:
            self.add(g["where"], f'from names "{g["from"]}", which stands in several campaigns. Write one of: '
                     f"{named(place_text(*p) for p in found)}.")
        else:
            self.add(g["where"], f'from names "{g["from"]}", and no file of the account names such an ad group. The names are: '
                     f"{named(place_text(*p) for p in self.account.places.values()) or 'none'}. Correct it, or leave it empty for "
                     "a new ad group.")
        return None

    def check_keywords(self, c: dict, g: dict) -> None:
        removed = {norm(k["text"]) for k in self.data["removed_keywords"]}
        for k in g["keywords"]:
            where = f'{g["where"]}, keyword "{k["text"]}"'
            wrong = text_problems(k["text"], k["match"], INVALID_IN_KEYWORD, "keyword")
            for problem in wrong:
                self.add(where, problem)
            k["seen_in"] = self.seen.get(norm(k["text"]), []) if k["text"] else []
            if not wrong and not k["seen_in"] and not (k["new"] and k["why"]):
                self.add(where, "it was looked for in the keywords, search terms, Planner rows and lists of this run and stands in "
                                'none. Take it out, or add "new": true and a why.'
                         + (" The account holds it as removed, and a removed keyword does not count." if norm(k["text"]) in removed else ""))

    def check_repeats(self) -> None:
        places = {}
        for c in self.plan["campaigns"]:
            for g in c["ad_groups"]:
                for k in g["keywords"]:
                    if k["text"]:
                        places.setdefault((norm(k["text"]), k["match"]), []).append((g["where"], k["text"]))
        for (_, match), found in places.items():
            for where, n in Counter(where for where, _ in found).items():
                if n > 1:
                    self.add(where, f'the keyword "{found[0][1]}" ({match}) stands there {n} times. Keep one.')
            distinct = list(dict.fromkeys(where for where, _ in found))
            if len(distinct) > 1:
                self.problems.append(f'The keyword "{found[0][1]}" ({match}) stands in several ad groups: {"; ".join(distinct)}. Keep '
                                     "it in one.")

    def reach(self, level: str, c: dict | None, g: dict | None) -> tuple[list[int], str]:
        """(the search terms a negative is held against, a note when these are all terms of the file)."""
        terms, have = self.data["terms"], self.data["have"]
        everything = list(range(len(terms)))
        if level == "account":
            return everything, "held against every term of the file"
        if level == "campaign":
            if not c["from_campaign"]:
                return everything, "a new campaign, so held against every term of the file"
            if not have["terms.campaign"]:
                return everything, "the file names no campaign, so held against every term of it"
            return [i for i in everything if key(terms[i]["campaign"]) == key(c["from_campaign"])], ""
        if not g["place"]:
            return everything, "a new ad group, so held against every term of the file"
        if not have["terms.ad_group"]:
            return everything, "the file names no ad group, so held against every term of it"
        place = tuple(map(key, g["place"]))
        return [i for i in everything if (key(terms[i]["campaign"]) or place[0], key(terms[i]["ad_group"])) == place], ""

    def check_negatives(self) -> None:
        campaigns = self.plan["campaigns"]
        everywhere = [(k, g) for c in campaigns for g in c["ad_groups"] for k in g["keywords"]]
        self.check_level("account", None, None, self.plan["account_negatives"], everywhere, "account level")
        if len(self.plan["account_negatives"]) > ACCOUNT_NEGATIVES_MAX:
            self.add("account level", f"{len(self.plan['account_negatives']):,} negatives. Google's limit is {ACCOUNT_NEGATIVES_MAX:,}.")
        for c in campaigns:
            if len(c["negatives"]) > NEGATIVES_PER_CAMPAIGN_MAX:
                self.add(c["where"], f"{len(c['negatives']):,} negatives. Google's limit is {NEGATIVES_PER_CAMPAIGN_MAX:,} in one campaign.")
            inside = [(k, g) for g in c["ad_groups"] for k in g["keywords"]]
            self.check_level("campaign", c, None, c["negatives"], inside, c["where"])
            for g in c["ad_groups"]:
                self.check_level("ad group", c, g, g["negatives"], [(k, g) for k in g["keywords"]], g["where"])

    def check_level(self, level: str, c, g, entries: list[dict], keywords: list[tuple], place: str) -> None:
        phrases = Phrases(k["text"] for k, _ in keywords)
        reach, note = self.reach(level, c, g)
        reach, terms, counts = set(reach), self.data["terms"], Counter()
        for n in entries:
            where = f'{place}, negative "{n["text"]}"'
            wrong = text_problems(n["text"], n["match"], INVALID_IN_NEGATIVE, "negative keyword")
            for problem in wrong:
                self.add(where, problem)
            if wrong:
                continue
            counts[(norm(n["text"]), n["match"])] += 1
            if counts[(norm(n["text"]), n["match"])] == 2:
                self.add(where, f"the same text with the match type {n['match']} stands at this level more than once. Keep one.")
            hit = [keywords[i] for i in phrases.blocked(n["text"], n["match"])]
            if hit:
                self.add(where, f"as {n['match']} match it blocks {many(len(hit), 'keyword')} of the plan in its level: "
                         + named(f'{as_typed(k["text"], k["match"])} in {h["where"]}' for k, h in hit)
                         + ". Change the negative, or drop the keyword.")
            blocked = [terms[i] for i in self.terms.blocked(n["text"], n["match"]) if i in reach]
            if not blocked and not n["why"]:
                self.add(where, ("it blocks no search term of the file within its level" if terms else
                                 "this run has no search terms file to hold it against") + ", and why is empty. Say why it is there.")
            entry = {"level": level, "campaign": c["campaign"] if c else "", "ad_group": g["ad_group"] if g else "",
                     "from_campaign": c["from_campaign"] if c else "", "from_ad_group": g["place"][1] if g and g["place"] else "",
                     "text": n["text"], "match": n["match"], "why": n["why"], "terms": blocked, "note": note if terms else ""}
            self.negatives.append(entry)

    def check_account_negatives(self) -> None:
        """Negatives of the account that stay, against the keywords of the plan. And the ones to be taken out."""
        by_id, self.removed = {n["id"]: n for n in self.data["negatives"]}, {}
        for i, r in enumerate(self.plan["remove_negatives"], 1):
            where = f"remove_negatives {i}"
            if r["id"] not in by_id:
                self.add(where, f'the id "{r["id"]}" is no negative of the account. The ids are in 02_found.md and 01_read.json.')
            elif r["id"] in self.removed:
                self.add(where, f"{r['id']} is named twice.")
            else:
                self.removed[r["id"]] = r["why"]
            if not r["why"]:
                self.add(where, f"why is empty for {r['id'] or 'this entry'}.")
        keywords = [(k, c, g) for c in self.plan["campaigns"] for g in c["ad_groups"] for k in g["keywords"]]
        phrases = Phrases(k["text"] for k, _, _ in keywords)
        for n in self.data["negatives"]:
            if n["id"] in self.removed:
                continue
            hit = []
            for i in phrases.blocked(n["text"], n["match"]):
                k, c, g = keywords[i]
                inside = (n["level"] in ("account", "list")
                          or (n["level"] == "campaign" and applies(n, c["from_campaign"], ""))
                          or (n["level"] == "ad group" and g["place"] and applies(n, *g["place"])))
                if inside:
                    hit.append(f'{as_typed(k["text"], k["match"])} in {g["where"]}')
            if hit:
                place = place_text(n["campaign"], n["ad_group"]) if n["level"] in ("ad group", "campaign") else n["list"] or "account"
                listed = " The file does not say which campaigns the list is applied to." if n["level"] == "list" else ""
                self.problems.append(
                    f"The negative {as_typed(n['text'], n['match'])} ({n['id']}, {n['match']}, {n['level']} level, {place}) stays in the "
                    f"account and blocks {many(len(hit), 'keyword')} of the plan: {named(hit)}.{listed} Take it out with "
                    "remove_negatives, or drop the keyword.")

    def check_ads(self, g: dict) -> None:
        """The ads of one ad group, the kept ones of the account among them."""
        ads = [{"final_url": a["final_url"] or g["final_url"], "from_account": False, "lines":
                [{"kind": kind, "number": n, **x} for kind in ("headline", "description") for n, x in enumerate(a[kind + "s"], 1)]
                + [{"kind": "path", "number": n, "text": a[f"path{n}"], "pin": None} for n in (1, 2) if a[f"path{n}"]]}
               for a in g["ads"]]
        g["enabled_there"] = kept = [a for a in self.data["ads"] if g["place"] and a["enabled"]
                                     and (key(a["campaign"]), key(a["ad_group"])) == tuple(map(key, g["place"]))]
        if g["keep_account_ads"]:
            if not g["from"]:
                self.add(g["where"], "keep_account_ads is true and from is empty. Name the ad group whose ads stay, or set it to false.")
            elif not kept and g["place"]:
                self.add(g["where"], f"keep_account_ads is true, and the files hold no enabled responsive search ad of "
                                     f"{place_text(*g['place'])}. Write an ad, or give the ads file.")
            ads += [{"final_url": a["final_url"] or g["final_url"], "from_account": True, "lines": [dict(x) for x in a["lines"]]}
                    for a in kept]
        elif not ads:
            self.add(g["where"], "has no ad, and keep_account_ads is false. Write an ad, or keep the ads of the account.")
        if len(ads) > RSA_ENABLED_MAX:
            self.add(g["where"], f"has {len(ads)} ads. Google allows {RSA_ENABLED_MAX} enabled responsive search ads in one ad group.")
        for n, ad in enumerate(ads, 1):
            ad["number"] = n
            self.check_ad(ad, f"{g['where']}, ad {n}" + (" (kept from the account)" if ad["from_account"] else ""),
                          [k["text"] for k in g["keywords"]])
        g["all_ads"] = ads

    def check_ad(self, ad: dict, where: str, keywords: list[str]) -> None:
        for kind, least, most in (("headline", HEADLINES_MIN, HEADLINES_MAX), ("description", DESCRIPTIONS_MIN, DESCRIPTIONS_MAX)):
            lines = [x for x in ad["lines"] if x["kind"] == kind]
            if not least <= len(lines) <= most:
                self.add(where, f"{many(len(lines), kind)}. Google takes {least} to {most}.")
            seen = {}
            for x in lines:
                if x["text"] and key(x["text"]) in seen:
                    self.add(where, f'{kind} {x["number"]} "{x["text"]}" is the same as {kind} {seen[key(x["text"])]}. Write another.')
                seen.setdefault(key(x["text"]), x["number"])
        url = ad["final_url"]
        if not url:
            self.add(where, "no final URL on the ad and none on the ad group. Name the landing page.")
        elif not is_address(url):
            self.add(where, f"the final URL {url} is no address that begins with http:// or https://.")
        for x in ad["lines"]:
            self.check_line(x, f'{where}, {x["kind"]} {x["number"]} "{x["text"]}"', url, keywords)

    def check_line(self, x: dict, where: str, url: str, keywords: list[str]) -> None:
        text, limit = x["text"], LINE_LIMITS[x["kind"]]
        x.update(counted=counted(text), limit=limit, insertion=bool(INSERTION_RE.search(text)), figures=[], figure_source=[],
                 holds_keyword=holds_a_keyword(text, keywords))
        if not text:
            self.add(where, "the line is empty. Fill it in or take it out.")
            return
        if any(not m.group(1).strip() for m in INSERTION_RE.finditer(text)) or INSERTION_NAME_RE.search(text):
            self.add(where, "keyword insertion without a default text. Write it as {KeyWord:Default text}.")
        elif re.search(r"[{}]", INSERTION_RE.sub("", text)):
            self.add(where, "holds a code in curly brackets. Only keyword insertion, {KeyWord:Default text}, can be checked.")
        if x["counted"] > limit:
            self.add(where, f"counts {x['counted']}, and Google's limit for a {x['kind']} is {limit}. Shorten it by {x['counted'] - limit}.")
        pins = {"headline": HEADLINE_PINS, "description": DESCRIPTION_PINS}.get(x["kind"], ())
        if x["pin"] is not None and x["pin"] not in pins:
            self.add(where, f"pin is {x['pin']}. Use {' or '.join(map(str, pins))}, or null.")
        self.check_figures(x, where, url)

    def check_figures(self, x: dict, where: str, url: str) -> None:
        """Every number of a line must stand in the saved page of its ad or in a claims file."""
        pages = self.pages.get(address_key(url), []) if url else []
        sources = pages + self.data["claims"]
        for written, value in numbers_in(with_default(x["text"])):
            x["figures"].append(written)
            found = [s["file"] for s in sources if value in self.numbers[id(s)]]
            if found:
                x["figure_source"] += [f for f in found[:1] if f not in x["figure_source"]]
            elif sources:
                missing = "" if pages else f" No page is saved for {url or 'this ad'}: `read --page URL=FILE` takes one."
                self.add(where, f"the figure {written} was looked for in {' and '.join(s['file'] for s in sources)} and does not stand "
                                f"there.{missing} Take it out, or correct it.")
            else:
                self.add(where, f"the figure {written} has no source: no page is saved for {url or 'this ad'} and no claims file was "
                                "given. Save the page as text or HTML and run `read` again with --page URL=FILE and --force, or write "
                                "what the business may say into a file and give it with --claims. The filled plan is kept when the "
                                "tables are the same.")


# ---------------------------------------------------------------------------
# Step 2: what is worked out
# ---------------------------------------------------------------------------

def planner_figures(row: dict | None) -> dict:
    return {f: row[f] if row else None for f in ("searches_low", "searches_high", "bid_low", "bid_high")}


def settle_states(data: dict, entries: list[dict]) -> dict[str, tuple[str, dict]]:
    """Give each keyword of the plan its state and its rows of the account. Returns {id of an account keyword: (state, entry)}.

    A row of the account is taken once: first by the keyword that keeps it, then by a changed match type in the same ad
    group, then by a move from another ad group.
    """
    known, taken = {}, {}
    for k in data["keywords"]:
        known.setdefault(norm(k["text"]), []).append(k)
    for e in entries:
        e.update(state="new" if data["have"]["keywords"] else "", rows=[])

    def settle(state: str, inside: bool, same_match: bool) -> None:
        for e in entries:
            if e["rows"]:
                continue
            rows = [k for k in known.get(norm(e["text"]), [])
                    if k["id"] not in taken and (k["match"] == e["match"] or not same_match)
                    and (bool(e["place"]) and (key(k["campaign"]), key(k["ad_group"])) == e["place"]) == inside]
            if rows:
                e.update(state=state, rows=rows)
                taken.update({k["id"]: (state, e) for k in rows})

    settle("kept", True, True)
    settle("match changed", True, False)
    settle("moved", False, True)
    settle("moved", False, False)
    return taken


def work_out(data: dict, plan: dict, checker: Checker) -> dict:
    """The keywords, negatives, ad lines and ad groups of the plan with everything the files say about them."""
    figures, result = planner_by_text(data), {"keywords": [], "negatives": [], "lines": [], "groups": []}
    for c in plan["campaigns"]:
        for g in c["ad_groups"]:
            place = tuple(map(key, g["place"])) if g["place"] else None
            for k in g["keywords"]:
                result["keywords"].append({"campaign": c["campaign"], "ad_group": g["ad_group"], "text": k["text"], "match": k["match"],
                                           "seen_in": k["seen_in"] or ["new"], "why": k["why"], "final_url": g["final_url"],
                                           "place": place, "planner": figures.get(norm(k["text"]))})
            for ad in g["all_ads"]:
                result["lines"] += [{"campaign": c["campaign"], "ad_group": g["ad_group"], "ad": ad["number"],
                                     "final_url": ad["final_url"], "from_account": ad["from_account"], **x} for x in ad["lines"]]
    taken = settle_states(data, result["keywords"])
    for k in result["keywords"]:
        rows = k["rows"]
        k.update({f: total(rows, f)[0] for f in ("clicks", "cost", "conversions")})
        k["quality_score"] = next((r["quality_score"] for r in rows if r["quality_score"] is not None), None)
        k["currency"] = currency_of(rows) or (k["planner"] or {}).get("currency", "")
    for n in checker.negatives:
        terms = n.pop("terms")
        entry = {**n, "blocks_terms": len(terms) if data["terms"] else None, "examples": [t["text"] for t in terms[:EXAMPLES]],
                 "term_ids": [t["id"] for t in terms], "in_account": None}
        for field in ("clicks", "cost", "conversions"):
            entry[f"blocked_{field}"] = total(terms, field)[0]
        if data["have"]["negatives"]:
            old = {**n, "campaign": n["from_campaign"], "ad_group": n["from_ad_group"]}
            entry["in_account"] = any(m["id"] not in checker.removed for m in covered(data["negatives"], old))
        result["negatives"].append(entry)
    result["groups"] = [group_figures(c, g, result) for c in plan["campaigns"] for g in c["ad_groups"]]
    waste = [t for t in data["terms"] if t["waste"]]
    blocked = {i for n in result["negatives"] for i in n["term_ids"]}
    result["waste"] = {"cost": total(waste, "cost")[0], "blocked": total([t for t in waste if t["id"] in blocked], "cost")[0] or 0,
                       "open_strong": [t for t in waste if t["waste"] == "strong" and t["id"] not in blocked]}
    result["changes"] = change_rows(data, plan, checker, taken)
    return result


def group_figures(c: dict, g: dict, result: dict) -> dict:
    def own(rows):
        return [r for r in rows if r["campaign"] == c["campaign"] and r["ad_group"] == g["ad_group"]]

    keywords = own(result["keywords"])
    planner = [(k["text"], k["planner"]) for k in keywords if k["planner"]]
    account = {r["id"]: r for k in keywords if k["state"] in ("kept", "moved") for r in k["rows"]}
    lows = [p["bid_low"] for _, p in planner if p["bid_low"] is not None]
    highs = [p["bid_high"] for _, p in planner if p["bid_high"] is not None]
    top = max(((t, p) for t, p in planner if p["searches_high"] is not None), key=lambda x: x[1]["searches_high"], default=None)
    seen = Counter(s for k in keywords for s in k["seen_in"])
    return {"campaign": c["campaign"], "ad_group": g["ad_group"], "from": place_text(*g["place"]) if g["place"] else "",
            "theme": g["theme"], "final_url": g["final_url"], "keywords": len(keywords),
            **{m: sum(k["match"] == m for k in keywords) for m in MATCHES}, "seen_in_account": seen["account"],
            "seen_in_search_terms": seen["search term"], "seen_in_planner": seen["planner"], "seen_in_list": seen["list"],
            "seen_nowhere": seen["new"], "negatives": len(g["negatives"]), "ads": len(g["all_ads"]),
            **{f: total(list(account.values()), f)[0] for f in ("clicks", "cost", "conversions")},
            "lowest_bid_low": min(lows, default=None), "highest_bid_high": max(highs, default=None),
            "highest_searches_low": top[1]["searches_low"] if top else None,
            "highest_searches_high": top[1]["searches_high"] if top else None, "highest_searches_keyword": top[0] if top else "",
            "currency": currency_of(list(account.values()) + [p for _, p in planner])}


def change_rows(data: dict, plan: dict, checker: Checker, taken: dict) -> list[dict]:
    """What becomes of the keywords, the removed negatives, the enabled ads and the ad groups of the account."""
    rows = []
    for k in data["keywords"]:
        state, entry = taken.get(k["id"], ("not in the plan", None))
        rows.append({"kind": "keyword", "campaign": k["campaign"], "ad_group": k["ad_group"], "item": k["text"], "match": k["match"],
                     "status": halted(k), "change": state, "to_campaign": entry["campaign"] if entry else "", "to_ad_group": entry["ad_group"] if entry else "",
                     "to_match": entry["match"] if entry else "", **{f: k[f] for f in ("clicks", "cost", "conversions")}, "why": ""})
    rows += [{"kind": "negative", "campaign": n["campaign"], "ad_group": n["ad_group"], "item": n["text"], "match": n["match"],
              "change": "taken out", "why": checker.removed[n["id"]]} for n in data["negatives"] if n["id"] in checker.removed]
    planned = [(c, g) for c in plan["campaigns"] for g in c["ad_groups"] if g["place"]]
    keeping = {a["id"]: (c, g) for c, g in reversed(planned) if g["keep_account_ads"] for a in g["enabled_there"]}
    for a in data["ads"]:
        if a["enabled"]:
            c, g = keeping.get(a["id"], (None, None))
            rows.append({"kind": "ad", "campaign": a["campaign"], "ad_group": a["ad_group"],
                         "item": next(x["text"] for x in a["lines"] if x["kind"] == "headline"),
                         "change": "kept" if g else "not in the plan", "to_campaign": c["campaign"] if c else "",
                         "to_ad_group": g["ad_group"] if g else "", "why": f"{a['id']} in account-ads.csv", "id": a["id"]})
    continued = {tuple(map(key, g["place"])) for _, g in planned}
    fresh = {(key(name), key(g["ad_group"])) for c in plan["campaigns"] for g in c["ad_groups"] if not g["place"]
             for name in (c["campaign"], c["from_campaign"]) if name}
    named_there = {key(g["ad_group"]) for g in data["groups"] if key(g["campaign"])}
    for g in data["groups"]:
        # A file without a Campaign column names an ad group that another file names in full.
        if (key(g["campaign"]), key(g["ad_group"])) in continued or not key(g["campaign"]) and key(g["ad_group"]) in named_there:
            continue
        why = what_runs(data, g)
        if (key(g["campaign"]), key(g["ad_group"])) in fresh:
            why += "; the plan has an ad group of this name without `from`, so an import may write into this one"
        rows.append({"kind": "ad group", "campaign": g["campaign"], "ad_group": g["ad_group"], "item": g["ad_group"],
                     "change": "not in the plan", "why": why})
    return rows


def what_runs(data: dict, g: dict) -> str:
    """What the files say is still running in an ad group of the account."""
    have = data["have"]
    text = "; ".join([f"keywords that run: {g['keywords']}, paused: {g['paused']}" if have["keywords"] else "no keyword file was given",
                      f"enabled responsive search ads: {g['enabled_ads']}" if have["ads"] else "no ads file was given"])
    if have["keywords"] and not g["keywords"] + g["paused"] + g["ads"]:
        text += "; only the search terms or the negatives name it, so it may be gone already"
    return text


def caught_by(t: dict, result: dict, planned: set) -> str:
    """The keyword that caught a search term, by the file, and what the plan does with it."""
    if not t["keyword"]:
        return "the file does not name the keyword that caught it"
    text, match = take_syntax(t["keyword"])
    same = [r for r in result["changes"] if r["kind"] == "keyword" and norm(r["item"]) == norm(text)
            and (match is None or r["match"] == match)
            and all(not t[f] or key(r[f]) == key(t[f]) for f in ("campaign", "ad_group"))]
    order = ("kept", "match changed", "moved", "not in the plan")
    if not same:
        fate = "holds" if norm(text) in planned else "does not hold"
    else:
        row = min(same, key=lambda r: order.index(r["change"]))
        fate = {"kept": "keeps", "match changed": f"keeps as {row['to_match']} match",
                "moved": f"moves to {place_text(row['to_campaign'], row['to_ad_group'])}",
                "not in the plan": "does not keep"}[row["change"]]
    return f"caught by {in_ticks(t['keyword'])}, which the plan {fate}"


SMART_BIDDING = "\"It's critical to use Smart Bidding with broad match\""


def cautions_of(data: dict, plan: dict, checker: Checker, result: dict) -> list[str]:
    """What the reader should look at before the plan goes into an account. None of it stops the plan."""
    keywords, negatives, lines, cautions = result["keywords"], result["negatives"], result["lines"], []

    def add(items, text: str, where: str) -> None:
        """One line for a kind of caution, when it names anything."""
        items = list(items)
        if items:
            cautions.append(f"{text}: {listing(items, where).rstrip('.')}.")

    def typed(k):
        return in_ticks(as_typed(k["text"], k["match"]))

    def still_served(n, t) -> str:
        """Where the plan holds the blocked search as a keyword, out of reach of this negative."""
        places = [place_text(k["campaign"], k["ad_group"]) for k in keywords if norm(k["text"]) == norm(t["text"])
                  and n["level"] != "account" and (k["campaign"] != n["campaign"]
                                                   or n["level"] == "ad group" and k["ad_group"] != n["ad_group"])]
        return (f", and it is a keyword of the plan in {' and '.join(dict.fromkeys(places))}, so the search still has a place"
                if places else "")

    add((f"{typed(k)} ({k['why']})" for k in keywords if k["seen_in"] == ["new"]), "Keywords that are in no file",
        "keywords.csv, where seen_in is new")
    if data["terms"]:
        add((typed(n) for n in negatives if not n["blocks_terms"]), "Negatives that rest only on their `why` and block no term of the file",
            "negatives.csv, where blocks_terms is 0")
    elif negatives:
        cautions.append("Every negative rests only on its `why`, because no search terms file was given.")
    by_id = {t["id"]: t for t in data["terms"]}
    for n in negatives:
        converted = [by_id[i] for i in n["term_ids"] if by_id[i]["conversions"]]
        if converted:
            place = f", {place_text(n['campaign'], n['ad_group'])}" if n["campaign"] else ""
            cautions.append(f"The negative {typed(n)} ({n['level']} level{place}) blocks search terms with conversions: "
                            + listing((f"{t['text']} ({number_text(t['conversions'])}{still_served(n, t)})" for t in converted),
                                     "the ids under `term_ids` of this negative in 04_plan.json, which stand in search-terms.csv") + ".")
    add((f"{in_ticks(as_typed(r['item'], r['match']))} in {place_text(r['campaign'], r['ad_group'])} "
         f"({'paused, ' if r['status'] else ''}{some(r['conversions'], 'conversion')})" for r in result["changes"]
         if r["kind"] == "keyword" and r["change"] == "not in the plan" and r["conversions"]),
        "Keywords of the account with conversions that the plan leaves out",
        "changes.csv, where kind is keyword, change is not in the plan, and conversions is above 0")
    asleep = [(k, [r for r in k["rows"] if halted(r)]) for k in keywords]
    add((f"{typed(k)} in {place_text(k['campaign'], k['ad_group'])} ({k['state']}, paused in "
         f"{' and '.join(place_text(r['campaign'], r['ad_group']) for r in rows)})" for k, rows in asleep if rows),
        "Keywords of the plan that are paused in the account and must be enabled by hand",
        "changes.csv, where status is paused and change is not \"not in the plan\"")
    add((place_text(g["campaign"], g["ad_group"]) for g in result["groups"] if g["ads"] < RSA_ADVISED),
        f"Ad groups with fewer than {RSA_ADVISED} ads, which is Google's advice and no limit",
        "ad-groups.csv, column ads")
    add((f"{place_text(c['campaign'], g['ad_group'])} ({len(g['ads'])} new and {len(g['enabled_there'])} enabled in the account, "
         f"{len(g['ads']) + len(g['enabled_there'])} in all)" for c in plan["campaigns"] for g in c["ad_groups"]
         if g["ads"] and len(g["ads"]) + len(g["enabled_there"]) > RSA_ENABLED_MAX),
        f"Ad groups with more than {RSA_ENABLED_MAX} enabled responsive search ads until the old ones are paused. Google allows "
        f"{RSA_ENABLED_MAX} in one ad group, so pause the old ones first",
        "ad-groups.csv for the new ads, and changes.csv, where kind is ad, for the old ones")
    ads = {}
    for x in lines:
        ads.setdefault((x["campaign"], x["ad_group"], x["ad"]), []).append(x)
    add((f"ad {n} of {place_text(c, g)}" for (c, g, n), own in ads.items()
         if not any(x["holds_keyword"] for x in own if x["kind"] == "headline")),
        "Ads of which no headline holds every word of a keyword of the ad group. Google advises at least one",
        "ad-lines.csv, the ads without a headline where holds_keyword is yes")
    urls = list(dict.fromkeys(x["final_url"] for x in lines))
    if checker.known_urls:
        add((u for u in urls if address_key(u) not in checker.known_urls), "Final URLs that are in no file. Open them",
            "among the addresses under `lines` in 04_plan.json")
    else:
        add(urls, "No file names a final URL, so none could be compared. Open them", "under `lines` in 04_plan.json, field final_url")
    add((f"ad {n} of {place_text(c, g)}" for (c, g, n), own in ads.items() if address_key(own[0]["final_url"]) not in checker.pages),
        "Ads whose page was not saved, so their lines were compared with no page",
        "04_plan.json, the entries of `lines` whose final_url is not under `saved_pages`")
    add((f"{x['text']} (counted {x['counted']})" for x in lines if x["insertion"]),
        "Lines with keyword insertion, counted with the default text. The pages that were read do not say how the code is counted",
        "ad-lines.csv, the lines with a code in curly brackets")
    broad = [k for k in keywords if k["match"] == "broad"]
    if broad:
        cautions.append(f"{many(len(broad), 'broad match keyword')} in the plan: "
                        + listing((f"{typed(k)} in {place_text(k['campaign'], k['ad_group'])}" for k in broad),
                                 "keywords.csv, where match is broad")
                        + f". Google's page says {SMART_BIDDING}. The tool reads no bidding setting, so check it in the account.")
    add((f"{typed(k)} {' and '.join(doubts)}" for k in keywords for doubts in [keyword_doubts(k["text"])] if doubts),
        "Long keywords. No page that was read says that Keyword Planner's limits hold for an ad group", "among the keywords of keywords.csv")
    add((f"{t['text']} ({money(t['cost'], t['currency'])})" for t in result["waste"]["open_strong"]),
        "Search terms with a strong sign of waste that no negative of the plan blocks",
        "among the rows of search-terms.csv where waste is strong")
    planned = {norm(k["text"]) for k in keywords}
    add((f"{t['text']} ({some(t['conversions'], 'conversion')}, {caught_by(t, result, planned)})" for t in data["terms"]
         if t["own_keyword"] == "2 or more" and norm(t["text"]) not in planned),
        f"Search terms with {OWN_KEYWORD_MIN_CONVERSIONS} or more conversions that the plan does not take as a keyword",
        "among the rows of search-terms.csv where own_keyword is \"2 or more\"")
    add((typed(n) for n in data["negatives"] if n["level"] == "list" and n["id"] not in checker.removed),
        "Negatives applied through a list. The file does not name its campaigns, so they were taken to apply everywhere",
        "01_read.json, the entries of `negatives` where level is list")
    add((f"{typed(n)} ({n['id']}{', list ' + n['list'] if n['list'] else ''})" for n in data["negatives"]
         if n["level"] == "list" and n["id"] in checker.removed),
        "Negatives of a list that the plan takes out. This changes every campaign the list is applied to, and the file does not name "
        "these campaigns. Look the list up in the account first", "under `removed` in 04_plan.json, where level is list")
    same = [c["campaign"] for c in plan["campaigns"] if not c["from"] and checker.account.campaign(c["campaign"])]
    add(same, "Campaigns without `from` whose name the account already has. An import may write into the campaign that is there",
        "among the campaigns with an empty `from` in 03_plan.json")
    risky = [x["text"] for x in lines if not x["from_account"] and x["text"][:1] in ("=", "+", "-", "@")]
    add(risky, "Lines that get an apostrophe in front in the CSV files, because a spreadsheet would read them as a formula. Take it "
               "off in Google Ads Editor", "ad-lines.csv, the lines that begin with an apostrophe")
    masked = sum(t["masked"] for t in data["terms"])
    if masked:
        cautions.append(f"{many(masked, 'search term')} with a masked part. Such a term could not become a keyword or a negative of the plan.")
    if data["mode"] == "list":
        cautions.append("No account export was given, so the plan holds no figure of an account"
                        + ("." if data["planner"] else ", and no search volume or bid either."))
    return cautions


# ---------------------------------------------------------------------------
# Step 2: the files
# ---------------------------------------------------------------------------

EDITOR_COLUMNS = (["Campaign", "Ad Group", "Keyword", "Criterion Type", "Final URL", "Path 1", "Path 2"]
                  + [f"Headline {n}" for n in range(1, HEADLINES_MAX + 1)]
                  + [f"Description {n}" for n in range(1, DESCRIPTIONS_MAX + 1)])
EDITOR_POSITIONS = {kind: [f"{kind} {n} position" for n in range(1, most + 1)]
                    for kind, most in (("Headline", HEADLINES_MAX), ("Description", DESCRIPTIONS_MAX))}


def editor_file(result: dict) -> tuple[list[dict], list[str]]:
    """(rows, columns) for Google Ads Editor. The words for the match types are this tool's choice, but for `Broad`.

    Ads kept from the account are left out: no page that was read says how an import recognises an ad that is there already.
    """
    columns, lines = list(EDITOR_COLUMNS), [x for x in result["lines"] if not x["from_account"]]
    if any(x["pin"] for x in lines):
        at = columns.index("Description 1")
        columns = columns[:at] + EDITOR_POSITIONS["Headline"] + columns[at:] + EDITOR_POSITIONS["Description"]
    rows = [{"Campaign": k["campaign"], "Ad Group": k["ad_group"], "Keyword": k["text"], "Criterion Type": k["match"].capitalize()}
            for k in result["keywords"]]
    rows += [{"Campaign": n["campaign"], "Ad Group": n["ad_group"], "Keyword": n["text"],
              "Criterion Type": ("Campaign " if n["level"] == "campaign" else "") + f"Negative {n['match'].capitalize()}"}
             for n in result["negatives"] if n["level"] != "account"]
    ads = {}
    for x in lines:
        row = ads.setdefault((x["campaign"], x["ad_group"], x["ad"]),
                             {"Campaign": x["campaign"], "Ad Group": x["ad_group"], "Final URL": x["final_url"]})
        name = f"{x['kind'].capitalize()} {x['number']}"
        row[name] = x["text"]
        if x["pin"]:
            row[f"{name} position"] = x["pin"]
    return rows + list(ads.values()), columns


UNTRIED = ("Its headers are the ones Google's Editor page lists. That page gives `Broad` as its one example of a match type, so `Phrase` and "
           "`Exact` for keywords and the words for negatives (such as `Negative Phrase`) are this tool's choice. No page that was read "
           "says which columns make a row a responsive search ad.")

LIMITS = [
    "No bid, no budget, no forecast and no score. Volumes and bid ranges stand here only when a Keyword Planner download was given.",
    "Whether a keyword matches a search cannot be worked out from letters. Every match type takes close variants and meaning into "
    "account, so nothing here says that a keyword would or would not match a search.",
    "What a negative blocks follows Google's documented rules, applied to letters. The tool cannot recognise a misspelling, which "
    "Google says is accounted for, or a search that a partner site writes differently.",
    "The search terms report leaves out searches that few people made.",
    "\"No conversion\" is not \"worthless\". The line between strong and weak is this tool's choice.",
    "This is no check against Google's advertising policies. They were not read. Ad Strength is Google's own rating inside the "
    "account and is not estimated. Google's advice of at least 2 ads asks for ads \"with 'Good' or 'Excellent' Ad Strength\" and \"a "
    "unique final URL for each\": the tool cannot see the first and does not act on the second.",
    "In the ad lines only numbers were compared, and each as a number only. Whether the page says the same thing about it is for a "
    "person to read. A number written as a word is not found. A promise without a number, such as \"free\", \"same day\" or \"book "
    "online\", was compared with nothing, also in the ads kept from the account.",
    f"The import file is untried. {UNTRIED} Nobody imported the file.",
    "The word lists behind the intent buckets are English."]


def plan_summary(data: dict, plan: dict, checker: Checker, result: dict, cautions: list[str], today: date) -> dict:
    """Everything 04_plan.json holds. A later run reads it again."""
    def bare(row, *without):
        return {f: v for f, v in row.items() if f not in without}

    negatives = {n["id"]: n for n in data["negatives"]}
    changes = Counter(r["change"] for r in result["changes"] if r["kind"] in ("keyword", "negative"))
    given = {f: plan[f] for f in FORMS["plan"]}
    given["campaigns"] = [{**{f: c[f] for f in FORMS["campaign"]},
                           "ad_groups": [{f: g[f] for f in FORMS["ad group"]} for g in c["ad_groups"]]} for c in plan["campaigns"]]
    for c in given["campaigns"]:
        for g in c["ad_groups"]:
            g["keywords"] = [{f: k[f] for f in FORMS["keyword"] if f in ("text", "match") or k[f]} for k in g["keywords"]]
    return {
        "tool": TOOL, "made": today.isoformat(), "read_on": data["made"], "mode": data["mode"], "fingerprint": data["fingerprint"],
        "counts": {"campaigns": len(plan["campaigns"]), "ad_groups": len(result["groups"]), "keywords": len(result["keywords"]),
                   "negatives": len(result["negatives"]), "ads": sum(g["ads"] for g in result["groups"])},
        "cautions": cautions, "keywords": [bare(k, "rows", "place") for k in result["keywords"]], "negatives": result["negatives"],
        "lines": result["lines"], "ad_groups": result["groups"],
        "removed": [{**{f: negatives[i][f] for f in ("text", "match", "level", "campaign", "ad_group", "list")}, "id": i, "why": why}
                    for i, why in checker.removed.items()],
        "waste": {"cost": result["waste"]["cost"], "blocked_by_plan": result["waste"]["blocked"]},
        "changes": dict(changes), "terms_total": terms_total(data), "since_last": data["since_last"],
        "files": data["files"], "saved_pages": [{"url": p["url"], "file": p["file"]} for p in data["pages"]],
        "claims": [c["file"] for c in data["claims"]], "limits": LIMITS, "plan": given}


def negative_line(n: dict, currency: str) -> str:
    text = f"- {in_ticks(as_typed(n['text'], n['match']))} ({n['match']}): "
    if n["blocks_terms"]:
        text += (f"blocks {many(n['blocks_terms'], 'term')} of the file, {some(n['blocked_clicks'], 'click')}, cost "
                 f"{money(n['blocked_cost'], currency)}, {some(n['blocked_conversions'], 'conversion')}. Such as: "
                 f"{'; '.join(n['examples'])}.")
    else:
        text += "blocks no term of the file." if n["blocks_terms"] == 0 else "no search terms file to hold it against."
    text += f" ({n['note'][0].upper() + n['note'][1:]}.)" if n["note"] else ""
    text += f" Why: {n['why']}" if n["why"] else ""
    return text + (" The account has it already." if n["in_account"] else "")


def plan_markdown(data: dict, plan: dict, result: dict, summary: dict) -> str:
    counts, currency = summary["counts"], currency_of(data["terms"])
    lines = [f"# Google Ads search plan, {summary['made']}", "",
             f"{many(counts['campaigns'], 'campaign')}, {many(counts['ad_groups'], 'ad group')}, {many(counts['keywords'], 'keyword')}, "
             f"{many(counts['negatives'], 'negative')}, {many(counts['ads'], 'ad')}."]
    lines += [f"Goal: {plan['goal']}"] if plan["goal"] else []
    lines += [f"Market: {plan['market']}"] if plan["market"] else []
    lines += ["", "## Check before you use it", ""] + ([f"- {c}" for c in summary["cautions"]] or ["- Nothing."]) + [""]
    if summary["waste"]["cost"]:
        blocked, cost = summary["waste"]["blocked_by_plan"], summary["waste"]["cost"]
        lines += [f"Of the {money(cost, currency)} on search terms with no conversion, the negatives of this plan would have blocked "
                  f"{money(blocked, currency)} ({percent(blocked / cost)}). This is the past of one file and no forecast.", ""]
    lines += structure_lines(plan, result, currency)
    lines += ["## Account level negatives", ""]
    wide = [n for n in result["negatives"] if n["level"] == "account"]
    lines += ([negative_line(n, currency) for n in wide] + ["", "They are not in editor-import.csv. Type them in under Account settings."]
              if wide else ["None."]) + [""]
    lines += change_lines(data, summary, result) if data["mode"] == "account" else []
    lines += ["## Figures by ad group", "",
              "Clicks, cost and conversions are those of the kept and moved keywords, from the account's own file. The figures of a "
              "keyword whose match type changes stand beside that keyword above, and are not in these sums. Bids and searches are from "
              "the Planner file. " + PLANNER_NOTE, ""]
    lines += md_table(["Ad group", "Keywords", "Clicks", "Cost", "Conversions", "Lowest low bid", "Highest high bid",
                       "Highest monthly searches", "Of the keyword"],
                      [[place_text(g["campaign"], g["ad_group"]), g["keywords"], number_text(g["clicks"], ""), money(g["cost"], unknown=""),
                        number_text(g["conversions"], ""), money(g["lowest_bid_low"], unknown=""),
                        money(g["highest_bid_high"], unknown=""),
                        searches_text({"searches_low": g["highest_searches_low"], "searches_high": g["highest_searches_high"]}),
                        g["highest_searches_keyword"]] for g in result["groups"]])
    if data["since_last"]:
        lines += ["## Since the last plan", ""] + since_lines(data["since_last"])
    lines += how_to_put_in(data, result)
    lines += ["## Where every figure comes from", ""] + [f"- {file_line(f)}" for f in data["files"]]
    lines += [f"- Saved page {p['file']} for {p['url']}" for p in data["pages"]] + [f"- Claims file {c['file']}" for c in data["claims"]]
    lines += ["- Shares, sums and rates are arithmetic on these files.", ""]
    if plan["ask"]:
        lines += ["## Open questions", ""] + [f"- {q}" for q in plan["ask"]] + [""]
    if plan["notes"]:
        lines += ["## Notes", "", plan["notes"], ""]
    return "\n".join(lines + ["## Limits", ""] + [f"- {limit}" for limit in LIMITS] + [""])


def pin_text(x: dict) -> str:
    """The pin of a line, with Google's words when the position does not put it into every ad."""
    if not x["pin"]:
        return ""
    sure = x["pin"] == 1 or (x["kind"], x["pin"]) == ("headline", 2)
    return str(x["pin"]) + ("" if sure else ". Google says a text pinned here is \"not guaranteed to show in every ad\"")


def structure_lines(plan: dict, result: dict, currency: str) -> list[str]:
    lines = []
    for c in plan["campaigns"]:
        lines += [f"## Campaign: {c['campaign']}", "",
                  f"Continues {c['from_campaign']}." if c["from_campaign"] else "A new campaign."]
        lines += [f"Why it stands apart: {c['why_separate']}"] if c["why_separate"] else []
        lines += [f"Note: {c['note']}"] if c["note"] else []
        own = [n for n in result["negatives"] if n["level"] == "campaign" and n["campaign"] == c["campaign"]]
        lines += ["", "Campaign negatives:", ""] + [negative_line(n, currency) for n in own] if own else []
        lines.append("")
        for g in c["ad_groups"]:
            def here(rows, g=g):
                return [r for r in rows if r["campaign"] == c["campaign"] and r["ad_group"] == g["ad_group"]]

            lines += [f"### Ad group: {g['ad_group']}", "", f"- Theme: {g['theme']}",
                      f"- Landing page: {g['final_url'] or 'named on each ad'}"]
            lines += [f"- Continues {place_text(*g['place'])}"] if g["place"] else ["- A new ad group"]
            lines += ["", "Keywords as typed:", ""] + md_table(
                ["Keyword", "Match", "Seen in", "Against the account", "Clicks", "Cost", "Conversions"],
                [[in_ticks(as_typed(k["text"], k["match"])), k["match"], ", ".join(k["seen_in"]), k["state"] or "not compared",
                  number_text(k["clicks"], ""), money(k["cost"], unknown=""), number_text(k["conversions"], "")]
                 for k in here(result["keywords"])])
            own = [n for n in here(result["negatives"]) if n["level"] == "ad group"]
            lines += ["Negatives:", ""] + [negative_line(n, currency) for n in own] + [""] if own else []
            for ad in g["all_ads"]:
                lines += [f"Ad {ad['number']}{', kept from the account' if ad['from_account'] else ''}, to {ad['final_url']}:", ""]
                lines += md_table(["Line", "Text", "Counted", "Pin", "Figures from"],
                                  [[f"{x['kind']} {x['number']}", x["text"], f"{x['counted']} of {x['limit']}", pin_text(x),
                                    ", ".join(x["figure_source"])] for x in ad["lines"]])
    return lines


def change_lines(data: dict, summary: dict, result: dict) -> list[str]:
    lines, changes = ["## What changes against the account", ""], summary["changes"]
    if not data["have"]["keywords"]:
        lines.append("- No keyword file was given, so the keywords could not be compared.")
    else:
        lines.append("- Keywords of the account: " + ", ".join(f"{state} {changes.get(state, 0):,}" for state in (
            "kept", "match changed", "moved", "not in the plan")) + ". Every one is in changes.csv.")
        out = [r for r in result["changes"] if r["kind"] == "keyword" and r["change"] == "not in the plan"]
        if out:
            lines += ["", "Keywords of the account that are not in the plan:", ""] + md_table(
                ["Keyword", "Place", "Clicks", "Cost", "Conversions"],
                [[in_ticks(as_typed(r["item"], r["match"])) + (" (paused)" if r["status"] else ""), place_text(r["campaign"], r["ad_group"]), number_text(r["clicks"], ""),
                  money(r["cost"], unknown=""), number_text(r["conversions"], "")] for r in out], SHOWN, "changes.csv")
        if changes.get("moved"):
            lines.append(f"- Keywords that move to another ad group: {changes['moved']:,}. Google says: \"Reorganizing your account after "
                         "you've created several campaigns and ad groups wipes out all the valuable data you've accumulated, possibly "
                         "affecting how your ads perform.\"")
    lines += [f"- Negative taken out: {in_ticks(as_typed(r['text'], r['match']))} ({r['level']} level, {r['id']}). {r['why']}"
              for r in summary["removed"]]
    return lines + [""] + old_ads_lines(data, result)


def old_ads_lines(data: dict, result: dict) -> list[str]:
    """The ads and ad groups of the account that go on running until somebody pauses them."""
    ads = [r for r in result["changes"] if r["kind"] == "ad"]
    gone = [r for r in ads if r["change"] == "not in the plan"]
    if data["have"]["ads"]:
        lines = [f"- Enabled responsive search ads of the account: kept {len(ads) - len(gone):,}, not in the plan {len(gone):,}."]
    else:
        lines = ["- No ads file was given, so the ads of the account could not be compared. Every old ad goes on running until somebody "
                 "pauses it."]
    lines += [f"- {f['file']}: {types_note(f['other_ads'])}" for f in data["files"] if f.get("other_ads")] + [""]
    if gone:
        lines += ["Enabled ads of the account that are not in the plan. They go on running until somebody pauses them:", ""]
        lines += md_table(["Ad", "Place", "First headline"], [[r["id"], place_text(r["campaign"], r["ad_group"]), r["item"]]
                                                              for r in gone], SHOWN, "changes.csv")
    groups = [r for r in result["changes"] if r["kind"] == "ad group"]
    if groups:
        lines += ["Ad groups of the account that no ad group of the plan continues. They go on running until somebody pauses them:", ""]
        lines += md_table(["Ad group", "What the files say of it"], [[place_text(r["campaign"], r["ad_group"]), r["why"]] for r in groups],
                          SHOWN, "changes.csv")
    return lines


def how_to_put_in(data: dict, result: dict) -> list[str]:
    lines = ["## How to put it in", "",
             "- **By hand.** Type or paste the keywords and negatives as they stand under \"as typed\": `[x]` is exact match, `\"x\"` is "
             "phrase match, plain text is broad match.",
             "- **With Google Ads Editor.** Account, Import, From file, and choose editor-import.csv. Editor shows every change as a "
             "proposed change that you keep or reject. The file is untried, and nobody imported it. " + UNTRIED + " Look at every row among "
             "the proposed changes in the account, not only at the negatives. The preview before that shows up to 100 rows.",
             "- Google says that Editor uses default settings for a new campaign when it cannot read any in the file, and this file holds "
             "none. Set budget, bidding, location and language yourself before the campaign runs."]
    kept = len({(x["campaign"], x["ad_group"], x["ad"]) for x in result["lines"] if x["from_account"]})
    if kept:
        lines.append("- The 1 ad kept from the account is not in the import file. It is in the account already." if kept == 1 else
                     f"- The {kept:,} ads kept from the account are not in the import file. They are in the account already.")
    renamed = [f"{g['from']} is {place_text(g['campaign'], g['ad_group'])} in the plan" for g in result["groups"]
               if " > " in g["from"] and key(g["from"]) != key(place_text(g["campaign"], g["ad_group"]))]
    if renamed:
        lines.append("- Names that change: " + named(renamed) + ". Rename them in the account before you import. Otherwise the names in "
                     "the file fit nothing there, and what stays in the account, its ads included, is not in the new place.")
    if data["have"]["keywords"]:
        lines.append("- A keyword that moves stays in its old ad group, and a keyword whose match type changes stays there with its old "
                     "match type, until somebody pauses or removes it by hand. changes.csv lists both.")
    if data["mode"] == "account":
        lines.append("- The import file holds no row that pauses or removes anything. Do that by hand: pause the keywords, the ads and the ad "
                     "groups that are not in the plan, and remove the negatives that are taken out. What is not paused goes on running. "
                     "changes.csv lists all of them.")
        for kind, what in (("ad group", "Ad groups to pause, because no ad group of the plan continues them"),
                           ("ad", "Ads to pause, and before new ones go into the same ad group")):
            rows = [r for r in result["changes"] if r["kind"] == kind and r["change"] == "not in the plan"]
            if rows:
                names = (place_text(r["campaign"], r["ad_group"]) for r in rows) if kind == "ad group" else (
                    f"{r['id']} in {place_text(r['campaign'], r['ad_group'])}" for r in rows)
                lines.append(f"- {what}: {listing(names, f'changes.csv, where kind is {kind}')}.")
    return lines + [""]


def cmd_finalize(args) -> int:
    today = day(args.today, date.today())
    data = load_step(args.out, READ_FILE, "Run the read step first.")
    path = os.path.join(args.out, PLAN_FILE)
    raw, problems = load_json(path, "Correct the file, or run the read step again."), []
    plan = take_plan(raw, problems)
    checker = Checker(data, plan, problems)
    checker.check()
    if problems:
        raise InputProblem(f"{path} is not ready. {many(len(problems), 'problem')}:\n" + "\n".join(f"  - {p}" for p in problems)
                           + "\nNothing was written.")
    result = work_out(data, plan, checker)
    cautions = cautions_of(data, plan, checker, result)
    summary = plan_summary(data, plan, checker, result, cautions, today)
    paths = {n: os.path.join(args.out, n) for n in FINALIZE_FILES if n != "changes.csv" or data["mode"] == "account"}
    save_csv(paths["keywords.csv"], ({**k, **planner_figures(k["planner"]), "keyword": k["text"], "as_typed": as_typed(k["text"], k["match"])}
                                     for k in result["keywords"]), PLAN_KEYWORD_COLUMNS)
    save_csv(paths["negatives.csv"], ({**n, "negative": n["text"], "as_typed": as_typed(n["text"], n["match"])}
                                      for n in result["negatives"]), PLAN_NEGATIVE_COLUMNS)
    save_csv(paths["ad-lines.csv"], result["lines"], PLAN_LINE_COLUMNS)
    save_csv(paths["ad-groups.csv"], result["groups"], PLAN_GROUP_COLUMNS)
    if "changes.csv" in paths:
        save_csv(paths["changes.csv"], result["changes"], CHANGE_COLUMNS)
    save_csv(paths["editor-import.csv"], *editor_file(result))
    save_json(paths[FINAL_FILE], summary)
    save_text(paths["04_plan.md"], plan_markdown(data, plan, result, summary))
    print("Plan: " + ", ".join(f"{name.replace('_', ' ')} {n:,}" for name, n in summary["counts"].items()) + ".")
    print(f"Cautions: {len(cautions)}. They stand first in 04_plan.md.")
    print("Saved: " + ", ".join(paths.values()))
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

class Parser(argparse.ArgumentParser):
    """An argument parser whose complaints are one line, like every other problem."""

    def error(self, message):
        raise InputProblem(f"{self.prog}: {message}")


def build_parser() -> argparse.ArgumentParser:
    parser = Parser(description="Plan a Google Ads search campaign from the account's own files, and check the plan.")
    commands = parser.add_subparsers(dest="command", required=True)

    read = commands.add_parser("read", help="read the exports, lists and saved pages")
    read.add_argument("--out", required=True, metavar="DIR", help="folder for this run")
    read.add_argument("--search-terms", metavar="FILE", help="the search terms report")
    read.add_argument("--keywords", metavar="FILE", help="the keyword table of the account")
    read.add_argument("--negatives", metavar="FILE", help="the negative keywords table of the account")
    read.add_argument("--ads", metavar="FILE", help="the ads table of the account")
    read.add_argument("--editor", metavar="FILE", help="an export of Google Ads Editor")
    read.add_argument("--planner", metavar="FILE", help="a Keyword Planner download")
    for option, metavar, text in (("--list", "[LABEL=]FILE", "phrases of the user: .txt with one a line, or a table"),
                                  ("--page", "URL=FILE", "a landing page saved as text or HTML"),
                                  ("--claims", "FILE", "what the business may say, with its figures"),
                                  ("--brand", "WORD", "a word or phrase of the user's own name")):
        read.add_argument(option, nargs="+", action="append", default=[], metavar=metavar, help=text)
    read.add_argument("--previous", metavar="DIR", help="the folder of an earlier finalized run")
    read.add_argument("--force", action="store_true", help="use a folder that is not empty")

    count = commands.add_parser("count", help="count ad lines against Google's limits")
    count.add_argument("--kind", choices=tuple(LINE_LIMITS), help="the limit to count against")
    count.add_argument("text", nargs="+", metavar="TEXT")

    finalize = commands.add_parser("finalize", help="check 03_plan.json and write the plan")
    finalize.add_argument("--out", required=True, metavar="DIR", help="the folder of this run")
    for command in (read, finalize):
        command.add_argument("--today", metavar="YYYY-MM-DD", help="date to write into the files (default: today)")
    return parser


def main(argv: list[str] | None = None) -> int:
    try:
        args = build_parser().parse_args(argv)
        if args.command == "count":
            return cmd_count(args)
        if args.command == "finalize":
            return cmd_finalize(args)
        for name in ("list", "page", "claims", "brand"):
            setattr(args, name, [value for group in getattr(args, name) for value in group])
        return cmd_read(args)
    except InputProblem as e:
        print(str(e), file=sys.stderr)
        return 2
    except OSError as e:
        print(f"Could not read or write {e.filename or 'a file'}: {e.strerror or e}.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
