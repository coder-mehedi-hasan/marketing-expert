"""Tests for social_calendar.py. Offline, no waiting. The shop, its posts and its pages are invented."""
from __future__ import annotations

import ast
import contextlib
import csv
import glob
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import social_calendar as sc  # noqa: E402

TODAY = "2026-12-26"
START = date(2027, 1, 4)        # a Monday
SITE = "https://shop.example.com"


def network(name="linkedin", per_week=3, **more):
    return {"name": name, "posts_per_week": per_week, "weekdays": [], "time": "", "formats": {"text": 1}, "links": "in_post", "max_chars": None,
            "hashtags_max": None, "note": "", **more}


def item(item_id="i01", kind="moment", **more):
    return {"id": item_id, "kind": kind, "title": f"Title {item_id}", "url": "", "date": "", "end_date": "", "pillar": "Tips", "platforms": [], "promo": False,
            "notes": "", "source": "", "post": "", **more}


def a_brief(**more):
    return {"window": {"start": START.isoformat(), "weeks": 4}, "goal": "engagement", "voice": "Plain.", "facts": [], "platforms": [network()],
            "pillars": [{"name": "Tips", "share": 60, "about": "", "words": ["clean", "store"]}, {"name": "News", "share": 40, "about": "", "words": ["sale", "new in"]}],
            "promo": {"max_share": None}, "capacity": {"videos_per_week": None, "images_per_week": None, "lead_days": 3}, "avoid_dates": [],
            "rules": {"min_days_same_item": 14, "max_per_day": 1}, "items": [], **more}


def sentence(n: int) -> str:
    """A text of its own for each post, so that no two are alike."""
    words = "amber birch cedar delta ember fjord grove heath inlet jetty knoll ledge marsh north oasis prairie quarry ridge shore thorn".split()
    return " ".join(words[(n * k + k * k) % 20] + chr(97 + n % 26) + chr(97 + k) for k in range(1, 9)) + "."


class Folder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        self.run_dir = os.path.join(self.dir, "run")
        os.mkdir(self.run_dir)

    def path(self, name):
        return os.path.join(self.run_dir, name)

    def save(self, name, data):
        path = name if os.path.isabs(name) else self.path(name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(data if isinstance(data, str) else json.dumps(data))
        return path

    def load(self, name):
        with open(self.path(name), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name):
        with open(self.path(name), encoding="utf-8", newline="") as f:
            return f.read()

    def table(self, name):
        return list(csv.DictReader(io.StringIO(self.text(name).lstrip("\ufeff"), newline="")))

    def run_main(self, command, *more, expect=0, today=TODAY):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sc.main([command, "--out", self.run_dir, *map(str, more)], now=lambda: datetime.fromisoformat(today + "T10:00"))
        self.assertEqual(code, expect, out.getvalue() + err.getvalue())
        return out.getvalue() if expect == 0 else err.getvalue()

    # -- shortcuts for the steps

    def slots(self, brief=None, **more):
        self.save("01_brief.json", brief or a_brief(**more))
        self.run_main("slots", "--force")
        return self.load("03_slots.json")

    def filled(self, change=None, **more):
        """Slots for a brief and a filled calendar. `change` maps a slot number to fields."""
        self.slots(**more)
        calendar = self.load("03_calendar.template.json")
        for n, post in enumerate(calendar["posts"]):
            post.update(status="ready", text=sentence(n), link="", link_pending=False)
            post.update((change or {}).get(n, {}))
        return self.save("03_calendar.json", calendar) and calendar

    def finalize(self, change=None, expect=0, **more):
        self.filled(change, **more)
        out = self.run_main("finalize", "--force", expect=expect)
        return self.load("04_calendar.json") if expect == 0 else out

    def lines(self, calendar, kind):
        return [c["line"] for c in calendar["checks"] if c["kind"] == kind]


# ---------------------------------------------------------------------------
# Small parts
# ---------------------------------------------------------------------------

class CountingTest(unittest.TestCase):
    def test_x(self):
        for text, count in (("hello", 5), ("a https://example.com/a/very/long/address/that/goes/on b", 27), ("\U0001F44D\U0001F3FD", 2),
                            ("\U0001F468\u200d\U0001F469\u200d\U0001F467", 2), ("\u30b3\u30fc\u30d2\u30fc", 8), ("e\u0301", 1), ("\u201chi\u201d", 4)):
            with self.subTest(text):
                self.assertEqual(sc.x_length(text), count)

    def test_the_stop_after_a_link_counts(self):
        self.assertEqual(sc.x_length("https://example.com."), 24)

    def test_threads_counts_emoji_in_bytes(self):
        self.assertEqual(sc.threads_length("ab\U0001F44D"), 6)
        self.assertEqual(sc.threads_length("\u00e9\u00e9"), 2)

    def test_tiktok_counts_code_units(self):
        self.assertEqual(sc.utf16_length("a\U0001F44D"), 3)

    def test_bluesky_counts_what_is_seen(self):
        for text in ("e\u0301", "\U0001F44D\U0001F3FD", "\U0001F468\u200d\U0001F469\u200d\U0001F467", "\U0001F1E9\U0001F1EA", "\u2764\ufe0f"):
            self.assertEqual(sc.grapheme_length(text), 1)
        self.assertEqual(sc.grapheme_length("\U0001F1E9\U0001F1EA\U0001F1EB\U0001F1F7"), 2)

    def test_the_brief_goes_before_the_known_limit(self):
        self.assertEqual(sc.limit_for({"name": "x", "max_chars": 200}, "text"), (200, "x", "your brief"))
        self.assertEqual(sc.limit_for({"name": "x"}, "text")[0], 280)
        self.assertEqual(sc.limit_for({"name": "tiktok"}, "carousel")[0], 4000)
        self.assertEqual(sc.limit_for({"name": "tiktok"}, "short_video")[0], 2200)
        for name in ("facebook", "google-business", "our-forum"):
            self.assertIsNone(sc.limit_for({"name": name}, "text")[0])


class SmallPartsTest(unittest.TestCase):
    def test_largest_remainder(self):
        self.assertEqual(sc.largest_remainder(10, {"a": 1, "b": 1, "c": 1}), {"a": 4, "b": 3, "c": 3})
        self.assertEqual(sc.largest_remainder(0, {"a": 1}), {"a": 0})

    def test_rotation_mixes(self):
        self.assertEqual(sorted(sc.rotation({"image": 2, "video": 1}, 6)), ["image"] * 4 + ["video"] * 2)
        self.assertNotIn("videovideo", "".join(sc.rotation({"image": 2, "video": 1}, 6)))
        self.assertEqual(sc.rotation({}, 2), ["", ""])

    def test_pillars_by_words(self):
        pillars = [{"name": "Tips", "words": ["descale", "steam"]}, {"name": "News", "words": ["sale", "new in"]}]
        self.assertEqual(sc.pillar_of("Descaling and steaming on sale", pillars), ("Tips", ""))
        self.assertEqual(sc.pillar_of("Descale it, sale", pillars), ("", "tie"))
        self.assertEqual(sc.pillar_of("Hello", pillars), ("", "no hit"))
        self.assertEqual(sc.pillar_of("New in: a jug", pillars)[0], "News")

    def test_link_key(self):
        self.assertEqual(sc.link_key("https://www.example.com/a/?utm_source=x"), sc.link_key("http://example.com/a"))
        self.assertNotEqual(sc.link_key("https://example.com/a?id=1"), sc.link_key("https://example.com/a?id=2"))

    def test_addresses_of_this_machine(self):
        for url in ("http://127.0.0.1:8765/a", "http://localhost/a", "https://shop.test/", "http://[::1]:80/"):
            self.assertTrue(sc.is_this_machine(url), url)
        for url in (SITE, "https://test.example.com/", "https://localhost.example.com/a", ""):
            self.assertFalse(sc.is_this_machine(url), url)

    def test_cells_cannot_become_formulas(self):
        self.assertEqual(sc._cell("=1+1"), "'=1+1")
        self.assertEqual(sc._cell(None), "")

    def test_no_script_can_reach_a_network(self):
        banned = {"urllib", "http", "socket", "ssl", "ftplib", "smtplib", "subprocess"}
        for path in glob.glob(os.path.join(HERE, "*.py")):
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read())
            used = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
            used |= {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
            self.assertFalse(used & banned, path)


class StepsTest(unittest.TestCase):
    DAY = date(2027, 1, 14)

    def ranges(self, kind, **more):
        return [(s["role"], (s["first"] - self.DAY).days, (s["last"] - self.DAY).days) for s in sc.item_steps(item(kind=kind, date="2027-01-14", **more))]

    def test_every_kind(self):
        self.assertEqual(self.ranges("new_page"), [("launch", 0, 0), ("second_angle", 3, 7)])
        self.assertEqual(self.ranges("updated_page"), [("update", 0, 3)])
        self.assertEqual(self.ranges("launch"), [("teaser", -7, -3), ("reminder", -1, -1), ("day", 0, 0), ("follow_up", 2, 5)])
        self.assertEqual(self.ranges("event"), [("announce", -14, -8), ("reminder", -2, -1), ("day", 0, 0), ("recap", 1, 3)])
        self.assertEqual(self.ranges("offer", end_date="2027-01-20"), [("open", 0, 0), ("last_call", 6, 6)])
        self.assertEqual(self.ranges("offer", end_date="2027-01-21"), [("open", 0, 0), ("reminder", 3, 3), ("last_call", 7, 7)])
        self.assertEqual(self.ranges("moment"), [("moment", 0, 0)])
        self.assertEqual([s["role"] for k in ("evergreen", "idea", "repeat") for s in sc.item_steps(item(kind=k))], ["reshare", "idea", "repeat"])


# ---------------------------------------------------------------------------
# brief
# ---------------------------------------------------------------------------

class BriefTest(Folder):
    def plan(self, folder, name, text):
        self.save(os.path.join(self.dir, folder, name), text)
        return os.path.join(self.dir, folder)

    def brief(self, *more, **kw):
        out = self.run_main("brief", *more, **kw)
        return out, (self.load("01_brief.template.json") if not kw.get("expect") else None)

    def test_defaults(self):
        _, form = self.brief("--platform", "LinkedIn", "--platform", "twitter")
        self.assertEqual(form["window"], {"start": "2026-12-28", "weeks": 4})
        self.assertEqual([p["name"] for p in form["platforms"]], ["linkedin", "x"])

    def test_topics(self):
        folder = self.plan("t", "topics.csv", "decision,title,main_question,target_page,ends_on,brief\nnew,How to clean,How?,,2027-01-08,briefs/01.md\n"
                           f"expand,Storing,Where?,{SITE}/store,2027-01-09,\nskip,Old,No?,,2027-01-09,\nnew,Later,When?,,2027-06-01,\n")
        out, form = self.brief("--topics", folder, "--start", START)
        self.assertEqual([(i["kind"], i["date"], i["url"]) for i in form["items"]], [("new_page", "2027-01-08", ""), ("updated_page", "2027-01-09", f"{SITE}/store")])
        self.assertIn("briefs/01.md", form["items"][0]["notes"])
        self.assertIn("4 rows read, 2 became items, 1 outside the window", out)

    def test_gaps(self):
        folder = self.plan("g", "gap-plan.csv", "decision,title,angle,angle_confirmed,target_page,ends_on\nwrite,Decaf,We tested it.,false,,2027-01-08\n"
                           f"expand,Jugs,Sizes.,true,{SITE}/jugs,2027-01-08\nleave,No,,,,2027-01-08\n")
        items = self.brief("--gaps", folder, "--start", START)[1]["items"]
        self.assertEqual([i["kind"] for i in items], ["new_page", "updated_page"])
        self.assertIn("not confirmed", items[0]["notes"])
        self.assertNotIn("not confirmed", items[1]["notes"])

    def test_refresh_leaves_retitles_out(self):
        rows = "".join(f"{a},{SITE}/{a},{a.title()},,2027-01-08\n" for a in ("update", "expand", "rewrite", "retitle", "keep"))
        items = self.brief("--refresh", self.plan("r", "refresh-plan.csv", "action,url,title,new_title,ends_on\n" + rows), "--start", START)[1]["items"]
        self.assertEqual([i["title"] for i in items], ["Update", "Expand", "Rewrite"])

    def audit(self, clicks=("5", "90", "")):
        return self.plan("a", "blog-audit.csv", "action,url,title,clicks\n" + "".join(f"keep,{SITE}/p{n},Page {n},{c}\n" for n, c in enumerate(clicks)) + f"merge,{SITE}/m,M,99\n")

    def test_audit_takes_kept_pages_by_clicks(self):
        items = self.brief("--audit", self.audit(), "--evergreen", 1)[1]["items"]
        self.assertEqual([(i["kind"], i["url"]) for i in items], [("evergreen", f"{SITE}/p1")])
        self.assertEqual(len(self.brief("--audit", self.audit())[1]["items"]), 2)

    def test_audit_without_traffic(self):
        out, form = self.brief("--audit", self.audit(("", "")))
        self.assertEqual(form["items"], [])
        self.assertIn("traffic", out)

    def test_a_folder_without_its_file(self):
        self.assertIn("topics.csv", self.run_main("brief", "--topics", self.dir, expect=2))

    def test_own_list(self):
        path = self.save("own.csv", "kind,title,date,end_date,platforms,promo,notes\noffer,Sale,2027-01-05,2027-01-09,linkedin; x,yes,Ten off\n")
        got = self.brief("--items", path, "--start", START)[1]["items"][0]
        self.assertEqual((got["kind"], got["platforms"], got["promo"], got["notes"]), ("offer", ["linkedin", "x"], True, "Ten off"))
        path = self.save("own.json", [{"kind": "moment", "title": "Open day", "date": "2027-01-05"}])
        self.assertEqual(self.brief("--items", path, "--start", START)[1]["items"][0]["title"], "Open day")

    def test_own_list_names_every_problem(self):
        err = self.run_main("brief", "--items", self.save("own.csv", "kind,title,date\nparty,A,2027-01-05\nmoment,,05/06/2027\n"), expect=2)
        for word in ("party", "title is missing", "05/06/2027", "3 problems"):
            self.assertIn(word, err)

    def test_a_filled_brief_is_safe(self):
        self.save("01_brief.json", a_brief())
        self.assertIn("--force", self.run_main("brief", expect=2))
        self.brief("--force")
        self.assertEqual(self.load("01_brief.json"), a_brief())

    def test_test_addresses_are_pointed_out(self):
        folder = self.plan("a", "blog-audit.csv", "action,url,title,clicks\nkeep,http://127.0.0.1:8765/a,A,5\n")
        self.assertIn("only on one computer", self.brief("--audit", folder)[0])

    def test_carried_titles(self):
        post = {"item_title": "", "text": "", "pillar": "Tips", "needs": "the price of the new jug", "platform": "x"}
        self.assertEqual(sc.carried_title({**post, "text": "First line\nSecond"}), "First line")
        self.assertEqual(sc.carried_title(post), "A post about Tips")
        self.assertEqual(sc.carried_title({**post, "pillar": ""}), "the price of the new jug")

    def test_only_a_reshare_with_an_address_stays_a_page(self):
        base = {"slot": "s001", "status": "needs_input", "needs": "a photo from the shop", "date": "2027-01-05", "item_title": "T", "text": "", "pillar": "Tips",
                "platform": "x", "promo": False, "link_pending": False}
        for role, link, kind in (("reshare", f"{SITE}/a", "evergreen"), ("reshare", "", "idea"), ("recap", f"{SITE}/a", "idea"), ("moment", "", "idea"), ("original", "", "idea")):
            (got,), _ = sc.carried_items({"posts": [{**base, "role": role, "link": link}]}, None)
            self.assertEqual((got["kind"], got["url"], got["carried"]), (kind, link, True), role)

    def test_a_page_rests_by_title_too(self):
        self.finalize(items=[item("i01", "evergreen", url="https://new.example.com/other", title="page  0")])
        old, self.run_dir = self.run_dir, os.path.join(self.dir, "next")
        out, form = self.brief("--previous", old, "--start", "2027-02-01", "--audit", self.audit())
        self.assertNotIn("Page 0", [i["title"] for i in form["items"]])
        self.assertIn("1 page rests: shared in the last 60 days", out)

    def test_previous(self):
        self.finalize({0: {"status": "needs_input", "needs": "the price from the owner", "text": "Half"}, 1: {"link": f"{SITE}/p1", "text": f"See {SITE}/p1"}},
                      facts=["We opened in 2022."])
        calendar = self.load("04_calendar.json")
        self.save("05_review.json", {"posts": [{"slot": p["slot"], "status": {0: "not_planned_to_post", 2: "not_found", 3: "outside_export"}.get(n, "posted")}
                                               for n, p in enumerate(sorted(calendar["posts"], key=lambda p: p["slot"]))]})
        old, self.run_dir = self.run_dir, os.path.join(self.dir, "next")
        out, form = self.brief("--previous", old, "--start", "2027-02-01", "--audit", self.audit())
        carried = [i for i in form["items"] if i.get("carried")]
        self.assertEqual([i["source"] for i in carried], ["last calendar, s001", "last calendar, s003"])
        self.assertEqual(carried[0]["carried_text"], "Half")
        self.assertEqual({i["kind"] for i in carried}, {"idea"})
        self.assertEqual((form["facts"], form["platforms"][0]["posts_per_week"], form["voice"]), (["We opened in 2022."], 3, "Plain."))
        self.assertNotIn(f"{SITE}/p1", [i["url"] for i in form["items"]])
        self.assertIn(f"{SITE}/p0", [i["url"] for i in form["items"]])
        self.assertIn("outside the export", out)


# ---------------------------------------------------------------------------
# learn
# ---------------------------------------------------------------------------

def export(rows, columns="Date,Post text,Post type,Impressions,Likes,Comments,Shares,Saves,Clicks") -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(columns.split(","))
    writer.writerows(rows)
    return out.getvalue()


def row(day, text="Hello there", fmt="Text", seen=1000, likes=10, comments=0, shares=0, saves=0, clicks=1):
    return [day if isinstance(day, str) else day.isoformat(), text, fmt, seen, likes, comments, shares, saves, clicks]


class LearnTest(Folder):
    def learn(self, rows, *more, name="linkedin", **kw):
        text = rows if isinstance(rows, str) else export(rows)
        self.out = self.run_main("learn", "--posts", f"{name}={self.save(name + '.csv', text)}", *more, **kw)
        if kw.get("expect"):
            return self.out
        self.facts = self.load("02_learn.json")
        return self.facts["networks"][name]

    def days(self, n, step=1):
        return [date(2026, 10, 1) + timedelta(days=i * step) for i in range(n)]

    def group(self, facts, kind, value):
        return next(g for g in facts["groups"] if g["group"] == kind and g["value"] == value)

    def test_numbers(self):
        facts = self.learn([row(d, likes=10 + i, comments=1, shares=2, saves=3) for i, d in enumerate(self.days(12))], "--exported", "2026-12-01")
        first = self.facts["posts"][0]
        self.assertEqual((first["seen"], first["interactions"], first["rate"]), (1000, 16, 0.016))
        self.assertEqual((facts["measure"], facts["seen_from"], facts["interactions_from"]), ("rate", "impressions", ["likes", "comments", "shares", "saves"]))
        self.assertAlmostEqual(first["index"], 16 / 21.5, places=5)

    def test_measures(self):
        rows = [row(d) for d in self.days(12)]
        self.assertEqual(self.learn(rows, "--goal", "reach")["measure"], "seen")
        self.assertEqual(self.learn(rows, "--goal", "clicks")["measure"], "clicks")
        no_clicks = self.learn([r[:-1] + [""] for r in rows], "--goal", "clicks")
        self.assertEqual(no_clicks["measure"], "seen")
        self.assertIn("no clicks", no_clicks["why"])
        self.assertEqual(self.learn([row(d, seen="" if i < 3 else 1000) for i, d in enumerate(self.days(12))], "--exported", "2026-12-01")["measure"], "interactions")
        self.assertEqual(self.learn([row(d, seen=99 if i < 2 else 1000) for i, d in enumerate(self.days(12))], "--exported", "2026-12-01")["measure"], "rate")

    def test_no_result_at_all(self):
        facts = self.learn(export([[d.isoformat(), "Hello"] for d in self.days(12)], "Date,Post text"))
        self.assertEqual(facts["measure"], "")
        self.assertEqual(facts["cadence"]["weekdays"]["thu"], 2)

    def test_own_total_only_without_parts(self):
        text = export([[d.isoformat(), 500, 9] for d in self.days(12)], "Date,Impressions,Engagements")
        self.assertEqual(self.learn(text)["interactions_from"], ["engagements"])

    def test_unknown_is_not_zero(self):
        self.learn([row(d, likes="-" if not i else 5) for i, d in enumerate(self.days(12))])
        self.assertIsNone(self.facts["posts"][0]["interactions"])
        self.assertEqual(self.table("posts.csv")[0]["interactions"], "")

    def test_fresh_posts_count_for_pace_only(self):
        facts = self.learn([row(d) for d in self.days(12)], "--exported", "2026-10-13")
        self.assertEqual((facts["posts_in_period"], facts["compared"], facts["too_fresh"]), (12, 10, 2))
        self.assertIn("before the latest post", self.learn([row(d) for d in self.days(12)], "--exported", "2026-10-01", expect=2))

    def test_pace(self):
        pace = self.learn([row("2026-10-05"), row("2026-10-07"), row("2026-10-18")])["cadence"]
        self.assertEqual((pace["full_weeks"], pace["median_a_week"]), (2, 1.5))
        self.assertEqual(pace["longest_gap"], {"days": 11, "from": "2026-10-07", "to": "2026-10-18"})

    def test_finding_at_its_thresholds(self):
        for index, above, n, rest, expected in (
                (1.25, 0.6, 5, 5, "clearly above"), (1.249, 0.6, 5, 5, "no clear difference"), (1.25, 0.59, 5, 5, "no clear difference"),
                (0.8, 0.4, 5, 5, "clearly below"), (0.81, 0.4, 5, 5, "no clear difference"), (0.8, 0.41, 5, 5, "no clear difference"),
                (2, 1, 4, 50, "too few posts"), (2, 1, 50, 4, "too few posts")):
            self.assertEqual(sc.finding(index, above, n, rest), expected)

    def test_small_network_gets_no_finding(self):
        facts = self.learn([row(d, fmt="Image" if i % 2 else "Text", likes=5 + 50 * (i % 2)) for i, d in enumerate(self.days(9))], "--exported", "2026-12-01")
        self.assertEqual({g["finding"] for g in facts["groups"]}, {"not judged"})
        self.assertIn("fewer than 10", self.out)

    def planted(self, fmt_good="Image"):
        """Two posts a week: every Monday a question with many likes, every Thursday a plain text with few."""
        rows = []
        for week in range(8):
            monday = date(2026, 10, 5) + timedelta(days=7 * week)
            rows += [row(monday, "Do you clean it?", fmt_good, 1000, 40 + week), row(monday + timedelta(days=3), "It is a jug", "Text", 3000, 30 + week)]
        return self.learn(rows, "--exported", "2026-12-20")

    def test_every_post_is_accounted_for(self):
        rows = [row(d, saves="" if i in (2, 3) else 1, seen=50 if i == 5 else 1000) for i, d in enumerate(self.days(14))]
        facts = self.learn(rows, "--exported", "2026-10-15")
        self.assertEqual(facts["posts_in_period"], facts["compared"] + facts["too_fresh"] + facts["no_figure"])
        self.assertEqual((facts["compared"], facts["too_fresh"], facts["no_figure"], facts["figures_missing"]), (9, 2, 3, {"saves": 2}))
        for text in (self.out, self.text("02_facts.md")):
            self.assertIn("2 left out: a figure is missing (saves), 1 left out: seen fewer than 100 times", text)

    def by_length(self, lengths):
        """Fifteen posts, five of each length. Those of the middle length do far better."""
        return self.learn([row(d, "a" * lengths[i % 3], likes=60 if i % 3 == 1 else 10 + i) for i, d in enumerate(self.days(15))], "--exported", "2026-12-01")

    def test_length_is_judged_only_when_it_differs(self):
        found = [g for g in self.by_length((100, 120, 149))["groups"] if g["group"] == "length"]
        self.assertEqual([g["finding"] for g in found], ["lengths too alike to compare"] * 3)
        self.assertFalse(any(g["notes"] for g in found))
        found = [g for g in self.by_length((100, 120, 150))["groups"] if g["group"] == "length"]
        self.assertEqual(found[1]["finding"], "clearly above")

    def test_overlap_notes(self):
        facts = self.planted()
        monday, question = self.group(facts, "weekday", "Monday"), self.group(facts, "question", "question")
        self.assertEqual((monday["finding"], question["finding"]), ("clearly above", "clearly above"))
        note = "8 of the 8 Monday posts were also posts that open with a question: the two findings cannot be told apart."
        self.assertIn(note + " This may be what was posted, not when.", monday["notes"])
        self.assertIn(note, question["notes"])
        lines = self.text("02_facts.md").splitlines()
        at = next(i for i, l in enumerate(lines) if "Weekday: Monday" in l)
        self.assertIn("rule of thumb", lines[at + 1])
        self.assertIn("cannot be told apart", lines[at + 1])

    def rows_for_overlap(self, shared, n=10):
        posts = [{"index": 2.0 if i < n else 0.5, "indexes": {}, "rate": 1.0} for i in range(3 * n)]
        return sc.group_rows(posts, [], "rate", True, {
            "weekday": [("Monday", posts[:n]), ("Tuesday", posts[n:])], "question": [("question", posts[n - shared:2 * n - shared]), ("no question", posts[2 * n - shared:])]})

    def test_overlap_at_its_threshold(self):
        self.assertTrue([r for r in self.rows_for_overlap(7) if r["notes"]])
        self.assertFalse([r for r in self.rows_for_overlap(6) if r["value"] == "Monday" and r["notes"]])

    def test_overlap_with_the_opposite_finding(self):
        # Ten Monday posts: seven strong ones, all of them texts. The other 23 texts are weak.
        posts = [{"index": 2.0 if i < 7 else 0.5 if i < 33 else 1.0, "indexes": {}, "rate": 1.0} for i in range(40)]
        rows = sc.group_rows(posts, [], "rate", True, {"weekday": [("Monday", posts[:10]), ("Friday", posts[10:])],
                                                       "format": [("text", posts[:7] + posts[10:33]), ("image", posts[7:10] + posts[33:])]})
        found = {r["value"]: r for r in rows}
        self.assertEqual((found["Monday"]["finding"], found["text"]["finding"]), ("clearly above", "clearly below"))
        for value in ("Monday", "text"):
            self.assertTrue(any("7 of the 10 Monday posts were also text posts, yet one group is clearly above" in n for n in found[value]["notes"]), value)

    def test_every_result_side_by_side(self):
        facts = self.planted()
        text = self.group(facts, "format", "text")
        self.assertGreater(text["indexes"]["seen"], 1)
        self.assertLess(text["indexes"]["rate"], 1)
        head = next(l for l in self.text("02_facts.md").splitlines() if l.startswith("| Format | Posts | Middle"))
        for column in ("Index seen", "Index interactions", "Index rate (compared)", "Index clicks"):
            self.assertIn(column, head)

    def test_lists(self):
        facts = self.learn([row(d, likes=i + 1) for i, d in enumerate(self.days(60))], "--exported", "2026-12-20", "--goal", "engagement")
        self.assertEqual(facts["top"], ["p0060", "p0059", "p0058", "p0057", "p0056", "p0055"])
        self.assertEqual(facts["low"][0], "p0001")
        self.assertFalse(set(facts["top"]) & set(facts["low"]))

    def test_worth_saying_again(self):
        self.save("01_brief.json", a_brief())
        rows = [row(d, likes=100 if i in (0, 33, 34, 35) else 10) for i, d in enumerate(self.days(40))]
        facts = self.learn(rows, "--days", 10, "--exported", "2026-12-20")
        # 60 days before 2027-01-04 is 2026-11-05, the 36th day: the last one that is old enough.
        self.assertEqual(facts["repeat"], ["p0001", "p0034", "p0035", "p0036"])
        self.save("01_brief.json", a_brief(window={"start": "2027-01-03", "weeks": 4}))
        self.assertEqual(self.learn(rows, "--exported", "2026-12-20")["repeat"], ["p0001", "p0034", "p0035"])

    def test_themes_and_their_warning(self):
        self.save("01_brief.json", a_brief())
        self.learn([row(d, "Clean the jug" if i < 6 else "Hello") for i, d in enumerate(self.days(12))])
        self.assertEqual(self.facts["posts"][0]["pillar"], "Tips")
        self.assertIn("6 of 12 posts match no theme", self.out)

    def test_networks_missing_on_either_side(self):
        self.save("01_brief.json", a_brief())
        self.learn([row(d) for d in self.days(12)], name="x")
        self.assertIn("LinkedIn is in the brief and no file", self.out)
        self.assertIn("X has past posts and is not in the brief", self.out)

    def test_map_and_its_refusals(self):
        text = export([[d.isoformat(), 5] for d in self.days(3)], "Day,Hearts")
        for option in ("date=Day", "linkedin.date=Day"):
            self.assertEqual(self.learn(text, "--map", option, "--map", "likes=Hearts")["posts_in_file"], 3)
        self.assertIn("no file was passed as x", self.learn(text, "--map", "x.date=Day", expect=2))
        self.assertIn("not complete", self.learn(text, "--map", "date", expect=2))


# ---------------------------------------------------------------------------
# slots
# ---------------------------------------------------------------------------

class SlotsTest(Folder):
    def of(self, data, item_id):
        return [(s["role"], s["date"], s["moved_from"], s["extra"]) for s in data["slots"] if s["item"] == item_id]

    def test_grid_and_even_spread(self):
        for n, days in sc.EVEN_SPREAD.items():
            data = self.slots(platforms=[network(per_week=n)], window={"start": START.isoformat(), "weeks": 1})
            self.assertEqual([s["weekday"] for s in data["slots"]], days.split())
        self.assertIn("even spread", self.text("03_slots.md"))

    def test_weekdays_of_the_brief(self):
        data = self.slots(platforms=[network(per_week=2, weekdays=["wed", "sat"], time="09:30")])
        self.assertEqual({s["weekday"] for s in data["slots"]}, {"wed", "sat"})
        self.assertEqual(data["slots"][0]["time"], "09:30")
        self.assertIn("wed, sat, from the brief", self.text("03_slots.md"))

    def test_learn_never_chooses_weekdays(self):
        LearnTest.planted(self)
        self.assertEqual({s["weekday"] for s in self.slots(platforms=[network(per_week=2)])["slots"]}, {"tue", "thu"})

    learn, group = LearnTest.learn, LearnTest.group

    def test_two_a_day(self):
        data = self.slots(platforms=[network(per_week=8)], rules={"max_per_day": 2}, window={"start": START.isoformat(), "weeks": 1})
        self.assertEqual(len(data["slots"]), 8)
        self.assertEqual(data["slots"][0]["date"], data["slots"][1]["date"])

    def test_exact_days(self):
        data = self.slots(items=[item(date="2027-01-06"), item("i02", date="2027-01-12"), item("i03", date="2027-01-21"), item("i04", date="2027-01-19"),
                                 item("i05", date="2027-01-18"), item("i06", date="2027-01-23")])
        self.assertEqual(self.of(data, "i01"), [("moment", "2027-01-06", "", False)])
        self.assertEqual(self.of(data, "i02"), [("moment", "2027-01-12", "2027-01-11", False)])
        self.assertEqual(self.of(data, "i06"), [("moment", "2027-01-23", "", True)])
        self.assertEqual(sum(s["week"] == 3 for s in data["slots"]), 4)
        self.assertTrue([w for w in data["warnings"] if "week 3" in w and "1 over" in w])

    def test_launches_slide_and_others_stand(self):
        data = self.slots(items=[item(n, "new_page", date="2027-01-06") for n in ("i01", "i02")] + [item("i03", date="2027-01-06")])
        by_day = {s["item"]: s["date"] for s in data["slots"] if s["role"] in ("launch", "moment")}
        self.assertEqual(by_day, {"i01": "2027-01-07", "i02": "2027-01-08", "i03": "2027-01-06"})
        data = self.slots(items=[item(date="2027-01-06"), item("i02", date="2027-01-06")])
        self.assertTrue([w for w in data["warnings"] if "2 posts on one day" in w])

    def test_ranges_flex_and_not_placed(self):
        weekly = [network(per_week=1, weekdays=["mon"])]
        data = self.slots(platforms=weekly, items=[item(kind="event", date="2027-01-20")])
        self.assertEqual([r[:2] for r in self.of(data, "i01")], [("announce", "2027-01-11"), ("day", "2027-01-20"), ("recap", "2027-01-25")])
        self.assertEqual({n["role"] for n in data["not_placed"]}, {"reminder"})
        self.assertIn("nor within 2 days", data["not_placed"][0]["why"])

    def test_a_narrow_range_goes_before_a_wide_one(self):
        """The reminder fits on 13 January only. The second look has no free place inside its range and must not take that day."""
        busy = [item(f"m{n}", date=day) for n, day in enumerate(("2027-01-08", "2027-01-11", "2027-01-12"))]
        data = self.slots(platforms=[network("x", 5)], items=busy + [item("page", "new_page", date="2027-01-05"), item("k2", "launch", date="2027-01-14")])
        days = {(s["item"], s["role"]): s["date"] for s in data["slots"] if s["item"]}
        self.assertEqual(days[("k2", "reminder")], "2027-01-13")
        self.assertEqual(days[("page", "second_angle")], "2027-01-06")
        self.assertEqual(data["not_placed"], [])

    def test_a_reminder_never_comes_after_the_day(self):
        data = self.slots(items=[item(kind="launch", date="2027-01-19"), item("i02", kind="event", date="2027-01-22")])
        for item_id in ("i01", "i02"):
            days = {role: day for role, day, _, _ in self.of(data, item_id)}
            order = [days[r] for r in ("teaser", "announce", "reminder", "day", "recap", "follow_up") if r in days]
            self.assertEqual(order, sorted(set(order)))

    def test_outside_the_window(self):
        data = self.slots(items=[item(kind="event", date="2027-01-04"), item("i02", "new_page", date="2027-01-30")])
        self.assertEqual({(n["role"], n["side"]) for n in data["left_out"]}, {("announce", "before"), ("reminder", "before"), ("second_angle", "after")})
        self.assertIn("before the calendar starts", self.text("03_slots.md"))

    def test_avoided_dates(self):
        data = self.slots(avoid_dates=["2027-01-06", "2027-01-19"], items=[item(date="2027-01-19")])
        self.assertNotIn("2027-01-06", [s["date"] for s in data["slots"]])
        self.assertEqual(len(data["not_placed"]), 1)
        self.assertTrue([w for w in data["warnings"] if "1 regular place taken out" in w])

    def test_evergreen_spread(self):
        pages = [item(f"i0{n}", "evergreen", url=f"{SITE}/p{n}") for n in range(1, 5)]
        data = self.slots(platforms=[network(), network("x")], items=pages)
        for name in ("linkedin", "x"):
            weeks = [s["week"] for s in data["slots"] if s["item"] and s["platform"] == name]
            self.assertEqual(sorted(weeks), [1, 2, 3, 4])

    def test_ideas(self):
        ideas = [item(f"i0{n}", "idea", carried=n < 3, source="last calendar, s009") for n in range(1, 5)]
        data = self.slots(platforms=[network(), network("x")], items=ideas)
        ours = [s for s in data["slots"] if s["item"]]
        self.assertEqual([len(ours), {s["role"] for s in ours}], [8, {"idea"}])
        self.assertEqual(sorted(s["week"] for s in ours if s["platform"] == "x"), [1, 2, 3, 4])
        self.assertEqual(ours[0]["why"], "An idea of the user's, on a free place: last calendar, s009.")
        self.assertFalse(any(p["link_pending"] for p in self.load("03_calendar.template.json")["posts"]))
        (warning,) = [w for w in data["warnings"] if "carried" in w]
        self.assertIn("2 items carried from the last calendar: i01 and i02. Keep or delete each with the user", warning)

    def habit(self, days, **more):
        """Warnings about the user's own days, for past posts on these weekdays (0 is Monday), one post for each number."""
        seen, rows = {}, []
        for d in days:
            seen[d] = seen.get(d, -1) + 1
            rows.append(row(date(2026, 10, 5) + timedelta(days=d + 7 * seen[d]), f"Post {d} {seen[d]}"))
        self.learn(rows)
        return [w for w in self.slots(platforms=[network(**more)])["warnings"] if "went out on" in w]

    def test_the_days_the_user_posts_on(self):
        self.assertEqual(self.habit([0, 1, 3, 5] * 4, per_week=4), [
            "LinkedIn: the even spread gives mon, tue, thu, fri. Your past posts went out on mon, tue, thu, sat. "
            "If those are the days the user can post, write them into weekdays in the brief."])
        self.assertEqual({s["weekday"] for s in self.load("03_slots.json")["slots"]}, {"mon", "tue", "thu", "fri"})
        self.assertEqual(self.habit([0, 1, 3, 5] * 4, per_week=4, weekdays=["mon", "tue", "wed", "fri"]), [])
        self.assertEqual(self.habit([0, 2, 4] * 4), [])
        self.assertEqual(self.habit([0, 5, 6] * 3), [])                          # 9 posts are too few
        self.assertEqual(self.habit([0, 2, 4] * 6 + [5]), [])                    # 1 of 19 is no habit
        self.assertIn("mon, wed, fri, sat", self.habit([0, 2, 4] * 3 + [5])[0])    # 1 of 10 is

    def test_gap_between_posts_of_one_page(self):
        pages = [item("i01", "updated_page", url=f"{SITE}/a", date="2027-01-13"), item("i02", "evergreen", url=f"{SITE}/a/")]
        data = self.slots(items=pages)
        days = [date.fromisoformat(s["date"]) for s in data["slots"] if s["item"]]
        self.assertGreaterEqual(max(days) - min(days), timedelta(days=14))
        data = self.slots(items=pages, rules={"min_days_same_item": 28, "max_per_day": 1})
        self.assertIn("28 days away", data["not_placed"][0]["why"])

    def test_themes_by_share(self):
        data = self.slots(items=[item(date="2027-01-06"), item("i02", date="2027-01-13")])
        self.assertEqual(data["mix"]["pillar"], {"Tips": 7, "News": 5})
        names = [s["pillar"] for s in self.slots(pillars=[{"name": n, "share": 50} for n in ("A", "B")])["slots"]]
        self.assertTrue(all(a != b for a, b in zip(names, names[1:])), names)

    def test_formats_by_weight(self):
        data = self.slots(platforms=[network(formats={"image": 2, "video": 1})])
        self.assertEqual(data["mix"]["format"], {"image": 8, "video": 4})
        self.assertEqual({s["format"] for s in self.slots(platforms=[network(formats={})])["slots"]}, {""})

    def test_warnings(self):
        data = self.slots(platforms=[network(per_week=7, formats={"video": 1, "image": 1})], capacity={"videos_per_week": 1, "images_per_week": 1},
                          items=[item(f"i{n}", "evergreen", url=f"{SITE}/{n}", pillar="News") for n in range(20)])
        text = " ".join(data["warnings"])
        for words in ("4 videos", "3 pictures", "Theme News: the items alone bring 20 posts"):
            self.assertIn(words, text)
        many = self.slots(platforms=[network(n, 7) for n in ("linkedin", "x", "threads", "tiktok", "facebook")])
        self.assertTrue([w for w in many["warnings"] if "140 posts must be written" in w])

    def test_more_than_before(self):
        self.learn([row(date(2026, 10, 5) + timedelta(days=7 * n)) for n in range(12)])
        self.assertTrue([w for w in self.slots()["warnings"] if "kept up" in w])

    def test_repeat(self):
        self.learn([row(date(2026, 10, 5) + timedelta(days=n), "Old words here") for n in range(12)])
        data = self.slots(platforms=[network(), network("x")], items=[item(kind="repeat", post="p0003")])
        (slot,) = [s for s in data["slots"] if s["item"]]
        self.assertEqual((slot["platform"], slot["old_post"]["text"], slot["old_post"]["date"]), ("linkedin", "Old words here", "2026-10-07"))

    def refused(self, *words, **more):
        self.save("01_brief.json", a_brief(**more))
        err = self.run_main("slots", expect=2)
        for word in words:
            self.assertIn(word, err)
        self.assertFalse(os.path.exists(self.path("03_slots.json")))
        return err

    def test_refusals(self):
        self.refused("colour", colour="red")
        self.refused("platforms", platforms=[])
        self.refused("window", window={})
        self.refused("listed 2 times", platforms=[network(), network("LinkedIn")])
        self.refused("90, not 100", pillars=[{"name": "Tips", "share": 90}])
        self.refused("do not fit", platforms=[network(per_week=3, weekdays=["mon", "tue"])])
        self.refused("more than the 8", platforms=[network(f"net-{n}") for n in range(9)])
        self.refused("one calendar takes 400", platforms=[network(f"net-{n}", 7) for n in range(8)], window={"start": "2027-01-04", "weeks": 13})
        self.refused("02_learn.json", items=[item(kind="repeat", post="p0001")])
        for problem, word in ((item(kind="party"), "party"), (item(date="soon"), "soon"), (item(kind="offer", date="2027-01-08", end_date="2027-01-05"), "before date"),
                              (item(date="2027-01-08", pillar="Other"), "Other"), (item(kind="evergreen", carried=True), "use the kind idea"),
                              (item(kind="idea", pillar=""), "pillar is missing"), (item(date="2027-01-08", platforms=["x"]), "x is not among")):
            self.refused(word, items=[problem])

    def test_every_problem_at_once(self):
        err = self.refused("3 problems", goal="fame", items=[item(kind="party"), item("i02")])
        self.assertEqual(err.count("\n  - "), 3)

    def test_unknown_past_post(self):
        self.learn([row(date(2026, 10, 5) + timedelta(days=n)) for n in range(12)])
        self.refused("p0099", items=[item(kind="repeat", post="p0099")])

    def test_written_work_is_safe(self):
        self.filled()
        kept = self.text("03_calendar.json")
        self.assertIn("--force", self.run_main("slots", expect=2))
        self.run_main("slots", "--force")
        self.assertEqual(self.text("03_calendar.json"), kept)

    def test_same_input_same_files(self):
        items = [item(kind="event", date="2027-01-20"), item("i02", "evergreen", url=f"{SITE}/a")]
        self.slots(items=items)
        before = [self.text(n) for n in ("03_slots.json", "03_slots.md", "03_calendar.template.json")]
        self.slots(items=items)
        self.assertEqual(before, [self.text(n) for n in ("03_slots.json", "03_slots.md", "03_calendar.template.json")])

    def test_link_to_come(self):
        self.slots(items=[item("i01", "new_page", date="2027-01-06"), item("i02", date="2027-01-13")])
        pending = {p["item"]: p["link_pending"] for p in self.load("03_calendar.template.json")["posts"] if p["role"] in ("launch", "moment")}
        self.assertEqual(pending, {"i01": True, "i02": False})


# ---------------------------------------------------------------------------
# finalize
# ---------------------------------------------------------------------------

class FinalizeRefusalTest(Folder):
    def refused(self, change, *words, **more):
        err = self.finalize({0: change}, expect=2, **more)
        for word in words:
            self.assertIn(word, err)
        self.assertFalse(os.path.exists(self.path("04_calendar.json")))
        return err

    def test_single_entries(self):
        for change, word in (
                ({"status": ""}, "status is missing"), ({"status": "done"}, "'done'"), ({"text": ""}, "needs its text"), ({"format": ""}, "format is missing"),
                ({"format": "image"}, "asset is missing"), ({"link": "shop.example.com/a"}, "not a web address"), ({"text": "Call TODO now"}, "TODO"),
                ({"text": "See [LINK]"}, "[LINK]"), ({"text": "Hi {name}"}, "{name}"), ({"text": "Lorem Ipsum dolor"}, "Lorem Ipsum"), ({"text": "XXX dollars"}, "XXX"),
                ({"first_comment": "TBD"}, "TBD"), ({"status": "needs_input", "needs": "the price"}, "4 words"), ({"status": "drop"}, "note"),
                ({"date": "2027-03-01"}, "outside the calendar"), ({"date": "soon"}, "not a date"), ({"time": "9 am"}, "not a time"), ({"pillar": "Other"}, "Other"),
                ({"platform": "x"}, "cannot be changed"), ({"hashtags": ["two words"]}, "hashtag"), ({"colour": "red"}, "colour"), ({"format": "poem"}, "poem")):
            with self.subTest(change):
                self.refused(change, word)

    def test_placeholders(self):
        for text in ("[question here]", "[link]", "[insert date]", "[Your name]", "<link>", "<insert a quote>", "insert link here", "Insert the price here", "XX% off", "[xx]"):
            with self.subTest(text):
                self.refused({"text": f"Hello {text}"}, "placeholder")
        for text in ("I <3 this", "Two < three > one", "Insert the basket. Tamp it here", "Insert the basket here and lock it", "Updated [again]"):
            self.assertEqual(sc.placeholder_in(text), "", text)

    def test_articles(self):
        self.assertIn("for an image post", self.refused({"format": "image"}))
        self.assertEqual([sc.a_post(f) for f in ("short_video", "other")], ["a short video post", "a post in another format"])
        self.assertEqual([sc.an(k) for k in ("event", "launch")], ["an event", "a launch"])

    def test_length(self):
        self.refused({"text": "a" * 281}, "281", "Cut 1", platforms=[network("x")])
        self.refused({"text": "a" * 275, "hashtags": ["abcdef"]}, "284", platforms=[network("x")])
        self.refused({"text": "a" * 101}, "your brief", platforms=[network(max_chars=100)])
        self.finalize({0: {"text": "a" * 9000}}, platforms=[network("facebook")])
        self.assertIn("Facebook: not checked", self.text("04_summary.md"))

    def test_links_in_the_wrong_place(self):
        self.refused({"text": f"See {SITE}"}, "first comment", platforms=[network(links="first_comment")])
        self.refused({"text": f"See {SITE}"}, "nowhere", platforms=[network(links="none")])

    def test_hashtags(self):
        self.refused({"hashtags": [f"t{n}" for n in range(31)]}, "allows 30", platforms=[network("instagram")])
        self.refused({"hashtags": ["a", "b"]}, "your brief allows 1", platforms=[network(hashtags_max=1)])

    def test_titles(self):
        for name in ("youtube", "pinterest"):
            self.refused({}, "needs a title", platforms=[network(name)])
            self.refused({"title": "a" * 101}, "limit is 100", platforms=[network(name)])
        self.refused({"title": "a" * 91}, "limit is 90", platforms=[network("tiktok")])

    def broken(self, change, *words):
        calendar = self.filled()
        change(calendar)
        self.save("03_calendar.json", calendar)
        err = self.run_main("finalize", expect=2)
        for word in words:
            self.assertIn(word, err)

    def test_the_list_of_entries(self):
        self.broken(lambda c: c["posts"].pop(0), "s001", "has no entry")
        self.broken(lambda c: c["posts"].append(c["posts"][0]), "has 2 entries")
        self.broken(lambda c: c["posts"].append({"slot": "s999"}), "s999")
        self.broken(lambda c: c.update(slots_id="old"), "older run")
        self.broken(lambda c: c["extra_posts"].append({"status": "ready", "text": "Hi", "date": "2027-01-05", "format": "text", "platform": "x"}), "not a network of the brief")
        self.broken(lambda c: [p.update(format="image", asset=f"Photo {n}", asset_id="a1") for n, p in enumerate(c["posts"][:2])], "different assets")

    def test_every_problem_at_once(self):
        err = self.finalize({0: {"status": ""}, 1: {"text": ""}, 2: {"format": ""}}, expect=2)
        self.assertIn("3 problems", err)

    def test_a_changed_brief(self):
        self.filled()
        self.save("01_brief.json", a_brief(facts=["We have 40 jugs."]))
        self.run_main("finalize")
        self.save("01_brief.json", a_brief(platforms=[network(per_week=4)]))
        self.assertIn("Run slots again", self.run_main("finalize", expect=2))

    def test_after_a_review(self):
        self.filled()
        self.save("05_review.json", {})
        self.assertIn("reviewed already", self.run_main("finalize", expect=2))
        self.run_main("finalize", "--force")


class FinalizeCheckTest(Folder):
    def test_a_clean_calendar_has_no_check(self):
        shares = [{"name": "Tips", "share": 100}]
        self.assertEqual(self.finalize(pillars=shares)["checks"], [])

    def test_same_words_and_first_lines(self):
        two = [network(per_week=1), network("x", 1)]
        text = "We cleaned the old jug and it looks new again. #jug"
        calendar = self.finalize({0: {"text": text}, 1: {"text": text.replace("#jug", SITE)}, 2: {"text": "Good morning\nOne"}, 4: {"text": "Good morning\nTwo is quite other"}}, platforms=two)
        self.assertEqual(len(self.lines(calendar, "same words")), 1)
        self.assertEqual(len(self.lines(calendar, "same first line")), 2)

    def test_same_words_is_one_line_for_a_group(self):
        nets = [network(n, 1) for n in ("linkedin", "x", "threads", "bluesky")]
        calendar = self.finalize({n: {"text": "One text for all four of them, word for word"} for n in range(4)}, platforms=nets)
        (line,) = self.lines(calendar, "same words")
        self.assertTrue(all(f"s00{n}" in line for n in range(1, 5)))

    def test_a_note_in_brackets(self):
        (line,) = self.lines(self.finalize({0: {"text": "Hello [ask Tom]"}}), "text in brackets")
        self.assertIn("[ask Tom] in text looks like a note to yourself", line)

    def test_filling_an_empty_field_is_no_change(self):
        calendar = self.filled({n: {"format": "text", "time": "09:00"} for n in range(12)}, platforms=[network(formats={})])
        calendar["posts"][0]["date"] = "2027-01-05"
        self.save("03_calendar.json", calendar)
        self.run_main("finalize")
        self.assertEqual([p["changes"] for p in self.load("04_calendar.json")["posts"] if p["changes"]], [["date was 2027-01-04"]])

    def test_waiting_without_a_title_or_an_asset(self):
        calendar = self.finalize({0: {"status": "needs_input", "needs": "the price from the owner", "text": "", "format": "image"}})
        self.assertEqual(self.lines(calendar, "no alt text"), [])
        self.assertIn("- s001 (LinkedIn, 2027-01-04): the price from the owner", self.text("04_summary.md"))

    def test_figures(self):
        known = [item(date="2027-01-06", title="Jug of 350 ml", notes="Costs 1,200 yen"), item("i02", date="2027-01-13")]
        calendar = self.finalize({1: {"text": "350 ml for 1200 yen on 6 January 2027, 40 left, 12 cups"}, 4: {"text": "At 13 cups you save 5% or $3 on 13 January"}},
                                 items=known, facts=["40 jugs are in stock."])
        (line,) = self.lines(calendar, "figures to confirm")
        self.assertIn("5%, $3", line)
        self.assertNotIn("350", line)

    def test_selling_and_themes(self):
        calendar = self.finalize({n: {"promo": True, "pillar": "News"} for n in range(6)}, promo={"max_share": 25})
        self.assertIn("6 of 12 posts sell (50%)", self.lines(calendar, "selling posts")[0])
        self.assertEqual(len(self.lines(calendar, "theme off its share")), 2)

    def test_assets(self):
        picture = {"format": "image", "asset": "Photo of a jug", "asset_id": "jug"}
        calendar = self.finalize({0: {**picture, "alt_text": "A jug", "date": "2027-01-04"}, 4: picture, 1: {"format": "video", "asset": "none"}},
                                 capacity={"lead_days": 10, "images_per_week": 0})
        (asset,) = calendar["assets"]
        self.assertEqual((asset["due"], asset["posts"], asset["slots"]), ("2026-12-25", 2, ["s001", "s005"]))
        self.assertEqual(len(self.lines(calendar, "asset due already")), 1)
        self.assertEqual(len(self.lines(calendar, "no alt text")), 1)
        self.assertEqual(len(self.lines(calendar, "more than can be made")), 1)
        self.assertEqual(self.table("assets.csv")[0]["slots"], "s001; s005")

    def test_links(self):
        comment = [network(links="first_comment")]
        link = f"{SITE}/a"
        calendar = self.finalize({0: {"link": link}, 1: {"link": link, "first_comment": "Here it is"}, 2: {"link": link, "first_comment": f"Here: {link}"}}, platforms=comment)
        self.assertEqual((len(self.lines(calendar, "first comment missing")), len(self.lines(calendar, "link not placed"))), (1, 1))
        calendar = self.finalize({0: {"link": link}, 1: {"link_pending": True, "text": "a" * 270}, 2: {"link": "http://127.0.0.1/a", "text": "See http://127.0.0.1/a"}}, platforms=[network("x")])
        self.assertEqual(len(self.lines(calendar, "link not placed")), 1)
        self.assertIn("will not fit", self.lines(calendar, "link to come")[0])
        self.assertEqual(len(self.lines(calendar, "link opens nowhere else")), 1)

    def test_instagram_hashtags_above_five(self):
        calendar = self.finalize({0: {"hashtags": list("abcdef")}, 1: {"hashtags": list("abcde")}}, platforms=[network("instagram")])
        (line,) = self.lines(calendar, "hashtags")
        self.assertIn("6 hashtags", line)

    def test_bluesky_near_the_limit(self):
        calendar = self.finalize({0: {"text": "a" * 291}, 1: {"text": "b" * 289}}, platforms=[network("bluesky")])
        self.assertEqual(len(self.lines(calendar, "close to the limit")), 1)

    def test_a_repeat_must_not_be_copied(self):
        LearnTest.learn(self, [row(date(2026, 10, 5) + timedelta(days=n), "Old words about jugs and how to clean them") for n in range(12)])
        self.filled(items=[item(kind="repeat", post="p0003")])
        calendar = self.load("03_calendar.json")
        next(p for p in calendar["posts"] if p["role"] == "repeat")["text"] = "Old words about jugs and how to clean them"
        self.save("03_calendar.json", calendar)
        self.run_main("finalize")
        self.assertEqual(len(self.lines(self.load("04_calendar.json"), "copied from the old post")), 1)

    def test_waiting_and_dropped_posts_are_listed(self):
        self.finalize({0: {"status": "needs_input", "needs": "the price from the owner", "text": ""}, 1: {"status": "drop", "note": "Too many this week"}})
        text = self.text("04_summary.md")
        self.assertIn("the price from the owner", text)
        self.assertIn("Too many this week", text)
        self.assertIn("2027-02-03", text)       # the last day plus three
        self.assertEqual(self.table("calendar.csv")[-1]["status"], "drop")


class FilesTest(Folder):
    def test_csv(self):
        self.finalize({0: {"text": "=1+1", "hashtags": ["one"], "date": "2027-01-05"}})
        rows = self.table("calendar.csv")
        self.assertEqual(list(rows[0]), sc.CALENDAR_COLUMNS)
        self.assertEqual(rows[0]["post_text"], "'=1+1\n\n#one")
        self.assertIn("date was 2027-01-04", self.text("04_summary.md"))
        self.assertTrue(self.text("calendar.csv").startswith("\ufeff"))

    def test_extra_posts(self):
        calendar = self.filled()
        calendar["extra_posts"] = [{"status": "ready", "text": "Hi", "date": "2027-01-05", "format": "text", "platform": "linkedin", "pillar": "Tips"}]
        self.save("03_calendar.json", calendar)
        self.run_main("finalize")
        self.assertIn("x001", [r["slot"] for r in self.table("calendar.csv")])

    def events(self):
        raw = self.text("calendar.ics")
        self.assertNotIn("\n", raw.replace("\r\n", ""))
        self.assertTrue(raw.endswith("END:VCALENDAR\r\n"))
        self.assertLessEqual(max(len(line.encode("utf-8")) for line in raw.split("\r\n")), 75)
        lines = raw.replace("\r\n ", "").split("\r\n")
        self.assertEqual((lines[0], lines[1], lines[2][:7]), ("BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:"))
        found, event = [], None
        for line in lines:
            if line == "BEGIN:VEVENT":
                event = {}
            elif line == "END:VEVENT":
                found.append(event)
            elif event is not None:
                key, _, value = line.partition(":")
                event[key] = value
        return found

    def test_ics(self):
        text = "Caf\u00e9, cr\u00e8me; a\\b\n" + "\u00e9\u30b3\U0001F44D " * 40
        self.finalize({0: {"text": text, "asset": "Photo"}, 1: {"time": "23:50"}, 2: {"status": "drop", "note": "No"},
                       3: {"status": "needs_input", "needs": "the price from the owner"}})
        events = self.events()
        self.assertEqual(len(events), 11)
        for key in ("UID", "DTSTAMP", "SUMMARY", "DESCRIPTION"):
            self.assertTrue(all(e.get(key) for e in events), key)
        first, second, waiting = events[:3]
        self.assertEqual((first["DTSTART;VALUE=DATE"], first["DTEND;VALUE=DATE"], first["DTSTAMP"]), ("20270104", "20270105", "20261226T000000Z"))
        self.assertTrue(first["SUMMARY"].startswith("LinkedIn\\, text: Caf\u00e9\\, cr\u00e8me\\; a\\\\b"))
        self.assertIn("\\n" + ("\u00e9\u30b3\U0001F44D " * 40).strip(), first["DESCRIPTION"])
        self.assertEqual((second["DTSTART"], second["DTEND"]), ("20270106T235000", "20270107T000500"))
        self.assertTrue(waiting["DESCRIPTION"].startswith("NEEDS INPUT: the price"))
        self.assertEqual(len({e["UID"] for e in events}), 11)

    def test_a_moved_post_keeps_its_uid(self):
        self.finalize()
        before = [e["UID"] for e in self.events()]
        self.finalize({0: {"date": "2027-01-05"}})
        self.assertEqual(before, [e["UID"] for e in self.events()])

    def test_same_input_same_files(self):
        names = ("04_calendar.json", "04_summary.md", "calendar.csv", "assets.csv", "calendar.ics")
        self.finalize()
        before = [self.text(n) for n in names]
        self.finalize()
        self.assertEqual(before, [self.text(n) for n in names])

    def test_no_path_of_the_machine(self):
        self.finalize()
        for name in ("04_calendar.json", "04_summary.md", "calendar.csv", "calendar.ics"):
            self.assertNotIn(self.dir, self.text(name))


# ---------------------------------------------------------------------------
# review
# ---------------------------------------------------------------------------

class ReviewTest(Folder):
    def review(self, change_export=None, change=None, *more, until="2027-01-31", **kw):
        """Every planned post went out as planned, unless change_export says otherwise: {number: row or None}."""
        self.finalize(change, **kw)
        posts = [p for p in self.load("04_calendar.json")["posts"] if p["status"] != "drop"]
        rows = [row(date(2026, 11, 2) + timedelta(days=2 * n), f"Old post number {n}") for n in range(20)]
        for n, p in enumerate(posts):
            planned = row(p["date"], p["post_text"])
            new = (change_export or {}).get(n, planned)
            rows += [r for r in ([new] if new and not isinstance(new[0], list) else new or []) if r[0] <= until]
        rows.append(row(until, "Something else entirely today"))
        out = self.run_main("review", "--posts", f"linkedin={self.save('li.csv', export(rows))}", "--exported", "2027-02-10", *more, today="2027-02-10")
        self.data = self.load("05_review.json")
        self.by = {p["slot"]: p for p in self.data["posts"]}
        return out

    def test_as_planned(self):
        self.review()
        self.assertEqual(self.data["counts"]["posted"], 12)
        self.assertEqual(len(self.data["unplanned"]), 1)
        self.assertIn("in the planned words or nearly (90% alike or more)", self.text("05_review.md"))
        self.assertEqual(self.by["s001"]["index"], 1.0)

    def test_outcomes(self):
        near = sentence(1).rsplit(" ", 2)[0] + " other words"
        self.review({0: row("2027-01-05", sentence(0)), 1: row("2027-01-06", near), 2: None, 3: row("2027-01-14", sentence(3)), 4: row("2027-01-13", "New words entirely")},
                    {5: {"status": "drop", "note": "No"}}, until="2027-01-29")
        self.assertEqual([self.by[f"s00{n}"]["status"] for n in range(1, 7)],
                         ["posted_changed", "posted_changed", "not_found", "not_found", "not_found", "not_planned_to_post"])
        self.assertEqual((self.by["s001"]["what_changed"], self.by["s002"]["what_changed"]), ("1 day late", "other words"))
        self.assertIn("does not prove", self.text("05_review.md"))

    def test_outside_the_export(self):
        self.review(until="2027-01-20")
        self.assertEqual(self.data["counts"]["outside_export"], 4)
        self.assertEqual(self.data["counts"]["not_found"], 0)

    def test_the_end_of_the_file_matters_only_with_posts_after_it(self):
        self.assertIn("its file ends on 2027-01-20, and 4 planned posts lie after it", self.review(until="2027-01-20"))
        self.assertNotIn("its file ends", self.review(until="2027-01-29"))
        waiting = {11: {"status": "needs_input", "needs": "the price from the owner"}}
        self.assertNotIn("its file ends", self.review(None, waiting, until="2027-01-28"))

    def test_a_network_without_a_file(self):
        out = self.review({n: None for n in range(3, 24)}, platforms=[network(), network("x")])
        self.assertEqual({p["status"] for p in self.data["posts"] if p["platform"] == "x"}, {"outside_export"})
        self.assertIn("X: no file has posts from it", out)

    def test_one_export_post_answers_one_plan(self):
        same = {0: {"text": sentence(0), "date": "2027-01-04"}, 1: {"text": sentence(0), "date": "2027-01-05"}}
        self.review({1: None}, same)
        self.assertEqual([self.by["s001"]["status"], self.by["s002"]["status"]], ["posted", "not_found"])
        used = [p["post"] for p in self.data["posts"] if p.get("post")]
        self.assertEqual(len(used), len(set(used)))

    def test_the_link_is_enough(self):
        link = f"{SITE}/a"
        self.review({0: row("2027-01-04", f"Quite new here {link}?utm_source=li")}, {0: {"link": link, "text": f"{sentence(0)} {link}"}})
        self.assertEqual(self.by["s001"]["status"], "posted_changed")

    def test_match_days(self):
        late = {0: row("2027-01-07", sentence(0))}
        self.review(late)
        self.assertEqual(self.by["s001"]["status"], "not_found")
        self.review(late, None, "--match-days", 3)
        self.assertEqual(self.by["s001"]["what_changed"], "3 days late")

    def test_unplanned_that_did_well(self):
        self.review({0: [row("2027-01-04", sentence(0)), row("2027-01-05", "A surprise nobody planned", likes=80)]})
        self.assertEqual(len(self.data["unplanned_that_did_well"]), 1)
        self.assertEqual(self.table("review.csv")[-1]["status"], "unplanned")

    def test_tables(self):
        self.review({0: row("2027-01-04", sentence(0), likes=90)})
        network_row = self.data["tables"]["platform"][0]
        self.assertEqual((network_row["planned"], network_row["posted"], network_row["median_index"]), (12, 12, 1.0))
        self.assertEqual(self.data["best"][0], "s001")
        self.assertFalse(set(self.data["best"]) & set(self.data["weakest"]))

    def test_needs_a_finished_calendar(self):
        self.assertIn("finalize", self.run_main("review", "--posts", "x=none.csv", expect=2))


class CommandTest(Folder):
    def test_hints_without_stack_traces(self):
        self.assertIn("01_brief.json", self.run_main("slots", expect=2))
        self.save("01_brief.json", "{oops")
        self.assertIn("not valid JSON", self.run_main("slots", expect=2))
        self.assertIn("--today", self.run_main("slots", "--today", "soon", expect=2))

    def test_the_only_run_folder_is_found(self):
        kept = os.getcwd()
        self.addCleanup(os.chdir, kept)
        os.chdir(self.dir)
        with self.assertRaises(sc.InputProblem):
            sc.run_folder(None)
        os.mkdir("social-calendar-2027-01-04")
        self.assertEqual(sc.run_folder(None), "social-calendar-2027-01-04")


if __name__ == "__main__":
    unittest.main()
