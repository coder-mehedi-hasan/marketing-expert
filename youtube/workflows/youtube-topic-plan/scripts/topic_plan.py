#!/usr/bin/env python3
"""YouTube topic plan: collect searches, read the results, score the openings.

Four steps. The two marked (agent) are judgment calls made between scripts.

  1. suggest    Collect what YouTube suggests as people type each seed topic.
                No API key needed.            -> 01_suggestions.json / .csv
     (agent)    Keep the searches that fit what the business sells.
                                               -> 02_selected.json
  2. search     Read YouTube's top results for each kept search.
                One search each, of 100 a day. -> 03_results.json,
                                                 04_judgments.template.json
     (agent)    Mark each top-10 video on topic or not, and its format.
                                               -> 04_judgments.json
  3. score      Measure demand and openings, merge duplicate searches, rank.
                No API calls.                 -> 05_scores.json,
                                                 search-sheet.csv, videos-sheet.csv
  4. comments   Optional. Top comments under the leading videos of the best
                topics, for writing briefs.   -> 06_comments.json

Usage:
    python3 topic_plan.py suggest --seeds "podcast editing" "screen recording" --out out
    python3 topic_plan.py search  --out out --country US --lang en --own-channel @yourbrand
    python3 topic_plan.py score   --out out
    python3 topic_plan.py comments --out out --top 10

Standard library only. Python 3.8+. Needs YOUTUBE_API_KEY for search and comments.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ytapi  # noqa: E402

SUGGEST_URL = "https://suggestqueries.google.com/complete/search"
MAX_SEEDS = 3
PREFIXES = ["how to", "best", "why", "what is"]
SUFFIXES = ["for", "vs", "without", "tutorial", "tips", "mistakes"]
LETTERS = "abcdefghijklmnopqrstuvwxyz"

RESULTS_PER_SEARCH = 20      # one API page; top 10 are judged, top 20 find your own rank
TOP_N = 10
STALE_MONTHS = 24            # an on-topic video older than this holds an "open" place
SMALL_CHANNEL_SUBS = 10_000  # a channel under this size ranking shows the search is winnable
MERGE_OVERLAP = 5            # searches sharing this many top-10 videos are one topic
SHORT_SECONDS = 60
LOW_DEMAND_SHARE = 0.10      # on-topic views under this share of the run's median earn a "low demand" flag
LOW_DEMAND_MIN_TOPICS = 4    # with fewer topics than this there is no median worth comparing against

# Score weights. They sum to 1. Change them here if your priorities differ.
W_DEMAND, W_OPEN, W_SMALL, W_FIT = 0.45, 0.30, 0.10, 0.15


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
# Step 1: suggestions
# ---------------------------------------------------------------------------

def http_get_text(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; marketing-expert-workflows/1.0)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        charset = resp.headers.get_content_charset() or "utf-8"
        return resp.read().decode(charset, "replace")


def fetch_suggestions(query: str, lang: str, country: str, fetch=http_get_text) -> list[str]:
    """What YouTube's search box suggests for a typed query."""
    params = urllib.parse.urlencode({"client": "firefox", "ds": "yt", "hl": lang, "gl": country, "q": query})
    data = json.loads(fetch(f"{SUGGEST_URL}?{params}"))
    if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
        return [s for s in data[1] if isinstance(s, str) and s.strip()]
    return []


def build_probes(seed: str, depth: str) -> list[str]:
    probes = [seed]
    probes += [f"{p} {seed}" for p in PREFIXES]
    probes += [f"{seed} {s}" for s in SUFFIXES]
    if depth == "full":
        probes += [f"{seed} {c}" for c in LETTERS]
    return probes


def collect_suggestions(seeds: list[str], lang: str, country: str, depth: str = "full",
                        fetch=http_get_text, pause: float = 0.25, log=print) -> dict:
    seeds = [s.strip() for s in seeds if s.strip()]
    if len(seeds) > MAX_SEEDS:
        log(f"Using the first {MAX_SEEDS} seed topics; ignoring: {', '.join(seeds[MAX_SEEDS:])}")
        seeds = seeds[:MAX_SEEDS]
    seen: dict[str, dict] = {}
    failures = 0
    probes_run = 0
    for seed in seeds:
        seen.setdefault(seed.lower(), {"query": seed, "seed": seed, "probe": "(seed)"})
        for probe in build_probes(seed, depth):
            probes_run += 1
            try:
                found = fetch_suggestions(probe, lang, country, fetch)
            except (urllib.error.URLError, ValueError, OSError):
                failures += 1
                continue
            for s in found:
                key = " ".join(s.lower().split())
                if key not in seen:
                    seen[key] = {"query": " ".join(s.split()), "seed": seed, "probe": probe}
            if pause:
                time.sleep(pause)
    if probes_run and failures == probes_run:
        raise RuntimeError("Every suggestion request failed. Check the network connection and try again.")
    return {
        "created": now_utc().isoformat(),
        "language": lang,
        "country": country,
        "depth": depth,
        "seeds": seeds,
        "requests": probes_run,
        "failed_requests": failures,
        "suggestions": list(seen.values()),
    }


def cmd_suggest(args) -> int:
    try:
        data = collect_suggestions(args.seeds, args.lang, args.country, args.depth)
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 1
    save_json(os.path.join(args.out, "01_suggestions.json"), data)
    save_csv(os.path.join(args.out, "01_suggestions.csv"), data["suggestions"], ["query", "seed", "probe"])
    print(f"Collected {len(data['suggestions'])} searches from {data['requests']} requests "
          f"({data['failed_requests']} failed).")
    print(f"Saved: {os.path.join(args.out, '01_suggestions.json')} and .csv")
    print("Next: keep the searches that fit what the business sells and save them as 02_selected.json:")
    print('  [{"query": "...", "seed": "...", "fit": 3, "reason": "..."}]   fit: 3 strong, 2 fair, 1 weak')
    return 0


# ---------------------------------------------------------------------------
# Step 2: search results
# ---------------------------------------------------------------------------

def load_selected(path: str) -> list[dict]:
    raw = load_json(path)
    if isinstance(raw, dict):
        raw = raw.get("selected") or raw.get("queries") or []
    out, seen = [], set()
    for item in raw:
        if isinstance(item, str):
            item = {"query": item}
        q = " ".join(str(item.get("query", "")).split())
        if not q or q.lower() in seen:
            continue
        seen.add(q.lower())
        try:
            fit = int(item.get("fit", 2))
        except (TypeError, ValueError):
            fit = 2
        out.append({"query": q, "seed": item.get("seed", ""), "fit": min(max(fit, 1), 3),
                    "reason": item.get("reason", "")})
    return out


def run_searches(yt: ytapi.YouTube, selected: list[dict], region: str | None, language: str | None,
                 own_channel_ref: str | None = None, now: datetime | None = None, log=print) -> dict:
    now = now or now_utc()
    own = None
    if own_channel_ref:
        own = yt.resolve_channel(own_channel_ref)
        if own is None:
            log(f"Could not find the channel '{own_channel_ref}'. Continuing without your own rank.")
        else:
            log(f"Your channel: {own['title']} ({own['channel_id']})")

    ranked: list[tuple[dict, list[str]]] = []
    stopped = None
    for i, item in enumerate(selected, 1):
        try:
            ids = yt.search_video_ids(item["query"], RESULTS_PER_SEARCH, region, language)
        except ytapi.BudgetExceeded as e:
            stopped = str(e)
            break
        except ytapi.ApiError as e:
            if e.reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
                stopped = f"{e} {e.advice()}"
                break
            raise
        ranked.append((item, ids))
        log(f"  [{i}/{len(selected)}] {item['query']}: {len(ids)} results")

    all_ids = [v for _, ids in ranked for v in ids]
    try:
        rows = {r["video_id"]: r for r in yt.videos(all_ids, now)}
        channels = yt.channels([r["channel_id"] for r in rows.values()])
    except (ytapi.BudgetExceeded, ytapi.ApiError) as e:
        # Without video details the run is not usable. Surface it clearly.
        raise RuntimeError(f"Searches ran but video details could not be read: {e}") from None

    queries = []
    for item, ids in ranked:
        results, own_rank, own_video = [], None, None
        for rank, vid in enumerate(ids, 1):
            r = rows.get(vid)
            if not r:
                continue
            ch = channels.get(r["channel_id"], {})
            is_own = bool(own and r["channel_id"] == own["channel_id"])
            row = dict(r, rank=rank, channel_subscribers=ch.get("subscribers"), is_own=is_own)
            results.append(row)
            if is_own and own_rank is None:
                own_rank = rank
                own_video = {"video_id": vid, "title": r["title"], "age_months": r["age_months"], "url": r["url"]}
        queries.append(dict(item, results=results, own_rank=own_rank, own_video=own_video))

    return {
        "created": now.isoformat(),
        "region": region,
        "language": language,
        "own_channel": own,
        "searches_requested": len(selected),
        "searches_done": len(queries),
        "stopped_early": stopped,
        "quota_units_used": yt.units,
        "searches_used": yt.searches,
        "queries": queries,
    }


def judgment_template(results: dict) -> list[dict]:
    rows = []
    for q in results["queries"]:
        for r in q["results"][:TOP_N]:
            rows.append({
                "query": q["query"], "rank": r["rank"], "video_id": r["video_id"], "title": r["title"],
                "channel": r["channel_title"], "duration": r["duration"],
                "description_start": (r.get("description_start") or "")[:160],
                "on_topic": None, "format": "",
            })
    return rows


def cmd_search(args) -> int:
    selected_path = args.selected or os.path.join(args.out, "02_selected.json")
    try:
        selected = load_selected(selected_path)
    except (OSError, ValueError) as e:
        print(f"Cannot read {selected_path}: {e}", file=sys.stderr)
        return 2
    if not selected:
        print(f"{selected_path} holds no searches.", file=sys.stderr)
        return 2
    if len(selected) > args.max_searches:
        selected.sort(key=lambda s: -s["fit"])
        print(f"{len(selected)} searches selected; running the {args.max_searches} with the best fit. "
              f"Raise --max-searches to run more (YouTube allows {ytapi.DAILY_SEARCHES} searches a day).")
        selected = selected[:args.max_searches]

    try:
        yt = ytapi.YouTube(budget=args.budget)
    except ytapi.MissingKey as e:
        print(str(e), file=sys.stderr)
        return 2
    # Searches are counted apart. Video and channel details cost 1 unit per 50 items each.
    estimate = 2 * -(-len(selected) * RESULTS_PER_SEARCH // ytapi.PAGE_SIZE) + 1
    print(f"Running {len(selected)} search(es) of the {ytapi.DAILY_SEARCHES} YouTube allows a day, plus about "
          f"{estimate:,} of the {ytapi.DAILY_QUOTA:,} daily quota units for video and channel details.")
    try:
        results = run_searches(yt, selected, args.country or None, args.lang or None, args.own_channel)
    except ytapi.ApiError as e:
        print(f"YouTube API error: {e}\n{e.advice()}", file=sys.stderr)
        return 1
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 1

    save_json(os.path.join(args.out, "03_results.json"), results)
    save_json(os.path.join(args.out, "04_judgments.template.json"), judgment_template(results))
    print(yt.quota_line())
    if results["stopped_early"]:
        print(f"Stopped early after {results['searches_done']} searches: {results['stopped_early']}")
    print(f"Saved: {os.path.join(args.out, '03_results.json')}")
    print("Next: copy 04_judgments.template.json to 04_judgments.json and fill, for each video,")
    print('  "on_topic": true or false, and "format": tutorial / list / comparison / review / explainer /')
    print("  case study / vlog / podcast / short / other. Then run: topic_plan.py score")
    return 0


# ---------------------------------------------------------------------------
# Step 3: scoring
# ---------------------------------------------------------------------------

def load_judgments(path: str | None) -> dict[tuple[str, str], dict]:
    if not path or not os.path.exists(path):
        return {}
    out = {}
    for j in load_json(path):
        if j.get("on_topic") is None:
            continue
        out[(j.get("query", ""), j.get("video_id", ""))] = {
            "on_topic": bool(j.get("on_topic")),
            "format": (j.get("format") or "").strip().lower(),
        }
    return out


def length_band(seconds: float) -> str:
    low = max(int(round(seconds * 0.75 / 60)), 1)
    high = max(int(round(seconds * 1.25 / 60)), low + 1)
    return f"{low} to {high} minutes"


def query_metrics(entry: dict, judged: dict) -> dict:
    top = entry["results"][:TOP_N]
    rows, unjudged = [], 0
    for r in top:
        j = judged.get((entry["query"], r["video_id"]))
        if j is None:
            unjudged += 1
        rows.append(dict(r, on_topic=True if j is None else j["on_topic"], format=(j or {}).get("format", "")))

    on = [r for r in rows if r["on_topic"]]
    off_topic = len(rows) - len(on)
    stale = [r for r in on if (r.get("age_months") or 0) > STALE_MONTHS]
    empty = TOP_N - len(rows)
    small = [r for r in on if r.get("channel_subscribers") is not None and r["channel_subscribers"] < SMALL_CHANNEL_SUBS]
    demand = sum(r.get("views_per_month") or 0 for r in on)

    formats = Counter(r["format"] for r in on if r["format"])
    long_durations = [r["duration_seconds"] for r in on if (r.get("duration_seconds") or 0) > SHORT_SECONDS]
    shorts = [r for r in rows if 0 < (r.get("duration_seconds") or 0) <= SHORT_SECONDS]
    leader = max(on, key=lambda r: r.get("views_per_month") or 0) if on else None

    own_rank = entry.get("own_rank")
    own_video = entry.get("own_video")
    if own_rank is None:
        move = "new video"
    elif own_rank <= 3:
        move = "keep: you already rank in the top 3"
    elif own_video and (own_video.get("age_months") or 0) > STALE_MONTHS:
        move = "remake: your video ranks but is over two years old"
    else:
        move = "update: improve the title, thumbnail and chapters of your ranking video"

    return {
        "query": entry["query"],
        "seed": entry.get("seed", ""),
        "fit": entry.get("fit", 2),
        "reason": entry.get("reason", ""),
        "results_read": len(rows),
        "unjudged": unjudged,
        "on_topic": len(on),
        "off_topic": off_topic,
        "stale": len(stale),
        "open_places": min(off_topic + len(stale) + empty, TOP_N),
        "small_channel_places": len(small),
        "on_topic_views_per_month": demand,
        "median_views_per_month": int(statistics.median([r.get("views_per_month") or 0 for r in on])) if on else 0,
        "lead_format": formats.most_common(1)[0][0] if formats else "",
        "median_duration": ytapi.fmt_duration(statistics.median(long_durations)) if long_durations else "",
        "suggested_length": length_band(statistics.median(long_durations)) if long_durations else "",
        "short_form_in_top_10": len(shorts),
        "newest_on_topic_months": min((r.get("age_months") for r in on if r.get("age_months") is not None), default=None),
        "leader_title": leader["title"] if leader else "",
        "leader_channel": leader["channel_title"] if leader else "",
        "leader_views_per_month": leader.get("views_per_month") if leader else None,
        "leader_url": leader["url"] if leader else "",
        "own_rank": own_rank,
        "own_video_url": own_video["url"] if own_video else "",
        "move": move,
        "top_ids": [r["video_id"] for r in rows],
        "videos": rows,
    }


def group_queries(metrics: list[dict], overlap: int = MERGE_OVERLAP) -> list[list[int]]:
    """Union searches whose top-10 lists share `overlap` or more videos."""
    parent = list(range(len(metrics)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    sets = [set(m["top_ids"]) for m in metrics]
    for i in range(len(metrics)):
        for j in range(i + 1, len(metrics)):
            if len(sets[i] & sets[j]) >= overlap:
                parent[find(j)] = find(i)
    groups: dict[int, list[int]] = {}
    for i in range(len(metrics)):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def flag_low_demand(topics: list[dict]) -> None:
    """Mark topics whose on-topic videos get far fewer views than the rest of this run.

    A search where little on-topic video gets watched often shows many open places.
    That is an empty room, not an opening, so the flag tells the reader to look twice.
    """
    demands = [t["on_topic_views_per_month"] for t in topics]
    middle = statistics.median(demands) if demands else 0
    for t in topics:
        t["low_demand"] = bool(len(topics) >= LOW_DEMAND_MIN_TOPICS and middle > 0
                               and t["on_topic_views_per_month"] < middle * LOW_DEMAND_SHARE)


def score_results(results: dict, judged: dict) -> dict:
    metrics = [query_metrics(q, judged) for q in results.get("queries", [])]
    topics = []
    for members in group_queries(metrics):
        members.sort(key=lambda i: (-metrics[i]["on_topic_views_per_month"], -metrics[i]["fit"]))
        primary = dict(metrics[members[0]])
        primary["variants"] = [metrics[i]["query"] for i in members[1:]]
        primary["fit"] = max(metrics[i]["fit"] for i in members)
        ranks = [metrics[i]["own_rank"] for i in members if metrics[i]["own_rank"] is not None]
        if ranks and primary["own_rank"] is None:
            primary["own_rank"] = min(ranks)
        topics.append(primary)

    # Demand as a rank among the topics in this run: 0 for the lowest, 1 for the highest.
    order = sorted(range(len(topics)), key=lambda i: topics[i]["on_topic_views_per_month"])
    for pos, i in enumerate(order):
        topics[i]["demand_rank"] = round(pos / (len(topics) - 1), 3) if len(topics) > 1 else 1.0

    for t in topics:
        openness = t["open_places"] / TOP_N
        small = t["small_channel_places"] / TOP_N
        fit = (t["fit"] - 1) / 2
        t["score"] = round(100 * (W_DEMAND * t["demand_rank"] + W_OPEN * openness + W_SMALL * small + W_FIT * fit))
    flag_low_demand(topics)
    topics.sort(key=lambda t: (-t["score"], -t["on_topic_views_per_month"]))
    for n, t in enumerate(topics, 1):
        t["priority"] = n

    return {
        "created": now_utc().isoformat(),
        "weights": {"demand": W_DEMAND, "open_places": W_OPEN, "small_channels": W_SMALL, "fit": W_FIT},
        "rules": {"stale_months": STALE_MONTHS, "small_channel_subscribers": SMALL_CHANNEL_SUBS,
                  "merge_overlap": MERGE_OVERLAP, "low_demand_share_of_median": LOW_DEMAND_SHARE},
        "searches_scored": len(metrics),
        "unjudged_videos": sum(m["unjudged"] for m in metrics),
        "topics": topics,
        "all_searches": [{k: v for k, v in m.items() if k not in ("videos", "top_ids")} for m in metrics],
    }


SEARCH_COLUMNS = [
    "priority", "score", "query", "variants", "fit", "move", "on_topic_views_per_month", "low_demand", "open_places",
    "off_topic", "stale", "small_channel_places", "lead_format", "suggested_length", "median_duration",
    "short_form_in_top_10", "newest_on_topic_months", "own_rank", "own_video_url",
    "leader_title", "leader_channel", "leader_views_per_month", "leader_url", "seed", "reason",
]
VIDEO_COLUMNS = [
    "query", "rank", "on_topic", "format", "title", "channel_title", "channel_subscribers", "views",
    "views_per_month", "age_months", "duration", "chapters", "has_manual_captions", "is_own", "url",
]


def scores_table(scores: dict, limit: int = 10) -> str:
    lines = [
        "| # | Score | Search | Views/month (on-topic) | Open places | Small channels | Lead format | Move | Flag |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for t in scores["topics"][:limit]:
        lines.append(
            f"| {t['priority']} | {t['score']} | {t['query']} | {t['on_topic_views_per_month']:,} | "
            f"{t['open_places']}/10 | {t['small_channel_places']} | {t['lead_format'] or 'n/a'} | {t['move']} | "
            f"{'low demand' if t.get('low_demand') else ''} |"
        )
    return "\n".join(lines)


def cmd_score(args) -> int:
    results_path = os.path.join(args.out, "03_results.json")
    judgments_path = args.judgments or os.path.join(args.out, "04_judgments.json")
    try:
        results = load_json(results_path)
    except (OSError, ValueError) as e:
        print(f"Cannot read {results_path}: {e}", file=sys.stderr)
        return 2
    try:
        judged = load_judgments(judgments_path)
    except ValueError as e:
        print(f"Cannot read {judgments_path}: {e}", file=sys.stderr)
        return 2

    scores = score_results(results, judged)
    save_json(os.path.join(args.out, "05_scores.json"), scores)
    sheet = [dict(t, variants="; ".join(t["variants"])) for t in scores["topics"]]
    save_csv(os.path.join(args.out, "search-sheet.csv"), sheet, SEARCH_COLUMNS)
    video_rows = [dict(v, query=t["query"]) for t in scores["topics"] for v in t["videos"]]
    save_csv(os.path.join(args.out, "videos-sheet.csv"), video_rows, VIDEO_COLUMNS)

    if not judged:
        print("No judgments found: every video was counted as on topic. Fill 04_judgments.json for a real result.")
    elif scores["unjudged_videos"]:
        print(f"{scores['unjudged_videos']} video(s) had no judgment and were counted as on topic.")
    print(f"Scored {scores['searches_scored']} searches into {len(scores['topics'])} topics.\n")
    print(scores_table(scores))
    low = sum(1 for t in scores["topics"] if t.get("low_demand"))
    if low:
        print(f"\n{low} topic(s) flagged low demand: their on-topic videos get under a tenth of this run's median "
              "views a month. Open places on a topic few people watch are not an opening. Move these down unless "
              "the fit is 3 and you have a reason to expect buyers there.")
    print(f"\nSaved: 05_scores.json, search-sheet.csv, videos-sheet.csv in {args.out}")
    return 0


# ---------------------------------------------------------------------------
# Step 4: comments
# ---------------------------------------------------------------------------

def collect_comments(yt: ytapi.YouTube, scores: dict, top: int, per_topic: int, max_comments: int, log=print) -> list[dict]:
    out = []
    for t in scores["topics"][:top]:
        candidates = [v for v in t["videos"] if v.get("on_topic") and (v.get("comments") or 0) > 0]
        candidates.sort(key=lambda v: -(v.get("views_per_month") or 0))
        videos = []
        for v in candidates[:per_topic]:
            comments = yt.top_comments(v["video_id"], max_comments)
            videos.append({"video_id": v["video_id"], "title": v["title"], "url": v["url"], "comments": comments})
        log(f"  {t['query']}: {sum(len(v['comments']) for v in videos)} comments from {len(videos)} video(s)")
        out.append({"query": t["query"], "videos": videos})
    return out


def cmd_comments(args) -> int:
    scores_path = os.path.join(args.out, "05_scores.json")
    try:
        scores = load_json(scores_path)
    except (OSError, ValueError) as e:
        print(f"Cannot read {scores_path}: {e}. Run the score step first.", file=sys.stderr)
        return 2
    try:
        yt = ytapi.YouTube(budget=args.budget)
        data = collect_comments(yt, scores, args.top, args.per_topic, args.max_comments)
    except ytapi.MissingKey as e:
        print(str(e), file=sys.stderr)
        return 2
    except ytapi.BudgetExceeded as e:
        print(str(e), file=sys.stderr)
        return 1
    except ytapi.ApiError as e:
        print(f"YouTube API error: {e}\n{e.advice()}", file=sys.stderr)
        return 1
    save_json(os.path.join(args.out, "06_comments.json"), data)
    print(yt.quota_line())
    print(f"Saved: {os.path.join(args.out, '06_comments.json')}")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="YouTube topic plan: collect, read and score searches.")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("suggest", help="collect YouTube's search suggestions (no API key)")
    s.add_argument("--seeds", nargs="+", required=True, help="up to three topics, as a viewer would type them")
    s.add_argument("--lang", default="en", help="language code, e.g. en, es, de (default en)")
    s.add_argument("--country", default="US", help="two-letter country code (default US)")
    s.add_argument("--depth", choices=["quick", "full"], default="full",
                   help="quick: about 11 requests a seed. full adds a to z: about 37 (default)")
    s.add_argument("--out", default="out", help="folder for this run's files (default out)")
    s.set_defaults(func=cmd_suggest)

    s = sub.add_parser("search", help="read YouTube's results for each selected search (YouTube allows 100 searches a day)")
    s.add_argument("--selected", default="", help="path to 02_selected.json (default: in --out)")
    s.add_argument("--country", default="US", help="two-letter country code for results (default US)")
    s.add_argument("--lang", default="en", help="language to prefer in results (default en)")
    s.add_argument("--own-channel", default="", help="your channel: @handle, URL or channel ID")
    s.add_argument("--max-searches", type=int, default=25, help="most searches to run (default 25)")
    s.add_argument("--budget", type=int, default=9000, help="stop before using more quota units than this (searches are counted apart)")
    s.add_argument("--out", default="out")
    s.set_defaults(func=cmd_search)

    s = sub.add_parser("score", help="score and rank the searches (no API calls)")
    s.add_argument("--judgments", default="", help="path to 04_judgments.json (default: in --out)")
    s.add_argument("--out", default="out")
    s.set_defaults(func=cmd_score)

    s = sub.add_parser("comments", help="top comments under the leading videos of the best topics")
    s.add_argument("--top", type=int, default=10, help="how many topics (default 10)")
    s.add_argument("--per-topic", type=int, default=2, help="videos per topic (default 2)")
    s.add_argument("--max-comments", type=int, default=40, help="comments per video (default 40)")
    s.add_argument("--budget", type=int, default=500)
    s.add_argument("--out", default="out")
    s.set_defaults(func=cmd_comments)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
