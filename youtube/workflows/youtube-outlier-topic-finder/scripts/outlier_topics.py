#!/usr/bin/env python3
"""YouTube outlier topic finder: topics that beat the usual result on several small channels.

Three steps, with one step for the agent between the second and the third.

  1. collect   Read each channel's latest uploads and their public numbers.
               About 3 quota units per channel for 50 videos. With --from, reuse
               a file from an earlier run and spend nothing.
                                        -> 01_channels.json
  2. score     Measure every video against its own channel's median and list the
               standouts. No API calls.
                                        -> 02_scores.json, 03_topics.template.json
     (agent)   Label each standout by the viewer problem it solves, or exclude it.
                                        -> 03_topics.json
  3. rank      Group the labels and count channels. No API calls.
                                        -> 04_ranked.json, topics.csv, standouts.csv

Usage:
    python3 outlier_topics.py collect --channels @one @two @three --out out
    python3 outlier_topics.py collect --from audit-out/01_channels.json --out out
    python3 outlier_topics.py score --out out
    python3 outlier_topics.py rank --out out

Standard library only. Python 3.8+. Needs YOUTUBE_API_KEY for collect --channels only.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import unicodedata
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ytapi  # noqa: E402

MAX_CHANNELS = 15           # channels read in one run; more makes the labelling step long and loose
MAX_VIDEOS = 50             # latest uploads read per channel; one page of the API
MIN_SUBSCRIBERS = 1_000     # below this a normal result is a handful of views, so multiples mean little
MAX_SUBSCRIBERS = 100_000   # above this a channel's size and reputation explain more of the views
MIN_AGE_DAYS = 14           # newer videos are still collecting most of their early views
MAX_AGE_DAYS = 90           # older videos say less about what viewers want now
MIN_VIDEOS = 10             # fewer qualifying videos than this gives an unreliable median
STANDOUT_MULTIPLE = 3.0     # views at this many times the channel's median make a standout (same as the channel audit)
MIN_CHANNELS_PER_TOPIC = 2  # a topic needs standouts on this many channels to be ranked
SHORT_SECONDS = 60          # at or under this is short-form (same rule as the channel audit)
SHORT_TAGGED_SECONDS = 180  # up to this counts as short-form only when tagged #shorts
STALE_DAYS = 14             # warn when the collected numbers are older than this


class InputError(Exception):
    """A problem with a file or an option that the user can fix."""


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


def read_input(path: str, hint: str):
    try:
        return load_json(path)
    except (OSError, ValueError) as e:
        raise InputError(f"Cannot read {path}: {e}. {hint}") from None


def load_channels(path: str, hint: str) -> dict:
    data = read_input(path, hint)
    channels = data.get("channels") if isinstance(data, dict) else None
    if not isinstance(channels, list) or not channels or not all(
            isinstance(c, dict) and isinstance(c.get("videos"), list) for c in channels):
        raise InputError(f"{path} is not a 01_channels.json file with at least one channel in it. {hint}")
    return data


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def num(value) -> str:
    if value is None:
        return "n/a"
    return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"


def cell(text) -> str:
    return " ".join(str(text or "").split()).replace("|", "\\|")


# ---------------------------------------------------------------------------
# Step 1: collect
# ---------------------------------------------------------------------------

def find_channel(yt: ytapi.YouTube, ref: str) -> tuple[dict | None, bool]:
    """(channel_row or None, True when it was matched by a search).

    A mistyped handle is reported as not found. The shared client would search for it instead,
    which uses one of the day's 100 searches and can bring back a different channel without anyone noticing.
    Plain names and old custom URLs have no direct lookup, so only those are searched.
    """
    kind, value = ytapi.parse_channel_ref(ref)
    lookup = {"id": "id", "handle": "forHandle", "user": "forUsername"}.get(kind)
    if lookup is None:
        return yt.resolve_channel(ref), True
    data = yt.get("channels", part="snippet,statistics,contentDetails", **{lookup: value})
    items = data.get("items") or []
    return (ytapi.channel_row(items[0]) if items else None), False


def collect(yt: ytapi.YouTube, refs: list[str], max_videos: int, now: datetime | None = None, log=print) -> dict:
    now = now or now_utc()
    channels, not_found, not_read, seen, stopped = [], [], [], set(), None
    for position, ref in enumerate(refs):
        try:
            ch, searched = find_channel(yt, ref)
            if ch is None:
                not_found.append(ref)
                log(f"  Not found: {ref}")
                continue
            if ch["channel_id"] in seen:
                log(f"  Already read: {ref}")
                continue
            videos = yt.videos(yt.channel_upload_ids(ch["uploads_playlist"], max_videos), now)
        except (ytapi.BudgetExceeded, ytapi.ApiError) as e:
            advice = e.advice() if isinstance(e, ytapi.ApiError) else ""
            stopped = f"{e} {advice}".strip()
            not_read = refs[position:]
            break
        seen.add(ch["channel_id"])
        videos.sort(key=lambda v: v.get("published_at") or "", reverse=True)
        channels.append(dict(ch, ref=ref, is_own=False, matched_by_search=searched, videos=videos))
        note = f" (matched \"{ref}\" by search: check it is the right channel, {ch['url']})" if searched else ""
        log(f"  {ch['title']}: {len(videos)} videos{note}")
    return {
        "created": now.isoformat(),
        "max_videos_per_channel": max_videos,
        "channels": channels,
        "not_found": not_found,
        "not_read": not_read,
        "stopped_early": stopped,
        "quota_units_used": yt.units,
        "searches_used": yt.searches,
    }


def cmd_collect(args) -> int:
    target = os.path.join(args.out, "01_channels.json")
    if args.from_path:
        data = load_channels(args.from_path, "Give the 01_channels.json from a channel audit run.")
        save_json(target, data)
        print(f"Reused {len(data['channels'])} channels collected on {str(data.get('created') or 'an unknown date')[:10]}. "
              "No quota used.")
    else:
        if args.max_videos < 1:
            raise InputError("--max-videos must be at least 1.")
        refs = list(args.channels)
        if len(refs) > MAX_CHANNELS:
            print(f"Using the first {MAX_CHANNELS} channels; ignoring: {', '.join(refs[MAX_CHANNELS:])}")
            refs = refs[:MAX_CHANNELS]
        try:
            yt = ytapi.YouTube(budget=args.budget)
        except ytapi.MissingKey as e:
            print(str(e), file=sys.stderr)
            return 2
        data = collect(yt, refs, args.max_videos)
        if data["stopped_early"]:
            print(f"Stopped early: {data['stopped_early']}", file=sys.stderr)
        if not data["channels"]:
            if data["stopped_early"]:
                return 1
            raise InputError("No channels were found. Check the handles or URLs.")
        save_json(target, data)
        print(yt.quota_line())
        if data["not_found"]:
            print("Not found, skipped: " + ", ".join(data["not_found"]))
        if data["not_read"]:
            print("Not read, because the run stopped: " + ", ".join(data["not_read"]))
    print(f"Saved: {target}")
    print("Next: python3 outlier_topics.py score --out " + args.out)
    return 0


# ---------------------------------------------------------------------------
# Step 2: score
# ---------------------------------------------------------------------------

def video_form(v: dict) -> str:
    """long, short or unknown. The API does not label Shorts, so this is a rule of thumb."""
    d = v.get("duration_seconds") or 0
    if d <= 0:
        return "unknown"
    if d <= SHORT_SECONDS:
        return "short"
    if d <= SHORT_TAGGED_SECONDS and v.get("hashtag_shorts"):
        return "short"
    return "long"


def age_in_days(v: dict, collected: datetime | None) -> float | None:
    """Age on the day the views were read, not today: reused files hold older view counts."""
    published = ytapi.parse_time(v.get("published_at"))
    if published and collected:
        return max((collected - published).total_seconds() / 86400, 0)
    return v.get("age_days")


def video_problem(v: dict, age: float | None, rules: dict) -> str | None:
    """Why a video does not qualify, or None when it does."""
    if v.get("live"):
        return "live or upcoming"
    if v.get("views") is None:
        return "no public view count"
    form = video_form(v)
    if form == "unknown":
        return "length unknown"
    if form != rules["form"]:
        return "short-form video" if form == "short" else "long video"
    if age is None:
        return "no publish date"
    if age < rules["min_age_days"]:
        return f"under {rules['min_age_days']} days old"
    if age > rules["max_age_days"]:
        return f"over {rules['max_age_days']} days old"
    return None


def channel_problem(ch: dict, qualifying: list[dict], rules: dict) -> str | None:
    """Why a channel is left out, or None when it is scored."""
    if ch.get("is_own"):
        return "the user's own channel"
    subs = ch.get("subscribers")
    if subs is None:
        if not rules["include_hidden"]:
            return "subscriber count is hidden"
    elif subs < rules["min_subscribers"]:
        return f"{subs:,} subscribers, under the {rules['min_subscribers']:,} minimum"
    elif subs > rules["max_subscribers"]:
        return f"{subs:,} subscribers, over the {rules['max_subscribers']:,} maximum"
    if len(qualifying) < rules["min_videos"]:
        return f"{len(qualifying)} qualifying videos, under the {rules['min_videos']} minimum"
    if not statistics.median(v["views"] for v in qualifying):
        return "usual views are zero, so no multiple can be worked out"
    return None


def make_rules(**changes) -> dict:
    rules = {
        "form": "long",
        "min_subscribers": MIN_SUBSCRIBERS,
        "max_subscribers": MAX_SUBSCRIBERS,
        "include_hidden": False,
        "min_age_days": MIN_AGE_DAYS,
        "max_age_days": MAX_AGE_DAYS,
        "min_videos": MIN_VIDEOS,
        "standout_multiple": STANDOUT_MULTIPLE,
    }
    rules.update(changes)
    return rules


def score(data: dict, rules: dict, now: datetime | None = None) -> dict:
    now = now or now_utc()
    collected = ytapi.parse_time(data.get("created"))
    channels, channels_out, videos_out = [], [], []
    for ch in data["channels"]:
        qualifying, failed, ages = [], [], []
        for v in ch["videos"]:
            age = age_in_days(v, collected)
            if age is not None:
                ages.append(age)
            problem = video_problem(v, age, rules)
            row = {
                "video_id": v.get("video_id"), "url": v.get("url"), "title": v.get("title") or "",
                "channel": ch.get("title"), "channel_id": ch.get("channel_id"),
                "published_at": v.get("published_at"), "age_days": round(age, 1) if age is not None else None,
                "duration": v.get("duration"), "views": v.get("views"),
                "description_start": v.get("description_start") or "",
            }
            if problem:
                failed.append(dict(row, reason=problem))
            else:
                qualifying.append(row)

        subs = ch.get("subscribers")
        entry = {
            "channel_id": ch.get("channel_id"), "channel": ch.get("title"), "url": ch.get("url"),
            "subscribers": subs, "videos_read": len(ch["videos"]), "qualifying_videos": len(qualifying),
            # True when the channel has older uploads that were not read, inside the age window.
            "window_cut_short": bool(ages) and max(ages) < rules["max_age_days"]
            and (ch.get("total_videos") or 0) > len(ch["videos"]),
        }
        videos_out.extend(failed)
        problem = channel_problem(ch, qualifying, rules)
        if problem:
            channels_out.append(dict(entry, reason=problem))
            videos_out.extend(dict(v, reason=f"channel left out: {problem}") for v in qualifying)
            continue

        usual = statistics.median(v["views"] for v in qualifying)
        for v in qualifying:
            multiple = v["views"] / usual
            v["multiple"] = round(multiple, 2)
            v["views_per_subscriber"] = round(v["views"] / subs, 3) if subs else None
            v["standout"] = multiple >= rules["standout_multiple"]
        qualifying.sort(key=lambda v: -v["multiple"])
        standouts = sum(1 for v in qualifying if v["standout"])
        channels.append(dict(
            entry, usual_views=usual, usual_views_per_subscriber=round(usual / subs, 3) if subs else None,
            standouts=standouts, standout_share=round(100 * standouts / len(qualifying), 1), videos=qualifying,
        ))
    return {
        "created": now.isoformat(),
        "collected": data.get("created"),
        "rules": rules,
        "channels": channels,
        "channels_left_out": channels_out,
        "videos_left_out": videos_out,
        "not_found": data.get("not_found") or [],
        "not_read": data.get("not_read") or [],
    }


def standouts_of(scores: dict) -> list[dict]:
    rows = [v for c in scores["channels"] for v in c["videos"] if v["standout"]]
    return sorted(rows, key=lambda v: -v["multiple"])


def topic_template(scores: dict) -> list[dict]:
    keep = ("video_id", "url", "channel", "title", "description_start", "published_at", "views", "multiple")
    return [dict({k: v[k] for k in keep}, topic="", exclude="") for v in standouts_of(scores)]


def scores_table(scores: dict) -> str:
    lines = ["| Channel | Subscribers | Qualifying videos | Usual views | Standouts | Share standing out |",
             "|---|---|---|---|---|---|"]
    for c in scores["channels"]:
        lines.append(f"| {cell(c['channel'])} | {num(c['subscribers'])} | {c['qualifying_videos']} | "
                     f"{num(c['usual_views'])} | {c['standouts']} | {num(c['standout_share'])}% |")
    return "\n".join(lines)


def check_rules(args) -> None:
    if args.min_subs < 0 or args.min_subs > args.max_subs:
        raise InputError("--min-subs must be 0 or more and no higher than --max-subs.")
    if args.min_age < 0 or args.min_age > args.max_age:
        raise InputError("--min-age must be 0 or more and no higher than --max-age.")
    if args.min_videos < 1:
        raise InputError("--min-videos must be at least 1.")
    if not args.multiple > 1:
        raise InputError("--multiple must be above 1, since 1 is the channel's usual result.")


def cmd_score(args) -> int:
    check_rules(args)
    data = load_channels(os.path.join(args.out, "01_channels.json"), "Run the collect step first.")
    rules = make_rules(
        form=args.form, min_subscribers=args.min_subs, max_subscribers=args.max_subs,
        include_hidden=args.include_hidden, min_age_days=args.min_age, max_age_days=args.max_age,
        min_videos=args.min_videos, standout_multiple=args.multiple)
    now = now_utc()
    scores = score(data, rules, now)
    template = topic_template(scores)
    save_json(os.path.join(args.out, "02_scores.json"), scores)
    save_json(os.path.join(args.out, "03_topics.template.json"), template)

    print(f"{len(scores['channels'])} channels scored, {len(scores['channels_left_out'])} left out. "
          f"{len(template)} standouts at {rules['standout_multiple']:g} times the channel's usual views or more.\n")
    if scores["channels"]:
        print(scores_table(scores))
    if scores["channels_left_out"]:
        print("\nLeft out:")
        for c in scores["channels_left_out"]:
            print(f"- {c['channel']}: {c['reason']}")
    reasons = Counter(v["reason"] for v in scores["videos_left_out"] if not v["reason"].startswith("channel left out"))
    if reasons:
        print("\nVideos left out: " + ", ".join(f"{n} {r}" for r, n in reasons.most_common()))
    cut = [c["channel"] for c in scores["channels"] + scores["channels_left_out"] if c["window_cut_short"]]
    if cut:
        print(f"\nNot every upload from the last {rules['max_age_days']} days was read for: {', '.join(cut)}. "
              "Collect again with a higher --max-videos to cover the window.")
    collected = ytapi.parse_time(data.get("created"))
    if collected and (now - collected).days > STALE_DAYS:
        print(f"\nThese numbers were collected {(now - collected).days} days ago. Ages are counted from that day.")
    if len(scores["channels"]) < MIN_CHANNELS_PER_TOPIC:
        print(f"\nFewer than {MIN_CHANNELS_PER_TOPIC} channels were scored, so no topic can be ranked. Add channels.")
    print(f"\nSaved: 02_scores.json, 03_topics.template.json in {args.out}")
    print('Next: copy 03_topics.template.json to 03_topics.json and fill "topic" or "exclude" in every row.')
    print("Then: python3 outlier_topics.py rank --out " + args.out)
    return 0


# ---------------------------------------------------------------------------
# Step 3: rank
# ---------------------------------------------------------------------------

def normalise_label(text: str) -> str:
    """Fold case, spaces and punctuation, so "Noisy fridge!" and "noisy  fridge" are one topic.

    Works on character categories rather than \\w, which would break vowel signs in Bangla, Hindi and
    other scripts.
    """
    out = []
    for c in unicodedata.normalize("NFKC", text).casefold():
        if c in "'’" or unicodedata.category(c) == "Cf":
            continue        # don't and dont match; invisible joiners do not split a word
        out.append(c if unicodedata.category(c)[0] in "LMN" else " ")
    return " ".join("".join(out).split())


def check_topics(rows, standouts: dict[str, dict]) -> list[str]:
    """Every problem in 03_topics.json, in plain words."""
    if not isinstance(rows, list):
        return ["the file must hold a list of rows, as the template does"]
    problems, seen = [], set()
    for n, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            problems.append(f"row {n}: not an object")
            continue
        vid = row.get("video_id")
        name = f"row {n} ({vid})"
        if not isinstance(vid, str) or vid not in standouts:
            problems.append(f"{name}: not a standout in 02_scores.json")
            continue
        if vid in seen:
            problems.append(f"{name}: the same video appears twice")
        seen.add(vid)
        topic, exclude = row.get("topic") or "", row.get("exclude") or ""
        if not isinstance(topic, str) or not isinstance(exclude, str):
            problems.append(f"{name}: topic and exclude must be text")
        elif topic.strip() and exclude.strip():
            problems.append(f"{name}: has both a topic and an exclude reason; keep one")
        elif not exclude.strip() and not normalise_label(topic):
            problems.append(f"{name}: needs a topic or an exclude reason: {standouts[vid]['title']}")
    problems += [f"{vid}: standout missing from the file: {v['title']}" for vid, v in standouts.items() if vid not in seen]
    return problems


def group_topic(videos: list[dict]) -> dict:
    """One topic. Each channel gives one figure, so a channel with several hits does not outweigh the rest."""
    by_channel: dict[str, list[dict]] = {}
    for v in videos:
        by_channel.setdefault(v["channel_id"], []).append(v)
    labels = Counter(v["topic"] for v in videos)
    channels = [{
        "channel_id": cid, "channel": vs[0]["channel"], "standouts": len(vs),
        "median_multiple": round(statistics.median(v["multiple"] for v in vs), 2),
    } for cid, vs in by_channel.items()]
    channels.sort(key=lambda c: -c["median_multiple"])
    dates = sorted(v["published_at"] for v in videos if v.get("published_at"))
    return {
        "topic": labels.most_common(1)[0][0],
        "label_spellings": sorted(labels),
        "channel_count": len(channels),
        "median_multiple": round(statistics.median(c["median_multiple"] for c in channels), 2),
        "standout_videos": len(videos),
        "first_published": dates[0][:10] if dates else None,
        "last_published": dates[-1][:10] if dates else None,
        "channels": channels,
        "videos": sorted(videos, key=lambda v: -v["multiple"]),
    }


def rank(scores: dict, rows: list[dict], now: datetime | None = None) -> dict:
    """Group checked rows by topic. Numbers come from the scores, never from the agent's file."""
    now = now or now_utc()
    standouts = {v["video_id"]: v for v in standouts_of(scores)}
    groups: dict[str, list[dict]] = {}
    excluded = []
    for row in rows:
        video = standouts[row["video_id"]]
        reason = (row.get("exclude") or "").strip()
        if reason:
            excluded.append(dict(video, exclude=reason))
        else:
            topic = " ".join(row["topic"].split())
            groups.setdefault(normalise_label(topic), []).append(dict(video, topic=topic))
    topics = [group_topic(videos) for videos in groups.values()]
    topics.sort(key=lambda t: (-t["channel_count"], -t["median_multiple"], -t["standout_videos"], t["topic"].casefold()))
    ranked = [t for t in topics if t["channel_count"] >= MIN_CHANNELS_PER_TOPIC]
    return {
        "created": now.isoformat(),
        "collected": scores.get("collected"),
        "rules": dict(scores["rules"], min_channels_per_topic=MIN_CHANNELS_PER_TOPIC),
        "channels_scored": len(scores["channels"]),
        "ranked": [dict({"rank": n}, **t) for n, t in enumerate(ranked, 1)],
        "watch_list": [t for t in topics if t["channel_count"] < MIN_CHANNELS_PER_TOPIC],
        "excluded": excluded,
    }


TOPIC_COLUMNS = ["rank", "status", "topic", "channel_count", "median_multiple", "standout_videos",
                 "first_published", "last_published", "channel_names", "video_urls"]
STANDOUT_COLUMNS = ["status", "topic", "exclude", "channel", "title", "views", "multiple", "views_per_subscriber",
                    "published_at", "age_days", "duration", "url"]


def csv_rows(result: dict) -> tuple[list[dict], list[dict]]:
    topics, videos = [], []
    for status, group in (("ranked", result["ranked"]), ("watch list", result["watch_list"])):
        for t in group:
            topics.append(dict(t, status=status, channel_names="; ".join(str(c["channel"]) for c in t["channels"]),
                               video_urls=" ".join(str(v["url"]) for v in t["videos"])))
            videos += [dict(v, status=status, topic=t["topic"]) for v in t["videos"]]
    videos += [dict(v, status="excluded") for v in result["excluded"]]
    return topics, videos


def topics_table(topics: list[dict]) -> str:
    lines = ["| Rank | Topic | Channels | Median multiple | Standout videos | Published | On |", "|---|---|---|---|---|---|---|"]
    for t in topics:
        lines.append(f"| {t.get('rank', '-')} | {cell(t['topic'])} | {t['channel_count']} | {num(t['median_multiple'])} | "
                     f"{t['standout_videos']} | {t['first_published'] or 'n/a'} to {t['last_published'] or 'n/a'} | "
                     f"{cell(', '.join(str(c['channel']) for c in t['channels']))} |")
    return "\n".join(lines)


def cmd_rank(args) -> int:
    scores_path = os.path.join(args.out, "02_scores.json")
    topics_path = os.path.join(args.out, "03_topics.json")
    scores = read_input(scores_path, "Run the score step first.")
    if not isinstance(scores, dict) or not isinstance(scores.get("channels"), list) or "rules" not in scores:
        raise InputError(f"{scores_path} is not a file from the score step. Run score again.")
    rows = read_input(topics_path, "Copy 03_topics.template.json to 03_topics.json and fill it first.")
    problems = check_topics(rows, {v["video_id"]: v for v in standouts_of(scores)})
    if problems:
        print(f"{topics_path} has {len(problems)} problem(s). Nothing was ranked:", file=sys.stderr)
        for p in problems:
            print(f"- {p}", file=sys.stderr)
        return 2

    result = rank(scores, rows)
    topic_rows, video_rows = csv_rows(result)
    save_json(os.path.join(args.out, "04_ranked.json"), result)
    save_csv(os.path.join(args.out, "topics.csv"), topic_rows, TOPIC_COLUMNS)
    save_csv(os.path.join(args.out, "standouts.csv"), video_rows, STANDOUT_COLUMNS)

    print(f"Ranked topics (standouts on {MIN_CHANNELS_PER_TOPIC} or more of {result['channels_scored']} channels):\n")
    print(topics_table(result["ranked"]) if result["ranked"] else "None. No topic stood out on more than one channel.")
    print("\nWatch list (one channel only, not yet evidence):\n")
    print(topics_table(result["watch_list"]) if result["watch_list"] else "None.")
    print(f"\nExcluded standouts: {len(result['excluded'])}")
    print(f"Saved: 04_ranked.json, topics.csv, standouts.csv in {args.out}")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Find topics that beat the usual result on several small YouTube channels.")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("collect", help="read each channel's latest uploads (about 3 quota units a channel)")
    source = s.add_mutually_exclusive_group(required=True)
    source.add_argument("--channels", nargs="+", help="channels to read: @handle, URL or channel ID")
    source.add_argument("--from", dest="from_path", metavar="PATH",
                        help="reuse a 01_channels.json from an earlier channel audit run (no quota)")
    s.add_argument("--max-videos", type=int, default=MAX_VIDEOS,
                   help=f"latest videos to read per channel (default {MAX_VIDEOS})")
    s.add_argument("--budget", type=int, default=1000, help="stop before using more quota units than this")
    s.add_argument("--out", default="out", help="folder for this run's files (default out)")
    s.set_defaults(func=cmd_collect)

    s = sub.add_parser("score", help="measure each video against its own channel (no API calls)")
    s.add_argument("--min-subs", type=int, default=MIN_SUBSCRIBERS)
    s.add_argument("--max-subs", type=int, default=MAX_SUBSCRIBERS)
    s.add_argument("--include-hidden", action="store_true", help="keep channels that hide their subscriber count")
    s.add_argument("--min-age", type=int, default=MIN_AGE_DAYS, help="youngest video, in days")
    s.add_argument("--max-age", type=int, default=MAX_AGE_DAYS, help="oldest video, in days")
    s.add_argument("--min-videos", type=int, default=MIN_VIDEOS, help="qualifying videos a channel needs")
    s.add_argument("--multiple", type=float, default=STANDOUT_MULTIPLE, help="times the usual views for a standout")
    s.add_argument("--form", choices=("long", "short"), default="long")
    s.add_argument("--out", default="out")
    s.set_defaults(func=cmd_score)

    s = sub.add_parser("rank", help="group the labelled standouts into topics (no API calls)")
    s.add_argument("--out", default="out")
    s.set_defaults(func=cmd_rank)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except InputError as e:
        print(str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
