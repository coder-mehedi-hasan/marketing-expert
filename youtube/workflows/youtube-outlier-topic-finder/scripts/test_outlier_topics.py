#!/usr/bin/env python3
"""Offline tests for outlier_topics.py.

No network and no API key: the API is replaced by a fake that answers from
canned data shaped like real YouTube Data API v3 responses.

Run:
    python3 -m unittest test_outlier_topics -v
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import outlier_topics as ot  # noqa: E402
import ytapi  # noqa: E402

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def quiet(*_):
    pass


def cid(letter: str) -> str:
    return "UC" + letter * 22


class FakeApi:
    """Answers channels, playlistItems, videos and search the way the real API does."""

    def __init__(self, now=NOW):
        self.now = now
        self.channels, self.handles, self.uploads, self.videos = {}, {}, {}, {}
        self.search_hit = None
        self.resources = []
        self.fail_after = None

    def add_channel(self, letter, title, subs, handle, hidden=False):
        i = cid(letter)
        stats = {"viewCount": "900000", "videoCount": "0", "hiddenSubscriberCount": hidden}
        if not hidden:
            stats["subscriberCount"] = str(subs)
        self.channels[i] = {
            "id": i, "snippet": {"title": title, "customUrl": handle, "publishedAt": "2021-01-01T00:00:00Z"},
            "statistics": stats, "contentDetails": {"relatedPlaylists": {"uploads": "UU" + i[2:]}},
        }
        self.handles[handle.lower()] = i
        self.uploads["UU" + i[2:]] = []

    def add_video(self, letter, vid, title, views, days_old, duration="PT8M", description="", live="none"):
        i = cid(letter)
        published = (self.now - timedelta(days=days_old)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.videos[vid] = {
            "id": vid,
            "snippet": {"title": title, "description": description, "channelId": i,
                        "channelTitle": self.channels[i]["snippet"]["title"], "publishedAt": published,
                        "liveBroadcastContent": live},
            "statistics": {} if views is None else {"viewCount": str(views)},
            "contentDetails": {"duration": duration, "caption": "false"},
        }
        self.uploads["UU" + i[2:]].append(vid)
        stats = self.channels[i]["statistics"]
        stats["videoCount"] = str(int(stats["videoCount"]) + 1)

    def __call__(self, url):
        parsed = urllib.parse.urlparse(url)
        resource = parsed.path.rsplit("/", 1)[-1]
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        if self.fail_after is not None and len(self.resources) >= self.fail_after:
            raise ytapi.ApiError(403, "quotaExceeded", "The request cannot be completed.")
        self.resources.append(resource)
        if resource == "channels":
            if "forHandle" in q:
                found = self.handles.get(q["forHandle"].lower())
                return {"items": [self.channels[found]]} if found else {}   # the API omits items when empty
            return {"items": [self.channels[i] for i in q.get("id", "").split(",") if i in self.channels]}
        if resource == "search":
            return {"items": [{"id": {"channelId": self.search_hit}}] if self.search_hit else []}
        if resource == "playlistItems":
            ids = self.uploads.get(q["playlistId"])
            if ids is None:
                raise ytapi.ApiError(404, "playlistNotFound", "The playlist cannot be found.")
            start, size = int(q.get("pageToken", "0")), int(q["maxResults"])
            out = {"items": [{"contentDetails": {"videoId": i}} for i in ids[start:start + size]]}
            if start + size < len(ids):
                out["nextPageToken"] = str(start + size)
            return out
        if resource == "videos":
            return {"items": [self.videos[i] for i in q["id"].split(",") if i in self.videos]}
        raise AssertionError(f"unexpected resource {resource}")


def build_world(now=NOW) -> FakeApi:
    """Three small home-brewing channels of different sizes, each with a normal result of its own."""
    api = FakeApi(now)
    for letter, title, subs, handle, usual in (
            ("a", "Kettle Lane", 5_000, "@kettlelane", 1_000),
            ("b", "Shed Brews", 40_000, "@shedbrews", 20_000),
            ("c", "Tiny Cellar", 2_000, "@tinycellar", 200)):
        api.add_channel(letter, title, subs, handle)
        for n in range(11):
            api.add_video(letter, f"{letter}{n}", f"Brew diary {n}", usual, 15 + n * 5)
    api.add_video("a", "aHit", "Why your beer tastes sour", 6_000, 20, description="Fixing a sour batch.")
    api.add_video("b", "bHit", "The sour batch problem", 60_000, 30)
    api.add_video("b", "bHit2", "Sour again? Check this", 100_000, 40)
    api.add_video("c", "cHit", "Brewing in a tiny flat", 1_000, 50)
    return api


def client(api, **kw):
    return ytapi.YouTube(key="test-key", fetch=api, pause=0, **kw)


def collected(api=None, refs=("@kettlelane", "@shedbrews", "@tinycellar")):
    return ot.collect(client(api or build_world()), list(refs), 50, now=NOW, log=quiet)


def label(scores, topics, exclude=()):
    rows = ot.topic_template(scores)
    for r in rows:
        r["topic"] = topics.get(r["video_id"], "")
        r["exclude"] = dict(exclude).get(r["video_id"], "")
    return rows


def plain_channel(views, subs=5_000, **fields):
    """A 01_channels.json channel built by hand, for arithmetic tests."""
    videos = [{"video_id": f"v{n}", "url": "u", "title": f"t{n}", "views": v, "duration_seconds": 400,
               "published_at": (NOW - timedelta(days=30)).isoformat(), "live": False} for n, v in enumerate(views)]
    return dict({"channel_id": "x", "title": "X", "subscribers": subs, "total_videos": len(videos), "videos": videos}, **fields)


def score_one(channel, **rules):
    return ot.score({"created": NOW.isoformat(), "channels": [channel]}, ot.make_rules(**rules), NOW)


class CollectTests(unittest.TestCase):
    def test_three_units_per_channel(self):
        yt = client(build_world())
        data = ot.collect(yt, ["@kettlelane", "@shedbrews"], 50, now=NOW, log=quiet)
        self.assertEqual(yt.units, 6)
        self.assertEqual([c["title"] for c in data["channels"]], ["Kettle Lane", "Shed Brews"])
        self.assertEqual(data["created"], NOW.isoformat())
        dates = [v["published_at"] for v in data["channels"][0]["videos"]]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_unknown_handle_is_skipped_without_a_search(self):
        api = build_world()
        api.search_hit = cid("a")
        data = collected(api, ["@typo", "@kettlelane", "@KettleLane"])
        self.assertEqual(data["not_found"], ["@typo"])
        self.assertEqual(len(data["channels"]), 1)
        self.assertNotIn("search", api.resources)

    def test_plain_name_is_searched_and_flagged(self):
        api = build_world()
        api.search_hit = cid("b")
        data = collected(api, ["Shed Brews Channel"])
        self.assertTrue(data["channels"][0]["matched_by_search"])
        # The lookup that found nothing, the upload list and the video details. The search is counted apart.
        self.assertEqual(data["quota_units_used"], 3)
        self.assertEqual(data["searches_used"], 1)

    def test_channel_without_uploads(self):
        api = build_world()
        api.add_channel("e", "Empty", 3_000, "@empty")
        del api.uploads["UU" + "e" * 22]
        data = collected(api, ["@empty"])
        self.assertEqual(data["channels"][0]["videos"], [])
        out = ot.score(data, ot.make_rules(), NOW)
        self.assertEqual(out["channels_left_out"][0]["reason"], "0 qualifying videos, under the 10 minimum")

    def test_quota_error_keeps_finished_channels(self):
        api = build_world()
        api.fail_after = 4
        data = collected(api)
        self.assertEqual([c["title"] for c in data["channels"]], ["Kettle Lane"])
        self.assertEqual(data["not_read"], ["@shedbrews", "@tinycellar"])
        self.assertIn("quota", data["stopped_early"])

    def test_budget_keeps_finished_channels(self):
        data = ot.collect(client(build_world(), budget=5), ["@kettlelane", "@shedbrews"], 50, now=NOW, log=quiet)
        self.assertEqual(len(data["channels"]), 1)
        self.assertEqual(data["not_read"], ["@shedbrews"])


class ScoreTests(unittest.TestCase):
    def test_each_video_is_measured_against_its_own_channel(self):
        scores = ot.score(collected(), ot.make_rules(), NOW)
        self.assertEqual([c["usual_views"] for c in scores["channels"]], [1_000, 20_000, 200])
        got = {v["video_id"]: v["multiple"] for v in ot.standouts_of(scores)}
        # 1,000 views stands out on Tiny Cellar; 20,000 views is ordinary on Shed Brews.
        self.assertEqual(got, {"aHit": 6.0, "bHit": 3.0, "bHit2": 5.0, "cHit": 5.0})
        kettle = scores["channels"][0]
        self.assertEqual(kettle["qualifying_videos"], 12)
        self.assertEqual(kettle["videos"][0]["views_per_subscriber"], 1.2)
        self.assertEqual(kettle["standout_share"], 8.3)

    def test_threshold_is_inclusive_and_uses_the_exact_multiple(self):
        scores = score_one(plain_channel([1_000] * 10 + [3_000, 2_999]))
        self.assertEqual([v["views"] for v in ot.standouts_of(scores)], [3_000])

    def test_median_of_an_even_count(self):
        scores = score_one(plain_channel([100, 200, 300, 400]), min_videos=4)
        self.assertEqual(scores["channels"][0]["usual_views"], 250)

    def test_form_rule_matches_the_channel_audit(self):
        cases = [(45, False, "short"), (60, False, "short"), (61, False, "long"), (120, True, "short"),
                 (180, True, "short"), (181, True, "long"), (0, True, "unknown")]
        for seconds, tagged, form in cases:
            self.assertEqual(ot.video_form({"duration_seconds": seconds, "hashtag_shorts": tagged}), form)

    def test_video_left_out_reasons(self):
        api = build_world()
        api.add_video("a", "live", "Live", 5, 20, live="live")
        api.add_video("a", "hidden", "No views", None, 20)
        api.add_video("a", "short", "Tip", 90_000, 20, duration="PT30S")
        api.add_video("a", "new", "New", 90_000, 13.9)
        api.add_video("a", "old", "Old", 90_000, 90.1)
        api.add_video("a", "edge1", "Edge", 1_000, 14)
        api.add_video("a", "edge2", "Edge", 1_000, 90)
        api.add_video("a", "nolength", "No length", 1_000, 20, duration="")
        scores = ot.score(collected(api, ["@kettlelane"]), ot.make_rules(), NOW)
        self.assertEqual({v["video_id"]: v["reason"] for v in scores["videos_left_out"]}, {
            "live": "live or upcoming", "hidden": "no public view count", "short": "short-form video",
            "new": "under 14 days old", "old": "over 90 days old", "nolength": "length unknown"})
        ids = {v["video_id"] for v in scores["channels"][0]["videos"]}
        self.assertTrue({"edge1", "edge2"} <= ids)

    def test_short_form_run(self):
        channel = plain_channel([100] * 10 + [900])
        for v in channel["videos"]:
            v["duration_seconds"] = 40
        self.assertEqual(len(ot.standouts_of(score_one(channel, form="short"))), 1)
        self.assertEqual(score_one(channel)["videos_left_out"][0]["reason"], "short-form video")

    def test_channel_left_out_reasons(self):
        ten = [100] * 10
        cases = [
            (plain_channel(ten, subs=999), "999 subscribers, under the 1,000 minimum"),
            (plain_channel(ten, subs=100_001), "100,001 subscribers, over the 100,000 maximum"),
            (plain_channel(ten, subs=None), "subscriber count is hidden"),
            (plain_channel(ten[:9]), "9 qualifying videos, under the 10 minimum"),
            (plain_channel([0] * 10), "usual views are zero, so no multiple can be worked out"),
            (plain_channel(ten, is_own=True), "the user's own channel"),
        ]
        for channel, reason in cases:
            scores = score_one(channel)
            self.assertEqual(scores["channels"], [])
            self.assertEqual(scores["channels_left_out"][0]["reason"], reason)
            self.assertEqual(len(scores["videos_left_out"]), len(channel["videos"]))   # nothing vanishes
        for edge in (1_000, 100_000):
            self.assertEqual(len(score_one(plain_channel(ten, subs=edge))["channels"]), 1)

    def test_include_hidden(self):
        api = build_world()
        api.add_channel("h", "Hidden", 0, "@hidden", hidden=True)
        for n in range(10):
            api.add_video("h", f"h{n}", "x", 100, 20 + n)
        data = collected(api, ["@hidden"])
        self.assertEqual(ot.score(data, ot.make_rules(), NOW)["channels"], [])
        kept = ot.score(data, ot.make_rules(include_hidden=True), NOW)["channels"][0]
        self.assertIsNone(kept["videos"][0]["views_per_subscriber"])

    def test_ages_count_from_the_day_of_collection(self):
        later = ot.score(collected(), ot.make_rules(), NOW + timedelta(days=60))
        self.assertEqual([c["qualifying_videos"] for c in later["channels"]], [12, 13, 12])

    def test_window_cut_short(self):
        self.assertTrue(score_one(plain_channel([1] * 10, total_videos=400))["channels"][0]["window_cut_short"])
        self.assertFalse(score_one(plain_channel([1] * 10))["channels"][0]["window_cut_short"])


class RankTests(unittest.TestCase):
    def setUp(self):
        self.scores = ot.score(collected(), ot.make_rules(), NOW)
        self.standouts = {v["video_id"]: v for v in ot.standouts_of(self.scores)}

    def test_two_channels_rank_and_one_channel_watches(self):
        rows = label(self.scores, {"aHit": "Sour batch", "bHit": "sour  batch!", "bHit2": "Sour batch", "cHit": "Small space"})
        result = ot.rank(self.scores, rows, NOW)
        top = result["ranked"][0]
        self.assertEqual((top["topic"], top["channel_count"], top["standout_videos"]), ("Sour batch", 2, 3))
        # Kettle Lane gives 6, Shed Brews gives the median of 3 and 5. The topic is the median of 6 and 4.
        self.assertEqual(top["median_multiple"], 5.0)
        self.assertEqual(top["label_spellings"], ["Sour batch", "sour batch!"])
        self.assertEqual([t["topic"] for t in result["watch_list"]], ["Small space"])

    def test_several_hits_on_one_channel_stay_on_the_watch_list(self):
        rows = label(self.scores, {"bHit": "Sour", "bHit2": "Sour"}, {"aHit": "paid ad", "cHit": "off-niche"})
        result = ot.rank(self.scores, rows, NOW)
        self.assertEqual(result["ranked"], [])
        self.assertEqual(result["watch_list"][0]["standout_videos"], 2)
        self.assertEqual(len(result["excluded"]), 2)

    def test_channels_with_the_same_name_count_separately(self):
        for c in self.scores["channels"]:
            for v in c["videos"]:
                v["channel"] = "Same name"
        result = ot.rank(self.scores, label(self.scores, dict.fromkeys(self.standouts, "One")), NOW)
        self.assertEqual(result["ranked"][0]["channel_count"], 3)

    def test_order(self):
        def video(vid, channel, multiple):
            return {"video_id": vid, "channel_id": channel, "channel": channel, "title": vid, "url": vid,
                    "multiple": multiple, "standout": True, "published_at": None}
        plan = {"wide": [("a", 3), ("b", 3), ("c", 3)], "high": [("a", 9), ("b", 9)],
                "more": [("a", 4), ("a", 4), ("b", 4)], "few": [("a", 4), ("b", 4)]}
        videos, rows = [], []
        for topic, hits in plan.items():
            for n, (channel, multiple) in enumerate(hits):
                videos.append(video(f"{topic}{n}", channel, multiple))
                rows.append({"video_id": f"{topic}{n}", "topic": topic})
        scores = {"rules": {}, "channels": [{"videos": videos}]}
        self.assertEqual(ot.check_topics(rows, {v["video_id"]: v for v in videos}), [])
        self.assertEqual([t["topic"] for t in ot.rank(scores, rows, NOW)["ranked"]], ["wide", "high", "more", "few"])

    def test_normalise_label(self):
        self.assertEqual(ot.normalise_label("  Noisy-Fridge!! "), "noisy fridge")
        self.assertEqual(ot.normalise_label("Don’t boil"), ot.normalise_label("dont boil"))
        self.assertEqual(ot.normalise_label("?!"), "")
        bangla = "রান্নার গ্যাস বাঁচানো"
        self.assertEqual(ot.normalise_label(bangla), ot.normalise_label(bangla + "।"))
        self.assertNotEqual(ot.normalise_label("কি"), ot.normalise_label("কা"))   # vowel signs are kept

    def test_every_problem_is_listed(self):
        rows = label(self.scores, {"aHit": "Sour", "bHit": " ?! ", "bHit2": "Sour"}, {"aHit": "ad"})
        rows = [r for r in rows if r["video_id"] != "cHit"] + [
            {"video_id": "a1", "topic": "Diary"}, dict(rows[0], video_id="bHit2", topic="Sour", exclude=""), "text"]
        text = "\n".join(ot.check_topics(rows, self.standouts))
        for expected in ("(aHit): has both", "(bHit): needs a topic", "(a1): not a standout", "(bHit2): the same video",
                         "cHit: standout missing", "not an object"):
            self.assertIn(expected, text)
        self.assertEqual(len(ot.check_topics({"rows": []}, {})), 1)

    def test_no_standouts(self):
        scores = score_one(plain_channel([100] * 10))
        self.assertEqual(ot.topic_template(scores), [])
        self.assertEqual(ot.rank(scores, [], NOW)["ranked"], [])


class CommandTests(unittest.TestCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ot.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_full_run_writes_every_file(self):
        api = build_world(ot.now_utc())
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ytapi, "http_get_json", api), \
                mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": "test-key"}):
            code, text, _ = self.run_cli("collect", "--channels", "@kettlelane", "@shedbrews", "@tinycellar", "@typo", "--out", tmp)
            self.assertEqual(code, 0)
            self.assertIn("Not found, skipped: @typo", text)
            code, text, _ = self.run_cli("score", "--out", tmp)
            self.assertEqual(code, 0)
            self.assertIn("| Shed Brews | 40,000 | 13 | 20,000 | 2 | 15.4% |", text)
            rows = ot.load_json(os.path.join(tmp, "03_topics.template.json"))
            self.assertEqual(next(r for r in rows if r["video_id"] == "aHit")["description_start"], "Fixing a sour batch.")

            topics = os.path.join(tmp, "03_topics.json")
            ot.save_json(topics, rows)                         # nothing filled in yet
            code, _, err = self.run_cli("rank", "--out", tmp)
            self.assertEqual(code, 2)
            self.assertEqual(err.count("needs a topic"), 4)
            self.assertFalse(os.path.exists(os.path.join(tmp, "04_ranked.json")))

            for r in rows:
                r["topic"] = "Sour batch" if r["video_id"] != "cHit" else ""
                r["exclude"] = "" if r["topic"] else "off-niche"
            ot.save_json(topics, rows)
            code, text, _ = self.run_cli("rank", "--out", tmp)
            self.assertEqual(code, 0)
            self.assertIn("| 1 | Sour batch | 2 |", text)
            with open(os.path.join(tmp, "topics.csv"), encoding="utf-8-sig", newline="") as f:
                self.assertEqual(next(csv.DictReader(f))["channel_names"], "Kettle Lane; Shed Brews")
            with open(os.path.join(tmp, "standouts.csv"), encoding="utf-8-sig", newline="") as f:
                self.assertEqual([r["status"] for r in csv.DictReader(f)], ["ranked"] * 3 + ["excluded"])
            for name in os.listdir(tmp):
                with open(os.path.join(tmp, name), encoding="utf-8") as f:
                    self.assertNotIn("test-key", f.read())

    def test_from_reuses_a_file_without_a_key(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ):
            os.environ.pop("YOUTUBE_API_KEY", None)
            source, out = os.path.join(tmp, "audit.json"), os.path.join(tmp, "run")
            data = collected()
            ot.save_json(source, data)
            self.assertEqual(self.run_cli("collect", "--from", source, "--out", out)[0], 0)
            self.assertEqual(ot.load_json(os.path.join(out, "01_channels.json")), json.loads(json.dumps(data)))
            self.assertEqual(self.run_cli("score", "--out", out)[0], 0)

    def test_input_problems_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ):
            os.environ.pop("YOUTUBE_API_KEY", None)
            bad = os.path.join(tmp, "bad.json")
            ot.save_json(bad, {"channels": [{"title": "no videos key"}]})
            for argv in (["collect", "--channels", "@x"], ["collect", "--channels", "@x", "--max-videos", "0"],
                         ["collect", "--from", bad], ["collect", "--from", os.path.join(tmp, "none.json")],
                         ["score"], ["rank"], ["score", "--min-subs", "10", "--max-subs", "5"],
                         ["score", "--min-age", "10", "--max-age", "5"], ["score", "--multiple", "1"],
                         ["score", "--min-videos", "0"]):
                code, _, err = self.run_cli(*argv, "--out", tmp)
                self.assertEqual(code, 2, argv)
                self.assertTrue(err.strip(), argv)


if __name__ == "__main__":
    unittest.main()
