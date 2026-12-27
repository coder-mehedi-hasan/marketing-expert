#!/usr/bin/env python3
"""Technical SEO audit: crawl a site, check it, and turn the findings into a fix list.

Four steps. The agent reads and decides between the third and the last.

  1. crawl     Read the site, politely, with sitecrawl.py    -> 01_crawl.json and three CSV files
  2. speed     Optional: test sample pages with Google's
               PageSpeed Insights API                        -> 02_speed.json, speed.csv
  3. checks    Run every check, join the user's Search
               Console export, compare with an old audit     -> 03_findings.json, 03_findings.md, CSV lists,
                                                                03_plan.template.json
  4. finalize  Check the filled 03_plan.json                 -> 04_audit.json, 04_summary.md, fix-list.csv,
                                                                fix-urls.csv

Usage:
    python3 tech_audit.py crawl --url https://example.com --out audit-out
    python3 tech_audit.py speed --out audit-out
    python3 tech_audit.py checks --out audit-out --gsc Pages.csv
    python3 tech_audit.py finalize --out audit-out

Every check says what it rests on: a page of Google's documentation, a web standard,
or a rule of thumb. The script counts. It does not know what is on purpose, and it
prints no health score.

Standard library only. Python 3.8+. Only the speed step needs a key, and it reads the
key from an environment variable.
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
from dataclasses import dataclass, field
from datetime import date
from typing import Callable
from urllib.parse import urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagespeed  # noqa: E402
import sitecrawl  # noqa: E402
from gscexport import InputProblem, Site, join_pages, read_pages_export  # noqa: E402
from sitecrawl import normalize_url  # noqa: E402

TOOL = "seo-technical-audit"

# Documented by Google, read on the dates given in SOURCES below.
MAX_HOPS_GOOGLE = 10                        # redirect hops Google's crawlers follow by default
GOOGLEBOT_HTML_BYTES = 2 * 1024 * 1024      # Googlebot reads the first 2MB of an HTML file, uncompressed
SITEMAP_MAX_URLS = 50_000                   # addresses in one sitemap file
SITEMAP_SMALL_SITE = 500                    # about this many pages or fewer: a sitemap may not be needed
TTFB_ROUGH_GUIDE_MS = 800                   # web.dev: "as a rough guide" most sites should answer within this
TTFB_POOR_MS = 1800                         # web.dev: more than this is poor
LAB_SCORE_POOR = 50                         # Lighthouse: 0 to 49 is poor
LAB_SCORE_GOOD = 90                         # Lighthouse: 50 to 89 needs improvement, 90 and up is good

# Rules of thumb. No search engine publishes these numbers.
JS_EMPTY_WORDS = 50                         # fewer words than this on a page with app markup: probably built by JavaScript
MOSTLY_JAVASCRIPT_SHARE = 0.5               # share of such pages at which the other findings rest on near-empty pages
CHAIN_HOPS = 2                              # redirect hops that make a chain
MANY_TO_ONE_MIN = 5                         # pages naming one same other page as canonical, at least
DUP_MIN_WORDS = 50                          # words a page needs before its text is compared with other pages
DEEP_CLICKS = 3                             # more clicks than this from the start page is deep
LASTMOD_SAME_MIN = 10                       # entries sharing one lastmod value before it looks stamped by a machine
TITLE_LONG, TITLE_SHORT = 60, 15            # characters
DESCRIPTION_LONG, DESCRIPTION_SHORT = 160, 50   # characters
THIN_WORDS = 100                            # fewer words than this: worth a look
URL_LONG = 115                              # characters of the whole address
COMPRESS_MIN_BYTES = 1024                   # smaller files gain little from compression
LARGE_IMAGE_BYTES = 200_000                 # one image
LARGE_TEXT_ASSET_BYTES = 300_000            # one script or stylesheet, as sent
NOTE_MIN = 15                               # characters of a note that explains an unusual decision

# How much is shown.
EXAMPLES_KEPT, EXAMPLES_SHOWN = 10, 3       # examples of one finding in the JSON and in the Markdown
SECTIONS_KEPT = 5                           # sections of the site named for one finding
MEMBERS_NAMED = 4                           # pages named for one group of duplicates
SOURCES_NAMED = 3                           # linking pages named for one broken link
NEVER_MET_KEPT = 50                         # addresses with clicks that the crawl never met
FACTS_KEPT = 10                             # lines of extra facts in one finding
DEPTHS_NAMED = 8                            # clicks from the start page up to which each depth has its own line
SPEED_MAX_URLS = 8                          # pages sent to the speed test
SPEED_SECONDS = (10, 40)                    # rule of thumb: how long one speed test takes

LEVELS = ("blocker", "problem", "improve", "note")
GROUPS = ("access", "links", "indexing", "sitemaps", "tags", "international", "speed")
UNITS = ("URLs", "links", "pages", "files", "groups", "lines", "methods")
BASES = {"documented": "Documented by Google", "standard": "Web standard", "widely_reported": "Widely reported",
         "rule_of_thumb": "Rule of thumb"}
DECISIONS = ("fix", "intended", "ask", "later")
OWNERS = ("developer", "content", "hosting", "seo")

CRAWL_FILE, SPEED_FILE, FINDINGS_FILE = sitecrawl.CRAWL_FILE, "02_speed.json", "03_findings.json"
TEMPLATE_FILE, PLAN_FILE = "03_plan.template.json", "03_plan.json"

# The pages of Google's documentation that the checks rest on, with the date each was read.
SOURCES = {
    "robots": "Google: robots.txt specification (developers.google.com/crawling/docs/robots-txt/robots-txt-spec, "
              "read 2026-12-25)",
    "status": "Google: HTTP status codes and Google's crawlers "
              "(developers.google.com/crawling/docs/troubleshooting/http-status-codes, read 2026-12-26)",
    "redirects": "Google: Redirects and Google Search "
                 "(developers.google.com/search/docs/crawling-indexing/301-redirects, read 2026-12-26)",
    "canonical": "Google: Consolidate duplicate URLs "
                 "(developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls, read 2026-12-25)",
    "sitemap": "Google: Build and submit a sitemap "
               "(developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap, read 2026-12-26)",
    "sitemap_overview": "Google: sitemaps overview page (read 2026-12-26)",
    "robots_meta": "Google: Robots meta tag "
                   "(developers.google.com/search/docs/crawling-indexing/robots-meta-tag, read 2026-12-26)",
    "noindex": "Google: Block search indexing with noindex (read 2026-12-25)",
    "links": "Google: Link best practices "
             "(developers.google.com/search/docs/crawling-indexing/links-crawlable, read 2026-12-26)",
    "url": "Google: URL structure (developers.google.com/search/docs/crawling-indexing/url-structure, read 2026-12-26)",
    "javascript": "Google: JavaScript SEO basics "
                  "(developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics, "
                  "read 2026-12-25)",
    "hreflang": "Google: Localized versions of your pages "
                "(developers.google.com/search/docs/specialty/international/localized-versions, read 2026-12-26)",
    "title": "Google: title links page (read 2026-12-26)",
    "snippet": "Google: snippets page (read 2026-12-26)",
    "images": "Google: Image best practices "
              "(developers.google.com/search/docs/appearance/google-images, read 2026-12-26)",
    "structured": "Google: Introduction to structured data (read 2026-12-26)",
    "googlebot": "Google: Googlebot "
                 "(developers.google.com/search/docs/crawling-indexing/googlebot, read 2026-12-26)",
    "experience": "Google: Page experience "
                  "(developers.google.com/search/docs/appearance/page-experience, read 2026-12-26)",
    "ttfb": "Google: Time to First Byte (web.dev/articles/ttfb, read 2026-12-26)",
    "vitals": "Google: Web Vitals (web.dev/articles/vitals) and Page experience "
              "(developers.google.com/search/docs/appearance/page-experience), read 2026-12-26",
    "lighthouse": "Google: Lighthouse performance scoring "
                  "(developer.chrome.com/docs/lighthouse/performance/performance-scoring, read 2026-12-26)",
    "helpful": "Google: Creating helpful, reliable, people-first content "
               "(developers.google.com/search/docs/fundamentals/creating-helpful-content, read 2026-12-25)",
    "mobile": "Google: Mobile-first indexing "
              "(developers.google.com/search/docs/crawling-indexing/mobile/mobile-sites-mobile-first-indexing, "
              "read 2026-12-26)",
}

# The language and region codes that hreflang accepts. Source of both lists: the IANA Language Subtag Registry
# (iana.org/assignments/language-subtag-registry), file dated 2026-12-19, read on 2026-12-26.
REGISTRY_DATE = "2026-12-19"
# Two-letter language codes (ISO 639-1): 184.
LANGUAGES = frozenset("""
aa ab ae af ak am an ar as av ay az ba be bg bi bm bn bo br bs ca ce ch co cr cs cu cv cy da de dv dz ee el en eo es et
eu fa ff fi fj fo fr fy ga gd gl gn gu gv ha he hi ho hr ht hu hy hz ia id ie ig ii ik io is it iu ja jv ka kg ki kj kk
kl km kn ko kr ks ku kv kw ky la lb lg li ln lo lt lu lv mg mh mi mk ml mn mr ms mt my na nb nd ne ng nl nn no nr nv ny
oc oj om or os pa pi pl ps pt qu rm rn ro ru rw sa sc sd se sg sh si sk sl sm sn so sq sr ss st su sv sw ta te tg th ti
tk tl tn to tr ts tt tw ty ug uk ur uz ve vi vo wa wo xh yi yo za zh zu
""".split())
# Codes the registry marks as deprecated, with the code to use now.
OLD_LANGUAGES = {"in": "id", "iw": "he", "ji": "yi", "jw": "jv", "mo": "ro", "bh": None}
# Two-letter region codes (ISO 3166-1 Alpha 2, officially assigned): 249.
REGIONS = frozenset("""
AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD
CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF
GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN
KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA
NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI
SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI
VN VU WF WS YE YT ZA ZM ZW
""".split())
RESERVED_REGIONS = ("EU", "UN", "UK")       # named on Google's page as having no effect

# Rules of the robots meta tag that Google's page lists, and those it says are ignored.
ROBOTS_RULES = frozenset("all index follow noindex nofollow none nosnippet indexifembedded max-snippet max-image-preview "
                         "max-video-preview notranslate noimageindex unavailable_after".split())
IGNORED_ROBOTS_RULES = ("noarchive", "nocache", "nositelinkssearchbox")

ISSUE_COLUMNS = ["check", "level", "url", "detail", "page", "section", "status", "clicks", "impressions", "change"]
INDEX_COLUMNS = ["url", "status", "indexable", "reasons", "canonical", "canonical_status", "meta_robots", "x_robots",
                 "googlebot_allowed", "in_sitemap", "inlinks", "depth", "title", "words", "clicks", "impressions"]
REDIRECT_COLUMNS = ["start_url", "hops", "path", "final_url", "final_status", "kind", "linked_from", "in_sitemap"]
BROKEN_COLUMNS = ["source_page", "target", "status", "anchor_text", "kind"]
HREFLANG_COLUMNS = ["page", "code", "target", "method", "valid", "target_status", "returns"]
CHANGE_COLUMNS = ["check", "level", "url", "change", "detail", "page"]
SPEED_COLUMNS = ["url", "strategy", "why_picked", "lab_score", "lcp", "cls", "tbt", "fcp", "speed_index", "field_of",
                 "field_lcp", "field_lcp_category", "field_inp", "field_inp_category", "field_cls", "field_cls_category",
                 "error"]
FIX_COLUMNS = ["priority", "owner", "id", "title", "level", "count", "unit", "pages_affected", "clicks", "why", "fix",
               "example_1", "example_2", "example_3", "basis", "source", "note"]
FIX_URL_COLUMNS = ["priority", "owner", "id", "level", "url", "detail", "page", "clicks"]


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


def save_csv(path: str, columns: list[str], rows) -> None:
    with open(path, "w", encoding="utf-8", errors="replace", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows([_cell(row.get(column)) for column in columns] for row in rows)


def many(n, one: str, more: str | None = None) -> str:
    """"1 page", "1,200 pages"."""
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def counted(n: int, unit: str) -> str:
    """"1 file", "3 files", for a unit from UNITS."""
    return many(n, unit[:-1], unit)


def percent(share: float) -> str:
    return f"{share * 100:.0f}%"


def md(text) -> str:
    """Text that cannot break a Markdown table or list."""
    return sitecrawl.collapse(str("" if text is None else text)).replace("|", "\\|")


def origin(url: str) -> str:
    return "{0.scheme}://{0.netloc}".format(urlsplit(url))


def bare_host(host: str) -> str:
    return host[4:] if host.startswith("www.") else host


def section_of(url: str) -> str:
    """The first folder of the path, such as "/blog/". "/" for a page at the top level."""
    segments = [s for s in urlsplit(url).path.split("/") if s]
    return f"/{segments[0]}/" if len(segments) > 1 else "/"


def parse_day(text: str) -> date:
    try:
        return date(*map(int, re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", text).groups()))
    except (AttributeError, ValueError):
        raise argparse.ArgumentTypeError(f"{text} is not a date in the form YYYY-MM-DD") from None


# ---------------------------------------------------------------------------
# Site facts, worked out once from the crawl
# ---------------------------------------------------------------------------

def noindex_in(directives) -> bool:
    return "noindex" in directives or "none" in directives


def robots_sources(record: dict) -> dict[str, list[str]]:
    """The indexing rules that count for Google, by the place they stand in."""
    meta = record["page"]["meta_robots"] if record["page"] else {}
    sources = {"robots tag": meta.get("robots", []), "googlebot tag": meta.get("googlebot", []),
               "X-Robots-Tag": record["x_robots"].get("*", []),
               "X-Robots-Tag for googlebot": record["x_robots"].get("googlebot", [])}
    return {place: rules for place, rules in sources.items() if rules}


def canonical_targets(record: dict) -> list[str]:
    """Every canonical address the page gives, HTML first, then the header. Unusable ones are left out."""
    html = [c["url"] for c in record["page"]["canonicals"]] if record["page"] else []
    return [url for url in html + [record["header_canonical"]] if url]


def refresh_away(record: dict) -> dict | None:
    """The meta refresh of a page when it leads to another address."""
    refresh = record["page"]["meta_refresh"] if record["page"] else None
    return refresh if refresh and refresh["url"] and refresh["url"] != record["url"] else None


# Why the crawl did not read an address, by the reason it recorded.
UNREAD = {"robots": "blocked by robots.txt", "limit": "over the page limit", "interrupted": "left when the crawl was stopped",
          "excluded": "outside the chosen part of the site", "depth": "beyond the depth limit",
          "nofollow": "reached only by a nofollow link", "too_long": "with too long an address",
          "query_variants_limit": "over the limit of query strings"}


class Facts:
    """What the checks need to know about the site, worked out from one crawl.

    `traffic` maps a crawled URL to its clicks and impressions, when an export was given.
    `speed` is the content of 02_speed.json, or None.
    """

    def __init__(self, crawl: dict, today: date, traffic: dict | None = None, speed: dict | None = None):
        self.crawl, self.today, self.traffic, self.speed = crawl, today, traffic, speed
        self.settings = crawl["meta"]["settings"]
        self.records = {r["url"]: r for r in crawl["pages"]}
        self.html = [r for r in crawl["pages"] if r["status"] == 200 and r["page"]]
        self.not_fetched = {n["url"]: n for n in crawl["not_fetched"]}
        chain = crawl["start_chain"]
        self.start = chain[-1]["url"] if chain else crawl["meta"]["start_url"]
        self.root = origin(self.start)
        self.https = self.root.startswith("https:")
        self.scope_host = crawl["meta"]["scope_host"]
        self._robots: dict[str, sitecrawl.Robots | None] = {}
        for record in [crawl["robots"], *crawl["robots_other_hosts"]]:
            if record:
                self._robots[origin(record["url"])] = self._rebuild_robots(record)
        self._link_pages()
        self.verdicts = {url: self._indexability(record) for url, record in self.records.items()}
        self.indexable = [r for r in self.html if self.verdicts[r["url"]]["indexable"]]
        self.redirects = {url: self._resolve(url) for url, r in self.records.items() if 300 <= r["status"] < 400}
        self.sitemap_entries = crawl["sitemaps"]["urls"]
        self.alternates = self._gather_alternates()

    # -- scope and robots.txt --------------------------------------------------

    def in_scope(self, url: str) -> bool:
        """The same answer the crawler gave when it chose what to fetch."""
        host = urlsplit(url).netloc
        if host == self.scope_host:
            return True
        site = bare_host(self.scope_host)
        return bool(self.crawl["meta"]["include_subdomains"]) and (host == site or host.endswith("." + site))

    @staticmethod
    def _rebuild_robots(record: dict) -> sitecrawl.Robots | None:
        """The rules of one robots.txt as the crawl kept them. None when the file could not be read."""
        if record["state"] == "unreachable":
            return None
        lines = []
        for group in record["groups"]:
            lines += [f"User-agent: {agent}" for agent in group["user_agents"]]
            lines += [f"{rule['type']}: {rule['path']}" for rule in group["rules"]]
            if not group["rules"]:
                lines.append("disallow:")       # keeps this group apart from the next one
        return sitecrawl.Robots.parse("\n".join(lines))

    def googlebot(self, url: str) -> tuple[bool | None, str | None]:
        """(may Googlebot fetch it, the rule that decides). None when robots.txt gave no answer."""
        record = self.records.get(url)
        if record and record["robots"]["googlebot"] is not None:
            return record["robots"]["googlebot"], record["robots"]["googlebot_rule"]
        robots = self._robots.get(origin(url))
        if robots is None:
            return None, None
        verdict = robots.matching_rule(url, "googlebot")
        return verdict["allowed"], verdict["rule"]

    # -- links -----------------------------------------------------------------

    def _link_pages(self) -> None:
        """target -> page -> its links to the target. A page's links to itself are left out."""
        self.inlinks: dict[str, dict[str, list[dict]]] = {}
        for record in self.html:
            rules = record["page"]["meta_robots"]["robots"] + record["x_robots"]["*"]
            page_nofollow = "nofollow" in rules or "none" in rules
            for link in record["page"]["links"]:
                if link["internal"] and link["url"] != record["url"]:
                    entry = {**link, "follow": not (page_nofollow or "nofollow" in link["rel"])}
                    self.inlinks.setdefault(link["url"], {}).setdefault(record["url"], []).append(entry)

    def clicks(self, url: str) -> int:
        return (self.traffic or {}).get(url, {}).get("clicks") or 0

    def by_weight(self, urls) -> list[str]:
        """Most clicks first, then most pages linking to it."""
        return sorted(urls, key=lambda u: (-self.clicks(u), -len(self.inlinks.get(u, ())), u))

    def linking(self, target: str) -> list[str]:
        return self.by_weight(self.inlinks.get(target, ()))

    def linked_from(self, target: str) -> str:
        """"linked from 6 pages, such as X ("anchor")"."""
        pages = self.linking(target)
        if not pages:
            return "no crawled page links to it"
        named = "; ".join(f"{page} (\"{self.inlinks[target][page][0]['text']}\")" for page in pages[:SOURCES_NAMED])
        return f"linked from {many(len(pages), 'page')}: {named}" + (" and more" if len(pages) > SOURCES_NAMED else "")

    def why_unread(self, url: str) -> str:
        """Why nothing is known about an address."""
        if url in self.records:
            return "broken off while it was read"
        if url in self.not_fetched:
            return UNREAD.get(self.not_fetched[url]["reason"], self.not_fetched[url]["reason"])
        return "not met by the crawl" if self.in_scope(url) else "on another site"

    # -- redirects ---------------------------------------------------------------

    def _resolve(self, url: str) -> dict:
        """Follow the redirects from `url` through the fetched pages.

        kind: ok (one hop to a working page), chain (two hops or more), loop, too_long (more
        hops than Google follows), to_error, leaves_site, or not_followed (the crawl did not
        fetch the end). For the last two the final status is unknown.
        """
        hops, seen, here = [], set(), url
        while here in self.records and here not in seen and self.records[here]["redirect_to"]:
            seen.add(here)
            hops.append({"url": here, "status": self.records[here]["status"]})
            here = self.records[here]["redirect_to"]
        end = self.records.get(here)
        status = end["status"] if end else None
        if here in seen:
            kind = "loop"
        elif len(hops) > MAX_HOPS_GOOGLE:
            kind = "too_long"
        elif end is None:
            kind = "not_followed" if self.in_scope(here) else "leaves_site"
        elif not 200 <= status < 300:
            kind = "to_error"
        else:
            kind = "chain" if len(hops) >= CHAIN_HOPS else "ok"
        return {"hops": hops, "final_url": here, "final_status": status, "kind": kind}

    # -- indexability --------------------------------------------------------------

    def _indexability(self, record: dict) -> dict:
        """What the page asks for, not whether Google has indexed it: a crawl cannot know that."""
        status, reasons = record["status"], []
        if 300 <= status < 400:
            reasons.append("redirect")
        elif status >= 500 or status == 429:
            reasons.append("server_error")
        elif status >= 400:
            reasons.append("client_error")
        elif status == 0 or record["error"]:
            reasons.append("network_error")
        elif status != 200:
            reasons.append("other_status")
        elif not record["is_html"]:
            reasons.append("not_html")
        refresh = refresh_away(record) if status == 200 else None
        if refresh and refresh["seconds"] == 0:
            reasons.append("meta_refresh")      # Google reads it as a permanent redirect
        if 200 <= status < 300 and any(noindex_in(rules) for rules in robots_sources(record).values()):
            reasons.append("noindex")
        targets = canonical_targets(record) if 200 <= status < 300 else []
        canonical = targets[0] if targets else None
        if canonical and canonical != record["url"]:
            reasons.append("canonical_elsewhere")
        if self.googlebot(record["url"])[0] is False:
            reasons.append("blocked_for_googlebot")
        return {"indexable": not reasons, "reasons": reasons, "canonical": canonical}

    def has(self, url: str, reason: str) -> bool:
        return reason in self.verdicts.get(url, {"reasons": ()})["reasons"]

    def fault_of(self, url: str) -> str | None:
        """Why a fetched URL is a bad target for a canonical or hreflang, "" when it is fine, None when unknown."""
        if self.googlebot(url)[0] is False:
            return "Googlebot may not fetch it"
        record = self.records.get(url)
        if record is None:
            return None
        if url in self.redirects:
            return f"it redirects ({record['status']}) to {record['redirect_to'] or 'no usable address'}"
        if record["status"] >= 400:
            return f"it answers {record['status']}"
        if record["status"] == 0:
            return f"it gave no answer ({record['error']})"
        if record["error"]:
            return None                 # the answer broke off, so nothing on the page is known
        if self.has(url, "meta_refresh"):
            return f"it redirects at once by meta refresh to {record['page']['meta_refresh']['url']}"
        return "it carries noindex" if self.has(url, "noindex") else ""

    # -- hreflang ----------------------------------------------------------------------

    def _gather_alternates(self) -> dict[str, list[dict]]:
        """page -> its language versions, from the HTML, the Link header and the sitemaps."""
        found: dict[str, list[dict]] = {}

        def add(page: str, method: str, code: str, raw: str, url: str | None) -> None:
            entry = {"code": code.strip().lower(), "raw": raw, "url": url, "method": method}
            if entry not in found.setdefault(page, []):
                found[page].append(entry)

        for record in self.records.values():
            if record["status"] != 200:
                continue
            for alternate in record["page"]["hreflang"] if record["page"] else []:
                add(record["url"], "html", alternate["hreflang"], alternate["href_raw"], alternate["url"])
            for alternate in record["header_hreflang"]:
                add(record["url"], "header", alternate["hreflang"], alternate["href_raw"], alternate["url"])
        for entry in self.sitemap_entries:
            for alternate in entry.get("alternates", []) if entry["url"] else []:
                add(entry["url"], "sitemap", alternate["hreflang"], alternate["href"], normalize_url(alternate["href"]))
        return found

    def lists_back(self, target: str, page: str) -> bool:
        return any(a["url"] == page for a in self.alternates.get(target, []))


# ---------------------------------------------------------------------------
# The table of checks
# ---------------------------------------------------------------------------

class NotRun(Exception):
    """A check that had nothing to look at. The text says why."""


@dataclass
class Found:
    """What one check saw. `items` holds one entry for each URL, line or file at fault."""
    items: list[dict]
    unchecked: Counter = field(default_factory=Counter)     # why something could not be judged -> how often
    facts: list[str] = field(default_factory=list)      # extra lines for the report
    level: str | None = None                            # replaces the check's default level

    @property
    def could_not_check(self) -> int:
        return sum(self.unchecked.values())


@dataclass(frozen=True)
class Check:
    id: str
    group: str
    level: str
    title: str
    unit: str
    basis: str
    source: str
    why: str
    fix: str
    threshold: str | None
    run: Callable[[Facts], Found]


CHECKS: list[Check] = []


def check(id, group, level, title, unit, basis, source, why, fix, threshold=None):
    """Put the function below it into the table of checks."""
    def register(function):
        CHECKS.append(Check(id, group, level, title, unit, basis, SOURCES.get(source, source), why, fix, threshold,
                            function))
        return function
    return register


def item(url: str, detail: str, pages=None, **more) -> dict:
    """One entry of a finding. `pages` are the pages to open to fix it: by default the URL itself.

    `group` ties entries together when the finding counts groups. `key` tells two entries
    with the same URL apart in the comparison with an earlier audit.
    """
    pages = [url] if pages is None else list(pages)
    entry = {"url": url, "detail": detail, "page": pages[0] if pages else "", **more}
    if len(pages) > 1:
        entry["pages"] = pages
    return entry


def pages_of(entry: dict) -> list[str]:
    return entry.get("pages") or ([entry["page"]] if entry["page"] else [])


def grouped(groups, describe) -> list[dict]:
    """Entries for groups of records that share something. `describe` gives the detail for one group."""
    items = []
    for number, records in enumerate(groups, 1):
        items += [item(r["url"], describe(records), group=number) for r in records]
    return items


def named(urls: list[str], limit: int) -> str:
    """The first addresses of a list, and how many more there are."""
    return ", ".join(urls[:limit]) + (f" and {len(urls) - limit:,} more" if len(urls) > limit else "")


def group_examples(items: list[dict], most: int) -> list[dict]:
    """One example for each group of entries: its members and what they share."""
    groups: dict = {}
    for entry in items:
        groups.setdefault(entry["group"], []).append(entry)
    return [{"url": members[0]["url"], "detail": members[0].get("shared", members[0]["detail"]),
             "members": [entry["url"] for entry in members]} for members in list(groups.values())[:most]]


def example_name(example: dict) -> str:
    """The address of an example, or the members of a group."""
    return named(example["members"], MEMBERS_NAMED) if "members" in example else example["url"]


def same(records, key) -> list[list[dict]]:
    """Groups of 2 or more records with the same key, largest first. A key of None joins no group."""
    groups: dict = {}
    for record in records:
        value = key(record)
        if value is not None:
            groups.setdefault(value, []).append(record)
    return sorted((g for g in groups.values() if len(g) > 1), key=len, reverse=True)


def top_lines(counts: Counter, unit: str) -> list[str]:
    return [f"{name}: {many(n, unit)}" for name, n in counts.most_common(FACTS_KEPT)]


THUMB = "No search engine publishes this as a rule"

# -- access ---------------------------------------------------------------------


def robots_record(site: Facts) -> dict:
    if not site.crawl["robots"]:
        raise NotRun("robots.txt was not read in this crawl")
    return site.crawl["robots"]


@check("robots-unreachable", "access", "blocker", "robots.txt cannot be read", "files", "documented", "robots",
       "Google stops crawling a site while robots.txt answers with a server error, 429 or nothing. For up to 30 days it "
       "uses the last good copy.",
       "Make the server answer /robots.txt with status 200, or with 404 if there is no such file.")
def robots_unreachable(site):
    robots = robots_record(site)
    if robots["state"] != "unreachable":
        return Found([])
    return Found([item(robots["url"], robots["error"] or f"status {robots['status']}", [])])


@check("robots-blocks-all", "access", "blocker", "robots.txt blocks the whole site", "files", "documented", "robots",
       "Crawlers that obey the file may not read the pages. A blocked address can still show up in Google, without its "
       "content.",
       "Remove the Disallow rule for / if the site should be found. A test copy left open in search is a separate "
       "question: protect it with a password.")
def robots_blocks_all(site):
    robots = robots_record(site)
    blocked = [agent for agent in ("googlebot", "*") if agent in robots["blocks_everything_for"]]
    if not blocked:
        return Found([])
    detail = "/ is disallowed for " + " and ".join(blocked)
    if "googlebot" not in blocked:
        detail += ". Googlebot has rules of its own and may fetch it"
    return Found([item(robots["url"], detail, [])])


@check("robots-redirect-limit", "access", "problem", "robots.txt sits behind too many redirects", "files", "documented",
       "robots", "Google follows at least five redirects to reach robots.txt, then treats the file as missing. Its rules "
       "then do not count.",
       "Serve robots.txt directly at the address of the site, with no redirect.", "more than 5 redirect hops")
def robots_redirect_limit(site):
    robots = robots_record(site)
    if robots["state"] != "redirect_limit":
        return Found([])
    return Found([item(robots["url"], f"{many(len(robots['redirect_hops']), 'redirect')} and no file at the end", [])])


@check("robots-is-html", "access", "problem", "robots.txt is a web page", "files", "rule_of_thumb", THUMB,
       "The address answers with an HTML page, often the site's own error page. Any rules meant for crawlers cannot be "
       "read from it as intended.",
       "Put a plain text file at /robots.txt, or let the address answer 404 when no rules are needed.")
def robots_is_html(site):
    robots = robots_record(site)
    bad = robots["state"] == "ok" and robots["looks_like_html"]
    return Found([item(robots["url"], "status 200 with HTML", [])] if bad else [])


@check("robots-too-big", "access", "problem", "robots.txt is too long", "files", "documented", "robots",
       "Google reads the first 500 KiB of the file and ignores the rest, so rules near the end do not count.",
       "Shorten the file. A few patterns with * can stand in for long lists of addresses.", "more than 500 KiB")
def robots_too_big(site):
    robots = robots_record(site)
    return Found([item(robots["url"], f"{robots['size_bytes']:,} bytes", [])] if robots["truncated"] else [])


def is_delay(line: dict) -> bool:
    return line["text"].lower().startswith("crawl-delay")


@check("robots-unknown-lines", "access", "improve", "robots.txt holds lines Google does not read", "lines", "documented",
       "robots", "Google supports only user-agent, allow, disallow and sitemap. A noindex line in robots.txt does nothing "
       "there. Some lines may be meant for other search engines.",
       "Correct misspelled lines and remove dead ones. To keep a page out of search, use a noindex tag on the page.")
def robots_unknown_lines(site):
    robots = robots_record(site)
    if robots["looks_like_html"]:
        raise NotRun("robots.txt is a web page, so its lines are not rules")
    lines = [line for line in robots["unknown_lines"] if not is_delay(line)]
    noindex = sum(line["text"].lower().startswith("noindex") for line in lines)
    return Found([item(robots["url"], f"line {line['line']}: {line['text']}", [], key=line["text"]) for line in lines],
                 facts=[f"noindex lines: {noindex}"] if noindex else [])


@check("robots-crawl-delay", "access", "note", "robots.txt asks for a crawl-delay", "lines", "documented", "robots",
       "Google does not support crawl-delay. Other crawlers may obey it, and then read the site more slowly.",
       "Leave it if it was added to slow down another crawler. Remove it if nobody knows why it is there.")
def robots_crawl_delay(site):
    robots = robots_record(site)
    lines = [f"{group['crawl_delay']:g} seconds for {', '.join(group['user_agents'])}" for group in robots["groups"]
             if group["crawl_delay"] is not None]
    lines += [f"line {line['line']}: {line['text']}" for line in robots["unknown_lines"] if is_delay(line)]
    return Found([item(robots["url"], line, [], key=line) for line in lines])


@check("robots-missing", "access", "note", "There is no robots.txt", "files", "documented", "robots",
       "Google treats a missing file as no restrictions. That is not a fault.",
       "Nothing has to be done. A short file with a Sitemap line helps crawlers find the sitemap.")
def robots_missing(site):
    robots = robots_record(site)
    return Found([item(robots["url"], f"status {robots['status']}", [])] if robots["state"] == "missing" else [])


@check("blocked-in-sitemap", "access", "problem", "Sitemap addresses that robots.txt blocks for Googlebot", "URLs",
       "documented", "sitemap",
       "A sitemap lists the addresses wanted in search results, and robots.txt keeps Google from reading these. The two "
       "files contradict each other.",
       "Decide which one is right for each address: remove the block, or take the address out of the sitemap.")
def blocked_in_sitemap(site):
    need_sitemap(site)
    items = []
    for url in dict.fromkeys(e["url"] for e in site.sitemap_entries if e["url"] and site.in_scope(e["url"])):
        allowed, rule = site.googlebot(url)
        if allowed is False:
            items.append(item(url, f"blocked by \"{rule}\""))
    return Found(items)


@check("blocked-linked", "access", "note", "Linked addresses that robots.txt blocks for Googlebot", "URLs", "documented",
       "canonical", "Google does not read these pages. It may still list a blocked address without its content. For "
       "carts, filters and internal search this is often on purpose.",
       "Check that no page meant for search is among them. Remove or narrow the rule where one is.")
def blocked_linked(site):
    items, rules = [], Counter()
    for url in site.inlinks:
        allowed, rule = site.googlebot(url)
        if allowed is False:
            rules[rule] += 1
            items.append(item(url, f"blocked by \"{rule}\"; {site.linked_from(url)}", site.linking(url)))
    return Found(items, facts=top_lines(rules, "URL"))


def asset_users(site: Facts) -> dict[str, list[str]]:
    """asset -> the pages that load it."""
    users: dict[str, dict[str, bool]] = {}
    for record in site.html:
        page = record["page"]
        for url in [i["url"] for i in page["images"]] + page["scripts"]["urls"] + page["stylesheets"]:
            if url:
                users.setdefault(url, {})[record["url"]] = True
    return {url: site.by_weight(pages) for url, pages in users.items()}


@check("blocked-assets", "access", "problem", "Scripts or stylesheets that robots.txt blocks for Googlebot", "files",
       "documented", "javascript",
       "Google does not render a page from files that robots.txt blocks, so it may not see the page as visitors do.",
       "Allow the folders that hold scripts and stylesheets.")
def blocked_assets(site):
    if not site.crawl["assets"]:
        raise NotRun("no images, scripts or stylesheets in this crawl")
    users, blocked = asset_users(site), [a for a in site.crawl["assets"] if site.googlebot(a["url"])[0] is False]
    images = sum(a["kind"] == "image" for a in blocked)

    def detail(asset: dict) -> str:
        carrying = site.by_weight(users.get(asset["url"], []))
        return (f"{asset['kind']}, blocked by \"{site.googlebot(asset['url'])[1]}\", used on {many(asset['pages'], 'page')}"
                + (f": {named(carrying, SOURCES_NAMED)}" if carrying else ""))

    return Found([item(a["url"], detail(a), users.get(a["url"], [])) for a in blocked if a["kind"] != "image"],
                 facts=[f"blocked images, not counted as a problem: {images}"] if images else [])


def host_forms(site: Facts) -> list[dict]:
    if len(site.crawl["host_variants"]) < 4:
        raise NotRun("the crawl did not compare http, https, www and non-www (an IP address, a port, a local name, or "
                     "switched off)")
    return site.crawl["host_variants"]


def optional_www(form: dict) -> bool:
    """A www form of a subdomain that has no DNS entry. Nobody expects www.shop.example.com to exist."""
    host = urlsplit(form["url"]).netloc
    return form["error"] == "dns" and host.startswith("www.") and host.count(".") >= 3


@check("host-not-single", "access", "problem", "The site answers at more than one address", "URLs", "documented",
       "canonical", "Two or more of http, https, www and non-www each show the site. Google has to choose between the "
       "copies. A redirect is the strongest way to say which one counts, and Google prefers https.",
       "Pick one form, https and with or without www, and redirect the others to it with a permanent redirect (301).")
def host_not_single(site):
    ends = [f for f in host_forms(site) if f["final_status"] == 200 and not f["error"]]
    if len({f["final_url"] for f in ends}) < 2:
        return Found([])
    return Found([item(f["url"], f"ends at {f['final_url']} with status 200", []) for f in ends])


@check("host-variant-error", "access", "problem", "A form of the site's address does not work", "URLs", "standard",
       "HTTP: a status of 400 or more, or no answer, is a failed request",
       "Somebody who types the address this way, or follows an old link, does not reach the site.",
       "Point the address at the server, give it a valid certificate, and redirect it to the main address.")
def host_variant_error(site):
    items, unknown, facts = [], Counter(), []
    for form in host_forms(site):
        if optional_www(form):
            facts.append(f"{form['url']} has no DNS entry. That is usual for a subdomain")
        elif form["error"] == "blocked by robots.txt" or form["final_status"] == 429:
            unknown["blocked by robots.txt" if form["error"] else "answered 429"] += 1
        elif form["error"] or form["final_status"] != 200:
            what = form["error"] or f"status {form['final_status']}"
            items.append(item(form["url"], what + (f" at {form['final_url']}" if form["hop_count"] else ""), []))
    return Found(items, unknown, facts)


@check("host-redirect-weak", "access", "improve", "A form of the address reaches the site by a weak redirect", "URLs",
       "documented", "redirects",
       "With a temporary redirect (302, 303, 307) Google keeps the old address in its results. Several hops in a row "
       "slow visitors down.",
       "Use one permanent redirect (301 or 308) straight to the main address.",
       f"a temporary redirect, or {CHAIN_HOPS} hops or more (the number of hops is a rule of thumb)")
def host_redirect_weak(site):
    items = []
    for form in host_forms(site):
        if form["final_status"] != 200 or origin(form["final_url"]) != site.root or origin(form["url"]) == site.root:
            continue
        # Only the way to the main host counts. What the home page does after that is another matter.
        way = []
        for hop in form["hops"]:
            way.append(hop["status"])
            if origin(hop["location"]) == site.root:
                break
        reasons = []
        if any(status in (302, 303, 307) for status in way):
            reasons.append("a temporary redirect")
        if len(way) >= CHAIN_HOPS:
            reasons.append(f"{len(way)} hops")
        if reasons:
            items.append(item(form["url"], f"{' and '.join(reasons)} ({', '.join(map(str, way))})", []))
    return Found(items)


@check("soft-404-site", "access", "problem", "Missing pages answer as if they existed", "URLs", "documented", "status",
       "An address that cannot exist answered 200. Google shows such pages as soft 404 errors and keeps crawling them.",
       "Let the server answer 404, or 410 for pages that are gone for good, and show the friendly error page with that "
       "status.")
def soft_404_site(site):
    probe = site.crawl["missing_page_probe"]
    if not probe:
        raise NotRun("the crawl did not ask for a page that cannot exist")
    if probe["error"] or probe["final_status"] is None:
        raise NotRun(f"the test address gave no clear answer ({probe['error'] or 'no status'})")
    if probe["final_status"] != 200:
        return Found([])
    way = "directly" if probe["final_url"] == probe["url"] else f"after a redirect to {probe['final_url']}"
    # The test address is random. The site's address stands for it, so that two audits can be compared.
    return Found([item(site.root + "/", f"{probe['url']} answered 200 {way}", [])])


def app_pages(site: Facts) -> list[dict]:
    return [r for r in site.html if r["page"]["js_app_hints"] and r["page"]["word_count"] < JS_EMPTY_WORDS]


@check("needs-javascript", "access", "note", "Pages that look empty without JavaScript", "pages", "documented",
       "javascript", "Google renders JavaScript in a later step than crawling. This crawl does not run it, so it saw "
       "hardly any of these pages.",
       "Send the main content, the title, the links and the canonical in the HTML that the server delivers.",
       f"app markup and fewer than {JS_EMPTY_WORDS} words (rule of thumb)")
def needs_javascript(site):
    return Found([item(r["url"], f"{many(r['page']['word_count'], 'word')}; {', '.join(r['page']['js_app_hints'])}")
                  for r in app_pages(site)])


# -- links ------------------------------------------------------------------------

def failure(record: dict) -> str:
    return str(record["status"]) if record["status"] else f"no answer ({record['error']})"


@check("broken-internal-links", "links", "problem", "Internal links to pages that do not work", "URLs", "documented",
       "status", "Visitors who follow the link reach an error. Google treats a page that answers 4xx as not existing.",
       "Point each link at the page that took over, or remove it. Redirect the old address if other sites link to it.")
def broken_internal_links(site):
    items, unknown = [], Counter()
    for url in site.inlinks:
        record = site.records.get(url)
        if record is None:
            unknown[site.why_unread(url)] += 1
        elif record["status"] == 0 or 400 <= record["status"] < 500 and record["status"] != 429:
            items.append(item(url, f"{failure(record)}; {site.linked_from(url)}", site.linking(url)))
    return Found(items, unknown)


@check("server-errors", "links", "problem", "Pages that answer with a server error", "URLs", "documented", "status",
       "Google slows its crawling after such answers and drops pages when the error lasts. A 429 may be the doing of this "
       "crawl: run it again with a longer --delay before you report it.",
       "Look at the server's error log for these addresses. If the status is 429, check the rate limit.")
def server_errors(site):
    return Found([item(url, f"status {r['status']}; {site.linked_from(url)}") for url, r in site.records.items()
                  if r["status"] >= 500 or r["status"] == 429])


@check("links-to-redirects", "links", "improve", "Internal links that go through a redirect", "URLs", "rule_of_thumb",
       THUMB, "Each click takes a detour, and the link names an address the site has given up.",
       "Change the links to the final address. A link in the menu or footer is one change in the template.")
def links_to_redirects(site):
    items = []
    for url in site.inlinks:
        if url in site.redirects and site.redirects[url]["hops"]:
            end = site.redirects[url]
            items.append(item(url, f"goes to {end['final_url']}; {site.linked_from(url)}", site.linking(url)))
    total = sum(link["count"] for entry in items for links in site.inlinks[entry["url"]].values() for link in links)
    return Found(items, facts=[f"links in all: {total:,}"] if items else [])


def hop_text(end: dict) -> str:
    return " -> ".join([f"{hop['url']} ({hop['status']})" for hop in end["hops"]] + [end["final_url"]])


def is_reached(site: Facts, url: str) -> bool:
    """Whether something other than a redirect leads to it: the start, a link, a sitemap, a canonical, a language tag."""
    record = site.records[url]
    return url in site.inlinks or record["in_sitemap"] or any(how != "redirect" for how in record["found_in"])


@check("redirect-chains", "links", "improve", "Redirects that lead to another redirect", "URLs", "rule_of_thumb",
       "No number of hops is published as a limit below 10. " + SOURCES["status"],
       "Every hop costs the visitor time, and each one is a place where the chain can break later.",
       "Point the first address straight at the last one.",
       f"{CHAIN_HOPS} hops or more. A hop that only another redirect leads to is not counted again")
def redirect_chains(site):
    return Found([item(url, f"{many(len(end['hops']), 'hop')}: {hop_text(end)}", site.linking(url))
                  for url, end in site.redirects.items()
                  if len(end["hops"]) >= CHAIN_HOPS and end["kind"] in ("chain", "leaves_site", "not_followed")
                  and is_reached(site, url)])


@check("redirect-broken", "links", "problem", "Redirects that never reach a working page", "URLs", "documented", "status",
       "The redirect runs in a circle, is too long or ends in an error. Google follows up to 10 redirects by default and "
       "judges only what stands at the end.",
       "Point the address at a working page. If nothing took its place, let it answer 404 or 410.",
       f"a loop, more than {MAX_HOPS_GOOGLE} hops, or an error at the end. A hop that only another redirect leads to is not "
       "counted again")
def redirect_broken(site):
    items, unknown = [], Counter()
    for url, end in site.redirects.items():
        if not is_reached(site, url):
            continue
        if end["kind"] in ("loop", "too_long", "to_error"):
            what = {"loop": "a loop", "too_long": many(len(end["hops"]), "hop")}.get(
                end["kind"], "a redirect without a usable address" if not end["hops"] else
                f"ends in {end['final_status'] or 'no answer'}")
            items.append(item(url, f"{what}: {hop_text(end)}", site.linking(url)))
        elif end["kind"] in ("leaves_site", "not_followed"):
            unknown[site.why_unread(end["final_url"])] += 1
    return Found(items, unknown)


@check("redirect-temporary", "links", "improve", "Temporary redirects", "URLs", "documented", "redirects",
       "With a temporary redirect Google keeps the old address in its results. That is right when the old page comes "
       "back, and wrong after a move.",
       "Use 301 or 308 where the move is for good. Leave the ones that are meant to be temporary.",
       "status 302, 303 or 307")
def redirect_temporary(site):
    return Found([item(url, f"{r['status']} to {r['redirect_to']}", site.linking(url)) for url, r in site.records.items()
                  if r["status"] in (302, 303, 307) and r["redirect_to"]])


@check("meta-refresh", "links", "improve", "Pages that redirect with a meta refresh", "pages", "documented", "redirects",
       "Google reads a refresh of 0 seconds as a permanent redirect and a longer one as temporary. It reads redirects "
       "sent by the server most reliably.",
       "Replace the tag with a redirect on the server.")
def meta_refresh(site):
    found = [(r["url"], refresh_away(r)) for r in site.html]
    return Found([item(url, f"after {many(refresh['seconds'], 'second')} to {refresh['url']}") for url, refresh in found
                  if refresh])


def need_https(site: Facts) -> None:
    """For checks of secure pages. A site on http that still has some https pages is checked."""
    if not site.https and not any(r["url"].startswith("https:") for r in site.html):
        raise NotRun("the site itself runs on http")


def why_unchecked(asset: dict) -> str:
    return UNREAD["robots"] if asset["robots"]["crawler"] is False else "over the limit of files to check"


def checked_assets(site: Facts, *kinds: str) -> tuple[list[dict], Counter]:
    """(assets the crawl checked, how many it did not check, by reason)."""
    if not site.settings.get("assets"):
        raise NotRun("images, scripts and stylesheets were not checked in this crawl")
    wanted = [a for a in site.crawl["assets"] if not kinds or a["kind"] in kinds]
    if not wanted:
        raise NotRun("none were found on the crawled pages")
    return [a for a in wanted if a["checked"]], Counter(why_unchecked(a) for a in wanted if not a["checked"])


@check("broken-assets", "links", "problem", "Images, scripts or stylesheets that do not load", "files", "standard",
       "HTTP: a status of 400 or more, or no answer, is a failed request",
       "Visitors see a gap, a page without its design, or a function that does not work.",
       "Put the file back, correct its address, or remove the reference.")
def broken_assets(site):
    assets, unknown = checked_assets(site)
    users = asset_users(site)
    items = [item(a["url"], f"{a['kind']}, {failure(a)}, used on {many(a['pages'], 'page')}", users.get(a["url"], []))
             for a in assets if a["status"] == 0 or a["status"] >= 400 and a["status"] != 429]
    return Found(items, unknown + Counter("answered 429" for a in assets if a["status"] == 429))


def external_users(site: Facts) -> dict[str, dict[str, str]]:
    """outside link target -> page -> anchor text."""
    users: dict[str, dict[str, str]] = {}
    for record in site.html:
        for link in record["page"]["links"]:
            if not link["internal"]:
                users.setdefault(link["url"], {}).setdefault(record["url"], link["text"])
    return users


@check("broken-external-links", "links", "improve", "Links to other sites that no longer work", "URLs", "standard",
       "HTTP: 404 and 410 say that the page is missing, 5xx that the server failed",
       "Readers who follow the link reach an error on somebody else's site.",
       "Open each link in a browser first. Then link to a page that works, or remove the link.",
       "status 404, 410 or 5xx, or a host that does not exist")
def broken_external_links(site):
    targets = [t for t in site.crawl["external"] if t["checked"]]
    if not targets:
        raise NotRun("links to other sites were not checked (add --check-external 200 to the crawl)")
    users, items = external_users(site), []
    unknown = Counter({"not checked, because of --check-external or the other site's robots.txt":
                       len(site.crawl["external"]) - len(targets)})
    for target in targets:
        if target["status"] in (404, 410) or target["status"] >= 500 or target["error"] == "dns":
            items.append(item(target["url"], f"{failure(target)}, linked from {many(target['pages'], 'page')}",
                              site.by_weight(users.get(target["url"], ()))))
        elif target["status"] >= 400 or target["status"] == 0:
            # The other site refused a script or was slow. A browser may still open it.
            unknown[f"answered {target['status']}" if target["status"] else f"no answer: {target['error']}"] += 1
    return Found(items, unknown)


@check("mixed-content", "links", "problem", "Secure pages that load insecure files", "pages", "documented", "canonical",
       "Browsers may block files loaded over http on an https page. Google names insecure dependencies as a reason it may "
       "not prefer the https address.",
       "Change the addresses of the files to https.")
def mixed_content(site):
    need_https(site)
    items = []
    for record in site.html:
        found = record["page"]["mixed_content"]
        if found:
            kinds = ", ".join(f"{n} {tag}" for tag, n in Counter(f["tag"] for f in found).items())
            items.append(item(record["url"], f"{kinds}, such as {found[0]['url']}"))
    return Found(items)


@check("http-links", "links", "improve", "Internal links written with http", "URLs", "rule_of_thumb", THUMB,
       "The site runs on https, so each of these links depends on a redirect.",
       "Change http to https in the links. Many of them usually come from one template or one old import.")
def http_links(site):
    if not site.https:
        raise NotRun("the site itself runs on http")
    return Found([item(url, site.linked_from(url), site.linking(url)) for url in site.inlinks
                  if url.startswith("http:")])


@check("empty-anchor-links", "links", "improve", "Links without any text", "links", "documented", "links",
       "The words of a link tell visitors and Google what stands behind it. Google's page gives a link without text, or "
       "an image link without alt text, as a bad example.",
       "Add words to the link. For a linked image or icon, add alt text that names the target.")
def empty_anchor_links(site):
    items = []
    for url, pages in site.inlinks.items():
        carrying = site.by_weight(p for p, links in pages.items() if any(not link["text"] for link in links))
        if carrying:
            image = any(link["is_image_link"] for p in carrying for link in pages[p] if not link["text"])
            items.append(item(url, f"{'an image without alt text' if image else 'no text'}, on "
                                   f"{many(len(carrying), 'page')}: {named(carrying, SOURCES_NAMED)}", carrying))
    return Found(items)


@check("nofollow-internal", "links", "note", "Internal links marked nofollow", "URLs", "rule_of_thumb", THUMB,
       "The site asks search engines not to follow links to its own pages. It is often left over from an old habit.",
       "Remove nofollow from links to pages that should be found. Leave it on links to a login or a cart.")
def nofollow_internal(site):
    items = []
    for url, pages in site.inlinks.items():
        carrying = site.by_weight(p for p, links in pages.items() if any("nofollow" in link["rel"] for link in links))
        if carrying:
            items.append(item(url, f"on {many(len(carrying), 'page')}", carrying))
    return Found(items)


# -- indexing -----------------------------------------------------------------------

def noindex_records(site: Facts) -> list[dict]:
    return [r for r in site.records.values() if site.has(r["url"], "noindex")]


def noindex_places(record: dict) -> str:
    return "noindex in the " + " and the ".join(p for p, rules in robots_sources(record).items() if noindex_in(rules))


@check("noindex-in-sitemap", "indexing", "problem", "Sitemap addresses marked noindex", "pages", "documented", "sitemap",
       "The sitemap says the page is wanted in search results, and the page says it is not. Google obeys the noindex.",
       "Remove the noindex if the page should be found. Otherwise take it out of the sitemap.")
def noindex_in_sitemap(site):
    need_sitemap(site)
    return Found([item(r["url"], noindex_places(r)) for r in noindex_records(site) if r["in_sitemap"]])


@check("noindex-pages", "indexing", "note", "Pages that ask to stay out of search", "pages", "documented", "noindex",
       "Google leaves a page with noindex out of its results. That is right for a cart or a thank-you page and costly on a "
       "page meant to be found.",
       "Go through the list with somebody who knows the site. Remove the noindex from pages that should be found.")
def noindex_pages(site):
    return Found([item(r["url"], f"{noindex_places(r)}; {many(len(site.inlinks.get(r['url'], ())), 'page')} linking to it")
                  for r in noindex_records(site)])


@check("noindex-blocked", "indexing", "problem", "noindex on pages Googlebot may not read", "pages", "documented",
       "robots_meta", "robots.txt keeps Google from reading the page, so it never sees the noindex. The address can still "
       "appear in results.",
       "To keep the page out of search, allow it in robots.txt and leave the noindex in place.")
def noindex_blocked(site):
    items = [item(r["url"], f"{noindex_places(r)}; blocked by \"{site.googlebot(r['url'])[1]}\"")
             for r in noindex_records(site) if site.has(r["url"], "blocked_for_googlebot")]
    unread = sum(n["reason"] == "robots" for n in site.not_fetched.values())
    if unread and not items:
        raise NotRun(f"the crawl obeyed robots.txt and did not read {many(unread, 'address', 'addresses')}, so a noindex "
                     "there cannot be seen")
    return Found(items, Counter({UNREAD["robots"]: unread}))


@check("robots-meta-conflict", "indexing", "note", "Pages whose robots rules contradict each other", "pages",
       "documented", "robots_meta",
       "One place allows what another forbids. Google applies the more restrictive rule, which may not be the one that "
       "was meant.",
       "Keep the rules in one place, and remove the others.")
def robots_meta_conflict(site):
    items = []
    for record in site.html:
        sources = robots_sources(record)
        rules = {rule for found in sources.values() for rule in found}
        if (rules & {"noindex", "none"} and rules & {"index", "all"}) or (
                rules & {"nofollow", "none"} and rules & {"follow", "all"}):
            items.append(item(record["url"], "; ".join(f"{place}: {', '.join(r)}" for place, r in sources.items())))
    return Found(items)


def unused_rules(record: dict) -> list[str]:
    """Rules that Google ignores or does not list."""
    rules = [rule for found in robots_sources(record).values() for rule in found]
    # A written-out date holds a comma, so what follows unavailable_after may be the rest of it.
    dated = any(rule.startswith("unavailable_after") for rule in rules)
    return list(dict.fromkeys(rule for rule in rules if rule.split(":")[0].strip() not in ROBOTS_RULES
                              and not (dated and re.match(r"\d", rule))))


@check("robots-meta-unused", "indexing", "note", "Robots rules that Google does not use", "pages", "documented",
       "robots_meta", "Google ignores noarchive, nocache and nositelinkssearchbox. Rules that are not on its list of "
       "supported rules are named here too. Other search engines may read some of them.",
       "Nothing has to be done. Correct a rule that is only misspelled.")
def robots_meta_unused(site):
    items, seen = [], Counter()
    for record in site.html:
        unused = unused_rules(record)
        if unused:
            seen.update(unused)
            items.append(item(record["url"], ", ".join(unused)))
    return Found(items, facts=[f"{rule}{' (ignored by name)' if rule in IGNORED_ROBOTS_RULES else ''}: {many(n, 'page')}"
                               for rule, n in seen.most_common(FACTS_KEPT)])


@check("canonical-missing", "indexing", "improve", "Pages without a canonical address", "pages", "documented", "canonical",
       "A canonical tells Google which address counts when a page can be reached at several. Google's page recommends one "
       "on the main page itself.",
       "Add a canonical to the page template that names the page's own full address.")
def canonical_missing(site):
    return Found([item(r["url"], "no canonical in the HTML or the header") for r in site.indexable
                  if not canonical_targets(r)])


@check("canonical-multiple", "indexing", "problem", "Pages with several different canonicals", "pages", "documented",
       "canonical", "The page names more than one main address. Google asks for one, and may then choose for itself.",
       "Keep one canonical. Two plugins, or a plugin and the theme, often each add their own.")
def canonical_multiple(site):
    found = [(r, list(dict.fromkeys(canonical_targets(r)))) for r in site.html]
    return Found([item(r["url"], " and ".join(targets)) for r, targets in found if len(targets) > 1])


@check("canonical-outside-head", "indexing", "problem", "Canonicals outside the head of the page", "pages",
       "widely_reported", "It does not stand on the documentation page read for this tool",
       "Search engines are widely reported to ignore a canonical in the body of a page. An element that does not belong "
       "in the head can end the head early.",
       "Move the canonical into the head. Look for a tag above it that belongs in the body, such as an image or an iframe.")
def canonical_outside_head(site):
    found = [(r["url"], [c["href_raw"] for c in r["page"]["canonicals"] if not c["in_head"]]) for r in site.html]
    return Found([item(url, "in the body: " + ", ".join(raw)) for url, raw in found if raw])


def raw_canonicals(site: Facts, bad) -> list[dict]:
    """Entries for the pages with a canonical that `bad` finds fault with, as it stands in the HTML."""
    found = [(r["url"], [c["href_raw"] for c in r["page"]["canonicals"] if c["href_raw"] and bad(c["href_raw"])])
             for r in site.html]
    return [item(url, ", ".join(raw)) for url, raw in found if raw]


def is_full(raw: str) -> bool:
    """A full address, with its scheme."""
    return bool(re.match(r"https?://", raw, re.IGNORECASE))


@check("canonical-relative", "indexing", "improve", "Canonicals that are not full addresses", "pages", "documented",
       "canonical", "Google supports relative canonicals but advises against them. On a test copy or a second host they "
       "point at the wrong place.",
       "Write the full address, with https and the host.")
def canonical_relative(site):
    return Found(raw_canonicals(site, lambda raw: not is_full(raw)))


@check("canonical-fragment", "indexing", "improve", "Canonicals with a # part", "pages", "documented", "canonical",
       "Google asks not to use an address with a # part as canonical.",
       "Remove the # and what follows it.")
def canonical_fragment(site):
    return Found(raw_canonicals(site, lambda raw: "#" in raw))


def canonical_elsewhere(site: Facts) -> list[tuple[dict, str]]:
    return [(r, site.verdicts[r["url"]]["canonical"]) for r in site.html if site.has(r["url"], "canonical_elsewhere")]


@check("canonical-broken", "indexing", "problem", "Canonicals that point at an unusable page", "pages", "documented",
       "status", "The page gives way to an address that redirects, fails or may not be indexed. Google treats a page that "
       "answers 4xx as not existing, so neither address may show up.",
       "Name a working page that may be indexed, which is usually the page itself.")
def canonical_broken(site):
    items, unknown = [], Counter()
    for record, target in canonical_elsewhere(site):
        fault = site.fault_of(target) if site.in_scope(target) else ""
        if fault is None:
            unknown[site.why_unread(target)] += 1
        elif fault:
            items.append(item(record["url"], f"canonical {target}: {fault}"))
    return Found(items, unknown)


@check("canonical-chain", "indexing", "problem", "Canonicals that lead to another canonical", "pages", "rule_of_thumb",
       THUMB, "Page A names B as the main page, and B names C. The signals contradict each other.",
       "Let every version name the last page directly.")
def canonical_chain(site):
    return Found([item(r["url"], f"names {target}, which names {site.verdicts[target]['canonical']}")
                  for r, target in canonical_elsewhere(site)
                  if site.has(target, "canonical_elsewhere")])


@check("canonical-to-http", "indexing", "problem", "Secure pages whose canonical is the http address", "pages",
       "documented", "canonical",
       "Google prefers https pages as the main version. This canonical asks for the insecure one instead.",
       "Change the canonical to https. It is usually one setting: the address of the site in the content system.")
def canonical_to_http(site):
    need_https(site)
    return Found([item(r["url"], f"canonical {target}") for r, target in canonical_elsewhere(site)
                  if r["url"].startswith("https:") and target.startswith("http:")
                  and urlsplit(target).netloc == urlsplit(r["url"]).netloc])


@check("canonical-other-host", "indexing", "note", "Canonicals that point to another host", "pages", "documented",
       "canonical", "The page asks search engines to list a page on another host instead. That can be meant, for "
       "example for a text that also stands on another site of the same owner. It is a mistake after a move or on a "
       "copied template.",
       "Check that the other host is meant. If not, name the page itself.")
def canonical_other_host(site):
    found = [(r["url"], target) for r, target in canonical_elsewhere(site) if not site.in_scope(target)]
    return Found([item(url, f"canonical {target}") for url, target in found],
                 facts=top_lines(Counter(urlsplit(target).netloc for _, target in found), "page"))


def same_text(site: Facts, record: dict, target: str) -> bool | None:
    """Whether a page has the same visible text as its canonical. None when there is no working page to compare with."""
    other = site.records.get(target)
    if other is None or other["status"] != 200 or not other["page"]:
        return None
    return record["page"]["text_hash"] == other["page"]["text_hash"]


@check("canonical-many-to-one", "indexing", "blocker", "Many pages name one other page as their canonical", "pages",
       "rule_of_thumb", THUMB,
       "This looks like a mistake in a template. It asks search engines to drop all of these pages in favour of one.",
       "Let the template write each page's own address into its canonical.",
       f"at least {MANY_TO_ONE_MIN} pages name the same address. Copies of that page are not counted, and neither are pages "
       "that differ from it only in the query string")
def canonical_many_to_one(site):
    by_target: dict[str, list[str]] = {}
    for record, target in canonical_elsewhere(site):
        if record["url"].split("?")[0] != target.split("?")[0] and not same_text(site, record, target):
            by_target.setdefault(target, []).append(record["url"])
    large = {target: urls for target, urls in by_target.items() if len(urls) >= MANY_TO_ONE_MIN}
    return Found([item(url, f"canonical {target}") for target, urls in large.items() for url in urls],
                 facts=[f"{target}: named by {many(len(urls), 'page')}" for target, urls in large.items()])


@check("canonical-elsewhere", "indexing", "note", "Pages that name another page of the site as canonical", "pages",
       "documented", "canonical",
       "The page asks search engines to show another page in its place, and Google takes this as a strong signal. That is "
       "right for a copy and a mistake for a page with content of its own. A page with clicks is suspicious.",
       "Go through the pages with a text of their own. Each one that should be found needs its own address as canonical.")
def canonical_to_another_page(site):
    compared = {True: "same text as the target", False: "its own text",
                None: "the target gave no page to compare the text with"}
    return Found([item(r["url"], f"canonical {target}; {compared[same_text(site, r, target)]}")
                  for r, target in canonical_elsewhere(site) if site.in_scope(target)])


@check("canonicalised-in-sitemap", "indexing", "improve", "Sitemap addresses whose canonical is another page", "pages",
       "documented", "canonical",
       "The sitemap names one address and the canonical another. Google asks not to give different main addresses in "
       "different places.",
       "Decide first which of the two is wrong. A page that should be found needs its own address as canonical. A page "
       "that should not be found leaves the sitemap.")
def canonicalised_in_sitemap(site):
    need_sitemap(site)
    return Found([item(r["url"], f"canonical {target}") for r, target in canonical_elsewhere(site) if r["in_sitemap"]])


@check("duplicate-pages", "indexing", "problem", "Different addresses with the same text", "groups", "rule_of_thumb",
       "No search engine publishes this word count. Consolidating duplicates is advised: " + SOURCES["canonical"],
       "The whole text of these pages is the same. Search engines have to choose one, and may not choose the one you want.",
       "Redirect the extra addresses to the main one, or give them a canonical that names it.",
       f"the same visible text, at least {DUP_MIN_WORDS} words")
def duplicate_pages(site):
    groups = same(site.indexable, lambda r: r["page"]["text_hash"] if r["page"]["word_count"] >= DUP_MIN_WORDS else None)
    return Found(grouped(groups, lambda g: f"{len(g)} pages, {many(g[0]['page']['word_count'], 'word')} each"))


@check("duplicate-main-content", "indexing", "improve", "Pages whose main text is the same", "groups", "rule_of_thumb",
       THUMB, "Only the parts around the main text differ, such as the menu or the sidebar.",
       "Write a text of its own for each page, or keep one page and redirect the others.",
       f"the same main text, at least {DUP_MIN_WORDS} words, and not already counted as fully the same")
def duplicate_main_content(site):
    groups = same(site.indexable, lambda r: r["page"]["main"]["text_hash"]
                  if r["page"]["main"]["word_count"] >= DUP_MIN_WORDS else None)
    groups = [g for g in groups if len({r["page"]["text_hash"] for r in g}) > 1]
    return Found(grouped(groups, lambda g: f"{len(g)} pages, {many(g[0]['page']['main']['word_count'], 'word')} of main "
                                           "text"))


def plain_form(url: str) -> str:
    """The address in small letters, without index.html or index.php and without the last slash."""
    parts = urlsplit(url)
    path = re.sub(r"/index\.(?:html|php)$", "/", parts.path.lower()).rstrip("/")
    return f"{parts.scheme}://{parts.netloc}{path}?{parts.query}"


@check("url-variants", "indexing", "improve", "One page at several spellings of its address", "groups", "documented", "url",
       "Addresses are case-sensitive to Google: /Apple and /apple are two. A page that answers at several spellings has "
       "copies of itself.",
       "Choose one spelling. Redirect the others to it, and use it in every link.")
def url_variants(site):
    items = []
    for number, records in enumerate(same(site.indexable, lambda r: plain_form(r["url"])), 1):
        urls = [r["url"] for r in records]
        items += [item(url, "also at " + named([u for u in urls if u != url], MEMBERS_NAMED), group=number,
                       shared="the same address apart from capital letters, the last slash or an index file")
                  for url in urls]
    return Found(items)


@check("parameter-urls", "indexing", "note", "Pages with a query string that can be indexed", "URLs", "documented", "url",
       "Google names sorting, filters and session numbers in addresses as causes of crawling trouble. A parameter that "
       "changes the content, such as a page number, is fine.",
       "Give pages whose parameter does not change the content a canonical without it.")
def parameter_urls(site):
    found = [r["url"] for r in site.indexable if urlsplit(r["url"]).query]
    names = Counter(name for url in found for name in {p.split("=")[0] for p in urlsplit(url).query.split("&") if p})
    capped = sorted({url.split("?")[0] for url, n in site.not_fetched.items() if n["reason"] == "query_variants_limit"})
    facts = [f"parameter {line}" for line in top_lines(names, "URL")]
    facts += [f"the crawler stopped at its limit of query strings for {url}" for url in capped[:FACTS_KEPT]]
    return Found([item(url, "?" + urlsplit(url).query) for url in found], facts=facts)


@check("orphan-pages", "indexing", "improve", "Pages that no other page links to", "pages", "documented",
       "sitemap_overview", "Google finds most pages by following links, and visitors do too. These were found only through "
       "a sitemap, a canonical or a language tag.",
       "Link to each page from a page on the same subject or from the menu. Remove it if nobody needs it.")
def orphan_pages(site):
    linked = {end["final_url"] for url, end in site.redirects.items() if url in site.inlinks}
    linked |= {refresh["url"] for refresh in map(refresh_away, site.html) if refresh}
    starts = {step["url"] for step in site.crawl["start_chain"]}
    items = [item(r["url"], "found through " + ", ".join(r["found_in"])) for r in site.indexable
             if not site.inlinks.get(r["url"]) and r["url"] not in linked and r["url"] not in starts]
    partial = site.crawl["meta"]["limit_reached"] or site.settings.get("include")
    return Found(items, facts=["the crawl did not read the whole site, so pages it did not read may link to these"]
                 if items and partial else [])


@check("deep-pages", "indexing", "note", "Pages many clicks away from the start page", "pages", "rule_of_thumb", THUMB,
       "Visitors rarely click this far, and few links point this deep.",
       "Link to the pages that matter from a page closer to the start, such as a category page.",
       f"more than {DEEP_CLICKS} clicks")
def deep_pages(site):
    depths = Counter(r["depth"] for r in site.indexable if (r["depth"] or 0) > DEEP_CLICKS)
    items = [item(r["url"], f"{r['depth']} clicks") for r in site.indexable if (r["depth"] or 0) > DEEP_CLICKS]
    facts = [f"{depth} clicks: {many(n, 'page')}" for depth, n in sorted(depths.items()) if depth <= DEPTHS_NAMED]
    beyond = sum(n for depth, n in depths.items() if depth > DEPTHS_NAMED)
    if beyond:
        facts.append(f"{DEPTHS_NAMED + 1} clicks or more: {many(beyond, 'page')}, the deepest at {max(depths)}")
    return Found(items, facts=facts)


@check("http-pages", "indexing", "problem", "Pages that answer without encryption", "pages", "documented", "experience",
       "These pages answer over http although the site runs on https. Google counts secure delivery as part of page "
       "experience and prefers the https address.",
       "Redirect every http address to its https form on the server.")
def http_pages(site):
    if not site.https:
        raise NotRun("the site itself runs on http")
    return Found([item(r["url"], "status 200 over http") for r in site.html if r["url"].startswith("http:")])


# -- sitemaps -------------------------------------------------------------------------

def sitemap_files(site: Facts) -> list[dict]:
    """The sitemap files that exist or were promised. A miss at the default address is no file at all."""
    return [f for f in site.crawl["sitemaps"]["files"] if not (
        f["listed_in"] == "default location" and f["type"] in ("error", "not_found")
        and (f["status"] != 200 or (f["error"] or "").startswith(("not a sitemap", "neither XML", "the file is empty"))))]


def need_sitemap(site: Facts) -> None:
    if not site.sitemap_entries:
        raise NotRun("no sitemap with addresses was read")


@check("sitemap-none", "sitemaps", "note", "No sitemap was found", "files", "documented", "sitemap_overview",
       "Google says a site of about 500 pages or fewer whose pages are all linked may not need one. On a larger "
       "one a sitemap helps it discover pages.",
       "Turn on the sitemap in the content system, and name it in robots.txt with a Sitemap line.",
       f"an improvement above {SITEMAP_SMALL_SITE} indexable pages, a note below")
def sitemap_none(site):
    if not site.crawl["sitemaps"]["files"]:
        raise NotRun("the crawl did not look for a sitemap")
    if sitemap_files(site):
        return Found([])
    large = len(site.indexable) > SITEMAP_SMALL_SITE
    return Found([item(site.root + "/sitemap.xml", f"not in robots.txt and not here; {many(len(site.indexable), 'page')} "
                       "can be indexed", [])], level="improve" if large else "note")


@check("sitemap-not-in-robots", "sitemaps", "note", "robots.txt does not name the sitemap", "files", "documented",
       "sitemap", "A Sitemap line in robots.txt is one way to tell Google about the file. It is not needed when the "
       "sitemap was submitted in Search Console.",
       "Add a line such as: Sitemap: https://example.com/sitemap.xml")
def sitemap_not_in_robots(site):
    files = sitemap_files(site)
    if not files:
        raise NotRun("no sitemap was found")
    return Found([item(f["url"], "found only at the default address", []) for f in files
                  if f["listed_in"] == "default location"])


@check("sitemap-errors", "sitemaps", "problem", "Sitemap files that cannot be used", "files", "documented", "sitemap",
       "Google cannot read the addresses in a file that is missing, broken or too large.",
       "Open the file in a browser and correct what the detail names. Split a file that is too large.",
       f"missing, unreadable, an index inside an index, over {SITEMAP_MAX_URLS:,} addresses, or over 50MB")
def sitemap_errors(site):
    files = sitemap_files(site)
    if not files:
        raise NotRun("no sitemap was found")
    items, unknown = [], Counter()
    for file in files:
        if file["error"] == "blocked by robots.txt":
            unknown["blocked by robots.txt"] += 1
        elif file["error"]:
            items.append(item(file["url"], f"{file['error']} (listed in {file['listed_in']})", []))
        elif file["url_count"] > SITEMAP_MAX_URLS:
            items.append(item(file["url"], f"{file['url_count']:,} addresses", []))
        elif file["size_bytes"] > sitecrawl.MAX_SITEMAP_BYTES:
            items.append(item(file["url"], f"{file['size_bytes']:,} bytes", []))
    return Found(items, unknown)


@check("sitemap-bad-urls", "sitemaps", "problem", "Sitemap entries with an unusable address", "URLs", "documented",
       "sitemap", "Google needs full addresses and tries them exactly as they are listed. An entry for another host or for "
       "http usually comes from an old setting.",
       "Correct the site address in the tool that writes the sitemap.",
       "not a full address, or another host or scheme than the site (the second part is a rule of thumb)")
def sitemap_bad_urls(site):
    need_sitemap(site)
    items = []
    for entry in site.sitemap_entries:
        if not is_full(entry["loc"]) or not entry["url"]:
            items.append(item(entry["loc"] or "(empty)", f"not a full address, in {entry['sitemap']}", []))
        elif not site.in_scope(entry["url"]):
            items.append(item(entry["loc"], f"another host, in {entry['sitemap']}", []))
        elif urlsplit(entry["url"]).scheme != urlsplit(site.root).scheme:
            items.append(item(entry["loc"], f"another scheme than the site, in {entry['sitemap']}", []))
    return Found(items)


@check("sitemap-non-200", "sitemaps", "problem", "Sitemap addresses that do not answer with a page", "URLs", "documented",
       "sitemap", "Google tries the addresses as listed. A redirect or an error there wastes the hint, because the sitemap "
       "should name the addresses wanted in results.",
       "List the final addresses, and remove pages that are gone.")
def sitemap_non_200(site):
    need_sitemap(site)
    items, unknown = [], Counter()
    for url in dict.fromkeys(e["url"] for e in site.sitemap_entries if e["url"] and site.in_scope(e["url"])):
        record = site.records.get(url)
        if record is None:
            unknown[site.why_unread(url)] += 1
        elif not 200 <= record["status"] < 300:
            goal = f" to {record['redirect_to']}" if record["redirect_to"] else ""
            items.append(item(url, failure(record) + goal))
    return Found(items, unknown)


@check("sitemap-missing-pages", "sitemaps", "improve", "Pages that are in no sitemap", "pages", "rule_of_thumb", THUMB,
       "The sitemap is meant to list the pages wanted in search. A gap often means that one kind of page is left out.",
       "Add the missing kind of page to the sitemap, or accept the gap for pages that do not matter.",
       "the address has no query string. Those with one are under parameter-urls")
def sitemap_missing_pages(site):
    need_sitemap(site)
    plain = [r for r in site.indexable if "?" not in r["url"]]
    items = [item(r["url"], "not in a sitemap") for r in plain if not r["in_sitemap"]]
    share = percent(len(items) / len(plain)) if items else ""
    return Found(items, facts=[f"{share} of the pages without a query string that can be indexed"] if items else [])


W3C_DATE_RE = re.compile(r"(\d{4})(?:-(\d\d)(?:-(\d\d)(?:T(\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?(Z|[+-]\d\d:\d\d)?)?)?)?")


def lastmod_fault(text: str, today: date) -> str | None:
    """What is wrong with one lastmod value, or None."""
    match = W3C_DATE_RE.fullmatch(text)
    if not match:
        return "not a W3C date"
    year, month, day, hour, minute, second, zone = match.groups()
    try:
        when = date(int(year), int(month or 1), int(day or 1))
    except ValueError:
        return "not a W3C date"
    if int(hour or 0) > 23 or int(minute or 0) > 59 or int(second or 0) > 59:
        return "not a W3C date"
    if hour and not zone:
        return "a time without a zone offset"
    return "a date in the future" if when > today else None


@check("sitemap-lastmod", "sitemaps", "note", "Dates in the sitemap that help nobody", "URLs", "documented", "sitemap",
       "Google uses lastmod only when it is consistently right. A time needs its zone offset.",
       "Let the content system write the day of the last real change, or leave lastmod out.",
       f"no date at all, one value on {LASTMOD_SAME_MIN} entries or more (rule of thumb), a future date, or a wrong form")
def sitemap_lastmod(site):
    need_sitemap(site)
    dated = [e for e in site.sitemap_entries if e["lastmod"]]
    if not dated:
        return Found([item(file["url"], f"none of its {many(file['url_count'], 'entry', 'entries')} has a lastmod", [])
                      for file in sitemap_files(site) if file["url_count"] and file["type"] != "index"])
    items = []
    for value, n in Counter(e["lastmod"] for e in dated).most_common():
        if n >= LASTMOD_SAME_MIN:
            items.append(item(next(e["sitemap"] for e in dated if e["lastmod"] == value),
                              f"{many(n, 'entry', 'entries')} with the same value {value}", [], key=value))
    for entry in dated:
        fault = lastmod_fault(entry["lastmod"], site.today)
        if fault:
            items.append(item(entry["loc"], f"{fault}: {entry['lastmod']}", []))
    return Found(items)


# -- tags -------------------------------------------------------------------------------

@check("title-missing", "tags", "problem", "Pages without a title", "pages", "documented", "title",
       "The title is the first thing people read in search results. Google advises a title on every page. "
       "Without one it has to build the title from other text.",
       "Write a short title that says what the page offers.")
def title_missing(site):
    return Found([item(r["url"], "no title element" if r["page"]["title"] is None else "an empty title")
                  for r in site.indexable if not r["page"]["title"]])


def folded(text: str | None) -> str | None:
    return sitecrawl.collapse(text or "").lower() or None


@check("title-duplicate", "tags", "improve", "Pages that share a title", "groups", "documented", "title",
       "People cannot tell the pages apart in search results. Google advises against repeated titles.",
       "Put into each title what only that page has. On a template, add the name of the product or place.")
def title_duplicate(site):
    return Found(grouped(same(site.indexable, lambda r: folded(r["page"]["title"])),
                         lambda g: f"{len(g)} pages with \"{g[0]['page']['title']}\""))


@check("title-multiple", "tags", "improve", "Pages with several titles, or one outside the head", "pages",
       "rule_of_thumb", THUMB,
       "A page should have one title in its head. With several it is not clear which one will be shown.",
       "Keep one title element in the head. Two plugins, or a plugin and the theme, often each add one.")
def title_multiple(site):
    items = []
    for record in site.indexable:
        page = record["page"]
        if len(page["titles"]) > 1:
            items.append(item(record["url"], f"{len(page['titles'])} titles: " + " / ".join(page["titles"][:3])))
        elif page["titles"] and not page["title_in_head"]:
            items.append(item(record["url"], "the title stands outside the head"))
    return Found(items)


def length_items(site: Facts, name: str, short: int, long: int) -> Found:
    items = []
    for record in site.indexable:
        text = record["page"][name] or ""
        if text and not short <= len(text) <= long:
            items.append(item(record["url"], f"{many(len(text), 'character')}: {text}"))
    too_long = sum(len(site.records[i["url"]]["page"][name]) > long for i in items)
    return Found(items, facts=[f"over {long} characters: {too_long}", f"under {short} characters: "
                               f"{len(items) - too_long}"] if items else [])


@check("title-length", "tags", "note", "Titles that are very long or very short", "pages", "rule_of_thumb",
       "Google sets no limit and cuts titles to fit the screen. " + SOURCES["title"],
       "A long title is often cut on screen. A very short one says little.",
       "Put the important words first. Rewrite only the titles of pages that matter.",
       f"over {TITLE_LONG} or under {TITLE_SHORT} characters")
def title_length(site):
    return length_items(site, "title", TITLE_SHORT, TITLE_LONG)


@check("description-missing", "tags", "improve", "Pages without a meta description", "pages", "documented", "snippet",
       "Google sometimes shows the description under the title when it fits better than the text of the page.",
       "Write one or two sentences for the home page and the most visited pages first.")
def description_missing(site):
    return Found([item(r["url"], "no meta description") for r in site.indexable if not r["page"]["meta_description"]])


@check("description-duplicate", "tags", "improve", "Pages that share a meta description", "groups", "documented",
       "snippet", "Google says that identical descriptions are not helpful.",
       "Write one for each important page. It is better to leave it out than to repeat it.")
def description_duplicate(site):
    return Found(grouped(same(site.indexable, lambda r: folded(r["page"]["meta_description"])),
                         lambda g: f"{len(g)} pages with \"{g[0]['page']['meta_description']}\""))


@check("description-length", "tags", "note", "Descriptions that are very long or very short", "pages", "rule_of_thumb",
       "Google sets no limit and cuts the text to fit the screen. " + SOURCES["snippet"],
       "A long description is often cut on screen. A very short one gives no reason to click.",
       "Put the reason to visit into the first sentence.",
       f"over {DESCRIPTION_LONG} or under {DESCRIPTION_SHORT} characters")
def description_length(site):
    return length_items(site, "meta_description", DESCRIPTION_SHORT, DESCRIPTION_LONG)


@check("h1-missing", "tags", "improve", "Pages without a main heading", "pages", "rule_of_thumb",
       "Google names the first visible h1 as one example of a clear main title. " + SOURCES["title"],
       "Without an h1, readers and screen readers have no clear start to the page.",
       "Mark the visible title of the page as h1.")
def h1_missing(site):
    return Found([item(r["url"], "an h1 without text" if r["page"]["h1"] else "no h1") for r in site.indexable
                  if not any(r["page"]["h1"])])


@check("h1-multiple", "tags", "note", "Pages with several main headings", "pages", "rule_of_thumb",
       "No rule about the number of h1 headings was found on any page read for this tool",
       "One main heading makes a page easier to scan. Several do no known harm in search.",
       "Leave it, unless the headings confuse readers.")
def h1_multiple(site):
    return Found([item(r["url"], f"{len(r['page']['h1'])} h1 headings") for r in site.indexable if len(r["page"]["h1"]) > 1])


@check("lang-missing", "tags", "note", "Pages that do not name their language", "pages", "documented", "hreflang",
       "Google does not use the lang attribute to detect the language of a page. Browsers use it to offer a translation, "
       "and screen readers to pronounce the words.",
       "Add the language to the html element in the template, such as lang=\"en\".")
def lang_missing(site):
    return Found([item(r["url"], "no lang on the html element") for r in site.indexable if not r["page"]["lang"]])


@check("viewport-missing", "tags", "improve", "Pages without a viewport tag", "pages", "rule_of_thumb",
       "The tag is not named there, but the phone version is the one indexed. " + SOURCES["mobile"],
       "Without the tag, phones usually show the page at desktop width, in tiny letters.",
       "Add a viewport tag to the template, and check that the design fits a phone.")
def viewport_missing(site):
    return Found([item(r["url"], "no viewport tag") for r in site.indexable if not r["page"]["viewport"]])


@check("images-no-alt", "tags", "improve", "Pages with images that lack alt text", "pages", "documented", "images",
       "Google calls alt the most important attribute for an image. Screen readers read it out.",
       "Describe what each image shows. Use an empty alt for decoration: that is correct and is not counted here.")
def images_no_alt(site):
    items, total = [], 0
    for record in site.indexable:
        counts = record["page"]["image_counts"]
        if counts["alt_missing"]:
            total += counts["alt_missing"]
            items.append(item(record["url"], f"{counts['alt_missing']} of {many(counts['total'], 'image')}"))
    return Found(items, facts=[f"images without alt, counted on every page: {total:,}"] if items else [])


@check("images-no-dimensions", "tags", "note", "Pages with images that give no size", "pages", "rule_of_thumb", THUMB,
       "The browser does not know how much room to keep, so the text can jump while the page loads.",
       "Add width and height to the images in the template. Setting the size in the stylesheet works too.")
def images_no_dimensions(site):
    found = [(r, sum(not i["has_dimensions"] for i in r["page"]["images"])) for r in site.indexable]
    return Found([item(r["url"], f"{n} of {many(len(r['page']['images']), 'image')}") for r, n in found if n])


@check("thin-pages", "tags", "note", "Pages with very few words", "pages", "rule_of_thumb",
       "Google says it has no preferred word count. " + SOURCES["helpful"],
       "A page with few words is sometimes unfinished or empty. A contact page with few words is fine. This is a list to "
       "look at, not a verdict.",
       "Open the pages. Fill in or remove the ones that give the visitor nothing.",
       f"fewer than {THIN_WORDS} words")
def thin_pages(site):
    return Found([item(r["url"], many(r["page"]["word_count"], "word")) for r in site.indexable
                  if r["page"]["word_count"] < THIN_WORDS])


@check("structured-data-invalid", "tags", "problem", "Structured data that cannot be read", "pages", "documented",
       "structured", "Google can use structured data only when it is valid. One missing comma makes the whole block "
       "useless.",
       "Correct the block at the place named in the detail, then test the page with Google's Rich Results Test.")
def structured_data_invalid(site):
    items = []
    for record in site.indexable:
        errors = [block["error"] for block in record["page"]["json_ld"] if not block["ok"]]
        if errors:
            items.append(item(record["url"], f"{many(len(errors), 'block')}: {errors[0]}"))
    return Found(items)


@check("open-graph-missing", "tags", "note", "Pages without a title or picture for sharing", "pages", "rule_of_thumb",
       THUMB, "Social networks and chat apps use these tags for the preview of a link. They matter for sharing, not for "
       "search.",
       "Add og:title and og:image to the template.")
def open_graph_missing(site):
    items = []
    for record in site.indexable:
        missing = [key for key in ("og:title", "og:image") if not record["page"]["open_graph"].get(key)]
        if missing:
            items.append(item(record["url"], "no " + " and no ".join(missing)))
    return Found(items)


@check("url-form", "tags", "note", "Addresses that are hard to read", "URLs", "documented", "url",
       "Google recommends hyphens between words. It advises keeping one case, because it reads /Page and /page as two "
       "addresses. These are recommendations, not rules.",
       "Follow the pattern for new pages. Do not change old addresses for this reason alone: a changed address needs a "
       "redirect.",
       f"capital letters, underscores, or more than {URL_LONG} characters (the length is a rule of thumb)")
def url_form(site):
    items, counts = [], Counter()
    for record in site.indexable:
        path = re.sub(r"%[0-9A-F]{2}", "", urlsplit(record["url"]).path)
        faults = [name for name, bad in (("capital letters", re.search("[A-Z]", path)), ("underscores", "_" in path),
                                         (f"over {URL_LONG} characters", len(record["url"]) > URL_LONG)) if bad]
        if faults:
            counts.update(faults)
            items.append(item(record["url"], ", ".join(faults)))
    return Found(items, facts=top_lines(counts, "URL"))


@check("html-too-big", "tags", "blocker", "Pages larger than Googlebot reads", "pages", "documented", "googlebot",
       "Googlebot reads the first 2MB of an HTML file, uncompressed. What stands after that is not indexed.",
       "Move data, styles and pictures that are written into the HTML to files of their own.",
       f"more than {GOOGLEBOT_HTML_BYTES:,} bytes uncompressed")
def html_too_big(site):
    items = []
    for record in site.html:
        if record["truncated"] or record["page"]["html_bytes"] > GOOGLEBOT_HTML_BYTES:
            more = "more than " if record["truncated"] else ""
            items.append(item(record["url"], f"{more}{record['page']['html_bytes']:,} bytes"))
    return Found(items)


# -- international -------------------------------------------------------------------------

def hreflang_fault(value: str) -> str | None:
    """What is wrong with one hreflang value, or None. Letter case does not matter."""
    text = value.strip()
    if not text:
        return "the value is empty"
    if text.lower() == "x-default":
        return None
    if "_" in text:
        return f"use a dash: {text.replace('_', '-')}"
    language, *rest = text.split("-")
    language = language.lower()
    unlisted = f"is not in the ISO lists the tool carries (IANA registry of {REGISTRY_DATE})"
    if language in OLD_LANGUAGES:
        new = OLD_LANGUAGES[language]
        return f"the language code {language} is out of use" + (f": use {new}" if new else "")
    if language not in LANGUAGES:
        if not rest and (language.upper() in REGIONS or language.upper() in RESERVED_REGIONS):
            return f"{text} is a region. A language has to come first"
        return f"the language {language} {unlisted}"
    if rest and re.fullmatch(r"[A-Za-z]{4}", rest[0]):
        rest = rest[1:]                 # a script, such as Hant
    if not rest:
        return None
    region = rest[0].upper()
    if len(rest) > 1 or not re.fullmatch(r"[A-Z]{2}", region):
        return "the form is language, or language-REGION with two letters each"
    if region == "UK":
        return "the code for the United Kingdom is GB, not UK"
    if region in RESERVED_REGIONS:
        return f"{region} is a reserved code and has no effect as a region"
    return None if region in REGIONS else f"the region {region} {unlisted}"


def need_hreflang(site: Facts) -> dict[str, list[dict]]:
    if not site.alternates:
        raise NotRun("the site does not use hreflang")
    return site.alternates


@check("hreflang-invalid-code", "international", "problem", "Language tags with a wrong code", "pages", "documented",
       "hreflang", "Google supports language codes from ISO 639-1 and region codes from ISO 3166-1. A value outside "
       "them is not supported, so the version may not reach the readers it is for.",
       "Use a two-letter language code, then a dash and a two-letter region code if one is needed, such as en-GB.")
def hreflang_invalid_code(site):
    items, seen = [], Counter()
    for page, alternates in need_hreflang(site).items():
        faults = {a["code"]: hreflang_fault(a["code"]) for a in alternates}
        bad = [f"\"{code}\": {fault}" for code, fault in faults.items() if fault]
        if bad:
            seen.update(bad)
            items.append(item(page, "; ".join(bad)))
    return Found(items, facts=top_lines(seen, "page"))


@check("hreflang-no-self", "international", "problem", "Pages that leave themselves out of their language list", "pages",
       "documented", "hreflang", "Google asks every version to list itself and all the others.",
       "Add the page's own language and address to its list.")
def hreflang_no_self(site):
    return Found([item(page, "lists " + ", ".join(a["code"] for a in alternates)) for page, alternates
                  in need_hreflang(site).items() if not site.lists_back(page, page)])


@check("hreflang-no-return", "international", "problem", "Language versions that do not link back", "pages", "documented",
       "hreflang", "When two pages do not name each other, Google ignores the tags between them.",
       "Add the missing versions to the list on this page. The list should be the same on every version.")
def hreflang_no_return(site):
    missing: dict[str, dict[str, str]] = {}
    unknown = set()
    for page, alternates in need_hreflang(site).items():
        for alternate in alternates:
            target = alternate["url"]
            if not target or target == page or site.lists_back(target, page):
                continue
            record = site.records.get(target)
            if record is None:
                unknown.add(target)
            elif record["status"] == 200 and record["page"]:
                missing.setdefault(target, {})[page] = alternate["code"]
    return Found([item(target, f"does not list {many(len(pages), 'page that names', 'pages that name')} it, such as {next(iter(pages))}")
                  for target, pages in missing.items()], Counter(map(site.why_unread, unknown)))


@check("hreflang-broken-target", "international", "problem", "Language tags that point at an unusable page", "URLs",
       "rule_of_thumb", THUMB,
       "The address redirects, fails or asks not to be indexed, so it cannot be shown to anybody.",
       "Name the final address of a page that works and may be indexed.")
def hreflang_broken_target(site):
    naming: dict[str, list[str]] = {}
    for page, alternates in need_hreflang(site).items():
        for target in {a["url"] for a in alternates if a["url"] and site.in_scope(a["url"])}:
            naming.setdefault(target, []).append(page)
    items, unknown = [], Counter()
    for target, pages in naming.items():
        fault = site.fault_of(target)
        if fault == "" and site.has(target, "canonical_elsewhere"):
            fault = f"its canonical is {site.verdicts[target]['canonical']}"
        if fault is None:
            unknown[site.why_unread(target)] += 1
        elif fault:
            items.append(item(target, f"{fault}; named by {many(len(pages), 'page')}", site.by_weight(pages)))
    return Found(items, unknown)


@check("hreflang-relative", "international", "problem", "Language tags without a full address", "pages", "documented",
       "hreflang", "Google asks for full addresses, with https and the host.",
       "Write the full address in every language tag.")
def hreflang_relative(site):
    found = [(page, [a["raw"] for a in alternates if not is_full(a["raw"])])
             for page, alternates in need_hreflang(site).items()]
    return Found([item(page, ", ".join(raw)) for page, raw in found if raw])


@check("hreflang-duplicate-code", "international", "problem", "One language code with two addresses", "pages",
       "rule_of_thumb", THUMB, "The page gives two addresses for the same readers, so it is not clear which one to show.",
       "Keep one address for each code.")
def hreflang_duplicate_code(site):
    items = []
    for page, alternates in need_hreflang(site).items():
        targets: dict[str, set] = {}
        for alternate in alternates:
            targets.setdefault(alternate["code"], set()).add(alternate["url"] or alternate["raw"])
        twice = [f"{code}: {' and '.join(sorted(urls))}" for code, urls in targets.items() if len(urls) > 1]
        if twice:
            items.append(item(page, "; ".join(twice)))
    return Found(items)


@check("hreflang-no-x-default", "international", "note", "Language lists without a fallback page", "groups", "documented",
       "hreflang", "Google recommends x-default for readers whose language is not in the list.",
       "Add x-default with the address of the language chooser or of the main version.")
def hreflang_no_x_default(site):
    groups: dict[frozenset, list[str]] = {}
    for page, alternates in need_hreflang(site).items():
        if not any(a["code"] == "x-default" for a in alternates):
            groups.setdefault(frozenset(a["url"] or a["raw"] for a in alternates), []).append(page)
    return Found([item(page, f"{many(len(versions), 'version')} and no x-default", group=number)
                  for number, (versions, pages) in enumerate(groups.items(), 1) for page in pages])


@check("hreflang-mixed-methods", "international", "note", "Language versions given in more than one way", "methods",
       "documented", "hreflang", "Tags in the HTML, in the header and in the sitemap count the same. Google sees no "
       "benefit in using several, and they are harder to keep in step.",
       "Keep the one that is easiest to maintain and remove the others.")
def hreflang_mixed_methods(site):
    using: dict[str, list[str]] = {}
    for page, alternates in need_hreflang(site).items():
        for method in {a["method"] for a in alternates}:
            using.setdefault(method, []).append(page)
    if len(using) < 2:
        return Found([])
    names = {"html": "HTML tags", "header": "the Link header", "sitemap": "the sitemap"}
    return Found([item(pages[0], f"{names[method]}: {many(len(pages), 'page')}", [], key=method)
                  for method, pages in sorted(using.items())])


# -- speed ------------------------------------------------------------------------------------

@check("slow-response", "speed", "improve", "Pages that are slow to start answering", "pages", "documented", "ttfb",
       "Visitors wait before anything can appear. Google's rough guide for most sites is 0.8 seconds or less. This was one "
       "request from one place at one moment.",
       "Turn on page caching first. Then look at slow database queries and at the hosting.",
       f"more than {TTFB_ROUGH_GUIDE_MS} ms to the first byte; over {TTFB_POOR_MS} ms is poor")
def slow_response(site):
    times = sorted(r["ttfb_ms"] for r in site.html)
    slow = sorted((r for r in site.html if r["ttfb_ms"] > TTFB_ROUGH_GUIDE_MS), key=lambda r: -r["ttfb_ms"])
    facts = []
    if slow:
        facts = [f"over {TTFB_POOR_MS} ms: {many(sum(r['ttfb_ms'] > TTFB_POOR_MS for r in slow), 'page')}",
                 f"median of all pages: {statistics.median(times):.0f} ms",
                 f"90th percentile of all pages: {times[math.ceil(0.9 * len(times)) - 1]} ms"]
    return Found([item(r["url"], f"{r['ttfb_ms']} ms") for r in slow], facts=facts)


NO_SIZE = "without a size from the server"


@check("no-compression", "speed", "improve", "Files sent without compression", "files", "rule_of_thumb",
       "These encodings are supported: gzip, deflate and Brotli. " + SOURCES["googlebot"],
       "Text files shrink a lot when compressed. Without it, pages take longer to load, most of all on phones.",
       "Turn on gzip or Brotli on the server or in the delivery network. It is one setting.",
       f"HTML, scripts and stylesheets of {COMPRESS_MIN_BYTES:,} bytes or more. The crawler asks for gzip and deflate only, "
       "so a server that offers only Brotli is counted too")
def no_compression(site):
    items = [item(r["url"], f"HTML, {r['bytes']:,} bytes") for r in site.html
             if not r["content_encoding"] and (r["bytes"] or 0) >= COMPRESS_MIN_BYTES]
    users, unknown = asset_users(site), Counter()
    for asset in site.crawl["assets"]:
        if asset["kind"] == "image":
            continue
        if not asset["checked"]:
            unknown[why_unchecked(asset)] += 1
        elif asset["status"] == 200 and asset["bytes"] is None:
            unknown[NO_SIZE] += 1
        elif asset["status"] == 200 and not asset["content_encoding"] and asset["bytes"] >= COMPRESS_MIN_BYTES:
            items.append(item(asset["url"], f"{asset['kind']}, {asset['bytes']:,} bytes", users.get(asset["url"], [])))
    return Found(items, unknown)


def large_files(site: Facts, limit: int, *kinds: str) -> Found:
    assets, unknown = checked_assets(site, *kinds)
    users = asset_users(site)
    working = [a for a in assets if a["status"] == 200]
    large = sorted((a for a in working if (a["bytes"] or 0) > limit), key=lambda a: -a["bytes"])
    return Found([item(a["url"], f"{a['bytes']:,} bytes, used on {many(a['pages'], 'page')}", users.get(a["url"], []))
                  for a in large], unknown + Counter(NO_SIZE for a in working if a["bytes"] is None))


@check("large-images", "speed", "improve", "Large images", "files", "rule_of_thumb", THUMB,
       "Large pictures take long to load, most of all on phones with a weak connection.",
       "Save each picture at the size it is shown, as WebP or AVIF. Start with those used on many pages.",
       f"more than {LARGE_IMAGE_BYTES:,} bytes")
def large_images(site):
    return large_files(site, LARGE_IMAGE_BYTES, "image")


@check("large-scripts-styles", "speed", "note", "Large scripts and stylesheets", "files", "rule_of_thumb", THUMB,
       "The browser has to load and read the whole file, even when the page needs a small part of it.",
       "Ask the developer whether the file can be split, and remove plugins nobody uses.",
       f"more than {LARGE_TEXT_ASSET_BYTES:,} bytes as sent")
def large_scripts_styles(site):
    return large_files(site, LARGE_TEXT_ASSET_BYTES, "script", "stylesheet")


@check("no-cache-headers", "speed", "note", "Files without a caching rule", "files", "rule_of_thumb", THUMB,
       "Without the header, browsers guess how long to keep a file, and returning visitors may load it again.",
       "Send a Cache-Control header for images, scripts and stylesheets.")
def no_cache_headers(site):
    assets, unknown = checked_assets(site)
    users = asset_users(site)
    return Found([item(a["url"], f"{a['kind']}, no Cache-Control header", users.get(a["url"], [])) for a in assets
                  if a["status"] == 200 and not a["cache_control"]], unknown)


@check("hsts-missing", "speed", "note", "Secure pages without an HSTS header", "pages", "rule_of_thumb",
       "A security habit, not a search rule",
       "The header tells browsers to use https from the start, which saves a redirect and closes a gap in security.",
       "Add the Strict-Transport-Security header on the server, once every part of the site works over https.")
def hsts_missing(site):
    need_https(site)
    return Found([item(r["url"], "no Strict-Transport-Security header") for r in site.html
                  if r["url"].startswith("https:") and "strict-transport-security" not in r["headers"]])


def speed_results(site: Facts) -> list[dict]:
    if not site.speed:
        raise NotRun("no speed test was run; see the speed step")
    return site.speed["results"]


def vitals_text(experience: dict, strategy: str) -> list[str]:
    """The Core Web Vitals whose category is not FAST, with the figure and the word as the API gives them."""
    return [f"{short} {metric['percentile']} {'as sent' if short == 'CLS' else 'ms'} ({metric['category']}, {strategy})"
            for short, metric in pagespeed.core_web_vitals(experience).items()
            if metric["category"] and metric["category"].upper() != "FAST"]


@check("cwv-field-not-good", "speed", "problem", "Core Web Vitals of real visitors that are not good", "URLs",
       "documented", "vitals",
       "Google's ranking systems use Core Web Vitals. Good means a largest paint within 2.5 seconds, a response to input "
       "within 200 milliseconds and a layout shift of 0.1 or less, for 75% of page loads.",
       "Start with the metric named in the detail. The lab results of the same page show what slows it down.",
       "a category other than FAST in the answer of the API. Figures are the 75th percentile as the API gives it")
def cwv_field_not_good(site):
    results = speed_results(site)
    if not any(pagespeed.has_field_data(r) for r in results):
        raise NotRun("the speed test returned no real-user figures")
    found: dict[str, dict] = {}
    for result in results:
        own = not result["field"]["origin_fallback"]
        if own:
            for text in vitals_text(result["field"], result["strategy"]):
                found.setdefault(result["url"], {"what": "this page", "texts": {}, "pages": [result["url"]]})["texts"][text] = 1
        whole = result["origin"] if result["origin"]["metrics"] or own else result["field"]
        for text in vitals_text(whole, result["strategy"]):
            address = origin(result["url"])
            found.setdefault("the whole site " + address, {"what": "the whole site", "texts": {}, "pages": [],
                                                           "url": address})["texts"][text] = 1
    return Found([item(entry.get("url", name), f"{entry['what']}: " + ", ".join(entry["texts"]), entry["pages"])
                  for name, entry in found.items()])


@check("lab-performance-poor", "speed", "improve", "Pages with a poor lab speed score", "pages", "documented",
       "lighthouse", "Google's Lighthouse tool calls a score under 50 poor. A lab score is one simulated load and changes "
       "between runs.",
       "Open the page in PageSpeed Insights and follow the largest savings first. Measure again after each change.",
       f"a Lighthouse performance score under {LAB_SCORE_POOR}")
def lab_performance_poor(site):
    poor: dict[str, list[str]] = {}
    middle, unknown = [], Counter()
    for result in speed_results(site):
        score = result["lab"]["performance_score"]
        if score is None:
            unknown["without a score in the answer"] += 1
            continue
        score = round(score * 100)
        if score < LAB_SCORE_POOR:
            poor.setdefault(result["url"], []).append(f"{score} ({result['strategy']})")
        elif score < LAB_SCORE_GOOD:
            middle.append(f"needs improvement: {result['url']} {score} ({result['strategy']})")
    return Found([item(url, "score " + ", ".join(scores)) for url, scores in poor.items()], unknown, middle)


# ---------------------------------------------------------------------------
# Running the checks
# ---------------------------------------------------------------------------

def add_up(pages, traffic: dict | None) -> dict:
    """Clicks and impressions of a set of pages.

    Empty when no export was given, because unknown is not zero, and when there is no page: a
    fault of the whole site has no clicks of its own.
    """
    if traffic is None or not pages:
        return {}
    return {name: sum((traffic.get(p) or {}).get(name) or 0 for p in pages) for name in ("clicks", "impressions")}


def count_of(items: list[dict]) -> int:
    """How many entries, or how many groups when the entries are grouped."""
    groups = {entry["group"] for entry in items if "group" in entry}
    return len(groups) or len(items)


def why_counts(found: Found) -> dict:
    """The reasons why something could not be judged, the most frequent first."""
    return {why: n for why, n in found.unchecked.most_common() if n}


def unchecked_text(entry: dict) -> str:
    """"4 (3 blocked by robots.txt, 1 over the page limit)"."""
    return f"{entry['could_not_check']:,} ({', '.join(f'{n:,} {why}' for why, n in entry['could_not_check_why'].items())})"


def describe(site: Facts, one: Check, found: Found) -> dict:
    """One finding in the form the later steps read."""
    affected = list(dict.fromkeys(page for entry in found.items for page in pages_of(entry)))
    html = {r["url"] for r in site.html}
    on_html = sum(page in html for page in affected)

    def weight(entry: dict):
        return (-sum(map(site.clicks, pages_of(entry))), -len(site.inlinks.get(entry["url"], ())))

    if any("group" in entry for entry in found.items):
        # The group with the most clicks first, and in each group the page with the most clicks.
        found.items.sort(key=weight)
        rank: dict = {}
        for entry in found.items:
            rank.setdefault(entry["group"], len(rank))
        found.items.sort(key=lambda entry: rank[entry["group"]])
        examples = group_examples(found.items, EXAMPLES_KEPT)
    else:
        examples = []
        for entry in sorted(found.items, key=weight)[:EXAMPLES_KEPT]:
            examples.append({"url": entry["url"], "detail": entry["detail"],
                             **({"from": entry["page"]} if entry["page"] not in ("", entry["url"]) else {})})
    sections = Counter(map(section_of, affected)).most_common(SECTIONS_KEPT)
    return {
        "id": one.id, "group": one.group, "level": found.level or one.level, "title": one.title, "why": one.why,
        "fix": one.fix, "basis": one.basis, "source": one.source, "threshold": one.threshold,
        "count": count_of(found.items), "unit": one.unit, "pages_affected": len(affected),
        "share_of_pages": round(on_html / len(html), 4) if on_html else None,
        **add_up(affected, site.traffic),
        "sections": [{"section": name, "count": n} for name, n in sections],
        "facts": found.facts, "examples": examples, "urls": found.items, "could_not_check": found.could_not_check,
        "could_not_check_why": why_counts(found),
    }


def run_checks(site: Facts) -> tuple[list[dict], list[dict], list[dict]]:
    """(findings in report order, checks that found nothing, checks that could not run)."""
    findings, passed, not_run = [], [], []
    for one in CHECKS:
        head = {"id": one.id, "title": one.title}
        try:
            found = one.run(site)
            if not found.items and not site.html and one.group not in ("access", "sitemaps"):
                raise NotRun("no page of the site could be read")
        except NotRun as reason:
            not_run.append({**head, "reason": str(reason)})
            continue
        if found.items:
            findings.append(describe(site, one, found))
        else:
            passed.append({**head, "could_not_check": found.could_not_check,
                           "could_not_check_why": why_counts(found), "facts": found.facts})
    findings.sort(key=importance)
    return findings, passed, not_run


def importance(finding: dict) -> tuple:
    """Blockers first, then what concerns the whole site, then clicks, then pages. The fix list uses it too."""
    return ((*LEVELS, "extra").index(finding["level"]), finding["pages_affected"] != 0, -(finding.get("clicks") or 0),
            -(finding["pages_affected"] or 0), -(finding["count"] or 0))


def pages_text(row: dict):
    """The Pages column of the fix list. A finding that is tied to no page concerns the whole site."""
    return "whole site" if row["pages_affected"] == 0 else row["pages_affected"]


def structured_data_types(site: Facts) -> list[dict]:
    pages = Counter()
    for record in site.html:
        page = record["page"]
        pages.update({(name, "JSON-LD") for block in page["json_ld"] for name in block["types"]}
                     | {(name, "microdata") for name in page["microdata_types"]})
    return [{"type": name, "format": form, "pages": n} for (name, form), n in pages.most_common()]


def coverage_of(site: Facts, export: dict | None) -> dict:
    """What this audit rests on, and what it left out."""
    meta, counts = site.crawl["meta"], site.crawl["meta"]["counts"]
    unread = [n for n in site.not_fetched.values() if n["reason"] == "robots"]
    empty = len(app_pages(site))
    assets = site.crawl["assets"]
    external = site.crawl["external"]
    notes = []
    if not site.settings.get("assets"):
        notes.append("Images, scripts and stylesheets were not checked in this crawl.")
    if site.settings.get("include") or site.settings.get("exclude"):
        notes.append("The crawl was limited to a part of the site, so links from the rest were not seen.")
    if site.settings.get("max_depth") is not None:
        notes.append(f"The crawl stopped {many(site.settings['max_depth'], 'click')} from the start page.")
    if meta["interrupted"]:
        notes.append("The crawl was stopped by hand before it was finished.")
    if not site.html:
        notes.append("No HTML page was read. Only the checks of robots.txt, the host and the sitemaps say anything.")
    speed = site.speed
    return {
        "crawled_on": meta["finished_at"][:10], "start_url": meta["start_url"], "host": site.scope_host,
        "pages_fetched": counts["fetched"], "html_200": counts["html_200"], "redirects": counts["redirects"],
        "client_errors": counts["client_errors"], "server_errors": counts["server_errors"],
        "network_errors": counts["network_errors"], "other_files": counts["non_html"],
        "limit_reached": meta["limit_reached"], "still_queued": meta["queued_when_stopped"],
        "robots_obeyed": not meta["robots_ignored"],
        "skipped_for_robots": len(unread),
        "skipped_though_googlebot_may": sum(n["googlebot_allowed"] is True for n in unread),
        "assets_checked": sum(a["checked"] for a in assets), "assets_found": len(assets),
        "external_checked": sum(e["checked"] for e in external), "external_found": len(external),
        "javascript_pages": empty,
        "mostly_javascript": bool(site.html) and empty / len(site.html) >= MOSTLY_JAVASCRIPT_SHARE,
        "export": export,
        "speed": None if not speed else {
            "tested_on": speed["tested_on"], "pages": len({r["url"] for r in speed["results"]}),
            "has_field_data": speed["has_field_data"], "stopped": speed["stopped"]},
        "notes": notes + meta["notes"],
    }


def health_of(site: Facts, findings: list[dict]) -> dict:
    html = {r["url"] for r in site.html}
    faulty = {page for f in findings if f["level"] in ("blocker", "problem") for entry in f["urls"]
              for page in pages_of(entry)} & html
    return {"html_pages": len(html), "with_blocker_or_problem": len(faulty),
            "share_without": round(1 - len(faulty) / len(html), 4) if html else None,
            "indexable": len(site.indexable)}


def findings_id(findings: list[dict]) -> str:
    """Changes when the findings change, so that a plan cannot be used for other findings."""
    core = [[f["id"], f["count"], sorted(entry["url"] for entry in f["urls"])] for f in findings]
    return hashlib.sha1(json.dumps(sorted(core)).encode("utf-8", "replace")).hexdigest()


def join_export(crawl: dict, path: str) -> tuple[dict, dict, list[dict]]:
    """(traffic by crawled URL, facts for the coverage block, addresses with clicks the crawl never met)."""
    export = read_pages_export(path)
    where = Site(crawl)
    joined = join_pages(where, export, set(where.records), ["current"])
    met = set(where.records) | set(where.not_fetched)
    never = []
    for row in joined["unmatched"]:
        url = where.absolute(row["url"])
        if url and url not in met and bare_host(urlsplit(url).netloc) == where.host:
            never.append(row)
    never.sort(key=lambda row: -row["clicks"])
    facts = {"file": joined["file"], "rows": joined["rows"], "rows_matched": joined["matched_to_posts"],
             "rows_not_matched": joined["not_matched"], "rows_unusable": joined["unusable"],
             "at_row_limit": joined["at_row_limit"], "clicks_total": joined["clicks_total"],
             "never_met": len(never), "notes": export["notes"]}
    traffic = {url: {"clicks": numbers["clicks"], "impressions": numbers["impressions"]}
               for url, numbers in joined["totals"]["current"].items()}
    return traffic, facts, [{"url": row["url"], "clicks": row["clicks"], "why": row["why"]}
                            for row in never[:NEVER_MET_KEPT]]


# ---------------------------------------------------------------------------
# Comparison with an earlier audit
# ---------------------------------------------------------------------------

def seen_in(crawl: dict) -> tuple[set[str], set[str]]:
    """(URLs this crawl has an answer for, URLs it met but can say nothing about)."""
    failed = {r["url"] for r in crawl["pages"] if r["status"] in (0, 429) or r["status"] >= 500}
    seen = {r["url"] for r in crawl["pages"]} - failed | {v["url"] for v in crawl["host_variants"]}
    seen |= {f["url"] for f in crawl["sitemaps"]["files"]}
    if crawl["robots"]:
        seen.add(crawl["robots"]["url"])
    checked = crawl["assets"] + crawl["external"]
    seen |= {a["url"] for a in checked if a["checked"]}
    missed = {a["url"] for a in checked if not a["checked"]} | {n["url"] for n in crawl["not_fetched"]}
    return seen, missed - seen | failed


def item_key(entry: dict) -> tuple[str, str]:
    return entry["url"], entry.get("key", "")


def compare(old: dict, findings: list[dict], not_run: list[dict], site: Facts) -> tuple[dict, list[dict]]:
    """(the comparison block, one row for each URL). Sets `change` on entries and `since_previous` on findings."""
    seen, missed = seen_in(site.crawl)
    # A speed finding is settled by a speed test of the same address, not by the crawl.
    tested = {address for result in (site.speed or {"results": []})["results"]
              for address in (result["url"], origin(result["url"]))}
    idle = {entry["id"] for entry in not_run}
    now = {f["id"]: f for f in findings}
    before = {f["id"]: f for f in old["findings"]}
    old_ids = {entry["id"] for part in ("findings", "passed", "not_run") for entry in old[part]}
    rows, by_check = [], []
    for one in CHECKS:
        current = {item_key(e): e for e in now.get(one.id, {}).get("urls", [])}
        earlier = {item_key(e): e for e in before.get(one.id, {}).get("urls", [])}
        if not current and not earlier:
            continue
        level = (now.get(one.id) or before[one.id])["level"]
        tally = dict.fromkeys(("new", "fixed", "still", "not_seen"), 0)

        def note(change: str, entry: dict) -> None:
            tally[change] += 1
            rows.append({"check": one.id, "level": level, "url": entry["url"], "change": change,
                         "detail": entry["detail"], "page": entry["page"]})

        for key, entry in current.items():
            entry["change"] = "still" if key in earlier else "new"
            note(entry["change"], entry)
        for key, entry in earlier.items():
            if key in current:
                continue
            answered = entry["url"] in seen or any(page in seen for page in pages_of(entry))
            # Facts about the whole site, such as a sitemap entry, have no page. The check itself ran again.
            whole_site = not entry["page"] and entry["url"] not in missed
            if one.id in ("cwv-field-not-good", "lab-performance-poor"):
                answered, whole_site = entry["url"] in tested, False
            known = one.id not in idle and entry["url"] not in missed and (answered or whole_site)
            note("fixed" if known else "not_seen", entry)
        if one.id in now:
            now[one.id]["since_previous"] = dict(tally)
        by_check.append({"id": one.id, "title": one.title, "level": level, **tally,
                         "new_check": one.id not in old_ids})
    known_ids = {one.id for one in CHECKS}
    block = {
        "previous_date": old["coverage"]["crawled_on"],
        "totals": {name: sum(c[name] for c in by_check) for name in ("new", "still", "fixed", "not_seen")},
        "by_check": by_check,
        "better": [c["id"] for c in by_check if c["fixed"] > c["new"]],
        "worse": [c["id"] for c in by_check if c["new"] > c["fixed"] and not c["new_check"]],
        "checks_added": sorted(known_ids - old_ids), "checks_gone": sorted(old_ids - known_ids),
    }
    return block, rows


def load_previous(folder: str, host: str, out: str) -> dict:
    if os.path.realpath(folder) == os.path.realpath(out):
        raise InputProblem("--previous is the folder of this run. Name the folder of the earlier audit.")
    old = load_findings(folder)
    if bare_host(old["coverage"]["host"]) != bare_host(host):
        raise InputProblem(f"{folder} holds an audit of {old['coverage']['host']}, not of {host}.")
    return old


# ---------------------------------------------------------------------------
# The files of the checks step
# ---------------------------------------------------------------------------

def joined_rules(by_agent: dict, everyone: str) -> str:
    return "; ".join(("" if agent == everyone else f"{agent}: ") + ", ".join(rules)
                     for agent, rules in by_agent.items() if rules)


def index_rows(site: Facts):
    for url, record in site.records.items():
        verdict, page = site.verdicts[url], record["page"]
        target = site.records.get(verdict["canonical"])
        yield {
            "url": url, "status": record["status"], "indexable": verdict["indexable"], "reasons": verdict["reasons"],
            "canonical": verdict["canonical"], "canonical_status": target["status"] if target else None,
            "meta_robots": joined_rules(page["meta_robots"], "robots") if page else None,
            "x_robots": joined_rules(record["x_robots"], "*"), "googlebot_allowed": site.googlebot(url)[0],
            "in_sitemap": record["in_sitemap"], "inlinks": len(site.inlinks.get(url, ())), "depth": record["depth"],
            "title": page["title"] if page else None, "words": page["word_count"] if page else None,
            **(site.traffic or {}).get(url, {})}


def redirect_rows(site: Facts):
    for url, end in site.redirects.items():
        yield {"start_url": url, "hops": len(end["hops"]), "path": hop_text(end), "final_url": end["final_url"],
               "final_status": end["final_status"], "kind": end["kind"],
               "linked_from": len(site.inlinks.get(url, ())), "in_sitemap": site.records[url]["in_sitemap"]}


def broken_rows(site: Facts, findings: list[dict]):
    """One row for each page that carries a broken link or file."""
    urls = {f["id"]: [entry["url"] for entry in f["urls"]] for f in findings}
    for target in urls.get("broken-internal-links", []) + urls.get("server-errors", []):
        for page in site.linking(target):
            for link in site.inlinks[target][page]:
                yield {"source_page": page, "target": target, "status": failure(site.records[target]),
                       "anchor_text": link["text"], "kind": "page"}
    assets, users = {a["url"]: a for a in site.crawl["assets"]}, asset_users(site)
    for target in urls.get("broken-assets", []):
        for page in users.get(target, []):
            yield {"source_page": page, "target": target, "status": failure(assets[target]), "anchor_text": "",
                   "kind": assets[target]["kind"]}
    external, users = {e["url"]: e for e in site.crawl["external"]}, external_users(site)
    for target in urls.get("broken-external-links", []):
        for page, text in users.get(target, {}).items():
            yield {"source_page": page, "target": target, "status": failure(external[target]), "anchor_text": text,
                   "kind": "external"}


def hreflang_rows(site: Facts):
    for page, alternates in site.alternates.items():
        for alternate in alternates:
            target = site.records.get(alternate["url"])
            yield {"page": page, "code": alternate["code"], "target": alternate["url"] or alternate["raw"],
                   "method": alternate["method"], "valid": hreflang_fault(alternate["code"]) is None,
                   "target_status": target["status"] if target else None,
                   "returns": site.lists_back(alternate["url"], page) if target else None}


def issue_rows(site: Facts, findings: list[dict]):
    """One row for each entry. Clicks are those of the page that carries the problem."""
    status = {a["url"]: a["status"] for a in site.crawl["assets"] + site.crawl["external"]}
    status.update((url, r["status"]) for url, r in site.records.items())
    for finding in findings:
        for entry in finding["urls"]:
            yield {"check": finding["id"], "level": finding["level"], "url": entry["url"], "detail": entry["detail"],
                   "page": entry["page"], "section": section_of(entry["page"]) if entry["page"] else None,
                   "status": status.get(entry["url"]), **(site.traffic or {}).get(entry["page"], {}),
                   "change": entry.get("change")}


def coverage_lines(c: dict) -> list[str]:
    lines = [f"Crawled on {c['crawled_on']}, from {c['start_url']}.",
             f"{many(c['pages_fetched'], 'URL')} fetched: {many(c['html_200'], 'HTML page')} with status 200, "
             f"{many(c['redirects'], 'redirect')}, {many(c['client_errors'], 'client error')} (4xx), "
             f"{many(c['server_errors'], 'server error')} (5xx), {many(c['network_errors'], 'network error')}, "
             f"{many(c['other_files'], 'other file')}."]
    if c["limit_reached"]:
        lines.append(f"**The page limit was reached** with {many(c['still_queued'], 'URL')} still waiting. Counts are for "
                     "the part that was read.")
    else:
        lines.append("The page limit was not reached.")
    if c["robots_obeyed"]:
        line = f"The crawl obeyed robots.txt and left out {many(c['skipped_for_robots'], 'URL')} for that reason."
        if c["skipped_though_googlebot_may"]:
            line += (f" Googlebot may fetch {c['skipped_though_googlebot_may']:,} of them. "
                     "**Those pages were not checked.**")
        lines.append(line)
    else:
        lines.append("The crawl ignored robots.txt, on the word of the site's owner.")
    lines.append(f"Images, scripts and stylesheets checked: {c['assets_checked']:,} of {c['assets_found']:,}. "
                 f"Links to other sites checked: {c['external_checked']:,} of {c['external_found']:,}.")
    export = c["export"]
    if export:
        lines.append(f"Search Console export: {export['file']}, {many(export['rows'], 'row')}, {export['rows_matched']:,} "
                     f"matched to a crawled page, {many(export['clicks_total'], 'click')} in all rows. " + ("The file is at the 1,000-row limit, so a page without clicks here "
                                                       "may have some." if export["at_row_limit"] else ""))
        lines += export["notes"]
    else:
        lines.append("No Search Console export was given, so clicks are not known.")
    speed = c["speed"]
    if speed:
        lines.append(f"Speed tested on {speed['tested_on']}: {many(speed['pages'], 'page')}"
                     + ("." if speed["has_field_data"] else ", without real-user figures.")
                     + (f" The test ended early: {speed['stopped']}." if speed["stopped"] else ""))
    else:
        lines.append("Speed was not tested.")
    return [sitecrawl.collapse(line) for line in lines + c["notes"]]


def health_line(health: dict) -> str:
    if not health["html_pages"]:
        return "No HTML page answered with status 200."
    return (f"{health['html_pages'] - health['with_blocker_or_problem']:,} of {health['html_pages']:,} HTML pages "
            f"({percent(health['share_without'])}) carry no blocker and no problem. "
            f"{health['indexable']:,} pages can be indexed, by what they ask for. Faults of the whole site, such as in "
            "robots.txt, are not in this share.")


def finding_lines(finding: dict) -> list[str]:
    lines = [f"### {finding['title']}", "", f"`{finding['id']}`", ""]
    count = f"- **{counted(finding['count'], finding['unit'])}**"
    if finding["pages_affected"]:
        count += f", on {many(finding['pages_affected'], 'page')}"
        if finding["share_of_pages"] is not None:
            count += f" ({percent(finding['share_of_pages'])} of the HTML pages)"
        if "clicks" in finding:
            count += f", which earn {many(finding['clicks'], 'click')}"
    else:
        count += ", whole site"
    lines.append(count)
    if finding["threshold"]:
        lines.append(f"- Counted when: {md(finding['threshold'])}")
    lines.append(f"- Basis: {BASES[finding['basis']]}. {finding['source']}")
    lines.append(f"- Why: {finding['why']}")
    lines.append(f"- Fix: {finding['fix']}")
    if len(finding["sections"]) > 1:
        lines.append("- Where: " + ", ".join(f"{s['section']} ({s['count']:,})" for s in finding["sections"]))
    lines += [f"- {md(fact)}" for fact in finding["facts"]]
    if finding["could_not_check"]:
        lines.append(f"- Could not be checked: {md(unchecked_text(finding))}")
    if "since_previous" in finding:
        since = finding["since_previous"]
        lines.append(f"- Since the last audit: {since['new']} new, {since['still']} still there, {since['fixed']} fixed, "
                     f"{since['not_seen']} not seen")
    lines.append("- Examples:")
    for example in finding["examples"][:EXAMPLES_SHOWN]:
        lines.append(f"  - {md(example_name(example))}: {md(example['detail'])}")
    return lines + [""]


def comparison_lines(comparison: dict) -> list[str]:
    totals = comparison["totals"]
    lines = [f"## Since the audit of {comparison['previous_date']}", "",
             f"{totals['fixed']:,} fixed, {totals['still']:,} still there, {totals['new']:,} new, {totals['not_seen']:,} not "
             "seen. Not seen means that this crawl did not read the address, so nothing can be said.", ""]
    for name, ids in (("Better", comparison["better"]), ("Worse", comparison["worse"]),
                      ("Checks the earlier audit did not have", comparison["checks_added"]),
                      ("Checks that no longer exist", comparison["checks_gone"])):
        if ids:
            lines.append(f"- {name}: {', '.join(ids)}")
    return lines + ["", "All changes stand in `changes.csv`.", ""]


def never_met_count(data: dict) -> int:
    """How many addresses there are in all. The list itself is cut at NEVER_MET_KEPT."""
    return data["coverage"]["export"]["never_met"]


def never_met_lines(data: dict) -> list[str]:
    if not data["never_met"]:
        return []
    lines = ["", "## Pages with clicks that the crawl never met", "",
             "They are in the Search Console export, and no crawled page or sitemap names them. Nothing links to them, or "
             "they are gone. Open each one: a page that says it is missing can still answer 200.", ""]
    lines += [f"- {md(n['url'])}: {many(n['clicks'], 'click')}" for n in data["never_met"]]
    more = never_met_count(data) - len(data["never_met"])
    return lines + ([f"- and {more:,} more"] if more else [])


def findings_markdown(data: dict) -> str:
    coverage = data["coverage"]
    lines = [f"# Technical checks: {coverage['host']}", ""]
    if coverage["mostly_javascript"]:
        lines += [f"**Most pages look empty without JavaScript** ({coverage['javascript_pages']:,} of "
                  f"{data['health']['html_pages']:,}). This crawl does not run JavaScript, so the findings about texts, "
                  "titles, links and tags rest on near-empty pages. Status codes, redirects, robots.txt, sitemaps and "
                  "headers can still be trusted.", ""]
    lines += ["## What this rests on", ""] + [f"- {md(line)}" for line in coverage_lines(coverage)]
    lines += ["", "## The site as a whole", "", health_line(data["health"]), ""]
    lines += [f"- {level}: {sum(f['level'] == level for f in data['findings'])}" for level in LEVELS] + [""]
    if data["comparison"]:
        lines += comparison_lines(data["comparison"])
    headings = {"blocker": "Blockers: pages that should be found cannot be crawled or indexed",
                "problem": "Problems: visitors are lost, or search engines get mixed signals",
                "improve": "Worth improving: a small gain", "note": "Good to know: facts, often on purpose"}
    for level in LEVELS:
        found = [f for f in data["findings"] if f["level"] == level]
        if found:
            lines += [f"## {headings[level]}", ""]
            for finding in found:
                lines += finding_lines(finding)
    lines += ["## Passed", ""] + [
        f"- {p['title']} (`{p['id']}`): nothing found"
        + (f". Could not be checked: {md(unchecked_text(p))}" if p["could_not_check"] else "")
        + "".join(f". {md(fact)}" for fact in p["facts"]) for p in data["passed"]]
    lines += ["", "## Not run", ""] + [f"- {n['title']} (`{n['id']}`): {md(n['reason'])}" for n in data["not_run"]]
    if data["structured_data_types"]:
        lines += ["", "## Structured data on the site", "",
                  "Types and the number of pages. Whether each has the properties it needs is not checked here.", ""]
        lines += [f"- {md(t['type'])} ({t['format']}): {many(t['pages'], 'page')}" for t in data["structured_data_types"]]
    return "\n".join(lines + never_met_lines(data)) + "\n"


HOW_TO_FILL = [
    "Copy this file to 03_plan.json and fill in the copy.",
    "decision: fix, intended (it is on purpose), ask (somebody who knows the site must decide) or later (real, but not "
    "worth doing now).",
    "Every blocker, problem and improve needs a decision. A note may stay empty and is then listed as good to know.",
    "fix needs a priority (1, 2 or 3) and an owner (developer, content, hosting or seo). Other decisions take no priority.",
    "ask needs the question in note. later needs the reason in note.",
    f"A blocker that is not priority 1, and a blocker or problem that is not to be fixed, needs a note of at least "
    f"{NOTE_MIN} characters.",
    "intended_urls: addresses of a finding that are on purpose although the rest is to be fixed. They leave the fix list.",
    "intended_note: why those addresses are on purpose. note stays for the fix.",
    "extra: something no check covers. Give a title, what it is, a priority and an owner. Leave the list empty if there "
    "is nothing.",
    "Do not change id or findings_id.",
]


def plan_template(data: dict) -> dict:
    how_to_fill = list(HOW_TO_FILL)
    if data["never_met"]:
        count = never_met_count(data)
        how_to_fill.append(f"{many(count, 'address', 'addresses')} with clicks {'was' if count == 1 else 'were'} never met by "
                           "the crawl. The list stands at the end of 03_findings.md. Open them, and add an extra entry for "
                           "those that need work.")
    return {"tool": TOOL, "findings_id": data["findings_id"], "how_to_fill": how_to_fill,
            "findings": [{"id": f["id"], "level": f["level"], "title": f["title"], "count": f["count"], "decision": "",
                          "priority": None, "owner": "", "note": "", "intended_urls": [], "intended_note": ""} for f in data["findings"]],
            "extra": []}


# ---------------------------------------------------------------------------
# Subcommands: crawl, speed, checks
# ---------------------------------------------------------------------------

def cmd_crawl(args, fetch, sleep) -> int:
    result = sitecrawl.crawl_from_args(args, fetch=fetch, sleep=sleep)
    meta, robots = result["meta"], result["robots"]
    if robots and robots["state"] == "unreachable" and not meta["robots_ignored"]:
        print("robots.txt could not be fetched, so the crawl stopped after the start page. Google does the same: it stops "
              "crawling the site, and for up to 30 days it uses the last good copy of the file.")
    if meta["limit_reached"]:
        print(f"Only a part of the site was read: {many(meta['queued_when_stopped'], 'URL')} still waited. Run again with "
              f"a higher --max-pages (it was {args.max_pages}) and --force.")
    site = Facts(result, args.today)
    empty = len(app_pages(site))
    if site.html and empty / len(site.html) >= MOSTLY_JAVASCRIPT_SHARE:
        print(f"Most HTML pages look empty without JavaScript ({empty} of {len(site.html)}). This crawler does not run "
              "it, so checks of texts, titles and links will say little.")
    return 0


def load_crawl(path: str) -> dict:
    crawl = load_json(path, "Run the crawl step first.")
    needed = ("meta", "pages", "not_fetched", "robots", "sitemaps", "assets", "external", "host_variants", "start_chain")
    if not isinstance(crawl, dict) or any(name not in crawl for name in needed):
        raise InputProblem(f"{path} is not a crawl file written by sitecrawl.py.")
    return crawl


def pick_pages(site: Facts, most: int) -> list[dict]:
    """The start page, then one page for each section, the largest section first, with the reason for each."""
    good = {r["url"] for r in site.indexable}
    picked = [{"url": site.start, "why": "the start page"}] if site.start in good else []
    sections: dict[str, list[str]] = {}
    for url in good:
        sections.setdefault(section_of(url), []).append(url)
    for name, urls in sorted(sections.items(), key=lambda s: (-len(s[1]), s[0])):
        rest = site.by_weight(url for url in urls if url != site.start)
        if rest:
            clicks = site.clicks(rest[0])
            why = f"most clicks ({clicks:,})" if clicks else f"most internal links ({len(site.inlinks.get(rest[0], ()))})"
            picked.append({"url": rest[0], "why": f"{why} in {name}, {many(len(urls), 'page')}"})
    return picked[:most]


def speed_rows(data: dict):
    why = {p["url"]: p["why"] for p in data["pages"]}
    for result in data["results"]:
        lab, own = result["lab"], not result["field"]["origin_fallback"]
        shown = result["field"] if result["field"]["metrics"] else result["origin"]
        vitals = pagespeed.core_web_vitals(shown)
        row = {"url": result["url"], "strategy": result["strategy"], "why_picked": why[result["url"]],
               "lab_score": None if lab["performance_score"] is None else round(lab["performance_score"] * 100),
               "error": (lab["runtime_error"] or {}).get("message"),
               "field_of": ("page" if own and shown is result["field"] else "whole site") if vitals else None}
        for column, name in zip(("lcp", "cls", "tbt", "fcp", "speed_index"), pagespeed.LAB_AUDITS):
            row[column] = (lab["audits"][name] or {}).get("displayValue")
        for short, metric in vitals.items():
            row[f"field_{short.lower()}"] = metric["percentile"]
            row[f"field_{short.lower()}_category"] = metric["category"]
        yield row
    for error in data["errors"]:
        yield {"url": error["url"], "strategy": error["strategy"], "why_picked": why[error["url"]],
               "error": error["message"]}


def cmd_speed(args, fetch, sleep) -> int:
    if not re.fullmatch(r"[A-Z_][A-Z0-9_]*", args.key_env):
        raise InputProblem("--key-env takes the name of an environment variable, in capital letters. What was given is not "
                           "repeated here, in case it is the key itself. Never put the key in a command.")
    if args.url:
        pages = [{"url": sitecrawl.start_url_from(url), "why": "named by the user"} for url in dict.fromkeys(args.url)]
        if len(pages) > args.max_urls:
            raise InputProblem(f"{len(pages)} addresses were given and --max-urls is {args.max_urls}. Raise it, or name "
                               "fewer.")
    else:
        crawl = load_crawl(os.path.join(args.out, CRAWL_FILE))
        traffic = join_export(crawl, args.gsc)[0] if args.gsc else None
        pages = pick_pages(Facts(crawl, args.today, traffic), args.max_urls)
        if not pages:
            raise InputProblem("The crawl holds no page that answers 200 and can be indexed, so there is nothing to test. "
                               "Name one with --url.")
    for page in pages:
        why = pagespeed.why_unreachable(page["url"])
        if why:
            raise InputProblem(f"Google cannot reach {page['url']}: {why}. No call was made.")
    key = os.environ.get(args.key_env, "").strip()
    if not key:
        raise InputProblem(f"No key in the environment variable {args.key_env}. The speed step is optional: go on without "
                           "it, or get a free key from a Google Cloud project with the PageSpeed Insights API enabled "
                           "and put it in that variable.")
    strategies = list(pagespeed.STRATEGIES) if args.strategy == "both" else [args.strategy]
    calls, (low, high) = len(pages) * len(strategies), SPEED_SECONDS
    print(f"{many(calls, 'call')} to the PageSpeed Insights API: {many(len(pages), 'page')}, {' and '.join(strategies)}. "
          f"Each takes roughly {low} to {high} seconds (a rule of thumb).", flush=True)
    data = pagespeed.run(pages, strategies, key, fetch=fetch, sleep=sleep, delay=args.delay, timeout=args.timeout,
                         log=lambda line: print(line, flush=True))
    if not data["results"]:
        raise InputProblem(f"Nothing was measured: {data['stopped'] or data['errors'][0]['message']}. "
                           "Nothing was written.")
    data = {"tool": TOOL, "tested_on": args.today.isoformat(),
            "settings": {"strategies": strategies, "max_urls": args.max_urls, "delay": args.delay,
                         "timeout": args.timeout, "key_env": args.key_env}, "pages": pages, **data}
    os.makedirs(args.out, exist_ok=True)
    paths = [os.path.join(args.out, name) for name in (SPEED_FILE, "speed.csv")]
    save_json(paths[0], data)
    save_csv(paths[1], SPEED_COLUMNS, speed_rows(data))
    print(f"Measured: {many(len(data['results']), 'result')}, {many(len(data['errors']), 'error')}. Real-user figures: "
          f"{'yes' if data['has_field_data'] else 'none in any answer'}.")
    if data["stopped"]:
        print(f"Stopped early: {data['stopped']}. What was measured before is kept.")
    print("Saved: " + ", ".join(paths))
    return 0


def cmd_checks(args) -> int:
    plan = os.path.join(args.out, PLAN_FILE)
    if os.path.exists(plan) and not args.force:
        raise InputProblem(f"{plan} exists. It was written for the present findings. Pass --force to run the checks "
                           "again: the plan then has to be filled in anew.")
    crawl = load_crawl(args.crawl or os.path.join(args.out, CRAWL_FILE))
    traffic = export = None
    never_met: list[dict] = []
    if args.gsc:
        traffic, export, never_met = join_export(crawl, args.gsc)
    speed_path = os.path.join(args.out, SPEED_FILE)
    speed = load_json(speed_path, "Run the speed step again, or delete the file.") if os.path.exists(speed_path) else None
    old = load_previous(args.previous, crawl["meta"]["scope_host"], args.out) if args.previous else None
    site = Facts(crawl, args.today, traffic, speed)
    findings, passed, not_run = run_checks(site)
    comparison, changes = compare(old, findings, not_run, site) if old else (None, [])
    data = {"tool": TOOL, "checked_on": args.today.isoformat(), "findings_id": findings_id(findings),
            "coverage": coverage_of(site, export), "health": health_of(site, findings), "comparison": comparison,
            "findings": findings, "passed": passed, "not_run": not_run,
            "structured_data_types": structured_data_types(site), "never_met": never_met, "traffic": traffic}
    os.makedirs(args.out, exist_ok=True)

    def path(name: str) -> str:
        return os.path.join(args.out, name)

    tables = [("issue-urls.csv", ISSUE_COLUMNS, issue_rows(site, findings)),
              ("indexability.csv", INDEX_COLUMNS, index_rows(site)),
              ("redirects.csv", REDIRECT_COLUMNS, redirect_rows(site)),
              ("broken-links.csv", BROKEN_COLUMNS, broken_rows(site, findings))]
    optional = {"hreflang.csv": (HREFLANG_COLUMNS, hreflang_rows(site) if site.alternates else None),
                "changes.csv": (CHANGE_COLUMNS, changes if old else None)}
    for name, (columns, rows) in optional.items():
        if rows is not None:
            tables.append((name, columns, rows))
        elif os.path.exists(path(name)):
            os.remove(path(name))           # left over from an earlier run of this step
    save_json(path(FINDINGS_FILE), data)
    save_text(path("03_findings.md"), findings_markdown(data))
    for name, columns, rows in tables:
        save_csv(path(name), columns, rows)
    save_json(path(TEMPLATE_FILE), plan_template(data))

    print(", ".join(f"{level} {sum(f['level'] == level for f in findings)}" for level in LEVELS)
          + f". Passed {len(passed)}, not run {len(not_run)}.")
    print(health_line(data["health"]))
    if data["coverage"]["mostly_javascript"]:
        print("Warning: most pages look empty without JavaScript. Findings about texts, titles and links say little.")
    if export:
        print(f"Search Console export: {export['rows_matched']} of {export['rows']} rows matched a crawled page.")
    if comparison:
        totals = comparison["totals"]
        print(f"Since {comparison['previous_date']}: {totals['fixed']} fixed, {totals['still']} still there, "
              f"{totals['new']} new, {totals['not_seen']} not seen.")
    print("Saved: " + ", ".join(path(name) for name in [FINDINGS_FILE, "03_findings.md", TEMPLATE_FILE]
                                + [name for name, _, _ in tables]))
    return 0


# ---------------------------------------------------------------------------
# Subcommand: finalize
# ---------------------------------------------------------------------------

PLAN_FIELDS = {"tool", "findings_id", "how_to_fill", "findings", "extra"}
ENTRY_FIELDS = {"id", "level", "title", "count", "decision", "priority", "owner", "note", "intended_urls",
                "intended_note"}
EXTRA_FIELDS = {"title", "what", "priority", "owner", "note"}


def load_findings(folder: str) -> dict:
    path = os.path.join(folder, FINDINGS_FILE)
    data = load_json(path, "Run the checks step first.")
    if not isinstance(data, dict) or data.get("tool") != TOOL or "findings_id" not in data:
        raise InputProblem(f"{path} was not written by the checks step.")
    return data


def _is_priority(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value in (1, 2, 3)


def _words(entry: dict, name: str) -> str:
    value = entry.get(name)
    return value.strip() if isinstance(value, str) else ""


def check_entry(entry: dict, finding: dict) -> list[str]:
    """Every problem with the decision on one finding."""
    level, decision, note = finding["level"], _words(entry, "decision"), _words(entry, "note")
    priority, owner = entry.get("priority"), _words(entry, "owner")
    problems = [f"unknown field {name}" for name in sorted(set(entry) - ENTRY_FIELDS)]
    if owner and owner not in OWNERS:
        problems.append(f"owner \"{owner}\" is not one of {', '.join(OWNERS)}")
    if decision and decision not in DECISIONS:
        return problems + [f"decision \"{decision}\" is not one of {', '.join(DECISIONS)}"]
    if not decision and level != "note":
        problems.append(f"needs a decision, because its level is {level}")
    if decision == "fix":
        if not _is_priority(priority):
            problems.append("fix needs a priority of 1, 2 or 3")
        elif level == "blocker" and priority != 1 and len(note) < NOTE_MIN:
            problems.append(f"a blocker with priority {priority} needs a note of at least {NOTE_MIN} characters")
        if not owner:
            problems.append(f"fix needs an owner: {', '.join(OWNERS)}")
    elif priority not in (None, ""):
        problems.append("only fix takes a priority")
    if decision in ("ask", "later") and not note:
        problems.append(f"{decision} needs a note with the {'question' if decision == 'ask' else 'reason'}")
    elif decision in ("intended", "ask", "later") and level in ("blocker", "problem") and len(note) < NOTE_MIN:
        problems.append(f"a {level} decided {decision} needs a note of at least {NOTE_MIN} characters")
    intended = entry.get("intended_urls", [])
    if _words(entry, "intended_note") and not intended:
        problems.append("intended_note needs the addresses in intended_urls")
    if not isinstance(intended, list):
        return problems + ["intended_urls must be a list"]
    urls = {e["url"] for e in finding["urls"]}
    problems += [f"intended_urls: {url} is not an address of this finding" for url in intended if url not in urls]
    if decision == "fix" and urls <= set(map(str, intended)):
        problems.append("every address is marked as intended, so the decision is intended")
    return problems


def check_extra(entry, number: int) -> list[str]:
    if not isinstance(entry, dict):
        return [f"extra {number}: must be an object"]
    problems = [f"unknown field {name}" for name in sorted(set(entry) - EXTRA_FIELDS)]
    problems += [f"{name} is missing" for name in ("title", "what") if not _words(entry, name)]
    if not _is_priority(entry.get("priority")):
        problems.append("priority must be 1, 2 or 3")
    if _words(entry, "owner") not in OWNERS:
        problems.append(f"owner must be one of {', '.join(OWNERS)}")
    return [f"extra {number}: {problem}" for problem in problems]


def check_plan(data: dict, plan) -> list[str]:
    """Every problem with the filled plan. An empty list means it can be used."""
    if not isinstance(plan, dict) or not isinstance(plan.get("findings"), list):
        return ["the file must be an object with a list called findings"]
    if plan.get("findings_id") != data["findings_id"]:
        return ["findings_id does not match. The plan was written for other findings. Fill in the new template"]
    problems = [f"unknown field {name}" for name in sorted(set(plan) - PLAN_FIELDS)]
    findings, seen = {f["id"]: f for f in data["findings"]}, set()
    for number, entry in enumerate(plan["findings"], 1):
        name = entry.get("id") if isinstance(entry, dict) else None
        if not isinstance(name, str) or name not in findings:
            problems.append(f"entry {number}: unknown id {name}")
        elif name in seen:
            problems.append(f"{name}: listed twice")
        else:
            seen.add(name)
            problems += [f"{name}: {problem}" for problem in check_entry(entry, findings[name])]
    problems += [f"{name}: missing from the plan" for name in findings if name not in seen]
    extra = plan.get("extra", [])
    if not isinstance(extra, list):
        return problems + ["extra must be a list"]
    return problems + [p for number, entry in enumerate(extra, 1) for p in check_extra(entry, number)]


def settle(data: dict, plan: dict) -> dict:
    """The checked plan joined to the findings, sorted into what to do and what to leave."""
    entries = {entry["id"]: entry for entry in plan["findings"]}
    decided = {name: [] for name in (*DECISIONS, "good_to_know")}
    for finding in data["findings"]:
        entry = entries[finding["id"]]
        intended = set(entry.get("intended_urls", []))
        left = [e for e in finding["urls"] if e["url"] not in intended]
        pages = {page for e in left for page in pages_of(e)}
        decision = _words(entry, "decision")
        if any("group" in e for e in left):
            examples = group_examples(left, EXAMPLES_SHOWN)
        else:
            examples = [e for e in finding["examples"] if e["url"] not in intended][:EXAMPLES_SHOWN] or [
                {"url": e["url"], "detail": e["detail"]} for e in left[:EXAMPLES_SHOWN]]
        row = {name: finding[name] for name in ("id", "title", "level", "unit", "why", "fix", "basis", "source")}
        row.update({"count": count_of(left), "count_found": finding["count"], "pages_affected": len(pages),
                    **add_up(pages, data["traffic"]), "decision": decision or None, "priority": entry.get("priority") or None,
                    "owner": _words(entry, "owner"), "note": _words(entry, "note"), "intended_urls": sorted(intended),
                    "intended_note": _words(entry, "intended_note"), "addresses_found": len({e["url"] for e in finding["urls"]}),
                    "urls": left if decision == "fix" else [], "examples": examples})
        decided[decision or "good_to_know"].append(row)
    for number, entry in enumerate(plan.get("extra", []), 1):
        decided["fix"].append({
            "id": f"extra-{number}", "title": _words(entry, "title"), "level": "extra", "unit": "", "why": _words(entry, "what"),
            "fix": "", "basis": "", "source": "Seen by the person or agent who did the audit", "count": None,
            "count_found": None, "pages_affected": None, "decision": "fix", "priority": entry["priority"],
            "owner": _words(entry, "owner"), "note": _words(entry, "note"), "intended_urls": [], "intended_note": "",
            "addresses_found": 0, "urls": [],
            "examples": []})
    decided["fix"].sort(key=lambda row: (row["priority"], *importance(row)))
    return decided


def summary_markdown(data: dict, decided: dict, today: date) -> str:
    fixes = decided["fix"]
    lines = [f"# Technical audit: {data['coverage']['host']}", "", f"Plan checked on {today.isoformat()}.", "",
             "## Counts", "", "| Decision | Findings |", "|---|---|"]
    lines += [f"| {name.replace('_', ' ')} | {len(rows)} |" for name, rows in decided.items()]
    lines += ["", ", ".join(f"Priority {n}: {sum(r['priority'] == n for r in fixes)}" for n in (1, 2, 3)) + "."]
    partly = [row for row in fixes if row["intended_urls"]]
    if partly:
        count = sum(len(row["intended_urls"]) for row in partly)
        lines += ["", f"On purpose inside findings that get fixed: {many(count, 'address', 'addresses')} in "
                      f"{many(len(partly), 'finding')}."]
    lines += ["", "## Fix list", ""]
    if fixes:
        lines += ["| Priority | What | Level | Count | Pages | Clicks | Who | Note |", "|---|---|---|---|---|---|---|---|"]
        for row in fixes:
            count = "" if row["count"] is None else counted(row["count"], row["unit"])
            clicks = row.get("clicks", "not known" if data["traffic"] is None and row["pages_affected"] else "")
            lines.append("| " + " | ".join(md(cell) for cell in (
                row["priority"], f"{row['title']} ({row['id']})", row["level"], count, pages_text(row), clicks,
                row["owner"], row["note"])) + " |")
        lines.append("")
        for row in fixes:
            basis = f" Basis: {BASES[row['basis']]}." if row["basis"] else ""
            lines.append(f"- **{md(row['title'])}**: {md(row['fix'] or row['why'])}{basis}")
            lines += [f"  - {md(example_name(e))}: {md(e['detail'])}" for e in row["examples"]]
    else:
        lines.append("Nothing was decided as a fix.")
    lines += ["", "## On purpose", ""]
    on_purpose = [f"- {md(r['title'])} ({counted(r['count'], r['unit'])}): {md(r['note']) or 'no reason was noted'}"
                  for r in decided["intended"]]
    on_purpose += [f"- {md(r['title'])}: {len(r['intended_urls']):,} of "
                   f"{many(r['addresses_found'], 'address is', 'addresses are')} on purpose: "
                   f"{', '.join(map(md, r['intended_urls']))}. "
                   f"Reason: {md(r['intended_note'] or r['note']) or 'none was noted'}"
                   for name, rows in decided.items() if name != "intended" for r in rows if r["intended_urls"]]
    lines += on_purpose or ["Nothing."]
    for name, heading in (("ask", "Questions for the site's owner"), ("later", "Put off"), ("good_to_know", "Good to know")):
        rows = decided[name]
        lines += ["", f"## {heading}", ""] + ([
            f"- {md(r['title'])} ({counted(r['count'], r['unit'])})" + (f": {md(r['note'])}" if r["note"] else "") for r in rows]
            or ["Nothing."])
    lines += never_met_lines(data)
    lines += ["", "## What this rests on", ""] + [f"- {md(line)}" for line in coverage_lines(data["coverage"])]
    lines += ["", health_line(data["health"])]
    if data["comparison"]:
        lines += [""] + comparison_lines(data["comparison"])
    return "\n".join(lines).rstrip() + "\n"


def fix_rows(fixes: list[dict]):
    for row in fixes:
        shown = {f"example_{n}": f"{example_name(e)} ({e['detail']})" for n, e in enumerate(row["examples"], 1)}
        yield {**row, **shown, "pages_affected": pages_text(row), "basis": BASES.get(row["basis"], "")}


def fix_url_rows(fixes: list[dict], traffic: dict | None):
    for row in fixes:
        for entry in row["urls"]:
            yield {**{name: row[name] for name in ("priority", "owner", "id", "level")}, "url": entry["url"],
                   "detail": entry["detail"], "page": entry["page"],
                   "clicks": (traffic or {}).get(entry["page"], {}).get("clicks")}


def cmd_finalize(args) -> int:
    data = load_findings(args.out)
    path = args.plan or os.path.join(args.out, PLAN_FILE)
    if not os.path.exists(path) and os.path.exists(os.path.join(args.out, path)):
        path = os.path.join(args.out, path)
    plan = load_json(path, f"Copy {TEMPLATE_FILE} to {PLAN_FILE} and fill it in.")
    problems = check_plan(data, plan)
    if problems:
        raise InputProblem(f"{path} is not ready. {many(len(problems), 'problem')}:\n"
                           + "\n".join(f"  - {p}" for p in problems) + "\nNothing was written.")
    decided = settle(data, plan)
    paths = [os.path.join(args.out, name) for name in ("04_audit.json", "04_summary.md", "fix-list.csv", "fix-urls.csv")]
    save_json(paths[0], {"tool": TOOL, "finalized_on": args.today.isoformat(), "findings_id": data["findings_id"],
                         "coverage": data["coverage"], "health": data["health"], "comparison": data["comparison"],
                         "decisions": decided})
    save_text(paths[1], summary_markdown(data, decided, args.today))
    save_csv(paths[2], FIX_COLUMNS, fix_rows(decided["fix"]))
    save_csv(paths[3], FIX_URL_COLUMNS, fix_url_rows(decided["fix"], data["traffic"]))
    print("Decided: " + ", ".join(f"{name.replace('_', ' ')} {len(rows)}" for name, rows in decided.items()) + ".")
    print("Saved: " + ", ".join(paths))
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Technical SEO audit: crawl a site, check it, check the plan.")
    commands = parser.add_subparsers(dest="command", required=True)
    crawl = commands.add_parser("crawl", help="read the site and save what was seen")
    sitecrawl.add_crawl_arguments(crawl)
    speed = commands.add_parser("speed", help="optional: test sample pages with PageSpeed Insights")
    speed.add_argument("--out", required=True, help="the folder of this run")
    speed.add_argument("--url", action="append", default=[], help="a page to test; can be repeated")
    speed.add_argument("--max-urls", type=sitecrawl._number(int, 1), default=SPEED_MAX_URLS,
                       help="most pages to test (default %(default)s)")
    speed.add_argument("--strategy", choices=(*pagespeed.STRATEGIES, "both"), default="mobile",
                       help="which device to test as (default %(default)s)")
    speed.add_argument("--key-env", default="PAGESPEED_API_KEY", metavar="NAME",
                       help="the environment variable that holds the key (default %(default)s)")
    speed.add_argument("--gsc", metavar="FILE", help="Search Console Pages export, to pick the pages with most clicks")
    speed.add_argument("--delay", type=sitecrawl._number(float, 0), default=1.0,
                       help="seconds between calls (default %(default)s)")
    speed.add_argument("--timeout", type=sitecrawl._number(float, 1), default=120.0,
                       help="seconds to wait for one answer (default %(default)s)")
    checks = commands.add_parser("checks", help="run every check and write the form for the plan")
    checks.add_argument("--out", required=True, help="the folder of this run")
    checks.add_argument("--crawl", metavar="FILE", help=f"a crawl file (default: {CRAWL_FILE} in the folder)")
    checks.add_argument("--gsc", metavar="FILE", help="Search Console Pages export, CSV or zip")
    checks.add_argument("--previous", metavar="FOLDER", help="the folder of an earlier audit, to compare with")
    checks.add_argument("--force", action="store_true", help=f"run again although {PLAN_FILE} exists")
    finalize = commands.add_parser("finalize", help="check the plan and write the fix list")
    finalize.add_argument("--out", required=True, help="the folder of this run")
    finalize.add_argument("--plan", metavar="FILE", help=f"the filled plan (default: {PLAN_FILE} in the folder)")
    for command in (crawl, speed, checks, finalize):
        command.add_argument("--today", type=parse_day, default=None, metavar="YYYY-MM-DD",
                             help="the date to work with (default: today)")
    return parser


def main(argv: list[str] | None = None, fetch=sitecrawl.http_fetch, sleep=time.sleep) -> int:
    args = build_parser().parse_args(argv)
    args.today = args.today or date.today()
    try:
        if args.command == "crawl":
            return cmd_crawl(args, fetch, sleep)
        if args.command == "speed":
            return cmd_speed(args, fetch, sleep)
        return cmd_checks(args) if args.command == "checks" else cmd_finalize(args)
    except InputProblem as e:
        print(str(e), file=sys.stderr)
        return 2
    except OSError as e:
        print(f"Could not read or write {e.filename or 'a file'}: {e.strerror or e}.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
