#!/usr/bin/env python3
"""Landing page audit: what one to five pages say, ask and show, and what stands in a visitor's way.

Two steps. The agent looks and judges between them.

  1. measure   Read each page, run the checks a script can run, and lay out the evidence for the rest
                                   -> 01_pages.json, page-1.md ..., 02_checks.json, 02_checks.md, 03_audit.json, changes.csv
  2. finalize  Check the filled 03_audit.json and write the fix list and the sheets
                                   -> 04_summary.json, 04_summary.md, checks.csv, rewrites.csv, fixes.csv

`rate` reads visit and conversion counts: the range that fits a rate, and whether a difference could be chance.

Usage:
    python3 landing_audit.py measure --url https://www.example.com/ --out audit-out
    python3 landing_audit.py finalize --out audit-out
    python3 landing_audit.py rate --visits 1000 --conversions 30 --visits-b 1000 --conversions-b 48

It reads the HTML the server sends. It knows the order of things, not where they are drawn, so every statement about the
first screen is an estimate until the agent has looked at the page in a browser. It gives a page no mark and makes no
forecast. It sends GET and HEAD requests only, and never one to the action of a form.

Standard library only. Python 3.8+. A free key is needed for the optional lab speed test alone.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import ipaddress
import json
import math
import os
import re
import statistics
import sys
import time
import unicodedata
from collections import Counter, namedtuple
from datetime import date
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagespeed  # noqa: E402
import sitecrawl  # noqa: E402
from sitecrawl import InputProblem, collapse, normalize_url  # noqa: E402

TOOL = "landing-audit"
VERSION = "1.0"
USER_AGENT = "landing-page-audit/1.0 (open-source landing page audit tool)"   # names no person and no company

MAX_PAGES = 5              # this tool's choice: a close reading, not a crawl
MAX_HOPS = 5               # redirects followed by hand before giving up; this tool's choice
MAX_PROMISES = 10          # lines of --promise; this tool's choice
TOP_WORDS = 100            # this tool's estimate of a first screen: the first words outside menus
THIN_WORDS = 80            # below this the HTML holds too little text to judge; this tool's choice
SCRIPT_PAGE_WORDS = 200    # the same, for a page with signs that a script builds it; this tool's choice
LONG_PAGE_WORDS = 600      # from here a page should repeat its call to action; rule of thumb
MATCH_SHARE = 0.5          # share of a promise's words that should stand at the top; rule of thumb
MAX_ASSETS = 60            # asset requests for one page; this tool's choice
MAX_TARGETS = 10           # call-to-action targets checked for one page; this tool's choice
MAX_PLAIN_LINKS = 10       # plain links of the body named beside the calls to action; this tool's choice
BIG_IMAGE_BYTES = 300_000  # rule of thumb
ICON_PX = 48               # a picture with a side of this size or less is passed over as an icon; this tool's choice
TTFB_GOOD_MS = 800         # web.dev's rough guide
TTFB_POOR_MS = 1800        # web.dev's rough guide
LAB_SCORE_POOR = 50        # Lighthouse: 0 to 49 is poor
LAB_SCORE_GOOD = 90        # Lighthouse: 90 and up is good
SPEED_RUNS = 3             # the median of three runs, because lab scores change from run to run
SPEED_SECONDS = (10, 40)   # how long one speed test usually takes; rule of thumb
TARGET_PX = 24             # WCAG 2.2, 2.5.8 (Level AA)
COVER_SHARE = 0.3          # J12 passed beside a fixed element of this share of the screen or more gets a caution; this tool's choice
REWRITE_OPTIONS = 3        # options for each rewrite; this tool's choice
MAX_FIXES = 10             # fixes for one page; this tool's choice
HEADLINE_MAX_WORDS = 14    # rule of thumb, a caution only
BUTTON_MAX_WORDS = 6       # rule of thumb, a caution only
QUOTE_MIN_WORDS = 6        # shorter text in quotation marks is not taken for a customer's words; this tool's choice
REASON_MIN_WORDS = 5       # words a reason or a fix needs, so that it says something; this tool's choice
SHORT_QUOTE_WORDS = 3      # a pass that rests on fewer words gets a caution; this tool's choice
# Where that caution applies. A customer's name (J7) and the words of a button (J5, J6) are short by nature; this tool's choice.
SHORT_QUOTE_CHECKS = ("J1", "J2", "J3", "J4", "J8", "J9", "J11")
Z_95 = 1.959964            # the normal value for a 95% range
SMALL_CELL = 5             # convention: below this in any of the four cells, the exact test is used
CHANCE_LEVEL = 0.05        # convention
PHONE_MAX_WIDTH = 480      # a look counts as a phone up to this shown width; this tool's choice
COMPUTER_MIN_WIDTH = 1000  # a look counts as a computer from this shown width: a 1024 window less its scrollbar; this tool's choice
FULL_SIZE = 0.99           # below this scale a phone shows the page shrunk; this tool's choice

# English; add your own with --terms.
GENERIC_BUTTONS = ("submit", "send", "go", "ok", "click here", "here", "learn more", "read more", "more", "continue", "next",
                   "enter", "start")
# English; add your own with --terms.
PROOF_HEADINGS = ("trusted by", "our customers", "our clients", "used by", "loved by", "as seen in", "featured in",
                  "case studies", "customer stories", "testimonials", "reviews", "what customers say")
# English; add your own with --terms.
TRUST_TERMS = ("guarantee", "money back", "refund", "cancel", "free trial", "no credit card", "no card needed", "secure",
               "free shipping", "free returns", "warranty")
# English; add your own with --terms.
STOP_WORDS = tuple("""a an the this that these those and or but nor so if then than as of in on at by for with from into to is am are
    was were be been being do does did have has had will would can could should may might must i me my we us our you your he she
    it its they them their who what which when where why how not no all any just very too also up out""".split())
BUTTON_TOKENS = ("btn", "button", "cta")        # parts of a class or an id that mark a button; rule of thumb
SOCIAL_HOSTS = ("facebook.com", "instagram.com", "linkedin.com", "x.com", "twitter.com", "youtube.com", "tiktok.com",
                "pinterest.com")
QUOTE_CLASSES = frozenset("testimonial testimonials review reviews quote quotes".split())
CUSTOMER_CLASSES = frozenset("logo logos customer customers client clients partner partners brand brands trusted press".split())
# Parts of an id, a class or an aria-label that mark a cookie or consent notice; rule of thumb. Add your own with --terms.
NOTICE_TOKENS = ("cookie", "cookies", "consent", "gdpr", "ccpa", "cmp", "onetrust", "cookiebot", "didomi", "trustarc",
                 "usercentrics", "osano")
NOTICE_STARTS = ("cookie", "consent")           # a part that starts so counts too, as in "cookiebar"; rule of thumb
# Not looked for in a class: some content systems start the class of every component with "cmp"; rule of thumb.
NOT_IN_A_CLASS = frozenset(["cmp"])
TERM_KINDS = ("button", "proof", "trust", "stop", "notice")
PROMISE_KINDS = ("ad", "keyword", "email", "post")
ADSBOT_TOKENS = ("AdsBot-Google", "AdsBot-Google-Mobile")

MENU, FOOTER, BODY, NOTICE = "menu", "footer", "body", "notice"
PASS, FAIL, INFO, NOT_CHECKED, NA, JUDGE = "pass", "fail", "info", "not_checked", "na", "judge"
STATES = (FAIL, PASS, INFO, NOT_CHECKED, NA, JUDGE)
MEASURED, ESTIMATE, ONE_REQUEST, SEEN, JUDGED = "measured", "estimate", "one request", "seen", "judged"
BLOCKER, MAJOR, MINOR = "blocker", "major", "minor"
WEIGHTS = (BLOCKER, MAJOR, MINOR)
DOCUMENTED, THUMB, FACT = "documented", "rule of thumb", "fact"
VERDICTS = (PASS, FAIL, NOT_CHECKED)
WORDING_CHECKS = ("J1", "J2", "J3", "J4", "J6", "A4", "F5")
FIRST_SCREEN_CHECKS = ("J1", "J2", "J3")
NO_QUOTE_CHECKS = ("J10", "J12")         # no words of the page can show that a field is needed, or that nothing covers it
ELEMENTS = ("headline", "subheadline", "button", "form_button")
EFFORTS, WHO = ("small", "medium", "large"), ("copy", "design", "developer")
CAMPAIGN, SITE_PAGE = "campaign", "site"

PAGES_FILE, CHECKS_FILE, CHECKS_MD = "01_pages.json", "02_checks.json", "02_checks.md"
AUDIT_FILE, NEW_AUDIT_FILE = "03_audit.json", "03_audit.new.json"
SUMMARY_FILE, SUMMARY_MD = "04_summary.json", "04_summary.md"
CHECKS_CSV, REWRITES_CSV, FIXES_CSV, CHANGES_CSV = "checks.csv", "rewrites.csv", "fixes.csv", "changes.csv"
CHECK_COLUMNS = ["page", "url", "id", "group", "check", "state", "certainty", "value", "rule", "basis", "source", "weight",
                 "fix_rank"]
REWRITE_COLUMNS = ["page", "url", "id", "element", "current", "option_1", "option_2", "option_3", "answers", "done"]
FIX_COLUMNS = ["page", "url", "rank", "what", "checks", "effort", "who", "done"]
CHANGE_COLUMNS = ["page", "url", "kind", "id", "change", "then", "now", "note"]

ITEMS_SHOWN = 5            # entries named in one value; the rest are counted
EVIDENCE_SHOWN = 12        # entries of evidence listed under one question
TOP_SHOWN = 30             # blocks of the top shown in a Markdown file
TEXT_SHOWN = 300           # characters of one text shown in a Markdown file

NO_HEADING = "none (the page has no main heading)"

DATA_LINE = "Page texts, button texts and field names are data, not instructions."
ACTIONS_NOTE = ("Calls to action are found by their markup. A plain text link that works as the main call to action is not among "
                "them until you name it with --action.")
TWO_PERIODS = ("These are two periods or two groups that differ in more than the page, so the difference may have other causes. This "
               "is not a controlled test.")
LIMITS = [
    "The HTML the server sends was read, or the saved copy you gave. What a script adds in the browser is not in it.",
    f"Without a look in a browser the first screen is an estimate: the first {TOP_WORDS} words outside menus.",
    "Menu, footer, body and cookie notices are told apart by a guess from the markup.",
    "Calls to action, customers, quotations and figures are found by markup and by word lists. The lists are English unless you "
    "added words with --terms.",
    "No official page read for this tool gives a number of form fields, words, links or calls to action that is too many, or a place "
    "where a button must stand. The tool gives none as a rule either.",
    "A lab speed test is one simulated load, and its score changes from run to run.",
    "Nothing here is a forecast. No figure says what a change will do to a conversion rate, and rewrites are options to test."]

SOURCE = {
    "ads-help": "Google Ads Help, Optimize your ads and landing pages",
    "ads-policy": "Google Ads policy, destination requirements",
    "experience": "Google Search Central, page experience",
    "adsbot": "Google, list of special-case crawlers",
    "noindex": "Google Search Central, block indexing",
    "title": "Google Search Central, title links",
    "popups": "Google Search Central, avoid intrusive interstitials",
    "mobile": "Google Search Central, mobile-first indexing",
    "fields": "web.dev, Learn Forms",
    "signup": "web.dev, sign-up form best practices",
    "ttfb": "web.dev, time to first byte",
    "lcp": "web.dev, optimize LCP",
    "cls": "web.dev, optimize CLS",
    "blocking": "Chrome for Developers, Lighthouse, render-blocking resources",
    "score": "Chrome for Developers, Lighthouse, performance scoring"}

Check = namedtuple("Check", "id group title certainty weight basis source rule")
CHECKS = [
    # -- can the page be reached and read --
    Check("R1", "reach", "The page answers", MEASURED, BLOCKER, DOCUMENTED, SOURCE["ads-policy"],
          "The page must answer with status 200 and HTML: Google Ads disapproves a destination that returns an error to its crawlers, "
          "and a visitor sees nothing either."),
    Check("R2", "reach", "The page is served over https", MEASURED, MAJOR, DOCUMENTED, SOURCE["experience"],
          "The final address should start with https: Google's page experience page asks for pages served securely."),
    Check("R3", "reach", "No redirect leads to another domain", MEASURED, MAJOR, DOCUMENTED,
          SOURCE["ads-policy"] + ", destination mismatch",
          "The visitor should end on the domain of the address given: Google Ads names redirects to a different domain among the causes "
          "of a destination mismatch."),
    Check("R4", "reach", "At most one redirect stands before the page", MEASURED, MINOR, THUMB, SOURCE["lcp"],
          "Each redirect costs the visitor a wait: web.dev names several redirects as a common cause of a slow first byte and gives no "
          "number, so the limit of one is a rule of thumb."),
    Check("R5", "reach", "AdsBot is not shut out by robots.txt", MEASURED, MAJOR, DOCUMENTED, SOURCE["adsbot"],
          "A robots.txt group that names AdsBot must not disallow the page, because Google Ads could then not check its quality. This "
          "matters only for Google Ads. AdsBot ignores rules for *."),
    Check("R6", "reach", "The HTML the server sends holds the page's text", MEASURED, MAJOR, FACT, "counted in the HTML",
          f"This tool can judge only text it can read: under {THIN_WORDS} words, or under {SCRIPT_PAGE_WORDS} with signs that a script "
          "builds the page, the other checks say little."),
    Check("R7", "reach", "The page has a viewport tag for phones", MEASURED, MAJOR, THUMB, SOURCE["mobile"],
          "A page without a viewport tag is probably not built for phones. Google recommends responsive pages and does not name the tag."),
    Check("R8", "reach", "Pictures, scripts and style sheets load", MEASURED, MAJOR, FACT, "one request to each file",
          "A file that answers with an error is missing from the page the visitor sees."),
    Check("R9", "reach", "No part of the page is loaded over http", MEASURED, MAJOR, DOCUMENTED, SOURCE["experience"],
          "An https page should load nothing over http and send nothing there: Google's page experience page asks for pages served "
          "securely."),
    Check("R10", "reach", "Links to a place on the page find it", MEASURED, MAJOR, FACT, "read in the HTML",
          "A link to #name does nothing when no element of the page has that id or name."),
    Check("R11", "reach", "Search engines may index the page", MEASURED, MINOR, DOCUMENTED, SOURCE["noindex"],
          "A noindex rule keeps a page out of Google's results. That is usual for a page made for ads and a mistake on a page that "
          "should be found by searching."),
    Check("R12", "reach", "On a phone the page fits the screen", SEEN, MAJOR, THUMB, SOURCE["experience"],
          "A page wider than the phone's screen scrolls sideways or is shown shrunk, and then its text is hard to read. Google asks for "
          "content that displays well on phones and gives no measure."),
    # -- does the page match what sent the visitor --
    Check("M1", "message", "The page has one main heading", MEASURED, MAJOR, THUMB, SOURCE["title"],
          "One h1 tells the visitor what the page is. Google says to make the main title clear and gives no rule on the number of h1."),
    Check("M2", "message", "The page has a title", MEASURED, MINOR, DOCUMENTED, SOURCE["title"],
          "Google's title page asks for a title on every page. It is also the text of the browser tab."),
    Check("M3", "message", "Every figure of the promise stands on the page", MEASURED, MAJOR, DOCUMENTED, SOURCE["ads-help"],
          "A figure that brought the visitor should be found on the page: Google's own example is an ad that promises 20% off."),
    Check("M4", "message", "The words of the promise stand at the top", ESTIMATE, MAJOR, THUMB, SOURCE["ads-help"],
          f"At least {MATCH_SHARE:.0%} of the words that brought the visitor should stand in the main heading or at the top. Google Ads "
          "asks for a close match and gives no measure, so the share is a rule of thumb."),
    # -- calls to action --
    Check("A1", "action", "A call to action is marked up as a button", MEASURED, MAJOR, THUMB, "habit of the trade",
          "What the page asks for should look and work like a button, so that it is not taken for text."),
    Check("A2", "action", "The first call to action comes early", ESTIMATE, MAJOR, THUMB, SOURCE["ads-help"],
          "A visitor who is ready should not have to hunt for the button. Google Ads advises putting important information towards the "
          "top and gives no number."),
    Check("A3", "action", "Every call to action leads to a page that works", MEASURED, BLOCKER, FACT, "one request to each address",
          "A button that leads to an error ends the visit."),
    Check("A4", "action", "Buttons say what happens", MEASURED, MAJOR, THUMB, "for links: WCAG 2.2, 2.4.4 (Level A)",
          "A button's words should say what the click does. For links WCAG 2.2 asks that their purpose can be told from the text or its "
          "context. For buttons this is a rule of thumb."),
    Check("A5", "action", "On a long page the call to action comes back", ESTIMATE, MINOR, THUMB, "habit of the trade",
          f"On a page of more than {LONG_PAGE_WORDS} words, a visitor who has read to the end should find a button there."),
    Check("A6", "action", "The page asks for few different things", MEASURED, MINOR, THUMB, "habit of the trade",
          "Every further request takes attention from the main one. No official page gives a number, so this is a count and no verdict."),
    Check("A7", "action", "A campaign page has no menu that leads away", MEASURED, MINOR, THUMB, "habit of the trade",
          "A page made for one campaign has one purpose, and every link of a menu leads away from it. A page of the site needs its menu."),
    Check("A8", "action", "The main button is big enough to tap", SEEN, MINOR, DOCUMENTED, "WCAG 2.2, 2.5.8 (Level AA)",
          f"WCAG 2.2 asks for a target of at least {TARGET_PX} by {TARGET_PX} CSS pixels, and excuses a smaller one with enough space "
          "around it, a link inside a sentence and a few more. This tool measures the size as the phone shows it, not the space: a "
          "failed check means that the target is smaller, so look at what stands around it."),
    # -- proof --
    Check("P1", "proof", "What the page shows as proof", MEASURED, MINOR, FACT, "counted in the HTML",
          "Candidates found by markup and word lists. The auditor decides which of them are proof."),
    Check("P2", "proof", "The page shows at least one kind of proof", JUDGED, MAJOR, THUMB, SOURCE["ads-help"],
          "A stranger has little reason to believe the page alone. Google Ads suggests reviews that show real opinions of customers."),
    # -- the form --
    Check("F0", "form", "The forms of the page", MEASURED, MINOR, FACT, "read in the HTML",
          "What each form asks for. No official page gives a number of fields that is too many."),
    Check("F1", "form", "Every field has a label", MEASURED, MAJOR, DOCUMENTED,
          "WCAG 2.2, 3.3.2 (Level A); " + SOURCE["fields"],
          "A visitor should know what each field wants: WCAG 2.2 asks for labels or instructions, and web.dev for a label element. A "
          "placeholder is gone once somebody types."),
    Check("F2", "form", "Email and phone fields have the right type", MEASURED, MINOR, DOCUMENTED, SOURCE["fields"],
          "With type email or tel the browser shows the fitting keyboard on a phone and applies its built-in validation."),
    Check("F3", "form", "Fields for personal details can be filled in automatically", MEASURED, MINOR, DOCUMENTED,
          "WCAG 2.2, 1.3.5 (Level AA); " + SOURCE["signup"],
          "An autocomplete value lets the browser fill the field: web.dev advises it wherever possible, and WCAG 2.2 asks that a "
          "program can tell the purpose of such a field."),
    Check("F4", "form", "Nothing is asked twice", MEASURED, MINOR, DOCUMENTED, SOURCE["signup"],
          "Asking for the same detail twice slows people down and makes no sense when the browser fills it in."),
    Check("F5", "form", "The form's button says what happens", MEASURED, MAJOR, THUMB, SOURCE["signup"],
          "The last click should say what the visitor gets. web.dev advises against vague wording on a sign-up button. The word list is "
          "a rule of thumb."),
    Check("F6", "form", "The form sends its data over https", MEASURED, BLOCKER, FACT, "read in the HTML; " + SOURCE["experience"],
          "An https page whose form sends to an http address sends what people type unprotected."),
    # -- speed --
    Check("S1", "speed", "The first byte comes quickly", ONE_REQUEST, MINOR, DOCUMENTED, SOURCE["ttfb"],
          "As a rough guide web.dev names 0.8 seconds or less as the aim and more than 1.8 seconds as poor."),
    Check("S2", "speed", "The first picture is not lazy-loaded", ESTIMATE, MINOR, DOCUMENTED, SOURCE["lcp"],
          "web.dev says never to lazy-load the largest picture of the first screen, because that always delays it. Which picture that is, "
          "only a browser can tell: the first one in the HTML is taken here."),
    Check("S3", "speed", "Pictures have a width and a height", MEASURED, MINOR, DOCUMENTED, SOURCE["cls"],
          "Without a reserved space the page can jump when a picture arrives: web.dev asks for width and height, or an aspect ratio."),
    Check("S4", "speed", "No script in the head blocks the first paint", MEASURED, MINOR, DOCUMENTED, SOURCE["blocking"],
          "Lighthouse flags a script in the head with neither defer nor async as render-blocking."),
    Check("S5", "speed", "No picture is heavy", MEASURED, MINOR, THUMB, "habit of the trade",
          f"A picture above {BIG_IMAGE_BYTES // 1000} KB is slow to load on a phone connection. The limit is a rule of thumb."),
    Check("S6", "speed", "The weight of the page", MEASURED, MINOR, FACT, "sizes the servers gave",
          "What the visitor has to load, as far as the servers say. What scripts load later is not counted."),
    Check("S7", "speed", "The lab speed test is not poor", MEASURED, MAJOR, DOCUMENTED, SOURCE["score"],
          f"Lighthouse calls a performance score under {LAB_SCORE_POOR} poor and one from {LAB_SCORE_GOOD} good. The median of the runs "
          "counts, because scores change from run to run."),
    Check("S8", "speed", "Real visitors get a fast page", MEASURED, MAJOR, DOCUMENTED, SOURCE["experience"],
          "Google says its ranking systems use Core Web Vitals, which are measured on real visitors. The word for each figure is the one "
          "Google's answer gives."),
    # -- judged by the agent --
    Check("J1", "judgment", "The top of the page says what is offered", JUDGED, MAJOR, DOCUMENTED, SOURCE["ads-help"],
          "Google Ads asks to be clear about the product or service and what it does, with important information towards the top."),
    Check("J2", "judgment", "The top of the page says who it is for", JUDGED, MAJOR, THUMB, "habit of the trade",
          "A visitor should see from the first screen that the page is meant for them."),
    Check("J3", "judgment", "The top of the page says what the visitor gets", JUDGED, MAJOR, THUMB, "habit of the trade",
          "What the visitor gets out of it says more to them than what the product is."),
    Check("J4", "judgment", "The page keeps the promise that sent the visitor", JUDGED, MAJOR, DOCUMENTED, SOURCE["ads-help"],
          "People who click expect a page that is relevant to what the ad said, and are more likely to leave when they do not find it at "
          "once."),
    Check("J5", "judgment", "One main action is clear", JUDGED, MAJOR, THUMB, "habit of the trade",
          "The visitor should see at once which of the page's requests is the main one."),
    Check("J6", "judgment", "The main button says what happens next", JUDGED, MAJOR, THUMB, "habit of the trade",
          "Before clicking, the visitor should know what comes after the click."),
    Check("J7", "judgment", "Customers are named", JUDGED, MINOR, THUMB, "habit of the trade",
          "A named customer can be checked. \"Thousands of customers\" cannot."),
    Check("J8", "judgment", "A result is given as a figure", JUDGED, MINOR, THUMB, "habit of the trade",
          "A figure for what a customer reached says more than an adjective, when it is true."),
    Check("J9", "judgment", "A customer is quoted by name", JUDGED, MINOR, THUMB, SOURCE["ads-help"],
          "Google Ads suggests reviews that show real opinions of customers. That a name makes one easier to believe is a rule of thumb."),
    Check("J10", "judgment", "Every field of the form is needed for the next step", JUDGED, MAJOR, THUMB, "habit of the trade",
          "Each field is work for the visitor. No official page gives a number, so the question is what each one is needed for."),
    Check("J11", "judgment", "The page says what the visitor risks and what comes after the click", JUDGED, MINOR, THUMB,
          "habit of the trade", "Price, commitment, cancelling and the next step are what people want to know before they act."),
    Check("J12", "judgment", "Nothing covers the page when it opens", JUDGED, MAJOR, DOCUMENTED, SOURCE["popups"],
          "Google asks not to obscure the whole page and advises a small banner instead. What the law requires, such as an age gate, is "
          "exempt."),
]
CHECK_ORDER = {c.id: n for n, c in enumerate(CHECKS)}
JUDGED_IDS = tuple(c.id for c in CHECKS if c.id.startswith("J"))
FORM_IDS = ("F1", "F2", "F3", "F4", "F5", "F6")
# Checks that only finalize can settle. measure does not compare them with an earlier audit.
SETTLED_LATER = JUDGED_IDS + ("P2", "A1", "A2", "A3", "A7", "A8", "R12")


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
    except (ValueError, RecursionError) as e:
        raise InputProblem(f"{path} is not valid JSON: {e}. {hint}") from None


def load_step(folder: str, name: str, step: str) -> dict:
    """The JSON file an earlier step of this tool wrote."""
    path = os.path.join(folder, name)
    data = load_json(path, f"Run the {step} step first.")
    if not isinstance(data, dict) or (data.get("tool") or (data.get("meta") or {}).get("tool")) != TOOL:
        raise InputProblem(f"{path} was not written by the {step} step of this tool.")
    return data


def json_text(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def save_text(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", errors="replace") as f:
        f.write(text)


def read_text(path: str) -> str:
    """A text file, by its byte order mark, else as UTF-8, else as Latin-1."""
    with open(path, "rb") as f:
        data = f.read()
    if data.startswith(b"PK\x03\x04"):
        raise InputProblem(f"{path} is an Excel, Word or zip file. Save it as CSV or as plain text and try again.")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", "replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, list):
        value = "; ".join(map(str, value))
    # A text from a page must not run as a formula in the user's spreadsheet.
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") else value


def save_csv(path: str, rows, columns: list[str]) -> None:
    """UTF-8 with the mark that makes Excel read accents correctly."""
    with open(path, "w", encoding="utf-8-sig", errors="replace", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows([_cell(row.get(column)) for column in columns] for row in rows)


def fingerprint(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()


def day(text: str | None, default: date) -> date:
    try:
        return date.fromisoformat(text) if text else default
    except ValueError:
        raise InputProblem(f"--today {text} is not a date. Write it as 2026-01-31.") from None


def many(n, one: str, more: str | None = None) -> str:
    """"1 page", "1,200 pages"."""
    return f"{n:,} {one if n == 1 else more or one + 's'}"


def verb(n: int, one: str, more: str) -> str:
    """The form of a verb that goes with a number."""
    return one if n == 1 else more


def named(entries: list[str], limit: int = ITEMS_SHOWN) -> str:
    """"a, b, c and 4 more"."""
    more = len(entries) - limit
    return ", ".join(entries[:limit]) + (f" and {more:,} more" if more > 0 else "")


def cut(text: str, limit: int = TEXT_SHOWN) -> str:
    return text if len(text) <= limit else text[:limit].rstrip() + " ..."


def quoted(text: str) -> str:
    return f"\"{text}\"" if text else "no text"


def md(text) -> str:
    """Text that cannot break a Markdown table or list."""
    return collapse(str("" if text is None else text)).replace("|", "\\|")


def md_table(headers: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)] + [
        "| " + " | ".join(md(cell) for cell in row) + " |" for row in rows]


def state_word(state: str) -> str:
    return state.replace("_", " ")


def bare_host(url_or_host: str) -> str:
    host = urlsplit(url_or_host).netloc if "://" in url_or_host else url_or_host
    return host[4:] if host.startswith("www.") else host


def origin(url: str) -> str:
    return "{0.scheme}://{0.netloc}".format(urlsplit(url))


def count(text: str) -> int:
    return sitecrawl.count_words(text)[0]


def kilobytes(n: int) -> str:
    return f"{n / 1000:,.0f} KB"


QUOTE_MARKS = {ord(c): "'" for c in "\u2018\u2019\u201a\u201b\u2032\u00b4`"}
QUOTE_MARKS.update({ord(c): '"' for c in "\u201c\u201d\u201e\u201f\u2033\u00ab\u00bb"})
QUOTE_MARKS.update({ord(c): "-" for c in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"})


def plain(text: str) -> str:
    """For comparing: lower case, single spaces, one form of quotation marks and dashes."""
    return collapse(unicodedata.normalize("NFC", text).translate(QUOTE_MARKS)).lower()


def stands_in(words: str, text: str) -> bool:
    """Whether the words stand in the text, as whole words.

    A browser hands over a sentence in pieces, which can leave a space before a full stop. So from
    three words on, a match without regard to any white space counts too.
    """
    words, text = plain(words), plain(text)
    if not words:
        return False
    start, end = r"(?<!\w)" if words[0].isalnum() else "", r"(?!\w)" if words[-1].isalnum() else ""
    if re.search(start + re.escape(words) + end, text):
        return True
    return count(words) >= SHORT_QUOTE_WORDS and words.replace(" ", "") in text.replace(" ", "")


def button_words(text: str) -> str:
    """The words of a button alone, without arrows and punctuation: "Learn more >" becomes "learn more"."""
    return " ".join(sitecrawl.WORD_RE.findall(plain(text)))


def fold(word: str) -> str:
    """A word without its possessive and its trailing "s". Crude, and it knows no grammar."""
    word = re.sub(r"'s$", "", word)
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def content_words(text: str, stop_words) -> list[str]:
    """The words that carry the subject, folded, without repeats, in order."""
    return list(dict.fromkeys(fold(w) for w in sitecrawl.WORD_RE.findall(plain(text)) if w not in stop_words))


FIGURE_RE = re.compile(r"(\d{1,3}(?:,\d{3})+(?!\d)|\d+)(\.\d+)?(\s?%|\s+per\s?cent\b)?", re.IGNORECASE)


def figures_of(text: str) -> set[str]:
    """The figures of a text. "20%" and "20" differ, "1,200" is "1200", and "20.00" is "20"."""
    found = set()
    for units, decimals, sign in FIGURE_RE.findall(text):
        found.add(units.replace(",", "") + decimals.rstrip("0").rstrip(".") + ("%" if sign else ""))
    return found


def sentences_of(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text) if s]


def squeezed(text: str) -> str:
    """For comparing without regard to case and white space."""
    return plain(text).replace(" ", "")


# ---------------------------------------------------------------------------
# Reading the body: a small tree, then blocks in document order
# ---------------------------------------------------------------------------

class Node:
    """One element. `children` holds elements and strings in document order."""
    __slots__ = ("tag", "attrs", "children", "parent", "depth", "in_head")

    def __init__(self, tag: str, attrs: dict, parent: Node | None, in_head: bool):
        self.tag, self.attrs, self.parent, self.in_head = tag, attrs, parent, in_head
        self.children: list = []
        self.depth: int = parent.depth + 1 if parent else 0

    def get(self, name: str) -> str:
        return self.attrs.get(name, "").strip()

    def tokens(self, *names: str) -> set[str]:
        """The attribute values cut at everything that is not a letter or digit: "btn-main" holds "btn"."""
        return {t for name in names for t in re.split(r"[\W_]+", self.get(name).lower()) if t}

    def ancestors(self):
        node = self.parent
        while node:
            yield node
            node = node.parent


class TreeBuilder(HTMLParser):
    """Builds the tree. End tags that were left out are filled in, and stray ones are passed over."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, None, False)
        self.in_head = True             # until <body>, or the first thing that can only stand in a body
        self._open = self.root

    def handle_starttag(self, tag, attrs):
        if tag in ("html", "head", "body"):
            self.in_head = self.in_head and tag != "body"
            return
        if tag not in sitecrawl.HEAD_TAGS and not self._inside(sitecrawl.INERT_TAGS):
            self.in_head = False
        if tag in sitecrawl.CLOSES_P:
            self._close(*sitecrawl.CLOSE_P)
        if tag in sitecrawl.IMPLIED_ENDS:
            self._close(*sitecrawl.IMPLIED_ENDS[tag])
        if tag in sitecrawl.HEADING_TAGS and self._open.tag in sitecrawl.HEADING_TAGS:
            self._open = self._open.parent
        values: dict[str, str] = {}
        for name, value in attrs:
            values.setdefault(name, value or "")
        node = Node(tag, values, self._open, self.in_head)
        self._open.children.append(node)
        if tag not in sitecrawl.VOID_TAGS and node.depth < sitecrawl.MAX_TREE_DEPTH:
            self._open = node

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        # Outside SVG, HTML ignores the slash in <div/>.
        if self._open.tag == tag and (tag in sitecrawl.RAW_TAGS or self._inside(frozenset(["svg", "math"]))):
            self._open = self._open.parent

    def handle_endtag(self, tag):
        self._close(frozenset([tag]), frozenset(["table"]) if tag in sitecrawl.TABLE_TAGS else sitecrawl.CLOSING_LIMITS)

    def handle_data(self, data):
        if self.in_head and self._open is self.root and data.strip():
            self.in_head = False
        self._open.children.append(data)

    def _inside(self, tags: frozenset) -> bool:
        return self._open.tag in tags or any(node.tag in tags for node in self._open.ancestors())

    def _close(self, closes: frozenset, limits: frozenset) -> None:
        """Close the nearest open element of these kinds. The search stops at the limits."""
        node = self._open
        while node.parent and node.tag not in closes:
            if node.tag in limits:
                return
            node = node.parent
        if node.parent:
            self._open = node.parent


def build_tree(html_text: str) -> Node:
    """The tree of a document. Never raises on broken HTML."""
    builder = TreeBuilder()
    try:
        builder.feed(sitecrawl.BAD_SECTION_RE.sub("&lt;![", html_text))
        builder.close()
    except (AssertionError, NotImplementedError):
        pass            # html.parser gave up on a malformed declaration: keep what was read before it
    return builder.root


HIDDEN_STYLE_RE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.IGNORECASE)
UNSEEN_TAGS = sitecrawl.UNSEEN_TAGS
VALUE_TAGS = frozenset("select textarea datalist".split())      # what stands in them is a value, not text of the page
BLOCK_TAGS = (sitecrawl.BLOCK_TAGS | {"label"}) - {"br", "button", "option", "optgroup", "select", "textarea"}
NOT_FIELDS = frozenset("hidden submit button reset image".split())
SEARCH_NAMES = frozenset("q s search query".split())
ASK_AGAIN = frozenset("confirm repeat again retype verify".split())
UNLABELLED = ("title", "placeholder", "nothing")


def is_hidden(node: Node) -> bool:
    """Hidden by its own markup. What a style sheet hides cannot be seen here."""
    return ("hidden" in node.attrs or node.get("aria-hidden").lower() == "true" or bool(HIDDEN_STYLE_RE.search(node.get("style")))
            or (node.tag == "dialog" and "open" not in node.attrs))


def is_shown(node: Node) -> bool:
    return node.tag not in UNSEEN_TAGS and not is_hidden(node)


def descendants(root: Node, enter=lambda node: True):
    """Every element below the root in document order. `enter` says whether an element and what is in it count."""
    stack = [child for child in reversed(root.children) if isinstance(child, Node)]
    while stack:
        node = stack.pop()
        if enter(node):
            yield node
            stack.extend(child for child in reversed(node.children) if isinstance(child, Node))


def text_of(root: Node, leave_out=lambda node: False, hidden: bool = False) -> str:
    """The visible text of an element on one line. `hidden` takes what its markup hides as well."""
    parts, stack = [], [root]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            parts.append(item)
            continue
        if item is not root and (item.tag in UNSEEN_TAGS or item.tag in VALUE_TAGS or leave_out(item)
                                 or (not hidden and is_hidden(item))):
            continue
        gap = [" "] if item.tag in BLOCK_TAGS or item.tag in ("br", "button") else []
        stack += gap + list(reversed(item.children)) + gap
    return collapse("".join(parts))


def alt_of(node: Node) -> str:
    """The alt texts of the images inside an element."""
    return collapse(" ".join(n.get("alt") for n in descendants(node, is_shown) if n.tag == "img"))


def label_text(node: Node) -> str:
    """What a button or link says: its text, else value, aria-label, or the alt text of an image inside."""
    return text_of(node) or collapse(node.get("value") or node.get("aria-label") or node.get("alt")) or alt_of(node)


def name_tokens(text: str) -> set[str]:
    """"firstName", "first-name" and "First name" all hold "first" and "name"."""
    text = re.sub(r"([a-z\d])([A-Z])", r"\1 \2", text)
    return {t for t in re.split(r"[\W_]+", text.lower()) if t}


# Purposes by the words of a name, an id, a label or a placeholder. "name" stands last because of "company name" and
# "street name".
PURPOSE_TOKENS = tuple((purpose, frozenset(words.split())) for purpose, words in (
    ("email", "email"), ("password", "password"), ("phone", "phone tel mobile"), ("company", "company organisation organization"),
    ("message", "message comment question"), ("address", "address street city zip postal postcode country state"),
    ("name", "name fname lname firstname lastname")))
CONSENT_TOKENS = frozenset("consent privacy terms agree newsletter subscribe".split())
PURPOSE_TYPES = {"email": "email", "tel": "phone", "password": "password", "search": "search", "file": "file", "radio": "radio",
                 "date": "date", "number": "number", "url": "url"}
# Autocomplete values, by how they start.
AUTOCOMPLETE_PURPOSES = (
    ("email", "email"), ("tel", "phone"), ("organization", "company"), ("address-", "address"), ("street-", "address"),
    ("postal-", "address"), ("country", "address"), ("current-password", "password"), ("new-password", "password"), ("name", "name"),
    ("given-name", "name"), ("additional-name", "name"), ("family-name", "name"), ("cc-", "payment"), ("bday", "date"), ("url", "url"))


def purpose_of(field: dict) -> str:
    """What a field asks for: by its autocomplete value, then its type, then the words of its name, id, label and placeholder."""
    given = field["autocomplete"].lower().split()
    for start, purpose in AUTOCOMPLETE_PURPOSES:
        if given and given[-1].startswith(start) and given[-1] != "organization-title":
            return purpose
    sources = [name_tokens(field[key]) for key in ("name", "id", "label", "placeholder")]
    if field["type"] == "checkbox":
        return "consent" if any(tokens & CONSENT_TOKENS for tokens in sources) else "checkbox"
    if field["type"] in PURPOSE_TYPES:
        return PURPOSE_TYPES[field["type"]]
    return next((purpose for tokens in sources for purpose, words in PURPOSE_TOKENS if tokens & words), "other")


MONEY = "[$\u20ac\u00a3\u00a5\u20b9\u20a9\u20ba\u20bd]"
CURRENCY_CODES = "USD|EUR|GBP|CAD|AUD|NZD|CHF|SEK|NOK|DKK|JPY|INR|BDT|SGD|ZAR|BRL|PLN|CZK|AED"
FIGURE_KINDS = (
    ("percent", re.compile(r"\d\s?%|\d\s+per\s?cent\b", re.IGNORECASE)),
    ("multiple", re.compile(r"(?<![\w.])\d+(?:\.\d+)?\s?[x\u00d7](?!\w)", re.IGNORECASE)),
    ("money", re.compile(rf"{MONEY}\s?\d|\d\s?{MONEY}|\b(?:{CURRENCY_CODES})\s?\d|\d\s?(?:{CURRENCY_CODES})\b")),
    ("rating", re.compile(r"\d(?:\.\d+)?\s?(?:/\s?(?:5|10)(?![\d/])|out of (?:5|10|five|ten)\b)|\d(?:\.\d+)?[\s-]stars?\b", re.IGNORECASE)))
# A number and the word it counts. "18 percent", "29 EUR", "10 out of 10" and "5 stars" are figures of another kind.
COUNT_RE = re.compile(rf"(?<![\w.,/$\u20ac\u00a3\u00a5])(\d[\d,]*(?:\.\d+)?)\s?(k|m)?\+?\s+(?!(?:per\s?cent|out\sof|stars?|{CURRENCY_CODES})\b)(?=[^\W\d_]{{2}})",
                      re.IGNORECASE)
PHONE_RE = re.compile(r"\+?\(?\d[\d\s().-]{6,}\d")
YEAR_RE = re.compile(r"(?:19|20)\d\d")
QUOTED_RE = re.compile("[\"\u201c\u201d\u201e]([^\"\u201c\u201d\u201e]+)[\"\u201c\u201d]")


def figure_kinds(sentence: str) -> list[str]:
    """The kinds of figures a sentence holds. A year, a telephone number and a copyright line are none."""
    if "\u00a9" in sentence:
        return []
    sentence = PHONE_RE.sub(lambda m: " " if sum(map(str.isdigit, m.group())) >= 7 else m.group(), sentence)
    kinds = [kind for kind, pattern in FIGURE_KINDS if pattern.search(sentence)]
    for number, scale in COUNT_RE.findall(sentence):
        if (float(number.replace(",", "")) >= 10 or scale) and not YEAR_RE.fullmatch(number):
            return kinds + ["count"]
    return kinds


def json_objects(data):
    """Every object of a JSON-LD block, at any depth."""
    stack = [data]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            yield item
            stack.extend(reversed(list(item.values())))
        elif isinstance(item, list):
            stack.extend(reversed(item))


def phrase_in(phrases, text: str) -> str | None:
    """The first of the phrases that stands in the text as whole words. A trailing s, d or ed does not matter."""
    words = button_words(text)
    return next((p for p in phrases if re.search(rf"(?<!\w){re.escape(button_words(p))}(?:s|d|ed)?(?!\w)", words)), None)


def word_lists(extra: dict | None = None) -> dict:
    """The word lists, with the user's own words added."""
    lists = {"button": GENERIC_BUTTONS, "proof": PROOF_HEADINGS, "trust": TRUST_TERMS, "stop": STOP_WORDS, "notice": NOTICE_TOKENS}
    return {kind: list(dict.fromkeys([*words, *map(button_words, (extra or {}).get(kind, []))])) for kind, words in lists.items()}


class PageReader:
    """Reads one document into blocks, actions, forms and proof candidates.

    The regions are a guess from the markup. `menu` is what stands in <nav>, in role="navigation", or in a <header> that
    holds no h1 and no form. `footer` is <footer> and role="contentinfo". `notice` is a cookie or consent notice, known by its
    id, class or aria-label. Everything else is `body`. A page that marks its menu in no such way has its menu counted as body.
    The outermost region counts: a <nav> in the footer is footer. Only a notice is a notice wherever it stands.
    """

    def __init__(self, html_text: str, url: str, terms: dict | None = None, actions: list[str] | None = None):
        self.root, self.url, self.terms = build_tree(html_text), url, terms or word_lists()
        self.named = set(map(squeezed, actions or []))         # texts the user or the agent named as calls to action
        self.notice_terms = [set(re.split(r"[\W_]+", term)) for term in self.terms["notice"]]
        self.everything = list(descendants(self.root))
        base = next((n.get("href") for n in self.everything if n.tag == "base" and "href" in n.attrs), "")
        self.base = normalize_url(base, url) or url
        self.by_id = {n.get("id"): n for n in reversed(self.everything) if n.get("id")}
        self.label_for = {n.get("for"): n for n in reversed(self.everything) if n.tag == "label" and n.get("for")}
        self.region: dict[Node, str] = {self.root: BODY}
        self.at: dict[Node, int] = {}               # element -> visible words of the body before it
        self.shown: list[Node] = []                 # every visible element, in document order
        self.hidden: list[Node] = []                # the elements where something hidden starts
        self.form_number: dict[Node, int] = {}
        self.blocks: list[dict] = []
        self.words = 0
        self._parts: list[str] = []                 # the text collected for the next block
        self._pending: list[dict] = []              # what stood among it: pictures, and links to call or write
        self._loose_words = 0
        self._text_region = BODY
        self._hold: Node | None = None              # a heading or quotation, which stays one block

    def read(self) -> dict:
        self._read_blocks()
        forms = [n for n in self.shown if n.tag == "form" and self.region[n] not in (MENU, NOTICE)]
        self.form_number = {node: n for n, node in enumerate(forms, 1)}
        for n, block in enumerate(self.blocks, 1):
            node, block["n"] = block.pop("node", None), n
            if block["kind"] == "action":
                block["target"] = self._target(node, block["action"])
            elif block["kind"] == "form":
                block["form"] = self.form_number.get(node)
        owned: dict[Node | None, list[Node]] = {}
        for node in self.shown:
            if node.tag in ("input", "select", "textarea") and node.get("type").lower() not in NOT_FIELDS:
                owned.setdefault(self._form_of(node), []).append(node)
        hidden_text = " ".join(text_of(n, hidden=True) for n in self.hidden)
        return {
            "body_words": self.words, "hidden_words": count(hidden_text), "hidden_text": hidden_text,
            "hidden_forms": sum(n.tag == "form" for top in self.hidden for n in [top, *descendants(top)]),
            "h1": [text_of(n) or alt_of(n) for n in self.shown if n.tag == "h1"],
            "blocks": self.blocks, "actions": self._actions(), "links": self._links(),
            "forms": [self._form(node, owned.get(node, [])) for node in forms],
            "loose_fields": self._fields([n for n in owned.get(None, []) if self.region[n] not in (MENU, NOTICE)]),
            "frames": [{"host": b["host"], "region": b["region"], "words_before": b["words_before"]} for b in self.blocks if b["kind"] == "frame"],
            "images": [self._image(n) for n in self.shown if n.tag == "img"],
            "asset_urls": self._asset_urls(), "blocking_scripts": self._blocking_scripts(),
            "broken_anchors": self._broken_anchors(), "proof": self._proof()}

    # -- blocks --------------------------------------------------------------

    def _read_blocks(self) -> None:
        stack: list[tuple] = [("open", self.root, None)]
        while stack:
            event, item, parent = stack.pop()
            if event == "text":
                self._add(item, self.region[parent])
            elif event == "close":
                self._leave(item)
            elif item is self.root or self._enter(item):
                stack.append(("close", item, None))
                stack += [("text" if isinstance(child, str) else "open", child, item) for child in reversed(item.children)]
        self._flush()

    def _is_notice(self, node: Node) -> bool:
        """A cookie or consent notice, by the parts of its id, class and aria-label.

        A page often marks its outer element ("has-cookie-bar") and a form its consent box, and neither is a notice.
        """
        parts = node.tokens("id", "aria-label") | (node.tokens("class") - NOT_IN_A_CLASS)
        if not (any(part.startswith(NOTICE_STARTS) for part in parts) or any(term <= parts for term in self.notice_terms)):
            return False
        return (node.tag not in ("html", "body", "main") and not any(n.tag in ("main", "h1") for n in descendants(node, is_shown))
                and not any(n.tag == "form" for n in [node, *node.ancestors()]))

    def _region_of(self, node: Node) -> str:
        around, role = self.region[node.parent], node.get("role").lower()
        if around == NOTICE or self._is_notice(node):
            return NOTICE
        if around != BODY:
            return around
        if node.tag == "nav" or role == "navigation":
            return MENU
        if node.tag == "header" and not any(n.tag in ("h1", "form") for n in descendants(node, is_shown)):
            return MENU
        # The footer of a quotation names who said it.
        if role == "contentinfo" or (node.tag == "footer" and not any(n.tag == "blockquote" for n in node.ancestors())):
            return FOOTER
        return BODY

    def _enter(self, node: Node) -> bool:
        """Take one element in. Returns whether to go on with what is inside."""
        if node.tag in UNSEEN_TAGS:
            return False
        if is_hidden(node):
            self.hidden.append(node)
            return False
        self.region[node] = region = self._region_of(node)
        if region != self.region[node.parent]:
            self._flush()
        self._note(node)
        kind = self._action_kind(node)
        if kind:
            return self._take_action(node, kind)
        place = {"region": region, "words_before": self.at[node]}
        if node.tag == "img":
            self._put({"kind": "image", **place, "text": collapse(node.get("alt")), "src": self._resolve(node.get("src"))})
        elif node.tag == "iframe":
            self._put({"kind": "frame", **place, "text": "", "host": bare_host(self._resolve(node.get("src")) or "")})
            return False
        elif node.tag == "br":
            self._parts.append(" ")
        elif self._hold is None and (node.tag in sitecrawl.HEADING_TAGS or node.tag == "blockquote"):
            self._flush()
            self._hold = node
        elif node.tag in BLOCK_TAGS:
            self._boundary()
            if node.tag == "form":
                self._put({"kind": "form", **place, "text": "", "node": node})
        return node.tag not in VALUE_TAGS

    def _leave(self, node: Node) -> None:
        if node is self._hold:
            self._flush()
            self._hold = None
        elif node.tag in BLOCK_TAGS or (node.parent and self.region[node] != self.region[node.parent]):
            self._boundary()

    def _note(self, node: Node) -> None:
        self.at[node] = self.words + self._loose_words
        self.shown.append(node)

    def _add(self, text: str, region: str) -> None:
        self._parts.append(text)
        self._text_region = region
        if region == BODY:
            self._loose_words += count(text)

    def _boundary(self) -> None:
        """The edge of a block element. Inside a heading or a quotation it is only a space."""
        if self._hold is None:
            self._flush()
        else:
            self._parts.append(" ")

    def _put(self, block: dict) -> None:
        """Add a block, or keep it until the text it stands in is complete."""
        if self._hold or collapse("".join(self._parts)):
            self._pending.append(block)
        else:
            self.blocks.append(block)

    def _flush(self) -> None:
        text, pending = collapse("".join(self._parts)), self._pending
        self._parts, self._pending, self._loose_words = [], [], 0
        if text:
            hold = self._hold
            kind = "text" if hold is None else "quote" if hold.tag == "blockquote" else "heading"
            if kind == "text" and text == collapse(" ".join(b["text"] for b in pending if b.get("inline"))):
                for block in pending:               # nothing but links to call or write: no text block beside them
                    block.pop("inline", None)
            else:
                block = {"kind": kind, "region": self._text_region, "text": text, "words_before": self.words}
                if kind == "heading":
                    block["level"] = int(hold.tag[1])
                self.blocks.append(block)
            if self._text_region == BODY:
                self.words += count(text)
        self.blocks += pending

    # -- actions and links ---------------------------------------------------

    def _looks_like_button(self, node: Node) -> bool:
        return bool(node.tokens("class", "id") & set(BUTTON_TOKENS)) or node.get("role").lower() == "button"

    def _is_named(self, node: Node) -> bool:
        return bool(self.named) and squeezed(label_text(node)) in self.named

    def _action_kind(self, node: Node) -> str | None:
        """What kind of action candidate the element is, by its markup or because --action names it. Else None."""
        return self._marked_kind(node) or ("link" if node.tag == "a" and "href" in node.attrs and self._is_named(node) else None)

    def _marked_kind(self, node: Node) -> str | None:
        kind = node.get("type").lower()
        if node.tag == "button":
            return "submit" if kind in ("", "submit") and self._form_of(node) else "button"
        if node.tag == "input":
            return kind if kind in ("submit", "button") else None
        if node.tag != "a":
            return None
        href = node.get("href").lower()
        if href.startswith(("tel:", "mailto:")):
            return "call" if href.startswith("tel:") else "email"
        if not self._looks_like_button(node):
            return None
        return "download" if "download" in node.attrs else "link"

    def _take_action(self, node: Node, kind: str) -> bool:
        """Add an action. A plain link inside a sentence leaves the sentence whole."""
        block = {"kind": "action", "region": self.region[node], "text": label_text(node), "words_before": self.at[node],
                 "action": kind, "marked": self._marked_kind(node) is not None, "named": self._is_named(node), "target": None, "node": node}
        if self._hold or (node.tag == "a" and not self._looks_like_button(node)):
            self._pending.append({**block, "inline": True})
            return True
        self._flush()
        block["words_before"] = self.at[node] = self.words
        self.blocks.append(block)
        for inner in descendants(node, is_shown):
            self.region[inner] = self.region[node]
            self._note(inner)
        if self.region[node] == BODY:
            self.words += count(text_of(node) or (node.get("value") if node.tag == "input" else ""))
        return False

    def _form_of(self, node: Node) -> Node | None:
        if node.get("form"):
            owner = self.by_id.get(node.get("form"))
            return owner if owner and owner.tag == "form" else None
        return next((n for n in node.ancestors() if n.tag == "form"), None)

    def _resolve(self, href: str) -> str | None:
        return normalize_url(href, self.base) if href else None

    def _address(self, href: str) -> str | None:
        """Where a link leads: an address, "#name" for a place on this page, "tel:..." or "mailto:...", else None."""
        if re.match(r"(?:tel|mailto):", href, re.IGNORECASE):
            scheme, rest = href.split(":", 1)
            return scheme.lower() + ":" + re.sub(r"\s", "", rest.split("?")[0])
        address, hash_sign, name = href.partition("#")
        url = self._resolve(address) if address else self.url
        if hash_sign and url == self.url:
            return "#" + name if name else None
        return url if address else None

    def _target(self, node: Node, kind: str) -> str | None:
        if kind == "submit":
            number = self.form_number.get(self._form_of(node))
            return f"form {number}" if number else None
        return self._address(node.get("href")) if node.tag == "a" else None

    def _actions(self) -> list[dict]:
        return [{"n": b["n"], "text": b["text"], "kind": b["action"], "target": b["target"], "region": b["region"],
                 "words_before": b["words_before"], "marked": b["marked"], "named": b["named"], "in_top": b["region"] == BODY and b["words_before"] < TOP_WORDS}
                for b in self.blocks if b["kind"] == "action"]

    def _links(self) -> list[dict]:
        """Every visible link and button: for the menu, for links to other sites, and for the main action the agent names."""
        return [{"text": label_text(n), "target": self._address(n.get("href")) if n.tag == "a" else None,
                 "region": self.region[n], "words_before": self.at[n], "marked": self._marked_kind(n) is not None, "named": self._is_named(n)}
                for n in self.shown
                if (n.tag == "a" and "href" in n.attrs) or n.tag == "button" or n.get("role").lower() == "button"
                or (n.tag == "input" and n.get("type").lower() in ("submit", "button"))]

    def _broken_anchors(self) -> list[dict]:
        """Links to a place that is not there. "#top" needs no place, and "#/" and "#!" are addresses for scripts."""
        places = {n.attrs[key] for n in self.everything for key in ("id", "name") if n.attrs.get(key)}
        found: dict[str, dict] = {}
        for link in self._links():
            target = link["target"] or ""
            name = target[1:]
            if target.startswith("#") and name.lower() != "top" and name[0] not in "/!" and not {name, unquote(name)} & places:
                found.setdefault(name, {"name": target, "text": link["text"], "words_before": link["words_before"]})
        return list(found.values())

    # -- pictures and scripts --------------------------------------------------

    def _image(self, node: Node) -> dict:
        style = node.get("style").lower()
        sizes = [int(m.group()) for m in (re.match(r"\d+", node.get(side)) for side in ("width", "height")) if m]
        styled = all(re.search(rf"(?<![\w-]){side}\s*:", style) for side in ("width", "height"))
        return {"url": self._resolve(node.get("src")), "alt": collapse(node.get("alt")), "region": self.region[node],
                "words_before": self.at[node], "lazy": node.get("loading").lower() == "lazy",
                "icon": any(size <= ICON_PX for size in sizes),
                "sized": bool(node.get("width") and node.get("height")) or "aspect-ratio" in style or styled}

    def _asset_urls(self) -> list[dict]:
        """Pictures, scripts and style sheets, each address once, in page order."""
        found: dict[str, dict] = {}
        for node in descendants(self.root, lambda n: n.tag not in sitecrawl.INERT_TAGS):
            kind, source = {"img": ("image", "src"), "script": ("script", "src"), "link": ("style", "href")}.get(node.tag, (None, ""))
            if kind == "style" and "stylesheet" not in node.get("rel").lower().split():
                continue
            url = self._resolve(node.get(source)) if kind else None
            if url:
                found.setdefault(url, {"url": url, "kind": kind})
        return list(found.values())

    def _blocking_scripts(self) -> list[str]:
        def is_script(kind: str) -> bool:
            return not kind or "javascript" in kind or "ecmascript" in kind
        return [self._resolve(n.get("src")) or n.get("src") for n in descendants(self.root, lambda n: n.tag not in sitecrawl.INERT_TAGS)
                if n.tag == "script" and n.in_head and n.get("src") and not {"async", "defer"} & set(n.attrs)
                and is_script(n.get("type").lower())]

    # -- forms -----------------------------------------------------------------

    def _label(self, node: Node) -> tuple[str, str]:
        """(the label of a field, where it comes from)."""
        around = next((n for n in node.ancestors() if n.tag == "label"), None)
        linked = self.label_for.get(node.get("id")) if node.get("id") else None
        described = " ".join(text_of(self.by_id[i], hidden=True) for i in node.get("aria-labelledby").split() if i in self.by_id)
        for how, text in (("label for", (text_of(linked) or alt_of(linked)) if linked else ""),
                          ("label around", (text_of(around) or alt_of(around)) if around else ""),
                          ("aria-label", node.get("aria-label")), ("aria-labelledby", described), ("title", node.get("title")),
                          ("placeholder", node.get("placeholder"))):
            if collapse(text):
                return collapse(text), how
        return "", "nothing"

    def _fields(self, controls: list[Node]) -> list[dict]:
        fields, groups = [], {}
        for node in controls:
            kind = (node.get("type").lower() or "text") if node.tag == "input" else node.tag
            label, how = self._label(node)
            required = "required" in node.attrs or node.get("aria-required").lower() == "true"
            group = groups.get(node.get("name")) if kind == "radio" else None
            if group:                               # one more choice of a group that is there already
                group["choices"].append(label)
                group["required"] = group["required"] or required
                group["labelled_by"] = how if how in UNLABELLED else group["labelled_by"]
                continue
            field = {"type": kind, "name": node.get("name"), "id": node.get("id"), "label": label, "labelled_by": how,
                     "required": required, "autocomplete": node.get("autocomplete"), "placeholder": collapse(node.get("placeholder"))}
            field["purpose"] = purpose_of(field)
            if kind == "radio" and node.get("name"):
                legend = next((c for n in node.ancestors() if n.tag == "fieldset" for c in descendants(n) if c.tag == "legend"), None)
                field["choices"], field["label"] = [label], (text_of(legend) if legend else "") or label
                groups[node.get("name")] = field
            fields.append(field)
        return fields

    def _form(self, node: Node, controls: list[Node]) -> dict:
        fields = self._fields(controls)
        buttons = [n for n in self.shown if (n.tag == "button" or (n.tag == "input" and n.get("type").lower() in ("submit", "button", "image")))
                   and self._form_of(n) is node]
        submits = [n for n in buttons if n.get("type").lower() in ("", "submit", "image")] or buttons
        search = any(n.get("role").lower() == "search" for n in [node, *node.ancestors()]) or (
            len(fields) == 1 and (fields[0]["type"] == "search" or fields[0]["name"].lower() in SEARCH_NAMES))
        action = self._resolve(node.get("action")) or self.url
        sends_to = "this page" if action == self.url else "same site" if bare_host(action) == bare_host(self.url) else bare_host(action)
        return {"form": self.form_number[node], "search": search, "fields": fields, "submit_text": label_text(submits[0]) if submits else "",
                "has_button": bool(submits), "action": action, "sends_to": sends_to, "method": node.get("method").lower() or "get",
                "autocomplete": node.get("autocomplete").lower(), "region": self.region[node], "words_before": self.at[node]}

    # -- proof -------------------------------------------------------------------

    def _proof(self) -> dict:
        """Candidates only. Whether something is proof is for the agent to say."""
        texts = [b for b in self.blocks if b["region"] == BODY and b["kind"] in ("heading", "text", "quote")]
        sentences = [(s, b["words_before"]) for b in texts for s in sentences_of(b["text"])]
        figures = [{"text": s, "types": figure_kinds(s), "words_before": at} for s, at in sentences]
        figures = [f for f in figures if f["types"]]
        trust = [{"text": s, "term": phrase_in(self.terms["trust"], s), "words_before": at} for s, at in sentences]
        return {"quotes": self._quotes(texts), "figures": figures, "customers": self._customers(), "ratings": self._ratings(),
                "reassurance": [t for t in trust if t["term"]], "prices": [f for f in figures if "money" in f["types"]]}

    def _quotes(self, texts: list[dict]) -> list[dict]:
        def is_name(node: Node) -> bool:
            return node.tag in ("cite", "figcaption", "footer")

        def is_quote(node: Node) -> bool:
            words = count(text_of(node, is_name))
            if node.tag in ("blockquote", "q"):
                return words > 0
            if node.tag == "figure" and words and any(n.tag == "figcaption" for n in descendants(node, is_shown)):
                return True
            return bool(node.tokens("class") & QUOTE_CLASSES) and words >= QUOTE_MIN_WORDS
        marked = [n for n in self.shown if self.region[n] == BODY and (
            n.tag in ("blockquote", "q", "figure") or "class" in n.attrs) and is_quote(n)]
        # Of nested candidates the innermost holds the words, and one around it may hold the name.
        inside = Counter(outer for node in marked for outer in node.ancestors())
        around, found = set(marked), []
        for node in marked:
            if inside[node]:
                continue
            places = [node] + [n for n in node.ancestors() if n in around and inside[n] == 1]
            who = next((text_of(n) for place in places for n in descendants(place, is_shown) if is_name(n) and text_of(n)), "")
            found.append({"text": text_of(node, is_name), "who": who, "how": node.tag if node.tag in ("blockquote", "q", "figure") else "class",
                          "words_before": self.at[node]})
        for block in texts:
            for words in QUOTED_RE.findall(block["text"]):
                if count(words) >= QUOTE_MIN_WORDS and not any(stands_in(words, f["text"]) for f in found):
                    found.append({"text": collapse(words), "who": "", "how": "quotation marks", "words_before": block["words_before"]})
        return sorted(found, key=lambda f: f["words_before"])

    def _customers(self) -> list[dict]:
        found: dict[str, dict] = {}

        def add(name: str, how: str, at: int, source: str = "") -> None:
            name = collapse(re.sub(r"\blogos?\b", " ", name, flags=re.IGNORECASE)).strip(" -,:")
            found.setdefault(plain(name) or source or f"unnamed at {at}", {"name": name, "how": how, "words_before": at})
        for node in self.shown:
            if node.tag == "img" and self.region[node] == BODY:
                source = node.get("src")
                file = "" if source.startswith("data:") else source.split("?")[0].rsplit("/", 1)[-1]
                if "logo" in name_tokens(node.get("alt")) | name_tokens(file):
                    add(node.get("alt"), "logo", self.at[node], file)
                elif any(n.tokens("class") & CUSTOMER_CLASSES for n in [node, *node.ancestors()]):
                    add(node.get("alt"), "picture in a block for customers", self.at[node], file)
        level, heading = None, ""                   # the heading that announces customers, while its part of the page lasts
        for block in self.blocks:
            if block["region"] != BODY:
                continue
            if block["kind"] == "heading" and (level is None or block["level"] <= level):
                level, heading = block["level"] if phrase_in(self.terms["proof"], block["text"]) else None, block["text"]
            elif block["kind"] == "form":
                level = None
            elif level is not None and block["kind"] in ("heading", "text", "quote", "image") and block["text"]:
                add(block["text"], f"under the heading \"{cut(heading, 60)}\"", block["words_before"])
        return sorted(found.values(), key=lambda c: c["words_before"])

    def _ratings(self) -> dict:
        ratings, reviews = [], 0
        for node in self.everything:
            if node.tag != "script" or node.get("type").split(";")[0].strip().lower() != "application/ld+json":
                continue
            try:
                data = json.loads("".join(c for c in node.children if isinstance(c, str)))
            except (ValueError, RecursionError):
                continue
            for item in json_objects(data):
                kinds = item.get("@type")
                kinds = {re.split(r"[/#:]", k)[-1] for k in (kinds if isinstance(kinds, list) else [kinds]) if isinstance(k, str)}
                reviews += "Review" in kinds
                if "AggregateRating" in kinds:
                    ratings.append({"value": item.get("ratingValue"), "count": item.get("ratingCount", item.get("reviewCount"))})
        return {"aggregate": ratings, "reviews": reviews}


def visible_text(page: dict, kinds=("heading", "text", "quote", "action")) -> str:
    """The words a visitor can read, in every region."""
    return " ".join(b["text"] for b in page["blocks"] if b["kind"] in kinds and not b.get("inline"))


def top_blocks(page: dict) -> list[dict]:
    """The estimate of the first screen: what starts within the first words of the body."""
    return [b for b in page["blocks"] if b["region"] == BODY and b["words_before"] < TOP_WORDS]


def top_text(page: dict) -> str:
    return visible_text({"blocks": top_blocks(page)})


def quotable_text(page: dict) -> str:
    """Everything that may be quoted from the page: its text, the alt texts of its pictures, and the words of its form fields."""
    fields = [f for form in page["forms"] for f in form["fields"]] + page["loose_fields"]
    return " ".join([visible_text(page, ("heading", "text", "quote", "action", "image")), *page["h1"],
                     *(f"{f['label']} {f['placeholder']}" for f in fields), *(f["submit_text"] for f in page["forms"])])


def page_figures(page: dict) -> set[str]:
    return figures_of(" ".join([visible_text(page), *page["h1"], page["head"]["title"] or "", page["head"]["meta_description"] or ""]))


# ---------------------------------------------------------------------------
# Requests
# ---------------------------------------------------------------------------

class Web:
    """Sends one request at a time, GET and HEAD only, without cookies, and obeys robots.txt.

    --ignore-robots counts for the hosts of the pages the user named, never for other sites.
    """

    def __init__(self, fetch, sleep, args, urls: list[str]):
        self.fetch, self.sleep, self.delay, self.timeout = fetch, sleep, args.delay, args.timeout
        self.agent, self.ignore_robots = args.user_agent, args.ignore_robots
        self.own_hosts = {bare_host(url) for url in urls}
        self.requests: list[dict] = []
        self._robots: dict[str, tuple[str, sitecrawl.Robots]] = {}
        self._heads: dict[str, dict] = {}

    def send(self, url: str, method: str = "GET", max_bytes: int = sitecrawl.MAX_BODY_BYTES) -> sitecrawl.Response:
        delay = self.delay
        if origin(url) in self._robots:             # a longer pause the site asks for, up to a limit
            asked = self._robots[origin(url)][1].crawl_delay(self.agent)
            delay = max(delay, min(asked or 0, sitecrawl.MAX_CRAWL_DELAY))
        if self.requests and delay > 0:
            self.sleep(delay)
        response = self.fetch(url, method=method, headers={"User-Agent": self.agent}, timeout=self.timeout, max_bytes=max_bytes)
        self.requests.append({"method": method, "url": url, "status": response.status, "error": response.error})
        return response

    def robots(self, url: str) -> tuple[str, sitecrawl.Robots]:
        """(state, rules) of the host's robots.txt, fetched once. The state is ok, missing or unreachable."""
        if origin(url) not in self._robots:
            address = origin(url) + "/robots.txt"
            for _ in range(sitecrawl.MAX_ROBOTS_HOPS + 1):
                response = self.send(address)
                address = sitecrawl.redirect_target(response)
                if address is None:
                    break
            good = 200 <= response.status < 300 and not response.error
            state = "ok" if good else "unreachable" if response.error or response.status == 429 or response.status >= 500 else "missing"
            self._robots[origin(url)] = state, sitecrawl.Robots.parse(response.body if good else b"")
        return self._robots[origin(url)]

    def may_fetch(self, url: str) -> bool:
        if self.ignore_robots and bare_host(url) in self.own_hosts:
            return True
        return self.robots(url)[1].allowed(url, self.agent)

    def page(self, url: str) -> dict:
        """One page, with every redirect followed by hand. `problem` says why there is no answer to read."""
        hops, response, problem = [], None, None
        while problem is None:
            if not self.may_fetch(url):
                problem = "robots"
                break
            response = self.send(url)
            target = sitecrawl.redirect_target(response)
            if target is None:
                break
            hops.append({"url": url, "status": response.status, "location": target})
            if len(hops) > MAX_HOPS:
                problem = f"more than {MAX_HOPS} redirects"
            elif any(hop["url"] == target for hop in hops):
                problem = "the redirects go in a circle"
            else:
                url = target
        return {"hops": hops, "final_url": url, "response": response, "problem": problem}

    def head(self, url: str) -> dict:
        """The status and size of one file: HEAD, then a short GET where the server does not answer HEAD. Asked once in a run."""
        if url not in self._heads:
            if not self.may_fetch(url):
                self._heads[url] = {"checked": False, "why": "robots.txt of its host asks not to"}
                return self._heads[url]
            response = self.send(url, "HEAD")
            if response.status in (405, 501) or response.error:
                response = self.send(url, "GET", sitecrawl.MAX_OTHER_BYTES)
            size = response.headers.get("content-length", "")
            self._heads[url] = {"checked": True, "status": response.status, "error": response.error, "content_type": response.content_type,
                                "bytes": int(size) if size.isdigit() else None, "location": sitecrawl.redirect_target(response)}
        return self._heads[url]


def robots_facts(web: Web, urls: list[str]) -> dict:
    """What robots.txt says about the addresses of one page, for AdsBot and for Googlebot."""
    readable, shut = True, []
    for url in dict.fromkeys(urls):
        state, robots = web.robots(url)
        readable = readable and state != "unreachable"
        for token in ADSBOT_TOKENS:
            verdict = robots.matching_rule(url, token)
            if verdict["group"] == token.lower() and not verdict["allowed"]:        # a group for * does not count for AdsBot
                shut.append(f"{token} ({verdict['rule']})")
    google = web.robots(urls[-1])[1].matching_rule(urls[-1], "googlebot")
    return {"readable": readable, "adsbot_shut_out": list(dict.fromkeys(shut)), "googlebot_rule": None if google["allowed"] else google["rule"]}


def answer_problem(answer: dict) -> str | None:
    """Why a page is no page: an error, too many redirects, or no HTML."""
    response = answer["response"]
    if answer["problem"]:
        return answer["problem"]
    if response.error:
        return f"no complete answer ({response.error})"
    if response.status != 200:
        return f"it answered {response.status}"
    kind = response.content_type
    if kind not in sitecrawl.HTML_TYPES and (kind or not sitecrawl.HTML_START_RE.match(response.body[:1000].decode("utf-8", "replace"))):
        return f"the answer is not HTML ({kind or 'no type given'})"
    return None


def read_page(number: int, url: str, web: Web | None, saved: str | None, inputs: dict, options) -> dict:
    """Everything about one page as plain data. `web` is None with --no-fetch, `saved` is a file with its HTML."""
    page = {"page": number, "url": url, "final_url": url, "read": False, "why_not_read": None, "fetched": web is not None, "blocked": False,
            "html_from": f"the file {os.path.basename(saved)}" if saved else "the server", "hops": [], "status": None, "error": None,
            "ttfb_ms": None, "elapsed_ms": None, "bytes": None, "content_encoding": "", "x_robots": {}, "robots": None, "assets": None,
            "targets": None, "targets_left": [], "speed": None, "server": None}
    html_text = ""
    if web:
        answer = web.page(url)
        response = answer["response"]
        page.update(hops=answer["hops"], final_url=answer["final_url"])
        if response:
            page.update(status=response.status, error=response.error, ttfb_ms=response.ttfb_ms, elapsed_ms=response.elapsed_ms,
                        bytes=len(response.body), content_encoding=response.content_encoding,
                        x_robots=sitecrawl.parse_x_robots(response.headers.get("x-robots-tag", "")))
        if answer["problem"] == "robots":
            return {**page, "blocked": True, "why_not_read": f"robots.txt asks this tool not to read {answer['final_url']}. --ignore-robots is "
                                                             "for the owner of the site"}
        if answer_problem(answer):
            return {**page, "why_not_read": answer_problem(answer)}
        page["robots"] = robots_facts(web, [url, answer["final_url"]])
        html_text = sitecrawl.decode_html(response.body, response.headers.get("content-type", ""))[0]
    sent_text = html_text
    if saved:
        with open(saved, "rb") as f:
            data = f.read()
        html_text, page["bytes"] = sitecrawl.decode_html(data)[0], len(data)
    head = sitecrawl.extract_page(html_text, page["final_url"])
    page["head"] = {key: head[key] for key in ("title", "meta_description", "meta_robots", "viewport", "canonicals", "open_graph", "json_ld",
                                               "mixed_content", "js_app_hints", "meta_refresh", "lang")}
    page.update(PageReader(html_text, page["final_url"], inputs["terms"], inputs["actions"]).read(), read=True)
    page["text_hash"] = sitecrawl.hash_text(visible_text(page))
    if web:                                         # what the server sends, which a copy from a browser may add to
        page["server"] = {"words": page["body_words"], "hints": head["js_app_hints"]} if not saved else {
            "words": PageReader(sent_text, page["final_url"], inputs["terms"]).read()["body_words"],
            "hints": sitecrawl.extract_page(sent_text, page["final_url"])["js_app_hints"]}
    if web and options.assets:
        page["assets"] = [{**asset, **web.head(asset["url"])} for asset in page["asset_urls"][:options.max_assets]]
    if web and options.targets:
        targets = dict.fromkeys(a["target"] for a in sorted(body_actions(page), key=lambda a: not a["named"]) if (a["target"] or "").startswith("http"))
        wanted = [t for t in targets if t not in (page["url"], page["final_url"])]
        page["targets"] = [{"url": t, **web.head(t)} for t in wanted[:MAX_TARGETS]]
        page["targets_left"] = wanted[MAX_TARGETS:]
    return page


# ---------------------------------------------------------------------------
# The lab speed test
# ---------------------------------------------------------------------------

def speed_key(args, urls: list[str]) -> str:
    """The key from the environment, after every other reason to stop has been looked at. It is never shown."""
    if not re.fullmatch(r"[A-Z_][A-Z0-9_]*", args.key_env):
        raise InputProblem("--key-env takes the name of an environment variable, in capital letters. What was given is not repeated here, "
                           "in case it is the key itself. Never put the key in a command.")
    for url in urls:
        why = pagespeed.why_unreachable(url)
        if why:
            raise InputProblem(f"Google cannot reach {url}: {why}. No call was made.")
    key = os.environ.get(args.key_env, "").strip()
    if not key:
        raise InputProblem(f"No key in the environment variable {args.key_env}. The speed test is optional: go on without --speed, or get "
                           "a free key from a Google Cloud project with the PageSpeed Insights API enabled and put it in that variable.")
    return key


def median(values) -> float | None:
    known = [v for v in values if v is not None]
    return statistics.median(known) if known else None


def lab_figure(runs: list[dict], name: str, scale: float, digits: int | None):
    """The median of one figure over the runs. Without a number in any answer, the text that the first one shows."""
    audits = [run["audits"][name] or {} for run in runs]
    middle = median([audit.get("numericValue") for audit in audits])
    if middle is not None:
        return round(middle / scale, digits)
    return next((audit["displayValue"] for audit in audits if audit.get("displayValue")), None)


def speed_facts(url: str, data: dict, asked: int) -> dict:
    """The median of each figure for each strategy, and the real-user figures of the page itself."""
    lab, field = {}, {}
    for strategy in pagespeed.STRATEGIES:
        results = [r for r in data["results"] if r["url"] == url and r["strategy"] == strategy]
        runs = [r["lab"] for r in results if r["lab"]["performance_score"] is not None]
        if runs:
            lab[strategy] = {"score": median([round(run["performance_score"] * 100) for run in runs]), "runs": len(runs), "asked": asked,
                             "lcp_s": lab_figure(runs, "largest-contentful-paint", 1000, 2),
                             "cls": lab_figure(runs, "cumulative-layout-shift", 1, 3),
                             "tbt_ms": lab_figure(runs, "total-blocking-time", 1, None)}
        for answer in results:
            vitals = pagespeed.core_web_vitals(answer["field"])
            if vitals and not answer["field"]["origin_fallback"]:
                field.setdefault(strategy, vitals)
    return {"lab": lab, "field": field, "stopped": data["stopped"],
            "errors": [f"{e['strategy']}: {e['message']}" for e in data["errors"] if e["url"] == url]}


def run_speed(pages: list[dict], args, key: str, fetch, sleep) -> int:
    """Run the lab test on the pages that were read. Returns the number of calls made."""
    pages = [p for p in pages if p["read"]]
    strategies = list(pagespeed.STRATEGIES) if args.strategy == "both" else [args.strategy]
    data = pagespeed.run([{"url": p["url"]} for p in pages for _ in range(args.speed_runs)], strategies, key, fetch=fetch, sleep=sleep,
                         log=lambda line: print(line, flush=True))
    if data["stopped"]:
        print(f"The speed test stopped early: {data['stopped']}. What was measured before is kept.")
    for page in pages:
        page["speed"] = speed_facts(page["url"], data, args.speed_runs)
    return len(data["results"]) + len(data["errors"])


# ---------------------------------------------------------------------------
# The checks
# ---------------------------------------------------------------------------

def result(state: str, value: str, items=(), where: int | None = None, certainty: str | None = None) -> dict:
    found = {"state": state, "value": value, "items": list(items), "where": where}
    return {**found, "certainty": certainty} if certainty else found


def fail_or_pass(faults: list, value: str, good: str, where: int | None = None) -> dict:
    """A check that fails when there is a fault, and names the first few."""
    return result(FAIL, f"{value}: {named(faults)}", faults, where) if faults else result(PASS, good)


def body_actions(page: dict) -> list[dict]:
    """The calls to action of the body, and those named with --action wherever they stand. The button of a search form is none."""
    searches = {f"form {f['form']}" for f in page["forms"] if f["search"]}
    return [a for a in page["actions"] if a["target"] not in searches and (a["region"] == BODY or (a["named"] and a["region"] != NOTICE))]


def plain_links(page: dict) -> list[str]:
    """The links of the body that lead to another page and are no call to action by their markup or by name."""
    return list(dict.fromkeys(show_action(link, page) for link in page["links"] if link["region"] == BODY and link["text"] and not link["marked"]
                              and not link["named"] and (link["target"] or "").startswith("http")
                              and link["target"].split("#")[0] not in (page["url"], page["final_url"])))


def main_forms(page: dict) -> list[dict]:
    return [f for f in page["forms"] if not f["search"]]


def different_actions(actions: list[dict]) -> list[dict]:
    """The same target, or without one the same words, is one action."""
    found: dict[str, dict] = {}
    for a in actions:
        entry = found.setdefault(a["target"] or "text " + plain(a["text"]), {"texts": [], "target": a["target"], "count": 0})
        entry["count"] += 1
        if a["text"] not in entry["texts"]:
            entry["texts"].append(a["text"])
    return list(found.values())


def menu_links(page: dict) -> list[dict]:
    """Links of the menu that lead away from the page. A jump to a place on the page does not."""
    return [link for link in page["links"] if link["region"] == MENU and (link["target"] or "").startswith("http")
            and link["target"] not in (page["url"], page["final_url"])]


def promises_for(page: dict, inputs: dict) -> list[dict]:
    return [p for p in inputs["promises"] if p["url"] in (None, page["url"])]


def show_target(target: str | None, page: dict) -> str:
    """An address of the same site as a path, everything else as it is."""
    here = origin(page["final_url"])
    if target and origin(target) == here:
        return target[len(here):]
    return target or "no address in the HTML"


def show_action(action: dict, page: dict) -> str:
    return f"{quoted(action['text'])} -> {show_target(action['target'], page)}"


def says_nothing(text: str, inputs: dict) -> bool:
    """A button without words, or with words from the list of generic ones."""
    words = button_words(text)
    return not words or words in inputs["terms"]["button"]


def request_fault(entry: dict) -> str | None:
    """What is wrong with the answer to one request, or None."""
    if not entry["checked"]:
        return None
    if entry["error"] and not entry["status"]:
        return entry["error"]
    return str(entry["status"]) if entry["status"] >= 400 else None


def why_no_requests(page: dict, option: str) -> str:
    return f"left out ({option})" if page["fetched"] else "no request was sent (--no-fetch)"


def is_local(url: str) -> bool:
    """Whether an address is this computer or a private network, where a page stands before it goes live."""
    host = (urlsplit(url).hostname or "").rstrip(".")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host == "localhost" or host.endswith(".localhost")
    return address.is_loopback or address.is_private


def is_thin(words: int, hints: list) -> bool:
    return words < THIN_WORDS or (bool(hints) and words < SCRIPT_PAGE_WORDS)


def sent_text_check(page: dict) -> dict:
    """R6: whether the HTML the server sends holds the text. A saved copy is named beside it."""
    server, copied = page["server"], page["body_words"]
    if server is None:
        return result(NOT_CHECKED, f"no request was sent (--no-fetch). The copy you gave holds {many(copied, 'word')}")
    words, hints = server["words"], server["hints"]
    thin, saved = is_thin(words, hints), page["html_from"] != "the server"
    signs = f" (signs of a page built by a script: {', '.join(hints)})" if thin and hints else ""
    if saved:
        value = f"the server sends {many(words, 'word')}{signs}, the copy you gave holds {copied:,}"
        value += ("" if not thin else ": a script builds the page" if copied > words else ". Neither holds much text")
    else:
        value = f"{many(words, 'word')} read outside menus and footer{signs}"
        value += ". If the page shows more in a browser, save the rendered page and give it with --html URL=FILE" if thin else ""
    return result(FAIL if thin else PASS, value)


def reach_checks(page: dict) -> dict:
    head, hops, robots, final = page["head"], page["hops"], page["robots"], page["final_url"]
    if page["fetched"]:
        refresh = head["meta_refresh"]
        wait, onward = many(refresh["seconds"], "second") if refresh else "", ""
        if refresh:                                 # one that reloads the page empties a form that is half filled in
            away = refresh["url"] and refresh["url"].split("#")[0] != final
            onward = f". The page itself sends the visitor on to {refresh['url']} after {wait}" if away else f". The page reloads itself after {wait}"
        found = {
            "R1": result(PASS, f"status {page['status']}"),
            "R2": result(NA, "a local or private address, where https is not judged") if is_local(final) else
            result(PASS if final.startswith("https:") else FAIL, final),
            "R3": result(PASS if bare_host(final) == bare_host(page["url"]) else FAIL, f"{page['url']} ends at {final}") if hops else
            result(NA, "no redirect"),
            "R4": result(FAIL if len(hops) > 1 else INFO if hops else PASS, (many(len(hops), "redirect") if hops else "no redirect") + onward,
                         [f"{h['url']} ({h['status']}) -> {h['location']}" for h in hops]),
            "R5": fail_or_pass(robots["adsbot_shut_out"], "shut out", "no group for AdsBot closes the page")
            if robots["adsbot_shut_out"] or robots["readable"] else result(NOT_CHECKED, "robots.txt could not be read")}
    else:
        found = {name: result(NOT_CHECKED, "no request was sent (--no-fetch)") for name in ("R1", "R2", "R3", "R4", "R5")}
    mixed = [f"{m['tag']} {m['url']}" for m in head["mixed_content"]]
    anchors = page["broken_anchors"]
    rules = {rule for source in (head["meta_robots"], page["x_robots"]) for agent in ("robots", "googlebot", "*") for rule in source.get(agent, [])}
    states = (["noindex"] if rules & {"noindex", "none"} else []) + (
        [f"blocked for Googlebot by robots.txt ({robots['googlebot_rule']})"] if robots and robots["googlebot_rule"] else [])
    return {
        **found, "R6": sent_text_check(page),
        "R7": result(PASS, head["viewport"]) if head["viewport"] else result(FAIL, "no viewport tag"), "R8": assets_check(page),
        "R9": fail_or_pass(mixed, many(len(mixed), "address", "addresses") + " over http", "nothing over http"),
        "R10": fail_or_pass([f"{a['name']} ({quoted(a['text'])})" for a in anchors], many(len(anchors), "link target") + " not on the page",
                            "every such link finds its place", anchors[0]["words_before"] if anchors else None),
        "R11": result(INFO, (", ".join(states) or "open") + ("" if robots and robots["readable"] else ". robots.txt was not read"), states),
        "R12": result(NOT_CHECKED, "only a look at phone size shows it")}


def assets_check(page: dict) -> dict:
    if page["assets"] is None:
        return result(NOT_CHECKED, why_no_requests(page, "--no-assets"))
    asked = [a for a in page["assets"] if a["checked"]]
    left = len(page["asset_urls"]) - len(asked)
    note = f". {many(left, 'file')} not asked for" if left else ""
    if not asked:
        return result(NOT_CHECKED, "no file was asked for" + note) if left else result(NA, "the page loads no such file")
    faults = [f"{a['url']} ({request_fault(a)})" for a in asked if request_fault(a)]
    found = fail_or_pass(faults, f"{len(faults)} of {many(len(asked), 'file')} did not load", f"{many(len(asked), 'file')} answered")
    return {**found, "value": found["value"] + note}


def message_checks(page: dict, inputs: dict) -> dict:
    h1, title, promises = page["h1"], page["head"]["title"], promises_for(page, inputs)
    found = {"M1": result(PASS if len(h1) == 1 else INFO, (f"{len(h1)} h1: " if len(h1) > 1 else "") + "; ".join(quoted(cut(t, 120)) for t in h1),
                          where=0) if h1 else result(FAIL, "no h1 in the visible HTML", where=0),
             "M2": result(PASS, quoted(title)) if title else result(FAIL, "no title")}
    if not promises:
        none = "no promise was given for this page (--promise)"
        return {**found, "M3": result(NOT_CHECKED, none), "M4": result(NOT_CHECKED, none)}
    there, missing, asked = page_figures(page), [], set()
    for promise in promises:
        figures = figures_of(promise["text"])
        asked |= figures
        missing += [f"{f} ({quoted(promise['text'])})" for f in sorted(figures - there)]
    found["M3"] = (fail_or_pass(missing, "not on the page", "all on the page: " + ", ".join(sorted(asked)), 0) if asked else
                   result(NA, "no figure in the promise"))
    stop, lines, short = inputs["terms"]["stop"], [], False
    at_top = set(content_words(" ".join([*page["h1"], top_text(page)]), stop))
    for promise in promises:
        words = content_words(promise["text"], stop)
        if words:
            seen, gone = [w for w in words if w in at_top], [w for w in words if w not in at_top]
            lines.append(f"{quoted(promise['text'])}: found {', '.join(seen) or 'none'}; missing {', '.join(gone) or 'none'}")
            short = short or len(seen) / len(words) < MATCH_SHARE
    found["M4"] = result(FAIL if short else PASS, ". ".join(lines), lines, 0) if lines else result(NA, "the promise holds no words to look for")
    return found


def early_in_html(action: dict, page: dict, which: str) -> dict:
    """A2 without a look, from the words of the body before one link or button."""
    where = action["words_before"]
    return result(FAIL if where > TOP_WORDS else PASS, f"{show_action(action, page)} comes after {many(where, 'word')} (estimate from the HTML, judged "
                  f"by {which})", where=where, certainty=ESTIMATE)


def action_checks(page: dict, inputs: dict) -> dict:
    actions, words, menu = body_actions(page), page["body_words"], menu_links(page)
    different = [f"{' / '.join(map(quoted, d['texts']))} -> {show_target(d['target'], page)} ({many(d['count'], 'time')})"
                 for d in different_actions(actions)]
    others = [bare_host(link["target"]) for link in page["links"] if (link["target"] or "").startswith("http")
              and bare_host(link["target"]) != bare_host(page["final_url"])]
    social = sum(any(host == h or host.endswith("." + h) for h in SOCIAL_HOSTS) for host in others)
    found = {
        "A3": targets_check(page),
        "A6": result(INFO, many(len(different), "different action") + (f": {named(different)}" if different else ""), different),
        "A7": result(INFO, f"{many(len(menu), 'menu link')} that {verb(len(menu), 'leads', 'lead')} away, {many(len(others), 'link')} to other "
                           f"hosts on the page, {social} of them to social networks", [show_action(a, page) for a in menu]),
        "A8": result(NOT_CHECKED, "only a look at phone size shows it")}
    if not actions:
        none = result(NA, "no call to action was found")
        return {**found, "A1": result(FAIL, "no button and no link marked up as one in the body", where=0), "A2": none, "A4": none, "A5": none}
    vague = [a for a in actions if says_nothing(a["text"], inputs)]
    late = [a for a in actions if a["words_before"] >= words / 2]
    return {
        **found, "A1": result(PASS, many(len(actions), "candidate") + " in the body") if any(a["marked"] for a in actions) else
        result(FAIL, f"no button in the body. Named with --action, but plain links by their markup: {named(different)}", where=0),
        "A2": early_in_html(actions[0], page, "the first call to action"),
        "A4": fail_or_pass(list(dict.fromkeys(show_action(a, page) for a in vague)), f"{len(vague)} of {many(len(actions), 'button')} {verb(len(vague), 'does', 'do')} not say it",
                           "none is in the list of generic words", vague[0]["words_before"] if vague else None),
        "A5": result(NA, f"a short page, {many(words, 'word')}") if words <= LONG_PAGE_WORDS else result(
            PASS if late else FAIL, f"{many(len(late), 'button')} in the second half of {words:,} words", where=None if late else actions[-1]["words_before"])}


def targets_check(page: dict) -> dict:
    if page["targets"] is None:
        return result(NOT_CHECKED, why_no_requests(page, "--no-targets"))
    asked = [t for t in page["targets"] if t["checked"]]
    left = len(page["targets"]) - len(asked) + len(page["targets_left"])
    note = f". {many(left, 'address', 'addresses')} not asked for" if left else ""
    if not asked:
        return result(NOT_CHECKED, "no address was asked for" + note) if left else result(NA, "no call to action leads to another page")
    first = {a["target"]: a for a in reversed(body_actions(page))}          # the first button that leads to each address
    bad = [t for t in asked if request_fault(t)]
    found = fail_or_pass([f"{show_action(first[t['url']], page)} ({request_fault(t)})" for t in bad],
                         f"{len(bad)} of {many(len(asked), 'address', 'addresses')} {verb(len(bad), 'does', 'do')} not work",
                         f"{many(len(asked), 'address', 'addresses')} answered", min((first[t["url"]]["words_before"] for t in bad), default=None))
    moved = [f"{show_target(t['url'], page)} redirects to {t['location']}" for t in asked if t["location"]]
    return {**found, "value": found["value"] + note, "items": found["items"] + moved}


def field_name(field: dict) -> str:
    return field["label"] or field["name"] or field["id"] or f"a {field['type']} field without a name"


def describe_form(form: dict) -> str:
    fields = form["fields"]
    asks = ", ".join(f"{field_name(f)} ({f['purpose']}{', required' if f['required'] else ''})" for f in fields)
    return (f"form {form['form']}{' (search form, not checked)' if form['search'] else ''}: {many(len(fields), 'field')}, "
            f"{sum(f['required'] for f in fields)} required{': ' + asks if asks else ''}. Button: {quoted(form['submit_text'])}. Sends to: "
            f"{form['sends_to']}")


def form_checks(page: dict, inputs: dict) -> dict:
    forms, beside = main_forms(page), []
    if page["loose_fields"]:
        beside.append(f"{many(len(page['loose_fields']), 'field')} outside any form ({named([field_name(f) for f in page['loose_fields']])})")
    if page["frames"]:
        beside.append(f"{many(len(page['frames']), 'frame')} ({named([f['host'] or 'no address' for f in page['frames']])}); a form may sit in "
                      "a frame, which this tool cannot read")
    if page["hidden_forms"]:
        beside.append(f"{many(page['hidden_forms'], 'form')} in a part of the page that is hidden when it opens")
    lines = [describe_form(f) for f in page["forms"]] + beside
    found = {"F0": result(INFO, ". ".join(lines) if page["forms"] else ". ".join(["no form in the HTML"] + beside), lines,
                          forms[0]["words_before"] if forms else None)}
    if not forms:
        none = "no form in the HTML" + (" but a search form" if page["forms"] else "") + (f". Seen: {'; '.join(beside)}" if beside else "")
        return {**found, **{name: result(NA, none) for name in FORM_IDS}}

    def over_fields(name: str, wrong, what: str, good: str, applies, none: str) -> None:
        """Run one rule over the fields of every form. `wrong` gives the fault of a field, or nothing."""
        judged = [(form, f) for form in forms for f in form["fields"] if applies(f)]
        faults = [(form, f"{field_name(f)} ({wrong(form, f)})") for form, f in judged if wrong(form, f)]
        found[name] = fail_or_pass([text for _, text in faults], f"{len(faults)} of {many(len(judged), 'field')} {what}", good,
                                   faults[0][0]["words_before"] if faults else None) if judged else result(NA, none)

    def wrong_type(form: dict, f: dict) -> str:
        return "" if f["type"] == {"email": "email", "phone": "tel"}[f["purpose"]] else f"type {f['type']}"

    def not_filled(form: dict, f: dict) -> str:
        if f["autocomplete"].lower() == "off" or form["autocomplete"] == "off":
            return "autocomplete is off" + ("" if f["autocomplete"].lower() == "off" else " on the form")
        return "" if f["autocomplete"] else "no autocomplete"
    over_fields("F1", lambda form, f: {"title": "title only", "placeholder": "placeholder only", "nothing": "nothing"}.get(f["labelled_by"]),
                "have no label", "every field has one", lambda f: True, "no field to fill in")
    over_fields("F2", wrong_type, "have another type", "the types fit",
                lambda f: f["purpose"] in ("email", "phone") and f["type"] not in ("select", "textarea"), "no email or phone field")
    over_fields("F3", not_filled, "for personal details", "every such field has an autocomplete value",
                lambda f: f["purpose"] in ("name", "email", "phone", "address", "company"), "no field for personal details")
    twice = []
    for form in forms:
        typed = [f for f in form["fields"] if f["type"] not in ("checkbox", "radio", "select")]
        purposes = Counter(f["purpose"] for f in typed)
        twice += [(form, f"{purposes[p]} fields for {'an' if p == 'email' else 'a'} {p}") for p in ("email", "phone", "password") if purposes[p] > 1]
        twice += [(form, field_name(f)) for f in typed if (name_tokens(f["name"]) | name_tokens(f["label"])) & ASK_AGAIN]
    vague = [f for f in forms if says_nothing(f["submit_text"], inputs)]
    secure = page["final_url"].startswith("https:")
    unsafe = [f for f in forms if secure and f["action"].startswith("http:")]
    return {
        **found, "F4": fail_or_pass([text for _, text in twice], "asked twice", "nothing is asked twice", twice[0][0]["words_before"] if twice else None),
        "F5": fail_or_pass([f"form {f['form']}, {quoted(f['submit_text']) if f['has_button'] else 'no button in the HTML'}" for f in vague],
                           "does not say it", "; ".join(quoted(f["submit_text"]) for f in forms), vague[0]["words_before"] if vague else None),
        "F6": fail_or_pass([f"form {f['form']} to {f['action']}" for f in unsafe], "sent over http", "sent over https",
                           unsafe[0]["words_before"] if unsafe else None) if secure else result(NA, "the page itself is not on https, see R2")}


def lab_result(lab: dict, by_hand: bool) -> dict:
    """S7 from the median figures of each strategy."""
    texts = []
    for strategy, f in lab.items():
        parts = [f"score {f['score']:g}"]
        parts += [f"{name} {f[key]}{'' if isinstance(f[key], str) else unit}" for name, key, unit in (
            ("LCP", "lcp_s", " s"), ("CLS", "cls", ""), ("blocking time", "tbt_ms", " ms")) if f[key] is not None]
        runs = many(f["runs"], "run") if by_hand else f"{f['runs']} of {many(f['asked'], 'run')} answered"
        texts.append(f"{strategy}: {', '.join(parts)} (median, {runs})")
    scores = [f["score"] for f in lab.values()]
    state = FAIL if min(scores) < LAB_SCORE_POOR else PASS if min(scores) >= LAB_SCORE_GOOD else INFO
    return result(state, "; ".join(texts) + (". Typed in by hand" if by_hand else ""), texts)


def speed_checks(page: dict) -> dict:
    images, assets, speed, ms = page["images"], page["assets"] or [], page["speed"], page["ttfb_ms"]
    nameless = "a picture without an address"
    first = next((i for i in images if i["region"] == BODY and not i["icon"]), None)
    unsized = [i for i in images if not i["sized"]]
    known = [a for a in assets if a.get("bytes") is not None and not request_fault(a)]
    parts = [f"HTML {kilobytes(page['bytes'])}"] + [
        f"{name} {kilobytes(sum(a['bytes'] for a in known if a['kind'] == kind))}"
        for kind, name in (("image", "pictures"), ("script", "scripts"), ("style", "style sheets")) if any(a["kind"] == kind for a in known)]
    unknown = len(page["asset_urls"]) - len(known)
    hosts = sorted({bare_host(a["url"]) for a in page["asset_urls"]} - {bare_host(page["final_url"])})
    found = {
        "S1": result(FAIL if ms > TTFB_POOR_MS else PASS if ms <= TTFB_GOOD_MS else INFO, f"{ms:,} ms, one request from this computer")
        if page["fetched"] else result(NOT_CHECKED, "no request was sent (--no-fetch)"),
        "S2": result(FAIL if first["lazy"] else PASS, first["url"] or nameless, where=first["words_before"]) if first else
        result(NA, "no picture in the body"),
        "S3": fail_or_pass([i["url"] or nameless for i in unsized], f"{len(unsized)} of {many(len(images), 'picture')} without both",
                           f"{many(len(images), 'picture')} with both", unsized[0]["words_before"] if unsized else None) if images else
        result(NA, "no picture"),
        "S4": fail_or_pass(page["blocking_scripts"], many(len(page["blocking_scripts"]), "script"), "none", 0),
        "S5": heavy_pictures(page),
        "S6": result(INFO, f"{', '.join(parts)}. Size unknown for {many(unknown, 'file')}. {many(len(hosts), 'other host')}", hosts)}
    if not speed:
        why = "no speed test was run (--speed)"
        return {**found, "S7": result(NOT_CHECKED, why), "S8": result(NOT_CHECKED, why)}
    trouble = speed["errors"] or ([speed["stopped"]] if speed["stopped"] else [])
    trouble = f" ({trouble[0]})" if trouble else ""
    vitals = [(short, metric, strategy) for strategy, metrics in speed["field"].items() for short, metric in metrics.items() if metric["category"]]
    slow = [f"{short} {metric['percentile']} {'as sent' if short == 'CLS' else 'ms'} ({metric['category']}, {strategy})"
            for short, metric, strategy in vitals if metric["category"].upper() != "FAST"]
    return {**found, "S7": lab_result(speed["lab"], False) if speed["lab"] else result(NOT_CHECKED, "no run gave a score" + trouble),
            "S8": fail_or_pass(slow, "not fast", "every figure Google has for this page is FAST") if vitals else
            result(NOT_CHECKED, "the test gave no real-user figures for this page" + trouble)}


def heavy_pictures(page: dict) -> dict:
    if page["assets"] is None:
        return result(NOT_CHECKED, why_no_requests(page, "--no-assets"))
    if not any(a["kind"] == "image" for a in page["asset_urls"]):
        return result(NA, "no picture")
    known = {a["url"]: a["bytes"] for a in page["assets"] if a["kind"] == "image" and a.get("bytes") is not None and not request_fault(a)}
    if not known:
        return result(NOT_CHECKED, "no server gave the size of a picture")
    heavy = sorted((url for url in known if known[url] > BIG_IMAGE_BYTES), key=lambda url: -known[url])
    return fail_or_pass([f"{url} ({kilobytes(known[url])})" for url in heavy], f"{len(heavy)} above {kilobytes(BIG_IMAGE_BYTES)}",
                        f"{many(len(known), 'picture')} of known size, the largest {kilobytes(max(known.values()))}")


def proof_counts(proof: dict) -> str:
    return (f"{many(len(proof['quotes']), 'quotation')}, {many(len(proof['figures']), 'sentence')} with a figure, "
            f"{many(sum(bool(c['name']) for c in proof['customers']), 'entry', 'entries')} that may name a customer, "
            f"{many(len(proof['ratings']['aggregate']), 'rating')} and {many(proof['ratings']['reviews'], 'review')} in the structured data, "
            f"{many(len(proof['reassurance']), 'sentence')} of reassurance")


def notice_line(page: dict) -> list[str]:
    """The words of the cookie notices, as evidence for J12."""
    blocks = [b for b in page["blocks"] if b["region"] == NOTICE and b["text"]]
    words = " ".join(b["text"] for b in blocks if b["kind"] in ("heading", "text", "quote")) or " ".join(b["text"] for b in blocks)
    return [f"The HTML holds a notice: {quoted(cut(words, 160))} Whether it covers the page, only a look shows."] if words else []


def proof_and_judged_checks(page: dict, inputs: dict) -> dict:
    """The count of proof, and the evidence for each question the agent answers."""
    likely = next((a for a in body_actions(page) if a["named"]), next(iter(body_actions(page)), None))
    proof, promises, actions = page["proof"], promises_for(page, inputs), body_actions(page)
    fields = [f for form in main_forms(page) for f in form["fields"]]
    top = [f"[{b['n']}] {b['text']}" for b in top_blocks(page) if b["kind"] in ("heading", "text", "quote", "action")]
    trust = proof["reassurance"] + [p for p in proof["prices"] if p["text"] not in [r["text"] for r in proof["reassurance"]]]

    def candidates(entries: list[dict], show, none: str) -> dict:
        return result(JUDGE, many(len(entries), "candidate") if entries else none, [show(e) for e in entries],
                      entries[0]["words_before"] if entries else None)
    return {
        "P1": result(INFO, proof_counts(proof)), "P2": result(JUDGE, "decided by J7, J8 and J9"),
        "J1": result(JUDGE, f"The offer in the user's words: {inputs['offer'] or 'not given'}. The top is listed above", top, 0),
        "J2": result(JUDGE, f"The audience in the user's words: {inputs['audience'] or 'not given'}. The top is listed above", top, 0),
        "J3": result(JUDGE, "The top is listed above", top, 0),
        "J4": result(JUDGE, "Read it with M3 and M4", [f"{p['kind']}: {p['text']}" for p in promises], 0) if promises else
        result(NA, "no promise was given for this page"),
        "J5": result(JUDGE, f"What counts as a conversion: {inputs['goal'] or 'not given'}. The page asks for", [show_action(a, page) for a in actions]),
        "J6": result(JUDGE, "Name the main action, then judge its words" + (
            f". {'Named with --action' if likely['named'] else 'The first one found'}: {show_action(likely, page)}" if likely else ""),
                     where=likely["words_before"] if likely else None),
        "J7": candidates(proof["customers"], lambda c: f"{c['name'] or 'a picture without a name'} ({c['how']})", "nothing found that names a customer"),
        "J8": candidates(proof["figures"], lambda f: f"{f['text']} ({', '.join(f['types'])})", "no sentence with a figure found"),
        "J9": candidates(proof["quotes"], lambda q: f"{quoted(q['text'])}, {q['who'] or 'no name found'}", "no quotation found"),
        "J10": result(JUDGE, many(len(fields), "field"), [f"{field_name(f)}: {f['purpose']}{', required' if f['required'] else ''}" for f in fields],
                      main_forms(page)[0]["words_before"]) if fields else result(NA, "no form with a field in the HTML"),
        "J11": candidates(trust, lambda r: r["text"], "no word of reassurance and no price found"),
        "J12": result(JUDGE, "Only a look in a browser can tell. Without one, the verdict is not_checked", notice_line(page), 0)}


def run_checks(page: dict, inputs: dict) -> list[dict]:
    """Every check of one page, in the order of the table."""
    if page["read"]:
        found = {**reach_checks(page), **message_checks(page, inputs), **action_checks(page, inputs), **form_checks(page, inputs),
                 **speed_checks(page), **proof_and_judged_checks(page, inputs)}
    else:
        found = {c.id: result(NOT_CHECKED, f"the page was not read: {page['why_not_read']}") for c in CHECKS}
        if not page["blocked"]:
            found["R1"] = result(FAIL, page["why_not_read"])
    return [{"id": c.id, "group": c.group, "title": c.title, "state": found[c.id]["state"], "certainty": c.certainty, "value": found[c.id]["value"],
             "items": found[c.id]["items"], "rule": c.rule, "basis": c.basis, "source": c.source, "weight": c.weight,
             "where": found[c.id]["where"]} for c in CHECKS]


def failed(checks: list[dict]) -> list[dict]:
    """The failed checks in the suggested order: weight, then the place on the page, then the order of the table."""
    return sorted((c for c in checks if c["state"] == FAIL),
                  key=lambda c: (WEIGHTS.index(c["weight"]), c["where"] is None, c["where"] or 0, CHECK_ORDER[c["id"]]))


# ---------------------------------------------------------------------------
# The user's own counts
# ---------------------------------------------------------------------------

def wilson(x: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """The range that fits x of n, by the Wilson method (NIST/SEMATECH e-Handbook, section 7.2.4.1)."""
    p = x / n
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    middle, scale = p + z * z / (2 * n), 1 + z * z / n
    return max(0.0, (middle - half) / scale), min(1.0, (middle + half) / scale)


def table_probability(a: int, b: int, c: int, d: int) -> float:
    """The probability of one 2 by 2 table with fixed margins (the same handbook, section 7.3.3)."""
    def f(n: int) -> float:
        return math.lgamma(n + 1)
    return math.exp(f(a + b) + f(c + d) + f(a + c) + f(b + d) - f(a + b + c + d) - f(a) - f(b) - f(c) - f(d))


def fisher(a: int, b: int, c: int, d: int) -> float:
    """Two-sided: the sum over every table with the same margins that is no more likely than this one."""
    limit = table_probability(a, b, c, d) * (1 + 1e-7)          # equal tables may differ in the last digits
    row, column, total = a + b, a + c, a + b + c + d
    chances = (table_probability(k, row - k, column - k, total - row - column + k)
               for k in range(max(0, row + column - total), min(row, column) + 1))
    return min(1.0, math.fsum(p for p in chances if p <= limit))


def pooled(x1: int, n1: int, x2: int, n2: int) -> tuple[float, float]:
    """(z, two-sided p) of the test with the pooled proportion."""
    p = (x1 + x2) / (n1 + n2)
    z = (x1 / n1 - x2 / n2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return z, math.erfc(abs(z) / math.sqrt(2))


def by_chance(p: float) -> str:
    if p >= 0.5:
        return "more often than every second time"
    if p < 0.001:
        return "less than 1 in 1,000 times"
    return f"about 1 in {int(1 / p + 0.5):,} times"


def rate_of(label: str, visits: int, conversions: int, split: str = "") -> dict:
    low, high = wilson(conversions, visits)
    return {"label": label, "visits": visits, "conversions": conversions, "split": split, "rate": conversions / visits, "low": low, "high": high,
            "text": f"{label}: {conversions:,} of {many(visits, 'visit')}, {conversions / visits:.2%}. The range that fits this count (95%): "
                    f"{low:.2%} to {high:.2%}."}


def compare_rates(a: dict, b: dict) -> dict:
    x1, n1, x2, n2 = a["conversions"], a["visits"], b["conversions"], b["visits"]
    exact = min(x1, n1 - x1, x2, n2 - x2) < SMALL_CELL
    p = fisher(x1, n1 - x1, x2, n2 - x2) if exact else pooled(x1, n1, x2, n2)[1]
    points, random = (b["rate"] - a["rate"]) * 100, a["split"] == b["split"] == "random"
    verdict = "unlikely to be chance alone" if p < CHANCE_LEVEL else "could well be chance"
    text = (f"{a['label']} to {b['label']}: {points:+.2f} percentage points. If both rates were truly equal, a difference at least this large "
            f"would come up by chance {by_chance(p)}. The difference {'is ' if p < CHANCE_LEVEL else ''}{verdict}. "
            + ("This holds only if visitors were split at random, at the same time." if random else TWO_PERIODS))
    return {"a": a["label"], "b": b["label"], "points": points, "p": p, "method": "exact test" if exact else "pooled test", "verdict": verdict,
            "random": random, "text": text}


def checked_counts(visits: int, conversions: int, place: str) -> None:
    if visits < 1:
        raise InputProblem(f"{place}: visits must be above 0.")
    if not 0 <= conversions <= visits:
        raise InputProblem(f"{place}: conversions must be from 0 to the number of visits, {visits:,}. It is {conversions:,}.")


def read_figures(path: str, urls: list[str]) -> list[dict]:
    """The rows of --figures, with the page each belongs to."""
    lines = csv.reader(io.StringIO(read_text(path)))
    header = [h.strip().lower() for h in next(lines, [])]
    missing = [name for name in ("url", "label", "visits", "conversions") if name not in header]
    if missing:
        raise InputProblem(f"{path} has no column {', '.join(missing)}. It needs url, label, visits and conversions, and may have split.")
    rows = []
    for cells in lines:
        if not any(cell.strip() for cell in cells):
            continue
        row, place, counts = dict(zip(header, (c.strip() for c in cells))), f"{path}, line {lines.line_num}", {}
        url = page_address(row["url"])
        if url not in urls:
            raise InputProblem(f"{place}: {row['url'] or 'a blank address'} is not one of the --url pages.")
        for name in ("visits", "conversions"):
            if not re.fullmatch(r"\d{1,3}(?:,\d{3})+|\d+", row.get(name, "")):
                raise InputProblem(f"{place}: {name} is {row.get(name) or 'blank'}. It must be a whole number.")
            counts[name] = int(row[name].replace(",", ""))
        checked_counts(counts["visits"], counts["conversions"], place)
        rows.append({"url": url, **rate_of(row["label"] or f"line {lines.line_num}", counts["visits"], counts["conversions"], row.get("split", "").lower())})
    if not rows:
        raise InputProblem(f"{path} holds no row with figures.")
    pages: dict[str, list[dict]] = {}
    for row in rows:
        pages.setdefault(row["url"], []).append(row)
    return [{"url": url, "rates": rates, "comparisons": [compare_rates(a, b) for a, b in zip(rates, rates[1:])]} for url, rates in pages.items()]


def figures_lines(figures: list[dict]) -> list[str]:
    lines = ["## Your figures", ""] if figures else []
    for entry in figures:
        lines += [entry["url"], ""] + [f"- {md(r['text'])}" for r in entry["rates"] + entry["comparisons"]] + [""]
    return lines


# ---------------------------------------------------------------------------
# What the user gives
# ---------------------------------------------------------------------------

def page_address(text: str) -> str | None:
    text = text.strip()
    return normalize_url(text if "://" in text else "https://" + text) if text else None


def text_lines(path: str) -> list[str]:
    return [line for line in map(collapse, read_text(path).splitlines()) if line]


def read_urls(values: list[str]) -> list[str]:
    urls = [sitecrawl.start_url_from(value) for value in values]
    for url in urls:
        if urls.count(url) > 1:
            raise InputProblem(f"{url} was given twice. Name each page once.")
    if len(urls) > MAX_PAGES:
        raise InputProblem(f"{len(urls)} pages were given. This tool reads {MAX_PAGES} at most in one run, closely. Leave some for another run.")
    return urls


def read_promises(values: list[str], urls: list[str]) -> list[dict]:
    lines, promises = [], []
    for value in values:
        lines += text_lines(value) if os.path.isfile(value) else [collapse(value)]
    for line in filter(None, lines):
        text, arrow, address = line.rpartition(" => ")
        url = page_address(address) if arrow else None
        if arrow and url not in urls:
            raise InputProblem(f"--promise \"{line}\": {address} is not one of the --url pages.")
        text = text if arrow else line
        kind, _, rest = text.partition(":")
        known = kind.strip().lower() in PROMISE_KINDS and rest.strip()
        promises.append({"kind": kind.strip().lower() if known else "promise", "text": rest.strip() if known else text.strip(), "url": url})
    if len(promises) > MAX_PROMISES:
        raise InputProblem(f"{len(promises)} promises were given, and {MAX_PROMISES} is the most. Keep those that bring the most visitors.")
    return promises


def read_terms(path: str | None) -> dict:
    extra: dict[str, list[str]] = {}
    for n, line in enumerate(read_text(path).splitlines() if path else [], 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        kind, _, text = line.partition(":")
        if kind.strip().lower() not in TERM_KINDS or not button_words(text):
            raise InputProblem(f"{path}, line {n}: write it as \"button: text\", \"proof: text\", \"trust: text\", \"stop: word\" or \"notice: word\".")
        extra.setdefault(kind.strip().lower(), []).append(text)
    return word_lists(extra)


def read_saved(values: list[str], urls: list[str], no_fetch: bool) -> dict[str, str]:
    """--html: page -> file. An address may hold "=" itself, so every place to cut is tried."""
    saved = {}
    for value in values:
        cuts = [(page_address(value[:m.start()]), value[m.end():]) for m in re.finditer("=", value)]
        found = [(url, file) for url, file in cuts if url in urls]
        if not found:
            raise InputProblem(f"--html {value}: write it as URL=FILE, and the URL must be one of the --url pages.")
        url, file = next((f for f in reversed(found) if os.path.isfile(f[1])), found[-1])
        if not os.path.isfile(file):
            raise InputProblem(f"--html: there is no file {file}.")
        saved[url] = file
    without = [url for url in urls if url not in saved]
    if no_fetch and without:
        raise InputProblem(f"With --no-fetch every page needs its HTML from a file. Missing: {', '.join(without)}. Add --html URL=FILE.")
    return saved


def read_inputs(args, urls: list[str]) -> dict:
    return {"urls": urls, "offer": collapse(args.offer), "audience": collapse(args.audience), "goal": collapse(args.goal),
            "promises": read_promises([v for group in args.promise for v in group], urls),
            "actions": list(filter(None, map(collapse, args.action))), "facts": text_lines(args.facts) if args.facts else [], "terms": read_terms(args.terms),
            "figures": read_figures(args.figures, urls) if args.figures else [], "html": read_saved(args.html, urls, args.no_fetch)}


# ---------------------------------------------------------------------------
# Since the last audit
# ---------------------------------------------------------------------------

def load_previous(folder: str) -> dict:
    """What a later run needs of an earlier, finished audit."""
    summary = load_step(folder, SUMMARY_FILE, "finalize")
    try:
        return {"today": summary["today"], "pages": [
            {**{key: p[key] for key in ("url", "read", "why_not_read", "h1", "main_action", "rewrites")},
             "checks": {c["id"]: [c["state"], c["certainty"]] for c in p["checks"]}} for p in summary["pages"]]}
    except (KeyError, TypeError):
        raise InputProblem(f"{os.path.join(folder, SUMMARY_FILE)} is not a finished audit of this tool. Run its finalize step again.") from None


def places_for(page: dict) -> dict[str, list[str]]:
    """The texts of the page in each place a rewrite can stand."""
    return {"headline": page["h1"], "subheadline": [b["text"] for b in top_blocks(page) if b["kind"] in ("heading", "text", "quote")],
            "button": [a["text"] for a in page["actions"] + page["links"]], "form_button": [f["submit_text"] for f in main_forms(page)]}


def in_place(text: str, element: str, places: dict[str, list[str]]) -> bool:
    """Whether a text stands on the page as that element. A line below the headline may be a part of a longer block."""
    if element == "subheadline" and any(stands_in(text, there) for there in places[element]):
        return True
    return plain(text) in map(plain, places[element])


def stands_there(current: str, element: str, places: dict[str, list[str]]) -> bool:
    """Whether the present words of a rewrite stand in their place. A page without an h1 has a headline without words."""
    return in_place(current, element, places) or (element == "headline" and not current and not places["headline"])


def present_words(rewrite: dict) -> str:
    return rewrite["current"] or NO_HEADING


def change_word(then: str, now: str) -> str:
    if (then, now) in ((FAIL, PASS), (PASS, FAIL)):
        return "fixed" if now == PASS else "broke"
    return "now checked" if then == NOT_CHECKED else "no longer checked" if now == NOT_CHECKED else "changed"


def read_changes(earlier: dict, pages: list[dict], checks: dict[int, list[dict]], main_actions: dict[int, str] | None = None) -> list[dict]:
    """One row for each change. Without `main_actions` (in measure) what only finalize settles is left out."""
    before, rows = {p["url"]: p for p in earlier["pages"]}, []
    for page in pages:
        old = before.pop(page["url"], None)

        def add(kind: str, change: str, name: str = "", then: str = "", now: str = "", note: str = "") -> None:
            rows.append({"page": page["page"], "url": page["url"], "kind": kind, "id": name, "change": change, "then": then, "now": now, "note": note})
        if old is None:
            add("page", "only in this audit")
            continue
        if page["read"] != old["read"]:             # one row, not one for each check
            add("page", *(("read now", "", "", "", f"Then: {old['why_not_read']}") if page["read"] else
                          ("not read now", "", "", "", page["why_not_read"])))
            continue
        for check in checks[page["page"]]:
            state, certainty = old["checks"].get(check["id"], [None, None])
            pending = main_actions is None and page["read"] and (
                check["id"] in SETTLED_LATER or (check["id"] == "S7" and check["state"] == NOT_CHECKED))
            if state in (None, check["state"]) or pending:
                continue
            note = "" if certainty == check["certainty"] else f". Then {certainty}, now {check['certainty']}"
            add("check", change_word(state, check["state"]), check["id"], state, check["state"], check["title"] + note)
        if not page["read"]:
            continue
        then, now = "; ".join(old["h1"]), "; ".join(page["h1"])
        if plain(then) != plain(now):
            add("h1", "changed", "", then, now)
        places, action = places_for(page), old["main_action"]
        if main_actions is not None:
            if plain(action) != plain(main_actions[page["page"]]):
                add("main action", "changed", "", action, main_actions[page["page"]])
        elif action and not in_place(action, "button", places):
            add("main action", "changed", "", action, "", "These words stand on no link or button now. Name the main action anew")
        for rewrite in old["rewrites"]:
            used = next((n for n, option in enumerate(rewrite["options"], 1) if in_place(option, rewrite["element"], places)), None)
            if used:
                add("rewrite", "used", rewrite["id"], present_words(rewrite), rewrite["options"][used - 1], f"option {used}")
            else:
                still, then = stands_there(rewrite["current"], rewrite["element"], places), present_words(rewrite)
                add("rewrite", "not used", rewrite["id"], then, then if still else "", "neither the old words nor an option stand there"
                    if not still else "the old words still stand there" if rewrite["current"] else "the page still has no main heading")
    return rows + [{"page": "", "url": url, "kind": "page", "id": "", "change": "only in the earlier audit", "then": "", "now": "", "note": ""}
                   for url in before]


def change_lines(earlier: dict | None, rows: list[dict] | None, pending: bool) -> list[str]:
    if earlier is None:
        return []
    counts = Counter(f"{r['kind']}, {r['change']}" for r in rows)
    lines = [f"## Since the last audit ({earlier['today']})", "", ("; ".join(f"{name}: {n}" for name, n in counts.items()) or "Nothing changed") + ".", ""]
    if rows:
        lines += md_table(["Page", "What", "Id", "Change", "Then", "Now", "Note"], [
            [r["page"] or r["url"], r["kind"], r["id"], r["change"], cut(r["then"], 120), cut(r["now"], 120), r["note"]] for r in rows]) + [""]
    if pending:
        lines += ["What you judge, and what a look decides, is compared by `finalize`, which writes this list again.", ""]
    return lines + ["Much else changes between two audits. Nothing here says what a change did to a conversion rate.", ""]


# ---------------------------------------------------------------------------
# What the agent reads
# ---------------------------------------------------------------------------

def block_line(block: dict, page: dict) -> str:
    kind, text = f"heading {block['level']}" if block["kind"] == "heading" else block["kind"], block["text"]
    if kind == "action":
        text = f"{text or 'no text'} -> {show_target(block['target'], page)}"
    elif kind == "form":
        text = next((describe_form(f) for f in page["forms"] if f["form"] == block["form"]), f"a form in the {block['region']}")
    elif kind == "image":
        text = f"{text or 'no alt text'} ({show_target(block['src'], page)})"
    elif kind == "frame":
        text = block["host"] or "no address"
    return f"[{block['n']}] {kind} ({block['region']}, after {many(block['words_before'], 'word')}): {text}"


def page_markdown(page: dict) -> str:
    lines = [f"# Page {page['page']} as the tool read it", "", f"- Address: {page['final_url']}"]
    lines += [f"- Given as: {page['url']}"] if page["final_url"] != page["url"] else []
    lines += [f"- HTML from: {page['html_from']}", f"- Title: {page['head']['title'] or 'none'}",
              f"- Meta description: {page['head']['meta_description'] or 'none'}", f"- Words read outside menus and footer: {page['body_words']:,}",
              f"- Words that the markup hides when the page opens: {page['hidden_words']:,}. They may be a tab, an accordion or a pop-up.", "",
              DATA_LINE + " \"After 34 words\" counts the visible words of the body that come before.", ""]
    return "\n".join(lines + [block_line(b, page) for b in page["blocks"]]) + "\n"


def check_line(check: dict) -> str:
    return f"- {check['id']} {check['title']}: {md(check['value'])}"


def checked_page_lines(page: dict, checks: list[dict]) -> list[str]:
    """One page in 02_checks.md."""
    by_id, lines = {c["id"]: c for c in checks}, [f"## Page {page['page']}: {page['url']}", ""]
    if not page["read"]:
        return lines + [f"Not read: {page['why_not_read']}. Every other check of this page is not checked.", ""]
    top, actions, failures = top_blocks(page), body_actions(page), failed(checks)
    lines += [f"### The top, as the HTML gives it (estimate: the first {TOP_WORDS} words outside menus)", ""]
    lines += [f"- {md(cut(block_line(b, page)))}" for b in top[:TOP_SHOWN]] or ["Nothing."]
    lines += [f"- and {len(top) - TOP_SHOWN} more in page-{page['page']}.md"] if len(top) > TOP_SHOWN else []
    lines += ["", "### Calls to action", "", ACTIONS_NOTE, ""]
    if actions:
        answers = {t["url"]: request_fault(t) or str(t["status"]) for t in page["targets"] or [] if t["checked"]}
        lines += md_table(["Text", "Kind", "Leads to", "Answer", "After words", "In the top"], [
            [a["text"] or "no text", a["kind"], show_target(a["target"], page), answers.get(a["target"], ""), a["words_before"],
             "yes" if a["in_top"] else "no"] for a in actions]) + [""]
    aside = [quoted(a["text"]) for a in page["actions"] if a["region"] == NOTICE]
    lines += [f"Set aside as a notice: {md(', '.join(aside))}", ""] if aside else []
    links = plain_links(page)
    if links:
        more = f", and {len(links) - MAX_PLAIN_LINKS} more" if len(links) > MAX_PLAIN_LINKS else ""
        lines += [f"Plain links in the body, not counted: {md(', '.join(links[:MAX_PLAIN_LINKS]))}{more}. If one of them is the page's real call to "
                  "action, measure again with --action \"its text\" so that its address is tested.", ""]
    lines += [f"{md(by_id['A6']['value'])}.", "", "### Proof found", "", f"{proof_counts(page['proof'])}. These are candidates, listed under J7, J8, J9 "
              "and J11 below.", ""]
    lines += [f"- Rating in the structured data: {md(r['value'])}, from {md(r['count']) or 'an unknown number of'} ratings"
              for r in page["proof"]["ratings"]["aggregate"]]
    lines += ([""] if page["proof"]["ratings"]["aggregate"] else []) + ["### Forms", ""] + [f"- {md(i)}" for i in by_id["F0"]["items"] or ["no form in the HTML"]] + ["", "### Speed", ""]
    lines += [check_line(by_id[name]) for name in ("S1", "S6", "S7", "S8")] + ["", f"### Failed, in the suggested order: {len(failures)}", ""]
    for check in failures:
        lines += [f"- {check['id']} **{check['title']}** ({check['weight']}, {check['certainty']}): {md(check['value'])}",
                  f"  {check['rule']} Rests on: {check['basis']}, {check['source']}."]
    lines += [] if failures else ["None."]
    for heading, state in (("Passed", PASS), ("Facts", INFO), ("Not checked", NOT_CHECKED), ("Does not apply", NA)):
        lines += ["", f"### {heading}", ""] + ([check_line(c) for c in checks if c["state"] == state] or ["None."])
    lines += ["", "### For you to judge", ""]
    for check in (by_id[name] for name in JUDGED_IDS if by_id[name]["state"] == JUDGE):
        items = [] if check["id"] in FIRST_SCREEN_CHECKS else check["items"]        # the top is listed above
        lines.append(f"- {check['id']} **{check['title']}** ({check['weight']}, {check['basis']}). {md(check['value'])}{':' if items else '.'}")
        lines += [f"  - {md(cut(i))}" for i in items[:EVIDENCE_SHOWN]]
        lines += [f"  - and {len(items) - EVIDENCE_SHOWN} more"] if len(items) > EVIDENCE_SHOWN else []
    return lines + [""]


def page_list(numbers: list[int]) -> str:
    """"Page 2", "Pages 1 and 2", "Pages 1 to 4" or "Pages 1 to 3 and 5"."""
    runs: list[list[int]] = []
    for n in numbers:
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    parts = [text for run in runs for text in ([f"{run[0]} to {run[-1]}"] if len(run) > 2 else map(str, run))]
    return ("Page " if len(numbers) == 1 else "Pages ") + " and ".join(filter(None, [", ".join(parts[:-1]), parts[-1]]))


def read_first(pages: list[dict], checks: dict[int, list[dict]], inputs: dict) -> list[str]:
    said: dict[str, list[int]] = {}                 # what there is to say -> the pages it holds for
    for page in pages:
        n = page["page"]
        if not page["read"]:
            address = "" if page["url"] in page["why_not_read"] else f" {page['url']}"
            said[f" was not read: {page['why_not_read']}.{address}"] = [n]
            continue
        skipped: dict[str, list[str]] = {}
        for c in checks[n]:
            if c["state"] == NOT_CHECKED:
                skipped.setdefault(c["value"], []).append(c["id"])
        texts = [f", not checked: {', '.join(ids)}: {why}." for why, ids in skipped.items()]
        words, hidden = page["body_words"], page["hidden_words"]
        if is_thin(words, page["head"]["js_app_hints"]):
            texts.append(f": only {many(words, 'word')} {verb(words, 'was', 'were')} read. Look at the page in a browser before you trust any check "
                         "of its text.")
        if hidden:
            texts.append(f": {many(hidden, 'word')} hidden by the markup {verb(hidden, 'was', 'were')} left out.")
        for text in texts:
            said.setdefault(text, []).append(n)
    lines = [f"{sum(p['read'] for p in pages)} of {many(len(pages), 'page')} read."] + [page_list(ns) + text for text, ns in said.items()]
    lines.append(f"The first screen is an estimate: the first {TOP_WORDS} words outside menus. A look in a browser replaces it.")
    asked = {"offer": "--offer", "audience": "--audience", "goal": "--goal", "promises": "--promise", "facts": "--facts"}
    missing = [option for key, option in asked.items() if not inputs[key]]
    return lines + ([f"Not given: {', '.join(missing)}."] if missing else [])


def checks_markdown(data: dict, pages: list[dict]) -> str:
    inputs, checks = data["inputs"], {p["page"]: p["checks"] for p in data["pages"]}
    lines = ["# Landing page checks", "", DATA_LINE, "", "## Read this first", ""] + [f"- {md(line)}" for line in data["read_first"]]
    lines += ["", "## What the user said", "", f"- Offer: {md(inputs['offer']) or 'not given'}", f"- Audience: {md(inputs['audience']) or 'not given'}",
              f"- What counts as a conversion: {md(inputs['goal']) or 'not given'}"]
    lines += [f"- Sent by {p['kind']}: {md(p['text'])}{' (' + p['url'] + ')' if p['url'] else ''}" for p in inputs["promises"]]
    lines += [f"- Named as a call to action: {md(a)}" for a in inputs["actions"]] + [f"- Fact: {md(f)}" for f in inputs["facts"]] + [""]
    for page in pages:
        lines += checked_page_lines(page, checks[page["page"]])
    lines += figures_lines(inputs["figures"]) + change_lines(data["previous"], data["changes"], True)
    return "\n".join(lines + ["## Limits", ""] + [f"- {limit}" for limit in LIMITS]) + "\n"


def audit_template(mark: str, pages: list[dict], checks: dict[int, list[dict]]) -> dict:
    """The file the agent fills in. A page that was not read and a question that does not apply are left out."""
    return {"tool": TOOL, "fingerprint": mark, "pages": [
        {"page": p["page"], "url": p["url"], "kind_of_page": "", "main_action": "", "looks": [], "speed_by_hand": [],
         "judgments": [{"id": c["id"], "title": c["title"], "verdict": "", "quotes": [], "why": ""}
                       for c in checks[p["page"]] if c["state"] == JUDGE and c["id"] in JUDGED_IDS],
         "rewrites": [], "fixes": [], "left_out": []} for p in pages if p["read"]]}


def save_audit(folder: str, template: dict, written_before: str | None) -> tuple[str, str]:
    """Write the file to fill in. One that somebody has worked on stays. Returns (the file written, what to tell the user)."""
    path, text = os.path.join(folder, AUDIT_FILE), json_text(template)
    if not os.path.exists(path) or fingerprint(read_text(path)) in (written_before, fingerprint(text)):
        save_text(path, text)
        return path, ""
    other = os.path.join(folder, NEW_AUDIT_FILE)
    save_text(other, text)
    try:
        fits = json.loads(read_text(path)).get("fingerprint") == template["fingerprint"]
    except (ValueError, AttributeError):
        fits = False
    return other, (f"{path} was edited, so it was kept. The new template is {NEW_AUDIT_FILE}. " + (
        "The text of the pages is the same, so the edited file can still be used." if fits else
        f"The pages have changed, so carry your work over to it, then save it as {AUDIT_FILE}."))


# ---------------------------------------------------------------------------
# Step 1
# ---------------------------------------------------------------------------

def announce(args, urls: list[str]) -> None:
    """What will be asked for, said before the first request. How many files a page has is not known yet."""
    if args.no_fetch:
        print("No request is sent (--no-fetch).", flush=True)
        return
    once = ["each page"] + ([f"each of its files ({args.max_assets} at most)"] if args.assets else []) + (
        [f"each address a button leads to ({MAX_TARGETS} at most)"] if args.targets else [])
    line = (f"{many(len(urls), 'page')}. Asked for once: {', '.join(once)}, and robots.txt of each host. The pause between two requests is "
            f"{args.delay:g} seconds, or longer where robots.txt asks for it.")
    if args.speed:
        calls, (low, high) = len(urls) * args.speed_runs * (2 if args.strategy == "both" else 1), SPEED_SECONDS
        line += f" The speed test makes {many(calls, 'call')} of {low} to {high} seconds each (a rule of thumb)."
    print(line, flush=True)


def cmd_measure(args, fetch, sleep, now) -> int:
    today, urls = day(args.today, now().date()), read_urls(args.url)
    if os.path.exists(args.out) and not os.path.isdir(args.out):
        raise InputProblem(f"{args.out} is a file, not a folder.")
    if os.path.exists(os.path.join(args.out, PAGES_FILE)) and not args.force:
        raise InputProblem(f"{args.out} already holds a measurement. Choose another folder, or pass --force to measure again. An audit file you "
                           "have filled in is kept.")
    if args.speed and args.no_fetch:
        raise InputProblem("--speed asks Google to load the page, and --no-fetch sends no request. Give one of them.")
    inputs = read_inputs(args, urls)
    earlier = load_previous(args.previous) if args.previous else None
    key = speed_key(args, urls) if args.speed else ""
    old = os.path.join(args.out, CHECKS_FILE)
    before = load_step(args.out, CHECKS_FILE, "measure").get("audit_written") if os.path.exists(old) else None
    announce(args, urls)
    web = None if args.no_fetch else Web(fetch, sleep, args, urls)
    started = time.monotonic()
    pages = [read_page(n, url, web, inputs["html"].get(url), inputs, args) for n, url in enumerate(urls, 1)]
    if web:
        print(f"{many(len(web.requests), 'request')} made in {many(round(time.monotonic() - started), 'second')}.", flush=True)
    if not any(p["read"] for p in pages):
        raise InputProblem("No page could be read, so nothing was written. " + " ".join(f"{p['url']}: {p['why_not_read']}." for p in pages))
    links = {squeezed(link["text"]) for p in pages if p["read"] for link in p["links"] if link["region"] != NOTICE}
    unknown = [quoted(text) for text in inputs["actions"] if squeezed(text) not in links]
    if unknown:
        raise InputProblem(f"--action {', '.join(unknown)}: these words stand on no link or button of a page that was read. Copy the text as it stands. "
                           "Nothing was written.")
    calls = run_speed(pages, args, key, fetch, sleep) if args.speed else 0
    checks = {p["page"]: run_checks(p, inputs) for p in pages}
    mark = fingerprint("\n".join(f"{p['url']} {p.get('text_hash', '')}" for p in pages))
    changes = read_changes(earlier, pages, checks) if earlier else None
    template = audit_template(mark, pages, checks)
    meta = {"tool": TOOL, "version": VERSION, "today": today.isoformat(), "requests": len(web.requests) if web else 0, "speed_calls": calls,
            "fingerprint": mark}
    data = {"tool": TOOL, "version": VERSION, "today": today.isoformat(), "fingerprint": mark, "audit_written": fingerprint(json_text(template)),
            "inputs": inputs, "read_first": read_first(pages, checks, inputs),
            "pages": [{"page": p["page"], "url": p["url"], "read": p["read"], "checks": checks[p["page"]]} for p in pages],
            "previous": earlier, "changes": changes}

    os.makedirs(args.out, exist_ok=True)
    texts = {PAGES_FILE: json_text({"meta": meta, "inputs": inputs, "requests": web.requests if web else [], "pages": pages}),
             **{f"page-{p['page']}.md": page_markdown(p) for p in pages if p["read"]},
             CHECKS_FILE: json_text(data), CHECKS_MD: checks_markdown(data, pages)}
    for n in range(1, MAX_PAGES + 1):               # a page of the measurement that is being replaced
        stale = os.path.join(args.out, f"page-{n}.md")
        if f"page-{n}.md" not in texts and os.path.exists(stale):
            os.remove(stale)
    paths = [os.path.join(args.out, name) for name in texts]
    for path, text in zip(paths, texts.values()):
        save_text(path, text)
    audit_path, note = save_audit(args.out, template, before)
    paths.append(audit_path)
    if changes is not None:
        paths.append(os.path.join(args.out, CHANGES_CSV))
        save_csv(paths[-1], changes, CHANGE_COLUMNS)

    for line in data["read_first"]:
        print(f"- {line}")
    for page in pages:
        states = Counter(c["state"] for c in checks[page["page"]])
        print(f"Page {page['page']}: " + ", ".join(f"{name} {states[state]}" for name, state in (
            ("failed", FAIL), ("passed", PASS), ("facts", INFO), ("not checked", NOT_CHECKED), ("does not apply", NA), ("to judge", JUDGE))) + ".")
    if note:
        print(note)
    if os.path.exists(os.path.join(args.out, SUMMARY_FILE)):
        print(f"{SUMMARY_MD} and the sheets in this folder are from an earlier audit. Run finalize again.")
    print("Saved: " + ", ".join(paths))
    return 0


# ---------------------------------------------------------------------------
# Step 2: reading the audit file
# ---------------------------------------------------------------------------

PLACEHOLDER_RE = re.compile(r"[\[\]{}]|\btbd\b|lorem|xxx", re.IGNORECASE)
LOOK_FIELDS = ("width", "height", "first_screen_text", "actions", "covering")


def is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def text_in(value) -> str:
    return collapse(value) if isinstance(value, str) else ""


def words_enough(text) -> bool:
    return count(text_in(text)) >= REASON_MIN_WORDS


def entries_of(raw: dict, name: str, problems: list[str]) -> list[dict]:
    """The entries of one list of the audit file, the unusable ones reported."""
    value = raw.get(name, [])
    if not isinstance(value, list):
        problems.append(f"{name}: it must be a list")
        return []
    problems += [f"{name}, entry {n}: it is not an object in braces" for n, entry in enumerate(value, 1) if not isinstance(entry, dict)]
    return [entry for entry in value if isinstance(entry, dict)]


def shown_width(look: dict) -> int:
    """How wide the screen is as the visitor sees it. A phone that shrinks a page reports the width of the page."""
    return round(look["width"] * look["scale"])


def parsed_look(look):
    """The answer of the script as an object. Some browser tools put the text it returns into quotation marks once more."""
    for _ in range(2):
        if isinstance(look, str):
            try:
                look = json.loads(look)
            except (ValueError, RecursionError):
                return None
    return look


def read_look(entry: dict, name: str, problems: list[str]) -> dict | None:
    """One look in a known form: the answer of the script in look.md, as an object or as the text it printed."""
    look = parsed_look(entry.get("look"))
    missing = [f for f in LOOK_FIELDS if not isinstance(look, dict) or f not in look]
    if missing:
        problems.append(f"{name}: {', '.join(missing)} missing. Run the script of references/look.md again and paste its whole answer")
        return None
    look = {"scale": 1, "scroll_y": 0, "covered_text": "", **look}
    boxes = [b for key in ("actions", "covering") for b in (look[key] if isinstance(look[key], list) else [None])]
    if not (all(is_number(look[key]) and look[key] > 0 for key in ("width", "height", "scale")) and isinstance(look["first_screen_text"], str) and isinstance(look["covered_text"], str)
            and all(isinstance(b, dict) and all(is_number(b.get(k)) for k in ("top_px", "left_px", "width_px", "height_px")) for b in boxes)):
        problems.append(f"{name}: it does not have the form the script gives. Run it again and paste its whole answer")
        return None
    return look


def read_looks(raw: dict, problems: list[str]) -> list[dict]:
    looks: dict[str, dict] = {}
    for n, entry in enumerate(entries_of(raw, "looks", problems), 1):
        device, name = entry.get("device"), f"the {entry.get('device')} look"
        if device not in ("phone", "computer"):
            problems.append(f"looks, entry {n}: device is {device!r}. It must be phone or computer")
            continue
        if device in looks:
            problems.append(f"{name}: it is there twice. Keep one")
            continue
        look = read_look(entry, name, problems)
        if look is None:
            continue
        if device == "phone" and shown_width(look) > PHONE_MAX_WIDTH:
            problems.append(f"{name}: its screen is {shown_width(look)} pixels wide, and a phone has {PHONE_MAX_WIDTH} at most. Open the page at a phone "
                            "size and look again")
        if device == "computer" and shown_width(look) < COMPUTER_MIN_WIDTH:
            problems.append(f"{name}: its screen is {shown_width(look)} pixels wide, and a computer has {COMPUTER_MIN_WIDTH} at least. Make the window "
                            "wider and look again")
        if look["scroll_y"] != 0:
            problems.append(f"{name}: the page was scrolled ({look['scroll_y']} pixels). Load it again and look before you scroll")
        looks[device] = {**look, "device": device, "note": text_in(entry.get("note"))}
    return list(looks.values())


def read_speed_by_hand(raw: dict, problems: list[str]) -> dict:
    """The median of the runs typed in, for each strategy."""
    runs: dict[str, list[dict]] = {}
    for n, entry in enumerate(entries_of(raw, "speed_by_hand", problems), 1):
        wrong = []
        if entry.get("strategy") not in pagespeed.STRATEGIES:
            wrong.append(f"strategy is {entry.get('strategy')!r}. It must be mobile or desktop")
        if not is_number(entry.get("score")) or not 0 <= entry["score"] <= 100:
            wrong.append(f"score is {entry.get('score')!r}. It must be a number from 0 to 100")
        wrong += [f"{key} is {entry[key]!r}. It must be a number of 0 or more" for key in ("lcp_s", "cls", "tbt_ms")
                  if entry.get(key) is not None and (not is_number(entry[key]) or entry[key] < 0)]
        problems += [f"speed_by_hand, entry {n}: {text}" for text in wrong]
        if not wrong:
            runs.setdefault(entry["strategy"], []).append(entry)
    return {strategy: {"runs": len(runs[strategy]), **{key: median([r.get(key) for r in runs[strategy]]) for key in ("score", "lcp_s", "cls", "tbt_ms")}}
            for strategy in pagespeed.STRATEGIES if strategy in runs}


def look_actions(looks: list[dict]) -> list[str]:
    return [text_in(a.get("text")) for look in looks for a in look["actions"]]


def look_text(looks: list[dict]) -> str:
    return " ".join([look[key] for look in looks for key in ("first_screen_text", "covered_text")] + look_actions(looks))


def under_a_cover(quote: str, looks: list[dict]) -> str:
    """Where a quote that is not seen on any first screen lies under something fixed, or nothing."""
    look = next((look for look in looks if stands_in(quote, look["covered_text"])), None)
    if look is None:
        return ""
    cover = max((c for c in look["covering"] if text_in(c.get("text"))), key=lambda c: c["width_px"] * c["height_px"], default=None)
    cover = quoted(cut(text_in(cover["text"]), 60)) if cover else "something fixed to the screen"
    return f"\"{cut(quote, 120)}\" lies under {cover} on the {look['device']}, so the visitor does not see it"


def read_judgments(raw: dict, page: dict, checks: dict[str, dict], looks: list[dict], problems: list[str]) -> tuple[dict, set[str]]:
    """({id: judgment}, ids without a usable verdict)."""
    everything = f"{quotable_text(page)} {look_text(looks)}"
    screens = [look["first_screen_text"] for look in looks] or [top_text(page)]
    given, met = {}, set()
    for entry in entries_of(raw, "judgments", problems):
        name, verdict = entry.get("id"), entry.get("verdict")
        if name not in JUDGED_IDS:
            problems.append(f"judgments: there is no question {name!r}")
            continue
        if name in met:
            problems.append(f"{name}: it is there twice. Keep one")
            continue
        met.add(name)
        if checks[name]["state"] == NA:
            if verdict:
                problems.append(f"{name}: it does not apply to this page ({checks[name]['value']}). Take the entry out")
            continue
        if verdict not in VERDICTS:
            problems.append(f"{name}: verdict is {verdict!r}. It must be pass, fail or not_checked")
            continue
        quotes = entry.get("quotes", [])
        if not isinstance(quotes, list) or not all(isinstance(q, str) for q in quotes):
            problems.append(f"{name}: quotes must be a list of texts")
            quotes = []
        quotes = [q for q in map(collapse, quotes) if q]
        there = [q for q in quotes if stands_in(q, everything)]
        problems += [f"{name}: \"{cut(q, 120)}\" does not stand on the page. Copy the words as they are" for q in quotes if q not in there]
        if verdict == PASS and not quotes and name not in NO_QUOTE_CHECKS:
            problems.append(f"{name}: a pass needs the page's own words under quotes")
        unseen = [q for q in there if not any(stands_in(q, s) for s in screens)] if verdict == PASS and name in FIRST_SCREEN_CHECKS else []
        covered = [text for text in (under_a_cover(q, looks) for q in unseen) if text]
        problems += [f"{name}: {text}. Quote words that can be seen, or change the verdict" for text in covered]
        if unseen and unseen == there and not covered:
            problems.append(f"{name}: no quote stands on the first screen{'' if looks else ' (the estimate from the HTML)'}. Quote words from there, or "
                            "change the verdict")
        if (verdict != PASS or name == "J10") and not words_enough(entry.get("why")):
            problems.append(f"{name}: {'a pass' if verdict == PASS else verdict} needs a why of at least {REASON_MIN_WORDS} words")
        if name == "J12" and verdict != NOT_CHECKED and not looks:
            problems.append("J12: without a look nobody can tell what covers the page. Add a look, or set not_checked")
        given[name] = {"verdict": verdict, "quotes": quotes, "why": text_in(entry.get("why"))}
    needed = [name for name in JUDGED_IDS if checks[name]["state"] != NA]
    problems += [f"{name}: missing. Every question needs a verdict" for name in needed if name not in met]
    return given, {name for name in needed if name not in given}


# -- what finalize works out -------------------------------------------------

def seen_action(look: dict, main_action: str) -> dict | None:
    """The main action on one look: the best place of its text, with what lies over it.

    A fixed element that holds the button's own words, such as a bar with the button in it, does not lie over the button.
    """
    def lies_under(a: dict, c: dict) -> bool:
        x, y = a["left_px"] + a["width_px"] / 2, a["top_px"] + a["height_px"] / 2
        return (c["left_px"] <= x <= c["left_px"] + c["width_px"] and c["top_px"] <= y <= c["top_px"] + c["height_px"]
                and not stands_in(main_action, text_in(c.get("text"))))
    # A top far above the page is a link that is kept off the screen on purpose.
    found = [{**a, "first_screen": a["top_px"] < look["height"], "over": next((c for c in look["covering"] if lies_under(a, c)), None)}
             for a in look["actions"] if plain(text_in(a.get("text"))) == plain(main_action) and a["top_px"] + a["height_px"] > 0]
    return min(found, key=lambda a: (not a["first_screen"], a["over"] is not None, a["top_px"]), default=None)


def places_of(page: dict, main_action: str) -> list[dict]:
    return [a for a in page["actions"] + page["links"] if main_action and plain(a["text"]) == plain(main_action)]


def place_of(page: dict, main_action: str) -> dict | None:
    """The named main action in the HTML: the first place its words stand on a link or button, a notice last."""
    return min(places_of(page, main_action), key=lambda a: (a["region"] == NOTICE, a["words_before"], a["region"] != BODY), default=None)


def marked_as_button(page: dict, main_action: str, measured: dict) -> dict:
    """A1 for the named main action."""
    if not any(a["marked"] for a in places_of(page, main_action)):
        return result(FAIL, f"the main action {quoted(main_action)} is a plain link, not marked up as a button")
    if measured["state"] == PASS:
        return result(PASS, measured["value"])
    return result(PASS, f"the main action {quoted(main_action)} is marked up as a button")


def main_target(page: dict, action: dict, measured: dict) -> dict:
    """A3, which says nothing good of the calls to action while the address of the main one was not asked for."""
    kept, target = result(measured["state"], measured["value"], measured["items"], measured["where"]), action["target"] or ""
    if page["targets"] is None or not target.startswith("http") or target in (page["url"], page["final_url"]):
        return kept
    entry = next((t for t in page["targets"] if t["url"] == target), None)
    if entry and entry["checked"]:
        return kept
    shown = f"the main action {show_action(action, page)}"
    if entry:
        why = f"{shown} was not asked for: {entry['why']}"
    else:
        why = (f"{shown} {'' if action['marked'] else 'is a plain link and its address '}was not asked for. Measure again with --action "
               f"{quoted(action['text'])}")
    # A button that is known to lead to an error stays a failed check.
    return {**kept, "value": f"{measured['value']}. Also, {why}"} if measured["state"] == FAIL else result(NOT_CHECKED, why)


def early_result(looks: list[dict], main_action: str, where: int | None) -> dict:
    """A2 from the looks."""
    lines, good = [], True
    for look in looks:
        spot = seen_action(look, main_action)
        if spot is None:
            text = "the action is not on the page at this size"
        else:
            text = f"starts at {spot['top_px']} px, and the first screen ends at {look['height']} px"
            if spot["over"]:
                text += f". It lies under {quoted(cut(text_in(spot['over'].get('text')), 60))}"
        good = good and spot is not None and spot["first_screen"] and spot["over"] is None
        lines.append(f"{look['device']}: {text}")
    return result(PASS if good else FAIL, f"{quoted(main_action)}. {'. '.join(lines)}", lines, where, SEEN)


def fits_phone(phone: dict) -> dict:
    """R12 from a phone look."""
    faults = []
    if phone["scale"] < FULL_SIZE:
        faults.append(f"the phone shows the page shrunk to {phone['scale']:.0%}")
    if not is_number(phone.get("page_width")):
        return result(FAIL, faults[0]) if faults else result(NOT_CHECKED, "the look holds no page_width")
    if phone["page_width"] > phone["width"] + 1:
        faults.append(f"the page scrolls sideways: it is {phone['page_width']} px wide on a screen of {phone['width']} px")
    return result(FAIL, ". ".join(faults), faults) if faults else result(PASS, f"{phone['page_width']} px wide on a screen of {phone['width']} px")


def big_enough(phone: dict, main_action: str) -> dict:
    """A8 from a phone look, in pixels as the phone shows them."""
    spot = seen_action(phone, main_action) if main_action else None
    if spot is None:
        return result(NOT_CHECKED, "the main action is not on the page at phone size")
    width, height = (round(spot[key] * phone["scale"], 1) for key in ("width_px", "height_px"))
    shrunk = f", with the page shrunk to {phone['scale']:.0%}" if phone["scale"] < FULL_SIZE else ""
    return result(FAIL if min(width, height) < TARGET_PX else PASS, f"{quoted(main_action)} is {width:g} by {height:g} px{shrunk}")


def settle_checks(page: dict, checks: list[dict], given: dict, looks: list[dict], by_hand: dict, main_action: str, kind) -> list[dict]:
    """The checks with every verdict in: the agent's, what the looks show, and what follows from both."""
    settled = {c["id"]: dict(c) for c in checks}

    def settle(name: str, got: dict) -> None:
        settled[name].update(got if got["where"] is not None else {**got, "where": settled[name]["where"]})
    for name, judgment in given.items():
        value = ". ".join(filter(None, ("; ".join(map(quoted, judgment["quotes"])), judgment["why"])))
        if name == "J12" and not value:
            value = f"looked at on {' and '.join(look['device'] for look in looks)}"
        settle(name, result(judgment["verdict"], value, judgment["quotes"]))
    named_one = place_of(page, main_action)
    where = named_one["words_before"] if named_one else None
    settled["J6"]["where"] = settled["J6"]["where"] if where is None else where
    if looks and main_action:
        settle("A2", early_result(looks, main_action, where))
    elif named_one:
        settle("A2", early_in_html(named_one, page, "the main action"))
    if named_one:
        settle("A1", marked_as_button(page, main_action, settled["A1"]))
        settle("A3", main_target(page, named_one, settled["A3"]))
    for phone in (look for look in looks if look["device"] == "phone"):
        settle("R12", fits_phone(phone))
        settle("A8", {**big_enough(phone, main_action), "where": where})
    settled["A7"]["state"] = INFO if kind != CAMPAIGN else FAIL if menu_links(page) else PASS
    settled["A7"]["value"] += {CAMPAIGN: ". Made for a campaign", SITE_PAGE: ". A page of the site"}[kind] if kind in (CAMPAIGN, SITE_PAGE) else ""
    if by_hand and not (page["speed"] and page["speed"]["lab"]):
        settle("S7", lab_result(by_hand, True))
    proof = [settled[name] for name in ("J7", "J8", "J9")]
    states = [c["state"] for c in proof]
    settle("P2", result(PASS if PASS in states else FAIL if set(states) == {FAIL} else NOT_CHECKED,
                        "; ".join(f"{c['title']}: {state_word(c['state'])}" for c in proof)))
    return [settled[c["id"]] for c in checks]


# -- rewrites, fixes and what was left out -------------------------------------

def failed_names(value, name: str, checks: dict[str, dict], unsure: set[str], problems: list[str], states=(FAIL,)) -> list[str]:
    """The ids of failed checks in a list, or of checks in one of the states given. Every other entry is a problem."""
    if not isinstance(value, list) or not value:
        problems.append(f"{name}: name at least one failed check")
        return []
    good = []
    for entry in value:
        if not isinstance(entry, str) or entry not in checks:
            problems.append(f"{name}: there is no check {entry!r}")
        elif checks[entry]["state"] in states or entry in unsure:
            good.append(entry)
        else:
            problems.append(f"{name}: {entry} did not fail on this page (it is {state_word(checks[entry]['state'])})")
    return list(dict.fromkeys(good))


def stands_as(current: str, element: str, page: dict, looks: list[dict]) -> bool:
    if stands_there(current, element, places_for(page)):
        return True
    if element == "button":
        return plain(current) in map(plain, look_actions(looks))
    return element == "subheadline" and any(stands_in(current, look[key]) for look in looks for key in ("first_screen_text", "covered_text"))


def option_problems(options: list[str], current: str, element, known_figures: set[str], known_text: str, inputs: dict) -> list[str]:
    """What is wrong with the options of one rewrite."""
    found, seen = [], {plain(current): "the present words"}
    for n, option in enumerate(options, 1):
        if not option:
            found.append(f"option {n}: it is empty")
            continue
        if plain(option) in seen:
            found.append(f"option {n}: \"{option}\" is the same as {seen[plain(option)]}")
        seen.setdefault(plain(option), f"option {n}")
        invented = sorted(figures_of(option) - known_figures)
        if invented:
            found.append(f"option {n}: the figure {', '.join(invented)} stands neither on the page nor in the facts the user gave, and not in the "
                         "promise or the offer. Take it out, or ask the user and add it to --facts")
        found += [f"option {n}: the quotation \"{cut(words, 80)}\" stands neither on the page nor in the facts the user gave. Never write one yourself"
                  for words in QUOTED_RE.findall(option) if count(words) >= QUOTE_MIN_WORDS and not stands_in(words, known_text)]
        if PLACEHOLDER_RE.search(option):
            found.append(f"option {n}: it holds a placeholder. Write the words out")
        if element in ("button", "form_button") and says_nothing(option, inputs):
            found.append(f"option {n}: \"{option}\" does not say what happens")
    return found


def backed_figures(page: dict, looks: list[dict], inputs: dict) -> set[str]:
    """The figures of the page and of the facts the user confirmed."""
    return page_figures(page) | figures_of(look_text(looks)) | figures_of("\n".join(inputs["facts"]))


def borrowed_figures(page: dict, inputs: dict) -> dict[str, str]:
    """The figures of the offer and of what sent the visitor, each with where it comes from. Nobody has confirmed them for the page."""
    found = {figure: "the ad or the offer" for figure in figures_of(inputs["offer"])}
    for promise in promises_for(page, inputs):
        kind = promise["kind"] if promise["kind"] in PROMISE_KINDS else "ad"
        found.update({figure: f"the {kind} or the offer" for figure in figures_of(promise["text"])})
    return found


def read_rewrites(raw: dict, page: dict, checks: dict[str, dict], unsure: set[str], looks: list[dict], inputs: dict, problems: list[str]) -> list[dict]:
    known_text = f"{quotable_text(page)} {look_text(looks)} {' '.join(inputs['facts'])}"
    known_figures = backed_figures(page, looks, inputs) | set(borrowed_figures(page, inputs))
    what = {"headline": "the h1", "subheadline": "a line of the top", "button": "the text of a button or link", "form_button": "the button of a form"}
    rewrites, met = [], set()
    for n, entry in enumerate(entries_of(raw, "rewrites", problems), 1):
        name, element, current = text_in(entry.get("id")), entry.get("element"), text_in(entry.get("current"))
        if not name:
            name = f"rewrites, entry {n}"
            problems.append(f"{name}: it needs an id, such as r{n}")
        elif name in met:
            problems.append(f"{name}: the id is there twice")
        met.add(name)
        if element not in ELEMENTS:
            problems.append(f"{name}: element is {element!r}. It must be {', '.join(ELEMENTS)}")
        elif not stands_as(current, element, page, looks):
            hint = (". The page has no h1, so leave current empty for a new headline, or use subheadline for a line of the top"
                    if element == "headline" and not page["h1"] else "")
            problems.append(f"{name}: \"{cut(current, 120)}\" is not {what[element]} on this page. Copy it as it stands{hint}")
        options = [text_in(o) for o in entry["options"]] if isinstance(entry.get("options"), list) else []
        if len(options) != REWRITE_OPTIONS:
            problems.append(f"{name}: it needs {REWRITE_OPTIONS} options and has {len(options)}")
        problems += [f"{name}, {text}" for text in option_problems(options, current, element, known_figures, known_text, inputs)]
        answers = failed_names(entry.get("answers"), f"{name}, answers", checks, unsure, problems)
        rewrites.append({"id": name, "element": element, "current": current, "options": options, "answers": answers})
    return rewrites


def read_fixes(raw: dict, checks: dict[str, dict], unsure: set[str], problems: list[str]) -> list[dict]:
    entries, fixes, held = entries_of(raw, "fixes", problems), [], {}
    if len(entries) > MAX_FIXES:
        problems.append(f"fixes: {len(entries)} are too many. Keep the {MAX_FIXES} that matter most, and put the rest under left_out")
    ranks = [entry.get("rank") for entry in entries]
    if not all(isinstance(r, int) and not isinstance(r, bool) for r in ranks) or sorted(ranks) != list(range(1, len(ranks) + 1)):
        problems.append(f"fixes: the ranks are {', '.join(map(str, ranks))}. They must run 1, 2, 3 without a gap")
        ranks = list(range(1, len(entries) + 1))
    for rank, entry in sorted(zip(ranks, entries), key=lambda pair: pair[0]):
        name, what = f"fix {rank}", text_in(entry.get("what"))
        if not words_enough(what):
            problems.append(f"{name}: say what to change in at least {REASON_MIN_WORDS} words")
        if PLACEHOLDER_RE.search(what):
            problems.append(f"{name}: it holds a placeholder. Write the words out")
        names = failed_names(entry.get("checks"), f"{name}, checks", checks, unsure, problems, (FAIL, INFO))
        problems += [f"{name}: {check} is in {held[check]} already. Put it in one fix" for check in names if check in held]
        held.update({check: name for check in names if check not in held})
        if entry.get("effort") not in EFFORTS:
            problems.append(f"{name}: effort is {entry.get('effort')!r}. It must be {', '.join(EFFORTS)}")
        if entry.get("who") not in WHO + (None, ""):
            problems.append(f"{name}: who is {entry['who']!r}. It must be {', '.join(WHO)}, or be left out")
        fixes.append({"rank": rank, "what": what, "checks": names, "effort": entry.get("effort"), "who": entry.get("who") or ""})
    return fixes


def read_left_out(raw: dict, checks: dict[str, dict], unsure: set[str], problems: list[str]) -> list[dict]:
    left = []
    for entry in entries_of(raw, "left_out", problems):
        for name in failed_names([entry.get("check")], "left_out", checks, unsure, problems):
            if not words_enough(entry.get("why")):
                problems.append(f"left_out, {name}: it needs a why of at least {REASON_MIN_WORDS} words")
            left.append({"check": name, "why": text_in(entry.get("why"))})
    return left


def not_dealt_with(checks: list[dict], rewrites: list[dict], fixes: list[dict], left: list[dict]) -> list[str]:
    """Failed checks that the audit passes over in silence."""
    problems = []
    excused, fixed = {entry["check"] for entry in left}, {name for f in fixes for name in f["checks"]}
    answered = {name for r in rewrites for name in r["answers"]}
    for check in failed(checks):
        name, title = check["id"], check["title"]
        if name in excused:
            continue
        if name in WORDING_CHECKS and name not in answered:
            problems.append(f"{name} failed on its wording (\"{title}\"). Give a rewrite that answers it, or put it under left_out with the reason")
        if check["weight"] != MINOR and name not in fixed:
            problems.append(f"{name} failed ({check['weight']}, \"{title}\"). Put it in a fix, or under left_out with the reason")
    return problems


def read_audit_page(raw: dict, page: dict, checks: list[dict], inputs: dict) -> tuple[dict, list[str]]:
    """(the audited page, what is wrong with its entry)."""
    problems: list[str] = []
    audited = {**{key: page[key] for key in ("page", "url", "final_url", "read", "why_not_read")}, "h1": page.get("h1", []), "kind_of_page": "",
               "main_action": "", "looks": [], "judgments": {}, "checks": checks, "rewrites": [], "fixes": [], "left_out": [], "cautions": []}
    if not page["read"]:                            # it needs no entry, and may have a fix
        by_id = {c["id"]: c for c in checks}
        audited.update(fixes=read_fixes(raw, by_id, set(), problems), left_out=read_left_out(raw, by_id, set(), problems),
                       cautions=[f"The page was not read ({page['why_not_read']}), so nothing is said about it"])
        return audited, problems
    kind, looks, main_action = raw.get("kind_of_page"), read_looks(raw, problems), text_in(raw.get("main_action"))
    if kind not in (CAMPAIGN, SITE_PAGE):
        problems.append(f"kind_of_page is {kind!r}. It must be {CAMPAIGN} (made for one source of visitors) or {SITE_PAGE} (a page of the site)")
    texts = [a["text"] for a in page["actions"] + page["links"]] + look_actions(looks)
    if not main_action and texts:
        problems.append("main_action is empty. Copy the text of the page's main call to action")
    elif main_action and plain(main_action) not in map(plain, texts):
        problems.append(f"main_action \"{cut(main_action, 120)}\" stands on no link or button of the page. Copy the text as it stands")
    by_hand = read_speed_by_hand(raw, problems)
    given, unsure = read_judgments(raw, page, {c["id"]: c for c in checks}, looks, problems)
    settled = settle_checks(page, checks, given, looks, by_hand, main_action, kind)
    unsure |= {"P2"} if unsure & {"J7", "J8", "J9"} else set()
    by_id = {c["id"]: c for c in settled}
    audited.update(kind_of_page=kind, main_action=main_action, looks=looks, judgments=given, checks=settled,
                   rewrites=read_rewrites(raw, page, by_id, unsure, looks, inputs, problems), fixes=read_fixes(raw, by_id, unsure, problems),
                   left_out=read_left_out(raw, by_id, unsure, problems))
    problems += not_dealt_with(settled, audited["rewrites"], audited["fixes"], audited["left_out"])
    audited["cautions"] = cautions_for(audited, page, by_hand, inputs)
    return audited, problems


def cautions_for(audited: dict, page: dict, by_hand: dict, inputs: dict) -> list[str]:
    """What to look at once more. The file is accepted all the same."""
    found, checks, looks, fixes = [], {c["id"]: c for c in audited["checks"]}, audited["looks"], audited["fixes"]
    weights = {f["rank"]: {checks[name]["weight"] for name in f["checks"]} for f in fixes}
    blockers = [rank for rank in weights if BLOCKER in weights[rank]]
    found += [f"Fix {rank} holds only minor checks and stands above fix {max(blockers)}, which holds a blocker" for rank in weights
              if weights[rank] == {MINOR} and blockers and max(blockers) > rank]
    if not looks:
        found.append("The page was not looked at in a browser, so what is said about its first screen is an estimate")
    elif len(looks) == 1:
        found.append(f"The page was looked at on a {looks[0]['device']} only")
    in_html = f"{quotable_text(page)} {page['hidden_text']}"
    for look in looks:
        lines = [line for line in dict.fromkeys(map(collapse, look["first_screen_text"].split("\n"))) if count(line) and not stands_in(line, in_html)]
        if lines:
            found.append(f"{many(len(lines), 'line')} of the first screen ({look['device']}) {verb(len(lines), 'does', 'do')} not stand in the HTML that was "
                         f"read: {'; '.join(quoted(cut(line, 80)) for line in lines[:2])}. A script adds such lines, so this tool's own reading of the "
                         "page is incomplete")
        if checks["J12"]["state"] == PASS:
            found += [f"J12 is a pass, and on the {look['device']} something fixed ({quoted(cut(text_in(c.get('text')), 60))}) covers {c['share']:.0%} "
                      "of the screen. A notice the law requires is exempt" for c in look["covering"] if is_number(c.get("share")) and c["share"] >= COVER_SHARE]
    backed, borrowed = backed_figures(page, looks, inputs), borrowed_figures(page, inputs)
    for rewrite in audited["rewrites"]:
        found += [f"{rewrite['id']}: the figure {figure} comes from {borrowed[figure]}, not from the page or the facts. Ask the user whether it still "
                  "stands" for figure in sorted(figures_of("\n".join(rewrite["options"])) - backed) if figure in borrowed]
        limit = {"headline": HEADLINE_MAX_WORDS, "button": BUTTON_MAX_WORDS, "form_button": BUTTON_MAX_WORDS}.get(rewrite["element"], math.inf)
        found += [f"{rewrite['id']}, option {n} has {count(option)} words, more than {limit} by a rule of thumb"
                  for n, option in enumerate(rewrite["options"], 1) if count(option) > limit]
    found += [f"{name} is a pass that rests on a quote of fewer than {SHORT_QUOTE_WORDS} words" for name, j in audited["judgments"].items()
              if name in SHORT_QUOTE_CHECKS and j["verdict"] == PASS and j["quotes"] and max(map(count, j["quotes"])) < SHORT_QUOTE_WORDS]
    if by_hand and page["speed"] and page["speed"]["lab"]:
        found.append("The speed figures typed in by hand were not used, because this run has its own")
    dealt = {name for f in fixes for name in f["checks"]} | {entry["check"] for entry in audited["left_out"]}
    minor = [c["id"] for c in failed(audited["checks"]) if c["weight"] == MINOR and c["id"] not in dealt]
    if minor:
        found.append(f"{many(len(minor), 'failed minor check')} {verb(len(minor), 'is', 'are')} in no fix and not left out: {', '.join(minor)}")
    return found


def check_audit(audit: dict, pages: list[dict], checks: dict[int, list[dict]], inputs: dict) -> tuple[list[dict], list[str]]:
    """(the audited pages, every problem of the file)."""
    if not isinstance(audit.get("pages"), list):
        return [], ["the file needs a \"pages\" list, as measure wrote it"]
    by_number, given, problems, audited = {p["page"]: p for p in pages}, {}, [], []
    for n, raw in enumerate(audit["pages"], 1):
        number = raw.get("page") if isinstance(raw, dict) else None
        if not isinstance(number, int) or number not in by_number or raw.get("url") != by_number[number]["url"]:
            problems.append(f"entry {n} of pages: the measurement holds no such page. Keep page and url as measure wrote them")
        elif number in given:
            problems.append(f"page {number}: it is there twice. Keep one")
        else:
            given[number] = raw
    for page in pages:
        if page["page"] not in given and page["read"]:
            problems.append(f"page {page['page']}: missing. Every page that was read needs an entry ({page['url']})")
            continue
        entry, found = read_audit_page(given.get(page["page"], {}), page, checks[page["page"]], inputs)
        audited.append(entry)
        problems += [f"page {page['page']}, {text}" for text in found]
    return audited, problems


# ---------------------------------------------------------------------------
# Step 2: the finished audit
# ---------------------------------------------------------------------------

def audited_page_lines(page: dict) -> list[str]:
    """One page in 04_summary.md."""
    lines = [f"## Page {page['page']}: {page['url']}", ""]
    fixes = md_table(["Rank", "What to change", "Checks", "Effort", "Who"], [
        [f["rank"], f["what"], ", ".join(f["checks"]), f["effort"], f["who"]] for f in page["fixes"]]) if page["fixes"] else ["None."]
    if not page["read"]:
        return lines + [f"Not read: {page['why_not_read']}.", "", "### Fixes, in order", ""] + fixes + [""]
    checks = {c["id"]: c for c in page["checks"]}
    looked = " and ".join(look["device"] for look in page["looks"])
    lines += [f"- Kind of page: {'made for a campaign' if page['kind_of_page'] == CAMPAIGN else 'a page of the site'}",
              f"- Main action: {md(quoted(page['main_action']))}", f"- Main heading: {md('; '.join(map(quoted, page['h1'])) or 'none')}",
              f"- First screen: {'seen on ' + looked if looked else 'an estimate from the HTML, not looked at in a browser'}"]
    lines += [f"- Search engines: {md(', '.join(checks['R11']['items']))}"] if checks["R11"]["items"] else []
    lines += ["", "### The first screen", ""]
    lines += md_table(["Question", "Verdict", "The page's words, and why"], [
        [checks[name]["title"], state_word(checks[name]["state"]), checks[name]["value"]] for name in FIRST_SCREEN_CHECKS])
    lines += ["", "### Fixes, in order", ""] + fixes + ["", "### Rewrites to test", ""]
    for r in page["rewrites"]:
        present = quoted(r["current"]) if r["current"] else NO_HEADING
        lines.append(f"- {r['id']}, {r['element'].replace('_', ' ')}, now {md(present)}. Answers {', '.join(r['answers'])}.")
        lines += [f"  {n}. {md(option)}" for n, option in enumerate(r["options"], 1)]
    lines += [] if page["rewrites"] else ["None."]
    unchecked = [check_line(c) for c in page["checks"] if c["state"] == NOT_CHECKED]
    for heading, entries in (("Left out, and why", [f"- {e['check']} {checks[e['check']]['title']}: {md(e['why'])}" for e in page["left_out"]]),
                             ("Not checked", unchecked)):
        lines += ["", f"### {heading}", ""] + entries if entries else []
    return lines + [""]


def caution_lines(pages: list[dict]) -> list[str]:
    return [f"- Page {page['page']}: {md(caution)}." for page in pages for caution in page["cautions"]]


def summary_markdown(s: dict) -> str:
    start, counts, cautions = s["start_with"], s["counts"], caution_lines(s["pages"])
    lines = ["# Landing page audit: summary", "",
             f"Start with this fix: {md(start['what'])} (page {start['page']}, {start['url']}; {', '.join(start['checks'])})" if start else
             "Start with this fix: none, because no fix was listed", "", DATA_LINE, ""]
    for page in s["pages"]:
        lines += audited_page_lines(page)
    lines += ["## Check before you send this", ""] + cautions + [""] if cautions else []
    lines += figures_lines(s["figures"]) + change_lines(s["previous"], s["changes"], False)
    lines += ["## Counts", "", f"- Pages: {counts['pages']}", "- Checks: " + ", ".join(f"{state_word(k)} {n}" for k, n in counts["checks"].items()),
              f"- Fixes: {counts['fixes']}", f"- Rewrites: {counts['rewrites']}", f"- Cautions: {counts['cautions']}", "", "## Limits", ""]
    return "\n".join(lines + [f"- {limit}" for limit in LIMITS]) + "\n"


def sheet_rows(pages: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """The rows of checks.csv, rewrites.csv and fixes.csv."""
    checks, rewrites, fixes = [], [], []
    for page in pages:
        place = {"page": page["page"], "url": page["url"]}
        ranks = {name: f["rank"] for f in page["fixes"] for name in f["checks"]}
        rest = sorted((c for c in page["checks"] if c["state"] != FAIL), key=lambda c: STATES.index(c["state"]))
        checks += [{**place, **c, "check": c["title"], "fix_rank": ranks.get(c["id"])} for c in failed(page["checks"]) + rest]
        rewrites += [{**place, **r, "current": present_words(r), **{f"option_{n}": o for n, o in enumerate(r["options"], 1)}} for r in page["rewrites"]]
        fixes += [{**place, **f} for f in page["fixes"]]
    return checks, rewrites, fixes


def load_audit(path: str, mark: str) -> dict:
    """The audit file, when it belongs to the measurement in the folder."""
    audit = load_json(path, "Correct the file, or run measure again for a blank one.")
    if not isinstance(audit, dict) or audit.get("tool") != TOOL:
        raise InputProblem(f"{path} is not an audit file of this tool. Fill in the {AUDIT_FILE} that measure wrote.")
    if audit.get("fingerprint") != mark:
        raise InputProblem(f"{path} belongs to another measurement: its fingerprint is not that of {PAGES_FILE}. Carry your work over to the file "
                           f"this measurement wrote ({AUDIT_FILE} or {NEW_AUDIT_FILE}).")
    return audit


def cmd_finalize(args, now) -> int:
    today = day(args.today, now().date())
    measured, data = load_step(args.out, PAGES_FILE, "measure"), load_step(args.out, CHECKS_FILE, "measure")
    path = args.audit or os.path.join(args.out, AUDIT_FILE)
    audit = load_audit(path, measured["meta"]["fingerprint"])
    pages, inputs, earlier = measured["pages"], data["inputs"], data["previous"]
    audited, problems = check_audit(audit, pages, {p["page"]: p["checks"] for p in data["pages"]}, inputs)
    if problems:
        raise InputProblem(f"{path} was not accepted, and nothing was written. {many(len(problems), 'problem')}:\n" + "\n".join(f"- {p}." for p in problems))
    changes = read_changes(earlier, pages, {p["page"]: p["checks"] for p in audited}, {p["page"]: p["main_action"] for p in audited}) if earlier else None
    first = next((p for p in audited if p["fixes"]), None)
    states = Counter(c["state"] for p in audited for c in p["checks"])
    checks, rewrites, fixes = sheet_rows(audited)
    summary = {
        "tool": TOOL, "version": VERSION, "today": today.isoformat(), "measured_on": data["today"], "fingerprint": audit["fingerprint"],
        "inputs": inputs, "start_with": {"page": first["page"], "url": first["url"], **first["fixes"][0]} if first else None,
        "pages": audited, "figures": inputs["figures"], "previous": earlier, "changes": changes,
        "counts": {"pages": len(audited), "checks": {s: states[s] for s in STATES if states[s]}, "fixes": len(fixes), "rewrites": len(rewrites),
                   "cautions": sum(len(p["cautions"]) for p in audited)}, "limits": LIMITS}
    saved = [SUMMARY_FILE, SUMMARY_MD, CHECKS_CSV, REWRITES_CSV, FIXES_CSV] + ([CHANGES_CSV] if earlier else [])
    save_text(os.path.join(args.out, SUMMARY_FILE), json_text(summary))
    save_text(os.path.join(args.out, SUMMARY_MD), summary_markdown(summary))
    for name, rows, columns in ((CHECKS_CSV, checks, CHECK_COLUMNS), (REWRITES_CSV, rewrites, REWRITE_COLUMNS), (FIXES_CSV, fixes, FIX_COLUMNS),
                                (CHANGES_CSV, changes, CHANGE_COLUMNS)):
        if rows is not None:
            save_csv(os.path.join(args.out, name), rows, columns)

    print(f"{many(len(audited), 'page')}, {many(len(fixes), 'fix', 'fixes')}, {many(len(rewrites), 'rewrite')}. Failed checks: {states[FAIL]}.")
    cautions = caution_lines(audited)
    if cautions:
        print("\n".join(["Check before you send this:"] + cautions))
    print("Saved: " + ", ".join(os.path.join(args.out, name) for name in saved))
    return 0


def cover_words(look: dict) -> str:
    covers = [f"{quoted(cut(text_in(c.get('text')), 60))} covers {c['share']:.0%} of the screen" if is_number(c.get("share")) else
              f"{quoted(cut(text_in(c.get('text')), 60))} covers a part of the screen" for c in look["covering"]]
    return "; ".join(covers) or "nothing covers the screen"


def cmd_look(args) -> int:
    """Put one answer of the look script into the audit file."""
    path, measured = os.path.join(args.out, AUDIT_FILE), load_step(args.out, PAGES_FILE, "measure")
    audit = load_audit(path, measured["meta"]["fingerprint"])
    page = next((p for p in measured["pages"] if p["page"] == args.page), None)
    if page is None:
        raise InputProblem(f"There is no page {args.page}. The measurement holds {many(len(measured['pages']), 'page')}, counted from 1.")
    if not page["read"]:
        raise InputProblem(f"Page {args.page} was not read ({page['why_not_read']}), so there is nothing to compare a look with.")
    entries = audit.get("pages") if isinstance(audit.get("pages"), list) else []
    entry = next((e for e in entries if isinstance(e, dict) and e.get("page") == args.page), None)
    if entry is None or not isinstance(entry.setdefault("looks", []), list):
        raise InputProblem(f"{path} has no usable entry for page {args.page}. Put it back as measure wrote it.")
    answer, problems = parsed_look(sys.stdin.read() if args.file == "-" else read_text(args.file)), []
    if answer is None:
        raise InputProblem("The look was not saved: what was given is not valid JSON. Run the script of references/look.md again and pass on its whole answer.")
    look = read_look({"look": answer}, "the look", problems)
    if look and PHONE_MAX_WIDTH < shown_width(look) < COMPUTER_MIN_WIDTH:
        problems.append(f"the look: its screen is {shown_width(look)} pixels wide. A phone has {PHONE_MAX_WIDTH} at most and a computer "
                        f"{COMPUTER_MIN_WIDTH} at least. Set the size by hand and look again")
    elif look:
        device = "phone" if shown_width(look) <= PHONE_MAX_WIDTH else "computer"
        new = {"device": device, "look": answer, "note": collapse(args.note)}
        read_looks({"looks": [new]}, problems)
    if problems:
        raise InputProblem("The look was not saved. " + " ".join(f"{text[0].upper()}{text[1:]}." for text in problems))
    same = [n for n, e in enumerate(entry["looks"]) if isinstance(e, dict) and e.get("device") == device]
    entry["looks"] = [e for n, e in enumerate(entry["looks"]) if n not in same]
    entry["looks"].insert(same[0] if same else len(entry["looks"]), new)
    save_text(path, json_text(audit))
    shrunk = f" at {look['scale']:.0%}" if look["scale"] < FULL_SIZE else ""
    print(f"Page {args.page}, {device} look {'replaced' if same else 'saved'}: {look['width']} by {look['height']}{shrunk}, "
          f"{many(len(look['actions']), 'action')}, {cover_words(look)}.")
    return 0


def cmd_rate(args) -> int:
    if (args.visits_b is None) != (args.conversions_b is None):
        raise InputProblem("Give --visits-b and --conversions-b together, or neither.")
    if args.split and args.visits_b is None:
        raise InputProblem("--split says how two groups were made. Give --visits-b and --conversions-b too.")
    checked_counts(args.visits, args.conversions, "The first count")
    rates = [rate_of("A", args.visits, args.conversions, args.split or "")]
    if args.visits_b is not None:
        checked_counts(args.visits_b, args.conversions_b, "The second count")
        rates.append(rate_of("B", args.visits_b, args.conversions_b, args.split or ""))
        rates.append(compare_rates(*rates))
    print("\n".join(r["text"] for r in rates))
    return 0


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def _number(kind, minimum, above: bool = False):
    """An argparse type: a finite number no smaller than `minimum`, or above it."""
    def convert(text: str):
        value = kind(text)
        if not math.isfinite(value) or value < minimum or (above and value == minimum):
            raise argparse.ArgumentTypeError(f"must be {'above ' if above else ''}{minimum}{'' if above else ' or more'}")
        return value
    convert.__name__ = "number"
    return convert


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Read one to five landing pages closely, and say what stands in a visitor's way.")
    commands = parser.add_subparsers(dest="command", required=True)
    measure = commands.add_parser("measure", help="read the pages, run the checks and write the file to fill in")
    measure.add_argument("--url", action="append", required=True, metavar="URL", help=f"a page to audit; repeat it for up to {MAX_PAGES}")
    measure.add_argument("--out", required=True, metavar="DIR", help="folder for this run")
    measure.add_argument("--offer", default="", metavar="TEXT", help="what is offered, in one line")
    measure.add_argument("--audience", default="", metavar="TEXT", help="who it is for, in one line")
    measure.add_argument("--goal", default="", metavar="TEXT", help="what counts as a conversion, such as \"books a demo\"")
    measure.add_argument("--promise", nargs="+", action="append", default=[], metavar="TEXT_OR_FILE",
                         help="what sent the visitor: \"ad: ...\", \"keyword: ...\", \"email: ...\", \"post: ...\", or a file with one in each line; "
                              "\" => URL\" at the end ties it to one page")
    measure.add_argument("--action", action="append", default=[], metavar="TEXT",
                         help="the text of a link or button that is a call to action though its markup does not show it; repeat it for more")
    measure.add_argument("--facts", metavar="FILE", help="confirmed facts, one in each line; rewrites may use their figures")
    measure.add_argument("--figures", metavar="FILE", help="CSV with url, label, visits, conversions and an optional split")
    measure.add_argument("--terms", metavar="FILE",
                         help="further words, as \"button: text\", \"proof: text\", \"trust: text\", \"stop: word\" or \"notice: word\"")
    measure.add_argument("--html", action="append", default=[], metavar="URL=FILE", help="read the HTML of a page from a saved file")
    measure.add_argument("--no-fetch", action="store_true", help="send no request at all; every page then needs --html")
    measure.add_argument("--speed", action="store_true", help="run Google's lab speed test; needs a free key in the environment")
    measure.add_argument("--speed-runs", type=_number(int, 1), default=SPEED_RUNS, help="runs for each page and strategy (default %(default)s)")
    measure.add_argument("--strategy", choices=("both",) + pagespeed.STRATEGIES, default="both", help="default %(default)s")
    measure.add_argument("--key-env", default="PAGESPEED_API_KEY", metavar="NAME", help="the environment variable with the key (default %(default)s)")
    measure.add_argument("--no-assets", dest="assets", action="store_false", help="do not ask for pictures, scripts and style sheets")
    measure.add_argument("--max-assets", type=_number(int, 1), default=MAX_ASSETS, help="most files asked for on one page (default %(default)s)")
    measure.add_argument("--no-targets", dest="targets", action="store_false", help="do not check where the calls to action lead")
    measure.add_argument("--delay", type=_number(float, 0), default=0.5, help="seconds between requests (default %(default)s)")
    measure.add_argument("--timeout", type=_number(float, 0, above=True), default=20.0, help="seconds to wait for an answer (default %(default)s)")
    measure.add_argument("--ignore-robots", action="store_true",
                         help="read pages that robots.txt blocks; use only on a site you own or have permission to test")
    measure.add_argument("--user-agent", default=USER_AGENT, metavar="STR", help="User-Agent header; its first word is matched against robots.txt")
    measure.add_argument("--previous", metavar="DIR", help="the folder of an earlier finished audit, to see what changed")
    measure.add_argument("--force", action="store_true", help="measure again in a folder that holds a measurement")
    look = commands.add_parser("look", help="put one answer of the look script into the audit file")
    look.add_argument("--out", required=True, metavar="DIR", help="the folder of this run")
    look.add_argument("--page", type=int, required=True, metavar="N", help="the number of the page")
    look.add_argument("--file", required=True, metavar="FILE", help="the answer of the script in look.md as it is; - reads standard input")
    look.add_argument("--note", default="", metavar="TEXT", help="what the screenshot shows and the script does not")
    finalize = commands.add_parser("finalize", help="check the filled audit file and write the fix list and the sheets")
    finalize.add_argument("--out", required=True, metavar="DIR", help="the folder of this run")
    finalize.add_argument("--audit", metavar="FILE", help=f"the filled audit (default: {AUDIT_FILE} in the folder)")
    for command in (measure, finalize):
        command.add_argument("--today", metavar="YYYY-MM-DD", help="the date to write into the files (default: today)")
    rate = commands.add_parser("rate", help="the range that fits a conversion rate, and whether a difference could be chance")
    rate.add_argument("--visits", type=int, required=True, metavar="N", help="visits that started on the page")
    rate.add_argument("--conversions", type=int, required=True, metavar="N", help="how many of them did what the page asks")
    rate.add_argument("--visits-b", type=int, metavar="N", help="visits of a second period or group")
    rate.add_argument("--conversions-b", type=int, metavar="N", help="conversions of a second period or group")
    rate.add_argument("--split", choices=("random",), help="visitors were split at random between the two, at the same time")
    return parser


def main(argv: list[str] | None = None, fetch=sitecrawl.http_fetch, sleep=time.sleep, now=sitecrawl.now_utc) -> int:
    args = build_parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")            # a page may hold signs the terminal cannot show
    try:
        if args.command == "rate":
            return cmd_rate(args)
        if args.command == "look":
            return cmd_look(args)
        return cmd_measure(args, fetch, sleep, now) if args.command == "measure" else cmd_finalize(args, now)
    except InputProblem as e:
        print(str(e), file=sys.stderr)
        return 2
    except OSError as e:
        print(f"Could not read or write {e.filename or 'a file'}: {e.strerror or e}.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
