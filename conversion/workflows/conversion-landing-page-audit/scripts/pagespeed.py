#!/usr/bin/env python3
"""A small client for the PageSpeed Insights API, version 5.

It asks Google to test one page at a time and keeps the figures the audit uses:
lab figures from Lighthouse, and real-user figures (Core Web Vitals) while the
API still sends them.

Written from Google's documentation as read on 2026-12-26 and tested against canned
answers only. It was not tried with a key. For that reason it reads defensively: a
field that is missing in an answer is recorded as None, and nothing is guessed.

The key is only ever placed in the request address. It is never printed, logged or
returned: every text that leaves this module goes through `redact`.

A shared module, not a tool of its own: the tools that test speed call it, and every
copy of this file must stay identical. Standard library only. Python 3.8+.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import sys
import time
from urllib.parse import quote, urlencode, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sitecrawl  # noqa: E402

ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"     # Google's get-started page
STRATEGIES = ("mobile", "desktop")
MAX_ANSWER_BYTES = 30 * 1024 * 1024     # this tool's own cap for one answer, which can hold screenshots
NETWORK_ERRORS_IN_A_ROW = 3             # rule of thumb: after this many the connection is taken to be down
MAX_MESSAGE_CHARS = 300                 # characters kept of an error message

LAB_AUDITS = ("largest-contentful-paint", "cumulative-layout-shift", "total-blocking-time",
              "first-contentful-paint", "speed-index")
# The three Core Web Vitals, found by a part of the metric's name: the documentation does not list the full names.
CORE_WEB_VITALS = {"LCP": "LARGEST_CONTENTFUL_PAINT", "INP": "INTERACTION_TO_NEXT_PAINT",
                   "CLS": "CUMULATIVE_LAYOUT_SHIFT"}
# Names that never lead to a public website.
PRIVATE_ENDINGS = (".local", ".test", ".localhost", ".internal")
KEY_PARAMETER_RE = re.compile(r"([?&]key=)[^&\s\"'<>\\]*", re.IGNORECASE)
# A refusal that every further call would meet too, whatever its status.
KEY_PROBLEM_RE = re.compile(r"\bapi[ _]key|\bhas not been used|\bis disabled|\bnot (?:been )?enabled|"
                            r"\bservice[ _]disabled", re.IGNORECASE)


def redact(text: str, key: str = "") -> str:
    """The text without the key, both as the `key` parameter of an address and on its own."""
    text = KEY_PARAMETER_RE.sub(r"\1[hidden]", str(text))
    for form in {key, quote(key, safe="")} - {""}:
        text = text.replace(form, "[hidden]")
    return text


def why_unreachable(url: str) -> str | None:
    """Why Google cannot reach this address from outside, or None when it looks public."""
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    if not host:
        return "it is not a web address"
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if host == "localhost" or host.endswith(PRIVATE_ENDINGS):
            return f"{host} is a local name"
        return None if "." in host else f"{host} has no dot, so it is a local name"
    return None if address.is_global else f"{host} is a private or local IP address"


def request_url(page_url: str, strategy: str, key: str) -> str:
    """The address of one API call. It holds the key: never print it."""
    return ENDPOINT + "?" + urlencode({"url": page_url, "strategy": strategy.upper(), "category": "PERFORMANCE",
                                       "key": key})


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _text(value) -> str | None:
    return value if isinstance(value, str) and value else None


def _experience(raw) -> dict:
    """Real-user figures: every metric the answer holds, under the name it has there."""
    raw = _dict(raw)
    metrics = {str(name): {"percentile": _number(_dict(m).get("percentile")), "category": _text(_dict(m).get("category"))}
               for name, m in _dict(raw.get("metrics")).items()}
    fallback = raw.get("origin_fallback")
    return {"id": _text(raw.get("id")), "metrics": metrics, "overall_category": _text(raw.get("overall_category")),
            "origin_fallback": fallback if isinstance(fallback, bool) else None}


def core_web_vitals(experience: dict) -> dict[str, dict]:
    """{"LCP": {"name", "percentile", "category"}, ...} for the Core Web Vitals that are present."""
    found = {}
    for short, part in CORE_WEB_VITALS.items():
        for name, metric in experience["metrics"].items():
            if part in name.upper():
                found[short] = {"name": name, **metric}
                break
    return found


def parse_response(data) -> dict:
    """The figures of one answer: `field` (the page), `origin` (the whole site) and `lab` (Lighthouse)."""
    data = _dict(data)
    lab = _dict(data.get("lighthouseResult"))
    audits = _dict(lab.get("audits"))
    kept = {}
    for name in LAB_AUDITS:
        audit = audits.get(name)
        kept[name] = None if not isinstance(audit, dict) else {
            "numericValue": _number(audit.get("numericValue")), "displayValue": _text(audit.get("displayValue")),
            "score": _number(audit.get("score"))}
    error = lab.get("runtimeError")
    warnings = lab.get("runWarnings")
    return {
        "field": _experience(data.get("loadingExperience")),
        "origin": _experience(data.get("originLoadingExperience")),
        "lab": {
            "performance_score": _number(_dict(_dict(lab.get("categories")).get("performance")).get("score")),
            "lighthouse_version": _text(lab.get("lighthouseVersion")),
            "fetch_time": _text(lab.get("fetchTime")),
            "final_url": _text(lab.get("finalUrl")),
            "run_warnings": [str(w) for w in warnings] if isinstance(warnings, list) else [],
            "runtime_error": {"code": _text(error.get("code")), "message": _text(error.get("message"))}
            if isinstance(error, dict) else None,
            "audits": kept,
        },
    }


def has_field_data(result: dict) -> bool:
    return bool(result["field"]["metrics"] or result["origin"]["metrics"])


def safe_error(response: sitecrawl.Response) -> str:
    """What an answer that is not 200 says, in one line, without the key parameter of any address in it."""
    if not response.status or response.error:
        return redact(f"no complete answer ({response.error or 'unknown reason'})")
    message = status = None
    try:
        error = _dict(_dict(json.loads(response.body.decode("utf-8", "replace"))).get("error"))
        message, status = _text(error.get("message")), _text(error.get("status"))
    except ValueError:
        pass                        # not JSON: the status code has to do
    line = f"status {response.status}" + (f" {status}" if status else "")
    if message:
        line += ": " + sitecrawl.collapse(message)[:MAX_MESSAGE_CHARS]
    return redact(line)


def run(pages: list[dict], strategies: list[str], key: str, fetch=sitecrawl.http_fetch, sleep=time.sleep,
        delay: float = 1.0, timeout: float = 120.0, log=None) -> dict:
    """Test each page with each strategy, one call after the other.

    `pages` holds dicts with a `url`. Returns `results`, `errors`, `stopped` (why the run
    ended early, or None) and `has_field_data`.
    """
    log = log or (lambda line: None)
    results, errors, stopped = [], [], None
    calls = [(page["url"], strategy) for page in pages for strategy in strategies]
    unanswered = 0

    def failed(url: str, strategy: str, message: str) -> str:
        message = redact(message, key)
        errors.append({"url": url, "strategy": strategy, "message": message})
        return message

    for number, (url, strategy) in enumerate(calls, 1):
        if number > 1 and delay > 0:
            sleep(delay)
        response = fetch(request_url(url, strategy, key), timeout=timeout, max_bytes=MAX_ANSWER_BYTES)
        place = f"  {number} of {len(calls)}, {strategy}, {url}: "
        if response.status == 200 and not response.error:
            unanswered = 0
            try:
                data = json.loads(response.body.decode("utf-8", "replace"))
            except ValueError:
                log(place + failed(url, strategy, "the answer was not valid JSON"))
                continue
            # An error text inside the answer could repeat the request address.
            result = json.loads(redact(json.dumps(parse_response(data), ensure_ascii=False), key))
            results.append({"url": url, "strategy": strategy, **result})
            score = result["lab"]["performance_score"]
            log(place + ("no lab score" if score is None else f"lab score {round(score * 100)}")
                + (", with real-user figures" if has_field_data(result) else ", no real-user figures"))
            continue
        message = failed(url, strategy, safe_error(response))
        log(place + message)
        if not response.status or response.error:       # no answer, or one that broke off
            unanswered += 1
            if unanswered == NETWORK_ERRORS_IN_A_ROW:
                stopped = f"{NETWORK_ERRORS_IN_A_ROW} calls in a row got no answer ({message})"
        else:
            unanswered = 0
            if response.status == 429:
                stopped = f"the quota of the API is used up ({message})"
            elif response.status == 403 or KEY_PROBLEM_RE.search(message):
                stopped = f"the API refused the key ({message})"
        if stopped:
            break
    return {"results": results, "errors": errors, "stopped": stopped,
            "has_field_data": any(has_field_data(r) for r in results)}
