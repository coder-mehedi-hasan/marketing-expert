#!/usr/bin/env python3
"""Offline tests for ytapi.py and topic_plan.py.

No network and no API key: the API is replaced by a fake that answers from
canned data shaped like real YouTube Data API v3 responses.

Run:
    python3 -m unittest test_topic_plan -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import topic_plan  # noqa: E402
import ytapi  # noqa: E402

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
OWN_CHANNEL = "UC" + "o" * 22


def iso(days_ago: float) -> str:
    return (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


class FakeApi:
    """Stands in for http_get_json. Records every call so tests can inspect cost."""

    def __init__(self):
        self.search = {}     # query -> [video ids]
        self.videos = {}     # id -> resource
        self.channels = {}   # id -> resource
        self.handles = {}    # "@handle" -> channel id
        self.comments = {}   # video id -> [texts] or an ApiError to raise
        self.urls = []

    def add_channel(self, cid, title, subs, handle=None, hidden=False):
        self.channels[cid] = {
            "id": cid,
            "snippet": {"title": title, "customUrl": handle, "publishedAt": "2019-01-01T00:00:00Z", "country": "US"},
            "statistics": {"subscriberCount": str(subs), "viewCount": "1000000", "videoCount": "100",
                           "hiddenSubscriberCount": hidden},
            "contentDetails": {"relatedPlaylists": {"uploads": "UU" + cid[2:]}},
        }
        if handle:
            self.handles[handle.lower()] = cid

    def add_video(self, vid, title, channel, views, days_old, duration="PT8M", description="", comments=5):
        self.videos[vid] = {
            "id": vid,
            "snippet": {"title": title, "description": description, "channelId": channel,
                        "channelTitle": self.channels[channel]["snippet"]["title"],
                        "publishedAt": iso(days_old), "liveBroadcastContent": "none"},
            "statistics": {"viewCount": str(views), "likeCount": "10", "commentCount": str(comments)},
            "contentDetails": {"duration": duration, "caption": "false"},
        }

    def __call__(self, url):
        self.urls.append(url)
        parsed = urllib.parse.urlparse(url)
        resource = parsed.path.rsplit("/", 1)[-1]
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        assert q.get("key") == "test-key"
        if resource == "search":
            if q.get("type") == "channel":
                return {"items": []}
            ids = self.search.get(q["q"], [])[: int(q.get("maxResults", 5))]
            return {"items": [{"id": {"videoId": i}} for i in ids]}
        if resource == "videos":
            return {"items": [self.videos[i] for i in q["id"].split(",") if i in self.videos]}
        if resource == "channels":
            if "forHandle" in q:
                cid = self.handles.get(q["forHandle"].lower())
                return {"items": [self.channels[cid]] if cid else []}
            return {"items": [self.channels[i] for i in q.get("id", "").split(",") if i in self.channels]}
        if resource == "commentThreads":
            value = self.comments.get(q["videoId"], [])
            if isinstance(value, Exception):
                raise value
            return {"items": [{"snippet": {"totalReplyCount": 1, "topLevelComment": {"snippet": {
                "textOriginal": t, "likeCount": 3, "publishedAt": iso(10)}}}} for t in value]}
        raise AssertionError(f"unexpected resource {resource}")


def build_world() -> FakeApi:
    api = FakeApi()
    big = "UC" + "b" * 22
    small = "UC" + "s" * 22
    api.add_channel(big, "Big Channel", 500_000)
    api.add_channel(small, "Small Channel", 4_000)
    api.add_channel(OWN_CHANNEL, "Our Brand", 1_200, handle="@ourbrand")

    # Search A: strong demand, mostly fresh and on topic.
    a_ids = []
    for n in range(10):
        vid = f"a{n}"
        api.add_video(vid, f"Podcast editing tutorial {n}", big, views=120_000, days_old=200)
        a_ids.append(vid)
    api.search["podcast editing tutorial"] = a_ids

    # Search B: shares 6 videos with A, so it should merge into the same topic.
    api.search["how to edit a podcast"] = a_ids[:6] + ["b6", "b7", "b8", "b9"]
    for n in range(6, 10):
        api.add_video(f"b{n}", f"Edit a podcast {n}", big, views=50_000, days_old=300)

    # Search C: weak results. Old videos, off-topic videos, a small channel, our own video at rank 5.
    c_ids = []
    for n in range(10):
        vid = f"c{n}"
        channel = small if n == 0 else (OWN_CHANNEL if n == 4 else big)
        days = 1000 if n in (1, 2, 3) else 150
        api.add_video(vid, f"Remove echo {n}", channel, views=9_000, days_old=days,
                      duration="PT45S" if n == 9 else "PT6M")
        c_ids.append(vid)
    api.search["remove echo from podcast"] = c_ids
    api.comments["c0"] = ["How do I do this in Audacity?", "Thank you, the gate setting fixed it"]
    api.comments["c5"] = ytapi.ApiError(403, "commentsDisabled", "Comments are disabled.")
    return api


SELECTED = [
    {"query": "podcast editing tutorial", "seed": "podcast editing", "fit": 3},
    {"query": "how to edit a podcast", "seed": "podcast editing", "fit": 2},
    {"query": "remove echo from podcast", "seed": "podcast editing", "fit": 3},
]


def judgments_for(results: dict) -> dict:
    judged = {}
    for q in results["queries"]:
        for r in q["results"][:10]:
            on = True
            if q["query"] == "remove echo from podcast" and r["video_id"] in ("c6", "c7"):
                on = False
            judged[(q["query"], r["video_id"])] = {"on_topic": on, "format": "tutorial"}
    return judged


class HelperTests(unittest.TestCase):
    def test_parse_duration(self):
        self.assertEqual(ytapi.parse_duration("PT1H2M3S"), 3723)
        self.assertEqual(ytapi.parse_duration("PT45S"), 45)
        self.assertEqual(ytapi.parse_duration("PT10M"), 600)
        self.assertEqual(ytapi.parse_duration("P1DT1S"), 86401)
        self.assertEqual(ytapi.parse_duration("P0D"), 0)
        self.assertEqual(ytapi.parse_duration(None), 0)
        self.assertEqual(ytapi.parse_duration("garbage"), 0)

    def test_parse_time(self):
        self.assertEqual(ytapi.parse_time("2024-05-01T12:00:00Z"), datetime(2024, 5, 1, 12, tzinfo=timezone.utc))
        self.assertEqual(ytapi.parse_time("2024-05-01T12:00:00.5Z").year, 2024)
        self.assertEqual(ytapi.parse_time("2024-05-01T12:00:00.123456789Z").second, 0)
        self.assertIsNone(ytapi.parse_time("not a date"))
        self.assertIsNone(ytapi.parse_time(None))

    def test_count_chapters(self):
        good = "Intro text\n0:00 Start\n1:30 Middle\n4:00 End"
        self.assertEqual(ytapi.count_chapters(good), 3)
        self.assertEqual(ytapi.count_chapters("0:30 Start\n1:30 Middle\n4:00 End"), 0)   # not from 0:00
        self.assertEqual(ytapi.count_chapters("0:00 Start\n1:30 Middle"), 0)             # only two
        self.assertEqual(ytapi.count_chapters("0:00 A\n2:00 B\n1:00 C"), 0)              # out of order
        self.assertEqual(ytapi.count_chapters("00:00 - A\n02:00 - B\n1:02:00 - C"), 3)
        self.assertEqual(ytapi.count_chapters(""), 0)

    def test_parse_channel_ref(self):
        cid = "UC" + "x" * 22
        self.assertEqual(ytapi.parse_channel_ref(cid), ("id", cid))
        self.assertEqual(ytapi.parse_channel_ref("@Descript"), ("handle", "@Descript"))
        self.assertEqual(ytapi.parse_channel_ref("https://www.youtube.com/@Descript/videos"), ("handle", "@Descript"))
        self.assertEqual(ytapi.parse_channel_ref(f"https://youtube.com/channel/{cid}"), ("id", cid))
        self.assertEqual(ytapi.parse_channel_ref("https://www.youtube.com/c/SomeName"), ("custom", "SomeName"))
        self.assertEqual(ytapi.parse_channel_ref("https://www.youtube.com/user/oldname"), ("user", "oldname"))
        self.assertEqual(ytapi.parse_channel_ref("descript"), ("handle", "@descript"))
        self.assertEqual(ytapi.parse_channel_ref("Some Channel Name"), ("search", "Some Channel Name"))

    def test_video_row_handles_missing_stats(self):
        row = ytapi.video_row({"id": "x", "snippet": {"title": "T", "publishedAt": iso(61)},
                               "statistics": {}, "contentDetails": {"duration": "PT5M"}}, NOW)
        self.assertIsNone(row["views"])
        self.assertIsNone(row["views_per_month"])
        self.assertEqual(row["duration_seconds"], 300)
        self.assertAlmostEqual(row["age_months"], 2.0, places=1)

    def test_views_per_month_never_divides_by_less_than_a_month(self):
        row = ytapi.video_row({"id": "x", "snippet": {"publishedAt": iso(3)},
                               "statistics": {"viewCount": "900"}, "contentDetails": {}}, NOW)
        self.assertEqual(row["views_per_month"], 900)


class ClientTests(unittest.TestCase):
    def test_missing_key(self):
        old = os.environ.pop("YOUTUBE_API_KEY", None)
        try:
            with self.assertRaises(ytapi.MissingKey):
                ytapi.YouTube()
        finally:
            if old is not None:
                os.environ["YOUTUBE_API_KEY"] = old

    def test_search_budget_stops_before_overspending(self):
        api = build_world()
        yt = ytapi.YouTube(key="test-key", search_budget=1, fetch=api, pause=0)
        yt.search_video_ids("podcast editing tutorial")
        self.assertEqual((yt.searches, yt.units), (1, 0))   # a search uses the search allowance, not units
        with self.assertRaises(ytapi.BudgetExceeded):
            yt.search_video_ids("how to edit a podcast")
        self.assertEqual(yt.searches, 1)           # the refused call cost nothing
        self.assertEqual(len(api.urls), 1)         # and never reached the network

    def test_unit_budget_stops_other_calls_and_ignores_searches(self):
        api = build_world()
        yt = ytapi.YouTube(key="test-key", budget=1, fetch=api, pause=0)
        yt.search_video_ids("podcast editing tutorial")        # not counted against units
        yt.resolve_channel("https://www.youtube.com/@OurBrand")
        self.assertEqual((yt.searches, yt.units), (1, 1))
        with self.assertRaises(ytapi.BudgetExceeded):
            yt.resolve_channel("https://www.youtube.com/@OurBrand")
        self.assertEqual(yt.units, 1)
        self.assertEqual(len(api.urls), 2)

    def test_search_budget_defaults_to_the_daily_allowance(self):
        yt = ytapi.YouTube(key="test-key", fetch=build_world(), pause=0)
        self.assertEqual(yt.search_budget, ytapi.DAILY_SEARCHES)
        self.assertEqual(ytapi.DAILY_SEARCHES, 100)
        self.assertIn("0 of 100 daily searches", yt.quota_line())

    def test_resolve_channel_by_handle(self):
        yt = ytapi.YouTube(key="test-key", fetch=build_world(), pause=0)
        ch = yt.resolve_channel("https://www.youtube.com/@OurBrand")
        self.assertEqual(ch["channel_id"], OWN_CHANNEL)
        self.assertEqual(ch["subscribers"], 1200)
        self.assertEqual(yt.units, 1)

    def test_hidden_subscribers_are_none(self):
        api = build_world()
        hidden = "UC" + "h" * 22
        api.add_channel(hidden, "Hidden", 999, hidden=True)
        yt = ytapi.YouTube(key="test-key", fetch=api, pause=0)
        self.assertIsNone(yt.channels([hidden])[hidden]["subscribers"])

    def test_comments_disabled_is_empty_but_quota_error_raises(self):
        api = build_world()
        yt = ytapi.YouTube(key="test-key", fetch=api, pause=0)
        self.assertEqual(yt.top_comments("c5"), [])
        api.comments["c1"] = ytapi.ApiError(403, "quotaExceeded", "Quota exceeded.")
        with self.assertRaises(ytapi.ApiError):
            yt.top_comments("c1")

    def test_api_error_text_never_contains_the_key(self):
        err = ytapi.ApiError(403, "forbidden", "Permission denied on the service.")
        self.assertNotIn("test-key", str(err))
        self.assertTrue(err.advice())


class SuggestTests(unittest.TestCase):
    def test_collects_dedupes_and_limits_seeds(self):
        calls = []

        def fake(url):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["q"][0]
            calls.append(q)
            return json.dumps([q, [f"{q} one", "Shared  Suggestion", "shared suggestion"]])

        data = topic_plan.collect_suggestions(["a", "b", "c", "d"], "en", "US", depth="quick",
                                              fetch=fake, pause=0, log=lambda *_: None)
        self.assertEqual(data["seeds"], ["a", "b", "c"])
        self.assertEqual(data["requests"], len(calls))
        queries = [s["query"].lower() for s in data["suggestions"]]
        self.assertEqual(len(queries), len(set(queries)))
        self.assertEqual(queries.count("shared suggestion"), 1)
        self.assertIn("a", queries)   # the seed itself is kept as a candidate

    def test_all_requests_failing_is_an_error(self):
        def boom(url):
            raise OSError("no network")

        with self.assertRaises(RuntimeError):
            topic_plan.collect_suggestions(["a"], "en", "US", depth="quick", fetch=boom, pause=0)

    def test_full_depth_adds_letters(self):
        self.assertEqual(len(topic_plan.build_probes("x", "full")) - len(topic_plan.build_probes("x", "quick")), 26)


class SearchAndScoreTests(unittest.TestCase):
    def setUp(self):
        self.api = build_world()
        self.yt = ytapi.YouTube(key="test-key", fetch=self.api, pause=0)
        self.results = topic_plan.run_searches(self.yt, [dict(s) for s in SELECTED], "US", "en",
                                               own_channel_ref="@ourbrand", now=NOW, log=lambda *_: None)

    def test_search_cost_and_shape(self):
        # 1 resolve + 1 videos call (24 ids) + 1 channels call. The 3 searches are counted apart.
        self.assertEqual(self.yt.units, 1 + 1 + 1)
        self.assertEqual(self.yt.searches, 3)
        self.assertEqual(self.results["searches_used"], 3)
        self.assertEqual(self.results["searches_done"], 3)
        first = self.results["queries"][0]["results"][0]
        for field in ("rank", "title", "views_per_month", "channel_subscribers", "age_months", "url"):
            self.assertIn(field, first)

    def test_own_rank_found(self):
        echo = next(q for q in self.results["queries"] if q["query"] == "remove echo from podcast")
        self.assertEqual(echo["own_rank"], 5)
        self.assertEqual(echo["own_video"]["video_id"], "c4")
        others = [q for q in self.results["queries"] if q["query"] != "remove echo from podcast"]
        self.assertTrue(all(q["own_rank"] is None for q in others))

    def test_template_lists_only_top_ten_unjudged(self):
        template = topic_plan.judgment_template(self.results)
        self.assertEqual(len(template), 30)
        self.assertTrue(all(row["on_topic"] is None for row in template))

    def test_metrics_for_the_weak_search(self):
        scores = topic_plan.score_results(self.results, judgments_for(self.results))
        echo = next(t for t in scores["topics"] if t["query"] == "remove echo from podcast")
        self.assertEqual(echo["off_topic"], 2)            # c6, c7
        self.assertEqual(echo["stale"], 3)                # c1, c2, c3 are about 33 months old
        self.assertEqual(echo["open_places"], 5)
        self.assertEqual(echo["small_channel_places"], 2)  # the small channel and our own
        self.assertEqual(echo["short_form_in_top_10"], 1)  # c9 is 45 seconds
        self.assertEqual(echo["lead_format"], "tutorial")
        self.assertTrue(echo["move"].startswith("update"))
        self.assertEqual(echo["own_rank"], 5)

    def test_overlapping_searches_merge(self):
        scores = topic_plan.score_results(self.results, judgments_for(self.results))
        self.assertEqual(scores["searches_scored"], 3)
        self.assertEqual(len(scores["topics"]), 2)
        merged = next(t for t in scores["topics"] if t["variants"])
        self.assertEqual(merged["query"], "podcast editing tutorial")   # higher demand leads
        self.assertEqual(merged["variants"], ["how to edit a podcast"])
        self.assertEqual(merged["fit"], 3)

    def test_scores_are_bounded_and_ranked(self):
        scores = topic_plan.score_results(self.results, judgments_for(self.results))
        values = [t["score"] for t in scores["topics"]]
        self.assertTrue(all(0 <= v <= 100 for v in values))
        self.assertEqual(values, sorted(values, reverse=True))
        self.assertEqual([t["priority"] for t in scores["topics"]], [1, 2])
        self.assertAlmostEqual(sum(scores["weights"].values()), 1.0)

    def test_low_demand_topics_are_flagged(self):
        topics = [{"on_topic_views_per_month": v} for v in (100_000, 80_000, 60_000, 40_000, 3_000)]
        topic_plan.flag_low_demand(topics)
        self.assertEqual([t["low_demand"] for t in topics], [False, False, False, False, True])
        few = [{"on_topic_views_per_month": v} for v in (100_000, 10)]
        topic_plan.flag_low_demand(few)
        self.assertFalse(any(t["low_demand"] for t in few))    # too few topics to compare
        self.assertEqual(topic_plan.build_parser().parse_args(["search"]).max_searches, 25)

    def test_no_judgments_counts_everything_on_topic(self):
        scores = topic_plan.score_results(self.results, {})
        self.assertEqual(scores["unjudged_videos"], 30)
        self.assertTrue(all(t["off_topic"] == 0 for t in scores["topics"]))

    def test_thin_results_count_as_open_places(self):
        thin = {"queries": [{"query": "rare search", "fit": 2, "results": self.results["queries"][0]["results"][:4],
                             "own_rank": None, "own_video": None}]}
        scores = topic_plan.score_results(thin, {})
        self.assertEqual(scores["topics"][0]["open_places"], 6)
        self.assertEqual(scores["topics"][0]["demand_rank"], 1.0)

    def test_comments_step(self):
        scores = topic_plan.score_results(self.results, judgments_for(self.results))
        data = topic_plan.collect_comments(self.yt, scores, top=5, per_topic=2, max_comments=40, log=lambda *_: None)
        echo = next(d for d in data if d["query"] == "remove echo from podcast")
        texts = [c["text"] for v in echo["videos"] for c in v["comments"]]
        self.assertIn("How do I do this in Audacity?", texts)

    def test_budget_stop_keeps_partial_results(self):
        yt = ytapi.YouTube(key="test-key", search_budget=2, fetch=build_world(), pause=0)
        partial = topic_plan.run_searches(yt, [dict(s) for s in SELECTED], "US", "en", now=NOW, log=lambda *_: None)
        self.assertEqual(partial["searches_done"], 2)
        self.assertTrue(partial["stopped_early"])


class CommandTests(unittest.TestCase):
    """Drive the real CLI functions end to end against the fake API."""

    def test_full_run_writes_every_file(self):
        api = build_world()
        original = ytapi.http_get_json
        old_key = os.environ.get("YOUTUBE_API_KEY")
        ytapi.http_get_json = api
        os.environ["YOUTUBE_API_KEY"] = "test-key"
        try:
            with tempfile.TemporaryDirectory() as out:
                topic_plan.save_json(os.path.join(out, "02_selected.json"), SELECTED)
                self.assertEqual(topic_plan.main(["search", "--out", out, "--own-channel", "@ourbrand"]), 0)
                results = topic_plan.load_json(os.path.join(out, "03_results.json"))
                template = topic_plan.load_json(os.path.join(out, "04_judgments.template.json"))
                for row in template:
                    row["on_topic"], row["format"] = True, "tutorial"
                topic_plan.save_json(os.path.join(out, "04_judgments.json"), template)
                self.assertEqual(topic_plan.main(["score", "--out", out]), 0)
                self.assertEqual(topic_plan.main(["comments", "--out", out, "--top", "2"]), 0)
                for name in ("05_scores.json", "search-sheet.csv", "videos-sheet.csv", "06_comments.json"):
                    self.assertTrue(os.path.getsize(os.path.join(out, name)) > 0, name)
                self.assertNotIn("test-key", json.dumps(results))
                with open(os.path.join(out, "search-sheet.csv"), encoding="utf-8-sig") as f:
                    sheet = f.read()
                self.assertIn("podcast editing tutorial", sheet)
        finally:
            ytapi.http_get_json = original
            if old_key is None:
                os.environ.pop("YOUTUBE_API_KEY", None)
            else:
                os.environ["YOUTUBE_API_KEY"] = old_key

    def test_search_without_key_explains_setup(self):
        old_key = os.environ.pop("YOUTUBE_API_KEY", None)
        try:
            with tempfile.TemporaryDirectory() as out:
                topic_plan.save_json(os.path.join(out, "02_selected.json"), SELECTED)
                self.assertEqual(topic_plan.main(["search", "--out", out]), 2)
        finally:
            if old_key is not None:
                os.environ["YOUTUBE_API_KEY"] = old_key


if __name__ == "__main__":
    unittest.main()
