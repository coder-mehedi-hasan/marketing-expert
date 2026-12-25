#!/usr/bin/env python3
"""Blog audit: the facts, the search traffic and one decision for every post on a blog.

Three steps. The agent reads and decides between the second and the third.

  1. crawl      Read the blog, politely, with sitecrawl.py      -> 01_crawl.json and three CSV files
  2. inventory  Sort pages into posts and other pages, count, join the user's
                own exports, raise flags and suggest one action for each post
                                        -> 02_inventory.json, 02_summary.md, posts.csv,
                                           other-pages.csv, 03_decisions.template.json
  3. finalize   Check the filled 03_decisions.json and write the final sheet
                                        -> blog-audit.csv, redirects.csv, 04_summary.json, 04_summary.md

Usage:
    python3 blog_audit.py crawl --url https://example.com/blog/ --out blog-audit-out
    python3 blog_audit.py inventory --out blog-audit-out --gsc-pages Pages.csv
    python3 blog_audit.py finalize --out blog-audit-out

The suggestions are rules with numbers behind them. They pick posts to look at;
they do not know whether a post is any good.

Standard library only. Python 3.8+. No key needed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
from collections import Counter
from datetime import date
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sitecrawl  # noqa: E402
from gscexport import (  # noqa: E402
    ANALYTICS_COUNTS, LINK_COUNTS, InputProblem, Site, combine, join_pages, period_numbers, read_counts_export,
    read_pages_export, read_queries_export)

TOOL = "content-blog-audit"

# Everything below is a rule of thumb. No search engine publishes these numbers.
MIN_POST_WORDS = 120            # a page with a date, or in the blog's folder, needs this many main words to be a post
THIN_WORDS = 300                # fewer main words than this: worth a look. Google says it has no preferred word count
STALE_DAYS = 730                # last touched more than this many days ago
NEW_POST_DAYS = 90              # a post younger than this is never suggested for removal: too early to judge
MIN_BODY_LINKS_IN = 2           # fewer pages than this linking from their own text: weakly linked
TITLE_LENGTH_HINT = 60          # characters. Google sets no limit and cuts titles to fit the screen
LONG_SENTENCE_WORDS = 25        # a sentence with more words than this counts as long
HARD_SENTENCE_WORDS = 25        # an average sentence longer than this is flagged
MIN_PROSE_WORDS = 8             # a line without a full stop needs this many words to be read as a paragraph
NEAR_DUPLICATE = 0.6            # estimated overlap of 5-word runs at which two texts are near duplicates
SHINGLE_WORDS = 5               # length of those runs
SKETCH_SIZE = 64                # hashes kept for one text. More is slower and more exact
TITLE_OVERLAP = 0.5             # share of title words two posts have in common
MIN_SHARED_WORDS = 2            # and at least this many of them
SHARED_QUERY_MIN_IMPRESSIONS = 10   # impressions each post needs on a query for the query to count as shared
DECLINE_SHARE = 0.25            # clicks fell (or rose) by at least this share
DECLINE_MIN_CLICKS = 10         # and by at least this many clicks, so small numbers do not raise the flag
STRIKING_FROM, STRIKING_TO = 8, 20  # average position: near the top, but not yet well up the first page
STRIKING_MIN_IMPRESSIONS = 100
REFRESH_MIN_IMPRESSIONS = 50    # an old post needs this many impressions before a refresh is suggested
CTR_MIN_IMPRESSIONS = 200       # fewer impressions than this and a CTR is mostly chance
CTR_SHARE_OF_MEDIAN = 0.5       # flagged under this share of the median of the blog's own posts
CTR_MIN_POSTS = 5               # posts a position band needs before its median is used
CTR_BANDS = ((1, 3), (4, 10), (11, 20))     # average position, rounded to a whole number
TOP_SHARE = 0.1                 # the top posts by clicks, rounded up, at least one
TOP_QUERIES = 5                 # queries kept for one post
EMPTY_PAGE_WORDS = 50           # a page with fewer main words than this may be built by JavaScript
EMPTY_PAGE_SHARE = 0.5          # share of such pages at which the audit warns
FEW_POSTS_SHARE = 0.5           # a short export that holds fewer of the posts than this may have been filtered
SITE_NAME_SHARE, SITE_NAME_MIN_PAGES = 0.5, 3   # a title piece on this many pages is the site's name
SAMPLE_CHARS = 300              # characters of text kept for each post
LIST_SHOWN = 20                 # rows of one list shown in the Markdown summaries
LARGE_GROUP = 8                 # a topic group this large is usually a series, not a set of rivals

ACTIONS = ("keep", "refresh", "expand", "retitle", "merge", "remove", "review")
ACTION_ORDER = ("refresh", "expand", "retitle", "merge", "remove", "review", "keep")    # order of the final sheet
ARTICLE_TYPES = sitecrawl.WRITTEN_WORK_TYPES
LISTING_SEGMENTS = frozenset("category categories tag tags author authors topic topics archive".split())
# External sites often answer a script this way and a reader normally, so it proves nothing about the link.
REFUSED_STATUSES = (401, 403, 405, 429, 999)

INVENTORY_FILE, TEMPLATE_FILE, DECISIONS_FILE = "02_inventory.json", "03_decisions.template.json", "03_decisions.json"

HOW_TO_FILL = (
    "Copy to 03_decisions.json. For each post set action to one of: keep, refresh, expand, retitle, merge, remove, "
    "review. Set merge_into to the URL of a post you keep when the action is merge, and redirect_to when the action "
    "is remove and a better page exists. A remove with no redirect_to needs a note saying why no page fits. Write one "
    "sentence in note saying why. Set priority to 1, 2 or 3.")

POST_COLUMNS = [
    "url", "title", "suggested", "suggested_merge_into", "reasons", "flags", "fixes", "clicks", "clicks_previous",
    "clicks_change", "clicks_change_pct", "impressions", "impressions_previous", "impressions_change", "ctr",
    "position", "position_previous", "position_change", "traffic_known", "views", "conversions", "external_links",
    "linking_sites", "top_queries", "published", "modified", "last_touched", "last_touched_source", "age_days",
    "days_since_touched", "author", "words", "h2", "h3", "images", "images_without_alt", "videos", "links_out_internal",
    "links_out_external", "broken_links_out", "redirected_links_out", "links_in", "links_in_from_posts",
    "links_in_from_listings", "links_in_from_other", "body_links_in", "anchor_texts", "title_length", "h1",
    "meta_description", "meta_description_length", "schema_types", "canonical", "canonical_target", "indexable",
    "not_indexable_reason", "in_sitemap", "click_depth", "sentences", "words_per_sentence", "long_sentence_share",
    "words_per_paragraph", "flesch_estimate", "year_in_title", "topic_group", "text_start"]
OTHER_COLUMNS = ["url", "kind", "kind_reason", "status", "title", "words", "links_in", "clicks", "looks_like_a_post"]
FINAL_COLUMNS = [
    "url", "title", "action", "priority", "merge_into", "redirect_to", "note", "suggested", "changed", "clicks",
    "clicks_previous", "clicks_change", "clicks_change_pct", "impressions", "ctr", "position", "traffic_known", "views",
    "conversions", "external_links", "linking_sites", "published", "last_touched", "days_since_touched", "words",
    "links_in", "body_links_in", "indexable", "topic_group", "flags", "fixes"]
REDIRECT_COLUMNS = ["old_url", "new_url", "reason"]


# ---------------------------------------------------------------------------
# Files and small helpers
# ---------------------------------------------------------------------------

def load_json(path: str, hint: str):
    """Read a JSON file, or stop with a reason and what to do about it."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except OSError as e:
        raise InputProblem(f"Cannot read {path}: {e.strerror}. {hint}") from None
    except ValueError as e:
        raise InputProblem(f"{path} is not valid JSON: {e}. {hint}") from None


def save_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8", errors="replace") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def save_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", errors="replace") as f:
        f.write(text)


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    return "; ".join(map(str, value)) if isinstance(value, list) else value


def save_csv(path: str, rows, columns: list[str], for_excel: bool = True) -> None:
    """`for_excel` adds the mark that makes Excel read accents correctly."""
    encoding = "utf-8-sig" if for_excel else "utf-8"
    with open(path, "w", encoding=encoding, errors="replace", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows([_cell(row.get(column)) for column in columns] for row in rows)


def many(n, one: str, more: str | None = None) -> str:
    """"1 post", "1,200 posts"."""
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def percent(share: float, digits: int = 0) -> str:
    return f"{share * 100:.{digits}f}%"


def md(text) -> str:
    """Text that cannot break a Markdown table."""
    return sitecrawl.collapse(str("" if text is None else text)).replace("|", "\\|")


def md_table(headers: list[str], rows: list[list]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    return lines + ["| " + " | ".join(md(c) for c in row) + " |" for row in rows]


# ---------------------------------------------------------------------------
# Step 1: crawl
# ---------------------------------------------------------------------------

def section_of(url: str) -> str | None:
    """The folder of the start URL: "/blog" for /blog, /blog/ and /blog/index.html. None for the site root."""
    path = urlsplit(url).path
    last = path.rsplit("/", 1)[-1]
    if "." in last:
        path = path[:-len(last)]
    return path.rstrip("/") or None


def section_pattern(section: str) -> str:
    """Matches the folder itself and everything under it, on any host the crawl may be sent to."""
    return r"^https?://[^/?#]+" + re.escape(section) + r"(?:[/?]|$)"


def empty_page_share(crawl: dict) -> tuple[int, int]:
    """(HTML pages with hardly any main words, all HTML pages)."""
    words = [r["page"]["main"]["word_count"] for r in crawl["pages"] if r["page"]]
    return sum(w < EMPTY_PAGE_WORDS for w in words), len(words)


def cmd_crawl(args, fetch, sleep) -> int:
    args.keep_text = True
    args.assets = args.check_assets
    section = None if args.whole_site else section_of(sitecrawl.start_url_from(args.url))
    if section:
        args.include = args.include + [section_pattern(section)]
        print(f"Only URLs under {section}/ are fetched. Posts that live outside it will be missed: "
              "use --whole-site to read the whole site.")
    result = sitecrawl.crawl_from_args(args, fetch=fetch, sleep=sleep)
    if section:
        landed = result["start_chain"][-1]["url"] if result["start_chain"] else ""
        if landed and not re.search(section_pattern(section), landed):
            print(f"Warning: the start URL redirects to {landed}, outside {section}/, so almost nothing was read. "
                  "Start again from that address.")
        outside = [n["url"] for n in result["not_fetched"] if n["reason"] == "excluded"]
        if outside:
            print(f"Left out because they are not under {section}/: {many(len(outside), 'URL')}, such as "
                  + ", ".join(outside[:3]))
    empty, pages = empty_page_share(result)
    print(f"Pages with under {EMPTY_PAGE_WORDS} words of main content: {empty} of {pages}.")
    if pages and empty / pages >= EMPTY_PAGE_SHARE:
        print("Warning: most pages look empty. The blog may be built with JavaScript, which this crawler does not run.")
    return 0


# ---------------------------------------------------------------------------
# Which pages are posts
# ---------------------------------------------------------------------------

def _compile(pattern: str | None, option: str):
    if not pattern:
        return None
    try:
        return re.compile(pattern)
    except re.error as e:
        raise InputProblem(f"{option}: {pattern} is not a valid regular expression ({e}).") from None


def crawled_section(crawl: dict) -> str | None:
    """The folder the crawl was limited to, such as "/blog". None when it read the whole site."""
    section = section_of(crawl["meta"]["start_url"])
    return section if section and section_pattern(section) in crawl["meta"]["settings"]["include"] else None


def kind_of(record: dict, start_urls: set[str], post_re, not_post_re, section: str | None = None) -> tuple[str, str]:
    """(kind, the reason in plain words). `section` is the blog's folder, when only that was crawled."""
    url, page = record["url"], record["page"]
    if page is None:
        if record["redirect_to"]:
            return "not_a_page", f"redirects to {record['redirect_to']}"
        if record["error"]:
            return "not_a_page", f"could not be read ({record['error']})"
        if not 200 <= record["status"] < 300:
            return "not_a_page", f"answers with status {record['status']}"
        return "not_a_page", f"not a web page ({record['content_type'] or 'no content type'})"
    if not_post_re and not_post_re.search(url):
        return "other", "matches --not-post-pattern"
    if post_re and post_re.search(url):
        return "post", "matches --post-pattern"
    parts = urlsplit(url)
    segments = [s for s in parts.path.lower().split("/") if s]
    for i, segment in enumerate(segments):
        if segment in LISTING_SEGMENTS:
            return "listing", f'the address has "{segment}" in it'
        if segment == "page" and i + 1 < len(segments) and segments[i + 1].isdigit():
            return "listing", "a numbered page of a list"
    if re.search(r"(?:^|&)paged?=", parts.query):
        return "listing", "a numbered page of a list"
    if url in start_urls:
        return "listing", "the page the crawl started from"
    og_type = page["open_graph"].get("og:type", "").strip().lower()
    if og_type == "website":
        return "listing", "og:type is website"
    article = page["article"]
    types = [t for t in article["schema_types"] if t in ARTICLE_TYPES]
    if types:
        return "post", f"structured data says {types[0]}"
    if og_type == "article":
        return "post", "og:type is article"
    words = page["main"]["word_count"]
    if article["published_date"] and words >= MIN_POST_WORDS:
        return "post", f"has a published date and {words} words"
    if article["published_date"]:
        return "other", f"has a published date but only {words} words"
    # Many small blogs mark up nothing. The user named this folder as the blog, so its pages are taken as posts.
    if section and record["status"] == 200 and words >= MIN_POST_WORDS and re.search(section_pattern(section), url):
        return "post", (f"under the blog's folder with {words} words of main content; no article markup or date "
                        "was found")
    return "other", "no article markup and no published date"


# ---------------------------------------------------------------------------
# Facts for one post
# ---------------------------------------------------------------------------

TITLE_SPLIT_RE = re.compile(r"( (?:\||-|\u2013|\u2014|\u00b7|:) )")
YEAR_RE = re.compile(r"(?<![\d.,$\u20ac\u00a3#])(20\d\d)(?![\d%+]|[.,]\d)")
SENTENCE_END_RE = re.compile(r"[.!?\u2026][\"'\u201d\u2019)\]]*$")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?\u2026])[\"'\u201d\u2019)\]]*\s+(?![a-z])")
TITLED_NAME_RE = re.compile(r"\b(Mr|Mrs|Ms|Dr|Prof|vs)\.(?= )")


def site_names(titles: list[str], page_count: int) -> set[str]:
    """Title pieces that stand first or last on at least half of the pages: the name of the site."""
    seen = Counter()
    for title in titles:
        pieces = TITLE_SPLIT_RE.split(title)
        if len(pieces) > 1:
            seen.update({pieces[0].casefold(), pieces[-1].casefold()})
    needed = max(SITE_NAME_MIN_PAGES, page_count * SITE_NAME_SHARE)
    return {piece for piece, count in seen.items() if count >= needed}


def clean_title(title: str, names: set[str]) -> str:
    pieces = TITLE_SPLIT_RE.split(title)
    while len(pieces) > 1:
        if pieces[-1].casefold() in names:
            pieces = pieces[:-2]
        elif pieces[0].casefold() in names:
            pieces = pieces[2:]
        else:
            break
    return "".join(pieces)


def syllables(word: str) -> int:
    """An estimate: groups of vowels, without a silent e at the end."""
    word = word.lower()
    count = len(re.findall(r"[aeiouy]+", word))
    if count > 1 and re.search(r"[^aeiouy]e$", word) and not re.search(r"[^aeiouy]le$", word):
        count -= 1
    return max(count, 1)


def reading_ease(text: str, headings: list[str], lang: str | None, counted_by: str = "words") -> dict:
    """Sentence and paragraph lengths, and for English pages an estimated Flesch reading ease score.

    Headings and short lines with no full stop (captions, list items, bylines) are
    left out, because they would make the sentences look shorter than they are.
    """
    blank = {"sentences": None, "words_per_sentence": None, "long_sentence_share": None, "words_per_paragraph": None,
             "flesch_estimate": None}
    if counted_by != "words":
        return blank            # Chinese, Japanese and Thai do not put spaces between words
    skip = set(headings)
    lengths, paragraphs, words = [], [], []
    for line in text.split("\n"):
        found = sitecrawl.WORD_RE.findall(line)
        if line[:sitecrawl.MAX_HEADING_CHARS] in skip or not found or (
                len(found) < MIN_PROSE_WORDS and not SENTENCE_END_RE.search(line)):
            continue
        paragraphs.append(len(found))
        words += found
        sentences = (sitecrawl.WORD_RE.findall(s) for s in SENTENCE_SPLIT_RE.split(TITLED_NAME_RE.sub(r"\1", line)))
        lengths += [len(s) for s in sentences if s]
    if not lengths:
        return blank
    average = sum(lengths) / len(lengths)
    result = {
        "sentences": len(lengths),
        "words_per_sentence": round(average, 1),
        "long_sentence_share": round(sum(n > LONG_SENTENCE_WORDS for n in lengths) / len(lengths), 3),
        "words_per_paragraph": round(sum(paragraphs) / len(paragraphs), 1),
        "flesch_estimate": None,
    }
    if (lang or "").lower().startswith("en"):
        per_word = sum(map(syllables, words)) / len(words)
        result["flesch_estimate"] = round(206.835 - 1.015 * average - 84.6 * per_word, 1)
    return result


def canonical_state(record: dict, site: Site) -> tuple[str, str | None]:
    """("self", "other", "missing" or "several", the other URL)."""
    url = record["url"]
    stated = [c["url"] for c in record["page"]["canonicals"]] + [record["header_canonical"]]
    stated = list(dict.fromkeys(u for u in stated if u))
    if not stated:
        return "missing", None
    if len(stated) > 1:
        return "several", None
    # A canonical that redirects straight back here names this page, in a roundabout way.
    if stated[0] == url or site.final(stated[0]) == url:
        return "self", None
    return "other", stated[0]


def not_indexable_reason(record: dict, canonical: str, target: str | None) -> str | None:
    page = record["page"]
    if record["status"] != 200:
        return f"answers with status {record['status']}"
    rules = page["meta_robots"]["robots"] + page["meta_robots"]["googlebot"]
    rules += record["x_robots"]["*"] + record["x_robots"]["googlebot"]
    if "noindex" in rules or "none" in rules:
        return "marked noindex"
    if canonical == "other":
        return f"its canonical points to {target}"
    if record["robots"]["googlebot"] is False:
        return f"robots.txt blocks Googlebot ({record['robots']['googlebot_rule']})"
    return None


def date_facts(article: dict, today: date) -> dict:
    """Dates from the markup. The last touch is the later of the two when both are known."""
    published, modified = article["published_date"], article["modified_date"]
    touched, source = (modified, "modified") if modified else (published, "published")
    if published and modified and published > modified:
        touched, source = published, "published"
    unread = [article[k] for k in ("published", "modified") if article[k] and not article[k + "_date"]]
    return {
        "published": published, "modified": modified, "last_touched": touched,
        "last_touched_source": source if touched else None,
        "age_days": (today - date.fromisoformat(published)).days if published else None,
        "days_since_touched": (today - date.fromisoformat(touched)).days if touched else None,
        "unreadable_date": unread[0] if unread and not touched else None,
    }


class LinkMap:
    """Who links to whom, with redirects followed and copies of a page counted once."""

    def __init__(self, site: Site, kinds: dict[str, str]):
        self.site, self.kinds = site, kinds
        self.all: dict[str, set[str]] = {}
        self.body: dict[str, set[str]] = {}
        self._anchors: dict[str, Counter] = {}
        for record in site.records.values():
            if not record["page"]:
                continue
            source = record["url"]
            state, target = canonical_state(record, site)
            if state == "other" and target in site.records:
                source = target
            texts = set()
            for link in record["page"]["links"]:
                goal = site.final(link["url"]) if link["internal"] else None
                if goal is None or goal == source:
                    continue
                self.all.setdefault(goal, set()).add(source)
                # A list of posts links to every post in it. That says nothing about the post.
                if link["in_main"] and kinds[source] != "listing" and kinds[record["url"]] != "listing":
                    self.body.setdefault(goal, set()).add(source)
                    if link["text"]:
                        texts.add((goal, link["text"]))
            for goal, text in texts:
                self._anchors.setdefault(goal, Counter())[text] += 1

    def facts(self, url: str) -> dict:
        sources = self.all.get(url, set())
        kinds = Counter(self.kinds[s] for s in sources)
        anchors = self._anchors.get(url, Counter())
        return {
            "links_in": len(sources),
            "links_in_from_posts": kinds["post"],
            "links_in_from_listings": kinds["listing"],
            "links_in_from_other": len(sources) - kinds["post"] - kinds["listing"],
            "body_links_in": len(self.body.get(url, ())),
            "anchor_texts": [t for t, _ in sorted(anchors.items(), key=lambda a: (-a[1], a[0]))[:3]],
        }


def link_result(link: dict, site: Site, external: dict[str, dict]) -> tuple[str, str]:
    """("ok", "broken", "refused", "redirect" or "unchecked", detail) for one link on a page."""
    url = link["url"]
    if not link["internal"]:
        target = external.get(url)
        if not target or not target["checked"]:
            return "unchecked", ""
        if target["status"] in REFUSED_STATUSES:
            return "refused", f"status {target['status']}"
        if target["status"] == 0 or target["status"] >= 400:
            return "broken", target["error"] or f"status {target['status']}"
        return "ok", ""
    if url not in site.records:
        return "unchecked", ""
    final = site.final(url)
    if final is None:
        return "redirect", "a redirect that could not be followed to its end"
    record = site.records[final]
    if record["status"] == 0 or (record["status"] >= 400 and record["status"] != 429):
        return "broken", record["error"] or f"status {record['status']}"
    return ("redirect", f"now {final}") if final != url else ("ok", "")


def post_facts(record: dict, site: Site, external: dict, links: LinkMap, names: set[str], today: date) -> dict:
    """Everything the crawl says about one post."""
    page, url = record["page"], record["url"]
    main, article = page["main"], page["article"]
    title = page["title"] or ""
    title_clean = clean_title(title, names)
    h1 = [h for h in page["h1"] if h]
    description = page["meta_description"] or ""
    canonical, target = canonical_state(record, site)
    reason = not_indexable_reason(record, canonical, target)
    out = [link for link in page["links"] if link["in_main"] and link["url"] != url]
    checked = [(link, *link_result(link, site, external)) for link in out]

    def with_result(wanted: str) -> list[dict]:
        rows = {link["url"]: {"url": link["url"], "text": link["text"], "detail": detail}
                for link, result, detail in checked if result == wanted}
        return list(rows.values())

    years = [int(y) for y in YEAR_RE.findall(title_clean + " " + " ".join(h1)) if int(y) <= today.year + 1]
    levels = Counter(h["level"] for h in main["headings"])
    text = main["text"]
    facts = {
        "url": url, "title": title or None, "title_clean": title_clean or None, "title_length": len(title_clean),
        "h1": h1[0] if h1 else None, "h1_count": len(h1),
        "meta_description": description or None, "meta_description_length": len(description),
        **date_facts(article, today),
        "author": article["author"], "words": main["word_count"], "main_source": main["source"],
        "h2": levels[2], "h3": levels[3], "images": main["images"], "images_without_alt": main["images_alt_missing"],
        "videos": main["videos"],
        "links_out_internal": len({link["url"] for link in out if link["internal"]}),
        "links_out_external": len({link["url"] for link in out if not link["internal"]}),
        **links.facts(url),
        "broken_links": with_result("broken"), "redirected_links": with_result("redirect"),
        "refused_links": with_result("refused"),
        "schema_types": article["schema_types"],
        "canonical": canonical, "canonical_target": target, "indexable": reason is None, "not_indexable_reason": reason,
        "in_sitemap": record["in_sitemap"], "click_depth": record["depth"],
        "text_start": sitecrawl.collapse(text)[:SAMPLE_CHARS], "text_truncated": main["text_truncated"],
        **reading_ease(text, [h["text"] for h in main["headings"]], page["lang"], page["word_count_method"]),
        "lang": page["lang"],
        "year_in_title": max(years) if years else None,
    }
    facts["broken_links_out"] = len(facts["broken_links"])
    facts["redirected_links_out"] = len(facts["redirected_links"])
    return facts


# ---------------------------------------------------------------------------
# Posts that resemble each other
# ---------------------------------------------------------------------------

STOP_WORDS = frozenset(
    "a about after all an and any are as at be been before best but by can could did do does for from get had has have "
    "how i if in into is it its just more most my no not of on or our out over should so than that the their them then "
    "there these they this to up us vs was we were what when where which who why will with without you your".split())


def title_words(post: dict) -> set[str]:
    """The words that carry the topic: no stop words, numbers or years, and no plural s. English only."""
    text = f"{post['title_clean'] or ''} {post['h1'] or ''}".lower().replace("\u2019", "'")
    words = set()
    for word in sitecrawl.WORD_RE.findall(text):
        word = re.sub(r"'s$", "", word)
        if word in STOP_WORDS or word.isdigit():
            continue
        words.add(word[:-1] if re.search(r"[^s]s$", word) else word)
    return words


def sketch(text: str) -> tuple[int, ...]:
    """The smallest hashes of all 5-word runs. Similar texts share most of them."""
    words = [w.lower() for w in sitecrawl.WORD_RE.findall(text)]
    runs = {" ".join(words[i:i + SHINGLE_WORDS]) for i in range(len(words) - SHINGLE_WORDS + 1)}
    hashes = {int.from_bytes(hashlib.blake2b(r.encode("utf-8", "replace"), digest_size=8).digest(), "big") for r in runs}
    return tuple(sorted(hashes)[:SKETCH_SIZE])


def sketch_overlap(a: tuple[int, ...], b: tuple[int, ...]) -> float:
    """The estimated share of 5-word runs that two texts have in common. Exact for very short texts."""
    if not a or not b:
        return 0.0
    left, right = set(a), set(b)
    smallest = sorted(left | right)[:SKETCH_SIZE]
    return sum(h in left and h in right for h in smallest) / len(smallest)


def _pairs_sharing(items: dict[str, set], least: int = 1):
    """Yield (url, later url, how many items they share) for pairs that share at least `least`."""
    holders: dict = {}
    for url, values in items.items():
        shared = Counter()
        for value in values:
            earlier = holders.setdefault(value, [])
            shared.update(earlier)
            earlier.append(url)
        for other, count in shared.items():
            if count >= least:
                yield other, url, count


def similar_pairs(posts: list[dict], texts: dict[str, str], text_hashes: dict[str, str]) -> dict:
    """{(url, url): what joins them} from titles and texts. Order inside a pair follows the list of posts."""
    pairs: dict[tuple[str, str], dict] = {}
    words = {p["url"]: title_words(p) for p in posts}
    for a, b, count in _pairs_sharing(words, MIN_SHARED_WORDS):
        if count / len(words[a] | words[b]) >= TITLE_OVERLAP:
            pairs.setdefault((a, b), {})["title_words"] = sorted(words[a] & words[b])
    written = [p["url"] for p in posts if p["words"]]       # two empty pages have the same text, and it means nothing
    for a, b, _ in _pairs_sharing({url: {text_hashes[url]} for url in written}):
        pairs.setdefault((a, b), {})["same_text"] = True
    sketches = {url: sketch(texts[url]) for url in written}
    for a, b, count in _pairs_sharing({url: set(s) for url, s in sketches.items()}):
        if count < NEAR_DUPLICATE * max(len(sketches[a]), len(sketches[b])):
            continue            # the estimate cannot reach the threshold, so do not work it out
        overlap = sketch_overlap(sketches[a], sketches[b])
        if overlap >= NEAR_DUPLICATE and not pairs.get((a, b), {}).get("same_text"):
            pairs.setdefault((a, b), {})["text_overlap"] = round(overlap, 2)
    return pairs


def query_facts(site: Site, export: dict, posts: list[dict]) -> tuple[dict[str, list], list[dict]]:
    """(top queries by post, queries on which two or more posts were shown)."""
    urls = {p["url"] for p in posts}
    rows: dict[tuple[str, str], list[dict]] = {}
    for row in export["rows"]:
        final = site.locate(row["url"])[0]
        if final in urls:
            rows.setdefault((final, row["query"].casefold()), []).append(row)
    by_post: dict[str, list] = {}
    by_query: dict[str, list] = {}
    for (url, query), parts in rows.items():
        numbers = combine(parts)
        by_post.setdefault(url, []).append({"query": query, **numbers})
        if (numbers["impressions"] or 0) >= SHARED_QUERY_MIN_IMPRESSIONS:
            by_query.setdefault(query, []).append({"url": url, **numbers})
    shared = [{"query": q, "posts": sorted(found, key=lambda f: (-(f["clicks"] or 0), -f["impressions"], f["url"]))}
              for q, found in by_query.items() if len(found) > 1]
    shared.sort(key=lambda s: (-sum(p["impressions"] for p in s["posts"]), s["query"]))
    return by_post, shared


def add_query_pairs(pairs: dict, posts: list[dict], by_post: dict, shared: list[dict]) -> None:
    """Join two posts when a shared query is the one that both are shown for most.

    A query on which a second post appears now and then joins nothing: a strong
    post collects impressions on its neighbours' queries.
    """
    order = {p["url"]: i for i, p in enumerate(posts)}
    main = {url: max(q["impressions"] or 0 for q in queries) for url, queries in by_post.items()}
    for item in shared:
        rivals = sorted((p["url"] for p in item["posts"]
                         if p["url"] in order and p["impressions"] == main[p["url"]]), key=order.get)
        item["main_query_of"] = rivals
        for i, a in enumerate(rivals):
            for b in rivals[i + 1:]:
                pairs.setdefault((a, b), {}).setdefault("queries", []).append(item["query"])


def strength(post: dict) -> tuple:
    """Sorts the strongest post first: clicks when known, then links in, then words."""
    return (-(post["clicks"] if post["traffic_known"] else -1), -post["links_in"], -post["words"], post["url"])


def joined_by(pair: dict) -> str:
    reasons = []
    if pair.get("same_text"):
        reasons.append("the same text")
    if pair.get("text_overlap"):
        reasons.append(f"about {percent(pair['text_overlap'])} of the text in common (estimate)")
    if pair.get("title_words"):
        reasons.append("title words in common: " + ", ".join(pair["title_words"]))
    if pair.get("queries"):
        reasons.append("the same main query: " + ", ".join(pair["queries"][:3]))
    return "; ".join(reasons)


def topic_groups(posts: list[dict], pairs: dict) -> list[dict]:
    """Posts joined by any pair, directly or through others, with a suggested primary."""
    by_url = {p["url"]: p for p in posts}
    parent = {url: url for pair in pairs for url in pair}

    def root(url: str) -> str:
        while parent[url] != url:
            parent[url] = parent[parent[url]]
            url = parent[url]
        return url

    for a, b in pairs:
        parent[root(b)] = root(a)
    members: dict[str, list[dict]] = {}
    for post in posts:
        if post["url"] in parent:
            members.setdefault(root(post["url"]), []).append(by_url[post["url"]])
    groups = []
    for found in members.values():
        found.sort(key=strength)
        urls = [p["url"] for p in found]
        inside = {pair: why for pair, why in pairs.items() if pair[0] in urls}
        groups.append({
            "id": f"G{len(groups) + 1}", "posts": urls, "primary": urls[0],
            "shared_title_words": sorted({w for why in inside.values() for w in why.get("title_words", [])}),
            "shared_queries": sorted({q for why in inside.values() for q in why.get("queries", [])}),
            "similar_text": any("same_text" in why or "text_overlap" in why for why in inside.values()),
            "pairs": [{"posts": list(pair), "joined_by": joined_by(why)} for pair, why in inside.items()],
        })
    return groups


# ---------------------------------------------------------------------------
# Flags
# ---------------------------------------------------------------------------

def change_text(before, after) -> str:
    """"fell from 420 to 250 (-40%)"."""
    share = f" ({(after - before) / before * 100:+.0f}%)" if before else ""
    return f"{'fell' if after < before else 'rose'} from {before:,} to {after:,}{share}"


def ctr_band(position: float | None) -> tuple[int, int] | None:
    if position is None:
        return None
    rounded = int(position + 0.5)
    return next((band for band in CTR_BANDS if band[0] <= rounded <= band[1]), None)


def ctr_medians(posts: list[dict]) -> dict[tuple[int, int], float]:
    """The median CTR of this blog's own posts in each position band that holds enough of them."""
    bands: dict[tuple[int, int], list[float]] = {}
    for post in posts:
        band = ctr_band(post["position"])
        if band and post["ctr"] is not None:
            bands.setdefault(band, []).append(post["ctr"])
    return {band: statistics.median(values) for band, values in bands.items() if len(values) >= CTR_MIN_POSTS}


def top_posts(posts: list[dict]) -> set[str]:
    clicked = sorted((p for p in posts if p["clicks"]), key=strength)
    return {p["url"] for p in clicked[:max(1, math.ceil(round(len(posts) * TOP_SHARE, 6)))]}


def click_totals(posts: list[dict], top: set[str]) -> dict:
    """The totals the report asks for, so that nobody has to add them up by hand.

    The two periods are compared only over posts with numbers in both, or a post
    missing from one export would read as a rise or a fall.
    """
    both = [p for p in posts if p["clicks"] is not None and p["clicks_previous"] is not None]
    now, before = sum(p["clicks"] for p in both), sum(p["clicks_previous"] for p in both)
    total = sum(p["clicks"] or 0 for p in posts)
    held = sum(p["clicks"] or 0 for p in posts if p["url"] in top)
    return {
        "compared_posts": len(both),
        "clicks_compared": now if both else None,
        "clicks_previous": before if both else None,
        "clicks_change_pct": round((now - before) / before * 100, 1) if both and before else None,
        "top_posts": len(top),
        "top_posts_share": round(held / total, 4) if total else None,
    }


def own_flags(post: dict, today: date) -> dict[str, str]:
    """Flags that need only the post itself: {flag: the fact in one sentence}."""
    flags = {}

    def flag(name: str, when, text: str) -> None:
        if when:
            flags[name] = text

    days, clicks, before = post["days_since_touched"], post["clicks"], post["clicks_previous"]
    impressions, position = post["impressions"] or 0, post["position"]
    flag("not_indexable", not post["indexable"], f"Search engines are told not to list it: {post['not_indexable_reason']}")
    flag("thin", post["words"] < THIN_WORDS, f"Short: {many(post['words'], 'word')} in the main content")
    flag("no_date", not post["last_touched"] and not post["unreadable_date"], "No date in the page's markup")
    if days is not None and days > STALE_DAYS:
        updated = post["last_touched_source"] == "modified"
        flags["stale"] = f"Last updated {many(days, 'day')} ago" if updated else (
            f"Published {many(days, 'day')} ago, with no later update in the markup")
    year = post["year_in_title"]
    flag("old_year_in_title", year and year < today.year, f"The title or main heading names {year}")
    flag("orphan", post["links_in"] == 0, "No crawled page links to it")
    flag("weakly_linked", post["links_in"] and post["body_links_in"] < MIN_BODY_LINKS_IN,
         ("No page links" if not post["body_links_in"] else "Only 1 page links" if post["body_links_in"] == 1 else
          f"Only {post['body_links_in']} pages link") + " to it from inside the text (menus and lists of posts not counted)")
    flag("no_links_out", not post["links_out_internal"], "No links to other pages of the site in the text")
    flag("broken_links_out", post["broken_links_out"], many(post["broken_links_out"], "broken link") + " in the text")
    flag("missing_title", not post["title"], "No title tag")
    flag("missing_h1", not post["h1_count"], "No main heading (h1)")
    flag("several_h1", post["h1_count"] > 1, f"{post['h1_count']} main headings (h1)")
    flag("missing_meta_description", not post["meta_description"], "No meta description")
    flag("long_title", post["title_length"] > TITLE_LENGTH_HINT,
         f"Title of {post['title_length']} characters may be cut on screen (rule of thumb)")
    flag("no_author", not post["author"], "No author in the page's markup")
    flag("no_article_schema", not ARTICLE_TYPES & set(post["schema_types"]), "No article structured data")
    flag("images_without_alt", post["images_without_alt"],
         many(post["images_without_alt"], "image") + " with no alt attribute")
    flag("hard_to_read", (post["words_per_sentence"] or 0) > HARD_SENTENCE_WORDS,
         f"Long sentences: {post['words_per_sentence']} words on average")
    if clicks is not None and before is not None:
        moved = clicks - before
        big = abs(moved) >= DECLINE_MIN_CLICKS and abs(moved) >= before * DECLINE_SHARE
        flag("declining", big and moved < 0, "Clicks " + change_text(before, clicks))
        flag("rising", big and moved > 0, "Clicks " + change_text(before, clicks))
    flag("striking_distance", position is not None and STRIKING_FROM <= position <= STRIKING_TO
         and impressions >= STRIKING_MIN_IMPRESSIONS,
         f"Average position {position} with {many(impressions, 'impression')}")
    flag("no_clicks", post["traffic_known"] and clicks == 0,
         f"No clicks in the period ({many(impressions, 'impression')})" if post["impressions"] is not None
         else "No clicks in the period")
    return flags


def group_flags(posts: list[dict], pairs: dict, medians: dict) -> None:
    """Add the flags that compare a post with the others. `posts` holds the indexable posts."""
    by_url = {p["url"]: p for p in posts}
    for (a, b), why in pairs.items():
        for one, other in ((a, b), (b, a)):
            flags, name = by_url[one]["flag_details"], by_url[other]["title_clean"] or other
            if why.get("same_text"):
                flags.setdefault("duplicate_content", f'Same text as "{name}"')
            if why.get("text_overlap"):
                flags.setdefault("near_duplicate", f"About {percent(why['text_overlap'])} of its text is also in "
                                                   f'"{name}" (estimate)')
            if why.get("title_words") or why.get("queries"):
                flags.setdefault("overlap", f'Same topic as "{name}" ({joined_by(why)})')
    for field, flag, label in (("title_clean", "duplicate_title", "title"),
                               ("meta_description", "duplicate_meta_description", "meta description")):
        used = Counter(p[field].casefold() for p in posts if p[field])
        for post in posts:
            others = used[(post[field] or "").casefold()] - 1
            if post[field] and others > 0:
                post["flag_details"][flag] = f"Same {label} as {many(others, 'other post')}"
    for post in posts:
        median = medians.get(ctr_band(post["position"]))
        if median and (post["impressions"] or 0) >= CTR_MIN_IMPRESSIONS and post["ctr"] < median * CTR_SHARE_OF_MEDIAN:
            low, high = ctr_band(post["position"])
            post["flag_details"]["low_ctr"] = (
                f"{percent(post['ctr'], 1)} of searchers who saw it clicked. The middle value for this blog's posts at "
                f"positions {low} to {high} is {percent(median, 1)}")


# Repairs, in the order they are listed, with the name shown to the reader.
FIX_FLAGS = {
    "broken_links_out": "Broken links in the text", "missing_title": "No title tag",
    "duplicate_title": "Same title as another post", "long_title": "Title that may be cut on screen",
    "missing_h1": "No main heading", "several_h1": "Several main headings",
    "missing_meta_description": "No meta description",
    "duplicate_meta_description": "Same meta description as another post", "no_date": "No date in the markup",
    "no_author": "No author in the markup", "no_article_schema": "No article structured data",
    "images_without_alt": "Images with no alt attribute", "no_links_out": "No links to other pages of the site",
    "orphan": "No page links to it", "weakly_linked": "Hardly any post links to it from its text",
    "hard_to_read": "Long sentences"}


def fixes_for(post: dict) -> list[str]:
    """Repairs that travel with a post whatever the decision is."""
    fixes = [post["flag_details"][name] for name in FIX_FLAGS if name in post["flag_details"]]
    if post["redirected_links_out"]:
        fixes.append(f"{many(post['redirected_links_out'], 'link')} in the text to an old address that redirects")
    if post["unreadable_date"]:
        fixes.append(f'The date in the markup ("{post["unreadable_date"]}") is not in the form 2026-01-31')
    if post["canonical"] == "several":
        fixes.append("Several different canonical URLs")
    if (post["days_since_touched"] or 0) < 0:
        fixes.append(f"The date in the markup is in the future ({post['last_touched']})")
    return fixes


# ---------------------------------------------------------------------------
# The suggestion
# ---------------------------------------------------------------------------

CONTEXT_FLAGS = ("top_post", "declining", "rising", "no_clicks", "low_ctr", "striking_distance", "stale",
                 "old_year_in_title", "thin", "orphan", "weakly_linked")


def suggest(post: dict, group: dict | None, pairs: dict, by_url: dict[str, dict], median_words: float) -> dict:
    """One action, the first rule that fits, with the reasons in plain sentences."""
    flags = post["flag_details"]
    url = post["url"]

    def result(action: str, *used: str, first: list[str] | None = None, target: str | None = None) -> dict:
        reasons = (first or []) + [flags[f] for f in used if f in flags]
        reasons += [flags[f] for f in CONTEXT_FLAGS if f in flags and f not in used]
        if action == "remove" and post["external_links"]:
            reasons.append(f"{many(post['external_links'], 'link')} from other sites: redirect it, do not just delete it")
        return {"suggested": action, "suggested_merge_into": target, "reasons": reasons}

    if "not_indexable" in flags:
        return result("review", "not_indexable", first=["Settle this before judging the content"])

    if group and group["primary"] != url:
        primary = by_url[group["primary"]]
        why = pairs.get((url, primary["url"])) or pairs.get((primary["url"], url))
        name = primary["title_clean"] or primary["url"]
        if not why:
            return result("review", first=[f'In topic group {group["id"]} with "{name}" ({primary["url"]}), but joined '
                                           "to it only through another post"])
        reason = [f'Overlaps with "{name}" ({primary["url"]}): {joined_by(why)}']
        if post["traffic_known"] and primary["traffic_known"]:
            reason.append(f"That post had {many(primary['clicks'], 'click')}, this one {post['clicks']:,}")
        if "top_post" in flags:
            return result("review", "top_post", first=["Would be a merge, but it is one of the blog's top posts"] + reason)
        return result("merge", first=reason, target=primary["url"])

    weak = [f for f in ("thin", "stale") if f in flags] + [f for f in ("orphan", "weakly_linked") if f in flags][:1]
    if "no_clicks" in flags and len(weak) >= 2:
        if group:
            return result("review", "no_clicks", *weak, first=[
                f"Looks ready to remove, but it is the strongest post of topic group {group['id']}"])
        if post["age_days"] is not None and post["age_days"] < NEW_POST_DAYS:
            return result("review", "no_clicks", *weak, first=[
                f"Published {many(max(post['age_days'], 0), 'day')} ago: too new to judge by its clicks"])
        return result("remove", "no_clicks", *weak)

    old = [f for f in ("stale", "old_year_in_title") if f in flags]
    if "declining" in flags:
        return result("refresh", "declining", *old)
    if old and (post["impressions"] or 0) >= REFRESH_MIN_IMPRESSIONS:
        return result("refresh", *old, first=[f"Still shown in search: {many(post['impressions'], 'impression')}"])
    if "striking_distance" in flags and "rising" in flags:
        return result("keep", "rising", "striking_distance", first=["Clicks are rising: leave it as it is"])
    if "striking_distance" in flags:
        if "thin" in flags or post["words"] < median_words:
            first = [] if "thin" in flags else [
                f"{post['words']:,} words, under the blog's middle value of {median_words:,.0f}"]
            return result("expand", "striking_distance", "thin", first=first)
        return result("refresh", "striking_distance")
    if "low_ctr" in flags:
        return result("retitle", "low_ctr")
    if not post["traffic_known"]:
        if "thin" in flags:
            return result("review", "thin", first=["Traffic is not known"])
        if old:
            return result("refresh", *old, first=["Traffic is not known"])
    first = ["No rule asks for a change"]
    if "no_clicks" in flags:
        first = ["No rule asks for a change, but nobody clicked it: read it before keeping it"]
    return result("keep", first=first)


# ---------------------------------------------------------------------------
# Step 2: inventory
# ---------------------------------------------------------------------------

def load_crawl(out_dir: str) -> dict:
    path = os.path.join(out_dir, sitecrawl.CRAWL_FILE)
    crawl = load_json(path, "Run the crawl step first.")
    if not isinstance(crawl, dict) or (crawl.get("meta") or {}).get("tool") != sitecrawl.TOOL:
        raise InputProblem(f"{path} was not written by the crawl step.")
    if not crawl["meta"]["settings"].get("keep_text"):
        raise InputProblem(f"{path} was made without the words of the pages. Run this tool's own crawl step.")
    return crawl


def crawl_warnings(crawl: dict) -> list[str]:
    """What the crawl could not see, in plain words."""
    meta, warnings = crawl["meta"], []
    if meta["limit_reached"]:
        warnings.append(f"The crawl stopped at its page limit with {many(meta['queued_when_stopped'], 'URL')} waiting. "
                        "Posts are missing, and link counts and the orphan flag are too low or wrong. Crawl again with "
                        "a higher --max-pages before deciding anything.")
    if meta["interrupted"]:
        warnings.append("The crawl was interrupted, so posts and links are missing. Run it again.")
    if crawl["robots"] and crawl["robots"]["state"] == "unreachable":
        warnings.append("robots.txt could not be read, so whether Google may fetch the posts is not known.")
    empty, pages = empty_page_share(crawl)
    if pages and empty / pages >= EMPTY_PAGE_SHARE:
        warnings.append(f"{empty} of {pages} pages have under {EMPTY_PAGE_WORDS} words. The blog may be built with "
                        "JavaScript, which the crawler does not run. If so, stop: the page facts are not usable.")
    section = crawled_section(crawl)
    if section:
        warnings.append(f"Only {section}/ was crawled. Links from the rest of the site, such as the home page, are not "
                        "counted, and posts outside it are missing.")
    blocked = [n["url"] for n in crawl["not_fetched"] if n["reason"] == "robots"]
    if blocked:
        warnings.append(f"robots.txt kept the crawler out of {many(len(blocked), 'URL')}, such as {blocked[0]}.")
    unfollowed = [n["url"] for n in crawl["not_fetched"] if n["reason"] == "nofollow"]
    if unfollowed:
        warnings.append(f"Not read, because they are linked only with nofollow: {many(len(unfollowed), 'URL')}, such as "
                        f"{unfollowed[0]}.")
    return warnings


def join_counts(site: Site, export: dict | None, names: tuple[str, ...], posts: list[dict]) -> dict | None:
    """Add counts such as views to the posts. A post missing from the file stays blank: not known."""
    for post in posts:
        post.update({name: None for name in names})
    if export is None:
        return None
    by_url = {p["url"]: p for p in posts}
    matched = 0
    for row in export["rows"]:
        post = by_url.get(site.locate(row["url"])[0])
        if post is None:
            continue
        matched += 1
        for name in names:
            if name in row:
                # The same site can link to an old and a new address, so sites are not added up.
                old = post[name] or 0
                post[name] = max(old, row[name]) if name == "linking_sites" else old + row[name]
    return {"file": export["file"], "rows": export["row_count"], "matched_to_posts": matched,
            "unusable": export["unusable"]}


def add_traffic(posts: list[dict], current: dict | None, previous: dict | None, previous_name: str) -> None:
    for post in posts:
        known, now, why = period_numbers(current, "current", post["url"])
        known_before, before, _ = period_numbers(previous, previous_name, post["url"])
        post.update(now)
        post.update({"traffic_known": known, "traffic_note": why,
                     "clicks_previous": before["clicks"], "impressions_previous": before["impressions"],
                     "position_previous": before["position"], "previous_known": known_before,
                     "old_addresses": (current or {}).get("old_urls", {}).get(post["url"], [])})
        for metric in ("clicks", "impressions", "position"):
            pair = (post[metric], post[metric + "_previous"])
            post[metric + "_change"] = None if None in pair else round(pair[0] - pair[1], 2)
        moved, base = post["clicks_change"], post["clicks_previous"]
        post["clicks_change_pct"] = round(moved / base * 100, 1) if moved is not None and base else None


def missed_posts(others: list[dict], posts: list[dict]) -> list[str]:
    """Pages in the folder where the posts live, with enough words, that carry no sign of being a post."""
    folders = Counter(p["url"].rstrip("/").rsplit("/", 1)[0] for p in posts)
    return [o["url"] for o in others if o["kind"] == "other" and (o["words"] or 0) >= MIN_POST_WORDS
            and "--not-post-pattern" not in o["kind_reason"] and o["url"].rstrip("/").rsplit("/", 1)[0] in folders]


def chrome_problems(site: Site, external: dict) -> list[dict]:
    """Broken links outside the main content, such as menus and footers, with the number of pages that show them."""
    found: dict[str, dict] = {}
    for record in site.records.values():
        broken = {}
        for link in (record["page"] or {}).get("links", []):
            if not link["in_main"]:
                result, detail = link_result(link, site, external)
                if result == "broken":
                    broken[link["url"]] = detail
        for url, detail in broken.items():
            found.setdefault(url, {"url": url, "detail": detail, "pages": 0})["pages"] += 1
    return sorted(found.values(), key=lambda b: (-b["pages"], b["url"]))


def build_inventory(crawl: dict, today: date, pages=None, pages_previous=None, queries=None, links=None, analytics=None,
                    post_re=None, not_post_re=None) -> dict:
    """Everything the inventory step knows. The exports are the results of the read_ functions, or None."""
    site = Site(crawl)
    external = {t["url"]: t for t in crawl["external"]}
    starts = {crawl["meta"]["start_url"]} | {s["url"] for s in crawl["start_chain"]}
    section = crawled_section(crawl)
    kinds = {url: kind_of(record, starts, post_re, not_post_re, section) for url, record in site.records.items()}
    html = [r for r in crawl["pages"] if r["page"]]
    titles = [r["page"]["title"] for r in html if r["page"]["title"]]
    names = site_names(titles, len(html))
    link_map = LinkMap(site, {url: kind for url, (kind, _) in kinds.items()})
    posts = [post_facts(r, site, external, link_map, names, today) for r in html if kinds[r["url"]][0] == "post"]
    urls = {p["url"] for p in posts}
    for post in posts:
        post["kind_reason"] = kinds[post["url"]][1]

    # Traffic
    current = join_pages(site, pages, urls, ["current", "previous"] if pages["has_previous"] else ["current"]) \
        if pages else None
    previous, previous_name = (current, "previous") if pages and pages["has_previous"] else (None, "previous")
    if pages_previous:
        previous, previous_name = join_pages(site, pages_previous, urls, ["current"]), "current"
    add_traffic(posts, current, previous, previous_name)
    joins = {"links": join_counts(site, links, ("external_links", "linking_sites"), posts),
             "analytics": join_counts(site, analytics, ("views", "conversions"), posts)}

    # Comparisons between posts. A post that search engines are told to skip competes with nobody.
    indexable = [p for p in posts if p["indexable"]]
    pairs = similar_pairs(indexable, {u: site.records[u]["page"]["main"]["text"] for u in urls},
                          {u: site.records[u]["page"]["main"]["text_hash"] for u in urls})
    by_post, shared = {}, []
    if queries and queries["has_page"]:
        by_post, shared = query_facts(site, queries, posts)
        add_query_pairs(pairs, indexable, by_post, shared)
    groups = topic_groups(indexable, pairs)
    group_of = {url: group for group in groups for url in group["posts"]}
    medians = ctr_medians(indexable)
    top = top_posts(posts)
    for post in posts:
        ranked = sorted(by_post.get(post["url"], []), key=lambda q: (-(q["clicks"] or 0), -(q["impressions"] or 0)))
        post["top_queries"] = ranked[:TOP_QUERIES]
        post["topic_group"] = group_of[post["url"]]["id"] if post["url"] in group_of else None
        post["flag_details"] = own_flags(post, today)
        if post["url"] in top:
            post["flag_details"]["top_post"] = f"One of the blog's top posts: {many(post['clicks'], 'click')}"
    group_flags(indexable, pairs, medians)
    by_url = {p["url"]: p for p in posts}
    median_words = statistics.median([p["words"] for p in indexable]) if indexable else 0
    for post in posts:
        post["flags"] = list(post["flag_details"])
        post["fixes"] = fixes_for(post)
        post.update(suggest(post, group_of.get(post["url"]), pairs, by_url, median_words))

    # Pages that are not posts
    others = []
    for record in crawl["pages"]:
        url = record["url"]
        kind, reason = kinds[url]
        if kind == "post":
            continue
        numbers = current["totals"]["current"].get(url) if current else None
        others.append({"url": url, "kind": kind, "kind_reason": reason, "status": record["status"],
                       "title": record["page"]["title"] if record["page"] else None,
                       "words": record["page"]["main"]["word_count"] if record["page"] else None,
                       "links_in": len(link_map.all.get(url, ())), "clicks": numbers["clicks"] if numbers else None,
                       "in_sitemap": record["in_sitemap"]})
    maybe = missed_posts(others, posts)
    for other in others:
        other["looks_like_a_post"] = other["url"] in maybe
    dead = [o for o in others if o["kind"] == "not_a_page" and (o["status"] == 0 or o["status"] >= 400)]

    # What to say first
    warnings = []
    if current is None:
        warnings.append("No Search Console export was given. This audit cannot say which posts bring visitors, which are "
                        "losing them, or which have none. Every suggestion rests on the pages alone.")
    else:
        if current["matched_to_posts"] == 0:
            warnings.append(f"No row of {current['file']} matched a post, so all traffic is treated as not known. Check "
                            "that the export is for this blog.")
        elif current["at_row_limit"]:
            unknown = sum(not p["traffic_known"] for p in posts)
            warnings.append(f"{current['file']} has {current['rows']:,} rows, the most Search Console exports. "
                            f"Posts missing from it: {unknown}. Their traffic is not known, which is not the same "
                            "as none. Filter the report to the blog's folder and export again.")
        else:
            held = set(current["totals"]["current"]) | current["unreadable"]
            appear = sum(p["url"] in held for p in indexable)
            if appear < len(indexable) * FEW_POSTS_SHARE:
                warnings.append(
                    f"Only {appear} of the {len(indexable)} posts that search engines may list appear in "
                    f"{current['file']}, which has {many(current['rows'], 'row')}. The others are counted as having no "
                    "traffic. That is right only if the report was not filtered by query, country or device and covers "
                    "the whole period. Check how it was filtered before trusting any remove suggestion.")
        if previous is None:
            warnings.append("Only one period was given, so nothing is known about posts gaining or losing traffic.")
        elif previous is not current and previous["matched_to_posts"] == 0:
            warnings.append(f"No row of {previous['file']} matched a post, so changes over time are not known.")
        elif previous is not current and previous["at_row_limit"]:
            warnings.append(f"{previous['file']} has {previous['rows']:,} rows, the most Search Console exports. For "
                            "posts missing from it the change is not known.")
    if queries and not queries["has_page"]:
        warnings.append(f"{queries['file']} has no page column, so its queries cannot be tied to posts.")
    if maybe:
        warnings.append(f"{many(len(maybe), 'page')} not counted as posts but in the same folder as the posts, such as "
                        f"{maybe[0]}. If they are posts, run this step again with --post-pattern.")
    by_og = sum(reason == "og:type is website" for _, reason in kinds.values())
    if by_og >= 3:
        warnings.append(f"{by_og} pages count as lists only because their og:type is website. Some blogs mark every page "
                        "that way. If these are posts, run this step again with --post-pattern.")
    warnings += crawl_warnings(crawl)

    def public(joined: dict | None) -> dict | None:
        hidden = ("totals", "unreadable", "old_urls")
        return {k: v for k, v in joined.items() if k not in hidden} if joined else None

    notes = [n for export in (pages, pages_previous, queries, links, analytics) if export for n in export["notes"]]
    return {
        "tool": TOOL,
        "start_url": crawl["meta"]["start_url"],
        "crawled_at": crawl["meta"]["finished_at"],
        "today": today.isoformat(),
        "warnings": warnings,
        "column_notes": notes,
        "site_names_removed": sorted({piece for t in titles for piece in TITLE_SPLIT_RE.split(t)
                                      if piece.casefold() in names}),
        "counts": {
            "kinds": {k: sum(kind == k for kind, _ in kinds.values()) for k in ("post", "listing", "other", "not_a_page")},
            "suggested": {a: sum(p["suggested"] == a for p in posts) for a in ACTIONS},
            "flags": dict(Counter(f for p in posts for f in p["flags"]).most_common()),
            "indexable": len(indexable),
            "traffic_known": sum(p["traffic_known"] for p in posts),
            "median_words": median_words,
            "clicks": sum(p["clicks"] or 0 for p in posts) if current else None,
            "click_totals": click_totals(posts, top) if current else None,
            "not_fetched": dict(Counter(n["reason"] for n in crawl["not_fetched"])),
        },
        "exports": {"pages": public(current), "pages_previous": public(previous) if pages_previous else None,
                    "has_previous": previous is not None,
                    "queries": {"file": queries["file"], "rows": queries["row_count"], "has_page": queries["has_page"],
                                "unusable": queries["unusable"]} if queries else None, **joins},
        "ctr_medians": [{"positions": f"{low} to {high}", "median_ctr": round(value, 4)}
                        for (low, high), value in sorted(medians.items())],
        "topic_groups": groups,
        "shared_queries": shared,
        "property_queries": sorted(
            ({k: r.get(k) for k in ("query", "clicks", "impressions", "position")} for r in queries["rows"]),
            key=lambda r: (-(r["clicks"] or 0), -(r["impressions"] or 0)))[:LIST_SHOWN]
        if queries and not queries["has_page"] else [],
        "dead_urls": sorted(dead, key=lambda o: (-(o["clicks"] or 0), -o["links_in"], o["url"])),
        "broken_menu_links": chrome_problems(site, external),
        "ok_urls": [r["url"] for r in crawl["pages"] if r["status"] == 200],
        "posts": posts,
        "other_pages": others,
    }


def post_row(post: dict) -> dict:
    """A post as one flat row for a CSV file."""
    ctr = post["ctr"]
    return {**post, "ctr": None if ctr is None else round(ctr, 4),
            "title": post["title_clean"], "top_queries": [q["query"] for q in post["top_queries"]]}


def decisions_template(inventory: dict) -> dict:
    return {"how_to_fill": HOW_TO_FILL, "posts": [
        {"url": p["url"], "title": p["title_clean"], "suggested": p["suggested"],
         "suggested_merge_into": p["suggested_merge_into"] or "", "reasons": p["reasons"], "fixes": p["fixes"],
         "action": "", "merge_into": "", "redirect_to": "", "priority": None, "note": ""}
        for p in sorted(inventory["posts"], key=lambda p: (ACTION_ORDER.index(p["suggested"]), strength(p)))]}


def _number(value) -> str:
    return "not known" if value is None else f"{value:,}"


def _shown(rows: list, total_name: str) -> list[str]:
    return [f"The first {LIST_SHOWN} of {many(len(rows), total_name)}.", ""] if len(rows) > LIST_SHOWN else []


def join_lines(joined: dict, label: str) -> list[str]:
    lines = [f"- {label}: {joined['file']}, {many(joined['rows'], 'row')}. {joined['matched_to_posts']} matched to posts, "
             f"{joined['matched_to_other_pages']} to other pages, {joined['not_matched']} not matched, "
             f"{joined['unusable']} not usable.",
             f"  Matched exactly: {joined['matched_exactly']}. By a different spelling (slash, http or https, www, "
             f"tracking tags): {joined['matched_by_spelling']}. Through a redirect from an old address: "
             f"{joined['matched_through_redirect']}."]
    if joined["filters"]:
        lines.append("  Filters recorded in the zip: " + "; ".join(": ".join(r) for r in joined["filters"]) + ".")
    return lines


def summary_markdown(inv: dict) -> str:
    counts, posts, exports = inv["counts"], inv["posts"], inv["exports"]
    kinds = counts["kinds"]
    lines = ["# Blog audit: inventory summary", "",
             f"Blog: {inv['start_url']}. Crawled {inv['crawled_at'][:10]}. Ages counted to {inv['today']}.", "",
             "Suggestions come from rules of thumb. Read the posts before deciding.", ""]
    if inv["warnings"]:
        lines += ["## Read this first", ""] + [f"- {w}" for w in inv["warnings"]] + [""]
    lines += ["## Pages", "",
              f"- Posts: {kinds['post']} ({counts['indexable']} that search engines may list)",
              f"- Lists of posts (blog index, categories, tags): {kinds['listing']}",
              f"- Other pages: {kinds['other']}",
              f"- Redirects, errors and files: {kinds['not_a_page']}"]
    if counts["not_fetched"]:
        lines.append("- Found but not fetched: "
                     + ", ".join(f"{n} ({reason})" for reason, n in counts["not_fetched"].items()))
    if inv["site_names_removed"]:
        lines.append(f"- Site name taken off the titles: {', '.join(inv['site_names_removed'])}")
    lines += [f"- Middle value of post length: {counts['median_words']:,.0f} words", ""]

    if exports["pages"]:
        lines += ["## Traffic", "",
                  f"- Traffic is known for {counts['traffic_known']} of {many(kinds['post'], 'post')}. "
                  f"Clicks on posts: {counts['clicks']:,}."]
        totals = counts["click_totals"]
        if totals["clicks_previous"] is not None:
            change = totals["clicks_change_pct"]
            lines.append(f"- Clicks in the earlier period: {totals['clicks_previous']:,}, against "
                         f"{totals['clicks_compared']:,} now, on the {many(totals['compared_posts'], 'post')} with "
                         f"numbers in both periods"
                         + ("." if change is None else f". Change: {change:+.1f}%."))
        if totals["top_posts_share"] is not None:
            lines.append(f"- Share of clicks held by the top {many(totals['top_posts'], 'post')}: "
                         f"{percent(totals['top_posts_share'], 1)}.")
        lines += join_lines(exports["pages"], "Export")
        if exports["pages_previous"]:
            lines += join_lines(exports["pages_previous"], "Earlier period")
        for name, label in (("links", "Linked pages"), ("analytics", "Analytics")):
            if exports[name]:
                lines.append(f"- {label}: {exports[name]['file']}, {many(exports[name]['rows'], 'row')}, "
                             f"{exports[name]['matched_to_posts']} matched to posts, {exports[name]['unusable']} not usable.")
        for item in inv["ctr_medians"]:
            lines.append(f"- Middle CTR of posts at positions {item['positions']}: {percent(item['median_ctr'], 1)}")
        lines.append("")
        lost = exports["pages"]["unmatched"]
        if lost:
            lines += ["### Export rows with no crawled page", ""] + _shown(lost, "row")
            lines += md_table(["Address", "Clicks", "Why"], [[u["url"], f"{u['clicks']:,}", u["why"]]
                                                             for u in lost[:LIST_SHOWN]]) + [""]
    lines += ["## Suggestions", ""]
    lines += md_table(["Suggested", "Posts"], [[a, counts["suggested"][a]] for a in ACTION_ORDER]) + [""]
    ranked = sorted(posts, key=strength)
    for action in ACTION_ORDER:
        found = [p for p in ranked if p["suggested"] == action and p["indexable"]]
        if found and action != "keep":
            lines += [f"### {action.capitalize()}", ""] + _shown(found, "post")
            lines += md_table(["Post", "Clicks", "Why"],
                              [[f"{p['title_clean']} ({p['url']})", _number(p["clicks"]), ". ".join(p["reasons"])]
                               for p in found[:LIST_SHOWN]]) + [""]
    hidden = [p for p in ranked if not p["indexable"]]
    if hidden:
        lines += ["### Not indexable", "", "Settle these first. A decision about the content is pointless until then.", ""]
        lines += md_table(["Post", "Clicks", "Why"], [[p["url"], _number(p["clicks"]), p["not_indexable_reason"]]
                                                      for p in hidden]) + [""]
    if inv["topic_groups"]:
        titles = {p["url"]: p["title_clean"] or p["url"] for p in posts}
        lines += ["## Posts on the same topic", "",
                  "Candidates. Shared words or a shared query do not prove that two posts compete.", ""]
        for group in inv["topic_groups"]:
            size = ". A group this large is often a series: check before merging" if len(group["posts"]) >= LARGE_GROUP else ""
            lines.append(f"- **{group['id']}**, {len(group['posts'])} posts. Strongest: {md(titles[group['primary']])} "
                         f"({group['primary']}){size}")
            for pair in group["pairs"][:LIST_SHOWN]:
                lines.append(f"  - {md(titles[pair['posts'][0]])} / {md(titles[pair['posts'][1]])}: {pair['joined_by']}")
        lines.append("")
    if inv["shared_queries"]:
        lines += ["## Queries that show more than one post", ""] + _shown(inv["shared_queries"], "query")
        rows = []
        for item in inv["shared_queries"][:LIST_SHOWN]:
            rows += [[item["query"], p["url"], _number(p["clicks"]), _number(p["impressions"]), p["position"]]
                     for p in item["posts"]]
        lines += md_table(["Query", "Post", "Clicks", "Impressions", "Position"], rows) + [""]
    if inv["property_queries"]:
        lines += ["## Top queries of the whole property", "", "These cannot be tied to posts.", ""]
        lines += md_table(["Query", "Clicks", "Impressions"], [[q["query"], _number(q["clicks"]), _number(q["impressions"])]
                                                               for q in inv["property_queries"]]) + [""]
    lines += ["## Flags", ""] + md_table(["Flag", "Posts"], [[f, n] for f, n in counts["flags"].items()]) + [""]
    if inv["dead_urls"]:
        lines += ["## Addresses that no longer work", ""] + _shown(inv["dead_urls"], "address")
        lines += md_table(["Address", "Problem", "Pages linking to it", "In the sitemap", "Clicks"],
                          [[o["url"], o["kind_reason"], o["links_in"], "yes" if o["in_sitemap"] else "no",
                            "" if o["clicks"] is None else o["clicks"]] for o in inv["dead_urls"][:LIST_SHOWN]]) + [""]
    if inv["broken_menu_links"]:
        lines += ["## Broken links in menus, sidebars or footers", ""]
        lines += [f"- {b['url']} ({b['detail']}), on {many(b['pages'], 'page')}"
                  for b in inv["broken_menu_links"][:LIST_SHOWN]] + [""]
    if inv["column_notes"]:
        lines += ["## How the exports were read", ""] + [f"- {n}" for n in inv["column_notes"]] + [""]
    return "\n".join(lines)


def cmd_inventory(args) -> int:
    crawl = load_crawl(args.out)
    try:
        today = date.fromisoformat(args.today or crawl["meta"]["finished_at"][:10])
    except ValueError:
        raise InputProblem(f"--today {args.today} is not a date. Write it as 2026-01-31.") from None
    if args.gsc_pages_previous and not args.gsc_pages:
        raise InputProblem("--gsc-pages-previous needs --gsc-pages, the export for the current period.")
    pages = read_pages_export(args.gsc_pages) if args.gsc_pages else None
    previous = read_pages_export(args.gsc_pages_previous, earlier=True) if args.gsc_pages_previous else None
    if previous and (pages["has_previous"] or previous["has_previous"]):
        name = pages["file"] if pages["has_previous"] else previous["file"]
        raise InputProblem(f"{name} already holds two periods. Give that file alone as --gsc-pages, or two files with "
                           "one period each.")
    if previous and previous["rows"] == pages["rows"]:
        raise InputProblem("--gsc-pages and --gsc-pages-previous hold the same numbers. Give two different periods.")
    inventory = build_inventory(
        crawl, today, pages, previous,
        read_queries_export(args.gsc_queries) if args.gsc_queries else None,
        read_counts_export(args.gsc_links, "Top linked pages.csv", LINK_COUNTS, ("external_links", "linking_sites"))
        if args.gsc_links else None,
        read_counts_export(args.analytics, "Pages.csv", ANALYTICS_COUNTS, ("views",)) if args.analytics else None,
        _compile(args.post_pattern, "--post-pattern"), _compile(args.not_post_pattern, "--not-post-pattern"))

    names = [INVENTORY_FILE, "posts.csv", "other-pages.csv", TEMPLATE_FILE, "02_summary.md"]
    paths = [os.path.join(args.out, name) for name in names]
    save_json(paths[0], inventory)
    save_csv(paths[1], [post_row(p) for p in sorted(inventory["posts"], key=strength)], POST_COLUMNS)
    save_csv(paths[2], inventory["other_pages"], OTHER_COLUMNS)
    save_json(paths[3], decisions_template(inventory))
    save_text(paths[4], summary_markdown(inventory))

    examples = {"post": [(p["url"], p["kind_reason"]) for p in inventory["posts"]]}
    for other in inventory["other_pages"]:
        examples.setdefault(other["kind"], []).append((other["url"], other["kind_reason"]))
    for kind, count in inventory["counts"]["kinds"].items():
        print(f"{kind}: {count}")
        for url, reason in examples.get(kind, [])[:3]:
            print(f"  {url} ({reason})")
    for note in inventory["column_notes"]:
        print(note)
    for key, label in (("pages", "Export"), ("pages_previous", "Earlier period")):
        if inventory["exports"][key]:
            print("\n".join(join_lines(inventory["exports"][key], label)))
    print("Suggested: " + ", ".join(f"{a} {n}" for a, n in inventory["counts"]["suggested"].items()))
    for warning in inventory["warnings"]:
        print(f"Warning: {warning}")
    if not inventory["posts"]:
        print("Warning: no posts were found. Look at other-pages.csv, then run this step again with --post-pattern.")
    print("Saved: " + ", ".join(paths))
    return 0


# ---------------------------------------------------------------------------
# Step 3: finalize
# ---------------------------------------------------------------------------

def check_decisions(inventory: dict, data) -> tuple[list[dict], list[str], list[str]]:
    """(decisions in the order of the inventory, problems that stop the step, cautions that do not)."""
    if not isinstance(data, dict) or not isinstance(data.get("posts"), list):
        return [], ['the file needs a "posts" list, as in the template'], []
    posts = {p["url"]: p for p in inventory["posts"]}
    ok_urls = set(inventory["ok_urls"])
    problems, cautions, decisions = [], [], {}
    for number, raw in enumerate(data["posts"], 1):
        if not isinstance(raw, dict) or not isinstance(raw.get("url"), str):
            problems.append(f"entry {number} has no url")
            continue
        url = raw["url"].strip()
        url = url if url in posts else sitecrawl.normalize_url(url) or url
        if url not in posts:
            problems.append(f"{url}: not a post in the inventory")
        elif url in decisions:
            problems.append(f"{url}: listed more than once")
        else:
            entry = {"url": url, "priority": raw.get("priority")}
            for name in ("action", "merge_into", "redirect_to", "note"):
                value = raw.get(name)
                if value is not None and not isinstance(value, str):
                    problems.append(f"{url}: {name} must be text")
                entry[name] = value.strip() if isinstance(value, str) else ""
            entry["action"] = entry["action"].lower()
            for name in ("merge_into", "redirect_to"):
                entry[name] = sitecrawl.normalize_url(entry[name]) or entry[name]
            decisions[url] = entry
    problems += [f"{url}: no entry in the decisions file" for url in posts if url not in decisions]

    def leaving(url: str) -> bool:
        return url in decisions and decisions[url]["action"] in ("merge", "remove")

    for url, entry in decisions.items():
        post, action, note = posts[url], entry["action"], entry["note"]
        merge_into, redirect_to, priority = entry["merge_into"], entry["redirect_to"], entry["priority"]
        if action not in ACTIONS:
            problems.append(f'{url}: action is {"blank" if not action else repr(action)}. Use one of: {", ".join(ACTIONS)}')
            continue
        valid = isinstance(priority, int) and not isinstance(priority, bool) and priority in (1, 2, 3)
        if not valid and not (action == "keep" and priority in (None, "")):
            problems.append(f"{url}: priority must be 1, 2 or 3 for {action}")
        if action == "merge":
            if not merge_into:
                problems.append(f"{url}: merge needs merge_into, the post it goes into")
            elif merge_into == url:
                problems.append(f"{url}: merge_into is the post itself")
            elif merge_into not in posts:
                problems.append(f"{url}: merge_into {merge_into} is not a post in the inventory")
            elif leaving(merge_into):
                problems.append(f"{url}: merge_into {merge_into} is itself set to "
                                f"{decisions[merge_into]['action']}. Point to the post that stays")
            elif not posts[merge_into]["indexable"]:
                cautions.append(f"{url}: merges into {merge_into}, which search engines are told not to list "
                                f"({posts[merge_into]['not_indexable_reason']})")
        elif merge_into:
            problems.append(f"{url}: merge_into is filled in but the action is {action}")
        if redirect_to and action != "remove":
            problems.append(f"{url}: redirect_to is filled in but the action is {action}")
        elif redirect_to == url:
            problems.append(f"{url}: redirect_to is the post itself")
        elif redirect_to and redirect_to not in ok_urls:
            problems.append(f"{url}: redirect_to {redirect_to} did not return a working page in the crawl")
        elif redirect_to and leaving(redirect_to):
            problems.append(f"{url}: redirect_to {redirect_to} is itself set to {decisions[redirect_to]['action']}")
        if not note:
            if action != post["suggested"]:
                problems.append(f"{url}: the action ({action}) differs from the suggestion ({post['suggested']}), so it "
                                "needs a note saying why")
            elif action == "remove" and not redirect_to:
                problems.append(f"{url}: remove with no redirect_to needs a note saying why no other page fits")
            if "top_post" in post["flags"] and action in ("merge", "remove"):
                problems.append(f"{url}: a top post set to {action} needs a note saying why")
        if action == "remove" and not redirect_to and post["external_links"]:
            cautions.append(f"{url}: removed with no redirect, though {many(post['external_links'], 'link')} from other "
                            "sites point to it")
    return [decisions[url] for url in posts if url in decisions], problems, cautions


def final_rows(inventory: dict, decisions: list[dict]) -> list[dict]:
    posts = {p["url"]: p for p in inventory["posts"]}
    rows = [{**post_row(posts[d["url"]]), **d, "changed": d["action"] != posts[d["url"]]["suggested"]}
            for d in decisions]
    rows.sort(key=lambda r: (ACTION_ORDER.index(r["action"]), r["priority"] or 9, strength(r)))
    return rows


def redirect_rows(rows: list[dict]) -> list[dict]:
    found = []
    for row in rows:
        target = row["merge_into"] or row["redirect_to"]
        if target:
            why = "Merged into the new address" if row["action"] == "merge" else "Removed. The closest page takes over"
            found.append({"old_url": row["url"], "new_url": target, "reason": why})
    return found


def final_summary(inventory: dict, rows: list[dict], cautions: list[str]) -> dict:
    known = inventory["exports"]["pages"] is not None and any(r["traffic_known"] for r in rows)
    total = sum(r["clicks"] or 0 for r in rows)
    actions = {}
    for action in ACTION_ORDER:
        found = [r for r in rows if r["action"] == action]
        clicks = sum(r["clicks"] or 0 for r in found)
        actions[action] = {"posts": len(found), "priority": {str(n): sum(r["priority"] == n for r in found)
                                                             for n in (1, 2, 3)},
                           "clicks": clicks if known else None,
                           "share_of_clicks": round(clicks / total, 4) if known and total else None,
                           "traffic_not_known": sum(not r["traffic_known"] for r in found)}
    decided = {r["url"]: r for r in rows}
    return {
        "tool": TOOL, "blog": inventory["start_url"], "crawled_at": inventory["crawled_at"], "posts": len(rows),
        "traffic_known": known, "clicks": total if known else None, "warnings": inventory["warnings"],
        "cautions": cautions, "actions": actions,
        "suggestions_changed": sum(r["changed"] for r in rows),
        "changed": [{"url": r["url"], "suggested": r["suggested"], "action": r["action"], "note": r["note"]}
                    for r in rows if r["changed"]],
        "redirects": len(redirect_rows(rows)),
        "removed_without_redirect": [r["url"] for r in rows if r["action"] == "remove" and not r["redirect_to"]],
        # A fix is not worth making on a post that is about to go.
        "fixes_on_posts_that_stay": dict(Counter(
            f for r in rows if r["action"] not in ("merge", "remove") for f in r["flags"] if f in FIX_FLAGS).most_common()),
        "topic_groups": [{"id": g["id"], "suggested_primary": g["primary"],
                          "posts": [{"url": u, "action": decided[u]["action"], "merge_into": decided[u]["merge_into"]}
                                    for u in g["posts"]]} for g in inventory["topic_groups"]],
    }


def final_markdown(summary: dict) -> str:
    lines = ["# Blog audit: decisions", "", f"Blog: {summary['blog']}. {many(summary['posts'], 'post')}, crawled "
             f"{summary['crawled_at'][:10]}.", ""]
    if summary["warnings"] or summary["cautions"]:
        lines += ["## Read this first", ""] + [f"- {w}" for w in summary["warnings"] + summary["cautions"]] + [""]
    rows = []
    for action, facts in summary["actions"].items():
        share = facts["share_of_clicks"]
        rows.append([action, facts["posts"], *facts["priority"].values(), _number(facts["clicks"]),
                     "" if share is None else percent(share, 1), facts["traffic_not_known"]])
    lines += ["## Actions", ""] + md_table(["Action", "Posts", "Priority 1", "Priority 2", "Priority 3", "Clicks",
                                            "Share of clicks", "Traffic not known"], rows)
    lines += ["", f"Redirects to set up: {summary['redirects']}. Removed with no redirect: "
                  f"{len(summary['removed_without_redirect'])}.", ""]
    lines += [f"## Suggestions changed: {summary['suggestions_changed']}", ""]
    if summary["changed"]:
        lines += md_table(["Post", "Suggested", "Decided", "Why"],
                          [[c["url"], c["suggested"], c["action"], c["note"]] for c in summary["changed"]]) + [""]
    if summary["topic_groups"]:
        lines += ["## Topic groups", ""]
        for group in summary["topic_groups"]:
            lines.append(f"- **{group['id']}**")
            for post in group["posts"]:
                goal = f" into {post['merge_into']}" if post["merge_into"] else ""
                lines.append(f"  - {post['url']}: {post['action']}{goal}")
        lines.append("")
    if summary["fixes_on_posts_that_stay"]:
        lines += ["## Fixes on the posts that stay", ""]
        lines += md_table(["Fix", "Posts"], [[FIX_FLAGS[f], n] for f, n in summary["fixes_on_posts_that_stay"].items()]) + [""]
    return "\n".join(lines)


def cmd_finalize(args) -> int:
    inventory = load_json(os.path.join(args.out, INVENTORY_FILE), "Run the inventory step first.")
    if not isinstance(inventory, dict) or inventory.get("tool") != TOOL:
        raise InputProblem(f"{INVENTORY_FILE} in {args.out} was not written by the inventory step.")
    path = args.decisions or os.path.join(args.out, DECISIONS_FILE)
    if not os.path.exists(path) and os.path.exists(os.path.join(args.out, path)):
        path = os.path.join(args.out, path)
    data = load_json(path, f"Copy {TEMPLATE_FILE} to {DECISIONS_FILE} and fill it in.")
    decisions, problems, cautions = check_decisions(inventory, data)
    if problems:
        raise InputProblem(f"{path} is not ready. {many(len(problems), 'problem')}:\n"
                           + "\n".join(f"  - {p}" for p in problems) + "\nNothing was written.")
    rows = final_rows(inventory, decisions)
    summary = final_summary(inventory, rows, cautions)
    paths = [os.path.join(args.out, name)
             for name in ("blog-audit.csv", "redirects.csv", "04_summary.json", "04_summary.md")]
    save_csv(paths[0], rows, FINAL_COLUMNS)
    save_csv(paths[1], redirect_rows(rows), REDIRECT_COLUMNS, for_excel=False)
    save_json(paths[2], summary)
    save_text(paths[3], final_markdown(summary))
    print("Decided: " + ", ".join(f"{a} {f['posts']}" for a, f in summary["actions"].items()))
    print(f"Suggestions changed: {summary['suggestions_changed']}. Redirects: {summary['redirects']}.")
    for caution in cautions:
        print(f"Caution: {caution}")
    print("Saved: " + ", ".join(paths))
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Audit a blog: crawl it, take stock of its posts, check the decisions.")
    commands = parser.add_subparsers(dest="command", required=True)

    crawl = commands.add_parser("crawl", help="read the blog and save what was seen")
    sitecrawl.add_crawl_arguments(crawl)
    crawl.add_argument("--whole-site", action="store_true",
                       help="read the whole site, not only the folder of the start URL")
    crawl.add_argument("--check-assets", action="store_true",
                       help="also check that images, scripts and stylesheets load")

    inventory = commands.add_parser("inventory", help="count, join the exports, flag and suggest")
    inventory.add_argument("--out", required=True, help="the folder the crawl step wrote to")
    inventory.add_argument("--gsc-pages", metavar="FILE", help="Search Console Pages export, CSV or zip; one period or two")
    inventory.add_argument("--gsc-pages-previous", metavar="FILE", help="the same export for an earlier period")
    inventory.add_argument("--gsc-queries", metavar="FILE", help="queries; joined to posts only if it has a page column")
    inventory.add_argument("--gsc-links", metavar="FILE", help='the "Top linked pages" export of the Links report')
    inventory.add_argument("--analytics", metavar="FILE", help="any analytics export with a page and a views column")
    inventory.add_argument("--post-pattern", metavar="REGEX", help="URLs that match are posts")
    inventory.add_argument("--not-post-pattern", metavar="REGEX", help="URLs that match are not posts; wins over the other")
    inventory.add_argument("--today", metavar="YYYY-MM-DD", help="date to count ages to (default: the day of the crawl)")

    finalize = commands.add_parser("finalize", help="check the decisions and write the final sheet")
    finalize.add_argument("--out", required=True, help="the folder of this run")
    finalize.add_argument("--decisions", metavar="FILE", help=f"the filled file (default: {DECISIONS_FILE} in the folder)")
    return parser


def main(argv: list[str] | None = None, fetch=sitecrawl.http_fetch, sleep=time.sleep) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "crawl":
            return cmd_crawl(args, fetch, sleep)
        return cmd_inventory(args) if args.command == "inventory" else cmd_finalize(args)
    except InputProblem as e:
        print(str(e), file=sys.stderr)
        return 2
    except OSError as e:
        print(f"Could not read or write {e.filename or 'a file'}: {e.strerror or e}.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
