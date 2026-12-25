#!/usr/bin/env python3
"""Key numbers from a YouTube audience retention curve.

Reads a CSV of (position, retention) points and reports retention at fixed
points, approximate average percentage viewed, the steepest drops, rises
(replays or skip-to moments), the longest steady stretch and where the final
drop begins.

Accepted input:
  - A CSV export of the audience retention report. Columns are detected by
    name ("position", "elapsed", "time" / "retention", "watch ratio").
  - Two plain columns typed by hand: time,percent
        0:00,100
        0:30,62
        1:00,55
Position may be seconds, a clock time (m:ss) or a percentage / ratio of the
video. Retention may be a percentage (62 or 62%) or a ratio (0.62).

Usage:
    python3 analyze_retention.py retention.csv --duration 12:34
    python3 analyze_retention.py retention.csv --json

Standard library only. Python 3.8+.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import statistics
import sys

POSITION_HINTS = ("position", "elapsed", "time", "second", "timestamp")
RETENTION_HINTS = ("retention", "watch ratio", "watchratio", "audience", "viewers", "watching")
CLOCK_RE = re.compile(r"^\s*(?:\d{1,2}:)?\d{1,3}:\d{2}\s*$")

INTRO_SECONDS = 30
INTRO_FRACTION = 0.05        # used when the video length is unknown
CLIFF_RATE_MULTIPLE = 3.0    # a drop this many times the typical rate is a cliff
CLIFF_MIN_POINTS = 1.5       # ignore drops smaller than this
RISE_MIN_POINTS = 1.0        # ignore rises smaller than this
STEADY_MAX_LOSS = 1.5        # a stretch losing less than this is "steady"
END_ZONE = 0.90              # drops that start after this are the final drop
SECTION_FAST = 1.5           # a section losing this many times the typical rate is "fast"
SECTION_SLOW = 0.5           # a section losing this share of the typical rate or less is "slow"
SECTION_MIN_POINTS = 2.0     # a section must lose at least this much to be called fast


def parse_clock(text: str) -> float:
    seconds = 0.0
    for part in text.strip().split(":"):
        seconds = seconds * 60 + float(part)
    return seconds


def fmt_clock(seconds: float) -> str:
    seconds = int(round(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def to_number(text: str) -> float | None:
    t = text.strip().replace("%", "").replace(",", ".") if text else ""
    if not t:
        return None
    try:
        return float(t)
    except ValueError:
        return None


def read_points(text: str) -> tuple[list[tuple[float, float]], dict]:
    """Return raw (x, y) points and facts about how the columns were read."""
    text = text.lstrip("\ufeff")
    sample = text[:2000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = [r for r in csv.reader(io.StringIO(text), dialect) if r and any(c.strip() for c in r)]
    if not rows:
        raise ValueError("The file is empty.")

    header = None
    first = rows[0]
    first_is_data = (
        len(first) >= 2
        and (CLOCK_RE.match(first[0]) or to_number(first[0]) is not None)
        and to_number(first[1]) is not None
    )
    if not first_is_data:
        header = [c.strip().lower() for c in first]
        rows = rows[1:]

    x_col, y_col = 0, 1
    if header:
        x_candidates = [i for i, h in enumerate(header) if any(k in h for k in POSITION_HINTS)]
        y_candidates = [i for i, h in enumerate(header) if any(k in h for k in RETENTION_HINTS)]
        # Prefer absolute retention over relative when both are present.
        absolute = [i for i in y_candidates if "absolute" in header[i] or "watch ratio" in header[i] or "watchratio" in header[i]]
        if absolute:
            y_candidates = absolute
        y_candidates = [i for i in y_candidates if "relative" not in header[i]] or y_candidates
        if x_candidates:
            x_col = x_candidates[0]
        if y_candidates:
            y_col = next((i for i in y_candidates if i != x_col), y_candidates[0])
        elif len(header) >= 2:
            y_col = 1 if x_col == 0 else 0
        if x_col == y_col:
            raise ValueError("Could not tell the position column from the retention column.")

    x_is_clock = False
    points: list[tuple[float, float]] = []
    for r in rows:
        if len(r) <= max(x_col, y_col):
            continue
        xs, ys = r[x_col], r[y_col]
        y = to_number(ys)
        if y is None:
            continue
        if CLOCK_RE.match(xs):
            x = parse_clock(xs)
            x_is_clock = True
        else:
            x = to_number(xs)
        if x is None:
            continue
        points.append((x, y))

    if len(points) < 3:
        raise ValueError("Need at least three (position, retention) points.")
    points.sort(key=lambda p: p[0])

    x_header = header[x_col] if header else ""
    return points, {"x_header": x_header, "y_header": header[y_col] if header else "", "x_is_clock": x_is_clock}


def normalise(points: list[tuple[float, float]], info: dict, duration: float | None) -> tuple[list[tuple[float, float]], float | None, str]:
    """Convert to (fraction of video 0..1, retention percent). Returns points, duration, x unit."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]

    # Retention: ratio (0.62) or percent (62)?
    if max(ys) <= 2.0:
        ys = [y * 100 for y in ys]

    x_max = max(xs)
    header = info["x_header"]
    if info["x_is_clock"]:
        unit = "seconds"
    elif "%" in header or "ratio" in header or "percent" in header:
        unit = "ratio" if x_max <= 1.0 else "percent"
    elif x_max <= 1.0:
        unit = "ratio"
    elif "second" in header or "time" in header or "elapsed" in header:
        unit = "seconds"
    elif x_max <= 100 and duration is not None and duration > 100:
        unit = "percent"
    elif x_max <= 100 and "position" in header:
        unit = "percent"
    else:
        unit = "seconds"

    if unit == "seconds":
        if duration is None:
            duration = x_max
        if duration <= 0:
            raise ValueError("Video length must be greater than zero.")
        frac = [min(x / duration, 1.0) for x in xs]
    elif unit == "percent":
        frac = [x / 100 for x in xs]
    else:
        frac = list(xs)

    return list(zip(frac, ys)), duration, unit


def interpolate(points: list[tuple[float, float]], x: float) -> float:
    if x <= points[0][0]:
        return points[0][1]
    if x >= points[-1][0]:
        return points[-1][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= x <= x1:
            if x1 == x0:
                return y1
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1]


def average_viewed(points: list[tuple[float, float]]) -> float:
    """Area under the curve over the span covered, by the trapezoid rule."""
    area = 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        area += (y0 + y1) / 2 * (x1 - x0)
    span = points[-1][0] - points[0][0]
    return area / span if span > 0 else points[0][1]


def merge_runs(intervals: list[dict], gap: float) -> list[dict]:
    """Join neighbouring intervals that touch or sit within `gap` of each other."""
    merged: list[dict] = []
    for it in intervals:
        if merged and it["start"] - merged[-1]["end"] <= gap:
            merged[-1]["end"] = it["end"]
            merged[-1]["end_y"] = it["end_y"]
        else:
            merged.append(dict(it))
    return merged


def analyse(points: list[tuple[float, float]], duration: float | None,
            section_starts: list[float] | None = None) -> dict:
    intro_x = min(INTRO_SECONDS / duration, 0.5) if duration else INTRO_FRACTION
    start_y = points[0][1]
    intro_y = interpolate(points, intro_x)

    def label(frac: float) -> str:
        return fmt_clock(frac * duration) if duration else f"{frac * 100:.0f}%"

    key = {
        "start": round(start_y, 1),
        "intro": round(intro_y, 1),
        "q25": round(interpolate(points, 0.25), 1),
        "q50": round(interpolate(points, 0.50), 1),
        "q75": round(interpolate(points, 0.75), 1),
        "q25_at": label(0.25) if duration else None,
        "q50_at": label(0.50) if duration else None,
        "q75_at": label(0.75) if duration else None,
        "end": round(points[-1][1], 1),
        "average_viewed": round(average_viewed(points), 1),
    }
    # Average view duration follows from the average share viewed, when the length is known.
    key["average_view_duration"] = fmt_clock(key["average_viewed"] / 100 * duration) if duration else None

    # Per-interval change after the intro, as points lost per 1% of the video.
    body = []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x1 <= intro_x or x1 == x0:
            continue
        a = max(x0, intro_x)
        ya = interpolate(points, a)
        width = (x1 - a) * 100
        if width <= 0:
            continue
        body.append({"start": a, "end": x1, "start_y": ya, "end_y": y1, "rate": (ya - y1) / width})

    losing = [b["rate"] for b in body if b["rate"] > 0]
    typical = statistics.median(losing) if losing else 0.0
    step = statistics.median([b["end"] - b["start"] for b in body]) if body else 0.01

    cliffs_raw = [b for b in body if typical > 0 and b["rate"] >= typical * CLIFF_RATE_MULTIPLE]
    drops = []
    for c in merge_runs(cliffs_raw, gap=step * 0.5):
        lost = c["start_y"] - c["end_y"]
        if lost >= CLIFF_MIN_POINTS:
            drops.append({
                "from": label(c["start"]), "to": label(c["end"]),
                "from_fraction": round(c["start"], 4),
                "points_lost": round(lost, 1),
                "final_drop": c["start"] >= END_ZONE,
            })
    drops.sort(key=lambda d: d["points_lost"], reverse=True)

    rises_raw = [b for b in body if b["rate"] < 0]
    rises = []
    for r in merge_runs(rises_raw, gap=step * 0.5):
        gained = r["end_y"] - r["start_y"]
        if gained >= RISE_MIN_POINTS:
            rises.append({
                "from": label(r["start"]), "peak": label(r["end"]),
                "points_gained": round(gained, 1),
            })
    rises.sort(key=lambda r: r["points_gained"], reverse=True)

    # Longest steady stretch: widest window that loses less than STEADY_MAX_LOSS.
    steady = None
    n = len(points)
    j = 0
    for i in range(n):
        if points[i][0] < intro_x:
            continue
        j = max(j, i)
        while j + 1 < n and abs(points[i][1] - points[j + 1][1]) < STEADY_MAX_LOSS and \
                max(p[1] for p in points[i:j + 2]) - min(p[1] for p in points[i:j + 2]) < STEADY_MAX_LOSS:
            j += 1
        width = points[j][0] - points[i][0]
        if width > 0 and (steady is None or width > steady["width"]):
            steady = {"from": label(points[i][0]), "to": label(points[j][0]), "width": width,
                      "share_of_video": round(width * 100, 1)}
    if steady:
        steady.pop("width")
        if steady["share_of_video"] < 5:
            steady = None

    final = next((d for d in sorted(drops, key=lambda d: d["from_fraction"]) if d["final_drop"]), None)

    # Loss by section: the video's own sections when given, else ten equal parts.
    # A long slide at a moderately fast pace never shows as a sharp drop, so this
    # table is where it becomes visible.
    if section_starts and duration:
        bounds = [0.0] + [s / duration for s in section_starts if 0 < s < duration] + [1.0]
        section_kind = "given"
    else:
        bounds = [i / 10 for i in range(11)]
        section_kind = "tenths"
    bounds = sorted(set(bounds))
    x_first, x_last = points[0][0], points[-1][0]
    sections = []
    for a, b in zip(bounds, bounds[1:]):
        a, b = max(a, x_first), min(b, x_last)
        if b <= a:
            continue
        ya, yb = interpolate(points, a), interpolate(points, b)
        lost = ya - yb
        rate = lost / ((b - a) * 100)
        if lost < 0:
            pace = "rise"
        elif typical > 0 and rate >= typical * SECTION_FAST and lost >= SECTION_MIN_POINTS:
            pace = "fast"
        elif typical > 0 and rate <= typical * SECTION_SLOW:
            pace = "slow"
        else:
            pace = "usual"
        sections.append({"from": label(a), "to": label(b), "start": round(ya, 1), "end": round(yb, 1),
                         "points_lost": round(lost, 1), "pace": pace})

    intro_loss = start_y - intro_y
    if intro_loss >= 40:
        early = "large"
    elif intro_loss >= 25:
        early = "moderate"
    else:
        early = "small"

    return {
        "duration": fmt_clock(duration) if duration else None,
        "intro_point": label(intro_x),
        "key_numbers": key,
        "intro_points_lost": round(intro_loss, 1),
        "early_drop": early,
        "typical_loss_per_1pct": round(typical, 2),
        "drops": [{k: v for k, v in d.items() if k != "from_fraction"} for d in drops[:6]],
        "rises": rises[:5],
        "steady_stretch": steady,
        "sections": sections,
        "section_kind": section_kind,
        "final_drop_starts": final["from"] if final else None,
        "data_points": len(points),
    }


def to_markdown(r: dict) -> str:
    k = r["key_numbers"]

    def at(clock) -> str:
        return f" ({clock})" if clock else ""

    lines = [
        f"Video length: {r['duration'] or 'unknown (positions shown as % of video)'}. Data points: {r['data_points']}.",
        "",
        "| Point | Still watching |",
        "|---|---|",
        f"| Start | {k['start']}% |",
        f"| {r['intro_point']} | {k['intro']}% |",
        f"| 25% of video{at(k.get('q25_at'))} | {k['q25']}% |",
        f"| 50% of video{at(k.get('q50_at'))} | {k['q50']}% |",
        f"| 75% of video{at(k.get('q75_at'))} | {k['q75']}% |",
        f"| End | {k['end']}% |",
        f"| Average percentage viewed (approx.) | {k['average_viewed']}% |",
        *([f"| Average view duration (approx.) | {k['average_view_duration']} |"] if k.get("average_view_duration") else []),
        "",
        f"Opening: lost {r['intro_points_lost']} points by {r['intro_point']} ({r['early_drop']} early drop; "
        "the size labels are rough guides, not YouTube thresholds).",
        "",
    ]
    if r["drops"]:
        lines += ["Steepest drops after the opening:", "", "| From | To | Points lost | Final drop |", "|---|---|---|---|"]
        for d in r["drops"]:
            lines.append(f"| {d['from']} | {d['to']} | {d['points_lost']} | {'yes' if d['final_drop'] else 'no'} |")
    else:
        lines.append("No sharp drops after the opening: the decline is even.")
    lines.append("")
    if r["rises"]:
        lines += ["Rises (replayed or skipped-to moments):", "", "| From | Peak | Points gained |", "|---|---|---|"]
        for x in r["rises"]:
            lines.append(f"| {x['from']} | {x['peak']} | {x['points_gained']} |")
    else:
        lines.append("No rises found.")
    lines.append("")
    if r["steady_stretch"]:
        s = r["steady_stretch"]
        lines.append(f"Longest steady stretch: {s['from']} to {s['to']} ({s['share_of_video']}% of the video).")
    if r["final_drop_starts"]:
        lines.append(f"Final drop begins at {r['final_drop_starts']}.")
    if r.get("sections"):
        which = "the sections given" if r.get("section_kind") == "given" else "ten equal parts"
        lines += ["", f"Loss by section ({which}):", "",
                  "| From | To | Start | End | Points lost | Pace |", "|---|---|---|---|---|---|"]
        for sec in r["sections"]:
            lines.append(f"| {sec['from']} | {sec['to']} | {sec['start']}% | {sec['end']}% | {sec['points_lost']} | {sec['pace']} |")
        lines += ["", "Pace compares each section with the typical rate of loss after the opening: fast is at least "
                  "1.5 times it, slow is half of it or less. The first section holds the opening drop, so it is nearly "
                  "always fast. A section can lose many points without one sharp drop: read this table as well as the drops."]
    return "\n".join(lines)


def run(text: str, duration: float | None = None, section_starts: list[float] | None = None) -> dict:
    raw, info = read_points(text)
    points, duration, _unit = normalise(raw, info, duration)
    return analyse(points, duration, section_starts)


def parse_sections(text: str) -> list[float]:
    """'0:25, 1:10, 2:00' to seconds. Raises ValueError on a bad or out-of-order time."""
    starts = []
    for part in text.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if not CLOCK_RE.match(part):
            raise ValueError(f"'{part}' is not a time like 1:10.")
        starts.append(parse_clock(part))
    if any(b <= a for a, b in zip(starts, starts[1:])):
        raise ValueError("section times must go up.")
    return starts


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Key numbers from a YouTube audience retention curve.")
    p.add_argument("file", help="CSV file, or - for stdin")
    p.add_argument("--duration", default="", help="video length as m:ss or h:mm:ss")
    p.add_argument("--sections", default="", metavar="TIMES",
                   help="start times of the video's sections or chapters, e.g. \"0:25,1:10,2:00\". "
                        "Needs --duration. Without it the video is split into ten equal parts.")
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    args = p.parse_args(argv)

    duration = None
    if args.duration:
        if not CLOCK_RE.match(args.duration):
            print("--duration must look like 12:34 or 1:02:03.", file=sys.stderr)
            return 2
        duration = parse_clock(args.duration)
    section_starts = None
    if args.sections:
        if duration is None:
            print("--sections needs --duration, so the times can be placed on the curve.", file=sys.stderr)
            return 2
        try:
            section_starts = parse_sections(args.sections)
        except ValueError as e:
            print(f"--sections: {e}", file=sys.stderr)
            return 2
    try:
        text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8-sig").read()
        result = run(text, duration, section_starts)
    except OSError as e:
        print(f"Cannot read {args.file}: {e}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"Could not analyse the data: {e}", file=sys.stderr)
        return 2

    print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else to_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
