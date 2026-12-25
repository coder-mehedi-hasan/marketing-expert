#!/usr/bin/env python3
"""Offline tests for sponsor_tracker.py.

No network and no API key: the API is replaced by a fake that answers from
canned data shaped like real YouTube Data API v3 responses.

Run:
    python3 -m unittest test_sponsor_tracker -v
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
import sponsor_tracker as st  # noqa: E402
import ytapi  # noqa: E402

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
DAILY = "UC" + "d" * 22
SMALL = "UC" + "s" * 22
HIDDEN = "UC" + "h" * 22
EMPTY = "UC" + "e" * 22


class FakeApi:
    def __init__(self, refuse_paid_part=False):
        self.channels, self.handles, self.uploads, self.videos = {}, {}, {}, {}
        self.refuse_paid_part = refuse_paid_part
        self.fail_videos_with = None
        self.calls = []

    def add_channel(self, cid, title, subs, handle, hidden=False):
        stats = {"viewCount": "1000", "videoCount": "10", "hiddenSubscriberCount": hidden}
        if not hidden:
            stats["subscriberCount"] = str(subs)
        self.channels[cid] = {
            "id": cid, "snippet": {"title": title, "customUrl": handle, "publishedAt": "2020-01-01T00:00:00Z"},
            "statistics": stats, "contentDetails": {"relatedPlaylists": {"uploads": "UU" + cid[2:]}},
        }
        self.handles[handle.lower()] = cid
        self.uploads["UU" + cid[2:]] = []

    def add_video(self, cid, vid, description, days_old=10, flag=None):
        published = (NOW - timedelta(days=days_old)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.videos[vid] = {
            "id": vid,
            "snippet": {"title": f"Video {vid}", "description": description, "channelId": cid, "publishedAt": published},
            "statistics": {"viewCount": "500"}, "contentDetails": {"duration": "PT8M"},
        }
        if flag is not None:
            self.videos[vid]["paidProductPlacementDetails"] = {"hasPaidProductPlacement": flag}
        self.uploads["UU" + cid[2:]].append(vid)

    def __call__(self, url):
        parsed = urllib.parse.urlparse(url)
        resource = parsed.path.rsplit("/", 1)[-1]
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        self.calls.append((resource, q))
        if resource == "channels":
            if "forHandle" in q:
                cid = self.handles.get(q["forHandle"].lower())
                return {"items": [self.channels[cid]] if cid else []}
            return {"items": [self.channels[i] for i in q["id"].split(",") if i in self.channels]}
        if resource == "search":
            if q["q"] == "oldname":
                return {"items": [{"id": {"channelId": SMALL}}]}
            return {"items": []}
        if resource == "playlistItems":
            if q["playlistId"] not in self.uploads:
                raise ytapi.ApiError(404, "playlistNotFound", "The playlist cannot be found.")
            ids = self.uploads[q["playlistId"]]
            start, size = int(q.get("pageToken", "0")), int(q["maxResults"])
            out = {"items": [{"contentDetails": {"videoId": i}} for i in ids[start:start + size]]}
            if start + size < len(ids):
                out["nextPageToken"] = str(start + size)
            return out
        if resource == "videos":
            if self.fail_videos_with:
                raise self.fail_videos_with
            if self.refuse_paid_part and "paidProductPlacementDetails" in q["part"]:
                raise ytapi.ApiError(400, "badRequest", "Unknown part.")
            ids = q["id"].split(",")
            assert len(ids) <= 50
            return {"items": [self.videos[i] for i in ids if i in self.videos]}
        raise AssertionError(f"unexpected resource {resource}")


LONG_START = "A long introduction to the video. " * 20     # pushes the sponsor line past ytapi's 300 characters


def build_world(**kw) -> FakeApi:
    api = FakeApi(**kw)
    api.add_channel(DAILY, "Desk Daily", 250_000, "@deskdaily")
    api.add_channel(SMALL, "Small Bench", 4_000, "@smallbench")
    api.add_channel(HIDDEN, "Quiet Loft", 0, "@quietloft", hidden=True)
    api.add_channel(EMPTY, "Empty Shelf", 50, "@emptyshelf")
    del api.uploads["UU" + EMPTY[2:]]
    for n in range(60):
        text = f"{LONG_START}\nThis video is sponsored by Kettleworks. Use code DESK10" if n < 10 else "Just a video."
        api.add_video(DAILY, f"d{n}", text, days_old=n, flag=n < 11)     # d10 is flagged and names nobody
    api.add_video(SMALL, "s0", "Thanks to Kettleworks.com for sponsoring this video!", days_old=3)
    api.add_video(SMALL, "s1", "Use code BENCH20 at checkout.\nAs an affiliate I earn a commission.", days_old=4)
    api.add_video(HIDDEN, "h0", "This video is not sponsored.", days_old=5)
    return api


def client(api, **kw):
    return ytapi.YouTube(key="test-key", fetch=api, pause=0, **kw)


def quiet(*_):
    pass


def guesses(text):
    return [s["guessed_name"] for s in st.scan_description(text)["strong"]]


def weak_kinds(text):
    return [w["kind"] for w in st.scan_description(text)["weak"]]


class HelperTests(unittest.TestCase):
    def test_tier_edges(self):
        cases = [(None, "unknown"), (0, "under 10,000"), (9_999, "under 10,000"), (10_000, "10,000 to 99,999"),
                 (99_999, "10,000 to 99,999"), (100_000, "100,000 to 999,999"), (1_000_000, "1 million or more")]
        for subs, tier in cases:
            self.assertEqual(st.tier_of(subs), tier, subs)

    def test_parse_subscribers(self):
        self.assertEqual(st.parse_subscribers("12,500"), 12_500)
        self.assertEqual(st.parse_subscribers("1.2M"), 1_200_000)
        self.assertEqual(st.parse_subscribers("0"), 0)
        for unknown in ("", None, "hidden", "about 5K"):
            self.assertIsNone(st.parse_subscribers(unknown))

    def test_name_must_be_a_whole_word(self):
        self.assertTrue(st.contains_name("acme", "Sponsored by ACME!"))
        self.assertTrue(st.contains_name("Acme", "Thanks to Acme’s team"))
        self.assertFalse(st.contains_name("Art", "Start with Kettleworks"))

    def test_spellings_share_a_key(self):
        self.assertEqual(len({st.sponsor_key(n) for n in ("Kettle Works", "KettleWorks.com", "Kettleworks's")}), 1)
        self.assertTrue(st.sponsor_key("??"))


class CollectTests(unittest.TestCase):
    def test_reads_full_descriptions_cheaply(self):
        yt = client(build_world())
        data = st.collect(yt, ["@deskdaily"], 50, now=NOW, log=quiet)
        self.assertEqual(yt.units, 3)       # lookup, playlist page, videos call
        self.assertEqual(len(data["videos"]), 50)
        self.assertIn("Kettleworks", data["videos"][0]["description"])
        self.assertEqual(data["videos"][0]["channel_id"], DAILY)
        self.assertEqual([data["videos"][i]["paid_promotion_flag"] for i in (0, 11)], [True, False])
        self.assertTrue(data["paid_flag_available"])

    def test_pages_past_fifty(self):
        self.assertEqual(len(st.collect(client(build_world()), ["@deskdaily"], 120, now=NOW, log=quiet)["videos"]), 60)

    def test_missing_flag_is_unknown_not_false(self):
        data = st.collect(client(build_world()), ["@smallbench"], 50, now=NOW, log=quiet)
        self.assertIsNone(data["videos"][0]["paid_promotion_flag"])

    def test_refused_paid_part_is_dropped_once(self):
        api = build_world(refuse_paid_part=True)
        data = st.collect(client(api), ["@deskdaily", "@smallbench"], 60, now=NOW, log=quiet)
        self.assertFalse(data["paid_flag_available"])
        self.assertEqual(len(data["videos"]), 62)
        refused = [q for r, q in api.calls if r == "videos" and "paidProductPlacementDetails" in q["part"]]
        self.assertEqual(len(refused), 1)

    def test_other_errors_are_not_retried(self):
        for error in (ytapi.ApiError(400, "badRequest", "API key not valid."), ytapi.ApiError(403, "quotaExceeded", "x")):
            api = build_world()
            api.fail_videos_with = error
            with self.assertRaises(ytapi.ApiError):
                st.collect(client(api), ["@deskdaily"], 50, now=NOW, log=quiet)
            self.assertEqual(sum(1 for r, _ in api.calls if r == "videos"), 1)

    def test_empty_hidden_unknown_and_repeated_channels(self):
        refs = ["@nobody", "@emptyshelf", "@quietloft", "@QuietLoft", "@oldname"]
        data = st.collect(client(build_world()), refs, 50, now=NOW, log=quiet)
        self.assertEqual(data["not_found"], ["@nobody"])
        by_title = {c["title"]: c for c in data["channels"]}
        self.assertEqual(sorted(by_title), ["Empty Shelf", "Quiet Loft", "Small Bench"])
        self.assertEqual(by_title["Empty Shelf"]["videos_read"], 0)
        self.assertTrue(by_title["Quiet Loft"]["subscribers_hidden"])
        self.assertIsNone(by_title["Quiet Loft"]["subscribers"])
        self.assertTrue(by_title["Small Bench"]["matched_by_search"])

    def test_budget_stop_keeps_finished_channels(self):
        data = st.collect(client(build_world(), budget=4), ["@deskdaily", "@smallbench"], 50, now=NOW, log=quiet)
        self.assertEqual([c["title"] for c in data["channels"]], ["Desk Daily"])
        self.assertIn("budget", data["stopped_early"])


class CsvTests(unittest.TestCase):
    def read(self, text):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "in.csv")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return st.collect_csv(path, NOW)

    def test_headers_any_case_and_order(self):
        data = self.read('\ufeffDescription,VIDEO_ID,Channel ID,Subscribers\n"Line one\nSponsored by Acme",v1,c1,"12,000"\n'
                         "x,v1,c1,\nno channel,v2,,\n")
        self.assertEqual(data["videos"][0]["description"], "Line one\nSponsored by Acme")
        self.assertEqual(data["channels"][0]["subscribers"], 12_000)
        self.assertEqual(data["channels"][0]["title"], "c1")
        self.assertEqual((len(data["videos"]), data["rows_skipped"]), (1, 2))
        self.assertFalse(data["paid_flag_available"])

    def test_semicolons_and_video_urls(self):
        data = self.read("video_id;channel_id;description\nhttps://www.youtube.com/watch?v=abcdefghijk;c1;hi, there\n")
        self.assertEqual(data["videos"][0]["video_id"], "abcdefghijk")
        self.assertEqual(data["videos"][0]["description"], "hi, there")

    def test_missing_column_is_named(self):
        with self.assertRaisesRegex(st.InputError, "description"):
            self.read("video_id,channel_id\nv1,c1\n")
        with self.assertRaises(st.InputError):
            self.read("")


class DetectTests(unittest.TestCase):
    def test_sponsor_wordings(self):
        cases = {
            "This video is sponsored by Acme VPN. Get it now": "Acme VPN",
            "Thanks to Acme Inc. for sponsoring this video!": "Acme Inc",
            "Thank you so much to our friends at Bolt & Co for sponsoring today's episode.": "Bolt & Co",
            "Kettle Labs is the sponsor of this video.": "Kettle Labs",
            "Made in partnership with Acme": "Acme",
            "Paid partnership with Acme | #ad": "Acme",
            "Brought to you by the team at Acme.com, try it": "Acme.com",
            "Big news: Acme sponsored this video": "Acme",
            "Acme, who sponsored this video, makes hats": "Acme",
            "Thanks to today’s sponsor, Acme!": "Acme",
            "This video is sponsored by https://www.acme.com/yt?x=1": "acme.com",
        }
        for text, name in cases.items():
            self.assertEqual(guesses(text), [name], text)

    def test_quote_is_the_exact_line(self):
        found = st.scan_description("Intro.\n  Hello all. Sponsored by Acme. Bye.  \nEnd")["strong"]
        self.assertEqual(found[0]["quoted_line"], "Hello all. Sponsored by Acme. Bye.")
        long_line = "Some words go here. " * 30 + "Sponsored by Acme. Bye."
        self.assertEqual(st.scan_description(long_line)["strong"][0]["quoted_line"], "Sponsored by Acme.")

    def test_name_on_the_next_line(self):
        text = "Today's sponsor:\n\nAcme - https://acme.com"
        found = st.scan_description(text)["strong"][0]
        self.assertEqual(found["guessed_name"], "Acme")
        self.assertIn(found["quoted_line"], text)

    def test_two_sponsors_and_repeats(self):
        self.assertEqual(guesses("Sponsored by Acme.\nPart two is sponsored by Bolt.\nSponsored by Acme."), ["Acme", "Bolt"])
        self.assertEqual(guesses("Thanks to our sponsor Acme for sponsoring this video"), ["Acme"])

    def test_weak_signals_are_never_strong(self):
        cases = {
            "Use my code SAVE20": "discount_code",
            "Get 15% off today": "discount_code",
            "As an affiliate I earn from links": "affiliate_link",
            "New desk tour #ad": "ad_tag",
            "This video is sponsored.": "ad_tag",
            "Contains paid promotion": "ad_tag",
            "Grab my new course": "own_shop",
            "They sent me this lamp for free": "gifted_product",
        }
        for text, kind in cases.items():
            self.assertEqual(weak_kinds(text), [kind], text)
            self.assertEqual(guesses(text), [], text)

    def test_lines_that_are_no_signal(self):
        for text in ("For sponsorship enquiries: me@example.com", "Become a sponsor of the channel", "",
                     "The source code is linked, use the code in the repo", "#adventure in the hills"):
            self.assertEqual(st.scan_description(text), {"strong": [], "weak": [], "denials": []}, text)

    def test_denials_are_kept_apart(self):
        found = st.scan_description("This video is not sponsored by anyone.\nNobody sponsored this video.")
        self.assertEqual((found["strong"], found["weak"], len(found["denials"])), ([], [], 2))
        self.assertEqual(guesses("This isn't a normal upload, it's sponsored by Acme"), ["Acme"])

    def test_flagged_without_a_name(self):
        data = st.collect(client(build_world()), ["@deskdaily", "@smallbench"], 50, now=NOW, log=quiet)
        found = st.detect(data, NOW)
        self.assertEqual([f["video_id"] for f in found["flagged_sponsor_not_named"]], ["d10"])
        self.assertEqual(found["flagged_sponsor_not_named"][0]["status"], "flagged, sponsor not named")
        self.assertEqual(len(found["candidates"]), 11)
        self.assertTrue(all(r["is_sponsor"] is None for r in st.judgment_template(found)))


def judged_world():
    data = st.collect(client(build_world()), ["@deskdaily", "@smallbench", "@quietloft", "@emptyshelf"], 50,
                      now=NOW, log=quiet)
    found = st.detect(data, NOW)
    rows = [dict(r, is_sponsor=True, sponsor=r["guessed_name"], category="Tea subscription")
            for r in st.judgment_template(found)]
    return data, found, rows


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.data, self.found, self.rows = judged_world()

    def problems(self):
        return st.check_judgments(self.rows, self.found, self.data)

    def test_good_rows_pass(self):
        self.assertEqual(self.problems(), [])

    def test_invented_name_and_quote_are_caught(self):
        self.rows[0]["sponsor"] = "Boltbank"
        self.rows[1].update(sponsor="Boltbank", quoted_line="Sponsored by Boltbank")
        text = "\n".join(self.problems())
        self.assertIn("not in the quoted line", text)
        self.assertIn("not in the video's description", text)

    def test_unfinished_rows_are_caught(self):
        self.rows[0]["is_sponsor"] = None
        self.rows[1]["is_sponsor"] = "false"
        self.rows[2]["sponsor"] = " "
        self.rows[3]["video_id"] = "s0"
        del self.rows[4]
        self.assertEqual(len(self.problems()), 5)
        self.rows = {"rows": []}
        self.assertEqual(len(self.problems()), 1)

    def test_agent_may_add_a_missed_sponsor(self):
        self.rows.append({"video_id": "s1", "quoted_line": "Use code BENCH20 at checkout.", "is_sponsor": True,
                          "sponsor": "bench20", "category": "", "note": "added"})
        self.assertEqual(self.problems(), [])
        self.rows[-1]["video_id"] = "zzz"
        self.assertEqual(len(self.problems()), 1)


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.data, self.found, self.rows = judged_world()

    def test_video_and_channel_shares(self):
        s = st.summarise(self.data, self.found, self.rows, NOW)
        o = s["overall"]
        self.assertEqual((o["videos_naming_sponsor"], o["videos"], o["video_share"]), (11, 53, 20.8))
        self.assertEqual((o["channels_naming_sponsor"], o["channels"], o["channel_share"]), (2, 3, 66.7))
        self.assertEqual(s["channels_with_no_videos"], ["Empty Shelf"])
        self.assertIn("Desk Daily holds 10 of the 11", o["warnings"][0])

    def test_tiers_and_warnings(self):
        tiers = {t["tier"]: t for t in st.summarise(self.data, self.found, self.rows, NOW)["tiers"]}
        self.assertEqual(list(tiers), ["under 10,000", "100,000 to 999,999", "unknown"])
        big = tiers["100,000 to 999,999"]
        self.assertEqual((big["video_share"], len(big["warnings"])), (20.0, 2))       # dominant channel, too few channels
        self.assertEqual(big["categories"], [{"category": "tea subscription", "videos": 10, "channels": 1, "sponsors": 1}])
        self.assertEqual(len(tiers["unknown"]["warnings"]), 2)                        # too few videos, too few channels

    def test_even_split_has_no_warning(self):
        block = {"videos": 20, "channels": 3, "videos_naming_sponsor": 4, "top_channel_videos": 2, "top_channel": "A"}
        self.assertEqual(st.group_warnings(block), [])

    def test_sponsor_spellings_merge_across_channels(self):
        s = st.summarise(self.data, self.found, self.rows, NOW)
        self.assertEqual(len(s["sponsors"]), 1)
        self.assertEqual((s["sponsors"][0]["channels"], s["sponsors"][0]["videos"]), (2, 11))
        self.assertEqual(s["sponsors"][0]["spellings"], ["Kettleworks", "Kettleworks.com"])

    def test_one_video_counts_a_sponsor_once(self):
        self.rows.append(dict(self.rows[0], candidate_id=None))
        self.assertEqual(st.summarise(self.data, self.found, self.rows, NOW)["overall"]["videos_naming_sponsor"], 11)

    def test_rejected_rows_and_weak_signals(self):
        for r in self.rows:
            r["is_sponsor"] = False
        s = st.summarise(self.data, self.found, self.rows, NOW)
        self.assertEqual(s["overall"]["videos_naming_sponsor"], 0)
        self.assertEqual(s["overall"]["warnings"], [])
        self.assertEqual(len(s["flagged_no_named_sponsor"]), 11)     # a rejected statement leaves the video unnamed
        weak = {w["kind"]: w["videos"] for w in s["weak_signals"]}
        self.assertEqual((weak["discount_code"], weak["affiliate_link"]), (11, 1))
        self.assertIn("No sponsor was named", st.to_markdown(s))

    def test_blank_category_is_unclear(self):
        self.rows[0]["category"] = ""
        s = st.summarise(self.data, self.found, self.rows, NOW)
        self.assertIn("unclear", [c["category"] for c in s["categories"]])
        self.assertEqual(len(s["sponsors_with_several_categories"]), 1)


class CommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = tmp.name

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = st.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def path(self, name):
        return os.path.join(self.out, name)

    def judge(self, **changes):
        rows = st.load_json(self.path("03_judgments.template.json"))
        st.save_json(self.path("03_judgments.json"),
                     [dict(r, is_sponsor=True, sponsor=r["guessed_name"], category="tea", **changes) for r in rows])

    def test_full_run_writes_every_file(self):
        with mock.patch.object(ytapi, "http_get_json", build_world()), \
                mock.patch.dict(os.environ, {"YOUTUBE_API_KEY": "test-key"}):
            code, _, err = self.run_main("collect", "--channels", "@deskdaily", "@smallbench", "--out", self.out)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.run_main("detect", "--out", self.out)[0], 0)
        code, _, err = self.run_main("report", "--out", self.out)      # not judged yet
        self.assertEqual(code, 2)
        self.assertIn("03_judgments.template.json", err)
        self.judge()
        code, text, err = self.run_main("report", "--out", self.out)
        self.assertEqual(code, 0, err)
        self.assertIn("11 of 52", text)
        for name in ("01_videos.json", "02_candidates.json", "03_judgments.template.json", "04_summary.json",
                     "04_summary.md", "sponsors.csv", "videos.csv"):
            with open(self.path(name), encoding="utf-8-sig") as f:
                content = f.read()
            self.assertTrue(content, name)
            self.assertNotIn("test-key", content)
        with open(self.path("videos.csv"), encoding="utf-8-sig", newline="") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 52)

    def test_bad_quote_stops_the_report(self):
        self.write_csv("Sponsored by Acme")
        self.run_main("collect", "--from-csv", self.path("in.csv"), "--out", self.out)
        self.run_main("detect", "--out", self.out)
        self.judge(quoted_line="Sponsored by Acme, the best")
        code, _, err = self.run_main("report", "--out", self.out)
        self.assertEqual(code, 2)
        self.assertIn("not in the video's description", err)
        self.assertFalse(os.path.exists(self.path("04_summary.json")))

    def write_csv(self, description):
        with open(self.path("in.csv"), "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["video_id", "channel_id", "description"], ["v1", "c1", description]])

    def test_csv_run_needs_no_key_and_no_candidates_needs_no_judging(self):
        self.write_csv("Nothing here")
        with mock.patch.dict(os.environ):
            os.environ.pop("YOUTUBE_API_KEY", None)
            self.assertEqual(self.run_main("collect", "--from-csv", self.path("in.csv"), "--out", self.out)[0], 0)
        self.run_main("detect", "--out", self.out)
        code, text, _ = self.run_main("report", "--out", self.out)
        self.assertEqual(code, 0)
        self.assertIn("flag was not available", text)

    def test_input_problems_exit_2(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("YOUTUBE_API_KEY", None)
            self.assertEqual(self.run_main("collect", "--channels", "@x", "--out", self.out)[0], 2)
        self.assertEqual(self.run_main("collect", "--channels", "@x", "--max-videos", "0", "--out", self.out)[0], 2)
        self.assertEqual(self.run_main("collect", "--from-csv", self.path("none.csv"), "--out", self.out)[0], 2)
        self.assertEqual(self.run_main("detect", "--out", self.out)[0], 2)
        self.assertEqual(self.run_main("report", "--out", self.out)[0], 2)


if __name__ == "__main__":
    unittest.main()
