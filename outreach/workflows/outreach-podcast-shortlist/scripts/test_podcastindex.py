#!/usr/bin/env python3
"""Offline tests for podcastindex.py. No network, no real key, no waiting.

Run:
    python3 -m unittest test_podcastindex -v
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import traceback
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import podcastindex as pi  # noqa: E402

KEY, SECRET, MOMENT = "FAKE-KEY-FOR-TESTS", "fake$secret^for#tests", 1798632000.9
SIGNATURE = hashlib.sha1(b"FAKE-KEY-FOR-TESTSfake$secret^for#tests1798632000").hexdigest()


class Fake:
    """Answers from a list, the last answer again and again, and writes down what was sent."""

    def __init__(self, *answers):
        self.answers = list(answers) or [(200, {"status": "true"})]
        self.sent: list = []

    def __call__(self, url, headers):
        self.sent.append((url, headers))
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        status, body = answer
        return status, body if isinstance(body, bytes) else json.dumps(body).encode()


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.slept: list = []

    def client(self, *answers, **more):
        self.fake = Fake(*answers)
        return pi.PodcastIndex(KEY, SECRET, fetch=self.fake, clock=lambda: MOMENT, sleep=self.slept.append, **more)

    def assertClean(self, text):
        for secret in (KEY, SECRET, SIGNATURE):
            self.assertNotIn(secret, text)

    def error(self, *answers) -> pi.ApiError:
        with self.assertRaises(pi.ApiError) as caught:
            self.client(*answers).search_byterm("pricing", 20)
        self.assertClean(str(caught.exception) + caught.exception.advice() + repr(caught.exception))
        self.assertTrue(caught.exception.__suppress_context__ or caught.exception.__context__ is None)
        return caught.exception

    def test_the_four_headers_and_the_hash(self):
        self.client().search_byterm("pricing", 20)
        self.assertEqual(self.fake.sent[0][1], {"User-Agent": "outreach-podcast-shortlist/1.0", "X-Auth-Key": KEY, "X-Auth-Date": "1798632000",
                                                "Authorization": SIGNATURE})
        self.assertRegex(SIGNATURE, r"^[0-9a-f]{40}$")

    def test_the_addresses(self):
        client = self.client()
        client.search_byterm("price & value", 20)
        client.search_bytitle("Caf\u00e9 Talk", 5)
        client.search_byperson("Ana Berg", 40)
        client.episodes_byfeedid(77, 20)
        client.podcast_byfeedid(77)
        root = pi.API_ROOT
        self.assertEqual([url for url, _ in self.fake.sent], [
            root + "/search/byterm?q=price+%26+value&max=20&fulltext", root + "/search/bytitle?q=Caf%C3%A9+Talk&max=5&fulltext",
            root + "/search/byperson?q=Ana+Berg&max=40&fulltext", root + "/episodes/byfeedid?id=77&max=20&fulltext", root + "/podcasts/byfeedid?id=77"])

    def test_the_pause_stands_between_calls(self):
        client = self.client(pause=1.5)
        client.podcast_byfeedid(1)
        self.assertEqual(self.slept, [])
        client.podcast_byfeedid(2)
        client.podcast_byfeedid(3)
        self.assertEqual(self.slept, [1.5, 1.5])

    def test_the_budget_is_checked_before_a_call(self):
        client = self.client(budget=2)
        client.podcast_byfeedid(1)
        client.podcast_byfeedid(2)
        with self.assertRaises(pi.BudgetExceeded):
            client.podcast_byfeedid(3)
        self.assertEqual(len(self.fake.sent), 2)
        self.assertEqual(client.calls_line(), "2 of 2 calls to the Podcast Index API used.")

    def test_status_true_as_text_or_boolean(self):
        for value in ("true", True):
            self.assertEqual(self.client((200, {"status": value, "count": 0})).podcast_byfeedid(1)["count"], 0)

    def test_errors_and_their_advice(self):
        for status, words in ((401, "3 minute window"), (400, "did not accept"), (429, "not published"), (500, "later")):
            error = self.error((status, {"status": "false", "description": "Because of this."}))
            self.assertEqual((error.status, error.message), (status, "Because of this."))
            self.assertIn(words, error.advice())
        self.assertIn("fewer shows", self.error((429, b"")).advice())
        self.assertEqual(self.error((200, {"status": "false", "description": "No such feed"})).message, "No such feed")
        self.assertIn("JSON", self.error((200, b"<html>")).message)
        self.assertIn("JSON", self.error((200, b"[1]")).message)

    def test_no_answer(self):
        for answer in ((0, b""), OSError(f"refused {KEY}"), ValueError(f"Invalid header value {SECRET}")):
            error = self.error(answer)
            self.assertEqual(error.status, 0)
            self.assertIn("network", error.advice())
            shown = "".join(traceback.format_exception(type(error), error, error.__traceback__))
            self.assertNotIn(KEY, shown)
            self.assertNotIn(SECRET, shown)

    def test_a_description_that_quotes_the_key_is_cleaned(self):
        error = self.error((401, {"status": "false", "description": f"Bad key {KEY}, {SECRET}\n and {SIGNATURE}"}))
        self.assertEqual(error.message, "Bad key [removed], [removed] and [removed]")

    def test_the_key_comes_from_the_environment(self):
        with mock.patch.dict(os.environ, {pi.KEY_VAR: KEY, pi.SECRET_VAR: f" {SECRET}\n"}):
            fake = Fake()
            pi.PodcastIndex(fetch=fake, clock=lambda: MOMENT).podcast_byfeedid(1)
        self.assertEqual(fake.sent[0][1]["Authorization"], SIGNATURE)

    def test_a_missing_key(self):
        for known in ({}, {pi.KEY_VAR: KEY}, {pi.SECRET_VAR: SECRET}):
            with mock.patch.dict(os.environ, {pi.KEY_VAR: "", pi.SECRET_VAR: "", **known}):
                with self.assertRaises(pi.MissingKey) as caught:
                    pi.PodcastIndex()
            text = str(caught.exception)
            for words in (pi.KEY_VAR, pi.SECRET_VAR, "free", "references/api-key-setup.md", "need no key"):
                self.assertIn(words, text)
            self.assertClean(text)

    def test_a_key_with_a_line_break_is_not_quoted(self):
        with self.assertRaises(pi.MissingKey) as caught:
            pi.PodcastIndex(KEY + "\n" + KEY, SECRET)
        self.assertClean(str(caught.exception))
        self.assertIn(pi.KEY_VAR, str(caught.exception))


class SendTests(unittest.TestCase):
    """The default fetch, with a stand-in for the opener of urllib."""

    def run_with(self, *answers, budget=10):
        slept, sent = [], []

        class Answer(io.BytesIO):
            status = 200

        queue = [Answer(a) if isinstance(a, bytes) else a for a in answers]

        class Opener:
            def open(self, request, timeout):
                sent.append(request)
                answer = queue.pop(0)
                if isinstance(answer, int):
                    raise urllib.error.HTTPError(request.full_url, answer, "x", {}, io.BytesIO(b'{"status": "false", "description": "Busy"}'))
                if isinstance(answer, Exception):
                    raise answer
                return answer

        client = pi.PodcastIndex(KEY, SECRET, budget=budget, clock=lambda: MOMENT, sleep=slept.append)
        with mock.patch.object(pi.urllib.request, "build_opener", lambda *handlers: Opener()):
            try:
                result = client.podcast_byfeedid(1)
            except pi.ApiError as e:
                result = e
        return result, client, slept, sent

    def test_a_server_error_is_tried_twice_more(self):
        result, client, slept, sent = self.run_with(500, urllib.error.URLError("reset"), b'{"status": "true"}')
        self.assertEqual(result, {"status": "true"})
        self.assertEqual((client.calls, slept, len(sent)), (3, [2.0, 4.0], 3))
        self.assertEqual({r.get_method() for r in sent}, {"GET"})

    def test_it_gives_up_after_three(self):
        result, client, _, _ = self.run_with(503, 503, 503)
        self.assertEqual((result.status, result.message, client.calls), (503, "Busy", 3))
        self.assertEqual(self.run_with(OSError("a"), OSError("b"), TimeoutError())[0].status, 0)

    def test_other_errors_are_not_repeated(self):
        for status in (302, 400, 401, 429):
            result, client, slept, _ = self.run_with(status)
            self.assertEqual((result.status, client.calls, slept), (status, 1, []))

    def test_a_repeat_stays_inside_the_budget(self):
        result, client, _, _ = self.run_with(500, 500, budget=2)
        self.assertEqual((result.status, client.calls), (500, 2))

    def test_no_redirect_is_followed(self):
        self.assertIsNone(pi._NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.test/"))


if __name__ == "__main__":
    unittest.main()
