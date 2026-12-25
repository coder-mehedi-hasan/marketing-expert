#!/usr/bin/env python3
"""Timing and pacing checks for a video script in SAY / SHOW layout.

Expected layout:

    ## [0:00] Hook
    SAY: Spoken words.
    SHOW: What is on screen.

    ## [0:30] Step 1
    SAY: ...
    SHOW: ...

Reports spoken words and estimated time per segment, a recalculated timeline,
and flags: a hook that runs long, long stretches without a visual change, and
sentences too long to say comfortably.

Usage:
    python3 script_stats.py script.md
    python3 script_stats.py script.md --wpm 160 --json

Standard library only. Python 3.8+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

HEADING_RE = re.compile(r"^##\s+(?:\[(\d{1,2}(?::\d{2}){1,2})\]\s*)?(.+?)\s*$")
SAY_RE = re.compile(r"^\s*(?:\*\*)?SAY:(?:\*\*)?\s*(.*)$", re.IGNORECASE)
SHOW_RE = re.compile(r"^\s*(?:\*\*)?SHOW:(?:\*\*)?\s*(.*)$", re.IGNORECASE)
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’\-]*")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
# A figure standing alone: 20, 2,800, $8,400, 12.5%. Not part of a time (4:10) or a word (10x, mp3).
NUMBER_RE = re.compile(r"(?<![A-Za-z0-9:.,])([$£€])?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(%)?(?![A-Za-z0-9:])")
# Notes to the writer, such as [CHECK: price] or [NEED: source]. Never spoken.
MARKER_RE = re.compile(r"\[(?:CHECK|NEED)\b[^\]\n]*\]", re.IGNORECASE)

HOOK_MAX_SECONDS = 35        # a hook much past 30 seconds delays the content
VISUAL_GAP_SECONDS = 40      # longest comfortable stretch on one picture
LONG_SENTENCE_WORDS = 25     # hard to say in one breath
MIN_CHAPTER_SECONDS = 10     # YouTube's minimum chapter length

# Sections of the output file that are not part of the spoken script.
NON_SCRIPT_HEADINGS = {
    "beat outline", "script", "assets to capture", "draft chapters",
    "to verify before filming",
}


def parse_clock(text: str) -> int:
    parts = [int(p) for p in text.split(":")]
    seconds = 0
    for p in parts:
        seconds = seconds * 60 + p
    return seconds


def fmt_clock(seconds: float) -> str:
    seconds = int(round(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _int_words(n: int) -> int:
    """How many words it takes to say a whole number in English: 2800 is four."""
    if n < 20:
        return 1
    if n < 100:
        return 1 if n % 10 == 0 else 2
    if n < 1000:
        rest = n % 100
        return 2 + (_int_words(rest) if rest else 0)
    words, scale = 0, 0
    while n:
        n, group = divmod(n, 1000)
        if group:
            words += _int_words(group) + (1 if scale else 0)
        scale += 1
    return words


def count_words(text: str) -> int:
    """Spoken words. Figures count as they are said in English, so '$2,800' is five
    words ('two thousand eight hundred dollars'), not one. Writer's markers such as
    [CHECK: ...] are not spoken and are left out."""
    text = MARKER_RE.sub(" ", text)
    spoken = 0

    def figure(m) -> str:
        nonlocal spoken
        symbol, whole, fraction, percent = m.groups()
        spoken += _int_words(int(whole.replace(",", "")))
        if fraction:
            spoken += 1 + len(fraction)      # "point" and each digit
        if symbol:
            spoken += 1                      # "dollars"
        if percent:
            spoken += 1                      # "percent"
        return " "

    rest = NUMBER_RE.sub(figure, text)
    return spoken + len(WORD_RE.findall(rest))


def _all_segments(text: str) -> list[dict]:
    """Every heading parse_script opens, including ones with no SAY or SHOW lines."""
    return parse_script(text, _keep_empty=True)


def parse_script(text: str, _keep_empty: bool = False) -> list[dict]:
    """Return segments: name, marked start, spoken text blocks, show cue count."""
    segments: list[dict] = []
    current: dict | None = None
    mode = None  # "say", "show" or None; lets a block continue on following lines

    for raw in text.splitlines():
        line = raw.rstrip()
        h = HEADING_RE.match(line)
        if h:
            name = h.group(2).strip()
            if h.group(1) is None and name.lower() in NON_SCRIPT_HEADINGS:
                current, mode = None, None
                continue
            current = {
                "name": name,
                "marked_start": parse_clock(h.group(1)) if h.group(1) else None,
                "say": [],
                "show": 0,
                "markers": 0,
            }
            segments.append(current)
            mode = None
            continue
        if line.startswith("#"):
            # Any other heading level ends the current block but not the segment list.
            mode = None
            if line.startswith("# "):
                current = None
            continue
        if current is None:
            continue
        if not line.strip():
            mode = None
            continue
        current["markers"] += len(MARKER_RE.findall(line))
        s = SAY_RE.match(line)
        if s:
            current["say"].append(s.group(1).strip())
            mode = "say"
            continue
        w = SHOW_RE.match(line)
        if w:
            current["show"] += 1
            mode = "show"
            continue
        if mode == "say":
            current["say"][-1] += " " + line.strip()
        # Continuation lines of a SHOW block need no counting.

    return [s for s in segments if s["say"] or s["show"]] if not _keep_empty else segments


def analyse(text: str, wpm: int = 150) -> dict:
    segments = parse_script(text)
    out_segments = []
    clock = 0.0
    total_words = 0
    long_sentences: list[dict] = []

    for i, seg in enumerate(segments):
        spoken = MARKER_RE.sub(" ", " ".join(seg["say"]))
        words = count_words(spoken)
        seconds = words / wpm * 60 if wpm else 0
        flags: list[str] = []

        if i == 0 and seconds > HOOK_MAX_SECONDS:
            flags.append(f"hook runs {int(round(seconds))}s: aim for 30s or less")

        if seconds > 0:
            per_visual = seconds / max(seg["show"], 1)
            if seg["show"] == 0:
                flags.append("no SHOW line: say what is on screen")
            elif per_visual > VISUAL_GAP_SECONDS:
                flags.append(f"about {int(round(per_visual))}s per visual: add a change of picture")

        for sentence in SENTENCE_SPLIT_RE.split(spoken):
            n = count_words(sentence)
            if n > LONG_SENTENCE_WORDS:
                long_sentences.append({"segment": seg["name"], "words": n, "text": sentence.strip()})
        seg_long = sum(1 for s in long_sentences if s["segment"] == seg["name"])
        if seg_long:
            flags.append(f"{seg_long} sentence(s) over {LONG_SENTENCE_WORDS} words")

        if seg["marked_start"] is not None and abs(seg["marked_start"] - clock) > 15:
            flags.append(f"marked [{fmt_clock(seg['marked_start'])}] but words put it at {fmt_clock(clock)}")

        out_segments.append({
            "name": seg["name"],
            "marked_start": fmt_clock(seg["marked_start"]) if seg["marked_start"] is not None else None,
            "estimated_start": fmt_clock(clock),
            "words": words,
            "seconds": int(round(seconds)),
            "show_cues": seg["show"],
            "flags": flags,
        })
        clock += seconds
        total_words += words

    chapters = []
    last = None
    for seg, src in zip(out_segments, segments):
        start = parse_clock(seg["estimated_start"])
        if last is None or start - last >= MIN_CHAPTER_SECONDS:
            chapters.append(f"{seg['estimated_start']} {src['name']}")
            last = start
    chapter_note = None
    if len(chapters) < 3:
        chapter_note = "fewer than three chapters: YouTube needs at least three"

    return {
        "wpm": wpm,
        "total_words": total_words,
        "estimated_length": fmt_clock(clock),
        "estimated_seconds": int(round(clock)),
        "segments": out_segments,
        "long_sentences": long_sentences,
        "chapters": chapters,
        "chapter_note": chapter_note,
        "open_markers": sum(seg["markers"] for seg in segments),
    }


def to_markdown(r: dict) -> str:
    lines = [
        f"Spoken words: {r['total_words']}. Estimated length: {r['estimated_length']} at {r['wpm']} words a minute.",
        "",
        "| Start | Segment | Words | Seconds | Visuals | Flags |",
        "|---|---|---|---|---|---|",
    ]
    for s in r["segments"]:
        flags = "; ".join(s["flags"]) if s["flags"] else "none"
        name = s["name"].replace("|", "\\|")
        lines.append(f"| {s['estimated_start']} | {name} | {s['words']} | {s['seconds']} | {s['show_cues']} | {flags} |")
    if r["long_sentences"]:
        lines += ["", "Long sentences to split:"]
        for s in r["long_sentences"]:
            lines.append(f"- ({s['words']} words, {s['segment']}) {s['text']}")
    lines += ["", "Chapters from the estimated timeline:"]
    lines += r["chapters"] or ["(none)"]
    if r["chapter_note"]:
        lines.append(f"Note: {r['chapter_note']}")
    if r.get("open_markers"):
        lines += ["", f"Open markers: {r['open_markers']} [CHECK] or [NEED] note(s) in the script. They are left out "
                  "of the word count. Each needs an answer before filming."]
    return "\n".join(lines)


def retime(text: str, wpm: int = 150) -> str:
    """The script with every segment heading's [m:ss] set to its estimated start.

    Only headings that hold SAY or SHOW lines are touched. Everything else is returned as it was.
    """
    starts = [seg["estimated_start"] for seg in analyse(text, wpm)["segments"]]
    lines = text.splitlines(keepends=True)
    heading_rows = []                      # (line number, name) for each heading parse_script would open
    for n, raw in enumerate(lines):
        h = HEADING_RE.match(raw.rstrip())
        if h and not (h.group(1) is None and h.group(2).strip().lower() in NON_SCRIPT_HEADINGS):
            heading_rows.append((n, h.group(2).strip()))
    k = 0
    for (n, name), seg in zip(heading_rows, _all_segments(text)):
        if seg["say"] or seg["show"]:      # the same test parse_script uses to keep a segment
            ending = lines[n][len(lines[n].rstrip("\r\n")):]
            lines[n] = f"## [{starts[k]}] {name}{ending}"
            k += 1
    return "".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Timing and pacing checks for a SAY / SHOW video script.")
    p.add_argument("file", help="script file in markdown, or - for stdin")
    p.add_argument("--wpm", type=int, default=150, help="speaking rate in words a minute (default 150)")
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    p.add_argument("--retime", action="store_true",
                   help="rewrite the [m:ss] in each segment heading of the file to the estimated timeline")
    args = p.parse_args(argv)

    if args.wpm <= 0:
        print("--wpm must be a positive number.", file=sys.stderr)
        return 2
    if args.retime and args.file == "-":
        print("--retime needs a file, not stdin.", file=sys.stderr)
        return 2
    try:
        text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8").read()
    except OSError as e:
        print(f"Cannot read {args.file}: {e}", file=sys.stderr)
        return 2

    result = analyse(text, args.wpm)
    if not result["segments"]:
        print("No segments found. Start each segment with '## [m:ss] Name' and use SAY: and SHOW: lines.",
              file=sys.stderr)
        return 2
    if args.retime:
        new_text = retime(text, args.wpm)
        if new_text != text:
            with open(args.file, "w", encoding="utf-8") as f:
                f.write(new_text)
        result = analyse(new_text, args.wpm)
    print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else to_markdown(result))
    if args.retime and not args.json:
        print("\nSegment headings now match the estimated timeline. Copy the same times into the beat outline, "
              "the Length line and the draft chapters.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
