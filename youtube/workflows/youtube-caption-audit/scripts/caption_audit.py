#!/usr/bin/env python3
"""YouTube caption audit: which videos have no uploaded captions, and which to caption first.

Two steps.

  1. collect   Read the videos from one of three sources       -> 01_videos.json
                 --channel   the channel's latest uploads, through the API
                             (about 9 quota units for 200 videos)
                 --from      a 01_channels.json from the channel audit (no quota)
                 --from-csv  the user's own list of videos (no quota)
  2. analyze   Count, rank and pick a first batch. No API calls.
                                        -> 02_analysis.json, 03_summary.md,
                                           caption-gaps.csv, caption-to-check.csv

Every video is in one of three states: yes (an uploaded caption track), no, or
not known. "Not known" is never counted as "no".

Usage:
    python3 caption_audit.py collect --channel @yourbrand --out out
    python3 caption_audit.py collect --from channel-audit-out/01_channels.json --out out
    python3 caption_audit.py collect --from-csv videos.csv --out out
    python3 caption_audit.py analyze --out out

Standard library only. Python 3.8+. Only --channel needs YOUTUBE_API_KEY.
"""
from __future__ import annotations

import argparse
import csv
import glob
import io
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ytapi  # noqa: E402

SHORT_SECONDS = 60          # at or under this is short-form (same rule as the channel audit)
SHORT_TAGGED_SECONDS = 180  # up to this counts as short-form only when tagged #shorts (same rule)
MIN_TO_COMPARE = 5          # a kind of video with fewer than this gets no share, only counts
FIRST_BATCH_SHARE = 0.5     # the first batch covers at least this share of the views of all videos with none
MONTHLY_BASIS_SHARE = 0.8   # rank by views per month when at least this share of videos with views also have a date
MAX_VIDEO_SECONDS = 43_200  # 12 hours. A longer length in a list is a typing or format slip, so it is not used
DAYS_PER_MONTH = 30.44      # used for views per month, as in ytapi.py
ROWS_SHOWN = 25             # rows of each list printed in 03_summary.md; the CSVs hold every row

# Length groups: name and the longest length in it, in seconds.
LENGTH_BUCKETS = [
    ("1 min or less", 60),
    ("over 1 to 5 min", 300),
    ("over 5 to 10 min", 600),
    ("over 10 to 20 min", 1200),
    ("over 20 to 60 min", 3600),
    ("over 60 min", 10 ** 9),
]

YES, NO, UNKNOWN = "yes", "no", "not known"

TOOL = "youtube-caption-audit"
VIDEOS_FILE = "01_videos.json"

# Header names accepted in a user's list, after lower-casing and turning punctuation into spaces.
# Whole names only: "captions writer" or "views last 28 days" must not be read as captions or views.
HEADERS = {
    "id": {"id", "video id", "videoid", "youtube id", "youtube video id", "content"},
    "url": {"url", "link", "video url", "video link", "youtube url", "youtube link", "video", "watch url"},
    "title": {"title", "video title", "name", "video name"},
    "status": {"status", "visibility", "privacy", "privacy status", "video status", "publish status"},
    "captions": {"captions", "caption", "has captions", "captioned", "subtitles", "has subtitles",
                 "manual captions", "has manual captions", "uploaded captions", "captions uploaded"},
    "type": {"type", "video type", "format", "content type", "category", "kind"},
    "views": {"views", "view count", "viewcount", "total views", "lifetime views"},
    "published": {"published", "published at", "publish date", "published date", "date published",
                  "upload date", "video publish time"},
}
DURATION_HEADER_RE = re.compile(
    r"^(?:video )?(?:duration|length|runtime)(?: in)?(?: (s|secs?|seconds?|m|mins?|minutes?|h|hrs?|hours?))?$")
UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600}

CAPTION_WORDS = {"yes": YES, "y": YES, "true": YES, "1": YES, "no": NO, "n": NO, "false": NO, "0": NO}
STATUS_WORDS = {
    "published": "published", "public": "published", "unlisted": "unlisted",
    "draft": "draft", "private": "private", "scheduled": "scheduled", "upcoming": "scheduled",
}
AUDITED_STATUSES = ("published", "unlisted")

VIDEO_ID_RE = re.compile(r"^[0-9A-Za-z_-]{11}$")
VIDEO_URL_RE = re.compile(
    r"(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:(?:shorts|embed|live|v|video)/|\S*?[?&]v=))([0-9A-Za-z_-]{11})(?![0-9A-Za-z_-])",
    re.IGNORECASE)
CLOCK_RE = re.compile(r"^(?:(\d{1,3}):)?(\d{1,3}):(\d{2})$")
WORDS_DURATION_RE = re.compile(
    r"^(?:(\d+(?:\.\d+)?)\s*(?:h|hrs?|hours?))?\s*(?:(\d+(?:\.\d+)?)\s*(?:m|mins?|minutes?))?"
    r"\s*(?:(\d+(?:\.\d+)?)\s*(?:s|secs?|seconds?))?$", re.IGNORECASE)
VIEWS_RE = re.compile(r"^(\d{1,3}(?:[, ]\d{3})+|\d+)(?:\.0+)?$")
SHORT_VIEWS_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*([KM])$", re.IGNORECASE)
DATE_FORMATS = ("%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y")


class InputProblem(Exception):
    """Something the user can fix. Printed on stderr with exit code 2."""


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def load_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def save_csv(path: str, rows: list[dict], columns: list[str]) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in columns})


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Step 1: collect. One common row shape, whatever the source.
# ---------------------------------------------------------------------------

def make_video(video_id: str, captions: str, why: str = "", **known) -> dict:
    """The common row. `why` says why captions are not known, and is empty otherwise."""
    seconds = known.get("duration_seconds") or None
    return {
        "video_id": video_id,
        "url": known.get("url"),
        "title": known.get("title") or "",
        "type": known.get("type") or None,
        "status": known.get("status") or "published",
        "captions": captions,
        "captions_why_not_known": why if captions == UNKNOWN else "",
        "duration_seconds": seconds,
        "duration": ytapi.fmt_duration(seconds) if seconds else None,
        "views": known.get("views"),
        "views_per_month": known.get("views_per_month"),
        "published_at": known.get("published_at"),
        "hashtag_shorts": bool(known.get("hashtag_shorts")),
        "live": bool(known.get("live")),
    }


def from_row(row: dict, captions: str, why: str = "") -> dict:
    """The common row from a ytapi.video_row."""
    keep = ("url", "title", "duration_seconds", "views", "views_per_month", "published_at", "hashtag_shorts", "live")
    return make_video(row["video_id"], captions, why, **{k: row.get(k) for k in keep})


def left_out_row(video_id, title, reason: str, url=None) -> dict:
    return {"video_id": video_id, "title": title or "", "url": url, "reason": reason}


def channel_info(ch: dict) -> dict:
    return {k: ch.get(k) for k in ("channel_id", "title", "handle", "url", "total_videos")}


def result(source: str, now: datetime, videos: list[dict], **extra) -> dict:
    data = {"tool": TOOL, "created": now.isoformat(), "source": source, "data_as_of": now.isoformat(),
            "channel": None, "max_videos": None, "quota_units_used": 0, "columns": None,
            "notes": [], "left_out": []}
    data.update(extra)
    data["videos"] = videos
    return data


def upload_cost(max_videos: int) -> int:
    """Quota units: one channel lookup, then listing and reading at 1 unit per 50 videos each."""
    pages = -(-max_videos // ytapi.PAGE_SIZE)
    return 1 + 2 * pages


def collect_channel(yt: ytapi.YouTube, ref: str, max_videos: int, now: datetime | None = None) -> dict:
    now = now or now_utc()
    ch = yt.resolve_channel(ref)
    if ch is None:
        raise InputProblem(f"Channel not found: {ref}. Check the @handle, or use the channel URL.")
    notes = []
    if yt.searches:
        notes.append(f"\"{ref}\" had no direct match, so the channel was found by search (one of the day's 100). "
                     f"Confirm that \"{ch['title']}\" is the right channel.")
    ids = list(dict.fromkeys(yt.channel_upload_ids(ch["uploads_playlist"], max_videos)))
    # yt.videos() turns a missing caption field into False. Here a missing field has to stay
    # "not known", so the resources are read directly.
    found = {}
    for i in range(0, len(ids), ytapi.PAGE_SIZE):
        page = yt.get("videos", part="snippet,statistics,contentDetails",
                      id=",".join(ids[i:i + ytapi.PAGE_SIZE]), maxResults=ytapi.PAGE_SIZE)
        for v in page.get("items", []):
            raw = str((v.get("contentDetails") or {}).get("caption", "")).lower()
            state = {"true": YES, "false": NO}.get(raw, UNKNOWN)
            found[v["id"]] = from_row(ytapi.video_row(v, now), state, "the API gave no captions value")
    left_out = [left_out_row(i, "", "in the uploads list, but the API returned no details for it",
                             f"https://www.youtube.com/watch?v={i}") for i in ids if i not in found]
    return result("channel", now, [found[i] for i in ids if i in found], channel=channel_info(ch),
                  max_videos=max_videos, quota_units_used=yt.units, notes=notes, left_out=left_out)


def collect_from_audit(data, channel_id: str | None = None, now: datetime | None = None) -> dict:
    now = now or now_utc()
    channels = data.get("channels") if isinstance(data, dict) else None
    if not isinstance(channels, list) or not channels:
        raise InputProblem("That file has no channels in it. Give the 01_channels.json written by the channel audit.")
    names = "; ".join(f"{c.get('title')} ({c.get('channel_id')})" for c in channels)
    if channel_id:
        ch = next((c for c in channels if c.get("channel_id") == channel_id), None)
        if ch is None:
            raise InputProblem(f"No channel with ID {channel_id} in that file. It holds: {names}.")
    else:
        ch = next((c for c in channels if c.get("is_own")), None)
        if ch is None:
            raise InputProblem(f"No channel in that file is marked as your own. Name one with --channel-id. It holds: {names}.")
    videos = {}
    for v in ch.get("videos") or []:
        if not v.get("video_id"):
            continue
        state = {True: YES, False: NO}.get(v.get("has_manual_captions"), UNKNOWN)
        videos.setdefault(v["video_id"], from_row(v, state, "the channel audit file has no captions value"))
    return result("channel audit file", now, list(videos.values()), channel=channel_info(ch),
                  max_videos=data.get("max_videos_per_channel"), data_as_of=data.get("created"))


# -- the user's own list -----------------------------------------------------

def norm_header(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split())


def detect_columns(header: list[str]) -> tuple[dict, str | None]:
    """field -> [column indexes], and the unit named in the duration header (s, m, h or None)."""
    columns: dict[str, list[int]] = {}
    unit = None
    for i, cell in enumerate(header):
        name = norm_header(cell)
        m = DURATION_HEADER_RE.match(name)
        if m:
            if "duration" not in columns:
                unit = m.group(1)[0] if m.group(1) else None
                columns["duration"] = [i]
            continue
        for field, names in HEADERS.items():
            if name in names:
                columns.setdefault(field, []).append(i)
                break
    return columns, unit


def parse_video_ref(ids: list[str], urls: list[str]) -> tuple[str | None, str | None]:
    """(video id, url) from the id and url cells. A YouTube link wins over an id cell."""
    cells = [c for c in urls + ids if c]
    for c in cells:
        m = VIDEO_URL_RE.search(c)
        if m:
            return m.group(1), f"https://www.youtube.com/watch?v={m.group(1)}"
    for c in cells:
        if VIDEO_ID_RE.match(c):
            return c, f"https://www.youtube.com/watch?v={c}"
    # A team's own reference, such as "WEB-14": usable for counting, but there is no link to give.
    for c in cells:
        if not re.search(r"\s|/", c) and c.lower() not in ("total", "totals"):
            return c, None
    return None, None


def parse_list_duration(text: str, unit: str | None) -> tuple[int | None, bool]:
    """(seconds, is it a plain number with no unit). Clock times are m:ss or h:mm:ss."""
    t = (text or "").strip()
    if not t:
        return None, False
    seconds = None
    m = CLOCK_RE.match(t)
    if m:
        h, mins, secs = (int(x or 0) for x in m.groups())
        seconds = h * 3600 + mins * 60 + secs
    elif t.upper().startswith("P"):
        seconds = ytapi.parse_duration(t.upper())
    else:
        try:
            number = float(t.replace(",", ""))
        except ValueError:
            number = None
        if number is not None:
            if unit is None:
                return None, True
            seconds = number * UNIT_SECONDS[unit]
        else:
            m = WORDS_DURATION_RE.match(t)
            if m:
                h, mins, secs = (float(x or 0) for x in m.groups())
                seconds = h * 3600 + mins * 60 + secs
    if seconds is None or not 0 < seconds <= MAX_VIDEO_SECONDS:
        return None, False
    return max(int(round(seconds)), 1), False


def parse_views(text: str) -> int | None:
    t = (text or "").strip()
    if VIEWS_RE.match(t):
        return int(re.sub(r"[, ]", "", t.split(".")[0]))
    m = SHORT_VIEWS_RE.match(t)
    if m:
        return int(round(float(m.group(1)) * {"K": 1_000, "M": 1_000_000}[m.group(2).upper()]))
    return None


def parse_list_date(text: str, now: datetime) -> datetime | None:
    """ISO dates and dates with a month name. 03/04/2026 could be March or April, so it is not used."""
    t = (text or "").strip()
    dt = ytapi.parse_time(t) if re.match(r"^\d{4}-\d{2}-\d{2}", t) else None
    if dt is None:
        for fmt in DATE_FORMATS:
            try:
                dt = datetime.strptime(t, fmt).replace(tzinfo=timezone.utc)
                break
            except ValueError:
                continue
    return dt if dt and dt <= now else None


def caption_state(cells: list[str]) -> tuple[str, str]:
    """One state from every captions cell about a video. Blank cells say nothing either way."""
    given = [c for c in cells if c]
    if not given:
        return UNKNOWN, "captions left blank in the list"
    states = {CAPTION_WORDS.get(c.lower(), UNKNOWN) for c in given}
    if UNKNOWN in states:
        odd = next(c for c in given if c.lower() not in CAPTION_WORDS)
        return UNKNOWN, f"captions value \"{odd}\" is not a plain yes or no"
    if len(states) > 1:
        return UNKNOWN, "the list says both yes and no"
    return states.pop(), ""


def status_of(cells: list[str], assume_published: bool) -> tuple[str | None, str]:
    """(status, "") for a video to audit, or (None, reason) for one to leave out."""
    given = list(dict.fromkeys(c for c in cells if c))
    if not given:
        return ("published", "") if assume_published else (None, "status is blank")
    known = [STATUS_WORDS.get(c.lower()) for c in given]
    for raw, status in zip(given, known):
        if status is None:
            return None, f"status \"{raw}\" is not one this tool knows"
    out = [s for s in known if s not in AUDITED_STATUSES]
    if out:
        mixed = len(set(known)) > 1
        return None, (f"the list gives more than one status ({', '.join(dict.fromkeys(known))})" if mixed
                      else {"draft": "draft", "private": "private", "scheduled": "not published yet"}[out[0]])
    return ("unlisted" if "unlisted" in known else "published"), ""


def read_table(raw: bytes) -> list[list[str]]:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", "replace")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", "replace")
    first = next((line for line in text.splitlines() if line.strip()), "")
    delimiter = max(",;\t", key=first.count)
    rows = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    return [[c.strip() for c in r] for r in rows]


def collect_from_list(raw: bytes, assume_published: bool = False, duration_unit: str | None = None,
                      now: datetime | None = None) -> dict:
    now = now or now_utc()
    try:
        table = read_table(raw)
    except csv.Error as e:
        raise InputProblem(f"The list could not be read as CSV: {e}.")
    numbered = [(n, r) for n, r in enumerate(table, 1) if any(r)]
    if not numbered:
        raise InputProblem("The list is empty.")
    header = numbered[0][1]
    columns, unit = detect_columns(header)
    if "id" not in columns and "url" not in columns:
        raise InputProblem("The list needs a column named id or url. Columns found: " + ", ".join(h for h in header if h) + ".")
    if "status" not in columns and not assume_published:
        raise InputProblem("The list has no status column, so drafts cannot be told from published videos. Add one, "
                           "or pass --assume-published if every row is a published video.")

    def cells(row, field):
        return [row[i] if i < len(row) else "" for i in columns.get(field, [])]

    def first(rows, field):
        return next((c for r in rows for c in cells(r, field) if c), "")

    notes, left_out = [], []
    groups: dict[str, list] = {}
    urls: dict[str, str | None] = {}
    for n, row in numbered[1:]:
        video_id, url = parse_video_ref(cells(row, "id"), cells(row, "url"))
        if video_id is None:
            left_out.append(left_out_row(None, first([row], "title"), f"row {n}: no YouTube video ID or link"))
            continue
        groups.setdefault(video_id, []).append(row)
        urls[video_id] = urls.get(video_id) or url

    # A plain "45" could be seconds or minutes. No video runs longer than 12 hours (720 minutes),
    # so a column holding a plain number above 720 must be in seconds. Otherwise the unit is asked for.
    unit = duration_unit[0] if duration_unit else unit
    plain = [float(c.replace(",", "")) for rows in groups.values() for r in rows for c in cells(r, "duration")
             if parse_list_duration(c, None)[1]]
    if plain and unit is None:
        if max(plain) > MAX_VIDEO_SECONDS / 60:
            unit = "s"
            notes.append("Lengths are plain numbers with no unit. They were read as seconds, because at least one is too large to be minutes.")
        else:
            notes.append(f"{len(plain)} length(s) are plain numbers that could be seconds or minutes, so they were not used. "
                         "Run collect again with --duration-unit minutes or --duration-unit seconds.")

    videos = []
    unread = Counter()
    for video_id, rows in groups.items():
        title = first(rows, "title")
        status, reason = status_of([c for r in rows for c in cells(r, "status")], assume_published)
        if status is None:
            left_out.append(left_out_row(video_id, title, reason, urls[video_id]))
            continue
        state, why = caption_state([c for r in rows for c in cells(r, "captions")])
        if "captions" not in columns:
            why = "the list has no captions column"
        parsed = {
            "length": [parse_list_duration(c, unit)[0] for r in rows for c in cells(r, "duration")],
            "views": [parse_views(c) for r in rows for c in cells(r, "views")],
            "publish date": [parse_list_date(c, now) for r in rows for c in cells(r, "published")],
        }
        for field, column in (("length", "duration"), ("views", "views"), ("publish date", "published")):
            if first(rows, column) and not any(x is not None for x in parsed[field]):
                unread[field] += 1
        seconds = next((x for x in parsed["length"] if x), None)
        views = max((x for x in parsed["views"] if x is not None), default=None)   # lifetime views only grow
        date = next((x for x in parsed["publish date"] if x), None)
        monthly = None
        if views is not None and date:
            monthly = round(views / max((now - date).total_seconds() / 86400 / DAYS_PER_MONTH, 1.0))
        videos.append(make_video(
            video_id, state, why, url=urls[video_id], title=title, type=first(rows, "type"), status=status,
            duration_seconds=seconds, views=views, views_per_month=monthly,
            published_at=date.isoformat() if date else None, hashtag_shorts="#shorts" in title.lower()))

    if "captions" not in columns:
        notes.append("No captions column was found, so captions are not known for every video.")
    repeated = sum(1 for rows in groups.values() if len(rows) > 1)
    if repeated:
        notes.append(f"{repeated} video(s) appear on more than one row. Each is counted once.")
    for field, count in unread.items():
        if field != "length" or not plain or unit:
            notes.append(f"The {field} could not be read for {count} video(s), so it is treated as not known.")
    if assume_published:
        notes.append("Rows with no status were treated as published, because --assume-published was given.")
    used = {i for idx in columns.values() for i in idx}
    return result("list", now, videos, left_out=left_out, notes=notes, data_as_of=None, columns={
        "used": {f: [header[i] for i in idx] for f, idx in columns.items()},
        "not_used": [h for i, h in enumerate(header) if h and i not in used],
    })


def cmd_collect(args) -> int:
    if args.channel_id and not args.from_audit:
        raise InputProblem("--channel-id only works with --from.")
    if (args.assume_published or args.duration_unit) and not args.from_csv:
        raise InputProblem("--assume-published and --duration-unit only work with --from-csv.")
    if args.max_videos < 1:
        raise InputProblem("--max-videos must be at least 1.")
    others = [os.path.basename(p) for p in glob.glob(os.path.join(glob.escape(args.out), "01_*.json"))
              if os.path.basename(p) != VIDEOS_FILE]
    if others:
        # The channel audit also writes 02_analysis.json and 03_summary.md. Do not overwrite them.
        raise InputProblem(f"{args.out} already holds another tool's run ({others[0]}). Pick a new folder for --out.")

    if args.channel:
        try:
            yt = ytapi.YouTube(budget=args.budget)
        except ytapi.MissingKey as e:
            raise InputProblem(str(e))
        print(f"Cost: up to {upload_cost(args.max_videos)} quota units for {args.max_videos} videos "
              "(plus one of the day's 100 searches if the channel has to be found by search).")
        try:
            data = collect_channel(yt, args.channel, args.max_videos)
        except ytapi.BudgetExceeded as e:
            print(str(e), file=sys.stderr)
            return 1
        except ytapi.ApiError as e:
            print(f"YouTube API error: {e} {e.advice()}".strip(), file=sys.stderr)
            return 1
        print(yt.quota_line())
    elif args.from_audit:
        try:
            source = load_json(args.from_audit)
        except (OSError, ValueError) as e:
            raise InputProblem(f"Cannot read {args.from_audit}: {e}")
        data = collect_from_audit(source, args.channel_id)
    else:
        try:
            with open(args.from_csv, "rb") as f:
                raw = f.read()
        except OSError as e:
            raise InputProblem(f"Cannot read {args.from_csv}: {e}")
        data = collect_from_list(raw, args.assume_published, args.duration_unit)

    path = os.path.join(args.out, VIDEOS_FILE)
    save_json(path, data)
    if data["channel"]:
        print(f"Channel: {data['channel']['title']}")
    if data["columns"]:
        print("Columns read: " + "; ".join(f"{f} from \"{', '.join(h)}\"" for f, h in data["columns"]["used"].items()))
        if data["columns"]["not_used"]:
            print("Columns not used: " + ", ".join(data["columns"]["not_used"]))
    states = Counter(v["captions"] for v in data["videos"])
    print(f"Videos: {len(data['videos'])} (captions yes {states[YES]}, no {states[NO]}, not known {states[UNKNOWN]}). "
          f"Left out: {len(data['left_out'])}.")
    for note in data["notes"]:
        print("Note: " + note)
    print(f"Saved: {path}")
    print("Next: run analyze with the same --out folder.")
    return 0


# ---------------------------------------------------------------------------
# Step 2: analyse
# ---------------------------------------------------------------------------

def video_form(v: dict) -> str:
    """long, short or unknown, by the same rule as the channel audit. The API does not label Shorts."""
    d = v.get("duration_seconds") or 0
    if d <= 0:
        return "unknown"
    if d <= SHORT_SECONDS or (d <= SHORT_TAGGED_SECONDS and v.get("hashtag_shorts")):
        return "short"
    return "long"


def length_bucket(v: dict) -> str:
    d = v.get("duration_seconds") or 0
    if d <= 0:
        return "length not known"
    return next(name for name, longest in LENGTH_BUCKETS if d <= longest)


def minutes(seconds) -> float | None:
    return round(seconds / 60, 1) if seconds else None


def coverage(label: str, videos: list[dict]) -> dict:
    """Counts by state, and the lowest and highest possible share with captions."""
    n = len(videos)
    states = Counter(v["captions"] for v in videos)
    enough = n >= MIN_TO_COMPARE
    return {
        "kind": label, "videos": n, "with_captions": states[YES], "none": states[NO], "not_known": states[UNKNOWN],
        "share_lowest": round(100 * states[YES] / n, 1) if enough else None,
        "share_highest": round(100 * (states[YES] + states[UNKNOWN]) / n, 1) if enough else None,
        "too_few_to_compare": not enough,
    }


def coverage_by(videos: list[dict], label_of, order: list[str] | None = None) -> list[dict]:
    groups: dict[str, list] = {}
    for v in videos:
        groups.setdefault(label_of(v), []).append(v)
    names = [n for n in order if n in groups] if order else sorted(groups, key=lambda n: (-len(groups[n]), n))
    return [coverage(n, groups[n]) for n in names]


def coverage_by_type(videos: list[dict]) -> list[dict]:
    """Empty when no video has a type. "Webinar" and "webinar" are one type."""
    spelling: dict[str, str] = {}
    for v in videos:
        if v.get("type"):
            spelling.setdefault(v["type"].casefold(), v["type"])
    if not spelling:
        return []
    return coverage_by(videos, lambda v: spelling[v["type"].casefold()] if v.get("type") else "type not given")


def rank(videos: list[dict]) -> tuple[list[dict], str]:
    """Order a list by one measure, so that monthly and lifetime views are never compared with each other.

    Videos without the chosen measure go to the end. Returns (videos, basis).
    """
    with_views = [v for v in videos if v.get("views") is not None]
    monthly = [v for v in videos if v.get("views_per_month") is not None]
    if monthly and len(monthly) >= MONTHLY_BASIS_SHARE * len(with_views):
        basis = "views_per_month"
    elif with_views:
        basis = "views"
    elif any(v.get("published_at") for v in videos):
        basis = "published_at"
    else:
        basis = "none"

    def recency(v):
        dt = ytapi.parse_time(v.get("published_at"))
        return -dt.timestamp() if dt else 0

    def key(v):
        measured = basis in ("views_per_month", "views") and v.get(basis) is not None
        return (not measured, -v[basis] if measured else 0, v.get("views") is None, -(v.get("views") or 0),
                not v.get("published_at"), recency(v))
    return sorted(videos, key=key), basis


def first_batch(ranked: list[dict], basis: str) -> dict | None:
    """The fewest top-ranked videos that reach FIRST_BATCH_SHARE of the views of all of them."""
    if basis not in ("views_per_month", "views"):
        return None
    total = sum(v.get(basis) or 0 for v in ranked)
    if total <= 0:
        return None
    covered, batch = 0, []
    for v in ranked:
        batch.append(v)
        covered += v.get(basis) or 0
        if covered >= FIRST_BATCH_SHARE * total:
            break
    return {
        "basis": basis, "videos": len(batch), "video_ids": [v["video_id"] for v in batch],
        "views_covered": covered, "views_of_all_with_none": total, "share_covered": round(100 * covered / total, 1),
        "minutes": minutes(sum(v.get("duration_seconds") or 0 for v in batch)) or 0,
        "length_not_known": sum(1 for v in batch if not v.get("duration_seconds")),
    }


def list_rows(ranked: list[dict], basis: str, batch_ids=()) -> list[dict]:
    rows = []
    for i, v in enumerate(ranked, 1):
        rows.append(dict(
            v, rank=i, form=video_form(v), length_minutes=minutes(v.get("duration_seconds")),
            first_batch="yes" if v["video_id"] in batch_ids else "no",
            has_ranking_measure=v.get(basis) is not None if basis != "none" else False,
        ))
    return rows


def analyse(data: dict, now: datetime | None = None) -> dict:
    now = now or now_utc()
    left_out = list(data.get("left_out") or [])
    videos = []
    for v in data.get("videos") or []:
        if v.get("live"):
            left_out.append(left_out_row(v["video_id"], v.get("title"), "live or upcoming", v.get("url")))
        else:
            videos.append(v)
    none = [v for v in videos if v["captions"] == NO]
    unknown = [v for v in videos if v["captions"] == UNKNOWN]
    gaps, basis = rank(none)
    check, check_basis = rank(unknown)
    batch = first_batch(gaps, basis)
    forms = {"long": "long", "short": "short-form", "unknown": "length not known"}
    channel = data.get("channel")
    total_on_channel = (channel or {}).get("total_videos")
    limit = data.get("max_videos")
    seen = len(data.get("videos") or []) + len(data.get("left_out") or [])
    return {
        "tool": TOOL,
        "created": now.isoformat(),
        "source": data.get("source"),
        "data_as_of": data.get("data_as_of"),
        "channel": channel,
        "older_videos_not_read": bool(channel and limit and seen >= limit and (total_on_channel is None or total_on_channel > seen)),
        "rules": {
            "short_form_seconds": SHORT_SECONDS, "short_form_tagged_seconds": SHORT_TAGGED_SECONDS,
            "min_to_compare": MIN_TO_COMPARE, "first_batch_share": FIRST_BATCH_SHARE,
            "monthly_basis_share": MONTHLY_BASIS_SHARE,
        },
        "notes": list(data.get("notes") or []),
        "totals": coverage("all videos", videos),
        "by_form": coverage_by(videos, lambda v: forms[video_form(v)], list(forms.values())),
        "by_length": coverage_by(videos, length_bucket, [n for n, _ in LENGTH_BUCKETS] + ["length not known"]),
        "by_type": coverage_by_type(videos),
        "minutes_to_caption": minutes(sum(v.get("duration_seconds") or 0 for v in none)) or 0,
        "none_with_length_not_known": sum(1 for v in none if not v.get("duration_seconds")),
        "minutes_not_known": minutes(sum(v.get("duration_seconds") or 0 for v in unknown)) or 0,
        "ranked_by": basis,
        "to_check_ranked_by": check_basis,
        "first_batch": batch,
        "gaps": list_rows(gaps, basis, set(batch["video_ids"]) if batch else ()),
        "to_check": list_rows(check, check_basis),
        "left_out": left_out,
    }


GAP_COLUMNS = ["rank", "first_batch", "title", "url", "video_id", "type", "form", "status", "length_minutes", "duration",
               "views_per_month", "views", "published_at"]
CHECK_COLUMNS = ["rank", "title", "url", "video_id", "type", "form", "status", "captions_why_not_known", "length_minutes",
                 "duration", "views_per_month", "views", "published_at"]

BASIS_TEXT = {
    "views_per_month": "views per month (lifetime views divided by age)",
    "views": "lifetime views, because views per month needs a publish date and too few videos have one",
    "published_at": "publish date, newest first, because no views are known",
    "none": "the order they were given in, because neither views nor dates are known",
}


def num(value, suffix: str = "") -> str:
    if value is None:
        return "not known"
    text = f"{value:,.1f}" if isinstance(value, float) else f"{value:,}"
    return (text[:-2] if text.endswith(".0") else text) + suffix


def share_text(c: dict) -> str:
    if c["videos"] == 0:
        return "no videos"
    if c["too_few_to_compare"]:
        return f"too few to compare (under {MIN_TO_COMPARE})"
    if c["share_lowest"] == c["share_highest"]:
        return num(c["share_lowest"], "%")
    return f"{num(c['share_lowest'], '%')} to {num(c['share_highest'], '%')}"


def cell(text) -> str:
    return " ".join(str(text or "").split()).replace("|", "\\|")


def linked(v: dict) -> str:
    title = cell(v.get("title") or v.get("video_id") or "(no title)")
    if not v.get("url"):
        return title
    return "[" + title.replace("[", "\\[").replace("]", "\\]") + f"]({v['url']})"


def coverage_table(rows: list[dict], heading: str) -> list[str]:
    out = [f"| {heading} | Videos | With captions | None | Not known | Share with captions |", "|---|---|---|---|---|---|"]
    for c in rows:
        out.append(f"| {cell(c['kind'])} | {c['videos']} | {c['with_captions']} | {c['none']} | {c['not_known']} | {share_text(c)} |")
    return out


def more_line(rows: list, path: str) -> list[str]:
    return ["", f"Showing {ROWS_SHOWN} of {len(rows)}. The full list is in `{path}`."] if len(rows) > ROWS_SHOWN else []


def to_markdown(a: dict) -> str:
    t = a["totals"]
    source = {"channel": "the YouTube Data API", "channel audit file": "a channel audit file",
              "list": "the user's own list"}.get(a["source"], a["source"])
    lines = ["# Caption audit: data summary", ""]
    if a["channel"]:
        lines.append(f"- Channel: {a['channel'].get('title')}")
    lines.append(f"- Source: {source}" + (f", read on {a['data_as_of'][:10]}" if a["data_as_of"] else ""))
    lines.append(f"- Videos audited: {t['videos']}. Left out: {len(a['left_out'])}")
    if a["older_videos_not_read"]:
        lines.append("- Only the latest uploads were read. The channel may have older videos that are not in this audit: raise --max-videos to include them")
    lines += [f"- Note: {n}" for n in a["notes"]]

    lines += ["", "## Totals", ""] + coverage_table([t], "Kind")
    if t["not_known"] and not t["too_few_to_compare"]:
        lines += ["", "A share is a range when some videos are \"not known\": the lowest figure if none of them has captions, "
                  "the highest if all of them do."]
    lines += ["", f"Video still to caption: {num(a['minutes_to_caption'])} minutes across {t['none']} video(s) with none."]
    if a["none_with_length_not_known"]:
        lines.append(f"{a['none_with_length_not_known']} of them have no known length, so the real total is higher.")
    if t["not_known"]:
        lines.append(f"Another {t['not_known']} video(s) are not known ({num(a['minutes_not_known'])} minutes where the length is known). They are not in that total.")

    lines += ["", "## By form", "", f"Short-form means {SHORT_SECONDS} seconds or less, or up to three minutes when tagged #shorts. "
              "This is a rule of thumb.", ""] + coverage_table(a["by_form"], "Form")
    lines += ["", "## By length", ""] + coverage_table(a["by_length"], "Length")
    if a["by_type"]:
        lines += ["", "## By type", ""] + coverage_table(a["by_type"], "Type")

    lines += ["", "## First batch", ""]
    b = a["first_batch"]
    if b:
        kind = "monthly" if b["basis"] == "views_per_month" else "lifetime"
        lines.append(f"Caption the top {b['videos']} video(s) in the list below first. They hold {num(b['share_covered'], '%')} of the "
                     f"{kind} views of all videos with none ({num(b['views_covered'])} of {num(b['views_of_all_with_none'])}), "
                     f"and run {num(b['minutes'])} minutes in total.")
        if b["length_not_known"]:
            lines.append(f"{b['length_not_known']} of them have no known length, so the real total is higher.")
        missing = sum(1 for g in a["gaps"] if not g["has_ranking_measure"])
        if missing:
            lines.append(f"{missing} video(s) with none have no {kind} views figure. They are not in that sum and sit at the end of the list.")
    elif not a["gaps"]:
        lines.append("No video is known to lack captions, so there is no batch to pick.")
    else:
        lines.append("No first batch was picked, because no views are known for these videos.")

    lines += ["", "## Videos with no uploaded captions", ""]
    if a["gaps"]:
        lines += [f"Ranked by {BASIS_TEXT[a['ranked_by']]}.", "",
                  "| Rank | Video | First batch | Form | Minutes | Views/month | Views |", "|---|---|---|---|---|---|---|"]
        for g in a["gaps"][:ROWS_SHOWN]:
            lines.append(f"| {g['rank']} | {linked(g)} | {g['first_batch']} | {g['form']} | {num(g['length_minutes'])} | "
                         f"{num(g['views_per_month'])} | {num(g['views'])} |")
        lines += more_line(a["gaps"], "caption-gaps.csv")
    else:
        lines.append("None found.")

    lines += ["", "## Videos to open and check", ""]
    if a["to_check"]:
        lines += ["Captions are not known for these. Do not order captions for them until someone has looked.", "",
                  "| Video | Why it is not known | Minutes | Views |", "|---|---|---|---|"]
        for g in a["to_check"][:ROWS_SHOWN]:
            lines.append(f"| {linked(g)} | {cell(g['captions_why_not_known'])} | {num(g['length_minutes'])} | {num(g['views'])} |")
        lines += more_line(a["to_check"], "caption-to-check.csv")
    else:
        lines.append("None. Every video audited has a yes or a no.")

    lines += ["", "## Left out", ""]
    if a["left_out"]:
        lines += ["| Video | Reason |", "|---|---|"]
        lines += [f"| {linked(v)} | {cell(v['reason'])} |" for v in a["left_out"][:ROWS_SHOWN]]
        lines += more_line(a["left_out"], "02_analysis.json")
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"


def cmd_analyze(args) -> int:
    path = os.path.join(args.out, VIDEOS_FILE)
    try:
        data = load_json(path)
    except (OSError, ValueError) as e:
        raise InputProblem(f"Cannot read {path}: {e}. Run the collect step first.")
    if not isinstance(data, dict) or data.get("tool") != TOOL:
        raise InputProblem(f"{path} was not written by this tool's collect step.")
    analysis = analyse(data)
    summary = to_markdown(analysis)
    save_json(os.path.join(args.out, "02_analysis.json"), analysis)
    with open(os.path.join(args.out, "03_summary.md"), "w", encoding="utf-8") as f:
        f.write(summary)
    save_csv(os.path.join(args.out, "caption-gaps.csv"), analysis["gaps"], GAP_COLUMNS)
    save_csv(os.path.join(args.out, "caption-to-check.csv"), analysis["to_check"], CHECK_COLUMNS)
    print(summary)
    print(f"Saved: 02_analysis.json, 03_summary.md, caption-gaps.csv, caption-to-check.csv in {args.out}")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="YouTube caption audit: collect and analyse.")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("collect", help="read the videos from a channel, a channel audit file or a list")
    src = s.add_mutually_exclusive_group(required=True)
    src.add_argument("--channel", help="your channel: @handle, URL or channel ID (about 9 quota units for 200 videos)")
    src.add_argument("--from", dest="from_audit", metavar="PATH", help="a 01_channels.json from the channel audit (no quota)")
    src.add_argument("--from-csv", metavar="PATH", help="your own list of videos (no quota)")
    s.add_argument("--max-videos", type=int, default=200, help="with --channel: latest videos to read (default 200)")
    s.add_argument("--budget", type=int, default=1000, help="with --channel: stop before using more quota units than this")
    s.add_argument("--channel-id", help="with --from: which channel to take, when none is marked as your own")
    s.add_argument("--assume-published", action="store_true", help="with --from-csv: treat rows with no status as published")
    s.add_argument("--duration-unit", choices=["seconds", "minutes"], help="with --from-csv: the unit of plain-number lengths")
    s.add_argument("--out", required=True, help="folder for this run's files")
    s.set_defaults(func=cmd_collect)

    s = sub.add_parser("analyze", help="count, rank and pick a first batch (no API calls)")
    s.add_argument("--out", required=True)
    s.set_defaults(func=cmd_analyze)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except InputProblem as e:
        print(str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
