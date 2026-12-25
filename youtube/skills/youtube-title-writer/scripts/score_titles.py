#!/usr/bin/env python3
"""Mechanical checks for YouTube title candidates.

Reads titles one per line from a file (or stdin) and reports the things that
are tedious and error-prone to count by eye: length, whether the search phrase
sits in the first 40 characters, shouting, hype words, words repeated from the
thumbnail, and near-duplicate candidates.

It does not judge clarity, pull or truthfulness. Those need a reader.

Usage:
    python3 score_titles.py titles.txt
    python3 score_titles.py titles.txt --keyword "podcast editing" --thumb-text "20 MIN EDIT"
    cat titles.txt | python3 score_titles.py - --json

Standard library only. Python 3.8+.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

MAX_CHARS = 100        # YouTube rejects longer titles
LONG_CHARS = 70        # likely cut short on most surfaces
GOOD_CHARS = 60        # comfortable on most surfaces
FRONT_CHARS = 40       # what survives the tightest truncation

HYPE_WORDS = [
    "ultimate", "insane", "crazy", "amazing", "incredible", "unbelievable",
    "mind-blowing", "mind blowing", "shocking", "game-changer", "game changer",
    "you won't believe", "you wont believe", "must see", "must-see", "epic",
    "literally", "life-changing", "life changing", "secret", "secrets",
]

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "to", "of", "in", "on", "for", "with",
    "your", "you", "my", "our", "is", "are", "it", "this", "that", "how", "why",
    "what", "from", "at", "by", "vs", "be", "do", "i", "we",
}

WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’\-]*")
LIST_PREFIX_RE = re.compile(r"^\s*(?:\d+[.)]\s+|[-*•]\s+)")


def read_titles(text: str) -> list[str]:
    """One title per line. Skips blanks and # comments, strips list markers."""
    titles = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        line = LIST_PREFIX_RE.sub("", line).strip()
        # Strip wrapping quotes or bold markers people paste in.
        line = line.strip("*").strip()
        if len(line) >= 2 and line[0] in "\"“'" and line[-1] in "\"”'":
            line = line[1:-1].strip()
        if line:
            titles.append(line)
    return titles


def content_words(text: str) -> list[str]:
    return [w.lower() for w in WORD_RE.findall(text) if w.lower() not in STOPWORDS]


def stem(word: str) -> str:
    """Rough stem so two forms of one word agree: 'editing' and 'edit', 'descaling'
    and 'descale', 'machines' and 'machine', 'running' and 'run'.

    It is not a real stemmer. It only has to give the same result for the forms a
    title and a search phrase are likely to use.
    """
    w = word.lower()
    for suffix in ("ing", "ers", "er", "ed", "es", "s"):
        if suffix == "s" and w.endswith("ss"):
            break                       # 'class' keeps its ending
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            w = w[: -len(suffix)]
            break
    if w.endswith("e") and len(w) >= 4:
        w = w[:-1]                      # 'descale' meets 'descal(ing)'
    if len(w) >= 4 and w[-1] == w[-2] and w[-1] not in "aeiouls":
        w = w[:-1]                      # 'runn(ing)' meets 'run'
    return w


def keyword_position(title: str, keyword: str) -> str:
    """Where the search phrase sits.

    front     exact phrase, inside the first 40 characters
    later     exact phrase, but it ends after the first 40 characters
    variant   every word of the phrase appears near the front in another form
              or order ("Edit a Podcast" for "podcast editing")
    scattered the words appear, but not all near the front
    missing   at least one word of the phrase is absent
    """
    if not keyword:
        return "n/a"
    t, k = title.lower(), keyword.lower().strip()
    idx = t.find(k)
    if idx != -1:
        return "front" if idx + len(k) <= FRONT_CHARS else "later"
    kw_stems = [stem(w) for w in WORD_RE.findall(k) if w.lower() not in STOPWORDS]
    if not kw_stems:
        return "missing"
    all_stems = {stem(w) for w in WORD_RE.findall(title)}
    if not all(s in all_stems for s in kw_stems):
        return "missing"
    front_stems = {stem(w) for w in WORD_RE.findall(title[:FRONT_CHARS + 10])}
    return "variant" if all(s in front_stems for s in kw_stems) else "scattered"


def check_title(title: str, keyword: str = "", thumb_text: str = "") -> dict:
    words = WORD_RE.findall(title)
    chars = len(title)
    flags: list[str] = []

    if chars > MAX_CHARS:
        flags.append(f"over {MAX_CHARS} chars: YouTube will reject it")
    elif chars > LONG_CHARS:
        flags.append(f"over {LONG_CHARS} chars: likely cut short")

    letters = [c for c in title if c.isalpha()]
    caps_words = [w for w in words if len(w) >= 2 and w.isupper() and any(c.isalpha() for c in w)]
    if letters and all(c.isupper() for c in letters) and len(letters) > 4:
        flags.append("all capitals")
    elif len(caps_words) > 2:
        flags.append(f"{len(caps_words)} capitalised words")

    if title.count("!") > 1 or "?!" in title or "!?" in title or "??" in title:
        flags.append("stacked punctuation")

    lowered = title.lower()
    hype = sorted({h for h in HYPE_WORDS if re.search(r"(?<![a-z])" + re.escape(h) + r"(?![a-z])", lowered)})
    if hype:
        flags.append("hype: " + ", ".join(hype))

    kw_pos = keyword_position(title, keyword)
    if kw_pos == "later":
        flags.append(f"search phrase starts after the first {FRONT_CHARS} chars")
    elif kw_pos == "scattered":
        flags.append("search phrase words present but not all near the front")
    elif kw_pos == "missing":
        flags.append("search phrase missing")

    repeated = []
    if thumb_text:
        thumb = set(content_words(thumb_text))
        repeated = sorted(set(content_words(title)) & thumb)
        if repeated:
            flags.append("repeats thumbnail: " + ", ".join(repeated))

    # Mechanics score, 0 to 2. Start at 2 and take a point for each problem class.
    mechanics = 2
    if chars > MAX_CHARS:
        mechanics = 0
    else:
        if chars > LONG_CHARS:
            mechanics -= 1
        if kw_pos in ("later", "scattered", "missing"):
            mechanics -= 1
        if any(f.startswith(("all capitals", "hype", "stacked")) or "capitalised words" in f for f in flags):
            mechanics -= 1
        mechanics = max(mechanics, 0)

    return {
        "title": title,
        "chars": chars,
        "words": len(words),
        "length_band": (
            "invalid" if chars > MAX_CHARS else
            "long" if chars > LONG_CHARS else
            "ok" if chars > GOOD_CHARS else "good"
        ),
        "first_40": title[:FRONT_CHARS],
        "keyword": kw_pos,
        "has_number": bool(re.search(r"\d", title)),
        "repeats_thumbnail": repeated,
        "mechanics": mechanics,
        "flags": flags,
    }


def mark_near_duplicates(results: list[dict], keyword: str = "") -> None:
    """Flag candidates that repeat an earlier candidate's idea.

    With no search phrase: two titles that open with the same three content words.
    With a search phrase: search-led titles are meant to share the phrase, so the
    phrase's words are set aside and the next two content words are compared.
    """
    kw_stems = {stem(w) for w in content_words(keyword)} if keyword else set()
    take = 2 if kw_stems else 3
    seen: dict[tuple, int] = {}
    for i, r in enumerate(results):
        words = [w for w in content_words(r["title"]) if stem(w) not in kw_stems]
        key = tuple(stem(w) for w in words[:take])
        if len(key) < take:
            continue
        if key in seen:
            what = "same angle as" if kw_stems else "opens like"
            r["flags"].append(f"{what} #{seen[key] + 1}: vary the idea")
        else:
            seen[key] = i


def score_titles(titles: list[str], keyword: str = "", thumb_text: str = "") -> list[dict]:
    results = [check_title(t, keyword, thumb_text) for t in titles]
    mark_near_duplicates(results, keyword)
    return results


def to_markdown(results: list[dict]) -> str:
    lines = [
        "| # | Title | Chars | Search phrase | Mechanics /2 | Flags |",
        "|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(results, 1):
        title = r["title"].replace("|", "\\|")
        flags = "; ".join(r["flags"]) if r["flags"] else "none"
        lines.append(f"| {i} | {title} | {r['chars']} | {r['keyword']} | {r['mechanics']} | {flags} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Mechanical checks for YouTube title candidates.")
    p.add_argument("file", help="text file with one title per line, or - for stdin")
    p.add_argument("--keyword", default="", help="the search phrase the video answers")
    p.add_argument("--thumb-text", default="", help="words planned for the thumbnail")
    p.add_argument("--json", action="store_true", help="print JSON instead of a table")
    args = p.parse_args(argv)

    try:
        text = sys.stdin.read() if args.file == "-" else open(args.file, encoding="utf-8").read()
    except OSError as e:
        print(f"Cannot read {args.file}: {e}", file=sys.stderr)
        return 2

    titles = read_titles(text)
    if not titles:
        print("No titles found. Put one title per line.", file=sys.stderr)
        return 2

    results = score_titles(titles, args.keyword, args.thumb_text)
    print(json.dumps(results, indent=2, ensure_ascii=False) if args.json else to_markdown(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
