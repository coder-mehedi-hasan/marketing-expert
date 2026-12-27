#!/usr/bin/env python3
"""Social content calendar: a month of social posts planned from the user's own material, and checked afterwards.

  brief      Write the form the plan is built from, filled in where the tool can know
                                                -> 01_brief.template.json
  learn      Read files of past posts and compare each post with others on the same network
                                                -> 02_learn.json, 02_facts.md, posts.csv
  slots      Turn the filled brief into dated places for posts
                                                -> 03_slots.json, 03_slots.md, 03_calendar.template.json
  finalize   Check the written posts and write the files to work from
                                                -> 04_calendar.json, 04_summary.md, calendar.csv, assets.csv, calendar.ics
  review     After the month: compare the calendar with what was posted and how it did
                                                -> 05_review.json, 05_review.md, review.csv

Usage:
    python3 social_calendar.py brief --out social-january --platform linkedin --platform instagram
    python3 social_calendar.py learn --out social-january --posts linkedin=linkedin.xlsx --posts instagram=instagram.csv
    python3 social_calendar.py slots --out social-january
    python3 social_calendar.py finalize --out social-january
    python3 social_calendar.py review --out social-january --posts linkedin=linkedin-february.xlsx

The tool posts nothing, schedules nothing and makes no network request. It has no figures from other accounts, no list of
holidays and no opinion on the best hour. The script counts and checks. Choosing and writing is the agent's part.

Standard library only. Python 3.8+. No key needed.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import glob
import hashlib
import io
import json
import math
import os
import re
import statistics
import sys
import unicodedata
from collections import Counter
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import postsexport  # noqa: E402
from postsexport import FORMATS, InputProblem, platform_name  # noqa: E402

TOOL = "social-content-calendar"

# --- Planning. All of these are rules of thumb. ---
DEFAULT_WEEKS, MAX_WEEKS = 4, 13
MAX_PLATFORMS = 8                       # networks in one calendar; more cannot be written well by one person
MAX_SLOTS = 400                         # posts in one calendar
MANY_POSTS = 120                        # above this a warning says that the writing is best split
FLEX_DAYS = 2                           # days a post may stand outside its range when no place inside is free
LEAD_DAYS = 3                           # days a picture or video must be ready before its post
MIN_DAYS_SAME_ITEM = 14                 # days between two posts of one page on one network, for posts without a day of their own
MAX_PER_DAY = 1                         # posts a day on one network
EVERGREEN = 8                           # pages of a blog audit suggested for sharing again
EVERGREEN_REST_DAYS = 60                # a page shared by the last calendar rests this long
MORE_THAN_BEFORE = 1.5                  # times the past pace at which a planned pace gets a warning
EVEN_SPREAD = {1: "tue", 2: "tue thu", 3: "mon wed fri", 4: "mon tue thu fri", 5: "mon tue wed thu fri", 6: "mon tue wed thu fri sat",
               7: "mon tue wed thu fri sat sun"}

# --- Past posts. All of these are rules of thumb. ---
DEFAULT_DAYS = 90                       # days of past posts that are compared
SETTLE_DAYS = 3                         # a post younger than this at the export has not collected its results
MIN_SEEN_FOR_RATE = 100                 # below this one like moves the rate too much
KNOWN_SHARE = 0.8                       # a column is used for a network when at least this share of its posts has a value in it
HABIT_SHARE = 0.1                       # a weekday with this share of a network's posts is one the user posts on
MIN_GROUP = 5                           # a group, and the rest, need this many posts for a finding
MIN_POSTS_PLATFORM = 10                 # a network needs this many posts for any finding
ABOVE_INDEX, ABOVE_SHARE = 1.25, 0.6    # clearly above: median index, and share of posts that beat the network's median
BELOW_INDEX, BELOW_SHARE = 0.8, 0.4     # clearly below
MIN_LENGTH_SPREAD = 1.5                 # the longest third must start at this many times the end of the shortest, or length is not judged
OVERLAP_SHARE = 0.7                     # two clear groups that share this much of the smaller one may be one finding
NO_PILLAR_SHARE = 0.4                   # above this share of posts without a theme the words in the brief need work
TOP_SHARE, TOP_LEAST, TOP_MOST = 0.1, 3, 10
REPEAT_MIN_INDEX = 1.5                  # a past post this far above its network's median is worth saying again
REPEAT_MIN_AGE_DAYS = 60                # and it must be this old on the first day of the calendar
REPEAT_MOST = 10                        # for each network
FIRST_LINE = 120                        # letters of a first line kept in the lists

# --- Checking the written posts. Rules of thumb. ---
MIN_NEEDS_WORDS = 4
SAME_TEXT = 0.9                         # two texts this alike count as the same words
PILLAR_TOLERANCE = 10                   # points a theme may be off its share
FIGURE_ABOVE = 12                       # smaller numbers without a sign are not asked about
NEAR_LIMIT = 10                         # a Bluesky count this close to the limit should be checked in the app
EVENT_MINUTES = 15                      # length of an entry with a time in calendar.ics
SUMMARY_LETTERS = 60                    # letters of the first line in the title of a calendar entry

# --- Comparing the plan with what was posted. Rules of thumb. ---
MATCH_DAYS = 2
MATCH_TEXT = 0.6                        # texts at least this alike are the same post
UNPLANNED_INDEX = 1.5
BEST_SHOWN = 5

# --- Limits read on the networks' own pages on 2026-12-26. ---
# How each is counted: "x" weighted, "threads", "utf16", "graphemes" or "characters".
TEXT_LIMITS = {
    "x": (280, "x", "X's developer page on counting characters"),
    "linkedin": (3000, "characters", "LinkedIn's help page on posts"),
    "instagram": (2200, "characters", "Meta's developer reference for Instagram media"),
    "threads": (500, "threads", "Meta's developer page on Threads posts"),
    "tiktok": (2200, "utf16", "TikTok's reference for its posting API"),
    "youtube": (5000, "characters", "Google's YouTube Data API reference (videos)"),
    "pinterest": (800, "characters", "Pinterest's help page on Pin specs"),
    "bluesky": (300, "graphemes", "Bluesky's published post format"),
    "mastodon": (500, "characters", "Mastodon's documentation: the default"),
}
TIKTOK_PHOTO = (4000, "utf16", "TikTok's reference for its posting API (photo posts)")
TITLE_LIMITS = {"youtube": (100, "characters"), "pinterest": (100, "characters"), "tiktok": (90, "utf16")}
TITLE_NEEDED = ("youtube", "pinterest")
INSTAGRAM_HASHTAGS = 30                 # Meta's developer reference for Instagram media
INSTAGRAM_HASHTAGS_WARN = 5             # reported from Instagram's Help Center, not confirmed: a warning only
X_LINK, X_EMOJI = 23, 2                 # X's developer page: every link counts 23, every emoji 2
X_SINGLE = ((0, 4351), (8192, 8205), (8208, 8223), (8242, 8247))      # code points that count 1; all others count 2

GOALS = ("reach", "engagement", "clicks")
LINK_PLACES = ("in_post", "first_comment", "none")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
WEEKDAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
STATUSES = ("ready", "needs_input", "drop")
VIDEO_FORMATS = ("video", "short_video")
IMAGE_FORMATS = ("image", "carousel", "document")       # each counts as one piece of picture work
NO_ASSET_NEEDED = ("text", "link", "poll")
ALT_TEXT_FORMATS = ("image", "carousel", "video", "short_video")
NAMES = {"x": "X", "linkedin": "LinkedIn", "facebook": "Facebook", "instagram": "Instagram", "threads": "Threads", "tiktok": "TikTok",
         "youtube": "YouTube", "pinterest": "Pinterest", "bluesky": "Bluesky", "mastodon": "Mastodon", "google-business": "Google Business Profile"}

DATED_KINDS = ("new_page", "updated_page", "launch", "event", "offer", "moment")
KINDS = DATED_KINDS[:2] + ("evergreen",) + DATED_KINDS[2:] + ("idea", "repeat")
ROLES = ("launch", "second_angle", "update", "reshare", "idea", "teaser", "reminder", "day", "follow_up", "announce", "recap", "open", "last_call",
         "moment", "repeat", "original")

TEMPLATE, BRIEF = "01_brief.template.json", "01_brief.json"
LEARN, FACTS = "02_learn.json", "02_facts.md"
SLOTS, SLOTS_MD, CALENDAR_TEMPLATE, CALENDAR_IN = "03_slots.json", "03_slots.md", "03_calendar.template.json", "03_calendar.json"
CALENDAR, SUMMARY = "04_calendar.json", "04_summary.md"
REVIEW, REVIEW_MD = "05_review.json", "05_review.md"

HOW_TO_FILL_BRIEF = [
    "Fill this in with the user and save it as 01_brief.json. Every date is written 2027-01-31. The list checks may stay: it is not read.",
    "goal: reach, engagement or clicks. The result the user steers by.",
    "voice: how the brand sounds, and words it never uses.",
    "facts: a list of statements the user confirmed, such as prices, figures and dates. Posts may state these as fact, and what the notes of an item say.",
    "platforms: one entry for each network. name, and posts_per_week: what the user can really make. weekdays: optional, such as [\"tue\", \"thu\"]. "
    "time: optional, HH:MM, the user's own choice. formats: optional weights such as {\"image\": 2, \"video\": 1}, with the names " + ", ".join(FORMATS)
    + ". links: in_post, first_comment or none, as the user does it. max_chars and hashtags_max: optional limits of the user. note: free.",
    "pillars: the themes. name, share in percent (all shares add up to 100), about in one line, words: a list of words that mark the theme in past posts.",
    "promo.max_share: optional, the highest percent of posts that sell.",
    "capacity: videos_per_week and images_per_week that can be made (null when unknown), lead_days: days a picture or video must be ready before its post.",
    "avoid_dates: days with no posts. rules: min_days_same_item, and max_per_day for each network.",
    "items: what the posts are about. kind: " + ", ".join(KINDS) + ". Give each a pillar. platforms: a list of networks, empty for all of them. "
    "promo: true when the posts sell. notes: what may be said, and what is still open. repeat needs post, an id from 02_learn.json. "
    "evergreen needs the url of its page. idea is a post without a page and without a day. offer needs end_date. Delete an item that should get no posts. carried: true marks what came from the last calendar: keep it or delete it."]
HOW_TO_FILL_CALENDAR = [
    "Save this as 03_calendar.json with every entry filled in. Leave slots_id, slot, platform, role and item as they are.",
    "status: ready (can go out as it is), needs_input (something is missing; say what in needs, in " + str(MIN_NEEDS_WORDS)
    + " words or more) or drop (say why in note).",
    "date, time, format and pillar may be changed. The change is recorded.",
    "text: the words of the post. title: only for YouTube and Pinterest, and allowed for a TikTok photo post.",
    "link: the address the post points to. It comes filled in from the item. A post that should carry no link gets an empty link. Where links go in the post, put it into the text as well. link_pending: true while the page has no address yet.",
    "first_comment: the text of the first comment, with the link, where links go there.",
    "hashtags: a list. They are put after the text, with an empty line between.",
    "asset: the picture, video or document to make, described in one line. Write none when there is none. asset_id: give two posts the same id when they "
    "use the same asset. alt_text: what the picture shows, for people who cannot see it.",
    "promo: true when the post sells.",
    "extra_posts: posts that have no slot, with the same fields and date, platform, format, pillar and role."]

POST_COLUMNS = ["id", "network", "date", "time", "weekday", "format", "pillar", "impressions", "reach", "views", "likes", "comments", "shares", "saves",
                "clicks", "engagements", "follows", "seen", "seen_from", "interactions", "interactions_from", "rate", "index", "in_period", "settled",
                "link_in_text", "question", "hashtags", "chars", "first_line", "permalink", "index_all"]
CALENDAR_COLUMNS = ["date", "weekday", "time", "week", "platform", "format", "pillar", "role", "status", "item", "item_title", "title", "post_text",
                    "link", "link_pending", "first_comment", "hashtags", "asset_id", "asset", "alt_text", "chars", "max_chars", "promo", "needs", "note",
                    "slot"]
ASSET_COLUMNS = ["asset_id", "format", "asset", "alt_text", "first_used", "due", "posts", "platforms", "slots"]
REVIEW_COLUMNS = ["slot", "platform", "planned_date", "status", "what_changed", "posted_date", "format", "pillar", "role", "item_title", "first_line",
                  "similarity", "seen", "interactions", "rate", "clicks", "index", "post_first_line", "permalink"]
ITEM_COLUMNS = ("kind", "title", "url", "date", "end_date", "pillar", "platforms", "promo", "notes")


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
        raise InputProblem(f"{path} is not valid JSON: {e}. Correct that place and run the step again.") from None


def save_text(path: str, text: str) -> None:
    """Write the whole file or nothing."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8", errors="replace", newline="") as f:
        f.write(text)
    os.replace(path + ".part", path)


def save_json(path: str, data) -> None:
    save_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


FORMULA_MARKS = ("=", "+", "-", "@")


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, list):
        value = "; ".join(map(str, value))
    # A text from a file must not run as a formula in the user's spreadsheet.
    return "'" + value if isinstance(value, str) and value[:1] in FORMULA_MARKS else value


def save_csv(path: str, rows, columns: list[str]) -> None:
    """UTF-8 with the mark that makes Excel read accents correctly."""
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns)
    writer.writerows([_cell(row.get(column)) for column in columns] for row in rows)
    save_text(path, "\ufeff" + out.getvalue())


def to_day(text, what: str) -> date:
    found = as_day(text)
    if found is None:
        raise InputProblem(f"{what} {text} is not a date. Write it as 2027-01-31.")
    return found


def as_day(text) -> date | None:
    """A date written 2027-01-31, or None."""
    if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text.strip()):
        return None
    try:
        return date.fromisoformat(text.strip())
    except ValueError:
        return None


def is_clock(text) -> bool:
    return isinstance(text, str) and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", text) is not None


def plus(day: date, days: int) -> date:
    return day + timedelta(days=days)


def collapse(text) -> str:
    return " ".join(str("" if text is None else text).split())


def shorten(text, most: int) -> str:
    """The text on one line, cut between two words when it is longer than `most`."""
    text = collapse(text)
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0].rstrip(" ,;:.") + " ..."


def first_line(text: str, most: int = FIRST_LINE) -> str:
    return shorten(next((line for line in (text or "").splitlines() if line.strip()), ""), most)


def many(n, one: str, more: str | None = None) -> str:
    """"1 post", "1,200 posts"."""
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def listed(names) -> str:
    """"a", "a and b", "a, b and c"."""
    names = list(names)
    return ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1] if names else ""


def net(platform: str) -> str:
    return NAMES.get(platform, platform)


def said(value: str) -> str:
    """"short_video" as "short video"."""
    return str(value or "").replace("_", " ")


def an(words: str) -> str:
    """"an event", "a launch"."""
    return ("an " if words[:1].lower() in "aeiou" else "a ") + words


def a_post(fmt: str) -> str:
    return "a post in another format" if fmt == "other" else an(said(fmt)) + " post"


def md(text) -> str:
    """Text from a file, printed as it is: it cannot break a table or turn into a link or a tag."""
    return re.sub(r"([|\[\]`*])", r"\\\1", collapse(text)).replace("<", "&lt;")


def md_table(headers: list[str], rows: list[list]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    return lines + ["| " + " | ".join(md(c) for c in row) + " |" for row in rows]


def bullets(lines, none: str = "None.") -> list[str]:
    return [f"- {line}" for line in lines] or [none]


def num(value, digits: int = 0) -> str:
    """A number for a table. An unknown one is "unknown", never 0."""
    if value is None:
        return "unknown"
    return f"{value:,.{digits}f}" if digits else f"{value:,.0f}"


def percent(value, digits: int = 1) -> str:
    return "unknown" if value is None else f"{value * 100:.{digits}f}%"


def refuse(what: str, problems: list[str]) -> InputProblem:
    count = many(len(problems), "problem")
    return InputProblem(f"{what} has {count}. Nothing was written. Correct {'it' if len(problems) == 1 else 'them all'} and run the step again:\n"
                        + "\n".join(f"  - {p}" for p in problems))


def largest_remainder(total: int, weights: dict) -> dict:
    """`total` whole pieces shared out by weight. What is left after rounding down goes to the largest remainders, then by order."""
    whole = sum(weights.values())
    if total <= 0 or whole <= 0:
        return {name: 0 for name in weights}
    exact = {name: total * w / whole for name, w in weights.items()}
    shares = {name: int(math.floor(value + 1e-9)) for name, value in exact.items()}
    order = sorted(weights, key=lambda name: (-round(exact[name] - shares[name], 9), list(weights).index(name)))
    for name in order[:total - sum(shares.values())]:
        shares[name] += 1
    return shares


def median(values):
    values = [v for v in values if v is not None]
    return statistics.median(values) if values else None


# ---------------------------------------------------------------------------
# Texts: links, hashtags, length, likeness
# ---------------------------------------------------------------------------

LINK_RE = re.compile(r"(?:https?://|\bwww\.)[^\s<>\"\u201c\u201d]+", re.IGNORECASE)
LINK_END = ".,;:!?)]}'\u2019\u2026"
HASHTAG_RE = re.compile(r"(?<![\w&/#])#(\w*[^\W\d]\w*)")
SKIN = "\U0001F3FB-\U0001F3FF"
# The tool's own test for an emoji. It is close to what the networks use, and it is not their code.
PICTURE = ("[\U0001F000-\U0001F1E5\U0001F200-\U0001F3FA\U0001F400-\U0001FAFF\u231a\u231b\u23e9-\u23f3\u23f8-\u23fa\u25fd\u25fe\u2600-\u27bf"
           "\u2b05-\u2b07\u2b1b\u2b1c\u2b50\u2b55]")
MARKED_PICTURE = "[\u00a9\u00ae\u203c-\u3299]\ufe0f"
ONE_PICTURE = f"(?:{MARKED_PICTURE}|{PICTURE}\ufe0f?)[{SKIN}]?"
EMOJI_RE = re.compile("[\U0001F1E6-\U0001F1FF]{2}|[0-9#*]\ufe0f?\u20e3|" + f"{ONE_PICTURE}(?:[\U000E0020-\U000E007F]+|(?:\u200d{ONE_PICTURE})*)")


def links_in(text: str) -> list[str]:
    return [m.group().rstrip(LINK_END) for m in LINK_RE.finditer(text or "")]


def without_links(text: str) -> str:
    """The text with each link cut out. The full stop after a link stays."""
    return LINK_RE.sub(lambda m: " " + m.group()[len(m.group().rstrip(LINK_END)):], text or "")


def hashtags_in(text: str) -> list[str]:
    return HASHTAG_RE.findall(without_links(text))


def x_length(text: str) -> int:
    """X's weighted count: NFC first, a link 23, an emoji 2, a character in the four ranges 1, any other 2."""
    text = unicodedata.normalize("NFC", text)
    total = X_LINK * len(links_in(text))
    text = LINK_RE.sub(lambda m: m.group()[len(m.group().rstrip(LINK_END)):], text)
    total += X_EMOJI * len(EMOJI_RE.findall(text))
    return total + sum(1 if any(low <= ord(c) <= high for low, high in X_SINGLE) else 2 for c in EMOJI_RE.sub("", text))


def threads_length(text: str) -> int:
    """An emoji counts as its number of UTF-8 bytes, any other character as 1."""
    return sum(len(e.encode("utf-8")) for e in EMOJI_RE.findall(text)) + len(EMOJI_RE.sub("", text))


def utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def grapheme_length(text: str) -> int:
    """About how many characters a reader sees. An approximation with the standard library, not Unicode's full rule."""
    count, joined, flag = 0, False, False
    for c in text.replace("\r\n", "\n"):
        letter_of_flag = "\U0001F1E6" <= c <= "\U0001F1FF"
        extends = (unicodedata.category(c)[0] == "M" or "\U0001F3FB" <= c <= "\U0001F3FF" or "\U000E0020" <= c <= "\U000E007F" or c == "\u200d")
        if not (extends or joined or (letter_of_flag and flag)):
            count += 1
            flag = letter_of_flag
        else:
            flag = False
        joined = c == "\u200d"
    return count


COUNTERS = {"x": x_length, "threads": threads_length, "utf16": utf16_length, "graphemes": grapheme_length, "characters": len}


def limit_for(platform: dict, fmt: str | None) -> tuple[int | None, str, str]:
    """(limit or None, how the text is counted, where the limit comes from) for the text of a post."""
    name = platform["name"]
    known = TIKTOK_PHOTO if name == "tiktok" and fmt in ("image", "carousel") else TEXT_LIMITS.get(name)
    if platform.get("max_chars"):
        return platform["max_chars"], known[1] if known else "characters", "your brief"
    return known if known else (None, "characters", "no limit known")


def post_text(text: str, hashtags: list[str]) -> str:
    """What goes out: the text, then an empty line and the hashtags."""
    return text.strip() + ("\n\n" if text.strip() else "") + " ".join(hashtags) if hashtags else text.strip()


def text_words(text: str) -> list[str]:
    """The words that are compared: no links, no hashtags, no case and no marks."""
    text = HASHTAG_RE.sub(" ", without_links(text))
    return re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold().replace("\u2019", "").replace("'", ""))


def likeness(a: list[str], b: list[str], floor: float = 0.0) -> float:
    """How alike two lists of words are, 0 to 1. Below `floor` it returns 0 early, because the full comparison is slow."""
    if not a or not b:
        return 0.0
    both = len(a) + len(b)
    if 2 * min(len(a), len(b)) / both < floor or 2 * sum((Counter(a) & Counter(b)).values()) / both < floor:
        return 0.0
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def link_key(url: str) -> str:
    """The same for addresses that differ in http or https, www., a slash at the end and tracking tags."""
    base, _, query = (url or "").strip().partition("#")[0].partition("?")
    kept = [p for p in query.split("&") if p and not re.match(r"(?:utm_\w+|fbclid|gclid)=", p)]
    return re.sub(r"^(?:https?://)?(?:www\.)?", "", base.lower()).rstrip("/") + ("?" + "&".join(kept) if kept else "")


def is_this_machine(url: str) -> bool:
    """An address that only opens on one computer, such as a test copy of a site."""
    return re.match(r"https?://(?:localhost|127\.[\d.]+|0\.0\.0\.0|\[::1\]|[^/:]+\.(?:localhost|test|local))(?::\d+)?(?:/|$)", url or "", re.IGNORECASE) is not None


def is_web_address(text) -> bool:
    return isinstance(text, str) and re.fullmatch(r"https?://[^\s/]+(?:/\S*)?", text) is not None


FOLD_LETTERS = 4                        # letters that must be left when -ing, -ed or a final -e is taken off a word


def fold(word: str) -> str:
    """A word without a possessive, a plural -s or -es, -ing, -ed and a final -e, so "descale" and "descaling" meet.

    Deliberately crude. "grind" and "grinder" stay apart, which the themes of a shop often need.
    """
    word = re.sub(r"'s$", "", word)
    word = re.sub(r"(?<=\w)(ss|x|ch|sh)es$", r"\1", word)
    word = re.sub(r"(?<=\w\w)([^s])s$", r"\1", word)
    word = re.sub(r"(?<=\w{%d})(ing|ed)$" % FOLD_LETTERS, "", word)
    return re.sub(r"(?<=\w{%d})e$" % FOLD_LETTERS, "", word)


def folded(text: str) -> str:
    words = re.findall(r"[\w']+", unicodedata.normalize("NFKC", text or "").lower().replace("\u2019", "'"))
    return " " + " ".join(fold(w) for w in words) + " "


def pillar_of(text: str, pillars: list[dict]) -> tuple[str, str]:
    """(theme, "") or ("", why there is none). The theme with the most distinct words of its own in the text wins."""
    if not text:
        return "", "no text"
    line = folded(without_links(text).replace("#", " "))
    hits = {p["name"]: len({folded(w) for w in p["words"] if folded(w).strip() and folded(w) in line}) for p in pillars}
    best = max(hits.values(), default=0)
    if not best:
        return "", "no hit"
    leaders = [name for name, n in hits.items() if n == best]
    return (leaders[0], "") if len(leaders) == 1 else ("", "tie")


# ---------------------------------------------------------------------------
# The brief
# ---------------------------------------------------------------------------

BRIEF_KEYS = ("window", "goal", "voice", "facts", "platforms", "pillars", "promo", "capacity", "avoid_dates", "rules", "items")
BRIEF_NOTES = ("tool", "made_on", "how_to_fill", "checks")
PLATFORM_KEYS = ("name", "posts_per_week", "weekdays", "time", "formats", "links", "max_chars", "hashtags_max", "note")
PILLAR_KEYS = ("name", "share", "about", "words")
ITEM_KEYS = ("id", "kind", "title", "url", "date", "end_date", "pillar", "platforms", "promo", "notes", "source", "post", "carried", "carried_text")


class Checker:
    """Collects every problem of a filled file, so the user reads them once."""

    def __init__(self):
        self.problems: list[str] = []

    def add(self, where: str, problem: str) -> None:
        self.problems.append(f"{where}: {problem}")

    def known(self, raw: dict, keys, where: str) -> None:
        for key in raw:
            if key not in keys:
                self.add(where, f"there is no field {key!r}. The fields are {', '.join(keys)}")

    def table(self, raw, key: str, where: str) -> dict:
        value = raw.get(key)
        if value is None:
            return {}
        if not isinstance(value, dict):
            self.add(where, "must be an object in curly brackets, as in the template")
            return {}
        return value

    def rows(self, raw, key: str) -> list[dict]:
        value = raw.get(key)
        if value is None:
            return []
        if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
            self.add(key, "must be a list of objects, as in the template")
            return []
        return value

    def words(self, value, where: str) -> list[str]:
        if value in (None, ""):
            return []
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            self.add(where, 'must be a list of texts, such as ["one", "two"]')
            return []
        return [collapse(v) for v in value if v.strip()]

    def text(self, value, where: str) -> str:
        if value is None:
            return ""
        if not isinstance(value, str):
            self.add(where, "must be a text in quotes")
            return ""
        return value.strip()

    def whole(self, value, where: str, least: int, most: int | None = None, default=None):
        """A whole number, or `default` when the field is left empty."""
        if value in (None, ""):
            return default
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value) or value < least or (most is not None and value > most):
            self.add(where, f"{value!r} must be a whole number from {least}" + (f" to {most}" if most is not None else " up"))
            return default
        return int(value)

    def share(self, value, where: str):
        if value in (None, ""):
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 100:
            self.add(where, f"{value!r} must be a percent from 0 to 100")
            return None
        return value

    def flag(self, value, where: str) -> bool:
        if value in (None, ""):
            return False
        if not isinstance(value, bool):
            self.add(where, "must be true or false, without quotes")
            return False
        return value


def check_platform(raw: dict, number: int, rules: dict, c: Checker) -> dict:
    name = platform_name(raw.get("name") or "") if isinstance(raw.get("name"), str) else ""
    where = f"platforms, {name or 'entry ' + str(number)}"
    c.known(raw, PLATFORM_KEYS, where)
    if not name:
        c.add(where, "name is missing. Write the network, such as linkedin")
    per_week = c.whole(raw.get("posts_per_week"), f"{where}, posts_per_week", 1)
    if raw.get("posts_per_week") in (None, ""):
        c.add(where, "posts_per_week is missing. Ask the user how many posts a week they can really make")
    weekdays = []
    for word in c.words(raw.get("weekdays"), f"{where}, weekdays"):
        if word.lower()[:3] in WEEKDAYS and (len(word) == 3 or word.capitalize() in WEEKDAY_NAMES):
            weekdays.append(word.lower()[:3])
        else:
            c.add(where, f"weekdays holds {word!r}. Use {', '.join(WEEKDAYS)}")
    weekdays = [d for d in WEEKDAYS if d in weekdays]
    room = (len(weekdays) or 7) * rules["max_per_day"]
    if per_week and per_week > room:
        c.add(where, f"{per_week} posts a week do not fit on {many(len(weekdays) or 7, 'weekday')} with {rules['max_per_day']} a day. Lower posts_per_week, "
                     "add weekdays, or raise rules.max_per_day")
    time = c.text(raw.get("time"), f"{where}, time")
    if time and not is_clock(time):
        c.add(where, f"time {time!r} is not a time. Write it as 09:30, or leave it empty")
    formats = {}
    for fmt, weight in c.table(raw, "formats", f"{where}, formats").items():
        if fmt not in FORMATS:
            c.add(where, f"formats holds {fmt!r}. Use {', '.join(FORMATS)}")
        elif isinstance(weight, bool) or not isinstance(weight, (int, float)) or weight < 0:
            c.add(where, f"the weight of {fmt} must be a number of 0 or more")
        elif weight:
            formats[fmt] = weight
    links = c.text(raw.get("links"), f"{where}, links")
    if links not in LINK_PLACES:
        c.add(where, f"links must be one of {', '.join(LINK_PLACES)}. Ask the user where links go on this network")
    return {"name": name, "posts_per_week": per_week or 0, "weekdays": weekdays, "time": time, "formats": formats, "links": links,
            "max_chars": c.whole(raw.get("max_chars"), f"{where}, max_chars", 1), "hashtags_max": c.whole(raw.get("hashtags_max"), f"{where}, hashtags_max", 0),
            "note": c.text(raw.get("note"), f"{where}, note")}


def check_item(raw: dict, number: int, brief: dict, past: dict | None, c: Checker) -> dict:
    """`past` holds the past posts of learn by id, or None when there are none."""
    item_id = raw.get("id") if isinstance(raw.get("id"), str) else ""
    where = f"items, {item_id or 'entry ' + str(number)}"
    c.known(raw, ITEM_KEYS, where)
    if not item_id:
        c.add(where, "id is missing. Give each item a short id of its own, such as i07")
    kind, title = c.text(raw.get("kind"), f"{where}, kind"), c.text(raw.get("title"), f"{where}, title")
    if kind not in KINDS:
        c.add(where, f"kind {kind!r} is unknown. Use one of {', '.join(KINDS)}")
    if not title:
        c.add(where, "title is missing")
    days = {}
    for key in ("date", "end_date"):
        value = raw.get(key)
        days[key] = "" if value in (None, "") else value
        if days[key] and as_day(value) is None:
            c.add(where, f"{key} {value!r} is not a date. Write it as 2027-01-31")
            days[key] = "?"
    if kind in DATED_KINDS and not days["date"]:
        c.add(where, f"{an(kind)} needs a date")
    if kind == "offer" and not days["end_date"]:
        c.add(where, "an offer needs an end_date")
    if as_day(days["date"]) and as_day(days["end_date"]) and days["end_date"] < days["date"]:
        c.add(where, f"end_date {days['end_date']} is before date {days['date']}")
    pillar = c.text(raw.get("pillar"), f"{where}, pillar")
    names = [p["name"] for p in brief["pillars"]]
    if names and not pillar:
        c.add(where, f"pillar is missing. Use one of {', '.join(names)}")
    elif pillar and pillar not in names:
        c.add(where, f"the pillar {pillar!r} is not in the brief. It has {', '.join(names) or 'none'}")
    ours = [p["name"] for p in brief["platforms"]]
    platforms = [platform_name(p) for p in c.words(raw.get("platforms"), f"{where}, platforms")]
    for name in platforms:
        if name not in ours:
            c.add(where, f"the network {name} is not among the platforms of the brief")
    url = c.text(raw.get("url"), f"{where}, url")
    if url and not is_web_address(url):
        c.add(where, f"url {url!r} is not a web address. Start it with https://, or leave it empty")
    carried = c.flag(raw.get("carried"), f"{where}, carried")
    if kind == "evergreen" and not url:
        c.add(where, "an evergreen page needs its url. Give the public address, or delete the item. For a post without a page use the kind idea")
    post = c.text(raw.get("post"), f"{where}, post")
    if kind == "repeat":
        old = (past or {}).get(post)
        if past is None:
            c.add(where, f"a repeat needs {LEARN}. Run learn first, or delete the item")
        elif old is None:
            c.add(where, f"post {post!r} is not in {LEARN}. Copy an id such as p0012 from {FACTS}")
        elif old["platform"] not in ours:
            c.add(where, f"the past post {post} ran on {old['platform']}, which is not among the platforms of the brief")
        else:
            platforms = [old["platform"]]
    return {"id": item_id, "kind": kind, "title": title, "url": url, **days, "pillar": pillar, "platforms": list(dict.fromkeys(platforms)),
            "promo": c.flag(raw.get("promo"), f"{where}, promo"), "notes": c.text(raw.get("notes"), f"{where}, notes"),
            "source": c.text(raw.get("source"), f"{where}, source"), "post": post, "carried": carried,
            "carried_text": c.text(raw.get("carried_text"), f"{where}, carried_text")}


def check_brief(raw, past: dict | None) -> tuple[dict, list[str]]:
    """(the brief with every field in place, problems)."""
    c = Checker()
    if not isinstance(raw, dict):
        return {}, ["the file must hold one object in curly brackets, as in the template"]
    c.known(raw, BRIEF_KEYS + BRIEF_NOTES, "the brief")
    for key in ("window", "platforms"):
        if not raw.get(key):
            c.add(key, "is missing")
    window = c.table(raw, "window", "window")
    c.known(window, ("start", "weeks"), "window")
    start = as_day(window.get("start"))
    if window and start is None:
        c.add("window, start", f"{window.get('start')!r} is not a date. Write it as 2027-01-31")
    weeks = c.whole(window.get("weeks"), "window, weeks", 1, MAX_WEEKS)
    if window and window.get("weeks") in (None, ""):
        c.add("window, weeks", "is missing")
    goal = c.text(raw.get("goal"), "goal") or "engagement"
    if goal not in GOALS:
        c.add("goal", f"{goal!r} must be one of {', '.join(GOALS)}")
    given = c.table(raw, "rules", "rules")
    c.known(given, ("min_days_same_item", "max_per_day"), "rules")
    rules = {"min_days_same_item": c.whole(given.get("min_days_same_item"), "rules, min_days_same_item", 0, None, MIN_DAYS_SAME_ITEM),
             "max_per_day": c.whole(given.get("max_per_day"), "rules, max_per_day", 1, None, MAX_PER_DAY)}
    platforms = [check_platform(p, n, rules, c) for n, p in enumerate(c.rows(raw, "platforms"), 1)]
    for name, n in Counter(p["name"] for p in platforms if p["name"]).items():
        if n > 1:
            c.add("platforms", f"{name} is listed {n} times. Keep one entry")
    if len(platforms) > MAX_PLATFORMS:
        c.add("platforms", f"{len(platforms)} networks are more than the {MAX_PLATFORMS} one calendar takes. Choose the ones that matter, or make two calendars")
    pillars = []
    for number, p in enumerate(c.rows(raw, "pillars"), 1):
        where = f"pillars, {p.get('name') or 'entry ' + str(number)}"
        c.known(p, PILLAR_KEYS, where)
        entry = {"name": c.text(p.get("name"), f"{where}, name"), "share": c.share(p.get("share"), f"{where}, share"),
                 "about": c.text(p.get("about"), f"{where}, about"), "words": c.words(p.get("words"), f"{where}, words")}
        if not entry["name"]:
            c.add(where, "name is missing")
        if p.get("share") in (None, ""):
            c.add(where, "share is missing. Give a percent")
        pillars.append(entry)
    for name, n in Counter(p["name"] for p in pillars if p["name"]).items():
        if n > 1:
            c.add("pillars", f"{name!r} is listed {n} times. Keep one entry")
    total = sum(p["share"] or 0 for p in pillars)
    if pillars and abs(total - 100) > 0.01:
        c.add("pillars", f"the shares add up to {total:g}, not 100. Change them until they do")
    promo, capacity = c.table(raw, "promo", "promo"), c.table(raw, "capacity", "capacity")
    c.known(promo, ("max_share",), "promo")
    c.known(capacity, ("videos_per_week", "images_per_week", "lead_days"), "capacity")
    avoid = c.words(raw.get("avoid_dates"), "avoid_dates")
    for text in avoid:
        if as_day(text) is None:
            c.add("avoid_dates", f"{text!r} is not a date. Write it as 2027-01-31")
    brief = {"window": {"start": start.isoformat() if start else "", "weeks": weeks or 1}, "goal": goal, "voice": c.text(raw.get("voice"), "voice"),
             "facts": c.words(raw.get("facts"), "facts"), "platforms": platforms, "pillars": pillars,
             "promo": {"max_share": c.share(promo.get("max_share"), "promo, max_share")},
             "capacity": {"videos_per_week": c.whole(capacity.get("videos_per_week"), "capacity, videos_per_week", 0),
                          "images_per_week": c.whole(capacity.get("images_per_week"), "capacity, images_per_week", 0),
                          "lead_days": c.whole(capacity.get("lead_days"), "capacity, lead_days", 0, None, LEAD_DAYS)},
             "avoid_dates": sorted(set(avoid)), "rules": rules}
    brief["items"] = [check_item(i, n, brief, past, c) for n, i in enumerate(c.rows(raw, "items"), 1)]
    for name, n in Counter(i["id"] for i in brief["items"] if i["id"]).items():
        if n > 1:
            c.add("items", f"the id {name} is used {n} times. Give each item its own")
    posts = sum(p["posts_per_week"] for p in platforms) * (weeks or 1)
    if posts > MAX_SLOTS:
        c.add("the brief", f"it asks for {posts} posts, and one calendar takes {MAX_SLOTS}. Take fewer weeks or fewer posts a week")
    return brief, c.problems


def window_of(brief: dict) -> tuple[date, date]:
    start = date.fromisoformat(brief["window"]["start"])
    return start, plus(start, brief["window"]["weeks"] * 7 - 1)


# ---------------------------------------------------------------------------
# What each kind of item becomes
# ---------------------------------------------------------------------------

def item_steps(item: dict) -> list[dict]:
    """The posts one item asks for on each network. The sequences are rules of thumb.

    first and last are the days on which the post may stand. floor and ceiling hold when a place outside the range is taken:
    a reminder never comes after its event, and a recap never before.
    """
    kind = item["kind"]
    if kind == "evergreen":
        return [{"role": "reshare", "first": None}]
    if kind == "idea":
        return [{"role": "idea", "first": None}]
    if kind == "repeat":
        return [{"role": "repeat", "first": None}]
    day = date.fromisoformat(item["date"])

    def exact(role, when, slides=False):
        return {"role": role, "first": when, "last": when, "exact": True, "slides": slides}

    def between(role, first, last, floor=None, ceiling=None):
        return {"role": role, "first": plus(day, first), "last": plus(day, last), "exact": False,
                "floor": None if floor is None else plus(day, floor), "ceiling": None if ceiling is None else plus(day, ceiling)}

    if kind == "new_page":
        return [exact("launch", day, slides=True), between("second_angle", 3, 7, floor=1)]
    if kind == "updated_page":
        return [between("update", 0, 3, floor=0)]
    if kind == "launch":
        return [between("teaser", -7, -3, ceiling=-2), between("reminder", -1, -1, ceiling=-1), exact("day", day), between("follow_up", 2, 5, floor=1)]
    if kind == "event":
        return [between("announce", -14, -8, ceiling=-3), between("reminder", -2, -1, ceiling=-1), exact("day", day), between("recap", 1, 3, floor=1)]
    if kind == "offer":
        end = date.fromisoformat(item["end_date"])
        length = (end - day).days
        steps = [exact("open", day)]
        if length + 1 > 7:
            steps.append(between("reminder", length // 2, length // 2, floor=1, ceiling=length - 1))
        return steps + ([exact("last_call", end)] if length else [])
    return [exact("moment", day)]


def reaches(item: dict, start: date, end: date) -> bool:
    """Whether a post of a dated item can fall inside the window."""
    return any(step["first"] <= end and step["last"] >= start for step in item_steps(item))


# ---------------------------------------------------------------------------
# Step 1: brief
# ---------------------------------------------------------------------------

def new_item(kind: str, title: str, source: str, **more) -> dict:
    return {"id": "", "kind": kind, "title": collapse(title), "url": "", "date": "", "end_date": "", "pillar": "", "platforms": [], "promo": False,
            "notes": "", "source": source, "post": "", **more}


def read_plan(folder: str, option: str, name: str, tool: str, needed: tuple) -> list[dict]:
    """The rows of a finished plan of another tool."""
    path = os.path.join(folder, name)
    if not os.path.isfile(path):
        raise InputProblem(f"{option} {folder} holds no {name}. Give the run folder of a finalized {tool}, or leave the option out.")
    with open(path, "rb") as f:
        rows = list(csv.DictReader(io.StringIO(postsexport.decode(f.read()), newline="")))
    if rows and any(column not in rows[0] for column in needed):
        missing = [column for column in needed if column not in rows[0]]
        raise InputProblem(f"{path} has no column {listed(missing)}. Is it the plan of {tool}?")
    # A sheet of these tools puts an apostrophe in front of a text that could run as a formula. It is not part of the text.
    return [{k: v[1:] if v[:1] == "'" and v[1:2] in FORMULA_MARKS else v for k, v in row.items() if k and isinstance(v, str)} for row in rows]


def site_title(title: str) -> str:
    """A page title without the name of the site at its end: "Descaling | Example Shop" is "Descaling"."""
    return re.sub(r"\s+[|\u00b7]\s+[^|\u00b7]+$", "", title)


def plan_notes(row: dict, said_there: str) -> str:
    """The notes of an item from a plan: what the plan says, whether the user confirmed it, and which file to read before writing."""
    notes = collapse(said_there)
    if notes and row.get("angle_confirmed", "").lower() in ("false", "no", "0"):
        notes = notes.rstrip(". ") + ". (The owner has not confirmed this yet. Ask before a post says it.)"
    return notes + (f" Read before writing: {row['brief'].strip()} in the folder of the plan." if row.get("brief", "").strip() else "")


def from_plan(rows: list[dict], source: str, column: str, kinds: dict[str, str], make) -> tuple[list[dict], int]:
    """(items, rows that lead to a page and have no date)."""
    items, undated = [], 0
    for number, row in enumerate(rows, 1):
        kind = kinds.get(row[column].strip())
        if not kind:
            continue
        if as_day(row.get("ends_on")) is None:
            undated += 1
            continue
        items.append(new_item(kind, date=row["ends_on"].strip(), source=f"{source}, row {number}", **make(row, kind)))
    return items, undated


def read_user_items(path: str) -> list[dict]:
    """The user's own list, a CSV or a JSON list. Every problem is named at once."""
    if not os.path.isfile(path):
        raise InputProblem(f"--items: there is no file {path}. Check its name.")
    if path.lower().endswith(".json"):
        rows = load_json(path, "")
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise InputProblem(f"{path} must hold a list of items in square brackets.")
    else:
        with open(path, "rb") as f:
            text = postsexport.decode(f.read())
        head = text.lstrip().splitlines()[0] if text.strip() else ""
        rows = list(csv.DictReader(io.StringIO(text.lstrip(), newline=""), delimiter=max(",;\t", key=head.count)))
    c, items = Checker(), []
    for number, raw in enumerate(rows, 1):
        where = f"item {number}"
        row = {collapse(k).lower().replace(" ", "_"): v for k, v in raw.items() if k}
        c.known(row, ITEM_COLUMNS, where)
        text = {k: collapse(row.get(k)) for k in ITEM_COLUMNS if not isinstance(row.get(k), (list, bool))}
        if not any(text.values()):
            continue
        kind = text.get("kind", "").lower().replace(" ", "_").replace("-", "_")
        if kind not in KINDS:
            c.add(where, f"kind {text.get('kind')!r} is unknown. Use one of {', '.join(KINDS)}")
        if not text.get("title"):
            c.add(where, "title is missing")
        days = {}
        for key in ("date", "end_date"):
            found = postsexport.split_date(text[key]) if text.get(key) else {}
            if found is None or "pair" in found:
                c.add(where, f"{key} {text[key]!r} is not clear. Write it as 2027-01-31")
            days[key] = found["day"].isoformat() if found and "day" in found else ""
        if days["date"] and days["end_date"] and days["end_date"] < days["date"]:
            c.add(where, f"end_date {days['end_date']} is before date {days['date']}")
        networks = row.get("platforms") if isinstance(row.get("platforms"), list) else re.split(r"[;,]", text.get("platforms", ""))
        promo = row.get("promo") if isinstance(row.get("promo"), bool) else text.get("promo", "").lower() in ("true", "yes", "y", "1")
        items.append(new_item(kind, text.get("title", ""), f"your list, row {number}", url=text.get("url", ""), **days, pillar=text.get("pillar", ""),
                              platforms=[platform_name(n) for n in networks if str(n).strip()], promo=promo, notes=text.get("notes", "")))
    if c.problems:
        raise refuse(path, c.problems)
    return items


def carried_title(post: dict) -> str:
    return (post["item_title"] or first_line(post["text"], 80) or (f"A post about {post['pillar']}" if post["pillar"] else "") or shorten(post["needs"], 60)
            or f"A post for {net(post['platform'])}")


def carried_items(calendar: dict, review: dict | None) -> tuple[list[dict], dict]:
    """Posts of the last calendar that did not go out or still wait, as items, and how many of each there were."""
    states = {p["slot"]: p["status"] for p in review["posts"]} if review else {}
    items, counts = [], Counter()
    for post in calendar["posts"]:
        state = states.get(post["slot"])
        if post["status"] == "needs_input" and state in (None, "not_planned_to_post"):
            why = f"It waited for input: {post['needs']}"
            counts["waiting for input"] += 1
        elif state == "not_found":
            why = "It was not found among the posts of that month. Ask whether it went out"
            counts["not found as posted"] += 1
        else:
            if state == "outside_export":
                counts["outside the export"] += 1
            continue
        dated = post["role"] not in ("original", "reshare", "idea", "repeat", "second_angle", "update", "launch", "")
        notes = f"Planned for {post['date']} as {said(post['role'])}. {why}." + (" It belonged to a date that may be over: delete it if so." if dated else "")
        notes += " Its page had no address yet." if post["link_pending"] else ""
        url = post["link"] if is_web_address(post["link"]) else ""
        kind = "evergreen" if post["role"] == "reshare" and url else "idea"
        items.append(new_item(kind, carried_title(post), f"last calendar, {post['slot']}", url=url,
                              pillar=post["pillar"], platforms=[post["platform"]], promo=post["promo"],
                              notes=notes, carried=True, carried_text=post["text"]))
    return items, dict(counts)


def rested(calendar: dict, start: date) -> tuple[set[str], set[str]]:
    """(addresses, titles) of pages the last calendar shared too recently. An address may have been corrected since, so titles count too."""
    recent = [p for p in calendar["posts"] if p["status"] != "drop" and (start - date.fromisoformat(p["date"])).days < EVERGREEN_REST_DAYS]
    return ({link_key(url) for p in recent for url in (p["link"], p.get("item_url")) if url},
            {collapse(p["item_title"]).casefold() for p in recent if p["item_title"]})


def first_monday_after(day: date) -> date:
    return plus(day, 7 - day.weekday())


def cmd_brief(args, today: date) -> int:
    start = to_day(args.start, "--start") if args.start else first_monday_after(today)
    end = plus(start, args.weeks * 7 - 1)
    out = args.out or f"social-calendar-{start}"
    if os.path.exists(os.path.join(out, BRIEF)) and not args.force:
        raise InputProblem(f"{out} holds a filled {BRIEF} already. Go on with slots, choose another folder with --out, or add --force to write a new "
                           f"{TEMPLATE}. Your {BRIEF} stays as it is.")
    items, lines, checks = [], [], []
    previous = calendar = review = None
    if args.previous:
        previous = load_json(os.path.join(args.previous, BRIEF), "--previous needs the run folder of the last calendar.")
        calendar = load_json(os.path.join(args.previous, CALENDAR), "--previous needs a calendar that was finalized.")
        if os.path.exists(os.path.join(args.previous, REVIEW)):
            review = load_json(os.path.join(args.previous, REVIEW), "Run review again.")

    def take(source: str, found: list[dict], read: int, undated: int = 0) -> None:
        inside = [i for i in found if not i["date"] or i["kind"] not in DATED_KINDS or (i["kind"] == "offer" and not i["end_date"]) or reaches(i, start, end)]
        items.extend(inside)
        no_date = sum(i["kind"] in DATED_KINDS and not i["date"] for i in inside)
        lines.append(f"{source}: {many(read, 'row')} read, {len(inside)} became items, {len(found) - len(inside)} outside the window"
                     + (f", {undated} left out for having no date" if undated else "") + (f", {no_date} still need a date" if no_date else "") + ".")

    if args.items:
        found = read_user_items(args.items)
        take("Your list", found, len(found))
    if args.topics:
        rows = read_plan(args.topics, "--topics", "topics.csv", "content-topic-research-plan", ("decision", "title", "ends_on"))
        found, undated = from_plan(rows, "topic research plan", "decision", {"new": "new_page", "expand": "updated_page"}, lambda r, kind: {
            "title": r["title"] or r.get("label", ""), "url": r.get("target_page", "").strip() if kind == "updated_page" else "",
            "notes": plan_notes(r, r.get("main_question", ""))})
        take("Topic research plan", found, len(rows), undated)
    if args.gaps:
        rows = read_plan(args.gaps, "--gaps", "gap-plan.csv", "content-gap-analysis", ("decision", "title", "ends_on"))
        found, undated = from_plan(rows, "gap analysis", "decision", {"write": "new_page", "expand": "updated_page"}, lambda r, kind: {
            "title": r["title"] or r.get("label", ""), "url": r.get("target_page", "").strip() if kind == "updated_page" else "", "notes": plan_notes(r, r.get("angle", ""))})
        take("Gap analysis", found, len(rows), undated)
    if args.refresh:
        rows = read_plan(args.refresh, "--refresh", "refresh-plan.csv", "content-refresh-plan", ("action", "url", "title", "ends_on"))
        found, undated = from_plan(rows, "refresh plan", "action", dict.fromkeys(("update", "expand", "rewrite"), "updated_page"), lambda r, kind: {
            "title": r.get("new_title") or site_title(r["title"]) or r["url"], "url": r["url"].strip(),
            "notes": plan_notes(r, "")})
        take("Refresh plan", found, len(rows), undated)
    if args.audit:
        rows = read_plan(args.audit, "--audit", "blog-audit.csv", "content-blog-audit", ("action", "url", "title", "clicks"))
        keep = [(n, r, postsexport.parse_count(r["clicks"])) for n, r in enumerate(rows, 1) if r["action"].strip() == "keep"]
        known = [k for k in keep if k[2] is not None and r_true(k[1].get("traffic_known", "true"))]
        resting, resting_titles = rested(calendar, start) if calendar else (set(), set())
        rests = []
        planned = {link_key(i["url"]) for i in items if i["url"]}
        chosen = []
        for number, row, clicks in sorted(known, key=lambda k: (-k[2], k[0])):
            key = link_key(row["url"])
            if key in resting or resting_titles & {collapse(t).casefold() for t in (row["title"], site_title(row["title"]))}:
                rests.append(site_title(row["title"]) or row["url"])
            elif key in planned:
                checks.append(f"Left out as a page to share again, because it is in this list as a reworked page: {site_title(row['title'])}.")
            elif len(chosen) < args.evergreen:
                chosen.append(new_item("evergreen", site_title(row["title"]), f"blog audit, row {number}", url=row["url"].strip(),
                                       notes=f"{many(clicks, 'click')} from Google search in the period of the audit."))
        items += chosen
        if rests:
            checks.append(f"{many(len(rests), 'page')} {'rests' if len(rests) == 1 else 'rest'}: shared in the last {EVERGREEN_REST_DAYS} days. "
                          f"Not offered again: {listed(rests)}.")
        lines.append(f"Blog audit: {many(len(rows), 'row')} read, {len(keep)} to keep, {len(chosen)} became pages to share again."
                     + ("" if known or not keep else " None is suggested, because the audit has no traffic figures to choose by."))
    if calendar:
        found, counts = carried_items(calendar, review)
        items += found
        lines.append("Last calendar: " + (", ".join(f"{n} {what}" for what, n in counts.items()) or "nothing left over") + f". {len(found)} became items marked carried.")
        if counts.get("outside the export"):
            checks.append(f"{many(counts['outside the export'], 'post')} of the last calendar lay outside the export, so nobody knows whether they went out. They are not carried.")
        if not review:
            checks.append("The last calendar was not reviewed, so only posts that waited for input are carried. Run review on it first if you can.")
        late = [f"{said(s['role'])} of {s['item_title']!r} on {net(s['platform'])}" for s in calendar.get("left_out", []) if s["side"] == "after"]
        if late:
            checks.append("These posts fell after the end of the last calendar. Add an item if they are still wanted: " + "; ".join(late) + ".")
    for number, item in enumerate(items, 1):
        item["id"] = f"i{number:02d}"
    pages: dict[str, list[str]] = {}
    for item in items:
        if item["url"] and item["kind"] in ("updated_page", "new_page"):
            pages.setdefault(link_key(item["url"]), []).append(item["id"])
    checks += [f"{listed(ids)} are about the same page. Keep one of them." for ids in pages.values() if len(ids) > 1]
    local = [i["id"] for i in items if is_this_machine(i["url"])]
    if local:
        checks.append(f"{listed(local)}: the address opens only on one computer (a test copy of the site). Ask for the public address, or empty the url.")
    names = list(dict.fromkeys(platform_name(p) for p in args.platform))
    carried = {k: previous.get(k) for k in ("goal", "voice", "facts", "platforms", "pillars", "promo", "capacity", "rules")} if previous else {}
    blank = {"name": "", "posts_per_week": None, "weekdays": [], "time": "", "formats": {}, "links": "", "max_chars": None, "hashtags_max": None, "note": ""}
    platforms = carried.get("platforms") or []
    if names:
        platforms = [next((p for p in platforms if platform_name(p.get("name") or "") == n), {**blank, "name": n}) for n in names]
    template = {
        "tool": TOOL, "made_on": today.isoformat(), "how_to_fill": HOW_TO_FILL_BRIEF, "checks": checks,
        "window": {"start": start.isoformat(), "weeks": args.weeks}, "goal": carried.get("goal") or "engagement", "voice": carried.get("voice") or "",
        "facts": carried.get("facts") or [], "platforms": platforms or [blank],
        "pillars": carried.get("pillars") or [{"name": "", "share": None, "about": "", "words": []}],
        "promo": carried.get("promo") or {"max_share": None},
        "capacity": carried.get("capacity") or {"videos_per_week": None, "images_per_week": None, "lead_days": LEAD_DAYS}, "avoid_dates": [],
        "rules": carried.get("rules") or {"min_days_same_item": MIN_DAYS_SAME_ITEM, "max_per_day": MAX_PER_DAY}, "items": items}
    path = os.path.join(out, TEMPLATE)
    save_json(path, template)
    print(f"Calendar from {start} to {end}, {many(args.weeks, 'week')}. {many(len(items), 'item')} to fill in.")
    for line in lines + checks:
        print(line)
    if previous and previous.get("facts"):
        print("The facts of the last brief were carried. Ask the user which are still true.")
    print(f"Saved: {path}")
    print(f"Next: fill it in with the user and save it as {os.path.join(out, BRIEF)}. Then run learn when there are files of past posts, else slots.")
    return 0


def r_true(text: str) -> bool:
    return text.strip().lower() in ("true", "yes", "1", "")


# ---------------------------------------------------------------------------
# Past posts: reading and comparing
# ---------------------------------------------------------------------------

def parse_posts_option(values: list[str]) -> list[tuple[str | None, str]]:
    files = []
    for value in values:
        match = None if os.path.exists(value) else re.fullmatch(r"([^=/\\]+)=(.+)", value)
        files.append((platform_name(match.group(1)), match.group(2)) if match else (None, value))
    return files


def parse_map_option(values: list[str], names: set[str]) -> dict[str | None, dict[str, str]]:
    """{network or None for every file: {field: header}}."""
    found: dict[str | None, dict[str, str]] = {}
    for value in values:
        left, sign, header = value.partition("=")
        if not sign or not left.strip() or not header.strip():
            raise InputProblem(f'--map {value} is not complete. Write it as --map date="Created date" or --map linkedin.date="Created date".')
        network, dot, field = left.strip().rpartition(".")
        name = platform_name(network) if dot else None
        if name is not None and name not in names:
            raise InputProblem(f"--map {value}: no file was passed as {name}. The names are: {', '.join(sorted(names)) or 'none'}.")
        field = field.strip().lower()
        postsexport.check_map({field: header})
        found.setdefault(name, {})[field] = header.strip()
    return found


def read_exports(args) -> tuple[list[dict], list[dict], int]:
    """(files as they were read, all posts once, doubles left out)."""
    files = parse_posts_option(args.posts)
    maps = parse_map_option(args.map, {name for name, _ in files if name})
    read = [postsexport.read_posts(path, name, {**maps.get(None, {}), **(maps.get(name, {}) if name else {})}, args.date_order, args.sheet)
            for name, path in files]
    if args.sheet and not any(f["kind"] == "xlsx" for f in read):
        raise InputProblem("--sheet names a sheet of an XLSX file, and none was passed. Leave it out.")
    posts, doubles = postsexport.merge_posts(read)
    return read, posts, doubles


SEEN_FIELDS, PARTS = ("impressions", "reach", "views"), ("likes", "comments", "shares", "saves")
RESULTS = ("seen", "interactions", "rate", "clicks")
MEASURES = {"seen": "times seen", "interactions": "interactions", "rate": "interactions per time seen", "clicks": "clicks"}


def known_share(posts: list[dict], field: str) -> float:
    return sum(p[field] is not None for p in posts) / len(posts) if posts else 0.0


def add_numbers(posts: list[dict]) -> dict:
    """Work out seen, interactions and rate for the posts of one network, always from the same columns. Unknown stays None."""
    given = {f: known_share(posts, f) for f in SEEN_FIELDS}
    seen_from = next((f for f in SEEN_FIELDS if given[f] >= KNOWN_SHARE), None) or max(SEEN_FIELDS, key=lambda f: given[f])
    seen_from = seen_from if given[seen_from] else ""
    parts = [f for f in PARTS if known_share(posts, f) >= KNOWN_SHARE]
    whole = not parts and any(p["engagements"] is not None for p in posts)
    for p in posts:
        p["seen"] = p[seen_from] if seen_from else None
        if parts:
            p["interactions"] = sum(p[f] for f in parts) if all(p[f] is not None for f in parts) else None
        else:
            p["interactions"] = p["engagements"] if whole else None
        enough = p["seen"] is not None and p["seen"] >= MIN_SEEN_FOR_RATE
        p["rate"] = p["interactions"] / p["seen"] if enough and p["interactions"] is not None else None
    return {"seen_from": seen_from, "interactions_from": parts or (["engagements"] if whole else []),
            "parts_missing": [f for f in PARTS if f not in parts] if parts else []}


def choose_measure(posts: list[dict], goal: str) -> tuple[str, str]:
    """(the result posts are compared by, why). Falls back in the order reach, engagement, clicks."""
    reasons = []
    for wish in [goal] + [g for g in GOALS if g != goal]:
        field, note = {"reach": "seen", "engagement": "rate", "clicks": "clicks"}[wish], ""
        if wish == "engagement":
            unseen = sum(p["seen"] is None or p["seen"] < MIN_SEEN_FOR_RATE for p in posts)
            if posts and unseen > (1 - KNOWN_SHARE) * len(posts) + 1e-9:
                field, note = "interactions", f" The rate is not used, because {unseen} of {len(posts)} posts have no figure for seen or were seen fewer than {MIN_SEEN_FOR_RATE} times."
        middle = median(p[field] for p in posts)
        if middle:
            why = f"The goal is {goal}, so posts are compared by {MEASURES[field]}.{note}"
            if reasons:
                why = f"The goal is {goal}, but {'; '.join(reasons)}. Posts are compared by {MEASURES[field]} instead.{note}"
            return field, why
        reasons.append(f"the file gives no {MEASURES[field]}" if middle is None else f"the middle post has 0 {MEASURES[field]}, so nothing can be compared with it")
    return "", "No result can be compared: " + "; ".join(reasons) + ". Only pace and mix are counted."


def missing_figures(post: dict, measure: str, found: dict) -> list[str]:
    """The columns a post has no figure in, of those that its measure needs."""
    fields = {"clicks": ["clicks"], "seen": [found["seen_from"] or "seen"], "interactions": found["interactions_from"],
              "rate": [found["seen_from"] or "seen", *found["interactions_from"]]}[measure]
    return [f for f in fields if post[f] is None]


def left_out_note(facts: dict) -> str:
    """Why settled posts of the period could not be compared: "3 left out: a figure is missing (saves)"."""
    if not facts["no_figure"]:
        return "0 left out for a missing figure"
    if not facts["measure"]:
        return f"{facts['no_figure']} left out: there is no result to compare"
    low, missing = facts["seen_too_little"], facts["no_figure"] - facts["seen_too_little"]
    notes = [f"{missing} left out: a figure is missing ({listed(facts['figures_missing'])})"] if missing else []
    return ", ".join(notes + ([f"{low} left out: seen fewer than {MIN_SEEN_FOR_RATE} times, too few for a rate"] if low else []))


def compare_posts(posts: list[dict], goal: str, first: date, last: date, exported: date | None) -> dict:
    """Work out the numbers and the index of every post of ONE network. Adds them to the posts and returns what was used.

    index is the result divided by the network's median in the period, and indexes holds the same for every result.
    index_all compares with the whole file.
    """
    found = add_numbers(posts)
    taken = exported or max(date.fromisoformat(p["date"]) for p in posts)
    for p in posts:
        day = date.fromisoformat(p["date"])
        p["in_period"], p["settled"] = first <= day <= last, (taken - day).days >= SETTLE_DAYS
        p["index"], p["index_all"], p["indexes"] = None, None, {}
    pool = [p for p in posts if p["in_period"] and p["settled"]]
    field, why = choose_measure(pool, goal)
    middles = {r: median(p[r] for p in pool) for r in RESULTS}
    middles_all = median(p[field] for p in posts if p["settled"]) if field else None
    seen_all = median(p["seen"] for p in posts if p["settled"])
    for p in posts:
        if p in pool:
            p["indexes"] = {r: p[r] / middles[r] for r in RESULTS if middles[r] and p[r] is not None}
            p["index"] = p["indexes"].get(field)
        if p["settled"] and middles_all and p[field] is not None:
            p["index_all"] = p[field] / middles_all
        p["seen_all"] = p["seen"] / seen_all if seen_all and p["seen"] is not None else None
    missing, low = Counter(), 0
    left_out = [p for p in pool if p["index"] is None]
    for p in left_out if field else ():
        lacks = missing_figures(p, field, found)
        missing.update(lacks)
        low += not lacks
    return {**found, "no_figure": len(left_out), "figures_missing": dict(missing), "seen_too_little": low, "measure": field, "why": why, "medians": middles, "median_all": middles_all, "exported": taken.isoformat(),
            "posts_in_file": len(posts), "posts_in_period": sum(p["in_period"] for p in posts), "compared": sum(p["index"] is not None for p in pool),
            "too_fresh": sum(p["in_period"] and not p["settled"] for p in posts),
            "first_post": posts[0]["date"], "last_post": posts[-1]["date"]}


def cadence(posts: list[dict], first: date, last: date) -> dict:
    """Pace of one network inside the period. Weeks before its first post in the file are not counted: the file may not reach back."""
    days = sorted(date.fromisoformat(p["date"]) for p in posts if p["in_period"])
    weeks, end, begin = [], last, max(first, date.fromisoformat(posts[0]["date"]))
    while plus(end, -6) >= begin:
        weeks.append(sum(plus(end, -6) <= d <= end for d in days))
        end = plus(end, -7)
    gap = max(((b - a).days, a, b) for a, b in zip(days, days[1:])) if len(days) > 1 else None
    return {"full_weeks": len(weeks), "median_a_week": median(weeks), "least": min(weeks, default=None), "most": max(weeks, default=None),
            "longest_gap": {"days": gap[0], "from": gap[1].isoformat(), "to": gap[2].isoformat()} if gap else None,
            "weekdays": {WEEKDAYS[i]: sum(d.weekday() == i for d in days) for i in range(7)}}


def part_of_day(time: str) -> str:
    return ("night", "morning", "afternoon", "evening")[int(time[:2]) // 6]


GROUP_TITLES = {"format": "Format", "weekday": "Weekday", "part_of_day": "Part of the day", "pillar": "Theme", "link": "Link in the text",
                "question": "Question in the first line", "hashtags": "Hashtags", "length": "Length"}
TIME_GROUPS = ("weekday", "part_of_day")


def group_values(posts: list[dict], pillars: list[dict]) -> dict[str, list[tuple[str, list[dict]]]]:
    """The posts of one network sorted into groups. A post whose value is not known is in no group."""
    chars = sorted(p["chars"] for p in posts if p["text"])
    low, high = (chars[(len(chars) - 1) // 3], chars[2 * (len(chars) - 1) // 3]) if chars else (0, 0)
    makers = {
        "format": lambda p: p["format"],
        "weekday": lambda p: WEEKDAY_NAMES[date.fromisoformat(p["date"]).weekday()],
        "part_of_day": lambda p: part_of_day(p["time"]) if p["time"] else None,
        "pillar": lambda p: (p["pillar"] or "no pillar") if pillars and p["text"] else None,
        "link": lambda p: ("with a link" if p["link_in_text"] else "without a link") if p["text"] else None,
        "question": lambda p: ("question" if p["question"] else "no question") if p["text"] else None,
        "hashtags": lambda p: ("none" if not p["hashtags"] else "1 to 3" if p["hashtags"] <= 3 else "4 or more") if p["text"] else None,
        "length": lambda p: (f"shorter (up to {low})" if p["chars"] <= low else f"middle (up to {high})" if p["chars"] <= high else f"longer (over {high})")
        if p["text"] else None}
    orders = {"format": FORMATS, "weekday": WEEKDAY_NAMES, "part_of_day": ("night", "morning", "afternoon", "evening"),
              "pillar": [p["name"] for p in pillars] + ["no pillar"], "link": ("with a link", "without a link"), "question": ("question", "no question"),
              "hashtags": ("none", "1 to 3", "4 or more"), "length": (f"shorter (up to {low})", f"middle (up to {high})", f"longer (over {high})")}
    groups = {}
    for kind, make in makers.items():
        sorted_in: dict[str, list[dict]] = {}
        for p in posts:
            value = make(p)
            if value:
                sorted_in.setdefault(value, []).append(p)
        groups[kind] = [(value, sorted_in[value]) for value in orders[kind] if value in sorted_in]
    return groups


def finding(index: float, above: float, n: int, rest: int) -> str:
    if n < MIN_GROUP or rest < MIN_GROUP:
        return "too few posts"
    if index >= ABOVE_INDEX - 1e-9 and above >= ABOVE_SHARE - 1e-9:
        return "clearly above"
    if index <= BELOW_INDEX + 1e-9 and above <= BELOW_SHARE + 1e-9:
        return "clearly below"
    return "no clear difference"


TOO_ALIKE = "lengths too alike to compare"


def lengths_differ(values: list[tuple[str, list[dict]]]) -> bool:
    """Whether the thirds by length are far enough apart to say anything about length."""
    by_name = {value.split(" ")[0]: [p["chars"] for p in found] for value, found in values}
    return "longer" in by_name and min(by_name["longer"]) >= MIN_LENGTH_SPREAD * max(by_name["shorter"])


def group_phrase(kind: str, value: str) -> str:
    """How a group is named inside a sentence, after a number."""
    return {"format": f"{said(value)} posts", "weekday": f"{value} posts", "part_of_day": f"{value} posts",
            "pillar": f"{value} posts" if value != "no pillar" else "posts without a theme", "link": f"posts {value}",
            "question": "posts that open with a question" if value == "question" else "posts that open without a question",
            "hashtags": f"posts with {'no' if value == 'none' else value} hashtags", "length": f"{value.split(' (')[0]} posts"}[kind]


def group_rows(posts: list[dict], pillars: list[dict], measure: str, judge: bool, groups=None) -> list[dict]:
    """One row for each group of the compared posts, with its finding and the notes on groups that hold the same posts."""
    compared = [p for p in posts if p["index"] is not None]
    rows, members = [], {}
    for kind, values in (groups or group_values(compared, pillars)).items():
        total = sum(len(found) for _, found in values)
        alike = kind == "length" and groups is None and bool(values) and not lengths_differ(values)
        for value, found in values:
            index, above = median(p["index"] for p in found), sum(p["index"] > 1 for p in found) / len(found)
            rows.append({"group": kind, "value": value, "posts": len(found), "rest": total - len(found),
                         "median": median(p[measure] for p in found) if measure else None, "index": index,
                         "indexes": {r: median(p["indexes"].get(r) for p in found) for r in RESULTS}, "above_share": above,
                         "finding": "not judged" if not judge else TOO_ALIKE if alike else finding(index, above, len(found), total - len(found)), "notes": []})
            members[(kind, value)] = {id(p) for p in found}
    clear = [r for r in rows if r["finding"].startswith("clearly")]
    for i, one in enumerate(clear):
        for other in clear[i + 1:]:
            a, b = members[(one["group"], one["value"])], members[(other["group"], other["value"])]
            shared = len(a & b)
            if one["group"] == other["group"] or shared < OVERLAP_SHARE * min(len(a), len(b)) - 1e-9:
                continue
            small, large = (one, other) if len(a) <= len(b) else (other, one)
            note = f"{shared} of the {small['posts']} {group_phrase(small['group'], small['value'])} were also {group_phrase(large['group'], large['value'])}"
            note += (": the two findings cannot be told apart." if one["finding"] == other["finding"]
                     else ", yet one group is clearly above and the other clearly below: neither finding can be read alone.")
            for row, partner in ((one, other), (other, one)):
                late = row["group"] in TIME_GROUPS and partner["group"] not in TIME_GROUPS
                row["notes"].append(note + (" This may be what was posted, not when." if late else ""))
    return rows


def top_and_low(posts: list[dict]) -> tuple[list[str], list[str]]:
    """Ids of the highest and the lowest tenth by index, at least 3 and at most 10. No post is in both."""
    ranked = sorted((p for p in posts if p["index"] is not None), key=lambda p: (-p["index"], p["id"]))
    n = min(TOP_MOST, max(TOP_LEAST, int(math.ceil(len(ranked) * TOP_SHARE))))
    top = ranked[:n]
    low = [p for p in reversed(ranked) if p not in top][:n]
    return [p["id"] for p in top], [p["id"] for p in low]


def describe_posts(posts: list[dict], pillars: list[dict]) -> None:
    """Add what the words of each post show: first line, theme, link, question, hashtags, length."""
    for p in posts:
        text = p["text"]
        p["first_line"] = first_line(text)
        p["pillar"], p["no_pillar_because"] = pillar_of(text, pillars) if pillars else ("", "")
        p["link_in_text"], p["hashtags"], p["chars"] = bool(links_in(text)), len(hashtags_in(text)), len(text)
        p["question"] = any(mark in without_links(p["first_line"]) for mark in "?\uff1f\u061f")


def lenient_brief(out: str) -> dict:
    """What learn can use from a brief that may be half filled in: goal, networks, themes and the first day."""
    path = os.path.join(out, BRIEF)
    if not os.path.exists(path):
        return {"found": False, "goal": "", "platforms": [], "pillars": [], "start": None}
    raw = load_json(path, "")
    raw = raw if isinstance(raw, dict) else {}

    def rows(key):
        return [r for r in raw.get(key) or [] if isinstance(r, dict) and isinstance(r.get("name"), str) and r["name"].strip()]

    window = raw.get("window") if isinstance(raw.get("window"), dict) else {}
    return {"found": True, "goal": raw.get("goal") if raw.get("goal") in GOALS else "", "platforms": [platform_name(p["name"]) for p in rows("platforms")],
            "pillars": [{"name": p["name"].strip(), "words": [w for w in p.get("words") or [] if isinstance(w, str)]} for p in rows("pillars")],
            "start": as_day(window.get("start"))}


def file_facts(files: list[dict]) -> list[dict]:
    return [{k: v for k, v in f.items() if k != "rows"} for f in files]


def mapping_lines(files: list[dict]) -> list[str]:
    lines = []
    for f in files:
        extra = [f"not used: {listed(repr(h) for h in c['not_used'])}" if c["not_used"] else "" for c in f["columns"]]
        lines.append(f"{f['file']}: header in row {f['header_row']}. " + ", ".join(
            f"{c['field']} from {c['header']!r}" + (" (by --map)" if c["by_hand"] else "") + (f" ({e})" if e else "") for c, e in zip(f["columns"], extra)) + ".")
        lines.append(f"{f['file']}: columns ignored: {listed(repr(h) for h in f['ignored']) or 'none'}.")
        lines += [f"{f['file']}: {note}" for note in f["notes"]]
    return lines


def by_network(posts: list[dict], order=()) -> dict[str, list[dict]]:
    names = [n for n in order if any(p["platform"] == n for p in posts)]
    names += sorted({p["platform"] for p in posts} - set(names))
    return {n: [p for p in posts if p["platform"] == n] for n in names}


def exported_day(text: str | None, posts: list[dict]) -> date | None:
    if not text:
        return None
    exported = to_day(text, "--exported")
    if posts and posts[-1]["date"] > exported.isoformat():
        raise InputProblem(f"--exported {exported} is before the latest post in the files ({posts[-1]['date']}). Give the day on which the files were made.")
    return exported


def cmd_learn(args, today: date) -> int:
    out = run_folder(args.out)
    brief = lenient_brief(out)
    files, posts, doubles = read_exports(args)
    goal = args.goal or brief["goal"] or "engagement"
    until = to_day(args.until, "--until") if args.until else date.fromisoformat(posts[-1]["date"])
    first, exported = plus(until, 1 - args.days), exported_day(args.exported, posts)
    start = brief["start"] or first_monday_after(today)
    for number, p in enumerate(posts, 1):
        p["id"] = f"p{number:04d}"
    describe_posts(posts, brief["pillars"])
    networks, warnings = {}, []
    for name, found in by_network(posts, brief["platforms"]).items():
        facts = compare_posts(found, goal, first, until, exported)
        facts["cadence"] = cadence(found, first, until)
        judge = facts["posts_in_period"] >= MIN_POSTS_PLATFORM and bool(facts["measure"])
        facts["judged"] = judge
        facts["groups"] = group_rows(found, brief["pillars"], facts["measure"], judge)
        facts["top"], facts["low"] = top_and_low(found)
        again = [p for p in found if p["index_all"] is not None and p["index_all"] >= REPEAT_MIN_INDEX
                 and (start - date.fromisoformat(p["date"])).days >= REPEAT_MIN_AGE_DAYS]
        facts["repeat"] = [p["id"] for p in sorted(again, key=lambda p: (-p["index_all"], p["id"]))[:REPEAT_MOST]]
        networks[name] = facts
    together = []
    if len([1 for f in networks.values() if f["compared"]]) > 1:
        # The length of a post is short or long for its own network, so the thirds are taken network by network.
        groups: dict[str, dict[str, list[dict]]] = {}
        for name in networks:
            for kind, values in group_values([p for p in posts if p["platform"] == name and p["index"] is not None], brief["pillars"]).items():
                if kind == "length" and not lengths_differ(values):
                    continue        # a network whose posts are all about as long says nothing about length
                for value, found in values:
                    groups.setdefault(kind, {}).setdefault(value.split(" (")[0] if kind == "length" else value, []).extend(found)
        orders = {"format": FORMATS, "weekday": WEEKDAY_NAMES}
        merged = {kind: sorted(v.items(), key=lambda pair, k=kind: orders[k].index(pair[0]) if k in orders else 0) for kind, v in groups.items()}
        together = group_rows(posts, brief["pillars"], "", True, merged)
    if brief["found"]:
        warnings += [f"{net(n)} is in the brief and no file has posts from it. Nothing is known about it." for n in brief["platforms"] if n not in networks]
        warnings += [f"{net(n)} has past posts and is not in the brief. Ask whether it was left out on purpose." for n in networks if n not in brief["platforms"]]
        if not brief["pillars"]:
            warnings.append("The brief has no themes yet, so posts are not sorted by theme.")
    for f in files:
        fields = {c["field"] for c in f["columns"]}
        if not fields & set(SEEN_FIELDS):
            warnings.append(f"{f['file']}: no column for how often a post was seen was found. Check the mapping table.")
        if not fields & set(PARTS + ("engagements",)):
            warnings.append(f"{f['file']}: no column for likes, comments, shares or saves was found. Check the mapping table.")
        if "text" not in fields:
            warnings.append(f"{f['file']}: no column with the words of the posts was found, so themes, links and questions are not known.")
        if f["rows_without_date"]:
            warnings.append(f"{f['file']}: {many(f['rows_without_date'], 'row')} without a date that can be read left out.")
    if doubles:
        warnings.append(f"{many(doubles, 'row')} left out, because the same post was read before.")
    texts = [p for p in posts if p["in_period"] and p["text"]]
    without = Counter(p["no_pillar_because"] for p in texts if not p["pillar"])
    if brief["pillars"] and texts and sum(without.values()) / len(texts) > NO_PILLAR_SHARE:
        warnings.append(f"{sum(without.values())} of {len(texts)} posts match no theme ({without['no hit']} hold none of the words, {without['tie']} are a tie). "
                        "Add words to the themes in the brief and run learn again.")
    for name, facts in networks.items():
        if not facts["posts_in_period"]:
            warnings.append(f"{net(name)}: no post in the period. Its last one is from {facts['last_post']}.")
        elif not facts["judged"] and facts["measure"]:
            warnings.append(f"{net(name)}: {many(facts['posts_in_period'], 'post')} in the period, fewer than {MIN_POSTS_PLATFORM}, so there are no findings.")
        if not exported and facts["too_fresh"]:
            warnings.append(f"{net(name)}: its {many(facts['too_fresh'], 'latest post')} left out of the results, as if the file was made on {facts['exported']}. "
                            "Pass --exported with the real day.")
    data = {"tool": TOOL, "made_on": today.isoformat(), "goal": goal, "period": {"first": first.isoformat(), "last": until.isoformat(), "days": args.days},
            "exported": exported.isoformat() if exported else "", "repeat_counted_from": start.isoformat(), "files": file_facts(files), "doubles_left_out": doubles,
            "warnings": warnings, "no_pillar": {"posts": len(texts), "no_hit": without["no hit"], "tie": without["tie"]},
            "networks": networks, "all_networks": together, "posts": [rounded_post(p) for p in posts]}
    rounded = round_numbers(data)
    paths = [os.path.join(out, name) for name in (LEARN, FACTS, "posts.csv")]
    save_json(paths[0], rounded)
    save_text(paths[1], facts_markdown(rounded))
    save_csv(paths[2], [post_row(p, networks[p["platform"]]) for p in rounded["posts"]], POST_COLUMNS)
    print(f"{many(len(posts), 'post')} read. Compared: {first} to {until}. Goal: {goal}.")
    for line in mapping_lines(files):
        print(line)
    for name, facts in networks.items():
        print(f"{net(name)}: {many(facts['posts_in_period'], 'post')} in the period, {facts['compared']} compared"
              + (f" by {MEASURES[facts['measure']]}" if facts["measure"] else "") + f", {facts['too_fresh']} too fresh, {left_out_note(facts)}. Clear findings: {sum(g['finding'].startswith('clearly') for g in facts['groups'])}.")
    for line in warnings:
        print(f"Warning: {line}")
    print("Saved: " + ", ".join(paths))
    print(f"Next: read {paths[1]}, go back to the brief where the facts speak against it, then run slots.")
    return 0


def round_numbers(value):
    """Six decimals are plenty, and they make the files the same on every machine."""
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {k: round_numbers(v) for k, v in value.items()}
    return [round_numbers(v) for v in value] if isinstance(value, list) else value


POST_KEYS = ("id", "platform", "date", "time", "format", "pillar", "no_pillar_because", "text", "first_line", "permalink", "post_id", "file",
             *postsexport.COUNTS, "seen", "interactions", "rate", "index", "indexes", "index_all", "seen_all", "in_period", "settled", "link_in_text", "question",
             "hashtags", "chars")


def rounded_post(p: dict) -> dict:
    return {k: p[k] for k in POST_KEYS}


def post_row(p: dict, facts: dict) -> dict:
    row = {**p, "network": p["platform"], "weekday": WEEKDAYS[date.fromisoformat(p["date"]).weekday()], "seen_from": facts["seen_from"],
           "interactions_from": "+".join(facts["interactions_from"])}
    for key, digits in (("rate", 4), ("index", 2), ("index_all", 2)):
        row[key] = None if row[key] is None else round(row[key], digits)
    return row


def shown(value, field: str) -> str:
    return percent(value, 2) if field == "rate" else num(value, 0 if value is None or value == int(value) else 1)


def group_table(rows: list[dict], measure: str) -> list[str]:
    lines = []
    present = [r for r in RESULTS if any(row["indexes"].get(r) is not None for row in rows)]
    for kind, title in GROUP_TITLES.items():
        found = [r for r in rows if r["group"] == kind]
        if not found:
            continue
        head = [title, "Posts"] + ([f"Middle {MEASURES[measure]}"] if measure else [])
        head += [f"Index {r}" + (" (compared)" if r == measure else "") for r in present] + (["Index (compared)"] if not measure else [])
        table = []
        for r in found:
            cells = [said(r["value"]), r["posts"]] + ([shown(r["median"], measure)] if measure else [])
            cells += [num(r["indexes"][k], 2) for k in present] + ([num(r["index"], 2)] if not measure else [])
            table.append(cells + [percent(r["above_share"], 0), r["finding"]])
        lines += md_table(head + ["Posts above the middle", "Finding (rule of thumb)"], table) + [""]
    return lines


def finding_line(r: dict) -> str:
    return (f"**{GROUP_TITLES[r['group']]}: {md(said(r['value']))}** is {r['finding']}. Middle index {num(r['index'], 2)} over {many(r['posts'], 'post')}, "
            f"{percent(r['above_share'], 0)} of them above the network's middle post. {many(r['rest'], 'post')} in the other groups.")


def clear_lines(rows: list[dict]) -> list[str]:
    lines = []
    for r in sorted((r for r in rows if r["finding"].startswith("clearly")), key=lambda r: r["finding"]):
        lines.append(f"- {finding_line(r)}")
        lines += [f"  - Overlap (rule of thumb): {md(note)}" for note in r["notes"]]
    return lines or ["None. No group differs clearly from the rest."]


def post_table(ids: list[str], posts: dict, index: str = "index") -> list[str]:
    return md_table(["Id", "Date", "Format", "First line", "Seen", "Interactions", "Rate", "Clicks", "Index", "Seen, times the middle post"],
                    [[p["id"], p["date"], said(p["format"] or "unknown"), p["first_line"], num(p["seen"]), num(p["interactions"]), percent(p["rate"], 2), num(p["clicks"]),
                      num(p[index], 2), num(p["indexes"].get("seen"), 2) if index == "index" else num(p["seen_all"], 2)] for p in (posts[i] for i in ids)])


def facts_markdown(data: dict) -> str:
    posts = {p["id"]: p for p in data["posts"]}
    period = data["period"]
    lines = [f"# What your past posts show, {period['first']} to {period['last']}", "",
             f"Your own posts only, from {many(len(data['files']), 'file')}. A post is compared with the other posts on the same network, never across networks. "
             "Its index is its result divided by the middle (median) result of that network in the period: 1.00 is a usual post.", "", "## Read this first", ""]
    lines += bullets((md(w) for w in data["warnings"]), "No warnings.")
    lines += ["", "## How the files were read", "", "The columns were matched by the words in their headers. That is a guess: check it before you use a figure.", ""]
    for f in data["files"]:
        lines += [f"### {md(f['file'])}" + (f", sheet {md(f['sheet'])}" if f["sheet"] else "") + (f", as {net(f['named'])}" if f["named"] else ""), ""]
        lines += md_table(["Field", "Header used", "Also fitted, not used"],
                          [[c["field"], c["header"] + (" (by --map)" if c["by_hand"] else ""), "; ".join(c["not_used"])] for c in f["columns"]])
        lines += ["", f"Not found: {', '.join(f['missing']) or 'nothing'}. Columns ignored: {md('; '.join(f['ignored'])) or 'none'}."] + [f"{md(n)}" for n in f["notes"]] + [""]
    for name, facts in data["networks"].items():
        c, middles = facts["cadence"], facts["medians"]
        lines += [f"## {net(name)}", "", f"{many(facts['posts_in_period'], 'post')} in the period, {facts['compared']} compared, {facts['too_fresh']} too fresh to compare "
                  f"(younger than {SETTLE_DAYS} days on {facts['exported']}), {left_out_note(facts)}. {many(facts['posts_in_file'], 'post')} in the file, from {facts['first_post']} to {facts['last_post']}.", "",
                  md(facts["why"]), ""]
        used = f"\"Seen\" is the column {facts['seen_from']}." if facts["seen_from"] else "The file does not say how often a post was seen."
        if facts["interactions_from"]:
            used += f" Interactions are {listed(facts['interactions_from'])}" + (" (the file's own total)" if facts["interactions_from"] == ["engagements"] else "")
            used += f". The file gives no {listed(facts['parts_missing'])}, so they are not in the sum." if facts["parts_missing"] else "."
        lines += [used, "", "Middle post: " + ", ".join(f"{MEASURES[r]} {shown(middles[r], r)}" for r in RESULTS if middles[r] is not None) + "." if any(
            middles[r] is not None for r in RESULTS) else "No results.", ""]
        if c["full_weeks"]:
            lines.append(f"**Pace:** {num(c['median_a_week'], 1)} posts in the middle week, from {c['least']} to {c['most']}, over {many(c['full_weeks'], 'full week')}.")
        else:
            lines.append("**Pace:** no full week in the period.")
        if c["longest_gap"]:
            lines.append(f"Longest time between two posts: {many(c['longest_gap']['days'], 'day')}, {c['longest_gap']['from']} to {c['longest_gap']['to']}.")
        lines += ["Posts by weekday: " + ", ".join(f"{d} {n}" for d, n in c["weekdays"].items()) + ".", "", "### Clear findings", ""]
        lines += clear_lines(facts["groups"]) if facts["judged"] else [f"None is made: a network needs {MIN_POSTS_PLATFORM} posts in the period and a result to compare."]
        if facts["groups"]:
            lines += ["", "### All groups", "", f"The finding is made on one column only, the one marked \"compared\" ({MEASURES[facts['measure']]}). The other indexes stand beside it "
                      "because they can say the opposite.", ""] + group_table(facts["groups"], facts["measure"])
        for title, key, index in (("Top posts", "top", "index"), ("Low posts", "low", "index"), ("Worth saying again", "repeat", "index_all")):
            lines += ["", f"### {title}", ""]
            if key == "repeat":
                lines += [f"Posts of the whole file with an index of {REPEAT_MIN_INDEX} or more against the whole file, at least {REPEAT_MIN_AGE_DAYS} days old on "
                          f"{data['repeat_counted_from']}. The figures compare with the whole file.", ""]
            lines += post_table(facts[key], posts, index) if facts[key] else ["None."]
        lines.append("")
    if data["all_networks"]:
        lines += ["## All networks, by index", "", "Each post is still compared with its own network only. Only the indexes are put together. "
                  "Length counts only the networks whose lengths differ enough.", ""]
        lines += clear_lines(data["all_networks"]) + [""] + group_table(data["all_networks"], "")
    lines += ["", "## What these figures cannot show", "",
              "They do not show why a post did well. A weekday can look good because of what was posted on it. Every finding is a lead to test next month, not a law. "
              "Hours are as the file wrote them, and the time zone is not known. When your followers are online is shown by the network's own insights screen, not here."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Step 3: slots
# ---------------------------------------------------------------------------

def run_folder(out: str | None) -> str:
    """The run folder named with --out, or the only one in the working folder."""
    if out:
        return out
    found = sorted(path for path in glob.glob("social-calendar-*") if os.path.isdir(path))
    if len(found) != 1:
        raise InputProblem("Name the run folder with --out." + (f" There are {len(found)} here: {', '.join(found)}." if found else " None was found here."))
    return found[0]


def pick_weekdays(platform: dict, per_day: int) -> tuple[list[str], str]:
    """(one weekday for each post of a week, where they come from). Only the brief or the even spread, never past results."""
    n = platform["posts_per_week"]
    if platform["weekdays"]:
        days, source = platform["weekdays"], "the brief"
    elif n <= 7:
        return EVEN_SPREAD[n].split(), "an even spread (rule of thumb), because the brief names none"
    else:
        days, source = list(WEEKDAYS), "an even spread (rule of thumb), because the brief names none"
    if n <= len(days):
        return [days[int((i + 0.5) * len(days) / n)] for i in range(n)], source
    return sorted((days * per_day)[:n], key=WEEKDAYS.index), source


class Grid:
    """The places of a calendar, and the posts put into them. The same brief always gives the same grid."""

    def __init__(self, brief: dict, past: dict):
        self.brief, self.past = brief, past
        self.start, self.end = window_of(brief)
        self.avoid = {date.fromisoformat(d) for d in brief["avoid_dates"]}
        self.order = [p["name"] for p in brief["platforms"]]
        self.slots: list[dict] = []
        self.not_placed: list[dict] = []
        self.left_out: list[dict] = []
        self.avoided = Counter()
        self.weekdays_from = {}
        self.placed: dict[tuple[str, str], list[tuple[str, date]]] = {}      # (item id, network) -> its dated posts so far
        self.regular_grid()
        self.dated_posts()
        self.undated_posts()

    def week_of(self, day: date) -> int:
        return (day - self.start).days // 7 + 1

    def regular_grid(self) -> None:
        for platform in self.brief["platforms"]:
            days, source = pick_weekdays(platform, self.brief["rules"]["max_per_day"])
            self.weekdays_from[platform["name"]] = {"weekdays": days, "from": source}
            wanted = Counter(days)
            for offset in range((self.end - self.start).days + 1):
                day = plus(self.start, offset)
                for _ in range(wanted[WEEKDAYS[day.weekday()]]):
                    if day in self.avoid:
                        self.avoided[platform["name"]] += 1
                    else:
                        self.slots.append(self.new_slot(platform["name"], day))

    def new_slot(self, platform: str, day: date, extra: bool = False) -> dict:
        return {"platform": platform, "day": day, "week": self.week_of(day), "item": None, "role": "", "moved_from": "", "extra": extra}

    def free(self, platform: str) -> list[dict]:
        return sorted((s for s in self.slots if s["platform"] == platform and not s["role"]), key=lambda s: s["day"])

    def load(self, platform: str, day: date) -> int:
        """Posts already settled for this network on this day."""
        return sum(s["platform"] == platform and s["day"] == day and bool(s["role"]) for s in self.slots)

    def put(self, slot: dict, item: dict, role: str) -> None:
        slot["item"], slot["role"] = item, role
        self.placed.setdefault((item["id"], slot["platform"]), []).append((role, slot["day"]))

    def networks_of(self, item: dict) -> list[str]:
        return [n for n in self.order if not item["platforms"] or n in item["platforms"]]

    def miss(self, where: list, item: dict, role: str, platform: str, why: str, **more) -> None:
        where.append({"item": item["id"], "item_title": item["title"], "role": role, "platform": platform, "why": why, **more})

    # -- posts with a day or a range -------------------------------------------

    def dated_posts(self) -> None:
        exact, ranged = [], []
        for number, item in enumerate(self.brief["items"]):
            if item["kind"] not in DATED_KINDS:
                continue
            for step in item_steps(item):
                for place, platform in enumerate(self.networks_of(item)):
                    if step["last"] < self.start or step["first"] > self.end:
                        early = step["last"] < self.start
                        self.miss(self.left_out, item, step["role"], platform, f"the {said(step['role'])} would fall "
                                  + ("before the calendar starts" if early else "after the calendar ends"), side="before" if early else "after")
                        continue
                    on_its_day = step["role"] == "update" and any(s["day"] == step["first"] for s in self.free(platform))
                    entry = (max(step["first"], self.start), number, place, step, item, platform)
                    (exact if step["exact"] or on_its_day else ranged).append(entry)
        self.booked = Counter((platform, step["first"]) for _, _, _, step, _, platform in exact if step["exact"] and not step["slides"])
        for first, number, place, step, item, platform in sorted(exact, key=lambda e: e[:3]):
            if step["exact"]:
                self.put_on_day(step, item, platform)
            else:       # an update whose own day has a regular place, unless another post took it by now
                slot = next((s for s in self.free(platform) if s["day"] == first), None)
                if slot:
                    self.put(slot, item, step["role"])
                else:
                    ranged.append((first, number, place, step, item, platform))
        # The narrowest range chooses first, and nobody leaves its range while others still look for a place inside theirs.
        ranged.sort(key=lambda e: ((min(e[3]["last"], self.end) - e[0]).days, *e[:3]))
        waiting = [e for e in ranged if not self.put_in_range(*e[3:], 0)]
        for *_, step, item, platform in waiting:
            if not self.put_in_range(step, item, platform, FLEX_DAYS):
                first, last = max(step["first"], self.start), min(step["last"], self.end)
                self.miss(self.not_placed, item, step["role"], platform, f"no free place on {net(platform)} "
                          + (f"on {first}" if first == last else f"from {first} to {last}") + f", nor within {FLEX_DAYS} days of it")

    def put_on_day(self, step: dict, item: dict, platform: str) -> None:
        """A post that belongs to one day. The launch of a page may slide up to FLEX_DAYS later when its day is taken."""
        most = self.brief["rules"]["max_per_day"]
        days = [plus(step["first"], n) for n in range(FLEX_DAYS + 1 if step["slides"] else 1)]
        open_days = [d for d in days if d <= self.end and d not in self.avoid]
        if not open_days:
            self.miss(self.not_placed, item, step["role"], platform, f"{days[0]} is a day on which the brief wants no posts")
            return
        # A launch that can slide leaves room for the posts that cannot, such as the first day of an offer.
        self.booked[(platform, step["first"])] -= not step["slides"]
        with_room = [d for d in open_days if self.load(platform, d) + (self.booked[(platform, d)] if step["slides"] else 0) < most]
        if step["slides"] and not with_room:
            self.miss(self.not_placed, item, step["role"], platform, f"{net(platform)} has no room on {days[0]} or the {FLEX_DAYS} days after it")
            return
        day = (with_room or open_days)[0]
        week = [s for s in self.free(platform) if s["week"] == self.week_of(day)]
        slot = min(week, key=lambda s: (abs((s["day"] - day).days), s["day"]), default=None)
        if slot is None:
            slot = self.new_slot(platform, day, extra=True)
            self.slots.append(slot)
        elif slot["day"] != day:
            slot["moved_from"], slot["day"] = slot["day"].isoformat(), day
        self.put(slot, item, step["role"])

    def put_in_range(self, step: dict, item: dict, platform: str, flex: int) -> bool:
        """Take the free place nearest to the range, at most `flex` days outside it. The posts of one item keep their order."""
        order = [s["role"] for s in item_steps(item)]
        floor, ceiling = step["floor"] or date.min, step["ceiling"] or date.max
        for role, day in self.placed.get((item["id"], platform), []):
            if order.index(role) < order.index(step["role"]):
                floor = max(floor, plus(day, 1))
            else:
                ceiling = min(ceiling, plus(day, -1))
        choices = []
        for slot in self.free(platform):
            outside = max((step["first"] - slot["day"]).days, (slot["day"] - step["last"]).days, 0)
            if outside <= flex and floor <= slot["day"] <= ceiling:
                choices.append((outside, slot["day"], len(choices), slot))
        if choices:
            self.put(min(choices)[3], item, step["role"])
        return bool(choices)

    # -- posts without a day -----------------------------------------------------

    @staticmethod
    def key_of(item: dict) -> str:
        return link_key(item["url"]) or item["id"]

    def undated_posts(self) -> None:
        """One post an item on each network. Items and networks start in different weeks, so nothing bunches up."""
        weeks, gap = self.brief["window"]["weeks"], self.brief["rules"]["min_days_same_item"]
        turn = 0
        for item in self.brief["items"]:
            if item["kind"] in DATED_KINDS:
                continue
            role = item_steps(item)[0]["role"]
            for place, platform in enumerate(self.networks_of(item)):
                same = [s["day"] for s in self.slots if s["platform"] == platform and s["item"] and self.key_of(s["item"]) == self.key_of(item)]
                fitting = [s for s in self.free(platform) if all(abs((s["day"] - d).days) >= gap for d in same)]
                if not fitting:
                    self.miss(self.not_placed, item, role, platform, f"no free place on {net(platform)}"
                              + (f" at least {gap} days away from the other post about it" if same else ""))
                    continue
                wish = (turn + place) % weeks
                self.put(min(fitting, key=lambda s: ((s["week"] - 1 - wish) % weeks, s["day"])), item, role)
            turn += 1

    # -- themes and formats --------------------------------------------------------

    def finish(self) -> list[dict]:
        """Give the free places a theme, every place a format, and return the slots in order."""
        self.slots.sort(key=lambda s: (s["day"], self.order.index(s["platform"]), s["extra"]))
        self.themes()
        for platform in self.brief["platforms"]:
            ours = [s for s in self.slots if s["platform"] == platform["name"]]
            for slot, fmt in zip(ours, rotation(platform["formats"], len(ours))):
                slot["format"] = fmt
        times = {p["name"]: p["time"] for p in self.brief["platforms"]}
        return [self.slot_record(n, s, times[s["platform"]]) for n, s in enumerate(self.slots, 1)]

    def themes(self) -> None:
        free = [s for s in self.slots if not s["role"]]
        for s in self.slots:
            s["pillar"] = s["item"]["pillar"] if s["item"] else ""
        shares = {p["name"]: p["share"] for p in self.brief["pillars"]}
        self.targets = largest_remainder(len(self.slots), shares)
        self.brought = Counter(s["pillar"] for s in self.slots if s["pillar"])
        wanted = {name: max(0, n - self.brought[name]) for name, n in self.targets.items()}
        left = wanted if sum(wanted.values()) == len(free) else largest_remainder(len(free), wanted if any(wanted.values()) else shares)
        names = list(shares)
        for slot in free:
            slot["role"] = "original"
            near = {n["pillar"] for n in self.neighbours(slot)}
            slot["pillar"] = min((n for n in names if left[n]), key=lambda n: (n in near, -left[n], names.index(n)), default="")
            if slot["pillar"]:
                left[slot["pillar"]] -= 1
        # The last ones handed out can stand beside their like. Swap two themes wherever that leaves fewer such pairs.
        for a in free:
            for b in free:
                if a["pillar"] != b["pillar"] and self.clashes(a):
                    before = self.clashes(a) + self.clashes(b)
                    a["pillar"], b["pillar"] = b["pillar"], a["pillar"]
                    if self.clashes(a) + self.clashes(b) >= before:
                        a["pillar"], b["pillar"] = b["pillar"], a["pillar"]

    def neighbours(self, slot: dict) -> list[dict]:
        ours = [s for s in self.slots if s["platform"] == slot["platform"]]
        at = next(i for i, s in enumerate(ours) if s is slot)
        return ours[max(0, at - 1):at] + ours[at + 1:at + 2]

    def clashes(self, slot: dict) -> int:
        return sum(n["pillar"] == slot["pillar"] and bool(slot["pillar"]) for n in self.neighbours(slot))

    def slot_record(self, number: int, s: dict, time: str) -> dict:
        item = s["item"] or {}
        record = {"slot": f"s{number:03d}", "date": s["day"].isoformat(), "weekday": WEEKDAYS[s["day"].weekday()], "week": self.week_of(s["day"]), "time": time,
                  "platform": s["platform"], "format": s["format"], "pillar": s["pillar"], "role": s["role"], "item": item.get("id", ""),
                  "item_title": item.get("title", ""), "item_notes": item.get("notes", ""), "url": item.get("url", ""), "why": self.why(s),
                  "moved_from": s["moved_from"], "extra": s["extra"], "promo": item.get("promo", False), "carried_text": item.get("carried_text", "")}
        if s["role"] == "repeat":
            old = self.past[item["post"]]
            record["old_post"] = {k: old[k] for k in ("id", "date", "text", "first_line", "seen", "interactions", "rate", "clicks", "index_all")}
        return record

    def why(self, s: dict) -> str:
        """One plain sentence that says why this post stands on this day."""
        item, role, day = s["item"], s["role"], s["day"].isoformat()
        if not item:
            return f"A regular place in week {s['week']}." + (f" Theme by its share: {s['pillar']}." if s["pillar"] else "")
        when = item["date"]
        text = {
            "launch": f"the page is planned to go live on {when}", "second_angle": f"a second look at the page that goes live on {when}",
            "update": f"the reworked page is planned for {when}", "teaser": f"it starts on {when}, and this says that it is coming",
            "reminder": (f"it runs from {when} to {item['end_date']}, and this is the middle" if item["kind"] == "offer" else f"it is on {when}, and this is the reminder"),
            "day": f"it is on {when}", "follow_up": f"it started on {when}, and this shows it in use", "announce": f"it is on {when}, and people need time to plan",
            "recap": f"it was on {when}, and this says what came out of it", "open": f"the offer opens on {when}", "last_call": f"the offer ends on {item['end_date']}",
            "moment": f"the user wants to mark {when}", "reshare": "a page worth sharing again, on a free place", "idea": "an idea of the user's, on a free place",
            "repeat": f"the past post {item['post']} did well and is said again in new words"}[role]
        if role in ("launch", "day", "open", "moment") and day != when:
            text += f", and that day had no room, so the post stands on {day}"
        return f"{text[0].upper()}{text[1:]}" + (f": {item['source']}." if item["source"] else ".")


def rotation(weights: dict, n: int) -> list[str]:
    """n formats by weight, mixed evenly over the calendar. Without weights they stay empty, for the agent to choose."""
    if not weights:
        return [""] * n
    counts, used, row = largest_remainder(n, weights), Counter(), []
    for i in range(1, n + 1):
        fmt = max((f for f in counts if used[f] < counts[f]), key=lambda f: (round(counts[f] * i / n - used[f], 9), -list(counts).index(f)))
        used[fmt] += 1
        row.append(fmt)
    return row


def work_a_week(rows: list[dict], capacity: dict, what: str = "posts") -> list[str]:
    """Weeks that ask for more videos or pictures than the user said they can make."""
    lines = []
    for key, formats, name in (("videos_per_week", VIDEO_FORMATS, "video"), ("images_per_week", IMAGE_FORMATS, "picture")):
        most = capacity[key]
        if most is None:
            continue
        counts = Counter(r["week"] for r in rows if r["format"] in formats)
        lines += [f"Week {week} asks for {many(n, name)}, and the brief says {most} a week can be made." for week, n in sorted(counts.items()) if n > most]
    return lines


def habit_days(facts: dict | None) -> list[str]:
    """The weekdays on which the user posted on a network, whatever came of it. Empty when there are too few posts to tell."""
    if not facts or facts["posts_in_period"] < MIN_POSTS_PLATFORM:
        return []
    return [d for d in WEEKDAYS if facts["cadence"]["weekdays"][d] >= HABIT_SHARE * facts["posts_in_period"] - 1e-9]


def slot_warnings(brief: dict, slots: list[dict], grid: Grid, learned: dict | None) -> list[str]:
    lines = []
    carried = [i["id"] for i in brief["items"] if i["carried"]]
    if carried:
        lines.append(f"The brief holds {many(len(carried), 'item')} carried from the last calendar: {listed(carried)}. Keep or delete each with the user: "
                     "a reminder for something that is over must go.")
    for platform in brief["platforms"]:
        name, wish = platform["name"], platform["posts_per_week"]
        ours = [s for s in slots if s["platform"] == name]
        for week, n in sorted(Counter(s["week"] for s in ours).items()):
            if n > wish:
                lines.append(f"{net(name)}, week {week}: {many(n, 'post')}, {n - wish} over the {wish} the user said they can make, because posts with a fixed day needed a place.")
        for day, n in sorted(Counter(s["date"] for s in ours).items()):
            if n > brief["rules"]["max_per_day"]:
                lines.append(f"{net(name)}, {day}: {many(n, 'post')} on one day, more than rules.max_per_day. Move one, or drop one.")
        before = ((learned or {}).get("networks", {}).get(name) or {}).get("cadence", {}).get("median_a_week")
        if before is not None and wish > MORE_THAN_BEFORE * before:
            lines.append(f"{net(name)}: {wish} posts a week are planned, and the middle week of the past had {num(before, 1)}. Ask the user whether that can be kept up.")
        usual = habit_days((learned or {}).get("networks", {}).get(name))
        planned = [d for d in WEEKDAYS if d in grid.weekdays_from[name]["weekdays"]]
        if usual and not platform["weekdays"] and usual != planned:
            lines.append(f"{net(name)}: the even spread gives {', '.join(planned)}. Your past posts went out on {', '.join(usual)}. "
                         "If those are the days the user can post, write them into weekdays in the brief.")
        if grid.avoided[name]:
            lines.append(f"{net(name)}: {many(grid.avoided[name], 'regular place')} taken out, because the brief wants no posts on that day.")
        if not platform["formats"]:
            lines.append(f"{net(name)}: the brief gives no formats, so choose one for each post.")
    for name, target in grid.targets.items():
        if grid.brought[name] > target:
            lines.append(f"Theme {name}: the items alone bring {many(grid.brought[name], 'post')}, and its share allows {target}. Take posts out, or change the shares.")
    lines += work_a_week(slots, brief["capacity"])
    if len(slots) > MANY_POSTS:
        lines.append(f"{len(slots)} posts must be written. Above {MANY_POSTS} the last ones get worse: plan fewer weeks at a time.")
    if grid.not_placed:
        lines.append(f"{many(len(grid.not_placed), 'post')} found no place. See \"Not placed\".")
    return lines


def mix_of(rows: list[dict]) -> dict[str, dict]:
    return {key: dict(sorted(Counter(r[key] or "not chosen" for r in rows).items(), key=lambda p: (-p[1], p[0]))) for key in ("platform", "pillar", "format", "role")}


def fingerprint(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode("utf-8", "replace")).hexdigest()[:12]


def shape_of(brief: dict) -> dict:
    """The parts of a brief that decide which slots there are. Facts, limits and notes can change without a new run of slots."""
    return {"window": brief["window"], "avoid_dates": brief["avoid_dates"], "rules": brief["rules"],
            "platforms": [{k: p[k] for k in ("name", "posts_per_week", "weekdays", "time", "formats")} for p in brief["platforms"]],
            "pillars": [{k: p[k] for k in ("name", "share")} for p in brief["pillars"]],
            "items": [{k: i[k] for k in ("id", "kind", "url", "date", "end_date", "pillar", "platforms", "post")} for i in brief["items"]]}


def past_posts(out: str) -> tuple[dict | None, dict | None]:
    """(02_learn.json or None, its posts by id or None)."""
    path = os.path.join(out, LEARN)
    if not os.path.exists(path):
        return None, None
    learned = load_json(path, "Run learn again.")
    return learned, {p["id"]: p for p in learned["posts"]}


NO_PAGE_ROLES = ("moment", "repeat", "reshare", "idea")      # these can stand without a page, so a missing address is no open point
ENTRY_KEYS = ("slot", "date", "weekday", "time", "platform", "format", "pillar", "role", "item", "item_title", "item_notes", "why", "old_post", "carried_text",
              "status", "title", "text", "link", "link_pending", "first_comment", "hashtags", "asset", "asset_id", "alt_text", "promo", "needs", "note")


def entry_for(slot: dict) -> dict:
    entry = {k: slot[k] for k in ("slot", "date", "weekday", "time", "platform", "format", "pillar", "role", "item", "item_title", "item_notes", "why")}
    entry.update({k: slot[k] for k in ("old_post", "carried_text") if slot.get(k)})
    return {**entry, "status": "", "title": "", "text": "", "link": slot["url"], "link_pending": bool(slot["item"]) and not slot["url"] and slot["role"] not in NO_PAGE_ROLES,
            "first_comment": "", "hashtags": [], "asset": "", "asset_id": "", "alt_text": "", "promo": slot["promo"], "needs": "", "note": ""}


def cmd_slots(args, today: date) -> int:
    out = run_folder(args.out)
    path = args.brief or os.path.join(out, BRIEF)
    learned, past = past_posts(out)
    brief, problems = check_brief(load_json(path, f"Fill in {TEMPLATE} and save it as {BRIEF}."), past)
    if problems:
        raise refuse(path, problems)
    if os.path.exists(os.path.join(out, CALENDAR_IN)) and not args.force:
        raise InputProblem(f"{out} holds a {CALENDAR_IN} with posts written for the present slots. New slots get other numbers. Add --force to make them "
                           f"all the same: {CALENDAR_IN} stays, and its texts must be copied into the new {CALENDAR_TEMPLATE}.")
    grid = Grid(brief, past or {})
    slots = grid.finish()
    if len(slots) > MAX_SLOTS:
        raise refuse(path, [f"it gives {len(slots)} posts, and one calendar takes {MAX_SLOTS}. Take fewer weeks or fewer posts a week"])
    warnings = slot_warnings(brief, slots, grid, learned)
    core = {"brief": brief, "slots": slots}
    data = {"tool": TOOL, "made_on": today.isoformat(), "slots_id": fingerprint(core), "brief_file": os.path.basename(path), "window": {
        "first": grid.start.isoformat(), "last": grid.end.isoformat(), "weeks": brief["window"]["weeks"]}, "warnings": warnings, "weekdays_from": grid.weekdays_from,
        "pillar_targets": grid.targets, "mix": mix_of(slots), "not_placed": grid.not_placed, "left_out": grid.left_out, **core}
    template = {"tool": TOOL, "slots_id": data["slots_id"], "how_to_fill": HOW_TO_FILL_CALENDAR, "posts": [entry_for(s) for s in slots], "extra_posts": []}
    paths = [os.path.join(out, name) for name in (SLOTS, SLOTS_MD, CALENDAR_TEMPLATE)]
    save_json(paths[0], data)
    save_text(paths[1], slots_markdown(data))
    save_json(paths[2], template)
    print(f"{many(len(slots), 'slot')} from {grid.start} to {grid.end}: " + ", ".join(f"{net(n)} {c}" for n, c in data["mix"]["platform"].items()) + ".")
    print(f"Not placed: {len(grid.not_placed)}. Left out because they fall outside the window: {len(grid.left_out)}.")
    for line in warnings:
        print(f"Warning: {line}")
    print("Saved: " + ", ".join(paths))
    print(f"Next: settle the warnings with the user, write the posts into {CALENDAR_TEMPLATE}, save it as {CALENDAR_IN}, and run finalize.")
    return 0


def mix_tables(brief: dict, mix: dict, total: int) -> list[str]:
    shares = {p["name"]: p["share"] for p in brief["pillars"]}
    lines = []
    if shares:
        lines += md_table(["Theme", "Posts", "Share", "Wanted"], [[n, mix["pillar"].get(n, 0), percent(mix["pillar"].get(n, 0) / total if total else None, 0), f"{s:g}%"]
                                                                  for n, s in shares.items()]) + [""]
    for key, title in (("format", "Format"), ("role", "Role")):
        lines += md_table([title, "Posts"], [[said(n), c] for n, c in mix[key].items()]) + [""]
    return lines


def slots_markdown(data: dict) -> str:
    brief, slots = data["brief"], data["slots"]
    lines = [f"# Slots from {data['window']['first']} to {data['window']['last']}", "", "## Warnings", ""] + bullets(md(w) for w in data["warnings"])
    lines += ["", "## Where the weekdays came from", ""]
    lines += bullets(f"{md(net(name))}: {', '.join(found['weekdays'])}, from {found['from']}." for name, found in data["weekdays_from"].items())
    lines += ["", "The tool never takes weekdays or hours from past results. If the facts speak for a day, talk to the user and write it into the brief."]
    for week in range(1, data["window"]["weeks"] + 1):
        lines += ["", f"## Week {week}", ""]
        lines += md_table(["Slot", "Day", "Network", "Format", "Theme", "Role", "About", "Why"], [
            [s["slot"], f"{s['weekday']} {s['date']}" + (f" {s['time']}" if s["time"] else "") + (f" (moved from {s['moved_from']})" if s["moved_from"] else "")
             + (" (extra)" if s["extra"] else ""), net(s["platform"]), said(s["format"]) or "choose", s["pillar"], said(s["role"]), s["item_title"], s["why"]]
            for s in slots if s["week"] == week])
    lines += ["", "## Mix", ""] + md_table(["Network", "Posts"], [[net(n), c] for n, c in data["mix"]["platform"].items()]) + [""] + mix_tables(brief, data["mix"], len(slots))
    for title, key in (("Not placed", "not_placed"), ("Left out, outside the window", "left_out")):
        lines += [f"## {title}", ""] + bullets(f"{md(s['item_title'])}, {said(s['role'])} on {net(s['platform'])}: {md(s['why'])}." for s in data[key]) + [""]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Step 4: finalize
# ---------------------------------------------------------------------------

PLACEHOLDER_RE = re.compile(r"\bTODO\b|\bTBD\b|\bXXX+\b|\bXX+\s?%|(?i:lorem ipsum)|\[[A-Z][A-Z0-9 _/-]+\]|\{[^{}]*\}"
                            r"|(?i:\binsert\s+(?:(?:a|an|the|your|our)\s+)?(?:link|url|date|name|price|number|figure|image|photo|picture|video|text|quote|hashtags?|handle|title|caption)\b"
                            r"[^.!?\n]{0,30}\bhere\b|\blink here\b)")       # "Insert the basket here" is a real sentence and passes
BRACKETS_RE = re.compile(r"\[[^\[\]]*\]|<[^<>]*>")
PLACEHOLDER_WORDS = {"insert", "add", "your", "link", "url", "name", "date", "here", "placeholder", "tbc", "tbd", "todo", "xx"}
FIGURE_RE = re.compile(r"(?P<before>[$\u20ac\u00a3\u00a5]\s?)?(?P<number>\d+(?:[.,:]\d+)*)(?P<after>\s?(?:%|[$\u20ac\u00a3\u00a5]|percent\b))?")


def placeholder_in(text: str) -> str:
    """The first piece of a text that still has to be filled in, or ""."""
    for found in BRACKETS_RE.findall(text):
        if PLACEHOLDER_WORDS & set(re.findall(r"[^\W_]+", found.casefold())):
            return found
    match = PLACEHOLDER_RE.search(text)
    return match.group() if match else ""


def number_value(text: str) -> str:
    """"1,200", "1200" and "1200.00" are one figure. A clock time stays as it is."""
    if ":" in text:
        return text
    if re.fullmatch(r"\d{1,3}(?:([,.])\d{3})(?:\1\d{3})*", text):
        return re.sub(r"[.,]", "", text).lstrip("0") or "0"
    whole, _, rest = text.replace(",", ".").partition(".")
    return (whole.lstrip("0") or "0") + ("." + rest.rstrip("0") if rest.rstrip("0") else "")


def figures_in(text: str, every: bool = False) -> dict[str, str]:
    """{value: as it is written} for the figures a reader would take as fact: above 12, or with a percent or currency sign."""
    found = {}
    for m in FIGURE_RE.finditer(HASHTAG_RE.sub(" ", without_links(text))):
        value = number_value(m.group("number"))
        size = float(value) if re.fullmatch(r"\d+(?:\.\d+)?", value) else math.inf
        if every or size > FIGURE_ABOVE or m.group("before") or m.group("after"):
            found.setdefault(value, m.group().strip())
    return found


WRITTEN_FIELDS = ("text", "title", "link", "first_comment", "hashtags", "asset", "alt_text")


class Entries:
    """Reads the filled calendar and collects every problem."""

    def __init__(self, data: dict, brief: dict):
        self.data, self.brief, self.c = data, brief, Checker()
        self.slots = {s["slot"]: s for s in data["slots"]}
        self.platforms = {p["name"]: p for p in brief["platforms"]}
        self.items = {i["id"]: i for i in brief["items"]}
        self.start, self.end = window_of(brief)

    def read(self, given) -> list[dict]:
        if not isinstance(given, dict) or not isinstance(given.get("posts"), list):
            self.c.problems.append(f'it needs a list "posts", as in {CALENDAR_TEMPLATE}')
            return []
        if given.get("slots_id") != self.data["slots_id"]:
            self.c.problems.append(f"it was made for an older run of slots. Copy the texts into the present {CALENDAR_TEMPLATE} and save that as {CALENDAR_IN}")
            return []
        posts, seen = [], Counter()
        for number, raw in enumerate(given["posts"], 1):
            name = raw.get("slot") if isinstance(raw, dict) else None
            if not isinstance(name, str) or name not in self.slots:
                self.c.add(f"entry {number} of posts", f"there is no slot {name!r}. A post without a slot goes into extra_posts")
                continue
            seen[name] += 1
            if seen[name] == 1:
                posts.append(self.entry(raw, name, self.slots[name]))
        for name, slot in self.slots.items():
            if seen[name] != 1:
                self.c.add(f"{name} ({net(slot['platform'])}, {slot['date']})", "has no entry. Add it, with the status drop if it should not go out" if not seen[name]
                           else f"has {seen[name]} entries. Keep one")
        extra = given.get("extra_posts") or []
        if not isinstance(extra, list):
            self.c.add("extra_posts", "must be a list")
            extra = []
        for number, raw in enumerate(extra, 1):
            if isinstance(raw, dict):
                posts.append(self.entry(raw, f"x{number:03d}", None))
            else:
                self.c.add(f"extra post {number}", "must be an object in curly brackets")
        self.shared_assets(posts)
        return posts

    def entry(self, raw: dict, name: str, slot: dict | None) -> dict:
        c = self.c
        where = f"{name} ({net(slot['platform'])}, {slot['date']})" if slot else f"extra post {int(name[1:])}"
        c.known(raw, ENTRY_KEYS, where)
        base = slot or {"date": "", "time": "", "platform": "", "format": "", "pillar": "", "role": "original", "item": "", "item_title": "", "url": "", "promo": False}

        def text(key, default=""):
            return c.text(raw.get(key, default), f"{where}, {key}")

        platform = platform_name(text("platform", base["platform"]))
        if slot and platform != slot["platform"]:
            c.add(where, "the network of a slot cannot be changed. Drop the slot and add an extra post")
            platform = slot["platform"]
        elif not slot and platform not in self.platforms:
            c.add(where, f"platform {platform!r} is not a network of the brief. It has {', '.join(self.platforms)}")
        item = self.items.get(base["item"] or (text("item") if not slot else ""), {})
        day, time = text("date", base["date"]), text("time", base["time"])
        when = as_day(day)
        if when is None:
            c.add(where, f"date {day!r} is not a date. Write it as 2027-01-31")
        elif not self.start <= when <= self.end:
            c.add(where, f"date {day} lies outside the calendar, {self.start} to {self.end}")
        if time and not is_clock(time):
            c.add(where, f"time {time!r} is not a time. Write it as 09:30, or leave it empty")
        fmt, pillar, role = text("format", base["format"]), text("pillar", base["pillar"]), (slot["role"] if slot else text("role") or "original")
        if fmt and fmt not in FORMATS:
            c.add(where, f"format {fmt!r} is unknown. Use one of {', '.join(FORMATS)}")
        if role not in ROLES:
            c.add(where, f"role {role!r} is unknown. Use one of {', '.join(ROLES)}")
        names = [p["name"] for p in self.brief["pillars"]]
        if pillar and pillar not in names:
            c.add(where, f"pillar {pillar!r} is not in the brief. It has {', '.join(names) or 'none'}")
        tags = raw.get("hashtags")
        tags = c.words(tags.split() if isinstance(tags, str) else tags, f"{where}, hashtags")
        tags = ["#" + t.lstrip("#") for t in tags]
        for tag in tags:
            if not re.fullmatch(r"#\w+", tag):
                c.add(where, f"{tag!r} is not one hashtag. Write each without spaces or marks")
        post = {"slot": name, "date": day, "weekday": WEEKDAYS[when.weekday()] if when else "", "time": time,
                "week": (when - self.start).days // 7 + 1 if when else 0, "platform": platform, "format": fmt, "pillar": pillar, "role": role,
                "item": item.get("id", ""), "item_title": item.get("title", "") or (text("item_title") if not slot else ""), "item_url": item.get("url", ""),
                "status": text("status"), "title": text("title"), "text": text("text"), "link": text("link", base["url"]),
                "link_pending": c.flag(raw.get("link_pending"), f"{where}, link_pending"), "first_comment": text("first_comment"), "hashtags": tags,
                "asset": text("asset"), "asset_id": text("asset_id"), "alt_text": text("alt_text"), "promo": c.flag(raw.get("promo", base["promo"]), f"{where}, promo"),
                "needs": text("needs"), "note": text("note"), "planned_date": slot["date"] if slot else day, "old_post": (slot or {}).get("old_post")}
        post["link_pending"] = post["link_pending"] and not post["link"]
        post["changes"] = [f"{k} was {slot[k]}" for k in ("date", "time", "format", "pillar") if slot and slot[k] and slot[k] != post[k]]
        post["post_text"] = post_text(post["text"], tags)
        limit, way, source = limit_for(self.platforms.get(platform, {"name": platform}), fmt)
        post["chars"], post["max_chars"], post["limit_from"] = COUNTERS[way](post["post_text"]), limit, source
        if post["status"] not in STATUSES:
            c.add(where, f"status is {post['status']!r}. Use {', '.join(STATUSES)}" if post["status"] else f"status is missing. Use {', '.join(STATUSES)}")
        elif post["status"] == "ready":
            self.ready(post, where)
        elif post["status"] == "needs_input" and len(post["needs"].split()) < MIN_NEEDS_WORDS:
            c.add(where, f"needs_input wants needs in {MIN_NEEDS_WORDS} words or more: say what is missing and from whom")
        elif post["status"] == "drop" and not post["note"]:
            c.add(where, "drop wants a note that says why")
        return post

    def ready(self, post: dict, where: str) -> None:
        """What a post must have before it can go out."""
        c, platform = self.c, self.platforms.get(post["platform"])
        if not platform:
            return
        if not post["text"]:
            c.add(where, "a ready post needs its text")
        if post["max_chars"] and post["chars"] > post["max_chars"]:
            c.add(where, f"the text counts {post['chars']}, and the limit is {post['max_chars']} ({post['limit_from']}). Cut {post['chars'] - post['max_chars']}")
        if not post["format"]:
            c.add(where, "format is missing")
        elif post["format"] not in NO_ASSET_NEEDED and not post["asset"]:
            c.add(where, f"asset is missing for {a_post(post['format'])}. Describe it in one line, or write none")
        if post["link"] and not is_web_address(post["link"]):
            c.add(where, f"link {post['link']!r} is not a web address. Start it with https://")
        if platform["links"] != "in_post" and links_in(post["text"]):
            c.add(where, f"the text holds a link, and on {net(post['platform'])} links go " + ("into the first comment" if platform["links"] == "first_comment" else "nowhere")
                  + ". Take it out of the text")
        tags = len(hashtags_in(post["post_text"]))
        most = platform["hashtags_max"]
        if most is not None and tags > most:
            c.add(where, f"{many(tags, 'hashtag')}, and your brief allows {most}")
        elif post["platform"] == "instagram" and tags > INSTAGRAM_HASHTAGS:
            c.add(where, f"{tags} hashtags, and Instagram's developer page allows {INSTAGRAM_HASHTAGS}")
        limit = TITLE_LIMITS.get(post["platform"])
        if post["platform"] in TITLE_NEEDED and not post["title"]:
            c.add(where, f"{net(post['platform'])} needs a title")
        if limit and post["title"] and COUNTERS[limit[1]](post["title"]) > limit[0]:
            c.add(where, f"the title counts {COUNTERS[limit[1]](post['title'])}, and the limit is {limit[0]}")
        for key in WRITTEN_FIELDS:
            found = placeholder_in(" ".join(post[key]) if isinstance(post[key], list) else post[key])
            if found:
                c.add(where, f"{key} still holds the placeholder {found!r}. Fill it in, or set the status to needs_input")

    def shared_assets(self, posts: list[dict]) -> None:
        first: dict[str, dict] = {}
        for p in posts:
            if not p["asset_id"] or p["status"] == "drop" or not p["asset"]:
                continue
            other = first.setdefault(p["asset_id"], p)
            if collapse(other["asset"]) != collapse(p["asset"]):
                self.c.add(f"asset_id {p['asset_id']}", f"{other['slot']} and {p['slot']} describe different assets. Use the same words, or two ids")


def assets_of(posts: list[dict], lead_days: int) -> list[dict]:
    """One row for each thing to make, by the day it must be ready."""
    rows: dict[str, dict] = {}
    for p in sorted(posts, key=lambda p: (p["date"], p["slot"])):
        if p["status"] == "drop" or not p["asset"] or p["asset"].lower().rstrip(".") == "none":
            continue
        row = rows.setdefault(p["asset_id"] or f"a-{p['slot']}", {"asset_id": p["asset_id"] or f"a-{p['slot']}", "formats": [], "asset": p["asset"], "alt_text": "",
                                                                    "first_used": p["date"], "platforms": [], "slots": [], "week": p["week"], "format": p["format"]})
        row["alt_text"] = row["alt_text"] or p["alt_text"]
        for key, value in (("formats", p["format"]), ("platforms", p["platform"]), ("slots", p["slot"])):
            if value and value not in row[key]:
                row[key].append(value)
    for row in rows.values():
        row["due"], row["posts"] = plus(date.fromisoformat(row["first_used"]), -lead_days).isoformat(), len(row["slots"])
    return sorted(rows.values(), key=lambda r: (r["due"], r["asset_id"]))


def tag(p: dict) -> str:
    """How a post is named in a list."""
    return f"{p['slot']} ({net(p['platform'])}, {p['date']})"


def calendar_checks(posts: list[dict], assets: list[dict], brief: dict, today: date) -> list[dict]:
    """What a person should look at before anything is scheduled. None of it stops the calendar."""
    checks: list[dict] = []

    def add(kind: str, line: str) -> None:
        checks.append({"kind": kind, "line": line})

    platforms, items = {p["name"]: p for p in brief["platforms"]}, {i["id"]: i for i in brief["items"]}
    live = [p for p in posts if p["status"] != "drop"]
    written = [p for p in live if p["text"]]
    words = {p["slot"]: text_words(p["text"]) for p in written}
    group = {p["slot"]: p["slot"] for p in written}        # posts with the same words end up under one name
    for i, a in enumerate(written):
        for b in written[i + 1:]:
            if a["platform"] != b["platform"] and likeness(words[a["slot"]], words[b["slot"]], SAME_TEXT) >= SAME_TEXT:
                old, new = group[b["slot"]], group[a["slot"]]
                group = {slot: new if name == old else name for slot, name in group.items()}
    for name in dict.fromkeys(group.values()):
        same = [p for p in written if group[p["slot"]] == name]
        if len(same) > 1:
            add("same words", f"{listed(tag(p) for p in same)} say the same words. Tell it differently on each network.")
    opening: dict[str, list[dict]] = {}
    for p in written:
        opening.setdefault(" ".join(text_words(first_line(p["text"], 10_000))), []).append(p)
    for line, same in opening.items():
        if line and len(same) > 1:
            add("same first line", f"{listed(tag(p) for p in same)} open with the same line: \"{first_line(same[0]['text'], SUMMARY_LETTERS)}\"")
    facts = " \n ".join(brief["facts"])
    for p in live:
        item, old = items.get(p["item"], {}), p["old_post"] or {}
        platform = platforms[p["platform"]]
        # The item's own dates are the user's word too, so "21 January" is no open question.
        known = " \n ".join([facts, item.get("title", ""), item.get("notes", ""), item.get("date", "").replace("-", " "), item.get("end_date", "").replace("-", " "), old.get("text", "")])
        figures = figures_in(" \n ".join((p["title"], p["text"], p["first_comment"])))
        open_ones = [shown for value, shown in figures.items() if value not in figures_in(known, every=True)]
        if open_ones:
            add("figures to confirm", f"{tag(p)}: {', '.join(open_ones)} stands in none of the facts, the notes of the item or the post it repeats.")
        if old and likeness(text_words(p["text"]), text_words(old["text"]), SAME_TEXT) >= SAME_TEXT:
            add("copied from the old post", f"{tag(p)} repeats {old['id']} nearly word for word. Say it in new words.")
        if p["format"] in ALT_TEXT_FORMATS and p["asset"] and p["asset"].lower().rstrip(".") != "none" and not p["alt_text"]:
            add("no alt text", f"{tag(p)}: {a_post(p['format'])} without alt_text.")
        if p["link"] and platform["links"] == "first_comment" and p["status"] == "ready":
            if not p["first_comment"]:
                add("first comment missing", f"{tag(p)} has a link that belongs in the first comment, and first_comment is empty.")
            elif link_key(p["link"]) not in {link_key(u) for u in links_in(p["first_comment"])}:
                add("link not placed", f"{tag(p)}: the first comment does not hold the link.")
        if p["link"] and platform["links"] == "in_post" and p["status"] == "ready" and link_key(p["link"]) not in {link_key(u) for u in links_in(p["text"])}:
            add("link not placed", f"{tag(p)}: links go in the post here, and the text does not hold it.")
        if any(is_this_machine(u) for u in [p["link"], *links_in(p["text"]), *links_in(p["first_comment"])]):
            add("link opens nowhere else", f"{tag(p)}: the link opens only on one computer (a test copy of the site). Put in the public address.")
        if p["link_pending"]:
            room = p["platform"] == "x" and platform["links"] == "in_post" and p["max_chars"] and p["chars"] + X_LINK + 1 > p["max_chars"]
            add("link to come", f"{tag(p)}: the page has no address yet." + (f" The text counts {p['chars']}, so a link of {X_LINK} and a space will not fit." if room else ""))
        if p["platform"] == "instagram" and INSTAGRAM_HASHTAGS_WARN < len(hashtags_in(p["post_text"])) <= INSTAGRAM_HASHTAGS:
            add("hashtags", f"{tag(p)}: {len(hashtags_in(p['post_text']))} hashtags. Instagram's developer page allows {INSTAGRAM_HASHTAGS}; its Help Center was "
                            f"reported to say {INSTAGRAM_HASHTAGS_WARN} on 2026-12-26. Check in the app.")
        if p["platform"] == "bluesky" and p["max_chars"] and p["max_chars"] - NEAR_LIMIT <= p["chars"] <= p["max_chars"]:
            add("close to the limit", f"{tag(p)} counts about {p['chars']} of {p['max_chars']}. The count is an approximation: check it in the app.")
        for key in WRITTEN_FIELDS if p["status"] == "ready" else ():
            for found in re.findall(r"\[[^\[\]]*\]", p[key]) if isinstance(p[key], str) else ():
                add("text in brackets", f"{tag(p)}: {found} in {key} looks like a note to yourself. Take it out if readers should not see it.")
        if p["date"] in brief["avoid_dates"]:
            add("a day without posts", f"{tag(p)} stands on a day on which the brief wants no posts.")
        if p["text"][:1] in FORMULA_MARKS:
            add("apostrophe in the sheet", f"{tag(p)} begins with {p['text'][:1]!r}, so calendar.csv puts an apostrophe in front. Take it out when you copy the text.")
    for (name, day), n in sorted(Counter((p["platform"], p["date"]) for p in live).items(), key=lambda e: (e[0][1], e[0][0])):
        if n > brief["rules"]["max_per_day"]:
            add("too many on one day", f"{net(name)} has {n} posts on {day}, and the brief allows {brief['rules']['max_per_day']}.")
    most = brief["promo"]["max_share"]
    selling = sum(p["promo"] for p in live)
    if most is not None and live and 100 * selling / len(live) > most + 1e-9:
        add("selling posts", f"{selling} of {len(live)} posts sell ({percent(selling / len(live), 0)}), and the brief allows {most:g}%.")
    for pillar in brief["pillars"]:
        share = 100 * sum(p["pillar"] == pillar["name"] for p in live) / len(live) if live else pillar["share"]
        if abs(share - pillar["share"]) > PILLAR_TOLERANCE + 1e-9:
            add("theme off its share", f"{pillar['name']} has {share:.0f}% of the posts, and the brief wants {pillar['share']:g}%.")
    for a in assets:
        if a["due"] < today.isoformat():
            add("asset due already", f"{a['asset_id']} was due on {a['due']}, before today ({today}). First used on {a['first_used']} in {a['slots'][0]}. Make it now, or move the post.")
    for line in work_a_week(assets, brief["capacity"]):
        add("more than can be made", line)
    return checks


def ics_text(text: str) -> str:
    """A TEXT value (RFC 5545, 3.3.11): a backslash, a semicolon and a comma get a backslash, a line break becomes \\n."""
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text.replace("\r\n", "\n").replace("\r", "\n"))
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def ics_line(line: str) -> str:
    """One content line, folded so that no line is longer than 75 octets, and never inside a character (RFC 5545, 3.1)."""
    pieces, piece, size = [], "", 0
    for c in line:
        octets = len(c.encode("utf-8", "replace"))
        if size + octets > 75:
            pieces.append(piece)
            piece, size = " ", 1
        piece, size = piece + c, size + octets
    return "\r\n".join(pieces + [piece]) + "\r\n"


def calendar_ics(posts: list[dict], today: date) -> str:
    """One entry for each post that goes out or waits. The UID keeps the day first planned, so a moved post updates its entry."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{TOOL}//EN"]
    for p in posts:
        if p["status"] == "drop":
            continue
        opening = first_line(p["text"], SUMMARY_LETTERS) or p["item_title"] or said(p["role"])
        head = f"{net(p['platform'])}, {said(p['format']) or 'format open'}: {opening}"
        body = [("NEEDS INPUT: " + p["needs"]) if p["status"] == "needs_input" else "Status: ready"]
        body += ([f"Title: {p['title']}"] if p["title"] else []) + ([p["post_text"]] if p["post_text"] else [])
        body += [f"Link: {p['link']}"] if p["link"] else ["Link: still to come"] if p["link_pending"] else []
        body += [f"{name}: {p[key]}" for name, key in (("First comment", "first_comment"), ("Asset", "asset")) if p[key]]
        lines += ["BEGIN:VEVENT", f"UID:{p['slot']}-{p['planned_date'].replace('-', '')}@{TOOL}.example", f"DTSTAMP:{today:%Y%m%d}T000000Z"]
        if p["time"]:
            begin = datetime.fromisoformat(f"{p['date']}T{p['time']}")
            lines += [f"DTSTART:{begin:%Y%m%dT%H%M%S}", f"DTEND:{begin + timedelta(minutes=EVENT_MINUTES):%Y%m%dT%H%M%S}"]
        else:
            day = date.fromisoformat(p["date"])
            lines += [f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{plus(day, 1):%Y%m%d}"]
        lines += [f"SUMMARY:{ics_text(head)}", f"DESCRIPTION:{ics_text(chr(10).join(body))}", "END:VEVENT"]
    return "".join(ics_line(line) for line in lines + ["END:VCALENDAR"])


def cmd_finalize(args, today: date) -> int:
    out = run_folder(args.out)
    data = load_json(os.path.join(out, SLOTS), "Run slots first.")
    if os.path.exists(os.path.join(out, REVIEW)) and not args.force:
        raise InputProblem(f"{out} was reviewed already. A new calendar would no longer fit {REVIEW}. Add --force if you want that.")
    brief, brief_path = data["brief"], os.path.join(out, BRIEF)
    if data["brief_file"] == BRIEF and os.path.exists(brief_path):
        # Facts, limits and notes may have been added since. What decides the slots must be the same.
        brief, problems = check_brief(load_json(brief_path, ""), past_posts(out)[1])
        if problems:
            raise refuse(brief_path, problems)
        if shape_of(brief) != shape_of(data["brief"]):
            raise InputProblem(f"{brief_path} was changed in a way that changes the slots. Run slots again with --force, or undo the change.")
    path = args.calendar or os.path.join(out, CALENDAR_IN)
    entries = Entries(data, brief)
    posts = entries.read(load_json(path, f"Fill in {CALENDAR_TEMPLATE} and save it as {CALENDAR_IN}."))
    if entries.c.problems:
        raise refuse(path, entries.c.problems)
    order = [p["name"] for p in brief["platforms"]]
    posts.sort(key=lambda p: (p["status"] == "drop", p["date"], p["time"], order.index(p["platform"]), p["slot"]))
    live = [p for p in posts if p["status"] != "drop"]
    assets = assets_of(posts, brief["capacity"]["lead_days"])
    checks = calendar_checks(posts, assets, brief, today)
    last = window_of(brief)[1]
    calendar = {"tool": TOOL, "made_on": today.isoformat(), "slots_id": data["slots_id"], "window": data["window"], "review_from": plus(last, SETTLE_DAYS).isoformat(),
                "counts": {s: sum(p["status"] == s for p in posts) for s in STATUSES}, "mix": mix_of(live), "checks": checks, "not_placed": data["not_placed"],
                "left_out": data["left_out"], "brief": brief, "assets": assets, "posts": posts}
    paths = [os.path.join(out, name) for name in (CALENDAR, SUMMARY, "calendar.csv", "assets.csv", "calendar.ics")]
    save_json(paths[0], calendar)
    save_text(paths[1], summary_markdown(calendar))
    save_csv(paths[2], [{**p, "hashtags": " ".join(p["hashtags"])} for p in posts], CALENDAR_COLUMNS)
    save_csv(paths[3], [{**a, "format": a["formats"]} for a in assets], ASSET_COLUMNS)
    save_text(paths[4], calendar_ics(posts, today))
    print("Posts: " + ", ".join(f"{said(s)} {n}" for s, n in calendar["counts"].items()) + f". Assets to make: {len(assets)}.")
    print("Check before you schedule: " + (", ".join(f"{kind} {n}" for kind, n in Counter(c["kind"] for c in checks).items()) or "nothing") + ".")
    print("Nothing was posted or scheduled.")
    print("Saved: " + ", ".join(paths))
    print(f"Next: read {paths[1]}, write social-calendar.md from it, and review the month from {calendar['review_from']} on.")
    return 0


def summary_markdown(data: dict) -> str:
    brief, posts = data["brief"], data["posts"]
    live = [p for p in posts if p["status"] != "drop"]
    weeks = range(1, data["window"]["weeks"] + 1)
    lines = [f"# Social calendar from {data['window']['first']} to {data['window']['last']}", "",
             f"{data['counts']['ready']} ready, {data['counts']['needs_input']} waiting for input, {data['counts']['drop']} dropped. Nothing was posted or scheduled.", "",
             "## Posts by network and week", ""]
    counts = Counter((p["platform"], p["week"]) for p in live)
    lines += md_table(["Network"] + [f"Week {w}" for w in weeks] + ["All"], [
        [net(p["name"])] + [counts[(p["name"], w)] for w in weeks] + [sum(counts[(p["name"], w)] for w in weeks)] for p in brief["platforms"]])
    lines += ["", "## Mix", ""] + mix_tables(brief, data["mix"], len(live))
    lines += [f"Posts that sell: {sum(p['promo'] for p in live)} of {len(live)}"
              + (f". The brief allows {brief['promo']['max_share']:g}%." if brief["promo"]["max_share"] is not None else "."), "", "## Assets to make, by week of first use", ""]
    for week in weeks:
        ours = [a for a in data["assets"] if a["week"] == week]
        if ours:
            lines += [f"**Week {week}**", ""] + md_table(["Due", "Id", "Format", "What", "First used", "Posts"], [
                [a["due"], a["asset_id"], said(", ".join(a["formats"])), a["asset"], a["first_used"], ", ".join(a["slots"])] for a in ours]) + [""]
    if not data["assets"]:
        lines += ["None.", ""]
    lines += ["## Check before you schedule", ""]
    kinds = list(dict.fromkeys(c["kind"] for c in data["checks"]))
    for kind in kinds:
        lines += [f"**{kind[0].upper()}{kind[1:]}**", ""] + bullets(md(c["line"]) for c in data["checks"] if c["kind"] == kind) + [""]
    if not kinds:
        lines += ["Nothing.", ""]
    lines += ["## Needs your input", ""] + bullets(tag(p) + (f", {md(about)}" if (about := p["item_title"] or first_line(p["text"], 60)) else "") + f": {md(p['needs'])}" for p in posts if p["status"] == "needs_input")
    lines += ["", "## Dropped", ""] + bullets(f"{tag(p)}: {md(p['note'])}" for p in posts if p["status"] == "drop")
    changed = [f"{tag(p)}: {'; '.join(p['changes'])}." for p in posts if p["changes"]]
    lines += ["", "## Changed against the slots", ""] + bullets((md(c) for c in changed), "Nothing.")
    lines += ["", "## Not placed", ""] + bullets(f"{md(s['item_title'])}, {said(s['role'])} on {net(s['platform'])}: {md(s['why'])}." for s in data["not_placed"])
    lines += ["", "## Which lengths were checked", ""]
    for platform in brief["platforms"]:
        ours = [p for p in live if p["platform"] == platform["name"] and p["text"]]
        limits = sorted({(p["max_chars"], p["limit_from"]) for p in ours if p["max_chars"]})
        if limits:
            lines += [f"- {md(net(platform['name']))}: against {limit:,} ({source}). The longest text counts "
                      f"{max(p['chars'] for p in ours if p['max_chars'] == limit):,}." for limit, source in limits]
        elif ours:
            lines.append(f"- {md(net(platform['name']))}: not checked. No limit was found on a page of the network. Set max_chars in the brief to have one checked.")
    lines += ["", "## Next look", "", f"The month can be reviewed from {data['review_from']} on: the last day plus {SETTLE_DAYS} days, so the last posts have collected results."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Step 5: review
# ---------------------------------------------------------------------------

def match_posts(planned: list[dict], exported: list[dict], days: int) -> dict[str, tuple[dict, float]]:
    """{slot: (exported post, likeness)}. The best pairs are joined first, and no post is used twice."""
    pairs = []
    exported_words = {id(e): text_words(e["text"]) for e in exported}
    for p in planned:
        texts = [w for w in (text_words(p["text"]), text_words(p["title"])) if w]
        for e in exported:
            apart = abs((date.fromisoformat(e["date"]) - date.fromisoformat(p["date"])).days)
            if e["platform"] != p["platform"] or apart > days:
                continue
            alike = max((likeness(words, exported_words[id(e)]) for words in texts), default=0.0)
            same_link = bool(p["link"]) and link_key(p["link"]) in {link_key(u) for u in links_in(e["text"])}
            if alike >= MATCH_TEXT or same_link:
                pairs.append((-round(alike, 6), apart, p["status"] != "ready", p["date"], p["slot"], e["id"], p, e))
    found, used = {}, set()
    for minus, _, _, _, slot, post_id, _, e in sorted(pairs, key=lambda x: x[:6]):
        if slot not in found and post_id not in used:
            found[slot] = (e, -minus)
            used.add(post_id)
    return found


def cmd_review(args, today: date) -> int:
    out = run_folder(args.out)
    calendar = load_json(os.path.join(out, CALENDAR), "Run finalize first: the review compares with the finished calendar.")
    brief = calendar["brief"]
    first, last = (date.fromisoformat(calendar["window"][k]) for k in ("first", "last"))
    files, posts, doubles = read_exports(args)
    exported = exported_day(args.exported, posts)
    for number, p in enumerate(posts, 1):
        p["id"] = f"r{number:04d}"
    describe_posts(posts, brief["pillars"])
    networks = {name: compare_posts(found, brief["goal"], plus(last, 1 - args.days), last, exported) for name, found in by_network(posts, [p["name"] for p in brief["platforms"]]).items()}
    matches = match_posts([p for p in calendar["posts"] if p["status"] != "drop" and (p["text"] or p["link"])], posts, args.match_days)
    rows = []
    for p in calendar["posts"]:
        facts, hit = networks.get(p["platform"]), matches.get(p["slot"])
        row = {"slot": p["slot"], "platform": p["platform"], "planned_date": p["date"], "calendar_status": p["status"], "what_changed": "", "format": p["format"],
               "pillar": p["pillar"], "role": p["role"], "item": p["item"], "item_title": p["item_title"], "first_line": first_line(p["text"])}
        if hit:
            e, alike = hit
            late = (date.fromisoformat(e["date"]) - date.fromisoformat(p["date"])).days
            changes = ([f"{many(abs(late), 'day')} {'late' if late > 0 else 'early'}"] if late else []) + (["other words"] if alike < SAME_TEXT else [])
            changes += ["it was waiting for input in the calendar"] if p["status"] == "needs_input" else []
            row.update(status="posted_changed" if late or alike < SAME_TEXT else "posted", what_changed="; ".join(changes), posted_date=e["date"], similarity=round(alike, 2),
                       post=e["id"], post_first_line=e["first_line"], permalink=e["permalink"], settled=e["settled"],
                       **{k: e[k] for k in ("seen", "interactions", "rate", "clicks", "index", "indexes")})
        elif p["status"] != "ready":
            row.update(status="not_planned_to_post", what_changed="waiting for input" if p["status"] == "needs_input" else "dropped")
        elif not facts or not facts["first_post"] <= p["date"] <= facts["last_post"]:
            row.update(status="outside_export", what_changed="no file for this network" if not facts else f"the file covers {facts['first_post']} to {facts['last_post']}")
        else:
            row["status"] = "not_found"
        rows.append(row)
    used = {row.get("post") for row in rows}
    unplanned = [{k: p[k] for k in ("id", "platform", "date", "format", "pillar", "first_line", "permalink", "seen", "interactions", "rate", "clicks", "index", "indexes")}
                 for p in posts if first.isoformat() <= p["date"] <= last.isoformat() and p["id"] not in used]
    warnings = [f"{net(p['name'])}: no file has posts from it, so nothing can be said about its part of the plan." for p in brief["platforms"] if p["name"] not in networks]
    for name, facts in networks.items():
        after = sum(r["platform"] == name and r["status"] == "outside_export" and r["planned_date"] > facts["last_post"] for r in rows)
        if after:
            warnings.append(f"{net(name)}: its file ends on {facts['last_post']}, and {many(after, 'planned post')} {'lies' if after == 1 else 'lie'} after it. "
                            "Nothing can be said about " + ("it." if after == 1 else "them."))
        if facts["too_fresh"]:
            warnings.append(f"{net(name)}: {many(facts['too_fresh'], 'post')} younger than {SETTLE_DAYS} days on {facts['exported']} "
                            + ("has" if facts["too_fresh"] == 1 else "have") + " no index."
                            + ("" if exported else " If the file was made later, pass --exported with that day."))
    if doubles:
        warnings.append(f"{many(doubles, 'row')} left out, because the same post was read before.")
    indexed = sorted((r for r in rows if r.get("index") is not None), key=lambda r: (-r["index"], r["slot"]))
    best = indexed[:BEST_SHOWN]
    data = round_numbers({
        "tool": TOOL, "made_on": today.isoformat(), "slots_id": calendar["slots_id"], "goal": brief["goal"], "window": calendar["window"], "compared_with_days": args.days,
        "files": file_facts(files), "warnings": warnings, "networks": networks,
        "counts": {s: sum(r["status"] == s for r in rows) for s in ("posted", "posted_changed", "not_found", "outside_export", "not_planned_to_post")},
        "tables": {key: outcome_table(rows, key) for key in ("platform", "pillar", "format", "role")}, "best": [r["slot"] for r in best],
        "weakest": [r["slot"] for r in reversed(indexed) if r not in best][:BEST_SHOWN], "unplanned": unplanned,
        "unplanned_that_did_well": [u["id"] for u in unplanned if (u["index"] or 0) >= UNPLANNED_INDEX], "posts": rows})
    paths = [os.path.join(out, name) for name in (REVIEW, REVIEW_MD, "review.csv")]
    save_json(paths[0], data)
    save_text(paths[1], review_markdown(data))
    save_csv(paths[2], [{**r, "rate": None if r.get("rate") is None else round(r["rate"], 4), "index": None if r.get("index") is None else round(r["index"], 2)}
                        for r in data["posts"]] + [{**u, "status": "unplanned", "posted_date": u["date"], "post_first_line": u["first_line"], "first_line": "",
                                                    "rate": None if u["rate"] is None else round(u["rate"], 4), "index": None if u["index"] is None else round(u["index"], 2)}
                                                   for u in data["unplanned"]], REVIEW_COLUMNS)
    print("Planned posts: " + ", ".join(f"{said(s)} {n}" for s, n in data["counts"].items()) + f". Unplanned posts in the window: {len(unplanned)}.")
    for line in mapping_lines(files):
        print(line)
    for line in warnings:
        print(f"Warning: {line}")
    print("Saved: " + ", ".join(paths))
    print(f"Next: read {paths[1]} with the user, then start the next calendar with brief --previous {out}.")
    return 0


def outcome_table(rows: list[dict], key: str) -> list[dict]:
    table = []
    for value in sorted({r[key] for r in rows if r["calendar_status"] == "ready" or r["status"].startswith("posted")}):
        ours = [r for r in rows if r[key] == value and (r["calendar_status"] == "ready" or r["status"].startswith("posted"))]
        indexes = [r["index"] for r in ours if r.get("index") is not None]
        table.append({"value": value, "planned": len(ours), "posted": sum(r["status"].startswith("posted") for r in ours),
                      "cannot_tell": sum(r["status"] == "outside_export" for r in ours), "with_index": len(indexes), "median_index": median(indexes)})
    return table


def review_markdown(data: dict) -> str:
    rows = {r["slot"]: r for r in data["posts"]}
    counts = data["counts"]
    lines = [f"# Review of the calendar from {data['window']['first']} to {data['window']['last']}", "", "## Read this first", ""] + bullets((md(w) for w in data["warnings"]), "No warnings.")
    lines += ["", "## Planned and posted", ""] + md_table(["Outcome", "Posts", "Meaning"], [
        ["posted", counts["posted"], f"on its day, in the planned words or nearly ({SAME_TEXT:.0%} alike or more)"], ["posted, changed", counts["posted_changed"], "on another day or in other words"],
        ["not found", counts["not_found"], "not posted, or posted in quite other words, or missing from the file"],
        ["outside the export", counts["outside_export"], "the file does not cover its day, so nothing can be said"],
        ["not planned to post", counts["not_planned_to_post"], "dropped, or still waiting for input"], ["unplanned", len(data["unplanned"]), "in the file, and answers no planned post"]])
    lines += ["", "\"Not found\" does not prove that a post was forgotten. Ask before you say so."]
    for title, status in (("Posted with a change", "posted_changed"), ("Not found", "not_found"), ("Outside the export", "outside_export")):
        lines += ["", f"### {title}", ""] + bullets(f"{r['slot']} ({net(r['platform'])}, {r['planned_date']}), {md(r['first_line'])}" + (f": {md(r['what_changed'])}." if r["what_changed"] else "")
                                                    for r in data["posts"] if r["status"] == status)
    lines += ["", "## How it did", "", f"A post is compared with the middle post of its own network over the {data['compared_with_days']} days to {data['window']['last']}. "
              f"1.00 is a usual post. A line with fewer than {MIN_GROUP} posts is a story, not a finding (rule of thumb).", ""]
    lines += bullets(f"{md(net(n))}: {md(f['why'])}" for n, f in data["networks"].items()) + [""]
    for key, title in (("platform", "Network"), ("pillar", "Theme"), ("format", "Format"), ("role", "Role")):
        lines += md_table([title, "Planned", "Posted", "Outside the export", "With an index", "Middle index"], [
            [net(t["value"]) if key == "platform" else said(t["value"]) or "none", t["planned"], t["posted"], t["cannot_tell"], t["with_index"], num(t["median_index"], 2)]
            for t in data["tables"][key]]) + [""]

    def outcome(ids):
        return md_table(["Slot", "Network", "Posted", "Role", "Theme", "First line", "Seen", "Interactions", "Rate", "Index"], [
            [r["slot"], net(r["platform"]), r["posted_date"], said(r["role"]), r["pillar"], r["first_line"], num(r["seen"]), num(r["interactions"]), percent(r["rate"], 2), num(r["index"], 2)]
            for r in (rows[i] for i in ids)]) if ids else ["None."]

    lines += ["## Best planned posts", ""] + outcome(data["best"]) + ["", "## Weakest planned posts", ""] + outcome(data["weakest"])
    lines += ["", "## Unplanned posts", ""]
    lines += md_table(["Id", "Network", "Date", "First line", "Seen", "Interactions", "Index", ""], [
        [u["id"], net(u["platform"]), u["date"], u["first_line"], num(u["seen"]), num(u["interactions"]), num(u["index"], 2),
         "did well: ask what it was" if u["id"] in data["unplanned_that_did_well"] else ""] for u in data["unplanned"]]) if data["unplanned"] else ["None."]
    lines += ["", "## How the files were read", ""] + bullets(md(line) for line in mapping_lines(data["files"]))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def _whole(least: int, most: int | None = None):
    """An argparse type: a whole number in a range."""
    def convert(text: str) -> int:
        value = int(text)
        if value < least or (most is not None and value > most):
            raise argparse.ArgumentTypeError(f"must be {least} or more" if most is None else f"must be from {least} to {most}")
        return value
    convert.__name__ = "whole number"
    return convert


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Plan a month of social posts from your own material, and check it afterwards. Nothing is posted.")
    commands = parser.add_subparsers(dest="command", required=True)

    brief = commands.add_parser("brief", help="write the form the plan is built from")
    brief.add_argument("--start", metavar="YYYY-MM-DD", help="first day of the calendar (default: the first Monday after today)")
    brief.add_argument("--weeks", type=_whole(1, MAX_WEEKS), default=DEFAULT_WEEKS, help=f"length, 1 to {MAX_WEEKS} weeks (default %(default)s)")
    brief.add_argument("--platform", action="append", default=[], metavar="NAME", help="a network, such as linkedin; repeat it for each")
    brief.add_argument("--topics", metavar="DIR", help="run folder of a finalized content-topic-research-plan")
    brief.add_argument("--gaps", metavar="DIR", help="run folder of a finalized content-gap-analysis")
    brief.add_argument("--refresh", metavar="DIR", help="run folder of a finalized content-refresh-plan")
    brief.add_argument("--audit", metavar="DIR", help="run folder of a finalized content-blog-audit: pages worth sharing again")
    brief.add_argument("--evergreen", type=_whole(0), default=EVERGREEN, help="pages to take from --audit at most (default %(default)s)")
    brief.add_argument("--items", metavar="FILE", help="your own list of dates and pages, CSV or JSON")
    brief.add_argument("--previous", metavar="DIR", help="run folder of the last calendar")

    learn = commands.add_parser("learn", help="read files of past posts and compare them")
    learn.add_argument("--days", type=_whole(7), default=DEFAULT_DAYS, help="days of past posts to compare (default %(default)s)")
    learn.add_argument("--until", metavar="YYYY-MM-DD", help="last day of that period (default: the latest post)")
    learn.add_argument("--goal", choices=GOALS, help="the result to compare by (default: the goal of the brief, else engagement)")

    slots = commands.add_parser("slots", help="turn the filled brief into dated places for posts")
    slots.add_argument("--brief", metavar="FILE", help=f"the filled brief (default: {BRIEF} in the run folder)")
    finalize = commands.add_parser("finalize", help="check the written posts and write the calendar files")
    finalize.add_argument("--calendar", metavar="FILE", help=f"the filled calendar (default: {CALENDAR_IN} in the run folder)")

    review = commands.add_parser("review", help="compare the calendar with what was posted")
    review.add_argument("--match-days", type=_whole(0), default=MATCH_DAYS, help="days a post may be off its plan (default %(default)s)")
    review.add_argument("--days", type=_whole(7), default=DEFAULT_DAYS, help="days before the end of the calendar that give the usual level (default %(default)s)")

    for command in (learn, review):
        command.add_argument("--posts", action="append", required=True, metavar="[NAME=]FILE", help="a file of past posts, such as linkedin=posts.xlsx; repeat it for each")
        command.add_argument("--map", action="append", default=[], metavar="[NAME.]FIELD=HEADER", help='use this column, such as linkedin.date="Created date"')
        command.add_argument("--date-order", choices=("dmy", "mdy"), help="day or month first, when a file does not settle it")
        command.add_argument("--sheet", metavar="NAME", help="the sheet of an XLSX file (default: the first)")
        command.add_argument("--exported", metavar="YYYY-MM-DD", help="the day on which the files were made (default: the latest post of each network)")
    for command in (brief, learn, slots, finalize, review):
        command.add_argument("--out", metavar="DIR", help="the run folder (default: ./social-calendar-START, or the only such folder here)")
        command.add_argument("--today", metavar="YYYY-MM-DD", help="date to count from (default: today)")
    for command, what in ((brief, f"write a new form although {BRIEF} exists"), (slots, f"make new slots although {CALENDAR_IN} exists"),
                          (finalize, "write the calendar again although it was reviewed")):
        command.add_argument("--force", action="store_true", help=what)
    return parser


def main(argv: list[str] | None = None, now=datetime.now) -> int:
    args = build_parser().parse_args(argv)
    commands = {"brief": cmd_brief, "learn": cmd_learn, "slots": cmd_slots, "finalize": cmd_finalize, "review": cmd_review}
    try:
        return commands[args.command](args, to_day(args.today, "--today") if args.today else now().date())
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
