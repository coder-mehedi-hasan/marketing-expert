#!/usr/bin/env python3
"""Offline tests for caption_audit.py.

No network and no API key: the API is replaced by a fake that answers from
canned data shaped like real YouTube Data API v3 responses.

Run:
    python3 -m unittest test_caption_audit -v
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
import caption_audit as ca  # noqa: E402
import ytapi  # noqa: E402

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
OWN = "UC" + "o" * 22


def vid(n: int) -> str:
    return f"vid{n:08d}"


def api_video(n, caption="false", views=1000, days_old=100, duration="PT10M", title=None, live="none"):
    v = {
        "id": vid(n),
        "snippet": {"title": title or f"Video {n}", "description": "", "channelId": OWN, "channelTitle": "Tidewell Pumps",
                    "publishedAt": (NOW - timedelta(days=days_old)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "liveBroadcastContent": live},
        "statistics": {} if views is None else {"viewCount": str(views)},
        "contentDetails": {"duration": duration},
    }
    if caption is not None:
        v["contentDetails"]["caption"] = caption
    return v


class FakeApi:
    def __init__(self, videos, missing=(), direct=True, playlist=True):
        self.listed = [v["id"] for v in videos]
        self.videos = {v["id"]: v for v in videos if v["id"] not in missing}
        self.direct, self.playlist = direct, playlist

    def __call__(self, url):
        parsed = urllib.parse.urlparse(url)
        resource = parsed.path.rsplit("/", 1)[-1]
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        if resource == "channels":
            if "forHandle" in q and (not self.direct or q["forHandle"] != "@tidewell"):
                return {"items": []}
            return {"items": [{"id": OWN, "snippet": {"title": "Tidewell Pumps", "customUrl": "@tidewell"},
                               "statistics": {"hiddenSubscriberCount": True, "videoCount": str(len(self.listed))},
                               "contentDetails": {"relatedPlaylists": {"uploads": "UU" + OWN[2:]}}}]}
        if resource == "search":
            return {"items": [] if self.direct else [{"id": {"channelId": OWN}}]}
        if resource == "playlistItems":
            if not self.playlist:
                raise ytapi.ApiError(404, "playlistNotFound", "The playlist cannot be found.")
            start, size = int(q.get("pageToken", "0")), int(q["maxResults"])
            out = {"items": [{"contentDetails": {"videoId": i}} for i in self.listed[start:start + size]]}
            if start + size < len(self.listed):
                out["nextPageToken"] = str(start + size)
            return out
        if resource == "videos":
            return {"items": [self.videos[i] for i in q["id"].split(",") if i in self.videos]}
        raise AssertionError(f"unexpected resource {resource}")


def collect(api, max_videos=200, ref="@tidewell"):
    return ca.collect_channel(ytapi.YouTube(key="test-key", fetch=api, pause=0), ref, max_videos, now=NOW)


def from_list(text, **kw):
    return ca.collect_from_list(text.encode("utf-8"), now=NOW, **kw)


def row(n, captions, monthly=None, views=None, seconds=600, **kw):
    return ca.make_video(vid(n), captions, "blank", title=f"Video {n}", url="https://example.test/v", views=views,
                         views_per_month=monthly, duration_seconds=seconds, **kw)


def analyse(videos, **kw):
    return ca.analyse(ca.result("list", NOW, videos, **kw), now=NOW)


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = ca.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class ChannelTests(unittest.TestCase):
    def test_three_states_and_missing_field_is_not_no(self):
        data = collect(FakeApi([api_video(1, "true"), api_video(2, "false"), api_video(3, None)]))
        self.assertEqual([v["captions"] for v in data["videos"]], ["yes", "no", "not known"])
        self.assertTrue(data["videos"][2]["captions_why_not_known"])

    def test_cost_matches_what_is_announced(self):
        data = collect(FakeApi([api_video(n) for n in range(230)]))
        self.assertEqual(len(data["videos"]), 200)
        self.assertEqual(data["quota_units_used"], ca.upload_cost(200))
        self.assertEqual(ca.upload_cost(200), 9)
        self.assertEqual(ca.upload_cost(1), 3)
        self.assertTrue(ca.analyse(data, now=NOW)["older_videos_not_read"])

    def test_whole_channel_read(self):
        a = ca.analyse(collect(FakeApi([api_video(n) for n in range(5)])), now=NOW)
        self.assertFalse(a["older_videos_not_read"])

    def test_live_is_left_out_and_missing_details_are_listed(self):
        api = FakeApi([api_video(1), api_video(2, live="upcoming"), api_video(3, live="live"), api_video(4)], missing=[vid(4)])
        a = ca.analyse(collect(api), now=NOW)
        self.assertEqual(a["totals"]["videos"], 1)
        self.assertEqual(sorted(v["video_id"] for v in a["left_out"]), [vid(2), vid(3), vid(4)])

    def test_empty_channel(self):
        a = ca.analyse(collect(FakeApi([], playlist=False)), now=NOW)
        self.assertEqual(a["totals"]["videos"], 0)
        self.assertIsNone(a["first_batch"])
        self.assertIn("no videos", ca.to_markdown(a))

    def test_not_found_and_found_by_search(self):
        with self.assertRaises(ca.InputProblem):
            collect(FakeApi([]), ref="@typo")
        data = collect(FakeApi([api_video(1)], direct=False))
        self.assertIn("found by search", data["notes"][0])

    def test_hidden_views(self):
        data = collect(FakeApi([api_video(1, views=None)]))
        self.assertIsNone(data["videos"][0]["views"])
        self.assertEqual(ca.analyse(data, now=NOW)["ranked_by"], "published_at")


class AuditFileTests(unittest.TestCase):
    def setUp(self):
        video = ytapi.video_row(api_video(1, "true"), NOW)
        old = ytapi.video_row(api_video(2), NOW)
        del old["has_manual_captions"]
        self.data = {"created": NOW.isoformat(), "max_videos_per_channel": 50, "channels": [
            {"channel_id": "UCrival", "title": "Rival", "is_own": False, "videos": [ytapi.video_row(api_video(9), NOW)]},
            {"channel_id": OWN, "title": "Tidewell Pumps", "is_own": True, "videos": [video, video, old]},
        ]}

    def test_takes_own_channel(self):
        data = ca.collect_from_audit(self.data, now=NOW)
        self.assertEqual([(v["video_id"], v["captions"]) for v in data["videos"]], [(vid(1), "yes"), (vid(2), "not known")])
        self.assertEqual(data["quota_units_used"], 0)

    def test_channel_id_wins(self):
        data = ca.collect_from_audit(self.data, "UCrival", now=NOW)
        self.assertEqual([(v["video_id"], v["captions"]) for v in data["videos"]], [(vid(9), "no")])

    def test_problems_are_explained(self):
        with self.assertRaisesRegex(ca.InputProblem, "Rival"):
            ca.collect_from_audit(self.data, "UCother")
        self.data["channels"][1]["is_own"] = False
        with self.assertRaisesRegex(ca.InputProblem, "--channel-id"):
            ca.collect_from_audit(self.data)
        for bad in ({}, [], {"channels": []}):
            with self.assertRaises(ca.InputProblem):
                ca.collect_from_audit(bad)


class ListTests(unittest.TestCase):
    def test_caption_values(self):
        text = "Video ID,Status,Captions\n" + "\n".join(
            f"{vid(n)},published,{c}" for n, c in enumerate(["Yes", "no", "", "auto", "yes / no", "TRUE", "0"]))
        states = [v["captions"] for v in from_list(text)["videos"]]
        self.assertEqual(states, ["yes", "no", "not known", "not known", "not known", "yes", "no"])

    def test_duplicates(self):
        text = "\n".join(["URL,status,captions,views",
                          f"https://youtu.be/{vid(1)}?t=3,published,yes,10", f"https://www.youtube.com/watch?v={vid(1)},published,no,50",
                          f"{vid(2)},published,no,", f"https://youtube.com/shorts/{vid(2)},published,,",
                          f"{vid(3)},published,yes,", f"{vid(3)},published,yes,"])
        data = from_list(text)
        self.assertEqual([(v["video_id"], v["captions"]) for v in data["videos"]],
                         [(vid(1), "not known"), (vid(2), "no"), (vid(3), "yes")])
        self.assertEqual(data["videos"][0]["views"], 50)
        self.assertIn("3 video(s) appear on more than one row", " ".join(data["notes"]))

    def test_two_caption_columns_that_disagree(self):
        data = from_list(f"id,status,captions,subtitles\n{vid(1)},published,yes,no\n")
        self.assertEqual(data["videos"][0]["captions"], "not known")

    def test_statuses(self):
        text = "id,title,Status,captions\n" + "\n".join(
            f"{vid(n)},T{n},{s},no" for n, s in enumerate(["Published", "Draft", "PRIVATE", "unlisted", "", "in review", "scheduled"]))
        text += f"\n{vid(0)},T0,private,no\n,No link,published,no\n,,,\n"
        data = from_list(text)
        self.assertEqual([v["video_id"] for v in data["videos"]], [vid(3)])
        reasons = {v["title"]: v["reason"] for v in data["left_out"]}
        self.assertEqual(reasons["T1"], "draft")
        self.assertEqual(reasons["T2"], "private")
        self.assertEqual(reasons["T4"], "status is blank")
        self.assertIn("in review", reasons["T5"])
        self.assertIn("more than one status", reasons["T0"])
        self.assertIn("no YouTube video ID", reasons["No link"])
        self.assertEqual(len(data["left_out"]), 7)

    def test_status_column_is_needed_unless_assumed(self):
        text = f"id,captions\n{vid(1)},no\n"
        with self.assertRaisesRegex(ca.InputProblem, "--assume-published"):
            from_list(text)
        self.assertEqual(len(from_list(text, assume_published=True)["videos"]), 1)

    def test_assume_published_does_not_override_a_draft(self):
        data = from_list(f"id,status\n{vid(1)},draft\n{vid(2)},\n", assume_published=True)
        self.assertEqual([v["video_id"] for v in data["videos"]], [vid(2)])

    def test_headers(self):
        with self.assertRaisesRegex(ca.InputProblem, "id or url"):
            from_list("name,status\nx,published\n")
        with self.assertRaises(ca.InputProblem):
            from_list("\n\n")
        data = from_list(f"id;status;Captions writer;Views (last 28 days)\n{vid(1)};published;Ana;40\n")
        self.assertEqual(data["columns"]["not_used"], ["Captions writer", "Views (last 28 days)"])
        self.assertEqual(data["videos"][0]["captions"], "not known")
        self.assertIsNone(data["videos"][0]["views"])
        self.assertIn("No captions column", data["notes"][0])

    def test_own_reference_and_studio_link(self):
        data = from_list(f"id,url,status\nWEB-14,,published\nWEB-15,https://studio.youtube.com/video/{vid(5)}/edit,published\nTotal,,published\n")
        self.assertEqual([v["video_id"] for v in data["videos"]], ["WEB-14", vid(5)])
        self.assertIsNone(data["videos"][0]["url"])
        self.assertEqual(len(data["left_out"]), 1)

    def test_excel_encodings(self):
        text = f"id,title,status\n{vid(1)},Café,published\n"
        for enc in ("utf-8-sig", "cp1252", "utf-16"):
            self.assertEqual(ca.collect_from_list(text.encode(enc), now=NOW)["videos"][0]["title"], "Café", enc)

    def test_durations(self):
        for text, unit, want in (("12:34", None, 754), ("1:02:03", None, 3723), ("PT12M34S", None, 754), ("12 min", None, 720),
                                 ("1h 5m", None, 3900), ("90", "s", 90), ("1.5", "m", 90), ("12:34:00", None, None),
                                 ("soon", None, None), ("", None, None), ("0:00", None, None)):
            self.assertEqual(ca.parse_list_duration(text, unit)[0], want, text)
        self.assertEqual(ca.parse_list_duration("45", None), (None, True))

    def test_plain_number_lengths(self):
        def seconds(header, values, **kw):
            data = from_list(f"id,status,{header}\n" + "\n".join(f"{vid(n)},published,{v}" for n, v in enumerate(values)), **kw)
            return [v["duration_seconds"] for v in data["videos"]], " ".join(data["notes"])
        got, notes = seconds("duration", [45, 30])
        self.assertEqual(got, [None, None])
        self.assertIn("--duration-unit", notes)
        self.assertEqual(seconds("duration", [45, 30], duration_unit="minutes")[0], [2700, 1800])
        self.assertEqual(seconds("Length (min)", [45, 30])[0], [2700, 1800])
        self.assertEqual(seconds("duration_seconds", [45, 30])[0], [45, 30])
        self.assertEqual(seconds("duration", [45, 1860])[0], [45, 1860])   # 1,860 minutes is not possible

    def test_views_and_dates(self):
        for text, want in (("1,234", 1234), ("1234.0", 1234), ("1.2K", 1200), ("0", 0), ("1.234", None), ("-5", None), ("n/a", None)):
            self.assertEqual(ca.parse_views(text), want, text)
        self.assertEqual(ca.parse_list_date("Oct 2, 2026", NOW).month, 10)
        for text in ("03/04/2026", "2027-01-01", ""):
            self.assertIsNone(ca.parse_list_date(text, NOW), text)
        data = from_list(f"id,status,views,published\n{vid(1)},published,1000,2026-08-23\n{vid(2)},published,1000,\n")
        self.assertEqual([v["views_per_month"] for v in data["videos"]], [304, None])


class AnalyseTests(unittest.TestCase):
    def test_share_is_a_range_when_some_are_not_known(self):
        a = analyse([row(1, "yes"), row(2, "yes"), row(3, "no"), row(4, "not known"), row(5, "not known")])
        self.assertEqual((a["totals"]["share_lowest"], a["totals"]["share_highest"]), (40.0, 80.0))
        self.assertIn("40% to 80%", ca.to_markdown(a))
        self.assertEqual([g["video_id"] for g in a["gaps"]], [vid(3)])
        self.assertEqual(len(a["to_check"]), 2)

    def test_too_few_to_compare(self):
        c = ca.coverage("webinar", [row(n, "yes") for n in range(4)])
        self.assertIsNone(c["share_lowest"])
        self.assertIn("too few", ca.share_text(c))
        self.assertEqual(ca.share_text(ca.coverage("webinar", [row(n, "yes") for n in range(5)])), "100%")

    def test_forms_and_lengths(self):
        for seconds, tagged, want in ((60, False, "short"), (61, False, "long"), (180, True, "short"), (181, True, "long"), (None, True, "unknown")):
            self.assertEqual(ca.video_form({"duration_seconds": seconds, "hashtag_shorts": tagged}), want)
        self.assertEqual(ca.length_bucket({"duration_seconds": 300}), "over 1 to 5 min")
        self.assertEqual(ca.length_bucket({"duration_seconds": 3601}), "over 60 min")
        self.assertEqual(ca.length_bucket({}), "length not known")

    def test_types_merge_by_case(self):
        a = analyse([row(1, "yes", type="Webinar"), row(2, "no", type="webinar"), row(3, "no")])
        self.assertEqual([(c["kind"], c["videos"]) for c in a["by_type"]], [("Webinar", 2), ("type not given", 1)])
        self.assertEqual(analyse([row(1, "yes")])["by_type"], [])

    def test_first_batch_is_the_smallest_set(self):
        a = analyse([row(1, "no", 10, 10), row(2, "no", 30, 30), row(3, "no", 20, 20), row(4, "no", 40, 40, seconds=90),
                     row(5, "yes", 999, 999), row(6, "not known", 999, 999)])
        self.assertEqual([g["video_id"] for g in a["gaps"]], [vid(4), vid(2), vid(3), vid(1)])
        b = a["first_batch"]
        self.assertEqual((b["video_ids"], b["share_covered"], b["minutes"]), ([vid(4), vid(2)], 70.0, 11.5))
        self.assertEqual(a["minutes_to_caption"], 31.5)
        exact = analyse([row(1, "no", 50, 50), row(2, "no", 50, 50)])["first_batch"]
        self.assertEqual(exact["videos"], 1)          # exactly half is enough

    def test_ranking_never_mixes_measures(self):
        mostly_dated = [row(n, "no", 10 * n, 100) for n in range(1, 5)] + [row(9, "no", None, 1_000_000)]
        a = analyse(mostly_dated)
        self.assertEqual(a["ranked_by"], "views_per_month")
        self.assertEqual(a["gaps"][-1]["video_id"], vid(9))
        self.assertIn("1 video(s) with none have no monthly views figure", ca.to_markdown(a))
        a = analyse([row(1, "no", 10, 100), row(2, "no", None, 500), row(3, "no")])
        self.assertEqual((a["ranked_by"], [g["video_id"] for g in a["gaps"]]), ("views", [vid(2), vid(1), vid(3)]))
        self.assertIn("lifetime views", ca.to_markdown(a))

    def test_ranking_without_views(self):
        a = analyse([row(1, "no", published_at="2026-01-01T00:00:00+00:00"), row(2, "no"), row(3, "no", published_at="2026-05-01T00:00:00+00:00")])
        self.assertEqual([g["video_id"] for g in a["gaps"]], [vid(3), vid(1), vid(2)])
        self.assertIsNone(a["first_batch"])
        self.assertEqual(analyse([row(2, "no"), row(1, "no")])["ranked_by"], "none")
        self.assertIsNone(analyse([row(1, "no", 0, 0)])["first_batch"])

    def test_unknown_lengths_are_said(self):
        a = analyse([row(1, "no", seconds=None), row(2, "no", seconds=120)])
        self.assertEqual((a["minutes_to_caption"], a["none_with_length_not_known"]), (2.0, 1))
        self.assertIn("1 of them have no known length", ca.to_markdown(a))

    def test_titles_do_not_break_the_tables(self):
        v = row(1, "no", 5, 5)
        v["title"] = "Pumps | [2026]\nguide"
        self.assertIn(r"[Pumps \| \[2026\] guide](", ca.to_markdown(analyse([v])))


class CommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = os.path.join(tmp.name, "run [1]")
        self.dir = tmp.name

    def write(self, name, text):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_full_channel_run_writes_every_file(self):
        api = FakeApi([api_video(1, "true"), api_video(2, "false"), api_video(3, None)] + [api_video(n) for n in range(4, 40)])
        with mock.patch.object(ytapi, "http_get_json", api), mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": "test-key"}):
            code, text, _ = run("collect", "--channel", "@tidewell", "--out", self.out)
        self.assertEqual(code, 0)
        self.assertIn("up to 9 quota units", text)
        code, text, _ = run("analyze", "--out", self.out)
        self.assertEqual(code, 0)
        self.assertIn("Showing 25 of 37", text)
        for name in ("01_videos.json", "02_analysis.json", "03_summary.md", "caption-gaps.csv", "caption-to-check.csv"):
            with open(os.path.join(self.out, name), encoding="utf-8-sig") as f:
                content = f.read()
            self.assertTrue(content, name)
            self.assertNotIn("test-key", content)
        with open(os.path.join(self.out, "caption-gaps.csv"), encoding="utf-8-sig", newline="") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 37)
        with open(os.path.join(self.out, "caption-to-check.csv"), encoding="utf-8-sig", newline="") as f:
            self.assertEqual([r["video_id"] for r in csv.DictReader(f)], [vid(3)])

    def test_audit_file_run_does_not_overwrite_the_audit(self):
        path = self.write("01_channels.json", json.dumps({"channels": [
            {"channel_id": OWN, "title": "Tidewell Pumps", "is_own": True, "videos": [ytapi.video_row(api_video(1), NOW)]}]}))
        code, _, err = run("collect", "--from", path, "--out", self.dir)
        self.assertEqual(code, 2)
        self.assertIn("another tool's run", err)
        self.assertEqual(run("collect", "--from", path, "--out", self.out)[0], 0)
        self.assertEqual(run("analyze", "--out", self.out)[0], 0)

    def test_list_run_and_missing_status(self):
        path = self.write("videos.csv", f"id,captions\n{vid(1)},no\n")
        code, _, err = run("collect", "--from-csv", path, "--out", self.out)
        self.assertEqual(code, 2)
        self.assertEqual(len(err.strip().splitlines()), 1)
        self.assertFalse(os.path.exists(self.out))
        self.assertEqual(run("collect", "--from-csv", path, "--assume-published", "--out", self.out)[0], 0)
        self.assertEqual(run("analyze", "--out", self.out)[0], 0)

    def test_usage_problems(self):
        self.assertEqual(run("collect", "--from-csv", "/no/such/file.csv", "--out", self.out)[0], 2)
        self.assertEqual(run("collect", "--from", "/no/such/file.json", "--out", self.out)[0], 2)
        self.assertEqual(run("collect", "--channel", "@x", "--max-videos", "0", "--out", self.out)[0], 2)
        self.assertEqual(run("collect", "--channel", "@x", "--channel-id", OWN, "--out", self.out)[0], 2)
        self.assertEqual(run("analyze", "--out", self.out)[0], 2)
        with mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": ""}):
            self.assertEqual(run("collect", "--channel", "@x", "--out", self.out)[0], 2)

    def test_quota_error_is_explained(self):
        def refuse(url):
            raise ytapi.ApiError(403, "quotaExceeded", "Quota exceeded.")
        with mock.patch.object(ytapi, "http_get_json", refuse), mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": "test-key"}):
            code, _, err = run("collect", "--channel", "@tidewell", "--out", self.out)
        self.assertEqual(code, 1)
        self.assertIn("daily allowance", err)
        self.assertNotIn("test-key", err)


if __name__ == "__main__":
    unittest.main()
