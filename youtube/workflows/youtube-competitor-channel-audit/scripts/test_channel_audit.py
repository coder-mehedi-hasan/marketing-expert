#!/usr/bin/env python3
"""Offline tests for channel_audit.py.

No network and no API key: the API is replaced by a fake that answers from
canned data shaped like real YouTube Data API v3 responses.

Run:
    python3 -m unittest test_channel_audit -v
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
import channel_audit  # noqa: E402
import ytapi  # noqa: E402

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
RIVAL = "UC" + "r" * 22
OWN = "UC" + "o" * 22
EMPTY = "UC" + "e" * 22


def iso(days_ago: float) -> str:
    return (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")


class FakeApi:
    def __init__(self):
        self.channels = {}
        self.handles = {}
        self.uploads = {}    # playlist id -> [video ids], newest first
        self.videos = {}
        self.urls = []

    def add_channel(self, cid, title, subs, handle):
        self.channels[cid] = {
            "id": cid,
            "snippet": {"title": title, "customUrl": handle, "publishedAt": "2020-01-01T00:00:00Z"},
            "statistics": {"subscriberCount": str(subs), "viewCount": "5000000", "videoCount": "300"},
            "contentDetails": {"relatedPlaylists": {"uploads": "UU" + cid[2:]}},
        }
        self.handles[handle.lower()] = cid
        self.uploads["UU" + cid[2:]] = []

    def add_video(self, cid, vid, title, views, days_old, duration="PT8M", description="", caption="false",
                  likes=None, comments=None, live="none"):
        stats = {"viewCount": str(views)}
        if likes is not None:
            stats["likeCount"] = str(likes)
        if comments is not None:
            stats["commentCount"] = str(comments)
        self.videos[vid] = {
            "id": vid,
            "snippet": {"title": title, "description": description, "channelId": cid,
                        "channelTitle": self.channels[cid]["snippet"]["title"],
                        "publishedAt": iso(days_old), "liveBroadcastContent": live},
            "statistics": stats,
            "contentDetails": {"duration": duration, "caption": caption},
        }
        self.uploads["UU" + cid[2:]].append(vid)

    def __call__(self, url):
        self.urls.append(url)
        parsed = urllib.parse.urlparse(url)
        resource = parsed.path.rsplit("/", 1)[-1]
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        if resource == "channels":
            if "forHandle" in q:
                cid = self.handles.get(q["forHandle"].lower())
                return {"items": [self.channels[cid]] if cid else []}
            return {"items": [self.channels[i] for i in q.get("id", "").split(",") if i in self.channels]}
        if resource == "search":
            return {"items": []}
        if resource == "playlistItems":
            if q["playlistId"] not in self.uploads:
                raise ytapi.ApiError(404, "playlistNotFound", "The playlist cannot be found.")
            ids = self.uploads[q["playlistId"]]
            start = int(q.get("pageToken", "0"))
            size = int(q.get("maxResults", 5))
            page = ids[start:start + size]
            out = {"items": [{"contentDetails": {"videoId": i}} for i in page]}
            if start + size < len(ids):
                out["nextPageToken"] = str(start + size)
            return out
        if resource == "videos":
            return {"items": [self.videos[i] for i in q["id"].split(",") if i in self.videos]}
        raise AssertionError(f"unexpected resource {resource}")


CHAPTERS = "Guide.\n0:00 Start\n2:00 Middle\n5:00 End"


def build_world() -> FakeApi:
    api = FakeApi()
    api.add_channel(RIVAL, "Rival Audio", 80_000, "@rivalaudio")
    api.add_channel(OWN, "Our Brand", 2_000, "@ourbrand")
    api.add_channel(EMPTY, "Empty Channel", 10, "@empty")
    del api.uploads["UU" + EMPTY[2:]]          # no uploads playlist: the API answers 404

    # Rival: 60 long videos, one every 5 days, 10,000 views each.
    for n in range(60):
        title = f"How to mix episode {n}" if n % 2 == 0 else f"Mixing notes {n}"
        api.add_video(RIVAL, f"r{n}", title, views=10_000, days_old=10 + n * 5,
                      duration="PT12M", description=CHAPTERS if n % 4 == 0 else "", likes=400, comments=20)
    # Two clear outliers and one very new video that must be left out of medians.
    api.videos["r3"]["statistics"]["viewCount"] = "95000"
    api.videos["r3"]["snippet"]["title"] = "7 Mixing MISTAKES Beginners Make"
    api.videos["r8"]["statistics"]["viewCount"] = "42000"
    api.add_video(RIVAL, "rnew", "Brand new upload", views=50, days_old=1, duration="PT9M")
    # Short-form: six plain shorts, one 2-minute video tagged #shorts, one 2-minute video not tagged.
    for n in range(6):
        api.add_video(RIVAL, f"rs{n}", f"Quick tip {n}", views=3_000, days_old=20 + n, duration="PT40S")
    api.add_video(RIVAL, "rtag", "Two minute tip #shorts", views=3_000, days_old=30, duration="PT2M")
    api.add_video(RIVAL, "rlong2", "Two minute explainer", views=10_000, days_old=31, duration="PT2M")
    api.add_video(RIVAL, "rlive", "Live now", views=10, days_old=0, duration="P0D", live="live")
    api.uploads["UU" + RIVAL[2:]].sort(key=lambda i: api.videos[i]["snippet"]["publishedAt"], reverse=True)

    # Own channel: 8 long videos, monthly, with captions.
    for n in range(8):
        api.add_video(OWN, f"o{n}", f"Our tutorial {n}", views=600, days_old=15 + n * 30,
                      duration="PT6M", caption="true", likes=30, comments=2)
    return api


class FormTests(unittest.TestCase):
    def test_video_form_rules(self):
        self.assertEqual(channel_audit.video_form({"duration_seconds": 45}), "short")
        self.assertEqual(channel_audit.video_form({"duration_seconds": 60}), "short")
        self.assertEqual(channel_audit.video_form({"duration_seconds": 120}), "long")
        self.assertEqual(channel_audit.video_form({"duration_seconds": 120, "hashtag_shorts": True}), "short")
        self.assertEqual(channel_audit.video_form({"duration_seconds": 240, "hashtag_shorts": True}), "long")
        self.assertEqual(channel_audit.video_form({"duration_seconds": 0}), "unknown")


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.api = build_world()
        self.yt = ytapi.YouTube(key="test-key", fetch=self.api, pause=0)

    def test_collect_reads_latest_videos_cheaply(self):
        data = channel_audit.collect(self.yt, ["@rivalaudio"], "@ourbrand", 50, now=NOW, log=lambda *_: None)
        self.assertEqual([c["title"] for c in data["channels"]], ["Our Brand", "Rival Audio"])
        own, rival = data["channels"]
        self.assertTrue(own["is_own"])
        self.assertFalse(rival["is_own"])
        self.assertEqual(len(rival["videos"]), 50)
        self.assertEqual(len(own["videos"]), 8)
        # Per channel: 1 lookup + 1 playlist page + 1 videos call.
        self.assertEqual(self.yt.units, 6)
        dates = [v["published_at"] for v in rival["videos"]]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_collect_pages_past_fifty(self):
        data = channel_audit.collect(self.yt, ["@rivalaudio"], None, 120, now=NOW, log=lambda *_: None)
        self.assertEqual(len(data["channels"][0]["videos"]), 70)   # the channel only has 70

    def test_unknown_and_empty_channels(self):
        data = channel_audit.collect(self.yt, ["@nobody", "@empty", "@rivalaudio", "@RivalAudio"], None, 10,
                                     now=NOW, log=lambda *_: None)
        self.assertEqual(data["not_found"], ["@nobody"])
        titles = [c["title"] for c in data["channels"]]
        self.assertEqual(titles, ["Empty Channel", "Rival Audio"])   # the duplicate handle is skipped
        self.assertEqual(data["channels"][0]["videos"], [])


class AnalyseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        api = build_world()
        yt = ytapi.YouTube(key="test-key", fetch=api, pause=0)
        cls.data = channel_audit.collect(yt, ["@rivalaudio", "@empty"], "@ourbrand", 200, now=NOW, log=lambda *_: None)
        cls.analysis = channel_audit.analyse(cls.data, now=NOW)
        cls.own, cls.rival, cls.empty = cls.analysis["channels"]

    def test_live_video_is_excluded(self):
        self.assertEqual(self.rival["videos_analysed"], 69)

    def test_forms_are_split(self):
        self.assertEqual(self.rival["short_videos"], 7)    # six plain shorts and the tagged two-minute video
        self.assertEqual(self.rival["long_videos"], 62)    # 60 + the new upload + the untagged two-minute video

    def test_medians_skip_new_videos(self):
        self.assertEqual(self.rival["median_views_long"], 10_000)
        self.assertEqual(self.rival["median_views_short"], 3_000)
        self.assertEqual(self.rival["videos_in_medians"], 68)   # "rnew" is one day old

    def test_outliers(self):
        titles = [o["title"] for o in self.rival["outliers"]]
        self.assertEqual(titles[0], "7 Mixing MISTAKES Beginners Make")
        self.assertEqual(self.rival["outliers"][0]["times_channel_median"], 9.5)
        self.assertEqual(len(titles), 2)

    def test_cadence(self):
        cad = self.rival["cadence"]
        self.assertGreater(cad["uploads_last_90_days"], 15)
        self.assertEqual(cad["days_since_last_upload"], 1)
        self.assertEqual(self.own["cadence"]["uploads_last_90_days"], 3)
        self.assertEqual(self.own["cadence"]["uploads_per_month_90d"], 1.0)
        self.assertEqual(self.own["cadence"]["longest_gap_days"], 30)

    def test_chapters_and_captions(self):
        self.assertEqual(self.rival["chapters_share"], round(100 * 15 / 62, 1))
        self.assertEqual(self.rival["manual_captions_share"], 0.0)
        self.assertEqual(self.own["manual_captions_share"], 100.0)

    def test_views_per_subscriber(self):
        self.assertEqual(self.rival["median_long_views_per_subscriber"], 0.125)
        self.assertEqual(self.own["median_long_views_per_subscriber"], 0.3)

    def test_title_patterns(self):
        patterns = {p["pattern"]: p for p in self.rival["title_patterns"]}
        self.assertEqual(patterns["how to"]["videos"], 30)      # the 30 even-numbered rival videos
        self.assertEqual(patterns["number"]["videos"], 1)       # "7 Mixing MISTAKES": episode numbers do not count
        self.assertIsNotNone(patterns["how to"]["share"])
        self.assertEqual(patterns["capitalised word"]["videos"], 1)
        self.assertIsNone(patterns["capitalised word"]["lift"])  # too few videos to compare

    def test_title_patterns_ignore_labels_and_read_one_form(self):
        self.assertEqual(self.rival["title_patterns_basis"], "long videos")
        self.assertEqual(self.rival["title_patterns_videos"], 61)   # shorts and the day-old video are left out
        self.assertNotRegex(channel_audit.title_text({"title": "Coffee Chat #23 #shorts"}), r"\d|shorts")
        self.assertEqual(channel_audit.title_text({"title": "Top 10 Grinders, Part 2"}).split(), ["Top", "10", "Grinders,"])
        self.assertNotRegex(channel_audit.title_text({"title": "Sunday Coffee Catch-Up 4"}), r"\d")
        for kept in ("Best Grinders 2026", "A Full Setup Under $200", "How to Fix Sour Espresso in 30 Seconds"):
            self.assertRegex(channel_audit.title_text({"title": kept}), r"\d", kept)
        words = [w["word"] for w in self.rival["top_title_words"]]
        self.assertNotIn("shorts", words)

    def test_videos_too_new_to_compare_are_listed(self):
        self.assertEqual([v["title"] for v in self.rival["too_new"]], ["Brand new upload"])
        self.assertEqual(self.own["too_new"], [])
        self.assertIn("Too new to compare", channel_audit.to_markdown(self.analysis))
        self.assertRegex(channel_audit.to_markdown(self.analysis), r"short-form\), published over \d+ days")

    def test_trend_leaves_out_the_newest_videos(self):
        self.assertEqual(self.rival["recent_vs_earlier_views"], 1.0)

    def test_length_buckets(self):
        buckets = {b["length"]: b for b in self.rival["length_buckets"]}
        self.assertEqual(buckets["10 to 20 min"]["videos"], 60)
        self.assertEqual(buckets["under 5 min"]["videos"], 1)

    def test_engagement_rates(self):
        self.assertEqual(self.own["median_like_rate_pct"], 5.0)
        self.assertEqual(self.rival["median_like_rate_pct"], 4.0)

    def test_empty_channel_does_not_break(self):
        self.assertEqual(self.empty["videos_analysed"], 0)
        self.assertIsNone(self.empty["median_views_long"])
        self.assertEqual(self.empty["outliers"], [])
        self.assertIsNone(self.empty["cadence"]["days_since_last_upload"])

    def test_markdown_and_rows_render(self):
        text = channel_audit.to_markdown(self.analysis)
        self.assertIn("Our Brand (you)", text)
        self.assertIn("7 Mixing MISTAKES Beginners Make", text)
        rows = channel_audit.summary_rows(self.analysis)
        self.assertEqual(rows[1]["outlier_count"], 2)
        json.dumps(self.analysis)   # must be serialisable


class CommandTests(unittest.TestCase):
    def test_full_run_writes_every_file(self):
        api = build_world()
        original = ytapi.http_get_json
        old_key = os.environ.get("YOUTUBE_API_KEY")
        ytapi.http_get_json = api
        os.environ["YOUTUBE_API_KEY"] = "test-key"
        try:
            with tempfile.TemporaryDirectory() as out:
                code = channel_audit.main(["collect", "--channels", "@rivalaudio", "--own", "@ourbrand", "--out", out])
                self.assertEqual(code, 0)
                self.assertEqual(channel_audit.main(["analyze", "--out", out]), 0)
                for name in ("01_channels.json", "02_analysis.json", "03_summary.md", "channel-summary.csv", "videos.csv"):
                    self.assertTrue(os.path.getsize(os.path.join(out, name)) > 0, name)
                with open(os.path.join(out, "01_channels.json"), encoding="utf-8") as f:
                    self.assertNotIn("test-key", f.read())
        finally:
            ytapi.http_get_json = original
            if old_key is None:
                os.environ.pop("YOUTUBE_API_KEY", None)
            else:
                os.environ["YOUTUBE_API_KEY"] = old_key

    def test_collect_without_key_explains_setup(self):
        old_key = os.environ.pop("YOUTUBE_API_KEY", None)
        try:
            with tempfile.TemporaryDirectory() as out:
                self.assertEqual(channel_audit.main(["collect", "--channels", "@x", "--out", out]), 2)
        finally:
            if old_key is not None:
                os.environ["YOUTUBE_API_KEY"] = old_key

    def test_analyze_without_data_explains(self):
        with tempfile.TemporaryDirectory() as out:
            self.assertEqual(channel_audit.main(["analyze", "--out", out]), 2)


if __name__ == "__main__":
    unittest.main()
