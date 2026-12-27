#!/usr/bin/env python3
"""Read files of past social posts: exports of a network, exports of a scheduler, or a sheet kept by hand.

A module, not a tool of its own. It takes CSV, TSV and XLSX, finds the header row, matches the columns by the words in
their headers, settles the order of day and month for the whole file, and returns one row for each post.

- read_posts reads one file and says which header it used for which field, and what it left out.
- merge_posts joins several files and keeps each post once.

No network documents the column names of its export, so none is claimed here: every match is a guess by words, it is
always reported, and the caller can override it.

Input that cannot be used raises InputProblem, with a message meant for the user. A value that is not known is None,
never zero.

Standard library only. Python 3.8+. It makes no network request.
"""
from __future__ import annotations

import csv
import io
import os
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib
from datetime import date, datetime, timedelta

MAX_BYTES = 50 * 1024 * 1024    # the most a file may hold once unpacked: a guard against files built to fill the memory
MAX_ROWS = 50_000               # rows read from one file, for the same reason
MAX_COLUMNS = 500               # cells further right are not read, for the same reason
HEADER_ROWS = 15                # the header is looked for in this many rows, because some files start with notes
EXAMPLES = 3                    # values quoted when something could not be read

FIELDS = ("date", "text", "permalink", "format", "platform", "id", "impressions", "reach", "views", "likes", "comments",
          "shares", "saves", "clicks", "engagements", "follows")
COUNTS = FIELDS[6:]

# Header words for each field, the best first. They follow from what the words mean, not from any network's document.
HEADER_WORDS = {
    "date": ["publish time", "published time", "publish date", "published date", "date published", "published at", "published on",
             "published", "posted on", "posted at", "post date", "date posted", "posted", "post time", "created date",
             "created at", "created time", "created on", "date created", "created", "date and time", "date time", "date", "day"],
    "text": ["post text", "tweet text", "caption", "message", "text", "description", "post content", "content", "copy", "what we wrote",
             "wrote", "post title", "video title", "pin title", "title", "post", "tweet"],
    "permalink": ["permalink", "post link", "post url", "tweet permalink", "video link", "video url", "url", "link", "address"],
    "format": ["post type", "content type", "media type", "format", "type"],
    "platform": ["network", "platform", "social network", "channel"],
    "id": ["post id", "tweet id", "content id", "video id", "media id", "pin id", "id"],
    "impressions": ["total impressions", "impressions"],
    "reach": ["total reach", "reach", "accounts reached", "people reached", "unique impressions", "unique views", "unique viewers"],
    "views": ["total views", "video views", "post views", "views", "plays"],
    "likes": ["total likes", "likes", "reactions", "like", "favorites", "favourites", "hearts"],
    "comments": ["total comments", "comments", "comment", "replies", "reply"],
    "shares": ["total shares", "shares", "share", "reposts", "repost", "retweets", "boosts", "repins"],
    "saves": ["total saves", "saves", "saved", "save", "bookmarks", "bookmark"],
    "clicks": ["link clicks", "url clicks", "outbound clicks", "total clicks", "clicks"],
    "engagements": ["total engagements", "engagements", "total interactions", "interactions", "engagement"],
    "follows": ["new follows", "new followers", "follows", "followers gained", "subscribers gained"],
}
# A share, an average or a price is never a count, whatever else the header says.
NOT_A_COUNT_RE = re.compile(r"\b(?:rate|ratio|percent|percentage|pct|ctr|cvr|per|avg|average|mean|cost|cpc|cpm|spend|time|duration|goal)\b"
                            r"|click through|clickthrough")
NOT_A_DATE_RE = re.compile(r"\b(?:updated|modified|edited|joined|range|period|until)\b")
NOT_A_LINK_RE = re.compile(r"\b(?:clicks?|taps?|image|thumbnail|bio|profile|account)\b")
NOT_AN_ID_RE = re.compile(r"\b(?:account|page|profile|user|campaign|ad)\b")
NOT_A_TEXT_RE = re.compile(r"\b(?:id|type|link|url|account|author|by|alt|status|date|time|day)\b")
PART_OF_A_COUNT_RE = re.compile(r"\b(?:paid|sponsored|organic|unique|video|3 second|viral|non follower|follower)\b")
KINDS_OF_ACTION = [re.compile(p) for p in (r"\b(?:likes?|reactions?)\b", r"\b(?:comments?|replies)\b", r"\b(?:shares?|reposts?)\b",
                                           r"\b(?:saves?|bookmarks?)\b", r"\bclicks?\b")]

PLATFORM_ALIASES = {
    "twitter": "x", "x twitter": "x", "twitter x": "x", "x com": "x", "ig": "instagram", "insta": "instagram", "fb": "facebook",
    "facebook page": "facebook", "gbp": "google-business", "gmb": "google-business", "google business": "google-business",
    "google business profile": "google-business", "google my business": "google-business", "google": "google-business",
    "yt": "youtube", "you tube": "youtube", "linked in": "linkedin", "li": "linkedin", "linkedin page": "linkedin",
    "linkedin profile": "linkedin", "tik tok": "tiktok", "tt": "tiktok", "pin": "pinterest", "bsky": "bluesky"}
KNOWN_PLATFORMS = ("x", "linkedin", "facebook", "instagram", "threads", "tiktok", "youtube", "pinterest", "bluesky", "mastodon",
                   "google-business")

FORMATS = ("text", "image", "carousel", "video", "short_video", "link", "story", "live", "poll", "document", "other")
# The first that fits wins, so the narrow kinds stand before the wide ones.
FORMAT_WORDS = [
    ("carousel", re.compile(r"carousel|album|sidecar|gallery|multi\w* (?:image|photo|picture)|\b(?:images|photos)\b")),
    ("short_video", re.compile(r"\breels?\b|\bshorts?\b")),
    ("story", re.compile(r"\bstor(?:y|ies)\b")),
    ("live", re.compile(r"\blive\b")),
    ("poll", re.compile(r"\bpolls?\b")),
    ("document", re.compile(r"\bdocuments?\b|\bpdf\b|\bslides?\b")),
    ("video", re.compile(r"\bvideos?\b|\bclips?\b")),
    ("image", re.compile(r"\bimages?\b|\bphotos?\b|\bpictures?\b|\bpins?\b")),
    ("link", re.compile(r"\blinks?\b|\barticles?\b|\burls?\b")),
    ("text", re.compile(r"\btext\b|\bstatus\b")),
]

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTH_PATTERN = (r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|"
                 r"nov(?:ember)?|dec(?:ember)?)")
WEEKDAY_RE = re.compile(r"^(?:mon|tues?|wed(?:nes)?|thu(?:rs?)?|fri|sat(?:ur)?|sun)(?:day)?\.?,?\s+", re.IGNORECASE)
TIME_PATTERN = (r"(?:(?:\s*,\s*|\s+at\s+|\s*T\s*|\s+-\s+|\s+)(?P<hour>\d{1,2})(?::(?P<minute>\d{2})(?::\d{2}(?:\.\d+)?)?)?"
                r"\s*(?P<half>[ap]\.?m\.?)?\s*(?:Z|UTC|GMT|\(?(?:UTC|GMT)?[+-]\d{2}:?\d{2}\)?)?)?")
YEAR_FIRST_RE = re.compile(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})" + TIME_PATTERN, re.IGNORECASE)
NUMBERS_RE = re.compile(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})" + TIME_PATTERN, re.IGNORECASE)
MONTH_FIRST_RE = re.compile(MONTH_PATTERN + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})" + TIME_PATTERN, re.IGNORECASE)
DAY_FIRST_RE = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?[\s-]+" + MONTH_PATTERN + r"\.?,?[\s-]+(\d{4})" + TIME_PATTERN, re.IGNORECASE)

UNKNOWN_COUNTS = {"", "-", "--", "\u2013", "\u2014", "n/a", "na", "n.a.", "null", "none", "unknown", "not available"}
SPACES_RE = re.compile(r"[\s\u00a0\u202f'\u2019]")
GROUPED_RE = re.compile(r"\d{1,3}(?:([,.])\d{3})(?:\1\d{3})*")
SCIENTIFIC_RE = re.compile(r"\d(?:[.,]\d+)?E\+?\d+", re.IGNORECASE)

OLD_EXCEL = b"\xd0\xcf\x11\xe0"
SAVE_AS = "Open it in any spreadsheet program, save it as XLSX or CSV, and pass that file."


class InputProblem(Exception):
    """Something the user can fix. Printed on stderr with exit code 2."""


# ---------------------------------------------------------------------------
# Words, numbers and dates
# ---------------------------------------------------------------------------

def header_words(header) -> str:
    """"PublishTime", "Publish_time" and "publish time:" all become "publish time"."""
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(header))
    return " ".join(re.sub(r"[^\w%]|_", " ", spaced).lower().split())


def platform_name(text) -> str:
    """The name of a network in one spelling: "Twitter" is x, "Google Business Profile" is google-business."""
    words = header_words(text)
    return PLATFORM_ALIASES.get(words, "-".join(words.split()))


def format_name(text) -> str | None:
    """The kind of post, folded into FORMATS. None when the file does not say."""
    words = header_words(text or "")
    if not words or words in UNKNOWN_COUNTS:
        return None
    return next((name for name, pattern in FORMAT_WORDS if pattern.search(words)), "other")


def parse_count(value) -> int | None:
    """A count, or None when it is not known. "1,234", "1 234", "1.2K" and "3.4M" are read. A dash is unknown, not zero."""
    if isinstance(value, (int, float)):
        return int(round(value)) if value >= 0 else None
    text = SPACES_RE.sub("", str(value or ""))
    match = re.fullmatch(r"(\d+(?:[.,]\d+)?)([KkMm])", text)
    if match:
        return int(round(float(match.group(1).replace(",", ".")) * (1_000 if match.group(2) in "Kk" else 1_000_000)))
    if GROUPED_RE.fullmatch(text):
        return int(re.sub(r"[.,]", "", text))
    match = re.fullmatch(r"(\d+)(?:[.,]0+)?", text)
    return int(match.group(1)) if match else None


def _clock(match) -> str | None:
    """The time of a date match as HH:MM, "" when it has none, None when it cannot be a time."""
    hour, minute, half = match.group("hour"), match.group("minute"), (match.group("half") or "").replace(".", "").lower()
    if hour is None:
        return ""
    if minute is None and not half:
        return None
    hour, minute = int(hour), int(minute or 0)
    if half:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if half == "pm" else 0)
    return f"{hour:02d}:{minute:02d}" if hour < 24 and minute < 60 else None


def _date(year, month, day) -> date | None:
    try:
        return date(int(year), int(month), int(day))
    except ValueError:
        return None


def split_date(value) -> dict | None:
    """What a date cell says: {"day": date, "time": "HH:MM" or ""}, or {"pair": (first, second), "year": n, "time": ...} when
    day and month are both numbers and only the whole file can tell which is which. None when it is no date.

    A time is kept as it is written. A "Z" or an offset is read over and nothing is converted.
    """
    text = WEEKDAY_RE.sub("", " ".join(str(value or "").replace("\u202f", " ").replace("\u00a0", " ").split()))
    for pattern, order in ((YEAR_FIRST_RE, (1, 2, 3)), (MONTH_FIRST_RE, (3, 1, 2)), (DAY_FIRST_RE, (3, 2, 1)), (NUMBERS_RE, None)):
        match = pattern.fullmatch(text)
        if not match:
            continue
        time = _clock(match)
        if time is None:
            return None
        if order is None:
            first, second = int(match.group(1)), int(match.group(2))
            possible = _date(match.group(3), first, second) or _date(match.group(3), second, first)
            return {"pair": (first, second), "year": int(match.group(3)), "time": time} if possible else None
        year, month, day = (match.group(i) for i in order)
        if not month.isdigit():
            month = MONTHS.index(month[:3].lower()) + 1
        found = _date(year, month, day)
        return {"day": found, "time": time} if found else None
    return None


def excel_date(number: float, from_1904: bool) -> dict | None:
    """An Excel day count as a date.

    In the default system 1 is 1 January 1900 and Excel takes 1900 for a leap year, so from 1 March 1900 (day 61) on the
    date is 30 December 1899 plus the count. In the 1904 system it is 1 January 1904 plus the count (Microsoft's support
    pages, read 2026-12-26). A count without a fraction has no time.
    """
    if not (0 if from_1904 else 61) <= number < 2_900_000:
        return None
    minutes = int(round(number * 1440))
    moment = datetime(1904, 1, 1) if from_1904 else datetime(1899, 12, 30)
    moment += timedelta(minutes=minutes)
    return {"day": moment.date(), "time": moment.strftime("%H:%M") if number != int(number) else ""}


def settle_order(found: list[dict], wanted: str | None, label: str) -> str | None:
    """"dmy" or "mdy" for the whole file, or None when no date needs it. Never a guess: a file that leaves it open is refused.

    What the file itself shows wins over `wanted`, because one --date-order is given for several files.
    """
    pairs = [f for f in found if "pair" in f]
    day_first = next((f for f in pairs if f["pair"][0] > 12), None)
    month_first = next((f for f in pairs if f["pair"][1] > 12), None)

    def show(f):
        return f"{f['pair'][0]:02d}/{f['pair'][1]:02d}/{f['year']}"

    if day_first and month_first:
        raise InputProblem(f"{label}: some dates start with the day ({show(day_first)}) and some with the month ({show(month_first)}). "
                           "Write them all one way, such as 2026-01-31.")
    settled = "dmy" if day_first else "mdy" if month_first else wanted
    if settled is None and any(f["pair"][0] != f["pair"][1] for f in pairs):
        example = next(f for f in pairs if f["pair"][0] != f["pair"][1])
        raise InputProblem(f"{label}: {show(example)} can be read two ways, and no date in the file has a day above 12 to settle it. Ask the "
                           "user, then add --date-order dmy (day first) or --date-order mdy (month first).")
    return settled


# ---------------------------------------------------------------------------
# Files into rows of cells
# ---------------------------------------------------------------------------

def decode(data: bytes) -> str:
    """UTF-8 with or without a mark, UTF-16, else Windows-1252."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    if data[1:2] == b"\0" and data[3:4] == b"\0":
        return data.decode("utf-16-le", "replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _csv_rows(text: str, separator: str, path: str, most: int | None = None) -> list[list]:
    rows = []
    try:
        for row in csv.reader(io.StringIO(text, newline=""), delimiter=separator):
            rows.append([cell.strip() for cell in row[:MAX_COLUMNS]])
            if most and len(rows) >= most:
                break
            if len(rows) > MAX_ROWS:
                raise InputProblem(f"{path} has more than {MAX_ROWS:,} rows. Export a shorter period.")
    except csv.Error as e:
        raise InputProblem(f"{path} could not be read as CSV: {e}. {SAVE_AS}") from None
    return rows


class Workbook:
    """The cells of one sheet of an XLSX file, read with the standard library."""

    def __init__(self, path: str, data: bytes):
        self.path, self.left = path, MAX_BYTES
        try:
            self.archive = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise InputProblem(f"{path} starts like an XLSX file but cannot be opened. Export it again.") from None
        self.names = set(self.archive.namelist())
        if "xl/workbook.xml" not in self.names:
            raise InputProblem(f"{path} is a zip file and not an XLSX workbook. Unpack it and pass the CSV or XLSX inside.")
        book = self.part("xl/workbook.xml")
        self.from_1904 = any(self.tag(e) == "workbookPr" and e.get("date1904") in ("1", "true") for e in book.iter())
        self.sheets = [(e.get("name") or "", next((v for k, v in e.attrib.items() if k.endswith("}id")), ""))
                       for e in book.iter() if self.tag(e) == "sheet"]
        self.targets = {}
        if "xl/_rels/workbook.xml.rels" in self.names:
            self.targets = {e.get("Id"): e.get("Target") or "" for e in self.part("xl/_rels/workbook.xml.rels").iter() if self.tag(e) == "Relationship"}

    @staticmethod
    def tag(element) -> str:
        return element.tag.rsplit("}", 1)[-1]

    def part(self, name: str):
        """One XML part. A part that declares a DTD or an entity is refused: such a file can be built to fill the memory."""
        try:
            with self.archive.open(name) as f:
                data = f.read(self.left + 1)
        except (KeyError, zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, EOFError) as e:
            raise InputProblem(f"{self.path}: the part {name} cannot be read ({e}). {SAVE_AS}") from None
        self.left -= len(data)
        if self.left < 0:
            raise InputProblem(f"{self.path} holds more than {MAX_BYTES // (1024 * 1024)} MB once unpacked. Export a shorter period.")
        if re.search(rb"<!(?:DOCTYPE|ENTITY)", data.replace(b"\0", b""), re.IGNORECASE):
            raise InputProblem(f"{self.path}: the part {name} declares a document type or an entity. A real export has none, so the file is not read. "
                               "Save it as CSV and pass that.")
        try:
            return ET.fromstring(data)
        except ET.ParseError as e:
            raise InputProblem(f"{self.path}: the part {name} is broken ({e}). {SAVE_AS}") from None

    def text_of(self, element) -> str:
        """The text of a string, its formatted pieces joined. Reading aids for Japanese (rPh) are left out."""
        if self.tag(element) == "t":
            return element.text or ""
        return "".join(self.text_of(child) for child in element if self.tag(child) != "rPh")

    def rows(self, sheet: str | None) -> tuple[str, list[list]]:
        """(name of the sheet, its rows). Each cell stands where its reference puts it, so an empty cell shifts nothing."""
        if not self.sheets:
            raise InputProblem(f"{self.path} holds no sheet. Export it again.")
        chosen = next((s for s in self.sheets if s[0].lower() == sheet.lower()), None) if sheet else self.sheets[0]
        if chosen is None:
            raise InputProblem(f"{self.path} has no sheet {sheet!r}. It has: {', '.join(name for name, _ in self.sheets)}.")
        target = self.targets.get(chosen[1], "worksheets/sheet1.xml")
        name = target.lstrip("/") if target.startswith("/") else "xl/" + target
        shared = []
        if "xl/sharedStrings.xml" in self.names:
            shared = [self.text_of(e) for e in self.part("xl/sharedStrings.xml") if self.tag(e) == "si"]
        rows = []
        for row in self.part(name).iter():
            if self.tag(row) != "row":
                continue
            cells: list = []
            for cell in row:
                if self.tag(cell) != "c":
                    continue
                letters = re.match(r"[A-Z]+", cell.get("r") or "")
                place = len(cells)
                if letters:
                    place = 0
                    for letter in letters.group():
                        place = place * 26 + ord(letter) - 64
                    place -= 1
                if place >= MAX_COLUMNS:
                    continue
                cells.extend([""] * (place + 1 - len(cells)))
                cells[place] = self.value(cell, shared)
            rows.append(cells)
            if len(rows) > MAX_ROWS:
                raise InputProblem(f"{self.path} has more than {MAX_ROWS:,} rows. Export a shorter period.")
        return chosen[0], rows

    def value(self, cell, shared: list[str]):
        """A text, or a Number for a numeric cell."""
        kind = cell.get("t") or "n"
        if kind == "inlineStr":
            return "".join(self.text_of(e) for e in cell if self.tag(e) == "is").strip()
        raw = next((e.text or "" for e in cell if self.tag(e) == "v"), "").strip()
        if kind == "s":
            return shared[int(raw)].strip() if raw.isdigit() and int(raw) < len(shared) else ""
        if kind == "e":
            return ""
        if kind == "n" and raw:
            try:
                return Number(raw)
            except ValueError:
                return raw
        return raw


class Number(float):
    """A numeric cell of a workbook. It remembers how the file wrote it, because a long id does not survive as a number."""

    def __new__(cls, raw: str):
        made = super().__new__(cls, raw)
        if made != made or made in (float("inf"), float("-inf")):
            raise ValueError(raw)
        made.raw = raw
        return made


def as_text(cell) -> str:
    if isinstance(cell, Number):
        return str(int(cell)) if cell == int(cell) and abs(cell) < 2 ** 53 else cell.raw
    return str(cell)


# ---------------------------------------------------------------------------
# Headers into fields
# ---------------------------------------------------------------------------

def _fit(field: str, header: str) -> tuple | None:
    """How well a header fits a field: the lower the better. None when it does not fit."""
    if not header:
        return None
    if field in COUNTS:
        if "%" in header or NOT_A_COUNT_RE.search(header):
            return None
        kinds = sum(bool(p.search(header)) for p in KINDS_OF_ACTION)
        if kinds > 1:       # "Reactions, comments and shares" is a total of several, not one of them
            return (1, 0, 0) if field == "engagements" else None
    barred = {"date": NOT_A_DATE_RE, "permalink": NOT_A_LINK_RE, "id": NOT_AN_ID_RE, "text": NOT_A_TEXT_RE}.get(field)
    if barred and barred.search(header):
        return None
    padded, best = f" {header} ", None
    for rank, words in enumerate(HEADER_WORDS[field]):
        if header == words:
            fit = (0, rank, 0)
        elif f" {words} " in padded:
            extra = len(header.split()) - len(words.split())
            fit = (2 if PART_OF_A_COUNT_RE.search(header) and field in COUNTS else 1, rank, extra)
        else:
            continue
        best = fit if best is None or fit < best else best
    return best


def match_columns(headers: list, rows: list[list], chosen: dict[str, str]) -> tuple[dict[str, int], dict[str, list[str]], list[str]]:
    """(field -> column, field -> headers that also fitted, headers that fitted nothing).

    `chosen` maps fields to headers the user named. A column in which no cell holds a value loses to one that has some.
    """
    names = [header_words(as_text(h)) for h in headers]
    columns: dict[str, int] = {}
    for field, header in chosen.items():
        if header_words(header) in names and header_words(header):
            columns[field] = names.index(header_words(header))
    empty = {}
    for i in range(len(names)):
        cells = [row[i] for row in rows if i < len(row)]
        empty[i] = not any(as_text(c).strip().lower() not in UNKNOWN_COUNTS for c in cells)
    fits = []
    for field in FIELDS:
        for i, name in enumerate(names):
            fit = _fit(field, name)
            if fit is not None:
                fits.append(((empty[i] and bool(rows), *fit), FIELDS.index(field), i))
    also: dict[str, list[str]] = {}
    for _, f, i in sorted(fits):
        if FIELDS[f] not in columns and i not in columns.values():
            columns[FIELDS[f]] = i
    for _, f, i in sorted(fits):
        if i not in columns.values() and as_text(headers[i]) not in sum(also.values(), []):
            also.setdefault(FIELDS[f], []).append(as_text(headers[i]))
    other = sum(also.values(), [])
    ignored = [as_text(h) for i, h in enumerate(headers) if names[i] and i not in columns.values() and as_text(h) not in other]
    return columns, also, ignored


def find_header(rows: list[list], chosen: dict[str, str]) -> tuple[int, tuple] | None:
    """The first of the first rows in which a date column and at least one other field are recognised."""
    for number, row in enumerate(rows[:HEADER_ROWS]):
        found = match_columns(row, rows[number + 1:], chosen)
        if "date" in found[0] and len(found[0]) > 1:
            return number, found
    return None


def load_rows(path: str, sheet: str | None, chosen: dict[str, str]) -> tuple[str, list[list], bool, str]:
    """(kind of file, rows, 1904 dates, sheet). The first bytes decide the kind. The name of the file never does."""
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_BYTES + 1)
    except OSError as e:
        raise InputProblem(f"Cannot read {path}: {e.strerror}. Check the name of the file.") from None
    if len(data) > MAX_BYTES:
        raise InputProblem(f"{path} is larger than {MAX_BYTES // (1024 * 1024)} MB. Export a shorter period.")
    if data.startswith(b"PK"):
        book = Workbook(path, data)
        name, rows = book.rows(sheet)
        return "xlsx", rows, book.from_1904, name
    if data.startswith(OLD_EXCEL):
        raise InputProblem(f"{path} is in the old Excel format (XLS), which this tool cannot read. {SAVE_AS}")
    text = decode(data)
    if text.lstrip().startswith("<"):
        raise InputProblem(f"{path} holds a web page or an HTML table, not a sheet. {SAVE_AS}")
    if not text.strip():
        raise InputProblem(f"{path} is empty. Export it again.")
    # The right separator is the one with which the header row shows the most fields.
    best = (0, 0, ",")
    for separator in ",;\t":
        try:
            sample = _csv_rows(text, separator, path, HEADER_ROWS + 50)
        except InputProblem:
            continue
        header = find_header(sample, chosen)
        width = max((len(r) for r in sample[:HEADER_ROWS]), default=0)
        score = (len(header[1][0]) if header else 0, width)
        if score > best[:2]:
            best = (*score, separator)
    return "csv" if best[2] != "\t" else "tsv", _csv_rows(text, best[2], path), False, ""


# ---------------------------------------------------------------------------
# One file into posts
# ---------------------------------------------------------------------------

def check_map(chosen: dict[str, str]) -> None:
    for field in chosen:
        if field not in FIELDS:
            raise InputProblem(f"--map: there is no field {field!r}. The fields are: {', '.join(FIELDS)}.")


def read_posts(path: str, platform: str | None = None, chosen: dict[str, str] | None = None, date_order: str | None = None,
               sheet: str | None = None) -> dict:
    """Read one file. Returns its posts under "rows", and beside them everything the user should check.

    `platform` is the network of the whole file. Without it the file needs a column that names the network of each row.
    `chosen` maps fields to headers, for columns the words get wrong.
    """
    chosen = dict(chosen or {})
    check_map(chosen)
    label = os.path.basename(path)
    kind, raw_rows, from_1904, sheet_name = load_rows(path, sheet, chosen)
    header = find_header(raw_rows, chosen)
    if header is None:
        shown = next((r for r in raw_rows if sum(bool(as_text(c).strip()) for c in r) > 1), raw_rows[0] if raw_rows else [])
        raise InputProblem(f"{label}: no header row with a date and one more known column was found in the first {HEADER_ROWS} rows. A row reads: "
                           f"{', '.join(as_text(c) for c in shown if as_text(c).strip()) or 'nothing'}. Name the date column with "
                           '--map date="Its header", or rename it to Date.')
    number, (columns, also, ignored) = header
    headers = [as_text(h) for h in raw_rows[number]]
    for field, name in chosen.items():
        if header_words(name) not in [header_words(h) for h in headers]:
            raise InputProblem(f"--map: {label} has no column {name!r}. Its columns are: {', '.join(h for h in headers if h)}.")
    notes: list[str] = []
    if platform is None and "platform" not in columns:
        raise InputProblem(f"{label} does not say which network its posts are from. Put the name in front of the file, such as "
                           f"--posts linkedin={label}, or add a column Network.")
    body = [r + [""] * (len(headers) - len(r)) for r in raw_rows[number + 1:]]
    body = [r for r in body if any(as_text(c).strip() for c in r)]

    def cell(row, field):
        return row[columns[field]] if field in columns else ""

    if platform is not None and "platform" in columns:
        others = {platform_name(as_text(cell(r, "platform"))) for r in body} & set(KNOWN_PLATFORMS) - {platform}
        if others:
            raise InputProblem(f"{label} was passed as {platform}, but its column {headers[columns['platform']]!r} also names {', '.join(sorted(others))}. "
                               "Leave the name out, so that each row is counted for its own network.")
    dates = []
    for row in body:
        value = cell(row, "date")
        dates.append(excel_date(value, from_1904) if isinstance(value, Number) else split_date(as_text(value)))
    order = settle_order([d for d in dates if d], date_order, label)
    rows, no_date, bad_dates, no_platform, bad_counts, mangled = [], 0, [], 0, {}, 0
    for row, found in zip(body, dates):
        if found and "pair" in found:
            first, second = found["pair"]
            found = {"day": _date(found["year"], *((second, first) if order == "dmy" else (first, second))), "time": found["time"]}
        if not found or not found["day"]:
            written = as_text(cell(row, "date")).strip()
            if written:
                bad_dates.append(written)
            else:
                no_date += 1
            continue
        network = platform or platform_name(as_text(cell(row, "platform")))
        if not network:
            no_platform += 1
            continue
        post = {"platform": network, "date": found["day"].isoformat(), "time": found["time"],
                "text": as_text(cell(row, "text")).replace("\r\n", "\n").replace("\r", "\n").strip(),
                "format": format_name(as_text(cell(row, "format"))), "permalink": as_text(cell(row, "permalink")).strip(),
                "post_id": as_text(cell(row, "id")).strip(), "file": label}
        if SCIENTIFIC_RE.fullmatch(post["post_id"]):
            post["post_id"], mangled = "", mangled + 1     # a spreadsheet rounded it, so two posts can share it
        for field in COUNTS:
            value = cell(row, field)
            post[field] = parse_count(value) if field in columns else None
            if field in columns and post[field] is None and as_text(value).strip().lower() not in UNKNOWN_COUNTS:
                bad_counts.setdefault(field, []).append(as_text(value))
        rows.append(post)
    if not rows:
        why = f"the column {headers[columns['date']]!r} holds no date that can be read"
        if bad_dates:
            why += f" (such as {bad_dates[0]!r}). Write dates with a year of four digits, such as 2026-01-31"
        raise InputProblem(f"{label}: no post is left, because {why}." if body else f"{label} has a header and no rows. Check the period, and export again.")
    if bad_dates:
        notes.append(f"{len(bad_dates)} row(s) left out: the date cannot be read, such as {', '.join(repr(d) for d in bad_dates[:EXAMPLES])}.")
    if no_date:
        notes.append(f"{no_date} row(s) left out: no date. A line of totals looks like this.")
    if no_platform:
        notes.append(f"{no_platform} row(s) left out: no network named.")
    for field, values in bad_counts.items():
        notes.append(f"{len(values)} cell(s) of {headers[columns[field]]!r} are no count, such as {values[0]!r}. They stay unknown.")
    if mangled:
        notes.append(f"{mangled} post id(s) were rounded by a spreadsheet and are not used.")
    if platform is not None and "platform" in columns:
        notes.append(f"The column {headers[columns['platform']]!r} was not used, because the file was passed as {platform}.")
    if order:
        notes.append(f"Dates are read with the {'day' if order == 'dmy' else 'month'} first."
                     + (" The file itself shows it, so --date-order was not used here." if date_order and date_order != order else ""))
    return {"file": label, "kind": kind, "sheet": sheet_name, "named": platform or "", "header_row": number + 1, "date_order": order or "",
            "columns": [{"field": f, "header": headers[columns[f]], "by_hand": f in chosen, "not_used": also.get(f, [])}
                        for f in FIELDS if f in columns],
            "missing": [f for f in FIELDS if f not in columns and not (f == "platform" and platform)], "ignored": ignored,
            "rows_in_file": len(body), "rows_without_date": no_date + len(bad_dates), "notes": notes, "rows": rows}


def merge_posts(files: list[dict]) -> tuple[list[dict], int]:
    """(all posts, sorted by date, each one once, and how many were left out as doubles).

    The same post is the same network and id, or the same network, date, time and text. The first one read is kept.
    """
    seen, posts, doubles = set(), [], 0
    for found in files:
        for post in found["rows"]:
            keys = []
            if post["text"] or post["permalink"]:
                keys.append((post["platform"], "words", post["date"], post["time"], " ".join(post["text"].split()) or post["permalink"]))
            if post["post_id"]:
                keys.append((post["platform"], "id", post["post_id"]))
            if any(k in seen for k in keys):
                doubles += 1
                continue
            seen.update(keys)
            posts.append(dict(post))
    posts.sort(key=lambda p: (p["date"], p["time"], p["platform"], p["text"], p["post_id"]))
    return posts, doubles
