#!/usr/bin/env python3
"""Find what a YouTube channel keeps repeating, from titles and transcripts.

Three steps. The one marked (agent) is a judgment call made between scripts.

    titles        group uploads whose titles share words
                                       -> 01_title_groups.json,
                                          02_judgments.template.json
    (agent)       decide which groups promise the same answer
                                       -> 02_judgments.json
    transcripts   find passages said in more than one video
                                       -> 03_transcript_overlap.json, passages.csv
    summary       every count in one place
                                       -> 04_summary.md

Usage:
    python3 repetition.py titles --videos videos.csv --out out
    python3 repetition.py transcripts --dir transcripts --out out
    python3 repetition.py summary --out out

Standard library only. Python 3.8+. No network and no API key.
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import math
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations

# --- Titles ---
TITLE_THRESHOLD = 0.35      # pairs sharing at least this part of their words are grouped (--threshold).
                            # Just above one word in three, so one shared subject word is not enough
DESCRIPTION_CHARS = 200     # how much of each description is read: the part viewers see first
NEAR_MISS_FLOOR = 0.2       # pairs left ungrouped but at or above this are listed for a second look
MAX_NEAR_MISSES = 15        # the longest that second-look list may be

# --- Transcripts ---
MIN_PASSAGE_WORDS = 12      # shortest run of matching words that counts as a passage (--min-words)
HOUSE_SHARE = 0.6           # a passage in at least this share of transcripts is a house line (--house-share)
HOUSE_MIN_VIDEOS = 3        # and in at least this many: with two transcripts every match would qualify
START_ZONE = 0.2            # a passage centred in the first fifth of a transcript is at the start
END_ZONE = 0.8              # a passage centred in the last fifth is at the end
MIN_DISTINCT_WORDS = 3      # ignore runs of one or two words said over and over, a common caption fault

# --- Summary ---
SUMMARY_PAIRS = 10          # how many of the most-overlapping pairs the summary shows
SUMMARY_TEXT_WORDS = 40     # passages longer than this are cut short in the summary only

# Words that say nothing about a video's subject. Apostrophes are removed before matching.
STOPWORDS = set("""
a about after again all also am an and any are as at be because been before being best but by can cant could did do
does doesnt doing dont down each ever every for from get gets getting give go goes going gonna got had has have he
her here heres him his how i if ill im in into is isnt it its ive just know let lets like made make makes making me
more most much my need new no not now of off on one only or other our out over own really same she should so some
still such than that thats the their them then there these they thing things this those through to too up us use
used using very via video videos vs want was way ways we well were weve what whats when where which while who whos
why will with without wont would you youll your youre yours youve
channel episode ep official part subscribe watch
""".split())

# Header names, most reliable first. Compared in lower case with punctuation turned into spaces.
COLUMNS = {
    "id": ["video id", "videoid", "youtube id", "content", "id"],
    "url": ["url", "video url", "watch url", "link", "video link"],
    "title": ["title", "video title", "videotitle", "name", "video name"],
    "description": ["description", "video description", "description start"],
    "published": ["published at", "publishedat", "video publish time", "publish time", "publish date",
                  "published", "date published", "upload date", "uploaded", "date"],
    "views": ["views", "view count", "viewcount", "total views"],
    "channel": ["channel", "channel title", "channel name"],
}
MAP_COLUMNS = {
    "file": ["filename", "file name", "file", "transcript", "path"],
    "id": ["video id", "videoid", "youtube id", "id", "content", "url", "video url", "link"],
}
UNCLEAR_TITLES = {"private video", "deleted video", "untitled"}

URL_ID_RE = re.compile(r"(?:[?&]v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])")
LINK_RE = re.compile(r"(?:https?://|www\.)\S+", re.I)
HASHTAG_RE = re.compile(r"#[^\s#]+")
EPISODE_RE = re.compile(
    r"\bs\d+\s*e\d+\b|"
    r"\b(?:episode|ep|part|pt|lesson|chapter|session|day|week|vol|volume|no)\s*[.:#-]*\s*\d+(?:\s*(?:/|of)\s*\d+)?\b",
    re.I)
YEAR_RE = re.compile(r"(?:19|20)\d{2}")
TRAILING_NUMBER_RE = re.compile(r"(?:^|[\s\-|:(\[–—])\d+\s*[)\].!]*\s*$")

CUE_TIME = r"(?:\d{1,3}:)?\d{1,2}:\d{2}[.,]\d{1,3}"
CUE_RE = re.compile(rf"^\s*({CUE_TIME})\s*-->\s*{CUE_TIME}")
TAG_RE = re.compile(r"<[^<>\n]*>|\{\\[^{}\n]*\}")
SOUND_RE = re.compile(r"\[[^\[\]\n]{0,40}\]")
LINE_CLOCK_RE = re.compile(r"^\s*[\[(]?((?:\d{1,2}:)?\d{1,2}:\d{2})(?:[.,]\d{1,3})?[\])]?(?=\s|$)\s*[-–]?\s*")
LANGUAGE_SUFFIX_RE = re.compile(r"\.[A-Za-z]{2}(?:-[A-Za-z0-9]+)*$")
BRACKET_ID_RE = re.compile(r"\[([A-Za-z0-9_-]{11})\]$")
TRANSCRIPT_TYPES = (".txt", ".srt", ".vtt")


class InputProblem(Exception):
    """Something in the user's files stops the step. Shown on one line, exit code 2."""


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------

def read_text(path: str) -> str:
    """Read a text file saved as UTF-8, UTF-16 (some spreadsheet exports) or Windows text."""
    with open(path, "rb") as f:
        raw = f.read()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    if b"\x00" in raw:
        raise ValueError("not a text file")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def save_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def load_json(path: str):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except ValueError as e:
        raise InputProblem(f"{path} is not valid JSON: {e}")


def make_folder(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def header_key(text: str) -> str:
    return " ".join(re.sub(r"[\W_]+", " ", text.lower()).split())


def find_columns(header: list[str], wanted: dict[str, list[str]]) -> dict[str, int]:
    keys = [header_key(h) for h in header]
    found = {}
    for field, names in wanted.items():
        for name in names:
            if name in keys:
                found[field] = keys.index(name)
                break
    return found


def read_table(path: str) -> list[list[str]]:
    try:
        text = read_text(path)
    except (OSError, ValueError) as e:
        raise InputProblem(f"Cannot read {path}: {e}")
    first_line = next((line for line in text.splitlines() if line.strip()), "")
    delimiter = max(",;\t", key=first_line.count)
    try:
        return [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter) if any(c.strip() for c in r)]
    except csv.Error as e:
        raise InputProblem(f"Cannot read {path} as CSV: {e}")


def video_id_from(text: str) -> str:
    """The id inside a YouTube URL, or the text itself when it is not one."""
    text = text.strip()
    m = URL_ID_RE.search(text)
    return m.group(1) if m else text


# ---------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------

def split_words(text: str) -> list[str]:
    """Words as written. Keeps combining marks, so Bengali, Hindi and Arabic words stay whole."""
    words, current = [], []
    for ch in text:
        if ch in "'’‘":
            if current:
                current.append(ch)
            continue
        if unicodedata.category(ch)[0] in "LMN" or ch in "\u200c\u200d":
            current.append(ch)
        elif current:
            words.append("".join(current))
            current = []
    if current:
        words.append("".join(current))
    return [w for w in (w.rstrip("'’‘") for w in words) if w]


def normalise(word: str) -> str:
    word = unicodedata.normalize("NFKC", word).casefold()
    return re.sub("['’‘\u200c\u200d]", "", word)


def stem(word: str) -> str:
    """A light English stemmer: plurals, -ing, -ed and a final e. Other scripts pass through."""
    if not word.isascii() or not word.isalpha() or len(word) < 4:
        return word
    if word.endswith("ies") and len(word) > 4:
        word = word[:-3] + "y"
    elif word.endswith("ied") and len(word) > 4:
        word = word[:-3] + "y"
    elif word.endswith("s") and not word.endswith(("ss", "us", "is")):
        word = word[:-1]
    for ending in ("ing", "ed"):
        root = word[:-len(ending)]
        if word.endswith(ending) and len(root) >= 3 and re.search("[aeiouy]", root) and not word.endswith("eed"):
            if root[-1] == root[-2] and root[-1] not in "aeiouslz":
                root = root[:-1]
            word = root
            break
    if word.endswith("e") and len(word) > 3:
        word = word[:-1]
    return word


def strip_numbering(text: str, is_title: bool) -> str:
    """Remove links, hashtags and episode numbers, so a series is not matched on its numbering."""
    text = LINK_RE.sub(" ", text)
    text = EPISODE_RE.sub(" ", text)    # before hashtags, so "Lesson #3" goes as a whole
    text = HASHTAG_RE.sub(" ", text)
    if is_title:
        text = TRAILING_NUMBER_RE.sub(" ", text)
    return text


def series_name(title: str) -> str:
    """The title without its episode number. A closing year stays: a yearly remake is not an episode."""
    text = HASHTAG_RE.sub(" ", EPISODE_RE.sub(" ", title))
    m = TRAILING_NUMBER_RE.search(text)
    if m and not YEAR_RE.fullmatch(re.sub(r"\D", "", m.group())):
        text = text[:m.start()]
    return " ".join(normalise(w) for w in split_words(text))


def same_series(a: str, b: str) -> bool:
    """True when two different titles become identical once episode numbers are removed."""
    def plain(title: str) -> list[str]:
        return [normalise(w) for w in split_words(title)]
    return plain(a) != plain(b) and series_name(a) == series_name(b)


def description_start(text: str) -> str:
    if len(text) <= DESCRIPTION_CHARS:
        return text
    cut = text[:DESCRIPTION_CHARS]
    if not text[DESCRIPTION_CHARS].isspace() and re.search(r"\s", cut):
        cut = cut.rsplit(None, 1)[0]    # drop the word the cut fell inside
    return cut


def content_words(text: str, is_title: bool = True) -> dict[str, str]:
    """Stem -> the word as first written, for every word that carries meaning.

    Bare numbers and years are left out: "3 steps" and "5 tips (2026)" can answer one question.
    """
    out: dict[str, str] = {}
    for w in split_words(strip_numbering(text, is_title)):
        n = normalise(w)
        if n and n not in STOPWORDS and not n.isnumeric():
            out.setdefault(stem(n), n)
    return out


def jaccard(a: set, b: set) -> float:
    union = len(a | b)
    return len(a & b) / union if union else 0.0


# ---------------------------------------------------------------------------
# Step 1: titles
# ---------------------------------------------------------------------------

def to_int(text: str) -> int | None:
    digits = re.sub(r"[,\s]", "", text or "")
    return int(digits) if re.fullmatch(r"[0-9]+", digits) else None


def read_videos(path: str, channel: str = "") -> dict:
    """Read the upload list. Returns the videos kept and every row set aside, with the reason."""
    rows = read_table(path)
    if not rows:
        raise InputProblem(f"{path} is empty.")
    cols = find_columns(rows[0], COLUMNS)
    if "title" not in cols:
        raise InputProblem(f"No title column found in {path}. Columns seen: {', '.join(rows[0])}.")

    def cell(row: list[str], field: str) -> str:
        i = cols.get(field)
        return " ".join(row[i].split()) if i is not None and i < len(row) else ""

    if "channel" in cols:
        names = list(dict.fromkeys(cell(r, "channel") for r in rows[1:] if cell(r, "channel")))
        if channel:
            wanted = [n for n in names if n.casefold() == channel.strip().casefold()]
            if not wanted:
                raise InputProblem(f"No rows for channel '{channel}'. Channels in the file: {', '.join(names)}.")
        elif len(names) > 1:
            raise InputProblem("The file holds several channels. Choose one with --channel: " + ", ".join(names) + ".")
    elif channel:
        raise InputProblem("--channel was given, but the file has no channel column.")

    videos, set_aside, other_channels = [], [], 0
    seen_rows: dict[tuple, int] = {}
    seen_ids: dict[str, int] = {}
    for number, row in enumerate(rows[1:], start=2):
        if channel and cell(row, "channel").casefold() != channel.strip().casefold():
            other_channels += 1
            continue
        title = cell(row, "title")
        url = cell(row, "url")
        given_id = video_id_from(cell(row, "id")) or video_id_from(url)

        def aside(kind: str, reason: str) -> None:
            set_aside.append({"row": number, "video_id": given_id, "title": title, "kind": kind, "reason": reason})

        if given_id.casefold() == "total" or (not given_id and title.casefold() == "total"):
            aside("total", "totals line, not a video")
            continue
        key = tuple(c.strip() for c in row)
        if key in seen_rows:
            aside("duplicate", f"exact copy of row {seen_rows[key]}")
            continue
        seen_rows[key] = number
        if given_id and given_id in seen_ids:
            aside("duplicate", f"same video as row {seen_ids[given_id]}")
            continue
        if not title or title.casefold() in UNCLEAR_TITLES:
            aside("unclear", "no usable title")
            continue
        if given_id:
            seen_ids[given_id] = number
        videos.append({
            "video_id": given_id or f"row-{number}",
            "title": title,
            "url": url,
            "published": re.sub(r"^(\d{4}-\d{2}-\d{2})T.*$", r"\1", cell(row, "published")),
            "views": to_int(cell(row, "views")),
            "description": cell(row, "description"),
        })
    return {"videos": videos, "set_aside": set_aside, "other_channel_rows": other_channels,
            "has_ids": "id" in cols or "url" in cols, "has_descriptions": any(v["description"] for v in videos)}


def public_row(v: dict) -> dict:
    return {k: v[k] for k in ("video_id", "title", "url", "published", "views")}


def group_titles(videos: list[dict], threshold: float = TITLE_THRESHOLD) -> dict:
    """Score every pair by shared words, then join pairs at or above the threshold (single link).

    A pair's score is the higher of two overlaps: titles alone, and titles with descriptions. A
    description can then add evidence, but cannot dilute a strong title match.
    """
    title_words = [content_words(v["title"]) for v in videos]
    all_words = []
    for v, tw in zip(videos, title_words):
        merged = dict(content_words(description_start(v["description"]), is_title=False))
        merged.update(tw)
        all_words.append(merged)
    title_sets = [set(w) for w in title_words]
    all_sets = [set(w) for w in all_words]

    parent = list(range(len(videos)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def pair(i: int, j: int) -> dict:
        title_score, full_score = jaccard(title_sets[i], title_sets[j]), jaccard(all_sets[i], all_sets[j])
        return {"a": videos[i]["video_id"], "b": videos[j]["video_id"],
                "score": round(max(title_score, full_score), 3),
                "title_only_score": round(title_score, 3), "title_and_description_score": round(full_score, 3),
                "same_series": same_series(videos[i]["title"], videos[j]["title"]),
                "shared_words": sorted(all_words[i][s] for s in all_sets[i] & all_sets[j])}

    linked, near = [], []
    for i, j in combinations(range(len(videos)), 2):
        score = max(jaccard(title_sets[i], title_sets[j]), jaccard(all_sets[i], all_sets[j]))
        if score >= threshold:
            linked.append((i, j))
            parent[root(j)] = root(i)
        elif score >= NEAR_MISS_FLOOR:
            near.append((i, j, score))

    members = defaultdict(list)
    for i in range(len(videos)):
        members[root(i)].append(i)
    linked_set = set(linked)
    groups = []
    for ids in sorted((m for m in members.values() if len(m) > 1), key=lambda m: (-len(m), m[0])):
        common = set.intersection(*(all_sets[i] for i in ids))
        pairs = []
        for i, j in combinations(ids, 2):
            p = pair(i, j)
            p["linked"] = (i, j) in linked_set
            pairs.append(p)
        pairs.sort(key=lambda p: -p["score"])
        groups.append({"group": f"G{len(groups) + 1}", "videos": [public_row(videos[i]) for i in ids],
                       "same_series": all(p["same_series"] for p in pairs),
                       "words_in_all": sorted(all_words[ids[0]][s] for s in common), "pairs": pairs})

    near = [n for n in near if root(n[0]) != root(n[1])]
    near.sort(key=lambda n: (-n[2], n[0], n[1]))
    title_of = {v["video_id"]: v["title"] for v in videos}
    near_rows = []
    for n in near[:MAX_NEAR_MISSES]:
        p = pair(n[0], n[1])
        near_rows.append(dict(p, a_title=title_of[p["a"]], b_title=title_of[p["b"]]))
    return {
        "threshold": threshold,
        "groups": groups,
        "ungrouped": [public_row(videos[m[0]]) for m in members.values() if len(m) == 1],
        "near_misses": near_rows,
        "near_misses_found": len(near),
        "no_content_words": [v["video_id"] for v, s in zip(videos, all_sets) if not s],
    }


def judgment_template(groups: list[dict]) -> list[dict]:
    return [{
        "group": g["group"],
        "video_ids": [v["video_id"] for v in g["videos"]],
        "titles": [v["title"] for v in g["videos"]],
        "same_series": g["same_series"],
        "same_promise": None,
        "viewer_question": "",
        "leave_out": [],
        "note": "",
    } for g in groups]


def cmd_titles(args) -> int:
    if not 0 < args.threshold <= 1:
        raise InputProblem("--threshold must be above 0 and no more than 1.")
    data = read_videos(args.videos, args.channel)
    videos = data["videos"]
    if len(videos) < 2:
        raise InputProblem(f"Need at least two videos with titles to compare. Found {len(videos)} in {args.videos}.")
    result = group_titles(videos, args.threshold)
    result = {
        "videos_reviewed": len(videos),
        "has_descriptions": data["has_descriptions"],
        "has_ids": data["has_ids"],
        "other_channel_rows": data["other_channel_rows"],
        "set_aside": data["set_aside"],
        **result,
    }
    make_folder(args.out)
    save_json(os.path.join(args.out, "01_title_groups.json"), result)
    save_json(os.path.join(args.out, "02_judgments.template.json"), judgment_template(result["groups"]))

    kinds = Counter(s["kind"] for s in data["set_aside"])
    print(f"Videos compared: {len(videos)}. Duplicates dropped: {kinds['duplicate']}. "
          f"Unclear rows set aside: {kinds['unclear']}.")
    for s in data["set_aside"]:
        if s["kind"] != "total":
            print(f"  row {s['row']}: {s['title'] or s['video_id'] or '(blank)'}: {s['reason']}")
    if data["other_channel_rows"]:
        print(f"Rows from other channels left out: {data['other_channel_rows']}.")
    if not data["has_ids"]:
        print("No id or URL column: videos are named by row number, so transcripts cannot be matched to titles.")
    print(f"Groups at {args.threshold:g} or above: {len(result['groups'])}. "
          f"Videos in no group: {len(result['ungrouped'])}.")
    for g in result["groups"]:
        print(f"\n{g['group']}  shared by all: {', '.join(g['words_in_all']) or '(none: joined through a chain)'}"
              + ("  [numbered series]" if g["same_series"] else ""))
        for v in g["videos"]:
            print(f"  {v['video_id']}  {v['title']}")
    if result["near_misses"]:
        print(f"\nNot grouped, worth a second look ({len(result['near_misses'])} of {result['near_misses_found']}):")
        for n in result["near_misses"]:
            print(f"  {n['score']:.2f} (titles alone {n['title_only_score']:.2f}, "
                  f"with descriptions {n['title_and_description_score']:.2f})  {n['a_title']}  |  {n['b_title']}")
    print(f"\nSaved: 01_title_groups.json, 02_judgments.template.json in {args.out}")
    print("Next: copy 02_judgments.template.json to 02_judgments.json and fill it in.")
    if os.path.exists(os.path.join(args.out, "02_judgments.json")):
        print("Note: 02_judgments.json already exists and was left alone. Check it still matches these groups.")
    return 0


# ---------------------------------------------------------------------------
# Step 2: transcripts
# ---------------------------------------------------------------------------

def clock_seconds(text: str) -> float:
    seconds = 0.0
    for part in text.replace(",", ".").split(":"):
        seconds = seconds * 60 + float(part)
    return seconds


def fmt_clock(seconds: float | None) -> str:
    if seconds is None:
        return ""
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def clean_line(text: str) -> str:
    # Entities are decoded after the tags go, so an escaped "<" in speech is not read as a tag.
    return SOUND_RE.sub(" ", html.unescape(TAG_RE.sub("", text)))


def parse_cues(text: str, is_vtt: bool) -> list[tuple[float, list[str]]]:
    """(start time, text lines) for each caption cue. Drops headers, cue names, notes and settings."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if CUE_RE.match(line)]
    cues = []
    for n, i in enumerate(starts):
        last = n + 1 == len(starts)
        body = lines[i + 1:len(lines) if last else starts[n + 1]]
        if not last and body and body[-1].strip():
            # The line just above the next time line is that cue's number or name.
            named = is_vtt and len(body) > 1 and not body[-2].strip()
            if named or body[-1].strip().isdigit():
                body = body[:-1]
        kept, in_note, after_blank = [], False, False
        for line in body:
            if not line.strip():
                in_note, after_blank = False, True
                continue
            if is_vtt and after_blank and re.match(r"NOTE(\s|$)", line):
                in_note = True
            after_blank = False
            if not in_note:
                kept.append(clean_line(line))
        cues.append((clock_seconds(CUE_RE.match(lines[i]).group(1)), kept))
    return cues


def to_tokens(text: str, at: float | None) -> list[tuple[str, str, float | None]]:
    """(normalised word, word as written, start time) for each word."""
    pairs = ((normalise(w), w) for w in split_words(text))
    return [(n, w, at) for n, w in pairs if n]


def tokens_from_cues(cues: list[tuple[float, list[str]]]) -> list[tuple]:
    """Join cues, dropping the words a rolling caption repeats from the cue before."""
    out: list[tuple] = []
    previous_last_line = 0
    for at, lines in cues:
        by_line = [t for t in (to_tokens(line, at) for line in lines) if t]
        if not by_line:
            continue
        cue = [t for line in by_line for t in line]
        words = [t[0] for t in cue]
        overlap = 0
        for k in range(min(len(words), len(out)), 0, -1):
            if [t[0] for t in out[-k:]] == words[:k]:
                overlap = k
                break
        # One matching word is only a rolling repeat when it is a whole caption line.
        if overlap == 1 and len(by_line[0]) != 1 and previous_last_line != 1:
            overlap = 0
        out.extend(cue[overlap:])
        previous_last_line = len(by_line[-1])
    return out


def parse_transcript(text: str, kind: str) -> list[tuple]:
    """Words of one transcript. `kind` is .txt, .srt or .vtt; the content decides if they disagree."""
    text = text.lstrip("\ufeff")
    if any(CUE_RE.match(line) for line in text.splitlines()):
        return tokens_from_cues(parse_cues(text, kind == ".vtt" or text.startswith("WEBVTT")))
    if kind != ".txt":
        return []
    out, at = [], None
    for line in text.splitlines():
        m = LINE_CLOCK_RE.match(line)
        if m:
            at = clock_seconds(m.group(1))
            line = line[m.end():]
        out.extend(to_tokens(clean_line(line), at))
    return out


def id_from_filename(name: str) -> str:
    base = os.path.splitext(name)[0]
    base = LANGUAGE_SUFFIX_RE.sub("", base)
    m = BRACKET_ID_RE.search(base)
    return m.group(1) if m else base


def read_map(path: str) -> dict[str, str]:
    rows = read_table(path)
    if not rows:
        raise InputProblem(f"{path} is empty.")
    cols = find_columns(rows[0], MAP_COLUMNS)
    if "file" in cols and "id" in cols:
        file_col, id_col, rows = cols["file"], cols["id"], rows[1:]
    elif len(rows[0]) >= 2 and rows[0][0].strip().lower().endswith(TRANSCRIPT_TYPES):
        file_col, id_col = 0, 1     # no header line
    else:
        raise InputProblem(f"{path} needs two columns: filename and video_id.")
    out = {}
    for r in rows:
        if len(r) > max(file_col, id_col) and r[file_col].strip() and r[id_col].strip():
            out[os.path.basename(r[file_col].strip())] = video_id_from(r[id_col])
    return out


def read_folder(folder: str, name_map: dict[str, str] | None = None, min_words: int = MIN_PASSAGE_WORDS) -> dict:
    try:
        names = sorted(n for n in os.listdir(folder)
                       if not n.startswith(".") and os.path.isfile(os.path.join(folder, n)))
    except OSError as e:
        raise InputProblem(f"Cannot read the folder {folder}: {e}")
    name_map = name_map or {}
    docs, skipped, used = [], [], {}
    for name in names:
        kind = os.path.splitext(name)[1].lower()
        if kind not in TRANSCRIPT_TYPES:
            skipped.append({"file": name, "reason": "not a .txt, .srt or .vtt file"})
            continue
        vid = name_map.get(name) or name_map.get(os.path.splitext(name)[0]) or id_from_filename(name)
        if vid in used:
            skipped.append({"file": name, "reason": f"second transcript for {vid}; {used[vid]} was used"})
            continue
        try:
            tokens = parse_transcript(read_text(os.path.join(folder, name)), kind)
        except (OSError, ValueError) as e:
            skipped.append({"file": name, "reason": f"could not be read: {e}"})
            continue
        if len(tokens) < min_words:
            skipped.append({"file": name, "reason": f"only {len(tokens)} words, fewer than --min-words {min_words}"})
            continue
        used[vid] = name
        docs.append({"video_id": vid, "file": name, "tokens": tokens})
    missing = [n for n in name_map if n not in names and not any(os.path.splitext(x)[0] == n for x in names)]
    return {"docs": docs, "skipped": skipped, "map_files_missing": missing}


def shared_runs(texts: list[list], size: int, support: int) -> dict[tuple, list[tuple[int, int]]]:
    """Every run of `size` words found in at least `support` texts, with its places."""
    index = defaultdict(list)
    for d, words in enumerate(texts):
        for i in range(len(words) - size + 1):
            gram = tuple(words[i:i + size])
            if None not in gram and len(set(gram)) >= min(MIN_DISTINCT_WORDS, size):
                index[gram].append((d, i))
    return {g: places for g, places in index.items() if len({d for d, _ in places}) >= support}


def find_passages(texts: list[list], size: int, support: int) -> list[dict]:
    """Passages said in at least `support` texts, each reported once.

    Runs of `size` words are the seeds. Two neighbouring runs belong to the same passage when enough
    texts say both in a row. Growing passages this way, instead of listing every match between two
    texts, keeps one intro as one passage when automatic captions mishear a different word of it in
    each video. A text then holds only part of the passage, so each place has its own word count.
    """
    runs = shared_runs(texts, size, support)
    links = shared_runs(texts, size + 1, support)
    parent = {g: g for g in runs}

    def root(g: tuple) -> tuple:
        while parent[g] != g:
            parent[g] = parent[parent[g]]
            g = parent[g]
        return g

    for longer in links:
        left, right = longer[:-1], longer[1:]
        if left in parent and right in parent:
            parent[root(right)] = root(left)

    covered = defaultdict(lambda: defaultdict(set))     # passage -> text -> word positions
    for g, places in runs.items():
        for d, i in places:
            covered[root(g)][d].update(range(i, i + size))

    out = []
    for by_text in covered.values():
        places, longest = [], (0, 0, 0)
        for d in sorted(by_text):
            unbroken = []
            for i in sorted(by_text[d]):
                if unbroken and i == unbroken[-1][1]:
                    unbroken[-1][1] = i + 1
                else:
                    unbroken.append([i, i + 1])
            for start, end in unbroken:
                if end - start > longest[0]:
                    longest = (end - start, d, start)
                # A short gap is a misheard word or a small change, not a second telling.
                if places and places[-1]["text"] == d and start - places[-1]["end"] <= size:
                    places[-1]["end"] = end
                    places[-1]["words"] += end - start
                else:
                    places.append({"text": d, "start": start, "end": end, "words": end - start})
        out.append({"words": longest[0], "from": longest[1:], "places": places, "texts": set(by_text),
                    "covered": by_text})
    out.sort(key=lambda p: (-len(p["texts"]), -p["words"], p["from"]))
    return out


def zone(start: int, end: int, total: int) -> str:
    middle = (start + end) / 2 / total
    return "start" if middle < START_ZONE else "end" if middle >= END_ZONE else "middle"


def analyse_transcripts(docs: list[dict], min_words: int = MIN_PASSAGE_WORDS, house_share: float = HOUSE_SHARE,
                        titles: dict[str, str] | None = None) -> dict:
    titles = titles or {}
    texts = [[t[0] for t in d["tokens"]] for d in docs]
    totals = [len(t) for t in texts]
    # The small allowance keeps 0.6 of 5 at 3 despite floating-point rounding.
    house_needs = max(HOUSE_MIN_VIDEOS, math.ceil(house_share * len(docs) - 1e-9))

    # First the lines most videos share. They are cut out before looking for other repeats, because
    # teaching that follows a shared intro would otherwise be reported with the intro attached.
    found = find_passages(texts, min_words, house_needs) if house_needs <= len(docs) else []
    taken = [set() for _ in docs]
    for p in found:
        for d, positions in p["covered"].items():
            taken[d] |= positions
    rest = [[None if i in taken[d] else w for i, w in enumerate(words)] for d, words in enumerate(texts)]
    found += find_passages(rest, min_words, 2)

    house = [p for p in found if len(p["texts"]) >= house_needs]
    repeated = [p for p in found if len(p["texts"]) < house_needs]
    house_words = [set() for _ in docs]
    for p in house:
        for d, positions in p["covered"].items():
            house_words[d] |= positions

    passages = []
    for label, group in (("house line", house), ("repeated passage", repeated)):
        for p in group:
            d0, i0 = p["from"]
            passages.append({
                "passage": f"P{len(passages) + 1}",
                "label": label,
                "words": p["words"],
                "video_count": len(p["texts"]),
                "share_of_transcripts": round(len(p["texts"]) / len(docs), 3),
                "text": " ".join(t[1] for t in docs[d0]["tokens"][i0:i0 + p["words"]]),
                "places": [{
                    "video_id": docs[x["text"]]["video_id"],
                    "words_matched": x["words"],
                    "position": zone(x["start"], x["end"], totals[x["text"]]),
                    "percent_through": round(100 * x["start"] / totals[x["text"]], 1),
                    "time": fmt_clock(docs[x["text"]]["tokens"][x["start"]][2]),
                } for x in p["places"]],
            })

    runs_in = [defaultdict(list) for _ in docs]
    for gram, places in shared_runs(texts, min_words, 2).items():
        for d, i in places:
            runs_in[d][gram].append(i)

    def shared_words(x: int, y: int) -> set:
        """Positions in text x that sit inside a passage also found in text y."""
        return {i + k for g in runs_in[x].keys() & runs_in[y].keys() for i in runs_in[x][g] for k in range(min_words)}

    def percent(words: set, d: int) -> float:
        return round(100 * len(words) / totals[d], 1)

    pairs = []
    for x, y in combinations(range(len(docs)), 2):
        in_x, in_y = shared_words(x, y), shared_words(y, x)
        pairs.append({
            "a": docs[x]["video_id"], "b": docs[y]["video_id"],
            "a_percent_shared": percent(in_x, x), "b_percent_shared": percent(in_y, y),
            "a_percent_shared_without_house_lines": percent(in_x - house_words[x], x),
            "b_percent_shared_without_house_lines": percent(in_y - house_words[y], y),
        })
    pairs.sort(key=lambda p: (-pair_overlap(p), -max(p["a_percent_shared"], p["b_percent_shared"])))

    return {
        "transcripts_read": len(docs),
        "min_words": min_words,
        "house_share": house_share,
        "house_line_needs_videos": house_needs,
        "transcripts": [{"video_id": d["video_id"], "title": titles.get(d["video_id"], ""), "file": d["file"],
                         "words": totals[i]} for i, d in enumerate(docs)],
        "passages": passages,
        "pairs": pairs,
    }


def pair_overlap(p: dict) -> float:
    return max(p["a_percent_shared_without_house_lines"], p["b_percent_shared_without_house_lines"])


def title_lookup(groups: dict | None) -> dict[str, str]:
    if not groups:
        return {}
    videos = [v for g in groups["groups"] for v in g["videos"]] + groups["ungrouped"]
    return {v["video_id"]: v["title"] for v in videos}


def cmd_transcripts(args) -> int:
    if args.min_words < 4:
        raise InputProblem("--min-words must be at least 4. Shorter runs match by chance.")
    if not 0 < args.house_share <= 1:
        raise InputProblem("--house-share must be above 0 and no more than 1.")
    data = read_folder(args.dir, read_map(args.map) if args.map else None, args.min_words)
    docs = data["docs"]
    if len(docs) < 2:
        reasons = "; ".join(f"{s['file']}: {s['reason']}" for s in data["skipped"][:3])
        raise InputProblem(f"Need at least two readable transcripts. Found {len(docs)} in {args.dir}."
                           + (f" Set aside: {reasons}." if reasons else ""))
    groups_path = os.path.join(args.out, "01_title_groups.json")
    titles = title_lookup(load_json(groups_path)) if os.path.exists(groups_path) else {}
    result = analyse_transcripts(docs, args.min_words, args.house_share, titles)
    result["files_set_aside"] = data["skipped"]
    result["map_files_missing"] = data["map_files_missing"]
    result["not_in_upload_list"] = [d["video_id"] for d in docs if titles and d["video_id"] not in titles]

    make_folder(args.out)
    save_json(os.path.join(args.out, "03_transcript_overlap.json"), result)
    with open(os.path.join(args.out, "passages.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["passage", "label", "words", "video_count", "video_id", "title", "words_matched",
                    "position", "percent_through", "time", "text"])
        for p in result["passages"]:
            for place in p["places"]:
                w.writerow([p["passage"], p["label"], p["words"], p["video_count"], place["video_id"],
                            titles.get(place["video_id"], ""), place["words_matched"], place["position"],
                            place["percent_through"], place["time"], p["text"]])

    labels = Counter(p["label"] for p in result["passages"])
    print(f"Transcripts read: {len(docs)}. Files set aside: {len(data['skipped'])}.")
    for s in data["skipped"]:
        print(f"  {s['file']}: {s['reason']}")
    for name in data["map_files_missing"]:
        print(f"  {name}: named in the map but not in the folder")
    if result["not_in_upload_list"]:
        print("Not in the upload list: " + ", ".join(result["not_in_upload_list"]))
    print(f"House lines (in {result['house_line_needs_videos']} or more transcripts): {labels['house line']}. "
          f"Repeated passages: {labels['repeated passage']}.")
    if len(docs) < HOUSE_MIN_VIDEOS:
        print(f"With fewer than {HOUSE_MIN_VIDEOS} transcripts nothing can be called a house line. "
              "Judge a shared intro or sign-off by its place in the video.")
    for p in result["passages"][:SUMMARY_PAIRS]:
        where = ", ".join(sorted({x["position"] for x in p["places"]}))
        print(f"  {p['passage']}  {p['label']}, {p['words']} words, {p['video_count']} videos, {where}: "
              f"{shorten(p['text'], 12)}")
    print(f"\nSaved: 03_transcript_overlap.json, passages.csv in {args.out}")
    return 0


# ---------------------------------------------------------------------------
# Step 3: summary
# ---------------------------------------------------------------------------

def shorten(text: str, words: int) -> str:
    parts = text.split()
    return text if len(parts) <= words else " ".join(parts[:words]) + " ..."


def as_answer(value) -> bool | None:
    if isinstance(value, bool):
        return value
    text = str(value or "").strip().lower()
    return True if text in ("true", "yes") else False if text in ("false", "no") else None


def read_judgments(groups: dict, rows) -> dict:
    """Match the agent's rows to the groups. Rows that no longer fit are reported, not guessed at."""
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise InputProblem("02_judgments.json must be a list of rows, like the template.")
    known = title_lookup(groups)
    by_id = {g["group"]: [v["video_id"] for v in g["videos"]] for g in groups["groups"]}
    confirmed, rejected, problems, answered = [], [], [], set()
    for r in rows:
        name = str(r.get("group") or "(no name)")
        ids, leave_out = r.get("video_ids") or [], r.get("leave_out") or []
        if not isinstance(ids, list) or not isinstance(leave_out, list):
            problems.append(f"{name}: video_ids and leave_out must be lists")
            continue
        ids, leave_out = list(dict.fromkeys(map(str, ids))), set(map(str, leave_out))
        if name in answered:
            problems.append(f"{name}: appears twice; the first row was used")
            continue
        if name in by_id:
            if set(ids) != set(by_id[name]):
                problems.append(f"{name}: its videos differ from the current group, so the row was ignored")
                continue
        elif not name.lower().startswith("added"):
            problems.append(f"{name}: no such group")
            continue
        elif not all(i in known for i in ids):
            problems.append(f"{name}: names a video that is not in the upload list")
            continue
        answer = as_answer(r.get("same_promise"))
        if answer is None:
            if name not in by_id:
                problems.append(f"{name}: same_promise is not filled in")
            continue
        kept = [i for i in ids if i not in leave_out]
        if answer and len(kept) < 2:
            problems.append(f"{name}: marked as the same promise with fewer than two videos left in it")
            continue
        answered.add(name)
        row = {"group": name, "video_ids": kept, "left_out": [i for i in ids if i in leave_out],
               "viewer_question": str(r.get("viewer_question") or ""), "note": str(r.get("note") or "")}
        (confirmed if answer else rejected).append(row)
    return {"confirmed": confirmed, "rejected": rejected, "problems": problems,
            "waiting": [g for g in by_id if g not in answered]}


def cell_text(text) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def percent_text(value: float) -> str:
    return f"{value:g}%"


def pair_rows(pairs: list[dict], name) -> list[str]:
    lines = ["| Video A | Video B | A shared | B shared | A without house lines | B without house lines |",
             "|---|---|---|---|---|---|"]
    for p in pairs:
        lines.append(f"| {name(p['a'])} | {name(p['b'])} | {percent_text(p['a_percent_shared'])} | "
                     f"{percent_text(p['b_percent_shared'])} | "
                     f"{percent_text(p['a_percent_shared_without_house_lines'])} | "
                     f"{percent_text(p['b_percent_shared_without_house_lines'])} |")
    return lines


def passage_lines(passages: list[dict], name) -> list[str]:
    lines = []
    for p in passages:
        lines.append(f"- **{p['passage']}**, {p['words']} words, {p['video_count']} videos: "
                     f"\"{shorten(p['text'], SUMMARY_TEXT_WORDS)}\"")
        for x in p["places"]:
            when = f" at {x['time']}" if x["time"] else ""
            lines.append(f"  - {name(x['video_id'])}: {x['position']}{when} ({x['percent_through']:g}% through)"
                         + (f", {x['words_matched']} of the words" if x["words_matched"] < p["words"] else ""))
    return lines


def build_summary(groups: dict | None, judged: dict | None, overlap: dict | None) -> str:
    titles = {t["video_id"]: t["title"] for t in overlap["transcripts"]} if overlap else {}
    titles.update(title_lookup(groups))

    def name(vid: str) -> str:
        title = titles.get(vid)
        return cell_text(f"{title} ({vid})" if title else vid)

    passages = overlap["passages"] if overlap else []
    house = [p for p in passages if p["label"] == "house line"]
    repeated = [p for p in passages if p["label"] == "repeated passage"]
    lines = ["# Repetition summary", "", "Counts written by the script. Quote these figures in the report.", "",
             "| Measure | Count |", "|---|---|"]
    if groups:
        kinds = Counter(s["kind"] for s in groups["set_aside"])
        lines += [f"| Videos reviewed by title | {groups['videos_reviewed']} |",
                  f"| Duplicate rows dropped | {kinds['duplicate']} |",
                  f"| Unclear rows set aside | {kinds['unclear']} |",
                  f"| Groups with similar titles | {len(groups['groups'])} |",
                  f"| Of these, numbered series | {sum(g['same_series'] for g in groups['groups'])} |"]
        if judged:
            in_confirmed = {i for c in judged["confirmed"] for i in c["video_ids"]}
            lines += [f"| Groups confirmed as the same promise | {len(judged['confirmed'])} |",
                      f"| Videos in confirmed groups | {len(in_confirmed)} |",
                      f"| Groups judged not a repeat | {len(judged['rejected'])} |",
                      f"| Groups not judged yet | {len(judged['waiting'])} |"]
        else:
            lines.append("| Groups confirmed as the same promise | not judged yet |")
    else:
        lines.append("| Videos reviewed by title | titles step not run |")
    if overlap:
        lines += [f"| Transcripts read | {overlap['transcripts_read']} |",
                  f"| Transcript files set aside | {len(overlap['files_set_aside'])} |",
                  f"| House lines | {len(house)} |",
                  f"| House lines found in the middle of a video | "
                  f"{sum(any(x['position'] == 'middle' for x in p['places']) for p in house)} |",
                  f"| Repeated passages | {len(repeated)} |"]
    else:
        lines.append("| Transcripts read | transcripts step not run |")

    if judged and judged["problems"]:
        lines += ["", "## Judgment rows to fix", ""] + [f"- {cell_text(p)}" for p in judged["problems"]]
    if judged and judged["waiting"]:
        lines += ["", "Not judged yet: " + ", ".join(judged["waiting"]) + "."]

    if judged and overlap:
        read = {t["video_id"] for t in overlap["transcripts"]}
        both = []
        for c in judged["confirmed"]:
            ids = set(c["video_ids"])
            both += [p for p in overlap["pairs"] if p["a"] in ids and p["b"] in ids and p not in both]
        same = [p for p in both if p["a_percent_shared"] or p["b_percent_shared"]]
        lines += ["", "## Same promise and same words", ""]
        if same:
            lines += pair_rows(sorted(same, key=lambda p: -pair_overlap(p)), name)
        else:
            lines.append("No pair in a confirmed group shares a passage.")
        lines += ["", f"Pairs in confirmed groups with both transcripts read: {len(both)}. "
                      f"Of these, {len(same)} share at least one passage."]
        unread = sorted({i for c in judged["confirmed"] for i in c["video_ids"]} - read)
        if unread:
            lines += ["", "In a confirmed group, but no transcript to check: " + "; ".join(map(name, unread)) + "."]

    if judged and judged["confirmed"]:
        rows = {v["video_id"]: v for g in groups["groups"] for v in g["videos"]}
        rows.update({v["video_id"]: v for v in groups["ungrouped"]})
        lines += ["", "## Confirmed as the same promise", ""]
        for c in judged["confirmed"]:
            lines.append(f"- **{c['group']}**: {cell_text(c['viewer_question']) or '(no question written)'}")
            for i in c["video_ids"]:
                v = rows[i]
                facts = [v["published"]] if v["published"] else []
                facts += [f"{v['views']:,} views"] if v["views"] is not None else []
                lines.append(f"  - {name(i)}" + (f", {', '.join(facts)}" if facts else ""))
    if house:
        lines += ["", "## House lines", ""] + passage_lines(house, name)
    if repeated:
        lines += ["", "## Repeated passages", ""] + passage_lines(repeated, name)
    if overlap:
        shared = [p for p in overlap["pairs"] if p["a_percent_shared"] or p["b_percent_shared"]]
        lines += ["", "## Pairs with the most overlap", ""]
        if shared:
            lines += pair_rows(shared[:SUMMARY_PAIRS], name)
            lines += ["", f"Showing {min(len(shared), SUMMARY_PAIRS)} of {len(shared)} pairs that share a passage, "
                          f"out of {len(overlap['pairs'])} pairs compared. Each figure is the share of that video's own "
                          "words. Order: largest overlap once house lines are left out."]
        else:
            lines.append(f"No passage of {overlap['min_words']} or more words appears in two transcripts.")
    aside = [s for s in groups["set_aside"] if s["kind"] != "total"] if groups else []
    files = overlap["files_set_aside"] if overlap else []
    if aside or files:
        lines += ["", "## Set aside", ""]
        lines += [f"- Upload list row {s['row']}, {cell_text(s['title'] or s['video_id'] or '(blank)')}: {s['reason']}"
                  for s in aside]
        lines += [f"- {cell_text(s['file'])}: {cell_text(s['reason'])}" for s in files]
    return "\n".join(lines) + "\n"


def cmd_summary(args) -> int:
    def load(name: str):
        path = os.path.join(args.out, name)
        return load_json(path) if os.path.exists(path) else None

    groups, overlap = load("01_title_groups.json"), load("03_transcript_overlap.json")
    if groups is None and overlap is None:
        raise InputProblem(f"Nothing to summarise in {args.out}. Run titles or transcripts first.")
    rows = load("02_judgments.json") if groups else None
    judged = read_judgments(groups, rows) if rows is not None else None
    summary = build_summary(groups, judged, overlap)
    with open(os.path.join(args.out, "04_summary.md"), "w", encoding="utf-8") as f:
        f.write(summary)
    print(summary)
    if groups and judged is None:
        print("No 02_judgments.json found: no group counts as confirmed yet.")
    print(f"Saved: 04_summary.md in {args.out}")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Find what a YouTube channel repeats in its titles and transcripts.")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("titles", help="group uploads whose titles and descriptions share words")
    s.add_argument("--videos", required=True, metavar="FILE", help="CSV of the channel's uploads")
    s.add_argument("--channel", default="", help="read only this channel, when the file holds several")
    s.add_argument("--threshold", type=float, default=TITLE_THRESHOLD,
                   help=f"share of words two videos must have in common to be grouped (default {TITLE_THRESHOLD})")
    s.add_argument("--out", required=True, help="folder for this run's files")
    s.set_defaults(func=cmd_titles)

    s = sub.add_parser("transcripts", help="find passages said in more than one video")
    s.add_argument("--dir", required=True, metavar="FOLDER", help="folder of .txt, .srt or .vtt files")
    s.add_argument("--map", default="", metavar="FILE", help="CSV of filename and video_id, if files are not named by id")
    s.add_argument("--min-words", type=int, default=MIN_PASSAGE_WORDS,
                   help=f"shortest passage to report (default {MIN_PASSAGE_WORDS})")
    s.add_argument("--house-share", type=float, default=HOUSE_SHARE,
                   help=f"share of transcripts that makes a passage a house line (default {HOUSE_SHARE})")
    s.add_argument("--out", required=True, help="the same folder as the titles step")
    s.set_defaults(func=cmd_transcripts)

    s = sub.add_parser("summary", help="write every count to 04_summary.md")
    s.add_argument("--out", required=True, help="the same folder as the other steps")
    s.set_defaults(func=cmd_summary)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except InputProblem as e:
        print(" ".join(str(e).split()), file=sys.stderr)
    except OSError as e:
        print(f"File problem: {e}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
