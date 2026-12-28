#!/usr/bin/env python3
"""Offline tests for pagespeed.py. Canned answers in the shape Google documents; no network and no key.

Run:
    python3 -m unittest test_pagespeed -v
"""
from __future__ import annotations

import json
import os
import sys
import unittest
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pagespeed as ps  # noqa: E402
from sitecrawl import Response  # noqa: E402

KEY = "test/key+123"
PAGE = "https://www.example.com/shop?a=1&b=2"

FULL = {
    "id": PAGE,
    "loadingExperience": {
        "id": PAGE, "overall_category": "SLOW", "initial_url": PAGE,
        "metrics": {
            "LARGEST_CONTENTFUL_PAINT_MS": {"percentile": 4100, "category": "SLOW", "distributions": []},
            "INTERACTION_TO_NEXT_PAINT": {"percentile": 150, "category": "FAST", "distributions": []},
            "CUMULATIVE_LAYOUT_SHIFT_SCORE": {"percentile": 12, "category": "AVERAGE", "distributions": []}}},
    "originLoadingExperience": {"id": "https://www.example.com", "overall_category": "FAST", "metrics": {
        "LARGEST_CONTENTFUL_PAINT_MS": {"percentile": 1900, "category": "FAST"}}},
    "lighthouseResult": {
        "lighthouseVersion": "12.0.0", "fetchTime": "2026-12-26T10:00:00Z", "finalUrl": PAGE, "runWarnings": ["slow"],
        "categories": {"performance": {"score": 0.43}},
        "audits": {"largest-contentful-paint": {"score": 0.1, "displayValue": "5.2 s", "numericValue": 5200.4},
                   "total-blocking-time": {"score": 0.5, "displayValue": "300 ms"}}},
}


def answer(data=None, status=200, error=None):
    body = b"" if data is None else data if isinstance(data, bytes) else json.dumps(data).encode()
    return Response(url="", status=status, body=body, error=error)


def refusal(status, message, word="INVALID_ARGUMENT"):
    return answer({"error": {"code": status, "message": message, "status": word}}, status)


class RequestTest(unittest.TestCase):
    def test_address_for_each_strategy(self):
        for strategy in ps.STRATEGIES:
            parts = urlsplit(ps.request_url(PAGE, strategy, KEY))
            self.assertEqual(f"{parts.scheme}://{parts.netloc}{parts.path}", ps.ENDPOINT)
            self.assertEqual(parse_qs(parts.query), {"url": [PAGE], "strategy": [strategy.upper()],
                                                     "category": ["PERFORMANCE"], "key": [KEY]})

    def test_hosts(self):
        for url in ("https://example.com/", "https://shop.example.co.uk/", "http://8.8.8.8/"):
            self.assertIsNone(ps.why_unreachable(url), url)
        for url in ("http://localhost/", "http://shop/", "http://127.0.0.1:80/", "http://10.1.1.1/", "http://172.16.0.1/",
                    "http://[::1]/", "http://a.localhost/", "http://a.test/", "http://a.local/", "http://a.internal/"):
            self.assertTrue(ps.why_unreachable(url), url)


class ParseTest(unittest.TestCase):
    def test_full_answer(self):
        result = ps.parse_response(FULL)
        self.assertEqual(result["lab"]["performance_score"], 0.43)
        self.assertEqual(result["lab"]["audits"]["largest-contentful-paint"],
                         {"numericValue": 5200.4, "displayValue": "5.2 s", "score": 0.1})
        self.assertEqual(result["lab"]["run_warnings"], ["slow"])
        self.assertEqual(result["field"]["overall_category"], "SLOW")
        vitals = ps.core_web_vitals(result["field"])
        self.assertEqual({k: (v["percentile"], v["category"]) for k, v in vitals.items()},
                         {"LCP": (4100, "SLOW"), "INP": (150, "FAST"), "CLS": (12, "AVERAGE")})
        self.assertTrue(ps.has_field_data(result))

    def test_missing_values_stay_missing(self):
        audits = ps.parse_response(FULL)["lab"]["audits"]
        self.assertIsNone(audits["total-blocking-time"]["numericValue"])
        self.assertEqual(audits["total-blocking-time"]["displayValue"], "300 ms")
        self.assertIsNone(audits["speed-index"])

    def test_no_field_data(self):
        result = ps.parse_response({"lighthouseResult": FULL["lighthouseResult"]})
        self.assertFalse(ps.has_field_data(result))
        self.assertIsNone(result["field"]["origin_fallback"])
        self.assertEqual(ps.core_web_vitals(result["field"]), {})

    def test_origin_fallback_and_unknown_metrics(self):
        result = ps.parse_response({"loadingExperience": {"origin_fallback": True, "metrics": {
            "SOMETHING_NEW": {"percentile": 7, "category": "SLOW"}, "EXPERIMENTAL_INTERACTION_TO_NEXT_PAINT": {}}}})
        self.assertIs(result["field"]["origin_fallback"], True)
        self.assertEqual(result["field"]["metrics"]["SOMETHING_NEW"], {"percentile": 7, "category": "SLOW"})
        self.assertEqual(ps.core_web_vitals(result["field"])["INP"]["percentile"], None)

    def test_runtime_error_and_null_score(self):
        result = ps.parse_response({"lighthouseResult": {"runtimeError": {"code": "NO_FCP", "message": "Nothing painted"},
                                                         "categories": {"performance": {"score": None}}}})
        self.assertEqual(result["lab"]["runtime_error"], {"code": "NO_FCP", "message": "Nothing painted"})
        self.assertIsNone(result["lab"]["performance_score"])

    def test_any_shape_is_survived(self):
        for data in (None, [], "x", {"loadingExperience": [], "lighthouseResult": {"audits": [], "categories": 3}},
                     {"loadingExperience": {"metrics": {"A": 1}}}):
            self.assertIsNone(ps.parse_response(data)["lab"]["performance_score"])


class ErrorTest(unittest.TestCase):
    def test_messages(self):
        self.assertEqual(ps.safe_error(refusal(400, "Bad  url")), "status 400 INVALID_ARGUMENT: Bad url")
        self.assertEqual(ps.safe_error(answer(b"<html>", 502)), "status 502")
        self.assertEqual(ps.safe_error(answer(error="timeout", status=0)), "no complete answer (timeout)")

    def test_key_parameter_is_hidden(self):
        text = ps.safe_error(refusal(400, "see https://x.example/?url=a&key=secret&b=1"))
        self.assertNotIn("secret", text)
        self.assertIn("&b=1", text)
        self.assertNotIn(KEY, ps.redact(f"a {KEY} b", KEY))
        self.assertNotIn("test%2Fkey%2B123", ps.redact("a test%2Fkey%2B123 b", KEY))


class RunTest(unittest.TestCase):
    def go(self, answers, pages=3, strategies=("mobile",), **kw):
        self.calls, self.waits, self.lines = [], [], []
        waiting = iter(answers)

        def fetch(url, **options):
            self.calls.append(url)
            return next(waiting)
        listed = [{"url": f"https://www.example.com/{i}"} for i in range(pages)]
        result = ps.run(listed, list(strategies), KEY, fetch=fetch, sleep=self.waits.append, log=self.lines.append, **kw)
        self.assertNotIn(KEY, json.dumps(result) + "".join(self.lines))
        return result

    def test_every_page_and_strategy_in_turn(self):
        result = self.go([answer(FULL)] * 4, pages=2, strategies=ps.STRATEGIES, delay=2)
        self.assertEqual([(r["url"][-1], r["strategy"]) for r in result["results"]],
                         [("0", "mobile"), ("0", "desktop"), ("1", "mobile"), ("1", "desktop")])
        self.assertEqual(self.waits, [2, 2, 2])
        self.assertEqual(len(self.lines), 4)
        self.assertTrue(result["has_field_data"])
        self.assertIsNone(result["stopped"])

    def test_400_goes_on(self):
        result = self.go([refusal(400, "Unable to process this page"), answer(FULL), answer(FULL)])
        self.assertEqual((len(result["results"]), len(result["errors"]), result["stopped"]), (2, 1, None))

    def test_429_stops_and_keeps_what_there_is(self):
        result = self.go([answer(FULL), refusal(429, "Quota exceeded", "RESOURCE_EXHAUSTED")])
        self.assertEqual(len(result["results"]), 1)
        self.assertIn("quota", result["stopped"])

    def test_key_problems_stop(self):
        for response in (refusal(403, "Requests are blocked", "PERMISSION_DENIED"), refusal(400, "API key not valid."),
                         refusal(400, "The API has not been used in project 1 before or it is disabled.")):
            result = self.go([response])
            self.assertEqual(len(self.calls), 1)
            self.assertIn("refused the key", result["stopped"])

    def test_three_network_errors_in_a_row_stop(self):
        down = answer(error="timeout", status=0)
        result = self.go([down] * 3, pages=5)
        self.assertEqual(len(self.calls), 3)
        self.assertIn("3 calls in a row", result["stopped"])
        result = self.go([down, down, answer(FULL), down, down], pages=5)
        self.assertIsNone(result["stopped"])

    def test_answer_that_is_not_json(self):
        result = self.go([answer(b"<html>"), answer(FULL), answer(status=200, error="timeout")])
        self.assertEqual([e["message"] for e in result["errors"]],
                         ["the answer was not valid JSON", "no complete answer (timeout)"])

    def test_the_key_in_an_answer_is_hidden(self):
        address = ps.request_url(PAGE, "mobile", KEY)
        result = self.go([answer({"lighthouseResult": {"finalUrl": address, "runWarnings": [address, KEY]}})], pages=1)
        self.assertIn("[hidden]", result["results"][0]["lab"]["final_url"])


if __name__ == "__main__":
    unittest.main()
