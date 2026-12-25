#!/usr/bin/env python3
"""Read exports of Search Console and analytics tools, and match their rows to pages.

A shared module, not a tool of its own. Every tool that needs it holds a copy next
to its own script, beside sitecrawl.py. All copies must stay identical: change one,
then copy it over the others.

- read_pages_export, read_queries_export and read_counts_export turn a CSV or a zip
  into rows, and say in `notes` which columns they took.
- Site and join_pages match those rows to a crawl by sitecrawl.py, following redirects.
- group_rows puts the spellings of one address together when there is no crawl.
- page_filter reads which page a zip was filtered to.

Input that cannot be used raises InputProblem, with a message meant for the user.
A value that is not known is None, never zero.

Standard library only. Python 3.8+. No key needed.
"""
from __future__ import annotations

import csv
import io
import os
import re
import sys
import zipfile
from collections import Counter
from datetime import date
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sitecrawl  # noqa: E402
from sitecrawl import InputProblem  # noqa: E402

# Documented by Google, read on 2026-12-25.
GSC_EXPORT_ROWS = 1000          # the Search Console screen exports at most this many rows

# ---------------------------------------------------------------------------
# Reading exports
# ---------------------------------------------------------------------------

SPACES_RE = re.compile(r"[\s\u00a0\u202f'\u2019]")
GROUPED_RE = re.compile(r"[1-9]\d{0,2}(?:(?:,\d{2,3})*,\d{3}|(?:\.\d{3})+)")
METRICS = {
    "clicks": re.compile(r"\bclicks?\b(?! (?:through|thru))"),
    "impressions": re.compile(r"\bimpressions?\b"),
    "ctr": re.compile(r"\bctr\b|\bclick (?:through|thru) rate\b"),
    "position": re.compile(r"\bposition\b"),
}
URL_RE = re.compile(r"\b(?:pages?|urls?|path)\b")
NOT_URL_RE = re.compile(r"\b(?:views?|title|per|type|clicks?|impressions?|ctr|position|links|sites?|referrer)\b")
QUERY_RE = re.compile(r"\b(?:query|queries|keywords?|search terms?)\b(?! string)")
CHANGE_RE = re.compile(r"\b(?:difference|diff|change|delta)\b")
EARLIER_RE = re.compile(r"\b(?:previous|prior|earlier|before|year ago|last year|same period)\b")
LATER_RE = re.compile(r"\b(?:last|current|this|latest|recent)\b")
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
TRACKING_RE = re.compile(r"^(?:utm_[a-z]+|gclid|fbclid|msclkid|srsltid|mc_cid|mc_eid|_ga|_gl)$", re.IGNORECASE)


def parse_count(text: str) -> float | int | None:
    """A whole count such as clicks. A mark before a group of three digits is a thousands separator.

    "-" and "~" are how Search Console shows a value it does not give; its own
    files hold a zero there.
    """
    text = SPACES_RE.sub("", text or "")
    if text in ("-", "~", "\u2013", "\u2014"):
        return 0
    match = re.fullmatch(r"(%s|\d+)(?:[.,](\d+))?" % GROUPED_RE.pattern, text)
    if not match:
        return None
    whole = int(re.sub(r"[.,]", "", match.group(1)))
    value = float(f"{whole}.{match.group(2) or 0}")
    return whole if value == whole else value


def parse_decimal(text: str) -> float | None:
    """A number with decimals, such as a position or a CTR. The last mark is the decimal mark. "4,4%" is 0.044."""
    text = SPACES_RE.sub("", text or "")
    if text in ("-", "~", "\u2013", "\u2014"):
        return 0.0
    share = text.endswith("%")
    match = re.fullmatch(r"(\d[\d.,]*?)(?:[.,](\d+))?", text.rstrip("%"))
    if not match:
        return None
    value = float(re.sub(r"[.,]", "", match.group(1)) + "." + (match.group(2) or "0"))
    return value / 100 if share else value


def header_words(header: str) -> str:
    """"landingPage" and "Landing_page" both become "landing page"."""
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", header)
    return " ".join(re.sub(r"[^\w]|_", " ", spaced).lower().split())


def _decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _from_zip(path: str, wanted: str) -> tuple[str, bytes, list[list[str]]]:
    """(name, bytes, rows of Filters.csv) for the file called `wanted` in a zip, in any letter case."""
    try:
        with zipfile.ZipFile(path) as archive:
            files = {n.rsplit("/", 1)[-1].lower(): n for n in archive.namelist() if n.lower().endswith(".csv")
                     and not n.startswith("__MACOSX")}
            name = files.get(wanted.lower())
            if name is None and len(files) == 1:
                name = next(iter(files.values()))
            if name is None:
                held = ", ".join(sorted(files.values())) or "no CSV"
                raise InputProblem(f"{path} holds no {wanted}. It holds: {held}.")
            filters = []
            if "filters.csv" in files:
                filters = [r for r in csv.reader(io.StringIO(_decode(archive.read(files["filters.csv"]))))][1:]
            return name, archive.read(name), [r for r in filters if any(r)]
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as e:
        raise InputProblem(f"{path} could not be opened as a zip file: {e}.") from None


class Table:
    """One export: its header and rows, whatever the separator."""

    def __init__(self, path: str, zip_member: str):
        self.path, self.filters = path, []
        self.label = os.path.basename(path)
        try:
            if zipfile.is_zipfile(path):
                if path.lower().endswith((".xlsx", ".xlsm")):
                    raise InputProblem(f"{path} is an Excel file. Export or save it as CSV and try again.")
                member, data, self.filters = _from_zip(path, zip_member)
                self.label += f" ({member})"
            else:
                with open(path, "rb") as f:
                    data = f.read()
        except OSError as e:
            raise InputProblem(f"Cannot read {path}: {e.strerror}.") from None
        lines = _decode(data).splitlines(keepends=True)
        # Analytics exports open with comment lines that start with "#".
        while lines and (not lines[0].strip(" \t\r\n,;") or lines[0].startswith("#")):
            lines.pop(0)
        if not lines:
            raise InputProblem(f"{path} is empty.")
        bare = re.sub(r'"[^"]*"', "", lines[0])
        separator = max(",;\t", key=bare.count)
        try:
            rows = list(csv.reader(io.StringIO("".join(lines), newline=""), delimiter=separator))
        except csv.Error as e:
            raise InputProblem(f"{path} could not be read as CSV: {e}.") from None
        self.headers = [h.strip() for h in rows[0]]
        self.names = [header_words(h) for h in self.headers]
        self.rows = [r + [""] * (len(self.headers) - len(r)) for r in rows[1:] if any(c.strip() for c in r)]

    def problem(self, missing: str) -> InputProblem:
        return InputProblem(f"{self.path}: no column for {missing} was found. The headers are: "
                            f"{', '.join(repr(h) for h in self.headers)}. Headers are matched in English: export with "
                            "the interface in English, or rename the column.")

    def find(self, pattern, exclude=CHANGE_RE) -> list[int]:
        return [i for i, name in enumerate(self.names) if pattern.search(name) and not exclude.search(name)]

    def url_column(self) -> int:
        """The column with page addresses. Among several candidates, the first whose values look like one."""
        found = self.find(URL_RE, NOT_URL_RE)
        if not found:
            raise self.problem('the page (a header with "page" or "url" in it)')
        for i in found:
            sample = next((r[i].strip() for r in self.rows if r[i].strip()), "")
            if "://" in sample or sample.startswith("/"):
                return i
        return found[0]

    def describe(self, columns: dict[str, int]) -> str:
        return ", ".join(f'"{self.headers[i]}" as {meaning}' for meaning, i in columns.items())


def _dates_in(header: str, day_first: bool) -> list[date]:
    found = []

    def add(year, month, day):
        try:
            found.append(date(int(year) + (2000 if int(year) < 100 else 0), int(month), int(day)))
        except ValueError:
            pass

    for y, m, d in re.findall(r"(\d{4})-(\d{1,2})-(\d{1,2})", header):
        add(y, m, d)
    for a, b, y in re.findall(r"(?<!\d)(\d{1,2})[/.](\d{1,2})[/.](\d{4}|\d{2})(?!\d)", header):
        add(y, b if day_first else a, a if day_first else b)
    for name, d, y in re.findall(r"([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})", header):
        if name.lower() in MONTHS:
            add(y, MONTHS.index(name.lower()) + 1, d)
    for d, name, y in re.findall(r"(\d{1,2}) ([A-Za-z]{3})[a-z]*\.?,? (\d{4})", header):
        if name.lower() in MONTHS:
            add(y, MONTHS.index(name.lower()) + 1, d)
    return found


def current_period(first: str, second: str) -> tuple[int, str]:
    """Which of two headers is the current period (0 or 1), and how that was settled."""
    names = [header_words(first), header_words(second)]
    earlier = [bool(EARLIER_RE.search(n)) for n in names]
    if earlier[0] != earlier[1]:
        return earlier.index(False), "the words in the headers"
    later = [bool(LATER_RE.search(n)) for n in names]
    if later[0] != later[1] and not any(earlier):
        return later.index(True), "the words in the headers"
    verdicts = set()
    for day_first in (False, True):
        ends = [max(_dates_in(h, day_first), default=None) for h in (first, second)]
        if None not in ends and ends[0] != ends[1]:
            verdicts.add(ends.index(max(ends)))
    if len(verdicts) == 1:
        return verdicts.pop(), "the dates in the headers"
    return 0, "the order of the columns, because the headers do not say. Check that this is right"


def split_periods(table: Table, found: dict[str, list[int]], lead: str) -> tuple[list[dict[str, int]], str]:
    """The columns of each period, the current one first, and how two periods were told apart.

    `found` holds the columns of each metric. The headers of the `lead` metric tell the
    periods apart. The list is empty when the columns do not form one or two periods.
    """
    count = len(found[lead])
    if count not in (1, 2) or any(len(columns) not in (0, count) for columns in found.values()):
        return [], ""
    order, how = [0], ""
    if count == 2:
        first, how = current_period(*(table.headers[i] for i in found[lead]))
        order = [first, 1 - first]

    def period(place: int) -> dict[str, int]:
        columns = {lead: found[lead][place]}
        label = METRICS[lead].sub("", table.names[columns[lead]]).split()
        for metric in METRICS:
            if metric != lead and found[metric]:
                # The same period by its label, else by its place in the row.
                same = [i for i in found[metric] if METRICS[metric].sub("", table.names[i]).split() == label]
                columns[metric] = same[0] if len(same) == 1 else found[metric][place]
        return columns

    return [period(place) for place in order], how


def two_periods_note(table: Table, how: str) -> str:
    return f"{table.label} holds two periods. They were told apart by {how}."


def read_metrics(raw: list[str], columns: dict[str, int]) -> dict:
    return {m: parse_decimal(raw[i]) if m in ("ctr", "position") else parse_count(raw[i]) for m, i in columns.items()}


def read_pages_export(path: str, earlier: bool = False) -> dict:
    """The Pages table of the Performance report, holding one period or two.

    `earlier` marks the file of the earlier period, so that the notes name it correctly.
    """
    table = Table(path, "Pages.csv")
    url = table.url_column()
    found = {metric: table.find(pattern) for metric, pattern in METRICS.items()}
    if not found["clicks"]:
        raise table.problem("clicks")
    periods, how = split_periods(table, found, "clicks")
    if not periods:
        raise InputProblem(f"{path}: the columns do not form one or two periods. The headers are: "
                           f"{', '.join(repr(h) for h in table.headers)}.")
    count = len(periods)
    names = ["current", "previous"]
    notes = [f"{table.label}: read {table.describe({'page': url})}."]
    for name, columns in zip(names, periods):
        shown = "earlier" if earlier and count == 1 else name
        notes.append(f"{table.label}, {shown} period: {table.describe(columns)}.")
    if count == 2:
        notes.append(two_periods_note(table, how))
    missing = [m for m in ("impressions", "position") if m not in periods[0]]
    if missing:
        notes.append(f"{table.label} has no column for {' or '.join(missing)}, so flags that need it are not raised.")
    rows, unusable = [], []
    for raw in table.rows:
        row = {"url": raw[url].strip()}
        for name, columns in zip(names, periods):
            row[name] = read_metrics(raw, columns)
        if not row["url"]:
            unusable.append({"url": "", "why": "no page address"})
        elif any(value is None for name in names[:count] for value in row[name].values()):
            unusable.append({"url": row["url"], "why": "a number could not be read"})
        else:
            rows.append(row)
    if not table.rows:
        raise InputProblem(f"{path} has a header but no rows. Check the date range and the filters, and export again.")
    return {"file": table.label, "row_count": len(table.rows), "rows": rows, "unusable": unusable, "notes": notes,
            "filters": table.filters, "has_previous": count == 2}


def read_queries_export(path: str) -> dict:
    """Queries, joined to pages only when the file has both columns.

    A row holds the numbers of the current period, and those of the earlier one under
    `previous`, which is None when the file has one period.
    """
    table = Table(path, "Queries.csv")
    query = table.find(QUERY_RE)
    if not query:
        raise table.problem("the query")
    found = {metric: table.find(pattern) for metric, pattern in METRICS.items()}
    lead = "clicks" if found["clicks"] else "impressions"
    if not found[lead]:
        raise table.problem("clicks or impressions")
    periods, how = split_periods(table, found, lead)
    if not periods:
        # Columns that form no clear periods: the first of each kind, which the note names.
        periods = [{metric: places[0] for metric, places in found.items() if places}]
    current, previous = periods[0], periods[1] if len(periods) == 2 else None
    try:
        url = table.url_column()
    except InputProblem:
        url = None
    rows, unusable = [], 0
    for raw in table.rows:
        row = read_metrics(raw, current)
        before = read_metrics(raw, previous) if previous else None
        numbers = [*row.values(), *(before or {}).values()]
        row["query"], row["url"] = raw[query[0]].strip(), raw[url].strip() if url is not None else None
        row["previous"] = before
        if not row["query"] or row["url"] == "" or None in numbers:
            unusable += 1
        else:
            rows.append(row)
    read = {"query": query[0], **({} if url is None else {"page": url}), **current}
    notes = [f"{table.label}: read {table.describe(read)}."]
    if previous:
        notes += [f"{table.label}, previous period: {table.describe(previous)}.", two_periods_note(table, how)]
    return {"file": table.label, "row_count": len(table.rows), "rows": rows, "unusable": unusable,
            "has_page": url is not None, "notes": notes, "filters": table.filters, "has_previous": previous is not None}


def read_counts_export(path: str, member: str, wanted: dict, needed: tuple[str, ...]) -> dict:
    """A page column and one or more counts: the linked pages of Search Console, or an analytics export."""
    table = Table(path, member)
    columns = {}
    for name, (pattern, exclude) in wanted.items():
        found = table.find(pattern, exclude)
        if found:
            columns[name] = found[0]
    if not any(name in columns for name in needed):
        raise table.problem(" or ".join(n.replace("_", " ") for n in needed))
    url = table.url_column()
    rows, unusable = [], 0
    for raw in table.rows:
        row = {name: parse_count(raw[i]) for name, i in columns.items()}
        row["url"] = raw[url].strip()
        if not row["url"] or None in [row[name] for name in columns]:
            unusable += 1
        else:
            rows.append(row)
    return {"file": table.label, "row_count": len(table.rows), "rows": rows, "unusable": unusable,
            "notes": [f"{table.label}: read {table.describe({'page': url, **columns})}."]}


LINK_COUNTS = {
    "external_links": (re.compile(r"\blinks\b"), re.compile(r"\binternal\b")),
    "linking_sites": (re.compile(r"\b(?:sites|domains)\b"), CHANGE_RE),
}
NOT_A_TOTAL_RE = re.compile(r"\b(?:per|rate|average|avg|change|difference)\b")
ANALYTICS_COUNTS = {
    "views": (re.compile(r"\b(?:views|pageviews|sessions)\b"), NOT_A_TOTAL_RE),
    "conversions": (re.compile(r"\b(?:key events?|conversions?)\b"), NOT_A_TOTAL_RE),
}


ONE_ADDRESS_RE = re.compile(r"((?:(?!https?://).)*)(https?://[^\s|\\^<>\"{}]+)", re.IGNORECASE)
LEFT_OUT_RE = re.compile(r"\bnot\b|n['\u2019]t\b|\bexclud|\bwithout\b|^-$", re.IGNORECASE)


def page_filter(filters: list[list[str]]) -> str | None:
    """The page address a zip was filtered to, from the rows of its Filters.csv, or None.

    Best effort. Google does not document the layout of Filters.csv, so callers must
    show the user which page each file was matched to. None when no row, or more than
    one, holds a single full address. A filter that leaves a page out does not count.
    """
    found = []
    for row in filters:
        if not row or not re.search(r"\bpages?\b", header_words(row[0])):
            continue
        match = ONE_ADDRESS_RE.fullmatch(" ".join(row[1:]).strip(" \t\"'"))
        if match and not LEFT_OUT_RE.search(match.group(1).strip()) and not re.search(r"[,;]https?://", match.group(2)):
            found.append(match.group(2))
    return found[0] if len(found) == 1 else None


# ---------------------------------------------------------------------------
# Matching URLs
# ---------------------------------------------------------------------------

def _bare_host(netloc: str) -> str:
    return netloc[4:] if netloc.startswith("www.") else netloc


def loose_key(url: str) -> str:
    """The same for URLs that differ only in http/https, www. and a slash at the end."""
    parts = urlsplit(url)
    return f"{_bare_host(parts.netloc)}{parts.path.rstrip('/')}?{parts.query}"


def without_tracking(url: str) -> str:
    base, _, query = url.partition("?")
    kept = [p for p in query.split("&") if p and not TRACKING_RE.match(p.split("=")[0])]
    return base + ("?" + "&".join(kept) if kept else "")


def group_rows(rows: list[dict]) -> dict[str, list[dict]]:
    """Rows of read_pages_export, grouped by page, for use without a crawl.

    http/https, www., a slash at the end and tracking tags do not split a page. Each
    group is named by the address of its row with the most clicks in the current period.
    """
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(loose_key(without_tracking(row["url"])), []).append(row)
    return {max(group, key=lambda r: r["current"]["clicks"])["url"]: group for group in groups.values()}


class Site:
    """The crawled URLs, and where each one ends after its redirects."""

    def __init__(self, crawl: dict):
        self.records = {r["url"]: r for r in crawl["pages"]}
        self.not_fetched = {n["url"]: n["reason"] for n in crawl["not_fetched"]}
        start = crawl["start_chain"][-1]["url"] if crawl["start_chain"] else crawl["meta"]["start_url"]
        self.root = "{0.scheme}://{0.netloc}".format(urlsplit(start))
        self.host = _bare_host(urlsplit(start).netloc)
        self._loose: dict[str, list[str]] = {}
        for url in self.records:
            self._loose.setdefault(loose_key(url), []).append(url)

    def final(self, url: str) -> str | None:
        """Where a URL ends. None for a redirect loop, or when the last URL was not crawled."""
        seen = set()
        while url in self.records and url not in seen:
            seen.add(url)
            target = self.records[url]["redirect_to"]
            if not target:
                return url
            url = target
        return None

    def absolute(self, value: str) -> str | None:
        """An export's page value as a URL: a full address, a path, or a host and path with no scheme."""
        if value.startswith("/") and not value.startswith("//"):
            return sitecrawl.normalize_url(self.root + value)
        if "://" not in value and _bare_host(value.split("/")[0].lower()) == self.host:
            value = "https://" + value
        return sitecrawl.normalize_url(value)

    def locate(self, value: str) -> tuple[str | None, str]:
        """(final crawled URL or None, how it matched: "exact", "spelling", "redirect" or "none")."""
        url = self.absolute(value)
        if url is None:
            return None, "none"
        for candidate, how in ((url, "exact"), (without_tracking(url), "spelling")):
            hit = candidate if candidate in self.records else None
            if hit is None:
                options = self._loose.get(loose_key(candidate), [])
                how = "spelling"
                slash = urlsplit(candidate).path.endswith("/")
                # Two pages can differ only in the slash. Take the one spelled like the export.
                hit = min(options, key=lambda u: urlsplit(u).path.endswith("/") != slash, default=None)
            if hit is not None:
                final = self.final(hit)
                return final, "none" if final is None else "redirect" if final != hit else how
        return None, "none"

    def why_not_crawled(self, value: str) -> str:
        url = self.absolute(value)
        reasons = {"excluded": "outside the part of the site that was crawled", "robots": "blocked by robots.txt",
                   "limit": "not reached: the page limit was hit", "nofollow": "only linked with nofollow"}
        if url in self.records:
            return "redirects to a page that was not crawled"
        if url in self.not_fetched:
            return reasons.get(self.not_fetched[url], f"not fetched ({self.not_fetched[url]})")
        return "not found by the crawl: deleted, or nothing links to it"


def combine(parts: list[dict]) -> dict:
    """Add up the numbers of several export rows for one page. Position is weighted by impressions."""
    total = {}
    for metric in ("clicks", "impressions"):
        values = [p[metric] for p in parts if metric in p]
        total[metric] = sum(values) if values else None
    placed = [(p["position"], p.get("impressions", 1)) for p in parts if p.get("position") and p.get("impressions", 1)]
    weight = sum(w for _, w in placed)
    # A page that was not shown has no position. The file writes 0 there.
    total["position"] = round(sum(p * w for p, w in placed) / weight, 2) if weight else None
    total["ctr"] = total["clicks"] / total["impressions"] if total["impressions"] else None
    if total["impressions"] is None:
        total["ctr"] = parts[0].get("ctr") if len(parts) == 1 else None
    return total


def join_pages(site: Site, export: dict, posts: set[str], periods: list[str]) -> dict:
    """Join a Pages export to the crawl, following redirects."""
    by_url: dict[str, list[dict]] = {}
    how_many = Counter()
    unmatched, to_posts, to_others = [], 0, 0
    redirected: dict[str, list[str]] = {}
    for row in export["rows"]:
        final, how = site.locate(row["url"])
        how_many[how] += 1
        if final is None:
            unmatched.append({"url": row["url"], "clicks": row["current"]["clicks"],
                              "why": site.why_not_crawled(row["url"])})
            continue
        by_url.setdefault(final, []).append(row)
        if how == "redirect":
            redirected.setdefault(final, []).append(row["url"])
        if final in posts:
            to_posts += 1
        else:
            to_others += 1
    on_host = [r for r in export["rows"] + export["unusable"]
               if _bare_host(urlsplit(site.absolute(r["url"]) or "").netloc) == site.host]
    if not on_host:
        example = next((r["url"] for r in export["rows"] + export["unusable"] if r["url"]), "")
        raise InputProblem(f"{export['file']}: no row is about {site.host} (the first is {example or 'blank'}). "
                           "Is it an export of another property?")
    unmatched.sort(key=lambda u: -u["clicks"])
    return {
        "file": export["file"],
        "rows": export["row_count"],
        "at_row_limit": export["row_count"] >= GSC_EXPORT_ROWS,
        "matched_to_posts": to_posts,
        "matched_to_other_pages": to_others,
        "not_matched": len(unmatched),
        "unusable": len(export["unusable"]),
        "matched_exactly": how_many["exact"],
        "matched_by_spelling": how_many["spelling"],
        "matched_through_redirect": how_many["redirect"],
        "clicks_total": sum(r["current"]["clicks"] for r in export["rows"]),
        "unmatched": unmatched,
        "filters": export["filters"],
        "totals": {name: {url: combine([r[name] for r in rows]) for url, rows in by_url.items()} for name in periods},
        # A row that could not be read leaves its post unknown. It must not look like a post with no traffic.
        "unreadable": {site.locate(r["url"])[0] for r in export["unusable"] if r["url"]} - {None},
        "old_urls": redirected,
    }


NO_NUMBERS = {"clicks": None, "impressions": None, "ctr": None, "position": None}
ZERO = {"clicks": 0, "impressions": 0, "ctr": None, "position": None}


def period_numbers(joined: dict | None, name: str, url: str) -> tuple[bool, dict, str]:
    """(is the traffic known, the numbers, why) for one post in one period. Unknown is never zero."""
    if joined is None:
        return False, NO_NUMBERS, "no Search Console export"
    if url in joined["unreadable"]:
        return False, NO_NUMBERS, "its row in the export could not be read"
    if url in joined["totals"][name]:
        return True, joined["totals"][name][url], "in the export"
    if joined["matched_to_posts"] == 0:
        return False, NO_NUMBERS, "no row of the export matched any post"
    if joined["at_row_limit"]:
        return False, NO_NUMBERS, f"not in the export, which stops at {GSC_EXPORT_ROWS:,} rows"
    return True, ZERO, f"not in the export, which has fewer than {GSC_EXPORT_ROWS:,} rows, so it had no impressions"
