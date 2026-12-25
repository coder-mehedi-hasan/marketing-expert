#!/usr/bin/env python3
"""YouTube sponsorship tracker: which sponsors do video descriptions name?

Three steps, with a judging step by the agent between the last two.

  1. collect   Read each channel's latest uploads with their full descriptions.
               About 3 quota units per channel for 50 videos.
                                        -> 01_videos.json
  2. detect    Find lines that seem to name a sponsor, and weaker signals that
               do not. No API calls.    -> 02_candidates.json,
                                           03_judgments.template.json
     (agent)   Say for each candidate whether a sponsor is really named.
                                        -> 03_judgments.json
  3. report    Check every quote, then count by channel size and sponsor type.
               No API calls.            -> 04_summary.json, 04_summary.md,
                                           sponsors.csv, videos.csv

Usage:
    python3 sponsor_tracker.py collect --channels @one @two --max-videos 50 --out out
    python3 sponsor_tracker.py collect --from-csv my-videos.csv --out out
    python3 sponsor_tracker.py detect --out out
    python3 sponsor_tracker.py report --out out

Standard library only. Python 3.8+. Needs YOUTUBE_API_KEY only for collect --channels.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ytapi  # noqa: E402

# Channel size tiers: (label, lowest subscriber count). A channel belongs to the last tier it reaches.
TIERS = [
    ("under 10,000", 0),
    ("10,000 to 99,999", 10_000),
    ("100,000 to 999,999", 100_000),
    ("1 million or more", 1_000_000),
]
UNKNOWN_TIER = "unknown"       # subscriber count hidden by the channel, or not given in the CSV
MIN_TIER_VIDEOS = 20           # a tier with fewer videos gets a warning
MIN_TIER_CHANNELS = 3          # a tier with fewer channels gets a warning
DOMINANT_SHARE = 0.5           # warn when one channel holds more than this share of a group's sponsored videos
MAX_QUOTE_CHARS = 300          # quote the whole line up to this length, and only the sentence when it is longer
MAX_NAME_WORDS = 6             # a guessed sponsor name is cut to this many words
SPONSORS_IN_SUMMARY = 20       # rows in the sponsor table of 04_summary.md; sponsors.csv holds them all

VIDEO_PARTS = "snippet,statistics,contentDetails"
PAID_PART = "paidProductPlacementDetails"


# ---------------------------------------------------------------------------
# Wording
# ---------------------------------------------------------------------------

THIS_VIDEO = r"(?:this|today['’]s|the|my|our)\s+(?:video|episode|stream|podcast|show|series|channel|upload|tutorial)"

# Statements that name whoever stands beside them. Order matters: the first match on a stretch of text wins.
STRONG_PATTERNS = [
    ("thanks for sponsoring", re.compile(
        r"\b(?:thanks|thank\s+you|shout[\s-]?out)\b(?:[\w\s,]{0,30}?\bto\b)?\s+(?P<name>\S.{0,80}?)\s*,?\s+for\s+"
        r"(?:\w+\s+){0,3}?(?:sponsoring|sponsorship|partnering)\b", re.IGNORECASE)),
    ("is the sponsor", re.compile(
        r"(?P<before>\S.*?)\s*,?\s+(?:is|are|was|were)\s+(?:the|a|an|our|today['’]s|this\s+\w+['’]s)\s+"
        r"(?:\w+\s+){0,2}?sponsors?\b", re.IGNORECASE)),
    ("sponsored this video", re.compile(
        r"(?P<before>\S.*?)\s*,?\s+(?:(?:has|have|also|kindly|generously|proudly)\s+)*(?:sponsored|sponsors)\s+"
        + THIS_VIDEO, re.IGNORECASE)),
    ("sponsored by", re.compile(r"\bsponsored\s+(?:in\s+part\s+)?by\b(?P<after>.*)", re.IGNORECASE)),
    ("paid partnership with", re.compile(
        r"\bpaid\s+(?:partnership|promotion|collaboration|advertisement|ad)\s+(?:with|for|by|from)\b(?P<after>.*)",
        re.IGNORECASE)),
    ("in partnership with", re.compile(r"\bin\s+(?:paid\s+)?partnership\s+with\b(?P<after>.*)", re.IGNORECASE)),
    ("brought to you by", re.compile(r"\bbrought\s+to\s+you\s+(?:today\s+)?by\b(?P<after>.*)", re.IGNORECASE)),
    ("our sponsor", re.compile(
        r"\b(?:our|today['’]s|this\s+(?:video|episode|week|month)['’]s)\s+sponsors?\b"
        r"(?:\s+(?:of|for)\s+(?:this|today['’]s)\s+\w+)?\s*(?:is\b|are\b|[:,–—-])?(?P<after>.*)", re.IGNORECASE)),
    ("sponsor label", re.compile(r"^\W*(?:video\s+)?(?:sponsors?|sponsored)\s*[:–—-]\s*(?P<after>.*)", re.IGNORECASE)),
]

# Every pattern above needs one of these words. Checking first keeps long descriptions fast.
STRONG_HINT_RE = re.compile(r"sponsor|partner|paid|brought", re.IGNORECASE)

# "Not sponsored" and the like. Kept apart, because these say the opposite of a sponsor statement.
DENIAL_RE = re.compile(
    r"\b(?:not|never|isn['’]t|wasn['’]t|aren['’]t|no\s+one|nobody)\b[^.,;:]{0,25}\b(?:sponsor\w*|paid\s+(?:promotion|partnership))"
    r"|\bno\s+sponsors?\b|\bunsponsored\b", re.IGNORECASE)

# Signals that money, a gift or a sale may be involved, without a named sponsor. Never counted as one.
WEAK_PATTERNS = [
    ("discount_code", re.compile(
        r"(?i:\b(?:promo|discount|coupon|referral|voucher)\s+codes?\b)"
        r"|(?i:\b(?:use|with|enter|apply)\s+(?:my\s+|our\s+|the\s+)?(?:\w+\s+)?code)\b\s*:?\s*[\"'“‘]?[A-Z0-9]{3,}\b"
        r"|\b\d{1,2}\s?%\s+(?i:off|discount)\b")),
    ("affiliate_link", re.compile(
        r"\baffiliates?\b|\b(?:earn|receive|get)\b[^.]{0,30}\bcommissions?\b|\bamazon\s+associate\b", re.IGNORECASE)),
    ("ad_tag", re.compile(
        r"(?<!\w)#(?:ad|ads|advert|advertisement|sponsored|sponsor|paidpartnership|paidpromotion)(?!\w)"
        r"|\b(?:video|episode)\s+(?:is|was)\s+sponsored\b|\b(?:includes?|contains?)\s+(?:a\s+)?paid\s+\w+"
        r"|\bpaid\s+(?:promotion|partnership)\b", re.IGNORECASE)),
    ("own_shop", re.compile(
        r"\b(?:my|our)\s+(?:\w+\s+){0,2}?(?:shop|store|merch|merchandise|course|e-?book|book|templates?|presets?)\b"
        r"|\bmerch(?:andise)?\b", re.IGNORECASE)),
    ("gifted_product", re.compile(
        r"(?<!\w)#gifted(?!\w)|\bgifted\b|\bfree\s+of\s+charge\b|\b(?:sent|gave|given|provided)\b[^.]{0,40}\bfree\b"
        r"|\b(?:free|complimentary|review)\s+(?:samples?|units?|products?)\b", re.IGNORECASE)),
]
WEAK_LABELS = {
    "discount_code": "Discount or promo code",
    "affiliate_link": "Affiliate-link disclosure",
    "ad_tag": "Ad tag or paid-promotion wording with no name",
    "own_shop": "Creator's own shop, merchandise or product",
    "gifted_product": "Gifted or free product",
}

# A new sentence starts with anything but a small letter, so "Acme Inc. for sponsoring" stays whole.
SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+(?=[^a-z\s])")

# Where a guessed name ends, reading forward from the phrase.
NAME_END_RE = re.compile(
    r"[,;:!?|()\[\]\"“”\n]|\.(?=\s|$)|\s[–—-]+\s|\s(?=https?://)"
    r"|\s(?:for|who|which|that|where|whose|because|with|at|to|on|in|as|is|are|check|use|get|go|visit|click|sign|try|"
    r"start|head|download|and\s+(?:use|get|check|you|we|i|is))\b", re.IGNORECASE)
NAME_LEAD_RE = re.compile(
    r"^(?:(?:big|huge|special|many)\s+|(?:thanks|thank\s+you|shout[\s-]?out)\s+(?:to\s+)?|(?:check\s+out|visit|try|go\s+to)\s+"
    r"|(?:our|today['’]s|this\s+\w+['’]s)\s+sponsors?\s*,?\s*"
    r"|(?:our|my|the)\s+(?:\w+\s+)?(?:friends|folks|team|people|guys)\s+(?:over\s+)?(?:at|from)\s+|the\s+)", re.IGNORECASE)
NOT_NAMES = {"", "it", "them", "they", "you", "me", "us", "this", "below", "here", "who", "which", "that", "a", "an", "video"}


# ---------------------------------------------------------------------------
# Files and small helpers
# ---------------------------------------------------------------------------

class InputError(Exception):
    """A problem the user can fix. Printed without a traceback; exit code 2."""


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


def read_step(out: str, name: str, step: str):
    path = os.path.join(out, name)
    try:
        return load_json(path)
    except (OSError, ValueError) as e:
        raise InputError(f"Cannot read {path}: {e}. Run the {step} step first.") from None


def pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def tier_of(subscribers: int | None) -> str:
    if subscribers is None:
        return UNKNOWN_TIER
    label = TIERS[0][0]
    for name, lowest in TIERS:
        if subscribers >= lowest:
            label = name
    return label


def squash(text: str | None) -> str:
    """One form for comparing text: single spaces, straight quotes, no case."""
    text = (text or "").replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(text.split()).casefold()


# ---------------------------------------------------------------------------
# Step 1: collect
# ---------------------------------------------------------------------------

def build_video(item: dict, now: datetime | None = None) -> dict:
    """The fields this tool needs from one API video, with the whole description."""
    base = ytapi.video_row(item, now)
    flag = (item.get(PAID_PART) or {}).get("hasPaidProductPlacement")
    return {
        "video_id": base["video_id"],
        "url": base["url"],
        "channel_id": base["channel_id"],
        "title": base["title"],
        "description": (item.get("snippet") or {}).get("description") or "",
        "published_at": base["published_at"],
        "views": base["views"],
        "duration_seconds": base["duration_seconds"],
        "duration": base["duration"],
        "paid_promotion_flag": flag if isinstance(flag, bool) else None,
    }


def fetch_videos(yt: ytapi.YouTube, ids: list[str], state: dict, now: datetime | None = None) -> list[dict]:
    """Videos in the order given, 50 per call. 1 unit per call.

    state["paid_flag_available"] turns False if the API refuses the paid-promotion part; later calls leave it out.
    """
    unique = list(dict.fromkeys(i for i in ids if i))
    found: dict[str, dict] = {}
    for start in range(0, len(unique), ytapi.PAGE_SIZE):
        batch = ",".join(unique[start:start + ytapi.PAGE_SIZE])
        part = VIDEO_PARTS + ("," + PAID_PART if state["paid_flag_available"] else "")
        try:
            data = yt.get("videos", part=part, id=batch, maxResults=ytapi.PAGE_SIZE)
        except ytapi.ApiError as e:
            if e.status != 400 or not state["paid_flag_available"] or "API key" in e.message:
                raise
            # Try once without the part. If something else was wrong, this call fails too and the error is shown.
            data = yt.get("videos", part=VIDEO_PARTS, id=batch, maxResults=ytapi.PAGE_SIZE)
            state["paid_flag_available"] = False
        for item in data.get("items", []):
            found[item["id"]] = build_video(item, now)
    return [found[i] for i in unique if i in found]


def collect(yt: ytapi.YouTube, refs: list[str], max_videos: int, now: datetime | None = None, log=print) -> dict:
    now = now or datetime.now(timezone.utc)
    state = {"paid_flag_available": True}
    data = {
        "created": now.isoformat(), "source": "api", "max_videos_per_channel": max_videos,
        "paid_flag_available": True, "stopped_early": None, "channels": [], "not_found": [], "videos": [],
        "quota_units_used": 0,
    }
    seen = set()
    try:
        for ref in refs:
            before = yt.searches
            ch = yt.resolve_channel(ref)
            if ch is None:
                data["not_found"].append(ref)
                log(f"  Not found: {ref}")
                continue
            if ch["channel_id"] in seen:
                continue
            by_search = yt.searches > before
            videos = fetch_videos(yt, yt.channel_upload_ids(ch["uploads_playlist"], max_videos), state, now)
            for v in videos:
                v["channel_id"] = ch["channel_id"]
            seen.add(ch["channel_id"])
            data["channels"].append({
                "channel_id": ch["channel_id"], "title": ch["title"], "handle": ch["handle"], "url": ch["url"],
                "asked_for": ref, "matched_by_search": by_search,
                "subscribers": ch["subscribers"], "subscribers_hidden": ch["subscribers_hidden"],
                "videos_read": len(videos),
            })
            data["videos"].extend(videos)
            log(f"  {ch['title']}: {len(videos)} videos" + (f" (search match for '{ref}': check it)" if by_search else ""))
    except (ytapi.BudgetExceeded, ytapi.ApiError) as e:
        if not data["channels"]:
            raise
        data["stopped_early"] = str(e)     # keep the channels that were read in full
    data["paid_flag_available"] = state["paid_flag_available"]
    data["quota_units_used"] = yt.units
    data["searches_used"] = yt.searches
    return data


CSV_REQUIRED = ("video_id", "channel_id", "description")
VIDEO_URL_RE = re.compile(r"(?:[?&]v=|youtu\.be/|/shorts/|/live/)([0-9A-Za-z_-]{11})")


def parse_subscribers(text: str | None) -> int | None:
    """'12,500', '12.5K' or '1.2M' to a whole number. Anything else is unknown."""
    m = re.match(r"^\s*(\d[\d,]*(?:\.\d+)?)\s*([km]?)\s*$", text or "", re.IGNORECASE)
    if not m:
        return None
    return int(round(float(m.group(1).replace(",", "")) * {"": 1, "k": 1_000, "m": 1_000_000}[m.group(2).lower()]))


def collect_csv(path: str, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    csv.field_size_limit(10_000_000)
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            header = f.readline()
            f.seek(0)
            delimiter = max(",;\t", key=header.count)
            rows = list(csv.reader(f, delimiter=delimiter))
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        raise InputError(f"Cannot read {path} as a UTF-8 CSV: {e}") from None
    names = [re.sub(r"[^a-z0-9]+", "_", h.lower()).strip("_") for h in rows[0]] if rows else []
    missing = [c for c in CSV_REQUIRED if c not in names]
    if missing:
        raise InputError(f"{path} has no column named: {', '.join(missing)}. Needed: {', '.join(CSV_REQUIRED)}.")

    channels: dict[str, dict] = {}
    videos: dict[str, dict] = {}
    skipped = 0
    for cells in rows[1:]:
        if not any(c.strip() for c in cells):
            continue
        row = dict(zip(names, cells))
        vid, cid = row.get("video_id", "").strip(), row.get("channel_id", "").strip()
        m = VIDEO_URL_RE.search(vid)
        vid = m.group(1) if m else vid
        if not vid or not cid or vid in videos:
            skipped += 1
            continue
        ch = channels.setdefault(cid, {
            "channel_id": cid, "title": None, "handle": None, "url": None, "asked_for": cid, "matched_by_search": False,
            "subscribers": None, "subscribers_hidden": None, "videos_read": 0})
        ch["title"] = ch["title"] or row.get("channel_title", "").strip() or None
        if ch["subscribers"] is None:
            ch["subscribers"] = parse_subscribers(row.get("subscribers"))
        ch["videos_read"] += 1
        videos[vid] = {
            "video_id": vid, "url": f"https://www.youtube.com/watch?v={vid}", "channel_id": cid,
            "title": row.get("title", "").strip(), "description": row.get("description", ""),
            "published_at": None, "views": None, "duration_seconds": None, "duration": None,
            "paid_promotion_flag": None,
        }
    for ch in channels.values():
        ch["title"] = ch["title"] or ch["channel_id"]
    return {
        "created": now.isoformat(), "source": "csv", "max_videos_per_channel": None, "paid_flag_available": False,
        "stopped_early": None, "channels": list(channels.values()), "not_found": [], "rows_skipped": skipped,
        "videos": list(videos.values()), "quota_units_used": 0,
    }


def cmd_collect(args) -> int:
    path = os.path.join(args.out, "01_videos.json")
    if args.from_csv:
        data = collect_csv(args.from_csv)
        if data["rows_skipped"]:
            print(f"Skipped {data['rows_skipped']} row(s) with no video or channel ID, or a repeated video ID.")
    else:
        try:
            yt = ytapi.YouTube(budget=args.budget)
        except ytapi.MissingKey as e:
            raise InputError(str(e)) from None
        try:
            data = collect(yt, args.channels, args.max_videos)
        except ytapi.BudgetExceeded as e:
            print(str(e), file=sys.stderr)
            return 1
        except ytapi.ApiError as e:
            print(f"YouTube API error: {e}\n{e.advice()}", file=sys.stderr)
            return 1
        print(yt.quota_line())
    if not data["channels"]:
        raise InputError("No channels were found. Check the handles, URLs or CSV rows.")
    save_json(path, data)
    sizes = Counter(tier_of(c["subscribers"]) for c in data["channels"])
    print(f"Read {len(data['videos'])} videos from {len(data['channels'])} channels.")
    print("Channels by size: " + ", ".join(f"{t}: {sizes[t]}" for t in tier_names() if sizes[t]))
    if data["not_found"]:
        print("Not found: " + ", ".join(data["not_found"]))
    if data["source"] == "api":
        flags = Counter(v["paid_promotion_flag"] for v in data["videos"])
        if data["paid_flag_available"]:
            print(f"Paid-promotion flag: {flags[True]} true, {flags[False]} false, {flags[None]} not returned.")
        else:
            print("The API refused the paid-promotion field, so the flag is unknown for some or all videos.")
    if data["stopped_early"]:
        print(f"Stopped early: {data['stopped_early']} Channels after the last one listed were not read.")
    print(f"Saved: {path}")
    print("Next: python3 sponsor_tracker.py detect --out " + args.out)
    return 0


# ---------------------------------------------------------------------------
# Step 2: detect
# ---------------------------------------------------------------------------

def clean_name(text: str) -> str:
    """Trim a stretch of text to something that looks like a name. '' when nothing is left."""
    text = text.strip().strip("*_@#'\"“”‘’").strip()
    previous = None
    while previous != text:
        previous = text
        text = NAME_LEAD_RE.sub("", text).lstrip("@ ")
    text = re.sub(r"^https?://(?:www\.)?([^/\s?#]+).*$", r"\1", text, flags=re.IGNORECASE)
    text = " ".join(text.split()[:MAX_NAME_WORDS])
    text = re.sub(r"['’]s$", "", text).strip(" .,:;*_'\"“”‘’–—-")
    return "" if text.casefold() in NOT_NAMES or not re.search(r"\w", text) else text


def name_after(text: str) -> str:
    text = text.lstrip(" \t:*–—-")
    if re.match(r"https?://", text, re.IGNORECASE):
        return clean_name(text.split()[0])
    lead = NAME_LEAD_RE.match(text)      # "our friends at Acme": step over the lead before looking for the end
    while lead and lead.end():
        text = text[lead.end():]
        lead = NAME_LEAD_RE.match(text)
    end = NAME_END_RE.search(text)
    return clean_name(text[:end.start()] if end else text)


def name_before(text: str) -> str:
    text = re.sub(r"[\s,]+(?:who|which|that)$", "", text.strip(), flags=re.IGNORECASE)
    clause = re.split(r"[,;:!?|()]\s*|\s[–—-]+\s", text)[-1]
    return clean_name(" ".join(clause.split()[-(MAX_NAME_WORDS + 3):]))


def strong_statements(sentence: str) -> list[dict]:
    """Every sponsor statement in one sentence: its wording type and the guessed name."""
    found, taken = [], []
    if not STRONG_HINT_RE.search(sentence):
        return found
    for wording, rx in STRONG_PATTERNS:
        for m in rx.finditer(sentence):
            groups = m.groupdict()
            # The words that make the statement, without the open-ended text on either side.
            start = m.end("before") if groups.get("before") is not None else m.start()
            end = m.start("after") if groups.get("after") is not None else m.end()
            if any(start < b and end > a for a, b in taken):
                continue
            taken.append((start, end))
            if groups.get("after") is not None:
                guess = name_after(groups["after"])
            elif groups.get("before") is not None:
                guess = name_before(groups["before"])
            else:
                guess = clean_name(groups["name"])
            if any(squash(guess) == squash(f["guess"]) for f in found):
                continue
            found.append({"wording": wording, "guess": guess})
    if len(found) > 1:      # "Sponsored by Acme, our sponsor": a blank guess adds nothing beside a named one
        found = [f for f in found if f["guess"]] or found[:1]
    return found


def scan_description(description: str) -> dict:
    """Sponsor statements, weak signals and 'not sponsored' statements in one description."""
    out = {"strong": [], "weak": [], "denials": []}
    lines = description.splitlines()
    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            continue
        named_here = False
        for sentence in SENTENCE_END_RE.split(line):
            quote = line if len(line) <= MAX_QUOTE_CHARS else sentence
            if DENIAL_RE.search(sentence):
                out["denials"].append({"quoted_line": quote})
                named_here = True      # its wording is about sponsorship, but it is not an ad tag
                continue
            for hit in strong_statements(sentence):
                item = {"quoted_line": quote, "guessed_name": hit["guess"], "wording": hit["wording"]}
                if not hit["guess"] and re.search(r"(?:sponsors?|by|with|for|is)\s*[:–—-]?\s*$", line, re.IGNORECASE):
                    # "Today's sponsor:" with the name on the next line. Quote both lines.
                    j = next((k for k in range(i + 1, len(lines)) if lines[k].strip()), None)
                    if j is not None:
                        item["guessed_name"] = name_after(lines[j].strip())
                        item["quoted_line"] = "\n".join([quote] + lines[i + 1:j] + [lines[j].strip()])
                named_here = True
                if item not in out["strong"]:
                    out["strong"].append(item)
        for kind, rx in WEAK_PATTERNS:
            if kind == "ad_tag" and named_here:
                continue           # the line says more than a bare tag does
            m = rx.search(line)
            if m:
                quote = line if len(line) <= MAX_QUOTE_CHARS else next(
                    (s for s in SENTENCE_END_RE.split(line) if rx.search(s)), line)
                out["weak"].append({"kind": kind, "quoted_line": quote})
    return out


def detect(data: dict, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    titles = {c["channel_id"]: c["title"] for c in data.get("channels", [])}
    candidates, weak, denials, unnamed = [], [], [], []
    for v in data.get("videos", []):
        base = {"video_id": v["video_id"], "channel_id": v["channel_id"], "channel": titles.get(v["channel_id"]),
                "video_title": v.get("title"), "url": v.get("url")}
        found = scan_description(v.get("description") or "")
        for n, item in enumerate(found["strong"], 1):
            candidates.append(dict(base, candidate_id=f"{v['video_id']}#{n}", **item))
        weak.extend(dict(base, **item) for item in found["weak"])
        denials.extend(dict(base, **item) for item in found["denials"])
        if v.get("paid_promotion_flag") is True and not found["strong"]:
            unnamed.append(dict(base, status="flagged, sponsor not named"))
    return {
        "created": now.isoformat(), "videos_read": len(data.get("videos", [])), "candidates": candidates,
        "weak_signals": weak, "not_sponsored_statements": denials, "flagged_sponsor_not_named": unnamed,
    }


def judgment_template(found: dict) -> list[dict]:
    return [{
        "candidate_id": c["candidate_id"], "video_id": c["video_id"], "channel": c["channel"],
        "video_title": c["video_title"], "quoted_line": c["quoted_line"], "guessed_name": c["guessed_name"],
        "is_sponsor": None, "sponsor": "", "category": "", "note": "",
    } for c in found["candidates"]]


def count_weak(signals: list[dict]) -> list[dict]:
    out = []
    for kind, label in WEAK_LABELS.items():
        hits = [s for s in signals if s["kind"] == kind]
        out.append({"kind": kind, "label": label, "videos": len({s["video_id"] for s in hits}),
                    "channels": len({s["channel_id"] for s in hits})})
    return out


def cmd_detect(args) -> int:
    data = read_step(args.out, "01_videos.json", "collect")
    found = detect(data)
    save_json(os.path.join(args.out, "02_candidates.json"), found)
    save_json(os.path.join(args.out, "03_judgments.template.json"), judgment_template(found))
    cands = found["candidates"]
    print(f"Descriptions read: {found['videos_read']}")
    print(f"Sponsor statements to judge: {len(cands)}, in {len({c['video_id'] for c in cands})} videos "
          f"on {len({c['channel_id'] for c in cands})} channels")
    print(f"Flagged by YouTube, no sponsor statement found: {len(found['flagged_sponsor_not_named'])} videos")
    print(f"'Not sponsored' statements: {len(found['not_sponsored_statements'])}")
    print("Weak signals (never counted as a sponsor):")
    for w in count_weak(found["weak_signals"]):
        print(f"  {w['label']}: {w['videos']} videos, {w['channels']} channels")
    print(f"Saved: 02_candidates.json, 03_judgments.template.json in {args.out}")
    print("Next: copy 03_judgments.template.json to 03_judgments.json, fill is_sponsor, sponsor, category and note")
    print("  in every row, then run: sponsor_tracker.py report --out " + args.out)
    return 0


# ---------------------------------------------------------------------------
# Step 3: report
# ---------------------------------------------------------------------------

def contains_name(name: str, text: str) -> bool:
    """The name stands in the text, ignoring case, and is not just part of a longer word."""
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(squash(name)) + r"(?![a-z0-9])", squash(text)))


def check_judgments(rows, found: dict, data: dict) -> list[str]:
    """Every reason the judgments cannot be counted yet. Empty when they can."""
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return ["03_judgments.json must be a list of rows, like the template."]
    problems = []
    descriptions = {v["video_id"]: v.get("description") or "" for v in data.get("videos", [])}
    candidates = {c["candidate_id"]: c for c in found.get("candidates", [])}
    seen = set()
    for n, r in enumerate(rows, 1):
        cid, vid = r.get("candidate_id"), r.get("video_id")
        where = f"row {n} ({cid or vid or 'no id'})"
        seen.add(cid)
        if not isinstance(r.get("is_sponsor"), bool):
            problems.append(f"{where}: is_sponsor must be true or false.")
            continue
        if cid in candidates and candidates[cid]["video_id"] != vid:
            problems.append(f"{where}: video_id does not match the candidate.")
            continue
        if not r["is_sponsor"]:
            continue
        name, quote = r.get("sponsor"), r.get("quoted_line")
        if not isinstance(name, str) or not name.strip():
            problems.append(f"{where}: is_sponsor is true but sponsor is empty.")
        elif not isinstance(quote, str) or not contains_name(name, quote):
            problems.append(f"{where}: the name '{name}' is not in the quoted line.")
        if vid not in descriptions:
            problems.append(f"{where}: no video with this ID was collected.")
        elif not isinstance(quote, str) or not quote.strip() or squash(quote) not in squash(descriptions[vid]):
            problems.append(f"{where}: the quoted line is not in the video's description.")
    for cid in candidates:
        if cid not in seen:
            problems.append(f"candidate {cid}: no judgment. Copy its row from the template and fill it.")
    return problems


def sponsor_key(name: str) -> str:
    """One key for spellings of the same name: 'Acme', 'acme.com' and "Acme's" count together."""
    key = re.sub(r"^www\.", "", squash(name))
    key = re.sub(r"'s$", "", key)
    key = re.sub(r"\.(?:com|co|io|net|org|app|ai)$", "", key)
    return "".join(ch for ch in key if ch.isalnum()) or squash(name)


def tier_names() -> list[str]:
    return [name for name, _ in TIERS] + [UNKNOWN_TIER]


def share_block(videos: list[dict], sponsored: set[str], titles: dict) -> dict:
    """Video and channel shares for one group of videos, with the channel that dominates it, if any."""
    channels = {v["channel_id"] for v in videos}
    hits = [v for v in videos if v["video_id"] in sponsored]
    per_channel = Counter(v["channel_id"] for v in hits)
    top_id, top_n = per_channel.most_common(1)[0] if per_channel else (None, 0)
    return {
        "videos": len(videos), "videos_naming_sponsor": len(hits), "video_share": pct(len(hits), len(videos)),
        "channels": len(channels), "channels_naming_sponsor": len(per_channel),
        "channel_share": pct(len(per_channel), len(channels)),
        "top_channel": titles.get(top_id), "top_channel_videos": top_n, "top_channel_share": pct(top_n, len(hits)),
    }


def group_warnings(block: dict) -> list[str]:
    out = []
    if block["top_channel_videos"] > DOMINANT_SHARE * block["videos_naming_sponsor"]:
        out.append(f"{block['top_channel']} holds {block['top_channel_videos']} of the "
                   f"{block['videos_naming_sponsor']} sponsored videos, so the figures mostly describe that channel.")
    if block["videos"] < MIN_TIER_VIDEOS:
        out.append(f"Only {block['videos']} video(s) read (fewer than {MIN_TIER_VIDEOS}).")
    if block["channels"] < MIN_TIER_CHANNELS:
        out.append(f"Only {block['channels']} channel(s) read (fewer than {MIN_TIER_CHANNELS}).")
    return out


def category_rows(mentions: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for m in mentions:
        groups.setdefault(m["category"], []).append(m)
    rows = [{"category": c, "videos": len({m["video_id"] for m in ms}), "channels": len({m["channel_id"] for m in ms}),
             "sponsors": len({m["key"] for m in ms})} for c, ms in groups.items()]
    return sorted(rows, key=lambda r: (-r["channels"], -r["videos"], r["category"]))


def build_mentions(rows: list[dict], data: dict) -> list[dict]:
    """One row per sponsor per video, from the rows judged true."""
    videos = {v["video_id"]: v for v in data["videos"]}
    channels = {c["channel_id"]: c for c in data["channels"]}
    out: dict[tuple, dict] = {}
    for r in rows:
        if not r["is_sponsor"]:
            continue
        v = videos[r["video_id"]]
        ch = channels.get(v["channel_id"], {})
        key = sponsor_key(r["sponsor"])
        out.setdefault((v["video_id"], key), {
            "key": key, "sponsor": r["sponsor"].strip(),
            "category": " ".join(str(r.get("category") or "").split()).lower() or "unclear",
            "channel_id": v["channel_id"], "channel": ch.get("title"), "subscribers": ch.get("subscribers"),
            "size_tier": tier_of(ch.get("subscribers")), "video_id": v["video_id"], "video_title": v.get("title"),
            "published_at": v.get("published_at"), "views": v.get("views"), "url": v.get("url"),
            "quoted_line": r["quoted_line"], "note": str(r.get("note") or ""),
        })
    return list(out.values())


def sponsor_rows(mentions: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for m in mentions:
        groups.setdefault(m["key"], []).append(m)
    rows = []
    for ms in groups.values():
        spellings = Counter(m["sponsor"] for m in ms)
        rows.append({
            "sponsor": spellings.most_common(1)[0][0], "spellings": sorted(spellings),
            "categories": sorted({m["category"] for m in ms}),
            "channels": len({m["channel_id"] for m in ms}), "videos": len(ms),
            "channel_names": sorted({str(m["channel"]) for m in ms}),
            "size_tiers": [t for t in tier_names() if any(m["size_tier"] == t for m in ms)],
            "example_quote": ms[0]["quoted_line"], "example_url": ms[0]["url"],
        })
    return sorted(rows, key=lambda r: (-r["channels"], -r["videos"], r["sponsor"].casefold()))


def summarise(data: dict, found: dict, rows: list[dict], now: datetime | None = None) -> dict:
    """All the counts. Call check_judgments first: this trusts the rows."""
    now = now or datetime.now(timezone.utc)
    videos = data["videos"]
    titles = {c["channel_id"]: c["title"] for c in data["channels"]}
    tier_by_channel = {c["channel_id"]: tier_of(c.get("subscribers")) for c in data["channels"]}
    mentions = build_mentions(rows, data)
    sponsored = {m["video_id"] for m in mentions}

    overall = share_block(videos, sponsored, titles)
    overall["warnings"] = group_warnings(overall)
    tiers = []
    for tier in tier_names():
        group = [v for v in videos if tier_by_channel.get(v["channel_id"]) == tier]
        if not group:
            continue
        block = share_block(group, sponsored, titles)
        tiers.append(dict({"tier": tier}, **block, warnings=group_warnings(block),
                          categories=category_rows([m for m in mentions if m["size_tier"] == tier])))

    sponsors = sponsor_rows(mentions)
    flags = Counter(v.get("paid_promotion_flag") for v in videos)
    unnamed = [v for v in videos if v.get("paid_promotion_flag") is True and v["video_id"] not in sponsored]
    weak = found.get("weak_signals", [])
    dates = sorted(v["published_at"] for v in videos if v.get("published_at"))
    return {
        "created": now.isoformat(),
        "collected": data.get("created"), "source": data.get("source"), "stopped_early": data.get("stopped_early"),
        "not_found": data.get("not_found", []),
        "matched_by_search": [{"asked_for": c["asked_for"], "matched": c["title"]}
                              for c in data["channels"] if c.get("matched_by_search")],
        "channels_with_no_videos": [c["title"] for c in data["channels"] if not c.get("videos_read")],
        "oldest_video": dates[0] if dates else None, "newest_video": dates[-1] if dates else None,
        "rules": {"tiers": [{"tier": n, "from_subscribers": low} for n, low in TIERS],
                  "min_tier_videos": MIN_TIER_VIDEOS, "min_tier_channels": MIN_TIER_CHANNELS,
                  "dominant_share": DOMINANT_SHARE},
        "overall": overall, "tiers": tiers, "categories": category_rows(mentions), "sponsors": sponsors,
        "sponsors_with_several_categories": [s["sponsor"] for s in sponsors if len(s["categories"]) > 1],
        "paid_flag": {"available": data.get("paid_flag_available", False), "true": flags[True],
                      "false": flags[False], "unknown": flags[None]},
        "flagged_no_named_sponsor": [{"channel": titles.get(v["channel_id"]), "title": v.get("title"), "url": v.get("url")}
                                     for v in unnamed],
        "weak_signals": count_weak(weak),
        "videos_with_only_weak_signals": len({w["video_id"] for w in weak} - sponsored),
        "not_sponsored_statements": len({d["video_id"] for d in found.get("not_sponsored_statements", [])}),
        "candidates_judged": len(rows), "candidates_rejected": sum(1 for r in rows if not r["is_sponsor"]),
        "mentions": mentions,
    }


def cell(text) -> str:
    return " ".join(str(text if text is not None else "").split()).replace("|", "\\|")


def share_text(part: int, whole: int, share: float | None) -> str:
    return f"{part} of {whole} ({share:g}%)" if share is not None else "n/a"


def to_markdown(s: dict) -> str:
    o = s["overall"]
    lines = [
        "# Sponsorship tracker: data summary", "",
        "A sponsor is counted only when the video's written description names one. Weak signals are listed apart.", "",
        "## Overall", "",
        f"- Videos naming a sponsor: {share_text(o['videos_naming_sponsor'], o['videos'], o['video_share'])}",
        f"- Channels naming a sponsor at least once: "
        f"{share_text(o['channels_naming_sponsor'], o['channels'], o['channel_share'])}",
        f"- Different sponsors named: {len(s['sponsors'])}",
        f"- Statements judged: {s['candidates_judged']}, rejected: {s['candidates_rejected']}",
    ]
    if s["oldest_video"]:
        lines.append(f"- Videos published {s['oldest_video'][:10]} to {s['newest_video'][:10]}, collected {s['collected'][:10]}")
    else:
        lines.append(f"- Publish dates not known, collected {s['collected'][:10]}")
    lines += [f"- Warning: {w}" for w in o["warnings"]]

    lines += ["", "## By channel size", "",
              "| Subscribers | Videos naming a sponsor | Channels naming a sponsor | Warnings |", "|---|---|---|---|"]
    for t in s["tiers"]:
        lines.append(f"| {t['tier']} | {share_text(t['videos_naming_sponsor'], t['videos'], t['video_share'])} | "
                     f"{share_text(t['channels_naming_sponsor'], t['channels'], t['channel_share'])} | "
                     f"{cell(' '.join(t['warnings'])) or 'none'} |")

    lines += ["", "## Sponsor types by channel size", ""]
    if s["categories"]:
        lines += ["| Subscribers | Sponsor type | Channels | Videos | Different sponsors |", "|---|---|---|---|---|"]
        for group in s["tiers"] + [{"tier": "all sizes", "categories": s["categories"]}]:
            for c in group["categories"]:
                lines.append(f"| {group['tier']} | {cell(c['category'])} | {c['channels']} | {c['videos']} | {c['sponsors']} |")
    else:
        lines.append("No sponsor was named in any description.")

    if s["sponsors"]:
        lines += ["", "## Sponsors seen on the most channels", "",
                  "| Sponsor | Type | Channels | Videos | Exact words, one example |", "|---|---|---|---|---|"]
        for r in s["sponsors"][:SPONSORS_IN_SUMMARY]:
            lines.append(f"| {cell(r['sponsor'])} | {cell(', '.join(r['categories']))} | {r['channels']} | {r['videos']} | "
                         f"\"{cell(r['example_quote'])}\" ([video]({r['example_url']})) |")
        if len(s["sponsors"]) > SPONSORS_IN_SUMMARY:
            lines += ["", f"The other {len(s['sponsors']) - SPONSORS_IN_SUMMARY} sponsors are in sponsors.csv."]
    if s["sponsors_with_several_categories"]:
        lines += ["", "Given more than one type, so counted under each: "
                  + ", ".join(cell(n) for n in s["sponsors_with_several_categories"])]

    f = s["paid_flag"]
    lines += ["", "## Flagged as paid promotion, no sponsor named", ""]
    if not f["true"] and not f["false"]:
        lines.append("YouTube's paid-promotion flag was not available for these videos, so this cannot be counted.")
    else:
        lines.append(f"{len(s['flagged_no_named_sponsor'])} video(s). The flag was true for {f['true']}, false for {f['false']} "
                     f"and unknown for {f['unknown']}.")
        if s["flagged_no_named_sponsor"]:
            lines.append("")
            lines += [f"- {cell(v['channel'])}: [{cell(v['title'])}]({v['url']})" for v in s["flagged_no_named_sponsor"]]

    lines += ["", "## Weak signals (not counted as a named sponsor)", "", "| Signal | Videos | Channels |", "|---|---|---|"]
    lines += [f"| {w['label']} | {w['videos']} | {w['channels']} |" for w in s["weak_signals"]]
    lines += ["", f"Videos with a weak signal and no named sponsor: {s['videos_with_only_weak_signals']}. "
              f"Videos whose description says they are not sponsored: {s['not_sponsored_statements']}."]

    gaps = []
    if s["not_found"]:
        gaps.append("Channels not found: " + ", ".join(cell(n) for n in s["not_found"]))
    if s["matched_by_search"]:
        gaps.append("Channels matched by a name search, to confirm: "
                    + ", ".join(f"{cell(m['asked_for'])} matched {cell(m['matched'])}" for m in s["matched_by_search"]))
    if s["channels_with_no_videos"]:
        gaps.append("Channels with no public videos, left out of every share: "
                    + ", ".join(cell(n) for n in s["channels_with_no_videos"]))
    if s["stopped_early"]:
        gaps.append("Collection stopped early: " + cell(s["stopped_early"]))
    if gaps:
        lines += ["", "## Gaps in the sample", ""] + [f"- {g}" for g in gaps]
    return "\n".join(lines) + "\n"


SPONSOR_COLUMNS = ["sponsor", "category", "channel", "size_tier", "subscribers", "video_title", "published_at", "views",
                   "quoted_line", "note", "url"]
VIDEO_COLUMNS = ["channel", "size_tier", "subscribers", "title", "published_at", "duration", "views", "names_sponsor",
                 "sponsors", "paid_promotion_flag", "weak_signals", "url"]


def video_rows(data: dict, found: dict, summary: dict) -> list[dict]:
    channels = {c["channel_id"]: c for c in data["channels"]}
    names: dict[str, list[str]] = {}
    for m in summary["mentions"]:
        names.setdefault(m["video_id"], []).append(m["sponsor"])
    weak: dict[str, set] = {}
    for w in found.get("weak_signals", []):
        weak.setdefault(w["video_id"], set()).add(w["kind"])
    rows = []
    for v in data["videos"]:
        ch = channels.get(v["channel_id"], {})
        flag = v.get("paid_promotion_flag")
        rows.append(dict(
            v, channel=ch.get("title"), subscribers=ch.get("subscribers"), size_tier=tier_of(ch.get("subscribers")),
            names_sponsor="yes" if v["video_id"] in names else "no", sponsors="; ".join(names.get(v["video_id"], [])),
            paid_promotion_flag="unknown" if flag is None else str(flag).lower(),
            weak_signals="; ".join(sorted(weak.get(v["video_id"], ())))))
    return rows


def cmd_report(args) -> int:
    data = read_step(args.out, "01_videos.json", "collect")
    found = read_step(args.out, "02_candidates.json", "detect")
    if not data.get("videos"):
        raise InputError("No videos were collected, so there is nothing to count.")
    path = os.path.join(args.out, "03_judgments.json")
    if not os.path.exists(path) and not found["candidates"]:
        rows = []      # nothing to judge
    else:
        try:
            rows = load_json(path)
        except (OSError, ValueError) as e:
            raise InputError(f"Cannot read {path}: {e}. Copy 03_judgments.template.json to 03_judgments.json "
                             "and fill every row.") from None
    problems = check_judgments(rows, found, data)
    if problems:
        print(f"Nothing was counted: {len(problems)} problem(s) in {path}", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        return 2
    summary = summarise(data, found, rows)
    save_json(os.path.join(args.out, "04_summary.json"), summary)
    text = to_markdown(summary)
    with open(os.path.join(args.out, "04_summary.md"), "w", encoding="utf-8") as f:
        f.write(text)
    save_csv(os.path.join(args.out, "sponsors.csv"), summary["mentions"], SPONSOR_COLUMNS)
    save_csv(os.path.join(args.out, "videos.csv"), video_rows(data, found, summary), VIDEO_COLUMNS)
    print(text)
    print(f"Saved: 04_summary.json, 04_summary.md, sponsors.csv, videos.csv in {args.out}")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="YouTube sponsorship tracker: collect, detect and report.")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("collect", help="read each channel's latest uploads (about 3 quota units a channel)")
    source = s.add_mutually_exclusive_group(required=True)
    source.add_argument("--channels", nargs="+", help="channels: @handle, URL or channel ID")
    source.add_argument("--from-csv", help="your own list instead: video_id, channel_id, description, and optional "
                                           "title, channel_title, subscribers. No key needed")
    s.add_argument("--max-videos", type=int, default=50, help="latest videos to read per channel (default 50)")
    s.add_argument("--budget", type=int, default=1000, help="stop before using more quota units than this")
    s.add_argument("--out", default="out", help="folder for this run's files (default out)")
    s.set_defaults(func=cmd_collect)

    s = sub.add_parser("detect", help="find sponsor statements and weak signals (no API calls)")
    s.add_argument("--out", default="out")
    s.set_defaults(func=cmd_detect)

    s = sub.add_parser("report", help="check the judgments and count (no API calls)")
    s.add_argument("--out", default="out")
    s.set_defaults(func=cmd_report)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if getattr(args, "max_videos", 1) < 1:
        print("--max-videos must be at least 1.", file=sys.stderr)
        return 2
    try:
        return args.func(args)
    except InputError as e:
        print(str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
