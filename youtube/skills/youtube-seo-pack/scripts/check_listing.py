#!/usr/bin/env python3
"""Validate a YouTube listing against the platform's limits.

Reads a markdown file with these headings:

    ## Title
    ## Description      (text may sit inside a ``` code fence)
    ## Tags             (comma-separated)
    ## Pinned comment   (optional)

Checks title, description and tag limits, chapter rules, hashtag count and
links. Prints PASS, WARN or FAIL per check. Exit code 1 if any check fails.

Usage:
    python3 check_listing.py listing.md
    python3 check_listing.py listing.md --keyword "fix podcast echo" --duration 12:34
    python3 check_listing.py listing.md --require-utm example.com --json

Standard library only. Python 3.8+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

TITLE_MAX = 100
TITLE_LONG = 70
DESC_MAX = 5000
DESC_PREVIEW = 150
TAGS_MAX = 500
TAG_SINGLE_MAX = 100
HASHTAG_MAX = 60
HASHTAG_SENSIBLE = 5
CHAPTER_MIN_COUNT = 3
CHAPTER_MIN_SECONDS = 10

HEADING_RE = re.compile(r"^##\s+(.+?)\s*$")
CHAPTER_RE = re.compile(r"^\s*[-*•]?\s*\(?((?:\d{1,2}:)?\d{1,2}:\d{2})\)?\s*[-–—:]?\s+(\S.*)$")
HASHTAG_RE = re.compile(r"(?<![\w/&])#([^\s#.,;:!?()\[\]]+)")
URL_RE = re.compile(r"https?://[^\s<>\")\]]+")
MARKER_RE = re.compile(r"\[(?:CHECK|NEED|TODO|TBD|time needed)\b[^\]\n]*\]", re.IGNORECASE)
PUBLISHED_SECTIONS = ("title", "description", "tags", "pinned comment")


def parse_clock(text: str) -> int:
    seconds = 0
    for part in text.split(":"):
        seconds = seconds * 60 + int(part)
    return seconds


def split_sections(text: str) -> dict[str, str]:
    """Map lower-cased '## Heading' names to their body text."""
    sections: dict[str, list[str]] = {}
    current = None
    in_fence = False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            if current is not None:
                sections[current].append(line)
            continue
        m = None if in_fence else HEADING_RE.match(line)
        if m:
            current = m.group(1).strip().lower()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def strip_fence(body: str) -> str:
    """If the body holds a ``` fence, return what is inside the first one."""
    lines = body.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip().startswith("```")), None)
    if start is None:
        return body.strip()
    end = next((i for i in range(start + 1, len(lines)) if lines[i].strip().startswith("```")), len(lines))
    return "\n".join(lines[start + 1:end]).strip()


LABEL_RE = re.compile(r"^(alternatives?|options?|other titles?|variants?)\b[^:]*:\s*$", re.IGNORECASE)


def first_line(body: str) -> str:
    """The first line of text in a section. Empty when the section opens with a label
    such as "Alternatives:" or a list, which means the title line itself was left blank."""
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith("```"):
            continue
        if LABEL_RE.match(line.strip("*").strip()) or re.match(r"^([-*+]|\d+[.)])\s", line):
            return ""
        return line.strip("*").strip()
    return ""


def parse_tags(body: str) -> list[str]:
    body = strip_fence(body)
    # Use the first non-empty line group; tags are comma-separated.
    joined = " ".join(l.strip() for l in body.splitlines() if l.strip())
    return [t.strip().strip('"') for t in joined.split(",") if t.strip()]


def tags_total_length(tags: list[str]) -> int:
    """Total as the Data API counts it: separators count, spaced tags cost 2 more."""
    if not tags:
        return 0
    total = sum(len(t) + (2 if " " in t else 0) for t in tags)
    return total + (len(tags) - 1)


def find_chapters(description: str) -> list[tuple[int, str, str]]:
    chapters = []
    for line in description.splitlines():
        m = CHAPTER_RE.match(line)
        if m:
            chapters.append((parse_clock(m.group(1)), m.group(1), m.group(2).strip()))
    return chapters


def check_listing(text: str, keyword: str = "", duration: int | None = None,
                  require_utm: str = "") -> dict:
    sections = split_sections(text)
    title = first_line(sections.get("title", ""))
    description = strip_fence(sections.get("description", ""))
    tags = parse_tags(sections.get("tags", ""))
    checks: list[dict] = []

    def add(name: str, status: str, detail: str) -> None:
        checks.append({"check": name, "status": status, "detail": detail})

    # Title
    if not title:
        add("Title present", "FAIL", "No text found under '## Title'.")
    else:
        n = len(title)
        if n > TITLE_MAX:
            add("Title length", "FAIL", f"{n} characters. YouTube's limit is {TITLE_MAX}.")
        elif n > TITLE_LONG:
            add("Title length", "WARN", f"{n} characters. Likely cut short on most screens; aim for 60 or fewer.")
        else:
            add("Title length", "PASS", f"{n} characters.")
        if "<" in title or ">" in title:
            add("Title characters", "FAIL", "Contains < or >, which YouTube does not allow.")
        if keyword:
            pos = title.lower().find(keyword.lower())
            if pos == -1:
                add("Search phrase in title", "WARN", f"'{keyword}' does not appear as a phrase.")
            elif pos + len(keyword) > 40:
                add("Search phrase in title", "WARN", "Phrase ends after the first 40 characters.")
            else:
                add("Search phrase in title", "PASS", "Phrase sits in the first 40 characters.")

    # Description
    if not description:
        add("Description present", "FAIL", "No text found under '## Description'.")
    else:
        n = len(description)
        if n > DESC_MAX:
            add("Description length", "FAIL", f"{n} characters. YouTube's limit is {DESC_MAX}.")
        else:
            add("Description length", "PASS", f"{n} of {DESC_MAX} characters.")
        if "<" in description or ">" in description:
            add("Description characters", "FAIL", "Contains < or >, which YouTube does not allow.")
        if keyword:
            preview = description[:DESC_PREVIEW].lower()
            words = [w for w in re.findall(r"[a-z0-9']+", keyword.lower())]
            if keyword.lower() in preview:
                add("Search phrase in opening", "PASS", f"Phrase appears in the first {DESC_PREVIEW} characters.")
            elif words and all(w in preview for w in words):
                add("Search phrase in opening", "PASS", f"All phrase words appear in the first {DESC_PREVIEW} characters.")
            else:
                add("Search phrase in opening", "WARN",
                    f"'{keyword}' is not in the first {DESC_PREVIEW} characters, the part shown before 'more'.")

    # Chapters
    chapters = find_chapters(description)
    if not chapters:
        add("Chapters", "WARN", "No timestamps found in the description.")
    else:
        problems = []
        if chapters[0][0] != 0:
            problems.append(f"first timestamp is {chapters[0][1]}, must be 0:00")
        if len(chapters) < CHAPTER_MIN_COUNT:
            problems.append(f"{len(chapters)} timestamps, need at least {CHAPTER_MIN_COUNT}")
        for (a, a_txt, _), (b, b_txt, _) in zip(chapters, chapters[1:]):
            if b <= a:
                problems.append(f"{b_txt} does not come after {a_txt}")
            elif b - a < CHAPTER_MIN_SECONDS:
                problems.append(f"{a_txt} to {b_txt} is {b - a}s, minimum is {CHAPTER_MIN_SECONDS}s")
        if duration is not None:
            last, last_txt, _ = chapters[-1]
            if last >= duration:
                problems.append(f"{last_txt} is at or past the end of the video")
            elif duration - last < CHAPTER_MIN_SECONDS:
                problems.append(f"last chapter {last_txt} is under {CHAPTER_MIN_SECONDS}s long")
        if problems:
            add("Chapters", "FAIL", "; ".join(problems) + ". YouTube will not show these chapters.")
        else:
            note = "" if duration is not None else " Pass --duration to check the last chapter."
            add("Chapters", "PASS", f"{len(chapters)} chapters, valid.{note}")

    # Hashtags (title + description)
    hashtags = HASHTAG_RE.findall(title) + HASHTAG_RE.findall(description)
    if len(hashtags) > HASHTAG_MAX:
        add("Hashtags", "FAIL", f"{len(hashtags)} hashtags. Above {HASHTAG_MAX}, YouTube ignores all of them.")
    elif len(hashtags) > HASHTAG_SENSIBLE:
        add("Hashtags", "WARN", f"{len(hashtags)} hashtags. Two or three relevant ones is enough.")
    elif not hashtags:
        add("Hashtags", "WARN", "None found. Two or three at the end of the description is usual.")
    else:
        add("Hashtags", "PASS", f"{len(hashtags)}: " + " ".join("#" + h for h in hashtags))

    # Tags
    if not tags:
        add("Tags", "WARN", "None found. Tags matter little, but add the main phrase and misspellings.")
    else:
        total = tags_total_length(tags)
        too_long = [t for t in tags if len(t) > TAG_SINGLE_MAX]
        if total > TAGS_MAX:
            add("Tags", "FAIL", f"{total} characters in total. YouTube's limit is {TAGS_MAX}.")
        elif too_long:
            add("Tags", "WARN", f"{len(too_long)} tag(s) over {TAG_SINGLE_MAX} characters.")
        else:
            add("Tags", "PASS", f"{len(tags)} tags, {total} of {TAGS_MAX} characters.")

    # Links
    urls = [u.rstrip(".,;") for u in URL_RE.findall(description)]
    if urls:
        insecure = [u for u in urls if u.startswith("http://")]
        if insecure:
            add("Links use https", "WARN", f"{len(insecure)} link(s) use http: " + ", ".join(insecure[:3]))
        if require_utm:
            own = [u for u in urls if require_utm.lower() in u.lower()]
            untagged = [u for u in own if "utm_" not in u.lower()]
            if untagged:
                add("Links tagged", "WARN", f"{len(untagged)} link(s) to {require_utm} have no UTM tag: " + ", ".join(untagged[:3]))
            elif own:
                add("Links tagged", "PASS", f"All {len(own)} link(s) to {require_utm} carry UTM tags.")
            else:
                add("Links tagged", "WARN", f"No links to {require_utm} found in the description.")
        else:
            add("Links", "PASS", f"{len(urls)} link(s) found.")
    else:
        add("Links", "WARN", "No links in the description.")

    # Notes to self left in text that is pasted to YouTube as written
    marked = []
    for name in PUBLISHED_SECTIONS:
        found = sorted({m.strip() for m in MARKER_RE.findall(sections.get(name, ""))})
        if found:
            marked.append(f"{name.capitalize()}: " + ", ".join(found[:3]))
    if marked:
        add("Unfinished markers", "FAIL",
            "Text that goes on YouTube still holds a note to self. " + "; ".join(marked)
            + ". Get the missing fact from the user before publishing.")

    return {
        "title": title,
        "title_chars": len(title),
        "description_chars": len(description),
        "chapters": [{"time": t, "name": n} for _, t, n in chapters],
        "hashtags": hashtags,
        "tags": tags,
        "tags_chars": tags_total_length(tags),
        "links": urls,
        "checks": checks,
        "failed": sum(1 for c in checks if c["status"] == "FAIL"),
        "warned": sum(1 for c in checks if c["status"] == "WARN"),
    }


def to_markdown(r: dict) -> str:
    lines = ["| Check | Result | Detail |", "|---|---|---|"]
    for c in r["checks"]:
        lines.append(f"| {c['check']} | {c['status']} | {c['detail'].replace('|', chr(92) + '|')} |")
    lines.append("")
    lines.append(f"{r['failed']} failed, {r['warned']} warnings.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Validate a YouTube listing against platform limits.")
    p.add_argument("file", help="listing file in markdown, or - for stdin")
    p.add_argument("--keyword", default="", help="the main search phrase")
    p.add_argument("--duration", default="", help="video length as m:ss or h:mm:ss")
    p.add_argument("--require-utm", default="", metavar="DOMAIN",
                   help="warn when links to this domain have no UTM tag")
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args = p.parse_args(argv)

    duration = None
    if args.duration:
        if not re.fullmatch(r"(?:\d{1,2}:)?\d{1,3}:\d{2}", args.duration):
            print("--duration must look like 12:34 or 1:02:03.", file=sys.stderr)
            return 2
        duration = parse_clock(args.duration)
    try:
        if args.file == "-":
            text = sys.stdin.read()
        else:
            with open(args.file, encoding="utf-8") as f:
                text = f.read()
    except OSError as e:
        print(f"Cannot read {args.file}: {e}", file=sys.stderr)
        return 2

    result = check_listing(text, args.keyword, duration, args.require_utm)
    print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else to_markdown(result))
    return 1 if result["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
