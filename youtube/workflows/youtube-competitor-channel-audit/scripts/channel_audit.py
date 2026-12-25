#!/usr/bin/env python3
"""YouTube competitor channel audit: collect public channel data and analyse it.

Two steps.

  1. collect   Read each channel's latest uploads and their public numbers.
               About 3 quota units per channel for 50 videos.
                                        -> 01_channels.json
  2. analyze   Cadence, formats, outliers, title patterns, chapters and captions
               per channel, and a side-by-side comparison. No API calls.
                                        -> 02_analysis.json, 03_summary.md,
                                           channel-summary.csv, videos.csv

Usage:
    python3 channel_audit.py collect --channels @rival1 @rival2 --own @yourbrand --out out
    python3 channel_audit.py analyze --out out

Standard library only. Python 3.8+. Needs YOUTUBE_API_KEY for the collect step.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import statistics
import sys
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ytapi  # noqa: E402

MAX_CHANNELS = 8
MIN_AGE_DAYS = 7          # newer videos are still collecting views, so they are left out of medians
SHORT_SECONDS = 60        # at or under this is short-form
SHORT_TAGGED_SECONDS = 180  # up to this counts as short-form only when tagged #shorts
OUTLIER_MULTIPLE = 3.0    # views at this many times the channel's median make an outlier
MIN_FOR_MEDIAN = 5        # need this many videos of a form before calling outliers
MIN_FOR_PATTERN = 3       # need this many videos on each side to compare a title pattern
TREND_MIN_AGE_DAYS = 30   # videos younger than this are left out of the recent-against-earlier ratio

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

STOPWORDS = set("""
a an the and or but to of in on for with your you my our is are it this that how why what from at by vs be do i we
me us they them he she his her its as if so not no yes can will just about into than then when where who which all
any more most new get got make made using use used video videos full part ep episode official
""".split())

WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’\-]+")

# Hashtags and episode numbers are labels, not title ideas: "#shorts", "Coffee Chat #23", "Ep 12",
# and a short bare number that ends the title, as in "Sunday Catch-Up 4". Prices and years are kept.
LABEL_RE = re.compile(r"#\w+|\b(?:ep|episode|part|pt|vol|day)\.?\s*\d+\b|(?<![$£€\d.,])\b\d{1,3}\s*$", re.IGNORECASE)

TITLE_PATTERNS = {
    "number": re.compile(r"\d"),
    "question": re.compile(r"\?"),
    "how to": re.compile(r"\bhow to\b", re.IGNORECASE),
    "brackets": re.compile(r"[\(\[]"),
    "year": re.compile(r"\b20\d\d\b"),
    "versus": re.compile(r"\bvs\.?\b|\bversus\b", re.IGNORECASE),
    "capitalised word": re.compile(r"\b[A-Z]{3,}\b"),
    "first person": re.compile(r"\b(I|I'm|I've|My|We|Our)\b"),
    "colon or dash": re.compile(r":| [-–—|] "),
}

DURATION_BUCKETS = [
    ("under 5 min", 0, 300),
    ("5 to 10 min", 300, 600),
    ("10 to 20 min", 600, 1200),
    ("over 20 min", 1200, 10 ** 9),
]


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


def median(values) -> float | None:
    values = [v for v in values if v is not None]
    return statistics.median(values) if values else None


def pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


# ---------------------------------------------------------------------------
# Step 1: collect
# ---------------------------------------------------------------------------

def collect(yt: ytapi.YouTube, channel_refs: list[str], own_ref: str | None, max_videos: int,
            now: datetime | None = None, log=print) -> dict:
    now = now or now_utc()
    refs = [(r, False) for r in channel_refs]
    if own_ref:
        refs.insert(0, (own_ref, True))
    channels, not_found, seen = [], [], set()
    for ref, is_own in refs:
        ch = yt.resolve_channel(ref)
        if ch is None:
            not_found.append(ref)
            log(f"  Not found: {ref}")
            continue
        if ch["channel_id"] in seen:
            continue
        seen.add(ch["channel_id"])
        ids = yt.channel_upload_ids(ch["uploads_playlist"], max_videos)
        videos = yt.videos(ids, now)
        videos.sort(key=lambda v: v.get("published_at") or "", reverse=True)
        channels.append(dict(ch, ref=ref, is_own=is_own, videos=videos))
        log(f"  {ch['title']}: {len(videos)} videos")
    return {
        "created": now.isoformat(),
        "max_videos_per_channel": max_videos,
        "channels": channels,
        "not_found": not_found,
        "quota_units_used": yt.units,
        "searches_used": yt.searches,
    }


def cmd_collect(args) -> int:
    refs = list(args.channels)
    if len(refs) > MAX_CHANNELS:
        print(f"Using the first {MAX_CHANNELS} channels; ignoring: {', '.join(refs[MAX_CHANNELS:])}")
        refs = refs[:MAX_CHANNELS]
    try:
        yt = ytapi.YouTube(budget=args.budget)
    except ytapi.MissingKey as e:
        print(str(e), file=sys.stderr)
        return 2
    try:
        data = collect(yt, refs, args.own or None, args.max_videos)
    except ytapi.BudgetExceeded as e:
        print(str(e), file=sys.stderr)
        return 1
    except ytapi.ApiError as e:
        print(f"YouTube API error: {e}\n{e.advice()}", file=sys.stderr)
        return 1
    if not data["channels"]:
        print("No channels were found. Check the handles or URLs.", file=sys.stderr)
        return 1
    save_json(os.path.join(args.out, "01_channels.json"), data)
    print(yt.quota_line())
    if data["not_found"]:
        print("Not found: " + ", ".join(data["not_found"]))
    print(f"Saved: {os.path.join(args.out, '01_channels.json')}")
    print("Next: python3 channel_audit.py analyze --out " + args.out)
    return 0


# ---------------------------------------------------------------------------
# Step 2: analyse
# ---------------------------------------------------------------------------

def video_form(v: dict) -> str:
    """long, short or unknown. YouTube's API does not label Shorts, so this is a rule of thumb."""
    d = v.get("duration_seconds") or 0
    if d <= 0:
        return "unknown"
    if d <= SHORT_SECONDS:
        return "short"
    if d <= SHORT_TAGGED_SECONDS and v.get("hashtag_shorts"):
        return "short"
    return "long"


def published(v: dict) -> datetime | None:
    return ytapi.parse_time(v.get("published_at"))


def cadence(videos: list[dict], now: datetime) -> dict:
    dates = sorted(d for d in (published(v) for v in videos) if d)
    if not dates:
        return {"uploads_last_90_days": 0, "uploads_per_month_90d": 0.0, "uploads_per_month_window": None,
                "days_since_last_upload": None, "longest_gap_days": None, "window_days": None}
    last_90 = sum(1 for d in dates if (now - d).days < 90)
    span_days = max((dates[-1] - dates[0]).days, 1)
    gaps = [(b - a).days for a, b in zip(dates, dates[1:])]
    return {
        "uploads_last_90_days": last_90,
        "uploads_per_month_90d": round(last_90 / 3, 1),
        "uploads_per_month_window": round(len(dates) / max(span_days / 30.44, 1), 1) if len(dates) > 1 else None,
        "days_since_last_upload": (now - dates[-1]).days,
        "longest_gap_days": max(gaps) if gaps else None,
        "window_days": span_days,
    }


def title_text(v: dict) -> str:
    """The title with hashtags and episode numbers removed, so they do not count as words or numbers."""
    return LABEL_RE.sub(" ", v.get("title") or "")


def title_patterns(videos: list[dict]) -> list[dict]:
    """Share of titles using each pattern, and median views with and without it."""
    out = []
    for name, rx in TITLE_PATTERNS.items():
        with_p = [v for v in videos if rx.search(title_text(v))]
        without = [v for v in videos if not rx.search(title_text(v))]
        m_with = median(v.get("views") for v in with_p)
        m_without = median(v.get("views") for v in without)
        lift = None
        if len(with_p) >= MIN_FOR_PATTERN and len(without) >= MIN_FOR_PATTERN and m_with is not None and m_without:
            lift = round(m_with / m_without, 2)
        out.append({
            "pattern": name,
            "videos": len(with_p),
            "share": pct(len(with_p), len(videos)),
            "median_views_with": int(m_with) if m_with is not None else None,
            "median_views_without": int(m_without) if m_without is not None else None,
            "lift": lift,
        })
    return out


def top_title_words(videos: list[dict], limit: int = 12) -> list[dict]:
    """Words that appear most in the titles of the best-viewed quarter of videos."""
    ranked = sorted((v for v in videos if v.get("views") is not None), key=lambda v: -v["views"])
    top = ranked[: max(len(ranked) // 4, min(len(ranked), 5))]
    counts: Counter = Counter()
    for v in top:
        words = {w.lower().strip("'’-") for w in WORD_RE.findall(title_text(v))}
        counts.update(w for w in words if len(w) > 2 and w not in STOPWORDS)
    return [{"word": w, "titles": n} for w, n in counts.most_common(limit) if n >= 2]


def analyse_channel(ch: dict, now: datetime) -> dict:
    videos = [v for v in ch.get("videos", []) if not v.get("live")]
    for v in videos:
        v["form"] = video_form(v)
    mature = [v for v in videos if (v.get("age_days") or 0) >= MIN_AGE_DAYS and v.get("views") is not None]
    longs = [v for v in mature if v["form"] == "long"]
    shorts = [v for v in mature if v["form"] == "short"]
    med = {"long": median(v["views"] for v in longs), "short": median(v["views"] for v in shorts)}

    outliers = []
    for form, group in (("long", longs), ("short", shorts)):
        if len(group) < MIN_FOR_MEDIAN or not med[form]:
            continue
        for v in group:
            multiple = v["views"] / med[form]
            if multiple >= OUTLIER_MULTIPLE:
                outliers.append({
                    "title": v["title"], "url": v["url"], "form": form, "views": v["views"],
                    "times_channel_median": round(multiple, 1), "age_months": v.get("age_months"),
                    "duration": v.get("duration"),
                })
    outliers.sort(key=lambda o: -o["times_channel_median"])

    buckets = []
    for name, low, high in DURATION_BUCKETS:
        group = [v for v in longs if low <= (v.get("duration_seconds") or 0) < high]
        m = median(v["views"] for v in group)
        buckets.append({"length": name, "videos": len(group), "median_views": int(m) if m is not None else None})

    like_rates = [100 * v["likes"] / v["views"] for v in mature if v.get("likes") is not None and v["views"]]
    comment_rates = [100 * v["comments"] / v["views"] for v in mature if v.get("comments") is not None and v["views"]]

    days = Counter(WEEKDAYS[d.weekday()] for d in (published(v) for v in videos) if d)

    # Lifetime views favour older videos, so the newest are left out and the ratio is still only a rough sign.
    trend_pool = [v for v in (longs if len(longs) >= 10 else mature) if (v.get("age_days") or 0) >= TREND_MIN_AGE_DAYS]
    trend_pool = sorted(trend_pool, key=lambda v: v.get("published_at") or "", reverse=True)
    recent, earlier = trend_pool[:10], trend_pool[10:20]
    m_recent, m_earlier = median(v["views"] for v in recent), median(v["views"] for v in earlier)
    trend = round(m_recent / m_earlier, 2) if m_recent is not None and m_earlier and len(earlier) >= 5 else None

    # Shorts and long videos get views in different ways, so title patterns are read from one form only.
    pattern_pool, pattern_basis = (longs, "long videos") if len(longs) >= MIN_FOR_MEDIAN else (mature, "all videos")

    # Videos too new for the medians are also absent from outliers, top videos and title patterns. List them.
    too_new = []
    for v in videos:
        if (v.get("age_days") or 0) < MIN_AGE_DAYS and v.get("views") is not None:
            base = med.get(v["form"])
            too_new.append({
                "title": v["title"], "url": v["url"], "form": v["form"], "views": v["views"],
                "age_days": v.get("age_days"),
                "times_channel_median": round(v["views"] / base, 1) if base else None,
            })
    too_new.sort(key=lambda v: -v["views"])

    long_all = [v for v in videos if v["form"] == "long"]
    subs = ch.get("subscribers")
    top = sorted(mature, key=lambda v: -v["views"])[:10]

    return {
        "channel_id": ch.get("channel_id"),
        "title": ch.get("title"),
        "handle": ch.get("handle"),
        "url": ch.get("url"),
        "is_own": bool(ch.get("is_own")),
        "subscribers": subs,
        "subscribers_hidden": ch.get("subscribers_hidden", False),
        "total_videos": ch.get("total_videos"),
        "total_views": ch.get("total_views"),
        "created_at": ch.get("created_at"),
        "videos_analysed": len(videos),
        "videos_in_medians": len(mature),
        "long_videos": len(long_all),
        "short_videos": sum(1 for v in videos if v["form"] == "short"),
        "short_share": pct(sum(1 for v in videos if v["form"] == "short"), len(videos)),
        "cadence": cadence(videos, now),
        "median_views_long": int(med["long"]) if med["long"] is not None else None,
        "median_views_short": int(med["short"]) if med["short"] is not None else None,
        "median_long_views_per_subscriber": round(med["long"] / subs, 3) if med["long"] is not None and subs else None,
        "median_long_duration": ytapi.fmt_duration(median(v.get("duration_seconds") for v in long_all)) if long_all else None,
        "median_title_chars": int(median(len(v.get("title") or "") for v in videos)) if videos else None,
        "median_like_rate_pct": round(statistics.median(like_rates), 2) if like_rates else None,
        "median_comment_rate_pct": round(statistics.median(comment_rates), 3) if comment_rates else None,
        "chapters_share": pct(sum(1 for v in long_all if (v.get("chapters") or 0) >= 3), len(long_all)),
        "manual_captions_share": pct(sum(1 for v in videos if v.get("has_manual_captions")), len(videos)),
        "recent_vs_earlier_views": trend,
        "publish_days": [{"day": d, "videos": days[d]} for d in WEEKDAYS if days.get(d)],
        "length_buckets": buckets,
        "title_patterns": title_patterns(pattern_pool),
        "top_title_words": top_title_words(pattern_pool),
        "title_patterns_basis": pattern_basis,
        "title_patterns_videos": len(pattern_pool),
        "outliers": outliers,
        "too_new": too_new,
        "top_videos": [{
            "title": v["title"], "url": v["url"], "form": v["form"], "views": v["views"],
            "views_per_month": v.get("views_per_month"), "age_months": v.get("age_months"), "duration": v.get("duration"),
        } for v in top],
    }


def analyse(data: dict, now: datetime | None = None) -> dict:
    now = now or now_utc()
    channels = [analyse_channel(ch, now) for ch in data.get("channels", [])]
    return {
        "created": now.isoformat(),
        "rules": {
            "min_age_days_for_medians": MIN_AGE_DAYS,
            "short_form_seconds": SHORT_SECONDS,
            "outlier_multiple": OUTLIER_MULTIPLE,
            "note": "Short-form is a rule of thumb: the API does not label Shorts.",
        },
        "channels": channels,
    }


SUMMARY_COLUMNS = [
    "title", "is_own", "subscribers", "videos_analysed", "uploads_per_month_90d", "days_since_last_upload",
    "short_share", "median_views_long", "median_views_short", "median_long_views_per_subscriber",
    "median_long_duration", "median_title_chars", "chapters_share", "manual_captions_share",
    "outlier_count", "recent_vs_earlier_views", "url",
]
VIDEO_COLUMNS = [
    "channel", "title", "form", "published_at", "age_months", "duration", "views", "views_per_month",
    "likes", "comments", "chapters", "has_manual_captions", "tag_count", "url",
]


def summary_rows(analysis: dict) -> list[dict]:
    rows = []
    for c in analysis["channels"]:
        rows.append(dict(c, uploads_per_month_90d=c["cadence"]["uploads_per_month_90d"],
                         days_since_last_upload=c["cadence"]["days_since_last_upload"],
                         outlier_count=len(c["outliers"])))
    return rows


def num(value, suffix: str = "") -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        # Small ratios such as views per subscriber need a third decimal to be comparable.
        text = f"{value:,.3f}" if abs(value) < 1 else f"{value:,.2f}"
        return text.rstrip("0").rstrip(".") + suffix
    return f"{value:,}{suffix}"


def to_markdown(analysis: dict) -> str:
    rows = summary_rows(analysis)
    lines = [
        "# Channel audit: data summary",
        "",
        f"Medians leave out videos under {MIN_AGE_DAYS} days old. Short-form means {SHORT_SECONDS} seconds or less, "
        "or up to three minutes when tagged #shorts. The API does not label Shorts, so treat the split as approximate.",
        "",
        "## Side by side",
        "",
        "| Channel | Subscribers | Uploads/month (90d) | Days since last | Short-form share | Median views, long | "
        "Median views, short | Long views per subscriber | Chapters | Manual captions | Outliers |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        name = r["title"] + (" (you)" if r["is_own"] else "")
        lines.append(
            f"| {name} | {num(r['subscribers'])} | {num(r['uploads_per_month_90d'])} | {num(r['days_since_last_upload'])} | "
            f"{num(r['short_share'], '%')} | {num(r['median_views_long'])} | {num(r['median_views_short'])} | "
            f"{num(r['median_long_views_per_subscriber'])} | {num(r['chapters_share'], '%')} | "
            f"{num(r['manual_captions_share'], '%')} | {r['outlier_count']} |"
        )
    for c in analysis["channels"]:
        lines += ["", f"## {c['title']}" + (" (you)" if c["is_own"] else ""), ""]
        cad = c["cadence"]
        span = f", published over {cad['window_days']} days" if cad.get("window_days") else ""
        lines.append(f"- Videos analysed: {c['videos_analysed']} ({c['long_videos']} long, {c['short_videos']} short-form){span}")
        lines.append(f"- Uploads: {cad['uploads_last_90_days']} in the last 90 days. Longest gap: {num(cad['longest_gap_days'])} days")
        lines.append(f"- Median long video length: {c['median_long_duration'] or 'n/a'}. Median title length: {num(c['median_title_chars'])} characters")
        lines.append(f"- Median like rate: {num(c['median_like_rate_pct'], '%')}. Median comment rate: {num(c['median_comment_rate_pct'], '%')}")
        if c["recent_vs_earlier_views"] is not None:
            lines.append(f"- Latest 10 videos get {c['recent_vs_earlier_views']} times the median views of the 10 before them "
                         f"(videos under {TREND_MIN_AGE_DAYS} days old left out; older videos have had longer to collect views, "
                         "so a little under 1 is normal)")
        if c["publish_days"]:
            busiest = sorted(c["publish_days"], key=lambda d: -d["videos"])[:2]
            lines.append("- Most common publish days (UTC): " + ", ".join(f"{d['day']} ({d['videos']})" for d in busiest))
        if c["top_title_words"]:
            lines.append(f"- Words in the best-viewed titles ({c.get('title_patterns_basis', 'all videos')}): " + ", ".join(f"{w['word']} ({w['titles']})" for w in c["top_title_words"]))

        lines += ["", "Views by length (long videos):", "", "| Length | Videos | Median views |", "|---|---|---|"]
        for b in c["length_buckets"]:
            lines.append(f"| {b['length']} | {b['videos']} | {num(b['median_views'])} |")

        lines += ["", f"Title patterns ({c.get('title_patterns_basis', 'all videos')}, {c.get('title_patterns_videos', 0)} videos; "
                  "hashtags and episode numbers ignored):", "",
                  "| Pattern | Share of titles | Median views with | Without | Ratio |", "|---|---|---|---|---|"]
        for p in c["title_patterns"]:
            lines.append(f"| {p['pattern']} | {num(p['share'], '%')} | {num(p['median_views_with'])} | "
                         f"{num(p['median_views_without'])} | {num(p['lift'])} |")

        if c["outliers"]:
            lines += ["", f"Outliers ({OUTLIER_MULTIPLE:g} times the channel median or more):", "",
                      "| Title | Form | Views | Times median | Age (months) | Length |", "|---|---|---|---|---|---|"]
            for o in c["outliers"]:
                title = o["title"].replace("|", "\\|")
                lines.append(f"| [{title}]({o['url']}) | {o['form']} | {num(o['views'])} | {o['times_channel_median']} | "
                             f"{num(o['age_months'])} | {o['duration']} |")
        else:
            lines += ["", "No outliers found."]

        if c.get("too_new"):
            lines += ["", f"Too new to compare (under {MIN_AGE_DAYS} days old, so left out of medians, outliers, top videos "
                      "and title patterns):", "", "| Title | Form | Views so far | Days old | Times median already |", "|---|---|---|---|---|"]
            for v in c["too_new"]:
                title = v["title"].replace("|", "\\|")
                lines.append(f"| [{title}]({v['url']}) | {v['form']} | {num(v['views'])} | {num(v['age_days'])} | "
                             f"{num(v['times_channel_median'])} |")

        lines += ["", "Top videos by views:", "", "| Title | Form | Views | Views/month | Age (months) | Length |", "|---|---|---|---|---|---|"]
        for v in c["top_videos"]:
            title = v["title"].replace("|", "\\|")
            lines.append(f"| [{title}]({v['url']}) | {v['form']} | {num(v['views'])} | {num(v['views_per_month'])} | "
                         f"{num(v['age_months'])} | {v['duration']} |")
    return "\n".join(lines) + "\n"


def cmd_analyze(args) -> int:
    path = os.path.join(args.out, "01_channels.json")
    try:
        data = load_json(path)
    except (OSError, ValueError) as e:
        print(f"Cannot read {path}: {e}. Run the collect step first.", file=sys.stderr)
        return 2
    analysis = analyse(data)
    save_json(os.path.join(args.out, "02_analysis.json"), analysis)
    summary = to_markdown(analysis)
    with open(os.path.join(args.out, "03_summary.md"), "w", encoding="utf-8") as f:
        f.write(summary)
    save_csv(os.path.join(args.out, "channel-summary.csv"), summary_rows(analysis), SUMMARY_COLUMNS)
    video_rows = [dict(v, channel=ch.get("title"), form=video_form(v))
                  for ch in data.get("channels", []) for v in ch.get("videos", [])]
    save_csv(os.path.join(args.out, "videos.csv"), video_rows, VIDEO_COLUMNS)
    print(summary)
    print(f"Saved: 02_analysis.json, 03_summary.md, channel-summary.csv, videos.csv in {args.out}")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="YouTube competitor channel audit: collect and analyse.")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("collect", help="read each channel's latest uploads (about 3 quota units a channel)")
    s.add_argument("--channels", nargs="+", required=True, help="competitor channels: @handle, URL or channel ID")
    s.add_argument("--own", default="", help="your own channel, to compare against")
    s.add_argument("--max-videos", type=int, default=50, help="latest videos to read per channel (default 50)")
    s.add_argument("--budget", type=int, default=1000, help="stop before using more quota units than this")
    s.add_argument("--out", default="out", help="folder for this run's files (default out)")
    s.set_defaults(func=cmd_collect)

    s = sub.add_parser("analyze", help="analyse the collected data (no API calls)")
    s.add_argument("--out", default="out")
    s.set_defaults(func=cmd_analyze)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if getattr(args, "max_videos", 1) < 1:
        print("--max-videos must be at least 1.", file=sys.stderr)
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
