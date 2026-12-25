#!/usr/bin/env python3
"""Small YouTube Data API v3 client for the marketing-expert workflows.

Standard library only. Python 3.8+.

The same file is copied into each workflow's scripts folder so that every
workflow folder can be installed on its own. If you change it, change every copy.

What it does:
  - Reads the API key from the YOUTUBE_API_KEY environment variable.
  - Counts quota units and searches as it goes and stops before a budget is passed.
    YouTube counts searches apart from everything else: 100 searches a day, and
    10,000 units a day for all other calls (Google's quota page, read 2026-12-25).
  - Never prints the key, in output or in error messages.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

API_ROOT = "https://www.googleapis.com/youtube/v3/"
DAILY_QUOTA = 10_000      # units a day, shared by every call except search
DAILY_SEARCHES = 100      # search.list has its own allowance of calls a day
SEARCH = "search"
DEFAULT_COST = 1          # every other read used here costs 1 unit
PAGE_SIZE = 50

SETUP_HINT = (
    "No API key found. Set one with:\n"
    "    export YOUTUBE_API_KEY=\"your-key\"\n"
    "A key is free. See references/api-key-setup.md for the five steps."
)

CHANNEL_ID_RE = re.compile(r"^UC[0-9A-Za-z_-]{22}$")
CHANNEL_URL_RE = re.compile(
    r"youtube\.com/(?:channel/(UC[0-9A-Za-z_-]{22})|(@[^/?#\s]+)|c/([^/?#\s]+)|user/([^/?#\s]+))",
    re.IGNORECASE,
)
DURATION_RE = re.compile(
    r"^P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$"
)
TIMESTAMP_LINE_RE = re.compile(r"^\s*[-*•]?\s*\(?((?:\d{1,2}:)?\d{1,2}:\d{2})\)?\s*[-–—:]?\s+\S")


class MissingKey(Exception):
    pass


class BudgetExceeded(Exception):
    pass


class ApiError(Exception):
    def __init__(self, status: int, reason: str, message: str):
        super().__init__(f"{status} {reason}: {message}".strip())
        self.status = status
        self.reason = reason
        self.message = message

    def advice(self) -> str:
        """A plain-language next step for the common failures."""
        if self.reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
            return ("A daily allowance is used up: 10,000 units, or 100 searches, which YouTube counts apart. "
                    "Both reset at midnight Pacific Time. Run again then, or run fewer searches.")
        if self.reason in ("keyInvalid", "badRequest") and "API key" in self.message:
            return "The API key was rejected. Check that it was copied in full."
        if self.reason in ("accessNotConfigured", "forbidden", "SERVICE_DISABLED") or self.status == 403:
            return ("Access was refused. Check that YouTube Data API v3 is enabled for the key's project "
                    "and that the key is not restricted to another API.")
        if self.status == 0:
            return "Could not reach the API. Check the network connection and try again."
        return ""


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def http_get_json(url: str, timeout: int = 30, retries: int = 3) -> dict:
    """GET a URL and parse JSON. Retries server errors. Never leaks the URL."""
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                "Accept": "application/json",
                "User-Agent": "marketing-expert-workflows/1.0",
            })
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            try:
                err = json.loads(body).get("error", {})
            except ValueError:
                err = {}
            reason = ""
            if isinstance(err, dict):
                reason = ((err.get("errors") or [{}])[0]).get("reason", "") or err.get("status", "")
                message = err.get("message", "") or body[:200]
            else:
                message = body[:200]
            if e.code in (500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            # "from None" keeps the request URL, which holds the key, out of the traceback.
            raise ApiError(e.code, reason, message) from None
        except urllib.error.URLError as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise ApiError(0, "network", str(e.reason)) from None
        except ValueError:
            raise ApiError(0, "badResponse", "The API returned something that is not JSON.") from None
    raise ApiError(0, "network", "No response.")


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------

def parse_duration(text: str | None) -> int:
    """ISO 8601 duration ('PT1H2M3S') to whole seconds. Unknown or empty gives 0."""
    if not text:
        return 0
    m = DURATION_RE.match(text)
    if not m:
        return 0
    weeks, days, hours, minutes, seconds = m.groups()
    total = (
        int(weeks or 0) * 604800 + int(days or 0) * 86400 + int(hours or 0) * 3600
        + int(minutes or 0) * 60 + float(seconds or 0)
    )
    return int(total)


def parse_time(text: str | None) -> datetime | None:
    """RFC 3339 timestamp from the API to an aware UTC datetime."""
    if not text:
        return None
    t = text.strip().replace("Z", "+00:00")
    # Python before 3.11 needs 0, 3 or 6 fractional digits.
    m = re.match(r"^(.*T\d{2}:\d{2}:\d{2})(\.\d+)?(.*)$", t)
    if m and m.group(2):
        t = m.group(1) + (m.group(2) + "000000")[:7] + m.group(3)
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def fmt_duration(seconds: int | float | None) -> str:
    if not seconds:
        return "0:00"
    seconds = int(round(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def to_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def count_chapters(description: str | None) -> int:
    """Number of timestamp lines if they form valid chapters, else 0.

    Valid means: first is 0:00, at least three, ascending.
    """
    if not description:
        return 0
    stamps = []
    for line in description.splitlines():
        m = TIMESTAMP_LINE_RE.match(line)
        if m:
            secs = 0
            for part in m.group(1).split(":"):
                secs = secs * 60 + int(part)
            stamps.append(secs)
    if len(stamps) < 3 or stamps[0] != 0:
        return 0
    if any(b <= a for a, b in zip(stamps, stamps[1:])):
        return 0
    return len(stamps)


def parse_channel_ref(ref: str) -> tuple[str, str]:
    """Classify what the user typed for a channel.

    Returns (kind, value) where kind is id, handle, user, custom or search.
    """
    ref = ref.strip()
    if CHANNEL_ID_RE.match(ref):
        return "id", ref
    if ref.startswith("@") and " " not in ref:
        return "handle", ref
    m = CHANNEL_URL_RE.search(ref)
    if m:
        if m.group(1):
            return "id", m.group(1)
        if m.group(2):
            return "handle", urllib.parse.unquote(m.group(2))
        if m.group(3):
            return "custom", urllib.parse.unquote(m.group(3))
        if m.group(4):
            return "user", urllib.parse.unquote(m.group(4))
    if "/" not in ref and " " not in ref and "." not in ref:
        return "handle", "@" + ref
    return "search", ref


def video_row(video: dict, now: datetime | None = None) -> dict:
    """Flatten one API video resource into the fields the workflows use."""
    now = now or datetime.now(timezone.utc)
    snippet = video.get("snippet", {})
    stats = video.get("statistics", {})
    details = video.get("contentDetails", {})
    published = parse_time(snippet.get("publishedAt"))
    age_days = max((now - published).total_seconds() / 86400, 0) if published else None
    views = to_int(stats.get("viewCount"))
    months = max(age_days / 30.44, 1.0) if age_days is not None else None
    description = snippet.get("description", "") or ""
    title = snippet.get("title", "") or ""
    duration = parse_duration(details.get("duration"))
    return {
        "video_id": video.get("id"),
        "url": f"https://www.youtube.com/watch?v={video.get('id')}",
        "title": title,
        "description_start": description[:300],
        "channel_id": snippet.get("channelId"),
        "channel_title": snippet.get("channelTitle"),
        "published_at": published.isoformat() if published else None,
        "age_days": round(age_days, 1) if age_days is not None else None,
        "age_months": round(age_days / 30.44, 1) if age_days is not None else None,
        "duration_seconds": duration,
        "duration": fmt_duration(duration),
        "views": views,
        "likes": to_int(stats.get("likeCount")),
        "comments": to_int(stats.get("commentCount")),
        "views_per_month": round(views / months) if views is not None and months else None,
        "has_manual_captions": details.get("caption") == "true",
        "chapters": count_chapters(description),
        "tag_count": len(snippet.get("tags", []) or []),
        "hashtag_shorts": "#shorts" in (title + " " + description).lower(),
        "live": snippet.get("liveBroadcastContent", "none") != "none",
        "language": snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage"),
    }


def channel_row(channel: dict) -> dict:
    snippet = channel.get("snippet", {})
    stats = channel.get("statistics", {})
    hidden = bool(stats.get("hiddenSubscriberCount"))
    created = parse_time(snippet.get("publishedAt"))
    return {
        "channel_id": channel.get("id"),
        "title": snippet.get("title"),
        "handle": snippet.get("customUrl"),
        "url": f"https://www.youtube.com/channel/{channel.get('id')}",
        "country": snippet.get("country"),
        "created_at": created.isoformat() if created else None,
        "subscribers": None if hidden else to_int(stats.get("subscriberCount")),
        "subscribers_hidden": hidden,
        "total_views": to_int(stats.get("viewCount")),
        "total_videos": to_int(stats.get("videoCount")),
        "uploads_playlist": (channel.get("contentDetails", {}).get("relatedPlaylists", {}) or {}).get("uploads"),
    }


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------

class YouTube:
    """Thin client. `fetch` can be replaced in tests with a function(url) -> dict."""

    def __init__(self, key: str | None = None, budget: int | None = None, fetch=None, pause: float = 0.05,
                 search_budget: int | None = DAILY_SEARCHES):
        self.key = key if key is not None else os.environ.get("YOUTUBE_API_KEY", "").strip()
        if not self.key:
            raise MissingKey(SETUP_HINT)
        self.budget = budget                  # most units this run may spend; None for no limit
        self.search_budget = search_budget    # most searches this run may make
        self.units = 0
        self.searches = 0
        self.calls = 0
        self.pause = pause
        self._fetch = fetch or http_get_json

    # -- low level ---------------------------------------------------------

    def get(self, resource: str, **params) -> dict:
        is_search = resource == SEARCH
        if is_search:
            if self.search_budget is not None and self.searches + 1 > self.search_budget:
                raise BudgetExceeded(
                    f"Stopped before another search: {self.searches} of the {self.search_budget} searches "
                    "allowed for this run are used."
                )
        elif self.budget is not None and self.units + DEFAULT_COST > self.budget:
            raise BudgetExceeded(
                f"Stopped before spending {DEFAULT_COST} more unit(s): {self.units} of the {self.budget}-unit budget are used."
            )
        clean = {k: v for k, v in params.items() if v is not None and v != ""}
        clean["key"] = self.key
        url = API_ROOT + resource + "?" + urllib.parse.urlencode(clean)
        data = self._fetch(url)
        if is_search:
            self.searches += 1
        else:
            self.units += DEFAULT_COST
        self.calls += 1
        if self.pause:
            time.sleep(self.pause)
        return data

    def paged(self, resource: str, max_items: int, **params) -> list[dict]:
        items: list[dict] = []
        token = None
        while len(items) < max_items:
            page = self.get(resource, maxResults=min(PAGE_SIZE, max_items - len(items)), pageToken=token, **params)
            items.extend(page.get("items", []))
            token = page.get("nextPageToken")
            if not token:
                break
        return items[:max_items]

    # -- channels ----------------------------------------------------------

    def resolve_channel(self, ref: str) -> dict | None:
        """Find a channel from an ID, @handle, URL or name. Returns a channel_row or None."""
        kind, value = parse_channel_ref(ref)
        parts = "snippet,statistics,contentDetails"
        data: dict = {}
        if kind == "id":
            data = self.get("channels", part=parts, id=value)
        elif kind == "handle":
            data = self.get("channels", part=parts, forHandle=value)
        elif kind == "user":
            data = self.get("channels", part=parts, forUsername=value)
        if not data.get("items"):
            # Custom URLs and plain names have no direct lookup. A search uses one of the day's 100.
            if kind in ("custom", "search", "handle", "user"):
                found = self.get("search", part="snippet", type="channel", q=value.lstrip("@"), maxResults=1)
                hits = found.get("items", [])
                if not hits:
                    return None
                channel_id = hits[0].get("id", {}).get("channelId") or hits[0].get("snippet", {}).get("channelId")
                if not channel_id:
                    return None
                data = self.get("channels", part=parts, id=channel_id)
        items = data.get("items", [])
        return channel_row(items[0]) if items else None

    def channels(self, ids: list[str]) -> dict[str, dict]:
        """channel_id -> channel_row, 50 per call."""
        out: dict[str, dict] = {}
        unique = list(dict.fromkeys(i for i in ids if i))
        for i in range(0, len(unique), PAGE_SIZE):
            data = self.get("channels", part="snippet,statistics,contentDetails",
                            id=",".join(unique[i:i + PAGE_SIZE]), maxResults=PAGE_SIZE)
            for ch in data.get("items", []):
                out[ch["id"]] = channel_row(ch)
        return out

    def channel_upload_ids(self, uploads_playlist: str | None, max_videos: int) -> list[str]:
        """Latest video IDs from a channel's uploads playlist. 1 unit per 50."""
        if not uploads_playlist:
            return []
        try:
            items = self.paged("playlistItems", max_videos, part="contentDetails", playlistId=uploads_playlist)
        except ApiError as e:
            if e.status == 404 or e.reason == "playlistNotFound":
                return []   # a channel with no public uploads
            raise
        return [i.get("contentDetails", {}).get("videoId") for i in items if i.get("contentDetails", {}).get("videoId")]

    # -- videos ------------------------------------------------------------

    def videos(self, ids: list[str], now: datetime | None = None) -> list[dict]:
        """video_row for each ID, in the order given. 1 unit per 50."""
        unique = list(dict.fromkeys(i for i in ids if i))
        found: dict[str, dict] = {}
        for i in range(0, len(unique), PAGE_SIZE):
            data = self.get("videos", part="snippet,statistics,contentDetails",
                            id=",".join(unique[i:i + PAGE_SIZE]), maxResults=PAGE_SIZE)
            for v in data.get("items", []):
                found[v["id"]] = video_row(v, now)
        return [found[i] for i in unique if i in found]

    def search_video_ids(self, query: str, max_results: int = 20, region: str | None = None,
                         language: str | None = None) -> list[str]:
        """Video IDs for a search, in rank order. Uses one of the day's 100 searches."""
        data = self.get("search", part="snippet", type="video", q=query, order="relevance",
                        maxResults=min(max_results, PAGE_SIZE), regionCode=region,
                        relevanceLanguage=language, safeSearch="none")
        ids = []
        for item in data.get("items", []):
            vid = item.get("id", {}).get("videoId")
            if vid:
                ids.append(vid)
        return ids

    # -- comments ----------------------------------------------------------

    def top_comments(self, video_id: str, max_comments: int = 40) -> list[dict]:
        """Top-level comments by relevance. Empty when comments are off. 1 unit per 100."""
        try:
            data = self.get("commentThreads", part="snippet", videoId=video_id, order="relevance",
                            maxResults=min(max_comments, 100), textFormat="plainText")
        except ApiError as e:
            # Only the "comments are off" and "video gone" cases are safe to skip.
            # A quota error is also a 403 and must not be swallowed.
            if e.reason in ("commentsDisabled", "videoNotFound") or e.status == 404:
                return []
            raise
        out = []
        for item in data.get("items", []):
            top = item.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
            text = (top.get("textOriginal") or top.get("textDisplay") or "").strip()
            if text:
                out.append({
                    "text": text[:600],
                    "likes": to_int(top.get("likeCount")) or 0,
                    "replies": to_int(item.get("snippet", {}).get("totalReplyCount")) or 0,
                    "published_at": top.get("publishedAt"),
                })
        return out

    def quota_line(self) -> str:
        return (f"Quota used this run: {self.units} of {DAILY_QUOTA:,} daily units and "
                f"{self.searches} of {DAILY_SEARCHES} daily searches, in {self.calls} calls.")
